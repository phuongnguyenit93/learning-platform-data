# Accept và lựa chọn kiểu dữ liệu phản hồi

## Mục tiêu bài học

Trong hành trình HTTP request–response, client không chỉ yêu cầu một tài nguyên qua URL và method, mà còn có thể cho server biết **kiểu dữ liệu phản hồi** mình xử lý được. Bài này tập trung vào header `Accept`: cách đọc, cách thể hiện mức ưu tiên và cách server lựa chọn media type của response.

Sau bài học, bạn có thể:

- Giải thích mục đích của `Accept` và phân biệt nó với `Content-Type`.
- Đọc media type, media range, wildcard, tham số và trọng số `q` trong `Accept`.
- Xác định biểu diễn phù hợp từ các lựa chọn sẵn có, kể cả các tình huống `q=0` hoặc có nhiều mức wildcard.
- Hiểu trách nhiệm của server với `200 OK`, `406 Not Acceptable` và header `Vary: Accept`.
- Kiểm tra việc thương lượng kiểu dữ liệu bằng request/response HTTP và `curl`.

## 1. Tình huống: cùng tài nguyên, nhiều kiểu dữ liệu phản hồi

Một hệ thống báo cáo cung cấp dữ liệu năm 2026 tại URI:

```text
https://api.example.test/reports/2026
```

Cùng một báo cáo có thể phục vụ nhiều client:

| Client | Kiểu dữ liệu muốn nhận | Lý do |
| --- | --- | --- |
| Ứng dụng web hoặc mobile | `application/json` | Phân tích thành object để hiển thị giao diện |
| Người mở báo cáo trong trình duyệt | `text/html` | Xem trang HTML được trình bày sẵn |
| Phần mềm bảng tính | `text/csv` | Nhập dữ liệu dạng dòng/cột |

Ở cả ba trường hợp, **URI và tài nguyên logic có thể không đổi**. Điểm khác là **representation (biểu diễn)** được chọn để gửi về trong HTTP response.

Client yêu cầu JSON:

```http
GET /reports/2026 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server giả định có JSON và trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"year":2026,"orders":42}
```

Client khác muốn CSV:

```http
GET /reports/2026 HTTP/1.1
Host: api.example.test
Accept: text/csv
```

Server có thể chọn biểu diễn khác:

```http
HTTP/1.1 200 OK
Content-Type: text/csv; charset=utf-8
Vary: Accept

year,orders
2026,42
```

Hai phản hồi đều có thể mang `200 OK`, nhưng `Content-Type` và body khác nhau. Việc lựa chọn này gọi là **content negotiation** theo chiều **media type**, thường diễn ra dựa trên header `Accept` do client gửi.

> Các địa chỉ `example.test` và thông điệp trên là ví dụ minh họa cho một server giả định; chúng không phải một API công khai đang chạy.

## 2. `Accept` nói gì, `Content-Type` nói gì?

`Accept` là request header diễn tả **những media type client có thể chấp nhận trong response**, và có thể nêu mức ưu tiên giữa các loại đó.

`Content-Type` mô tả **media type của nội dung được gửi trong thông điệp hiện tại**. Vì vậy, `Content-Type` có thể xuất hiện ở cả request lẫn response nếu thông điệp có nội dung.

| Vị trí | Header | Diễn giải |
| --- | --- | --- |
| Request | `Accept: application/json` | Client muốn nhận response ở dạng JSON |
| Request có body | `Content-Type: application/json` | Body mà client đang gửi là JSON |
| Response | `Content-Type: application/json` | Body mà server thực tế trả về là JSON |

Ví dụ một thao tác tạo báo cáo:

```http
POST /reports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: text/html

{"year":2026}
```

Request này có nghĩa:

- Client **gửi lên** một JSON document (`Content-Type: application/json`).
- Client muốn server **trả về** HTML nếu thao tác tạo thành công (`Accept: text/html`).

Không có mâu thuẫn: dữ liệu đầu vào và dữ liệu đầu ra của cùng một thao tác có thể dùng hai media type khác nhau.

**Phân biệt lỗi:** Không đáp ứng được kiểu **response** mà client chấp nhận có thể dẫn tới `406 Not Acceptable`; không hỗ trợ media type của **request body** có thể dẫn tới `415 Unsupported Media Type`.

