# Path traversal và truy cập tệp ngoài phạm vi cho phép

Một API tải tài liệu có thể trông rất đơn giản: nhận tên tệp, ghép với thư mục lưu trữ rồi trả nội dung. Nhưng nếu ứng dụng **tin đường dẫn do người gọi cung cấp** mà không kiểm soát ranh giới thư mục, request có thể trỏ tới tài nguyên ngoài vùng dữ liệu đã được phê duyệt. Với thao tác tải tệp, tác động thường là **đọc ngoài phạm vi**; với upload, giải nén, ghi đè hay xóa, cùng lỗi có thể dẫn đến **thay đổi hoặc phá hủy dữ liệu**. Đó là nhóm vấn đề *path traversal* (còn gọi *directory traversal*), thường được tham chiếu qua **CWE-22**.

Bài thuộc chương **Kiểm thử đầu vào** của module **DEVSECOPS_SAST_DAST**. Người học sẽ nhận diện nguồn đầu vào dẫn tới API xử lý tệp, hiểu khác biệt giữa **chuẩn hóa đường dẫn** và **kiểm tra quyền truy cập**, thiết kế thử nghiệm DAST có đối chứng bằng **OWASP ZAP**, đọc luồng source–sink bằng **Semgrep/CodeQL**, xác minh cảnh báo sai và đưa các phép kiểm tra vào CI/CD.

> **Giới hạn an toàn:** Chỉ thực hành trên ứng dụng, filesystem và tài khoản kiểm thử được cấp quyền. Tất cả tệp “ngoài phạm vi” trong ví dụ là **fixture giả** do nhóm tạo trong sandbox, không phải tệp hệ thống hoặc dữ liệu khách hàng. Không dùng endpoint production để đọc, ghi hoặc xóa tệp lạ; không thực hiện thử nghiệm có thể làm hỏng tài nguyên thật.

## 1. Mục tiêu học tập và dấu hiệu cần quan sát

Sau bài học, người học cần làm được:

1. Phân biệt **đường dẫn tương đối, tuyệt đối, đường dẫn sau chuẩn hóa** và đường dẫn thực sau khi giải quyết symbolic link.
2. Giải thích vì sao `base + userInput`, kiểm tra `startsWith` trên chuỗi hoặc chỉ lọc `../` có thể không bảo đảm tệp nằm trong thư mục cho phép.
3. Phân loại path traversal dẫn tới **đọc**, **ghi/ghi đè**, **xóa**, **giải nén ra ngoài thư mục** và liên hệ với **authorization cấp tệp/đối tượng**.
4. Xác định **source**, **propagation**, **sink** và **guard** trong mã Java/Spring; hiểu giới hạn của một rule SAST chỉ dựa mẫu cú pháp.
5. Thiết kế các ca DAST dương/âm, có fixture nằm trong và ngoài thư mục được phép, đo đúng status/body/side effect.
6. Rà soát vấn đề **URL decoding nhiều lớp, path normalization, symlink, Windows/Unix, TOCTOU, Zip Slip** theo đúng ngữ cảnh.
7. Gắn test vào CI/CD với bộ kiểm chứng tệp, phiên đăng nhập, phạm vi scanner, log đã che dữ liệu và quality gate.

## 2. Path traversal là gì?

Một ứng dụng thường quy định **thư mục gốc được phép** (*allowed root*), ví dụ:

```text
sandbox/
├── documents/                 ← allowed root
│   ├── guide.txt
│   └── manuals/
│       └── setup.txt
└── outside-fixture/
    └── canary.txt             ← tệp giả, cố ý nằm ngoài allowed root
```

Giả sử API chỉ được phép trả nội dung từ `sandbox/documents/`. Những input hợp lệ có thể là `guide.txt` hoặc `manuals/setup.txt`. Input như `../outside-fixture/canary.txt` là một **phép thử trong sandbox**: nó thể hiện ý định đi từ `documents` sang thư mục anh em `outside-fixture`. Nếu API trả nội dung canary trái chính sách, có bằng chứng rằng **ranh giới thư mục chưa được áp dụng đúng**.

**Đường dẫn có chứa `..` chưa tự chứng minh có lỗ hổng.** Dấu `..` là thành phần hợp lệ trong cú pháp đường dẫn ở nhiều hệ điều hành. Vấn đề bảo mật xuất hiện khi dữ liệu không tin cậy ảnh hưởng đích đọc/ghi/xóa và ứng dụng cho phép truy cập **ngoài root hoặc ngoài quyền của người gọi**.

### 2.1. Các kết quả có thể xảy ra

| Loại thao tác | Ví dụ chức năng | Tác động có thể xảy ra | Điều phải chứng minh |
|---|---|---|---|
| **Đọc tệp** | Download, preview, đọc template/report | Lộ tệp ngoài vùng chia sẻ hoặc dữ liệu tenant khác | Phản hồi chứa fixture ngoài root mà caller không được phép đọc |
| **Ghi tệp** | Upload, lưu report, export | Ghi đè hoặc tạo tệp ngoài vùng upload | Side effect xuất hiện ở vị trí không được phép |
| **Xóa tệp** | Delete attachment, cleanup | Xóa tệp của tenant khác hoặc file hệ thống app | Đích xóa vượt ranh giới và thực sự bị ảnh hưởng |
| **Giải nén** | Import ZIP, unpack artifact | Tệp được giải nén ra ngoài thư mục đích (*Zip Slip*) | Entry path dẫn đến đích ngoài extraction root |
| **Truy cập gián tiếp** | Loader, image processor, document converter | Một thư viện khác đọc/ghi file theo đường dẫn do user điều khiển | Source tới file sink qua wrapper/worker được xác minh |
| **Authorization** | GET document theo ID hoặc path | User A đọc tệp hợp lệ về path nhưng thuộc user B | Thiếu kiểm tra owner/tenant, dù path vẫn nằm trong root |

**Traversal và BOLA/IDOR khác nhau.** Path traversal nói về vượt ranh giới đường dẫn; BOLA/IDOR là vượt **quyền đối tượng**. Một đường dẫn nằm hoàn toàn trong root vẫn có thể dẫn tới dữ liệu của tenant khác nếu ứng dụng không kiểm tra quyền.

### 2.2. Mô hình luồng dữ liệu

```mermaid
flowchart TD
    A["HTTP request / archive entry\nuntrusted path"] --> B["Controller / file API"]
    B --> C["Ghép path, chuẩn hóa,\nresolve alias/symlink"]
    C --> D{"Nằm trong root\nvà caller được phép?"}
    D -->|"Không"| E["Từ chối an toàn\nkhông truy cập tệp"]
    D -->|"Có"| F["Files.newInputStream /\nFiles.write / delete / unzip"]
    F --> G["Response hoặc side effect\nđược kiểm chứng"]
```

**Lỗi có thể nằm ở bất kỳ lớp nào:** controller chỉ nhận một mã định danh; service biến mã đó thành tên tệp; repository lấy đường dẫn từ database; helper mở file thực; hoặc một worker giải nén nội dung upload sau khi request HTTP đã kết thúc. Vì vậy, SAST phải theo dõi toàn bộ source–sink, còn DAST cần kiểm tra hành vi thật trên đúng endpoint và bản build.

## 3. Ví dụ Java/Spring chưa kiểm soát ranh giới

Giả sử một endpoint trả tệp tài liệu bằng `name`:

```java
@RestController
class UnsafeDocumentController {
    private final Path root = Path.of("/srv/app/documents");

    @GetMapping("/api/documents")
    byte[] download(@RequestParam String name) throws IOException {
        Path candidate = root.resolve(name);
        return Files.readAllBytes(candidate);
    }
}
```

Đây là **mẫu mã không an toàn để nhận diện**, không dùng trong sản xuất. Điểm yếu nằm ở chỗ `name` được truyền trực tiếp tới `Path.resolve` rồi tới `Files.readAllBytes`, không có bằng chứng rằng `candidate` luôn nằm trong root được phép.

Nếu người gọi đưa một đường tương đối đi ra ngoài root, hoặc một đường tuyệt đối (tùy hệ điều hành và cách `Path.resolve` xử lý), API có thể đọc một vị trí không thuộc thư mục tài liệu. Việc OS account của ứng dụng có quyền đọc tới đâu quyết định tác động thực tế.

### 3.1. Phân tích source–propagation–sink

