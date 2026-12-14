# Mẫu cần theo dõi dữ liệu hoặc trạng thái qua nhiều lệnh

Một lỗi Java có thể xuất hiện ở **một dòng**, nhưng nguyên nhân nằm ở **nhiều dòng trước đó**. Chẳng hạn, `input.trim()` chỉ gây `NullPointerException` nếu dữ liệu đi tới `input` có thể là `null`; một lời gọi `executeQuery(sql)` chỉ đáng lo về SQL injection nếu dữ liệu chưa tin cậy đã được ghép vào câu SQL; và một stream chưa đóng ở cuối phương thức chỉ đáng báo rò rỉ nếu phương thức **đang sở hữu** stream ấy.

Những mẫu lỗi này không thể nhận diện đáng tin cậy bằng cách tìm một từ khóa hay một cấu trúc cú pháp đơn lẻ. Bộ phân tích phải **theo dõi sự hình thành, lan truyền, thay đổi và kết thúc của dữ liệu hoặc trạng thái qua nhiều lệnh, nhiều nhánh và đôi khi nhiều phương thức**.

Bài này thuộc chương **Luật và mẫu lỗi** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là cách rule phân tích tĩnh dùng **control-flow graph (CFG), data-flow analysis, diễn giải trừu tượng, points-to/alias analysis và call graph** để nhận diện mẫu lỗi trong mã nguồn hoặc bytecode Java; đồng thời giải thích tại sao cảnh báo có thể là false positive và cách đưa kết quả vào IDE, build, CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **rule cục bộ theo cú pháp** với **rule cần theo dõi dữ liệu hoặc trạng thái qua nhiều lệnh**.
2. Đọc và dựng **vết phân tích** từ điểm tạo dữ liệu/trạng thái đến vị trí lỗi (*source → propagation → sink* hoặc *acquire → use → release*).
3. Tính tay trạng thái **nullness, taint, tài nguyên, lock** và chỉ số mảng theo các cạnh true/false/exception.
4. Hiểu các thành phần của một rule: **khởi tạo fact, transfer, guard, join, kill, sink, điều kiện báo lỗi**.
5. Nhận diện ảnh hưởng của **alias, ghi field, lời gọi phương thức, vòng lặp, nhánh không khả thi và giới hạn phân tích**.
6. Phân loại cảnh báo thật, false positive, false negative, hoặc **không đủ thông tin**; biết những bằng chứng cần kiểm tra ở IDE, build, CI.

## 1. Tại sao xem một lệnh là chưa đủ?

Xét hai đoạn mã:

```java
static int directFailure() {
    String text = null;
    return text.length();
}

static int guarded(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

Cả hai đều chứa lời gọi `text.length()`. Nếu rule chỉ kiểm tra rằng receiver có **kiểu `String` và có phép dereference**, nó không phân biệt được:

- Trong `directFailure`, biến local `text` đã được gán `null` nên câu `text.length()` **chắc chắn ném `NullPointerException`** nếu đường điều khiển tới lệnh.
- Trong `guarded`, mọi đường đi tới `text.length()` đã qua cạnh `text != null` nên dereference ấy **không ném NPE do `text` là null**.

Điểm khác biệt nằm ở **luồng trạng thái** trước lệnh cuối, không nằm ở cú pháp `length()`.

### 1.1. Hai nhóm rule thường gặp

| Nhóm rule | Ví dụ | Bằng chứng cần thiết |
|---|---|---|
| **Mẫu cú pháp cục bộ** | Cấm `System.out.println` trong mã production theo quy ước; tên biến không tuân chuẩn | AST, symbol, vị trí cú pháp, có thể kèm ngữ cảnh nhỏ |
| **Mẫu theo luồng dữ liệu** | Có khả năng dereference null; input chưa tin cậy đi tới sink | Nguồn fact, phép gán, điều kiện, lời gọi, các đường đi |
| **Mẫu theo trạng thái tài nguyên** | Stream được mở nhưng chưa đóng ở một đường thoát | Tạo resource, ownership, close, return, throw, exception |
| **Mẫu theo trạng thái giao thức** (*typestate*) | Đọc sau khi đóng, sử dụng transaction ở trạng thái không hợp lệ | Trạng thái object và thứ tự thao tác |
| **Mẫu nhiều biến** | `index` có thể vượt `array.length`; `x < y` mâu thuẫn với tiền điều kiện | Quan hệ giữa giá trị, guard và phép toán |
| **Mẫu liên phương thức** | Input truyền qua wrapper/utility tới sink nguy hiểm | Call graph, summary, alias/heap, dữ liệu qua tham số–return |

Một rule có thể kết hợp nhiều nhóm. Ví dụ “SQL injection” cần **taint propagation**, biết **cách tạo SQL**, và hiểu **API sink**; regex tìm `executeQuery` không đủ để xác định lỗ hổng.

### 1.2. Lỗi thường có ba thời điểm

1. **Tạo điều kiện lỗi:** một giá trị null xuất hiện; input chưa tin cậy được đọc; resource được mở; khóa được giữ.
2. **Lan truyền hoặc thay đổi điều kiện:** gán biến, ghi field, hợp nhất nhánh, truyền tham số, trả kết quả, gọi sanitizer, close resource.
3. **Sử dụng vi phạm hợp đồng:** dereference, SQL sink, thoát phương thức khi còn sở hữu resource chưa đóng, unlock không đúng hoặc dùng resource đã đóng.

Điều kiện ở bước 3 chỉ gây cảnh báo có căn cứ nếu các bước 1–2 cho thấy **đường thực thi khả thi** tới đó, với trạng thái nguy hiểm chưa được loại bỏ.

## 2. Mô hình nền tảng: program point, state và transfer

Phân tích qua nhiều lệnh cần lưu **trạng thái trừu tượng** ở những điểm của chương trình (*program points*), thường là đầu/cuối basic block hoặc trước/sau instruction.

Ví dụ, với nullness:

```text
NULL         : chắc chắn null
NON_NULL     : chắc chắn khác null
MAYBE_NULL   : cả hai khả năng còn được giữ
⊥            : không có trạng thái khả thi tại điểm này
```

Với mỗi câu lệnh, bộ phân tích dùng **hàm chuyển trừu tượng** `F#`:

\[
OUT[B]=F_B^\#(IN[B]).
\]

Khi có nhiều đường điều khiển đến một block, trạng thái vào được hợp nhất bằng phép `join` phù hợp với miền:

\[
IN[B]=\bigsqcup_{P\in pred(B)}
        \operatorname{edgeAssume}^\#(OUT[P], P\to B).
\]

Trong đó:

- `IN[B]`: trạng thái tại đầu block `B`.
- `OUT[B]`: trạng thái sau khi áp dụng các lệnh của block.
- `edgeAssume#`: thu hẹp trạng thái theo điều kiện cạnh true/false hoặc điều kiện ngoại lệ.
- `⊔` (*join*): gộp khả năng đến từ những predecessor.

