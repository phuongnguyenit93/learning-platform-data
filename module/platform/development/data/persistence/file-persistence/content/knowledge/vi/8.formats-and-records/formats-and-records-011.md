# Đánh giá lưu đối tượng Java bằng ObjectOutputStream

## 1. ObjectOutputStream giải quyết việc gì?

Java có thể ghi một đối tượng vào tệp nhị phân bằng cơ chế serialization tích hợp. Lớp ObjectOutputStream chuyển đối tượng và đồ thị đối tượng mà nó tham chiếu thành chuỗi byte; ObjectInputStream đọc chuỗi byte đó và dựng lại đối tượng.

Cách làm này thuận tiện khi một ứng dụng Java cần lưu nhanh một snapshot của trạng thái trong bộ nhớ, chẳng hạn:

- Trạng thái một phiên xử lý cần tiếp tục sau khi ứng dụng khởi động lại.
- Một nhóm DTO nội bộ có cấu trúc ổn định và chỉ được đọc bởi cùng ứng dụng Java.
- Dữ liệu cache có thể tái tạo nếu định dạng cũ không còn tương thích.
- Một snapshot nhỏ dùng trong kiểm thử hoặc công cụ nội bộ.

Tuy nhiên, serialization của Java gắn dữ liệu trên đĩa với cấu trúc lớp, tên lớp, quan hệ kế thừa và phiên bản mã nguồn. Vì vậy, một tệp được ghi hôm nay có thể không đọc được sau khi ứng dụng đổi package, thay đổi kiểu trường hoặc thay đổi cách biểu diễn dữ liệu.

Đối với module lưu trữ dữ liệu bền vững bằng tệp, cần đánh giá ObjectOutputStream theo cả ba khía cạnh:

1. **Khả năng biểu diễn:** đối tượng nào được ghi, phần nào của đồ thị được lưu và phần nào bị bỏ qua?
2. **Vòng đời và tương thích:** dữ liệu có còn đọc được sau khi nâng cấp ứng dụng không?
3. **An toàn và phục hồi:** dữ liệu có được bảo vệ khỏi ghi dở, dữ liệu không tin cậy và lỗi khi khôi phục không?

ObjectOutputStream là một công cụ tuần tự hóa đối tượng của Java, không phải một hệ quản trị dữ liệu hay một định dạng trao đổi độc lập với ngôn ngữ.

## 2. Điều kiện để một đối tượng có thể được tuần tự hóa

Lớp của đối tượng gốc cần triển khai Serializable:

~~~java
import java.io.Serializable;
import java.util.UUID;

final class TaskRecord implements Serializable {
    private static final long serialVersionUID = 1L;

    private final UUID id;
    private final String title;
    private final long updatedAt;

    TaskRecord(UUID id, String title, long updatedAt) {
        this.id = id;
        this.title = title;
        this.updatedAt = updatedAt;
    }
}
~~~

Ghi một đối tượng:

~~~java
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.ObjectOutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveObject(Path path, Object value) throws IOException {
    try (ObjectOutputStream out = new ObjectOutputStream(
            new BufferedOutputStream(Files.newOutputStream(
                    path,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE)))) {
        out.writeObject(value);
    }
}
~~~

Đọc lại đối tượng:

~~~java
import java.io.BufferedInputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static Object loadObject(Path path)
        throws IOException, ClassNotFoundException {
    try (ObjectInputStream in = new ObjectInputStream(
            new BufferedInputStream(Files.newInputStream(path)))) {
        return in.readObject();
    }
}
~~~

writeObject() ghi đối tượng gốc cùng các đối tượng mà nó tham chiếu trực tiếp hoặc gián tiếp. Đây là **đồ thị đối tượng** (object graph). Không phải chỉ lớp ngoài cùng cần Serializable: các đối tượng có thể được tuần tự hóa trong đồ thị cũng phải đáp ứng quy tắc serialization, trừ những trường bị loại khỏi quá trình mặc định hoặc được xử lý riêng bằng hook tùy chỉnh.

Các kiểu nguyên thủy như int, long và boolean được ghi trực tiếp. Các tham chiếu đến đối tượng phải tuân theo quy tắc serialization. Nếu gặp một đối tượng không thể tuần tự hóa, writeObject() thường ném NotSerializableException.

## 3. ObjectOutputStream lưu những thành phần nào?

Với cơ chế serialization mặc định:

- Các trường instance không phải static và không phải transient được ghi.
- Trường static thuộc về lớp, không thuộc trạng thái của một instance, nên không được ghi như trường đối tượng.
- Trường transient bị bỏ qua trong quá trình ghi mặc định.
- Các đối tượng được tham chiếu bởi trường có thể tiếp tục được ghi đệ quy.
- Các tham chiếu lặp lại và chu trình trong đồ thị được quản lý bằng handle, giúp giữ quan hệ tham chiếu khi khôi phục.

Ví dụ:

~~~java
import java.io.Serializable;

final class UserSession implements Serializable {
    private static final long serialVersionUID = 1L;

    private String userId;
    private transient String temporaryToken;
    private static int activeSessionCount;
}
~~~

Khi lưu một UserSession:

- userId được ghi.
- temporaryToken bị bỏ qua theo cơ chế mặc định.
- activeSessionCount không được lưu trong từng đối tượng.

Sau khi đọc lại, temporaryToken có giá trị mặc định của kiểu tham chiếu là null. Nếu ứng dụng cần tái tạo cache hoặc trạng thái dẫn xuất, cần khởi tạo lại sau khi deserialization.

Không nên dùng transient như một biện pháp bảo mật duy nhất. Lớp có thể định nghĩa writeObject() tùy chỉnh và chủ động ghi dữ liệu khác; đối tượng khác trong đồ thị cũng có thể chứa cùng thông tin. Hãy tránh đưa bí mật vào snapshot nếu không cần thiết, và dùng mã hóa cùng quản lý khóa phù hợp nếu dữ liệu cần được bảo vệ khi lưu trên đĩa.

## 4. Vì sao cần khai báo serialVersionUID?

Serializable sử dụng serialVersionUID để kiểm tra mức tương thích giữa lớp được dùng khi ghi và lớp hiện tại khi đọc. Nếu không khai báo rõ, Java có thể tính một giá trị mặc định dựa trên cấu trúc lớp. Một thay đổi tưởng như nhỏ trong mã nguồn có thể làm giá trị được tính thay đổi.

Nên khai báo một giá trị tường minh:

~~~java
private static final long serialVersionUID = 1L;
~~~

Khi ObjectInputStream đọc một đối tượng, nó so sánh serialVersionUID trong dữ liệu với serialVersionUID của lớp đang có trên classpath. Nếu không tương thích, có thể phát sinh InvalidClassException.

Tuy nhiên, giữ nguyên serialVersionUID không tự bảo đảm hai phiên bản có cùng ý nghĩa nghiệp vụ. Nó chỉ kiểm soát một phần điều kiện tương thích của cơ chế serialization. Ví dụ:

- Trường mới có thể nhận giá trị mặc định nếu dữ liệu cũ không chứa trường đó.
- Trường đã bị bỏ khỏi lớp hiện tại có thể bị bỏ qua khi đọc dữ liệu cũ.
- Đổi kiểu trường hoặc thay đổi cấu trúc kế thừa có thể gây lỗi tương thích.
- Một trường vẫn đọc được về mặt kỹ thuật nhưng có thể mang ý nghĩa nghiệp vụ khác sau khi nâng cấp.

Do đó, serialVersionUID nên được xem là một phần của chính sách tương thích, không phải phiên bản schema nghiệp vụ hoàn chỉnh.

## 5. Tách DTO lưu trữ khỏi đối tượng đang chạy

Không nên mặc định tuần tự hóa trực tiếp mọi đối tượng trong ứng dụng. Một service, repository, cache hoặc đối tượng đang giữ tài nguyên hệ điều hành thường không phải dữ liệu cần lưu.

Ví dụ, đối tượng nghiệp vụ có thể tham chiếu đến:

- ExecutorService hoặc Thread.
- InputStream, OutputStream, FileChannel hoặc FileLock.
- Logger, connection pool hoặc service khác.
- Cache có thể dựng lại.
- Proxy hoặc đối tượng phụ thuộc framework.

Các thành phần này có thể không Serializable, hoặc việc khôi phục chúng từ tệp không có ý nghĩa. Ngay cả khi toàn bộ đồ thị có thể ghi được, lưu trạng thái nội bộ của framework làm định dạng tệp phụ thuộc sâu vào implementation.

Một cách thiết kế rõ hơn là tạo DTO chỉ chứa dữ liệu cần tồn tại:

~~~java
import java.io.Serializable;
import java.util.UUID;

enum TaskState {
    TODO,
    IN_PROGRESS,
    DONE
}

final class TaskSnapshotRecord implements Serializable {
    private static final long serialVersionUID = 1L;

    private final UUID id;
    private final String title;
    private final TaskState state;

    TaskSnapshotRecord(UUID id, String title, TaskState state) {
        this.id = id;
        this.title = title;
        this.state = state;
    }
}
~~~

DTO lưu trữ nên có phạm vi nhỏ, trường rõ ràng và ít phụ thuộc vào lớp nghiệp vụ đang thay đổi. Repository chuyển đổi từ mô hình trong bộ nhớ sang DTO trước khi ghi và chuyển đổi ngược sau khi đọc.

Cách tách này giúp ứng dụng thay đổi service, cache hoặc framework mà không nhất thiết phải thay đổi định dạng dữ liệu đã lưu.

## 6. Đọc dữ liệu và kiểm tra kiểu đối tượng