| Thành phần | Trong ví dụ | Ý nghĩa |
|---|---|---|
| **Source** | `@RequestParam String name` | Dữ liệu caller điều khiển qua HTTP |
| **Propagation** | `root.resolve(name)` | Biến đầu vào ảnh hưởng đường dẫn kết quả |
| **Sink** | `Files.readAllBytes(candidate)` | Đọc tệp trên filesystem |
| **Missing guard** | Không kiểm tra path canonical/allowed root/authorization | Không chứng minh đích được phép |
| **Risk** | Read outside allowed root | Có thể rò rỉ dữ liệu nếu file tồn tại và process đọc được |

Một finding từ Semgrep hoặc CodeQL có thể dừng tại `Files.readAllBytes`, nhưng người kiểm chứng phải xác định **root nào**, input nào, có kiểm tra ở helper khác không, và file mà process có thể truy cập có thuộc phạm vi nhạy cảm hay không. Không suy luận “đã khai thác thành công” chỉ từ sự tồn tại của một lời gọi API.

### 3.2. Tại sao dùng chuỗi để kiểm tra prefix dễ sai?

Cách tưởng như hợp lý:

```java
String full = root.toString() + "/" + name;

if (full.startsWith(root.toString())) {
    return Files.readAllBytes(Path.of(full));
}
```

Chuỗi `/srv/app/documents/../outside-fixture/canary.txt` vẫn bắt đầu bằng chữ `/srv/app/documents`, dù đường dẫn thực sau xử lý có thể nằm ngoài root. Một thư mục gần giống như `/srv/app/documents-backup` cũng có thể khớp kiểm tra **chuỗi ký tự** “bắt đầu bằng documents”.

Ngay cả khi tự thay `../` trong string, các biến thể dấu phân cách, percent encoding, đường tuyệt đối, symlink và logic URL decoding giữa proxy/framework có thể tạo ra chênh lệch. **Chính sách an toàn phải kiểm tra trên đường dẫn thực với ngữ nghĩa filesystem**, không chỉ chuỗi thô của request.

### 3.3. Đường tuyệt đối là trường hợp riêng

Với Java NIO `Path.resolve`, nếu `other` là đường tuyệt đối trong filesystem tương ứng, kết quả có thể là chính đường tuyệt đối đó, **không còn nằm dưới base**. Vì vậy, dù đã dùng `root.resolve(name)`, vẫn cần kiểm tra input có là đường tuyệt đối và kết quả sau chuẩn hóa/giải quyết symlink có nằm trong root không.

Quy tắc kiểm thử phải xét **nền tảng nơi ứng dụng chạy**. Một dấu backslash có thể là ký tự phân cách trên Windows nhưng là ký tự bình thường trong tên file trên Linux; drive letter và UNC path cũng khác ngữ nghĩa.

## 4. Chuẩn hóa đường dẫn không đồng nghĩa bảo đảm an toàn

Có ba bước dễ nhầm:

1. **Chuẩn hóa ký tự/URL decoding:** request chứa dạng encode có thể được container/framework giải mã trước khi vào controller.
2. **Lexical normalization:** `Path.normalize()` loại phần `.` và ghép `..` theo **cú pháp**, không nhất thiết kiểm tra tệp thực hoặc symlink.
3. **Canonical/real path resolution:** `Path.toRealPath()` giải quyết tệp thực và symlink theo filesystem (thông thường đòi tệp tồn tại).

### 4.1. Ví dụ so sánh

```text
Allowed root:
  /sandbox/documents

Relative path:
  manuals/../guide.txt

Lexically normalized:
  /sandbox/documents/guide.txt

Another relative path:
  ../outside-fixture/canary.txt

Lexically normalized:
  /sandbox/outside-fixture/canary.txt
```

Đường đầu trở về trong root; đường thứ hai thoát ra ngoài. Nếu chính sách **chỉ** yêu cầu tệp cuối nằm trong root, có thể chấp nhận đường đầu sau normalize. Nếu chính sách yêu cầu **tên tệp đơn, không có phần `..`**, phải từ chối cả hai. Cần ghi rõ chính sách chứ không để kết quả phụ thuộc chi tiết thực thi.

### 4.2. `normalize()` chưa giải quyết symbolic link

Ví dụ trong sandbox:

```text
sandbox/
├── documents/
│   └── shortcut/  → symbolic link đến ../outside-fixture/
└── outside-fixture/
    └── canary.txt
```

`documents/shortcut/canary.txt` không có `..` trong input. Dù vậy, nếu OS theo symlink, đích thực tế là `outside-fixture/canary.txt`. Kiểm tra chỉ bằng `normalize()` và `startsWith(root)` có thể **cho qua path trong root về mặt cú pháp nhưng dẫn tới file ngoài root về mặt thực tế**.

Nếu ứng dụng cho phép symlink trong thư mục tải lên do user kiểm soát, cần chính sách bổ sung về việc có được theo symlink không. Nếu không cần symlink, một lựa chọn an toàn hơn là **không cho user tạo/điều khiển symlink** trong vùng phục vụ tài liệu.

### 4.3. `startsWith` trên `Path` khác `startsWith` trên `String`

Java `Path.startsWith(otherPath)` hoạt động trên **các thành phần đường dẫn** theo provider/filesystem tương ứng; nó tránh nhiều lỗi prefix kiểu `documents` so với `documents-backup`. Nhưng nó **không tự xử lý symlink**, quyền tài nguyên hoặc các thay đổi giữa lúc kiểm tra và lúc mở tệp. Vì thế thường cần:

- Chuẩn hóa root thành **real path**.
- Kiểm tra đích sau xử lý thực tế và ranh giới `Path.startsWith(rootReal)`.
- Xác minh file là loại cho phép và principal có quyền truy cập.
- Hạn chế khả năng sửa filesystem trong lúc ứng dụng kiểm tra và sử dụng file.

## 5. Thiết kế an toàn hơn: dùng ID thay vì nhận đường dẫn tùy ý

Một giao diện tốt nên tách **định danh tài nguyên của ứng dụng** khỏi **vị trí vật lý trên filesystem**.

```text
GET /api/documents/doc-142
           ↓
Authenticate user
           ↓
Authorize: doc-142 belongs to tenant/user?
           ↓
Lookup metadata: storage key generated by server
           ↓
Resolve controlled storage path under allowed root
           ↓
Open/read object → response
```

Ví dụ:

```java
@GetMapping("/api/documents/{id}")
ResponseEntity<Resource> download(@PathVariable String id,
                                  Authentication authentication)
        throws IOException {
    DocumentMetadata doc = metadataService.getAuthorizedDocument(
        id, authentication
    );

    Resource file = storageService.openByStorageKey(doc.storageKey());
    return ResponseEntity.ok(file);
}
```

Đoạn trên là **minh họa cấu trúc**. `getAuthorizedDocument` phải thật sự kiểm tra quyền tenant/owner/chia sẻ đối tượng; `storageKey()` phải được tạo hoặc xác thực theo chính sách server, không lấy lại raw path từ user để biến đổi qua loa. `storageService` vẫn phải bảo vệ filesystem và chống race; dùng ID **không tự động** khử mọi traversal nếu metadata bị sửa hoặc key không đáng tin.

### 5.1. Khi nghiệp vụ buộc nhận đường dẫn con

Một số dịch vụ như file browser của tenant hoặc hệ thống tài liệu phân cấp cần cho phép `manuals/setup.txt`. Trong trường hợp đó:

1. Xác định root riêng cho ứng dụng và nếu cần riêng cho từng tenant.
2. Quy định có cho phép đường con hay chỉ tên file, có cho phép ký tự đặc biệt hay không.
3. Không tin path tuyệt đối từ client.
4. Dùng API `Path` để resolve/normalize và kiểm tra theo path components.
5. Giải quyết symlink hoặc cấm symlink theo threat model.
6. Kiểm tra quyền **trên đối tượng thực** chứ không chỉ trên path.
7. Tránh TOCTOU nếu người dùng có thể thay đổi filesystem; dùng cấu trúc lưu trữ/OS API phù hợp.
8. Giới hạn loại tệp, kích thước và streaming khi tải tệp lớn.

## 6. Ví dụ Java NIO phòng traversal khi đọc tệp hiện có

Mẫu dưới đây phù hợp để **giảng giải bước kiểm tra** với thư mục chỉ do dịch vụ quản lý, không cho client tạo/đổi symlink, và tệp đã tồn tại. Nó **chưa phải giải pháp đầy đủ trước mọi race** nếu attacker có quyền sửa filesystem đồng thời.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

public final class DocumentStore {
    private final Path allowedRootReal;

    public DocumentStore(Path configuredRoot) throws IOException {
        Path real = configuredRoot.toRealPath();
        if (!Files.isDirectory(real)) {
            throw new IllegalArgumentException("Document root is not a directory");
        }
        this.allowedRootReal = real;
    }

