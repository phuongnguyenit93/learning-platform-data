# Xử lý khách hàng cần cửa sổ triển khai hoặc phiên bản riêng

> **Chương:** Triển khai theo vòng  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Trong sản phẩm SaaS phục vụ nhiều khách hàng, không phải tenant nào cũng có thể nâng cấp cùng một thời điểm. Một số khách hàng chấp nhận nhận phiên bản mới ngay khi phát hành; một số muốn thử trước; một số cần thông báo và cửa sổ bảo trì đã thống nhất; khách hàng có môi trường riêng có thể yêu cầu giữ một phiên bản trong thời hạn hợp đồng hoặc quy trình kiểm định.

Ring Deployment chia fleet thành các vòng triển khai (rings). Mỗi ring là một nhóm tenant, cluster hoặc môi trường có chính sách phát hành và thời điểm nâng cấp xác định. Bản mới đi qua các ring theo thứ tự, với điều kiện sức khỏe và phê duyệt trước khi mở rộng. Cách này giảm phạm vi ảnh hưởng của lỗi và cho phép đáp ứng lịch triển khai khác nhau giữa các khách hàng.

Điểm khó nằm ở việc vận hành nhiều phiên bản cùng lúc. Khi ring sau vẫn dùng phiên bản cũ, hệ thống phải bảo đảm API, schema, event, control plane và dependency tương thích trong suốt thời gian lệch phiên bản. Nếu khách hàng được pin phiên bản riêng quá lâu, chi phí hỗ trợ và rủi ro bảo mật cũng tăng.

Sau bài học, người học có thể:

- Thiết kế ring theo mức độ rủi ro, loại khách hàng, vùng triển khai và yêu cầu hợp đồng.
- Xử lý tenant cần maintenance window, lịch triển khai riêng hoặc phiên bản được pin.
- Xây dựng chính sách promotion, hold, freeze và emergency rollout giữa các ring.
- Quản lý version skew và tương thích giữa control plane, data plane, API, schema và event.
- Lập lịch theo múi giờ, giới hạn concurrency và theo dõi tiến độ từng tenant.
- Định nghĩa thời hạn hỗ trợ phiên bản, quy trình nâng cấp bắt buộc và ngoại lệ có kiểm soát.
- Rollback hoặc chuyển khách hàng về trạng thái an toàn mà không làm sai lệch dữ liệu.

## 1. Ring Deployment giải quyết vấn đề gì?

Một release có thể được triển khai theo vòng như sau:

```mermaid
flowchart TD
    A[Build và xác minh artifact] --> B[Ring 0: nội bộ / staging]
    B --> C{Health và release gate đạt?}
    C -->|Không| X[Hold / rollback / điều tra]
    C -->|Có| D[Ring 1: pilot / khách hàng tự nguyện]
    D --> E{Gate và phản hồi khách hàng đạt?}
    E -->|Không| X
    E -->|Có| F[Ring 2: nhóm khách hàng tiêu chuẩn]
    F --> G{Gate và capacity đạt?}
    G -->|Không| X
    G -->|Có| H[Ring 3: khách hàng có lịch riêng]
    H --> I[Ring 4: fleet còn lại / hoàn tất]
```

Ring là cách chia **phạm vi và thứ tự phát hành**. Bên trong mỗi ring, hệ thống vẫn có thể dùng Rolling Update, Blue-Green hoặc Canary để triển khai phiên bản đến Pod/instance. Hai khái niệm giải quyết hai lớp khác nhau:

- Ring xác định *khách hàng hoặc môi trường nào được nâng cấp, vào thời điểm nào*.
- Chiến lược triển khai bên trong ring xác định *cách thay thế workload và chuyển traffic*.

Ví dụ, Ring 1 có thể gồm 10 tenant pilot. Mỗi tenant được nâng cấp bằng Blue-Green riêng; Ring 2 có thể gồm 100 tenant được nâng cấp theo Rolling Update trong một cửa sổ chung. Không có yêu cầu mọi ring phải dùng cùng một chiến lược ở lớp workload, nhưng các khác biệt phải được ghi rõ và kiểm thử.

### 1.1. Các ring thường gặp

| Ring | Thành phần | Mục tiêu | Chính sách thường dùng |
|---|---|---|---|
| Ring 0 — Internal | Dev, staging, tenant nội bộ | Xác minh artifact, migration và vận hành | Triển khai sớm, kiểm thử tự động và smoke test |
| Ring 1 — Pilot | Khách hàng tự nguyện, nhóm có khả năng phản hồi nhanh | Kiểm tra hành vi trên workload thật với phạm vi nhỏ | Opt-in, hỗ trợ sát, có thể rollback nhanh |
| Ring 2 — Early access | Nhóm khách hàng đại diện theo ngành/region/quy mô | Kiểm tra độ đa dạng của workload và dependency | Mở rộng sau release gate, có thời gian bake |
| Ring 3 — Standard | Phần lớn tenant tiêu chuẩn | Mở rộng có kiểm soát trên fleet | Lịch theo region/tenant shard, giới hạn concurrency |
| Ring 4 — Scheduled / Regulated | Khách hàng cần cửa sổ bảo trì, thông báo hoặc phê duyệt | Tôn trọng lịch vận hành và yêu cầu hợp đồng | Maintenance window, xác nhận trước, runbook riêng |
| Ring 5 — Dedicated / Pinned | Môi trường riêng hoặc tenant cần phiên bản được hỗ trợ riêng | Quản lý lịch nâng cấp và version skew dài hơn | Release channel, pin có thời hạn, nâng cấp theo kế hoạch |

