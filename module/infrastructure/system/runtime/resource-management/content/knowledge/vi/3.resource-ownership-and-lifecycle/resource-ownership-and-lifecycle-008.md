# Thiết kế close có thể gọi lặp và ngăn sử dụng sau khi đóng

## 1. Vì sao vòng đời đóng tài nguyên cần được thiết kế rõ ràng?

File, socket, database connection, stream, channel, buffer native và các tài nguyên runtime khác đều có thời điểm bắt đầu và kết thúc sử dụng. Khi công việc hoàn tất, ứng dụng phải giải phóng hoặc trả tài nguyên về nơi quản lý. Nếu thao tác đóng không có hợp đồng rõ ràng, một lời gọi `close()` lặp lại có thể gây lỗi, một thao tác có thể tiếp tục dùng tài nguyên đã đóng, hoặc hai luồng có thể tranh chấp giữa sử dụng và giải phóng.

Trong quản lý tài nguyên runtime, một thiết kế vòng đời tốt cần trả lời được bốn câu hỏi:

1. Thành phần nào sở hữu tài nguyên và chịu trách nhiệm đóng nó?
2. Khi nào tài nguyên chuyển từ trạng thái đang dùng sang trạng thái đóng?
3. Điều gì xảy ra nếu `close()` được gọi nhiều lần hoặc từ nhiều luồng?
4. Một thao tác sử dụng tài nguyên sau khi đóng sẽ được phát hiện và xử lý thế nào?

Hai thuộc tính thường cần có là **idempotent close** và **use-after-close protection**. `close()` có thể được gọi lặp mà không giải phóng tài nguyên lần thứ hai hoặc làm hỏng trạng thái. Mọi thao tác không còn hợp lệ sau khi đóng phải bị chặn một cách nhất quán.

## 2. Phân biệt idempotent close và close an toàn đồng thời

Một thao tác đóng là *idempotent* nếu gọi một lần hay nhiều lần đều đưa đối tượng về cùng một trạng thái kết thúc và những lần gọi sau không gây thêm tác động không mong muốn.

Ví dụ, đóng một wrapper hai lần có thể được định nghĩa như sau:

```java
resource.close(); // Thực hiện giải phóng
resource.close(); // Không giải phóng lần thứ hai
```

Idempotence giúp xử lý các đường đi phức tạp: cả lớp sở hữu lẫn lớp gọi có thể cùng cố gắng kết thúc vòng đời, hoặc một nhánh lỗi gọi đóng trước khi khối `finally` chạy. Tuy nhiên, quyền sở hữu vẫn phải rõ ràng; idempotence không phải lý do để nhiều thành phần tùy ý cùng quản lý một tài nguyên.

**Thread-safe close** là thuộc tính khác. Nó bảo đảm nhiều luồng gọi `close()` cùng lúc không làm giải phóng tài nguyên nhiều lần hoặc làm hỏng trạng thái. Một lớp có thể idempotent khi chỉ có một luồng nhưng không an toàn khi nhiều luồng cùng đóng.

Ngoài ra, **an toàn giữa thao tác sử dụng và thao tác đóng** là yêu cầu thứ ba. Việc bảo đảm `close()` chỉ chạy một lần chưa đủ để ngăn luồng A đang đọc tài nguyên trong khi luồng B đóng nó. Nếu đối tượng được dùng đồng thời, hợp đồng phải xác định close sẽ chờ thao tác đang chạy, hủy chúng, hay từ chối đóng khi còn thao tác hoạt động.

| Thuộc tính | Câu hỏi cần trả lời | Cơ chế thường dùng |
|---|---|---|
| Idempotent | Gọi close nhiều lần có gây giải phóng lặp không? | Cờ trạng thái và kiểm tra trước khi đóng |
| Thread-safe close | Hai luồng cùng gọi close có chỉ đóng một lần không? | `synchronized`, lock hoặc atomic state transition |
| Use-after-close protection | Gọi phương thức sau khi đóng có bị chặn không? | Kiểm tra trạng thái trong mọi thao tác công khai |
| Use-close coordination | Close có thể chạy giữa một thao tác đang sử dụng không? | Lock bao quanh cả thao tác và close, hoặc cơ chế lease/reference count |