## 3. Cú pháp cơ bản của `Accept`

Một `Accept` có thể chứa một hoặc nhiều **media range**, phân tách bằng dấu phẩy:

```http
Accept: application/json, text/html;q=0.8, text/plain;q=0.5
```

Mỗi media range xác định phạm vi media type mà client nhận được, đôi khi kèm **quality value** (`q`) thể hiện mức ưu tiên. Cấu trúc một media type cơ bản:

```text
type/subtype
```

Ví dụ:

| Media type | Loại dữ liệu thường dùng |
| --- | --- |
| `application/json` | JSON |
| `text/html` | HTML |
| `text/plain` | Văn bản thuần |
| `text/csv` | CSV |
| `application/xml` | XML |
| `image/png` | Ảnh PNG |
| `application/problem+json` | Tài liệu mô tả lỗi theo định dạng Problem Details |

`application/problem+json` và `application/json` là **hai media type khác nhau**; dù nội dung của cả hai có thể được xử lý như JSON, `Accept: application/json` không tự động khớp với `application/problem+json`.

### 3.1. Chấp nhận một loại cụ thể

```http
Accept: application/json
```

Client chỉ công bố sự chấp nhận cho media type `application/json`. Nếu server có JSON, lựa chọn đó phù hợp. Nếu chỉ có HTML, server cần xử lý theo chính sách thương lượng của ứng dụng (xem mục 6).

### 3.2. Chấp nhận nhiều loại

```http
Accept: application/json, text/html
```

Khi không ghi `q`, mỗi mục có trọng số mặc định là `1`. Ví dụ trên **không** có nghĩa rằng JSON đứng trước nên luôn phải được chọn. Server có thể cân nhắc cả hai loại cùng được chấp nhận và quyết định theo khả năng, cấu hình hoặc hợp đồng của endpoint.

### 3.3. Wildcard: chấp nhận cả một nhóm hoặc mọi loại

```http
Accept: text/*
```

Client chấp nhận các subtype thuộc nhóm `text`, chẳng hạn `text/html` và `text/plain`.

```http
Accept: */*
```

Client không đặt giới hạn về media type trong header `Accept`.

```http
Accept: application/json, text/*;q=0.5, */*;q=0.1
```

Ví dụ trên ưu tiên JSON, sau đó cho phép một nhóm văn bản, cuối cùng là các media type còn lại ở mức thấp.

**Lưu ý cú pháp:** Wildcard media range chuẩn có dạng `*/*` hoặc `type/*`. Không nên mặc định rằng `application/*+json` là wildcard chuẩn để khớp mọi subtype có hậu tố `+json`. Nếu cần chấp nhận nhiều media type dạng đó, hãy liệt kê rõ loại được hỗ trợ hoặc sử dụng chiến lược thương lượng được API quy định.

## 4. Trọng số `q`: thể hiện mức ưu tiên của client

`q` (quality value) là số trong khoảng **`0` đến `1`**. Nếu không có `q` thì giá trị mặc định là `1`.

```http
Accept: application/json;q=1.0, text/html;q=0.8, text/plain;q=0.3
```

Ở đây client ưu tiên JSON hơn HTML, và HTML hơn văn bản thuần nếu các điều kiện khác phù hợp.

| Giá trị | Ý nghĩa với media range tương ứng |
| --- | --- |
| `q=1` | Mức ưu tiên cao nhất |
| `q=0.8` | Chấp nhận được nhưng kém ưu tiên hơn `q=1` |
| `q=0.1` | Chấp nhận ở mức ưu tiên thấp |
| `q=0` | Không chấp nhận media range đó, sau khi xét quy tắc khớp |
| Không ghi `q` | Tương đương `q=1` |

`q` là **trọng số ưu tiên**, không phải xác suất, phần trăm dữ liệu được gửi hoặc cam kết chất lượng mạng. Theo cú pháp HTTP, giá trị `q` dùng tối đa **ba chữ số thập phân** (ví dụ `q=0.875`); không sử dụng `q=1.5`.

### 4.1. Ví dụ chọn từ các biến thể có sẵn

