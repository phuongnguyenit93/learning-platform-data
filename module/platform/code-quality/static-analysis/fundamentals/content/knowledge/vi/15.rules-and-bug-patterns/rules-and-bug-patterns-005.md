# Rò rỉ tài nguyên, trạng thái vòng đời và thao tác sai thứ tự

Java có thể biên dịch thành công nhưng vẫn quản lý tài nguyên sai cách: mở file mà không đóng, dùng stream sau khi đóng, giữ khóa khi gặp ngoại lệ, hoặc thực hiện các thao tác JDBC không đúng thứ tự. Những lỗi này thường không thể phát hiện bằng cách chỉ tìm từ khóa `close()`, `commit()` hay `unlock()`. Công cụ phân tích tĩnh cần hiểu **trạng thái của tài nguyên tại từng điểm chương trình**, **đường đi thực thi** và **ai có trách nhiệm quản lý tài nguyên**.

Bài học thuộc chương **Luật và mẫu lỗi** trong mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Qua ví dụ Java, chúng ta học cách nhận diện *resource leak* (rò rỉ tài nguyên), *typestate violation* (vi phạm trạng thái vòng đời) và *protocol/order violation* (thao tác sai thứ tự). Những kiến thức này giúp đọc cảnh báo, xác định false positive và áp dụng phân tích nguồn/bytecode trong IDE, build, CI.

## 1. Ba loại lỗi cần phân biệt

| Loại lỗi | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Resource leak** | Có đường rời phạm vi sở hữu mà tài nguyên chưa được đóng hoặc chuyển giao đúng không? | `InputStream` mở rồi phương thức `return` sớm. |
| **Use-after-close** | Có thao tác sử dụng resource khi nó đã ở trạng thái không còn cho phép sử dụng? | Gọi `read()` trên `FileInputStream` đã đóng. |
| **Sai thứ tự/protocol** | Có bỏ qua bước bắt buộc hoặc gọi thao tác không đúng pha? | `unlock()` khi chưa giữ khóa; dùng `ResultSet` sau khi đóng `Statement`. |

Đóng quá sớm để tránh rò rỉ có thể lại tạo **use-after-close**. Một phép sửa tốt phải bảo đảm **đúng vòng đời và quyền sở hữu**, chứ không chỉ bổ sung lời gọi `close()`.

Tài nguyên có thể là file, socket, reader, writer, channel, `Connection`, `Statement`, `ResultSet`, khóa, transaction hoặc đối tượng có giao thức quản lý riêng. Không phải mọi tài nguyên đều triển khai `AutoCloseable`; ví dụ `java.util.concurrent.locks.Lock` dùng `lock()/unlock()`.

## 2. Phân tích một ví dụ rò rỉ tài nguyên

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static int readUnsafe(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    int value = in.read();
    in.close();
    return value;
}
~~~

Người đọc có thể nghĩ phương thức an toàn vì đã thấy `in.close()`. Nhưng `in.read()` có thể ném `IOException`, khiến luồng điều khiển thoát ngay và **bỏ qua `close()`**.

~~~mermaid
flowchart TD
    E([Entry]) --> O["open: newInputStream"]
    O --> R{"read()"}
    R -->|Thành công| C["close()"]
    R -->|IOException| X["Exceptional exit"]
    C --> N["return value"]
~~~

Ở đường exception, tài nguyên đã mở thành công nhưng chưa được cleanup. Đó là **potential resource leak** theo phạm vi sở hữu của phương thức.

Cách viết an toàn hơn:

~~~java
static int readSafely(Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        return in.read();
    }
}
~~~

`try-with-resources` cố gắng gọi `close()` khi rời phần thân `try`, kể cả đường `return` và ngoại lệ. **Không nên tuyên bố rằng `close()` luôn thành công**: thao tác đóng có thể tự ném exception, và tình trạng resource sau lỗi đóng phụ thuộc API.

### Những cạnh CFG phải tính

Một bộ phân tích đúng không chỉ đi theo những dòng viết liên tiếp mà phải xét:

- `return` sớm trong các nhánh.
- Lời gọi có thể `throw` dù source không viết `throw` tường minh.
- `break` và `continue` trong vòng lặp.
- `catch`, `finally` và việc cleanup cũng có thể ném exception.
- Đường kết thúc bình thường so với đường ngoại lệ.

Nếu detector bỏ các cạnh bất thường, nó có thể phát sinh **false negative**: thấy lời gọi `close` nhưng bỏ sót một đường chưa đóng.

