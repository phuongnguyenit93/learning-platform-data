# Java serialization: cơ chế, rủi ro deserialization và phòng vệ theo trust boundary

## 1. Java serialization là gì?

**Java serialization** là cơ chế của nền tảng Java để chuyển **trạng thái của một đồ thị đối tượng** (*object graph*) thành một dạng dữ liệu tuần tự (*serialized stream*) và khôi phục lại đối tượng từ stream đó. Cơ chế native truyền thống sử dụng `java.io.ObjectOutputStream` để ghi và `java.io.ObjectInputStream` để đọc; các lớp được tuần tự hóa thông thường triển khai `java.io.Serializable`, hoặc `java.io.Externalizable` khi muốn tự kiểm soát đọc/ghi state.

Trong module **Injection Prevention**, vấn đề quan trọng không chỉ là “đọc một định dạng file”. Khác nhiều bộ parser dữ liệu thuần, **Java native deserialization có thể kích hoạt mã của những lớp đang có sẵn trong runtime** trong quá trình tạo/khôi phục đối tượng. Nếu attacker có thể ảnh hưởng tới serialized bytes, input chưa tin cậy có thể **lựa chọn cấu trúc graph, loại đối tượng và những callback** được thực thi, vượt qua giả định rằng stream chỉ chứa dữ liệu.

Ví dụ có mục đích hợp lệ:

```java
import java.io.ByteArrayOutputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;

record Note(String title, String body) implements Serializable {
    private static final long serialVersionUID = 1L;
}

class WriterExample {
    static byte[] encode(Note note) throws Exception {
        var bytes = new ByteArrayOutputStream();
        try (var output = new ObjectOutputStream(bytes)) {
            output.writeObject(note);
        }
        return bytes.toByteArray();
    }
}
```

`Note` là một object rất đơn giản, nhưng định dạng Java serialization **không phải một schema trung lập giống JSON**. Phần mềm ở bên nhận phải hiểu các lớp và quy tắc tuần tự hóa tương ứng. Việc gọi `readObject()` trên stream lấy từ một nguồn chưa tin cậy là **điểm cần review bảo mật đặc biệt**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `Serializable`, `Externalizable`, `ObjectOutputStream`, `ObjectInputStream` và object graph.
2. Phân biệt stream header, class descriptors, field values và các serialization callbacks.
3. Xác định điểm **untrusted bytes → object construction / callback execution** và vì sao có thể xuất hiện gadget chains.
4. Phân biệt **deserialization RCE**, business-logic injection, DoS, lỗi tính toàn vẹn và **mass assignment** mà không đánh đồng chúng.
5. Hiểu vai trò và giới hạn của `ObjectInputFilter`, JEP 290 và JEP 415 trong môi trường Java hỗ trợ.
6. Thiết kế biện pháp ưu tiên **không deserialize native Java object streams từ client**, thay bằng DTO/schema và dữ liệu thuần khi phù hợp.
7. Viết negative tests cho stream không hợp lệ, class không được phép, graph sâu/lớn, sai phiên bản và yêu cầu quyền trên object.

## 2. Vì sao Java serialization khác parse dữ liệu thông thường?

Với một JSON request thông thường:

```json
{
  "orderId": "order-42",
  "quantity": 2
}
```

ứng dụng có thể chọn **một DTO cố định**, parse các field primitive, validate type/range rồi áp business policy. Trong Java native serialization, stream có thể mang thông tin về **class descriptors**, reference handles, arrays, objects và graph liên kết. `ObjectInputStream` tương tác với **class definitions trên classpath/module path**, không đơn giản là tạo một map từ JSON.

Sự khác biệt về bề mặt tấn công:

| Khía cạnh | DTO/JSON với target type cụ thể | Native Java Object Serialization |
| --- | --- | --- |
| Định dạng | Dữ liệu cấu trúc độc lập với class metadata của Java | Java serialization stream gắn với class descriptors |
| Mapping | Ứng dụng chọn schema/type mục tiêu | Stream tham gia mô tả graph và các lớp cần resolve |
| Hành vi khi đọc | Parser/library + constructors/setters tùy cấu hình | `readObject`, `readResolve`, `readExternal` và một số hooks khác có thể được gọi |
| Phụ thuộc classpath | Cần DTO / mapper classes | Rủi ro thay đổi theo các lớp/gadgets có trong runtime |
| Giới hạn dữ liệu | Schema, length/depth/size có thể đặt ở parser | Cần object filter, graph limits và kiểm soát stream |
| Rủi ro còn lại | Polymorphic typing, setters, mass assignment, resource limits | Gadget chains, lifecycle callbacks, DoS, sai invariants |

**Không được kết luận JSON deserialization luôn vô hại.** Jackson default typing, polymorphic deserialization không kiểm soát hoặc setter có side effect vẫn có thể nguy hiểm. Điểm khác là **định dạng và cách kiểm soát class construction**; khi nhận dữ liệu từ bên ngoài, DTO có schema cố định thường dễ review hơn native object graph.

## 3. Serializable, Externalizable và object graph

### `Serializable`: đánh dấu một lớp có thể được tuần tự hóa

`java.io.Serializable` là **marker interface**, không yêu cầu phương thức bắt buộc. Một object triển khai nó có thể được ghi bằng `ObjectOutputStream` nếu graph chứa các thành phần có thể serialize phù hợp.

```java
import java.io.Serializable;

public final class UserPreferences implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String language;
    private final boolean emailNotifications;

    public UserPreferences(String language, boolean emailNotifications) {
        this.language = language;
        this.emailNotifications = emailNotifications;
    }

    public String language() {
        return language;
    }
}
```

**Không nên hiểu rằng constructor public của một lớp `Serializable` thông thường luôn được gọi khi khôi phục từ stream.** Trong native deserialization, runtime có cơ chế tái tạo object riêng; constructor không tham số của **lớp cha đầu tiên không implement Serializable** được gọi theo quy tắc của cơ chế, còn constructors của chính các lớp `Serializable` thường không chạy theo cách tạo object thông thường.

Điều này có hệ quả quan trọng: nếu một invariant chỉ được kiểm tra trong constructor, **deserialization có thể không áp lại invariant đó**. Các lớp có thể cần validation phù hợp trong `readObject` hoặc dùng serialization proxy pattern; tuy nhiên **không nên xem callback là nơi đủ an toàn để xử lý object stream chưa tin cậy**.

### `Externalizable`: lớp tự đọc và ghi dữ liệu

`Externalizable` kế thừa `Serializable` và yêu cầu cặp `writeExternal(ObjectOutput)` / `readExternal(ObjectInput)`. Khi native deserialization của một lớp `Externalizable` hợp lệ diễn ra, runtime thường sử dụng **public no-argument constructor** rồi gọi `readExternal`.

```java
import java.io.Externalizable;
import java.io.IOException;
import java.io.ObjectInput;
import java.io.ObjectOutput;

public class SmallCounter implements Externalizable {
    private static final long serialVersionUID = 1L;
    private int count;

    public SmallCounter() { }

    public SmallCounter(int count) {
        this.count = count;
    }

    @Override
    public void writeExternal(ObjectOutput out) throws IOException {
        out.writeInt(count);
    }

    @Override
    public void readExternal(ObjectInput in) throws IOException {
        int value = in.readInt();
        if (value < 0 || value > 1000) {
            throw new IOException("INVALID_COUNT");
        }
        count = value;
    }
}
```

Ví dụ chỉ minh họa validation trong một custom format của lớp. **Không cho phép stream từ client chỉ vì `readExternal` có check range**: code callback vẫn được gọi, các objects nested có thể được khôi phục và một số class khác trên classpath có thể tạo bề mặt tấn công.

### Đồ thị đối tượng và tham chiếu vòng

Một serialized stream không chỉ lưu **một object phẳng**. Một object có thể tham chiếu đến collection, nested DTO, array, cùng object qua nhiều đường dẫn hoặc graph vòng. Java serialization hỗ trợ **reference handles** để khôi phục quan hệ tham chiếu; điều này làm kiểm soát **độ sâu, số references, số objects/arrays và tổng bytes** quan trọng hơn một kiểm tra “file nhỏ hơn X KB”.

## 4. Stream format: nhận diện và giới hạn suy luận từ magic bytes

Một native Java object stream được tạo bằng cách thông thường bắt đầu với stream header gồm các byte:

```text
AC ED 00 05
```

Trong đó `AC ED` là magic và `00 05` là version của serialization stream protocol truyền thống. Phần tiếp theo có thể gồm các token như class descriptors, strings, objects, arrays, references, block data và các cấu trúc phù hợp với định dạng.

**Không dùng magic bytes như chứng chỉ an toàn hoặc xác thực nguồn.** Hai điểm khác nhau:

- **Format detection:** một file có header `AC ED 00 05` gợi ý rằng nó là Java serialization stream.
- **Trust/authentication:** không có gì trong bốn byte này chứng minh stream do service được tin tạo, class graph an toàn hoặc đối tượng thuộc tenant hợp lệ.

Một input có header hợp lệ có thể bị hỏng, không tương thích class version hoặc chứa object graph ngoài policy. Ngược lại, thiếu header này không chứng minh ứng dụng không bao giờ dùng Java serialization; nội dung có thể được bọc, nén hoặc lưu trong một protocol khác.

### Native serialization không phải giao thức trao đổi mặc định nên dùng

Đặc biệt ở API công khai, native Java serialization thường **khó versioning và audit** hơn việc dùng DTO schema độc lập với Java classpath. Trong hệ thống mới, ưu tiên các định dạng có hợp đồng cụ thể như JSON, CBOR, Protocol Buffers hoặc Avro khi phù hợp, cùng parser và limits được cấu hình đúng.

## 5. Trust boundary khi deserialize: nơi dữ liệu có thể kích hoạt hành vi

