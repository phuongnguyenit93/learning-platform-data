# HTTP/1.1, HTTP/2 và HTTP/3 ở mức khái niệm truyền tải

Khi một ứng dụng gọi API, lập trình viên thường nhìn thấy `GET /orders/123`, `200 OK` và một body JSON. Tuy nhiên, cách các byte được gửi qua mạng ảnh hưởng trực tiếp đến độ trễ, khả năng phục hồi sau mất gói và số lượng yêu cầu có thể xử lý đồng thời. HTTP/1.1, HTTP/2 và HTTP/3 cùng phục vụ giao tiếp HTTP nhưng tổ chức việc truyền tải khác nhau.

Bài học thuộc chương **Nền tảng HTTP và cấu trúc thông điệp** của module `INTEGRATION_API_FUNDAMENTALS`. Trong bối cảnh thiết kế API như hợp đồng giao tiếp giữa các hệ thống, mục tiêu ở đây là hiểu **sự khác biệt về kết nối, đóng gói thông điệp, ghép kênh và xử lý lỗi mạng**, từ đó biết cân nhắc bảo mật, độ tin cậy, hiệu năng và tính tương thích khi triển khai API. Bài tập trung vào **mức khái niệm truyền tải**; không yêu cầu tự cài đặt TCP, QUIC hay bộ giải mã HTTP frame.

Sau bài này, bạn có thể:

- Diễn giải đường đi của một HTTP request qua HTTP/1.1, HTTP/2 hoặc HTTP/3.
- Phân biệt **ngữ nghĩa HTTP** với cách **mã hóa và truyền tải thông điệp**.
- Giải thích ghép kênh (multiplexing), head-of-line blocking, TCP và QUIC ở mức ứng dụng.
- Biết vì sao HTTP/2 hay HTTP/3 **không mặc nhiên** làm API nhanh hơn trong mọi môi trường.
- Đặt câu hỏi đúng khi cấu hình HTTPS, gateway, proxy, load balancer và đo hiệu năng.

## 1. Điều không thay đổi: hợp đồng HTTP dành cho ứng dụng

Dù kết nối phía dưới chạy HTTP/1.1, HTTP/2 hay HTTP/3, phía ứng dụng vẫn quan tâm tới những khái niệm chung:

| Thành phần hợp đồng | Ví dụ | Ý nghĩa |
|---|---|---|
| **Phương thức (method)** | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` | Client muốn đọc, tạo hoặc tác động thế nào |
| **Đích (target/resource)** | `/v1/orders/ord_2048` | Tài nguyên hoặc khả năng công bố của API |
| **Header** | `Accept`, `Content-Type`, `Authorization`, `ETag` | Metadata và điều kiện giao tiếp |
| **Status code** | `200`, `201`, `400`, `404`, `409`, `503` | Kết quả xử lý HTTP mà client cần hiểu |
| **Nội dung thông điệp** | JSON, XML, PDF, Protobuf | Dữ liệu ứng dụng trao đổi |
| **Ngữ nghĩa thao tác** | `GET` an toàn, `PUT` idempotent khi được triển khai đúng | Hành vi HTTP mà client, cache và proxy dựa vào |

Ví dụ giao tiếp ở mức khái niệm:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord_2048","status":"confirmed"}
```

Đây là cách trình bày dễ đọc theo **cú pháp HTTP/1.1**. Khi cùng yêu cầu đi qua HTTP/2 hoặc HTTP/3, các ý nghĩa như “đọc đơn hàng”, “chấp nhận JSON” và “trả 200” vẫn như vậy; **biểu diễn trên dây không còn là các dòng văn bản giống ví dụ**.

**Đừng nhầm phiên bản HTTP với phiên bản API:** `/v1/orders` là phiên bản hợp đồng do nhà cung cấp chọn; `HTTP/2` là phiên bản giao thức truyền tải. Chuyển từ HTTP/1.1 lên HTTP/2 không có nghĩa phải đổi URI từ `/v1` sang `/v2`.

## 2. Bức tranh kết nối của ba phiên bản

```mermaid
flowchart TB
  subgraph H1["HTTP/1.1"]
    A1["HTTP messages dạng văn bản"] --> A2["TCP: luồng byte có thứ tự"]
    A2 --> A3["IP"]
  end
  subgraph H2["HTTP/2"]
    B1["Binary frames + streams + HPACK"] --> B2["TCP: luồng byte có thứ tự"]
    B2 --> B3["IP"]
  end
  subgraph H3["HTTP/3"]
    C1["HTTP/3 frames + streams + QPACK"] --> C2["QUIC + TLS 1.3"]
    C2 --> C3["UDP"]
    C3 --> C4["IP"]
  end
```

Bảng so sánh ở mức truyền tải:

| Tiêu chí | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Nền tảng truyền tải phổ biến | **TCP** | **TCP** | **QUIC trên UDP** |
| Cách mã hóa giao thức HTTP | Dòng bắt đầu + header dạng văn bản, body | **Frame nhị phân**; chia thành stream | **Frame HTTP/3 trên QUIC stream** |
| Nhiều yêu cầu trên một kết nối | Kết nối giữ lâu; pipelining có hạn chế, thường không dùng | **Ghép kênh nhiều stream đồng thời** | **Nhiều QUIC stream độc lập ở mức truyền tải** |
| Nén header | Không có cơ chế nén header tích hợp tương tự | **HPACK** | **QPACK** |
| Mất gói trên một kết nối | TCP có thể chặn dữ liệu đến sau của cùng luồng | TCP mất gói có thể trì hoãn **mọi stream** trên kết nối đó | Mất gói của một stream thường không chặn dữ liệu đã nhận đủ của các stream khác |
| Bảo mật trên mạng Internet | Thường dùng TLS qua HTTPS | Thường dùng TLS qua HTTPS; vẫn có `h2c` ở môi trường cho phép | TLS 1.3 tích hợp trong QUIC |
| Khả năng phổ biến | Rất rộng | Rộng | Phụ thuộc hỗ trợ ở client, mạng trung gian và server |

Điểm quan trọng: **HTTP/2 và HTTP/3 không thay thế quy tắc nghiệp vụ của API**; chúng thay đổi cách cùng những yêu cầu/phản hồi được chuyển qua mạng. Cần đánh giá riêng thiết kế API, định dạng payload, xác thực, cache và xử lý lỗi.

## 3. HTTP/1.1: thông điệp dễ đọc trên luồng TCP

HTTP/1.1 định dạng thông điệp bằng một **start-line**, nhiều **header field**, một dòng trống và phần thân nếu có. Tên header và giá trị có ngữ nghĩa riêng; `Host` là trường bắt buộc đối với request HTTP/1.1 thông thường.

Ví dụ request tạo đơn:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Length: 41

{"items":[{"sku":"SKU-51","quantity":2}]}
```

Ở đây, `Content-Length: 41` tương ứng với **41 byte UTF-8 của body JSON gồm toàn ký tự ASCII** trong ví dụ. Với body thực tế, giá trị này phải bằng đúng số byte của phần thân (không đơn thuần là số ký tự nếu có Unicode). Khi độ dài chưa biết trước, HTTP/1.1 còn hỗ trợ cơ chế **chunked transfer coding**.

HTTP/1.1 sử dụng **TCP**: TCP cung cấp luồng byte tin cậy, theo thứ tự. Mọi byte gửi trên một kết nối được nhận theo thứ tự của luồng; khi một đoạn dữ liệu bị mất, TCP phải khôi phục để tiếp tục bàn giao byte đến sau một cách có thứ tự.

### Kết nối lâu dài và giới hạn xử lý song song

HTTP/1.1 **hỗ trợ giữ kết nối để tái sử dụng** (persistent connection) theo mặc định, trừ khi có tín hiệu đóng hoặc điều kiện khác. Điều này giúp tránh mở TCP/TLS mới cho từng request.

Tuy nhiên, trên **một kết nối HTTP/1.1**, việc xử lý nhiều request đồng thời bị hạn chế. HTTP/1.1 có cơ chế **pipelining**, cho phép gửi nhiều request trước khi nhận response tương ứng, nhưng các response phải duy trì thứ tự và việc triển khai pipelining gặp nhiều khó khăn trong thực tế nên thường không được dùng rộng rãi. Để xử lý đồng thời, client thường sử dụng **nhiều kết nối TCP** khi thích hợp.

Ví dụ khái niệm khi dùng một kết nối theo trình tự:

```text
Client:  GET /products/1  ------------>
Server:                    <------------  200 response A
Client:  GET /products/2  ------------>
Server:                    <------------  200 response B
```

Không nên hiểu sơ đồ này là mọi HTTP/1.1 client buộc phải đợi tuyệt đối giữa hai request: pipelining và nhiều kết nối vẫn tồn tại. Sơ đồ chỉ nhấn mạnh rằng HTTP/1.1 **không có cơ chế ghép kênh nhiều stream độc lập trên cùng một kết nối** như HTTP/2.

### Khi HTTP/1.1 vẫn phù hợp

- Hệ thống trung gian hoặc đối tác chỉ hỗ trợ HTTP/1.1.
- API có lưu lượng thấp, ít request đồng thời, kết nối thường được tái sử dụng.
- Hạ tầng cũ và công cụ vận hành đã ổn định; lợi ích nâng cấp chưa rõ.
- Cần đường fallback tương thích khi client không dùng được HTTP/2/3.

HTTP/1.1 không đồng nghĩa “API cũ và không an toàn”: **HTTPS trên HTTP/1.1** vẫn có thể bảo vệ dữ liệu bằng TLS hiện đại khi cấu hình đúng.

## 4. HTTP/2: frame nhị phân và ghép kênh trên TCP

HTTP/2 giữ ngữ nghĩa HTTP nhưng thay cách mã hóa. Thay vì gửi thông điệp theo các dòng văn bản HTTP/1.1, hai đầu kết nối trao đổi **frame nhị phân**. Các frame được gán vào **stream**, cho phép nhiều request/response cùng diễn ra trên **một kết nối TCP**.

Khái niệm chính:

- **Connection:** kết nối TCP nền tảng dùng chung.
- **Stream:** luồng logic độc lập của một trao đổi HTTP (request/response) trong connection.
- **Frame:** đơn vị giao thức HTTP/2, chẳng hạn HEADERS, DATA, SETTINGS; các frame của nhiều stream có thể được xen kẽ.
- **HPACK:** cơ chế nén header giúp tránh gửi lặp nhiều dữ liệu header giống nhau qua các request.
- **Flow control:** kiểm soát lượng DATA mà peer có thể nhận ở mức stream/connection để tránh bên gửi làm bên nhận quá tải.
- **Concurrency limits:** hai phía thương lượng hoặc áp dụng giới hạn số stream hoạt động; ghép kênh không có nghĩa vô hạn request.

Ví dụ ba request trên cùng kết nối:

```text
Kết nối TCP dùng chung
  Stream 1: HEADERS(GET /products/1) ---- DATA(response 1) ---- ...
  Stream 3: HEADERS(GET /products/2) -- DATA(response 2) --------
  Stream 5: HEADERS(GET /products/3) ------ DATA(response 3) --