## 3. Typestate: mô hình hóa trạng thái vòng đời

**Typestate analysis** theo dõi trạng thái hợp lệ của đối tượng chứ không chỉ kiểu khai báo. Một mô hình đơn giản cho file stream:

~~~text
UNACQUIRED  --open thành công--> OPEN
OPEN        --read thành công--> OPEN
OPEN        --close thành công--> CLOSED
CLOSED      --read()--> INVALID_USE
OPEN        --rời phạm vi sở hữu--> POSSIBLE_LEAK
OPEN        --bàn giao sở hữu--> TRANSFERRED
~~~

~~~mermaid
flowchart LR
    A["Chưa có"] -->|open| B["OPEN"]
    B -->|read/write| B
    B -->|close| C["CLOSED"]
    C -->|read| D["Sai trạng thái"]
    B -->|thoát không cleanup| E["Possible leak"]
    B -->|chuyển ownership| F["TRANSFERRED"]
~~~

Đây là **mô hình học thuật**, không phải tất cả trạng thái của `InputStream` hay các API khác. Ví dụ, kết nối mạng có thể có `CONNECTING`, `CONNECTED` và `SHUTDOWN`; transaction có thể có pha hoạt động, commit, rollback. Một model tốt phải phù hợp với hợp đồng API thực tế.

**TRANSFERRED** có nghĩa trách nhiệm cleanup được chuyển cho thành phần khác theo contract. Nó không có nghĩa resource đã đóng.

### Điều kiện cần khi phát finding

| Thao tác | Fact cần biết | Cảnh báo khi nào? |
| --- | --- | --- |
| `read()` | Resource có thể đã `CLOSED`? | Khi có đường đọc sai trạng thái theo API. |
| `close()` | Resource nào được đóng, có alias không? | Khi vi phạm contract, ví dụ owner sai hoặc thao tác đóng bất hợp lệ. |
| `return` | Có chuyển ownership rõ ràng không? | Có thể báo leak nếu rời phạm vi mà trách nhiệm chưa được xử lý. |
| Exceptional exit | Resource nào đang thuộc sở hữu? | Có thể báo leak nếu còn `OPEN`. |
| `commit()` | Transaction đang ở pha nào? | Có thể báo protocol violation nếu không hợp lệ theo contract. |

Đếm số `close()` không đủ để suy ra bất kỳ kết luận nào trong bảng.

## 4. Nhánh rẽ: có close nhưng vẫn leak

~~~java
static String load(Path path, boolean skip) throws IOException {
    java.io.BufferedReader reader = Files.newBufferedReader(path);

    if (skip) {
        return "skipped";
    }

    String line = reader.readLine();
    reader.close();
    return line;
}
~~~

| Đường đi | Trạng thái reader khi thoát | Kết luận |
| --- | --- | --- |
| `skip == true` | `OPEN` | Leak do return sớm. |
| `skip == false`, đọc và đóng thành công | `CLOSED` | Đường bình thường đã cleanup. |
| `readLine()` ném exception | `OPEN` | Leak trên đường ngoại lệ. |
| `close()` thất bại | Chưa chắc cleanup hoàn tất | Cần model hợp đồng của reader. |

Sửa bằng cách đặt toàn bộ thao tác sau mở resource trong khối `try-with-resources`:

~~~java
static String loadSafe(Path path, boolean skip) throws IOException {
    try (java.io.BufferedReader reader =
             Files.newBufferedReader(path)) {
        if (skip) {
            return "skipped";
        }
        return reader.readLine();
    }
}
~~~

### Gộp trạng thái từ hai nhánh

~~~java
static int maybeClosed(InputStream in, boolean stop) throws IOException {
    if (stop) {
        in.close();
    }
    return in.read();
}
~~~

Một phân tích tiến có thể gán:

~~~text
Nhánh stop=true:  CLOSED
Nhánh stop=false: OPEN
Join:              {OPEN, CLOSED}
~~~

Tại `in.read()`, tập fact chứa `CLOSED` nên có **đường dùng sai trạng thái** đối với stream có hợp đồng cấm đọc sau close.

Nhưng không được báo **resource leak** tại `maybeClosed` chỉ vì có đường `OPEN`: phương thức nhận `in` từ caller, và caller có thể vẫn giữ ownership. **Ownership** là một điều kiện khác với **typestate**.

## 5. Sử dụng sau khi đóng và sai thứ tự

~~~java
static int readAfterClose(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    in.close();
    return in.read(); // Sai với file stream đã đóng
}
~~~

