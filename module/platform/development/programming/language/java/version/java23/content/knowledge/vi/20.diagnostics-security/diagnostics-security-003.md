# Chẩn đoán khai báo serialization sai bằng JFR khi phải tương thích dữ liệu sẵn có

> Cập nhật ngày 29-11-2026 theo JDK 27. JFR Deserialization Event (`jdk.Deserialization`) đã có từ Java 17 và dùng được trên JDK 27, không phải preview hay incubator. Serialization Filter API (`ObjectInputFilter`) ổn định từ Java 9. Bộ lọc không được bật mặc định: ứng dụng phải cấu hình rõ ràng. Bài này dùng JFR để quan sát hoạt động deserialization và dùng serial filter để giới hạn class/độ phức tạp của object graph; hai cơ chế có mục đích khác nhau.

Khi ứng dụng phải đọc file, cache, message hoặc bản ghi Java Serialization đã tồn tại nhiều năm, việc thay đổi class có thể gây `InvalidClassException`, `ClassNotFoundException`, `StreamCorruptedException` hoặc lỗi validation. Đồng thời, việc nới allow-list để đọc được dữ liệu cũ có thể mở rộng bề mặt tấn công deserialization.

JFR giúp trả lời những câu hỏi như: tiến trình đang deserializing class nào, filter có được cấu hình không, class bị filter cho phép hay từ chối, object graph sâu đến đâu và stream đã đọc bao nhiêu byte. Những dữ liệu này giúp tìm nguyên nhân mà không cần ghi nội dung object hoặc byte stream ra log. Tuy nhiên, JFR không tự xác định `serialVersionUID` cũ, không kiểm tra tính đúng đắn của field và không thay thế việc kiểm thử tương thích.

## 1. Phân biệt chẩn đoán JFR và bảo vệ bằng serial filter

Hai cơ chế thường được dùng cùng nhau nhưng không thay thế nhau:

| Cơ chế | Vai trò | Trả lời câu hỏi |
| --- | --- | --- |
| JFR `jdk.Deserialization` | Quan sát hoạt động deserialization tại runtime | Class nào được đọc? Filter có cấu hình không? Quyết định là `ALLOWED` hay `REJECTED`? Graph sâu và lớn đến đâu? |
| `ObjectInputFilter` | Kiểm soát class và tài nguyên của object graph trước khi object được chấp nhận | Class này có thuộc tập được phép không? Array, depth, references hoặc bytes có vượt giới hạn không? |
| `java.io.serialization` logger | Chẩn đoán quyết định của serial filter | Filter đã khởi tạo và từ chối/cho phép đối tượng nào? |
| Kiểm thử compatibility | Xác minh dữ liệu lịch sử có thể được đọc và khôi phục đúng | Field, class hierarchy, `serialVersionUID` và dữ liệu nghiệp vụ có tương thích không? |

JFR là công cụ quan sát. Nó không tự bật filter và cũng không chặn class nguy hiểm. Serial filter là cơ chế kiểm soát. Nó không tự chứng minh dữ liệu sau khi đọc có đúng nghiệp vụ. Muốn vừa chẩn đoán vừa bảo vệ, cần ghi JFR và cấu hình filter một cách độc lập.

## 2. JFR Deserialization Event ghi nhận điều gì?

Từ Java 17, JFR có event `jdk.Deserialization` cho hoạt động của `java.io.ObjectInputStream`. Event được tạo cho mỗi object mới được đọc trong stream khi object graph được tái tạo. Một lần gọi `readObject()` có thể tạo nhiều event vì object gốc có thể tham chiếu đến nhiều object con.

Các trường quan trọng của event:

| Trường | Ý nghĩa |
| --- | --- |
| `filterConfigured` | Có serial filter được cấu hình cho stream hay không |
| `filterStatus` | Kết quả filter: thường là `ALLOWED`, `REJECTED`, `UNDECIDED` hoặc `N/A` khi không có filter |
| `type` | Class của object đang được deserializing, thường kèm thông tin class loader |
| `arrayLength` | Số phần tử nếu object đang xét là array; `-1` nếu không phải array |
| `objectReferences` | Số object reference đã được đọc tại thời điểm event |
| `depth` | Độ sâu hiện tại của object graph |
| `bytesRead` | Số byte đã đọc từ stream tại thời điểm event |
| `exceptionType`, `exceptionMessage` | Thông tin exception do chính serial filter ném ra, nếu có |
| `eventThread` | Thread thực hiện deserialization |
| `stackTrace` | Stack trace nếu bật cấu hình ghi stack trace |

Event được tạo độc lập với việc có filter hay không. Vì vậy, `filterConfigured=false` không có nghĩa JFR không theo dõi deserialization; nó có nghĩa stream đó chưa có filter. Nếu filter được cấu hình, `filterStatus` cho biết quyết định tại object đang xét.

Một số giới hạn quan trọng:

