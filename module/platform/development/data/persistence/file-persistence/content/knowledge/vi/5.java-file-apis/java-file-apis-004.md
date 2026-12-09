# Đọc và cập nhật thuộc tính tệp

Khi làm việc với tệp trong Java, nội dung không phải là thông tin duy nhất mà ứng dụng cần quan tâm. Ứng dụng lưu trữ bền vững còn cần biết một đường dẫn trỏ đến tệp thường, thư mục hay symbolic link; tệp có kích thước bao nhiêu; được sửa lần cuối khi nào; ai sở hữu; và những quyền truy cập nào đang được áp dụng.

Những thông tin mô tả tệp như vậy được gọi là **thuộc tính tệp** (file attributes). Java NIO cung cấp API để đọc và cập nhật chúng qua **Files**, **BasicFileAttributes** và các attribute view. Hiểu đúng thuộc tính giúp ứng dụng kiểm tra đầu vào, quản lý dung lượng, phát hiện thay đổi, bảo vệ dữ liệu và triển khai quy trình sao lưu hoặc khôi phục phù hợp.

## 1. Thuộc tính tệp là gì?

Thuộc tính tệp là metadata do hệ thống tệp hoặc provider cung cấp để mô tả một đối tượng. Một số thuộc tính phổ biến:

- Loại đối tượng: tệp thường, thư mục, symbolic link hoặc loại đối tượng khác.
- Kích thước: số byte được báo cáo cho đối tượng.
- Thời điểm: thời gian tạo, truy cập lần cuối và sửa đổi lần cuối.
- Định danh: khóa tệp do provider cung cấp, nếu có.
- Quyền và chủ sở hữu: quyền đọc/ghi/thực thi, người sở hữu và danh sách kiểm soát truy cập.
- Cờ hệ thống: thuộc tính ẩn, chỉ đọc, archive hoặc các cờ đặc thù của nền tảng.

Không phải hệ thống tệp nào cũng hỗ trợ mọi thuộc tính. Độ chính xác của timestamp, ý nghĩa của kích thước thư mục, cách xử lý quyền và khả năng cung cấp file key phụ thuộc provider, hệ điều hành và loại hệ thống tệp. Ứng dụng nên coi metadata là thông tin có thể thiếu hoặc có giới hạn, thay vì giả định mọi nền tảng đều trả về cùng một tập thuộc tính.

## 2. Đọc thuộc tính cơ bản bằng BasicFileAttributes

Gói java.nio.file.attribute định nghĩa **BasicFileAttributes** cho nhóm thuộc tính cơ bản mà provider mặc định thường hỗ trợ. Có thể đọc chúng bằng **Files.readAttributes**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void inspect(Path path) throws IOException {
    BasicFileAttributes attrs =
            Files.readAttributes(path, BasicFileAttributes.class);

    System.out.println("Regular file: " + attrs.isRegularFile());
    System.out.println("Directory: " + attrs.isDirectory());
    System.out.println("Symbolic link: " + attrs.isSymbolicLink());
    System.out.println("Other: " + attrs.isOther());
    System.out.println("Size: " + attrs.size());
    System.out.println("Created: " + attrs.creationTime());
    System.out.println("Last accessed: " + attrs.lastAccessTime());
    System.out.println("Last modified: " + attrs.lastModifiedTime());
    System.out.println("File key: " + attrs.fileKey());
}
~~~

Các phương thức chính:

| Phương thức | Ý nghĩa |
|---|---|
| isRegularFile() | Đối tượng là tệp thường |
| isDirectory() | Đối tượng là thư mục |
| isSymbolicLink() | Đối tượng là symbolic link |
| isOther() | Đối tượng thuộc loại khác |
| size() | Kích thước theo byte được provider báo cáo |
| creationTime() | Thời điểm tạo, nếu được hỗ trợ |
| lastAccessTime() | Thời điểm truy cập cuối |
| lastModifiedTime() | Thời điểm sửa đổi cuối |
| fileKey() | Định danh opaque của tệp nếu provider cung cấp |