Giả sử endpoint có ba biểu diễn: JSON, HTML và CSV. Request:

```http
Accept: application/json;q=0.9, text/html;q=0.6, text/csv;q=0.2
```

Nếu server có đủ cả ba, việc chọn JSON là hợp lý vì client đánh giá nó cao nhất. Nếu server **không có JSON** mà có HTML và CSV, HTML là lựa chọn hợp lý hơn theo ưu tiên đã công bố.

HTTP không áp đặt một thuật toán chấm điểm duy nhất cho mọi server. Ngoài `q`, server còn có thể cân nhắc biến thể sẵn có và chính sách của ứng dụng.

### 4.2. `q=0` là từ chối, không phải chỉ “ít thích”

```http
Accept: application/json;q=0, text/html;q=1
```

Client không chấp nhận JSON và có chấp nhận HTML. Nếu endpoint có HTML, server nên chọn HTML theo nội dung đã thương lượng.

Một ví dụ quan trọng hơn:

```http
Accept: application/json;q=0, application/*;q=0.9
```

Ở đây `application/json` bị loại trừ cụ thể; không nên bỏ qua điều đó chỉ vì quy tắc rộng hơn `application/*` có `q=0.9`.

## 5. Độ cụ thể của media range quan trọng như thế nào?

Khi nhiều media range cùng khớp một kiểu nội dung, **mục cụ thể hơn** thường quyết định mức ưu tiên áp dụng cho kiểu đó. Một loại chính xác cụ thể hơn `type/*`; `type/*` cụ thể hơn `*/*`. Media range có tham số phù hợp có thể cụ thể hơn media range không có tham số.

Xét request:

```http
Accept: text/*;q=0.8, text/html;q=0.4, */*;q=0.1
```

Giả sử server có ba biến thể:

| Biến thể server có | Media range cụ thể nhất khớp | `q` áp dụng |
| --- | --- | --- |
| `text/html` | `text/html;q=0.4` | `0.4` |
| `text/plain` | `text/*;q=0.8` | `0.8` |
| `application/json` | `*/*;q=0.1` | `0.1` |

Do `text/html` được chỉ định cụ thể, nó mang `q=0.4` **chứ không phải** `q=0.8` của `text/*`. Nếu chỉ xét ưu tiên mà client nêu và server có đủ các lựa chọn, `text/plain` là ứng viên được ưu tiên cao nhất.

Đây là lý do không nên triển khai thương lượng bằng quy tắc đơn giản “lấy media range có `q` cao nhất rồi trả kiểu bất kỳ thuộc phạm vi đó”. Cần xử lý **độ khớp với biểu diễn thực tế** trước.

### 5.1. Media type parameter

Một số media type có **tham số** để diễn đạt đặc điểm bổ sung:

```http
Accept: text/html;level=1;q=0.9, text/html;q=0.7
```

Ở ví dụ minh họa này, `level=1` là một media type parameter và `q` là trọng số thương lượng. Không phải media type nào cũng định nghĩa tham số `level`; ứng dụng phải dựa trên quy ước hợp lệ của media type nó hỗ trợ.

```http
Content-Type: text/html; charset=utf-8
```

Trong response, `charset=utf-8` mô tả cách mã hóa ký tự của HTML. Khi thiết kế API, không nên tự ý thêm tham số vào `application/json` để biểu thị phiên bản mà không có hợp đồng rõ ràng; nếu cần versioning, hãy xác định một cơ chế ổn định và kiểm thử khả năng tương thích.

### 5.2. Khi bằng điểm thì sao?

```http
Accept: application/json;q=1, text/html;q=1
```

Cả hai được chấp nhận ở cùng trọng số. Server có thể chọn biến thể ưu tiên nội bộ, ví dụ JSON là mặc định của API. Đừng mặc định rằng vị trí xuất hiện trước sau trong header luôn là tiêu chí quyết định cuối cùng.

## 6. Nếu không có biểu diễn phù hợp: `406 Not Acceptable`

Giả sử endpoint chỉ cung cấp JSON và HTML, nhưng client gửi:

```http
GET /reports/2026 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

Server không có XML. Có hai cách xử lý được ngữ nghĩa HTTP cho phép:

1. **Tôn trọng yêu cầu lựa chọn:** trả `406 Not Acceptable` để báo không có biểu diễn nào phù hợp với các media type đã nêu.
2. **Không áp dụng hạn chế thương lượng:** chọn một biểu diễn mặc định theo chính sách server. Vì thế, không phải mọi request có `Accept` không khớp đều bắt buộc trả `406`.

Một response `406` minh họa:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

No acceptable representation is available.
```

Body lỗi là thông tin chẩn đoán; nó không chứng minh rằng server đã đáp ứng media type XML mà client yêu cầu. Khi thiết kế API tích hợp, nên **quy định rõ** endpoint sẽ trả `406` hay fallback, để client xử lý nhất quán.

Phân biệt với request body không được hỗ trợ:

```http
POST /reports HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<report year="2026"/>
```

Nếu API chỉ chấp nhận JSON làm **đầu vào**, server có thể trả `415 Unsupported Media Type` do `Content-Type: application/xml`; đây là vấn đề khác với việc client muốn nhận JSON bằng `Accept`.

### Khi thiếu header `Accept`

```http
GET /reports/2026 HTTP/1.1
Host: api.example.test
```

Nếu không có `Accept`, theo ngữ nghĩa HTTP client không công bố hạn chế media type nào qua header này. Server có thể chọn biểu diễn mặc định; ví dụ API trả JSON hoặc trang web trả HTML.

Không được suy ra rằng “không gửi `Accept`” đồng nghĩa “client chỉ hiểu JSON”. Nếu client **thực sự không thể xử lý** một định dạng, nó nên công bố rõ ràng bằng `Accept` và vẫn kiểm tra response thực tế.

## 7. Lựa chọn media type phải được phản ánh trong response

Ngay cả khi server đã phân tích `Accept` đúng, response cũng cần phản ánh lựa chọn một cách nhất quán:

- **Status code** cho biết xử lý thành công hay không (ví dụ `200`, `406`).
- **`Content-Type`** cho biết media type thực tế của representation; client dùng nó để chọn parser hoặc renderer.
- **Body** phải thực sự có cú pháp phù hợp với `Content-Type`.
- **`Vary`** phải nêu `Accept` khi server chọn biến thể cho cùng URI dựa trên request header đó và response có thể được cache.

Ví dụ lỗi không nhất quán:

```http
HTTP/1.1 200 OK
Content-Type: application/json

<html><body>Report</body></html>
```

Body là HTML nhưng metadata nói JSON. Một client tin `Content-Type` và parse JSON sẽ thất bại. Đây là lỗi ở hợp đồng response, bất kể client trước đó đã gửi `Accept` như thế nào.

### 7.1. `Vary: Accept` giúp cache không trả sai biến thể

Một cache có thể lưu response của `GET /reports/2026`. Nếu request A yêu cầu JSON, request B yêu cầu HTML, nhưng cache tái sử dụng nhầm response JSON cho B, client sẽ nhận sai loại dữ liệu.

Khi lựa chọn của server phụ thuộc vào `Accept`, response cacheable cần thông báo:

```http
Vary: Accept
```

Cache phải xét giá trị `Accept` trong request mới so với request dùng để lưu response, theo quy tắc HTTP caching, trước khi tái sử dụng response đã lưu.

`Vary` **không tự động khiến mọi response được phép cache**. Quy tắc lưu trữ và tái sử dụng còn phụ thuộc `Cache-Control`, method, status code và các điều kiện liên quan. Nếu server còn thương lượng theo `Accept-Language` hoặc `Accept-Encoding`, giá trị `Vary` cần phản ánh thêm những request header thực sự ảnh hưởng đến việc chọn biểu diễn.

### 7.2. Thương lượng media type khác với nén và ngôn ngữ

Ba loại header có vai trò riêng:

| Khía cạnh cần chọn | Request header | Response mô tả |
| --- | --- | --- |
| **Kiểu dữ liệu**: JSON, HTML, CSV | `Accept` | `Content-Type` |
| **Ngôn ngữ**: tiếng Việt, tiếng Anh | `Accept-Language` | `Content-Language` |
| **Content coding**: gzip, Brotli | `Accept-Encoding` | `Content-Encoding` |

