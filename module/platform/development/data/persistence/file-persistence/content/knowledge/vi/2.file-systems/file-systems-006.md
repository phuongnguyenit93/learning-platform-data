# Quyền truy cập, chủ sở hữu và thuộc tính chỉ đọc

Một tệp có thể tồn tại và chứa dữ liệu hợp lệ nhưng ứng dụng vẫn không đọc hoặc cập nhật được vì tài khoản đang chạy không có quyền phù hợp. Ngược lại, việc một chương trình đọc được tệp không có nghĩa mọi người dùng trên máy đều có thể đọc tệp đó. Hệ thống tệp quản lý quyền truy cập, chủ sở hữu và một số thuộc tính như chỉ đọc để kiểm soát ai được xem, sửa, thực thi hoặc quản lý dữ liệu.

Trong Java, các API thuộc gói **java.nio.file** cho phép kiểm tra và thay đổi nhiều thuộc tính này thông qua **Path**, **Files** và các attribute view. Tuy nhiên, cách biểu diễn quyền khác nhau giữa POSIX (Linux, macOS và các hệ thống Unix), ACL trên Windows và các hệ thống tệp khác. Chương trình cần kiểm tra khả năng của filesystem và xử lý trường hợp thuộc tính không được hỗ trợ.

## 1. Quyền truy cập bảo vệ điều gì?

Quyền truy cập quyết định một tài khoản hoặc tiến trình được phép thực hiện thao tác nào trên một đối tượng của hệ thống tệp. Các thao tác thường gặp gồm:

- Đọc nội dung tệp.
- Ghi hoặc nối thêm nội dung.
- Thực thi tệp như một chương trình.
- Liệt kê các mục trong thư mục.
- Tạo, đổi tên hoặc xóa mục trong thư mục.
- Đọc hoặc thay đổi metadata và quyền của đối tượng.

Quyền được đánh giá theo danh tính của tiến trình đang thực hiện thao tác. Một ứng dụng Java chạy bằng tài khoản dịch vụ **app-service** sẽ chịu quyền của tài khoản đó, kể cả khi người dùng đăng nhập máy có quyền quản trị. Quyền của người phát triển khi chạy IDE cũng có thể khác quyền của tài khoản chạy ứng dụng trong production.

Ví dụ, ứng dụng lưu cấu hình bí mật trong **data/credentials.json**. Nếu tệp cho phép mọi người dùng đọc, một tiến trình khác trên cùng máy có thể lấy được nội dung. Nếu chỉ chủ sở hữu được đọc và ghi, phạm vi truy cập hẹp hơn. Quyền thư mục cha cũng quan trọng: người dùng cần quyền đi qua các thư mục trên đường dẫn để truy cập tệp.

Quyền truy cập là một lớp bảo vệ của hệ điều hành. Ứng dụng vẫn phải xác thực người dùng, kiểm soát nghiệp vụ và bảo vệ dữ liệu trong bộ nhớ hoặc trên đường truyền khi cần thiết.

## 2. Quyền POSIX: chủ sở hữu, nhóm và những người còn lại

Trên hệ thống hỗ trợ POSIX, mỗi tệp hoặc thư mục thường có:

- **Owner:** tài khoản sở hữu đối tượng.
- **Group:** nhóm được gán cho đối tượng.
- **Others:** các tài khoản không thuộc hai nhóm trên.

Mỗi nhóm có ba quyền cơ bản:

| Ký hiệu | Quyền | Với tệp | Với thư mục |
|---|---|---|---|
| **r** | Read | Đọc nội dung | Liệt kê tên các mục |
| **w** | Write | Thay đổi nội dung | Tạo, xóa hoặc đổi tên mục trong thư mục |
| **x** | Execute / Search | Chạy tệp nếu đó là chương trình phù hợp | Đi qua thư mục và truy cập mục bên trong khi biết tên |

Một chuỗi quyền như **rwxr-x---** được chia thành ba nhóm:

~~~text
rwx   r-x   ---
|     |     |
owner group others
~~~

