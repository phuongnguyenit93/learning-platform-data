# Đánh giá tương thích và rủi ro khi đọc lại đối tượng Java

Java Serialization cho phép ghi một đồ thị đối tượng ra luồng byte bằng **ObjectOutputStream** và dựng lại đồ thị đó bằng **ObjectInputStream**. Cách này thuận tiện khi một ứng dụng Java cần lưu nhanh trạng thái của các đối tượng và đọc lại ở lần chạy sau. Tuy nhiên, dữ liệu đã tuần tự hóa gắn chặt với tên lớp, cấu trúc lớp, kiểu trường và quy tắc của Java Serialization.

Một tệp được ghi hôm nay có thể được đọc bởi phiên bản ứng dụng sau nhiều tháng hoặc nhiều năm. Trong thời gian đó, lớp có thể đổi tên, thêm trường, đổi kiểu dữ liệu, thay đổi quan hệ kế thừa hoặc thay đổi logic kiểm tra dữ liệu. Ngoài vấn đề tương thích, việc đọc đối tượng từ tệp còn có rủi ro bảo mật vì quá trình giải tuần tự hóa có thể tạo đối tượng và kích hoạt logic trong các lớp trên classpath.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Khi dùng Java Serialization, cần quản lý phiên bản, xác thực bất biến của đối tượng, giới hạn kiểu được phép đọc và có chiến lược di trú dữ liệu cũ. Với dữ liệu cần tồn tại lâu dài hoặc trao đổi giữa nhiều ngôn ngữ, một định dạng bản ghi có schema tường minh thường dễ quản lý hơn.

## 1. Java Serialization lưu những gì?

Một lớp muốn tham gia cơ chế tuần tự hóa mặc định thường triển khai **Serializable**:

~~~java
import java.io.Serializable;

public final class UserRecord implements Serializable {
    private static final long serialVersionUID = 1L;

    private String id;
    private String displayName;
    private long revision;

    public UserRecord(String id, String displayName, long revision) {
        this.id = id;
        this.displayName = displayName;
        this.revision = revision;
    }
}
~~~

Có thể ghi đối tượng bằng **ObjectOutputStream**:

~~~java
import java.io.IOException;
import java.io.ObjectOutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static void saveObject(Path file, UserRecord record) throws IOException {
    Files.createDirectories(file.toAbsolutePath().normalize().getParent());

    try (ObjectOutputStream output = new ObjectOutputStream(
            Files.newOutputStream(file))) {
        output.writeObject(record);
    }
}
~~~

Đọc lại đối tượng bằng **ObjectInputStream**:

~~~java
import java.io.IOException;
import java.io.ObjectInputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static UserRecord loadObject(Path file)
        throws IOException, ClassNotFoundException {
    try (ObjectInputStream input = new ObjectInputStream(
            Files.newInputStream(file))) {
        Object value = input.readObject();

        if (!(value instanceof UserRecord)) {
            throw new IOException("Tệp không chứa UserRecord");
        }
        return (UserRecord) value;
    }
}
~~~

Ví dụ đọc này chỉ minh họa luồng cơ bản. Trong ứng dụng thật, không nên gọi **readObject** trên dữ liệu không đáng tin cậy trước khi thiết lập bộ lọc giải tuần tự hóa và chính sách xác thực phù hợp.

Java Serialization ghi một **đồ thị đối tượng**, không chỉ một đối tượng riêng lẻ. Các trường không phải static và không phải transient của một đối tượng Serializable được xem xét để ghi; các đối tượng được tham chiếu có thể tiếp tục được ghi đệ quy. Cơ chế này giữ được quan hệ tham chiếu, kể cả khi hai trường cùng trỏ tới một đối tượng hoặc đồ thị có chu trình.

Nếu đồ thị chứa một đối tượng không Serializable mà không được xử lý riêng, thao tác ghi có thể thất bại với **NotSerializableException**. Những tài nguyên như socket, thread, file handle, connection hoặc cache thường không nên được lưu trực tiếp; chúng cần được đánh dấu transient và khởi tạo lại khi đọc.

## 2. Vì sao dữ liệu tuần tự hóa phụ thuộc vào phiên bản lớp?

Luồng Serialization chứa tên lớp và thông tin mô tả các trường được tuần tự hóa. Khi đọc, JVM cần tìm lớp tương ứng trên classpath và so sánh mô tả trong luồng với lớp hiện tại.

Những thay đổi sau có thể ảnh hưởng đến khả năng đọc dữ liệu cũ:

- Đổi tên lớp hoặc chuyển lớp sang package khác.
- Thay đổi kiểu của một trường đã được tuần tự hóa.
- Thay đổi cấu trúc lớp cha hoặc chuỗi kế thừa.
- Thay đổi lớp từ Serializable sang không Serializable hoặc ngược lại.
- Thay đổi các thành phần cấu trúc làm thay đổi serialVersionUID mặc định.
- Thay đổi logic nghiệp vụ khiến dữ liệu cũ không còn thỏa mãn bất biến mới.