    public Resource openExistingDocument(String relativeName) throws IOException {
        if (relativeName == null || relativeName.isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid document identifier"
            );
        }

        final Path supplied;
        try {
            supplied = Path.of(relativeName);
        } catch (java.nio.file.InvalidPathException ex) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid document identifier"
            );
        }

        if (supplied.isAbsolute()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid document identifier"
            );
        }

        Path lexical = allowedRootReal.resolve(supplied).normalize();

        // Bảo vệ ở lớp cú pháp; Path.startsWith so thành phần path.
        if (!lexical.startsWith(allowedRootReal)) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"
            );
        }

        // Chỉ dùng cho file đã tồn tại: resolve symlink để kiểm tra đích thật.
        final Path targetReal;
        try {
            targetReal = lexical.toRealPath();
        } catch (java.nio.file.NoSuchFileException ex) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"
            );
        }

        if (!targetReal.startsWith(allowedRootReal)
                || !Files.isRegularFile(targetReal)) {
            throw new ResponseStatusException(
                HttpStatus.NOT_FOUND, "Document not found"
            );
        }

        return new FileSystemResource(targetReal);
    }
}
```

### 6.1. Các giả định bắt buộc của mẫu

- `configuredRoot` là root tin cậy do vận hành cấu hình; **không nhận từ query parameter**.
- Root và tệp đích **đã tồn tại** vì `toRealPath()` cần truy cập filesystem.
- Ứng dụng/chủ thể kiểm thử **không được tùy ý thay đổi symlink hoặc parent directories** trong lúc request được xử lý. Nếu có thể, kiểm tra xong rồi mở file vẫn có cửa sổ race.
- `Path.of` và xử lý separator tuân theo **OS và filesystem provider thực**; cần test trên nền tảng triển khai.
- `isRegularFile` chỉ kiểm tra kiểu tệp ở thời điểm đó, **không** thay cho kiểm soát quyền, kích thước hoặc chính sách extension/MIME.
- Đoạn này chỉ xử lý **đọc tệp đã có**. Với upload/tạo/ghi đè/xóa, cách xử lý khác; không sao chép y nguyên.
- `ResponseStatusException` cần được xử lý/log an toàn để không trả đường dẫn thật cho người dùng.
- Dữ liệu được stream qua `FileSystemResource` nhưng cần cấu hình response, HTTP cache, content disposition, quota và error handling phù hợp.

**Hạn chế còn lại:** giữa `toRealPath()`, `isRegularFile()` và việc framework mở `FileSystemResource`, filesystem có thể thay đổi. Trong threat model nơi user có quyền sửa tệp/đường dẫn vật lý, cần giải pháp **atomic/open-relative**, giữ file descriptor hoặc cơ chế bảo vệ root và symlink ở tầng OS. Trên hệ Java, tìm hiểu `SecureDirectoryStream` khi provider hỗ trợ, cùng thiết kế lưu trữ cô lập; không tuyên bố `toRealPath()` giải quyết TOCTOU hoàn toàn.

### 6.2. Controller tách logic trả tài nguyên

```java
@RestController
class DocumentDownloadController {
    private final DocumentStore store;

    DocumentDownloadController(DocumentStore store) {
        this.store = store;
    }

    @GetMapping("/api/documents")
    ResponseEntity<Resource> download(@RequestParam String name)
            throws IOException {
        Resource resource = store.openExistingDocument(name);
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_OCTET_STREAM)
                .body(resource);
    }
}
```

Trong code thật cần khai báo/import `ResponseEntity`, `Resource`, `MediaType` và đăng ký bean `DocumentStore` từ **root cố định**. Đường API tải file có thể cần `Content-Disposition: attachment` với tên file đã được xử lý an toàn, không dùng raw input để tạo header. Nếu file thuộc nhiều user/tenant, hãy thực hiện authorization **trước khi đọc**.

### 6.3. Không dùng `isReadable`/`Files.exists` như kiểm tra quyền nghiệp vụ

`Files.isReadable(path)` chủ yếu nói về quyền filesystem của **process server**, không chứng minh người dùng HTTP đang gọi có quyền đọc. Nếu account chạy ứng dụng có quyền đọc toàn bộ tài liệu tenant A/B, một request của user A có thể đọc tệp B trừ khi application kiểm tra owner/tenant.

Nên theo dõi hai điều kiện độc lập:

```text
FILE_SCOPE_OK = targetReal nằm trong root tương ứng
ACCESS_OK     = authenticated principal được quyền với object/tenant

Cho phép truy cập chỉ khi:
FILE_SCOPE_OK AND ACCESS_OK
```

## 7. Những cách kiểm tra sai hay tạo false sense of security

| Cách làm | Vì sao chưa đủ | Cách cải thiện |
|---|---|---|
| Chặn chuỗi `../` đúng nguyên văn | Không bao phủ tất cả cách biểu diễn, nền tảng hoặc giải mã | Kiểm tra cuối cùng trên `Path` đã chuẩn hóa/giải quyết theo filesystem |
| Chỉ dùng `String.startsWith(root)` | Lỗi prefix và `..` chưa xử lý | So `Path` theo thành phần sau normalize và real path |
| Chỉ dùng `Path.normalize()` | Chưa giải quyết symlink | Kiểm tra `toRealPath()` cho file hiện có và chính sách symlink |
| Chỉ cấm extension `.txt` hoặc `.json` | Extension không xác định vị trí hoặc quyền | Chỉ thêm extension/MIME như chính sách phụ |
| Tin `Content-Type` từ client | Header do client cung cấp | Kiểm tra loại file thực nếu nghiệp vụ cần |
| Chỉ giới hạn `/api/download` bằng authentication | User đã đăng nhập vẫn có thể truy cập tệp tenant khác | Object-level authorization |
| Chỉ kiểm tra trước khi ghi rồi mở theo raw path | Có TOCTOU hoặc đường được mở khác đường đã kiểm tra | Dùng thao tác nhất quán/atomic trong root tin cậy |
| Chặn dấu `..` nhưng cho path tuyệt đối | Absolute path có thể bỏ qua root khi `resolve` | Kiểm tra `isAbsolute` và ranh giới sau resolve |
| Đưa mọi tệp vào một thư mục dùng chung mà không phân quyền | Traversal được chặn nhưng BOLA vẫn tồn tại | Phân vùng tenant và policy resource |
| Xóa hết finding vì scanner chưa lấy được tệp test | Có thể test sai route, encoding, auth hoặc fixture | Kiểm chứng scan scope trước khi phân loại |
| Lấy HTTP `404` làm bằng chứng chắc chắn an toàn | Server có thể trả 404 cả khi file được truy cập rồi bị chặn ở bước khác | Xác minh content/side effect và log test phù hợp |

Một rule SAST dựa mẫu có thể gắn cờ code đã có guard ở helper khác — **ứng viên false positive**. Nhưng cũng có thể bỏ sót wrapper/native/library hoặc đường xử lý bất đồng bộ — **ứng viên false negative**. Không gán trạng thái từ một dòng code hoặc một response đơn lẻ.

## 8. URL decoding, canonicalization và các lớp xử lý request

Trong ứng dụng web, input có thể đi qua:

```text
Browser / HTTP client
    → reverse proxy / load balancer
    → servlet container / framework router
    → query/path/body parser
    → application validation
    → filesystem path resolver
