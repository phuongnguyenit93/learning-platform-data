# Mô hình yêu cầu–phản hồi (request–response) giải quyết bài toán nào?

## 1. Bức tranh tổng thể: vì sao các hệ thống cần một cách hỏi và trả lời thống nhất?

Hãy hình dung ứng dụng bán hàng có giao diện trên điện thoại, còn thông tin sản phẩm, tồn kho và đơn hàng được quản lý bởi các dịch vụ khác nhau. Khi khách hàng mở trang sản phẩm, ứng dụng cần biết **giá hiện tại**. Khi khách hàng xác nhận mua, ứng dụng cần biết **yêu cầu đặt hàng đã được tiếp nhận hay chưa**. Ứng dụng không thể tự suy đoán kết quả từ dữ liệu đã lưu sẵn, cũng không nên truy cập trực tiếp cơ sở dữ liệu nội bộ của mọi dịch vụ.

Trong một hệ thống phân tán, vấn đề căn bản là: **một thành phần cần thông tin hoặc muốn yêu cầu thành phần khác thực hiện hành động, rồi cần một câu trả lời có thể hiểu và xử lý được**. Hai bên có thể dùng ngôn ngữ lập trình, hạ tầng, mô hình dữ liệu và nhịp triển khai khác nhau.

Mô hình **request–response (yêu cầu–phản hồi)** giải quyết phần giao tiếp này bằng một quy ước rõ ràng:

1. Một bên đóng vai trò **client**, chủ động tạo **request** cho một đích được xác định.
2. Bên nhận đóng vai trò **server**, diễn giải yêu cầu, xử lý trong phạm vi trách nhiệm của mình.
3. Server gửi **response** tương ứng, mô tả kết quả hoặc nguyên nhân không thể thực hiện.
4. Client dựa trên response, hoặc trên việc *không nhận được response*, để quyết định bước tiếp theo.

Với **HTTP**, request–response có bộ ngữ nghĩa chung về URL, method, header, body, status code, cache và redirect. Nhờ vậy, các thành phần không phải tự sáng tạo định dạng giao tiếp cơ bản cho từng cặp ứng dụng.

> Ý chính: request–response cung cấp một **ranh giới giao tiếp có hợp đồng** giữa bên yêu cầu và bên phục vụ. Nó giải quyết cách đặt câu hỏi, gửi lệnh và nhận kết quả của một lần tương tác; nó không tự giải quyết mọi bài toán xử lý phân tán.

## 2. Hình dạng của một lần tương tác

Giả sử màn hình theo dõi đơn hàng cần hiển thị trạng thái của đơn `1842`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Ứng dụng di động (client)
    participant G as API Gateway
    participant O as Dịch vụ đơn hàng (server)
    C->>G: GET /v1/orders/1842
    G->>O: Chuyển tiếp request
    Note over O: Kiểm tra quyền và tra cứu đơn
    O-->>G: 200 OK + trạng thái đơn
    G-->>C: 200 OK + JSON
    Note over C: Hiển thị trạng thái cho khách
