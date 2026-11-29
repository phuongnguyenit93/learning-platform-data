# Lặp lại yêu cầu có thể trả trạng thái khác dù hiệu ứng không đổi

## Mục tiêu bài học

Sau khi học bài này, bạn có thể:

1. Giải thích vì sao **tính lũy đẳng (idempotency)** của một HTTP request liên quan đến **hiệu ứng dự định trên server**, không phải việc mọi lần gửi đều có cùng **HTTP status code** hoặc cùng response body.
2. Phân tích các chuỗi kết quả như **`PUT: 201 → 200/204`**, **`DELETE: 204 → 404`**, và **`PUT có điều kiện: 201/204 → 412`** mà không kết luận nhầm thao tác đã bị thực hiện hai lần.
3. Phân biệt **phương thức lũy đẳng** theo HTTP với **hợp đồng nghiệp vụ chống lặp**, đặc biệt khi dùng `POST` và `Idempotency-Key`.
4. Giải thích vì sao timeout, response bị mất, proxy error, cache validation hoặc thay đổi trạng thái từ tác nhân khác khiến việc đánh giá theo status đơn lẻ trở nên nguy hiểm.
5. Thiết kế **cách kiểm thử hiệu ứng cuối** bằng kiểm tra tài nguyên, số bản ghi, transaction reference, ETag và side effect thay vì chỉ assert rằng hai status phải giống nhau.
6. Đề xuất hành vi retry có giới hạn và cách xử lý các status khác nhau theo ngữ nghĩa của từng endpoint.

Bài thuộc chương **Thử lại và lũy đẳng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response từ URL, method, header, body, status code, phiên bản giao thức tới kết nối và lỗi truyền tải, một client có thể buộc phải gửi lại yêu cầu vì response trước đó không đến được. Bài này tập trung vào điều dễ gây hiểu lầm nhất khi quan sát retry: **status lần hai khác lần một không đủ để chứng minh hiệu ứng nghiệp vụ lần hai khác lần một**.

> **Ghi nhớ ngay từ đầu:** `201 Created` rồi `200 OK`, `204 No Content` rồi `404 Not Found` hoặc `204 No Content` rồi `412 Precondition Failed` có thể là những kết quả hợp lý khi lặp lại thao tác đã đạt mục tiêu. **Phải xét hợp đồng và trạng thái cuối**, không áp dụng một phép so sánh status cứng nhắc cho mọi endpoint.

---

## 1. “Trạng thái” có hai nghĩa cần tách biệt

Trong chủ đề này, cụm “trạng thái khác” dễ bị đọc theo hai cách:

- **HTTP status code:** mã server trả trong status line, chẳng hạn `201`, `204`, `404` hoặc `412`.
- **Trạng thái tài nguyên/nghiệp vụ:** dữ liệu thực sự của hệ thống, chẳng hạn profile có `displayName="Lan"`, tài liệu đã bị xóa, hoặc đơn hàng số `101` đã được tạo.

Hai khái niệm có liên hệ nhưng không đồng nhất.

Giả sử mục tiêu là đặt tên hiển thị của một profile thành `"Lan"`:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Lan"}
```

Nếu lần đầu server tạo profile, nó có thể trả `201 Created`. Lần thứ hai, vì profile đã tồn tại, server có thể trả `200 OK` hoặc `204 No Content`. Dù mã response khác, **trạng thái đích mà client yêu cầu vẫn có thể là một**.

So sánh:

| Quan sát | Lần gửi thứ nhất | Lần gửi thứ hai |
| --- | --- | --- |
| Method, URI và body | Cùng `PUT /profiles/42` và JSON | Giống lần đầu |
| HTTP status | `201 Created` | `204 No Content` |
| Dữ liệu đích | `displayName="Lan"` | Vẫn `displayName="Lan"` |
| Hiệu ứng dự định | Tạo/đặt profile theo URI | Duy trì cùng trạng thái mong muốn |
| Có mâu thuẫn với lũy đẳng không? | Không | Không |

Khi debug, **đừng dùng sự khác nhau về status làm bằng chứng duy nhất rằng server thực hiện thêm một tác dụng nghiệp vụ**.

## 2. Định nghĩa idempotency: điều gì phải giống nhau?

Theo ngữ nghĩa HTTP, một phương thức là **idempotent** nếu **hiệu ứng dự định trên server** của nhiều yêu cầu **giống hệt** được thực hiện liên tiếp tương đương với hiệu ứng của một yêu cầu.

Có thể hình dung:

```text
Đặt một giá trị tuyệt đối:
    set(locale, "vi")
    set(locale, "vi")
    set(locale, "vi")
Kết quả dự định cuối: locale = "vi"

Thay đổi tương đối:
    increment(points, 10)
    increment(points, 10)
    increment(points, 10)
