# Đóng tài nguyên của nguồn dữ liệu được bọc bằng bộ duyệt

## 1. Vấn đề: bộ duyệt che đi nguồn nhưng không làm nguồn tự đóng

Trong module **DATA_PROCESSING**, pipeline thường đọc dữ liệu từ Java Collections, tệp, truy vấn JDBC hoặc một nguồn sự kiện, sau đó chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections và Stream API. Để giữ code xử lý độc lập nguồn, lập trình viên thường bọc một reader, JDBC cursor hoặc API lấy trang vào `Iterator<T>`, `Iterable<T>`, `Spliterator<T>` hay `Stream<T>`.

Việc bọc đó giúp gọi `hasNext()`, `next()` hoặc `forEach` thuận tiện, nhưng **không tự chuyển nghĩa vụ đóng tài nguyên** từ nguồn sang nơi tiêu thụ. Một `Iterator` dùng `BufferedReader` có thể giữ file descriptor; một bộ duyệt JDBC có thể giữ `ResultSet`, `Statement`, `Connection`, transaction và connection-pool slot; một bộ duyệt trang HTTP có thể giữ response body, socket hoặc request đang chạy.

Một vòng lặp có thể kết thúc vì đọc hết, `break`, exception, timeout hoặc cancellation. Nếu không có chính sách vòng đời rõ, tài nguyên có thể còn mở dù không còn ai gọi `next()`.

**Nguyên tắc trung tâm:** Tách biệt *giao diện duyệt phần tử* và *giao diện sở hữu tài nguyên*. `Iterator` chỉ nói cách lấy phần tử; người thiết kế phải quy định ai mở, ai đóng, đóng khi nào, và lỗi đóng được báo như thế nào.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao `Iterator` và `Iterable` không có phương thức `close()` mặc định.
2. Phân biệt bộ duyệt trên collection thuần với bộ duyệt nắm tệp, socket, JDBC cursor hoặc session.
3. Thiết kế hợp đồng **ownership** với `AutoCloseable`/`Closeable` và `try-with-resources`.
4. Viết adapter `CloseableIterator<T>` cho `BufferedReader`, xử lý lazy read, EOF, early exit và exception.
5. Dùng `DirectoryStream`, `Files.lines`, `Files.walk`, `Scanner` đúng vòng đời.
6. Chuyển iterator có tài nguyên thành Java `Stream` với `onClose`, không mặc định terminal operation sẽ đóng.
7. Quản lý ownership của `Connection`, `PreparedStatement`, `ResultSet` khi bọc JDBC.
8. Xử lý cancellation, interrupt, close idempotent, suppressed exceptions và failure trước/sau khi mở.
9. Đo kiểm resource leaks, backpressure, retry/checkpoint trong batch, streaming và hệ xử lý phân tán.

### 1.2. Hai ví dụ nhìn giống nhau nhưng hợp đồng khác nhau

~~~java
// Không tự sở hữu file/socket: chỉ duyệt bộ nhớ.
java.util.Iterator<String> a =
    java.util.List.of("e1", "e2").iterator();

// Files.lines tạo Stream có tài nguyên I/O cần close.
try (java.util.stream.Stream<String> lines =
        java.nio.file.Files.lines(path)) {
    lines.forEach(System.out::println);
}
~~~

Đoạn thứ hai giả định `path` tồn tại. `List.iterator()` không có một file handle do nó tạo ra để đóng. Ngược lại, `Files.lines(path)` trả `Stream<String>` cần đóng để giải phóng nguồn tệp. Cùng thao tác “duyệt từng dòng” nhưng nghĩa vụ quản lý tài nguyên khác nhau.

## 2. Các giao diện Java khác nhau về vòng đời

| Giao diện hoặc loại | Cung cấp | Có hợp đồng `close()`? | Khi nào hữu ích? |
| --- | --- | --- | --- |
| `Iterator<T>` | `hasNext()`, `next()`, `remove()` tùy chọn | **Không** | Duyệt phần tử một chiều |
| `Iterable<T>` | `iterator()`, dùng enhanced for | **Không** | Tạo bộ duyệt để for-each |
| `Spliterator<T>` | `tryAdvance`, `trySplit`, characteristics | **Không** | Stream traversal/partition |
| `AutoCloseable` | `close()` có thể ném `Exception` | **Có** | Chủ sở hữu tài nguyên trong try-with-resources |
| `Closeable` | `close()` ném `IOException` | **Có** | Các nguồn I/O |
| `BaseStream<T,S>` | Stream operations, `onClose` | **Có** (kế thừa AutoCloseable) | Stream có thể đóng, đặc biệt I/O-backed |
| `DirectoryStream<Path>` | `Iterable<Path>`, `Closeable` | **Có** | Duyệt thư mục có open directory handle |
| `Scanner` | `Iterator<String>`, `Closeable` | **Có** | Tokenize từ nguồn có thể cần đóng |
| `ResultSet` | `next()`, getters, `close()` | **Có** | JDBC cursor, thường gắn Statement/Connection |

**Không nên suy rằng mọi `Iterable` cũng là `AutoCloseable`**. Ngay cả khi một object implement cả hai, enhanced for chỉ gọi `iterator()`, `hasNext()`, `next()`; cú pháp `for (T x : obj)` **không tự gọi `obj.close()`** sau vòng lặp.

### 2.1. Enhanced for và early break

~~~java
for (String row : closeableSource) {
    if (row.startsWith("STOP")) {
        break;
    }
}
~~~

Đoạn trên là mã minh họa với `closeableSource` là một đối tượng `Iterable<String>`. Dù nó cũng implements `AutoCloseable`, `break` không tạo lệnh close. Cần scope bên ngoài:

~~~java
try (CloseableIterable<String> source = openSource()) {
    for (String row : source) {
        if (row.startsWith("STOP")) break;
    }
}
~~~

`CloseableIterable` và `openSource()` ở đây chỉ là hợp đồng minh họa; phần triển khai cụ thể phải quy định **một hay nhiều iterator**, shared reader và quyền đóng. Không tạo nhiều iterators song song cùng đọc một cursor nếu thư viện không hỗ trợ.

### 2.2. Resource ownership không thể suy chỉ từ kiểu trả về

Một `Iterator<Row>` có thể đọc một `ArrayList`, một file còn mở hoặc một JDBC cursor. Chỉ riêng kiểu này không cho caller biết phải đóng gì. API nên chọn một trong các hợp đồng rõ:

- **Owner-returned:** factory trả `CloseableIterator<T>`; **caller bắt buộc** dùng `try-with-resources`.
- **Callback-scoped:** `withRows(source, consumer)` mở, gọi callback rồi tự đóng, kể cả callback ném lỗi.
- **Stream-returned:** factory trả `Stream<T>` có `onClose` được nối với nguồn; caller phải đóng Stream.
- **Materialized:** factory đọc toàn bộ dữ liệu, đóng nguồn trước khi trả một `List<T>`; chỉ phù hợp nguồn hữu hạn/budget cho phép.

Các hợp đồng trên khác nhau về lazy/eager, memory, cancellation và thứ tự mở/đóng. Đừng đặt tên `getRows()` mơ hồ khi method thật ra trả một cursor đang giữ transaction.

## 3. Phân loại nguồn trước khi quyết định ai đóng

| Nguồn | Resource được giữ | Khi nào đóng? | Lỗi phổ biến |
| --- | --- | --- | --- |
| `List.iterator()` | Không có external handle do iterator tạo | Không cần close iterator | “Close” danh sách không có nghĩa gì |
| `BufferedReader` bọc trong Iterator | File descriptor, decoder, buffer | Khi consumer kết thúc/bị hủy/lỗi | Chỉ đọc tới `break`, quên close |
| `Files.lines` | Reader/file descriptor | Đóng `Stream` trong TWR | Gọi terminal op mà không close |
| `Files.walk/list/find` | Open directory handles theo traversal | Đóng `Stream<Path>` | Tạo stream, gọi `limit`, bỏ stream |
| `DirectoryStream` | Directory handle | Đóng object trong TWR | Enhanced for không tự đóng |
| `Scanner` | Scanner + nguồn có thể được đóng kèm | Theo ownership scanner/source | Đóng scanner làm đóng `System.in` ngoài ý muốn |
| JDBC `ResultSet` | Server/client cursor | Trước khi đóng `Statement` và `Connection` | Trả Iterator nhưng bỏ connection |
| HTTP pagination wrapper | Response body, request, session | Đóng theo API client/provider | Hủy Future nhưng socket vẫn mở |
| Broker consumer wrapper | Consumer/session/subscription, offsets | Theo task/partition ownership | Đóng consumer khi callback còn dùng hoặc commit offset sớm |
| In-memory cached snapshot | Chỉ objects đã materialize | Release references theo lifetime | Cố close shared resource không thuộc scope |

### 3.1. `Scanner(System.in)` là một ví dụ ownership đặc biệt

`Scanner.close()` sẽ đóng nguồn underlying nếu nguồn implement `Closeable`. Trong một ứng dụng console, `System.in` thường là shared input thuộc ứng dụng, nên một method nhỏ tự tạo scanner rồi đóng có thể khiến thành phần khác không thể đọc bàn phím. Với shared resource, người gọi/chủ ứng dụng quyết định lifetime hoặc dùng wrapper không sở hữu underlying stream.

### 3.2. “Không cần close” không có nghĩa “không cần quản lý memory”

Một iterator trên `ArrayList` không giữ file descriptor, nhưng List có thể chứa hàng triệu records. Khi hoàn tất, bỏ references hoặc giảm cache là quyết định về **memory lifecycle**, không phải API `close()`. Nên phân biệt resource leak (FD/connection/thread) và memory retention (còn tham chiếu vào rows).