**BasicFileAttributes** là một tập thuộc tính được đọc tại một thời điểm. Nó không khóa tệp và không ngăn tiến trình khác thay đổi nội dung hoặc metadata ngay sau đó. Nếu cần bảo đảm một thao tác dựa trên thuộc tính vừa đọc, ứng dụng phải phối hợp với cơ chế khóa hoặc kiểm tra lại trong quy trình truy cập phù hợp.

### Kích thước và loại đối tượng

Kích thước của tệp thường là số byte của nội dung. Với thư mục, ý nghĩa của size phụ thuộc provider và không phải tổng kích thước của toàn bộ tệp con. Muốn tính dung lượng một cây thư mục, cần duyệt các mục con và cộng kích thước những tệp phù hợp.

Không nên chỉ kiểm tra phần mở rộng như .json hoặc .csv để quyết định loại đối tượng. Một đường dẫn có tên kết thúc bằng .json vẫn có thể là thư mục hoặc symbolic link. Hãy kiểm tra thuộc tính loại tệp:

~~~java
BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);

if (!attrs.isRegularFile()) {
    throw new IOException("Đường dẫn không trỏ đến tệp thường");
}
~~~

Mặc định, các API đọc thuộc tính thường đi theo symbolic link. Nếu ứng dụng cần kiểm tra chính liên kết thay vì đối tượng đích, hãy dùng **LinkOption.NOFOLLOW_LINKS**:

~~~java
import java.nio.file.LinkOption;

BasicFileAttributes linkAttrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);

if (linkAttrs.isSymbolicLink()) {
    System.out.println("Đường dẫn là symbolic link");
}
~~~

Sự khác nhau này quan trọng khi bảo vệ thư mục lưu trữ. Một symbolic link có thể dẫn ra ngoài thư mục gốc mà ứng dụng dự kiến sử dụng. Việc kiểm tra không đi theo liên kết giúp nhận diện nó, nhưng không tự giải quyết mọi tình huống thay đổi đường dẫn đồng thời.

## 3. Đọc thuộc tính dưới dạng Map

Khi muốn lấy một số thuộc tính theo tên thay vì tạo đối tượng thuộc tính cụ thể, có thể dùng **Files.readAttributes** với chuỗi view và trả về Map:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

static void printBasicMap(Path path) throws IOException {
    Map<String, Object> attrs = Files.readAttributes(
            path,
            "basic:isRegularFile,isDirectory,size,lastModifiedTime");

    System.out.println("Regular: " + attrs.get("isRegularFile"));
    System.out.println("Directory: " + attrs.get("isDirectory"));
    System.out.println("Size: " + attrs.get("size"));
    System.out.println("Modified: " + attrs.get("lastModifiedTime"));
}
~~~

Tên view cơ bản là **basic**. Tên thuộc tính và kiểu giá trị phụ thuộc view được yêu cầu. Cách đọc này hữu ích khi ứng dụng chỉ cần một tập nhỏ thuộc tính hoặc khi xử lý metadata của nhiều loại provider.

Có thể đọc riêng một thuộc tính bằng **Files.getAttribute**:

~~~java
Object size = Files.getAttribute(path, "basic:size");
Object modified = Files.getAttribute(path, "basic:lastModifiedTime");
~~~

Giá trị trả về là Object nên cần biết kiểu của thuộc tính tương ứng trước khi ép kiểu. Với mã cần an toàn kiểu và truy cập nhiều thuộc tính cơ bản, BasicFileAttributes thường rõ ràng hơn.

## 4. Attribute view và các nhóm thuộc tính

Java tổ chức thao tác metadata theo **attribute view**. Mỗi view đại diện cho một nhóm thuộc tính có liên quan. Có thể kiểm tra và lấy view bằng **Files.getFileAttributeView**.