Nếu lớp không khai báo **serialVersionUID**, Java tính giá trị mặc định từ một số đặc điểm cấu trúc của lớp. Một thay đổi tưởng như nhỏ, chẳng hạn thay đổi phương thức hoặc chữ ký thành phần, có thể làm giá trị mặc định khác đi. Khi UID trong luồng không khớp UID của lớp hiện tại, quá trình đọc thường thất bại với **InvalidClassException**.

Với lớp Serializable được lưu lâu dài, nên khai báo UID tường minh:

~~~java
private static final long serialVersionUID = 1L;
~~~

Giá trị này là định danh phiên bản tương thích của lớp theo cơ chế Serialization. Nó không phải số phiên bản schema nghiệp vụ, không tự chuyển đổi dữ liệu và cũng không chứng minh nội dung tệp hợp lệ.

Không nên giữ UID không đổi một cách máy móc sau mọi thay đổi. Cần đánh giá thay đổi có tương thích hay không, viết logic di trú nếu cần và kiểm thử với dữ liệu được tạo bởi phiên bản cũ.

## 3. Những thay đổi lớp thường tương thích và không tương thích

Quy tắc tương thích của Java Serialization phụ thuộc cả UID, tên trường, kiểu trường và cấu trúc kế thừa. Bảng dưới đây là hướng dẫn khái quát cho lớp Serializable thông thường khi UID được giữ phù hợp:

| Thay đổi lớp | Hành vi thường gặp khi đọc luồng cũ | Lưu ý |
|---|---|---|
| Thêm trường mới | Trường mới nhận giá trị mặc định nếu luồng cũ không có trường đó | String và object là null; số là 0; boolean là false |
| Bỏ trường cũ | Dữ liệu của trường không còn trong lớp hiện tại thường bị bỏ qua | Kiểm tra xem logic mới có còn cần giá trị đó không |
| Thêm hoặc bỏ phương thức | Thường không ảnh hưởng dữ liệu trường trực tiếp | Có thể làm UID mặc định thay đổi nếu không khai báo UID |
| Đổi tên trường | Trường mới không tự nhận dữ liệu của tên cũ | Cần ánh xạ hoặc di trú tường minh |
| Đổi kiểu trường | Có thể gây lỗi không tương thích kiểu | Không giả định Java tự chuyển kiểu |
| Đổi tên lớp hoặc package | Lớp trong luồng không còn khớp tên lớp hiện tại | Cần lớp tương thích, cơ chế thay thế hoặc di trú |
| Thay đổi hệ thống kế thừa | Có thể làm cấu trúc dữ liệu tuần tự hóa không tương thích | Cần kiểm thử theo đúng chuỗi lớp cha |
| Bỏ Serializable | Lớp hiện tại không còn đáp ứng hợp đồng đọc dữ liệu cũ | Thường cần công cụ chuyển đổi riêng |

Khi một trường mới được thêm vào, dữ liệu cũ không chứa trường đó nên Java gán giá trị mặc định. Nếu nghiệp vụ cần giá trị khác, ứng dụng phải phát hiện trường thiếu hoặc giá trị mặc định mang ý nghĩa “chưa có” rồi chuyển đổi.

Ví dụ, phiên bản mới thêm trường **status**:

~~~java
public final class UserRecord implements Serializable {
    private static final long serialVersionUID = 1L;

    private String id;
    private String displayName;
    private long revision;
    private String status;

    // Constructor và các phương thức khác.
}
~~~

Khi đọc dữ liệu được ghi bởi phiên bản trước chưa có trường status, giá trị của status sẽ là null. Ứng dụng phải quyết định giá trị thay thế, chẳng hạn ACTIVE, INACTIVE hoặc trạng thái cần rà soát. Không nên để giá trị null tự lan vào logic nghiệp vụ nếu trường này nay đã bắt buộc.

## 4. serialVersionUID không thay thế phiên bản dữ liệu

Có hai khái niệm cần tách biệt:

- **serialVersionUID:** giúp Java kiểm tra lớp đọc có tương thích với mô tả lớp trong luồng hay không.
- **schemaVersion hoặc formatVersion:** do ứng dụng định nghĩa để biết cấu trúc bản ghi đang dùng và chọn quy tắc chuyển đổi.

Ví dụ, tệp dữ liệu có thể chứa một header riêng:

~~~text
+----------------+----------------+-------------------+
| Magic          | Format version | Serialized payload|
+----------------+----------------+-------------------+
| FPR1           | 0003           | ...               |
+----------------+----------------+-------------------+
~~~

