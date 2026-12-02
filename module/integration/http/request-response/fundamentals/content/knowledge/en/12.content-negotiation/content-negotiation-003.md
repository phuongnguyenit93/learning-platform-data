# Trọng số ưu tiên `q` và cách đọc các lựa chọn của người gọi

## Mục tiêu

Sau bài học, bạn có thể:

- Đọc một danh sách lựa chọn trong các header `Accept`, `Accept-Language` và `Accept-Encoding` của HTTP request.
- Giải thích `q` (quality value, còn gọi là **trọng số chất lượng/ưu tiên**) theo thang từ `0` đến `1`, kể cả giá trị mặc định khi không ghi.
- Phân biệt **chấp nhận**, **ưu tiên**, **không chấp nhận** và **mẫu đại diện** (wildcard), tránh chọn sai biểu diễn vì chỉ sắp xếp `q`.
- Xác định ảnh hưởng của **độ cụ thể khi khớp** trong `Accept` và hiểu vì sao không thể áp dụng một thuật toán xếp hạng chung cho mọi header.
- Dự đoán kết quả hợp lý, kiểm tra response thực tế và nhận biết khi nào cần xem hợp đồng API, `Content-Type`, `Content-Language`, `Content-Encoding`, `Vary` hoặc `406 Not Acceptable`.

Bài này thuộc chương **Thương lượng nội dung** của module *INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS*: toàn bộ quá trình đọc request/response từ URL, method, status, header và body. Trọng tâm là **đọc đúng ý định client gửi qua các trọng số `q`**, sau đó quan sát xem server đã chọn **biểu diễn** nào cho tài nguyên. Những ví dụ trong bài dùng server giả định, không ngầm định một framework có hành vi mặc định nào.

## 1. `q` trả lời câu hỏi gì?

Cùng tài nguyên `/articles/42` có thể được cung cấp dưới dạng HTML, JSON, tiếng Việt, tiếng Anh, hoặc với các cách nén khác nhau. Client có thể hỗ trợ nhiều biến thể nhưng thích một số biến thể hơn số còn lại.

Ví dụ:

```http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/json;q=1.0, text/html;q=0.6
```

Client thông báo:

- `application/json`: được chấp nhận, **ưu tiên cao** (`q=1.0`).
- `text/html`: cũng được chấp nhận nhưng **ưu tiên thấp hơn** (`q=0.6`).

`q` là **trọng số tương đối** trong một phép thương lượng, không phải phần trăm xác suất server sẽ chọn một biểu diễn. `q=0.6` không có nghĩa là 60% request sẽ trả HTML hay HTML có chất lượng thực tế bằng 60%. Nó cũng **không buộc** server phải hỗ trợ JSON.

Server sẽ đối chiếu sở thích đó với danh sách biểu diễn có sẵn và với chính sách của mình. Với ví dụ trên, server có cả JSON và HTML thì chọn JSON là quyết định tự nhiên; nếu chỉ có HTML, server vẫn có thể trả HTML vì client đã chấp nhận HTML.

### Bốn điều phải tách bạch

| Câu hỏi | Trả lời bằng | Ví dụ |
| --- | --- | --- |
| Client **có thể nhận** biểu diễn nào? | Các mục và khoảng khớp trong request header | `Accept: application/json, text/html` |
| Client **ưu tiên** lựa chọn nào? | Trọng số `q` và quy tắc khớp tương ứng | `application/json;q=1, text/html;q=0.5` |
| Server **có thể tạo/trả** biểu diễn nào? | Khả năng triển khai, dữ liệu và hợp đồng API | Server có JSON, không có XML |
| Server **đã trả** biểu diễn nào? | Response status, metadata và body | `Content-Type: application/json` |

**Không suy kiểu response chỉ từ `Accept`.** Hãy đọc response thực tế.

## 2. Cú pháp và giới hạn của `q`

Trong các header thương lượng, một mục thường có dạng:

```text
<lựa-chọn>;q=<trọng-số>
```

Ví dụ:

```http
Accept: application/json;q=0.9, text/html;q=0.4
Accept-Language: vi;q=1, en;q=0.7
Accept-Encoding: br;q=1, gzip;q=0.8
```

