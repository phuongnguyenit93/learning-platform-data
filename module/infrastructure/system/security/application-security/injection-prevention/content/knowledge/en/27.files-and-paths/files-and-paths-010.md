# Storage ngoài web root — lưu trữ tệp riêng tư, tách dữ liệu tải lên khỏi tài nguyên web công khai

> **Chương:** File và path  
> **Bài học:** Storage ngoài web root  
> **Phạm vi:** Application Security — Injection Prevention  
> **Trọng tâm:** Tệp do người dùng hoặc hệ thống bên ngoài cung cấp phải được lưu ở nơi **không được web server phục vụ trực tiếp**, trừ khi chính sách công khai được thiết kế rõ ràng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **web root/document root**, static directory, private upload storage và khác biệt giữa **đường dẫn trên filesystem** với **URL công khai**.
2. Mô tả vì sao đặt tệp không tin cậy trong thư mục được web server phục vụ trực tiếp có thể dẫn đến **lộ dữ liệu, stored XSS, thực thi mã phía server, file overwrite** hoặc bypass quyền.
3. Thiết kế kiến trúc **private storage ngoài web root**, sử dụng mã định danh nội bộ và download endpoint kiểm tra authentication/authorization.
4. Cấu hình **filesystem permissions, container volume mounts, reverse proxy/static aliases và object storage access** phù hợp nguyên tắc least privilege.
5. Phân biệt **lưu ngoài web root** với path traversal prevention, file type validation, malware scanning, output encoding, Content-Disposition và SSRF defense.
6. Viết và phân tích các ví dụ upload/download an toàn trong **Node.js, Python, Java, Go, ASP.NET Core và PHP**.
7. Biết cách dùng **streaming có giới hạn**, random storage key, metadata record, atomic publish và kiểm tra quyền theo tenant, không ghép trực tiếp `originalFilename` thành filesystem path.
8. Xây dựng ma trận kiểm thử để xác nhận tệp không thể truy cập qua URL tĩnh, không thể bị thực thi, và chỉ có người được cấp quyền mới có thể tải tệp.

## 1. Storage ngoài web root là gì?

**Web root** (hay **document root**) là nơi web server hoặc framework static middleware dùng để phục vụ tài nguyên qua URL mà không cần logic kiểm tra quyền riêng cho từng tài nguyên.

Ví dụ cấu hình có thể ánh xạ:

```text
Filesystem path                     URL
/opt/app/public/logo.png        ->  /logo.png
/opt/app/public/style.css       ->  /style.css
```

Nếu một ứng dụng lưu ảnh, PDF hoặc tài liệu người dùng tải lên trong `/opt/app/public/uploads/` và web server tự phục vụ thư mục đó, thì mọi người biết hoặc đoán được URL có thể truy cập tài nguyên, **trừ khi lớp static serving đã có cơ chế bảo vệ cụ thể**.

**Storage ngoài web root** là đặt tệp ở một **khu vực không được ánh xạ thành tài nguyên web công khai**:

```text
/opt/app/
├── public/                 # Web server chỉ phục vụ file tĩnh đã duyệt
│   ├── assets/
│   └── index.html
└── private-storage/        # Không có public static mapping
    └── uploaded-files/
```

**Quan trọng:** Chỉ chuyển sang thư mục có tên `private-storage` không tự khiến nó riêng tư. Phải kiểm tra cấu hình web server, ứng dụng, container, CDN, proxy, filesystem permission và mọi đường download còn lại.

## 2. Tại sao storage location là một ranh giới bảo mật?

Dữ liệu tải lên vốn là **bytes**. Rủi ro tăng khi web server, framework hoặc browser **diễn giải bytes đó theo một ngữ cảnh khác**.

Một người dùng có thể tải lên tệp chứa:

- HTML, SVG hoặc các nội dung browser có thể xem như active content.
- Cú pháp template, script server-side hoặc cấu hình được một handler đặc biệt xử lý.
- File nhạy cảm chứa dữ liệu cá nhân hoặc bí mật nghiệp vụ.
- Tệp lớn, file nén hoặc định dạng phức tạp cần scan/convert.
- Tên file chứa path separators, Unicode bất thường hoặc ký tự điều khiển.

Nếu tệp được đặt dưới thư mục web public, **đường phân phối dữ liệu** có thể bỏ qua bước kiểm tra quyền và validation của API. Trong một số stack cấu hình không an toàn, đuôi tệp hoặc handler mapping còn có thể khiến nội dung được **thực thi** chứ không chỉ được tải xuống.

**Storage ngoài web root làm giảm khả năng server tự phục vụ/diễn giải tệp ngoài ý định.** Nó không giải quyết mọi lỗi upload, nhưng là một ranh giới phòng vệ quan trọng.

## 3. Kiến trúc sai và kiến trúc đề xuất

### Cách làm rủi ro

```mermaid
flowchart LR
    U[Người dùng upload] --> A[API upload]
    A --> W[public/uploads/original-name]
    W --> S[Static web server]
    S --> X[URL truy cập trực tiếp không qua AuthZ]
    X --> B[Browser / downloader]
```

Các dấu hiệu đáng lo:

- API tạo URL cố định `/uploads/{filename}`.
- User tự quyết định tên file trên đĩa.
- Thư mục upload nằm trong `public/` hoặc `wwwroot/`.
- Static middleware/web server phục vụ tệp ngay sau khi ghi.
- Endpoint download có tồn tại nhưng URL public vẫn hoạt động, làm bypass quyền.

### Cách làm đề xuất

```mermaid
flowchart LR
    U[Upload request] --> A[Authentication + input limits]
    A --> V[Validate + scan + quarantine]
    V --> P[Private storage ngoài web root]
    P --> M[Metadata DB: owner/tenant/status]
    D[Download request với fileId] --> Z[AuthN/AuthZ + status check]
    M --> Z
    Z --> R[Private file streaming]
    P --> R
    R --> C[Client nhận response]
```

Trong kiến trúc đề xuất:

1. Client gửi **file data và metadata nghiệp vụ**, không tự đặt filesystem path.
2. Server kiểm tra authentication, quyền upload, file size/type và quota.
3. Server sinh một **storage key không dựa trên tên file client**.
4. File được đặt trong **private/quarantine location**.
5. Sau validation/scan, metadata DB đánh dấu tài nguyên có thể tải nếu đáp ứng chính sách.
6. Client chỉ nhận **opaque file ID**.
7. Download luôn qua **authorization** và server-controlled response headers; không có public alias đến private storage.

## 4. Threat model: điều gì được bảo vệ?

| Tài sản | Rủi ro nếu để public | Kiểm soát chính |
| --- | --- | --- |
| Ảnh đại diện chưa công khai | Người ngoài biết URL đọc nội dung | Private bucket/path hoặc publishing có chủ đích |
| Hóa đơn, hợp đồng, hồ sơ | Lộ dữ liệu khác tenant | AuthZ theo object + private storage |
| Tài liệu HTML/SVG | Stored XSS / active content trong browser | Private download + safe content handling |
| Script/template upload | Bị server handler diễn giải nếu cấu hình sai | Không đặt trong executable/static handler path |
| File gốc đang chờ scan | Phân phối malware trước khi scan | Quarantine riêng + trạng thái |
| File có tên tùy ý | Path traversal/overwrite | Random storage key + path API |
| File rất lớn/nén sâu | DoS bộ nhớ/disk/CPU | Quota, streaming limits, decompression caps |
| Log/report export | Data leakage qua link dễ đoán | Authorization + TTL/controlled download |
| Storage config và credentials | Lộ secrets | OS permissions, IAM, no public mapping |

Bài học tập trung vào **vị trí và đường phục vụ tệp**; các kiểm soát scan, auth, file validation và URL policy là các lớp bổ sung bắt buộc khi phù hợp.

## 5. Những thuật ngữ dễ nhầm

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Document root/web root** | Thư mục web server ánh xạ thành tài nguyên URL |
| **Static directory** | Thư mục được middleware/framework phục vụ tự động |
| **Private storage** | File store không có đường public direct access mặc định |
| **Quarantine storage** | Vùng chờ scan/validation, chưa cho tải công khai |
| **Object storage bucket** | Kho lưu trữ object có key/ACL/IAM/policy riêng |
| **Storage key** | Định danh object/file trong backend storage |
| **Original filename** | Tên do client khai báo; là dữ liệu chưa tin cậy |
| **File ID** | ID trong metadata DB để API tìm file sau khi kiểm tra quyền |
| **Signed URL** | URL có chữ ký/token, quyền và thời hạn theo chính sách provider |
| **Static alias** | Mapping bổ sung từ URL prefix tới filesystem path |

Một tệp **ngoài thư mục `public`** vẫn có thể bị phục vụ trực tiếp nếu Nginx `alias`, Apache `Alias`, framework route, CDN origin hoặc một file server khác trỏ tới nó. Vì thế **kiểm tra đầy đủ mọi public mapping** là bước quan trọng.

## 6. Web root không nhất thiết có tên public hoặc wwwroot

Trong các stack, thư mục và cơ chế khác nhau:

- Nginx `root`/`alias`.
- Apache `DocumentRoot`/`Alias` cùng handler configuration.
- Express `express.static(...)`.
- Django static/media serving và web server tích hợp khi development.
- Spring Boot `/static`, `/public`, `/resources` hoặc resource handlers do app cấu hình.
- ASP.NET Core `wwwroot` và `UseStaticFiles`.
- PHP app đặt trong `public_html` hoặc `htdocs`.
- CDN, object storage public bucket hoặc image transformation service.

**Không hardcode một danh sách thư mục rồi cho rằng thư mục khác luôn an toàn.** Bất kỳ storage path nào được web server hoặc middleware ánh xạ qua URL không có authorization đều trở thành bề mặt phân phối công khai.

### Hai câu hỏi review

1. **Ai có thể đọc bytes qua đường URL?** Không chỉ endpoint mà còn alias, CDN cache, signed URL, public bucket.
2. **Ai diễn giải bytes và ở chế độ gì?** Static download, HTML/SVG rendering, script handler, template engine hay file converter?

## 7. Lưu tệp ngoài web root khác che giấu tên URL

Đổi tên `/uploads/` thành `/f/9b38c...` làm URL khó đoán hơn, nhưng không thay **authentication/authorization**.

Một URL không đoán được có thể bị lộ qua:

- Browser history, referrer, log hoặc analytics.
- Chat/email chuyển tiếp.
- Screenshot và clipboard.
- Backend response hoặc shared cache.
- Nhân viên khác có quyền xem metadata.

Nếu tài liệu riêng tư, **không lấy tính bí mật của URL làm điều kiện duy nhất**. Với một số chức năng phân phối file bằng URL có chữ ký, URL hoạt động như **bearer capability**; khi đó phải giới hạn thời gian, phạm vi, quyền và cách chia sẻ.

## 8. Uploaded bytes phải luôn được xem là dữ liệu chưa tin cậy

Một upload request có thể chứa:

```http
POST /api/files HTTP/1.1
Content-Type: multipart/form-data; boundary=...

[multipart metadata + file bytes]
```

Các giá trị từ request:

- `filename` của multipart.
- `Content-Type` do client khai báo.
- Extension, magic bytes, file contents.
- Form fields `folder`, `tenantId`, `documentType`.
- External URL hoặc ID liên quan.

Chúng **không tự có quyền chọn nơi ghi, tên hệ thống, quyền truy cập hoặc cách phục vụ tệp**.

### Không sử dụng original filename làm storage key