Kết quả: điểm cộng thêm 30 thay vì 10
```

Sự tương đương này nói về **tác dụng mà request yêu cầu**, không yêu cầu các thực thi vật lý hoàn toàn giống nhau.

| Có cần giống nhau ở mỗi lần gửi? | Kết luận | Giải thích |
| --- | --- | --- |
| **Hiệu ứng dự định cuối** khi lặp cùng request | **Có**, nếu thao tác thật sự lũy đẳng | Đây là thuộc tính cần kiểm chứng |
| **HTTP status code** | **Không** | Tài nguyên có thể đã được tạo hoặc xóa |
| **Response body** | **Không** | Body có thể chứa metadata, thời điểm, representation hiện tại |
| **`Date`, `ETag`, `Last-Modified`** | **Không bắt buộc** | Metadata có thể thay đổi theo thời gian/phiên bản triển khai |
| **Số lần thực thi handler** | **Không** | Server có thể xử lý request nhiều lần |
| **Số bản ghi log/metrics** | **Không** | Log mỗi attempt không nhất thiết phá lũy đẳng |
| **Mọi side effect nghiệp vụ** | **Phải xét riêng** | Hai email hay hai khoản thu tiền có thể phá cam kết của workflow |
| **Kết quả trong điều kiện có tác nhân khác ghi đồng thời** | **Không tự được bảo đảm** | Idempotency không thay thế concurrency control |

**Lặp request giống hệt** nghĩa là cùng method, target URI, thông tin điều kiện và dữ liệu có liên quan đến hiệu ứng. Nếu client sinh một transaction ID mới, thay số lượng hoặc đổi body giữa các attempt, đó có thể là **thao tác khác**, không còn bài toán lặp cùng ý định ban đầu.

### Lũy đẳng không phải “xử lý đúng một lần”

Một server có thể nhận và thực thi một `PUT` ba lần, nhưng vì cả ba đều đặt cùng giá trị, **hiệu ứng dự định cuối** tương đương với một lần. Đó là idempotency.

Ngược lại, việc “chỉ tạo một đơn hàng cho cùng thao tác logic” thường đòi hỏi **chống lặp ở tầng ứng dụng**. Không có bảo đảm *exactly once* trên toàn hệ thống chỉ nhờ một method, một status hoặc một header.

## 3. Bảng phương thức: idempotent khác safe

| HTTP method | Safe? | Idempotent theo ngữ nghĩa method? | Kết quả có thể khác giữa các lần? |
| --- | --- | --- | --- |
| `GET` | Có | Có | Có: dữ liệu có thể thay đổi theo thời gian, response lỗi tạm thời, cache |
| `HEAD` | Có | Có | Có: metadata/status có thể đổi |
| `OPTIONS` | Có | Có | Có: chính sách/khả năng hệ thống có thể thay đổi |
| `TRACE` | Có theo ngữ nghĩa HTTP | Có | Có; thường bị tắt vì lý do an toàn |
| `PUT` | Không | Có | Có: `201` lúc tạo, `200`/`204` khi cập nhật |
| `DELETE` | Không | Có | Có: `204` lúc xóa, sau đó `404` hoặc lựa chọn khác |
| `POST` | Không | Không được mặc định bảo đảm | Có; hiệu ứng cũng **có thể** bị lặp |
| `PATCH` | Không | Không được mặc định bảo đảm | Có; tùy loại patch và hợp đồng endpoint |

**Safe** là ngữ nghĩa không yêu cầu thay đổi trạng thái như tác dụng chính; **idempotent** là thuộc tính của hiệu ứng khi lặp. Vì vậy `PUT` và `DELETE` idempotent nhưng **không safe**.

Một server vẫn có thể ghi log, tăng bộ đếm đo lường hay thu thập metrics khi xử lý `GET`. Những hiệu ứng phụ không được người gọi yêu cầu này không tự động làm `GET` mất thuộc tính safe. Nhưng nếu ứng dụng dùng `GET /payments/charge` để thực sự trừ tiền, đó là thiết kế sai ngữ nghĩa và khiến prefetch, crawler hoặc retry trở nên nguy hiểm.

## 4. Ví dụ đầy đủ: `PUT` tạo mới trả `201`, lặp lại trả `204`

Giả sử tài nguyên `/profiles/42` chưa tồn tại; server hỗ trợ client dùng `PUT` để tạo tài nguyên đúng URI đích.

### Lần 1: tạo mới

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Lan","locale":"vi"}
```

Response minh họa:

```http
HTTP/1.1 201 Created
Location: /profiles/42
Content-Type: application/json

{"id":42,"displayName":"Lan","locale":"vi"}
```

Khi server tạo được tài nguyên mà trước đó không có current representation, `201 Created` phản ánh **tài nguyên vừa được tạo**.

### Lần 2: cùng method, URI và body

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Lan","locale":"vi"}
```

Server có thể trả:

```http
HTTP/1.1 204 No Content
```

Lần 2 không cần tạo profile mới, bởi profile theo URI đó đã có trạng thái mong muốn. Theo ngữ nghĩa `PUT`, khi cập nhật một tài nguyên đã tồn tại thành công, `200 OK` hoặc `204 No Content` là những lựa chọn thông dụng tùy response có nội dung hay không.

**Không gửi body cho `204 No Content`**. Đây không phải response có JSON rỗng; status `204` biểu thị không có response content.

### Kết luận đúng

```text
Request ban đầu: PUT /profiles/42, body X
Request retry:    PUT /profiles/42, body X

HTTP status:
    201 Created -> 204 No Content

Hiệu ứng dự định:
    Profile 42 có displayName="Lan", locale="vi"
    -> Không đổi mục tiêu sau lần retry
```

Điều cần kiểm thử không phải `status1 == status2`, mà là **sau hai request, cùng một profile ở URI đích có dữ liệu đúng như sau một request**.

### Cần lưu ý về metadata do server tự thêm

Nếu mỗi `PUT` tự tăng một **số phiên bản nghiệp vụ** hoặc gửi **một email mới** mà client không mong muốn, phải xem chúng có tạo tác dụng dự định phát sinh thêm hay không. Nếu các thay đổi đó là phần nghiệp vụ quan trọng, việc gọi lặp có thể không đạt cam kết mong muốn mặc dù method tên `PUT`.

Ngữ nghĩa HTTP không làm code ứng dụng tự đúng. **Server phải triển khai đúng hợp đồng tài nguyên và tác dụng của `PUT`**.

## 5. Ví dụ `PUT` đã tồn tại: `200` rồi `204`

Không nhất thiết phải bắt đầu bằng thao tác tạo mới mới thấy status khác nhau.

Giả sử profile đã tồn tại:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Minh"}
```

Server có thể trả lần đầu:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"displayName":"Minh"}
```

Lần sau cùng request có thể trả:

```http
HTTP/1.1 204 No Content
```

**Điều kiện:** Hợp đồng endpoint cho phép server trả representation sau khi cập nhật ở một số trường hợp và không trả response content ở trường hợp khác. Trạng thái profile cuối cùng vẫn là `"Minh"`.

| Thành phần | `200 OK` | `204 No Content` |
| --- | --- | --- |
| Cập nhật request đã được xử lý thành công? | Có | Có |
| Response có thể chứa representation? | Có | Không có response content |
| Có yêu cầu cập nhật thêm một trạng thái mới? | Không nhất thiết | Không |
| Có làm `PUT` mất lũy đẳng không? | Không | Không |

Không nên viết client rằng **mọi PUT thành công chỉ có `200`**. Nếu hợp đồng cho phép, client cần hỗ trợ cả `200`, `201` hoặc `204` theo từng tình huống và schema.

## 6. Ví dụ `DELETE`: `204` rồi `404`

Giả sử tài liệu số 42 đang tồn tại.

### Lần 1: xóa tài liệu

```http
DELETE /documents/42 HTTP/1.1
Host: api.example.test
```

Server trả:

```http
HTTP/1.1 204 No Content
```

Tài liệu không còn được phục vụ ở URI đó theo chính sách xóa của API.

### Lần 2: cùng request

```http
DELETE /documents/42 HTTP/1.1
Host: api.example.test
```

Server có thể trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"title":"Not Found","status":404}
```

Tại thời điểm request thứ hai, không còn tài nguyên đích để xóa. Đây **không phải bằng chứng rằng lần xóa đầu không thành công**.

```text
Trước lần 1: tồn tại /documents/42
Sau lần 1:  không còn /documents/42
Sau lần 2:  vẫn không còn /documents/42

Status: 204 -> 404
Tác dụng dự định cuối: tài nguyên không còn tại target URI
```

### `404` không phải kết quả bắt buộc

Một endpoint có thể lựa chọn trả `204` khi xóa một resource đã vắng mặt, nếu hợp đồng thiết kế như vậy. Một ứng dụng khác có thể dùng `404` hoặc `410 Gone` trong những điều kiện phù hợp. HTTP không yêu cầu mọi server trả cùng status cho lần DELETE lặp.

