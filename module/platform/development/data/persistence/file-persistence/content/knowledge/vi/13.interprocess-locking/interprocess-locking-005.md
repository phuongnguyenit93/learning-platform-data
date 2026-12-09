# Phân biệt chờ khóa và thử lấy khóa không chờ

Khi nhiều tiến trình cùng truy cập một tệp dữ liệu, chúng cần một giao thức phối hợp để tránh cùng sửa một vùng dữ liệu hoặc đọc trạng thái chưa hoàn chỉnh. Java NIO cung cấp `FileChannel.lock()` và `FileChannel.tryLock()` để lấy khóa trên một vùng byte của tệp. Hai phương thức có mục tiêu giống nhau nhưng khác cách xử lý khi vùng khóa đang được tiến trình khác giữ:

- `lock()` **chờ** cho đến khi có thể lấy được khóa, hoặc cho đến khi thao tác bị gián đoạn hay channel đóng.
- `tryLock()` **thử ngay**; nếu tiến trình khác đang giữ vùng khóa, phương thức thường trả về `null` để caller tự quyết định chờ, thử lại hoặc bỏ qua công việc.

Chọn cách nào ảnh hưởng đến độ trễ, thông lượng, khả năng hủy, nguy cơ deadlock và cách ứng dụng phản hồi khi có tranh chấp. Một API chờ khóa phù hợp khi công việc phải được thực hiện theo thứ tự và caller có thể chờ. Thử khóa không chờ phù hợp khi caller có thể bỏ qua, trả trạng thái bận hoặc tự đặt deadline.

`FileLock` là khóa ở mức hệ thống tệp và chủ yếu phối hợp các tiến trình tuân thủ cùng giao thức. Nó không thay thế khóa trong JVM, không tự làm thao tác ghi nguyên tử và không bảo đảm mọi hệ thống tệp mạng có semantics giống hệ thống tệp cục bộ.

## Khóa tệp giải quyết vấn đề gì?

Giả sử hai tiến trình cùng cập nhật một tệp chứa bộ đếm. Cả hai đọc giá trị `10`, cùng tăng lên `11` rồi ghi lại. Kết quả cuối cùng vẫn là `11`, trong khi đúng ra phải là `12`. Đây là lỗi mất cập nhật (*lost update*).

```text
Process A                         Process B
---------                         ---------
read value = 10
                                  read value = 10
calculate 11
                                  calculate 11
write 11
                                  write 11

Kết quả cuối: 11 (mất một lần tăng)
```

Nếu cả hai tiến trình cùng lấy khóa trước khi đọc, cập nhật và ghi, chúng sẽ thực hiện vùng tới hạn tuần tự:

```text
Process A                         Process B
---------                         ---------
acquire lock
read 10
write 11
release lock
                                  acquire lock
                                  read 11
                                  write 12
                                  release lock
```

Điều kiện quan trọng là mọi writer đều phải dùng cùng tệp khóa, cùng vùng byte và cùng quy tắc thứ tự. Một tiến trình không lấy khóa vẫn có thể sửa tệp trong khi tiến trình khác đang giữ khóa, đặc biệt trên hệ thống dùng khóa advisory.

## `FileChannel.lock()` và `tryLock()`

Hai API có các overload khóa toàn bộ tệp hoặc một vùng byte:

```java
FileLock lock() throws IOException;
FileLock lock(long position, long size, boolean shared) throws IOException;

FileLock tryLock() throws IOException;
FileLock tryLock(long position, long size, boolean shared)
        throws IOException;
```

`lock()` mặc định yêu cầu khóa độc quyền toàn bộ tệp, tương đương vùng bắt đầu tại byte 0 với kích thước `Long.MAX_VALUE`. `tryLock()` không có tham số cũng thử khóa độc quyền toàn bộ tệp.

