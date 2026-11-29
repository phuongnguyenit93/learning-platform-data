# Cấu trúc khái niệm của thông điệp HTTP: thông tin điều khiển, trường HTTP và nội dung

Khi trình duyệt gọi API, client gửi một **HTTP request** và server trả về một **HTTP response**. Mỗi thông điệp mang nhiều loại thông tin, nhưng không phải mọi thứ đều là “header” hoặc “body”. Muốn đọc log, kiểm tra lỗi API, hiểu cache, redirect hay content negotiation, trước hết cần tách đúng ba nhóm chính: **thông tin điều khiển (control data)**, **các trường HTTP (HTTP fields)** và **nội dung (content)**. Một thông điệp còn có thể có **các trường ở cuối (trailer fields)**.

Đây là mô hình khái niệm xuyên suốt HTTP/1.1, HTTP/2 và HTTP/3. Cách mã hóa thông điệp thành byte, dòng văn bản hoặc frame trên mạng sẽ khác nhau theo phiên bản giao thức.

## 1. Bức tranh tổng thể: một HTTP message gồm những gì?

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Control data** | Đây là yêu cầu gì, gửi tới tài nguyên nào, hoặc phản hồi có kết quả gì? | Method `POST`, request target `/orders`, status `201` |
| **Header fields** | Các bên cần biết thêm điều gì để hiểu hoặc xử lý thông điệp? | `Host`, `Accept`, `Content-Type`, `Cache-Control` |
| **Content** | Dữ liệu thực sự được gửi kèm là gì, nếu có? | JSON, HTML, ảnh, byte của file |
| **Trailer fields** *(tùy chọn)* | Có trường bổ sung nào được gửi sau nội dung? | Trường kiểm tra tính toàn vẹn được gửi sau khi truyền nội dung |

```mermaid
flowchart TD
    M["HTTP message (mô hình khái niệm)"] --> C["Control data"]
    M --> H["Header fields"]
    M --> B["Content: có thể không có"]
    M --> T["Trailer fields: tùy chọn"]
    C --> Q["Request: method + target"]
    C --> R["Response: status"]
```

Hai loại thông điệp có cùng những nhóm trên nhưng **thông tin điều khiển khác nhau**:

- **Request:** client muốn thực hiện phương thức (method) nào đối với tài nguyên đích (request target) nào.
- **Response:** server thông báo kết quả xử lý bằng mã trạng thái (status code).

Ở HTTP/1.1, có thể nhìn thấy trực tiếp các nhóm trong dạng văn bản:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 18

