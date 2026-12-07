# Phát hiện truy cập tệp, đường dẫn và xử lý tệp nén không an toàn

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Chỉ ra các **nguồn đường dẫn không đáng tin cậy** trong ứng dụng Java/Spring và những API đọc, ghi, xóa, di chuyển tệp có thể trở thành điểm nhạy cảm.
- Nhận biết **path traversal**, truy cập tệp ngoài phạm vi, lỗi phân quyền đối tượng, **Zip Slip**, tệp nén gây cạn tài nguyên và rủi ro liên quan symbolic link.
- Phân biệt kiểm tra chuỗi đường dẫn với kiểm tra dựa trên thành phần của **java.nio.file.Path**, đồng thời giải thích giới hạn của normalize, startsWith và toRealPath.
- Đọc, viết và đánh giá quy tắc SAST ở mức cú pháp cho Java/Spring bằng Semgrep; biết khi nào cần phân tích luồng dữ liệu bằng Semgrep taint, CodeQL hoặc kiểm thử động.
- Thiết kế ví dụ kiểm thử dương/âm, xác minh cảnh báo sai và đưa kiểm tra tệp, thư mục, giải nén vào CI/CD có phạm vi.

## 1. Vì sao thao tác tệp là bề mặt tấn công?

Một ứng dụng Spring Boot có thể cho tải xuống hóa đơn, tải lên ảnh đại diện, giải nén tài liệu, xuất báo cáo hoặc nhập dữ liệu từ thư mục chia sẻ. Hầu hết các chức năng này biến dữ liệu từ HTTP request, biểu mẫu hoặc file archive thành **đường dẫn trên hệ thống tệp**.

Mối nguy xuất hiện khi giá trị do bên ngoài kiểm soát tham gia quyết định vị trí mà chương trình đọc hoặc ghi, chẳng hạn:

- Người dùng gửi tên tệp, ID tài liệu, tên thư mục hoặc đường dẫn tương đối.
- Multipart upload mang theo tên tệp gốc từ phía client.
- ZIP/TAR chứa tên entry như một phần metadata của kho lưu trữ.
- API nhận đường dẫn từ message queue, CSV nhập liệu hoặc cấu hình có thể bị sửa.
- Mã tự ghép chuỗi tên tệp với một thư mục được cho là an toàn.

Trong module **DEVSECOPS_SAST_DAST**, đây là ví dụ điển hình để phối hợp:

1. **SAST** (Semgrep, CodeQL) xác định đường đi từ dữ liệu không tin cậy đến thao tác tệp, tìm mẫu truy cập hoặc giải nén thiếu giới hạn.
2. **Review mã và kiểm thử đơn vị** xác minh việc chuẩn hóa đường dẫn, kiểm tra root, phân quyền, xử lý symbolic link, giới hạn dung lượng và lỗi.
3. **DAST** (ví dụ OWASP ZAP) quan sát phản hồi HTTP của chức năng upload/download ở môi trường được phép. DAST không nhìn thấy tất cả đường mã và không tự xác minh toàn bộ đường xử lý ZIP.

### 1.1. Sơ đồ đường dữ liệu cần kiểm tra

~~~mermaid
flowchart LR
    A[HTTP request / Multipart / ZIP entry] --> B[Controller Spring]
    B --> C[Service xử lý tên hoặc ID]
    C --> D{Kiểm tra quyền và ranh giới?}
    D --> E[Files / FileInputStream / Zip extraction]
    E --> F[(Thư mục lưu trữ và dữ liệu)]
~~~

Sơ đồ này giúp chỉ ra **source** (nguồn dữ liệu), các bước biến đổi, **sink** (thao tác nhạy cảm) và vị trí đáng lẽ cần kiểm soát. Một lời gọi Files.readAllBytes không tự nó là lỗ hổng; nguy cơ phụ thuộc dữ liệu đi tới đối số Path, quyền tiến trình, bố cục thư mục và kiểm tra ở các lớp khác.

## 2. Các nguồn và đích cần rà soát trong Java/Spring

| Nhóm | API hoặc cấu trúc thường gặp | Cần đặt câu hỏi |
|---|---|---|
| Input HTTP | @RequestParam, @PathVariable, HttpServletRequest.getParameter | Người dùng có thể quyết định tên tệp hoặc đường dẫn không? |
| Upload | MultipartFile.getOriginalFilename, Part.getSubmittedFileName | Tên do client cung cấp có được dùng trực tiếp làm đường dẫn đích không? |
| Tệp nén | ZipEntry.getName, TarArchiveEntry.getName | Entry có thể chứa đường dẫn tuyệt đối hoặc phần tử .. không? |
| Tạo Path | Path.of, Paths.get, Path.resolve, new File | Có ghép giá trị không tin cậy vào đường dẫn hệ thống không? |
| Đọc/ghi | Files.readAllBytes, newInputStream, newOutputStream, copy, move, write | Đường dẫn có được kiểm tra và người dùng có quyền với tài nguyên không? |
| Xóa/duyệt | Files.delete, deleteIfExists, walk, list, walkFileTree | Có thể xóa hoặc duyệt ngoài thư mục dự định không? |
| Tài nguyên Spring | FileSystemResource, UrlResource với URI file: | Có thể tạo resource từ đường dẫn do client chỉ định không? |
| Giải nén | ZipInputStream, ZipFile, thư viện archive bên thứ ba | Có phòng Zip Slip, ghi đè, symlink, giới hạn số entry và byte giải nén không? |

**Cần phân biệt hai điều:** *Kiểm soát vị trí tệp* trả lời “đường dẫn này có nằm trong vùng cho phép không?”, còn *phân quyền* trả lời “người dùng này có được đọc/sửa tài liệu đó không?”. Một file nằm đúng thư mục ứng dụng vẫn có thể thuộc tài khoản khác. Sửa path traversal chưa đồng nghĩa đã sửa lỗi phân quyền.

## 3. Path traversal qua chức năng tải xuống

### 3.1. Ví dụ dễ mắc lỗi

Ứng dụng có endpoint trả tệp theo tên do client gửi:

~~~java
@RestController
class DownloadController {
    private final Path storageRoot = Path.of("/srv/app/documents");

    @GetMapping("/api/files")
    public byte[] download(@RequestParam String name) throws IOException {
        return Files.readAllBytes(storageRoot.resolve(name));
    }
}
~~~

Nếu name nhận giá trị bình thường như invoice-001.pdf, ứng dụng đọc một tệp trong thư mục. Nhưng với đường dẫn có các thành phần .., Path.resolve có thể tạo đường dẫn trỏ ra ngoài thư mục gốc:

~~~text
root:       /srv/app/documents
input:      ../../config/application.yml
combined:   /srv/app/documents/../../config/application.yml
normalized: /srv/config/application.yml
~~~

Đường dẫn trong ví dụ mang tính minh họa; kết quả thực tế phụ thuộc cấu trúc thư mục của hệ điều hành. Nếu tiến trình Java có quyền đọc đích, endpoint có thể tiết lộ tệp không dành cho người dùng. **Path traversal** là khả năng điều khiển các thành phần đường dẫn vượt khỏi vùng được phép; việc tệp cụ thể tồn tại hay đọc được phải được xác minh riêng.

Các biến thể thường gặp:

- Đường dẫn chứa ../ hoặc các đoạn lồng nhau như dir/../../secret.
- Đường dẫn tuyệt đối như /etc/hosts hoặc dạng ổ đĩa của Windows.
- Dấu phân cách khác nhau trên Windows và Unix; dấu gạch chéo ngược thường được hệ Windows hiểu như phân cách.
- Giá trị được URL-decode ở tầng framework, proxy hoặc ứng dụng, có thể làm lộ thành phần .. sau giải mã.
- Tên đã qua nhiều tầng encode/decode, normalize hoặc nối chuỗi làm kết quả kiểm tra khác kết quả sử dụng.

Không dùng một blacklist chỉ tìm chuỗi ../ để kết luận đã phòng được traversal. Mục tiêu là kiểm soát **đường dẫn cuối cùng mà API tệp thực sự dùng** và giữ nó trong vùng cho phép.

### 3.2. Vì sao kiểm tra tiền tố bằng chuỗi là sai?

Mẫu kiểm tra sau dễ tạo lỗ hổng:

~~~java
String path = storageRoot.resolve(name).normalize().toString();
if (!path.startsWith(storageRoot.toString())) {
    throw new SecurityException("Outside storage");
}
~~~

Nếu root là /srv/app/docs, chuỗi /srv/app/docs-backup/secret vẫn bắt đầu bằng /srv/app/docs. So sánh chuỗi không tôn trọng ranh giới từng thành phần thư mục.

Với Java NIO, sau khi xác định một base Path tuyệt đối đáng tin cậy và đã chuẩn hóa, **Path.startsWith(Path)** so sánh thành phần đường dẫn thay vì tiền tố ký tự. Tuy vậy, đây vẫn là phép kiểm tra **cú pháp**; nó chưa tự xử lý symbolic link hay tình huống đường dẫn bị thay đổi sau khi kiểm tra.

### 3.3. Mẫu đọc tệp được giới hạn bằng Path

Ví dụ sau giả định thư mục lưu trữ được cấu hình bởi bên tin cậy, đã tồn tại và không cho tác nhân không tin cậy tự sửa cấu trúc của nó:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

public final class DocumentStore {
    private final Path root;

    public DocumentStore(Path configuredRoot) throws IOException {
        this.root = configuredRoot.toRealPath();
    }

    public InputStream openDocument(String requestedName) throws IOException {
        if (requestedName == null || requestedName.isBlank()) {
            throw new IllegalArgumentException("Missing document name");
        }

        Path relative = Path.of(requestedName);
        if (relative.isAbsolute()) {
            throw new SecurityException("Absolute paths are forbidden");
        }

        Path candidate = root.resolve(relative).normalize();
        if (candidate.equals(root) || !candidate.startsWith(root)) {
            throw new SecurityException("Path escapes document root");
        }

        // Xử lý cả những đoạn đường dẫn trỏ qua symbolic link hiện có.
        Path resolved = candidate.toRealPath();
        if (!resolved.startsWith(root) || !Files.isRegularFile(resolved)) {
            throw new SecurityException("Not an allowed regular file");
        }
        return Files.newInputStream(resolved);
    }
}
~~~

Ý nghĩa từng tầng:

1. **root.toRealPath():** lấy đường dẫn thực của thư mục tin cậy đã tồn tại.
2. **Path.of + isAbsolute:** từ chối đầu vào tuyệt đối theo quy tắc của hệ điều hành hiện hành.
3. **resolve + normalize:** xử lý các thành phần . và .. ở mức cú pháp.
4. **candidate.startsWith(root):** kiểm tra theo ranh giới thành phần đường dẫn.
5. **candidate.toRealPath():** phân giải đường dẫn thực khi tệp tồn tại, kể cả symbolic link.
6. **resolved.startsWith(root):** ngăn truy cập đích cuối nằm ngoài root.
7. **isRegularFile:** tránh coi thư mục hay kiểu tệp khác là tài liệu bình thường.

**Giới hạn quan trọng:** Đây là ví dụ học thuật cho việc đọc trong thư mục được ứng dụng quản lý, **không phải hàm an toàn tuyệt đối cho thư mục mà kẻ tấn công có thể thay đổi đồng thời**. Một tác nhân có quyền sửa cây thư mục vẫn có thể thay đổi symbolic link giữa lần kiểm tra và lần mở (race/TOCTOU). Ở môi trường có đối tượng cùng ghi thư mục, hãy cô lập quyền ghi, dùng cấu trúc lưu trữ private, hoặc cân nhắc API thao tác tương đối qua handle như SecureDirectoryStream khi hệ điều hành/provider hỗ trợ.

Ngay cả khi đường dẫn hợp lệ, service/controller vẫn phải kiểm tra **quyền của user đối với tài liệu**. Tránh đưa nguyên tên tệp nội bộ hoặc thông báo lỗi chứa đường dẫn tuyệt đối vào HTTP response.