readObject() trả về Object vì dữ liệu có thể chứa nhiều loại đối tượng. Ứng dụng nên kiểm tra kiểu gốc trước khi ép kiểu:

~~~java
static TaskSnapshotRecord loadTask(Path path)
        throws IOException, ClassNotFoundException {
    try (ObjectInputStream in = new ObjectInputStream(
            new BufferedInputStream(Files.newInputStream(path)))) {

        Object value = in.readObject();
        if (!(value instanceof TaskSnapshotRecord)) {
            throw new IOException("Tệp không chứa TaskSnapshotRecord");
        }
        return (TaskSnapshotRecord) value;
    }
}
~~~

Việc kiểm tra kiểu sau readObject() giúp phát hiện tệp không đúng loại dữ liệu mà repository mong đợi. Tuy nhiên, kiểm tra này xảy ra sau khi quá trình deserialization đã tạo các đối tượng trong đồ thị. Vì vậy, nó không thay thế bộ lọc an toàn trước khi đọc.

Cũng cần xử lý các lỗi có thể gặp:

| Lỗi | Nguyên nhân thường gặp |
| --- | --- |
| FileNotFoundException hoặc NoSuchFileException | Tệp chưa tồn tại hoặc đường dẫn sai |
| EOFException | Tệp rỗng, bị cắt cụt hoặc luồng kết thúc bất thường |
| StreamCorruptedException | Header hoặc cấu trúc serialization không hợp lệ |
| ClassNotFoundException | Không tìm thấy lớp được ghi trong stream |
| InvalidClassException | serialVersionUID hoặc cấu trúc lớp không tương thích |
| OptionalDataException | Dữ liệu primitive xuất hiện ở vị trí mà ứng dụng đang chờ object, hoặc stream kết thúc theo cách không mong đợi |
| NotSerializableException | Đồ thị có đối tượng không thể tuần tự hóa |
| InvalidObjectException | Đối tượng bị từ chối trong quá trình xác thực khi đọc |

Không nên bắt mọi lỗi rồi trả về một đối tượng rỗng mặc định. Làm vậy có thể biến lỗi dữ liệu thành trạng thái hợp lệ giả và khiến ứng dụng ghi đè dữ liệu tốt bằng dữ liệu rỗng.

## 7. Xác thực bất biến khi đọc lại

Serialization không bảo đảm đối tượng sau khi đọc thỏa mãn mọi quy tắc nghiệp vụ. Dữ liệu có thể đến từ một phiên bản cũ, bị hỏng hoặc được tạo bởi mã khác.

Một lớp có thể định nghĩa readObject() để gọi defaultReadObject() rồi kiểm tra bất biến:

~~~java
import java.io.IOException;
import java.io.InvalidObjectException;
import java.io.ObjectInputStream;
import java.io.Serializable;
import java.util.UUID;

final class ValidatedTaskRecord implements Serializable {
    private static final long serialVersionUID = 1L;

    private UUID id;
    private String title;

    private void readObject(ObjectInputStream in)
            throws IOException, ClassNotFoundException {
        in.defaultReadObject();

        if (id == null) {
            throw new InvalidObjectException("Thiếu mã công việc");
        }
        if (title == null || title.trim().isEmpty()) {
            throw new InvalidObjectException("Tiêu đề không hợp lệ");
        }
    }
}
~~~

readObject() là hook riêng tư mà serialization gọi trong quá trình khôi phục đối tượng. defaultReadObject() thực hiện việc đọc các trường mặc định. Sau đó, lớp có thể xác thực hoặc khởi tạo lại dữ liệu dẫn xuất.

Không nên đặt các thao tác có tác động bên ngoài vào readObject(), chẳng hạn gửi mạng, cập nhật cơ sở dữ liệu hoặc ghi tệp khác. Việc đọc dữ liệu nên có thể kiểm soát, kiểm thử và không tạo side effect bất ngờ.

Một lưu ý quan trọng: với các lớp Serializable thông thường, constructor của chính lớp đó không được chạy theo cách khởi tạo instance thông thường khi deserialization. Constructor không tham số của lớp cha đầu tiên không triển khai Serializable mới được gọi. Vì vậy, không thể dựa vào constructor thông thường để bảo đảm mọi bất biến. Cần xác thực trong hook đọc hoặc dùng cơ chế xác thực đối tượng phù hợp.

## 8. Tùy chỉnh quá trình ghi và đọc

Khi cần thay đổi cách lưu trường, lớp có thể định nghĩa writeObject() và readObject():

~~~java
import java.io.IOException;
import java.io.InvalidObjectException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

private void writeObject(ObjectOutputStream out) throws IOException {
    out.defaultWriteObject();
    out.writeInt(1); // phiên bản phần dữ liệu tùy chỉnh
}

private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException {
    in.defaultReadObject();

    int customVersion = in.readInt();
    if (customVersion != 1) {
        throw new InvalidObjectException("Phiên bản dữ liệu tùy chỉnh không hỗ trợ");
    }
}
~~~

