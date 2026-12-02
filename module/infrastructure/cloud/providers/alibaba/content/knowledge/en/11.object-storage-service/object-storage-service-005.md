# Tính toàn vẹn dữ liệu và kiểm tra checksum

## 1. Bài toán: tải tệp thành công có đồng nghĩa tệp còn nguyên vẹn?

Một ứng dụng bán hàng tải ảnh sản phẩm lên **Object Storage Service (OSS)**. Backend trả HTTP 200, lưu object key vào RDS, rồi cho người dùng tải ảnh về. Nhưng điều gì bảo đảm số byte mà người dùng nhận **đúng với số byte người bán đã cung cấp**? Nếu ứng dụng đưa nhầm bản ảnh, upload bị thay đổi, một đoạn của multipart bị sai, hoặc hai người cùng ghi vào một object key, chỉ nhìn mã HTTP thành công sẽ không đủ chứng minh tính toàn vẹn mong đợi.

**Data integrity (tính toàn vẹn dữ liệu)** trả lời câu hỏi: *dữ liệu ở đích có đúng với dữ liệu được tin cậy ở nguồn hay không?* **Checksum** là giá trị tính từ các byte dữ liệu để phát hiện thay đổi. Trên Alibaba Cloud OSS, các cơ chế tiêu biểu gồm **ETag**, **Content-MD5** và **CRC64-ECMA**. Khi cần xác minh đầu cuối giữa hệ thống độc lập, ứng dụng còn có thể giữ **SHA-256** trong một manifest/metadata đáng tin cậy.

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng ứng dụng Alibaba Cloud từ tài khoản và RAM, VPC, ECS, OSS, database đến container, serverless, sự kiện, bảo mật, giám sát và quản lý chi phí. Bài thuộc chương **Object Storage Service** và tập trung vào khả năng chứng minh một object được **upload, lưu trữ, tải về và xử lý** đúng nội dung dự kiến.

Sau bài học, bạn có thể:

1. Phân biệt **data integrity**, tính xác thực (*authenticity*), tính bền vững (*durability*), mã hóa và kiểm soát quyền truy cập.
2. Giải thích chính xác khi nào **ETag** có thể tương ứng MD5 và vì sao không được coi ETag là checksum toàn bộ file trong mọi trường hợp.
3. Gửi **Content-MD5** đúng định dạng **Base64 của 16 byte MD5**, không nhầm với chuỗi hex.
4. Đọc và đối chiếu header **`x-oss-hash-crc64ecma`** khi upload/download, kể cả các ngoại lệ của multipart, copy và range download.
5. Thiết kế kiểm tra từng part, kết quả ghép cuối cùng, file tải về và file được chuyển đổi định dạng.
6. Dùng versioning, SHA-256 manifest và policy thích hợp để tránh so nhầm phiên bản hoặc ghi đè dữ liệu.
7. Điều tra lỗi **`InvalidDigest`**, CRC mismatch, object khác nội dung dự kiến và sự cố liên quan đến SDK.
8. Xây dựng checklist, bài thực hành và chiến lược giám sát cho ứng dụng trên ECS/ACK/Function Compute.

**Phạm vi:** checksum và tính toàn vẹn của **object bytes**. Ví dụ chỉ sử dụng dữ liệu giả lập và bucket sandbox đã được phép; bài không tự tạo, sửa hay xóa object thật.

## 2. Phân biệt những tính chất thường bị trộn lẫn

| Tính chất | Câu hỏi | Cơ chế tiêu biểu | Điều nó **không** đảm bảo |
| --- | --- | --- | --- |
| **Integrity** | Byte có thay đổi ngoài ý định không? | MD5 theo request, CRC64, SHA-256 đầu cuối | Không chứng minh ai tạo dữ liệu nếu checksum cũng có thể bị giả |
| **Authenticity** | Dữ liệu có do đúng chủ thể phát hành? | Chữ ký số/MAC và khóa tin cậy | Không tự đảm bảo dữ liệu luôn còn sẵn |
| **Confidentiality** | Người không có quyền có đọc được không? | TLS, SSE-KMS/SSE-OSS hoặc mã hóa phía client | Không tự ngăn upload sai nội dung |
| **Durability** | Dữ liệu có được duy trì trước lỗi phần cứng? | Cơ chế lưu trữ nhiều bản/phục hồi của OSS | Không bảo vệ khỏi thao tác overwrite/delete hợp lệ |
| **Availability** | Dịch vụ có truy cập được lúc cần không? | SLA, backup, replication, CDN, kế hoạch DR | Không chứng minh file tải về đúng nội dung |
| **Authorization** | Ai được đọc/ghi/xóa object? | RAM, bucket policy, STS, signed URL | Không phát hiện lỗi byte trong luồng tải |

Ví dụ: kẻ tấn công có quyền ghi có thể thay **cả object lẫn checksum do chính hắn cung cấp**. Việc hai giá trị khớp chỉ chứng tỏ chúng nhất quán với nhau; **không** chứng tỏ object được xuất bản bởi chủ thể hợp pháp. Dữ liệu cần chống sửa đổi có chủ đích phải dùng chữ ký số hoặc MAC mà khóa không do người ghi object kiểm soát.

OSS cung cấp **atomic object operations** và **strong consistency**: sau khi một PUT thành công, các lần GET theo cùng key có thể đọc object mới, không nhìn thấy một object đang ghi dở. Tuy nhiên, mạnh về consistency không có nghĩa client upload đúng file mà nghiệp vụ định gửi. Vì thế vẫn phải kiểm tra checksum và quản lý version.

## 3. Checksum được tính từ những byte nào?

Một checksum chỉ có nghĩa khi hai phía tính trên **cùng dãy byte, cùng thuật toán, cùng thứ tự**:

~~~text
File nguồn A
  ├─ byte 0 .. n-1 ───────> hash(A) = H_A
  └─ upload tới OSS ──────> object có byte B
                                  ↓
                            hash(B) = H_B

Điều kiện toàn vẹn theo thuật toán: H_A == H_B.
~~~

Không so hash của file ảnh PNG gốc với hash của ảnh đã **resize thành JPEG**, vì chính công đoạn biến đổi đã tạo dữ liệu mới. Khi có mã hóa, nén, chuyển dòng CRLF→LF hoặc chuyển encoding UTF-8, phải định nghĩa rõ đang hash *plaintext*, *ciphertext*, *HTTP payload* hay *file sau khi xử lý*.

Ví dụ:

- `photo.png` trước upload và `GET /photo.png` dạng nguyên bản: có thể kỳ vọng checksum giống nhau.
- `photo.png?x-oss-process=image/resize,w_800`: nội dung đã được xử lý khác file gốc; phải kiểm tra theo **checksum biến thể** nếu yêu cầu.
- `Content-Encoding: gzip`: SDK/client có thể tự giải nén nội dung khi đọc; so checksum trên đúng byte stream do OSS tính.
- Multipart: thứ tự ghép phải theo **partNumber**, không theo thời gian request hoàn tất.

### 3.1. Hash không phải kích thước file

`Content-Length` giúp phát hiện sai số byte nhưng **không phát hiện** trường hợp hai tệp cùng độ dài, khác nội dung. Tên file, MIME type, timestamp hay object key cũng không thay thế checksum.

## 4. So sánh ETag, Content-MD5, CRC64 và SHA-256