Các lựa chọn ngăn cách bằng dấu phẩy; mỗi mục có thể kèm tham số `;q=...`.

| Giá trị | Nghĩa khi đọc | Ghi chú |
| --- | --- | --- |
| Không ghi `q` | Mặc định `q=1` cho mục đó | `Accept: application/json` tương đương `application/json;q=1` về trọng số |
| `q=1` hoặc `q=1.000` | Mức ưu tiên cao nhất | Không khẳng định server bắt buộc chọn |
| `q=0.8` | Chấp nhận, ưu tiên thấp hơn mục khớp có `q=1` trong cùng tiêu chí | Không phải xác suất |
| `q=0.001` | Vẫn chấp nhận, nhưng mức ưu tiên rất thấp | Phân biệt rõ với `q=0` |
| `q=0` | **Không chấp nhận** mục khớp theo quy tắc của header | Có thể dùng để loại trừ một lựa chọn |
| `q=1.2` hoặc `q=-0.1` | Không hợp lệ | Ngoài thang `0..1` |
| `q=0.1234` | Không đúng cú pháp chuẩn | HTTP giới hạn tối đa **3 chữ số sau dấu thập phân** |

Dạng hợp lệ theo cú pháp chất lượng HTTP gồm các giá trị `0` tới `1`, với tối đa ba chữ số thập phân; nếu phần nguyên là `1`, các chữ số phía sau chỉ được là `0`. Ví dụ:

```text
Hợp lệ: 0, 0.2, 0.75, 0.750, 1, 1.0, 1.000
Không hợp lệ: -0.1, 0.1234, 1.001, 2
```

Nên ghi `q` chính xác theo chuẩn để hành vi các proxy, server và HTTP library có thể dự đoán. Đừng trông chờ parser sẽ tự sửa một giá trị sai thành giá trị gần nhất.

> **Lưu ý:** dấu chấm trong `q=0.7` là dấu thập phân theo cú pháp HTTP, không đổi thành dấu phẩy như cách viết số trong một số ngôn ngữ tự nhiên.

## 3. Ba header thường dùng trọng số `q`

Cùng là `q` nhưng **mỗi header có loại lựa chọn và quy tắc đối sánh riêng**.

| Header trong request | Đối tượng thương lượng | Các lựa chọn điển hình | Header response để kiểm chứng |
| --- | --- | --- | --- |
| `Accept` | Media type của biểu diễn nhận về | `application/json`, `text/html`, `text/*`, `*/*` | `Content-Type` |
| `Accept-Language` | Ngôn ngữ nội dung ưu tiên | `vi`, `vi-VN`, `en-US`, `*` | `Content-Language` |
| `Accept-Encoding` | Content coding có thể giải mã | `br`, `gzip`, `identity`, `*` | `Content-Encoding` (nếu có coding) |

Vì vậy, không thể trộn `Accept: application/json;q=0.9` với `Accept-Language: en;q=0.8` rồi mặc định dùng phép nhân `0.9 × 0.8` làm đáp án chuẩn. HTTP cung cấp ngữ nghĩa các sở thích; **cách server kết hợp nhiều chiều** còn phụ thuộc thuật toán lựa chọn biểu diễn của hệ thống.

## 4. Đọc `Accept`: trọng số đi cùng độ cụ thể

Xem request sau:

```http
Accept: application/json;q=0.9, text/html;q=0.5, */*;q=0.1
```

Client ưu tiên JSON, chấp nhận HTML với mức thấp hơn và có thể nhận media type khác qua `*/*` ở mức thấp. Ký hiệu `*/*` là **wildcard cho mọi media type**; `text/*` là wildcard cho các media type thuộc nhóm `text`.

Nhưng `q` **không thể được đọc tách khỏi quy tắc khớp**. Ví dụ quan trọng:

```http
Accept: application/json;q=0.3, application/*;q=0.9, */*;q=0.1
```

Giả sử server xét ba biểu diễn:

| Biểu diễn có sẵn | Mục khớp cụ thể nhất | Trọng số hiệu lực để so sánh |
| --- | --- | --- |
| `application/json` | `application/json;q=0.3` | `0.3` |
| `application/xml` | `application/*;q=0.9` | `0.9` |
| `text/html` | `*/*;q=0.1` | `0.1` |