```javascript
// KHÔNG NÊN: dữ liệu ngoài quyết định đường dẫn đích.
const destination = path.join(uploadDir, req.file.originalname);
await fs.promises.writeFile(destination, req.file.buffer);
```

Mẫu trên có thể dẫn tới overwrite, path traversal hoặc tên file khó xử lý theo OS/framework. Một số upload middleware có cơ chế sanitize tên riêng, nhưng **không nên đặt sự an toàn của kiến trúc lên một giả định ngầm về middleware**.

Tốt hơn: lưu file bằng **random server-generated ID** và giữ tên gốc trong metadata đã có policy.

## 9. Storage key, file ID và original filename là ba khái niệm khác

Ví dụ metadata record:

```json
{
  "fileId": "f_481",
  "tenantId": "tenant_42",
  "ownerId": "user_7",
  "storageKey": "6dc02d3a-f4ed-4ba0-b1dd-9d39853b5d66",
  "originalName": "hop-dong-thang-11.pdf",
  "detectedMediaType": "application/pdf",
  "sizeBytes": 482190,
  "status": "READY"
}
```

- `fileId`: ID API/DB dùng để tìm tài nguyên.
- `storageKey`: tên object hoặc tên file **do server tạo**, không lấy từ query.
- `originalName`: metadata chỉ để hiển thị/tải xuống, không được dùng làm filesystem path.
- `tenantId`/`ownerId`: ràng buộc quyền với authentication context.
- `status`: trạng thái xử lý/quarantine.
- `detectedMediaType`: kết quả kiểm tra phù hợp, không tự tin vào multipart header.

**Không lộ `storageKey` hoặc path tuyệt đối nếu API không cần.** Ngay cả khi có storage key, caller vẫn phải qua authorization.

## 10. Đặt thư mục private theo nguyên tắc nào?

Một ví dụ trên Linux:

```text
/srv/myapp/
  public/                   # Chỉ CSS/JS/ảnh tĩnh của app
  config/                   # App config
/var/lib/myapp/
  private-uploads/          # Upload đã duyệt, không static mapping
  quarantine/               # Upload chờ scan, không phục vụ
```

Điểm đáng chú ý:

1. **Tách khỏi code deploy và web root**, tránh bị publish khi phát hành phiên bản.
2. Không có symlink hoặc static alias từ public path tới private storage.
3. OS service identity có quyền cần thiết, thường chỉ cần đọc/ghi trong các thư mục cụ thể.
4. Không có quyền execute và không có script handler mapping cho file upload.
5. Giới hạn dung lượng/loại object, theo dõi disk usage.
6. Quarantine và ready files có chính sách phục vụ khác.
7. Không dùng thư mục temporary chung như một nơi lưu lâu dài.
8. Backup và retention được kiểm soát theo data classification.

**Đường dẫn ví dụ không phải vị trí bắt buộc.** Windows, container, serverless và PaaS có filesystem layout khác. **Tiêu chuẩn là không có đường static public và không vượt quyền**, không phải một path string duy nhất.

## 11. Chỉ có quyền filesystem đúng mới làm ranh giới vững chắc

Trên hệ điều hành, cần xác định:

- User/group nào chạy web server?
- User/group nào chạy application?
- Process nào ghi file upload?
- Process nào quét malware hoặc tạo thumbnail?
- Process nào được đọc private files?
- Có container sidecar hoặc job nào mount volume đó không?
- Permission của thư mục cha có cho traverse không?
- ACL hoặc policy khác có cấp quyền rộng không?

Một mô hình:

```text
Web static server identity:
  read /srv/myapp/public
  no direct access /var/lib/myapp/private-uploads

Application identity:
  read/write private-uploads (theo nhu cầu)
  read public assets khi cần

Scanner identity:
  read quarantine
  write scan result/status theo workflow
```

**Không nhất thiết phải chia thành các OS users riêng** trong mọi deployment, nhưng tách quyền là defense-in-depth mạnh. Nếu web server và app chạy cùng user, điều kiện quan trọng nhất vẫn là **không cấu hình direct static serving** và xử lý file đúng quyền/logic.

### Umask và quyền file tạo mới

Tệp và thư mục mới cần permission hẹp phù hợp môi trường. Một file trên Linux thường có thể được tạo với mode chỉ chủ sở hữu đọc/ghi, ví dụ `0600`, cùng umask an toàn. Nhưng **OS permissions không thay metadata authorization** giữa tenant khi app dùng cùng một service identity.

## 12. “No execute” không có nghĩa cấm đọc file public

Một hiểu nhầm là: chỉ cần bỏ executable bit hoặc thêm `noexec` khi mount thư mục upload thì tệp không thể thực thi qua web.

Thực tế:

- Đối với nhiều server-side script engines, việc một file được handler **đọc và diễn giải như script** không phụ thuộc đơn thuần vào executable bit của file.
- `noexec` có thể giảm một số dạng thực thi trực tiếp nhưng không ngăn interpreter như PHP/Python/Node đọc file làm code.
- Nếu server ánh xạ file HTML/SVG cho browser, browser vẫn có thể diễn giải active content dù OS `noexec`.
- Nếu file private bị route download trả sai `Content-Type`/`Content-Disposition`, browser vẫn có thể xem nó như một tài liệu chủ động.

**Biện pháp gốc:** Không đặt upload trong khu vực server map vào script/static handlers; dùng private storage, download endpoint và policy về cách browser nhận nội dung. `noexec` là lớp bổ sung, không phải giải pháp duy nhất.

## 13. MIME type, extension và “ảnh giả” có liên hệ gì?

Một tệp có tên `photo.jpg` hoặc multipart `Content-Type: image/jpeg` **không tự chứng minh** bytes là JPEG hợp lệ. Nhưng ngay cả khi loại file được xác minh, đặt file dưới static public path vẫn có thể gây lộ dữ liệu.

Chính sách upload nên:

1. Định nghĩa loại file nghiệp vụ cần thiết.
2. Kiểm tra extension phù hợp nhưng không dùng một mình.
3. Kiểm tra MIME/signature và nội dung bằng parser chuyên biệt khi cần.
4. Giới hạn kích thước/độ sâu/số trang/metadata.
5. Quét malware hoặc CDR khi rủi ro yêu cầu.
6. Giữ file trong **private/quarantine** cho tới khi validation hoàn tất.
7. Nếu sinh thumbnail/preview, dùng library cập nhật và sandbox khi cần.
8. Không chuyển sang public serving trừ khi nghiệp vụ cho công khai.

**Storage ngoài web root không thay content validation**, và content validation cũng không cấp quyền cho static public access.

## 14. Quy trình upload theo trạng thái

Một workflow dễ kiểm soát:

```text
RECEIVING → QUARANTINED → SCANNING → READY
                   |            |
                   v            v
                REJECTED      REJECTED
                               |
                               v
                            DELETED
```

**Ý nghĩa từng trạng thái:**

- `RECEIVING`: bytes đang được ghi, chưa có object hoàn chỉnh.
- `QUARANTINED`: đã ghi xong nhưng chưa đạt scan/policy.
- `SCANNING`: đang kiểm tra nội dung hoặc transform cần thiết.
- `READY`: có metadata được duyệt, download được nếu caller có quyền.
- `REJECTED`: không phục vụ, xử lý xóa/giữ mẫu theo chính sách.
- `DELETED`: không còn được truy cập và có cleanup workflow.

Không chỉ dựa vào việc file “có tồn tại” để quyết định có được tải. **Download endpoint phải kiểm tra status**. Một file đang ghi dở hoặc chờ scan không nên được phục vụ qua URL public.

## 15. Nguyên tắc atomic write và tránh file nửa chừng

Không ghi file trực tiếp vào một đường public/ready rồi mới scan. Nếu upload hoặc scan lỗi giữa chừng, người khác có thể thấy tệp chưa hoàn chỉnh.

Một quy trình tốt hơn:

1. Sinh storage key ngẫu nhiên.
2. Ghi vào **quarantine private path** bằng file create-exclusive, không cho overwrite.
3. Stream bytes với hard cap và kiểm tra lỗi.
4. Đồng bộ/đóng file theo durability requirement.
5. Kiểm tra loại nội dung và chạy scan.
6. Cập nhật metadata thành `READY` chỉ khi đủ điều kiện.
7. Nếu cần chuyển giữa hai thư mục cùng filesystem, có thể dùng **rename có semantics atomic phù hợp**.
8. Nếu dùng object store hoặc khác filesystem, dùng **publish trạng thái metadata** thay vì giả định rename atomic.
9. Cleanup file rác hoặc job dang dở bằng reconciliation process.

**Một thao tác rename chỉ có thể atomic trong những điều kiện filesystem/API nhất định.** Đừng suy rộng cho cross-volume, mạng phân tán hoặc multipart object uploads.

## 16. Directory traversal: storage ngoài web root không tự sửa path injection

Nếu code cho client chỉ định một path, nó vẫn có thể ghi/đọc ngoài khu vực dự định ngay cả khi base directory đặt ngoài web root.

```python
# KHÔNG NÊN: user_name là dữ liệu từ request.
destination = PRIVATE_DIR / user_name
destination.write_bytes(uploaded_bytes)
```

Input có thể chứa `..`, path separators, absolute path syntax hoặc các trường hợp đặc thù OS. Thậm chí một path trông đúng có thể đi qua symlink/mount/junction dẫn tới vị trí khác.

**Ưu tiên không nhận path từ user**: dùng random storage key, partition/namespace do server quyết định và metadata DB để tra cứu. Khi thật sự cần path tương đối, cần một resolver có policy, kiểm tra đường dẫn **và** bảo vệ filesystem races.

### Không chỉ dựa vào string prefix

```javascript
// KHÔNG AN TOÀN: rawPath là chuỗi chưa parse.
if (candidate.startsWith(baseDir)) {
  // Có thể khớp một sibling directory có prefix giống nhau.
}
```

Với path traversal, string normalization và lexical containment có thể giúp phát hiện một số lỗi nhưng không chứng minh file thật nằm trong base nếu có symlink, hardlink hoặc race. Các ứng dụng rủi ro cao cần **handle-based filesystem operations** và cô lập quyền.

## 17. Symlink, TOCTOU và filesystem races

Giả sử ứng dụng:

1. Kiểm tra một path đang nằm trong private directory.
2. Gặp tạm dừng trước khi mở.
3. Một tiến trình khác thay path hoặc một thành phần trong path thành symlink.
4. Ứng dụng mở path và truy cập nơi khác.

Đây là dạng **time-of-check to time-of-use (TOCTOU)**.

### Các hướng giảm rủi ro

- Không cho user ghi/sửa directory entry trong private storage namespace.
- Tên file do server tạo và mở bằng create-exclusive.
- Hạn chế symlink following khi OS/API hỗ trợ.
- Dùng directory file descriptors và API kiểu `openat`/`openat2` với các ràng buộc resolver thích hợp trên Linux khi cần.
- Duy trì ownership và permission của toàn bộ parent directories.
- Không resolve path trước rồi dùng string đó như bằng chứng bất biến nếu directory có thể bị thay đổi.
- Với object storage, dùng key/namespace đã kiểm tra và IAM policy, không áp mô hình symlink filesystem một cách máy móc.

**Không phải mọi ứng dụng cần tự viết mã syscall phức tạp.** Trong nhiều hệ, kiến trúc tốt nhất là **storage namespace không cho attacker chỉnh các directory entries**, random key, service identity giới hạn và authenticated download.

## 18. Không nên dùng originalFilename làm tên file thực tế