## 4. Hợp đồng ownership: borrowed, owned và transferred

Một tài nguyên được **owned** khi component có trách nhiệm cuối cùng đóng nó. Một tài nguyên **borrowed** khi component được phép dùng nhưng không được tự ý đóng. Quy tắc phải định nghĩa ngay ở API boundary.

~~~text
Caller
  |
  | opens FileInputStream (owner)
  v
InputStreamReader (wrapper may own underlying stream)
  |
  v
BufferedReader
  |
  v
CloseableIterator (exposes rows)
  |
  v
DATA_PROCESSING stage
~~~

Nếu iterator được tạo từ một reader mà **caller đang sở hữu**, adapter có thể chỉ được borrow reader, và việc `iterator.close()` không được đóng reader. Nếu factory **mở reader thay caller**, caller có thể nhận quyền sở hữu thông qua `CloseableIterator`, và `iterator.close()` phải đóng reader. Không dùng một helper có hành vi ngầm thay đổi tùy ngữ cảnh.

### 4.1. Thứ tự đóng thường ngược thứ tự mở

Khi dùng nhiều nguồn:

~~~java
try (var input = openInput();
     var output = openOutput()) {
    transfer(input, output);
}
~~~

Đây là code minh họa: `openInput()`, `openOutput()`, `transfer` phải được định nghĩa trong ứng dụng. Try-with-resources đóng **output trước input** (ngược thứ tự khai báo). Điều này thường hữu ích để flush/close sink trước khi release source; nhưng **flush/close không mặc nhiên là durable transaction commit**.

### 4.2. Chuyển quyền sở hữu cần rõ ràng

Một adapter có thể:

- **Sở hữu độc quyền** reader; adapter.close đóng reader.
- **Mượn** reader; adapter.close chỉ dọn buffer nội bộ; caller phải đóng reader.
- **Chia sẻ** client/pool; iterator chỉ đóng cursor/request riêng, không đóng toàn client.
- **Chuyển giao** resource vào một Stream; caller phải đóng Stream; không được đồng thời đóng/tiêu thụ iterator từ nơi khác.

Không để cả outer iterator và wrapper cùng độc lập đóng một resource không hỗ trợ close lặp. Nếu close lặp được cho phép, vẫn phải quy định rõ side effects của close.

## 5. Vòng đời của một bộ duyệt có tài nguyên

Một state machine phù hợp:

~~~text
         open
CLOSED? ------> OPEN
                 |
                 +--- hasNext/next ---> OPEN
                 |
                 +--- reaches EOF ----> EXHAUSTED
                 |
                 +--- I/O exception --> FAILED
                 |
                 +--- cancel ---------> CANCELLING
                 |
                 +--- close ----------> CLOSED

EXHAUSTED / FAILED / CANCELLING --> close --> CLOSED
~~~

**EOF không đồng nghĩa “đã đóng”**, trừ khi adapter chọn chính sách tự đóng rõ ràng. Caller vẫn nên dùng TWR để đảm bảo đóng ở mọi đường đi; một số adapter có thể auto-close tại EOF để phòng thủ bổ sung, nhưng không được chỉ dựa vào auto-close vì `break`, exception hoặc `limit(1)` có thể không chạm EOF.

### 5.1. Ba cách kết thúc đều phải đóng

1. **Duyệt hết:** `hasNext()` trả `false`; scope TWR kết thúc rồi đóng.
2. **Kết thúc sớm:** gặp record cần tìm, `break` hoặc `return`; TWR vẫn đóng.
3. **Lỗi/hủy:** `next()` hoặc downstream parser ném exception, hoặc task bị interrupt; TWR vẫn đóng nếu stack unwind.

Không dựa vào `finalize()`, GC hay Cleaner như cơ chế đóng tài nguyên đúng hạn; chúng không bảo đảm thời điểm, và có thể không chạy trước process crash.

### 5.2. Close cần xử lý lỗi mà không che primary failure

Khi body xử lý lỗi và `close()` cũng lỗi, Java try-with-resources giữ **lỗi chính** và đưa lỗi close vào `getSuppressed()`. Đây là cơ chế quan trọng để không mất nguyên nhân ban đầu của pipeline failure.

## 6. Anti-pattern: trả Iterator từ try-with-resources

Một lỗi tinh vi:

~~~java
// SAI: reader đã bị đóng trước lúc caller gọi iterator.
static java.util.Iterator<String> wrong(java.nio.file.Path path)
        throws java.io.IOException {

    try (java.io.BufferedReader reader =
            java.nio.file.Files.newBufferedReader(path)) {

        return reader.lines().iterator();
    } // reader.close chạy tại đây!
}
~~~

Khi caller bắt đầu duyệt, `reader` đã đóng. `Iterator` thường đọc **lazy**, nên lỗi xuất hiện muộn ở nơi khác, khó truy vết. Một biến thể khác không có TWR mà `return reader.lines().iterator()` thì mở được nhưng **làm mất đường đóng** vì `Iterator` không expose `close()`.

### 6.1. Sửa bằng callback scope

~~~java
static <R> R withRows(
        java.nio.file.Path path,
        java.util.function.Function<
            java.util.stream.Stream<String>, R> work)
        throws java.io.IOException {

    try (java.util.stream.Stream<String> lines =
            java.nio.file.Files.lines(path)) {
        return work.apply(lines);
    }
}

// Ví dụ: tính xong bên trong scope, chỉ trả kết quả đã materialize.
long count = withRows(
    path, lines -> lines.filter(s -> !s.isBlank()).count());
~~~

Các đoạn minh họa giả định `path` hợp lệ và đặt trong lớp Java với imports hoặc tên đầy đủ. Caller phải **thực sự tiêu thụ Stream trong callback**. Trả lại `lines.iterator()`, `lines` hoặc một lazy object còn phụ thuộc reader ra khỏi callback sẽ tái tạo lỗi nguồn đã đóng.

### 6.2. Sửa bằng resource-owning factory

Factory mở nguồn, trả một object kết hợp `Iterator<T>` + `AutoCloseable`, và caller dùng `try (var it = open...) { ... }`. Ví dụ triển khai đầy đủ nằm ở mục 8.

## 7. Các API I/O có sẵn nên dùng trực tiếp khi có thể

### 7.1. Files.lines

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countValidLines(Path path) throws Exception {
    try (Stream<String> lines =
            Files.lines(path, StandardCharsets.UTF_8)) {

        return lines.filter(s -> !s.isBlank())
            .count();
    }
}
~~~

`Files.lines` trả `Stream` có resource cần đóng. **Terminal operation như `count()`, `findFirst()`, `toList()` không tự động đóng stream**; TWR là bảo đảm quan trọng. `findFirst` có thể chấm dứt sớm mà vẫn còn reader mở nếu không close.

### 7.2. Files.walk, list và find

~~~java
static long countRegularFiles(java.nio.file.Path dir)
        throws java.io.IOException {

    try (java.util.stream.Stream<java.nio.file.Path> files =
            java.nio.file.Files.walk(dir)) {

        return files
            .filter(java.nio.file.Files::isRegularFile)
            .count();
    }
}
~~~

`Files.walk/list/find` mở directory streams trong lúc traversal; phải close result Stream. Với traversal lớn hoặc recursive, lưu ý symlink policy, race filesystem, permission errors và không giữ danh sách mọi Path vào RAM nếu không cần.

### 7.3. DirectoryStream implement Iterable và Closeable

~~~java
try (java.nio.file.DirectoryStream<java.nio.file.Path> dir =
        java.nio.file.Files.newDirectoryStream(directory)) {
    for (java.nio.file.Path item : dir) {
        System.out.println(item);
        if (foundEnough(item)) break;
    }
}
~~~

Đoạn minh họa giả định `directory` và `foundEnough` được định nghĩa. **Chính TWR đóng `DirectoryStream`**, không phải vòng for-each.

### 7.4. Scanner là Iterator nhưng có Closeable

~~~java
try (java.util.Scanner tokens =
        new java.util.Scanner(sourceFile,
                              java.nio.charset.StandardCharsets.UTF_8)) {
    while (tokens.hasNext()) {
        String token = tokens.next();
        if (token.equals("STOP")) break;
    }
}
~~~

Đoạn này giả định `sourceFile` là `java.io.File`; constructor Java 17 hỗ trợ charset. Scanner tự quản lý nguồn được mở trong scope. Với input do ứng dụng khác sở hữu (như `System.in`), việc đóng scanner có thể đóng underlying source, cần ownership policy.

### 7.5. Không phải mọi nguồn đọc “từng dòng” đều cần giữ List

Với file lớn, có thể `Files.lines(...)` và xử lý tăng dần bên trong scope; không nhất thiết gọi `readAllLines` hoặc `toList`. Tuy nhiên các thao tác stateful như `sorted`, `distinct`, `groupingBy` có thể giữ nhiều state nội bộ; việc đóng file không giải quyết giới hạn RAM. Cần dự toán cả I/O lifecycle lẫn memory.

## 8. Java 17 đầy đủ: CloseableIterator bọc BufferedReader

Thiết kế một adapter `CloseableIterator<T>` kết hợp `Iterator<T>` với `AutoCloseable`. Nó cho phép caller dùng `try-with-resources` dù source đọc lazy. Ví dụ sau minh họa:

- Factory mở `BufferedReader` và chuyển quyền sở hữu cho iterator.
- `hasNext()` đọc trước tối đa một dòng, các lần gọi lặp không làm mất dòng.
- `next()` trả đúng phần tử đã đệm, hoặc ném `NoSuchElementException` khi EOF.
- `IOException` từ `readLine()` được bọc trong `UncheckedIOException` vì `Iterator` không khai báo checked exception.
- `close()` chỉ đóng một lần tại tầng adapter; TWR cũng đóng khi duyệt thiếu, break hoặc lỗi.
- Stream được tạo từ iterator có `onClose` truyền tiếp việc đóng nguồn.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Spliterator;
import java.util.Spliterators;
import java.util.stream.Stream;
import java.util.stream.StreamSupport;

