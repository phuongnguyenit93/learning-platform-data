# Theo dõi yêu cầu HTTP, mã phản hồi, header và nội dung trả về

Khi người dùng mở một trang web hoặc bot công cụ tìm kiếm truy cập một URL, trình duyệt và máy chủ trao đổi dữ liệu qua HTTP (Hypertext Transfer Protocol), thường được bảo vệ bằng TLS khi sử dụng HTTPS. Một lượt trao đổi cơ bản gồm **request (yêu cầu)** từ phía khách và **response (phản hồi)** từ máy chủ. Request cho biết tài nguyên nào được yêu cầu và những điều kiện đi kèm; response cho biết kết quả xử lý, các thuộc tính của tài nguyên và nội dung được gửi về.

Người làm SEO cần đọc được cả bốn phần: request, status code, header và response body. Chúng giúp xác định bot có thể truy cập trang không, máy chủ đang chuyển hướng hay báo lỗi, nội dung trả về có đúng loại và đúng phiên bản hay không, và có chỉ thị nào ảnh hưởng đến crawl hoặc index hay không.

## 1. HTTP request và response hoạt động như thế nào?

HTTP là giao thức ở tầng ứng dụng theo mô hình request/response. Client có thể là trình duyệt, ứng dụng di động, công cụ kiểm tra hoặc bot tìm kiếm. Server tiếp nhận yêu cầu, xử lý và trả về phản hồi. HTTP về cơ bản không tự lưu trạng thái giữa các request; website thường dùng cookie, session hoặc token để duy trì trạng thái đăng nhập và các thông tin liên quan.

Một luồng đơn giản khi truy cập trang:

```mermaid
sequenceDiagram
    participant C as Client hoặc bot
    participant S as Máy chủ web
    C->>S: Request URL và các request header
    S->>S: Định tuyến, xác thực và xử lý tài nguyên
    S-->>C: Status code, response header và body
    alt Phản hồi chuyển hướng
        C->>S: Request URL mới theo Location
        S-->>C: Phản hồi của URL đích
    else Phản hồi có nội dung
        C->>C: Đọc và xử lý response body
    end
```

Một trang hoàn chỉnh có thể cần nhiều request: HTML ban đầu, CSS, JavaScript, hình ảnh, font, API và các tài nguyên nhúng khác. Vì vậy, việc một URL HTML trả về `200 OK` chưa chứng minh mọi tài nguyên cần thiết đều tải thành công hoặc nội dung chính được hiển thị đúng.

### 1.1. Cấu trúc của HTTP request

Với HTTP/1.1, request thường có các phần theo thứ tự:

1. **Request line:** phương thức, đường dẫn tài nguyên và phiên bản HTTP.
2. **Request headers:** thông tin về client, định dạng có thể nhận, xác thực, cache và ngữ cảnh yêu cầu.
3. **Dòng trống:** phân cách header với phần nội dung.
4. **Request body (nếu có):** dữ liệu gửi lên máy chủ, thường xuất hiện với `POST`, `PUT` hoặc `PATCH`.

Ví dụ một request GET minh họa:

```http
GET /huong-dan/seo-ky-thuat HTTP/1.1
Host: www.example.com
User-Agent: ExampleCrawler/1.0
Accept: text/html,application/xhtml+xml
Accept-Language: vi,en;q=0.8
Accept-Encoding: gzip, br
Connection: keep-alive

```

Ý nghĩa các thành phần:

- `GET` yêu cầu biểu diễn của tài nguyên tại đường dẫn `/huong-dan/seo-ky-thuat`.
- `Host` xác định tên máy chủ trong HTTP/1.1; với HTTP/2 và HTTP/3, thông tin authority được biểu diễn bằng pseudo-header `:authority`.
- `User-Agent` mô tả client. Server có thể dùng nó để ghi log hoặc chọn cách phản hồi, nhưng không nên dựa vào chuỗi này như bằng chứng xác thực danh tính bot.
- `Accept` cho biết các loại nội dung client có thể xử lý.
- `Accept-Language` thể hiện ngôn ngữ ưu tiên; server có thể dùng nó để thương lượng nội dung.
- `Accept-Encoding` cho biết những cách nén nội dung mà client hỗ trợ.

Request body không cần thiết với một GET thông thường. Khi gửi biểu mẫu hoặc dữ liệu API, body có thể là JSON, dữ liệu form hoặc định dạng khác; `Content-Type` mô tả định dạng dữ liệu đó.

### 1.2. Những HTTP method thường gặp

| Method | Mục đích phổ biến | Ý nghĩa khi kiểm tra website |
|---|---|---|
| `GET` | Lấy biểu diễn của tài nguyên | Phương thức thường dùng khi trình duyệt hoặc bot tải trang HTML, hình ảnh và tài nguyên. |
| `HEAD` | Lấy metadata tương tự GET nhưng không nhận response body | Hữu ích để kiểm tra header; không phải máy chủ nào cũng xử lý HEAD giống hệt GET. |
| `POST` | Gửi dữ liệu để máy chủ xử lý | Thường dùng cho biểu mẫu, đăng nhập hoặc API; không phải cách thông thường để bot khám phá trang nội dung. |
| `PUT` | Tạo hoặc thay thế biểu diễn tài nguyên tại URI | Thường gặp trong API, ít dùng khi duyệt website công khai. |
| `PATCH` | Cập nhật một phần tài nguyên | Thường gặp trong API. |
| `DELETE` | Yêu cầu xóa tài nguyên | Thường gặp trong API có xác thực; không nên thử trên hệ thống thật khi chỉ kiểm tra SEO. |
| `OPTIONS` | Hỏi về các tùy chọn giao tiếp được hỗ trợ | Có thể xuất hiện trong quá trình kiểm tra CORS hoặc tích hợp API. |