### 3.4. Thiết kế tốt hơn: dùng ID tài nguyên thay cho đường dẫn

Với tài liệu do ứng dụng quản lý, một API như GET /api/documents/{id} thường dễ kiểm soát hơn GET /api/files?path=...:

~~~text
User + documentId
      -> kiểm tra quyền sở hữu trong database
      -> tra storageKey do server cấp (UUID hoặc object key nội bộ)
      -> mở tệp trong vùng lưu trữ riêng
      -> trả dữ liệu với Content-Type và Content-Disposition phù hợp
~~~

Không để client chọn trực tiếp thư mục hoặc storageKey. Sử dụng ID chỉ cải thiện việc kiểm soát đường dẫn; **không thay thế kiểm tra quyền** và không loại trừ rủi ro symbolic link/ghi đè trong thư mục lưu trữ.

## 4. Multipart upload: tên tệp gốc không đáng tin cậy

### 4.1. Ví dụ lưu file dễ bị lợi dụng

~~~java
@PostMapping("/api/attachments")
public void upload(@RequestParam("file") MultipartFile file)
        throws IOException {
    Path destination = uploadRoot.resolve(file.getOriginalFilename());
    Files.copy(file.getInputStream(), destination);
}
~~~

**MultipartFile.getOriginalFilename()** là metadata do client cung cấp và có thể rỗng, null hoặc chứa thành phần đường dẫn. Nếu dùng trực tiếp, việc ghi tệp có thể vượt khỏi thư mục được phép hoặc trùng tên tệp có sẵn. Ngoài đường dẫn, còn cần kiểm soát nội dung tệp, dung lượng, định dạng, quyền truy cập và cách phục vụ lại tệp.

### 4.2. Quy trình lưu file theo tên do server tạo

Một phương án đơn giản hơn cho file do ứng dụng quản lý là:

1. Kiểm tra user có quyền upload vào đối tượng nghiệp vụ hay không.
2. Áp giới hạn kích thước tại Spring multipart/proxy và tại luồng xử lý; không chỉ tin vào Content-Length.
3. Kiểm tra extension, media type và nội dung theo chính sách. **Content-Type do client khai báo không phải bằng chứng đáng tin cậy** về loại file.
4. Sinh storageKey mới do server kiểm soát, ví dụ UUID; lưu tên gốc **chỉ làm dữ liệu hiển thị đã xử lý**.
5. Ghi vào thư mục private, tránh ghi đè file đã tồn tại và không cấp quyền thực thi.
6. Ghi metadata kèm owner/tenant; khi tải về vẫn thực hiện kiểm tra phân quyền.

Ví dụ phần lưu tệp, giả định uploadRoot đã được tạo và chỉ ứng dụng có quyền ghi:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;
import org.springframework.web.multipart.MultipartFile;

public String save(MultipartFile file, Path uploadRoot) throws IOException {
    long maxBytes = 10L * 1024 * 1024;
    if (file.isEmpty() || file.getSize() > maxBytes) {
        throw new IllegalArgumentException("Unsupported upload size");
    }

    String storageKey = UUID.randomUUID().toString();
    Path destination = uploadRoot.resolve(storageKey);
    try (InputStream input = file.getInputStream()) {
        // Mặc định Files.copy(InputStream, Path) không ghi đè đích đã có.
        Files.copy(input, destination);
    }
    return storageKey; // Không trả đường dẫn vật lý cho client.
}
~~~

Đây là đoạn minh họa về **cách tạo đường dẫn đích**, chưa phải dịch vụ upload hoàn chỉnh. Trong thực tế cần thực thi giới hạn byte ngay khi đọc stream, cấu hình multipart limit, xử lý upload dở dang, ghi metadata nhất quán, kiểm tra nội dung/tệp độc hại và đặt quyền truy cập thư mục. Nếu file có thể là HTML, SVG hoặc nội dung thực thi, tránh phục vụ trực tiếp từ origin có phiên đăng nhập nhạy cảm; cân nhắc tách domain hoặc ép tải xuống.

**Ghi chú về tên hiển thị:** Nên kiểm soát tên khi đặt Content-Disposition, log và UI, để tránh ký tự điều khiển, dữ liệu gây nhầm lẫn hoặc nội dung không đáng tin cậy. Việc thay thế dấu /, dấu gạch chéo ngược và các ký tự đặc biệt trong tên hiển thị không biến tên đó thành đường dẫn lưu trữ an toàn.

## 5. Xử lý tệp nén: Zip Slip

### 5.1. Lỗi phát sinh ở đâu?

Với tệp ZIP, mỗi **ZipEntry** có tên do người tạo kho nén cung cấp. Nếu ứng dụng dùng tên đó trực tiếp để ghép với thư mục đích thì entry có thể chỉ ra vị trí ngoài thư mục giải nén:

~~~java
try (ZipInputStream zin = new ZipInputStream(Files.newInputStream(zipPath))) {
    ZipEntry entry;
    while ((entry = zin.getNextEntry()) != null) {
        Path target = extractionRoot.resolve(entry.getName());
        if (entry.isDirectory()) {
            Files.createDirectories(target);
        } else {
            Files.createDirectories(target.getParent());
            Files.copy(zin, target);
        }
        zin.closeEntry();
    }
}
~~~

Những tên entry như ../config.yml hoặc folder/../../outside.txt có thể vượt ra ngoài extractionRoot. Khi mã gọi Files.copy, tác nhân cung cấp ZIP có thể khiến chương trình ghi tệp không đúng vị trí nếu đường dẫn và quyền phù hợp. Đây là kiểu **Zip Slip / archive path traversal**. Lỗi tương tự có thể xảy ra ở định dạng TAR và các thư viện archive khác.

**Lưu ý:** Một tệp ZIP độc hại không nhất thiết cần entry mang tên rõ ràng bắt đầu bằng ../; nguy cơ còn liên quan đường dẫn tuyệt đối, dấu phân cách khác hệ điều hành, thứ tự tạo thư mục, symbolic link được thư viện khôi phục và xử lý tên trùng.

### 5.2. Những điều bắt buộc kiểm soát

