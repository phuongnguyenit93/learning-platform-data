# HTTPS và phạm vi bảo vệ của mã hóa trên đường truyền

## 1. Vì sao API tích hợp cần HTTPS?

Một ứng dụng bán hàng gọi API đối tác giao vận để tạo đơn giao hàng. Request có mã đơn, tên người nhận, địa chỉ và một access token dùng để xác thực ứng dụng. Nếu gửi bằng HTTP không có bảo vệ phù hợp, dữ liệu trên đường truyền có thể bị đọc hoặc sửa bởi một bên kiểm soát mạng trung gian. Hậu quả không chỉ là lộ địa chỉ: token bị đánh cắp có thể được sử dụng để gọi API, còn địa chỉ bị thay đổi có thể làm kiện hàng chuyển tới sai nơi.

**HTTPS (HTTP Secure)** là cách trao đổi HTTP qua một kênh được bảo vệ bằng **TLS (Transport Layer Security)**. Trong phạm vi một kết nối TLS được thiết lập và xác minh đúng, HTTPS đem lại ba thuộc tính chính:

1. **Bí mật trên đường truyền (confidentiality):** người chỉ quan sát luồng mạng không đọc được nội dung HTTP đang được mã hóa.
2. **Toàn vẹn trên đường truyền (integrity):** thay đổi trái phép đối với dữ liệu được TLS bảo vệ sẽ bị phát hiện, thay vì được chấp nhận như thông điệp hợp lệ.
3. **Xác thực đầu kết nối (authentication):** client thông thường kiểm tra chứng chỉ và danh tính máy chủ mà mình đang kết nối; với **mTLS**, máy chủ cũng xác thực danh tính client ở lớp TLS.

Ba thuộc tính này cực kỳ quan trọng nhưng **không đồng nghĩa với việc toàn bộ hệ thống hoặc toàn bộ hành trình dữ liệu đã an toàn**. HTTPS bảo vệ thông tin trong phạm vi các đầu cuối của kết nối TLS. Khi thông tin đã đến máy chủ, gateway hoặc một proxy kết thúc TLS, dữ liệu được giải mã để bên đó có thể xử lý. Các biện pháp khác phải bảo vệ quyền truy cập, xử lý nghiệp vụ, dữ liệu lưu trữ và các kết nối tiếp theo.

Trong mô-đun thiết kế API như hợp đồng giao tiếp giữa các hệ thống, cần xác định rõ **bên nào là đầu cuối TLS, dữ liệu nào được bảo vệ, ai có thể đọc sau khi giải mã và giới hạn trách nhiệm của HTTPS nằm ở đâu**. Đó là thông tin nền tảng để lựa chọn cách xác thực, phân quyền, ghi log, lưu trữ, kiểm soát hiệu năng và vận hành dịch vụ.

## 2. HTTPS nằm ở đâu trong cấu trúc trao đổi HTTP?

HTTP mô tả request, response, phương thức, URI, header, mã trạng thái và ngữ nghĩa trao đổi. TLS bảo vệ kênh truyền mà các thông điệp đó đi qua. Trong mô hình phổ biến với HTTP/1.1 hoặc HTTP/2, HTTPS thường dùng TLS chạy trên TCP. Với **HTTP/3**, TLS 1.3 được tích hợp vào **QUIC** (thường dùng UDP), thay vì đặt TLS record layer truyền thống trực tiếp trên TCP.

```mermaid
flowchart LR
    C["Ứng dụng gọi API"] -->|Thiết lập kết nối được xác thực| T["TLS / QUIC có TLS 1.3"]
    T -->|HTTP được bảo vệ trên kết nối| S["Máy chủ HTTPS"]
    S -->|Giải mã để xử lý| A["Ứng dụng API"]
    A -->|HTTP response| S
    S -->|Dữ liệu phản hồi được mã hóa| T
    T --> C
```

Sơ đồ cho thấy hai việc cần phân biệt: **HTTP quyết định điều gì được trao đổi**; **TLS bảo vệ đường truyền giữa những đầu kết nối đã xác định**. TLS không tự định nghĩa một trường JSON có nghĩa gì, không biết user nào được xem đơn hàng và không quyết định `409 Conflict` có ý nghĩa nghiệp vụ ra sao.

### 2.1. HTTP và HTTPS nhìn từ một request

Hai request có thể có cùng nội dung HTTP:

```http
POST /v1/shipments HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "orderId": "ORD-5831",
  "recipient": {
    "name": "Nguyen A",
    "deliveryAddress": "12 Duong Minh Hoa, TP. Ho Chi Minh"
  }
}
```

Nếu truy cập địa chỉ `http://shipping.example.test/v1/shipments` qua một kết nối HTTP không bảo vệ, nội dung HTTP nói trên có thể bị quan sát trên đường truyền. Nếu dùng `https://shipping.example.test/v1/shipments` và TLS được xác minh đúng, nội dung HTTP được bảo vệ trong kết nối TLS **đến đầu cuối TLS tương ứng**.