Tên và số ring chỉ là quy ước. Có thể gộp hoặc chia theo kiến trúc, nhưng mỗi ring phải có tiêu chí thành viên, owner, chính sách và điều kiện promotion rõ ràng.

### 1.2. Khi nào cần ring riêng?

Nên xem xét lịch/ring riêng khi khách hàng có:

- Cửa sổ bảo trì chỉ được phép vào ngày/giờ cụ thể.
- Quy trình change approval, kiểm thử UAT hoặc ký xác nhận trước nâng cấp.
- Múi giờ và lịch hoạt động khác biệt đáng kể.
- Môi trường dedicated, private cloud, on-premises hoặc cluster riêng.
- Phụ thuộc tích hợp cần phối hợp nâng cấp với hệ thống của họ.
- Yêu cầu tuân thủ hoặc hợp đồng quy định thông báo, thời gian dừng và version support.

Không nên tạo ring riêng chỉ vì một yêu cầu tạm thời chưa được phân tích. Mỗi ring mới làm tăng số nhánh vận hành, cấu hình, dashboard, lịch và tổ hợp phiên bản cần kiểm thử. Trước tiên hãy xác định yêu cầu có thể đáp ứng bằng maintenance window, release channel hoặc feature configuration trong ring hiện tại hay không.

## 2. Xác định thành viên ring và chính sách khách hàng

### 2.1. Chọn tiêu chí phân ring

Một tenant có thể được phân ring theo nhiều thuộc tính:

- Mức độ sẵn sàng: internal, opt-in pilot, standard hoặc scheduled.
- Region, cloud account, cluster, cell hoặc tenant shard.
- Loại hợp đồng, thời hạn thông báo và yêu cầu maintenance window.
- Mức độ quan trọng nghiệp vụ, quy mô traffic hoặc khả năng hỗ trợ.
- Phiên bản hiện tại, compatibility state và trạng thái migration.

Không nên dùng một thuộc tính đơn lẻ như doanh thu để quyết định rủi ro phát hành. Ring pilot cần đại diện cho nhiều kiểu workload và tích hợp, không chỉ chọn khách hàng dễ liên hệ nhất.

### 2.2. Tách ring, release channel và version pin

Ba khái niệm có liên quan nhưng khác nhau:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Ring | Tenant nào được nâng cấp trong đợt/wave nào? | Pilot, Standard, Scheduled |
| Release channel | Tenant nhận loại bản phát hành nào? | Stable, Long-term support, Preview |
| Version pin | Tenant được giữ ở artifact/version nào đến khi nào? | `2026.11`, pin đến ngày đã thỏa thuận |

Một tenant có thể thuộc ring Scheduled, theo channel Long-term support và đang pin phiên bản `2026.08`. Cần lưu riêng ba thuộc tính để tránh dùng một trường `ring` giải quyết nhiều chính sách khác nhau.

### 2.3. Hồ sơ rollout của tenant

Hệ thống quản lý fleet nên có hồ sơ phát hành cho mỗi tenant hoặc deployment target. Ví dụ các trường:

| Trường | Ý nghĩa |
|---|---|
| `tenant_id` | Định danh tenant hoặc customer environment |
| `deployment_target` | Cluster, cell, region hoặc environment đích |
| `ring` | Nhóm triển khai hiện tại |
| `release_channel` | Stable, preview hoặc LTS |
| `current_version` | Phiên bản đang chạy |
| `target_version` | Phiên bản dự kiến nâng cấp |
| `pinned_until` | Thời điểm hết hạn pin nếu có |
| `maintenance_window` | Lịch và múi giờ được khách hàng chấp thuận |
| `approval_state` | Pending, approved, rejected hoặc not-required |
| `last_successful_release` | Release gần nhất thành công |
| `compatibility_state` | Trạng thái schema/API/event tương thích |
| `owner` | Nhóm nội bộ chịu trách nhiệm |

Thông tin nhạy cảm của hợp đồng hoặc liên hệ khách hàng nên được quản lý trong hệ thống phù hợp. Release orchestrator chỉ cần nhận chính sách đã được chuẩn hóa và quyền cần thiết.

### 2.4. Quy tắc phân ring phải xác định và có audit

Không để tenant tự đổi ring bằng cách gửi header trong request. Việc chuyển ring là thao tác quản trị có xác thực, được ghi audit và có owner.

Quy tắc nên bảo đảm:

- Một tenant có một trạng thái ring hiệu lực cho mỗi deployment target.
- Tenant được pin không tự động bị promotion bởi lịch chung.
- Chuyển ring có thời điểm hiệu lực và release target rõ ràng.
- Thay đổi lịch, channel, pin hoặc approval đều có người thực hiện và lý do.
- Ring membership không đổi giữa một rollout đang chạy nếu chưa có quy trình xử lý trạng thái dở dang.

## 3. Xử lý khách hàng cần maintenance window

### 3.1. Thu thập và chuẩn hóa cửa sổ bảo trì