`GET` và `HEAD` được thiết kế là các phương thức an toàn (safe): mục tiêu của chúng là đọc thông tin, không yêu cầu thay đổi trạng thái nghiệp vụ. Nhiều phương thức như `PUT` và `DELETE` có tính idempotent theo ngữ nghĩa HTTP, tức thực hiện lặp lại cùng một yêu cầu có cùng hiệu quả dự kiến. Không nên suy luận rằng mọi API thực tế đều triển khai hoàn hảo các ngữ nghĩa này.

### 1.3. Cấu trúc của HTTP response

Một response HTTP/1.1 thường gồm:

1. **Status line:** phiên bản HTTP, mã trạng thái và phần mô tả ngắn.
2. **Response headers:** metadata về nội dung, cache, chuyển hướng, bảo mật và chỉ thị cho client hoặc bot.
3. **Dòng trống:** phân cách header với body.
4. **Response body:** nội dung được trả về, nếu phản hồi có body.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Language: vi
Cache-Control: public, max-age=300
Last-Modified: Tue, 15 Dec 2026 02:00:00 GMT
X-Robots-Tag: index, follow

<!doctype html>
<html lang="vi">
  <head>
    <title>Hướng dẫn SEO kỹ thuật</title>
  </head>
  <body>
    <h1>Hướng dẫn SEO kỹ thuật</h1>
    <p>Nội dung hướng dẫn...</p>
  </body>
