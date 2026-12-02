# 206 Partial Content và phản hồi cho yêu cầu lấy một phần dữ liệu

Khi truy cập một tệp lớn, client không nhất thiết phải tải lại toàn bộ dữ liệu. Trình phát video có thể cần vài megabyte ở một vị trí cụ thể; trình tải tệp có thể muốn tiếp tục từ byte đã tải; trình xem PDF có thể chỉ đọc một số đoạn của tài liệu. HTTP hỗ trợ các tình huống đó bằng **range request**: client yêu cầu một hoặc nhiều **phạm vi byte** của biểu diễn tài nguyên, server có thể đáp ứng bằng **`206 Partial Content`**.

Trong chương **Mã trạng thái** của mô-đun HTTP request–response, cần hiểu `206` như một phần của **toàn bộ thông điệp**: URL xác định tài nguyên, method thường là `GET`, header `Range` mô tả đoạn cần lấy, status code cho biết server có trả từng phần hay không, `Content-Range` mô tả đoạn thực tế, body chứa dữ liệu và các header cache/validator giúp tránh nối nhầm những phiên bản khác nhau. Cách hoạt động này tương thích về ngữ nghĩa giữa HTTP/1.1, HTTP/2 và HTTP/3.

> **Điểm cốt lõi:** `206 Partial Content` nghĩa là server đang gửi **một phần của biểu diễn đã chọn**, thường để đáp ứng `Range` trên `GET`. Nó **không** nghĩa là server bị lỗi, không phải `202 Accepted` (công việc chưa xong), và không đồng nghĩa với việc kết nối mạng bị ngắt giữa chừng.

## 1. Vì sao phải lấy một phần dữ liệu?

Hãy hình dung một tệp video có kích thước 100 MiB. Người dùng đã xem đến gần cuối video và muốn tua đến một đoạn ở giữa. Nếu ứng dụng luôn yêu cầu toàn bộ tệp bằng `GET` thông thường, việc tải đi tải lại nhiều byte không cần thiết gây lãng phí băng thông và chậm phản hồi. Khi server hỗ trợ byte ranges, client có thể yêu cầu đúng đoạn cần dùng:

```http
GET /media/intro.mp4 HTTP/1.1
Host: static.example.test
Range: bytes=1048576-2097151

```

Header `Range: bytes=1048576-2097151` yêu cầu các byte từ vị trí **1.048.576 đến 2.097.151, tính cả hai đầu**. Nếu server đáp ứng đoạn này, status thường là `206` và body chỉ chứa 1.048.576 byte dữ liệu của biểu diễn được chọn.

Một số ứng dụng thực tế:

| Tình huống | Vì sao dùng range request? | Điều cần thận trọng |
|---|---|---|
| **Tiếp tục tải tệp** | Chỉ lấy phần còn thiếu sau khi mất kết nối | Cần xác nhận phiên bản tệp không thay đổi |
| **Tua video/âm thanh** | Lấy dữ liệu tại vị trí trình phát cần | Đoạn byte không nhất thiết tương ứng trực tiếp với giây phát |
| **Đọc PDF hoặc tệp nhị phân lớn** | Chỉ đọc các cấu trúc/khối dữ liệu cần thiết | Phải biết cách định vị các đoạn trong định dạng tệp |
| **Đọc từng khối dữ liệu** | Giới hạn số byte tải và bộ nhớ dùng trong từng đợt | Nếu cần ghép, phải kiểm tra tổng độ dài và tính nhất quán |
| **Cache phân đoạn** | Cache có thể lưu và kết hợp các phần thích hợp | Chỉ kết hợp khi đáp ứng điều kiện HTTP caching và validator |

Không phải mọi API JSON hoặc tài nguyên đều cần hỗ trợ byte ranges. `Range` là cơ chế ở tầng biểu diễn HTTP; việc phân trang nghiệp vụ bằng `?page=2&size=20` hoặc lấy đối tượng theo ID là những cơ chế **khác**.

## 2. Cú pháp `Range`: đánh số byte từ 0

Range unit thông dụng và được chuẩn hóa trong HTTP là **`bytes`**. Vị trí byte bắt đầu từ **0**; điểm kết thúc (nếu có) được **tính vào phạm vi** (*inclusive*). Giả sử tài nguyên là tệp ASCII gồm đúng 26 byte:

```text
Nội dung: abcdefghijklmnopqrstuvwxyz
Vị trí:  0123456789...             ...25
Tổng: 26 byte; chỉ số hợp lệ: 0 đến 25
```