Maintenance window là khoảng thời gian khách hàng cho phép thực hiện thao tác ảnh hưởng đến dịch vụ. Không nên lưu chỉ một chuỗi như “thứ Bảy 01:00” vì thiếu múi giờ, quy tắc lặp và cách xử lý ngày nghỉ.

Thông tin tối thiểu:

- Múi giờ IANA, ví dụ `Asia/Ho_Chi_Minh` hoặc `America/New_York`.
- Ngày/giờ bắt đầu và kết thúc, hoặc quy tắc lặp hàng tuần.
- Ngày blackout/freeze không được triển khai.
- Thời gian thông báo tối thiểu và deadline phê duyệt.
- Thời gian dự kiến, thời gian tối đa và mức downtime cho phép.
- Người/nhóm xác nhận cửa sổ và kênh liên lạc sự cố.
- Điều kiện hoãn nếu health gate, backup hoặc dependency chưa sẵn sàng.

Lưu thời gian theo UTC cho việc lập lịch và audit, đồng thời giữ timezone gốc để hiển thị lịch địa phương. Với quy tắc lặp, tính thời điểm theo timezone IANA để xử lý daylight saving time; không tự cộng cố định 24 giờ cho một ngày địa phương.

### 3.2. Xác nhận trước cửa sổ

Một quy trình chuẩn có thể gồm:

1. Xác định target version, phạm vi thay đổi, downtime dự kiến và rủi ro.
2. Gửi thông báo theo thời hạn hợp đồng hoặc chính sách dịch vụ.
3. Thu thập phê duyệt nếu khách hàng yêu cầu.
4. Xác nhận cửa sổ còn hiệu lực và không trùng blackout.
5. Kiểm tra capacity, backup/restore, schema compatibility và health của dependency.
6. Xác nhận đội hỗ trợ, người trực và kênh liên lạc trong thời gian triển khai.
7. Khóa lịch hoặc tạo change record để tránh hai release chồng lấn trên cùng target.

Thông báo cần ghi rõ thời gian bắt đầu/kết thúc theo múi giờ của khách hàng, thời gian downtime tối đa, chức năng có thể bị ảnh hưởng, hành động khách hàng cần chuẩn bị và cách liên hệ nếu có sự cố.

### 3.3. Quyết định trong cửa sổ

Trong maintenance window, orchestrator cần kiểm tra lại điều kiện ngay trước khi thực hiện. Việc khách hàng đã phê duyệt lịch không có nghĩa hệ thống phải triển khai khi dependency đang lỗi hoặc release gate đã fail.

Các trạng thái gợi ý:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Scheduled | Đã đặt lịch | Chờ đến thời điểm hợp lệ |
| Awaiting approval | Cần khách hàng xác nhận | Không bắt đầu khi chưa đủ phê duyệt |
| Preflight | Đang kiểm tra readiness, backup, quota và dependency | Chỉ tiếp tục khi tất cả gate bắt buộc đạt |
| In progress | Đang triển khai | Theo dõi health và tiến độ |
| Paused | Điều kiện tạm thời không đạt | Giữ trạng thái an toàn, thông báo owner |
| Completed | Đã xác minh phiên bản đích | Ghi release record và thông báo kết quả |
| Rolled back | Đã quay về trạng thái trước hoặc fallback | Đối soát dữ liệu, ghi nguyên nhân và kế hoạch mới |
| Rescheduled | Cửa sổ bị hoãn | Đặt lịch mới và thông báo lại |

Nếu preflight fail, hoãn có kiểm soát và thông báo theo runbook. Không kéo dài maintenance window vô hạn hoặc tiếp tục chỉ để kịp lịch nếu điều kiện an toàn không còn.

## 4. Xử lý khách hàng cần phiên bản riêng hoặc pin phiên bản

### 4.1. Phân biệt pin ngắn hạn và release channel dài hạn

Pin phiên bản có thể hợp lý khi khách hàng cần hoàn tất UAT, kiểm định tích hợp hoặc phối hợp nâng cấp hệ thống phụ thuộc. Tuy nhiên, pin không nên trở thành trạng thái vĩnh viễn không có owner và thời hạn.

| Yêu cầu | Cách xử lý phù hợp | Kiểm soát cần có |
|---|---|---|
| Hoãn một release để kiểm thử | Pin có thời hạn | Ngày hết hạn, owner và release target tiếp theo |
| Nâng cấp theo chu kỳ ít lần hơn | Release channel/LTS | Lịch phát hành, phạm vi patch và chính sách hỗ trợ |
| Cần môi trường riêng | Dedicated deployment target | IaC chuẩn, capacity, security patch và runbook riêng |
| Cần cấu hình khác theo hợp đồng | Tenant configuration/feature policy | Schema cấu hình, test matrix và audit |
| Muốn giữ một nhánh code riêng | Chỉ xem xét như ngoại lệ có phê duyệt | Chi phí maintain, security backport và ngày kết thúc |

Ưu tiên artifact chung có cấu hình hoặc feature policy theo tenant. Fork code riêng làm tăng số biến thể phải build, test, scan bảo mật, hỗ trợ và rollback. Nếu thực sự cần build riêng, phải coi đó là một sản phẩm release channel có owner và vòng đời rõ ràng.

