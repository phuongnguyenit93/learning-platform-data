# 206 Partial Content, Content-Range và Accept-Ranges

Một trình tải xuống lưu được 400 byte đầu của tài nguyên dài 1.000 byte rồi mất mạng. Khi kết nối trở lại, nó gửi `Range: bytes=400-` và muốn nhận **đúng phần còn thiếu**. Nếu server thực sự đáp ứng, response thường mang status **`206 Partial Content`**; trường **`Content-Range`** xác nhận byte đầu, byte cuối và tổng độ dài của **selected representation**. Trường **`Accept-Ranges`** giúp server quảng bá rằng nó có hỗ trợ range units, nhưng **không phải cam kết mọi request Range đều được trả `206`**.

Ba khái niệm này có quan hệ chặt chẽ, nhưng phục vụ ba câu hỏi khác nhau:

- **`206 Partial Content`:** “Server đang gửi **một phần** của biểu diễn, theo một yêu cầu phạm vi đã được xử lý.”
- **`Content-Range`:** “Phần đang gửi nằm ở **những vị trí nào** trong biểu diễn nào, và tổng độ dài bao nhiêu nếu biết?”
- **`Accept-Ranges`:** “Server **quảng bá khả năng hỗ trợ** những đơn vị range nào cho tài nguyên này?”

Bài học thuộc chương **Tệp và phạm vi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Module nhằm hiểu đầy đủ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, đồng thời thực hành phân tích cache, redirect, content negotiation và lỗi truyền tải. Ở đây, chúng ta tập trung vào **cách đọc và phát sinh phản hồi tải một phần**, kiểm tra số byte, tính nhất quán giữa client–CDN–origin và lỗi khi tải tiếp.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa chính xác của response `206`, so sánh với `200`, `304`, `412` và `416`.
- Kiểm tra cú pháp `Content-Range: bytes first-last/total` và `Content-Range: bytes */total`, tính độ dài bằng số học byte 0-based.
- Hiểu khi nào `Accept-Ranges: bytes`, `none` hoặc sự **vắng mặt** của trường có ý nghĩa.
- Phân tích `206` đơn phạm vi và `206` nhiều phạm vi `multipart/byteranges` mà không ghép nhầm boundary vào dữ liệu tệp.
- Áp dụng ETag mạnh, `If-Range`, `Content-Encoding`, `Vary` và chính sách cache để tải tiếp an toàn.
- Thực hành bằng `curl`, Java `HttpClient` và Spring Boot, bao gồm cách test trường hợp khó.
- Phát hiện response sai, range abuse và nguy cơ lộ dữ liệu khi chỉ trả một phần tệp.

## 1. Đặt `206`, `Content-Range` và `Accept-Ranges` đúng vị trí

### 1.1. Một lượt request–response có đủ ba thành phần

**Client yêu cầu 100 byte đầu:**

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99

```

**Server trả một phần:**

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-99/1000
Content-Length: 100
ETag: "file-v7"

[đúng 100 byte của biểu diễn, không hiển thị ở đây]
```

Dòng content trong ngoặc vuông là **chú thích**, không phải 100 byte thật. Khi truyền HTTP/1.1, các dòng header dùng CRLF; `Content-Length: 100` phải khớp đúng 100 byte content gửi trên wire nếu trường đó được sử dụng.

| Trường/status | Cấp độ | Ai gửi? | Trả lời câu hỏi |
|---|---|---|---|
| `Range: bytes=0-99` | Request header | Client | Muốn nhận đoạn byte nào? |
| **`206 Partial Content`** | Response status | Server hoặc intermediary tạo response | Response này đã đáp ứng một phần biểu diễn? |
| **`Content-Range: bytes 0-99/1000`** | Response header | Server | Đã trả phần nào, biểu diễn dài bao nhiêu? |
| **`Accept-Ranges: bytes`** | Response header | Server | Đơn vị phạm vi nào được quảng bá là hỗ trợ? |
| `Content-Length: 100` | Response header | Server | Nội dung **response hiện tại** có bao nhiêu byte? |
| `ETag: "file-v7"` | Response header | Server | Validator cho representation được chọn. |

**Phân biệt quan trọng:** `Content-Range` không thay `Content-Length`; `Accept-Ranges` không thay `Content-Range`; và **không thể suy `206` chỉ từ việc thấy `Accept-Ranges: bytes`**.

### 1.2. Sơ đồ xử lý

```mermaid
flowchart TD
    A["GET /files/f-42 + Range: bytes=..."] --> B["Xác thực, kiểm tra quyền và chọn representation"]
    B --> C["Đánh giá conditional request trước Range"]
    C --> D{"GET nếu bỏ Range sẽ là 200?"}
    D -- "Không" --> E["304, 412, 401, 403, 404... theo điều kiện"]
    D -- "Có" --> F{"If-Range có và còn khớp?"}
    F -- "Không khớp" --> G["200: toàn representation"]
    F -- "Không có / khớp" --> H{"Server xử lý Range?"}
    H -- "Bỏ qua" --> G
    H -- "Có byte thỏa mãn" --> I["206 + Content-Range + đúng byte"]
    H -- "Không thỏa mãn / từ chối" --> J["416 theo quy tắc"]
```

Sơ đồ minh họa **ngữ nghĩa**, không phải một thuật toán bắt buộc mọi server phải thực hiện đúng từng lệnh. Server có thể quyết định bỏ qua `Range`; CDN có thể thực hiện xử lý byte ranges thay origin. Điều quan trọng là **response cuối phải nhất quán với nội dung thực gửi**.

### 1.3. Byte offsets đếm từ 0 và gồm hai đầu

Một biểu diễn có `N = 1.000` byte có vị trí hợp lệ **0 đến 999**. Range `bytes=0-99` có độ dài:

\[
99 - 0 + 1 = 100\ \text{byte}.
\]

Tương tự, `bytes=400-999` gồm **600 byte**. Không đánh số từ 1, không dùng độ dài chuỗi Unicode hoặc tên file để tính offset. Byte ranges tác động đến **byte của selected representation**, không phải số dòng PDF, số ký tự CSV hoặc số khung hình video.

## 2. `206 Partial Content` chính xác có nghĩa gì?

`206` là **status thành công** thuộc nhóm 2xx, nhưng nó không nói “đã tải xong toàn bộ file”. Nó nói server đang hoàn thành yêu cầu **bằng cách gửi một hoặc nhiều phần của selected representation**, theo ngữ nghĩa range.

### 2.1. Trường hợp một phạm vi duy nhất

Giả sử representation là đúng 16 byte ASCII:

```text
Offset:  0000000000111111
         0123456789012345
Bytes:   0123456789ABCDEF
```

Client yêu cầu:

```http
GET /examples/sixteen.txt HTTP/1.1
Host: api.example.test
Range: bytes=5-9

```

Server có thể trả **một response đầy đủ, đối chiếu được byte**:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=us-ascii
Content-Range: bytes 5-9/16
Content-Length: 5
Accept-Ranges: bytes

56789
```

Ở ví dụ này, body `56789` thật sự có **5 byte ASCII**. `Content-Range` ghi **vị trí 5–9** trong representation dài 16 byte; `Content-Length` ghi 5 byte của **response hiện tại**.

Nếu server gửi `Content-Range: bytes 5-9/16` mà body lại chứa `456789` (6 byte), response đã **mâu thuẫn** về dữ liệu; một downloader không được lặng lẽ ghép vào file tạm.

### 2.2. Tại sao `206` không được hiểu đơn giản là “HTTP OK”?

Một client có thể kiểm tra `response.ok` trong browser hoặc `200 <= status < 300` rồi ghi body ra tệp. Cách đó chưa đủ:

- `206` chứa **một phần**, không phải file hoàn chỉnh.
- `206` có thể là **multipart/byteranges**, bao gồm MIME boundary và part headers.
- `Content-Length` của `206` thường **khác** tổng độ dài tài nguyên.
- Một byte range phải được đặt vào **đúng offset**; append sai chỗ tạo file hỏng.

**Client tải tệp cần nhánh xử lý `206` riêng**, ngay cả khi nhiều HTTP libraries coi nó là “request thành công”.

### 2.3. `206` với `Content-Type` và `Content-Disposition`

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
Content-Range: bytes 4096-8191/12288
Content-Length: 4096

[4096 byte PDF của representation, không hiển thị]
```

Hai trường đầu vẫn mang ngữ nghĩa bình thường:

- `Content-Type: application/pdf` mô tả media type của selected representation.
- `Content-Disposition: attachment; filename="report.pdf"` gợi ý tên và cách client xử lý khi lưu.
- `Content-Range` mô tả **phạm vi byte**.

Filename không phải ETag hoặc ID phiên bản: không được ghép hai đoạn từ hai file khác nhau chỉ vì cùng có tên `report.pdf`.

### 2.4. Header metadata của `206` và representation

Một `206` có thể mang những trường như `Date`, `Cache-Control`, `ETag`, `Expires`, `Content-Location` hoặc `Vary` nếu cần theo quy tắc HTTP. Các trường này hỗ trợ cache và xác định **biểu diễn được chọn**, không chỉ làm đẹp response.

Ví dụ:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-511/2048
Content-Length: 512
ETag: "sha256-version-a"
Cache-Control: private, max-age=60
Vary: Accept-Encoding

