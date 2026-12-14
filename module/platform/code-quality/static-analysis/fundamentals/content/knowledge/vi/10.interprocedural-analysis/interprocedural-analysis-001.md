# Phân biệt thông tin trong phương thức và thông tin đi qua lời gọi

Trong chương **Liên phương thức** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, câu hỏi trung tâm là: **bộ phân tích biết được những gì khi chỉ nhìn một phương thức, và cần bổ sung những thông tin gì khi chương trình gọi sang phương thức khác?**

Phân tích tĩnh Java không chỉ tìm mẫu cú pháp trong mã nguồn hoặc bytecode. Những cảnh báo như `NullPointerException`, rò rỉ tài nguyên, thiếu kiểm tra đầu vào hay SQL injection thường phụ thuộc vào **giá trị đã truyền qua một hoặc nhiều lời gọi**. Muốn suy luận chính xác, cần hiểu luồng điều khiển, luồng dữ liệu, biểu diễn trừu tượng, cách liên kết lời gọi với phương thức đích và giới hạn của công cụ.

Bài học giúp bạn đọc cảnh báo, phân biệt *true positive* và *false positive*, cũng như hiểu vì sao phân tích với đúng JDK, classpath và cấu hình trong IDE, build, CI có thể khác nhau. Mục tiêu không phải viết ngay một bộ phân tích hoàn chỉnh, mà là nắm **ranh giới giữa thông tin nội phương thức và thông tin được truyền qua lời gọi**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **phân tích nội phương thức** (*intraprocedural analysis*) với **phân tích liên phương thức** (*interprocedural analysis*).
2. Xác định thông tin truyền qua **đối số thực tế → tham số hình thức → giá trị trả về**, và các đường khác như **đối tượng dùng chung, field, static state, ngoại lệ**.
3. Phân biệt **đồ thị luồng điều khiển của một phương thức** với **đồ thị lời gọi** (*call graph*) và mô hình luồng điều khiển liên phương thức.
4. Hiểu **method summary** biểu diễn quan hệ đầu vào–đầu ra và tác dụng phụ mà không cần phân tích lại toàn bộ thân phương thức tại mỗi lời gọi.
5. Giải thích vì sao **dynamic dispatch, aliasing, context sensitivity và recursion** ảnh hưởng độ chính xác cũng như chi phí.
6. Truy vết một vấn đề Java qua nhiều phương thức và đánh giá mức tin cậy của cảnh báo.

## 2. Tại sao phân tích một phương thức có giới hạn?

Xem đoạn mã:

~~~java
class InvoiceService {
    static int adjust(int amount) {
        return Math.max(0, amount);
    }

    static void process(int requestedAmount) {
        int finalAmount = adjust(requestedAmount);
        if (finalAmount < 0) {
            System.out.println("negative amount");
        }
    }
}
~~~

Nếu **chỉ** phân tích thân `process` và chưa có hợp đồng của `adjust`, ta có thể nhận ra:

- `requestedAmount` là tham số đầu vào, chưa biết giá trị cụ thể.
- `adjust(requestedAmount)` là một lời gọi; `finalAmount` nhận **giá trị trả về** từ lời gọi đó.
- Điều kiện `finalAmount < 0` xuất hiện sau lời gọi.

Nhưng từ CFG của riêng `process` **không tự biết** `adjust` luôn trả giá trị không âm. Muốn kết luận nhánh `finalAmount < 0` không khả thi, bộ phân tích cần một trong những nguồn chứng cứ:

- Phân tích thân phương thức `adjust`;
- Một **summary** đã tính về `adjust`, chẳng hạn **`return >= 0`** với mọi đầu vào kiểu `int`;
- Một hợp đồng/annotation/thư viện được mô hình hóa đúng và đủ mạnh.

Còn nếu không có bằng chứng, một bộ phân tích bảo thủ có thể giữ khả năng `finalAmount < 0`. Đây là **giới hạn thông tin tại ranh giới lời gọi**, không nhất thiết là lỗi của thuật toán CFG nội phương thức.

### 2.1. Một phương thức không phải một chương trình độc lập

Ở mã nguồn Java, ta có các khai báo phương thức, lời gọi, đối tượng nhận (*receiver*), đối số và ngoại lệ. Khi phân tích từng phương thức, một lời gọi có thể ban đầu được mô hình như “hộp đen” (*black box*): nó nhận đầu vào, có thể trả kết quả, thay đổi trạng thái hoặc ném ngoại lệ.

**Phân tích nội phương thức** có thể suy luận sâu trong hộp được chọn, nhưng nếu bỏ qua phần bên trong hộp khác, nó phải **giả định** về những tác động chưa biết. Một phương thức vẫn có thể được phân tích chính xác theo hợp đồng, không nhất thiết cần mở toàn bộ thân của mọi hàm được gọi.

## 3. Intraprocedural và interprocedural khác nhau thế nào?

| Tiêu chí | Nội phương thức (*intraprocedural*) | Liên phương thức (*interprocedural*) |
|---|---|---|
| Phạm vi chính | Một phương thức/constructor hoặc vùng mã cụ thể | Nhiều phương thức và mối quan hệ gọi/trả về |
| Đường điều khiển | CFG bên trong một phương thức | CFG cộng cạnh lời gọi, trả về và ngoại lệ (hoặc phương pháp summary tương đương) |
| Nguồn thông tin | Tham số, local, field đọc/ghi, các biểu thức trong thân | Thêm dữ kiện từ caller, callee và các phương thức transitively liên quan |
| Giá trị trả về từ lời gọi | Có thể không biết hoặc dùng summary có sẵn | Có thể suy ra từ thân/summaries của phương thức đích |
| Tác dụng phụ | Cần mô hình xấp xỉ cho lời gọi | Có thể theo dõi tác động xuyên phương thức |
| Độ chính xác và chi phí | Thường dễ cô lập, nhanh hơn | Có thể chính xác hơn nhưng tăng thời gian, bộ nhớ và yêu cầu call graph |
| Ví dụ câu hỏi | “`x` đã được gán trong phương thức này chưa?” | “Giá trị từ request có tới JDBC qua controller → service → DAO không?” |

Không đồng nhất **liên phương thức** với “luôn phân tích toàn chương trình và luôn chính xác”. Một công cụ có thể dùng **summary rẻ**, hoặc mở các lời gọi chỉ ở phạm vi nhỏ; công cụ khác phân tích liên thủ tục nhưng không phân biệt ngữ cảnh lời gọi. Mức độ chính xác tùy cấu hình và mô hình.