Bởi vậy:

- **`204 → 404`**: có thể phù hợp với tính lũy đẳng.
- **`204 → 204`**: cũng có thể phù hợp.
- **`202 Accepted`** cho việc xóa bất đồng bộ: cần theo dõi công việc theo hợp đồng, không đồng nhất “được nhận” với “đã xóa xong”.
- **`410 Gone`**: có thể được dùng khi server biết trạng thái không còn khả dụng có tính lâu dài; không phải cách thay thế mặc định cho `404`.

### Tránh quy tắc “mọi 404 sau DELETE = thành công”

`404` cũng có thể do **URI sai**, tài nguyên chưa từng tồn tại, quyền truy cập che giấu tài nguyên hoặc môi trường định tuyến sai. Client chỉ nên coi trạng thái “không tồn tại” là mục tiêu đạt được khi **có bằng chứng đúng tài nguyên, đúng tài khoản và hợp đồng chấp nhận điều đó**.

## 7. Request có điều kiện: `PUT` thành công rồi retry nhận `412`

Đây là trường hợp rất dễ làm người học hiểu nhầm.

Client đọc profile:

```http
GET /profiles/42 HTTP/1.1
Host: api.example.test
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"id":42,"displayName":"Lan"}
```

Client muốn cập nhật nhưng chỉ khi tài nguyên **chưa bị thay đổi** so với phiên bản đã đọc:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v7"

{"displayName":"Minh"}
```

Server chấp nhận điều kiện và cập nhật profile; ETag của representation mới thành `"profile-v8"`. Response có thể là:

```http
HTTP/1.1 204 No Content
ETag: "profile-v8"
```

Giả sử response này bị mất trên đường truyền. Client không biết request đã thành công nên gửi lại **cùng request, gồm cả header `If-Match: "profile-v7"`**.

Server có thể trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{"title":"Precondition Failed","status":412}
```

**Lý do:** `If-Match: "profile-v7"` không còn khớp current representation đã chuyển sang `"profile-v8"`. Retry không gây thêm cập nhật, nhưng HTTP status khác hẳn lần đầu.

### Phân tích đúng chuỗi sự kiện

| Thời điểm | Validator server | Request client | Kết quả |
| --- | --- | --- | --- |
| Trước cập nhật | `"profile-v7"` | `PUT` với `If-Match: "profile-v7"` | Điều kiện khớp |
| Sau attempt đầu | `"profile-v8"` | Body mong muốn đã được áp dụng | Có thể `204` |
| Retry cùng request | `"profile-v8"` | Vẫn `If-Match: "profile-v7"` | `412` vì điều kiện không còn khớp |

**`412` không chứng minh attempt đầu thất bại**. Cũng không thể kết luận attempt đầu đã thành công chỉ từ `412`; một người khác có thể đã thay đổi tài nguyên. Client cần **đọc lại tài nguyên và ETag**, so sánh với trạng thái mong muốn rồi quyết định đối soát/tiếp tục.

### `If-Match` không phải Idempotency-Key

`If-Match` thực hiện **optimistic concurrency control**: ngăn ghi đè khi representation không còn khớp validator. Nó **không nhận diện một ý định nghiệp vụ** qua nhiều attempt như idempotency key.

Hai cơ chế phục vụ hai vấn đề:

| Cơ chế | Tránh điều gì? |
| --- | --- |
| `If-Match` | Ghi đè dữ liệu của một phiên bản đã cũ |
| `Idempotency-Key` được API hỗ trợ | Xử lý cùng thao tác logic nhiều lần |
| Lũy đẳng của `PUT` | Thêm các request giống hệt không làm tăng tác dụng dự định |
| Kiểm tra trạng thái sau timeout | Tránh kết luận sai khi không biết attempt trước đã thực hiện chưa |

## 8. Tạo mới có điều kiện: `201` rồi `412`

Một cách để client tạo tài nguyên tại URI do mình chọn là dùng `PUT` với điều kiện “chỉ tạo khi chưa tồn tại current representation”:

```http
PUT /documents/client-document-1001 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-None-Match: *

{"title":"Báo cáo năm"}
```

Nếu URI chưa có representation và server cho phép tạo, lần đầu có thể trả:

```http
HTTP/1.1 201 Created
Location: /documents/client-document-1001
```

Nếu client lặp lại y nguyên:

```http
PUT /documents/client-document-1001 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-None-Match: *

{"title":"Báo cáo năm"}
```

server có thể trả:

```http
HTTP/1.1 412 Precondition Failed
```

Lý do: tài nguyên ở URI đã tồn tại; điều kiện `If-None-Match: *` không còn đúng. **Status khác không có nghĩa thêm một document đã được tạo**.

Một client xử lý tốt cần:

1. Kiểm tra URI và scope để chắc chắn đang nói về đúng document.
2. Truy vấn trạng thái hiện có, nếu được phép.
3. Đối chiếu representation/fingerprint với dữ liệu mong muốn.
4. Nếu đã đúng, ghi nhận thao tác tạo mới trước đó có thể đã đạt mục tiêu.
5. Nếu khác, xử lý xung đột thay vì ghi đè vô điều kiện.

`If-None-Match: *` không tự giải quyết mọi workflow tạo mới ở nhiều hệ thống phụ, nhưng là ví dụ rõ ràng cho **cùng một yêu cầu có điều kiện trả các status khác nhau**.

## 9. `GET` cũng có thể trả status khác dù không thực hiện ghi

`GET` là **safe** và **idempotent**, nhưng status có thể thay đổi giữa hai lần gửi vì nhiều yếu tố ngoài tác dụng của chính GET:

- Tài nguyên được một tác nhân khác tạo, sửa hoặc xóa giữa hai lần.
- Backend tạm lỗi rồi hồi phục.
- Request đi qua instance, proxy hoặc cache khác nhau.
- Một lần gọi dùng conditional header khác lần trước.
- Hợp đồng yêu cầu xác thực/ủy quyền, và điều kiện truy cập thay đổi.

Ví dụ:

```text
GET /lessons/42 -> 503 Service Unavailable
Đợi sau một thời gian ngắn
GET /lessons/42 -> 200 OK
```

Retry này thành công vì lỗi tạm thời hồi phục. `GET` không cần làm thay đổi tài nguyên để status khác.

Ví dụ khác:

```text
GET /lessons/42 -> 200 OK
Một quản trị viên xóa tài nguyên
GET /lessons/42 -> 404 Not Found
```

Hai request `GET` có thể giống hệt, nhưng **tác nhân khác** đã làm trạng thái tài nguyên đổi. Đó không phải tác dụng của GET và không làm GET mất tính lũy đẳng.