Các frame có thể xen kẽ theo thời gian trên cùng kết nối TCP.
```

Hãy xem đây là mô hình khái niệm, **không phải sơ đồ thứ tự frame/ID bắt buộc**. Điểm khác biệt với HTTP/1.1 là server có thể gửi frame của response 2 xen giữa các frame của response 1 mà client vẫn biết mỗi frame thuộc trao đổi nào.

### HTTP/2 có còn start-line văn bản không?

Không. Trong HTTP/2, method, scheme, authority, path và status được biểu diễn bằng **pseudo-header fields** như `:method`, `:scheme`, `:authority`, `:path` và `:status`. Ví dụ cách công cụ debug có thể diễn giải:

```text
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/orders/ord_2048
accept     application/json
```

Các dòng trên là **bản hiển thị dễ đọc từ bộ giải mã**, không phải văn bản nguyên dạng trên dây. Tương tự, status `200` nằm trong pseudo-header `:status` của response, không có start-line `HTTP/2 200 OK` ở dạng truyền tải.

### HTTP/2 giải quyết được điều gì?

Khi một trang hoặc client cần nhiều tài nguyên trên cùng một origin, ghép kênh giúp tránh phải dành một kết nối riêng cho từng request. Nén header thường giảm chi phí của các header lặp, chẳng hạn cookie hoặc thông tin đàm phán nội dung. Việc chia frame và stream hỗ trợ điều phối giao tiếp đồng thời linh hoạt hơn.

Tuy vậy:

- Cùng kết nối TCP vẫn có giới hạn băng thông, cửa sổ tắc nghẽn, bộ nhớ và tài nguyên server.
- TCP **bàn giao một luồng byte theo thứ tự**; một gói mất có thể làm gián đoạn tiến độ của **nhiều HTTP/2 stream** cùng dùng kết nối.
- Thứ tự ưu tiên stream có các cơ chế và khác biệt triển khai; **không được mặc định** server, proxy và client thực hiện mọi mức ưu tiên như mong đợi.
- HTTP/2 từng định nghĩa **server push**, nhưng hỗ trợ ở các client hiện đại hạn chế; không nên mặc định đưa server push vào thiết kế API mới.

## 5. Head-of-line blocking: vấn đề nằm ở tầng nào?

**Head-of-line (HOL) blocking** là hiện tượng dữ liệu hoặc công việc đứng đầu một hàng chờ làm trì hoãn dữ liệu phía sau. Cần phân biệt hai tầng để không hiểu sai ưu điểm của HTTP/2 và HTTP/3.

### 5.1. Hạn chế thứ tự phản hồi ở HTTP/1.1

Khi dùng pipelining trên một kết nối HTTP/1.1, response được gửi **theo thứ tự request**. Nếu response đầu tiên rất lâu mới hoàn thành, những response sau có thể bị chặn dù xử lý xong. Đây là ví dụ về rào cản thứ tự ở mức HTTP/1.1.

### 5.2. HOL ở TCP khi HTTP/2 ghép kênh

HTTP/2 có thể xen kẽ frame của nhiều stream, nên không còn buộc toàn bộ response thứ nhất hoàn tất rồi mới gửi response thứ hai. Nhưng **bên dưới vẫn là một luồng byte TCP duy nhất**. Nếu một đoạn TCP bị mất, TCP không thể bàn giao những byte đến sau cho tầng HTTP/2 cho đến khi phục hồi đoạn bị thiếu, dù các byte đó thuộc stream khác.

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Một TCP connection
    participant S as Server HTTP/2
    C->>S: Stream A: GET /large-report
    C->>S: Stream B: GET /small-status
    S-->>T: DATA A + DATA B xen kẽ
    Note over T: Mất một đoạn TCP chứa byte trước
    T--xC: Byte của nhiều stream phải chờ khôi phục
    Note over C,S: TCP retransmit đoạn thiếu
    T-->>C: Tiếp tục bàn giao dữ liệu theo thứ tự
```

Sơ đồ giản lược để nói về tầng truyền tải, không đại diện cho một packet capture cụ thể. Cần lưu ý sự chặn có thể xảy ra **dù server đã gửi một phần dữ liệu của các stream khác**.

### 5.3. HTTP/3 giảm HOL giữa các stream nhờ QUIC

QUIC cung cấp nhiều stream với cơ chế sắp xếp dữ liệu **theo từng stream**. Khi một packet bị mất chứa dữ liệu của stream A, stream A phải chờ phần còn thiếu; **dữ liệu đã nhận đủ của stream B có thể tiếp tục được bàn giao** mà không nhất thiết chờ A. Điều này giảm một nguồn HOL rất quan trọng khi ghép kênh.

