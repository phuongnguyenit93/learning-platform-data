# HEAD và việc truy xuất metadata mà không lấy response body

## 1. Vì sao API cần HEAD khi đã có GET?

Trong hệ thống tích hợp, đôi khi một ứng dụng chỉ cần biết **tài nguyên có tồn tại, đã thay đổi hay chưa, thuộc loại dữ liệu nào hoặc lớn bao nhiêu** trước khi quyết định tải nội dung. Nếu tệp PDF có kích thước vài trăm MB, việc gọi GET để lấy toàn bộ tệp chỉ nhằm xem kích thước sẽ tốn băng thông và kéo dài thời gian phản hồi.

HTTP định nghĩa phương thức **HEAD** để yêu cầu thông tin về biểu diễn của tài nguyên tương tự GET, nhưng **máy chủ không gửi phần nội dung phản hồi (response body)**. Phương thức này giúp hai hệ thống thỏa thuận bước kiểm tra metadata trước bước lấy dữ liệu, đồng thời giữ nguyên ý nghĩa của URL tài nguyên.

Ví dụ, dịch vụ quản lý tài liệu cung cấp báo cáo PDF đã sẵn sàng. Khách muốn xem kích thước, loại nội dung và phiên bản trước khi tải:

```http
HEAD /v1/reports/report_204/file HTTP/1.1
Host: api.example.test
Accept: application/pdf
Authorization: Bearer <access_token>
```

Máy chủ có thể phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 245760
ETag: "report-204-v3"
Last-Modified: Wed, 25 Nov 2026 09:00:00 GMT
Cache-Control: private, max-age=60
```

Sau dòng trống kết thúc header, **không có byte nội dung PDF nào được gửi**. Nếu tiếp tục gọi GET cho cùng tài nguyên với điều kiện tương đương, khách có thể nhận tệp PDF; `Content-Length: 245760` trong phản hồi HEAD mô tả số byte nội dung **GET tương ứng sẽ gửi**, chứ không phải số byte body mà HEAD đã truyền.

HEAD hỗ trợ tư duy thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: hợp đồng phải nói rõ ý nghĩa phương thức, quyền truy cập, header, mã trạng thái, việc lưu cache và độ tin cậy. Nó không chỉ là việc thay chữ `GET` thành `HEAD` trong URL.

**Mục tiêu bài học:**

- Giải thích được HEAD, tính an toàn (*safe*), tính lặp không làm thay đổi trạng thái (*idempotent*) và sự khác biệt với GET.
- Đọc đúng các header metadata, đặc biệt `Content-Length`, `Content-Type`, `ETag` và `Last-Modified`.
- Thiết kế luồng HEAD → GET, HEAD có điều kiện, phân quyền và cache cho một API tích hợp.
- Phát hiện các cách triển khai HEAD sai ngữ nghĩa hoặc gây tác động nghiệp vụ ngoài ý muốn.
- Đánh giá lợi ích và giới hạn của HEAD về băng thông, hiệu năng, độ tin cậy và khả năng tương thích.

## 2. Ngữ nghĩa chính xác của HEAD

Theo **HTTP Semantics (RFC 9110)**, HEAD có ngữ nghĩa như GET, với một khác biệt bắt buộc: **máy chủ MUST NOT gửi nội dung trong phản hồi HEAD**. HEAD dùng để lấy metadata của biểu diễn được chọn mà không chuyển biểu diễn đó qua mạng. Thông thường, máy chủ **SHOULD gửi các trường header tương tự** phản hồi GET tương ứng; máy chủ có thể bỏ qua một số trường nếu giá trị chỉ xác định được khi thực sự tạo nội dung GET.

### HEAD và GET cùng nói về một tài nguyên

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

GET có thể nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60

{"id":"p_204","name":"Bình giữ nhiệt","price":249000}
```

Cùng URL với HEAD:

```http
HEAD /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Máy chủ có thể nhận và phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60
```

