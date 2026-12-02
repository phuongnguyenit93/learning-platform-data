# 416 Range Not Satisfiable và kiểm tra phạm vi hợp lệ

Một trình tải xuống đã ghi 1.000 byte vào tệp tạm rồi gửi `Range: bytes=1000-` để tải phần còn lại. Nếu biểu diễn trên server cũng dài đúng **1.000 byte**, sẽ không tồn tại byte số 1000: các vị trí hợp lệ chỉ là **0 đến 999**. Server có thể trả **`416 Range Not Satisfiable`**, kèm `Content-Range: bytes */1000` để cho biết chiều dài hiện tại.

Nhưng **`416` không có nghĩa rằng mọi lỗi liên quan đến `Range` đều phải trả `416`**. Request có thể sai cú pháp, dùng đơn vị Range không được hỗ trợ, có một số khoảng không thỏa nhưng một khoảng khác thỏa, bị điều kiện `If-Range` vô hiệu hóa hoặc đơn giản bị server **bỏ qua**. Các tình huống đó dẫn tới kết quả khác nhau: `200`, `206`, `304`, `400`, `412` hoặc các lỗi tùy ngữ cảnh.

Bài này thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`, nơi người học tìm hiểu hành trình HTTP request–response qua URL, method, status code, headers, body, các phiên bản giao thức và kết nối; đồng thời phân tích cache, redirect, content negotiation và lỗi truyền tải. Ở đây, trọng tâm là **xác định một byte-range request có thể được đáp ứng hay không, khi nào `416` đúng ngữ nghĩa, và client phải xử lý nó ra sao để không làm hỏng file tải tiếp**.

Sau bài học, bạn có thể:

- Hiểu `416 Range Not Satisfiable` trong ngữ cảnh **GET** của một *selected representation*.
- Phân biệt `Range: bytes=...` (request) với `Content-Range: bytes */N` (response `416`).
- Kiểm tra các dạng **`start-end`**, **`start-`**, **`-suffixLength`**, nhiều khoảng và tệp rỗng.
- Tách bạch **range sai cú pháp**, **range hợp lệ nhưng không thỏa**, **range được phục vụ** và **range bị bỏ qua**.
- Lý giải `200`/`206`/`304`/`412`/`416` cùng `If-Range`, strong ETag, `Content-Encoding` và cache.
- Viết kiểm thử ranh giới, nhận diện overflow, range flood và lỗi triển khai ở Java/Spring Boot.
- Dùng `curl`/Java `HttpClient` để chẩn đoán và thiết kế thuật toán tải tiếp an toàn.

## 1. Bắt đầu bằng mô hình byte 0-based

Giả sử server có một biểu diễn dài **16 byte ASCII**:

```text
Offset:  0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15
Byte:    0 1 2 3 4 5 6 7 8 9  A  B  C  D  E  F
Nội dung liền nhau: 0123456789ABCDEF
```

Với chiều dài `N = 16`, chỉ số byte hợp lệ là **`0` đến `N - 1 = 15`**. HTTP byte ranges **bao gồm cả hai đầu**.

| Range request | Vị trí có thể phục vụ | Độ dài |
|---|---|---:|
| `bytes=0-0` | 0 | 1 |
| `bytes=0-3` | 0, 1, 2, 3 | 4 |
| `bytes=4-7` | 4, 5, 6, 7 | 4 |
| `bytes=10-15` | 10–15 | 6 |
| `bytes=15-15` | 15 | 1 |
| `bytes=16-` | Không có byte nào, vì offset bắt đầu bằng chiều dài | 0 |
| `bytes=99-100` | Không có byte nào | 0 |

**Công thức cho một đoạn hợp lệ** từ `first` đến `last`:

\[
\operatorname{length} = \operatorname{last} - \operatorname{first} + 1.
\]

Ví dụ `bytes=0-99` yêu cầu **100 byte**, không phải 99 byte. Nếu file đã lưu đúng `N` byte và client gửi tiếp `bytes=N-`, request bắt đầu ở **byte đầu tiên không tồn tại**. Tuy nhiên, chỉ dựa vào `416` để xác nhận download hoàn tất vẫn là một sai lầm: dữ liệu local có thể hỏng, sai version hoặc sai content coding.

### 1.1. Một response `416` điển hình

**Request:**

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=16-

```

**Một response có thể hợp lệ:**

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */16
Content-Length: 0
Cache-Control: no-store

```

Đây là response **không có body**. `Content-Range: bytes */16` công bố tổng chiều dài **16 byte** của biểu diễn đang được xét; không công bố một khoảng được phục vụ. `Cache-Control: no-store` là **chính sách minh họa** cho API không muốn cache lưu response, không phải header bắt buộc của mọi `416`.

### 1.2. So sánh trực tiếp với `206` và `200`

Nếu request là `Range: bytes=12-` với cùng file 16 byte, một server có thể đáp ứng:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=us-ascii
Content-Range: bytes 12-15/16
Content-Length: 4

CDEF
```

Body `CDEF` thực sự có bốn byte ASCII.

Nếu server **bỏ qua Range**, nó có thể trả toàn bộ file:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=us-ascii
Content-Length: 16

0123456789ABCDEF
```

**`416` có nghĩa request range không được phục vụ**, còn **`206` có phần byte đáp ứng**, và **`200` có thể là một full representation dù client đã gửi Range**. Hãy luôn kiểm tra **status cuối** trước khi ghi byte vào tệp tạm.

## 2. Ngữ nghĩa chuẩn của `416 Range Not Satisfiable`

Theo HTTP Semantics (RFC 9110), `416` cho biết **tập phạm vi trong request `Range` không thể được thỏa mãn**, hoặc bị từ chối vì yêu cầu nhiều phạm vi nhỏ/chồng lấn không hợp lý. Trường hợp phổ biến nhất với `bytes` là **không có bất kỳ byte nào trong selected representation đáp ứng một range được chỉ định**.

### 2.1. Không phải mọi request có `Range` đều được xét để tạo `416`

Trước khi xét phạm vi, server phải xử lý những vấn đề như:

- Method có ngữ nghĩa Range phù hợp không? **`Range` được định nghĩa cho `GET`**; server bỏ qua `Range` ở method khác.
- Caller có được phép xem tài nguyên không?
- URI có tồn tại và selected representation có được xác định không?
- Request preconditions có tạo `304 Not Modified` hoặc `412 Precondition Failed` không?
- `If-Range` có khớp validator không? Nếu không khớp, cần xử lý full representation thay vì dùng phạm vi cũ.
- Range unit có được hỗ trợ không? Server phải **bỏ qua** `Range` với đơn vị không hiểu.
- Server có quyết định **bỏ qua Range** hợp lệ và phục vụ full response không?

Vì vậy việc thấy `Range: bytes=999999-` **không đủ để khẳng định response bắt buộc là `416`**. Cần nhìn toàn bộ request và quyết định phục vụ của server.

### 2.2. Điều kiện *satisfiable* đối với tập byte-range

Gọi `N` là số byte của **selected representation** sau khi server chọn media type, content coding và biến thể thích hợp. Một tập byte-range hợp lệ có thể được thỏa mãn nếu **ít nhất một** trong hai điều kiện đúng:

1. Có một **byte-range-spec** với vị trí đầu `first-pos` **nhỏ hơn `N`**.
2. Có một **suffix-byte-range-spec** với `suffix-length` **khác 0**.

Điều kiện này mô tả **tính satisfiable theo định nghĩa của tập byte ranges**, không yêu cầu server luôn phải trả `206`. Có một trường hợp biên tinh tế: với `N = 0`, **suffix-length khác 0 vẫn thỏa điều kiện satisfiable hình thức trong RFC**, nhưng representation rỗng không có byte thực để gửi trong một `206` đơn phạm vi. Server có thể bỏ qua Range để trả full `200` rỗng hoặc xử lý việc không có byte giao nhau bằng `416` theo ngữ nghĩa/chính sách thích hợp. Không tạo `Content-Range: bytes 0-0/0` giả.

**Nhiều khoảng:** chỉ cần **một** phần có thể thỏa mãn thì không nên kết luận cả tập là không thỏa chỉ vì các phần khác nằm ngoài cuối. Server có thể phục vụ phần thỏa mãn, gộp/chọn ranges phù hợp, hoặc bỏ qua Range.

### 2.3. `416` còn dùng với range flood không hợp lý

Một request như:

```http
Range: bytes=0-0,2-2,4-4,6-6,8-8,10-10,12-12,14-14
```

có nhiều phần nhỏ. Một tập có **rất nhiều khoảng nhỏ, chồng lấn hoặc không hợp lý** có thể bị server từ chối để tránh lạm dụng tài nguyên. **Không có một con số mặc định của HTTP** như “hơn 8 range luôn phải là `416`”; chính sách phụ thuộc ứng dụng và server, trong giới hạn quy định của giao thức.

Không phải yêu cầu multi-range nào cũng là tấn công: phần mềm đọc PDF, media player hoặc downloader có thể cần các đoạn không liên tiếp. Chính sách nên giới hạn hợp lý và kiểm thử với client được hỗ trợ.

### 2.4. `416` không phải lời khẳng định “file chưa từng tồn tại”

`416` có nghĩa **phạm vi của một selected representation không được đáp ứng** trong request này. Nó khác:

| Status | Ý nghĩa thường gặp |
|---|---|
| `404 Not Found` | Không tìm thấy tài nguyên phù hợp hoặc áp chính sách che giấu sự tồn tại. |
| `401 Unauthorized` | Thiếu credentials hợp lệ; có challenge thích hợp. |
| `403 Forbidden` | Không có quyền truy cập tài nguyên. |
| **`416 Range Not Satisfiable`** | Range bị từ chối/không thỏa với representation đang xét. |
| `413 Content Too Large` | **Request content** quá lớn; không phải offset GET quá cao. |
| `431 Request Header Fields Too Large` | **Request header fields** quá lớn; không phải mọi Range ngoài file. |
| `400 Bad Request` | Có thể phù hợp khi request/header sai cú pháp, tùy parser và hoàn cảnh. |

Nếu caller chưa được phân quyền, đừng vội phát `416` kèm kích thước tệp bí mật; trước tiên phải áp chính sách truy cập. **`416` không phải một thông báo rằng caller được phép đọc tài nguyên**.

## 3. Kiểm tra ba dạng range đơn

Range unit phổ biến là `bytes`. Một request có thể dùng ba dạng:

```text
Range: bytes=first-last
Range: bytes=first-
Range: bytes=-suffixLength
```

Mỗi dạng có quy tắc khác nhau. Đừng parse chỉ bằng cách đếm dấu trừ rồi áp cùng một phép tính.

### 3.1. Dạng đóng: `bytes=first-last`

Ví dụ:

```http
Range: bytes=100-199
```

Nếu representation dài 1.000 byte, đây là đoạn 100–199, **100 byte**. Các điều kiện:

- `first` và `last` là số nguyên không âm hợp lệ theo cú pháp Range.
- `last >= first`; nếu không, đặc tả byte-range-spec sai.
- Để có byte thực phục vụ, `first < N`.
- Nếu `last >= N` nhưng `first < N`, server có thể **kẹp điểm cuối ở `N - 1`**.

Ví dụ `bytes=900-1200` với `N = 1000` có thể tạo:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 900-999/1000
Content-Length: 100

[100 byte thực tế]
```