Chủ sở hữu có đủ quyền đọc, ghi và thực thi; nhóm có quyền đọc và đi qua; những người còn lại không có quyền nào. Dạng số bát phân tương ứng là **750**: **rwx** là 7, **r-x** là 5 và **---** là 0.

Quyền của thư mục khác quyền của tệp. Chẳng hạn, muốn xóa một tệp, tiến trình thường cần quyền ghi và đi qua trên thư mục cha; quyền ghi trên chính tệp không phải yếu tố quyết định duy nhất. Vì vậy, chỉ nhìn quyền của tệp chưa đủ để giải thích mọi lỗi truy cập.

## 3. Kiểm tra khả năng hỗ trợ thuộc tính

Java NIO cung cấp các attribute view để làm việc với nhóm thuộc tính của filesystem. Một số view phổ biến:

| Attribute view | Thông tin chính | Môi trường thường gặp |
|---|---|---|
| **BasicFileAttributeView** | Loại đối tượng, kích thước, thời gian và file key | Hỗ trợ rộng rãi |
| **FileOwnerAttributeView** | Chủ sở hữu | Nhiều filesystem |
| **PosixFileAttributeView** | Owner, group và quyền POSIX | POSIX |
| **AclFileAttributeView** | Danh sách Access Control List | Windows và filesystem hỗ trợ ACL |
| **DosFileAttributeView** | Read-only, hidden, system, archive | DOS/Windows và provider tương thích |

Không nên giả định mọi filesystem đều hỗ trợ tất cả view. Có thể kiểm tra khả năng của nơi lưu trữ:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

// Đường dẫn phải tồn tại; thay bằng thư mục dữ liệu thực tế của ứng dụng.
Path directory = Path.of(".");

try {
    FileStore store = Files.getFileStore(directory);

    System.out.println("POSIX: " + store.supportsFileAttributeView("posix"));
    System.out.println("ACL: " + store.supportsFileAttributeView("acl"));
    System.out.println("DOS: " + store.supportsFileAttributeView("dos"));
} catch (IOException e) {
    throw new IllegalStateException("Không thể kiểm tra filesystem", e);
}
~~~

Một cách khác là lấy trực tiếp view cho đường dẫn. Nếu provider không hỗ trợ view đó, kết quả có thể là **null**:

~~~java
import java.nio.file.LinkOption;
import java.nio.file.attribute.PosixFileAttributeView;

PosixFileAttributeView view = Files.getFileAttributeView(
    directory,
    PosixFileAttributeView.class,
    LinkOption.NOFOLLOW_LINKS
);

if (view == null) {
    System.out.println("Filesystem không hỗ trợ thuộc tính POSIX");
}
~~~

Khả năng hỗ trợ có thể khác giữa các ổ đĩa hoặc mount point trên cùng một máy. Hãy kiểm tra đúng đường dẫn mà ứng dụng sẽ dùng, không chỉ kiểm tra một thư mục bất kỳ.

## 4. Đọc và thay đổi quyền POSIX trong Java

Java biểu diễn quyền POSIX bằng enum **PosixFilePermission**. Có thể đọc tập quyền hiện tại và chuyển thành chuỗi dễ quan sát:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

Path file = Path.of("data", "credentials.json");

try {
    Set<PosixFilePermission> permissions =
        Files.getPosixFilePermissions(file);

    System.out.println(PosixFilePermissions.toString(permissions));
} catch (UnsupportedOperationException e) {
    System.out.println("Filesystem không hỗ trợ quyền POSIX");
} catch (IOException e) {
    throw new IllegalStateException("Không thể đọc quyền của tệp", e);
}
~~~

Để giới hạn tệp chỉ cho chủ sở hữu đọc và ghi, có thể đặt quyền **rw-------**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

Path file = Path.of("data", "credentials.json");
Set<PosixFilePermission> ownerOnly =
    PosixFilePermissions.fromString("rw-------");

try {
    Files.setPosixFilePermissions(file, ownerOnly);
} catch (UnsupportedOperationException e) {
    throw new IllegalStateException(
        "Filesystem không hỗ trợ đặt quyền POSIX", e);
} catch (IOException e) {
    throw new IllegalStateException("Không thể thay đổi quyền tệp", e);
}
~~~