{"sku":"A1","q":1}
```

Trong ví dụ này:

1. `POST /v1/orders HTTP/1.1` là **request line**, thể hiện thông tin điều khiển trong HTTP/1.1.
2. Bốn dòng từ `Host` đến `Content-Length` là **header fields**.
3. Dòng trống kết thúc phần header; các byte `{"sku":"A1","q":1}` là **content**. Chuỗi JSON minh họa gồm đúng **18 byte ASCII**, nên `Content-Length: 18` phù hợp.
4. Không có trailer fields trong thông điệp này.

Trên kết nối HTTP/1.1 thực tế, các dòng được kết thúc bởi `CRLF` (`\r\n`); dòng trống giữa header và body là `\r\n\r\n`. Đoạn code dùng xuống dòng dễ đọc để minh họa.

> **Phân biệt quan trọng:** “Control data / header fields / content” là cách hiểu **ngữ nghĩa** của thông điệp. “Start-line / header section / message body” là những thành phần thường gặp khi mô tả **cách tuần tự hóa HTTP/1.1**. Không nên đồng nhất hai cấp độ này.

## 2. Thông tin điều khiển (control data)

Thông tin điều khiển quyết định hướng xử lý cơ bản trước khi ứng dụng phân tích nội dung. Nó **không phải** một header field thông thường.

### 2.1. Với request: method và request target

```http
GET /products?category=book&page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json
```

Trong dòng đầu của HTTP/1.1:

- `GET` là **method**: client yêu cầu lấy biểu diễn của tài nguyên đích.
- `/products?category=book&page=2` là **request target** ở dạng *origin-form*: đường dẫn và query xác định đích của yêu cầu.
- `HTTP/1.1` là **phiên bản giao thức** được ghi trong request line của HTTP/1.1.

Địa chỉ hoàn chỉnh mà client đang nhắm tới còn phụ thuộc vào **scheme** (`http` hay `https`) và **authority** (host, có thể kèm port). Trong HTTP/1.1, trường `Host` góp phần xác định authority; không được tưởng rằng chỉ riêng chuỗi `/products?...` là toàn bộ URL.

Method mang ngữ nghĩa riêng:

| Method | Ý định thường gặp | Lưu ý |
| --- | --- | --- |
| `GET` | Lấy biểu diễn của tài nguyên | Nội dung trong GET request không có ngữ nghĩa chung được chuẩn hóa; tránh gửi body khi không có thỏa thuận rõ |
| `HEAD` | Lấy metadata như GET, không yêu cầu content của response | Response không mang content dù có thể có field mô tả biểu diễn |
| `POST` | Gửi dữ liệu để tài nguyên đích xử lý | Ý nghĩa content do tài nguyên/API quyết định |
| `PUT` | Tạo hoặc thay thế trạng thái tài nguyên đích bằng biểu diễn gửi lên | Có tính idempotent theo ngữ nghĩa phương thức |
| `DELETE` | Yêu cầu xóa liên kết/chức năng hiện tại của tài nguyên đích | Không bắt buộc phải trả content |

**Method không phải header.** Thêm một trường tự đặt như `Method: POST` vào header không thể biến một `GET` thành `POST`.

### 2.2. Với response: status code

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

Ở HTTP/1.1, `HTTP/1.1 201 Created` là **status line**. `201` thuộc **control data**; `Created` là reason phrase dạng văn bản, dùng để con người đọc và không quyết định ngữ nghĩa mã trạng thái. `Location` và `Content-Type` mới là header fields. Body JSON minh họa có đúng **19 byte ASCII**.

Các họ mã trạng thái cung cấp định hướng ban đầu:

| Họ mã | Ý nghĩa chung | Ví dụ |
| --- | --- | --- |
| `1xx` | Thông tin tạm thời | `100 Continue` |
| `2xx` | Yêu cầu thành công | `200 OK`, `201 Created`, `204 No Content` |
| `3xx` | Chuyển hướng hoặc dùng lại trạng thái đã lưu | `301 Moved Permanently`, `304 Not Modified` |
| `4xx` | Client cần sửa yêu cầu hoặc không được thực hiện | `400 Bad Request`, `404 Not Found`, `415 Unsupported Media Type` |
| `5xx` | Server hoặc một thành phần phía server không hoàn thành yêu cầu | `500 Internal Server Error`, `502 Bad Gateway` |

Mã trạng thái **không tự mô tả định dạng body**. Response `200` có thể mang JSON, HTML, ảnh hoặc không có dữ liệu hữu ích; phải xem thêm quy tắc của method/status và các trường mô tả nội dung.

### 2.3. Control data thay đổi cách biểu diễn theo phiên bản giao thức

HTTP/1.1 có request line/status line. HTTP/2 và HTTP/3 **không gửi các dòng đầu ấy dưới dạng text**: chúng mã hóa thông điệp trong các frame và dùng các *pseudo-header fields* dành riêng cho thông tin điều khiển, ví dụ:

```text
HTTP/2 request (biểu diễn khái niệm, không phải bản chụp byte trên mạng)
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders/42
accept: application/json