[512 byte thực tế]
```

Đây là **minh họa logic** chưa chứa 512 byte thật. Nếu response thay đổi theo `Accept-Encoding`, `Vary` và ETag phải nhất quán với biến thể đã chọn. Không lấy một validator tùy tiện từ tên tệp hoặc database row mà bỏ qua việc representation bytes có thể khác nhau.

## 3. `Content-Range`: đọc đúng cú pháp và phép tính

`Content-Range` được dùng để nói **phần nào của một representation** đang được gửi, hoặc **tổng độ dài** khi Range không thể thỏa mãn.

### 3.1. Cú pháp byte-range ở response `206`

Với byte range đơn, dạng thường thấy:

```http
Content-Range: bytes 100-199/1000
```

Phân tích:

| Phần | Ý nghĩa |
|---|---|
| `bytes` | Range unit. |
| Khoảng trắng sau `bytes` | Thuộc cú pháp `Content-Range`. |
| `100` | Vị trí byte đầu **tính từ 0**. |
| `199` | Vị trí byte cuối **bao gồm**. |
| `/1000` | Tổng độ dài của selected representation là 1.000 byte. |

Không nhầm với cú pháp **request**:

```text
Range: bytes=100-199
Content-Range: bytes 100-199/1000
```

**Request** có dấu `=` sau `bytes`; **response `Content-Range`** sử dụng dấu cách và `/total`.

### 3.2. Điều kiện hợp lệ của phạm vi đã phục vụ

Với tổng độ dài biết trước và lớn hơn 0, một `Content-Range: bytes first-last/total` cần có:

\[
0 \leq \text{first} \leq \text{last} < \text{total}.
\]

Độ dài phần byte:

\[
\text{bodyBytes}=\text{last}-\text{first}+1
\]

cho **một range đơn giản không có MIME multipart overhead** và không bị một content coding khác làm nhầm lẫn khái niệm byte representation.

| `Content-Range` | Hợp lệ về giới hạn với total đã khai? | Độ dài phần |
|---|---|---:|
| `bytes 0-0/1000` | Có | 1 |
| `bytes 0-99/1000` | Có | 100 |
| `bytes 950-999/1000` | Có | 50 |
| `bytes 0-999/1000` | Có | 1.000 |
| `bytes 0-1000/1000` | **Không**: last không nhỏ hơn total. | — |
| `bytes 200-199/1000` | **Không**: last nhỏ hơn first. | — |
| `bytes 0-0/0` | **Không**: representation rỗng không có byte số 0. | — |

**Một response `206` không tự trở nên hợp lệ chỉ vì header parse được**. Client còn phải so sánh phạm vi với `Range` mình đã yêu cầu, byte count, validator và cách content coding thực tế.

### 3.3. Khi tổng độ dài chưa biết: `*`

Cú pháp `Content-Range` cho phép phần complete length là dấu `*` khi chưa biết tổng độ dài:

```http
Content-Range: bytes 100-199/*
```

Điều đó nói “đang trả byte 100 đến 199, **chưa công bố tổng độ dài**”. Nó **không** nói tổng độ dài bằng 0 hay “vô hạn”. Với downloader muốn xác minh hoàn tất toàn file, chưa có tổng độ dài thì không thể chỉ dùng header này để kết luận đã đủ dữ liệu.

Trong các API download file ổn định, việc biết tổng độ dài thường hữu ích cho resume, kiểm tra `416` và UI tiến độ; nên cung cấp nếu server có dữ liệu chính xác.

### 3.4. `Content-Range` trên `416` dùng dạng dấu sao trước dấu gạch

Nếu tài nguyên dài 1.000 byte nhưng request:

```http
Range: bytes=2000-2999
```

không thể được đáp ứng, response có thể có:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

**`bytes */1000` không mô tả một đoạn byte**, mà thông báo độ dài hiện tại của representation. Phải phân biệt với:

- `bytes 0-99/1000`: một **phạm vi đã phục vụ**;
- `bytes */1000`: **không có phạm vi nào được phục vụ**, công bố tổng độ dài.

Đừng lấy `Content-Range` của `416` rồi cố parse `first-last`; phần trước `/` là `*` chứ không phải một cặp chỉ số.

### 3.5. Không được lấy `Content-Length` thay cho total

Ví dụ:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 200-299/1000
Content-Length: 100

[100 byte thực tế]
```

**100** là byte của **response hiện tại**, còn **1.000** là total length của selected representation. Khi server trả nhiều range bằng `multipart/byteranges`, `Content-Length` có thể lớn hơn tổng byte hữu ích vì thêm boundary, CRLF và part headers.

### 3.6. Những sai lệch không thể bỏ qua

| Header hoặc body | Vấn đề |
|---|---|
| `206` một range nhưng không có `Content-Range` | Không đáp ứng đúng yêu cầu metadata của một range đơn trong `206`. |
| `Content-Range: bytes 100-199/150` | `last` vượt total. |
| `Content-Range: bytes 100-99/1000` | Range đảo ngược. |
| `Content-Range: bytes 0-99/1000`, body 80 byte | Body không khớp phạm vi đã công bố nếu đã nhận hết response. |
| `Content-Range: bytes 0-99/1000`, body có 100 byte nhưng sai phiên bản | Byte count đúng vẫn có thể **hỏng dữ liệu**. |
| `Content-Range` bị gắn ở cấp ngoài của response `multipart/byteranges` | Không đúng vị trí cho đa phạm vi; mỗi part cần phạm vi riêng. |

Một parser HTTP và byte-range client cần có kiểm tra về **số lớn, overflow, giới hạn first/last/total và cú pháp chính xác**. Đừng dùng `parseInt` mà không giới hạn hoặc `split("-")` đơn giản để đọc dữ liệu từ Internet.

## 4. `Accept-Ranges`: khả năng được quảng bá, không phải cam kết

`Accept-Ranges` là một **response field** mà server dùng để thông báo hỗ trợ range units cho tài nguyên đích.

### 4.1. `Accept-Ranges: bytes`

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000
Accept-Ranges: bytes
ETag: "file-v7"

[1000 byte thực tế]
```

Server cho biết nó hỗ trợ **bytes range unit** đối với resource này. Client có thể quyết định lần sau thử `Range: bytes=...`.

Tuy nhiên, khi Range thật sự được gửi, kết quả có thể là:

- **`206`** nếu range được xử lý và có byte phù hợp;
- **`200`** nếu server bỏ qua Range hoặc validator `If-Range` không khớp;
- **`416`** nếu tập phạm vi không thỏa mãn hoặc bị từ chối theo quy tắc;
- **`304`/`412`/`401`/`403`/`404`** nếu preconditions, authentication hoặc tài nguyên đưa tới kết quả khác.

**Không viết downloader kiểu “nhìn thấy `Accept-Ranges: bytes` thì luôn append body response tiếp theo”.**

### 4.2. `Accept-Ranges: none`

```http
Accept-Ranges: none
```

Giá trị này thể hiện server **không hỗ trợ range requests** cho target resource ở thời điểm công bố. Client nên dự kiến tải toàn bộ representation hoặc chọn một cơ chế khác. Tên unit `none` không phải một kiểu Range có thể request như `Range: none=...`.

### 4.3. Không có `Accept-Ranges`

Nếu response **không có** `Accept-Ranges`, không thể suy ra chắc chắn server có hay không có range support. Client có thể thử GET có `Range` khi phù hợp, rồi xem **status và Content-Range thực tế**.

Một số origin/CDN hỗ trợ `206` mà không quảng bá trước; các origin khác quảng bá `bytes` nhưng endpoint cụ thể hoặc trạng thái tài nguyên lại không đáp ứng. Hành vi thực tế phụ thuộc route, representation, framework và chính sách.

### 4.4. Có thể xuất hiện trong `HEAD` hoặc `200`

Ví dụ một request để kiểm tra metadata:

```http
HEAD /v1/files/f-42/download HTTP/1.1
Host: api.example.test

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 1048576
Accept-Ranges: bytes
ETag: "file-v7"

```

Response HEAD **không mang content**. `Content-Length` nếu có phải phản ánh chiều dài mà một GET tương ứng sẽ gửi, theo quy tắc HEAD; nó không báo rằng server đã gửi 1 MiB qua HEAD. `Accept-Ranges` giúp client quyết định có thử byte-range GET sau đó hay không.

### 4.5. Trường này không phản ánh authorization

Một endpoint có `Accept-Ranges: bytes` vẫn phải kiểm tra quyền khi một client gửi GET Range. Khả năng hỗ trợ byte ranges **không** cấp quyền xem 100 byte đầu của file private. Đôi khi chỉ metadata độ dài tệp đã nhạy cảm; ứng dụng cần cân nhắc phản hồi `HEAD`/`416` cho caller chưa được phép.

## 5. Ba status hay gặp cạnh `206`: `200`, `416` và `304`

### 5.1. Server bỏ qua Range: trả `200 OK`

Client gửi:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=400-

```

Server vẫn có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000

[1000 byte của toàn representation]
```

`200` không tự động là lỗi giao thức: `Range` là yêu cầu mà server **được phép bỏ qua** theo HTTP semantics. Client đang có 400 byte đầu **không được nối** toàn bộ 1.000 byte mới vào file cũ. Nó phải xử lý `200` như nhận **representation đầy đủ**, thay thế/khởi tạo lại dữ liệu tạm.

### 5.2. Không có range phù hợp: `416 Range Not Satisfiable`

Request:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=2000-2999

```

Nếu representation dài 1.000 byte, server có thể trả:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */1000
Content-Length: 0

```

`416` không chứng minh client đã tải đủ file. Nó có thể có nghĩa offset của client **vượt khỏi kích thước hiện tại** vì file bị thay đổi hoặc metadata local sai. Đừng đánh đồng `416` với “download complete” mà không kiểm tra validator, byte đã lưu và checksum.

### 5.3. Điều kiện cache dẫn tới `304 Not Modified`

Client có thể gửi:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
If-None-Match: "file-v7"
Range: bytes=400-

```

Nếu điều kiện `If-None-Match` khớp và các điều kiện HTTP khác dẫn tới `304`, server trả **`304 Not Modified`**, **không mang content**. Các preconditions bình thường được xét **trước** việc áp dụng Range. Vì vậy không thể suy ra một request có `Range` chắc chắn chỉ nhận `206` hoặc `416`.

`If-None-Match` dùng để kiểm tra tính mới của representation; nó **không phải** thay thế trực tiếp cho `If-Range` trong thuật toán lấy các byte còn thiếu.

### 5.4. `412 Precondition Failed` vẫn có thể xuất hiện

Một request có `If-Match` không khớp có thể trả `412` trước khi xét `Range`. Đừng ghi body lỗi `412` vào file tải như thể nó là phần byte tiếp theo; cũng đừng thiết kế client chỉ kiểm tra `status < 500`.

### 5.5. Bảng quyết định phía client

| Final status | Ngữ nghĩa chủ yếu | Hành động với file tạm |
|---|---|---|
| **`206 Partial Content`** | Một/một số byte ranges đã được gửi. | Parse `Content-Range`, coding, validator, byte count; ghi **đúng offset**. |
| **`200 OK`** | Full selected representation. | Tải mới/ghi đè, **không append mù quáng**. |
| **`416 Range Not Satisfiable`** | Request Range không được đáp ứng. | Đối chiếu size, validator và dữ liệu đã có. |
| **`304 Not Modified`** | Cache validator phù hợp; không có content. | Không append; xử lý cache/metadata. |
| **`412 Precondition Failed`** | Một điều kiện HTTP thất bại. | Kiểm tra lại representation/preconditions. |
| **`401`/`403`/`404`** | Auth, quyền hoặc tài nguyên. | Không ghi body lỗi vào file. |
| **Không có final response** | Timeout, TLS hoặc stream reset. | Chỉ giữ phần byte **đã xác minh**; không tự bịa status. |