**setPosixFilePermissions** thay thế tập quyền POSIX hiện tại bằng tập được truyền vào. Nếu cần giữ lại một số quyền cũ, hãy đọc tập hiện tại, tạo bản sao rồi thêm hoặc loại bỏ từng quyền trước khi ghi lại. Tránh vô tình xóa quyền cần thiết của ứng dụng.

Ví dụ quyền thư mục riêng tư thường là **rwx------**. Chủ sở hữu có thể liệt kê và tạo mục bên trong; tài khoản khác không thể đi qua thư mục. Một tệp dữ liệu riêng tư bên trong có thể dùng **rw-------**.

### Đặt quyền ngay khi tạo tệp

Nếu tạo tệp rồi mới thu hẹp quyền, có một khoảng thời gian ngắn mà tệp mang quyền mặc định của thư mục hoặc của tiến trình. Trên filesystem POSIX, có thể truyền thuộc tính khi tạo tệp:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

Path privateFile = Path.of("data", "private", "token.txt");
Set<PosixFilePermission> ownerOnly =
    PosixFilePermissions.fromString("rw-------");

try {
    Files.createDirectories(privateFile.getParent());
    Files.createFile(
        privateFile,
        PosixFilePermissions.asFileAttribute(ownerOnly)
    );
} catch (UnsupportedOperationException e) {
    throw new IllegalStateException(
        "Provider không hỗ trợ thuộc tính POSIX khi tạo tệp", e);
} catch (IOException e) {
    throw new IllegalStateException("Không thể tạo tệp riêng tư", e);
}
~~~

Đoạn mã này dành cho filesystem hỗ trợ POSIX. Nếu ứng dụng cần chạy trên nhiều hệ điều hành, hãy thiết kế nhánh cấu hình quyền phù hợp với từng provider. Đừng giả định rằng một chuỗi quyền POSIX có thể chuyển nguyên vẹn thành ACL của Windows.

## 5. Chủ sở hữu và nhóm của tệp

Chủ sở hữu là danh tính được filesystem gắn với tệp hoặc thư mục. Trên POSIX, chủ sở hữu và nhóm là cơ sở để hệ thống xác định nhóm quyền nào được áp dụng. Trên hệ thống ACL, chủ sở hữu cũng có thể có vai trò đặc biệt trong việc quản lý quyền.

Có thể đọc chủ sở hữu bằng **Files.getOwner**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.UserPrincipal;

Path file = Path.of("data", "credentials.json");

try {
    UserPrincipal owner = Files.getOwner(file);
    System.out.println("Owner: " + owner.getName());
} catch (UnsupportedOperationException e) {
    System.out.println("Provider không hỗ trợ đọc owner");
} catch (IOException e) {
    throw new IllegalStateException("Không thể đọc chủ sở hữu", e);
}
~~~

**UserPrincipal** đại diện cho một người dùng hoặc danh tính mà filesystem nhận diện. Không nên giả định tên trả về luôn giống nhau giữa Windows, Linux, máy cục bộ và thư mục mạng.

Nếu ứng dụng có đủ quyền, có thể gán chủ sở hữu mới:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.FileSystem;
import java.nio.file.attribute.UserPrincipal;
import java.nio.file.attribute.UserPrincipalLookupService;

Path file = Path.of("data", "report.txt");
String accountName = System.getProperty("app.targetOwner");

try {
    if (accountName == null || accountName.isBlank()) {
        throw new IllegalStateException("Chưa cấu hình app.targetOwner");
    }
    FileSystem fileSystem = file.getFileSystem();
    UserPrincipalLookupService lookup = fileSystem.getUserPrincipalLookupService();
    UserPrincipal newOwner = lookup.lookupPrincipalByName(accountName);
    Files.setOwner(file, newOwner);
} catch (UnsupportedOperationException e) {
    throw new IllegalStateException("Provider không hỗ trợ thay đổi owner", e);
} catch (IOException e) {
    throw new IllegalStateException("Không thể thay đổi owner", e);
}
~~~