| Điều kiện | Lý do |
|---|---|
| Chỉ giải nén vào thư mục private đã xác định | Giới hạn vùng thao tác và giảm nguy cơ thay đổi đồng thời |
| Từ chối entry tuyệt đối, thành phần .. và tên không hợp lệ | Ngăn chỉ định tệp ngoài vùng đích |
| Chuẩn hóa tên, xác nhận target vẫn nằm dưới extraction root | Giảm nguy cơ vượt thư mục do ghép đường dẫn |
| Kiểm tra tình huống symbolic link/hard link theo thư viện và định dạng | Một số thư viện giữ lại loại entry hoặc quyền truy cập từ archive |
| Không ghi đè file đã tồn tại theo mặc định | Giảm va chạm, ghi đè file hệ thống hoặc thay đổi đầu ra bất ngờ |
| Giới hạn số entry, byte mỗi entry, byte tổng và thời gian xử lý | Giảm nguy cơ tệp nén gây cạn bộ nhớ, ổ đĩa hoặc CPU |
| Kiểm tra file sau giải nén trước khi sử dụng | Archive còn có thể chứa nội dung không an toàn dù đường dẫn hợp lệ |

### 5.3. Ví dụ kiểm soát đường dẫn và dung lượng khi giải nén ZIP

Đoạn Java dưới đây minh họa việc đọc ZIP bằng **ZipInputStream** trong một thư mục private **đã tồn tại và không cho người ngoài ghi**. Thư mục root nên là thư mục riêng cho từng tác vụ; không dùng chung với nơi nhận upload hoặc thư mục ứng dụng đang chạy.

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public final class BoundedZipExtractor {
    private static final int MAX_ENTRIES = 500;
    private static final long MAX_ENTRY_BYTES = 20L * 1024 * 1024;
    private static final long MAX_TOTAL_BYTES = 100L * 1024 * 1024;

    public static void extract(Path archive, Path privateRoot)
            throws IOException {
        Path root = privateRoot.toRealPath();
        int count = 0;
        long total = 0;

        try (ZipInputStream zin =
                 new ZipInputStream(Files.newInputStream(archive))) {
            ZipEntry entry;
            while ((entry = zin.getNextEntry()) != null) {
                if (++count > MAX_ENTRIES) {
                    throw new IOException("Too many archive entries");
                }
                String name = entry.getName();
                if (name == null || name.isBlank() || name.startsWith("/")
                        || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0) {
                    throw new IOException("Invalid archive entry name");
                }

                final Path raw;
                try {
                    raw = Path.of(name);
                } catch (InvalidPathException ex) {
                    throw new IOException("Invalid entry path", ex);
                }
                if (raw.isAbsolute()) {
                    throw new IOException("Absolute entry path");
                }
                for (Path segment : raw) {
                    if (segment.toString().equals("..")) {
                        throw new IOException("Parent traversal in archive");
                    }
                }

                Path relative = raw.normalize();
                Path target = root.resolve(relative).normalize();
                if (relative.toString().isBlank()
                        || target.equals(root) || !target.startsWith(root)) {
                    throw new IOException("Archive entry escapes root");
                }

                if (entry.isDirectory()) {
                    Files.createDirectories(target);
                    if (!target.toRealPath().startsWith(root)) {
                        throw new IOException("Directory escapes root");
                    }
                } else {
                    Files.createDirectories(target.getParent());
                    if (!target.getParent().toRealPath().startsWith(root)) {
                        throw new IOException("Parent escapes root");
                    }

                    // CREATE_NEW từ chối ghi đè file đích đã tồn tại.
                    try (OutputStream out = Files.newOutputStream(
                            target, StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE)) {
                        byte[] buffer = new byte[8192];
                        long entryBytes = 0;
                        int n;
                        while ((n = zin.read(buffer)) != -1) {
                            if (n == 0) continue;
                            if (n > MAX_ENTRY_BYTES - entryBytes
                                    || n > MAX_TOTAL_BYTES - total) {
                                throw new IOException("Archive exceeds limits");
                            }
                            entryBytes += n;
                            total += n;
                            out.write(buffer, 0, n);
                        }
                    }
                }
                zin.closeEntry();
            }
        }
    }
}
~~~

Điểm chính của ví dụ:

- Chính sách cố ý từ chối dấu gạch chéo ngược và dấu hai chấm trong tên entry để giảm nhập nhằng khác hệ điều hành; tổ chức có thể thiết kế chính sách tên khác nhưng phải kiểm tra trên **mọi nền tảng triển khai**.
- Dấu .. được kiểm tra ở từng thành phần **trước khi normalize**. Chỉ kiểm tra chuỗi đầu vào chứa ../ hoặc chỉ normalize không đủ để diễn đạt chính sách một cách rõ ràng.
- **Path.startsWith(Path)** kiểm tra ranh giới thư mục; phương thức này không đồng nghĩa tự bảo vệ trước mọi symbolic link hoặc race condition.
- **CREATE_NEW** giúp tránh ghi đè mục tiêu đã có; nếu tệp trùng tên, lần giải nén thất bại theo chủ đích.
- Giới hạn dung lượng được thực thi trên **byte thực sự giải nén**; không dựa hoàn toàn vào ZipEntry.getSize vì metadata có thể thiếu hoặc không đáng tin.

**Giới hạn còn lại:** Ví dụ được cố tình giới hạn vào ZIP, đường dẫn và byte đầu ra. Nó chưa thực thi timeout/CPU quota, không tự dọn sạch toàn bộ file đã tạo khi exception, không kiểm tra nội dung file hoặc loại bỏ rủi ro khi thư mục đích cho người lạ ghi. Với định dạng và thư viện có hỗ trợ tạo symbolic link/hard link từ archive, phải xử lý loại entry đó riêng. Để dùng production, hãy tạo thư mục cô lập theo tác vụ với quyền phù hợp, dọn dẹp khi lỗi, giới hạn thời gian và tài nguyên ở tầng dịch vụ/container, đồng thời áp chính sách dữ liệu và loại tệp sau giải nén.

### 5.4. Zip bomb và tiêu thụ tài nguyên