```

**Ai khởi xướng?** Client quyết định khi nào gửi request. **Ai sở hữu dữ liệu?** Dịch vụ đơn hàng quyết định dữ liệu nào được trả về và ai được phép truy cập. **Điều gì nối hai thông điệp?** Mỗi response thuộc về một request cụ thể; thư viện HTTP và giao thức truyền tải đảm nhiệm việc ghép phản hồi đúng lượt gọi. Các mã tương quan như request ID hoặc trace ID hữu ích thêm cho việc theo dõi qua nhiều dịch vụ, nhưng không thay thế cơ chế ghép cặp của HTTP.

Lưu ý: *client* và *server* là **vai trò trong một lời gọi**, không phải nhãn cố định của cả hệ thống. Dịch vụ đơn hàng đóng vai server khi nhận yêu cầu từ ứng dụng; ngay sau đó nó có thể đóng vai client khi gọi dịch vụ vận chuyển.

Trong HTTP, server thường gửi một response cuối cùng cho request, có thể có response thông tin `1xx` trước đó. Response cũng có thể **không đến được client** vì lỗi kết nối, timeout hoặc một sự cố trung gian. Vì vậy, mô hình xác định cách giao tiếp, chứ không hứa hẹn rằng mọi request chắc chắn nhận được kết quả.

## 3. Mô hình này giải quyết những vấn đề cụ thể nào?

| Vấn đề trong tích hợp | Cách request–response qua HTTP giúp giải quyết | Giới hạn cần hiểu |
|---|---|---|
| Không biết gọi hệ thống nào | URL định vị tài nguyên hoặc điểm cuối; DNS, proxy và routing hỗ trợ tìm đích. | Endpoint phải được cấu hình và vận hành đúng. |
| Không rõ bên gọi muốn làm gì | Method như `GET`, `POST`, `PUT`, `PATCH`, `DELETE` thể hiện ngữ nghĩa thao tác. | Hai bên vẫn cần thống nhất hợp đồng nghiệp vụ. |
| Hai hệ thống có công nghệ khác nhau | Thông điệp HTTP và media type như JSON là giao diện giao tiếp độc lập với ngôn ngữ triển khai. | Chỉ cùng dùng JSON chưa bảo đảm cùng hiểu schema. |
| Không biết yêu cầu thành công hay thất bại | Status code phân loại kết quả; header và body bổ sung chi tiết. | Lỗi mạng có thể xảy ra trước khi nhận được status. |
| Không biết câu trả lời thuộc lời gọi nào | HTTP ghép request và response; mỗi lời gọi có ngữ cảnh, endpoint và kết quả riêng. | Trace qua nhiều dịch vụ vẫn cần thêm ID/log phân tán. |
| Cần tối ưu việc đọc dữ liệu lặp lại | Cache và conditional request cho phép tái dùng hoặc xác thực nội dung. | Dữ liệu cache có thể cũ; phải cấu hình đúng chính sách. |
| Cần cách vận hành, kiểm tra chung | Client, gateway, proxy, log, trace và công cụ HTTP có thể quan sát cùng các quy tắc. | Muốn chẩn đoán tận gốc vẫn phải theo dõi nhiều tầng. |

Ba lợi ích thường thấy nhất là **tách biệt triển khai**, **làm rõ hợp đồng giữa hai bên** và **cho phép client quyết định dựa trên kết quả đã được biểu diễn có cấu trúc**. Server có thể đổi cách lưu dữ liệu, miễn là hợp đồng HTTP cam kết với client vẫn được giữ.

## 4. Một request cần nói được những gì?

Xét lời gọi đọc thông tin sản phẩm (đây là API giả định dùng để học):

```http
GET /v1/products/SKU-42?currency=VND HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
Authorization: Bearer <access-token>
```

Một response phù hợp có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=30
Vary: Accept-Language

{"sku":"SKU-42","name":"Sổ tay","price":120000,"currency":"VND"}
```

Ví dụ được rút gọn để làm rõ ngữ nghĩa; các trường phục vụ đóng khung và truyền tải body có thể được thư viện HTTP thêm vào khi gửi thật.

Mỗi thành phần trả lời một câu hỏi khác nhau:

| Thành phần | Câu hỏi được giải đáp | Ví dụ |
|---|---|---|
| Scheme, host, port trong URL | Liên hệ với dịch vụ nào và qua kênh nào? | `https://api.example.com` |
| Path và query | Tài nguyên nào, với tham số nào? | `/v1/products/SKU-42?currency=VND` |
| Method | Đề nghị thực hiện thao tác gì? | `GET` là truy xuất biểu diễn tài nguyên. |
| Request header | Client chấp nhận định dạng nào, gửi danh tính/ngữ cảnh ra sao? | `Accept`, `Authorization` |
| Request body (nếu có) | Cần chuyển dữ liệu nào cho thao tác? | JSON khi tạo đơn hàng. |
| Response status | Kết quả theo ngữ nghĩa HTTP thuộc loại nào? | `200 OK` |
| Response header | Server gửi kiểu dữ liệu nào, cache được ra sao? | `Content-Type`, `Cache-Control` |
| Response body (nếu có) | Dữ liệu hoặc chi tiết lỗi cụ thể là gì? | JSON sản phẩm hoặc thông điệp lỗi. |