| Phương pháp | Từ đâu có giá trị? | Phạm vi dùng đúng | Giới hạn chính |
| --- | --- | --- | --- |
| **ETag** | Metadata/response của OSS | Nhận diện phiên bản nội dung, điều kiện HTTP | **Không luôn là MD5 của whole object**; khác theo phương thức tạo object |
| **Content-MD5** | Client gửi **request header** (Base64 MD5 của body) | OSS tự tính lại để từ chối upload/request body sai | MD5 yếu về chống tấn công va chạm; từng request hoặc từng part, không mặc nhiên chứng minh whole object |
| **CRC64-ECMA** | OSS tính và trả **`x-oss-hash-crc64ecma`** khi hỗ trợ | So sánh byte client/server cho upload, download toàn object | Không dùng làm chữ ký bảo mật; không có trong một số object/operation; Range GET không thể so CRC của fragment với CRC cả object |
| **SHA-256** | Ứng dụng tự tính từ file nguồn hoặc đã tải về | Manifest đáng tin cậy, kiểm tra dữ liệu đầu cuối | OSS **không tự xác minh một `sha256` do ứng dụng lưu** nếu không thiết kế kiểm chứng riêng |
| **Digital signature / HMAC** | Người phát hành và hệ thống kiểm tra với khóa tin cậy | Chứng minh nguồn phát hành và phát hiện sửa đổi có chủ đích | Cần quản lý khóa, canonicalization và bản ghi đáng tin |

**Mẹo ghi nhớ:** **ETag để nhận diện thay đổi**, **Content-MD5 để OSS kiểm tra request body**, **CRC64 để đối chiếu truyền tải**, **SHA-256 để ứng dụng kiểm tra nguồn-đích**, và **chữ ký số để xác thực nguồn gốc**. Có thể kết hợp nhiều lớp, không cần chọn đúng một.

### 4.1. MD5 và CRC64 không phải cơ chế bảo mật chống đối thủ

CRC64 là **mã phát hiện lỗi** (cyclic redundancy check) dùng tốt cho lỗi vô ý khi truyền. MD5 có các điểm yếu mật mã học và không nên dùng làm bằng chứng độc lập rằng file không bị đối thủ sửa. Với nội dung có yêu cầu pháp lý hoặc chuỗi cung ứng phần mềm, dùng **SHA-256 từ nguồn tin cậy** và chữ ký số/MAC nếu cần tính xác thực.

## 5. ETag: điều nên và không nên suy luận

ETag xuất hiện trong HTTP response và có thể truy vấn bằng **HeadObject/GetObject**. Theo tài liệu OSS **Data Consistency Verification**:

- Với object tạo bằng **PutObject** thông thường, ETag là **MD5 của nội dung object**.
- Với object tạo bởi **các cách khác** (đặc biệt Multipart Upload và một số thao tác copy/append), ETag được tạo theo thuật toán của dịch vụ và **không được coi là MD5 của toàn bộ file**.
- Dùng ETag để phát hiện thay đổi object hoặc với conditional HTTP operations khi được hỗ trợ; **không** dùng giả định ETag luôn bằng `md5sum(file)`.

| Trường hợp | Có thể so ETag với MD5 của file gốc? | Cách kiểm tra đáng tin hơn |
| --- | --- | --- |
| PutObject thông thường, đúng bytes, không biến đổi | Theo tài liệu, có thể trong điều kiện được hỗ trợ | Content-MD5 và/hoặc CRC64/SHA-256 |
| Multipart upload 10 part | **Không**: ETag whole object không phải MD5 whole file | CRC64 whole object khi có, SHA-256 sau tải lại |
| AppendObject | **Không suy luận** | CRC64 và đối chiếu dữ liệu app |
| CopyObject/UploadPartCopy | **Không suy luận** | Đối chiếu checksum thực hoặc tải về/hash |
| Object được xử lý ảnh/video ở URL truy cập | **Không suy luận** theo ETag object gốc | Checksum của chính nội dung biến đổi |

Một ETag giống nhau **không được dùng thay chữ ký nguồn phát hành**. Đặc biệt, **`ETag` là chuỗi định danh, không phải định nghĩa hợp đồng toàn vẹn end-to-end cho mọi upload path**.

### 5.1. Lỗi thực tế: validator kiểm tra sai multipart

~~~text
file-local.zip       : MD5 = 8fa...c1b (ví dụ)
OSS multipart object : ETag = "f43...-8" (ví dụ trình bày)

So trực tiếp ETag với MD5:
  "khác nhau" → KHÔNG chứng minh dữ liệu hỏng.

Phải chọn checksum hỗ trợ cho whole object hoặc
download lại đúng version rồi tính SHA-256.
~~~

Không nên viết quy tắc “ETag có dấu `-` thì hỏng file” hoặc “bỏ hậu tố `-8` là MD5”. Đó không phải thuật toán kiểm tra toàn vẹn của OSS.

## 6. Content-MD5: để OSS đối chiếu nội dung request

Với **PutObject**, client có thể thêm header:

~~~http
PUT /documents/report.pdf HTTP/1.1
Host: example-bucket.oss-ap-southeast-1.aliyuncs.com
Content-Type: application/pdf
Content-MD5: <Base64 của MD5 trên đúng byte request body>
Authorization: <thông tin ký request được SDK tạo>

<bytes của report.pdf>
~~~

**`Content-MD5` không phải chuỗi MD5 hex 32 ký tự.** Quy trình:

1. Tính MD5 trên **byte thực tế** sẽ gửi.
2. Kết quả là 16 byte (128 bit).
3. Mã hóa **16 byte đó** bằng **Base64**, đưa vào `Content-MD5`.
4. OSS tự tính lại MD5 từ body đã nhận; nếu không khớp, trả lỗi **`InvalidDigest`** và request không hoàn tất thành công.

> Ví dụ HTTP trên là minh họa cấu trúc; không gửi request thô với placeholder Authorization. Trong ứng dụng thật hãy dùng SDK V4 signature, STS/RAM role và đúng endpoint của bucket.

### 6.1. Phân biệt ba chuỗi thường gặp

~~~text
Input: chuỗi văn bản UTF-8 "hello"

MD5 dạng hex:
  5d41402abc4b2a76b9719d911017c592

Content-MD5 (Base64 của 16 byte MD5):
  XUFAKrxLKna5cZ2REBfFkg==

SHA-256 dạng hex:
  2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824
~~~

Nếu file chứa dấu newline `hello\n` hoặc khoảng trắng thừa, các giá trị trên thay đổi. Vì vậy phải phân biệt **nội dung văn bản nhìn thấy** và **byte được hash**.

### 6.2. Content-MD5 áp dụng trong multipart như thế nào?

Khi upload nhiều part, client có thể đặt MD5 trên **từng UploadPart** để OSS kiểm tra part tương ứng. **`Content-MD5` của CompleteMultipartUpload (nếu gửi)** chỉ xác minh **body XML của request hoàn tất**, không xác minh tổng các byte của object sau ghép.

Nói cách khác:

~~~text
UploadPart 1 + MD5(part1) → kiểm tra part1
UploadPart 2 + MD5(part2) → kiểm tra part2
...
CompleteMultipartUpload + MD5(XML) → kiểm tra body XML

Không có bước nào ở trên tự biến MD5(XML)
thành MD5 của tệp hoàn chỉnh.
~~~