## 4. Các loại thông tin *bên trong một phương thức*

Lấy ví dụ:

~~~java
static int calculate(int raw) {
    int normalized = Math.max(0, raw);
    int doubled = normalized * 2;

    if (doubled > 100) {
        return 100;
    }
    return doubled;
}
~~~

Từ một CFG và miền trừu tượng phù hợp, phân tích nội phương thức có thể xác định:

1. **Giá trị đầu vào ở mức giả định:** `raw` có kiểu `int`, nhưng nếu không có thông tin từ caller thì nó có thể là số nguyên hợp lệ bất kỳ.
2. **Định nghĩa và sử dụng biến:** `normalized` được gán trước khi đọc; `doubled` được tính từ `normalized`.
3. **Thông tin khoảng giá trị:** theo ngữ nghĩa `Math.max(0, raw)`, `normalized >= 0`; cần mô hình lời gọi thư viện hoặc biết summary để suy luận điều đó.
4. **Luồng điều khiển:** lệnh `return 100` chỉ được thực hiện nếu `doubled > 100`; nhánh khác trả `doubled`.
5. **Thông tin ngoại lệ:** các phép toán số nguyên nguyên thủy ở đây không ném checked exception; nhưng khi có gọi phương thức khác hoặc truy cập đối tượng, cần xét các đường ngoại lệ tương ứng.

Một điểm quan trọng: dù giới hạn **vùng phân tích** là một phương thức, ta vẫn có thể cần **mô hình hóa lời gọi thư viện** như `Math.max`. Ranh giới của phương pháp phân tích và ranh giới dữ liệu không trùng nhau hoàn toàn.

### 4.1. Thông tin đầu vào có thể chưa biết

Ví dụ:

~~~java
static boolean eligible(String userId) {
    return userId != null && !userId.isBlank();
}
~~~

Nếu phân tích `eligible` một mình:

- `userId` có thể là `null` hoặc không, trừ khi có hợp đồng nói khác.
- Trên nhánh `userId != null`, thao tác `isBlank()` an toàn về nullness.
- Giá trị trả về phụ thuộc đầu vào; **không thể** tự khẳng định phương thức luôn trả `true` hay luôn trả `false`.

Đó chính là thông tin **quan hệ** giữa tham số và kết quả mà một method summary có thể giữ để tái sử dụng ở bên gọi.

## 5. Ranh giới caller → callee → caller

Trong một lời gọi:

~~~java
int answer = compute(requested);
~~~

- **Caller** (bên gọi) là phương thức chứa lời gọi `compute(requested)`.
- **Call site** là vị trí cụ thể của lời gọi trong caller.
- **Actual argument** (*đối số thực tế*) là biểu thức `requested` tại call site.
- **Callee** (bên được gọi) là phương thức được chọn hoặc tập các phương thức có thể được gọi.
- **Formal parameter** (*tham số hình thức*) là tham số khai báo trong callee.
- **Return value** là giá trị callee trả về cho biểu thức lời gọi, nếu lời gọi hoàn tất bình thường và không phải `void`.
- **Call continuation** là vị trí caller có thể tiếp tục sau lời gọi, nếu có đường trở về bình thường.

Sơ đồ minh họa:

~~~mermaid
flowchart TD
    A["Caller: requested = ..."] --> B["Call site: compute(requested)"]
    B --> C["Callee entry: formal parameter n = actual requested"]
    C --> D["Callee body: tính toán trên n"]
    D --> E["Callee return: result"]
    E --> F["Caller continuation: answer nhận result"]
    F --> G["Các câu lệnh tiếp theo"]
~~~

Đường trên chỉ minh họa **hoàn tất bình thường**. Nếu callee ném ngoại lệ, luồng có thể chuyển tới `catch` phù hợp ở caller hoặc tiếp tục lan ra ngoài, thay vì đến `answer = ...`.

### 5.1. Dữ kiện nào phải được chuyển qua ranh giới?

Một bộ phân tích liên phương thức cần xem xét những loại thông tin sau:

| Đường đi | Chiều truyền | Ví dụ | Điều cần ghi nhớ |
|---|---|---|---|
| **Đối số → tham số** | Caller → callee | `validate(name)` | Gắn trạng thái của actual cho formal tương ứng |
| **Receiver / `this`** | Caller → callee | `service.execute()` | Trạng thái và kiểu thực của receiver ảnh hưởng dispatch và field |
| **Giá trị trả về** | Callee → caller | `String s = normalize(raw)` | Không suy ra kết quả nếu thiếu thân/summary |
| **Ngoại lệ** | Callee → caller/handler | `parseInt(text)` có thể ném `NumberFormatException` | Nhánh caller sau lời gọi có thể không chạy |
| **Tác dụng phụ trên heap** | Callee → trạng thái caller | `user.setActive(true)` | Đối tượng được chia sẻ có thể bị thay đổi |
| **State toàn cục/static** | Hai chiều tùy thao tác | `Settings.mode = ...` | Không chỉ giá trị trả về mới ảnh hưởng caller |
| **Tác động trên tài nguyên** | Hai chiều, theo đối tượng | `socket.close()` | Trạng thái mở/đóng có thể đi qua nhiều lời gọi |

**Không được mặc định một lời gọi chỉ thay đổi giá trị của biến bên trái phép gán.** Nó có thể thay đổi đối tượng nhận, đối tượng tham số, các field static hoặc phát sinh ngoại lệ.

## 6. Ví dụ đầu tiên: truyền trạng thái nullness qua lời gọi

Xem chương trình:

~~~java
class NameChecks {
    static String requireName(String input) {
        if (input == null) {
            throw new IllegalArgumentException("name is required");
        }
        return input;
    }

    static int length(String candidate) {
        String name = requireName(candidate);
        return name.length();
    }
}
~~~

**Phân tích riêng `length`**, không biết hợp đồng của `requireName`, có thể coi giá trị trả về là `MAYBE_NULL` và cảnh báo tại `name.length()`.

**Phân tích liên phương thức** nhìn vào `requireName` sẽ thấy:

- Trên đường `input == null`, callee **ném ngoại lệ**, không trở về bình thường.
- Trên đường `input != null`, callee trả về chính `input`, nên kết quả **khác `null`**.
- Ở call site của `length`, nếu lời gọi trở về bình thường, `name` là `NON_NULL`.
- Vì vậy, `name.length()` không gây `NullPointerException` do chính `name` bị null trên đường trở về bình thường đó.