Nhưng HTTP/3 **không loại bỏ mọi sự chờ đợi**. Nếu ứng dụng bắt buộc phải nhận kết quả của A mới xử lý B, phụ thuộc nghiệp vụ vẫn tồn tại. Các stream còn chia sẻ băng thông, congestion control và giới hạn tài nguyên kết nối; header compression và tầng ứng dụng cũng có thể phát sinh chờ theo cơ chế riêng.

## 6. HTTP/3: HTTP trên QUIC thay vì TCP

HTTP/3 dùng **QUIC**, một giao thức truyền tải chạy **trên UDP** và tích hợp cơ chế bảo mật của **TLS 1.3**. UDP ở đây chỉ là lớp nền chuyển datagram; **QUIC tự cung cấp tính tin cậy, thứ tự theo stream, kiểm soát tắc nghẽn và nhiều stream**, nên “HTTP/3 dùng UDP” **không có nghĩa ứng dụng tự chấp nhận mất gói giống gửi UDP thô**.

Trong HTTP/3:

- **HTTP/3 stream và frame** biểu diễn các trao đổi HTTP.
- **QUIC stream** giúp dữ liệu của các stream có thứ tự độc lập ở tầng truyền tải.
- **QPACK** nén header, được thiết kế cho đặc tính nhiều stream và khả năng mất/đến lệch thứ tự của QUIC.
- **TLS 1.3** là một phần của quá trình bắt tay QUIC, không phải tùy chọn TLS gắn ngoài như HTTPS trên TCP.
- **Connection ID** có thể giúp giữ logic kết nối qua thay đổi đường mạng, tùy cơ chế migration và chính sách của triển khai.

### Vì sao chạy trên UDP?

Nếu xây trên TCP, lớp giao thức phía trên vẫn bị ràng buộc bởi luồng byte theo thứ tự chung. QUIC sử dụng UDP làm phương tiện để tự quản lý các packet, stream và phục hồi mất mát theo cách đáp ứng nhu cầu ghép kênh hiện đại.

**Không được suy ra** HTTP/3 có thể bỏ qua firewall hoặc tối ưu hóa mọi đường mạng: UDP có thể bị hạn chế; proxy, load balancer và công cụ quan sát có thể hỗ trợ HTTP/3 ở mức khác nhau. Client cần khả năng fallback sang HTTP/2 hoặc HTTP/1.1 khi môi trường không cho phép.

### Bắt tay, khôi phục và 0-RTT

QUIC kết hợp thiết lập truyền tải và quá trình TLS 1.3, trong một số điều kiện có thể giảm chi phí bắt tay so với việc thiết lập nhiều tầng trên TCP. QUIC hỗ trợ **0-RTT early data** khi tiếp tục một kết nối đủ điều kiện, nhưng **không phải mọi request hay mọi lần kết nối đều dùng được 0-RTT**.

Dữ liệu 0-RTT có rủi ro bị phát lại (replay); server phải có chính sách phù hợp, đặc biệt với thao tác có tác dụng thay đổi trạng thái như đặt hàng, thanh toán hay chuyển tiền. Nếu không có khả năng bảo vệ phù hợp, không nên xử lý những thao tác này dưới dạng early data. Trong hệ thống HTTP có thể dùng phản hồi `425 Too Early` khi cần yêu cầu client gửi lại trong điều kiện an toàn.

### Khả năng đổi mạng

Kết nối QUIC có thể dùng **connection ID** để hỗ trợ migration, chẳng hạn khi thiết bị chuyển từ Wi‑Fi sang mạng di động. Tuy nhiên việc giữ kết nối thành công phụ thuộc client, server, đường mạng và cấu hình; không nên hứa rằng HTTP/3 sẽ khiến người dùng không bao giờ mất kết nối.

## 7. Ví dụ: ba phiên bản cùng một API nhưng cách gửi khác nhau

Giả sử ứng dụng cần đọc trạng thái của ba đơn hàng:

```http
GET /v1/orders/ord_1001
GET /v1/orders/ord_1002
GET /v1/orders/ord_1003
```

Đây là ba **tương tác nghiệp vụ độc lập**. Cách truyền tải có thể là:

| Phiên bản | Cách truyền tải minh họa | Hệ quả tiềm năng |
|---|---|---|
| HTTP/1.1 | Sử dụng nhiều kết nối TCP hoặc trao đổi tuần tự trên kết nối giữ lâu | Nhiều kết nối có thể tăng chi phí bắt tay/tài nguyên; thứ tự response bị ràng buộc nếu pipelining |
| HTTP/2 | Ba stream trên cùng một kết nối TCP; frame được xen kẽ | Giảm nhu cầu nhiều kết nối, nhưng có thể chịu TCP HOL khi mất gói |
| HTTP/3 | Ba QUIC stream trên một kết nối QUIC | Khi mất packet của một stream, stream khác có thể vẫn tiến triển độc lập |

Dù giao thức nào, nếu hệ thống đơn hàng trả chậm do truy vấn database, phần chậm **không tự biến mất** chỉ nhờ chuyển sang HTTP/3. Tối ưu SQL, cache, index, phân trang, kiểm soát N+1 query và giảm fan-out tới dependency có thể quan trọng hơn nâng phiên bản HTTP.

### Ví dụ payload giữ nguyên

Giả sử cả ba phiên bản đều trả body sau:

```json
{
  "id": "ord_1001",
  "status": "shipped",
  "updatedAt": "2026-11-20T08:30:00Z"
}
```

Đây vẫn là JSON theo hợp đồng schema. **“HTTP/2 dùng binary framing” không biến body JSON thành Protobuf**. Nếu muốn đổi format ứng dụng, đó là quyết định khác, liên quan `Content-Type`, client, schema và khả năng tương thích.

## 8. Khởi tạo và thương lượng phiên bản HTTP

Trong triển khai HTTPS hiện đại, client và server thường thương lượng giao thức được hỗ trợ; ứng dụng gọi API thường **không trực tiếp chọn phiên bản bằng URI**.

### HTTP/1.1 và HTTP/2 trên TLS

Trong quá trình bắt tay TLS, **ALPN** (Application-Layer Protocol Negotiation) cho phép hai phía thống nhất một giao thức như `http/1.1` hoặc `h2`. Nếu cả hai hỗ trợ HTTP/2 và cấu hình cho phép, họ có thể chọn `h2`; nếu không, HTTP/1.1 có thể là lựa chọn tương thích.

HTTP/2 cũng có chế độ cleartext `h2c` cho môi trường cho phép, nhưng **HTTP/2 qua TLS** phổ biến hơn trong truy cập web và API công khai.

### HTTP/3 và cách client khám phá

HTTP/3 sử dụng QUIC trên UDP (thường UDP cổng 443 cho dịch vụ HTTPS). Một server có thể **quảng bá hỗ trợ HTTP/3 qua `Alt-Svc`** trong phản hồi của kết nối HTTP hiện có; một số môi trường cũng dùng bản ghi DNS HTTPS để phát hiện khả năng và cấu hình dịch vụ. Client sẽ thử HTTP/3 nếu được hỗ trợ và chính sách/đường mạng cho phép, đồng thời có thể dùng phiên bản khác khi QUIC không khả dụng.

```mermaid
flowchart TD
  A["Client gọi https://api.example.test"] --> B{"Client và server có<br/>thương lượng HTTP/2?"}
  B -->|Có| C["HTTPS qua HTTP/2 (TCP + TLS)"]
  B -->|Không| D["HTTPS qua HTTP/1.1 (TCP + TLS)"]
  C --> E["Phát hiện/ghi nhận khả năng HTTP/3<br/>qua Alt-Svc hoặc cơ chế khác"]
  D --> E
  E --> F{"Client, mạng và server<br/>đều hỗ trợ QUIC?"}
  F -->|Có| G["Có thể thiết lập HTTP/3<br/>qua QUIC/UDP + TLS 1.3"]
  F -->|Không| H["Dùng HTTP/2 hoặc HTTP/1.1<br/>được hỗ trợ"]
```

Sơ đồ minh họa **một con đường khám phá thường gặp**, không phải các bước bắt buộc cho mọi client. HTTP/3 cũng có thể được phát hiện qua cơ chế khác, và việc fallback/“happy eyeballs” diễn ra theo chiến lược của từng client.

### Một hệ thống có thể dùng nhiều phiên bản trên các chặng

```text
Mobile browser -- HTTP/3 --> CDN / reverse proxy
CDN             -- HTTP/2 --> API gateway
API gateway     -- HTTP/1.1 --> service nội bộ
```

Khi proxy **kết thúc kết nối HTTP và tạo kết nối mới**, phiên bản giao thức có thể khác ở mỗi chặng. Vì vậy nói “hệ thống đã dùng HTTP/3” chỉ đúng cho chặng được kiểm tra. Cần theo dõi rõ **client → CDN → gateway → upstream** nếu mục tiêu là cải thiện độ trễ hay xử lý lỗi.

## 9. Khi nào HTTP/2 hoặc HTTP/3 có thể đem lại lợi ích?

Lợi ích của phiên bản mới phụ thuộc workload.

### Nhiều request nhỏ và kết nối phải chia sẻ

Ứng dụng tải nhiều tài nguyên hoặc gọi nhiều API nhỏ có thể hưởng lợi từ HTTP/2 nhờ ghép kênh và nén header; giảm overhead khi client không phải mở nhiều TCP connection như một số chiến lược HTTP/1.1.

### Mạng có RTT cao hoặc packet loss

Trên đường truyền mất gói, HTTP/3 có thể giảm ảnh hưởng HOL giữa các stream, và QUIC có một số lợi thế về thiết lập/khôi phục kết nối. Nhưng kết quả phụ thuộc **tỷ lệ mất gói, RTT, kích thước payload, số stream, congestion control, client và hạ tầng**. Không thể khẳng định HTTP/3 chắc chắn nhanh hơn trên mọi mạng.

### Một request có body lớn

Nếu ứng dụng chỉ tải một file lớn, lợi thế “nhiều stream độc lập” có thể ít rõ rệt hơn so với workload nhiều request song song. Tốc độ lúc này chịu ảnh hưởng của băng thông, congestion control, disk I/O, CPU, ứng dụng và caching. HTTP/2/3 không tự làm file 1 GB nhỏ lại.

### API bị chậm ở backend

Nếu request mất 800 ms trong database và chỉ vài chục ms trên mạng, đổi HTTP/1.1 lên HTTP/3 có thể cải thiện ít so với sửa truy vấn, cache hoặc giảm số lần gọi service. Luôn tách **network time** và **server processing time** trước khi quyết định.

