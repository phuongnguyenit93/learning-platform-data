# Phân biệt an toàn luồng và an toàn dữ liệu bền vững

Một ứng dụng Java có thể chạy đúng khi chỉ có một luồng ghi dữ liệu, nhưng bắt đầu tạo bản ghi sai hoặc mất cập nhật khi nhiều luồng cùng thao tác. Ngược lại, một ứng dụng có khóa luồng rất chặt vẫn có thể mất dữ liệu nếu tiến trình dừng trước khi byte được đồng bộ xuống thiết bị lưu trữ. Hai vấn đề này liên quan với nhau nhưng không giống nhau: **an toàn luồng** bảo vệ trạng thái khi nhiều luồng cùng chạy; **an toàn dữ liệu bền vững** bảo vệ trạng thái đã lưu qua lỗi ghi, crash hoặc mất điện.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, Java `Path`, `Files`, stream và `FileChannel` cung cấp các thao tác đọc/ghi tệp. Tuy nhiên, một lời gọi API thành công không tự bảo đảm nhiều luồng cập nhật đúng thứ tự, và một `synchronized` block cũng không tự làm byte bền vững. Thiết kế đúng cần phối hợp cơ chế đồng bộ trong tiến trình với giao thức ghi, xác minh và phục hồi trên filesystem.

## 1. Hai loại an toàn bảo vệ hai ranh giới khác nhau

**An toàn luồng (thread safety)** trả lời câu hỏi: nếu nhiều luồng cùng gọi một thành phần hoặc cùng truy cập một cấu trúc dữ liệu, trạng thái trong bộ nhớ có còn nhất quán không? Các cơ chế như `synchronized`, `Lock`, `AtomicInteger`, `volatile` và lớp trong `java.util.concurrent` hỗ trợ giải quyết vấn đề này.

**An toàn dữ liệu bền vững (persistent data safety)** trả lời câu hỏi: sau khi ứng dụng báo đã lưu thành công, dữ liệu có thể được đọc lại chính xác sau khi tiến trình dừng, hệ điều hành crash hoặc thiết bị mất điện theo mức bảo đảm đã chọn không? Các cơ chế như ghi tệp tạm, kiểm tra checksum, `FileChannel.force(...)`, atomic move, journal, commit marker và recovery hỗ trợ giải quyết vấn đề này.

| Khía cạnh | An toàn luồng | An toàn dữ liệu bền vững |
|---|---|---|
| Trạng thái được bảo vệ | Đối tượng và dữ liệu trong bộ nhớ khi các luồng cùng chạy | Byte, metadata, tên tệp và trạng thái commit trên storage |
| Lỗi cần ngăn | Race condition, visibility lỗi, lost update giữa các luồng | Ghi dở, dữ liệu hỏng, mất cập nhật sau crash, namespace chưa bền vững |
| Cơ chế thường dùng | `synchronized`, `Lock`, atomic classes, concurrent collections | Temp file, checksum, `force`, atomic move, journal, backup, recovery |
| Phạm vi | Thường trong một JVM | Qua nhiều lần chạy; có thể cần phối hợp nhiều tiến trình |
| Điều không tự bảo đảm | Dữ liệu được ghi xuống thiết bị | Các luồng trong JVM không ghi đè hoặc đọc trạng thái lỗi |

Một hệ thống lưu trữ tệp đáng tin cậy cần cả hai lớp khi có nhiều luồng cùng cập nhật dữ liệu.

## 2. Race condition khi nhiều luồng cùng cập nhật tệp

Giả sử một tệp `counter.txt` đang chứa số `10`. Hai luồng cùng tăng bộ đếm:

```text
Thread A: đọc 10
Thread B: đọc 10
Thread A: tính 11
Thread B: tính 11
Thread A: ghi 11
Thread B: ghi 11
```

Kết quả cuối cùng là `11`, trong khi hai lần tăng đã xảy ra và kết quả mong muốn là `12`. Đây là lost update. Mỗi thao tác đọc và ghi riêng lẻ có thể thành công, nhưng chuỗi đọc → tính toán → ghi không được bảo vệ như một thao tác logic duy nhất.