## 6. Các dạng `Range` và `Content-Range` thường gặp

### 6.1. Một khoảng xác định

```http
Range: bytes=250-499
```

Với total = 1.000, response `206` đơn phạm vi có thể:

```http
Content-Range: bytes 250-499/1000
Content-Length: 250
```

**250 byte**, do `499 − 250 + 1 = 250`.

### 6.2. Từ vị trí cho trước đến cuối

```http
Range: bytes=400-
```

Với 1.000 byte, server có thể trả:

```http
Content-Range: bytes 400-999/1000
Content-Length: 600
```

Phù hợp khi client thực sự đã lưu **400 byte đầu**, byte hợp lệ kế tiếp nằm tại offset 400.

### 6.3. Lấy những byte cuối

```http
Range: bytes=-200
```

Với representation 1.000 byte:

```http
Content-Range: bytes 800-999/1000
Content-Length: 200
```

**`bytes=-200`** nghĩa là “200 byte cuối”, **không phải** “từ byte 200”.

### 6.4. Range đi quá cuối: được kẹp vào biên

Client yêu cầu:

```http
Range: bytes=900-1200
```

Nếu representation có 1.000 byte, server có thể trả:

```http
Content-Range: bytes 900-999/1000
Content-Length: 100
```

Server không bắt buộc phát thêm byte giả tới offset 1200. Client cần tin **phạm vi thực sự được server công bố**, sau khi xác minh nó hợp lệ.

### 6.5. Suffix dài hơn file

Với tài nguyên 150 byte, `Range: bytes=-200` vẫn có thể có phần thỏa mãn: **toàn bộ 150 byte**, chẳng hạn:

```http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-149/150
Content-Length: 150

[150 byte thực tế]
```

Không phải mọi suffix lớn hơn file đều dẫn tới `416`.

### 6.6. Empty file và offset quá lớn

Representation dài 0 byte **không có byte số 0**. Request `Range: bytes=0-0` không thể trả một byte hợp lệ; server có thể trả `416` với `Content-Range: bytes */0`, hoặc bỏ qua Range và trả full `200` rỗng.

Với offset khổng lồ, ví dụ:

```http
Range: bytes=999999999999999999999999999-
```

server phải parse an toàn, tránh overflow hoặc cấp phát khổng lồ. Một response `416` không được tạo ra bằng các phép tính đã tràn số.

### 6.7. Range sai cú pháp không phải lúc nào cũng là `416`

`Range: bytes=200-100` có end nhỏ hơn start; các request bất thường khác có thể sai cú pháp hoặc không được hỗ trợ. Hành vi phụ thuộc quy tắc và parser: server có thể **bỏ qua Range**, từ chối request malformed, hoặc dùng `416` khi phù hợp. **Không dùng một status duy nhất cho mọi chuỗi Range hỏng** nếu chưa xét nguyên nhân.

## 7. `206` nhiều đoạn: `multipart/byteranges`

Một client muốn hai đoạn không liên tiếp:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=0-9,100-109

```

Server có thể trả một `206` chứa nhiều MIME parts:

```text
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=RangeBoundary42
ETag: "file-v7"

--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 0-9/1000

[10 byte của offset 0..9]
--RangeBoundary42
Content-Type: application/octet-stream
Content-Range: bytes 100-109/1000

[10 byte của offset 100..109]
--RangeBoundary42--
```

Đây là **mô tả cấu trúc**, chưa phải HTTP byte stream hoàn chỉnh: các ký hiệu trong ngoặc là chú thích, phần header/body được lược framing, còn multipart thực trên wire dùng CRLF đúng MIME.

### 7.1. `Content-Range` thuộc **từng part**, không phải response cấp ngoài

Trong `multipart/byteranges`:

- `Content-Type` **cấp ngoài** là `multipart/byteranges; boundary=...`.
- Mỗi part cần thông tin `Content-Range` **của đoạn đó**.
- Các part có thể mang `Content-Type` phản ánh media type của selected representation.
- **Không** phát một `Content-Range` cấp response ngoài để mô tả toàn body nhiều đoạn.
- Nếu có `Content-Length` cấp response, nó tính **tất cả byte MIME boundary + part headers + CRLF + dữ liệu**, không phải chỉ 10 + 10 = 20.

Đây là lỗi phổ biến: client nhìn thấy `206` và coi **toàn multipart body** như 20 byte raw file. Kết quả sẽ chứa cả các chuỗi `--RangeBoundary42` hoặc `Content-Range` trong file lưu.

### 7.2. Khác `multipart/form-data` của upload

| `multipart/byteranges` | `multipart/form-data` |
|---|---|
| Thường là **response** khi GET nhiều range. | Thường là **request** khi upload form/tệp. |
| Part dùng `Content-Range` để định vị đoạn trong representation. | Part dùng `Content-Disposition: form-data; name="..."` để định danh field. |
| Byte của các part thuộc **một selected representation**. | Part có thể là text field, JSON metadata hoặc nhiều file. |
| Không cần form field `name="file"`. | Có thể có `filename` do caller khai ở file part. |
| Mục tiêu là đọc/ghép đúng byte offsets. | Mục tiêu là bind field và file theo contract. |

Một multipart body có boundary **không mặc nhiên là upload**; phải đọc media type `multipart/byteranges` hay `multipart/form-data`.

### 7.3. Server có thể gộp nhiều khoảng

Các khoảng chồng lấn hoặc gần nhau có thể được server gộp để giảm overhead. Tùy request và quyết định của server, nhiều range được yêu cầu có thể dẫn tới một phần được phục vụ hoặc response đầy đủ `200`. Client không được mặc định số lượng part hoặc thứ tự các part luôn trùng số lượng/thứ tự các khoảng đã nêu trong `Range`.

**Parser phải đọc `Content-Range` thực tế từng part**, kiểm tra từng byte interval và đặt nó ở vị trí thích hợp. Nếu triển khai chỉ hỗ trợ single-range, nên công bố và kiểm thử hành vi rõ ràng khi client yêu cầu multi-range.

### 7.4. Abuse bằng hàng trăm khoảng nhỏ

Nhiều range nhỏ có thể làm tăng:

1. Số lần đọc ngẫu nhiên từ storage.
2. Tổng byte của MIME headers và boundary.
3. CPU dùng cho parsing/assembly.
4. Khả năng cache miss và xử lý phức tạp ở CDN.

Server có quyền áp chính sách số lượng, khoảng cách, độ chồng lấn, giới hạn byte và quyết định bỏ qua/không đáp ứng các range bất thường. Range **không** phải cách tránh quota hay phân quyền cho file.

## 8. `If-Range` và ETag: giữ nguyên phiên bản byte

Một `206` chỉ hữu ích để tải tiếp khi những byte đang có **cùng phiên bản** với những byte sắp nhận.

### 8.1. Nếu file thay đổi giữa hai lần tải

Giả sử client có byte 0–399 của phiên bản **v7**. Origin sau đó thay nội dung bằng **v8**. Nếu client yêu cầu đơn giản `Range: bytes=400-` và ghép phần của v8, tệp cuối có thể không tương ứng với **bất kỳ phiên bản hợp lệ nào**.

`If-Range` giúp diễn tả:

> Nếu biểu diễn vẫn khớp validator cũ thì phục vụ phần thiếu. Nếu không còn khớp, **trả full representation** để client thay lại.

### 8.2. Ví dụ có strong ETag

Lần đầu server trả ETag mạnh:

```http
HTTP/1.1 200 OK
ETag: "file-v7"
Content-Type: application/octet-stream
Content-Length: 1000

[byte file; kết nối bị ngắt sau khi client lưu đủ 400 byte đầu]
```

Client tiếp tục:

```http
GET /files/example.bin HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"

```

Nếu selected representation vẫn đúng v7:

```http
HTTP/1.1 206 Partial Content
ETag: "file-v7"
Content-Range: bytes 400-999/1000
Content-Length: 600

[600 byte còn lại của v7]
```

Nếu biểu diễn đã thay đổi thành v8, server có thể gửi full:

```http
HTTP/1.1 200 OK
ETag: "file-v8"
Content-Length: 1000

[1000 byte đầy đủ của v8]
```

Client **phải thay thế file tạm** khi nhận full `200`, không nối 1.000 byte v8 vào 400 byte v7.

### 8.3. Weak ETag không phù hợp cho `If-Range`

Hai giá trị ví dụ khác nhau:

```text
ETag: "file-v7"    # Strong
ETag: W/"file-v7"  # Weak
```

Các bình luận `#` ở trên chỉ để minh họa; trong HTTP response thực không gửi hai `ETag` cạnh nhau như hai giá trị mâu thuẫn.

Một client **không được tạo `If-Range` từ weak entity-tag** `W/"..."`. So sánh cho `If-Range` với ETag cần **strong comparison**, vì mục tiêu là bảo đảm byte còn thiếu thuộc đúng representation có byte đã lưu. Weak validator có thể đại diện cho “tương đương về ngữ nghĩa”, **không đủ** để ghép byte chính xác.

### 8.4. HTTP-date trong `If-Range`

`If-Range` có thể mang HTTP-date nếu client không có ETag và date đó là **strong validator theo quy tắc**. Nhưng timestamp giây, cập nhật nhanh hoặc cách sinh `Last-Modified` có thể khiến date không đủ mạnh.

Khi có thể, ưu tiên **strong ETag gắn với byte của selected representation**. Không xem một giá trị `Last-Modified` tùy ý là bằng chứng byte hoàn toàn giống nhau.

### 8.5. Thứ tự preconditions trước Range

`If-Match`/`If-None-Match` và các điều kiện HTTP có thứ tự đánh giá riêng. Range chỉ có ý nghĩa khi request GET **nếu không có Range** sẽ dẫn đến `200`. Do đó `304` hoặc `412` có thể xuất hiện **trước khi server xem xét Range**. `If-Range` không phải cách bỏ qua các điều kiện xác thực, quyền hoặc validator khác.

