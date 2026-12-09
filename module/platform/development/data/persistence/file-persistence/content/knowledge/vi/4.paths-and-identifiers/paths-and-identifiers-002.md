# Xác định thư mục gốc lưu trữ độc lập với thư mục làm việc

Một ứng dụng Java có thể được khởi chạy từ IDE, terminal, dịch vụ hệ điều hành, tác vụ định kỳ hoặc một thư mục bất kỳ do người vận hành chọn. Nếu ứng dụng lưu dữ liệu vào đường dẫn tương đối như `data/records.log`, vị trí tệp sẽ phụ thuộc vào thư mục làm việc của tiến trình. Cùng một chương trình vì thế có thể tạo nhiều kho dữ liệu khác nhau chỉ vì được khởi chạy từ những nơi khác nhau.

Để lưu trữ bền vững, ứng dụng cần xác định một **thư mục gốc dữ liệu** (storage root) theo cấu hình ổn định. Mọi đường dẫn dữ liệu, metadata, tệp tạm, manifest và backup nội bộ nên được xây dựng từ gốc này. Thư mục làm việc có thể hữu ích khi đọc tham số hoặc xử lý đầu vào của một lệnh, nhưng không nên vô tình quyết định nơi lưu dữ liệu lâu dài.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, ta dùng `Path` và `Files` để tổ chức dữ liệu trên hệ thống tệp. Việc chọn storage root là bước đầu tiên của thiết kế: nó xác định ranh giới của kho, nơi tạo thư mục con, cách giới hạn đường dẫn và cách tìm lại dữ liệu sau khi ứng dụng khởi động ở một môi trường khác.

## 1. Vì sao không nên dựa vào thư mục làm việc?

Thư mục làm việc (working directory) là thư mục hiện hành mà tiến trình dùng để diễn giải các đường dẫn tương đối. Trong Java, thuộc tính hệ thống `user.dir` thường phản ánh thư mục làm việc lúc khởi chạy. IDE, script triển khai và dịch vụ có thể đặt giá trị này khác nhau.

Ví dụ:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path relativeFile = Path.of("data", "records.log");
Files.createDirectories(relativeFile.getParent());
Files.writeString(relativeFile, "record-1\n");
```

Nếu chương trình được chạy với working directory là `C:/apps/demo`, tệp có thể được tạo ở `C:/apps/demo/data/records.log`. Nếu cùng chương trình được chạy từ `C:/service`, tệp có thể được tạo ở `C:/service/data/records.log`. Cả hai thao tác đều có thể thành công, nhưng dữ liệu bị chia thành hai kho.

Các tình huống dễ gặp:

- Chạy từ IDE dùng thư mục gốc dự án làm working directory, còn chạy JAR từ service dùng thư mục cài đặt.
- Một tác vụ scheduler chạy với working directory mặc định của tài khoản dịch vụ.
- Script triển khai gọi ứng dụng sau khi `cd` sang thư mục khác.
- Người dùng mở terminal tại thư mục khác rồi chạy cùng một lệnh Java.
- Ứng dụng được nâng cấp và thư mục cài đặt thay đổi, khiến đường dẫn tương đối trỏ sang vị trí mới.

Working directory là thuộc tính của cách khởi chạy, không phải danh tính của kho dữ liệu. Nếu muốn dùng đường dẫn tương đối có chủ ý, cần xác định rõ nó tương đối với một vị trí ổn định khác, chẳng hạn thư mục chứa file cấu hình đã chọn.

## 2. Storage root là gì?

Storage root là thư mục gốc mà ứng dụng chọn để quản lý dữ liệu lâu dài. Ví dụ:

```text
application-data/
  records/
  metadata/
  temporary/
  manifests/
  backups/