Các hook này phải tuân theo cùng một thứ tự ghi và đọc. Nếu writeObject() ghi thêm primitive hoặc object sau defaultWriteObject(), readObject() phải đọc chúng theo đúng thứ tự tương ứng.

Một số trường hợp sử dụng:

- Ghi một biểu diễn thay thế thay vì trường nội bộ.
- Bỏ qua cache và tái tạo sau khi đọc.
- Mã hóa hoặc biến đổi một phần dữ liệu theo chính sách riêng.
- Kiểm tra và từ chối trạng thái không hợp lệ.

Tùy chỉnh serialization làm tăng trách nhiệm tương thích. Khi định dạng đã được sử dụng để lưu dữ liệu lâu dài, mọi thay đổi trong writeObject()/readObject() cần được kiểm thử với các tệp đã tạo từ phiên bản trước.

Nếu cần thay thế đối tượng được ghi bằng một biểu diễn khác, có thể tìm hiểu writeReplace()/readResolve(). Nếu cần tự định nghĩa toàn bộ cách ghi và đọc trạng thái, có thể xem xét Externalizable; lớp Externalizable phải cung cấp constructor public không tham số và triển khai writeExternal()/readExternal(). Đây là các cơ chế nâng cao; chỉ nên dùng khi có yêu cầu rõ và có bộ kiểm thử tương thích.

## 9. Rủi ro bảo mật khi deserialization

Không được coi tệp serialization là dữ liệu an toàn chỉ vì nó nằm trong thư mục ứng dụng. Nếu người dùng, tiến trình khác hoặc nguồn tải về có thể thay đổi tệp, nội dung đó có thể điều khiển những lớp được tạo trong quá trình đọc.

Deserialization có thể gọi logic đặc biệt trong các lớp, chẳng hạn readObject(), readResolve() hoặc các hook liên quan. Một đồ thị đối tượng được tạo có chủ đích có thể kích hoạt hành vi ngoài dự kiến trong một số thư viện hoặc lớp trên classpath. Đây là lý do Java serialization có lịch sử nhiều lỗ hổng liên quan đến gadget chains.

Các nguyên tắc an toàn:

- Không deserialize dữ liệu từ nguồn không tin cậy.
- Không dùng một ObjectInputStream không có giới hạn cho dữ liệu do người dùng tải lên.
- Chỉ cho phép các lớp cần thiết bằng allowlist cụ thể.
- Giới hạn độ sâu đồ thị, số tham chiếu, kích thước luồng và độ dài mảng.
- Giữ các DTO đơn giản, tránh hook có side effect.
- Cập nhật JDK và thư viện có liên quan.
- Nếu cần trao đổi dữ liệu với bên ngoài, ưu tiên định dạng có schema và parser kiểm soát được.

### 9.1. Dùng ObjectInputFilter

ObjectInputFilter có từ Java 9, cho phép kiểm soát các lớp và giới hạn tài nguyên trong lúc deserialization.

Ví dụ minh họa allowlist cho một mô hình snapshot cụ thể:

~~~java
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.IOException;
import java.io.Serializable;
import java.nio.file.Files;
import java.nio.file.Path;

final class TaskSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private final long generation;
    private final TaskSnapshotRecord[] records;

    TaskSnapshot(long generation, TaskSnapshotRecord[] records) {
        this.generation = generation;
        this.records = records.clone();
    }
}

static TaskSnapshot loadSnapshot(Path path)
        throws IOException, ClassNotFoundException {
    try (ObjectInputStream in = new ObjectInputStream(Files.newInputStream(path))) {
        in.setObjectInputFilter(info -> {
            if (info.depth() > 20
                    || info.references() > 100_000
                    || info.streamBytes() > 20_000_000
                    || info.arrayLength() > 1_000_000) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }

            if (type == TaskSnapshot.class
                    || type == TaskSnapshotRecord.class
                    || type == TaskSnapshotRecord[].class
                    || type == String.class
                    || type == java.util.UUID.class
                    || type == TaskState.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }

            return ObjectInputFilter.Status.REJECTED;
        });

        Object value = in.readObject();
        if (!(value instanceof TaskSnapshot snapshot)) {
            throw new IOException("Sai kiểu snapshot");
        }
        return snapshot;
    }
}
~~~

Ví dụ giả định các lớp TaskSnapshot, TaskSnapshotRecord và TaskState là các DTO/enum mà ứng dụng kiểm soát. Allowlist thực tế phải khớp chính xác đồ thị đối tượng được ghi; nếu thêm một kiểu trường mới, filter cần được xem xét và kiểm thử cùng migration.

Các giới hạn trong ví dụ là giá trị minh họa, phải điều chỉnh theo kích thước dữ liệu hợp lệ của ứng dụng. ObjectInputFilter không biến một định dạng không tin cậy thành an toàn tuyệt đối; chỉ cho phép lớp đã được kiểm tra, giới hạn tài nguyên và tránh các lớp có hành vi deserialization nguy hiểm.