Một ZIP có kích thước tải lên nhỏ vẫn có thể bung ra lượng dữ liệu rất lớn. Ngoài số byte, kho nén có thể có hàng chục nghìn entry, tên cực dài hoặc cấu trúc lồng khiến việc xử lý tốn CPU và số lượng tệp.

Các giới hạn nên được áp dụng tại **nhiều tầng**:

1. Reverse proxy và Spring multipart giới hạn dung lượng upload và thời gian request.
2. Job giải nén giới hạn **số entry, byte mỗi entry, byte tổng**, độ sâu đường dẫn và quota ổ đĩa.
3. Tác vụ/container có giới hạn CPU, bộ nhớ và thời gian; kết thúc quá hạn.
4. Không tự động giải nén các kho nén lồng nhiều tầng nếu nghiệp vụ không yêu cầu.
5. Đầu ra chỉ được sử dụng sau khi giải nén hoàn thành và xác minh; khi thất bại, xóa dữ liệu tạm theo quy trình an toàn.

Chỉ dựa trên **tỷ lệ dung lượng nén/giải nén** là chưa đủ; metadata bị thiếu hoặc giả mạo có thể gây sai lệch. Dùng số byte giải nén thực tế như một kiểm soát chính, kết hợp giới hạn tài nguyên.

## 6. Symbolic link, TOCTOU và quyền hệ thống tệp

### 6.1. Vì sao normalize không giải quyết symbolic link?

Giả sử có thư mục /srv/app/documents/public, nhưng public thực tế là symbolic link tới /srv/shared. Khi chương trình chạy:

~~~java
Path candidate = root.resolve("public/report.pdf").normalize();
boolean inside = candidate.startsWith(root);
~~~

inside có thể là true về **cú pháp**, trong khi đường dẫn thực dẫn tới tệp ngoài root. **toRealPath()** giúp quan sát đích thực cho tệp đã tồn tại. Tuy nhiên, nếu người khác có quyền sửa symbolic link sau khi kiểm tra và trước khi mở, vẫn tồn tại rủi ro **time-of-check to time-of-use (TOCTOU)**.

### 6.2. Khi nào cần giải pháp chặt hơn?

| Mô hình lưu trữ | Phương án ưu tiên |
|---|---|
| File chỉ ứng dụng quản lý, không có writer không tin cậy | Root private, Path chuẩn hóa, kiểm tra real path, phân quyền theo ID |
| Upload đồng thời của nhiều người dùng | Storage key do server tạo, không để user chọn path, thư mục private và ghi không đè |
| Giải nén kho không tin cậy | Mỗi job một thư mục private, validate từng entry, áp quota và xóa file khi thất bại |
| Có tiến trình khác được phép thay đổi symlink trong cây thư mục | Thiết kế lại quyền truy cập; cân nhắc thao tác tương đối với directory handle/SecureDirectoryStream nếu hỗ trợ |
| Thư mục dùng chung có quyền ghi rộng | Không xem kiểm tra normalize/startsWith đơn lẻ là bảo vệ đầy đủ; cô lập khu vực lưu trữ |

**LinkOption.NOFOLLOW_LINKS** có ích trong một số phép kiểm tra/operation được Java hỗ trợ, nhưng chỉ thêm tùy chọn này ở một lời gọi không tự bảo vệ toàn bộ đường đi qua các thư mục cha. Một giải pháp cần xét quyền của từng thư mục, khả năng thay đổi song song và giao diện filesystem thực tế.

## 7. Mẫu SAST phát hiện ứng viên rủi ro

### 7.1. Phân biệt nguồn dữ liệu, sink và kiểm soát

Mô hình dữ liệu:

~~~text
SOURCE                         TRANSFORM                  SINK
@RequestParam name         ->  Path.resolve(name)    ->  Files.readAllBytes
MultipartFile.filename     ->  uploadRoot.resolve    ->  Files.copy
ZipEntry.getName()         ->  target Path            ->  Files.newOutputStream
request parameter          ->  service -> helper      ->  Files.delete
~~~

| Vị trí | Ví dụ | Công việc của người phân tích |
|---|---|---|
| Source | @RequestParam, MultipartFile.getOriginalFilename, ZipEntry.getName | Xác định ai kiểm soát giá trị và có thể đi qua những lớp nào |
| Propagation | resolve, Path.of, nối chuỗi, helper, mapping service | Xem công cụ có theo được luồng qua hàm, alias, biến đổi không |
| Sink | đọc, ghi, xóa, di chuyển, giải nén | Xác định thao tác, root và quyền hệ điều hành |
| Guard | Path.startsWith, toRealPath, allowlist ID, phân quyền nghiệp vụ | Kiểm tra guard có đúng chỗ, được thực thi trước sink và đủ chặt không |

Không thể chỉ thấy tên phương thức getOriginalFilename rồi kết luận path traversal; chỉ khi giá trị đó tham gia chọn đường dẫn nhạy cảm và thiếu kiểm soát phù hợp mới có căn cứ đánh giá lỗ hổng.

### 7.2. Rule Semgrep cú pháp để khoanh vùng chỗ giải nén

Ví dụ dưới đây cố ý tìm **mẫu đáng rà soát** khi lấy trực tiếp tên ZIP entry làm đường dẫn đích:

~~~yaml
rules:
  - id: java-archive-entry-direct-path-review
    languages: [java]
    severity: WARNING
    message: >-
      Tên entry của archive đang tham gia tạo đường dẫn.
      Kiểm tra canonical/normalized path, containment,
      symlink, ghi đè và giới hạn giải nén trước khi ghi file.
    pattern-either:
      - pattern: $ROOT.resolve($ENTRY.getName())
      - pattern: new File($ROOT, $ENTRY.getName())
~~~

Rule này không kiểm tra được người viết mã có validate target sau dòng resolve hay không. Vì vậy, **báo trúng cú pháp chưa có nghĩa đã tồn tại Zip Slip**. Rule cũng có thể bỏ sót đoạn mã lưu tên vào biến trung gian:

~~~java
String archiveName = entry.getName();
Path target = root.resolve(archiveName);
~~~