| Request header | Dữ liệu được yêu cầu | Giải thích |
|---|---|---|
| `Range: bytes=0-4` | `abcde` | 5 byte đầu, vị trí 0 đến 4 |
| `Range: bytes=5-9` | `fghij` | 5 byte tiếp theo |
| `Range: bytes=10-` | `klmnopqrstuvwxyz` | Từ byte 10 đến hết |
| `Range: bytes=-5` | `vwxyz` | **5 byte cuối**, không phải “vị trí -5” |
| `Range: bytes=0-0` | `a` | 1 byte đầu tiên |
| `Range: bytes=0-4,10-13` | `abcde` và `klmn` | Yêu cầu **hai phạm vi** |

### Các dạng cú pháp cần nhớ

```http
Range: bytes=0-499
Range: bytes=500-
Range: bytes=-500
Range: bytes=0-99,900-999
```

Các dạng trên lần lượt là:

1. **`first-last`:** Bắt đầu từ `first`, kết thúc ở `last`, **tính cả `last`**. Số byte nếu hợp lệ và nằm trong biểu diễn là `last - first + 1`.
2. **`first-`:** Từ byte `first` đến hết biểu diễn.
3. **`-suffixLength`:** Lấy **`suffixLength` byte cuối**. Nếu số lượng yêu cầu lớn hơn kích thước biểu diễn, có thể đáp ứng toàn bộ biểu diễn.
4. **Nhiều range:** Ngăn cách bằng dấu phẩy. Server có thể gửi nhiều phần trong body kiểu `multipart/byteranges` hoặc xử lý/gộp các phạm vi theo các quy tắc HTTP.

**Đơn vị là byte, không phải ký tự Unicode.** Với văn bản UTF-8, một ký tự có thể chiếm nhiều byte; lấy một phần giữa chuỗi byte của ký tự có thể tạo dữ liệu không giải mã độc lập được. Khi xây dựng tính năng tiếp tục tải, hãy xử lý **byte của biểu diễn**, không dùng độ dài chuỗi JavaScript thay cho byte offset.

## 3. Phản hồi `206` cho một phạm vi

Giả sử server lưu một tài nguyên `/files/alphabet.txt` có nội dung ASCII `abcdefghijklmnopqrstuvwxyz`, tổng cộng **26 byte**. Client yêu cầu 5 byte đầu:

```http
GET /files/alphabet.txt HTTP/1.1
Host: static.example.test
Range: bytes=0-4
Accept-Encoding: identity

```

Server đáp ứng:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain; charset=utf-8
Content-Range: bytes 0-4/26
Content-Length: 5
Accept-Ranges: bytes
ETag: "alphabet-v1"

