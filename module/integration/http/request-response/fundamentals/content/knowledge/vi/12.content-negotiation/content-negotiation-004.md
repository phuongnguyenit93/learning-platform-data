# Accept-Language và Content-Language trong biểu diễn ngôn ngữ

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Phân biệt rõ **`Accept-Language` trong request** với **`Content-Language` trong response**.
2. Đọc thẻ ngôn ngữ như `vi`, `vi-VN`, `en-US`, `zh-Hant` và trọng số ưu tiên `q`.
3. Phân tích vì sao cùng một URI có thể trả những biểu diễn khác ngôn ngữ mà vẫn đại diện cho cùng tài nguyên.
4. Giải thích lựa chọn ngôn ngữ khi server chỉ có một số bản dịch, bao gồm cách xử lý fallback và trường hợp không tìm được biểu diễn mong muốn.
5. Kiểm tra mối liên hệ giữa ngôn ngữ được chọn, `Content-Type`, nội dung body, thuộc tính `lang` của HTML và header `Vary` khi có cache.
6. Thực hành đọc cặp thông điệp HTTP request–response và kiểm tra hành vi qua `curl`.

Đây là một bài trong chương **Thương lượng nội dung** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP từ URL, method, header đến status code và body, lựa chọn ngôn ngữ giúp client và server giao tiếp đúng ngữ nghĩa: client **nêu sở thích**, server **chọn biểu diễn**, response **mô tả biểu diễn thực tế**. Trọng tâm bài này là hai header dành cho ngôn ngữ; không cần giả định một framework hoặc thuật toán thương lượng cụ thể.

---

## 1. Bài toán: một tài nguyên, nhiều ngôn ngữ

Giả sử tài nguyên bài học được định danh bởi URI:

```text
https://learn.example.test/lessons/42
```

Hệ thống cung cấp bài này bằng tiếng Việt và tiếng Anh:

| Tài nguyên | Biểu diễn | Ngôn ngữ nội dung | URI dùng để yêu cầu |
| --- | --- | --- | --- |
| Bài học số 42 | Bài học tiếng Việt | `vi` | `/lessons/42` |
| Bài học số 42 | Bài học tiếng Anh | `en` | `/lessons/42` |

Cùng URI có thể trả hai bản nội dung vì **tài nguyên** (resource) là đối tượng được nhận diện, còn **biểu diễn** (representation) là dữ liệu và metadata diễn tả trạng thái tài nguyên. Hai bản dịch có thể cùng thể hiện một bài học, nhưng khác nhau về văn bản, ví dụ và có thể cả thời điểm cập nhật.

Server cần biết **client muốn ngôn ngữ nào**; client cần biết **server đã thực sự trả ngôn ngữ nào**. Hai câu hỏi đó dẫn tới hai header:

- `Accept-Language`: sở thích ngôn ngữ **người gọi mong muốn nhận** trong response.
- `Content-Language`: ngôn ngữ của **đối tượng người đọc mà biểu diễn hướng tới**, do phía gửi biểu diễn khai báo.

**Không có quy tắc “request viết tiếng Việt thì response phải tiếng Việt”.** Thương lượng phụ thuộc header, biến thể server có, cài đặt người dùng và chính sách ứng dụng.

## 2. Vai trò của hai header trong request–response

| Tiêu chí | `Accept-Language` | `Content-Language` |
| --- | --- | --- |
| Vai trò chính | Khai báo ngôn ngữ client ưu tiên **nhận về** | Mô tả ngôn ngữ hướng tới người đọc của **biểu diễn được gửi** |
| Thường xuất hiện | Request | Response |
| Cú pháp | Danh sách **language range**, có thể có `;q=...` | Danh sách **language tag**, không có trọng số `q` |
| Ví dụ | `Accept-Language: vi-VN, vi;q=0.9, en;q=0.5` | `Content-Language: vi` |
| Có buộc server phải phục vụ đúng không? | Không; server có thể thiếu bản dịch và áp dụng fallback | Không phải lời hứa về mọi chuỗi ký tự; mô tả metadata của biểu diễn |
| Liên hệ với cache | Có thể làm server chọn body khác | Là metadata của biến thể đã chọn; cache thường cần `Vary: Accept-Language` khi lựa chọn phụ thuộc header request |