HTTP/2 response (biểu diễn khái niệm)
:status: 200
content-type: application/json
```

Các tên bắt đầu bằng dấu hai chấm như `:method`, `:path`, `:status` là **pseudo-header** của HTTP/2/3, không phải các custom header có thể tùy ý thêm vào HTTP/1.1. Về ngữ nghĩa, method/target/status vẫn là thông tin điều khiển. HTTP/2/3 yêu cầu tên trường viết chữ thường ở dạng mã hóa của chúng.

## 3. HTTP fields: metadata và chỉ dẫn đi kèm thông điệp

Một HTTP field có **tên** và **giá trị**. Trong biểu diễn HTTP/1.1, ta thường thấy `Field-Name: field value`:

```http
Accept: application/json
Content-Type: application/json; charset=utf-8
Cache-Control: max-age=60
If-None-Match: "v3"
```

Tên field **không phân biệt chữ hoa/chữ thường** (`Content-Type` và `content-type` cùng tên theo HTTP semantics). Tuy nhiên, giá trị phải được diễn giải theo **quy tắc của từng field**; không được tùy tiện đổi chữ hoa/chữ thường trong giá trị, gộp nhiều dòng hoặc tách giá trị theo dấu phẩy khi chưa biết cú pháp của field đó. Đặc biệt, `Set-Cookie` có quy tắc riêng nên không được gộp nhiều trường một cách mù quáng.

### 3.1. Nhóm trường theo công việc chúng phục vụ

| Nhiệm vụ | Field ví dụ | Cách hiểu |
| --- | --- | --- |
| Xác định đích/kết nối | `Host` | Authority cần thiết trong HTTP/1.1 request; không phải dữ liệu của tài nguyên |
| Thương lượng biểu diễn | `Accept`, `Accept-Language`, `Accept-Encoding` | Client thông báo loại media/ngôn ngữ/mã hóa nội dung có thể chấp nhận |
| Mô tả dữ liệu gửi kèm | `Content-Type`, `Content-Encoding`, `Content-Language` | Cho biết cách hiểu representation data khi có nội dung tương ứng |
| Điều kiện và cache | `Cache-Control`, `ETag`, `If-None-Match`, `Vary` | Hỗ trợ cache, xác thực lại biểu diễn và chọn biến thể phù hợp |
| Điều hướng | `Location` | Có thể chỉ tài nguyên vừa tạo hoặc URL đích của redirect, tùy status |
| Xác thực | `Authorization`, `WWW-Authenticate` | Mang thông tin chứng thực/challenge theo cơ chế tương ứng |
| Phạm vi dữ liệu | `Range`, `Content-Range` | Hỗ trợ yêu cầu và mô tả một phần dữ liệu |
| Phân định message trong HTTP/1.1 | `Content-Length`, `Transfer-Encoding` | Cho biết cách xác định ranh giới message body trong HTTP/1.1 theo quy tắc framing |

Ba field dễ nhầm nhất:

- `Accept: application/json` là **mong muốn của client** về media type mà response có thể trả về; không nói request body hiện có là JSON.
- `Content-Type: application/json` mô tả **media type của dữ liệu biểu diễn** liên quan đến thông điệp hiện tại; không bắt buộc server phải chấp nhận dữ liệu đó.
- `Content-Encoding: gzip` cho biết representation data đã áp dụng content coding `gzip` và cần giải mã coding đó trước khi xử lý media type; nó khác với `Transfer-Encoding: chunked` dùng trong framing HTTP/1.1.

Ví dụ, nếu client gửi JSON và muốn nhận JSON, thường cần **cả hai**:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 18

{"sku":"A1","q":1}
```

**Header không thay thế nội dung.** Có `Content-Type: application/json` không chứng minh rằng body tồn tại, JSON hợp lệ hoặc có đúng schema ứng dụng mong đợi. Ngược lại, dữ liệu có mặt nhưng thiếu `Content-Type` có thể làm bên nhận không biết cách diễn giải và phải dựa vào thỏa thuận riêng hoặc báo lỗi.

### 3.2. Header fields và trailer fields

**Header section** nằm trước content, hữu ích cho quyết định sớm như xác thực, chọn representation, cache hoặc xử lý độ dài. **Trailer section** (nếu có) nằm sau content, hữu ích khi một giá trị chỉ tính được trong lúc gửi dữ liệu. Trailer không phải một “body thứ hai” và không được dùng tùy tiện để trì hoãn những thông tin cần có trước khi xử lý thông điệp.

Trong HTTP/1.1, trailer có thể xuất hiện khi gửi message body với transfer coding `chunked`; trong HTTP/2/3, chúng được chuyển bằng một header section ở cuối stream. Không phải mọi client, proxy hay framework đều hiển thị hoặc giữ lại trailer, nên thiết kế API thường dùng header thông thường cho metadata quan trọng cần biết từ đầu.

## 4. Content: dữ liệu thực sự được chuyển giao