## 9. Content coding: byte của representation nào?

### 9.1. Byte ranges áp dụng cho **selected representation**

Một tài nguyên có thể được chọn theo:

- `Accept: application/pdf` hoặc một media type khác;
- `Accept-Language` khi nội dung có nhiều ngôn ngữ;
- `Accept-Encoding: gzip` hoặc `identity`;
- Metadata khác theo hợp đồng và `Vary`.

Nếu response có **`Content-Encoding: gzip`**, byte positions trong `Range`/`Content-Range` áp dụng cho **representation đã qua content coding**, không phải vị trí trong văn bản sau giải nén.

Ví dụ:

```http
GET /docs/guide.txt HTTP/1.1
Host: docs.example.test
Accept-Encoding: gzip
Range: bytes=0-99

```

Nếu server chọn gzip representation, `bytes=0-99` là **100 byte đầu của representation gzip**, không phải 100 ký tự văn bản sau giải nén.

### 9.2. Cùng một tài nguyên, hai biến thể có thể có độ dài khác

| Biểu diễn được chọn | `Content-Encoding` | Tổng byte có thể khác? | Có được ghép ranges với biến thể kia? |
|---|---|---|---|
| Identity | Không có, hoặc identity theo ngữ nghĩa | Có | **Không** tự ghép với gzip. |
| Gzip | `gzip` | Có | **Không** tự ghép với identity. |
| PDF export | Có thể không | Có với CSV export | **Không** trộn PDF với CSV. |
| Language A | Tùy content coding | Có với Language B | **Không** trộn giữa ngôn ngữ/representation. |

Một ETag mạnh phải nhất quán với selected representation. Nếu một proxy đổi content coding mà vẫn giữ nguyên validator mạnh của byte representation khác, downloader có thể ghép sai.

### 9.3. `Content-Length` không phải số byte đã giải nén

Khi server gửi content được gzip và có `Content-Length`, độ dài tính trên **byte content đã mã hóa** truyền đi. Nếu client library tự động giải nén trước khi lưu, không được lấy số byte **đã giải nén** làm offset cho một `Range` trên **gzip representation**.

Với `curl`, `--compressed` có thể bật việc yêu cầu content coding và tự giải nén. Khi học byte ranges, nên dùng dữ liệu test nhỏ và xác minh rõ `Content-Encoding`/`Accept-Encoding` để tránh nhầm offsets.

### 9.4. `Vary` và cache biến thể

Ví dụ một response có:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
Content-Range: bytes 0-99/640
Content-Length: 100
Vary: Accept-Encoding
ETag: "guide-gzip-v3"

[100 byte của representation gzip]
```

`Vary: Accept-Encoding` chỉ rõ response được chọn theo giá trị request field đó, giúp cache không lấy nhầm biến thể. Phần nội dung trong ngoặc chỉ là minh họa, không phải 100 byte thật. **`Vary` không thay thế ETag mạnh hoặc kiểm tra quyền**.

## 10. Cache với `206`: được lưu khi nào và ghép ra sao?

HTTP caching có thể xử lý partial responses và các đoạn được lưu trước đó, nhưng không có nghĩa mọi `206` đều có thể ghép với mọi `206` khác của cùng URL.

### 10.1. Một partial response vẫn là một HTTP response có cache policy

Ví dụ:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-499/1000
ETag: "file-v7"
Cache-Control: public, max-age=600

[500 byte đầu của file public]
```

Response `206` có thể được cache khi thỏa các điều kiện cache của HTTP, nhưng cache phải lưu **đúng trạng thái partial**, không tuyên bố mình đã có đủ 1.000 byte nếu mới nhận 500. Tính cacheable và thời gian tươi còn phụ thuộc phương thức, response fields, authentication và chính sách hạ tầng.

### 10.2. Ghép partial responses cần cùng representation

Giả sử cache có:

```text
Slice A: bytes 0-499/1000,  ETag "file-v7"
Slice B: bytes 500-999/1000, ETag "file-v7"
```

Nếu chúng thực sự là **cùng selected representation** và thỏa quy tắc combining theo HTTP Caching, cache có thể dùng chúng để tạo nội dung đầy đủ cho GET tiếp theo. Tuy nhiên:

```text
Slice A: bytes 0-499/1000,  ETag "file-v7"
Slice B: bytes 500-999/1000, ETag "file-v8"
```

thì **không được** ghép chỉ vì số byte cộng lại vừa đủ 1.000. Cần đủ điều kiện của validator mạnh và biến thể representation. Nội dung bytes có thể khác dù kích thước, URI và `Content-Disposition` giống nhau.

### 10.3. Không trộn cache từ các biến thể khác nhau

Nếu cùng URL có:

- Representation identity dài 2.000 byte;
- Representation gzip dài 800 byte;
- Representation ngôn ngữ khác dài 1.900 byte;

thì các `Content-Range` và validators thuộc **những tập byte khác nhau**. Cache/CDN cần dùng quy tắc lựa chọn representation và `Vary` tương ứng, thay vì “đủ offset là nối được”.

### 10.4. Private file vẫn cần authorization và cache policy

Một file hóa đơn riêng tư có thể trả:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Disposition: attachment; filename="invoice.pdf"
Content-Range: bytes 0-255/8192
Cache-Control: no-store

[256 byte PDF của tài khoản được phép]
```

`no-store` là chỉ thị hạn chế lưu trữ cache. `private` là chỉ thị khác: nó ngăn shared cache lưu response nhưng có thể cho phép private cache theo các quy tắc thích hợp. **`attachment` không ngăn cache**, `206` không ngụ ý file công khai, và ETag/độ dài cũng có thể là metadata nhạy cảm.

### 10.5. `304 Not Modified` không phải partial content

`304` không mang content, dùng trong conditional request/caching. Nó có thể giúp cache cập nhật metadata của representation đã lưu, nhưng **không cung cấp byte còn thiếu** cho một file tạm trên client. Client phải hiểu status và trạng thái cache hiện có trước khi coi download đã hoàn thành.

## 11. Thuật toán client: chỉ ghép byte khi đã xác minh `206`

Một downloader đáng tin cậy cần lưu **trạng thái representation**, không chỉ lưu file `.part` và tiến độ phần trăm.

### 11.1. Metadata kèm một phần đã lưu

Ví dụ định dạng metadata **do ứng dụng tự định nghĩa**:

```json
{
  "resourceUrl": "https://api.example.test/v1/files/f-42/download",
  "selectedEncoding": "identity",
  "strongEtag": "\"file-v7\"",
  "expectedTotalBytes": 1000,
  "verifiedPrefixBytes": 400,
  "tempStorageKey": "downloads/f-42.part"
}
```

Đây **không** phải một object JSON do HTTP bắt buộc. Tên file tạm và đường dẫn lưu trên máy client phải do downloader kiểm soát an toàn; không nhận `filename` từ `Content-Disposition` rồi dùng như path tuyệt đối.

### 11.2. Request tải tiếp

Khi đã có 400 byte đầu **đúng và đủ**:

```http
GET /v1/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=400-
If-Range: "file-v7"
Accept-Encoding: identity

```

Client cần kiểm tra:

1. **Final status**: có thật là `206` không?
2. **Range unit**: `Content-Range` có `bytes` hay không?
3. **Start**: có bằng offset **400** mà client cần không?
4. **End và total**: có hợp lệ, không vượt total, có khớp dự kiến không?
5. **Validator**: representation có khớp strong ETag/metadata đang lưu không?
6. **Content coding**: có bị đổi từ identity sang gzip/br hoặc ngược lại không?
7. **Body thực nhận**: có đủ số byte cho phần đã công bố không?
8. **Integrity**: digest/checksum cuối nếu contract hỗ trợ có xác nhận đúng object không?

### 11.3. Đừng append chỉ vì status 2xx

Giả sử client đã lưu 400 byte. Các phản hồi:

| Response | Hành vi đúng |
|---|---|
| `206` + `bytes 400-999/1000` + body 600 byte từ v7 | Kiểm tra rồi ghi vào offset 400. |
| `206` + `bytes 300-999/1000` | Không append toàn body tại offset 400; phạm vi lệch yêu cầu. |
| `206 multipart/byteranges` | Parse từng part, ghi đúng vị trí, không nối cả MIME. |
| `200` + body 1.000 byte | Thay file tạm bằng full representation, không nối. |
| `416` + `bytes */1000` | Đối chiếu local size/version; không tự tuyên bố hoàn tất. |
| `304` | Không có body để nối. |
| `403` + JSON lỗi | Không ghi JSON vào file binary. |
| Kết nối reset giữa `206` | Chỉ giữ byte đã được kiểm tra; lần sau tính offset thực còn thiếu. |

### 11.4. Vì sao `Content-Range` đúng chưa đảm bảo byte đúng?

Một server có thể **ghi sai body** dù header có phép tính đúng. Một CDN có thể ghép nhầm hai versions hoặc giữ ETag sai. Một client có thể giải nén content trước khi ghi và sau đó dùng offset của byte nén.

Do đó, downloader có thể cần kiểm tra **content digest** (ví dụ SHA-256 tính trên byte đã xác định rõ) hoặc một manifest có chữ ký theo thiết kế. Validator HTTP hỗ trợ đồng nhất representation cho cache/conditional requests nhưng không tự thay thế mọi nhu cầu kiểm tra toàn vẹn dữ liệu ở ứng dụng.

### 11.5. Chỉ commit file khi hoàn tất

```mermaid
flowchart TD
    A["Đã lưu N byte hợp lệ + metadata"] --> B["GET Range: bytes=N- + If-Range"]
    B --> C{"Final response status?"}
    C -- "206" --> D["Parse Content-Range, validator, content coding"]
    D --> E{"Khớp đúng offset và body byte count?"}
    E -- "Có" --> F["Ghi đúng vị trí vào file tạm"]
    E -- "Không" --> G["Không ghép; tải lại hoặc báo lỗi"]
    C -- "200" --> H["Tải full representation, thay file tạm"]
    C -- "416" --> I["Kiểm tra total size / version"]
    C -- "304 / 4xx / 5xx" --> J["Xử lý theo status, không append"]
    C -- "Không có response" --> K["Xử lý transport error, retry có giới hạn"]
    F --> L{"Đủ byte và integrity PASS?"}
    H --> L
    L -- "Có" --> M["Atomic rename / commit download"]
    L -- "Không" --> G
