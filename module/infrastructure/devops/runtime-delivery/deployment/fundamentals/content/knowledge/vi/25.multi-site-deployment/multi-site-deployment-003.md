# Điều phối phiên bản khi các địa điểm cập nhật không đồng thời

Một hệ thống triển khai tại nhiều địa điểm có thể gồm nhiều region cloud, data center, edge site, nhà máy, chi nhánh hoặc cụm Kubernetes độc lập. Các địa điểm thường không thể cập nhật cùng một thời điểm: băng thông khác nhau, cửa sổ bảo trì khác nhau, một site có thể mất kết nối với control plane, hoặc dữ liệu cần được đồng bộ trước khi chuyển phiên bản. Trong thời gian chuyển đổi, các site có thể chạy nhiều phiên bản ứng dụng cùng lúc và vẫn phải giao tiếp với nhau.

Vì vậy, triển khai nhiều địa điểm cần một chính sách quản lý **version skew**: khoảng thời gian mà các site đang chạy những phiên bản khác nhau. Mục tiêu là cho phép cập nhật theo từng đợt mà hệ thống vẫn hoạt động đúng, dữ liệu không bị diễn giải sai và nhóm vận hành biết site nào đã cập nhật, site nào còn chậm, site nào cần dừng hoặc phục hồi.

## 1. Vì sao các địa điểm không cập nhật đồng thời?

Một site có thể khác site khác về điều kiện vận hành:

- **Mạng:** kết nối WAN chậm, gián đoạn, bị giới hạn băng thông hoặc chỉ kết nối theo lịch.
- **Cửa sổ thay đổi:** nhà máy, chi nhánh hoặc hệ thống khách hàng chỉ cho phép bảo trì vào giờ nhất định.
- **Phụ thuộc dữ liệu:** replica hoặc cache tại site cần bắt kịp trước khi ứng dụng mới được phép nhận traffic.
- **Năng lực vận hành:** một số site có đội hỗ trợ tại chỗ, một số site vận hành từ xa hoặc tự chủ.
- **Ràng buộc pháp lý:** dữ liệu, key hoặc thành phần hạ tầng phải nằm trong một vùng địa lý nhất định.
- **Tính sẵn sàng:** site có thể đang có incident, thiếu capacity hoặc không đáp ứng điều kiện pre-deployment check.
- **Mô hình kết nối:** site online liên tục, kết nối gián đoạn hoặc thuộc mạng tách biệt (air-gapped).

Do đó, một release logic có thể được áp dụng thành nhiều deployment riêng biệt. Không nên coi việc pipeline trung tâm hoàn tất là bằng chứng mọi site đã chạy phiên bản mới.

## 2. Hiểu version skew và cửa sổ tương thích

**Version skew** là tình trạng các thành phần liên quan chạy các phiên bản khác nhau trong cùng một khoảng thời gian. Ví dụ, site A đã chạy `3.4`, site B còn chạy `3.3`, trong khi service liên vùng vẫn trao đổi API hoặc event giữa hai site.

Version skew có thể xuất hiện ở nhiều lớp:

- Ứng dụng API giữa các site.
- Producer và consumer của event/message.
- Schema database và dữ liệu được replicate.
- Control plane và agent tại site.
- Gateway, protocol adapter hoặc service mesh.
- Cache, search index, file format và job nền.
- Cấu hình, feature flag và policy được phân phối độc lập.

Tổ chức cần định nghĩa **compatibility window**: khoảng phiên bản cũ/mới được phép cùng tồn tại và các điều kiện giao tiếp phải được bảo đảm trong khoảng đó. Ví dụ, phiên bản `3.4` có thể hỗ trợ giao tiếp với `3.3` và `3.2`, nhưng không còn hỗ trợ `3.0`. Đây là chính sách của sản phẩm, cần được kiểm thử và công bố rõ, không nên suy ra từ số version.

| Khái niệm | Câu hỏi cần trả lời |
|---|---|
| Version skew | Những phiên bản nào đang cùng hoạt động? |
| Compatibility window | Các phiên bản nào được phép giao tiếp trong giai đoạn chuyển tiếp? |
| Minimum supported version | Phiên bản cũ nhất còn được hỗ trợ là phiên bản nào? |
| Upgrade deadline | Site chậm cập nhật phải hoàn tất trước mốc nào? |
| Recovery window | Trong khoảng nào có thể quay về phiên bản trước mà vẫn tương thích dữ liệu? |

