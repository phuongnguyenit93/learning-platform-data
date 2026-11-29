# Accept-Encoding và lựa chọn cách nén nội dung

## Mục tiêu bài học

Sau bài này, bạn có thể:

1. Giải thích tại sao HTTP cần thương lượng **content coding** khi gửi cùng một biểu diễn với cách nén khác nhau.
2. Phân biệt `Accept-Encoding` trong request với `Content-Encoding` của biểu diễn thực tế, cũng như phân biệt chúng với `Content-Type` và `Transfer-Encoding`.
3. Đọc `gzip`, `br`, `deflate`, `zstd`, `identity`, wildcard `*` và trọng số `q`; giải thích các trường hợp **thiếu header**, **header rỗng** và **`q=0`**.
4. Phân tích cách server chọn cách nén theo khả năng client, biến thể có sẵn, kích thước, CPU và chính sách ứng dụng.
5. Hiểu cách client giải nén, cách cache dùng `Vary: Accept-Encoding`, ý nghĩa của `Content-Length`, `ETag` và những trường hợp lỗi đáng chú ý.
6. Thực hành đọc request–response và thử nghiệm các lựa chọn nén với `curl`.

Bài viết thuộc chương **Thương lượng nội dung** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response, URI và method xác định tương tác với tài nguyên; các header thương lượng cho server biết client sẵn sàng tiếp nhận biểu diễn nào; response status, header và body cho biết điều server đã gửi. Ở đây, chúng ta tập trung vào **cách mã hóa/nén dữ liệu biểu diễn** khi client và server giao tiếp.

## 1. Vì sao cần nén response?

Giả sử API trả danh sách 1.000 bài học ở `GET /lessons`. Dữ liệu JSON có thể chứa nhiều chuỗi lặp lại như tên trường `id`, `title`, `description`. Nén dữ liệu có thể giảm số byte truyền trên đường mạng, nhất là khi phản hồi lớn và nội dung có nhiều mẫu lặp.

Server có ít nhất hai lựa chọn cho cùng dữ liệu logic:

| Biến thể | Media type | Content coding | Dữ liệu truyền trên mạng |
| --- | --- | --- | --- |
| A | `application/json` | Không nén (`identity`) | Byte JSON gốc |
| B | `application/json` | `gzip` | Byte của JSON đã nén gzip |

Hai lựa chọn có thể mang **cùng dữ liệu JSON sau khi giải mã**, nhưng các byte truyền đi khác nhau. Client phải biết **mình hỗ trợ giải mã gì**, còn server phải cho biết **đã mã hóa response ra sao**.

Nén không phải lúc nào cũng có lợi:

- Nội dung văn bản lớn, HTML, JSON, CSS hoặc JavaScript thường có thể giảm kích thước đáng kể.
- JPEG, PNG, MP4 và nhiều dữ liệu vốn đã nén có thể giảm rất ít, thậm chí tăng kích thước khi nén tiếp.
- Response quá nhỏ có thể tốn nhiều chi phí CPU, khởi tạo bộ nén hoặc thời gian hơn lượng byte tiết kiệm được.
- Kết quả tùy dữ liệu, thuật toán, mức nén, phần mềm và điều kiện mạng; không có tỷ lệ giảm dung lượng cố định cho mọi response.

Vì vậy, server cần một cơ chế **chọn cách truyền phù hợp** thay vì mặc định mọi client đều nhận được mọi định dạng nén.

## 2. Hai header trọng tâm: `Accept-Encoding` và `Content-Encoding`

### `Accept-Encoding`: phía nhận cho biết khả năng và sở thích

Thông thường client gửi header này trong **request**:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Encoding: br, gzip;q=0.8
```

Cách đọc: client khai báo `br` và `gzip` là các content coding có thể nhận; `br` có trọng số mặc định `q=1`, còn `gzip` là `q=0.8`. Client vẫn có thể chấp nhận response không nén theo quy tắc `identity`, nếu chưa bị loại trừ rõ ràng.

### `Content-Encoding`: phía gửi mô tả cách dữ liệu được mã hóa

Nếu server chọn gzip, response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[body là các byte gzip, không phải JSON thuần đọc trực tiếp]
```

Client sẽ:

1. Đọc `Content-Encoding: gzip` để biết cách giải mã.
2. Giải nén các byte nhận được bằng gzip.
3. Dùng `Content-Type: application/json` để phân tích dữ liệu JSON thu được.