Header này là ví dụ về định dạng bao ngoài do ứng dụng quản lý. Java Serialization đã có header riêng cho luồng của nó; header ứng dụng giúp xác định định dạng kho dữ liệu, phiên bản migration hoặc thuật toán kiểm tra trước khi tạo ObjectInputStream.

Một thiết kế có version tường minh có thể thực hiện:

1. Đọc magic number để xác nhận đúng loại tệp.
2. Đọc format version.
3. Từ chối phiên bản tương lai chưa được hỗ trợ.
4. Chọn bộ đọc hoặc bước chuyển đổi tương ứng.
5. Xác thực nội dung sau khi giải tuần tự hóa.
6. Ghi lại theo định dạng hiện hành bằng quy trình cập nhật an toàn.

Không nên suy ra phiên bản nghiệp vụ chỉ từ UID. UID có thể được giữ nguyên trong nhiều lần bổ sung trường tương thích, trong khi format version cần tăng khi ý nghĩa dữ liệu hoặc quy tắc migration thay đổi.

## 5. transient, static và trạng thái cần khôi phục

Serialization mặc định không ghi các trường **static** và **transient**. Trường static thuộc về lớp, không phải trạng thái riêng của từng đối tượng. Trường transient thường dùng cho dữ liệu có thể tính lại hoặc tài nguyên không nên lưu.

~~~java
import java.io.Serializable;

public final class SessionRecord implements Serializable {
    private static final long serialVersionUID = 1L;

    private String userId;
    private transient String accessToken;
    private transient Object runtimeCache;
}
~~~

Sau khi đọc lại, **accessToken** và **runtimeCache** không tự được phục hồi. Ứng dụng cần quyết định:

- Khởi tạo lại giá trị có thể tái tạo.
- Lấy thông tin nhạy cảm từ kho bí mật hoặc dịch vụ xác thực.
- Để trường ở trạng thái chưa xác thực cho đến khi đăng nhập lại.
- Không phục hồi tài nguyên cũ như thread, socket hay file descriptor.

Không nên tuần tự hóa token, mật khẩu, khóa bí mật hoặc thông tin xác thực chỉ để tiện khôi phục phiên. Tệp có thể bị sao chép vào backup, log, thư mục tạm hoặc máy khác. Dữ liệu bí mật cần được quản lý bằng cơ chế bảo vệ riêng.

## 6. Constructor và bất biến của đối tượng khi giải tuần tự hóa

Một rủi ro quan trọng là constructor của lớp Serializable không chạy theo cách thông thường khi đối tượng được dựng lại. Java khôi phục trạng thái tuần tự hóa; constructor của lớp Serializable không được gọi. Constructor không tham số của lớp cha đầu tiên không Serializable mới được gọi theo quy tắc của cơ chế này. Nếu lớp cha đó không có constructor không tham số phù hợp, lớp con có thể không giải tuần tự hóa được.

Điều đó có nghĩa là kiểm tra trong constructor không đủ để bảo vệ đối tượng sau khi đọc. Một tệp cũ hoặc bị sửa có thể đưa vào giá trị mà constructor thông thường không chấp nhận.

Có thể dùng phương thức **readObject** để khôi phục trạng thái và kiểm tra trường:

~~~java
import java.io.IOException;
import java.io.InvalidObjectException;
import java.io.ObjectInputStream;
import java.io.Serializable;

public final class UserRecord implements Serializable {
    private static final long serialVersionUID = 1L;

    private String id;
    private String displayName;
    private long revision;

    public UserRecord(String id, String displayName, long revision) {
        validate(id, displayName, revision);
        this.id = id;
        this.displayName = displayName;
        this.revision = revision;
    }

    private void readObject(ObjectInputStream input)
            throws IOException, ClassNotFoundException {
        input.defaultReadObject();

        try {
            validate(id, displayName, revision);
        } catch (IllegalArgumentException ex) {
            InvalidObjectException invalid =
                new InvalidObjectException("Bản ghi người dùng không hợp lệ");
            invalid.initCause(ex);
            throw invalid;
        }
    }

    private static void validate(
            String id, String displayName, long revision) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã người dùng");
        }
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Thiếu tên hiển thị");
        }
        if (revision < 0) {
            throw new IllegalArgumentException("Revision không hợp lệ");
        }
    }
}
~~~

**defaultReadObject()** đọc các trường mặc định trước khi phương thức kiểm tra chúng. Nếu dữ liệu vi phạm bất biến, ném **InvalidObjectException** để từ chối đối tượng.

Đây là một lớp bảo vệ cho tính hợp lệ nghiệp vụ, không phải bộ lọc bảo mật thay thế ObjectInputFilter. Khi đồ thị có nhiều đối tượng tham chiếu lẫn nhau, có thể cần kiểm tra quan hệ giữa chúng sau khi toàn bộ đồ thị đã được dựng. **ObjectInputValidation** và **registerValidation** hỗ trợ đăng ký kiểm tra ở giai đoạn hoàn tất quá trình đọc đồ thị.