### Đừng dùng status khác để suy ra một phiên bản đã được ghi hai lần

`200` rồi `404` trên GET chỉ mô tả hai thời điểm server nhìn nhận tài nguyên; nó không tự chứng minh có hai thao tác xóa hay tạo nào được thực hiện. Muốn chẩn đoán, cần xem transaction hoặc audit log tương ứng.

## 10. `304 Not Modified`: khác status vì có điều kiện cache

Một trường hợp thường được nhắc cùng idempotency là `200` rồi `304`.

Client lần đầu lấy tài nguyên:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "lesson-v3"

{"id":42,"title":"HTTP"}
```

Lần sau client gửi **conditional GET**:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
If-None-Match: "lesson-v3"
```

Nếu representation được chọn vẫn khớp validator, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "lesson-v3"
```

`304` **không có response content** để thay thế body đã lưu; cache/client sử dụng metadata của `304` theo quy tắc cache validation.

**Điểm chính xác cần nhấn mạnh:** Hai request ở ví dụ này **không giống hệt** vì request thứ hai có `If-None-Match`. Nó minh họa rằng một client có thể nhận status khác **mà không yêu cầu thay đổi trạng thái tài nguyên**, nhưng **không** phải bằng chứng về việc lặp **một request hoàn toàn giống nhau**. Muốn phân tích idempotency, phải phân biệt retry nguyên request với conditional request mới.

### `ETag` không bảo đảm response body bất biến mãi mãi

ETag là validator cho một representation trong bối cảnh cụ thể. Tài nguyên có thể thay đổi sau khi ETag được phát hành; một `GET` sau này có thể trả `200` cùng biểu diễn mới. `Vary` còn giúp cache chọn đúng biến thể theo `Accept`, `Accept-Language` hoặc `Accept-Encoding`. Những cơ chế cache này không làm thay đổi định nghĩa idempotency của GET.

## 11. `POST` có key chống lặp: status của duplicate tùy hợp đồng API

`POST` **không được HTTP mặc định bảo đảm lũy đẳng**. Tuy nhiên, API có thể cung cấp cơ chế nhận diện **một ý định nghiệp vụ**.

Ví dụ:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-operation-7f3a

{"sku":"BOOK-42","quantity":1}
```

Server tạo một order và lưu dấu key, payload, trạng thái và kết quả. Lần đầu trả:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json

{"orderId":101,"status":"CREATED"}
```

Khi client gửi lại **cùng key, cùng payload, cùng phạm vi**, server đã hỗ trợ deduplication có thể lựa chọn:

| Chính sách API | Response lần retry có thể có | Hiệu ứng nghiệp vụ |
| --- | --- | --- |
| **Replay result** | Trả lại `201` và body đã lưu | Không tạo order mới |
| **Return existing resource** | `200 OK` với thông tin order `101` | Không tạo order mới |
| **Pending operation** | Status/mã lỗi ứng dụng mô tả đang xử lý, tùy hợp đồng | Không tạo xử lý song song |
| **Reject mismatched payload** | `409 Conflict` hoặc lỗi được tài liệu hóa | Không thực hiện một ý định khác dưới key cũ |

Không có quy tắc chung bắt buộc rằng **duplicate POST phải trả `200`** hoặc **phải trả cùng `201`**. Việc server chọn cách nào cần được tài liệu hóa cho từng endpoint.

### Giữ nguyên ý định là điều quan trọng

Hai lần gửi có cùng JSON **không tự đồng nghĩa là cùng thao tác logic**. Người dùng có thể muốn tạo **hai đơn giống hệt**. Client cần tạo **key mới** cho ý định thứ hai, nhưng giữ **key cũ** nếu chỉ retry ý định đầu.

```text
Ý định A: Đặt một cuốn sách
    attempt 1 -> key K1
    retry     -> key K1

Ý định B: Đặt thêm một cuốn sách khác
    attempt 1 -> key K2 (khác K1)
```

**`Idempotency-Key` chỉ có tác dụng khi server thực sự công bố và triển khai** ràng buộc key, scope, payload, đồng thời và thời gian lưu. Client không thể tự đảm bảo chống lặp chỉ bằng cách thêm header.

## 12. Vì sao cùng key có thể trả `201`, `200` hoặc lỗi đang xử lý?

Giả sử API có các trạng thái thao tác:

```text
RECEIVED -> IN_PROGRESS -> COMPLETED
                       \-> FAILED
```

Một request duplicate đến ở các thời điểm khác nhau:

1. Khi operation đầu **chưa bắt đầu**: server cần phân biệt key mới hay đã được claim.
2. Khi operation đầu đang `IN_PROGRESS`: server có thể trả trạng thái chờ hoặc lỗi xung đột có thể xử lý theo hợp đồng.
3. Khi operation đã `COMPLETED`: server có thể replay response hoặc cho xem tài nguyên hiện có.
4. Khi operation `FAILED`: cần quy định liệu giữ kết quả thất bại, cho retry cùng key hay buộc tạo ý định mới.
5. Khi bản ghi key **hết hạn TTL**: việc gửi lại có thể không còn được dedup, nên cần đối soát trước.

### Đồng thời làm status đa dạng hơn

```mermaid
sequenceDiagram
    participant C1 as Client attempt 1
    participant C2 as Client retry
    participant S as API
    participant D as Data store
    C1->>S: POST /orders + key K
    S->>D: Claim K một cách nguyên tử
    D-->>S: K đang IN_PROGRESS
    C2->>S: POST /orders + key K
    S->>D: Tra K, payload trùng
    D-->>S: K đang IN_PROGRESS
    S-->>C2: Response trạng thái chờ/xung đột theo hợp đồng
    S->>D: Commit order 101 và COMPLETED
    S-->>C1: 201 Created
    C2->>S: Truy vấn hoặc retry K theo policy
    S-->>C2: Kết quả đã hoàn tất theo hợp đồng
```

Dù C2 có thể nhận một status khác với C1, **tác dụng nghiệp vụ được thiết kế** vẫn là **tối đa một order cho K** trong phạm vi bảo đảm.

Để giữ tính đúng đắn khi chạy nhiều instance, lưu key **chỉ trong memory** là chưa đủ. Cần claim nguyên tử/unique constraint, transaction phù hợp và xử lý đồng thời. Kết quả thất bại và những side effect của hệ thống phụ cũng phải được thiết kế rõ.

## 13. Lỗi kết nối: kết quả không chắc chắn khác lỗi nghiệp vụ

Một client không phải lúc nào cũng nhận được status.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Server
    participant DB as Database
    C->>G: PUT /profiles/42
    G->>S: Chuyển PUT
    S->>DB: Đặt displayName="Lan"
    DB-->>S: COMMIT OK
    S-->>G: 204 No Content
    G--xC: Response bị mất
    Note over C: Client thấy read timeout, không thấy 204
    C->>G: Retry cùng PUT
    G->>S: Chuyển PUT
    S-->>G: 200 OK hoặc 204 theo contract
    G-->>C: Response retry
```

