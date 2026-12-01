# Chuyển khỏi bản canary hoặc thu hẹp tập người dùng thử nghiệm

Một dịch vụ thanh toán đang đưa phiên bản mới lên production theo canary 5%. Lúc 09:14, tỷ lệ giao dịch không hoàn tất ở nhóm nhận phiên bản mới tăng lên 9%, trong khi nhóm đối chứng chỉ khoảng 0,4%. Release controller đã ngừng tăng tỷ trọng lên 20%. Người điều phối hỏi: **“Đã pause rồi, tại sao khách hàng vẫn lỗi?”**

Vì **pause promotion** chỉ ngăn mở rộng tiếp xúc. Những phiên, kết nối, request và tác vụ đã vào bản canary vẫn có thể thực thi. Để giảm hại thực tế, đôi khi phải **chuyển lưu lượng mới về bản ổn định, thu hẹp nhóm đủ điều kiện nhận tính năng, drain phiên hoặc worker an toàn và xử lý dữ liệu đã phát sinh**. Nhưng chuyển hết về bản cũ cũng không đương nhiên an toàn: bản ổn định có thể không đủ capacity, không hiểu dữ liệu canary đã ghi, hoặc việc thay route có thể gây mất session và giao dịch trùng.

Bài **“Chuyển khỏi bản canary hoặc thu hẹp tập người dùng thử nghiệm”** thuộc chương **Ứng phó thay đổi** của module **DEVOPS_INCIDENT_MANAGEMENT**. Bài trình bày cách giới hạn blast radius từ một rollout đang gây sự cố, phối hợp Incident Command, phân cấp tác động, giảm thiểu, xác minh khôi phục theo người dùng, truyền thông, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

> **Nguyên tắc:** Khi tín hiệu canary không đạt guardrail, ưu tiên **ngừng tăng tiếp xúc và giảm tác động lên người dùng theo cách an toàn**. Phải tách ba việc: giữ rollout không tăng, chuyển những yêu cầu phù hợp khỏi bản canary, và xác minh những luồng/tác dụng phụ đã tiếp xúc có được xử lý đúng.

Toàn bộ tên dịch vụ, mốc thời gian, số liệu, truy vấn và kế hoạch trong bài là **ví dụ minh họa**. Đây không phải chỉ thị vận hành production cho một nền tảng cụ thể; mọi thao tác routing, config, dữ liệu hoặc phiên người dùng cần được kiểm tra quyền, chính sách và runbook thực tế.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **pause rollout, stop promotion, reduce weight, shift traffic, disable/retarget feature flag, drain, rollback và abort**.
2. Xác định **ai thực sự nhận bản canary** qua routing, cohort, session, feature flag, background job và client-side assignment.
3. Quyết định khi nào **ngăn tăng**, **thu hẹp**, **rút hết traffic mới** hay **giữ cohort cũ đến safe checkpoint** theo tác động người dùng và rủi ro dữ liệu.
4. Ước tính tỷ trọng lưu lượng, capacity của bản ổn định, tải phụ thuộc, retry và backlog khi dịch chuyển traffic.
5. Phân tích tính tương thích của state/session/cache/event/schema trước khi yêu cầu chuyển toàn bộ về bản cũ.
6. Thiết lập guardrail bằng SLI theo phiên bản/cohort, mẫu số, traffic, tín hiệu dữ liệu và điều kiện dừng.
7. Thực hiện kiểm soát có audit, owner, thời điểm, expected signal và fallback dưới Incident Command.
8. Xác minh sự dịch chuyển **thực tế** ở gateway/SDK/instance và tác động tới người dùng thay vì chỉ nhìn control plane.
9. Truyền thông đúng trạng thái partial mitigation, giao hậu quả tồn và thiết kế diễn tập/postmortem để lần sau rút canary nhanh hơn.

## 2. Từ điển thao tác: “rời canary” nghĩa là gì?

| Thao tác | Tác động trực tiếp | Điều không tự bảo đảm |
|---|---|---|
| **Pause rollout** | Dừng quy trình tiến tới bước promotion kế tiếp | 5% traffic hiện tại vẫn có thể đến canary |
| **Stop promotion** | Ngăn chuyển artifact tới vùng/cohort/stage tiếp theo | Pod/instance canary đã phục vụ vẫn tồn tại |
| **Reduce traffic weight** | Hạ phần request mới đến backend canary theo rule | Sticky session, kết nối cũ hoặc job nền tự ngừng |
| **Shift new traffic off canary** | Chuyển request mới đến nhóm ổn định hoặc đường an toàn | Nhóm đích đủ capacity và đọc đúng dữ liệu canary |
| **Retarget feature flag** | Thu hẹp nhóm được phép thực thi tính năng canary | Quy tắc allowlist hay cache SDK không tiếp tục bật |
| **Disable feature flag** | Tắt nhánh tính năng theo cơ chế hệ thống | Side effects, đơn hàng và session trước đó được đảo ngược |
| **Drain canary** | Ngừng cấp việc mới, để in-flight work kết thúc hoặc chuyển có kiểm soát | Mọi phiên đều có safe handoff, không có timeout |
| **Rollback artifact** | Redeploy/reselect binary hoặc image cũ | Schema, dữ liệu, event và client đều tương thích |
| **Abort deployment** | Cố dừng workflow đang chạy theo ngữ nghĩa công cụ | Phần đã apply được khôi phục nguyên tử |
| **Degraded/read-only mode** | Cô lập đường ghi nguy hiểm, giữ dịch vụ thiết yếu | Người dùng không bị hạn chế chức năng |

Những thao tác có thể được kết hợp; **không có quan hệ một–một giữa một nút trên giao diện và kết quả cho người dùng**. Ở vài hệ thống, stop rollout chỉ chặn CI/CD, còn service mesh hoặc load balancer vẫn route tới canary. Ở hệ thống khác, tắt một flag có thể đủ để ngăn nhánh lỗi mà không cần đổi Pod.

### 2.1. Ngừng mở rộng không đồng nghĩa rút hết lưu lượng

Ví dụ canary nhận 5% request. Sau pause, 5% ấy tiếp tục lỗi. Nếu điều kiện an toàn cho phép, traffic weight có thể được đưa xuống 0% đối với **request mới**, nhưng in-flight request, client session bám đích hoặc queue worker đã nhận tác vụ vẫn phải được quản lý riêng.

### 2.2. Rút lưu lượng không nhất thiết rollback binary

Có thể giữ các Pod canary tạm thời để điều tra và giữ bằng chứng, nhưng không route traffic người dùng mới vào chúng. Điều đó khác với triển khai bản cũ lên đúng Pod, xóa Pod hoặc revert cả release. **Không xóa bằng chứng hoặc tài nguyên stateful theo phản xạ**, nhất là khi cần phân tích dữ liệu đã ghi.

### 2.3. Thu hẹp thử nghiệm và rút khỏi canary khác nhau

- **Thu hẹp:** từ 10% còn 1% nhóm được chọn, hoặc chỉ giữ test traffic không phải khách hàng thật, nếu cần và được phép.
- **Rút hoàn toàn khỏi khách hàng:** đưa trọng số routing về 0 cho production user, hoặc đặt flag fail-closed theo thiết kế có kiểm chứng.
- **Giữ canary cô lập:** phục vụ synthetic/internal test trong môi trường hay cohort kiểm soát, không được diễn giải là vẫn cho khách hàng chịu lỗi để nghiên cứu.

Khi có rủi ro dữ liệu nghiêm trọng, việc cố giữ một cohort lỗi để có đối chứng thường **không phù hợp**. Mục tiêu chính là giảm tác hại, không phải tối ưu chất lượng thử nghiệm trong sự cố.

## 3. Bức tranh luồng traffic và ba mặt phẳng điều khiển

~~~mermaid
flowchart TD
    U["Người dùng / API client"] --> E["Ingress / Gateway / Service Mesh"]
    E -->|Stable traffic| S["Stable pool: version A"]
    E -->|Canary traffic| C["Canary pool: version B"]
    U --> F["Flag evaluation / targeting"]
    F --> C
    S --> D["Dữ liệu / Cache / Message Bus"]
    C --> D
    C --> W["Background jobs / Events"]
    W --> D
    P["CI/CD rollout controller"] -. "promote / pause" .-> C
    R["Routing control plane"] -. "weights / rules" .-> E
    G["Feature control plane"] -. "rules / revisions" .-> F
    O["SLI / trace / user journey / business invariants"] -. "Quan sát" .-> U
    O -. "Quan sát" .-> S
    O -. "Quan sát" .-> C
~~~

Trong thực tế, ba mặt phẳng thay đổi khác nhau:

1. **Release plane:** kiểm soát artifact nào được triển khai, số replica, canary promotion và rollback image.
2. **Traffic/assignment plane:** quyết định request hoặc user nào nhận đường stable/canary qua weights, headers, cookies, consistent hashing, gateway/mesh, hoặc feature flags.
3. **Data/state plane:** nơi request, session, message và giao dịch được ghi; thường dùng chung cho stable và canary, không tự rollback khi đổi route.

Không nên dùng thông báo **rollout paused** làm bằng chứng **routing weight 0**, và càng không nên coi nó là bằng chứng **dữ liệu an toàn**.

### 3.1. Tên nhãn thay đổi theo nền tảng

“Canary” có thể là Pod deployment, region mới, image digest, feature flag, phiên bản API, service mesh subset, dark launch, mobile cohort hay cloud function alias. Cơ chế rút khỏi canary khác nhau. Trước thao tác, cần xác định **đường quyết định exposure thật**; không sao chép hướng dẫn của nền tảng khác.

## 4. Các lý do phải giới hạn canary giữa một incident

| Nhóm tín hiệu | Ví dụ | Hướng phản ứng ban đầu |
|---|---|---|
| **SLI lỗi theo cohort** | Error rate hoặc checkout failure ở B cao hơn A rõ rệt | Dừng promotion; xem khả năng route khỏi B |
| **Rủi ro dữ liệu** | B ghi sai số dư, trạng thái đơn, hoặc phát webhook trùng | Bảo vệ đường ghi ngay, Data Owner tham gia; không giữ test users |
| **Tải phụ thuộc tăng bất thường** | Retry B làm payment provider hoặc DB nghẽn | Chặn mở rộng, load-shed an toàn, chuyển traffic nếu A chịu được |
| **Chỉ số canary không đáng tin** | Metric bị mất, nhãn version sai, không có mẫu số | Giữ promotion, thu bằng chứng khác, không tuyên bố pass |
| **Lỗi giới hạn theo vùng/tenant** | Chỉ vùng A hoặc tenant T nhận B có timeout | Khoanh vùng route/flag, kiểm tra user journey từng nhóm |
| **Regression nghiệp vụ âm thầm** | HTTP 200 nhưng tính phí sai | Giảm/đóng flow nguy hiểm và đối soát; không dựa vào HTTP SLI |
| **Thay đổi đồng thời làm rủi ro tăng** | Provider suy giảm và canary tăng retries | Dừng rollout, cân nhắc hành động giảm tải/đảo policy |
| **Không đủ năng lực dự phòng** | Stable pool chưa sẵn sàng nhận thêm tải | Giới hạn tác hại an toàn, scale/warm-up có kiểm chứng trước shift |
| **Môi trường đã đổi khác giả định** | A không đọc được event/schema do B ghi | Không shift/rollback mù; cân nhắc compatibility bridge/degrade |

Không cần biết root cause đầy đủ mới được **dừng promotion có khả năng mở rộng lỗi**. Nhưng trước hành động có thể phá dữ liệu hoặc gây overload vùng ổn định, phải đạt safety gate tương ứng.

### 4.1. Tác động phân đoạn nhỏ vẫn có thể nghiêm trọng

Canary chỉ ở 1% users không đồng nghĩa tác động nhỏ về hậu quả: nhóm ấy có thể chứa khách hàng doanh nghiệp, thanh toán lớn hoặc luồng bắt buộc. Mức SEV căn cứ **mức độ ảnh hưởng và rủi ro**, không dựa riêng vào một tỷ lệ rollout.

