# Tải tệp lên và tải tệp xuống với kiểu nội dung hoặc đường dẫn bất thường

## 1. Vì sao upload/download là bề mặt đầu vào đặc biệt?

Một ứng dụng có thể kiểm tra tốt các trường văn bản trong biểu mẫu nhưng vẫn xử lý **tệp tải lên** hoặc **đường dẫn tệp tải xuống** không an toàn. Khác với một giá trị JSON ngắn, tệp có thể chứa dữ liệu nhị phân, siêu dữ liệu, nội dung trình duyệt có thể thực thi, cấu trúc nén và tên tệp đến từ người dùng. Luồng tải xuống còn kết hợp **ID tài nguyên, quyền sở hữu, đường dẫn lưu trữ và các HTTP header** quyết định trình duyệt sẽ hiển thị hay lưu nội dung.

Trong chương **Kiểm thử đầu vào** của mô-đun **DEVSECOPS_SAST_DAST**, cần biết cách dùng **DAST** (chẳng hạn **OWASP ZAP**, HTTP/API tests) để quan sát ứng dụng đang chạy, rồi kết hợp **SAST** (chẳng hạn **Semgrep**, **CodeQL**) để xem các nhánh kiểm tra dữ liệu, thao tác file và đường đi tới sink nguy hiểm trong mã nguồn. Mục đích là tìm và xác minh những sai sót như:

- Tin tuyệt đối vào phần mở rộng `.jpg` hoặc HTTP `Content-Type: image/jpeg` mà không kiểm tra nội dung thực.
- Dùng tên tệp/path do client gửi làm đường dẫn lưu trữ hoặc đọc trực tiếp.
- Cho tải nội dung HTML/SVG/JavaScript của người dùng trên cùng origin với ứng dụng mà không có cách ly hoặc header phù hợp.
- Trả tệp của người dùng/tenant khác khi biết ID, dù đã đăng nhập.
- Xử lý file nén, PDF, hình ảnh hay tài liệu văn phòng mà không có giới hạn tài nguyên hoặc cách xử lý an toàn.
- Quét URL upload/download không có session, không có file fixture hoặc không xác minh kết quả cuối.

Một yêu cầu bị từ chối không tự chứng minh toàn hệ thống an toàn. Một phản hồi `200` cũng không chứng minh đúng: có thể ứng dụng trả nội dung khác, lộ dữ liệu của chủ sở hữu khác, hoặc client bị điều hướng tới trang đăng nhập.

**Mục tiêu bài học:** phân biệt extension, MIME type và dấu hiệu nội dung; thiết kế bộ dữ liệu tệp hợp lệ và bất thường; kiểm tra path traversal, download authorization, response headers; đọc cảnh báo SAST; xác minh DAST với fixture tổng hợp và đưa các ca kiểm thử vào CI/CD với điều kiện chặn có thể truy vết.

## 2. Mô hình tin cậy: ai kiểm soát tên, nội dung và vị trí tệp?

Một luồng upload thường đi qua:

```mermaid
flowchart TD
    A["Client gửi multipart/form-data"] --> B["HTTP parser và giới hạn request"]
    B --> C["Xác thực + quyền được upload"]
    C --> D["Kiểm tra tên, kích cỡ, định dạng và nội dung"]
    D --> E{"Hợp lệ theo policy?"}
    E -- "Không" --> R["Từ chối + không xuất bản file"]
    E -- "Có" --> F["Lưu ở vùng riêng, tên do server tạo"]
    F --> G["Quét/chuẩn hóa theo loại tệp khi cần"]
    G --> H{"Đã đủ điều kiện công bố?"}
    H -- "Không" --> Q["Cách ly/chờ xử lý hoặc xóa theo policy"]
    H -- "Có" --> I["Metadata gắn owner/tenant/file ID"]
    I --> J["Download API kiểm tra quyền"]
    J --> K["Trả nội dung với header an toàn"]
```

Các dữ liệu đầu vào cần phân loại:

| Thành phần | Nguồn | Có đáng tin mặc định? | Ví dụ kiểm tra |
|---|---|---|---|
| `filename` trong multipart | Client | **Không** | Có chứa dấu phân cách thư mục, chuỗi đặc biệt hoặc rất dài? |
| `Content-Type` của part | Client | **Không** | Khai báo `image/png` nhưng body lại là HTML? |
| Bytes của file | Client | **Không** | Signature, parser, số lượng trang, kích thước giải nén? |
| `fileId` trong URL | Client | **Không** | ID có tồn tại và thuộc phạm vi người gọi? |
| `path`/`key` đưa tới storage | Có thể bị ảnh hưởng từ client hoặc database | Phải kiểm tra nguồn | Có phải ID opaque do server sinh, không phải path thô? |
| Tên tệp trả trong `Content-Disposition` | Metadata/lưu trữ | **Không tự tin**, dù đã lưu DB | Có ký tự điều khiển, path, encoding nguy hiểm? |
| Nội dung HTTP response | Server lấy từ storage | Có thể bắt nguồn từ uploader không tin cậy | Có được ép download/cách ly khỏi origin ứng dụng? |

**Ranh giới quan trọng:** kiểm tra đầu vào phải diễn ra trên **server**, không chỉ thuộc tính `accept` trên HTML input. Phía client có thể gửi request HTTP trực tiếp hoặc sửa header mà trình duyệt không cho nhập qua giao diện.

## 3. Ba khái niệm dễ bị đánh đồng: extension, MIME, content signature

| Cơ chế | Mô tả | Giá trị | Giới hạn |
|---|---|---|---|
| **Filename extension** | Hậu tố tên tệp, ví dụ `.png`, `.pdf` | Hữu ích để áp chính sách hiển thị và loại tệp | Client có thể đổi tên; tên có thể có nhiều dấu chấm hoặc dấu cách |
| **Declared MIME** | `Content-Type` trong multipart/HTTP | Mô tả ý định truyền thông và xử lý | Client tự khai báo, có thể cố ý sai |
| **Magic bytes/signature** | Một số byte đặc trưng ở đầu file | Tốt hơn chỉ tin tên/header khi nhận diện định dạng | Chưa chứng minh toàn file hợp lệ, không loại trừ polyglot hoặc nội dung nguy hiểm |
| **Parser/structural validation** | Đọc cấu trúc theo định dạng bởi thư viện được quản lý | Kiểm tra dữ liệu thực phù hợp định dạng kỳ vọng | Parser có thể có lỗ hổng; cần phiên bản và resource limits |
| **Content disarm/reconstruction** | Giải mã rồi tạo lại nội dung an toàn khi nghiệp vụ cho phép | Giảm nhiều nội dung/metadata không cần thiết | Có thể làm mất thông tin; không áp dụng cho mọi loại tệp |
| **Malware scan** | Quét nội dung bằng công cụ phù hợp | Một lớp phát hiện bổ sung | Kết quả sạch không bảo đảm an toàn tuyệt đối |

Một ứng dụng chỉ cho upload PNG không nên tin `name="photo.png"` và `Content-Type: image/png`. Cần kiểm tra ít nhất chính sách loại tệp, kích thước và nội dung thực bằng **bộ nhận diện/parser đáng tin phù hợp use case**, đồng thời lưu và phục vụ tệp bằng cách hạn chế khả năng thực thi.

### 3.1. Một vài dấu hiệu định dạng phổ biến

| Định dạng | Dấu hiệu ban đầu phổ biến | Lưu ý |
|---|---|---|
| PNG | Bytes bắt đầu bằng `89 50 4E 47 0D 0A 1A 0A` | Signature chưa xác thực cấu trúc/chunk toàn tệp |
| JPEG | Thường bắt đầu `FF D8 FF` | Cần parser/kiểm tra kích thước và định dạng đầy đủ |
| PDF | Thường bắt đầu bằng `%PDF-` | PDF có thể chứa thành phần chủ động; policy cần xác định có chấp nhận không |
| ZIP | Thường có header `PK` và cấu trúc ZIP phù hợp | Docx/xlsx/jar cũng dùng container ZIP; cần kiểm tra kiểu logic bên trong |
| SVG | XML dạng đồ họa vector | Có thể mang nội dung hoạt động trong browser; không coi như ảnh raster |
| Plain text | Không có magic bytes phổ quát | Encoding và chính sách dữ liệu phải được định nghĩa |