Dòng trong ngoặc là chú thích, không phải body 100 byte trên wire.

### 3.2. Dạng mở: `bytes=first-`

```http
Range: bytes=400-
```

Với `N = 1000`, có thể phục vụ byte **400 đến 999**, dài **600 byte**. Nếu `first = 999`, còn đúng **một byte**; nếu `first = 1000`, **không còn byte**, nên Range đó không thỏa.

Số byte được yêu cầu trong trường hợp hợp lệ:

\[
\operatorname{length} = N - first.
\]

Không dùng `N - first + 1` cho dạng mở: byte cuối đã là `N - 1`.

### 3.3. Dạng suffix: `bytes=-suffixLength`

```http
Range: bytes=-200
```

Với `N = 1000`, yêu cầu **200 byte cuối**: offsets **800–999**. Đây không phải yêu cầu bắt đầu từ byte 200. Nếu suffix dài hơn file:

```http
Range: bytes=-1200
```

thì có thể phục vụ **toàn bộ 1000 byte**, ví dụ `Content-Range: bytes 0-999/1000`. Suffix-length **0** (`bytes=-0`) là một yêu cầu không tạo ra phạm vi byte nào có thể thỏa.

Với `N > 0` và suffix-length `S > 0`:

\[
\operatorname{actualLength} = \min(S,N),\quad
\operatorname{start}=N-\operatorname{actualLength},\quad
\operatorname{end}=N-1.
\]

### 3.4. Cần phân biệt `bytes=200-` và `bytes=-200`

| Với file 1.000 byte | Phần trả khi đáp ứng |
|---|---|
| `Range: bytes=200-` | Byte **200–999**, 800 byte. |
| `Range: bytes=-200` | Byte **800–999**, 200 byte. |
| `Range: bytes=0-200` | Byte **0–200**, 201 byte. |
| `Range: bytes=200-200` | **Chỉ byte 200**, 1 byte. |

Đây là lỗi phổ biến khi hiện thực nút “tải phần cuối” hoặc thuật toán resume. Một dấu trừ đứng trước hay sau số tạo ra **hai thao tác hoàn toàn khác nhau**.

## 4. Bảng quyết định ranh giới với một biểu diễn 1.000 byte

Giả sử `N = 1000`, các vị trí byte hợp lệ là `0..999`:

| `Range` | Phần có thể phục vụ | Trạng thái khi xử lý được phạm vi |
|---|---|---|
| `bytes=0-0` | `0–0`, 1 byte | Có thể `206`. |
| `bytes=0-99` | `0–99`, 100 byte | Có thể `206`. |
| `bytes=0-999` | `0–999`, 1.000 byte | Có thể `206` dù đoạn bao phủ toàn file. |
| `bytes=0-1000` | Kẹp thành `0–999` | Có thể `206`. |
| `bytes=999-999` | `999–999`, 1 byte | Có thể `206`. |
| `bytes=999-` | `999–999`, 1 byte | Có thể `206`. |
| `bytes=1000-` | **Không còn byte** | `416` nếu server từ chối vì không thỏa; cũng có thể bỏ qua Range. |
| `bytes=1000-1000` | **Không còn byte** | Tương tự. |
| `bytes=2000-3000` | **Không còn byte** | Tương tự. |
| `bytes=-1` | `999–999`, 1 byte | Có thể `206`. |
| `bytes=-1000` | `0–999`, 1.000 byte | Có thể `206`. |
| `bytes=-1500` | `0–999`, 1.000 byte | Có thể `206`. |
| `bytes=-0` | Không có byte nào từ suffix | Không thỏa; `416` hoặc fallback theo quy tắc. |
| `bytes=900-1200` | Kẹp thành `900–999`, 100 byte | Có thể `206`. |
| `bytes=100-99` | **Sai cú pháp byte-range-spec** | Không tự động gán `416`; cần chính sách parse/ignore. |
| `bytes=0-9,2000-3000` | Có ít nhất đoạn `0–9` | Không xem cả tập là hoàn toàn không thỏa. |
| `bytes=2000-3000,3000-4000` | Không có đoạn nào thỏa | Có thể `416` nếu từ chối tập. |

**Đừng học thuộc cột status như một ràng buộc tuyệt đối**: một server có thể bỏ qua Range và trả **`200 OK`**, hoặc request preconditions/auth có thể đưa đến status khác. Cột này mô tả kết quả khi server quyết định **xử lý** request range theo khả năng thỏa mãn.

### 4.1. Byte 1000 là vị trí bắt đầu của *phần còn thiếu*, không phải byte có sẵn

Một client đã lưu đúng 1000 byte có thể gửi `Range: bytes=1000-` vì nó nghĩ “tải từ byte kế tiếp”. Nếu tài nguyên vẫn dài 1000 byte thì `416` có thể xảy ra. Nhưng điều đó **không chứng minh file tạm đã đủ và đúng**:

- File tạm có thể đã bị ghi lặp 20 byte rồi thiếu 20 byte khác.
- Server có thể đã đổi file nhưng giữ cùng kích thước.
- Client có thể đã lưu **byte sau giải nén**, trong khi Range tính theo byte **đã content-encode**.
- File có thể chưa được flush xuống đĩa hoặc checksum sai.

Vì vậy, **đối chiếu chiều dài, validator mạnh và integrity** trước khi chuyển file tạm thành file hoàn chỉnh.

### 4.2. Tệp rỗng là trường hợp phải kiểm thử riêng

Với `N = 0`, không có byte 0:

```http
GET /files/empty.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-0

```

Một cách phản hồi:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */0
Content-Length: 0

```

Server cũng có thể **bỏ qua Range và trả `200` với content rỗng**. Không phát `206` với `Content-Range: bytes 0-0/0`, vì representation rỗng không có byte nào.

## 5. `Content-Range: bytes */N` trong response `416`

Trong một `206` đơn phạm vi, `Content-Range` chỉ ra **phạm vi đã được gửi**:

```http
Content-Range: bytes 400-999/1000
```

Trong một `416`, nó có dạng **unsatisfied-range**:

```http
Content-Range: bytes */1000
```

Hai dạng **khác cú pháp và khác ngữ nghĩa**.

### 5.1. Dấu `*` đứng **trước** `/` có nghĩa gì?

Với `Content-Range: bytes */1000`:

- `bytes` là tên range unit.
- `*` thay thế vị trí **phạm vi đã được gửi**, vì response này **không gửi một khoảng byte**.
- `1000` là tổng số byte của **selected representation** khi server biết.
- Đây **không** phải cú pháp của `Range` request; request dùng `Range: bytes=...`.

Không parse `bytes */1000` như thể `first = 0` và `last = 1000`. Dấu sao này **không** có nghĩa client yêu cầu toàn file.

### 5.2. Tham số total không phải `Content-Length`

Một `416` có thể có **body rỗng**:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

Ở đây:

| Giá trị | Ý nghĩa |
|---|---|
| `Content-Range: bytes */1000` | File/representation hiện được công bố dài 1.000 byte. |
| `Content-Length: 0` | **Response hiện tại** không mang byte content. |
| `416` | Range request không được phục vụ. |

Hai con số 1.000 và 0 hoàn toàn có thể xuất hiện cùng lúc; **không có mâu thuẫn**.

### 5.3. Response `416` có thể có nội dung giải thích

Không phải mọi `416` đều có body rỗng. Một API có thể trả Problem Details:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Type: application/problem+json
Content-Range: bytes */1000
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/range-not-satisfiable",
  "title": "Requested range is not satisfiable",
  "status": 416,
  "detail": "No requested byte interval can be served.",
  "code": "RANGE_NOT_SATISFIABLE"
}
```

Ví dụ **lược HTTP message framing** và không công bố `Content-Length` vì nội dung hiển thị cần được mã hóa đúng thành byte trong response thực. `code` là extension của ứng dụng, không phải thành viên bắt buộc RFC 9457.

Đừng gửi cả `Content-Length: 0` **và** một JSON body như trên; hai thông tin sẽ mâu thuẫn. Client phải coi body `416` là **lỗi**, không ghép JSON đó vào file tải.

### 5.4. `Content-Range` trong `416` nên được công bố khi biết chiều dài

Theo RFC 9110, server tạo `416` đối với byte-range request **nên** gửi `Content-Range` với **chiều dài hiện tại** của selected representation khi có thể xác định. Đây là metadata quan trọng để client:

1. Biết offset có vượt kích thước hiện tại hay không.
2. So sánh file tạm đã lưu với total length của representation.
3. Phát hiện tài nguyên bị rút ngắn hoặc đổi phiên bản.
4. Quyết định cần tải lại toàn bộ hay có thể xác minh file đã đủ.

**`Content-Range` không thay thế ETag, checksum hoặc kiểm tra quyền**. Với file private, việc công bố chính xác kích thước cũng có thể nhạy cảm.

### 5.5. Không tạo `Content-Range` sai ở `206` hoặc `200`

| Response | Cách dùng thông thường |
|---|---|
| `206` một range | `Content-Range: bytes first-last/total`. |
| `206 multipart/byteranges` | Mỗi **part** có `Content-Range`; không đặt một `Content-Range` đơn ở cấp response ngoài. |
| `416` cho byte-range request | `Content-Range: bytes */total` khi biết chiều dài. |
| `200 OK` full response | Không dùng `Content-Range` để giả vờ response đầy đủ là partial. |
| `304 Not Modified` | Không có content; không dùng như một response byte-range. |

Tại `206`, dạng `bytes first-last/*` có thể dùng nếu tổng chiều dài thật sự chưa biết; nhưng khi tổng dài đã biết thì nên dùng giá trị đúng. `bytes */N` là dạng **unsatisfied**, không mô tả một phần content đã phục vụ.

## 6. Nhiều khoảng: có **một** khoảng thỏa thì sao?

Một `Range` có thể chứa **danh sách** nhiều khoảng:

```http
Range: bytes=0-9,2000-3000
```

Với file 1.000 byte:

- Khoảng `0–9` **thỏa mãn**, gồm 10 byte.
- Khoảng `2000–3000` **không thỏa**, vì nằm ngoài cuối.
- Cả **tập** không phải là “không có bất kỳ phạm vi thỏa mãn” chỉ vì khoảng thứ hai sai vị trí.

Server có thể phục vụ phần hữu ích hoặc bỏ qua Range theo quy tắc/chính sách; **không gán `416` máy móc cho cả tập chỉ vì một khoảng không thỏa**.

### 6.1. Ba ví dụ cần phân biệt

| Request với total 1.000 | Phạm vi nào có thể thỏa? | Kết luận |
|---|---|---|
| `bytes=0-9,2000-3000` | `0–9` | **Có ít nhất một** khoảng thỏa. |
| `bytes=800-1200,1300-1400` | Kẹp `800–999` | **Có ít nhất một** khoảng thỏa. |
| `bytes=1100-1200,1300-1400` | Không có | Tập không thỏa, `416` có thể phù hợp. |

Một server được phép áp chính sách **từ chối những range sets quá phức tạp** dù có phần thỏa; khi đó phải phân biệt “bị từ chối vì số lượng/cách sắp xếp không hợp lý” với “không có byte nào thỏa”. Cần trả status và thông báo lỗi theo ngữ nghĩa phù hợp, không hứa mọi tập có một khoảng thỏa sẽ được trả `206`.

### 6.2. Khi server đáp ứng nhiều khoảng

Request:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-9,100-109

```

Một response `206` đa phạm vi có thể dùng **`multipart/byteranges`**:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RangeBoundary42
ETag: "file-v7"

--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[10 byte đầu]
--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 100-109/1000

[10 byte tại offset 100]
--RangeBoundary42--
```

Đây là **mô hình để đọc cấu trúc**, không phải 20 byte file đầy đủ: trong response thực, MIME dùng CRLF, các delimiter phải đúng và nội dung từng part phải là byte thật.

**Không đặt** `Content-Range: bytes 0-109/1000` ở cấp response ngoài như thể toàn body là một đoạn liên tục. Mỗi part mô tả **phạm vi của chính nó**. Nếu dùng `Content-Length` cấp ngoài, nó phải tính **cả MIME overhead**.

### 6.3. `multipart/byteranges` không phải `multipart/form-data`

| Đặc điểm | `multipart/byteranges` | `multipart/form-data` |
|---|---|---|
| Ngữ cảnh thường gặp | GET download **nhiều khoảng** trong response. | Upload form/tệp trong request. |
| Mỗi part có | `Content-Range`, media type phù hợp. | `Content-Disposition: form-data; name="..."`. |
| Ý nghĩa part | Một đoạn của **cùng selected representation**. | Một field/tệp/metadata riêng trong form. |
| Kết hợp dữ liệu | Ghi byte về **đúng offset**. | Bind field theo `name` của ứng dụng. |

Một client tải tiếp không được viết toàn bộ `multipart/byteranges` xuống file như một chuỗi byte raw rồi coi là file đã hoàn tất. Phải parse MIME và đọc `Content-Range` **từng part**.

### 6.4. Chống yêu cầu quá nhiều range

Một yêu cầu có hàng trăm ranges nhỏ/chồng lấn có thể làm tăng:

- I/O đọc file hoặc object storage không liên tiếp.
- CPU phân tích, hợp nhất và tính byte intervals.
- Kích thước MIME boundary/part headers.
- Số cache misses, số request từ CDN tới origin.
- Chi phí mạng/CPU lớn so với byte hữu ích.

HTTP cho phép server từ chối các tập phạm vi bất thường; nó cũng có thể bỏ qua Range và phục vụ toàn biểu diễn. Server nên **giới hạn số range, tổng overhead, đồng thời, tốc độ request và tài nguyên đọc**; không cần hỗ trợ mọi tập hàng nghìn khoảng do Internet gửi.

## 7. Range **sai cú pháp** khác Range **không thỏa mãn**

Đây là điểm rất quan trọng khi thiết kế error handling.

### 7.1. Không thỏa mãn: cú pháp có thể đúng

```http
Range: bytes=2000-2999
```

Đây là một byte-range-spec đúng hình thức, nhưng với file 1.000 byte nó **không có byte nào** để đáp ứng. `416` kèm `Content-Range: bytes */1000` có thể là kết quả hợp lý.

### 7.2. Sai cú pháp: `last` nhỏ hơn `first`

```http
Range: bytes=900-800
```

Theo cú pháp byte-range-spec, `last-pos` phải không nhỏ hơn `first-pos`. Request trên có **một khoảng sai cú pháp**, khác với một khoảng đúng cú pháp nhưng nằm ngoài biểu diễn.

Tùy parser và ngữ cảnh, server có thể bỏ qua Range, từ chối request malformed hoặc phản hồi khác phù hợp. **Không có lý do để khẳng định mọi header sai cú pháp luôn phải nhận `416`**, bởi `416` chủ yếu thể hiện range không thể đáp ứng hoặc bị từ chối theo ngữ nghĩa Range.

### 7.3. Thiếu số, đơn vị lạ hoặc ký tự bất thường

| Header minh họa | Vấn đề cần nhận diện |
|---|---|
| `Range: bytes=` | Không có range-spec. |
| `Range: bytes=--100` | Dạng dấu trừ sai cú pháp. |
| `Range: bytes=abc-def` | Không phải byte positions hợp lệ. |
| `Range: bytes=100-50` | `last-pos` nhỏ hơn `first-pos`. |
| `Range: bytes=-0` | Suffix-length 0, không tạo byte range thỏa. |
| `Range: items=0-10` | Range unit `items` không được HTTP server này hiểu: **bỏ qua Range**. |
| `Range: bytes=999999999999999999999999999-` | Con số có thể lớn hơn kiểu nguyên; parser cần tránh overflow. |

Một server hiểu `bytes` nhưng không hiểu `items` **phải bỏ qua** Range với range unit không hỗ trợ theo RFC. Nó không nên tự đổi `items` thành `bytes` hoặc phát `416` chỉ vì không nhận ra unit.

### 7.4. `Range` không áp dụng cho POST như một giao thức upload

`Range` được định nghĩa trong ngữ nghĩa **GET**. Nếu request gửi:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Range: bytes=0-99
Content-Type: application/octet-stream

[byte upload thực tế]
```

thì trường Range **không** biến POST thành “upload chunk 0–99”; server bỏ qua Range ở method mà ngữ nghĩa Range không được định nghĩa. Muốn upload từng phần cần **giao thức/endpoint có session, offset, part ID và quy tắc riêng**. Không lẫn `Content-Range` của `206` download với yêu cầu sửa một phần tài nguyên bằng PUT.

### 7.5. Header có số lớn phải được xử lý không overflow

Với một string rất dài:

```http
Range: bytes=184467440737095516160-184467440737095516999
```

không được parse thành `int` rồi để tràn thành số âm và vô tình seek trước đầu file. Parser cần giới hạn, kiểm tra giá trị số, **không cấp phát bộ nhớ dựa trực tiếp vào range do client khai** và không để request bất thường làm crash server.

Nếu muốn một API chấp nhận các con số lớn hơn khả năng lưu trữ của backend, cần quy tắc chuyển đổi an toàn; không nên âm thầm truncate `first` hoặc `last`.

## 8. Thứ tự quyết định status: preconditions, `If-Range` và policy

`Range` chỉ được xử lý khi request GET **nếu không có Range** sẽ tạo response `200 OK`. Các điều kiện HTTP khác có thể khiến request không đi tới bước kiểm tra range.

### 8.1. `If-None-Match` có thể dẫn tới `304` trước khi Range được áp dụng

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
If-None-Match: "file-v7"
Range: bytes=400-

```

Nếu validator cache khớp và những điều kiện liên quan thỏa quy tắc, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "file-v7"
Cache-Control: private, max-age=60

```

**`304` không mang content**. Không thể ghép nó vào file tạm như các byte 400–999. `If-None-Match` kiểm tra **tính mới của representation**, không thay thế `If-Range` để hoàn tất file thiếu dữ liệu.

### 8.2. `If-Match` không khớp có thể dẫn tới `412`

Ví dụ client khai `If-Match: "file-v6"` nhưng server có `"file-v7"`. Tùy request và thứ tự đánh giá preconditions, response có thể là **`412 Precondition Failed`**, trước khi xét `Range`.

### 8.3. `If-Range` không khớp làm Range bị bỏ qua

Giả sử client đã lưu **400 byte đầu của phiên bản v7**, nhưng server nay có v8:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"

```

Nếu validator không khớp, server bỏ qua Range và có thể trả:

```http
HTTP/1.1 200 OK
ETag: "file-v8"
Content-Length: 1000

[toàn bộ representation v8]
```

**Đừng trả `416` chỉ vì offset 400 nằm ngoài một file mới ngắn hơn** khi `If-Range` không khớp đã yêu cầu gửi full. Mục tiêu của `If-Range` là ngăn trộn các byte khác phiên bản.

### 8.4. `If-Range` dùng strong validator

Với entity tag:

```text
ETag: "file-v7"      # strong
ETag: W/"file-v7"    # weak
```

Hai dòng là **hai ví dụ riêng**, không phải hai header ETag được gửi đồng thời. Một client **không được tạo `If-Range` chứa weak ETag**: việc ghép byte cần strong comparison. `If-Range` còn có thể dùng HTTP-date nếu ngày đó là validator đủ mạnh theo quy tắc HTTP; không nên xem mọi `Last-Modified` như bằng chứng byte tuyệt đối giống nhau.

### 8.5. Luồng quyết định hợp lý

```mermaid
flowchart TD
    A["GET có Range"] --> B["Kiểm tra authentication, quyền và selected representation"]
    B --> C{"Nếu bỏ Range, kết quả có là 200?"}
    C -- "Không: 304/412/404/403..." --> D["Trả status tương ứng, chưa xử lý Range"]
    C -- "Có" --> E{"If-Range có và khớp?"}
    E -- "Không khớp" --> F["Bỏ qua Range, trả full 200"]
    E -- "Không có hoặc khớp" --> G{"Range unit được hiểu và server muốn xử lý?"}
    G -- "Không" --> F
    G -- "Có" --> H{"Ít nhất một byte-range phù hợp?"}
    H -- "Có" --> I["206: đúng byte + Content-Range"]
    H -- "Không / tập bị từ chối" --> J["416: có thể kèm bytes */N"]
```