## 3. Xác định hợp đồng vòng đời và trạng thái

Một mô hình đơn giản có hai trạng thái:

- **OPEN:** tài nguyên còn hợp lệ và các thao tác được phép thực hiện.
- **CLOSED:** tài nguyên đã được đóng; các thao tác sử dụng mới bị từ chối.

Với tài nguyên có thao tác đóng kéo dài hoặc bất đồng bộ, có thể mô hình hóa rõ hơn:

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> CLOSING: close bắt đầu
    CLOSING --> CLOSED: giải phóng hoàn tất
    CLOSING --> CLOSE_FAILED: giải phóng thất bại
    CLOSE_FAILED --> CLOSED: chính sách kết thúc sau lỗi
    CLOSED --> CLOSED: close lặp lại
```

Trước khi viết code, cần quyết định ý nghĩa của lỗi đóng. Một chính sách thường dùng là: khi bắt đầu đóng, đối tượng chuyển sang trạng thái không cho phép sử dụng; nếu thao tác đóng underlying resource thất bại, wrapper vẫn giữ trạng thái đã đóng và không thử đóng lại tự động. Lỗi được trả về cho caller để ghi nhận hoặc xử lý. Chính sách này ưu tiên ngăn sử dụng một tài nguyên có trạng thái không còn chắc chắn.

Một thiết kế khác có thể cho phép thử đóng lại sau lỗi bằng trạng thái `CLOSE_FAILED`. Chỉ chọn cách này khi API và underlying resource định nghĩa rõ việc retry `close()` là an toàn. Không nên mặc định rằng một thao tác đóng thất bại luôn có thể gọi lại: lần đầu có thể đã giải phóng một phần tài nguyên.

Hợp đồng nên ghi rõ:

- `close()` có idempotent hay không.
- Có thể gọi đồng thời từ nhiều luồng hay không.
- Close có chờ các thao tác đang chạy hay không.
- Exception nào được ném khi sử dụng sau khi đóng.
- Nếu đóng underlying resource thất bại, đối tượng có cho phép retry hay không.
- Đối tượng có đóng tài nguyên con hoặc tài nguyên được truyền từ bên ngoài hay không.

## 4. Ngăn sử dụng sau khi đóng

Mỗi phương thức công khai sử dụng tài nguyên cần kiểm tra trạng thái trước khi truy cập underlying resource. Nếu đã đóng, phương thức phải kết thúc sớm bằng exception đã được quy định trong hợp đồng.

Ví dụ tối giản cho một wrapper chỉ được sử dụng từ một luồng hoặc có đồng bộ hóa ở bên ngoài:

```java
public final class SimpleManagedResource implements AutoCloseable {
    private boolean closed;

    public void execute() {
        ensureOpen();
        // Thực hiện thao tác trên tài nguyên
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Resource is closed");
        }
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }

        closed = true;
        // Giải phóng tài nguyên đúng một lần
    }
}
```

Ví dụ này thể hiện quy tắc trạng thái nhưng chưa an toàn khi nhiều luồng truy cập cùng lúc. Nếu một luồng đọc `closed` trong khi luồng khác cập nhật, thiếu đồng bộ có thể khiến luồng đọc không quan sát được trạng thái mới theo mô hình bộ nhớ Java. Ngoài ra, thao tác sử dụng có thể vượt qua `ensureOpen()` ngay trước khi luồng khác đóng tài nguyên.

### 4.1. Không chỉ kiểm tra một lần bằng AtomicBoolean

`AtomicBoolean.compareAndSet(false, true)` là cách hữu ích để chỉ cho một luồng giành quyền thực hiện hành động đóng. Tuy vậy, nó không tự bảo vệ toàn bộ thao tác sử dụng:

```java
if (!closed.get()) {
    // Luồng khác có thể close() ở đúng khoảng giữa hai dòng này.
    delegate.execute();
}
```

Đây là race condition kiểu kiểm tra rồi mới sử dụng (time-of-check to time-of-use). Sau khi kiểm tra thấy chưa đóng, luồng khác có thể đóng tài nguyên trước khi `delegate.execute()` bắt đầu. Atomic flag bảo vệ việc đổi cờ, nhưng không tự tạo quan hệ loại trừ giữa thao tác sử dụng và thao tác đóng.

Nếu đối tượng chỉ được sử dụng trong một luồng, có thể quy định rõ thread confinement và dùng cờ trạng thái đơn giản. Nếu nhiều luồng có thể sử dụng, cần một cơ chế phối hợp bao trùm cả khoảng thời gian thao tác truy cập tài nguyên.

## 5. Ví dụ Java: đóng an toàn khi có nhiều luồng đọc

Ví dụ sau bọc một `InputStream`. Nhiều luồng có thể đọc đồng thời theo hợp đồng của wrapper; `close()` lấy write lock nên chờ các thao tác đọc đã lấy read lock hoàn tất. Sau khi trạng thái chuyển sang đóng, các lần đọc tiếp theo bị từ chối.

```java
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