OSS cũng có hỗ trợ MD5 verification ở các thao tác khác theo tài liệu, nhưng header/body cụ thể phụ thuộc operation. Khi triển khai phải đọc contract của **PutObject, UploadPart, AppendObject hoặc PostObject** thay vì dùng chung một request cho tất cả.

## 7. CRC64-ECMA: giá trị toàn vẹn do OSS cung cấp

OSS sử dụng **CRC-64 theo ECMA-182** cho các thao tác được hỗ trợ. Sau khi upload, OSS có thể trả header:

~~~http
HTTP/1.1 200 OK
ETag: "<etag-object>"
x-oss-hash-crc64ecma: 1844674407370955161
x-oss-request-id: <request-id>
~~~

Số CRC64 trên **chỉ là giá trị giả định để minh họa**. CRC64 là **số nguyên không dấu 64 bit**, thường được biểu diễn dưới dạng **chuỗi thập phân** trong header. Trên Java, không ép trực tiếp mọi giá trị CRC64 vào `long` có dấu rồi so dạng text mà chưa xử lý unsigned; có thể dùng `Long.toUnsignedString()` hoặc `BigInteger` khi cần.

### 7.1. Khi nào nhận được CRC64?

Theo tài liệu OSS **Check data integrity by using CRC-64**:

| Operation | Thông tin CRC64 |
| --- | --- |
| **PutObject** | Response có CRC64 của object khi hỗ trợ |
| **AppendObject** | Response có CRC64 liên quan đến object sau thao tác append |
| **PostObject** | Response hỗ trợ CRC64 theo sản phẩm |
| **UploadPart** | Mỗi part có CRC64 trong response |
| **CompleteMultipartUpload** | CRC64 toàn object **nếu tất cả part có CRC64** |
| **GetObject** | Trả CRC64 của object nếu metadata có giá trị |
| **HeadObject / GetObjectMeta** | Có thể trả CRC64 để đối chiếu nếu object có metadata CRC |
| **GetObject Range** | Header CRC64 (nếu có) đại diện **toàn object**, không phải các byte range vừa tải |
| **CopyObject / UploadPartCopy** | Một số object tạo bằng copy **có thể không có CRC64** |

Một số object được upload **trước khi OSS hỗ trợ CRC64** có thể không có trường CRC64. Thiếu header không đủ để khẳng định object lỗi hoặc OSS mất dữ liệu; lúc đó phải dùng phương án khác.

### 7.2. So sánh CRC64 phải đúng byte và đúng phạm vi

~~~mermaid
sequenceDiagram
    participant C as Client / OSS SDK
    participant O as Object Storage Service
    C->>C: Tính CRC64 từ bytes nguồn
    C->>O: PutObject/UploadPart
    O->>O: Tính CRC64 từ bytes nhận
    O-->>C: x-oss-hash-crc64ecma
    C->>C: So local CRC64 với server CRC64
    alt Khớp
        C->>C: Đánh dấu truyền tải thành công
    else Không khớp
        C->>C: Trả lỗi; không publish object
    end
~~~

Khi download, cần **đọc hết body** rồi mới kết luận CRC. Nếu chỉ đọc 4 KiB đầu và hủy stream, CRC đang tính chỉ đại diện 4 KiB; không thể đối chiếu với CRC của cả object.

### 7.3. Range GET là một ngoại lệ dễ nhầm

Ví dụ object có 10 MiB nhưng client chỉ tải Range `bytes=0-1023`. Response có thể vẫn chứa `x-oss-hash-crc64ecma` của **toàn bộ 10 MiB**. Do đó:

- **Không** so checksum 1 KiB tải xuống với CRC64 header của toàn object.
- Với tải file theo nhiều range, xác minh range có đúng thứ tự/độ dài, ghép đủ và tính checksum của **file hoàn chỉnh** sau khi ghép.
- Một số OSS SDK **không hỗ trợ kiểm tra CRC64 tự động cho range downloads**; phải thiết kế kiểm tra ở tầng ứng dụng hoặc sau khi ghép.

## 8. SDK xác minh checksum: cấu hình và kỳ vọng

Các SDK OSS cung cấp hỗ trợ CRC64 khác nhau theo **ngôn ngữ và phiên bản**. Không suy rằng “dùng SDK” đồng nghĩa mọi download đã được xác minh.

| SDK / thao tác | Hành vi cần biết | Việc nên làm |
| --- | --- | --- |
| **OSS Java SDK V1** | Tài liệu cho biết CRC64 được bật mặc định trong thao tác hỗ trợ; checksum mismatch có thể phát sinh `InconsistentException` | Không tắt validation tùy tiện; xử lý exception và test failure |
| **OSS Python SDK V1 upload** | CRC64 enabled by default; mismatch có thể phát sinh `InconsistentError` | Giữ validation; kiểm tra exception |
| **OSS Python SDK V1 download** | `get_object` cần đọc hết stream, đối chiếu `client_crc` / `server_crc` theo hướng dẫn | Đừng chỉ gọi `get_object` rồi xem là verified |
| **SDK Go V1** | CRC64 enabled by default cho operations được hỗ trợ | Kiểm tra cấu hình và phiên bản thực tế |
| **SDK/thiết bị khác** | Có loại SDK không cung cấp kiểm tra CRC64 tự động theo tài liệu | Dùng MD5 cho request hoặc tự tính/so CRC/SHA-256 |
| **Range GET** | Không được xác minh theo cách CRC64 toàn object ở nhiều SDK | Ghép đủ và xác minh lại whole file |

CRC64 có thể tăng CPU usage và làm chậm truyền. Nếu thay đổi cấu hình để tối ưu throughput, phải **định nghĩa một cơ chế integrity thay thế** (ví dụ Content-MD5 cho từng request upload + kiểm SHA-256 đầu cuối), và đo hiệu quả thực tế chứ không chỉ tắt kiểm tra.

**Lưu ý phiên bản:** Alibaba Cloud có các SDK V1/V2 với API khác nhau. Ví dụ Java V1 không được copy nguyên method sang Java V2 nếu chưa đọc tài liệu của SDK V2.

## 9. Multipart upload: kiểm tra part và đối tượng cuối cùng

Multipart upload chia file lớn thành nhiều part, tải độc lập và cuối cùng ghép thành một object. Quy trình:

~~~mermaid
flowchart TB
    F["File local lớn"] --> SPLIT["Split part 1..N"]
    SPLIT --> P1["UploadPart #1 + MD5/CRC64"]
    SPLIT --> P2["UploadPart #2 + MD5/CRC64"]
    SPLIT --> P3["UploadPart #N + MD5/CRC64"]
    P1 --> LIST["Danh sách PartNumber + ETag"]
    P2 --> LIST
    P3 --> LIST
    LIST --> COMPLETE["CompleteMultipartUpload"]
    COMPLETE --> FINAL["OSS object hoàn chỉnh"]
    FINAL --> V["CRC64 toàn object nếu khả dụng; SHA-256 đầu cuối"]
~~~

### 9.1. Các bước thiết kế an toàn