Một request được nhận từ network, message broker hoặc file import ban đầu là **bytes**. Khi đưa vào `ObjectInputStream`, runtime có thể phải resolve classes, tạo object, gọi lifecycle callbacks và gắn graph references.

```mermaid
flowchart TD
    A["HTTP / queue / cache / file / DB bytes"] --> B["Giới hạn bytes + xác minh provenance"]
    B --> C{"Native ObjectInputStream?"}
    C -->|"Có"| D["Resolve classes / graph / callbacks"]
    D --> E["Side effects tiềm ẩn trước khi object được validate"]
    E --> F["Business authorization vẫn cần"]
    C -->|"Không: DTO parser"| G["Schema cố định + type/size validation"]
    G --> H["Business validation + authorization"]
    H --> I["Sử dụng API có cấu trúc"]
    D -.-> J["ObjectInputFilter + hạn chế class/depth/refs/bytes"]
```

### Vì sao kiểm tra kiểu sau `readObject` có thể quá muộn?

```java
Object value = input.readObject();
if (!(value instanceof OrderMessage)) {
    throw new IllegalArgumentException("WRONG_TYPE");
}
```

Kiểm tra `instanceof` **sau** `readObject()` xác nhận kiểu của object root được trả về. Nhưng **quá trình khôi phục graph đã diễn ra**, bao gồm khả năng callback của các lớp trong stream được thực thi trước đó. Đây là lý do logic “deserialize xong rồi kiểm tra class” **không đủ làm biện pháp phòng vệ**.

Lớp bảo vệ sớm hơn cần giới hạn **class graph trước/trong khi được khôi phục**, và lựa chọn ưu tiên là **không cho untrusted input đi vào native deserializer**.

## 6. Serialization callbacks và execution hooks

Những cơ chế liên quan thường xuất hiện trong các cuộc review Java deserialization:

| Cơ chế | Vai trò hợp lệ | Vì sao cần review |
| --- | --- | --- |
| Private `readObject(ObjectInputStream)` | Tùy chỉnh đọc state của lớp `Serializable` | Có thể chứa logic thực thi khi deserialize |
| Private `writeObject(ObjectOutputStream)` | Tùy chỉnh ghi state | Có thể ghi data bất thường/nhạy cảm |
| `readResolve()` | Thay object được deserialize bằng object khác theo quy tắc serialization | Có thể có side effects và thay semantics |
| `writeReplace()` | Thay đại diện object trước serialization | Có thể dẫn tới stream class khác dự kiến |
| `readExternal(ObjectInput)` | Khôi phục state của `Externalizable` | Là code ứng dụng được gọi khi đọc |
| `readObjectNoData()` | Xử lý khi không có data cho một lớp trong hierarchy theo điều kiện cụ thể | Có thể thiết lập state ngoài constructor |
| `ObjectInputValidation.validateObject()` | Kiểm tra graph sau các bước khôi phục | Không phải rào chắn trước mọi callback |
| `ObjectInputStream.resolveClass()/resolveProxyClass()` | Resolve descriptors/proxy classes | Có thể tăng quyền chọn class nếu tùy biến sai |

### Ví dụ callback tự kiểm tra invariant

```java
import java.io.IOException;
import java.io.InvalidObjectException;
import java.io.ObjectInputStream;
import java.io.Serializable;

public final class PositiveLimit implements Serializable {
    private static final long serialVersionUID = 1L;
    private int limit;

    public PositiveLimit(int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("INVALID_LIMIT");
        }
        this.limit = limit;
    }

    private void readObject(ObjectInputStream in)
            throws IOException, ClassNotFoundException {
        in.defaultReadObject();
        if (limit < 1 || limit > 100) {
            throw new InvalidObjectException("INVALID_LIMIT");
        }
    }
}
```

Kiểm tra này hữu ích để **giữ invariant của một class được khôi phục** trong hệ thống đã chấp nhận native serialization. Tuy nhiên, **nó diễn ra trong quá trình deserialization** và không ngăn code của lớp khác trong graph được gọi trước đó. Đừng biến một `readObject` có validation thành lý do nhận object stream từ Internet.

## 7. Gadget chains: khi classpath trở thành một phần bề mặt tấn công

Trong deserialization, **gadget** là một đoạn hành vi trong class/method có sẵn mà khi bị kích hoạt qua cấu trúc đối tượng và callback có thể góp phần gây ra tác động ngoài ý định. Một **gadget chain** là sự kết hợp các hành vi sao cho graph và các tương tác khi deserialize dẫn đến một sink nhạy cảm.

Điểm then chốt: serialized stream không nhất thiết chứa **mã Java mới**. Nó có thể điều khiển **dữ liệu và quan hệ giữa những lớp mà ứng dụng đã có**. Khi thư viện hoặc ứng dụng chứa các lớp với callback/setter/comparator/collection behavior phức tạp, hành vi từ object graph có thể trở nên khó dự đoán.

### Điều kiện để một rủi ro thực sự xuất hiện

| Điều kiện | Cần xác minh |
| --- | --- |
| Nguồn stream có thể bị ảnh hưởng | Attacker kiểm soát trực tiếp bytes hay một record được serialize về sau? |
| Có native deserialize sink | `ObjectInputStream.readObject` hoặc framework/transport gọi tương đương? |
| Có lớp/gadget phù hợp | Những class nào thực sự hiện diện trên classpath và phiên bản nào? |
| Filter có cho graph đi qua | `ObjectInputFilter`, global/filter factory, stream-specific limits nào áp dụng? |
| Có callback/sink có tác động | Callback nào được gọi khi deserialize, và có side effect gì? |
| Quyền thực thi | Process có filesystem/network/DB permissions nào? |
| Topology | Stream có đi qua cache, broker, application server hoặc native connector nào? |

Không thể tuyên bố một ứng dụng **chắc chắn RCE** chỉ vì nó có `readObject()`. Tác động phụ thuộc classpath, cấu hình, dữ liệu attacker kiểm soát, runtime và quyền của process. Ngược lại, **không nên yên tâm chỉ vì root object cuối cùng được cast về DTO** — các hiệu ứng trước đó có thể đã xảy ra.

### Các loại tác động

- **Remote Code Execution (RCE):** trong những điều kiện nhất định, gadget chain có thể kích hoạt hành vi thực thi nhạy cảm với quyền của process.
- **Denial of Service (DoS):** graph sâu, nhiều references, mảng lớn hoặc cấu trúc phức tạp gây tốn CPU/heap/stack.
- **Integrity violation:** state không hợp lệ hoặc object graph có thể phá bất biến nghiệp vụ.
- **Data exposure:** callback/service xử lý dữ liệu ngoài phạm vi được phép.
- **Unexpected network/file operations:** class behavior tương tác với filesystem hoặc outbound requests khi bị kích hoạt.

**Lưu ý về phạm vi bài:** Để học phòng vệ, không cần tạo payload khai thác một thư viện cụ thể hoặc thực thi lệnh hệ thống. Bằng chứng tốt hơn trong lab an toàn là xác nhận **input chưa tin cậy không được deserialize**, class không thuộc allowlist bị reject và các callbacks test không được chạy.

## 8. Vì sao “đã dùng chữ ký số”, “đã nén” hay “đã lưu DB” vẫn chưa đủ?

Các lớp xử lý có thể giúp một khía cạnh nhưng không giải quyết toàn bộ:

| Biện pháp | Điều có thể bảo vệ | Không tự giải quyết |
| --- | --- | --- |
| TLS | Bảo mật đường truyền và peer identity theo cấu hình | Graph/callback không an toàn từ peer đã xác thực hoặc bị chiếm quyền |
| MAC/chữ ký | Xác thực tính toàn vẹn và nguồn của bytes khi khóa/quy trình đúng | Lớp gửi được tin tạo object nguy hiểm hoặc ký nhầm dữ liệu attacker kiểm soát |
| Base64 | Biểu diễn bytes thành text | **Không phải** mã hóa bảo mật hoặc validation |
| Nén GZIP/ZIP | Giảm kích thước/lưu trữ | Không làm class graph an toàn; còn rủi ro decompression bomb |
| Database/cache | Lưu lại stream | Không nâng độ tin cậy của input ban đầu |
| Antivirus/WAF | Một số lớp phát hiện/bảo vệ bổ sung | Không thay class allowlist và bỏ native deserialization ở boundary |
| `serialVersionUID` | Hỗ trợ tương thích của lớp khi serialization | Không phải identity check, MAC hoặc chứng cứ an toàn |
| Final root-type cast | Kiểm tra type object sau khi đọc | Không ngăn side effects trong quá trình đọc graph |

**Điểm quyết định là trust provenance và quyền thao tác**, không phải container chứa bytes. Một broker nội bộ có thể nhận message do nhiều user/services tạo, và một cache có thể chứa dữ liệu được hình thành từ request trước đó.

## 9. Các nguồn Java native serialization thường bị bỏ sót

Khi audit, đừng chỉ tìm endpoint HTTP nhận `application/x-java-serialized-object`. Serialized bytes có thể được đi qua nhiều hệ thống:

1. **Java RMI:** remote method invocation dựa trên những cơ chế serialization/marshalling nhất định; rủi ro phụ thuộc interface và lớp runtime.
2. **JMX/remoting/management endpoints:** một số phương thức quản trị hoặc adapters có thể tiếp nhận serialized objects; cần mạng/quyền quản trị chặt.
3. **JMS `ObjectMessage`:** gửi object serializable qua broker, một số consumer/provider có chính sách class allowlist riêng.
4. **Distributed session replication:** ứng dụng/servlet container có thể serialize state để đồng bộ session.
5. **Caches:** Redis hoặc cache framework có thể lưu Java object bytes với serializer mặc định.
6. **Persistent blobs:** cột BLOB chứa serialized stream từ các phiên bản ứng dụng cũ.
7. **File import/migration:** đọc dump `.ser` từ khách hàng hoặc backup.
8. **Legacy RPC/websocket:** transport không dùng HTTP object type nhưng gọi `readObject` bên trong.
9. **Spring/Java ecosystem libraries:** một vài bộ serializer/cache/message converter có khả năng chọn Java serialization theo cấu hình.
10. **Tests hoặc admin tools:** công cụ nội bộ đọc file “đáng tin” từ nơi người dùng có quyền ghi.

