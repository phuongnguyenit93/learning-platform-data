# Thương lượng nội dung (content negotiation) và nhu cầu nhiều biểu diễn

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích vì sao **một tài nguyên HTTP** có thể có **nhiều biểu diễn** khác nhau mà vẫn dùng cùng một URI.
- Phân biệt tài nguyên, biểu diễn, định dạng dữ liệu, ngôn ngữ và cách mã hóa nội dung.
- Đọc các header yêu cầu thương lượng (`Accept`, `Accept-Language`, `Accept-Encoding`) và các header mô tả biểu diễn được chọn (`Content-Type`, `Content-Language`, `Content-Encoding`).
- Hiểu cách server lựa chọn biểu diễn, cách client kiểm chứng kết quả và ý nghĩa của `406 Not Acceptable`, `415 Unsupported Media Type`.
- Nhận biết vai trò của `Vary` đối với cache khi nhiều biến thể có cùng URI.

Bài viết nằm trong hành trình **HTTP request–response**: client gửi yêu cầu, server lựa chọn cách trả lời, rồi client diễn giải response dựa trên status code, header và body. Thương lượng nội dung là một phần của việc chọn **body phản hồi phù hợp** trong hành trình đó.

## 1. Vì sao cần nhiều biểu diễn?

Giả sử hệ thống có một bài học tại:

`https://learn.example.test/lessons/42`

Cùng bài học số 42 có thể được sử dụng theo những cách khác nhau:

- **Trình duyệt** cần HTML để hiển thị trang.
- **Ứng dụng di động** cần JSON để lấy dữ liệu và tự dựng giao diện.
- **Người dùng Việt Nam** muốn nội dung tiếng Việt, còn người dùng khác muốn tiếng Anh.
- **Client có hỗ trợ nén** muốn nhận dữ liệu đã nén để giảm dung lượng truyền tải.

Tất cả các yêu cầu trên đều có thể liên quan đến **cùng một tài nguyên logic**: bài học số 42. Điểm khác nhau là **biểu diễn của tài nguyên** mà client nhận được.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Resource (tài nguyên)** | Thực thể hoặc thông tin được nhận diện bằng URI; không đồng nhất với một tệp hay một chuỗi byte cụ thể | Bài học số 42 |
| **Representation (biểu diễn)** | Dữ liệu cùng metadata thể hiện trạng thái của tài nguyên ở một thời điểm | Nội dung bài học dạng JSON tiếng Việt |
| **Media type** | Kiểu định dạng của dữ liệu biểu diễn | `application/json`, `text/html` |
| **Language** | Ngôn ngữ của nội dung hướng tới người đọc | `vi`, `en` |
| **Content coding** | Cách mã hóa/nén dữ liệu biểu diễn khi truyền | `gzip`, `br`, hoặc không mã hóa |
| **Variant (biến thể)** | Một lựa chọn biểu diễn cụ thể trong số các khả năng server cung cấp | HTML tiếng Anh, JSON tiếng Việt |

Ví dụ, server có thể chuẩn bị những biến thể sau cho **cùng URI**:

| Biến thể | Media type | Ngôn ngữ | Mục đích |
| --- | --- | --- | --- |
| A | `text/html` | `vi` | Trang tiếng Việt trên trình duyệt |
| B | `text/html` | `en` | Trang tiếng Anh trên trình duyệt |
| C | `application/json` | `vi` | Dữ liệu cho ứng dụng dùng tiếng Việt |
| D | `application/json` | `en` | Dữ liệu cho ứng dụng dùng tiếng Anh |

Mỗi biến thể còn có thể được gửi ở dạng không nén hoặc nén `gzip`, nếu server có hỗ trợ. **Nhiều biểu diễn không có nghĩa là nhiều tài nguyên**: nội dung, cách trình bày, ngôn ngữ hoặc cách mã hóa có thể khác nhau trong khi danh tính tài nguyên vẫn như cũ.

Tài nguyên cũng **không bắt buộc** phải có nhiều biểu diễn. Một API chỉ cung cấp JSON vẫn có thể dùng HTTP hoàn toàn hợp lệ. Thương lượng nội dung hữu ích khi server thực sự có các lựa chọn để đáp ứng nhiều loại client.