### 4.2. Chính sách pin cần có thời hạn

Một record pin nên có:

- Phiên bản được pin và phạm vi target.
- Lý do kinh doanh/kỹ thuật và người phê duyệt.
- Ngày bắt đầu, ngày hết hạn và lần xem xét tiếp theo.
- Các security patch bắt buộc phải áp dụng.
- Phiên bản kế tiếp được hỗ trợ và yêu cầu migration.
- Điều kiện gỡ pin hoặc chuyển sang LTS/dedicated channel.

Khi pin sắp hết hạn, thông báo cho owner nội bộ và khách hàng theo quy trình. Không tự động gỡ pin nếu khách hàng cần phê duyệt; cũng không để pin hết hạn rồi nâng cấp đột ngột mà chưa kiểm tra compatibility.

### 4.3. Version support và version skew budget

Version skew là tình trạng các thành phần hoặc tenant trong fleet chạy những phiên bản khác nhau. Cần định nghĩa số phiên bản được hỗ trợ đồng thời và khoảng thời gian tối đa một tenant có thể chậm hơn stable channel.

Ví dụ chính sách:

- Stable channel: phiên bản hiện hành và một phiên bản trước được hỗ trợ đầy đủ.
- LTS channel: nhận security/critical patch theo lịch dài hơn nhưng có ngày kết thúc hỗ trợ.
- Pinned release: ngoại lệ có thời hạn; chỉ được giữ nếu nằm trong compatibility và security policy.
- Unsupported: không còn nhận patch; phải có kế hoạch nâng cấp hoặc điều kiện chấm dứt dịch vụ theo hợp đồng.

Các con số cụ thể phải được xác định từ năng lực đội ngũ và cam kết dịch vụ. Không hứa hỗ trợ vô thời hạn cho mọi phiên bản vì mỗi phiên bản thêm vào làm tăng tổ hợp kiểm thử và chi phí backport.

## 5. Bảo đảm tương thích khi nhiều ring chạy nhiều phiên bản

### 5.1. Tương thích API và control plane

Trong SaaS multi-tenant, control plane có thể được nâng cấp trước data plane hoặc agent ở các cluster khách hàng. Trong thời gian lệch phiên bản, control plane mới phải giao tiếp được với agent cũ trong giới hạn đã công bố.

Thiết kế API nên ưu tiên:

- Thay đổi additive: thêm field tùy chọn, endpoint hoặc capability mới.
- Client/server bỏ qua field chưa biết khi contract cho phép.
- Version negotiation hoặc capability discovery khi hành vi phụ thuộc tính năng.
- Deprecation window rõ ràng trước khi xóa API hoặc field cũ.
- Contract test giữa phiên bản control plane và các phiên bản agent được hỗ trợ.

Tránh thay đổi đồng thời tên field, kiểu dữ liệu hoặc semantics theo cách khiến ring cũ không thể đọc message mới. Nếu cần thay đổi phá vỡ tương thích, triển khai adapter hoặc hai giai đoạn migration.

### 5.2. Database schema và migration

Khi tenant được nâng cấp ở thời điểm khác nhau, schema có thể được chia sẻ ở cấp cluster hoặc tách riêng theo tenant. Cả hai trường hợp đều cần chính sách tương thích.

Với database dùng chung:

- Migration phải tương thích với tất cả phiên bản ứng dụng đang chạy trong version skew budget.
- Tránh xóa/đổi tên field khi còn ring cũ sử dụng.
- Dùng expand–migrate–contract: thêm cấu trúc mới, triển khai code tương thích, backfill/đối soát, rồi mới xóa cấu trúc cũ sau khi hết cửa sổ rollback và không còn consumer cũ.
- Migration có lock hoặc scan lớn cần được đo thời gian, tải và ảnh hưởng đến tenant khác.

Với database riêng từng tenant:

- Gắn schema version vào hồ sơ deployment target.
- Kiểm tra migration trước khi mở cửa sổ khách hàng.
- Chạy migration theo batch/concurrency cap để tránh quá tải control plane hoặc database service.
- Xác định rõ backup, restore và khả năng roll-forward nếu migration không thể rollback an toàn.

Rollback binary không tự rollback schema. Release plan phải ghi rõ schema tương thích ngược đến phiên bản nào và điều kiện được phép quay về binary cũ.

### 5.3. Event, queue và background worker

Trong thời gian ring lệch phiên bản, producer mới có thể phát event mà consumer cũ chưa hiểu. Cần:

- Giữ schema event tương thích, thêm field theo hướng additive.
- Version hóa event khi có thay đổi semantics.
- Consumer bỏ qua field không biết nếu an toàn.
- Có dead-letter queue, replay và quy trình xử lý message lỗi.
- Kiểm tra worker mới/cũ có thể cùng xử lý queue mà không tạo side effect trùng.
- Kiểm soát concurrency khi nhiều ring dùng chung broker.

Nếu event không tương thích ngược, cần nâng consumer trước producer hoặc dùng adapter/dual-publish có thời hạn. Không phát event mới tới tenant/worker cũ trước khi xác minh khả năng đọc.

### 5.4. Tương thích cấu hình và feature flag

Không dùng feature flag để che giấu một schema hoặc API không tương thích. Flag có thể bật/tắt hành vi nhưng không tự giải quyết binary cũ không parse được cấu hình mới.