Upload middleware thường cung cấp `originalname` hoặc `filename` từ client. Đây là **metadata hiển thị**, không phải định danh lưu trữ.

Các vấn đề:

- Path separators `/` hoặc `\`.
- Dot segments, absolute paths, drive letters.
- Tên trùng, đè file cũ.
- Unicode normalization và case-insensitive filesystem.
- NUL/control chars, reserved names hoặc trailing spaces/dots tùy OS.
- Extensions gây hiểu nhầm như `.pdf.html`.
- Giá trị cực dài gây lỗi/DoS.
- Ký tự gây nguy cơ HTTP header injection trong `Content-Disposition`.
- Ký tự có thể gây XSS khi hiển thị tên trên UI.

Lưu bằng server-generated key, chẳng hạn UUID ngẫu nhiên; metadata name có giới hạn và escaping khi hiển thị/serialize. **Tên gốc không quyết định quyền, storage location hay MIME type.**

## 19. Node.js/Express: tách public assets và private upload directory

Một ứng dụng Express có thể phục vụ frontend assets:

```javascript
import express from "express";
import path from "node:path";

const app = express();
const PUBLIC_DIR = "/srv/myapp/public";

// Chỉ đưa tài nguyên được publish có chủ đích vào static middleware.
app.use("/assets", express.static(path.join(PUBLIC_DIR, "assets")));
```

**Không cấu hình:**

```javascript
// KHÔNG NÊN với tệp riêng tư:
app.use("/uploads", express.static("/var/lib/myapp/private-uploads"));
```

Dòng sau làm thư mục “private” trở thành một bề mặt **public static access**. Tên thư mục không mang ý nghĩa bảo mật nếu middleware đã mapping URL tới nó.

### Upload với key server-generated

Ví dụ sử dụng `multer` và `fs/promises` để minh họa luồng lưu file riêng tư nhỏ:

```javascript
import crypto from "node:crypto";
import fs from "node:fs/promises";
import path from "node:path";
import multer from "multer";

const PRIVATE_DIR = "/var/lib/myapp/quarantine";
const MAX_FILE_BYTES = 2_000_000;

const upload = multer({
  storage: multer.memoryStorage(),
  limits: {
    files: 1,
    fileSize: MAX_FILE_BYTES,
    fields: 5
  }
});

app.post("/api/files",
  requireAuthenticatedUploader,
  upload.single("file"),
  async (req, res, next) => {
    if (!req.file) {
      return res.status(400).json({ error: "FILE_REQUIRED" });
    }

    // req.file.originalname CHỈ là metadata.
    const fileId = crypto.randomUUID();
    const diskName = fileId + ".bin";
    const destination = path.join(PRIVATE_DIR, diskName);

    let handle;
    let created = false;
    try {
      // Thư mục đã được tạo và khóa quyền khi deploy.
      // Chỉ cleanup sau khi chính request tạo file thành công.
      handle = await fs.open(destination, "wx", 0o600);
      created = true;
      await handle.writeFile(req.file.buffer);
      await handle.close();
      handle = undefined;

      // Giả định: ghi DB metadata trong trạng thái QUARANTINED,
      // lưu tenant/owner từ context đã xác thực.
      await insertQuarantinedFileRecord({
        fileId,
        storageKey: diskName,
        ownerId: req.auth.userId,
        tenantId: req.auth.tenantId,
        sizeBytes: req.file.size
      });

      res.status(202).json({ fileId, status: "QUARANTINED" });
    } catch (err) {
      if (handle) await handle.close().catch(() => {});
      if (created) await fs.unlink(destination).catch(() => {});
      next(err);
    }
  }
);
```

**Đây là mẫu tích hợp, không phải endpoint production hoàn chỉnh.** `requireAuthenticatedUploader` và `insertQuarantinedFileRecord` là hàm giả định do ứng dụng phải triển khai. Cần xử lý lỗi Multer rõ ràng, giới hạn **tổng HTTP body** ở gateway, lưu transaction/scan, kiểm tra content bytes và quản lý quota. `memoryStorage` giữ bytes trong RAM nên chỉ phù hợp với file nhỏ và concurrency được giới hạn; file lớn nên stream tới private quarantine storage với hard cap.

**Các điểm bảo vệ chính:**

- `PRIVATE_DIR` không nằm trong `PUBLIC_DIR` và không có static mapping.
- `diskName` do server tạo, không phụ thuộc `originalname`.
- `fs.open(..., "wx")` yêu cầu tạo mới và fail nếu tên đã tồn tại, thay vì ghi đè.
- `mode: 0o600` chỉ là gợi ý POSIX permission khi tạo file; quyền thực phụ thuộc OS/umask/ACL.
- API trả `fileId`, không trả public static URL.
- Trạng thái đầu tiên `QUARANTINED`, không tự công bố dữ liệu vừa upload.

### Lưu ý lỗi và cleanup

Ở ví dụ, catch có thể xảy ra sau khi ghi file nhưng trước khi lưu DB. Cleanup xóa file nhằm hạn chế orphan, nhưng thiết kế thật còn cần reconciliation cho sự cố process crash, DB timeout và scan jobs. Không xóa file sẵn có của tenant khác nếu xảy ra bug key collision; `wx` và random key đủ mạnh giúp giảm bề mặt.

## 20. Node.js/Express: download endpoint có authorization

Một endpoint download cần nhận **fileId**, kiểm tra quyền trên metadata và chỉ sau đó mới mở private file.

```javascript
import fsSync from "node:fs";
import fs from "node:fs/promises";
import path from "node:path";
import { pipeline } from "node:stream/promises";

const READY_DIR = "/var/lib/myapp/private-uploads";

app.get("/api/files/:fileId/download",
  requireAuthenticatedUser,
  async (req, res, next) => {
    try {
      const fileId = req.params.fileId;

      if (!/^[0-9a-f-]{36}$/i.test(fileId)) {
        return res.sendStatus(404);
      }

      // Phải lọc theo principal/tenant ở DB hoặc auth service.
      const record = await findAuthorizedReadyFile({
        fileId,
        userId: req.auth.userId,
        tenantId: req.auth.tenantId
      });

      if (!record) return res.sendStatus(404);

      // StorageKey phải do server tạo, không dùng URL/raw path.
      if (!/^[0-9a-f-]{36}[.]bin$/i.test(record.storageKey)) {
        throw new Error("INVALID_STORAGE_KEY");
      }

      const diskPath = path.join(READY_DIR, record.storageKey);
      const stat = await fs.stat(diskPath);
      if (!stat.isFile()) return res.sendStatus(404);

      res.status(200);
      res.setHeader("X-Content-Type-Options", "nosniff");
      res.setHeader("Cache-Control", "private, no-store");

      // Formatter framework xử lý Content-Disposition.
      res.attachment(record.safeDownloadName || "download.bin");
      // res.attachment có thể tự chọn Content-Type từ extension;
      // áp policy octet-stream sau khi gọi formatter này.
      res.setHeader("Content-Type", "application/octet-stream");
      await pipeline(fsSync.createReadStream(diskPath), res);
    } catch (err) {
      // Khi response đã bắt đầu stream, không thể gửi JSON 500 mới.
      if (res.headersSent) {
        res.destroy(err);
      } else {
        next(err);
      }
    }
  }
);
```

**Các hàm giả định** `requireAuthenticatedUser` và `findAuthorizedReadyFile` phải được triển khai với authorization thực. `safeDownloadName` là tên hiển thị đã được xử lý theo policy, **không phải path**. Ở ví dụ, `stat` rồi `createReadStream` có khe TOCTOU; nó chỉ phù hợp khi READY_DIR được ứng dụng quản lý độc quyền và không cho attacker thay directory entries.

Trong hệ thống có đối tượng có thể thay file/symlink, cần mở bằng handle với no-follow/resolution constraints thích hợp, xác minh metadata trên **opened file handle**, rồi stream chính handle đó. Không chỉ dựa vào `stat` trước khi mở.

### Quyền kiểm tra ở đâu?

- API có thể yêu cầu login, nhưng **login alone không đủ**.
- Cần đối chiếu `tenantId` và object-level permission.
- Nếu tệp ở trạng thái `QUARANTINED`/`REJECTED`, không phục vụ.
- Tệp đã xóa hoặc revoke quyền phải không còn tải được.
- Nếu app dùng CDN/signed URL, còn cần xem cache/TTL sau khi revoke.
- Không dùng ID đoán được như bằng chứng quyền.

## 21. Python/FastAPI: stream upload vào thư mục private

Ví dụ FastAPI synchronous endpoint minh họa thao tác **open exclusive** và giới hạn bytes. Directory phải được tạo/cấu hình quyền **khi deploy**:

```python
import os
import secrets
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile

app = FastAPI()
QUARANTINE_DIR = Path("/var/lib/myapp/quarantine")
MAX_FILE_BYTES = 2_000_000
CHUNK_SIZE = 64 * 1024

