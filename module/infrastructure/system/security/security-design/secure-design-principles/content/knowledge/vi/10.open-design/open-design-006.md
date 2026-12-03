# Tài liệu hóa protocol và trust assumption trong Open Design

## 1. Vì sao thiết kế an toàn cần một đặc tả có thể xem xét?

**Open design** là nguyên tắc thiết kế an toàn cho rằng **bảo mật không nên phụ thuộc vào việc giữ bí mật cách cơ chế hoạt động**. Cơ chế có thể được phân tích, kiểm tra và đánh giá độc lập mà vẫn bảo vệ được hệ thống nếu các bí mật cần thiết, chẳng hạn khóa mật mã, token hoặc thông tin xác thực, được quản lý đúng.

Ví dụ, một API thanh toán không nên an toàn *chỉ vì* bên ngoài chưa biết tên header dùng để xác minh webhook hoặc chưa đoán được thuật toán tự chế. Cơ chế cần có đặc tả rõ về **ai gửi, ai nhận, thông điệp có cấu trúc gì, xác minh như thế nào, khi nào bị từ chối và điều kiện tin cậy nào đang được giả định**. Nếu thuật toán và quy trình được mô tả đầy đủ, người đánh giá vẫn phải không thể giả mạo một thông điệp hợp lệ chỉ bằng việc đọc tài liệu.

Trong module **Secure Design Principles**, tài liệu hóa protocol và **trust assumption** (giả định tin cậy) giúp:

- **Nhận diện ranh giới tin cậy**: phân biệt dữ liệu do client hoặc đối tác gửi với thông tin đã được xác minh bên trong hệ thống.
- **Đánh giá quyết định kiến trúc trước khi triển khai**: xác định một bước thiết kế dựa trên bằng chứng hay chỉ dựa vào giả định chưa kiểm tra.
- **Giảm bề mặt tấn công**: làm rõ cổng, route, tính năng hoặc kiểu thông điệp nào thật sự cần được tiếp nhận.
- **Áp dụng least privilege và secure defaults**: không tự nâng quyền khi đọc một trường do người gửi tự khai; thiếu điều kiện xác minh thì từ chối.
- **Thực thi defense in depth và fail securely**: giới hạn hậu quả nếu một thành phần hoặc giả định thất bại; có xử lý lỗi và bằng chứng kiểm thử.

**Mục tiêu bài học:** có thể viết một bản đặc tả protocol đủ để lập trình, review và test; lập danh mục giả định tin cậy kèm nguồn kiểm chứng; và kiểm tra xem thiết kế có còn an toàn nếu một giả định không đúng hay không.

## 2. Open design không đồng nghĩa với công khai mọi bí mật

Nguyên tắc này thường bị hiểu sai theo hai hướng:

1. **“Mô tả protocol cho người khác xem thì không an toàn.”** Nếu hệ thống chỉ ngăn giả mạo nhờ đối phương không biết quy tắc mã hóa hoặc tên tham số, đó là cơ chế mong manh. Kiểm tra độc lập có thể giúp phát hiện vấn đề từ sớm.
2. **“Đã theo open design thì phải đăng cả khóa, cấu hình production và sơ đồ nội bộ.”** Không đúng. Open design khuyến khích **thiết kế có thể được đánh giá**; không yêu cầu tiết lộ khóa bí mật, mật khẩu, token, dữ liệu khách hàng hoặc chi tiết vận hành gây tăng rủi ro không cần thiết.

| Loại thông tin | Nên xử lý thế nào? | Ví dụ |
|---|---|---|
| **Cơ chế và yêu cầu bảo mật** | Mô tả rõ cho người phát triển, review và tích hợp; có thể công bố phần phù hợp | Quy tắc xác thực chữ ký, chống replay, thứ tự kiểm tra |
| **Định dạng và trạng thái protocol** | Đặc tả có thể kiểm thử, không phụ thuộc suy đoán từ mã | Header, phiên bản, lỗi, retry, schema và điều kiện chuyển trạng thái |
| **Giả định tin cậy và giới hạn** | Ghi rõ điều kiện, bên chịu trách nhiệm và cách chứng minh | “Proxy không chấp nhận header định danh do client tự đặt” |
| **Khóa, mật khẩu, token, secret thực** | Bảo vệ bằng cơ chế quản lý bí mật; không đưa vào tài liệu hoặc test công khai | Khóa HMAC webhook, khóa ký token, thông tin truy cập database |
| **Thông tin vận hành nhạy cảm** | Chia sẻ theo nhu cầu và quyền được cấp; không bắt buộc public | IP private, tên tài khoản production, chiến lược khôi phục nhạy cảm |
| **Dữ liệu thật và bằng chứng chứa bí mật** | Dùng dữ liệu giả hoặc được che lọc; phân quyền với bằng chứng thực | Log truy cập, mẫu payload chứa dữ liệu cá nhân |

Tài liệu đầy đủ **không phải bằng chứng** hệ thống đã được bảo vệ. Giá trị của open design xuất hiện khi đặc tả có thể được **hiện thực hóa, đối chiếu với cấu hình thực tế và kiểm chứng qua test**, kể cả các tình huống lỗi.

## 3. Protocol là gì và phải ghi đến mức nào?

Trong bối cảnh secure design, **protocol** là tập quy tắc về trao đổi thông điệp và trạng thái giữa các bên: định dạng, thứ tự, kiểm tra, kết quả, lỗi và hành vi thử lại. Một endpoint HTTP cũng có thể là một protocol nghiệp vụ nếu việc an toàn phụ thuộc vào thứ tự sự kiện và xác minh giữa các bên.

Một đặc tả hữu ích trả lời được:

1. **Chủ thể nào** tham gia? Từng danh tính được xác minh bằng gì?
2. **Tài sản nào** cần bảo vệ? Bên nhận có quyền làm những hành động gì?
3. **Điểm vào nào** nhận thông điệp, theo giao thức truyền tải và cơ chế bảo vệ nào?
4. **Thông điệp gồm các trường nào**, được mã hóa và chuẩn hóa thế nào?
5. **Trình tự** gửi, xác minh, xử lý và phản hồi là gì? Các bước nào phải xảy ra trước khi tạo side effect?
6. **Trạng thái hợp lệ** và các chuyển trạng thái nào được phép?
7. **Bằng chứng xác thực, chống sửa đổi và chống replay** được tạo/kiểm tra ra sao?
8. **Quyết định phân quyền** gắn với subject, action, resource và context nào?
9. **Timeout, lỗi, retry, trùng lặp, phiên bản và rollback** được xử lý như thế nào?
10. **Các trust assumption** nào đang được dựa vào; ai đảm bảo và test chúng?

Chỉ có tài liệu “API nhận JSON rồi trả 200” không đủ để đánh giá một luồng thanh toán, cấp quyền, chuyển tiền hoặc xuất dữ liệu. Đặc tả cần đủ chính xác để hai bên triển khai độc lập vẫn hiểu giống nhau và người kiểm thử có thể tạo test âm tính.

### 3.1. Bộ khung đặc tả protocol