- Event chỉ theo dõi Java Object Serialization thông qua `ObjectInputStream`. Nó không tự quan sát JSON, XML, Protocol Buffers, Kryo hoặc bộ giải mã riêng của thư viện khác.
- Event được tạo cho object mới trong stream; back-reference tới object đã đọc trước đó không phải object mới.
- Event không ghi giá trị field, nội dung object, serialized byte array hoặc payload gốc.
- Event không phải báo cáo đầy đủ mọi exception của `ObjectInputStream`. `exceptionType` và `exceptionMessage` mô tả exception do filter ném ra; không dùng hai trường này để kết luận rằng không có `InvalidClassException` hay lỗi giải mã khác.
- JFR không ghi trực tiếp `serialVersionUID` của stream và local class. Cần kết hợp event với exception đã được ứng dụng xử lý và thông tin descriptor của class.

## 3. Bật event `jdk.Deserialization` trong JFR

Không nên giả định mọi JFR recording đều bật event này. Hãy bật rõ ràng trong file cấu hình `.jfc`. Có thể tạo một cấu hình nhỏ chỉ thu thập event cần chẩn đoán:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<configuration version="2.0" description="Deserialization diagnostics">
    <event name="jdk.Deserialization">
        <setting name="enabled">true</setting>
        <setting name="stackTrace">true</setting>
    </event>
</configuration>
```

Lưu cấu hình thành `deserialization.jfc`. `stackTrace=true` hữu ích khi cần tìm call path tạo `ObjectInputStream`, nhưng làm recording lớn hơn và có thể để lộ tên class, package hoặc cấu trúc nội bộ. Chỉ bật stack trace trong thời gian điều tra cần thiết và bảo vệ file recording như dữ liệu vận hành nội bộ.

Ví dụ khởi chạy ứng dụng trên Windows PowerShell với JDK 27:

```powershell
java `
  -XX:StartFlightRecording=filename=deserialization.jfr,settings=deserialization.jfc,duration=10m `
  -jar app.jar
```

JFR bắt đầu ghi khi JVM khởi chạy và tự dừng recording sau 10 phút. Nếu ứng dụng đang chạy, có thể điều khiển recording bằng `jcmd`:

```powershell
jcmd <pid> JFR.start name=Deserialization settings=deserialization.jfc
jcmd <pid> JFR.dump name=Deserialization filename=deserialization.jfr
jcmd <pid> JFR.stop name=Deserialization
```

Thay `<pid>` bằng PID của JVM cần chẩn đoán. Khi ứng dụng có nhiều instance, phải xác định đúng process và recording name. Không ghi recording vào thư mục public hoặc thư mục có quyền đọc rộng.

## 4. Đọc event bằng công cụ `jfr`

JDK 27 cung cấp `jfr print`, `jfr summary` và `jfr metadata` để kiểm tra recording:

```powershell
jfr summary deserialization.jfr
jfr metadata --events jdk.Deserialization deserialization.jfr
jfr print --events jdk.Deserialization deserialization.jfr
```

`jfr print --events jdk.Deserialization` giới hạn đầu ra ở event deserialization, tránh in toàn bộ recording. Nếu cần xuất JSON để xử lý bằng công cụ nội bộ:

```powershell
jfr print --json --events jdk.Deserialization deserialization.jfr
```

Ví dụ event có filter được cấu hình và từ chối một class:

```text
jdk.Deserialization {
  filterConfigured = true
  filterStatus = "REJECTED"
  type = com.example.legacy.LegacyOrder (classLoader = app)
  arrayLength = -1
  objectReferences = 18
  depth = 4
  bytesRead = 1260
  exceptionType = N/A
  exceptionMessage = N/A
  eventThread = "legacy-import-worker"
}
```

Đây là metadata chẩn đoán, không phải nội dung của `LegacyOrder`. Có thể dùng `type`, `filterStatus`, `depth`, `objectReferences`, `bytesRead` và `eventThread` để khoanh vùng class bị từ chối và độ phức tạp của object graph.

Nếu recording không có event, chưa thể kết luận ứng dụng không deserializing. Hãy kiểm tra event đã được bật trong `.jfc`, recording có bao phủ đúng thời điểm tải dữ liệu, process có dùng `ObjectInputStream` hay không và recording có đúng JDK/process không.

## 5. Cấu hình serial filter: không để deserialization ở trạng thái mặc định

Theo JDK 27, serial filtering không được bật mặc định. Nếu không đặt system property, Security Property hoặc filter qua `ObjectInputFilter`, `ObjectInputStream` có thể đọc class mà không có chính sách filter do ứng dụng cấu hình.

Có thể đặt filter JVM-wide bằng system property khi khởi chạy:

```powershell
java `
  "-Djdk.serialFilter=maxdepth=16;maxrefs=10000;maxbytes=1048576;maxarray=100000;com.example.legacy.LegacyOrder;com.example.legacy.OrderLine;java.lang.String;java.lang.Integer;java.util.ArrayList;!*" `
  -jar app.jar