**JSON không được tự nâng thành `q=0.9`** chỉ vì cũng khớp `application/*`. Trong thương lượng media type qua `Accept`, mức **cụ thể** hơn có độ ưu tiên khớp cao hơn: `type/subtype` cụ thể hơn `type/*`, rồi mới đến `*/*`; các media parameter còn có thể khiến một media range cụ thể hơn nữa.

Ví dụ về tham số media type:

```http
Accept: text/html;level=1;q=1, text/html;q=0.6, text/*;q=0.2
```

Một biểu diễn `text/html;level=1` có mục khớp cụ thể hơn `text/html` thông thường. Lưu ý `level=1` là **media parameter**, còn `q=1` là **tham số trọng số**: chúng giữ hai vai trò khác nhau. Ví dụ này chỉ có ý nghĩa khi ứng dụng thực sự định nghĩa và sử dụng tham số `level` của media type.

### `q=0` và ngoại lệ cụ thể

```http
Accept: */*;q=1, application/json;q=0
```

Client nói chung chấp nhận mọi media type, **ngoại trừ JSON**. Mục cụ thể `application/json;q=0` phải được tính đến khi đối sánh JSON, dù wildcard mang `q=1`. Nếu server chỉ có JSON, không có biểu diễn nào đáp ứng sở thích được khai báo này. Server có thể trả `406 Not Acceptable` hoặc xử lý theo chính sách/hợp đồng API.

Đừng xây bộ chọn biểu diễn chỉ bằng bước “tìm `q` lớn nhất trong header”: làm vậy sẽ vô tình bỏ qua các ngoại lệ có độ cụ thể cao hơn.

## 5. Đọc `Accept-Language`: ưu tiên và đối sánh ngôn ngữ

Ví dụ:

```http
Accept-Language: vi-VN, vi;q=0.9, en-US;q=0.7, en;q=0.5
```

Cách diễn giải ý định của client:

1. Thích nội dung tiếng Việt dành cho Việt Nam (`vi-VN`, mặc định `q=1`).
2. Chấp nhận tiếng Việt nói chung (`vi`) với `q=0.9`.
3. Chấp nhận tiếng Anh dành cho Mỹ (`en-US`) với `q=0.7`.
4. Chấp nhận tiếng Anh nói chung (`en`) với `q=0.5`.

**Thẻ ngôn ngữ không phải media type**: `vi-VN` diễn tả ngôn ngữ/vùng; nó không bảo đảm server có bản dịch khác biệt với `vi`. Thuật toán đối sánh/fallback cho ngôn ngữ có thể do ứng dụng quy định, ví dụ tìm bản khớp chính xác trước rồi mới xét ngôn ngữ gốc. Không được mặc định mọi server đều tự chuyển `vi-VN` thành `vi` hoặc mọi client đều muốn fallback giống nhau.

Một ví dụ khác:

```http
Accept-Language: fr;q=1, en;q=0.8, *;q=0.1
```

Client thích tiếng Pháp nhất, nhưng nếu chỉ có tiếng Anh, biểu diễn tiếng Anh vẫn có thể được chấp nhận. Wildcard `*` là fallback cho các ngôn ngữ khác với ưu tiên thấp.

### Khi các trọng số bằng nhau

```http
Accept-Language: vi;q=0.8, en;q=0.8
```

Hai lựa chọn cùng trọng số. **Không có bảo đảm phổ quát rằng mục đứng trước luôn thắng**: một số hệ thống coi thứ tự là dấu hiệu ưu tiên, một số dùng chính sách riêng hoặc kiểm tra khả năng cung cấp. Nếu tính ổn định của ngôn ngữ là yêu cầu quan trọng, hãy dùng lựa chọn ngôn ngữ tường minh trong ứng dụng và có kiểm thử cho cơ chế fallback.

### `q=0` có thể loại ngôn ngữ

```http
Accept-Language: vi;q=1, en;q=0
```

Client không muốn tiếng Anh theo danh sách khai báo; server vẫn phải xem xét khả năng cung cấp và chính sách phù hợp. Trong nhiều tình huống, server có thể trả ngôn ngữ mặc định thay vì coi `Accept-Language` là yêu cầu cứng không được vi phạm. Việc xử lý nên được ghi rõ trong hợp đồng ứng dụng.