Thông tin có thể tóm tắt bằng hợp đồng:

~~~text
requireName(input):
    normal return:
        result == input
        result != null
    exceptional exit:
        may throw IllegalArgumentException when input == null
~~~

Đây chỉ là **summary minh họa**, không phải cú pháp chuẩn của công cụ nào. Nếu bộ phân tích không mô hình hóa đường ngoại lệ, nó có thể vừa báo sai ở `name.length()` vừa bỏ sót đường điều khiển bất thường.

### 6.1. Thông tin điều kiện không phải phép gán

Câu lệnh `return input;` trong callee không biến mọi đối số thành non-null. Chính điều kiện `if (input == null) throw ...` bảo đảm rằng **mọi lần trở về bình thường** đều đáp ứng `input != null`.

Một summary tốt nên giữ **điều kiện đi kèm** (*conditional fact*). Nếu chỉ ghi “phương thức trả một `String`” thì ta mất thông tin nullness quan trọng.

## 7. Ví dụ thứ hai: Java truyền đối số theo giá trị nhưng đối tượng có thể bị đổi

Java **truyền tham số theo giá trị** (*pass-by-value*), kể cả khi kiểu tham số là một tham chiếu đối tượng. Callee nhận **bản sao của giá trị tham chiếu**, chứ không nhận một “biến tham chiếu có thể đổi trực tiếp” ở caller.

### 7.1. Gán lại biến tham số không thay biến caller

~~~java
class ReassignDemo {
    static void replace(StringBuilder builder) {
        builder = new StringBuilder("new");
    }

    public static void main(String[] args) {
        StringBuilder original = new StringBuilder("old");
        replace(original);
        System.out.println(original); // old
    }
}
~~~

Callee gán một tham chiếu mới cho **biến tham số cục bộ** `builder`. Biến `original` ở caller vẫn tham chiếu tới đối tượng ban đầu.

### 7.2. Sửa đối tượng qua tham số ảnh hưởng caller

~~~java
class MutationDemo {
    static void appendTag(StringBuilder builder) {
        builder.append("-tag");
    }

    public static void main(String[] args) {
        StringBuilder text = new StringBuilder("old");
        appendTag(text);
        System.out.println(text); // old-tag
    }
}
~~~

Ở đây callee không gán lại biến caller, nhưng đã **thay đổi trạng thái đối tượng** mà caller cũng tham chiếu tới. Bộ phân tích liên phương thức cần theo dõi **heap effect** và **aliasing** — hai tham chiếu có thể chỉ cùng một đối tượng.

### 7.3. Bảng phân loại ảnh hưởng qua tham số

| Hành động trong callee | Caller quan sát được? | Lý do |
|---|---|---|
| `primitiveParam = 10;` | Không tự thay biến primitive ở caller | Tham số nhận bản sao giá trị |
| `objectParam = new X();` | Không tự thay biến tham chiếu ở caller | Biến tham số cục bộ được gán lại |
| `objectParam.field = 10;` | Có thể | Đối tượng được chia sẻ có thể thay đổi |
| `arrayParam[0] = 10;` | Có thể | Mảng là đối tượng và phần tử bị ghi |
| `SomeClass.staticField = 10;` | Có thể | Thay đổi trạng thái static dùng chung |
| `return objectParam;` | Có | Caller nhận tham chiếu tới cùng đối tượng, nếu không có thay đổi khác |
| `throw new RuntimeException();` | Có | Điều khiển không tiếp tục như đường return bình thường |

Từ khóa “có thể” ở bảng có nghĩa caller chỉ quan sát nếu **cùng đối tượng/trạng thái đó** còn có thể truy cập và không bị thay thế bởi thao tác khác. Trong Java đa luồng còn cần xét quy tắc bộ nhớ và đồng bộ.

## 8. Ví dụ Java tổng hợp có thể chạy: đầu vào, trả về và heap effect

Đoạn mã sau giúp quan sát cả **quan hệ actual–formal** lẫn **tác dụng phụ**:

~~~java
public class MethodBoundaryDemo {
    static final class Account {
        private int balance;

        Account(int balance) {
            this.balance = balance;
        }

        int balance() {
            return balance;
        }
    }

    static int clampAmount(int requested) {
        return Math.max(0, requested);
    }

    static int deposit(Account account, int requested) {
        int amount = clampAmount(requested);
        account.balance += amount; // thay đổi heap, caller quan sát được
        return amount;             // giá trị trả về riêng biệt
    }

    static void replaceLocal(Account account) {
        account = new Account(999); // chỉ thay bản sao tham chiếu
    }

    public static void main(String[] args) {
        Account account = new Account(10);
        int deposited = deposit(account, -5);
        replaceLocal(account);

        System.out.println("deposited=" + deposited);
        System.out.println("balance=" + account.balance());
    }
}
~~~

Chạy bằng JDK 11+:

~~~bash
javac MethodBoundaryDemo.java
java MethodBoundaryDemo
~~~

Kết quả dự kiến:

~~~text
deposited=0
balance=10
~~~

Khi phân tích:

1. `main` tạo một `Account` có `balance == 10`.
2. `deposit(account, -5)` truyền tham chiếu `account` và số `-5` qua call site.
3. `deposit` gọi tiếp `clampAmount(-5)`, nhận kết quả `0`.
4. `account.balance += 0` là một **heap write**; hiệu ứng được caller nhìn thấy nhưng trong ví dụ giá trị không đổi.
5. `return amount` truyền `0` về `deposited`.
6. `replaceLocal(account)` gán lại tham số cục bộ; caller vẫn giữ tham chiếu ban đầu.

Bộ phân tích chỉ theo dõi **giá trị trả về** có thể bỏ lỡ thay đổi `balance` nếu `requested` là số dương. Ngược lại, một bộ phân tích coi phép gán lại `account = new Account(999)` là đổi biến caller sẽ mô hình hóa sai ngữ nghĩa Java.

## 9. Call graph và interprocedural control-flow graph

**Call graph** là đồ thị có hướng biểu diễn **lời gọi có thể xảy ra** giữa các phương thức hoặc call site và phương thức đích. Một ví dụ kiến trúc:

~~~java
class Controller {
    private final Service service = new Service();

    void handle(String input) {
        service.process(input);
    }
}