Ở mức ứng dụng, bên gọi vẫn có nghĩa vụ gửi đúng schema, mang token hợp lệ, được phân quyền tạo đơn giao và xử lý phản hồi. HTTPS **không tự biến request sai hợp đồng thành request đúng**.

### 2.2. Cổng, địa chỉ và giao thức

URL `https://` yêu cầu client thực hiện trao đổi qua HTTPS. Cổng mặc định thường là **443**, còn HTTP không mã hóa thường sử dụng cổng **80**; thực tế có thể cấu hình cổng khác. **Số cổng không chứng minh một kết nối đã dùng TLS**: dịch vụ trên cổng 443 phải thực sự thực hiện giao thức TLS phù hợp và được client xác minh.

Không nên suy ra “đã ở mạng nội bộ” hoặc “đã mở qua VPN” thì HTTPS không cần thiết. TLS giải quyết một phần rủi ro khác với phân đoạn mạng và VPN; nhiều hệ thống dùng cả các cơ chế này.

## 3. TLS tạo kênh bảo vệ như thế nào?

Khi client kết nối bằng HTTPS, quá trình thiết lập kênh bảo vệ diễn ra trước khi ứng dụng có thể trao đổi phần lớn nội dung HTTP một cách an toàn. Trong mô hình cơ bản:

1. **Client liên hệ máy chủ** và đề xuất các thông số giao thức được hỗ trợ, ví dụ phiên bản TLS và nhóm thuật toán.
2. **Máy chủ gửi thông tin xác thực**, thông thường là chuỗi chứng chỉ X.509 chứng minh quyền sử dụng tên miền dự kiến, cùng những thông tin phục vụ bắt tay.
3. **Client xác minh máy chủ**, gồm danh tính hostname, chuỗi tin cậy, thời hạn và các yêu cầu kiểm tra khác do triển khai, chính sách quyết định. Nếu không đạt, kết nối phải bị từ chối.
4. **Hai phía thiết lập khóa phiên**, trong TLS hiện đại thường thông qua trao đổi khóa tạm thời và cơ chế xác thực bắt tay.
5. **Dữ liệu ứng dụng được bảo vệ** bằng khóa phiên và cơ chế mã hóa có xác thực, giúp giữ bí mật và phát hiện thay đổi trái phép.

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as TLS Server
    C->>S: ClientHello (tham số, key share...)
    S-->>C: ServerHello và thông tin bắt tay
    S-->>C: Chứng chỉ + bằng chứng sở hữu khóa
    Note over C: Kiểm tra hostname, chuỗi tin cậy, chính sách TLS
    C-->>S: Hoàn tất bắt tay được bảo vệ
    C->>S: HTTP request qua kênh đã bảo vệ
    S-->>C: HTTP response qua kênh đã bảo vệ
```

Sơ đồ mô tả **luồng khái niệm của một bắt tay TLS hiện đại**, không phải đầy đủ mọi bản tin của TLS 1.2, TLS 1.3 hay QUIC. Chi tiết về thời điểm mã hóa từng bản tin, tiếp tục phiên và xác thực client tùy phiên bản/giao thức.

### 3.1. Vai trò của chứng chỉ số

Chứng chỉ máy chủ thường chứa khóa công khai, tên miền được chứng nhận và thông tin về tổ chức cấp chứng chỉ (CA). Client kiểm tra tính hợp lệ của chuỗi chứng chỉ tới một gốc tin cậy phù hợp và xác minh **hostname** muốn truy cập có nằm trong các danh tính của chứng chỉ.

Ví dụ, client gọi `https://shipping.example.test` phải xác minh chứng chỉ phù hợp với `shipping.example.test`. Chứng chỉ hợp lệ cho một tên miền khác **không đủ** để xác thực endpoint này. Việc client kiểm tra cũng có thể bao gồm chính sách về thời hạn, thuật toán, mục đích sử dụng, thu hồi chứng chỉ hoặc những ràng buộc khác.

**Có chứng chỉ hợp lệ không chứng minh mọi nội dung của API là đúng sự thật hoặc doanh nghiệp đứng sau là đáng tin cho mọi mục đích.** Chứng chỉ giúp xác minh đầu kết nối theo mô hình tin cậy đã thiết lập; các quyết định về sử dụng dịch vụ, hợp đồng kinh doanh và phân quyền nghiệp vụ phải được đánh giá riêng.

Một sai lầm nguy hiểm là đặt client ở chế độ bỏ qua kiểm tra chứng chỉ, bỏ qua hostname hoặc chấp nhận mọi chứng chỉ vì môi trường kiểm thử gặp lỗi TLS. Cách này **loại bỏ một phần bảo đảm quan trọng của HTTPS** và có thể khiến client kết nối nhầm máy chủ do kẻ tấn công kiểm soát.

### 3.2. Khóa công khai và khóa phiên làm việc khác nhau