## 2. Content negotiation là gì?

**Content negotiation (thương lượng nội dung)** là cơ chế dùng thông tin trong HTTP request và khả năng của server để chọn một biểu diễn thích hợp cho HTTP response. Trường hợp phổ biến nhất là server đọc các header thể hiện sở thích của client rồi chọn response.

Ý tưởng là:

1. Client cho biết nó **có thể nhận** những định dạng, ngôn ngữ hoặc cách mã hóa nào, có thể kèm mức ưu tiên.
2. Server so sánh các yêu cầu đó với **các biểu diễn thực sự có sẵn** và chính sách của ứng dụng.
3. Server gửi một response với **biểu diễn đã chọn**, hoặc phản hồi phù hợp khi không thể đáp ứng yêu cầu.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    C->>S: GET /lessons/42 + Accept / Accept-Language
    Note over S: Xét các biến thể có sẵn<br/>và mức ưu tiên của client
    S-->>C: 200 OK + Content-Type / Content-Language + body
    Note over C: Đọc metadata của response<br/>rồi xử lý body đúng định dạng
```

Điều quan trọng: **`Accept` là điều client mong muốn; `Content-Type` là định dạng server thực tế đã gửi.** Client luôn phải đọc response thay vì giả định rằng server chắc chắn chọn đúng lựa chọn ưu tiên nhất.

### Phân biệt hướng yêu cầu và hướng phản hồi

| Header | Bên gửi thông thường | Câu hỏi mà header trả lời |
| --- | --- | --- |
| `Accept` | Client trong request | Tôi nhận được loại media nào? |
| `Accept-Language` | Client trong request | Tôi ưu tiên nội dung ở ngôn ngữ nào? |
| `Accept-Encoding` | Client trong request | Tôi hiểu những content coding nào? |
| `Content-Type` | Server trong response | Body này thực tế có media type gì? |
| `Content-Language` | Server trong response | Nội dung này hướng tới người đọc ngôn ngữ nào? |
| `Content-Encoding` | Server trong response | Dữ liệu biểu diễn đã được mã hóa/nén bằng cách nào? |
| `Vary` | Server trong response | Những request header nào đã ảnh hưởng đến việc chọn biểu diễn, để cache phân biệt? |

Những header `Content-*` cũng có thể xuất hiện trong **request có body**, để mô tả dữ liệu client gửi lên. Chúng không phải là các header chỉ dành riêng cho response.

## 3. Đọc một lượt thương lượng request–response

Ví dụ dưới đây dùng một **server giả định** tại `learn.example.test`; đây là thông điệp HTTP minh họa, không phải endpoint công khai để gọi trực tiếp.

Client muốn JSON, ưu tiên tiếng Việt và yêu cầu nội dung chưa nén:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json, text/html;q=0.6
Accept-Language: vi, en;q=0.7
Accept-Encoding: identity
```

Server có JSON tiếng Việt nên chọn biến thể đó:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language, Accept-Encoding

{
  "id": 42,
  "title": "Hành trình HTTP",
  "summary": "Từ request đến response"
}
```

Đọc response theo thứ tự:

- `200 OK`: yêu cầu đã được xử lý thành công.
- `Content-Type: application/json`: body là JSON, ứng dụng cần phân tích dữ liệu theo JSON.
- `Content-Language: vi`: biểu diễn này có nội dung tiếng Việt.
- `Vary: Accept, Accept-Language, Accept-Encoding`: với server giả định này, lựa chọn biến thể có thể phụ thuộc vào cả ba request header; cache cần xét chúng trước khi dùng lại response.
- Không có `Content-Encoding`: ví dụ này gửi JSON không nén theo lựa chọn `identity`.

Một client khác yêu cầu HTML tiếng Anh qua **cùng URI**:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
Accept-Language: en
Accept-Encoding: identity
```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: en
Vary: Accept, Accept-Language, Accept-Encoding

<!doctype html>
<html lang="en">
  <head><title>HTTP Journey</title></head>
  <body><h1>HTTP Journey</h1></body>