**`Accept-Encoding` mô tả điều phía nhận chấp nhận. `Content-Encoding` mô tả điều phía gửi thực sự đã dùng.** Không suy chắc server đã nén chỉ vì client gửi `Accept-Encoding: gzip`.

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `Accept-Encoding` | Danh sách content coding bên nhận chấp nhận, có thể kèm trọng số | `gzip, br;q=0.8` |
| `Content-Encoding` | Một hoặc nhiều content coding đã áp dụng lên biểu diễn | `gzip` |
| `Content-Type` | Media type của dữ liệu biểu diễn | `application/json` |
| `Content-Length` | Độ dài body **đã mã hóa như truyền đi**, nếu field được gửi hợp lệ | `Content-Length: 3240` |
| `Vary` | Những request header ảnh hưởng đến lựa chọn biến thể và điều kiện dùng lại cache | `Vary: Accept-Encoding` |

Lưu ý: `Content-Encoding` là metadata của **biểu diễn** và có thể xuất hiện trong **request có body** nếu client gửi dữ liệu đã nén lên server. `Accept-Encoding` cũng có trường hợp được server gửi trong một response lỗi `415` để thông báo các content coding mà server chấp nhận cho request body. Đây là những cách dùng bổ sung; bài học tập trung vào cách dùng phổ biến: **request chọn khả năng, response công bố cách nén**.

## 3. Những content coding thường gặp

| Token | Ý nghĩa | Ghi chú |
| --- | --- | --- |
| `gzip` | Nén theo định dạng gzip | Được hỗ trợ rộng rãi trong HTTP client/server |
| `br` | Brotli | Thường được dùng cho nội dung văn bản trên web; khả năng hỗ trợ tùy client và server |
| `deflate` | Content coding dựa trên zlib/deflate theo chuẩn HTTP | Từng có khác biệt triển khai lịch sử; kiểm tra thư viện |
| `zstd` | Zstandard | Có hỗ trợ trong các triển khai mới hơn; không mặc định mọi hệ thống đều hiểu |
| `identity` | Không dùng content coding | Chủ yếu dùng trong `Accept-Encoding` để chỉ lựa chọn không nén |
| `*` | Wildcard cho các coding không liệt kê đích danh | Chỉ có ý nghĩa trong danh sách thương lượng, không phải tên thuật toán nén |

Không phải tất cả thuật toán trên được hỗ trợ ở mọi browser, proxy, CDN hoặc HTTP library. Việc triển khai nên dựa vào danh sách đã kiểm thử và phù hợp với môi trường.

**`Content-Encoding: gzip` không thay đổi `Content-Type` thành “gzip”.** Ví dụ JSON vẫn có `Content-Type: application/json`; sau khi bỏ lớp gzip, body là JSON.

### Khi có nhiều lớp content coding

HTTP cho phép nhiều content coding được khai báo theo **thứ tự áp dụng**:

```http
Content-Encoding: gzip, br
```

Đây là ví dụ lý thuyết: dữ liệu được nén gzip **trước**, sau đó nén tiếp bằng Brotli. Khi nhận, client phải **giải mã theo thứ tự ngược lại**: giải Brotli trước, rồi gzip. Nén chồng nhiều lớp thường không cần thiết cho nội dung phổ biến; server chỉ nên làm vậy nếu client thực sự hỗ trợ và hệ thống có lý do cụ thể.

Không trộn danh sách content coding này với danh sách **sở thích** của `Accept-Encoding`: trong `Content-Encoding`, thứ tự là thứ tự lớp mã hóa, không phải thứ tự ưu tiên.

## 4. Đọc trọng số `q` trong `Accept-Encoding`

Một ví dụ:

```http
Accept-Encoding: br;q=1.0, gzip;q=0.8, identity;q=0.3
```

Client cho biết:

- `br`: chấp nhận với trọng số cao nhất (`q=1`).
- `gzip`: chấp nhận với mức thấp hơn (`q=0.8`).
- `identity`: không nén vẫn được chấp nhận (`q=0.3`).

Trong HTTP, quality value có giá trị từ `0` đến `1`, tối đa **ba chữ số thập phân**. Mục không ghi `;q=...` có trọng số mặc định `1`.

| Giá trị | Cách hiểu |
| --- | --- |
| `gzip` | Tương đương `gzip;q=1` về trọng số |
| `gzip;q=0.7` | Cho phép gzip với mức ưu tiên `0.7` |
| `gzip;q=0` | Không chấp nhận gzip |
| `br;q=1, gzip;q=0.5` | Ưu tiên Brotli hơn gzip nếu cả hai khả dụng và các yếu tố khác tương đương |
| `gzip;q=1.5` | Giá trị `q` không hợp lệ |
| `br;q=0.1234` | Không đúng cú pháp chuẩn vì có hơn ba chữ số thập phân |