**Không dùng chỉ một vài byte để kết luận đã loại trừ nội dung độc hại.** Các file hợp lệ có thể chứa dữ liệu bổ sung; tệp nén và tài liệu phức tạp cần kiểm tra sâu, hạn chế tài nguyên và đôi khi cách ly/chuẩn hóa.

## 4. Giao thức upload: multipart/form-data và điểm nhập liệu

Một HTTP request upload thông thường:

```http
POST /api/files HTTP/1.1
Host: staging.example.test
Authorization: Bearer <SYNTHETIC_TEST_TOKEN>
Content-Type: multipart/form-data; boundary=----demo-boundary

------demo-boundary
Content-Disposition: form-data; name="file"; filename="sample.txt"
Content-Type: text/plain

Synthetic fixture for upload testing.
------demo-boundary--
```

Ví dụ trên chỉ minh họa định dạng multipart. Boundary thật phải được client và thư viện HTTP tạo/ghi đúng với body; khi dùng `curl -F` hoặc thư viện test, **để client thiết lập boundary** thay vì gõ tay một giá trị cố định.

### 4.1. Những nơi scanner phải cấp dữ liệu hợp lệ

- **Method và media type:** `POST`/`PUT`, `multipart/form-data` hoặc `application/octet-stream` đúng hợp đồng.
- **Tên part:** `file`, `attachment` hoặc tên do API quy định.
- **Tên tệp:** dùng tên fixture được phép và thử biến thể bất thường riêng.
- **Bytes:** có file thật đúng định dạng, không chỉ chuỗi mô tả `"image.png"`.
- **Metadata khác:** `ownerId`, `documentType`, mô tả, folder ID nếu API yêu cầu.
- **Auth/CSRF:** cookie/token còn hiệu lực trong đúng ngữ cảnh và CSRF token nếu app dùng.
- **Trạng thái:** quota còn, dự án/folder tồn tại, user có quyền upload ở thư mục đích.

Một request luôn trả `415` vì gửi JSON thay vì multipart **không kiểm thử được trình xử lý nội dung file**. Tương tự, thiếu CSRF token và nhận `403` không tự chứng minh upload authorization đã đúng.

### 4.2. Ví dụ form HTML hợp lệ

```html
<form action="/api/files" method="post" enctype="multipart/form-data">
  <input type="hidden" name="_csrf" value="DYNAMIC_TEST_CSRF">
  <label>Chọn tệp
    <input type="file" name="file" accept=".png,.jpg,.pdf" required>
  </label>
  <button type="submit">Tải lên</button>
</form>
```

`accept` giúp chọn tệp trong UI, **không phải biện pháp kiểm soát server**. Nếu ứng dụng cần CSRF token, trình kiểm thử phải lấy token mới từ phiên hiện hành. Không hard-code một token thực vào source/report.

### 4.3. Lệnh gửi fixture an toàn trong staging

```bash
# Chỉ thực hiện trên staging đã được phê duyệt.
# fixtures/sample.txt là file tổng hợp do dự án tạo sẵn.
curl --request POST 'https://staging.example.test/api/files' \
  --header 'Authorization: Bearer <SYNTHETIC_TEST_TOKEN>' \
  --form 'file=@fixtures/sample.txt;type=text/plain'
```

Nếu API không cho `text/plain`, cần dùng fixture hợp lệ trong allowlist thực tế của nó. Đừng sử dụng file có dữ liệu cá nhân, bí mật production hoặc phần mềm độc hại để “thử scanner”.

## 5. Lập ma trận loại tệp được phép và bị từ chối

Trước khi chạy DAST, đội phát triển/AppSec nên phê duyệt **chính sách upload** gắn với nhu cầu nghiệp vụ. Ví dụ, ứng dụng chỉ nhận PNG/JPEG và PDF sẽ có bảng:

| Tình huống | Filename | Declared MIME | Nội dung thực | Kỳ vọng |
|---|---|---|---|---|
| PNG hợp lệ | `avatar.png` | `image/png` | PNG hợp lệ, kích thước phù hợp | Chấp nhận nếu actor có quyền |
| JPEG hợp lệ | `photo.jpg` | `image/jpeg` | JPEG hợp lệ | Chấp nhận theo chính sách |
| PDF hợp lệ | `report.pdf` | `application/pdf` | PDF đáp ứng policy | Chấp nhận hoặc xử lý ở vùng kiểm tra |
| MIME sai với bytes | `avatar.png` | `image/png` | Nội dung dạng HTML | Từ chối hoặc cách ly theo policy |
| Extension sai với bytes | `report.jpg` | `image/jpeg` | Nội dung PDF | Từ chối theo chính sách loại tệp |
| Extension không cho phép | `script.html` | `text/html` | HTML | Từ chối nếu chỉ hỗ trợ ảnh/PDF |
| File rỗng | `empty.png` | `image/png` | 0 byte | Từ chối nếu bắt buộc có nội dung |
| File vượt dung lượng | `large.png` | `image/png` | Vượt giới hạn đã phê duyệt | Từ chối với giới hạn tài nguyên |
| Tên có path | `../avatar.png` | `image/png` | PNG hợp lệ | Không dùng path client làm vị trí lưu |
| Tên có ký tự điều khiển | Tên từ fixture âm tính | Bất kỳ | Nội dung hợp lệ | Không làm hỏng parser, header hay path |
| Tệp đa định dạng | Tên trông giống định dạng được phép | Có thể khớp header | Nội dung có nhiều cách diễn giải | Cần chính sách rõ; không chỉ so magic bytes |

**Oracle** cho một ca bị từ chối không chỉ là `4xx`. Cần kiểm tra file **không được xuất bản**, không có đường truy cập công khai, metadata không bị ghi sai, không có nội dung được thực thi và không còn tệp tạm vượt chính sách. Một hệ thống có thể trả lỗi nhưng vẫn lưu file vào vùng public trước khi validation kết thúc.

## 6. Tên tệp bất thường và đường dẫn vượt thư mục

Đường dẫn do client cung cấp không được trở thành vị trí trên đĩa một cách trực tiếp. Lỗi **path traversal** xảy ra khi một giá trị có thể làm thao tác đọc/ghi thoát khỏi vùng được phép.

Ví dụ cố ý không an toàn bằng Java:

```java
// KHÔNG AN TOÀN: client kiểm soát vị trí tệp.
@PostMapping("/api/files")
void upload(@RequestPart("file") MultipartFile file) throws IOException {
    Path destination = Path.of("/srv/app/uploads",
                               file.getOriginalFilename());
    file.transferTo(destination);
}
```

`MultipartFile.getOriginalFilename()` do client cung cấp và có thể chứa path từ các hệ thống khác nhau. Nếu implementation hoặc filesystem cho phép các đoạn như `..` hay dấu phân cách thư mục, thao tác có thể ghi ra ngoài vùng dự định. Không phải mọi wrapper/framework đều xử lý path giống nhau, vì vậy cần xác minh cả **luồng dữ liệu lẫn API thực tế**.

### 6.1. Tập biến thể filename để test có kiểm soát

| Nhóm | Ví dụ an toàn để mô tả | Mục tiêu kiểm thử |
|---|---|---|
| Segment cha | `../sample.txt` | Server có tự coi đây là path không? |
| Nhiều segment cha | `../../sample.txt` | Có thể vượt vùng lưu trữ theo parser không? |
| Dấu phân cách Windows | `..\..\sample.txt` | Có normalization khác nhau giữa OS/runtime? |
| Đường dẫn tuyệt đối | `/tmp/sample.txt` | Server có bỏ qua storage root không? |
| Drive/UNC path | Tên tệp mang cú pháp path Windows | Server có coi làm path/đường mạng ngoài ý muốn không? |
| Ký tự Unicode chuẩn hóa khác | Hai cách biểu diễn cùng ký tự | Va chạm tên hoặc lệch validation/lookup? |
| Tên có khoảng trắng/chấm cuối | `sample.txt. ` | Phụ thuộc OS/proxy và chính sách tên |
| Phần mở rộng kép | `sample.png.html` | Logic kiểm tra extension nào? |
| Tên rất dài | Chuỗi có độ dài vượt ngưỡng | Giới hạn parser, filesystem và error handling |