| Thuộc tính | `lock()` | `tryLock()` |
|---|---|---|
| Khi vùng khóa đang được process khác giữ | Chờ cho đến khi lấy được hoặc bị gián đoạn/đóng channel | Trả về `null` để báo chưa lấy được |
| Khi lấy được khóa | Trả về `FileLock` hợp lệ | Trả về `FileLock` hợp lệ |
| Có tự retry theo deadline? | Không có tham số timeout | Không; caller tự xây dựng retry/deadline nếu cần |
| Phù hợp với | Công việc bắt buộc phải vào vùng tới hạn | Công việc có thể bỏ qua, trả busy hoặc thử lại theo chính sách |
| Kiểm soát độ trễ | Có thể chờ không giới hạn | Caller kiểm soát bằng cách không lặp hoặc đặt deadline |

`tryLock()` không phải một phiên bản “nhanh hơn” của `lock()` trong mọi trường hợp. Nó chỉ không chờ trên tranh chấp khóa ở mức hệ thống tệp; việc mở channel, truy cập provider hoặc thao tác I/O khác vẫn có thể phát sinh độ trễ hay lỗi.

## Kết quả của `tryLock()`: `FileLock`, `null` và ngoại lệ

Khi gọi `tryLock()`, cần phân biệt ba tình huống:

1. **Nhận được `FileLock`:** caller đang giữ khóa và phải release khi hoàn tất.
2. **Nhận `null`:** vùng khóa không khả dụng do một chương trình khác đang giữ khóa; caller có thể trả trạng thái bận hoặc thử lại sau.
3. **Nhận ngoại lệ:** có lỗi cấu hình hoặc I/O, ví dụ channel không có quyền phù hợp, provider không hỗ trợ hoặc vùng khóa chồng lấn với khóa đang được giữ trong cùng JVM.

Một ngoại lệ thường gặp là `OverlappingFileLockException`. Java quản lý các khóa chồng lấn trong cùng JVM; nếu một thread khác trong cùng JVM đã giữ khóa chồng lấn, lời gọi `tryLock()` không nhất thiết trả `null` mà có thể ném ngoại lệ này. Vì vậy, không được hiểu mọi trường hợp không lấy được khóa là `null`.

Ví dụ thử một lần:

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {

    FileLock lock = channel.tryLock();
    if (lock == null) {
        System.out.println("Tài nguyên đang bận");
        return;
    }

    try (lock) {
        updateProtectedData();
    }
}
```

Ví dụ chỉ thử một lần. Nếu `lock` là `null`, không có vùng tới hạn nào được chạy. Nếu lấy được khóa, `try (lock)` bảo đảm release khi thao tác kết thúc bình thường hoặc ném ngoại lệ.

Không nên bắt `OverlappingFileLockException` rồi trả `false` trong mọi trường hợp. Ngoại lệ này thường chỉ ra rằng thiết kế đang có nhiều luồng hoặc nhiều instance trong cùng JVM cùng yêu cầu vùng khóa chồng lấn mà chưa phối hợp bằng khóa trong tiến trình.

## Chờ khóa bằng `lock()`

Khi mọi yêu cầu cập nhật đều phải được xử lý và caller có thể chờ, dùng `lock()`:

```java
try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = lockChannel.lock()) {

    updateProtectedData();
}
```

Luồng sẽ chờ khi chương trình khác đang giữ vùng khóa. Sau khi lấy được khóa, đoạn code trong `try` thực hiện vùng tới hạn; khi thoát block, `FileLock` được đóng và khóa được nhả.

### Ưu điểm của cách chờ

- Caller không cần tự viết vòng lặp thử lại.
- Công việc bắt buộc phải chạy sẽ tiếp tục khi khóa được nhả.
- Code vùng tới hạn dễ đọc, ít nhánh xử lý `null`.
- Phù hợp với tác vụ nền hoặc lệnh quản trị có thể chờ.

### Rủi ro của cách chờ

- Không có timeout trực tiếp trong `FileChannel.lock()`; caller có thể chờ lâu nếu process giữ khóa bị treo hoặc không nhả.
- Nhiều tiến trình chờ cùng một khóa có thể tạo hàng đợi chờ dài.
- Hệ điều hành/provider không cam kết fairness theo thứ tự đến; một process có thể chờ lâu hơn process khác.
- Nếu caller đang giữ tài nguyên khác trong lúc chờ khóa, có thể tạo deadlock hoặc làm cạn pool thread.
- Thread bị interrupt trong lúc chờ có thể làm channel đóng và phát sinh `ClosedByInterruptException`; cần xử lý interruption theo đúng vòng đời tài nguyên.

Không giữ monitor, database connection, semaphore hoặc khóa khác trong thời gian chờ một `FileLock` nếu thứ tự lấy khóa không được thiết kế thống nhất. Nhiều loại khóa cần có thứ tự toàn cục để tránh deadlock.

## Không chờ bằng `tryLock()`

Nếu một công việc có thể bỏ qua khi tài nguyên bận, `tryLock()` giúp caller phản hồi ngay:

```java
try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {

    FileLock lock = lockChannel.tryLock();
    if (lock == null) {
        return false;
    }

    try (lock) {
        performMaintenance();
        return true;
    }
}
```

Ví dụ phù hợp với tác vụ bảo trì định kỳ: nếu một instance khác đang compact dữ liệu, instance hiện tại có thể bỏ qua lần chạy này và thử ở chu kỳ sau.

Không chờ cũng có chi phí. Nếu caller liên tục gọi `tryLock()` trong vòng lặp không nghỉ, nó tạo busy-wait, tiêu thụ CPU và gây thêm áp lực lên hệ thống. Khi cần thử lại, nên có khoảng nghỉ, backoff hoặc deadline.

## Khóa trong JVM vẫn cần thiết

`FileLock` không phải khóa thay thế cho `synchronized`, `ReentrantLock` hoặc các primitive trong `java.util.concurrent`. Java theo dõi các khóa file chồng lấn trong phạm vi JVM; hai thread trong cùng JVM không thể dựa vào việc `tryLock()` sẽ chờ nhau như một mutex thông thường.

Mẫu phối hợp phổ biến là:

1. Lấy khóa trong JVM để tuần tự hóa các thread cùng tiến trình.
2. Lấy `FileLock` để phối hợp với các process khác.
3. Thực hiện đọc–sửa–ghi trong vùng tới hạn.
4. Release `FileLock`.
5. Nhả khóa trong JVM.

Ví dụ:

```java
private static final ReentrantLock JVM_LOCK = new ReentrantLock();