Một lỗi khác là hai luồng cùng mở tệp ở chế độ truncate. Luồng này có thể xóa nội dung mà luồng kia vừa ghi; hoặc hai chuỗi byte bị xen kẽ tùy API, buffer và cách mở tệp. Không nên giả định một lời gọi `Files.writeString(...)` sẽ tự phối hợp với mọi writer khác.

Với dữ liệu dạng record, race condition còn có thể làm:

- Hai luồng cấp cùng một sequence number.
- Header độ dài của bản ghi thuộc luồng A nhưng payload lại thuộc luồng B.
- Hai luồng cùng chọn một tên tệp tạm hoặc segment đích.
- Một luồng cập nhật manifest trong khi luồng khác đang thay segment.
- Reader quan sát index mới nhưng tệp dữ liệu chưa được công bố.

Giải pháp phải xác định vùng thao tác cần được bảo vệ, thay vì chỉ khóa một câu lệnh ghi cuối cùng.

## 3. `synchronized` bảo vệ trạng thái trong JVM

Từ khóa `synchronized` cho phép một luồng tại một thời điểm đi vào vùng được đồng bộ trên cùng monitor. Khi một luồng thoát khỏi synchronized block và một luồng khác sau đó lấy cùng monitor, quan hệ happens-before giúp các thay đổi trong bộ nhớ được nhìn thấy theo Java Memory Model.

Ví dụ với một đối tượng dùng chung:

```java
final class InMemoryCounter {
    private int value;

    public synchronized int increment() {
        value = Math.addExact(value, 1);
        return value;
    }

    public synchronized int get() {
        return value;
    }
}
```

Nếu mọi luồng gọi cùng một instance `InMemoryCounter`, hai phương thức được đồng bộ trên monitor của instance đó. Nhưng nếu tạo hai instance khác nhau, mỗi instance có monitor riêng và không phối hợp với nhau.

Điểm này đặc biệt quan trọng khi một ứng dụng tạo nhiều repository hoặc store cùng trỏ đến một tệp. `synchronized` trên phương thức instance của hai store khác nhau không bảo vệ chung tệp. Cần dùng một lock được chia sẻ cho cùng tài nguyên hoặc một thành phần ghi duy nhất.

`synchronized` chỉ điều phối luồng trong cùng JVM. Một tiến trình Java khác hoặc một chương trình bên ngoài không bị khóa bởi monitor đó.

## 4. `Lock` và phạm vi khóa theo tài nguyên

`ReentrantLock` cho phép khóa tường minh, hỗ trợ `tryLock`, timeout, interruptible lock và nhiều tính năng điều phối khác. Dù dùng `synchronized` hay `Lock`, điều quan trọng là mọi đường ghi vào cùng tài nguyên phải tuân theo cùng một giao thức.

```java
import java.util.concurrent.locks.ReentrantLock;

final class SharedResource {
    private final ReentrantLock lock;
    private int value;

    SharedResource(ReentrantLock sharedLock) {
        this.lock = sharedLock;
    }

    int increment() {
        lock.lock();
        try {
            value = Math.addExact(value, 1);
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Truyền cùng một `ReentrantLock` vào các đối tượng cùng bảo vệ một tài nguyên giúp chúng phối hợp trong JVM. `finally` bảo đảm khóa được nhả ngay cả khi phép tính hoặc thao tác bên trong ném exception.

Không nên khóa một đối tượng khác nhau ở từng repository rồi nghĩ rằng chúng đang bảo vệ cùng một file. Có thể tổ chức một store singleton, một lock được inject từ thành phần quản lý vòng đời, hoặc một writer service nhận mọi yêu cầu ghi.

Khóa quá rộng làm giảm khả năng chạy song song; khóa quá hẹp không bảo vệ được thao tác logic. Hãy xác định đúng vùng tới hạn, ví dụ toàn bộ chuỗi đọc trạng thái hiện tại → tính trạng thái mới → ghi phiên bản mới → công bố phiên bản.

## 5. Khóa phải bao trùm thao tác read-modify-write

Nếu mỗi luồng thực hiện một lần cập nhật dựa trên giá trị hiện tại của tệp, khóa phải bao trùm cả đọc, tính toán và công bố. Chỉ khóa riêng lệnh ghi vẫn để lại cửa sổ lost update.

Ví dụ sau dùng một abstraction cho phần đọc và công bố bền vững:

```java
import java.io.IOException;
import java.util.concurrent.locks.Lock;