**Giới hạn an toàn:** chỉ thử trên staging có thư mục, quyền và dữ liệu tổng hợp đã cô lập. Đặt một **file sentinel vô hại** bên ngoài vùng upload thử nghiệm để kiểm tra không bị ghi đè/đọc ra; không nhắm vào file hệ thống, secret hoặc đường dẫn của môi trường không được phép.

### 6.2. Vì sao chỉ xóa `../` là không đủ?

Chuỗi có thể trải qua **URL decoding, Unicode normalization, path normalization, hoặc nhiều tầng proxy/framework**. Nếu hệ thống kiểm tra một dạng nhưng lưu một dạng khác, các biến thể encoding và dấu phân cách có thể vượt qua bộ lọc. Việc tìm/thay một chuỗi ký tự không phải cách xây ranh giới thư mục đáng tin.

Biện pháp ưu tiên:

1. **Không dùng filename do client gửi làm storage key/path.**
2. Sinh **ID opaque** (ví dụ UUID) và ánh xạ tới tệp trong metadata server.
3. Dùng thư mục lưu **riêng, không phục vụ trực tiếp qua web root**, có quyền hệ điều hành tối thiểu.
4. Giữ tên client chỉ làm **display metadata đã được kiểm soát độ dài/ký tự**.
5. Với thao tác file bắt buộc theo path, chuẩn hóa/kiểm tra containment và cân nhắc **symlink, race condition, mount và quyền ghi**; ưu tiên API/storage service có bảo đảm cụ thể.

Một phép kiểm `path.normalize().startsWith(root)` có ích nhưng **chưa đủ** nếu kẻ tấn công kiểm soát symlink trong thư mục, có thể tạo đường đua giữa bước kiểm tra và mở file hoặc tồn tại khác biệt filesystem.

## 7. Lưu file an toàn: định danh server và vùng cách ly

Luồng đề xuất cho một dịch vụ upload:

```text
Client filename      -> Chỉ lưu metadata hiển thị đã giới hạn
Client MIME          -> Dữ liệu đầu vào cần đối chiếu
Content stream       -> Giới hạn dung lượng + xác định loại + kiểm tra parser
Server generated ID  -> Khóa nội bộ để lưu file
Private storage      -> Không thực thi, không có URL web trực tiếp
Ownership metadata   -> userId, tenantId, permitted file type, state
Scan/transform state -> PENDING / APPROVED / REJECTED theo policy
Download endpoint    -> Kiểm tra quyền, truy xuất, streaming với headers an toàn
```

Ví dụ một service Java/Spring ở mức **pseudocode kiến trúc**:

```java
// Minh họa API nghiệp vụ: fileVerifier và privateStore là abstraction
// của dự án, không phải class có sẵn trong Spring.
@PostMapping(value = "/api/files",
             consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<UploadReceipt> upload(
        @RequestPart("file") MultipartFile file,
        Authentication actor) throws IOException {

    authorization.requireUploadPermission(actor);
    if (file.isEmpty() || file.getSize() > MAX_UPLOAD_BYTES) {
        throw new InvalidUploadException("Invalid upload size");
    }

    // Kiểm tra bytes trong luồng, loại tệp được phép, kích thước
    // thực khi đọc và các giới hạn parser theo chính sách.
    VerifiedFile verified = fileVerifier.verifyAndLimit(
        file.getInputStream(), MAX_UPLOAD_BYTES);

    String id = UUID.randomUUID().toString();
    privateStore.saveNew(id, verified); // Không dùng originalFilename.
    metadata.createPending(id, actor.getName(), verified.contentType());
    return ResponseEntity.accepted().body(new UploadReceipt(id));
}
```

**Không copy đoạn mã minh họa thành endpoint production khi thiếu implementation của `verifyAndLimit`, `saveNew` và kiểm soát giao dịch.** Thực tế cần close stream, xử lý partial writes, giới hạn ở proxy/server/app/storage, kiểm tra race và tính nguyên tử giữa metadata và object, quét tệp trước khi public, cùng cleanup khi thất bại. Giới hạn `file.getSize()` **chưa thay thế** việc đếm bytes thật khi streaming.

### 7.1. Lưu trữ cloud/object storage

Với object storage, việc dùng key theo `user input` cũng có rủi ro tương tự path. Hãy sinh key opaque với prefix server quản lý, ràng buộc tenant/owner trong metadata và chính sách truy cập, không cấp quyền list/read toàn bucket cho client. Nếu dùng **presigned upload URL**, giới hạn object key, thời hạn, method, content length/type nếu cơ chế hỗ trợ, và xác minh file server-side **sau khi upload hoàn thành**; chữ ký chỉ chứng minh quyền upload theo điều kiện ký, không chứng minh nội dung đã an toàn.

### 7.2. Tệp chờ quét không được tải xuống sớm

Nếu hệ thống dùng hàng đợi quét malware hoặc chuyển đổi ảnh, metadata nên thể hiện trạng thái `PENDING`, `APPROVED`, `REJECTED`. **Chỉ cho tải/hiển thị sau khi đạt chính sách**; tránh tình trạng API trả file ở thời điểm upload vừa xong nhưng trước khi scanner xử lý. Phân biệt `202 Accepted` với “đã được công bố”, và test cả kết quả cuối của job bất đồng bộ.

## 8. Tải xuống: ID không phải bằng chứng có quyền đọc

Nhiều hệ thống phục vụ tệp qua một endpoint như:

```text
GET /api/files/{fileId}/download
```

Khi client cung cấp `fileId`, ứng dụng phải xác định **tệp đó có thuộc tài nguyên mà người gọi được phép đọc hay không**, không chỉ kiểm tra có đăng nhập hoặc có record trong database.

Ví dụ dữ liệu tổng hợp:

| Tệp | Tenant | Chủ sở hữu | Actor thử |
|---|---|---|---|
| `file-a` | `tenant-blue` | `alice-blue` | Alice được phép đọc |
| `file-b` | `tenant-blue` | `bob-blue` | Alice **không** được phép đọc nếu không được chia sẻ |
| `file-c` | `tenant-red` | `carol-red` | Alice bị từ chối chéo tenant |

**BOLA/IDOR** có thể xảy ra khi Alice thay `file-a` thành `file-b` trong URL và nhận được bytes của Bob. File ID khó đoán **không thay thế authorization**. Cần kiểm tra từng request ở tầng service/storage, kể cả `GET`, `HEAD`, `Range` hoặc link download có chữ ký khi được hỗ trợ.

### 8.1. Luồng tải xuống an toàn

```mermaid
flowchart TD
    A["GET /api/files/{fileId}/download"] --> B["Authentication: xác định actor"]
    B --> C["Lookup metadata từ ID opaque"]
    C --> D{"Tệp tồn tại + thuộc quyền actor/tenant?"}
    D -- "Không" --> E["403 hoặc 404 theo policy; không đọc bytes"]
    D -- "Có" --> F{"File được phê duyệt công bố?"}
    F -- "Không" --> G["Từ chối hoặc trạng thái chờ rõ ràng"]
    F -- "Có" --> H["Mở file từ private storage an toàn"]
    H --> I["Xác định content type và filename hiển thị"]
    I --> J["Set Content-Disposition / nosniff / cache policy"]
    J --> K["Stream response có kiểm soát"]
```

Thứ tự quan trọng: **kiểm tra quyền trước khi mở và truyền nội dung**. Nếu server trả một phần dữ liệu rồi mới phát hiện hết quyền, response có thể đã lộ thông tin dù status cuối báo lỗi.

