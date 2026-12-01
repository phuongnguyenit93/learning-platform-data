# Phân biệt dịch vụ hoạt động lại với phục hồi đầy đủ chức năng

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **process còn sống**, **instance sẵn sàng nhận traffic**, **đường API hoạt động**, **khả năng phục vụ một phần** và **phục hồi đầy đủ các chức năng trong phạm vi dịch vụ**.
- Giải thích vì sao tín hiệu `up`, readiness, HTTP 2xx, deployment thành công hay CPU bình thường **không đủ** chứng minh người dùng hoàn tất được hành trình nghiệp vụ.
- Lập **ma trận năng lực/chức năng** (*capability matrix*) theo hành trình, vùng, loại khách hàng, phiên bản và phụ thuộc; ghi rõ các chức năng **khỏe, suy giảm, vô hiệu hóa, chưa kiểm chứng** hoặc **có rủi ro dữ liệu**.
- Chọn phép xác minh end-to-end cho luồng đồng bộ, bất đồng bộ và các tính năng ít traffic; định nghĩa **business SLIs, điều kiện an toàn, độ trưởng thành của outcome và cửa sổ ổn định**.
- Thiết kế quy trình bật lại chức năng đã tắt bằng feature flag/circuit breaker hoặc sau rollback **theo từng nấc**, với kiểm tra tính tương thích, idempotency, capacity và điều kiện hoàn tác.
- Điều phối xác nhận trong **Incident Command**, truyền thông trung thực khi “dịch vụ hoạt động nhưng chưa đầy đủ”, bàn giao tồn đọng, viết postmortem không đổ lỗi và cải tiến runbook/diễn tập.

## 1. Sự trở lại của một endpoint chưa phải là sự trở lại của dịch vụ

Giả sử một nền tảng thương mại bị gián đoạn. Đội on-call rollback một bản cập nhật và thấy:

- Kubernetes pods chuyển sang `Ready`, gateway trả HTTP 200/202 gần như toàn bộ.
- Trang danh mục hàng hóa mở được, API đăng nhập hoạt động.
- Đặt hàng mới được chấp nhận nhưng trạng thái **CONFIRMED** đến chậm vì order worker chưa xử lý xong.
- Tính năng **hoàn tiền** vẫn bị tắt bằng feature flag nhằm tránh giao dịch trùng.
- **Xuất hóa đơn** hoạt động trở lại nhưng hàng đợi còn dài, nhiều khách chưa tải được file đúng hạn.

Có thể nói **“một phần dịch vụ đã hoạt động lại”**. Không được nói **“toàn bộ chức năng đã phục hồi”** nếu các hành trình quan trọng vẫn bị chặn hoặc nghĩa vụ dữ liệu chưa an toàn.

Đây là trọng tâm của chương **Phục hồi dịch vụ** trong **DEVOPS_INCIDENT_MANAGEMENT**. Trong một incident, việc khôi phục năng lực kỹ thuật là bước cần thiết, nhưng quyết định recovered phải xét **người dùng thực hiện được việc gì** và các điều kiện đúng đắn, ổn định, xử lý tồn đọng.

> **Nguyên tắc:** Không dùng một con số “service up” để thay cho việc kiểm chứng **danh sách các chức năng**. Chỉ công bố phạm vi đã khôi phục mà bằng chứng thực sự hỗ trợ.

### 1.1. Cùng một thời điểm có thể có nhiều mức phục hồi

| Mức | Câu hỏi xác minh | Tín hiệu điển hình | Chưa được suy ra |
| --- | --- | --- | --- |
| **Liveness** | Process còn chạy và phản hồi kiểm tra nội bộ không? | Liveness probe/heartbeat | Instance có nhận được request thật không |
| **Readiness** | Instance có được phép nhận traffic theo chính sách sẵn sàng không? | Readiness probe, endpoints/service discovery | Mọi dependency/feature đều khỏe |
| **API/transport availability** | Request tới route có được xử lý và trả response? | Edge success, latency, timeout | HTTP 202 đã hoàn thành tác vụ bất đồng bộ |
| **Core journey available** | Chức năng cốt lõi có kết quả người dùng đúng hạn? | Checkout completion, user session thành công | Các chức năng khác như refund/export đều được mở |
| **Degraded functional mode** | Một số hành trình hoạt động, số khác tạm hạn chế/tắt | Capability matrix, feature flags, fallback | Đã đạt trạng thái **đầy đủ chức năng** |
| **Full functional restoration** | Các chức năng trong phạm vi đã công bố đạt mức phục vụ và an toàn đã quy định | Business SLIs theo feature/cohort, thử end-to-end, audit | Công việc postmortem đã hoàn tất |
| **Operational closure** | Incident được bàn giao/đóng theo policy, có giám sát và owner tồn đọng | IC decision, communication, action log | Mọi cải tiến dài hạn đã triển khai |

Các nhãn là **mô hình học tập**, không phải thang trạng thái bắt buộc trong mọi tổ chức. Có nơi chỉ dùng “mitigated”, “monitoring”, “resolved”. Điều quan trọng là truyền thông **nghĩa thực tế**, không phải tên trạng thái.

### 1.2. “Phục hồi đầy đủ” phải có phạm vi

“Đầy đủ chức năng” không nhất thiết yêu cầu hệ thống không còn bất kỳ bug nhỏ nào. Nó có nghĩa **toàn bộ những hành trình và thuộc tính dịch vụ thuộc phạm vi cam kết phục hồi** đã đạt tiêu chí đã được xác định/chấp thuận: khả dụng, hiệu năng, đúng đắn dữ liệu, bảo mật và trải nghiệm các cohort quan trọng.

Nếu một chức năng ít ưu tiên vẫn cố ý tắt, tổ chức có thể quyết định **core service recovered with known degradation** theo chính sách; nhưng không được đồng thời tuyên bố “full functionality restored” như thể chức năng đó đã hoạt động.

Phân biệt **phạm vi đã hứa với người dùng**, **chức năng cốt lõi**, **chức năng bổ sung**, và **các ràng buộc không được đánh đổi** (ví dụ không charge trùng, không lộ dữ liệu, không ghi sai đơn hàng). Đừng tự thay đổi phạm vi sau khi nhìn thấy số liệu để dễ đạt trạng thái recovered.

## 2. Vì sao các phép đo hạ tầng thường tạo cảm giác phục hồi giả?

### 2.1. Liveness, readiness và dependency health

Một liveness probe chủ yếu giúp biết process còn chạy hay bị kẹt tới mức cần khởi động lại. Readiness cho biết instance **theo điều kiện probe được cấu hình** có nên nhận traffic hay không. Cả hai có thể được thiết kế rất đơn giản, ví dụ trả 200 khi HTTP server đang lắng nghe.

Khi đó hệ thống có thể:

- Pod Ready nhưng không truy cập được payment provider.
- `GET /health` trả 200 trong khi **refund flag** vẫn là OFF.
- API trả 202 vì đã enqueue, dù consumer đã crash.
- Service có CPU và RAM bình thường nhưng đang chờ DB lock hoặc pool.
- Deployment báo `Available` dù một đường xử lý chỉ dành cho khách doanh nghiệp có lỗi schema.
- Synthetic “mở trang chủ” pass, nhưng “đặt hàng → xác nhận → tải hóa đơn” fail.

Nên có nhiều lớp kiểm tra phù hợp: **liveness đơn giản, readiness có ngữ nghĩa rõ, dependency check hợp lý và user journey SLI riêng**. Không nhét toàn bộ dependencies vào liveness rồi restart hàng loạt khi một provider bên ngoài chậm; cũng không coi readiness 200 là bằng chứng mọi chức năng khỏe.

### 2.2. Thành công đồng bộ khác kết quả bất đồng bộ

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Checkout API
    participant Q as Queue
    participant W as Order Worker
    participant P as Payment Provider
    participant D as Order DB
    U->>A: POST /checkout
    A->>D: Lưu order PENDING
    A->>Q: Publish order.created
    A-->>U: 202 Accepted
    Note over U,A: Pha tiếp nhận hoạt động
    Q->>W: Deliver order.created
    W->>P: Xác minh payment outcome
    P-->>W: Provider result
    W->>D: Commit trạng thái cuối
    Note over U,D: Chỉ thành công khi trạng thái cuối đúng hạn và an toàn