1. Tính **SHA-256 toàn file nguồn** ngay khi ứng dụng nhận file; ghi size và checksum vào bản ghi do backend kiểm soát.
2. Gọi **InitiateMultipartUpload**, lưu `uploadId`, bucket/key, kích thước part và ID phiên upload.
3. Với **mỗi part**, tính **Content-MD5 của đúng byte part** và truyền cho UploadPart nếu SDK/API hỗ trợ; nhận lại `ETag`, `partNumber` và CRC64 nếu có.
4. Nếu checksum của một part không khớp hoặc request lỗi, **retry part đó** theo policy và đối soát trạng thái; không coi request timeout là part chắc chắn không được ghi.
5. **CompleteMultipartUpload** với danh sách PartNumber/ETag hợp lệ theo contract. Không ghép thủ công theo thứ tự response đến.
6. Nếu OSS trả CRC64 whole object và SDK có cách tính CRC64 file nguồn hoặc kết hợp CRC part đúng chuẩn, so sánh. Nếu không có CRC64, giữ SHA-256 đã tính và kiểm tra bằng download/stream hoặc cơ chế phù hợp.
7. Dùng **HeadObject** để ghi size, ETag, CRC64 (nếu có), versionId (nếu bật) và trạng thái; không đánh dấu nghiệp vụ `PUBLISHED` khi chưa qua validation.
8. Dọn **incomplete multipart uploads** theo policy để giảm phí part còn lưu, nhưng không abort nhầm session đang hoạt động.

### 9.2. ETag từng part và ETag whole object

OSS trả **ETag của từng part** trong UploadPart response; dùng chúng để tạo danh sách hoàn tất upload. Việc toàn bộ ETag part hợp lệ **không có nghĩa** final ETag bằng MD5 của file. Để kiểm tra file hoàn chỉnh, phải dùng cơ chế dành cho **whole object**.

### 9.3. CRC64 của toàn multipart object có điều kiện

OSS chỉ trả CRC64 cho object hoàn chỉnh sau CompleteMultipartUpload **nếu tất cả part đều có CRC64**. Nếu một part không có metadata CRC64, có thể thiếu header của whole object. Trường hợp này không nên đánh dấu “upload hỏng” ngay; chuyển sang kiểm tra SHA-256 đầu cuối hoặc quy trình phù hợp.

**Không tự nối chuỗi CRC64 của các part rồi hash lại:** CRC64 của các part phải được **combine theo độ dài của từng part và thuật toán phù hợp**; cách đơn giản và đáng tin hơn là tính CRC64 trực tiếp trên **toàn file nguồn** hoặc để SDK đã hỗ trợ thực hiện.

## 10. Resumable upload: tránh xác nhận nhầm file

Resumable upload lưu checkpoint để tiếp tục các part chưa xong. Nếu file nguồn **thay đổi trong lúc upload đang dở**, checksum của các part có thể đều hợp lệ riêng lẻ nhưng object cuối cùng gồm dữ liệu từ **hai phiên bản file khác nhau**.

Một giao thức ứng dụng an toàn:

~~~text
uploadSession = {
  bucket, objectKey, uploadId,
  expectedSize, expectedSha256,
  sourceFileIdentity, partSize,
  expectedPartCount,
  actorId, expiresAt
}
~~~

Trước khi resume:

- So file size, nguồn và expected SHA-256/checkpoint; **không** chỉ tin tên file.
- Nếu nguồn thay đổi, **khởi tạo upload mới**, không gộp part cũ và part mới.
- Khi upload đã hoàn tất, lưu **versionId** (nếu versioning), expected SHA-256 và object size vào bản ghi giao dịch có kiểm soát.
- Thiết kế retry có giới hạn, timeout, backoff và phát hiện part đã được OSS nhận để tránh upload trùng.
- Không để `uploadId` và credential tạm thời trong log công khai.

## 11. Download: xác minh trước khi sử dụng dữ liệu

Một downloader chắc chắn không chỉ gọi GET và viết trực tiếp lên file production rồi dùng ngay. Cách an toàn hơn là:

~~~mermaid
flowchart LR
    GET["GET đúng bucket/key/version"] --> TEMP["Ghi vào file tạm"]
    TEMP --> SIZE["Kiểm tra số byte và hoàn tất stream"]
    SIZE --> CRC["So CRC64 nếu whole object và metadata có"]
    CRC --> SHA["So SHA-256 với manifest đáng tin"]
    SHA -->|Khớp| MOVE["Atomic rename / publish file"]
    SHA -->|Không khớp| FAIL["Cách ly file, không dùng"]
~~~

**Thực hiện:** download đúng object **và đúng version**, streaming vào file tạm, tính SHA-256 trong lúc đọc, đảm bảo đã đọc hết file, so expected size và checksum, sau đó mới **rename atomically** trên cùng filesystem (nếu hệ thống hỗ trợ) vào đường dẫn được ứng dụng đọc. Nếu lỗi, giữ hoặc xóa file tạm theo policy và ghi nguyên nhân.

### 11.1. Vì sao cần manifest độc lập?

Giả sử object được lưu dưới key `reports/2026/summary.csv` và một tiến trình hợp lệ overwrite dữ liệu khác nhưng cùng size. Sau đó HeadObject vẫn trả metadata hợp lệ của **object mới**; CRC64 server cũng hợp lệ cho object mới. Nếu ứng dụng muốn đảm bảo đang đọc **phiên bản đã phê duyệt**, phải đối chiếu với **expected SHA-256/version ID** được lưu ở nơi đáng tin (ví dụ RDS với quyền ghi tách khỏi uploader).

### 11.2. Download qua CDN và xử lý ảnh

Khi người dùng tải qua **CDN** hoặc URL có xử lý ảnh/preview, byte tại client có thể khác object nguồn vì:

- CDN cache chưa hết hạn sau khi object bị thay.
- URL được xử lý ảnh/video tạo một biến thể.
- HTTP compression/content-encoding hoặc proxy thay đổi biểu diễn.
- Range GET chỉ lấy fragment.

Muốn xác minh file gốc, kiểm tra qua đúng đường `GetObject` của OSS/SDK và version, với **nội dung chưa bị transform**. Nếu cần xác minh nội dung do CDN/phần xử lý trả về, tạo **checksum kỳ vọng cho chính biến thể đó** hoặc thiết kế manifest riêng cho các rendition.

## 12. Ví dụ Java thuần: tính Content-MD5 và SHA-256 của file

Ứng dụng trên ECS/ACK chạy Java có thể tính hash cục bộ trước khi gọi OSS SDK. Ví dụ Java 17 dưới đây chỉ thao tác **đọc file local**, không gọi mạng hay upload object:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;

public class IntegrityHashes {
    private static byte[] digest(Path file, String algorithm) throws Exception {
        MessageDigest md = MessageDigest.getInstance(algorithm);
        try (InputStream in = Files.newInputStream(file)) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = in.read(buffer)) != -1) {
                if (n > 0) {
                    md.update(buffer, 0, n);
                }
            }
        }
        return md.digest();
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java IntegrityHashes <file>");
        }
        Path file = Path.of(args[0]);
        byte[] md5Bytes = digest(file, "MD5");
        byte[] sha256Bytes = digest(file, "SHA-256");

        // Dùng làm Content-MD5 của PutObject:
        String contentMd5 = Base64.getEncoder().encodeToString(md5Bytes);
        // Dùng làm checksum ứng dụng trong manifest tin cậy:
        String sha256Hex = HexFormat.of().formatHex(sha256Bytes);

        System.out.println("size=" + Files.size(file));
        System.out.println("Content-MD5=" + contentMd5);
        System.out.println("SHA-256=" + sha256Hex);
    }
}
~~~

