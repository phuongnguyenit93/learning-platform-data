# Đồ thị lời gọi, đồ thị luồng điều khiển và đồ thị luồng dữ liệu

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, mục tiêu của việc biểu diễn chương trình là chuyển mã nguồn hoặc bytecode Java thành cấu trúc đủ rõ ràng để công cụ phân tích tĩnh suy luận về **các lời gọi**, **các đường thực thi** và **sự lan truyền giá trị**. Ba cấu trúc quan trọng là **đồ thị lời gọi** (*call graph*, CG), **đồ thị luồng điều khiển** (*control-flow graph*, CFG) và **đồ thị luồng dữ liệu** (*data-flow graph*, DFG).

Chúng thường phối hợp để phát hiện lỗi logic, null dereference, sử dụng tài nguyên sai cách, nguy cơ bảo mật hoặc vi phạm quy tắc. Hiểu các đồ thị này cũng giúp đọc cảnh báo, giải thích *false positive*, nhận diện các vùng phân tích thiếu thông tin và đánh giá công cụ Java trong IDE, build, CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đỉnh (node)** và **cạnh (edge)** của CG, CFG và DFG; đọc đúng ý nghĩa của một đường đi trên mỗi đồ thị.
2. Dựng đồ thị cơ bản từ mã Java có lời gọi phương thức, `if`, `return` và dữ liệu được truyền qua biến.
3. Giải thích vì sao lời gọi đa hình, vòng lặp, ngoại lệ và alias làm việc xây dựng đồ thị phức tạp.
4. Liên hệ ba biểu diễn với phép phân tích liên thủ tục, thuật toán lan truyền trạng thái đến điểm cố định và truy vết *source → sink*.
5. Đánh giá bằng chứng của công cụ thay vì coi một đường trên đồ thị là đường thực thi chắc chắn xảy ra.

## 2. Ba câu hỏi khác nhau về cùng một chương trình

Về mặt toán học, một đồ thị có hướng thường được mô tả bằng `G = (V, E)`, trong đó `V` là tập đỉnh và `E` là tập cạnh có hướng. Ý nghĩa cụ thể của đỉnh và cạnh **phụ thuộc loại đồ thị**:

| Biểu diễn | Đỉnh thường là | Cạnh cho biết | Câu hỏi điển hình |
| --- | --- | --- | --- |
| **Call graph (CG)** | Phương thức/hàm, đôi khi gồm ngữ cảnh gọi hoặc call site | Một phương thức **có thể gọi** phương thức khác | “Luồng từ endpoint có thể đến hàm truy vấn database nào?” |
| **Control-flow graph (CFG)** | Basic block hoặc lệnh trong một phương thức | Điều khiển **có thể chuyển** từ lệnh/khối này sang lệnh/khối khác | “Có đường nào đến thao tác dùng biến khi biến chưa được khởi tạo đúng không?” |
| **Data-flow graph (DFG)** | Giá trị, định nghĩa biến, phép toán hoặc lệnh | Giá trị/định nghĩa **có thể ảnh hưởng** một phép sử dụng dữ liệu khác | “Giá trị từ tham số HTTP có đến lệnh thực thi SQL không?” |

**Lưu ý về thuật ngữ:** Một số công cụ dùng *DFG* cho đồ thị **định nghĩa–sử dụng (def-use)**; công cụ khác dùng *data-flow* để chỉ đồ thị **phụ thuộc dữ liệu**, hoặc chỉ hiển thị **đường truy vết taint**. Khi đọc báo cáo, phải kiểm tra mô hình của công cụ. **Data-flow analysis (phân tích luồng dữ liệu)** là một nhóm kỹ thuật tính toán thông tin trên đồ thị; không đồng nghĩa mọi công cụ phải xuất ra một tệp DFG riêng.

Một cách nhớ:

- **CG:** *Ai có thể gọi ai?*
- **CFG:** *Sau bước này có thể chạy bước nào?*
- **DFG:** *Giá trị này đến từ đâu và được dùng ở đâu?*

Trong thực tế, chúng hỗ trợ nhau: CFG cung cấp các đường đi trong phương thức; CG nối các phương thức; DFG hoặc phân tích luồng dữ liệu theo dõi giá trị dọc theo những đường có thể thực hiện.

## 3. Ví dụ Java xuyên suốt

Xét mã rút gọn tính giá sau giảm giá:

```java
interface DiscountPolicy {
    int apply(int subtotal);
}

final class TenPercentDiscount implements DiscountPolicy {
    @Override
    public int apply(int subtotal) {
        return subtotal - subtotal / 10;
    }
}

final class CheckoutService {
    private final DiscountPolicy discount;

    CheckoutService(DiscountPolicy discount) {
        this.discount = discount;
    }

    int total(int unitPrice, int quantity, boolean eligible) {
        if (quantity <= 0) {
            return 0;
        }

        int subtotal = unitPrice * quantity;
        int result;
        if (eligible) {
            result = discount.apply(subtotal);
        } else {
            result = subtotal;
        }
        return Math.max(0, result);
    }
}
```

Giả sử một chỗ khác trong ứng dụng tạo đối tượng bằng `new CheckoutService(new TenPercentDiscount())`. Đó là **một cách khởi tạo cụ thể**, chưa chứng minh mọi đối tượng `CheckoutService` trong ứng dụng đều nhận cùng một implementation.

Với ví dụ này:

- CG quan tâm đến lời gọi `DiscountPolicy.apply` và `Math.max` trong `CheckoutService.total`.
- CFG quan tâm đến nhánh `quantity <= 0`, nhánh `eligible`, các lệnh `return` và điểm hợp nhánh.
- DFG quan tâm đến cách `unitPrice` và `quantity` tạo `subtotal`, `subtotal` tạo `result`, rồi `result` đi vào `Math.max`.

**Giới hạn ví dụ:** Phép nhân `int` có thể tràn số nếu đầu vào không được ràng buộc; các đồ thị hỗ trợ phân tích nhưng không tự chứng minh yêu cầu nghiệp vụ về giá tiền đã được đáp ứng. Trong hệ thống thực, cần hợp đồng giá trị, kiểm thử và cách xử lý tiền tệ phù hợp.

## 4. Đồ thị lời gọi — Call graph

### 4.1. Đọc cạnh của CG

Ở biểu diễn đơn giản, mỗi đỉnh là một phương thức; cạnh `A → B` nghĩa là phân tích cho rằng **A có thể gọi B**. CG thường mô tả các **khả năng** gọi, không phải nhật ký các lời gọi đã xảy ra.

```mermaid
flowchart LR
    C["CheckoutService.total"]
    D["TenPercentDiscount.apply"]
    M["Math.max"]
    C -.->|Đích khả dĩ của lời gọi đa hình| D
    C -->|Lời gọi static| M
```

Đồ thị trên chỉ minh họa một triển khai `DiscountPolicy` đã biết trong ví dụ. Nếu classpath chứa `SeasonalDiscount` cũng triển khai interface, hoặc đối tượng `discount` có thể được cung cấp ở nơi khác, tập đích khả dĩ có thể lớn hơn.

CG có thể bao gồm lời gọi từ constructor, lambda, callback và thư viện; các công cụ khác nhau có thể chọn cách biểu diễn đỉnh cho những lời gọi này khác nhau.

### 4.2. Lời gọi tĩnh và lời gọi động

| Dạng lời gọi Java | Ví dụ | Khó khăn khi dựng CG |
| --- | --- | --- |
| Lời gọi static | `Math.max(0, result)` | Đích được khai báo trực tiếp, thường dễ xác định |
| Lời gọi private hoặc constructor | `new TenPercentDiscount()` | Thường dễ gắn tới phương thức đích cụ thể từ bytecode |
| Gọi qua interface | `discount.apply(subtotal)` | Đích phụ thuộc kiểu thực của receiver lúc chạy |
| Ghi đè phương thức | `handler.handle(event)` | Có thể có nhiều implementation |
| Reflection | `method.invoke(target)` | Đích có thể phụ thuộc chuỗi cấu hình và thông tin runtime |
| Callback, dependency injection | Đối tượng được framework truyền vào | Cần mô hình hóa entry point, container và cơ chế đăng ký |
| Lambda và method reference | `items.forEach(this::save)` | Biểu diễn bytecode và lời gọi động cần được giải mã/mô hình hóa đúng |

Trong bytecode, `invokestatic`, `invokevirtual`, `invokeinterface`, `invokespecial` và `invokedynamic` mang những đặc điểm dispatch khác nhau. **Nhìn thấy một call site không đồng nghĩa xác định được chính xác mọi đích thực thi**.

### 4.3. Xấp xỉ tập đích lời gọi

Những cách tiếp cận điển hình:

- **Class Hierarchy Analysis (CHA):** dùng quan hệ kế thừa/interface để tìm những phương thức triển khai có thể khớp. Có thể thêm các cạnh không bao giờ được thực thi trong ứng dụng.
- **Rapid Type Analysis (RTA):** dùng thêm thông tin những lớp được khởi tạo trong phạm vi phân tích để thu hẹp đích. Nếu thiếu entry point, reflection hay tạo đối tượng ngoài phạm vi, kết quả có thể thiếu đích thật.
- **Points-to analysis:** ước lượng tập đối tượng một tham chiếu có thể trỏ tới; thường phân biệt receiver chính xác hơn với chi phí phân tích lớn hơn.
- **Context-sensitive analysis:** có thể phân biệt một phương thức được gọi từ các ngữ cảnh khác nhau, giảm việc trộn thông tin giữa những lời gọi.

Ví dụ, biết biến `discount` luôn trỏ tới `TenPercentDiscount` ở một ngữ cảnh cho phép phân tích chính xác hơn so với việc chỉ biết nó có kiểu `DiscountPolicy`. Tuy nhiên, tính chính xác của kết luận phụ thuộc phạm vi lớp, giả định về khởi tạo và thuật toán.

### 4.4. CG giúp phát hiện điều gì?

CG hỗ trợ tìm nơi có thể chạm tới API nguy hiểm, lan truyền thay đổi giữa các phương thức, kiểm tra quy tắc phụ thuộc, tìm entry point và nối phân tích bảo mật qua nhiều tầng: controller → service → repository → JDBC.

Đặc biệt lưu ý hai loại sai lệch:

1. **Cạnh dư:** đồ thị chứa một lời gọi có thể theo mô hình nhưng không khả thi khi chạy; đường cảnh báo dựa trên cạnh đó có thể là *false positive*.
2. **Cạnh thiếu:** công cụ không nhìn thấy reflection, callback hoặc implementation ngoài classpath; đường rủi ro thật có thể bị bỏ sót (*false negative*).

## 5. Đồ thị luồng điều khiển — Control-flow graph

### 5.1. Basic block và các cạnh điều khiển

Một **basic block** là chuỗi lệnh mà điều khiển đi vào từ đầu khối và đi qua các lệnh theo thứ tự, không có nhánh giữa chừng (trong mô hình CFG đang dùng). Cạnh nối các block diễn tả chuyển điều khiển có thể xảy ra do rẽ nhánh, vòng lặp, nhảy, kết thúc, hoặc ngoại lệ.

CFG rút gọn cho `CheckoutService.total`:

```mermaid
flowchart TD
    B0["B0: entry; quantity <= 0?"]
    B1["B1: return 0"]
    B2["B2: subtotal = unitPrice * quantity; eligible?"]
    B3["B3: result = discount.apply(subtotal)"]
    B4["B4: result = subtotal"]
    B5["B5: return Math.max(0, result)"]
    X["Normal exit"]
    B0 -->|đúng| B1
    B0 -->|sai| B2
    B1 --> X
    B2 -->|eligible = true| B3
    B2 -->|eligible = false| B4
    B3 --> B5
    B4 --> B5
    B5 --> X
```

Đây là **CFG của các đường đi bình thường được giản lược**. Chưa thể hiện lối thoát do ngoại lệ từ `discount.apply`, ngoại lệ khi thao tác trên đối tượng không hợp lệ hoặc mô hình ngoại lệ ngầm. Công cụ phân tích thực tế có thể thêm các cạnh ngoại lệ và đỉnh kết thúc bất thường.

Một số quan sát:

- Nếu `quantity <= 0`, phương thức trả về ngay và không gọi `discount.apply`.
- Cả hai nhánh của `eligible` đều hợp lại trước `Math.max`.
- **Một đường đi trong CFG chỉ là đường có thể đi qua theo mô hình.** Để biết đường có khả thi, còn phải xét điều kiện và các ràng buộc giá trị.

### 5.2. CFG không chỉ có if/else

| Cấu trúc Java | Đặc điểm CFG cần biểu diễn |
| --- | --- |
| `if` / `switch` | Nhiều nhánh và các điểm hợp |
| `for` / `while` | Cạnh quay lại đầu vòng lặp (*back edge*), đường thoát |
| `break` / `continue` | Chuyển điều khiển tới điểm thoát/kiểm tra vòng lặp |
| `return` / `throw` | Điểm kết thúc bình thường hoặc bất thường |
| `try` / `catch` / `finally` | Luồng ngoại lệ và các đường thực hiện `finally` phù hợp |
| Gọi phương thức | Có thể trở lại lệnh kế tiếp hoặc thoát vì ngoại lệ; phân tích liên thủ tục cần nối thêm callee |