**Content** là luồng byte mang dữ liệu ứng dụng (khi có). Nó có thể là JSON, văn bản, HTML, biểu diễn ảnh, file nhị phân hoặc dữ liệu theo media type khác. **Body** thường là tên quen thuộc khi lập trình, nhưng hai thuật ngữ không hoàn toàn trùng nhau ở mọi tầng:

- **Content (ngữ nghĩa HTTP):** dữ liệu muốn chuyển giao như một phần của thông điệp.
- **Representation:** dữ liệu biểu diễn trạng thái/thông tin về tài nguyên, cùng metadata mô tả cách diễn giải dữ liệu ấy. Không phải mọi request content đều là một representation để lưu nguyên trạng; POST có thể là dữ liệu điều khiển một thao tác.
- **Message body trong HTTP/1.1:** phần byte được truyền sau header section, với framing/transfer coding nếu có. Sau khi xử lý framing, bên nhận mới có luồng dữ liệu content cần thiết để diễn giải ở tầng HTTP/application.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Hello
```

`Hello` là **5 byte ASCII**, không phải một field. `Content-Type` là metadata giúp đọc các byte đó thành văn bản. Nếu thay bằng `Content-Type: application/json` mà vẫn giữ `Hello`, metadata sẽ nói JSON nhưng dữ liệu **không phải JSON hợp lệ**.

### 4.1. Không có content khác với có một content rỗng

Cần phân biệt *không cho phép/cố ý không có content* với *có dữ liệu biểu diễn dài 0 byte*:

| Trường hợp | Quy tắc cần nhớ |
| --- | --- |
| Response cho request `HEAD` | Không chứa content; một số metadata có thể mô tả response tương ứng của `GET` |
| Response `1xx`, `204`, `304` | Không chứa content, bất kể việc một số field có thể vẫn xuất hiện theo quy tắc của từng status |
| Response `2xx` cho `CONNECT` thành công | Sau phần header, kết nối chuyển sang tunnel; các byte tiếp theo không phải HTTP response content thông thường |
| Response `200 OK` với `Content-Length: 0` | Có thể biểu thị response với content dài **0 byte**; không đồng nghĩa với `204 No Content` về ngữ nghĩa |
| `POST` hoặc `PUT` | Thường có content nhưng ứng dụng và giao thức cần xác định cụ thể có cho phép/đòi hỏi hay không |

Không suy luận “mọi response đều có body” hoặc “mọi request GET chắc chắn không có body”. Với `GET`, chuẩn HTTP **không định nghĩa ngữ nghĩa chung** cho content trong request; nếu client gửi, server hoặc trung gian có thể xử lý khác nhau. Với `HEAD`, việc **response không có content** là quy tắc được xác định rõ.

### 4.2. Độ dài và framing không phải là định dạng dữ liệu

`Content-Length` tính theo **byte** của phần content/message body tương ứng khi field có vai trò xác định độ dài; không phải số ký tự Unicode, số phần tử JSON hay kích thước sau khi giải nén. Nếu content dùng `Content-Encoding: gzip`, `Content-Length` (khi được dùng để phân định) phản ánh số byte đã mã hóa đang truyền, không phải kích thước văn bản sau giải nén.

HTTP/1.1 có cách gửi theo từng chunk, ví dụ dưới đây minh họa **wire format của chunked message body**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

Mỗi số (`4`, `5`) là **kích thước chunk theo hệ thập lục phân**, tiếp theo là byte của chunk, rồi `CRLF`; `0` đánh dấu kết thúc và có thể theo sau bởi trailer section. Sau khi bỏ lớp chunk framing, content thực sự là `Wikipedia` (9 byte ASCII), không chứa các số kích thước chunk. Đoạn minh họa dùng xuống dòng thay cho các cặp byte `CRLF` bắt buộc trên mạng.

**Không gửi cả `Transfer-Encoding: chunked` lẫn `Content-Length` để cố mô tả cùng một HTTP/1.1 message.** Các cách hiểu framing không nhất quán giữa proxy và server có thể dẫn tới lỗi nghiêm trọng, gồm request smuggling. Bên nhận cần áp dụng chính xác quy tắc giao thức và từ chối hoặc xử lý an toàn thông điệp không hợp lệ; không tự đoán ranh giới bằng cách đọc đến dòng trống trong JSON.

HTTP/2 và HTTP/3 sử dụng framing của riêng chúng (DATA frame/stream); không dùng `Transfer-Encoding: chunked` của HTTP/1.1. Content có thể giống hệt nhau mặc dù byte biểu diễn ở tầng truyền tải khác hẳn.

## 5. Đọc một vòng request–response từ đầu đến cuối

Giả sử client tạo đơn hàng:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 18

{"sku":"A1","q":1}
```