interface CounterFile {
    int readCurrent() throws IOException;

    // Phải thực hiện giao thức ghi bền vững của store:
    // ghi temp, xác minh, force và công bố theo policy đã chọn.
    void publish(int value) throws IOException;
}

final class PersistentCounter {
    private final Lock lock;
    private final CounterFile file;

    PersistentCounter(Lock sharedLock, CounterFile file) {
        this.lock = sharedLock;
        this.file = file;
    }

    int increment() throws IOException {
        lock.lock();
        try {
            int current = file.readCurrent();
            int next = Math.addExact(current, 1);
            file.publish(next);
            return next;
        } finally {
            lock.unlock();
        }
    }
}
```

Ví dụ giả định mọi `PersistentCounter` cùng thao tác trên một tệp đều nhận cùng `Lock` và cùng tuân theo giao thức. `publish` là ranh giới giữa logic đồng thời và tầng persistence; nó phải tự xử lý temp file, kiểm tra dữ liệu, force, move và recovery theo durability policy. Khóa trong JVM không thay thế các bước đó.

Nếu `publish` thất bại, phương thức ném `IOException` và khóa vẫn được nhả. Caller không nên tự suy luận rằng dữ liệu chắc chắn chưa thay đổi: lỗi có thể xảy ra sau khi rename đã thành công nhưng directory sync hoặc bước xác nhận sau đó thất bại. Store cần định nghĩa trạng thái commit và cách retry idempotent.

## 6. An toàn luồng không đồng nghĩa với durability

Ví dụ `InMemoryCounter` có thể thread-safe, nhưng khi JVM dừng thì giá trị trong heap biến mất nếu chưa được ghi ra storage. Ngược lại, một tệp đã được ghi và force đúng cách vẫn có thể bị hai luồng cập nhật dựa trên cùng một snapshot cũ.

| Cơ chế | Giải quyết | Không giải quyết |
|---|---|---|
| `synchronized` | Loại trừ lẫn nhau và visibility trong các luồng dùng cùng monitor | Không force byte, không khóa tiến trình khác |
| `ReentrantLock` | Điều phối các luồng dùng cùng lock | Không tự làm tệp nguyên tử hoặc bền vững |
| `AtomicInteger` | Cập nhật nguyên tử một giá trị trong bộ nhớ | Không tự ghi giá trị xuống tệp |
| `ConcurrentHashMap` | Truy cập/cập nhật map an toàn luồng theo API | Không phải database hoặc persistent index |
| `FileChannel.force(true)` | Yêu cầu đồng bộ nội dung và metadata của tệp | Không phối hợp các luồng, không tự đồng bộ entry thư mục |
| `ATOMIC_MOVE` | Yêu cầu thao tác move nguyên tử nếu provider hỗ trợ | Không ngăn lost update, không tự bảo đảm durability sau mất điện |
| `FileLock` | Cơ chế phối hợp khóa file giữa các tiến trình theo hỗ trợ nền tảng | Không thay thế lock trong JVM và không tạo transaction nhiều tệp |

Một giao thức ghi đúng thường kết hợp lock phù hợp, ghi phiên bản mới, kiểm tra nội dung, force file, công bố phiên bản và đồng bộ namespace theo mức bảo đảm cần thiết.

## 7. `volatile` và atomic classes không thay thế lock cho file

`volatile` giúp các luồng nhìn thấy giá trị mới của một biến và thiết lập một số quan hệ thứ tự bộ nhớ. Nó không làm cho chuỗi thao tác gồm đọc tệp, tính toán, ghi tệp trở thành nguyên tử.

Ví dụ:

```java
private volatile int currentValue;