</html>
```

Trong ví dụ, `200` là status code; `Content-Type` cho biết body là HTML mã hóa UTF-8; `Content-Language` mô tả ngôn ngữ của biểu diễn; `Cache-Control` hướng dẫn cache; `Last-Modified` cung cấp thời điểm sửa đổi; `X-Robots-Tag` là một chỉ thị dành cho crawler hỗ trợ header này. Phần HTML phía sau dòng trống là response body.

Với HTTP/2 và HTTP/3, dữ liệu được truyền theo dạng frame và không dùng status line dạng văn bản như HTTP/1.1 trên đường truyền. Tuy nhiên, khái niệm status, header và body vẫn được giữ ở mức ngữ nghĩa. Công cụ như DevTools thường trình bày chúng thành dạng dễ đọc.

## 2. Hiểu đúng các nhóm status code

Status code là mã ba chữ số cho biết kết quả xử lý request. Chữ số đầu tiên xác định nhóm phản hồi. Phần mô tả như `OK` hoặc `Not Found` chỉ là reason phrase trong một số phiên bản HTTP; khi phân tích, cần dựa vào mã và header thực tế.

| Nhóm | Ý nghĩa | Cách hiểu tổng quát |
|---|---|---|
| `1xx` | Informational | Máy chủ đã nhận hoặc đang tiếp tục xử lý request; đây thường là phản hồi trung gian. |
| `2xx` | Success | Request được tiếp nhận và xử lý thành công theo ngữ nghĩa của method. |
| `3xx` | Redirection | Client cần hoặc có thể thực hiện hành động tiếp theo, thường là truy cập URL khác hoặc dùng cache. |
| `4xx` | Client error | Request có vấn đề, không được phép hoặc tài nguyên không tồn tại theo phản hồi của server. |
| `5xx` | Server error | Máy chủ hoặc thành phần trung gian không thể hoàn thành một request có vẻ hợp lệ. |

### 2.1. Các mã 2xx thường gặp

- **`200 OK`:** request thành công. Với trang HTML, đây thường là phản hồi mong đợi khi URL đang hoạt động. Tuy nhiên, `200` không bảo đảm trang được lập chỉ mục. Body vẫn có thể rỗng, không liên quan, lỗi ứng dụng hoặc hiển thị trang thông báo không tìm thấy (soft 404).
- **`201 Created`:** request đã tạo một tài nguyên. Thường gặp trong API hoặc thao tác gửi dữ liệu hơn là khi tải trang nội dung.
- **`202 Accepted`:** máy chủ đã chấp nhận xử lý nhưng công việc chưa chắc hoàn tất. Không nên hiểu đây là xác nhận rằng tài nguyên đã sẵn sàng.
- **`204 No Content`:** request thành công nhưng không có body. Phù hợp với một số thao tác API; nếu URL được kỳ vọng trả về trang HTML cho người dùng hoặc bot, `204` thường là dấu hiệu cần kiểm tra.
- **`206 Partial Content`:** server trả về một phần tài nguyên theo request có `Range`. Có thể xuất hiện khi tải tiếp tệp hoặc media.

### 2.2. Các mã 3xx thường gặp

- **`301 Moved Permanently`:** chuyển hướng vĩnh viễn. Dùng khi URL đã chuyển sang địa chỉ mới lâu dài, chẳng hạn đổi cấu trúc URL hoặc hợp nhất trang. Header `Location` chỉ URL đích.
- **`302 Found`:** chuyển hướng tạm thời theo ngữ nghĩa lịch sử của mã này. Client thường tiếp tục bằng GET trong nhiều trường hợp; nếu cần giữ nguyên method và body, phải cân nhắc mã phù hợp hơn.
- **`303 See Other`:** hướng client lấy tài nguyên khác, thường bằng GET. Hay được dùng sau khi gửi biểu mẫu để tránh gửi lại dữ liệu khi tải lại trang.
- **`307 Temporary Redirect`:** chuyển hướng tạm thời và giữ nguyên method cùng body của request.
- **`308 Permanent Redirect`:** chuyển hướng vĩnh viễn và giữ nguyên method cùng body.
- **`304 Not Modified`:** tài nguyên không thay đổi so với validator mà client gửi; client có thể dùng bản cache đã lưu. Phản hồi này thường không có body.

Trong SEO, `301` và `308` thường phù hợp với thay đổi URL vĩnh viễn; `302`, `303` và `307` thường phục vụ luồng tạm thời hoặc tình huống cần giữ method theo đúng ngữ nghĩa. Công cụ tìm kiếm có thể xử lý các loại chuyển hướng khác nhau theo cách riêng, nhưng website nên chọn mã phản ánh đúng ý định thực tế.

Header `Location` chứa URL đích. Khi kiểm tra chuyển hướng, hãy xem toàn bộ chuỗi: URL ban đầu, từng URL trung gian, mã phản hồi và URL cuối. Nhiều bước chuyển hướng không cần thiết làm tăng độ trễ, gây khó theo dõi và có thể làm bot tốn thêm tài nguyên crawl. URL đích nên trả về nội dung phù hợp và có thể truy cập.

### 2.3. Các mã 4xx thường gặp

- **`400 Bad Request`:** server không thể hoặc không muốn xử lý request do lỗi cú pháp hoặc dữ liệu không hợp lệ.
- **`401 Unauthorized`:** cần xác thực để truy cập. Tên mã có chữ Unauthorized nhưng thường biểu thị chưa cung cấp thông tin xác thực hợp lệ.
- **`403 Forbidden`:** server hiểu request nhưng từ chối cấp quyền truy cập. Có thể do phân quyền, firewall, quy tắc chống bot hoặc cấu hình máy chủ.
- **`404 Not Found`:** không tìm thấy tài nguyên tại URL được yêu cầu. Đây là phản hồi phù hợp khi trang không tồn tại và không có URL thay thế tương đương.
- **`405 Method Not Allowed`:** method được dùng không được hỗ trợ cho tài nguyên; header `Allow` có thể liệt kê method được phép.
- **`410 Gone`:** tài nguyên đã bị loại bỏ và được xác định là không còn tồn tại. Có thể dùng khi nội dung thực sự bị gỡ vĩnh viễn và không có trang thay thế.
- **`416 Range Not Satisfiable`:** phạm vi byte mà client yêu cầu không hợp lệ hoặc không thể đáp ứng.
- **`429 Too Many Requests`:** client gửi quá nhiều request trong một khoảng thời gian; server có thể kèm `Retry-After` để hướng dẫn thời điểm thử lại.

Không phải mọi mã 4xx đều là lỗi SEO. Một trang đã xóa, không có nội dung thay thế và trả về `404` hoặc `410` là cách phản ánh trạng thái hợp lý. Vấn đề xuất hiện khi URL quan trọng bị trả `404` do lỗi triển khai, trang bị chặn nhầm, hoặc hàng loạt URL hợp lệ bị firewall trả `403` hay `429` cho crawler.

### 2.4. Các mã 5xx thường gặp

- **`500 Internal Server Error`:** lỗi chung trong quá trình xử lý phía máy chủ.
- **`501 Not Implemented`:** server không hỗ trợ chức năng hoặc method cần thiết.
- **`502 Bad Gateway`:** gateway hoặc proxy nhận phản hồi không hợp lệ từ máy chủ phía sau.
- **`503 Service Unavailable`:** dịch vụ tạm thời không sẵn sàng, chẳng hạn bảo trì hoặc quá tải. Header `Retry-After` có thể cho biết thời điểm thử lại.
- **`504 Gateway Timeout`:** gateway hoặc proxy không nhận được phản hồi kịp thời từ máy chủ phía sau.

Lỗi 5xx kéo dài có thể khiến người dùng không truy cập được trang và làm crawler giảm tần suất truy cập hoặc tạm thời không lấy được nội dung. Nếu triển khai bảo trì, cần phản hồi nhất quán, chỉ dùng `503` cho tình trạng tạm thời và khôi phục sớm. Không dùng `503` lâu dài để che một trang đã bị gỡ.

## 3. Request header và response header quan trọng

Header là các trường metadata đi kèm request hoặc response. Tên header không phân biệt chữ hoa và chữ thường. Giá trị và quy tắc kết hợp phụ thuộc vào từng header; không nên tùy tiện gộp các header lặp lại thành một chuỗi. HTTP/2 và HTTP/3 có một số quy tắc riêng về biểu diễn và truyền header.

### 3.1. Request header thường gặp

| Header | Hướng truyền | Mục đích |
|---|---|---|
| `Host` | Request | Xác định host trong HTTP/1.1; rất quan trọng khi một IP phục vụ nhiều tên miền. |
| `User-Agent` | Request | Mô tả ứng dụng hoặc crawler gửi request. |
| `Accept` | Request | Nêu những media type client có thể nhận, ví dụ HTML hoặc JSON. |
| `Accept-Language` | Request | Nêu ngôn ngữ ưu tiên của client. |
| `Accept-Encoding` | Request | Nêu thuật toán nén client hỗ trợ, ví dụ gzip hoặc br. |
| `Cookie` | Request | Gửi cookie đã lưu, thường dùng cho session, tùy chọn hoặc trạng thái đăng nhập. |
| `Authorization` | Request | Gửi thông tin xác thực theo cơ chế được máy chủ hỗ trợ. |
| `Referer` | Request | Cho biết URL nguồn dẫn đến request trong những trường hợp trình duyệt gửi trường này; giá trị có thể bị giới hạn bởi chính sách referrer. |
| `If-None-Match` | Request | Gửi ETag đã lưu để hỏi tài nguyên có thay đổi không. |
| `If-Modified-Since` | Request | Hỏi tài nguyên có thay đổi kể từ thời điểm đã lưu không. |
| `Range` | Request | Yêu cầu một phần byte của tài nguyên. |

Request header có thể làm server trả về các phiên bản khác nhau. Ví dụ, `Accept-Language` có thể ảnh hưởng ngôn ngữ, cookie có thể làm nội dung thay đổi theo session và `User-Agent` có thể kích hoạt phiên bản tương thích cho một loại client. Nếu cùng một URL trả nội dung khác nhau theo thiết bị, ngôn ngữ hoặc trạng thái đăng nhập, cần kiểm tra tính nhất quán giữa người dùng và crawler.

### 3.2. Response header thường gặp

| Header | Mục đích | Ý nghĩa khi kiểm tra SEO hoặc website |
|---|---|---|
| `Content-Type` | Mô tả media type và có thể gồm charset | Xác định response là HTML, JSON, ảnh, PDF hay loại dữ liệu khác. |
| `Content-Length` | Cho biết kích thước body theo byte trong trường hợp áp dụng | Hỗ trợ kiểm tra kích thước truyền tải; có thể không xuất hiện trong mọi kiểu truyền. |
| `Content-Encoding` | Cho biết cách mã hóa/nén body | Ví dụ `gzip` hoặc `br`; cần tương thích với `Accept-Encoding` của client. |
| `Content-Language` | Mô tả ngôn ngữ của biểu diễn | Hữu ích cho client; không thay thế cấu trúc URL và `hreflang` trong SEO đa ngôn ngữ. |
| `Location` | Chỉ tài nguyên đích trong phản hồi chuyển hướng hoặc một số ngữ cảnh khác | Dùng để lần theo redirect và xác định URL đích. |
| `Cache-Control` | Điều khiển cách cache lưu và tái sử dụng phản hồi | Giúp quản lý cache trình duyệt, proxy hoặc CDN. |
| `ETag` | Validator định danh phiên bản của tài nguyên | Hỗ trợ request có điều kiện và phản hồi `304`. |
| `Last-Modified` | Thời điểm tài nguyên được sửa đổi gần nhất theo server | Có thể được dùng với `If-Modified-Since`; không tự chứng minh nội dung có giá trị mới. |
| `Vary` | Nêu request header nào ảnh hưởng đến biểu diễn phản hồi | Quan trọng khi nội dung thay đổi theo `Accept-Encoding`, ngôn ngữ hoặc loại client; cấu hình cache cần phản ánh biến thể. |
| `Set-Cookie` | Yêu cầu client lưu cookie | Có thể tạo session hoặc trạng thái cá nhân hóa; cần xem liệu cookie có làm bot nhận nội dung khác hay không. |
| `X-Robots-Tag` | Cung cấp chỉ thị cho crawler hỗ trợ | Có thể áp dụng `noindex`, `nofollow` và các chỉ thị khác cho HTML hoặc tài nguyên không phải HTML. |
| `Link` | Khai báo quan hệ với tài nguyên khác | Có thể mang quan hệ `rel="canonical"` trong response header. |
| `Retry-After` | Đề xuất thời điểm thử lại | Có thể đi cùng `429` hoặc `503` để báo giới hạn hoặc tình trạng tạm thời. |
| `Content-Disposition` | Gợi ý hiển thị inline hay tải xuống | Hữu ích khi kiểm tra PDF hoặc tệp tải về. |

### 3.3. Header ảnh hưởng đến crawl và index

Một số header cần chú ý trong kiểm tra SEO:

**`X-Robots-Tag`** có thể chỉ thị cho crawler hỗ trợ cách xử lý URL. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
X-Robots-Tag: noindex

%PDF-...
```