```

Một số quy tắc thiết kế:

- Chọn root một lần trong giai đoạn khởi động và truyền nó vào các thành phần lưu trữ.
- Xây dựng đường dẫn con bằng `Path.resolve(...)`, tránh nối chuỗi đường dẫn thủ công.
- Không đặt dữ liệu runtime trong thư mục chứa mã nguồn hoặc thư mục tài nguyên đóng gói của JAR.
- Tách dữ liệu người dùng khỏi thư mục cài đặt để nâng cấp hoặc thay thế ứng dụng không xóa nhầm dữ liệu.
- Xác định rõ quyền đọc/ghi và người sở hữu thư mục.
- Ghi log root đã chọn cùng nguồn cấu hình để hỗ trợ chẩn đoán.

Root là điểm neo của cấu trúc lưu trữ. Khi root đã được xác định, các thành phần khác không cần tự suy đoán vị trí dựa trên `user.dir`.

## 3. Chọn root từ cấu hình ổn định

Ứng dụng có thể nhận root từ nhiều nguồn. Một thứ tự ưu tiên thường dễ vận hành là:

1. Tham số dòng lệnh, ví dụ `--data-dir`.
2. System property, ví dụ `-Dapp.data.dir=/srv/myapp/data`.
3. Biến môi trường, ví dụ `APP_DATA_DIR`.
4. Vị trí mặc định theo tài khoản người dùng hoặc cấu hình triển khai.

Thứ tự cụ thể là quyết định của ứng dụng, nhưng phải được ghi rõ và nhất quán. Khi có nhiều nguồn cùng được đặt, nguồn ưu tiên cao hơn thắng; ứng dụng nên ghi log nguồn đã chọn để tránh người vận hành nhầm rằng một biến môi trường đang có hiệu lực trong khi tham số dòng lệnh đã ghi đè nó.

Ví dụ chọn root với Java 17:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class StorageRoot {
    static Path choose(String commandLineValue) throws IOException {
        String configured = firstNonBlank(
                commandLineValue,
                System.getProperty("app.data.dir"),
                System.getenv("APP_DATA_DIR"));

        Path candidate;
        if (configured != null) {
            candidate = Path.of(configured);
            if (!candidate.isAbsolute()) {
                throw new IllegalArgumentException(
                        "app.data.dir phải là đường dẫn tuyệt đối: " + configured);
            }
        } else {
            String userHome = System.getProperty("user.home");
            if (userHome == null || userHome.isBlank()) {
                throw new IllegalStateException("Không xác định được user.home");
            }
            Path home = Path.of(userHome);
            if (!home.isAbsolute()) {
                throw new IllegalStateException("user.home phải là đường dẫn tuyệt đối");
            }
            // Ví dụ fallback đơn giản; ứng dụng desktop nên áp dụng quy ước
            // thư mục dữ liệu riêng của từng hệ điều hành.
            candidate = home.resolve(".example-app").resolve("data");
        }

        return initialize(candidate);
    }

    private static String firstNonBlank(String... values) {
        for (String value : values) {
            if (value != null && !value.isBlank()) {
                return value;
            }
        }
        return null;
    }

    private static Path initialize(Path candidate) throws IOException {
        if (!candidate.isAbsolute()) {
            throw new IllegalArgumentException("Storage root phải là đường dẫn tuyệt đối");
        }
        Path absolute = candidate.normalize();
        Files.createDirectories(absolute);
        if (!Files.isDirectory(absolute)) {
            throw new IOException("Storage root không phải thư mục: " + absolute);
        }
        // Trả về đường dẫn đã phân giải symbolic link tại thời điểm khởi tạo.
        return absolute.toRealPath();
    }
}
```

Ví dụ này yêu cầu Java 11 trở lên vì dùng `Path.of(...)` và `String.isBlank()`. Root được cấu hình tường minh phải là đường dẫn tuyệt đối. Nếu ứng dụng muốn chấp nhận đường dẫn tương đối, cần quy định một base ổn định để giải quyết nó; không nên âm thầm dùng working directory.