void incrementAndPersist() throws IOException {
    int next = currentValue + 1;
    writeFile(next);
    currentValue = next;
}
```

Đoạn code vẫn có race condition: hai luồng có thể cùng đọc một giá trị cũ, cùng tính một giá trị mới và ghi đè kết quả của nhau. `volatile` không biến `currentValue++` thành một thao tác nguyên tử read-modify-write.

`AtomicInteger.incrementAndGet()` bảo vệ phép tăng trong bộ nhớ, nhưng nếu sau đó nhiều luồng cùng ghi các giá trị trả về vào một tệp, thứ tự hoàn tất I/O có thể khác thứ tự cấp số. Tệp có thể kết thúc bằng giá trị cũ nếu một lần ghi chậm hoàn tất sau một lần ghi mới.

Nếu dùng atomic class để cấp sequence number, cần thiết kế thứ tự commit và recovery. Một sequence number đã cấp trong heap nhưng chưa commit xuống tệp có thể bị mất sau crash; nếu sequence phải không lặp qua các lần chạy, cần lưu và phục hồi nó bằng giao thức bền vững.

## 8. Buffer và channel cũng cần quy tắc sở hữu

`ByteBuffer` có trạng thái mutable gồm `position`, `limit` và `mark`. Một buffer không nên được nhiều luồng cùng thay đổi trạng thái mà không có đồng bộ. Nếu một luồng gọi `flip()` trong khi luồng khác đang `put()` hoặc `get()`, dữ liệu có thể bị đọc sai hoặc ghi sai vùng.

Các quy tắc đơn giản:

- Mỗi thao tác I/O nên sở hữu buffer riêng, hoặc mượn buffer từ pool có giao thức acquire/release rõ ràng.
- Không trả buffer về pool khi channel vẫn đang dùng nó.
- Không chia sẻ một buffer mutable giữa nhiều luồng nếu không có khóa bảo vệ toàn bộ thao tác.
- Nếu dùng direct buffer, quản lý cả giới hạn native memory và vòng đời pool.
- Không giả định channel thread-safe đồng nghĩa buffer truyền vào channel cũng thread-safe.

`FileChannel` có thể được dùng từ nhiều luồng theo hợp đồng của API, nhưng các thao tác phụ thuộc vị trí channel và kích thước tệp có quy tắc phối hợp riêng. Positional read/write nhận offset tường minh tránh dùng chung vị trí hiện tại, nhưng không tự ngăn hai luồng ghi đè cùng một vùng byte. Phải quản lý quyền sở hữu offset hoặc khóa các vùng dữ liệu có thể xung đột.

## 9. Khóa trong tiến trình và khóa liên tiến trình

`synchronized` và `ReentrantLock` chỉ phối hợp các luồng trong một JVM. Nếu hai tiến trình Java cùng mở một file, mỗi tiến trình có monitor và lock object riêng; chúng không nhìn thấy khóa của nhau.

`FileLock` của `FileChannel` cung cấp khóa trên vùng tệp và có thể dùng để phối hợp giữa các tiến trình nếu filesystem/provider hỗ trợ. Tuy nhiên:

- Khóa có thể là advisory; mọi writer cần tuân theo cùng giao thức.
- Hai thread trong cùng JVM yêu cầu các khóa chồng lấn có thể gặp `OverlappingFileLockException` thay vì chờ như một khóa nội bộ thông thường.
- Khóa vùng byte không tự làm chuỗi thao tác nhiều tệp thành transaction.
- Hành vi trên filesystem mạng và hệ điều hành có thể khác; phải kiểm thử môi trường thực tế.
- Vẫn nên dùng lock trong JVM để điều phối các thread trước khi lấy `FileLock` và tránh xung đột nội bộ.

Với một tệp được chia sẻ giữa nhiều tiến trình, mô hình thường cần hai tầng: lock trong JVM để điều phối thread, sau đó `FileLock` để phối hợp với tiến trình khác. Cần quy định thứ tự lấy khóa thống nhất để tránh deadlock.

## 10. Single-writer và hàng đợi ghi

Một cách giảm độ phức tạp là cho mọi yêu cầu ghi đi qua một writer duy nhất. Các luồng nghiệp vụ gửi lệnh vào queue; writer xử lý lần lượt, cấp sequence, ghi record và commit theo một giao thức duy nhất.

```mermaid
flowchart TD
    A[Thread nghiệp vụ A] --> Q[BlockingQueue lệnh ghi]
    B[Thread nghiệp vụ B] --> Q
    C[Thread nghiệp vụ C] --> Q
    Q --> W[Single writer]
    W --> R[Đọc trạng thái / cấp sequence]
    R --> T[Ghi temp hoặc append frame]
    T --> F[Force và xác minh]
    F --> P[Công bố commit]
    P --> D[Tệp dữ liệu]