Sơ đồ giản lược xử lý malformed headers, status của proxy và chính sách giới hạn. Nó nhằm giúp phân biệt **những quyết định khác nhau**, không thay thế HTTP parser/framework thật.

## 9. `416` phải được tính theo **selected representation**

Một URL không luôn tương ứng với một chuỗi byte bất biến. Server có thể chọn biểu diễn theo `Accept`, `Accept-Language`, `Accept-Encoding` và trạng thái tài nguyên.

### 9.1. Độ dài có thể khác giữa các representation

Ví dụ minh họa:

| Variant | `Content-Type` | `Content-Encoding` | Tổng số byte giả định |
|---|---|---|---:|
| Bản văn bản identity | `text/plain; charset=utf-8` | Không có | 1.000 |
| Cùng nội dung văn bản gzip | `text/plain; charset=utf-8` | `gzip` | 420 |
| Bản PDF được render | `application/pdf` | Không có | 12.000 |

Với cùng yêu cầu `Range: bytes=500-`:

- Identity 1.000 byte: **có thể** trả byte 500–999.
- Gzip 420 byte: **không có byte thứ 500**, nên range không giao nội dung của selected representation.
- PDF 12.000 byte: **có thể** trả byte 500–11999.

Như vậy không thể quyết định `416` dựa trên kích thước một file trong storage mà **bỏ qua variant thực sự được chọn**.

### 9.2. `Content-Encoding` ảnh hưởng số byte Range

Nếu response có `Content-Encoding: gzip`, byte-range offsets áp dụng cho **representation đã áp dụng content coding**, không phải văn bản sau giải nén. Một client nhận partial gzip bytes rồi tự giải nén để ghi đĩa có thể không còn giữ offset tương ứng với `Content-Range`.

Ví dụ:

```http
GET /docs/guide.txt HTTP/1.1
Host: docs.example.test
Accept-Encoding: gzip
Range: bytes=500-

```

Nếu gzip representation dài 420 byte, request không giao với byte hiện tại của variant đó. Server có thể bỏ qua Range và gửi `200`, hoặc nếu xử lý như tập không thỏa thì trả `416` với **chiều dài gzip 420 byte**, không phải chiều dài identity 1.000 byte. Cần xem response cuối và server policy.

### 9.3. `Vary` giúp cache chọn đúng biến thể

Một response được chọn theo `Accept-Encoding` có thể chứa:

```http
Vary: Accept-Encoding
ETag: "guide-gzip-v7"
Content-Encoding: gzip
```

Không lấy ETag của bản gzip làm strong validator cho bản identity nếu hai byte representations khác nhau. Một CDN hoặc cache ghép slices từ hai variants có thể tạo file hỏng dù URI và filename giống nhau.

### 9.4. Không coi ZIP file là HTTP gzip coding

`Content-Type: application/zip` mô tả định dạng file ZIP, **không** đồng nghĩa response đang dùng `Content-Encoding: gzip`. Nếu object là một file ZIP 5 MiB và server truyền nguyên byte ZIP (identity), range offsets tính trên **byte ZIP đó**. Không tự giải nén ZIP rồi dùng offset sau giải nén để tạo `Range` HTTP.

### 9.5. `Content-Length` và `Content-Range` đếm các đối tượng khác nhau

Một response:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 400-499/1000
Content-Length: 100

[100 byte thực tế]
```

cho biết response hiện tại dài 100 byte, toàn representation dài 1.000 byte.

Một `416`:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

cho biết không có body và biểu diễn dài 1.000 byte. **`Content-Length: 0` không được dùng như total length để xét satisfiable**.

## 10. `416` khi tải tiếp: client phải làm gì?

Đây là tình huống nghiệp vụ thường gặp nhất:

```text
Client đang lưu một file tạm: 1.000 byte
Client gửi Range: bytes=1000-
Server trả 416, Content-Range: bytes */1000
```

Client có thể nghĩ “vậy là đã đủ 1.000 byte!”. Điều đó **có thể đúng về số lượng byte**, nhưng chưa chứng minh đã tải **đúng** tài nguyên.

### 10.1. Tình huống A: file tạm có vẻ đã đủ

Nếu:

1. Byte count local bằng 1.000.
2. Tổng độ dài response `416` cũng là 1.000.
3. Client có **strong ETag** còn khớp với selected representation.
4. Content coding/variant nhất quán.
5. Tính toàn vẹn của file tạm được kiểm tra theo hợp đồng.

thì client có thể cân nhắc kết thúc download, hoặc thực hiện kiểm tra HEAD/GET có điều kiện để chắc dữ liệu còn đúng. Nhưng **chỉ riêng `416` + cùng số byte chưa đủ**.

### 10.2. Tình huống B: file tạm dài hơn remote

```text
Local partial: 1.000 byte
Server current representation: 800 byte
Request: Range: bytes=1000-
Response: 416, Content-Range: bytes */800
```

Có thể file đã bị rút ngắn, sai object, sai content coding hoặc client đang giữ file từ phiên bản khác. **Không cắt local từ 1.000 xuống 800 rồi mặc định đúng**. Cần kiểm tra validator; thường tải lại full representation hoặc báo thay đổi phiên bản.

### 10.3. Tình huống C: file tạm ngắn hơn remote nhưng Range sai

```text
Local verified prefix: 400 byte
Remote total: 1.000 byte
Client gửi nhầm Range: bytes=1200-
Response: 416, Content-Range: bytes */1000
```

Ở đây chắc chắn **còn dữ liệu cần tải** nhưng client tính offset sai. Nó phải sửa logic offset, không kết luận “server không hỗ trợ Range” hoặc “đã hoàn tất”.

### 10.4. Tình huống D: If-Range không khớp và server trả full `200`

Client có 400 byte của v7 nhưng server nay có v8:

```http
GET /files/report.pdf HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "v7"

```

Server đánh giá validator không khớp và trả `200` với full v8. Đây là kết quả đúng mục đích của `If-Range`: **không ghép byte từ hai phiên bản**.

### 10.5. Bảng xử lý status khi resume

| Final response | Ý nghĩa | Hành động đúng |
|---|---|---|
| `206` một range | Một phần biểu diễn đã được trả. | Kiểm tra `Content-Range`/validator/coding, ghi đúng offset. |
| `206 multipart/byteranges` | Nhiều phần MIME. | Parse từng part, ghi theo offset riêng. |
| `200` | Full selected representation. | Tải mới/ghi đè file tạm, không append mù quáng. |
| **`416`** | Range không được phục vụ. | Đối chiếu `bytes */N`, version, local size, integrity; không tự kết luận hoàn tất. |
| `304` | Không có response content; cache validator phù hợp. | Xử lý cached representation/metadata, không append. |
| `412` | Precondition failed. | Kiểm tra validator/điều kiện, không append. |
| `401`/`403`/`404` | Auth, quyền hoặc resource. | Không coi body lỗi là dữ liệu file. |
| Không có final status | Lỗi transport/TLS/stream. | Giữ byte đã xác minh, retry có giới hạn theo chính sách. |

### 10.6. Thuật toán tải tiếp tham khảo

Một client có thể lưu metadata (định dạng **do ứng dụng định nghĩa**):

```json
{
  "resourceId": "f-42",
  "selectedEncoding": "identity",
  "strongEtag": "\"file-v7\"",
  "expectedLength": 1000,
  "verifiedPrefixBytes": 400,
  "tempFileId": "download-f-42.part"
}
```

Sau đó:

1. Giữ cùng URL/representation và xác thực/quyền thích hợp.
2. Tính offset từ **số byte đã ghi và được kiểm tra**, không từ progress UI.
3. Nếu có strong validator, gửi `Range: bytes=N-` + `If-Range: "etag"`.
4. Đọc **status trước khi quyết định append**.
5. Với `206`, kiểm tra start/end/total, ETag và content coding, rồi ghi đúng offset.
6. Với `416`, xem `Content-Range: bytes */total`; kiểm tra local length và strong validator trước khi tuyên bố hoàn tất; nếu không khớp, tải lại hoặc tái đồng bộ.
7. Với `200`, thay file tạm bằng full representation mới.
8. Nếu checksum/digest được API hỗ trợ, so sánh sau khi đã đủ byte.
9. Chỉ publish/rename file tạm khi byte count, validator và integrity đều đạt yêu cầu.

```mermaid
flowchart TD
    A["Có N byte local đã được xác minh"] --> B["GET Range: bytes=N- + If-Range khi có strong ETag"]
    B --> C{"Final status?"}
    C -- "206" --> D["Kiểm tra Content-Range + ETag + coding + body count"]
    D --> E{"Đoạn đúng?"}
    E -- "Có" --> F["Ghi đúng offset, kiểm tra toàn vẹn"]
    E -- "Không" --> G["Bỏ partial không an toàn / tải lại"]
    C -- "416" --> H["Đọc bytes */total nếu có"]
    H --> I{"Local length, version và integrity khớp?"}
    I -- "Có" --> J["Có thể xác nhận hoàn tất theo contract"]
    I -- "Không" --> G
    C -- "200" --> K["Thay file tạm bằng full representation"]
    C -- "304 / 412 / 4xx / 5xx" --> L["Xử lý status, không append"]
    C -- "Không nhận response" --> M["Transport error, retry có giới hạn"]
```

### 10.7. Không dùng `416` như một API “kiểm tra tồn tại”

Gửi Range rất cao để đoán kích thước hoặc sự tồn tại của file là cách dễ làm rò rỉ metadata nếu backend trả `Content-Range` trước khi kiểm tra quyền. Với file riêng tư, API nên có endpoint metadata/HEAD được **phân quyền**, hoặc áp chính sách auth trước mọi GET/Range.

## 11. Java: hàm tính **byte interval** không tự parse HTTP

Để hiểu số học, hãy viết một helper chỉ làm nhiệm vụ **từ các số đã được parse hợp lệ thành byte interval thực tế**. Đó không phải một HTTP Range parser hoàn chỉnh.

### 11.1. Lớp `RangeBounds` sử dụng `long` và `Optional`

Ví dụ Java 17+:

```java
import java.util.Optional;

public final class RangeBounds {
    private RangeBounds() {}

    public record Slice(long start, long end, long total) {
        public Slice {
            if (total <= 0 || start < 0
                    || end < start || end >= total) {
                throw new IllegalArgumentException("Invalid slice");
            }
        }

        public long length() {
            return end - start + 1;
        }

        public String contentRange() {
            return "bytes " + start + "-" + end + "/" + total;
        }
    }