Trong trường hợp này, tài nguyên PDF có thể được truy cập thành công nhưng vẫn có chỉ thị không lập chỉ mục. Với HTML, chỉ thị tương tự cũng có thể đặt trong thẻ meta robots ở phần head. Cần kiểm tra cả hai vị trí và các chỉ thị kết hợp.

**`Link: <...>; rel="canonical"`** có thể khai báo canonical qua HTTP header, đặc biệt hữu ích với tài nguyên không phải HTML như PDF. Với trang HTML, canonical thường được khai báo bằng phần tử link trong head. Nên tránh gửi các canonical mâu thuẫn giữa HTML, HTTP header và sitemap.

**`Location`** cho biết đích chuyển hướng. Cần kiểm tra URL đích có đúng phiên bản chuẩn (HTTPS, hostname, đường dẫn, dấu gạch chéo) và có tiếp tục chuyển hướng không.

**`Vary`** ảnh hưởng đến cách cache phân biệt các phiên bản phản hồi. Nếu server trả nội dung khác nhau theo `Accept-Language` hoặc `User-Agent` mà cache không được cấu hình đúng, người dùng hoặc bot có thể nhận nhầm phiên bản.

`robots.txt` là một tài nguyên riêng, thường được lấy qua request tới `/robots.txt`; nó không phải response header. Quy tắc trong tệp này điều khiển crawl theo user-agent và đường dẫn. Nếu cần bot đọc được `noindex` trong response, không được chặn chính URL đó bằng robots.txt, vì bot có thể không truy cập được để nhìn thấy chỉ thị.