Ở TLS hiện đại, chứng chỉ và khóa riêng tương ứng giúp **xác thực máy chủ** trong quá trình bắt tay. Sau đó dữ liệu HTTP thường được mã hóa bằng **khóa đối xứng của phiên**, hiệu quả hơn cho truyền dữ liệu lớn. Không nên hiểu máy chủ dùng khóa công khai trong chứng chỉ để “mã hóa từng byte JSON”.

Những bộ thuật toán hiện đại sử dụng trao đổi khóa tạm thời, tạo đặc tính **forward secrecy** khi cấu hình đúng: việc khóa dài hạn của máy chủ bị lộ về sau không tự động cho phép giải mã tất cả phiên đã ghi lại trước đó. Đây không phải lời cam kết rằng dữ liệu đã lưu ở máy chủ, log hoặc bộ nhớ của client sẽ không bị lộ.

### 3.3. TLS bảo vệ cả hướng request lẫn response

TLS bảo vệ các dữ liệu ứng dụng trao đổi giữa hai đầu kết nối đã được xác thực theo cơ chế của phiên. Nghĩa là body chứa địa chỉ được bảo vệ khi gửi đến server, và body response chứa mã vận đơn cũng được bảo vệ trên đường quay lại. Không cần triển khai một cơ chế riêng chỉ để “mã hóa response HTTP” trên cùng kết nối HTTPS; nhưng nếu ứng dụng yêu cầu bảo vệ dữ liệu **qua nhiều miền trung gian**, có thể cần thiết kế thêm ở lớp ứng dụng.

## 4. Chính xác những thông tin nào được mã hóa?

Trong một kết nối HTTPS đã thiết lập, các thành phần HTTP như **method, path, query string, header HTTP (gồm `Authorization`, `Cookie`, `Host` khi có) và body** đều được truyền như dữ liệu ứng dụng được TLS bảo vệ. Tuy nhiên, không phải mọi thông tin mạng hoặc metadata phục vụ thiết lập kết nối đều được che.

| Thông tin | Trên đường truyền HTTPS | Giới hạn cần nhớ |
| --- | --- | --- |
| Method: `GET`, `POST`, ... | Được bảo vệ trong nội dung HTTP | Đầu cuối TLS có thể đọc và ghi log |
| URL path: `/v1/orders/ORD-5831` | Được bảo vệ trong HTTP | Browser history, server log, proxy đã giải mã có thể lưu |
| Query: `?customerId=...` | Được bảo vệ trên kết nối TLS | Có thể lộ qua lịch sử truy cập, log hoặc cơ chế chia sẻ URL khác |
| Header `Authorization` | Được bảo vệ khi đang truyền trên kết nối TLS | Token vẫn có thể lộ tại client, gateway, log hoặc sau khi giải mã |
| Header `Cookie` và body JSON | Được bảo vệ trong nội dung HTTP | Endpoint nhận sẽ xử lý dữ liệu đã giải mã |
| Tên miền máy chủ | Có thể xuất hiện trong DNS, TLS SNI hoặc metadata khác | **Không mặc định được giấu**; ECH hoặc DNS mã hóa chỉ bảo vệ một số trường hợp nếu được hỗ trợ/cấu hình |
| Địa chỉ IP đích/nguồn | Cần cho định tuyến; thường quan sát được trên mạng | HTTPS không ẩn IP của các đầu kết nối mạng |
| Thời gian, số lượng, kích thước gói | Có thể quan sát một phần | Phân tích lưu lượng vẫn có thể suy ra đặc điểm sử dụng |
| Dữ liệu ở máy chủ sau khi giải mã | Không thuộc phạm vi bảo vệ của kết nối TLS đó | Cần phân quyền, kiểm soát lưu trữ/log và bảo vệ kết nối kế tiếp |

### 4.1. Path và query được mã hóa, nhưng vẫn không nên chứa bí mật

Ví dụ:

```text
https://api.example.test/v1/reset-password?token=secret-value
```

Token trong URL không bị “hiển thị công khai trên dây mạng” chỉ vì nó là query string khi dùng HTTPS hợp lệ. Tuy nhiên, URL có thể bị lưu trong lịch sử trình duyệt, log truy cập, hệ thống phân tích, ảnh chụp màn hình, bản sao link hoặc thông tin tham chiếu trong những điều kiện nhất định. Vì vậy, **không đưa access token hay bí mật sử dụng dài hạn vào path/query** chỉ vì HTTPS có mã hóa.

Khi API dùng bearer token, cách phổ biến là truyền qua `Authorization: Bearer <token>` và bảo vệ cách tạo, lưu, thu hồi token. HTTPS bảo vệ token **đang truyền trên kênh**, còn quản lý vòng đời token là trách nhiệm riêng.

### 4.2. HTTP header có được mã hóa không?

