# Polling, webhook và streaming dưới góc nhìn nhu cầu tích hợp

Khi một hệ thống A gọi API của hệ thống B, không phải lúc nào B cũng có thể trả **kết quả cuối cùng ngay trong cùng request**. Tác vụ xuất báo cáo có thể mất vài phút; một đơn vận chuyển có thể đổi trạng thái sau nhiều giờ; bảng điều khiển vận hành có thể cần cập nhật mỗi giây. Chọn cách giao tiếp phụ thuộc vào **khi nào thông tin xuất hiện, bên nào chủ động kiểm tra, mạng có cho phép kết nối ngược hay không và bên nhận chấp nhận độ trễ bao nhiêu**.

Ba mô hình thường gặp là:

- **Polling:** bên cần dữ liệu chủ động gọi API theo chu kỳ để kiểm tra trạng thái hoặc lấy các thay đổi mới.
- **Webhook:** bên cung cấp dữ liệu gửi HTTP request đến một địa chỉ callback do bên nhận đăng ký khi có sự kiện phù hợp.
- **Streaming:** hai phía duy trì một luồng kết nối để truyền nhiều bản tin theo thời gian; tùy giao thức, luồng có thể một chiều hoặc hai chiều.

Mỗi mô hình là một cách tổ chức **tương tác trong hợp đồng API**, chứ không phải ba “loại dữ liệu” khác nhau. Cùng một tài nguyên và cùng một sự kiện nghiệp vụ có thể được truy cập qua cả ba cách. Lựa chọn tốt phải cân bằng **độ trễ, độ tin cậy, tải hệ thống, bảo mật, môi trường triển khai và khả năng vận hành**.

## 1. Xác định nhu cầu trước khi chọn cơ chế

Hãy xét nền tảng tích hợp bán hàng, kho và giao vận. Có ba câu hỏi khác nhau:

| Nhu cầu nghiệp vụ | Đặc điểm thời gian | Mô hình thường phù hợp |
| --- | --- | --- |
| Hệ thống kế toán muốn biết một tác vụ xuất báo cáo đã xong chưa | Chờ từ vài giây đến vài phút, không cần cập nhật từng giây | Polling trạng thái tác vụ; có thể bổ sung webhook |
| Đối tác vận chuyển phải báo khi kiện hàng đã giao | Sự kiện xuất hiện không đều, hai tổ chức kết nối qua internet | Webhook nếu bên nhận có HTTPS endpoint công khai và vận hành được |
| Bảng điều khiển điều phối cần xem tiến độ giao hàng liên tục | Nhiều cập nhật có giá trị trong thời gian rất ngắn | Streaming nếu hạ tầng và client hỗ trợ |
| Công cụ nội bộ chỉ cần đồng bộ đơn hàng mỗi 15 phút | Độ trễ nhiều phút chấp nhận được, chi phí vận hành phải thấp | Polling theo mốc thời gian hoặc cursor |
| Ứng dụng di động thỉnh thoảng mất mạng | Kết nối dài không ổn định | Đồng bộ lại qua API đọc; thông báo đẩy có thể là tín hiệu bổ sung |
| Hệ thống nhận yêu cầu cần biết ngay kết quả tính toán rất nhanh | Trả kết quả được trong thời gian của request | HTTP request–response thông thường; chưa cần cả ba cơ chế |

Không nên dùng streaming chỉ vì muốn API “thời gian thực”, hoặc dùng webhook cho mọi tương tác bất đồng bộ. Trước tiên cần lượng hóa các ràng buộc:

1. **Độ mới cần thiết của dữ liệu:** chấp nhận trễ 30 giây, 5 phút hay dưới 1 giây?
2. **Tần suất thay đổi:** sự kiện xuất hiện vài lần/ngày hay hàng trăm lần/giây?
3. **Quy mô:** có bao nhiêu client, đối tượng theo dõi và kết nối đồng thời?
4. **Khả năng nhận kết nối:** bên tiêu thụ có URL HTTPS công khai hay chỉ có thể gọi ra ngoài?
5. **Tính quan trọng của sự kiện:** có bắt buộc không mất sự kiện, có được nhận lặp không, có cần thứ tự không?
6. **Môi trường vận hành:** gateway, proxy, NAT, firewall, giới hạn kết nối, timeout và ngân sách giám sát.
7. **Khả năng khôi phục:** nếu client ngừng hoạt động trong hai giờ, nó có thể lấy lại trạng thái và các thay đổi đã bỏ lỡ không?

### Phân biệt trạng thái và sự kiện

**Trạng thái (state)** trả lời: “Đối tượng bây giờ đang ở đâu?”. Ví dụ, `GET /v1/shipments/shp_18` trả `status: delivered`.

**Sự kiện (event)** trả lời: “Điều gì đã xảy ra?”. Ví dụ, `shipment.delivered` có `eventId`, `occurredAt` và `shipmentId`. Một tài nguyên có thể phát nhiều sự kiện trong đời sống; hai sự kiện khác nhau thậm chí có thể cùng dẫn đến một trạng thái hiện tại.

~~~mermaid
flowchart LR
    A["Đơn vị vận chuyển<br/>Shipment"] -->|"thay đổi trạng thái"| B["Nguồn dữ liệu hiện tại<br/>GET /shipments/{id}"]
    A -->|"phát sinh sự kiện"| C["Nhật ký sự kiện<br/>shipment.in_transit, shipment.delivered"]
    C -->|"callback"| D["Webhook consumer"]
    C -->|"luồng liên tục"| E["Streaming consumer"]
    F["Polling consumer"] -->|"GET định kỳ"| B
    D -->|"GET để đối soát khi cần"| B
    E -->|"GET để đồng bộ lại khi cần"| B
~~~

Sự phân biệt này rất quan trọng: **nhận được thông báo không có nghĩa đã có biểu diễn đầy đủ, mới nhất và đáng tin để thay thế mọi lần đọc tài nguyên**. Webhook hoặc stream thường mang thông tin cho biết điều gì thay đổi; API đọc là kênh đối soát nguồn sự thật khi cần.

## 2. Polling: client chủ động hỏi theo lịch

Polling là việc client gọi một endpoint nhiều lần theo khoảng thời gian hoặc lịch do hợp đồng quy định. Không yêu cầu server gọi ngược đến client; do đó phù hợp với hệ thống nội bộ, mạng chỉ cho phép kết nối đi và các tác vụ có thời gian hoàn tất chưa biết.