static void updateWithBlockingLock(Path lockPath) throws IOException {
    JVM_LOCK.lock();
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock fileLock = channel.lock()) {

        updateProtectedData();
    } finally {
        JVM_LOCK.unlock();
    }
}
```

Ví dụ dùng một `ReentrantLock` chung cho tài nguyên. Nếu ứng dụng có nhiều tệp khóa, cần quản lý khóa JVM theo từng tài nguyên; không tạo một `ReentrantLock` riêng trong mỗi instance rồi nghĩ rằng chúng phối hợp được với nhau. Mọi đường code truy cập cùng tệp phải lấy cùng khóa JVM trước khi gọi `FileChannel.lock()` hoặc `tryLock()`.

Trong ứng dụng cần phản hồi khi thread bị interrupt, có thể dùng `lockInterruptibly()` thay cho `lock()` ở tầng JVM. Khi chờ `FileChannel.lock()`, cần xử lý `ClosedByInterruptException` và kiểm tra trạng thái channel vì thao tác interrupt có thể đóng channel.

## Thử khóa với deadline thay vì chờ vô hạn

`FileChannel` không cung cấp overload `lock(timeout, unit)`. Nếu muốn chờ tối đa một khoảng thời gian, caller có thể kết hợp `ReentrantLock.tryLock(timeout, unit)` cho JVM và vòng lặp `FileChannel.tryLock()` có deadline cho process khác.

Ví dụ dưới đây chờ tối đa thời gian được truyền vào. `localLock` phải là một khóa dùng chung cho mọi thread trong JVM cùng truy cập lock file đó.

```java
@FunctionalInterface
interface IoAction {
    void run() throws IOException;
}