abcde
```

Giải nghĩa từng trường:

| Thành phần | Ý nghĩa |
|---|---|
| **`206 Partial Content`** | Server đang gửi **một phần** biểu diễn theo yêu cầu |
| **`Content-Range: bytes 0-4/26`** | Body mang byte **0 đến 4** trong biểu diễn dài **26 byte** |
| **`Content-Length: 5`** | Số byte của **body phản hồi hiện tại** (nếu có header này), không phải tổng tệp |
| **`Content-Type: text/plain`** | Media type của biểu diễn được gửi |
| **`Accept-Ranges: bytes`** | Server thông báo hỗ trợ byte ranges cho tài nguyên |
| **`ETag: "alphabet-v1"`** | Validator giúp client nhận diện phiên bản của biểu diễn |
| **`abcde`** | Đúng 5 byte dữ liệu được yêu cầu |

Nếu client đã có phần còn lại và cần ghép, nó phải đặt chính xác `abcde` vào vị trí `0..4` trong tệp kết quả. **Đừng suy ra tổng kích thước từ `Content-Length` khi nhận `206`**; tổng kích thước nằm ở phần sau dấu `/` của `Content-Range` khi server biết độ dài đầy đủ.

### Cách đọc `Content-Range`

Cú pháp cơ bản cho byte range là:

```text
Content-Range: bytes <first>-<last>/<complete-length>
```

Ví dụ:

```http
Content-Range: bytes 500-999/2000
```

Điều này nói: response đang mang **500 byte** từ vị trí `500` đến `999` của một biểu diễn dài **2.000 byte**. Dấu `/` phân cách **phần được gửi** và **kích thước toàn bộ**; `Content-Range` không dùng cú pháp `Range: bytes=...` của request.

Nếu kích thước đầy đủ chưa biết trong tình huống được phép, phần độ dài có thể là `*`, ví dụ `Content-Range: bytes 0-99/*`; client không được tự suy ra tổng kích thước bằng `100`. Trong một phản hồi byte range hợp lệ, vị trí đầu không được lớn hơn vị trí cuối, và vị trí cuối phải nhỏ hơn độ dài đầy đủ nếu độ dài đã biết.

### Minh họa vị trí byte

```text
Biểu diễn đầy đủ (26 byte):
abcdefghij klmnopqrst uvwxyz
0123456789 0123456789 012345

Range: bytes=10-14
                  ↓
                   klmno

Response:
206 Partial Content
Content-Range: bytes 10-14/26
Body: klmno
```

Các khoảng vị trí trong bản gốc bắt đầu từ 0, nên byte `10` là ký tự `k`. Cách ghi rõ chỉ số này giúp tránh lỗi *off-by-one* khi cắt tệp và ghép các phần tải về.

## 4. Nếu server không gửi `206` thì sao?

Gửi `Range` **không buộc server luôn trả `206`**. Client cần xử lý cả response toàn bộ và lỗi phạm vi.

| Trạng thái | Khi nào gặp? | Client nên làm gì? |
|---|---|---|
| **`206 Partial Content`** | Server đáp ứng một hoặc nhiều range | Đọc `Content-Range` hoặc cấu trúc multipart rồi đặt byte đúng vị trí |
| **`200 OK`** | Server không hỗ trợ hoặc **bỏ qua `Range`**; cũng có thể trả toàn bộ khi điều kiện `If-Range` không đạt | Xử lý như **biểu diễn đầy đủ**, không nối bừa vào phần tải trước |
| **`416 Range Not Satisfiable`** | Không có range nào phù hợp với độ dài biểu diễn, hoặc server từ chối tập range bất hợp lý | Đọc `Content-Range: bytes */N` nếu có; tính lại phạm vi |
| **`304 Not Modified`** | Request `GET` có điều kiện thích hợp được đánh giá thành công trước khi áp dụng range | Tái sử dụng bản cache phù hợp, không mong body range mới |
| **`404`, `403`, `5xx`, v.v.** | Có lỗi khác khi truy cập tài nguyên | Xử lý theo mã lỗi đó, không coi là một đoạn dữ liệu |

Trong HTTP, `Range` chỉ thay đổi ý nghĩa của `GET`; server **phải bỏ qua `Range` trên method khác**. Với `HEAD`, client chỉ yêu cầu metadata nên đừng trông đợi `206` để lấy body.

### Server trả `200 OK` khi nhận `Range`

```http
GET /files/alphabet.txt HTTP/1.1
Host: static.example.test
Range: bytes=0-4

```

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 26

abcdefghijklmnopqrstuvwxyz
```

Đây là một trường hợp **hợp lệ** khi server quyết định không đáp ứng range. Client phải hiểu body là **toàn bộ biểu diễn**, không phải 5 byte đầu tiên, dù request đã gửi `Range`.

Header `Accept-Ranges: bytes` là dấu hiệu server có khả năng hỗ trợ byte ranges, nhưng **không phải bảo đảm mọi request range sẽ nhận `206`**. Server có thể bỏ header này mà vẫn hỗ trợ range; `Accept-Ranges: none` thể hiện phía server không hỗ trợ range cho tài nguyên đó. Client có thể gửi `Range` ngay cả khi chưa từng thấy `Accept-Ranges`.

## 5. `416 Range Not Satisfiable`: phạm vi không thỏa mãn

Với tệp 26 byte, byte cuối có chỉ số `25`. Nếu client yêu cầu byte thứ `26` trở đi:

```http
GET /files/alphabet.txt HTTP/1.1
Host: static.example.test
Range: bytes=26-

```

Server có thể phản hồi:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */26
Content-Length: 0

```

Trong `416`, `Content-Range: bytes */26` **không phải một đoạn đã trả**. Dấu `*` trước dấu `/` cho biết không có byte range được gửi; `26` là **tổng độ dài biểu diễn**. Client có thể dùng thông tin này để phát hiện phần đã tải có thể đã đủ, hoặc tệp đã đổi kích thước, nhưng phải kiểm tra thêm validator trước khi kết luận dữ liệu cũ là đúng.

`416` còn có thể xuất hiện khi một bộ range quá phức tạp, nhiều range nhỏ hoặc chồng lấp bị server từ chối theo chính sách bảo vệ tài nguyên. Điều đó khác với một `GET` hợp lệ chỉ đơn giản yêu cầu đoạn ngoài kích thước tệp. Đừng viết logic client theo giả định `416` luôn chỉ có một nguyên nhân.

## 6. Nhiều phạm vi trong một request: `multipart/byteranges`

Client có thể yêu cầu nhiều đoạn của cùng một biểu diễn:

```http
GET /files/alphabet.txt HTTP/1.1
Host: static.example.test
Range: bytes=0-3,10-13