Quản lý cấu hình theo:

- Schema config có version và validation.
- Default an toàn cho field mới.
- Capability check trước khi gửi config đến agent/tenant.
- Feature flag có owner, mục tiêu, thời hạn và trạng thái rollback.
- Kiểm tra config diff theo ring trước promotion.

## 6. Lập lịch rollout theo ring và maintenance window

### 6.1. Tách release orchestration khỏi lịch của từng tenant

Một fleet orchestrator nên quản lý release campaign ở cấp toàn hệ thống, còn scheduler quản lý cửa sổ riêng của từng tenant. Campaign xác định target version, gate, ring order và giới hạn rollout. Scheduler xác định tenant nào đủ điều kiện chạy tại thời điểm hiện tại.

Luồng tham khảo:

1. Tạo release campaign với artifact digest, target version, migration và release notes.
2. Chọn ring đầu tiên và tập tenant đủ điều kiện.
3. Loại tenant đang pin, freeze, có maintenance window chưa đến hoặc đang có incident.
4. Chạy preflight theo tenant/target.
5. Xếp lịch theo region/timezone và giới hạn concurrency.
6. Triển khai theo chiến lược workload đã chọn.
7. Đợi bake time và đánh giá gate cấp tenant, ring và fleet.
8. Promotion sang ring tiếp theo khi gate đạt.
9. Giữ tenant scheduled/pinned theo lịch hoặc chính sách riêng.
10. Kết thúc campaign khi tất cả target hoàn tất hoặc có disposition rõ ràng.

### 6.2. Giới hạn concurrency và blast radius

Không nên nâng cấp toàn bộ tenant đủ điều kiện cùng lúc. Giới hạn số deployment đồng thời theo:

- Capacity của control plane, registry, artifact store và pipeline.
- Tải migration trên database, queue và network.
- Số người trực có thể hỗ trợ sự cố.
- Số tenant cùng region/cell hoặc dùng chung dependency.
- Mức độ quan trọng và độ phức tạp của tích hợp.

Ví dụ, giới hạn tối đa 5 tenant mỗi cell trong một wave và tối đa 2 migration database nặng cùng lúc. Các giá trị phải được tính từ tải thực tế, không lấy làm mặc định chung.

### 6.3. Xử lý lịch trùng và blackout

Scheduler cần giải quyết:

- Hai release campaign cùng nhắm một tenant.
- Maintenance window trùng lịch backup, batch hoặc hoạt động nghiệp vụ lớn.
- Khách hàng thay đổi hoặc hủy cửa sổ sát giờ.
- Lịch địa phương có DST hoặc ngày nghỉ.
- Freeze period theo quý, cuối năm hoặc đợt kiểm toán.

Đặt lock theo deployment target và loại thao tác để tránh hai release đồng thời. Nếu cửa sổ bị hủy khi rollout chưa bắt đầu, reschedule. Nếu đã bắt đầu, theo runbook đưa deployment về trạng thái an toàn trước khi nhả lock.

## 7. Release gate ở cấp tenant và cấp ring

Một ring chỉ được promotion khi cả gate kỹ thuật lẫn gate khách hàng đạt.

### 7.1. Gate cấp tenant

- Artifact digest và target version đúng campaign.
- Cluster/instance, quota và dependency đủ capacity.
- Backup/snapshot hoặc cơ chế phục hồi đã xác minh nếu release cần.
- Schema/API/event tương thích với version hiện tại và rollback target.
- Maintenance window và approval còn hiệu lực.
- Health check, readiness, smoke test và metric nghiệp vụ đạt.
- Không có incident hoặc change freeze chặn rollout.

### 7.2. Gate cấp ring

- Tỷ lệ tenant hoàn tất và thành công nằm trong ngưỡng.
- Error rate, latency, restart, queue lag và dependency saturation không xấu vượt guardrail.
- Không có lỗi chung xuất hiện trên nhiều tenant cùng version.
- Ticket/support feedback và kết quả UAT không cho thấy regression nghiêm trọng.
- Đủ thời gian bake và số lượng tenant/traffic đại diện.
- Có đủ năng lực hỗ trợ ring tiếp theo.

### 7.3. Gate cấp fleet

Trước khi kết thúc release campaign, xác minh:

- Tất cả tenant đã ở target version hoặc có disposition hợp lệ: pinned, scheduled, deferred, failed hoặc unsupported.
- Không còn rollout ở trạng thái không rõ ràng.
- Version skew nằm trong chính sách hỗ trợ.
- Control plane, API, schema và event vẫn tương thích với các tenant còn ở phiên bản cũ.
- Release notes, customer communication và incident record đã được cập nhật.

Không coi campaign hoàn tất chỉ vì đa số tenant đã nâng cấp nếu vẫn còn tenant ở trạng thái failed không có owner hoặc kế hoạch xử lý.

## 8. Ví dụ chính sách ring và maintenance window

Ví dụ một SaaS quản lý đơn hàng có khách hàng ở nhiều khu vực:

| Ring | Phạm vi | Lịch | Promotion |
|---|---|---|---|
| R0 | Staging và tenant nội bộ | Ngay sau build | Smoke test, migration test và contract test đạt |
| R1 | 5 tenant pilot ở các workload khác nhau | Ngày đầu, theo lịch nội bộ | Bake 24 giờ và không có regression nghiêm trọng |
| R2 | 20 tenant early access | Theo region, concurrency giới hạn | Metric đạt, support không ghi nhận lỗi chung |
| R3 | Tenant standard | Wave theo cell trong 2–3 ngày | Mỗi wave pass trước khi mở wave tiếp theo |
| R4 | Tenant có maintenance window | Lịch đã xác nhận theo timezone | Preflight và approval đạt trong từng cửa sổ |
| R5 | Dedicated/LTS/pinned | Theo hợp đồng hoặc lịch riêng | Version còn support, security policy đạt |

Các con số và thời gian là ví dụ để thiết kế quy trình. Một tenant thuộc R4 có thể nâng cấp sau R3; điều đó không có nghĩa tenant R4 dùng artifact cũ hơn mãi mãi. Tenant R5 có thể nhận bản vá bảo mật riêng theo LTS, nhưng vẫn phải tuân version support và compatibility policy.

### 8.1. Ví dụ lịch tenant

| Tenant | Region/timezone | Ring | Cửa sổ | Version hiện tại | Target |
|---|---|---|---|---|---|
| `tenant-a` | APAC / Asia-Ho_Chi_Minh | R3 | Wave thứ Ba 02:00 UTC | 2026.10 | 2026.11 |
| `tenant-b` | EU / Europe-Berlin | R4 | Chủ nhật 01:00–02:00 local | 2026.09 | 2026.11 |
| `tenant-c` | US / America-New_York | R4 | Thứ Bảy 23:00–00:30 local | 2026.10 | 2026.11 |
| `tenant-d` | Dedicated / Asia-Singapore | R5 | Theo change approval | 2026.08 LTS | 2026.11 LTS patch |

Thời điểm minh họa cần được chuyển thành UTC khi lưu lịch cụ thể. Với lịch local, scheduler phải xử lý DST và xác nhận cửa sổ còn hợp lệ tại ngày chạy.

## 9. Ví dụ cấu hình ring policy và release campaign

Ví dụ YAML dưới đây mô tả policy khái niệm cho fleet orchestrator. Đây không phải Kubernetes API resource chuẩn; tên field cần được triển khai theo hệ thống quản lý release của tổ chức.

```yaml
releaseCampaign:
  id: orders-2026-11
  targetVersion: "2026.11"
  artifactDigest: "sha256:REPLACE_WITH_VERIFIED_DIGEST"
  compatibility:
    minimumControlPlane: "2026.08"
    supportedDataPlaneRange:
      - "2026.08"
      - "2026.11"
    schemaStrategy: expand-migrate-contract
  rollout:
    maxConcurrentTargets: 5
    maxConcurrentMigrationsPerCell: 2
    bakeTime: 24h
    failurePolicy: pause-ring
  rings:
    - name: internal
      order: 0
      selector:
        environment: internal
      approval: automatic
    - name: pilot
      order: 1
      selector:
        releaseOptIn: true
      approval: automatic-after-health-gate
    - name: standard
      order: 2
      selector:
        releaseChannel: stable
      approval: automatic-after-ring-gate
    - name: scheduled
      order: 3
      selector:
        maintenanceWindowRequired: true
      approval: customer-confirmation
    - name: dedicated
      order: 4
      selector:
        deploymentType: dedicated
      approval: change-record
```

Policy thực tế cần kiểm tra selector không chồng lấn ngoài ý muốn, tenant không bị bỏ sót, `supportedDataPlaneRange` là dải version thực sự đã kiểm thử và mọi ngoại lệ đều có owner. Không dùng chuỗi placeholder digest trong production.

### 9.1. Ví dụ hồ sơ pin

```yaml
tenantReleasePolicy:
  tenantId: tenant-d
  releaseChannel: lts
  pinnedVersion: "2026.08"
  pinReason: "Customer integration certification"
  approvedBy: "release-governance"
  effectiveFrom: "2026-11-01T00:00:00Z"
  expiresAt: "2026-12-15T00:00:00Z"
  requiredSecurityPatches:
    - "2026.08.4"
  nextTargetVersion: "2026.11"
```

Đây là ví dụ cấu trúc, không phải thông tin khách hàng thực. Pin phải có ngày hết hạn, security patch policy và phiên bản đích. Không để một tenant tiếp tục ở version cũ chỉ vì trường `pinnedVersion` tồn tại.

## 10. Promotion, hold, freeze và emergency rollout

### 10.1. Promotion

Promotion mở ring tiếp theo sau khi ring hiện tại có đủ bằng chứng:

1. Tỷ lệ target hoàn tất đạt ngưỡng.
2. Không có lỗi nghiêm trọng hoặc incident chung chưa được giải thích.
3. Metric kỹ thuật và nghiệp vụ đạt qua bake time.
4. Dependency và capacity còn headroom.
5. Tenant cần approval đã được xác nhận đúng lịch.
6. Version skew vẫn nằm trong budget.

Promotion có thể tự động ở ring rủi ro thấp và cần phê duyệt thủ công trước ring lớn hoặc ring regulated. Ghi lại người quyết định, timestamp, metric và release campaign version.

### 10.2. Hold và freeze