Hai header được sử dụng theo **ngữ nghĩa biểu diễn**, không bị khóa cứng vào một hướng truyền. Ví dụ, request `POST` chứa tài liệu tiếng Việt có thể khai báo `Content-Language: vi` để mô tả **body request**. Điều đó **khác hẳn** `Accept-Language: vi`, vốn nói về ngôn ngữ ưu tiên của **response**.

### Ví dụ HTTP hoàn chỉnh

Client ưu tiên tiếng Việt và chấp nhận tiếng Anh ở mức thấp hơn:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
Accept-Language: vi, en;q=0.6
```

Giả sử server có bản tiếng Việt:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language

<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Hành trình HTTP</title></head>
  <body><h1>Hành trình HTTP</h1></body>
</html>
```

Cách đọc đúng:

1. `GET /lessons/42` yêu cầu tài nguyên số 42; URI không chỉ rõ ngôn ngữ.
2. `Accept: text/html` yêu cầu biểu diễn HTML; đây là **thương lượng định dạng**, không phải ngôn ngữ.
3. `Accept-Language: vi, en;q=0.6` thông báo sở thích tiếng Việt rồi tiếng Anh.
4. `200 OK` cho biết server trả thành công một biểu diễn.
5. `Content-Language: vi` cho biết biểu diễn dành cho người đọc tiếng Việt.
6. `Content-Type: text/html; charset=utf-8` cho biết định dạng HTML và cách mã hóa ký tự; **UTF-8 không có nghĩa là tiếng Việt**.
7. `Vary: Accept-Language` giúp cache phân biệt các request nếu lựa chọn bản dịch của server phụ thuộc vào header đó.

Response vẫn là một thông điệp HTTP hợp lệ nếu server không có bản tiếng Việt và quyết định trả bản tiếng Anh, với metadata và nội dung tiếng Anh tương ứng. Sự có mặt của `Accept-Language` tự nó không tạo ra bản dịch.

## 3. Đọc thẻ ngôn ngữ theo cách thực tế

HTTP dùng các **language tag** và **language range** dựa trên hệ thống gắn thẻ ngôn ngữ BCP 47. Một số ví dụ:

| Giá trị | Cách hiểu phổ biến |
| --- | --- |
| `vi` | Tiếng Việt |
| `vi-VN` | Tiếng Việt với thông tin vùng Việt Nam |
| `en` | Tiếng Anh |
| `en-US` | Tiếng Anh, vùng Hoa Kỳ |
| `en-GB` | Tiếng Anh, vùng Vương quốc Anh |
| `zh-Hant` | Tiếng Trung, chữ Hán phồn thể |
| `zh-Hans` | Tiếng Trung, chữ Hán giản thể |
| `fr-CA` | Tiếng Pháp, vùng Canada |

Một language tag có thể chứa mã ngôn ngữ, script, vùng và các thành phần mở rộng khác. **Vùng không nhất thiết là một bản dịch tách biệt**: server có thể chỉ có bản `vi` dùng chung cho người dùng Việt Nam và người dùng tiếng Việt ở nơi khác.

Ví dụ:

```http
Accept-Language: vi-VN, vi;q=0.9, en-US;q=0.6, en;q=0.4
```

Client thể hiện thứ tự ưa thích:

1. `vi-VN`, mặc định `q=1`.
2. `vi`, `q=0.9`.
3. `en-US`, `q=0.6`.
4. `en`, `q=0.4`.

**Phân biệt tag và range:** `Content-Language` khai báo những *language tag* mô tả biểu diễn đã gửi; `Accept-Language` nhận các *language range* để tìm biểu diễn thích hợp. Các range có thể khớp nhiều tag, tùy quy tắc đối sánh. Ví dụ, với cơ chế *Basic Filtering* của RFC 4647, range `en` khớp `en` và `en-US`; range `en-US` không tự khớp tag `en`. Ứng dụng có thể bổ sung chính sách fallback, nhưng không nên nhầm nó là khớp chính xác.

Các chữ hoa/thường trong tag không làm khác ngữ nghĩa: `en-us` và `en-US` chỉ cùng tag khi so sánh không phân biệt chữ hoa/thường. Cách viết `en-US` thường dễ đọc hơn.

### Wildcard trong `Accept-Language`

```http
Accept-Language: vi;q=1, en;q=0.7, *;q=0.2
```

`*` là range cho các ngôn ngữ còn lại. Ở đây client thích tiếng Việt, chấp nhận tiếng Anh, và cũng mở đường cho những ngôn ngữ khác với mức ưu tiên thấp. Wildcard **không có nghĩa** server phải hỗ trợ tất cả ngôn ngữ trên thế giới.