Ví dụ JSON nén gzip vẫn có media type `application/json`; nén không biến nó thành một media type khác. Bài này tập trung vào **`Accept` và media type**, nhưng khi kiểm tra hành trình request–response đầy đủ bạn cần phân biệt cả ba chiều.

## 8. Minh họa từng bước bằng ví dụ kiểm thử

Giả sử một server trên máy bạn có endpoint `http://localhost:8080/reports/2026` và hỗ trợ JSON, HTML, CSV. Các lệnh dưới đây chỉ hoạt động khi **bạn đã chạy một server có endpoint tương ứng**.

### Bước 1: Yêu cầu JSON

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/reports/2026
```

Kiểm tra `Content-Type: application/json` và xem body có phải JSON hợp lệ hay không. `-i` làm `curl` hiển thị cả status line và response header.

### Bước 2: Đổi sang HTML, giữ nguyên URL và method

```bash
curl -i \
  -H 'Accept: text/html' \
  http://localhost:8080/reports/2026
```

So sánh response với bước 1: nếu server hỗ trợ HTML và có thương lượng theo `Accept`, `Content-Type` và body phải thay đổi phù hợp.

### Bước 3: Nêu mức ưu tiên

```bash
curl -i \
  -H 'Accept: application/json;q=0.5, text/csv;q=0.9' \
  http://localhost:8080/reports/2026
```

Khi cả JSON và CSV đều có sẵn, CSV là lựa chọn ưu tiên cao hơn từ góc nhìn client. Nếu kết quả khác, hãy kiểm tra chính sách thương lượng của server.

### Bước 4: Cố ý loại trừ JSON

```bash
curl -i \
  -H 'Accept: application/json;q=0, text/html;q=1' \
  http://localhost:8080/reports/2026
```

Kiểm tra server chọn HTML hoặc xử lý theo hợp đồng đã công bố; đừng chỉ dựa vào mã `200` để kết luận.

### Bước 5: Yêu cầu định dạng không hỗ trợ

```bash
curl -i \
  -H 'Accept: application/xml' \
  http://localhost:8080/reports/2026