Ví dụ hệ thống kế toán yêu cầu tạo một báo cáo đối soát lớn:

~~~http
POST /v1/export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reportType": "reconciliation",
  "period": "2026-11"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/export-jobs/job_901

{
  "id": "job_901",
  "status": "queued",
  "links": {
    "self": "/v1/export-jobs/job_901"
  },
  "suggestedPollAfterSeconds": 10
}
~~~

`202 Accepted` chỉ nói rằng server đã nhận yêu cầu để xử lý tiếp; nó **chưa cam kết công việc hoàn thành**. `Location` chỉ URI theo dõi; `suggestedPollAfterSeconds` là một trường ứng dụng được quy định trong ví dụ, không phải trường chuẩn của HTTP. Nếu API chọn header `Retry-After` để gợi ý thời điểm kiểm tra, cần ghi rõ cách client diễn giải header trong trường hợp này.

Client gọi endpoint trạng thái theo khoảng cách phù hợp:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "job-901-v2"

{
  "id": "job_901",
  "status": "running",
  "progressPercent": 60,
  "resultUrl": null,
  "updatedAt": "2026-11-27T08:10:00Z"
}
~~~

Khi tác vụ hoàn thành:

~~~json
{
  "id": "job_901",
  "status": "completed",
  "progressPercent": 100,
  "resultUrl": "/v1/export-jobs/job_901/result",
  "updatedAt": "2026-11-27T08:12:00Z"
}
~~~

Nếu thất bại, hợp đồng nên có trạng thái cuối `failed` và mã lỗi tác vụ có thể đọc bằng máy, chẳng hạn `EXPORT_SOURCE_UNAVAILABLE`, thay vì để client chờ vô hạn. Tác vụ có thể bổ sung `cancelled` và `expired` theo nghiệp vụ; ý nghĩa từng trạng thái phải được công bố.

### Luồng polling và xử lý trạng thái cuối

~~~mermaid
sequenceDiagram
    participant C as Client kế toán
    participant A as API
    participant W as Worker xử lý báo cáo
    C->>A: POST /export-jobs
    A-->>C: 202 + Location: /export-jobs/job_901
    A->>W: Xếp tác vụ vào hàng đợi
    loop Đến khi có trạng thái cuối hoặc hết thời hạn chờ
        C->>A: GET /export-jobs/job_901
        A-->>C: queued / running
        Note over C: Chờ theo lịch; có thể tăng khoảng cách
    end
    W-->>A: Hoàn tất / Thất bại
    C->>A: GET /export-jobs/job_901
    A-->>C: completed + resultUrl / failed + error
~~~

Thuật toán cơ bản ở client:

~~~text
deadline = now + 10 minutes
interval = 10 seconds

while now < deadline:
    response = GET /v1/export-jobs/job_901
    if response.status in ["completed", "failed", "cancelled"]:
        return response
    wait(interval + small_random_jitter)
    interval = min(interval * 1.5, 60 seconds)

return "Timed out locally; query the same job ID later"
~~~

Đây là **mã giả**. Khi hết thời gian chờ **ở client**, không được mặc định tác vụ phía server đã thất bại hoặc bị hủy. Client vẫn có thể đọc lại bằng `jobId` đã lưu. Nếu muốn hủy tác vụ, phải có thao tác hủy riêng theo hợp đồng và giải quyết khả năng hủy không thành công khi tác vụ đã kết thúc.

### Tần suất polling ảnh hưởng trực tiếp đến chi phí và độ trễ

Với `N` client hoặc tác vụ đang theo dõi, mỗi client gọi một lần sau `T` giây, số request xấp xỉ:

\[
\text{Số request mỗi giây} \approx \frac{N}{T}
\]

Ví dụ **1.000 tác vụ** đang được theo dõi **5 giây/lần** tạo khoảng **200 request/giây**, tương đương **720.000 request/giờ** nếu duy trì đủ một giờ. Nếu việc hoàn thành phân bố tương đối đều theo thời gian và không có tối ưu khác, độ trễ phát hiện trung bình do lịch polling gần bằng **một nửa khoảng cách polling**; trường hợp xấu điển hình gần một khoảng cách. Đây chỉ là mô hình xấp xỉ, chưa gồm trễ mạng và thời gian xử lý.

Do đó, giảm khoảng cách polling giúp phản ứng nhanh hơn nhưng làm tăng tải API, chi phí và số request vô ích khi không có thay đổi. Các kỹ thuật thường dùng:

- **Adaptive polling:** bắt đầu kiểm tra thường xuyên nếu gần hoàn tất, giãn cách khi tác vụ kéo dài; hoặc dùng khoảng gợi ý do server trả.
- **Exponential backoff có jitter:** phù hợp khi gặp lỗi tạm thời và giới hạn tốc độ; tránh tất cả client gọi lại cùng một thời điểm.
- **HTTP conditional request:** nếu server hỗ trợ ETag, dùng `If-None-Match` để nhận `304 Not Modified` khi biểu diễn chưa đổi; giảm dung lượng truyền nhưng server vẫn phải xử lý request.
- **Polling theo cursor/watermark:** với đồng bộ danh sách thay đổi, hỏi “có gì mới kể từ cursor X?” thay vì tải lại mọi bản ghi.
- **Giới hạn thời gian và số lần thử:** tránh vòng lặp vô tận, đặc biệt khi server ngừng hoạt động.
- **Phân phối thời điểm gọi:** thêm jitter để tránh toàn bộ job được kiểm tra vào các mốc tròn.

Ví dụ conditional request:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
If-None-Match: "job-901-v2"
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "job-901-v2"
~~~

`304` không có response body; client tiếp tục sử dụng biểu diễn đã lưu theo quy tắc cache. Cần cẩn trọng với thông tin nhạy cảm và chính sách cache riêng của từng người dùng.

### Polling dữ liệu thay đổi khác polling trạng thái tác vụ

Cần tách hai nhu cầu:

- **Trạng thái một job:** `GET /export-jobs/{jobId}` trả một đối tượng xác định.
- **Đồng bộ các thay đổi:** `GET /orders/changes?cursor=...` hoặc một bộ lọc thời gian được định nghĩa rõ. API phải bảo đảm cách phân trang, thứ tự, xử lý bản ghi bị xóa và tiếp tục từ checkpoint.