`Files.createDirectories(...)` tạo cả những thư mục cha còn thiếu. Nếu một thành phần trên đường dẫn đã tồn tại nhưng không phải thư mục, thao tác có thể thất bại. Sau khi tạo, `toRealPath()` phân giải đường dẫn hiện hữu và symbolic link theo mặc định. Ứng dụng cần quyết định có chấp nhận root là symbolic link hay không; ví dụ trên chấp nhận và lưu lại đường dẫn đã phân giải tại thời điểm khởi động.

## 4. Khi cần đường dẫn tương đối, neo vào file cấu hình

Đôi khi sản phẩm muốn một thư mục dữ liệu nằm cạnh file cấu hình. Khi đó, đường dẫn tương đối phải được giải quyết từ thư mục chứa file cấu hình đã chọn, không phải từ thư mục tiến trình.

```java
import java.nio.file.Path;

static Path resolveRelativeToConfig(String value, Path configFile) {
    Path configured = Path.of(value);
    if (configured.isAbsolute()) {
        return configured.normalize();
    }

    if (!configFile.isAbsolute()) {
        throw new IllegalArgumentException("configFile phải là đường dẫn tuyệt đối");
    }
    Path configDirectory = configFile.normalize().getParent();
    if (configDirectory == null) {
        throw new IllegalArgumentException("File cấu hình không có thư mục cha");
    }
    return configDirectory.resolve(configured).normalize();
}
```

Ví dụ, nếu file cấu hình đã được chọn tại `/etc/example-app/app.properties` và giá trị là `../data`, ứng dụng giải quyết từ `/etc/example-app`, tạo ra `/etc/data`. Cần kiểm tra kết quả có nằm trong vùng được phép hay không; đường dẫn tương đối có thể chứa `..` để đi lên thư mục cha.

Điều quan trọng là bản thân `configFile` cũng phải đến từ một vị trí ổn định. Nếu ứng dụng tìm file cấu hình bằng một đường dẫn tương đối dựa vào working directory, việc neo dữ liệu vào file cấu hình vẫn có thể gián tiếp phụ thuộc cách khởi chạy.

## 5. Vị trí mặc định trên các hệ điều hành

Không có một API Java chuẩn duy nhất tự chọn đúng thư mục dữ liệu người dùng cho mọi hệ điều hành. `user.home` cung cấp thư mục home của tài khoản chạy tiến trình, nhưng quy ước ứng dụng khác nhau theo nền tảng.

| Nền tảng | Vị trí thường dùng cho dữ liệu ứng dụng người dùng |
|---|---|
| Windows | Thư mục dưới `%APPDATA%` cho dữ liệu roaming hoặc `%LOCALAPPDATA%` cho dữ liệu cục bộ |
| macOS | `~/Library/Application Support/<Tên ứng dụng>` |
| Linux/Unix desktop | `$XDG_DATA_HOME/<tên ứng dụng>`, mặc định thường là `~/.local/share/<tên ứng dụng>` |
| Máy chủ hoặc container | Đường dẫn được cấu hình rõ ràng, ví dụ `/var/lib/<ứng dụng>` hoặc volume được mount |

Các ví dụ này là quy ước triển khai, không phải đường dẫn cố định cho mọi môi trường. Một ứng dụng chạy dưới tài khoản dịch vụ có thể có `user.home` khác người dùng đăng nhập. Trong container, thư mục home có thể tạm thời hoặc không được lưu qua lần tạo container tiếp theo. Với dữ liệu cần tồn tại qua triển khai, nên cấu hình volume hoặc storage root bền vững một cách tường minh.

Trên Windows, có thể đọc biến môi trường `APPDATA` hoặc `LOCALAPPDATA`; trên Linux có thể đọc `XDG_DATA_HOME`. Nếu biến tương ứng không có, ứng dụng áp dụng fallback đã công bố. Không nên tự ghép chuỗi `C:\Users\...` hoặc giả định tên ổ đĩa.

## 6. Dùng Path để xây dựng đường dẫn con

Sau khi có root, hãy tạo các đường dẫn con bằng `resolve`:

```java
import java.nio.file.Path;

// Ví dụ trên Windows; root đã được chọn và xác minh là đường dẫn tuyệt đối.
Path root = Path.of("D:/app-data/example");
Path recordsDirectory = root.resolve("records");
Path metadataDirectory = root.resolve("metadata");
Path recordFile = recordsDirectory.resolve("record-42.bin");
Path metadataFile = metadataDirectory.resolve("record-42.properties");
```

`resolve` ghép các thành phần theo quy tắc của provider. Cách này xử lý dấu phân cách phù hợp với hệ điều hành và tránh lỗi khi nối chuỗi bằng `+`. Không nên viết `root.toString() + "/records/" + id` vì dễ tạo đường dẫn sai, đặc biệt khi có dấu phân cách cuối, ký tự đặc biệt hoặc provider khác.

Có thể tạo cấu trúc thư mục khi khởi động:

```java
Files.createDirectories(root.resolve("records"));
Files.createDirectories(root.resolve("metadata"));
Files.createDirectories(root.resolve("temporary"));
Files.createDirectories(root.resolve("backups"));
```

Không cần tạo mọi thư mục nếu ứng dụng không sử dụng chúng; nhưng trách nhiệm tạo thư mục nên nằm trong thành phần quản lý kho, không rải rác trong các lớp nghiệp vụ.

## 7. Kiểm soát đường dẫn con và path traversal

Nếu một phần của đường dẫn đến từ dữ liệu người dùng, không nên ghép trực tiếp giá trị đó vào root. Ví dụ `../../other-app/secrets` có thể làm đường dẫn thoát khỏi thư mục dữ liệu.

Với ID bản ghi chỉ được phép là một thành phần tên, hãy xác thực ID và kiểm tra đường dẫn sau khi resolve:

```java
import java.nio.file.Path;

static Path recordPath(Path storageRoot, String recordId) {
    if (recordId == null || !recordId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IllegalArgumentException("recordId không hợp lệ");
    }

    if (!storageRoot.isAbsolute()) {
        throw new IllegalArgumentException("storageRoot phải là đường dẫn tuyệt đối");
    }
    Path root = storageRoot.normalize();
    Path candidate = root.resolve("records")
            .resolve(recordId + ".bin")
            .normalize();

    if (!candidate.startsWith(root)) {
        throw new SecurityException("Đường dẫn nằm ngoài storage root");
    }
    return candidate;
}
```

`Path.startsWith(Path)` so sánh theo thành phần đường dẫn của provider, phù hợp hơn so sánh chuỗi. Tuy nhiên, kiểm tra này chỉ ngăn thoát root ở mức cú pháp. Nó không ngăn một thư mục con bên trong root là symbolic link trỏ ra bên ngoài.

Nếu tên bản ghi có thể là UUID hoặc ID nội bộ do ứng dụng sinh, hãy dùng dạng đã chuẩn hóa và không nhận đường dẫn tùy ý từ client. Nếu cần hỗ trợ tên do người dùng đặt, lưu tên hiển thị trong metadata nhưng ánh xạ sang tên tệp an toàn do ứng dụng kiểm soát.

## 8. Symbolic link và ranh giới thực của root

`normalize()` loại bỏ thành phần `.` và rút gọn một số cặp `..` theo cú pháp. Nó không truy cập filesystem và không phân giải symbolic link. Ví dụ, `root/records` có thể nằm về mặt cú pháp dưới root nhưng thư mục `records` lại là symbolic link trỏ sang vị trí khác.

Với đường dẫn đã tồn tại, có thể dùng `toRealPath()` để phân giải symbolic link rồi kiểm tra nó vẫn nằm dưới root thực:

```java
import java.io.IOException;
import java.nio.file.Path;

static Path verifyExistingChild(Path realRoot, Path child) throws IOException {
    Path realChild = child.toRealPath();
    if (!realChild.startsWith(realRoot)) {
        throw new SecurityException("Đường dẫn thực nằm ngoài storage root");
    }
    return realChild;
}
```