**Read timeout** chỉ nói client không nhận được response đúng hạn. Server có thể:

- Chưa nhận request.
- Đang xử lý.
- Đã xử lý thất bại.
- **Đã xử lý thành công nhưng response bị mất**.

Không được đọc timeout như mã “không có tác dụng”.

### Với method lũy đẳng

Nếu `PUT`/`DELETE` được triển khai đúng ngữ nghĩa, request body replayable và lỗi có khả năng tạm thời, client có thể cân nhắc retry giới hạn. Status sau retry có thể khác vì trạng thái server đã đạt mục tiêu.

### Với method không mặc định lũy đẳng

Nếu `POST /payments` bị read timeout hoặc gateway trả `504 Gateway Timeout`, **không được suy** lần đầu chưa chuyển tiền. Cần idempotency đã được server hỗ trợ, transaction reference hoặc endpoint đối soát.

**`502` hoặc `504` từ gateway cũng không chứng minh upstream chưa commit.** Gateway chỉ báo rằng nó không có response hợp lệ/kịp thời từ upstream.

## 14. Không kết luận “thành công” chỉ từ khác biệt status

Một lỗi suy luận thường gặp:

> “Lần đầu trả `204`, lần hai trả `404`; nghĩa là lần đầu đã xóa thành công.”

Điều này **có thể đúng**, nhưng vẫn chưa đủ trong mọi trường hợp. Ví dụ:

- Có thể request đầu được gửi tới môi trường khác hoặc URI được route sai.
- `404` có thể che giấu một tài nguyên không được phép truy cập.
- Tài nguyên có thể bị một actor khác xóa giữa hai lần.
- Response `204` có thể đến từ một tầng trung gian sai cấu hình.
- Với hệ thống eventual consistency, các replica có thể chưa đồng bộ tại hai thời điểm.

Tương tự, `412` sau một `PUT` có điều kiện **không chứng minh** lần đầu thành công: một request khác cũng có thể làm ETag thay đổi.

### Bốn loại bằng chứng nên kết hợp

| Bằng chứng | Trả lời được câu hỏi nào? | Giới hạn |
| --- | --- | --- |
| HTTP status lần hiện tại | Server/gateway thông báo gì cho attempt đó? | Không phản ánh đầy đủ attempt trước |
| Trạng thái tài nguyên cuối | Mục tiêu của client đã đạt chưa? | Không luôn biết ai tạo ra trạng thái |
| Transaction/business reference | Một ý định đã tạo bản ghi nào? | Phụ thuộc độ tin cậy của endpoint tra cứu |
| Audit/trace/idempotency record | Số attempt và side effect thực tế | Cần log nhất quán qua các tầng |

Khi giao dịch có giá trị cao, cần **đối soát theo định danh nghiệp vụ** chứ không đoán từ một dãy status.

## 15. Lặp yêu cầu và cập nhật đồng thời: lũy đẳng không thay thế khóa phiên bản

Giả sử hai client cùng cập nhật `/profiles/42`:

```text
Client A: PUT trạng thái A
Client B: PUT trạng thái B
Client A: retry PUT trạng thái A
```

Ngay cả khi mỗi `PUT` là lũy đẳng **khi lặp riêng nó**, retry của A **có thể ghi đè** trạng thái mới hơn do B đặt. Tính lũy đẳng không bảo đảm thứ tự cập nhật hoặc không mất thay đổi (*lost update*).

### Tại sao có sự khác biệt?

- **Idempotency** so sánh tác dụng dự định khi **cùng thao tác** được lặp.
- **Concurrency control** xử lý các thao tác **khác nhau** có thể xen kẽ theo thời gian.

Sơ đồ:

```mermaid
sequenceDiagram
    participant A as Client A
    participant S as Server
    participant B as Client B
    A->>S: PUT value=A
    S-->>A: 204
    B->>S: PUT value=B
    S-->>B: 204
    A->>S: Retry PUT value=A
    S-->>A: 204
    Note over S: Final value=A; update của B bị ghi đè
```

Để tránh **lost update**, ứng dụng có thể dùng `ETag` và `If-Match`, hoặc một cơ chế version/concurrency tương đương. Khi nhận `412`, client cần đọc lại, so sánh và quyết định gộp dữ liệu. Không tự động bỏ `If-Match` để “retry cho thành công”, vì làm thế có thể ghi đè thay đổi của người khác.

### Không dùng lại request có điều kiện sau khi đã biết không khớp

Nếu `PUT` với `If-Match: "v7"` trả `412`, gửi y nguyên nhiều lần thường không giải quyết được. Đó là trạng thái phải **đối soát**, không phải lỗi kết nối tự hết. Muốn gửi cập nhật mới, client cần có phiên bản hiện tại và ý định sửa dữ liệu mới được xác nhận.

## 16. Phân biệt retry, polling, cache revalidation và duplicate delivery

Không phải cứ có hai request cùng URI là “retry”.

| Cơ chế | Vì sao có request tiếp theo? | Có nhất thiết cùng request không? |
| --- | --- | --- |
| **Retry** | Attempt trước lỗi/không rõ kết quả; thử lại cùng thao tác logic | Thường giữ nguyên ý định, nhưng có thể ký lại metadata cần thiết |
| **Polling** | Công việc đã được nhận, client hỏi trạng thái hoàn tất chưa | Thường gọi endpoint trạng thái **khác** |
| **Cache revalidation** | Kiểm tra representation đã lưu còn hợp lệ không | Thường có conditional header như `If-None-Match` |
| **Redirect** | Theo `Location` tới tài nguyên đích khác | Có thể thay URI và đôi khi method theo quy tắc redirect |
| **Duplicate delivery** | Message broker/gateway gửi cùng sự kiện lại | Có thể xảy ra bên trong hệ thống, không do client phát lại HTTP |

### `202 Accepted` không phải yêu cầu retry POST

Ví dụ:

```http
HTTP/1.1 202 Accepted
Location: /jobs/99
```

Nếu API mô tả rằng công việc đã được nhận để xử lý nền, client nên truy vấn `GET /jobs/99` hoặc endpoint trạng thái đã công bố. **Không gửi lại `POST /jobs`** chỉ vì chưa có kết quả cuối: điều đó có thể tạo job thứ hai.

### `304` không phải status lỗi của GET

`304 Not Modified` là tín hiệu cho conditional request và cache validation. Việc nhận `200` rồi `304` không phải bằng chứng một lần retry HTTP thất bại hoặc một tác dụng nghiệp vụ đã lặp.

## 17. Thiết kế retry policy khi status có thể khác nhau

Một chính sách retry an toàn không kiểm tra đơn giản `status != 200`.