Nếu chỉ dùng `updatedSince=2026-11-27T...` mà không công bố độ chính xác timestamp, phạm vi lọc và thứ tự phân trang, client có thể bỏ sót nhiều bản ghi cùng thời điểm cập nhật. Cursor do server cấp thường tiện hơn để xác định vị trí đã đồng bộ. Khi cursor hết hạn, phải có cách lấy snapshot ban đầu hoặc khôi phục theo quy tắc công bố.

### Long polling: biến thể của polling

Với **long polling**, client gửi request; server có thể giữ kết nối trong một thời gian giới hạn, chờ có thay đổi rồi mới trả kết quả. Client sau đó gửi request kế tiếp. Nhờ đó giảm số lần kiểm tra “không có gì mới” và có thể giảm độ trễ so với polling cố định.

Long polling vẫn là **một chuỗi HTTP request–response**; nó không đồng nghĩa với kết nối streaming lâu dài. Nó cần timeout rõ ràng cho client, reverse proxy và server, giới hạn số request đang chờ cùng lúc và cách tiếp tục từ cursor. Nếu server trả “chưa có thay đổi”, client nên áp dụng khoảng chờ hợp lý trước khi gọi lại để tránh vòng lặp tốn tài nguyên.

## 3. Webhook: bên phát sự kiện chủ động gửi thông báo

Webhook là **HTTP callback theo sự kiện**. Khi sự kiện nghiệp vụ xảy ra, hệ thống cung cấp gọi một endpoint do hệ thống tiêu thụ đăng ký. Nó rất phù hợp cho tích hợp giữa hai tổ chức khi sự kiện xuất hiện không đều: đơn được duyệt, phiếu hoàn tiền hoàn tất, vận đơn đã giao, tài khoản đối tác được kích hoạt.

Ví dụ, hệ thống giao vận gửi sự kiện khi kiện hàng `shp_18` được giao.

~~~mermaid
sequenceDiagram
    participant P as Đối tác giao vận
    participant Q as Hàng đợi gửi sự kiện
    participant R as Endpoint webhook của bên nhận
    participant D as Kho xử lý nội bộ
    P->>Q: Ghi sự kiện shipment.delivered
    Q->>R: POST /webhooks/shipments
    R->>R: Xác minh chữ ký, kiểm tra thời gian, sự kiện trùng
    R->>D: Lưu bền vững để xử lý tiếp
    R-->>Q: 204 No Content
    D->>D: Cập nhật đối soát, thông báo nghiệp vụ
    Note over Q,R: Timeout hoặc lỗi tạm thời => retry theo chính sách
~~~

Một HTTP callback có thể là:

~~~http
POST /integrations/webhooks/shipping HTTP/1.1
Host: consumer.example.com
Content-Type: application/json
X-Webhook-Event-Id: evt_7b91
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: v1=<signature>

{
  "eventId": "evt_7b91",
  "eventType": "shipment.delivered",
  "occurredAt": "2026-11-27T08:00:00Z",
  "resource": {
    "type": "shipment",
    "id": "shp_18",
    "url": "/v1/shipments/shp_18"
  },
  "data": {
    "status": "delivered"
  }
}
~~~

**Các tên header và định dạng payload ở trên là quy ước minh họa của API này**, không phải chuẩn bắt buộc của mọi hệ thống webhook. Giá trị `<signature>` đại diện cho chữ ký, không phải chuỗi bí mật thật.

Phía nhận trả thành công sau khi **đã xác thực và lưu nhận an toàn**:

~~~http
HTTP/1.1 204 No Content
~~~

Tác vụ nghiệp vụ phía sau có thể tiếp tục xử lý bất đồng bộ. Nếu callback thực hiện thao tác phức tạp trong thời gian HTTP request, bên phát dễ timeout và gửi lại, làm tăng trùng lặp.

### Một webhook tốt cần có vòng đời đăng ký rõ ràng

Bên nhận và bên phát phải thống nhất:

1. **Đăng ký:** ai được tạo subscription, URL callback là gì, loại sự kiện nào được nhận và scope áp dụng cho tenant nào.
2. **Xác minh endpoint:** làm sao bên phát biết người đăng ký thực sự kiểm soát địa chỉ callback (ví dụ một bước challenge xác thực)?
3. **Bảo vệ kênh:** HTTPS, thông tin xác thực/chữ ký, xoay khóa và thu hồi subscription.
4. **Định dạng sự kiện:** `eventId`, `eventType`, thời điểm, ID đối tượng, phiên bản schema và dữ liệu đi kèm.
5. **Điều kiện xác nhận:** HTTP status nào được xem là đã nhận; thời hạn timeout là bao nhiêu.
6. **Chính sách retry:** gửi lại khi nào, tối đa bao lâu, giãn cách ra sao; số lần thử có thể quan sát ở đâu.
7. **Không nhận được sự kiện:** cách xem lịch sử phát, phát lại có kiểm soát hoặc đối soát với API đọc.
8. **Thay đổi schema:** trường tùy chọn, phiên bản sự kiện, thời gian hỗ trợ mẫu cũ.

Một số nhà cung cấp cho phép khai báo webhook trong console, một số có endpoint subscription. Hợp đồng nên mô tả đúng cơ chế được cung cấp, thay vì giả định client có thể tự tạo URL bất kỳ.

### Xác thực chữ ký và chống phát lại

Kẻ tấn công có thể gửi HTTP POST giả đến endpoint công khai. Chỉ kiểm tra `eventType` hoặc biết `shipmentId` là **không đủ**. Một mô hình thông dụng là **HMAC-SHA256** dùng bí mật chia sẻ trên raw HTTP body:

~~~text
signed_content = timestamp + "." + raw_request_body
expected = HMAC_SHA256(shared_secret, UTF8(signed_content))
verify_signature_in_constant_time(expected, received_signature)
reject_if_timestamp_outside_allowed_window()
reject_if_event_id_already_processed_or_recorded()
~~~