**URL xác định đích, method thể hiện ý định, header mô tả ngữ cảnh, body mang nội dung, status cho biết nhóm kết quả.** Không thể chỉ đọc mỗi JSON body rồi hiểu đúng toàn bộ giao tiếp.

### Đọc và ghi là hai kiểu yêu cầu khác nhau

Đọc tài nguyên bằng `GET` thường là một yêu cầu **safe** và **idempotent**: client chỉ mong lấy thông tin, gọi lặp không có ý định thay đổi trạng thái nghiệp vụ. Khi cần tạo đơn, client thường gửi `POST` với body và server có thể trả `201 Created` cùng header `Location` trỏ tới tài nguyên mới. `POST` không được bảo đảm idempotent theo mặc định: hai request giống nhau có thể tạo hai kết quả khác nhau.

Vì thế, “có nhận được một response không?” vẫn chưa đủ; phải biết **đã gửi yêu cầu theo đúng method và hợp đồng hay chưa**.

## 5. Hành trình từ khi client yêu cầu đến khi client có câu trả lời

Một lần gọi HTTP thực tế trải qua các khâu bên ngoài logic nghiệp vụ:

```mermaid
flowchart TD
    A[Ứng dụng tạo request] --> B[Phân giải tên miền và chọn đích]
    B --> C[Thiết lập hoặc tái sử dụng kết nối]
    C --> D[Gửi request qua mạng]
    D --> E[Gateway / proxy / server nhận request]
    E --> F[Xác thực, phân quyền và xử lý]
    F --> G[Tạo status, header và body]
    G --> H[Truyền response về client]
    H --> I[Client đọc kết quả và xử lý tiếp]
```

Các bước này có thể thay đổi theo hạ tầng. Chẳng hạn kết nối TCP/TLS đã được thiết lập từ trước thì không cần bắt tay lại cho từng request. Với HTTP/3, QUIC dùng UDP và tích hợp TLS 1.3; với HTTP/2, nhiều stream có thể dùng chung một kết nối TCP. Server có thể đi qua reverse proxy, gateway hoặc load balancer. Các khác biệt đó không đổi nguyên tắc **client gửi request và diễn giải response của request ấy**.

Mô hình đem lại một điểm bắt đầu và một điểm kết thúc quan sát được của lời gọi, nên client có thể đo:

- **Thời gian phản hồi (latency):** bao gồm thời gian kết nối, truyền qua mạng, chờ hàng đợi và xử lý phía server.
- **Tỷ lệ lỗi:** phân biệt HTTP `4xx`, `5xx` với lỗi không nhận được HTTP response.
- **Thông lượng:** có bao nhiêu request được xử lý trong một khoảng thời gian.
- **Khả năng truy vết:** sử dụng request ID/trace context để đối chiếu log ở các dịch vụ.

Response đến chậm không nhất thiết do thao tác SQL chậm; request có thể bị kẹt ở mạng, gateway hoặc dịch vụ phụ thuộc. Đó là lý do cần xem cả **hành trình**, không chỉ mã nguồn của một endpoint.

## 6. Phản hồi nói được gì và không nói được gì?

Một status code thường giúp client đưa ra hướng xử lý ban đầu:

| Kết quả nhận được | Cách hiểu ví dụ | Hành động client hợp lý |
|---|---|---|
| `200 OK` | Truy vấn hoàn thành, thường có dữ liệu. | Đọc và kiểm tra body theo schema. |
| `201 Created` | Đã tạo tài nguyên. | Lưu ID hoặc truy cập URI trong `Location`. |
| `202 Accepted` | Đã nhận yêu cầu xử lý, có thể vẫn đang chạy. | Theo hợp đồng để tra cứu tiến độ/kết quả sau đó. |
| `204 No Content` | Đã xử lý thành công, không có response body. | Không cố parse JSON từ body rỗng. |
| `304 Not Modified` | Bản cache đã có vẫn dùng được theo điều kiện kiểm tra. | Dùng lại representation đã lưu. |
| `400` / `422` | Yêu cầu có lỗi cú pháp hoặc không thể xử lý nội dung. | Hiển thị/sửa dữ liệu theo chi tiết lỗi. |
| `401` / `403` | Không đủ xác thực hoặc không được phép. | Xử lý đăng nhập/quyền, không gửi lại vô hạn. |
| `404 Not Found` | Không tìm thấy tài nguyên theo API. | Thông báo hoặc xử lý trường hợp không tồn tại. |
| `409 Conflict` | Xung đột với trạng thái hiện tại. | Kiểm tra trạng thái nghiệp vụ, có thể cần yêu cầu mới. |
| `429 Too Many Requests` | Bị giới hạn tần suất. | Điều tiết request; cân nhắc `Retry-After`. |
| `500` / `502` / `503` / `504` | Có vấn đề phía server hoặc trung gian. | Ghi nhận lỗi, cân nhắc retry có kiểm soát. |

Mã trạng thái phản ánh **kết quả HTTP ở thời điểm tạo response**, không phải bảo đảm mọi quy trình nghiệp vụ liên quan đã kết thúc. Ví dụ response `202 Accepted` chỉ nói tác vụ đã được chấp nhận để xử lý; kết quả thanh toán hay xuất báo cáo có thể có sau.

Một trường hợp khác: máy chủ trả `200` với JSON sai schema hợp đồng. Ở mức HTTP, server đã trả lời thành công, nhưng client vẫn **không thể sử dụng dữ liệu đúng cách**. Muốn tích hợp bền vững, hai phía cần thống nhất cả **mã HTTP lẫn cấu trúc và ý nghĩa dữ liệu**.

## 7. Khi không nhận được response: điều gì vẫn còn chưa biết?

Đây là giới hạn quan trọng nhất của mô hình request–response khi có **thao tác ghi dữ liệu**.

Giả sử khách bấm “Đặt hàng”:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server đơn hàng
    C->>S: POST /v1/orders (đơn A)
    Note over S: Đã lưu đơn A thành công
    S--xC: 201 Created bị mất do đứt kết nối
    Note over C: Client thấy timeout, không biết đã tạo đơn hay chưa