| Mục | Nội dung tối thiểu | Câu hỏi cần trả lời |
|---|---|---|
| **ID, mục đích, phiên bản** | Tên protocol, mục tiêu, owner, phiên bản đang dùng | Thông điệp của v1 có bị diễn giải khác ở v2 không? |
| **Tác nhân và tài sản** | Client, server, gateway, worker; dữ liệu và quyền liên quan | Ai có thể khởi tạo hành động gây thay đổi dữ liệu? |
| **Trust boundaries** | Điểm chuyển từ nguồn ít tin cậy sang vùng có quyền cao hơn | Header hay trường nào có thể bị giả mạo? |
| **Transport** | HTTP/TLS hoặc kênh khác, endpoint, cổng và ràng buộc kết nối | Có đường truy cập thay thế bỏ qua gateway không? |
| **Message schema** | Field, kiểu dữ liệu, giới hạn, encoding, độ dài, giá trị hợp lệ | Trùng header, null, chuỗi rỗng, trường lạ xử lý thế nào? |
| **Security properties** | Xác thực, integrity, authorization, confidentiality, freshness | Chữ ký xác minh được gì, không xác minh được gì? |
| **Sequence và state** | Thứ tự kiểm tra, transition, checkpoint tạo side effect | Gửi trùng có làm thực thi hai lần không? |
| **Error contract** | Lỗi parse, credential sai, timeout, conflict, retry | Trường hợp nào phải fail closed? |
| **Key/credential lifecycle** | Cấp phát, luân chuyển, thu hồi và phân quyền | Có thể thu hồi key mà không thay toàn bộ protocol không? |
| **Versioning và compatibility** | Nâng cấp, ngừng phiên bản, điều kiện chuyển đổi | Phiên bản cũ có bypass được kiểm tra mới không? |
| **Observability và evidence** | Audit, metric, alert, test gắn với requirement | Có chứng minh được request đã bị từ chối trước side effect? |

Không phải mọi protocol đều cần tất cả trường ở mức độ giống nhau. Mức chi tiết phải tương xứng với **mức rủi ro và độ phức tạp**; riêng giả định bảo mật quan trọng phải viết rõ và có tiêu chí kiểm chứng.

## 4. Trust assumption: điều hệ thống dựa vào nhưng chưa tự chứng minh

**Trust assumption** là một điều kiện được coi là đúng để một quyết định thiết kế an toàn hoạt động. Nó khác với **security guarantee**, tức điều một control thực thi và có bằng chứng cho thấy đang đáp ứng trong phạm vi xác định.

Ví dụ:

- **Giả định:** “Chỉ gateway tin cậy có thể tạo header `X-Verified-User`.”
- **Control:** gateway xóa header do client gửi, chèn header dựa trên danh tính đã xác minh; ứng dụng chỉ chấp nhận traffic từ gateway bằng đường mạng/danh tính phù hợp.
- **Bằng chứng:** test gửi `X-Verified-User: admin` trực tiếp từ client, kiểm tra request không được nâng quyền; test đường kết nối trực tiếp tới backend bị chặn.

Nếu thiếu hai control sau, câu “header đáng tin” chỉ là hy vọng.

### 4.1. Cách ghi một giả định tin cậy có thể kiểm thử

Mỗi giả định quan trọng nên có:

- **ID** duy nhất và phát biểu khẳng định rõ, tránh câu mơ hồ như “mạng nội bộ an toàn”.
- **Nguồn tin cậy:** danh tính, hệ thống hoặc thành phần cung cấp thuộc tính.
- **Ranh giới và tài sản:** điều kiện này được sử dụng để cho phép hành động gì, tác động lên dữ liệu nào.
- **Điều kiện và giới hạn:** thời gian có hiệu lực, phạm vi, môi trường, phiên bản.
- **Bên chịu trách nhiệm** duy trì điều kiện.
- **Control bảo đảm** và bằng chứng kiểm tra hiện có.
- **Hậu quả nếu sai** và hành vi cần có khi điều kiện không được xác minh.
- **Mốc đánh giá lại** khi topology, danh tính, library hoặc protocol thay đổi.

### 4.2. Ma trận giả định cho ứng dụng nhiều tenant

| ID | Giả định tin cậy | Control / nguồn chứng minh | Nếu giả định sai |
|---|---|---|---|
| TA-01 | Token người dùng được xác minh trước khi cấp danh tính | Token validator kiểm tra chữ ký, issuer, audience, thời hạn và chính sách liên quan | Không coi principal hợp lệ; từ chối thao tác |
| TA-02 | Tenant ID dùng cho phân quyền không do client tự quyết định | Membership từ nguồn đáng tin; lấy tenant của resource từ DB; policy kiểm tra quan hệ | Không mở rộng scope theo input client |
| TA-03 | Chỉ gateway tin cậy đưa claim xác thực vào ứng dụng | Chặn direct backend access, strip header, xác thực kênh gateway → app | Không tin header, không cho đặc quyền |
| TA-04 | Đồng hồ đủ chính xác cho kiểm tra thời gian của sự kiện | Giám sát độ lệch đồng hồ; ngưỡng thời gian rõ; dùng event-id chống trùng | Từ chối sự kiện ngoài giới hạn, cảnh báo clock skew |
| TA-05 | Khóa tích hợp được giữ bí mật và gắn đúng đối tác | Secret manager, phân tách quyền, rotation, audit quyền truy cập | Thu hồi/đổi khóa, giới hạn ảnh hưởng, điều tra |
| TA-06 | Queue/job chỉ nhận tác vụ từ nguồn được phép | ACL/IAM của queue, xác minh nguồn job, quyền worker giới hạn | Không thực thi job khi không chứng minh nguồn/điều kiện |
| TA-07 | Cơ sở dữ liệu áp dụng giới hạn tenant đáng tin | Policy dữ liệu và test truy vấn chéo tenant | Lớp API không được dựa vào DB như lớp bảo vệ độc lập |
| TA-08 | Log/audit quan trọng không bị người gọi tùy ý xóa | Tách quyền ghi/đọc/xóa, giám sát pipeline | Bật xử lý mất telemetry theo yêu cầu nghiệp vụ |

Giả định cần gắn với **yêu cầu bảo mật và nguy cơ cụ thể**, không chỉ là danh sách “tin vào TLS, tin vào cloud, tin vào nhân viên”. Một giả định rộng nên được tách thành các mệnh đề có thể chứng minh hoặc ghi rõ rủi ro tồn dư.

## 5. Vẽ ranh giới tin cậy và luồng thông điệp trước khi viết mã

Xem ví dụ một đối tác gửi webhook thanh toán đến một hệ thống SaaS. Đường đi gồm **đối tác bên ngoài → ingress → webhook receiver → event store/queue → worker cập nhật trạng thái thanh toán**.

~~~mermaid
flowchart LR
    P["Đối tác ngoài hệ thống"] -->|"HTTPS + thông điệp"| G["Public Gateway"]
    G --> A["Webhook Receiver: xác minh nguồn và integrity"]
    A --> S[("Event store: chống trùng, durable")]
    S --> Q["Queue / worker"]
    Q --> D[("Payment DB")]
    A --> L["Audit / cảnh báo"]
    Q --> L