Đây là mã giả minh họa. Hợp đồng phải quy định chính xác byte dùng để ký, cách mã hóa chữ ký, phiên bản chữ ký, tên header, ngưỡng lệch đồng hồ và khóa được dùng; **không được tự đổi thứ tự hoặc parse rồi serialize lại JSON trước khi kiểm tra HMAC**, vì khác byte có thể làm sai chữ ký. Lưu khóa webhook trong nơi quản lý bí mật, tránh đưa vào URL, source code hoặc log.

Phân biệt hai lớp bảo vệ:

- **Timestamp/nonce và chữ ký:** giúp phát hiện thông điệp giả và hạn chế phát lại trong cửa sổ thời gian.
- **Event ID và lưu kết quả xử lý:** giúp nghiệp vụ không bị thực hiện hai lần khi bên phát gửi lại một sự kiện hợp lệ.

Bên phát còn phải phòng ngừa **SSRF** khi cho người dùng cấu hình URL callback: xác minh địa chỉ, tránh truy cập IP nội bộ/metadata endpoint tùy chính sách, kiểm soát redirect và DNS phù hợp. Phía nhận nên giới hạn kích thước request, xác thực loại nội dung và không tin mọi trường trong payload khi ra quyết định phân quyền.

### Delivery không đồng nghĩa xử lý đúng một lần

Trong mạng phân tán, trường hợp thường gặp là bên phát đã gửi webhook, bên nhận đã xử lý thành công nhưng phản hồi HTTP bị mất. Bên phát không biết đã thành công, nên gửi lại. Vì vậy nhiều hệ thống webhook chọn **at-least-once delivery**: có thể nhận một sự kiện **nhiều lần**.

Để xử lý đúng:

- Gắn mỗi sự kiện với `eventId` ổn định qua các lần retry của **cùng sự kiện**.
- Khi nhận, kiểm tra và ghi `eventId` đã xử lý hoặc đã nhận vào một kho bền vững có ràng buộc duy nhất.
- Thực hiện cập nhật nghiệp vụ sao cho gửi lặp không gây hiệu ứng lặp; nếu có thể, đặt ghi nhận sự kiện và thay đổi nghiệp vụ trong cùng giao dịch hoặc có chiến lược phục hồi rõ.
- Trả mã 2xx khi đã **chấp nhận nhận bền vững**; với lỗi tạm thời, dùng phản hồi phù hợp để bên phát retry theo hợp đồng.
- Theo dõi retry, sự kiện bị đưa sang hàng đợi lỗi và đối soát định kỳ, vì một sự kiện vẫn có thể bị bỏ lỡ do hết thời hạn lưu/đã tắt subscription.

Cũng không nên mặc định các webhook đến đúng thứ tự phát sinh. Sự kiện `shipment.delivered` có thể đến trước `shipment.in_transit` do retry hoặc xử lý song song. Nếu thứ tự quan trọng, hợp đồng nên cấp sequence theo phạm vi rõ ràng hoặc phiên bản tài nguyên. Phía nhận cần bỏ qua cập nhật cũ, giữ sự kiện chờ hoặc lấy **trạng thái mới nhất** qua `GET /shipments/{id}`. Không suy ra thứ tự chuẩn từ thời gian client nhận.

### Khi nào webhook khó áp dụng?

Webhook yêu cầu bên nhận có endpoint **được bên phát truy cập được** và vận hành với HTTPS, bảo mật, log, giám sát, retry. Nó không phù hợp nếu ứng dụng người dùng chỉ có thể gọi outbound và không quản lý máy chủ nhận callback, hoặc mạng đối tác cấm nhận kết nối từ ngoài. Đăng ký endpoint chỉ có mặt theo thời gian (máy tính người dùng đang tắt) cũng dễ bỏ lỡ thông báo nếu nhà cung cấp không giữ hàng đợi đủ lâu.

Trong các trường hợp đó, polling hoặc một kết nối streaming do client chủ động mở thường dễ triển khai hơn. Nếu vẫn dùng webhook, nên có **API truy vấn/đối soát** để lấp khoảng trống khi callback không tới.

## 4. Streaming: giữ luồng dữ liệu mở để cập nhật liên tục

Streaming cho phép bên tiêu thụ nhận nhiều bản tin trên một kết nối đang mở. Nó phù hợp khi dữ liệu đổi nhanh và độ trễ thấp thực sự có giá trị: bảng điều phối vận hành, tiến độ thời gian thực, giá thị trường hoặc trạng thái hàng nghìn thiết bị.

**Streaming là kiểu trao đổi**, không phải tên một giao thức duy nhất. Một số lựa chọn:

| Công nghệ | Hướng dữ liệu | Điểm mạnh | Ràng buộc cần kiểm tra |
| --- | --- | --- | --- |
| Server-Sent Events (SSE) | Server → client | Dễ dùng với luồng cập nhật một chiều trên HTTP; định dạng `text/event-stream` | Kết nối lâu, proxy buffering/timeout, reconnect, giới hạn kết nối của trình duyệt |
| WebSocket | Client ↔ server | Trao đổi hai chiều trên kết nối duy trì; phù hợp cộng tác, điều khiển tương tác | Quản lý kết nối, heartbeat, định dạng frame, auth, reconnect, backpressure |
| gRPC streaming | Client-streaming, server-streaming hoặc hai chiều tùy phương thức | Schema typed bằng Protocol Buffers; thuận tiện cho service-to-service | Hạ tầng HTTP/2, proxy/load balancer, hỗ trợ client, deadline và flow control |
| HTTP response streaming | Server → client trong một response | Có thể phù hợp để truyền chuỗi dữ liệu hoặc kết quả sinh dần | Định dạng chunk, timeout, lỗi khi đã bắt đầu response và cách resume |

Một API streaming không mặc nhiên tốt hơn webhook: nếu một sự kiện chỉ xuất hiện vài lần/ngày, giữ hàng nghìn kết nối mở liên tục có thể không kinh tế. Ngược lại, polling mỗi 200 ms từ hàng nghìn client thường không hiệu quả khi server có thể đẩy cập nhật qua luồng.

### Ví dụ SSE để hiển thị tiến độ xử lý

Client đăng ký luồng tiến độ:

~~~http
GET /v1/export-jobs/job_901/events HTTP/1.1
Accept: text/event-stream
Authorization: Bearer <access-token>
~~~

Server trả một response mở và gửi các sự kiện theo thời gian:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: job_901:17
event: job.progress
data: {"jobId":"job_901","status":"running","progressPercent":60}