Đặc biệt với Java, sự khác biệt giữa **CFG chỉ có cạnh bình thường** và **CFG có mô hình ngoại lệ** có thể thay đổi kết luận về việc tài nguyên có được giải phóng ở mọi đường hay không.

### 5.3. Dùng CFG để trả lời câu hỏi về đường đi

Ví dụ:

```java
String normalize(String text) {
    if (text == null) {
        return "(missing)";
    }
    return text.trim();
}
```

Để chứng minh `text.trim()` không gọi trên `null` theo luồng bình thường của phương thức này, cần thấy nhánh `text == null` kết thúc bằng `return`; chỉ nhánh còn lại tới `trim()`. Một phân tích **nhạy theo đường đi (path-sensitive)** có thể ghi nhớ điều kiện `text != null` ở nhánh còn lại. Phân tích kém chính xác hoặc thiếu mô hình có thể vẫn phát cảnh báo, trong khi những đường ngoài phạm vi có thể bị bỏ sót.

CFG cũng là cơ sở để tìm mã không tới được, các nhánh không kết thúc, và các điểm bắt buộc đi qua (*dominator*) trong một đồ thị nhất định. Tuy nhiên, “có đường trên CFG” chưa đủ kết luận đường đó có dữ liệu đầu vào khả thi.

## 6. Đồ thị luồng dữ liệu — Data-flow graph

### 6.1. Định nghĩa, sử dụng và phụ thuộc

Với quy ước **def-use**, mỗi phép gán tạo một **định nghĩa (definition)** mới của biến/giá trị; một lệnh đọc giá trị đó là một **use**. Cạnh dữ liệu nối định nghĩa đến phép sử dụng mà định nghĩa đó có thể đạt tới.

Trong `total`, đầu vào `unitPrice` và `quantity` được dùng để tạo `subtotal`; `subtotal` có thể được truyền cho `discount.apply` hoặc đưa trực tiếp vào `result`; `result` cuối cùng đi tới `Math.max`.

```mermaid
flowchart LR
    U["unitPrice"]
    Q["quantity"]
    MUL["phép nhân"]
    S["subtotal"]
    DIS["discount.apply"]
    T["result_true"]
    F["result_false"]
    PHI["hợp giá trị result"]
    MAX["Math.max"]
    RET["giá trị trả về"]
    U --> MUL
    Q --> MUL
    MUL --> S
    S --> DIS
    DIS --> T
    S --> F
    T --> PHI
    F --> PHI
    PHI --> MAX
    MAX --> RET
```

Đồ thị là minh họa rút gọn cho **giá trị có thể được truyền đi**. Nó chưa mô tả mọi tác dụng phụ của phương thức, các trạng thái heap hoặc cạnh điều khiển.

Điều kiện `eligible` **quyết định nhánh nào được thực thi**, nhưng không nhất thiết là một cạnh truyền dữ liệu trực tiếp tới `subtotal`. Nếu muốn xét cả **phụ thuộc điều khiển** lẫn **phụ thuộc dữ liệu**, người ta có thể dùng một dạng *program dependence graph* (PDG). Đây là phân biệt quan trọng khi theo dõi sự lan truyền của thông tin nhạy cảm.

### 6.2. Điểm hợp nhánh và Static Single Assignment

Hai nhánh đều gán cho `result`. Dạng trung gian **Static Single Assignment (SSA)** đặt mỗi phép gán vào một tên duy nhất, nhờ đó dễ xác định luồng định nghĩa–sử dụng:

```text
subtotal_1 = unitPrice_0 * quantity_0
if eligible_0:
    result_1 = discount.apply(subtotal_1)
else:
    result_2 = subtotal_1
result_3 = phi(result_1, result_2)
return max(0, result_3)
```

Hàm `phi` (`φ`) trong SSA **không phải một lời gọi Java chạy thực tế**. Nó biểu thị chọn giá trị được định nghĩa tại nhánh tiền nhiệm tương ứng khi các đường điều khiển hợp lại. Nó giúp tính def-use chính xác hơn, đặc biệt ở nhánh và vòng lặp.

Đồ thị dữ liệu được dựng ở mức bytecode có thể chuyển các thao tác trên operand stack thành một IR rõ ràng hơn; các công cụ khác nhau có thể đặt tên biến và tổ chức node khác nhau.

### 6.3. Biến tham chiếu, heap và alias

Phân tích các giá trị nguyên đơn giản tương đối dễ; đối tượng Java làm bài toán phức tạp hơn:

```java
final class Box {
    String value;
}

void update(Box left, Box right) {
    left.value = "safe";
    System.out.println(right.value);
}
```