~~~

Những ranh giới cần kiểm chứng:

1. **Đối tác → gateway:** nguồn mạng ít tin cậy; TLS bảo vệ kênh trong điều kiện cấu hình đúng nhưng **không tự xác nhận quyền thực hiện một hành động nghiệp vụ**.
2. **Gateway → receiver:** tránh tin header định danh từ client; ứng dụng chỉ tin thông tin gateway nếu có cơ chế chứng minh nguồn và ngăn direct access.
3. **Receiver → event store:** chỉ sự kiện đã xác minh hợp lệ được lưu thành lệnh đủ điều kiện xử lý; sự kiện sai định dạng không tạo side effect.
4. **Event store/queue → worker:** bản ghi hoặc thông điệp có thể trùng, đến muộn hoặc cần retry; không tin cờ `verified=true` nếu nó có thể bị giả mạo.
5. **Worker → payment DB:** worker có danh tính và quyền tối thiểu, kiểm tra trạng thái thanh toán, tenant và tính hợp lệ của chuyển trạng thái trước khi ghi.

### 5.1. Các loại thông tin có mức tin cậy khác nhau

| Thông tin | Có thể tin ngay? | Cần kiểm tra |
|---|---|---|
| Header HTTP do bên gọi gửi | **Không** | Cú pháp, giá trị hợp lệ, quyền sử dụng; chữ ký nếu protocol quy định |
| Địa chỉ IP nguồn nhìn thấy sau proxy | **Không mặc nhiên** | Chuỗi proxy tin cậy, cấu hình forwarding và điều kiện mạng; IP không tự chứng minh quyền |
| Payload đã qua chữ ký HMAC | **Chỉ về tính toàn vẹn và nguồn có khóa theo giả định** | Key đúng đối tác, timestamp, replay, quyền nghiệp vụ |
| User ID, role, tenant ID trong body | **Không** | Danh tính/quan hệ quyền từ nguồn server kiểm soát |
| Claim từ gateway hoặc identity provider | **Có điều kiện** | Xác minh issuer, audience, kênh, freshness và ranh giới tin cậy |
| Bản ghi queue do dịch vụ nội bộ gửi | **Có điều kiện** | Quyền producer, nội dung đúng schema, idempotency, chính sách xử lý tại thời điểm chạy |

**Nguyên tắc:** một trường dữ liệu chỉ trở nên đáng tin trong **một phạm vi được xác định** sau khi đi qua control tương ứng. Không nên dùng kết luận “request đã được xác thực” để thay cho “người gửi được phép thao tác trên đối tượng này”.

## 6. Ví dụ đầy đủ: đặc tả webhook thanh toán có chữ ký

Ví dụ dưới đây là **protocol minh họa** để luyện kỹ năng tài liệu hóa, **không phải một tiêu chuẩn có sẵn hoặc triển khai production được xác minh**. Trong thực tế phải tuân theo đặc tả của đối tác và đánh giá mã, thư viện cùng chính sách khóa.

### 6.1. Phạm vi và mục tiêu bảo mật

**Protocol ID:** `PAYMENT-WEBHOOK/V1`. Đối tác gửi sự kiện cập nhật giao dịch qua HTTPS tới `POST /integrations/payment/webhook`.

**Tài sản:** thông tin giao dịch, liên kết giữa đối tác và merchant, trạng thái thanh toán, event ID và khóa tích hợp.

**Security goals:**

- Chỉ chấp nhận một thông điệp có tính toàn vẹn và được xác thực bằng khóa của **đúng đối tác/merchant**.
- Ngăn xử lý lại cùng sự kiện trái quy tắc và giới hạn thông điệp quá cũ/mới.
- Chỉ áp dụng hành động và tài nguyên được protocol cho phép; webhook không tự cấp quyền quản trị.
- Không ghi thay đổi thanh toán trước khi hoàn tất kiểm tra quan trọng.
- Có xử lý lỗi rõ và có thể kiểm thử, không tiết lộ khóa hoặc nội dung nhạy cảm qua log.

**Không được suy ra:** chữ ký HMAC hợp lệ **không chứng minh** rằng dữ liệu do đối tác phát hành là đúng về nghiệp vụ, không đảm bảo quyền đối với tenant nếu gán sai key, và không có tính không thể chối bỏ theo nghĩa chữ ký bất đối xứng vì các bên cùng nắm khóa bí mật.

### 6.2. Định dạng thông điệp

Sử dụng phương thức HTTP `POST`, `Content-Type: application/json`, thân request là dãy **byte UTF-8** được gửi theo quy tắc transport đã thống nhất. Ví dụ request:

~~~http
POST /integrations/payment/webhook HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Webhook-Version: v1
X-Webhook-Partner: partner-demo
X-Webhook-Event-Id: evt-2026-0007
X-Webhook-Timestamp: 1796259600
X-Webhook-Signature: <base64-chu-ky-hmac-sha256>

{"event_id":"evt-2026-0007","merchant_id":"merchant-A","type":"payment.succeeded","payment_id":"pay-187","amount_minor":125000}
~~~

Đây là **thông điệp giả lập**; timestamp, mã định danh, domain và chữ ký mẫu không phải giá trị dùng để tích hợp thực. Trong một giao thức chuẩn hóa, cần quy định thêm:

| Trường | Yêu cầu minh họa | Khi không hợp lệ |
|---|---|---|
| `X-Webhook-Version` | Chính xác `v1` trong phiên bản này | Từ chối phiên bản không được hỗ trợ |
| `X-Webhook-Partner` | Partner ID tồn tại, ánh xạ tới key và tập merchant được phép | Không xác thực, không xử lý sự kiện |
| `X-Webhook-Event-Id` | Chuỗi ASCII có giới hạn ký tự/độ dài; một giá trị duy nhất trên một request | Từ chối định dạng mơ hồ hoặc trùng header |
| `X-Webhook-Timestamp` | Số giây Unix dạng thập phân ASCII, giới hạn cú pháp | Từ chối sai định dạng và thời gian ngoài ngưỡng |
| `X-Webhook-Signature` | Một giá trị base64 biểu diễn đúng 32 byte MAC SHA-256 | Từ chối giá trị sai hoặc trùng |
| Body | JSON có schema/giới hạn kích thước, mã hóa và event type được hỗ trợ | Không được tạo tác vụ kinh doanh |
| `merchant_id`, `payment_id` | Phải ánh xạ tới partner, tenant và giao dịch đúng ở DB | Không tác động giao dịch ngoài phạm vi |

**Điểm dễ nhầm:** HTTP header có thể được proxy/framework chuẩn hóa hoặc gộp khi trùng. Đặc tả phải chỉ rõ xử lý **header lặp, encoding, byte bất hợp lệ, body bị biến đổi, transfer encoding và giới hạn kích thước**; không được giả định mọi thư viện đọc header và body giống nhau.

### 6.3. Chính xác những byte nào được ký?

Trong ví dụ V1, thống nhất:

~~~text
signing_input =
    ASCII("v1\n")
    || ASCII(timestamp_header) || ASCII("\n")
    || ASCII(event_id_header) || ASCII("\n")
    || raw_body_bytes

mac_bytes = HMAC-SHA-256(secret_for_partner, signing_input)
signature_header = Base64(mac_bytes)
~~~

Ở đây:

- `||` là nối **byte**, không phải nối đối tượng JSON hoặc chuỗi sau khi parse.
- `timestamp_header` là chuỗi chữ số ASCII đúng định dạng, không có khoảng trắng hoặc biến thể cú pháp.
- `event_id_header` được giới hạn là ASCII để tránh cách mã hóa khác nhau giữa các bên.
- `raw_body_bytes` là byte body mà thành phần xác minh nhận theo hợp đồng HTTP ở ranh giới ứng dụng, **trước khi parse hoặc serialize JSON lại**. Proxy không được âm thầm thay đổi body trước điểm xác minh mà không có đặc tả tương ứng.
- Không dùng hash sau khi parse JSON rồi serialize lại nếu protocol không quy định một cách canonicalize chặt chẽ; thứ tự key/khoảng trắng có thể thay đổi.

Chữ ký là dữ liệu bí mật tạo ra từ khóa và thông điệp, **không được ghi giá trị khóa vào đặc tả**. Việc dùng tên thuật toán HMAC-SHA-256 không phải bí mật cần giấu.

### 6.4. Trình tự xử lý ở bên nhận

~~~mermaid
sequenceDiagram
    participant P as Đối tác
    participant A as Webhook API
    participant K as Key/Policy Store
    participant E as Event Store
    participant W as Worker
    participant D as Payment DB
    P->>A: POST body + headers + MAC
    A->>A: Kiểm tra giới hạn, cú pháp, phiên bản
    A->>K: Tìm khóa đúng partner (quyền giới hạn)
    K-->>A: Key hoặc lỗi rõ ràng
    A->>A: Xác minh HMAC, thời gian và ID
    A->>A: Parse schema, kiểm tra merchant và event type
    A->>E: Lưu event đã xác minh, khóa chống trùng
    E-->>A: Commit bền vững
    A-->>P: 202 Accepted (chỉ sau commit)
    E->>W: Dispatch/retry có kiểm soát
    W->>D: Xác minh trạng thái, áp dụng idempotent
    D-->>W: Kết quả
~~~

Thứ tự bắt buộc: **không tạo thay đổi nghiệp vụ trước khi xác minh danh tính đối tác, tính toàn vẹn, freshness, quyền đối với merchant và các ràng buộc của sự kiện**. Event store nên có ràng buộc duy nhất phù hợp, ví dụ `(partner_id, event_id)`, và lưu trạng thái xử lý để retry không áp dụng hành động hai lần.

Một request trùng `event_id` với **cùng nội dung đã được nhận hợp lệ** có thể nhận phản hồi idempotent theo hợp đồng đã công bố; cùng ID nhưng nội dung khác phải bị từ chối và phát tín hiệu điều tra. Không nên tự ý coi mọi lần lặp là giao dịch mới. Về xử lý sự kiện thanh toán, worker còn phải kiểm tra **tính hợp lệ của chuyển trạng thái** để tránh “succeeded → pending” hoặc ghi đúp dù có nhiều event ID khác nhau.

### 6.5. Mã giả xác minh phần mật mã

Mã Python sau là **ví dụ minh họa hợp đồng xác minh**, không phải một webhook handler hoàn chỉnh; nó chưa xử lý toàn bộ phân tích HTTP, key lifecycle, IAM hay lưu giao dịch:

~~~python
import base64
import binascii
import hashlib
import hmac


def verify_mac(secret: bytes, timestamp: str, event_id: str,
               raw_body: bytes, signature_b64: str) -> bool:
    # Caller phải loại trùng header và kiểm tra charset/độ dài trước.
    if not timestamp.isascii() or not timestamp.isdecimal():
        return False
    if not event_id.isascii() or not event_id:
        return False

    signed = (
        b"v1\n"
        + timestamp.encode("ascii") + b"\n"
        + event_id.encode("ascii") + b"\n"
        + raw_body
    )
    expected = hmac.new(secret, signed, hashlib.sha256).digest()
    try:
        supplied = base64.b64decode(signature_b64, validate=True)
    except (ValueError, binascii.Error):
        return False
    return hmac.compare_digest(expected, supplied)
~~~

Trong triển khai thật phải kiểm tra **số lượng và dạng ký tự của event ID**, không chỉ ASCII; timestamp phải ở định dạng canonical, giới hạn số chữ số, không chấp nhận Unicode tương đương hoặc tràn giá trị. Lớp handler cần kiểm tra khung thời gian trước khi cấp quyền xử lý và quản lý lỗi của kho khóa theo hướng **không cho phép**. `hmac.compare_digest` giảm rủi ro so sánh chữ ký bằng nhánh thời gian phụ thuộc nội dung; tuy nhiên không tự xử lý mọi kênh rò rỉ ngoài luồng xác minh.

### 6.6. Replay, thời gian và retry

Mục tiêu chống replay có **hai lớp bổ sung**:

1. **Freshness:** timestamp phải nằm trong một khoảng chấp nhận được so với đồng hồ được quản lý; ví dụ chính sách minh họa cho phép sai lệch tối đa 5 phút. Giá trị thực tế phải thương lượng với đối tác và đánh giá mạng, retry, khả năng lệch giờ.
2. **Idempotency/deduplication:** ràng buộc event ID trong kho bền vững đủ thời gian theo chính sách, bảo đảm các retry không tạo tác động hai lần, kể cả khi worker/restart xảy ra đồng thời.

Nếu đối tác được phép retry sau 5 phút, **đặc tả phải nói rõ** họ cần tạo timestamp và MAC mới hay hệ thống dùng cơ chế khác; không âm thầm nới rộng cửa sổ kiểm tra. Đồng hồ không đồng bộ hoặc cửa sổ thời gian không rõ là **trust assumption** phải có người chịu trách nhiệm.

### 6.7. Error contract và quy tắc xử lý an toàn

| Tình huống | Hành vi minh họa | Không được làm |
|---|---|---|
| Thiếu/trùng header, body quá lớn hoặc cú pháp lỗi | Trả lỗi client thích hợp; không ghi event hợp lệ | Parse mơ hồ rồi chấp nhận |
| Sai chữ ký hoặc partner không được nhận diện | Từ chối với phản hồi không tiết lộ chi tiết key | Thử khóa của mọi đối tác để “tìm key đúng” tùy tiện |
| Timestamp ngoài cửa sổ hoặc replay đáng ngờ | Từ chối/đáp ứng idempotent theo hợp đồng; audit có kiểm soát | Thực thi sự kiện lần hai |
| Có chữ ký hợp lệ nhưng merchant không thuộc partner | Từ chối thao tác nghiệp vụ và ghi tín hiệu phù hợp | Dùng `merchant_id` do body tự khai làm quyền |
| Key/policy store timeout | Không chấp nhận event như đã xác thực; có thể trả lỗi tạm thời để retry | Bỏ qua xác minh vì hệ thống đang bận |
| Không thể ghi bền vững event store | Không trả thành công cho một sự kiện chưa được nhận có trách nhiệm | Trả `202` rồi làm mất event |
| Worker lỗi khi áp dụng sự kiện | Retry có kiểm soát, lưu trạng thái; idempotent | Trừ tiền/cộng tiền hai lần |