Ví dụ lấy tên tài khoản đích từ cấu hình, tra cứu principal của filesystem rồi yêu cầu gán chủ sở hữu mới. Việc tra cứu thành công không có nghĩa tiến trình được phép gán danh tính đó; thao tác vẫn có thể bị từ chối theo chính sách hệ điều hành.

Trên Unix, thay đổi chủ sở hữu thường cần quyền quản trị; thay đổi nhóm còn phụ thuộc tư cách thành viên và chính sách hệ thống. Trên Windows, việc thay đổi owner chịu ảnh hưởng của quyền quản lý ACL và đặc quyền của tài khoản. Hãy xử lý lỗi quyền bị từ chối thay vì coi thao tác này luôn thành công.

Với POSIX, **PosixFileAttributeView** còn cung cấp nhóm của tệp cùng với owner và permissions. Việc thay đổi group phải tuân thủ quy tắc của hệ điều hành. Không dùng tên nhóm hard-code nếu ứng dụng cần triển khai ở nhiều môi trường.

## 6. ACL: quyền chi tiết theo danh tính

POSIX truyền thống gom quyền thành owner, group và others. ACL (Access Control List) cho phép gắn các mục quyền cụ thể với từng người dùng hoặc nhóm. Ví dụ, một thư mục có thể cho tài khoản dịch vụ đọc và ghi, nhóm vận hành chỉ đọc, còn các tài khoản khác không được truy cập.

Java cung cấp **AclFileAttributeView** để đọc và thay đổi ACL khi filesystem hỗ trợ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;
import java.nio.file.attribute.AclEntry;
import java.nio.file.attribute.AclFileAttributeView;
import java.util.List;

Path file = Path.of("data", "shared", "report.txt");

AclFileAttributeView aclView = Files.getFileAttributeView(
    file,
    AclFileAttributeView.class,
    LinkOption.NOFOLLOW_LINKS
);

if (aclView == null) {
    System.out.println("Filesystem không hỗ trợ ACL view");
} else {
    try {
        List<AclEntry> entries = aclView.getAcl();
        for (AclEntry entry : entries) {
            System.out.println(
                entry.type() + " " +
                entry.principal().getName() + " " +
                entry.permissions()
            );
        }
    } catch (IOException e) {
        throw new IllegalStateException("Không thể đọc ACL", e);
    }
}
~~~

Mỗi **AclEntry** thường chỉ định:

- Danh tính người dùng hoặc nhóm (**principal**).
- Loại mục như **ALLOW** hoặc **DENY**.
- Tập quyền như đọc dữ liệu, ghi dữ liệu, xóa hoặc đọc thuộc tính.
- Cờ áp dụng cho thư mục con hoặc tệp con, tùy provider.

Có thể tạo một entry bằng **AclEntry.newBuilder()**, tra cứu principal qua **UserPrincipalLookupService**, rồi dùng **AclFileAttributeView.setAcl** để lưu danh sách. Tuy nhiên, **setAcl** thay thế danh sách ACL hiện tại. Khi cập nhật, phải đọc danh sách cũ, thay đổi đúng entry cần thiết và giữ lại những entry hợp lệ khác. Xóa toàn bộ ACL rồi thêm một entry đơn giản có thể vô tình loại bỏ quyền quản trị hoặc quyền kế thừa cần thiết.

Thứ tự và cách đánh giá các entry **ALLOW**, **DENY**, inheritance và quyền đặc biệt phụ thuộc mô hình ACL của filesystem. Không nên tự suy ra rằng ACL luôn được xử lý theo một thứ tự giống nhau trên mọi nền tảng. Hãy kiểm tra tài liệu của hệ điều hành và thử nghiệm bằng đúng tài khoản chạy ứng dụng.

## 7. Thuộc tính chỉ đọc và thuộc tính DOS

"Chỉ đọc" có thể được biểu diễn theo nhiều cách:

- Trên POSIX, tệp không có quyền ghi đối với danh tính đang xét.
- Trên Windows, tệp có thể mang thuộc tính DOS **read-only**.
- ACL có thể không cấp quyền ghi cho tài khoản.
- Filesystem hoặc thiết bị có thể được mount ở chế độ chỉ đọc.