@app.post("/api/files")
def upload_private_file(file: UploadFile = File(...)):
    # Authentication/tenant quota middleware phải có trước route.
    storage_key = secrets.token_hex(16) + ".bin"
    destination = QUARANTINE_DIR / storage_key

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(destination, flags, 0o600)

    total = 0
    try:
        with os.fdopen(fd, "wb") as output:
            while True:
                chunk = file.file.read(CHUNK_SIZE)
                if not chunk:
                    break

                total += len(chunk)
                if total > MAX_FILE_BYTES:
                    raise HTTPException(413, "File too large")

                output.write(chunk)

        if total == 0:
            raise HTTPException(400, "Empty file not allowed")

        # Chưa phục vụ trực tiếp; cập nhật DB/quarantine
        # và khởi chạy scan trong implementation thật.
        return {
            "storageKeyForDemo": storage_key,
            "status": "QUARANTINED"
        }
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        file.file.close()
```

**Giới hạn của đoạn mã:**

1. Nó **chưa triển khai authentication, tenant authorization, metadata DB và malware scan**, nên không nên copy thành API public thật.
2. Ví dụ trả `storageKeyForDemo` để minh họa; **production chỉ nên trả opaque fileId**, giữ storage key nội bộ.
3. FastAPI/Starlette có thể đã spool upload vào temporary storage khi xử lý multipart. Muốn chống upload cực lớn, áp **gateway/body limits trước multipart parsing**, không chỉ kiểm tra trong route.
4. Cần bảo đảm QUARANTINE_DIR được tạo với permission hẹp và **không bị user khác sửa**.
5. `os.O_EXCL` bảo vệ việc tạo trùng tên; nếu môi trường có symlink/attacker-writable directories, cần thêm no-follow/dirfd-based operations.
6. `Path.unlink(missing_ok=True)` cần Python phù hợp; file cleanup/DB state khi process crash phải có job reconciliation.
7. Trên môi trường lưu lượng lớn, chọn streaming architecture, concurrency limits và timeout phù hợp thay vì thực hiện blocking disk I/O không có quota.

Điểm cốt lõi là **tệp không được ghi vào thư mục static của framework**, và metadata/authorization vẫn là những kiểm tra riêng.

## 22. Django: MEDIA_ROOT không tự đồng nghĩa private

Trong Django, các cấu hình như `MEDIA_ROOT` và `MEDIA_URL` thường dùng cho nội dung tải lên, nhưng **quyền truy cập phụ thuộc cách storage backend và web server được cấu hình**.

Ví dụ rủi ro:

```python
# Minh họa: khi nginx/apache hoặc ứng dụng map /media/ công khai,
# những file nằm dưới MEDIA_ROOT có thể được tải trực tiếp.
MEDIA_ROOT = "/var/www/app/media"
MEDIA_URL = "/media/"
```

Nếu nghiệp vụ có hóa đơn, hợp đồng hoặc ảnh riêng, không nên dựa vào `MEDIA_ROOT` mặc định và cho static serving tất cả tệp đó.

### Thiết kế đề xuất

- Dùng **private storage backend** riêng, không được ánh xạ công khai.
- Lưu metadata `FileField`/storage key nhưng không mặc định hiển thị public `.url` cho private objects.
- Viết **authenticated view** kiểm tra quyền trên object và stream file.
- Có backend object storage private khi dùng S3-compatible providers.
- Tách `public media` và `private media` thành hai **storage policies** rõ ràng.
- Không dùng development helper `django.conf.urls.static.static` như giải pháp production cho private files.
- Khi sử dụng Nginx `X-Accel-Redirect` hoặc Apache `X-Sendfile` để tăng tốc, phải bảo đảm mapping là **internal/protected** và response chỉ được tạo sau AuthZ.

**Django storage API giúp trừu tượng file access, nhưng không tự cấp quyền từng tệp.** Authorization phải được thực thi ở view/service và chính sách bucket/CDN.

## 23. Java/Spring Boot: lưu ngoài static resource locations

Spring Boot có cơ chế phục vụ static resources từ các locations do framework hoặc application cấu hình. Không để uploads riêng tư đi vào các đường đó.

Một ví dụ Java dùng `Files.newOutputStream` để tạo file mới bằng tên do server sinh:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import org.springframework.web.multipart.MultipartFile;

public final class PrivateFileWriter {
    private static final Path QUARANTINE =
        Path.of("/var/lib/myapp/quarantine");
    private static final long MAX_BYTES = 2_000_000L;

    public static String save(MultipartFile upload) throws Exception {
        if (upload.isEmpty() || upload.getSize() > MAX_BYTES) {
            throw new IllegalArgumentException("Invalid upload size");
        }

        String storageKey = UUID.randomUUID() + ".bin";
        Path target = QUARANTINE.resolve(storageKey);

        long total = 0;
        boolean created = false;
        try {
            try (InputStream in = upload.getInputStream();
                 OutputStream out = Files.newOutputStream(
                     target,
                     StandardOpenOption.CREATE_NEW,
                     StandardOpenOption.WRITE)) {
                created = true;
                byte[] buffer = new byte[64 * 1024];
                int count;

                while ((count = in.read(buffer)) != -1) {
                    total += count;
                    if (total > MAX_BYTES) {
                        throw new IllegalArgumentException("File too large");
                    }
                    out.write(buffer, 0, count);
                }
            }
        } catch (Exception err) {
            // Nếu CREATE_NEW thất bại do tên đã tồn tại,
            // tuyệt đối không xóa file có trước đó.
            if (created) Files.deleteIfExists(target);
            throw err;
        }

        // Ghi metadata DB, scan và publish status trong ứng dụng thật.
        return storageKey;
    }
}
```

Đây là helper educational, **chưa có authentication, DB metadata, virus scan, schema/MIME checks, ownership hoặc request limits**. `MultipartFile.getSize()` là kiểm tra sớm, không thay hard cap trong streaming loop.

**Về permissions:** `Files.newOutputStream` thường tạo file với quyền phụ thuộc filesystem/umask. Trong môi trường POSIX yêu cầu strict `0600`, cân nhắc `Files.newByteChannel` với `PosixFilePermissions`/FileAttribute khi tạo; trên Windows dùng ACL thích hợp. Directory phải được tạo sẵn và không public.

Không cấu hình `ResourceHandler` hoặc `addResourceLocations` trỏ trực tiếp tới private quarantine/ready directory. Với download, controller/service phải **tìm authorized metadata trước khi mở resource**.

## 24. Java download: chỉ phục vụ tài nguyên đã phân quyền

Một Spring controller có thể trả `ResponseEntity<Resource>`, nhưng quyền vẫn phải được kiểm tra trước:

```java
@GetMapping("/api/files/{fileId}/download")
public ResponseEntity<Resource> download(
        @PathVariable String fileId,
        Authentication principal) throws Exception {

    // Pseudocode: service trả record chỉ khi thuộc quyền
    // của principal và status == READY.
    FileRecord record =
        fileService.requireAuthorizedReadyFile(fileId, principal);

    Path path = privateFileStore.resolveServerKey(
        record.getStorageKey()
    );

    Resource resource = new FileSystemResource(path);

    return ResponseEntity.ok()
        .header("X-Content-Type-Options", "nosniff")
        .header("Cache-Control", "private, no-store")
        .header("Content-Disposition",
            safeContentDispositionBuilder(record.getDisplayName()))
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .body(resource);
}
```

**Pseudocode tích hợp**: `FileRecord`, `fileService`, `privateFileStore`, `safeContentDispositionBuilder` là các thành phần ứng dụng phải xây. Không cho caller chọn `storageKey` trực tiếp. Khi triển khai thật:

- Validator cho `fileId` và metadata.
- AuthZ theo principal, tenant, resource và status.
- Cách mở file không theo symlink ngoài quyền nếu threat model yêu cầu.
- Không để file private bị phục vụ qua static handler khác.
- Xử lý trường hợp object xóa giữa kiểm tra và stream.
- Dùng builder chuẩn cho `Content-Disposition`; tránh nối raw filename vào header.
- Có test authorization với hai tenants.

## 25. Go net/http: create-exclusive trong private directory

Go có package `os`, `path/filepath` và `crypto/rand` hỗ trợ xây storage key ngẫu nhiên.

```go
package files

import (
    "crypto/rand"
    "encoding/hex"
    "errors"
    "io"
    "os"
    "path/filepath"
)

const (
    maxFileBytes = 2_000_000
    privateDir = "/var/lib/myapp/quarantine"
)

func SavePrivate(src io.Reader) (string, error) {
    var nonce [16]byte
    if _, err := rand.Read(nonce[:]); err != nil {
        return "", err
    }
    key := hex.EncodeToString(nonce[:]) + ".bin"
    path := filepath.Join(privateDir, key)

    file, err := os.OpenFile(
        path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
    if err != nil {
        return "", err
    }

    total, copyErr := io.CopyN(file, src, maxFileBytes+1)
    closeErr := file.Close()

    if copyErr != nil && !errors.Is(copyErr, io.EOF) {
        _ = os.Remove(path)
        return "", copyErr
    }
    if total == 0 || total > maxFileBytes {
        _ = os.Remove(path)
        return "", errors.New("invalid file size")
    }
    if closeErr != nil {
        _ = os.Remove(path)
        return "", closeErr
    }
    return key, nil
}
```

**Giới hạn:**

- Đây là helper ghi một stream đã được HTTP layer giới hạn, chưa xử lý authorization/metadata.
- Trong HTTP handler, cần `http.MaxBytesReader` và multipart size/field limits. `ParseMultipartForm(maxMemory)` **không phải giới hạn toàn request**; tham số này chủ yếu liên quan cách dữ liệu multipart được giữ trong RAM.
- `io.CopyN(..., maxFileBytes+1)` giúp phát hiện quá cỡ; nhưng network và request body có thể đã được parse/spool trước đó nếu HTTP layer không giới hạn.
- `0600` là POSIX-style mode; quyền Windows/ACL khác.
- Directory không nằm trong static root, không attacker-writable.
- Khi source stream có phần dư chưa được đọc, request handler phải xử lý việc dừng/đóng hợp lý để không giữ tài nguyên.
- Scan/DB transaction/publish status là các bước riêng.

## 26. ASP.NET Core: không lưu vào wwwroot

Trong ASP.NET Core, `IWebHostEnvironment.WebRootPath` thường trỏ tới thư mục chứa static web assets như `wwwroot`. Không dùng đường này làm nơi lưu tài liệu riêng tư.

Ví dụ helper/controller educational:

```csharp
using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;

[ApiController]
[Route("api/files")]
public class FilesController : ControllerBase
{
    private const long MaxBytes = 2_000_000;
    private readonly string _privateRoot =
        "/var/lib/myapp/quarantine";

    [HttpPost]
    [RequestSizeLimit(MaxBytes + 100_000)]
    public async Task<IActionResult> Upload(
        IFormFile file, CancellationToken cancellationToken)
    {
        // Authorization và total multipart limits do middleware áp.
        if (file is null || file.Length == 0 ||
            file.Length > MaxBytes)
            return BadRequest(new { error = "INVALID_FILE" });

        string storageKey = Guid.NewGuid().ToString("N") + ".bin";
        string fullPath = Path.Combine(_privateRoot, storageKey);

        bool created = false;
        try
        {
            await using (var stream = new FileStream(
                fullPath,
                FileMode.CreateNew,
                FileAccess.Write,
                FileShare.None,
                bufferSize: 64 * 1024,
                useAsync: true))
            {
                created = true;
                // Đã có file.Length + multipart/request limits;
                // production nên hard-cap bytes được copy.
                await file.CopyToAsync(stream, cancellationToken);
            }
        }
        catch
        {
            // Không xóa file cũ khi CreateNew thất bại do collision.
            if (created) System.IO.File.Delete(fullPath);
            throw;
        }

        // Chỉ là minh họa. Production lưu metadata, scan,
        // trả opaque fileId, không public path/storage key.
        return Accepted(new { status = "QUARANTINED" });
    }
}
```

**Chú ý:** `[RequestSizeLimit]` là minh họa và cần phối hợp multipart body/form limits phù hợp, reverse proxy và streaming constraints. Không dựa hoàn toàn vào `file.Length` mà bỏ các lớp quota khác. Cần implement auth, DB, scan, cleanup, status, OS ACL và download endpoint có authorization.

Trên Windows hoặc Linux container, filesystem path/permission khác; chọn storage root từ **cấu hình triển khai được phê duyệt** và kiểm tra không có public static mapping, thay vì hardcode `wwwroot`.

## 27. PHP: upload vào thư mục ngoài public_html

Một app PHP có thể có layout:

```text
/var/www/example/public_html/index.php
/var/lib/example/private-uploads/
```

Ví dụ đơn giản:

```php
<?php

$privateDir = '/var/lib/example/quarantine';
$maxBytes = 2_000_000;

if (!isset($_FILES['document'])) {
    http_response_code(400);
    exit('FILE_REQUIRED');
}

$file = $_FILES['document'];

if ($file['error'] !== UPLOAD_ERR_OK ||
    $file['size'] <= 0 ||
    $file['size'] > $maxBytes) {
    http_response_code(400);
    exit('INVALID_FILE');
}

$storageKey = bin2hex(random_bytes(16)) . '.bin';
$destination = $privateDir . DIRECTORY_SEPARATOR . $storageKey;

if (!move_uploaded_file($file['tmp_name'], $destination)) {
    http_response_code(500);
    exit('UPLOAD_FAILED');
}

// Chỉ chạy sau khi move vào thư mục do app quản lý.
chmod($destination, 0600);

// Production: quét file, ghi metadata/tenant/status;
// không gửi destination hoặc storageKey ra client.
http_response_code(202);
header('Content-Type: application/json');
echo json_encode(['status' => 'QUARANTINED']);
```

**Giới hạn quan trọng:**