### Quy tắc đánh giá

1. **Xác định method và hợp đồng:** `GET`/`HEAD` chủ yếu đọc; `PUT`/`DELETE` có ngữ nghĩa lũy đẳng; `POST`/`PATCH` phải xét bảo đảm riêng.
2. **Phân loại status hoặc lỗi transport:** `429`/`503` có thể tạm thời; `400`/`415` thường cần sửa request; `409`/`412` thường cần đối soát.
3. **Phân biệt status thành công với status đích nghiệp vụ:** `201`, `200`, `204` có thể là các kết quả thành công khác nhau; `404` sau DELETE cần hợp đồng; `412` sau conditional PUT không đồng nghĩa attempt đầu thất bại.
4. **Đánh giá kết quả chưa chắc chắn:** read timeout hoặc `504` sau thao tác ghi cần trạng thái idempotency/đối soát.
5. **Xác nhận request replayable:** body có thể đọc lại, các điều kiện, key, checksum và định danh thao tác vẫn đúng.
6. **Đặt giới hạn:** max attempts, overall deadline, per-attempt timeout, exponential backoff và jitter.
7. **Tôn trọng backpressure:** `429`/`503` có thể đi kèm `Retry-After`.
8. **Không retry khi mục tiêu đã đạt:** nếu truy vấn trạng thái chứng minh hiệu ứng cuối đúng, chuyển sang bước tiếp theo, không tiếp tục gửi cùng thao tác.

### Ma trận status minh họa

| Method và tình huống | Status/quan sát | Hướng xử lý |
| --- | --- | --- |
| `PUT` tạo mới | `201` | Thành công; lưu URI/metadata |
| `PUT` lặp cùng trạng thái | `200` hoặc `204` | Thành công; không cần status phải giống |
| `DELETE` lần đầu | `204` | Mục tiêu xóa đã được báo thành công |
| `DELETE` retry | `404` | Đối chiếu hợp đồng và mục tiêu; không mặc định lỗi nhân đôi |
| `PUT` với `If-Match` cũ | `412` | Đọc lại/đối soát, không retry nguyên điều kiện |
| `PUT` tạo mới với `If-None-Match: *` sau lần trước | `412` | Kiểm tra tài nguyên đã tồn tại đúng ý định hay chưa |
| `POST` có key, operation hoàn tất | `201` rồi `200` hoặc replay `201` | Tùy hợp đồng, không tạo thêm tác dụng nghiệp vụ |
| `POST` có key, operation đang chạy | Response chờ hoặc xung đột theo API | Không tạo key mới rồi gửi thao tác lần hai |
| `GET` | `503` rồi `200` | Có thể retry có giới hạn nếu lỗi tạm thời |
| `GET` conditional | `304` | Dùng cache/validator, không coi là lỗi |
| `POST` không dedup | Read timeout / `504` | Xác minh tác dụng trước; không retry mù |
| Mọi method | `400`/`415` do request sai | Sửa request, không retry y nguyên |

Không có quy tắc status chung nào biến `404`, `409` hoặc `412` thành **thành công** cho mọi ứng dụng. Chúng chỉ có thể là kết quả cần **diễn giải theo ngữ nghĩa và trạng thái cuối**.

## 18. Ví dụ Java: kiểm tra tác dụng cuối, không assert status bằng nhau

Ví dụ sau minh họa một **thử nghiệm idempotency của PUT** bằng Java `HttpClient`. Giả sử API thử nghiệm tại `http://localhost:8080` hỗ trợ `PUT` và `GET` cho `/profiles/42`; dữ liệu và status thực tế sẽ phụ thuộc cách triển khai server.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class PutIdempotencyDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        URI uri = URI.create("http://localhost:8080/profiles/42");
        String body = "{\"displayName\":\"Lan\",\"locale\":\"vi\"}";

        HttpRequest put = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .PUT(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8
            ))
            .build();

        HttpResponse<String> first = client.send(
            put, HttpResponse.BodyHandlers.ofString()
        );
        HttpResponse<String> second = client.send(
            put, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("PUT lần 1: " + first.statusCode());
        System.out.println("PUT lần 2: " + second.statusCode());

        HttpRequest get = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> after = client.send(
            get, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("GET trạng thái cuối: " + after.statusCode());
        System.out.println("Representation cuối: " + after.body());

        // Bài tập:
        // 1. Chấp nhận PUT trả 201, 200 hoặc 204 theo hợp đồng.
        // 2. Parse JSON GET để xác nhận displayName và locale.
        // 3. Kiểm tra chỉ có một resource mang URI /profiles/42.
        // 4. Kiểm tra không phát sinh side effect nghiệp vụ trùng.
    }
}
```

### Vì sao không viết `assert(first.statusCode() == second.statusCode())`?

Vì đó là kiểm tra **tính bất biến của response**, không phải kiểm tra idempotency. Một server tuân ngữ nghĩa PUT có thể trả status khác tùy trước đó tài nguyên đã tồn tại hay chưa, và tùy có response content hay không.

Kiểm thử đúng hơn nên:

- Xác nhận mỗi response thuộc tập **status được hợp đồng cho phép**.
- Đọc representation cuối để xác nhận mục tiêu dữ liệu.
- Kiểm tra số tài nguyên theo URI và side effect liên quan.
- Với nhiều actor, kiểm tra version/conditional update riêng.

**Hạn chế của ví dụ:** Mã chỉ minh họa hai lần gửi `PUT` có chủ đích trong môi trường test. Không phải một retry policy production; không có exponential backoff, tổng deadline, handling timeout, retry-after hoặc parser JSON. Và thử trên hệ thống thực có dữ liệu quan trọng có thể ghi đè thông tin; hãy dùng tài nguyên test.

## 19. Thực hành với `curl`: quan sát status khác nhau

Các lệnh dưới đây giả sử API thử nghiệm của bạn chạy tại `http://localhost:8080`. Đầu ra phụ thuộc hợp đồng của endpoint. Không khẳng định API thực tế tồn tại hoặc chắc chắn trả đúng status trong ví dụ.

### 19.1. PUT hai lần vào cùng URI

```bash
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"displayName":"Lan","locale":"vi"}' \
  http://localhost:8080/profiles/42

curl -i -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"displayName":"Lan","locale":"vi"}' \
  http://localhost:8080/profiles/42
```

Quan sát:

- Lần đầu có thể `201` nếu tạo mới; lần tiếp có thể `200` hoặc `204`.
- Nếu profile đã tồn tại từ trước, cả hai có thể `200`/`204`.
- Dùng `GET /profiles/42` để so trạng thái dữ liệu sau mỗi lần.

### 19.2. DELETE hai lần

```bash
curl -i -X DELETE http://localhost:8080/documents/42
curl -i -X DELETE http://localhost:8080/documents/42
```