```

Nếu server trả **hai đoạn riêng biệt**, body thường được đóng gói dưới dạng `multipart/byteranges`. Ví dụ minh họa dưới đây có **hai phần**, mỗi phần mang `Content-Range` của riêng mình:

```http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=part_001
Accept-Ranges: bytes

--part_001
Content-Type: text/plain
Content-Range: bytes 0-3/26

abcd
--part_001
Content-Type: text/plain
Content-Range: bytes 10-13/26

klmn
--part_001--
```

Điểm cần nhớ:

1. **Mỗi phần** có headers riêng, đặc biệt là `Content-Range`; parser phải xử lý *boundary* của multipart, không đọc cả body như một chuỗi text đơn.
2. Với **multipart/byteranges**, server **không được gửi `Content-Range` ở phần headers cấp cao của response**; thông tin range nằm trong từng phần.
3. Server có thể **gộp** các range gần nhau hoặc chồng lấp để giảm chi phí, nên client không nên giả định luôn nhận đúng số phần và đúng thứ tự như danh sách đã yêu cầu.
4. Nếu chỉ trả **một range**, response `206` thông thường dùng một `Content-Range` ở headers cấp cao và body là bytes trực tiếp, không cần multipart.
5. Phần body multipart còn chứa dấu phân cách và headers từng phần. `Content-Length` ở cấp response nếu được cung cấp phải đo **toàn bộ body multipart** (cả phần phân cách và headers), không phải tổng số byte dữ liệu hữu ích.

Ví dụ chỉ minh họa cấu trúc; các dòng xuống hàng trong `multipart` thực tế được phân tách theo quy tắc framing MIME/HTTP tương ứng. Một client tải tệp lớn thường dễ triển khai và kiểm soát hơn khi lấy **một range liên tiếp mỗi request**; dùng nhiều range khi thực sự có nhu cầu.

## 7. `If-Range`: tiếp tục tải mà không ghép nhầm phiên bản

Một nguy cơ lớn của tải từng phần là **tài nguyên thay đổi giữa hai lần tải**. Giả sử client đã lưu 1 MiB đầu của video phiên bản A; trong lúc mất kết nối, server thay tệp bằng phiên bản B. Nếu client chỉ yêu cầu phần còn lại và ghép thẳng vào phần cũ, kết quả có thể bị hỏng.

`If-Range` cho phép nói: **“Chỉ gửi đoạn range nếu biểu diễn vẫn trùng phiên bản tôi đã biết; nếu không, hãy gửi lại toàn bộ biểu diễn.”**

### Bước 1 — Nhận bản đầu tiên cùng validator

```http
HTTP/1.1 200 OK
Content-Type: video/mp4
Accept-Ranges: bytes
Content-Length: 8000000
ETag: "video-v3"

[8.000.000 byte của biểu diễn, được lược bỏ trong ví dụ]
```

Giả sử client đã lưu được 1.000.000 byte đầu của biểu diễn đó và cần nối tiếp.

### Bước 2 — Gửi `Range` cùng `If-Range`

```http
GET /media/video.mp4 HTTP/1.1
Host: static.example.test
Range: bytes=1000000-
If-Range: "video-v3"
Accept-Encoding: identity

```

**Nhánh A — validator còn khớp:** Server có thể gửi phần còn lại:

```http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Content-Range: bytes 1000000-7999999/8000000
Content-Length: 7000000
ETag: "video-v3"

[7.000.000 byte còn lại, được lược bỏ trong ví dụ]
```

Client chỉ ghép sau khi xác nhận phạm vi bắt đầu đúng vị trí `1.000.000`, tổng độ dài hợp lệ, validator và cách biểu diễn phù hợp.

**Nhánh B — validator không khớp:** Server bỏ qua range và gửi biểu diễn **đầy đủ**:

```http
HTTP/1.1 200 OK
Content-Type: video/mp4
ETag: "video-v4"
Content-Length: 8200000