```

Không tạo tệp “đã tải hoàn tất” chỉ vì byte count trong progress UI đạt 100%. Phải xét file thực ghi, validator, hash nếu có, lỗi I/O và trạng thái kết nối.

### 11.6. Download song song nhiều range

Một client có thể tạo nhiều GET ranges độc lập để tải song song các đoạn của một file. Nhưng nó phải:

- Khóa/định vị chính xác vùng ghi cho từng worker.
- Giữ cùng **strong validator và representation variant** cho mọi đoạn.
- Không tin `200` (full body) của một worker như thể đó là partial `206`.
- Tránh gây quá tải server/CDN vì số kết nối và I/O ngẫu nhiên.
- Chỉ commit sau khi xác minh **toàn bộ coverage** không thiếu hoặc chồng chéo không được xử lý.

Đó là một thuật toán của client, **không bắt buộc server phải chấp nhận mọi mô hình tải song song**.

## 12. Dùng `curl` kiểm tra từng trường hợp

Các ví dụ dùng `http://localhost:8080/files/example.bin`, một endpoint **giả định do bạn kiểm soát**, với file test dài 1.000 byte. Nếu chưa có endpoint hoặc nó không hỗ trợ byte range, kết quả sẽ khác mô tả; mục tiêu là kiểm tra **HTTP response thực nhận**, không khẳng định server giả định đang chạy.

### 12.1. Yêu cầu 100 byte đầu, tách header khỏi file

```bash
curl --http1.1 \
  --range 0-99 \
  --dump-header - \
  --output ./part-0-99.bin \
  'http://localhost:8080/files/example.bin'
```

`--range 0-99` hoặc `-r 0-99` yêu cầu `Range: bytes=0-99`. `--dump-header -` in headers ra stdout; `--output` chỉ lưu body vào file.

Kiểm tra:

```text
Status:        206 Partial Content?
Content-Range: bytes 0-99/1000?
Content-Length: 100?
Body bytes:    đúng 100?
ETag:          có phù hợp với representation đã lưu không?
```

**Không dùng `-i` kèm `-o part.bin` để lấy “byte sạch” mà chưa kiểm tra**, vì cách in kèm headers có thể làm dữ liệu đầu ra chứa phần header. `-D -`/`--dump-header -` là cách tách header khỏi binary output.

### 12.2. Yêu cầu đoạn từ 400 đến cuối

```bash
curl --http1.1 \
  -r 400- \
  -D - \
  -o ./part-from-400.bin \
  'http://localhost:8080/files/example.bin'
```

Nếu file 1.000 byte và server xử lý Range, response có thể mang `Content-Range: bytes 400-999/1000` và 600 byte. **Nếu nhận `200`**, file đầu ra có thể chứa cả 1.000 byte, không phải 600 byte. Không dùng một lệnh nối file tùy tiện trước khi kiểm tra status và validator.

### 12.3. Yêu cầu 200 byte cuối

```bash
curl --http1.1 \
  -r -200 \
  -D - \
  -o ./last-200.bin \
  'http://localhost:8080/files/example.bin'
```

`-r -200` biểu diễn `Range: bytes=-200`. Với file dài 1.000 byte, phạm vi tương ứng có thể là `bytes 800-999/1000`.

### 12.4. Gửi `If-Range` với ETag mạnh

```bash
curl --http1.1 \
  -H 'Range: bytes=400-' \
  -H 'If-Range: "file-v7"' \
  -H 'Accept-Encoding: identity' \
  -D - \
  -o ./resume-response.bin \
  'http://localhost:8080/files/example.bin'
```

Lệnh **chỉ lưu response** vào file riêng. Nó chưa tự động quyết định append khi `206` hoặc truncate khi `200`. Downloader thực phải có logic kiểm tra đầy đủ.

### 12.5. Request nhiều range

```bash
curl --http1.1 \
  -H 'Range: bytes=0-9,100-109' \
  -D - \
  -o ./multi-range.body \
  'http://localhost:8080/files/example.bin'
```

Nếu server trả `Content-Type: multipart/byteranges`, file đầu ra chứa **đầy đủ MIME body**, gồm boundary và headers từng part. Không coi toàn file `multi-range.body` là 20 byte nội dung gốc.

### 12.6. Request không thể thỏa

```bash
curl --http1.1 \
  -r 2000-2999 \
  -D - \
  -o ./range-result.body \
  'http://localhost:8080/files/example.bin'
```

Với representation 1.000 byte, `416` kèm `Content-Range: bytes */1000` là một kết quả có thể xảy ra. **`200` full response cũng có thể xảy ra** nếu server bỏ qua Range. Dù file có tên `range-result.body`, nó có thể chứa dữ liệu hoàn chỉnh hoặc nội dung lỗi, nên cần đọc status trước.

### 12.7. Khảo sát `Accept-Ranges` qua HEAD

```bash
curl --http1.1 -I \
  'http://localhost:8080/files/example.bin'
```

HEAD có thể trả `Accept-Ranges: bytes`, `ETag` và `Content-Length` nhưng không gửi response content. Không kết luận server chắc chắn không hỗ trợ Range chỉ vì `Accept-Ranges` vắng mặt; phải kiểm tra GET có Range thực tế.

### 12.8. Đừng ghép dữ liệu qua redirect không đáng tin

Với `curl -L`, kiểm tra destination cuối nếu response chuyển tới object storage hoặc một origin khác. Nếu credentials hoặc signed URL nhạy cảm, không tự động tái sử dụng chúng ở origin không tin cậy. Download metadata và validator của response cuối mới quyết định được file thực nhận.

## 13. Java `HttpClient`: đọc `206` và `Content-Range`

Java 11+ có `java.net.http.HttpClient`. Một ví dụ nhỏ để quan sát **status + header + số byte**:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class RangeResponseProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("http://localhost:8080/files/example.bin"))
                .header("Range", "bytes=0-99")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Range: "
                + response.headers()
                    .firstValue("Content-Range")
                    .orElse("(absent)"));
        System.out.println("Accept-Ranges: "
                + response.headers()
                    .firstValue("Accept-Ranges")
                    .orElse("(absent)"));
        System.out.println("Content-Length: "
                + response.headers()
                    .firstValue("Content-Length")
                    .orElse("(absent)"));
        System.out.println("Body bytes: " + response.body().length);
    }
}
```

Nếu server phục vụ một `206` đơn phạm vi đúng, `Body bytes` có thể là 100. Nếu server bỏ qua Range và trả `200`, `ofByteArray()` **đọc toàn bộ body vào RAM**, có thể gây memory pressure với file lớn. Vì vậy ví dụ chỉ phù hợp **file test nhỏ**. Production nên dùng streaming/file handler, giới hạn response size và không commit file trước khi kiểm tra status/metadata.

### 13.1. Parse `Content-Range` phải kiểm tra số học

Một parser ứng dụng tối thiểu về mặt **logic** cần kiểm tra:

```text
if status == 206 and response is single-range:
    require one valid Content-Range
    require unit == bytes
    require 0 <= first <= last
    if completeLength known: require last < completeLength
    require receivedBodyBytes == last - first + 1
    require first matches requested missing offset
    require selected representation and validator consistent
    write bytes at validated offset
else if status == 200:
    store as full representation, never blind append
else:
    handle status separately
```

Đây là **pseudocode**, không phải parser production. Nó chưa bao gồm multi-range, content decoding, số nguyên overflow, streaming partial failure, request preconditions và HTTP caching. Không tách header bằng regex đơn giản rồi bỏ qua các trạng thái không nhất quán.

### 13.2. Streaming và ghi file tạm

Một downloader Java thực tế có thể dùng `HttpResponse.BodyHandlers.ofFile(...)` hoặc một subscriber/handler streaming phù hợp. Nhưng nếu ghi thẳng response chưa kiểm tra vào file thành phẩm, body `403` dạng JSON hoặc `200` full có thể ghi đè dữ liệu sai cách.

Cần lưu file tạm riêng, xác minh response metadata, đồng bộ các writer, đếm byte thực, kiểm tra checksum/ETag và **chỉ publish/rename sau khi hoàn tất**. Nếu body bị ngắt giữa chừng, chỉ những byte đã được xác minh mới nên được xem là hợp lệ cho lần retry tiếp theo.

## 14. Spring Boot / Spring MVC: trả partial content đúng

Server Java có thể dùng các tính năng framework để tránh tự viết HTTP Range parser và phần cắt file.

### 14.1. Endpoint trả `Resource` với metadata ổn định

Ví dụ Spring MVC sử dụng `ResponseEntity<Resource>`:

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
        String safeAsciiFilename,
        MediaType verifiedMediaType,
        String strongEtag) {
}

@RestController
@RequestMapping("/v1/files")
class FileDownloadController {
    private final DownloadCatalog catalog;

    FileDownloadController(DownloadCatalog catalog) {
        this.catalog = catalog;
    }

    @GetMapping("/{id}/download")
    ResponseEntity<Resource> download(@PathVariable String id) {
        // catalog phải xác thực caller và kiểm tra quyền theo object ID.
        DownloadAsset asset = catalog.findReadableAsset(id);
        Resource resource =
                new FileSystemResource(asset.serverControlledPath());

        ContentDisposition disposition = ContentDisposition
                .attachment()
                .filename(asset.safeAsciiFilename())
                .build();

        return ResponseEntity.ok()
                .contentType(asset.verifiedMediaType())
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        disposition.toString())
                .header("Accept-Ranges", "bytes")
                .eTag(asset.strongEtag())
                .body(resource);
    }
}
```

`DownloadCatalog` là **service giả định**, không phải class Spring. Nó phải xác thực/quyền theo file ID, kiểm soát đường dẫn nội bộ, media type, size và sự bất biến của đối tượng đang phục vụ. ETag mạnh phải phản ánh **đúng selected representation**, không chỉ là tên file hoặc kích thước.

**Lưu ý về framework:** Spring MVC có cơ chế xử lý Range với một số kiểu response chứa `Resource` có thể đọc lại và xác định chiều dài. `ResponseEntity<Resource>` với `FileSystemResource` có thể được framework xử lý thành `206`/`Content-Range` khi đủ điều kiện và status ban đầu là `200`. Nhưng hành vi phụ thuộc phiên bản Spring, servlet stack, converters, validators và cấu hình; **không giả định mọi resource hoặc mọi `If-Range` đều được xử lý chính xác mà chưa test**.