Server có thể phản hồi:

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

Đọc theo thứ tự quyết định:

1. **Request control data:** `POST` cho biết ý định gửi dữ liệu tới `/v1/orders`; `Host` góp phần xác định đích trên server dùng nhiều virtual host.
2. **Request fields:** `Content-Type` nói body gửi đi là JSON; `Accept` cho biết client chấp nhận response JSON; `Content-Length` giúp xác định ranh giới body trong HTTP/1.1.
3. **Request content:** parse `{"sku":"A1","q":1}` sau khi đã xác định đủ byte; ứng dụng tiếp tục kiểm tra schema, quyền hạn, tồn kho v.v. Những kiểm tra đó nằm ở tầng nghiệp vụ, không do HTTP tự làm.
4. **Response control data:** `201` thông báo tài nguyên đã được tạo theo ngữ nghĩa status.
5. **Response fields:** `Location` trỏ tới tài nguyên mới, `Content-Type` mô tả JSON gửi về.
6. **Response content:** `{"id":42,"ok":true}` mang dữ liệu kết quả; trạng thái thành công được thông báo bởi status code, không phụ thuộc vào khóa `ok` do ứng dụng tự đặt.

Với một redirect, cấu trúc vẫn như cũ nhưng ý nghĩa khác:

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

`302` là **control data**; `Location` là **header field** cung cấp đích có thể chuyển hướng. Không có content hữu ích trong ví dụ này. Client quyết định làm gì tiếp theo theo chính sách redirect và ngữ nghĩa status/method; `Location` tự nó không biến mọi response thành redirect.

Với cache có điều kiện:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v7"

HTTP/1.1 304 Not Modified
ETag: "catalog-v7"