[8.200.000 byte của phiên bản mới, được lược bỏ trong ví dụ]
```

Khi nhận `200`, client phải **bắt đầu lại dữ liệu tệp từ đầu** bằng phiên bản mới, không được nối vào phần cũ.

### Quy tắc validator cho `If-Range`

- `If-Range` chấp nhận một **strong ETag** hoặc **HTTP-date** thích hợp. **Không dùng weak ETag** như `W/"video-v3"` trong `If-Range`: weak validator không đủ bảo đảm hai phiên bản có byte trùng nhau.
- Với `If-Range` dựa trên HTTP-date, cần tuân thủ điều kiện về validator thời gian đủ mạnh; dùng strong ETag khi có thể là cách dễ hiểu hơn.
- `If-Range` chỉ có ý nghĩa khi đi cùng `Range`; nó **không thay thế** cơ chế `If-None-Match` dùng cho kiểm tra cache.
- Khi server xác định request `GET` không được trả `200` do điều kiện HTTP khác, các điều kiện được đánh giá theo thứ tự quy định trước khi xử lý `Range`.

### `If-Range` khác `If-None-Match`

| Header trong request | Câu hỏi client đang hỏi | Kết quả có thể gặp |
|---|---|---|
| `If-None-Match: "video-v3"` | “Nếu biểu diễn không thay đổi, tôi có thể dùng lại bản cache chứ?” | `304 Not Modified` nếu điều kiện áp dụng và biểu diễn không đổi; nếu đổi, server có thể trả `200` |
| `Range: bytes=1000000-` + `If-Range: "video-v3"` | “Nếu biểu diễn vẫn là phiên bản v3, cho tôi phần còn lại; nếu khác, gửi toàn bộ.” | `206` nếu match và range được đáp ứng; `200` nếu validator không match |

Đây là **hai luồng khác nhau**: `304` giúp **dùng lại biểu diễn đã cache**, còn `206` giúp **nhận thêm byte của cùng biểu diễn**.

## 8. `Content-Encoding`, nội dung được đàm phán và phạm vi byte

Range byte được tính trên **biểu diễn đã được chọn**. Nếu server áp dụng content coding như `gzip`, phạm vi byte liên quan đến **dãy byte của biểu diễn đã mã hóa**, không đơn giản là các ký tự hoặc byte gốc sau giải nén. Một số HTTP client còn tự động giải nén khi chuyển body cho ứng dụng, nên độ dài `arrayBuffer` mà code thấy có thể khác với phạm vi được khai báo trên đường truyền.

Ví dụ với tệp văn bản:

```http
GET /files/log.txt HTTP/1.1
Host: static.example.test
Range: bytes=0-999
Accept-Encoding: gzip