```

Trong luồng này, HTTP 202 cho biết **yêu cầu được tiếp nhận theo hợp đồng API**, không tự chứng minh job được xử lý, payment an toàn hay người dùng nhận trạng thái cuối. Một broker ACK cũng không nhất thiết là database commit.

Cần tách **technical success per hop** khỏi **business success per logical operation**. Correlation ID/trace ID giúp tìm đường đi, nhưng trạng thái nghiệp vụ được xác nhận mới trả lời “chức năng đã thực sự hoạt động chưa?”.

### 2.3. “Không có lỗi” có thể vì không có ai dùng chức năng

Giả sử nút “Hoàn tiền” bị ẩn qua feature flag. Endpoint refund ghi **0 request** và **0 lỗi** trong 30 phút. Phép đo này không thể chứng minh refund khỏe; người dùng thậm chí **không được phép bắt đầu hành trình**.

Cần quan sát cả:

1. **Tính khả dụng của chức năng:** nút/route/khả năng được mở đúng đối tượng hay không.
2. **Nhu cầu hoặc intent:** người dùng đủ điều kiện có thể thử thao tác hay bị chặn trước khi có request?
3. **Tỷ lệ thành công trên tập đủ điều kiện:** có tử số và mẫu số hợp lệ.
4. **Độ trễ hoàn tất và trạng thái cuối:** chỉ khi outcome đã trưởng thành.
5. **Synthetic/integration checks an toàn** cho các feature không có traffic thật.

Không được biến series không tồn tại (*no data*) thành “0 lỗi và 100% success”. **Không có bằng chứng hoạt động** là trạng thái **chưa kiểm chứng**, không phải recovered.

## 3. Lập bản đồ chức năng cần phục hồi

### 3.1. Phân loại theo hành trình người dùng, không chỉ service name

Một hệ thống có thể gồm nhiều container nhưng chỉ phục vụ một hành trình, hoặc một service duy nhất chứa nhiều tính năng độc lập. Hãy bắt đầu từ **capabilities** mà người dùng cần:

| Nhóm | Hành trình/capability | Mức quan trọng minh họa | Điều kiện để nói khỏe |
| --- | --- | --- | --- |
| **Truy cập** | Đăng nhập, refresh session, phân quyền | Cốt lõi | Login và truy cập tài nguyên phù hợp thành công, không mở sai quyền |
| **Khám phá** | Tìm kiếm/xem sản phẩm | Cốt lõi theo dịch vụ | Có kết quả đúng/đủ mới trong latency mục tiêu |
| **Giao dịch** | Checkout, thanh toán và xác nhận đơn | Cốt lõi | Trạng thái cuối đúng hạn; không mất/trùng charge |
| **Hậu giao dịch** | Hủy đơn, hoàn tiền, tra cứu trạng thái | Quan trọng với nghĩa vụ người dùng | Request được chấp nhận hợp lệ và kết quả cuối đối soát được |
| **Tài liệu** | Tạo/tải hóa đơn | Có thể trọng yếu tùy pháp lý/nghiệp vụ | File đúng, truy cập được, không lộ dữ liệu, hoàn tất đúng hạn |
| **Thông báo** | Email/SMS/push cập nhật đơn | Tùy hợp đồng | Trạng thái giao nhận theo cam kết, không gửi trùng/nhầm người |
| **Quản trị** | Các thao tác admin và hỗ trợ | Quan trọng khi phục hồi | Quyền, audit, workflow sửa chữa/đối soát đúng |

“Quan trọng” không phải thuộc tính tuyệt đối. Ví dụ xuất hóa đơn có thể là **bắt buộc** đối với một nghiệp vụ nhưng là tiện ích bổ sung ở nghiệp vụ khác. Trong incident, IC cùng business owner xác nhận **feature nào thuộc phạm vi quyết định**, thay vì tự hạ mức quan trọng để đóng sự cố.

### 3.2. Ma trận trạng thái chức năng (*capability matrix*)

Dùng trạng thái đủ tách biệt để không lẫn “đã bật” với “đã kiểm chứng”:

| Trạng thái | Nghĩa rõ ràng | Bằng chứng cần có |
| --- | --- | --- |
| **HEALTHY** | Chức năng mở cho phạm vi xét và đạt mục tiêu người dùng, an toàn | End-to-end SLI/synthetic, outcome đủ hạn, audit |
| **DEGRADED** | Có thể dùng nhưng chậm/giới hạn hơn cam kết | Latency hoặc completion thấp; mô tả nhóm chịu tác động |
| **DISABLED** | Chủ động tắt để bảo vệ hệ thống/dữ liệu | Feature flag/routing được xác minh có hiệu lực |
| **FAILED** | Đường chức năng lỗi hoặc không thể hoàn tất | Tỷ lệ lỗi, timeout, bad business outcome |
| **UNKNOWN** | Không đủ traffic, dữ liệu, coverage hoặc phép kiểm tra đáng tin | Thiếu mẫu, telemetry mất, synthetic chưa chạy |
| **RECOVERING** | Đang cải thiện nhưng thiếu một hay nhiều gate | Business SLI tăng nhưng backlog/unknown còn tồn |

Một feature có thể ở **HEALTHY** trong region B, **DISABLED** tại region A và **UNKNOWN** cho mobile app đời cũ. Vì vậy matrix cần thêm chiều **cohort/phạm vi**, không chỉ một trạng thái toàn cầu.

Ví dụ tại một thời điểm sau rollback:

| Capability | Region A – Web | Region A – App cũ | Region B | Ghi chú |
| --- | --- | --- | --- | --- |
| Đăng nhập | HEALTHY | HEALTHY | HEALTHY | Auth SLI đủ mẫu |
| Đặt hàng → confirmed | RECOVERING | DEGRADED | HEALTHY | App cũ có timeout riêng |
| Refund | DISABLED | DISABLED | HEALTHY | Flag bảo vệ charge trùng tại A |
| Tạo/tải hóa đơn | DEGRADED | UNKNOWN | HEALTHY | Queue age cao; app cũ thiếu kiểm chứng |
| Theo dõi đơn | HEALTHY | HEALTHY | HEALTHY | Đọc trạng thái được, không chứng minh trạng thái cuối đúng |

Đọc bảng trên, ta có thể tuyên bố **đăng nhập đã hoạt động trở lại**, nhưng không thể tuyên bố **đầy đủ chức năng ở region A**.

### 3.3. Kiểm tra chức năng theo chuỗi phụ thuộc

```mermaid
flowchart LR
    U[User journey] --> G[Gateway / Auth]
    G --> O[Order API]
    O --> DB[(Order DB)]
    O --> Q[[Event Queue]]
    Q --> W[Order Worker]
    W --> P[Payment Provider]
    W --> F[Invoice Renderer]
    F --> S[(Object Storage)]
    W --> N[Notification]
    P --> DB