## 5. Xác nhận canary có thực sự gây lỗi hay chỉ trùng thời điểm

Một rollout mới xuất hiện gần incident là **ứng viên cần điều tra**. Hãy giữ ba loại ghi chép:

- **Fact:** “Các request mang nhãn version B tại vùng A có tỷ lệ thất bại cao trong cửa sổ X, mẫu số Y.”
- **Hypothesis:** “B thay retry policy làm provider bị quá tải và tăng timeout.”
- **Unknown:** “Cohort A và B có cùng cấu trúc giao dịch/tải không? Cấu hình version có được gắn đúng mọi request không?”

### 5.1. Các dấu hiệu liên hệ có trọng lượng

1. **Time alignment:** lúc B thực nhận traffic trước lúc lỗi, có xét độ trễ telemetry, cache và batch.
2. **Exposure alignment:** nhóm chịu lỗi thật sự đi qua B/flag, không chỉ trùng vùng.
3. **Mechanistic plausibility:** trace, code/config diff và tình trạng dependency giải thích được lỗi.
4. **Differential evidence:** stable A và canary B khác nhau trong nhóm so sánh đủ điều kiện.
5. **Intervention evidence:** sau khi hạn chế B, tín hiệu mong đợi cải thiện với đủ traffic, không có nhiều can thiệp gây nhiễu.
6. **Alternative explanations:** provider, DB, routing, traffic mix và đồng hồ có thể ảnh hưởng cả hai nhóm.

Không đợi kết luận nhân quả hoàn chỉnh nếu có thể an toàn ngừng promotion hoặc vô hiệu hóa một nhánh gây hại. Nhưng đừng biến “canary sau đó lỗi” thành lời quy trách nhiệm người deploy.

### 5.2. Stable không hoàn toàn là nhóm đối chứng

Stable và canary có thể khác vùng, loại tenant, cookie affinity, phiên bản client, cache warm-up, lượng traffic hoặc kích thước đơn. **Tỷ lệ lỗi không thể so sánh trực tiếp** nếu nhóm B chỉ chứa các giao dịch phức tạp. Có thể cần tách theo hành trình, region, thiết bị, tier khách hàng và thời gian tương ứng.

## 6. Đo SLI theo canary mà không để số liệu đánh lừa

Một tín hiệu thích hợp thường gắn với **hành trình người dùng đủ điều kiện**, không chỉ request HTTP 200.

| Chỉ số | Giá trị khi triage | Nguy cơ diễn giải sai |
|---|---|---|
| **Business success rate** | Đơn/checkout hợp lệ thành công và đúng trạng thái | Một giao dịch bị retry có thể bị đếm nhiều lần |
| **HTTP 5xx/429** | Nhận diện lỗi hạ tầng/rate limit | HTTP 200 có thể chứa business error |
| **Latency p95/p99** | Nhận diện đuôi chậm của bản mới | Mẫu nhỏ và histogram khác buckets gây sai |
| **Request/eligible count** | Biết cỡ mẫu và hiệu quả routing | Không traffic không phải là 100% thành công |
| **Error rate by version/region/tenant** | Tìm cohort bị ảnh hưởng | Mất nhãn hoặc tăng cardinality khiến telemetry thiếu |
| **Dependency saturation** | Phân biệt B lỗi trực tiếp và B làm quá tải bên ngoài | Provider cũng có thể suy giảm độc lập |
| **Invalid state/duplicates** | Phát hiện thiệt hại dữ liệu không hiện trên HTTP | Cần nguồn tính đúng và đối soát |
| **Queue lag, DLQ, retry volume** | Bắt lỗi bất đồng bộ sau khi ngừng routing | Không nên gộp một message thành nhiều sự kiện độc lập |
| **Client/synthetic checks** | Phát hiện lỗi trước gateway hoặc khi mất request | Synthetic chưa đủ đại diện mọi hành trình |

### 6.1. Tại sao mẫu số quan trọng?

Ví dụ trong 5 phút, B xử lý 400 giao dịch đủ điều kiện, trong đó 36 lỗi: tỷ lệ lỗi B = 36/400 = **9%**. A xử lý 7.600 giao dịch, có 30 lỗi: tỷ lệ lỗi A = 30/7.600 ≈ **0,395%**. Đây là tương phản đáng xem nhưng vẫn cần kiểm tra phân đoạn, định nghĩa “giao dịch”, retry, và độ mới telemetry.

Nếu sau shift B chỉ nhận 2 giao dịch và đều thành công, tỷ lệ thành công 100% từ mẫu 2 **không chứng minh bản B đã được sửa**. Khi B nhận 0 request, tỷ lệ phải được hiển thị **không có mẫu**, không được tự điền 100%.

### 6.2. Canary error không phải toàn bộ incident impact

Số lỗi của B có thể giảm về 0 vì traffic đã được chuyển khỏi B. Khi đó cần đo **tổng good events của người dùng**, lỗi ở A, lượng traffic toàn hệ thống và kênh client/support. Một tổng quan đúng là: **“Đã ngừng exposure mới tới B và luồng người dùng đã phục hồi/hoặc chưa ở các phân đoạn X/Y”**, chứ không phải “B hết bug”.

### 6.3. Có nên dùng SLO/error budget để quyết định?

SLO và error budget giúp xem mức độ tin cậy dài hạn và chính sách phát hành. Nhưng một canary làm sai dữ liệu trong 20 giao dịch vẫn có thể cần dừng khẩn dù SLO 30 ngày còn đạt. Ngược lại, SLO 30 ngày vẫn thấp do incident trước **không chứng minh** canary hiện tại đang gây lỗi. Quyết định cần dựa trên **tác động hiện tại, rủi ro và guardrail theo nhóm**.

## 7. Cách xác định cohort và phép gán canary thực tế

Có nhiều cách chọn canary:

| Cơ chế | Đơn vị gán | Điều dễ bị hiểu nhầm |
|---|---|---|
| **Weighted random routing** | Request hoặc kết nối | 5% weight không đảm bảo đúng 5% users |
| **Sticky cookie/session** | Session hoặc user | Người dùng đã vào B có thể tiếp tục ở B sau weight=0 |
| **Consistent hashing** | User ID, tenant ID hoặc key | Đổi weights/nodes có thể đổi tập keys không đều |
| **Header-based routing** | Request có header hoặc client version | Client vẫn gửi header canary dù global weight=0 |
| **Tenant allowlist** | Tenant được chỉ định | Tỷ lệ traffic của tenant có thể vượt rất xa tỷ lệ tenants |
| **Feature-flag percentage** | Bucket theo hashed identity, đôi khi không có identity | 10% users không bằng 10% requests, quy tắc ưu tiên khác |
| **Regional canary** | Toàn vùng/zone/cluster | Load profile và phụ thuộc có thể khác stable |
| **Mobile app release** | Thiết bị/người dùng cập nhật | Không thể ép toàn bộ thiết bị rollback binary ngay |
| **Async worker canary** | Consumer shard, job queue, task assignment | Đổi HTTP route không dừng worker đang xử lý |

### 7.1. Một user có thể thấy cả B lẫn A

Nếu routing mỗi request, cùng một người dùng có thể:
- Đăng nhập qua A.
- Bắt đầu checkout qua B.
- Xem kết quả qua A.

Nếu A không đọc được state B ghi, việc chuyển khỏi B có thể **tăng lỗi sau khi shift**. Có thể cần giữ affinity tới khi giao dịch kết thúc, đưa ra đường tương thích hoặc tạm ngừng flow ghi mới để tránh dữ liệu sai.

### 7.2. Đếm user, request và transaction riêng

Ví dụ canary là **5% users** nhưng nhóm ấy có tần suất giao dịch gấp ba nhóm còn lại. Nếu 5% users tạo 15% tổng giao dịch, số yêu cầu ảnh hưởng nhiều hơn “5%”. Ngoài ra retries có thể làm request count tăng khi lỗi, gây bias. Phân tích cần chỉ rõ **mẫu số nào được dùng**.

### 7.3. Thu hẹp tập thử nghiệm không phải đổi ngẫu nhiên giữa incident

Nếu điều kiện cho phép giữ kiểm chứng, nên chọn cohort được xác định rõ, có đủ quyền/đồng ý nếu thích hợp và có telemetry. Không tùy tiện di chuyển lỗi từ nhóm này sang nhóm khác để “cho đều”. Với lỗi an toàn/dữ liệu, **không duy trì thử nghiệm trên khách hàng bị ảnh hưởng** chỉ để tăng mẫu.

## 8. Quyết định: pause, reduce, route-off hay rollback?

Một chuỗi câu hỏi hữu ích:

1. **Bản B có đang tiếp tục được promotion?** Nếu có và an toàn, chặn mở rộng ngay theo runbook.
2. **Người dùng đã nhận B còn chịu lỗi?** Nếu có, pause chưa đủ; cần điều chỉnh exposure/mitigation.
3. **Chuyển request mới về A có an toàn với dữ liệu và hợp đồng hiện tại?** Nếu chưa biết, gọi Data Owner và kiểm tra.
4. **A có đủ năng lực nhận tải của B không?** Đánh giá capacity và phụ thuộc.
5. **Có phiên/tác vụ không thể chuyển ngay?** Đặt safe drain/checkpoint và chính sách degraded.
6. **Có thể tắt riêng feature lỗi thay vì đổi toàn traffic?** Nếu an toàn, cân nhắc scoped flag-off.
7. **Nếu shift thất bại thì làm gì?** Phương án dừng, fallback, quan sát.
8. **Ai quyết định và kiểm chứng?** IC điều phối, owner hành động được phép, người xác nhận dữ liệu.

### 8.1. Tình huống thường ưu tiên route-off nhanh

- B đang gây 5xx/latency rõ, A đủ capacity, không đổi schema/data/event, route-off được diễn tập.
- B đang gọi provider quá nhiều vì retry bug, giảm traffic tới B giúp bảo vệ phụ thuộc và các luồng khác.
- Canary là tính năng phụ có đường tắt được kiểm chứng và không có side effect dữ liệu không đảo được.

### 8.2. Khi không được shift mù

- A không hiểu dữ liệu B đã ghi.
- B đã tạo session/transaction không thể tiếp tục trên A.
- A hoặc vùng đích không đủ capacity.
- Có rủi ro hai writer, split-brain hoặc cross-region replication lag.
- Routing change có thể làm suy giảm thêm vùng đang khỏe.
- Đang có migration/backfill và đường đọc/ghi không tương thích.
- Không có telemetry để xác minh hiệu quả trong khi nguy cơ dữ liệu cao.

Trong các tình huống này, có thể dùng **flag-off an toàn, read-only, load shedding, compatibility patch hoặc drain tới checkpoint**; không phải lựa chọn duy nhất là chờ root cause đầy đủ.

## 9. Toán đơn giản của traffic weights và giới hạn suy luận

Giả sử 20.000 request/phút đang tới một gateway, cấu hình 5% traffic tới B và 95% tới A. Nếu router cân đều theo request và tải ổn định:

\[
R_B = 20\,000 \times 0{,}05 = 1\,000\ \text{request/phút}
\]

\[
R_A = 20\,000 \times 0{,}95 = 19\,000\ \text{request/phút}
\]

Khi weight B về 0, về mặt lý thuyết A có thể phải nhận thêm 1.000 request/phút, tăng từ 19.000 lên 20.000 (**xấp xỉ 5,26% so với tải cũ của A**).

Nhưng thực tế có thể khác do:
- Session affinity và long-lived connections.
- Request retry/redirect và upstream cache.
- B xử lý request dài hơn và làm tích tụ hàng đợi.
- Router gán theo connection, user hoặc shard thay vì request.
- Traffic có tính chu kỳ; A và B không cùng capacity.
- Hệ thống phía sau có giới hạn connection, rate hoặc quota.
- Một số request fail ở ingress không tới cả A lẫn B.