```

Một request có thể thất bại tại nhiều thời điểm:

1. **Chưa tới server:** DNS sai, TLS handshake thất bại, không thể mở kết nối.
2. **Đã tới server nhưng chưa xử lý xong:** quá tải, lỗi chương trình, chờ cơ sở dữ liệu quá lâu.
3. **Server đã xử lý, response bị mất:** client timeout dù nghiệp vụ có thể đã hoàn thành.

Trong trường hợp thứ ba, **tự động gửi lại một `POST` giống hệt** có thể gây tạo trùng. Cách xử lý đáng tin cậy tùy hợp đồng API:

- Dùng `Idempotency-Key` hoặc mã giao dịch duy nhất nếu server hỗ trợ và công bố rõ phạm vi, thời gian hiệu lực, cách so sánh payload.
- Cung cấp endpoint kiểm tra trạng thái theo ID yêu cầu/giao dịch trước khi thử tạo mới.
- Chỉ retry tự động khi thao tác có thể lặp an toàn; đặt số lần thử giới hạn, backoff và jitter để tránh tăng tải khi server đang lỗi.
- Phân biệt **timeout phía client** (có thể không có HTTP response) với **`504 Gateway Timeout`** (gateway đã thật sự trả HTTP response `504`).

Tính **idempotent** nói về tác động mong muốn của việc lặp cùng một yêu cầu, không phải yêu cầu các lần lặp phải trả cùng mã status. Ví dụ, `DELETE` có thể trả `204` ở lần đầu và `404` ở lần sau, trong khi tài nguyên vẫn ở trạng thái không còn tồn tại.

**HTTP không mặc nhiên bảo đảm “exactly once”** cho nghiệp vụ đặt hàng, thu tiền hoặc giữ chỗ. Sự bảo đảm đó phải được thiết kế thêm ở tầng ứng dụng và lưu trữ.

## 8. Giao tiếp đồng bộ: thuận tiện nhưng tạo phụ thuộc thời gian

Mô hình request–response thường được dùng trong lời gọi **đồng bộ về mặt nghiệp vụ**: client cần kết quả của server trước khi có thể quyết định bước tiếp theo. “Đồng bộ” ở đây **không bắt buộc** chương trình phải chặn một thread; client có thể dùng async/await hoặc non-blocking I/O nhưng luồng nghiệp vụ vẫn phụ thuộc vào kết quả.

Chẳng hạn:

```mermaid
sequenceDiagram
    autonumber
    participant U as Khách hàng
    participant W as Ứng dụng bán hàng
    participant P as Dịch vụ sản phẩm
    participant K as Dịch vụ kho
    U->>W: Mở trang sản phẩm
    W->>P: GET thông tin sản phẩm
    P-->>W: 200 + tên, giá
    W->>K: GET số lượng khả dụng
    K-->>W: 200 + số lượng
    W-->>U: Hiển thị trang sản phẩm
```

**Ưu điểm:** dễ diễn đạt quy trình hỏi–đáp, dễ kiểm tra dữ liệu tại thời điểm cần và thuận tiện cho những tác vụ ngắn như lấy hồ sơ, tra cứu đơn hàng, kiểm tra quyền.

**Chi phí:** nếu ứng dụng phải chờ lần lượt ba dịch vụ và mỗi dịch vụ đều chậm, độ trễ có thể cộng dồn. Lỗi của một dịch vụ có thể lan sang những phần còn lại. Với chuỗi gọi A → B → C, một request từ người dùng có thể mở ra nhiều request phụ. Vì vậy hệ thống cần giới hạn timeout, số lời gọi đồng thời, retry và có phương án xử lý khi một phần thông tin chưa sẵn sàng.

Request–response **không bắt buộc** xử lý nghiệp vụ xong ngay. Với tác vụ tạo báo cáo mất vài phút, server có thể trả `202 Accepted` nhanh chóng cùng mã tác vụ, rồi client hỏi trạng thái bằng request khác:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server báo cáo
    C->>S: POST /v1/reports
    S-->>C: 202 Accepted + jobId=rp_9
    C->>S: GET /v1/reports/jobs/rp_9
    S-->>C: 200 + status=running
    C->>S: GET /v1/reports/jobs/rp_9
    S-->>C: 200 + status=completed + resultUrl
```

Đây vẫn là nhiều **lượt request–response riêng biệt**, nhưng công việc dài được tách khỏi thời gian chờ của một lời gọi đơn lẻ. Những bài toán phát sự kiện hoặc xử lý hàng loạt có thể phù hợp hơn với message queue, publish–subscribe hoặc webhook. Nếu cần dữ liệu cập nhật liên tục, có thể cân nhắc streaming/SSE hay WebSocket tùy yêu cầu; HTTP không chỉ giới hạn ở mô hình lấy một JSON ngắn rồi đóng kết nối.

### Mỗi request có ngữ cảnh riêng: hiểu đúng tính stateless