## 3. Lập inventory cho từng site

Không thể điều phối nếu không biết chính xác những địa điểm nào tồn tại và trạng thái hiện tại của chúng. Mỗi site cần một định danh ổn định cùng metadata đủ để chọn thứ tự rollout.

Inventory nên có:

- `site_id`, tên hiển thị, loại site và owner vận hành.
- Region, zone, data center hoặc vị trí logic.
- Môi trường, cluster, namespace và nhóm workload.
- Phiên bản ứng dụng, artifact digest và config revision hiện tại.
- Phiên bản database/schema, agent, gateway và protocol adapter.
- Trạng thái kết nối tới control plane và độ trễ đồng bộ.
- Capacity, mức tải, tình trạng health và cửa sổ bảo trì.
- Data residency, key ownership và ràng buộc triển khai.
- Thời điểm cập nhật gần nhất, kết quả deployment và incident đang mở.

Inventory phải phản ánh trạng thái thực tế. Nếu site mất kết nối, trạng thái của nó nên là `unknown` hoặc `unreachable`, không được giữ nguyên `healthy` chỉ vì lần heartbeat trước thành công. Dữ liệu inventory cũng cần timestamp và nguồn cập nhật để người vận hành biết độ mới.

## 4. Thiết kế ma trận tương thích phiên bản

Trước khi phát hành, cần xác định tổ hợp phiên bản nào có thể cùng tồn tại. Ma trận nên xét giao tiếp hai chiều, đọc/ghi dữ liệu và các thành phần điều khiển.

Ví dụ ma trận minh họa:

| Site gửi / Site nhận | Phiên bản 3.2 | Phiên bản 3.3 | Phiên bản 3.4 |
|---|---:|---:|---:|
| Phiên bản 3.2 | Có | Có | Có điều kiện |
| Phiên bản 3.3 | Có | Có | Có |
| Phiên bản 3.4 | Có điều kiện | Có | Có |

`Có điều kiện` có thể nghĩa là chỉ hỗ trợ đọc, cần protocol negotiation hoặc phải tắt một tính năng mới. Ma trận thực tế cần mô tả điều kiện cụ thể thay vì chỉ đánh dấu yes/no.

Kiểm tra các tình huống:

1. Site mới gọi API của site cũ.
2. Site cũ gọi API của site mới.
3. Producer mới phát event cho consumer cũ.
4. Producer cũ phát event cho consumer mới.
5. Site mới đọc dữ liệu đã được site cũ ghi.
6. Site cũ đọc dữ liệu do site mới ghi trong recovery window.
7. Control plane mới điều khiển agent cũ và ngược lại nếu hai chiều được hỗ trợ.
8. Site offline trở lại sau khi nhiều phiên bản đã được phát hành.

Không được giả định rằng API tương thích đồng nghĩa database hoặc message format cũng tương thích. Mỗi contract cần có kiểm tra riêng.

## 5. Quy tắc thay đổi API và protocol trong giai đoạn chuyển tiếp

Khi các site cập nhật lệch thời điểm, thay đổi additive thường an toàn hơn thay đổi phá vỡ tương thích.

Nên ưu tiên:

- Thêm field optional có default rõ ràng.
- Giữ endpoint, method, field và semantics cũ trong compatibility window.
- Consumer bỏ qua field chưa biết khi contract cho phép.
- Xử lý enum value chưa biết theo cách an toàn, không map nhầm sang trạng thái nghiệp vụ khác.
- Dùng protocol/schema version để phân biệt định dạng khi cần.
- Thêm capability negotiation để hai bên biết tính năng nào được hỗ trợ.
- Chỉ bật tính năng mới khi cả hai phía đã sẵn sàng.

Tránh đổi kiểu dữ liệu, đổi đơn vị, đổi ý nghĩa field hoặc xóa endpoint trong khi còn site dùng phiên bản cũ. Nếu thay đổi không thể tương thích, cần adapter, endpoint/topic version mới hoặc một đợt migration có điều kiện dừng rõ ràng.

