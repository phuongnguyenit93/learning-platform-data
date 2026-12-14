# Phân tích tiến, phân tích lùi và lựa chọn theo câu hỏi cần trả lời

Trong chương **Luồng dữ liệu** thuộc mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một quyết định quan trọng khi xây quy tắc phân tích tĩnh là **truyền thông tin theo chiều nào của chương trình**. Với cùng đồ thị luồng điều khiển (*Control Flow Graph – CFG*), phân tích **tiến** (*forward data-flow analysis*) truyền kết quả từ các điểm đi trước đến điểm đi sau, còn phân tích **lùi** (*backward data-flow analysis*) truyền yêu cầu hoặc thông tin liên quan từ các điểm sử dụng về những điểm có thể đi tới chúng.

Việc chọn hướng xuất phát từ **câu hỏi cần trả lời**, không phụ thuộc vào việc phân tích nào “nâng cao hơn”. Trong Java, hai hướng phục vụ các quy tắc về khởi tạo biến, giá trị hằng, khả năng `null`, biến còn sống, mã thừa, dữ liệu đi vào API nguy hiểm và nhiều vấn đề khác. Kết hợp với kiểu, ký hiệu, luồng điều khiển, diễn giải trừu tượng và phân tích bytecode, chúng giúp giải thích cảnh báo, kiểm tra *false positive* và triển khai quy tắc trong IDE, build, CI.

## 1. Khung chung: CFG, IN, OUT và hàm chuyển

Một **CFG** gồm các nút (câu lệnh hoặc *basic block*) và cạnh hướng từ bước có thể chạy trước tới bước có thể chạy sau. Với mỗi nút `n`:

- `pred(n)`: tập nút tiền nhiệm có cạnh đi tới `n`.
- `succ(n)`: tập nút kế tiếp có cạnh đi ra từ `n`.
- `IN[n]`: thông tin tại vị trí **ngay trước** khi thực thi `n`.
- `OUT[n]`: thông tin tại vị trí **ngay sau** khi thực thi `n`.
- `F_n`: **hàm chuyển** (*transfer function*) biểu diễn ảnh hưởng của `n` đến thông tin phân tích.
- `⊔` hoặc `meet`: toán tử kết hợp thông tin đến từ nhiều đường đi; phép toán cụ thể thay đổi theo bài toán.

Ví dụ:

~~~java
int cost = 100;
if (member) {
    cost = 80;
}
charge(cost);
~~~

Sơ đồ CFG rút gọn:

~~~mermaid
flowchart TD
    E["Entry: cost = 100"] --> B{"member?"}
    B -->|true| T["cost = 80"]
    B -->|false| J["Điểm hợp nhất"]
    T --> J
    J --> C["charge(cost)"]
    C --> X["Exit"]
~~~

Tại `charge(cost)`, giá trị `cost` phụ thuộc nhánh điều kiện. Phân tích tiến có thể đưa các trạng thái của `cost` từ hai nhánh đến điểm hợp nhất. Phân tích lùi có thể bắt đầu từ việc `charge` sử dụng `cost` và truy tìm những khai báo/phép gán có liên quan.

**Vấn đề cốt lõi:** hai hướng quan sát cùng một chương trình nhưng có **bài toán và điều kiện biên** khác nhau. Chúng không phải là hai cách duyệt CFG tương đương cho mọi quy tắc.

## 2. Phân tích tiến: điều gì đã xảy ra trước khi tới đây?

**Phân tích tiến** truyền thông tin theo chiều cạnh của CFG, bắt đầu từ **điểm vào** (*entry*) hoặc các nguồn thông tin thích hợp. Nó phù hợp khi muốn biết:

- Những định nghĩa/gán giá trị nào **có thể đã tới** một chỗ dùng biến?
- Biến đã **chắc chắn được khởi tạo** trước khi dùng chưa?
- Tại một điểm, giá trị có thể là hằng nào, hoặc có thể `null` không?
- Một dữ liệu được đánh dấu không tin cậy đã lan đến những biểu thức hay API nào?
- Tài nguyên ở trạng thái mở/đóng nào sau một chuỗi thao tác?

### 2.1. Phương trình phân tích tiến

Với một phân tích trên nút cơ bản, dạng tổng quát thường được viết:

\[
IN[n] = \bigsqcup_{p \in pred(n)} OUT[p]
\]

\[
OUT[n] = F_n(IN[n])
\]

Dấu `⊔` ở đây chỉ thao tác **kết hợp phù hợp với miền phân tích**. Nó có thể là **hợp** (`∪`), **giao** (`∩`), hoặc phép kết hợp trên một lattice trừu tượng; không mặc định lúc nào cũng là phép hợp.

Tại `entry` cần cung cấp **điều kiện biên** (*boundary condition*) thay cho việc chỉ dùng công thức tiền nhiệm. Ví dụ, có thể coi các tham số đã được định nghĩa, nhưng chưa biết giá trị cụ thể của chúng. Phân tích cần xác định rõ nó đang mô hình hóa trạng thái nào.

### 2.2. Ví dụ kinh điển: Reaching Definitions