Hai yêu cầu cùng truy cập tài nguyên sản phẩm; GET mang về JSON, HEAD chỉ mang về status và header. Ở ví dụ này, máy chủ không cung cấp `Content-Length` vì độ dài JSON có thể chỉ được xác định trong khi tạo nội dung. **Không có `Content-Length` không có nghĩa là tài nguyên rỗng**.

Khi so sánh HEAD với GET, phải giữ **cùng URL, header chọn biểu diễn, thông tin xác thực và điều kiện truy cập**. Hai lời gọi ở hai thời điểm khác nhau có thể nhận ETag hoặc trạng thái khác nhau vì dữ liệu đã thay đổi giữa các lần gọi; đó không nhất thiết là lỗi ngữ nghĩa HEAD.

### HEAD là safe và idempotent

- **Safe:** Khách gọi HEAD để xem metadata, không yêu cầu tạo đơn hàng, sửa tồn kho, thanh toán, gửi email hoặc thay đổi trạng thái nghiệp vụ.
- **Idempotent:** Gọi cùng HEAD nhiều lần không yêu cầu tạo tác động thay đổi nghiệp vụ mới. Giá trị header vẫn có thể khác nếu tác nhân khác đã sửa tài nguyên.
- **Cacheable:** Phản hồi HEAD có thể được cache theo quy tắc HTTP khi cho phép; chính sách cụ thể còn phụ thuộc mã trạng thái, header, cách xác thực và loại cache.

Máy chủ vẫn có thể ghi access log, metrics hoặc trace khi phục vụ HEAD. Những ghi nhận vận hành này không biến HEAD thành một yêu cầu chỉnh sửa nghiệp vụ. Nhưng nếu `HEAD /v1/orders/o_10` làm đơn chuyển sang trạng thái `VIEWED` có ảnh hưởng đến quy trình, hoặc phát sinh hóa đơn, endpoint đã đi sai mục đích của phương thức.

### Response body luôn vắng mặt, kể cả khi lỗi

Không chỉ phản hồi `200 OK`, phản hồi `404 Not Found`, `401 Unauthorized`, `500 Internal Server Error` cho HEAD cũng **không được có response body**. Vì vậy, phía khách không nên trông chờ một JSON lỗi đi kèm HEAD như khi dùng GET. Thay vào đó, client đọc mã trạng thái và header (`WWW-Authenticate`, `Retry-After`, `Location` nếu có) rồi quyết định cách xử lý.

Phân biệt:

| Tình huống | Nội dung HTTP phản hồi | Ý nghĩa |
|---|---|---|
| `GET` trả `200` | Header và thông thường là representation body | Đọc dữ liệu. |
| `HEAD` trả `200` | Header, **không có body** | Đọc metadata của biểu diễn. |
| `HEAD` trả `404` | Header, **không có body** | Tài nguyên không tìm thấy hoặc bị che giấu theo chính sách. |
| `HEAD` có điều kiện trả `304` | Header, **không có body** | Biểu diễn chưa thay đổi theo điều kiện đã gửi. |
| `OPTIONS` | Thông tin về lựa chọn giao tiếp với tài nguyên hoặc máy chủ | Không phải cách thay thế HEAD để lấy metadata của biểu diễn. |

## 3. Đọc và thiết kế header metadata

HEAD phát huy tác dụng khi hợp đồng API công bố ý nghĩa các header trả về. Không phải mọi header đều luôn xuất hiện, và một số header liên quan đến biểu diễn sẽ phụ thuộc cách máy chủ thương lượng nội dung.