Nếu `left` và `right` trỏ tới **cùng một `Box`**, việc gán qua `left.value` ảnh hưởng giá trị đọc qua `right.value`. Nếu chúng là hai đối tượng khác nhau, ảnh hưởng này không tồn tại. DFG đủ chính xác cho heap thường cần **alias/points-to analysis** và mô hình về field, mảng, collection hoặc tác dụng phụ khi gọi phương thức.

Thiếu thông tin alias có thể tạo nhiều cạnh dữ liệu dư, hoặc bỏ sót một phụ thuộc có thật nếu analyzer giả định sai.

## 7. Phân tích luồng dữ liệu chạy trên CFG như thế nào?

DFG có thể được tạo từ kết quả của nhiều phép phân tích. Một kỹ thuật nền tảng là tính thông tin **IN/OUT** cho các block trên CFG đến khi không còn thay đổi (*fixed point*).

Lấy phép phân tích **reaching definitions** làm ví dụ: ta muốn biết những lệnh gán nào có thể là nguồn của giá trị tại một điểm trong chương trình.

Với mỗi basic block `B` trong phân tích tiến (*forward may-analysis*):

```text
IN[B]  = union(OUT[P] với mọi P là tiền nhiệm của B)
OUT[B] = GEN[B] union (IN[B] minus KILL[B])
```

Trong đó:

- `GEN[B]`: những định nghĩa được tạo trong block còn có hiệu lực ở cuối block.
- `KILL[B]`: những định nghĩa bị ghi đè bởi các phép gán trong block.
- `union`: phép hợp, vì câu hỏi là định nghĩa nào **có thể** đạt tới điểm đang xét.

Một cách triển khai là thuật toán **worklist**:

```text
Khởi tạo IN, OUT cho các block theo miền phân tích.
Đưa các block cần xét vào worklist.
Trong khi worklist chưa rỗng:
    Lấy một block B.
    Tính IN[B] từ OUT của các tiền nhiệm.
    Tính OUT_moi = transfer_B(IN[B]).
    Nếu OUT_moi khác OUT[B]:
        OUT[B] = OUT_moi.
        Đưa các block kế tiếp của B trở lại worklist.
Kết thúc khi không còn trạng thái thay đổi.
```

Các vòng lặp tạo chu trình trên CFG, nên có thể phải thăm lại block nhiều lần. Trên **miền hữu hạn** và với hàm truyền phù hợp đơn điệu, quá trình lặp có thể hội tụ về điểm cố định. Phép **diễn giải trừu tượng** mở rộng ý tưởng này sang các miền giá trị như “có thể null”, khoảng số, tập kiểu, tình trạng tài nguyên hoặc trạng thái nhiễm dữ liệu; một số miền cần *widening* hoặc giới hạn khác để bảo đảm hội tụ.

Đừng nhầm:

- **CFG:** cấu trúc đường chuyển điều khiển.
- **Phân tích luồng dữ liệu:** phép tính trạng thái trên các đường đó.
- **DFG/def-use graph:** biểu diễn những mối liên hệ dữ liệu được xây dựng hoặc sử dụng từ kết quả phân tích.

## 8. Kết hợp CG, CFG, DFG để truy vết nguy cơ bảo mật

Giả sử một endpoint nhận tên người dùng rồi chuyển qua repository:

```java
// Ví dụ rút gọn: httpName được lấy từ tham số HTTP.
void search(java.sql.Statement statement, String httpName)
        throws java.sql.SQLException {
    String normalized = httpName.trim();
    String sql =
        "SELECT id FROM users WHERE name = '" + normalized + "'";
    try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            // Xử lý các dòng kết quả
        }
    }
}
```

Nếu `httpName` có thể đến từ yêu cầu không đáng tin, cách nối chuỗi này có **nguy cơ SQL injection**. Ba loại đồ thị đóng vai trò khác nhau:

1. **CG:** tìm được chuỗi lời gọi từ HTTP handler đến phương thức `search`, rồi tới `Statement.executeQuery`. Nếu lời gọi qua interface/JDBC driver, đích triển khai thực có thể cần mô hình riêng.
2. **CFG:** xác định có đường thực thi dẫn đến `executeQuery` và những nhánh/ngoại lệ tác động đến đường đi. Trong ví dụ, `httpName.trim()` còn có thể ném ngoại lệ nếu `httpName == null`.
3. **DFG/taint analysis:** theo dõi `httpName` → `normalized` → `sql` → đối số của `executeQuery`. Phép `trim()` bỏ khoảng trắng ở đầu/cuối **không phải thao tác khử nguy cơ SQL injection**.