## 7. readResolve, writeReplace và serialization proxy

Java Serialization hỗ trợ các hook đặc biệt:

- **writeReplace():** thay đối tượng ban đầu bằng một đối tượng thay thế trước khi ghi.
- **readResolve():** thay đối tượng vừa đọc bằng một đối tượng khác sau khi dựng lại.
- **writeObject/readObject:** tùy biến cách ghi hoặc đọc trạng thái của lớp.
- **readObjectNoData():** xử lý trường hợp lớp hiện tại xuất hiện trong hệ thống phân cấp nhưng luồng không có dữ liệu tương ứng.

Các hook này hữu ích nhưng làm giao thức dữ liệu phức tạp hơn. Đặc biệt, **readResolve** có thể trả về một đối tượng có kiểu khác với đối tượng được đọc ban đầu. Không nên dùng nó như một cơ chế kiểm tra bảo mật chung.

Một kỹ thuật thường dùng để bảo vệ bất biến là **serialization proxy pattern**. Đối tượng thật chỉ cho phép đọc thông qua proxy chứa dữ liệu cần thiết; proxy gọi constructor hoặc factory để tạo đối tượng hợp lệ.

~~~java
import java.io.InvalidObjectException;
import java.io.ObjectInputStream;
import java.io.Serializable;

public final class AccountId implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String value;

    public AccountId(String value) {
        if (value == null || !value.matches("[A-Z0-9-]{1,40}")) {
            throw new IllegalArgumentException("AccountId không hợp lệ");
        }
        this.value = value;
    }

    public String value() {
        return value;
    }

    private Object writeReplace() {
        return new SerializationProxy(value);
    }

    private void readObject(ObjectInputStream input)
            throws InvalidObjectException {
        throw new InvalidObjectException("Phải đọc qua serialization proxy");
    }

    private static final class SerializationProxy implements Serializable {
        private static final long serialVersionUID = 1L;

        private final String value;

        private SerializationProxy(String value) {
            this.value = value;
        }

        private Object readResolve() {
            return new AccountId(value);
        }
    }
}
~~~

Trong ví dụ, đối tượng **AccountId** không được khôi phục trực tiếp. Khi ghi, nó thay bằng proxy. Khi đọc proxy, **readResolve** gọi constructor để kiểm tra định dạng mã. Cách này giúp tập trung việc tạo đối tượng hợp lệ vào constructor hoặc factory.

Serialization proxy làm dữ liệu phụ thuộc vào lớp proxy và quy tắc của nó. Nếu dùng ObjectInputFilter, allowlist phải cho phép lớp proxy cùng các kiểu dữ liệu mà proxy chứa. Nếu cần lưu lâu dài qua nhiều phiên bản, vẫn phải quản lý UID, kiểm thử dữ liệu cũ và có chiến lược migration.

## 8. Đổi tên hoặc ánh xạ trường cũ

Khi đổi tên trường, Java không tự hiểu rằng trường mới là phiên bản của trường cũ. Ví dụ, phiên bản cũ lưu **name**, còn phiên bản mới dùng **displayName**. Nếu chỉ đổi tên trường, dữ liệu cũ có thể không được ánh xạ như mong đợi.

Với lớp cần duy trì tương thích Serialization, có thể khai báo **serialPersistentFields** để định nghĩa tập trường logic trong luồng, sau đó dùng **GetField** và **PutField** để ánh xạ dữ liệu:

~~~java
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.ObjectStreamField;
import java.io.Serializable;

public final class UserRecord implements Serializable {
    private static final long serialVersionUID = 1L;

    private static final ObjectStreamField[] serialPersistentFields = {
        new ObjectStreamField("id", String.class),
        new ObjectStreamField("name", String.class)
    };

    private String id;
    private String displayName;

    private void writeObject(ObjectOutputStream output) throws IOException {
        ObjectOutputStream.PutField fields = output.putFields();
        fields.put("id", id);
        fields.put("name", displayName);
        output.writeFields();
    }

    private void readObject(ObjectInputStream input)
            throws IOException, ClassNotFoundException {
        ObjectInputStream.GetField fields = input.readFields();
        id = (String) fields.get("id", null);
        displayName = (String) fields.get("name", null);
    }
}
~~~

Ví dụ giữ tên trường serialized là **name** dù lớp hiện tại dùng **displayName**. Nhờ vậy, dữ liệu cũ và lớp mới có thể tiếp tục dùng cùng tên trường trong luồng.