### 14.2. `InputStreamResource` có khác `FileSystemResource`?

Có. Một `InputStreamResource` chỉ bao một stream được mở một lần có thể **không thích hợp** cho những bộ xử lý Range cần biết độ dài hoặc mở/đọc lại nhiều đoạn. `FileSystemResource` thường có thể đọc lại từ file ổn định.

| Kiểu trả | Điều cần xác nhận |
|---|---|
| `ResponseEntity<Resource>` + `FileSystemResource` | Có auto Range conversion trong Spring MVC version đang dùng? |
| `InputStreamResource` | Stream có đủ điều kiện đọc lại/seek không? Framework có loại trừ không? |
| `ResponseEntity<byte[]>` | Không được mặc định coi array là Range-aware. |
| `StreamingResponseBody` | Có cần tự xử lý offsets và response `206`? |
| `ResourceRegion` / `HttpRange` | Phù hợp khi cần xử lý rõ nhiều vùng và các converters hỗ trợ. |
| Proxy/CDN phục vụ từ object store | Chặng nào thực sự phát `206` và validator? |

### 14.3. Không tự gắn `206` nếu vẫn gửi toàn file

**Sai về mặt ngữ nghĩa:**

```java
// KHÔNG LÀM: gửi nguyên Resource trong khi khai status 206.
return ResponseEntity.status(206).body(resource);
```

Trừ khi đã cắt đúng content và công bố `Content-Range` hợp lệ, response không thể được coi là `206` đơn phạm vi đúng chuẩn. Một server tự triển khai cần:

1. Parse `Range` với giới hạn số lượng và tránh overflow.
2. Đánh giá preconditions, validator `If-Range` theo quy tắc.
3. Xác định selected representation, media type và content coding.
4. Tính các byte intervals đã được phục vụ (kẹp vào tổng độ dài).
5. Trả **`206 + Content-Range`** cho single-range hoặc **multipart/byteranges** đúng cấu trúc khi có nhiều đoạn.
6. Trả **`416 + Content-Range: bytes */N`** khi phù hợp, hoặc full `200` nếu bỏ qua Range.
7. Gửi đúng byte từ storage và kiểm soát lỗi khi stream đã commit.

Với các API Java, ưu tiên thư viện `HttpRange` và `ResourceRegion` hoặc cơ chế của framework thay vì tự cắt chuỗi `Range` bằng `split("-")`.

### 14.4. Kiểm tra `ETag` và file thay đổi giữa lúc stream

Một object trên đĩa có thể bị ghi đè khi server đang phục vụ byte 0–999. Khi đó:

- `Content-Length` có thể không khớp số byte thực.
- `Content-Range` có thể mô tả tổng chiều dài cũ.
- ETag được tính từ file trước thay đổi nhưng response lại chứa byte sau thay đổi.

Để tránh, server nên phục vụ **immutable/versioned object**, snapshot hoặc cơ chế khóa/đọc nhất quán theo storage. Không dùng filename hay file size đơn lẻ làm strong ETag nếu dữ liệu có thể khác trong cùng kích thước.

### 14.5. Integration tests bắt buộc của một Range endpoint

Đối với endpoint Spring thật, nên test tối thiểu:

| Request | Kết quả phải kiểm tra |
|---|---|
| GET không có Range | `200`, full body đúng, validator và media type phù hợp. |
| `bytes=0-0` | `206` 1 byte, `Content-Range: bytes 0-0/N` nếu hỗ trợ. |
| `bytes=0-99` | `206` 100 byte hoặc `200` full nếu server bỏ qua Range theo contract. |
| `bytes=100-` | Offset và số byte tới cuối đúng. |
| `bytes=-1` | Một byte cuối nếu representation không rỗng. |
| `bytes=N-` với total N | `416`/`200` theo quy tắc, không đọc ngoài biên. |
| Multi-range | `multipart/byteranges` đúng từng part nếu được hỗ trợ; hoặc chính sách fallback rõ. |
| `If-Range` strong ETag trùng | Partial response nếu có thể. |
| `If-Range` không trùng | Full `200`, không ghép sai phiên bản. |
| `If-Range` yếu | Không coi như strong validator. |
| GET có `If-None-Match` khớp | `304` khi thích hợp, không phát byte bất chấp Range. |
| Resource rỗng | Không tạo byte 0 giả. |
| File thay đổi sau khi lấy metadata | Không trả sai ETag/content length hoặc ghép phiên bản. |
| Caller thiếu quyền | Không lộ bất kỳ phần byte hay độ dài nhạy cảm. |

## 15. CDN, proxy và HTTP versions: ai thực sự trả `206`?

Một client có thể kết nối tới CDN bằng HTTP/3, trong khi CDN lấy file từ origin Java bằng HTTP/1.1. Dù giao thức truyền khác nhau, **ý nghĩa của `206`, `Content-Range` và `Accept-Ranges` không thay đổi**.

### 15.1. Một lượt GET qua nhiều hop

```mermaid
sequenceDiagram
    participant C as Download client
    participant E as CDN / Edge
    participant O as Origin / Spring
    C->>E: GET Range: bytes=400- + If-Range: "v7"
    alt Edge có partial bytes hợp lệ từ cùng representation
        E-->>C: 206 + Content-Range + đúng byte
    else Edge cần kiểm tra hoặc lấy dữ liệu
        E->>O: GET/revalidation/Range theo cache policy
        O-->>E: 200 / 206 / 304 / 416 / lỗi khác
        E-->>C: Final response với semantics nhất quán
    end
```

CDN có thể tự phục vụ partial responses từ cache hoặc lấy đủ dữ liệu từ origin rồi cắt đoạn cho client, tùy sản phẩm/cấu hình. Vì vậy khi client gặp một `206` sai, **không tự kết luận Spring controller đã sinh ra header đó**.

Các dấu hiệu hữu ích khi điều tra có thể gồm `Via`, `Cache-Status`, response request ID và log CDN/origin, nếu hệ thống cung cấp. Các trường log hay custom headers không thay thế việc đọc **final status và byte thực gửi**.

### 15.2. Khác biệt HTTP/1.1, HTTP/2 và HTTP/3

| Chủ đề | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Mã trạng thái | Status line, ví dụ `HTTP/1.1 206 Partial Content`. | `:status` pseudo-header. | `:status` pseudo-header. |
| Header fields | Cú pháp dòng HTTP/1.1. | Header block/HPACK. | Header block/QPACK. |
| Truyền content | Framing HTTP/1.1, có thể dùng chunked khi thích hợp. | DATA frames trên HTTP/2 stream. | DATA frames trên QUIC stream. |
| `Range` và `Content-Range` | Ngữ nghĩa HTTP chuẩn. | **Giữ nguyên ngữ nghĩa**. | **Giữ nguyên ngữ nghĩa**. |
| `multipart/byteranges` | MIME body nếu đáp ứng nhiều ranges. | **Vẫn là MIME body**, không phải DATA-frame boundaries. | **Vẫn là MIME body**. |

**`Transfer-Encoding: chunked` của HTTP/1.1 không phải byte-range request.** Client không được coi một HTTP/2 DATA frame là một “part Range” hoặc một đoạn do `Content-Range` định nghĩa. Những khái niệm này thuộc **hai tầng khác nhau**.

### 15.3. Proxy thay đổi content coding có thể phá tải tiếp

Nếu client đã nhận identity bytes từ origin, nhưng CDN trên lượt sau chọn gzip và client cứ dùng offset của identity, file có thể hỏng. Khi thiết kế download có resume:

1. Chọn representation ổn định và công bố `Vary` đúng.
2. Đảm bảo validator mạnh đại diện cho byte thực của biến thể.
3. Kiểm tra `Content-Encoding` ở response cuối.
4. Với file lớn cần range seekable, cân nhắc phục vụ dạng identity hoặc cơ chế chunked object do ứng dụng quản lý.
5. Test end-to-end qua CDN và origin, không chỉ localhost.

### 15.4. Redirect tới storage: phải kiểm tra response cuối

Một endpoint có thể trả `302`/`307` tới URL download có chữ ký trong object storage. `Accept-Ranges` và ETag ở response redirect **không bảo đảm** response cuối cùng có cùng validator hoặc hỗ trợ Range.

Client cần:

- Kiểm tra nơi đến và giới hạn redirect theo chính sách.
- Không chuyển bearer token, cookie hoặc thông tin nhạy cảm sang một origin không đáng tin.
- Xác minh `206`/`Content-Range` **ở response gửi byte cuối cùng**.
- Không ghép byte từ các URL biểu diễn nội dung khác nhau chỉ dựa trên tên tệp.

### 15.5. Kết nối đứt sau khi status đã gửi

Server có thể đã phát `HTTP/1.1 206 Partial Content` và `Content-Length: 600`, nhưng stream bị reset khi client mới nhận 250 byte. Server **không thể đổi status đã commit thành `500` với JSON hợp lệ** ở giữa file.

Downloader phải:

1. Đếm byte **thực sự ghi được** chứ không dựa vào `Content-Length` dự kiến.
2. Đánh dấu phần mới nhận chưa đầy đủ, chỉ dùng sau khi kiểm tra.
3. Tính offset lần sau từ trạng thái đã xác minh.
4. Phân biệt lỗi truyền tải **không có final HTTP response** với HTTP `416`/`500` thực nhận.

## 16. Bảo mật và giới hạn khi phát partial content

### 16.1. `206` không cho phép vượt qua authorization

`Range: bytes=0-0` chỉ yêu cầu **một byte**, nhưng đó vẫn có thể là byte bí mật. Hệ thống phải kiểm tra authentication và **object-level authorization** trước khi gửi bất kỳ nội dung hoặc metadata nhạy cảm nào.

Ví dụ request:

```http
GET /v1/tenants/t-9/files/f-42/download HTTP/1.1
Host: api.example.test
Range: bytes=0-99
Authorization: Bearer TOKEN_REDACTED

```

Server không được cấp 100 byte đầu nếu caller không có quyền xem file `f-42`. Việc biết resource ID, ETag, filename hoặc `Accept-Ranges` **không phải credential**.

### 16.2. Kiểm soát tài nguyên đích trước khi cắt byte

**Mẫu sai:**

```java
// Không cho caller điều khiển trực tiếp đường dẫn tệp.
Path path = fileRoot.resolve(request.getParameter("filename"));
```