**Trọng số không phải xác suất.** `gzip;q=0.8` không có nghĩa 80% response sẽ nén gzip, hoặc gzip nén được còn 80% dung lượng ban đầu.

HTTP mô tả cách xác định các coding chấp nhận được và mức ưu tiên tương đối. Server vẫn có thể xét thời gian CPU, kích thước body, loại dữ liệu, chính sách ứng dụng và cấu hình hạ tầng khi chọn coding. Mục **`q=0`** cần được coi là lựa chọn bị từ chối theo quy tắc đối sánh của header.

### Wildcard `*` và các coding chưa liệt kê

```http
Accept-Encoding: gzip;q=1, *;q=0.4
```

Client ưu tiên gzip, và khai báo trọng số `0.4` cho các content coding khác không được liệt kê đích danh. Nếu server có một coding khác mà client thực sự có khả năng xử lý, wildcard cho phép chọn nó theo ngữ nghĩa header; trên thực tế ứng dụng nên bảo đảm bộ giải mã có sẵn trước khi quảng cáo wildcard quá rộng.

Ví dụ khác:

```http
Accept-Encoding: gzip;q=0, *;q=0.5
```

Gzip **bị loại** dù wildcard cho phép các coding khác. Mục ghi đích danh `gzip;q=0` không được wildcard ghi đè.

Wildcard dùng để thương lượng coding không được liệt kê rõ. **`identity` có quy tắc mặc định đặc biệt**, nên cần đọc riêng ở mục tiếp theo.

## 5. `identity`: lựa chọn không nén và các trường hợp đặc biệt

`identity` biểu thị không áp dụng content coding. Response không nén thường **không gửi `Content-Encoding`**; không cần viết `Content-Encoding: identity` để mô tả JSON thuần.

Đây là phần dễ đọc nhầm nhất của `Accept-Encoding`.

| Header request | Cách hiểu cần nhớ |
| --- | --- |
| Không có `Accept-Encoding` | Theo ngữ nghĩa HTTP, **bất kỳ content coding** đều được coi là chấp nhận được; không mặc định “chỉ nhận không nén” |
| `Accept-Encoding:` với giá trị rỗng | Client **không muốn content coding** trong response |
| `Accept-Encoding: gzip` | Gzip được chấp nhận; `identity` thông thường vẫn được chấp nhận |
| `Accept-Encoding: gzip;q=0` | Không chọn gzip; biểu diễn không nén vẫn được chấp nhận nếu không bị loại rõ |
| `Accept-Encoding: identity;q=0, gzip;q=1` | Client loại trừ không nén và chấp nhận gzip |
| `Accept-Encoding: *;q=0` | Các coding chưa được liệt kê bị loại; `identity` cũng bị loại nếu không có mục `identity` cụ thể cho phép |
| `Accept-Encoding: *;q=0, identity;q=1` | Không nén được chấp nhận; các content coding khác bị loại nếu không có mục cụ thể khác cho phép |

Theo quy tắc `identity`, dữ liệu không nén được chấp nhận mặc định **trừ khi** bị loại rõ bằng `identity;q=0`, hoặc bằng `*;q=0` khi không có mục `identity` riêng ghi mức chấp nhận khác.

### Thiếu header không giống header rỗng

Hai request dưới đây mang ý nghĩa khác nhau:

**Request A: không có header `Accept-Encoding`**

```http
GET /lessons HTTP/1.1
Host: learn.example.test
```

Client không áp giới hạn content coding qua header này.

**Request B: header `Accept-Encoding` có giá trị rỗng**

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept-Encoding:
```

Client nêu mong muốn nhận body không dùng content coding.

Cần phân biệt hai tình huống khi tạo hoặc phân tích request trong công cụ: một số thư viện tự sinh `Accept-Encoding`, một số lệnh gỡ header hoàn toàn, và một số lệnh gửi field rỗng thật sự. Không dựa vào chuỗi cấu hình trong code mà hãy kiểm tra **request thực tế**.

### Muốn “bắt buộc nén” có đủ không?

```http
Accept-Encoding: gzip;q=1, identity;q=0, *;q=0
```

Client chỉ chấp nhận gzip theo ví dụ này. Nếu server có thể nén gzip thì có thể trả response gzip; nếu server không có biểu diễn nào chấp nhận được, nó có thể phản hồi `406 Not Acceptable`. Tuy nhiên, việc dùng `identity;q=0` để ép mọi response phải nén thường không cần thiết; nhiều ứng dụng để `identity` làm phương án an toàn khi nén không có lợi.

## 6. Server lựa chọn cách nén như thế nào?

Không có một thuật toán duy nhất buộc mọi server phải luôn chọn coding có `q` cao nhất trong mọi hoàn cảnh. Một quy trình triển khai có thể gồm:

1. **Xác định tài nguyên và định dạng biểu diễn**: ví dụ `GET /lessons` trả JSON.
2. **Xem request `Accept-Encoding`** và xác định những coding client chấp nhận, các mục `q=0` và `identity`.
3. **Lấy danh sách coding server có thể thực hiện**: ví dụ gzip và Brotli, hoặc chỉ gzip.
4. **Đánh giá hiệu quả nén**: loại dữ liệu, kích thước response, nội dung đã nén sẵn, CPU, độ trễ và khả năng phát trực tiếp.
5. **Chọn một biểu diễn tương thích**, có thể là không nén nếu client chấp nhận và nén không đáng giá.
6. **Gửi metadata khớp body**: `Content-Encoding` nếu nén, `Content-Type` cho media type, `Vary` khi phụ thuộc `Accept-Encoding`, `Content-Length` nếu biết và được phép gửi.
7. **Kiểm tra kết quả trên client và cache**: giải mã thành công, parse body đúng, không trả nhầm biến thể.

Ví dụ request:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Encoding: br;q=1, gzip;q=0.7, identity;q=0.5
```