Nếu cần đổi giao thức serialized thực sự, hãy cân nhắc hỗ trợ cả tên cũ và tên mới trong một giai đoạn chuyển đổi, ghi fixture của từng phiên bản và kiểm tra cả chiều đọc dữ liệu cũ lẫn ghi dữ liệu mới. Không nên đổi tên trường chỉ bằng cách đổi tên biến trong mã rồi kỳ vọng Java tự migration.

## 9. Externalizable cho quyền kiểm soát giao thức cao hơn

Một lớp triển khai **Externalizable** tự định nghĩa cách ghi và đọc bằng **writeExternal** và **readExternal**:

~~~java
import java.io.Externalizable;
import java.io.IOException;
import java.io.ObjectInput;
import java.io.ObjectOutput;

public final class CompactRecord implements Externalizable {
    private static final long serialVersionUID = 1L;

    private String id;
    private long revision;

    public CompactRecord() {
        // Externalizable yêu cầu constructor public không tham số.
    }

    @Override
    public void writeExternal(ObjectOutput output) throws IOException {
        output.writeUTF(id);
        output.writeLong(revision);
    }

    @Override
    public void readExternal(ObjectInput input)
            throws IOException, ClassNotFoundException {
        id = input.readUTF();
        revision = input.readLong();

        if (id == null || id.isBlank() || revision < 0) {
            throw new IOException("Dữ liệu CompactRecord không hợp lệ");
        }
    }
}
~~~

**Externalizable** cho phép kiểm soát thứ tự và kiểu dữ liệu được ghi, nhưng ứng dụng phải tự duy trì giao thức. Thay đổi thứ tự trường, kiểu dữ liệu hoặc cách mã hóa có thể làm dữ liệu cũ không đọc được. Nếu dùng Externalizable, nên có version tường minh trong payload và nhánh đọc cho từng phiên bản.

Đối với phần lớn ứng dụng, Serializable với định dạng được quản lý rõ ràng hoặc một schema độc lập thường dễ bảo trì hơn việc tự viết giao thức Externalizable.

## 10. Rủi ro bảo mật khi đọc đối tượng

Giải tuần tự hóa dữ liệu không đáng tin cậy là một ranh giới bảo mật quan trọng. Khi ObjectInputStream dựng đồ thị, các lớp có thể thực hiện logic trong những hook như **readObject**, **readResolve** hoặc các phương thức khác được gọi trong quá trình khôi phục. Một số thư viện trên classpath có thể kết hợp thành chuỗi gadget dẫn đến hành vi ngoài dự kiến.

Các nguồn dữ liệu cần xem là không đáng tin cậy gồm:

- Tệp người dùng tải lên hoặc có thể thay thế.
- Tệp được sao chép từ máy khác hoặc từ thư mục dùng chung.
- Backup nhận từ bên ngoài.
- Tệp cache có thể bị tiến trình khác sửa.
- Dữ liệu nhận qua mạng hoặc từ plugin.
- Tệp lưu lâu ngày mà nguồn gốc và quyền truy cập không còn được kiểm soát.

Một số sai lầm thường gặp:

- Gọi **readObject()** trước rồi mới ép kiểu sang lớp mong đợi.
- Cho rằng kiểm tra checksum là đủ để chống dữ liệu độc hại.
- Tin rằng chỉ vì tệp nằm trong thư mục của ứng dụng thì nội dung an toàn.
- Cho phép mọi lớp trên classpath được giải tuần tự hóa.
- Dùng các kiểu đa hình tổng quát mà không giới hạn subtype.
- Bỏ qua lỗi validation vì dữ liệu đã từng được ứng dụng tạo ra.

Ép kiểu sau **readObject()** không bảo vệ được quá trình dựng đối tượng, vì các lớp đã được khôi phục trước khi phép ép kiểu được thực hiện. Nếu dữ liệu có thể bị người khác kiểm soát, cách an toàn nhất là tránh Java native deserialization cho dữ liệu đó.

## 11. Dùng ObjectInputFilter để giới hạn đồ thị được đọc

Từ Java 9, **ObjectInputFilter** cho phép giới hạn kiểu lớp và kích thước đồ thị đối tượng trong quá trình giải tuần tự hóa. Bộ lọc cần được thiết lập trước khi gọi **readObject()**.

Ví dụ chỉ cho phép một lớp bản ghi và String, đồng thời giới hạn độ sâu, số tham chiếu, dung lượng luồng và độ dài mảng:

~~~java
import java.io.IOException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static UserRecord readFiltered(Path file)
        throws IOException, ClassNotFoundException {
    try (ObjectInputStream input = new ObjectInputStream(
            Files.newInputStream(file))) {

        input.setObjectInputFilter(info -> {
            if (info.depth() > 20
                    || info.references() > 10_000
                    || info.streamBytes() > 5_000_000
                    || info.arrayLength() > 100_000) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                return ObjectInputFilter.Status.UNDECIDED;
            }

            if (type == UserRecord.class || type == String.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }

            return ObjectInputFilter.Status.REJECTED;
        });

        Object value = input.readObject();
        if (!(value instanceof UserRecord)) {
            throw new IOException("Kiểu đối tượng không được mong đợi");
        }
        return (UserRecord) value;
    }
}
~~~