Ngược lại, `Content-Language` không phải danh sách sở thích. Không gửi `Content-Language: vi;q=1, en;q=0.5`; `q` không thuộc cú pháp của header đó.

## 4. Trọng số `q`: sở thích, không phải xác suất

Trong `Accept-Language`, từng range có thể có **quality value**:

```http
Accept-Language: vi;q=1.0, en;q=0.7, fr;q=0.2
```

| Giá trị `q` | Ý nghĩa |
| --- | --- |
| Không ghi `q` | Mặc định `q=1` cho range đó |
| `q=1` | Mức ưu tiên cao nhất |
| `0 < q < 1` | Chấp nhận với ưu tiên thấp hơn |
| `q=0` | Không chấp nhận language range khớp, xét theo cơ chế thương lượng |
| Ngoài `0..1` | Giá trị không hợp lệ |

Chỉ được ghi tối đa **ba chữ số** ở phần thập phân của `q` theo cú pháp HTTP; ví dụ `q=0.875` là hợp lệ, `q=1.2` và `q=0.1234` không hợp lệ.

**`q=0.7` không phải xác suất 70%** được trả về ngôn ngữ đó, cũng không đánh giá “chất lượng bản dịch” ở mức 70%. Trọng số chỉ giúp server hiểu sự ưu tiên tương đối của client.

Ví dụ:

```http
Accept-Language: ja;q=1, vi;q=0.8, en;q=0.5
```

Nếu server có ba bản dịch `ja`, `vi` và `en`, chọn `ja` là lựa chọn tự nhiên khi không có yếu tố khác. Nếu server chỉ có `vi` và `en`, chọn `vi` là phù hợp với các ưu tiên đã khai báo. Nếu server chỉ có `en`, server **vẫn có thể trả tiếng Anh** vì client đã chấp nhận.

### Cùng trọng số thì sao?

```http
Accept-Language: vi;q=0.8, en;q=0.8
```

Không nên mặc định mục đứng trước sẽ luôn thắng. Một số client cố tình dùng trọng số khác nhau để thể hiện ưu tiên, còn server có thể dùng thứ tự, chính sách ứng dụng hoặc cách đối sánh riêng. HTTP không buộc mọi origin server sử dụng một thuật toán duy nhất để giải quyết các trường hợp đồng hạng.

### `q=0` có nghĩa gì?

```http
Accept-Language: vi;q=1, en;q=0
```

Client thích tiếng Việt và tuyên bố tiếng Anh không được chấp nhận theo danh sách sở thích. Tuy nhiên, xử lý server khi không tìm được bản dịch vẫn cần phân biệt:

- Server có bản tiếng Việt: có thể trả bản tiếng Việt.
- Server chỉ có bản tiếng Anh: có thể chọn hành vi **fallback** theo chính sách hoặc trả `406 Not Acceptable` nếu hệ thống áp dụng yêu cầu ngôn ngữ nghiêm ngặt.
- Việc từ chối mọi response chỉ vì không có bản dịch đúng `Accept-Language` thường không thân thiện với người dùng; ngữ nghĩa HTTP không bắt buộc luôn trả `406` trong trường hợp này.

Để bảo đảm hành vi có thể kiểm thử, hãy mô tả rõ chính sách server và cách người dùng đổi ngôn ngữ.

## 5. Khi thiếu `Accept-Language` và khi server không có bản dịch