Một thiết kế an toàn nhận **ID của object**, kiểm tra quyền theo principal/tenant, resolve đến storage key do server kiểm soát, rồi mới xử lý Range trong **đúng selected representation đó**. Tránh path traversal/symlink race, không dùng filename gốc để xác định file.

### 16.3. `416` có thể tiết lộ kích thước

Một response:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */982451653

```

có thể tiết lộ file dài bao nhiêu byte. Với tài nguyên private, server cần xác thực và áp quyền **trước khi** trả metadata này. Một API có chính sách che giấu object có thể chọn `404` cho caller không được phép, nhưng phải nhất quán với toàn bộ các đường GET/HEAD/Range.

### 16.4. Giới hạn multi-range abuse

Một request chứa hàng trăm đoạn rất nhỏ và chồng lấn có thể buộc server:

- Đọc nhiều vị trí khác nhau trên đĩa/object storage.
- Tạo rất nhiều MIME part headers/boundaries.
- Tiêu tốn CPU tính và sắp xếp ranges.
- Tăng lượng response metadata so với dữ liệu hữu ích.
- Làm giảm hiệu quả cache hoặc gây hàng loạt range misses.

Biện pháp có thể dùng: giới hạn số range, tổng bytes, tổng overhead, request rate, đồng thời; gộp khoảng phù hợp; bỏ qua các Range quá bất thường và trả full `200` hoặc từ chối theo ngữ nghĩa thích hợp. Không cố phản hồi mọi request bằng **một body khổng lồ** chỉ vì parser nhận diện được range syntax.

### 16.5. Đừng dùng số nguyên không đủ lớn

Ví dụ:

```http
Range: bytes=184467440737095516160-184467440737095516999