```

Một phép đo “gateway 200” kiểm chứng một đoạn của đồ thị. Để xác nhận full functionality cần kiểm chứng **các nhánh thuộc hợp đồng chức năng**, theo đúng đường đi và trạng thái cuối. Chỉ vì dependency “UP” không có nghĩa mỗi thao tác qua dependency đúng; một provider có thể trả 200 cho status endpoint nhưng hoàn tiền đang bị rate limit.

Không cần chạy mọi possible path với mọi tổ hợp dữ liệu ở production. Thay vào đó thiết kế **feature coverage matrix dựa trên rủi ro**, ưu tiên các đường trọng yếu, cohort từng bị ảnh hưởng và đường có side effect; phần chưa kiểm chứng phải được ghi rõ.

## 4. Chuyển ma trận chức năng thành điều kiện xác minh

### 4.1. Mỗi feature có một định nghĩa thành công thực

Một entry nên có:

- **Capability ID và chủ sở hữu**: `checkout-confirm`, `refund`, `invoice-download`.
- **Phạm vi**: region/tenant/client version/payment method/role.
- **Entry condition**: người dùng đủ quyền/đủ điều kiện bắt đầu thao tác.
- **Business success**: trạng thái cuối đúng, được xác minh, trong thời hạn.
- **SLI và cửa sổ**: tử số, mẫu số, deadline, nguồn audit, độ trưởng thành của outcome.
- **Độ bao phủ kiểm tra**: real-user metrics, synthetic, canary, feature-flag effectiveness.
- **Safety invariants**: không charge trùng, sai quyền, mất đơn/hóa đơn.
- **Backlog/residual**: công việc cũ cần hoàn tất hoặc có owner và kế hoạch theo policy.

Ví dụ **thành công xuất hóa đơn** không phải “worker log complete” nếu file PDF bị lưu sai tenant hoặc không truy cập được. Cần kiểm tra file đúng, object storage/permissions, API download và thời gian sẵn sàng.

### 4.2. Ba loại điều kiện không thay thế cho nhau

| Nhóm điều kiện | Ví dụ | Vai trò |
| --- | --- | --- |
| **Functional gate** | Refund được bật, nghiệp vụ hoàn tất đúng hạn, mobile client hoạt động | Xác nhận chức năng được cung cấp |
| **Performance/stability gate** | Success rate và p95 end-to-end đạt ngưỡng qua các cửa sổ trưởng thành | Tránh công bố từ một điểm hồi phục tạm |
| **Safety/data gate** | Không charge trùng, không cross-tenant access, các unknown có quy trình xử lý | Không đánh đổi tính đúng đắn lấy tốc độ |

Thêm **coverage/observability gate**: phép đo đủ đáng tin để xác minh các điều kiện trên. **Chức năng bật lại nhưng không có dữ liệu đánh giá** là “enabled, not yet verified”, không phải HEALTHY.

### 4.3. Một bảng điều kiện minh họa cho từng chức năng

Những ngưỡng sau **chỉ để học**, không phải SLO mặc định:

| Chức năng | Thành công đúng nghĩa | Ngưỡng ví dụ | Gate an toàn |
| --- | --- | --- | --- |
| Checkout | Logical order đạt CONFIRMED đúng hạn 2 phút | ≥ 99,0% qua 2 cửa sổ trưởng thành | Không tạo payment/order trùng |
| Refund | Yêu cầu refund hợp lệ có trạng thái provider/ledger nhất quán trong 5 phút | ≥ 99,0% qua 2 cửa sổ trưởng thành | Không hoàn quá số tiền/hoàn lặp |
| Invoice | File hợp lệ, download được trong 3 phút | ≥ 98,5% qua 2 cửa sổ trưởng thành | Không lộ sai invoice/tenant |
| Search | Query hợp lệ trả kết quả đúng phạm vi trong mục tiêu latency | Theo SLO đã định | Không trả dữ liệu bị cấm/không thuộc quyền |
| Notification | Trạng thái gửi theo hợp đồng, không gửi nhầm | Theo cam kết user journey | Không gửi lặp thông tin nhạy cảm |

Đặc biệt với **refund**, “provider trả accepted” có thể chỉ là đầu quy trình. Thời hạn hoàn tất 5 phút là giả định cho case, không tương đương thời hạn hoàn tiền thực tế trong các mạng lưới thanh toán. Định nghĩa sản xuất phải theo provider contract và trải nghiệm khách hàng.

### 4.4. Số mẫu và định nghĩa mẫu số

**Đơn vị đo phải là logical operation**, không phải số lần HTTP retry hoặc broker delivery. Nếu mỗi refund được thử lại ba lần, số attempts là 3 nhưng người dùng chỉ có **một** refund intent.

Một hệ thống feature flag đã vô hiệu hóa refund có thể ghi **0 refund API requests** vì nút UI bị ẩn. Khi không có attempt, **không thể tính completion 0/0 thành 100%**, cũng không được bịa một mẫu số từ traffic checkout. Cần dùng **availability state** của feature và/hoặc synthetic theo quy trình an toàn để xác định tính khả dụng.

Nếu có các refund intent được ghi nhận độc lập ở UI/entrypoint và route trả `503`, những intents này có thể nằm trong mẫu số **khi hợp đồng SLI định nghĩa vậy**. Không trộn “không có nhu cầu” với “người dùng bị cấm thao tác”.

## 5. Các chức năng có thể suy giảm theo nhiều cách

### 5.1. Read-only mode và mất khả năng ghi

Một dịch vụ có thể cho phép người dùng **xem** dữ liệu nhưng tắt **ghi/thay đổi** để bảo vệ tính nhất quán, ví dụ:

- Trang đơn hàng hiển thị lịch sử (read path khỏe).
- Tạo đơn mới hoặc hủy đơn bị tắt (write path chưa phục hồi).
- Dữ liệu đọc từ replica có thể **trễ**, dù API trả 200.

Do đó, “database up” không đủ để nói hệ thống full functional. Kiểm tra đường đọc, đường ghi, quyền hạn và độ mới của dữ liệu. Đừng thực hiện phép ghi test trên dữ liệu thật nếu chưa có giao dịch test được phép và khả năng cleanup/đối soát an toàn.

### 5.2. Fallback hoạt động nhưng chất lượng không tương đương

Một circuit breaker có thể chuyển sang cache cũ hoặc kết quả tìm kiếm tối giản:

- Request hoàn tất rất nhanh nhưng trả dữ liệu **không còn đủ mới**.
- Người dùng xem sản phẩm nhưng không nhìn thấy tồn kho cập nhật.
- Notification gửi chậm qua kênh thay thế hoặc bỏ một số kênh.
- Một đường thanh toán dự phòng chỉ hỗ trợ một tập phương thức nhỏ.

Đây có thể là **degraded service hợp lý để giảm blast radius**, không đồng nghĩa toàn bộ chức năng đã đạt cam kết. Nêu rõ *chất lượng mất đi là gì* và *nhóm người dùng nào chịu ảnh hưởng*.

### 5.3. Feature flag/circuit breaker còn ở chế độ hạn chế

Khi bảo vệ hệ thống, đội có thể tắt refund, tạm dừng job export, chỉ cho phép khách hàng cũ thanh toán hoặc đặt rate limit thấp. Sau khi phần lõi khỏe, các flag này có thể vẫn **OFF**.

Một runbook phục hồi phải có **danh sách control đang thay đổi trạng thái chức năng**, gồm owner, lý do, phạm vi, trạng thái hiện tại, điều kiện bật lại, kiểm tra compatibility, ngày rà soát và tác động người dùng. Nếu thiếu “nhật ký chức năng bị vô hiệu hóa”, IC dễ kết luận sai vì dashboard lỗi không còn báo động.

### 5.4. Hệ thống tiếp nhận yêu cầu nhưng backlog che sự cố

Khi worker hoạt động lại, queue nhận và ack message; tuy nhiên:

- Một số job mới hoàn tất, các job cũ vẫn chờ lâu.
- Consumer retry một poison message làm chặn partition.
- Một số message vào DLQ; ready backlog giảm nhưng nghiệp vụ chưa xong.
- DB state đã cập nhật nhưng webhook/notification chưa tới.
- Renderer tạo file nhưng object storage permissions sai.

Phải đo **end-to-end time** và trạng thái cuối, đồng thời kiểm tra *new operations* và *legacy pending*. Một nhóm người dùng cũ tiếp tục chịu ảnh hưởng dù luồng mới khỏe; thông điệp phục hồi phải mô tả cả hai.

### 5.5. Phụ thuộc bên ngoài tự “healthy” nhưng hợp đồng nghiệp vụ chưa khôi phục

Provider status page có thể báo operational trong khi merchant-specific rate limit, webhook, callback hoặc một endpoint hiếm vẫn lỗi. Đội cần bằng chứng ở **ranh giới tích hợp thật**: response class, latency, callback delivery và kết quả cuối được đối soát; không chỉ tín hiệu status từ bên ngoài.

## 6. Bản đồ trạng thái phục hồi có kiểm soát

### 6.1. Cách chuyển trạng thái mà không đánh đồng

```mermaid
flowchart TD
    A[Incident: nhiều capability lỗi] --> B[Mitigation có hiệu lực]
    B --> C[Technical transport/API hoạt động]
    C --> D[Core journeys đã được xác minh]
    D --> E{Các capability trong scope đều đạt gates?}
    E -- Chưa --> F[DEGRADED: liệt kê DISABLED / FAILED / UNKNOWN]
    F --> G[Khôi phục từng capability có guardrails]
    G --> E
    E -- Đạt --> H[Kiểm tra safety, backlog, data reconciliation]
    H --> I{Đủ stability và coverage?}
    I -- Chưa --> F
    I -- Đạt --> J[Full functionality restored trong phạm vi]
    J --> K[IC xác nhận, truyền thông, monitoring]