id: job_901:18
event: job.completed
data: {"jobId":"job_901","status":"completed","resultUrl":"/v1/export-jobs/job_901/result"}

~~~

Mỗi sự kiện SSE được kết thúc bằng **một dòng trống**. `id` định danh vị trí trong luồng khi server có hỗ trợ resume; `event` đặt loại sự kiện; `data` là nội dung ứng dụng, ở đây được mã hóa JSON. Theo cơ chế SSE, server có thể gửi dòng chú thích bắt đầu bằng `:` làm heartbeat để giữ kết nối qua một số proxy.

Client SSE có cơ chế kết nối lại; trình duyệt có thể gửi `Last-Event-ID` để yêu cầu tiếp tục sau sự kiện cuối. **Nhưng việc server có lưu đủ lịch sử và thật sự phát lại các sự kiện thiếu hay không vẫn là trách nhiệm hợp đồng của API**. Nếu lịch sử đã bị dọn, server cần cách báo khoảng trống và hướng dẫn client tải snapshot rồi tiếp tục từ checkpoint mới.

Một lưu ý thực tế: giao diện `EventSource` gốc trong trình duyệt không cho phép tùy ý đặt mọi request header như `Authorization`. Khi cần token bearer trong header, có thể dùng client HTTP đọc stream phù hợp, hoặc thiết kế cơ chế xác thực cùng nguồn gốc/cookie đúng chính sách. Tránh đưa access token dài hạn vào query string.

### WebSocket khi cần tương tác hai chiều

Với một trang điều phối, client vừa muốn nhận tiến độ vừa gửi lệnh thao tác nhanh; WebSocket có thể phù hợp:

~~~text
Client -> Server:
{"type":"subscribe","resource":"shipment","id":"shp_18"}

Server -> Client:
{"type":"shipment.updated","eventId":"evt_56","shipmentId":"shp_18","status":"in_transit"}

Client -> Server:
{"type":"unsubscribe","resource":"shipment","id":"shp_18"}
~~~

Đây là **giao thức ứng dụng minh họa** trên WebSocket. WebSocket chỉ cung cấp khả năng truyền frame; các quy ước như `type`, schema bản tin, xác thực kết nối, phân quyền từng lệnh, thứ tự, xác nhận, retry và lấy lại dữ liệu **phải tự thiết kế**. Không nên coi “có kết nối WebSocket” là đã có bảo đảm không mất sự kiện hoặc không phát trùng.

Trong hệ thống tích hợp, cần quan tâm thêm:

- **Heartbeat/ping-pong** và thời gian nhận biết kết nối hỏng.
- **Reconnect có jitter** khi gateway hoặc server triển khai lại.
- **Giới hạn số kết nối** và tài nguyên bộ nhớ, CPU phục vụ kết nối lâu.
- **Backpressure:** nếu phía nhận xử lý chậm hơn tốc độ phát, cần giới hạn bộ đệm, giảm tốc, ngắt luồng hoặc cơ chế rút gọn/thông báo cần resync.
- **Thứ tự:** nếu yêu cầu giữ thứ tự, chỉ rõ trong phạm vi tài nguyên, partition hay toàn bộ luồng; không tự suy ra giữa nhiều kết nối.
- **Resume:** có sequence/cursor và thời hạn lưu, hoặc yêu cầu client tải snapshot khi không thể phát lại.

### gRPC streaming cho tích hợp service-to-service

gRPC có thể phù hợp khi hai hệ thống backend kiểm soát môi trường triển khai, cần schema typed và trao đổi lưu lượng thường xuyên. Ví dụ một phương thức server-streaming theo Protocol Buffers:

~~~proto
syntax = "proto3";

service ShipmentEvents {
  rpc Subscribe(SubscribeRequest) returns (stream ShipmentEvent);
}

message SubscribeRequest {
  string shipment_id = 1;
  string resume_cursor = 2;
}

message ShipmentEvent {
  string event_id = 1;
  string shipment_id = 2;
  string status = 3;
  string next_cursor = 4;
}
~~~

Đây là mô hình giao diện rút gọn. gRPC streaming thường chạy trên HTTP/2; **client, proxy, load balancer và gateway phải hỗ trợ** chế độ tương ứng. Hợp đồng vẫn cần quy tắc xác thực, deadline, hủy stream, flow control, restart sau gián đoạn và khả năng không phát lại được sự kiện cũ. Schema typed không tự giải quyết các vấn đề về độ tin cậy và đồng bộ.

## 5. Đặt ba mô hình cạnh nhau

| Tiêu chí | Polling | Webhook | Streaming |
| --- | --- | --- | --- |
| Ai khởi tạo tương tác? | Client gọi API | Provider gọi callback của consumer | Thường client mở kết nối luồng, dữ liệu đi theo cơ chế giao thức |
| Khi nào có dữ liệu? | Lần kiểm tra tiếp theo | Khi sự kiện được gửi và callback xử lý | Khi bản tin được phát trên luồng đang hoạt động |
| Độ trễ | Theo chu kỳ/lịch hỏi | Thường thấp nếu không có backlog/retry | Có thể rất thấp khi kết nối khỏe và thông lượng phù hợp |
| Chi phí khi ít thay đổi | Nhiều request không có thay đổi | Thường chỉ gửi khi có sự kiện | Phải duy trì kết nối dài nếu dùng liên tục |
| Chi phí khi thay đổi dày | Dễ bỏ qua các trạng thái trung gian nếu chỉ đọc trạng thái mới | Có thể cần nhiều callback và hàng đợi retry | Hiệu quả cho cập nhật dày nhưng cần backpressure |
| Điều kiện kết nối | Client có thể gọi outbound | Consumer cần endpoint callback truy cập được | Client/hạ tầng phải hỗ trợ kết nối dài và reconnect |
| Xử lý mất kết nối | Lần gọi sau lấy lại trạng thái/cursor | Cần retry, lưu sự kiện và cơ chế đối soát | Cần reconnect, resume hoặc nạp lại snapshot |
| Thứ tự sự kiện | Chỉ biết thứ tự nếu API changes/cursor quy định | Không mặc định đúng thứ tự | Phụ thuộc giao thức, partition và hợp đồng ứng dụng |
| Bảo mật trọng tâm | Token, phân quyền tài nguyên, rate limit | Chữ ký, chống replay, SSRF, quyền tạo subscription | Xác thực kết nối, quyền từng subscription/message, giới hạn tài nguyên |
| Phù hợp nổi bật | Job lâu, dữ liệu đổi chậm, kết nối outbound | Sự kiện nghiệp vụ giữa các tổ chức | Dashboard, điều khiển tương tác, dữ liệu tần suất cao |