| View | Nhóm thuộc tính | Ví dụ |
|---|---|---|
| BasicFileAttributeView | Thuộc tính cơ bản | loại tệp, size, timestamp, fileKey |
| PosixFileAttributeView | Quyền kiểu POSIX và chủ sở hữu | owner, group, rwx permissions |
| DosFileAttributeView | Cờ kiểu DOS/Windows | read-only, hidden, archive, system |
| FileOwnerAttributeView | Chủ sở hữu | đọc hoặc thay owner |
| AclFileAttributeView | Danh sách kiểm soát truy cập | ACL entries |
| UserDefinedFileAttributeView | Thuộc tính do ứng dụng định nghĩa | metadata tùy chỉnh dạng byte |

Provider có thể hỗ trợ một số view và không hỗ trợ view khác. Trước khi dùng một view tùy chọn, hãy kiểm tra kết quả trả về hoặc khả năng hỗ trợ của FileStore. Không nên giả định rằng POSIX permissions có mặt trên mọi ổ đĩa Windows, hoặc DOS attributes có mặt trên mọi hệ thống tệp Unix.

Ví dụ kiểm tra khả năng hỗ trợ:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;

static boolean supportsPosix(Path path) throws IOException {
    FileStore store = Files.getFileStore(path);
    return store.supportsFileAttributeView(
            PosixFileAttributeView.class);
}
~~~

Nếu đối tượng chưa tồn tại, cần kiểm tra view ở cấp FileStore của thư mục cha đã tồn tại hoặc xử lý UnsupportedOperationException khi tạo tệp với thuộc tính tùy chọn.

## 5. Cập nhật thời gian của tệp

Thuộc tính cơ bản thường có ba mốc thời gian:

- **creationTime**: thời điểm tạo đối tượng theo provider.
- **lastAccessTime**: thời điểm truy cập gần nhất, nếu hệ thống theo dõi.
- **lastModifiedTime**: thời điểm nội dung hoặc metadata liên quan được sửa đổi theo quy tắc của hệ thống tệp.

Có thể cập nhật thời gian sửa đổi cuối bằng **Files.setLastModifiedTime**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

static void markModifiedNow(Path path) throws IOException {
    FileTime now = FileTime.from(Instant.now());
    Files.setLastModifiedTime(path, now);
}
~~~

FileTime là kiểu biểu diễn thời gian của NIO. Có thể chuyển đổi với Instant để làm việc thuận tiện với Java Time. Độ chính xác thực tế có thể thấp hơn độ chính xác của Instant; một số hệ thống chỉ lưu timestamp theo giây hoặc theo một bước thời gian lớn hơn.

Nếu muốn cập nhật nhiều mốc thời gian qua một view, dùng **BasicFileAttributeView.setTimes**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.FileTime;

static void updateAccessTime(Path path, FileTime accessTime)
        throws IOException {
    BasicFileAttributeView view = Files.getFileAttributeView(
            path, BasicFileAttributeView.class);
    if (view == null) {
        throw new UnsupportedOperationException(
                "Basic file attribute view không được hỗ trợ");
    }

    view.setTimes(null, accessTime, null);
}
~~~

Các tham số lần lượt là lastModifiedTime, lastAccessTime và createTime. Truyền null nghĩa là không yêu cầu thay đổi mốc tương ứng. Provider có thể không hỗ trợ cập nhật một hoặc nhiều mốc thời gian; khi đó thao tác có thể ném IOException hoặc UnsupportedOperationException.

Không nên dùng lastModifiedTime làm bằng chứng tuyệt đối rằng nội dung đã thay đổi. Timestamp có thể được làm tròn, được cập nhật thủ công, bị giữ nguyên khi sao chép, hoặc bị ảnh hưởng bởi chính sách của hệ thống tệp. Nếu cần phát hiện nội dung thay đổi, hãy dùng checksum, version hoặc một metadata do ứng dụng quản lý.

## 6. Cập nhật quyền POSIX