## 9. Download bằng đường dẫn trực tiếp: path traversal và các lớp parser

Một endpoint cố ý không an toàn:

```java
// KHÔNG AN TOÀN: giá trị request quyết định đường dẫn đọc.
@GetMapping("/api/download")
ResponseEntity<byte[]> download(@RequestParam String name) throws IOException {
    Path path = Path.of("/srv/app/files").resolve(name);
    return ResponseEntity.ok(Files.readAllBytes(path));
}
```

Với `name` từ query, các dạng biểu diễn có segment cha hoặc dấu phân cách khác có thể làm `resolve(name)` chỉ tới vùng ngoài thư mục dự định. Ngoài traversal, `Files.readAllBytes` trên file lớn còn có thể tiêu thụ RAM quá mức; download nên stream trong giới hạn phù hợp.

### 9.1. Các lớp kiểm tra cho endpoint download

| Trường hợp | Điều phải xác minh | Sai lầm thường gặp |
|---|---|---|
| Path chứa `..` | Có thể vượt storage root không? | Chỉ tìm chuỗi `../` ở một tầng |
| URL percent-encoded | Framework đã decode mấy lần và dùng giá trị nào? | Validation trước decode nhưng file API sau decode |
| Dấu phân cách Windows/Unix | Runtime xử lý `\` và `/` ra sao? | Chỉ test trên một OS nhưng deploy OS khác |
| Path tuyệt đối | API có nhận đường dẫn tuyệt đối không? | `resolve` vào root nhưng vô tình cho phép bỏ root |
| Tệp có symlink | Symlink có trỏ ngoài vùng cho phép? | Check containment trước rồi follow symlink khi mở |
| Tên file rất dài | Có giới hạn độ dài/encoding không? | Gây lỗi/tràn log hoặc rò internal path |
| ID không tồn tại | Có trả lỗi nhất quán không? | Lộ path vật lý qua exception |
| ID thuộc user/tenant khác | Có kiểm tra quyền trước streaming không? | Authenticated nhưng thiếu object authorization |
| `Range` và `HEAD` | Các phương thức/biến thể có cùng guard không? | Chỉ bảo vệ `GET` thông thường |

Các biến thể được dùng để kiểm thử trên **staging có fixture vô hại**; không tìm, tải hoặc thử đọc secret của hệ điều hành hay tài nguyên ngoài phạm vi.

### 9.2. Thiết kế khuyến nghị: chỉ nhận ID opaque

Thay vì `/download?path=/folder/name.ext`, thiết kế `/api/files/{fileId}/download`, nơi `fileId` được tra từ record do server quản lý. Metadata chứa `ownerId`, `tenantId`, `storageKey`, `approvedState` và `displayName`. Mỗi request cần:

1. Xác thực và lấy context tenant/role.
2. Tìm record tệp theo ID opaque.
3. Xác minh **quyền đối với bản ghi** cùng tenant/chủ sở hữu/chia sẻ theo policy.
4. Xác minh trạng thái được công bố.
5. Tra key nội bộ, không xây path từ filename hoặc query.
6. Mở và stream file từ storage riêng, kiểm soát symlink/race phù hợp backend.
7. Trả header và cache policy đúng độ nhạy của dữ liệu.

Nếu phải hỗ trợ path tương đối do nghiệp vụ xác định, nên ánh xạ lựa chọn vào **allowlist server-side**; không cấp quyền đọc path tùy ý theo input.

## 10. Content-Type và Content-Disposition khi trả file

Một file hợp lệ về cấu trúc vẫn có thể gây vấn đề khi trình duyệt xử lý sai **HTTP response headers**. Ví dụ file do người dùng upload mang nội dung HTML rồi được phục vụ inline từ cùng origin ứng dụng có thể gây **stored XSS** tùy cách render và chính sách browser.

### 10.1. Header khi buộc tải xuống

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="synthetic-report.txt"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store

<synthetic file bytes>
```

- **`Content-Type`:** mô tả media type response; `application/octet-stream` thường phù hợp khi cung cấp nội dung tải xuống không cần render inline.
- **`Content-Disposition: attachment`:** yêu cầu trình duyệt xử lý như file đính kèm thay vì hiển thị trực tiếp. Tên tệp nên do server dựng an toàn; chú ý encode tên Unicode và tránh ký tự điều khiển.
- **`X-Content-Type-Options: nosniff`:** ngăn một số hành vi MIME sniffing không mong muốn; là **lớp bổ trợ**, không thay thế việc loại tệp, cách ly origin hay xử lý nội dung.
- **`Cache-Control`:** với tài liệu riêng tư nên dùng chính sách cache phù hợp, ví dụ `private, no-store` theo yêu cầu sản phẩm; không áp dụng máy móc cho file công khai.

**Không có một header đơn lẻ bảo đảm an toàn tuyệt đối.** Trình duyệt, plugin, cách tải về và cách người dùng mở file vẫn có thể khác nhau. Với nội dung không tin cậy có thể hiển thị, cân nhắc **origin/domain phục vụ file riêng**, chính sách CSP/sandbox thích hợp và loại bỏ nội dung chủ động theo nhu cầu nghiệp vụ.

### 10.2. Tên tệp trong Content-Disposition

Không nên nối trực tiếp tên tệp do uploader cung cấp vào header:

```java
// KHÔNG AN TOÀN về mặt thiết kế:
String header = "attachment; filename=\"" + originalFilename + "\"";
```

Nếu tên chứa dấu nháy, dấu xuống dòng, encoding không mong đợi hoặc giá trị không phù hợp HTTP header, có thể làm hỏng cách parse hoặc tạo rủi ro phản hồi. Dùng API tạo header của framework có **kiểm soát ký tự, giới hạn độ dài và encoding**. Khi cho tên Unicode, dùng cơ chế encoding theo chuẩn của header, kiểm tra hành vi các client cần hỗ trợ; không tự nối chuỗi `filename*=...` bằng thao tác thiếu kiểm chứng.

### 10.3. SVG/HTML/PDF và rendering inline

| Nội dung | Rủi ro khi serve inline | Hướng kiểm soát |
|---|---|---|
| HTML do user cung cấp | Có thể thực thi script/ảnh hưởng origin | Không cho upload loại này nếu không cần; không serve cùng origin ứng dụng |
| SVG | Có thể có khả năng hoạt động tùy context | Ưu tiên rasterize/kiểm soát SVG nghiêm ngặt và cách ly |
| PDF | Viewer và thành phần chủ động phức tạp | Policy parser/scan, download an toàn hoặc viewer cách ly |
| Ảnh raster | Parser có thể có lỗi, ảnh cực lớn gây tải | Giới hạn kích thước, decode/transform bằng thư viện được cập nhật |
| Văn bản | Có thể bị phản ánh vào HTML hoặc sai encoding | Content type đúng và escape khi render trong UI |

Nếu business bắt buộc preview inline, cần đánh giá **origin, CSP, sandbox, loại file và browser flow** cùng AppSec; không coi `attachment` luôn tương đương với việc nội dung đã được làm sạch.

## 11. File nén, tệp đa định dạng và phân tích nội dung

Một file `.zip` nhỏ có thể giải nén thành lượng dữ liệu rất lớn hoặc chứa đường dẫn file nhằm thoát thư mục giải nén. Vì vậy test upload archive khác với test upload một file PNG đơn giản.

### 11.1. Zip Slip: path bên trong archive

Ví dụ một entry có tên `../unpacked/sentinel.txt` là dấu hiệu cần kiểm tra khi ứng dụng **giải nén**. Không được tin path nằm trong archive chỉ vì archive đã được upload vào thư mục an toàn.

```text
archive.zip
  ├── images/photo-a.png
  ├── images/photo-b.png
  └── ../unpacked/sentinel.txt   <- tên entry bất thường
```

Phòng vệ gồm:

1. Giới hạn **tổng số entry, kích thước giải nén, tỷ lệ nén, độ sâu, CPU/thời gian và số file**.
2. Kiểm tra tên entry, từ chối path tuyệt đối/segment cha và các kiểu link nguy hiểm.
3. Giải nén vào thư mục riêng của run, dùng API filesystem có kiểm soát tạo/mở file, tính cả symlink/race.
4. Không thực thi nội dung đã giải nén; áp chính sách loại tệp lên từng entry nếu cần.
5. Xóa/quarantine khi parse bị lỗi; không publish trước khi hoàn tất.

**DAST chỉ gửi archive nhỏ với entry marker vô hại** nếu đã được phép kiểm tra giải nén; không cần sử dụng zip bomb thực, file khai thác hoặc dữ liệu nhạy cảm. Có thể xác minh bộ lọc giới hạn qua unit/integration test có tài nguyên chặn cứng.

### 11.2. Polyglot và metadata

Một file có thể được nhiều trình xử lý hiểu theo nhiều cách, hoặc chứa phần đính kèm/metadata không mong đợi. Thử nghiệm chỉ với magic bytes đầu file có thể bỏ sót. Chính sách nên xác định **định dạng thực sự cần**: ví dụ chỉ ảnh raster đã được decode và re-encode lại, tài liệu PDF có giới hạn, hay file gốc được tải xuống như attachment từ origin riêng.

### 11.3. Quét malware không thay thế thiết kế storage

Dù có antivirus/quét malware, file vẫn phải được **lưu riêng, không thực thi, không truy cập công khai trước khi duyệt, và kiểm tra quyền download**. Scanner có thể lỗi hoặc trả `unknown`; trạng thái đó **không phải APPROVED** theo chính sách an toàn.

## 12. Giới hạn tài nguyên: số byte, tốc độ và parser

Không nên chỉ kiểm tra `Content-Length` hoặc metadata `MultipartFile.getSize()` rồi tin hoàn toàn. Một client có thể dùng streaming/chunked transfer, hoặc một parser giải nén dữ liệu lớn hơn nhiều so với kích thước upload ban đầu.

| Lớp | Giới hạn cần cân nhắc | Bằng chứng khi test |
|---|---|---|
| Reverse proxy/API gateway | Tổng request size, timeout, kết nối | Request quá giới hạn được từ chối sớm |
| Web server/multipart parser | Số part, kích thước mỗi part, filename length | Không tạo quá nhiều temp files hoặc tràn bộ nhớ |
| Upload application | Bytes thực khi streaming, concurrency, quota mỗi user | Không ghi file vượt quota vào vùng public |
| Content parser | Pixel/image dimensions, trang PDF, recursion/CPU | Parser có timeout và giới hạn được áp |
| Archive extractor | Entry count, total expanded bytes, ratio, path depth | Không tạo file ngoài thư mục hoặc chiếm đĩa |
| Storage | Tổng quota, object count, retention, temp cleanup | Tệp thất bại được dọn hoặc cách ly |
| Download | Streaming, range, rate limit, access control | Không tải toàn file vào RAM tùy ý |

Trên staging, ưu tiên **giới hạn nhỏ và fixture tổng hợp**, đồng thời định nghĩa tiêu chí ngừng test nếu xuất hiện `429`, `5xx` tăng nhanh hoặc tải hạ tầng vượt mức được phê duyệt. Không cần tạo tệp cực lớn hoặc gây quá tải để chứng minh thiết kế giới hạn có tồn tại; có thể bổ sung unit test tại ranh giới cấu hình.

### 12.1. Kiểm thử file rỗng và biên dung lượng

Nếu chính sách yêu cầu `1 byte <= size <= MAX`, test ít nhất: 0 byte, một file hợp lệ nhỏ, file sát giới hạn, file vừa vượt ngưỡng nhưng **vẫn nằm trong ngân sách môi trường thử**. Khi giá trị MAX quá lớn, dùng test unit/integration với giới hạn test nhỏ có thể an toàn và ít tốn tài nguyên hơn. Kiểm tra cả **trạng thái file tạm và metadata sau từ chối**.

## 13. Thiết kế dữ liệu test: synthetic fixtures và “sentinel” vô hại

Một bộ test có thể tổ chức theo **mục đích kiểm chứng**, không phụ thuộc việc có những file thật từ production:

| Fixture | Nội dung | Mục tiêu |
|---|---|---|
| `valid-png-1x1.png` | Ảnh PNG 1×1 hợp lệ, không chứa PII | Positive upload image |
| `valid-document.pdf` | PDF tối giản do test tạo | Positive document upload |
| `valid-note.txt` | Văn bản giả có đánh dấu test | Positive nếu API cho text |
| `mime-mismatch.txt` | Text vô hại, khai báo `image/png` ở request | Kiểm tra không tin MIME header |
| `extension-mismatch` | PNG hợp lệ đặt tên `file.pdf` | So sánh extension và nội dung |
| `zero-byte.png` | File rỗng | Quy tắc tệp bắt buộc có dữ liệu |
| `invalid-name` | Filename chứa segment cha/Unicode/độ dài biên | Không dùng path client để ghi |
| `valid-small-zip.zip` | Archive nhỏ với file thử | Positive nếu ứng dụng cho zip |
| `zip-entry-traversal.zip` | Archive nhỏ chỉ có marker vô hại và entry bất thường | Kiểm tra extraction trong vùng cô lập |
| `sentinel-outside-root.txt` | Chuỗi định danh test bên ngoài storage root giả lập | Xác nhận không ghi/đọc ra ngoài vùng |

Với tệp có thể sinh script, nên **sinh từ dữ liệu không nhạy cảm** và so hash để xác minh không thay đổi bất ngờ. Không cần tạo malware, payload thực thi hay file có secret. Có thể giữ fixture trong bộ test riêng hoặc tạo khi pipeline chạy, miễn file đó đã được phê duyệt và có thể tái hiện.

### 13.1. Một file text mẫu

```text
SYNTHETIC_UPLOAD_FIXTURE
Owner: test-user-a
Tenant: test-tenant-blue
No real customer data.
```

Trường owner/tenant trong **nội dung tệp** chỉ là text kiểm thử; nó **không tự xác thực** người upload. Quyền thật phải đến từ session/token và metadata server. Điều này hữu ích khi kiểm tra sai sót: server không được trao quyền chỉ vì tên/nội dung file tự khai là thuộc một tenant.

## 14. Kiểm thử download bằng role, tenant và response oracle

Ma trận tối thiểu:

| Actor | Tài nguyên | Request | Kết quả theo policy minh họa |
|---|---|---|---|
| Anonymous | `file-a` riêng tư | `GET /api/files/file-a/download` | `401` hoặc từ chối xác thực |
| Alice | `file-a` của Alice | `GET` | `200` với nội dung đúng, headers đúng |
| Alice | `file-b` của Bob (cùng tenant) | `GET` | `403/404` theo hợp đồng, không trả bytes của Bob |
| Alice | `file-c` (tenant khác) | `GET` | Từ chối, không tiết lộ nội dung tenant khác |
| Bob | `file-b` của Bob | `GET` | `200` và file đúng |
| Alice | ID không tồn tại | `GET` | `404` hoặc kết quả được định nghĩa |
| Alice | File đang `PENDING` | `GET` | Không tải nội dung chưa được duyệt |
| Alice | `file-a` có yêu cầu Range | `GET` với `Range` | Quyền vẫn được kiểm tra trước khi gửi bytes |
| Alice | `file-a` với `HEAD` | `HEAD` | Không rò metadata ngoài policy |

**Oracle dương tính** gồm content bytes/hash fixture, đúng owner, content type, content disposition và cache policy. **Oracle âm tính** gồm response không chứa marker của người khác, không có side effect hoặc rò metadata theo policy. Nếu response `404` đơn giản vì fixture `file-b` chưa được seed, bài test **chưa chứng minh authorization đúng**.

### 14.1. Kịch bản Gherkin