**Đừng đánh đồng cơ chế vận chuyển với bảo đảm giao nhận.** Polling có thể bỏ qua các trạng thái trung gian nếu chỉ lấy snapshot; webhook có thể giao lặp hoặc đến muộn; streaming có thể mất đoạn trong lúc reconnect. Nếu nghiệp vụ yêu cầu **không bỏ sót thay đổi**, cần thêm nhật ký sự kiện, cursor/checkpoint, chính sách lưu lịch sử và quy trình khôi phục tương ứng.

## 6. Cùng một tác vụ có thể hỗ trợ nhiều kênh tương tác

Giả sử nền tảng xử lý một yêu cầu xuất dữ liệu lớn cho đối tác. Một hợp đồng tổng hợp hợp lý có thể là:

~~~text
POST /v1/export-jobs
  -> 202 + Location: /v1/export-jobs/job_901

GET /v1/export-jobs/job_901
  -> Snapshot trạng thái queued/running/completed/failed

POST https://partner.example.com/webhooks/exports
  -> Thông báo export.completed / export.failed khi xảy ra sự kiện

GET /v1/export-jobs/job_901/events
  -> SSE tiến độ cho ứng dụng giám sát có kết nối trực tiếp
~~~

Cùng một `jobId` và trạng thái nghiệp vụ, nhưng mỗi kênh phục vụ một nhu cầu riêng:

- **POST + GET trạng thái:** luôn có đường đọc và đối soát, phù hợp client không nhận callback.
- **Webhook:** đánh thức hệ thống đối tác khi tác vụ kết thúc, tránh polling liên tục.
- **SSE:** phục vụ người vận hành muốn xem phần trăm tiến độ gần thời gian thực, không bắt đối tác giữ endpoint nhận webhook.

~~~mermaid
flowchart TD
    C["Đối tác tạo export job"] -->|"POST /export-jobs"| A["API tạo job, trả 202 + jobId"]
    A --> Q["Xử lý bất đồng bộ"]
    C -->|"GET trạng thái theo lịch"| S["Snapshot job hiện tại"]
    Q --> S
    Q -->|"Sự kiện hoàn tất/thất bại"| E["Bộ phân phối sự kiện"]
    E -->|"HTTPS POST callback"| W["Hệ thống đối tác: webhook"]
    E -->|"SSE tiến độ"| U["Bảng điều khiển vận hành"]
    W -->|"GET đối soát"| S
    U -->|"GET đồng bộ lại"| S
~~~

Thiết kế này có **một nguồn sự thật về trạng thái job** và nhiều cơ chế nhận biết thay đổi. Một webhook hoặc bản tin SSE có thể chỉ chứa `jobId` và loại sự kiện; phía nhận đọc chi tiết qua API khi cần. Cách làm này đặc biệt hữu ích khi payload có dữ liệu nhạy cảm hoặc cần phân quyền ở mức trường.

### Khi dùng nhiều kênh, tránh tạo hai sự thật khác nhau

Nếu webhook báo `completed` nhưng `GET /export-jobs/{id}` vẫn trả `running` vì replica cập nhật chậm, cần có quy tắc rõ: sự kiện chỉ phát khi dữ liệu cần đọc đã sẵn sàng, hoặc tài liệu công bố độ trễ nhất quán và cách retry đọc. Hợp đồng nên xác định:

1. Thời điểm sự kiện được phát tương quan với giao dịch thay đổi trạng thái.
2. Phiên bản/sequence dùng để phát hiện bản tin cũ.
3. API đọc nào là nguồn sự thật và khi nào có thể quan sát thay đổi.
4. Cách khôi phục khi webhook hoặc stream bị gián đoạn.
5. Cách deduplicate nếu client nhận cả webhook lẫn stream cho cùng sự kiện.

Trong hệ thống quan trọng, **transactional outbox** là một mẫu triển khai thường dùng để ghi thay đổi dữ liệu và ý định phát sự kiện một cách nhất quán trước khi phân phối. Đây là lựa chọn kiến trúc phía cung cấp; bên tích hợp cần quan tâm đến bảo đảm quan sát được trong hợp đồng hơn là biết chi tiết nội bộ.

## 7. Các bảo đảm cần ghi rõ trong hợp đồng

Một hợp đồng API tích hợp hoàn chỉnh cần mô tả không chỉ schema, mà cả điều gì xảy ra khi mạng và các hệ thống không lý tưởng.

### 7.1. Bảo đảm giao nhận và thứ tự

- **At-most-once:** sự kiện có thể mất, nhưng cơ chế phân phối không cố tình gửi lại một bản tin đã giao.
- **At-least-once:** sự kiện có thể đến nhiều lần; phía nhận phải xử lý lặp an toàn.
- **Exactly-once ở mức hiệu ứng nghiệp vụ:** nếu cần, thường đạt bằng **ID sự kiện ổn định, deduplication, giao dịch và quy tắc xử lý idempotent**; không thể suy ra từ việc dùng webhook, SSE hay WebSocket.

Cần xác định thứ tự được bảo đảm theo **từng tài nguyên**, theo partition, hay hoàn toàn không bảo đảm. Ví dụ event `seq=12` của shipment không thể được so trực tiếp với `seq=12` của một shipment khác nếu sequence chỉ có nghĩa trong từng shipment.

### 7.2. Vòng đời kết nối và gián đoạn

Hợp đồng phải mô tả các khả năng:

- Polling: tần suất khuyến nghị/tối đa, stop condition, cursor hết hạn và lỗi giới hạn tốc độ.
- Webhook: timeout callback, HTTP ack, retry/backoff, thời hạn lưu, cơ chế replay và thông báo subscription bị vô hiệu.
- Streaming: handshake, heartbeat, idle timeout, reconnect, giới hạn kết nối, resume cursor và xử lý khi phía nhận chậm.