## 6. Đọc `Accept-Encoding`: ưu tiên nén và ý nghĩa của `identity`

Client có thể gửi:

```http
Accept-Encoding: br;q=1, gzip;q=0.8, identity;q=0.5
```

Nó có thể giải mã Brotli (`br`), gzip, hoặc chấp nhận dữ liệu không nén (`identity`). Nếu server hỗ trợ `br`, việc chọn `br` là hợp lý; nếu chỉ hỗ trợ gzip, gzip vẫn được chấp nhận. Nếu server không sử dụng content coding, `identity` là lựa chọn không nén.

Response có gzip có thể trông như sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[body là các byte nén gzip]
```

`Content-Type` vẫn là JSON; client cần **giải nén gzip rồi mới parse JSON**. Không nhầm `Content-Encoding` với `Transfer-Encoding` hay header `Content-Type`.

### Những trường hợp dễ đọc sai

| Request header | Diễn giải chính |
| --- | --- |
| Không gửi `Accept-Encoding` | Theo ngữ nghĩa HTTP, không có giới hạn content coding do header này khai báo; đừng tự suy ra “chỉ nhận identity” |
| `Accept-Encoding:` với giá trị rỗng | Client **không muốn** response có content coding |
| `Accept-Encoding: gzip;q=1` | Client chấp nhận gzip; `identity` nhìn chung vẫn chấp nhận nếu không bị loại trừ |
| `Accept-Encoding: gzip;q=0` | Không được dùng gzip theo mục khớp này |
| `Accept-Encoding: gzip;q=1, identity;q=0, *;q=0` | Chỉ gzip được chấp nhận trong số các content coding; dữ liệu không nén bị loại |
| `Accept-Encoding: gzip;q=0, *;q=0.5` | Gzip bị loại rõ ràng; wildcard áp dụng cho coding không được nêu đích danh |

**Đặc biệt với `identity`:** nếu không bị loại rõ bằng `identity;q=0` hoặc bằng wildcard `*;q=0` khi không có mục `identity` riêng, biểu diễn không nén thường vẫn được chấp nhận. Vì thế **`Accept-Encoding: gzip` không có nghĩa là “bắt buộc nén gzip”**.

Một số client library tự thêm `Accept-Encoding` và tự giải nén response. Khi gỡ lỗi, cần quan sát **request thực sự gửi trên mạng** và xem thư viện đã biến đổi body nhận được hay chưa.

## 7. Phương pháp đọc danh sách lựa chọn mà không mắc bẫy

Một quy trình đọc phù hợp cho người phát triển API là:

1. **Xác định header nào đang được phân tích.** Các mục của `Accept` là media ranges; `Accept-Language` là language ranges; `Accept-Encoding` là content codings.
2. **Tách các mục theo dấu phẩy và đọc `q`.** Nếu `q` không được ghi, áp dụng mặc định `1`; giữ nguyên giá trị `0` vì đó là tín hiệu loại trừ.
3. **Xét đối sánh cho từng biểu diễn có sẵn.** Dùng cú pháp và quy tắc cụ thể của header; với `Accept`, tính đến độ cụ thể `type/subtype`, wildcard và media parameter.
4. **Tách lựa chọn còn chấp nhận khỏi lựa chọn bị loại.** Đừng để một wildcard ưu tiên cao che mất mục cụ thể có `q=0`.
5. **Xét các yếu tố khác.** Nếu thương lượng đồng thời định dạng, ngôn ngữ và nén, server cần một chính sách nhất quán để kết hợp các tiêu chí.
6. **Kiểm chứng response thực tế.** Đối chiếu status, `Content-Type`, `Content-Language`, `Content-Encoding`, body và `Vary`.

Đây là **quy trình phân tích và thiết kế**, không phải thuật toán chuẩn bắt buộc cho mọi server. HTTP không quy định duy nhất cách server phối hợp các trọng số đến từ những header khác nhau.

### Một minh họa quyết định phía server

Giả sử cùng tài nguyên có hai biến thể:

| Biến thể | Media type | Ngôn ngữ |
| --- | --- | --- |
| A | `application/json` | `en` |
| B | `text/html` | `vi` |

Client gửi:

```http
Accept: application/json;q=1, text/html;q=0.7
Accept-Language: vi;q=1, en;q=0.6
```

- Xét **media type**, A được ưu tiên (`1` so với `0.7`).
- Xét **ngôn ngữ**, B được ưu tiên (`1` so với `0.6`).
- **Không có câu trả lời duy nhất chỉ từ hai header** nếu không biết chính sách server. Server có thể ưu tiên media type, ngôn ngữ hoặc chiến lược điểm tổng hợp đã công bố.

Đừng tuyên bố `1 × 0.6 < 0.7 × 1` nên bắt buộc phải chọn B. Phép nhân có thể là **quy tắc nội bộ của một hệ thống**, chứ không phải công thức mà mọi server HTTP phải tuân thủ.

Nếu hệ thống cần hành vi có thể dự đoán, hãy định nghĩa tiêu chí rõ ràng: ví dụ API bảo đảm JSON trước, rồi chọn ngôn ngữ trong những bản JSON hiện có; hoặc giao diện web bảo đảm ngôn ngữ trước, rồi chọn kiểu hiển thị. Có thể dùng URI theo ngôn ngữ/định dạng nếu muốn người dùng điều khiển lựa chọn trực tiếp.

## 8. Bỏ qua header có nghĩa gì?

Đặt ba trường hợp cạnh nhau để tránh nhầm giữa **không có header**, **không ghi `q`** và **`q=0`**.

| Trường hợp | `Accept` | `Accept-Language` | `Accept-Encoding` |
| --- | --- | --- | --- |
| Header **vắng mặt** | Không đặt giới hạn media type qua header này | Không khai báo ưu tiên ngôn ngữ | Không khai báo giới hạn content coding |
| Mục **không có `q`** | Mục có `q=1` | Mục có `q=1` | Mục có `q=1` |
| Mục có **`q=0`** | Loại media range khớp | Loại language range khớp theo ngữ nghĩa sở thích | Loại content coding khớp |
| Có **wildcard** | `*/*` hoặc `type/*` mở rộng phạm vi media | `*` làm lựa chọn ngôn ngữ dự phòng | `*` áp dụng với coding không được liệt kê đích danh; có quy tắc riêng cho `identity` |

Ví dụ **khác nhau**:

```http
# Request A: không có Accept
GET /articles/42 HTTP/1.1
Host: api.example.test

# Request B: có Accept, nhưng không ghi q
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/json

# Request C: từ chối JSON rõ ràng
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/json;q=0, text/html;q=1
```

- A không khai báo chỉ muốn một loại media type nào.
- B chỉ nêu JSON là loại chấp nhận được theo header `Accept`.
- C nêu HTML chấp nhận được, còn JSON là loại bị từ chối.

Điểm cần nhớ: **một mục thiếu `q`** không giống **toàn bộ header bị thiếu**.

## 9. Một hành trình request–response với `q`

Giả sử server có thể trả JSON và HTML bằng tiếng Việt hoặc tiếng Anh, và hỗ trợ gzip. Client gửi:

```http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/json;q=1, text/html;q=0.4
Accept-Language: vi;q=1, en;q=0.6
Accept-Encoding: gzip;q=0.9, identity;q=0.5
```

Một response hợp lý nếu server có JSON tiếng Việt và chọn nén là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Vary: Accept, Accept-Language, Accept-Encoding

[body JSON tiếng Việt đã được nén gzip]
```

Cách đọc kết quả:

- Server chọn **JSON**: đọc `Content-Type`, không suy từ vị trí đầu tiên của `Accept`.
- Server chọn **tiếng Việt**: đọc `Content-Language`, không suy chắc chỉ từ `Accept-Language`.
- Server chọn **gzip**: đọc `Content-Encoding`; client phải giải mã để lấy JSON.
- `Vary` báo cho cache rằng cách chọn response trong ví dụ này phụ thuộc vào các request header được liệt kê; cache cần xét chúng khi tái sử dụng response.

Lưu ý `Vary` không tự khiến response được cache: việc lưu và dùng lại response còn phụ thuộc `Cache-Control`, status và các quy tắc HTTP caching khác. Một server chỉ phụ thuộc `Accept-Encoding` thì có thể chỉ cần `Vary: Accept-Encoding`. Không thêm header vào `Vary` tùy tiện khi chúng không ảnh hưởng đến lựa chọn.

Thông điệp trên dùng cú pháp HTTP/1.1 để dễ đọc. Với HTTP/2 và HTTP/3, cách đóng gói thông điệp thay đổi, nhưng trọng số `q` trong các trường thương lượng vẫn mang ý nghĩa ngữ nghĩa HTTP tương ứng.

## 10. Điều gì xảy ra nếu không có biểu diễn phù hợp?

Giả sử endpoint chỉ trả JSON, còn client gửi:

```http
GET /articles/42 HTTP/1.1
Host: api.example.test
Accept: application/xml;q=1, application/json;q=0
```

Không có JSON nào được chấp nhận theo `Accept` ở ví dụ này; server có thể phản hồi:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{"title":"Not Acceptable","detail":"No acceptable representation is available."}
```

`406 Not Acceptable` liên quan đến **không chọn được biểu diễn response phù hợp**. Tùy ngữ nghĩa HTTP và hợp đồng API, server cũng có thể bỏ qua các sở thích gửi trong `Accept` và trả một biểu diễn mặc định; ứng dụng cần định nghĩa rõ hành vi mong muốn. Body thông báo lỗi minh họa có thể dùng một media type khác với media type client kỳ vọng vì nó dùng để truyền đạt lỗi.

Đừng nhầm `406` với `415 Unsupported Media Type`:

```http
POST /articles HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json;q=1

<article><title>HTTP</title></article>
```

Nếu server chỉ chấp nhận request body dạng JSON, vấn đề là **`Content-Type` của request không được hỗ trợ**, có thể dẫn đến `415`. Dù client chấp nhận response JSON với `q=1`, điều đó **không** biến request body XML thành JSON.

Tương tự, `404 Not Found` là tài nguyên không tồn tại, `300 Multiple Choices` có thể liên quan đến cơ chế cho client lựa chọn trong một số thiết kế; chúng không phải hệ quả máy móc của `q`.

## 11. Các lỗi đọc và triển khai `q` thường gặp

| Cách hiểu sai | Điều đúng cần áp dụng |
| --- | --- |
| “`q=0.8` nghĩa là khả năng được chọn bằng 80%.” | `q` là trọng số sở thích; không gắn với xác suất |
| “Mục nào có `q` lớn nhất thì server phải trả nó.” | Chỉ xét các **biểu diễn có sẵn và khớp được**; chính sách server vẫn quyết định |
| “`application/*;q=1` sẽ thắng `application/json;q=0` khi chọn JSON.” | Với `Accept`, media range cụ thể hơn quyết định trọng số áp dụng cho JSON |
| “Không viết `q` tức là `q=0`.” | Không viết `q` cho một mục có nghĩa `q=1` |
| “Không gửi `Accept-Encoding` tức là chỉ nhận body không nén.” | HTTP không áp giới hạn content coding như vậy khi header vắng mặt |
| “Thứ tự các mục cùng trọng số luôn quyết định kết quả.” | Không có quy tắc thắng theo thứ tự áp dụng chung cho mọi server/header |
| “Nhân trọng số `Accept` và `Accept-Language` luôn được điểm chuẩn.” | Đây chỉ có thể là thuật toán ứng dụng tự chọn |
| “`q=0` nghĩa là tạm thời ít ưu tiên.” | `q=0` biểu thị **không chấp nhận** đối với mục khớp |
| “Server chọn JSON thì không cần xem `Content-Type`.” | Client cần dựa trên metadata response và xử lý trường hợp server chọn/ghi khác dự đoán |
| “Có `Vary` là response chắc chắn được cache.” | `Vary` ảnh hưởng điều kiện tái sử dụng, không thay thế `Cache-Control` |

Ngoài ra, một số HTTP client tự sinh header thương lượng. Khi thử nghiệm, hãy xem **request đầy đủ trên dây** thay vì chỉ phần header bạn viết trong mã ứng dụng.

## 12. Thực hành với request mẫu

Nếu đã dựng API thử nghiệm hỗ trợ nhiều biểu diễn tại `http://localhost:8080/articles/42`, có thể quan sát response bằng các lệnh sau:

```bash
# Ưu tiên JSON, vẫn chấp nhận HTML
curl -i \
  -H 'Accept: application/json;q=1, text/html;q=0.5' \
  http://localhost:8080/articles/42

# Loại trừ JSON, cho phép media type khác
curl -i \
  -H 'Accept: */*;q=1, application/json;q=0' \
  http://localhost:8080/articles/42