```gherkin
Feature: Tải tệp lên và xuống trong staging

  Scenario: Alice tải lên PNG hợp lệ
    Given Alice đăng nhập trong tenant blue
    And tệp valid-png-1x1.png thuộc bộ fixture tổng hợp
    When Alice upload tệp với multipart và content type hợp lệ
    Then hệ thống ghi nhận tệp thuộc Alice và tenant blue
    And tệp chỉ được tải xuống khi đáp ứng chính sách kiểm tra

  Scenario: Không tin MIME khai báo
    Given fixture mime-mismatch.txt có nội dung text vô hại
    When Alice upload fixture đó nhưng khai báo image/png
    Then ứng dụng từ chối hoặc cách ly theo chính sách định dạng
    And nội dung không được phục vụ công khai

  Scenario: Không dùng đường dẫn từ filename
    Given storage root staging có sentinel vô hại bên ngoài
    When Alice upload tệp hợp lệ với filename chứa segment cha
    Then ứng dụng từ chối hoặc lưu bằng ID do server tạo
    And sentinel bên ngoài storage root không thay đổi

  Scenario: Không tải tệp của khách hàng khác
    Given file-b thuộc Bob và tồn tại trong staging
    When Alice yêu cầu tải file-b qua download API
    Then hệ thống từ chối theo hợp đồng phân quyền
    And response không chứa nội dung riêng tư của Bob
```

### 14.2. Pseudocode HTTP test với hai phiên riêng

```python
# Pseudocode; clients và fixtures do dự án cấp trong staging.
def test_download_is_owner_scoped(clients, fixtures):
    alice = clients.for_user("alice-blue")
    bob = clients.for_user("bob-blue")
    file_b = fixtures.approved_file_for("bob-blue")

    assert alice.get("/api/me").json()["userId"] == "alice-blue"
    assert bob.get("/api/me").json()["userId"] == "bob-blue"

    own = bob.get(f"/api/files/{file_b.id}/download")
    assert own.status_code == 200
    assert own.content == file_b.expected_bytes

    foreign = alice.get(f"/api/files/{file_b.id}/download")
    assert foreign.status_code in (403, 404)  # Chốt theo hợp đồng thật.
    assert file_b.private_marker not in foreign.content
```

Mã chỉ minh họa; một test thực nên **chọn một mã status kỳ vọng cụ thể** theo hợp đồng thay vì chấp nhận mọi `403/404`, đồng thời đảm bảo ID/file thuộc Bob tồn tại trước test và xác minh session không bị trộn.

## 15. Cách ZAP quan sát upload/download và những giới hạn

**OWASP ZAP** là công cụ DAST cho HTTP(S) và có thể ghi nhận request/response upload/download khi đã đi qua proxy hoặc khi scanner thực hiện các request trong phạm vi. Tuy nhiên crawler truyền thống **không tự tạo một file nhị phân hợp lệ hoặc hoàn thành mọi workflow**, và active scan không tự hiểu quan hệ owner/tenant.

### 15.1. Quy trình cấu hình DAST

1. **Phê duyệt phạm vi:** origin staging, endpoint upload/download, account/tenant, số request và phương thức được phép.
2. **Seed synthetic fixture:** tạo file nhỏ hợp lệ, file marker từ chối và các record owner/tenant rõ ràng.
3. **Context/User:** xác thực chính xác, lưu cookie/token riêng; kiểm tra `/api/me` trước khi scan.
4. **Tạo positive upload:** gửi multipart hợp lệ qua test harness hoặc browser theo workflow.
5. **Xác minh outcome:** nếu trả `202` thì chờ trạng thái cuối đã định; nếu `201` thì kiểm tra metadata/ID và đường download.
6. **Tạo negative variations:** MIME mismatch, tên bất thường, file rỗng, size limit và quyền download chéo với dữ liệu vô hại.
7. **Quan sát trong ZAP:** request method, form parts, headers, response body/status, redirect, auth failures, cache/content headers; làm sạch token/PII.
8. **Triage và retest:** đối chiếu source SAST, thiết lập oracle và xác nhận trạng thái dữ liệu.

**Không tự động gửi active scan tới mọi chức năng upload/đọc archive**: scanner có thể lưu nhiều file, kích hoạt parser hoặc làm đầy quota. Chỉ thực hiện phép thử đã được phép, giới hạn concurrency/rate, reset dữ liệu và dừng khi xuất hiện lỗi hạ tầng.

### 15.2. ZAP Baseline chỉ giúp một phần

```bash
# Minh họa: chỉ chạy khi seed và các liên kết trong scope đã an toàn.
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test \
  -m 2 -r zap-baseline.html -J zap-baseline.json
```

Baseline thường dùng spider và passive scanning; nó **không tạo ra toàn bộ upload test**, không biết file fixture nào thuộc Alice hay Bob, không tự xác minh path traversal, và không mặc nhiên đi sâu vào flow có phiên/CSRF. Bản scan có `0 alerts` không chứng minh upload/download đã an toàn.

Để test workflow có file thực, hãy dùng **API test harness, proxy-recorded request, Automation Framework/scripts tương thích với ZAP phiên bản hiện có**, rồi theo dõi request/response đã được thực thi. Tên tùy chọn, add-on, khả năng tự upload và cách chạy Scan as User có thể thay đổi theo phiên bản; xác minh cấu hình cụ thể.

### 15.3. Đừng quên response binary và stream

Đối với download, scanner có thể không giữ toàn bộ body nhị phân hoặc làm báo cáo quá lớn. Test harness nên xác minh **hash/độ dài/marker fixture** bằng một phương thức kiểm soát, không đính kèm file nhạy cảm vào báo cáo. Với `206 Partial Content` và `Range`, cũng cần kiểm tra quyền và metadata như tải thông thường.

## 16. Semgrep/CodeQL giúp tìm đường nguy hiểm trong source

DAST quan sát hành vi cụ thể; SAST có thể tìm nơi dùng input làm đường dẫn hoặc phân phối file chưa được DAST thăm tới.

### 16.1. Những nguồn và sink đáng rà soát

| Loại vấn đề | Source | Sink/API cần review |
|---|---|---|
| Upload traversal | `MultipartFile.getOriginalFilename()` | `Path.resolve`, `Files.copy`, `transferTo`, object key |
| Download traversal | Query/path parameter, metadata chưa đáng tin | `Path.of`, `resolve`, `Files.newInputStream`, `readAllBytes` |
| BOLA/IDOR | `fileId` do HTTP caller cung cấp | Storage lookup/stream trả bytes mà thiếu guard owner/tenant |
| MIME/trình duyệt | Client `getContentType()`, filename, bytes | Header `Content-Type`/`Content-Disposition`, public file serving |
| Archive extraction | Entry name trong ZIP/TAR | File creation/extraction ra filesystem |
| Resource limits | File stream, archive entry, body | `readAllBytes`, parser, zip extractor, memory buffer |
| Tệp chưa được duyệt | Metadata `PENDING`/`REJECTED` | Download URL hoặc public bucket/object |

**Không dùng tên API để khẳng định chắc chắn lỗ hổng.** `Path.resolve` trên một key opaque do server sinh khác với `resolve` trực tiếp trên filename của client. Cần xem **source → propagation → guard → sink**, các điều kiện nhánh và cách storage thực thi.

### 16.2. Rule Semgrep minh họa tìm nơi dùng tên file client

```yaml
rules:
  - id: java-review-upload-original-filename
    languages: [java]
    severity: WARNING
    message: Kiểm tra tên tệp do client gửi có đi tới đường dẫn lưu trữ không.
    pattern: $FILE.getOriginalFilename()
```

Đây là rule **review-entrypoint**, không phải rule chứng minh path traversal. Nó sẽ bắt cả đoạn mã chỉ lưu display name an toàn và có thể bỏ sót wrappers hoặc việc lấy tên file bằng API khác. Cần bổ sung rule theo dataflow và các test dương/âm phù hợp với stack Java/Spring.

Lệnh minh họa khi rule được lưu trong `rules/java-upload-review.yml`:

```bash
semgrep scan --config rules/java-upload-review.yml \
  --json --output semgrep-upload-report.json .
```