Không nên yêu cầu client retry vô hạn. Nếu vượt số lần retry hoặc thời gian lưu, phải có cơ chế đối soát dữ liệu và cảnh báo vận hành.

### 7.3. Bảo mật theo đặc trưng từng kênh

| Khía cạnh | Điều cần thiết |
| --- | --- |
| Polling | HTTPS, token phù hợp, kiểm tra quyền từng tài nguyên và tenant, rate limit, lọc trường nhạy cảm |
| Webhook | HTTPS callback, xác minh chữ ký trên raw body, chống replay, khóa bí mật và xoay khóa, kiểm soát đăng ký URL |
| Streaming | TLS/WSS/HTTP2 phù hợp, xác thực và phân quyền subscription, thời hạn sống token, kiểm soát tài nguyên kết nối |
| Cả ba | Không gửi bí mật trong URI/log, schema có phiên bản, kiểm tra input, chính sách lưu dữ liệu và khả năng kiểm toán |

Riêng webhook, việc gửi sự kiện từ một hệ thống “đáng tin” không có nghĩa payload có thể trực tiếp kích hoạt chuyển tiền hoặc hoàn tiền mà không kiểm tra điều kiện nghiệp vụ, danh tính tài nguyên, trạng thái hiện tại và chống xử lý lặp.

### 7.4. Quan sát và đối soát

Đối với mỗi cơ chế, nên có số liệu vận hành có ý nghĩa:

- **Polling:** tỉ lệ `304`/trạng thái không đổi, request rate, latency endpoint và số client vượt giới hạn.
- **Webhook:** số sự kiện chờ gửi, tỉ lệ giao thành công, độ trễ từ xảy ra đến nhận, số lần retry, sự kiện thất bại cuối cùng.
- **Streaming:** số kết nối đang mở, tốc độ bản tin, kích thước buffer, số lần reconnect và số lần phải resync.
- **Chung:** request ID/correlation ID, độ trễ từ cập nhật trạng thái đến khi client quan sát, sai lệch giữa dữ liệu hai hệ thống và thời gian khôi phục.

Metrics và log phải hỗ trợ tra cứu sự cố mà không làm lộ token, payload nhạy cảm hoặc chữ ký.

## 8. Cách chọn cơ chế theo ràng buộc thực tế

Có thể dùng quy trình quyết định sau:

~~~mermaid
flowchart TD
    A["Nhu cầu cập nhật dữ liệu từ hệ thống khác"] --> B{"Có cần kết quả ngay<br/>trong request ngắn?"}
    B -->|"Có"| C["Request-response HTTP thông thường"]
    B -->|"Không"| D{"Cần nhiều cập nhật<br/>độ trễ thấp liên tục?"}
    D -->|"Có"| E{"Client/hạ tầng hỗ trợ<br/>kết nối dài?"}
    E -->|"Có"| F["Streaming<br/>SSE / WebSocket / gRPC"]
    E -->|"Không"| G["Polling / long polling<br/>và cân nhắc kiến trúc"]
    D -->|"Không"| H{"Bên nhận có callback<br/>HTTPS khả dụng?"}
    H -->|"Có"| I["Webhook cho sự kiện<br/>+ API đọc/đối soát"]
    H -->|"Không"| J["Polling theo lịch/cursor"]
~~~

Sơ đồ này chỉ là điểm xuất phát. Quy tắc nghiệp vụ về độ tin cậy, yêu cầu kiểm toán và giới hạn hạ tầng có thể làm thay đổi quyết định. Ví dụ, một luồng cập nhật dày nhưng không được phép bỏ sót thông tin có thể vẫn cần endpoint snapshot và nhật ký sự kiện, dù đã dùng streaming.

### Trường hợp A: tác vụ thanh toán xử lý lâu

Hệ thống gửi yêu cầu thanh toán; kết quả có thể xuất hiện vài giây sau. Không nên giữ request chờ vô hạn. Thường dùng **tài nguyên payment/job với ID ổn định**, trả `202 Accepted` khi phù hợp và cho phép polling. Webhook có thể bổ sung cho sự kiện `payment.completed`/`payment.failed` nếu bên nhận vận hành callback. Để chống trùng thanh toán, cần cơ chế idempotency riêng cho **yêu cầu tạo giao dịch** cùng quy tắc đối soát với trạng thái thanh toán chính thức.

### Trường hợp B: đối tác vận chuyển cập nhật trạng thái theo từng chặng

Một kiện hàng đổi trạng thái không đều. Webhook là lựa chọn hợp lý khi đối tác có endpoint nhận; phía nhận deduplicate bằng `eventId`, kiểm tra trạng thái/sequence và định kỳ đối soát với endpoint đọc. Polling vài phút/lần có thể được chọn nếu bên nhận không có callback và độ trễ chấp nhận được.

### Trường hợp C: dashboard hiển thị hàng nghìn thiết bị

Các chỉ số cập nhật mỗi giây. Polling từng thiết bị dễ gây quá nhiều request; webhook từng phép đo tạo nhiều callback. Streaming qua SSE nếu chỉ server đẩy dữ liệu cho màn hình, hoặc WebSocket/gRPC streaming khi cần tương tác hai chiều/service-to-service, thường phù hợp hơn. Phải có giới hạn tốc độ, cơ chế gộp mẫu, backpressure và cách nạp lại trạng thái khi reconnect.

### Trường hợp D: đồng bộ dữ liệu đối tác mỗi đêm

Nhu cầu nhận thay đổi có độ trễ nhiều giờ, hệ thống nguồn không hỗ trợ subscription. **Polling theo cursor hoặc batch API** với checkpoint bền vững dễ vận hành hơn một stream giữ mở cả đêm. Nếu có quá nhiều bản ghi, cần phân trang và khả năng tiếp tục sau lỗi để tránh tải lại toàn bộ.

## 9. Những nhầm lẫn thường gặp và cách sửa