</html>
```

**URI và HTTP method không đổi**, nhưng response body khác do header thương lượng khác. Ví dụ trình bày dưới dạng thông điệp HTTP/1.1 dễ đọc; trong HTTP/2 và HTTP/3, header và nội dung được truyền bằng cơ chế framing riêng, còn ý nghĩa thương lượng vẫn tương tự.

## 4. Ba chiều thương lượng phổ biến

### 4.1. Định dạng nội dung với `Accept`

`Accept` khai báo các media type mà client chấp nhận trong response.

```http
Accept: application/json
```

Client chỉ công bố khả năng nhận JSON. Nếu client chấp nhận nhiều lựa chọn:

```http
Accept: application/json;q=1.0, text/html;q=0.7, */*;q=0.1
```

- `application/json;q=1.0`: JSON được ưu tiên cao.
- `text/html;q=0.7`: HTML cũng được chấp nhận nhưng ưu tiên thấp hơn.
- `*/*;q=0.1`: chấp nhận các media type khác với ưu tiên thấp.
- Có thể dùng mẫu như `text/*` để chỉ một nhóm media type.

Giá trị **`q` (quality value)** nằm từ `0` đến `1`; nếu không ghi `q` thì mặc định là `1`. `q=0` nghĩa là loại đó **không được chấp nhận** theo phạm vi khớp của nó. Độ cụ thể của mẫu media type cũng ảnh hưởng đến cách xác định ưu tiên: không thể chỉ lấy tất cả mục, sắp theo `q` rồi bỏ qua `text/*` và các mục cụ thể hơn.

**Lưu ý:** `q` thể hiện sở thích của client, không phải mệnh lệnh buộc server chọn đúng một biểu diễn. Server còn xét các biến thể có sẵn, khả năng tạo dữ liệu, chính sách ứng dụng và các yếu tố triển khai. Nếu request không có `Accept`, không nên tự suy rằng client chỉ nhận JSON hoặc chỉ nhận HTML; theo ngữ nghĩa HTTP, client không nêu giới hạn media type qua header đó.

### 4.2. Ngôn ngữ với `Accept-Language`

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

Client ưu tiên tiếng Việt theo vùng `vi-VN`, sau đó là tiếng Việt nói chung, rồi tiếng Anh. Server có thể dùng đối sánh thẻ ngôn ngữ và các quy tắc fallback của ứng dụng để chọn nội dung phù hợp. `Content-Language` mô tả ngôn ngữ của biểu diễn được gửi, ví dụ:

```http
Content-Language: vi
```

Không được hiểu `Accept-Language` là chỉ dẫn dịch tự động: server phải **có hoặc tạo được** nội dung tương ứng. Một request ưu tiên `ja` vẫn có thể nhận response tiếng Việt hoặc tiếng Anh theo chính sách fallback; client không được mặc định rằng ngôn ngữ gửi đến luôn được thỏa mãn. Đối với giao diện cần ngôn ngữ ổn định, hệ thống có thể kết hợp lựa chọn ngôn ngữ tường minh từ người dùng (ví dụ đường dẫn `/vi/...`) với thương lượng HTTP.

### 4.3. Cách mã hóa/nén với `Accept-Encoding`

```http
Accept-Encoding: br, gzip;q=0.8, identity;q=0.5
```

Client hiểu Brotli (`br`), gzip, và cả dữ liệu chưa nén (`identity`). Nếu server chọn gzip thì response có:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[body là các byte đã nén gzip]
```

Trong ví dụ này, body **không còn là JSON dạng văn bản có thể đọc trực tiếp trên đường truyền**; client giải mã gzip rồi mới phân tích JSON. `Content-Type` vẫn nói về media type của nội dung sau khi giải mã content coding.

Cần phân biệt:

- **`Content-Type`**: dữ liệu có định dạng gì (ví dụ JSON, HTML).
- **`Content-Encoding`**: dữ liệu biểu diễn được nén/mã hóa nội dung như thế nào (ví dụ gzip).
- **`Transfer-Encoding`**: cơ chế truyền/framing của thông điệp trong HTTP/1.1, chẳng hạn `chunked`; nó không thay thế `Content-Encoding`.

Không phải cứ có `Accept-Encoding: gzip` là server nhất thiết phải nén: lựa chọn thực tế còn phụ thuộc kích thước, loại dữ liệu, cấu hình và khả năng server. Nếu thiếu `Accept-Encoding`, đừng suy đơn giản rằng client chỉ hỗ trợ `identity`; quy tắc HTTP về việc chấp nhận content coding khi header vắng mặt cần được áp dụng đúng. Với client hoặc thư viện cụ thể, hãy kiểm tra cách chúng tự động giải nén trước khi tự xử lý body.

## 5. Server lựa chọn biểu diễn như thế nào?

HTTP định nghĩa ý nghĩa của các trường thương lượng; **không bắt mọi server dùng một thuật toán xếp hạng duy nhất**. Một quy trình triển khai đơn giản có thể là:

1. **Xác định tài nguyên** từ URI và method, ví dụ `GET /lessons/42`.
2. **Liệt kê biến thể có thể cung cấp**: JSON/HTML, tiếng Việt/tiếng Anh, có hoặc không nén.
3. **Đọc các sở thích** trong `Accept`, `Accept-Language` và `Accept-Encoding`; xét `q`, wildcard, mức cụ thể và khả năng tương thích.
4. **Chọn biến thể** theo hợp đồng API và chính sách fallback; khi các lựa chọn tương đương, server có thể áp dụng thứ tự ưu tiên riêng.
5. **Trả metadata chính xác** của biến thể đã chọn và `Vary` tương ứng với những request header thực sự quyết định lựa chọn đó.
6. **Xử lý trường hợp không có lựa chọn phù hợp** bằng một response thích hợp.

Ví dụ server hỗ trợ bốn biến thể A–D ở mục 1. Client yêu cầu:

```http
Accept: application/json;q=0.9, text/html;q=0.5
Accept-Language: vi;q=0.9, en;q=0.4
```

Nếu JSON tiếng Việt có sẵn, server **có lý do để ưu tiên** biến thể C. Tuy nhiên, không nên coi phép nhân các giá trị `q` giữa nhiều header là công thức chuẩn bắt buộc của HTTP: cách kết hợp sở thích và lựa chọn biến thể là quyết định của triển khai.

### Proactive và reactive negotiation

Có hai cách tổ chức thương lượng thường gặp trong lý thuyết HTTP:

| Cơ chế | Cách thực hiện | Điểm cần chú ý |
| --- | --- | --- |
| **Proactive / server-driven** | Client gửi thông tin sở thích; server tự chọn một biểu diễn và trả response | Thường dùng với `Accept*`; phải xử lý cache đúng bằng `Vary` |
| **Reactive / agent-driven** | Server cho client biết các lựa chọn; client chọn và gửi yêu cầu tiếp theo | Có thể dùng trang/liên kết liệt kê phiên bản, hoặc `300 Multiple Choices` trong một số thiết kế; không có một cách trình bày lựa chọn được triển khai thống nhất ở mọi client |

Một ứng dụng cũng có thể cung cấp URI riêng như `/lessons/42.json` hoặc `/vi/lessons/42`. Đây là cách **chọn biểu diễn tường minh qua URI**, có thể bổ sung cho thương lượng bằng header; thiết kế nào phù hợp tùy nhu cầu điều hướng, bookmark, cache và hợp đồng API.

## 6. Khi nào gặp 200, 406, 415?

Ba mã trạng thái này dễ gây nhầm lẫn trong bài toán định dạng:

| Tình huống | Kết quả điển hình | Giải thích |
| --- | --- | --- |
| `GET` gửi `Accept: application/json` và server có JSON | `200 OK` | Có biểu diễn đáp ứng yêu cầu |
| `GET` chỉ chấp nhận XML nhưng server chỉ có JSON/HTML | Có thể là `406 Not Acceptable` | Server không có biểu diễn được coi là chấp nhận theo yêu cầu |
| `POST` gửi body XML nhưng endpoint chỉ nhận JSON | `415 Unsupported Media Type` | **Định dạng dữ liệu request** không được endpoint hỗ trợ |
| `GET` ưu tiên tiếng Nhật nhưng server chỉ có tiếng Việt | Có thể trả `200` với ngôn ngữ fallback | Sở thích ngôn ngữ không đảm bảo có đúng bản dịch |
| URI tài nguyên không tồn tại | `404 Not Found` | Lỗi xác định tài nguyên, không phải lỗi thương lượng biểu diễn |

Ví dụ client yêu cầu response XML:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Nếu server không hỗ trợ XML, server **có thể** trả:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"title":"Not Acceptable","detail":"No XML representation is available."}
```

`406` là tín hiệu liên quan đến **biểu diễn phản hồi**. Theo ngữ nghĩa HTTP, server trong một số trường hợp cũng có thể bỏ qua sở thích trong `Accept` và gửi một biểu diễn mặc định; hợp đồng của từng API nên quy định rõ hành vi. Phần body lỗi minh họa ở trên không nhất thiết phải có định dạng mà client đã yêu cầu, vì mục đích của response là báo lỗi không thể chọn biểu diễn phù hợp.

Ngược lại, khi client **gửi dữ liệu lên**:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

Nếu endpoint chỉ xử lý JSON làm request body, server có thể trả `415 Unsupported Media Type`. `Accept: application/json` chỉ nói rằng client muốn **response** JSON; nó không khiến body XML của **request** trở thành JSON.

**Quy tắc ghi nhớ:** `Accept` liên quan điều client muốn **nhận về**; `Content-Type` trong request mô tả điều client **gửi lên**. Vì vậy `406` và `415` thường xử lý hai hướng khác nhau của cùng cuộc giao tiếp HTTP.

## 7. `Vary`: điều kiện bắt buộc nghĩ đến khi có cache

Thương lượng làm xuất hiện một thách thức: **cùng URI** có thể trả **body khác nhau**. Cache HTTP cần biết khi nào một response đã lưu có thể dùng lại cho request mới.

Giả sử:

1. Client A gọi `GET /lessons/42` với `Accept: application/json` và nhận JSON.
2. Một cache chung lưu response đó.
3. Client B gọi cùng URI với `Accept: text/html`.

Nếu cache chỉ xét URI mà không xét các yếu tố đã ảnh hưởng đến lựa chọn biểu diễn, B có thể nhận nhầm JSON. Server cần gửi `Vary` phù hợp, chẳng hạn:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Điều này báo rằng cache phải so sánh các request header được nêu khi quyết định dùng lại response đã lưu. Khi server chỉ thay đổi biểu diễn theo `Accept-Encoding`, một ví dụ tối giản sẽ là `Vary: Accept-Encoding`. Chỉ đưa vào `Vary` những trường thực sự ảnh hưởng đến lựa chọn, vì thêm quá nhiều chiều biến thể làm giảm hiệu quả cache.

`Vary` **không tự cho phép cache lưu mọi response**: khả năng lưu trữ và tái sử dụng vẫn chịu sự chi phối của method, status code, `Cache-Control` và các quy tắc caching HTTP khác.

## 8. Thực hành đọc và kiểm tra

Giả sử bạn đang phát triển server giả định tại `https://learn.example.test`, có thể quan sát cách nó xử lý những request sau bằng `curl`:

```bash
# Yêu cầu JSON tiếng Việt
curl -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  https://learn.example.test/lessons/42

# Cùng URI, yêu cầu HTML tiếng Anh
curl -i \
  -H 'Accept: text/html' \
  -H 'Accept-Language: en' \
  https://learn.example.test/lessons/42

# Thử một media type không được server hỗ trợ
curl -i \
  -H 'Accept: application/xml' \
  https://learn.example.test/lessons/42

# Cho phép nén gzip; --compressed để curl xử lý giải nén
curl -i --compressed \
  -H 'Accept-Encoding: gzip' \
  https://learn.example.test/lessons/42
```

Đây là **lệnh kiểm thử mẫu** cho endpoint do bạn tự triển khai; tên miền `example.test` không đại diện cho dịch vụ đang chạy.

Khi kiểm tra, hãy nhìn **đồng thời** status code, request header, response header và body. Một bảng kiểm thử tối thiểu:

| Thay đổi trong request | Quan sát cần xác nhận |
| --- | --- |
| Đổi `Accept` từ JSON sang HTML | `Content-Type` và cú pháp body có thay đổi đúng không? |
| Đổi `Accept-Language` từ `vi` sang `en` | `Content-Language` và nội dung hiển thị có đồng nhất không? |
| Thử `Accept-Encoding: gzip` | Nếu server nén, có `Content-Encoding: gzip` và client giải nén được không? |
| Gửi một media type không được hỗ trợ | Server có tuân thủ hành vi được công bố trong hợp đồng API không? |
| Gọi lặp lại qua cache với các header khác nhau | Response có đúng biến thể và `Vary` tương ứng không? |

Có thể thử thêm `Accept: application/json;q=0, text/html;q=1` để bảo đảm server không chọn JSON chỉ vì thứ tự hoặc vì đó là định dạng mặc định. Khi đánh giá kết quả, hãy nhớ server được phép có chính sách fallback, nên bài kiểm thử phải dựa trên hợp đồng thực tế của hệ thống.

## 9. Các nhầm lẫn phổ biến

**“Một URL chỉ có một response body.”** Không đúng. URI nhận diện tài nguyên; biểu diễn phụ thuộc vào trạng thái hiện tại và có thể phụ thuộc vào yêu cầu thương lượng. Body còn có thể khác nhau theo thời gian ngay cả khi các header không đổi.

**“Có `Accept: application/json` thì response chắc chắn là JSON.”** Không chắc. Server cần có hỗ trợ và có thể có hành vi fallback hoặc trả lỗi. Client nên đọc `Content-Type`, status code và xử lý bất tương thích một cách chủ động.

**“`Content-Type` và `Content-Encoding` đều là định dạng.”** Chúng phục vụ hai lớp khác nhau: JSON/HTML là media type; gzip/Brotli là content coding. Nén không biến JSON thành một media type mới.

**“`Accept-Language` tự tạo bản dịch.”** Không. Header chỉ nêu lựa chọn của client; nguồn dữ liệu và logic dịch/biên soạn phải có ở ứng dụng.

**“Chỉ cần sửa body, không cần sửa header.”** Dễ làm client parse sai dữ liệu hoặc cache trả sai biến thể. `Content-Type`, `Content-Language`, `Content-Encoding` và `Vary` cần phản ánh đúng lựa chọn của server.

**“Thương lượng qua header thay thế được mọi URL tường minh.”** Không luôn đúng. Hệ thống có thể ưu tiên URI riêng cho phiên bản ngôn ngữ, tài liệu có bookmark, SEO hoặc hợp đồng tích hợp cần ổn định.

**“Content negotiation chỉ dùng cho GET.”** Không đúng. Request của nhiều method có thể khai báo `Accept` cho **response**; riêng request có body còn dùng `Content-Type` để mô tả payload gửi lên. Tuy nhiên GET là ví dụ dễ thấy nhất vì nó thường truy xuất biểu diễn của tài nguyên.

## 10. Tự kiểm tra hiểu bài

1. Với cùng `GET /lessons/42`, vì sao một trình duyệt có thể nhận HTML còn một ứng dụng di động nhận JSON?
2. Header nào mô tả **khả năng chấp nhận JSON** của client? Header nào mô tả **response thực tế là JSON**?
3. Khi client gửi `Accept-Language: vi, en;q=0.6`, thông tin nào là sở thích và thông tin nào vẫn do server quyết định?
4. Nếu response có `Content-Type: application/json` và `Content-Encoding: gzip`, ứng dụng cần thực hiện những bước nào để lấy đối tượng JSON?
5. Vì sao cache dùng chung URI cần quan tâm `Vary: Accept`? Điều gì xảy ra nếu server trả biến thể theo `Accept` nhưng không khai báo cho cache?
6. Trường hợp nào liên quan đến `406`, trường hợp nào liên quan đến `415`?

## Kết luận

Trong HTTP request–response, **tài nguyên** là thứ client muốn tương tác, còn **biểu diễn** là dữ liệu cụ thể server gửi để thể hiện tài nguyên đó. Content negotiation giúp cùng một tài nguyên phục vụ các client khác nhau về **media type**, **ngôn ngữ** và **content coding**. Client nêu sở thích qua các trường `Accept*`, server quyết định biến thể dựa trên khả năng thực tế, phản hồi bằng metadata `Content-*` chính xác, và khai báo `Vary` khi lựa chọn ảnh hưởng đến việc dùng lại response qua cache.

Khi thiết kế hoặc debug một API, hãy xem request và response như **một cặp**: header yêu cầu, status code, header mô tả, body thực tế và hành vi cache phải nhất quán với nhau.