**Weight là ý định điều khiển**, không phải số lượng request đã tiếp xúc chính xác.

### 9.1. Ví dụ canary 2% vẫn làm DB quá tải

Nếu mỗi request B tạo 4 lần gọi DB do retry, còn A chỉ tạo 1, traffic B = 2% có thể đóng góp phần tải DB cao hơn 2%. Với 10.000 giao dịch/phút:

\[
Q_{\text{DB}} \approx 9\,800 \times 1 + 200 \times 4 = 10\,600\ \text{DB calls/phút}.
\]

Nếu không có retry của B, mức tương ứng là 10.000 calls/phút. Canary chỉ 2% nhưng làm tăng **6% tổng lượt gọi DB** trong giả định này. Ở gần điểm bão hòa, mức tăng đó có thể gây hiệu ứng phi tuyến. Không suy ra chính xác số cuộc gọi từ trọng số nếu chưa có trace/metrics.

### 9.2. Bảng capacity trước khi shift

| Thành phần | Cần xác minh | Nếu không đạt |
|---|---|---|
| **Stable pool A** | RPS đã dùng, headroom, CPU/memory/thread/pod, warm-up | Scale/warm-up có kiểm soát hoặc giảm tải |
| **Gateway/mesh** | Weight/generation, health target, drain, connection limits | Không shift 100% trong một bước chưa được thử |
| **Database** | Active/waiting connections, IOPS, queries, replica lag | Giới hạn concurrency/traffic, ưu tiên luồng trọng yếu |
| **Provider bên ngoài** | Quota/rate, latency, retry budgets | Load shed, backoff, fallback theo hợp đồng |
| **Queue/worker** | Consumer lag, in-flight tasks, DLQ và format | Drain/checkpoint/adapter trước chuyển job |
| **Region đích** | Routing, session locality, RPO/replication, writer fencing | Không chuyển ghi thiếu nhất quán |
| **Telemetry** | Sample, traffic và SLI theo phiên bản/tenant/region | Giữ giới hạn và thiết lập đo trước khi mở rộng |

Một thao tác route-off được kiểm tra tốt nên có **dự báo chiều thay đổi của tải** và **stop condition** nếu A hoặc phụ thuộc suy giảm.

## 10. Sticky sessions, kết nối dài và drain an toàn

Chuyển weight B về 0 thường chỉ ảnh hưởng **phép chọn đích mới**. Những luồng sau có thể tiếp tục trên B:

- TCP/gRPC/WebSocket connection giữ lâu.
- HTTP keep-alive connection đã thiết lập theo backend.
- Session cookie pin tới B.
- Request dài, upload/download, streaming response.
- Transaction đang giữa nhiều bước.
- In-flight background job/worker đã lấy task.
- Client SDK cache kết quả flag assignment.

### 10.1. Ba trạng thái cần phân biệt

- **No new assignments:** không thêm request/session/job mới tới B.
- **Draining:** chờ hoặc chuyển những công việc đã vào B theo quy tắc an toàn.
- **Quiescent:** không còn tác vụ cần phục vụ ở B trong phạm vi xác minh.

Nếu B không nhận request mới nhưng còn 17 WebSocket sessions, không được công bố “0 người dùng còn ở B”. Cần tiêu chí tính cả connection và application-level work, không chỉ request counter.

### 10.2. Nguyên tắc drain

1. Ngừng tạo assignment mới.
2. Đếm in-flight requests, sessions, jobs theo phiên bản, không chỉ số Pod.
3. Chọn thời hạn drain theo service contract và nguy cơ tác động.
4. Với request idempotent, có thể retry theo chính sách.
5. Với giao dịch có side effect, **không retry mù** khi chưa biết đã commit.
6. Nếu drain không kết thúc, người có quyền đánh giá stop/compensate/fallback.
7. Sau khi B không còn nhận việc mới, tiếp tục kiểm tra dữ liệu và downstream.

### 10.3. Session affinity và backend compatibility

Nếu A không hiểu session B, hủy affinity để ép về A có thể làm user đăng xuất, mất giỏ hàng hoặc xử lý sai thanh toán. Có thể cần:
- Compatible session decoder.
- Sticky session ngắn có kiểm soát cho phiên cũ đến mốc an toàn.
- Cơ chế chuyển session được thử.
- Tạm vô hiệu hóa ghi mới/checkout ở luồng rủi ro.
- Hướng dẫn người dùng có xác nhận nghiệp vụ.

Không giữ phiên trên B vô hạn nếu chính phiên đó đang làm sai dữ liệu; Data Owner và technical lead phải cân bằng rủi ro.

## 11. Feature flags: thu hẹp cohort không chỉ đổi percentage

Một rule phổ biến có thể có nhiều tầng:

~~~text
flag: checkout-new-flow
global enabled: true
denylist: users with incompatible client -> false
internal allowlist: test team -> true
enterprise allowlist: tenant-T -> true
percentage rollout: 10% of remaining eligible identities
fallback on SDK failure: false
~~~

Nếu giảm percentage từ 10% về 0%, **tenant-T và internal allowlist vẫn nhận true**, nếu thứ tự trên là quy tắc thực. Để rút canary, phải hiểu **evaluation precedence** của nền tảng đang dùng và các nhánh fallback.

### 11.1. Rủi ro thay đổi cohort trong lúc giao dịch chạy

Tắt flag giữa quy trình có thể:
- Khiến bước đầu do B tạo, bước cuối do A xử lý.
- Thay logic tính tiền hoặc thuế giữa checkout.
- Bỏ một field mới mà giao dịch đã cần.
- Thay endpoint/provider khi giao dịch chưa có kết quả.
- Đổi trạng thái retry nhưng client đã gửi yêu cầu.

Cần thiết kế **assignment boundary**: cố định version theo transaction khi cần, hoặc có đường chuyển tương thích. Với tình huống đang làm sai dữ liệu, phải ưu tiên chặn side effect và có kế hoạch xử lý giao dịch chưa rõ.

### 11.2. SDK cache và nhóm không online

Flag-off control plane không đảm bảo mọi mobile/offline SDK nhận ngay. Có thể cần server-side enforcement, compatibility fallback hoặc giới hạn API để bảo vệ người dùng chưa đồng bộ; các biện pháp đó cũng phải được kiểm tra quyền, nghiệp vụ và dữ liệu.

### 11.3. Kiểm chứng cohort theo ba tập

- **Declared:** rule/targeting nhắm ai theo control plane.
- **Evaluated:** SDK/runtime thực trả true cho ai và revision nào.
- **Exposed:** request/giao dịch nào thật sự chạy nhánh mới.

Không dùng số lượng người có flag true làm proxy tuyệt đối cho số giao dịch bị tác động, hoặc ngược lại.
## 12. Traffic shifting tại ingress, load balancer và service mesh

Với canary được thực hiện bằng routing, một thao tác thường là **thay đổi tỷ trọng** từ B về A. Tuy nhiên, lớp đặt rule và cơ chế gán request quyết định tác dụng thực.

| Lớp routing | Điều cần xác minh | Rủi ro đặc trưng |
|---|---|---|
| **Ingress / API gateway** | Route precedence, header/cookie matcher, target group, weight, reload generation | Route ưu tiên cao vẫn gửi request vào B |
| **L7 service mesh** | VirtualService/route rule, subset labels, service discovery, sidecar config | Proxy chưa đồng bộ hoặc subset stable thiếu endpoint |
| **L4 load balancer** | Connection-level allocation, draining timeout, persistent connection | Weight 0 nhưng kết nối cũ còn tới B |
| **DNS weighted routing** | TTL, resolver caches, khu vực, health target | Không thể đảm bảo chuyển ngay mọi client |
| **Application-level router** | Experiment assignment, session key, tenant rules | Cookie/DB assignment giữ user trên B |
| **Regional traffic manager** | Health/priority, latency routing, replication, capacity | Vùng đích nghẽn hoặc dữ liệu chưa đồng bộ |
| **Serverless alias** | Alias weights, phiên bản active, async invocation semantics | Invocation đang chạy/queue vẫn dùng version trước |

### 12.1. Đừng áp dụng một công thức shift cho mọi nền tảng

Một ví dụ cấu hình cân trọng số có thể là:

~~~yaml
# Pseudo-configuration: illustrative only, NOT a production resource.
routing:
  service: checkout
  stable:
    revision: checkout-v8-stable
    requested_weight: 100
  canary:
    revision: checkout-v9-canary
    requested_weight: 0
  checks:
    - verify_rule_precedence
    - verify_actual_request_distribution
    - verify_inflight_sessions
    - verify_stable_capacity
    - verify_business_success
~~~

Đây là **mẫu mô tả**, không phải YAML có thể áp vào Kubernetes, service mesh hoặc cloud thật. Một route với weight 0 vẫn có thể bị rule khác ưu tiên (header match, cookie, failover), hoặc control plane chưa phân phối tới proxy. Cần xác nhận cấu hình effective theo từng gateway/proxy và request metrics thật.

### 12.2. Ví dụ tình huống route chồng lấn

~~~text
Rule 1: if X-Canary-User=true -> backend B
Rule 2: otherwise weighted: A=100%, B=0%
~~~

Dù Rule 2 đặt B=0%, những request có header canary vẫn vào B vì Rule 1 được xét trước. Đội phải kiểm tra **priority, matcher và cohort**, không chỉ weight. Không gỡ một rule auth hoặc policy khác không liên quan chỉ để “cho chắc”.

### 12.3. Kết nối không tự chấm dứt

Có thể sử dụng graceful drain và quan sát active connections. Nếu backend phục vụ streaming hoặc WebSocket, cần một phương án handoff hoặc timeout phù hợp. **Đóng kết nối cưỡng bức** có thể làm hỏng công việc dài, khiến client gửi lại giao dịch đã commit; không thực hiện bừa chỉ vì metric của B chưa về 0.

## 13. Khi canary được triển khai bằng versioned deployments

Trong progressive delivery, release controller có thể tự thực hiện:
1. Cập nhật một tỷ lệ replica.
2. Chạy analysis theo metric.
3. Promotion theo stage hoặc target.
4. Tạo hoặc điều chỉnh route tới Pod mới.
5. Rollback khi guardrail lỗi.

Khi incident xảy ra, có thể cần giữ **hai loại trạng thái**:

| Trạng thái | Điều xác nhận |
|---|---|
| **Deployment/release state** | Controller đang paused, degraded, aborted hay rolling back |
| **Runtime image state** | Image digest nào đang chạy và nhận request ở từng Pod |
| **Routing state** | Đường nào gửi request tới B; weight thực |
| **Traffic received** | Số request hợp lệ thực tới A/B theo thời gian |
| **Background execution** | Những worker B/cron nào vẫn thực hiện job |
| **Data state** | B đã ghi định dạng/schema/message khác A chưa |

Một controller báo **rollout aborted** không phải bằng chứng image B biến mất hoàn toàn hoặc dữ liệu đã được đảo ngược. Đôi khi Pod B vẫn còn để drain; đôi khi controller chỉ ngừng bước kế tiếp.

### 13.1. Giữ bằng chứng nhưng không tiếp tục làm hại

Nếu cần phân tích root cause sau khi traffic đã rút khỏi B, có thể giữ snapshot log, trace, artifact ID, config revision và trạng thái runtime được phép. Không giữ một canary có khả năng gây mất tiền/dữ liệu **đang phục vụ khách hàng** chỉ để thu thêm log. Có thể tái hiện trong môi trường cô lập sau khi bảo vệ người dùng.

### 13.2. Tính không nguyên tử của một lần giảm canary

Nếu traffic weight, số replica và flag targeting được thay cùng lúc, có thể xuất hiện khoảng thời gian:
- Route đã chỉ vào A nhưng A chưa warm-up.
- Pod B đã giảm replica nhưng sticky sessions vẫn chỉ tới B.
- Flag đã tắt ở server nhưng client cache vẫn bật.
- Một phần proxy nhận rule mới, phần khác chưa.