class Service {
    private final Repository repository = new Repository();

    void process(String input) {
        repository.save(input);
    }
}

class Repository {
    void save(String value) {
        // lưu dữ liệu minh họa
    }
}
~~~

Call graph đơn giản:

~~~mermaid
flowchart LR
    C["Controller.handle"] --> S["Service.process"]
    S --> R["Repository.save"]
~~~

Nhưng **call graph chưa phải CFG liên phương thức**. Call graph chỉ cho biết phương thức nào **có thể gọi** phương thức nào; nó thường không giữ mọi câu lệnh trong phương thức, mọi nhánh hoặc điểm trở về đúng call site.

### 9.1. Ba lớp biểu diễn cần phân biệt

| Biểu diễn | Đơn vị | Câu hỏi |
|---|---|---|
| **AST / bytecode IR** | Cú pháp/lệnh hoặc giá trị trung gian | Mã có những biểu thức và thao tác nào? |
| **CFG nội phương thức** | Basic block/câu lệnh và cạnh điều khiển trong một phương thức | Từ điểm A trong phương thức có thể đến điểm B không? |
| **Call graph** | Phương thức/call site và các phương thức đích khả dĩ | Lời gọi này có thể vào phương thức nào? |
| **Interprocedural CFG (ICFG)** | Nút/cạnh điều khiển của nhiều phương thức, liên kết call/return/exception | Đường chạy có thể đi từ call site qua callee rồi trở về đâu? |
| **Interprocedural data-flow graph** | Quan hệ định nghĩa–sử dụng, tham số–đối số, return, heap/field và đôi khi điều khiển | Một giá trị hoặc thuộc tính có thể lan qua ranh giới nào? |

ICFG thường thêm **call edge** đến điểm vào callee và **return edge** từ điểm ra callee tới điểm tiếp tục của caller. Đối với ngoại lệ, còn có cạnh tới handler thích hợp hoặc đường thoát bất thường.

### 9.2. Không nối nhầm return giữa hai call site

~~~java
int a = helper(1); // site A
int b = helper(2); // site B
~~~

Nếu đồ thị cho phép **kết quả của lần gọi từ site A** tự do trở về **continuation của site B**, bộ phân tích có thể tạo đường gọi/trả về không thể xảy ra. Một giải pháp là dùng call stack trừu tượng, cặp call/return khớp nhau hoặc các thuật toán giải bài toán đường đi liên phương thức hợp lệ.

Tính chất **đường call/return khớp** là khác biệt thiết yếu giữa “nối tất cả phương thức thành một đồ thị thường” và một phân tích liên phương thức có ý nghĩa ngữ nghĩa.

## 10. Method summary: thông tin cô đọng đi qua lời gọi

**Method summary** (*bản tóm tắt phương thức*) mã hóa ảnh hưởng của callee lên trạng thái của caller. Nó cho phép tái sử dụng kết quả phân tích thay vì đi vào từng dòng trong callee ở mọi call site.

Một summary có thể mô tả:

- **Đầu vào:** tham số hình thức, receiver, trạng thái field/heap có liên quan, giả định kiểu/nullness/taint.
- **Đầu ra bình thường:** giá trị trả về, quan hệ giữa return và argument, các điều kiện chỉ đúng khi trở về bình thường.
- **Tác dụng phụ:** field/array/object nào có thể bị đọc/ghi, tài nguyên nào có thể được đóng/mở.
- **Thoát bất thường:** có thể ném loại ngoại lệ nào hoặc phải thỏa điều kiện gì để tránh ngoại lệ.
- **Bảo mật:** một nguồn taint được truyền sang return, một tham số khác, trạng thái heap hoặc sink hay không.

Ví dụ các summary **minh họa**:

~~~text
identity(x):
    return == x
    return.taint <- x.taint
    effects: none

requireNonNull(x):
    normal return implies x != null
    return == x
    exceptional exit if x == null

updateBalance(account, delta):
    mayWrite(account.balance)
    newBalance depends on oldBalance and delta
~~~

Không có một **cú pháp summary tiêu chuẩn** áp dụng cho mọi công cụ. Một số công cụ sinh summary tự động; công cụ khác dùng annotation, file mô hình thư viện, quy tắc API hoặc phân tích tại call site.

### 10.1. Summary phải giữ quan hệ, không chỉ một nhãn đầu ra

Xem:

~~~java
static String identity(String text) {
    return text;
}
~~~

Một summary thô “`identity` trả về `MAYBE_NULL`” có thể khiến caller cảnh báo sai:

~~~java
String known = identity("fixed");
System.out.println(known.length()); // an toàn về nullness
~~~

Summary **theo quan hệ** “return là cùng giá trị với argument” cho phép suy ra kết quả từ **trạng thái tại từng call site**:

- Với `identity("fixed")`, kết quả `NON_NULL`.
- Với `identity(maybeNull)`, kết quả có thể `MAYBE_NULL`.

Tương tự với taint: `identity` **không tự tạo taint** và cũng **không khử taint**. Trạng thái return phụ thuộc trạng thái của đối số đi vào.

## 11. Context sensitivity: cùng phương thức nhưng nhiều ngữ cảnh

**Context sensitivity** là mức độ bộ phân tích phân biệt các lần gọi khác nhau của **cùng một phương thức**. Nếu gộp mọi lần gọi vào một trạng thái, nó có thể giữ nhiều khả năng hơn thực tế tại một call site.

~~~java
class Labels {
    static String passThrough(String input) {
        return input;
    }

    static void demo(String maybeNull) {
        String fixed = passThrough("ok");
        String unknown = passThrough(maybeNull);

        System.out.println(fixed.length());
        // unknown.length() có thể gây NullPointerException
    }
}
~~~

### 11.1. Context-insensitive

Một phân tích **không phân biệt ngữ cảnh** (*context-insensitive*) có thể join trạng thái của tham số `input` từ cả hai call site:

~~~text
Site 1: input = NON_NULL
Site 2: input = MAYBE_NULL
Join:   input = MAYBE_NULL
~~~

Nếu công cụ chỉ giữ một trạng thái return chung `MAYBE_NULL` mà không có summary quan hệ, nó có thể báo sai ở `fixed.length()`.

### 11.2. Context-sensitive hoặc summary tham số hóa

Một phân tích có phân biệt call site, hoặc sử dụng summary `return == input` áp dụng riêng ở từng call site, có thể cho:

~~~text
Site 1 -> result NON_NULL
Site 2 -> result MAYBE_NULL
~~~

Một số cách xây context thường gặp:

| Chiến lược | Ý tưởng | Đánh đổi |
|---|---|---|
| **Context-insensitive** | Gộp mọi lần gọi của một method | Nhanh hơn, dễ trộn dữ kiện không liên quan |
| **Call-site sensitivity** | Phân biệt theo một/vài call site gần nhất | Độ chính xác cao hơn; tăng số trạng thái |
| **Object sensitivity** | Phân biệt theo ngữ cảnh tạo/nhận đối tượng | Hữu ích với mã hướng đối tượng; chi phí có thể lớn |
| **Summary tham số hóa** | Mô tả quan hệ giữa input và output cho nhiều caller | Tái sử dụng tốt khi biểu diễn quan hệ đủ mạnh |
| **Flow/path sensitivity** | Giữ thứ tự dòng và một số điều kiện đường đi | Khác trục context sensitivity; cũng tăng chi phí |

Không nên coi “context-sensitive” đồng nghĩa “path-sensitive”. **Context** phân biệt các lời gọi khác nhau; **path** phân biệt các đường điều kiện trong cùng ngữ cảnh.

## 12. Dynamic dispatch: một lời gọi có thể có nhiều callee

Với Java hướng đối tượng, một lời gọi instance có thể được phân giải về khai báo theo **kiểu tĩnh**, nhưng triển khai thực thi có thể phụ thuộc **kiểu runtime** của receiver.

~~~java
interface Formatter {
    String format(String source);
}

class PlainFormatter implements Formatter {
    public String format(String source) {
        return source;
    }
}

class FixedFormatter implements Formatter {
    public String format(String source) {
        return "fixed";
    }
}

class Example {
    static String apply(Formatter formatter, String value) {
        return formatter.format(value);
    }
}
~~~

Khi phân tích `apply`, nếu chưa biết đối tượng `formatter` thuộc lớp nào, tập đích gọi có thể gồm `PlainFormatter.format` và `FixedFormatter.format` (hoặc lớp triển khai khác trong ứng dụng). Hai đích có **summary dữ liệu khác nhau**:

- `PlainFormatter.format`: return phụ thuộc input, có thể giữ taint.
- `FixedFormatter.format`: return là chuỗi hằng, không phụ thuộc input theo ví dụ.

Một phân tích bảo thủ phải xét các đích khả dĩ và join ảnh hưởng phù hợp. Chỉ chọn một triển khai “thường gặp nhất” có thể bỏ sót lỗi.

### 12.1. Overload, override, reflection

Cần tách:

- **Overload:** trình biên dịch chọn chữ ký theo kiểu tĩnh của đối số và quy tắc Java. Hai lời gọi cùng tên có thể thuộc hai phương thức khác nhau.
- **Override/dynamic dispatch:** sau khi biết phương thức được chọn về mặt tĩnh, runtime có thể chạy triển khai override theo lớp đối tượng nhận.
- **Reflection, proxy, dependency injection:** có thể làm tập đích khó xác định; mô hình thiếu có thể làm call graph thiếu cạnh hoặc quá nhiều cạnh.
- **Method reference và lambda:** có thể tạo lời gọi gián tiếp qua functional interface; công cụ cần mô hình cơ chế liên kết phù hợp.

Trên bytecode JVM, các chỉ thị như `invokestatic`, `invokevirtual`, `invokeinterface`, `invokespecial` và `invokedynamic` phản ánh các cơ chế gọi khác nhau. Không nên đồng nhất **một lệnh gọi bytecode** với **một callee duy nhất luôn được xác định chính xác**.

## 13. Ví dụ bảo mật Java: dữ liệu đi qua controller → service → DAO