```

Nếu server chọn biểu diễn có `Content-Encoding: gzip`, các byte offset trong `Content-Range` áp dụng cho **biểu diễn nén**, không phải vị trí byte của text sau giải nén. Để thuận lợi khi kiểm tra với `curl` hoặc client điều khiển được header này, có thể đề nghị `Accept-Encoding: identity` và đối chiếu với tệp không nén.

**Lưu ý:** Trong browser, JavaScript không được tự ý đặt một số request headers như `Accept-Encoding` qua `fetch`; trình duyệt quản lý việc thương lượng và giải mã nội dung. Vì thế việc ghép byte để tạo tệp hoàn chỉnh phải được thiết kế phù hợp với dữ liệu **thực sự được client nhận**, encoding và validator, không chỉ lấy các offset trong response rồi nối mù quáng.

Các headers liên quan:

| Header | Vai trò trong bài toán range |
|---|---|
| `Range` (request) | Chỉ định byte ranges muốn lấy |
| `If-Range` (request) | Chỉ lấy từng phần khi validator còn phù hợp |
| `Accept-Ranges` (response) | Quảng bá khả năng hỗ trợ range unit, thường là `bytes` |
| `Content-Range` (response) | Xác nhận byte đầu/cuối và độ dài biểu diễn trong `206` một phần hoặc `416` |
| `Content-Length` (response) | Số byte của **body phản hồi**, nếu được cung cấp |
| `Content-Encoding` | Cho biết content coding của biểu diễn, ảnh hưởng ý nghĩa byte offset |
| `ETag` / `Last-Modified` | Metadata để xác minh phiên bản biểu diễn |
| `Vary` | Giúp cache phân biệt biến thể theo `Accept-Encoding` hoặc header chọn biểu diễn khác |
| `Cache-Control` | Quy định lưu/tái sử dụng response, cần xét cùng các quy tắc về partial response |

Đàm phán nội dung (*content negotiation*) có thể khiến cùng một URL tạo ra nhiều biểu diễn. Nếu biểu diễn thay đổi theo `Accept-Encoding`, `Accept-Language` hoặc `Accept`, phải bảo đảm các range ghép lại thuộc **cùng một biểu diễn**, không lẫn dữ liệu giữa các biến thể.

## 9. Cache và tính toàn vẹn khi ghép các đoạn

Response `206` có thể tham gia HTTP cache theo các điều kiện của chuẩn cache. Cache có thể lưu từng phần và về sau kết hợp các phần thành một biểu diễn đầy đủ, **nhưng phải bảo đảm các đoạn tương thích và cùng một phiên bản**.

Ví dụ client tải hai đoạn:

```text
Lần 1: 206, Content-Range: bytes 0-499/1000,   ETag: "file-v7"
Lần 2: 206, Content-Range: bytes 500-999/1000, ETag: "file-v7"
```

Nếu cả hai đoạn thuộc **cùng một biểu diễn, cùng strong validator, cùng content coding** và các điều kiện kết hợp khác được thỏa mãn, có thể ghép chúng thành 1.000 byte theo thứ tự. Nếu lần 2 mang `ETag: "file-v8"`, **không được ghép** chỉ vì hai đoạn có vẻ liên tiếp. Một tệp hỏng đôi khi vẫn có đúng kích thước nhưng chứa hai phiên bản khác nhau.

Các bước kiểm tra thực tế khi tải xuống nhiều phần:

1. Xác thực `206` và `Content-Range`; đối chiếu phạm vi thực nhận với vị trí muốn tải.
2. Dùng **strong validator** hoặc cơ chế nhận diện phiên bản được API bảo đảm; bảo đảm các đoạn khớp cùng biểu diễn.
3. Kiểm tra content coding, kích thước và các vị trí bị trùng/lỗ hổng.
4. Chỉ công bố “đã tải xong” sau khi có đủ byte cần thiết và hoàn tất các kiểm tra toàn vẹn áp dụng.
5. Nếu đổi phiên bản hoặc server trả `200` cho request tiếp tục tải, hủy phần ghép không còn hợp lệ và tải lại biểu diễn thích hợp.

Với nội dung nhạy cảm, cần cân nhắc cache cá nhân/được chia sẻ: `Cache-Control: private` hay `no-store` có ý nghĩa khác nhau và cần dùng theo chính sách. Không tự suy đoán `206` “không được cache” hoặc “luôn cache được”; việc lưu trữ phụ thuộc các quy tắc cache HTTP, method, headers và validator.

## 10. Cách kiểm tra bằng `curl` và Developer Tools

Các URL dùng miền `example.test` là **minh họa**, cần thay bằng endpoint có thật. Khi tải tệp, `curl` có thể ghi kết quả ra tệp thay vì in byte nhị phân ra màn hình.

```bash
# Kiểm tra headers của tài nguyên. -I gửi HEAD, không tải body.
curl -I https://static.example.test/files/alphabet.txt

# Yêu cầu 5 byte đầu và xem headers + body.
curl -i -H 'Range: bytes=0-4' \
  -H 'Accept-Encoding: identity' \
  https://static.example.test/files/alphabet.txt

# Yêu cầu 5 byte cuối.
curl -i -H 'Range: bytes=-5' \
  https://static.example.test/files/alphabet.txt

# Gửi range nằm ngoài tệp, xem liệu server trả 416.
curl -i -H 'Range: bytes=26-' \
  https://static.example.test/files/alphabet.txt

# Chỉ tải một đoạn byte của tệp video và lưu body.
curl -D - -o video-part.bin -H 'Range: bytes=1000000-1999999' \
  https://static.example.test/media/video.mp4