### “Nằm trong mạng nội bộ” không làm bytes tự đáng tin

Một broker nội bộ có thể có producer bị xâm nhập, queue dùng chung hoặc service account quá rộng. Khi consumer dùng native deserialization, **consumer chịu rủi ro** theo classpath và quyền của chính mình. Phân quyền producer, schema message, network segmentation và filter chỉ giúp nếu được áp **trên đường thực**.

### `ObjectMessage` và policy của provider

Một số JMS implementations hỗ trợ whitelist/allowlist **danh sách package/class** mà chúng cho phép deserialize khi nhận `ObjectMessage`. API và tên cấu hình khác nhau theo provider/version. Không suy rằng “JMS có broker authentication” có nghĩa object graph an toàn. Kiểm tra **consumer code** và class-filter behavior; nếu không cần object graph, ưu tiên `TextMessage`/`BytesMessage` chứa DTO format rõ ràng.

### Session serialization

Nếu một object được nhét vào session rồi container serialize để failover, rủi ro có thể xuất hiện khi session data/store bị tác động hoặc deserializer gặp graph không mong đợi. Không lưu arbitrary user-controlled Java objects trong session; giữ session state nhỏ, kiểm soát loại dữ liệu, quyền và lifecycle.

## 10. Kiểm tra những chỗ dùng ObjectInputStream trong code review

Các điểm tìm kiếm hữu ích khi audit codebase:

```text
new ObjectInputStream(...)
readObject()
readUnshared()
ObjectInputStream.resolveClass(...)
ObjectInputStream.resolveProxyClass(...)
Externalizable.readExternal(...)
readResolve()
readObjectNoData()
ObjectMessage.getObject()
ObjectInputFilter
JDK / framework serialization configuration
Cache serializer / message converter / session serializer
```

**`readObject` không phải luôn là cùng một API**: nhiều lớp tùy biến cũng có phương thức tên này nhưng không phải native Java deserialization. Khi review, xác nhận **kiểu của receiver**, dữ liệu nguồn và cách framework chọn serializer. Không kết luận từ một grep hit duy nhất.

### Một câu hỏi review thiết yếu

> Có cách nào một bên ngoài ranh giới tin cậy **tác động lên bytes/graph trước khi `ObjectInputStream` đọc** không?

Nếu có, giải pháp ưu tiên là **thay format**, hoặc tối thiểu cô lập đường xử lý, khóa class graph và tài nguyên; không chỉ thêm `instanceof` sau khi đọc.

## 11. serialVersionUID và versioning: tương thích không phải bảo mật

`serialVersionUID` xác định version của serialization shape/class để hỗ trợ kiểm tra tương thích khi deserialize. Ví dụ:

```java
import java.io.Serializable;

public final class ShipmentState implements Serializable {
    private static final long serialVersionUID = 3L;

    private String trackingCode;
    private int step;
}
```

Sự khác biệt giữa class descriptor trong stream và class local có thể gây `InvalidClassException` hoặc lỗi tương thích tùy tình huống. Nhưng attacker không cần “vượt chữ ký số” chỉ vì cùng `serialVersionUID`:

- `serialVersionUID` **không phải** cryptographic signature.
- Nó không chứng minh bytes đến từ version tin cậy.
- Nó không giới hạn những class khác trong object graph.
- Nó không bảo vệ constructor invariants/authorization.
- Đổi nó không phải một bản vá tổng quát cho deserialization vulnerabilities.

### Một số đặc điểm versioning

Java serialization có quy tắc compatibility cho thêm/bớt fields, class hierarchy và custom serialization. Nhưng việc một stream khôi phục thành công **không đảm bảo** object hợp lệ về nghiệp vụ. Khi thay class version, cần regression tests cho stream legacy, invariant và migrations; với hệ thống trao đổi thông điệp dài hạn, một **schema-based format** thường dễ kiểm soát hơn.

## 12. transient, static và dữ liệu nhạy cảm

`transient` đánh dấu một instance field thường **không được đưa vào default serialized form** của lớp. `static` là class-level field và cũng không thuộc default per-instance serialization như field thường.

```java
import java.io.Serializable;

public final class ProfileSnapshot implements Serializable {
    private static final long serialVersionUID = 1L;

    private String displayName;
    private transient String sessionSecret;

    public ProfileSnapshot(String displayName, String sessionSecret) {
        this.displayName = displayName;
        this.sessionSecret = sessionSecret;
    }
}
```

Tuy nhiên:

- `transient` không phải secret encryption và không bảo đảm dữ liệu không lộ ở log, memory dump hoặc custom `writeObject`/`writeExternal`.
- Class có custom serialization có thể **chủ động ghi bất kỳ dữ liệu nào** mà code đó quyết định.
- Một trường `transient` khi deserialize có thể có giá trị mặc định, khiến application code giả định sai về state.
- Khi dùng serialization như cache/session, vẫn cần **data minimization và access controls**.

### Không serialize object quản lý quyền hoặc credential chỉ vì nó implement Serializable

Ví dụ một `Principal`/`SecurityContext` hoặc object service có thể mang dữ liệu nhạy cảm, references và semantics phức tạp. Không cố lưu cả object graph khi chỉ cần `userId` và một vài values đã được xác thực; giữ số lượng field cần thiết và **tái kiểm tra quyền** tại các điểm thực hiện hành động.

## 13. Vì sao class allowlist tốt hơn denylist — nhưng vẫn chưa đủ?

Một denylist thường cố loại các class được biết là nguy hiểm. Vấn đề:

1. Classpath thay đổi theo dependencies và versions.
2. Gadget chain có thể xuất hiện qua các lớp không nằm trong danh sách.
3. Class/collection/proxy combinations làm graph khó dự đoán.
4. Một class “an toàn khi đứng một mình” có thể có trạng thái nguy hiểm khi phối hợp với lớp khác.
5. Denylist thường phản ứng sau khi lỗ hổng được công bố, không mô tả graph hợp lệ theo business contract.

**Allowlist** định nghĩa đúng **những classes/gói cần có** cho một use case đã review. Kết hợp limits về **depth, references, arrays và bytes** để giảm DoS.

### Bốn tiêu chí một filter cần trả lời

| Tiêu chí | Câu hỏi |
| --- | --- |
| Class | Stream có được phép khôi phục class này không? |
| Array | Có mảng của loại này và độ dài bao nhiêu? |
| Graph | Depth và số references có vượt ngân sách không? |
| Bytes | Tổng số bytes mà stream đã đọc có vượt quota không? |

**Giới hạn:** Ngay cả allowlist đúng tên class vẫn chưa xác nhận **field values, quyền trên resource, tính hợp lệ của nghiệp vụ**. Một class được phép có thể chứa `tenantId` hoặc `price` sai. Filters cũng không nên được coi là sandbox; callback của những class được phép vẫn có thể có side effects.

## 14. JEP 290 và ObjectInputFilter: lọc khi đang khôi phục graph

Java cung cấp **serialization filtering** để ứng dụng quyết định những class và thuộc tính graph nào được phép trong quá trình deserialization. API trung tâm là `java.io.ObjectInputFilter`. JEP 290 giới thiệu cơ chế filter và các khả năng đặt **process-wide filter** hoặc **stream-specific filter** ở những Java versions hỗ trợ.

Một filter trả về một trong ba kết quả:

| Giá trị | Ý nghĩa ở bước kiểm tra |
| --- | --- |
| `ALLOWED` | Cho phép phần tử/điều kiện đang được kiểm tra |
| `REJECTED` | Từ chối; deserialization thất bại |
| `UNDECIDED` | Filter này chưa quyết định; phụ thuộc cơ chế kết hợp/chiến lược xử lý tiếp |

**Bẫy quan trọng:** `UNDECIDED` **không đồng nghĩa `REJECTED`**. Một allowlist nghiêm ngặt phải có hành vi **deny khi class không được nhận diện** theo cách filter factory/chain được cấu hình. Nếu mọi class khác đều `UNDECIDED` và không có filter tiếp theo reject, có thể vẫn cho graph ngoài ý định đi qua.

### Filter được gọi lúc nào?

Các lệnh gọi filter xảy ra tại những điểm nhất định của thuật toán Java deserialization: ví dụ khi xét các classes, arrays hoặc references/graph limits. **Không giả định filter luôn được gọi cho từng field primitive, String value hoặc từng byte input**. Với Strings và primitive values, vẫn phải kiểm tra schema/length/semantics ở logic đọc message và dùng body-size limits trước đó.

### Cần lọc cả cấu trúc, không chỉ class

Cho phép một DTO class có thể vẫn xảy ra DoS nếu stream cố mang graph với độ sâu lớn, nhiều objects/arrays hoặc nhiều bytes. Vì vậy xét `FilterInfo.depth()`, `references()`, `streamBytes()` và `arrayLength()` theo ngân sách phù hợp workload.

## 15. Ví dụ Java: filter class + graph budgets trước readObject

Ví dụ sau minh họa **một object type nhỏ do application quản lý**, với payload bytes **đã được giới hạn kích thước**. Chúng ta không dùng stream từ request public làm thiết kế khuyến nghị; đây là **lớp phòng vệ tối thiểu** cho một legacy path thực sự chưa thể bỏ native serialization.