Server có khả năng phục vụ Brotli và gzip. Khi nội dung JSON lớn, chọn Brotli là hợp lý:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding

[body JSON đã được nén Brotli]
```

Nếu JSON quá nhỏ và server đánh giá chi phí nén lớn hơn lợi ích, nó có thể chọn **không nén** vì `identity;q=0.5` vẫn được chấp nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding

{"items":[{"id":1,"title":"HTTP"}]}
```

Trong ví dụ này, `Vary: Accept-Encoding` vẫn hợp lý nếu server có thể trả biến thể đã nén khi nhận giá trị header khác. `Vary` mô tả **tiêu chí lựa chọn biến thể**, không phải bằng chứng response hiện tại đã nén.

### So sánh các lựa chọn triển khai

| Nội dung | Chọn nén thường hợp lý khi | Không nén thường hợp lý khi |
| --- | --- | --- |
| JSON/HTML lớn | Nhiều văn bản, nhiều mẫu lặp | Ít dữ liệu, phản hồi rất nhỏ |
| Ảnh/video | Có dữ liệu chưa được nén và thuật toán phù hợp | JPEG/PNG/MP4 vốn đã nén hiệu quả |
| Truyền trên mạng chậm | Tiết kiệm byte quan trọng | CPU/nén gây độ trễ lớn hơn lợi ích |
| Streaming | Có bộ nén stream phù hợp | Cần độ trễ thấp, flush thường xuyên gây chi phí |
| Dữ liệu bí mật | Đã đánh giá rủi ro và cấu hình an toàn | Có nguy cơ rò rỉ thông tin qua kích thước response nén |

Một CDN hoặc reverse proxy có thể thực hiện nén thay cho ứng dụng. Khi đó phải xem **response cuối cùng tới client**, vì tầng trung gian có thể thêm/xóa `Content-Encoding`, thay body, điều chỉnh `Content-Length`, `ETag` và `Vary`.

## 7. Hành trình của body: mã hóa, truyền và giải mã

Quy trình tổng quát:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /lessons + Accept-Encoding: gzip
    Note over S: Tạo biểu diễn JSON
    Note over S: Áp dụng gzip lên byte biểu diễn
    S-->>C: 200 + Content-Type: application/json + Content-Encoding: gzip
    Note over C: Giải mã gzip
    Note over C: Parse JSON sau khi giải nén
```

Giả sử JSON gốc là:

```json
{"id":42,"title":"Hành trình HTTP"}
```

Server áp dụng gzip lên **các byte** của JSON; kết quả là byte nhị phân. Không thể lấy nội dung JSON gốc làm body của response nhưng lại khai báo `Content-Encoding: gzip`: client sẽ cố giải nén và gặp lỗi.

Khi nhận, client có thể phải trải qua hai bước riêng:

1. **Giải mã content coding** để lấy dữ liệu biểu diễn (ví dụ giải gzip).
2. **Giải mã media type** để lấy cấu trúc ứng dụng (ví dụ parse JSON thành object).

Các HTTP library thường tự giải nén, có thể trả về body đã giải mã trong API của thư viện. Vì thế đừng tự giải nén lần hai nếu library đã xử lý; kiểm tra API và response ở mức raw khi cần.

### Thứ tự xử lý khi có nhiều lớp

Ví dụ server tuyên bố:

```http
Content-Type: application/json
Content-Encoding: gzip, br
```

Thứ tự tạo:

```text
JSON gốc -> gzip -> Brotli -> byte truyền đi
```

Thứ tự nhận:

```text
Byte truyền về -> giải Brotli -> giải gzip -> JSON gốc -> parse
```

Hệ thống không nên tự ý đổi thứ tự trong `Content-Encoding`: metadata phản ánh chính xác thứ tự mã hóa đã thực hiện.

## 8. Phân biệt `Content-Encoding`, `Transfer-Encoding` và nén header

Nhìn cùng một ví dụ HTTP/1.1:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[các chunk chứa byte biểu diễn đã nén gzip]
```