    // Đã parse cú pháp "first-last" thành hai số không âm.
    public static Optional<Slice> closed(
            long first, long requestedLast, long total) {
        requireTotal(total);
        if (first < 0 || requestedLast < first) {
            throw new IllegalArgumentException("Malformed byte range");
        }
        if (first >= total) {
            return Optional.empty();
        }
        long actualLast = Math.min(requestedLast, total - 1);
        return Optional.of(new Slice(first, actualLast, total));
    }

    // Đã parse cú pháp "first-".
    public static Optional<Slice> open(long first, long total) {
        requireTotal(total);
        if (first < 0) {
            throw new IllegalArgumentException("Invalid first position");
        }
        if (first >= total) {
            return Optional.empty();
        }
        return Optional.of(new Slice(first, total - 1, total));
    }

    // Đã parse cú pháp "-suffixLength".
    public static Optional<Slice> suffix(long count, long total) {
        requireTotal(total);
        if (count < 0) {
            throw new IllegalArgumentException("Invalid suffix length");
        }
        if (count == 0 || total == 0) {
            return Optional.empty();
        }
        long actual = Math.min(count, total);
        return Optional.of(
                new Slice(total - actual, total - 1, total));
    }

    private static void requireTotal(long total) {
        if (total < 0) {
            throw new IllegalArgumentException("Negative length");
        }
    }
}
```

Đoạn này hữu ích để thử **số học**, nhưng có những giới hạn quan trọng:

- Nó nhận **`long` đã parse**, không phân tích trực tiếp header `Range` và không biết range unit, khoảng trắng, dấu phẩy, số quá lớn hơn `long`, HTTP preconditions hoặc If-Range.
- `Optional.empty()` ở đây nghĩa là **không có khoảng byte thực nào để trả** trong trường hợp đơn; nó **không phải máy quyết định chính thức khi nào toàn request phải trả `416`**. Nhất là trường hợp suffix và file rỗng có sắc thái “satisfiable” theo định nghĩa RFC như đã nêu ở mục 2.
- `IllegalArgumentException` đại diện lỗi cú pháp/đầu vào helper, **không phải ánh xạ mặc định sang HTTP `416`**.
- Không tự động hỗ trợ nhiều ranges, content coding, cache, strong validator hoặc streaming.
- Với độ dài vượt `Long.MAX_VALUE` hoặc dạng số quá dài, parser cấp trên phải từ chối/giới hạn an toàn.

### 11.2. Kiểm thử phép tính bằng JUnit 5

Ví dụ các test case:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class RangeBoundsTest {
    @Test
    void closedRangeIsInclusive() {
        var slice = RangeBounds.closed(0, 99, 1000).orElseThrow();
        assertEquals(100, slice.length());
        assertEquals("bytes 0-99/1000", slice.contentRange());
    }

    @Test
    void clampsLastToRepresentationEnd() {
        var slice = RangeBounds.closed(900, 1200, 1000)
                .orElseThrow();
        assertEquals(900, slice.start());
        assertEquals(999, slice.end());
        assertEquals(100, slice.length());
    }

    @Test
    void firstEqualToTotalHasNoBytes() {
        assertTrue(RangeBounds.open(1000, 1000).isEmpty());
    }

    @Test
    void suffixIsNotOpenRange() {
        var slice = RangeBounds.suffix(200, 1000).orElseThrow();
        assertEquals(800, slice.start());
        assertEquals(999, slice.end());
    }

    @Test
    void suffixLongerThanFileReturnsWholeFile() {
        var slice = RangeBounds.suffix(1200, 1000).orElseThrow();
        assertEquals(0, slice.start());
        assertEquals(1000, slice.length());
    }

    @Test
    void emptyFileHasNoActualByteSlice() {
        assertTrue(RangeBounds.open(0, 0).isEmpty());
        assertTrue(RangeBounds.suffix(1, 0).isEmpty());
    }

    @Test
    void reverseRangeIsMalformedInsteadOfOutOfBounds() {
        assertThrows(IllegalArgumentException.class,
                () -> RangeBounds.closed(900, 800, 1000));
    }
}
```

Đây là test cho **helper số học**, không xác nhận Spring MVC sẽ tự trả status/headers đúng. Cần có **integration tests HTTP** ở những tầng thật sự xử lý GET/Range.

### 11.3. Không tự xây parser bằng `String.split("-")`

Cú pháp byte-range còn có suffix `-200`, nhiều khoảng `0-99,200-299`, số có thể rất dài, unit không hỗ trợ và những trường hợp malformed. Một parser tự viết nhanh có thể:

- Cắt `-200` thành phần rỗng và `200` rồi hiểu thành `0-200`.
- Chấp nhận `100-99` hoặc sinh length âm.
- Overflow khi chuyển các số quá lớn thành `int`.
- Bỏ qua preconditions/`If-Range`.
- Tạo `206` nhưng đọc sai số byte từ stream.

Sử dụng bộ phân tích Range được bảo trì của HTTP server/framework; helper `RangeBounds` chỉ minh họa quy tắc số học **sau khi đã parse có kiểm soát**.

## 12. Spring MVC: phục vụ Resource và xử lý `416` theo đúng chặng

Với Spring Boot 3/Spring MVC, ứng dụng có thể trả `Resource` qua `ResponseEntity<Resource>`; tùy phiên bản, loại resource, converters và điều kiện phản hồi, Spring MVC có khả năng xử lý Range requests mà không phải tự viết toàn bộ parser.

### 12.1. Controller minh họa: phân quyền trước khi đọc file

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record DownloadAsset(
        Path serverControlledPath,
        String safeDownloadName,
        MediaType verifiedMediaType,
        String strongEtag) {
}

@RestController
@RequestMapping("/v1/files")
class FileDownloadController {
    private final FileCatalog catalog;