Nếu muốn theo nguồn và đích qua biến trung gian, cần xây mô hình **taint/data flow**, kết hợp các source phù hợp và sink thao tác tệp. Chỉ thêm nhiều biến thể pattern-either không giải quyết được toàn bộ đường truyền dữ liệu.

### 7.3. Rule Semgrep để rà soát filename từ upload

~~~yaml
rules:
  - id: spring-upload-original-name-path-review
    languages: [java]
    severity: WARNING
    message: >-
      Tên tệp do client cung cấp đang được dùng trực tiếp
      trong biểu thức tạo Path; nên dùng storage key do server cấp.
    pattern-either:
      - pattern: $ROOT.resolve($UPLOAD.getOriginalFilename())
      - pattern: Path.of($ROOT, $UPLOAD.getOriginalFilename())
~~~

Đây là rule cú pháp, dễ kiểm thử và hữu ích như một điểm bắt đầu. Nó có thể cảnh báo code đã kiểm tra chặt chẽ ở dòng kế tiếp, và sẽ bỏ sót việc tên gốc được gán vào biến hoặc chuyển qua nhiều service. Trong triage phải xem cả luồng xử lý, không chỉ dòng được đánh dấu.

### 7.4. Khi nào dùng CodeQL hoặc taint rule?

Với **CodeQL Java**, người viết truy vấn có thể mô hình hóa:

- Source: đường dẫn do HTTP/multipart hoặc archive metadata kiểm soát.
- Sink: API tạo/mở/ghi/xóa file hoặc phương thức giải nén có tác dụng phụ.
- Propagation: chuyển giá trị qua method, constructor, helper và một số phép biến đổi được mô hình hỗ trợ.
- Barriers/sanitizers: các kiểm soát có căn cứ; **không được mặc định xem mọi normalize hoặc replace("..", "") là sanitizer an toàn**.

Semgrep cũng có chế độ taint với cấu hình source, sink và propagation phù hợp. Khả năng phân tích **liên hàm, liên file, đối tượng Path, framework Spring và thư viện archive** phụ thuộc engine, rule, phiên bản và cấu hình. Không nên tuyên bố scanner bao phủ các đường đi đó khi chưa có fixture chứng minh.

Đối với CodeQL, cần kiểm tra query suite thực tế được bật và ngôn ngữ/mô hình framework của bản phân tích; tên hay mức cảnh báo của query có thể thay đổi giữa các phiên bản. Với một finding mới, ghi lại truy vấn/rule, source revision và đường dữ liệu mà công cụ cung cấp.

## 8. Phân tích cảnh báo sai và bỏ sót

### 8.1. Ví dụ phân loại

| Phát hiện | Có thể là gì? | Cần xác minh |
|---|---|---|
| Files.readAllBytes(Path.of("/trusted", "fixed.txt")) | Mẫu API đọc file hợp lệ | Không có input không tin cậy, có quyền truy cập |
| root.resolve(name), sau đó normalize + kiểm tra root | Có thể là đoạn mã đã được bảo vệ | Kiểm tra thứ tự và tính đầy đủ, symbolic link, quyền |
| Tên ZIP entry đưa thẳng vào Files.copy | Ứng viên Zip Slip | Có validate thành phần, root, loại entry, policy ghi đè không |
| MultipartFile.getOriginalFilename chỉ để hiển thị | Không nhất thiết là path traversal | Có được encode/loại ký tự không an toàn khi hiển thị/log không |
| Filename đi qua helper rồi tới FileOutputStream | Mẫu tìm kiếm trực tiếp có thể bỏ sót | Taint propagation và theo dõi nhiều lớp |
| Ứng dụng giới hạn byte upload nhưng giải nén không giới hạn | Ứng viên zip bomb/cạn tài nguyên | Đếm byte giải nén, số entry, quota và timeout |
| Path.startsWith(Path) đúng nhưng thư mục cha là symlink | Có thể còn rủi ro thoát root | toRealPath, quyền thay đổi symlink và TOCTOU |
| Endpoint file trả 403 cho một request | Chưa đủ bằng chứng đã bảo vệ mọi file | Kiểm tra role, object ID, biến thể route và môi trường |

Một finding **false positive** chỉ khi đã xác minh không thỏa tiêu chí lỗ hổng/rule cần báo trong bối cảnh cụ thể. Mẫu cú pháp có thể là *true positive đối với việc sử dụng API* nhưng chưa đủ chứng minh *lỗ hổng khai thác được*. Cần ghi rõ rule định nghĩa loại kết quả nào.

### 8.2. Bằng chứng tối thiểu khi triage

Một báo cáo nên có:

- Repo, commit, đường dẫn file/dòng và phiên bản quy tắc/công cụ.
- Source của tên tệp, luồng truyền dữ liệu và sink tệp được chỉ ra.
- Root filesystem, kiểu quyền ứng dụng, điều kiện symlink và môi trường triển khai có liên quan.
- Kiểm soát đã có: allowlist ID, phân quyền, normalize/realpath, private directory, quotas.
- Tác động nếu kiểm soát thất bại: đọc lộ file, ghi ngoài phạm vi, ghi đè, xóa nhầm hoặc cạn tài nguyên.
- Kết quả xác minh, chủ xử lý và lý do chấp nhận/sửa/loại cảnh báo.

Không ghi kèm nội dung tệp bí mật hoặc token lấy từ môi trường thật trong báo cáo. Dùng fixture không nhạy cảm để tái hiện.

## 9. Kiểm thử có phạm vi: từ đơn vị tới DAST

### 9.1. Bộ test đơn vị cần có

Với hàm mở tài liệu và giải nén, nên chuẩn bị những tình huống độc lập:

| Nhóm | Input minh họa | Kỳ vọng |
|---|---|---|
| Đọc tài liệu hợp lệ | report.pdf trong thư mục private | Đọc đúng file khi đủ quyền |
| Traversal | ../outside.txt hoặc nested/../../outside.txt | Từ chối, không đọc file ngoài root |
| Đường dẫn tuyệt đối | /tmp/outside.txt hoặc dạng ổ đĩa phù hợp OS | Từ chối theo chính sách |
| Symbolic link ra ngoài root | documents/link -> nơi khác | Không mở đích ngoài vùng cho phép |
| Sai quyền đối tượng | User B yêu cầu document ID của A | Trả lỗi quyền, không tiết lộ dữ liệu A |
| ZIP hợp lệ | Chỉ entry file/folder dưới root | Giải nén đúng vùng private |
| ZIP có .. hoặc tên tuyệt đối | ../outside.txt, /tmp/outside.txt | Từ chối archive và dọn dữ liệu tạm |
| ZIP trùng entry | Hai entry cùng tên file | Không ghi đè âm thầm |
| ZIP nhiều entry hoặc dữ liệu lớn | Vượt hạn mức đã công bố | Dừng, báo lỗi có kiểm soát, dọn vùng tạm |
| Hệ điều hành khác | Dấu phân cách /, dấu gạch chéo ngược, tiền tố ổ đĩa | Có kết quả nhất quán với chính sách portable |

Các fixture nên được tạo trong thư mục tạm của test, với tệp ngoài root cũng là dữ liệu giả. Không dùng tệp hệ thống hoặc tài liệu thật để kiểm tra hành vi thoát thư mục.

Ví dụ JUnit 5 cho một trường hợp đơn giản:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class DocumentStoreTest {
    @TempDir Path tempDir;

    @Test
    void rejectsParentTraversal() throws Exception {
        Path root = Files.createDirectory(tempDir.resolve("documents"));
        DocumentStore store = new DocumentStore(root);

        assertThrows(SecurityException.class,
                () -> store.openDocument("../outside.txt"));
    }
}
~~~

Test này kiểm tra **hành vi cụ thể** của hàm openDocument, không chứng minh tính an toàn trước mọi tình huống symlink race. Với các trường hợp môi trường đa hệ điều hành, cần kiểm tra trên runner tương ứng khi sản phẩm thật có triển khai trên nhiều OS.

### 9.2. DAST có thể quan sát điều gì?

Với API tải tài liệu, trong môi trường staging được phép và có tài khoản thử nghiệm:

1. Gửi request đọc tài liệu mẫu có quyền và ghi lại trạng thái/bằng chứng.
2. Gửi tên hoặc ID đại diện cho đường dẫn không hợp lệ **chỉ nhằm truy cập fixture an toàn**, xác minh request bị từ chối và không tiết lộ file ngoài root.
3. Thử tài khoản khác đối với tài liệu của user A để phát hiện lỗi phân quyền đối tượng.
4. Đối chiếu log ứng dụng, đường dẫn thực được xử lý và kết quả HTTP; mã 404/403 đơn lẻ không chứng minh phòng vệ toàn diện.
5. Kiểm tra upload/ZIP với bộ fixture nhỏ, có ranh giới dung lượng và cơ chế dọn dữ liệu test; không thử giải nén làm cạn tài nguyên trên môi trường chia sẻ.

OWASP ZAP giúp thu thập request/response và tự động kiểm tra một số hành vi HTTP; **không mặc định có thể phát hiện mọi biến thể Zip Slip, symlink race hay hành vi của worker xử lý archive bất đồng bộ**. Những trường hợp đó cần unit/integration test, review source và quan sát tiến trình xử lý nền.

## 10. Tích hợp vào CI/CD

### 10.1. Quy trình đề xuất

~~~mermaid
flowchart TD
    A[Pull request Java/Spring] --> B[SAST: Semgrep / CodeQL]
    B --> C[Test đơn vị path và ZIP]
    C --> D[Build artifact]
    D --> E[Deploy staging có dữ liệu giả]
    E --> F[Test API / DAST có phạm vi]
    F --> G[Triage finding và lưu bằng chứng]
    G --> H[Quyết định release theo chính sách]
~~~

Ở bước pull request, có thể quét mã Spring controller, service lưu trữ và thư viện xử lý ZIP. Một lần chạy Semgrep minh họa sau khi có file rule đã review:

~~~bash
semgrep scan --config rules/java-file-paths.yml --json src/main/java
~~~

Đây là ví dụ lệnh, không ngụ ý mọi dự án có sẵn đường dẫn rules/java-file-paths.yml. Đối với CodeQL, tạo database cho đúng source revision/build và chạy các security query được phê duyệt cho Java. **Không kết luận không có lỗ hổng chỉ vì command trả exit code thành công**: cần biết rule/query nào đã chạy, mã nào được phân tích và report có thực sự được lưu hay không.

### 10.2. Điều kiện để pipeline có ý nghĩa

| Điều cần lưu | Mục đích |
|---|---|
| Repo, commit SHA, module Java và đường dẫn source | Chứng minh phân tích đúng mã cần triển khai |
| Phiên bản Semgrep/CodeQL, rule/query suite | Tái lập và giải thích khác biệt giữa các lần quét |
| Danh sách source/sink và giới hạn mô hình | Nhận biết nơi có thể bỏ sót wrapper hoặc API |
| Fixture và kết quả test dương/âm | Phát hiện rule bị sửa làm tăng FP/FN |
| Log unit/integration test path/ZIP | Xác minh hành vi thực, không chỉ mẫu cú pháp |
| Môi trường, vai trò, endpoint khi DAST | Gắn finding với hành vi ứng dụng đã được quan sát |
| Chủ sở hữu, mức độ, lý do triage | Xử lý các vấn đề còn tồn đọng có truy vết |

Với rule mới có nhiều cảnh báo nhiễu, có thể triển khai chế độ **report-only** trước, triage trên dữ liệu có nhãn, điều chỉnh rule rồi mới quyết định chặn merge. Không đặt ngoại lệ toàn repo vì một finding; mọi trường hợp suppression phải có lý do, phạm vi và người duyệt.

## 11. Bài thực hành: rà soát chức năng nộp báo cáo

**Bối cảnh:** Ứng dụng Spring có ba endpoint: tải báo cáo theo tên, upload tài liệu và nhận ZIP để xử lý nền. Nhóm sở hữu mã Java và môi trường staging, đã có tài khoản thử nghiệm và quyền kiểm thử.