Trong HTTPS, **header HTTP** cũng nằm trong nội dung được TLS bảo vệ. Điều dễ gây nhầm là **header HTTP** khác các trường **bắt tay TLS**, thông tin **DNS**, **IP** và metadata giao vận. Server Name Indication (SNI) trong các thiết lập TLS thông thường có thể cho biết tên miền đích trước khi nội dung HTTP được gửi. **Encrypted ClientHello (ECH)** có thể giúp bảo vệ một phần thông tin ClientHello khi cả hạ tầng và client hỗ trợ, nhưng không có nghĩa kết nối HTTPS bất kỳ đều tự động che mọi metadata.

### 4.3. HTTPS không phải công cụ giấu danh tính truy cập

Một nhà quan sát mạng có thể vẫn biết một thiết bị đang liên lạc với một địa chỉ IP, thời điểm và lưu lượng dữ liệu ước lượng. Dữ liệu DNS có thể bị quan sát nếu dùng phương thức phân giải không mã hóa. Vì vậy, không nên quảng bá API chỉ dùng HTTPS như một kênh “ẩn hoàn toàn điểm đến” hoặc bảo vệ quyền riêng tư toàn diện.

## 5. Ranh giới quan trọng nhất: TLS kết thúc ở đâu?

Nhiều hệ thống không để client kết nối TLS trực tiếp tới ứng dụng nghiệp vụ cuối cùng. Kết nối thường đi qua CDN, reverse proxy, load balancer hoặc API gateway. Những thành phần này có thể **kết thúc TLS (TLS termination)**: xác minh/giải mã dữ liệu để định tuyến, áp dụng chính sách hoặc ghi nhận chỉ số, sau đó tạo **một kết nối khác** đến dịch vụ bên trong.

```mermaid
flowchart LR
    C["Ứng dụng đối tác"] -->|"HTTPS: TLS #1"| G["API Gateway<br/>kết thúc TLS #1"]
    G -->|"HTTPS: TLS #2"| S["Shipment Service<br/>kết thúc TLS #2"]
    S -->|"Kết nối DB được bảo vệ riêng"| D[("Cơ sở dữ liệu")]
    Note["Gateway có thể đọc HTTP đã giải mã để kiểm tra token, định tuyến, log"]
    G -.-> Note
```

Ở kiến trúc trên, đây là **hai kết nối TLS độc lập**. TLS #1 bảo vệ dữ liệu giữa client và gateway. TLS #2 bảo vệ dữ liệu giữa gateway và dịch vụ. Gateway là một đầu cuối tin cậy cần được đưa vào mô hình rủi ro; nó **có khả năng nhìn thấy nội dung HTTP** khi giải mã. Dịch vụ có thể tiếp tục cần kiểm tra quyền trên từng đơn/kiện hàng vì gateway không nhất thiết có đủ ngữ cảnh nghiệp vụ.

### 5.1. Mã hóa chặng đầu không bảo vệ tự động chặng tiếp theo

Nếu gateway nhận HTTPS từ bên ngoài nhưng gọi backend bằng HTTP thuần trên mạng nội bộ, HTTPS phía ngoài **không tự bảo vệ** dữ liệu trên chặng gateway → backend. Trong những trường hợp cụ thể, tổ chức có thể chấp nhận thiết kế riêng theo mô hình đe dọa, nhưng phải **nhận diện ranh giới và đánh giá rủi ro rõ ràng** thay vì nói cả luồng “đã dùng HTTPS” một cách chung chung.

Nếu gateway chuyển request qua HTTPS tới backend, cần xác minh danh tính backend và cấu hình TLS đúng cho chặng đó. “Re-encryption” bảo vệ đường truyền mới, nhưng gateway vẫn có thể nhìn được dữ liệu tại điểm chuyển tiếp; nó **không tạo mã hóa đầu cuối từ client đến ứng dụng cuối**.

### 5.2. TLS giữa ứng dụng và cơ sở dữ liệu

HTTPS chỉ mô tả HTTP qua TLS. Kết nối từ ứng dụng tới cơ sở dữ liệu, queue hoặc một giao thức khác có thể dùng TLS theo cách tương ứng của giao thức đó, nhưng **không gọi mọi kết nối mã hóa là HTTPS**. Nếu dịch vụ đã giải mã nội dung HTTP rồi ghi vào cơ sở dữ liệu, cần thiết kế riêng cho quyền DB, mã hóa dữ liệu khi lưu, sao lưu và quản lý khóa.

### 5.3. Ai có thể xem dữ liệu tại gateway?

Vì gateway có thể nhìn thấy header, query và body đã giải mã, người quản trị cấu hình gateway, hệ thống log hoặc công cụ giám sát có thể tiếp cận dữ liệu nếu các quyền và chính sách không đủ chặt. Những kiểm soát cần cân nhắc là: phân quyền cấu hình, không ghi token thô, che trường nhạy cảm, giới hạn lưu log, bảo vệ log và kiểm toán quyền truy cập.