    FileDownloadController(FileCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // Catalog phải kiểm tra principal, tenant và quyền của object.
        // Không lấy path trực tiếp từ id hoặc filename caller gửi.
        DownloadAsset file = catalog.authorizedAsset(id);
        Resource content =
                new FileSystemResource(file.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(file.safeDownloadName())
                .build();

        return ResponseEntity.ok()
                .contentType(file.verifiedMediaType())
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header("Accept-Ranges", "bytes")
                .eTag(file.strongEtag())
                .body(content);
    }
}
```

`FileCatalog` là **service giả định** do ứng dụng tự triển khai. `authorizedAsset` phải xác thực và kiểm tra object-level authorization; storage key/path phải do server kiểm soát, media type phải được xác minh và filename tải xuống phải an toàn. Strong ETag phải đại diện cho **byte của selected representation**, không chỉ là filename hoặc size.

**Quan trọng:** đoạn code là ví dụ cách bố trí controller, **không bảo đảm tự động hỗ trợ đúng mọi Range request** trong mọi môi trường. Cần kiểm tra:

- Spring Framework/Spring Boot và servlet container thực tế.
- Kiểu `Resource`: `FileSystemResource` thường đọc lại được; `InputStreamResource` có thể chỉ đọc một lần nên không phù hợp một số cơ chế Range.
- Status ban đầu là `200` để cơ chế Range của framework có cơ hội xử lý.
- Các bộ message converter, `HttpRange`/`ResourceRegion` và cấu hình conditional requests.
- `If-Range` có được đánh giá đúng cùng ETag, và `416` có `Content-Range` thích hợp không.
- Tệp có bất biến trong suốt quá trình stream không.

**Không chỉ tự thêm `Accept-Ranges: bytes` rồi giả định controller có thể phát `206`/`416` chính xác.** Hãy đo response thực qua integration tests.

### 12.2. Nếu tự xử lý `416`, cần tạo metadata phù hợp

Giả sử code **đã xác định** byte-range request được nhận diện đúng, không có byte giao nhau và đã kiểm tra quyền. Một helper ở tầng tạo response có thể trả:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

static ResponseEntity<Void> rangeNotSatisfiable(long totalBytes) {
    if (totalBytes < 0) {
        throw new IllegalArgumentException("Negative representation length");
    }
    return ResponseEntity.status(416)
            .header(HttpHeaders.CONTENT_RANGE, "bytes */" + totalBytes)
            .build();
}
```

Đây chỉ là **helper minh họa** trong một class Java có import thích hợp. **Không gọi helper cho mọi lỗi parse, cho unit không hỗ trợ, cho mọi `Range` trên POST hoặc trước khi xét `If-Range`/preconditions**. Chỉ dùng khi code phía trước đã quyết định **`416` là status phù hợp**.

### 12.3. Vì sao không tự đặt `206` cho toàn bộ file?

Sai:

```java
// SAI: nếu Resource vẫn là toàn bộ file và không có Content-Range đúng.
return ResponseEntity.status(206).body(content);
```

`206` phải có dữ liệu của range đã được xác định. Với một range, server cần `Content-Range: bytes first-last/total` và đúng byte content. Với nhiều ranges, nó cần `multipart/byteranges` đúng cấu trúc hoặc một cách xử lý hợp lệ khác. **Gắn status 206 không tự khiến Spring cắt stream đúng vị trí**.

### 12.4. Khi tự hiện thực cắt byte, rủi ro ở đâu?

Một hệ thống tự xử lý Range phải:

1. Parse range unit/cú pháp và giới hạn độ dài/số phạm vi.
2. Phân biệt malformed với unsatisfiable.
3. Chọn representation và công bố media type/content coding/validator đúng.
4. Đánh giá preconditions và `If-Range` theo quy tắc trước khi xét byte offsets.
5. Tính `start`/`end` có kẹp giới hạn, tránh overflow.
6. Seek/skip đúng số byte; với stream không seekable, phải quyết định có hỗ trợ Range hay không.
7. Trả `206`/`416`/`200` cùng headers/body nhất quán.
8. Đảm bảo byte của object không đổi giữa lúc tính size/ETag và lúc truyền.
9. Xử lý partial I/O failure, client ngắt và cleanup.

Nếu storage là file lớn hoặc object store, cân nhắc `ResourceRegion`/`HttpRange`, thư viện framework, CDN hoặc cơ chế Range của object storage đã được kiểm thử, thay vì tự xây parser và bộ cắt stream từ đầu.

## 13. `curl`: tái hiện `416` và quan sát response

Các ví dụ dùng endpoint test **giả định** `http://localhost:8080/files/example.bin`, với selected representation **1.000 byte** khi không đổi content coding. Nếu chưa có server hoặc file tương ứng, lệnh có thể không thành công; đây là **kịch bản kiểm thử** chứ không phải kết quả được bảo đảm.

### 13.1. Yêu cầu byte hợp lệ để có đối chứng

```bash
curl --http1.1 \
  -r 999-999 \
  -D - \
  -o ./last-byte.bin \
  'http://localhost:8080/files/example.bin'
```

Nếu server hỗ trợ Range và trả `206`, mong đợi `Content-Range: bytes 999-999/1000` cùng **1 byte content**. Nhưng vẫn cần đọc status thực nhận; server có quyền bỏ qua Range và trả full `200`.

### 13.2. Yêu cầu bắt đầu ngay ngoài file

```bash
curl --http1.1 \
  -r 1000- \
  -D - \
  -o ./range-result.body \
  'http://localhost:8080/files/example.bin'
```

Nếu server từ chối vì không thỏa, có thể quan sát:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

**Đừng chỉ nhìn `range-result.body` để kết luận**: tệp này có thể rỗng khi `416`, có thể chứa body lỗi có cấu trúc hoặc thậm chí chứa full file nếu server bỏ qua Range và trả `200`.

### 13.3. Kiểm tra yêu cầu vượt quá cuối file

```bash
curl --http1.1 \
  -r 900-1200 \
  -D - \
  -o ./tail-result.bin \
  'http://localhost:8080/files/example.bin'
```

Đây **không** phải range hoàn toàn không thỏa: với file 1.000 byte, còn các byte **900–999**. Một `206` có thể trả đúng **100 byte** với `Content-Range: bytes 900-999/1000`.

### 13.4. Suffix ngắn hơn và dài hơn file

```bash
curl --http1.1 -r -100 \
  -D - -o ./last-100.bin \
  'http://localhost:8080/files/example.bin'

curl --http1.1 -r -1500 \
  -D - -o ./last-1500.bin \
  'http://localhost:8080/files/example.bin'
```

Với file 1.000 byte, lệnh thứ nhất yêu cầu 100 byte cuối; lệnh thứ hai có thể được phục vụ bằng **toàn bộ 1.000 byte** trong một response `206`.

### 13.5. Một range thỏa và một range không thỏa

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,2000-3000' \
  -D - \
  -o ./mixed-ranges.body \
  'http://localhost:8080/files/example.bin'
```

Nếu server phục vụ các phần phù hợp trong `206`, cần xem `Content-Type` và `Content-Range` thực tế. Đừng bắt server trả `416` chỉ vì khoảng thứ hai nằm ngoài file. Nếu server gửi MIME multipart, **không ghi toàn bộ MIME body thành một file binary đã ghép**.

### 13.6. `If-Range` khi file đổi

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "old-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-result.bin \
  'http://localhost:8080/files/example.bin'
```

Nếu validator không khớp, response có thể là **`200` full representation**. Lệnh chỉ lưu body; một downloader phải tự quyết định ghi thay thế hay append sau khi xác minh status/validator.

### 13.7. HEAD và metadata không có body

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

HEAD thường hữu ích để quan sát `Content-Length`, `ETag`, `Content-Type` và `Accept-Ranges` mà **không tải content**. Không thấy `Accept-Ranges` **không chứng minh** server không hỗ trợ; khi cần, thử GET với Range hợp lệ trên môi trường được phép.

### 13.8. Giữ headers và byte file tách rời

Các ví dụ dùng `-D -` in headers và `-o` để lưu body. Không dùng `curl -i -o ./file.bin` rồi mặc định file chứa byte binary sạch, vì có thể trộn HTTP header trong output tùy cách gọi.

Với kiểm thử tải file, nên ghi nhận **status**, **Content-Range**, **Content-Length**, **Content-Encoding**, **ETag** và **byte thực nhận**. Chỉ dùng dữ liệu test không nhạy cảm; không chia sẻ logs có token/cookie/signed URL.

## 14. Java `HttpClient`: quan sát một response `416`

Java 11+ có `java.net.http.HttpClient`. Ví dụ dưới đây cố ý dùng một **file test nhỏ**, vì `BodyHandlers.ofByteArray()` sẽ đọc toàn bộ body dù response là `200` full.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class UnsatisfiedRangeProbe {
    public static void main(String[] args) throws Exception {
        var client = HttpClient.newHttpClient();
        var request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=1000-")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        var response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Range: "
                + response.headers().firstValue("Content-Range")
                        .orElse("(not present)"));
        System.out.println("Content-Length: "
                + response.headers().firstValue("Content-Length")
                        .orElse("(not present)"));
        System.out.println("Received bytes: " + response.body().length);
    }
}
```

Các kết quả có thể khác nhau:

| Kết quả thực | Giải thích |
|---|---|
| `416` và `bytes */1000` | Range ngoài biểu diễn; server công bố total. |
| `200` và body 1.000 byte | Server bỏ qua Range; client có full file. |
| `401`/`403`/`404` | Vấn đề credentials, quyền hoặc resource. |
| Exception/timeout | Có thể **không tồn tại HTTP response** để đọc. |

Đừng dùng `statusCode() >= 400` rồi bỏ mọi header: chính `Content-Range` trên `416` có thể hữu ích để sửa thuật toán resume. Ngược lại, đừng dùng `Content-Range` để bypass auth hoặc ghi body lỗi vào file.

### 14.1. Downloader production cần streaming và quota

`ofByteArray()` có thể dùng nhiều RAM với response lớn, nhất là khi server bất ngờ trả full `200`. Với file lớn, dùng `BodyHandlers.ofFile` hoặc streaming subscriber thích hợp, nhưng phải thiết kế cơ chế **lưu tạm, kiểm tra status, giới hạn byte, xác minh body/integrity và atomic commit**.

Nếu response được giải nén tự động hoặc đổi variant ở proxy, cần đảm bảo byte đang lưu **cùng selected representation** trước khi tính offset lần tiếp theo.

## 15. CDN, cache và HTTP/1.1–HTTP/3

### 15.1. Ai là chặng phát `416`?

Request có thể đi qua:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN / Edge
    participant O as Origin / Spring
    C->>E: GET + Range: bytes=1000-
    alt Edge có metadata/object version hợp lệ
        E-->>C: 416 / 200 / response theo policy
    else Edge cần xác minh hoặc lấy origin
        E->>O: GET + Range / revalidation
        O-->>E: 200 / 206 / 416 / 304 / lỗi
        E-->>C: Final response nhất quán
    end
```

CDN có thể phục vụ từ cache, xử lý Range hoặc chuyển request tới origin tùy cấu hình. Một response `416` từ edge **không chứng minh** Spring controller đã chạy. Khi điều tra, xem log/correlation ID, `Via` hoặc `Cache-Status` nếu hệ thống có, và so sánh validators/byte sizes giữa các chặng.

### 15.2. Cache không được ghép byte khác phiên bản

Hai partial responses:

```text
Slice A: bytes 0-499/1000, ETag "file-v7"
Slice B: bytes 500-999/1000, ETag "file-v8"
```

**Không thể ghép** chỉ vì cùng URI và tổng size 1.000. HTTP cache phải tuân thủ quy tắc partial combining và validators, đặc biệt là **strong validator** khi cần đảm bảo cùng byte representation.

Một `416` có thể giúp client/cache biết chiều dài hiện tại, nhưng **không tạo ra byte còn thiếu**. Chỉ có một header total length không chứng thực các byte local.

### 15.3. Content negotiation và `Vary`

Nếu origin chọn representation theo `Accept-Encoding` hoặc `Accept`, cache cần phân biệt variants bằng `Vary` khi phù hợp. Không dùng `Content-Range: bytes */420` của gzip variant để tuyên bố identity variant dài 420 byte.

### 15.4. `416` có thể đến trước khi origin đọc body file

Nếu proxy nắm được metadata đã xác minh, nó có thể quyết định range vượt cuối mà không phải đọc từng byte file. Tuy nhiên, với tài nguyên private cần **kiểm tra quyền** trước khi tiết lộ độ dài hoặc gửi data.

### 15.5. HTTP version không thay ý nghĩa `416`

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status | Status line `HTTP/1.1 416 ...` | Pseudo-header `:status` | Pseudo-header `:status` |
| Headers | Dòng header với cú pháp HTTP/1.1 | Header block HPACK | Header block QPACK |
| Response content | Framing HTTP/1.1, chunked khi thích hợp | DATA frames trên stream | DATA frames qua QUIC streams |
| `Range`, `Content-Range` | **Cùng ngữ nghĩa byte offsets** | Không đổi | Không đổi |
| `416` | Range không được phục vụ | Không đổi | Không đổi |

Kích thước một DATA frame hoặc chunk của HTTP/1.1 **không phải** một Range unit. Không dùng byte count của frames để suy ra `Content-Range` nếu chưa xác định selected representation.

### 15.6. Redirect và URL có chữ ký

API tải file có thể redirect tới object storage. Response cuối cùng mới quyết định `200`/`206`/`416`, total length và ETag. Không tự coi metadata từ response `302` là chắc chắn áp dụng cho download sau redirect. Signed URL cũng cần bảo vệ khỏi rò rỉ qua logs/referrers và không tự chuyển token sang origin khác.

## 16. Bảo mật `416` và chính sách kiểm tra phạm vi

### 16.1. Đừng tiết lộ kích thước file trước khi kiểm tra quyền

Một request:

```http
GET /v1/tenants/t-7/files/f-9/download HTTP/1.1
Host: api.example.test
Range: bytes=999999999999-

```

có thể khiến một server yếu trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */34722893

```

Con số 34.722.893 byte có thể tiết lộ metadata của tài liệu nhạy cảm. Hệ thống phải **xác thực và phân quyền theo object** trước khi phục vụ file hoặc tiết lộ chiều dài, ETag và những thông tin khác. Caller không được quyền có thể nhận `401`, `403` hoặc `404` theo chính sách, không tự động nhận `416` chỉ vì Range quá lớn.

### 16.2. Dùng ID và storage key server kiểm soát

**Mẫu sai:**

```java
// KHÔNG AN TOÀN: caller điều khiển tên đường dẫn được mở.
Path selected = fileRoot.resolve(
        request.getParameter("filename"));