## 10. Lưu snapshot nguyên tử bằng tệp tạm

Không nên ghi trực tiếp một snapshot quan trọng vào tệp đang được dùng. Nếu tiến trình dừng giữa writeObject(), tệp có thể chứa một stream chưa hoàn chỉnh. Lần khởi động tiếp theo có thể gặp EOFException hoặc StreamCorruptedException.

Một mẫu tốt hơn là ghi vào tệp tạm cùng thư mục, đóng stream, sau đó công bố bằng move nguyên tử:

~~~java
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.ObjectOutputStream;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void saveSnapshot(Path target, Object snapshot) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();

    if (parent == null) {
        throw new IOException("Không xác định được thư mục cha");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(
            parent, ".snapshot-", ".tmp");
    boolean published = false;

    try {
        try (ObjectOutputStream out = new ObjectOutputStream(
                new BufferedOutputStream(Files.newOutputStream(
                        temporary,
                        StandardOpenOption.WRITE,
                        StandardOpenOption.TRUNCATE_EXISTING)))) {
            out.writeObject(snapshot);
        }

        Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Hệ thống tệp không hỗ trợ công bố nguyên tử", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

Tệp tạm được đặt trong cùng thư mục để tránh khác hệ thống tệp khi move. ObjectOutputStream được đóng trước khi công bố, giúp hoàn tất phần dữ liệu đang nằm trong buffer.

Có một giới hạn cần lưu ý: khi dùng ATOMIC_MOVE, các tùy chọn move khác có thể bị bỏ qua và hành vi nếu đích đã tồn tại phụ thuộc provider. Vì vậy, việc thay thế nguyên tử một snapshot đã có cần được kiểm thử trên hệ điều hành và hệ thống tệp triển khai. Nếu cần tránh phụ thuộc vào thay thế tên đã tồn tại, có thể ghi snapshot theo tên generation duy nhất rồi cập nhật một manifest/con trỏ phiên bản bằng giao thức đã kiểm thử.

Atomic move bảo đảm cách công bố tên tệp theo khả năng của provider; nó không tự bảo đảm nội dung đã bền vững qua mất điện. Nếu yêu cầu durability mạnh, cần đồng bộ nội dung tệp tạm bằng FileChannel.force(true) trước khi move và xem xét đồng bộ metadata thư mục sau move bằng cơ chế phù hợp nền tảng.

## 11. ObjectOutputStream và việc ghi nhiều đối tượng

Một ObjectOutputStream ghi header stream khi được tạo. Một ObjectInputStream tương ứng đọc header đó khi mở.

Nếu mỗi lần append lại tạo một ObjectOutputStream mới trên cùng tệp, mỗi stream mới sẽ ghi thêm một header. Một ObjectInputStream thông thường không tự coi header thứ hai là một đối tượng tiếp theo; nó có thể báo StreamCorruptedException.

Không nên dùng mẫu sau để append nhiều lần:

~~~java
try (ObjectOutputStream out = new ObjectOutputStream(
        Files.newOutputStream(path, StandardOpenOption.CREATE,
                StandardOpenOption.APPEND))) {
    out.writeObject(record);
}
~~~

Nếu cần ghi nhiều đối tượng trong cùng một phiên stream, hãy giữ một ObjectOutputStream và ghi tuần tự nhiều đối tượng:

~~~java
try (ObjectOutputStream out = new ObjectOutputStream(
        Files.newOutputStream(path))) {
    for (TaskSnapshotRecord record : records) {
        out.writeObject(record);
    }
}
~~~

ObjectInputStream đọc các đối tượng theo cùng thứ tự bằng nhiều lần gọi readObject(). Ứng dụng cần có cách xác định số bản ghi hoặc ranh giới kết thúc đáng tin cậy. Không nên coi mọi EOFException là kết thúc bình thường, vì EOF giữa một object cũng có thể là dấu hiệu tệp bị cắt cụt.

### 11.1. Handle table và reset()

ObjectOutputStream theo dõi các đối tượng đã ghi bằng handle để bảo toàn quan hệ tham chiếu và tránh ghi lặp cùng một đối tượng nhiều lần. Nếu một instance đã được ghi rồi bị thay đổi, gọi writeObject() lại trên cùng instance có thể chỉ ghi tham chiếu đến bản đã ghi trước đó.

Ví dụ:

~~~java
import java.io.IOException;
import java.io.ObjectOutputStream;
import java.io.Serializable;
import java.nio.file.Files;
import java.nio.file.Path;

final class MutableSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;
    private long generation;

    MutableSnapshot(long generation) {
        this.generation = generation;
    }

    void updateGeneration(long generation) {
        this.generation = generation;
    }
}

final class SerializationExample {
    static void writeVersions(Path path) throws IOException {
        MutableSnapshot snapshot = new MutableSnapshot(1);
        try (ObjectOutputStream out = new ObjectOutputStream(
                Files.newOutputStream(path))) {
            out.writeObject(snapshot);

            snapshot.updateGeneration(2);
            out.reset();
            out.writeObject(snapshot);
        }
    }
}
~~~

reset() ghi một dấu reset vào stream và xóa bảng handle, để các đối tượng tiếp theo được tuần tự hóa như một trạng thái mới. Nó cũng giúp tránh bảng handle giữ tham chiếu đến quá nhiều đối tượng trong một stream dài.

reset() không tạo một header stream mới và không tự cung cấp framing, checksum hoặc giao dịch cho từng bản ghi. Nếu cần append qua nhiều lần chạy ứng dụng, hãy thiết kế định dạng record có framing rõ ràng, ví dụ độ dài + payload + checksum, hoặc lưu từng snapshot/record thành tệp riêng. Cần có quy tắc phục hồi cho record cuối bị ghi dở.

### 11.2. Điều phối writer đồng thời

ObjectOutputStream giữ trạng thái nội bộ như bảng handle và trạng thái stream. Không nên để nhiều luồng cùng gọi writeObject(), reset() hoặc các phương thức ghi trên một stream nếu không có đồng bộ. Hai tiến trình cũng không nên cùng mở và ghi vào một tệp serialization mà không có giao thức khóa.

Một lựa chọn đơn giản là dùng một writer duy nhất nhận các yêu cầu qua hàng đợi. Nếu cần nhiều luồng trong cùng JVM, có thể khóa toàn bộ thao tác ghi một bản ghi, bao gồm cả reset() nếu nó thuộc cùng giao thức. Nếu nhiều tiến trình cùng cập nhật, cần khóa liên tiến trình và quy tắc commit ở cấp tệp. Khóa chỉ có tác dụng khi mọi writer đều tuân thủ cùng giao thức.

## 12. Tương thích dữ liệu khi nâng cấp ứng dụng

Một tệp ObjectOutputStream phụ thuộc vào các lớp đã tồn tại khi nó được ghi. Khi ứng dụng thay đổi, có thể gặp các vấn đề:

- Đổi tên class hoặc package khiến ObjectInputStream không tìm thấy lớp cũ.
- Thay đổi serialVersionUID khiến dữ liệu bị từ chối.
- Đổi kiểu trường có thể làm cấu trúc không tương thích.
- Thay đổi quan hệ kế thừa có thể ảnh hưởng quá trình đọc.
- Enum bị xóa hoặc đổi tên hằng có thể khiến dữ liệu cũ không khôi phục được.
- Một trường cũ vẫn đọc được nhưng ý nghĩa nghiệp vụ đã thay đổi.

Nên duy trì bộ dữ liệu kiểm thử được tạo bởi các phiên bản ứng dụng trước. Mỗi lần thay đổi lớp lưu trữ, hãy thử đọc các fixture cũ, kiểm tra bất biến và xác minh kết quả migration.

Nếu cần chuyển đổi dữ liệu, có thể:

1. Đọc phiên bản cũ bằng một lớp tương thích.
2. Chuyển đổi sang DTO/schema hiện tại trong bộ nhớ.
3. Kiểm tra bất biến và các quan hệ tham chiếu.
4. Ghi phiên bản mới vào tệp tạm.
5. Xác minh và công bố snapshot mới.
6. Chỉ xóa bản cũ sau khi đã backup và xác nhận bản mới đọc được.

Không nên thay đổi class cũ rồi giả định dữ liệu cũ sẽ tự chuyển đổi chính xác chỉ vì đã giữ serialVersionUID.

## 13. ObjectOutputStream có phù hợp với dữ liệu lâu dài không?

Ưu điểm và hạn chế cần được cân nhắc:

| Tiêu chí | ObjectOutputStream |
| --- | --- |
| Tốc độ phát triển ban đầu | Nhanh nếu mô hình Java đã có Serializable |
| Bảo toàn đồ thị tham chiếu | Có hỗ trợ tham chiếu lặp và chu trình |
| Đọc/ghi kiểu Java | Thuận tiện, không cần tự ánh xạ từng trường |
| Khả năng đọc ngoài Java | Rất hạn chế; định dạng gắn với serialization của Java |
| Tương thích lâu dài | Phụ thuộc class name, serialVersionUID và quy tắc evolution |
| Kiểm tra nội dung bằng công cụ | Khó hơn định dạng văn bản hoặc schema công khai |
| An toàn khi đọc dữ liệu không tin cậy | Rủi ro cao nếu không có filter và allowlist |
| Migration dữ liệu | Cần lớp tương thích và quy trình chuyển đổi |
| Ghi cập nhật một trường | Không thuận tiện; thường phải ghi lại đối tượng/đồ thị |
| Tạo snapshot nội bộ | Có thể phù hợp nếu đồ thị nhỏ, được kiểm soát và có kiểm thử |

ObjectOutputStream có thể phù hợp cho cache, snapshot nội bộ ngắn hạn hoặc công cụ Java do cùng một đội kiểm soát. Nó thường không phải lựa chọn tốt cho dữ liệu nghiệp vụ cần tồn tại nhiều năm, cần trao đổi với hệ thống khác hoặc cần migration độc lập với cấu trúc class.

### So sánh với định dạng tường minh

| Nhu cầu | Hướng cân nhắc |
| --- | --- |
| Snapshot Java nội bộ, thời gian sống ngắn | ObjectOutputStream có thể đủ nếu kiểm soát lớp và phiên bản |
| Cấu hình hoặc dữ liệu cần đọc bằng mắt | JSON, YAML hoặc định dạng văn bản có schema/quy ước |
| Bản ghi nhị phân ổn định, cần kiểm soát byte | Định dạng nhị phân tự định nghĩa có version, length và checksum |
| Trao đổi nhiều ngôn ngữ | JSON, Protocol Buffers, CBOR hoặc định dạng có schema tương ứng |
| Dữ liệu có truy vấn, cập nhật từng bản ghi và giao dịch | Cân nhắc cơ sở dữ liệu |

Không có định dạng nào phù hợp mọi trường hợp. Cần chọn dựa trên vòng đời dữ liệu, khả năng migration, yêu cầu bảo mật, công cụ vận hành và nhu cầu tích hợp.

## 14. Kích thước, hiệu năng và bộ nhớ

Serialization mặc định có thể ghi nhiều metadata như class descriptor, tên trường, handle và thông tin kiểu. Với đồ thị lớn hoặc nhiều đối tượng nhỏ, phần metadata có thể chiếm tỷ lệ đáng kể.

Một số yếu tố ảnh hưởng:

- Số lượng đối tượng và độ sâu đồ thị.
- Số tham chiếu lặp lại.
- Kích thước chuỗi, mảng và collection.
- Số trường và kiểu trường trong các lớp.
- Việc dùng custom serialization.
- Số đối tượng được giữ trong handle table của một stream dài.

Không nên giả định serialization luôn nhỏ hơn JSON hoặc luôn nhanh hơn một định dạng khác. Hãy đo trên dữ liệu đại diện và so sánh cả thời gian CPU, dung lượng tệp, heap và thời gian khôi phục.

Với snapshot lớn, tránh tạo thêm nhiều bản sao toàn bộ đồ thị trong bộ nhớ. Nếu dữ liệu quá lớn để nạp toàn bộ vào heap, hãy cân nhắc chia thành record/segment, streaming theo định dạng có framing hoặc dùng hệ thống lưu trữ hỗ trợ truy cập từng phần.

## 15. Backup, checksum và phục hồi

Một tệp serialization có thể được ghi dở hoặc bị hỏng do lỗi thiết bị, tiến trình dừng hoặc thao tác thủ công. Khi khởi động, ứng dụng nên:

1. Kiểm tra tệp có tồn tại và có kích thước nằm trong giới hạn.
2. Đọc bằng ObjectInputStream có filter phù hợp.
3. Xác minh kiểu gốc và phiên bản dữ liệu.
4. Kiểm tra bất biến của toàn bộ snapshot.
5. Kiểm tra checksum nếu định dạng bên ngoài có lưu checksum.
6. Nếu bản hiện tại không hợp lệ, thử backup đã được xác minh theo chính sách.
7. Ghi log rõ nguồn phục hồi và không âm thầm thay thế bản tốt bằng dữ liệu rỗng.

ObjectOutputStream không tự thêm checksum ứng dụng để xác minh tính toàn vẹn nghiệp vụ. Nếu cần phát hiện hỏng byte, có thể lưu checksum bên ngoài hoặc dùng envelope riêng chứa version, length, payload và checksum. Checksum phát hiện thay đổi ngoài dự kiến nhưng không chống được người cố ý sửa cả dữ liệu và checksum; xác thực chống giả mạo cần HMAC hoặc chữ ký số với quản lý khóa phù hợp.

Backup cần được kiểm tra khả năng đọc định kỳ. Một bản sao tệp tồn tại trên đĩa chưa chứng minh rằng ObjectInputStream có thể đọc và dựng lại dữ liệu hợp lệ.

## 16. Kiểm thử serialization và deserialization

Một bộ kiểm thử hữu ích nên có các nhóm sau:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Ghi và đọc một DTO hợp lệ | Các trường và quan hệ tham chiếu được giữ đúng |
| Đồ thị có tham chiếu lặp hoặc chu trình | Quan hệ object identity được khôi phục theo mong đợi |
| Đồ thị có đối tượng không Serializable | Ghi thất bại rõ bằng NotSerializableException |
| Trường transient | Không được ghi mặc định và được tái tạo đúng |
| Thay đổi lớp với serialVersionUID khác | Phát hiện InvalidClassException |
| Đọc fixture từ phiên bản cũ | Migration hoặc tương thích cho kết quả đúng |
| Tệp rỗng hoặc bị cắt cụt | Phát hiện lỗi, không coi dữ liệu rỗng là snapshot hợp lệ |
| Tệp có kiểu gốc không mong đợi | Từ chối sau khi đọc và trước khi sử dụng |
| Dữ liệu vượt ObjectInputFilter | Bị từ chối theo giới hạn |
| Đồ thị quá sâu hoặc quá lớn | Filter chặn trước khi tiêu thụ tài nguyên quá mức |
| Dừng tiến trình khi ghi | Tệp hiện hành vẫn có bản tốt nếu dùng temp + publish |
| Atomic move không được hỗ trợ | Báo lỗi và giữ trạng thái phục hồi được |
| Backup và restore | Bản phục hồi đọc được và thỏa mãn bất biến |

Nên giữ fixture serialization của ít nhất các phiên bản còn nằm trong thời hạn hỗ trợ. Khi thay đổi DTO, chạy kiểm thử đọc fixture cũ để phát hiện lỗi tương thích trước khi phát hành.

## 17. Quy trình lựa chọn và triển khai

Có thể đánh giá ObjectOutputStream theo trình tự:

1. **Xác định vòng đời dữ liệu:** dữ liệu chỉ dùng làm cache tạm hay là dữ liệu nghiệp vụ cần giữ lâu dài?
2. **Xác định phạm vi Java:** chỉ cùng ứng dụng Java hay cần trao đổi với hệ thống khác?
3. **Tách DTO:** chỉ đưa các trường nghiệp vụ cần lưu vào đồ thị serialization.
4. **Kiểm tra Serializable:** mọi kiểu trong đồ thị đều được kiểm soát và có thể đọc lại.
5. **Đặt serialVersionUID:** quản lý tương thích ở cấp lớp.
6. **Thiết kế schema/migration:** xác định cách xử lý dữ liệu cũ khi cấu trúc thay đổi.
7. **Thiết lập bảo mật:** không đọc nguồn không tin cậy; dùng ObjectInputFilter allowlist và giới hạn tài nguyên.
8. **Ghi an toàn:** ghi tệp tạm, đóng stream, xác minh và công bố theo giao thức phù hợp.
9. **Kiểm soát độ bền:** đồng bộ dữ liệu nếu hợp đồng lưu trữ yêu cầu và kiểm tra giới hạn của nền tảng.
10. **Backup và phục hồi:** giữ fixture cũ, kiểm tra checksum và diễn tập restore.
11. **Đo hiệu năng:** so sánh kích thước, thời gian ghi/đọc và heap với định dạng tường minh.

Nếu không thể duy trì các lớp cũ, không kiểm soát được nguồn dữ liệu đầu vào hoặc cần đọc dữ liệu lâu dài qua nhiều ngôn ngữ, hãy chọn định dạng có schema tường minh ngay từ đầu.

## 18. Checklist trước khi dùng ObjectOutputStream trong repository

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Đối tượng gốc có Serializable không? | Có khai báo và serialVersionUID rõ ràng |
| Toàn bộ đồ thị có kiểm soát không? | Không chứa service, thread, stream, lock hoặc tài nguyên sống |
| Có trường static/transient không? | Đã hiểu trường nào không được ghi mặc định |
| Có bất biến cần kiểm tra khi đọc không? | Có readObject hoặc bước validate sau khi đọc |
| Có filter khi deserialization không? | Allowlist lớp và giới hạn tài nguyên |
| Dữ liệu có cần tương thích lâu dài không? | Có fixture, migration và chính sách schema |
| Có ghi đè trực tiếp tệp hiện hành không? | Dùng tệp tạm và công bố theo giao thức phù hợp |
| Có append nhiều lần không? | Không tạo header ObjectOutputStream mới một cách tùy tiện |
| Có ghi lặp cùng instance trong stream dài không? | Hiểu handle table và thời điểm dùng reset() |
| Có cần kiểm tra toàn vẹn không? | Có checksum hoặc envelope phù hợp |
| Có backup và restore test không? | Đã thử đọc lại bản backup |
| Định dạng có phù hợp vòng đời dữ liệu không? | Đã so sánh với JSON, định dạng nhị phân có schema hoặc database |

ObjectOutputStream giúp lưu một đồ thị đối tượng Java nhanh chóng, nhưng sự tiện lợi ban đầu đi kèm sự phụ thuộc vào cấu trúc lớp và rủi ro khi đọc dữ liệu. Chỉ nên dùng nó khi phạm vi lớp, nguồn dữ liệu, phiên bản và vòng đời lưu trữ được kiểm soát. Với dữ liệu nghiệp vụ dài hạn, định dạng tường minh có schema và quy trình migration thường giúp việc vận hành, kiểm tra và phục hồi dễ dự đoán hơn.