Trình tự trạng thái là `UNACQUIRED → OPEN → CLOSED → read()`, tức `read()` được gọi khi tài nguyên không còn hợp lệ.

Việc một reference còn tồn tại trong scope **không chứng minh** object còn OPEN. Nếu một alias khác đã đóng object, cùng lỗi vẫn xảy ra:

~~~java
static int aliasedClose(Path path) throws IOException {
    InputStream first = Files.newInputStream(path);
    InputStream second = first;
    second.close();
    return first.read(); // first và second trỏ cùng object
}
~~~

Một phân tích không theo dõi **alias/points-to** có thể bỏ sót cảnh báo vì thấy tên biến gọi `close` khác tên biến gọi `read`.

**Không phải mọi lời gọi `close()` hai lần đều sai.** Một số implementation chấp nhận đóng lặp (*idempotent*); `AutoCloseable.close()` không bảo đảm tất cả tài nguyên đều idempotent. Quy tắc double-close cần biết **loại resource và contract cụ thể**.

## 6. Khởi tạo nhiều tài nguyên: đóng thiếu khi mở dở dang

~~~java
static int readTwo(Path a, Path b) throws IOException {
    InputStream first = Files.newInputStream(a);
    InputStream second = Files.newInputStream(b);

    try {
        return first.read() + second.read();
    } finally {
        first.close();
        second.close();
    }
}
~~~

Đoạn mã này có hai điểm yếu:

1. Nếu mở `second` ném `IOException` thì chương trình **chưa vào `try`**: `first` chưa được đóng.
2. Nếu `first.close()` ném exception trong `finally` thì `second.close()` có thể không được thực hiện.

Sử dụng:

~~~java
static int readTwoSafe(Path a, Path b) throws IOException {
    try (InputStream first = Files.newInputStream(a);
         InputStream second = Files.newInputStream(b)) {
        return first.read() + second.read();
    }
}
~~~

`try-with-resources` đóng những resource khởi tạo thành công theo **thứ tự ngược** với thứ tự khai báo. Nếu khởi tạo resource sau thất bại, resource trước đó đã khởi tạo thành công vẫn được cleanup.

### Primary và suppressed exceptions

Nếu phần thân `try` ném exception rồi `close()` cũng ném, Java giữ exception từ body làm **primary exception**, đồng thời có thể lưu các lỗi khi đóng trong `getSuppressed()`. Điều này giúp không làm mất nguyên nhân gốc khi cleanup cũng gặp lỗi.

Việc đóng không thành công vẫn cần được quan sát và xử lý theo nhu cầu ứng dụng; cấu trúc ngôn ngữ không thể bảo đảm tài nguyên hệ điều hành chắc chắn được giải phóng trong mọi tình huống.

## 7. JDBC có các tài nguyên phụ thuộc nhau

Một truy vấn JDBC có thể mở nhiều đối tượng:

~~~text
Connection
  -> PreparedStatement
       -> ResultSet
~~~

Ví dụ:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

static String findName(DataSource source, long id)
        throws SQLException {
    try (Connection connection = source.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "SELECT name FROM users WHERE id = ?")) {

        statement.setLong(1, id);
        try (ResultSet rows = statement.executeQuery()) {
            return rows.next() ? rows.getString("name") : null;
        }
    }
}
~~~

`ResultSet` được đóng trước `PreparedStatement`, còn `Connection` được đóng sau cùng. Những resource này có **mối quan hệ sở hữu/phụ thuộc**; nếu statement đóng khi resultset còn được sử dụng, ta có thể gặp lỗi lifecycle.

Ví dụ sai thứ tự:

~~~java
ResultSet rows;
try (PreparedStatement statement =
         connection.prepareStatement("SELECT name FROM users")) {
    rows = statement.executeQuery();
}
rows.next(); // statement liên quan đã bị đóng
~~~

Đây là fragment giả định `connection` được quản lý ở nơi khác. Tham chiếu `rows` tồn tại, nhưng `ResultSet` gắn với statement đã đóng không còn trạng thái hợp lệ để tiếp tục sử dụng theo hợp đồng JDBC thông thường.

**Không nên dùng mỗi tên method `close` để suy cascade ownership.** Model JDBC cần biết quan hệ giữa `Connection`, `Statement`, `ResultSet`, và quy tắc đóng của từng object.

## 8. Transaction: protocol có nhiều trạng thái

Quản lý transaction không chỉ là đóng connection. Khi tắt auto-commit, cần xác định lúc nào cập nhật thành công, khi nào commit, và xử lý lỗi ra sao.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