- `move_uploaded_file` có semantics có thể **ghi đè destination nếu tên đã tồn tại**. Random 128-bit key giúp giảm xác suất trùng, nhưng nếu cần bảo đảm create-exclusive tuyệt đối, phải có cơ chế cấp phát key/storage với điều kiện không overwrite ở lớp storage.
- Directory phải **không thuộc `public_html`** và không có Apache/Nginx alias cho phép truy cập trực tiếp.
- Cấu hình `upload_max_filesize`, `post_max_size`, số file và timeout được áp tại PHP/web server. Kiểm tra `$_FILES['size']` không thay những giới hạn này.
- Đuôi tên file gốc và `$_FILES['type']` đều không đáng tin.
- Lệnh `chmod` sau move không phải bảo đảm toàn diện về race window/ACL; permission của thư mục, temp location và chính sách triển khai cũng cần an toàn.
- Cần auth, CSRF protection khi thích hợp, metadata DB, malware scan và download endpoint.
- Nếu file không thuộc một luồng public, **không chuyển nó về thư mục web server sau scan** chỉ để tiện tạo URL.

## 28. Object storage: ngoài web root theo nghĩa cloud

Trên cloud, tệp có thể được lưu trong **object storage** thay vì filesystem của web server. Một object trong bucket không có khái niệm “web root” theo directory truyền thống, nhưng ranh giới tương đương là:

**Object có thể truy cập công khai qua URL hay phải đi qua IAM/authorization?**

Một kiến trúc private object storage:

```mermaid
flowchart LR
    U[Client] --> A[Upload API]
    A --> I[AuthN/AuthZ + quota]
    I --> P[Private bucket prefix / quarantine]
    P --> S[Scan + validation workflow]
    S --> M[Metadata DB: READY]
    D[Download API với fileId] --> Z[Object-level AuthZ]
    M --> Z
    Z --> B[Private object read / short-lived signed URL]
    B --> U
```

Yêu cầu:

- **Block public access** theo khả năng của provider.
- Bucket/object policies và IAM chỉ cho service roles được duyệt.
- Không để ACL/public read do client quyết định.
- Không cấu hình CDN origin cho phép request public tùy ý tới private bucket.
- Key do server sinh, có namespace/tenant partition nếu cần và policy nhất quán.
- Encryption, retention/lifecycle và audit theo dữ liệu.
- Multipart upload có cleanup/quota.
- Download qua ứng dụng hoặc **signed URL TTL ngắn** được cấp sau AuthZ.
- Khi có signed URL, phải hiểu cơ chế revoke, CDN cache và token leakage.

**Bucket tên “private” không tự là bucket private.** Chính sách IAM, bucket public settings, CDN origin và signed URLs quyết định khả năng truy cập thực tế.

## 29. Signed URLs: quyền có thời hạn, không phải public vĩnh viễn

Một signed URL có thể cho client tải hoặc upload object trực tiếp mà không đi qua luồng bytes của application server. Điều này hữu ích cho file lớn, nhưng URL trở thành **bearer capability**: ai nắm URL có thể sử dụng trong thời gian và phạm vi nó cấp quyền.

### Khi cấp signed download URL

1. Client gửi `fileId`.
2. API xác thực caller.
3. API kiểm tra tenant/resource permission và `status == READY`.
4. API tạo URL cho **đúng object key**, method và TTL được duyệt.
5. URL không được mở quyền list bucket hoặc chọn object khác.
6. Response có cache/referrer/privacy policy theo độ nhạy cảm.
7. Giám sát/tối giản logging để không ghi raw signed URL.
8. Hết hạn/revoke/quyền thay đổi phải được hiểu rõ theo cơ chế provider.

### Khi cấp signed upload URL

1. Caller đã có quyền upload.
2. Key do server cấp; không cho caller tự sửa prefix tùy ý.
3. Giới hạn request/content length hoặc policy tương ứng nếu provider hỗ trợ.
4. Quy định content type/method/checksum nếu dùng.
5. Upload vào **quarantine prefix**.
6. Server xác nhận object thật sự tồn tại, size/type/checksum và scan trước khi READY.
7. Có cleanup cho abandoned uploads và multipart sessions.
8. Không tin callback “upload thành công” từ client như chứng cứ duy nhất.

**Một signed URL ngắn hạn không thay authorization ở bước cấp URL**. Nó cũng không chặn XSS/malware nếu browser dùng object ở context chủ động.

## 30. CDN và reverse proxy có thể tạo đường truy cập công khai ngoài ý định

Một sơ đồ hạ tầng:

```text
Internet
    |
    v
CDN
    |
    v
Nginx / Apache / application gateway
    |
    +-- /assets/  -> public static assets
    |
    +-- /files/   -> ?? nếu alias tới private dir sẽ là lỗ hổng
    |
    +-- /api/     -> application authorization
```

Dù app code đã lưu đúng `/var/lib/myapp/private-uploads`, một cấu hình như:

```nginx
# KHÔNG NÊN cho file riêng tư:
location /uploads/ {
    alias /var/lib/myapp/private-uploads/;
}
```

có thể biến file private thành public download.

### Nginx `internal` như một lựa chọn có kiểm soát

Một số hệ thống dùng `X-Accel-Redirect`: application làm AuthZ, sau đó Nginx stream private file bằng **internal location**:

```nginx
# MẪU MINH HỌA: cấu hình production cần review path mapping.
location /_protected_files/ {
    internal;
    alias /var/lib/myapp/private-uploads/;
}
```

Workflow:

1. Client gọi `GET /api/files/{fileId}`.
2. Application xác minh auth, tenant, READY status.
3. Application chỉ tạo `X-Accel-Redirect` tới **path nội bộ đã chuẩn hóa từ server storage key**.
4. Nginx kiểm tra request internal và phục vụ bytes.
5. Client không thể request trực tiếp `/_protected_files/...` nếu `internal` được cấu hình và thực thi đúng.

**Không đưa raw filename/path từ client vào `X-Accel-Redirect`.** Header cũng phải đúng syntax; storage key phải thuộc allowlist và mapping trong internal location không cho traversal.

## 31. Container và Kubernetes: volume mount không tự riêng tư

Trong container, một thư mục private có thể nằm trên PVC, volume hoặc object storage mount. Vị trí filesystem không tự nói lên ai có quyền đọc.

Kiểm tra:

- Container nào mount volume?
- Mount có read-only ở những process chỉ cần đọc không?
- Web/static server container có mount private volume không?
- Service account có quyền cloud storage rộng không?
- Security context `runAsUser`/`fsGroup` phù hợp không?
- Có privileged container hoặc hostPath mount ngoài ý định không?
- File được phục vụ qua một ingress route/sidecar khác không?
- Có ephemeral disk cleanup và quota không?
- Scan worker có quyền đọc/ghi đúng partition không?
- Backup/snapshot của volume có chính sách truy cập tương ứng không?

**Một phân vùng private trong pod vẫn có thể bị lộ qua API/CDN cấu hình sai.** Tối thiểu cần kiểm soát network routing, IAM, filesystem mount và application authorization.

## 32. Temporary directories: đừng coi temp file là vùng lưu lâu dài

Thư viện upload, convert hoặc scan có thể dùng thư mục temporary. Một số môi trường sử dụng `/tmp` hoặc storage tạm trong container.

Rủi ro:

- File còn tồn tại sau crash, không cleanup.
- Temp filenames dễ đoán hoặc collision khi ứng dụng tự đặt tên.
- Permissions quá rộng hoặc shared temp directory cho nhiều processes.
- Symlink race nếu dùng tên dựa trên client.
- Disk đầy khi nhiều request/scan jobs.
- Temp content chứa tài liệu nhạy cảm xuất hiện trong backup/log/crash dump.
- File tạm có thể được đọc bởi process không thuộc trust boundary.

Nguyên tắc:

1. Tạo tệp bằng API secure temp file / random unique key.
2. Dùng thư mục riêng có ACL/owner phù hợp.
3. Không dùng temp path làm URL hoặc nơi lưu dữ liệu lâu dài.
4. Có byte cap/disk quota và cleanup trong `finally`/defer.
5. Có reconciliation sau crash.
6. Phân biệt **quarantine**, **ready private storage** và **temporary working directory**.
7. Xóa temp trước khi publish metadata READY nếu pipeline yêu cầu.

### Disk full là một trường hợp cần test

Khi disk đầy, write có thể thất bại sau khi file đã được tạo một phần. Không được đánh dấu metadata `READY` hoặc trả URL tải được nếu write không thành công và chưa qua validation.

## 33. File preview, SVG, PDF và inline rendering

Lưu private không tự làm an toàn **cách browser nhận dữ liệu**. Nếu download endpoint trả:

```http
Content-Type: text/html
Content-Disposition: inline
```

với bytes HTML do user cung cấp, browser có thể render tài liệu như active content trong một context có quyền tùy origin/sandbox. SVG, PDF và các format khác có khả năng/giới hạn tùy browser, parser và cách nhúng.

### Hướng mặc định cho file chưa tin cậy

```http
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="download.bin"
X-Content-Type-Options: nosniff
Cache-Control: private, no-store
```

Header trên là **mẫu chính sách download-as-attachment**, không phải yêu cầu cố định cho mọi file. Dùng formatter chuẩn cho `Content-Disposition` và filename; không tự nối raw originalName.

Nếu cần preview:

- Tách origin riêng, không dùng origin chứa session/auth cookies quan trọng.
- Dùng sandbox phù hợp cho iframe/renderer.
- Chỉ render loại media đã được kiểm tra.
- Scan/convert trong process cách ly với resource limits.
- Chọn Content-Type đúng và cấu hình CSP, `X-Content-Type-Options`, referrer policy phù hợp.
- Không chèn raw HTML/SVG vào `innerHTML` của ứng dụng.
- Không cho file preview được phát ra từ host có quyền truy cập tài nguyên nội bộ mà không AuthZ.

**Content-Disposition attachment giảm rủi ro inline rendering nhưng không tự vô hiệu mọi loại nội dung** khi người dùng cố tình mở file bằng ứng dụng khác.

## 34. Cache, Range requests và phản hồi tải file

Download file lớn thường dùng streaming, caching hoặc HTTP Range. Những tối ưu này phải tuân theo quyền:

- **Authorization trước file read hoặc signed URL generation**.
- Kiểm tra trạng thái READY và quyền theo principal/tenant.
- Nếu dữ liệu riêng, chọn `Cache-Control` và CDN policy phù hợp.
- Không để shared cache trả nội dung tenant A cho tenant B do cache key thiếu auth dimension.
- HTTP Range chỉ được phục vụ **sau AuthZ**, và phải áp giới hạn tài nguyên.
- Không lộ `ETag`/metadata có thể giúp suy ra private file giữa tenant nếu privacy policy không cho.
- Nếu signed URL đã cấp, TTL/caching/revoke semantics cần nằm trong threat model.
- Nếu dùng Nginx internal redirect, application phải thiết lập response headers đúng và kiểm thử qua edge.
- Khi xóa/revoke object, xử lý CDN invalidation/cache TTL theo yêu cầu.

**Một URL khó đoán không thay chính sách cache và quyền.** Đừng dùng CDN công khai như tầng phân phối private bytes nếu chưa có thiết kế signed/protected delivery cụ thể.

## 35. File download headers: không để tên file thành header injection

Tên gốc lưu trong DB có thể chứa CR/LF, dấu nháy, dấu chấm phẩy hoặc ký tự Unicode. Nếu được ghép vào `Content-Disposition`:

```javascript
// KHÔNG NÊN:
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + record.originalName + '"'
);
```

thì một tệp được upload từ lâu có thể trở thành **second-order header injection** khi người khác tải xuống.

