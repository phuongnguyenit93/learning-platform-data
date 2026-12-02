# Arena confined, shared và quyền truy cập từ các luồng

`Arena` trong Foreign Function & Memory API (FFM API) quản lý vòng đời của native memory mà `MemorySegment` đại diện. Ngoài thời điểm giải phóng bộ nhớ, Arena còn quyết định thread nào được phép truy cập các segment đã cấp phát. Hai loại cần phân biệt rõ là `Arena.ofConfined()` và `Arena.ofShared()`:

- **Confined arena** gắn với một owner thread. Chỉ thread tạo arena được cấp phát, truy cập segment và đóng arena đó.
- **Shared arena** không có owner thread. Các thread có thể truy cập segment; bất kỳ thread nào cũng có thể đóng arena.

Lựa chọn đúng loại Arena giúp phát hiện lỗi truy cập sai thread và lỗi dùng bộ nhớ sau khi giải phóng. Tuy nhiên, shared arena chỉ cho phép truy cập từ nhiều thread; nó không tự đồng bộ dữ liệu hoặc ngăn data race.

## Trạng thái API và phiên bản

FFM API được phát triển qua các bản preview trước khi trở thành API chính thức:

| Phiên bản Java | JEP | Trạng thái |
|---|---|---|
| Java 14 | JEP 370 | Foreign-Memory Access API, incubator lần đầu |
| Java 15 | JEP 383 | Foreign-Memory Access API, incubator lần thứ hai |
| Java 16 | JEP 393 | Foreign-Memory Access API, incubator lần thứ ba |
| Java 17 | JEP 412 | Foreign Function & Memory API, incubator lần thứ tư |
| Java 18 | JEP 419 | Incubator lần thứ năm |
| Java 19 | JEP 424 | Preview lần đầu |
| Java 20 | JEP 434 | Preview lần thứ hai |
| Java 21 | JEP 442 | Preview lần thứ ba |
| Java 22 | JEP 454 | Chính thức, không còn preview |

JEP 389 đã giới thiệu Foreign Linker API trong Java 16 như một nhánh incubator bổ trợ cho khả năng gọi native function; nó được hợp nhất vào hướng FFM API ở các phiên bản tiếp theo. Bảng trên theo dõi dòng phát triển Foreign-Memory Access/Foreign Function & Memory API.

Tại Java 23 và các JDK hiện đại sau đó, `Arena`, `MemorySegment`, `MemoryLayout` và các thành phần FFM API thuộc package `java.lang.foreign` trong module `java.base`. Ví dụ trong bài dùng API ổn định từ Java 22 trở lên; không cần `--enable-preview` hoặc `--add-modules`.

## Arena và MemorySegment phối hợp như thế nào?

`MemorySegment` đại diện cho một vùng nhớ liên tục. Vùng nhớ có thể nằm trong Java heap (*heap segment*) hoặc ngoài Java heap (*native segment*). Arena thường được dùng để cấp phát và quản lý vòng đời của native segment.

Mỗi segment có ba giới hạn quan trọng:

1. **Spatial bounds:** địa chỉ và kích thước segment giới hạn vùng byte mà chương trình được phép đọc hoặc ghi.
2. **Temporal bounds:** segment chỉ truy cập được khi scope gắn với nó còn sống (*alive*). Đóng Arena sẽ vô hiệu hóa tất cả segment thuộc scope đó.
3. **Thread-confinement checks:** native segment chỉ được truy cập từ thread phù hợp với loại Arena đã cấp phát nó.

Tất cả segment do cùng một Arena cấp phát dùng chung scope của Arena đó. Vì vậy, đóng Arena sẽ làm mất hiệu lực toàn bộ segment liên quan, kể cả các slice được tạo từ segment ban đầu.

```text
Arena
  |
  +-- scope (lifetime)
        |
        +-- MemorySegment A
        |      +-- slice A1
        |      +-- slice A2
        |
        +-- MemorySegment B

arena.close()
  -> scope không còn alive
  -> A, A1, A2 và B đều không thể truy cập
  -> vùng native memory được giải phóng
```

## So sánh các loại Arena

FFM API có bốn cách tạo hoặc lấy Arena:

| Loại | Cách tạo | Quyền truy cập | Vòng đời | Đóng thủ công |
|---|---|---|---|---|
| Confined | `Arena.ofConfined()` | Chỉ owner thread | Có giới hạn, do ứng dụng quản lý | Có, chỉ owner thread |
| Shared | `Arena.ofShared()` | Mọi thread | Có giới hạn, do ứng dụng quản lý | Có, mọi thread |
| Automatic | `Arena.ofAuto()` | Mọi thread | GC quản lý; thời điểm giải phóng không xác định | Không, `close()` ném `UnsupportedOperationException` |
| Global | `Arena.global()` | Mọi thread | Không giới hạn; vùng nhớ không được giải phóng trong vòng đời tiến trình | Không, `close()` ném `UnsupportedOperationException` |

`ofConfined()` và `ofShared()` phù hợp khi cần kiểm soát thời điểm giải phóng. `ofAuto()` và `global()` là các lựa chọn đặc biệt; chúng không thay thế quản lý vòng đời xác định của hai loại Arena có thể đóng.

## Confined Arena: một owner thread quản lý toàn bộ vòng đời

Khi gọi `Arena.ofConfined()`, thread đang gọi trở thành owner. Chỉ thread đó được:

- Cấp phát segment từ Arena.
- Đọc hoặc ghi native segment được Arena cấp phát.
- Đóng Arena bằng `close()`.

Nếu thread khác truy cập segment, gọi `allocate()` hoặc gọi `close()` trên confined arena, API ném `WrongThreadException`. Quy tắc này giúp phát hiện sớm việc một vùng native memory bị sử dụng ngoài thread sở hữu.

### Ví dụ: cấp phát và truy cập trên cùng thread

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class ConfinedArenaDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);

            segment.set(ValueLayout.JAVA_INT, 0, 42);
            int value = segment.get(ValueLayout.JAVA_INT, 0);

            System.out.println(value);
        }
        // close() được gọi tự động trên owner thread.
    }
}
```

Kết quả:

```text
42
```

`try-with-resources` gọi `arena.close()` khi rời khối `try`. Scope hết hiệu lực và native memory được giải phóng ngay tại ranh giới này. Đây là cách quản lý phù hợp cho buffer tạm thời chỉ được sử dụng trong một thao tác đồng bộ.

### Không chuyển confined segment sang thread khác

```java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);

    executor.submit(() ->
            segment.get(ValueLayout.JAVA_INT, 0)
    ).get(); // Sai: tác vụ chạy trên thread khác owner
}
```

`Future.get()` có thể bọc `WrongThreadException` trong `ExecutionException`, vì thao tác đọc diễn ra trên worker thread. Việc truyền tham chiếu `MemorySegment` sang thread khác không chuyển quyền sở hữu Arena.

Nếu công việc phải chạy trên executor, hãy tạo confined arena ngay bên trong tác vụ để worker thread tự trở thành owner:

```java
executor.submit(() -> {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment segment = arena.allocate(ValueLayout.JAVA_INT);
        segment.set(ValueLayout.JAVA_INT, 0, 42);
        return segment.get(ValueLayout.JAVA_INT, 0);
    }
});
```

Trong ví dụ này, allocation, access và close đều diễn ra trên cùng worker thread. Chỉ kết quả Java thông thường được trả về cho thread gọi.

## Shared Arena: cho phép nhiều thread truy cập

`Arena.ofShared()` không gắn với owner thread. Segment được cấp phát từ shared arena có thể được đọc hoặc ghi bởi nhiều thread; bất kỳ thread nào cũng có thể gọi `close()`.

Điều này phù hợp khi cần:

- Chia sẻ một vùng native memory giữa các worker.
- Chia segment thành các slice không chồng lấn để xử lý song song.
- Chuyển buffer cho một tác vụ chạy trên executor hoặc cho nhiều thread phối hợp.
- Giữ vòng đời có giới hạn và chủ động giải phóng sau khi tất cả công việc kết thúc.

### Ví dụ: worker ghi, owner đọc kết quả

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SharedArenaDemo {
    public static void main(String[] args) throws Exception {
        try (Arena arena = Arena.ofShared();
             ExecutorService workers = Executors.newFixedThreadPool(2)) {

            MemorySegment segment = arena.allocate(
                    ValueLayout.JAVA_INT.byteSize(),
                    ValueLayout.JAVA_INT.byteAlignment()
            );

            Future<?> writeTask = workers.submit(() ->
                    segment.set(ValueLayout.JAVA_INT, 0, 2026)
            );

            writeTask.get();

            int value = segment.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value);
        }
    }
}
```

Kết quả:

```text
2026
```

`ExecutorService` được khai báo sau Arena nên được đóng trước khi Arena đóng. `Future.get()` đợi tác vụ ghi hoàn tất; sau đó thread chính đọc giá trị. Khi rời khối `try`, executor kết thúc trước, rồi Arena giải phóng native memory.