Các cơ chế này không đồng nghĩa. Một tệp có thuộc tính DOS read-only vẫn có thể có ACL phức tạp; một tệp không có bit ghi POSIX vẫn có thể được tiến trình đặc quyền thay đổi quyền; một mount chỉ đọc có thể chặn ghi ngay cả khi mode bits cho phép.

**BasicFileAttributes** không có phương thức **isReadOnly()**. Thuộc tính DOS được đọc qua **DosFileAttributeView** và **DosFileAttributes**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.DosFileAttributeView;
import java.nio.file.attribute.DosFileAttributes;

Path file = Path.of("data", "report.txt");

DosFileAttributeView dosView = Files.getFileAttributeView(
    file,
    DosFileAttributeView.class,
    LinkOption.NOFOLLOW_LINKS
);

if (dosView == null) {
    System.out.println("Filesystem không hỗ trợ thuộc tính DOS");
} else {
    try {
        DosFileAttributes attributes = dosView.readAttributes();
        System.out.println("Read-only: " + attributes.isReadOnly());
        System.out.println("Hidden: " + attributes.isHidden());
    } catch (IOException e) {
        throw new IllegalStateException("Không thể đọc thuộc tính DOS", e);
    }
}
~~~

Nếu view được hỗ trợ, có thể bật hoặc tắt thuộc tính chỉ đọc:

~~~java
if (dosView != null) {
    try {
        dosView.setReadOnly(true);
        // Khi chính sách cho phép cập nhật trở lại:
        // dosView.setReadOnly(false);
    } catch (IOException e) {
        throw new IllegalStateException(
            "Không thể thay đổi thuộc tính read-only", e);
    }
}
~~~

Đoạn mã thay đổi thuộc tính DOS; không phải API portable để đặt quyền POSIX. Trên filesystem không hỗ trợ DOS view, ứng dụng cần chọn cơ chế khác và báo rõ rằng thao tác không khả dụng.

Trên Windows, thuộc tính read-only thường được một số ứng dụng và thao tác hệ thống tôn trọng, nhưng không nên xem nó là ranh giới bảo mật duy nhất. Quyền ACL và quyền của tài khoản vẫn là yếu tố quan trọng. Trên POSIX, muốn ngăn một nhóm người dùng ghi thì phải đặt quyền hoặc ACL phù hợp.

## 8. Kiểm tra khả năng đọc, ghi và thực thi

**Files** có các phương thức kiểm tra nhanh:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "report.txt");

System.out.println("Readable: " + Files.isReadable(file));
System.out.println("Writable: " + Files.isWritable(file));
System.out.println("Executable: " + Files.isExecutable(file));
~~~

Các phương thức này trả về boolean dựa trên khả năng truy cập mà hệ thống quan sát được tại thời điểm kiểm tra. Chúng hữu ích để hiển thị trạng thái hoặc đưa ra thông báo sớm, nhưng không phải cam kết rằng thao tác tiếp theo sẽ thành công.

Giữa lúc kiểm tra và lúc mở tệp, quyền có thể bị thay đổi, tệp có thể bị xóa, đường dẫn có thể bị thay thế hoặc filesystem có thể chuyển sang chỉ đọc. Đây là dạng lỗi TOCTOU (time-of-check to time-of-use). Vì vậy, tránh viết mã theo kiểu:

~~~java
if (Files.isWritable(file)) {
    Files.writeString(file, content);
}
~~~

Cách an toàn hơn là thực hiện thao tác cần thiết và xử lý lỗi phát sinh:

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "report.txt");