Bộ lọc này phù hợp với ví dụ đồ thị chỉ gồm **UserRecord** và **String**. Nếu đối tượng có thêm kiểu con, collection hoặc mảng, cần mở rộng allowlist một cách có chủ đích. Không nên cho phép cả package hoặc toàn bộ module chỉ để tránh lỗi đọc nếu ứng dụng không thật sự cần các lớp đó.

Các giới hạn có ý nghĩa:

- **depth:** độ sâu của đồ thị tham chiếu.
- **references:** số tham chiếu đã được xử lý.
- **streamBytes:** số byte đã tiêu thụ từ luồng.
- **arrayLength:** độ dài mảng đang được xử lý.
- **serialClass:** kiểu lớp được xem xét tại thời điểm lọc; có thể null ở một số lần gọi.

**UNDECIDED** không có nghĩa là cho phép vô điều kiện trong mọi cấu hình, vì bộ lọc toàn cục hoặc bộ lọc khác có thể tham gia quyết định. Với chính sách allowlist hẹp, mọi lớp thực tế cần được cho phép rõ ràng. Bộ lọc giảm bề mặt tấn công nhưng không thay thế xác thực dữ liệu và không làm cho việc đọc dữ liệu không đáng tin cậy trở thành an toàn tuyệt đối.

## 12. Xác thực nội dung sau khi đọc

Ngay cả khi lớp được phép giải tuần tự hóa, dữ liệu vẫn có thể không hợp lệ về nghiệp vụ. Cần kiểm tra:

- Trường bắt buộc không null hoặc không rỗng.
- Số nằm trong miền giá trị hợp lệ.
- Mã định danh khớp với tên tệp hoặc khóa bản ghi.
- Phiên bản dữ liệu được hỗ trợ.
- Quan hệ giữa các đối tượng trong cùng đồ thị hợp lệ.
- Độ dài chuỗi và collection nằm trong giới hạn.
- Trạng thái đối tượng không vi phạm quy tắc chuyển trạng thái.

Không nên dùng một phép kiểm tra duy nhất như **instanceof** để kết luận bản ghi hợp lệ. Kiểu lớp đúng chỉ cho biết đối tượng có lớp mong đợi; nó không bảo đảm các trường hoặc quan hệ bên trong đúng.

Có thể tổ chức xác thực thành hai lớp:

1. **Xác thực cấu trúc:** filter lớp, giới hạn đồ thị, kiểm tra định dạng, phiên bản và checksum.
2. **Xác thực nghiệp vụ:** kiểm tra trường, miền giá trị, quyền sở hữu bản ghi và quan hệ giữa các đối tượng.

Checksum như CRC32 hoặc SHA-256 có thể phát hiện thay đổi ngoài dự kiến hoặc lỗi truyền tải, nhưng checksum không xác thực nguồn gốc nếu kẻ tấn công có thể sửa cả nội dung lẫn checksum. Nếu cần xác thực nguồn gốc, dùng MAC hoặc chữ ký số với khóa được quản lý riêng.

## 13. Những ngoại lệ thường gặp khi tuần tự hóa và đọc lại đối tượng

| Ngoại lệ | Nguyên nhân có thể gặp | Cách xử lý |
|---|---|---|
| **ClassNotFoundException** | Lớp trong luồng không có trên classpath hiện tại | Bổ sung lớp tương thích hoặc chạy migration bằng phiên bản có lớp cũ |
| **InvalidClassException** | UID hoặc mô tả lớp không tương thích | Kiểm tra UID, tên/kiểu trường và cấu trúc kế thừa |
| **NotSerializableException** | Khi ghi, đồ thị chứa đối tượng không Serializable | Bỏ tài nguyên khỏi đồ thị, dùng transient hoặc định nghĩa cách ghi riêng |
| **StreamCorruptedException** | Header hoặc cấu trúc luồng không hợp lệ | Kiểm tra file bị hỏng, ghi nối sai cách hoặc định dạng không đúng |
| **EOFException** | Luồng kết thúc trước khi đọc đủ dữ liệu | Xác định file bị cắt cụt hay không có bản ghi tiếp theo theo giao thức |
| **OptionalDataException** | Luồng chứa dữ liệu primitive hoặc phần dữ liệu không đúng loại mà reader mong đợi | Kiểm tra thứ tự và phiên bản giao thức |
| **InvalidObjectException** | Logic validation từ chối đối tượng | Rà soát dữ liệu, quy tắc mới và bước migration |
| **WriteAbortedException** | Luồng ghi trước đó đã thất bại | Xem nguyên nhân gốc được đính kèm và phục hồi bản ghi |