```java
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InvalidObjectException;
import java.io.ObjectInputFilter;
import java.io.ObjectInputStream;
import java.io.Serializable;

public final class LegacyOrderReader {
    private static final int MAX_INPUT_BYTES = 64 * 1024;

    public static final class OrderMessage implements Serializable {
        private static final long serialVersionUID = 1L;

        String orderId;
        int quantity;
    }

    private static ObjectInputFilter newFilter() {
        return info -> {
            if (info.depth() > 8 ||
                info.references() > 512 ||
                info.streamBytes() > MAX_INPUT_BYTES ||
                info.arrayLength() > 256) {
                return ObjectInputFilter.Status.REJECTED;
            }

            Class<?> type = info.serialClass();
            if (type == null) {
                // Lời gọi chỉ để kiểm tra depth/refs/bytes,
                // không có class cụ thể ở sự kiện này.
                return ObjectInputFilter.Status.UNDECIDED;
            }

            // DTO minh họa không cần array hoặc nested object classes.
            if (type == OrderMessage.class ||
                type == String.class) {
                return ObjectInputFilter.Status.ALLOWED;
            }
            return ObjectInputFilter.Status.REJECTED;
        };
    }

    public static OrderMessage decode(byte[] serialized)
            throws IOException, ClassNotFoundException {
        if (serialized == null ||
            serialized.length < 1 ||
            serialized.length > MAX_INPUT_BYTES) {
            throw new InvalidObjectException("INVALID_STREAM_SIZE");
        }

        try (var input = new ObjectInputStream(
                new ByteArrayInputStream(serialized))) {
            // Gắn filter trước lần đọc object đầu tiên.
            input.setObjectInputFilter(newFilter());

            Object root = input.readObject();
            if (!(root instanceof OrderMessage)) {
                throw new InvalidObjectException("WRONG_ROOT_TYPE");
            }
            OrderMessage order = (OrderMessage) root;
            if (order.orderId == null ||
                !order.orderId.matches("[A-Za-z0-9_-]{1,64}") ||
                order.quantity < 1 || order.quantity > 20) {
                throw new InvalidObjectException("INVALID_ORDER_DATA");
            }
            return order;
        }
    }
}
```

**Điểm học tập trong mã**:

1. Input-size cap được kiểm tra **trước khi tạo `ObjectInputStream`**.
2. Filter được đăng ký **trước lần `readObject` đầu tiên** trên stream.
3. Filter có chính sách **reject mọi class ngoài tập cho phép** thay vì đơn thuần denylist.
4. Graph budgets hạn chế một số dạng DoS.
5. Sau khi deserialize vẫn phải kiểm tra **kiểu root, field values và business constraints**.
6. Thao tác tài nguyên thực tế vẫn cần authorization riêng, không được thực hiện chỉ vì `orderId` đúng regex.

### Giới hạn của ví dụ

- Các Java versions và cơ chế filter factory có thể **kết hợp stream filter với process-wide filter khác nhau** theo cấu hình. Phải kiểm tra filter **hiệu lực cuối cùng**, không suy rằng gọi `setObjectInputFilter` luôn tự động hợp với global policy.
- Một số loại dữ liệu, đặc biệt **String values** và các primitive fields, không được filter như một class graph event thông thường; validation sau khi đọc vẫn quan trọng.
- Ví dụ cho phép `OrderMessage` bởi vì class này đơn giản và **không có custom deserialization callback**. Không áp allowlist chỉ theo package rộng nếu trong package có lớp chứa callback nguy hiểm.
- Đọc bytes vào `byte[]` chỉ thích hợp khi ingress đã áp **body-size limits**, tránh cấp phát buffer khổng lồ trước khi kiểm tra.
- Đây là **legacy containment example**, không khuyến khích dùng ObjectInputStream cho endpoint HTTP mới. Nếu thay được, hãy dùng DTO parser không có native Java object semantics.

## 16. Pattern-based ObjectInputFilter và các bẫy cấu hình

Java hỗ trợ tạo filter từ chuỗi pattern thông qua `ObjectInputFilter.Config.createFilter`. Một ví dụ hẹp trong ứng dụng legacy:

```java
import java.io.ObjectInputFilter;

ObjectInputFilter filter = ObjectInputFilter.Config.createFilter(
    "maxdepth=8;maxrefs=512;maxbytes=65536;maxarray=256;" +
    "com.example.messages.OrderMessage;!*"
);
```

Chuỗi minh họa ngân sách và cho phép class `com.example.messages.OrderMessage`; phần `!*` dự kiến **reject các classes khác** theo pattern matching của API. Thư viện/code thực tế cần kiểm tra **tên class đúng theo package**, toàn bộ nested types, arrays và cách filter áp cho String/primitive. Không thể copy chính xác chuỗi minh họa nếu DTO thật thuộc package khác.

### Thứ tự và độ rộng pattern quan trọng

Một pattern tổng quát như `com.example.**` có thể cho phép cả những classes không dành cho deserialization. Nếu classpath có classes mang side effects, allowlist package rộng có thể vô hiệu mục tiêu kiểm soát. Nên dùng **tập class tối thiểu** cần cho từng message format và kiểm thử graph thực tế.

### Không dựa vào pattern filter để parse data contract

`maxarray=256` và `maxbytes=65536` không nói rằng `orderId` chỉ được 64 ký tự ASCII hoặc quantity nằm từ 1–20. Những kiểm tra đó thuộc **business/schema validation**. Ngoài ra, một buffer được giải nén trước đó có thể tiêu tốn tài nguyên trước khi stream filter thấy bytes; đặt quotas ngay ở transport/ingress.

### Cấu hình global

Một JVM có thể được cấu hình serialization filter ở phạm vi ứng dụng/process qua cơ chế như system property `jdk.serialFilter` trên các JDK hỗ trợ. Chẳng hạn (ví dụ khái niệm, không phải chính sách dùng nguyên cho mọi deployment):

```text
-Djdk.serialFilter=maxdepth=8;maxrefs=512;maxbytes=65536;maxarray=256;!*
```

Policy này **từ chối mọi class mà không có allow rule**, vì vậy có thể phá các chức năng serialization hợp lệ của ứng dụng nếu bật mà không đánh giá workload. Không áp cứng cấu hình lên một service dùng nhiều message types mà chưa xác định graph và behavior. Cấu hình bảo mật cần được kiểm thử ở đúng JVM, container/application server và các libraries đang dùng.

## 17. JEP 415: context-specific filters và factory

Trong những JDK versions hỗ trợ JEP 415, cơ chế **filter factory** giúp chọn/kết hợp filters theo context thay vì chỉ một default global filter. Bài toán điển hình:

- Endpoint/cache A cần deserialize **một DTO đơn giản**.
- Legacy transport B có graph khác.
- Một process-wide filter quá rộng để phục vụ B có thể làm giảm bảo vệ của A.

Với filter factory, ứng dụng có thể định nghĩa **cơ chế kết hợp policy** dựa trên stream, call context hoặc thành phần khác theo API. Điều quan trọng nhất là **không cho per-stream filter “nới” mất global policy ngoài ý định**.

### Cảnh báo về lifecycle và cấu hình

- Filter factory cần được đăng ký/cấu hình **đúng thời điểm khởi tạo JVM/application** và theo các ràng buộc của JDK.
- Không giả định code có thể tùy ý đổi global filter factory sau khi runtime đã chạy.
- Xác minh những framework tự mở `ObjectInputStream` có đi qua factory/policy kỳ vọng không.
- Kiểm thử nhiều đường code dùng serialization trong cùng JVM, tránh policy dành cho một use case vô tình áp sang use case khác hoặc bị bypass.
- Cấu hình process-wide phải có người sở hữu rõ ràng; tránh nhiều thư viện độc lập ghi đè.

**JEP 290 và JEP 415 là defense in depth, không phải bằng chứng “native deserialization đã an toàn”.** Một class được phép vẫn có thể có logic sai, và nguồn stream chưa tin cậy không nên được trao cơ hội tạo graph tùy ý nếu nghiệp vụ có thể dùng một DTO format an toàn hơn.

## 18. Kiểm soát graph complexity và DoS

Deserialization có thể dùng nhiều tài nguyên do:

- **Array lớn:** memory allocation có thể tăng nhanh.
- **Graph quá sâu:** stack/recursion và validation lặp.
- **Nhiều references/objects:** áp lực GC, heap và CPU.
- **Strings/byte arrays lớn:** dù không bị class filter kiểm tra từng giá trị theo kỳ vọng.
- **Chained nested collections:** nhiều objects nhỏ tạo overhead lớn.
- **Compressed stream:** kích thước compressed nhỏ không chứng minh uncompressed size nhỏ.
- **Callbacks phức tạp:** sorting, hashing hoặc business logic có chi phí cao.

### Phòng vệ theo nhiều giới hạn

| Lớp | Giới hạn |
| --- | --- |
| Gateway/network | Maximum request bytes, thời gian đọc, concurrency |
| Base64/nén | Giới hạn bytes sau decode/decompress, compression ratio, nesting |
| Native deserializer | `maxdepth`, `maxrefs`, `maxarray`, `maxbytes` và class allowlist |
| Business validator | Field lengths, value ranges, collection sizes, uniqueness |
| Service execution | CPU/memory budgets, deadlines, rate limit |
| Authorization | Principal/resource/tenant policy trước các side effects |
| Isolation | Quyền filesystem/network/process tối thiểu |

**Một filter giới hạn stream bytes không thay quota ở gateway** nếu toàn bộ request đã được đọc vào RAM trước đó. Tương tự, một request timeout trong Java server không bảo đảm một callback trong cùng thread được dừng ngay; phải thiết kế resource budgets và chọn architecture phù hợp.

### Không benchmark ReDoS-like exhaustion bằng payload cực lớn

Không cần tạo những stream có hàng triệu references để kiểm chứng nguy cơ. Một bộ test bounded với class ngoài allowlist, mảng vượt threshold nhỏ và graph nested hợp lệ là đủ để phát hiện chính sách bị cấu hình sai; kiểm thử tải chuyên sâu phải dùng môi trường cô lập, hạn mức và quyền được phê duyệt.

## 19. Lựa chọn ưu tiên: DTO và schema-based serialization