## 6. Expand-and-contract cho dữ liệu phân tán

Schema và dữ liệu thường được cập nhật chậm hơn code vì mỗi site có thể sở hữu database riêng hoặc replica cục bộ. Mô hình expand-and-contract giúp giữ khả năng tương thích khi site chưa cập nhật đồng thời.

Một trình tự tham khảo:

1. **Expand:** thêm field, bảng hoặc cấu trúc mới mà code cũ có thể bỏ qua.
2. **Deploy compatibility code:** phát hành phiên bản đọc được dữ liệu cũ và mới.
3. **Backfill:** chuyển dữ liệu theo batch, có checkpoint và giới hạn tải.
4. **Verify replication:** xác nhận dữ liệu mới đã tới các site cần thiết và độ trễ nằm trong ngưỡng.
5. **Switch reads/writes:** chuyển dần sang cấu trúc mới khi các writer/reader đều tương thích.
6. **Observe:** theo dõi mismatch, consumer cũ và khả năng rollback.
7. **Contract:** xóa cấu trúc cũ chỉ sau khi mọi site và consumer đã vượt qua compatibility window.

Không nên contract chỉ vì phần lớn site đã cập nhật. Một site offline có thể quay lại với code cũ và cần đọc schema hiện tại. Nếu không thể duy trì tương thích cho site đó, phải có quy trình nâng cấp bắt buộc hoặc cách cô lập site trước khi cho kết nối lại.

## 7. Chiến lược rollout theo wave

Triển khai theo wave chia các site thành nhóm để giảm phạm vi ảnh hưởng và học từ nhóm đầu trước khi mở rộng.

Một cách phân nhóm thường dùng:

- **Lab/test site:** môi trường kiểm thử có cấu hình gần với site thật.
- **Pilot site:** một hoặc vài site đại diện, có owner hỗ trợ và khả năng phục hồi tốt.
- **Low-risk wave:** site ít tải hoặc ít phụ thuộc liên vùng.
- **Regional wave:** mở rộng theo region/cluster hoặc nhóm có cùng đặc tính.
- **Broad rollout:** phần lớn site còn lại sau khi các wave trước đạt gate.
- **Exception wave:** site đặc biệt, offline hoặc có ràng buộc cần xử lý riêng.

```mermaid
flowchart TD
    A[Build va verification] --> B[Lab/test sites]
    B --> C[Pilot wave]
    C --> D{Gate dat?}
    D -->|Khong| E[Pause va dieu tra]
    D -->|Co| F[Low-risk wave]
    F --> G{Gate dat?}
    G -->|Khong| E
    G -->|Co| H[Regional waves]
    H --> I{Tat ca wave dat?}
    I -->|Khong| E
    I -->|Co| J[Broad rollout]
    J --> K[Verify va dong release]
```

Không nên chọn wave chỉ theo số lượng site. Hãy cân nhắc dependency dùng chung, lưu lượng liên vùng, khả năng hỗ trợ tại chỗ, data ownership và mức độ đại diện. Pilot cần đủ đại diện để phát hiện vấn đề nhưng có phạm vi ảnh hưởng nhỏ.

## 8. Chọn thứ tự cập nhật giữa các site

Thứ tự rollout ảnh hưởng tới khả năng giao tiếp trong suốt quá trình. Một số nguyên tắc:

- Cập nhật gateway/protocol adapter trước nếu nó phải hiểu cả định dạng cũ và mới.
- Cập nhật consumer để đọc được message mới trước khi producer bắt đầu phát message mới.
- Mở rộng schema trước khi triển khai code phụ thuộc vào schema đó.
- Cập nhật các site trung tâm hoặc hub theo thứ tự đã kiểm tra nếu chúng điều phối traffic liên vùng.
- Pilot ở site có thể quan sát đầy đủ và phục hồi nhanh.
- Tránh cập nhật đồng thời tất cả site cùng phụ thuộc một database, broker hoặc control plane.
- Giữ lại đủ capacity ở phiên bản cũ trong lúc wave mới đang được xác minh.