static void insertUser(DataSource source, String name)
        throws SQLException {
    try (Connection connection = source.getConnection()) {
        connection.setAutoCommit(false);

        try {
            try (PreparedStatement statement =
                     connection.prepareStatement(
                         "INSERT INTO users(name) VALUES (?)")) {
                statement.setString(1, name);
                statement.executeUpdate();
            }

            connection.commit();
        } catch (SQLException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

Trong ví dụ:

- `commit()` chỉ được gọi sau khi phần thao tác SQL kết thúc theo đường bình thường.
- Khi nhận `SQLException`, code **cố gắng rollback** trước khi truyền exception.
- `rollback()` cũng có thể thất bại, nên lỗi rollback được giữ lại như suppressed exception.
- `PreparedStatement` và `Connection` vẫn được quản lý theo `try-with-resources`.

**Phạm vi minh họa:** Code chưa bao phủ mọi `RuntimeException`, cách hoàn tác khi commit thất bại, chính sách auto-commit của connection pool hay transaction manager. Trong production phải tôn trọng contract thực tế; **không mặc định `Connection.close()` thay thế được việc rollback rõ ràng**.

### Một vài lỗi thứ tự của transaction

| Mẫu lỗi | Điều công cụ cần biết |
| --- | --- |
| `commit` trước khi hoàn tất những thao tác cần thuộc cùng transaction | Ranh giới transaction và thứ tự câu lệnh. |
| Thoát sau lỗi SQL mà không rollback theo policy | Trạng thái transaction, đường exception, framework quản lý. |
| `commit` hay `rollback` sau khi Connection không còn hợp lệ | Typestate của connection và transaction. |
| Thao tác SQL sau khi connection đóng | Tình trạng object và các alias. |

Trong môi trường transaction-managed, framework có thể sở hữu việc commit/rollback. Một rule ép mọi phương thức ứng dụng gọi `commit` sẽ báo thừa.

## 9. Khóa: quản lý bằng lock/unlock thay vì close

~~~java
import java.util.concurrent.locks.Lock;

static void updateSafe(Lock lock, Runnable action) {
    lock.lock();
    try {
        action.run();
    } finally {
        lock.unlock();
    }
}
~~~

`finally` giúp cố gắng giải phóng quyền giữ khóa ngay cả khi `action.run()` ném exception.

Mẫu sai:

~~~java
static void updateUnsafe(Lock lock, Runnable action) {
    lock.lock();
    action.run(); // Có thể ném exception
    lock.unlock();
}
~~~

Nếu `action.run()` ném exception, lệnh `unlock()` bị bỏ qua. Một detector có thể coi `lock()` chuyển sang `HELD`, `unlock()` chuyển sang `RELEASED`, và rời phạm vi khi còn `HELD` là nguy cơ.

Với `ReentrantLock`, thread có thể giữ khóa nhiều lần; số lần `unlock` phải phù hợp với hold count. Nếu thread gọi `unlock` khi không sở hữu lock, `IllegalMonitorStateException` có thể xảy ra. Vì vậy model nhị phân `HELD/NOT_HELD` đôi khi chưa đủ.

**Lock không phải AutoCloseable theo interface `Lock`**. Mẫu xử lý thích hợp ở đây là `try/finally`; không thể dùng `try-with-resources` cho một `Lock` bất kỳ nếu không có wrapper cung cấp contract đó.

## 10. Những protocol theo pha khác

Một số API bắt buộc thao tác theo thứ tự, dù không giống `open/close`:

~~~java
import java.io.IOException;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

static void writeEntry(ZipOutputStream zip) throws IOException {
    zip.putNextEntry(new ZipEntry("notes.txt"));
    zip.write(new byte[] {65, 66});
    zip.closeEntry();
}
~~~

Với `ZipOutputStream`, thứ tự liên quan đến entry là **mở entry → ghi dữ liệu entry → kết thúc entry**. Mô hình sai thứ tự có thể biểu diễn:

~~~text
CREATED -> ENTRY_OPEN -> ENTRY_CLOSED
~~~

Những API tương tự có thể yêu cầu `configure → start → stop` hoặc `begin → commit/rollback`. Typestate tổng quát hóa từ “tài nguyên còn mở không?” sang **“thao tác này được phép ở pha hiện tại không?”**.

Không có một FSM duy nhất cho mọi API: `ResultSet`, `Connection`, lock, archive và thread pool có ngữ nghĩa khác nhau. Một rule chính xác cần **model riêng cho từng giao thức**.

## 11. Phân tích dữ liệu cho luật typestate

Với CFG, công cụ có thể lưu các tập trạng thái ở trước và sau mỗi basic block:

~~~text
IN[B]  = MERGE(OUT[P] của các predecessor P)
OUT[B] = TRANSFER_B(IN[B])
~~~

Một miền trừu tượng minh họa:

~~~text
States = {UNACQUIRED, OPEN, CLOSED, TRANSFERRED}
Fact   = một tập con của States
~~~

Ở điểm nhập nhánh:

~~~text
Nhánh true:  {CLOSED}
Nhánh false: {OPEN}
Join:         {OPEN, CLOSED}
~~~

Sau join, `read()` có thể bị cảnh báo nếu luật phát hiện **có đường** đến lúc dùng mà trạng thái resource là `CLOSED`. Ở điểm thoát của owner, có thể báo leak nếu tập trạng thái chứa `OPEN` và chưa chuyển giao ownership.

Một công thức transfer đơn giản:

~~~text
open thành công:  UNACQUIRED -> OPEN
read thành công:  OPEN -> OPEN
close thành công: OPEN -> CLOSED
read khi CLOSED:  INVALID_USE
~~~

Đây chỉ là **mô hình trên đường thành công**. Với phép đóng có thể ném, công cụ cần thêm đường ngoại lệ và thông tin trạng thái sau lỗi đóng. Muốn chứng minh “mọi đường đều đóng”, phải phân biệt thuộc tính **may** và **must**, chứ không chỉ lấy hợp tập rồi suy tùy ý.

## 12. Vòng lặp, worklist và điểm cố định

Một đường dùng sai trạng thái có thể cần **ít nhất hai lượt vòng lặp**:

~~~java
static void readMany(InputStream in, int count)
        throws IOException {
    for (int i = 0; i < count; i++) {
        in.read();
        if (i == 0) {
            in.close();
        }
    }
}
~~~

Giả sử `in` ban đầu mở. Với `count >= 2`:

1. Lượt đầu `read()` thành công, rồi `close()` chuyển trạng thái sang `CLOSED`.
2. Cạnh quay lại mang fact `CLOSED` về đầu vòng.
3. Lượt sau gọi `read()` trên resource đã đóng.

Nếu chỉ xét thân vòng một lần mà không truyền fact qua **back edge**, analyzer có thể bỏ sót lỗi. **Worklist** cập nhật các nút khi `IN/OUT` thay đổi và tính tới **fixed point**. Số lần worklist chạy không tương ứng với số lượt vòng lặp Java.

Với miền typestate hữu hạn và phép gộp đơn điệu phù hợp, việc tính điểm cố định có thể hội tụ sau một số bước hữu hạn. Những mô hình chi tiết hơn như số lần giữ khóa hoặc protocol vô hạn có thể cần xấp xỉ và chiến lược hội tụ khác.

## 13. Ownership: đóng ở đâu mới đúng?

Xét factory:

~~~java
static InputStream open(Path path) throws IOException {
    return Files.newInputStream(path);
}
~~~

Method **trả resource cho caller**. Đó có thể là **chuyển ownership hợp lệ**, không phải leak tại `open`:

~~~java
try (InputStream in = open(path)) {
    System.out.println(in.read());
}
~~~

Ngược lại, hàm mượn resource:

~~~java
static int firstByte(InputStream borrowed) throws IOException {
    return borrowed.read();
}
~~~

Có thể không nên đóng `borrowed` vì caller còn sử dụng. Quy tắc “hễ nhận AutoCloseable là phải close” sẽ phá contract API.

| Ownership | Trách nhiệm thường gặp |
| --- | --- |
| **Owned/local** | Method mở và dùng toàn bộ, cần cleanup khi hoàn tất. |
| **Borrowed** | Caller hoặc owner ban đầu quản lý; callee dùng nhưng không tự ý đóng. |
| **Transferred** | Resource hoặc quyền cleanup chuyển sang caller/owner mới. |
| **Framework-managed** | Pool, container hoặc transaction manager điều phối vòng đời. |
| **Shared** | Cần hợp đồng cụ thể: tham chiếu nào có quyền đóng, lúc nào? |

Công cụ phân tích cần **summary liên phương thức** để biết helper nào đóng resource, method nào trả alias, và nơi nào chuyển trách nhiệm. Annotation thuộc một hệ sinh thái cụ thể (ví dụ `@MustBeClosed` của Error Prone) có thể hỗ trợ checker tương thích, nhưng không tự thay đổi hành vi JVM.

### Cleanup qua một helper

~~~java
static void release(InputStream in) throws IOException {
    in.close();
}

static void process(InputStream in) throws IOException {
    int value = in.read();
    release(in);
}
~~~

Nếu checker không đi vào `release` hoặc thiếu summary, nó có thể tưởng `in` không được đóng. Tuy nhiên, **việc `process` có trách nhiệm đóng tham số hay không vẫn phụ thuộc ownership contract**. Không có đủ thông tin để tự động kết luận leak hay an toàn chỉ từ `release`.

## 14. Alias và phân tích liên phương thức

Hai biến có thể trỏ cùng object:

~~~java
InputStream a = Files.newInputStream(path);
InputStream b = a;
b.close();
a.read();
~~~

`a` và `b` **must-alias** trong đoạn code này; phép `close` qua `b` ảnh hưởng đến `a`. Với tham chiếu **may-alias**, một phép `close` có thể tác động đến nhiều object trừu tượng; công cụ có thể cần **weak update** giữ cả khả năng `OPEN` và `CLOSED`.

Điều này dẫn đến hai nguồn sai lệch:

- **False negative** khi bộ phân tích bỏ sót alias: không biết resource dùng sau đã bị đóng qua reference khác.
- **False positive** khi nhiều đối tượng độc lập bị gộp thành một vị trí trừu tượng và việc đóng một object bị quy cho object khác.

Cần cân bằng flow sensitivity, points-to, field sensitivity và context sensitivity theo phạm vi và chi phí của rule. Một **summary** có thể mô tả `close(resource)` chuyển typestate của đối tượng mà tham số trỏ tới, trong khi một lời gọi không rõ hiệu ứng có thể phải được xấp xỉ bảo thủ.

## 15. Callback bất đồng bộ: tài nguyên được đóng quá sớm

~~~java
import java.util.concurrent.Executor;

static void scheduleRead(Executor executor, Path path)
        throws IOException {
    InputStream in = Files.newInputStream(path);

    try (in) { // Java 9+, biến effectively final
        executor.execute(() -> {
            try {
                System.out.println(in.read());
            } catch (IOException e) {
                throw new java.io.UncheckedIOException(e);
            }
        });
    }
}
~~~

Với executor chạy task bất đồng bộ, method có thể rời `try` và đóng `in` **trước lúc callback đọc**. Nếu executor thực thi task ngay trong lời gọi, thứ tự lại khác. Interface `Executor` **không bảo đảm** tất cả implementation đều bất đồng bộ hay đều hoàn tất trước khi `execute` trả về.

Sửa theo hướng mỗi task **sở hữu resource do chính nó mở và đóng**:

~~~java
static void scheduleReadSafe(Executor executor, Path path) {
    executor.execute(() -> {
        try (InputStream in = Files.newInputStream(path)) {
            System.out.println(in.read());
        } catch (IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    });
}
~~~

Cách này loại bỏ tình huống task chưa chạy phải dùng resource đã được caller đóng. Vẫn cần xét tình trạng executor từ chối task, exception và lifecycle của chính executor.

Để phát hiện lỗi callback, analyzer cần mô hình **closure capture**, escape của `in` và quan hệ thực thi giữa `execute`, `close` và `read`.

## 16. False positive và false negative

### False positive: chuyển ownership đúng

Một method trả resource mới được quản lý đúng ở caller; checker chỉ thấy `open → return` và báo leak tại callee. Nếu contract thật chuyển ownership cho caller, cảnh báo đó có thể sai.

### False positive: framework cleanup

Tài nguyên được trả về pool qua `resourceManager.release(resource)`, nhưng checker không biết `release` đã thực hiện cleanup. Chỉ tìm `resource.close()` trực tiếp có thể tạo báo thừa.

### False negative: bỏ qua exceptional edge

Analyzer chỉ đi theo `open → use → close`, bỏ đường `use` ném exception. Một leak vẫn có thể tồn tại khi caller rời method mà không đóng.

### False negative: thiếu model callback

Task đọc tài nguyên sau lúc method bên ngoài đã đóng, nhưng checker không đi theo `Executor.execute` đến lambda; use-after-close có thể không được báo.

### Không phải UNKNOWN là an toàn

Khi gặp thư viện không có thân, reflection, dynamic proxy hoặc timeout, một công cụ có thể không chứng minh được trạng thái. **Không tìm thấy finding** không đồng nghĩa đã chứng minh mọi resource đều được quản lý đúng. Khi bộ phân tích cần báo bảo thủ, có thể xuất hiện cảnh báo cần triage thay vì nhân chứng lỗi cụ thể.

## 17. Quy trình đọc finding trong IDE hoặc CI

Khi nhận cảnh báo rò rỉ tài nguyên, use-after-close, missing unlock hay transaction misuse:

1. **Xác định loại resource và contract API:** phép mở, phép dùng, cleanup và trạng thái hợp lệ là gì?
2. **Xác định owner:** resource được tạo cục bộ, mượn từ caller hay được framework quản lý?
3. **Vẽ đường CFG:** nhánh `return`, exceptional exit, vòng lặp, `finally`, cleanup.
4. **Lần typestate:** ghi `OPEN`, `CLOSED`, `MAYBE_CLOSED` hoặc các trạng thái đặc thù.
5. **Xem alias:** reference nào khác có thể đóng hoặc dùng cùng object?
6. **Kiểm tra helper/callback:** có summary, contract và call graph để giải thích hành vi không?
7. **Xét tính khả thi:** có đầu vào hoặc lịch task nào thực hiện được đường lỗi không?
8. **Sửa tại ownership boundary:** `try-with-resources`, `try/finally`, xử lý transaction hoặc thay đổi thiết kế task.
9. **Kiểm chứng:** chạy lại phân tích và kiểm thử đường bình thường, exception, callback khi thích hợp.
10. **Suppress có căn cứ:** chỉ sau khi đã xác minh false positive hoặc giới hạn model cụ thể.

Một finding minh họa:

~~~text
Rule: Potential resource leak
Location: load(), early return
Resource: BufferedReader from Files.newBufferedReader(path)
Path:
    open succeeds -> skip == true -> return
State at owner exit: OPEN
Fix:
    Put acquisition and all returns inside try-with-resources
~~~

Đây là định dạng giảng dạy, không phải output của một analyzer cụ thể.

### Khi tích hợp IDE, build, CI

- Thống nhất **JDK, classpath, phiên bản analyzer, rule và thư viện model** để kết quả có thể so sánh.
- Đừng coi tổng số warning giảm là chất lượng tốt hơn nếu thay đổi do timeout hoặc thiếu coverage.
- Bổ sung contract ownership và summary cho API nội bộ nhiều người dùng.
- Ưu tiên cảnh báo có trace hoặc bằng chứng đường đi rõ ràng.
- Kiểm thử trường hợp thất bại mở file, lỗi đọc/đóng, exception ở callback và giao dịch lỗi.

## 18. Những nhầm lẫn cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Có `close()` ở cuối method nên không thể leak.” | Exception hoặc `return` sớm có thể bỏ qua cleanup. |
| “Mọi method nhận stream đều phải đóng.” | Có thể chỉ mượn; caller vẫn sở hữu. |
| “Trả stream luôn là leak.” | Có thể chuyển ownership hợp lệ cho caller. |
| “Gọi `close()` hai lần luôn sai.” | Phụ thuộc contract của resource cụ thể. |
| “Reference còn trong scope nghĩa là resource còn mở.” | Alias khác có thể đã đóng cùng object. |
| “`try-with-resources` ngăn mọi exception.” | `close` và body vẫn có thể ném exception; có suppressed exception. |
| “Đóng JDBC Connection là transaction luôn đúng.” | Cần chính sách commit/rollback và transaction manager. |
| “`unlock()` có mặt thì không thể mất khóa.” | Có thể không chạy trên đường exception. |
| “`Executor.execute` luôn chạy xong trước khi trả.” | Tùy implementation; có thể chạy bất đồng bộ. |
| “Typestate chỉ hữu ích cho file.” | Còn JDBC, lock, archive, transaction và nhiều API có protocol. |

## 19. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Đường leak bị bỏ sót

~~~java
InputStream in = Files.newInputStream(path);
int value = in.read();
in.close();
return value;
~~~

**Hỏi:** Có đường nào resource chưa được đóng không?

**Đáp án:** Có. Nếu `read()` ném `IOException`, `close()` bị bỏ qua. Dùng `try-with-resources` để cleanup trên cả đường bình thường lẫn ngoại lệ.

### Bài 2. Return sớm

~~~java
BufferedReader r = Files.newBufferedReader(path);
if (skip) return "none";
r.close();
return "done";
~~~

**Đáp án:** Đường `skip == true` rời phương thức khi `r` vẫn `OPEN`; nếu method sở hữu reader thì đó là potential leak.

### Bài 3. Hai tên, một object

~~~java
InputStream a = Files.newInputStream(path);
InputStream b = a;
b.close();
a.read();
~~~

**Đáp án:** `a` và `b` must-alias nên `a.read()` diễn ra sau khi object bị đóng. Với file stream, đây là use-after-close.

### Bài 4. Khởi tạo hai resource

~~~java
InputStream a = Files.newInputStream(p1);
InputStream b = Files.newInputStream(p2);
try {
    use(a, b);
} finally {
    a.close();
    b.close();
}
~~~

**Hỏi:** Nêu hai điểm yếu.

**Đáp án:** Mở `b` có thể ném trước khi vào `try` khiến `a` không được đóng; `a.close()` có thể ném làm `b.close()` không chạy. Dùng khai báo resource trong `try-with-resources`.

### Bài 5. Ownership khi return

~~~java
static InputStream open(Path p) throws IOException {
    return Files.newInputStream(p);
}
~~~

**Đáp án:** Chưa thể khẳng định leak tại callee; contract có thể chuyển quyền đóng cho caller. Cần kiểm tra caller.

### Bài 6. Khóa và exception

~~~java
lock.lock();
action.run();
lock.unlock();
~~~

**Đáp án:** Nếu `action.run()` ném exception, không chạy `unlock()`. Đặt `action.run()` trong `try` và `unlock()` trong `finally`.

### Bài 7. Back edge mang typestate

~~~java
for (int i = 0; i < 2; i++) {
    in.read();
    if (i == 0) in.close();
}
~~~

**Đáp án:** Lượt đầu đọc rồi đóng; lượt thứ hai đọc ở trạng thái `CLOSED`. Phân tích cần truyền trạng thái qua cạnh quay lại và xét thêm lượt lặp.

### Bài 8. Callback chạy sau cleanup

~~~java
try (InputStream in = Files.newInputStream(path)) {
    executor.execute(() -> consume(in));
}
~~~

**Đáp án:** Với executor bất đồng bộ, resource có thể bị đóng trước khi task dùng nó. Cần đổi ownership và lifetime, ví dụ mở/đóng trong task.

### Bài 9. JDBC transaction

**Hỏi:** `Connection.close()` có luôn thay cho `rollback()` không?

**Đáp án:** Không được mặc định như vậy; cần xét JDBC driver, connection pool và transaction manager, cùng chính sách transaction khi gặp lỗi.

### Bài 10. Đóng hai lần

**Hỏi:** Mọi chuỗi `close(); close();` có là bug không?

**Đáp án:** Không. Luật cần biết close có idempotent theo contract resource cụ thể hay không.

### Bài 11. Nhận diện hai nhóm lỗi

**Hỏi:** Resource vẫn OPEN ở owner exit khác gì gọi `read()` khi resource CLOSED?

**Đáp án:** Trường hợp đầu là **potential leak** nếu chưa chuyển ownership hợp lệ; trường hợp sau là **invalid typestate / use-after-close** đối với API không cho phép đọc sau close.

### Bài 12. Helper cleanup

~~~java
resourceManager.release(resource);
return;
~~~

**Đáp án:** Nếu manager chịu trách nhiệm cleanup, không có `resource.close()` trực tiếp chưa chắc là leak. Cần model `release` và ownership hợp lệ.

## 20. Ghi nhớ

**Resource leak**, **use-after-close** và **thao tác sai thứ tự** là ba nhóm bug pattern khác nhau, nhưng đều cần phân tích **trạng thái vòng đời**. Một detector đáng tin phải biết ai sở hữu resource, các phép mở/dùng/đóng đổi typestate thế nào, và những trạng thái ấy đi qua CFG, ngoại lệ, vòng lặp, alias, helper, callback ra sao.

`try-with-resources` và `try/finally` là những cấu trúc giúp thể hiện trách nhiệm cleanup, nhưng không thay thế việc hiểu contract API, lỗi đóng, transaction manager hoặc lịch bất đồng bộ. Khi đọc finding Java trong IDE, build và CI, hãy hỏi: **“Có đường khả thi nào rời phạm vi sở hữu khi tài nguyên vẫn mở, sử dụng đối tượng khi trạng thái không hợp lệ, hoặc gọi một bước trước khi giao thức cho phép không?”** Trả lời câu đó giúp phân biệt lỗi thực, false positive và giới hạn mô hình của công cụ.