public class CloseableLineIteratorExample {

    interface CloseableIterator<T>
            extends Iterator<T>, AutoCloseable {
        @Override
        void close() throws IOException;
    }

    static final class LineIterator
            implements CloseableIterator<String> {

        private final BufferedReader reader;
        private String buffered;
        private boolean prefetched;
        private boolean eof;
        private boolean closed;

        private LineIterator(BufferedReader reader) {
            this.reader = reader;
        }

        private void ensureOpen() {
            if (closed) {
                throw new IllegalStateException(
                    "LineIterator already closed");
            }
        }

        @Override
        public boolean hasNext() {
            ensureOpen();
            if (eof) {
                return false;
            }
            if (prefetched) {
                return true;
            }

            try {
                buffered = reader.readLine();
                if (buffered == null) {
                    eof = true;
                    return false;
                }
                prefetched = true;
                return true;
            } catch (IOException ioFailure) {
                throw new UncheckedIOException(
                    "Unable to read next line",
                    ioFailure);
            }
        }

        @Override
        public String next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            String result = buffered;
            buffered = null;
            prefetched = false;
            return result;
        }

        @Override
        public void close() throws IOException {
            if (!closed) {
                closed = true;
                reader.close();
            }
        }
    }

    static CloseableIterator<String> openLines(Path path)
            throws IOException {
        return new LineIterator(Files.newBufferedReader(
            path, StandardCharsets.UTF_8));
    }

    static <T> Stream<T> asSequentialStream(
            CloseableIterator<T> source) {

        Spliterator<T> spliterator =
            Spliterators.spliteratorUnknownSize(
                source, Spliterator.ORDERED | Spliterator.NONNULL);

        return StreamSupport.stream(spliterator, false)
            .onClose(() -> {
                try {
                    source.close();
                } catch (IOException failure) {
                    throw new UncheckedIOException(
                        "Cannot close source", failure);
                }
            });
    }

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile(
            "dp-iterator-", ".txt");

        try {
            Files.write(path,
                List.of("e1,10.00", "e2,5.00", "e3,7.50"),
                StandardCharsets.UTF_8);

            // Early break: vẫn đóng reader.
            try (CloseableIterator<String> lines =
                    openLines(path)) {
                while (lines.hasNext()) {
                    String row = lines.next();
                    System.out.println(row);
                    if (row.startsWith("e2,")) {
                        break;
                    }
                }
            }

            // Stream limit/findFirst không tự đóng,
            // nhưng TWR gọi onClose.
            try (Stream<String> stream =
                    asSequentialStream(openLines(path))) {
                String first = stream.limit(1)
                    .findFirst().orElseThrow();
                System.out.println(first); // e1,10.00
            }

            // Duyệt hết: kết quả 3 dòng.
            try (CloseableIterator<String> lines =
                    openLines(path)) {
                int count = 0;
                while (lines.hasNext()) {
                    lines.next();
                    count++;
                }
                System.out.println(count); // 3
            }

        } finally {
            // Chỉ xóa file demo do chương trình tạo
            // sau khi những reader đã đóng.
            Files.deleteIfExists(path);
        }
    }
}
~~~

### 8.1. Vì sao hasNext phải nhớ dòng đã đọc?

Nếu `hasNext()` gọi `readLine()` mỗi lần, việc gọi hai lần liên tiếp có thể bỏ qua dòng:

~~~text
hasNext() -> đọc e1
hasNext() -> đọc e2
next()    -> trả e2, mất e1
~~~

Cần giữ `prefetched` và `buffered`:

~~~text
hasNext() -> buffer e1, true
hasNext() -> vẫn e1, true
next()    -> trả e1
hasNext() -> buffer e2, true
next()    -> trả e2
~~~

`readLine()` trả null tại EOF; chuỗi rỗng `""` vẫn là một dòng thật nếu nguồn cho phép. `next()` ném `NoSuchElementException` sau EOF, không trả null giả như một record.

### 8.2. EOF không tự đồng nghĩa close

Adapter trên đặt `eof=true` nhưng giữ reader mở cho tới `close()`. Đây là hợp đồng có chủ đích: caller dùng TWR trên **mọi đường đi**. Auto-close-on-EOF có thể là phòng vệ bổ sung, nhưng không giải quyết early break, `limit(1)`, lỗi parser hoặc cancellation trước EOF.

### 8.3. Read failure khác EOF

`Iterator.hasNext()` không khai báo checked `IOException`, nên code bọc bằng `UncheckedIOException`. **Không trả false khi đọc lỗi**, vì pipeline có thể hiểu nhầm dữ liệu đã hết và publish báo cáo thiếu record. TWR vẫn chạy close, và nếu close lỗi thì exception đó được suppressed khi đã có processing failure.

### 8.4. Giới hạn ví dụ

Chương trình chỉ chạy trong một JVM với file hữu hạn. Nó chưa có checkpoint source, transaction sink, quản lý replay, phân tán, quota memory hoặc cancellation network. Bài học của ví dụ là **đường sở hữu và giải phóng reader**.

## 9. Chọn API trả về: Iterator, Iterable, Stream hay callback

| API | Ưu điểm | Trách nhiệm cần ghi rõ |
| --- | --- | --- |
| `Iterator<T>` trên List | Dễ dùng, không external resource | Không có close, chỉ dùng khi không cần |
| `CloseableIterator<T>` | Lazy và ownership explicit | Caller phải TWR, hợp đồng single-use |
| `CloseableIterable<T>` | For-each trong một scope close | Phải định nghĩa nhiều iterator/shared owner |
| `Stream<T>` có onClose | Dễ map/filter/limit | Caller phải đóng Stream, terminal op không tự đóng |
| `withRows(callback)` | Provider quản lý scope mở/đóng | Callback phải tiêu thụ hết dữ liệu cần thiết trong scope |
| `List<T>` snapshot | Không giữ open I/O sau khi trả | Materialize N records, nguy cơ vượt RAM |
| `Flow.Publisher<T>` | Demand và cancellation signals | Subscription/resource lifecycle riêng |

### 9.1. Đừng giả định Iterable có thể duyệt lại

Một `Iterable` có thể được gọi `iterator()` nhiều lần. Nếu wrapper chỉ có **một** `ResultSet` hoặc `BufferedReader`, hai iterators có thể tranh cùng cursor. Nếu nguồn không replay được, nên expose một `CloseableIterator` duy nhất. Nếu factory mở một cursor mới mỗi lần, owner phải theo dõi **từng cursor** để đóng.

Một interface minh họa:

~~~java
interface CloseableIterable<T>
        extends Iterable<T>, AutoCloseable {
    @Override
    void close() throws Exception;
}
~~~

Chỉ implement hai interface chưa đủ: còn phải định nghĩa một hay nhiều iterators được phép sống, object nào đóng tất cả, và có xử lý concurrency không. Enhanced for vẫn không tự close.

### 9.2. Chỉ trả List sau khi đóng nguồn khi data đủ nhỏ

Factory có thể đọc một tập hữu hạn vào `List<Row>`, đóng nguồn trong TWR, rồi trả list. Điều này tránh leak nhưng giữ N rows trên heap. Với file lớn, cursor dài hoặc nguồn vô hạn, nên trả resource-owning iterator/stream và dùng bounded batches.

## 10. StreamSupport và onClose: nối vòng đời trước khi biến đổi

`StreamSupport.stream(spliterator, false)` tạo stream từ spliterator, nhưng bản thân `Spliterator`/`Iterator` không có close contract. Nếu tạo Stream từ closable iterator mà quên `onClose`, thậm chí gọi `stream.close()` cũng không đóng upstream.

~~~java
// Chỉ minh họa: rows là CloseableIterator<Row>.
Stream<Row> items = StreamSupport.stream(
    Spliterators.spliteratorUnknownSize(
        rows, Spliterator.ORDERED),
    false
).onClose(() -> {
    try {
        rows.close();
    } catch (Exception ex) {
        throw new RuntimeException(
            "Cannot close cursor", ex);
    }
});

try (items) {
    items.limit(50).forEach(this::processRow);
}
~~~

`Row`, `rows`, `processRow` là thành phần của ứng dụng. TWR với biến effectively-final `items` được Java 17 hỗ trợ.

### 10.1. onClose chỉ đăng ký, không tự kích hoạt sau terminal operation

- `findFirst()`, `limit()`, `anyMatch()` và `takeWhile()` có thể **short-circuit**.
- `count()`, `collect()` và `forEach()` có thể duyệt tới cuối hoặc ném lỗi.
- **Không terminal operation nào mặc nhiên gọi `Stream.close()`** cho một I/O Stream; caller phải đóng.

Vì vậy không dùng `Files.lines(path).findFirst()` mà bỏ Stream resource, dù chỉ muốn một dòng.

### 10.2. Stream dùng một lần

Stream không phải collection reusable. Sau một terminal operation, không được tiêu thụ lại; nếu cần hai phép tính, kết hợp trong một pass hoặc mở lại nguồn/đọc snapshot mới theo hợp đồng. Không chia quyền sở hữu giữa caller dùng Iterator và một Stream adapter được tạo từ chính Iterator đó.

### 10.3. Lưu ý flatMap