Trước thao tác cần thứ tự an toàn: **đảm bảo capacity và compatibility đích → ngăn assignment mới → drain → giảm replica khi thực sự không còn cần**. Thứ tự có thể khác theo nền tảng và trạng thái lỗi, nhưng phải được lựa chọn có chủ đích.

## 14. Khi canary là bản mobile/client hoặc thử nghiệm phía trình duyệt

Không phải canary nào cũng nằm ở backend. Một lỗi ở mobile app canary có thể đã phát hành tới thiết bị và **không thể từ xa gỡ cài đặt binary**.

### 14.1. Các đòn bẩy khả thi

- **Server-side feature disable:** tắt endpoint/nhánh có side effect theo cách tương thích và đã kiểm chứng.
- **Remote config targeting:** giảm người được cấp quyền sử dụng tính năng, có xét cache/offline.
- **Kill switch đã thiết kế:** vô hiệu hóa chức năng rủi ro, giữ khả năng giao dịch an toàn.
- **API compatibility layer:** xử lý request từ client cũ/mới mà không làm sai dữ liệu.
- **Block/soft-gate flow cụ thể:** yêu cầu cập nhật hoặc tạm vô hiệu hóa chức năng chỉ khi có cơ sở và chính sách.
- **App release/hotfix:** đẩy phiên bản sửa mới, nhưng thời điểm người dùng cập nhật không thể đảm bảo đồng loạt.

### 14.2. Giới hạn canary theo phân đoạn client

Nếu SDK cache flag hoặc thiết bị offline:
- Không tuyên bố “0 người dùng nhận tính năng B” ngay sau khi control plane báo off.
- Kiểm tra client version, SDK revision, last update, feature fallback và API path.
- Tách người dùng **chưa online** khỏi người đang hoạt động.
- Có thể cần bảo vệ ở backend vì client không thể cập nhật kịp.
- Nếu server từ chối request B, cần trả lỗi/thông báo an toàn để client không retry mãi.

### 14.3. Quyền riêng tư

Cohort metrics có thể liên quan ID khách hàng, thiết bị và dữ liệu nhạy cảm. Không chuyển danh sách user IDs hoặc session tokens ra chat incident chỉ để xác minh routing. Dùng số liệu tổng hợp có phân quyền hoặc định danh kỹ thuật tối thiểu; giữ log theo retention/security policy.

## 15. Bảo vệ dữ liệu trước khi trả lưu lượng về stable

Câu hỏi quan trọng: **“Phiên bản A có hiểu trạng thái B đã tạo không?”**

| Loại thay đổi ở B | Rủi ro khi chuyển về A | Kiểm tra |
|---|---|---|
| **Enum/state mới** | A hiểu sai PAID/PENDING_REVIEW hoặc từ chối | Old-reader/new-data, state-machine test |
| **Schema migration** | A query cột đã drop, không ghi được constraint mới | Effective schema, migration checkpoint, compatibility |
| **Event schema mới** | Consumer A không đọc message B trong queue | Producer B → consumer A contract test |
| **Cache/session mới** | A không parse, mất session hoặc đọc sai | Versioned cache test, selective invalidation |
| **External payment** | Request timeout nhưng provider đã charge thành công | Idempotency key, authoritative ledger, reconciliation |
| **Multi-writer state** | A/B cạnh tranh cập nhật record | Concurrency/locking, writer ownership, transaction boundaries |
| **API/client mới** | Mobile client B gọi endpoint không có ở A | Contract/canary client test |
| **Secret/IAM policy mới** | A dùng quyền hoặc credential cũ không còn hợp lệ | Service identity, permission test, secret version |

Một hệ thống có thể giữ **B runtime** nhưng tắt chức năng rủi ro và sửa tương thích trước khi rút hết traffic. Đó có thể là phương án tốt hơn rollback image ngay. Ngược lại, nếu A tương thích hoàn toàn, chuyển traffic về A thường ít rủi ro hơn viết hotfix vội.

### 15.1. Có nên “quay dữ liệu về trước canary”?

Không tự khôi phục database từ backup chỉ để phục vụ rollback. Backup/PITR có thể làm mất giao dịch hợp lệ sau điểm khôi phục, lệch event/outbox và provider. Cần phân biệt **rollback code**, **revert flag/routing** với **restore dữ liệu**, và có thẩm quyền Data Owner/RPO/RTO phù hợp nếu phục hồi dữ liệu thực sự cần.

### 15.2. Tác dụng phụ không đảo ngược

- Một đơn đã được gửi sang nhà vận chuyển.
- Một giao dịch thanh toán đã được provider commit.
- Email/SMS/webhook đã phát ra.
- Một job ghi hoặc xóa dữ liệu bền vững.
- Event đã được consumer khác xử lý.

**Route-off B không hoàn tác các hành động ấy.** Cần đối soát, compensation hợp lệ, bảo vệ idempotency và thông báo người dùng nếu có hậu quả.

### 15.3. Cổng an toàn theo loại thay đổi

| Phương án | Điều kiện bắt buộc |
|---|---|
| **Reduce weight B** | A đủ capacity, A hiểu dữ liệu B, routing không tạo hai writer hoặc mất session nghiêm trọng |
| **Disable flag** | Nhánh fallback không làm sai trạng thái, effective scope được biết, side effect cũ có owner |
| **Rollback image** | Schema/API/event/cache/security compatibility và artifact đáng tin |
| **Read-only/degrade** | Luồng thiết yếu được bảo vệ, dữ liệu pending không bị ghi trùng, thông báo hạn chế rõ |
| **Failover vùng** | Replication, writer fencing, capacity, RPO và split-brain kiểm tra |
| **Stop/drain workers** | Safe checkpoint, ack/retry semantics, queue durability và idempotency |

Không chọn một phương án chỉ vì gần như mọi điều kiện đều “xanh” nếu có **một điểm đỏ về mất dữ liệu**.

## 16. Consumer canary, hàng đợi và tác vụ không phụ thuộc HTTP route

Canary có thể là một số consumer đọc message từ queue, một phiên bản cronjob hoặc worker chạy background. Chuyển HTTP traffic về stable **không tự dừng producer/consumer B**.

### 16.1. Bốn kiểu dừng công việc nền

| Hành động | Mục tiêu | Rủi ro |
|---|---|---|
| **Stop new enqueue** | Ngăn tạo thêm task đi vào đường B | Có thể làm backlog đầu vào hoặc gián đoạn nghiệp vụ |
| **Pause new consumption** | Ngăn B lấy task mới | Message vẫn tồn, deadline/retention có thể hết |
| **Drain in-flight** | Để B hoàn tất những task đã nhận tới checkpoint | Job lỗi có thể tiếp tục gây side effect; phải đánh giá |
| **Reassign to A** | Cho consumer A xử lý task tiếp | Event format, state ownership và idempotency có thể không tương thích |

### 16.2. Không coi ack là “nghiệp vụ hoàn tất”

Message được ack có thể đã kích hoạt side effect nhưng chưa được DB ghi kết quả, hoặc consumer ack sai. Khi rút worker B, cần biết:
- Queue delivery semantics và visibility timeout.
- Message in-flight, retry, dead-letter queue (DLQ).
- Producer/consumer schema versions.
- Business transaction ID và deduplication.
- Checkpoint bền vững và khả năng chạy lại.
- Hạn cuối nghiệp vụ nếu trì hoãn.
- Tác động của backlog tới hệ thống sau incident.

Không purge DLQ hoặc replay toàn bộ để “dọn sạch” số liệu khi chưa xác nhận trạng thái có thẩm quyền.

### 16.3. Trường hợp nên giữ B ở safe checkpoint

Một data migration/job có thể đã xử lý 70% record. Kill giữa chừng tạo trạng thái hỗn hợp khó cứu. Nếu đã kiểm tra rằng có thể cho B hoàn tất bước đang chạy **mà không tiếp tục gây hại**, Data Owner có thể chọn drain tới checkpoint rồi chặn bước kế. Điều này khác với tiếp tục để B nhận giao dịch khách hàng mới.

## 17. Kết hợp traffic-shift với hạn chế thay đổi không thiết yếu

Khi rút B, những nhóm khác có thể đang đồng thời:
- Nâng cấp cluster stable.
- Giảm replica để tiết kiệm chi phí.
- Thay database connection cap.
- Deploy API client cần schema B.
- Thay DNS hoặc gateway.
- Chạy backfill chiếm DB.

IC nên đánh giá **change hold có phạm vi** để giữ đường phục hồi ổn định: ngừng những thay đổi không cần thiết trên stable pool và phụ thuộc đang gánh tải. Nhưng không chặn các **emergency mitigations**, bảo vệ an ninh, backup và điều chỉnh capacity cần thiết theo quyền.

### 17.1. Không “freeze tất cả” một cách máy móc

Freeze quá rộng có thể vô hiệu hóa autoscaling và backup hoặc ngăn rollback có kiểm chứng. Cần nêu rõ: dịch vụ/vùng/phụ thuộc, loại thay đổi bị giữ, thời điểm, quyền ngoại lệ và điều kiện đánh giá lại. Những thay đổi đang chạy (migration/IaC) phải được kiểm tra safe point thay vì kill vô điều kiện.

## 18. Cây quyết định ứng phó canary theo mức rủi ro

~~~mermaid
flowchart TD
    A["Canary SLI/guardrail xấu hoặc người dùng phản ánh"] --> B["Xác minh impact, SEV, phiên bản và cohort"]
    B --> C["Chặn promotion nếu an toàn và có quyền"]
    C --> D{"Có risk dữ liệu hoặc side effect nghiêm trọng?"}
    D -- "Có" --> E["Bảo vệ đường ghi, gọi Data Owner, giới hạn exposure ngay"]
    D -- "Chưa rõ / không" --> F["So sánh route-off, flag-off, drain, rollback"]
    E --> F
    F --> G{"A tương thích dữ liệu và có capacity?"}
    G -- "Có" --> H["Plan shift request mới theo phạm vi và guardrail"]
    G -- "Không / chưa biết" --> I["Flag/degraded mode, adapter hoặc fix-forward an toàn"]
    H --> J["Thực hiện, đo routing effective và active sessions/jobs"]
    I --> J
    J --> K{"User SLI, traffic và data invariants đạt?"}
    K -- "Không" --> L["Dừng, xem fallback/điều tra; IC cập nhật quyết định"]
    L --> F
    K -- "Có" --> M["Công bố mitigated/restored đúng phạm vi"]
    M --> N["Bàn giao tồn đọng, postmortem và thử lại guardrail"]
~~~

**Decision tree không thay thế thẩm quyền hoặc dữ liệu về hệ thống cụ thể.** Khi chưa biết có thể shift an toàn hay không, không được bấm route 0 một cách mù quáng; có thể giữ promotion, cô lập ghi hoặc hạn chế chức năng trong lúc kiểm tra cấp thiết.

## 19. Kế hoạch chuyển traffic từng bước trong incident

Một ví dụ **có điều kiện** với canary B hiện 20%:

1. **Xác nhận trạng thái:** phiên bản B, phương pháp routing, traffic thật, client/session, SLI và nguy cơ dữ liệu.
2. **Dừng promotion:** ngăn auto-ramp từ 20% lên 50% trong lúc triage.
3. **Kiểm tra A:** capacity, dependency headroom, data/event/session compatibility.
4. **Chọn mức giảm:** có thể từ 20% xuống 5% rồi 0%, hoặc chuyển trực tiếp 0% nếu ảnh hưởng nghiêm trọng và an toàn; không có một chuỗi cố định.
5. **Ghi sự thay đổi:** requested weights, control plane generation, effective routing, time.
6. **Quan sát:** traffic A/B, SLI tổng và theo cohort, latency, DB/provider, queue và dữ liệu.
7. **Quản lý residual sessions/jobs:** drain hoặc safe fallback theo đường nghiệp vụ.
8. **Khẳng định phạm vi:** B không còn nhận assignment khách hàng mới, session cũ còn bao nhiêu, dữ liệu nào tồn.
9. **Giữ bản lỗi không được promote:** chỉ thử lại sau sửa chữa/guardrail/approval theo chính sách.