Phản hồi HTTP cụ thể phải được thống nhất với đối tác, nhất là **mã nào gây retry**. Ví dụ ở đây sử dụng `202 Accepted` sau commit, nhưng các hệ thống khác có thể dùng `200 OK` hoặc những quy ước khác. Không nhầm mã HTTP với bảo đảm giao dịch đã được xử lý hoàn tất.

## 7. Gắn trust assumption trực tiếp với protocol

Một bản đặc tả không nên dừng lại ở câu “sử dụng HTTPS + chữ ký”. Cần ghi **những điều protocol không tự bảo đảm**:

| ID | Trust assumption ở webhook | Bằng chứng cần chuẩn bị | Nếu không đúng |
|---|---|---|---|
| W-TA01 | Khóa HMAC chỉ được cấp cho đúng đối tác và receiver có thẩm quyền | Quy trình cấp key, phân quyền secret store, kiểm tra rotation | Không xác nhận nguồn đáng tin; thu hồi/đổi key |
| W-TA02 | Receiver lấy đúng raw body bytes trước biến đổi | Test với JSON khác thứ tự key, khoảng trắng và Unicode; cấu hình gateway | Từ chối signature không khớp; không tự serialize rồi xác minh |
| W-TA03 | Partner ID gắn đúng key và đúng merchant được phép | Kiểm tra mapping và test merchant chéo partner | Không cập nhật giao dịch ngoài scope |
| W-TA04 | Đồng hồ hệ thống nằm trong độ lệch cho phép | Theo dõi thời gian và phép thử timestamp biên | Không mở rộng cửa sổ vô hạn khi clock sai |
| W-TA05 | Event ID có uniqueness phù hợp và kho chống trùng bền vững | Unique constraint, test đồng thời/restart/retry | Không dùng bộ nhớ process làm hàng rào duy nhất |
| W-TA06 | Chỉ thành phần được phép được tạo tác vụ cho worker | IAM/queue ACL, event store controls, worker validation | Worker từ chối thông điệp chưa đủ điều kiện |
| W-TA07 | Worker không thể sửa giao dịch ngoài tenant/merchant hợp lệ | Test quyền hiệu lực DB, policy theo resource và state machine | Hạn chế tác động bằng quyền tối thiểu và kiểm tra trạng thái |
| W-TA08 | Bên nhận không rò key, payload nhạy cảm hoặc header xác thực qua log | Kiểm tra audit/log mẫu và quyền đọc log | Sửa nguồn rò, điều tra/rotation nếu cần |

Một trust assumption **không được coi là “đã kiểm chứng” chỉ vì đã ghi nó vào bảng**. Phải có người chịu trách nhiệm và liên kết tới cấu hình, bài test, kết quả thực thi hoặc giới hạn được chấp nhận.

### Ví dụ viết lại một giả định mơ hồ

**Mơ hồ:** “Partner đáng tin cậy; mọi webhook của họ đều hợp lệ.”

**Có thể kiểm tra:** “Receiver chỉ xử lý event khi xác minh MAC với khóa riêng của partner `P`, timestamp và ID hợp lệ, event type được phép và `merchant_id` thuộc mapping do server quản lý; worker chỉ được cập nhật giao dịch đúng merchant ở trạng thái hợp lệ. Mọi bước không xác minh được phải không tạo side effect.”

Cách phát biểu sau vừa chỉ ra **nơi kiểm chứng**, vừa ngăn chuyển một thuộc tính xác thực thành **quyền nghiệp vụ vô hạn**.

## 8. Tài liệu hóa phiên bản, thay đổi và tương thích

Protocol đã triển khai thường có nhiều bên cập nhật không cùng lúc. Nếu chỉ ghi “supports v1 and v2”, người triển khai có thể bỏ sót vấn đề **downgrade**, nghĩa là một bên cố ý hoặc vô tình quay sang phiên bản yếu hơn.

Khi thay đổi protocol, cần xác định:

- **Version negotiation:** client gửi phiên bản ở đâu? Server lựa chọn ra sao? Có cho fallback không, và khi nào?
- **Ý nghĩa từng trường:** tên và kiểu giống nhau nhưng semantic có đổi không? Phần nào được ký?
- **Tương thích schema:** trường mới được phép bỏ qua hay là bắt buộc? Trường không biết xử lý thế nào?
- **Thuật toán và khóa:** cơ chế chuyển khóa/thuật toán, thời gian giao thoa và điều kiện thu hồi.
- **Thời gian ngừng hỗ trợ:** ai sở hữu kế hoạch cắt phiên bản cũ, tiêu chí để vô hiệu hóa.
- **Rollback:** nếu quay về ứng dụng cũ, những event hoặc token v2 có bị diễn giải sai hoặc bypass kiểm tra không?

**Quy tắc bảo mật:** server không nên tự fallback sang phiên bản không hỗ trợ khi phiên bản mới xác minh thất bại. Phải phân biệt **“phiên bản không được hỗ trợ”** với **“chữ ký sai ở phiên bản đã chọn”**.

### Ví dụ bảng phiên bản

| Phiên bản | Trạng thái | Cơ chế xác minh | Quy định khi nhận |
|---|---|---|---|
| v1 | Được hỗ trợ trong giai đoạn hiện tại | HMAC-SHA-256 trên chuỗi byte đã định nghĩa | Kiểm tra v1 đầy đủ, không bỏ qua freshness |
| v2 | Đang thiết kế | Chưa chốt: phải có security review và test mới | Không nhận trong production cho tới khi được phê duyệt |
| Legacy không phiên bản | Không được chấp nhận | Cơ chế không có hợp đồng rõ | Từ chối, không tự suy diễn là v1 |

Đừng dùng một endpoint legacy không kiểm tra chữ ký làm “phương án dự phòng” khi v1 bị lỗi. Cơ chế dự phòng phải tiếp tục đáp ứng những thuộc tính bảo mật bắt buộc.

## 9. Tài liệu hóa đường lỗi và fail securely

Trong một protocol, **xử lý lỗi là phần của thiết kế bảo mật**, không phải phần phụ thêm sau khi viết code.

### 9.1. Những lỗi cần được đặc tả