## 4. Response body và định dạng nội dung

Response body là phần dữ liệu máy chủ trả về sau header. Định dạng body được mô tả chủ yếu bởi `Content-Type`; body có thể là HTML, JSON, XML, ảnh, video, PDF, CSS, JavaScript hoặc dữ liệu nhị phân khác.

Một số media type phổ biến:

| Content-Type | Nội dung |
|---|---|
| `text/html; charset=UTF-8` | Trang HTML |
| `application/json` | Dữ liệu JSON thường dùng cho API |
| `application/xml` | Dữ liệu XML |
| `text/css` | CSS |
| `application/javascript` hoặc `text/javascript` | JavaScript tùy theo cách server cấu hình |
| `image/jpeg`, `image/png`, `image/webp`, `image/svg+xml` | Hình ảnh |
| `application/pdf` | Tài liệu PDF |
| `text/plain` | Văn bản thuần |

### 4.1. Phân biệt header và body

Header mô tả response; body chứa biểu diễn của tài nguyên. Ví dụ, `Content-Type: text/html` cho biết body là HTML, nhưng không cho biết nội dung HTML có hữu ích hay không. Muốn đánh giá nội dung, cần đọc body hoặc xem bản render trong trình duyệt.

Một response `200 OK` có thể chứa:

- Trang HTML đúng chủ đề và có nội dung chính đầy đủ.
- Một trang đăng nhập yêu cầu xác thực.
- Một trang báo lỗi do ứng dụng tự tạo nhưng server vẫn trả `200`.
- HTML gần như rỗng, chờ JavaScript gọi API để tải dữ liệu.
- Nội dung khác nhau theo cookie, ngôn ngữ, thiết bị hoặc địa lý.

Vì thế, kiểm tra status code cần đi cùng kiểm tra response body và bản render. Nếu HTML ban đầu thiếu nội dung, hãy xem JavaScript có tải dữ liệu thành công, có lỗi API hoặc bị chặn tài nguyên quan trọng hay không.

### 4.2. Nén và mã hóa nội dung

`Content-Encoding` mô tả cách body được nén trước khi truyền, ví dụ `gzip` hoặc `br`. Đây không phải `Content-Type`: một trường nói về cách mã hóa truyền tải, trường kia nói về loại dữ liệu. Client cần giải nén trước khi xử lý body.

Charset cho biết cách giải mã ký tự, thường được khai báo trong `Content-Type`, ví dụ `charset=UTF-8`. Nếu charset khai báo không khớp với dữ liệu thực tế, văn bản có thể bị lỗi dấu hoặc hiển thị sai. Với trang tiếng Việt, cần kiểm tra UTF-8 nhất quán ở response và tài liệu.

### 4.3. Nội dung động và kết xuất JavaScript

Website có thể trả HTML ban đầu rồi tải thêm dữ liệu bằng JavaScript. Cần phân biệt:

- **HTML response:** dữ liệu server gửi về ở request tài liệu ban đầu.
- **DOM sau khi render:** cấu trúc mà trình duyệt xây dựng sau khi phân tích HTML và thực thi JavaScript.
- **Nội dung nhìn thấy:** những gì người dùng thực sự thấy sau khi CSS, hình ảnh và các thành phần tương tác được xử lý.

Ba trạng thái này có thể khác nhau. Nếu nội dung chính chỉ xuất hiện sau một API request bị lỗi hoặc phụ thuộc thao tác phức tạp, người dùng và crawler có thể không nhận được nội dung mong muốn. Khi kiểm tra, hãy xem cả response HTML, DOM đã render, request API và lỗi trong Console.

## 5. Cache và request có điều kiện

Cache lưu bản sao phản hồi để giảm thời gian tải và tải xử lý cho máy chủ. Cache có thể tồn tại ở trình duyệt, proxy hoặc CDN. Cấu hình cache cần phù hợp với mức độ thay đổi của nội dung và việc cá nhân hóa.

Ví dụ response:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600
ETag: "article-v12"
Last-Modified: Tue, 15 Dec 2026 02:00:00 GMT
Content-Type: text/html; charset=UTF-8
```

Khi client đã lưu response, lần sau có thể gửi validator:

```http
GET /bai-viet HTTP/1.1
Host: www.example.com
If-None-Match: "article-v12"