### 2.1. Một vết nullness đơn giản

```java
static int readLength(String raw, boolean useFallback) {
    String candidate = raw;

    if (useFallback) {
        candidate = "default";
    }

    return candidate.length();
}
```

Giả sử `raw` có thể null và `useFallback` chưa biết:

| Điểm | Fact của `candidate` | Lý do |
|---|---|---|
| Sau `candidate = raw` | `MAYBE_NULL` | `raw` có thể null |
| Nhánh `useFallback == true` | `NON_NULL` | Gán string literal |
| Nhánh `useFallback == false` | `MAYBE_NULL` | Không thay `candidate` |
| Điểm hợp nhất | `MAYBE_NULL` | `join(NON_NULL, MAYBE_NULL)` |
| `candidate.length()` | Có thể NPE | Tồn tại đường `useFallback=false`, `raw=null` |

Trong ví dụ này có một input gây NPE thật: `readLength(null, false)`. Nếu đổi logic thành luôn chuẩn hóa `null` trước khi gọi `length()`, analyzer phải cập nhật trạng thái để không giữ lại khả năng lỗi đã bị loại.

**Quan trọng:** nếu miền dùng bao trên (*over-approximation*), `MAYBE_NULL` mô tả **khả năng** null, nhưng không tự chứng minh luôn có đường chạy thật gây lỗi. Để xác định false positive, cần kiểm tra đường đi mà công cụ suy ra có khả thi hay không.

## 3. Vết phân tích qua CFG: một dòng có thể an toàn trên nhánh này, nguy hiểm trên nhánh khác

Xem đoạn sau:

```java
static int example(String input, int mode) {
    String selected = input;

    if (mode == 1) {
        selected = "safe";
    }

    if (selected == null) {
        return 0;
    }

    return selected.length();
}
```

CFG rút gọn:

```text
           [selected = input]
                   |
              [mode == 1?]
               /       \
             true      false
              |          |
   [selected = "safe"]    |
              \          /
               [join J1]
                   |
           [selected == null?]
             /          \
           true         false
            |             |
        [return 0]  [selected.length()]
```

Tại `J1`, selected có thể null. Nhưng cạnh false của `selected == null` loại null: ở lệnh `length()`, selected **chắc chắn khác null** (biến local không bị gán lại giữa guard và read).

Nếu tool chỉ gộp trạng thái tại `J1` mà **không áp dụng guard trên cạnh tiếp theo**, nó có thể báo false positive. Nếu tool áp dụng guard nhưng có một lời gọi bất thường hoặc field có thể thay đổi giữa lần kiểm tra và lần dùng, kết luận lại khác.

### 3.1. Quy tắc “kill fact” khi biến bị thay đổi

Một fact không phải lúc nào cũng có hiệu lực mãi:

```java
static int changedAfterCheck(String value, String replacement) {
    if (value == null) {
        return 0;
    }

    value = replacement;
    return value.length(); // Có thể NPE nếu replacement == null.
}
```

Sau guard, `value` tạm là `NON_NULL`. Nhưng `value = replacement` **giết fact cũ** và đặt nullness của `value` bằng nullness của `replacement`. Một analyzer không cập nhật trạng thái khi gán sẽ mắc lỗi.

Một mẫu phát hiện chính xác cần theo dõi **định nghĩa đang đến** (*reaching definition*) hoặc phiên bản giá trị trong SSA, thay vì coi mọi biến mang cùng tên luôn giữ cùng giá trị.

## 4. Mẫu 1 — Null dereference phải được suy ra từ đường đi

Nullness analysis thường theo dõi các phép:

- Tạo dữ liệu: `x = null`, `new Object()`, return từ API có hợp đồng nullable/non-null.
- Truyền: `y = x`, tham số caller → callee, return callee → caller.
- Refine: `x == null`, `x != null`, `Objects.requireNonNull(x)` khi lời gọi hoàn tất bình thường.
- Kill: gán lại `x` hoặc cập nhật object/field mà fact phụ thuộc.
- Sink: `x.method()`, `x.field`, array access, unboxing, truy cập instance qua null.

### 4.1. Receiver local sau guard

```java
static int safe(String s) {
    if (s == null) {
        return 0;
    }
    return s.length();
}
```

Không có câu lệnh thay `s` giữa guard và dereference, nên có thể chứng minh receiver non-null. **Nullness của `s`** là fact đủ để loại NPE tại `s.length()`.

### 4.2. Field có thể thay đổi qua alias hoặc thread khác

```java
final class Holder {
    String current;

    int lengthAfterCallback(Runnable callback) {
        if (current == null) {
            return 0;
        }
        callback.run();
        return current.length();
    }
}
```

`callback.run()` là lời gọi tùy ý có thể sửa `current` thông qua tham chiếu đến `Holder`, hoặc thread khác có thể sửa field nếu không được đồng bộ phù hợp. Vì vậy, fact `current != null` từ lần đọc trước **không mặc nhiên còn đúng** ở lần đọc sau.

Nếu cần giữ ổn định reference trong một phương thức, có thể dùng local snapshot:

```java
int lengthWithSnapshot(Runnable callback) {
    String snapshot = current;
    if (snapshot == null) {
        return 0;
    }
    callback.run();
    return snapshot.length();
}
```

Ở ví dụ này, `snapshot` là local reference không được gán lại; thay `current` không làm nó trở thành null. Nhưng nếu **đối tượng snapshot là mutable**, các thuộc tính bên trong vẫn có thể thay đổi qua alias. Cần phân biệt **giá trị tham chiếu** với **trạng thái object**.

## 5. Mẫu 2 — Taint đi từ nguồn tới sink qua nhiều biến

Taint analysis theo dõi dữ liệu từ **nguồn chưa tin cậy** (*source*) đến **điểm sử dụng nhạy cảm** (*sink*), qua phép gán, nối chuỗi, field, collection và lời gọi.

Một vết minh họa với JDBC:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class AccountQueries {
    static int countByOwner(Connection connection, String userSuppliedOwner)
            throws SQLException {
        String owner = userSuppliedOwner;
        String sql = "SELECT id FROM accounts WHERE owner = '" + owner + "'";

        int count = 0;
        try (Statement statement = connection.createStatement();
             ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                count++;
            }
        }
        return count;
    }
}
```

Giả sử `userSuppliedOwner` nhận giá trị chưa tin cậy từ HTTP request hoặc một nguồn bên ngoài. Luồng dữ liệu:

```text
userSuppliedOwner  [TAINTED source]
        |
        v
owner = userSuppliedOwner
        |
        v
sql = SQL literal + owner + "'"
        |
        v