| Header | Điều có thể suy ra | Điều cần tránh suy diễn |
|---|---|---|
| `Content-Type` | Kiểu media của biểu diễn được chọn, ví dụ `application/pdf`, `application/json` | Không bảo đảm body đã được tải hoặc JSON đã được parse thành công. |
| `Content-Length` | Nếu được gửi hợp lệ, số octet của nội dung **GET tương ứng sẽ gửi** | Không được hiểu là body của HEAD có chừng đó byte; không có header không đồng nghĩa kích thước bằng 0. |
| `Content-Encoding` | Mã hóa nội dung được chọn, chẳng hạn `gzip` | Không mặc định `Content-Length` là kích thước trước giải nén. |
| `ETag` | Validator nhận dạng phiên bản biểu diễn theo quy tắc HTTP | Không phải ID nghiệp vụ hoặc dấu thời gian; không nên tự tách chuỗi để đoán nội dung. |
| `Last-Modified` | Thời gian chỉnh sửa cuối do server công bố cho biểu diễn | Không bảo đảm độ chính xác đến từng mili giây hay thay thế mọi trường hợp của ETag. |
| `Cache-Control` | Điều kiện mà cache có thể lưu và dùng lại phản hồi | Không có nghĩa nội dung luôn mới hoặc luôn an toàn để public cache. |
| `Vary` | Header request được dùng khi chọn biến thể biểu diễn | Không dùng metadata lấy từ một ngôn ngữ/encoding cho biến thể khác. |
| `Accept-Ranges` | Máy chủ quảng bá khả năng hỗ trợ yêu cầu GET theo vùng byte | Không có nghĩa HEAD tự trả `206 Partial Content`. |
| `Content-Disposition` | Gợi ý cách hiển thị hoặc tên tệp tải về | Không đảm bảo tên tệp do server gửi là an toàn để dùng trực tiếp làm đường dẫn lưu file. |

### Trọng tâm: `Content-Length` của HEAD khác kích thước body HEAD

Một hiểu nhầm thường gặp là: “Vì HEAD không có body nên `Content-Length` phải bằng 0.” Cách hiểu này sai. `Content-Length` trong HEAD, nếu được máy chủ gửi, phải tương ứng **đúng với số byte nội dung đã có nếu request tương tự được thực hiện bằng GET**. Ví dụ với tài liệu PDF không nén thêm, `Content-Length: 245760` cho biết GET được chọn sẽ gửi 245.760 byte nội dung; bản thân HEAD không gửi nội dung đó.

Trong thực tế, giá trị độ dài có thể không sẵn có trước khi tạo dữ liệu, chẳng hạn một báo cáo JSON tổng hợp động. Máy chủ có thể **bỏ `Content-Length`**, thay vì cung cấp giá trị ước đoán hoặc 0 sai sự thật. Với nội dung có `Content-Encoding: gzip`, độ dài nếu có được tính theo biểu diễn đã mã hóa truyền qua HTTP; không đồng nhất với số byte sau giải nén. Khi CDN có nhiều biến thể qua `Accept-Encoding` hoặc `Accept-Language`, client nên gửi điều kiện thương lượng giống nhau cho HEAD và GET nếu muốn so sánh metadata.

### `ETag` và `Last-Modified` là dữ liệu kiểm tra phiên bản

Nếu tài nguyên thay đổi, server có thể thay ETag và/hoặc thời gian `Last-Modified`. Client không nên coi `ETag` như chuỗi version tăng dần hoặc hash có thể phân tích bằng nghiệp vụ: HTTP coi validator là giá trị do máy chủ cung cấp. Có thể có ETag mạnh/ yếu (ví dụ `W/"product-v7"`); mỗi loại có quy tắc so sánh riêng. Với việc kiểm tra thay đổi cho cache, nên ưu tiên dùng validator theo giao thức thay vì tự đối chiếu các trường JSON tùy ý.

## 4. Luồng sử dụng HEAD trong tích hợp

Một luồng thực tế để tải tài liệu có thể thực hiện như sau:

```mermaid
sequenceDiagram
    participant C as Ứng dụng tích hợp
    participant A as API tài liệu
    C->>A: HEAD /v1/reports/report_204/file
    A-->>C: 200 + ETag, Content-Length, Content-Type (không body)
    Note over C: Kiểm tra quyền, loại tệp, giới hạn kích thước
    alt Cần tải hoặc phiên bản đã đổi
        C->>A: GET /v1/reports/report_204/file
        A-->>C: 200 + nội dung PDF
    else Không cần tải
        Note over C: Giữ bản đã lưu hợp lệ
    end
```