Thứ tự chính xác phụ thuộc topology. Trong active-active, hai site có thể cùng nhận ghi; trong active-passive, site standby có thể có yêu cầu version khác trước khi failover. Cần mô phỏng cả rollout và failover trong trạng thái version skew.

## 9. Quản lý control plane và agent tại site

Nhiều hệ thống nhiều site có control plane trung tâm và agent/controller cục bộ. Nếu hai phía cập nhật lệch nhau, giao thức quản lý cũng có thể bị phá vỡ.

Thiết kế nên xác định:

- Phiên bản control plane hỗ trợ những phiên bản agent nào.
- Agent cũ có thể bỏ qua field/command mới hay không.
- Control plane có thể phát hiện capability của agent trước khi gửi lệnh mới không.
- Agent có thể tiếp tục vận hành an toàn khi mất kết nối control plane không.
- Config/command được cache cục bộ có version và thời hạn hay không.
- Khi agent kết nối lại, cách reconcile desired state và actual state ra sao.
- Có thể rollback agent mà không làm mất trạng thái hoặc quyền truy cập site không.

Một quy tắc hữu ích là **control plane không gửi lệnh mà agent đích chưa khai báo hỗ trợ**. Capability negotiation hoặc versioned API giúp tránh việc control plane mới vô tình gửi một command không thể hiểu tới site chưa cập nhật.

## 10. Site mất kết nối hoặc cập nhật muộn

Site offline là tình huống bình thường trong một số mô hình edge hoặc mạng hạn chế. Không nên để pipeline trung tâm chờ vô hạn hoặc đánh dấu site đã thành công khi chưa nhận được bằng chứng.

Khi site mất kết nối:

1. Đánh dấu site `unreachable`/`unknown` cùng thời điểm heartbeat cuối.
2. Giữ nguyên trạng thái deployment của site là chưa xác minh.
3. Không gửi lệnh lặp không có idempotency khi chưa biết lệnh trước đã chạy hay chưa.
4. Giữ artifact/config bundle đã ký và version mục tiêu trong release record.
5. Đặt chính sách hết hạn cho lệnh triển khai để site không áp dụng một release quá cũ khi kết nối lại.
6. Khi site online, xác minh actual version, data lag và compatibility trước khi tiếp tục.
7. Chạy preflight lại; nếu release đã hết compatibility window, yêu cầu nâng cấp theo lộ trình hỗ trợ.

Site offline không nên bị tính là pass hoặc fail của wave mà không có trạng thái riêng. Báo cáo release cần thể hiện `partially_deployed`, `pending_sites` hoặc trạng thái tương đương.

## 11. Phân phối artifact tới site có kết nối hạn chế

Với site ở xa hoặc air-gapped, tải image trực tiếp từ registry trung tâm có thể chậm hoặc không khả thi. Có thể dùng registry mirror, cache theo region hoặc bundle phát hành ngoại tuyến.

Các nguyên tắc:

- Phân phối artifact theo digest và giữ nguyên nội dung đã kiểm thử.
- Ký bundle/manifest và xác minh chữ ký tại site trước khi cài đặt.
- Có checksum cho từng file và kiểm tra tính toàn vẹn sau truyền tải.
- Dùng kênh phân phối được xác thực, mã hóa và audit.
- Giới hạn quyền import vào registry cục bộ.
- Ghi nhận nguồn, thời điểm, digest và người/agent nhận bundle.
- Có expiry hoặc release policy để ngăn cài nhầm gói quá cũ.
- Giữ đủ dung lượng và cơ chế resume để truyền tải gián đoạn không làm hỏng artifact.

Nếu dùng OCI image, có thể đồng bộ image qua registry mirror nhưng vẫn phải pin digest. Nếu dùng bundle offline, manifest cần liệt kê tất cả artifact, dependency và phiên bản cần thiết; không nên chỉ mang một binary mà thiếu base image hoặc migration tương ứng.

## 12. Điều phối traffic giữa các site có phiên bản khác nhau

Trong quá trình rollout, traffic có thể đi qua site mới và site cũ. Routing cần đảm bảo client được đưa tới một site có khả năng xử lý request và dữ liệu tương ứng.

Các điểm cần đánh giá:

- Site cũ và mới có cùng hỗ trợ API/protocol đang được client sử dụng không?
- Có thể route theo version/capability hoặc tenant không?
- Session có được chia sẻ hay bị giữ ở site ban đầu?
- Request retry/failover có thể đi tới site dùng phiên bản khác không?
- Site nhận traffic có đủ dữ liệu mới nhất hoặc chấp nhận độ trễ dữ liệu không?
- DNS TTL, connection draining và long-lived connection có làm traffic tiếp tục tới site cũ không?
- Có thể cô lập một site lỗi mà không làm quá tải các site còn lại không?

Nếu các site không tương thích giao thức, không nên phân phối request tùy ý giữa chúng. Có thể cần route theo capability, duy trì adapter tương thích hoặc tạm thời không cho site cũ nhận một loại request mới.

## 13. Active-active, active-passive và quyền ghi dữ liệu

Mô hình hoạt động nhiều site quyết định cách cập nhật phiên bản và chuyển traffic.

| Mô hình | Đặc điểm | Rủi ro khi version skew |
|---|---|---|
| Active-active | Nhiều site cùng phục vụ traffic và có thể cùng ghi | Phiên bản khác nhau có thể áp dụng quy tắc nghiệp vụ hoặc schema khác nhau lên dữ liệu chung |
| Active-passive | Một site chính phục vụ, site khác standby | Standby có thể không đủ mới hoặc không tương thích khi failover |
| Regional ownership | Mỗi site/region sở hữu một phần dữ liệu hoặc tenant | Chuyển tenant giữa site cần kiểm tra version và schema của cả hai phía |
| Edge/offline-first | Site xử lý cục bộ khi mất kết nối, đồng bộ sau | Event và dữ liệu tích lũy có thể được tạo bởi phiên bản cũ trong thời gian dài |

Với active-active, cần xác định rõ writer ownership, conflict resolution và khả năng tương thích dữ liệu giữa phiên bản cũ/mới. Không cho phép hai phiên bản khác nhau cùng ghi một nguồn dữ liệu theo semantics không tương thích.

Với active-passive, phải kiểm thử failover trong lúc primary và standby đang chạy hai phiên bản khác nhau. Nếu standby chưa được nâng cấp, cần biết nó có thể nhận traffic và xử lý log/replication hiện tại hay không.

## 14. Đồng bộ dữ liệu và replication lag

Một site có thể đã cài phiên bản mới nhưng chưa có dữ liệu cần thiết để phục vụ request. Ngược lại, replica dữ liệu có thể đã nhận schema mới trong khi ứng dụng tại site vẫn là phiên bản cũ.

Các chỉ số cần theo dõi:

- Replication lag theo thời gian và số transaction/offset.
- Consumer lag và backlog của event stream.
- Tỷ lệ lỗi apply event hoặc conflict.
- Schema version và migration checkpoint tại từng site.
- Số bản ghi chưa backfill và mismatch trong reconciliation.
- Thời điểm snapshot/CDC watermark gần nhất.
- Khả năng đọc dữ liệu mới và cũ trong compatibility window.

Trước khi chuyển traffic hoặc failover, đặt ngưỡng lag chấp nhận được theo yêu cầu consistency và RPO. Không nên dùng một ngưỡng chung cho mọi hệ thống: dữ liệu thanh toán có yêu cầu khác cache hoặc nội dung có thể tái tạo.

Nếu replication lag vượt ngưỡng, có thể giữ site ở trạng thái không nhận traffic ghi, giảm phạm vi request hoặc chờ đồng bộ. Không đánh dấu rollout hoàn tất chỉ vì process tại site đã healthy.

## 15. Quản lý feature flag và capability theo site

Khi site chạy phiên bản khác nhau, feature flag có thể giúp bật tính năng mới theo nhóm. Tuy nhiên, flag cần gắn với capability và version thực tế của site.

Nên:

- Dùng capability inventory để xác định site nào hỗ trợ tính năng.
- Chỉ bật flag sau khi code, schema và dependency ở site đáp ứng điều kiện.
- Có default an toàn khi site không nhận được cập nhật flag.
- Ghi lại flag revision, cohort và thời điểm thay đổi.
- Tránh bật tính năng yêu cầu protocol mới trên site còn chạy phiên bản cũ.
- Đặt thời hạn và owner cho flag chuyển tiếp; không để flag tạm thời tồn tại vô hạn.
- Kiểm thử khi flag bị stale hoặc control plane mất kết nối.