statement.executeQuery(sql)  [SQL execution sink]
```

Nếu dữ liệu ngoài có thể thay đổi cú pháp câu SQL, đây là **mẫu nguy cơ SQL injection**. Một rule đúng phải hiểu `executeQuery` nhận một câu SQL được **ghép từ giá trị ngoài**, thay vì chỉ báo mọi lời gọi `executeQuery`.

### 5.1. Biện pháp sửa làm thay đổi đường dữ liệu

Sử dụng truy vấn tham số hóa cho **giá trị**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeAccountQueries {
    static int countByOwner(Connection connection, String userSuppliedOwner)
            throws SQLException {
        String sql = "SELECT id FROM accounts WHERE owner = ?";
        int count = 0;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, userSuppliedOwner);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    count++;
                }
            }
        }
        return count;
    }
}
```

Dữ liệu vẫn đi từ request vào JDBC, nhưng `setString` truyền nó như **giá trị tham số**, không ghép thành cú pháp SQL trong câu query cố định. Static analyzer có thể nhận biết API tham số hóa là đường sử dụng khác với ghép query động.

**Giới hạn:** placeholder JDBC thông thường dành cho **giá trị**, không thay thế tùy ý tên bảng, tên cột hay toàn bộ cấu trúc SQL. Nếu một chương trình lấy tên bảng trực tiếp từ input, cần một cơ chế chọn từ **danh sách cho phép** hoặc thiết kế query cố định thích hợp.

### 5.2. Sanitizer phải đúng với sink

Không nên coi mọi hàm có tên `sanitize` là loại taint. Một sanitizer cho HTML có thể không phù hợp để xử lý tham số SQL hoặc đường dẫn filesystem. Cần mô hình **source, propagation, sanitizer/validator, sink và ngữ cảnh sử dụng**.

Taint analysis chỉ giữ một cờ `TAINTED` có thể gây cảnh báo giả khi thực tế caller đã ràng buộc đường đi tới giá trị an toàn. Ngược lại, một analyzer bỏ qua reflection, native call hoặc ghi field có thể không theo được đường dữ liệu thật, dẫn tới false negative.

## 6. Mẫu 3 — Resource leak cần theo dõi vòng đời

Resource leak là mẫu **typestate**: bộ phân tích quan tâm object đã được tạo, còn mở, đã đóng hay đã bàn giao quyền sở hữu.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class ResourceExample {
    static int firstByte(Path path) throws IOException {
        InputStream in = Files.newInputStream(path);
        int first = in.read();  // Nếu read() ném, close() không chạy.
        in.close();
        return first;
    }
}
```

Giả sử `Files.newInputStream` đã thành công và trả một stream do phương thức này sở hữu. Nếu `in.read()` ném `IOException`, luồng điều khiển thoát khỏi phương thức **trước** `in.close()`, nên một đường đi còn giữ nghĩa vụ đóng.

Một trạng thái phân tích có thể là:

```text
Trước open:                 UNACQUIRED
open() thành công:          OPEN + OWNED_BY_CURRENT_METHOD
read() hoàn tất:            OPEN
close() hoàn tất:           CLOSED
read() ném IOException:     OPEN tại exceptional exit
```

Các trạng thái trên là **mô hình minh họa**, không phải enum mặc định của Java. Nếu `close()` tự ném ngoại lệ, muốn chứng minh resource đã giải phóng cần biết hợp đồng của implementation.

### 6.1. Sửa bằng try-with-resources

```java
static int safeFirstByte(Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        return in.read();
    }
}
```

`try-with-resources` bảo đảm Java **gọi `close()` khi rời khối** sau khi resource đã được tạo thành công và được khai báo trong header, kể cả khi `read()` ném ngoại lệ. Nó không bảo đảm `close()` của mọi loại resource đều không bao giờ thất bại; ngoại lệ đóng có thể được xử lý theo quy tắc suppressed exception.

### 6.2. Ownership quyết định có được báo leak hay không

```java
static InputStream openForCaller(Path path) throws IOException {
    return Files.newInputStream(path);
}
```

Không gọi `close()` trước `return` **không tự là leak** nếu hợp đồng API là “caller nhận ownership và phải đóng stream”. Ngược lại, nếu caller nhận resource owned rồi bỏ return value, đó là đường có nguy cơ leak.

Rule cần phân biệt:

| Sự kiện | Tác động lên nghĩa vụ |
|---|---|
| Resource được tạo thành công và current method sở hữu | Phát sinh nghĩa vụ đóng/chuyển ownership |
| Gọi `close()` trên đúng object, hoàn tất theo hợp đồng | Có thể kết thúc nghĩa vụ |
| Trả resource cho caller theo hợp đồng ownership transfer | Chuyển nghĩa vụ cho caller |
| Truyền resource sang API nhận ownership theo hợp đồng | Nghĩa vụ chuyển sang callee |
| Truyền resource cho API chỉ mượn (*borrow*) | Nghĩa vụ vẫn ở owner |
| Thoát qua exceptional edge khi resource còn owned/open | Có khả năng vi phạm nghĩa vụ |
| Gán reference bằng `null` mà chưa close/transfer | Có thể mất handle; không đóng object |

## 7. Mẫu 4 — Sử dụng tài nguyên sai thứ tự (typestate)

Không phải bug nào cũng là “không close”. Có mẫu lỗi đòi hỏi theo dõi **thứ tự sử dụng**:

```java
static int readAfterClose(InputStream in) throws IOException {
    in.close();
    return in.read(); // Có thể vi phạm hợp đồng sau close.
}
```

Lời gọi `read()` sau `close()` có thể thất bại theo hợp đồng của nhiều loại stream; hành vi chi tiết tùy implementation. Với một API typestate được định nghĩa rõ, có thể mô hình một máy trạng thái:

```text
     [OPEN] --close() thành công--> [CLOSED]
        |                              |
      read() OK                    read() không hợp lệ
        |
      [OPEN]
```

Một rule phải biết method nào làm **chuyển trạng thái**, method nào chỉ **đọc trạng thái**, và method nào **đòi hỏi tiền điều kiện**. Ví dụ một transaction có thể yêu cầu `commit()` chỉ khi transaction đang active; một parser có thể yêu cầu `next()` trước `getCurrent()`. Không phải mọi API có tên tương tự đều có cùng hợp đồng.

### 7.1. Double close không luôn là lỗi

```java
in.close();
in.close();
```

Một số triển khai `Closeable` cho phép gọi `close()` lặp lại mà không gây hại, trong khi một số tài nguyên hoặc API có quy tắc mạnh hơn. **Đừng đánh dấu mọi double-close là bug chắc chắn** khi chưa xem hợp đồng của class cụ thể.

Trạng thái typestate nên dựa trên **API-specific contract**, không chỉ chuỗi tên phương thức `open/close/read`.

## 8. Mẫu 5 — Cặp lock/unlock phải đúng trên mọi đường

Khóa là một loại trạng thái đồng bộ. Một mẫu phổ biến là đã giữ khóa nhưng có đường thoát không giải phóng.

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockExample {
    private final ReentrantLock lock = new ReentrantLock();

    void unsafe(boolean abort) {
        lock.lock();
        if (abort) {
            return;         // Khóa không được nhả trên đường này.
        }
        update();
        lock.unlock();       // Nếu update() ném, không tới đây.
    }

    void update() {
        // Thao tác nghiệp vụ minh họa.
    }
}
```