```

có thể vượt giới hạn kiểu nguyên phổ biến. Parser phải xử lý số nguyên **không overflow**, kiểm tra first/last và chiều dài trước khi seek/cấp phát. **Không tin các vị trí do caller yêu cầu** khi tính index của mảng hoặc offset trong lưu trữ.

### 16.6. Rate limit, cache và quota vẫn phải áp dụng

Nhiều request `Range: bytes=0-0` có thể phát sinh một lượng lớn kết nối/log dù mỗi response chỉ 1 byte. Server cần giới hạn request rate và số download đồng thời, không dựa vào `Content-Length` nhỏ để kết luận chi phí thấp.

Với tài liệu riêng tư, cần `Cache-Control` phù hợp, có thể `no-store`; còn với asset công khai/versioned, CDN caching `206` có thể tiết kiệm băng thông nếu được cấu hình đúng. **Policy của dữ liệu** quyết định lựa chọn, không phải tên status.

## 17. Chẩn đoán lỗi `206`, `Content-Range` và `Accept-Ranges`

### 17.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra |
|---|---|---|
| Server quảng bá `Accept-Ranges: bytes` nhưng nhận `200` | Range bị bỏ qua, `If-Range` không khớp hoặc proxy xử lý khác. | Đọc final status, ETag, biến thể và log từng hop. |
| `Accept-Ranges` vắng mặt | Server không quảng bá support. | Thử GET Range hợp lệ nếu được phép; không kết luận chắc chưa hỗ trợ. |
| `206` nhưng không có `Content-Range` cho single-range | Response không đầy đủ metadata cần thiết. | Kiểm tra serializer/framework/gateway; không ghép byte. |
| `Content-Range: bytes 100-199/150` | Header tự mâu thuẫn. | Từ chối dùng partial; sửa origin. |
| `Content-Length` của `206` là 100, nhưng representation total 1.000 | Có thể hoàn toàn bình thường. | `Content-Range` báo total; `Content-Length` báo body hiện tại. |
| `206` body ít hơn độ dài đã khai | Stream bị ngắt, storage lỗi, framing sai. | Đếm byte và xem transport I/O; giữ partial an toàn. |
| `206` body có boundary trong file tải | Response là `multipart/byteranges`, client không parse parts. | Đọc Content-Type cấp ngoài, Content-Range từng part. |
| `416` khi client nghĩ đã lưu đúng 1.000 byte | Offset quá cuối, file đổi, metadata client sai. | Đọc `bytes */N`, validator, checksum, size local. |
| `304` dù có `Range` | Conditional GET đã được đánh giá trước. | Xem `If-None-Match` và status, không append. |
| Client trộn hai bản nén và không nén | Content coding/`Vary`/ETag không nhất quán. | Ghi nhận selected representation và content encoding. |
| `If-Range: W/"v7"` không hoạt động | Weak ETag không hợp lệ để làm byte-accurate `If-Range`. | Dùng strong ETag hoặc tải lại. |
| `206` của CDN khác origin | Edge có caching/slicing hoặc biến đổi representation. | Xem chặng tạo response, cấu hình CDN, ETag/encoding. |
| File 0 byte trả `416` cho `bytes=0-0` | Không có byte thỏa mãn. | Xem `Content-Range: bytes */0`, xử lý file rỗng. |
| Client lưu PDF nhưng nhận JSON | API trả `401`/`403`/`404` và client bỏ qua status. | Kiểm tra status và media type trước khi commit. |
| Range header có số rất dài gây lỗi server | Overflow/parser không giới hạn. | Dùng parser chuẩn, tests số lớn và giới hạn. |
| Nhiều range nhỏ làm server chậm | Random I/O/MIME overhead/range flood. | Giới hạn số range, profiling origin và CDN. |
| HTTP/2 DATA frames bị hiểu thành ranges | Nhầm framing/transport với HTTP Semantics. | Dựa vào `Range`/`Content-Range`, không dựa vào kích thước DATA frame. |
| Không có final status vì timeout | Transport/TLS/stream reset. | Không tự gán `416` hoặc `500`, kiểm tra log kết nối. |

### 17.2. Checklist quan sát một request lỗi

Theo thứ tự:

1. **URI, method và quyền:** có đúng GET của một file được phép xem không?
2. **Range request:** chuỗi `bytes=...` chính xác là gì?
3. **Conditional fields:** có `If-Range`, `If-None-Match` hoặc `If-Match` không?
4. **Response status cuối:** `200`, `206`, `304`, `412`, `416` hay lỗi khác?
5. **Content-Range:** có đúng cú pháp/vị trí và tổng chiều dài không?
6. **Content-Type:** body raw single-range hay `multipart/byteranges`?
7. **Content-Length và byte nhận:** số byte có khớp?
8. **ETag, Content-Encoding, Vary:** có cùng selected representation với dữ liệu đã lưu?
9. **Nguồn response:** origin hay CDN/proxy?
10. **Transport:** hoàn tất stream hay reset? Có log correlation an toàn không?

### 17.3. Mẫu log giúp điều tra nhưng không lộ dữ liệu

Ví dụ log ứng dụng tự định nghĩa:

```text
requestId=req-701
method=GET
route=/v1/files/{id}/download
resourceId=f-42
requestedRange=bytes=400-
responseStatus=206
servedRange=bytes 400-999/1000
etagVersion=file-v7
contentCoding=identity
actualBytesWritten=600
responseSource=origin
```

Các field trên **không phải tập chuẩn bắt buộc của HTTP**. Chỉ ghi `actualBytesWritten` nếu thực sự đo được, không tự suy từ header. Không ghi token, signed URL còn hạn, byte file hoặc dữ liệu riêng tư vào log công khai. Nếu `206` được CDN tạo, log ở origin có thể không chứa lượt request đó.

## 18. Bài tập tình huống có đáp án

### Bài 1 — `206` thành công có đồng nghĩa tải xong toàn file?

Server trả `206 Partial Content` với `Content-Range: bytes 0-99/1000`. Client đã có toàn bộ 1.000 byte chưa?

**Đáp án:** **Chưa.** Response đang mang 100 byte đầu của representation 1.000 byte; muốn có toàn file cần các byte còn lại hoặc một bản cache đầy đủ đã được xác minh.

### Bài 2 — `Content-Length` khác total?

Một `206` có `Content-Range: bytes 200-399/1000` và `Content-Length: 200`. Có mâu thuẫn không?

**Đáp án:** **Không.** Đoạn 200–399 gồm 200 byte; tổng representation là 1.000 byte.

### Bài 3 — Phạm vi 0–0

Request `Range: bytes=0-0` với file 1.000 byte. `206` đơn phạm vi đúng có thể khai gì?

**Đáp án:** `Content-Range: bytes 0-0/1000` và `Content-Length: 1` nếu gửi đúng một byte.

### Bài 4 — Phạm vi 100–249

File dài 1.000 byte. `Range: bytes=100-249` yêu cầu bao nhiêu byte?

**Đáp án:** **150 byte** (`249 − 100 + 1`).

### Bài 5 — Range mở

File 1.000 byte, `Range: bytes=400-`. Một response `206` có thể công bố khoảng nào?

**Đáp án:** `Content-Range: bytes 400-999/1000`, body 600 byte.

### Bài 6 — Suffix 200 byte

File 1.000 byte, client gửi `Range: bytes=-200`. Nếu server phục vụ phạm vi, nội dung nằm ở đâu?

**Đáp án:** **Byte 800–999**, 200 byte cuối, không phải từ byte 200.

### Bài 7 — Suffix dài hơn tài nguyên

File chỉ dài 150 byte, request `bytes=-200`. Có buộc phải trả `416` không?

**Đáp án:** **Không.** Server có thể đáp ứng toàn bộ 150 byte trong `206`, hoặc bỏ qua Range và trả `200`.

### Bài 8 — Phạm vi quá cuối

File dài 1.000 byte, client yêu cầu `Range: bytes=900-1200`. Một `206` hợp lệ có thể dùng `Content-Range` nào?

**Đáp án:** `Content-Range: bytes 900-999/1000`, vì byte cuối thực tế là 999.

### Bài 9 — Không thể thỏa Range

File 1.000 byte, request `bytes=2000-3000`. Nếu trả `416` thì header nào thường hữu ích?

**Đáp án:** `Content-Range: bytes */1000` cho biết tổng độ dài hiện tại; nó **không** phải một đoạn byte đã phục vụ.

### Bài 10 — Tổng độ dài không biết

`Content-Range: bytes 100-199/*` có ý nghĩa gì?

**Đáp án:** Phần được phục vụ ở byte 100–199; **tổng độ dài chưa biết hoặc chưa được công bố**, không có nghĩa file có độ dài 0 hay vô hạn.

### Bài 11 — Header không hợp lệ

`Content-Range: bytes 100-199/150` có hợp lệ không?

**Đáp án:** **Không.** Byte cuối 199 không thể nằm trong representation chỉ có 150 byte (byte hợp lệ tối đa là 149).

### Bài 12 — `Accept-Ranges: bytes` có bắt buộc server trả `206`?

Một HEAD response quảng bá `Accept-Ranges: bytes`; GET sau đó gửi `Range` nhưng nhận `200`. Có nhất thiết là lỗi protocol không?

**Đáp án:** **Không.** Server có thể bỏ qua Range hoặc `If-Range` không khớp; client phải dựa vào final status và không append full `200`.

### Bài 13 — Vắng mặt `Accept-Ranges`

Response GET không có `Accept-Ranges`. Có thể kết luận endpoint chắc chắn không hỗ trợ Range không?

**Đáp án:** **Không.** Vắng mặt không xác nhận có/không hỗ trợ; có thể thử một request Range hợp lệ trong phạm vi được phép và quan sát response thực.

### Bài 14 — `Accept-Ranges: none`

Server gửi `Accept-Ranges: none`. Client nên hiểu gì?

**Đáp án:** Server thông báo **không hỗ trợ range requests** cho resource; client nên chuẩn bị tải full hoặc dùng cơ chế khác, không gửi `Range: none=...`.

### Bài 15 — Client append khi nhận `200`

Client lưu 400 byte đầu rồi nhận `200 OK` kèm 1.000 byte đầy đủ. Có nên nối ngay không?

**Đáp án:** **Không.** Phải coi `200` là full representation, thay file tạm hoặc khởi tạo lại download.

### Bài 16 — Strong và weak ETag

Server gửi `ETag: W/"v7"`. Client có nên dùng `If-Range: W/"v7"` để tải tiếp chính xác từng byte?

**Đáp án:** **Không.** Weak ETag không đủ cho `If-Range` theo yêu cầu strong comparison; cần strong validator hoặc cơ chế integrity/phiên bản khác.

### Bài 17 — File đổi phiên bản

Client có 400 byte v7, gửi `Range: bytes=400-` + `If-Range: "v7"`; server đã có v8 và trả full `200`. Làm gì?

**Đáp án:** Bỏ chiến lược ghép v7, nhận full v8 và cập nhật validator; không nối byte v8 vào partial v7.

### Bài 18 — `If-None-Match` và `304`

Request có `If-None-Match: "v7"` và `Range`, server trả `304`. `304` có cung cấp byte còn thiếu không?

**Đáp án:** **Không.** `304` không có response content. Các preconditions được xét trước Range; muốn resume cần chiến lược phù hợp như `If-Range` với strong validator.

### Bài 19 — Hai phạm vi

Client gửi `Range: bytes=0-9,100-109`. Server trả `multipart/byteranges`. Có thể ghi toàn bộ body response thành 20 byte nội dung không?

**Đáp án:** **Không.** Body chứa boundary, CRLF và headers của mỗi part. Phải parse từng `Content-Range` rồi ghi đúng offset; tổng body còn lớn hơn 20 byte vì MIME overhead.

### Bài 20 — Có `Content-Range` cấp ngoài ở multipart?

Response `multipart/byteranges` có hai part. Nên dùng `Content-Range` cấp response ngoài để chỉ một khoảng duy nhất không?

**Đáp án:** **Không.** Mỗi part chứa `Content-Range` riêng; cấp response ngoài không có một range đơn mô tả toàn multipart.

### Bài 21 — Byte của gzip hay văn bản?

Server trả `Content-Encoding: gzip` và `Content-Range: bytes 0-99/640`. Đoạn này tương ứng 100 byte văn bản sau giải nén?

**Đáp án:** **Không.** Byte offsets áp dụng cho **selected representation đã được gzip**, không phải 100 byte văn bản sau giải nén.

### Bài 22 — Kiểu file nhị phân nhưng Content-Length 100

Response `206` có `Content-Length: 100` và total trong `Content-Range` là 2 GiB. Có nghĩa tệp gốc chỉ 100 byte?

**Đáp án:** **Không.** `Content-Length` là số byte của **response hiện tại**; total representation được công bố qua `Content-Range`.

### Bài 23 — File rỗng

File 0 byte, request `Range: bytes=0-0`. Server có thể trả một byte 0 giả để tạo `206` không?

**Đáp án:** **Không.** Resource rỗng không có byte nào để phục vụ; server có thể trả `416` kèm `bytes */0` hoặc bỏ qua Range và trả `200` rỗng.

### Bài 24 — `Range` và quyền

Một caller không được xem file nhưng thử `Range: bytes=0-0`. Chỉ một byte nên được phép?

**Đáp án:** **Không.** Partial download vẫn phải kiểm tra object-level authorization. Ngay cả `416`/HEAD có thể tiết lộ metadata nếu không áp policy.

### Bài 25 — `206` rồi stream lỗi

Server gửi `206` với `Content-Length: 600` nhưng mạng ngắt sau khi client mới nhận 200 byte. Client có được đánh dấu hoàn tất đoạn không?

**Đáp án:** **Không.** Cần đếm byte thực nhận và xác minh integrity; không thể giả định toàn bộ đoạn đã tới chỉ vì header khai 600.

### Bài 26 — Data frames của HTTP/2

Client nhận một `206` qua HTTP/2 với nhiều DATA frames. Mỗi DATA frame có tương ứng một byte-range part không?

**Đáp án:** **Không.** DATA frames là framing của HTTP/2, còn `Content-Range` mô tả phạm vi trong selected representation. Chúng không phải cùng một đơn vị.

### Bài 27 — Lỗi chính sách cache

Một CDN ghép `bytes 0-499/1000` từ `"v7"` với `bytes 500-999/1000` từ `"v8"` vì URI và length giống nhau. Sai ở đâu?

**Đáp án:** Hai slices khác strong validator nên không bảo đảm cùng selected representation; ghép có thể tạo file hỏng. Cache cần tuân thủ quy tắc partial combining và validators.

### Bài 28 — Response `206` với metadata sai

Server trả `Content-Range: bytes 0-99/1000` nhưng body chỉ có 99 byte. Client nên làm gì?

**Đáp án:** Không coi phần này hợp lệ để commit/ghép; kiểm tra truncated body/transport và báo lỗi hoặc tải lại theo chính sách.

## 19. Checklist thiết kế và kiểm thử

| Câu hỏi | Kỳ vọng |
|---|---|
| Endpoint có đúng method/URI và tài nguyên được phân quyền? | `Range` không bỏ qua auth hoặc đổi resource đích. |
| Client phân biệt `206` với `200`? | `206` ghi theo offset; `200` là full representation. |
| `Content-Range` có đúng cú pháp và vị trí? | Single-range có `bytes first-last/total`; multi-range đặt ở từng part. |
| First/last/total có hợp lệ? | `0 <= first <= last < total` khi total đã biết. |
| `Content-Length` có khớp response content? | Single-range bằng độ dài đoạn; multi-range tính cả MIME overhead. |
| `Accept-Ranges` có được xem là capability hint? | Có, nhưng status response cuối quyết định. |
| Có xử lý `Accept-Ranges: none` hoặc thiếu header? | Không suy diễn thành `206` hoặc thiếu support chắc chắn. |
| Range open/suffix/vượt biên được xử lý đúng? | Inclusive, kẹp byte cuối, xử lý file rỗng và `416`. |
| `416` có công bố total length khi phù hợp? | Có `Content-Range: bytes */N`, không rò rỉ metadata trước auth. |
| Có xử lý `304`/`412` do preconditions? | Có; không coi các response đó chứa file bytes. |
| `If-Range` có strong validator? | Có; weak ETag không được dùng cho byte-accurate resume. |
| Có bảo đảm object ổn định khi streaming? | Byte, ETag và total length nhất quán. |
| Có kiểm tra selected representation/content coding? | Không ghép identity với gzip hoặc các biến thể khác. |
| `Vary` và cache policy có đúng? | Không ghép partials khác validator/variant, không lộ file private. |
| Multi-range có parser MIME và giới hạn? | Đọc `Content-Range` từng part, tránh DoS/range flood. |
| Đã test Spring Resource/Range trên phiên bản thật? | Có 200/206/304/416/If-Range/multi-range/edge cases. |
| Client có file tạm và integrity check? | Không tự ghép hoặc commit khi thiếu byte. |
| Có tách headers và body khi dùng curl? | Có `-D -` và `-o` hoặc công cụ tương đương. |
| Có kiểm tra qua CDN/reverse proxy? | Có status, ETag, Content-Encoding, cache và byte thực ở response cuối. |
| Có phân biệt HTTP failure và transport failure? | Có; không đoán `500` khi không nhận final HTTP response. |

## Ghi nhớ

**`206 Partial Content` cho biết response đã phục vụ một hoặc nhiều đoạn của selected representation; `Content-Range` mô tả đoạn byte thực tế và tổng độ dài nếu biết; `Accept-Ranges` chỉ quảng bá khả năng hỗ trợ range units.** `Content-Length` là kích thước **response content**, không phải tổng kích thước file trong `206`.

Khi client yêu cầu `Range: bytes=400-`, nó vẫn phải sẵn sàng nhận **`200` full response** hoặc **`416`**, và có thể nhận `304`/`412` do các preconditions. Muốn tải tiếp, cần kiểm tra **status, Content-Range, strong ETag/If-Range, content coding, byte count và integrity** trước khi ghép. Với nhiều đoạn, `multipart/byteranges` dùng các **part `Content-Range`**, khác `multipart/form-data` dùng để upload.

Hãy coi mọi byte và metadata tệp là dữ liệu cần kiểm tra, giữ authorization/cache nhất quán ở client–CDN–origin, giới hạn multi-range bất thường và không nhầm **HTTP transport framing** với **phạm vi representation**.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*, các phần Range Requests, `Content-Range`, `Accept-Ranges`, `If-Range`, `206` và `416`); RFC 9111 (*HTTP Caching*, partial responses và combining stored responses); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 2046 (*MIME multipart syntax*). RFC 7233 là tài liệu lịch sử về Range Requests, với ngữ nghĩa HTTP đã được cập nhật/tích hợp vào RFC 9110. Với Spring MVC `Resource`/`ResourceRegion`, Java `HttpClient`, `curl` và CDN, phải thử trên **đúng phiên bản triển khai và selected representation thực tế**.