### Chia segment thành các vùng độc lập

Nếu nhiều thread cần xử lý cùng một buffer, có thể chia thành các slice không chồng lấn:

```java
try (Arena arena = Arena.ofShared()) {
    MemorySegment all = arena.allocate(1024, 8);

    MemorySegment firstHalf = all.asSlice(0, 512);
    MemorySegment secondHalf = all.asSlice(512, 512);

    // Worker A chỉ làm việc với firstHalf.
    // Worker B chỉ làm việc với secondHalf.
    // Chờ cả hai worker hoàn tất rồi mới đóng arena.
}
```

Mỗi slice có spatial bounds riêng nhưng kế thừa temporal bounds và quyền truy cập thread từ segment gốc. Hai vùng không chồng lấn giúp tránh tranh chấp dữ liệu nếu worker chỉ truy cập đúng slice của mình.

## Shared không đồng nghĩa với tự động thread-safe về dữ liệu

Shared arena cho phép nhiều thread truy cập cùng một segment. Nó không tự thêm lock, không tự biến `get()`/`set()` thành thao tác atomic và không ngăn hai thread ghi đè dữ liệu của nhau.

Ví dụ, nếu hai thread cùng thực hiện:

```java
int value = segment.get(ValueLayout.JAVA_INT, 0);
segment.set(ValueLayout.JAVA_INT, 0, value + 1);
```

đây là chuỗi đọc–sửa–ghi. Hai thread có thể cùng đọc một giá trị rồi ghi cùng kết quả, khiến một lần tăng bị mất. Shared arena không giải quyết race condition này.

Hãy chọn một chiến lược đồng bộ phù hợp:

- Dùng `Lock` hoặc `synchronized` khi nhiều thao tác cần được thực hiện như một vùng tới hạn.
- Dùng `VarHandle` với access mode atomic/volatile phù hợp khi layout, alignment và kiểu dữ liệu hỗ trợ.
- Chia segment thành các slice không chồng lấn để mỗi worker sở hữu vùng dữ liệu riêng.
- Thiết kế một thread ghi và các thread còn lại chỉ đọc sau khi có cơ chế công bố kết quả rõ ràng.

Nếu nhiều thread cùng truy cập một native library, cần tuân thủ thêm quy tắc đồng bộ của thư viện đó. Quyền truy cập được Arena cho phép không chứng minh rằng hàm native an toàn khi gọi đồng thời.

## Đóng Shared Arena và phối hợp với worker

Bất kỳ thread nào cũng có thể gọi `close()` trên shared arena. Khi `close()` hoàn tất bình thường:

1. Scope của Arena không còn alive.
2. Tất cả segment được cấp phát từ Arena mất hiệu lực.
3. Vùng native memory tương ứng được giải phóng.

Không được đóng Arena trong khi worker hoặc native call vẫn cần dùng segment. Hãy dừng nhận công việc mới, đợi các Future/task/native call hoàn tất, rồi mới đóng Arena. Javadoc quy định `close()` có thể ném `IllegalStateException` nếu Arena đã đóng hoặc nếu segment liên quan đang được truy cập đồng thời, ví dụ qua restricted downcall method handle.

`close()` không phải thao tác idempotent: gọi lần thứ hai trên Arena đã đóng sẽ ném `IllegalStateException`. Vì vậy, hãy giao một nơi rõ ràng chịu trách nhiệm đóng Arena và tránh nhiều thread cùng đóng theo các nhánh xử lý độc lập.

Ví dụ về thứ tự vòng đời nên giữ:

```text
1. Tạo shared arena
2. Cấp phát segment
3. Gửi segment cho worker
4. Ngừng gửi tác vụ mới
5. Chờ worker và native operation hoàn tất
6. Đóng shared arena
7. Không dùng lại segment hoặc slice đã cấp phát
```

## Phân biệt quyền truy cập native segment và heap segment

Quy tắc confined/shared áp dụng cho native segment được cấp phát từ Arena tương ứng. Heap segment tạo từ mảng Java có thể truy cập từ mọi thread:

```java
int[] values = {10, 20, 30};
MemorySegment heapSegment = MemorySegment.ofArray(values);
```

`heapSegment` được backing bởi vùng nhớ trong Java heap và không bị giới hạn bởi owner thread của một confined arena. Tuy nhiên, việc nhiều thread cùng đọc/ghi mảng vẫn phải tuân thủ quy tắc đồng bộ dữ liệu thông thường của Java. Thread-accessible không có nghĩa là race-free.

