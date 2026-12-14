# Điểm rẽ nhánh, điểm hợp nhất và khả năng đi tới một nút

Trong chương **Luồng điều khiển** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, ta tìm hiểu ba khái niệm nền tảng của **đồ thị luồng điều khiển** (*Control Flow Graph*, **CFG**): **điểm rẽ nhánh**, **điểm hợp nhất** và **khả năng đi tới một nút** (*reachability*).

Đây là cơ sở để một công cụ phân tích tĩnh mã nguồn hoặc bytecode Java suy luận liệu một lệnh có thể được thực thi, liệu kiểm tra `null` đã bảo vệ một phép truy cập, liệu tài nguyên có thể bị bỏ quên khi đi qua nhánh ngoại lệ, hoặc liệu dữ liệu đầu vào có thể tới API nhạy cảm hay không. Những kết quả ấy giúp người phát triển đọc cảnh báo, nhận diện *false positive*, và cấu hình các quy tắc trong IDE, build, CI.

## 1. Từ mã nguồn Java đến đồ thị luồng điều khiển

**AST** (cây cú pháp trừu tượng) cho biết một biểu thức, câu lệnh hoặc khai báo nằm ở đâu trong cấu trúc mã. **CFG** cho biết **sau một bước thực thi, chương trình có thể chuyển đến bước nào**.

Một CFG thường có:

- **Nút (*node*)**: có thể biểu diễn một câu lệnh, một biểu thức, hoặc cả **khối cơ bản** (*basic block*) — đoạn lệnh liên tiếp với một điểm vào và một điểm ra theo luồng điều khiển thông thường.
- **Cạnh có hướng (*directed edge*)**: biểu diễn khả năng chuyển điều khiển từ nút này sang nút khác. Có thể mang nhãn `true`, `false`, cạnh ngoại lệ, cạnh quay lại vòng lặp, v.v.
- **Nút vào (*entry*)**: điểm bắt đầu của hàm hoặc vùng được phân tích.
- **Nút ra (*exit*)**: điểm kết thúc được mô hình hóa. Một phương thức có thể có nhiều lệnh `return` hoặc `throw`; một CFG có thể gom chúng về nút ra tổng hợp, hoặc giữ các loại nút ra riêng.

**Lưu ý:** hình dạng CFG phụ thuộc mức hạt (*granularity*) và công cụ. Một parser có thể cung cấp AST, còn một công cụ phân tích dùng IR hoặc bytecode để xây CFG. Không nên coi mỗi dòng mã nguồn luôn bằng một nút CFG.

### Ví dụ đầu tiên

~~~java
static int evaluate(int points) {
    int result = 0;
    if (points >= 50) {
        result = 1;
    } else {
        result = -1;
    }
    return result;
}
~~~

Một CFG rút gọn ở mức khối:

~~~mermaid
flowchart TD
    A["Entry: result = 0"] --> B{"points >= 50?"}
    B -->|true| C["result = 1"]
    B -->|false| D["result = -1"]
    C --> E["return result"]
    D --> E
    E --> F["Exit"]
~~~

Trong đó:

- `B` là **điểm rẽ nhánh** (*branch point*): điều kiện quyết định cạnh tiếp theo.
- `C` và `D` là hai nhánh thay thế nhau của câu lệnh `if/else`.
- `E` là **điểm hợp nhất** (*join/merge point*) của hai nhánh.
- Từ `Entry`, ta **có đường đi** tới tất cả các nút được vẽ; tuy nhiên, **trong một lần gọi** chỉ một trong `C` hoặc `D` được thực thi, tùy `points`.

## 2. Điểm rẽ nhánh là gì?

Một điểm rẽ nhánh là nơi CFG có **nhiều cạnh điều khiển đi ra**, thường ứng với một quyết định hoặc nhiều kết quả có thể xảy ra. Với một phép kiểm tra boolean thông thường, ta có hai cạnh `true` và `false`.

Ví dụ:

~~~java
if (ready) {
    submit();
}
logAttempt();
~~~

Luồng điều khiển có thể được phác như sau:

~~~mermaid
flowchart TD
    A{"ready?"} -->|true| B["submit()"]
    A -->|false| C["logAttempt()"]
    B --> C
    C --> D["Tiếp tục"]
~~~

Nếu `ready == false` thì `submit()` bị bỏ qua nhưng `logAttempt()` vẫn có thể được thực thi. Với `if` không có `else`, cạnh `false` thường đi thẳng đến phần sau câu lệnh `if`.

### 2.1. Những cấu trúc Java tạo rẽ nhánh