### Header compression và CPU

HPACK/QPACK có thể giảm số byte header, đặc biệt với nhiều request lặp. Ngược lại, việc quản lý stream, nén/giải nén và mã hóa cũng dùng CPU/bộ nhớ. Cần đo **chi phí tài nguyên trên server, proxy và client**, không chỉ số byte truyền.

## 10. Tương thích giữa REST, gRPC và các cơ chế thời gian thực

Giao thức HTTP phiên bản mới là cơ sở truyền tải, **không phải phong cách API thay thế toàn bộ các API khác**.

| Công nghệ/kiểu API | Mối quan hệ với phiên bản HTTP |
|---|---|
| **REST-oriented HTTP API** | Thường dùng ngữ nghĩa method, URI, status, header trên HTTP/1.1, HTTP/2 hoặc HTTP/3; hợp đồng tài nguyên không cần thay chỉ vì phiên bản |
| **GraphQL qua HTTP** | Request/response GraphQL có thể được vận chuyển trên các phiên bản HTTP phù hợp; schema GraphQL là tầng khác |
| **gRPC truyền thống** | Thường dựa trên đặc điểm HTTP/2 và Protobuf; muốn dùng môi trường khác cần kiểm tra hỗ trợ client, server và proxy cụ thể |
| **Server-Sent Events (SSE)** | Là dạng stream response với `text/event-stream`; có thể chạy trên HTTP nếu chuỗi hạ tầng hỗ trợ streaming đúng |
| **WebSocket** | Phổ biến với HTTP/1.1 Upgrade; các phiên bản mới có cơ chế thiết lập riêng, phụ thuộc hỗ trợ thực tế |
| **Webhook** | Là lời gọi HTTP từ hệ thống cung cấp sang endpoint consumer; phiên bản HTTP không tự quyết định retry, chữ ký hoặc delivery |
| **Tệp nhị phân/JSON** | Có thể là body trên các phiên bản HTTP; định dạng dữ liệu phải được công bố bằng media type và schema riêng |

Không nên lập luận “REST = HTTP/1.1”, “gRPC = HTTP/3” hoặc “đã dùng HTTP/2 thì tự có streaming ứng dụng”. Tất cả cần một **hợp đồng ứng dụng** định nghĩa cách xử lý dữ liệu, trạng thái, lỗi và tương thích.

## 11. Bảo mật và tính đúng đắn khi đổi phiên bản

Việc nâng giao thức không thay thế các biện pháp bảo vệ API.

**TLS và xác thực:** HTTP/1.1 và HTTP/2 cần được cấu hình HTTPS đúng; HTTP/3 tích hợp TLS 1.3 qua QUIC. Các phiên bản vẫn cần kiểm tra token, ủy quyền theo tài nguyên, CORS khi thích hợp, rate limit và bảo vệ dữ liệu nhạy cảm.

**Nhất quán trong parser và proxy:** HTTP/1.1 dùng quy tắc phân định độ dài body và các header như `Content-Length`/`Transfer-Encoding`. Cách xử lý không thống nhất giữa gateway và backend có thể gây **request smuggling** hoặc sai ranh giới request. Khi proxy chuyển từ HTTP/2/3 xuống HTTP/1.1, phải bảo đảm chuẩn hóa và kiểm tra header/độ dài nhất quán.

**Giới hạn tài nguyên:** HTTP/2 có nhiều stream đồng thời; không đặt giới hạn có thể dẫn tới tiêu thụ CPU, bộ nhớ hoặc các kiểu từ chối dịch vụ lợi dụng việc tạo/hủy stream. HTTP/3 cũng cần giới hạn kết nối, stream, bộ nhớ, tốc độ và chống lạm dụng. Khả năng ghép kênh là tính năng, không phải giấy phép xử lý vô hạn.

**QUIC và early data:** bảo vệ chống amplification và xác nhận đường đi thuộc cơ chế giao thức/triển khai; cần cấu hình server/quản lý UDP đúng cách. Không chấp nhận 0-RTT tùy tiện cho thao tác có tác dụng phụ vì nguy cơ replay.

**Header và dữ liệu riêng tư:** HPACK/QPACK giảm kích thước header trên đường truyền **không phải mã hóa**. Việc giữ bí mật phụ thuộc TLS, quyền truy cập, logging an toàn và chính sách hệ thống. Không ghi raw token vào log hay trace dù chạy HTTP phiên bản nào.

**Hợp đồng lỗi:** timeout mạng, mất kết nối hoặc stream reset không đồng nghĩa nghiệp vụ chưa thực hiện. Với request gây tác dụng phụ như tạo đơn, cần idempotency key hoặc cơ chế tra cứu kết quả. Đổi HTTP version không giải quyết lỗi “đã commit nhưng response thất lạc”.

## 12. Những điểm hay nhầm về phiên bản HTTP