Biện pháp:

1. Lưu `originalName` như metadata không tin cậy.
2. Áp tên file hiển thị theo policy, có length/canonicalization phù hợp.
3. Dùng **Content-Disposition builder** của framework, có escaping/encoding đúng chuẩn.
4. Chọn `attachment` nếu không có preview policy.
5. Đặt `Content-Type` theo policy, không tin client multipart header.
6. Không đưa raw storage path, internal URL hoặc signed URL vào logs.
7. Test với tên file Unicode, quotes, separators, CR/LF và tên cực dài.

**Storage ngoài web root ngăn đường static serving trực tiếp; header validation bảo vệ khi ứng dụng chủ động phục vụ tệp**. Hai lớp bảo vệ này bổ sung cho nhau.

## 36. Object-level authorization: riêng tư nghĩa là đúng người mới đọc được

Một endpoint có xác thực vẫn có thể bị **IDOR/BOLA** nếu người dùng thay `fileId` để đọc file của người khác.

Anti-pattern:

```javascript
// KHÔNG NÊN: chỉ kiểm tra caller đã login.
app.get("/api/files/:fileId/download", requireAuthenticatedUser,
  async (req, res) => {
    const file = await db.files.findById(req.params.fileId);
    if (!file) return res.sendStatus(404);
    // Phục vụ file mà chưa kiểm tra tenant/owner/ACL.
  }
);
```

Một thiết kế đúng cần xét:

1. **Authentication:** caller là ai?
2. **Tenant scope:** file thuộc tenant nào và caller đang ở tenant nào?
3. **Resource-level permission:** caller có quyền đọc file cụ thể không?
4. **Status:** file đã qua scan/validation và đang READY không?
5. **Purpose:** quyền tải file khác quyền xem preview, chia sẻ hoặc xóa.
6. **Time/revocation:** quyền còn hiệu lực không?
7. **Audit:** ghi kết quả allow/deny, không log raw file contents.

Ví dụ pseudo-query theo tenant:

```sql
SELECT file_id, storage_key, safe_download_name, detected_media_type
FROM private_files
WHERE file_id = :file_id
  AND tenant_id = :authenticated_tenant_id
  AND status = 'READY'
  AND deleted_at IS NULL;
```

Truy vấn phải dùng **parameter binding**, không nối raw input vào SQL. Với hệ phức tạp còn cần ACL/ownership checks sau khi tìm record. `tenant_id` lấy từ auth context, không từ request body.

**Trả 404 cho tài nguyên không được phép** có thể giúp giảm khả năng dò sự tồn tại, nhưng không thay authorization thực. Kể cả khi ID là UUID ngẫu nhiên, quyền vẫn phải được kiểm tra.

## 37. Tách namespace theo tenant mà không tin tenant path từ client

Nếu lưu object theo tenant prefix:

```text
private/
  tenants/
    tenant-42/
      9cf4...bin
    tenant-73/
      73af...bin
```

cấu trúc này có thể giúp áp IAM/quotas hoặc vòng đời tài nguyên, nhưng **không được để caller tự gửi `tenantId` rồi nối nó vào path**.

Anti-pattern:

```javascript
// KHÔNG NÊN:
const key = "tenants/" + req.body.tenantId + "/" + req.body.filename;
```

Thay bằng:

```javascript
function makeStorageKey(authenticatedTenantId) {
  // Tenant ID phải được framework/auth service xác minh.
  if (!/^tenant-[0-9]{1,12}$/.test(authenticatedTenantId)) {
    throw new TypeError("Invalid tenant");
  }
  return "tenants/" + authenticatedTenantId +
    "/" + crypto.randomUUID() + ".bin";
}
```

Nếu object store có cơ chế phân quyền theo prefix, cấu trúc key phải tương thích IAM policy. Nhưng **key prefix không tự là authorization**: service role có thể có quyền đọc toàn bucket, và ứng dụng vẫn phải kiểm tra metadata/tenant.

### Không tạo “cross-tenant cache”

Ngay cả khi API AuthZ đúng, CDN/proxy/shared file cache có thể gây rò tệp nếu cache key thiếu tenant/principal hoặc cached response mang quyền quá rộng. Với dữ liệu riêng, chọn cách phân phối và cache policy bảo đảm không phát lại bytes cho tenant khác.

## 38. Những đường lộ file ngoài API chính

Một tài liệu có thể bị lộ từ:

- Static alias hoặc resource handler phụ.
- File browser/debug endpoint.
- Object storage bucket hoặc public ACL.
- CDN origin trực tiếp.
- Default backup/snapshot URL.
- Directory listing.
- File index/search endpoint không kiểm tra tenant.
- Thumbnail/preview service tạo public URL.
- Signed URL trong log, email hoặc Referer.
- Development/test server bị bật ở production.
- Temporary file directory được mount thành static path.
- API export batch trỏ tới object key mà không đối chiếu quyền.

**Không chỉ test `/api/files/{id}`.** Hãy test cả những URL hoặc host **không nên hoạt động**, kiểm tra edge/CDN và có inventory mọi read path.

Một chính sách tài nguyên riêng tư đúng yêu cầu: **không có con đường thay thế không kiểm tra quyền**.

## 39. Content validation, AV scanning và trạng thái quarantine

File upload có thể dùng để đưa malware hoặc nội dung exploit vào parser/preview service. Việc đặt file ngoài web root giảm nguy cơ phân phối/trực tiếp thực thi, nhưng file vẫn có thể bị:

- User tải xuống và mở bằng ứng dụng riêng.
- Worker xử lý PDF, ảnh, Office, ZIP hoặc media.
- Công cụ tìm kiếm/indexer phân tích.
- Thumbnail generator render.
- Document-to-HTML service chuyển đổi sang active content.

### Pipeline nhiều lớp

1. Giới hạn file size/type theo business.
2. Lưu vào quarantine private storage.
3. Xác định định dạng thực phù hợp, không chỉ dựa extension/MIME khai báo.
4. Scan malware/AV nếu chính sách cần.
5. Nếu chạy parser/converter, dùng sandbox ít quyền, giới hạn tài nguyên và network.
6. Nếu có CDR/transcoding, phân biệt **file gốc** và **đầu ra đã xử lý**; mỗi object có status/key riêng.
7. Chỉ cập nhật READY sau khi các bước bắt buộc đạt.
8. Kiểm tra quyền tại download endpoint.
9. Có cơ chế re-scan/revoke khi threat intelligence hoặc policy thay đổi.

**AV scanner không phải chứng chỉ “an toàn tuyệt đối”.** Có false negatives và cập nhật chữ ký; do đó placement, sandbox, content policy và auth vẫn cần.

## 40. ZIP, archive extraction và những đường dẫn bên trong file

Một file ZIP được lưu ngoài web root vẫn có thể gây **path traversal khi giải nén** nếu hệ thống dùng đường dẫn từ archive entries mà không kiểm tra.

Ví dụ mô hình rủi ro:

```text
private-uploads/archive.zip
    |
    v
Extractor dùng raw entry name
    |
    +-- relative path ngoài thư mục giải nén
    +-- symlink/hardlink entry
    +-- số lượng file hoặc bytes giải nén rất lớn
```

Đây là lớp rủi ro thường được gọi là **Zip Slip/path traversal during extraction**.

### Khi giải nén

- Ưu tiên thư viện extractor có API an toàn và được cập nhật.
- Chỉ chấp nhận file types phù hợp.
- Không tin entry filenames hoặc directory paths.
- Giải nén trong **sandbox/quarantine root** riêng, không vào web root hay thư mục cấu hình.
- Từ chối absolute paths, parent traversal và đường dẫn ngoài policy.
- Chặn symlink/hardlink nếu không có nhu cầu, hoặc xử lý theo resolver/permissions an toàn.
- Giới hạn số file, tổng bytes giải nén, tỉ lệ nén, depth và thời gian.
- Kiểm tra quyền và trạng thái tất cả output trước khi dùng/publish.
- Không tạo ra public link cho raw extracted files.

**Storage ngoài web root không tự ngăn archive extraction traversal.** Nó chỉ làm ranh giới đầu tiên ít nguy hiểm hơn.

## 41. File converter và parser: tệp riêng tư vẫn có thể bị diễn giải

Một PDF/Office/image converter có thể đọc file và dùng external resources, font, URL hoặc template. Tệp đã nằm ngoài web root vẫn là **dữ liệu chưa tin cậy**.

Rủi ro tùy tool:

- Parser/decoder vulnerabilities.
- Resource exhaustion do file phức tạp.
- External network fetch/SSRF từ embedded URLs.
- Command/argument injection nếu shell command được ghép từ filename/options.
- Ghi output ra path ngoài ý định.
- Active HTML/SVG content sau transform.
- Metadata/preview được phục vụ công khai mà chưa AuthZ.

### Hướng giảm rủi ro

1. Ưu tiên library API không shell; nếu chạy process, dùng fixed executable + argv array.
2. Không cho tên file hoặc user-supplied options quyết định subcommand/flags.
3. Worker chạy ít quyền, filesystem read/write scope riêng, network egress hạn chế.
4. Set CPU/memory/file size/timeout quotas.
5. Input và output nằm trong storage private/quarantine.
6. Dùng random output key, không dùng original filename.
7. Validate/scan output trước khi đánh dấu READY.
8. Không trộn “tệp đã upload” và “bản preview có thể hiển thị trên web” thành một cùng object/key thiếu policy.

**Một scanner/converter bị compromise không nên có quyền đọc toàn bộ kho dữ liệu riêng hoặc secrets của ứng dụng.** Đây là lý do chia role/mount và network policy.

## 42. Backup, retention và xóa dữ liệu

Private storage không chỉ liên quan upload/download; nó còn ảnh hưởng bảo mật dữ liệu lâu dài.

Thiết kế cần có:

- Backup/snapshot được mã hóa và phân quyền.
- Không để backup export ra public object URL hoặc developer workstation ngoài policy.
- Data classification và retention theo loại file.
- TTL cho quarantine, temporary uploads và abandoned multipart sessions.
- Xóa hoặc revoke metadata và object theo quy trình.
- Cleanup orphan files khi DB và storage không nhất quán.
- Replication/quorum theo yêu cầu availability.
- Cơ chế key management khi dùng storage encryption.
- Audit truy cập object/storage bucket.
- Xử lý legal hold hoặc các ràng buộc retention khi áp dụng.

### Xóa trong object storage

Một API `DELETE /api/files/{id}` có thể đánh dấu deleted trong DB trước, rồi worker xóa object. Trong thời gian chờ, endpoint phải **không cho tải**, dù bytes còn trong storage. Với signed URLs đã phát hành, cần hiểu TTL/revocation/CDN cache. Không tuyên bố “xóa ngay mọi bản sao” nếu backup/replica vẫn còn theo retention policy.

## 43. Migration: chuyển từ public uploads sang private storage

Nhiều hệ thống đã có file nằm trong `public/uploads`. Việc chỉ di chuyển thư mục có thể làm hỏng URL cũ hoặc gây lộ qua CDN cache.

Một kế hoạch migration an toàn:

1. Inventory public URLs, filesystem paths, buckets, proxies, CDN và consumers.
2. Phân loại file: public thực sự, private, cần re-scan, phải xóa.
3. Tạo private storage với permission/IAM/quotas và metadata schema.
4. Viết API download/AuthZ mới trước khi chuyển dữ liệu.
5. Di chuyển/copy objects và kiểm tra integrity/checksum.
6. Cập nhật DB mapping `fileId → storageKey` trong transaction/idempotent job.
7. Chỉ chuyển READY sau khi file được kiểm tra và quyền đúng.
8. Cắt public static route/alias và xóa bản public cũ.
9. Invalidate CDN caches/URLs phù hợp, theo TTL/provider semantics.
10. Regression tests xác nhận link công khai cũ không còn trả nội dung riêng.
11. Giám sát 403/404/download failures và lỗi mất file.
12. Có rollback plan **không bật lại public access** cho dữ liệu private.

**Nếu dữ liệu đã từng công khai, việc chuyển nơi lưu không thể thu hồi những bản sao đã bị tải trước đó.** Cần đánh giá incident/privacy exposure riêng khi phù hợp.

## 44. Cách xây bộ test cho “ngoài web root”

Một bài kiểm thử tốt phải chứng minh **hành vi truy cập**, không chỉ assert một cấu hình path string.

Ba nhóm bắt buộc:

| Nhóm | Câu hỏi | Cấp độ test |
| --- | --- | --- |
| **Vị trí** | File thực tế có được lưu ngoài vùng static mapping không? | Unit/config + integration |
| **Quyền** | User chưa xác thực hoặc tenant khác có tải được không? | API authorization test |
| **Đường thay thế** | Static URL, CDN, proxy alias hoặc object URL có trả file không? | End-to-end/infrastructure test |

### Không chỉ kiểm tra path trên đĩa

Đoạn assertion:

```python
assert not str(file_path).startswith("/srv/myapp/public/")
```

**không đủ** để kết luận riêng tư: `Nginx alias` có thể trỏ tới path khác; filesystem symlink có thể đi qua directory; một static middleware khác có thể expose private directory. String-prefix check cũng dễ sai khi hai directory có prefix giống nhau.

Để xác minh security property, cần test **HTTP access path thực tế** và permission/config của các thành phần phục vụ.

### Test bằng “marker” thay dữ liệu thật

Lưu một tệp giả có nội dung:

```text
PRIVATE_TEST_MARKER_7f2d
```

Sau đó kiểm tra:

1. Người có quyền tải qua `GET /api/files/{fileId}/download` nhận được đúng marker.
2. Người không login nhận 401/403 theo policy.
3. Tenant khác nhận 403/404 theo policy, không có bytes marker.
4. Request trực tiếp tới static/public URL không lộ marker.
5. Quarantine/REJECTED object không thể tải.
6. Upload có `originalName` bất thường không tạo path bên ngoài private root.
7. Scan fail hoặc write fail không tạo status READY.
8. File lớn quá limit không được tạo bản published.

**Không dùng private data thật** để chứng minh access control.

## 45. Node.js/Supertest: API không trả private file cho tenant khác

Ví dụ với `supertest`, giả định test fixture khởi tạo Express app, database và private storage; những helper như `seedPrivateFile` phải được triển khai trong project.

```javascript
import request from "supertest";
import { describe, it, expect } from "vitest";

// app và helpers là fixtures của dự án, không phải module có sẵn.
// import { app, seedPrivateFile, loginAs } from "./test-fixtures";

describe("private file download", () => {
  it("từ chối khách chưa đăng nhập", async () => {
    const file = await seedPrivateFile({
      owner: "user-a",
      tenant: "tenant-a",
      status: "READY",
      content: "PRIVATE_TEST_MARKER_7f2d"
    });

    const response = await request(app)
      .get("/api/files/" + file.fileId + "/download");

    expect([401, 403]).toContain(response.status);
    expect(response.text ?? "").not.toContain(
      "PRIVATE_TEST_MARKER_7f2d"
    );
  });

  it("không trả file tenant khác", async () => {
    const file = await seedPrivateFile({
      owner: "user-a",
      tenant: "tenant-a",
      status: "READY",
      content: "PRIVATE_TEST_MARKER_7f2d"
    });

    const token = await loginAs("user-b", "tenant-b");
    const response = await request(app)
      .get("/api/files/" + file.fileId + "/download")
      .set("Authorization", "Bearer " + token);

    expect([403, 404]).toContain(response.status);
    expect(response.text ?? "").not.toContain(
      "PRIVATE_TEST_MARKER_7f2d"
    );
  });

  it("tệp chờ scan không được download", async () => {
    const file = await seedPrivateFile({
      owner: "user-a",
      tenant: "tenant-a",
      status: "QUARANTINED",
      content: "PRIVATE_TEST_MARKER_7f2d"
    });

    const token = await loginAs("user-a", "tenant-a");
    const response = await request(app)
      .get("/api/files/" + file.fileId + "/download")
      .set("Authorization", "Bearer " + token);

    expect([403, 404, 409]).toContain(response.status);
    expect(response.text ?? "").not.toContain(
      "PRIVATE_TEST_MARKER_7f2d"
    );
  });
});
```

Đây là **test blueprint**, cần import `app` và test helpers thật. Mỗi helper phải tạo/xóa dữ liệu trong test DB và test storage riêng, không động vào production. Với binary responses, cấu hình response parser phù hợp và so bytes trong `response.body` thay vì mặc định `response.text` luôn có giá trị.

### Vì sao test authorization ở đây quan trọng?

Lưu ngoài web root không có nghĩa mọi API đọc file đều đúng. Để hoàn thành security requirement, cần chứng minh người không có quyền **không thể lấy bytes** dù biết `fileId`.

## 46. Integration test: static URL không được phục vụ private bytes

Trong test environment, tạo private file có marker và thử các đường URL có khả năng vô tình phục vụ nó:

```text
/assets/<storageKey>
/uploads/<storageKey>
/media/<storageKey>
/static/<storageKey>
/files/<storageKey>
/_protected_files/<storageKey>
```

Không được coi đây là danh sách cố định. Các URL cần được lấy từ **routing/static configuration thực sự** của ứng dụng/hạ tầng.

### Ví dụ Playwright API test (minh họa)

```javascript
import { test, expect } from "@playwright/test";

test("private storage không bị lộ qua static URLs", async ({
  request
}) => {
  const storageKey = "test-private-marker.bin";

  // Fixture deployment phải đảm bảo file này đang nằm
  // ở PRIVATE storage, không phải public assets.
  const candidatePaths = [
    "/assets/" + storageKey,
    "/uploads/" + storageKey,
    "/media/" + storageKey,
    "/_protected_files/" + storageKey
  ];

  for (const path of candidatePaths) {
    const response = await request.get(path);
    const body = await response.body();

    // SPA fallback có thể trả 200 kèm HTML,
    // điều cần bảo đảm là không phát tệp private.
    expect(body.toString("utf8"))
      .not.toContain("PRIVATE_TEST_MARKER_7f2d");
  }
});
```

Test minh họa cần `baseURL` và fixture storage đã được cấu hình. Dùng marker riêng biệt và test cả domain/CDN origin tương ứng; một request tới app domain không chứng minh một public object URL ở domain khác là private.

**Kỳ vọng bảo mật là “không phát private bytes cho caller không có quyền”**, không nhất thiết phải là status 404 trong mọi kiến trúc.

## 47. Test filename/path traversal và symlink

Một bộ test nên thử tên file metadata có các nhóm:

| Nhóm | Input minh họa | Điều cần xác nhận |
| --- | --- | --- |
| Dot segment | `../outside.txt` | Không biến thành path lưu ngoài root |
| Nested separators | `a/b/c.txt` | Không tạo tùy ý subdirectory |
| Windows separators | `a\\b.txt` | Không phụ thuộc OS parsing |
| Absolute path | `/tmp/example.txt` | Không chọn đích filesystem |
| Drive-like name | `C:\\temp\\x.txt` | Không được coi là path Windows |
| Dotfiles | `.env` | Không ghi đè config |
| Double extension | `report.pdf.html` | Không dùng extension đơn lẻ xác thực |
| Unicode filename | `hợp-đồng.pdf` | Metadata được serialize an toàn |
| CR/LF | `report\\nname.pdf` | Không tạo header injection lúc download |
| Very long name | Hơn giới hạn policy | Reject/truncate theo hợp đồng |
| Same name repeated | Hai upload có tên gốc giống | Hai storage keys khác nhau |
| Symlink to outside | Fixture trên test FS được cấp quyền | Không mở/ghi vượt root |
| Concurrent uploads | Nhiều request cùng lúc | Không overwrite, ID/DB consistent |

### Assertion quan trọng

- Storage key **không được xây từ original filename**.
- Thao tác create-exclusive không đè file đã có.
- Khi create-exclusive thất bại vì collision, cleanup **không xóa file có trước**.
- Không bị tràn ra public directory.
- File được lưu ở đúng private root đã cấu hình.
- Tên file gốc chỉ dùng ở metadata và Content-Disposition formatter.
- Các filesystem checks/test symlink phản ánh đúng OS và quyền người dùng thực thi.

**Không dùng một test lexical path containment để kết luận symlink/TOCTOU an toàn.** Nếu attacker có thể sửa directory entries, cần test handle-based filesystem operations hoặc dùng storage layer có semantics phù hợp.

## 48. Test object storage, CDN và signed URL

Một bộ test cloud/infrastructure cần xác minh:

1. Không thể dùng anonymous request để tải object private từ provider endpoint.
2. Public ACL/bucket policy không thể được client thêm qua upload flow.
3. CDN domain không có đường public nào dẫn tới quarantine/private object.
4. Signed download URL chỉ được cấp sau object-level AuthZ.
5. Signed URL hết hạn đúng TTL và chỉ cho method/object đã định.
6. Signed upload URL chỉ cho ghi đúng key/prefix, method, headers và kích thước theo policy.
7. Sau upload, object chưa READY không được tải qua application.
8. Sau revoke/delete, API không còn cấp signed URLs mới.
9. Hệ thống biết giới hạn revoke của signed URLs cũ và cache.
10. Logs không giữ raw signed URL hoặc credentials khi không cần.
11. Object list/read permissions của service account chỉ theo least privilege.
12. Test bucket có versioning, lifecycle, replication và object ownership theo cấu hình thực.

**Những test này phải chạy trong môi trường cloud test có quyền phù hợp**, không gửi request phá hoại tới bucket production hoặc bên thứ ba.

## 49. Ma trận kiểm thử Storage ngoài web root

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Upload PDF hợp lệ từ người có quyền | Lưu quarantine ngoài web root |
| Upload cùng original filename nhiều lần | Storage keys khác nhau, không overwrite |
| Upload filename chứa `../` | Không thay destination |
| Upload filename chứa slash/backslash | Không tạo path do client quyết định |
| Upload tên giống file config | Không ghi đè config |
| Upload vượt byte cap | Reject, không READY, cleanup |
| Multipart có quá nhiều fields/files | Reject theo limits |
| Disk đầy khi ghi | Không publish nửa file |
| DB insert thất bại | Cleanup/reconciliation, không orphan public |
| Scanner chưa xong | Không download |
| Scanner từ chối | Không READY, giữ/xóa theo policy |
| User chưa đăng nhập | Không đọc private bytes |
| User tenant khác biết fileId | Không đọc private bytes |
| User có quyền, READY | Download thành công |
| URL tĩnh tới private storage key | Không trả private bytes |
| Nginx internal URL được gọi trực tiếp | Không phát private file |
| CDN direct object URL vô danh | Bị từ chối |
| Public object ACL trong upload | Không được chấp nhận |
| Signed URL không có AuthZ | Không được cấp |
| Signed URL sau TTL | Không còn dùng được theo policy |
| Tenant revoked | API không cấp URL mới |
| Filename chứa CR/LF | Không tạo header giả |
| Filename HTML-like | UI hiển thị như text |
| HTML/SVG upload | Không render active origin ngoài policy |
| ZIP có path traversal | Extractor không ghi ngoài sandbox |
| ZIP có rất nhiều entries | Dừng theo limits |
| Symlink tới file ngoài root | Không đọc/ghi vượt chính sách |
| Preview converter cố truy cập network | Bị chặn nếu không được phép |
| Object deleted nhưng DB còn metadata | Không trả bytes; reconciliation |
| Public URL cũ sau migration | Không trả dữ liệu private |
| CDN cache sau revoke | Tuân theo TTL/invalidation policy |
| Backup snapshot | Không có anonymous access |
| Cùng file ở nhiều tenants | Không lẫn cache/quyền/metadata |