- `Content-Type: application/json`: dữ liệu **sau khi bỏ content coding** là JSON.
- `Content-Encoding: gzip`: representation data đã nén gzip.
- `Transfer-Encoding: chunked` trong HTTP/1.1: cách **đóng gói và xác định ranh giới thông điệp** khi truyền; không thay thế gzip.

Client HTTP/1.1 xử lý framing theo `chunked`, rồi xử lý content coding (nếu chưa được library thực hiện). HTTP/2 và HTTP/3 dùng cơ chế framing riêng, không dùng HTTP/1.1 `chunked` theo cùng cách. Tuy nhiên, `Accept-Encoding` và `Content-Encoding` vẫn dùng để thương lượng/mô tả nén **body** ở các phiên bản này.

Đừng nhầm với nén header của HTTP/2 (**HPACK**) và HTTP/3 (**QPACK**). HPACK/QPACK tiết kiệm byte của **header**, không phải là giá trị `Content-Encoding` và không thay thế Brotli/gzip cho body.

### `Content-Length` đo gì?

Khi response có body đã nén và có `Content-Length` hợp lệ, giá trị này tính số byte của **representation data đã nén**, không phải số byte JSON/HTML sau giải nén.

Ví dụ giả định: JSON gốc dài 8.000 byte, sau gzip dài 2.700 byte. Server có thể gửi:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 2700
Vary: Accept-Encoding

[2.700 byte gzip]
```

Con số chỉ minh họa; kích thước thực phụ thuộc nội dung và cấu hình nén. Khi HTTP/1.1 dùng `Transfer-Encoding: chunked`, không gửi đồng thời `Content-Length` để xác định framing. Trong HTTP/2 và HTTP/3, việc kết thúc stream có quy tắc riêng.

## 9. `Vary: Accept-Encoding`: cache phải nhận diện các biến thể

Giả sử cache đã lưu response gzip cho client A:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept-Encoding: gzip
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept-Encoding

[body gzip]
```

Client B gọi **cùng URI**, nhưng không chấp nhận gzip:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept-Encoding: identity
```

Nếu cache bỏ qua `Accept-Encoding`, B có thể nhận nhầm body gzip và không giải mã được. `Vary: Accept-Encoding` báo rằng cache phải xét giá trị header request khi tái sử dụng response đã lưu.

```mermaid
sequenceDiagram
    participant A as Client A
    participant K as Cache
    participant S as Server
    participant B as Client B
    A->>K: GET /lessons; Accept-Encoding: gzip
    K->>S: Chưa có response phù hợp
    S-->>K: Content-Encoding: gzip; Vary: Accept-Encoding
    K-->>A: Response gzip
    B->>K: GET /lessons; Accept-Encoding: identity
    Note over K: Response gzip không khớp Vary
    K->>S: Tìm/nhận biến thể phù hợp
    S-->>K: Không nén; Vary: Accept-Encoding
    K-->>B: Response không nén
```

**`Vary` không tự cho phép lưu response**: cache còn tuân theo `Cache-Control`, status, method và quy tắc HTTP caching khác. Khi server chọn biến thể theo `Accept-Encoding`, nên khai báo `Vary: Accept-Encoding` phù hợp trên cả phản hồi nén và không nén; nếu cố định một cách mã hóa bất kể header, cần xét kỹ hợp đồng tương thích với client.

### `ETag` của biến thể nén và không nén

Cùng nội dung logic nhưng JSON gốc và byte gzip là **hai biểu diễn có byte khác nhau**. Nếu server phát hành **strong ETag**, không nên dùng cùng một strong validator cho hai biểu diễn có dữ liệu byte khác nhau.

Ví dụ minh họa:

```http
# Biến thể không nén
ETag: "lessons-v5-identity"