Ở đường `abort == true`, `unsafe` trả về trong khi thread vẫn giữ một lần sở hữu khóa. Nếu `update()` ném ngoại lệ, khóa cũng không được nhả bởi phương thức này. Static analyzer cần theo dõi **số lần acquire/release hoặc trạng thái sở hữu**, và đường `return`/`throw`.

### 8.1. Sửa bằng finally

```java
void safer(boolean abort) {
    lock.lock();
    try {
        if (abort) {
            return;
        }
        update();
    } finally {
        lock.unlock();
    }
}
```

Nếu `lock.lock()` đã trở về bình thường, `finally` được thực thi khi rời `try` bằng đường bình thường, `return` hoặc ngoại lệ. Mẫu này làm rõ hợp đồng release.

**Lưu ý:** những kiểu khóa có thể acquire thất bại, ví dụ `tryLock()` trả `false` hoặc một cơ chế có thể ném trước khi acquire, cần xử lý **đúng trạng thái acquired**; không được gọi `unlock()` nếu thread chưa sở hữu khóa. Ngoài ra, một lời gọi `lock()`/`unlock()` trên các object khác nhau không tạo thành cặp đúng. Cần **points-to/alias analysis** để chứng minh đang thao tác cùng lock.

## 9. Mẫu 6 — Chỉ số mảng và quan hệ giữa các biến

Array-bounds là mẫu **nhiều giá trị**: một chỉ số hợp lệ phải nằm trong khoảng `0 ≤ index < array.length`. Chỉ biết `index` không âm là chưa đủ.

```java
static int last(int[] values) {
    if (values == null || values.length == 0) {
        return -1;
    }

    int length = values.length;
    int index = length - 1;
    return values[index];
}
```

Chứng minh theo đường đi:

1. Sau guard, `values != null` và `values.length > 0`.
2. `length` là độ dài của **đúng mảng** đang dùng, và không có câu lệnh gán lại `values`.
3. `index = length - 1`, nên `0 ≤ index < length`.
4. Truy cập `values[index]` không ném `ArrayIndexOutOfBoundsException` do `index` trong đoạn code này.

Một analyzer lưu hai khoảng độc lập cho `length` và `index` có thể không giữ được **quan hệ `index = length - 1`**, dẫn tới false positive ở phép truy cập. Miền quan hệ, SSA/symbolic reasoning hoặc rule bounds chuyên biệt có thể hỗ trợ.

### 9.1. Kiểm tra và sử dụng phải cùng nguồn

```java
static int riskyArray(java.util.function.Supplier<int[]> supplier) {
    int[] checked = supplier.get();

    if (checked == null || checked.length == 0) {
        return -1;
    }

    int[] used = supplier.get();
    return used[checked.length - 1];
}
```

`supplier.get()` gọi lần hai có thể trả null hoặc một mảng khác với độ dài ngắn hơn. Guard trên `checked` **không bảo vệ** `used`. Một rule chỉ nhìn cấu trúc “có kiểm tra mảng trước đó” mà không theo dõi **identity của dữ liệu được dùng** sẽ bỏ sót lỗi.

## 10. Mẫu 7 — Validation hoặc authorization bị bỏ qua

Một phép kiểm tra có thể đã được gọi nhưng **kết quả không ảnh hưởng** đến luồng điều khiển:

```java
final class DocumentAccess {
    static boolean canRead(String role) {
        return "READER".equals(role) || "ADMIN".equals(role);
    }

    static void unsafe(String role) {
        canRead(role);
        showDocument();
    }

    static void safer(String role) {
        if (!canRead(role)) {
            throw new SecurityException("Forbidden");
        }
        showDocument();
    }

    static void showDocument() {
        // Thao tác nhạy cảm minh họa.
    }
}
```

Trong `unsafe`, dù `canRead(role)` trả `false`, `showDocument()` vẫn được gọi nếu phép kiểm tra hoàn tất bình thường. Một rule về **ignored return value** có thể nhận ra mẫu dùng sai kết quả; rule **authorization data-flow** có thể kiểm tra một guard tương ứng có chi phối (*dominate*) đường đi đến hành động nhạy cảm hay không.

### 10.1. “Có dùng kết quả” chưa chắc đúng

```java
boolean result = DocumentAccess.canRead(role);
System.out.println(result);
DocumentAccess.showDocument();
```

Ở đây caller có đọc boolean, nên rule chỉ cấm **bỏ return** có thể không báo. Nhưng giá trị kiểm tra **không chặn** sink nhạy cảm. Muốn chứng minh hợp đồng phân quyền, rule cần thấy tất cả đường đến `showDocument()` thỏa điều kiện cho phép, không phải chỉ thấy boolean được lưu hoặc log.

Tương tự, `validate(userInput); use(userInput);` không tự an toàn chỉ vì có một lời gọi `validate`. Cần biết API đó **ném ngoại lệ khi không hợp lệ**, **trả boolean**, **trả bản đã chuẩn hóa** hay **sửa object tại chỗ**. Những hợp đồng khác nhau cần transfer function khác nhau.

## 11. Alias và field mutation làm vết phân tích phức tạp hơn

Hai reference khác nhau có thể trỏ tới **cùng một object**. Việc theo dõi trạng thái theo **tên biến** mà không theo heap sẽ thiếu chính xác.

```java
final class Cell {
    String value;
}

static void change(Cell arg) {
    arg.value = null;
}

static int unsafe(Cell first) {
    Cell second = first;

    if (first.value == null) {
        return 0;
    }

    change(second);
    return first.value.length();
}
```

Trong một lần thực thi mà `first` không null, `first.value` ban đầu khác null:

1. `second = first` khiến hai local cùng trỏ một `Cell`.
2. Guard chứng minh field `value` khác null ở thời điểm kiểm tra.
3. `change(second)` ghi `arg.value = null` trên chính object ấy.
4. Lần đọc `first.value` sau đó là null; `length()` ném NPE.

**Lưu ý:** nếu `first == null`, lời đọc `first.value` ở guard đã ném NPE trước khi vào nhánh; đó là đường lỗi riêng. Muốn thử cụ thể đường nêu trên, truyền một `Cell` khác null có field `value` ban đầu khác null.

### 11.1. Must-alias, may-alias và strong/weak update

Một bộ phân tích points-to có thể phân biệt:

- **Must-alias:** chắc chắn cùng object ở vị trí hiện tại; một phép ghi field lên object có thể cập nhật mạnh (*strong update*) nếu abstraction xác định đúng vị trí heap.
- **May-alias:** có thể cùng object trên một số đường; phép ghi có thể đòi hỏi **weak update** trên nhiều abstract object, giữ cả giá trị cũ và mới.
- **Không alias:** có bằng chứng không cùng object; phép ghi qua reference này không đổi field của object kia.

Tập points-to giao nhau **chưa chứng minh** có một đường runtime hai biến chắc chắn alias. Ngoài ra, một allocation-site summary có thể đại diện **nhiều object thực**, nên singleton abstract target chưa đủ cho must-alias hoặc strong update.

Một rule có thể báo false positive khi nó giữ khả năng `first.value` bị ghi dù alias thực tế bất khả thi; hoặc false negative nếu bỏ qua tác động của `change(second)`.

### 11.2. Tham số Java truyền theo giá trị

Gán lại tham số reference của một callee không tự gán lại local của caller:

```java
static void rebind(Cell arg) {
    arg = new Cell();
    arg.value = "new";
}
```

`rebind(first)` không đổi reference `first` của caller. Khác với `arg.value = "new"` trên object chung, `arg = new Cell()` chỉ thay giá trị **biến tham số local**. Phân tích liên phương thức cần phân biệt **heap mutation** và **reference rebinding**.

## 12. Qua nhiều phương thức: call graph và method summary

Trong chương trình thật, nguồn dữ liệu và vị trí lỗi có thể cách nhau nhiều method:

```java
final class Pipeline {
    static String fetch(String input) {
        return input;
    }

    static String transform(String value) {
        return fetch(value);
    }

    static int consume(String value) {
        return value.length();
    }

    static int run(String requestValue) {
        String intermediate = transform(requestValue);
        return consume(intermediate);
    }
}
```

Nếu `requestValue` có thể null, có đường NPE tại `consume`. Call graph tương ứng:

```text
Pipeline.run
   ├──> Pipeline.transform
   │       └──> Pipeline.fetch
   └──> Pipeline.consume
               └──> String.length
```

Để theo dõi fact `MAYBE_NULL` đến sink, analyzer cần biết:

1. Từ `run`, tham số `requestValue` được gán vào lời gọi `transform`.
2. `transform` gọi `fetch`, và cả hai trả lại reference đầu vào trên đường bình thường.
3. Giá trị trả về được gán cho `intermediate`.
4. `consume` dereference tham số `value`.

### 12.1. Method summary

Thay vì phân tích lại toàn bộ callee ở mỗi call site, analyzer có thể dùng **summary**:

```text
fetch(input):
    normal_return.reference = input.reference

transform(value):
    normal_return.reference = value.reference

consume(value):
    requires: value != null để tránh NPE tại length()
    normal_return: độ dài >= 0 (nếu hoàn tất bình thường)
```

Summary phải tách **đường bình thường** và **đường ngoại lệ** khi cần. Với object mutable, summary có thể mô tả field nào bị ghi, resource nào được đóng và data taint nào được bảo toàn/chuyển đổi.

### 12.2. Dynamic dispatch làm tăng tập đích

Nếu caller có `processor.process(input)` với receiver kiểu interface, lời gọi có thể chạy nhiều implementation. Analyzer phải xét những callee khả thi theo **CHA/RTA/points-to/call graph** rồi hợp hiệu ứng của chúng.

Một implementation có thể trả null, implementation khác không bao giờ trả null. Nếu chưa chứng minh receiver là implementation nào, trạng thái sau call thường phải giữ `MAYBE_NULL`. Trộn những callee **không khả thi tại call site** có thể tạo false positive. Ngược lại, bỏ sót implementation do thiếu classpath, callback hay reflection có thể tạo false negative.

## 13. Vòng lặp và điểm cố định: trạng thái còn lại sau nhiều lần lặp

Không thể luôn liệt kê từng lần chạy vòng lặp. Analyzer thường tính một trạng thái ổn định (*fixed point* hoặc *post-fixpoint* dưới chính sách widening).

```java
static int countToLimit() {
    int i = 0;
    while (i < 3) {
        i++;
    }
    return i;
}
```

Ở đầu vòng, `i` lần lượt có các giá trị `0,1,2,3`. Trạng thái khoảng có thể hội tụ đến `[0,3]` khi phép chuyển đủ chính xác. Một widening sớm có thể cho khoảng rộng như `[0,+∞]` trong miền số nguyên toán học, rồi lọc ở cạnh thoát chỉ giữ `[3,+∞]`. Kết quả vẫn **bao phủ giá trị thực `3`** nhưng có thêm các giá trị giả.

Đối với rule báo lỗi:

- **Hội tụ** có nghĩa trạng thái phân tích ổn định theo thuật toán; không có nghĩa mọi khả năng trừu tượng đều xuất hiện khi chạy.
- **Widening** có thể giúp dừng nhanh nhưng làm mất điều kiện giới hạn.
- **Narrowing** hoặc miền quan hệ có thể cải thiện precision nhưng không bảo đảm chính xác hoàn hảo.

Nếu rule resource leak cần biết một resource được mở/đóng trong loop, nó phải theo dõi **thứ tự state transition** và phân biệt những lần cấp phát khác nhau; gom tất cả object theo cùng allocation site có thể tạo cảnh báo giả.

## 14. Phân biệt may, must và đường thực thi khả thi

Một rule tĩnh có thể đưa ra nhiều loại kết luận:

| Kiểu kết luận | Ý nghĩa | Ví dụ |
|---|---|---|
| **May be null** | Giá trị trừu tượng còn cho phép null | Có thể phát cảnh báo dereference |
| **Must be null** | Mọi trạng thái khả thi đã mô hình đều null | Có thể chứng minh dereference sẽ ném nếu lệnh được thực thi |
| **May reach sink** | Có khả năng dữ liệu truyền tới sink theo đường được analyzer giữ | Cần xác minh đường thực tế và hợp đồng sink |
| **Must be closed** | Resource được đóng/chuyển ownership hợp lệ trên mọi đường thoát được xét | Có thể loại cảnh báo leak theo hợp đồng |
| **May remain open** | Có ít nhất một khả năng trừu tượng còn open tại exit | Có thể là leak thật hoặc đường giả do xấp xỉ |

Đối với **phân tích bao trên sound** (trong mô hình được hỗ trợ), nếu chứng minh trạng thái nguy hiểm **không có** trong bao trên, đó là bằng chứng loại được lỗi thuộc tính ấy. Ngược lại, nếu một trạng thái nguy hiểm **có trong bao trên**, nó chỉ là **khả năng theo mô hình**; có thể có đường thực hoặc có thể là xấp xỉ.