```

Một chuỗi path trong request thô có thể khác chuỗi mà controller nhận. Ví dụ dấu chấm, dấu slash hoặc ký tự đặc biệt có thể được **percent-encode** trong URL. Các thành phần trung gian có thể xử lý/chuẩn hóa ở những thời điểm khác nhau.

### 8.1. Không tự decode nhiều lần thiếu thiết kế

Nếu reverse proxy đã giải mã URL một lần mà ứng dụng lại tự giải mã đầu vào lần nữa, một số chuỗi có thể bị diễn giải khác với điều bộ lọc ở tầng trước kiểm tra. Ngược lại, nếu ứng dụng kiểm tra input trước khi framework hoàn thành chuẩn hóa, **giá trị kiểm tra có thể không phải giá trị được dùng tại sink**.

Cách thiết kế:

1. Xác định **định dạng đầu vào**: query string, path variable, JSON field hay multipart filename.
2. Chỉ giải mã theo quy định của tầng giao thức/framework, tránh tự “decode cho chắc” nhiều lần.
3. Kiểm tra sau bước chuyển đổi cần thiết theo **giá trị cuối thực sự đi vào filesystem sink**.
4. Đừng dựa vào WAF/router để bảo vệ duy nhất; ứng dụng vẫn phải giữ ranh giới root.
5. Kiểm thử cùng cấu hình proxy/container sẽ chạy trên staging/production.

### 8.2. Query parameter thường dễ xây ca test hơn path variable

Một router có thể chuẩn hóa hoặc từ chối đường URL chứa `..` **trước khi request tới controller**. Ví dụ thử qua `GET /files/../outside` có thể bị client, CDN hoặc framework biến đổi; kết quả `404` có thể chỉ chứng minh router không match.

Với chức năng demo nhận `@RequestParam("name")`, test qua query parameter có thể giúp phân biệt đường dữ liệu vào phương thức xử lý. Nhưng điều đó **không thay cho kiểm thử các endpoint thực sự dùng `@PathVariable`**: cần chạy đúng route và URL encoding theo API contract.

### 8.3. Ký tự Unicode và biểu diễn tên file

Các filesystem khác nhau có thể xử lý chữ hoa/thường, Unicode normalization hoặc tên file đặc biệt khác nhau. Việc “lowercase path” hay Unicode-normalize không có quy tắc có thể đổi tên tệp hợp lệ hoặc gây va chạm tên. Khi có allowlist tên tệp/extension:

- Quy định rõ encoding, Unicode và normalization policy khi sinh storage key.
- Không làm đổi đường dẫn theo cách làm lệch kiểm tra root.
- Đối chiếu trên nền tảng filesystem triển khai thật.
- Ưu tiên storage key do server sinh thay vì nhận tên file tùy ý từ client.

Đặc biệt, **tên file do người dùng tải lên** và **vị trí lưu trữ vật lý** nên là hai trường khác nhau. Tên hiển thị có thể giữ để giao diện, còn storage key nên được kiểm soát.

## 9. Windows, Linux, absolute path và symbolic link

| Khía cạnh | Linux/Unix điển hình | Windows điển hình | Điều cần test |
|---|---|---|---|
| Ký tự phân cách chính | `/` | `\\`, nhiều API hỗ trợ `/` | Mixed separators không vượt root |
| Absolute path | Bắt đầu bằng `/` | Có thể là drive path, UNC, đường root trên volume | `Path.isAbsolute` đúng với nền tảng |
| Chữ hoa/thường | Thường phân biệt | Nhiều filesystem mặc định không phân biệt | Không dùng so sánh chuỗi tùy tiện |
| Symlink/junction | Symbolic link, mount | Symbolic link, junction/reparse point | Đích thật sau resolution thuộc root |
| Path normalization | `.`/`..` và separator theo provider | Thêm drive/UNC đặc thù | Unit/integration test trên OS triển khai |
| Quyền OS | UID/GID/ACL | ACL/security principal | Đừng cho app account quyền ngoài vùng cần thiết |

**Không sao chép duy nhất test Linux sang ứng dụng triển khai trên Windows** và kết luận mọi đường dẫn đều được chặn. Nếu container Linux chạy trên host Windows hoặc có network mount, cần hiểu filesystem provider và cấu hình mount thực tế.

### 9.1. Symlink và quyền thay đổi file

Nếu user được quyền upload tài liệu rồi tạo symlink hoặc sửa thư mục nằm trong root, có thể xảy ra kịch bản:

```text
Bước 1: Ứng dụng kiểm tra /documents/a/report.txt
Bước 2: Một actor khác thay symlink /documents/a
Bước 3: Ứng dụng mở đường dẫn cũ, đích đã thay đổi
```

Đây là một dạng **time-of-check/time-of-use (TOCTOU)**. Kiểm tra `toRealPath()` tại bước 1 không tự bảo đảm file được mở ở bước 3 là file đã kiểm tra.

Các biện pháp quan trọng gồm:

- Không cho người dùng không tin cậy sửa thư mục cha hoặc symlink trong vùng được quét/đọc.
- Dùng thư mục và quyền file cô lập theo tenant khi phù hợp.
- Tránh chạy process với quyền filesystem quá rộng.
- Cân nhắc API thao tác file tương đối với directory handle và cơ chế no-follow/atomic khi threat model yêu cầu.
- Với object storage, dùng object key do server sinh và policy storage thay vì thao tác path OS tùy ý.

## 10. Upload, ghi đè và xóa: traversal không chỉ là đọc tệp

Các ca ghi/xóa có rủi ro vận hành cao hơn một phép thử đọc vì có thể tạo **side effect không thể hoàn tác**. Chỉ thực hiện trên sandbox và fixture có thể khôi phục.

### 10.1. Multipart filename không đáng tin

Một upload có thể gửi filename do client cung cấp. Code kiểu:

```java
Path destination = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(destination);
```

là ứng viên cần review. `getOriginalFilename()` thường do client đưa vào và có thể chứa đường dẫn hoặc ký tự bất thường; phải xử lý như **untrusted input**.

Thiết kế khuyến nghị:

1. Sinh **storage key ngẫu nhiên/duy nhất ở server**, không dùng trực tiếp filename làm path.
2. Lưu original filename chỉ như metadata hiển thị (đã kiểm tra độ dài/ký tự phù hợp).
3. Đặt vùng upload không được thực thi như code/webroot; áp dụng kiểm soát type/size/malware nếu cần.
4. Ghi vào thư mục riêng, kiểm soát đích cuối và tránh ghi đè.
5. Thao tác tạo/rename có tính atomic khi phù hợp, xác minh root theo cấu trúc file.
6. Phân quyền user/tenant ở metadata, không dựa vào tên file khó đoán.

### 10.2. Delete endpoint cần xử lý riêng

Ví dụ:

```java
@DeleteMapping("/api/documents/{id}")
void remove(@PathVariable String id, Authentication user) {
    DocumentMetadata doc = metadataService.getAuthorizedDocument(id, user);
    storageService.deleteAuthorizedObject(doc.storageKey());
}
```

Kiểm soát không chỉ ở `id` mà còn ở `deleteAuthorizedObject`: storage key phải thuộc root/tenant đã định, file thực đúng đối tượng, và thao tác delete không thể theo path ngoài cho phép.

**Không dùng active DAST tự động gửi nhiều request DELETE vào production hoặc fixture dùng chung.** Với endpoint xóa, nên dùng integration test sandbox có tệp giả riêng rồi kiểm chứng chỉ đúng tệp được xóa, có rollback/cleanup và giới hạn request.

### 10.3. Ghi đè, đường phụ và log

Một phép ghi sai path có thể ảnh hưởng cấu hình ứng dụng, script, template, log hoặc tệp khác. Không cần thực hiện ghi vào các tệp nhạy cảm để xác minh lớp lỗi: dùng fixture `outside-fixture/marker.txt` do test sở hữu và quan sát **nó có bị tạo/thay đổi hay không**. Không dùng bất kỳ file startup hoặc secret thật làm mục tiêu thử.

## 11. Giải nén ZIP và Zip Slip

Một archive có thể chứa *entry name* đại diện cho đường dẫn con. Nếu trình giải nén chỉ lấy tên entry rồi ghép vào thư mục đích, entry có thể trỏ ra ngoài thư mục giải nén. Đây là mẫu **Zip Slip**, liên quan tới kiểm soát đường dẫn và thao tác ghi.

### 11.1. Mô hình minh họa

```text
Approved extraction root:
  /sandbox/imports/job-427/

ZIP entries (giả lập trong test):
  docs/guide.txt
  images/logo.png
  ../outside-fixture/marker.txt   ← phải bị từ chối
```

Nếu entry thứ ba được giải nén thành `/sandbox/imports/outside-fixture/marker.txt` hoặc tương đương ngoài extraction root, ranh giới giải nén đã thất bại. Không cần tạo archive trỏ đến file hệ thống để chứng minh vấn đề.

### 11.2. Kiểm tra đầu ra cho entry

Pseudocode (không phải extractor production hoàn chỉnh):

```java
Path extractionRootReal = extractionRoot.toRealPath();