Client có thể quyết định không tải nếu dung lượng vượt hạn mức của hệ thống nhận, định dạng không hỗ trợ, hoặc validator trùng với bản đã lưu. Nếu cần nội dung, client thực hiện GET. Tuy nhiên, cần biết rằng tài nguyên **có thể thay đổi giữa hai lần HEAD và GET**: kích thước hoặc ETag quan sát ở HEAD không phải một giao dịch khóa phiên bản. Khi tính nhất quán quan trọng, hãy kiểm tra validator của GET thực nhận, hoặc dùng yêu cầu có điều kiện như `If-Match`/`If-None-Match` với ngữ nghĩa được thống nhất.

### Chỉ dùng GET khi mục tiêu là lấy dữ liệu

HEAD không phải cách thay thế GET để biết tổng số đơn hàng nếu API không công bố con số qua header. Nếu endpoint `GET /v1/orders` trả `{ "items": [...], "total": 127 }` trong JSON nhưng HEAD không có trường metadata tương ứng, HEAD **không thể** trả cho khách giá trị `total` theo cùng cách. Thiết kế cần quyết định rõ metadata nào thực sự cần lộ qua header, có nhất quán với dữ liệu GET không, và việc tính metadata có tốn kém hay không.

Một bảng lựa chọn nhanh:

| Nhu cầu | Phương thức thường phù hợp | Lý do |
|---|---|---|
| Đọc nội dung một đơn hàng | GET | Cần body JSON. |
| Kiểm tra loại tệp và kích thước trước tải | HEAD (nếu API hỗ trợ) | Tránh truyền nội dung không cần thiết. |
| Kiểm tra phiên bản bản báo cáo đã lưu | HEAD với ETag hoặc conditional GET | Đọc validator hoặc xác thực cache. |
| Tải một phần tệp | GET kèm `Range` nếu được hỗ trợ | `Range` được định nghĩa cho GET; không dùng HEAD để lấy byte-range. |
| Lấy danh sách phương thức được hỗ trợ | OPTIONS hoặc thông tin hợp đồng/`Allow` | HEAD không được định nghĩa cho mục đích liệt kê phương thức. |
| Thay trạng thái đơn hàng, gửi thông báo | Phương thức có ngữ nghĩa ghi phù hợp, như POST/PATCH | HEAD là phương thức safe. |

## 5. HEAD có điều kiện và cache

Một ứng dụng đồng bộ dữ liệu có thể đã giữ bản sản phẩm với ETag `"product-p_204-v7"`. Để kiểm tra biểu diễn còn đúng với validator đó không mà không tải lại JSON, nó có thể gửi:

```http
HEAD /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
If-None-Match: "product-p_204-v7"
```