```mermaid
flowchart LR
    S["HTTP parameter: source"]
    T["trim()"]
    Q["SQL concatenation"]
    K["Statement.executeQuery: sink"]
    S --> T --> Q --> K
```

**Cách khắc phục phù hợp** là tham số hóa giá trị bằng `PreparedStatement`:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (java.sql.PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, httpName);
    try (java.sql.ResultSet rows = ps.executeQuery()) {
        while (rows.next()) {
            // Xử lý các dòng kết quả
        }
    }
}
```

Trong ví dụ này, `connection` là một `java.sql.Connection` hợp lệ được cung cấp bởi phương thức gọi. Tham số hóa giá trị không tự xử lý mọi vấn đề bảo mật khác như phân quyền hoặc tên bảng/cột động; các định danh SQL động vẫn cần kiểm soát bằng danh sách cho phép và thiết kế riêng.

Một công cụ có thể hiển thị **trace** từ source đến sink, nhưng trace đó vẫn là kết quả của mô hình tĩnh. Người review cần kiểm tra điều kiện thực thi, nguồn dữ liệu, khả năng sanitize, phạm vi mã và phiên bản rule. Việc chỉ thấy một đường nối trên DFG không thay thế xác minh khả năng khai thác.

## 9. Phân tích nội bộ phương thức và liên thủ tục

### Intraprocedural analysis — trong một phương thức

Phân tích sử dụng CFG và các định nghĩa biến của một phương thức. Nó có thể kiểm tra nhánh null, biến chưa khởi tạo, tài nguyên mở/đóng hoặc giá trị tới một call site. Nhưng khi gặp `discount.apply(subtotal)`, nếu không có mô hình phương thức được gọi, analyzer có thể chỉ biết kết quả trả về là một giá trị “chưa biết”.

### Interprocedural analysis — qua nhiều phương thức

Phân tích dùng CG để nối những luồng gọi qua caller/callee; có thể truyền dữ liệu từ đối số sang tham số hình thức, từ `return` về call site, và theo dõi tác dụng phụ lên heap.

Để tiết kiệm chi phí, công cụ thường dùng **method summary**: mô tả ngắn gọn những gì một phương thức làm với đầu vào/đầu ra thay vì mở rộng toàn bộ CFG mỗi lần. Ví dụ, summary của một hàm có thể ghi rằng “đầu ra phụ thuộc đối số thứ nhất” hoặc “có thể ném ngoại lệ”.

Các lựa chọn thiết kế ảnh hưởng độ chính xác:

| Đặc tính | Câu hỏi | Hệ quả nếu đơn giản hóa |
| --- | --- | --- |
| **Flow-sensitive** | Phân biệt trạng thái trước và sau phép gán? | Có thể trộn các định nghĩa không cùng thời điểm |
| **Path-sensitive** | Phân biệt thông tin ở từng nhánh điều kiện? | Có thể ghép những đường không thể cùng xảy ra |
| **Context-sensitive** | Phân biệt cùng callee được gọi ở các ngữ cảnh khác nhau? | Có thể trộn dữ liệu giữa các call site |
| **Field/heap-sensitive** | Phân biệt trường/đối tượng khác nhau? | Có thể gộp nhiều phụ thuộc dữ liệu |
| **Exception-aware** | Xét đường thoát do ngoại lệ? | Có thể bỏ sót đường không giải phóng tài nguyên |

“Nhạy hơn” thường tăng độ chính xác nhưng cũng tăng chi phí bộ nhớ và thời gian. Không phải mọi công cụ chọn cùng một mức độ; bộ quy tắc cũng có thể dùng thuật toán khác nhau.

## 10. Biểu diễn mã nguồn và bytecode Java

Từ cùng một dự án, công cụ có thể đi theo những tuyến xử lý khác nhau:

```text
Java source
  |
  +--> Parser --> AST / symbols ----+
  |                                 |
  +--> javac --> .class bytecode ---+--> IR --> CFG / CG / data-flow facts
                                              |
                                              v
                                      Rules and findings