Đối với API nhận dữ liệu từ browser, mobile app, webhook hoặc bên thứ ba, cách thiết kế tốt thường là **chỉ nhận dữ liệu**, không cho bytes quyết định Java object graph:

```json
{
  "orderId": "order-42",
  "quantity": 2
}
```

Ứng dụng chủ động chọn kiểu đích `OrderRequest`, parse JSON theo schema rồi xác thực business rule/authorization. Điều này giảm quyền điều khiển class graph của input, nhưng vẫn cần giới hạn parser và tránh polymorphic typing không an toàn.

### Ví dụ Java với Jackson và kiểm tra kiểu rõ ràng

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;

public final class OrderJsonReader {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final int MAX_BYTES = 16 * 1024;

    public record OrderRequest(String orderId, int quantity) {}

    public static OrderRequest decode(byte[] bytes) throws IOException {
        if (bytes == null || bytes.length < 1 || bytes.length > MAX_BYTES) {
            throw new IOException("INVALID_INPUT_SIZE");
        }

        JsonNode root = JSON.readTree(bytes);
        if (root == null || !root.isObject() ||
            root.size() != 2 ||
            !root.has("orderId") || !root.has("quantity") ||
            !root.get("orderId").isTextual() ||
            !root.get("quantity").isInt()) {
            throw new IOException("INVALID_INPUT_SHAPE");
        }

        String orderId = root.get("orderId").textValue();
        int quantity = root.get("quantity").intValue();
        if (orderId == null ||
            !orderId.matches("[A-Za-z0-9_-]{1,64}") ||
            quantity < 1 || quantity > 20) {
            throw new IOException("INVALID_ORDER_VALUES");
        }
        return new OrderRequest(orderId, quantity);
    }
}
```

Ví dụ dùng **JSON tree + field type checks** để thể hiện rõ business contract, không cho input tự chỉ định class Java. Đây là minh họa code học tập; khi triển khai thật:

- Đặt **request size limits** từ ingress, trước khi tạo `byte[]`.
- Dùng Jackson version được duy trì, **stream/depth/string-length constraints** phù hợp với tải dữ liệu.
- Nếu yêu cầu cấm duplicate JSON keys, bật parser-level duplicate-detection policy; kiểm tra behavior khi có keys trùng.
- Xác định rõ unknown fields, enum values, number coercion và date/time parsing.
- Không bật **default typing** hoặc polymorphic resolution rộng cho untrusted JSON.
- Validate quyền và resource existence **sau parse nhưng trước side effects**.
- Không nên dùng chung một `ObjectMapper` bị thay đổi cấu hình đồng thời giữa requests; cấu hình hoàn chỉnh trước khi sử dụng.

### “JSON không có gadget chains” là khẳng định quá rộng

Một số thư viện JSON/object mappers có khả năng **polymorphic deserialization**, setter injection, custom deserializers hoặc constructor hooks. Nếu ứng dụng nhận `@class`, `@type` hoặc discriminator và cho phép lựa chọn lớp ngoài allowlist, rủi ro tương tự về **class selection** có thể xuất hiện. Vì vậy tránh generic `Object.class` + default typing với input ngoài, ưu tiên **DTO cố định** và danh sách subtype đã được duyệt.

## 20. DTO, business invariants và authorization sau parsing

Một DTO hợp lệ về cú pháp không chứng minh thao tác có quyền:

```json
{
  "orderId": "order-other-tenant",
  "quantity": 2
}
```

`orderId` có thể đúng regex nhưng thuộc người dùng khác. Luồng xử lý phải xác minh principal và object:

```java
// Pseudocode business service; repository/policy do ứng dụng cung cấp.
OrderJsonReader.OrderRequest request = OrderJsonReader.decode(body);

Order order = orderRepository.findById(request.orderId());
if (order == null) {
    throw new NotFoundException();
}
if (!accessPolicy.canUpdate(authenticatedPrincipal, order)) {
    throw new ForbiddenException();
}
orderService.updateQuantityWithPolicy(
    order.id(), request.quantity(), authenticatedPrincipal
);
```

Trong hệ đa tenant, policy cần xét **principal + action + resource + tenant + trạng thái** và kiểm tra quyền tại thời điểm ghi khi cần. Không tin một `tenantId` hoặc `role` do client gửi chỉ vì DTO validator chấp nhận string.

### Mass assignment không giống native deserialization RCE

Ví dụ code generic nhận JSON object rồi copy toàn bộ fields vào entity có thể cho input sửa `isAdmin`, `ownerId` hoặc `unitPrice`. Đây là **mass assignment / over-posting**, không nhất thiết có gadget chain. Bảo vệ bằng DTO write model có field allowlist và service policy. Native serialization còn có rủi ro **callbacks khi khôi phục graph**; hai vấn đề cần phòng vệ riêng.

### Hạn chế side effects ngay trong constructors/setters

Ngay cả DTO parser cũng nên tránh constructors/setters thực hiện network calls, ghi file hoặc cấp quyền chỉ vì một field được parse. Tốt hơn là parse thành **data object không có side effects**, validate, authorize và gọi service command cụ thể sau đó.

## 21. Khi phải tiếp tục sử dụng Java native serialization ở legacy system

Có những hệ thống chưa thể chuyển format ngay do storage cũ, session replication hoặc protocol đối tác. Khi đó áp dụng một **migration/containment plan** thay vì xem `ObjectInputFilter` là kết thúc công việc.

### Thứ tự ưu tiên đề xuất

1. **Khoanh vùng sink**: lập danh sách nơi gọi `ObjectInputStream` hoặc framework deserializer, nguồn bytes và owner.
2. **Loại bỏ đường công khai**: không chấp nhận stream từ HTTP clients/đối tác nếu có thể chuyển sang DTO/JSON/Protobuf.
3. **Giới hạn người gửi**: authenticated producer identities, mTLS/authorization khi phù hợp, tenant/queue policy, không nhầm mạng nội bộ với nguồn tin cậy.
4. **Cố định graph**: stream/filter factory allowlist **những classes thực sự cần**, từ chối classes khác.
5. **Đặt budgets**: max input bytes, depth, references, arrays, decompressed size và execution limits.
6. **Giảm quyền runtime**: process/container không có filesystem/network/secrets ngoài nhu cầu.
7. **Tách validation khỏi side effects**: sau deserialize, kiểm tra fields, object state, quyền và business contract.
8. **Quan sát lỗi**: audit rejected classes/limits ở dạng structured event, không log raw stream chứa bí mật.
9. **Versioning/migration**: tạo schema định dạng mới, thử nghiệm đọc legacy records ở worker/quarantine riêng rồi ghi lại dưới format mới.
10. **Tắt dần native format**: ngừng ghi stream mới, theo dõi tỷ lệ đọc legacy và loại bỏ dependency/sink cuối.

### Không tự động convert mọi legacy blob

Một “migration job” đọc hàng triệu blobs từ DB qua `readObject` cũng là một **deserialization sink**, dù HTTP endpoint đã được tắt. Nếu dữ liệu quá khứ có thể bị attacker ảnh hưởng, converter cần **cùng filters, quotas và isolation**, cùng policy cho output records. Không chạy converter với quyền quản trị rộng chỉ vì “mục đích bảo trì”.

### Giữ hai đường đọc tách biệt

Khi đang chuyển hệ thống, API mới nên nhận **format mới có schema**; một worker giới hạn có thể xử lý **legacy records** từ nguồn được quản lý và ghi kết quả đã sanitize/validate vào store mới. Tránh endpoint tự đoán format rồi gọi native deserializer nếu JSON parse lỗi — đây là **fallback không an toàn**.

## 22. Serialization proxy pattern cho invariant của class

**Serialization proxy pattern** giúp một class Java kiểm soát dạng đại diện được serialize và khôi phục, thông qua `writeReplace` và `readResolve` phù hợp. Đây là kỹ thuật **thiết kế class invariants/versioning**, không phải giấy phép để nhận arbitrary native streams.

Ví dụ tối giản về tư tưởng:

```java
import java.io.InvalidObjectException;
import java.io.ObjectInputStream;
import java.io.Serializable;

public final class SafeRange implements Serializable {
    private static final long serialVersionUID = 1L;
    private final int min;
    private final int max;

    public SafeRange(int min, int max) {
        if (min < 0 || max < min || max > 1000) {
            throw new IllegalArgumentException("INVALID_RANGE");
        }
        this.min = min;
        this.max = max;
    }

    private Object writeReplace() {
        return new Proxy(min, max);
    }

    private void readObject(ObjectInputStream stream)
            throws InvalidObjectException {
        throw new InvalidObjectException("PROXY_REQUIRED");
    }

    private static final class Proxy implements Serializable {
        private static final long serialVersionUID = 1L;
        private final int min;
        private final int max;

        Proxy(int min, int max) {
            this.min = min;
            this.max = max;
        }