Nếu biểu diễn chưa đổi, máy chủ có thể phản hồi:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p_204-v7"
Cache-Control: public, max-age=60
```

Nếu đã đổi, máy chủ trả `200 OK` với metadata phiên bản mới nhưng **vẫn không gửi body**:

```http
HTTP/1.1 200 OK
ETag: "product-p_204-v8"
Content-Type: application/json
Cache-Control: public, max-age=60
```

Lúc này, client cần GET nếu muốn có JSON mới. `304` nghĩa là điều kiện HTTP xác nhận biểu diễn chưa thay đổi trong ngữ cảnh yêu cầu đó, không phải cam kết dữ liệu sẽ không bao giờ đổi.

Một lựa chọn khác là **conditional GET** với `If-None-Match`: khi chưa đổi, nhận `304` và không tải body; khi đã đổi, nhận ngay `200` cùng body mới. Nếu hệ thống muốn lấy nội dung ngay khi cập nhật, conditional GET có thể tránh thêm một vòng trao đổi HEAD → GET. Nếu chỉ cần kiểm tra metadata hoặc muốn quyết định có tải hay không dựa trên kích thước, HEAD có lợi hơn.

### Cache có thể dùng thông tin HEAD như thế nào?

Phản hồi HEAD có thể được lưu theo quy tắc cache của HTTP. Ngoài ra, một cache có thể dùng thông tin HEAD để **làm mới metadata hoặc vô hiệu hóa bản GET đã lưu** khi các điều kiện đối chiếu validator và độ dài phù hợp với quy tắc caching. Đừng giả định cache có thể tạo ra body GET mới chỉ từ HEAD, vì **HEAD không cung cấp body**. Khi nội dung đã thay đổi, client hoặc cache vẫn cần GET để lấy bản mới.

Với nội dung cá nhân hóa, các header như `Cache-Control: private` hoặc `no-store` phải được chọn theo yêu cầu bảo mật. Đặc biệt, metadata cũng có thể nhạy cảm: một ETag, tên tệp, kích thước hoặc dấu thời gian sửa đổi có thể tiết lộ thông tin về tài nguyên. Không dùng `public` cache cho nội dung phụ thuộc danh tính khi chưa có cơ chế tách biệt và quy tắc HTTP phù hợp.

## 6. Mã trạng thái và khả năng tương thích

Tương tự GET, HEAD sử dụng các mã trạng thái HTTP để báo kết quả. Khác biệt lớn nhất là client phải xử lý thành công hoặc thất bại **không phụ thuộc response body**.

| Status | Ý nghĩa điển hình với HEAD | Phản ứng của client |
|---|---|---|
| `200 OK` | Tài nguyên có biểu diễn có thể truy xuất; trả metadata | Đọc header, đánh giá có cần GET. |
| `301`/`302`/`307`/`308` | Tài nguyên được chuyển hướng | Kiểm tra `Location`, xác thực và chính sách theo chuyển hướng; bảo đảm client tiếp tục dùng phương thức phù hợp. |
| `304 Not Modified` | Điều kiện `If-None-Match` hoặc `If-Modified-Since` được đáp ứng | Có thể dùng lại bản lưu hợp lệ theo quy tắc cache. |
| `400 Bad Request` | Request, header hoặc query sai | Sửa request, không retry nguyên xi. |
| `401 Unauthorized` | Thiếu hoặc sai thông tin xác thực | Xử lý xác thực; xem `WWW-Authenticate` nếu được cung cấp. |
| `403 Forbidden` | Không được phép truy cập | Kiểm tra quyền, không tự dò tài nguyên. |
| `404 Not Found` | Không tìm thấy hoặc không công bố tài nguyên | Không kết luận chắc chắn tài nguyên không tồn tại ở tầng nghiệp vụ. |
| `405 Method Not Allowed` | Tài nguyên có thể tồn tại nhưng không hỗ trợ HEAD | Xem header `Allow`, tài liệu API; có thể dùng GET nếu được phép và thực sự cần dữ liệu. |
| `429 Too Many Requests` | Vượt hạn mức | Giảm tần suất, tôn trọng `Retry-After` nếu có. |
| `500`/`503` | Lỗi hệ thống hoặc dịch vụ chưa sẵn sàng | Retry có giới hạn, backoff và timeout thích hợp. |

Theo HTTP, các máy chủ đa dụng cần hỗ trợ GET và HEAD. Dù vậy, một ứng dụng cụ thể, thư viện định tuyến hoặc API gateway có thể trả `405` nếu HEAD chưa được cấu hình cho tài nguyên, hoặc `501` nếu máy chủ không nhận ra/không triển khai phương thức. Không giả định mọi endpoint GET hiện có đều đã vận hành HEAD chính xác; **khả năng hỗ trợ HEAD phải được thể hiện và kiểm thử trong hợp đồng API**.

Trong hệ thống nhiều thành phần, một lỗi thường gặp là `GET /v1/products/p_204` trả `200`, nhưng `HEAD /v1/products/p_204` trả `404` do route hoặc middleware chỉ đăng ký GET. Trường hợp này nên được kiểm tra và xử lý ở cấu hình router/gateway nếu API muốn hỗ trợ HEAD. Ngược lại, khi HEAD không được hỗ trợ chính thức, client không nên tự suy đoán việc gửi lại HEAD liên tục sẽ tạo ra hỗ trợ đó.

## 7. Bảo mật, hiệu năng và độ tin cậy

### HEAD cũng phải được xác thực và phân quyền

Không có body không đồng nghĩa không có dữ liệu nhạy cảm. Xét tài nguyên `/v1/customers/c_50/contracts/latest`: chỉ việc trả `200` thay vì `404`, cùng `Content-Length` hoặc `Last-Modified`, có thể tiết lộ rằng hợp đồng tồn tại và vừa được sửa. Do đó, HEAD phải chịu **cùng chính sách xác thực và phân quyền mức tài nguyên** như GET tương ứng.

Một số thực hành thiết kế:

1. Bảo vệ kênh truyền bằng HTTPS và kiểm tra quyền đọc đối tượng trước khi công bố metadata.
2. Không đưa access token vào URL hoặc query string; ưu tiên cơ chế xác thực chuẩn trong header.
3. Áp dụng chính sách cache phù hợp với dữ liệu riêng tư; kiểm tra cách CDN và reverse proxy xử lý header xác thực.
4. Đặt giới hạn tần suất và chống truy vấn quá tốn tài nguyên, kể cả khi request không chuyển nội dung.
5. Giới hạn việc tiết lộ metadata ngoài những trường hợp đã có chủ đích trong hợp đồng tích hợp.

### HEAD không chắc chắn rẻ về CPU

HEAD thường tiết kiệm **băng thông phản hồi**, nhưng không bảo đảm tiết kiệm thời gian tính toán ở backend. Ví dụ, nếu framework thực hiện toàn bộ logic GET để sinh một báo cáo nặng rồi chỉ bỏ body trước khi gửi, client vẫn không tải dữ liệu nhưng backend đã thực hiện công việc đắt đỏ. Nếu metadata có thể lấy nhanh từ bảng quản lý tài liệu, triển khai HEAD nên đọc metadata đó trực tiếp. Ngược lại, không nên bỏ qua các kiểm tra phân quyền hay trả metadata cũ một cách âm thầm chỉ để giảm chi phí.

Với hệ thống phân tán, metadata có thể thay đổi giữa hai request; HEAD không tạo snapshot hoặc khóa dữ liệu. Nếu CDN, replica hoặc hệ thống nguồn có độ trễ đồng bộ, cần công bố kỳ vọng về **độ mới** của metadata. Đối với giao dịch nhạy cảm như thanh toán hoặc xác nhận tồn kho, dữ liệu HEAD chỉ là thông tin quan sát; bước thực thi giao dịch vẫn phải kiểm tra điều kiện tại nguồn chịu trách nhiệm nghiệp vụ.

### Retry và giám sát

HEAD là safe/idempotent nên có thể retry sau lỗi kết nối tạm thời với **timeout, số lần giới hạn, backoff và jitter**. Không retry vô hạn hoặc retry nguyên xi các lỗi `400`/`401`/`403`. Các ứng dụng kiểm tra liên kết và giám sát có thể dùng HEAD nếu API hỗ trợ, nhưng một HEAD `200` chỉ xác nhận tuyến truy cập metadata hoạt động; nó không chứng minh chức năng tạo đơn hàng hay mọi hệ thống phụ thuộc đều khỏe.

## 8. Các bẫy triển khai và quy tắc kiểm thử

| Cách hiểu/triển khai sai | Vấn đề thực tế | Hướng xử lý |
|---|---|---|
| “HEAD phải trả `Content-Length: 0`.” | Giá trị 0 mô tả sai biểu diễn GET nếu nội dung không rỗng. | Gửi độ dài chính xác của nội dung GET tương ứng khi biết; nếu không biết, bỏ header. |
| “HEAD có thể trả `{}` hoặc JSON lỗi nhỏ.” | Vi phạm yêu cầu không có response body, có thể khiến client HTTP đọc sai ranh giới thông điệp. | Không gửi body với bất cứ status nào của HEAD. |
| “HEAD miễn kiểm tra quyền vì không trả dữ liệu.” | Metadata vẫn có thể làm lộ tài nguyên. | Áp dụng authn/authz và chính sách cache như với GET. |
| “Thêm HEAD là miễn phí vì không truyền JSON.” | Backend vẫn có thể sinh toàn bộ JSON trước khi bỏ body. | Truy xuất metadata hiệu quả nếu có thể và đo chi phí thực tế. |
| “Mọi HEAD đều trả cùng header GET.” | Một số trường chỉ xác định khi tạo nội dung, dữ liệu có thể đổi và có nhiều biến thể. | Bảo đảm tính nhất quán trong cùng điều kiện; công bố các trường tùy chọn. |
| “HEAD là cách lấy một phần tệp bằng `Range`.” | Header `Range` được định nghĩa cho GET; server phải bỏ qua nó với phương thức khác. | Dùng GET kèm `Range` khi cần một vùng byte. |
| “Có HEAD `200` thì GET tiếp theo luôn tải đúng phiên bản ấy.” | Tài nguyên có thể đổi giữa hai yêu cầu. | Kiểm tra validator ở GET, dùng yêu cầu có điều kiện nếu cần. |
| “Không có `Content-Length` nghĩa là tệp bằng 0 byte.” | Nhiều phản hồi động không biết trước kích thước. | Xử lý kích thước là không xác định, hoặc dùng GET khi cần biết chính xác. |

### Dùng `curl` để kiểm thử một endpoint HEAD

Với môi trường thử nghiệm được phép truy cập:

```bash
# Gửi HEAD; curl in các header phản hồi
curl -I --max-time 10 \
  -H 'Accept: application/pdf' \
  'https://api.example.test/v1/reports/report_204/file'