HTTP là giao thức **stateless** ở cấp độ ứng dụng: mỗi request có thể được diễn giải dựa trên thông tin của chính nó, không yêu cầu giao thức phải nhớ nội dung của những request trước. Điều này **không có nghĩa** hệ thống không được lưu trạng thái nghiệp vụ hoặc phiên đăng nhập. Server vẫn có thể lưu đơn hàng, giữ session và xác định người dùng qua cookie/token do client gửi trong từng request. Tương tự, việc tái sử dụng một kết nối HTTP không biến các request trên kết nối đó thành một giao dịch nghiệp vụ duy nhất. Khi một API cần chuỗi nhiều bước, hợp đồng phải mô tả cách mang ID tác vụ hoặc trạng thái giữa các lượt gọi.

## 9. Cache, redirect và content negotiation thay đổi cách hiểu câu trả lời

Request–response không có nghĩa là mỗi request phải được xử lý từ đầu bởi đúng một tiến trình backend.

### Cache: nhận câu trả lời nhanh hơn, nhưng phải hiểu độ mới

Với dữ liệu đọc ít thay đổi, cache phía client, proxy hoặc CDN có thể phục vụ response đã lưu. Header `Cache-Control` quyết định chính sách lưu và dùng lại. `ETag` cùng `If-None-Match` hỗ trợ xác thực bản cache; nếu dữ liệu không đổi, server có thể trả `304 Not Modified` để client dùng lại body cũ.

Ví dụ, giá sản phẩm lưu 30 giây có thể phù hợp để **hiển thị** nếu nghiệp vụ cho phép; nhưng khi đặt hàng, hệ thống phải **kiểm tra lại giá/tồn kho theo quy tắc nghiệp vụ tại thời điểm xác nhận**. Cache giúp tăng tốc đọc, không biến dữ liệu cũ thành dữ liệu chắc chắn còn đúng. Header `no-cache` cho phép lưu nhưng đòi xác thực lại trước khi dùng; `no-store` yêu cầu không lưu response.

### Redirect: response yêu cầu client đổi đích

Server có thể trả `3xx` và `Location`. Ví dụ `307 Temporary Redirect` hoặc `308 Permanent Redirect` yêu cầu client giữ method và body khi đi theo chuyển hướng, còn `303 See Other` hướng client lấy tài nguyên khác bằng `GET` (hoặc `HEAD` khi thích hợp). Không phải mọi `3xx` đều là chuyển địa chỉ: `304` phục vụ xác thực cache.

Với tích hợp ghi dữ liệu, cần kiểm tra thư viện HTTP **có tự theo redirect không**, cách xử lý method/body và liệu header xác thực có bị chuyển sang host không đáng tin cậy hay không.

### Content negotiation: cùng tài nguyên, nhiều biểu diễn

Request có thể dùng `Accept: application/json` hoặc `Accept-Language: vi` để thể hiện định dạng, ngôn ngữ mong muốn; response dùng `Content-Type` và `Content-Language` mô tả dữ liệu thực trả. Khi nhiều biểu diễn có thể được cache, `Vary` giúp cache phân biệt các biến thể. Nếu server không hỗ trợ kiểu response yêu cầu, có thể trả `406 Not Acceptable`; nếu media type của **request body** không được hỗ trợ, trường hợp điển hình là `415 Unsupported Media Type`.

Như vậy **một URL không nhất thiết luôn cho cùng một body**; câu trả lời phụ thuộc method, header, quyền truy cập, thời điểm và trạng thái dữ liệu.

## 10. Kết nối và phiên bản HTTP có thay đổi mô hình không?

HTTP/1.1, HTTP/2 và HTTP/3 khác nhau về cách truyền tải, nhưng vẫn dùng cùng lớp ngữ nghĩa request–response. Đừng nhầm **một request** với **một kết nối TCP mới**.