Hàm này yêu cầu `realRoot` đã được phân giải bằng `toRealPath()` và `child` đã tồn tại. Với tệp chưa tồn tại, có thể tạo thư mục cha trước, phân giải đường dẫn thực của thư mục cha rồi xác minh nó nằm dưới root trước khi tạo tệp. Nếu có tác nhân không tin cậy có thể thay symbolic link đồng thời, kiểm tra rồi mở vẫn có rủi ro TOCTOU; cần hạn chế quyền ghi thư mục hoặc dùng API thao tác tương đối theo thư mục như `SecureDirectoryStream` nếu provider hỗ trợ.

Ứng dụng cũng cần quyết định chính sách đối với root là symbolic link. Chấp nhận root symlink có thể hữu ích khi dữ liệu nằm trên volume hoặc ổ đĩa được mount vào một vị trí ổn định. Nếu không chấp nhận, hãy kiểm tra thuộc tính với `LinkOption.NOFOLLOW_LINKS` và từ chối symbolic link ở vị trí root theo quy tắc của hệ thống triển khai.

## 9. Phân biệt đường dẫn cấu hình với định danh kho

Đường dẫn cho biết nơi tìm kho tại thời điểm hiện tại; nó không phải định danh bền vững của kho. Khi quản trị viên di chuyển thư mục dữ liệu từ ổ đĩa này sang ổ đĩa khác, đường dẫn thay đổi nhưng nội dung logic có thể vẫn là cùng một kho. Ngược lại, một đường dẫn giữ nguyên có thể được xóa rồi tạo một kho hoàn toàn mới.

Nếu ứng dụng cần nhận diện kho qua các lần di chuyển, hãy lưu một `storeId` được sinh và quản lý bởi ứng dụng trong manifest hoặc tệp nhận diện riêng. `storeId` là định danh logic; không dùng `Path`, `fileKey()` hoặc timestamp của thư mục làm ID lâu dài.

Ví dụ manifest:

```json
{
  "formatVersion": 1,
  "storeId": "b63c7a52-7a9d-4d77-9f8d-3f8e9b4d7c10",
  "createdAt": "2026-12-09T02:00:00Z"
}
```

Khi mở kho, ứng dụng kiểm tra định dạng manifest và `storeId`. Nếu manifest thiếu hoặc không hợp lệ, cần có quy trình tạo mới hoặc khôi phục được quy định rõ. Không nên âm thầm khởi tạo một kho mới ở đúng đường dẫn cũ nếu điều đó có thể khiến ứng dụng bỏ qua dữ liệu hiện có.

## 10. Đóng gói StoragePaths để truyền root vào các thành phần

Thay vì để mỗi lớp tự đọc `user.dir`, biến môi trường hoặc system property, hãy tạo một đối tượng cấu hình đường dẫn một lần:

```java
import java.nio.file.Path;

record StoragePaths(Path root) {
    StoragePaths {
        if (!root.isAbsolute()) {
            throw new IllegalArgumentException("root phải là đường dẫn tuyệt đối");
        }
        root = root.normalize();
    }

    Path records() {
        return root.resolve("records");
    }

    Path metadata() {
        return root.resolve("metadata");
    }

    Path temporary() {
        return root.resolve("temporary");
    }

    Path backups() {
        return root.resolve("backups");
    }
}
```

Thành phần khởi động chịu trách nhiệm chọn, tạo và xác minh root; sau đó truyền `StoragePaths` vào repository hoặc store. Những lớp này chỉ dùng đường dẫn đã được cấp và không tự chọn lại root.

```mermaid
flowchart TD
    A[Tham số CLI / system property / environment] --> B[Chọn storage root]
    C[Fallback theo tài khoản hoặc triển khai] --> B
    B --> D[Chuẩn hóa và khởi tạo thư mục]
    D --> E[Xác minh root và quyền truy cập]
    E --> F[StoragePaths]
    F --> G[Repository / File Store]
    G --> H[records, metadata, temporary, backups]
```