# Biến thể gzip
ETag: "lessons-v5-gzip"
```

Có thể dùng **weak validator** trong những tình huống phù hợp, ví dụ `W/"lessons-v5"`, để biểu thị tương đương theo nghĩa yếu. Chính sách validator cần nhất quán với conditional request, caching và range request. `ETag` không phải cơ chế chính chọn nén; nó hỗ trợ xác thực tính mới và tính đồng nhất của biểu diễn được cache.

## 10. Đặc điểm của các lỗi liên quan

### 10.1. Không có cách gửi nào client chấp nhận

Giả sử client gửi:

```http
GET /lessons HTTP/1.1
Host: learn.example.test
Accept-Encoding: br;q=1, identity;q=0, *;q=0
```

Client chỉ cho phép Brotli. Nếu server không có khả năng tạo phản hồi Brotli và lựa chọn không nén cũng bị loại, không có cách mã hóa nào đáp ứng sở thích này. Server **có thể trả `406 Not Acceptable`** để chỉ không có biểu diễn response phù hợp.

```http
HTTP/1.1 406 Not Acceptable
Content-Type: text/plain; charset=utf-8

No acceptable content coding is available.
```

Lưu ý body lỗi ví dụ có thể được gửi để thông báo lý do không thể chọn biểu diễn; API cần có chính sách xử lý lỗi rõ. Không phải mọi yêu cầu `Accept-Encoding: br` đều dẫn đến `406`: do `identity` mặc định vẫn chấp nhận nếu không bị loại, server thường có thể gửi không nén.

### 10.2. Request body đã nén nhưng server không hỗ trợ

`Content-Encoding` cũng mô tả **body client gửi lên**:

```http
POST /documents HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Content-Encoding: br
Accept: application/json

[JSON đã nén Brotli]
```

Nếu server không hỗ trợ `br` cho request body, nó có thể trả **`415 Unsupported Media Type`**. Mã `415` có thể liên quan đến **media type hoặc content coding của request**, tùy nguyên nhân. Nếu vấn đề là coding, server có thể gửi `Accept-Encoding` trong response `415` để gợi ý những coding được hỗ trợ cho request body:

```http
HTTP/1.1 415 Unsupported Media Type
Accept-Encoding: gzip
Content-Type: text/plain; charset=utf-8

Unsupported request content coding.
```

Đây là một cách sử dụng hợp lệ khác của `Accept-Encoding`; **không nhầm** nó với response `Content-Encoding: gzip`. Trong response lỗi minh họa, `Accept-Encoding: gzip` là khả năng nhận **request body** do server công bố, còn `Content-Type` mô tả **body của response lỗi**.

### 10.3. Nén khai báo sai, giải nén lỗi

Nếu response có `Content-Encoding: gzip` nhưng body không đúng định dạng gzip, client có thể gặp lỗi giải nén, đọc body thất bại hoặc coi phản hồi hỏng. Lỗi này khác `406` hay `415`: server có thể đã trả status `200` nhưng **dữ liệu và metadata không khớp**.

Khi debug, cần kiểm tra lớp CDN/proxy có nén lại, giải nén rồi quên sửa header, hoặc có lỗi cắt cụt byte trên đường truyền hay không. Không sửa bằng cách bỏ qua `Content-Encoding` nếu dữ liệu thực tế vẫn cần giải mã.

## 11. Một vài quyết định hiệu năng và an toàn

Nén có lợi khi giảm số byte đáng kể, nhưng cần đo **tổng chi phí**:

| Yếu tố | Câu hỏi kỹ thuật |
| --- | --- |
| Kích thước | Body đủ lớn để nén có ích không? |
| Dạng dữ liệu | Đã nén sẵn chưa; mức độ lặp của văn bản ra sao? |
| CPU | Mức nén và số request đồng thời có làm tăng tải server không? |
| Độ trễ | Nén từng phần ảnh hưởng thời gian trả byte đầu tiên và streaming thế nào? |
| Cache/CDN | CDN có thể lưu/biến đổi biến thể gzip, br và identity nhất quán không? |
| Khả năng giải mã | Client/proxy thực tế hỗ trợ các coding nào? |
| Bảo mật | Có nén chung dữ liệu bí mật với nội dung do bên không tin cậy điều khiển không? |

Một số tấn công dựa trên **độ dài response đã nén** có thể làm lộ thông tin về bí mật khi dữ liệu bí mật được nén cùng dữ liệu có thể bị kẻ tấn công thao túng. Khi ứng dụng phản hồi thông tin nhạy cảm, cần đánh giá thiết kế nén, mức cô lập dữ liệu và cache. Điều này không có nghĩa phải tắt nén cho mọi dữ liệu; cần áp dụng cấu hình phù hợp với mô hình rủi ro.

Với ứng dụng nhiều tầng, nên biết chính xác **tầng nào thực hiện nén**. Nén cả ở backend lẫn proxy mà không kiểm soát có thể gây nén chồng, metadata sai hoặc tiêu hao CPU không cần thiết.

## 12. Thực hành đọc thông điệp và kiểm tra với `curl`

Các lệnh sau giả sử bạn có server chạy tại `http://localhost:8080` và endpoint `/lessons`. Chúng là **mẫu thử**, không khẳng định endpoint thực tế đã tồn tại.