**Reaching definitions** trả lời: **những phép gán/định nghĩa nào có thể là nguồn giá trị đang được đọc tại một nút?**

~~~java
static int price(boolean discount, int quantity) {
    int unit = 100;                 // d1: unit = 100
    if (discount) {
        unit = 80;                  // d2: unit = 80
    }
    int total = unit * quantity;    // u1: đọc unit
    return total;
}
~~~

Xét tập định nghĩa của riêng biến `unit`:

| Vị trí | Tập định nghĩa của `unit` có thể tới sau nút |
|---|---|
| Sau `d1` | `{d1}` |
| Sau `d2` trên nhánh `discount == true` | `{d2}` — `d2` thay thế (*kill*) `d1` |
| Nhánh `discount == false` | `{d1}` |
| Trước `u1`, nơi hai nhánh gặp nhau | `{d1, d2}` |

Cả `d1` lẫn `d2` có thể là nguồn của `unit` tại `u1`, nhưng không có nghĩa hai phép gán cùng cung cấp giá trị trong một lần chạy.

Bài toán này là một **may-analysis**: quan tâm việc **có tồn tại ít nhất một đường** cho phép định nghĩa đi tới chỗ sử dụng. Với một dạng phân tích nội thủ tục đơn giản:

\[
OUT[n] = GEN[n] \cup \bigl(IN[n] \setminus KILL[n]\bigr)
\]

- `GEN[n]`: định nghĩa mới được tạo ở nút `n`.
- `KILL[n]`: các định nghĩa cũ của cùng biến bị ghi đè.
- Tại điểm hợp nhất: thường lấy **hợp** các tập định nghĩa của tiền nhiệm.

Kết quả là xấp xỉ bảo thủ, có thể gồm định nghĩa đến từ một đường CFG có điều kiện thực tế không thỏa. Muốn lọc những đường bất khả thi cần phân tích nhạy theo điều kiện/đường đi.

### 2.3. Ví dụ khác: Nullness và Constant Propagation