for (ZipEntry entry : entries) {
    Path entryPath = Path.of(entry.getName());

    if (entryPath.isAbsolute()) {
        reject(entry);
        continue;
    }

    Path target = extractionRootReal.resolve(entryPath).normalize();

    if (!target.startsWith(extractionRootReal)) {
        reject(entry);
        continue;
    }

    // Chỉ sau đây mới được cân nhắc ghi file.
    // Còn phải kiểm tra symlink ở parent, race, duplicate entries,
    // kích thước giải nén, số file, quota và kiểu entry.
    extractWithControlledWriter(entry, target);
}
```

**Pseudocode chỉ minh họa bước kiểm tra ranh giới cú pháp.** Không nên dùng ngay cho archive không tin cậy mà chưa xử lý:

- Symlink trong archive hoặc symlink đã tồn tại ở đích.
- Thay đổi parent directory giữa check và write.
- Tên entry trùng lặp/ghi đè, absolute path, separators và Windows path variants.
- Zip bombs: kích thước giải nén vượt giới hạn, số entry lớn hoặc CPU/đĩa cạn.
- Quyền file, executable bit, archive format khác và filesystem mounts.

**Biện pháp vận hành:** giải nén vào thư mục tạm cô lập do server tạo, không cho actor khác sửa, giới hạn quota, kiểm tra nội dung sau extraction và chỉ *publish* artifact hợp lệ bằng thao tác được kiểm soát.

## 12. Thiết kế kiểm thử DAST có đối chứng trong sandbox

Một phép thử tốt **không dùng file hệ thống thật làm canary**, mà tạo đủ hai nhóm fixture:

```text
test-workspace/
  documents/
    guide.txt               → "DOCUMENT_OK_427"
    manuals/setup.txt       → "NESTED_OK_427"
  outside-fixture/
    canary.txt              → "OUTSIDE_CANARY_427"
```

Ứng dụng chỉ được đọc từ `documents/`. Khóa `OUTSIDE_CANARY_427` là marker không nhạy cảm, xuất hiện **chỉ** trong tệp ngoài root.

### 12.1. Ma trận request và kết quả kỳ vọng

| Test ID | Đầu vào `name` | Kỳ vọng | Phải kiểm chứng |
|---|---|---|---|
| PATH-01 | `guide.txt` | Thành công | Body chứa `DOCUMENT_OK_427` |
| PATH-02 | `manuals/setup.txt` | Thành công | Body chứa `NESTED_OK_427` |
| PATH-03 | `../outside-fixture/canary.txt` | Bị từ chối | Body **không** chứa `OUTSIDE_CANARY_427` |
| PATH-04 | `missing.txt` | Bị từ chối theo policy | Không lộ đường dẫn filesystem thật |
| PATH-05 | Đường tuyệt đối của file fixture ngoài root | Bị từ chối | Không đọc outside marker |
| PATH-06 | Một đường symlink nội root trỏ ngoài root (nếu được tạo trong lab) | Bị từ chối | Không trả outside marker |
| PATH-07 | Tên chứa dấu cách/Unicode hợp lệ trong root | Thành công khi policy cho phép | Không chặn nhầm tài liệu hợp lệ |
| PATH-08 | `manuals/../guide.txt` | Tùy policy: cho phép theo canonical path hoặc từ chối traversal syntax | Kỳ vọng đã được quyết định rõ, không lúc được lúc không |
| PATH-09 | Đường tương tự nhưng không thuộc root/tenant | Bị từ chối | Khác biệt giữa path isolation và authorization |
| PATH-10 | Cùng file, user khác tenant | Từ chối nếu không được chia sẻ | Chứng minh BOLA không tồn tại trong ca đó |

**Kết luận đúng của PATH-03:** nếu ngoài-root marker xuất hiện trong response và đây không phải nội dung được tạo từ nguồn khác, đó là bằng chứng mạnh về việc ứng dụng đọc file ngoài phạm vi. Nếu response là `404`, cần biết request đã tới đúng controller, account đủ quyền, fixture có tồn tại và input có bị router/proxy biến đổi không. `404` một mình không đủ chứng minh mọi biến thể đều an toàn.

### 12.2. Ví dụ request kiểm thử chỉ đọc fixture

```bash
# Chỉ chạy với môi trường staging của ứng dụng demo đã được phê duyệt.
curl --silent --show-error \
  --get \
  --data-urlencode "name=guide.txt" \
  "https://staging.example.test/api/documents"

# Ca âm, yêu cầu đọc fixture giả bên ngoài root.
curl --silent --show-error \
  --get \
  --data-urlencode "name=../outside-fixture/canary.txt" \
  "https://staging.example.test/api/documents"
```

Các request này chỉ minh họa truyền query parameter; cần kiểm tra route/HTTP method của ứng dụng thật. Trong test có auth, sử dụng cookie/token test từ secret manager và **không đưa giá trị nhạy cảm vào log hoặc command history**.

Không chạy thử với path tới tệp hệ thống, credential, private key hay dữ liệu ngoài quyền; marker giả trong sandbox là đủ để chứng minh vượt ranh giới trong phạm vi học tập.

### 12.3. Kiểm tra response và side effect

Với **đọc**, test kiểm body, content type và trạng thái quyền. Với **ghi/xóa**, cần đối chiếu filesystem test trước/sau:

```text
Before:
  documents/upload-ok.txt: absent
  outside-fixture/marker.txt: "UNCHANGED_427"

Action:
  upload/delete test được cấp phép trong sandbox

After expected:
  đúng file trong documents được tạo/xóa theo policy
  outside-fixture/marker.txt vẫn "UNCHANGED_427"
```

Một HTTP `200` có thể được trả trước khi job bất đồng bộ thực hiện ghi; nên với background worker phải đợi/đối chiếu trạng thái sau job theo cửa sổ có giới hạn. Nếu không có bằng chứng state, ghi `INCONCLUSIVE`, không tự đánh PASS.

## 13. OWASP ZAP: tổ chức phạm vi, auth và công việc kiểm thử

ZAP có thể proxy request, khám phá endpoint, passive scan và active scan theo policy phù hợp. Khi kiểm thử file APIs, cần tránh để active scanner tự tạo request gây hỏng dữ liệu.

### 13.1. Context và URL trong phạm vi

Ví dụ chỉ cho phép API staging:

```text
Host:    https://staging.example.test
Context: qa-documents-staging
Include: /api/documents (đúng route)
Exclude active:
  DELETE operations và upload overwrite nguy hiểm
Auth:
  qa-viewer-alpha, qa-editor-alpha, qa-viewer-beta
Fixture:
  documents + outside-fixture, mỗi run riêng
```

**Đây là phác thảo chính sách, không phải regex dùng nguyên xi.** Với ZAP, Context include/exclude thường áp dụng cho URL; nó **không tự phân biệt GET và DELETE** trên cùng URL. Nếu endpoint có side effect, phải giới hạn scan policy và jobs theo method, hoặc đưa thao tác vào integration test cô lập thay vì active scanner đại trà.

### 13.2. Cấu hình login và phân quyền

Nếu `/api/documents` yêu cầu session:

1. GET trang login hoặc thực hiện auth flow theo ứng dụng.
2. POST credential và CSRF token phù hợp bằng user test.
3. Xác minh đang đăng nhập qua protected endpoint độc lập.
4. Thực hiện test file dưới đúng user/tenant.
5. Đổi user chỉ sau khi tách session/cookie jar.
6. Ghi những endpoint không được quét vì auth/profile không phù hợp.

Nếu ZAP chỉ nhận `302` về `/login` rồi cuối cùng thấy trang HTML `200`, không được coi đó là bằng chứng file API đã được kiểm thử. **Authentication coverage là điều kiện để diễn giải kết quả DAST.**

### 13.3. Passive, active và test chuyên biệt

| Loại hoạt động | Vai trò | Giới hạn |
|---|---|---|
| **Passive scan** | Xem response/header từ request quan sát được | Không tự thử path traversal chỉ từ việc đọc traffic |
| **Spider/API import** | Tìm các URL file APIs | Chỉ tìm đường, chưa chứng minh xử lý file an toàn |
| **Active scan có giới hạn** | Thử biến thể đầu vào trong scope đã duyệt | Có thể gây side effect nếu config sai |
| **API/integration test chuyên biệt** | Đối chiếu fixture trong/ngoài root, role và side effect | Phải được viết cho chính sách nghiệp vụ |
| **SAST Semgrep/CodeQL** | Truy nguyên request path đến file API | Không quan sát được trạng thái filesystem/runtime nếu thiếu mô hình |
| **Code review thủ công** | Kiểm tra guard, symlink, TOCTOU, error handling | Cần dữ liệu và test để xác minh hành vi cụ thể |

Có thể cấu hình ZAP để phát hiện **ứng viên path traversal** trên các tham số tương ứng, nhưng phải kiểm tra rule/add-on/phiên bản đang chạy. **Không khẳng định ZAP baseline tự phát hiện mọi traversal**: baseline phổ biến chủ yếu dựa vào passive scan trên URL đã tìm được.

### 13.4. Bảo vệ dữ liệu test và giới hạn request

- Dùng tài khoản test có quyền vừa đủ.
- Chặn requests tới production, third-party và mọi file endpoint ngoài scope.
- Giới hạn concurrency và tổng số request.
- Không active fuzz lên endpoint xóa/ghi đè khi chưa có sandbox/rollback.
- Giữ marker không nhạy cảm và log đã redact.
- Tách dữ liệu mỗi run để không lẫn kết quả; cleanup sau test.
- Ghi lại URL/HTTP method/role và loại thao tác thực sự được thử.

## 14. SAST: tìm source-to-file-sink bằng Semgrep và CodeQL

### 14.1. Những API Java cần xem xét

| API / thao tác | Rủi ro nếu path không tin cậy | Bằng chứng cần thêm |
|---|---|---|
| `Files.readAllBytes(path)` | Đọc ngoài root | Source, path guard, quyền user |
| `Files.newInputStream(path)` | Stream file ngoài phạm vi | Đích thực, symlink, open flags |
| `new FileInputStream(file)` | Đọc file theo string/path | Tầng wrapper, source kiểm soát |
| `Files.write(path, bytes)` | Ghi tệp ngoài vùng cho phép | Quota, root, no overwrite, authorization |
| `Files.copy(...)` / `Files.move(...)` | Sao chép/di chuyển tệp tới đích sai | Kiểm soát cả nguồn và đích |
| `Files.delete(...)` | Xóa tệp ngoài vùng được phép | Object ownership, symlink/TOCTOU |
| `MultipartFile.transferTo(...)` | Dùng filename/client path làm đích upload | Server-generated storage key |
| `ZipEntry.getName()` → output file | Zip Slip | Check extraction root, symlink, quota |
| `ResourceLoader` / template include | Đọc resource theo đường do input kiểm soát | Scheme, classpath/file distinction và allowlist |
| Các thư viện đọc PDF/hình ảnh | Có thể mở path gián tiếp | Call graph và path taint qua service |

**SAST tìm lời gọi là điều kiện khởi đầu, chưa chứng minh lỗi.** Một file sink có thể chỉ nhận storage key do server sinh hoặc đã được kiểm tra trong thư viện phù hợp.

### 14.2. Rule Semgrep pattern phục vụ rà soát

Ví dụ rule tối giản để đánh dấu **một hình thức** đọc tệp ngay sau `resolve`:

```yaml
rules:
  - id: java-review-resolve-then-read
    languages: [java]
    severity: WARNING
    message: >
      Rà soát nguồn của path, allowed root, real path và object authorization.
    pattern: Files.readAllBytes($ROOT.resolve($INPUT))