### 16.3. CodeQL và đường đi liên thủ tục

**CodeQL** có thể phân tích quan hệ cú pháp/luồng dữ liệu tùy ngôn ngữ, truy vấn và mô hình thư viện. Với một finding upload traversal, reviewer có thể đọc:

```text
HTTP multipart filename
    → Controller.upload(...)
    → FileService.store(...)
    → buildStoragePath(...)
    → Files.copy/open/move (filesystem sink)
```

Hỏi các câu:

- Filename có được thay bằng key random trước khi chọn path không?
- Method nào normalize/canonicalize? Có kiểm tra containment và symlink không?
- Tên client chỉ được dùng làm metadata hay ảnh hưởng key/path?
- Có nhiều implementation storage theo profile, cloud/local hoặc feature flag?
- Đường lỗi/exception có để lại tệp ở public storage không?
- Với download, kiểm tra quyền có **dominate** thao tác đọc/stream không, và guard có đúng tenant/owner?

CodeQL/Semgrep không nhất thiết có model cho storage wrapper tùy chỉnh. Kết quả không có alert có thể là **thiếu coverage/model**, không phải bằng chứng toàn bộ luồng file an toàn. Cần bổ sung code review và DAST/API test có fixture đúng.

## 17. Phân biệt false positive, false negative và thiếu tiền điều kiện

| Quan sát | Khả năng giải thích | Cần xác minh |
|---|---|---|
| SAST báo `getOriginalFilename()` | Có thể chỉ dùng tên để hiển thị | Có ghép thành filesystem path/key không? |
| SAST báo `Path.resolve(name)` | Có thể nguy hiểm khi `name` từ client | `name` có phải key opaque/trusted allowlist không? |
| DAST upload trả `415` | Sai media type/request shape | Đã gửi multipart đúng hợp đồng chưa? |
| DAST upload trả `403` | Có thể do thiếu CSRF hoặc auth | Preflight danh tính và CSRF trước khi kết luận quyền |
| Upload trả `201` dù MIME sai | Có thể lỗi validation, có thể policy cho phép | Loại tệp thực, trạng thái publish, chính sách dự án |
| Upload trả `400` nhưng file vẫn có URL công khai | Lỗi thứ tự xử lý hoặc cleanup | Kiểm tra metadata, storage, truy xuất file sau từ chối |
| File tải từ link khác chủ trả `404` | Có thể là từ chối đúng hoặc fixture không tồn tại | Chứng minh record tồn tại bằng tài khoản chủ |
| ZAP không báo lỗi ở endpoint file | Chưa có fixture/không khám phá route | Request, context, headers, method và coverage |
| Download qua `Range` thiếu check quyền | Đường code khác với GET thông thường | Test quyền và phân tích route/filter thực tế |
| File đã được duyệt nhưng vẫn serve HTML inline | Có thể tạo nguy cơ stored XSS | Response header, origin, policy tệp và cách browser xử lý |

### 17.1. Quy trình triage cụ thể

1. Ghi commit/build, tool/rule version, URL, actor/tenant, scope và loại fixture.
2. **Chạy positive control**: upload file hợp lệ, nhận record do server sinh, xác nhận tệp được phép download đúng owner.
3. Chọn **một sai lệch**: MIME mismatch, tên bất thường, ID khác owner, trạng thái chưa được duyệt, file vượt giới hạn.
4. Xác minh tầng từ chối: parser, schema, auth, CSRF, antivirus, authorization hay storage.
5. Kiểm tra **trạng thái sau request**, không chỉ status: có file tạm/public, metadata sai, tác dụng phụ hoặc file bị ghi ra ngoài root không?
6. Đối chiếu code nguồn, source–sink và mọi nhánh tới storage.
7. Phân loại `CONFIRMED`, `FALSE_POSITIVE`, `NEEDS_REVIEW` hoặc `BLOCKED`, với owner và bằng chứng.
8. Sửa nguyên nhân gốc, thêm regression test, scan lại đúng build và ghi giới hạn còn lại.

Không suppress một finding upload chỉ vì scanner gửi sai file rồi nhận `400`. Khi request không vào được nhánh lưu/trả file, kết quả DAST chưa đủ để xác minh finding.

## 18. Quy trình CI/CD: từ fixture tới release gate

Một pipeline nên tách **kiểm thử mã**, **chuẩn bị staging**, **test upload/download** và **đối chiếu bằng chứng**:

```mermaid
flowchart TD
    A["Commit / pull request"] --> B["SAST Semgrep/CodeQL + unit tests"]
    B --> C["Build và deploy staging cô lập"]
    C --> D["Seed users, tenants và synthetic files"]
    D --> E["Auth preflight + upload baseline hợp lệ"]
    E --> F{"Baseline có kết quả mong đợi?"}
    F -- "Không" --> X["BLOCKED: sửa fixture/schema/session"]
    F -- "Có" --> G["Upload negative cases: MIME, tên, kích thước"]
    G --> H["Download tests: owner, tenant, Range, headers"]
    H --> I["Kiểm tra storage state + cleanup"]
    I --> J{"Coverage và security gate đạt?"}
    J -- "Không" --> K["FAIL/NEEDS_REVIEW/BLOCKED có owner"]
    J -- "Có" --> L["Report đã redact + đánh giá phát hành"]
```

| Job | Mục tiêu | Bằng chứng phải ghi |
|---|---|---|
| `sast-file-paths` | Tìm source–sink file/path/response liên quan | Rule/query ID, commit, snippet đã làm sạch |
| `fixture-seed` | Tạo owner A/B, tenant blue/red, file mẫu | Fixture version và ID test, không có PII |
| `upload-positive` | Request multipart hợp lệ, xác minh trạng thái cuối | Status, server file ID, content type kiểm chứng |
| `upload-negative` | MIME/extension/filename/size bất thường | Kết quả, sự vắng mặt của file ngoài policy |
| `download-authz` | Owner, cross-owner, cross-tenant và missing ID | Response, bytes hash/marker, trạng thái quyền |
| `download-headers` | Content-Disposition, nosniff, cache, Range | Header và bytes theo hợp đồng |
| `cleanup` | Không để file tạm, object công khai, quota bị chiếm | Run ID, state before/after |
| `release-gate` | Triage vấn đề và coverage bắt buộc | `PASS/FAIL/NEEDS_REVIEW/BLOCKED`, ngoại lệ có hạn |

### 18.1. Các trạng thái không được trộn

- **PASS:** preflight và các test bắt buộc đạt, không còn vấn đề mức chặn đã xác minh theo chính sách.
- **FAIL:** phát hiện lỗi có bằng chứng, ví dụ Alice download được bytes của Bob hoặc filename client dẫn tới ghi ngoài thư mục.
- **NEEDS_REVIEW:** chưa chắc một biến thể có hợp lệ/khai thác được không; cần review config/parser/môi trường.
- **BLOCKED:** không có session, không tạo được fixture, ZAP không gửi đúng multipart, không truy xuất staging, scanner hỏng.
- **ACCEPTED_RISK:** ngoại lệ được phê duyệt với owner, phạm vi, lý do, hạn xem lại; không dùng để lấp khoảng trống không có bằng chứng.

Đây là **nhãn nội bộ minh họa**, không phải các trạng thái mặc định của mọi công cụ.

### 18.2. Quyền CI và bảo vệ artifact

Scanner chỉ nên có quyền với **môi trường staging**, credential thử TTL ngắn và scope tối thiểu. Không đưa raw bearer token, cookie, signed download URL hay nội dung file riêng tư vào artifact chia sẻ rộng. Giới hạn tốc độ, dung lượng và thời gian; kiểm soát các job song song để không cùng sửa/xóa một fixture. Nếu job thất bại giữa chừng, phải có bước xác định và dọn những object synthetic đang chờ.

## 19. Bài thực hành: chẩn đoán upload/download bất thường

Một dịch vụ staging giả định chỉ nhận PNG/JPEG, cho phép Alice tải file đã được duyệt của mình. Các run:

```text
U1  actor=alice
    POST /api/files
    multipart filename="avatar.png"
    part Content-Type=image/png
    bytes=valid PNG fixture
    response=201 fileId=file-a

U2  actor=alice
    POST /api/files
    multipart filename="avatar.png"
    part Content-Type=image/png
    bytes=synthetic HTML text
    response=201 fileId=file-x

U3  actor=alice
    POST /api/files
    multipart filename="../avatar.png"
    part Content-Type=image/png
    bytes=valid PNG fixture
    response=400

D1  actor=alice GET /api/files/file-a/download
    response=200 Content-Type=image/png; Content-Disposition=inline

D2  actor=bob GET /api/files/file-a/download
    response=200 same bytes as D1

D3  actor=alice GET /api/files/file-x/download
    response=200 Content-Type=text/html; Content-Disposition=inline
```

### 19.1. Nhiệm vụ

1. Phân loại U1–U3 theo **positive/negative test** và nêu điều gì phải xác nhận thêm sau response.
2. Vì sao U2 đáng điều tra dù filename và part Content-Type đều khai báo PNG?
3. U3 trả `400` có đủ kết luận không có path traversal không? Cần quan sát sentinel/storage thế nào?
4. D1 có `Content-Disposition: inline`; điều đó có tự động là lỗ hổng không? Đánh giá theo loại file và chính sách.
5. D2 biểu hiện nguy cơ gì? Làm sao chứng minh file-a thật sự thuộc Alice, Bob không có quyền được chia sẻ?
6. D3 có thể gây tác động gì nếu nội dung do user kiểm soát được phục vụ cùng origin ứng dụng? Đề xuất cách chặn.
7. Viết tối thiểu năm acceptance criteria, gồm MIME, filename, owner, tenant và header.
8. Đề xuất kết quả `PASS/FAIL/BLOCKED` cho từng phép kiểm khi thiếu hoặc có bằng chứng.

### 19.2. Hướng giải

- **U1:** positive baseline. Xác minh metadata owner/tenant, nội dung PNG thực, trạng thái phê duyệt, download đúng user và không tạo tệp ngoài scope.
- **U2:** declared MIME và extension không bảo đảm bytes là ảnh. Nếu policy chỉ nhận ảnh raster, việc chấp nhận HTML rồi xuất bản file là đáng lo; phải kiểm tra file có được phục vụ không và header/origin thế nào.
- **U3:** `400` là dấu hiệu kiểm tra đầu vào, nhưng phải xác minh không ghi ra ngoài root, không còn temp/public file và rule bao phủ những dạng path khác.
- **D1:** inline PNG hợp lệ chưa tự là lỗ hổng. Nếu chính sách file ảnh cần preview, cách render có thể được phép; kiểm tra origin, content type, cache và CSP phù hợp.
- **D2:** nếu file-a thuộc Alice và Bob không có quyền, trả cùng bytes là **BOLA/IDOR** cần sửa; không giải quyết bằng việc đổi sang filename khó đoán.
- **D3:** có nguy cơ nội dung chủ động được render inline; áp kiểm tra nội dung, trạng thái xuất bản, dùng attachment hoặc origin cách ly, headers và policy tùy use case.

### 19.3. Acceptance criteria Gherkin

```gherkin
Feature: File upload/download an toàn trong staging

  Scenario: Chấp nhận PNG hợp lệ
    Given Alice đăng nhập và có quyền upload
    And fixture PNG đã được xác nhận đúng định dạng
    When Alice tải file với multipart hợp lệ
    Then file được lưu bằng ID do server sinh
    And file gắn đúng owner và tenant của Alice

  Scenario: Từ chối nội dung không khớp định dạng cho phép
    Given chính sách chỉ nhận ảnh raster
    When Alice gửi nội dung text vô hại nhưng khai báo image/png
    Then file bị từ chối hoặc cách ly theo chính sách
    And file không được phục vụ công khai

  Scenario: Không cho tên client chỉ ra path lưu trữ
    Given sentinel tổng hợp nằm ngoài vùng lưu upload thử
    When Alice upload tệp với filename chứa segment cha
    Then ứng dụng từ chối hoặc dùng ID server không phụ thuộc filename
    And sentinel không thay đổi

  Scenario: Không cho Bob tải file của Alice
    Given file-a tồn tại và thuộc Alice
    And Bob không có quyền đọc file-a
    When Bob gọi API tải file-a
    Then hệ thống từ chối theo hợp đồng phân quyền
    And response không chứa bytes riêng của Alice
```

## 20. Checklist triển khai và kiểm chứng

- [ ] Xác định allowed file types theo nghiệp vụ, không theo MIME/extension client khai báo.
- [ ] Có positive multipart request hợp lệ với file fixture tổng hợp và đúng session/role.
- [ ] Có test MIME mismatch, extension mismatch, file rỗng, file quá giới hạn và filename bất thường.
- [ ] Kiểm tra byte stream, định dạng, parser, giới hạn thực khi đọc và policy cách ly trước công bố.
- [ ] Không dùng `getOriginalFilename()` hay raw path client làm storage key.
- [ ] Upload dùng server-generated ID và private storage, có metadata owner/tenant/state.
- [ ] Có kiểm tra path containment, symlink và race phù hợp với filesystem/storage backend.
- [ ] Tệp bị từ chối không được lưu ở public web root, không để object/tệp tạm ngoài policy.
- [ ] Với ZIP/TAR, giới hạn entry/expanded bytes/depth và kiểm soát path khi giải nén.
- [ ] Download tra ID opaque và kiểm tra authorization trước khi đọc/stream bytes.
- [ ] Test same-owner, cross-owner, cross-tenant, ID không tồn tại và tệp đang pending.
- [ ] Kiểm tra `GET`, `HEAD` và `Range` nếu được hỗ trợ, không bỏ qua authorization.
- [ ] Response có `Content-Type`, `Content-Disposition`, `nosniff` và cache policy phù hợp.
- [ ] Tên file hiển thị được encode/validate, không nối thẳng vào HTTP headers.
- [ ] Nội dung HTML/SVG/PDF được xử lý theo policy; file không tin cậy không tùy tiện chạy trên origin ứng dụng.
- [ ] ZAP được cấu hình đúng scope, session và file fixture; active scan được phê duyệt riêng.
- [ ] Cảnh báo Semgrep/CodeQL được xác minh từ source tới sink, có test regression.
- [ ] CI ghi đầy đủ commit, tool/rule version, fixture, quyền, test outcomes và khoảng trống coverage.
- [ ] Có giới hạn tải và chiến lược cleanup/reset an toàn cho staging.
- [ ] `BLOCKED/NEEDS_REVIEW` không bị hiểu thành `PASS` hoặc `0 vulnerabilities`.

## 21. Tổng kết

**Tải tệp lên và tải tệp xuống với kiểu nội dung hoặc đường dẫn bất thường** là bài toán vừa về **kiểm tra đầu vào** vừa về **phân quyền, lưu trữ và cách trình duyệt xử lý dữ liệu**. Một tên `.png` hoặc `Content-Type: image/png` không chứng minh tệp là PNG; một file ID hợp lệ không chứng minh người gọi có quyền tải nó; một path nhìn có vẻ nằm dưới storage root chưa đủ an toàn nếu nguồn path, symlink hoặc các lớp parser chưa được kiểm soát.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep/CodeQL** để rà soát dòng dữ liệu từ request tới filesystem, object storage và response headers; dùng **OWASP ZAP cùng API/integration tests** có fixture tổng hợp để xác minh hành vi đang chạy, gồm cả trạng thái lưu tệp và quyền người dùng. Tách positive control khỏi test bất thường, có oracle cụ thể, quản lý scope và giới hạn tải, lưu bằng chứng đã redact trong CI/CD. **Báo cáo đáng tin cần cho biết tệp nào đã được xử lý, ranh giới nào đã được kiểm tra, lỗi nào đã xác minh và phần nào chưa có coverage** — không đơn thuần là số request hay số alert bằng không.