### 19.1. Khi nào giảm trực tiếp về 0?

Nếu B gây lỗi nghiêm trọng, A đủ năng lực và tương thích, cùng route-off đã được diễn tập, **giảm trực tiếp về 0 đối với traffic mới** có thể bảo vệ người dùng tốt hơn kéo dài các mức 15%, 10%, 5% chỉ để thu mẫu. Nhưng phải kiểm tra in-flight và side effect, không báo “toàn bộ khách hàng đã về A” trước khi đo.

### 19.2. Khi nào cần đi từng bước?

Khi A chưa warm-up hoặc tải đích có giới hạn, một bước nhảy lớn có thể gây overload. Có thể tăng capacity và dịch chuyển theo checkpoint với stop condition. Tuy nhiên, nếu B đang ghi sai dữ liệu, đội không được mặc định duy trì traffic lỗi để chờ ramp chuẩn; cần cân nhắc **cô lập đường ghi hoặc degraded mode** cho tới khi A sẵn sàng.

### 19.3. Một gợi ý ma trận hành động

| Trạng thái | Biện pháp đáng xem | Phép xác minh |
|---|---|---|
| B lỗi, A ổn và tương thích | Shift new traffic off B + drain an toàn | A SLI, traffic, B assignments, data |
| B lỗi, A thiếu capacity | Warm-up/scale A, rate limit/degrade, shift có kiểm soát | Saturation, queue, user journey |
| B có dữ liệu mới A không hiểu | Giữ đường tương thích, flag-off/patch/adapter | Old-reader/new-data và invariants |
| B chỉ lỗi một feature | Retarget/disable flag theo safety gate | Flag evaluations, cohort SLI |
| B là consumer job | Stop new work + safe checkpoint/drain | Queue lag, message format, retries |
| B là client/mobile | Remote config và backend safety gate | Actual client exposure, API outcome |
| B là vùng DR | Traffic manager + replication/fencing checks | Writer safety, RPO, region SLI |

## 20. Xác minh sau khi giảm canary: sáu cổng bằng chứng

### Cổng 1 — Control-plane intent

Có decision ID, requested weights/rules, deployment stage và thời điểm, người thực hiện/authority? Nếu control plane lưu thay đổi nhưng không có runtime confirm, đánh dấu **đã yêu cầu**, không phải **đã rút toàn bộ**.

### Cổng 2 — Effective routing

Những proxy/gateway/SDK nào đã nhận policy? Có route header ưu tiên, cookie stickiness, DNS/TTL hoặc controller chưa hội tụ? Cần đo request distribution thực, không chỉ số trên giao diện.

### Cổng 3 — Residual exposure

Có active connections, sessions, in-flight requests, queued jobs, mobile clients dùng snapshot cũ? Các trường hợp còn lại có danh sách phạm vi, người sở hữu và phương án an toàn.

### Cổng 4 — Stable capacity

A, database, provider, gateway và queue có đủ headroom? Có overload do tăng kết nối/retry, latency p99 tăng hoặc error rate chuyển từ B sang A?

### Cổng 5 — Người dùng và dữ liệu

SLI theo hành trình, traffic, synthetic/client probes, errors theo cohort, payment/order invariants, duplicate/missing records và pending transactions có đạt điều kiện? Không dùng 5xx=0 khi không có traffic.

### Cổng 6 — Ổn định và quyết định trạng thái

Đã quan sát đủ thời gian cho TTL, cache, retry, session và batch? IC có thể công bố **mitigated**, **partially restored** hoặc **restored theo phạm vi** dựa trên bằng chứng; bàn giao hậu quả và kế hoạch theo dõi.

### 20.1. Phân biệt bốn kết luận

| Kết luận | Điều kiện |
|---|---|
| **Promotion stopped** | B không còn được mở rộng theo pipeline/controller |
| **New traffic shifted** | Yêu cầu mới đủ điều kiện không còn đi B theo phạm vi đã kiểm tra |
| **Canary drained** | Không còn phiên/tác vụ cần xử lý ở B trong phạm vi và thời điểm xác minh |
| **Service restored** | Người dùng được phục vụ đúng, có đủ traffic, dữ liệu an toàn, tồn đọng có owner |

Bốn mốc này có thể cách nhau đáng kể. Khi chỉ đạt một mốc, báo đúng mốc ấy, không thay bằng nhãn “resolved”.

## 21. Truy vấn đo traffic và error theo phiên bản

Ví dụ PromQL giả định có các counter được gắn nhãn version, eligible và outcome. Không nên sao chép vào dashboard thật nếu metric names, labels hoặc điều kiện đo khác.

~~~promql
# Requests per second by server version (illustrative).
sum by (version) (
  rate(checkout_requests_total{
    environment="production",
    eligible="true"
  }[5m])
)
~~~

~~~promql
# Failure fraction by version, conditional on nonzero traffic.
sum by (version) (
  rate(checkout_transactions_total{
    environment="production",
    eligible="true",
    outcome="failure"
  }[5m])
)
/
sum by (version) (
  rate(checkout_transactions_total{
    environment="production",
    eligible="true"
  }[5m])
)
~~~

Lưu ý:
- Tên metric và labels chỉ giả định. Cần định nghĩa mẫu số **business transaction** nhất quán.
- Khi mẫu số bằng 0, truy vấn có thể cho NaN/thiếu series; không biến giá trị đó thành 0% lỗi.
- Metric tổng hợp theo version có thể che region/tenant bị ảnh hưởng; cần phân đoạn khi có dữ liệu đáng tin.
- Nếu version chỉ được gắn ở gateway nhưng request không tới backend, so sánh có thể sai; nên đối chiếu ingress/client.
- Không đưa user ID làm label có cardinality cao hoặc dữ liệu riêng tư vào hệ thống metric.
- Khi đánh giá p95/p99, cần thống nhất histogram buckets hoặc phương pháp đo, xem mẫu và khoảng tin cậy chứ không so một vài request.
- Nếu phân phối tải bị đổi sau shift, so sánh trước/sau cần tính tới điều kiện traffic mix, provider status và các thay đổi khác.

## 22. Case study A: canary checkout lỗi và rút traffic thành công

**Tình huống minh họa:** checkout A đang phục vụ ổn định, B canary 10% đã thay thuật toán retry. Không có schema migration, event format và session không đổi trong kịch bản; Data Owner đã kiểm chứng đường A đọc/ghi đúng dữ liệu.

### 22.1. Timeline

| Giờ UTC+7 | Quan sát | Quyết định |
|---|---|---|
| **09:00** | B v8.2 bắt đầu nhận 2% request | Đánh dấu release và nhãn version |
| **09:05** | Tăng B lên 10% sau kiểm tra sơ bộ | Ghi cohort và lượng traffic |
| **09:11** | Error B lên 8%, A khoảng 0,3%; provider calls tăng | Triage impact/SEV, kiểm tra sample |
| **09:13** | Promotion controller định mở 25% | Pause promotion có quyền, giữ bằng chứng |
| **09:16** | Technical lead xác nhận retry B khuếch đại provider latency; A tương thích | Đánh giá shift-off và capacity |
| **09:19** | A đủ headroom cho 10% tăng thêm; Data Owner duyệt đường dữ liệu | IC phê duyệt route-off theo chính sách |
| **09:21** | Requested B weight 0, route controller ghi generation mới | Chưa tuyên bố restored |
| **09:23** | Gateway báo đa số request mới về A, 35 connections ở B | Theo dõi drain và session |
| **09:27** | New assignments B gần 0; còn 12 sessions đang kết thúc | Không kill cưỡng bức giao dịch |
| **09:32** | All eligible new checkout via A; SLI theo vùng và total traffic ổn | Kiểm tra data invariants và backlog |
| **09:40** | Hành trình mới restored, 18 giao dịch unknown có owner đối soát | IC công bố phạm vi |
| **Sau đó** | B không được promote lại trước fix/test guardrail | Postmortem, cải tiến retry budgets và canary |

Mọi số liệu là giả định, không mô tả hệ thống thật.

### 22.2. Tại sao không “pause là xong”?

Trong 10% traffic B, mỗi request vẫn có thể retry nhiều lần và làm provider tắc nghẽn, ảnh hưởng cả A. Pause chỉ chặn tăng lên 25%. Chuyển **request mới khỏi B** giảm tác động lên người dùng và tải chung; drain những kết nối còn tồn vẫn cần theo dõi riêng.

### 22.3. Điều gì xác nhận phục hồi?

- Routing actual/request distribution phù hợp mục tiêu.
- A nhận tải thêm mà SLI/latency/capacity vẫn đạt.
- Tổng giao dịch hợp lệ thành công, không chỉ lỗi B giảm.
- Kết quả synthetic end-to-end ở các vùng/cohort đại diện.
- Queue, retry và provider saturation giảm.
- Những giao dịch unknown được đối soát, không replay hàng loạt.
- Quan sát ổn định trong khoảng phù hợp với transaction, timeout và client TTL.

**Việc B không còn request mới chưa phải permanent fix cho B.** Release B vẫn bị giữ tới khi sửa lỗi, test và canary lại theo quy trình.

## 23. Case study B: thu hẹp flag nhưng vẫn còn tenant lỗi

**Giả định:** tính năng “instant-payout” được bật cho 10% users qua percentage rollout và cho một tenant T qua allowlist ưu tiên cao. SLI của T giảm rõ, nhóm khác bình thường.

Người trực chuyển percentage về 0%. Dashboard tổng hợp cho thấy 0% rollout nhưng tenant T vẫn nhận tính năng mới, vì **allowlist vẫn được đánh giá true**.

### 23.1. Phân tích sai sót

1. Hệ thống có nhiều rule, percentage không đại diện toàn bộ targeting.
2. Declared percentage và effective exposure là các khái niệm khác nhau.
3. Nếu tenant T chiếm traffic lớn, tỷ lệ request canary có thể vẫn cao dù percentage bằng 0.
4. SDK caching có thể giữ rule cũ sau khi người trực thay.
5. Nếu giao dịch đã bắt đầu theo flow mới, tắt giữa chừng có thể làm trạng thái không tương thích.

### 23.2. Phương án điều chỉnh an toàn

- Xác minh thứ tự rule; kiểm tra allowlist và user/client cohort.
- Đánh giá việc vô hiệu hóa riêng T có gây rủi ro dữ liệu/session không.
- Nếu an toàn, áp thay đổi cụ thể với owner, audit và expected signal.
- Kiểm tra effective evaluation/actual exposure ở T sau propagation.
- Theo dõi SLI hành trình của T, không chỉ global.
- Giao các giao dịch đã phát sinh side effect cho domain owner.
- Sau incident, bổ sung guardrail tự động kiểm tra **effective targeting**, không chỉ một thanh kéo percentage.

**Không dùng quy tắc “bắt buộc tắt global cho chắc”** nếu có giao dịch stateful giữa phiên cần đường kết thúc an toàn.
## 24. Case study C: chuyển khỏi canary làm stable quá tải

**Kịch bản giả định:** dịch vụ catalog canary B đang phục vụ 30% traffic. B có tăng latency và lỗi 5xx, nhưng nhóm stable A đã hoạt động ở mức CPU cao, DB connection gần giới hạn. Nếu chuyển 30% request mới vào A ngay, A có thể không chịu nổi.

### 24.1. Tình huống cần phân tích

| Dữ kiện | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Tổng request | 50.000/phút | Baseline ở thời điểm triage |
| B weight | 30% | Nếu theo request, B khoảng 15.000/phút |
| A weight | 70% | A đang nhận khoảng 35.000/phút |
| Năng lực A đang kiểm chứng | Khoảng 40.000/phút ở SLI chấp nhận được | Headroom không đủ nhận thêm 15.000 |
| DB connection | 92% giới hạn đã sử dụng | Tăng tải có thể chạm cap |
| Queue backlog | Đang tăng | Chuyển traffic có thể làm batch chậm thêm |
| User impact | B 8% lỗi, A 0,6% lỗi | Cần giảm hại nhưng không gây outage mới |