```

**AST** giữ cấu trúc cú pháp gần với mã nguồn, hữu ích cho quy tắc tên, biểu thức, import và định vị cảnh báo. **Bytecode** biểu diễn thao tác mà JVM thực hiện sau biên dịch, hữu ích cho phân tích mẫu lỗi và phụ thuộc qua class đã biên dịch. Một **intermediate representation (IR)** có thể làm rõ biến, lệnh, giá trị trên operand stack, nhánh và lời gọi để thuật toán chạy thuận tiện hơn.

Những khác biệt cần để ý:

- Một cấu trúc nguồn có thể biên dịch thành nhiều lệnh bytecode; line number và debug information giúp ánh xạ về dòng nguồn nhưng có thể thiếu hoặc không đầy đủ.
- Compiler tạo các cấu trúc hỗ trợ lambda, switch, record và các tính năng Java khác; dạng IR phụ thuộc công cụ và phiên bản bytecode.
- Nếu thiếu lớp hoặc dependency trong classpath, lời gọi đa hình và thông tin kiểu có thể kém chính xác.
- Reflection, native code, dependency injection và cấu hình runtime không phải lúc nào cũng suy được từ source/bytecode hiện diện.
- Có quy tắc chỉ cần AST; có quy tắc cần CFG, call graph và dữ liệu liên thủ tục. Không nên suy độ sâu phân tích chỉ từ việc công cụ tuyên bố “quét Java”.

Khi tích hợp vào build, cần kiểm tra **giai đoạn chạy** của công cụ: trình phân tích bytecode cần đầu ra biên dịch tương ứng với commit; trình phân tích nguồn có thể cần classpath để resolve symbol; kiểm tra CI phải xác thực job hoàn thành và không bỏ qua module.

## 11. Đọc một cảnh báo có đồ thị hoặc trace

Một báo cáo giả định có thể trông như sau:

```text
Rule: possible-untrusted-sql
Entry: SearchController.search
Call chain: SearchController.search -> UserRepository.search
Flow: request parameter -> normalized -> sql -> executeQuery
Location: UserRepository.java, call to executeQuery
Analysis scope: application modules + modeled libraries
```

Để đánh giá, hãy đi theo thứ tự:

1. **Xác định CG:** endpoint nào là entry point, các phương thức nào xuất hiện trong chuỗi lời gọi, có cạnh nào cần reflection/callback mà công cụ chưa thể dựng đầy đủ không?
2. **Xác định CFG:** những nhánh nào phải xảy ra để tới sink; có `return`, `throw`, guard hoặc ngoại lệ khiến đường này bất khả thi không?
3. **Xác định DFG:** tham số đầu vào có thật sự ảnh hưởng đối số sink không; có phép gán lại, sanitizer đúng ngữ cảnh hoặc alias nào bị bỏ sót không?
4. **Kiểm tra điều kiện của rule:** rule đang bật, có suppression/baseline, thư viện được mô hình hóa và classpath chính xác không?
5. **Xác nhận rủi ro và sửa:** sửa nguyên nhân ở API hoặc luồng dữ liệu; thêm kiểm thử phù hợp; chạy lại phân tích và xác nhận báo cáo trên đúng phiên bản mã.

Phân biệt các phát biểu:

- **“Đồ thị có một đường”**: analyzer dựng được chuỗi cạnh theo các giả định của nó.
- **“Đường thực thi khả thi”**: có đầu vào và trạng thái hợp lệ khiến điều khiển đi qua đường đó.
- **“Có lỗi hoặc có lỗ hổng khai thác được”**: cần thêm ràng buộc ngữ nghĩa, hợp đồng API, mô hình đe dọa hoặc bằng chứng thực nghiệm.

Không được tự động coi ba phát biểu là tương đương.

## 12. Những giới hạn và nguồn false positive/false negative

| Giới hạn | Tác động điển hình | Cách kiểm chứng hoặc giảm rủi ro |
| --- | --- | --- |
| CG thêm nhiều đích ảo không thực thi | Cảnh báo đi qua callee không thể nhận receiver đó | Kiểm tra điểm khởi tạo, kiểu receiver và points-to/context |
| CG thiếu callback/reflection | Bỏ sót chuỗi gọi thật | Kiểm tra entry point, cấu hình framework và mô hình thư viện |
| CFG bỏ qua ngoại lệ | Kết luận sai về đường đóng tài nguyên, return hoặc cleanup | Xem đường exceptional và xử lý `finally` |
| CFG không phân biệt điều kiện đường đi | Có đường đi hình thức nhưng đầu vào thực tế không thể kích hoạt | Xét guard, path conditions và test |
| DFG gộp đối tượng hoặc các bản ghi | Có cạnh phụ thuộc giả hoặc bỏ sót alias thật | Review field/heap, khả năng alias và mutation |
| Phân tích dữ liệu qua thư viện chưa mô hình hóa | Đầu ra bị coi “unknown” hoặc mất chuỗi source → sink | Thêm dependency, summary và rà soát bằng tay |
| Phạm vi scan thiếu module/bytecode | Không có node và cạnh đại diện mã bị bỏ qua | Kiểm tra build, classpath, include/exclude và báo cáo coverage |

Một đồ thị **xấp xỉ bảo thủ** có thể có cạnh dư để tránh bỏ sót, dẫn đến false positive. Nhưng công cụ thực tế còn chịu giới hạn tài nguyên, mô hình thư viện, phạm vi và lựa chọn quy tắc nên vẫn có thể xảy ra false negative. **0 cảnh báo không chứng minh đồ thị đã bao trùm toàn bộ hành vi chương trình**.

## 13. Thực hành tự kiểm tra

Xét phương thức:

```java
int calculate(int value, boolean skip) {
    int output = 1;
    if (skip) {
        return output;
    }
    output = value * 2;
    return output;
}
```

**Câu hỏi:**

1. CFG cần bao nhiêu nhánh chính xuất phát từ điều kiện `skip` và các nhánh đó kết thúc ở đâu?
2. Có thể nói `value` ảnh hưởng mọi giá trị trả về không? Giải thích bằng DFG.
3. Nếu phương thức được gọi từ ba phương thức khác nhau, CG cần mô tả điều gì? Một CG có nhất thiết chứa ba bản sao của `calculate` không?
4. Một analyzer thấy `value * 2` nhưng chưa có thông tin về miền `value`. Có thể kết luận không bao giờ xảy ra tràn `int` không?
5. Nếu một rule báo `output` có hai định nghĩa có thể đạt tới `return`, cần phân biệt `return` nào và điều kiện nhánh nào?

**Gợi ý trả lời:**

1. Hai nhánh: `skip == true` tới `return 1`; `skip == false` tới phép gán `value * 2` và `return output` thứ hai.
2. Không. Nhánh `skip == true` trả về hằng `1`, độc lập với `value`; nhánh còn lại trả về giá trị phụ thuộc `value`.
3. CG mô tả các cạnh từ ba caller đến `calculate`; một CG *context-insensitive* có thể dùng chung một đỉnh `calculate`, còn biểu diễn nhạy ngữ cảnh có thể phân biệt các ngữ cảnh gọi.
4. Không. Phép nhân `int` có thể tràn nếu không có ràng buộc đủ mạnh trên đầu vào; cần suy luận miền giá trị hoặc kiểm thử trường hợp biên.
5. Hai `return` thuộc hai nhánh khác nhau. Định nghĩa ban đầu của `output` tới `return` sớm; định nghĩa sau phép nhân tới `return` cuối. Phân tích nhạy theo luồng phải tôn trọng thứ tự và điều kiện đi tới mỗi lệnh.

### Bài tập ứng dụng mở rộng

Chọn một cảnh báo null dereference hoặc luồng dữ liệu đáng ngờ trong dự án Java:

1. Viết chuỗi caller → callee để phác họa CG, ghi chú các lời gọi qua interface.
2. Vẽ CFG rút gọn của phương thức chứa cảnh báo, có các nhánh return và ngoại lệ liên quan.
3. Tìm định nghĩa đầu tiên của biến đang bị nghi ngờ và lần theo các use tới vị trí cảnh báo để phác họa DFG.
4. Nêu ít nhất một giả định có thể khiến cảnh báo là false positive và một giới hạn có thể gây false negative.
5. Đề xuất một test hoặc bước review kiểm chứng, sau đó mô tả cách xem lại cảnh báo trong IDE/build/CI.

## 14. Ghi nhớ

- **CG** nối các phương thức có thể gọi nhau; **CFG** nối các bước điều khiển có thể liên tiếp; **DFG** nối những định nghĩa, phép biến đổi và nơi sử dụng dữ liệu.
- CFG của một phương thức thường là nền tảng cho **data-flow analysis**; CG giúp mở rộng suy luận **liên thủ tục**; DFG/def-use giúp giải thích một giá trị đến từ đâu.
- **Đường trên đồ thị không mặc nhiên là một lần chạy có thật.** Cần kiểm tra điều kiện, receiver, alias, thư viện và giả định của analyzer.
- SSA, phép hợp trạng thái và tính đến điểm cố định giúp mô hình hóa nhánh, vòng lặp và các giá trị có thể tới một điểm trong chương trình.
- Khi đọc cảnh báo Java từ mã nguồn hoặc bytecode, hãy đối chiếu **lời gọi – đường điều khiển – đường dữ liệu** và xác nhận phạm vi scan trước khi kết luận.