### 12.1. Yêu cầu gzip

```bash
curl -i --compressed \
  -H 'Accept-Encoding: gzip' \
  http://localhost:8080/lessons
```

`--compressed` yêu cầu curl xử lý nội dung được nén bằng các coding mà bản build curl hỗ trợ. Khi có `-H 'Accept-Encoding: gzip'`, request nêu cụ thể gzip. Tùy bản build và phản hồi, curl có thể **hiển thị body đã giải nén** trong khi header `Content-Encoding` vẫn mô tả nội dung gốc nhận trên đường truyền.

### 12.2. Yêu cầu không nén

```bash
curl -i \
  -H 'Accept-Encoding: identity' \
  http://localhost:8080/lessons
```

Server phù hợp sẽ không chọn một coding bị client loại trừ. Với `identity`, kết quả dự kiến là body không nén. Cần kiểm tra server có tuân theo sở thích và `Content-Encoding` có vắng mặt hay không.

### 12.3. Thử trọng số và wildcard

```bash
curl -i --compressed \
  -H 'Accept-Encoding: gzip;q=0.7, identity;q=0.3' \
  http://localhost:8080/lessons

curl -i \
  -H 'Accept-Encoding: gzip;q=0, *;q=0' \
  http://localhost:8080/lessons
```

Lệnh thứ hai dùng để xem server xử lý tình huống client đã loại trừ các coding như thế nào. Hành vi có thể là lỗi thương lượng do `identity` cũng bị loại, tùy những biến thể và chính sách thực tế. Tránh tự động nhận định tất cả server đều trả cùng status.

### 12.4. Header rỗng và header vắng mặt

Một số phiên bản curl cho phép dùng dấu chấm phẩy cuối tên header để **gửi field rỗng**, khác với cú pháp có dấu hai chấm dùng để loại bỏ field:

```bash
# Gửi Accept-Encoding với giá trị rỗng
curl -i -H 'Accept-Encoding;' http://localhost:8080/lessons

# Gỡ header Accept-Encoding do curl hoặc cấu hình khác có thể thêm
curl -i -H 'Accept-Encoding:' http://localhost:8080/lessons
```

Để so sánh chính xác, sử dụng chế độ verbose (`-v`) hoặc nhật ký server nhằm xác nhận header đã được gửi. Một số client/lớp trung gian có thể chuẩn hóa hoặc thay đổi header trước khi request đến ứng dụng.

### Bảng kiểm thử

| Kịch bản | Kỳ vọng cần quan sát |
| --- | --- |
| `Accept-Encoding: gzip` | Nếu server chọn gzip, có `Content-Encoding: gzip` và body giải nén được |
| `Accept-Encoding: identity` | Không dùng coding khác khi không được chấp nhận; body đọc được không cần giải nén |
| `Accept-Encoding: gzip;q=0` | Server không chọn gzip cho request đó |
| `Accept-Encoding: br;q=1, gzip;q=0.5` | Server chọn trong các coding hỗ trợ và tương thích, có thể là br/gzip/identity |
| Client loại trừ `identity` và mọi coding server có | Cần kiểm thử hành vi lỗi thương lượng, có thể `406` |
| Response có `Vary: Accept-Encoding` | Cache không lấy nhầm biến thể khi request header khác |
| Response có `Content-Length` | Độ dài khớp số byte body đã mã hóa trên đường truyền |
| JSON có `Content-Encoding: gzip` | Sau giải nén, parser JSON hoạt động đúng |

**Gợi ý debug:** quan sát cùng lúc request thực tế, status, `Content-Type`, `Content-Encoding`, `Content-Length`, `Vary` và byte body. Khi curl hoặc thư viện tự giải nén, phân biệt rõ **byte trên mạng** với **body đã xử lý hiển thị trong chương trình**.