Feature flag không thay thế compatibility. Nếu phiên bản cũ không hiểu dữ liệu do tính năng mới tạo ra, chỉ tắt flag sau sự cố cũng không đảm bảo dữ liệu đã ghi có thể được đọc lại.

## 16. Gate và trạng thái cho từng site

Mỗi site cần có gate độc lập trước, trong và sau triển khai. Release tổng thể chỉ được xem là hoàn tất theo chính sách đã định khi trạng thái của tất cả site bắt buộc đã được xác minh.

Gate trước deploy:

- Site reachable hoặc có kế hoạch triển khai offline được duyệt.
- Capacity, disk, network và storage đáp ứng yêu cầu.
- Artifact digest, signature và provenance hợp lệ.
- Agent/runtime hỗ trợ phiên bản mục tiêu.
- Data replication và migration đạt điều kiện.
- Có backup/checkpoint và recovery path phù hợp.
- Không có incident hoặc change freeze ngăn triển khai.

Gate sau deploy:

- Workload chạy đúng digest và config revision.
- Readiness, smoke test và business check đạt.
- Routing đưa traffic tới đúng site/version.
- Replication lag và queue backlog trong ngưỡng.
- Metric theo version/region ổn định trong cửa sổ quan sát.
- Site gửi heartbeat và deployment result có timestamp mới.

Trạng thái site có thể gồm `pending`, `preflight_failed`, `deploying`, `verifying`, `succeeded`, `paused`, `failed`, `unreachable`, `rollback_in_progress` và `rolled_back`. Tên enum tùy nền tảng, nhưng cần phân biệt rõ site chưa chạy, đang chạy, thất bại và chưa xác minh.

## 17. Pause, resume và rollback theo site

Một lỗi tại site không nhất thiết yêu cầu rollback toàn bộ hệ thống. Nếu các site độc lập và dữ liệu tương thích, có thể pause riêng site bị ảnh hưởng trong khi các site khác tiếp tục theo policy.

Trước khi quyết định:

- Xác định site lỗi có chia sẻ database, queue hoặc control plane với site khác không.
- Kiểm tra traffic và dữ liệu có thể được chuyển sang site khác an toàn không.
- Xác định site đã áp dụng migration hoặc phát event mới chưa.
- Kiểm tra phiên bản cũ tại site có còn tương thích với dữ liệu hiện tại không.
- Xác định rollback có tạo version skew lớn hơn compatibility window không.
- Ghi decision record và owner cho site bị pause.

Resume cần chạy lại preflight, xác minh actual version và kiểm tra release có còn nằm trong compatibility window. Nếu không, cần nâng cấp qua phiên bản trung gian hoặc áp dụng recovery bundle được hỗ trợ.

Rollback từng site có thể tạo ra trạng thái hỗn hợp lâu hơn dự kiến. Cần cập nhật inventory, routing và version policy sau mỗi hành động để không có site nào bị xem nhầm là đồng bộ.

## 18. Chính sách minimum version và site quá cũ

Site có thể bỏ lỡ nhiều release vì mất kết nối hoặc trì hoãn bảo trì. Nếu site chạy phiên bản quá cũ, cập nhật trực tiếp lên phiên bản mới nhất có thể không được hỗ trợ do thay đổi schema, protocol hoặc agent.

Chính sách nên quy định:

- Minimum supported version và phiên bản trung gian bắt buộc.
- Thời hạn tối đa một site được ở ngoài compatibility window.
- Cách phát hiện site stale và người chịu trách nhiệm.
- Có cần backup, snapshot hoặc export dữ liệu trước khi nâng cấp hay không.
- Cách xử lý schema/protocol migration qua nhiều bước.
- Điều kiện cách ly site cũ khỏi traffic hoặc khỏi control plane.
- Quy trình tái gia nhập mạng sau khi nâng cấp và xác minh dữ liệu.