**Ma trận cần được điều chỉnh theo backend thực tế**: filesystem, object storage, CDN, Nginx hoặc proxy có những APIs và cơ chế lỗi khác nhau.

## 50. Tình huống tổng hợp: nền tảng lưu tài liệu hợp đồng đa tenant

Một dịch vụ cho công ty tải hợp đồng PDF, yêu cầu cộng tác nội bộ xem, tải bản gốc và tạo preview.

### Thiết kế ban đầu có rủi ro

- API lưu file vào `public/uploads/{originalName}`.
- PDF được truy cập qua `/uploads/...`, không có AuthZ.
- Tên file từ user có thể chọn đường dẫn hoặc đè file cũ.
- File trở thành public ngay khi upload, trước virus scanning.
- Tính năng preview chuyển đổi PDF bằng tool có quyền file/network rộng.
- Public URL được lưu trong email, log và chia sẻ qua chat.
- Khi tài liệu bị xóa, CDN vẫn cache bản cũ.

### Thiết kế lại

1. **Authenticate/authorize:** xác định user, tenant, quyền upload/đọc.
2. **Ingest limits:** request bytes, số file, size và loại file theo hợp đồng.
3. **Random key:** server tạo opaque storage key, không dùng original filename.
4. **Quarantine:** ghi vào private bucket hoặc private filesystem directory.
5. **Validation/scan:** kiểm tra PDF thực, malware scan và giới hạn độ phức tạp.
6. **Metadata:** DB ghi `fileId`, `tenantId`, `ownerId`, trạng thái, checksum, size.
7. **Status publish:** chỉ READY sau khi đủ các bước; có cleanup khi lỗi.
8. **Authenticated download:** API kiểm tra quyền theo fileId; stream hoặc cấp signed URL TTL ngắn.
9. **Preview:** worker sandbox tạo phiên bản xem riêng, không phục vụ raw HTML/SVG trên privileged origin.
10. **Proxy/CDN:** không có public alias vào private storage; cache policy riêng tư.
11. **Audit:** structured logs chỉ ghi fileId, actor/tenant và outcome, không raw URL chứa chữ ký.
12. **Delete/retention:** revoke metadata, xóa object theo quy trình, xử lý cache/backup.
13. **Tests:** cross-tenant, direct static URL, scanner status, filename traversal, symlink, CDN và migration.

```mermaid
flowchart TD
    A[Client upload hợp đồng] --> B[AuthN/AuthZ + byte limits]
    B --> C[Random storage key]
    C --> D[Private quarantine]
    D --> E[Scan + type validation]
    E --> F{Đủ điều kiện?}
    F -->|Không| X[Reject + cleanup/audit]
    F -->|Có| G[Metadata READY]
    H[Download fileId] --> I[Object-level AuthZ]
    G --> I
    I --> J[Stream / short-lived signed URL]
    J --> K[Client được quyền]
    L[Public static/CDN path] --> M[Không ánh xạ private storage]
```

**Bất biến kiến trúc:** Tệp từ nguồn chưa tin cậy được lưu như **dữ liệu riêng tư**; mọi việc phân phối có quyền đều đi qua **một quyết định authorization có chủ đích**, không qua URL static tự sinh.

## 51. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Tên folder là private nên an toàn.” | Còn static aliases, IAM, CDN và API routes. |
| “Ngoài `public` thì không ai tải được.” | Nginx `alias` hoặc framework route vẫn có thể expose. |
| “URL ngẫu nhiên đủ bảo vệ tài liệu riêng.” | Không thay object-level AuthZ; có thể lộ URL. |
| “File download route đã login nên an toàn.” | IDOR/BOLA vẫn xảy ra nếu không kiểm tra quyền từng file. |
| “Tệp PDF không có script thì đưa public được.” | Còn dữ liệu nhạy cảm và quyền truy cập. |
| “Chặn đuôi `.php` là đủ.” | Server handlers/config và active content khác vẫn tồn tại. |
| “Chỉ cần `noexec` cho thư mục upload.” | Interpreter và browser có thể đọc/diễn giải bytes. |
| “MIME do multipart khai báo đáng tin.” | Phải kiểm tra nội dung theo nghiệp vụ. |
| “Lưu `basename(originalName)` luôn an toàn.” | Có collision, reserved names, encoding và OS semantics. |
| “Đường dẫn sau normalize không thể bị symlink race.” | Filesystem có TOCTOU, cần handle/permission policy. |
| “`chmod 0600` tự phân quyền giữa tenants.” | Cùng application identity vẫn cần DB/object AuthZ. |
| “File scan xong là có thể public.” | Scan không quyết định quyền riêng tư. |
| “Private bucket không bao giờ có public URL.” | IAM, public ACL, CDN và signed URLs quyết định truy cập. |
| “Signed URL chỉ dành cho owner.” | Ai giữ bearer URL có thể dùng trong phạm vi nó cấp. |
| “Cấp signed URL là thay toàn bộ AuthZ.” | AuthZ bắt buộc trước khi cấp URL. |
| “File outside webroot thì không còn path traversal.” | Upload/extract/download path vẫn cần bảo vệ. |
| “Thêm `Content-Disposition` đủ để ngăn mọi XSS.” | Còn MIME, origin, preview, browser/file viewers. |
| “Nginx internal redirect luôn an toàn.” | Vẫn phải AuthZ trước và validate mapping/key. |
| “File ở object storage nên không cần quota.” | Vẫn có cost, request abuse, multipart cleanup và DoS. |
| “Đổi đường dẫn public sang private thu hồi hết dữ liệu.” | Bản sao và cache cũ có thể còn tồn tại. |
| “Chỉ test một download endpoint là đủ.” | Cần kiểm tra static URLs, CDN, preview, backup và IAM. |

## 52. Checklist review Storage ngoài web root

- [ ] Đã inventory mọi nơi có thể lưu/đọc file: local disk, temp, network FS, bucket, CDN, preview, backup?
- [ ] Có chỉ định rõ web root/static routes và private storage root bằng cấu hình deployment?
- [ ] Private uploads **không được ánh xạ trực tiếp** từ URL static, Nginx/Apache alias hoặc framework middleware?
- [ ] Web server/sidecar không có quyền truy cập private storage ngoài nhu cầu?
- [ ] Object store có block public access/IAM least privilege, không cho client tạo public ACL?
- [ ] Upload có authentication và quyền trên tenant/resource?
- [ ] Storage key do server tạo với entropy đủ lớn, không dùng original filename?
- [ ] originalFilename chỉ là metadata và có length/encoding/display policy?
- [ ] File ID gửi ra API khác storage path/key nội bộ?
- [ ] Tạo file có exclusive-create, không overwrite và cleanup không xóa file đã tồn tại?
- [ ] Có kiểm soát symlink/TOCTOU phù hợp với threat model và quyền thư mục?
- [ ] Có byte cap ở gateway và trong streaming, không chỉ multipart `Content-Length`?
- [ ] Có giới hạn số file/field, request rate, concurrency và quota theo tenant?
- [ ] Có loại file allowlist, MIME/content checks và scan phù hợp rủi ro?
- [ ] File mới nằm quarantine, không READY trước scan và metadata publish?
- [ ] Có rollback/cleanup/reconciliation khi write, DB, scan hoặc process crash?
- [ ] ZIP/extraction có chống traversal, symlink và decompression bombs?
- [ ] Converter/preview worker có process isolation, CPU/memory/time/network limits?
- [ ] Download tìm file theo fileId và kiểm tra **object-level AuthZ** trước mở file?
- [ ] Download kiểm tra tenant, owner/ACL, status READY, delete/revoke?
- [ ] Không còn public alternate path qua static alias, preview, temp, CDN hoặc object origin?
- [ ] Nếu dùng `X-Accel-Redirect`, mapping có `internal` và header chỉ tạo từ trusted storage key?
- [ ] Nếu dùng signed URLs, có AuthZ trước khi cấp, TTL, method/key scope và log redaction?
- [ ] Signed upload URL chỉ cho quarantine key và được verify sau upload?
- [ ] File download có Content-Disposition formatter, Content-Type policy, nosniff và cache policy phù hợp?
- [ ] Nội dung HTML/SVG/preview không chạy trong privileged origin ngoài chính sách?
- [ ] CDN/shared caches không phát file của tenant khác; revoke/caching được hiểu đúng?
- [ ] Storage encryption, backup, retention, delete lifecycle và audit phù hợp?
- [ ] Có tests cho unauthorized user và cross-tenant file ID?
- [ ] Có tests direct public URLs và anonymous object access thật, không chỉ path string?
- [ ] Có tests filename traversal, collisions, symlinks và concurrent uploads?
- [ ] Có tests size limits, disk full, scanner failure và incomplete files?
- [ ] Có tests private files không được phục vụ sau migration hoặc xóa quyền?
- [ ] Có regression sau khi sửa Nginx/Apache, static middleware, bucket IAM hoặc CDN config?

## 53. Ghi nhớ

**Storage ngoài web root** là một nguyên tắc phòng vệ căn bản của upload/file-handling security: **bytes do người dùng hoặc nguồn ngoài cung cấp không được đặt ở nơi web server tự phục vụ hoặc diễn giải như tài nguyên công khai**, trừ khi nghiệp vụ thực sự yêu cầu và có một chính sách publish rõ ràng.

Một thiết kế vững chắc cần kết hợp:

1. **Tách khu vực lưu:** public static assets, private ready storage, quarantine và temporary files có ranh giới khác nhau.
2. **Không để user chọn path:** dùng random server-generated storage key, metadata `fileId` và original filename chỉ để hiển thị.
3. **Quyền theo từng object:** mọi download/preview đều phải kiểm tra authentication, tenant/resource authorization và trạng thái READY.
4. **Giảm quyền thực thi và truy cập:** không có static aliases vào private storage; OS permissions, IAM, container mounts, CDN và object access được cấu hình least privilege.
5. **Bảo vệ pipeline:** input/body limits, content validation, malware scan, atomic publish, symlink/TOCTOU controls, sandbox conversion và cleanup.
6. **Tải file an toàn:** streaming/download response, Content-Disposition builder, MIME/nosniff/cache policy, signed URL TTL ngắn nếu dùng.
7. **Kiểm chứng từ ngoài vào:** không chỉ đọc cấu hình mà còn test rằng người không có quyền **không thể lấy private bytes qua bất kỳ URL/API thay thế nào**.

**Bất biến quan trọng:** **Tệp do nguồn không tin cậy cung cấp phải được lưu như dữ liệu thuộc một vùng quyền được xác định; việc có bytes trên disk hoặc trong bucket không bao giờ tự cấp quyền phục vụ, diễn giải, thực thi hay phân phối nội dung đó cho người dùng Internet.**