```

Đừng kết hợp filename/path do caller cung cấp với một byte offset rồi đọc tùy ý trong filesystem. Phải:

1. Nhận **resource ID** hợp lệ theo route.
2. Xác thực principal và kiểm tra quyền tài nguyên/tenant.
3. Resolve ID tới **storage key được kiểm soát bởi server**.
4. Xác định selected representation, length và validator.
5. Chỉ sau đó kiểm tra Range và phục vụ byte trong object được phép.

Nếu tệp còn có thể thay đổi khi streaming, áp dụng snapshot/immutable object hoặc cách đọc nhất quán để tránh offset và ETag trở nên sai trong cùng response.

### 16.3. Multi-range flood và parser abuse

Những request Range rất dài, chồng lấn hoặc có hàng trăm segments có thể tạo chi phí CPU/I/O lớn. Nguy hiểm không chỉ nằm ở tổng byte sẽ trả mà còn ở:

- Thời gian parse/so sánh các khoảng.
- Số lần seek và đọc rời rạc từ object storage.
- Khả năng tạo MIME body với overhead rất lớn.
- Số concurrent streams/downloader đang truy cập cùng một object.
- Các phép tính số học có thể overflow hoặc underflow.

Biện pháp gồm giới hạn số range, độ dài header, tổng bytes served, I/O concurrency, rate limit và timeout. Server có thể bỏ qua Range, gộp ranges hoặc từ chối tập không hợp lý theo quy tắc. Không viết code sinh một `416` chuẩn nhưng vẫn cấp phát một `byte[]` bằng độ dài Range do caller khai.

### 16.4. Bảo vệ cả client tải xuống

Một response giả mạo hoặc sai:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-9223372036854775807/9223372036854775808

```

có thể khiến client đọc số vượt kiểu `long` hoặc thử cấp phát mảng rất lớn. Downloader phải giới hạn độ dài và số bytes nhận, parse số an toàn, xác minh offset và không tin metadata để cấp phát vô hạn.

Tương tự, `416` có `Content-Range: bytes */999999999999999999999` không nên làm client crash. **Kích thước do server công bố cũng là input không đáng tin đối với client**.

### 16.5. ETag không phải token cấp quyền

Biết một ETag mạnh không có nghĩa được xem file. `If-Range` và `If-None-Match` là cơ chế **validator**, không phải authentication. Một API private phải áp quyền cho GET, HEAD, conditional GET và range GET nhất quán.

### 16.6. Cache policy và dữ liệu riêng tư

`Content-Disposition: attachment` và `Range` không tự ngăn CDN/cache lưu dữ liệu. Với tài nguyên private, chọn `Cache-Control: private` hoặc `no-store` theo mức độ nhạy cảm và quy tắc caching. Không gắn `Cache-Control: public` cho một `416`/`206` chứa metadata riêng tư nếu chưa kiểm tra các hệ quả.

### 16.7. Lỗi transport không được biến thành `416` giả

Nếu TLS thất bại, HTTP stream reset hoặc kết nối ngắt trước final response, client có thể **không có status**. Không tự gán `416` hay `500` khi chưa nhận status line/response headers thích hợp. Khi tải tiếp, chỉ giữ các byte đã nhận và kiểm tra theo chính sách.

## 17. Ma trận chẩn đoán lỗi Range

| Hiện tượng | Khả năng cần xem | Hành động |
|---|---|---|
| `416` với `bytes */1000` khi client có 1000 byte | Có thể đã đủ byte, hoặc byte sai version/coding. | Kiểm tra strong validator, checksum, byte thực lưu. |
| `416` với `bytes */800` nhưng local có 1000 byte | File remote thay đổi/rút ngắn hoặc representation khác. | Không tự cắt file local; kiểm tra lại hoặc tải full. |
| `416` dù request `bytes=0-9,2000-3000` | Server có thể từ chối set bất thường hoặc xử lý sai trường hợp có một range thỏa. | Xem policy/server implementation, kiểm tra status/headers. |
| `200` khi client mong `416` | Server được phép bỏ qua Range, hoặc `If-Range` không khớp. | Coi response là full file, không append. |
| `304` thay vì `416` | Conditional GET đã được xét trước Range. | Kiểm tra `If-None-Match` và cached representation. |
| `412` thay vì `206` | Precondition failed. | Xem `If-Match` và validator. |
| `400` khi gửi `bytes=900-800` | Range sai cú pháp, parser từ chối malformed input. | Sửa cú pháp; đừng đồng nhất với range ngoài biên. |
| Unit `items` bị bỏ qua | Origin không hiểu range unit. | Dùng `bytes` hoặc protocol được hỗ trợ. |
| `bytes=-0` không trả byte | Suffix length bằng 0. | Sửa yêu cầu suffix. |
| `bytes=900-1200` bị trả `416` với file 1000 byte | Có thể là lỗi xử lý clamp hoặc một policy khác. | Kiểm tra khả năng kẹp cuối và log. |
| Tệp rỗng có `Content-Range: bytes 0-0/0` | Metadata tự mâu thuẫn. | Không dùng partial đó; sửa origin. |
| `416` không có `Content-Range` | Server không công bố total, có thể chưa biết chiều dài hoặc thiếu metadata. | Không tự đoán total từ Content-Length. |
| `416` có `Content-Length: 0` | Normal nếu error response không có body. | Tổng file phải xem `Content-Range` khi có. |
| `416` có body JSON | Server cung cấp mô tả lỗi. | Đọc JSON như error, không append vào file. |
| Header `Content-Range` sai định dạng | Server/proxy tạo field không hợp lệ. | Dùng parser chuẩn, từ chối tin offset. |
| Client không parse được số tổng rất lớn | Vượt giới hạn numeric type. | Xử lý an toàn, giới hạn, không crash. |
| File resume hỏng dù `206` có đúng body length | Khác ETag, coding hoặc file tạm đã hỏng. | Xác minh phiên bản, representation và digest. |
| `416` xuất hiện ở CDN nhưng origin không có log | Edge đã xử lý request. | Truy vết CDN/proxy và metadata cache. |
| Backend không có request nhưng client nhận lỗi | Có thể bị chặn tại WAF/ingress. | Xác định chặng phát response bằng log/request ID. |
| Không có HTTP status nào | Timeout, TLS, stream reset. | Điều tra transport, không đoán `416`. |

### 17.1. Quy trình debug theo thứ tự

1. Ghi nhận **HTTP method** và URI (trong môi trường an toàn).
2. Xác minh caller được phép xem object.
3. Xác định **selected representation** và cách content coding.
4. Ghi đúng giá trị `Range`, không chỉ mô tả “muốn tải phần còn lại”.
5. Kiểm tra các preconditions, đặc biệt `If-None-Match`/`If-Match`/`If-Range`.
6. Đọc **status cuối**, không suy từ `Accept-Ranges` hoặc mong đợi của client.
7. Nếu `416`, parse `Content-Range: bytes */N` nếu có, so sánh với total/variant.
8. Đối chiếu byte đã lưu, strong ETag, checksum và trạng thái file tạm.
9. Xác định response được tạo ở origin, CDN hay proxy.
10. Che credentials, signed URLs, file names riêng tư và byte content khỏi log chia sẻ.

### 17.2. Log minh họa

```text
requestId=req-816
method=GET
route=/v1/files/{id}/download
resourceId=f-42
requestedRange=bytes=1000-
selectedEncoding=identity
representationLength=1000
etagVersion=file-v7
responseStatus=416
responseContentRange=bytes */1000
responseSource=origin
```

Đây là **cấu trúc log do ứng dụng tự định nghĩa**, không phải một format bắt buộc của HTTP. Không ghi token, raw file body hoặc signed URL còn hạn. Nếu không có request ở origin, truy vấn log CDN/edge và tránh kết luận origin đã phát `416`.

## 18. Bài tập tình huống có đáp án

### Bài 1 — Vị trí cuối cùng của biểu diễn

Tệp có 1.000 byte. Byte cuối có offset bao nhiêu?

**Đáp án:** **999**. Byte offsets bắt đầu từ 0 nên phạm vi hợp lệ là 0–999.

### Bài 2 — Phạm vi ngay cuối file

Client gửi `Range: bytes=999-999` cho file 1.000 byte. Request có byte để đáp ứng không?

**Đáp án:** Có, đúng **một byte**. Server có thể trả `206` với `Content-Range: bytes 999-999/1000`.

### Bài 3 — Phạm vi bắt đầu tại total

Client gửi `Range: bytes=1000-` cho file 1.000 byte. Vì sao có thể nhận `416`?

**Đáp án:** Không tồn tại byte số 1000 của representation đó; nếu server từ chối Range không thỏa, `416` là phù hợp.

### Bài 4 — Phân biệt 1000 và 0

Response có `416`, `Content-Range: bytes */1000` và `Content-Length: 0`. Có mâu thuẫn không?

**Đáp án:** Không. **1000** là tổng byte của selected representation; **0** là số byte **response content** hiện tại.

### Bài 5 — `Content-Range` ở `416`

`bytes */2048` có nghĩa là server vừa gửi byte nào?

**Đáp án:** **Không công bố một đoạn byte đã gửi**. Nó nêu tổng chiều dài 2.048 byte của representation tại thời điểm xét request.

### Bài 6 — Range vượt cuối nhưng có giao

File 1.000 byte, client gửi `Range: bytes=900-1200`. Có thể đáp ứng byte nào?

**Đáp án:** Byte **900–999**, tổng **100 byte**, vì server có thể kẹp điểm cuối vào giới hạn file.

### Bài 7 — Phạm vi mở

File dài 1.000 byte, `Range: bytes=400-`. Đoạn hợp lệ có thể phục vụ là gì?

**Đáp án:** Byte **400–999**, tổng **600 byte**.

### Bài 8 — Suffix range

File dài 1.000 byte, `Range: bytes=-200`. Phạm vi thực là gì?

**Đáp án:** Byte **800–999**, gồm 200 byte cuối; không phải từ byte 200.

### Bài 9 — Suffix dài hơn file

File 1.000 byte, request `Range: bytes=-1200`. Có nhất thiết là `416`?

**Đáp án:** Không. Có thể phục vụ **toàn bộ 1.000 byte** vì suffix dài hơn representation, hoặc bỏ qua Range trả full `200`.

### Bài 10 — Suffix bằng 0

`Range: bytes=-0` có yêu cầu 0 byte đầu của file không?

**Đáp án:** Không. Đây là suffix-length bằng 0, **không tạo một khoảng có byte nào để đáp ứng**.

### Bài 11 — Hai khoảng, một khoảng thỏa

File 1.000 byte, `Range: bytes=0-9,2000-3000`. Cả tập có phải không thỏa chỉ vì khoảng thứ hai không thỏa?

**Đáp án:** Không. Khoảng **0–9** còn thỏa. Server có thể phục vụ phần phù hợp hoặc áp chính sách khác, nhưng không nên coi cả tập là không có byte nào một cách máy móc.

### Bài 12 — Hai khoảng đều ngoài cuối

File 1.000 byte, `Range: bytes=1200-1300,2000-3000`. Khi xét không có byte nào giao, status nào có thể phù hợp?

**Đáp án:** **`416 Range Not Satisfiable`**, thường kèm `Content-Range: bytes */1000` nếu server xử lý và từ chối tập.

### Bài 13 — Cú pháp đảo ngược

`Range: bytes=900-800` có phải một byte-range-spec hợp lệ nhưng ngoài file?