        private Object readResolve() {
            return new SafeRange(min, max);
        }
    }
}
```

Giá trị được khôi phục qua constructor `SafeRange`, nên invariant được kiểm tra. Nhưng vẫn có những điều cần ghi nhớ:

- Stream có thể chứa **classes khác**, không được bảo vệ chỉ bằng proxy của `SafeRange`.
- `readResolve` là một callback được gọi trong khi deserialize; nếu code trong callback gây side effects, rủi ro vẫn tồn tại.
- Filter allowlist cho serialization proxy cần cho phép **Proxy class** hợp lệ thay vì chỉ `SafeRange`, và kiểm thử kỹ graph thực tế.
- `SafeRange` là value object; pattern này không thay authorization trên những resources có quyền.
- Migration sang DTO format vẫn nên được ưu tiên cho untrusted inputs.

## 23. Đánh giá thư viện, classpath và dependency risk

Rủi ro của Java serialization có thể đổi **khi không hề sửa code `readObject`** vì dependencies thêm classes hoặc nâng phiên bản. Đây là vấn đề *transitive dependency surface*.

### Những điểm nên lưu ý trong dependency review

- Có thư viện nào kéo theo các classes có custom `readObject`, `readResolve`, `Externalizable` hoặc behavior trong collections/comparators không?
- Framework có bật native Java serialization theo mặc định ở một component nào không?
- Có JMS/RMI/session/cache serializer nào có chính sách class filtering riêng và bị bỏ qua khi chuyển môi trường không?
- Có JDK update làm đổi serialization filter factory/default behavior không?
- Một package allowlist quá rộng có vô tình cho các class mới sau upgrade không?
- Runtime có còn dùng Java native serialization **ở nơi user-controllable bytes đi vào** không?

### Cách kiểm chứng có căn cứ

SCA/dependency scanning và advisories có ích để xác định các phiên bản dễ bị ảnh hưởng. Nhưng một package trong dependency tree **không tự chứng minh exploitability**: cần có **reachable sink, attacker control, filter behavior và runtime conditions**. Ngược lại, “chưa có advisory” cũng không phải lý do cho untrusted streams vào `ObjectInputStream`.

**Không dùng gadget payload phổ biến như đơn vị kiểm thử duy nhất.** Một payload thất bại có thể do thiếu class, version khác hoặc filter, trong khi những đường rủi ro khác còn tồn tại. Kiểm thử bất biến **không deserialize classes ngoài allowlist** bền vững hơn.

## 24. Logging, lỗi và quan sát khi filter từ chối dữ liệu

Một ứng dụng có thể bắt `IOException`, `InvalidClassException`, `ClassNotFoundException` hoặc lỗi phát sinh khi deserialize. **Không bắt mọi lỗi rồi tiếp tục tin object dang dở**. Với stream không hợp lệ hoặc filter reject, hệ thống nên coi request/message là **không hợp lệ** và không thực hiện side effects.

| Tình huống | Hành vi phù hợp |
| --- | --- |
| Không có bytes, header stream sai | Reject, không fallback sang parser nguy hiểm |
| Class không thuộc filter | Reject với mã lỗi ổn định; không nới allowlist tự động |
| Graph vượt giới hạn | Reject; áp quota và giảm resource consumption |
| `serialVersionUID` không tương thích | Lỗi schema/versioning; đưa vào migration/quarantine nếu được phép |
| Data field không đúng invariants | Reject; không lưu lại object lỗi hoặc tạo business event |
| AuthN/AuthZ thất bại | Không đọc/sửa resource ngoài quyền |
| Cache/queue ghi object không được phép | Dừng job theo policy, alert vận hành và cô lập nguồn |
| Filter factory không hoạt động | Startup/configuration failure theo policy thay vì silently unfiltered |

### Log vừa đủ, tránh chứa secrets

Thay vì log raw serialized bytes, stack trace đầy đủ trong response hoặc object graph có dữ liệu riêng tư, ghi **structured event**:

```json
{
  "eventType": "serialization.input.rejected",
  "reason": "CLASS_NOT_ALLOWED",
  "component": "legacy-import",
  "requestId": "req-8f1a",
  "filterPolicyVersion": "legacy-order-v4"
}
```

Không đưa raw class names hoặc serialized field values vào metric labels không giới hạn. Nếu cần forensic detail, giới hạn quyền đọc và retention; tránh log token, session object hoặc secrets vô tình có trong graph.

### Error details không phải response public

Một client không cần biết toàn bộ classpath hoặc tên internal gadget class để sửa lỗi request. Trả error code đơn giản, không lộ class definitions, stack traces, filesystem paths, credentials hoặc network addresses.

## 25. Ma trận kiểm thử Java serialization theo ranh giới tin cậy

Một bộ test không nên bắt đầu bằng việc chạy gadget payload thực thi command. Nên xác nhận **các bất biến có thể kiểm tra an toàn**: untrusted stream không được nhận nếu policy cấm, class ngoài allowlist bị từ chối trước callback, graphs vượt ngân sách không đi qua và business action không xảy ra khi message bị reject.

| Nhóm | Input/tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| Valid stream | Một `OrderMessage` nhỏ được server test tạo | Deserialize được theo policy |
| Empty stream | Mảng bytes rỗng | Reject, không có side effect |
| Truncated header | Bị cắt trước stream header đầy đủ | Reject với lỗi có kiểm soát |
| Wrong format | JSON bytes đưa vào Java deserializer | Reject, không fallback tùy ý |
| Class không được phép | Một class test khác `OrderMessage` | Filter REJECT trước callback |
| Sai root type | Serialized string/primitive wrapper phù hợp định dạng nhưng không phải DTO root | Reject |
| Array không được phép | Array test có class không thuộc policy | Reject |
| Array vượt threshold | Mảng trong lab lớn hơn `maxarray` | Reject trước khi dùng cho nghiệp vụ |
| Graph depth vượt threshold | Nested graph ngắn trong test có độ sâu vượt policy | Reject |
| References vượt threshold | Đồ thị nhiều references hơn quota | Reject |
| Stream bytes vượt threshold | Payload vượt cap nhỏ trong test | Reject trước tạo stream |
| Dữ liệu String quá dài | `orderId` dài hơn business schema | Reject sau parse hoặc sớm ở format mới |
| Field sai range | `quantity = -1` hoặc `quantity = 999` | Reject, không cập nhật order |
| Thiếu field/default value | Stream cũ không có state cần thiết | Validation từ chối hoặc migration có chủ đích |
| serialVersionUID không khớp | Fixture tạo từ version khác | Lỗi tương thích được phân loại |
| Trùng phiên bản nhưng sai invariant | Graph hợp lệ về format, field sai policy | Reject, không tin version ID |
| Class ngoài allowlist trong nested graph | Root hợp lệ, child class lạ | Reject graph, không chỉ check root |
| Proxy class không thuộc policy | Dynamic proxy test | Reject theo filter behavior |
| Stream filter bị bỏ quên | Một code path không đăng ký filter | Test fail, không cho unfiltered input |
| Filter factory kết hợp sai | Per-stream policy vô tình nới global filter | Test fail với class đã được global policy chặn |
| Bytes do producer chưa xác thực | Message từ queue producer ngoài quyền | Reject trước deserialization nếu policy yêu cầu |
| Same object khác tenant | DTO hợp lệ trỏ resource tenant khác | Authorization deny |
| Legacy cache blob | Data từ cache do user input trước đó ảnh hưởng | Cùng policy khi đọc lại |
| Nén input | Dữ liệu nén có độ phình vượt quota | Chặn trước hoặc trong giải nén |
| Retry lỗi | Stream reject rồi service retry | Không đổi sang reader ít an toàn hơn |
| Logging | Stream bị reject | Không log secrets/raw graph, có correlation ID |
| Upgrade JDK/library | Runtime/cache serializer được nâng version | Security regression tests vẫn pass |
| Migration sang JSON | Một message mới có schema hợp lệ | Được đọc qua DTO parser, không dùng native fallback |

### Ba nhóm kết luận phải tách biệt

**Format safety:** stream có đúng serialization grammar và tương thích class không?

**Class/graph policy:** những classes, arrays, depths, references, bytes có được phép không?

**Business security:** principal có quyền thao tác trên object, state có hợp lệ và có side effect ngoài dự kiến không?

Một test chỉ trả `InvalidClassException` có thể chứng minh filter reject class trong đường thử, **chưa chứng minh toàn service không có sink khác hoặc mọi loại gadget đã bị vô hiệu**. Việc trả `200` khi đọc DTO đúng cũng không chứng minh authorization.

## 26. JUnit tests: filter phải chặn class khác trước callback

Ví dụ JUnit 5 dưới đây giả sử lớp `LegacyOrderReader` của phần 15 nằm trong cùng package test, để có thể tạo message test và dùng `decode`. Đây là **benign test fixture**, không phải gadget chain dùng để khai thác.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.Serializable;
import org.junit.jupiter.api.Test;

final class SerializationPolicyTest {
    private static byte[] serialize(Serializable obj) throws IOException {
        var bytes = new ByteArrayOutputStream();
        try (var out = new ObjectOutputStream(bytes)) {
            out.writeObject(obj);
        }
        return bytes.toByteArray();
    }

    private static class UnapprovedEvent implements Serializable {
        private static final long serialVersionUID = 1L;
        static int callbacks = 0;

        private void readObject(ObjectInputStream input)
                throws IOException, ClassNotFoundException {
            callbacks++;
            input.defaultReadObject();
        }
    }

    @Test
    void acceptsSmallAllowedMessage() throws Exception {
        var message = new LegacyOrderReader.OrderMessage();
        message.orderId = "order-42";
        message.quantity = 2;

        var decoded = LegacyOrderReader.decode(serialize(message));
        assertEquals("order-42", decoded.orderId);
        assertEquals(2, decoded.quantity);
    }

    @Test
    void rejectsUnapprovedClassBeforeItsCallback() throws Exception {
        UnapprovedEvent.callbacks = 0;
        byte[] stream = serialize(new UnapprovedEvent());

        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(stream));
        assertEquals(0, UnapprovedEvent.callbacks);
    }

    @Test
    void rejectsInvalidRootOrStreamSize() throws Exception {
        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(new byte[0]));
        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(serialize("not-an-order")));
        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(new byte[70_000]));
    }

    @Test
    void rejectsBusinessInvariantAfterParsing() throws Exception {
        var message = new LegacyOrderReader.OrderMessage();
        message.orderId = "order-42";
        message.quantity = -1;

        assertThrows(IOException.class,
            () -> LegacyOrderReader.decode(serialize(message)));
    }
}
```

### Điều test thực sự chứng minh

- Một DTO hợp lệ được phép qua filter **trong đường test**.
- Một class test không được duyệt bị từ chối, và callback đếm không được chạy.
- Stream sai type/size không được dùng làm `OrderMessage`.
- Business rule kiểm tra `quantity` vẫn hoạt động sau deserialization.

### Điều test không chứng minh