Hold dừng mở rộng ring hoặc tạm dừng target đang chờ điều kiện. Freeze là chính sách không bắt đầu release trong một khoảng thời gian, thường do khách hàng hoặc tổ chức quy định.

Phân biệt:

- Hold do metric: cần điều tra và có điều kiện resume.
- Hold do capacity: chờ hạ tải hoặc bổ sung tài nguyên.
- Freeze theo lịch: không được bắt đầu trong khoảng blackout đã khai báo.
- Customer hold: khách hàng yêu cầu hoãn hoặc approval chưa hoàn tất.
- Security hold: có lỗ hổng hoặc advisory khiến release artifact cần đánh giá lại.

Mỗi hold cần reason code, owner, thời điểm xem xét lại và điều kiện gỡ. Không xóa trạng thái hold chỉ để scheduler tiếp tục chạy.

### 10.3. Emergency security rollout

Khi có lỗ hổng nghiêm trọng, lịch ring thông thường có thể không đáp ứng thời gian khắc phục. Cần có quy trình emergency riêng:

- Xác định phiên bản và tenant bị ảnh hưởng.
- Xác minh bản vá, compatibility và blast radius.
- Thông báo theo hợp đồng và quy định áp dụng; nếu cần triển khai khẩn cấp, ghi rõ căn cứ và người phê duyệt.
- Ưu tiên tenant có exposure cao, nhưng vẫn kiểm tra health và rollback.
- Theo dõi từng wave với concurrency có kiểm soát.
- Ghi nhận tenant chưa thể nâng cấp, biện pháp giảm thiểu tạm thời và deadline.

Emergency không có nghĩa bỏ mọi release gate. Có thể rút ngắn bake time theo quyết định có thẩm quyền, nhưng phải có guardrail tối thiểu, bằng chứng kiểm thử và kế hoạch xử lý tenant bị pin.

## 11. Rollback trong môi trường nhiều ring

Rollback có thể áp dụng ở cấp tenant, wave, ring hoặc toàn fleet. Không mặc định lỗi ở một tenant yêu cầu rollback mọi tenant; cũng không được bỏ qua lỗi chung chỉ vì mới xuất hiện ở một ring nhỏ.

### 11.1. Chọn phạm vi rollback

| Phạm vi | Khi phù hợp | Điều kiện |
|---|---|---|
| Một tenant | Lỗi do cấu hình/tích hợp riêng | Phiên bản stable tương thích dữ liệu và tenant được cô lập |
| Một wave/cell | Lỗi tập trung ở một nhóm hạ tầng hoặc region | Các wave khác không có cùng exposure hoặc có thể tiếp tục an toàn |
| Một ring | Regression có liên quan tới cohort hoặc version chung | Dừng promotion và xác định tenant trong ring |
| Toàn fleet | Lỗi chung, bảo mật hoặc dữ liệu ảnh hưởng rộng | Có phương án phục hồi và compatibility cho toàn bộ target |

### 11.2. Quy trình rollback

1. Dừng promotion và đóng enrollment/queue rollout mới.
2. Xác định tenant, ring, region và version đang bị ảnh hưởng.
3. Kiểm tra khả năng rollback binary, schema, config và event.
4. Chuyển traffic hoặc workload về phiên bản an toàn theo chiến lược triển khai bên trong ring.
5. Theo dõi health, error rate, latency và dependency sau rollback.
6. Đối soát transaction, queue message, job và side effect.
7. Ghi release record, thông báo khách hàng liên quan và lập kế hoạch thử lại.

Nếu schema đã thay đổi theo cách không tương thích, rollback binary có thể không an toàn. Dùng roll-forward hoặc migration bù trừ theo runbook; không chạy migration down một cách tự động khi chưa biết tác động dữ liệu.

### 11.3. Tenant đang ở phiên bản cũ

Khi rollback ring mới, tenant chưa nâng cấp có thể tiếp tục ở version cũ. Cần kiểm tra control plane và dependency không vô tình gửi cấu hình/event mới tới tenant đó. Duy trì compatibility contract và routing theo capability/version.

## 12. Quan sát fleet và báo cáo release

Dashboard cần cho thấy tiến độ theo cả ring và tenant, không chỉ một con số phần trăm toàn fleet.

Metric gợi ý:

| Metric | Mục đích |
|---|---|
| `release_targets_total{ring,status}` | Tổng target theo ring và trạng thái |
| `release_duration_seconds{ring}` | Thời gian triển khai từng ring |
| `release_success_total{ring,version}` | Số lần release thành công |
| `release_failure_total{ring,reason}` | Lỗi theo ring và nguyên nhân |
| `release_paused_targets{reason}` | Target đang hold/freeze |
| `version_skew_targets{current_version}` | Số tenant ở từng phiên bản |
| `maintenance_window_missed_total` | Số lịch bị lỡ hoặc bị hủy |
| `rollback_total{scope,reason}` | Rollback theo phạm vi |
| `migration_duration_seconds` | Thời gian migration và ảnh hưởng capacity |

Tránh đưa raw tenant ID làm metric label nếu số tenant lớn vì cardinality. Dùng dashboard truy vấn chi tiết từ release database hoặc label theo ring/region/cell; tenant cụ thể có thể tra cứu bằng release record có kiểm soát quyền.