try {
    Files.writeString(
        file,
        "Nội dung báo cáo",
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
} catch (AccessDeniedException e) {
    System.err.println("Tài khoản ứng dụng không có quyền ghi: " + file);
} catch (IOException e) {
    throw new IllegalStateException("Không thể lưu báo cáo", e);
}
~~~

**AccessDeniedException** giúp nhận diện lỗi bị từ chối truy cập trong nhiều trường hợp. Tuy nhiên, không phải mọi lỗi quyền đều được biểu diễn giống nhau trên mọi provider; đôi khi ứng dụng chỉ nhận được một **IOException** tổng quát. Hãy ghi log đủ đường dẫn và thao tác, nhưng không ghi nội dung bí mật của tệp.

## 9. Quyền của tệp, thư mục cha và liên kết tượng trưng

Một thao tác trên tệp thường phụ thuộc vào nhiều thành phần của đường dẫn:

- Quyền đi qua (**x** trên POSIX) của từng thư mục cha.
- Quyền đọc hoặc ghi trên chính tệp.
- Quyền tạo, đổi tên hoặc xóa trên thư mục chứa tệp.
- ACL kế thừa và chính sách của filesystem.
- Trạng thái mount, thiết bị hoặc thư mục mạng.

Ví dụ, một tệp có quyền ghi nhưng thư mục cha không cho tạo hoặc đổi tên mục thì thao tác thay thế tệp có thể thất bại. Tương tự, ứng dụng có thể đọc được tệp nhưng không thể liệt kê thư mục nếu thiếu quyền liệt kê.

Liên kết tượng trưng (symbolic link) làm cho kiểm tra đường dẫn phức tạp hơn. Nhiều API mặc định đi theo liên kết đến đối tượng đích. Nếu ứng dụng cần đọc thuộc tính của chính liên kết, có thể dùng **LinkOption.NOFOLLOW_LINKS** khi API hỗ trợ tùy chọn đó. Không phải mọi filesystem đều quản lý quyền của symbolic link theo cùng một cách; trên một số hệ thống, quyền truy cập thực tế được quyết định bởi đích liên kết.

Với đường dẫn do người dùng cung cấp, hãy xác thực đường dẫn nằm trong vùng dữ liệu được phép. Chỉ gọi **normalize()** không đủ để chống việc symbolic link dẫn ra ngoài thư mục gốc. Với dữ liệu quan trọng, cần kiểm soát quyền ghi trên thư mục, tránh để người dùng không tin cậy thay thế các thành phần đường dẫn và cân nhắc API thao tác tương đối an toàn như **SecureDirectoryStream** khi provider hỗ trợ.

## 10. Nguyên tắc thiết kế quyền an toàn

Một thiết kế quyền phù hợp nên tuân theo các nguyên tắc sau:

1. **Quyền tối thiểu:** chỉ cấp những quyền mà tiến trình thực sự cần. Một tiến trình chỉ đọc cấu hình không nên có quyền sửa cấu hình.
2. **Tách dữ liệu theo độ nhạy:** dữ liệu công khai, dữ liệu nội bộ và bí mật nên có vị trí và quyền riêng.
3. **Tài khoản dịch vụ riêng:** chạy ứng dụng bằng tài khoản có quyền giới hạn thay vì tài khoản quản trị.
4. **Thiết lập quyền khi tạo:** dùng thuộc tính tạo tệp hoặc ACL phù hợp để giảm khoảng thời gian tệp có quyền mặc định rộng.
5. **Kiểm tra cả thư mục cha:** bảo vệ quyền đi qua, tạo, đổi tên và xóa trong cây thư mục.
6. **Không dựa vào cờ chỉ đọc như biện pháp duy nhất:** kết hợp quyền hệ thống, ACL, chính sách ứng dụng và kiểm soát truy cập.
7. **Xử lý lỗi rõ ràng:** phân biệt lỗi không tồn tại, bị từ chối, filesystem chỉ đọc và lỗi I/O khi có đủ thông tin.
8. **Kiểm tra trên môi trường thật:** quyền mặc định, ACL kế thừa và danh tính tài khoản có thể khác máy phát triển.

Không nên đặt mọi tệp thành **777** hoặc cấp quyền ghi rộng để "sửa nhanh" lỗi truy cập. Cách đó làm tăng phạm vi ảnh hưởng nếu một tiến trình hoặc tài khoản bị xâm nhập. Hãy xác định tài khoản nào cần thao tác nào, rồi điều chỉnh đúng quyền trên tệp và thư mục liên quan.

## 11. Kiểm thử quyền và thuộc tính

Kiểm thử quyền cần tính đến sự khác biệt của hệ điều hành và tài khoản chạy test. Với JUnit, **@TempDir** tạo vùng tạm riêng để kiểm tra mà không đụng đến dữ liệu thật:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class FilePermissionTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void createsFileInsideTemporaryDirectory() throws IOException {
        Path file = temporaryDirectory.resolve("sample.txt");

        Files.writeString(file, "sample");

        assertTrue(Files.exists(file));
        assertTrue(Files.isReadable(file));
    }
}
~~~