Chạy trên **máy phát triển hoặc môi trường test có sẵn JDK 17**, ví dụ:

~~~bash
javac IntegrityHashes.java
java IntegrityHashes /path/to/sample.bin

# Linux/macOS thường có công cụ để đối chiếu SHA-256:
sha256sum /path/to/sample.bin
~~~

Hai hàm tính MD5 và SHA-256 đều đọc file lần lượt; với file cực lớn có thể tối ưu bằng một lần đọc và cập nhật **hai MessageDigest**, nhưng vẫn phải bảo đảm file **không bị sửa khi đang hash/upload**.

### 12.1. Gắn hash vào quy trình Java OSS SDK

**Pseudocode** để làm rõ yêu cầu, không phải method SDK có thể copy chạy ngay:

~~~java
Path file = Path.of("/uploads/report.pdf");
String md5Base64 = calculateContentMd5(file); // theo ví dụ trên
String expectedSha256 = calculateSha256(file);

// Cấu hình OSS SDK với RAM role/STS thay vì AccessKey root.
// Tạo PutObjectRequest cho bucket/key, set Content-MD5 = md5Base64.
// Upload bytes đúng file đã hash; SDK kiểm CRC64 nếu phiên bản hỗ trợ.
// Đọc response ETag, x-oss-hash-crc64ecma, requestId và versionId nếu có.
// Đối chiếu whole-object checksum, ghi manifest rồi mới publish.
~~~

Trong triển khai thật, tham chiếu API của **đúng phiên bản SDK Java**; các loại request, chỗ đặt header và kiểu exception thay đổi giữa V1/V2.

## 13. Ví dụ dòng lệnh: xác minh file và object metadata

Các lệnh sau là **minh họa** cho lab, không chạy trên bucket thật nếu chưa được phép:

~~~bash
# Tính SHA-256 của local file:
sha256sum report.pdf

# Tính MD5 dạng hex (KHÔNG phải Content-MD5):
md5sum report.pdf

# Đọc metadata của một object qua ossutil theo phiên bản lệnh hỗ trợ.
# Tham khảo --help của ossutil đang cài vì V1 và V2 khác cú pháp.
ossutil stat oss://example-bucket/reports/report.pdf
~~~

`ossutil stat` có thể hiển thị ETag/size/CRC64 tùy phiên bản và cách object được tạo. Đừng coi một trường bị thiếu trong CLI là metadata không tồn tại trên OSS trước khi kiểm tra **API HeadObject** và phiên bản của công cụ.

### 13.1. Không dùng URL công khai để lấy metadata có quyền

Một object private có thể trả 403 cho HTTP HEAD/GET không có chữ ký. Điều đó không chứng tỏ mất metadata hoặc sai checksum; nó là lỗi quyền truy cập. Dùng OSS SDK/ossutil có **credential tối thiểu** và endpoint đúng bucket Region; không mở ACL public để debug.

## 14. Mô hình integrity manifest trong ứng dụng

Đối với file hợp đồng, ảnh sản phẩm bản gốc hoặc artifact triển khai, một manifest chứa thông tin đầu vào được duyệt giúp xác minh end-to-end. Ví dụ dữ liệu **do backend ứng dụng định nghĩa**, không phải JSON response chuẩn của OSS:

~~~json
{
  "assetId": "asset-20261129-001",
  "bucket": "example-private-media-bucket",
  "objectKey": "imports/2026/11/receipt-001.pdf",
  "versionId": "example-version-id-if-versioning-enabled",
  "contentLength": 248921,
  "sha256Hex": "d72a7c2c11bc95e350b7a4bdf8a3f209f70848684f7cc530a6aef95c13e42b4a",
  "integrityStatus": "VERIFIED",
  "source": "approved-upload-session",
  "verifiedAt": "2026-11-29T03:30:00Z"
}
~~~

**Giá trị SHA-256 là giả định**, không tương ứng tệp thực. Manifest cần được tạo từ nguồn đã được xác minh và được bảo vệ quyền sửa. Không lưu toàn bộ cơ sở tin cậy trong cùng object mà uploader có quyền overwrite: người ghi có thể thay object **và manifest**.

Quy trình gợi ý:

1. Backend tạo `assetId`, `uploadSessionId`, key ngẫu nhiên, owner và expected size/hash.
2. Uploader dùng STS hoặc signed upload theo quyền đã cấp; backend không cấp quyền `DeleteObject` bừa bãi.
3. Sau upload, worker kiểm tra metadata OSS, **tải lại hoặc stream object** để tính SHA-256 khi yêu cầu mức assurance cao.
4. So với expected SHA-256; lưu `versionId` cùng trạng thái `VERIFIED` trong DB.
5. Chỉ sau đó mới hiển thị file cho nghiệp vụ; nếu mismatch, **cách ly** key/version, thông báo uploader và điều tra.

Tránh tính SHA-256 chỉ **sau khi download từ OSS** rồi dùng chính nó làm expected hash của nguồn: điều đó chỉ mô tả nội dung hiện tại, không phát hiện byte đã sai từ trước.

## 15. Versioning, overwrite và consistency: checksum không đủ

OSS là object storage; ghi lại **cùng key** có thể thay nội dung hiện tại theo quyền và cấu hình bucket. Với bucket bật **versioning**, mỗi lần upload có thể tạo một phiên bản mới, phiên bản cũ vẫn được giữ theo chính sách. Việc này giúp phục hồi trường hợp overwrite/delete ngoài ý muốn.

### 15.1. Tại sao phải gắn checksum với version?

~~~mermaid
sequenceDiagram
    participant A as Uploader A
    participant O as OSS object K
    participant B as Uploader B
    participant APP as Backend
    A->>O: PUT K, nội dung A
    O-->>A: versionId VA
    B->>O: PUT K, nội dung B
    O-->>B: versionId VB
    APP->>O: GET K không chỉ rõ version
    O-->>APP: B (phiên bản hiện hành)
    APP->>APP: SHA-256(B) khác SHA-256(A)
    APP->>O: GET K?versionId=VA
    O-->>APP: A nếu VA còn được giữ
~~~

Nếu ứng dụng đã phê duyệt A, cần lưu `versionId=VA` và `SHA-256(A)` để truy xuất đúng nội dung. **Strong consistency** bảo đảm lần đọc thấy phiên bản đã commit; nó không ngăn người khác có quyền ghi thay object sau đó.

### 15.2. Chống ghi đè ngoài ý muốn

- Bật **versioning** khi cần khả năng khôi phục bản cũ; cân nhắc **noncurrent version expiration** để kiểm soát chi phí.
- Có thể dùng `x-oss-forbid-overwrite: true` khi API/SDK và kiểu bucket hỗ trợ, nhằm ngăn ghi đè object đã tồn tại.
- Dùng key không tái sử dụng cho mỗi phiên upload, ví dụ `tenant/<id>/<uuid>/original.bin`, thay vì `uploads/current.zip`.
- Tách role upload khỏi role approve/publish và role delete; các thay đổi policy cần review.
- Nếu yêu cầu bất biến pháp lý, xem **OSS retention policy/WORM** theo điều kiện hỗ trợ; versioning một mình không thay chính sách chống xóa có chủ đích.

Versioning giúp bảo vệ **lỗi overwrite/delete**, nhưng không xác thực byte khi upload. Vì vậy cần **cả** kiểm checksum và chính sách vòng đời dữ liệu.