~~~java
static int lengthOrZero(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

Một phân tích nullness tiến có thể truyền trạng thái:

~~~text
Entry:           text = MAYBE_NULL
Nhánh true:      text = NULL      -> return 0
Nhánh false:     text = NON_NULL  -> text.length()
~~~

Tại lời gọi `text.length()`, chỉ nhánh `text != null` có thể tới, nên bộ phân tích có cơ sở xem phép truy cập là an toàn về nullness. Thông tin rẽ nhánh đến từ CFG **có gắn điều kiện**, không chỉ từ tập nút tiền nhiệm thuần túy.

Còn **constant propagation** truyền các giá trị trừu tượng như `CONST(5)` hoặc `UNKNOWN`. Khi hai nhánh gán những hằng khác nhau, kết quả sau hợp nhất có thể là “không biết một hằng duy nhất” dù thực tế giá trị chỉ thuộc một tập nhỏ. Đó là hệ quả của miền trừu tượng được chọn.

## 3. Phân tích lùi: điều gì sẽ còn cần đến ở phía sau?

**Phân tích lùi** truyền thông tin **ngược chiều cạnh CFG**. Nó phù hợp khi muốn biết:

- Giá trị hiện tại của biến có **thể được dùng trong tương lai** trước khi bị ghi đè không?
- Một biểu thức có **chắc chắn sẽ được tính** trên mọi đường từ đây tới điểm kết thúc không?
- Để một phép kiểm tra ở cuối thành công, những điều kiện/giá trị ở đầu cần có là gì?
- Kết quả tại một **sink** có thể phụ thuộc những nguồn hoặc phép gán nào (truy vết phụ thuộc ngược)?
- Một câu lệnh gán có thật sự cần thiết cho hành vi về sau không?

Trong phân tích lùi, thường viết:

\[
OUT[n] = \bigsqcup_{s \in succ(n)} IN[s]
\]

\[
IN[n] = F_n(OUT[n])
\]

Ở đây `OUT[n]` là thông tin từ phía **sau nút** được tổng hợp từ các successor, rồi `F_n` truyền ngược qua hành động của nút để có `IN[n]`.

Điều kiện biên thường được đặt tại **exit** hoặc các nút đích quan tâm; ví dụ đối với biến sống nội thủ tục, không có biến cục bộ nào cần được giữ sống sau khi phương thức kết thúc. Cách xử lý nhiều exit, ngoại lệ hoặc các giá trị có thể quan sát bên ngoài tùy phạm vi phân tích.

### 3.1. Ví dụ kinh điển: Live Variables

Một biến **live** tại vị trí `p` nếu **tồn tại một đường** từ `p` đến một lần **đọc** giá trị hiện tại của biến đó **trước khi có phép gán mới** vào biến. Đây là bài toán **lùi**, kiểu **may-analysis**, với hợp (`∪`) tại điểm rẽ nhánh.

Ví dụ:

~~~java
static int calculate(int input) {
    int a = input + 1; // n1
    int b = 42;        // n2
    int result = a * 2;// n3
    return result;     // n4
}
~~~

- Giá trị của `a` tại sau `n1` vẫn **live** vì `n3` sẽ đọc nó.
- Giá trị gán cho `b` tại `n2` **không được đọc trước khi kết thúc**, nên `b` không live sau `n2`.
- Giá trị `result` sau `n3` live vì `n4` dùng nó.
- Điều này gợi ý `int b = 42;` là một phép gán không có tác động hữu ích trong ví dụ, nhưng **phân tích live biến đơn thuần không đủ để xóa mọi câu lệnh gán**. Nếu biểu thức bên phải có tác dụng phụ hoặc có thể ném ngoại lệ, xóa cả câu lệnh có thể đổi hành vi.

Với một đơn vị phân tích là nút:

\[
IN[n] = USE[n] \cup \bigl(OUT[n] \setminus DEF[n]\bigr)
\]

\[
OUT[n] = \bigcup_{s \in succ(n)} IN[s]
\]

Trong đó:

- `USE[n]`: tập biến có giá trị được **đọc** ở nút trước khi bị định nghĩa lại trong nút ấy.
- `DEF[n]`: tập biến được **định nghĩa/ghi** ở nút.
- Phép `\` là **hiệu tập hợp**, không phải toán tử riêng của Java.

Lưu ý: khi một nút biểu diễn cả **basic block**, `USE` của block chỉ chứa các biến được đọc **trước mọi lần định nghĩa trong block**; `DEF` cần được tính nhất quán theo thứ tự lệnh. Với nút ở cấp câu lệnh đơn giản, cách tính dễ hơn.

### 3.2. Ví dụ có nhánh: một biến chỉ sống trên một đường cũng được xem là live

~~~java
static void choose(boolean print, int input) {
    int value = input + 1;
    if (print) {
        System.out.println(value);
    }
    System.out.println("done");
}
~~~

Tại điểm **ngay sau** `int value = input + 1`, `value` live vì đường `print == true` có đọc biến. Trên nhánh `print == false` không có lần đọc nào, nhưng phân tích may-liveness vẫn giữ `value` trong tập live sau phép gán.

Nếu muốn chứng minh **mọi đường** đều đọc giá trị, đó là một câu hỏi khác, cần một loại tính chất *must* và cách xử lý đường đi riêng.

### 3.3. Ví dụ một chương trình Java chạy được: liveness theo hướng lùi

Đoạn Java sau mô phỏng bốn nút `n1 ... n4` ở ví dụ trên, dùng CFG đã dựng sẵn. Thuật toán cập nhật `OUT` từ các successor, sau đó suy ra `IN`. Nó lặp đến khi trạng thái ổn định.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public class BackwardLivenessDemo {
    public static void main(String[] args) {
        // n1: a = input + 1
        // n2: b = 42
        // n3: result = a * 2
        // n4: return result
        List<Set<String>> use = List.of(
            Set.of("input"), Set.of(), Set.of("a"), Set.of("result")
        );
        List<Set<String>> def = List.of(
            Set.of("a"), Set.of("b"), Set.of("result"), Set.of()
        );
        Map<Integer, List<Integer>> successors = Map.of(
            0, List.of(1), 1, List.of(2), 2, List.of(3), 3, List.of()
        );

        int count = use.size();
        List<Set<String>> in = new ArrayList<>();
        List<Set<String>> out = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            in.add(new HashSet<>());
            out.add(new HashSet<>());
        }

        boolean changed;
        do {
            changed = false;
            for (int i = count - 1; i >= 0; i--) {
                Set<String> newOut = new HashSet<>();
                for (int next : successors.getOrDefault(i, List.of())) {
                    newOut.addAll(in.get(next));
                }

                Set<String> newIn = new HashSet<>(newOut);
                newIn.removeAll(def.get(i));
                newIn.addAll(use.get(i));

                if (!newOut.equals(out.get(i)) || !newIn.equals(in.get(i))) {
                    out.set(i, newOut);
                    in.set(i, newIn);
                    changed = true;
                }
            }
        } while (changed);

        for (int i = 0; i < count; i++) {
            System.out.printf("n%d: IN=%s, OUT=%s%n",
                i + 1, new TreeSet<>(in.get(i)), new TreeSet<>(out.get(i)));
        }
    }
}
~~~

Chạy với JDK 11+:

~~~bash
javac BackwardLivenessDemo.java
java BackwardLivenessDemo
~~~

Kết quả đối với CFG này:

~~~text
n1: IN=[input], OUT=[a]
n2: IN=[a], OUT=[a]
n3: IN=[a], OUT=[result]
n4: IN=[result], OUT=[]
~~~

`b` không xuất hiện trong `OUT[n2]` vì không có lệnh nào về sau đọc giá trị của nó. Còn `a` vẫn live xuyên qua `n2` vì sẽ được đọc ở `n3`. Ví dụ này chỉ xử lý **biến cục bộ và tham số** trên một CFG tuyến tính; không phân tích alias, field, tác dụng phụ, ngoại lệ hay tự tạo CFG từ mã nguồn Java.

## 4. Phân biệt hướng (tiến/lùi) với tính chất (may/must)

Hai trục phân loại **độc lập**:

- **Hướng tiến/lùi:** dữ liệu phân tích được truyền theo chiều các cạnh CFG hay ngược chiều?
- **May/must:** cần biết một sự kiện xảy ra trên **ít nhất một đường** hay trên **mọi đường** có liên quan?

| Bài toán điển hình | Hướng | May / Must | Cách kết hợp thường gặp |
|---|---|---|---|
| **Reaching definitions**: định nghĩa nào có thể đến điểm dùng | Tiến | May | **Hợp** tập định nghĩa của tiền nhiệm |
| **Definite assignment**: biến chắc chắn được gán trước khi dùng | Tiến | Must | **Giao** tập biến đã gán trên các đường vào |
| **Available expressions**: biểu thức đã được tính trên mọi đường và toán hạng không đổi | Tiến | Must | **Giao** tập biểu thức khả dụng |
| **Live variables**: biến có thể còn được đọc trước khi bị ghi đè | Lùi | May | **Hợp** tập biến live của successor |
| **Very busy / anticipable expressions**: biểu thức sẽ được tính trên mọi đường trước khi toán hạng thay đổi (với mô hình exit thích hợp) | Lùi | Must | **Giao** tập biểu thức của successor |
| **Backward slicing**: đầu vào/phép gán nào có thể ảnh hưởng một kết quả đích | Đi ngược phụ thuộc | May (thường là phụ thuộc có thể có) | Tùy đồ thị phụ thuộc và chiến lược tìm kiếm |
| **Taint propagation từ nguồn**: dữ liệu không tin cậy có thể đến sink | Tiến thường gặp | May | Hợp/xấp xỉ trạng thái taint theo cạnh |
| **Weakest precondition**: điều kiện đầu cần thỏa để hậu điều kiện được đảm bảo | Lùi | Liên quan bảo đảm (*must*) | Biến đổi điều kiện logic; không đơn giản chỉ là hợp/giao tập |

Không nên lấy **hợp = tiến** hoặc **giao = lùi** làm quy tắc nhớ. Một phân tích tiến kiểu *must* thường dùng giao; một phân tích lùi kiểu *may* thường dùng hợp.

### 4.1. Ví dụ ngắn: may và must cho cùng tình huống

~~~java
int id;
if (useCached) {
    id = cachedId;
} else {
    id = loadId();
}
consume(id);
~~~

Ở trước `consume(id)`:

- **Reaching definitions (tiến/may):** hai định nghĩa của `id` có thể tới.
- **Definite assignment (tiến/must):** `id` đã được gán trên **mọi nhánh**, nên phép đọc hợp lệ.
- **Liveness (lùi/may):** giá trị hiện tại của `id` live trước `consume` vì sắp được đọc.

Ba kết quả không mâu thuẫn; chúng trả lời ba câu hỏi khác nhau. Với mã sửa thành chỉ gán `id` trong một nhánh, Java có thể từ chối biên dịch do biến cục bộ chưa được gán chắc chắn trước khi đọc. Đó là một minh họa cho tính chất **must**.

## 5. Chọn hướng từ câu hỏi cụ thể của quy tắc

Một cách thực dụng là viết lại yêu cầu dưới dạng câu hỏi về **nguồn thông tin** và **điểm đích**:

| Câu hỏi | Điểm xuất phát tự nhiên | Hướng có lợi |
|---|---|---|
| Giá trị tham số có thể là `null` khi tới `user.getName()` không? | Trạng thái tham số, phép gán và các nhánh bảo vệ | Tiến, có tinh chỉnh theo cạnh |
| Những phép gán nào có thể tạo ra giá trị `price` tại phép tính? | Các định nghĩa của `price` | Tiến (reaching definitions); cũng có thể truy ngược def-use theo một use cụ thể |
| Giá trị `temp` sau phép gán có bao giờ được dùng không? | Những chỗ dùng `temp` ở phía sau | Lùi (liveness) |
| Những dữ liệu nào ảnh hưởng một báo cáo/kết quả cụ thể? | Giá trị kết quả hoặc biểu thức sink | Truy ngược quan hệ phụ thuộc (*backward slicing*) |
| Dữ liệu request có thể lan đến lời gọi `Statement.executeQuery(String)` không? | Nguồn không tin cậy được xác định | Tiến (taint), hoặc truy ngược từ sink để thu hẹp phạm vi |
| Biểu thức `a + b` có chắc chắn đã được tính trước nút này? | Các lần tính và phép gán vào `a`, `b` phía trước | Tiến/must (available expressions) |
| Biểu thức nào chắc chắn sẽ còn được tính trước khi các toán hạng thay đổi? | Các điểm tính biểu thức ở phía sau | Lùi/must (very busy expressions) |
| Muốn bảo đảm câu lệnh cuối không lỗi, trạng thái trước đoạn mã cần điều kiện gì? | Hậu điều kiện của đoạn mã | Lùi qua phép suy luận tiền điều kiện |

Nếu mục tiêu là **một điểm sink duy nhất**, truy ngược từ sink có thể loại bỏ nhiều phần chương trình không liên quan. Nếu có **một tập nguồn không tin cậy xác định** và cần tìm mọi sink chúng có thể tới, phân tích tiến thường thuận tiện hơn. Nhiều công cụ bảo mật phối hợp **cả hai hướng**.

## 6. Cùng ví dụ bảo mật: truy vết tiến từ source và lùi từ sink

Xét một ví dụ JDBC giả định `rawName` có thể được lấy từ HTTP request chưa được tin cậy:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class SearchService {
    void search(Connection db, String rawName, boolean defaultMode)
            throws SQLException {
        String filter = "enabled = TRUE";             // d1

        if (!defaultMode) {
            filter = "name = '" + rawName + "'";      // d2
        }

        String sql = "SELECT id FROM users WHERE " + filter;
        try (Statement st = db.createStatement()) {
            st.executeQuery(sql).close();             // sink
        }
    }
}
~~~

Ở đây `rawName` là một **nguồn giả định** của dữ liệu không tin cậy; tên tham số tự nó không chứng minh dữ liệu có nguồn gốc từ request. Trong một ứng dụng thật, bộ phân tích cần theo dõi từ controller/framework hoặc contract đã cấu hình.

### 6.1. Phân tích tiến từ source

Một phân tích *taint* tiến có thể:

1. Gắn nhãn `TAINTED` cho `rawName` tại điểm vào nếu caller cung cấp dữ liệu không tin cậy.
2. Trên nhánh `!defaultMode`, phép nối chuỗi làm `filter` có taint.
3. Trên nhánh còn lại, `filter` nhận chuỗi hằng, không có taint từ `rawName`.
4. Tại điểm hợp nhất trước khi tạo `sql`, trạng thái bảo thủ cho `filter` là **có thể bị taint**.
5. Phép nối tạo `sql`, rồi giá trị này được truyền tới `Statement.executeQuery(String)`.

~~~mermaid
flowchart TD
    S["Source: rawName (tainted)"] --> B{"!defaultMode?"}
    B -->|true| T["filter = 'name = ' + rawName (tainted)"]
    B -->|false| C["filter = 'enabled = TRUE' (clean)"]
    T --> J["Join: filter MAYBE_TAINTED"]
    C --> J
    J --> Q["sql = constant + filter"]
    Q --> K["Sink: Statement.executeQuery(sql)"]
~~~

Có một **đường giá trị có nguy cơ** đến sink nếu `defaultMode == false`. Điều đó đủ để một rule bảo mật kiểu may-taint đưa ra cảnh báo có điều kiện; không có nghĩa mọi lần gọi `search` đều bị tấn công.

### 6.2. Phân tích lùi từ sink

Bắt đầu từ đối số `sql` của `executeQuery(sql)`, một bộ **backward slicing** có thể:

1. Tìm phép gán đã tạo `sql`.
2. Theo quan hệ dữ liệu đến biến `filter`.
3. Tìm các định nghĩa `d1` và `d2` có thể tới điểm dùng `filter`.
4. Với `d2`, lần theo phép nối chuỗi về `rawName`.
5. Với `d1`, xác nhận đây là chuỗi hằng.
6. Kết hợp với điều kiện rẽ nhánh để xây **đường chứng cứ** từ `rawName` tới sink.

**Quan trọng:** backward slicing là phép duyệt **quan hệ phụ thuộc dữ liệu/điều khiển** (thường xây từ CFG, def-use và thông tin ngữ nghĩa); nó không đồng nhất với việc chạy đảo ngược CFG một cách máy móc. Phép truy vết có thể tìm **ứng viên nguồn** nhưng muốn kết luận có SQL injection phải xác nhận kiểu API, phép biến đổi dữ liệu, tính khả thi của đường đi và khả năng có biện pháp bảo vệ phù hợp.

### 6.3. Cách sửa thay đổi đường dữ liệu

Đối với truy vấn có điều kiện tra cứu tên, một cách viết an toàn hơn là dùng câu SQL cố định và tham số hóa:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

class SafeSearchService {
    void search(Connection db, String rawName, boolean defaultMode)
            throws SQLException {
        String sql = defaultMode
            ? "SELECT id FROM users WHERE enabled = TRUE"
            : "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            if (!defaultMode) {
                ps.setString(1, rawName);
            }
            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

Giá trị `rawName` được **bind như dữ liệu** qua `setString(...)`. Không nên ghép giá trị không tin cậy vào **cấu trúc câu SQL** (tên bảng, cột hoặc toán tử) rồi cho rằng chỉ dùng `PreparedStatement` là đủ an toàn. Nếu cần SQL động cho identifier, phải chọn từ danh sách cho phép, không áp dụng placeholder `?` tùy tiện cho tên bảng/cột.

Trong cả hai cách phân tích, **ký hiệu API** cho phép phân biệt `Statement.executeQuery(String)` với `PreparedStatement.executeQuery()`. Kiểu, CFG và luồng dữ liệu phối hợp mới giúp thông điệp cảnh báo chính xác.

## 7. Thuật toán worklist: lặp đến điểm cố định

Một CFG có vòng lặp tạo chu trình, vì vậy một lượt duyệt thường **không đủ**. Phân tích tiến hoặc lùi thường dùng thuật toán **worklist**, liên tục cập nhật trạng thái cho đến khi không còn thay đổi.

### 7.1. Pseudocode hai hướng

**Tiến** (các tên hàm mang tính minh họa):

~~~text
IN[entry] = boundary
khởi tạo IN/OUT các nút khác phù hợp miền phân tích
worklist = các nút cần xử lý

while worklist chưa rỗng:
    n = lấy một nút
    newIN = combine(OUT[p] với p thuộc pred(n))
    nếu n là entry: kết hợp/xử lý boundary thích hợp
    newOUT = transferForward(n, newIN)

    nếu IN[n] hoặc OUT[n] thay đổi:
        lưu trạng thái mới
        đưa succ(n) vào worklist
~~~

**Lùi**:

~~~text
OUT[exit] = boundary
khởi tạo IN/OUT các nút khác phù hợp miền phân tích
worklist = các nút cần xử lý

while worklist chưa rỗng:
    n = lấy một nút
    newOUT = combine(IN[s] với s thuộc succ(n))
    nếu n là exit: kết hợp/xử lý boundary thích hợp
    newIN = transferBackward(n, newOUT)

    nếu IN[n] hoặc OUT[n] thay đổi:
        lưu trạng thái mới
        đưa pred(n) vào worklist
~~~

Trong thực thi, cách gán boundary, xử lý entry/exit tổng hợp, khởi tạo **top/bottom** và thứ tự xử lý nút cần nhất quán với loại phân tích (may/must), miền giá trị và chiều truyền. Không nên sao chép nguyên pseudocode mà bỏ qua điều kiện biên.

### 7.2. Vì sao và khi nào thuật toán dừng?

Với miền hữu hạn (ví dụ tập biến/định nghĩa trên CFG hữu hạn) và hàm chuyển đơn điệu, việc cập nhật theo chiều thứ tự được chọn sẽ đạt **điểm cố định**. Với miền vô hạn (như khoảng số nguyên), công cụ có thể dùng **widening** để bảo đảm kết thúc và **narrowing** để cải thiện độ chính xác.

Ví dụ ở vòng lặp:

~~~java
int value = 0;
while (condition()) {
    value++;
}
consume(value);
~~~

Nếu cố giữ mọi giá trị cụ thể có thể của `value`, số lượng trạng thái có thể tăng rất lớn. Một phân tích khoảng có thể xấp xỉ giá trị bằng `[0, +∞)` ở một số điểm, thay vì liệt kê mọi số nguyên. Xấp xỉ rộng giúp phân tích kết thúc nhưng có thể tạo cảnh báo *may* chưa chắc xảy ra trên đường chạy thực.

### 7.3. Thứ tự duyệt có liên quan đến hiệu năng

Nếu lan truyền **tiến**, xử lý các nút gần entry trước thường giúp thông tin truyền thuận chiều nhanh hơn. Với phân tích **lùi**, xử lý các nút gần exit trước có thể hiệu quả hơn. Ở CFG có vòng lặp, thứ tự thích hợp (ví dụ reverse postorder hoặc biến thể) có thể giảm số lần cập nhật, nhưng **không làm thay đổi định nghĩa của bài toán**.

## 8. Những yếu tố có thể làm thay đổi kết quả

### 8.1. Nhánh, hợp nhất và đường đi không khả thi

~~~java
static void check(int n) {
    if (n < 0) {
        return;
    }
    if (n < 0) {
        warn(); // không khả thi nếu n không đổi
    }
}
~~~

Một phân tích *path-insensitive* có thể gộp thông tin và cho rằng một đường tới `warn()` tồn tại trên CFG, mặc dù điều kiện mâu thuẫn. Một phân tích nhạy theo đường đi hoặc có truyền ràng buộc mạnh hơn có thể loại đường này. **Hướng tiến/lùi không tự quyết định path sensitivity.**

### 8.2. Ngoại lệ và kết thúc bất thường

~~~java
static void process(Resource resource) {
    resource.open();
    resource.write();  // có thể ném ngoại lệ
    resource.close();
}
~~~

Nếu `write()` ném ngoại lệ, `close()` có thể không chạy; một quy tắc về resource leak phải xét **cạnh ngoại lệ**. Phân tích tiến có thể theo dõi trạng thái tài nguyên từ `open()`, còn phân tích lùi có thể kiểm tra từ các điểm exit xem tài nguyên cần được đóng trước khi thoát. Cả hai đều phải có CFG và mô hình API hợp lý.

Trong ứng dụng Java, `try-with-resources` là cách thông dụng để bảo đảm gọi `close()` theo cơ chế ngôn ngữ khi rời khối. Tuy nhiên, hành vi ngoại lệ phát sinh trong lúc đóng vẫn cần được mô hình hóa nếu rule xét chi tiết.

### 8.3. Phạm vi nội thủ tục và liên thủ tục

- **Intraprocedural:** phân tích trong một phương thức, dùng summary/xấp xỉ ở các lời gọi ngoài phạm vi.
- **Interprocedural:** theo dữ liệu và điều khiển xuyên qua nhiều phương thức; có thể cần call graph, phân giải override, context sensitivity và summary cho thư viện.
- **Aliasing:** hai biến tham chiếu cùng đối tượng; ghi qua một tham chiếu có thể ảnh hưởng trạng thái quan sát qua tham chiếu kia.
- **Reflection, dynamic proxies, dependency injection:** có thể khiến đích gọi khó xác định và yêu cầu mô hình bổ sung.
- **Concurrency:** quan hệ happens-before, dữ liệu chia sẻ và đồng bộ có thể làm phân tích tuần tự không còn đủ để suy luận hành vi.

Hướng truyền thông tin chỉ là **một chiều thiết kế**. Độ chính xác còn phụ thuộc miền trừu tượng, phạm vi, ngữ nghĩa ngôn ngữ, mô hình thư viện và chi phí phân tích.

## 9. Mã nguồn, bytecode và công cụ Java

Phân tích dữ liệu có thể bắt đầu từ:

1. **Mã nguồn `.java`:** parser xây AST, compiler phân giải kiểu/ký hiệu; CFG và quan hệ def-use được xây từ câu lệnh, biểu thức và hiệu ứng của chúng.
2. **Bytecode `.class`/`.jar`:** phân tích các chỉ thị JVM, local slots, operand stack, cạnh nhảy và bảng xử lý ngoại lệ; nhiều công cụ tạo biểu diễn trung gian (*IR*) để dễ tính data flow.

Không phải mỗi dòng nguồn ứng với một nút bytecode; các cấu trúc như short-circuit, `try/finally`, lambda hoặc generic có thể biên dịch thành nhiều chỉ thị. Khi đọc cảnh báo từ bytecode, cần hiểu đường dữ liệu là **đường qua các lệnh/giá trị trung gian**, đôi khi được ánh xạ ngược về vị trí Java.

Ví dụ về công cụ trong hệ sinh thái Java (đặc điểm thường gặp, không phải ranh giới tuyệt đối):

| Công cụ | Mối liên hệ với bài toán |
|---|---|
| **Checkstyle** | Chủ yếu kiểm tra quy tắc style/cấu trúc nguồn; ít phù hợp cho suy luận data flow sâu |
| **PMD** | Có quy tắc AST và một số cơ chế phân tích dữ liệu tùy rule/phiên bản |
| **Error Prone** | Dùng ngữ cảnh compiler Java, AST, kiểu/ký hiệu; rule có thể khai thác suy luận theo mẫu |
| **SpotBugs** | Phân tích bytecode, áp dụng nhiều detector liên quan CFG và data flow |
| **Các bộ phân tích bảo mật chuyên dụng** | Có thể dùng taint analysis liên thủ tục từ source đến sink hoặc truy vết ngược từ sink |

Không nên đánh đồng tên công cụ với một thuật toán đơn lẻ; mức hỗ trợ và cách cấu hình phụ thuộc phiên bản.

## 10. Đọc cảnh báo và lựa chọn phân tích khi tích hợp IDE, build, CI

Với một cảnh báo giả định:

~~~text
SearchService.java:15
POSSIBLE_SQL_INJECTION:
Untrusted rawName may reach Statement.executeQuery(String)
Path: rawName -> filter (conditional assignment) -> sql -> executeQuery
~~~

Đọc cảnh báo theo bốn câu hỏi:

1. **Thông tin khởi phát ở đâu?** Nguồn taint nào đã được đánh dấu, hoặc sink nào được dùng để truy ngược?
2. **Hướng phân tích đã trả lời điều gì?** Phân tích tiến có thể chứng minh *có đường truyền giá trị*; backward slicing có thể liệt kê các nguồn phụ thuộc nhưng không tự xác nhận tất cả là nguồn nguy hiểm.
3. **Điểm hợp nhất có làm mất độ chính xác không?** Một nhánh sạch và một nhánh có taint thường cho trạng thái **có thể tainted**, không phải chắc chắn tainted.
4. **Đường báo có thực sự khả thi và API có đúng không?** Kiểm tra nhánh, ngoại lệ, sanitizer, kiểu/ký hiệu API, classpath và mô hình thư viện trước khi phân loại *true positive* hay *false positive*.

Các bước đưa quy tắc vào dự án:

- **Thiết kế rule:** viết câu hỏi rõ ràng, chọn tiến/lùi, may/must, miền trạng thái và giả định cần có. Chuẩn bị ví dụ phải cảnh báo và ví dụ không được cảnh báo.
- **Trong IDE:** ưu tiên phân tích cục bộ hoặc summary nhanh để phản hồi khi lập trình; giải thích khi kết quả tạm thời chưa xác định do mã đang gõ dở.
- **Trong build:** chạy với đúng JDK, dependencies, source level và bytecode cần thiết; quản lý ruleset để kết quả tái lập.
- **Trong CI:** công bố rule, mức nghiêm trọng, vị trí, các bước chứng cứ và khác biệt so với baseline; ưu tiên cảnh báo mới có khả năng ảnh hưởng cao.
- **Triage và cải tiến:** xác minh đường dữ liệu, điều kiện rẽ nhánh, alias và API. Khi cảnh báo sai, ghi nguyên nhân, tinh chỉnh rule hoặc suppression hẹp; khi sửa lỗi, chạy lại phân tích.

Không nên kết luận một quy tắc chắc chắn đúng chỉ vì nó sử dụng *data flow*. **Chất lượng phụ thuộc mức chính xác của thông tin, giả định và cách diễn giải kết quả**, trong cả phân tích tiến lẫn phân tích lùi.

## 11. Bài tập tự kiểm tra

### Bài 1. Chọn hướng

~~~java
int temporary = calculate();
int result = input * 2;
return result;
~~~

Muốn xem phép gán `temporary` có giá trị được sử dụng về sau không, nên chọn phân tích tiến hay lùi? Hãy nêu tên bài toán.

### Bài 2. Reaching definitions và definite assignment

~~~java
int score = 0;                // d1
if (passed) {
    score = 10;               // d2
}
publish(score);
~~~

Tại `publish(score)`, những định nghĩa nào **có thể** tới? `score` có **chắc chắn được gán** trên mọi đường hay không? Hai câu trả lời có mâu thuẫn không?

### Bài 3. May và must

Hai nhánh gặp nhau trước `use(x)`. Nhánh A gán `x = 1`, nhánh B không gán `x`. Nếu `x` là biến cục bộ chưa được gán trước đó, phép đọc `x` có hợp lệ trong Java không? Phân tích tiến/must cần kết hợp trạng thái theo phép gì?

### Bài 4. Taint bảo mật

~~~java
String value = request.getParameter("q");
String safe = value == null ? "" : value.trim();
stmt.executeQuery("SELECT * FROM t WHERE name = '" + safe + "'");
~~~

Nếu `request.getParameter` là nguồn không tin cậy, tại sao `trim()` không xóa nguy cơ SQL injection? Một phân tích tiến nên theo dõi điều gì? Truy vết lùi từ `executeQuery` cần tìm những bước nào?

### Bài 5. Vòng lặp

~~~java
int i = 0;
while (i < limit) {
    i++;
}
System.out.println(i);
~~~

Tại sao thuật toán luồng dữ liệu có thể phải duyệt vòng lặp nhiều lần? Việc duyệt lùi có nghĩa chạy ngược mã Java không?

### Gợi ý đáp án

1. Chọn **lùi/live-variable analysis** để xem giá trị `temporary` có được đọc trước khi bị ghi đè hay không. Trong ví dụ nó không được đọc. Tuy vậy không được xóa `calculate()` nếu lời gọi có tác dụng phụ/có thể ném ngoại lệ mà chưa xem xét.
2. **Reaching definitions (tiến/may):** `{d1, d2}`. **Definite assignment (tiến/must):** `score` được gán trên mọi đường do `d1` nằm trước điều kiện. Hai bài toán hỏi khác nhau nên không mâu thuẫn.
3. **Không hợp lệ** nếu có đường đi tới `use(x)` mà `x` chưa được gán. Với definite assignment, ở điểm hợp nhất cần thông tin “đã gán” đúng trên **mọi đường**; dạng tập đơn giản dùng **giao**.
4. `trim()` chỉ loại khoảng trắng đầu/cuối, không vô hiệu hóa cú pháp SQL nguy hiểm. Phân tích tiến theo dữ liệu request → `value` → `safe` → phép nối SQL → sink; truy vết lùi từ đối số `executeQuery` qua phép nối và các phép gán tới `getParameter`, đồng thời xét đường có thể thực thi và API thật. Cách sửa thường là `PreparedStatement` và binding tham số phù hợp.
5. Cạnh quay lại đầu vòng tạo chu trình; kết quả truyền qua một vòng có thể làm trạng thái đầu vòng thay đổi, nên phải lặp đến điểm cố định/xấp xỉ ổn định. **Phân tích lùi** truyền **thông tin phân tích** ngược cạnh CFG; chương trình Java vẫn thực thi theo quy tắc bình thường.

## 12. Những điều cần nhớ

- **Phân tích tiến:** “Với những gì đã xảy ra trước đây, trạng thái nào có thể/chắc chắn đúng tại đây?” Điển hình là reaching definitions, definite assignment, constant/nullness/taint propagation.
- **Phân tích lùi:** “Để những thao tác phía sau hoạt động hoặc được sử dụng, thông tin nào cần còn đúng ở đây?” Điển hình là liveness, very busy expressions, weakest preconditions và truy vết phụ thuộc ngược.
- **May/must độc lập với hướng:** may thường kết hợp các khả năng, must cần bằng chứng trên mọi đường; toán tử hợp/giao phụ thuộc miền và cách biểu diễn thông tin.
- **CFG quyết định đường truyền; transfer function quyết định tác động của lệnh; join/meet xử lý điểm hợp nhất; worklist tìm điểm cố định** khi có vòng lặp.
- **Một cảnh báo có ý nghĩa khi chỉ rõ câu hỏi, hướng suy luận, các giả định và đường chứng cứ.** Đối với mã Java thực tế, còn cần kiểu/ký hiệu, ngoại lệ, alias, mô hình thư viện và đôi khi phân tích liên thủ tục.

Câu hỏi nên đặt trước khi chọn thuật toán là: **“Mình cần truyền bằng chứng từ nơi thông tin được tạo đến nơi sử dụng, hay cần truy ngược từ nơi cần kết quả để biết những thông tin nào ảnh hưởng tới nó?”**