| Phiên bản | Cách truyền thông điệp | Liên hệ với request–response |
|---|---|---|
| **HTTP/1.1** | Thông điệp dạng văn bản trên TCP; với HTTPS có TLS. Có thể giữ kết nối để tái sử dụng. | Một kết nối có thể phục vụ nhiều request theo thời gian. Việc xử lý tuần tự trên cùng kết nối là kiểu phổ biến. |
| **HTTP/2** | Frame nhị phân và nhiều stream ghép trên một kết nối TCP; thường dùng TLS. | Nhiều lượt request–response có thể hoạt động đồng thời và được ghép đúng theo stream. |
| **HTTP/3** | Frame HTTP trên QUIC chạy qua UDP, có TLS 1.3 tích hợp. | Hỗ trợ nhiều stream; mất gói của một stream không gây chặn truyền dữ liệu của các stream khác theo cơ chế TCP. |

HTTPS bảo vệ dữ liệu khi truyền bằng cơ chế mã hóa và xác thực của TLS/QUIC; nó không tự thay thế cơ chế **xác thực người dùng, phân quyền truy cập và kiểm tra dữ liệu** ở tầng ứng dụng. Thư viện HTTP thường giúp client thương lượng phiên bản tương thích, nên khi thiết kế API cần ưu tiên hợp đồng và xử lý lỗi đúng ngữ nghĩa hơn là phụ thuộc chi tiết frame truyền tải.

## 11. Ví dụ xuyên suốt: đọc tồn kho rồi yêu cầu giữ hàng

Giả sử cửa hàng bán một sản phẩm với mã `SKU-42`. Giao diện muốn hiển thị số lượng còn; sau đó khách đặt giữ một chiếc.

**Bước 1 — đọc để hiển thị:**

```http
GET /v1/inventory/SKU-42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=5

{"sku":"SKU-42","available":3}
```

Client biết tại thời điểm đại diện bởi dữ liệu phản hồi, hệ thống báo còn 3 sản phẩm. **Đây chỉ là ảnh chụp trạng thái**: người khác có thể đã đặt hàng ngay sau đó.

**Bước 2 — yêu cầu giữ hàng theo thao tác có thể làm thay đổi trạng thái:**

```http
POST /v1/reservations HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-1842-attempt-1

{"sku":"SKU-42","quantity":1}
```

Khi giữ hàng thành công, API có thể trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/r-1842
Cache-Control: no-store