Quan sát status và **trạng thái tài nguyên cuối**. Không tự coi `404` là bằng chứng lần đầu đã xóa nếu không xác nhận scope, URI và hợp đồng.

### 19.3. Tạo mới có điều kiện

```bash
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -H 'If-None-Match: *' \
  --data '{"title":"Báo cáo thử nghiệm"}' \
  http://localhost:8080/documents/test-id-1001

curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -H 'If-None-Match: *' \
  --data '{"title":"Báo cáo thử nghiệm"}' \
  http://localhost:8080/documents/test-id-1001
```

Nếu URI chưa có từ trước và endpoint cho phép PUT tạo mới, lần đầu có thể `201`, lần sau `412`. Nếu tài nguyên đã tồn tại, **ngay lần đầu** có thể `412`. Đừng chạy bài thử này trên URI chứa dữ liệu cần giữ.

### 19.4. Conditional GET và ETag

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

Nếu response có `ETag: "lesson-v3"`, gọi tiếp:

```bash
curl -i \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "lesson-v3"' \
  http://localhost:8080/lessons/42
```

Response có thể là `304` nếu validator khớp. Nhớ rằng **hai request này khác nhau vì có header điều kiện**.

### 19.5. POST có key chỉ khi API hỗ trợ

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-order-9e2d' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Thử lại cùng lệnh **chỉ trong môi trường kiểm thử và khi API đã triển khai deduplication**. Kiểm tra có đúng một order logic, đồng thời ghi nhận response status ở từng lần.

### Bảng ghi nhận

| Lần thử | Method và URI | Status | Trạng thái nghiệp vụ sau lần đó | Số side effect đã phát sinh |
| --- | --- | --- | --- | --- |
| 1 | `PUT /profiles/42` | Điền kết quả | Điền trạng thái | Điền số đếm |
| 2 | `PUT /profiles/42` | Điền kết quả | Điền trạng thái | Điền số đếm |
| 1 | `DELETE /documents/42` | Điền kết quả | Điền trạng thái | Điền số đếm |
| 2 | `DELETE /documents/42` | Điền kết quả | Điền trạng thái | Điền số đếm |

Điền dữ liệu thực tế thay vì chỉ so hai status. Với API có hệ thống phụ, cần theo dõi email, queue, thanh toán hoặc inventory nếu chúng thuộc tác dụng nghiệp vụ cần bảo vệ.

## 20. Ma trận kiểm thử 18 tình huống

| Ca | Request lặp | Các status có thể quan sát | Điều phải xác nhận |
| --- | --- | --- | --- |
| T1 | `PUT` tạo mới rồi lặp | `201 → 200/204` | Chỉ một tài nguyên ở URI, trạng thái đích đúng |
| T2 | `PUT` vào tài nguyên đã có | `200 → 204` hoặc status thành công phù hợp khác | Trạng thái đích không cộng dồn |
| T3 | `DELETE` rồi lặp | `204 → 404` hoặc `204 → 204` | Tài nguyên đã không còn, không lặp tác dụng phụ |
| T4 | `DELETE` bất đồng bộ | `202`, status sau theo hợp đồng | Không coi `202` là xóa đã hoàn tất |
| T5 | `PUT` có `If-Match`, response đầu mất | `204 → 412` | Xác minh state/ETag trước khi kết luận |
| T6 | `PUT` với `If-None-Match: *` | `201 → 412` | Không tạo tài nguyên trùng tại URI |
| T7 | `GET` gặp sự cố tạm | `503 → 200` | GET không tạo tác dụng ghi |
| T8 | `GET` trước và sau actor khác xóa | `200 → 404` | Status thay do trạng thái ngoài request |
| T9 | GET thường rồi conditional GET | `200 → 304` | Không phải hai request hoàn toàn giống nhau |
| T10 | `POST` không key cùng JSON hai lần | `201 → 201` | Có thể tạo hai đơn: status giống **không chứng minh** lũy đẳng |
| T11 | `POST` key hợp lệ đã hoàn tất | `201 → 201` hoặc `201 → 200` | Một order logic theo scope key |
| T12 | `POST` key đang xử lý | `202`/`409` hoặc status theo API | Không chạy song song hai thao tác cùng key |
| T13 | `POST` key cũ nhưng body khác | Status lỗi theo hợp đồng | Không coi payload khác là retry hợp lệ |
| T14 | `PUT` bị read timeout | Không có status → status retry | Trạng thái sau cùng và tác dụng phụ |
| T15 | `POST /payments` bị `504` | `504` rồi chưa rõ | Đối soát, không tự động gửi lại không key |
| T16 | `PATCH` tăng `+1` gửi hai lần | Có thể cùng `200` cả hai | Counter tăng hai lần: không lũy đẳng |
| T17 | `PUT` xen kẽ với cập nhật của người khác | Có thể cùng `204` | Không coi lũy đẳng là chống lost update |
| T18 | API key hết TTL rồi retry | Status bất kỳ theo API | Không suy vẫn chống lặp; cần đối soát |

**Đối chứng đặc biệt:** T10 và T16 cho thấy **status giống nhau không chứng minh idempotency**. T1, T3, T5, T6 cho thấy **status khác nhau cũng không phủ định idempotency**. Chỉ kiểm tra status là chưa đủ ở cả hai chiều.

## 21. Các lỗi suy luận và cách sửa

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Hai lần đều phải trả `200` thì mới lũy đẳng.” | Idempotency dựa trên **hiệu ứng dự định**, không dựa status bất biến |
| “`201` rồi `204` nghĩa server xử lý hai hành động khác nhau.” | Có thể cùng thao tác PUT; tài nguyên từ chưa có thành đã có |
| “`204` rồi `404` nghĩa DELETE bị lỗi.” | Có thể tài nguyên đã bị xóa lần đầu |
| “DELETE retry mà ra `404` luôn phải xem là thành công.” | Cần hợp đồng, scope và xác minh trạng thái đích |
| “`412` sau retry PUT nghĩa lần đầu không commit.” | Có thể ETag đã đổi vì lần đầu thành công hoặc do actor khác |
| “Cùng JSON POST thì phải chỉ tạo một đơn.” | POST không mặc định lũy đẳng; hai ý định có body giống nhau vẫn độc lập |
| “Idempotency-Key luôn khiến retry trả cùng status.” | Hợp đồng có thể replay response hoặc trả tài nguyên hiện có |
| “`409` do key trùng nghĩa API làm mất đơn hàng.” | Có thể operation đầu vẫn đang xử lý; phải đọc error contract |
| “`200` rồi `304` là hai request giống hệt.” | Conditional GET thêm `If-None-Match`; không phải request identical |
| “GET trả `503` rồi `200` chứng minh GET ghi dữ liệu.” | Hạ tầng có thể hồi phục mà GET không thay tài nguyên |
| “Status bằng nhau nghĩa side effect bằng nhau.” | POST có thể trả `201` hai lần và tạo hai đơn |
| “PUT/DELETE lũy đẳng nên mọi lỗi đều retry được.” | Cần transient error, replayability, deadline, backoff, tính đúng của API |
| “Lũy đẳng bảo vệ các cập nhật cạnh tranh.” | Cần precondition/ETag/locking riêng |
| “Không nhận được response thì request chắc chắn thất bại.” | Server có thể commit thành công rồi response bị mất |
| “Một order record nghĩa toàn workflow đã chống lặp.” | Thanh toán, email, inventory và queue vẫn có thể nhân side effect |
| “HTTP/2 hay HTTP/3 thay đổi định nghĩa lũy đẳng.” | Phiên bản protocol thay framing/truyền tải, không thay nghĩa của method |

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Một `PUT /profiles/42` tạo tài nguyên và trả `201`, rồi lặp cùng request trả `204`. Có trái với tính lũy đẳng không? Vì sao?