Nếu route-off B và traffic giữ nguyên, A phải xử lý 50.000/phút, cao hơn mức đã kiểm chứng 40.000/phút; đó là **cảnh báo an toàn**, không phải dự báo chính xác rằng A chắc chắn sẽ hỏng. Cần quan sát tài nguyên thật, cơ chế autoscaling và phụ thuộc.

### 24.2. Những quyết định khả thi

- **Dừng promotion ngay**, không mở B thêm.
- **Giảm hại trên B** bằng feature flag/degraded mode nếu còn an toàn.
- **Tăng capacity A có kiểm chứng**, nhưng tránh tạo burst kết nối DB.
- **Rate limit/load shedding có ưu tiên**, công bố rõ luồng bị hạn chế; bảo vệ API thiết yếu.
- **Giảm weight từng bước với checkpoints** nếu B không gây dữ liệu sai và chưa thể shift ngay.
- Nếu B đang gây **sai dữ liệu**, cân nhắc **tạm chặn đường ghi nguy hiểm** thay vì để khách hàng tiếp tục ghi sai trong thời gian warm-up.
- Đánh giá **đường thứ ba** như vùng ổn định khác, nhưng chỉ khi capacity, replication và writer fencing đã được xác minh.
- Ghi owner và stop condition cho mỗi thao tác.

### 24.3. Nếu cố route về A ngay?

A có thể tăng 5xx, latency, queue depth; frontend hoặc gateway có thể retry làm khuếch đại tải. Khi ấy chỉ số lỗi B giảm do mất traffic, nhưng **tổng tỷ lệ thành công của người dùng còn tệ hơn**. Đây là lý do mọi kế hoạch rút canary phải có cổng **stable capacity** và quan sát lượng yêu cầu thực.

### 24.4. Bài học từ phản ví dụ

**Chuyển khỏi canary là biện pháp giảm tác động, không phải mục tiêu tự thân**. Nếu mục tiêu là bảo vệ người dùng, phải đánh giá **mức phục vụ toàn hệ thống sau chuyển đổi**. Khi cả B và A có vấn đề, có thể phải dùng suy giảm có kiểm soát, thay đổi giới hạn concurrency hoặc giảm các background jobs không thiết yếu.

## 25. Vai trò, quyền và điều phối Incident Command

Trong một incident có canary, release engineering, SRE, gateway, data và feature owners có thể đưa ra hành động khác nhau. Một người cần giữ **mục tiêu, trạng thái và decision log chung**.

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Phân SEV theo ảnh hưởng, điều phối owner/nhịp cập nhật, quyết định mục tiêu giảm hại, ghi restored scope |
| **Technical/Operations Lead** | Phân tích SLI/cohort, đề xuất shift/flag/drain, expected signal, rủi ro và stop conditions |
| **Release/Canary Owner** | Kiểm tra artifact/digest, trạng thái promotion, pipeline, version fleet và cách giữ rollout |
| **Traffic/Gateway/Mesh Owner** | Kiểm tra route precedence, weights, config generation, actual request distribution và session draining |
| **Feature Flag Owner** | Xác minh rule/targeting, SDK revision, exposure và fallback |
| **Data/Domain Owner** | Kiểm tra schema, transaction state, queue, idempotency, side effects và đường hoàn tất phiên |
| **Platform/Capacity Owner** | Kiểm tra A headroom, autoscaling, quota, dependencies, backup/DR nếu liên quan |
| **Change/Security Authority** | Cấp quyền hoặc kiểm soát emergency change theo rủi ro và chính sách |
| **Scribe/Timeline Keeper** | Ghi dữ kiện, unknowns, quyết định, thao tác, thời gian, hiệu quả và bàn giao |
| **Communications Lead** | Thông báo tác động và mức chắc chắn, nhịp cập nhật nội bộ/khách hàng |
| **Support/Customer Liaison** | Phản ánh người dùng, cohort/tenant chịu tác động, hướng dẫn và tồn đọng hậu incident |

### 25.1. Phân quyền rõ không làm chậm phục hồi nếu chuẩn bị trước

Một số thao tác tiêu chuẩn có thể được **ủy quyền trước cho on-call**: ngừng promotion, tắt một flag đã được đánh giá an toàn hoặc giảm weight theo runbook. Thao tác thay writer, restore dữ liệu hay nới quyền IAM có thể cần thẩm quyền khác.

Nếu đội phải chờ nhiều người chỉ để dừng canary đã vi phạm guardrail, hãy cải tiến **pre-authorization và kiểm thử stop path** trước incident. Nhưng **SEV1 không cấp phép mặc định cho việc thao tác dữ liệu nguy hiểm ngoài quyền**.

### 25.2. Một thay đổi production tại một thời điểm khi khả thi

IC cần biết liệu đồng thời đang:
- Rollback binary.
- Tắt flag.
- Shift route.
- Thay concurrency/DB pool.
- Khởi động lại workers.
- Chuyển vùng hoặc failover.

Nếu có thể, chia bước để đo expected signal. Nếu ảnh hưởng nghiêm trọng buộc thực hiện song song, hãy ghi **phụ thuộc, owner, timestamp, lý do và rủi ro** để không quy cải thiện cho một hành động duy nhất một cách sai lệch.

### 25.3. Ai công bố rằng B đã hết exposure?

Traffic owner xác minh routing và runtime; domain owner xác nhận dữ liệu/transaction; technical lead tổng hợp user SLI; **IC công bố trạng thái trong phạm vi bằng chứng** theo quy trình. Không để một nút “rollout successful” của CI/CD tự đưa incident sang resolved.

## 26. Mẫu decision log và exposure record

Dưới đây là cấu trúc **minh họa** không phải schema có thể áp dụng nguyên xi cho GitOps, service mesh hoặc ITSM:

~~~yaml
incident:
  id: INC-EXAMPLE-606
  severity: SEV1
  service: checkout
  commander: checkout-ic
  detected_at: "2026-12-01T09:13:00+07:00"
  affected_journey: "payment confirmation"

observations:
  stable_version: "checkout-v8.1"
  canary_version: "checkout-v8.2"
  current_canary_weight: 10
  canary_failure_fraction: 0.08
  stable_failure_fraction: 0.003
  sample_window: "5m"
  data_risk: "payment outcomes need reconciliation"
  unknowns:
    - "Number of clients retaining old feature assignment"
    - "Remaining in-flight sessions on canary"

decision:
  id: DEC-09
  status: approved_for_controlled_shift
  action: "stop promotion; move eligible new traffic from B to A"
  owner: gateway-operations
  authority: "preapproved incident traffic-shift runbook"
  safety_gate:
    stable_capacity: verified
    old_reader_new_data: verified_in_current_scope
    session_transfer: "drain with transaction-safe policy"
    event_consumers: "not modified by this route change"
  expected:
    - "Canary new-assignment rate approaches zero"
    - "Stable traffic increases within its tested capacity"
    - "Customer payment-success SLI improves without traffic loss"
    - "No new duplicate-payment trend"
  stop_conditions:
    - "Stable saturation or error rate exceeds guardrail"
    - "Incorrect payment state or unexpected duplicate appears"
    - "Routing cannot be verified with available telemetry"

execution:
  promotion: stopped
  requested_canary_weight: 0
  gateway_generation: "example-generation-47"
  actual_canary_new_assignments: verifying
  draining_sessions: monitoring
  remaining_worker_jobs: separate_owner_review

verification:
  stable_capacity: pending_post_shift_observation
  client_traffic: pending
  per_cohort_sli: pending
  data_invariants: pending
  restored_scope: not_declared
  residual_follow_up:
    owner: payment-operations
    action: "reconcile unknown payment results"
  next_checkpoint: "2026-12-01T09:30:00+07:00"
~~~

Giá trị 0,08 là **8%**, 0,003 là **0,3%** và chỉ có ý nghĩa cùng định nghĩa eligible transaction và cửa sổ đo. Các số này là giả định. Không chép dữ liệu người dùng, secret hoặc token vào YAML. Ghi mọi lần cập nhật verdict bằng audit thay vì ghi đè lịch sử quyết định.

### 26.1. Bản tóm tắt ngắn cho bridge

~~~text
09:20 UTC+7 / DEC-09
Impact: checkout canary v8.2 has significantly elevated failures.
Facts: promotion stopped; 10% requested traffic was still on B.
Safety: A capacity and data compatibility verified for new requests.
Action: shift new eligible traffic to A, then drain B safely.
Not equivalent to: deleting canary, refunding or replaying payments.
Expected: B new assignments near zero; stable and global user SLI improve.
Observe: real routing, active sessions, traffic, DB/provider saturation,
         synthetic checkout and pending transaction outcomes.
Stop: stable overload, data integrity violation or missing evidence.
Next checkpoint: after routing propagation and representative traffic.
~~~

### 26.2. Một bảng thực trạng dễ dùng

| Bề mặt | Đã yêu cầu | Đã hiệu lực | Còn tồn | Owner |
|---|---|---|---|---|
| Release promotion | Stop | Controller xác nhận | Không mở stage mới | Release Owner |
| Gateway weights | B=0 | Proxy generation và traffic đang kiểm | Một số rule/connection cũ | Traffic Owner |
| Feature flag | Retarget hoặc off nếu cần | SDK evaluation theo cohort | Client offline/cached | Flag Owner |
| Consumer workers | Không nhận việc mới | Queue assignment đang kiểm | In-flight jobs | Queue Owner |
| User impact | Mục tiêu phục hồi checkout | SLI theo nhóm đang kiểm | Pending payments | Technical/Data Owner |

Chỉ điền “đã hiệu lực” sau khi có bằng chứng. Một hàng còn đang kiểm **không được tự coi là PASS**.

## 27. Truyền thông khi đang rút traffic khỏi canary

### 27.1. Cập nhật kỹ thuật ban đầu

> **09:18 (UTC+7) — INC-EXAMPLE-606.** Checkout suy giảm ở nhóm nhận bản canary v8.2. Đội đã ngừng mở rộng rollout; bản canary vẫn đang phục vụ một phần yêu cầu. Technical Lead và Gateway Owner đang kiểm tra capacity của bản ổn định và điều kiện tương thích giao dịch để chuyển các yêu cầu mới khỏi canary. Chưa có kết luận cuối về root cause. IC sẽ đánh giá lại sau checkpoint về routing và SLI.

Điểm quan trọng: tách **promotion stopped** khỏi **traffic shifted**.

### 27.2. Cập nhật sau khi route-off nhưng còn sessions

> **09:27 (UTC+7).** Routing đã được điều chỉnh để không tiếp tục cấp yêu cầu mới tới canary theo phạm vi kiểm chứng. Một số kết nối/phiên đã tạo vẫn đang được xử lý theo quy trình drain; đội đang theo dõi hành trình thanh toán và dữ liệu pending. Chúng tôi chưa công bố restored cho toàn bộ các giao dịch phát sinh trong giai đoạn gián đoạn.

Nếu thật sự đã xác minh “new assignments = 0” theo scope, có thể nói rõ. Nếu chỉ mới saved trong control plane, phải viết **“đã gửi yêu cầu điều chỉnh routing”**.

### 27.3. Thông báo khách hàng

> **09:25 (UTC+7) — Đang khắc phục.** Chúng tôi xác nhận một số người dùng gặp lỗi khi hoàn tất thanh toán. Đội kỹ thuật đã giới hạn phạm vi tính năng đang thử nghiệm và đang xác minh quá trình phục hồi an toàn. Nếu giao dịch của bạn có trạng thái chưa rõ, vui lòng kiểm tra qua kênh hỗ trợ trước khi gửi lại cùng yêu cầu. Chúng tôi sẽ cập nhật tiếp vào **09:40 (UTC+7)**.