static boolean withLockWithin(
        Path lockPath,
        ReentrantLock localLock,
        long timeout,
        TimeUnit unit,
        IoAction action) throws IOException, InterruptedException {

    if (timeout <= 0) {
        throw new IllegalArgumentException("timeout phải lớn hơn 0");
    }

    long timeoutNanos = unit.toNanos(timeout);
    long startedAt = System.nanoTime();
    if (!localLock.tryLock(timeoutNanos, TimeUnit.NANOSECONDS)) {
        return false;
    }

    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        while (true) {
            long remaining = timeoutNanos - (System.nanoTime() - startedAt);
            if (remaining <= 0) {
                return false;
            }

            FileLock lock;
            try {
                lock = channel.tryLock();
            } catch (OverlappingFileLockException e) {
                throw new IllegalStateException(
                    "Có FileLock chồng lấn trong cùng JVM; kiểm tra localLock", e);
            }

            if (lock != null) {
                try (lock) {
                    action.run();
                    return true;
                }
            }

            remaining = timeoutNanos - (System.nanoTime() - startedAt);
            if (remaining <= 0) {
                return false;
            }

            long pause = Math.min(
                remaining, TimeUnit.MILLISECONDS.toNanos(10));
            TimeUnit.NANOSECONDS.sleep(pause);
        }
    } finally {
        localLock.unlock();
    }
}
```

Nếu trả về `true`, action đã chạy trong vùng khóa. Nếu trả về `false`, caller không lấy được khóa trong thời hạn và action chưa chạy. `InterruptedException` được truyền ra để caller quyết định dừng, retry hoặc khôi phục trạng thái.

Ví dụ là mẫu minh họa. Timeout phải lớn hơn 0; thời gian chờ khóa JVM và mở channel đều được tính vào ngân sách deadline. Một lời gọi I/O hoặc việc thread được scheduler chạy lại có thể vượt deadline một chút, vì vậy đây là giới hạn chờ best-effort chứ không phải bảo đảm thời gian thực. Trong ứng dụng thực tế, cần xác thực `unit` và timeout, chọn khoảng nghỉ phù hợp. `System.nanoTime()` được dùng để đo thời gian trôi qua; không dùng `currentTimeMillis()` vì đồng hồ hệ thống có thể nhảy. `TimeUnit.toNanos()` có thể bão hòa ở giá trị rất lớn, vì vậy nên giới hạn timeout đầu vào.

Không dùng vòng lặp `tryLock()` không nghỉ. Một khoảng nghỉ ngắn giúp giảm busy-wait; backoff tăng dần có thể phù hợp khi nhiều process cùng tranh chấp. Jitter ngẫu nhiên có thể giảm hiện tượng các process thử lại đồng bộ cùng lúc.

## Chọn khóa độc quyền hay khóa chia sẻ

`FileChannel.lock(position, size, shared)` và `tryLock(position, size, shared)` cho phép yêu cầu:

- **Exclusive lock (`shared=false`):** chỉ một bên được giữ khóa vùng đó; phù hợp khi có ghi hoặc read–modify–write.
- **Shared lock (`shared=true`):** nhiều reader có thể cùng giữ khóa, miễn không có exclusive lock chồng lấn; phù hợp với workload chỉ đọc khi provider hỗ trợ.

Khóa chia sẻ yêu cầu channel có quyền đọc. Hệ thống tệp hoặc provider có thể không hỗ trợ shared lock và chuyển yêu cầu thành khóa độc quyền. Vì vậy, không nên dựa vào shared lock để đảm bảo nhiều reader luôn chạy song song trên mọi nền tảng.

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock(0, Long.MAX_VALUE, true)) {

    readConsistentSnapshot();
}
```

Nếu reader chỉ cần đọc một snapshot bất biến đã được công bố bằng atomic replace, có thể không cần shared file lock; lựa chọn phụ thuộc giao thức lưu trữ. Khóa chia sẻ chỉ hữu ích nếu mọi writer cũng tôn trọng exclusive lock trên cùng vùng.

## Khóa toàn bộ tệp hay khóa vùng byte?

Khóa mặc định của `lock()`/`tryLock()` áp dụng cho toàn bộ tệp. Nếu định dạng cho phép nhiều writer cập nhật các bản ghi độc lập, có thể khóa một vùng byte cụ thể:

```java
long position = recordIndex * RECORD_SIZE;
long size = RECORD_SIZE;

try (FileLock lock = channel.lock(position, size, false)) {
    updateRecordAt(position);
}
```