Việc truyền cấu hình theo cách này giúp kiểm thử dễ hơn: bài kiểm thử có thể tạo một thư mục tạm riêng và truyền root đó vào store, không cần thay đổi working directory toàn tiến trình.

## 11. Kiểm tra root khi khởi động

Trước khi nhận yêu cầu nghiệp vụ, thành phần khởi động nên xác minh:

1. Root đã được chọn từ nguồn cấu hình có thứ tự ưu tiên rõ ràng.
2. Đường dẫn tuyệt đối được chuẩn hóa theo provider.
3. Thư mục tồn tại hoặc đã được tạo thành công.
4. Đường dẫn là thư mục, không phải một tệp thông thường.
5. Tiến trình có quyền cần thiết để đọc, tạo và ghi dữ liệu.
6. Chính sách symbolic link của root được đáp ứng.
7. Các thư mục con cần thiết đã được tạo.
8. Nếu kho đã tồn tại, manifest hoặc marker nhận diện được đọc và xác minh.

`Files.isWritable(root)` có thể cung cấp một kiểm tra sơ bộ, nhưng kết quả không bảo đảm lần ghi tiếp theo sẽ thành công: quyền có thể thay đổi, filesystem có thể read-only hoặc thiết bị có thể hết dung lượng. Cách kiểm tra thực tế nhất là thực hiện thao tác cần thiết và xử lý `IOException` đúng cách. Không nên tạo một tệp thử rồi xóa nếu thao tác đó có thể gây xung đột hoặc tác động đến dữ liệu đang dùng; nếu cần kiểm tra quyền ghi, hãy dùng một tên tạm duy nhất trong thư mục do ứng dụng quản lý.

Khi root không thể khởi tạo, ứng dụng nên báo lỗi cấu hình rõ ràng và dừng các thao tác cần lưu dữ liệu. Tự động fallback sang một root khác có thể khiến người dùng tưởng rằng dữ liệu cũ đã biến mất hoặc ứng dụng đang ghi vào đúng kho.

## 12. Kiểm thử tính độc lập với working directory

Một bài kiểm thử quan trọng là khởi chạy cùng chương trình từ hai working directory khác nhau nhưng cùng cấu hình một storage root tuyệt đối. Cả hai lần chạy phải truy cập cùng một kho.

Các trường hợp nên kiểm tra:

- Chạy từ thư mục dự án, thư mục cài đặt và một thư mục không liên quan.
- Đặt root bằng tham số dòng lệnh, system property và biến môi trường; xác minh đúng thứ tự ưu tiên.
- Không cấu hình root; xác minh fallback theo tài khoản hoặc môi trường triển khai.
- Cấu hình đường dẫn tương đối; xác minh ứng dụng từ chối hoặc giải quyết theo base đã công bố.
- Root chưa tồn tại; xác minh tạo thư mục và quyền truy cập.
- Root trỏ đến một tệp; xác minh khởi động thất bại với thông báo rõ ràng.
- Root có khoảng trắng, ký tự Unicode hoặc dấu phân cách đặc thù hệ điều hành.
- Thư mục con chứa symbolic link trỏ ra ngoài; xác minh chính sách bảo vệ đường dẫn.
- Tài khoản dịch vụ không có quyền ghi hoặc filesystem ở chế độ chỉ đọc.
- Di chuyển kho sang vị trí mới; xác minh `storeId` và manifest vẫn nhận diện đúng kho.

Trong unit test, có thể truyền `@TempDir` của JUnit vào `StoragePaths` hoặc store. Không cần thay đổi `user.dir` toàn JVM cho từng test vì các test chạy song song có thể ảnh hưởng lẫn nhau và việc thay đổi thuộc tính không mô phỏng đầy đủ cách tiến trình được khởi chạy từ môi trường khác.