```

Ưu điểm:

- Giảm số nơi có thể ghi vào cùng một tệp.
- Dễ bảo đảm thứ tự sequence và thứ tự commit.
- Dễ gom nhiều bản ghi thành batch để giảm số lần force.
- Dễ đo queue depth, thời gian chờ và tốc độ ghi.

Nhược điểm:

- Writer có thể trở thành bottleneck.
- Queue cần giới hạn để tránh tiêu thụ bộ nhớ không kiểm soát.
- Khi writer lỗi, hệ thống cần backpressure, retry hoặc từ chối lệnh rõ ràng.
- Cần quy định lúc nào caller được xác nhận: khi lệnh vào queue, khi byte đã ghi, hay khi commit đạt durability policy.

Không được trả kết quả “đã lưu bền vững” ngay khi mới enqueue. Nếu API bất đồng bộ, hãy trả một completion stage/future để caller biết thời điểm commit hoàn tất và lỗi nếu có.

## 11. Phân biệt các mốc hoàn thành của một lần ghi

Một lần ghi dữ liệu có nhiều mốc:

1. **Accepted:** yêu cầu được nhận vào queue hoặc service.
2. **Serialized:** yêu cầu đã được sắp thứ tự và cấp sequence.
3. **Written:** byte đã được chuyển đến channel/stream.
4. **Forced:** file content/metadata đã được yêu cầu đồng bộ qua `force` hoặc tùy chọn tương ứng.
5. **Published:** tên tệp, manifest hoặc commit marker đã được công bố.
6. **Namespace durable:** directory entry đã được đồng bộ theo khả năng nền tảng nếu chính sách yêu cầu.
7. **Acknowledged:** ứng dụng xác nhận cho caller theo mức bảo đảm đã công bố.

Các mốc này không đồng nghĩa. Ví dụ `OutputStream.write()` thành công chỉ cho biết dữ liệu đã được chuyển qua API; dữ liệu có thể còn trong buffer. `flush()` đẩy dữ liệu qua lớp buffer của Java nhưng không tương đương `fsync`. `FileChannel.force(true)` yêu cầu đồng bộ nội dung và metadata tệp, còn thay đổi entry thư mục cần cơ chế riêng theo nền tảng.

API của store nên mô tả rõ khi nào một future hoàn tất hoặc phương thức trả về. Nếu caller cần đảm bảo dữ liệu sống qua crash, chỉ xác nhận sau mốc durability mà hệ thống thực sự hỗ trợ.

## 12. Trình tự kết hợp thread safety và persistence safety

Một thao tác cập nhật trạng thái có thể được tổ chức như sau:

```text
Thread lấy lock dùng chung
        |
        v
Đọc phiên bản đã commit
        |
        v
Tính trạng thái mới
        |
        v
Mã hóa và kiểm tra dữ liệu
        |
        v
Ghi tệp tạm / segment mới
        |
        v
Force nội dung tệp
        |
        v
Công bố bằng move/commit marker/manifest
        |
        v
Directory sync nếu durability policy yêu cầu
        |
        v
Cập nhật cache trong bộ nhớ và xác nhận caller
        |
        v
Nhả lock
```

Thứ tự cập nhật cache cần được thiết kế cẩn thận. Nếu cập nhật cache trước khi commit bền vững, thread đọc có thể thấy giá trị mới trong khi tệp vẫn là phiên bản cũ. Nếu chỉ cập nhật cache sau commit, reader trong JVM sẽ thấy trạng thái nhất quán hơn với dữ liệu đã công bố.

Nếu commit thất bại ở giữa quy trình, không nên cập nhật cache như thể thành công. Nhưng nếu lỗi xảy ra sau move, trạng thái filesystem có thể đã thay đổi; cần đọc lại generation/manifest để xác định kết quả trước khi retry.

## 13. Đọc đồng thời trong lúc writer cập nhật

Reader có thể chạy đồng thời với writer. Nếu writer ghi đè trực tiếp một tệp đang được reader mở, reader có thể thấy nội dung thay đổi trong lúc đang đọc, tùy cách mở và filesystem. Một chiến lược thường dùng là tạo phiên bản mới bất biến rồi công bố bằng một thao tác đổi tên hoặc cập nhật pointer đã được kiểm chứng.

Với mô hình generation:

```text
store/
  generation-0041.dat  <- reader cũ đang dùng
  generation-0042.tmp  <- writer đang chuẩn bị