```

Nếu API yêu cầu xác thực, cung cấp credential qua cơ chế bảo mật của môi trường kiểm thử, chẳng hạn header `Authorization` được quản lý bởi công cụ secret. Tránh chèn token thật vào câu lệnh được ghi lại trong shell history. `curl -I` thực hiện HEAD; dùng `curl -X HEAD` không tương đương về hành vi xử lý body tại client trong mọi tình huống. Khi có redirect, kiểm tra rõ cách client theo chuyển hướng và phương thức được giữ lại; có thể dùng `-L` nếu chính sách cho phép.

Để kiểm tra bản có điều kiện, sử dụng ETag đã nhận:

```bash
curl -I --max-time 10 \
  -H 'If-None-Match: "report-204-v3"' \
  'https://api.example.test/v1/reports/report_204/file'
```

Một số kiểm tra hợp đồng cần thực hiện trên endpoint được bảo vệ trong môi trường test:

1. **HEAD thành công:** status phù hợp, không có response body; metadata có ý nghĩa với GET cùng URL và header chọn biểu diễn.
2. **HEAD không tồn tại hoặc không được phép:** status phù hợp (`404`, `401`, `403` tùy chính sách), không có response body và không làm lộ metadata trái quyền.
3. **HEAD có điều kiện:** ETag khớp dẫn đến `304` khi server áp dụng điều kiện; ETag không khớp dẫn đến phản hồi thích hợp mà vẫn không có body.
4. **Biến thể biểu diễn:** kiểm tra `Accept`, `Accept-Encoding`, `Vary`, `Content-Encoding` và tính nhất quán của `Content-Length` nếu header được gửi.
5. **GET/HEAD cùng tài nguyên:** so sánh kết quả trong điều kiện ổn định, kiểm tra không có tác động nghiệp vụ nào được tạo chỉ vì gọi HEAD nhiều lần.
6. **Hiệu năng và độ tin cậy:** thử giới hạn kích thước, timeout, rate limit và đánh giá chi phí xử lý phía máy chủ nếu HEAD được gọi thường xuyên.

## 9. Bài tập tình huống: đồng bộ hồ sơ sản phẩm cho đối tác

Một sàn thương mại điện tử đồng bộ tệp hình ảnh và hồ sơ sản phẩm từ API của nhà cung cấp. Đối tác có hai endpoint:

```text
A. GET  /v1/products/p_204/image
B. HEAD /v1/products/p_204/image
```

Yêu cầu nghiệp vụ: ứng dụng chỉ tải lại ảnh khi thay đổi, không tải ảnh quá 5 MB và phải tôn trọng quyền truy cập của nhà cung cấp. Phản hồi mẫu cho B:

```http
HTTP/1.1 200 OK
Content-Type: image/jpeg
Content-Length: 3850291
ETag: "p_204-image-v9"
Cache-Control: private, max-age=60
```

**Câu hỏi:** (1) Ứng dụng có thể kết luận điều gì từ phản hồi B? (2) Nếu đã có ảnh với ETag `"p_204-image-v9"`, có bắt buộc gọi GET không? (3) Nếu header `Content-Length` không có thì sao? (4) Điều gì xảy ra nếu hình ảnh thay đổi giữa HEAD và GET?

**Gợi ý giải quyết:**

- **(1)** Biểu diễn được chọn là `image/jpeg`; nếu `Content-Length` hợp lệ thì ảnh GET tương ứng khoảng 3,85 triệu byte và nằm dưới ngưỡng 5 MB của bài toán (cần quy định MB hay MiB trong hợp đồng). ETag cho phép đối chiếu phiên bản. HEAD chưa chuyển bất kỳ byte ảnh nào.
- **(2)** Nếu bản ảnh đang lưu hợp lệ và validator khớp, ứng dụng có thể không tải lại; khi cần tái xác thực theo cache, có thể dùng HEAD có điều kiện hoặc conditional GET. Quyết định phải xét thời hạn cache và biến thể biểu diễn.
- **(3)** Không kết luận ảnh rỗng; hệ thống cần chọn giữa tải có giới hạn, kiểm soát kích thước trong lúc truyền GET, hoặc dùng metadata riêng nếu hợp đồng cung cấp. Không bỏ qua giới hạn an toàn chỉ vì thiếu header.
- **(4)** HEAD không khóa phiên bản. GET có thể trả ETag và kích thước mới; client phải kiểm tra lại metadata của phản hồi thực nhận và thực thi giới hạn tải. Có thể bổ sung điều kiện HTTP để tránh chấp nhận sai phiên bản khi yêu cầu nhất quán.

## 10. Tổng kết

**HEAD là yêu cầu đọc metadata của tài nguyên theo ngữ nghĩa GET nhưng không lấy response body.** Nó an toàn, idempotent và thường hữu ích khi cần kiểm tra loại tệp, kích thước, phiên bản hoặc trạng thái truy cập trước khi tải dữ liệu. Tuy nhiên, lợi ích chính là tránh truyền body; HEAD không tự bảo đảm backend xử lý rẻ, metadata luôn mới, hoặc tài nguyên không đổi trước lần GET kế tiếp.

Trong hợp đồng API tích hợp, hãy chỉ rõ endpoint có hỗ trợ HEAD hay không, header nào được cung cấp, quy tắc xác thực/phân quyền, cache, mã trạng thái, giới hạn xử lý và cách xác thực phiên bản. **Không trả body cho HEAD trong bất kỳ trường hợp nào**, và không dùng HEAD cho thao tác gây thay đổi nghiệp vụ.

**Tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (phương thức GET/HEAD, header, conditional requests); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (cache, kiểm tra lại và làm mới bản lưu bằng HEAD).