```

Nếu nội dung chưa thay đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "article-v12"
Cache-Control: public, max-age=600

```

`304` cho phép client dùng bản cache hiện có, nên response không cần gửi lại toàn bộ body. Đây là phản hồi hợp lệ trong quá trình xác thực cache, không phải lỗi trang. Khi kiểm tra, cần biết client có đang sử dụng cache hay không để tránh kết luận nhầm rằng body bị thiếu.

Một số directive thường gặp:

- `public`: response có thể được cache bởi các cache dùng chung nếu các điều kiện khác cho phép.
- `private`: response dành cho cache riêng của client, không dành cho cache dùng chung.
- `max-age=600`: response còn mới trong khoảng thời gian tính bằng giây theo quy tắc HTTP.
- `no-cache`: có thể lưu response nhưng phải xác thực lại trước khi dùng lại.
- `no-store`: chỉ thị không lưu response vào cache.

Không nhầm `Cache-Control: no-cache` với `noindex`. `no-cache` điều khiển cache HTTP; `noindex` là chỉ thị lập chỉ mục cho crawler hỗ trợ.

## 6. Theo dõi request và response bằng công cụ

### 6.1. Dùng Network trong trình duyệt

Chrome, Edge và các trình duyệt dựa trên Chromium có bảng Network trong Developer Tools. Quy trình cơ bản:

1. Mở trang cần kiểm tra, nhấn `F12` hoặc mở Developer Tools từ menu trình duyệt.
2. Chọn tab **Network** và bật **Preserve log** nếu cần giữ lại request khi chuyển hướng hoặc tải trang mới.
3. Tải lại trang để ghi nhận request từ đầu.
4. Chọn request loại **Document** để xem request header, status code, response header, preview và response body.
5. Chọn các request CSS, JS, image hoặc Fetch/XHR để tìm tài nguyên lỗi hoặc API không trả dữ liệu.
6. Xem cột **Initiator** để tìm thành phần đã khởi tạo request và cột **Timing** để phân tích thời gian chờ, tải và xử lý.
7. Thử cửa sổ ẩn danh hoặc xóa cache khi cần xác định ảnh hưởng của cookie, đăng nhập và cache.

Khi dùng Network, cần phân biệt request chính của tài liệu với các request con. Một trang có thể có document `200` nhưng API `500`, hình ảnh `404` hoặc file JavaScript bị chặn. Những lỗi này có thể làm nội dung hiển thị không đầy đủ.

### 6.2. Dùng curl để xem response

`curl` là công cụ dòng lệnh gửi HTTP request. Trên Windows, có thể gọi `curl.exe` để tránh nhầm với alias PowerShell ở một số môi trường.

Xem response header bằng request HEAD:

```bash
curl.exe -I https://www.example.com/huong-dan
```

Lệnh này thuận tiện nhưng dùng method HEAD. Một số ứng dụng xử lý HEAD khác GET hoặc cấu hình không đầy đủ, vì vậy khi cần xác minh chính xác trang mà bot tải, hãy gửi GET.

Gửi GET, in header và bỏ body khỏi màn hình:

```bash
curl.exe -sS -D - -o NUL https://www.example.com/huong-dan
```

Trên macOS hoặc Linux, thay `NUL` bằng `/dev/null`.

Xem cả header và body trong một lần:

```bash
curl.exe -i https://www.example.com/huong-dan
```

Theo dõi các bước chuyển hướng và response cuối:

```bash
curl.exe -sS -L -D - -o NUL https://www.example.com/duong-dan-cu
```

Xem chi tiết quá trình kết nối và request:

```bash
curl.exe -v https://www.example.com/huong-dan
```

`-v` có thể hiển thị thông tin nhạy cảm trong header như cookie hoặc token nếu request có gửi chúng. Không chia sẻ log chưa được rà soát. Khi cần so sánh, có thể thêm header cụ thể bằng `-H`, nhưng chỉ nên thử những giá trị hợp lệ và không dùng để giả mạo bot nhằm né cơ chế bảo vệ.

Ví dụ kiểm tra phản hồi theo ngôn ngữ:

```bash
curl.exe -sS -D - -o NUL -H "Accept-Language: vi" https://www.example.com/
curl.exe -sS -D - -o NUL -H "Accept-Language: en" https://www.example.com/
```

Nếu status, `Location`, `Content-Language` hoặc nội dung khác nhau, hãy xác định đó là chủ đích theo thị trường hay lỗi định tuyến/cache. `Accept-Language` không thay thế việc kiểm tra URL và `hreflang`.

### 6.3. Kiểm tra trong log máy chủ và CDN

Network tab chỉ quan sát request của phiên trình duyệt đang mở. Log máy chủ hoặc CDN giúp xem những request đã đến hạ tầng, gồm thời gian, URL, method, status, user-agent, IP hoặc thông tin cache tùy cấu hình.

Khi phân tích log, có thể nhóm theo:

- URL và mẫu đường dẫn để tìm nhóm trang trả lỗi.
- Status code để xem tỷ lệ `2xx`, `3xx`, `4xx`, `5xx`.
- User-agent để nhận diện crawler được xác minh hoặc các client khác.
- Thời gian để phát hiện lỗi tăng theo đợt triển khai, chiến dịch hoặc thời điểm quá tải.
- Thời gian phản hồi và trạng thái cache để tìm điểm nghẽn hiệu năng.