`flatMap` xử lý các mapped streams theo contract của Java Stream, nhưng không thay thế nghĩa vụ đóng **outer Stream** có nguồn I/O. Nếu mapped stream là resource-backed và có onClose đúng, cần hiểu phạm vi của nó; đừng coi một terminal op bên ngoài tự động đóng mọi nguồn không được đăng ký vào lifecycle.

### 10.4. Không làm parallel một cursor single-use

`Spliterators.spliteratorUnknownSize` không bảo đảm JDBC cursor hoặc BufferedReader có thể duyệt an toàn bởi nhiều threads. Ví dụ dùng `false` để chạy tuần tự. Khi muốn song song, cần chia đầu vào thành **nhiều nguồn độc lập** với partition/ownership riêng thay vì cho nhiều threads cùng gọi `next()` trên một cursor.

## 11. JDBC cursor: đóng ResultSet, Statement và Connection

Một bộ duyệt JDBC có thể giữ `ResultSet`, `PreparedStatement`, `Connection`, server-side cursor, network buffer, transaction và pool slot. Nếu một method trả `Iterator<Row>` bọc ResultSet mà không trả đường close, connection có thể bị giữ rất lâu sau khi caller ngừng đọc.

### 11.1. Cách dễ kiểm toán: duyệt trong try-with-resources

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

record Payment(String eventId, BigDecimal amount) {}

static long scanPayments(DataSource source) throws Exception {
    long count = 0L;

    try (Connection conn = source.getConnection();
         PreparedStatement statement =
            conn.prepareStatement(
                "SELECT event_id, amount " +
                "FROM payments_snapshot ORDER BY event_id")) {

        statement.setFetchSize(500); // Hint theo driver.

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                Payment row = new Payment(
                    rs.getString("event_id"),
                    rs.getBigDecimal("amount"));

                validateAndProcess(row);
                count = Math.addExact(count, 1L);
            }
        }
    }
    return count;
}
~~~

Đoạn minh họa giả định method `validateAndProcess` nằm trong cùng class. `ResultSet` được đóng trước Statement và Connection theo TWR; bất kể xử lý thành công hay ném exception, các close được thử theo đúng scope.

`setFetchSize(500)` chỉ là một **hint**, không có nghĩa driver chắc chắn streaming từng 500 records, càng không có nghĩa 500 records đã được sink commit. Khi cần snapshot nhất quán, còn phải chọn transaction isolation/source snapshot thích hợp.

### 11.2. Sai khi trả JDBC Iterator ra ngoài scope

~~~java
Iterator<Payment> broken(DataSource source)
        throws java.sql.SQLException {

    try (Connection c = source.getConnection();
         PreparedStatement s = c.prepareStatement(
             "SELECT event_id, amount FROM payments_snapshot");
         ResultSet rs = s.executeQuery()) {

        return new ResultSetBackedIterator(rs);
    }
}
~~~

`ResultSetBackedIterator` là kiểu giả định. Khi method trả về, tất cả resource đã đóng, nên những lần `hasNext()` đầu tiên có thể thất bại. Cách sửa là **callback-scoped** hoặc **resource-owning CloseableIterator**.

### 11.3. Hợp đồng cần có nếu tạo JdbcCloseableIterator

1. Factory mở Connection, sau đó Statement, sau đó ResultSet.
2. Nếu bất kỳ bước nào fail, đóng những handles đã mở theo thứ tự ngược.
3. Chỉ chuyển quyền sở hữu khi object adapter được tạo thành công.
4. `hasNext()` gọi `rs.next()` theo lookahead, không nhảy qua rows nếu caller gọi nhiều lần.
5. `next()` chuyển row thành `record`/POJO độc lập, không trả view phụ thuộc cursor đang dịch chuyển.
6. `close()` đóng ResultSet → Statement → Connection, tổng hợp suppressed errors.
7. Caller dùng TWR và không chia cursor với nhiều threads nếu không có contract.
8. Nếu transaction có write, quyết định commit/rollback rõ trước khi close, xử lý kết quả commit không chắc khi timeout.

Đặc biệt, `Connection.close()` từ pool thường trả connection về pool; không đóng shared `DataSource` do ứng dụng quản lý khi một cursor kết thúc.

### 11.4. Transaction và early break

Một truy vấn có thể giữ transaction hoặc khóa tùy DB/driver. Nếu chỉ cần record đầu tiên và `break`, vẫn phải đóng ResultSet. Nếu chương trình vừa cập nhật database vừa đọc, đóng cursor không tự rollback request đã commit, và `commit()` bị timeout có thể là tình huống `IN_DOUBT`. Sử dụng transaction và idempotency phù hợp thay vì coi close là commit/rollback.

## 12. Wrapper map/filter phải chuyển tiếp quyền đóng

Một pipeline có thể có nhiều tầng:

~~~text
BufferedReader
  -> CloseableIterator<String>
  -> map(parseCsv)
  -> filter(valid)
  -> map(normalize)
  -> aggregate/sink
~~~

Nếu một tầng `map` trả `Iterator<Payment>` thông thường và bỏ mất `close`, caller cuối không thể giải phóng reader. Wrapper phải nêu rõ sở hữu nguồn.

### 12.1. Ví dụ mapOwned

~~~java
// Sử dụng CloseableIterator<T> được định nghĩa ở mục 8.
static <A, B> CloseableIterator<B> mapOwned(
        CloseableIterator<A> source,
        java.util.function.Function<? super A, ? extends B>
            mapper) {

    return new CloseableIterator<>() {
        @Override
        public boolean hasNext() {
            return source.hasNext();
        }

        @Override
        public B next() {
            return mapper.apply(source.next());
        }

        @Override
        public void close() throws java.io.IOException {
            source.close();
        }
    };
}
~~~

Dùng:

~~~java
try (CloseableIterator<Payment> rows =
        mapOwned(openLines(file), Parser::parsePayment)) {

    while (rows.hasNext()) {
        aggregate(rows.next());
    }
}
~~~

`Payment`, `Parser`, `aggregate` và `file` là các thành phần ứng dụng minh họa. `mapOwned` **chuyển ownership** của source cho wrapper; không dùng song song source từ một scope khác.

Nếu `mapper.apply` ném exception, TWR đóng wrapper rồi đóng reader. Nếu wrapper không truyền close, tài nguyên nguồn có thể leak dù caller đã “đóng” wrapper.

### 12.2. Filter cần lookahead

Một filter iterator thường tìm trước phần tử được predicate chấp nhận trong `hasNext()`. Nó phải nhớ phần tử đã tìm được, để hai lần gọi `hasNext()` liên tiếp không bỏ mất một record. `next()` chỉ tiêu thụ phần tử đã đệm.

Nếu một filter short-circuit sau record đầu tiên, trách nhiệm close upstream vẫn giữ nguyên. Đừng chỉ tự đóng nguồn ở EOF.

### 12.3. Owned khác borrowed

- `mapOwned(source, fn)`: wrapper chịu trách nhiệm đóng upstream.
- `mapBorrowed(source, fn)`: wrapper chỉ dùng nguồn; caller nguồn vẫn phải close.

Không để cùng resource có hai owners hoạt động độc lập khi API không hỗ trợ. Đặc biệt, nếu việc đóng nguồn có side effects, double-close không được xem là luôn vô hại.

### 12.4. Join có hai nguồn

Nếu join một dimension nhỏ đã materialize thành `Map` với một nguồn fact JDBC, chỉ fact cursor cần close sau khi join. Nếu cả hai đều là streaming cursors, phải quản lý **cả hai** resource lifetimes và memory/fanout.

Đặt nhiều resources trong TWR và để Java đóng ngược thứ tự mở; không dùng một `finally` của fact để xóa state của dimension mà một stage khác còn tham chiếu.

### 12.5. External effects không nên nằm trong mapper lazy

~~~java
items.stream().map(record -> {
    gateway.charge(record);  // Side effect không idempotent.
    return normalize(record);
});
~~~

Đoạn minh họa có `items/gateway/normalize` thuộc ứng dụng. Nếu không có terminal operation, mapper có thể không chạy; khi short-circuit, nó chỉ chạy một phần; khi replay, có thể chạy lại. Tách pure transform khỏi sink có commit/idempotency riêng.

## 13. Exception safety: mở, duyệt và đóng

| Điểm lỗi | Ví dụ | Bảo vệ |
| --- | --- | --- |
| **Acquisition** | File đã mở, adapter constructor fail | Cleanup resource đã mở trước khi return |
| **Iteration** | readLine, JDBC.next, parser hay sink fail | Đừng biến lỗi thành EOF; TWR đóng |
| **Cleanup** | close/rollback ném exception | Giữ primary error, suppressed details |
| **Process crash** | kill -9/mất điện | Không kỳ vọng finally chạy, cần supervisor/GC |
| **Cancel** | early break/interrupt | Unwind scope và close có deadline |

### 13.1. Factory exception sau khi mở resource

Sai:

~~~java
BufferedReader reader = Files.newBufferedReader(path);
return buildAdapterThatMayThrow(reader);
~~~

Nếu factory tạo adapter lỗi, reader bị leak. Nếu builder chỉ ném runtime exception hoặc Error:

~~~java
BufferedReader reader = Files.newBufferedReader(path);
try {
    return buildOwnedAdapter(reader);
} catch (RuntimeException | Error failure) {
    try {
        reader.close();
    } catch (IOException closeFailure) {
        failure.addSuppressed(closeFailure);
    }
    throw failure;
}
~~~

`buildOwnedAdapter` là hàm ứng dụng giả định. Nếu còn checked exceptions, phải bao phủ trong cleanup branch phù hợp. Tránh sử dụng `catch(Throwable)` rồi cố chạy tiếp business processing sau những lỗi nghiêm trọng.

### 13.2. Primary và suppressed exceptions