Trên hệ thống hỗ trợ POSIX, quyền thường được biểu diễn bằng các nhóm đọc, ghi và thực thi cho owner, group và others. Java dùng **PosixFilePermission** để biểu diễn từng quyền.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermission;
import java.util.EnumSet;
import java.util.Set;

static void restrictToOwner(Path path) throws IOException {
    Set<PosixFilePermission> permissions =
            EnumSet.of(
                    PosixFilePermission.OWNER_READ,
                    PosixFilePermission.OWNER_WRITE);

    Files.setPosixFilePermissions(path, permissions);
}
~~~

Đoạn mã trên đặt quyền đọc và ghi cho owner, loại bỏ các quyền khác. Chỉ dùng nó khi provider hỗ trợ POSIX. Nếu không, thao tác có thể ném UnsupportedOperationException.

Có thể đọc quyền hiện tại:

~~~java
Set<PosixFilePermission> current =
        Files.getPosixFilePermissions(path);
System.out.println(current);
~~~

Để hiển thị chuỗi dạng rw-r-----, dùng **PosixFilePermissions.toString**:

~~~java
import java.nio.file.attribute.PosixFilePermissions;

String mode = PosixFilePermissions.toString(current);
System.out.println(mode);
~~~

Khi tạo tệp mới, có thể cung cấp quyền ban đầu bằng FileAttribute:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

Path privateFile = Path.of("data", "private.bin");
Files.createFile(
        privateFile,
        PosixFilePermissions.asFileAttribute(
                PosixFilePermissions.fromString("rw-------")));
~~~

Thuộc tính lúc tạo có thể được áp dụng ngay khi tạo đối tượng, giúp giảm khoảng thời gian tệp tồn tại với quyền mặc định rộng hơn. Ví dụ này yêu cầu provider hỗ trợ POSIX và tệp chưa tồn tại.

## 7. Cập nhật cờ DOS và thuộc tính chủ sở hữu

Trên provider hỗ trợ DOS, có thể dùng **DosFileAttributeView** để đọc hoặc cập nhật cờ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.DosFileAttributeView;
import java.nio.file.attribute.DosFileAttributes;

static void hideAndProtect(Path path) throws IOException {
    DosFileAttributeView view = Files.getFileAttributeView(
            path, DosFileAttributeView.class);
    if (view == null) {
        throw new UnsupportedOperationException(
                "DOS attributes không được hỗ trợ");
    }

    DosFileAttributes attrs = view.readAttributes();
    view.setHidden(true);
    view.setReadOnly(true);
    System.out.println("Archive: " + attrs.isArchive());
}
~~~

Các cờ DOS thường gồm read-only, hidden, archive và system. Ý nghĩa và tác động của chúng phụ thuộc nền tảng. Ví dụ, đặt read-only không thay thế kiểm soát quyền truy cập hoặc kiểm soát bảo mật ở cấp hệ điều hành.

Chủ sở hữu tệp có thể được đọc qua **Files.getOwner** và cập nhật qua FileOwnerAttributeView hoặc Files.setOwner:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

System.out.println(Files.getOwner(path));
~~~

Việc thay đổi owner thường đòi hỏi quyền quản trị hoặc quyền thích hợp của người dùng hiện tại. Trên hệ thống có ACL, quyền truy cập thực tế có thể chịu ảnh hưởng của nhiều entry và chính sách khác ngoài owner.

## 8. Cập nhật thuộc tính theo tên bằng Files.setAttribute

**Files.setAttribute** cho phép cập nhật một thuộc tính theo tên view:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

static void setModified(Path path) throws IOException {
    Files.setAttribute(
            path,
            "basic:lastModifiedTime",
            FileTime.from(Instant.now()));
}
~~~

Tên thuộc tính có dạng view:attribute. Ví dụ, basic:lastModifiedTime thuộc view cơ bản; posix:permissions thuộc view POSIX; dos:hidden thuộc view DOS. Tên thuộc tính, kiểu giá trị và khả năng ghi phải đúng với provider.