Không nên tự động xóa tệp khi gặp một ngoại lệ đọc. Tệp có thể chứa dữ liệu duy nhất cần phục hồi. Hãy cách ly bản ghi lỗi, ghi log nguyên nhân và thử khôi phục từ backup hoặc công cụ migration.

## 14. Không nên coi một tệp ObjectOutputStream là định dạng bản ghi lâu dài mặc định

**ObjectOutputStream** ghi header Serialization khi tạo stream. Nếu mỗi lần nối thêm dữ liệu lại tạo một ObjectOutputStream mới trên cùng file, header mới có thể xuất hiện giữa luồng và làm ObjectInputStream đọc tuần tự gặp lỗi.

Một số điểm cần lưu ý:

- Một ObjectOutputStream có thể ghi nhiều đối tượng liên tiếp; reader phải đọc đúng số lượng hoặc có quy ước kết thúc.
- ObjectOutputStream lưu bảng handle để nhận diện đối tượng đã ghi và giữ quan hệ tham chiếu.
- Nếu ghi lại cùng một đối tượng mutable sau khi nội dung thay đổi, stream có thể dùng tham chiếu cũ thay vì ghi trạng thái mới như mong đợi.
- **ObjectOutputStream.reset()** xóa trạng thái bảng handle để các lần ghi sau không tiếp tục dùng các tham chiếu đã lưu trước đó.
- **writeUnshared()** có ngữ nghĩa riêng và không phải giải pháp thay thế chung cho reset hoặc versioning.

Với kho dữ liệu dạng tệp, thường dễ quản lý hơn nếu mỗi bản ghi có file riêng hoặc dùng một container có framing tường minh: magic, version, độ dài payload, checksum và ranh giới bản ghi. Không nối các stream Serialization độc lập vào một file rồi kỳ vọng reader tự nhận ra ranh giới.

## 15. Chiến lược di trú dữ liệu cũ

Khi ứng dụng thay đổi mô hình đối tượng, nên có kế hoạch di trú thay vì chỉ tăng UID hoặc sửa tên trường.

Một quy trình thực tế:

1. **Giữ mẫu dữ liệu cũ:** lưu fixture được tạo bởi từng phiên bản đã phát hành.
2. **Nhận diện định dạng:** đọc magic và format version nếu có; không đoán từ tên lớp.
3. **Đọc bằng lớp tương thích:** dùng phiên bản reader có thể hiểu cấu trúc cũ.
4. **Chuyển sang mô hình hiện tại:** ánh xạ tên trường, giá trị mặc định, enum cũ và đơn vị đo cũ.
5. **Xác thực:** kiểm tra bất biến mới, mã định danh và checksum.
6. **Ghi an toàn:** ghi mô hình mới vào tệp tạm, force khi cần và thay thế nguyên tử nếu được hỗ trợ.
7. **Giữ khả năng rollback:** không xóa bản cũ cho đến khi bản mới được đọc lại và xác thực thành công.
8. **Theo dõi phiên bản:** ghi nhận số bản ghi đã migration, bản ghi thất bại và nguyên nhân.

Không nên sửa trực tiếp duy nhất bản sao dữ liệu cũ trong lúc migration. Có thể ghi ra một kho mới, so sánh số lượng và checksum, rồi chuyển con trỏ hoặc manifest sau khi xác minh.

Nếu dữ liệu phải tồn tại qua nhiều đời ứng dụng, nên cân nhắc định dạng có schema độc lập với cấu trúc lớp Java. JSON, CBOR, Protocol Buffers hoặc định dạng nhị phân có schema giúp định nghĩa rõ trường, phiên bản và quy tắc tương thích. Lựa chọn cụ thể phụ thuộc yêu cầu hiệu năng, khả năng tương tác và quy mô dữ liệu.

## 16. Kiểm thử tương thích và rủi ro khi đọc lại

Kiểm thử chỉ bằng cách ghi rồi đọc ngay trong cùng phiên bản không đủ để chứng minh tương thích. Cần có dữ liệu được tạo từ phiên bản trước và kiểm tra cách phiên bản hiện tại xử lý chúng.