~~~java
try (CloseableIterator<String> source =
        openLines(path)) {
    while (source.hasNext()) {
        validateAndProcess(source.next());
    }
} catch (Exception failure) {
    log(failure);
    for (Throwable suppressed : failure.getSuppressed()) {
        log(suppressed);
    }
    throw failure;
}
~~~

`validateAndProcess`, `log` và `path` thuộc ứng dụng. Khi body lỗi và close lỗi, body failure là primary; close failure nằm trong `getSuppressed()`. Nếu body thành công nhưng close thất bại, lỗi close sẽ được ném lên caller.

### 13.3. Đừng trả false khi nguồn lỗi

~~~java
@Override
public boolean hasNext() {
    try {
        return readNextRecord();
    } catch (IOException sourceFailure) {
        return false; // SAI: báo hết dữ liệu dù đọc bị lỗi.
    }
}
~~~

Nếu pipeline dùng `false` này để publish báo cáo, dữ liệu phía sau điểm lỗi có thể bị bỏ sót. Nên ném `UncheckedIOException` hoặc exception phù hợp có cause, giữ checkpoint trước khi nguồn fail và cho supervisor quyết định retry.

### 13.4. Đóng idempotent không chứng minh đã giải phóng thành công

Một adapter đánh dấu `closed=true` trước khi gọi reader.close có thể tránh double-close, nhưng nếu close lỗi, trạng thái handle có thể không chắc chắn. Báo metric và cleanup failure; đừng để lần close thứ hai trả thành công rồi kết luận resource đã giải phóng an toàn.

### 13.5. Đóng nguồn khác transaction business

`Iterator.close()` giải phóng file cursor/connection; không tự hoàn tác HTTP request, không tạo idempotency key, không bảo vệ source checkpoint hay output manifest. Từng lớp source/state/sink có hợp đồng commit/recovery riêng.

## 14. Cancellation và interruption khi iterator đang chặn trên I/O

Một adapter resource-backed có thể block bên trong `hasNext()` vì `readLine()`, `ResultSet.next()` hoặc chờ trang HTTP tiếp theo. Khi job bị hủy, cần **ngừng nhận thêm dữ liệu**, **dừng tác vụ hợp tác**, **đóng đúng tài nguyên thuộc scope** và **xác định trạng thái những output đã phát**.

### 14.1. Interrupt không phải hủy cưỡng bức mọi I/O

~~~java
try (CloseableIterator<String> rows =
        openLines(path)) {
    while (rows.hasNext()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException(
                "Cancelled before next row");
        }
        process(rows.next());
    }
}
~~~

`path` và `process` là thành phần ứng dụng. Java `Thread.interrupt()` báo tín hiệu hợp tác, nhưng một thao tác socket/JDBC tùy driver có thể không thức dậy ngay. Cần kết hợp read/query timeout, cancellation API, close-from-controller nếu được hỗ trợ và **deadline** của toàn task.

### 14.2. Xử lý InterruptedException đúng