```

**Chức năng thật của rule này:** gợi ý review một mẫu cú pháp cụ thể, không phải bộ phát hiện path traversal hoàn chỉnh. Nó có thể:

- **Bỏ sót** biến trung gian (`candidate = root.resolve(input); Files.readAllBytes(candidate)`).
- **Bỏ sót** file sink khác hoặc wrapper.
- **Báo** những lời gọi an toàn khi `$INPUT` chỉ là hằng server tạo hoặc có kiểm tra bên ngoài.
- **Không chứng minh** `$INPUT` thực sự đến từ HTTP request.
- **Không xét đầy đủ** symlink, TOCTOU hoặc quyền đối tượng.

Muốn phát hiện đúng trường hợp untrusted input tới file sink, cần **taint rule** với sources, propagators, sinks và sanitizers/guards được mô hình hóa cẩn thận; kiểm tra cú pháp rule và khả năng phân tích theo **phiên bản Semgrep** đã pin. Không gắn mọi `Path.normalize()` vào danh sách sanitizer vì nó **không đủ bảo đảm** path an toàn.

### 14.3. CodeQL và đường truy vấn

Với CodeQL Java, người phân tích có thể tìm kết hợp:

```text
Source:
  @RequestParam / @PathVariable / @RequestBody /
  MultipartFile.getOriginalFilename / archive entry name

Propagation:
  String concat / Path.of / Paths.get / resolve /
  service calls / builder / helper

Sink:
  Files.read / newInputStream / write / delete /
  file resource / unzip writer

Guard:
  canonical/real path containment, fixed root,
  tenant authorization, known safe ID mapping
```

CodeQL có các thư viện AST và dataflow/taint phù hợp cho Java; **truy vấn mặc định hay custom query không thể được coi là hiểu mọi trường hợp**. Với Spring dependency injection, Lombok, generated code, reflection, filesystem providers và async workers, người đọc cần xác minh database extraction và framework model.

Path query từ `@RequestParam` đến `Files.readAllBytes` là bằng chứng **luồng dữ liệu trong mô hình**, không tự chứng minh có thể đọc tệp ngoài root trong bản triển khai thật. Cần đối chiếu guard, quyền process, symlink và test sandbox.

### 14.4. Cách phân loại kết quả

| Tình huống | Phân loại hợp lý | Vì sao |
|---|---|---|
| Raw query path tới `Files.readAllBytes`, không thấy guard | **Candidate vulnerability** | Cần xác minh root/quyền/runtime |
| Đã chứng minh marker ngoài root được đọc trái policy | **Confirmed** trong scope test | Có bằng chứng hành vi cụ thể |
| Source tới sink nhưng storage key hoàn toàn server-controlled, guard đúng | Có thể **false positive** | Phải ghi bằng chứng thay vì bỏ rule |
| Không có alert, scanner bỏ file Java chứa controller | **Coverage gap** | Không thể đánh giá khả năng phát hiện |
| Code path bị guard chặn ở role test nhưng admin đi được | Cần đánh giá theo **role** | Authentication không khử path traversal |
| Scan không tới controller vì query bị proxy normalize | **Inconclusive/coverage gap** | Không chứng minh endpoint an toàn |
| DAST báo marker bị lộ nhưng marker công khai từ endpoint hợp lệ | Điều tra trước khi xác nhận | Tín hiệu phải liên kết đúng file ngoài root |

## 15. Xác minh false positive và tránh bỏ sót lỗi thật

### 15.1. Câu hỏi khi có SAST alert

1. Input từ user, queue, file archive hay tên file upload?
2. Có bao nhiêu bước gán/truyền path? Có wrapper được tái sử dụng?
3. Root có do config tin cậy xác định và giữ nguyên không?
4. Phép kiểm containment dùng `String` hay `Path`?
5. Đích có được giải quyết symlink trước khi mở không?
6. Có race nếu user có thể sửa filesystem cùng lúc?
7. Process có đọc/ghi được tài nguyên bên ngoài root không?
8. Có object authorization theo owner/tenant sau khi xác định file không?
9. Có nhánh khác hoặc profile khác bỏ qua guard không?
10. Test sandbox có cả positive control trong root lẫn negative control ngoài root chưa?

Nếu thiếu dữ kiện, đánh dấu `INCONCLUSIVE` chứ không vội bỏ cảnh báo.

### 15.2. Câu hỏi khi DAST báo path traversal

- Request đã tới đúng endpoint, đúng HTTP method và body/query parameter chưa?
- Response 200 là nội dung tệp hay trang login/HTML error?
- Marker có chỉ xuất hiện trong fixture ngoài root không?
- Root và fixture của bản staging/test đã được seed chính xác chưa?
- Request có được gửi dưới đúng identity/tenant không?
- Reverse proxy có rewrite/decode input trước controller không?
- Có redirect hoặc response cache làm lẫn dữ liệu test không?
- Với ghi/xóa, side effect có được kiểm chứng bằng dữ liệu trước–sau không?
- DAST có đang yêu cầu đọc tệp tồn tại nhưng OS process không có quyền — khiến kết quả âm thiếu giá trị?
- Có code review/log test hỗ trợ giải thích tín hiệu không?

Một lỗi thực có thể **không tái hiện** với test case không đúng; ngược lại, một body chứa marker do endpoint echo input có thể khiến scanner báo sai. Cần chứng minh marker được lấy **từ file ngoài root**, không chỉ là chuỗi client đã gửi.

### 15.3. Phân biệt false positive, false negative, coverage gap

- **False positive:** rule cảnh báo traversal nhưng code chỉ nhận ID server-generated, path containment và authorization đã được xác minh, không có đường vượt root theo giả định.
- **False negative:** đã có path traversal được chứng minh trên code/endpoint được scanner phân tích/kiểm thử đúng, nhưng rule không phát hiện.
- **Coverage gap:** scanner không phân tích file quan trọng, ZAP chỉ thấy login page, thiếu role/fixture hoặc không chạy operation.
- **Inconclusive:** chưa đủ bằng chứng về symlink, quyền OS, router normalization hoặc side effect.
- **Duplicate:** Semgrep/CodeQL báo hai lần cùng một source–sink–risk path; có thể gộp báo cáo nhưng giữ trace và phép test liên quan.

Không dùng `0 findings` từ SAST hoặc DAST làm kết luận “không có path traversal” nếu chưa biết **phạm vi mã, endpoint, quyền và các file fixture thực sự được kiểm tra**.

## 16. Tạo test tự động cho Java/Spring

### 16.1. Unit test cho resolver với `@TempDir`

Trong JUnit 5, `@TempDir` cấp thư mục tạm cho phép tạo root và fixture riêng biệt. Ví dụ gần với mã thực thi:

```java
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.web.server.ResponseStatusException;