```

Hai khối trên là **hai thông điệp riêng** (request rồi response). `If-None-Match` và `ETag` là fields; `304` là status, cho phép cache sử dụng biểu diễn phù hợp đã lưu theo quy tắc cache; response `304` **không có content**. Không thể hiểu `304` bằng cách cố parse JSON body.

## 6. Cùng ngữ nghĩa, ba kiểu truyền tải

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Thông tin điều khiển | Request/status line dạng văn bản | Pseudo-header fields trong HEADERS | Pseudo-header fields trong HEADERS |
| Các field thường | Dòng `Name: value` | Header block được nén HPACK | Header block được nén QPACK |
| Chuyển content | Message body; ranh giới phụ thuộc framing như `Content-Length` hoặc chunked | DATA frames trên stream | DATA frames trên QUIC stream |
| Kết nối nền | Thường TCP (với HTTPS có TLS) | Thường TCP + TLS | QUIC (tích hợp bảo mật TLS 1.3) |
| Ngữ nghĩa HTTP | Method/status/fields/content | **Giữ cùng ngữ nghĩa** | **Giữ cùng ngữ nghĩa** |

Điểm cốt lõi: khi đổi từ HTTP/1.1 sang HTTP/2 hoặc HTTP/3, ứng dụng vẫn xử lý `GET`, `POST`, status code, `Content-Type`, cache và redirect theo **ngữ nghĩa HTTP**. Đừng tìm literal `HTTP/1.1 200 OK` hoặc các dòng header phân tách bằng `CRLF` trong dữ liệu frame HTTP/2/3; chúng không tồn tại dưới hình thức đó.

## 7. Chẩn đoán lỗi bằng đúng lớp thông tin

| Hiện tượng | Kiểm tra trước | Vì sao |
| --- | --- | --- |
| Gọi nhầm endpoint hoặc thao tác | Method, scheme, authority, path, query | Sai **control data/đích yêu cầu** |
| Nhận `404`, `405`, `415` | Status code và các header liên quan (`Allow`, `Accept`/`Content-Type` khi phù hợp) | Status báo loại kết quả, fields bổ sung điều kiện xử lý |
| API trả HTML nhưng code mong JSON | `Accept`, `Content-Type`, rồi nội dung thực tế | Mong muốn của client và định dạng thực tế là hai thông tin khác nhau |
| Body JSON bị cắt, request treo hoặc response ghép sai | Framing, độ dài byte, `Content-Length`/`Transfer-Encoding` với HTTP/1.1 | Ranh giới byte sai gây đọc thiếu/đọc quá |
| Client đi sai URL sau redirect | Status `3xx`, `Location`, method được dùng ở request kế tiếp | `Location` chỉ cung cấp đích; chính sách redirect còn phụ thuộc status |
| Cache không lấy được dữ liệu mới | `Cache-Control`, `ETag`, `If-None-Match`, `Vary`, status `304` | Cache dùng fields và status; `304` không mang lại toàn bộ biểu diễn |

Khi quan sát raw HTTP hoặc log, dùng checklist sau:

1. **Xác định phiên bản:** đây là text HTTP/1.1 hay bản diễn giải frame HTTP/2/3?
2. **Tách control data:** method và đích ở request; status ở response.
3. **Đọc fields theo vai trò:** định tuyến, negotiation, representation metadata, cache, điều kiện, framing.
4. **Xác định có content hợp lệ không:** lưu ý `HEAD`, `1xx`, `204`, `304`, CONNECT và ranh giới truyền tải.
5. **Giải lớp truyền tải/mã hóa rồi mới parse ứng dụng:** bỏ chunk framing nếu có; giải `Content-Encoding` nếu có; sau đó đọc theo `Content-Type` và schema.
6. **Kiểm tra tính nhất quán:** độ dài byte, định dạng thực tế, các field mâu thuẫn, dữ liệu thiếu hoặc kết nối bị cắt giữa chừng.

## 8. Tự kiểm tra hiểu bài

**Câu 1.** Trong thông điệp `HTTP/1.1 404 Not Found` với `Content-Type: application/json`, phần nào quyết định rằng request chưa tìm thấy tài nguyên?

**Đáp án:** `404` trong **control data**; `Content-Type` chỉ mô tả định dạng content nếu response có content.

**Câu 2.** Request có `Accept: application/json` nhưng gửi body XML. Điều đó có mâu thuẫn không?

**Đáp án:** Không nhất thiết. `Accept` nói về **response được mong đợi**; body gửi đi cần được mô tả riêng, chẳng hạn `Content-Type: application/xml`. Server vẫn có thể từ chối nếu API không hỗ trợ XML.

**Câu 3.** Có thể kết luận response `HEAD` chứa 10 KB nội dung nếu nhìn thấy `Content-Length: 10240` không?

**Đáp án:** Không. Response cho `HEAD` không chứa content; khi hợp lệ, `Content-Length` có thể mô tả kích thước nội dung mà request `GET` tương ứng sẽ gửi.

**Câu 4.** HTTP/1.1 chunked gửi hai chunk `Wiki` và `pedia`. Client nên đưa chuỗi nào tới bộ xử lý `text/plain`?

**Đáp án:** `Wikipedia`. Các dòng độ dài chunk và dấu phân định là **framing**, không thuộc content ứng dụng.

**Câu 5.** Trong HTTP/2, method `GET` nằm ở đâu nếu không có request line?

**Đáp án:** Được biểu diễn bằng pseudo-header `:method` trong header block của HTTP/2; về ngữ nghĩa vẫn là **control data**.

## Ghi nhớ

Một HTTP message có **thông tin điều khiển** cho biết yêu cầu/kết quả, **header fields** cung cấp metadata và chỉ dẫn xử lý, **content** mang dữ liệu nếu được phép/có mặt, và có thể có **trailer fields**. Việc đọc đúng các lớp này giúp tách lỗi định tuyến/phương thức, lỗi status, lỗi thương lượng định dạng, lỗi cache và lỗi truyền tải. HTTP/1.1, HTTP/2 và HTTP/3 khác nhau về cách vận chuyển thông điệp nhưng chia sẻ mô hình ngữ nghĩa ấy.

### Đọc thêm theo chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): thông điệp, control data, fields, content, status và ngữ nghĩa method.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cú pháp dòng, message framing, transfer encoding và chunked.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): stream, frame, pseudo-header và cách mang HTTP message.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics trên QUIC.