**Đáp án:** Không. `last` nhỏ hơn `first` nên **sai cú pháp**; không đồng nhất với `bytes=2000-3000` đúng cú pháp nhưng nằm ngoài giới hạn file.

### Bài 14 — Đơn vị Range lạ

Request gửi `Range: items=0-9` nhưng server chỉ hiểu `bytes`. Có nên trả `416` chỉ vì không hiểu `items`?

**Đáp án:** Không. Server phải **bỏ qua Range** với unit không hiểu, có thể phục vụ GET toàn phần nếu không có vấn đề khác.

### Bài 15 — Server bỏ qua Range

Client gửi `bytes=2000-` nhưng server trả `200 OK` và toàn file. Đây chắc chắn là lỗi HTTP?

**Đáp án:** Không. Server có thể **bỏ qua Range** theo ngữ nghĩa HTTP. Client phải xử lý response `200` như full representation, không append vào file tạm.

### Bài 16 — Tệp rỗng

File có 0 byte, request `Range: bytes=0-0`. Có thể trả `206` với `Content-Range: bytes 0-0/0` không?

**Đáp án:** Không. Biểu diễn rỗng không có byte số 0. Server có thể xử lý theo `416` hoặc bỏ qua Range và trả full `200` rỗng; cần phân biệt quy tắc satisfiable hình thức của suffix.

### Bài 17 — Client đã lưu đủ số byte

Client có 1.000 byte local, nhận `416` với `bytes */1000`. Có thể xác nhận chắc file đúng không?

**Đáp án:** Chưa. Cần so sánh **strong ETag/phiên bản, selected representation/content coding và integrity**; cùng số byte không chứng minh cùng dữ liệu.

### Bài 18 — File remote bị rút ngắn

Local có 1.000 byte, `416` cho biết total 800. Có được chỉ cắt 200 byte cuối và coi file hợp lệ?

**Đáp án:** Không. File có thể khác phiên bản hoặc cách mã hóa; phải kiểm tra lại validator và thường tải lại dữ liệu phù hợp.

### Bài 19 — `If-Range` không khớp

Client có 400 byte v7, gửi `Range: bytes=400-` + `If-Range: "v7"` nhưng server là v8. Kết quả hợp lý?

**Đáp án:** Server bỏ qua Range và có thể trả **`200` toàn biểu diễn v8**, để client thay file tạm, tránh ghép hai phiên bản.

### Bài 20 — Weak ETag

Server trả `ETag: W/"v7"`. Client có nên dùng `If-Range: W/"v7"` để resume byte-accurate không?

**Đáp án:** Không. `If-Range` với entity-tag cần **strong validator**, không dùng weak ETag để bảo đảm byte chính xác.

### Bài 21 — `If-None-Match` ưu tiên trước Range

GET có `Range` và `If-None-Match` khớp, server trả `304`. `304` có chứa byte còn thiếu không?

**Đáp án:** Không. `304` không mang content; các preconditions được xét trước Range.

### Bài 22 — Gzip và offset

Identity representation 1.000 byte, gzip representation 420 byte. `Range: bytes=500-` trên gzip có thể không thỏa dù identity vẫn có byte 500?

**Đáp án:** Có. Range tính trên **selected representation**, nên total gzip chỉ 420 byte. Không trộn các byte hai biến thể.

### Bài 23 — Java overflow

Server parse first position bằng `int` rồi nhận `999999999999999999999-`. Rủi ro nào?

**Đáp án:** Có thể overflow hoặc lỗi không được xử lý dẫn tới crash/seek sai. Cần parser số an toàn, giới hạn kích thước, không dùng giá trị caller để cấp phát vô hạn.

### Bài 24 — Range flood

Một client gửi hàng trăm khoảng một byte, chồng lấn phức tạp. Server có bắt buộc tạo một `206 multipart/byteranges` khổng lồ không?

**Đáp án:** Không. Server có thể áp giới hạn, bỏ qua/gộp/từ chối các range sets bất thường theo ngữ nghĩa HTTP và chính sách tài nguyên.

### Bài 25 — Multipart trong response

`206` trả `Content-Type: multipart/byteranges`. Có thể lưu nguyên toàn body như một file 20 byte khi yêu cầu hai khoảng 10 byte không?

**Đáp án:** Không. Body có MIME boundary, CRLF và part headers; cần parse `Content-Range` của từng part rồi ghi đúng offset.

### Bài 26 — Bảo mật metadata

Một caller không có quyền gửi Range rất lớn, server trả `416` với độ dài tệp bí mật. Sai ở đâu?

**Đáp án:** Server đã tiết lộ metadata trước authorization. Phải kiểm tra quyền theo object và áp chính sách che giấu khi cần.

### Bài 27 — CDN phát response

Client nhận `416` nhưng Spring controller không có log. Có thể do đâu?

**Đáp án:** CDN/edge/reverse proxy có thể phát response trước khi request đến origin. Cần truy vết từng chặng, không tự kết luận controller đã xử lý.

### Bài 28 — Mất kết nối trước final status

Client mất mạng khi chưa nhận đủ response headers. Có được khẳng định server trả `416` không?

**Đáp án:** Không. Có thể là **transport/TLS failure không có HTTP status**. Chỉ sử dụng byte đã xác minh và retry theo chính sách.

### Bài 29 — Body lỗi JSON

Server trả `416` với `Content-Type: application/problem+json` và JSON mô tả lỗi. Downloader có nên append JSON đó vào file `.part` không?

**Đáp án:** Không. Đây là **error response content**, không phải phần file được yêu cầu.

### Bài 30 — `Content-Length` của `416`

Server trả `Content-Range: bytes */4096` và `Content-Length: 0`. Hai field này có cùng ý nghĩa không?

**Đáp án:** Không. `4096` là tổng chiều dài representation, còn `0` là độ dài body của **response 416 hiện tại**.

## 19. Checklist kiểm tra phạm vi hợp lệ và xử lý `416`

| Câu hỏi | Kết quả mong muốn |
|---|---|
| Method có đúng GET cho cơ chế Range không? | Không dùng Range của GET làm giao thức upload. |
| Đã xác thực và phân quyền trước metadata? | Không lộ byte hoặc total size của object private. |
| Selected representation có được xác định? | Có media type, content coding và version nhất quán. |
| Đã phân biệt `start-end`, `start-` và `-suffix`? | Không nhầm `bytes=200-` với `bytes=-200`. |
| Đang đếm byte từ 0 và gồm cả hai đầu? | `0-99` = 100 byte; byte cuối là `N-1`. |
| Có kiểm tra `last >= first`? | Malformed syntax không bị nhầm với range không thỏa. |
| Có xử lý `first >= N`? | Không truy cập byte ngoài representation. |
| Có kẹp `last` khi vượt `N-1`? | `900-1200` với N=1000 có thể phục vụ `900-999`. |
| Có xử lý suffix dài hơn file? | Có thể phục vụ toàn file thay vì tự tạo `416`. |
| Có xử lý suffix 0 và file rỗng? | Không tạo range có byte giả. |
| Có xử lý multi-range theo tập, không chỉ một khoảng? | Một khoảng thỏa có thể đủ cho request; giới hạn range flood. |
| Có bỏ qua Range unit không hiểu? | Không coi unit lạ là bytes hoặc phát `416` máy móc. |
| Có bảo vệ overflow/big numbers? | Parser và phép tính an toàn, không cấp phát vô hạn. |
| Có xét HTTP preconditions trước Range? | `304`/`412` có thể đến trước bước đánh giá Range. |
| `If-Range` có strong validator hợp lệ? | Khi không khớp, phục vụ full `200` theo ngữ nghĩa. |
| Có hiểu `416` không phải luôn bắt buộc? | Server có thể bỏ qua Range và trả `200`. |
| `416` có `Content-Range: bytes */N` khi biết tổng? | Có, giúp client kiểm tra offset và chiều dài. |
| `Content-Length` được hiểu là response length? | Không lấy `Content-Length: 0` làm total của file. |
| Single-range `206` có metadata đúng? | `Content-Range: bytes first-last/total` và đúng byte content. |
| Multipart `206` có format đúng? | `multipart/byteranges` với `Content-Range` ở từng part. |
| Client có phân biệt status trước khi ghi file? | `200` thay file, `206` ghép kiểm tra, `416` xác minh. |
| Có kiểm tra ETag, coding và checksum khi resume? | Không ghép hai selected representations khác nhau. |
| Cache/CDN có biết chính sách riêng tư? | Không leak file/size, không combine khác validator. |
| Đã test Spring/container/proxy thật? | Có tests với 200/206/304/412/416, suffix, empty, huge numbers. |
| Có quan sát được lỗi transport? | Không suy status nếu response chưa được nhận. |

## Ghi nhớ

**`416 Range Not Satisfiable` là kết quả khi Range không được đáp ứng**, thường vì tập byte ranges không có đoạn nào giao với selected representation hoặc bị từ chối vì các ranges bất thường. Với representation dài **`N`** byte, byte cuối là **`N-1`**; yêu cầu `bytes=N-` không còn byte để phục vụ. Một `416` có thể kèm **`Content-Range: bytes */N`**, còn `Content-Length` nếu có chỉ nói độ dài **response lỗi hiện tại**.

Đừng nhầm **range sai cú pháp** với **range hợp lệ nhưng không thỏa**, hoặc coi `416` là kết quả bắt buộc của mọi request ngoài giới hạn. Server có thể bỏ qua Range và trả **`200`**; preconditions có thể dẫn tới **`304`/`412`**; `If-Range` không khớp có thể yêu cầu trả toàn biểu diễn. Với nhiều ranges, phải xem **cả tập**, không kết luận từ một khoảng đơn lẻ.

Với downloader, **`416` không tự chứng minh file đã tải xong**. Phải đối chiếu total length, strong validator, selected representation, content coding, số byte đã ghi và integrity trước khi commit file. Ở backend, sử dụng parser an toàn, giới hạn range flood, kiểm tra quyền trước metadata và đảm bảo `206`/`416` đi kèm headers/body đúng ngữ nghĩa.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: Range Requests, `Content-Range`, `If-Range`, `206` và `416`); RFC 9111 (*HTTP Caching*: partial responses, cache validation và combining stored responses); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart*); RFC 9457 (*Problem Details for HTTP APIs*). RFC 7233 là tài liệu lịch sử về range requests, nay được thay thế trong khung ngữ nghĩa HTTP của RFC 9110. Với Spring MVC, `curl`, Java `HttpClient` và CDN, cần đối chiếu trên **đúng phiên bản triển khai và selected representation thực tế**.