Khi bên cung cấp dùng CDN hoặc gateway của bên thứ ba, phạm vi chia sẻ và trách nhiệm quản lý dữ liệu của thành phần trung gian là một phần quan trọng khi xác định hợp đồng tích hợp.

## 6. HTTPS bảo vệ điều gì và không bảo vệ điều gì?

| Rủi ro hoặc yêu cầu | HTTPS/TLS giúp gì? | Cần làm thêm |
| --- | --- | --- |
| Kẻ quan sát mạng đọc body chứa địa chỉ giao hàng | Bảo vệ bí mật dữ liệu giữa hai đầu TLS khi kết nối hợp lệ | Bảo vệ endpoint và các chặng tiếp theo |
| Kẻ trung gian sửa HTTP request khi truyền | TLS có cơ chế toàn vẹn giúp phát hiện thay đổi trái phép | Kiểm tra schema, ngữ nghĩa và quyền tại server |
| Client kết nối nhầm máy chủ giả mạo | Xác minh chứng chỉ/hostname giúp phát hiện | Bảo vệ CA trust, cấu hình và không bỏ xác minh TLS |
| User A đọc đơn hàng của user B | **Không giải quyết** | Xác thực ứng dụng/người dùng và phân quyền theo tài nguyên |
| API nhận `quantity` âm hoặc JSON sai | **Không giải quyết** | Validation cấu trúc và nghiệp vụ |
| Server ghi nguyên token hoặc dữ liệu cá nhân vào log | **Không giải quyết** | Kiểm soát logging và dữ liệu lưu trữ |
| Server hoặc client bị chiếm quyền | Không ngăn bên đã kiểm soát endpoint đọc dữ liệu tại endpoint | Bảo vệ hệ điều hành, ứng dụng, bí mật, quyền và quan sát |
| Client gặp timeout sau lệnh tạo thanh toán | Không chứng minh lệnh chưa chạy | Idempotency, truy vấn trạng thái, quy tắc retry |
| Đối tác gửi dữ liệu nghiệp vụ sai nhưng kết nối HTTPS hợp lệ | Không chứng minh dữ liệu đúng | Kiểm chứng nguồn dữ liệu, quyền, trạng thái và bất biến nghiệp vụ |
| API chậm, trả 503 hoặc quá tải | HTTPS không bảo đảm SLA hay khả năng sẵn sàng | Timeout, rate limit, monitoring, capacity và thiết kế phục hồi |

### 6.1. Xác thực server khác xác thực người dùng

Với HTTPS phổ biến, **client xác minh danh tính server** thông qua TLS và chứng chỉ. Điều đó không nói server đã biết người đang gọi API là ai. API vẫn thường cần access token, cookie phiên hoặc cơ chế xác thực phù hợp. Sau khi xác thực, server còn cần phân quyền theo **đối tượng và thao tác**.

Ví dụ: token hợp lệ có scope `orders:read` vẫn chưa đủ để đọc `/v1/orders/ORD-5831` nếu đơn thuộc người khác. Đây là lỗi **phân quyền cấp tài nguyên**; TLS vẫn có thể hoạt động hoàn toàn đúng trong khi API tiết lộ dữ liệu trái phép.

### 6.2. HTTPS không bảo đảm tính đúng đắn nghiệp vụ

Nếu client gửi `amount: 100000` nhưng bên gọi hiểu đơn vị là VND còn bên nhận hiểu là xu, TLS chỉ bảo đảm những byte đó không bị thay đổi trái phép trên đường truyền. Hợp đồng API phải xác định loại tiền, đơn vị, quy tắc tính và thông điệp lỗi. Mã hóa không sửa được **sự khác biệt ngữ nghĩa** giữa hai hệ thống.

### 6.3. HTTPS không giải quyết phát lại yêu cầu nghiệp vụ

Một kết nối HTTPS được thiết lập đúng không làm cho `POST /payments` mặc nhiên idempotent. Client có thể gửi lại do timeout, hoặc một bên có quyền có thể phát hành hai request riêng biệt có cùng nội dung. Nếu thao tác có tác dụng phụ, hợp đồng cần cơ chế **idempotency key**, kiểm tra trạng thái hoặc chống trùng theo nghiệp vụ. Với TLS 1.3, các trường hợp dùng **0-RTT early data** cũng có cân nhắc riêng về khả năng phát lại; không nên cho phép các thao tác ghi không an toàn được xử lý ở 0-RTT khi chưa có thiết kế kiểm soát phù hợp.

## 7. mTLS bổ sung gì trong tích hợp giữa các hệ thống?

**Mutual TLS (mTLS)** là mô hình TLS hai chiều, trong đó **máy chủ cũng yêu cầu và xác minh chứng chỉ của client** theo chính sách tin cậy. Nó thường hữu ích cho giao tiếp dịch vụ–dịch vụ hoặc tích hợp đối tác cần định danh workload/ứng dụng ở lớp kết nối.