Đây là kiểm thử cơ bản cho việc tạo tệp và đọc được tệp dưới tài khoản hiện tại. Để kiểm tra quyền cụ thể, cần xác định filesystem hỗ trợ view nào trước khi chạy:

- Nếu hỗ trợ POSIX, đọc quyền bằng **getPosixFilePermissions**, đặt một tập quyền thử nghiệm và xác minh kết quả.
- Nếu hỗ trợ ACL, kiểm tra entry liên quan và xác minh quyền bằng tài khoản phù hợp.
- Nếu hỗ trợ DOS, kiểm tra **isReadOnly** trước và sau khi gọi **setReadOnly**.
- Kiểm thử thay đổi owner thường cần đặc quyền; nên để thành kiểm thử tích hợp riêng thay vì giả định mọi máy CI đều cho phép.
- Muốn xác minh thao tác thật sự bị từ chối, chạy test bằng một tài khoản không có quyền. Chạy test dưới tài khoản quản trị hoặc root có thể làm kết quả khác môi trường người dùng thông thường.

Khi kiểm thử thuộc tính trên tệp tạm, hãy khôi phục quyền hoặc xóa tệp trong khối dọn dẹp phù hợp. Một test không nên thay đổi quyền của thư mục dự án hoặc dữ liệu của người dùng.

## 12. Những điểm cần nhớ

- Quyền truy cập được đánh giá theo danh tính tiến trình đang chạy, không phải danh tính của người phát triển.
- POSIX phân chia quyền theo owner, group và others; ACL cho phép quy định chi tiết theo principal.
- Java NIO dùng attribute view như **PosixFileAttributeView**, **AclFileAttributeView**, **FileOwnerAttributeView** và **DosFileAttributeView**.
- Chủ sở hữu có thể đọc bằng **Files.getOwner**; thay đổi owner cần quyền hệ thống phù hợp.
- Thuộc tính DOS read-only và quyền ghi POSIX/ACL là những cơ chế khác nhau.
- **Files.isReadable**, **isWritable** và **isExecutable** chỉ là kiểm tra tại một thời điểm; thao tác thực tế vẫn phải xử lý lỗi.
- Quyền thư mục cha, liên kết tượng trưng và trạng thái mount cũng ảnh hưởng đến truy cập.
- Cấp quyền tối thiểu, kiểm thử bằng đúng tài khoản triển khai và không dùng quyền rộng để che giấu lỗi cấu hình.

## Bài tập tự kiểm tra

1. Chuỗi quyền POSIX **rw-r-----** cho phép những nhóm tài khoản nào đọc và ghi tệp?
2. Vì sao quyền ghi của thư mục cha có thể quyết định việc xóa tệp, dù tệp đó không có quyền ghi?
3. **Files.getOwner** và **Files.setOwner** có vai trò gì? Vì sao lệnh thay đổi owner có thể bị từ chối?
4. ACL khác mô hình owner/group/others ở điểm nào?
5. Thuộc tính DOS read-only có tương đương với việc bỏ quyền ghi POSIX không? Giải thích.
6. Vì sao kiểm tra **Files.isWritable(path)** rồi mới ghi vẫn có thể gặp lỗi?
7. Khi một ứng dụng chạy tốt trên máy phát triển nhưng bị **AccessDeniedException** trong production, cần kiểm tra những danh tính và quyền nào?

Khi phân tích một lỗi truy cập, hãy xác định tài khoản thực thi, đối tượng đích, các thư mục cha, attribute view mà filesystem hỗ trợ và thao tác đang thất bại. Những thông tin đó giúp tìm đúng nguyên nhân thay vì cấp quyền rộng cho toàn bộ thư mục.