Trong một ứng dụng web, một chuỗi do người dùng kiểm soát có thể đi qua nhiều lớp trước khi tới API JDBC. Xem mô hình tối giản, trong đó `userControlledName` được **giả định** là dữ liệu không tin cậy do caller cung cấp:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class UserRepository {
    void search(Connection connection, String name) throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + name + "'";

        try (Statement statement = connection.createStatement()) {
            try (var rows = statement.executeQuery(sql)) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}

class UserService {
    private final UserRepository repository = new UserRepository();

    void searchUser(Connection connection, String rawName)
            throws SQLException {
        String trimmed = rawName.trim();
        repository.search(connection, trimmed);
    }
}

class UserController {
    private final UserService service = new UserService();

    void handle(Connection connection, String userControlledName)
            throws SQLException {
        service.searchUser(connection, userControlledName);
    }
}
~~~

Giả sử caller truyền một chuỗi khác null, nhưng có thể chứa ký tự SQL do người dùng chọn. Ở ví dụ này, `trim()` loại khoảng trắng ở đầu/cuối chuỗi, **không** làm dữ liệu trở nên an toàn để ghép vào SQL.

### 13.1. Đường dữ liệu phải theo dõi

~~~mermaid
flowchart TD
    A["Nguồn: userControlledName (untrusted)"] --> B["Controller.handle: actual argument"]
    B --> C["Service.searchUser: formal rawName"]
    C --> D["trim() -> trimmed (vẫn có taint)"]
    D --> E["Repository.search: formal name"]
    E --> F["SQL concatenation: sql"]
    F --> G["JDBC Statement.executeQuery(sql)"]
~~~

Ở đây cần phân biệt:

1. **Luồng điều khiển liên phương thức:** `handle` gọi `searchUser`, rồi `searchUser` gọi `search`.
2. **Luồng dữ liệu qua tham số:** `userControlledName → rawName → trimmed → name`.
3. **Lan truyền taint qua phép biến đổi:** `trim` không loại ảnh hưởng của giá trị gốc.
4. **Sink thực sự:** `java.sql.Statement.executeQuery(String)` nhận chuỗi SQL hoàn chỉnh.
5. **Đường ngoại lệ:** `SQLException` có thể truyền ngược lên caller; việc có ngoại lệ không mặc nhiên xóa nguy cơ của đường đến sink.

Một quy tắc chỉ soi thân `UserRepository.search` có thể biết việc **ghép tham số `name` vào SQL là nguy hiểm khi tham số không tin cậy**, nhưng không chứng minh được nguồn dữ liệu của tham số ở ứng dụng. Một bộ phân tích liên phương thức dùng call graph/summary có thể kết nối dữ liệu từ điểm nhận request đến sink.

**Không phải tên biến `userControlledName` chứng minh nguồn taint.** Trong ứng dụng thật, phải xác minh framework, điểm tiếp nhận input, annotation hoặc hợp đồng API của caller. Đây là điều kiện cần để cảnh báo bảo mật có ý nghĩa.

### 13.2. Sửa đúng ranh giới dữ liệu và câu SQL

Dùng `PreparedStatement` và placeholder cho **giá trị**, thay vì ghép trực tiếp vào cú pháp câu SQL:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

class SafeUserRepository {
    void search(Connection connection, String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setString(1, name);

            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

Giờ `name` được bind như **dữ liệu** qua `setString`. Nếu cần ghép động tên bảng/cột hoặc các phần cấu trúc SQL, placeholder `?` không thay thế trực tiếp tên định danh; phải thiết kế danh sách giá trị cấu trúc được cho phép. Việc gọi `prepareStatement` không tự đảm bảo an toàn nếu SQL **đã** chứa dữ liệu không tin cậy được ghép vào cấu trúc trước đó.

### 13.3. Một summary bảo mật giúp gì?

Ở mức ý tưởng, hai phương thức có summary khác nhau:

~~~text
UserService.searchUser(rawName):
    taint(rawName) -> taint(trimmed)
    forwards trimmed to UserRepository.search(name)

UserRepository.search(name):
    if taint(name):
        may flow into argument of Statement.executeQuery(String)
    effects: JDBC query; may throw SQLException
~~~

Bộ phân tích có thể dùng summary này để nối các call site mà không nhất thiết mở toàn bộ thân phương thức trong mỗi lần gọi. Tuy nhiên, việc **xác định receiver/đích gọi đúng** vẫn quan trọng nếu ứng dụng có nhiều triển khai repository hoặc có dependency injection.

## 14. Các kỹ thuật tổ chức phân tích liên phương thức

Không có một chiến lược duy nhất phù hợp mọi dự án. Một số cách thường gặp:

### 14.1. Mở rộng nội dung callee tại call site (*inlining* về mặt phân tích)

Với những lời gọi đơn giản, bộ phân tích có thể đưa tác động của callee vào vị trí gọi. Cách này trực quan, nhưng **chi phí và số đường đi tăng mạnh** khi call graph lớn, có đệ quy, đa hình hoặc nhiều call site.

### 14.2. Summary-based analysis

Phân tích phương thức một lần hoặc theo từng ngữ cảnh, lưu summary và áp dụng summary tại các call site. Có thể tiết kiệm chi phí khi có nhiều caller, nhưng summary quá thô có thể làm mất thông tin quan hệ.

### 14.3. Top-down và bottom-up

- **Top-down:** khởi đầu từ entry point/caller, truyền bối cảnh đầu vào xuống các callee, rồi suy luận tác động trở về.
- **Bottom-up:** suy luận summary từ những phương thức được gọi, sau đó áp dụng cho caller.
- **Kết hợp:** nhiều công cụ dùng summary bottom-up và chuyên biệt hóa theo bối cảnh top-down khi cần.

**Top-down/bottom-up không đồng nghĩa hoàn toàn với forward/backward data-flow.** Một bài toán taint có thể truyền dữ kiện tiến trong từng phương thức nhưng xây summaries theo thứ tự bottom-up; backward slicing cũng có thể dùng những summary tính từ trước.

### 14.4. Đệ quy và chu trình trong call graph

~~~java
static int sumDown(int n) {
    if (n <= 0) {
        return 0;
    }
    return n + sumDown(n - 1);
}
~~~

Callee của `sumDown` có thể lại là **chính nó**. Nếu cố mở thân phương thức vô hạn ở call site, phân tích sẽ không kết thúc. Thường cần **giải hệ summary có chu trình** và dùng thuật toán điểm cố định (*fixed-point iteration*) trên một miền trừu tượng phù hợp. Trong những miền vô hạn, có thể cần widening để buộc hội tụ và narrowing để cải thiện độ chính xác nếu có cơ sở.

Call graph có thể tạo chu trình cả khi không tự gọi trực tiếp: `A → B → A`. Các thành phần liên thông mạnh (*SCC*) là một cách tổ chức công việc giải các quan hệ đệ quy.

## 15. Phân tích liên phương thức có thể sai ở đâu?

Các nguyên nhân sau ảnh hưởng cả phát hiện lỗi chức năng lẫn phát hiện vấn đề bảo mật:

| Thiếu sót hoặc xấp xỉ | Hậu quả có thể xảy ra | Cách xem xét |
|---|---|---|
| Không biết return của callee | Báo `MAYBE_NULL` dù return luôn non-null; hoặc bỏ qua giá trị gây lỗi | Phân tích thân/summary và điều kiện normal return |
| Bỏ qua heap writes/aliasing | Không thấy đối tượng bị thay đổi qua tham số | Points-to/heap abstraction và mô hình field/array |
| Gộp mọi call site | Trộn dữ liệu sạch và dữ liệu không tin cậy | Context sensitivity hoặc relational summary |
| Call graph quá rộng | Thêm đích gọi/đường dữ liệu thực tế không thể xảy ra | Cải thiện points-to, kiểu, điều kiện dispatch |
| Call graph thiếu cạnh | Bỏ sót phương thức đích, callback, proxy hoặc reflection | Mô hình framework và đường gọi động |
| Không mô hình hóa ngoại lệ | Đường trở về bình thường bị giả định sai; bỏ sót resource leak | Exceptional CFG và summary ngoại lệ |
| Summary thư viện quá lạc quan | Bỏ sót lỗi thật (*false negative*) | Hợp đồng thư viện và cấu hình phiên bản đúng |
| Summary thư viện quá bảo thủ | Cảnh báo ở nhiều vị trí an toàn (*false positive*) | Tinh chỉnh summary bằng chứng cứ |
| Thiếu classpath/JDK phù hợp | Không phân giải được ký hiệu, overload hoặc override | Đồng bộ môi trường phân tích với build |
| Bỏ qua đồng thời và trạng thái chia sẻ | Sai giả định về thứ tự và giá trị giữa thread | Mô hình concurrency/happens-before nếu rule cần |

**Đừng đánh đồng “có đường trong call graph” với “chắc chắn phương thức được chạy”.** Call graph thường biểu diễn một tập **đích khả dĩ**, còn tính khả thi của từng đường phụ thuộc điều kiện, giá trị và ngữ nghĩa của chương trình.

## 16. Đọc cảnh báo: xác định ranh giới bị vượt qua

Giả sử công cụ cho kết quả minh họa:

~~~text
POTENTIAL_SQL_INJECTION
Controller.handle -> Service.searchUser -> Repository.search
Source: untrusted parameter userControlledName
Propagation:
    handle argument -> searchUser.rawName
    rawName.trim() -> trimmed
    search call argument -> Repository.search.name
    SQL concatenation -> sql
Sink: java.sql.Statement.executeQuery(java.lang.String)
~~~

Cách đánh giá một cảnh báo như vậy:

1. **Nguồn (source):** dữ liệu có thực sự đến từ HTTP request, file, environment hay API không tin cậy không? Có annotation/hợp đồng nào xác nhận?
2. **Các call edge:** mỗi lời gọi đã được phân giải tới đúng callee chưa? Có overload, override, dependency injection hay reflection làm đổi đích không?
3. **Các ánh xạ actual → formal:** có đúng biến/đối số tại từng call site không? Một giá trị không liên quan có bị trộn do context-insensitive analysis không?
4. **Return/heap/exception:** có giá trị trả về hoặc tác dụng phụ nào thay đổi trạng thái? Một đường lỗi có bị chặn bởi `throw` hay `return` sớm không?
5. **Phép biến đổi dữ liệu:** thao tác nào thật sự khử nguy cơ, thao tác nào chỉ chuyển đổi hình thức? `trim()` không phải sanitizer chống SQL injection.
6. **Sink:** chính xác là API JDBC và overload nào? Dữ liệu vào câu SQL đã được bind như parameter hay đã được ghép vào cú pháp?
7. **Tính khả thi:** các điều kiện trên đường dữ liệu có thể cùng thỏa không? Một đường liên phương thức trên đồ thị chưa chắc là một đường chạy thực tế.
8. **Khắc phục:** nếu xác nhận nguy cơ, sửa tại chỗ đúng (ví dụ tham số hóa SQL); nếu là *false positive*, ghi lý do, cải thiện rule/summary hoặc suppression hẹp thay vì tắt phân tích hàng loạt.

Nếu dữ kiện về callee không đầy đủ, kết luận phù hợp có thể là **“chưa xác định”**. Một công cụ chất lượng cần thể hiện giả định và giới hạn; không nên mô tả một đường phỏng đoán như sự kiện đã xảy ra.

## 17. Nguồn mã Java và bytecode: ranh giới lời gọi có như nhau?

Về ngữ nghĩa, **các giá trị và tác dụng phụ vẫn đi qua phương thức** dù phân tích đầu vào là `.java` hay `.class`. Nhưng thông tin sẵn có khác nhau:

- **Mã nguồn `.java`:** AST biểu diễn method invocation, receiver, actual arguments, return và khai báo method; với semantic model có thể phân giải ký hiệu/kiểu. Vị trí source thường thuận lợi để gắn cảnh báo cho developer.
- **Bytecode `.class`/`.jar`:** lời gọi thể hiện bằng chỉ thị JVM, operand stack và descriptor; nhận diện phương thức dựa vào thông tin liên kết và phân tích dispatch. Local slots và operand stack có thể không giữ cùng cấu trúc với biến/biểu thức mã nguồn.
- **Generic và lambda:** compiler có thể dùng erasure, bridge methods hoặc các dạng liên kết như `invokedynamic`. Một đường dữ liệu ở bytecode có thể đi qua nút/lời gọi tổng hợp không hiển thị trực tiếp như một phương thức nguồn do developer viết.
- **Thư viện không có source:** công cụ bytecode có thể phân tích `.class` nếu có; công cụ source-based vẫn cần classpath/binary signatures và summary thích hợp.

Vì vậy, cách một công cụ báo “dữ liệu đi qua `method X`” có thể tương ứng với một chain ở mức source, một chuỗi lệnh bytecode hoặc một summary đã suy luận. Hãy đọc đúng **mức biểu diễn** mà công cụ cung cấp.

## 18. Tích hợp vào IDE, build và CI

Một quy trình thực dụng cho quy tắc liên phương thức Java:

1. **Xác định câu hỏi:** kiểm tra giá trị trả về có thể null, tracking tài nguyên hay source-to-sink taint? Cần biết trạng thái local, return, heap hay ngoại lệ?
2. **Chọn ranh giới phân tích:** nội phương thức đủ chưa? Nếu quy tắc phụ thuộc caller/callee, cần summary hoặc phân tích liên phương thức; nếu cần truy vết reflection/framework, xác định mô hình bổ sung.
3. **Chuẩn bị tình huống kiểm thử rule:** một ví dụ lỗi thật qua hai–ba phương thức, một ví dụ an toàn, một ví dụ overload/override và một ví dụ chỉ khác call site để kiểm tra false positive.
4. **Chạy trong IDE:** ưu tiên phản hồi nhanh; thể hiện khi source còn chưa hoàn chỉnh hoặc call graph/classpath chưa đủ.
5. **Chạy trong build:** dùng đúng JDK, language level, dependencies, annotation processors và cấu hình. Những sai lệch này có thể làm thay đổi tập đích gọi hoặc ký hiệu được phân giải.
6. **Tái lập trong CI:** theo dõi quy tắc, mức độ nghiêm trọng, đường chứng cứ và baseline. Ưu tiên cảnh báo mới có căn cứ tốt; cấu hình ngân sách thời gian/bộ nhớ nếu phân tích liên phương thức tốn chi phí.
7. **Triage:** rà actual/formal, return, heap effects, exception paths, context và dynamic dispatch trước khi suppress cảnh báo. Khi cập nhật summary hoặc mô hình API, chạy lại kiểm tra để tránh làm xuất hiện false negative mới.

Các công cụ Java như **Checkstyle, PMD, Error Prone, SpotBugs** và những bộ phân tích bảo mật chuyên dụng có phạm vi AST, kiểu, bytecode và data-flow khác nhau theo phiên bản, rule và cấu hình. Không nên cho rằng mọi công cụ đều cung cấp cùng mức **interprocedural taint/context sensitivity**.

## 19. Bài tập tự kiểm tra

### Bài 1 — Thông tin nội phương thức hay liên phương thức?

~~~java
static int sanitizeScore(int x) {
    return Math.max(0, x);
}

static void handle(int score) {
    int safe = sanitizeScore(score);
    if (safe < 0) {
        alert();
    }
}
~~~

**Hỏi:** Nếu chỉ phân tích `handle` và không biết thân/summary của `sanitizeScore`, có thể chứng minh nhánh `alert()` không khả thi không? Thông tin nào cần vượt qua ranh giới lời gọi?

### Bài 2 — Actual, formal và return

~~~java
static String echo(String text) {
    return text;
}

static void run(String supplied) {
    String result = echo(supplied);
}
~~~

**Hỏi:** Đâu là actual argument, formal parameter và giá trị nhận return? Summary nào phù hợp hơn: “return luôn non-null” hay “return giữ nguyên trạng thái nullness của argument”?

### Bài 3 — Heap và pass-by-value

~~~java
static void mutate(int[] data) {
    data[0] = 9;
    data = new int[] {100};
}
~~~

**Hỏi:** Sau khi caller truyền mảng không rỗng, caller có thể quan sát thay đổi nào? Phép gán lại tham số `data` có đổi biến tham chiếu ở caller không?

### Bài 4 — Dynamic dispatch

~~~java
interface Converter {
    String convert(String input);
}

class Passthrough implements Converter {
    public String convert(String input) { return input; }
}

class Constant implements Converter {
    public String convert(String input) { return "safe"; }
}

static String run(Converter converter, String raw) {
    return converter.convert(raw);
}
~~~

**Hỏi:** Nếu không biết lớp runtime của `converter`, có thể chọn một summary duy nhất của `Passthrough` để suy luận không? Vì sao context và call graph quan trọng?

### Bài 5 — Source-to-sink qua nhiều phương thức

~~~java
static String wrap(String value) {
    return "name='" + value + "'";
}

static void send(Statement st, String raw) throws SQLException {
    st.executeQuery("SELECT * FROM users WHERE " + wrap(raw));
}
~~~

**Hỏi:** Nếu `raw` là dữ liệu không tin cậy, hãy mô tả đường lan truyền qua `wrap` và lời gọi JDBC. Chỉ phân tích `send` có thể cần summary nào của `wrap`?

### Bài 6 — Context-insensitive false positive

~~~java
static String identity(String s) { return s; }

String one = identity("known");
String two = identity(possiblyNull);
~~~

**Hỏi:** Vì sao gộp mọi lời gọi `identity` có thể làm mất độ chính xác tại `one`? Cách dùng summary tham số hóa hoặc phân tích theo call site cải thiện ra sao?

### Bài 7 — Ngoại lệ và đường trở về

~~~java
static String require(String input) {
    if (input == null) throw new IllegalArgumentException();
    return input;
}
static int check(String x) {
    return require(x).length();
}
~~~

**Hỏi:** Có đường thực thi nào trở về bình thường từ `require` mà `result` là null không? Vì sao bỏ qua cạnh ngoại lệ có thể làm cảnh báo sai?

### Gợi ý đáp án

1. **Không đủ** nếu không có hợp đồng hoặc phân tích `sanitizeScore`. Cần summary nói **giá trị trả về >= 0** (và biết ngữ nghĩa `Math.max`) để loại điều kiện `safe < 0`.
2. `supplied` là **actual**, `text` là **formal**, `result` nhận **return**. Summary quan hệ **`return == input`**, truyền trạng thái nullness của đối số, chính xác hơn câu “luôn non-null” vốn sai khi truyền null.
3. Caller có thể thấy **phần tử đầu mảng gốc đổi thành 9**. Phép `data = new int[] {...}` chỉ gán lại **biến tham số cục bộ**, không đổi tham chiếu caller.
4. **Không được** tự chọn `Passthrough` nếu `Constant` cũng có thể được gọi. Cần xét tất cả đích runtime khả dĩ theo kiểu/points-to/call graph rồi kết hợp ảnh hưởng; context giúp thu hẹp loại đối tượng nhận ở từng call site.
5. Đường taint: `raw → actual của wrap → formal value → phép nối chuỗi → return của wrap → đối số SQL của executeQuery(String)`. Summary phù hợp: **taint của argument truyền sang return** (và return gồm chuỗi SQL mang dữ liệu đầu vào). Cần kiểm tra đúng sink JDBC.
6. Gộp `"known"` và `possiblyNull` vào trạng thái formal chung có thể khiến output chung `MAYBE_NULL`, dẫn đến cảnh báo sai ở `one`. Summary `return == s` áp dụng riêng cho từng actual, hoặc phân tích phân biệt context, giữ được `one NON_NULL`.
7. **Không**: khi `input == null`, `require` ném ngoại lệ; mọi normal return đều có `input != null`. Nếu bỏ qua nhánh ngoại lệ và điều kiện normal return, công cụ có thể coi kết quả còn null và báo sai ở `length()`.

## 20. Những điều cần nhớ

- **Thông tin nội phương thức** gồm trạng thái biến cục bộ, điều kiện, CFG, định nghĩa–sử dụng và các phép tính bên trong thân được xét.
- **Thông tin đi qua lời gọi** gồm **actual → formal**, **receiver/this**, **return**, **ngoại lệ**, **heap/field/array writes**, state static và tác động lên tài nguyên.
- **Java truyền tham số theo giá trị**: gán lại tham số không đổi biến caller, nhưng sửa đối tượng được chia sẻ có thể ảnh hưởng caller.
- **Call graph** giúp tìm các callee có thể gọi; **ICFG và data-flow liên phương thức** thể hiện đường điều khiển và giá trị xuyên qua call/return. Cần giữ call/return khớp ngữ cảnh.
- **Method summary** cô đọng quan hệ đầu vào–đầu ra, tác dụng phụ và đường ngoại lệ; summary đủ quan hệ thường chính xác hơn nhãn return cố định.
- **Context sensitivity, dynamic dispatch, recursion, aliasing và thư viện thiếu mô hình** quyết định độ chính xác lẫn chi phí phân tích.
- Khi đọc cảnh báo, hãy xác minh **nguồn dữ liệu, từng ranh giới lời gọi, đích gọi thực sự, đường trả về/tác dụng phụ và sink** trước khi kết luận là lỗi thật hay false positive.

**Câu hỏi trọng tâm:** khi một biến trong caller nhận giá trị hoặc bị ảnh hưởng bởi một lời gọi, **thông tin ấy được tạo bên trong phương thức nào, đã đi qua ranh giới nào và bộ phân tích có đủ chứng cứ để nối đúng chúng hay chưa?**