## 16. Server-side encryption, copy và xử lý object

### 16.1. Encryption không đồng nghĩa checksum

Với **SSE-KMS/SSE-OSS**, OSS mã hóa dữ liệu tại nơi lưu; SDK/client thường thao tác nội dung plaintext được trả về sau giải mã theo quyền. Cần xác định checksum đang đối chiếu bytes nào trong đường truyền. Nếu ứng dụng **client-side encrypt** trước upload, checksum của ciphertext không thể so trực tiếp với SHA-256 plaintext ban đầu; nên quản lý hai checksum theo nhu cầu.

| Trường hợp | Byte để kiểm tra | Chính sách |
| --- | --- | --- |
| Plain upload và GET | Nội dung gốc/GET không biến đổi | CRC64/MD5 upload + SHA-256 end-to-end |
| Server-side encryption | Nội dung trả về qua API sau giải mã khi được phép | Kiểm tra cơ chế SDK/OSS và SHA-256 plaintext |
| Client-side encryption | File plaintext trước encrypt; ciphertext lúc upload | Ghi rõ cả hai digest và xác thực mã hóa (AEAD/MAC) |
| Server-side CopyObject | Object được copy có thể không có CRC64 | Xác minh checksum nguồn/đích, version hoặc tải về |
| Image processing/transcoding | Output đã biến đổi | Tính checksum riêng cho output, không đối chiếu với nguồn |

### 16.2. CRC64 có thể thiếu sau copy

Tài liệu OSS nêu **CopyObject** và **UploadPartCopy** có thể tạo object **không mang CRC64**. Sau copy hoặc migrate, không đánh dấu tất cả object thiếu CRC là corrupted. Phải có **fallback**: SHA-256 nguồn/đích theo manifest hoặc kiểm tra qua download đúng phiên bản.

### 16.3. Cần tính thêm chi phí kiểm tra lại

Việc GET lại object lớn để hash SHA-256 có thể phát sinh **request, băng thông, CPU và thời gian**. Ưu tiên CRC64/MD5 trong luồng transfer khi phù hợp; dùng end-to-end SHA-256 bắt buộc cho nhóm dữ liệu quan trọng hoặc theo sample/risk policy với dữ liệu lớn. Với quy trình pháp lý, giá trị chứng cứ có thể quan trọng hơn chi phí download.

## 17. Kiến trúc tham chiếu: upload ảnh và file hợp đồng

**Tình huống:** Spring Boot chạy trên ECS/ACK, RDS chứa metadata, OSS chứa ảnh sản phẩm và hợp đồng, sự kiện sau upload được đưa vào MNS/EventBridge hoặc callback app theo sản phẩm. Ảnh public có thể phân phối qua CDN; hợp đồng private chỉ được tải bởi user được cấp quyền.

~~~mermaid
flowchart TB
    USER["Người upload"] --> API["Spring Boot API: auth, metadata, checksum"]
    API --> DB["RDS: owner, SHA-256, versionId, status"]
    API --> STS["STS/RAM: upload credential tạm"]
    STS --> USER
    USER --> OSS["OSS private bucket: object bytes"]
    OSS -. "Upload-complete event khi cấu hình" .-> EVT["EventBridge / MNS / worker"]
    EVT --> WORKER["Worker integrity verification"]
    WORKER --> OSS
    WORKER --> DB
    DB --> PUB{"VERIFIED và được phê duyệt?"}
    PUB -->|Có| CDN["CDN / signed download"]
    PUB -->|Không| Q["Quarantine / không phát hành"]
~~~

**Workflow nghiệp vụ:**

1. Uploader đăng nhập; backend tạo record **PENDING** và cấp credential có hạn cho đúng key/prefix.
2. Client tính SHA-256 file, upload cùng Content-MD5 (mỗi part nếu multipart) hoặc dùng SDK CRC64.
3. Backend/worker nhận completion event, **không tin event như bằng chứng checksum đã đúng**; kiểm tra bucket/key/version/size/CRC64 và đối chiếu SHA-256 tin cậy.
4. Ghi trạng thái **VERIFIED** nếu khớp; **FAILED_INTEGRITY** nếu khác. Worker idempotent vì event có thể lặp.
5. Với ảnh được resize, quản lý manifest/ETag/checksum **theo biến thể**, không dùng hash ảnh gốc xác nhận thumbnail.
6. Chỉ phát signed playback/download URL sau khi quyền nghiệp vụ và trạng thái được kiểm tra.

**Một object có checksum đúng vẫn có thể chứa mã độc hoặc nội dung không phù hợp.** Quét malware, kiểm tra MIME thực, dung lượng, loại file và moderation là các lớp kiểm soát **khác** integrity.

## 18. Runbook khi checksum mismatch

### 18.1. Mismatch ngay khi upload

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra |
| --- | --- | --- |
| HTTP 400 `InvalidDigest` | Content-MD5 sai, dùng hex thay Base64, body thay đổi | Tính lại MD5 từ byte **gửi thật** và Base64 raw digest |
| SDK `InconsistentException`/`InconsistentError` | Local CRC64 khác CRC64 OSS trả | Kiểm tra stream, retries, nguồn file, proxy, SDK config |
| UploadPart part #k liên tục lỗi | Đọc sai offset, part bytes đổi, resume checkpoint cũ | PartNumber, offset, length, file mtime/expected SHA-256 |
| CompleteMultipartUpload thành công nhưng SHA-256 khác | Lệch thứ tự part, file nguồn đổi giữa upload, wrong version | Part manifest, upload ID, source digest, final object |
| ETag khác local MD5 nhưng CRC64 khớp | Multipart/copy khiến ETag không phải full MD5 | Ngừng dùng ETag làm checksum toàn file |

### 18.2. Mismatch sau download

| Triệu chứng | Nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| CRC64 local khác header OSS | Đọc thiếu byte, stream bị thay đổi, thuật toán khác | Object size, byte count, codec/chế độ xử lý, kiểm CRC implementation |
| CRC64 thiếu trong HEAD/GET | Object cũ/copy object, operation không hỗ trợ | Xem nguồn gốc object, SHA-256 fallback |
| Range GET có CRC không khớp phần đã tải | Header đại diện whole object | Ghép toàn file và kiểm tra checksum hoàn chỉnh |
| SHA-256 lệch nhưng CRC64 phù hợp server | Đúng bytes **của một phiên bản khác** hoặc dữ liệu sai từ nguồn | So versionId, expected hash manifest, audit overwrite |
| Download qua CDN khác bytes qua OSS | Cache cũ, biến thể xử lý, Content-Encoding | Bypass CDN để kiểm tra object gốc; rà TTL/transformation |
| File tải về có cùng size nhưng sai nội dung | Nhiều key/version, hash không được đối chiếu | Verify SHA-256 từ nguồn tin cậy, xác định đúng key |

### 18.3. Quy trình điều tra có kiểm soát