```

`curl -D -` in response headers ra stdout, `-o video-part.bin` lưu body vào tệp. Nếu endpoint trả `200`, tệp `video-part.bin` có thể chứa **toàn bộ tài nguyên**, không phải đoạn được yêu cầu. Để xem chi tiết các trao đổi của kết nối, dùng `curl -v`. Lệnh `curl -r 0-4 URL` cũng là cách tiện để gửi byte range.

Trong tab **Network** của trình duyệt, kiểm tra **Request Headers → Range**, **Status → 206/200/416**, **Response Headers → Content-Range, Accept-Ranges, ETag, Content-Encoding**, kích thước tải và thông tin timing. Một số công cụ hiển thị kích thước **đã giải nén** và **truyền trên mạng** riêng biệt; cần nhận biết điều này khi đối chiếu byte offset.

### Ví dụ JavaScript: xử lý cả `206`, `200` và `416`

```js
async function readFirstHundredBytes(url) {
  const response = await fetch(url, {
    method: 'GET',
    headers: { Range: 'bytes=0-99' }
  });

  if (response.status === 206) {
    const contentRange = response.headers.get('Content-Range');
    if (!contentRange) {
      throw new Error('206 thiếu Content-Range theo hợp đồng byte range');
    }
    const payload = await response.arrayBuffer();
    return {
      mode: 'partial',
      contentRange,
      payload
    };
  }

  if (response.status === 200) {
    // Server có thể bỏ qua Range và trả toàn bộ biểu diễn.
    const payload = await response.arrayBuffer();
    return { mode: 'full', payload };
  }

  if (response.status === 416) {
    const description = response.headers.get('Content-Range');
    throw new Error('Range không thỏa mãn: ' + (description || 'unknown size'));
  }

  throw new Error('HTTP status không mong đợi: ' + response.status);
}
```

Đây là ví dụ **quan sát trạng thái**, không phải thư viện tải tệp song song đầy đủ. Nếu `url` khác origin, việc đọc header `Content-Range` trong JavaScript có thể cần server cho phép qua **CORS** và `Access-Control-Expose-Headers: Content-Range`. Trình duyệt có thể giải mã nội dung nén trước khi JavaScript thấy body; mã trên vì thế **không ghép byte theo offset** hay giả định `payload.byteLength` luôn bằng số byte mạng được truyền.

Nếu `fetch()` bị reject vì lỗi DNS, TLS, CORS, hủy request hoặc mất kết nối trước khi nhận response, client có thể **không nhận được mã trạng thái HTTP**. Đó là lỗi truyền tải hoặc chính sách truy cập, **không phải `206`**. Nếu nhận `206` nhưng việc đọc body bị ngắt giữa chừng, client cũng phải kiểm tra dữ liệu trước khi xem phần tải là hoàn chỉnh.

## 11. Lỗi phổ biến và cách xử lý

| Hiểu nhầm hoặc lỗi triển khai | Hậu quả | Cách xử lý |
|---|---|---|
| “`206` nghĩa là server chỉ xử lý một phần và còn làm việc tiếp.” | Nhầm với `202 Accepted` | `206` là **nội dung từng phần đã được trả** của một biểu diễn; `202` là nhận việc chưa hoàn tất |
| “`bytes=0-499` có 499 byte.” | Sai kích thước và hở/lặp byte khi ghép | Khoảng có **500 byte** vì tính cả điểm cuối |
| “`Content-Length` của `206` là kích thước toàn bộ tệp.” | Tính sai tiến trình download | Dùng `Content-Range` để xác định độ dài đầy đủ nếu biết |
| “`Range` luôn khiến server trả `206`.” | Client xử lý sai `200` toàn bộ | Luôn nhánh xử lý riêng cho `200` và `416` |
| “`206` lúc nào cũng có một `Content-Range` ở header cấp response.” | Parser lỗi với nhiều đoạn | Với `multipart/byteranges`, `Content-Range` nằm trong **từng phần** |
| “Nối các đoạn dựa vào vị trí là đủ.” | Có thể ghép hai phiên bản khác nhau | Kiểm tra strong ETag/`If-Range`, content coding và vị trí |
| “`Range: bytes=-500` là byte âm.” | Đọc nhầm cú pháp | Đây là **500 byte cuối** |
| “Range tính theo ký tự trong text UTF-8.” | Cắt gãy ký tự nhiều byte | Range tính theo **byte của biểu diễn được chọn** |
| “Có `206` thì có thể trích đúng 100 byte sau khi browser tự giải nén.” | Sai khi content coding và giải nén thay đổi số byte thấy được | Xét `Content-Encoding` và cách client xử lý dữ liệu |
| “`416` là lỗi mạng hoặc server crash.” | Debug sai tầng | `416` là **HTTP response hợp lệ** về phạm vi; lỗi DNS/TCP/TLS có thể không có status |
| “`206` không liên quan cache.” | Bỏ qua nguy cơ ghép dữ liệu cũ | Dùng validator và quy tắc cache cho partial response |

### Lưu ý phía server: bảo vệ tài nguyên

Các request chứa **rất nhiều range nhỏ, trùng lặp hoặc chồng lấp** có thể tiêu tốn CPU, bộ nhớ và băng thông khi server tạo multipart. Server có thể áp dụng giới hạn hợp lý, từ chối tập range bất hợp lý, gộp các đoạn gần nhau hoặc bỏ qua `Range` để trả `200` theo quy tắc giao thức. Một ứng dụng không nên giả định bất kỳ danh sách range nào cũng phải được đáp ứng nguyên dạng.

Khi phát `206`, server cần tính chính xác offset trên **biểu diễn đã chọn**, mô tả headers nhất quán và kiểm soát việc đọc byte, tránh rò rỉ dữ liệu ngoài phạm vi tài nguyên được phép truy cập. Việc cho phép tải từng phần **không bỏ qua xác thực và phân quyền**.

## 12. Tình huống tự kiểm tra

**Tình huống 1 — Đếm byte:** Một tệp có 1.000 byte, client gửi `Range: bytes=500-999`. Nếu được đáp ứng, `Content-Range` và số byte body là bao nhiêu?

**Đáp án:** `Content-Range: bytes 500-999/1000`, body chứa **500 byte**.

**Tình huống 2 — Lấy cuối tệp:** Tệp `abcdefghijklmnopqrstuvwxyz` có 26 byte. `Range: bytes=-4` yêu cầu gì?

**Đáp án:** 4 byte cuối, tức `wxyz` (vị trí `22..25`).

**Tình huống 3 — Server bỏ qua Range:** Client xin `bytes=0-9` nhưng nhận `200 OK` và body 2 MiB. Có thể xem 10 byte đầu của body là toàn bộ phản hồi không?

**Đáp án:** Không. Server trả **biểu diễn đầy đủ**; `200` không được coi là `206`. Ứng dụng cần xử lý hoặc bỏ kết quả theo logic phù hợp.

**Tình huống 4 — Tệp đổi phiên bản:** Client có 1 MiB đầu với `ETag: "A"`, gửi `Range` cùng `If-Range: "A"`, nhưng server hiện dùng ETag `"B"`. Client cần chờ mã gì?

**Đáp án:** Server sẽ bỏ qua `Range` do validator không khớp và có thể trả `200 OK` với **toàn bộ** biểu diễn mới; không ghép thêm vào 1 MiB của phiên bản A.

**Tình huống 5 — Yêu cầu ngoài kích thước:** Tệp 26 byte, request `Range: bytes=99-`. Nếu server dùng `416`, header thông báo độ dài có thể là gì?

**Đáp án:** `Content-Range: bytes */26`.

**Tình huống 6 — Nhiều đoạn:** Client yêu cầu `bytes=0-3,10-13`, server trả `206` với `Content-Type: multipart/byteranges`. Có thể trích body trực tiếp và ghi liên tiếp thành tệp gốc không?

**Đáp án:** Không. Body chứa **boundary** và headers của từng phần; client phải parse các phần, lấy `Content-Range` riêng rồi đặt dữ liệu đúng offset.

**Tình huống 7 — HTTP/2/3:** Một client dùng HTTP/2 gửi `Range` và thấy `:status` là `206`. Có phải server thiếu status line nên response không chuẩn?

**Đáp án:** Không. HTTP/2/3 dùng pseudo-header `:status`, không truyền status line `HTTP/1.1 206 Partial Content`. Ngữ nghĩa `206` vẫn áp dụng.

## 13. Tóm tắt cách nhận diện và xử lý

Đọc một phản hồi cho range request theo thứ tự:

1. **Method, URL và Range:** Request có phải `GET`? `Range` chọn byte nào, dựa trên phiên bản biểu diễn nào?
2. **Status code:** `206` là dữ liệu từng phần; `200` là biểu diễn đầy đủ; `416` là phạm vi không thỏa mãn; mã lỗi khác cần được xử lý riêng.
3. **Headers của response:** Với `206` một phần, đọc `Content-Range`; với nhiều phần, đọc `multipart/byteranges`; kiểm tra `ETag`, `Content-Encoding`, `Content-Type` và cache directives.
4. **Body:** Kiểm tra dữ liệu thực tế đã nhận, đặt đúng byte offset; không nhầm `Content-Length` với độ dài toàn bộ tài nguyên.
5. **Kết nối và độ tin cậy:** Nếu quá trình tải bị ngắt hoặc tệp đổi phiên bản, tiếp tục tải một cách có kiểm soát bằng `If-Range`/validator phù hợp.

**`206 Partial Content` cho phép giao tiếp client–server hiệu quả khi chỉ cần một phần biểu diễn**, nhưng lợi ích chỉ có được khi client và server thống nhất về **byte range, phiên bản tài nguyên, headers và cách khôi phục sau lỗi**.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, `206 Partial Content](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.7): ngữ nghĩa response một phần và multipart.
- [RFC 9110 — Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.2), [Content-Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-14.4), [If-Range](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.5): cú pháp phạm vi, mô tả kết quả và kiểm tra phiên bản.
- [RFC 9110 — `416 Range Not Satisfiable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.17): trường hợp range không thỏa mãn và mô tả độ dài biểu diễn.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): lưu, xác thực lại và kết hợp các phản hồi từng phần.
- [MDN — HTTP Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests): giải thích thực hành về tải một phần và tiếp tục tải.