```

Nếu endpoint không có XML, quan sát server trả `406` hay áp dụng fallback. Ghi lại cả status code và `Content-Type` thực tế, vì mỗi API có thể có chính sách khác nhau.

### Cách ghi kết quả

| Request `Accept` | Media type server chọn | Status | Kết quả cần đánh giá |
| --- | --- | --- | --- |
| `application/json` | JSON, nếu có | Thường `200` | Body parse được JSON |
| `text/html` | HTML, nếu có | Thường `200` | Body parse/render được HTML |
| `text/csv;q=0.9, application/json;q=0.5` | Thường CSV nếu cả hai có | Thường `200` | Mức ưu tiên đã được xử lý |
| `application/json;q=0, text/html;q=1` | HTML, nếu có | Thường `200` | Không chọn JSON bị từ chối cụ thể |
| `application/xml` | Không có XML | `406` hoặc fallback | Phù hợp hợp đồng endpoint |

Không nên kiểm tra chỉ bằng việc “request gửi `Accept` gì”; kết luận phải dựa trên **status, response header và body**.

## 9. Tình huống thực tế và lỗi thường gặp

### 9.1. Client khai báo quá rộng

```http
Accept: */*
```

Client thực chất chỉ parse được JSON nhưng lại tuyên bố nhận mọi media type. Nếu server trả HTML, lỗi parse là hệ quả có thể dự đoán được. Client nên gửi `Accept: application/json` nếu đó là giới hạn thực tế, rồi xử lý response phù hợp.

### 9.2. Server luôn trả JSON dù có tham số thương lượng

Nếu API quyết định **chỉ hỗ trợ JSON**, đó là thiết kế hợp lệ. Nhưng hợp đồng của endpoint phải nhất quán: khi gặp `Accept` không tương thích, server cần có hành vi rõ ràng (ví dụ `406` hoặc fallback được nêu trong tài liệu) và không nên giả vờ đã chọn một media type khác.

### 9.3. Nhầm thứ tự các mục với `q`

```http
Accept: text/html;q=0.2, application/json;q=0.9
```

Việc HTML đứng trước không làm nó được ưu tiên hơn JSON. Khi cần thể hiện mức ưu tiên, xem `q` cùng với độ cụ thể của các media range.

### 9.4. Nhầm họ JSON với đúng media type

```http
Accept: application/json
```

Không thể tự suy ra client đã chấp nhận tất cả các kiểu kết thúc bằng `+json`. Một endpoint có thể trả lỗi ở `application/problem+json`, nhưng client cần xử lý nó theo hợp đồng và media type được server trả; đừng giả định tất cả JSON-related media types đều khớp chính xác `application/json`.

### 9.5. Chọn đúng body nhưng quên `Vary`

Nếu endpoint dùng `Accept` để chọn JSON hoặc HTML tại cùng URI, cache cần biết yếu tố đó. Nếu không, người dùng sau có thể nhận lại sai biểu diễn mà người dùng trước đã yêu cầu.

### 9.6. Tin rằng `Accept` điều khiển request body

Đây là nhầm lẫn phổ biến khi tích hợp API. `Accept` nói về media type **phản hồi**; muốn biết request gửi JSON hay XML, đọc `Content-Type` của request. Một request hoàn toàn có thể gửi JSON và yêu cầu nhận HTML.

## 10. Bài tập củng cố có đáp án

**Câu 1.** Server có `application/json` và `text/html`. Client gửi:

```http
Accept: text/html;q=0.3, application/json;q=0.9
```

**Đáp án:** JSON được client ưu tiên cao hơn. Nếu server có cả hai và không áp dụng chính sách khác, nên chọn JSON.

**Câu 2.** Server có `text/html`, `text/plain` và `application/json`. Client gửi:

```http
Accept: text/*;q=0.8, text/html;q=0.2, */*;q=0.1
```

**Đáp án:** `text/plain` nhận trọng số `0.8` từ `text/*`; `text/html` nhận `0.2` do mục cụ thể hơn; JSON nhận `0.1` từ wildcard. Nếu chỉ xét mức ưu tiên của client, `text/plain` cao nhất.

**Câu 3.** Client gửi:

```http
POST /items HTTP/1.1
Content-Type: application/xml
Accept: application/json

<item/>
```

API chỉ nhận JSON ở đầu vào. **Mã lỗi nào phù hợp hơn: `406` hay `415`?**

**Đáp án:** `415 Unsupported Media Type` phù hợp vì media type của **request body** không được hỗ trợ. `Accept` không quyết định kiểu dữ liệu đã gửi lên.

**Câu 4.** `Accept` bị bỏ trống hoàn toàn trong request. Server có bắt buộc trả JSON không?

**Đáp án:** Không. Nếu header `Accept` không xuất hiện, nó không hạn chế media type được chấp nhận. Server có thể chọn biểu diễn mặc định.

**Câu 5.** Server dựa vào `Accept` để trả JSON hoặc HTML, và response có thể được cache. Header nào cần quan tâm?

**Đáp án:** `Vary: Accept` để cache phân biệt những request có `Accept` khác nhau; thêm các request header khác vào `Vary` nếu chúng cũng thật sự quyết định lựa chọn biểu diễn.

## Tổng kết

- **`Accept`** cho client diễn đạt media type có thể nhận trong **response**.
- **Media range** có thể là loại cụ thể (`application/json`), nhóm (`text/*`) hoặc mọi loại (`*/*`).
- **`q`** biểu thị mức ưu tiên, với `q=0` là không chấp nhận; **độ cụ thể** của media range có ảnh hưởng đến giá trị áp dụng cho từng biểu diễn.
- **`Content-Type`** của response cho biết định dạng server **thực tế đã gửi**, còn `Content-Type` của request mô tả dữ liệu client gửi lên.
- **`406`** liên quan đến lựa chọn biểu diễn response; **`415`** thường liên quan đến kiểu dữ liệu request body không được hỗ trợ.
- Khi cùng URI có thể trả nhiều media type theo `Accept`, **`Vary: Accept`** giúp cache đánh giá đúng khả năng tái sử dụng response.

Nắm vững `Accept` giúp bạn kiểm tra chính xác “client yêu cầu gì, server chọn gì, response thật sự chứa gì” trong toàn bộ quá trình giao tiếp HTTP client–server.