| Phát biểu | Đánh giá đúng |
|---|---|
| “HTTP/2 mã hóa dữ liệu JSON thành nhị phân nên phải đổi schema.” | Sai. **Frame giao thức** là nhị phân; body JSON vẫn là JSON. |
| “HTTP/3 dùng UDP nên dữ liệu không tin cậy.” | Sai. QUIC xây cơ chế truyền tin cậy và có thứ tự theo stream trên UDP. |
| “HTTP/2 dùng nhiều stream nên không bị HOL.” | Chưa đúng. Giảm rào cản thứ tự response nhưng vẫn chịu **TCP HOL** khi mất gói. |
| “HTTP/3 loại bỏ mọi HOL.” | Sai. Giảm HOL **giữa QUIC stream**; vẫn có chờ trong cùng stream và do ứng dụng. |
| “Nâng lên HTTP/3 sẽ làm truy vấn DB nhanh hơn.” | Sai. Đổi transport không chữa bottleneck trong backend. |
| “Server hỗ trợ HTTP/3 thì mọi client sẽ dùng được.” | Sai. Client, mạng UDP, CDN/proxy và chính sách cần hỗ trợ; phải có fallback. |
| “Một endpoint dùng phiên bản HTTP/2 tức là API v2.” | Sai. Phiên bản HTTP và phiên bản hợp đồng API là hai quyết định khác nhau. |
| “HTTP/3 an toàn nên không cần kiểm tra quyền.” | Sai. TLS bảo vệ giao tiếp; phân quyền nghiệp vụ vẫn phải thực thi. |
| “Hễ timeout thì POST chắc chắn chưa thành công.” | Sai. Trạng thái xử lý có thể không xác định từ phía client; cần idempotency/tra cứu. |

## 13. Cách đo và chọn phiên bản cho hệ thống tích hợp

Một quá trình đánh giá có thể thực hiện theo thứ tự sau:

1. **Xác định mục tiêu:** giảm p95 của API từ bao nhiêu tới bao nhiêu, nâng số request/giây hay giảm lỗi trên mạng di động?
2. **Xác định đường đi thật:** client → CDN → load balancer → gateway → service; protocol của từng chặng là gì?
3. **Chọn workload đại diện:** nhiều GET nhỏ song song, một POST có body lớn, tải file, kết nối tái sử dụng, mạng mất gói hoặc RTT cao.
4. **Giữ điều kiện so sánh nhất quán:** cùng payload, cơ chế xác thực, mức tải, cache policy, TLS, cấu hình compression và ngân sách server.
5. **Đo ở phía client và server:** p50/p95/p99 latency, throughput, error/reset, TLS/QUIC handshake, số connection, CPU, memory và mức dùng băng thông.
6. **Thử môi trường lỗi:** UDP bị chặn, mất packet, đảo mạng Wi‑Fi/di động, proxy không hỗ trợ stream dài, gateway fallback.
7. **Đánh giá vận hành:** công cụ debug packet/trace, log protocol version, khả năng cấu hình certificate, proxy và chi phí phát triển.

Kết quả cần được diễn giải đúng. Nếu HTTP/3 giảm p95 ở mạng di động nhưng tăng CPU tại edge, phải đối chiếu mục tiêu trải nghiệm người dùng và chi phí vận hành. Nếu HTTP/2 đáp ứng SLO và hạ tầng HTTP/3 chưa đủ ổn định, không cần đổi chỉ vì phiên bản cao hơn.

### Ví dụ bảng kết quả cần thu thập

| Nhóm số đo | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| p95 latency cho 20 GET song song | Đo thực tế | Đo thực tế | Đo thực tế |
| p95 latency khi có packet loss | Đo thực tế | Đo thực tế | Đo thực tế |
| Thời gian thiết lập kết nối đầu tiên | Đo thực tế | Đo thực tế | Đo thực tế |
| Số connection và stream đồng thời | Ghi nhận | Ghi nhận | Ghi nhận |
| CPU/memory tại gateway | Ghi nhận | Ghi nhận | Ghi nhận |
| Tỷ lệ lỗi hoặc fallback | Ghi nhận | Ghi nhận | Ghi nhận |

Không điền các con số giả định thành “benchmark”. Muốn kết luận, cần đo đúng tải và môi trường của hệ thống mình.

## 14. Tình huống áp dụng

### Tình huống A: API sản phẩm với nhiều GET nhỏ

Một trang danh mục gọi 30 API/asset nhỏ từ cùng origin. HTTP/2 có thể đem lại lợi ích ghép kênh và nén header. Kiểm tra hệ thống đã dùng connection reuse và cache thích hợp chưa; nếu dùng HTTP/1.1, các kết nối song song có thể làm tăng overhead. HTTP/3 đáng thử thêm khi client thường đi qua mạng di động có loss/RTT đáng kể.

### Tình huống B: tải file báo cáo 2 GB

Sự khác biệt giữa phiên bản HTTP có thể không quan trọng bằng hỗ trợ `Range`, streaming, resume, ổn định băng thông, kiểm soát timeout và hiệu năng đọc file. Cả ba phiên bản đều cần thiết kế đúng `Content-Type`, kiểm tra quyền và quản lý khả năng tải lại.

### Tình huống C: di động chuyển từ Wi‑Fi sang 4G

QUIC có cơ chế connection ID/migration có thể cải thiện tiếp tục kết nối trong một số điều kiện. Nhưng API vẫn phải hỗ trợ retry an toàn, trạng thái tải và idempotency; người dùng có thể offline lâu hoặc migration thất bại.

### Tình huống D: CDN nhận HTTP/3, backend chỉ HTTP/1.1