1. Ghi thời gian UTC, bucket, key, versionId, operation, `x-oss-request-id`, SDK + version, region và kích thước.
2. Ghi **expected checksum có nguồn gốc rõ ràng** và actual checksum; không log credential, signed URL, file nhạy cảm.
3. Phân biệt HTTP/SDK trả lỗi trước khi commit hay upload thành công nhưng app mismatch.
4. Với **ETag mismatch**, xem object được tạo bằng PutObject, multipart, append hay copy trước khi kết luận.
5. Với **CRC mismatch**, kiểm tra toàn byte stream, byte count, Range, Content-Encoding và thuật toán.
6. Với multipart, đối chiếu uploadId, từng partNumber/ETag/length và source file identity.
7. Với overwrite, xem versionId, lịch sử thay đổi và ActionTrail/log theo khả năng; không xóa object nghi vấn khi chưa có backup/chứng cứ.
8. Tạm ngừng publish, cách ly object hoặc version, retry có giới hạn từ nguồn đáng tin; xác nhận checksum trước khi cho downstream dùng.
9. Nếu nghi dữ liệu nhạy cảm bị can thiệp, chuyển sang quy trình bảo mật/incident, bảo toàn manifest/chữ ký và bản sao.

**Không chữa lỗi integrity bằng cách tắt CRC64/Content-MD5 hoặc mở bucket public.** Tắt kiểm tra chỉ làm lỗi khó phát hiện hơn.

## 19. Bài thực hành 1: kiểm tra checksum với dữ liệu nhỏ

**Mục tiêu:** phân biệt MD5 hex, Content-MD5 Base64 và SHA-256; dự đoán kết quả khi byte dữ liệu bị thay đổi.

### 19.1. Chuẩn bị file

Trên Linux/macOS với công cụ cơ bản:

~~~bash
# printf không tự thêm newline, đảm bảo đúng năm byte "hello".
printf 'hello' > hello.txt

md5sum hello.txt
sha256sum hello.txt
wc -c < hello.txt
~~~

Kỳ vọng MD5 hex là `5d41402abc4b2a76b9719d911017c592`; SHA-256 hex là `2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824`. Size là **5 byte**.

Lấy **Content-MD5 Base64** bằng Java ví dụ mục 12, hoặc nếu máy có OpenSSL:

~~~bash
openssl dgst -md5 -binary hello.txt | openssl base64 -A
# XUFAKrxLKna5cZ2REBfFkg==
~~~

Sau đó:

1. Thay `hello` bằng `hello\n`, tính lại ba giá trị và giải thích vì sao khác.
2. Tạo một upload PutObject **chỉ trong sandbox**, dùng SDK đặt đúng Content-MD5 và đối chiếu CRC64 của response nếu có.
3. Thử truyền giá trị Content-MD5 của file cũ cho **bytes mới** bằng request đã được ký đúng; dự đoán OSS từ chối `InvalidDigest` (không gây ảnh hưởng lên object production).
4. Download object về file tạm, tính SHA-256, so với giá trị đã lưu trước upload.
5. Thực hành phân loại: `ETag != MD5(local)` khi multipart không chứng minh file sai.

## 20. Bài thực hành 2: multipart, versioning và lỗi logic

**Tình huống:** ứng dụng nhập file báo cáo dung lượng lớn qua multipart trong một bucket private có bật versioning. Hai nhân viên có thể thao tác gần như đồng thời; nội dung chỉ được công bố nếu checksum khớp với bản đã được người duyệt xác nhận.

**Yêu cầu:**

1. Tạo hai file local có cùng tên nhưng byte khác nhau; tính SHA-256 của từng file.
2. Viết bảng `partNumber`, `byteStart`, `byteLength`, `localPartMd5Base64`, `returnedPartEtag`, `returnedPartCrc64` cho ít nhất ba part (giá trị giả định hoặc kết quả từ sandbox).
3. Mô tả `InitiateMultipartUpload → UploadPart → CompleteMultipartUpload`, và tại sao không thể dùng MD5 XML completion hoặc ETag final làm MD5 whole file.
4. Xác minh CRC64 whole object **chỉ khi header có mặt**; nếu không có, trình bày fallback SHA-256.
5. Ghi `versionId` và expected SHA-256 sau khi worker kiểm tra; tạo phiên bản mới và chứng minh một GET không chỉ định version có thể lấy bytes khác.
6. Mô tả một Range GET và vì sao không được so CRC64 của fragment với CRC64 header toàn object.
7. Thiết kế hành vi khi worker đọc được object đã bị overwrite ngay sau khi kiểm tra metadata. Giải pháp phải gắn **versionId** xuyên suốt quy trình.
8. Viết runbook tối thiểu tám bước khi CRC match nhưng SHA-256 expected không khớp.

### 20.1. Ma trận acceptance test

| Test | Input / tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | PutObject với Content-MD5 đúng | Upload thành công; có thể so CRC64/metadata |
| T02 | Content-MD5 dạng hex thay vì Base64 | Bị từ chối hoặc không hợp lệ theo request validation |
| T03 | Content-MD5 của file A, body file B | OSS báo `InvalidDigest` |
| T04 | Multipart đủ part và bytes đúng | Object đúng version; final ETag không bị hiểu nhầm là MD5 |
| T05 | Một part resume bị đổi bytes | Workflow phát hiện mismatch/checkpoint không hợp lệ |
| T06 | Range GET rồi so CRC với whole-object header | Test nhận biết không được kết luận như vậy |
| T07 | CopyObject không có CRC64 | Workflow dùng SHA-256 fallback |
| T08 | GET sai versionId | So SHA-256 thất bại dù OSS truyền dữ liệu hoàn toàn hợp lệ |
| T09 | Download đủ file, SHA-256 khớp | Được publish / atomic rename |
| T10 | Checksum mismatch | Không publish; retry/cách ly và log requestId |
| T11 | User chưa được cấp quyền tải | 403 theo IAM/bucket policy, không phải lỗi checksum |
| T12 | Object không tồn tại | 404/NoSuchKey theo ngữ cảnh quyền, không phải CRC mismatch |

## 21. Hiệu năng, chi phí và giám sát checksum

| Thành phần | Chi phí/tác động | Gợi ý |
| --- | --- | --- |
| **CRC64 ở SDK** | CPU đọc stream và tính checksum | Bật cho luồng cần bảo đảm; benchmark với file lớn |
| **Content-MD5** | CPU tính MD5 trước upload/part; thêm validation | Không tính từ bytes khác với request body |
| **SHA-256** | CPU/hash toàn file, có thể đọc disk thêm lần nữa | Stream vừa đọc vừa hash; giữ immutable source |
| **Re-download để verify** | GET requests, traffic/egress, I/O và storage tạm | Chọn theo độ quan trọng và chính sách assurance |
| **Multipart retry** | Thêm request và băng thông, parts tồn đọng | Backoff có giới hạn; abort incomplete uploads |
| **Versioning** | Các bản hiện hành và cũ tiếp tục chiếm dung lượng | Lifecycle phù hợp retention, không xóa version pháp lý |
| **Audit manifest** | Database, event logs và vận hành | Retention và kiểm soát quyền để đảm bảo nguồn tin cậy |

Theo dõi:

- Số upload/download theo SDK version và operation; tỷ lệ `InvalidDigest` / CRC mismatch.
- Tỷ lệ đối chiếu SHA-256 thất bại; phân loại *bad byte*, *wrong version*, *wrong transform*.
- Tỷ lệ object không có CRC64 và lý do: old object, copy, unsupported operation.
- Failed multipart/completion, orphan `uploadId`, kích thước dữ liệu chưa được dọn.
- Thời gian chờ verification, tỷ lệ file còn **PENDING** quá lâu, queue/DLQ của worker.
- Thay đổi quyền RAM/bucket/versioning, lệnh overwrite/delete và phí GET/egress.