```

Đây là ví dụ minh họa, không phải allow-list có thể dùng nguyên trạng cho mọi ứng dụng. Hãy thay class bằng tập kiểu thực sự có trong serialized form hợp lệ của hệ thống. `java.lang.String`, wrapper, collection và các lớp proxy chỉ được đưa vào khi dữ liệu hiện có thực sự cần chúng.

Các thành phần trong ví dụ:

- `maxdepth=16`: giới hạn độ sâu object graph.
- `maxrefs=10000`: giới hạn số object reference.
- `maxbytes=1048576`: giới hạn số byte stream đã đọc, ở đây là 1 MiB.
- `maxarray=100000`: giới hạn độ dài array.
- Các tên class tiếp theo là allow-list minh họa.
- `!*`: từ chối class không khớp pattern nào trước đó.

Các giá trị số phải được chọn theo dữ liệu hợp lệ lớn nhất, kích thước graph và giới hạn tài nguyên của ứng dụng. Nếu giới hạn quá thấp, dữ liệu lịch sử hợp lệ có thể bị từ chối. Nếu quá cao, filter vẫn có thể để object graph chiếm nhiều bộ nhớ hoặc CPU.

## 6. Quy tắc pattern và class allow-list

Pattern filter dùng chuỗi các pattern phân tách bằng dấu chấm phẩy. Khoảng trắng có ý nghĩa và được xem là một phần của pattern.

| Pattern | Ý nghĩa |
| --- | --- |
| `com.example.Order` | Chỉ khớp class có tên chính xác này |
| `com.example.dto.*` | Khớp các class trực tiếp trong package `com.example.dto` |
| `com.example.dto.**` | Khớp class trong package và mọi subpackage |
| `!com.example.UnsafeType` | Từ chối class khớp tên này |
| `!*` | Từ chối mọi class không khớp pattern đứng trước |

Các giới hạn tài nguyên được kiểm tra trước phần pattern class. Những pattern class được xét từ trái sang phải; pattern đầu tiên khớp sẽ quyết định `ALLOWED` hoặc `REJECTED`. Nếu không có pattern nào khớp, class được cho phép nếu không có catch-all `!*`.

Để tạo allow-list thật sự, phải có `!*` ở cuối. Nếu quên catch-all, mọi class chưa được nêu tên vẫn có thể được chấp nhận. Đây là lỗi cấu hình phổ biến khi người viết tưởng rằng chỉ khai báo vài class đồng nghĩa với việc từ chối phần còn lại.

Một số giới hạn của pattern filter:

- Pattern không khớp theo superclass hoặc interface mà class triển khai.
- Với array, tên class được so khớp theo element type, không phải tên array type.
- Pattern không thể đặt giới hạn array khác nhau tùy class.
- Pattern không giữ state để đưa ra quyết định dựa trên object đã đọc trước đó.
- Package wildcard rộng như `java.util.*`, `java.base/*` hoặc `com.example.**` có thể cho phép nhiều kiểu hơn nhu cầu thực tế.

Khi cần chính sách theo từng use case, hãy ưu tiên class allow-list rõ ràng. Nếu một ứng dụng phải đọc nhiều định dạng serialized khác nhau, filter factory có thể chọn filter riêng cho từng context thay vì tạo một allow-list toàn JVM quá rộng.

## 7. Giới hạn object graph và cách đọc số liệu

`ObjectInputFilter.FilterInfo` cung cấp class, độ dài array, depth, references và số byte đã đọc. Bốn giới hạn pattern có ý nghĩa khác nhau:

| Giới hạn | Đo gì | Giúp hạn chế |
| --- | --- | --- |
| `maxdepth` | Độ sâu của graph | Graph lồng nhau quá sâu, đệ quy và cấu trúc khó xử lý |
| `maxrefs` | Số reference trong stream | Graph có quá nhiều object/reference |
| `maxbytes` | Số byte đã đọc từ stream | Stream quá lớn |
| `maxarray` | Số phần tử của array | Array rất lớn gây áp lực bộ nhớ |

Ví dụ, nếu JFR cho thấy `depth` tăng cao trong khi `objectReferences` và `bytesRead` tăng nhanh, dữ liệu có thể chứa graph lồng sâu hoặc quá nhiều object. Nếu `arrayLength` vượt ngưỡng, hãy kiểm tra class array và nguồn tạo dữ liệu. Nếu `bytesRead` gần giới hạn, cần kiểm tra kích thước stream hợp lệ lớn nhất trước khi điều chỉnh `maxbytes`.

Các số liệu này là giá trị tại thời điểm filter/event được gọi, không phải báo cáo tổng kết sau khi toàn bộ stream đã đọc xong. Chúng giúp nhận diện xu hướng và giới hạn bị chạm, nhưng không thay thế việc đo kích thước file/message ở tầng transport hoặc storage.

Filter cũng không kiểm tra giá trị field. Ví dụ, filter có thể cho phép `com.example.Account` và giới hạn graph, nhưng không biết `account.balance` có âm hay `account.role` có hợp lệ không. Các invariant nghiệp vụ vẫn phải được kiểm tra trong logic khôi phục object hoặc sau khi đọc.

## 8. Dùng filter theo từng stream và filter factory

Một filter JVM-wide phù hợp khi mọi luồng deserialization có cùng tập class và giới hạn. Trong ứng dụng lớn, mỗi module có thể đọc một loại dữ liệu khác nhau. Ví dụ, cache nội bộ đọc `CachedUser`, còn import legacy chỉ đọc `LegacyOrder` và `LegacyLine`.

JDK cung cấp `ObjectInputFilter.Config.setSerialFilterFactory(...)` và system/security property `jdk.serialFilterFactory` để chọn hoặc kết hợp filter theo context. Factory được gọi khi tạo `ObjectInputStream` và khi gắn stream-specific filter. Nó có thể dùng thông tin thread context, caller, module, library hoặc class loader để xác định chính sách phù hợp.

```java
ObjectInputFilter cacheFilter = ObjectInputFilter.Config.createFilter(
        "maxdepth=12;maxrefs=5000;maxbytes=524288;maxarray=20000;"
        + "com.example.cache.CachedUser;java.lang.String;java.util.ArrayList;!*");

ObjectInputFilter legacyImportFilter = ObjectInputFilter.Config.createFilter(
        "maxdepth=20;maxrefs=20000;maxbytes=4194304;maxarray=100000;"
        + "com.example.legacy.LegacyOrder;com.example.legacy.LegacyLine;"
        + "java.lang.String;java.lang.Integer;java.util.ArrayList;!*");
```

Đoạn code chỉ minh họa việc tạo hai policy khác nhau; nó chưa đăng ký filter factory và chưa gắn filter vào stream. Trong ứng dụng thật, factory cần có logic xác định context rõ ràng, tránh dựa vào một thread name hoặc caller string không đáng tin cậy. Nếu cấu hình filter bằng `jdk.serialFilterFactory`, lớp factory phải có constructor public không tham số và được application class loader truy cập.

Lưu ý:

- JVM-wide filter chỉ được thiết lập một lần. `Config.setSerialFilter(...)` phải được gọi trước khi tạo bất kỳ `ObjectInputStream` nào.
- Đặt `jdk.serialFilter` bằng `System.setProperty(...)` sau khi JVM đã khởi tạo `ObjectInputFilter.Config` không có tác dụng cấu hình filter.
- Filter factory cũng chỉ được thiết lập một lần và phải được cấu hình trước khi có `ObjectInputStream`.
- Không thay thế filter hiện hữu bằng `null` hoặc một filter dễ dãi hơn ngoài ý muốn; filter factory phải bảo toàn quyết định từ chối của filter trước.
- Khi dùng stream-specific filter, phải hiểu cách filter factory kết hợp filter JVM-wide và filter theo stream.

## 9. Chẩn đoán filter rejection bằng JFR và serialization logger

Khi event có `filterConfigured=true` và `filterStatus=REJECTED`, bắt đầu bằng việc đọc `type` và các metric liên quan. Có thể dùng logger chuyên biệt của serialization để xem quyết định filter chi tiết hơn.

Trong `$JAVA_HOME/conf/logging.properties`, thêm:

```properties
java.io.serialization.level = FINE
```

`FINE` ghi các lần bị từ chối. Khi cần xác nhận cả các lần cho phép và từ chối trong một cửa sổ ngắn, có thể tạm dùng:

```properties
java.io.serialization.level = FINEST
```

Logger này ghi thông tin khởi tạo và hành động của serial filter; nó không phải logger để ghi payload. `FINEST` có thể tạo lượng log lớn vì filter được gọi nhiều lần trong object graph. Chỉ bật trong môi trường kiểm thử hoặc thời gian điều tra ngắn, sau đó khôi phục mức log phù hợp.

Quy trình đối chiếu:

1. Dùng JFR xác định `type`, `filterStatus`, `depth`, `objectReferences`, `arrayLength` và `bytesRead` tại thời điểm bị từ chối.
2. Đối chiếu cùng khoảng thời gian với `java.io.serialization` logger để biết filter pattern hoặc điều kiện nào dẫn đến reject.
3. Xác định object đó có thật sự thuộc serialized form hợp lệ được hỗ trợ hay là class lạ/không mong đợi.
4. Nếu class hợp lệ, cập nhật allow-list ở đúng context và bổ sung fixture dữ liệu lịch sử để kiểm thử.
5. Nếu graph vượt giới hạn, kiểm tra dữ liệu hợp lệ lớn nhất và giới hạn tài nguyên trước khi nâng ngưỡng.
6. Lặp lại test với filter bật và xác nhận JFR cho thấy class cần thiết được `ALLOWED`, các class ngoài hợp đồng vẫn `REJECTED`.

Không mở allow-list chỉ vì một class xuất hiện trong recording. Event chỉ cho biết class được đọc; nó không chứng minh class đáng tin hoặc cần được hỗ trợ. Hãy xác minh nguồn dữ liệu, hợp đồng serialized form và các class phụ thuộc trước khi cho phép.

## 10. Phân biệt filter rejection với lỗi tương thích class

Một điểm dễ nhầm là `filterStatus=ALLOWED` không có nghĩa deserialization sẽ thành công. Filter chỉ quyết định class và giới hạn graph; sau đó Java Serialization còn phải kiểm tra class descriptor, `serialVersionUID`, field, superclass, custom serialization methods và invariant của object.

| Dấu hiệu | Nguyên nhân có thể | Cần kiểm tra |
| --- | --- | --- |
| `filterStatus=REJECTED` | Class không nằm trong allow-list hoặc vượt giới hạn graph | Pattern, class name, array length, depth, references, bytes |
| `filterConfigured=false` | Stream không có filter | JVM-wide property, stream filter, filter factory và thời điểm tạo `ObjectInputStream` |
| `filterStatus=ALLOWED` nhưng ứng dụng ném `InvalidClassException` | SUID không khớp, field/type không tương thích, superclass không hợp lệ hoặc lỗi descriptor | Exception message đã làm sạch, local SUID, stream descriptor và class version cũ |
| `ClassNotFoundException` | Không tìm thấy class được ghi trong stream | Dependency, class loader, module path và class đã bị đổi package/tên |
| `StreamCorruptedException` hoặc `EOFException` | Stream bị cắt, sai header, đọc sai định dạng hoặc dữ liệu không phải Java serialization | Nguồn file/message, framing, encoding, version của producer |
| `InvalidObjectException` | Object validation hoặc constructor của record từ chối state | `readObject`, `readResolve`, validation callback hoặc canonical constructor |

JFR `exceptionType` và `exceptionMessage` chỉ phản ánh exception do filter ném ra. Ví dụ, nếu class được filter cho phép nhưng `ObjectInputStream` phát hiện `serialVersionUID` không khớp, không được kỳ vọng trường exception của filter sẽ mô tả lỗi đó. Hãy thu exception ở ranh giới ứng dụng, ghi loại exception và class liên quan đã được làm sạch, rồi ghép với JFR theo thời gian, thread và request correlation ID.

## 11. Kiểm tra khai báo serialization bằng `@Serial`

Một lỗi phổ biến là khai báo `serialVersionUID`, `serialPersistentFields` hoặc các special method sai chữ ký. Compiler không thể tự suy ra mọi ý định tương thích, nhưng `@Serial` giúp phát hiện nhiều khai báo sai ngay lúc biên dịch.

Ví dụ khai báo đúng:

```java
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;
import java.io.ObjectStreamException;
import java.io.Serial;
import java.io.Serializable;

public final class LegacyOrder implements Serializable {
    @Serial
    private static final long serialVersionUID = 3L;

    private String orderId;
    private String status;

    @Serial
    private void writeObject(ObjectOutputStream out) throws IOException {
        out.defaultWriteObject();
    }

    @Serial
    private void readObject(ObjectInputStream in)
            throws IOException, ClassNotFoundException {
        in.defaultReadObject();
        if (status == null) {
            status = "PENDING";
        }
    }

    @Serial
    private void readObjectNoData() throws ObjectStreamException {
        status = "PENDING";
    }
}
```

Các chữ ký serialization đặc biệt cần chính xác:

| Thành phần | Khai báo bắt buộc |
| --- | --- |
| `serialVersionUID` | `static final long` |
| `serialPersistentFields` | `private static final ObjectStreamField[]` |
| `writeObject` | `private void writeObject(ObjectOutputStream)` |
| `readObject` | `private void readObject(ObjectInputStream)` |
| `readObjectNoData` | `private void readObjectNoData()` |
| `writeReplace` | `Object writeReplace()` với quyền truy cập phù hợp |
| `readResolve` | `Object readResolve()` với quyền truy cập phù hợp |

Các special method có thể khai báo các checked exception đúng theo hợp đồng API. Không đổi tên tham số để thay đổi hành vi; serialization nhận diện method bằng tên, kiểu tham số, kiểu trả về và modifier theo đặc tả.

`@Serial` có từ Java 14. Compiler được khuyến nghị kiểm tra field/method được đánh dấu có đúng là thành phần serialization hợp lệ hay không. Đây là kiểm tra cấu trúc khai báo, không chứng minh rằng giá trị `serialVersionUID` đã chọn tương thích với mọi file lịch sử.

Lưu ý về loại class:

- `enum` có `serialVersionUID` cố định `0L`; khai báo UID hoặc special methods thông thường không có tác dụng.
- Với `Externalizable`, `writeObject`, `readObject`, `readObjectNoData` và `serialPersistentFields` không phải cơ chế định dạng được sử dụng. Class phải triển khai `writeExternal`/`readExternal` và có public no-arg constructor.
- Với record, serialization dùng canonical constructor; `readObject`, `writeObject` và `serialPersistentFields` bị bỏ qua. UID mặc định của record là `0L` và quy tắc matching UID được miễn theo đặc tả record.

## 12. `serialVersionUID` và dữ liệu được ghi bởi phiên bản cũ

Mỗi serializable class có một version identifier là `serialVersionUID`. Khi đọc, serialization runtime so sánh UID trong stream với UID của class đang được nạp. Nếu không khớp, `InvalidClassException` được ném.

Nên khai báo UID tường minh cho serializable class thông thường:

```java
@Serial
private static final long serialVersionUID = 3L;
```

Không lấy một giá trị bất kỳ như `1L` rồi thêm vào class mới để làm biến mất exception. UID phải phản ánh quyết định tương thích của serialized form. Nếu phiên bản cũ đã phát hành và lưu dữ liệu, hãy lấy đúng UID đã dùng khi ghi dữ liệu đó hoặc xác định rõ chiến lược migration. Giữ cùng UID cũng không biến một thay đổi field/type không tương thích thành tương thích.

Có thể xem UID của class hiện tại bằng API:

```java
import java.io.ObjectStreamClass;

ObjectStreamClass descriptor = ObjectStreamClass.lookup(LegacyOrder.class);
long localSerialVersionUID = descriptor.getSerialVersionUID();
```

Giá trị này là UID của class đang chạy, không phải phép đọc UID cũ từ mọi file lưu trữ. Để điều tra UID mismatch, cần lấy exception đã được làm sạch, đối chiếu class artifact của producer và descriptor trong dữ liệu lịch sử bằng công cụ kiểm tra được kiểm soát. Không giải quyết mismatch bằng cách bỏ filter hoặc cho phép mọi class.

UID mặc định được tính từ nhiều chi tiết cấu trúc class và có thể thay đổi do chỉnh sửa method, field, modifier hoặc khác biệt compiler. Vì vậy, khai báo tường minh từ phiên bản đầu tiên là cách giảm bất ngờ khi class được biên dịch bằng toolchain khác nhau.

## 13. `serialPersistentFields` và tiến hóa serialized form

Mặc định, serialized fields của `Serializable` class là các field không `static` và không `transient`. Có thể khai báo `serialPersistentFields` để định nghĩa một serialized form ổn định ngay cả khi cấu trúc field nội bộ thay đổi:

```java
import java.io.ObjectStreamField;
import java.io.Serial;

@Serial
private static final ObjectStreamField[] serialPersistentFields = {
        new ObjectStreamField("orderId", String.class),
        new ObjectStreamField("status", String.class),
        new ObjectStreamField("createdAtEpochMillis", long.class)
};
```

Field này phải có đúng modifier và kiểu dữ liệu. Nếu giá trị null, không phải `ObjectStreamField[]` hoặc modifier sai, hành vi được xem như không khai báo field đó.

Khi dùng serialized fields riêng, `writeObject`/`readObject` có thể ánh xạ giữa implementation nội bộ và field protocol. `PutField`/`GetField` cho phép ghi/đọc field theo tên:

```java
@Serial
private void writeObject(ObjectOutputStream out) throws IOException {
    ObjectOutputStream.PutField fields = out.putFields();
    fields.put("orderId", orderId);
    fields.put("status", status);
    fields.put("createdAtEpochMillis", createdAt.toEpochMilli());
    out.writeFields();
}

@Serial
private void readObject(ObjectInputStream in)
        throws IOException, ClassNotFoundException {
    ObjectInputStream.GetField fields = in.readFields();
    orderId = (String) fields.get("orderId", null);
    status = (String) fields.get("status", "PENDING");
    long createdAtMillis = fields.get("createdAtEpochMillis", 0L);
    createdAt = Instant.ofEpochMilli(createdAtMillis);
}
```

Đây là ví dụ về mapping serialized form; class hoàn chỉnh cần khai báo field và kiểu phù hợp. Khi dữ liệu lịch sử đã tồn tại, không đổi tên hoặc kiểu field protocol chỉ vì tên field nội bộ được refactor. Giữ một serialized form ổn định giúp tách schema lưu trữ khỏi implementation hiện tại.

## 14. Những thay đổi tương thích và không tương thích

Java Serialization hỗ trợ một số kiểu tiến hóa class, nhưng không tự chuyển đổi mọi kiểu dữ liệu. Bảng dưới đây là các quy tắc cần xem xét khi ứng dụng phải đọc dữ liệu từ phiên bản cũ:

| Thay đổi class | Hành vi thường gặp khi đọc dữ liệu cũ |
| --- | --- |
| Thêm field | Field mới không có trong stream nhận giá trị mặc định; `readObject` có thể khởi tạo giá trị nghiệp vụ cần thiết |
| Thêm serializable class vào hierarchy | State của class mới không có trong stream nên field nhận giá trị mặc định; cần kiểm tra invariant |
| Xóa field khỏi class mới | Khi class mới đọc stream cũ, dữ liệu của field đã xóa không được map vào field hiện tại; khi class cũ đọc stream mới không còn field đó, field ở class cũ nhận giá trị mặc định |
| Đổi kiểu primitive field | Không tương thích; dữ liệu primitive trong stream không khớp kiểu field hiện tại |
| Đổi vị trí class trong hierarchy | Không tương thích vì thứ tự dữ liệu superclass/subclass trong stream thay đổi |
| Đổi `Serializable` sang `Externalizable` hoặc ngược lại | Không tương thích vì serialized form khác nhau |
| Xóa `Serializable`/`Externalizable` | Không tương thích với stream cũ cần state của class |
| Thêm/bỏ `writeObject` hoặc `readObject` | Phải giữ nhất quán việc đọc/ghi default fields và optional data; thay đổi thứ tự optional data có thể phá format |
| Thêm/bỏ `writeReplace` hoặc `readResolve` | Có thể không tương thích nếu object thay thế không phù hợp với phiên bản cũ |

Khi thêm field mà cần giá trị khác `null`, `0` hoặc `false`, `readObject` nên gọi `defaultReadObject()` trước rồi khởi tạo giá trị mặc định tương thích. Với dữ liệu custom optional, phải giữ thứ tự và kiểu dữ liệu đọc/ghi đồng nhất giữa các version.

Với `Externalizable`, class chịu trách nhiệm hoàn toàn về format và versioning của dữ liệu. Nên có version marker trong format, đọc được các version cũ đã phát hành và chỉ thêm trường mới theo cách có thể phân biệt/skip. `serialVersionUID` không thay thế version marker của custom data.

## 15. Dùng JFR để phân loại lỗi trong dữ liệu sẵn có

Khi phải giữ khả năng đọc các file hoặc message cũ, hãy dùng một corpus dữ liệu đại diện theo phiên bản producer và theo nguồn. Đọc thử trong môi trường cô lập, bật JFR event và serial filter, rồi phân loại lỗi.

### Trường hợp A: class hợp lệ bị filter từ chối

JFR cho thấy `filterConfigured=true`, `filterStatus=REJECTED`, `type=com.example.legacy.LegacyOrder`. Kiểm tra xem class này có nằm trong serialized form được hỗ trợ không. Nếu đúng, bổ sung class cùng dependency cần thiết vào allow-list của context import legacy. Không mở rộng cả package hoặc `java.*` chỉ để hết lỗi.

### Trường hợp B: class được allow nhưng `InvalidClassException`

JFR có thể cho thấy class được filter cho phép, trong khi ứng dụng ghi nhận `InvalidClassException`. Kiểm tra UID của producer/consumer, tên và kiểu serializable fields, class hierarchy, `readObject`, `serialPersistentFields` và loại class (`Serializable`, `Externalizable`, record hoặc enum). JFR không thay thế việc kiểm tra descriptor/UID.

### Trường hợp C: graph vượt giới hạn

JFR cho thấy `depth`, `objectReferences`, `arrayLength` hoặc `bytesRead` tăng đến ngưỡng filter. Đối chiếu với dữ liệu hợp lệ lớn nhất và mức tài nguyên của dịch vụ. Nếu đó là dữ liệu hợp lệ, thay đổi giới hạn có kiểm soát và thêm regression fixture. Nếu dữ liệu bất thường, giữ reject và điều tra nguồn phát.

### Trường hợp D: class không tìm thấy hoặc stream hỏng

Nếu có `ClassNotFoundException`, kiểm tra artifact và class loader của ứng dụng, không chỉ tăng allow-list. Nếu có `StreamCorruptedException`, `EOFException` hoặc lỗi header, kiểm tra framing, truncation, file bị hỏng hoặc dữ liệu không phải Java Serialization. Filter không sửa được stream format sai.

## 16. Bảo vệ bí mật khi điều tra

JFR Deserialization Event hữu ích vì nó ghi class và metric thay vì giá trị field của object. Dù vậy, recording vẫn có thể chứa metadata nhạy cảm như class name nội bộ, thread name, stack trace, system properties hoặc command-line arguments từ các event khác.

JDK 27 có JEP 536 — JFR In-Process Data Redaction — để redaction command-line arguments và giá trị ban đầu của environment variables/system properties trước khi dữ liệu rời process. Cơ chế này không phải bộ lọc chung cho mọi event: nó không tự xóa payload trong custom event, exception message, log ứng dụng hoặc dữ liệu do code tự ghi.

Các nguyên tắc an toàn:

- Không ghi serialized bytes, Base64/hex payload, nội dung file, giá trị field, token, password hoặc `toString()` của object vào JFR hay log.
- Không đưa payload hoặc dữ liệu người dùng vào message của exception do filter ném ra. Dùng mã lỗi và lý do cố định, ví dụ `SERIAL_FILTER_REJECTED_CLASS`, thay vì nối nội dung object vào message.
- Ghi correlation ID ngẫu nhiên hoặc mã request không chứa PII để ghép JFR với application log; không dùng dữ liệu cá nhân làm thread name.
- Chỉ bật stack trace và `FINEST` trong khoảng thời gian cần thiết. Tắt sau khi đã thu đủ bằng chứng.
- Hạn chế quyền đọc `.jfr`, log và thư mục recording; áp dụng retention ngắn và quy trình phê duyệt trước khi chia sẻ.
- Dùng `jfr print --events jdk.Deserialization` để giới hạn đầu ra. Không in toàn bộ recording nếu không cần.
- `jfr scrub` có thể loại bỏ event/category/thread khỏi recording trước khi chia sẻ; nó không phải công cụ redaction tùy ý cho mọi field hoặc payload do ứng dụng tự ghi.
- Kiểm tra recording sau khi redaction/scrub và trước khi gửi ra ngoài môi trường kiểm soát.

Ví dụ một diagnostic an toàn ở tầng ứng dụng:

```java
catch (InvalidClassException e) {
    logger.warn(
            "Legacy deserialization failed: class={}, category={}, correlationId={}",
            safeClassName,
            "SERIAL_VERSION_MISMATCH",
            correlationId);
    throw e;
}
```

`safeClassName` nên lấy từ metadata đã kiểm tra và được giới hạn độ dài; `correlationId` không chứa dữ liệu người dùng. Tránh ghi `e.getMessage()` một cách mù quáng nếu message có thể chứa tên file, đường dẫn hoặc dữ liệu do bên ngoài kiểm soát. Exception vẫn có thể được truyền lên để xử lý; điều cần tránh là sao chép payload hoặc bí mật vào telemetry.

## 17. Quy trình kiểm chứng tương thích trước khi mở rộng allow-list

Một quy trình thực tế có thể thực hiện theo thứ tự:

1. **Lập inventory:** xác định các nguồn dữ liệu Java Serialization còn phải hỗ trợ, phiên bản producer, class root và thời gian lưu trữ.
2. **Tạo corpus an toàn:** chọn bản sao dữ liệu lịch sử đã được ẩn danh hoặc dữ liệu test đại diện; không dùng payload production có bí mật trong môi trường không kiểm soát.
3. **Bật JFR:** bật `jdk.Deserialization`, ghi trong thời gian có giới hạn và bật stack trace khi cần xác định call path.
4. **Bật filter:** bắt đầu bằng allow-list theo context và giới hạn depth/references/bytes/array phù hợp dữ liệu hợp lệ.
5. **Phân loại rejection:** dùng JFR và `java.io.serialization` logger để xác định class/metric bị từ chối.
6. **Kiểm tra khai báo:** xác minh `@Serial`, UID, `serialPersistentFields`, special method signatures, superclass và loại serialization.
7. **Chạy compatibility matrix:** đọc dữ liệu từ từng phiên bản producer bằng consumer hiện tại; kiểm tra field, default value, invariant và kết quả nghiệp vụ.
8. **Thêm regression test:** giữ fixture đại diện cho từng format/version; xác nhận class hợp lệ được allow và class ngoài hợp đồng vẫn reject.
9. **Canary và quan sát:** triển khai filter trên một nhóm instance, theo dõi rejection rate, exception rate, bytes/depth và hiệu năng.
10. **Chốt chính sách:** chỉ mở rộng allow-list hoặc giới hạn khi có bằng chứng và phê duyệt; ghi lại lý do và tập dữ liệu đã kiểm thử.

Không nên thay đổi `serialVersionUID`, bỏ filter hoặc tăng mọi giới hạn cùng lúc để làm build/test qua. Mỗi thay đổi phải gắn với một lỗi đã xác định và một fixture tái hiện được.

## 18. Trạng thái API và điểm cần nhớ trên JDK 27

| Thành phần | Trạng thái trên JDK 27 | Ghi chú |
| --- | --- | --- |
| `ObjectInputFilter` | API ổn định từ Java 9 | Dùng để lọc class và giới hạn object graph; filter không được bật mặc định |
| `ObjectInputFilter.Config` | API ổn định từ Java 9; filter factory từ Java 17 | Có JVM-wide filter, stream filter và filter factory |
| JFR `jdk.Deserialization` | Có từ Java 17 | Bật trong `.jfc` để quan sát `ObjectInputStream` |
| `java.io.serialization` logger | API vận hành hiện hành | `FINE` ghi rejection; `FINEST` ghi mọi filter result |
| `@Serial` | API ổn định từ Java 14 | Hỗ trợ compiler phát hiện khai báo serialization sai cấu trúc |
| JEP 536 — JFR In-Process Data Redaction | Tích hợp trong JDK 27 | Redact command-line args và initial env/system properties; không redaction payload/log tùy ý |

Java Serialization vẫn có mặt trong JDK 27 để tương thích dữ liệu và giao tiếp hiện có. Khi phải giữ dữ liệu lịch sử, hãy dùng filter theo context, kiểm tra schema/UID, kiểm thử fixture cũ và quan sát bằng JFR. Không coi việc một class được allow hoặc một event được ghi là bằng chứng dữ liệu đã tương thích về nghiệp vụ.

## Tài liệu tham khảo

- [Oracle JDK 27 — Addressing Deserialization Vulnerabilities](https://docs.oracle.com/en/java/javase/27/core/addressing-serialization-vulnerabilities.html)
- [Oracle Java SE 27 — ObjectInputFilter](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.html)
- [Oracle Java SE 27 — ObjectInputFilter.Config](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/ObjectInputFilter.Config.html)
- [Oracle JDK 27 — Creating Pattern-Based Filters](https://docs.oracle.com/en/java/javase/27/core/creating-pattern-based-filters.html)
- [Oracle JDK 27 — Creating Custom Filters](https://docs.oracle.com/en/java/javase/27/core/creating-custom-filters.html)
- [Oracle JDK 27 — Logging Filter Actions](https://docs.oracle.com/en/java/javase/27/core/logging-filter-actions.html)
- [Oracle Java SE 27 — Serializable](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Serializable.html)
- [Oracle Java SE 27 — Serial](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Serial.html)
- [Java Object Serialization Specification — System Architecture, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/serialization/serial-arch.html)
- [Java Object Serialization Specification — Versioning of Serializable Objects, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/serialization/version.html)
- [The `jfr` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [Monitoring Deserialization to Improve Application Security — Inside Java](https://inside.java/2021/03/02/monitoring-deserialization-activity-in-the-jdk/)
- [JEP 536 — JFR In-Process Data Redaction, JDK 27](https://openjdk.org/jeps/536)