- Không chứng minh mọi framework hoặc nested stream của service đang áp cùng filter.
- Không chứng minh không còn gadget trên toàn classpath.
- Không kiểm tra network egress, DB authorization hoặc session expiry.
- Không kiểm tra trực tiếp graph sâu hoặc arrays — các case đó cần fixture riêng với limits nhỏ.
- Không kiểm tra logging/proxy/cache/queue integration.

**Khi kiểm thử cho dự án thật**, dùng DTO và package thực tế, đúng JUnit/runtime version, và chạy dưới CI có limits. Tránh test với class có side effects phá hoại; một counter hoặc callback ghi vào test spy là đủ để quan sát điều kiện lọc.

## 27. Integration test: nguồn bytes, filter factory và quyền truy cập

Unit test cho `LegacyOrderReader` không bao phủ trường hợp framework deserialize object trong JMS, RMI hoặc session manager. Cần kiểm tra **đường ứng dụng thực sự sử dụng**, đặc biệt khi có nhiều tầng.

```mermaid
flowchart TD
    T["Test producer / HTTP client"] --> G["Gateway / broker / cache"]
    G --> V["Giới hạn bytes + principal"]
    V --> D["Chọn serializer và ObjectInputFilter"]
    D --> R["Resolve graph trong sandbox/service"]
    R --> B["Schema + object authorization"]
    B --> S["DB/storage/side effect"]
    D -.-> N["Rejected class/graph -> không gọi callback"]
    B -.-> X["Cross-tenant -> không mutation"]
    S --> O["Logs/metrics và kết quả test"]
```

### Quy trình thực hành trong staging

1. **Liệt kê consumer**: HTTP endpoint, queue consumer, cache reader, session deserializer, batch migration job.
2. **Ghi nhận serializer thực tế**: native Java serialization hay JSON/Protobuf; không đoán từ tên file `.bin`.
3. **Xác định caller authority**: producer identity, broker ACL, network boundary và ai có thể sửa serialized bytes.
4. **Gửi một allowed DTO fixture** và xác minh business flow hợp lệ.
5. **Gửi một test class ngoài allowlist** (counter callback vô hại), xác nhận bị từ chối trước callback.
6. **Dùng fixture bounded** để kiểm tra maxdepth/maxarray/maxrefs/maxbytes hoạt động ở đường transport thực.
7. **Kiểm tra stream-specific + process filter** khi app có nhiều code paths; đảm bảo filter factory không làm yếu policy.
8. **Xác minh object authorization** bằng hai principal/tenant test, không có DB mutation khi sai quyền.
9. **Thử failure path**: stream bị truncate/corrupt, message retry, dead-letter queue và logging không lộ serialized secrets.
10. **Ghi bằng chứng**: JDK version, dependency versions, class allowlist, filter policy version, resource limits và những đường code chưa kiểm thử.

### Đặt message vào dead-letter queue cũng cần chính sách

Nếu một consumer reject message, framework có thể retry liên tục hoặc gửi raw bytes sang **dead-letter queue (DLQ)**. DLQ không nên tự động được một service quyền cao khác deserialize mà không filter. Hãy giới hạn quyền truy cập, thời gian lưu và dữ liệu nhạy cảm; khi vận hành cần xem một message bị chặn, ưu tiên **metadata/diagnostic đã sanitize**, không mở serialized object qua công cụ desktop tùy ý.

### Không dùng production để thử payload gây DoS

Để kiểm tra giới hạn graph, dùng kích thước nhỏ trong môi trường isolated/staging, đặt timeouts và resource caps. Không tạo stream cực lớn hoặc thử gadget chain thực thi lệnh chỉ để “chứng minh” filter được bật. Mục tiêu là **chứng minh invariant không vượt policy**, không gây gián đoạn dịch vụ.

## 28. Các hiểu lầm phổ biến cần loại bỏ

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “`readObject` chỉ parse bytes, không thực thi logic.” | Native deserialization có thể gọi callbacks/construct graph với class behavior |
| “Chỉ lớp implement Serializable mới có quyền thực thi mọi code.” | Rủi ro còn liên quan native object graph, resolve/proxy, callbacks và lớp phụ thuộc; phải xem từng cơ chế |
| “Ép kiểu sau `readObject` sẽ chặn exploit.” | Side effects có thể xảy ra **trước khi cast** |
| “Stream có `AC ED 00 05` nên đáng tin.” | Header chỉ liên quan format, không xác minh nguồn |
| “`serialVersionUID` là chữ ký bảo mật.” | Nó là version compatibility identifier, không phải cryptographic authentication |
| “Base64 đã mã hóa an toàn.” | Base64 chỉ là encoding |
| “Dữ liệu từ Redis/DB nội bộ không còn untrusted.” | Storage không nâng trust của dữ liệu ban đầu |
| “TLS là đủ để nhận bất kỳ object graph.” | Authenticated producer vẫn có thể gửi graph ngoài policy |
| “Chặn một gadget class được biết là xong.” | Classpath và gadget surface thay đổi; ưu tiên deny native input hoặc allowlist |
| “Allowlist package `com.example.**` luôn an toàn.” | Package rộng có thể chứa classes có callback/side effects không dự kiến |
| “`ObjectInputFilter` kiểm tra mọi string field.” | Filter callbacks có semantics/coverage cụ thể; cần business schema validation |
| “`ObjectInputFilter` tự xác minh tenant.” | Không; authorization là trách nhiệm nghiệp vụ |
| “`UNDECIDED` nghĩa là reject.” | Cần xem composition/factory; đừng giả định |
| “Có filter rồi không cần size limits.” | Cần chặn request bytes trước khi cấp phát và giải nén |
| “Chuyển sang JSON là giải quyết mọi lỗ hổng.” | JSON polymorphic typing, coercion, mass assignment và side effects vẫn cần kiểm soát |
| “Migration job có quyền admin nên có thể đọc mọi legacy blob.” | Job cũng là deserialization sink; cần filter, isolation, quotas và provenance |
| “Không có CVE là không có rủi ro.” | Code path và policy vẫn có thể chứa lỗi riêng |

## 29. Tình huống tự đánh giá

### Tình huống A — API nhận bytes Base64 rồi readObject

Một endpoint nhận JSON chứa `payloadBase64`, decode thành bytes và gọi `ObjectInputStream.readObject`, sau đó cast về `OrderMessage`.

**Phân tích:** Base64 không xác thực nguồn hoặc làm object stream an toàn; cast xảy ra sau khi graph đã được đọc. Thiết kế ưu tiên là nhận JSON DTO có schema cố định. Nếu là legacy bất khả kháng, giới hạn bytes trước decode, xác minh provenance, filter graph và cô lập logic; vẫn áp authorization.

### Tình huống B — Producer và consumer cùng nằm trong private network

Một service producer có quyền ghi queue chứa `ObjectMessage`. Consumer có quyền database rộng và đọc object tự do, vì “chỉ nội bộ”.

**Phân tích:** Private network không chứng minh producer bytes đáng tin, đặc biệt khi producer xử lý dữ liệu từ client hoặc có thể bị chiếm quyền. Dùng schema-based message hoặc class filter, broker ACL, mTLS/identity, service least privilege và quota.

### Tình huống C — serialVersionUID đã đổi để “vá lỗ hổng”

Developer tăng `serialVersionUID` và kết luận các stream nguy hiểm trước đó không đọc được.

**Phân tích:** Đây không phải cơ chế bảo mật. Nó có thể làm hỏng compatibility với dữ liệu cũ, không ngăn stream có class descriptors/version phù hợp hoặc các sinks khác. Sửa ranh giới untrusted deserialization, class filters và classpath, không chỉ đổi version number.

### Tình huống D — Filter dùng package wildcard

Ứng dụng cho phép `com.company.**` vì muốn ít phải cập nhật cấu hình. Trong package đó có một class có custom `readObject` làm network I/O.

**Phân tích:** Filter cho package quá rộng có thể cho những classes không cần thiết. Chuyển sang tập class cụ thể đã review, hạn chế graph và sửa side effects trong callback; tốt nhất dùng DTO parser thay native stream cho nguồn ngoài.

### Tình huống E — Filter trả UNDECIDED cho class lạ

Custom filter kiểm tra `maxdepth` nhưng với class không thuộc allowlist trả `UNDECIDED`, và không có final deny policy.

**Phân tích:** `UNDECIDED` không chắc bị từ chối. Phải kiểm tra composition/factory và test class lạ thực sự bị reject. Trong allowlist hẹp, trả `REJECTED` cho class không thuộc tập nếu phù hợp với cơ chế filter đang dùng.

### Tình huống F — Cập nhật dependencies mà không sửa deserializer

Sau nâng cấp một thư viện transitive, classpath có thêm types phức tạp. Endpoint `readObject` vẫn như cũ, team không chạy security tests.

**Phân tích:** Gadget surface có thể đổi theo classpath. Dependency review và regression tests về filter/graph phải chạy khi update. Nhưng sự có mặt của thư viện cũng **không tự chứng minh** có một exploit reachable; cần kiểm tra source-to-sink.

### Tình huống G — JSON request cho client chọn @class

Ứng dụng đã ngừng `ObjectInputStream` nhưng bật cơ chế polymorphic mapping cho user tự gửi class name bất kỳ.

**Phân tích:** Mục tiêu giảm native class-graph control chưa đạt nếu JSON vẫn cho user chọn arbitrary types. Dùng target DTO cố định, subtype allowlist rõ và tránh default typing rộng.

### Tình huống H — Legacy import được chạy với quyền admin

Một batch job nhập các `.ser` file được lưu nhiều năm trước và đọc chúng trong process có quyền đọc toàn bộ database.

**Phân tích:** Storage/mốc thời gian không làm stream đáng tin. Di chuyển vào worker cô lập có class filter, quotas và quyền tối thiểu; chuyển sang format mới sau khi validate, và audit những kết quả bị reject.

### Tình huống I — Root type đúng nhưng tenant sai