Request sau **không khai báo ưu tiên ngôn ngữ**:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: text/html
```

Nếu `Accept-Language` vắng mặt, request **không tuyên bố giới hạn ngôn ngữ** qua header đó. Server có thể dùng một ngôn ngữ mặc định hoặc nguồn thông tin khác (cấu hình ứng dụng, URI, lựa chọn người dùng). Không được suy rằng vắng header đồng nghĩa `Accept-Language: en`.

Bảng tình huống:

| Client gửi | Server chỉ có | Kết quả có thể chấp nhận theo chính sách |
| --- | --- | --- |
| `Accept-Language: vi` | Bản `vi` | Trả `vi`, ví dụ `200 OK` |
| `Accept-Language: vi, en;q=0.5` | Bản `en` | Trả `en` vì đã có trong danh sách |
| `Accept-Language: vi-VN` | Bản `vi` | Có thể fallback `vi` nếu ứng dụng cấu hình; không tự coi là khớp chính xác |
| `Accept-Language: ja` | Bản `vi` | Có thể trả bản mặc định `vi` hoặc `406`, tùy chính sách |
| Không có `Accept-Language` | Bản `vi` và `en` | Chọn mặc định hoặc theo nguồn sở thích khác |

Nếu không có biểu diễn được coi là phù hợp, server có thể dùng `406 Not Acceptable`. Riêng với `Accept-Language`, điều này thường không phải lựa chọn tối ưu cho giao diện người dùng vì một người có thể hiểu thêm ngôn ngữ mà trình duyệt chưa khai báo. `406` cũng không đồng nghĩa `404 Not Found`: tài nguyên có thể tồn tại, chỉ thiếu biểu diễn đáp ứng yêu cầu thương lượng.

## 6. Cách server chọn ngôn ngữ: chính sách fallback phải rõ ràng

HTTP mô tả ý nghĩa các header; **không quy định một thuật toán chọn ngôn ngữ duy nhất** cho mọi ứng dụng. Đối sánh language range có các phương pháp như *Basic Filtering* và *Lookup* trong RFC 4647. Việc sử dụng phương pháp nào và xử lý bản dịch thiếu ra sao thuộc thiết kế hệ thống.

Một chiến lược ví dụ cho ứng dụng có giao diện nhiều ngôn ngữ:

1. Nếu người dùng **chủ động chọn ngôn ngữ** trong giao diện, ưu tiên lựa chọn đã lưu của họ.
2. Nếu URI chỉ định ngôn ngữ (ví dụ `/vi/lessons/42`), dùng ngôn ngữ trong URI theo hợp đồng của trang.
3. Nếu chưa có lựa chọn tường minh, xét `Accept-Language` cùng trọng số và đối sánh được cấu hình.
4. Nếu chưa có bản dịch phù hợp, dùng **ngôn ngữ fallback** đã công bố.
5. Trả `Content-Language` phù hợp với biến thể thực tế, đồng thời bảo đảm body và các metadata khác nhất quán.
6. Cấu hình cache tương ứng với những yếu tố đã quyết định biến thể.

Đây là **chính sách minh họa**, không phải thứ tự do HTTP bắt buộc. Nếu ứng dụng ưu tiên URI hơn tùy chọn đã lưu, hoặc có yêu cầu pháp lý về ngôn ngữ, thứ tự có thể khác.

### Ví dụ giả mã

Giả sử server quản lý sẵn nội dung theo các mã ngôn ngữ `vi` và `en`:

```text
GET /lessons/42
    available = { vi: vietnameseArticle, en: englishArticle }

    if requestedLanguageInUri exists:
        chosen = resolveExplicitLanguage(requestedLanguageInUri, available)
    else if user'sSavedPreference exists:
        chosen = resolveExplicitLanguage(user'sSavedPreference, available)
    else:
        chosen = negotiateLanguage(request.Accept-Language, available)

    if chosen is absent:
        chosen = configuredFallbackLanguage

    response.status = 200
    response.Content-Language = chosen.tag
    response.Content-Type = "text/html; charset=utf-8"
    response.body = renderHtml(chosen.article)
```

Hàm `negotiateLanguage` phải xử lý thẻ ngôn ngữ, `q`, wildcard và quy tắc đối sánh; mã giả không ngụ ý có hàm chuẩn tên như vậy trong HTTP. Nếu hệ thống chọn ngôn ngữ dựa vào tài khoản, cần xem xét tính riêng tư của cache thay vì chỉ đặt `Vary: Accept-Language`.

### Cùng tài nguyên, đổi header thì gì thay đổi?

Giả sử server có hai biến thể và chỉ dùng `Accept-Language` để chọn giữa chúng:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: en, vi;q=0.5
```

Một response hợp lý:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: en
Vary: Accept-Language

<!doctype html>
<html lang="en">
  <body><h1>Understanding HTTP</h1></body>
</html>
```

Ở cùng URI, client khác gửi:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: vi, en;q=0.5
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language

<!doctype html>
<html lang="vi">
  <body><h1>Hiểu về HTTP</h1></body>
</html>
```

**Điểm thay đổi:** văn bản HTML, `Content-Language` và thuộc tính `lang`. **Điểm giữ nguyên:** URI, method `GET`, mục đích tài nguyên và cách diễn giải status `200`.

## 7. `Content-Language` thực sự mô tả điều gì?

`Content-Language` được dùng để mô tả ngôn ngữ tự nhiên của **đối tượng người đọc mà biểu diễn hướng tới**. Nó không nhất thiết xác định ngôn ngữ của từng câu, từng đoạn code hoặc tên riêng xuất hiện trong body.

Ví dụ một bài học tiếng Việt có trích dẫn tiếng Anh:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi

<!doctype html>
<html lang="vi">
  <body>
    <h1>Bài học HTTP</h1>
    <p>Thuật ngữ tiếng Anh là <span lang="en">content negotiation</span>.</p>
  </body>
</html>
```

Header `Content-Language: vi` vẫn hợp lý: bài hướng tới người đọc tiếng Việt. Đoạn `<span lang="en">...` được đánh dấu tiếng Anh trong **cấu trúc HTML**, giúp công cụ hỗ trợ tiếp cận, đọc màn hình hoặc xử lý kiểu chữ nhận biết đúng ngôn ngữ từng phần.

### Biểu diễn song ngữ

Một response có thể khai báo nhiều ngôn ngữ:

```http
Content-Language: vi, en
```

Ví dụ một tài liệu được **thiết kế cho độc giả dùng cả tiếng Việt lẫn tiếng Anh**. Đây là danh sách language tag của cùng biểu diễn, **không phải** thứ tự lựa chọn và **không nhận `q`**. Không đồng nhất danh sách này với một request như `Accept-Language: vi;q=1, en;q=0.7`.

Không cần luôn đặt `Content-Language`: một biểu diễn không hướng đến ngôn ngữ tự nhiên cụ thể, như dữ liệu hình ảnh thuần túy, có thể không có header này. Nếu header xuất hiện, giá trị phải mô tả đúng biểu diễn được gửi.

### `Content-Language` không tự dịch nội dung

Nếu server trả:

```http
Content-Language: vi
```

nhưng body vẫn chứa bản tiếng Anh của toàn bài, metadata và nội dung đang không nhất quán. Việc chỉnh mỗi header không biến ngôn ngữ body. Cần chọn đúng bản dịch, dịch/generate nội dung theo chính sách của hệ thống, rồi khai báo metadata chính xác.

## 8. Đừng nhầm ngôn ngữ với định dạng và mã hóa ký tự

Ba yếu tố sau thường cùng xuất hiện nhưng trả lời **ba câu hỏi khác nhau**:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `Content-Type` | `text/html` hoặc `application/json` | Body ở **định dạng nào**? |
| Tham số `charset` trong `Content-Type` | `charset=utf-8` | Ký tự được **mã hóa như thế nào**? |
| `Content-Language` | `vi` hoặc `en-US` | Biểu diễn dành cho người đọc ở **ngôn ngữ nào**? |

`UTF-8` có thể biểu diễn ký tự tiếng Việt, tiếng Anh và nhiều ngôn ngữ khác. Nó không có nghĩa nội dung đang ở một ngôn ngữ cụ thể.

Với HTML, thuộc tính `lang` giúp mô tả ngôn ngữ của **cây tài liệu và từng phần tử**:

```html
<html lang="vi">
  <body>
    <h1>Đọc thông điệp HTTP</h1>
    <p>Tiếng Anh: <span lang="en">request and response</span>.</p>
  </body>
</html>
```

`Content-Language` là **HTTP representation metadata**; `lang` là metadata **bên trong HTML**. Chúng thường thống nhất với nhau ở trang một ngôn ngữ nhưng phục vụ các mục đích khác nhau.

Với JSON, không có quy tắc chung bắt buộc mọi API phải có thuộc tính `language` trong payload. Nếu API cần một trường ngôn ngữ riêng, đó là **hợp đồng ứng dụng**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language

{
  "id": 42,
  "language": "vi",
  "title": "Đọc thông điệp HTTP"
}
```

`language` trong JSON do ứng dụng thiết kế; HTTP không tự tạo trường này. Tương tự, `Accept-Language` và `Accept` là hai chiều thương lượng khác nhau. Nếu response phụ thuộc **cả hai** header, server nên xem xét khai báo `Vary: Accept, Accept-Language`.

## 9. `Vary: Accept-Language` và nguy cơ cache sai ngôn ngữ

Giả sử một CDN/cache đã lưu HTML tiếng Việt của `GET /lessons/42`. Một client khác yêu cầu cùng URI với `Accept-Language: en`. Nếu cache không biết ngôn ngữ được chọn từ request header, nó có thể trả **nhầm bản tiếng Việt** cho người dùng muốn tiếng Anh.

Với server thực sự chọn ngôn ngữ theo `Accept-Language`, response mẫu:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: public, max-age=600
Vary: Accept-Language

[HTML tiếng Việt]
```

`Vary` cho biết cache phải tính đến giá trị `Accept-Language` của request gốc khi quyết định tái sử dụng response. Không có nghĩa là cache sẽ tự động dịch nội dung; cache chỉ lưu và phục vụ biến thể đã có. `Vary` **không tự cho phép lưu response**: điều kiện cache còn tùy `Cache-Control`, method, status và các quy tắc HTTP caching.

Một ví dụ chuỗi:

```mermaid
sequenceDiagram
    participant A as Client A (vi)
    participant C as Shared cache
    participant S as Server
    participant B as Client B (en)
    A->>C: GET /lessons/42, Accept-Language: vi
    C->>S: Chưa có biến thể phù hợp
    S-->>C: 200, Content-Language: vi, Vary: Accept-Language
    C-->>A: HTML tiếng Việt
    B->>C: GET /lessons/42, Accept-Language: en
    Note over C: Bản vi không khớp khóa Vary
    C->>S: Yêu cầu biến thể phù hợp
    S-->>C: 200, Content-Language: en, Vary: Accept-Language
    C-->>B: HTML tiếng Anh
```

### `Vary` không phải giải pháp cho mọi nguồn sở thích

Nếu server chọn ngôn ngữ dựa vào **tài khoản đang đăng nhập**, cookie hoặc cấu hình trong phiên, `Vary: Accept-Language` **không đủ** vì giá trị header đó chưa chắc phản ánh lựa chọn thực tế. Đối với dữ liệu cá nhân, thường cần kiểm soát cache bằng chính sách phù hợp, ví dụ `Cache-Control: private` hoặc cách phân tách biến thể rõ ràng.

Nếu mỗi ngôn ngữ có URI tường minh như `/vi/lessons/42` và `/en/lessons/42`, cache có thể dễ quản lý hơn vì URI đã chứa yếu tố phân biệt; `Vary: Accept-Language` chỉ cần thiết nếu server vẫn dùng header này để chọn response tại URI đó.

Quá nhiều ngôn ngữ ưu tiên khác nhau và danh sách `Accept-Language` dài có thể làm cache có nhiều biến thể, giảm tỷ lệ hit. Hệ thống cần cân nhắc tính đúng đắn, hiệu năng và số biến thể thực tế.

## 10. Ngôn ngữ được chọn từ đâu: browser, tài khoản hay URL?

Trình duyệt thường tạo `Accept-Language` từ thiết lập ngôn ngữ. Header này mô tả **cấu hình hay sở thích client gửi**, không phải phép xác minh người dùng thuộc quốc gia nào hay chắc chắn đọc được ngôn ngữ nào.

Một ứng dụng có thể cần lựa chọn tường minh để tránh bất ngờ:

| Nguồn ưu tiên | Ví dụ | Ưu điểm | Điều cần lưu ý |
| --- | --- | --- | --- |
| `Accept-Language` | `vi, en;q=0.7` | Tự động chọn ban đầu theo client | Không luôn phản ánh đúng mong muốn hiện tại |
| URI theo ngôn ngữ | `/vi/lessons/42` | Chia sẻ link, cache, truy cập ổn định | Có thêm URI cần quản lý |
| Tùy chọn tài khoản | `preferredLanguage=vi` | Giữ lựa chọn của người dùng | Phải xử lý đăng nhập, bảo mật và cache |
| Cookie hoặc session | `locale=en` | Nhớ sở thích trong phiên | Cache chung không được để lộ dữ liệu cá nhân |
| Mặc định của server | `vi` | Có fallback khi thiếu header | Có thể không phù hợp mọi người |

Đừng thay thế ngôn ngữ người dùng đã chọn chỉ vì browser gửi `Accept-Language` khác sau khi đổi thiết bị. Việc đặt thứ tự ưu tiên là **quyết định của sản phẩm**; các tầng reverse proxy, CDN và backend nên hiểu thống nhất quyết định đó.

Ngoài ra, `Accept-Language` có thể mang thông tin sở thích khá chi tiết. Ứng dụng nên cân nhắc lượng dữ liệu cần thiết khi ghi log hoặc dùng header như tín hiệu nhận dạng client.

## 11. Đọc lỗi và các trường hợp dễ nhầm

### 11.1. Client yêu cầu tiếng Nhật, server chỉ có tiếng Việt

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: ja
```

Một lựa chọn fallback:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi

[HTML tiếng Việt]
```

Một ứng dụng yêu cầu chọn ngôn ngữ nghiêm ngặt có thể trả `406 Not Acceptable` thay vì fallback. **Không suy `406` là bắt buộc** chỉ từ `Accept-Language: ja`. Chính sách và hợp đồng API mới quyết định hành vi cụ thể.

### 11.2. `Content-Language` có mặt trong request

```http
POST /notes HTTP/1.1
Host: learn.example.test
Content-Type: text/plain; charset=utf-8
Content-Language: vi
Accept-Language: en

Đây là ghi chú tiếng Việt.
```

- `Content-Language: vi` mô tả nội dung **request body** hướng tới người đọc tiếng Việt.
- `Accept-Language: en` yêu cầu **ưu tiên response tiếng Anh**.
- `Content-Type: text/plain; charset=utf-8` mô tả định dạng và mã hóa ký tự của request body.

Hai header ngôn ngữ cùng xuất hiện nhưng không mâu thuẫn: chúng nói về **hai hướng dữ liệu**.

### 11.3. Nhầm `Accept-Language` với `Content-Language`

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Có `Accept-Language: vi` thì response chắc chắn tiếng Việt” | Đó là sở thích client; server cần có bản dịch hoặc fallback |
| “`Content-Language: en` là server yêu cầu client gửi tiếng Anh” | Header mô tả biểu diễn server đang gửi, không đặt điều kiện cho request kế tiếp |
| “`Content-Language: vi, en` nghĩa là tiếng Việt được ưu tiên hơn” | Đây là metadata ngôn ngữ của biểu diễn, không chứa trọng số và không có thứ tự ưu tiên |
| “`charset=utf-8` có nghĩa là tiếng Việt” | Charset chỉ nói về mã hóa ký tự |
| “`Accept-Language: vi-VN` luôn khớp bản `vi`” | Phụ thuộc thuật toán khớp và fallback; không phải khớp chính xác |
| “`q=0.7` nghĩa là 70% request trả ngôn ngữ đó” | `q` là trọng số sở thích, không phải xác suất |
| “Chỉ cần `Content-Language` là cache sẽ tự biết chọn bản dịch” | Cache cần `Vary` và cấu hình lưu trữ phù hợp |
| “Body có một câu tiếng Anh thì `Content-Language` phải thêm `en`” | Header mô tả ngôn ngữ hướng tới người đọc của toàn biểu diễn; ngôn ngữ đoạn HTML được mô tả bằng `lang` thích hợp |

## 12. Thực hành kiểm tra request–response

Các lệnh dưới đây là **ví dụ thử trên server do bạn triển khai** tại `http://localhost:8080`; chúng không khẳng định có endpoint đang chạy. Muốn so sánh, server cần có ít nhất một URI và một cơ chế xử lý `Accept-Language` đã cấu hình.

### Thử hai lựa chọn ngôn ngữ

```bash
# Yêu cầu ưu tiên tiếng Việt
curl -i \
  -H 'Accept-Language: vi, en;q=0.5' \
  http://localhost:8080/lessons/42

# Yêu cầu ưu tiên tiếng Anh
curl -i \
  -H 'Accept-Language: en, vi;q=0.5' \
  http://localhost:8080/lessons/42

# Đặt ưu tiên vùng và ngôn ngữ dự phòng
curl -i \
  -H 'Accept-Language: vi-VN, vi;q=0.9, en;q=0.5' \
  http://localhost:8080/lessons/42

# Kiểm tra hành vi fallback khi không có bản dịch
curl -i \
  -H 'Accept-Language: ja' \
  http://localhost:8080/lessons/42
```

### Bảng quan sát

| Trường cần xem | Câu hỏi kiểm tra |
| --- | --- |
| Request `Accept-Language` | Client đã công bố language ranges, `q` và fallback nào? |
| Response status | Server trả `200`, `406` hay status khác? Vì sao? |
| `Content-Language` | Ngôn ngữ khai báo có khớp biến thể thực tế không? |
| `Content-Type` | Body là HTML, JSON hay định dạng khác? |
| Body và `lang` trong HTML | Văn bản có đúng ngôn ngữ? Các đoạn có đánh dấu `lang` phù hợp không? |
| `Vary` | Nếu chọn ngôn ngữ bằng request header, cache có nhận biết được trường ảnh hưởng không? |
| Cache hit/miss | Thay đổi `Accept-Language` có khiến cache trả nhầm biến thể không? |

Nếu chỉ thấy header đúng nhưng body sai ngôn ngữ, cần kiểm tra tầng **render**, dữ liệu bản dịch và cấu hình fallback. Nếu body đúng nhưng client hiển thị sai hoặc công cụ trợ năng phát âm sai, xem lại HTML `lang`, charset và logic phía client.

### Bài tập nhỏ

Cho hai biến thể có sẵn: `text/html` tiếng Việt và `text/html` tiếng Anh. Server có chính sách: chọn ngôn ngữ khớp range ưu tiên cao nhất trong các biến thể có sẵn; nếu không có bản phù hợp, fallback `vi`.

**Request A**

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: en;q=1, vi;q=0.4
```

**Request B**

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: fr;q=1, vi;q=0.7
```

**Request C**

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: ja
```

Hãy xác định ngôn ngữ nào được chọn và giá trị `Content-Language` hợp lý:

- **A:** chọn `en`, vì có bản tiếng Anh và `q=1` cao hơn `vi;q=0.4`.
- **B:** chọn `vi` vì không có bản `fr`, còn `vi` được chấp nhận với `q=0.7`.
- **C:** chọn `vi` theo **chính sách fallback đã nêu**. Nếu không có chính sách đó thì không thể khẳng định response chắc chắn `vi`.

## 13. Câu hỏi tự kiểm tra

1. `Accept-Language` nằm ở phía nào của cuộc trao đổi HTTP và mô tả điều gì?
2. Nếu request là `Accept-Language: en;q=0.8, vi`, ngôn ngữ nào được **ưu tiên**? Ngôn ngữ nào server **chắc chắn** có?
3. Vì sao `vi-VN` và `vi` không luôn đồng nghĩa trong đối sánh language range?
4. `Content-Language: vi, en` có nghĩa là gì? Có chứa trọng số ưu tiên không?
5. Với body HTML có nội dung tiếng Việt và trích dẫn tiếng Anh, khi nào dùng `Content-Language`, khi nào dùng thuộc tính `lang`?
6. Server chọn HTML tiếng Anh hoặc tiếng Việt bằng `Accept-Language` nhưng dùng cache chung: thiếu `Vary` có thể gây lỗi nào?
7. Nếu `Accept-Language: ja` mà server chỉ có nội dung tiếng Việt, `406` có bắt buộc không?
8. Request `POST` có `Content-Language: vi` và `Accept-Language: en` có tự mâu thuẫn không?

**Đáp án định hướng:** (1) Request, sở thích ngôn ngữ response; (2) `vi` được ưu tiên vì mặc định `q=1`, không bảo đảm server có bản nào; (3) tag vùng cụ thể cần thuật toán đối sánh/fallback; (4) cùng biểu diễn dành cho người đọc ở cả hai ngôn ngữ, không có `q`; (5) header cho biểu diễn, `lang` cho phần tử HTML; (6) cache trả nhầm bản dịch; (7) không bắt buộc, tùy chính sách fallback; (8) không, mỗi header mô tả một hướng dữ liệu khác nhau.

## Ghi nhớ

- **`Accept-Language` là lời đề nghị của client**, thể hiện ngôn ngữ mong muốn và mức ưu tiên `q`.
- **`Content-Language` là mô tả của biểu diễn**, cho biết ngôn ngữ hướng tới người đọc mà phía gửi đã chọn; nó không tự tạo bản dịch.
- **Language range, language tag và fallback** là các khái niệm khác nhau; không nên suy ngôn ngữ response chỉ từ thứ tự hoặc từ mã vùng trong request.
- **`Content-Type`, `charset` và `Content-Language`** mô tả ba khía cạnh riêng: định dạng, mã hóa ký tự và ngôn ngữ.
- Khi ngôn ngữ response thay đổi theo `Accept-Language`, **`Vary: Accept-Language`** giúp cache phân biệt biến thể; khi dựa vào cookie/tài khoản cần chính sách cache phù hợp hơn.
- Luôn đọc **request → quyết định server → status/header/body response** như một hành trình thống nhất để tích hợp HTTP đúng ngữ nghĩa.