Release record nên lưu:

- Campaign ID, artifact digest, source commit và target version.
- Ring, tenant/target, region/cell và release channel.
- Maintenance window, timezone, approval và change record.
- Phiên bản trước/sau, schema version và migration result.
- Thời điểm bắt đầu/kết thúc, health gate và metric snapshot.
- Người hoặc automation đã promotion/hold/rollback.
- Lý do fail, incident, customer communication và hành động tiếp theo.

## 13. Bài thực hành: nâng cấp tenant theo ring và lịch riêng

Thực hiện trong staging hoặc fleet sandbox có tenant giả lập. Không thay đổi lịch bảo trì hoặc phiên bản của khách hàng production.

1. **Tạo fleet mẫu.** Tạo ít nhất 12 tenant giả lập, phân bố ở nhiều region, loại deployment và mức độ sẵn sàng khác nhau.
2. **Định nghĩa ring.** Tạo Internal, Pilot, Standard, Scheduled và Dedicated/Pinned; xác định selector và owner.
3. **Định nghĩa policy khách hàng.** Gán maintenance window theo timezone, blackout, approval và release channel cho từng tenant.
4. **Tạo release campaign.** Chọn artifact digest, target version, compatibility range, migration và concurrency cap.
5. **Chạy ring nội bộ.** Deploy, kiểm tra health, schema và API contract; ghi release record.
6. **Chạy pilot.** Chọn tenant đại diện, quan sát metric và phản hồi; chỉ promotion khi bake gate đạt.
7. **Chạy standard waves.** Giới hạn số tenant/cell, kiểm tra capacity và pause khi có regression.
8. **Xử lý scheduled tenant.** Mô phỏng khách hàng hủy cửa sổ; xác minh scheduler reschedule và không triển khai ngoài lịch.
9. **Xử lý pinned tenant.** Pin một tenant có expiry, áp dụng security patch bắt buộc và xác minh cảnh báo trước ngày hết hạn.
10. **Kiểm tra version skew.** Chạy control plane mới với agent cũ; xác minh API/config/event tương thích trong dải hỗ trợ.
11. **Diễn tập rollback.** Tạo lỗi ở một tenant và lỗi chung ở một wave; chọn phạm vi rollback thích hợp, đối soát dữ liệu và giữ tenant chưa nâng cấp an toàn.
12. **Đóng campaign.** Xác định target hoàn tất, scheduled, pinned, deferred và failed; bảo đảm mọi trạng thái có owner và kế hoạch.

Bảng ghi nhận:

| Chỉ số | Kết quả |
|---|---|
| Số tenant theo ring | … |
| Release channel và version pin | … |
| Maintenance window/timezone | … |
| Số approval hoàn tất/chờ | … |
| Concurrency tối đa theo cell | … |
| Thời gian mỗi ring và bake time | … |
| Số target success/fail/paused/deferred | … |
| Version skew lớn nhất | … |
| Compatibility test control/data plane | … |
| Migration và queue/event result | … |
| Số lần reschedule hoặc missed window | … |
| Phạm vi rollback và thời gian phục hồi | … |
| Tenant còn pinned và expiry | … |
| Release record còn thiếu owner/action | … |

**Tiêu chí hoàn thành:** người học phân ring có lý do; triển khai đúng maintenance window và approval; giữ tenant pin trong version support; chứng minh control plane/data plane và schema tương thích trong version skew; giới hạn concurrency; và rollback đúng phạm vi mà không làm tenant chưa nâng cấp bị ảnh hưởng.

## 14. Checklist vận hành Ring Deployment

- [ ] Ring có tiêu chí thành viên, owner và thứ tự rõ ràng.
- [ ] Ring, release channel và version pin được quản lý thành các thuộc tính riêng.
- [ ] Tenant có maintenance window được lưu kèm timezone, blackout và approval.
- [ ] Scheduler xử lý DST, lịch trùng, hủy lịch và reschedule.
- [ ] Pin có lý do, người phê duyệt, expiry, security patch policy và target tiếp theo.
- [ ] Có version support policy và giới hạn version skew.
- [ ] Control plane, API, config, schema và event tương thích với các phiên bản còn được hỗ trợ.
- [ ] Migration theo expand–migrate–contract và có kế hoạch backup/restore hoặc roll-forward.
- [ ] Concurrency được giới hạn theo cell, dependency và năng lực hỗ trợ.
- [ ] Có gate cấp tenant, ring và fleet; phân biệt Pass/Fail/Hold.
- [ ] Có quy trình emergency security rollout và ngoại lệ được audit.
- [ ] Có lựa chọn rollback scope và đối soát dữ liệu/side effect.
- [ ] Dashboard theo dõi tiến độ, version skew, lỗi, pin và maintenance window.
- [ ] Mọi tenant chưa hoàn tất có trạng thái, owner và kế hoạch xử lý.

**Nguyên tắc vận hành:** ring xác định khách hàng nào được nâng cấp và khi nào; release channel xác định loại bản phát hành; version pin xác định phiên bản được giữ trong thời hạn cho phép. Hãy quản lý ba quyết định riêng biệt, duy trì compatibility trong thời gian fleet lệch phiên bản và chỉ promotion khi cả health gate lẫn điều kiện của khách hàng đều đạt.