**Câu 2.** `DELETE /documents/42` trả `204` rồi `404`. Điều gì được giữ nguyên ở tầng hiệu ứng, và điều gì đã đổi ở tầng HTTP?

**Câu 3.** Có thể dùng `status1 == status2` làm phép kiểm thử duy nhất cho idempotency không? Hãy nêu một phản ví dụ ở mỗi chiều.

**Câu 4.** `PUT` có `If-Match: "v7"` trả `204` nhưng response mất; retry trả `412`. Có thể khẳng định attempt đầu thất bại không?

**Câu 5.** Một `PUT` với `If-None-Match: *` lần đầu trả `201`, lần hai `412`. Tại sao lần hai không tạo tài nguyên thứ hai?

**Câu 6.** Client gửi `POST /orders` cùng body hai lần và nhận hai `201`. Vì sao status giống nhau không bảo đảm một order?

**Câu 7.** `POST` có `Idempotency-Key` và server hỗ trợ dedup trả `201` lần đầu, `200` lần retry. Điều cần kiểm tra là gì?

**Câu 8.** `GET` hai lần trả `503` rồi `200`. Tình huống này có tự làm GET mất thuộc tính safe/idempotent không?

**Câu 9.** Tại sao ví dụ `200` rồi `304` với `If-None-Match` không được mô tả là hai request HTTP hoàn toàn giống nhau?

**Câu 10.** Tại sao request `PUT` lũy đẳng vẫn có thể ghi đè dữ liệu của một client khác khi retry xen kẽ?

**Câu 11.** Khi `DELETE` lần hai trả `404`, có thể kết luận nghiệp vụ đã thành công chỉ từ status đó không?

**Câu 12.** Một request `POST /payments` trả `504` từ gateway. Status này cho biết gì và không cho biết gì?

**Câu 13.** Vì sao cần kiểm tra side effect ở queue, email và hệ thống thanh toán khi test idempotency?

**Câu 14.** Nếu key idempotency đã hết TTL, retry cùng key có còn bảo đảm không tạo order mới không?

**Câu 15.** Hãy đề xuất ít nhất bốn điều kiện để client quyết định retry một request lũy đẳng đúng ngữ nghĩa.

### Gợi ý trả lời

1. Không. Lần đầu tạo tài nguyên, lần hai duy trì cùng trạng thái đích; status phản ánh các tình huống khác nhau.
2. Tài liệu đều không còn sau hai lần; HTTP status đổi từ “đã xóa” sang “không tìm thấy hiện tại”.
3. Không. `PUT 201 → 204` có thể lũy đẳng; `POST 201 → 201` có thể tạo hai đơn không lũy đẳng.
4. Không. Lần đầu có thể đã thành công, làm ETag đổi; cần đọc lại representation và validator.
5. Sau lần đầu URI đã có current representation; điều kiện chỉ tạo khi chưa có không còn thỏa.
6. `POST` không mặc định lũy đẳng; hai request có thể tạo hai order khác ID.
7. Kiểm tra chỉ một order logic và side effect đúng phạm vi key; status có thể khác theo hợp đồng.
8. Không. Lỗi hạ tầng tạm thời có thể hồi phục mà GET không yêu cầu tác dụng ghi.
9. Request thứ hai có `If-None-Match`; header điều kiện khác lần đầu.
10. Lũy đẳng không ngăn hai thao tác khác nhau xen kẽ; cần `If-Match` hoặc concurrency control.
11. Không luôn. Phải đối chiếu URI, quyền, hợp đồng và trạng thái tài nguyên.
12. Gateway chờ upstream quá hạn; không chứng minh upstream chưa commit thanh toán.
13. Lưu một record trong DB chưa bảo vệ các tác dụng nghiệp vụ ở hệ thống phụ khỏi duplicate.
14. Không chắc. Khi bản ghi key hết hạn, server có thể xem đó là thao tác mới; cần đối soát.
15. Ví dụ: lỗi có khả năng tạm thời, request replayable, cùng ý định/payload, còn deadline/attempt budget, tôn trọng `Retry-After`, backoff+jitter, không ghi đè thay đổi cạnh tranh.

## Ghi nhớ

- **Hiệu ứng dự định tương đương** mới là trọng tâm của tính lũy đẳng; **HTTP status và response body không phải bất biến**.
- **`PUT` có thể trả `201` rồi `200`/`204`**; **`DELETE` có thể trả `204` rồi `404`**. Các chuỗi này không tự chứng minh thao tác bị nhân đôi.
- **Conditional request có thể trả `412` sau một lần cập nhật thành công** vì `If-Match` hoặc `If-None-Match` không còn khớp. Phải kiểm tra trạng thái/validator, không suy ngược attempt trước đã thất bại.
- **`POST` không được HTTP mặc định bảo đảm lũy đẳng**. Một API có `Idempotency-Key` có thể chống lặp ở tầng nghiệp vụ và có thể trả status khác theo hợp đồng.
- **Status bằng nhau không chứng minh lũy đẳng; status khác nhau không phủ định lũy đẳng.** Hãy đo tài nguyên, transaction, side effect và mục tiêu cuối.
- **Timeout và gateway error có thể che giấu kết quả đã commit**; retry cần an toàn, có giới hạn và cơ chế đối soát.
- **Idempotency khác concurrency control, retry, polling và cache validation.** Mỗi cơ chế giải quyết một vấn đề riêng.

Khi đọc nhiều HTTP response cho **cùng một ý định**, hãy đi theo chuỗi **method + URI + headers/body → trạng thái trước request → hiệu ứng dự định → trạng thái sau request → status từng lần → hậu quả nghiệp vụ cuối**. Chỉ khi quan sát cả chuỗi này, bạn mới phân biệt được một retry **an toàn nhưng có status khác** với một retry **làm lặp tác dụng nghiệp vụ**.