User-agent có thể bị giả mạo. Nếu cần xác minh bot tìm kiếm, phải dùng phương pháp xác thực do nhà cung cấp công cụ tìm kiếm công bố, chẳng hạn kiểm tra IP hoặc DNS theo hướng dẫn chính thức. Không kết luận một request là Googlebot chỉ dựa vào chuỗi `User-Agent`.

## 7. Đọc HTTP response trong bối cảnh SEO

HTTP là bằng chứng về cách máy chủ phản hồi một request cụ thể. Nó không tự quyết định toàn bộ khả năng lập chỉ mục hoặc thứ hạng. Cần kết hợp status, header, body, khả năng render, liên kết nội bộ, canonical, sitemap và tín hiệu nội dung.

### 7.1. Phân biệt crawl được và index được

- **Crawl:** crawler có thể gửi request và nhận được tài nguyên.
- **Render:** crawler hoặc trình duyệt xử lý HTML, CSS, JavaScript để hiểu nội dung được tạo ra.
- **Index:** công cụ tìm kiếm quyết định có lưu và sử dụng tài nguyên trong chỉ mục hay không.

Một URL trả `200` có thể crawl được nhưng không được index vì nội dung trùng lặp, chất lượng thấp, không phù hợp hoặc có chỉ thị `noindex`. Ngược lại, một URL bị chặn crawl có thể vẫn được biết đến qua liên kết bên ngoài, nhưng crawler không thể đọc nội dung hoặc chỉ thị trên trang khi bị chặn.

### 7.2. Những tình huống HTTP thường gặp khi làm SEO

| Tình huống | Dấu hiệu cần quan sát | Hướng xử lý |
|---|---|---|
| Trang nội dung hợp lệ | `200`, `Content-Type` là HTML, body có nội dung chính | Kiểm tra thêm canonical, robots directive, render và chất lượng nội dung. |
| URL cũ đã thay thế | `301` hoặc `308`, có `Location` hợp lý | Chuyển thẳng đến URL tương đương cuối cùng; cập nhật liên kết nội bộ và sitemap sang URL đích. |
| Trang tạm thời chuyển hướng | `302` hoặc `307` | Xác nhận lý do và thời hạn; không để redirect tạm thời tồn tại vô thời hạn nếu thay đổi đã trở thành vĩnh viễn. |
| Trang đã xóa | `404` hoặc `410` | Giữ mã phù hợp nếu không có nội dung thay thế; nếu có trang tương đương, chuyển hướng đúng đích. |
| Trang trả lỗi nhưng status là 200 | Body chứa thông báo không tìm thấy hoặc nội dung rỗng | Sửa ứng dụng để trả status phù hợp, tránh soft 404. |
| Crawler bị chặn | `403`, `429` hoặc phản hồi challenge | Kiểm tra firewall, CDN, rate limit và xác minh bot; bảo đảm crawler hợp lệ truy cập được. |
| Máy chủ không ổn định | `500`, `502`, `503`, `504` | Kiểm tra log ứng dụng, proxy, database, tài nguyên và thời gian phản hồi; khôi phục ổn định. |
| Trang hoặc tệp không nên index | `X-Robots-Tag: noindex` hoặc meta robots `noindex` | Xác nhận đây là chủ đích; gỡ chỉ thị nếu URL cần xuất hiện trong kết quả tìm kiếm. |
| Sai phiên bản ngôn ngữ hoặc thiết bị | Header hoặc body thay đổi ngoài dự kiến theo request | Kiểm tra thương lượng nội dung, `Vary`, cookie, redirect theo IP và cấu hình cache. |

### 7.3. Ví dụ chẩn đoán một trang không xuất hiện trên Google

Giả sử trang `/dich-vu/seo` không xuất hiện trong kết quả tìm kiếm. Không nên chỉ nhìn thấy `200 OK` rồi kết luận trang không có lỗi. Hãy kiểm tra theo trình tự:

1. Gửi GET tới URL và ghi lại mọi redirect. Xác nhận URL cuối cùng trả status mong đợi, thường là `200` cho trang đang hoạt động.
2. Xem `Content-Type` có phải HTML hay không; kiểm tra response body có tiêu đề, nội dung chính và liên kết cần thiết không.
3. Tìm `X-Robots-Tag` trong response header và thẻ meta robots trong HTML; xác định có `noindex` ngoài ý muốn không.
4. Kiểm tra URL có bị chặn trong `robots.txt` không. Nếu cần đọc chỉ thị `noindex`, crawler phải được phép crawl URL.
5. Kiểm tra canonical trong HTML hoặc HTTP Link header có trỏ về đúng URL chuẩn không.
6. Mở trang trong trình duyệt và kiểm tra DOM sau render, request API và tài nguyên JavaScript/CSS có lỗi không.
7. Kiểm tra liên kết nội bộ và sitemap để xác nhận URL có thể được khám phá; sau đó dùng công cụ kiểm tra URL của Search Console để xem trạng thái từ góc nhìn của Google.

Kết quả từng bước giúp khoanh vùng vấn đề. Ví dụ, status `200` cùng `X-Robots-Tag: noindex` chỉ ra chỉ thị index; `200` với body rỗng và API `500` gợi ý lỗi render/dữ liệu; `301` tới trang chủ có thể cho thấy redirect quá rộng và không tương đương về nội dung.