| Lỗi | Câu hỏi thiết kế | Hành vi an toàn điển hình |
|---|---|---|
| Không xác minh được danh tính | Có được tiếp tục không? | Từ chối thao tác cần danh tính |
| Thiếu hoặc sai khóa xác minh | Có cho phép dùng một khóa mặc định không? | Không dùng secret yếu/cố định; từ chối và báo lỗi phù hợp |
| Chữ ký sai | Có thử parser khác hoặc bỏ kiểm tra không? | Từ chối, không có side effect |
| Sai thứ tự/thiếu message | Có cho phép nhảy trạng thái? | Chỉ chấp nhận transition hợp lệ hoặc yêu cầu đồng bộ lại |
| Timeout giữa hai dịch vụ | Đã ghi bền vững chưa, phản hồi nào sẽ gây retry? | Phân biệt nhận bền vững với xử lý xong, hỗ trợ idempotency |
| Trùng message | Trùng cùng payload hay trùng ID nhưng payload khác? | Không thực thi hai lần; phát hiện conflict |
| Phiên bản không rõ | Tự đoán version hoặc fallback? | Từ chối/chuyển sang luồng chuyển đổi đã được định nghĩa |
| Audit hoặc monitoring mất | Có nghiệp vụ bắt buộc phải có audit trước khi thực thi? | Có chính sách cho từng mức nhạy cảm, không âm thầm mất bằng chứng |

**Fail securely không có nghĩa** mọi lỗi phải tắt toàn bộ ứng dụng. Hãy tách các tác vụ có thể duy trì an toàn khỏi các tác vụ nhạy cảm bắt buộc có quyết định hợp lệ.

### 9.2. Chú ý tính nguyên tử và thứ tự ghi

Nếu receiver **trả thành công trước khi lưu event**, đối tác có thể ngừng gửi lại trong khi hệ thống làm mất giao dịch. Nếu worker **cập nhật tài khoản trước khi đánh dấu event đã xử lý** mà không có cơ chế idempotency đúng, retry có thể gây tác động lặp. Với nghiệp vụ thanh toán, cần mô tả transaction boundaries, outbox/inbox hoặc biện pháp đồng đẳng, trạng thái xử lý và cách khôi phục sau crash.

Tài liệu cần thể hiện **điểm nào tạo side effect và cơ chế ngăn side effect sai**, không chỉ cung cấp sơ đồ mũi tên thành công.

## 10. Từ protocol đến yêu cầu và kiểm thử

### 10.1. Ma trận yêu cầu bảo mật

| Requirement | Điều bắt buộc | Bằng chứng |
|---|---|---|
| OD-01 | Đặc tả đầy đủ tác nhân, format, state, version và lỗi | Document review và test vector |
| OD-02 | Không tin input từ client làm danh tính/quyền mà chưa xác minh | Test header/body giả mạo và tenant/merchant chéo |
| OD-03 | Chỉ chấp nhận message có tính toàn vẹn, đúng nguồn và freshness theo protocol | Test MAC sai, raw bytes khác, timestamp biên |
| OD-04 | Duplicate/replay không tạo side effect hai lần | Test retry, race và restart |
| OD-05 | Worker chỉ xử lý event thuộc tài nguyên/hành động được phép | Test IAM và state transition âm tính |
| OD-06 | Lỗi xác minh, lỗi key store và lỗi policy không chuyển thành ALLOW | Fault injection, xác nhận DB/queue không đổi |
| OD-07 | Protocol được version hóa, không chấp nhận downgrade không kiểm soát | Test version không hỗ trợ và rollback |
| OD-08 | Trust assumption có owner, control và kiểm chứng | Traceability review và bằng chứng runtime |
| OD-09 | Không lộ secret hoặc dữ liệu thanh toán nhạy cảm qua bằng chứng | Rà soát log/audit và quyền lưu trữ |

### 10.2. Ma trận testcase cho webhook

| ID | Kịch bản | Kỳ vọng | Yêu cầu |
|---|---|---|---|
| T01 | Message v1 hợp lệ, partner và merchant được phép | Lưu event một lần, xử lý đúng state | OD-02, OD-03 |
| T02 | Sửa đúng một byte body sau khi ký | Từ chối MAC; không tạo tác động | OD-03 |
| T03 | Thay timestamp hoặc event ID mà không tạo MAC mới | Từ chối MAC | OD-03 |
| T04 | Thiếu, trùng hoặc sai cú pháp header chữ ký | Từ chối định dạng không rõ | OD-01, OD-03 |
| T05 | Dùng chữ ký của key partner A nhưng khai partner B | Không xác thực theo key tương ứng | OD-02, OD-03 |
| T06 | MAC hợp lệ cho partner A nhưng merchant của partner B | Không cập nhật dữ liệu chéo phạm vi | OD-02, OD-05 |
| T07 | Timestamp quá hạn hoặc quá xa tương lai | Từ chối theo ngưỡng thời gian | OD-03 |
| T08 | Gửi lại event ID và body giống hệt | Không phát sinh thanh toán/ghi sổ hai lần | OD-04 |
| T09 | Cùng event ID nhưng body khác | Từ chối conflict, audit hợp lý | OD-04 |
| T10 | Hai request cùng event ID đến đồng thời | Unique constraint/idempotency giữ một lần tác động | OD-04 |
| T11 | Key store timeout | Không xác minh, không chấp nhận là hợp lệ | OD-06 |
| T12 | Worker crash sau khi event đã lưu | Khôi phục/retry không mất hoặc nhân đôi tác động | OD-04, OD-06 |
| T13 | Header `v2` chưa hỗ trợ hoặc thiếu version | Từ chối; không fallback không kiểm soát | OD-07 |
| T14 | Message hợp lệ nhưng yêu cầu chuyển trạng thái trái quy tắc | Worker không ghi sai trạng thái | OD-05 |
| T15 | Cố đặt header gateway giả mạo hoặc gọi trực tiếp backend | Không nâng quyền/bypass kiểm tra | OD-02, OD-08 |
| T16 | Kích hoạt lỗi và kiểm tra audit | Không lộ secret, có thông tin điều tra phù hợp | OD-09 |

Một phép thử chỉ được ghi `PASS` sau khi chạy với **phiên bản, môi trường và cấu hình cụ thể**, kiểm tra cả kết quả trả về **và trạng thái thực tế tại event store, queue và DB**. Bảng trên là **bộ test đề xuất**, không phải kết quả đã thực thi.

### 10.3. Test vector cần chính xác đến byte

Một tài liệu protocol tốt nên có **test vector** với:

1. Khóa giả lập chỉ dành cho test, không trùng secret thực.
2. Chuỗi byte body cụ thể và thứ tự field đã cố định.
3. Timestamp và event ID cụ thể.
4. Signing input ở dạng byte/hex/base64 có thể đối chiếu.
5. Chữ ký mong đợi và các biến thể sai.
6. Phiên bản và chính sách thời gian dùng trong test.

Khi tạo vector, tránh dùng mỗi `json.dumps` của một framework mà không chốt encoding và cách truyền byte. Hai client khác ngôn ngữ phải có cùng kết quả từ cùng dãy byte theo đặc tả.

## 11. Protocol khi có queue, worker và phân quyền theo tài nguyên

Nhiều luồng bảo mật không dừng ở một HTTP request. Trong hệ thống bất đồng bộ, **protocol nội bộ** giữa API và worker cũng cần đặc tả:

| Thuộc tính | Nội dung cần mô tả |
|---|---|
| **Producer identity** | Chỉ service nào được tạo job; nguồn có được xác minh? |
| **Message schema** | Job ID, phiên bản, hành động, resource ID, thông tin tenant đã được kiểm chứng |
| **Authorization model** | Quyền được kiểm tra khi tạo job, lúc xử lý, lúc tải kết quả như thế nào? |
| **Queue semantics** | Có thể nhận trùng, đảo thứ tự, retry, delay bao lâu? |
| **Execution state** | Trạng thái PENDING/RUNNING/COMPLETED/FAILED, chuyển trạng thái hợp lệ |
| **Idempotency** | Kho nào ghi nhận đã thực thi; làm sao tránh side effect hai lần? |
| **Workload privilege** | Worker có quyền DB/storage gì, kiểm tra vượt scope ra sao? |
| **Failure behavior** | Mất policy, thiếu secret, timeout DB, message lỗi hoặc không còn quyền |

**Lỗi confused deputy** xuất hiện khi client có quyền thấp điều khiển một dịch vụ có quyền cao làm việc vượt quyền, chẳng hạn đưa `tenant_id` hoặc `admin=true` vào job khiến worker tin và truy cập dữ liệu tenant khác. Đặc tả phải giải thích **đâu là nguồn thẩm quyền để worker quyết định**, không dùng riêng trường tự khai trong message.

Nếu API xác thực người dùng rồi worker tự ý bỏ qua kiểm tra đối tượng do “job đến từ queue nội bộ”, một trust assumption sai có thể xuyên qua nhiều lớp. Kết hợp **least privilege, policy theo tài nguyên, validation khi thực thi và audit** giúp giới hạn thiệt hại.

## 12. Quản lý tài liệu trong vòng đời thay đổi

Tài liệu protocol cần là **tài sản có vòng đời**, không phải bản vẽ được viết một lần. Khi code, gateway, partner, policy hay mô hình phân quyền thay đổi, tài liệu và giả định tin cậy có thể không còn đúng.

### 12.1. Hồ sơ tối thiểu nên giữ

- **Đặc tả protocol có version:** schema, byte-level rules, sequence, state, lỗi, retry, version.
- **Trust assumption register:** ID, owner, ranh giới, điều kiện, bằng chứng, mức rủi ro nếu sai.
- **Threat model:** giả mạo message, sửa nội dung, replay, lộ khóa, bypass gateway, ghi hai lần, vượt phạm vi tenant.
- **ADR (Architecture Decision Record):** phương án đã chọn, phương án loại bỏ, đánh đổi, điều kiện quyết định phải xem lại.
- **Test suite và test vector:** kết nối từ requirement đến test, cả trường hợp hợp lệ và âm tính.
- **Bằng chứng triển khai:** cấu hình hiệu lực, phiên bản key/policy (không chứa secret), trạng thái gateway, test kết quả và audit.
- **Runbook vận hành:** xử lý hết hạn key, đổi key, lỗi retry, phát hiện drift và xử lý sự cố.

### 12.2. Mẫu bản ghi trust assumption

~~~yaml
id: TA-WEBHOOK-03
statement: "Mỗi partner chỉ có thể xác thực event cho merchant được gán"
asset: "Trạng thái thanh toán theo merchant"
trust_boundary: "Partner webhook -> receiver -> payment worker"
owner: "Nhóm tích hợp thanh toán"
source_of_truth: "Mapping partner/merchant được quản lý phía server"
enforcement:
  - "Tra key theo partner đã khai và kiểm tra MAC"
  - "Kiểm tra merchant của event thuộc partner trước khi nhận"
  - "Worker xác minh payment thuộc merchant hợp lệ"
failure_behavior: "DENY; không tạo tác động thanh toán"
evidence: "Test T05, T06, T14 và policy/runtime review"
review_trigger: "Thay partner, key, tenant mapping hoặc event schema"
status: "ASSUMED_UNTIL_VERIFIED"
~~~

**Đây là mẫu minh họa**, không phải file YAML metadata của bài học và không phải bằng chứng đã kiểm thử. Trường `status` ở đây mô tả trạng thái **của giả định**, không phải trạng thái quy trình xây dựng tài liệu. Khi test được thực thi, nên lưu tham chiếu kết quả cụ thể và giới hạn kiểm chứng.

### 12.3. Review theo thay đổi kiến trúc

Mỗi khi xuất hiện một thay đổi quan trọng, hãy hỏi:

1. Có **thêm tác nhân, endpoint, trust boundary hoặc bên giữ khóa** không?
2. Header, schema, encoding hoặc nguồn định danh có thay đổi không?
3. Có đường đi mới bypass trình xác minh hoặc bộ phân quyền hiện tại không?
4. Quy tắc retry, state và timeout còn đúng khi traffic/công nghệ đổi không?
5. Có giả định cũ nào bị vô hiệu bởi thay đổi topology, secret manager, identity provider hoặc cấu hình gateway?
6. Test vector, threat model và runbook đã cập nhật chưa?

Nếu câu trả lời chưa rõ, thay đổi có tác động bảo mật cần được đưa qua **review trước triển khai**, không tự xem như chỉnh sửa tài liệu đơn thuần.

## 13. Những sai lầm thường gặp

### 13.1. “Protocol bí mật nên khó bị tấn công”

Thuật toán/định dạng có thể bị lộ qua mã client, tài liệu tích hợp, reverse engineering hoặc lỗi vận hành. **Cách sửa:** giả định đối thủ biết thiết kế; bảo vệ bằng mật mã và kiểm tra quyền đã được phân tích, quản lý bí mật đúng.

### 13.2. Chỉ mô tả happy path

Thiếu kịch bản timeout, duplicate, reorder, restart, rollback và xử lý khi key bị thu hồi khiến mỗi service tự chọn fallback. **Cách sửa:** ghi state machine, bảng lỗi và idempotency rõ; test đường lỗi.

### 13.3. Coi “đã qua HTTPS” là đã có quyền

TLS bảo vệ kênh trong phạm vi cấu hình phù hợp; không tự cho biết người gửi được phép chỉnh giao dịch nào. **Cách sửa:** phân biệt kênh, danh tính, integrity, freshness và authorization.

### 13.4. Tin header hoặc claim ở sai ranh giới

Ứng dụng đọc `X-Verified-User: admin` từ client mà không có bằng chứng header được gateway tin cậy tạo ra. **Cách sửa:** strip header không tin, kiểm soát đường mạng và xác minh nguồn.

### 13.5. Ký chuỗi JSON sau khi parse lại

Parser ở các ngôn ngữ có thể thay thứ tự key, khoảng trắng, biểu diễn số và Unicode. **Cách sửa:** đặc tả byte chính xác hoặc canonicalization có quy tắc đầy đủ; test bằng vector nhiều ngôn ngữ.

### 13.6. Khóa chung cho mọi đối tác

Một khóa lộ có thể cho phép giả mạo sự kiện của nhiều đối tác, khó thu hồi một bên. **Cách sửa:** phân vùng khóa theo chủ thể và mục đích phù hợp, quyền truy cập giới hạn và quy trình rotation.

### 13.7. Không ràng buộc chữ ký với quyền tài nguyên