Message deserialize thành công thành `OrderMessage` và có `quantity = 2` hợp lệ; `orderId` lại thuộc tenant khác.

**Phân tích:** Đây là **object authorization failure**, không phải bằng chứng filter thất bại. Filter giữ graph theo policy, còn service phải kiểm tra principal/resource/tenant trước khi update.

### Tình huống J — ObjectInputFilter được bật ở một test nhưng không ở cache

API trực tiếp có per-stream filter, còn cache serializer của framework dùng `ObjectInputStream` nội bộ không qua cùng cấu hình.

**Phân tích:** Review chỉ một code path là chưa đủ. Kiểm tra mọi sink, process/global factory và framework integration; nếu không thể kiểm soát, thay serializer hoặc cô lập component.

## 30. Những điều kiện biên dễ bị bỏ sót

### Root class đúng không bảo đảm nested graph đúng

Một `OrderMessage` có thể chứa một field là `Object` hoặc collection của các objects khác khi ứng dụng thay đổi DTO. Nếu filter chỉ nhìn **root type** sau khi `readObject`, nested objects vẫn được khôi phục trước khi check root thành công. Cần test **tập classes của toàn graph**, kể cả classes được thêm khi sửa DTO hoặc cập nhật dependencies.

### Arrays và collections cần policy riêng

Một class DTO có `List<LineItem>` sẽ liên quan đến implementation classes của collection trong stream. Không chỉ cho `LineItem` rồi giả định mọi object trong graph là `LineItem`. Nếu bắt buộc dùng native serialization, cần xem xét **collection classes, array types, element types và size limits**, tránh allowlist toàn bộ `java.*` chỉ để làm cho stream chạy.

### Dynamic proxy và interface không phải class list đơn giản

Một proxy object có thể mang interfaces, invocation handler và graph phụ thuộc. Nếu ứng dụng không cần proxy objects trong serialized messages, nên **không cho chúng đi qua**. Nếu một legacy integration cần proxy hợp lệ, phải review đầy đủ class graph và filter factory behavior; không suy rằng “interface đã được allow” tương đương handler cũng an toàn.

### Object identity và shared references

Java serialization có thể phục hồi references dùng chung hoặc vòng tham chiếu. Business code không nên mặc định rằng một graph luôn là tree không có aliasing, trừ khi định dạng/schema đảm bảo. Với domain objects có quyền, việc hai fields tham chiếu cùng instance có thể ảnh hưởng cập nhật state nếu service xử lý object trực tiếp; ưu tiên **copy DTO values vào domain model do server quản lý** thay vì gắn graph deserialize làm entity chính thức.

### Validation chạy trong readObject chưa giải quyết nested callback

Một class có `readObject` kiểm tra quantity và reject không hợp lệ, nhưng các nested objects có thể đã được khôi phục trong `defaultReadObject()`. Vì vậy validation callback hữu ích cho **object invariant**, không thay **pre-graph class filtering** hoặc quyết định không nhận stream.

### Serialize ngược lại cũng cần review

`ObjectOutputStream.writeObject` có thể gọi `writeObject` hoặc `writeReplace`, và graph có thể chứa secrets hoặc references ngoài ý định. Dù trọng tâm rủi ro code execution thường là **deserialization**, một luồng output cũng cần giới hạn những fields được serialize, nơi lưu bytes và vòng đời retention.

### Không dùng một stream hai lần sau lỗi

Sau `ObjectInputStream` lỗi do format/class/filter, stream có thể ở trạng thái không phù hợp cho tiếp tục đọc. Không thử `readObject` tiếp hoặc chuyển sang một parser lỏng hơn. Đóng stream, đưa message sang error/DLQ handling có policy và tránh reprocess vô hạn.

## 31. Checklist triển khai và code review

### Xác định phạm vi và nguồn

1. Có lập danh sách **mọi** `ObjectInputStream`, `readObject`, `readUnshared`, `ObjectMessage`, RMI/JMX/session/cache serializers và legacy import paths chưa?
2. Đã biết **ai có thể tạo/sửa bytes** trước mỗi sink, kể cả dữ liệu từ DB, cache, queue hoặc file export chưa?
3. Có khả năng **bỏ native Java serialization** cho các endpoints nhận dữ liệu từ client, bằng DTO/schema-based format không?
4. Native deserialization có được xem là boundary rủi ro cao ngay cả khi classpath “toàn thư viện nội bộ” không?
5. Có phân biệt **format detection** với authentication/integrity của nguồn bytes không?
6. Đã ghi rõ runtime/JDK, framework, serializer versions và những đường đi qua proxy/queue chưa?

### Lọc và tài nguyên

7. Mỗi native deserialization sink có `ObjectInputFilter`/framework class filter **hiệu lực thực tế** không?
8. Filter có dùng **allowlist hẹp** các classes được review, không phải denylist vài gadgets đã biết không?
9. Những classes được phép có callback `readObject`/`readResolve`/`readExternal` hoặc side effects cần kiểm soát không?
10. Classes ngoài allowlist có thực sự bị **REJECTED**, không chỉ để `UNDECIDED` mà không có final deny không?
11. Có xác minh pattern filter đúng syntax, class names và order, tránh package wildcard quá rộng không?
12. Có giới hạn **depth, refs, arrays, stream bytes**, và input body/decompressed bytes từ **trước** khi cấp phát không?
13. Có kiểm tra **nested objects**, dynamic proxies, arrays, collection implementations, references và object graph cycles không?
14. Global filter và per-stream filters có được kết hợp đúng qua **filter factory** ở JDK/runtime đang chạy không?
15. Có một owner rõ ràng cho filter configuration, versioning và thay đổi khi cập nhật classpath không?
16. Callback hoặc parser bị lỗi có **fail closed**, không fallback sang unfiltered reader không?

### Dữ liệu và phân quyền

17. Có validate DTO/root type, field types, lengths, ranges, enum values, collection sizes và object invariants không?
18. Có hiểu rằng **String/primitive field values không được ObjectInputFilter kiểm tra như một schema validator** không?
19. Sau parse có xác minh **principal, action, resource, tenant và trạng thái** trước side effects không?
20. Có tránh truyền graph được deserialize trực tiếp làm domain entity hoặc service object có quyền cao không?
21. Có tách việc **chấp nhận dữ liệu** khỏi việc gọi lệnh, query, template, filesystem hoặc network sink không?
22. Có tránh Jackson default typing/polymorphic class selection rộng nếu chuyển sang JSON không?
23. Có tránh mass assignment các trường `role`, `isAdmin`, `ownerId`, `price`, `status` không?

### Deployment, vận hành và kiểm thử

24. Process đọc legacy streams có **least privilege**, network egress và filesystem access chỉ trong phạm vi cần thiết không?
25. Có quota concurrency, timeouts, memory/CPU budgets và rate limiting để giảm DoS không?
26. Queue/cache/session provider có class-filter, ACL và serializer policy nhất quán với service không?
27. DLQ/retry/backup/migration jobs có tránh đọc raw stream bằng tool quyền cao không?
28. Logs có tránh raw serialized bytes, credentials, session state và classpath internals không?
29. Error responses có mã ổn định, không tiết lộ stack traces hoặc implementation details không?
30. Unit tests có **allowed DTO**, wrong root type, class ngoài allowlist, callback counter, invalid fields, stream size và corrupt stream không?
31. Integration tests có xác minh đúng **serializer được framework chọn** và filter factory trong production topology không?
32. Các negative tests có kiểm tra **không có DB write, filesystem/network side effect hoặc cross-tenant mutation** không?
33. Khi upgrade JDK, dependencies, class definitions và serializer config, có chạy regression suite về class/graph policy không?
34. Nếu vẫn còn legacy format, có **kế hoạch migration và tiêu chí ngừng dùng ObjectInputStream** không?
35. Báo cáo review có phân biệt **“có sink”**, **“attacker kiểm soát bytes”**, **“graph đi qua filter”** và **“tác động đã được chứng minh”** không?

## 32. Tổng kết

**Java serialization là cơ chế lưu/khôi phục object graph chứ không chỉ parse dữ liệu thuần.** Khi `ObjectInputStream` đọc stream, runtime có thể resolve classes, tạo object, khôi phục references và kích hoạt callbacks. Nếu bytes xuất phát từ nguồn chưa tin cậy, những hành vi này có thể vượt qua giả định rằng input chỉ là data và dẫn tới gadget chains, DoS hoặc state không hợp lệ.

Thiết kế phòng vệ ưu tiên theo thứ tự:

1. **Không nhận native Java object streams từ client/nguồn không tin cậy** nếu có thể dùng DTO với format/schema rõ ràng.
2. Nếu chưa thể bỏ native serialization, **giới hạn nguồn gửi** và tách đường import/legacy trong môi trường có quyền tối thiểu.
3. **Lọc class graph bằng ObjectInputFilter**, JEP 290/JEP 415 khi JDK hỗ trợ; dùng allowlist hẹp và budgets cho depth/references/arrays/bytes.
4. **Validate business data sau parse**, không coi filter/class cast/serialVersionUID là chứng cứ object có quyền hợp lệ.
5. **Kiểm tra authorization ở nơi thực hiện side effect**, kể cả file, order, tenant, workflow và service-to-service calls.
6. **Giữ phòng vệ xuyên pipeline:** ingress limits, broker/cache/session serializers, migration/DLQ, logging, dependency upgrades và regression tests.

**Ghi nhớ:** *Trong Java deserialization, một stream có thể được hiểu như yêu cầu khôi phục một hệ đối tượng với hành vi của lớp, không phải chỉ một bản ghi dữ liệu.* Vì vậy bảo mật phải bắt đầu **trước `readObject`**, tiếp tục trong **class/graph filtering**, rồi hoàn tất bằng **schema validation, authorization và interpreter-safe APIs**. Một stream parse thành công hoặc một class version khớp không đủ chứng minh an toàn.