Đặt **correlation ID** kết nối `uploadSessionId`, `assetId`, `bucket/key/versionId`, `requestId` và kết quả hash. Không log secret, nội dung hợp đồng, access token, signed URL hay thông tin nhạy cảm.

## 22. Những sai lầm thường gặp

| Sai lầm | Vấn đề | Cách đúng |
| --- | --- | --- |
| “ETag luôn bằng MD5 của file” | Multipart/copy/append phá giả định | So CRC64 whole object hoặc SHA-256 |
| “Content-MD5 là 32 ký tự hex” | Sai định dạng header | Base64 của **16 byte digest** |
| “MD5 của CompleteMultipartUpload = MD5 object” | Chỉ hash body XML request | Hash file hoàn chỉnh riêng |
| “CRC64 trong Range GET là CRC của range” | Header đại diện whole object | Ghép toàn file rồi so |
| “Thiếu CRC64 nghĩa là object hỏng” | Object cũ/copy có thể thiếu | SHA-256 fallback |
| “Hash hiện tại ở OSS là expected hash nguồn” | Không phát hiện upload sai nguồn | Lưu expected hash từ nguồn tin cậy |
| “SHA-256 khớp chứng minh đúng người upload” | Không có authentication/authenticity | Chữ ký số/MAC + quản lý key |
| “CRC64/MD5 thay cho TLS” | Checksum không mã hóa/ẩn dữ liệu | Dùng HTTPS/TLS song song |
| “Download thành công là hoàn tất kiểm tra” | Có thể đọc thiếu stream/sai version | Kiểm byte count, CRC/SHA256, version ID |
| “Cứ retry multipart là an toàn” | Source file đổi, checkpoint cũ | Khóa nguồn/version và kiểm tra fingerprint |
| “Versioning miễn phí” | Old versions chiếm storage | Retention/lifecycle và cost monitoring |
| “Public bucket giúp debug 403” | Mở rộng rò rỉ dữ liệu | Giữ private, debug bằng RAM/STS có quyền |

## 23. Câu hỏi tự kiểm tra

**1. ETag trong OSS có phải checksum MD5 của mọi object không?** Không. Với PutObject thông thường, theo tài liệu nó tương ứng MD5; các cách tạo khác như multipart/copy không nên dùng giả định này.

**2. Content-MD5 trong HTTP request chứa gì?** Base64 của 16 byte MD5 digest tính trên **đúng request body**, không phải chuỗi hex.

**3. Upload với Content-MD5 không khớp sẽ thế nào?** OSS từ chối request, thường trả lỗi `InvalidDigest`.

**4. CRC64 của OSS nằm trong header nào?** `x-oss-hash-crc64ecma`, dạng số nguyên không dấu 64-bit được biểu diễn thành chuỗi.

**5. Range GET 1 KiB có so CRC với CRC64 header được không?** Không, nếu header là CRC64 của toàn object; phải có checksum của chính range hoặc xác minh sau khi ghép whole object.

**6. Tại sao multipart complete thành công không đồng nghĩa expected SHA-256 khớp?** Các part hợp lệ vẫn có thể lấy từ nguồn sai hoặc bị ghép không như mong đợi; cần đối chiếu whole-object digest đáng tin.

**7. Khi copy object không còn CRC64 phải làm gì?** Không mặc định file lỗi; dùng SHA-256 đã lưu từ nguồn hoặc kiểm tra lại qua tải về.

**8. Tại sao phải lưu version ID cùng checksum?** Để xác minh đúng phiên bản đã duyệt nếu key bị ghi đè sau đó.

**9. CRC64 có thay cho chữ ký số không?** Không. CRC64 phát hiện lỗi vô ý, không chứng minh nguồn gốc trước người có quyền sửa dữ liệu.

**10. Vì sao checksum không đủ chống mất dữ liệu?** Checksum phát hiện khác biệt; vẫn cần versioning/backup, quyền xóa tối thiểu và quy trình phục hồi.

## 24. Tài liệu Alibaba Cloud chính thức

Tài liệu tham khảo dưới đây được dùng để đối chiếu các cơ chế OSS. Endpoint, SDK API, phương thức verification, quotas và giao diện có thể thay đổi theo phiên bản/Region; kiểm tra lại khi triển khai.

1. [OSS – Data Consistency Verification](https://www.alibabacloud.com/help/en/oss/user-guide/data-verification/) – phạm vi ETag, MD5 và CRC64, lưu ý với CompleteMultipartUpload.
2. [OSS – Check data transmission integrity by using CRC-64](https://www.alibabacloud.com/help/en/oss/user-guide/check-data-transmission-integrity-by-using-crc-64) – header CRC64, copy/Range GET, phiên bản SDK hỗ trợ.
3. [OSS – Java SDK V1 data verification](https://www.alibabacloud.com/help/en/oss/developer-reference/data-verification-2) – Content-MD5, CRC64 và lỗi InconsistentException.
4. [OSS – Python SDK V1 data verification](https://www.alibabacloud.com/help/en/oss/developer-reference/data-verification-4) – CRC64 upload mặc định, đối chiếu khi đọc download.
5. [OSS – Go SDK V1 data verification](https://www.alibabacloud.com/help/en/oss/developer-reference/data-verification) – MD5/CRC64 và hiệu năng.
6. [OSS – MD5 validation for Java multipart upload](https://www.alibabacloud.com/help/en/oss/how-to-implement-md5-verification-during-multipart-upload-in-oss) – MD5 theo part và giới hạn whole-object.
7. [OSS – Multipart upload using Java SDK](https://www.alibabacloud.com/help/en/oss/developer-reference/java-multipart-upload) – Initiate, UploadPart, Complete và PartETag.
8. [OSS – Multipart upload using Go SDK V2](https://www.alibabacloud.com/help/en/oss/developer-reference/v2-multipart-upload) – uploadId, partNumber, retry/overwrite part.
9. [OSS – HTTP 400 error codes](https://www.alibabacloud.com/help/en/oss/user-guide/http-400-error-code) – InvalidDigest và định dạng Content-MD5.
10. [OSS – Terms and strong consistency](https://www.alibabacloud.com/help/en/oss/terms-2) – atomicity, read-after-write, kiểm tra dữ liệu lưu.
11. [OSS – Enable versioning](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78/) – giữ phiên bản object khi overwrite/delete, phí noncurrent versions.
12. [OSS – Prevent accidental data loss](https://www.alibabacloud.com/help/en/oss/can-i-recover-an-oss-object-after-the-object-is-deleted-or-overwritten) – versioning, `x-oss-forbid-overwrite`, least privilege.
13. [OSS – Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) – version ID, lấy/khôi phục bản cũ.
14. [OSS – Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) – backup, versioning và replication.

**Tổng kết:** kết quả HTTP thành công hoặc một ETag tồn tại **không đủ** chứng minh object đúng theo yêu cầu nghiệp vụ. Hệ thống nên xác minh ở các tầng: **Content-MD5/CRC64 trong lúc truyền**, **SHA-256 từ nguồn đáng tin cho whole object**, **version ID để lấy đúng bản**, và **quyền/backup/giám sát để bảo vệ dữ liệu lâu dài**. Hãy kiểm tra cả trường hợp thành công lẫn mismatch, upload nhiều part, Range GET, copy và overwrite trước khi đưa một quy trình lên production.