## 8. Những sai lầm khi đọc HTTP

- **Chỉ kiểm tra bằng HEAD:** HEAD tiện để xem header nhưng không thay thế GET khi cần xác nhận response body hoặc hành vi thực tế của ứng dụng.
- **Chỉ nhìn status code:** `200` không đảm bảo nội dung đúng; `404` không phải lúc nào cũng là lỗi; `304` là phản hồi cache hợp lệ.
- **Không theo redirect đến cuối:** URL đầu có thể chuyển qua nhiều host hoặc đường dẫn rồi mới đến trang đích; cần ghi nhận toàn bộ chuỗi.
- **Nhầm header với body:** `Content-Type` mô tả body, không phải nội dung; muốn biết trang có trả lời truy vấn hay không cần kiểm tra HTML hoặc bản render.
- **Nhầm `no-cache` với `noindex`:** hai chỉ thị giải quyết hai vấn đề khác nhau.
- **Cho rằng mọi 3xx đều giống nhau:** chuyển hướng vĩnh viễn, tạm thời và chuyển hướng giữ method có ngữ nghĩa khác nhau.
- **Dùng mã lỗi để che lỗi ứng dụng:** trang không tìm thấy nhưng trả `200` tạo soft 404; trang hoạt động nhưng trả `404` khiến client hiểu sai.
- **Bỏ qua biến thể theo client:** cookie, ngôn ngữ, thiết bị, IP và cache có thể làm response khác nhau giữa các phiên truy cập.
- **Coi User-Agent là xác thực:** chuỗi user-agent có thể bị giả mạo; cần xác minh crawler trước khi thay đổi quy tắc bảo vệ.
- **Chia sẻ log nhạy cảm:** request có thể chứa cookie, token, thông tin cá nhân hoặc tham số riêng tư; cần che dữ liệu trước khi gửi cho người khác.

## 9. Quy trình kiểm tra HTTP cho một URL quan trọng

Có thể dùng checklist sau mỗi lần phát hành website, thay đổi URL hoặc điều tra vấn đề crawl/index:

1. **Xác định URL và mục tiêu:** ghi rõ URL chuẩn, thị trường, thiết bị và nội dung cần kiểm tra.
2. **Gửi GET và ghi nhận chuỗi redirect:** lưu method, status từng bước, `Location` và URL cuối.
3. **Kiểm tra request header:** xác định `User-Agent`, `Accept`, `Accept-Language`, cookie hoặc điều kiện nào có thể làm thay đổi response.
4. **Kiểm tra response header:** đọc `Content-Type`, `Content-Encoding`, `Cache-Control`, `Vary`, `X-Robots-Tag`, `Link`, `ETag` và các header liên quan.
5. **Đọc response body:** xác nhận loại dữ liệu, mã hóa ký tự, nội dung chính và thông tin canonical/meta robots nếu là HTML.
6. **Kiểm tra render và tài nguyên con:** xem DOM sau render, request API, CSS, JavaScript, ảnh và font có lỗi không.
7. **Đối chiếu log và công cụ tìm kiếm:** khi cần, so sánh request crawler đã xác minh, log CDN/server và báo cáo Search Console.
8. **Ghi lại bằng chứng:** lưu URL, thời điểm, method, status, header liên quan, trích đoạn body và môi trường kiểm tra; che cookie, token và dữ liệu cá nhân.

## 10. Bảng kiểm nhanh

- [ ] URL được gọi bằng method phù hợp, thường là GET khi kiểm tra nội dung trang.
- [ ] Toàn bộ chuỗi chuyển hướng đã được ghi nhận; URL cuối cùng đúng mục tiêu.
- [ ] Status code phản ánh đúng trạng thái của tài nguyên.
- [ ] `Content-Type` và charset phù hợp với nội dung thực tế.
- [ ] Response body chứa nội dung chính cần thiết và không phải trang lỗi giả trả `200`.
- [ ] Không có `noindex` ngoài ý muốn trong meta robots hoặc `X-Robots-Tag`.
- [ ] Canonical trong HTML hoặc Link header trỏ đến URL đại diện phù hợp.
- [ ] `robots.txt`, firewall, CDN và rate limit không chặn crawler hợp lệ ngoài ý muốn.
- [ ] Các request API và tài nguyên quan trọng tải thành công; nội dung render đầy đủ.
- [ ] Cache và biến thể theo ngôn ngữ, thiết bị hoặc cookie không làm sai nội dung được phân phối.
- [ ] Log hoặc dữ liệu kiểm tra đã được lưu kèm thời điểm và đã che thông tin nhạy cảm.

## Kết luận

HTTP request cho biết client yêu cầu tài nguyên nào và trong điều kiện gì; response cho biết máy chủ xử lý ra sao thông qua status code, header và body. Khi kiểm tra SEO, cần đọc các phần này cùng nhau: status cho biết kết quả request, header mô tả cách xử lý và thuộc tính của phản hồi, còn body cho biết nội dung thực tế được gửi về. Kết hợp Network, curl, log máy chủ và công cụ kiểm tra của công cụ tìm kiếm giúp xác định chính xác lỗi truy cập, chuyển hướng, cache, nội dung hoặc chỉ thị lập chỉ mục.