Một cảnh báo cần được đánh giá ở **program point chính xác**, dưới **điều kiện guard chính xác**, với **đúng biến/đối tượng và đường ngoại lệ**. Không nên kết luận chỉ dựa vào việc có source và sink ở cùng một phương thức.

## 15. Thiết kế một rule theo dõi nhiều lệnh

Một đặc tả rule tốt cần nói rõ **điều gì tạo trạng thái nguy hiểm**, **lệnh nào làm thay đổi trạng thái**, và **khi nào phải báo**.

### 15.1. Bảng thiết kế rule

| Thành phần | Nullness | Taint | Resource ownership |
|---|---|---|---|
| **Domain** | `NULL/NON_NULL/MAYBE_NULL` | `TAINTED/UNTAINTED/UNKNOWN` theo chính sách | `OPEN/CLOSED/TRANSFERRED/UNKNOWN` |
| **Source** | `x=null`, nullable return | Input ngoài, dữ liệu chưa tin cậy | `open()` tạo resource |
| **Propagation** | `y=x`, tham số/return | Gán, nối chuỗi, field, lời gọi | Reference alias, truyền ownership |
| **Guard/refinement** | `x != null`, `requireNonNull` | Validator/sanitizer đúng hợp đồng | Kiểm tra điều kiện acquire/ownership |
| **State change** | Gán lại `x`, field write | Sanitize, overwrite, join | `close()`, transfer, re-open |
| **Sink/violation** | Dereference khi có thể null | Tainted data ở sink nhạy cảm | Exit vẫn owned/open; use after close |
| **False positive phổ biến** | Thiếu path-sensitive guard | Call edge giả, sanitizer thiếu model | Thiếu alias/ownership/exception summary |

Các domain trên chỉ là cách mô tả **minh họa**. Với phân tích taint, `UNTAINTED` có thể có nghĩa được xác định theo **đúng nguồn/sink và chính sách**; không có một cờ “đã làm sạch” áp dụng an toàn cho mọi ngữ cảnh.

### 15.2. Giả mã một rule nullness

```text
Khởi tạo trạng thái đầu phương thức từ parameter contracts.

Duyệt CFG theo worklist:
    Khi gặp "x = null"       -> state[x] = NULL
    Khi gặp "x = new T()"    -> state[x] = NON_NULL nếu cấp phát hoàn tất
    Khi gặp "x = y"          -> state[x] = state[y]
    Khi gặp "x = call(...)"  -> áp dụng summary return/exception
    Cạnh true của x != null  -> assume x = NON_NULL
    Cạnh false của x != null -> assume x = NULL
    Tại join                -> hợp trạng thái theo miền nullness
    Khi dereference x       -> nếu còn MAYBE_NULL/NULL, xét cảnh báo

Sau mỗi transfer:
    Xử lý exceptional edges và các field/heap side effects liên quan.

Lặp đến khi nghiệm phân tích ổn định theo thuật toán.
```

**Không đủ** nếu chỉ kiểm tra tên biến trong một bảng global: phải phân biệt symbol cùng tên ở các scope khác nhau, version trước/sau gán và field cùng tên trên object khác nhau.

### 15.3. Chứng minh bằng data-flow trace

Một cảnh báo có chất lượng nên có vết giải thích:

```text
Source      RequestHandler.java: userInput nhận dữ liệu ngoài
Propagation Helper.java:        temp = userInput
Propagation QueryBuilder.java:  sql = prefix + temp
Sink        Database.java:      statement.executeQuery(sql)

Path conditions:
    authPassed == true
    useRawQuery == true

Unresolved assumptions:
    QueryBuilder.sanitize() chưa có summary được xác minh
```

Đây là **trace minh họa**, không phải đầu ra của một công cụ cụ thể. Trace hữu ích vì người kiểm tra có thể xem:

- Source có thực sự chưa tin cậy không?
- Giá trị có còn giống nhau qua các phép gán và lời gọi không?
- Guard có khiến đường đi tới sink **bất khả thi** không?
- Có sanitizer đúng hợp đồng không?
- Có cạnh ngoại lệ hoặc callback bị bỏ qua không?

## 16. Độ nhạy phân tích và lý do xuất hiện false positive

Một rule phải cân bằng **độ chính xác**, **độ bao phủ** và **chi phí**. Các trục quan trọng:

| Loại độ nhạy | Giữ thông tin gì? | Nếu thiếu có thể gây ra |
|---|---|---|
| **Flow-sensitive** | Thứ tự và trạng thái trước/sau lệnh | Giữ fact cũ sau một phép gán lại |
| **Path-sensitive** | Điều kiện các nhánh khác nhau | Báo nguy cơ trên nhánh không khả thi |
| **Context-sensitive** | Phân biệt lời gọi cùng callee từ caller khác nhau | Trộn input an toàn và không an toàn |
| **Object-/field-sensitive** | Tách trạng thái trên object/field khác nhau | Lan truyền taint hoặc close sang object không liên quan |
| **Relational** | Ràng buộc `index < length`, `x == y` | Không chứng minh được điều kiện nhiều biến |
| **Exception-sensitive** | Đường normal/throw/catch/finally | Bỏ sót leak/lock không release khi có ngoại lệ |

Ví dụ:

```java
static int impossibleBranch(int n) {
    int x = n;
    int y = x;
    if (x != y) {
        throw new IllegalStateException("unreachable");
    }
    return x;
}
```

Nếu chỉ lưu khoảng độc lập của `x` và `y` mà không giữ quan hệ `x == y`, analyzer có thể không loại được nhánh ném. Đó là một **khả năng false positive từ precision thấp**, ngay cả khi quá trình phân tích đã hội tụ.

### 16.1. Không có cảnh báo cũng chưa chắc an toàn

Một analyzer có thể không báo lỗi vì:

- Rule chưa bật hoặc không hỗ trợ loại sink/API đang dùng.
- File, module, class hoặc source set không nằm trong scope.
- Phân tích timeout, parse lỗi, thiếu classpath hoặc báo cáo không hoàn chỉnh.
- Reflection, dynamic dispatch, alias, native code hoặc callback chưa được mô hình.
- Một số thư viện có summary quá lạc quan.
- Rule dùng under-approximation nhằm chỉ báo ca có bằng chứng mạnh và chấp nhận bỏ sót.

Vì vậy, **0 finding khác với kết quả đã kiểm tra đầy đủ**, và một lần quét hoàn tất cũng không chứng minh chương trình không có mọi loại lỗi.

## 17. Từ mã nguồn đến bytecode: vết dữ liệu không biến mất

Công cụ phân tích Java có thể làm việc ở AST, JVM bytecode hoặc IR chuẩn hóa. Các biểu diễn khác nhau nhưng cần bảo toàn **định nghĩa giá trị, điểm sử dụng và các đường điều khiển liên quan**.