Có thể truyền **LinkOption.NOFOLLOW_LINKS** nếu muốn thao tác trên chính symbolic link thay vì đối tượng đích khi provider hỗ trợ:

~~~java
import java.nio.file.LinkOption;

Files.setAttribute(
        path,
        "basic:lastModifiedTime",
        FileTime.from(Instant.now()),
        LinkOption.NOFOLLOW_LINKS);
~~~

Với thao tác quan trọng, các view có kiểu cụ thể thường dễ đọc và dễ kiểm soát lỗi hơn chuỗi tên thuộc tính. setAttribute hữu ích khi xây dựng công cụ metadata tổng quát hoặc khi tên view được cấu hình.

## 9. Kiểm tra tồn tại, quyền truy cập và loại tệp

Các phương thức tiện ích của Files giúp kiểm tra nhanh:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;

boolean exists = Files.exists(path);
boolean regular = Files.isRegularFile(path);
boolean directory = Files.isDirectory(path);
boolean readable = Files.isReadable(path);
boolean writable = Files.isWritable(path);
boolean executable = Files.isExecutable(path);

boolean linkExists = Files.exists(
        path, LinkOption.NOFOLLOW_LINKS);
~~~

Những kết quả boolean này hữu ích để hiển thị trạng thái hoặc đưa ra quyết định sơ bộ. Tuy nhiên, chúng không phải cam kết rằng thao tác kế tiếp chắc chắn thành công. Quyền có thể thay đổi, tệp có thể bị xóa hoặc thay thế sau khi kiểm tra, và Files.exists có thể trả về false khi provider không xác định được sự tồn tại do lỗi truy cập.

Không nên viết logic kiểu "nếu tệp chưa tồn tại thì tạo, nếu tồn tại thì ghi" chỉ bằng một lần gọi exists rồi thao tác sau đó. Hai tiến trình có thể cùng kiểm tra và cùng hành động. Hãy dùng các tùy chọn mở/tạo có tính điều phối như CREATE_NEW, hoặc cơ chế khóa và xử lý ngoại lệ trực tiếp từ thao tác thực tế.

## 10. Metadata trong sao lưu và khôi phục

Khi sao lưu một tệp, ứng dụng cần quyết định thuộc tính nào phải được giữ lại. Nội dung có thể được sao chép bằng Files.copy; tùy chọn **COPY_ATTRIBUTES** yêu cầu sao chép các thuộc tính mà provider hỗ trợ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void copyWithAttributes(Path source, Path backup)
        throws IOException {
    Files.copy(
            source,
            backup,
            StandardCopyOption.COPY_ATTRIBUTES);
}
~~~

COPY_ATTRIBUTES là yêu cầu sao chép thuộc tính, nhưng không nên giả định mọi thuộc tính đặc thù đều được bảo toàn trên mọi provider. Nếu quy trình khôi phục yêu cầu quyền, owner, ACL hoặc timestamp chính xác, cần kiểm tra và áp dụng từng nhóm thuộc tính sau khi sao chép.

Ngoài metadata của hệ thống tệp, ứng dụng thường cần lưu metadata nghiệp vụ riêng trong manifest backup, ví dụ:

- Đường dẫn tương đối trong cây dữ liệu.
- Kích thước mong đợi và checksum của nội dung.
- Phiên bản định dạng dữ liệu.
- Thời điểm tạo bản sao và sequence number hoặc snapshot ID.
- Các thuộc tính quyền cần khôi phục nếu chính sách cho phép.

Không nên chỉ dựa vào timestamp để xác định backup mới nhất hoặc xác nhận tệp không thay đổi. Kết hợp checksum và version do ứng dụng quản lý sẽ đáng tin cậy hơn.

## 11. Lỗi và giới hạn cần xử lý

Khi đọc hoặc cập nhật thuộc tính, ứng dụng cần chuẩn bị cho các trường hợp:

- **NoSuchFileException:** đường dẫn không còn tồn tại tại thời điểm thao tác.
- **AccessDeniedException:** người dùng hoặc tiến trình không có quyền cần thiết.
- **UnsupportedOperationException:** provider không hỗ trợ view hoặc thao tác được yêu cầu.
- **IOException:** lỗi hệ thống tệp, thiết bị, mạng hoặc thao tác metadata.
- **SecurityException:** chính sách bảo mật của runtime hoặc môi trường từ chối thao tác.

Một số lưu ý thực tế:

- File key có thể là null, có định dạng opaque và không được bảo đảm duy nhất vĩnh viễn. Không lưu fileKey như một ID nghiệp vụ lâu dài.
- creationTime có thể không được hỗ trợ; khi không có, provider có thể trả về thời điểm sửa đổi cuối làm giá trị thay thế.
- lastAccessTime có thể không được cập nhật ở mỗi lần đọc vì chính sách tối ưu hiệu năng của hệ thống tệp.
- Timestamp có độ phân giải phụ thuộc hệ thống; hai thay đổi gần nhau có thể cho cùng một giá trị thời gian.
- size của symbolic link khi đọc không đi theo liên kết là kích thước của đối tượng liên kết theo cách provider báo cáo, không phải kích thước nội dung tệp đích.
- Đọc thuộc tính rồi mới thao tác có thể gặp TOCTOU nếu đối tượng bị thay đổi giữa hai bước. Với thao tác quan trọng, cần kiểm soát đồng thời và kiểm tra kết quả trong quy trình đọc/ghi.

## 12. Quy trình đọc và cập nhật thuộc tính an toàn

Với một tệp dữ liệu quan trọng, có thể áp dụng quy trình:

1. Xác định thư mục gốc và kiểm tra đường dẫn theo chính sách của ứng dụng.
2. Đọc BasicFileAttributes với lựa chọn theo hoặc không theo symbolic link phù hợp.
3. Xác nhận loại đối tượng, kích thước và các điều kiện nghiệp vụ trước khi xử lý nội dung.
4. Kiểm tra provider có hỗ trợ view cần dùng trước khi cập nhật quyền hoặc cờ đặc thù.
5. Thực hiện cập nhật qua API có kiểu phù hợp, bắt và xử lý ngoại lệ cụ thể.
6. Đọc lại thuộc tính quan trọng để xác nhận kết quả, đồng thời nhớ rằng lần đọc lại vẫn chỉ phản ánh trạng thái tại thời điểm đọc.
7. Ghi metadata cần thiết vào manifest hoặc log vận hành, tránh xem timestamp hay fileKey là định danh nghiệp vụ.
8. Trong backup/restore, xác thực checksum nội dung và kiểm tra quyền thực tế sau khi phục hồi.

Ví dụ, trước khi nạp **data/inventory.json**, ứng dụng có thể xác nhận đường dẫn là tệp thường, giới hạn kích thước tối đa, kiểm tra quyền đọc và sau đó đọc nội dung. Khi ghi backup, ứng dụng có thể ghi nội dung và checksum, sao chép các thuộc tính được hỗ trợ, rồi xác minh bản sao có thể đọc lại.

## Kết luận

BasicFileAttributes cung cấp thông tin cơ bản về loại tệp, kích thước, timestamp và file key. Attribute view mở rộng khả năng thao tác với quyền POSIX, cờ DOS, owner, ACL và metadata do người dùng định nghĩa. Dùng Files.readAttributes để đọc, Files.setLastModifiedTime hoặc view tương ứng để cập nhật, đồng thời kiểm tra khả năng hỗ trợ của provider. Với dữ liệu bền vững, hãy xem thuộc tính là metadata có giới hạn và có thể thay đổi đồng thời; kết hợp chúng với checksum, version, khóa và quy trình backup/restore để bảo vệ trạng thái ứng dụng.