| Cách hiểu dễ sai | Vì sao gây vấn đề | Cách thiết kế đúng hơn |
| --- | --- | --- |
| “Polling luôn đơn giản nên cứ 1 giây gọi một lần” | Nhiều client tạo tải rất lớn khi không có thay đổi | Chọn khoảng theo SLA, backoff/jitter và rate limit |
| “Webhook nhận một lần là đủ, không cần lưu ID” | HTTP response có thể mất và nhà cung cấp retry | Lưu `eventId`, xử lý idempotent và chính sách retry |
| “Sự kiện webhook luôn đến theo thứ tự” | Retry, hàng đợi và xử lý song song đổi thứ tự nhận | Dùng sequence/phân phiên bản, lấy lại trạng thái khi cần |
| “`202` nghĩa là việc đã hoàn tất” | `202` chỉ xác nhận đã nhận yêu cầu xử lý | Trả job ID, trạng thái và URI theo dõi |
| “WebSocket đảm bảo không mất bản tin” | Ngắt kết nối làm mất đoạn chưa kịp nhận/ghi nhận | Resume cursor hoặc tải snapshot, quy tắc xác nhận |
| “SSE tự động phát lại mọi sự kiện” | Server có thể không lưu lịch sử hoặc cursor hết hạn | Công bố chính sách replay và resync |
| “Polling snapshot đủ cho kiểm toán mọi thay đổi” | Trạng thái trung gian có thể xảy ra giữa hai lần kiểm tra | Dùng change feed/event log có cursor khi cần lịch sử |
| “Webhook được ký nên mọi thao tác trong payload đều tin được” | Chữ ký xác thực nguồn, không thay thế phân quyền/nghiệp vụ | Kiểm tra điều kiện xử lý, dedupe và dữ liệu liên quan |
| “Chọn mô hình nào thì không cần API đọc nữa” | Khi bỏ lỡ sự kiện, bên nhận khó biết trạng thái hiện tại | Giữ endpoint đọc/đối soát phù hợp |
| “Streaming luôn ít tốn tài nguyên” | Kết nối dài tiêu thụ tài nguyên và cần cơ chế vận hành | Đo số kết nối, thông lượng, độ trễ và chọn theo tải thật |

## 10. Checklist trước khi công bố hợp đồng tích hợp

- [ ] Nhu cầu có yêu cầu độ trễ và tần suất thay đổi cụ thể; đã phân biệt kết quả đồng bộ, tác vụ bất đồng bộ và thông báo sự kiện.
- [ ] Có ID tài nguyên ổn định, schema trạng thái và các trạng thái cuối được định nghĩa rõ.
- [ ] Polling: có lịch khuyến nghị, giới hạn tốc độ, điều kiện kết thúc, cơ chế xử lý lỗi và quy tắc cursor/checkpoint nếu đồng bộ thay đổi.
- [ ] Webhook: có đăng ký, xác minh callback, chữ ký, chống replay, deduplication, timeout, retry và cách đối soát sự kiện bỏ lỡ.
- [ ] Streaming: có giao thức phù hợp client, heartbeat, reconnect, giới hạn kết nối, backpressure và cơ chế resume/resync.
- [ ] Mã HTTP, lỗi có cấu trúc và quy tắc xử lý `429`, `5xx`, timeout đã được công bố.
- [ ] Quy tắc thứ tự, trùng lặp, thời hạn lưu và tính nhất quán giữa event với API đọc đã được mô tả.
- [ ] Phân quyền tài nguyên, tenant, subscription và dữ liệu nhạy cảm đã được kiểm tra.
- [ ] Có dữ liệu giám sát và quy trình phát hiện/sửa sai lệch khi một bên gián đoạn.
- [ ] Phiên bản schema sự kiện và chính sách tương thích với client cũ được quản lý nhất quán.

## 11. Tự luyện: chọn mô hình theo nhu cầu

**Tình huống 1.** Một đối tác chỉ được phép kết nối ra internet, mỗi ngày cần biết 30 đơn đã hoàn tất. Độ trễ 10 phút chấp nhận được. Chọn gì?

**Gợi ý:** Polling với API lọc theo trạng thái hoặc cursor thay đổi. Không cần triển khai webhook endpoint công khai; giới hạn và checkpoint giúp tránh tải lại toàn bộ dữ liệu.

**Tình huống 2.** Một cổng thương mại điện tử cần phản hồi khi thanh toán thành công, trung bình vài sự kiện mỗi phút. Hệ thống có HTTPS endpoint công khai. Nếu sự kiện trùng sẽ phát hàng hai lần. Chọn gì?

**Gợi ý:** Webhook có xác minh chữ ký, `eventId` để deduplicate, lưu nhận bền vững và đối soát trạng thái thanh toán qua API đọc. Phải xử lý gửi trùng trước khi xuất hàng. Dùng polling dự phòng nếu cần phục hồi sau thời gian webhook không hoạt động.

**Tình huống 3.** Một dashboard vận hành liên tục hiển thị vị trí xe từ hàng nghìn thiết bị. Chỉ cần server gửi cập nhật, không cần client gửi lệnh tương tác thường xuyên. Chọn gì?

**Gợi ý:** SSE có thể phù hợp cho client theo dõi một chiều; cần kiểm chứng proxy, giới hạn kết nối và mức cập nhật. Nếu cần trao đổi hai chiều hoặc giao thức backend typed, cân nhắc WebSocket/gRPC streaming. Dù chọn kênh nào, phải có chính sách giảm tải và đồng bộ lại sau ngắt kết nối.

**Tình huống 4.** Bên nhận nhận webhook `order.completed` lúc 09:02 rồi nhận `order.processing` lúc 09:04 vì sự kiện cũ bị retry. Có nên cập nhật trạng thái đơn từ `completed` về `processing` không?

**Gợi ý:** Không tự động. Dùng phiên bản/sequence có nghĩa theo đơn hoặc đọc trạng thái hiện tại qua API chuẩn. Thời điểm nhận sự kiện không phải thứ tự thay đổi nghiệp vụ.

## Ghi nhớ

**Polling** phù hợp khi client chủ động kiểm tra, mạng chỉ cho phép gọi ra và độ trễ theo chu kỳ chấp nhận được. **Webhook** phù hợp khi muốn thông báo theo sự kiện giữa các hệ thống có endpoint nhận, với điều kiện xử lý xác thực, retry và gửi trùng. **Streaming** phù hợp khi cần cập nhật liên tục với độ trễ thấp và hạ tầng hỗ trợ kết nối dài, reconnect và backpressure. Cả ba đều cần một hợp đồng rõ về **danh tính tài nguyên, trạng thái/sự kiện, tính nhất quán, phân quyền, khả năng khôi phục và tương thích** để trở thành giải pháp tích hợp đáng tin cậy.