```

Sau khi generation mới hoàn tất và commit, writer công bố nó. Reader mới chọn generation mới; reader cũ có thể tiếp tục đọc generation cũ nếu handle còn hợp lệ. Việc dọn generation cũ cần chờ không còn reader sử dụng, thông qua reference count, lease hoặc một cơ chế vòng đời phù hợp.

Atomic move chỉ bảo vệ thao tác công bố một entry nếu provider hỗ trợ; nó không tự quản lý vòng đời reader, không đồng bộ cache trong JVM và không thay thế directory durability.

## 14. Deadlock và thứ tự lấy khóa

Nếu một thao tác cần khóa nhiều tài nguyên, mọi luồng phải lấy khóa theo cùng thứ tự. Ví dụ luồng A lấy khóa tenant rồi khóa manifest, trong khi luồng B lấy khóa manifest rồi khóa tenant; hai luồng có thể chờ nhau vô hạn.

Các nguyên tắc giảm deadlock:

- Xác định thứ tự toàn cục cho các khóa, ví dụ theo ID tài nguyên đã sắp xếp.
- Giữ vùng khóa ngắn nhất có thể nhưng vẫn bao trùm thao tác logic.
- Tránh gọi callback tùy ý hoặc thực hiện I/O không giới hạn khi đang giữ nhiều khóa.
- Dùng `tryLock(timeout)` khi cần khả năng phát hiện tắc nghẽn và xử lý timeout.
- Ghi log tên tài nguyên, thread và thời gian chờ khi lock lâu.
- Không nhả khóa trước khi trạng thái chia sẻ đã ở một điểm nhất quán.

Với single-writer, nhiều deadlock giữa các writer có thể được loại bỏ, nhưng vẫn cần tránh để writer chờ một callback đang chờ chính writer hoàn thành.

## 15. Kiểm thử hai lớp an toàn

Kiểm thử thread safety và durability cần các bộ test khác nhau, sau đó kết hợp chúng:

**Thread safety:**

- Nhiều thread cùng tăng một giá trị; kiểm tra kết quả cuối bằng tổng số lần gọi.
- Nhiều store instance dùng cùng file; xác minh chúng dùng chung lock.
- Hai luồng cùng cấp sequence; không có sequence trùng.
- Nhiều reader trong lúc writer publish generation mới.
- Kiểm tra buffer pool không cấp cùng buffer cho hai thread cùng lúc.
- Dùng timeout để phát hiện deadlock hoặc starvation.

**Persistent data safety:**

- Dừng tiến trình giữa lúc ghi temp, force và publish.
- Giả lập lỗi write, force, move hoặc directory sync.
- Làm hỏng header, checksum hoặc manifest rồi xác minh recovery.
- Khởi động lại và kiểm tra chỉ generation đã commit được dùng.
- Kiểm tra retry sau lỗi không tạo bản ghi trùng.
- Kiểm tra backup/restore và dữ liệu sau phục hồi.

**Kiểm thử kết hợp:**

- Nhiều thread gửi cập nhật trong khi tiến trình bị dừng ở các điểm commit.
- Khởi động lại và xác minh mọi cập nhật đã được xác nhận bền vững đều còn, còn cập nhật chưa được xác nhận tuân theo recovery policy.
- Chạy nhiều process nếu kho được chia sẻ liên tiến trình; lock trong JVM riêng lẻ không đủ.

Không dùng `Thread.sleep()` làm bằng chứng về thứ tự chạy. Hãy dùng latch, barrier, executor, future và hook kiểm thử tại các điểm cần điều khiển.

## 16. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Nghĩ `synchronized` làm dữ liệu bền vững | Monitor chỉ điều phối luồng và visibility trong JVM | Kết hợp giao thức ghi/force/recovery |
| Nghĩ `force(true)` ngăn lost update | Force không điều phối các luồng đọc-tính-ghi | Khóa toàn bộ read-modify-write |
| Mỗi repository có một `ReentrantLock` riêng | Các lock không phối hợp dù cùng trỏ một tệp | Inject lock dùng chung hoặc single writer |
| Chỉ khóa lệnh ghi cuối | Hai luồng vẫn có thể cùng đọc snapshot cũ | Khóa từ trước khi đọc đến sau commit |
| Dùng `volatile` cho phép tăng | Read-modify-write vẫn không nguyên tử | Dùng atomic class hoặc lock phù hợp |
| Dùng `ConcurrentHashMap` làm persistent index | Map chỉ tồn tại trong heap và không tự đồng bộ xuống tệp | Có giao thức lưu index và rebuild |
| Chia sẻ `ByteBuffer` mutable giữa các luồng | Position/limit và nội dung có thể bị tranh chấp | Buffer riêng hoặc pool có ownership |
| Dùng lock JVM để phối hợp hai process | Mỗi process có bộ nhớ và monitor riêng | Thêm `FileLock` hoặc cơ chế IPC |
| Xác nhận caller ngay khi enqueue | Lệnh có thể chưa được ghi hoặc commit | Xác nhận theo completion của durability policy |
| Cập nhật cache trước khi commit | Reader trong JVM thấy trạng thái chưa bền vững | Cập nhật cache sau khi publish thành công |

## 17. Checklist thiết kế

- [ ] Xác định tài nguyên được nhiều thread chia sẻ: object, buffer, channel, file hay manifest.
- [ ] Dùng cùng một lock cho mọi đường cập nhật cùng tài nguyên trong JVM.
- [ ] Khóa toàn bộ chuỗi read-modify-write, không chỉ lệnh ghi.
- [ ] Dùng `finally` để luôn nhả lock.
- [ ] Quy định ownership và vòng đời của `ByteBuffer`.
- [ ] Tách lock trong JVM khỏi `FileLock` liên tiến trình.
- [ ] Thiết kế giao thức ghi bền vững độc lập với cơ chế thread safety.
- [ ] Chỉ xác nhận “đã lưu” sau mốc commit/durability đã công bố.
- [ ] Cập nhật cache sau khi commit thành công hoặc có cơ chế đồng bộ tương đương.
- [ ] Có recovery và retry idempotent cho lỗi xảy ra giữa các bước commit.
- [ ] Cân nhắc single-writer queue khi nhiều writer làm giao thức quá phức tạp.
- [ ] Kiểm thử đồng thời, crash, restart và nhiều process nếu cần.

## 18. Tự kiểm tra

1. An toàn luồng và an toàn dữ liệu bền vững khác nhau ở trạng thái nào được bảo vệ?
2. Vì sao `synchronized` không thay thế `FileChannel.force(true)`?
3. Vì sao `force(true)` không ngăn hai luồng cùng đọc một giá trị rồi ghi đè lẫn nhau?
4. Nếu hai repository có hai `ReentrantLock` riêng nhưng cùng ghi một tệp, điều gì có thể xảy ra?
5. Vì sao cần khóa toàn bộ chuỗi read-modify-write?
6. `volatile` và `AtomicInteger` có giới hạn gì khi kết hợp với file I/O?
7. Khi nào cần cả lock trong JVM và `FileLock`?
8. Vì sao không nên xác nhận một yêu cầu đã lưu bền vững ngay khi nó mới vào queue?
9. Nếu publish đã xảy ra nhưng directory sync thất bại, cần làm gì trước khi retry?

An toàn luồng bảo vệ các thao tác trong bộ nhớ khỏi race condition; an toàn dữ liệu bền vững bảo vệ nội dung và trạng thái đã công bố khỏi lỗi lưu trữ và sự cố. Với file persistence, hai lớp phải phối hợp: khóa dùng chung bao trùm thao tác logic, còn writer thực hiện giao thức ghi, xác minh, force, publish và recovery. Khi phân biệt rõ phạm vi của từng cơ chế, ứng dụng có thể vừa xử lý nhiều luồng nhất quán vừa đưa ra cam kết lưu dữ liệu chính xác.