| Cấu trúc | Các khả năng chuyển tiếp | Điều cần chú ý |
|---|---|---|
| `if / else` | Điều kiện đúng hoặc sai | Nhánh `else` có thể vắng mặt; mỗi nhánh có thể kết thúc sớm |
| `while`, `for`, `do-while` | Vào thân vòng lặp hoặc thoát | Có cạnh **quay lại** (*back edge*); `break`, `continue` đổi đích |
| `switch` | Chọn nhánh theo giá trị biểu thức | `switch` kiểu cũ có thể *fall-through*; cú pháp mũi tên tránh fall-through giữa các nhánh |
| `&&`, `\|\|` | Có thể bỏ qua đánh giá vế phải | *Short-circuit* tạo nhánh ngay bên trong biểu thức |
| `?:` | Chọn biểu thức bên trái hoặc bên phải dấu `:` | Không phải luôn đánh giá cả hai biểu thức |
| `try / catch / finally` | Đường bình thường hoặc ngoại lệ | Cần mô hình hóa cạnh ngoại lệ và hành vi `finally` |
| `return`, `throw` | Rời vùng hiện tại hoặc chuyển sang xử lý ngoại lệ | Thường không có cạnh tiếp tục bình thường ngay sau lệnh |
| `break`, `continue` | Nhảy tới đích trong vòng lặp/`switch` thích hợp | Không giống một cạnh tuần tự đến câu lệnh kế tiếp |

Các lệnh gọi phương thức cũng có thể tạo **cạnh ngoại lệ** trong CFG phân tích ở mức chi tiết cao, vì lời gọi có thể ném ngoại lệ. Không phải mọi CFG đều hiển thị những cạnh này.

### 2.2. Rẽ nhánh ẩn trong biểu thức short-circuit

~~~java
static boolean canProceed(String token, boolean enabled) {
    return enabled && token != null && !token.isBlank();
}
~~~

Java đánh giá `&&` từ trái sang phải và dừng khi một toán hạng là `false`. Vậy lời gọi `token.isBlank()` **chỉ có thể được đánh giá** nếu `enabled == true` và `token != null`.

~~~mermaid
flowchart TD
    A{"enabled?"} -->|false| F["return false"]
    A -->|true| B{"token != null?"}
    B -->|false| F
    B -->|true| C["Đánh giá token.isBlank()"]
    C --> D["Phủ định kết quả rồi return"]
~~~

Một bộ phân tích chỉ nhìn AST thấy cả ba biểu thức con, nhưng phải hiểu ngữ nghĩa short-circuit mới suy luận đúng khả năng thực thi lời gọi. Cùng nguyên tắc áp dụng cho `||`: khi vế trái là `true`, vế phải không được đánh giá.

## 3. Điểm hợp nhất là gì?

**Điểm hợp nhất** là nơi **nhiều đường điều khiển có thể đi vào cùng một nút**. Trong ví dụ `if/else` đầu tiên, hai đường `result = 1` và `result = -1` cùng đi đến `return result`.

Từ góc nhìn phân tích dữ liệu, công cụ cần xác định trạng thái nào **có thể** còn đúng sau khi các nhánh gặp nhau. Tùy nhánh được chọn, giá trị của `result` là `1` hoặc `-1`; nếu không biết đầu vào `points`, bộ phân tích không thể khẳng định duy nhất một giá trị.

### 3.1. Hợp nhất điều khiển khác với hợp nhất dữ liệu

- **Hợp nhất trong CFG**: nhiều cạnh đi vào một nút.
- **Hợp nhất trạng thái (*join*) trong phân tích luồng dữ liệu**: kết hợp các trạng thái trừu tượng ở những cạnh đi vào. Ví dụ, nhánh này chứng minh `NON_NULL`, nhánh kia cho phép `NULL`, nên sau hợp nhất thường là `MAYBE_NULL`.
- **Phép φ (*phi*) trong SSA**: biểu diễn việc chọn giá trị của cùng một biến được định nghĩa trên các nhánh khác nhau. Không phải mọi công cụ CFG đều dùng SSA hay hiển thị nút φ.

Ví dụ:

~~~java
String label;
if (preferDefault) {
    label = "guest";
} else {
    label = request.getParameter("label"); // có thể null
}
System.out.println(label.length());        // có thể NullPointerException
~~~

Tại nút sau `if/else`, `label` đã được gán trên cả hai nhánh (đảm bảo **definite assignment**), nhưng chưa chắc khác `null`. Phân tích nullness có thể kết hợp:

~~~text
nhánh true:  label ∈ NON_NULL
nhánh false: label ∈ MAYBE_NULL
                     |
                join / merge
                     v
sau if:      label ∈ MAYBE_NULL
~~~

Bộ phân tích có cơ sở báo nguy cơ `NullPointerException` tại `label.length()`. Bằng chứng là **ít nhất một đường có thể đưa `null` đến phép truy cập**, chứ không phải mọi đường đều lỗi.

### 3.2. Không phải hai nhánh nào cũng hợp nhất trước câu lệnh kế tiếp