```

Đây là **lộ trình kiểm chứng**, không phải state machine kỹ thuật duy nhất. Một incident nghiêm trọng có thể cần tạm quay về degraded mode dù đã bật lại nhiều chức năng để tránh side effect. Thao tác `rollback` cũng có thể làm biến mất một tính năng phiên bản mới; cần xác định **phạm vi chức năng cam kết** sau rollback.

### 6.2. Phục hồi chức năng theo từng nấc (*progressive re-enable*)

Khi bật lại một feature đã được vô hiệu hóa để giảm thiểu, trình tự an toàn thường gồm:

1. **Xác nhận lý do tắt trước đó đã hết hoặc được bảo vệ:** dependency khỏe, lỗi schema được khắc phục, capacity còn headroom.
2. **Kiểm tra dữ liệu tồn và tương thích:** messages trong queue, idempotency records, migrations, DB schema, provider state, client versions.
3. **Chuẩn bị rollback nhanh:** flag/circuit breaker có thể bật lại trạng thái an toàn; người phụ trách và ngưỡng dừng rõ.
4. **Kiểm tra trên dữ liệu test được phép:** synthetic hoặc test tenant không tác động tiền/dữ liệu thật.
5. **Bật một phạm vi nhỏ:** canary/sticky cohort, region/tenant có khả năng giám sát và ranh giới an toàn.
6. **Theo dõi đúng outcome:** business SLI, latency, lỗi bảo mật/dữ liệu, duplicate events và downstream saturation, không chỉ số 2xx.
7. **Mở rộng theo nấc** khi ổn định, giữ audit về các mốc `T_apply`, `T_effective` và outcomes.
8. **Xác minh phạm vi cuối:** mọi cohort quan trọng trong hợp đồng được phục vụ; các flag còn hạn chế được liệt kê/giải quyết.

**Không mặc định thứ tự hay tỷ lệ canary** (1%, 10%, 50%) phù hợp mọi hệ thống. Với thao tác có side effect, cần đánh giá tính an toàn, không thử “một refund thật” chỉ để kiểm tra một nút vừa bật.

### 6.3. Có thể phục hồi “core” nhưng chưa “full”

Trong các trường hợp rủi ro dữ liệu chưa hết, IC có thể quyết định:

- Cho **đặt hàng mới** trở lại trong phạm vi đủ an toàn.
- Giữ **hoàn tiền** ở trạng thái DISABLED, vì idempotency/dữ liệu provider chưa đối soát.
- Giữ **xuất hóa đơn** ở trạng thái DEGRADED với cảnh báo thời gian chờ.
- Công bố **core checkout đã khôi phục, còn các chức năng hậu giao dịch bị hạn chế**.

Đây là lựa chọn minh bạch và có thể đúng về vận hành. Điều sai là sử dụng nhãn **“full functionality restored”** khi ma trận capability còn DISABLED/DEGRADED/UNKNOWN trong phạm vi đã công bố.

## 7. Kiểm chứng chức năng bằng test nhiều lớp

### 7.1. Chọn công cụ theo câu hỏi

| Phương pháp | Kiểm tra tốt | Giới hạn |
| --- | --- | --- |
| Health/readiness probe | Process/instance có sẵn sàng theo logic probe | Không bao phủ hành trình thật và side effect |
| API contract/smoke test | Route, auth, schema, response cơ bản | HTTP thành công có thể không đạt business outcome |
| Synthetic end-to-end | Một hành trình kiểm thử có thể hoàn tất | Chỉ bao phủ đường, region/role và input đã chọn |
| Real-user/business SLI | Kết quả thực tế trên cohort đủ lớn và đủ hạn | Cần định nghĩa tử/mẫu; có ingest delay |
| Distributed traces | Biết nhánh chậm/lỗi giữa các service | Có sampling/mất spans, không đo tỷ lệ lỗi toàn hệ thống |
| Business ledger/audit | Trạng thái cuối, đối soát idempotency | Query cần quyền và hạn chế tải; dữ liệu có thể nhất quán cuối |
| Feature flag/config audit | Feature thực sự enable/disable cho cohort nào | Flag ON không chứng minh flow thành công |
| Support report | Tìm đường lỗi instrumentation bỏ sót | Có thiên lệch và độ trễ phản ánh |

Một chiến lược tốt là kết hợp: **availability configuration + synthetic có ý nghĩa + real-user SLI + nguồn trạng thái cuối**. Nếu thiếu một mắt xích, báo **độ bao phủ chưa đầy đủ**.

### 7.2. Các loại bài test đầu-cuối cần khác nhau

Bài test “login và xem dashboard” không đủ xác minh workflow đổi trạng thái. Với hệ thống giao dịch, cân nhắc:

- **Read path:** đăng nhập, quyền đọc, độ mới và tính đúng dữ liệu.
- **Write path:** tạo một operation test được phép, ghi trạng thái đúng, không trùng.
- **Async completion:** enqueue → consume → commit → người dùng nhìn thấy kết quả.
- **Callback/webhook:** xác minh callback hợp lệ, không tin dữ liệu giả, không xử lý lặp.
- **Failure/idempotency path:** cùng key/operation xử lý duplicate request mà không tạo side effect trùng, chỉ thực hiện trong môi trường kiểm thử an toàn.
- **Permissions/tenant isolation:** người dùng chỉ truy cập dữ liệu của mình, không được nới quyền khi fallback.
- **Compatibility:** client/API versions được hỗ trợ và messages tồn từ phiên bản trước.

Trong production, synthetic nên dùng **test tenant** và đường nghiệp vụ được thiết kế không phát sinh thanh toán thật/notification thật cho người dùng; tuân theo quyền hạn, quota và cleanup. Không làm fault injection vào production đang sự cố chỉ để chứng minh feature đã phục hồi.

### 7.3. Khi chức năng ít traffic

Không có refund requests trong một cửa sổ không đủ để khẳng định refund khỏe. Có thể:

- Kiểm tra feature flag/permission và endpoint routing.
- Dùng synthetic có quyền hạn trong sandbox hoặc provider test mode nếu tích hợp cho phép.
- Giữ capability ở trạng thái **UNKNOWN/UNVERIFIED** cho tới khi có bằng chứng phù hợp.
- Kéo dài cửa sổ theo lưu lượng và nhu cầu nghiệp vụ.
- Ghi điều kiện “đã xác nhận qua synthetic” thay vì nói “100% real users thành công” khi không có traffic thật.

Không cố tạo giao dịch thật để đạt một “sample size” tùy tiện.

## 8. SLI chức năng và một số truy vấn minh họa

### 8.1. Đúng đơn vị logic và cửa sổ đánh giá

Với checkout end-to-end trong 2 phút:

```text
Checkout on-time SLI
  = logical checkouts đã CONFIRMED an toàn trong 2 phút
    / logical checkouts hợp lệ, bắt đầu trong cohort đã đủ hạn

Ví dụ: 994 / 1.000 = 99,4%
```

Với invoice trong 3 phút:

```text
Invoice ready-and-downloadable SLI
  = requests hợp lệ có file đúng, có thể tải trong 3 phút
    / invoice operations hợp lệ đã đủ hạn