public final class ManagedInput implements AutoCloseable {
    private final InputStream delegate;
    private final ReentrantReadWriteLock lifecycleLock =
        new ReentrantReadWriteLock(true);
    private boolean closed;

    public ManagedInput(InputStream delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }

    public int read(byte[] buffer) throws IOException {
        Lock readLock = lifecycleLock.readLock();
        readLock.lock();
        try {
            ensureOpen();
            return delegate.read(buffer);
        } finally {
            readLock.unlock();
        }
    }

    private void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Resource is closed");
        }
    }

    @Override
    public void close() throws IOException {
        Lock writeLock = lifecycleLock.writeLock();
        writeLock.lock();
        try {
            if (closed) {
                return;
            }

            // Ngăn mọi thao tác mới trước khi đóng delegate.
            closed = true;
            delegate.close();
        } finally {
            writeLock.unlock();
        }
    }
}
```

Các điểm quan trọng trong ví dụ:

1. Mọi thao tác đọc đều giữ read lock từ lúc kiểm tra trạng thái đến khi truy cập delegate kết thúc.
2. `close()` giữ write lock, vì vậy nó chờ các reader hiện tại hoàn tất và ngăn reader khác đi qua vùng bảo vệ trong thời gian đóng.
3. `closed` được đặt thành `true` trước khi gọi `delegate.close()`. Nếu delegate ném `IOException`, wrapper vẫn từ chối sử dụng tiếp.
4. Lần gọi `close()` sau nhìn thấy `closed == true` và trả về mà không đóng delegate lần thứ hai.
5. Lock công bằng (`true`) giúp writer đang chờ không bị reader mới liên tục chen lên trước, giảm nguy cơ close bị trì hoãn vô hạn do reader liên tục đến.

Đây là chính sách *single close attempt*: nếu `delegate.close()` thất bại, caller nhận exception, nhưng wrapper không tự thử đóng lại. Điều đó cần được ghi rõ trong hợp đồng. Nếu underlying resource yêu cầu retry khi đóng thất bại, cần mô hình trạng thái và quy tắc retry riêng.

Ví dụ giả định `delegate` hỗ trợ cách đọc đồng thời. Một số stream hoặc client không bảo đảm điều đó; wrapper phải tuân theo hợp đồng của underlying resource. Một thao tác đọc bị block lâu cũng giữ read lock lâu, khiến close phải chờ. Nếu cần thời gian đóng có giới hạn, thiết kế cần thêm timeout hoặc cancellation theo khả năng của API bên dưới.

Không gọi `close()` từ chính luồng đang giữ read lock trong một thao tác đọc hoặc callback được thực thi bên trong vùng bảo vệ. `ReentrantReadWriteLock` không hỗ trợ nâng cấp read lock lên write lock theo cách này, nên lời gọi có thể tự chờ chính nó. Hãy kết thúc thao tác và nhả read lock trước khi đóng.

Không trả `delegate` trực tiếp cho caller. Nếu caller giữ tham chiếu raw và sử dụng ngoài lock, mọi bảo vệ vòng đời của wrapper đều có thể bị bỏ qua.

## 6. Đóng tài nguyên theo quyền sở hữu

Idempotent close giúp lời gọi đóng lặp ít rủi ro hơn, nhưng không thay thế mô hình ownership. Mỗi tài nguyên cần có một chủ sở hữu chịu trách nhiệm kết thúc vòng đời.

### 6.1. Owned resource và borrowed resource

- **Owned resource:** đối tượng đã tạo hoặc nhận quyền sở hữu tài nguyên. Chủ sở hữu có trách nhiệm đóng tài nguyên khi hoàn tất.
- **Borrowed resource:** đối tượng chỉ mượn hoặc sử dụng tài nguyên do thành phần khác sở hữu. Nó không được tự ý đóng tài nguyên đó.
- **Transferred ownership:** quyền sở hữu được chuyển rõ ràng sang thành phần khác; sau khi chuyển, bên cũ không tiếp tục đóng hoặc sử dụng tài nguyên.

Ví dụ, một repository nhận `DataSource` dùng chung thường chỉ mượn nó. Repository có thể lấy connection, dùng xong gọi `connection.close()` để trả connection về pool, nhưng không nên đóng `DataSource` nếu lifecycle của `DataSource` thuộc ứng dụng. Ngược lại, nếu một component tự tạo `DataSource` và được chỉ định sở hữu nó, component đó phải đóng pool khi dừng.

Với connection pool, `Connection.close()` thường trả lease về pool. Nó không nhất thiết đóng socket vật lý. Cần phân biệt vòng đời của connection handle mà request mượn với vòng đời của pool và kết nối vật lý do pool quản lý.

### 6.2. Quy tắc khi bọc tài nguyên

Một wrapper phải công bố rõ nó sở hữu hay chỉ mượn delegate:

- Nếu wrapper sở hữu delegate, `wrapper.close()` đóng delegate.
- Nếu wrapper chỉ mượn delegate, `wrapper.close()` chỉ đóng trạng thái và tài nguyên nội bộ của wrapper; không đóng delegate.
- Nếu ownership được chuyển vào wrapper, API khởi tạo cần thể hiện rõ việc chuyển quyền sở hữu.
- Không vừa đóng delegate trực tiếp ở caller vừa đóng delegate qua wrapper, trừ khi hợp đồng underlying resource cho phép và hành động đóng thực sự idempotent.

Một cách đặt tên có thể giúp giảm mơ hồ là tách factory nhận ownership và factory mượn tài nguyên, ví dụ `wrapOwned(input)` và `wrapBorrowed(input)`. Nếu dự án không dùng tên như vậy, cần thể hiện cùng ý nghĩa trong tài liệu API.

## 7. Đóng tài nguyên con và xử lý nhiều lỗi

Một đối tượng tổng hợp có thể sở hữu nhiều tài nguyên con, chẳng hạn client sở hữu connection manager và scheduler. Khi đóng, thường nên giải phóng theo thứ tự ngược với thứ tự tạo hoặc phụ thuộc: tài nguyên được tạo sau và phụ thuộc vào tài nguyên khác được đóng trước.

Nếu một thao tác đóng tài nguyên con thất bại, các tài nguyên còn lại vẫn cần được thử đóng. Không nên để exception đầu tiên khiến những tài nguyên phía sau bị bỏ quên.

`try-with-resources` tự đóng tài nguyên theo thứ tự ngược với thứ tự khai báo. Nếu thân khối lệnh đã ném exception và `close()` cũng ném exception, exception khi đóng được ghi nhận là suppressed exception trên exception chính. Điều này giữ lại nguyên nhân ban đầu và vẫn bảo toàn thông tin lỗi giải phóng.

Ví dụ:

```java
try (InputStream input = openInput();
     OutputStream output = openOutput()) {
    copy(input, output);
}
// output được đóng trước, sau đó input.
```

Với tài nguyên con được giữ trong field của một đối tượng tổng hợp, có thể áp dụng cùng nguyên tắc: đánh dấu đối tượng cha không còn cho phép thao tác mới, sau đó lần lượt đóng mọi tài nguyên con theo thứ tự phù hợp. Ghi nhận lỗi đầu tiên và thêm các lỗi đóng tiếp theo bằng `addSuppressed()`; cuối cùng ném lại lỗi đại diện nếu hợp đồng cho phép ném exception.

Không được bỏ qua lỗi đóng một cách âm thầm. Nếu API chọn log thay vì ném lỗi, cần bảo đảm log có đủ ngữ cảnh và caller biết rằng việc giải phóng có thể chưa hoàn tất.

## 8. Sử dụng try-with-resources đúng cách

Java cung cấp `AutoCloseable` để tài nguyên được đóng tự động khi rời khỏi phạm vi `try`:

```java
try (ManagedInput input = new ManagedInput(openStream())) {
    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) >= 0) {
        process(buffer, count);
    }
}
```

`try-with-resources` làm cho đường đi giải phóng rõ ràng và vẫn gọi `close()` khi thân khối lệnh kết thúc do exception hoặc `return`. Nó không tự làm cho mọi implementation `AutoCloseable` trở nên idempotent hay thread-safe. Đó vẫn là trách nhiệm của hợp đồng và implementation cụ thể.

Trong Java, `Closeable` quy định việc gọi `close()` trên stream đã đóng không có tác dụng; `AutoCloseable` rộng hơn và không tự áp đặt cùng bảo đảm idempotence cho mọi loại tài nguyên. Khi viết abstraction mới, hãy ghi rõ hành vi của nó thay vì suy ra từ tên interface.

Tránh gọi `close()` thủ công bên trong thân `try` rồi tiếp tục dùng tài nguyên. Nếu cần kết thúc sớm, có thể đóng và thoát khỏi phạm vi; mọi thao tác sau điểm đóng phải được xem là không hợp lệ.

## 9. Vòng đời trong tác vụ bất đồng bộ

Tài nguyên có thể được mượn trong một request rồi sử dụng bởi callback hoặc tác vụ nền. Khi đó, việc request kết thúc không đồng nghĩa tác vụ nền đã hoàn tất. Đóng tài nguyên ngay khi request kết thúc có thể khiến tác vụ nền gặp use-after-close.

Một số quy tắc hữu ích:

- Chỉ chuyển tài nguyên cho tác vụ nền khi ownership hoặc lease được chuyển rõ ràng.
- Nếu tác vụ nền chỉ mượn tài nguyên, chủ sở hữu phải giữ tài nguyên mở đến khi tác vụ hoàn tất.
- Khi cancellation xảy ra, dừng công việc theo hợp đồng của executor hoặc thư viện và giải phóng lease đúng một lần.
- Không giả định `Future.cancel()` luôn dừng được I/O hoặc giải phóng mọi tài nguyên ngay lập tức.
- Khi ứng dụng shutdown, ngừng nhận công việc mới, chờ hoặc hủy công việc đang chạy theo deadline, rồi mới đóng tài nguyên mà chúng phụ thuộc.

Nếu nhiều tác vụ cần dùng một tài nguyên chia sẻ trong khi có thể đóng từ bên ngoài, cần một cơ chế lease hoặc reference count. Mỗi tác vụ lấy lease trước khi dùng và trả lease khi hoàn tất; chủ sở hữu chỉ đóng tài nguyên khi ngừng nhận lease mới và số lease đang hoạt động về 0. Cơ chế này phức tạp hơn lock đơn giản và cần kiểm tra kỹ các đường đi exception, cancellation và timeout để tránh rò rỉ lease.

## 10. Những anti-pattern dễ gây lỗi vòng đời

### 10.1. Chỉ đặt cờ sau khi đóng

```java
delegate.close();
closed = true;
```

Nếu `delegate.close()` ném exception, cờ không được cập nhật. Lần gọi tiếp theo có thể đóng lại một tài nguyên ở trạng thái không xác định. Nếu chọn chính sách single close attempt, hãy chuyển trạng thái sang đóng trước khi gọi delegate.

### 10.2. Đặt cờ nhưng không bảo vệ thao tác sử dụng

Một cờ volatile hoặc atomic giúp các luồng nhìn thấy trạng thái mới, nhưng vẫn có khoảng trống giữa kiểm tra và truy cập. Cần khóa hoặc lease bao quanh toàn bộ thao tác để phối hợp với close.

### 10.3. Đóng cả tài nguyên đi mượn

Một component đóng `DataSource`, executor hoặc client dùng chung có thể làm hỏng những component khác. Hãy phân biệt ownership với quyền sử dụng.

### 10.4. Nuốt exception khi đóng

```java
try {
    delegate.close();
} catch (Exception ignored) {
    // Bỏ qua hoàn toàn
}
```

Nuốt lỗi làm mất dấu hiệu file descriptor, socket hoặc native resource có thể chưa được giải phóng. Hãy ném lại, gắn suppressed exception hoặc ghi log có ngữ cảnh theo hợp đồng.

### 10.5. Trả tham chiếu raw ra ngoài

Nếu wrapper cung cấp getter trả thẳng underlying resource, caller có thể truy cập sau khi wrapper đã đóng hoặc tự đóng resource trước chủ sở hữu. Ưu tiên cung cấp các thao tác cần thiết qua wrapper để lifecycle guard luôn có hiệu lực.

### 10.6. Dựa vào garbage collector để đóng tài nguyên

Garbage collector quản lý bộ nhớ heap, không phải cơ chế xác định thời điểm đóng socket, file hoặc connection. Cleaner/finalization có thể hỗ trợ thu hồi dự phòng trong một số trường hợp, nhưng không thay thế `close()` rõ ràng và xác định.

## 11. Kiểm thử hợp đồng close và use-after-close

Kiểm thử nên tập trung vào hành vi quan sát được của lớp quản lý tài nguyên:

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Gọi close một lần | Delegate được đóng theo đúng chính sách |
| Gọi close nhiều lần tuần tự | Delegate không bị đóng lặp ngoài hợp đồng |
| Nhiều luồng gọi close đồng thời | Chỉ một lần giải phóng thực sự diễn ra |
| Gọi phương thức sau close | Nhận đúng exception đã công bố; delegate không bị truy cập |
| Close trong lúc thao tác đang chạy | Tuân thủ chính sách: chờ, hủy hoặc từ chối có kiểm soát |
| Delegate.close() ném lỗi | Trạng thái và khả năng retry đúng như hợp đồng |
| Tài nguyên con đầu tiên đóng lỗi | Các tài nguyên con còn lại vẫn được thử đóng |
| Wrapper mượn delegate | Đóng wrapper không đóng tài nguyên thuộc caller |
| Tác vụ bất đồng bộ còn chạy | Tài nguyên không bị đóng trước khi lease hoặc tác vụ kết thúc |

Với kiểm thử đồng thời, dùng latch hoặc barrier để tạo đúng thời điểm tranh chấp thay vì dựa vào `sleep`. Có thể dùng delegate giả ghi nhận số lần `close()` và số lần truy cập sau đóng. Kiểm thử cần xác nhận cả trạng thái trả về lẫn tác động thực tế lên underlying resource.

## 12. Checklist thiết kế trước khi phát hành

- Xác định rõ chủ sở hữu và các bên chỉ mượn tài nguyên.
- Công bố trạng thái hợp lệ và exception khi sử dụng sau khi đóng.
- Quy định `close()` có idempotent và thread-safe hay không.
- Phối hợp thao tác đang chạy với close; không chỉ dựa vào một cờ atomic.
- Chọn chính sách khi underlying close thất bại: kết thúc một lần hay cho phép retry có kiểm soát.
- Đóng tài nguyên con theo thứ tự phù hợp và giữ lại các lỗi phụ.
- Không để lộ raw handle làm vô hiệu hóa lifecycle guard.
- Xử lý cancellation và shutdown trước khi đóng tài nguyên dùng chung.
- Kiểm thử close lặp, close đồng thời, use-after-close và lỗi giải phóng.

Thiết kế close có thể gọi lặp và chặn sử dụng sau khi đóng giúp vòng đời tài nguyên trở nên dễ dự đoán. Khi ownership, trạng thái và chính sách đồng thời được xác định rõ, ứng dụng giảm nguy cơ giải phóng lặp, truy cập tài nguyên không hợp lệ, rò rỉ và lỗi dây chuyền trong quá trình shutdown hoặc xử lý exception.