~~~java
static int countChars(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

~~~mermaid
flowchart TD
    A{"text == null?"} -->|true| B["return 0"]
    A -->|false| C["return text.length()"]
    B --> X["Exit"]
    C --> X
~~~

Trong phương thức trên, nhánh `true` **kết thúc sớm** và không chảy vào `text.length()`. Vì thế, tại nút dereference, đường duy nhất từ điều kiện đến đó là nhánh `text != null`. Bộ phân tích nhận biết đường đi có thể suy ra phép gọi này an toàn về nullness, trong phạm vi giả định rằng giá trị tham số cục bộ `text` không bị gán lại giữa hai vị trí.

Ở một CFG có nút `Exit` tổng hợp, hai nhánh vẫn có thể gặp nhau ở `Exit`, nhưng điều đó **không có nghĩa** chúng gặp nhau tại câu lệnh `return text.length()`. Khi xem cảnh báo, phải xác định **điểm hợp nhất nào** đang được nhắc tới.

### 3.3. Điểm hợp nhất không nhất thiết bảo đảm được đi qua

Một nút có hai cạnh đi vào chưa chắc mọi đường từ một điều kiện đều đi qua nó. Chẳng hạn, nhánh khác có thể `return`, `throw`, vào vòng lặp không kết thúc hoặc chuyển đến một điểm khác. Khái niệm **hậu thống trị (*post-dominance*)** mạnh hơn: một nút hậu thống trị nút khác khi mọi đường kết thúc thích hợp từ nút kia đều đi qua nó (với cách xác định exit rõ ràng).

Vì thế, **“có nhiều cạnh đi vào”** và **“mọi đường đều phải đi qua”** là hai phát biểu khác nhau.

## 4. Khả năng đi tới một nút (reachability)

Với CFG có hướng `G = (V, E)` và nút bắt đầu `entry`, nút `v` gọi là **đi tới được từ entry** nếu tồn tại một chuỗi cạnh có hướng:

\[
entry = v_0 \to v_1 \to \cdots \to v_k = v
\]

Trong định nghĩa đồ thị thuần túy, chỉ cần có **ít nhất một đường**. Không yêu cầu nút xuất hiện trong mọi lần chạy. Đường độ dài 0 cho thấy `entry` tự đi tới được chính nó.

**Reachability là tính chất *may* (“có thể”), không phải tính chất *must* (“chắc chắn”).**

~~~java
static void demo(boolean publish) {
    validate();
    if (publish) {
        send();
    }
    audit();
}
~~~

- `validate()` nằm trước rẽ nhánh và được thực thi trong các lần gọi đi tới nó mà không bị ngoại lệ/thoát sớm.
- `send()` **đi tới được trên CFG** nhưng chỉ chạy khi `publish == true` và không có sự kiện chặn trước đó.
- `audit()` đi tới được qua cả nhánh `true` lẫn `false` của `if` trong CFG chỉ xét luồng bình thường; nếu `validate()` hay `send()` ném ngoại lệ không được bắt, `audit()` có thể không chạy.

Để kết luận một nút được đi qua trên **mọi đường**, cần phân tích mạnh hơn như **dominance**, **post-dominance**, kiểm tra điều kiện nhánh hoặc chứng minh tính chất trên các đường chạy. Reachability đơn lẻ chưa đủ.

### 4.1. Tìm các nút đi tới được bằng duyệt đồ thị

Một thuật toán cơ bản là **DFS** (tìm kiếm theo chiều sâu) hoặc **BFS** (tìm kiếm theo chiều rộng) bắt đầu ở `entry`. Mỗi khi thăm một nút, đánh dấu và đưa các nút đích của cạnh đi ra vào hàng đợi/ngăn xếp. Với tập nút và cạnh hữu hạn, thuật toán kết thúc nhờ đánh dấu các nút đã gặp; độ phức tạp thông thường là `O(|V| + |E|)`.

Mã Java độc lập sau dùng một CFG nhỏ ở dạng danh sách kề:

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class ReachabilityDemo {
    static Set<String> reachable(Map<String, List<String>> graph, String entry) {
        Set<String> visited = new LinkedHashSet<>();
        Deque<String> queue = new ArrayDeque<>();
        queue.add(entry);

        while (!queue.isEmpty()) {
            String node = queue.removeFirst();
            if (!visited.add(node)) {
                continue; // đã duyệt nút này
            }
            for (String next : graph.getOrDefault(node, List.of())) {
                if (!visited.contains(next)) {
                    queue.addLast(next);
                }
            }
        }
        return visited;
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph = Map.of(
            "entry", List.of("check"),
            "check", List.of("approved", "rejected"),
            "approved", List.of("join"),
            "rejected", List.of("join"),
            "join", List.of("exit"),
            "exit", List.of(),
            "orphan", List.of("exit")
        );

        Set<String> reached = reachable(graph, "entry");
        System.out.println(reached);

        Set<String> unreachable = new LinkedHashSet<>(graph.keySet());
        unreachable.removeAll(reached);
        System.out.println("Unreachable: " + unreachable);
    }
}
~~~

Biên dịch và chạy bằng JDK 11+:

~~~bash
javac ReachabilityDemo.java
java ReachabilityDemo
~~~

Đầu ra (thứ tự các nút đi tới được phản ánh thứ tự cạnh trong danh sách):

~~~text
[entry, check, approved, rejected, join, exit]
Unreachable: [orphan]
~~~

Nút `orphan` có cạnh **đến** `exit`, nhưng không có đường từ `entry` **đến** `orphan`. Đảo hướng cạnh sẽ trả lời một câu hỏi khác. Muốn biết “từ nút A có thể đến nút B không?”, phải giữ đúng chiều cạnh và chọn **A** làm điểm xuất phát.

Đoạn chương trình chỉ duyệt **một đồ thị đã được xây sẵn**; nó không tự phân tích Java để tạo CFG và không đánh giá điều kiện đường chạy.

### 4.2. Không đi tới được trong CFG khác với đường đi không khả thi

Quan sát hai mức kết luận:

1. **Không đi tới được về cấu trúc:** hoàn toàn không có đường cạnh từ `entry` đến một nút trong CFG đã dựng. Đây là kết luận mạnh theo mô hình đồ thị đã chọn.
2. **Có đường trên CFG nhưng điều kiện đường đi không thể thỏa:** đồ thị có đường tới nút, song mọi đường như vậy đều bị các ràng buộc giá trị loại bỏ. Để chứng minh điều này, cần phân tích ngữ nghĩa, hằng số, điều kiện đường đi hoặc các kỹ thuật như diễn giải trừu tượng/SMT.

Ví dụ:

~~~java
static void contradiction(boolean allowed) {
    if (allowed && !allowed) {
        System.out.println("Không có đầu vào boolean nào tới đây");
    }
}
~~~

Ở biểu diễn CFG bảo thủ, vẫn có thể tồn tại nhánh `true` từ điều kiện đến lời gọi `println`. Tuy nhiên, vì cùng giá trị cục bộ `allowed` không thể đồng thời đúng và sai trong cùng lần đánh giá này, **nhánh `true` không khả thi**. Một bộ phân tích có hiểu điều kiện đủ mạnh có thể chứng minh điều đó; thuật toán BFS trên CFG thuần túy thì không.

Ví dụ khác:

~~~java
static void bounded(int length) {
    if (length < 0) {
        return;
    }
    if (length < 0) {
        report(); // không khả thi nếu length không đổi
    }
}
~~~

Có đường cấu trúc từ `entry` qua điều kiện thứ hai đến `report()`, nhưng mọi đường tới vị trí đó đã loại bỏ trường hợp `length < 0`. Công cụ **nhạy theo đường đi (*path-sensitive*)** có thể nhận ra thông tin này; công cụ không theo dõi mối tương quan có thể báo sai hoặc bỏ lỡ cơ hội tối ưu.

Ngược lại, **không tìm thấy đường khả thi bằng một bộ phân tích hữu hạn không mặc nhiên chứng minh không có đường khả thi**: thiếu mô hình thư viện, vòng lặp hoặc điều kiện phức tạp có thể khiến kết quả là “chưa biết”.

### 4.3. Mã không tới được và quy tắc biên dịch Java

Trong Java, trình biên dịch `javac` có kiểm tra *unreachable statement* theo các quy tắc xác định của ngôn ngữ. Ví dụ sau cố ý **không biên dịch được**:

~~~java
static void invalid() {
    return;
    // System.out.println("x"); // nếu bỏ // sẽ là unreachable statement
}
~~~

Ở đây dòng sau `return` chỉ được minh họa bằng comment để ví dụ còn hợp lệ. Khi bỏ comment, trình biên dịch từ chối lệnh không thể tới. Tuy nhiên, `javac` không thực hiện mọi suy luận giá trị hay chứng minh đường đi không khả thi trên toàn bộ chương trình; đó là lý do công cụ phân tích tĩnh vẫn hữu ích khi cần phát hiện *dead code* tiềm ẩn hoặc lỗi phụ thuộc trạng thái.

## 5. Vòng lặp: nhánh quay lại và điểm hợp nhất nhiều lần

Vòng lặp làm CFG chứa **chu trình**. Một lần thực thi có thể đi qua cùng một nút nhiều lần:

~~~java
static int countValid(int[] values) {
    int i = 0;
    int count = 0;

    while (i < values.length) {
        if (values[i] > 0) {
            count++;
        }
        i++;
    }
    return count;
}
~~~

~~~mermaid
flowchart TD
    A["i = 0; count = 0"] --> B{"i < values.length?"}
    B -->|false| F["return count"]
    B -->|true| C{"values[i] > 0?"}
    C -->|true| D["count++"]
    C -->|false| E["i++"]
    D --> E
    E -->|back edge| B
~~~

Nút `B` vừa nhận cạnh từ khởi tạo, vừa nhận **cạnh quay lại** từ thân vòng lặp. Đây là điểm mà các trạng thái của nhiều lần lặp cần được kết hợp. Điểm `E` hợp nhất hai nhánh của câu lệnh `if` bên trong.

**Khả năng đi tới** không đồng nghĩa **chắc chắn kết thúc**: nếu điều kiện vòng lặp luôn đúng và không có nhánh thoát khả thi, một số nút phía sau vòng lặp có thể không bao giờ được chạy trong thực tế. Bộ duyệt CFG thuần túy có thể vẫn đánh dấu nút thoát là đi tới được nếu CFG còn cạnh `false` chưa bị loại trừ.

### 5.1. Phân biệt `break` và `continue`

~~~java
static void process(int[] items) {
    for (int value : items) {
        if (value < 0) {
            continue; // tới lần lặp tiếp theo
        }
        if (value == 0) {
            break;    // thoát vòng lặp
        }
        consume(value);
    }
    finish();
}
~~~

- `continue` chuyển điều khiển đến bước cập nhật/kiểm tra của vòng lặp thích hợp, không nhảy thẳng tới `finish()`.
- `break` chuyển tới phần **sau vòng lặp** (hoặc đích của câu lệnh có nhãn, nếu áp dụng).
- `consume(value)` không được thực thi ở lần lặp có `value < 0` hoặc `value == 0`; nó vẫn **đi tới được** khi có một giá trị dương.
- `finish()` có thể được thực thi nếu vòng lặp kết thúc bình thường hoặc gặp `break` và không có đường thoát bất thường trước đó.

Khi xây CFG, bỏ sót các cạnh `break`/`continue` có thể làm sai kết luận về lệnh nào được bảo vệ bởi điều kiện, lệnh nào có thể được thực thi và giá trị nào tới điểm hợp nhất.

## 6. Ngoại lệ, return và finally thay đổi khả năng đi tới

Một CFG chỉ có cạnh tuần tự/điều kiện là chưa đủ cho những quy tắc cần độ chính xác cao về **tài nguyên**, **ngoại lệ** hoặc **bảo mật**.

~~~java
static void save(Repository repository, Order order) {
    try {
        repository.write(order); // có thể ném RuntimeException
        audit("saved");
    } catch (RuntimeException ex) {
        audit("failed");
    } finally {
        metrics.increment();
    }
    notifyCompletion();
}
~~~

Các đường điều khiển quan trọng:

- Nếu `repository.write(order)` hoàn tất bình thường: đi tới `audit("saved")`, rồi `finally` và có thể tới `notifyCompletion()`.
- Nếu `repository.write(order)` ném `RuntimeException` được `catch` xử lý: đi tới `audit("failed")`, rồi `finally` và có thể tới `notifyCompletion()`.
- Nếu phát sinh ngoại lệ **không được xử lý**, `finally` vẫn được thực hiện khi thoát `try` theo quy tắc Java (trừ các tình huống ngoài mô hình thực thi Java thông thường như tiến trình bị dừng cưỡng bức), nhưng `notifyCompletion()` có thể **không được tới**.
- Nếu chính `audit(...)` hay `metrics.increment()` ném ngoại lệ, đường chạy và kết quả thoát thay đổi; riêng `finally` có thể hoàn tất bất thường và che lấp lý do hoàn tất trước đó.

Với `try-with-resources`, thao tác đóng tài nguyên được sinh/điều phối tự động, cũng cần xét ngoại lệ lúc đóng tài nguyên. **Không được kết luận rằng một lệnh sau `try` luôn tới được chỉ vì nó đứng ngay sau dấu `}` trong mã nguồn.**

Đối với `switch` kiểu truyền thống, cần xét khả năng **fall-through** từ `case` này sang `case` tiếp theo khi không có `break`/`return`/`throw`; với nhánh mũi tên `case ... ->`, cách chuyển tiếp khác. Những chi tiết ngữ nghĩa này quyết định cạnh thực tế.

## 7. Reachability kết hợp với thống trị (dominance)

Một nút `d` **thống trị** (*dominates*) nút `n` nếu **mọi đường từ `entry` đến `n` đều đi qua `d`**. Theo định nghĩa thông thường, nút thống trị chính nó. Đây là điều kiện mạnh hơn “có đường từ `d` đến `n`”.

Ví dụ:

~~~java
static void sendIfReady(User user) {
    if (user == null) {
        return;
    }
    send(user.getEmail());
}
~~~

Điểm kiểm tra `user == null` nằm trên mọi đường điều khiển bình thường đến lời gọi `user.getEmail()`; và nhánh `null` đã thoát khỏi phương thức. Do đó, một phân tích nhận biết điều kiện nhánh có thể kết luận rằng dereference chỉ được thực hiện trên nhánh `user != null`.

**Chỉ thấy một kiểm tra `null` ở phía trên trong tệp chưa đủ.** Xem ví dụ:

~~~java
static void unsafe(User user) {
    if (user == null) {
        logMissing();
    }
    send(user.getEmail()); // đường user == null vẫn có thể tới
}
~~~

Ở đây cả nhánh `null` lẫn nhánh khác đều đi tới lời gọi; kiểm tra tồn tại nhưng **không chặn** trường hợp gây lỗi.

Một câu hỏi khác là liệu nút có được thực thi **trên mọi đường từ entry đến exit** hay không. Khi đó nên xem xét **post-dominance** và xác định rõ các đường kết thúc bằng ngoại lệ, return hay vòng lặp vô hạn được mô hình hóa ra sao. Nhớ rằng thống trị là quan hệ giữa **nút và đường đi**; bản thân nó không tự chứng minh điều kiện giá trị nào đang đúng.

## 8. Điểm hợp nhất và diễn giải trừu tượng

Các bộ phân tích tĩnh thường cần trả lời câu hỏi như: “Giá trị này chắc chắn không null?”, “Tài nguyên còn mở?”, “Biến đã khởi tạo?”, “Có nguồn dữ liệu không tin cậy tới đây?”.

Chúng có thể theo dõi **trạng thái trừu tượng** thay vì tất cả giá trị cụ thể. Một miền đơn giản cho nullness là:

| Trạng thái | Ý nghĩa |
|---|---|
| `BOTTOM` | Chưa có đường khả thi được ghi nhận tới vị trí (trạng thái rỗng) |
| `NULL` | Giá trị chắc chắn là `null` trên các đường đang xét |
| `NON_NULL` | Giá trị chắc chắn khác `null` |
| `MAYBE_NULL` | Có thể là `null` hoặc khác `null` |

Tại một **điểm hợp nhất dữ liệu**, bộ phân tích lấy *join* của trạng thái đến từ các nhánh. Ví dụ:

~~~text
join(NON_NULL, NON_NULL) = NON_NULL
join(NULL, NON_NULL)     = MAYBE_NULL
join(MAYBE_NULL, NULL)   = MAYBE_NULL
join(BOTTOM, NON_NULL)   = NON_NULL
~~~

Đây là một miền minh họa đơn giản, không phải định dạng cố định của mọi công cụ. Trong một phân tích bảo thủ về nullness, trạng thái `MAYBE_NULL` ở chỗ dereference có thể dẫn tới cảnh báo.

### 8.1. Vòng lặp cần lặp đến điểm cố định

Ở vòng lặp, trạng thái ở đầu vòng nhận ảnh hưởng từ **lần vào đầu tiên** và **các lần quay lại**. Vì thế, bộ phân tích có thể dùng một *worklist algorithm*:

1. Khởi tạo trạng thái tại `entry`.
2. Truyền trạng thái qua cạnh bằng **hàm chuyển** (*transfer function*) của nút.
3. Ở nút có nhiều đường vào, lấy **join** với trạng thái đã biết.
4. Nếu trạng thái của nút thay đổi, đưa các nút kế tiếp vào hàng đợi.
5. Dừng khi không còn trạng thái nào thay đổi: đạt **điểm cố định** (*fixed point*), hoặc dùng chiến lược xấp xỉ để bảo đảm kết thúc trên miền vô hạn.

~~~mermaid
flowchart TD
    A["Trạng thái đầu vào"] --> B["Transfer qua block"]
    B --> C["Join vào trạng thái đích"]
    C --> D{"Trạng thái đích thay đổi?"}
    D -->|Có| E["Đưa successor vào worklist"]
    E --> B
    D -->|Không| F["Không cần xử lý lại nhánh này"]
~~~

**Reachability theo CFG** trả lời có tồn tại đường cạnh tới nút không. **Data-flow analysis** bổ sung trạng thái giá trị trên những đường đó. **Diễn giải trừu tượng** cung cấp cơ sở để xấp xỉ an toàn và tìm điểm cố định cho các phép phân tích như nullness, constant propagation hoặc taint.

Một bộ phân tích bảo thủ có thể **báo sai** nếu không chứng minh được một nhánh là bất khả thi. Ngược lại, nếu nó bỏ qua cạnh ngoại lệ hoặc mô hình thư viện sai, nó có thể **bỏ sót** một đường gây lỗi.

## 9. Mã nguồn và bytecode: CFG lấy từ đâu?

Đối với Java có hai hướng phổ biến:

| Nguồn phân tích | Đơn vị đầu vào | Thế mạnh | Điều cần thận trọng |
|---|---|---|---|
| **Mã nguồn `.java`** | AST, kiểu, ký hiệu và vị trí nguồn | Giải thích quy tắc trực tiếp trên biểu thức/câu lệnh; phản hồi trong IDE | Cần parser/JDK, classpath và cách xử lý mã đang gõ dở |
| **Bytecode `.class` / `.jar`** | Chỉ thị JVM, nhánh nhảy, exception table, lời gọi | Phân tích mã đã build và thư viện không có nguồn; làm việc trực tiếp với nhánh JVM | Không bảo toàn nguyên vẹn cấu trúc `if`/`for` gốc, comment, mọi tên biến; cần ánh xạ debug nếu muốn báo về source |

Ví dụ ở bytecode, các chỉ thị rẽ nhánh có điều kiện như `ifeq` hay `ifnonnull`, các chỉ thị nhảy như `goto`, `tableswitch`/`lookupswitch` và các cạnh ngoại lệ giúp dựng CFG. Một biểu thức `&&` của Java có thể trở thành **nhiều nhánh bytecode** dù trong AST chỉ là một biểu thức logic kết hợp.

**Điểm rẽ nhánh, điểm hợp nhất và reachability đều áp dụng được ở hai hướng**, nhưng hình dạng nút/cạnh và thông tin nguồn đi kèm có thể khác nhau. Một cảnh báo “đường này đi tới `Statement.executeQuery`” cần được hiểu theo CFG và mô hình data flow mà công cụ thực sự đã xây.

## 10. Áp dụng vào cảnh báo lỗi và bảo mật

### 10.1. Cảnh báo dereference có thể null

~~~java
static int sizeOf(String text, boolean log) {
    if (text == null && log) {
        System.out.println("empty");
    }
    return text.length();
}
~~~

Nếu `text == null` và `log == false`, nhánh log bị bỏ qua nhưng vẫn có thể tới `return text.length()`. Nếu cả hai true, chương trình in log rồi cũng tới dereference. Vì vậy, chỉ nhìn thấy biểu thức `text == null` không thể kết luận mã đã có null guard an toàn.

Phân tích cần xét **các cạnh từ điều kiện** và **điểm hợp nhất trước dereference**. Thay nhánh xử lý bằng `return 0;` hoặc thiết kế guard đúng có thể chặn đường `null`.

### 10.2. Cảnh báo SQL injection cần đường tới sink

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class Lookup {
    void search(Connection db, String suppliedName, boolean rawMode)
            throws SQLException {
        String sql;
        if (rawMode) {
            sql = "SELECT id FROM users WHERE name = '" + suppliedName + "'";
        } else {
            sql = "SELECT id FROM users WHERE active = TRUE";
        }
        try (Statement statement = db.createStatement()) {
            statement.executeQuery(sql).close();
        }
    }
}
~~~

Giả sử `suppliedName` có nguồn gốc không tin cậy:

- **Rẽ nhánh:** `rawMode` chọn giữa câu SQL có nối input và câu SQL hằng.
- **Hợp nhất:** hai nhánh cùng truyền giá trị `sql` tới `executeQuery(sql)`.
- **Reachability:** có đường điều khiển từ nhánh `rawMode == true` tới sink `Statement.executeQuery(String)`.
- **Taint/data flow:** chỉ theo CFG chưa đủ kết luận injection; cần thấy **giá trị** từ `suppliedName` truyền qua phép nối chuỗi đến đối số `sql` ở sink và không được ràng buộc như tham số SQL.

**Cách sửa phù hợp** cho nhánh tra cứu theo tên là dùng `PreparedStatement` với placeholder `?` và bind dữ liệu bằng `setString(...)`; không chỉ đổi tên biến hay bỏ cảnh báo.

### 10.3. Triage false positive theo đường chứng cứ

Với một cảnh báo có nội dung “node N reachable with null/tainted value”, hãy kiểm tra theo trình tự:

1. **Điểm vào và nút đích** có đúng không? Nút đích là một dereference, thao tác tài nguyên hay sink API nào?
2. **Đường cạnh** từ entry tới đó có thật trong CFG đã xây không? Có bị bỏ qua `return`, `throw`, `break`, `continue`, short-circuit hay `finally`?
3. **Điều kiện đường đi** có đồng thời thỏa được không? Một đường trên CFG có thể bất khả thi vì điều kiện mâu thuẫn.
4. **Trạng thái dữ liệu** có được tính đúng khi hợp nhất không? Một giá trị có thể `MAYBE_NULL` dù một nhánh an toàn.
5. **Bối cảnh thư viện và API** có chính xác không? Thiếu classpath, mô hình ngoại lệ hoặc semantics của framework có thể làm mất độ chính xác.

**True positive** nghĩa là cảnh báo phản ánh lỗi/nguy cơ thực tế theo ngữ cảnh; **false positive** là đường được công cụ báo nhưng không dẫn tới lỗi như mô tả. **False negative** là đường gây lỗi bị bỏ sót. Không thể đánh giá một cảnh báo chỉ bằng độ phức tạp của thuật toán; cần kiểm tra bằng chứng và giả định phân tích.

## 11. Đưa phân tích CFG vào IDE, build và CI

Một quy trình Java có thể bố trí các kiểm tra theo mức thông tin:

1. **IDE:** dùng phân tích cú pháp/kiểu và CFG cục bộ để cảnh báo nhanh những đường có thể dereference `null`, thiếu `return` hoặc nhánh logic đáng ngờ. Kết quả có thể chưa đầy đủ khi tệp đang chỉnh sửa hoặc dependencies chưa tải xong.
2. **Build:** chạy công cụ với JDK, classpath, cấu hình nguồn và bytecode nhất quán; các quy tắc cần biết đường ngoại lệ, dispatch hoặc trạng thái dữ liệu sẽ đáng tin cậy hơn khi có đầu vào đầy đủ.
3. **CI:** kiểm tra lại trên cùng cấu hình, xuất thông tin tệp/dòng/rule và đường chứng cứ nếu công cụ hỗ trợ; ưu tiên cảnh báo mới, những vấn đề nghiêm trọng và giảm trùng lặp.
4. **Review:** xem đường từ điểm vào đến nơi báo lỗi, xác nhận nhánh khả thi, điều kiện bảo vệ và giá trị tại điểm hợp nhất. Nếu cần suppression, ghi rõ lý do và giới hạn phạm vi thay vì vô hiệu hóa toàn bộ quy tắc.

Các công cụ Java như Checkstyle, PMD, Error Prone và SpotBugs sử dụng các biểu diễn và tập quy tắc khác nhau; **không phải công cụ nào cũng có cùng khả năng phân tích CFG/luồng dữ liệu**. Hãy chọn quy tắc dựa trên năng lực thực tế và version đang dùng.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tìm nhánh và điểm hợp nhất

~~~java
int result;
if (flag) {
    result = 10;
} else {
    result = 20;
}
consume(result);
~~~

**Hỏi:** Điểm rẽ nhánh là gì? Điểm hợp nhất là gì? `consume(result)` có thể nhận những giá trị nào?

### Bài 2 — Reachability với return sớm

~~~java
static String display(User user) {
    if (user == null) {
        return "missing";
    }
    return user.name();
}
~~~

**Hỏi:** Khi `user == null`, nút `user.name()` có được thực thi không? Nút đó có đi tới được từ entry của CFG không?

### Bài 3 — Vòng lặp và back edge

~~~java
int i = 0;
while (i < 4) {
    if (i == 2) {
        break;
    }
    i++;
}
finish();
~~~

**Hỏi:** Cạnh quay lại vòng lặp đi từ đâu đến đâu? `finish()` có thể tới không? Vì sao `break` cần cạnh riêng?

### Bài 4 — Đường trên CFG nhưng bất khả thi

~~~java
if (enabled) {
    if (!enabled) {
        dangerous();
    }
}
~~~

**Hỏi:** Một BFS bỏ qua điều kiện có thể đánh dấu `dangerous()` là đi tới được không? Một phân tích nhạy theo đường đi nên kết luận gì (giả sử `enabled` không đổi)?

### Bài 5 — Hợp nhất trạng thái nullness

~~~java
String value;
if (useBackup) {
    value = "fallback";
} else {
    value = lookup(); // có thể null
}
return value.length();
~~~

**Hỏi:** `value` có được gán trước `return` không? Vì sao bộ phân tích vẫn có thể báo `NullPointerException`?

### Gợi ý đáp án

1. **Rẽ nhánh:** điều kiện `flag`. **Hợp nhất:** điểm trước `consume(result)`. Giá trị có thể là `10` hoặc `20`, tùy nhánh được chọn.
2. Khi `user == null`, `return "missing"` kết thúc đường chạy trước khi tới `user.name()`. Tuy vậy `user.name()` **vẫn đi tới được từ entry** qua nhánh `user != null`. Reachability không nói rằng nút chạy ở mọi đầu vào.
3. Cạnh quay lại đi từ cuối thân (sau `i++`) tới bước kiểm tra `i < 4`. `break` đi thẳng tới phần sau vòng lặp; `finish()` có thể được thực thi (trong ví dụ này, khi `i` tới `2`). Nếu nối `break` về bước kiểm tra, CFG sẽ sai.
4. **Có**, BFS trên CFG thuần túy có thể thấy đường cạnh tới `dangerous()`. **Không có đường khả thi** vì `enabled` không thể vừa đúng vừa sai trong đoạn này.
5. **Có**: cả hai nhánh đều gán `value` trước lệnh `return`. Nhưng một nhánh lấy từ `lookup()` có thể là `null`; trạng thái hợp nhất là `MAYBE_NULL`, nên lời gọi `value.length()` có nguy cơ lỗi.

## 13. Những điều cần ghi nhớ

- **Điểm rẽ nhánh** cho phép điều khiển chọn nhiều cạnh đi ra; nhánh có thể bắt nguồn từ `if`, vòng lặp, `switch`, short-circuit hoặc ngoại lệ.
- **Điểm hợp nhất** nhận nhiều đường điều khiển; phân tích dữ liệu phải kết hợp trạng thái từ các đường đi vào, và không phải mọi nhánh đều gặp nhau trước câu lệnh kế tiếp.
- **Reachability** hỏi **có tồn tại đường** từ điểm bắt đầu tới nút đích; không chứng minh nút chạy trên mọi đầu vào hoặc đường đi ấy khả thi về điều kiện.
- **Vòng lặp, ngoại lệ và return sớm** quyết định các cạnh và khả năng đến nút phía sau; bỏ sót chúng có thể tạo cảnh báo sai hoặc che giấu lỗi.
- **CFG kết hợp kiểu/ký hiệu, luồng dữ liệu và diễn giải trừu tượng** giúp phân tích NullPointerException, resource leak, nhánh bất khả thi và đường từ dữ liệu không tin cậy đến API nguy hiểm.

Khi đọc một cảnh báo Java, hãy tự hỏi: **nút đích có thể tới bằng đường nào, điều kiện đường ấy có khả thi không, và giá trị nào thực sự tồn tại tại điểm hợp nhất?**