Hướng dẫn retry phải được domain/payment owner xác nhận. Tránh hứa ETA không có căn cứ, hoặc nói “đã rollback hết” khi còn trạng thái chưa kiểm chứng.

### 27.4. Thông báo restored theo phạm vi

> **09:40 (UTC+7) — Các giao dịch mới đã hoạt động trở lại.** Đội đã xác minh hành trình thanh toán trong các nhóm và khu vực được kiểm tra, đồng thời tiếp tục theo dõi độ ổn định. Những giao dịch có kết quả chưa rõ trong khoảng thời gian gián đoạn vẫn đang được đối soát qua kênh hỗ trợ.

Đây là mẫu chỉ dùng khi đã có bằng chứng thật. Không công bố “mọi giao dịch thành công” khi dữ liệu cũ chưa đối soát.

## 28. Runbook: chuyển khỏi canary hoặc thu hẹp cohort

~~~text
RUNBOOK — Safe canary exit / narrow exposure during an incident

PURPOSE
  Stop unnecessary user exposure to a degraded canary while preserving
  service capacity, transaction correctness and recovery evidence.

TRIGGER
  Canary guardrail fails, user SLI degrades, data integrity is at risk,
  or uncontrolled promotion may expand incident impact.

1. TRIAGE & COMMAND
   - Confirm affected user journey, SEV, traffic, cohorts, data risk.
   - Assign IC, Technical Lead, Release Owner, Routing/Flag Owner,
     Data Owner and Scribe as needed.
   - Freeze unrelated risky promotions in the necessary scope.

2. IDENTIFY EXPOSURE
   - Determine artifact/version, feature flag, region and route rule.
   - Record current desired weights, actual traffic and sample sizes.
   - Inspect rule precedence, sticky sessions, mobile cache and workers.
   - Preserve changes/timestamps, facts, hypotheses and unknowns.

3. STOP EXPANSION
   - Pause next rollout promotion if safe and authorized.
   - Verify controller stopped; do not assume current canary vanished.
   - Keep a single owner for changes to routing and targeting.

4. SAFETY GATE FOR EXIT
   - Verify stable A capacity, warm-up, dependencies and rate budgets.
   - Verify A reads data/events/sessions produced by B correctly.
   - Check in-flight payments, idempotency, writer state, queue/DLQ.
   - Check routing/policy/security consequences of traffic shift.
   - Define scope, expected signals, stop/fallback and authority.

5. REDUCE EXPOSURE
   - Select route weight, flag retarget/off, stop new job assignment,
     drain or other least-risk mitigation.
   - For severe unsafe writes, protect data immediately by approved
     degraded/read-only/circuit strategy if necessary.
   - Record requested change and actual control-plane version.
   - Coordinate concurrency; avoid unexplained overlapping changes.

6. VERIFY EFFECTIVE ROUTING
   - Check real request distribution by version, region and cohort.
   - Check proxy generation, headers/cookies, SDK evaluation, TTL.
   - Check active sessions, long-lived connections and in-flight work.
   - Track nodes/clients missing telemetry instead of treating as safe.

7. VERIFY USER OUTCOME AND DATA
   - Check total traffic, client/ingress/synthetic SLI and stable headroom.
   - Confirm affected business journey and cohort SLI improve.
   - Validate payment/order invariants; inspect queue/backlog/DLQ.
   - Do not replay unknown transactions without reconciliation.
   - Observe stability long enough for cache, TTL, retries and batches.

8. DECLARE STATUS AND HAND OFF
   - Distinguish promotion stopped, traffic shifted, drained, restored.
   - IC announces scope supported by evidence and residual risks.
   - Assign owner/checkpoint for pending transactions and customer issues.

9. PREVENT RECURRENCE
   - Keep canary release blocked until fix and guardrails verified.
   - Reconcile emergency routing/flags into source of truth.
   - Blameless postmortem, capacity/compatibility tests and drills.
   - Test stop/shift/drain paths and cohort metrics before next release.
~~~

Runbook là **khung ra quyết định**, không chứa lệnh routing, thay database hoặc kill worker trên hệ thống thật. Người thực hiện phải dùng runbook đã kiểm thử của nền tảng và có thẩm quyền theo quy định.

### 28.1. Chỉ số “không còn traffic” cần có ngữ cảnh

Với backend B không còn request mới:
- Phải biết counter có mới, telemetry có đủ và inventory có đủ.
- Cần xem WebSocket/gRPC, worker/cron và phiên đã bắt đầu.
- Không lấy CPU B giảm làm bằng chứng toàn bộ user đã chuyển.
- Không xóa data hoặc queue của B chỉ để thấy tất cả metric về 0.
- Nếu còn client offline, không thể hứa toàn bộ thiết bị đã nhận remote flag.

## 29. Tabletop: diễn tập dừng mở rộng và rút canary

Một bài diễn tập tốt phải có **tín hiệu mới làm thay đổi phương án**, không chỉ hỏi nút nào cần bấm.

### 29.1. Bảy lượt diễn tập

**Lượt 1 — Canary xấu:** Checkout B 5% traffic, tỷ lệ lỗi cao. Người học xác minh SLI, mẫu số, SEV và quyết định giữ promotion.

**Lượt 2 — Pause không đủ:** B vẫn nhận 5% request. Người học yêu cầu gateway/flag state và đề xuất giảm exposure, không gọi incident restored.

**Lượt 3 — Stable capacity nhỏ:** A chỉ có headroom 3%. Người học phải đánh giá scale/warm-up hoặc degraded mode thay vì shift 5% mù.

**Lượt 4 — Sticky sessions:** Weight B=0 nhưng còn 40 session đang trả kết quả thanh toán. Người học phân loại drain an toàn và điều kiện không retry trùng.

**Lượt 5 — Feature allowlist:** Percentage B=0 nhưng tenant doanh nghiệp vẫn thấy tính năng. Người học tìm rule precedence và exposure.

**Lượt 6 — Schema mới:** B đã ghi trạng thái mà A không đọc. Người học chặn shift/rollback thiếu tương thích, tìm compatibility adapter/flag-off an toàn.

**Lượt 7 — Dashboard xanh giả:** Lỗi B về 0 nhưng tổng traffic tới ứng dụng giảm 80%. Người học đối chiếu ingress/client, xác nhận người dùng có phục hồi không, rồi bàn giao giao dịch unknown.

### 29.2. Tiêu chí chấm

| Năng lực | Bằng chứng đạt |
|---|---|
| **Impact & SEV** | Đánh giá theo hành trình/người dùng và data risk, không chỉ 5% rollout |
| **Containment** | Dừng promotion sớm khi guardrail lỗi |
| **Exposure** | Phân biệt weight, request thật, user session, SDK và queue |
| **Capacity** | Xác minh A/dependency headroom trước shift |
| **Compatibility** | Kiểm tra data/event/session và writer state |
| **Execution** | Có owner, quyền, quyết định, expected signal và stop condition |
| **Verification** | Traffic tổng, user SLI, per-cohort, data invariants và stability |
| **Communication** | Không nói restored khi mới pause hoặc route-off |
| **Learning** | Có action items và phép thử chống tái diễn |

Có thể bắt đầu bằng tabletop trên giấy, sau đó thử trong sandbox hoặc game day có kiểm soát. Chỉ diễn tập trên production nếu đã phê duyệt phạm vi, rủi ro, điều kiện dừng và quan sát tác động.

## 30. Những sai lầm và phản xạ dễ gây sự cố thứ hai

| Phản xạ thiếu an toàn | Vì sao có thể sai | Cách sửa |
|---|---|---|
| “Pause là canary đã biến mất.” | B vẫn phục vụ cohort hiện tại | Kiểm tra actual routing và in-flight |
| “Weight B=0 nghĩa là 0 users B.” | Sticky session, header match, client cache, worker | Đo exposure thực và trạng thái residual |
| “Canary 1% nên không nghiêm trọng.” | Nhóm nhỏ có thể chứa thanh toán quan trọng hoặc sai dữ liệu | SEV theo impact/risk |
| “Route-off ngay luôn an toàn.” | A thiếu capacity hoặc không hiểu state B | Safety gate capacity/compatibility |
| “Stable từng tốt nên chắc vẫn khỏe.” | Load, schema, provider và config đã đổi | Test với trạng thái hiện tại |
| “Đẩy Pod B xuống 0 để không còn lỗi.” | Session/job có thể bị cắt và retry trùng | Stop assignment và drain an toàn |
| “B error rate=0 sau shift nên fix xong.” | B không còn traffic | Kiểm tra tổng user SLI, không chỉ B |
| “Giảm flag percentage là tắt hết.” | Allowlist/rule precedence và SDK cache | Kiểm tra effective targeting |
| “Canary còn lỗi thì cứ giữ khách để quan sát.” | Tiếp tục gây thiệt hại không cần thiết | Bảo vệ người dùng, tái hiện ở nơi cô lập |
| “Rollback image sẽ đảo dữ liệu.” | Schema, messages và external effects vẫn tồn | Data Owner và compatibility tests |
| “Dừng HTTP route là dừng workers.” | Consumer/job có đường riêng | Queue/worker plan riêng |
| “Một synthetic probe pass là đủ.” | Không đại diện region/tenant/client khác | Kiểm tra cohort, volume và dữ liệu |
| “Rút canary rồi phát hành lại luôn.” | Chưa biết lỗi/guardrail, release có thể tái gây sự cố | Giữ promotion blocked, revalidate và canary mới |
| “Do người deploy bất cẩn.” | Che thiếu guardrail, observability và stop path | Blameless review với owner/action cụ thể |

## 31. Bài tập áp dụng có lời giải

### Bài A — Pause và route-off

B đang nhận 5% traffic, tỷ lệ thanh toán lỗi cao. Release owner pause pipeline, nhưng B còn nhận request.

**Câu hỏi:** Đã hoàn thành giảm thiểu chưa?

**Gợi ý:** Chưa. Pause chỉ ngăn promotion. Xác minh traffic B còn bao nhiêu, xét route-off/flag-off theo safety gate, quản lý session/job đang chạy và theo dõi user SLI.

### Bài B — Tính tải khi chuyển weight

A đang nhận 19.000 request/phút, B nhận 1.000 request/phút. Giả sử tất cả traffic đều có thể chuyển và tốc độ tổng không đổi.

**Câu hỏi:** Sau shift B=0, A nhận bao nhiêu? Tăng bao nhiêu phần trăm?

**Gợi ý:** A ≈ 20.000/phút, tăng 1.000/19.000 ≈ **5,26%**. Đây là ước lượng; thực tế phải xét stickiness, cache và retry, cùng headroom của A.

### Bài C — Canary 2% làm tăng DB calls

B 2% traffic, mỗi giao dịch B gây 4 DB calls, A 1 call. Tổng 10.000 giao dịch/phút.

**Câu hỏi:** Tổng DB calls gần bao nhiêu và mức tăng so với tất cả chạy A?

**Gợi ý:** 9.800 × 1 + 200 × 4 = **10.600/phút**, tăng 600/10.000 = **6%**. Nếu DB đã sát bão hòa, tăng nhỏ về phần trăm cũng có thể gây ảnh hưởng lớn.

### Bài D — 0% weight nhưng còn WebSocket

Gateway đặt B=0%, nhưng còn 50 WebSocket connections đến B.

**Câu hỏi:** Có được nói 0 user ở B chưa?

**Gợi ý:** Không. Weight thường tác động assignment mới; kết nối cũ vẫn còn. Kiểm tra session lifecycle, drain/handoff và số lượng user thực.

### Bài E — Stable thiếu capacity

Canary B phục vụ 30% tổng 50.000 request/phút; A đã chạy 35.000/phút và chỉ được kiểm chứng ổn định ở 40.000/phút.

**Câu hỏi:** Shift B về A ngay có cơ sở an toàn không?

**Gợi ý:** Chưa. A có thể phải nhận 50.000/phút, vượt mức thử 40.000. Cân nhắc warm-up/scale, hạn chế tải, degrade hoặc giảm theo checkpoint tùy mức tác hại của B.