### Nhiệm vụ A — Đọc mã và tìm nguồn/sink

~~~java
String name = request.getParameter("name");
Path report = reportsRoot.resolve(name);
byte[] bytes = Files.readAllBytes(report);

String uploadName = multipartFile.getOriginalFilename();
Files.copy(multipartFile.getInputStream(), uploadRoot.resolve(uploadName));

String archiveName = zipEntry.getName();
Path out = extractRoot.resolve(archiveName);
Files.copy(zipInputStream, out);
~~~

Hãy tìm **ba source**, những đường biến đổi và **ba sink**. Giải thích những giả định nào phải xác minh trước khi kết luận path traversal hoặc Zip Slip có thể xảy ra.

### Nhiệm vụ B — Đề xuất bản sửa

Đối với download, thử thiết kế API nhận documentId và kiểm tra quyền trước khi tra storageKey. Đối với upload, sinh UUID cho đường dẫn vật lý, tách tên hiển thị và giới hạn kích thước. Đối với ZIP, sử dụng thư mục riêng, kiểm tra từng entry và quota. Cho biết kiểm tra **normalize** khác kiểm tra **toRealPath** như thế nào và khi nào vẫn cần bảo vệ trước TOCTOU.

### Nhiệm vụ C — Viết rule và kiểm thử

Dùng Semgrep tạo ít nhất một rule về filename từ upload hoặc tên ZipEntry dùng trực tiếp trong biểu thức đường dẫn. Chuẩn bị:

- Hai ví dụ **cần phát hiện** (đường dẫn lấy thẳng từ giá trị không tin cậy).
- Hai ví dụ **không cần cảnh báo** theo mục tiêu cú pháp của rule.
- Một ví dụ **đã kiểm tra đúng** nhưng vẫn khớp rule; giải thích vì sao cần triage.
- Một ví dụ **đi qua biến/hàm trung gian** mà rule cú pháp bỏ sót; nêu cách mở rộng sang data flow.

Không tự động gắn CWE hay severity nghiêm trọng cho mọi trận khớp; trình bày rõ **finding ứng viên** và điều kiện xác minh tác động.

### Nhiệm vụ D — Xây ma trận kiểm thử

Lập bảng chứa đường dẫn hợp lệ, traversal, đường dẫn tuyệt đối, symbolic link, tên ZIP gây thoát root, tệp trùng tên và giới hạn giải nén. Với mỗi trường hợp nêu **đầu vào, kết quả mong đợi, tầng kiểm tra (unit/integration/DAST) và bằng chứng cần lưu**.

### Gợi ý đáp án

- Trong cả ba đoạn mã, dữ liệu từ client hoặc metadata archive quyết định đích thao tác file mà chưa thấy kiểm soát ranh giới. Mỗi đoạn là một **ứng viên rủi ro**, nhưng cần biết quyền hệ thống, dữ liệu có thể kiểm soát, kiểm tra ở lớp gọi và luồng thực tế.
- Chỉ thay chuỗi ../ bằng chuỗi rỗng hoặc kiểm tra đường dẫn bằng String.startsWith không bảo đảm containment. Cần dùng Path chuẩn hóa, kiểm tra ranh giới theo thành phần, xét real path, quyền và race.
- Đối với ZIP, kiểm tra destination từng entry **trước khi ghi**; quota phải áp theo byte giải nén thực, không chỉ kích thước ZIP tải lên.
- Rule Semgrep cú pháp giúp khoanh vùng code để review; CodeQL/taint hỗ trợ theo luồng dữ liệu, còn unit/integration/DAST kiểm chứng hành vi. Không một lớp nào thay thế hoàn toàn các lớp khác.

## 12. Checklist khi review file I/O trong Java/Spring

- [ ] Xác định nguồn của mọi tên tệp, đường dẫn và entry archive.
- [ ] Kiểm tra đường dẫn đích cuối ở tầng thực hiện file I/O, không chỉ ở UI/controller.
- [ ] Tránh cho user chọn đường dẫn vật lý; ưu tiên ID và storageKey do server cấp.
- [ ] Dùng Path.startsWith(Path) cho kiểm tra theo thành phần sau normalize; xét toRealPath và symbolic link theo mô hình quyền.
- [ ] Kiểm tra phân quyền người dùng/tenant cho từng tài liệu.
- [ ] Với upload, giới hạn dung lượng, loại file, nơi lưu, xử lý tên hiển thị và quyền thực thi.
- [ ] Với archive, xác minh entry name, thư mục private, chính sách ghi đè, symlink và dữ liệu sau giải nén.
- [ ] Áp giới hạn số entry, byte giải nén, quota đĩa, CPU và thời gian xử lý.
- [ ] Đánh giá trường hợp đồng thời, symbolic link và TOCTOU khi có writer không tin cậy.
- [ ] Viết test dương/âm và kiểm chứng finding SAST bằng ngữ cảnh code thực.
- [ ] Ghi rõ source revision, rule, phạm vi DAST và bằng chứng triage trong CI/CD.

## Tổng kết

Trong Java/Spring, lỗi truy cập tệp thường bắt đầu từ một bước rất nhỏ: đưa tên do client hoặc archive cung cấp vào Path.resolve rồi gọi Files hoặc API lưu trữ. **Path traversal** có thể làm lộ hoặc thay đổi dữ liệu ngoài vùng cho phép; **Zip Slip** có thể ghi file ra ngoài thư mục giải nén; **zip bomb** và các lỗi tài nguyên có thể gây gián đoạn ngay cả khi tên đường dẫn hợp lệ. Cách xử lý cần kết hợp phân quyền, storage key do server kiểm soát, containment theo Path, xét symbolic link/TOCTOU, giới hạn tài nguyên và kiểm thử hành vi. Semgrep và CodeQL giúp phát hiện các đường mã đáng kiểm tra; kết quả có giá trị khi được xác minh bằng test thích hợp và bằng chứng từ môi trường được phép, thay vì xem một trận khớp cú pháp là lỗ hổng đã được chứng minh.