~~~java
try {
    queue.take(); // BlockingQueue có thể bị interrupt.
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

`queue` là biến ứng dụng giả định. Nếu không propagate exception, khôi phục interrupt status; không nuốt exception rồi tiếp tục vòng lặp vô hạn.

### 14.3. Đóng từ thread khác và deadlock

Nếu `hasNext()` giữ một lock rồi block trong network I/O, còn thread cancel muốn lấy cùng lock để gọi `close()`, việc đóng có thể bị kẹt. Cần đọc thread-safety contract của driver/reader, tránh giữ lock ứng dụng khi block quá lâu, và có cơ chế timeout/abort được nền tảng hỗ trợ.

### 14.4. Future.cancel không rollback request

`CompletableFuture.cancel(true)` có thể đánh dấu future bị hủy mà không bảo đảm underlying request đã dừng hoặc transaction ngoài đã rollback. Nếu iterator được dùng để phát side effects, hủy source chỉ giải phóng một phần pipeline; những effect `COMMITTED/ABORTED/IN_DOUBT` phải được theo dõi độc lập.

### 14.5. Nguồn chung và nguồn theo task

Một task có thể sở hữu một cursor JDBC hoặc subscription riêng nhưng chỉ **mượn shared client/pool**. Hủy task không đồng nghĩa đóng cả client/pool đang phục vụ tasks khác. Phân chia ownership theo record, batch, partition, worker và job.

## 15. Batch bounded và early termination

Iterator giúp đọc lazy thay vì giữ toàn bộ input trong `List`, nhưng nó **không tự đảm bảo bounded memory**. Downstream `toList()`, `groupingBy()`, `sorted()` và hàng đợi không giới hạn vẫn có thể giữ toàn bộ dữ liệu.

### 15.1. Xử lý nhiều batch trong một resource scope

~~~java
static void processBatches(
        CloseableIterator<String> iterator,
        int maxBatchRecords) {

    if (maxBatchRecords <= 0) {
        throw new IllegalArgumentException(
            "maxBatchRecords must be positive");
    }

    while (iterator.hasNext()) {
        java.util.List<String> batch =
            new java.util.ArrayList<>(maxBatchRecords);

        while (batch.size() < maxBatchRecords
                && iterator.hasNext()) {
            batch.add(iterator.next());
        }

        persistBatch(batch);
    }
}
~~~

`persistBatch` thuộc ứng dụng; caller phải đặt `iterator` trong TWR. Nếu `persistBatch` ném lỗi sau một partial write, iterator vẫn được đóng, nhưng **retry output** cần idempotency, source checkpoint và manifest/transaction phù hợp.

### 15.2. Số records không đủ để tính memory

Một batch 100 records nhưng mỗi record chứa JSON 5 MiB có thể chiếm hàng trăm MiB. Nên giới hạn cả `batchBytes`, group cardinality, số request inflight và queue depth. Nếu cần tổng hợp theo key, cân nhắc `Map<Key,Summary>` thay vì giữ `Map<Key,List<Record>>` vô hạn.

### 15.3. Ba nghĩa của kết thúc sớm

| Nguyên nhân | Có được coi input hoàn tất? | Việc tiếp theo |
| --- | --- | --- |
| Tìm record đầu tiên theo yêu cầu | Có, **cho query đó** | Close source, chỉ publish kết quả query |
| Hủy job ở giữa dataset | Không | Close/drain theo policy, giữ progress/replay |
| Lỗi I/O giữa input | Không | Propagate error, không publish full snapshot |
| `limit(100)` để chạy thử | Không cho toàn nguồn | Close, ghi rõ sampling scope |
| Dataset thực sự EOF | Có, nếu không lỗi | Close, đối soát output và commit |

Một câu gọi `stream.limit(100).collect(...)` có thể được phép trong exploratory analysis, nhưng không phải bằng chứng đã xử lý hết source input khi báo cáo doanh thu.

### 15.4. Backpressure và đóng nguồn

Nếu producer đọc nhanh hơn consumer ghi DB, queue tăng. Dùng bounded `BlockingQueue`, `Flow.Subscription.request(n)` hoặc pause source theo contract. Khi cancel:

1. Dừng phát/nhận thêm input.
2. Giải quyết những items đang inflight.
3. Đóng cursor/subscription do task sở hữu.
4. Commit source progress **chỉ tới mốc an toàn**.
5. Cho replay những records chưa durable commit.

**Close source không phải commit source offset.** Một record đã được `next()` lấy ra nhưng sink chưa commit vẫn cần đường replay.

## 16. Streaming vô hạn: vòng đời iterator không được kéo dài mãi

Một nguồn stream sự kiện có thể tồn tại hàng ngày. Nếu bọc nó trong một iterator và chỉ close tại EOF, **EOF có thể không bao giờ đến**. Cần lifecycle theo subscription/partition/task với cancellation, shutdown và rebalance.

### 16.1. Pull iterator và push publisher có mô hình khác nhau

- Iterator dạng **pull**: caller gọi `hasNext()/next()`, có thể block chờ dữ liệu.
- `Flow.Publisher` dạng **push-with-demand**: subscriber nhận `onNext` theo demand, có `Subscription.cancel()`.
- Cancellation của Subscription không tự hoàn tác side effects đã commit; cần sink idempotency.
- Một adapter chuyển từ Publisher sang Iterator có thể dùng queue, nhưng phải có **bounded capacity**, demand tracking và terminal/error signaling.

Không dùng một queue không giới hạn để biến luồng vô hạn thành `Iterator` mà không có backpressure; producer có thể đẩy data nhanh hơn consumer đến khi OOM.

### 16.2. Handle EOF, error, idle và cancellation khác nhau

Với polling source:

~~~text
poll timeout -> hiện chưa có record, KHÔNG phải EOF
source completed -> EOF thật, có thể hoàn tất snapshot
network error -> failure cần retry/quarantine
task cancelled -> stop processing, close resources
owner revoked -> bàn giao state/offset cho owner mới
~~~

Nếu `hasNext()` trả `false` mỗi khi polling timeout, caller có thể kết luận source đã hết và publish output quá sớm. Nếu iterator chờ vô hạn, shutdown có thể bị treo; cần timeout và lifecycle state rõ.

### 16.3. State và checkpoint sống lâu hơn process iterator

Keyed/window state thường gắn với logical key-group hoặc partition, không thuộc lifetime của object iterator cụ thể. Khi worker bị hủy do rebalance, iterator local phải đóng, nhưng **state snapshot, timer, dedup metadata và source positions** phải phục hồi được ở owner mới.

Không xóa shared checkpoint/window state chỉ vì `CloseableIterator.close()` được gọi. Cleanup theo watermark, allowed lateness, state TTL, replay horizon và retention.

### 16.4. Late events và correction

Một event có eventTime cũ nhưng source offset mới có thể sửa aggregate đã công bố. Iterator.close sau khi xử lý một batch không có nghĩa window được phép finalize. Việc đóng cửa sổ do event-time/watermark/business policy quyết định, tách khỏi việc đóng I/O handle của batch.

## 17. Distributed processing: mỗi partition có owner tài nguyên riêng

Trong hệ nhiều workers, một file split, JDBC cursor hoặc source partition nên có **định danh và owner** rõ. Một worker không được tùy tiện đóng/deallocate tài nguyên mà worker khác đang dùng.

### 17.1. Đừng chia một Iterator đang sống giữa nhiều nodes

Một Iterator trong JVM không tự serialize state, không có distributed checkpoint, không tự truyền ownership socket/connection qua mạng. Muốn tăng song song, hãy tạo các source partitions độc lập:

~~~text
Snapshot input
   -> partition 0 -> worker A -> owned reader/cursor 0
   -> partition 1 -> worker B -> owned reader/cursor 1
   -> partition 2 -> worker C -> owned reader/cursor 2
~~~

Mỗi task có reader/cursor TWR riêng; coordinator giữ manifest/range/offset của các partitions. Không copy cùng `Iterator` object sang worker khác rồi kỳ vọng tiếp tục đúng vị trí đọc.

### 17.2. Retry không đồng nghĩa resume đúng chỉ vì đóng nguồn

Một file reader bị cancel tại byte offset 12345 không chắc có thể resume tại byte này nếu CSV có quoted newline hoặc UTF-8 multibyte. Cần **record boundary**, source snapshot/checksum và checkpoint đã durable. Với JDBC, query chạy lại có thể thấy dataset khác nếu transaction/snapshot không cố định.

### 17.3. Rebalance và stale owner

Khi key-group/source partition chuyển từ worker A sang B, A phải dừng đọc/commit, đóng owned handles và bỏ các callbacks cũ. B khôi phục source progress/state theo checkpoint. Nếu A đã gửi request ghi DB nhưng bị pause lâu, request đó có thể commit sau khi B bắt đầu; cần fencing/version guards tại sink khi nhiệm vụ yêu cầu.

### 17.4. Close không xóa kết quả đã commit

Một worker được yêu cầu đóng file reader/temporary cursor sau khi ghi output, nhưng **output đã được manifest/transaction commit vẫn cần giữ**. Không dùng `finally` của iterator để xóa shared result directory, Kafka checkpoint hoặc dedup ledger. Đó là các nguồn phục hồi hoặc dữ liệu nghiệp vụ, không phải resource reader-owned.

### 17.5. Đọc dữ liệu và publish là hai giai đoạn

~~~text
source partition / owned reader
   -> parse/filter/normalize
   -> group/aggregate
   -> staging output
   -> sink commit / manifest publication
   -> source progress checkpoint
   -> close source and scratch cleanup
~~~

Thứ tự trên là sơ đồ khái niệm, **không phải một transaction end-to-end**. Source có thể được close trước một số downstream commits nếu dữ liệu đã được lưu bền vững và replay đảm bảo. Điều bắt buộc là không mất dữ liệu/không nhân đôi effect theo contract, chứ không phải giữ reader mở tới tận cuối mọi stage.

## 18. Quan sát và kiểm thử vòng đời tài nguyên

Một pipeline có thể xuất output đúng trên 10 records nhưng vẫn giữ file handles/DB connections sau mỗi lần chạy. Vì vậy cần kiểm thử **resource state**, không chỉ giá trị kết quả.

### 18.1. Các metric hữu ích

| Metric | Quan sát | Vì sao quan trọng? |
| --- | --- | --- |
| `open_readers_current` | Số reader đang mở | Leak khi early break/exception |
| `open_file_descriptors` | FD của process | Có thể cạn dù heap vẫn còn |
| `jdbc_connections_in_use` | Connections được mượn | Pool bị giữ sau cursor fail |
| `jdbc_open_cursors` | Cursor/resultset còn mở | Transaction/DB resource leak |
| `source_close_total` | Số close được yêu cầu | Không đủ để chứng minh close thành công |
| `source_close_failures_total` | Lỗi khi đóng | Cần alert/suppressed |
| `source_early_stop_total` | Dừng trước EOF | Xác minh TWR ở đường ngắn |
| `source_read_failures_total` | Lỗi đọc giữa stream | Không được bị báo thành EOF |
| `source_cancellation_total` | Các lần hủy do người dùng/deadline | Kiểm soát drain và resource |
| `source_inflight_requests` | HTTP/JDBC requests còn chạy | Hủy chưa chắc dừng request |
| `consumer_queue_depth` | Bản ghi chờ xử lý | Backpressure/bounded memory |
| `checkpoint_age_seconds` | Tuổi checkpoint bền vững | Khả năng replay sau crash |
| `uncommitted_source_records` | Records đã đọc nhưng chưa commit sink | Không được ack sớm |
| `reconciliation_mismatch_total` | Chênh source/output | Phát hiện mất/trùng kết quả |

Khi instrument, cần gắn resource lifetime theo **scope** (task/partition/run), nhưng tránh đưa raw account ID/event ID/PII vào labels gây high cardinality và rủi ro bảo mật.

### 18.2. Thử close khi break

Một fake iterator có thể ghi số lần close:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class TrackingIterator
        implements Iterator<Integer>, AutoCloseable {

    int current = 0;
    int closes = 0;

    @Override
    public boolean hasNext() {
        return current < 3;
    }

    @Override
    public Integer next() {
        if (!hasNext()) throw new NoSuchElementException();
        return ++current;
    }

    @Override
    public void close() {
        closes++;
    }
}

static void testEarlyClose() throws Exception {
    TrackingIterator source = new TrackingIterator();

    try (source) {
        while (source.hasNext()) {
            if (source.next() == 1) {
                break;
            }
        }
    }

    if (source.closes != 1) {
        throw new AssertionError(
            "Resource must be closed exactly once");
    }
}
~~~

Đoạn trên là các khai báo/method đặt trong cùng class Java 17, không yêu cầu JUnit. Nó chỉ xác minh **TWR gọi close**, không chứng minh underlying network/file đã thật sự release; với file/DB cần metric/driver/fault-injection bổ sung.

### 18.3. Test bằng source cố tình phát lỗi

Một fake `BufferedReader` có thể ném `IOException` ở lần đọc thứ hai; kiểm tra:

1. `hasNext` của adapter ném `UncheckedIOException` với cause gốc.
2. TWR vẫn gọi `close`.
3. Kết quả không được đánh dấu EOF sạch.
4. Checkpoint/progress không đi qua record bị lỗi.
5. Nếu close cũng ném exception, lỗi close nằm trong suppressed.
6. Retry với snapshot không đổi không nhân đôi sink effects nhờ idempotency.

### 18.4. Đo leak qua nhiều lần chạy

Thử 1.000 lượt mở–đọc một phần–close, cùng lúc đo FD/connection-in-use/tracked readers. Nếu số tài nguyên còn mở liên tục tăng thay vì trở về baseline, cần tìm đoạn tạo iterator nhưng không có TWR, wrapper làm rơi close, hoặc task cancellation chưa hoàn tất.

Java heap sau GC không nhất thiết về đúng cùng một số byte vì JIT/cache/pool, nên cần metric theo **resource thực** và xu hướng qua nhiều vòng chạy, không chỉ một lần đo memory.

## 19. Những lỗi thiết kế thường gặp

**Trả `reader.lines().iterator()` từ bên trong TWR.** Reader đã đóng trước khi caller tiêu thụ lazy iterator. Dùng callback hoặc resource-owning factory.

**Trả `Iterator<T>` thuần từ một JDBC cursor mới mở.** Caller không có close contract. Dùng `CloseableIterator` hoặc duyệt trong scope.

**Viết `for (Row x : iterable)` và tưởng for-each đóng nguồn.** Enhanced for không gọi close; dùng `try (CloseableIterable<T> source=...)`.

**Gọi `Files.lines(path).findFirst()` mà không TWR.** Terminal operation không tự đóng reader; `findFirst` còn short-circuit.

**Tạo Stream từ Spliterator rồi chỉ đóng Stream, không đăng ký `onClose`.** Stream.close không biết upstream reader; nối handler.

**Đăng ký `onClose` nhưng quên gọi close Stream.** `onClose` không chạy khi terminal op kết thúc.

**Tự đóng reader trong `next()` mỗi lần trả record.** Các lần đọc sau fail; close phải theo lifecycle/EOF policy, không theo mỗi phần tử.

**Chỉ auto-close tại EOF.** `break`, `limit`, validation error không chạm EOF nên leak. TWR vẫn bắt buộc.

**Cho `hasNext()` đọc thêm một record ở mỗi lần gọi.** Hai lần hasNext làm bỏ sót record. Cần lookahead buffer.

**Trả null khi EOF nhưng element type cho phép null.** Không rõ null là dữ liệu hay hết; Iterator.next cần ném `NoSuchElementException` khi đã hết.

**Bắt IOException rồi trả false.** Biến lỗi đọc thành EOF sạch, dễ publish báo cáo thiếu dữ liệu.

**Dùng `finally { close(); }` làm mất primary exception.** TWR tự quản lý suppressed; nếu manual cleanup phải giữ lỗi gốc.

**Adapter constructor fail sau khi đã mở reader, nhưng factory không cleanup.** Resource leak dù caller chưa nhận được object để đóng.

**Một resource có hai owners cùng đóng khi không rõ contract.** Borrowed vs owned cần được nêu rõ; tránh double-close/use-after-close.

**Đóng `Scanner(System.in)` trong helper nhỏ.** Có thể đóng shared stdin của ứng dụng.

**Dùng một JDBC cursor từ nhiều worker threads.** Cursor thường không được thiết kế để concurrent next; tạo partitions/readers riêng.

**Đóng Connection trong một task rồi nghĩ đã rollback side effects.** DB writes có thể commit trước close; source checkpoint khác giao thức.

**Gọi `CompletableFuture.cancel(true)` rồi coi HTTP effect đã hủy.** Remote effect có thể vẫn xảy ra; cần effect ID và reconcile.

**Đóng subscription/consumer của toàn worker khi chỉ một partition revoke.** Phạm vi resource lớn hơn phạm vi task; có thể làm gián đoạn các partitions khác.

**Dùng reader lười nhưng `toList()` toàn bộ input.** Đóng file đúng vẫn có thể OOM; giới hạn data/state.

**Dùng `Stream.parallel()` trên một cursor duy nhất.** Không tự tạo source partitions thread-safe; nguy cơ sai thứ tự/state.

**Đóng reader ngay khi record được đưa vào queue RAM và ack nguồn.** Nếu queue biến mất trước sink commit, mất record.

**Dọn staging/output từ `iterator.close()`.** Đóng source không cho phép xóa manifest/checkpoint/output đã commit.

**Chỉ test happy path tới EOF.** Cần early break, short-circuit, exception, cancellation, timeouts, concurrent retry và hard crash.

## 20. Ma trận kiểm thử đóng nguồn bọc bởi bộ duyệt

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Iterator từ ArrayList | Không có external handle cần close |
| T02 | BufferedReader adapter được mở | Có owner và close path |
| T03 | Duyệt hết reader qua TWR | Reader đóng sau EOF |
| T04 | Break sau bản ghi đầu | Reader vẫn đóng |
| T05 | Return sớm từ method | TWR vẫn đóng |
| T06 | Parser ném lỗi ở bản ghi thứ hai | Reader đóng, lỗi propagate |
| T07 | Reader close cũng ném lỗi | Primary/suppressed đúng |
| T08 | Close được gọi hai lần | Adapter không đóng upstream lần hai |
| T09 | hasNext gọi ba lần trước next | Vẫn trả đúng một record |
| T10 | next sau EOF | NoSuchElementException |
| T11 | Dòng rỗng trong file | Không nhầm với EOF |
| T12 | readLine ném IOException | UncheckedIOException, không trả false |
| T13 | hasNext sau close | Lỗi theo contract |
| T14 | next sau close | Lỗi theo contract |
| T15 | Factory mở file nhưng adapter constructor fail | File được close trong nhánh lỗi |
| T16 | Factory mở JDBC Connection rồi prepare fail | Connection được close |
| T17 | Factory prepare Statement rồi executeQuery fail | Statement và Connection được close |
| T18 | ResultSet.next ném SQLException | Không coi là EOF sạch |
| T19 | TWR có 3 resources | Đóng ngược thứ tự mở |
| T20 | Resource thứ hai close lỗi | Vẫn cố đóng resource còn lại |
| T21 | BufferedReader.lines().iterator trả từ TWR | Test phát hiện use-after-close |
| T22 | Iterator từ reader nhưng không có close API | API bị xem là không an toàn |
| T23 | Files.lines + count trong TWR | File handle được close |
| T24 | Files.lines + findFirst trong TWR | Handle vẫn close dù short-circuit |
| T25 | Files.walk + limit trong TWR | Directory handles close |
| T26 | DirectoryStream for-each có break | TWR đóng directory stream |
| T27 | DirectoryStream for-each không TWR | Test/sửa leak thiết kế |
| T28 | Scanner mở file từ factory | Đóng đúng nguồn do scanner sở hữu |
| T29 | Scanner trên shared System.in | Không đóng nhầm shared stdin |
| T30 | StreamSupport từ closable iterator thiếu onClose | Phát hiện upstream leak |
| T31 | StreamSupport có onClose và TWR | Upstream được close |
| T32 | Có onClose nhưng không close Stream | Handler không chạy |
| T33 | Stream.limit(1) + TWR | Reader đóng |
| T34 | Stream.anyMatch short-circuit + TWR | Reader đóng |
| T35 | Stream.collect ném lỗi | TWR đóng và giữ primary failure |
| T36 | Mapped iterator sở hữu upstream | Wrapper.close truyền tới source |
| T37 | Mapped iterator mapper ném lỗi | TWR đóng source |
| T38 | Filter.hasNext lặp nhiều lần | Không bỏ record |
| T39 | Borrowed wrapper close | Không đóng nhầm shared source |
| T40 | Iterable single-use bị gọi iterator() hai lần | Từ chối hoặc tạo cursor độc lập theo contract |
| T41 | Hai wrappers cùng dùng một cursor | Phát hiện ownership sai |
| T42 | JDBC ResultSet break giữa chừng | ResultSet/Statement/Connection đóng |
| T43 | JDBC fetchSize hint thay đổi | Không coi fetchSize là committed batch |
| T44 | JDBC Connection pool nhỏ, chạy nhiều lần | Không leak pool slots |
| T45 | JDBC commit timeout | Xử lý IN_DOUBT, không suy rollback |
| T46 | Thread.interrupt giữa loop | Stop hợp tác, đóng reader |
| T47 | Task đang block trên I/O khi cancel | Có timeout/cancel path |
| T48 | Future.cancel sau request gửi | Không coi remote effect đã rollback |
| T49 | Source polling timeout không có record | Không nhầm với EOF |
| T50 | Stream vô hạn bị hủy | Close subscription/resource dù không EOF |
| T51 | Worker bị revoke partition | Đóng owned reader, không xóa shared state |
| T52 | Stale worker ghi sau rebalance | Sink fencing/version guard |
| T53 | Đọc record xong nhưng sink chưa commit | Không ack source quá sớm |
| T54 | Source checkpoint trước side effect rồi crash | Test phát hiện lost effect risk |
| T55 | Sink commit trước checkpoint rồi crash | Replay idempotent |
| T56 | Batch input CSV split cắt record | Checkpoint dùng record boundaries |
| T57 | Batch chỉ cần 100 dòng, file lớn | Early close, RAM bounded |
| T58 | Stream.toList trên nguồn vô hạn | Test phát hiện thiết kế không bounded |
| T59 | Map/groupBy cardinality gần N | Budget/state controls |
| T60 | Iterator.read failure sau partial output | Không publish full report |
| T61 | Resource.close sau publication | Không xóa committed output |
| T62 | Close worker cũ sau handoff | Checkpoint vẫn có cho worker mới |
| T63 | Open reader + rollback connection fail | Log/suppressed, recovery path |
| T64 | 1.000 lần open/early-break/close | FD/pool không tăng mãi |
| T65 | Close handler chạy đúng một lần | Counter theo owner đúng |
| T66 | Partial source read được retry | Same snapshot và sink idempotency |
| T67 | Multiple source partitions | Mỗi partition checkpoint/owner riêng |
| T68 | Join dimension lớn và fact cursor | Có memory budget và close cả hai |
| T69 | HTTP iterator page request timeout | Không coi error là EOF |
| T70 | Hard kill không chạy finally | Có cơ chế supervisor/orphan cleanup độc lập |

### 20.1. Invariant tài nguyên

Với một task đã kết thúc và hết grace/close deadline:

\[
\text{OwnedResourcesOpened}
=
\text{OwnedResourcesClosedOrEscalated}.
\]

Công thức là cách phân loại theo **ownership và trạng thái**, không chỉ lấy tổng lệnh gọi close trừ open; một close ném lỗi phải được đánh dấu **escalated/cleanup pending**, không tự coi thành công.

Nếu resource được **chuyển giao ownership**, cần ghi lại việc chuyển giao để tránh hai bên cùng báo đang sở hữu hoặc không bên nào chịu trách nhiệm.

### 20.2. Invariant dữ liệu quan trọng hơn số dòng đã next

Gọi `next()` N lần không chứng minh N records đã ghi xuống sink. Với snapshot một-một, không bị filter hay flatMap:

\[
N_{\mathrm{input}}
=
N_{\mathrm{committedUnique}}
+N_{\mathrm{pendingUnique}}
+N_{\mathrm{rejectedUnique}}
\]

chỉ khi các tập định danh là đầy đủ, loại trừ nhau và đúng business policy. Với source replay, số **attempts** có thể lớn hơn số logical records; phải đối soát theo identity và sink commits, không chỉ số lần iterator.advance.

### 20.3. Đo kết quả đầu ra và tài nguyên cùng nhau

Một job có tổng tiền đúng nhưng leak 100 connections vẫn chưa đạt yêu cầu vận hành; ngược lại, mọi reader đã đóng nhưng source ack quá sớm và thiếu giao dịch thì không đạt yêu cầu dữ liệu. Kiểm chứng phải đồng thời bao phủ **result correctness, resource safety và recovery semantics**.

## 21. Bài tập thực hành: bộ duyệt chung cho file, JDBC và API sự kiện

Một nền tảng DATA_PROCESSING nhận dữ liệu thanh toán từ:

~~~text
CSV file snapshots
  -> BufferedReader -> CloseableIterator<String>

PostgreSQL payments
  -> Connection -> PreparedStatement -> ResultSet
  -> CloseableIterator<Payment>

REST API paginated events
  -> HTTP response/page cursor -> CloseableIterator<Event>

           | normalize / validate
           v
      dedup by eventId
           | group by customerId / currency / businessDate
           v
   count/sum + output staging + sink commit
           | checkpoint / manifest
~~~

Thông số giả định:

- CSV chứa 2 triệu records, có quoted newline và UTF-8.
- PostgreSQL kết nối qua pool tối đa 12 connections.
- Một endpoint REST có tối đa 20 requests đang chờ và có thể timeout.
- Pipeline cần tìm record đầu tiên khớp một predicate để audit; ở nhánh khác cần đọc toàn bộ snapshot.
- Source có thể ném IOException/SQLException sau một số records đã đọc.
- Worker có thể bị hủy khi xử lý batch hoặc bị coordinator revoke partition.
- Một payment đã commit vào database nhưng source checkpoint chưa kịp ghi.
- Có hai workers xử lý các partitions nguồn khác nhau; báo cáo cần kết quả chính xác sau replay.

**Yêu cầu:**

1. Phân biệt owner của reader, JDBC connection, HTTP client, page response, checkpoint và published output.
2. Thiết kế API `CloseableIterator<T>` có close contract phù hợp từng nguồn.
3. Với JDBC, xây factory dọn mọi resources đã mở nếu prepare/executeQuery fail.
4. Với CSV, quyết định nên trả raw lines, parsed records hay callback-scoped processor; xử lý quoted newlines bằng parser phù hợp.
5. Với REST pagination, không xem polling timeout là EOF; có cancellation và retry horizon.
6. Viết vòng lặp đọc 100 records rồi break; chứng minh reader/cursor vẫn được đóng.
7. Viết phiên bản Stream với `onClose`; chứng minh `limit(1)` và `findFirst` không tự kích hoạt handler khi thiếu TWR.
8. Implement `FilteringIterator` có lookahead, kiểm tra gọi `hasNext()` lặp nhiều lần không mất phần tử.
9. Tạo adapter `mapOwned` truyền close qua nhiều tầng parse/normalize.
10. Viết test nguyên nhân chính là parser error và close cũng lỗi; xác minh suppressed exception.
11. Thiết kế giới hạn batch records **và** bytes/inflight requests.
12. Nếu worker bị cancel trong `ResultSet.next()`, nêu timeout/cancel API và cách xử lý transaction không rõ trạng thái.
13. Khi một payment sink đã commit nhưng source checkpoint chưa ghi, giải thích vì sao close/reopen iterator không bảo vệ khỏi duplicate.
14. Sau rebalance, đảm bảo owner cũ đóng resources của mình nhưng không xóa checkpoint/state của owner mới.
15. Lập dashboard đo open handles, pool in-use, close failures, early exits, source lag và pending effects.
16. Kiểm thử 70 tình huống mục 20 hoặc chọn ít nhất một case đại diện ở mỗi failure boundary.
17. Chứng minh output report vẫn đúng khi nguồn được đọc lại từ cùng snapshot sau process crash.
18. So sánh chi phí materialize 2 triệu records thành List với stream processing bounded.

### 21.1. Gợi ý cấu trúc API

~~~java
// Một hợp đồng cho file-based source:
interface CloseableIterator<T>
        extends java.util.Iterator<T>, AutoCloseable {
    @Override
    void close() throws java.io.IOException;
}

// Một factory giữ đúng ownership:
CloseableIterator<String> openFileRows(Path path)
        throws IOException;

// Một stage không nắm quyền sở hữu source:
void aggregate(
    CloseableIterator<String> borrowedRows,
    SummarySink sink);

// Một stage quản lý toàn scope:
void runSnapshot(Path input, SummarySink sink)
        throws Exception {
    try (CloseableIterator<String> rows =
            openFileRows(input)) {
        aggregate(rows, sink);
    }
}
~~~

Đây là **bản phác thảo API** cần đặt trong class, khai báo/import `Path`, `IOException`, `SummarySink` và implementations tương ứng. Tránh để `aggregate` đóng một borrowed source; chính `runSnapshot` sở hữu và đóng nó.

### 21.2. Hướng dẫn đo kết quả

Đối với nguồn hữu hạn có snapshot ổn định, đối chiếu:

- Số source occurrences.
- Số records hợp lệ/không hợp lệ, duplicate và conflict theo business identity.
- Tổng tiền theo currency/customer/window khi có xử lý aggregation.
- Những output đã commit và pending; không đồng nhất `next()` với sink commit.
- Số resource mở ở đầu/cuối sau grace deadline.
- Số lần close, close failures và suppressed error.
- Thời gian/nguồn tiêu thụ khi early exit so với full scan.
- Khả năng restart/replay sau kill -9 và nhận diện output idempotent.

### 21.3. Câu hỏi thảo luận

**Một iterator đã trả `false` thì có phải chắc chắn đã đóng?** Không. `Iterator` không có close contract; adapter có thể tự close-on-EOF hoặc không. Caller vẫn cần hợp đồng rõ và TWR nếu có external resource.

**Một Stream đã gọi `count()` thì reader có đóng không?** Không mặc nhiên. Với `Files.lines`, phải close Stream.

**Có nên tự đóng reader ở `hasNext()` khi hết nguồn?** Có thể như một phòng vệ, nhưng không thay thế TWR do các đường dừng sớm. Auto-close cần idempotent và không che lỗi đọc.

**Có nên trả `List<T>` thay vì iterator cho dễ quản lý?** Khi tập dữ liệu đủ nhỏ và có hạn mức, materialize rồi đóng nguồn trước return là hợp lý. Với nguồn lớn/vô hạn thì cần iterator/stream có close và backpressure.

**Đóng JDBC cursor có phải rollback transaction không?** Không được suy thế. Transaction outcome phải được quản lý riêng theo JDBC/driver và yêu cầu nghiệp vụ.

## 22. Checklist triển khai nguồn có tài nguyên bọc bằng bộ duyệt

- [ ] Đã phân biệt bộ duyệt trên Collection thuần và bộ duyệt giữ file, socket, JDBC hoặc subscription.
- [ ] API chỉ ra rõ nguồn **owned**, **borrowed** hay **transferred**.
- [ ] Không trả iterator lazy ra ngoài `try-with-resources` đã đóng nguồn.
- [ ] Không trả `Iterator<T>` thuần nếu caller bắt buộc phải đóng nguồn mà không có đường đóng khác.
- [ ] Với resource-backed Iterator, có `AutoCloseable`/factory/callback scope được tài liệu hóa.
- [ ] Các readers/streams/cursors do task sở hữu được đóng trong TWR.
- [ ] `hasNext()` có lookahead chính xác, không bỏ record khi bị gọi nhiều lần.
- [ ] `next()` ném `NoSuchElementException` sau EOF, không trả null giả.
- [ ] I/O error được propagate, không biến thành EOF sạch.
- [ ] Early break, return, short-circuit, validation error và cancel đều đi qua close path.
- [ ] `close()` được thiết kế idempotent ở mức cần thiết và báo rõ close failures.
- [ ] Primary exception không bị cleanup failure che; suppressed được ghi lại.
- [ ] Factory acquisition failure có cleanup các resources đã mở.
- [ ] Wrapper map/filter/flat transform chuyển tiếp ownership và close đúng.
- [ ] Không đóng shared client/DataSource chỉ vì một iterator/task kết thúc.
- [ ] `Files.lines`, `Files.walk/list/find` và `DirectoryStream` được đóng đúng.
- [ ] `Scanner` đóng nguồn đúng phạm vi, tránh vô tình đóng shared `System.in`.
- [ ] `StreamSupport` adapter có `onClose` nếu upstream resource-owning.
- [ ] Caller thực sự gọi `Stream.close()` qua TWR; không coi terminal op là close.
- [ ] Không dùng một cursor single-use cho nhiều threads/nodes.
- [ ] JDBC quản lý ResultSet, Statement và Connection theo thứ tự và transaction rõ.
- [ ] Fetch size chỉ được coi là hint, không phải checkpoint hay durable commit.
- [ ] Batch bounded theo records, bytes, inflight requests và group cardinality.
- [ ] Cancellation có stop-intake, timeout/cancel API và recovery path khi I/O đang block.
- [ ] Không coi Future.cancel/Thread.interrupt là rollback của remote side effect.
- [ ] Streaming không chờ EOF vô hạn để đóng subscription khi job bị hủy.
- [ ] Source offset/checkpoint không tiến khi downstream chưa durable theo contract.
- [ ] Replay sau crash có idempotent sink hoặc giao thức phù hợp.
- [ ] Khi rebalance, iterator local đóng nhưng shared checkpoint/window state được giữ cho owner mới.
- [ ] Không xóa manifest/output đã commit khi đóng source reader.
- [ ] Đã kiểm thử EOF, early exit, repeated hasNext, read/close errors, cancellation và pool exhaustion.
- [ ] Có metrics open handles, close failures, leaked cursors và pending source records.
- [ ] Có fault injection cho crash sau sink commit trước source checkpoint.
- [ ] Đã đối soát counts, event IDs và output khi retry từ snapshot authoritative.

**Kết luận:** **Đóng tài nguyên của nguồn dữ liệu được bọc bằng bộ duyệt** là trách nhiệm về **ownership và vòng đời**, không phải một tác dụng tự động của `Iterator.hasNext()`, `Iterable`, enhanced for hay terminal operation của Stream. Với Java 17, có thể dùng `try-with-resources`, `CloseableIterator`, `Files.lines`, `DirectoryStream`, JDBC resource scopes và `Stream.onClose` để bảo đảm file/cursor được giải phóng ngay cả khi dừng sớm hoặc lỗi. Trong DATA_PROCESSING, giải pháp đúng còn phải tách **đóng tài nguyên** khỏi **checkpoint, transaction và publication**: nguồn được đóng đúng hạn, nhưng dữ liệu chưa commit vẫn có thể replay, output đã commit không bị xóa nhầm và worker mới có thể phục hồi state sau crash/rebalance. Đo kiểm đồng thời **kết quả dữ liệu, resource safety và recovery behavior** mới đủ để vận hành pipeline batch, streaming hoặc phân tán đáng tin cậy.