### Bài F — Flag percentage bằng 0

Một tenant được allowlist cho tính năng mới, mọi nhóm khác được gán theo percentage. Người trực giảm percentage từ 10% xuống 0%.

**Câu hỏi:** Tenant kia có hết nhận tính năng?

**Gợi ý:** Không nếu allowlist vẫn trả true. Cần xem thứ tự rule và exposure, quyết định thay targeting có kiểm chứng nghiệp vụ.

### Bài G — B ghi enum mới

Canary B đã tạo trạng thái PENDING_REVIEW. A chỉ biết PAID/FAILED; một người đề xuất chuyển mọi giao dịch về A.

**Câu hỏi:** Rủi ro chính?

**Gợi ý:** A có thể xử lý sai trạng thái, gây retry/thu tiền trùng hoặc đánh dấu failed sai. Cần old-reader/new-data compatibility, domain owner và phương án flag/degrade/fix-forward an toàn.

### Bài H — Client offline

Flag-off được lưu lúc 10:00, mobile SDK poll 60 giây nhưng có thiết bị offline nhiều giờ.

**Câu hỏi:** Có thể nói 100% client đã tắt sau một phút?

**Gợi ý:** Không. Cần client effective exposure và server-side safety/fallback; không thể bảo đảm propagation cho thiết bị offline.

### Bài I — Global SLI tăng nhưng tenant lỗi

Sau route-off B, global success 99,9%, nhưng tenant T vẫn dùng header route canary và không tạo đơn.

**Câu hỏi:** Đã restored toàn hệ thống?

**Gợi ý:** Chưa. Kiểm tra header rule precedence, tenant SLI, synthetic và actual exposure. Ghi phạm vi còn lỗi.

### Bài J — Queue consumer riêng

HTTP route đã về A; worker B vẫn đọc message và tạo hóa đơn sai.

**Câu hỏi:** Vì sao route-off chưa đủ?

**Gợi ý:** Background worker có assignment riêng. Cần dừng nhận việc mới, kiểm tra checkpoint/in-flight, format event và hậu quả đã ghi; không kill/replay vô căn cứ.

### Bài K — Timeout giao dịch thanh toán

100 client requests timeout, provider xác nhận 43 giao dịch đã xử lý thành công. Đội muốn retry cả 100 sau khi route về A.

**Câu hỏi:** Có an toàn?

**Gợi ý:** Không. Timeout không đồng nghĩa thất bại; cần business transaction ID, idempotency và đối soát có thẩm quyền, không replay mù.

### Bài L — Canary metric hết request

Sau route-off B, metric của B không có sample; dashboard điền tỷ lệ thành công 100%.

**Câu hỏi:** Có thể dùng đó để xác nhận đã khắc phục bug ở B?

**Gợi ý:** Không. Thiếu request nghĩa là chưa biết hiệu quả của B sau thay đổi. Dùng tổng user success, traffic, A health và trạng thái B không được promote lại.

### Bài M — Chuyển cohort theo request

Router gán mỗi request ngẫu nhiên B 10%. Một người dùng thực hiện checkout nhiều bước.

**Câu hỏi:** Rủi ro?

**Gợi ý:** Các bước có thể đi qua phiên bản khác nhau, gây mismatch session/transaction. Cần khả năng cross-version hoặc sticky assignment theo transaction và drain an toàn.

### Bài N — Rollback và “dữ liệu cũ”

Release B thay schema, Data Owner chưa xác nhận A có thể đọc dữ liệu B; release owner nói chỉ route-off chứ không rollback binary nên không có rủi ro.

**Câu hỏi:** Nhận định đúng không?

**Gợi ý:** Không. Route-off cũng làm **request mới đến A** đọc dữ liệu B đã ghi; cần compatibility dù không đổi binary.

### Bài O — Rủi ro khi giữ test users

Canary lỗi tính phí và đang thu sai tiền. Nhóm muốn giữ 1% khách hàng trên B để lấy log trong 30 phút.

**Câu hỏi:** Có phù hợp?

**Gợi ý:** Không nên tiếp tục cho người dùng chịu sai dữ liệu chỉ để thu mẫu. Cần bảo vệ đường ghi, ngừng exposure và thu bằng chứng qua logs/snapshot hoặc môi trường cô lập theo quyền.

### Bài P — Giao tiếp trạng thái

IC được báo “rollout paused” và communications lead muốn công bố “dịch vụ đã khôi phục”.

**Câu hỏi:** Thiếu bằng chứng nào?

**Gợi ý:** Routing thật, sessions/jobs còn lại, stable capacity, tổng user SLI, data invariants, ổn định và phần còn tồn. Cần nói đúng “đã ngừng mở rộng” cho tới khi có kết quả phục hồi.

## 32. Postmortem không đổ lỗi: cải tiến đường rút canary

Một postmortem chỉ ghi “người trực chưa giảm weight kịp” sẽ bỏ qua các câu hỏi thiết yếu:

- Guardrail có phát hiện business errors theo cohort đủ sớm?
- Rollout controller có chặn promotion khi telemetry thiếu hay khi SLI xấu?
- Đường **pause/route-off/drain** có được diễn tập và ủy quyền trước?
- Có nhìn được **actual routing và session exposure**, hay chỉ requested weights?
- Stable capacity đã được dự trù để tiếp nhận lại canary chưa?
- Có test old-reader/new-data, session và event compatibility không?
- Có cơ chế để chặn write nguy hiểm mà không cắt giao dịch đã commit không?
- Feature flag targeting và allowlist được kiểm tra tự động chưa?
- Vì sao support nhận ra lỗi trước các alert nghiệp vụ?
- Có công cụ đối soát payment/queue không, hay phải làm thủ công khi khẩn?
- Thông điệp nào đã làm các nhóm hiểu sai giữa pause và restored?
- Những điều kiện hệ thống nào khiến người trực chọn phương án hợp lý lúc đó nhưng kết quả vẫn không đạt?

### 32.1. Các action items có phép kiểm chứng

| Điều kiện góp phần | Cải tiến | Owner theo vai trò | Bằng chứng hoàn thành |
|---|---|---|---|
| Canary business SLI không có | Thêm SLI checkout theo version/cohort/region với mẫu số hợp lệ | Observability/SRE | Lỗi giả lập khiến guardrail chặn promotion |
| Không biết requested vs actual weight | Expose routing generation và actual traffic split | Gateway Owner | Drill phân biệt weight 0 với header-route còn active |
| Stable quá tải khi shift | Capacity reserve/warm-up và tự kiểm tra headroom trước route-off | Platform Owner | Game day shift không vượt saturation giới hạn |
| Không có safe session drain | Xây transaction-aware drain và theo dõi active sessions | Service Owner | Drill không làm trùng payment khi route-off |
| Event format B khác A | Contract test B-producer → A-consumer | Messaging/Data Owner | Build/release chặn tổ hợp không tương thích |
| Flag targeting còn allowlist | Kiểm thử effective evaluation cho ưu tiên rule và tenant | Feature Owner | Test percentage=0 vẫn phát hiện allowlist |
| Client SDK cache kéo dài | Server-side safety/fallback có kiểm soát | Client/Backend Owner | Offline client drill không tiếp tục side effect nguy hiểm |
| Queue worker vẫn chạy | Runbook worker safe checkpoint, queue version telemetry | Data/Platform Owner | Drill không mất hoặc replay trùng message |
| Pending payments bị bỏ quên | Idempotency, ledger reconciliation và ownership | Payment Operations | Test timeout có kết quả provider không tạo thu trùng |
| Communication nhầm pause với restored | Status model và mẫu thông báo có kiểm chứng scope | Incident Process Owner | Tabletop các vai trả lời đúng trạng thái |

**Blameless không loại bỏ trách nhiệm công việc**. Cần ghi đúng quyết định, owner và hậu quả nhưng xem điều kiện thiếu kiểm thử, thiếu quyền hoặc thiếu telemetry làm sai sót dễ xảy ra. Một item hoàn thành khi có phép thử chứng minh năng lực tốt lên, không chỉ khi ticket “Done”.

## 33. Checklist một trang: rút canary an toàn

Trước khi khép lại quyết định chuyển khỏi B hoặc thu hẹp cohort, kiểm tra:

- [ ] **Impact/SEV:** Hành trình, số người dùng/giao dịch, rủi ro dữ liệu, phạm vi và mức ảnh hưởng được xác nhận?
- [ ] **Canary identity:** Artifact, config, feature revision, region, tenant và cơ chế assignment thật đã biết?
- [ ] **Evidence:** Có SLI good/bad theo A/B, traffic, số mẫu và synthetic/client signals?
- [ ] **Promotion:** Đã ngăn mở rộng không cần thiết theo quyền, có xác minh controller?
- [ ] **Exposure:** Requested weight/flag khác actual request/session/job exposure thế nào?
- [ ] **Routing priority:** Header/cookie/allowlist/mesh subset có còn đưa traffic vào B?
- [ ] **Capacity:** Stable pool, database, provider và vùng đích có headroom, warm-up đủ?
- [ ] **Compatibility:** A đọc/ghi được state, schema, message, cache/session do B tạo?
- [ ] **Security/data:** Không làm yếu IAM/WAF, không ghi trùng, mất trạng thái hay split-brain?
- [ ] **Async:** Worker B, queue, cron, in-flight jobs và DLQ có owner/safe checkpoint?
- [ ] **Client:** Mobile/offline/SDK cache có đường fallback và thông tin scope rõ?
- [ ] **Plan:** Phạm vi chuyển, owner, quyền, expected signal, stop/fallback và checkpoint được ghi?
- [ ] **Execution:** Đã kiểm tra control plane applied/effective và traffic distribution thực?
- [ ] **Drain:** In-flight sessions, streaming connections, transactions và job tồn đọng được xử lý an toàn?
- [ ] **User outcome:** Tổng giao dịch hợp lệ, traffic, per-cohort SLI và end-to-end phục hồi?
- [ ] **Data outcome:** Pending/unknown transactions, duplicate/missing records và queue lag được theo dõi?
- [ ] **Stability:** Đã quan sát đủ qua TTL, retry, cache, session và batch?
- [ ] **Status:** Có phân biệt promotion stopped, traffic shifted, drained và restored?
- [ ] **Communication:** Người dùng và nội bộ nhận thông tin đúng mức chắc chắn, có mốc cập nhật?
- [ ] **Residual work:** Hậu quả tồn có Data/Service Owner, kế hoạch và thời hạn rõ?
- [ ] **Reintroduction:** B không tự promote lại trước fix, compatibility test và guardrail?
- [ ] **Learning:** Postmortem, runbook, capacity và exposure tests có action items kiểm chứng?

Năm câu hỏi giữ nhịp khi ứng phó:

> **Chúng ta mới dừng mở rộng, hay đã ngừng cho khách hàng mới tiếp xúc bản canary?**  
> **Người dùng, session, job và dữ liệu nào vẫn còn ở đường canary?**  
> **Bản ổn định có đủ capacity và hiểu đúng trạng thái do canary tạo ra không?**  
> **Sau khi shift, dữ liệu và hành trình người dùng đã tốt lên hay chỉ có backend canary hết request?**  
> **Điều gì vẫn chưa được xác minh, ai chịu trách nhiệm và làm sao ngăn bản lỗi được mở lại?**

**Chuyển khỏi bản canary hoặc thu hẹp tập người dùng thử nghiệm là quá trình giảm tiếp xúc có kiểm chứng, không phải chỉ kéo một thanh tỷ trọng về 0.** Khi đội kết hợp được dữ kiện phiên bản, rule targeting, routing thực, session/queue state, capacity và tính đúng dữ liệu, Incident Command có thể giới hạn tác động nhanh mà không tạo thêm outage. Một đường rút canary được diễn tập, có stop condition và trạng thái truyền thông rõ ràng là thành phần quan trọng của năng lực quản lý sự cố DevOps tin cậy.