```mermaid
sequenceDiagram
    participant C as Ứng dụng đối tác
    participant S as API Gateway
    C->>S: Bắt tay TLS
    S-->>C: Chứng chỉ máy chủ
    Note over C: Xác minh danh tính gateway
    S->>C: Yêu cầu chứng chỉ client
    C-->>S: Chứng chỉ và chứng minh sở hữu khóa
    Note over S: Xác minh danh tính ứng dụng đối tác
    C->>S: HTTP request trên kết nối mTLS
    S-->>C: HTTP response được bảo vệ
```

Đây là mô hình minh họa; trình tự và vị trí bản tin cụ thể phụ thuộc phiên bản TLS và cấu hình.

| Câu hỏi | TLS một chiều phổ biến | mTLS |
| --- | --- | --- |
| Client xác minh server? | Có, khi triển khai đúng | Có |
| Server xác minh chứng chỉ client ở lớp TLS? | Thường không bắt buộc | Có |
| Có thể phân biệt ứng dụng đối tác theo danh tính chứng chỉ? | Không tự động | Có, khi mapping chứng chỉ/danh tính được thiết kế |
| Tự cho phép đọc mọi đơn của đối tác? | Không | **Không** |
| Có thay thế access token và phân quyền nghiệp vụ? | Không | Không mặc nhiên; có thể kết hợp tùy thiết kế |

Chứng chỉ client xác minh một **danh tính kết nối hoặc workload**, nhưng server vẫn phải quyết định chứng chỉ đó có được phép gọi thao tác nào, đọc kiện hàng nào và trong thời hạn nào. Quản lý mTLS còn đòi hỏi quy trình cấp, luân chuyển, thu hồi chứng chỉ và xử lý sự cố khi danh tính bị lộ.

Nếu mTLS chỉ được thiết lập giữa client và gateway, backend cần được truyền thông tin danh tính đã kiểm chứng qua một **kênh nội bộ đáng tin và được bảo vệ**. Không nên tin bất kỳ header `X-Client-Identity` nào do client bên ngoài tự gửi; gateway phải có cơ chế loại bỏ/ghi đè và backend phải xác minh nguồn tin cậy.

## 8. Những lỗi cấu hình làm suy yếu HTTPS

### 8.1. Chuyển hướng từ HTTP sang HTTPS không thay thế việc gọi HTTPS trực tiếp

Một website có thể trả redirect từ `http://...` sang `https://...`. Tuy nhiên, lần kết nối HTTP ban đầu không được TLS bảo vệ; kẻ kiểm soát mạng có thể can thiệp vào đoạn trước khi redirect trong một số mô hình tấn công. Với API, client nên **cấu hình URL `https://` ngay từ đầu** và không gửi bí mật vào địa chỉ HTTP.

**HSTS (HTTP Strict Transport Security)** giúp các user agent có hỗ trợ ghi nhớ chính sách chỉ dùng HTTPS cho hostname sau khi nhận được HSTS hợp lệ qua HTTPS; danh sách preload có thể bổ sung bảo vệ trước lần truy cập đầu nếu domain tham gia. HSTS là biện pháp hữu ích cho trình duyệt nhưng không nên mặc định mọi HTTP client trong tích hợp server–server đều có hành vi HSTS giống trình duyệt.

### 8.2. Chấp nhận chứng chỉ không hợp lệ

Một lời gọi thất bại vì chứng chỉ hết hạn, sai hostname hoặc không được tin cậy phải được xem là lỗi xác minh danh tính cần điều tra. Không đặt tùy chọn kiểu “ignore TLS errors” hoặc tắt hostname verification trong client sản xuất. Hãy kiểm tra chain, SAN/hostname, thời gian hệ thống, trust store, chứng chỉ trung gian và cách dịch vụ được triển khai.

### 8.3. Trộn nội dung hoặc chuyển dữ liệu ra endpoint khác

Một trang HTTPS gọi tài nguyên qua HTTP có thể bị trình duyệt chặn như **mixed content**, hoặc tạo rủi ro khi phần dữ liệu không được bảo vệ. Với API gọi nhiều dịch vụ, chỉ cấu hình HTTPS cho điểm vào ngoài cùng là chưa đủ: phải xác định từng chặng và nơi kết thúc TLS.

### 8.4. Cấu hình phiên bản và thuật toán lỗi thời

Việc dùng TLS với cấu hình lỗi thời hoặc chứng chỉ, khóa yếu có thể làm giảm khả năng bảo vệ. Nên ưu tiên các phiên bản và bộ thuật toán được chính sách an toàn hiện hành của tổ chức cho phép, kiểm soát quản lý khóa, vòng đời chứng chỉ và tương thích client. **Không đổi cấu hình bảo mật để hỗ trợ một client cũ theo cách hạ thấp an toàn cho toàn bộ hệ thống** mà chưa đánh giá rủi ro, phạm vi và phương án nâng cấp.

## 9. Thiết kế hợp đồng API khi có HTTPS

Một API được công bố là “sử dụng HTTPS” cần có những ràng buộc cụ thể để bên tiêu thụ tích hợp đúng. Ví dụ cho API tạo giao hàng:

| Nội dung trong hợp đồng | Quy tắc minh họa |
| --- | --- |
| Địa chỉ công bố | `https://shipping.example.test/v1/shipments` |
| Vận chuyển | Chỉ hỗ trợ HTTPS; từ chối kênh không bảo vệ theo chính sách |
| Danh tính server | Chứng chỉ phải hợp lệ với hostname mà client truy cập |
| Xác thực ứng dụng | Bearer token với audience/scope phù hợp; nếu áp dụng mTLS phải mô tả thêm danh tính client |
| Phân quyền | Token chỉ được tạo giao hàng thuộc phạm vi của ứng dụng đối tác |
| Dữ liệu trao đổi | Request và response JSON theo schema, có quy tắc đối với trường cá nhân |
| Dữ liệu nhạy cảm | Không ghi token thô; giới hạn trường trong log, thời hạn lưu và bên được xem |
| Proxy/gateway | Chỉ rõ thành phần xử lý dữ liệu đã giải mã và bảo vệ các chặng nội bộ cần thiết |
| Retry | Quy tắc timeout và idempotency để không tạo giao hàng trùng khi mất phản hồi |
| Tính tương thích | Có kế hoạch khi thay yêu cầu TLS, chứng chỉ client hoặc chính sách xác thực |

### 9.1. Request và response minh họa

```http
POST /v1/shipments HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token>
Idempotency-Key: shipment-ORD-5831
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "recipient": {
    "name": "Nguyen A",
    "deliveryAddress": "12 Duong Minh Hoa, TP. Ho Chi Minh"
  }
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/shipments/SHP-9027
Cache-Control: no-store

{
  "shipmentId": "SHP-9027",
  "status": "CREATED"
}
```

Các thông điệp được minh họa ở **dạng đã giải mã để đọc hiểu**; trên đường truyền HTTPS, nội dung HTTP của chúng được bảo vệ theo kết nối TLS. Trong một ứng dụng thực, request sẽ gắn với URL `https://` tại client, và những giá trị cá nhân, định dạng JSON, mã lỗi, quyền và giới hạn phải theo hợp đồng cụ thể.

`Cache-Control: no-store` yêu cầu các cache tuân thủ HTTP không lưu phản hồi; nó **không bảo đảm** dịch vụ nhận hoặc ứng dụng đối tác không lưu dữ liệu sau khi xử lý. Nếu cần giới hạn thời hạn lưu hoặc xóa, phải có chính sách dữ liệu và kiểm soát riêng.

### 9.2. Thay đổi yêu cầu TLS có thể ảnh hưởng client

Khi nâng mức TLS tối thiểu, thay chuỗi chứng chỉ, chuyển sang mTLS hoặc thay chính sách xác thực, một số client cũ có thể không kết nối được. Đây là **thay đổi khả năng tương thích ở tầng kết nối và bảo mật**, dù URI, schema JSON và ý nghĩa nghiệp vụ vẫn giữ nguyên.

Chủ sở hữu API, đội cung cấp và đội tiêu thụ cần phối hợp thông báo, kiểm thử môi trường tích hợp, đánh giá tác động và thời hạn chuyển đổi. Không nên để lỗi bắt tay TLS chỉ được phát hiện khi triển khai sản xuất.

## 10. Kiểm tra bảo vệ HTTPS theo những ranh giới có thể quan sát

Trong một bài kiểm thử tích hợp, hãy đặt câu hỏi theo từng lớp:

| Bài kiểm tra | Kỳ vọng | Loại rủi ro phát hiện |
| --- | --- | --- |
| Client truy cập hostname với chứng chỉ đúng | Bắt tay TLS và xác minh danh tính thành công | Sai cấu hình endpoint/chứng chỉ |
| Client gặp chứng chỉ sai hostname hoặc không tin cậy | Kết nối bị từ chối, có lỗi TLS rõ ràng | Bỏ qua kiểm tra danh tính |
| Client gọi HTTP không bảo vệ tới API chỉ cho phép HTTPS | Không gửi dữ liệu nhạy cảm; server từ chối hoặc xử lý theo chính sách | Kênh không bảo vệ |
| Gateway → backend qua kết nối riêng | Chặng này được đánh giá và bảo vệ đúng chính sách | Lỗ hổng giữa các đầu TLS |
| Token hợp lệ nhưng đọc đơn thuộc người khác | Bị từ chối theo quyền trên tài nguyên | Ngộ nhận HTTPS thay cho phân quyền |
| Gateway nhận request chứa token | Log không ghi token thô; quyền xem log được giới hạn | Rò rỉ sau giải mã |
| Gửi lại `POST` sau timeout | Không tạo tác dụng phụ trùng nếu hợp đồng có idempotency | Ngộ nhận TLS đảm bảo exactly-once |
| Kiểm tra thay đổi tối thiểu phiên bản TLS | Client được thông báo và thử kết nối trước phát hành | Gián đoạn khả năng tương thích |