Điều này không nhất thiết là lỗi. CDN có thể dùng HTTP/3 tới client và HTTP/1.1 upstream. Khi chẩn đoán chậm, cần đo từng chặng; đừng gắn lợi ích h3 ở biên với lời hứa rằng mọi chặng đều ghép kênh.

### Tình huống E: gRPC nội bộ qua gateway

gRPC thường cần khả năng HTTP/2 end-to-end hoặc gateway chuyển đổi phù hợp. Không được giả định một proxy chỉ hỗ trợ HTTP/1.1 có thể chuyển tiếp mọi gRPC streaming mà không cấu hình hoặc chuyển đổi chuyên biệt.

## 15. Bài tập tự kiểm tra

Hãy chọn câu trả lời rồi giải thích bằng tầng truyền tải và hợp đồng ứng dụng.

**Câu 1.** Cùng một request trả JSON, điều gì phải thay khi client chuyển từ HTTP/1.1 sang HTTP/2?
A. API buộc phải đổi URI sang `/v2`.
B. Body phải đổi sang Protobuf.
C. Cách biểu diễn giao thức trên mạng thay đổi, còn ngữ nghĩa GET/status/header và schema JSON có thể giữ nguyên.

**Câu 2.** Trong HTTP/2, khi một TCP segment bị mất, điều gì có thể xảy ra?
A. Chỉ stream chứa packet đó bị ảnh hưởng, mọi stream khác chắc chắn tiếp tục.
B. Dữ liệu của nhiều stream có thể bị trì hoãn vì TCP cần phục hồi byte bị thiếu.
C. Server luôn hủy toàn bộ giao dịch nghiệp vụ.

**Câu 3.** HTTP/3 cải thiện tình huống nào rõ nhất về mặt thiết kế truyền tải?
A. Giảm HOL giữa nhiều stream khi một stream bị mất gói.
B. Tự sửa SQL chậm.
C. Bỏ qua xác thực và phân quyền.

**Câu 4.** Server có thể phục vụ HTTP/3 nhưng client liên tục sử dụng HTTP/2. Điều nào nên kiểm tra?
A. Chỉ phiên bản JSON.
B. Khả năng hỗ trợ của client, discovery, UDP/QUIC trên đường mạng và cấu hình proxy.
C. Đổi toàn bộ endpoint từ GET sang POST.

**Câu 5.** Client POST tạo đơn qua HTTP/3 gặp mất kết nối và timeout. Có nên gửi lại ngay không?
A. Có, QUIC bảo đảm server chưa nhận.
B. Không thể suy ra server chưa xử lý; cần retry an toàn bằng idempotency hoặc tra cứu kết quả.
C. Không, vì HTTP/3 cấm retry.

### Đáp án

1. **C.** Ngữ nghĩa API độc lập với wire framing; không phải nâng HTTP thì nâng phiên bản hợp đồng.
2. **B.** HTTP/2 multiplex trên một TCP byte stream; mất đoạn TCP có thể chặn bàn giao byte của nhiều stream.
3. **A.** QUIC có thứ tự dữ liệu theo stream nên giảm chặn giữa stream, nhưng không làm biến mất bottleneck nghiệp vụ.
4. **B.** HTTP/3 cần QUIC/UDP, client và hạ tầng hỗ trợ; fallback có thể là hành vi dự kiến.
5. **B.** Vấn đề kết quả không xác định sau timeout tồn tại ở mọi phiên bản; cần thiết kế retry phù hợp với tác động nghiệp vụ.

## 16. Checklist khi thiết kế và triển khai API

- [ ] Phân biệt **phiên bản HTTP** và **phiên bản hợp đồng API**.
- [ ] Biết mỗi chặng client/CDN/gateway/backend đang dùng HTTP/1.1, HTTP/2 hay HTTP/3.
- [ ] Hiểu rằng HTTP/2 có **frame nhị phân, stream ghép kênh trên TCP** và giới hạn HOL của TCP.
- [ ] Hiểu rằng HTTP/3 dùng **QUIC trên UDP với TLS 1.3**, giảm HOL giữa các QUIC stream.
- [ ] API vẫn định nghĩa đúng method, URI, status, header, Content-Type, schema và lỗi.
- [ ] Đã kiểm tra negotiation, khả năng hỗ trợ của proxy và fallback khi UDP/QUIC không dùng được.
- [ ] Có cấu hình TLS, auth, rate limit, parser và giới hạn stream/connection an toàn.
- [ ] Đã đo latency đầu cuối, packet loss, resource usage và bottleneck backend bằng tải đại diện.
- [ ] Retry/idempotency xử lý đúng khi kết nối hoặc response bị mất.
- [ ] Không dựa vào server push, migration hoặc 0-RTT như bảo đảm có ở mọi client/mạng.

Điểm cần ghi nhớ là **HTTP/1.1, HTTP/2 và HTTP/3 giữ một nền ngữ nghĩa HTTP chung nhưng khác cách vận chuyển thông điệp**: HTTP/1.1 gửi thông điệp qua TCP, HTTP/2 dùng stream và frame ghép kênh trên TCP, còn HTTP/3 dùng các stream của QUIC trên UDP để cải thiện một số tình huống mất gói và kết nối. Chọn phiên bản dựa trên **client, đường truyền, proxy, khả năng vận hành và số đo thực tế**, đồng thời giữ hợp đồng API rõ ràng và tương thích với các bên tích hợp.