Khóa vùng chỉ an toàn nếu mọi process tính cùng offset, cùng kích thước và cùng quy tắc mapping bản ghi. Cần dùng phép nhân có kiểm tra tràn như `Math.multiplyExact()` trước khi tính offset. Các vùng chồng lấn có thể gây tranh chấp; vùng không chồng lấn vẫn có thể chia sẻ metadata hoặc chỉ mục chung cần khóa riêng.

Một số nền tảng hoặc hệ thống tệp có granularity khóa khác với kích thước logic ứng dụng. Không giả định khóa 20 byte luôn tương ứng chính xác với 20 byte được khóa vật lý trên mọi nền tảng. Hãy kiểm thử semantics của provider và giữ giao thức đơn giản nếu không thật sự cần khóa vùng.

## Dùng một tệp khóa riêng hay khóa trực tiếp tệp dữ liệu?

Có hai cách tổ chức thường gặp:

| Cách | Ưu điểm | Rủi ro và lưu ý |
|---|---|---|
| Khóa trực tiếp tệp dữ liệu | Ít tệp phụ; lock gắn với channel dữ liệu đang mở | Atomic replace có thể thay đối tượng phía sau tên; process khác có thể khóa file handle cũ trong khi process mới mở file mới |
| Dùng lock file riêng ổn định | Tách vòng đời khóa khỏi tệp dữ liệu; phù hợp với atomic replace | Phải giữ lock file ổn định, không xóa/thay thế khi có process đang dùng |

Với thiết kế ghi tệp tạm rồi atomic replace, một lock file riêng thường dễ quản lý hơn. Tất cả process phải mở đúng cùng lock file và lấy khóa trước khi đọc hoặc thay thế tên dữ liệu.

Không xóa lock file chỉ vì hiện tại không thấy process giữ khóa. Nếu process A đã mở file lock cũ, process B xóa tên đó rồi tạo file mới cùng tên, A và B có thể đang khóa hai đối tượng khác nhau. Tên giống nhau không có nghĩa là cùng đối tượng file. Hãy xem lock file là một phần ổn định của giao thức và chỉ thay đổi trong quy trình bảo trì có điều phối.

## `FileLock` có bảo đảm gì và không bảo đảm gì?

`FileLock` là khóa advisory trên nhiều hệ thống. Nó giúp các chương trình tuân thủ giao thức tránh truy cập đồng thời vùng dữ liệu, nhưng không tự chặn một chương trình khác mở và ghi tệp mà không lấy khóa.

Nó cũng không:

- Tự đồng bộ dữ liệu xuống thiết bị lưu trữ.
- Làm một chuỗi thao tác đọc, sửa, ghi trở thành transaction có rollback.
- Khóa tên đường dẫn trong thư mục khỏi bị rename, delete hoặc thay bằng symbolic link.
- Cung cấp fairness hoặc thứ tự chờ được đảm bảo.
- Đảm bảo hành vi giống nhau trên NFS, SMB, volume container và mọi provider tùy chỉnh.
- Thay thế `synchronized`/`ReentrantLock` cho các thread trong cùng JVM.

Nếu cần durability, vẫn phải dùng `FileChannel.force()` hoặc `FileDescriptor.sync()` theo chính sách. Nếu cần atomic replace, vẫn phải ghi tệp tạm và công bố bằng `ATOMIC_MOVE` khi hỗ trợ. Nếu cần ngăn writer không hợp tác, cần quyền hệ thống tệp và ranh giới dịch vụ phù hợp; advisory lock không đủ.

## Vòng đời `FileLock`