Ví dụ: 247 / 250 = 98,8%
```

Các trạng thái **unknown** phải ghi riêng, không loại khỏi mẫu số chỉ để tăng tỷ lệ. “File created” không tự bằng “file downloadable”; cần kiểm tra ACL, object storage consistency và sự tương ứng với business operation.

### 8.2. PromQL chỉ phản ánh một lát cắt

Các tên metric/labels sau **là giả định minh họa**, không khẳng định có sẵn trong bất kỳ hệ thống nào. Kiểm tra loại metric, units, coverage và sampling trước khi đưa vào runbook thật.

HTTP 5xx checkout theo region:

```promql
sum by (region) (
  rate(http_server_requests_total{
    service="checkout-api", route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(http_server_requests_total{
      service="checkout-api", route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Đây là **transport SLI**, không phải on-time checkout. Nếu 5xx series vắng mặt, kết quả phép chia có thể không có series; không tự đọc là 0 khi denominator/telemetry thiếu.

Phần trăm lỗi khi gọi refund integration theo provider, chỉ để tìm dependency:

```promql
sum by (provider, region) (
  rate(payment_refund_requests_total{
    outcome="error"
  }[5m])
)
/
clamp_min(
  sum by (provider, region) (
    rate(payment_refund_requests_total[5m])
  ),
  1e-6
)
```

Khi refund feature DISABLED, có thể **không có outbound requests**; tỷ lệ trên không thể chứng minh đã phục hồi. Dùng feature availability state và synthetic/ledger phù hợp để xác minh.

Queue age cho invoice:

```promql
max by (region) (
  invoice_queue_oldest_ready_age_seconds{
    queue="invoice-jobs"
  }
)
```

Ready queue age **không bao gồm** job in-flight/DLQ ở nhiều broker. Cần business end-to-end latency và outstanding operations riêng.

Tỷ lệ trạng thái feature flag bật, nếu hệ thống phát một gauge cho từng cohort:

```promql
min by (region, feature, cohort) (
  service_feature_enabled{
    service="order-platform"
  }
)
```

Gauge này chỉ xác minh **cấu hình enabled**, không chứng minh tác động thực đến request; nên đối chiếu với flag evaluation logs và routing/instance versions. Không gắn correlation ID hoặc user ID làm label Prometheus vì high cardinality.

### 8.3. Đo business outcome theo logical operations

Một schema giả định có `order_operations` lưu một dòng cho mỗi logical order, `invoice_operations` cho mỗi invoice request và `refund_operations` cho mỗi refund intent.

Ví dụ SQL có giới hạn một cohort, **kiểu PostgreSQL minh họa**, không phải câu lệnh phải chạy trên production:

```sql
-- Chỉ đọc cohort đã đủ 2 phút tại :as_of_utc.
-- Các tham số được binding, không ghép string từ client.
SELECT
  COUNT(*) AS eligible_checkouts,
  COUNT(*) FILTER (
    WHERE final_state = 'CONFIRMED'
      AND confirmed_at IS NOT NULL
      AND confirmed_at <= started_at + INTERVAL '2 minutes'
  ) AS confirmed_on_time,
  COUNT(*) FILTER (
    WHERE outcome_class = 'UNKNOWN'
  ) AS unknown_outcomes
FROM order_operations
WHERE region = 'region-A'
  AND started_at >= :start_utc
  AND started_at < :end_utc
  AND started_at <= :as_of_utc - INTERVAL '2 minutes';
```

**Yêu cầu ngữ nghĩa:** `outcome_class='UNKNOWN'` phải **không giao** với nhóm on-time; late completed là known not-on-time dù hiện trạng thái CONFIRMED. Muốn đối soát, cần ràng buộc để nhóm **on-time / known not-on-time / unknown** loại trừ nhau. Nếu audit bị thiếu ngay giai đoạn incident, chỉ dùng giới hạn logic chứ không tự tính unknown như success.

Truy vấn cần chỉ mục, giới hạn dữ liệu và phân quyền; một full scan vào bảng order trong lúc DB đang quá tải có thể làm incident nặng hơn. Không đưa payment data/PII ra kênh chung khi phân tích.

## 9. Phục hồi công việc tồn và tính đúng đắn dữ liệu

### 9.1. Phục hồi luồng mới khác xử lý backlog cũ

Khi worker được khởi động lại, **new orders** có thể hoàn tất đúng hạn trong khi các order cũ vẫn:

- `PENDING` hoặc đang được xử lý lại.
- Đã được payment provider xác nhận nhưng DB chưa đồng bộ.
- Đã ghi DB nhưng notification chưa được gửi.
- Đang nằm trong DLQ do schema cũ không tương thích với worker mới.
- Bị xử lý trùng do message delivery/replay.

Đội phải tách **recovery for new journeys** và **reconciliation of impacted operations**. Nếu chính sách cho phép recovered với residual work có owner, truyền thông phải ghi rõ điều đó; **không gọi tất cả nghĩa vụ nghiệp vụ đã hoàn tất**.

### 9.2. Bảng kiểm soát tồn đọng

| Nhóm công việc | Dấu hiệu | Tiêu chí trước khi bàn giao/kết thúc |
| --- | --- | --- |
| Ready queue | Depth và oldest ready age tăng | Rate và age được kiểm soát, capacity dư địa |
| In-flight | Worker giữ jobs lâu, không commit | Có heartbeat/timeout và chủ sở hữu điều tra |
| Scheduled/retry | Delayed retries, attempt count tăng | Có retry budget, backoff và giới hạn side effect |
| DLQ | Message bị đưa sang nhánh lỗi | Đã phân loại, có owner; không replay hàng loạt |
| Orphan operations | Không thấy state transition cuối | Reconciliation trên ledger/audit, escalation rõ |
| Unknown payment outcome | Caller timeout nhưng provider có thể đã commit | Không charge lại mù quáng; kiểm tra idempotency |
| Old client/tenant cohort | Một nhánh còn lỗi dù trung bình tổng tốt | Gate theo cohort, kế hoạch sửa hoặc truyền thông degraded |

### 9.3. Ước lượng thời gian rút backlog phải nói rõ giả định

Giả sử backlog **1.200 invoice jobs** tại thời điểm worker khỏe; new jobs đến **250/phút**, successful completions đạt **350/phút**. Nếu đây là các **logical operations không đếm trùng**, tốc độ ổn định và không có luồng DLQ/requeue đáng kể:

```text
Net backlog drain rate = 350 - 250 = 100 jobs/phút
Estimated drain time   = 1.200 / 100 = 12 phút
```

Đây là **ước lượng dưới giả định**, không phải lời hứa. Throughput có thể giảm theo job mix, DB bottleneck hoặc rate limit; retries và old age có thể biến động. Hãy theo dõi actual completion, in-flight, DLQ, tuổi job và kết quả cuối. Nếu queue ready giảm bằng cách đẩy lỗi sang DLQ, đó **không phải** phục hồi chức năng.

### 9.4. Rủi ro khi bật lại xử lý dữ liệu

Trong một incident, thao tác bật lại refund handler hay replay invoice events có thể gây side effect. Trước khi chạy cần:

1. Xác định *operation ID*, event ID, idempotency key và phạm vi của khóa.
2. Đối soát trạng thái đã commit ở DB/provider trước khi retry.
3. Kiểm tra compatibility giữa message cũ và consumer/schema mới.
4. Thử trên nhóm đủ an toàn, giới hạn tốc độ và giám sát duplicate.
5. Có quyền hạn, audit, owner, stop condition, rollback/reconciliation plan.
6. Không dùng “điều kiện phục hồi toàn chức năng” làm lý do để **bật vội chức năng chưa an toàn**.

**An toàn dữ liệu là hard gate**, không phải chỉ tiêu có thể đánh đổi bằng vài điểm phần trăm completion.

## 10. Case study giả định: API khỏe nhưng refund và hóa đơn chưa phục hồi

> **Mọi số liệu, SLI, thời điểm, tên và quyết định trong phần này đều hư cấu để học quy trình.** Ngưỡng không đại diện một tiêu chuẩn phổ quát, không phải cấu hình khuyến nghị production.

### 10.1. Định nghĩa đầy đủ chức năng trước khi điều tra

Một nền tảng order management có ba hành trình quan trọng trong phạm vi incident:

- **Checkout:** logical order đạt CONFIRMED trong **2 phút**, không charge trùng.
- **Refund:** yêu cầu hoàn tiền hợp lệ đạt trạng thái đã đối soát với provider/ledger trong **5 phút** theo hợp đồng giả định.
- **Invoice:** hóa đơn đúng, được cấp quyền và tải được trong **3 phút**.

Trước sự cố, đội và business owner đã thống nhất **recovery gates minh họa**:

| Chức năng | Tỷ lệ đúng hạn cần đạt | Tính ổn định | Ràng buộc không được vi phạm |
| --- | --- | --- | --- |
| Checkout | ≥ 99,0% | Hai cohort 10 phút liên tiếp đã đủ hạn | Không thanh toán/đơn trùng |
| Refund | ≥ 99,0% | Hai cohort 10 phút liên tiếp đã đủ hạn | Không hoàn tiền trùng hoặc sai số tiền |
| Invoice | ≥ 98,5% | Hai cohort 10 phút liên tiếp đã đủ hạn | File đúng tenant và tải được |
| Tất cả | Gate theo cohort trọng yếu, telemetry đủ coverage | Dưới tải đại diện, không regression | Pending/unknown có owner theo chính sách |

**Tính năng disabled** không được tính pass chỉ vì thiếu requests. Nếu một capability được cố ý tắt hoặc chưa kiểm chứng, trạng thái chung tối đa là **degraded/partial** trừ khi phạm vi đã được điều chỉnh minh bạch theo policy.

### 10.2. Timeline theo các mức phục hồi

| Mốc giả định | Điều xảy ra | Trạng thái có thể công bố |
| --- | --- | --- |
| 13:40–13:50 | Ba chức năng đạt baseline, telemetry khỏe | Bình thường |
| 14:02 | Worker configuration mới làm xử lý event lỗi; refund bị tắt để bảo vệ payment state | Incident bắt đầu có ứng viên trigger |
| 14:05 | Checkout completion giảm, invoice queue age tăng | T0 tác động người dùng |
| 14:09 | Alert business SLI; IC mở bridge và phân vai | Đang điều tra |
| 14:16 | Rollback worker có hiệu lực, API pods Ready | Đã áp dụng giảm thiểu |
| 14:20 | Gateway 2xx/202 gần **99,9%**; login/catalog khỏe | Dịch vụ kỹ thuật hoạt động lại |
| 14:25 | Checkout worker xử lý tốt hơn, nhưng backlog và refund flag OFF | Đang phục hồi một phần |
| 14:35 | Checkout mới gần gate; invoice vẫn trễ, refund chưa bật | Core checkout tốt hơn, **chưa full functional** |
| 14:42 | Payment SME xác minh idempotency/ledger; refund bật canary giới hạn | Đang xác minh re-enable |
| 14:50 | Refund được mở đủ phạm vi theo guardrails, kết quả cần trưởng thành | Partial recovery |
| 15:00 | Invoice capacity được cải thiện sau kiểm tra downstream; backlog đang được rút | Vẫn chưa thể tuyên bố full |
| 15:10–15:20 | Cửa sổ xác minh thứ nhất | Chưa đủ hai cửa sổ |
| 15:20–15:30 | Cửa sổ thứ hai | Cần đủ deadline refund 5 phút + ingest |
| 15:37 | Dữ liệu hai cửa sổ đã đủ hạn, audit và backlog được kiểm tra | Có cơ sở đề xuất full functionality |
| 15:40 | IC xác nhận full functional restoration theo gates minh họa | Đã phục hồi đầy đủ trong phạm vi |
| Sau 15:40 | Giám sát và xử lý residual được bàn giao | Theo dõi, postmortem sau incident |

Từng thời điểm là **giả định**. Nếu thư viện telemetry có độ trễ hơn 2 phút hoặc refund provider xác nhận muộn hơn giả định, **15:37 chưa đủ** và phải lùi mốc quyết định. Không tự lấy giờ deploy/rollback làm thời điểm người dùng được phục vụ.

### 10.3. Bảng dữ liệu có cùng đơn vị và mẫu số rõ ràng

Mỗi ô biểu thị **số logical operations thành công đúng hạn / số logical operations hợp lệ đã đủ hạn đánh giá**. Các cửa sổ đều là 10 phút nhưng mỗi chức năng có lưu lượng khác nhau; mẫu số không đại diện cùng một nhóm người dùng:

| Giai đoạn/cửa sổ | Checkout (n=1.000) | Refund (n=125) | Invoice (n=250) |
| --- | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 995 / 1.000 = **99,5%** | 124 / 125 = **99,2%** | 248 / 250 = **99,2%** |
| Incident 14:10–14:20 | 780 / 1.000 = **78,0%** | **DISABLED**, không tính success từ 0 requests | 152 / 250 = **60,8%** |
| API đã lên 14:20–14:30 | 930 / 1.000 = **93,0%** | **DISABLED**, không được xem là 100% | 190 / 250 = **76,0%** |
| Partial 14:50–15:00 | 992 / 1.000 = **99,2%** | 123 / 125 = **98,4%** | 245 / 250 = **98,0%** |
| Verify 1, 15:10–15:20 | 994 / 1.000 = **99,4%** | 124 / 125 = **99,2%** | 248 / 250 = **99,2%** |
| Verify 2, 15:20–15:30 | 993 / 1.000 = **99,3%** | 124 / 125 = **99,2%** | 247 / 250 = **98,8%** |

Trong 2 cửa sổ refund **DISABLED**, ví dụ giả định UI không cho bắt đầu refund, nên không có số request hợp lệ để tính tỷ lệ. Trạng thái DISABLED từ feature flag và customer journey check **đủ để xác định chức năng chưa được cung cấp**; tuyệt đối không suy số lỗi bằng 0 thành sức khỏe tốt. Nếu có những refund intents bị từ chối có số liệu độc lập, chúng phải được phân tích theo định nghĩa availability SLI, không tự loại ra khỏi tác động.

**Kết luận từ bảng:**

1. Lúc 14:20, gateway khỏe nhưng checkout chỉ 93,0%, refund bị tắt, invoice 76,0%: **đã hoạt động lại một phần, chưa phục hồi đầy đủ**.
2. Lúc 14:50–15:00, checkout đã vượt gate 99%, nhưng refund **98,4%** thấp hơn 99% và invoice **98,0%** thấp hơn 98,5%; trạng thái vẫn **partial/degraded**.
3. Cả hai cửa sổ xác minh đều có checkout ≥ 99%, refund ≥ 99%, invoice ≥ 98,5%; có bằng chứng đáp ứng **gate tỷ lệ** của từng chức năng trong phạm vi đã định.
4. Phải kiểm tra **gate khác**: những request chưa rõ outcome, duplicate refunds, invoice permissions, backlog, canary/stable/client versions, sampling và trạng thái flags.
5. Mốc full restoration được IC xác nhận **sau khi** cả hai cohort cuối đủ thời gian trưởng thành và dữ liệu được kiểm chứng, không tự động tại 15:30.

Không có mẫu số nào biểu diễn tất cả các feature bằng cùng một điểm “service health %”. Dùng một tỷ lệ trung bình cho 1.000 checkout, 125 refunds và 250 invoices có thể che thiếu hụt nghiêm trọng của refund.

### 10.4. Kiểm tra tính toán và cách đọc sai

Tại giai đoạn partial:

```text
Checkout = 992 / 1000 = 99,2%  (đạt gate tỉ lệ)
Refund   = 123 / 125  = 98,4%  (chưa đạt gate tỉ lệ 99,0%)
Invoice  = 245 / 250  = 98,0%  (chưa đạt gate tỉ lệ 98,5%)

=> KHÔNG thể công bố full functionality.
```

Hai cửa sổ verify:

```text
Verify 1: Checkout 99,4% ; Refund 99,2% ; Invoice 99,2%
Verify 2: Checkout 99,3% ; Refund 99,2% ; Invoice 98,8%

=> Gate tỷ lệ đạt qua hai cửa sổ nếu dữ liệu đầy đủ/đúng ngữ nghĩa.
=> Cần kiểm tra thêm safety, backlog, stability và feature coverage.
```

**Lưu ý thống kê:** Refund có 125 operations trong 10 phút. Dù 124/125 > 99%, đó vẫn là một tỷ lệ có biến động mẫu; yêu cầu về số mẫu, khả năng đại diện và cửa sổ ổn định phải do mức rủi ro và SLO của dịch vụ quy định. Không lấy một mẫu nhỏ để tuyên bố mọi loại refund đều khỏe, nhất là khi có các loại hoàn tiền ít gặp hoặc client cũ không đi qua cùng route.

### 10.5. Bảng chức năng ở các mốc quan trọng

| Capability | 14:20 – API Ready | 15:07 – Partial | 15:40 – Full theo giả định |
| --- | --- | --- | --- |
| Checkout | DEGRADED: 93% on-time | HEALTHY theo cửa sổ đo, tiếp tục giám sát | HEALTHY |
| Refund | DISABLED | DEGRADED: 98,4%; đã bật trở lại | HEALTHY và đã đối soát |
| Invoice | DEGRADED: 76%; queue tăng | DEGRADED: 98%; còn backlog | HEALTHY; queue/safety gate đạt |
| Core user identity | HEALTHY | HEALTHY | HEALTHY |
| Tính đúng dữ liệu | UNKNOWN: đang rà | Chưa xác nhận hết unknown outcomes | Đạt điều kiện audit/handoff của policy |

Các trạng thái trên là **kết luận dựa trên các gates minh họa và dữ liệu giả định**. Nếu giao dịch refund chưa rõ hoặc còn invoice sai tenant, hard safety gate chưa đạt và IC **không được công bố full** dù các tỷ lệ đạt. Ngay cả khi số pending cũ được bàn giao có owner theo policy, thông báo cần nói rõ rằng một số khách hàng vẫn có tác vụ chờ xử lý, thay vì khẳng định “không còn tác động gì”.

### 10.6. Vì sao không bật refund ngay khi API Ready?

Refund là thao tác có side effect tiền tệ. Khi một request refund timeout, provider có thể **đã nhận và xử lý** mặc dù caller chưa thấy response. Nếu người trực bật lại handler và replay refund jobs với idempotency key mới, có nguy cơ hoàn nhiều lần.

Trong ca giả định, payment SME trước hết:

- Đối soát refund intents tồn với provider/ledger.
- Xác minh idempotency key, duplicate handling và webhook/event schema.
- Kiểm tra feature flag/routing đúng cohort và quyền truy cập.
- Dùng kiểm thử an toàn hoặc sandbox theo hợp đồng provider.
- Bật canary có guardrails: duplicate count, error, throughput, state consistency.
- Mở rộng sau khi kết quả đã trưởng thành, không chờ lỗi lan rộng rồi mới quay lại tắt.

**Đánh đổi hợp lý:** hoàn tiền được mở muộn hơn một chút nhưng tránh tạo tổn thất tài chính hoặc sai dữ liệu. Truyền thông cần mô tả refund đang tạm hạn chế thay vì che giấu đằng sau “service operational”.

### 10.7. Cập nhật trạng thái theo mức phục hồi thật

**14:21 – Dịch vụ đã tiếp nhận trở lại, chưa full:**

> Các API chính hiện tiếp nhận yêu cầu trở lại, nhưng một phần đơn chưa được xác nhận đúng hạn. Chức năng hoàn tiền tại region A tiếp tục tạm hạn chế để bảo vệ tính nhất quán giao dịch, và xuất hóa đơn còn bị chậm. Đội đang xử lý tồn đọng, kiểm tra kết quả nghiệp vụ và xác nhận điều kiện an toàn trước khi mở lại từng chức năng.

**14:56 – Đang phục hồi chức năng:**

> Tỷ lệ hoàn tất checkout đã cải thiện theo các nhóm được theo dõi. Hoàn tiền đã được mở lại dưới giám sát nhưng chưa đạt đủ tiêu chí xác nhận, còn xuất hóa đơn vẫn có độ trễ vượt ngưỡng. Incident Commander tiếp tục điều phối xử lý backlog và theo dõi trạng thái giao dịch chưa rõ.

**15:40 – Full restoration theo policy của case:**

> Các hành trình checkout, hoàn tiền và xuất hóa đơn trong phạm vi ảnh hưởng đã đạt các tiêu chí phục vụ và an toàn đã được xác minh qua các cửa sổ quan sát. Những trường hợp còn cần theo dõi có chủ sở hữu và quy trình xử lý; chúng tôi tiếp tục giám sát sau phục hồi và sẽ cập nhật nếu có dấu hiệu tái phát.

Không đưa PII, order/refund IDs hoặc trace payload nội bộ vào thông báo công khai. Khi chưa đủ bằng chứng, dùng “đang phục hồi”, “đã khôi phục chức năng cốt lõi, còn hạn chế X” thay vì “đã hoàn toàn bình thường”.

## 11. Runbook xác nhận phục hồi đầy đủ chức năng

### 11.1. Một “hợp đồng chức năng” gắn với recovery gates

Mẫu YAML sau là **tài liệu đào tạo**, không phải cấu hình cần áp dụng nguyên xi:

```yaml
service: order-platform
purpose: "TRAINING_EXAMPLE_ONLY"
recovery_scope:
  region: region-A
  capabilities:
    - checkout_confirm
    - refund
    - invoice_download
  cohorts:
    - web
    - mobile_supported
measurement:
  unit: logical_business_operation
  time_source: event_time_utc
  require_mature_outcomes: true
  validate_denominator: true
gates:
  checkout_confirm:
    on_time_success_min: "99.0%"
    deadline: "2 minutes"
    safety: "no duplicate charge/order"
  refund:
    on_time_success_min: "99.0%"
    deadline: "5 minutes"
    safety: "ledger/provider reconciled; no duplicate refund"
  invoice_download:
    on_time_success_min: "98.5%"
    deadline: "3 minutes"
    safety: "correct tenant and document"
  stability:
    windows: "2 consecutive mature 10-minute cohorts"
  observability:
    required: "fresh business SLIs and audit or safe alternatives"
  residual:
    required: "queue/DLQ/unknown have owners and safe plan"
release:
  order: "dependency -> feature canary -> scope expansion"
  stop_on: "data correctness violation, SLI regression, unsafe load"
  approver: "Incident Commander under local policy"
  after_full: "enhanced monitoring + residual handoff"
```

Trong production cần định nghĩa **chức năng thuộc phạm vi**, mức độ trọng yếu, ngưỡng riêng, ai có quyền thay đổi và bằng chứng gì đủ cho từng gate. Những công cụ này không thay chính sách an toàn của hệ thống thanh toán, bảo mật hay pháp lý.

### 11.2. Checklist trước khi đánh dấu một feature HEALTHY

- [ ] Feature flag/routing đã **bật thật** cho cohort mục tiêu, không chỉ ghi `deploy succeeded`.
- [ ] Các dependency cần thiết được kiểm tra tại đường request thật.
- [ ] Có thành công end-to-end đúng ngữ nghĩa và đúng thời hạn.
- [ ] Business SLI có count/denominator, dữ liệu đủ trưởng thành và nguồn đáng tin.
- [ ] Nếu ít traffic, synthetic/test phù hợp đã chạy; phạm vi chưa kiểm chứng được ghi rõ.
- [ ] Có kiểm tra quyền truy cập, tính đúng dữ liệu, idempotency và trạng thái cuối.
- [ ] Không xuất hiện rủi ro downstream capacity, retry storm hoặc duplicate side effect.
- [ ] Queue/in-flight/DLQ/unknown liên quan được kiểm soát và có owner.
- [ ] Canaries, versions, regions, tenant/roles được đánh giá đúng phạm vi.
- [ ] Có evidence link hoặc snapshot/incident log và người ký xác nhận theo quy trình.

### 11.3. Checklist trước khi công bố “full functionality restored”

- [ ] **Tất cả** capabilities thuộc phạm vi công bố đều đạt HEALTHY, không còn DISABLED/DEGRADED/FAILED/UNKNOWN không được xử lý theo policy.
- [ ] Không dùng 0 requests/0 errors trên feature tắt như bằng chứng success.
- [ ] Hai hay nhiều cửa sổ ổn định nếu runbook yêu cầu đã đủ deadline và ingest lag.
- [ ] User journey end-to-end, không chỉ health probe/HTTP 2xx, đã được xác minh.
- [ ] Hard safety gates về payment, authorization, data integrity đều đạt.
- [ ] Không có nhóm trọng yếu bị trung bình toàn hệ thống che lấp.
- [ ] Legacy pending, retry, DLQ và unknown outcomes có kết quả/handoff hợp lệ.
- [ ] Traffic/capacity đủ đại diện; không chỉ khỏe khi load được giảm 90%.
- [ ] Telemetry coverage và tính đúng ngữ nghĩa đủ tin cậy.
- [ ] Người phụ trách feature, payment/DB SME và Incident Commander thống nhất phạm vi, quyết định và thông báo.
- [ ] Kế hoạch theo dõi sau phục hồi và điều kiện tái mở incident đã rõ.

Một tổ chức có thể công bố **“core service recovered, known degradation remains”** trước khi tất cả các bước trên đạt. Khi đó **không dùng nhãn full functionality**, và bảng trạng thái chức năng phải còn công khai trong kênh vận hành liên quan.

## 12. Quyết định và trách nhiệm trong Incident Command

| Vai trò | Điều cần xác minh hoặc quyết định |
| --- | --- |
| **Incident Commander (IC)** | Chốt phạm vi chức năng, severity, ưu tiên tác động người dùng, phê duyệt re-enable và trạng thái recovered |
| **Functional/Business owner** | Xác nhận hành trình cốt lõi, ngưỡng chấp nhận và những khả năng bị mất khi fallback |
| **Investigator / SRE** | Thu thập SLI, cohort, traces, config; phân biệt technical health và business outcome |
| **Remediation lead** | Bật lại từng feature có rollback, guardrails và kiểm soát tải |
| **Payment/Data SME** | Đối soát unknown/duplicate, kiểm tra idempotency, dữ liệu và giao dịch tồn |
| **Communications lead** | Nói đúng chức năng đã phục hồi, chức năng hạn chế, tác động còn lại và kế hoạch |
| **Scribe** | Giữ capability matrix, mốc T_effective, chứng cứ và owner residual |

### 12.1. Nhận diện hai lỗi điều phối

**Lỗi A – Mọi người chỉ nhìn dashboard của service họ sở hữu.** API owner báo “100% endpoints xanh”, worker owner báo “queue rút”, nhưng không ai kiểm tra refund. IC cần **ma trận hành trình liên chức năng**, không chỉ một báo cáo per-service.

**Lỗi B – Bật lại tất cả cùng lúc để rút ngắn incident.** Nếu refund, invoice và notifications đều mở cùng thời điểm, downstream có thể bị đột ngột quá tải, metrics khó phân biệt và tính đúng dữ liệu chưa được xác minh. IC nên điều phối **theo thứ tự rủi ro/capacity**, ngoại trừ giảm thiểu khẩn cấp có cơ sở cần nhiều thao tác đồng thời.

### 12.2. Khi nào được chấp nhận degraded mode kéo dài?

Có thể hợp lý khi chức năng không thiết yếu tạm tắt để giữ checkout và thanh toán an toàn. Nhưng cần:

- Ghi **chức năng đang thiếu**, cohort chịu ảnh hưởng, thời điểm bắt đầu.
- Nêu **nghĩa vụ hỗ trợ/đường thay thế** nếu có.
- Có owner, thời hạn đánh giá lại, điều kiện mở lại và đường báo sự cố mới.
- Có communications rõ ràng; không dùng “100% recovered” khi còn giới hạn.
- Không bỏ qua hard constraints về bảo mật, tài chính hoặc pháp lý.

Đóng incident ở trạng thái degraded có thể hợp lệ **nếu chính sách tổ chức cho phép và đã chấp nhận phần tác động tồn**; đây là **quyết định vận hành** khác với khẳng định “đầy đủ chức năng đã trở lại”.

## 13. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đồng nhất Pod Ready với full recovery | Bỏ sót đường nghiệp vụ bất đồng bộ | Đo business SLIs và capability matrix |
| Gộp tất cả endpoints vào một availability % | Nhóm nhỏ hoặc feature hiếm bị che | Tách theo feature/cohort và số mẫu |
| Coi feature bị tắt là “0 lỗi” | Báo cáo khỏe giả vì 0 demand/attempts | Hiển thị trạng thái DISABLED riêng |
| Gọi fallback là full functionality | Bỏ qua giới hạn chất lượng/độ mới | Ghi degraded mode và tác động |
| Bật refund ngay sau khi API khỏe | Nguy cơ hoàn tiền trùng/unknown outcome | Idempotency, ledger reconciliation, canary an toàn |
| Coi ACK của queue là thành công nghiệp vụ | Job có thể chưa commit hoặc sai dữ liệu | Audit trạng thái cuối và phép kiểm end-to-end |
| Bỏ qua client/version cũ | Nhóm người dùng còn lỗi dù tổng tốt | Matrix theo supported cohorts |
| Kết luận từ 1 synthetic test | Không đại diện phân bố tải/permissions | Kết hợp synthetic với business telemetry |
| Không chờ outcome trưởng thành | Thành công bị đánh giá sai trong workflow async | Dùng started_at cohort và deadline/ingest lag |
| Scale up vô điều kiện để rút backlog | Downstream có thể bão hòa | Capacity headroom, retry budgets và guardrails |
| Xử lý backlog bằng replay mù quáng | Duplicate side effects, dữ liệu sai | Phân loại, idempotency, giới hạn tốc độ |
| Chỉ công bố “service operational” | Người dùng vẫn gặp chức năng bị tắt | Thông báo cụ thể capability và trạng thái |
| Cho rằng recovered nghĩa là postmortem xong | Bỏ lỡ cải tiến dài hạn | Phân biệt closure và follow-up ownership |

## 14. Postmortem không đổ lỗi và cải tiến năng lực phục hồi

Một postmortem phải tách **khả năng kỹ thuật hoạt động lại** và **mốc chức năng cuối phục hồi**, cùng khoảng trống giữa chúng. Thay vì quy kết “người trực đã đóng incident quá sớm”, hãy hỏi:

- Vì sao health checks/alert tập trung vào gateway 2xx mà không hiển thị refund/invoice bị tắt?
- Vì sao runbook không liệt kê **các flag đang ở trạng thái bảo vệ** và điều kiện bật lại?
- Có chức năng ít traffic nào bị bỏ qua vì không có real-user samples?
- Có nghĩa vụ dữ liệu/unknown outcomes nào chưa có owner?
- Tại sao mất thời gian phục hồi invoice sau khi worker khỏe? Có capacity/queue age/compatibility issue?
- Những cơ chế backpressure, isolation hay canary nào thiếu?
- Cách truyền thông degraded mode đã giúp người dùng hiểu đúng tác động chưa?

### 14.1. Mẫu tóm tắt sự cố và khoảng cách chức năng

```text
Incident / service / business owner:
Affected user journeys, cohorts, baseline, SLI contract:
T0 impact / T_detect / T_mitigate / T_technical_up:
T_core_journey_restored / T_full_functional_restored / T_close:
Capability matrix tại từng mốc:
Feature flags/circuit breakers đang hạn chế và vì sao:
Các dependencies/công đoạn async chưa khỏe:
Business outcome, denominator, maturity, source quality:
Pending/backlog/DLQ/unknown, phương án đối soát:
Những canary re-enable và tác dụng phụ/guardrails:
Thông báo tới người dùng, nội dung degraded mode:
Các câu hỏi nguyên nhân còn chưa chắc:
Action items, owner, tiêu chí kiểm định, game day:
```

Đây là **mẫu ghi thông tin**, không phải lệnh cấu hình. Những mốc trên giúp đo “thời gian từ API up đến full functionality” riêng với thời gian phát hiện/giảm thiểu. Không bắt mọi incident có một **root cause duy nhất** khi các thành phần nhiều lớp tạo ra ảnh hưởng khác nhau.

### 14.2. Hành động cải tiến gắn với bằng chứng

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Readiness không phản ánh luồng user | User journey SLIs và synthetic kiểm tra đường write/async | Game day API 202 xanh nhưng worker dừng |
| Refund vẫn OFF sau rollback | Feature restriction ledger + re-enable runbook | Diễn tập điều phối mở tính năng với owner/guardrails |
| Invoice queue còn lâu | Alert queue age và completion SLI; capacity planning | Load test staging, đo thời gian drain an toàn |
| Không có traffic cho feature hiếm | Test tenant/synthetic kiểm tra trạng thái và phép thực thi | Diễn tập khôi phục feature ít dùng |
| Client cũ tiếp tục lỗi | Segmented dashboards cho supported versions | Test canary có nhóm mobile cũ chịu ảnh hưởng |
| Nhiều unknown payments | Idempotency, reconciliation và audit rõ | Test timeout sau commit không gây duplicate |
| Communication chỉ báo “up” | Template degraded mode nêu capability/impact | Exercise viết cập nhật khôi phục một phần |
| Quên thời điểm feature có hiệu lực | T_apply/T_effective instrumentation cho flags | Kiểm tra log config thực tại worker/route |

### 14.3. Game day “API xanh, chức năng vẫn lỗi”

Một buổi diễn tập có guardrails trong sandbox/staging:

1. Cho API và health checks trả thành công bình thường.
2. Làm một worker bất đồng bộ chậm, tạo backlog invoice giả lập.
3. Tắt refund bằng feature flag và đảm bảo synthetic từ UI phát hiện unavailable.
4. Giao đội on-call một biểu đồ chỉ có gateway 2xx; yêu cầu tìm tác động nghiệp vụ.
5. Lập capability matrix theo từng cohort và xác định các safety gates.
6. Đưa worker trở lại, nhưng giữ một nhóm legacy jobs pending; yêu cầu phân biệt technical up và functional recovery.
7. Bật lại refund theo quy trình an toàn, không thực hiện charge/refund thật.
8. Chỉ tuyên bố full functionality sau các cửa sổ outcome trưởng thành, audit và reconciliation; viết communication đúng trạng thái.
9. Tổng kết nơi thiếu telemetry, owner/approval, runbook và alert.

Không gây lỗi hoặc thực hiện thanh toán/hoàn tiền thật trên production khi chưa được ủy quyền rõ ràng; diễn tập phải có cách dừng và rollback.

## 15. Bài tập tự kiểm tra

**Bài 1 – Readiness xanh.** 100% pods Ready, gateway 2xx đạt 99,9%, nhưng refund flag vẫn OFF. Có thể công bố full functionality không?

**Gợi ý:** Không, vì một chức năng trong phạm vi còn DISABLED. Có thể nói luồng API đã hoạt động, riêng refund còn hạn chế. Phải kiểm tra matrix/gates theo capability.

**Bài 2 – Không có traffic.** Refund endpoint có 0 request và 0 lỗi từ khi tắt tính năng. Có nghĩa refund đạt 100% không?

**Gợi ý:** Không. Không có denominator để tính success, và feature bị tắt. Cần kiểm tra availability state, synthetic an toàn và entrypoint của user journey.

**Bài 3 – Core vs full.** Checkout đạt 99,5% on-time nhưng invoice mới đạt 92%, khi invoice thuộc phạm vi cam kết phục hồi. Trạng thái phù hợp?

**Gợi ý:** Core checkout có thể healthy; toàn dịch vụ vẫn DEGRADED/PARTIAL, chưa full. Ghi chức năng còn lỗi, owner và kế hoạch thay vì nói “đã hoàn toàn bình thường”.

**Bài 4 – Tỷ lệ theo feature.** Với ngưỡng checkout ≥ 99,0%, refund ≥ 99,0%, invoice ≥ 98,5%, cohort partial có checkout 992/1000, refund 123/125 và invoice 245/250. Feature nào chưa đạt?

**Gợi ý:** Checkout 99,2% đạt; refund 98,4% và invoice 98,0% chưa đạt. Không lấy trung bình ba tỷ lệ rồi công bố đầy đủ.

**Bài 5 – Outcome chưa trưởng thành.** Refund cần tối đa 5 phút để xác nhận. Lúc 15:30, có thể khẳng định toàn bộ operations bắt đầu 15:20–15:30 đã hoàn tất đúng hạn không?

**Gợi ý:** Chưa. Những operations gần 15:30 có deadline tới khoảng 15:35, cộng ingest delay. Chỉ kết luận sau khi cohort đã đủ thời hạn và nguồn đo đáng tin.

**Bài 6 – Bật lại quá nhanh.** Một người đề xuất mở refund handler và replay mọi message trong DLQ khi API đã Ready. Cần xem những gì?

**Gợi ý:** Idempotency, trạng thái provider/ledger, event schema, duplicate handling, capacity, quyền hạn, owner, canary có guardrails và kế hoạch dừng. Không replay hàng loạt như phép kiểm thử.

**Bài 7 – Read path khỏe, write path lỗi.** Dashboard order hiển thị bình thường nhưng không tạo được đơn mới. Có phải full functionality?

**Gợi ý:** Không. Đường đọc chỉ là một capability; cần kiểm tra write journey, trạng thái cuối, permissions và kết quả nghiệp vụ.

**Bài 8 – Ready queue giảm.** Invoice ready backlog từ 500 xuống 0, nhưng DLQ tăng 400 và số hóa đơn tải được không đổi. Dịch vụ đã phục hồi tính năng invoice chưa?

**Gợi ý:** Chưa. Queue ready giảm không chứng minh file được tạo đúng. Cần trạng thái cuối và phân loại DLQ; không replay để che dashboard.

**Bài 9 – Ước lượng backlog.** Backlog 1.200 jobs, arrivals 250/phút, completions 350/phút. Nếu tốc độ bền vững, không requeue, thời gian drain xấp xỉ?

**Gợi ý:** 350−250 = 100 jobs/phút; khoảng **12 phút**. Cần kiểm tra biến động throughput, job mix và trạng thái cuối.

**Bài 10 – Một feature hiếm.** Không có user refund nào trong hai cửa sổ quan sát nhưng synthetic test đã qua ở provider sandbox. Có được khẳng định real users đã đạt 99% không?

**Gợi ý:** Không. Có thể nói feature đã bật và phép synthetic có điều kiện đã pass; thiếu real-user sample nên cần mô tả giới hạn, giám sát khi traffic trở lại và áp dụng policy đã duyệt.

**Bài 11 – Fallback không tương đương.** Search đã trả 200 bằng cache cũ nhưng kết quả có độ mới 24 giờ, trong khi người dùng cần tồn kho hiện tại. Có thể đánh dấu HEALTHY không?

**Gợi ý:** Chưa nếu độ mới là một phần contract; đánh dấu DEGRADED và nêu giới hạn. Tỷ lệ 200 cao không đảm bảo tính đúng thông tin.

**Bài 12 – Handoff residual.** Các chức năng mới đều hoạt động, nhưng còn 30 invoices của khách cũ đang chờ. Khi nào có thể đóng incident?

**Gợi ý:** Phụ thuộc chính sách. Nếu được phép bàn giao, cần owner, hạn xử lý, kênh hỗ trợ và rủi ro được chấp nhận, đồng thời **không nói mọi hóa đơn đã xong**. Nếu chính sách yêu cầu hết pending mới recovered, vẫn giữ incident ở trạng thái đang phục hồi.

**Bài 13 – Truyền thông.** Hãy viết lại “Dịch vụ đã trở lại hoàn toàn” khi checkout khỏe, refund tạm tắt và invoice còn chậm.

**Gợi ý:** “Hành trình checkout đã hoạt động ổn định trở lại. Chức năng hoàn tiền vẫn tạm hạn chế để bảo vệ giao dịch; xuất hóa đơn đang chậm. Đội tiếp tục phục hồi hai chức năng này và theo dõi các tác vụ tồn.”

**Bài 14 – Bằng chứng full.** Hai cohort đều đạt các ngưỡng SLI, nhưng audit phát hiện refund trùng ở ba giao dịch. Có thể công bố full restored không?

**Gợi ý:** Không. Hard safety gate bị vi phạm dù tỷ lệ hoàn tất đạt. IC cần xử lý rủi ro, đối soát và xác minh không tiếp tục phát sinh trước khi kết luận.

---

**Ghi nhớ:** **Dịch vụ hoạt động lại** là một dấu hiệu cần thiết nhưng chưa đủ. Process sống, pod Ready, HTTP 2xx và một vài smoke tests cho biết các **đoạn kỹ thuật** đã khỏe; **phục hồi đầy đủ chức năng** đòi hỏi các hành trình trong phạm vi công bố hoạt động đúng, đúng hạn, an toàn và có đủ bằng chứng cho mọi nhóm quan trọng. Khi chức năng còn DISABLED, DEGRADED hoặc UNKNOWN, hãy nói rõ trạng thái **phục hồi một phần** và tiếp tục re-enable có kiểm soát. Incident Command xác nhận dựa trên capability matrix, business SLIs, safety gates và xử lý tồn đọng; những lỗ hổng về alert, runbook và điều phối trở thành hành động trong postmortem không đổ lỗi.