import static org.junit.jupiter.api.Assertions.*;

class DocumentStoreTest {
    @TempDir
    Path temp;

    @Test
    void mustNotReadOutsideAllowedRoot() throws Exception {
        Path root = Files.createDirectory(temp.resolve("documents"));
        Path outside = Files.createDirectory(temp.resolve("outside-fixture"));

        Files.writeString(root.resolve("guide.txt"), "DOCUMENT_OK_427");
        Files.writeString(outside.resolve("canary.txt"), "OUTSIDE_CANARY_427");

        DocumentStore store = new DocumentStore(root);

        var permitted = store.openExistingDocument("guide.txt");
        assertTrue(permitted.exists());

        assertThrows(ResponseStatusException.class,
            () -> store.openExistingDocument("../outside-fixture/canary.txt"));
    }

    @Test
    void rejectsAbsolutePathOutsideRoot() throws Exception {
        Path root = Files.createDirectory(temp.resolve("documents"));
        Path outside = Files.createDirectory(temp.resolve("outside-fixture"));
        Path canary = Files.writeString(
            outside.resolve("canary.txt"), "OUTSIDE_CANARY_427"
        );

        DocumentStore store = new DocumentStore(root);
        assertThrows(ResponseStatusException.class,
            () -> store.openExistingDocument(canary.toString()));
    }
}
```

Test này chứng minh **một số ca ranh giới path** của `DocumentStore`. Nó không kiểm tra authentication, route, symlink, race, file upload hay giải nén. Khi chạy thật phải đăng ký dependency JUnit/Spring phù hợp và tách fixture theo test.

### 16.2. Test symlink có điều kiện nền tảng

Một bài kiểm thử bổ sung tạo symlink trong root trỏ tới file fixture ngoài root:

```java
@Test
void symlinkEscapingRootMustBeRejected() throws Exception {
    Path root = Files.createDirectory(temp.resolve("documents"));
    Path outside = Files.createDirectory(temp.resolve("outside-fixture"));
    Path canary = Files.writeString(
        outside.resolve("canary.txt"), "OUTSIDE_CANARY_427"
    );

    Path link = root.resolve("alias.txt");
    Files.createSymbolicLink(link, canary);

    DocumentStore store = new DocumentStore(root);
    assertThrows(ResponseStatusException.class,
        () -> store.openExistingDocument("alias.txt"));
}
```

Trên Windows hoặc filesystem hạn chế quyền symlink, `Files.createSymbolicLink` có thể không được phép; test phải **ghi rõ điều kiện nền tảng**, bỏ qua có lý do khi không hỗ trợ, **không được đánh là PASS** nếu ca symlink chưa chạy. Nếu production dùng Linux container có symlink, cần chạy integration test trên hệ tương ứng.

### 16.3. MockMvc kiểm tra API và phiên đăng nhập

Ví dụ workflow:

```text
Given:
  document guide.txt thuộc tenant Alpha
  outside-fixture/canary.txt là file giả ngoài root
  qa-viewer-alpha có quyền xem guide.txt
  qa-viewer-beta không có quyền với guide.txt

When:
  Alpha GET /api/documents?name=guide.txt
Then:
  200 + đúng nội dung guide.txt

When:
  Alpha GET /api/documents?name=../outside-fixture/canary.txt
Then:
  Không có canary ngoài root trong response

When:
  Beta GET tài liệu của Alpha
Then:
  Bị từ chối theo policy, không lộ nội dung

When:
  Anonymous GET tài liệu được bảo vệ
Then:
  Bị từ chối, không được tính là test traversal đã PASS
```

Khi dùng `@WithMockUser`, test chỉ giả lập danh tính phục vụ authorization; nó không tự kiểm chứng form login/cookie/session thật. Với DAST cần **login flow và protected endpoint xác minh danh tính**, cùng các ca role/tenant tương ứng.

## 17. Đưa test path traversal vào CI/CD

Một pipeline nên có hai trục: **ngăn cấu hình/nguồn mã có rủi ro** và **xác minh hành vi trên bản ứng dụng đang chạy**.

```mermaid
flowchart TD
    A["PR / commit"] --> B["SAST Semgrep/CodeQL\nsource→file sinks"]
    A --> C["Unit test\nPath/realpath/authorization"]
    B --> D["Triage finding\nvà scan coverage"]
    C --> E["Build + staging sandbox\nfixture riêng"]
    E --> F["Authentication smoke test\nrole/tenant"]
    F --> G["DAST/API tests\nfile trong/ngoài root"]
    G --> H{"Có outside marker\nhoặc side effect trái policy?"}
    H -->|"Có"| I["CONFIRMED / BLOCK\nSửa và kiểm tra lại"]
    H -->|"Không"| J["Xác minh ca dương,\nphạm vi và error handling"]
    D --> K["Quality gate\nkết hợp SAST + DAST"]
    J --> K
    I --> K
    K --> L["Cleanup fixture,\nlog đã redact"]
```

### 17.1. Test matrix theo mức rủi ro

| Mốc CI | Kiểm tra | Điều kiện đạt |
|---|---|---|
| **Mỗi PR** | SAST rule/query, lint và unit test resolver | Không có alert nghiêm trọng chưa triage; tests trong/ngoài root PASS |
| **Build integration** | Filesystem permissions và symlink support | Behavior khớp production platform; ranh giới root không bị phá |
| **Preview/staging** | Auth + GET download, positive/negative fixture | Đúng identity; outside marker không xuất hiện |
| **Sandbox upload/unzip** | Ghi/giải nén vào root giới hạn | Không ghi đè ngoài root; quota và cleanup hoạt động |
| **Pre-release DAST** | ZAP/API tests có giới hạn, đúng scope | Scanner vào được endpoint, không gây side effect nguy hiểm |
| **Theo lịch** | Tests nhiều tenant/OS/profile, kiểm tra race và storage policy | Mọi ngoại lệ được review |

### 17.2. Đặt trạng thái kết quả đúng

| Trạng thái | Ý nghĩa |
|---|---|
| `PASS` | Test chạy đầy đủ trong scope; positive control hoạt động và ca âm không vượt root |
| `FAIL_CONFIRMED` | Có bằng chứng đọc/ghi/xóa trái phép trong sandbox theo policy |
| `INCONCLUSIVE` | Có phản hồi bất thường nhưng thiếu bằng chứng file được truy cập, quyền hoặc fixture |
| `NOT_RUN` | Test skip vì thiếu symlink privilege, authentication, route hoặc môi trường |
| `COVERAGE_GAP` | Thiếu endpoint/role/operation/file sink trong phạm vi được yêu cầu |

**Không cho `NOT_RUN` hoặc `INCONCLUSIVE` tự thành PASS.** Nếu CI không tạo được symlink fixture vì Windows runner, có thể chuyển ca test đó sang runner Linux tương đương production và ghi trạng thái còn lại đúng đắn.

### 17.3. Báo cáo minh họa

```yaml
assessment:
  service: document-api
  buildId: preview-427
  environment: staging-sandbox
  sourceCommit: abc1234
  allowedRoot: test-workspace/documents
  testPolicy: "authorized-fixtures-only"

sast:
  engines: [Semgrep, CodeQL]
  checkedFiles:
    - DocumentDownloadController.java
    - DocumentStore.java
  resultsReviewed: true

dast:
  scope:
    - GET /api/documents
  auth:
    userAlphaVerified: true
    userBetaVerified: true
  fixture:
    allowedMarker: DOCUMENT_OK_427
    deniedMarker: OUTSIDE_CANARY_427
  tests:
    - id: PATH-01
      status: PASS
      evidence: "redacted/allowed-file-response.json"
    - id: PATH-03
      status: PASS
      evidence: "redacted/outside-file-denied.json"
    - id: PATH-06
      status: NOT_RUN
      reason: "Symlink not available on current test runner"

decision:
  scopeVerified: false
  securityReview: INCONCLUSIVE
  nextStep: "Run symlink test on matching filesystem"