## 13. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| Đường dẫn tương đối luôn nằm cạnh JAR | Nó được diễn giải theo working directory của tiến trình |
| `user.dir` là vị trí lưu dữ liệu thích hợp | Đây là ngữ cảnh khởi chạy, có thể thay đổi giữa IDE, service và terminal |
| `toAbsolutePath()` làm đường dẫn độc lập với working directory | Nó chuyển đường dẫn theo working directory hiện tại; không chọn một root ổn định thay ứng dụng |
| `normalize()` giải quyết symbolic link | Nó chỉ chuẩn hóa cú pháp đường dẫn |
| `startsWith(root)` ngăn mọi đường dẫn thoát root | Nó không phát hiện thư mục con là symbolic link trỏ ra ngoài |
| Cùng một đường dẫn luôn là cùng một kho | Đường dẫn có thể được xóa, thay thế hoặc trỏ sang volume khác |
| `user.home` luôn là thư mục dữ liệu bền vững | Tài khoản dịch vụ, container và môi trường triển khai có thể có home khác hoặc tạm thời |
| Tạo root thành công đồng nghĩa luôn ghi được | Quyền và trạng thái filesystem có thể thay đổi sau đó |

## 14. Checklist thiết kế

- [ ] Chọn storage root từ tham số hoặc cấu hình ổn định, có thứ tự ưu tiên được công bố.
- [ ] Yêu cầu đường dẫn tuyệt đối hoặc quy định base ổn định cho đường dẫn tương đối.
- [ ] Không dùng working directory làm root dữ liệu mặc định ngoài một chế độ portable có chủ ý.
- [ ] Dùng `Path.resolve(...)` để xây dựng đường dẫn con.
- [ ] Tạo và xác minh root trong giai đoạn khởi động.
- [ ] Quy định rõ chấp nhận hay từ chối root symbolic link.
- [ ] Xác thực ID bản ghi và kiểm tra đường dẫn con nằm trong root.
- [ ] Xem xét symbolic link bên trong root và rủi ro TOCTOU.
- [ ] Truyền một đối tượng `StoragePaths` vào các thành phần lưu trữ.
- [ ] Tách dữ liệu runtime khỏi thư mục cài đặt và tài nguyên JAR.
- [ ] Lưu `storeId` nếu cần nhận diện kho qua các lần di chuyển.
- [ ] Kiểm thử cùng một root từ nhiều working directory và tài khoản triển khai.

## 15. Tự kiểm tra

1. Vì sao cùng một đường dẫn tương đối có thể tạo ra hai kho dữ liệu khác nhau khi ứng dụng chạy từ hai thư mục làm việc?
2. Nếu muốn một đường dẫn tương đối nằm cạnh file cấu hình, cần dùng thư mục nào làm base?
3. Sự khác nhau giữa `toAbsolutePath()`, `normalize()` và `toRealPath()` là gì?
4. Vì sao kiểm tra `candidate.startsWith(root)` chưa đủ để chống symbolic link trỏ ra ngoài?
5. Khi nào nên yêu cầu storage root là đường dẫn tuyệt đối?
6. Vì sao `storeId` hữu ích khi di chuyển kho nhưng `Path` không thể thay thế nó?
7. Nên xử lý thế nào nếu root không thể ghi: fallback sang thư mục khác hay báo lỗi cấu hình? Giải thích theo yêu cầu bảo toàn dữ liệu.

Một storage root ổn định giúp mọi thao tác đọc, ghi, backup và khôi phục cùng hướng đến một kho dữ liệu đã được xác định. `Path` cung cấp cách biểu diễn và kết hợp đường dẫn; cấu hình khởi động quyết định root; kiểm tra ranh giới bảo vệ ứng dụng khỏi đường dẫn ngoài ý muốn. Khi root độc lập với working directory và được truyền rõ ràng vào các thành phần lưu trữ, ứng dụng có thể chạy nhất quán từ IDE, terminal, service hoặc container mà không vô tình phân tán dữ liệu.