| Nhóm kiểm thử | Kịch bản | Kết quả cần xác nhận |
|---|---|---|
| Cùng phiên bản | Ghi đối tượng rồi đọc lại | Giá trị và quan hệ tham chiếu đúng |
| Thêm trường | Đọc fixture từ phiên bản cũ bằng lớp mới | Trường mới nhận mặc định hoặc được migration |
| Bỏ trường | Đọc fixture có trường cũ không còn trong lớp | Trường không còn dùng được bỏ qua có chủ đích |
| Đổi kiểu | Thay kiểu trường đã lưu | Reader từ chối hoặc migration xử lý rõ ràng |
| UID khác | Đọc fixture với UID không khớp | Nhận InvalidClassException theo dự kiến |
| Lớp không còn | Đọc fixture khi thiếu lớp cũ | Nhận ClassNotFoundException và có hướng migration |
| Dữ liệu bị cắt | Cắt phần cuối tệp | Phát hiện EOF hoặc lỗi luồng, không trả bản ghi hợp lệ giả |
| Đồ thị quá lớn | Tạo mảng hoặc đồ thị vượt giới hạn | ObjectInputFilter từ chối |
| Lớp ngoài allowlist | Chèn kiểu không được phép | Bộ lọc từ chối trước khi ứng dụng sử dụng đối tượng |
| Bất biến sai | Ghi dữ liệu có trường null hoặc revision âm | Validation từ chối đối tượng |
| Migration | Chuyển fixture cũ sang định dạng mới | Dữ liệu mới đọc lại được và giữ đúng ý nghĩa |
| Backup | Khôi phục fixture từ bản sao lưu | Có thể xác thực và đọc lại bằng quy trình hỗ trợ |

Nên chạy kiểm thử fixture với đúng JDK và classpath mà sản phẩm hỗ trợ. Khi thay đổi classpath hoặc nâng phiên bản thư viện, cần xem xét các lớp mới có thể được giải tuần tự hóa và ảnh hưởng tới allowlist.

## 17. Tiêu chí quyết định có nên dùng Java Serialization

Java Serialization có thể phù hợp khi:

- Dữ liệu chỉ tồn tại trong nội bộ một ứng dụng Java.
- Vòng đời dữ liệu ngắn và phiên bản reader/writer được kiểm soát.
- Đồ thị đối tượng có quan hệ tham chiếu phức tạp cần giữ nguyên.
- Có thể kiểm soát nguồn dữ liệu và classpath.
- Có kiểm thử tương thích và migration rõ ràng.

Nên cân nhắc định dạng khác khi:

- Tệp phải đọc được sau nhiều năm và qua nhiều phiên bản ứng dụng.
- Dữ liệu được trao đổi với dịch vụ viết bằng ngôn ngữ khác.
- Người dùng hoặc hệ thống bên ngoài có thể cung cấp tệp.
- Cần schema minh bạch, kiểm tra được hoặc chỉnh sửa thủ công.
- Cần kiểm soát chính xác kích thước, encoding và phiên bản từng bản ghi.
- Cần giảm rủi ro từ việc dựng đối tượng tùy ý trên classpath.

Đối với dữ liệu quan trọng, thường nên lưu DTO có cấu trúc rõ ràng vào một định dạng độc lập, sau đó chuyển DTO sang đối tượng miền bằng constructor hoặc factory đã xác thực. Cách này tách giao thức lưu trữ khỏi cấu trúc lớp đang chạy.

## 18. Những nguyên tắc cần giữ trong mã nguồn

- Khai báo **serialVersionUID** tường minh cho lớp Serializable được lưu lâu dài.
- Không nhầm UID với version của schema hoặc định dạng tệp.
- Đánh giá mọi thay đổi tên lớp, kiểu trường và hệ thống kế thừa trước khi phát hành.
- Hiểu rằng trường mới trong luồng cũ nhận giá trị mặc định và cần migration nếu nghiệp vụ yêu cầu.
- Dùng **transient** cho cache, token, thread, socket và tài nguyên cần khởi tạo lại.
- Không dựa riêng vào constructor để bảo vệ bất biến; kiểm tra lại trong readObject hoặc serialization proxy.
- Thiết lập **ObjectInputFilter** trước readObject và dùng allowlist hẹp cùng giới hạn kích thước đồ thị.
- Không giải tuần tự hóa dữ liệu không đáng tin cậy nếu có thể tránh.
- Không xem phép ép kiểu sau readObject là biện pháp bảo mật.
- Xác thực cấu trúc, phiên bản, trường và quan hệ nghiệp vụ sau khi đọc.
- Giữ fixture của các phiên bản đã phát hành và kiểm thử cả chiều đọc cũ lẫn mới.
- Ghi tệp bằng quy trình an toàn, giữ bản cũ cho đến khi dữ liệu mới được đọc lại và xác minh.
- Cân nhắc định dạng có schema độc lập nếu dữ liệu cần tồn tại lâu dài hoặc được trao đổi bên ngoài.

Java Serialization giúp ghi và khôi phục đồ thị đối tượng nhanh chóng, nhưng nó gắn dữ liệu với cấu trúc lớp và classpath của ứng dụng. Một thiết kế lưu trữ đáng tin cậy phải xem tương thích, xác thực, bảo mật và migration là một phần của định dạng dữ liệu ngay từ đầu, thay vì chỉ xử lý khi phiên bản mới không đọc được tệp cũ.