Không nên cho site quá cũ kết nối lại vào active-active cluster ngay khi network phục hồi. Trước tiên phải xác minh version, schema, identity, certificate, backlog và dữ liệu cục bộ để tránh phát lại event cũ hoặc tạo xung đột.

## 19. Ví dụ: cập nhật ba region theo từng đợt

Giả sử hệ thống `orders-platform` có ba region: `ap-southeast-1`, `eu-west-1` và `us-east-1`. Phiên bản `4.2` thêm field optional vào event và hỗ trợ đọc schema cũ/mới. Các site hiện chạy `4.1`; database đã được expand nhưng chưa contract.

Một kế hoạch triển khai:

1. Xác minh image digest `4.2`, signature, provenance, test report và schema compatibility.
2. Cập nhật gateway/consumer ở môi trường test để đọc được event cũ và mới.
3. Deploy pilot tại `ap-southeast-1` với traffic giới hạn; theo dõi error rate, consumer lag và data mismatch.
4. Khi pilot đạt gate, cập nhật `eu-west-1`; giữ `us-east-1` ở `4.1` nhưng xác minh ma trận tương thích cho giao tiếp liên vùng.
5. Theo dõi replication lag và event backlog giữa hai region đã cập nhật và region còn cũ.
6. Khi `us-east-1` vào maintenance window, chạy preflight và deploy cùng digest `4.2`.
7. Xác minh cả ba region, routing, failover và business outcome.
8. Giữ schema cũ trong recovery window; chỉ contract sau khi mọi site và consumer đã rời `4.1`.

Nếu `us-east-1` offline trong nhiều ngày, release tổng thể ở trạng thái partial/pending. Không được xóa field cũ chỉ vì hai region còn lại đã cập nhật. Khi site quay lại, xác minh phiên bản, backlog và dữ liệu trước khi cho nhận traffic.

## 20. Ví dụ: site edge mất kết nối trong lúc cập nhật

Một edge site nhận bundle `5.1` nhưng mất kết nối sau khi cài artifact và trước khi gửi kết quả verification. Control plane không biết site đã cập nhật hoàn tất hay chưa.

Quy trình xử lý:

1. Giữ deployment ở trạng thái `unknown`/`unreachable`, không đánh dấu failed hoặc succeeded theo suy đoán.
2. Tra cứu operation ID và trạng thái từ lần kết nối cuối nếu hệ thống cục bộ có journal.
3. Khi site online, agent báo actual artifact digest, config revision và migration state.
4. Nếu artifact đã cài nhưng chưa mở traffic, chạy tiếp verification idempotent.
5. Nếu migration đã chạy một phần, dùng migration history/checkpoint để xác định điểm tiếp tục.
6. Nếu bundle đã hết hạn hoặc compatibility window đã đóng, không tự áp dụng; yêu cầu kế hoạch nâng cấp được hỗ trợ.
7. Phát event reconcile, cập nhật inventory và lưu evidence cho lần thực thi.

Ví dụ cho thấy timeout giữa control plane và site không có nghĩa thao tác chưa xảy ra. Cần journal hoặc operation ID để đối soát trước khi retry.

## 21. Observability cho rollout nhiều site

Observability cần cho thấy trạng thái từng site và bức tranh tổng thể của release.

Các dimension hữu ích:

- `release_id`, `deployment_id`, `site_id` và `execution_id`.
- Artifact digest, source revision, config revision và schema version.
- Site version, agent version và capability set.
- Region, cluster, environment và rollout wave.
- Deployment phase, trạng thái, attempt và thời gian hoàn tất.
- Replication lag, queue lag, health, error rate và latency theo site/version.
- Thời điểm heartbeat cuối và độ trễ event ingestion.

Dashboard nên hiển thị ma trận site × version hoặc timeline theo wave, đồng thời cho phép mở log/trace và evidence của từng deployment. Metric label cần giới hạn cardinality; các ID duy nhất như deployment ID có thể lưu trong event/log hoặc trace thay vì gắn vào mọi metric series.

Change marker nên được phát cho từng site và phase: bắt đầu, artifact applied, traffic shifted, verification completed, paused và rollback. Marker tổng của release có thể tổng hợp trạng thái nhưng không thay thế sự kiện chi tiết từng site.