Ví dụ kiểm tra tên miền và chứng chỉ trên một môi trường được cấp phép:

```bash
curl -v https://shipping.example.test/health
```

`-v` giúp quan sát một số thông tin về kết nối và TLS trong công cụ, tùy phiên bản và thư viện TLS. Lệnh chỉ mang tính minh họa với domain giả định; không có nghĩa một endpoint `/health` nhất định đang tồn tại. Đừng dùng tùy chọn bỏ xác minh chứng chỉ để làm cho kiểm thử “đạt”. Hãy kiểm tra cấu hình proxy và chính sách xác thực nếu kết quả không như mong đợi.

### 10.1. Dùng sơ đồ ranh giới khi review kiến trúc

Với mỗi đường đi của dữ liệu, vẽ các điểm sau:

1. **Nguồn dữ liệu và người gọi:** ai gửi request, mang thông tin nhạy cảm nào?
2. **Điểm bắt đầu và kết thúc TLS:** client kết nối với gateway hay service?
3. **Các thành phần được xem dữ liệu đã giải mã:** CDN, gateway, proxy, API service và log liên quan.
4. **Những chặng tiếp theo:** gateway → backend, backend → queue, backend → DB có dùng cơ chế bảo vệ nào?
5. **Quyền và thời hạn giữ dữ liệu:** hệ thống nào có quyền đọc/sửa, lưu bao lâu, thu hồi thế nào?
6. **Khi thất bại:** lỗi bắt tay TLS, mất response, retry và việc truy vết xảy ra ở chặng nào?

Bản đồ này giúp người thiết kế nói chính xác “dữ liệu được bảo vệ trên những kết nối nào”, thay cho câu chung chung “hệ thống có HTTPS nên an toàn”.

## 11. Tình huống tự kiểm tra

**Tình huống A.** Client gửi bearer token trong header `Authorization` qua HTTPS. Một người chỉ quan sát đường truyền ngoài mạng công ty có đọc trực tiếp token trong nội dung HTTP được không? **Không, nếu kết nối TLS được thiết lập và xác minh đúng và người quan sát không kiểm soát đầu cuối TLS.** Nhưng gateway kết thúc TLS, ứng dụng nhận và những nơi log dữ liệu đã giải mã vẫn có thể tiếp cận token nếu cấu hình không phù hợp.

**Tình huống B.** API gateway nhận HTTPS từ đối tác, sau đó gọi backend bằng HTTP thuần. Có thể nói toàn bộ hành trình đã mã hóa không? **Không.** Đoạn đối tác → gateway được TLS bảo vệ; đoạn gateway → backend là một ranh giới khác cần đánh giá và bảo vệ riêng.

**Tình huống C.** Đối tác có chứng chỉ client mTLS hợp lệ, nhưng cố đọc kiện hàng do một đối tác khác phụ trách. Có được cho phép không? **Không chỉ vì mTLS thành công.** Dịch vụ cần kiểm tra quyền trên chính kiện hàng và loại thao tác.

**Tình huống D.** Đưa `access_token` vào query string của URL HTTPS có hoàn toàn an toàn không? **Không.** Query được mã hóa trên đường truyền TLS, nhưng URL vẫn có thể xuất hiện tại log, lịch sử truy cập hoặc nơi khác. Cần dùng kênh truyền và quy tắc quản lý credential phù hợp.

**Tình huống E.** Client nhận timeout sau khi gửi `POST /payments` qua HTTPS. HTTPS có chứng minh tiền chưa bị trừ không? **Không.** TLS bảo vệ đường truyền; trạng thái nghiệp vụ sau timeout chưa rõ. Phải tra cứu kết quả hoặc dùng cơ chế idempotency đã công bố.

**Tình huống F.** Một dịch vụ đổi từ TLS một chiều sang bắt buộc mTLS mà không thông báo client. JSON và endpoint giữ nguyên, vậy hợp đồng không bị ảnh hưởng? **Không đúng.** Client chưa có chứng chỉ phù hợp sẽ không kết nối được; đây là thay đổi yêu cầu giao tiếp có tác động tương thích cần quản lý.

HTTPS là nền tảng của API tích hợp hiện đại vì giúp **bảo vệ nội dung HTTP trên đường truyền và xác minh đầu kết nối theo cơ chế TLS**. Nhưng phạm vi bảo vệ luôn có điểm bắt đầu và kết thúc: DNS/IP và một số metadata có thể lộ; gateway hoặc máy chủ nhận sẽ đọc nội dung đã giải mã; dữ liệu lưu trữ, quyền truy cập, ngữ nghĩa nghiệp vụ, khả năng retry và hiệu năng cần các kiểm soát riêng. Thiết kế API tốt phải thể hiện rõ những ranh giới này trong hợp đồng giữa các bên để vừa bảo vệ dữ liệu vừa vận hành tích hợp đáng tin cậy.