| Biểu diễn | Công cụ quan sát gì? | Điểm cần chính xác |
|---|---|---|
| **AST + semantic model** | `if`, `try`, phép gán, call expression, symbol | Thứ tự đánh giá, tên/scope, annotation và kiểu |
| **JVM bytecode** | `aload/astore`, `getfield/putfield`, `invoke*`, `if*`, `athrow`, exception table | Operand stack, local slot, dispatch, exception và unboxing |
| **CFG** | Basic blocks và cạnh true/false/normal/exception | Phân biệt đường đi tới sink |
| **SSA/IR** | Def–use, phiên bản biến, `phi`, memory load/store | Không nhầm giá trị cũ với mới, giữ alias của heap |
| **Interprocedural summary** | Tham số, return, side effects, call edges | Truyền fact qua callee đúng context |

Ví dụ Java:

```java
static int length(String original, String replacement) {
    String x = original;
    x = replacement;
    return x.length();
}
```

Nếu dùng SSA, hai phép gán có thể được biểu diễn bằng hai giá trị, ví dụ `x1=original`, `x2=replacement`. Lệnh `length` đọc `x2`; fact nullness của `x1` **không còn liên quan trực tiếp**. Trong bytecode, compiler có thể tái sử dụng một local slot, nên analyzer phải giữ **trạng thái theo vị trí và thời điểm**, không phải giả định slot có một giá trị cố định xuyên suốt.

### 17.1. Tác dụng phụ và thứ tự đánh giá

```java
static int safeAtThatTime(String value) {
    return value != null ? value.length() : 0;
}
```

Nhánh gọi `length()` chỉ thực hiện khi `value != null`; một rule nullness phải giữ điều kiện tương ứng. Nhưng nếu cùng câu lệnh chứa lời gọi có side effect, analyzer cần đi theo **thứ tự Java đánh giá** và cập nhật trạng thái heap trước phép sử dụng tiếp theo.

Một lời gọi instance có thể ném `NullPointerException` ngay tại việc dùng receiver; một phép chia nguyên có thể ném `ArithmeticException`; và `try-with-resources` tạo những cạnh đóng tài nguyên trên đường bình thường và ngoại lệ. Bỏ các cạnh này sẽ làm trace thiếu trạng thái.

## 18. Đọc cảnh báo thực tế trong IDE, build, CI

Một cảnh báo theo dõi nhiều lệnh nên được điều tra có phương pháp, không chỉ nhìn dòng đỏ cuối cùng.

1. **Xác định rule và sink:** lỗi được nêu là nullness, taint, resource, lock hay bounds? Rule yêu cầu thuộc tính gì?
2. **Tìm nguồn fact:** `null` xuất hiện ở đâu, input đến từ đâu, tài nguyên được mở ở đâu, lock được acquire ở đâu?
3. **Đọc trace theo thứ tự:** phép gán nào truyền fact, method nào sửa heap, nhánh nào lọc trạng thái?
4. **Xác minh đường thực thi:** các điều kiện từ nguồn đến sink có thể cùng đúng không? Có nhánh `return`/`throw` ngăn đường không?
5. **Kiểm tra alias và call graph:** reference có trỏ cùng object không, callee nào thực sự có thể chạy, summary có đầy đủ không?
6. **Xác nhận ngữ nghĩa Java:** overflow, NaN, unboxing, short-circuit, ngoại lệ và Java Memory Model nếu có concurrency.
7. **Phân biệt kết luận may/must:** có đường nguy hiểm thật hay chỉ còn khả năng trong abstraction rộng?
8. **Kiểm tra dữ liệu build:** IDE và CI có dùng cùng JDK, classpath, source sets, bytecode, annotations và phiên bản rule không?
9. **Kiểm tra độ hoàn tất:** task có thực sự chạy, có timeout/skip/internal error, report có đúng commit và phạm vi bắt buộc không?
10. **Đưa ra hành động:** sửa logic khi lỗi khả thi; cải thiện contract, summary hoặc cấu hình khi thiếu thông tin; chỉ suppress khi có lý do được ghi.

### 18.1. Bảng triage minh họa

| Warning | Tín hiệu lỗi thật | Nguyên nhân false positive có thể có | Cách kiểm tra |
|---|---|---|---|
| Possible NPE | Receiver có đường tới sink với giá trị null | Bỏ guard, mất context, nhầm local với field | Đọc CFG và definition gần nhất |
| SQL injection | Input chưa tin cậy ghép vào SQL statement | Nhận nhầm API tham số hóa hoặc không hiểu validator | Xem query construction và sink |
| Resource leak | Resource owned còn open trên đường thoát | Tool không biết transfer ownership hoặc close qua alias | Xem `try-with-resources` và summary |
| Lock not released | Acquire thành công rồi `return/throw` trước unlock | Rule nhầm các nhánh hoặc không biết close protocol | Theo dõi cùng lock object và `finally` |
| Array out of bounds | Index có đường tới giá trị ngoài cận | Miền không giữ `index=length-1` | Chứng minh guard và quan hệ biến |
| Unchecked validation | Kết quả kiểm tra không chặn thao tác nhạy cảm | Rule không biết validator ném khi thất bại | Đọc hợp đồng và đường đi tới sink |

### 18.2. Test không thay thế việc chứng minh mọi đường

Một unit test giúp tái hiện lỗi cụ thể, ví dụ:

```java
// Ví dụ lập luận kiểm thử, không cần có framework test:
readLength(null, false); // Có thể tái hiện NPE.
readLength(null, true);  // Trả độ dài của "default".
```

Nhưng một lần chạy `readLength("abc", true)` thành công không chứng minh phương thức an toàn với **mọi** input. Static analysis có thể giữ nhiều đường không được test, nhưng cũng có thể thêm đường giả. Kết luận nên dựa trên **hợp đồng, điều kiện khả thi và mô hình**.

## 19. Bài tập tự kiểm tra

### Bài 1 — Theo dõi nullness

```java
static int evaluate(String a, String b) {
    if (a == null) {
        return 0;
    }
    a = b;
    return a.length();
}
```

Fact nào có được sau guard? Lệnh nào làm fact ấy mất hiệu lực? Với đầu vào nào NPE thực sự xảy ra?

### Bài 2 — Phân tích taint

```java
static String buildQuery(String external) {
    String copied = external;
    return "SELECT * FROM users WHERE name = '" + copied + "'";
}
```

Nếu caller đưa chuỗi này vào `Statement.executeQuery`, hãy chỉ ra source, propagation, sink và hướng sửa để không ghép input ngoài thành cú pháp SQL.

### Bài 3 — Resource trên đường ngoại lệ

```java
static int read(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    int value = in.read();
    in.close();
    return value;
}
```

Đường nào còn mở resource owned? Viết cách sửa phù hợp. Giả sử các import `java.nio.file.*` và `java.io.*` có sẵn.

### Bài 4 — Cặp acquire/release

```java
lock.lock();
if (cancelled) {
    return;
}
lock.unlock();
```