## 22. Những sai lầm thường gặp

- **Giả định mọi site chạy cùng phiên bản:** inventory cũ hoặc site offline làm trạng thái tổng thể sai.
- **Triển khai đồng thời tất cả site:** lỗi chung có thể lan rộng trước khi có cơ hội quan sát pilot.
- **Không định nghĩa compatibility window:** hai phiên bản cùng chạy nhưng không có hợp đồng giao tiếp rõ.
- **Chỉ kiểm tra API:** bỏ sót schema, message, cache, control plane và dữ liệu replica.
- **Contract schema khi còn site cũ:** site offline quay lại không thể đọc dữ liệu hiện tại.
- **Đánh dấu site offline là thành công:** release record không phản ánh trạng thái thực.
- **Retry lệnh sau timeout mà không đối soát:** có thể áp dụng migration hoặc tạo resource hai lần.
- **Cho site stale tham gia active-active ngay:** event cũ và dữ liệu lệch có thể gây conflict.
- **Dùng tag thay digest:** các site có thể tải nội dung khác nhau dù cùng tag.
- **Bật feature mới trước khi mọi consumer hỗ trợ:** site cũ không hiểu event hoặc protocol mới.
- **Rollback từng site mà không cập nhật routing/inventory:** traffic có thể đi tới phiên bản không tương thích.
- **Coi rollout xong khi control plane hoàn tất:** một số site có thể chưa nhận hoặc chưa xác minh artifact.

## 23. Checklist điều phối phiên bản nhiều địa điểm

**Inventory và tương thích**

- [ ] Có inventory với `site_id`, owner, region, version, digest, config và heartbeat.
- [ ] Đã định nghĩa compatibility window và minimum supported version.
- [ ] Có ma trận tương thích hai chiều cho API, event, schema, agent và control plane.
- [ ] Đã xác định writer ownership, replication lag và điều kiện failover.
- [ ] Migration theo expand-and-contract và giữ recovery window phù hợp.

**Kế hoạch rollout**

- [ ] Wave được chọn theo rủi ro, topology và khả năng hỗ trợ.
- [ ] Pilot đại diện và có phương án phục hồi.
- [ ] Artifact được pin bằng digest và phân phối có xác minh chữ ký.
- [ ] Thứ tự cập nhật consumer, producer, gateway, schema và application đã rõ.
- [ ] Site offline có trạng thái, expiry và quy trình reconcile riêng.
- [ ] Mỗi site có preflight, verification và owner.

**Traffic và dữ liệu**

- [ ] Routing không gửi request mới tới site không hỗ trợ protocol/capability.
- [ ] Replication lag, queue backlog và schema version nằm trong ngưỡng.
- [ ] Session, cache, event và dữ liệu cục bộ tương thích giữa các phiên bản.
- [ ] Active-active/active-passive failover được kiểm tra với version skew.
- [ ] Không contract cấu trúc cũ khi còn site hoặc consumer phụ thuộc.

**Điều khiển và phục hồi**

- [ ] Site state phân biệt pending, deploying, verifying, succeeded, failed và unreachable.
- [ ] Timeout được đối soát bằng operation ID/journal trước khi retry.
- [ ] Pause/resume/rollback có scope theo site và kiểm tra compatibility.
- [ ] Decision record, change marker và evidence được lưu cho từng wave/site.
- [ ] Release tổng thể phản ánh chính xác site đã hoàn tất và site còn pending.

Điều phối phiên bản ở nhiều địa điểm là quản lý một giai đoạn cùng tồn tại giữa các phiên bản, không chỉ gửi cùng một gói tới nhiều nơi. Hãy duy trì inventory chính xác, kiểm thử ma trận tương thích, rollout theo wave và chỉ mở rộng khi từng site đạt gate. Với site chậm hoặc offline, giữ trạng thái chưa xác minh, đối soát trước khi retry và không loại bỏ cấu trúc cũ cho tới khi mọi site liên quan đã rời compatibility window. Cách làm này giúp hệ thống tiếp tục phục vụ trong lúc cập nhật phân tán mà vẫn kiểm soát được dữ liệu, traffic và khả năng phục hồi.