Một `FileLock` có hiệu lực cho đến khi được release, channel liên quan đóng hoặc process kết thúc. Nên dùng try-with-resources để không quên nhả khóa:

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    if (!lock.isValid()) {
        throw new IOException("FileLock không còn hợp lệ");
    }
    performCriticalSection();
}
```

`FileLock.release()` có thể được gọi rõ ràng, nhưng thường để try-with-resources xử lý. Đóng channel cũng release các lock do channel đó giữ. Không giữ `FileLock` lâu hơn vùng tới hạn vì nó có thể làm các process khác chờ không cần thiết.

Một process chết thường khiến hệ điều hành giải phóng khóa, nhưng ứng dụng không nên dựa vào điều này để tự khôi phục dữ liệu. Process có thể chết sau khi ghi một phần frame; lock được nhả không làm nội dung trở nên hợp lệ. Khi lấy được khóa sau crash, reader/writer vẫn phải kiểm tra journal, checksum và tail chưa hoàn chỉnh trước khi tiếp tục.

## Thứ tự lấy nhiều khóa và tránh deadlock

Nếu một thao tác cần khóa nhiều tệp, hai process có thể deadlock:

```text
Process A: giữ lock-X, chờ lock-Y
Process B: giữ lock-Y, chờ lock-X
```

Một quy tắc phổ biến là lấy khóa theo thứ tự toàn cục, ví dụ sắp xếp ID tài nguyên theo thứ tự từ điển rồi lấy lần lượt. Tất cả process phải dùng cùng quy tắc. Nếu không lấy được khóa tiếp theo trong deadline, release các khóa đã lấy theo thứ tự ngược rồi retry toàn bộ thao tác.

Không giữ khóa file trong lúc gọi network, chờ user input hoặc thực hiện tác vụ dài không liên quan. Thời gian giữ khóa càng dài, độ trễ của process khác càng cao và nguy cơ deadlock càng lớn.

## Khi nào nên chờ, khi nào nên thử không chờ?

| Tình huống | Cách phù hợp | Lý do |
|---|---|---|
| Ghi giao dịch phải thực hiện đúng một lần theo thứ tự | `lock()` hoặc chờ có deadline | Không thể bỏ qua chỉ vì tài nguyên bận |
| Job bảo trì có thể chạy ở lần tiếp theo | `tryLock()` | Nếu process khác đang làm, bỏ qua lần chạy hiện tại |
| Endpoint cần phản hồi nhanh khi dữ liệu đang bận | `tryLock()` hoặc thử trong deadline ngắn | Có thể trả trạng thái busy/retryable |
| Worker nền có thể chờ lâu | `lock()` | Đơn giản, không cần tự polling |
| Hệ thống cần giới hạn latency | `tryLock()` với deadline/backoff | Caller kiểm soát thời gian chờ |
| Reader có thể đọc snapshot bất biến | Có thể không cần lock hoặc dùng shared lock | Không phải mọi lần đọc đều cần khóa độc quyền |
| Cập nhật nhiều bản ghi trong một tệp | Exclusive lock theo tệp hoặc vùng | Cần bảo vệ toàn bộ read–modify–write |

Một lựa chọn thực tế là dùng ba chính sách: chờ không giới hạn cho tác vụ quản trị có thể treo; thử một lần cho job có thể bỏ qua; thử trong deadline cho request tương tác. Đừng chọn chỉ theo tên API; hãy dựa trên hợp đồng caller và mức độ quan trọng của công việc.

## Kiểm thử và quan sát tranh chấp

Kiểm thử khóa cần chạy nhiều tiến trình thật, không chỉ nhiều thread trong một JVM. Các ca kiểm thử hữu ích:

1. Process A giữ exclusive lock; process B gọi `lock()` và chỉ tiếp tục sau khi A release.
2. Process A giữ lock; process B gọi `tryLock()` và nhận `null` mà không chờ đến khi A release.
3. Hai thread cùng JVM lấy vùng khóa chồng lấn; xác minh khóa JVM phối hợp hoặc `OverlappingFileLockException` được xử lý rõ.
4. Process bị kill khi đang giữ lock; process khác có thể lấy khóa sau khi hệ điều hành giải phóng, rồi chạy recovery dữ liệu.
5. Thread chờ lock bị interrupt; xác minh channel và trạng thái interrupt được xử lý đúng.
6. Lock file bị xóa/thay thế trong môi trường thử; xác minh quy trình quản trị ngăn hai nhóm process khóa hai đối tượng khác nhau.
7. Nhiều process cập nhật bộ đếm; tổng kết quả phải bằng tổng số lần cập nhật.
8. Thử trên FileStore thực tế, bao gồm hệ thống tệp mạng nếu môi trường triển khai dùng loại đó.
9. Giữ khóa lâu hơn timeout; xác minh caller trả busy/timeout và không chạy action.
10. Lấy nhiều lock theo thứ tự khác nhau; xác minh quy tắc toàn cục tránh deadlock.

Nên ghi log thời điểm bắt đầu chờ, thời điểm lấy khóa, thời điểm release, thời gian giữ khóa và số lần timeout. Không ghi log mỗi vòng polling với tần suất cao; tổng hợp số liệu để tránh chính hoạt động logging làm tăng tranh chấp.

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `tryLock()` nhưng không kiểm tra `null` | Chạy vùng tới hạn dù chưa có khóa | Chỉ chạy action khi nhận `FileLock` hợp lệ |
| Cho rằng `tryLock()` luôn trả `null` khi bận | Có thể bỏ sót `OverlappingFileLockException` trong cùng JVM | Thêm khóa JVM và xử lý ngoại lệ đúng nghĩa |
| Chờ `lock()` mà không có chính sách timeout | Request có thể chờ quá lâu | Dùng `tryLock()` với deadline nếu latency cần giới hạn |
| Polling `tryLock()` liên tục không nghỉ | Busy-wait, tăng CPU và contention | Dùng backoff, sleep hoặc scheduler |
| Chỉ dùng `FileLock` cho nhiều thread trong JVM | Không có mutex/fairness phù hợp; có thể gặp overlap exception | Dùng `ReentrantLock` hoặc single writer |
| Xóa lock file sau mỗi lần dùng | Process có thể khóa các đối tượng khác nhau cùng tên | Giữ lock file ổn định |
| Nghĩ giữ lock là dữ liệu đã durable | Mất điện vẫn có thể làm mất byte chưa force | Kết hợp `force()` và giao thức commit |
| Chỉ khóa thao tác write, không khóa read–modify–write | Lost update vẫn xảy ra | Khóa toàn bộ vùng tới hạn |
| Cho process khác không lấy khóa vẫn ghi | Advisory lock không ngăn được writer đó | Mọi writer phải tuân thủ hoặc giới hạn quyền truy cập |

## Quy trình chọn cách lấy khóa

Trước khi triển khai, hãy trả lời:

1. **Công việc có thể bỏ qua khi bận không?** Nếu có, thử `tryLock()`; nếu không, dùng chờ hoặc deadline.
2. **Caller chấp nhận chờ bao lâu?** `lock()` không có timeout; dùng vòng lặp `tryLock()` nếu cần deadline.
3. **Có nhiều thread trong cùng JVM không?** Dùng một `ReentrantLock` dùng chung cho tài nguyên trước khi lấy `FileLock`.
4. **Có nhiều process không?** Mọi process phải mở cùng lock file ổn định và dùng cùng vùng khóa.
5. **Khóa toàn bộ file hay một vùng?** Chỉ dùng region lock khi offset và mapping đã được chuẩn hóa.
6. **Khóa shared có được hỗ trợ không?** Kiểm tra provider và không giả định luôn có concurrency cho reader.
7. **Điều gì xảy ra khi interrupt hoặc timeout?** Xác định action đã bắt đầu chưa và release mọi khóa đã lấy.
8. **Dữ liệu có cần durable không?** Kết hợp lock với force/journal; khóa không thay thế đồng bộ.
9. **Lock file có ổn định không?** Không xóa hoặc thay thế khi process có thể đang giữ handle.
10. **Đã kiểm thử nhiều process trên hệ thống tệp đích chưa?** Xác minh wait, try, crash, overlap và fairness thực tế.

## Kết luận

`FileChannel.lock()` chờ lấy vùng khóa, phù hợp khi công việc bắt buộc phải thực hiện; `tryLock()` thử ngay và trả `null` khi process khác đang giữ vùng khóa, phù hợp khi caller có thể bỏ qua hoặc tự đặt deadline. Trong cùng JVM, khóa chồng lấn có thể ném `OverlappingFileLockException`, vì vậy cần phối hợp thêm bằng `ReentrantLock` hoặc single writer. Hãy giữ lock file ổn định, dùng cùng vùng khóa giữa mọi process, release bằng try-with-resources và chỉ giữ khóa trong thời gian cần thiết. File lock là cơ chế phối hợp truy cập, không thay thế atomic write, durability, quyền hệ thống tệp hoặc quy trình phục hồi sau crash.