# Đổi thứ tự ưu tiên ngôn ngữ
curl -i \
  -H 'Accept-Language: vi;q=0.4, en;q=1' \
  http://localhost:8080/articles/42

# Cho phép gzip và để curl tự xử lý body nén
curl -i --compressed \
  -H 'Accept-Encoding: gzip;q=1, identity;q=0.5' \
  http://localhost:8080/articles/42
```

Đây là **lệnh thử nghiệm dành cho endpoint do bạn triển khai**, không khẳng định có server đang chạy trên máy. Sau mỗi lệnh, ghi lại:

1. Request có những lựa chọn và `q` nào?
2. Server thực sự trả status code gì?
3. `Content-Type`, `Content-Language` và `Content-Encoding` mô tả gì?
4. Nếu response được cache, `Vary` có phản ánh các tiêu chí dùng để chọn biến thể không?

Hãy thay đổi **một header mỗi lần** để xác định yếu tố nào thực sự ảnh hưởng đến output. Nếu thấy kết quả trái với dự đoán, kiểm tra số biến thể server hỗ trợ, chính sách fallback, các header mà thư viện tự thêm và hợp đồng endpoint.

## 13. Bài tập tự kiểm tra

**Câu 1.** Với `Accept: application/json;q=0.8, text/html;q=1`, server có cả JSON và HTML. Media type nào được client ưu tiên hơn?

**Câu 2.** Với `Accept: application/*;q=1, application/json;q=0`, JSON có được chấp nhận không? Vì sao không thể chỉ chọn giá trị `q` lớn nhất?

**Câu 3.** `Accept-Language: vi, en;q=0.5` nói gì về trọng số mặc định của `vi`? Nó có bảo đảm server có bản dịch tiếng Việt không?

**Câu 4.** Với `Accept-Encoding: gzip;q=1`, server có thể trả dữ liệu không nén không nếu client không có khai báo loại trừ `identity`?

**Câu 5.** Một request có `Accept` thiên về JSON và `Accept-Language` thiên về tiếng Việt; server chỉ có JSON tiếng Anh và HTML tiếng Việt. Có một công thức chuẩn nào bắt buộc chọn một trong hai không?

**Câu 6.** Tại sao phải kiểm tra `Content-Type` và `Vary` sau khi đọc các giá trị `q` trong request?

### Gợi ý trả lời

1. HTML (`q=1`) được client ưu tiên hơn JSON (`q=0.8`), nếu các yếu tố khác tương đương.
2. JSON bị loại bởi mục cụ thể có `q=0`. Wildcard không được ghi đè sự loại trừ đó khi tính mức chấp nhận cho JSON.
3. `vi` có `q=1`; header chỉ nói lên ưu tiên, không tự cung cấp bản dịch.
4. Có. `identity` nhìn chung vẫn được chấp nhận trừ khi có quy tắc loại trừ rõ.
5. Không. Thuật toán kết hợp nhiều chiều là chính sách server/ứng dụng.
6. `Content-Type` xác nhận biến thể thực tế; `Vary` giúp cache phân biệt response được tạo theo những request header có ảnh hưởng.

## Ghi nhớ

Trọng số `q` giúp client diễn tả **mức chấp nhận và thứ tự ưu tiên** trong content negotiation, nhưng `q` không tự chọn response. Cần đọc đồng thời **cú pháp**, **độ cụ thể của mục khớp**, **wildcard**, **`q=0`**, **biểu diễn server có sẵn** và **chính sách fallback**. Sau đó kiểm tra **status, header mô tả và body response** để biết server đã thực sự gửi gì. Cách đọc này giúp tránh các lỗi định dạng, ngôn ngữ, giải nén và cache trong giao tiếp HTTP client–server.