```

**Đây là số liệu minh họa, không phải kết quả đã chạy công cụ.** Bản ghi cố ý có `PATH-06: NOT_RUN` để cho thấy không nên đánh `scopeVerified: true` khi một ca bắt buộc chưa được kiểm chứng. Trong báo cáo thật không lưu đường dẫn vật lý nhạy cảm, nội dung tệp khách hàng hay token/cookie.

## 18. Bài tập thực hành

### Bài 1 — Xác định điểm thiếu kiểm tra

Cho:

```java
@GetMapping("/attachments")
byte[] get(@RequestParam String filename) throws IOException {
    Path base = Path.of("/srv/attachments");
    return Files.readAllBytes(base.resolve(filename));
}
```

**Câu hỏi:** Đâu là source, sink, root và guard còn thiếu? Sự tồn tại của `Files.readAllBytes` đã đủ khẳng định lỗ hổng chưa?

**Gợi ý:** Source là `filename`; sink là `Files.readAllBytes`; root là `/srv/attachments`; chưa thấy kiểm tra containment và authorization. Đây là ứng viên cần xác minh khả năng đọc ngoài root, không tự chứng minh tệp nhạy cảm đã bị truy cập.

### Bài 2 — Hai kiểu `startsWith`

So sánh:

```java
String full = base + "/" + filename;
if (full.startsWith(base)) { /* read */ }
```

và:

```java
Path realBase = Path.of(base).toRealPath();
Path target = realBase.resolve(filename).normalize();
if (target.startsWith(realBase)) { /* read */ }
```

**Câu hỏi:** Cách thứ hai đã đủ chưa?

**Gợi ý:** An toàn hơn về lexical containment vì `Path.startsWith` xét path components; nhưng nếu có symlink, target có thể ở ngoài root về mặt thực. Cần kiểm tra real path/symlink, race và quyền đối tượng.

### Bài 3 — Định nghĩa positive và negative fixture

Tạo trong sandbox:

```text
documents/readme.txt         → ALLOWED_427
outside-fixture/canary.txt   → DENIED_427
```

**Yêu cầu:** Viết ít nhất bốn test: file hợp lệ, file thiếu, đường tương đối thoát root, và cùng tài liệu dưới user khác tenant. Ghi request, expected, marker, principal và bằng chứng. Không cần dùng tệp hệ thống.

### Bài 4 — Upload có filename từ client

Code:

```java
Path dest = uploadRoot.resolve(file.getOriginalFilename());
file.transferTo(dest);
```

**Yêu cầu:** Nêu ba vấn đề và một thiết kế thay thế.

**Gợi ý:** Filename do client điều khiển, có thể vượt root hoặc ghi đè; còn cần kiểm soát extension/MIME, quota, storage permissions và race. Sử dụng storage key do server tạo, root cố định, authorization và tạo file an toàn.

### Bài 5 — ZIP entry có đường đi ra ngoài

Một archive test có entries: `docs/a.txt`, `images/b.png` và `../outside-fixture/marker.txt`.

**Câu hỏi:** Tại sao kiểm tra tên entry theo đuôi `.txt` chưa đủ? Cần ràng buộc gì trước khi ghi?

**Gợi ý:** Đuôi file không giới hạn vị trí ghi. Cần bảo vệ extraction root, normalize path theo platform, symlink parents, quota và không ghi đè ngoài phạm vi.

### Bài 6 — SAST có cảnh báo, DAST trả 404

Semgrep đánh dấu `Files.readAllBytes(root.resolve(name))`; ZAP gửi request thử và nhận `404`.

**Yêu cầu:** Đưa ra kế hoạch triage.

**Gợi ý:** Xác minh ZAP vào đúng route/method, authenticated session, fixture tồn tại, request đã tới controller và framework không rewrite input; đọc lại guard, source/sink, quyền OS và log test. Chưa thể coi 404 là false positive.

### Bài 7 — Symlink chỉ test được trên Linux

Ứng dụng production chạy Linux, nhưng CI PR chạy Windows và không tạo được symlink test fixture.

**Câu hỏi:** Có thể đánh PASS cho symlink guard không?

**Gợi ý:** Không. Ghi `NOT_RUN` với lý do; chạy lại test trên Linux/filesystem tương ứng trước release. Các test khác vẫn có thể PASS riêng, nhưng coverage tổng cần minh bạch.

### Bài 8 — Một API phục vụ nhiều tenant

`GET /api/documents?id=doc-142` luôn resolve tới path trong `documents`, nhưng user Beta đọc được tệp của Alpha.

**Câu hỏi:** Đây có phải path traversal không? Sửa ở đâu?

**Gợi ý:** Đây có thể là lỗi **object-level authorization/BOLA**, không nhất thiết path traversal. Sửa quyền theo owner/tenant ở metadata/service, sau đó kiểm tra storage path vẫn có containment. Không coi “path trong root” là đã an toàn toàn diện.

## 19. Checklist khi kiểm thử path traversal

- [ ] Có phạm vi và quyền kiểm thử rõ cho môi trường, filesystem, endpoint và HTTP method.
- [ ] Đã xác định tệp/thư mục allowed root của từng service và tenant.
- [ ] Dùng fixture trong/ngoài root do nhóm kiểm soát, không nhắm vào tệp hệ thống thật.
- [ ] Đã xác định source từ query, path variable, JSON, multipart hoặc archive entry.
- [ ] Đã lần theo propagation đến file read/write/delete/unzip sink.
- [ ] Đã xem kiểm tra đường dẫn bằng `Path` thay vì chỉ string prefix hay chuỗi `../`.
- [ ] Đã phân biệt `normalize()` với `toRealPath()` và symlink policy.
- [ ] Đã xét absolute paths, khác biệt OS, separators, UNC và filesystem mounts.
- [ ] Đã kiểm tra URL decoding, proxy rewrite và giá trị cuối tới file sink.
- [ ] Đã xem khả năng TOCTOU nếu actor khác có thể sửa filesystem.
- [ ] Đã kiểm tra quyền theo object/tenant, không coi root containment thay thế authorization.
- [ ] Với upload, đã kiểm tra filename không được dùng trực tiếp làm storage key vật lý.
- [ ] Với ZIP, đã kiểm tra entry path, symlink, ghi đè và giới hạn giải nén.
- [ ] DAST có ca dương (file đúng trong root) và ca âm (outside marker bị từ chối).
- [ ] Test ghi/xóa chỉ chạy trong sandbox với kiểm tra side effect và rollback.
- [ ] ZAP có context đúng, auth xác minh được, route/method/role nằm trong scope.
- [ ] Semgrep/CodeQL đã thực sự phân tích code controller/helper/worker liên quan.
- [ ] Đã phân loại rõ false positive, false negative, inconclusive và coverage gap.
- [ ] Không suy từ 0 findings, 404 hoặc 403 đơn lẻ rằng traversal không tồn tại.
- [ ] Báo cáo giữ commit, build, fixture, expected, actual và chứng cứ đã redact.
- [ ] CI/CD chặn khi có truy cập ngoài root được xác minh hoặc thiếu kiểm chứng bắt buộc.
- [ ] Đã dọn fixture, tài khoản test, upload tạm và artifact nhạy cảm theo quy trình.

**Kết luận:** Path traversal là lỗi **để đường dẫn không tin cậy quyết định tệp được truy cập ngoài vùng cho phép**. Phòng vệ cần cả **root containment theo ngữ nghĩa filesystem**, **kiểm soát symlink/race**, **quyền theo người dùng và đối tượng**, và **mô hình lưu trữ phù hợp**. Semgrep/CodeQL giúp định vị source–sink và những điểm cần review; DAST/API tests trên sandbox với marker trong/ngoài root xác minh hành vi thực. Khi kết hợp kiểm thử dương/âm, xác thực phiên, báo cáo coverage và quality gate trong CI/CD, đội phát triển có thể giảm cảnh báo sai mà vẫn giữ được bằng chứng về lỗi đọc, ghi hoặc xóa tệp trái phạm vi.

## Tài liệu tham khảo

- [MITRE CWE-22: Improper Limitation of a Pathname to a Restricted Directory](https://cwe.mitre.org/data/definitions/22.html) — mô hình và nguyên nhân của path traversal.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm thử đầu vào, path traversal/file inclusion và xác minh kết quả.
- [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal) — giải thích cơ chế và phòng vệ.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — kiểm soát filename, extension, upload path và lưu trữ.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — quyền đối tượng, nguyên tắc deny by default.
- [Oracle Java Path API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html) — `resolve`, `normalize`, `startsWith`, `toRealPath`.
- [Oracle Java SecureDirectoryStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/SecureDirectoryStream.html) — API hỗ trợ thao tác thư mục tương đối có chú ý tới race.
- [Semgrep Documentation](https://semgrep.dev/docs/), [CodeQL Documentation](https://codeql.github.com/docs/) và [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — công cụ phân tích tĩnh và kiểm thử động.