{"id":"r-1842","sku":"SKU-42","quantity":1,"status":"held"}
```

Nếu hết hàng hoặc trạng thái hiện tại gây xung đột, API giả định này có thể trả `409 Conflict` kèm lỗi mô tả được. Header `Idempotency-Key` là **quy ước hợp đồng của API ví dụ**: chỉ có tác dụng chống tạo trùng khi server thực sự triển khai logic lưu và so khớp khóa. Client không thể tạo tính idempotent bằng cách tự thêm header mà server không hiểu.

Qua hai lượt gọi, mô hình request–response đã giải quyết đúng hai nhu cầu khác nhau: **lấy thông tin để hiển thị** và **gửi yêu cầu thay đổi trạng thái rồi nhận kết quả**. Nó không bảo đảm tồn kho không đổi giữa hai lượt hoặc mọi bước đặt hàng/thanh toán cùng thành công; đó là bài toán nhất quán và giao dịch nghiệp vụ.

### Thử phân tích tình huống

| Tình huống | Bạn biết chắc điều gì? | Bước tiếp theo phù hợp |
|---|---|---|
| `GET /inventory/SKU-42` trả `200` và `available=3`. | Có một representation hợp lệ cho trạng thái mà server/cache đang cung cấp. | Hiển thị; xác nhận lại khi thực hiện thao tác giữ hàng. |
| `POST /reservations` trả `201` và ID `r-1842`. | API thông báo đã tạo một reservation. | Lưu ID và chuyển sang quy trình tiếp theo. |
| `POST` trả `409`. | Server từ chối do xung đột trạng thái theo hợp đồng. | Cho khách chọn số lượng khác hoặc làm mới dữ liệu. |
| `POST` bị timeout, không có response. | Chưa biết server có tạo reservation hay không. | Tra cứu trạng thái bằng mã tương quan/khóa được API hỗ trợ trước khi gửi lại. |
| Gateway trả `503` và `Retry-After`. | Đã có HTTP response báo dịch vụ tạm không sẵn sàng. | Tôn trọng gợi ý chờ; chỉ retry an toàn theo hợp đồng. |

## 12. Dùng mô hình request–response đúng lúc và đúng kỳ vọng

**Phù hợp khi:**

- Client cần một kết quả cụ thể để quyết định tiếp, như đọc hồ sơ, kiểm tra quyền, tra cứu giá hay tạo một tài nguyên.
- Có thể mô tả lời gọi thành endpoint, method, schema, status và quy tắc lỗi rõ ràng.
- Độ trễ và mức sẵn sàng của bên phục vụ chấp nhận được đối với trải nghiệm người dùng hoặc quy trình gọi.

**Cần bổ sung hoặc chọn kiểu giao tiếp khác khi:**

- Công việc kéo dài lâu hơn ngưỡng chờ hợp lý: dùng `202` với job ID, polling, callback hoặc hàng đợi theo hợp đồng.
- Nhiều dịch vụ cần phối hợp một quy trình lớn: cần thiết kế nhất quán, bù trừ hoặc điều phối riêng; không kỳ vọng một HTTP response là một giao dịch phân tán.
- Dữ liệu phải được đẩy liên tục hoặc nhiều bên cần nhận sự kiện: đánh giá streaming, SSE, WebSocket hoặc publish–subscribe tùy chiều giao tiếp và yêu cầu.
- Khi sự cố mạng/timeout có thể dẫn đến thao tác trùng: cần idempotency, khả năng truy vấn trạng thái, retry giới hạn và quan sát log/trace.

Khi thiết kế một API, hãy trả lời năm câu hỏi:

1. **Client muốn biết hay muốn thay đổi điều gì?** Chọn endpoint và method có ngữ nghĩa phù hợp.
2. **Một yêu cầu hợp lệ cần gì?** Quy định header, xác thực, schema body và ràng buộc dữ liệu.
3. **Khi thành công hay lỗi sẽ trả gì?** Xác định status, body, header quan trọng, kể cả trường hợp không có body.
4. **Nếu client không nhận được response thì sao?** Thiết kế timeout, retry, chống lặp và phương án xác minh kết quả.
5. **Dữ liệu có thể cũ hoặc đường đi thay đổi không?** Xem xét cache, redirect, content negotiation và gateway.

### Tự kiểm tra

1. Vì sao ứng dụng đọc tồn kho bằng `GET` không nên xem kết quả là cam kết giữ hàng?
2. `202 Accepted` có xác nhận báo cáo dài đã tạo xong hay chỉ xác nhận đã tiếp nhận yêu cầu?
3. Khi client timeout sau `POST`, tại sao không thể kết luận server chưa tạo đơn?
4. Hai request HTTP/2 dùng chung kết nối có phải cùng một request không?
5. Vì sao response `304 Not Modified` khác với redirect sang URL mới?

**Gợi ý đáp án:** (1) Dữ liệu có thể thay đổi giữa lúc đọc và lúc đặt. (2) Chỉ xác nhận đã chấp nhận xử lý. (3) Response có thể bị mất sau khi server xử lý xong. (4) Không; chúng là các stream và lượt trao đổi riêng. (5) `304` xác nhận lại bản cache đã có, không cung cấp URI đích mới.

**Kết luận:** request–response giúp hai hệ thống đặt yêu cầu, diễn giải kết quả và phối hợp hành động qua một **hợp đồng giao tiếp rõ ràng**. Khi dùng HTTP, hợp đồng ấy bao gồm cả URL, method, status code, header, body, cache, redirect, content negotiation và quy tắc xử lý lỗi truyền tải. Hiểu được mô hình đồng thời cũng là hiểu giới hạn của nó: một response không thay thế cơ chế đảm bảo nhất quán, chống lặp và xử lý sự cố của toàn bộ hệ thống.