## 13. Các hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Có `Accept-Encoding: gzip` là server bắt buộc gửi gzip” | Client cho biết gzip được chấp nhận; `identity` thường vẫn hợp lệ nếu không bị loại |
| “Thiếu `Accept-Encoding` nghĩa là chỉ nhận được uncompressed” | Theo ngữ nghĩa HTTP, header vắng mặt không hạn chế coding |
| “`Accept-Encoding:` rỗng giống không có header” | Rỗng nói client không muốn content coding; vắng mặt không nêu hạn chế |
| “`q=0.5` nghĩa là server sẽ chọn 50% số lần” | `q` là trọng số sở thích, không phải xác suất |
| “`gzip;q=0` vẫn được phép nhờ `*;q=1`” | Mục ghi đích danh loại gzip; wildcard không ghi đè nó |
| “`Content-Type: application/json` nghĩa body trên mạng luôn là JSON thuần” | Body có thể là gzip/br; cần giải nén theo `Content-Encoding` trước |
| “`Content-Encoding` và `Transfer-Encoding` giống nhau” | Một cái là coding của representation, một cái là framing/truyền thông điệp |
| “HTTP/2/3 không cần content coding” | Framing HTTP/2/3 không thay thế nén body |
| “Response không nén thì không cần `Vary`” | Nếu server chọn biến thể theo `Accept-Encoding`, response không nén cũng cần `Vary` phù hợp |
| “Có `Vary` là response tự động được cache” | Khả năng lưu trữ còn chịu `Cache-Control` và quy tắc cache |
| “Content-Length của gzip là số byte JSON sau giải nén” | Nó đo body đã mã hóa khi được gửi hợp lệ |
| “Tắt mọi nén luôn là cách an toàn nhất” | Cần đánh giá rủi ro theo loại dữ liệu và thiết kế ứng dụng; tránh kết luận cực đoan |

## 14. Câu hỏi tự kiểm tra

1. Với `Accept-Encoding: gzip`, server có thể trả dữ liệu không nén không? Nêu điều kiện.
2. `Accept-Encoding` và `Content-Encoding` khác nhau về vai trò như thế nào?
3. Vì sao `Accept-Encoding:` rỗng không đồng nghĩa với việc không gửi header này?
4. Giải thích `identity` và tình huống `Accept-Encoding: gzip;q=1, identity;q=0, *;q=0`.
5. Nếu response có `Content-Type: application/json` và `Content-Encoding: gzip`, client cần làm gì trước khi parse JSON?
6. Vì sao server nén theo `Accept-Encoding` phải suy nghĩ về `Vary` trên response **không nén**?
7. `Transfer-Encoding: chunked` trong HTTP/1.1 và `Content-Encoding: gzip` phục vụ hai nhiệm vụ gì?
8. Vì sao strong `ETag` có thể cần khác nhau giữa hai biến thể gzip và identity?
9. Tình huống nào có thể trả `406`? Tình huống gửi request body với coding không hỗ trợ có thể trả mã nào?
10. Khi một client library tự giải nén, cần tránh thao tác gì trên body đã được giải mã?

### Gợi ý trả lời

1. Có, vì `identity` được chấp nhận mặc định nếu không bị loại rõ; server còn xét tính phù hợp của nén.
2. `Accept-Encoding` là khả năng và sở thích bên nhận; `Content-Encoding` mô tả coding thực sự áp dụng lên biểu diễn.
3. Header rỗng tuyên bố không muốn content coding, còn header vắng mặt không đưa ra giới hạn qua trường đó.
4. `identity` là không nén; trong ví dụ, client loại trừ không nén và mọi coding khác gzip.
5. Giải gzip để lấy byte JSON, rồi parse theo media type.
6. Cache phải phân biệt response tạo từ các request với `Accept-Encoding` khác nhau dù biến thể hiện tại không nén.
7. `chunked` xác định cách truyền thông điệp HTTP/1.1; gzip nén byte biểu diễn.
8. Strong validator không nên tuyên bố hai representation data khác byte là cùng biểu diễn mạnh.
9. `406` khi không có cách mã hóa response chấp nhận được; `415` có thể xuất hiện khi server không hỗ trợ content coding của request body.
10. Tránh giải nén lại cùng một body; kiểm tra thư viện đã xử lý và metadata có còn phản ánh byte gốc không.

## Ghi nhớ

- **`Accept-Encoding`** cho server biết client có thể nhận **content coding** nào và ưu tiên ra sao.
- **`Content-Encoding`** cho biết **body thực tế** đã được mã hóa như thế nào; giải mã nó trước khi đọc theo `Content-Type`.
- **`identity`** là trường hợp không nén; các giá trị **header vắng mặt**, **header rỗng**, **`q=0`** và wildcard có ngữ nghĩa khác nhau.
- **Nén là lựa chọn của hệ thống** trong số các biến thể tương thích; dữ liệu đã nén sẵn, response nhỏ, CPU và độ trễ có thể khiến không nén hợp lý hơn.
- Khi lựa chọn phụ thuộc `Accept-Encoding`, **`Vary: Accept-Encoding`** giúp cache tránh trả nhầm biến thể; các metadata như `Content-Length` và `ETag` cũng cần khớp với biểu diễn thực tế.
- Hãy đọc **URI/method → request header → lựa chọn server → status/response header → body → cache** như một hành trình HTTP request–response thống nhất.