HMAC hợp lệ chỉ chứng tỏ người tạo biết khóa (trong phạm vi giả định), không tự chứng minh merchant hoặc action được phép. **Cách sửa:** kiểm tra partner–merchant–payment tại dữ liệu đáng tin và policy.

### 13.8. Đặt trust assumption rồi không kiểm tra lại

Hệ thống từng private có thể được thêm public load balancer; quyền IAM và luồng queue cũng thay đổi. **Cách sửa:** gắn owner, test, dấu vết review và trigger đánh giá lại với mỗi thay đổi quan trọng.

### 13.9. Đặt toàn bộ bí mật vào tài liệu thiết kế

Đặc tả có thể bị chia sẻ rộng và tồn tại lâu. **Cách sửa:** dùng placeholder, khóa test giả, dẫn tới vị trí quản lý secret mà không chép secret thật.

### 13.10. “Đã có sơ đồ nên có thể kết luận an toàn”

Sơ đồ mô tả ý định, không chứng minh runtime config hoặc hành vi lỗi. **Cách sửa:** đối chiếu đặc tả với cấu hình và test trên build/môi trường đích; ghi rủi ro tồn dư.

## 14. Bài tập thực hành: tài liệu hóa protocol cấp quyền tạm thời

Một hệ thống nội bộ cho phép nhân viên yêu cầu quyền đọc báo cáo trong 30 phút. Client gọi API; API tạo request, reviewer chấp thuận và worker cấp quyền. Nhóm thiết kế hiện ghi:

> “Người đã đăng nhập gửi request qua HTTPS, quản trị viên duyệt, rồi worker cấp quyền. Hệ thống đáng tin vì tất cả thành phần đều nội bộ.”

Tài liệu không nêu người duyệt có được tự tạo request không, quyền gắn với tài nguyên nào, request có thể sửa sau duyệt không, worker lấy nguồn quyền từ đâu, trạng thái khi policy service lỗi và cách xử lý retry.

**Yêu cầu thực hành:**

1. Xác định ít nhất **ba ranh giới tin cậy** và **sáu trust assumption** đang bị bỏ ngỏ.
2. Viết **protocol contract** cho tạo yêu cầu, phê duyệt và thực thi: thông điệp, phiên bản, trạng thái, định danh, quyền, lỗi.
3. Đề xuất cơ chế **đảm bảo phê duyệt đúng phiên bản/nội dung**, không tự duyệt và không thực thi hai lần.
4. Viết ít nhất **năm testcase âm tính** và một testcase lỗi phụ thuộc.
5. Chỉ rõ thông tin nào có thể đưa vào tài liệu review và thông tin nào phải giữ trong secret manager.

### Gợi ý lời giải

**Ranh giới:** client → API; API → policy/workflow store; workflow store/queue → worker; worker → hệ thống cấp quyền.

**Những giả định cần viết rõ:** token thực sự được xác minh; role reviewer có hiệu lực và scope phù hợp; reviewer khác maker theo danh tính cá nhân; snapshot được duyệt không bị sửa; queue chỉ nhận sự kiện từ nguồn cho phép; worker không có quyền ngoài resource được cấp; đồng hồ/TTL được xử lý nhất quán; log không bị chính người thao tác xóa.

**Protocol đề xuất:** yêu cầu gồm `request_id`, `revision`, `maker_person_id` đã xác minh, `resource_id`, `action`, `expires_at` và snapshot nội dung. Trạng thái `DRAFT → PENDING → APPROVED → EXECUTING → EXECUTED`, cùng các nhánh từ chối/hủy/hết hạn. Mỗi approval gắn với `request_id`, `revision` và digest nội dung; người duyệt phải khác maker, đúng quyền và scope. Worker xác minh đúng trạng thái và phiên bản, dùng quyền thực thi giới hạn, idempotency và thu hồi sau thời hạn.

| Test âm tính | Kết quả |
|---|---|
| Maker tự gọi approve | Bị từ chối; không tạo approval |
| Reviewer thuộc dự án B duyệt quyền trên dự án A | Bị từ chối vì sai scope |
| Maker sửa resource/role sau khi được duyệt | Approval cũ không còn hiệu lực |
| Gửi lại event approve/execute | Không cấp quyền lần hai hoặc kéo dài ngoài dự kiến |
| Client tự gửi `approved=true` hoặc `role=admin` | Không thay đổi quyết định của server |
| Policy store timeout | Không mặc định ALLOW hay cấp quyền |

**Tài liệu:** công khai cho người review các state, thuật toán, điều kiện và quy trình; **không đưa** token thật, khóa bí mật, mật khẩu hoặc thông tin truy cập production. Các bằng chứng test phải được che lọc đúng mức.

## 15. Checklist đánh giá đặc tả trước triển khai

- [ ] Mục đích, owner, version, tài sản và threat model của protocol được xác định.
- [ ] Mỗi tác nhân, danh tính và ranh giới tin cậy được mô tả rõ.
- [ ] Message schema, kiểu dữ liệu, giới hạn, encoding và những byte được ký có định nghĩa chính xác nếu có mật mã.
- [ ] Cơ chế xác thực, integrity, confidentiality, freshness và authorization được phân biệt.
- [ ] Không dùng dữ liệu client tự khai làm nguồn quyền khi chưa xác minh.
- [ ] Secret, key, token và dữ liệu nhạy cảm được bảo vệ; không dựa vào bí mật thuật toán.
- [ ] Trust assumption có ID, owner, control, bằng chứng và cách xử lý khi sai.
- [ ] Đã xét duplicate/replay, timeout, reorder, mất kết nối, crash, restart và side effect.
- [ ] State machine, quy tắc lỗi, retry và idempotency được ghi rõ.
- [ ] Có yêu cầu least privilege ở receiver, queue, worker và hệ thống dữ liệu.
- [ ] Versioning, ngừng hỗ trợ, key rotation và điều kiện rollback không tạo downgrade nguy hiểm.
- [ ] Có test vector chính xác đến byte, test hợp lệ, test giả mạo và test lỗi hệ thống.
- [ ] Review đã đối chiếu tài liệu với cấu hình hiệu lực và hành vi quan sát được.
- [ ] Có ADR, traceability từ threat → assumption/control → test → bằng chứng và rủi ro tồn dư.
- [ ] Có lịch hoặc trigger đánh giá lại khi thay đối tác, protocol, topology, IAM hoặc trust boundary.

**Kết luận:** Tài liệu hóa protocol và trust assumption là cách biến **open design** thành thực hành có thể đánh giá. Hãy mô tả rõ thông điệp, thứ tự xử lý, cơ chế xác minh, giới hạn quyền, trạng thái và lỗi; xác định từng nơi hệ thống **đang đặt niềm tin vào điều gì** và bằng chứng nào bảo vệ niềm tin đó. Một thiết kế an toàn không cần giấu cách hoạt động: nó phải vẫn có cơ chế bảo vệ hiệu quả khi người đánh giá biết đầy đủ đặc tả, trong khi **khóa bí mật và dữ liệu nhạy cảm luôn được quản lý riêng**.