Với `lock` là một `ReentrantLock` và `lock.lock()` đã hoàn tất bình thường, vì sao `cancelled=true` là đường lỗi? `finally` giúp gì?

### Bài 5 — Tham chiếu cùng object

```java
Cell a = new Cell();
a.value = "ok";
Cell b = a;
change(b);
int n = a.value.length();
```

Giả sử `change(Cell arg)` đặt `arg.value = null`. Vì sao analyzer chỉ theo dõi biến local `a` mà không mô hình heap có thể bỏ sót NPE?

### Bài 6 — Bounds và quan hệ

Cho `length = array.length`, `length > 0`, `index = length - 1` và `array` không bị gán lại. Có thể chứng minh `array[index]` hợp lệ không? Vì sao hai interval độc lập có thể không đủ?

### Bài 7 — May và must

Một analyzer báo `resource MAY_OPEN_AT_EXIT`. Điều đó chứng minh resource chắc chắn bị leak trên mọi lần chạy không? Điều kiện nào cần để chứng minh `MUST_CLOSED_AT_EXIT`?

### Bài 8 — Đường nhánh không khả thi

```java
static int onlyPositive(int x) {
    if (x <= 0) {
        return 0;
    }
    if (x < 0) {
        throw new IllegalStateException();
    }
    return x;
}
```

Cạnh tới `throw` có khả thi không? Nếu tool vẫn báo warning ở đó, nó có thể đã mất thông tin gì?

### Bài 9 — Liên phương thức

```java
static String echo(String s) { return s; }
static int consume(String s) { return s.length(); }
static int run(String input) { return consume(echo(input)); }
```

Method summary cần lưu fact nào để báo possible NPE ở `consume` khi `input` có thể null?

### Bài 10 — Phân loại kết quả quét

Một báo cáo ghi **0 finding**, nhưng rule taint timeout ở hai class và source set `gateway` bị bỏ qua ngoài dự kiến. Có được kết luận source-to-sink flows trong toàn bộ dự án đều an toàn không? Trạng thái đúng của gate là gì?

### Gợi ý đáp án

- **Bài 1:** Sau nhánh `a != null`, `a` là `NON_NULL`. `a = b` thay giá trị và nullness của `a` theo `b`. Input `a="x"`, `b=null` tới `length()` với null nên gây NPE.
- **Bài 2:** Source là `external`; propagation qua `copied` và nối vào SQL string; sink là `Statement.executeQuery` ở caller. Dùng SQL cố định với placeholder và `PreparedStatement.setString` để bind giá trị.
- **Bài 3:** Nếu `read()` ném `IOException` sau khi mở stream thành công, `close()` không chạy. Sửa bằng `try (InputStream in = Files.newInputStream(path)) { return in.read(); }`.
- **Bài 4:** Có đường `return` bỏ qua unlock; `try { ... } finally { lock.unlock(); }` đặt **sau khi acquire thành công** giúp nhả khóa trên đường rời khối.
- **Bài 5:** `a` và `b` cùng trỏ một `Cell`. `change(b)` ghi field object chung thành null; đọc `a.value` sau đó cũng nhận null, gây NPE.
- **Bài 6:** Có; từ `length>0` và `index=length-1` suy ra `0≤index<length`. Hai khoảng độc lập không giữ quan hệ `index=length-1` và có thể chứa cặp giá trị giả.
- **Bài 7:** Không. `MAY_OPEN_AT_EXIT` còn có thể do đường giả hoặc trường hợp thật chưa đóng. Muốn chứng minh `MUST_CLOSED_AT_EXIT` cần mọi đường thoát khả thi được mô hình đều ở trạng thái closed hoặc chuyển ownership hợp lệ theo hợp đồng.
- **Bài 8:** Không. Để đến `if (x<0)` thứ hai phải qua nhánh `x>0` của guard đầu, nên điều kiện thứ hai luôn false. Công cụ có thể bỏ qua đường điều khiển hoặc không refine khoảng theo guard.
- **Bài 9:** `echo` trả đúng reference tham số trên đường bình thường; `consume` dereference tham số và có thể NPE khi null. Summary truyền nullness qua return và call edges là đủ cho cảnh báo.
- **Bài 10:** Không. Phân tích còn thiếu rule và scope; quality gate cần `INCOMPLETE/UNKNOWN`, dù 0 finding, và lưu danh sách timeout/skipped để xử lý.

## 20. Checklist thực hành và tổng kết

Khi thiết kế hoặc đọc một rule cần theo dõi nhiều lệnh, hãy xác minh:

- [ ] **Rule condition:** Lỗi là điều kiện cụ thể nào ở sink/exit, không chỉ tên method hay hình dạng cú pháp?
- [ ] **Fact source:** Thông tin nguy hiểm xuất phát từ đâu; có đúng kiểu dữ liệu/trạng thái rule quan tâm?
- [ ] **Propagation:** Fact đi qua gán local, field, alias, array, collection, parameter, return thế nào?
- [ ] **Guard/refinement:** Điều kiện true/false có loại đường lỗi không, có bị mất ở join hoặc widening?
- [ ] **Kill/side effects:** Có gán lại biến, sửa heap hoặc lời gọi làm fact cũ không còn đúng?
- [ ] **Exceptional flow:** Có `throw`, `finally` hoặc lời gọi có thể ném làm thay đổi đường đóng resource/nhả lock?
- [ ] **Context/callee:** Có dynamic dispatch, reflection hoặc summary thiếu không?
- [ ] **May/must:** Rule báo nguy cơ có thể xảy ra hay chứng minh vi phạm trên mọi đường?
- [ ] **Model assumptions:** Ngữ nghĩa Java, overflow, alias, concurrency, ownership và contracts có phù hợp?
- [ ] **Scan completeness:** Tệp/rule/module bắt buộc đã được phân tích xong, không timeout hoặc skip bất ngờ?
- [ ] **Triage evidence:** Trace từ source tới sink/exit có đủ thông tin để xác minh hoặc bác bỏ cảnh báo?

**Ghi nhớ:** mẫu lỗi cần theo dõi nhiều lệnh là bài toán **trạng thái di chuyển qua chương trình**. Câu lệnh tạo fact, phép gán và lời gọi lan truyền fact, guard thu hẹp fact, mutation có thể phá fact, join gộp khả năng, còn sink/exit là nơi kiểm tra nghĩa vụ hoặc tiền điều kiện. Static analyzer Java phải kết hợp **CFG, data-flow, abstract interpretation, alias/heap và interprocedural summaries** mới có thể báo có căn cứ. Khi thấy warning, hãy lần vết **nguồn → chuyển trạng thái → điều kiện đường đi → sink**, đồng thời phân biệt khả năng thật với false positive và kiểm tra việc phân tích đã hoàn tất trước khi kết luận mã sạch.