| Segment | Quyền truy cập từ thread | Ai quản lý vòng đời? |
|---|---|---|
| Native segment từ confined arena | Chỉ owner thread | Owner gọi `close()` |
| Native segment từ shared arena | Mọi thread | Bất kỳ thread nào gọi `close()` |
| Native segment từ automatic arena | Mọi thread | GC quản lý |
| Native segment từ global arena | Mọi thread | Không giải phóng trong vòng đời tiến trình |
| Heap segment từ `MemorySegment.ofArray()` | Mọi thread | Java heap/GC quản lý mảng gốc |

## Khi nào chọn Confined và khi nào chọn Shared?

| Tình huống | Lựa chọn | Lý do |
|---|---|---|
| Một phương thức cấp phát buffer, gọi native function rồi đọc kết quả | `Arena.ofConfined()` | Một thread kiểm soát toàn bộ vòng đời, giải phóng xác định |
| Mỗi tác vụ executor tự cấp phát và dùng native memory | Confined arena tạo bên trong tác vụ | Worker sở hữu và đóng memory của chính nó |
| Nhiều worker cần đọc/ghi cùng native buffer | `Arena.ofShared()` | Cho phép truy cập từ nhiều thread; cần đồng bộ dữ liệu riêng |
| Nhiều worker xử lý các vùng khác nhau của một buffer | Shared arena + slices | Chia quyền sở hữu vùng dữ liệu để giảm race |
| Muốn để GC quyết định thời điểm thu hồi native memory | `Arena.ofAuto()` | Truy cập đa thread nhưng không có thời điểm close xác định |
| Cần vùng nhớ tồn tại suốt tiến trình | `Arena.global()` | Không thể close; phải cân nhắc nguy cơ giữ bộ nhớ quá lâu |

Ưu tiên confined arena khi công việc có thể hoàn tất trên một thread. Dùng shared arena khi thật sự cần chuyển segment qua nhiều thread và đã xác định được cách phối hợp truy cập cũng như thời điểm đóng.

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Truy cập confined segment từ worker khác | `WrongThreadException` | Tạo arena bên trong worker hoặc dùng shared arena |
| Đóng confined arena từ thread khác | `WrongThreadException` | Owner thread phải đóng |
| Dùng segment sau khi Arena đã đóng | `IllegalStateException` | Không để segment thoát khỏi vòng đời Arena; đóng sau khi mọi consumer hoàn tất |
| Cho rằng shared arena tự đồng bộ dữ liệu | Data race, lost update hoặc dữ liệu không nhất quán | Dùng lock, VarHandle atomic, hoặc slice không chồng lấn |
| Đóng shared arena khi worker còn dùng segment | Worker có thể gặp lỗi truy cập; `close()` có thể thất bại khi có truy cập đồng thời | Dừng và chờ worker/native operation trước khi close |
| Gọi `close()` hai lần | `IllegalStateException` | Quản lý một điểm đóng duy nhất |
| Dùng global arena cho buffer tạm | Native memory không được giải phóng trong vòng đời tiến trình | Dùng confined/shared với try-with-resources |
| Xem `ofAuto()` như Arena có close xác định | `close()` ném `UnsupportedOperationException`; thời điểm thu hồi phụ thuộc GC | Chỉ dùng khi chấp nhận vòng đời do GC quản lý |

## Biên dịch và chạy

FFM API là API chính thức từ Java 22. Ví dụ dùng `Arena`, `MemorySegment` và `ValueLayout` có thể biên dịch trên Java 22 trở lên mà không cần bật preview:

```bash
javac --release 22 ArenaThreadDemo.java
java ArenaThreadDemo
```

Không cần `--enable-preview` hoặc `--add-modules` vì FFM API nằm trong `java.base`. Nếu chương trình gọi restricted native-access operations, cần xem thêm yêu cầu native access của JDK đang dùng; yêu cầu đó độc lập với việc chọn confined hay shared arena.

## Tài liệu tham khảo

- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — hoàn tất FFM API trong Java 22.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — confined/shared/automatic/global arena, owner thread, scope, allocation và close.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — heap/native segment, spatial/temporal bounds, thread confinement, slicing và access operations.
- [Java SE 27 Guide: Memory Segments and Arenas](https://docs.oracle.com/en/java/javase/27/core/memory-segments-and-arenas.html) — vòng đời native memory, các loại Arena và quản lý bằng try-with-resources.
- [Java SE 27 Guide: Slicing Memory Segments](https://docs.oracle.com/en/java/javase/27/core/slicing-memory-segments.html) — chia segment và xử lý song song trên các vùng không chồng lấn.
