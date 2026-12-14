# Nội tuyến phân tích và sử dụng bản tóm tắt

## Mục tiêu học tập

Một lời gọi phương thức có thể che giấu những điều quan trọng đối với phân tích tĩnh: giá trị trả về có thể bằng 0 hay không, tham số có được kiểm tra null, đối tượng có bị sửa trạng thái, ngoại lệ nào có thể thoát ra, dữ liệu không tin cậy có đi đến một thao tác nhạy cảm hay không. Nếu chỉ nhìn các câu lệnh ở **bên gọi** (*caller*), công cụ không nhất thiết trả lời được những câu hỏi này.

Trong phân tích **liên phương thức** (*interprocedural analysis*), hai cách tiếp cận phổ biến là:

- **Nội tuyến khi phân tích** (*analysis inlining*): đi vào thân phương thức được gọi (*callee*) tại điểm gọi và phân tích các đường đi bên trong nó theo ngữ cảnh hiện tại.
- **Sử dụng bản tóm tắt** (*function/method summary*): thay việc đi lại toàn bộ thân callee bằng một mô tả trừu tượng về đầu vào, đầu ra, ngoại lệ và tác động của phương thức.

Đây là nội dung của chương **Liên phương thức** trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài học liên hệ với CFG, luồng dữ liệu, diễn giải trừu tượng, symbolic execution, cảnh báo bảo mật và việc chạy công cụ Java trong IDE, build, CI.

Sau bài học, bạn có thể:

1. Phân biệt **nội tuyến phân tích** với **nội tuyến để tối ưu biên dịch/JIT**, cũng như với phân tích riêng từng phương thức.
2. Mô tả việc truyền trạng thái từ đối số của caller tới tham số callee rồi đưa thông tin trả về, ngoại lệ và side effect về caller.
3. Xây một **summary** gồm điều kiện đầu vào, quan hệ giá trị trả về, hiệu ứng trên đối tượng và kết thúc bất thường.
4. Chỉ ra khi nào summary thô làm mất ràng buộc ở **điểm gọi cụ thể**, dẫn tới false positive; và khi nào summary chính xác đủ để tránh nội tuyến.
5. Giải thích các đánh đổi về tốc độ, khả năng tái sử dụng, độ nhạy ngữ cảnh, đệ quy, lời gọi đa hình và thư viện.
6. Đọc một cảnh báo liên phương thức và xác định nên kiểm tra thân callee, bản tóm tắt hay giả định call graph.

## 1. Một lời gọi là ranh giới thông tin

Ví dụ ngắn:

```java
static int doubleOrZero(int value) {
    if (value < 0) {
        return 0;
    }
    return value * 2;
}

static int caller(int amount) {
    int result = doubleOrZero(amount);
    return 100 / result;
}
```

Ở `caller`, mẫu số không đến từ một literal hay phép gán tại chỗ mà đến từ kết quả `doubleOrZero(amount)`. Muốn đánh giá khả năng **chia cho 0**, analyzer phải hiểu điều gì đó về phương thức được gọi.

- Nếu `amount < 0`, `doubleOrZero` trả 0 và `caller` chia cho 0.
- Nếu `amount == 0`, phương thức cũng trả 0.
- Nếu `amount > 0`, phép nhân `int` có thể **tràn số**; không được tự động suy luận kết quả luôn dương chỉ vì `amount` dương. Trong ví dụ này, với số dương, phép nhân 2 không thể tạo đúng 0 trên miền `int`, nhưng có thể cho kết quả âm do overflow.

Điểm cần lưu ý không phải quy tắc cụ thể của nhân 2, mà là **hợp đồng và hành vi của callee ảnh hưởng trực tiếp tới tính an toàn ở caller**. Công cụ có thể mở thân hàm để tính lại tại điểm gọi, hoặc dùng thông tin đã được suy ra và lưu trước đó.

### Bảng thuật ngữ

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Caller** | Phương thức chứa lời gọi | `caller` |
| **Callee** | Phương thức được gọi | `doubleOrZero` |
| **Call site** | Vị trí lệnh gọi cụ thể | `doubleOrZero(amount)` |
| **Actual argument** | Đối số ở call site | `amount` |
| **Formal parameter** | Tham số khai báo trong callee | `value` |
| **Return value** | Giá trị callee chuyển về | `result` nhận kết quả |
| **Side effect** | Thay đổi quan sát được ngoài giá trị trả về | Ghi trường đối tượng, đóng stream |
| **Summary** | Mô tả trừu tượng để suy luận về một lời gọi | `value < 0 ⇒ return = 0` |

## 2. Nội tuyến phân tích là gì?

**Nội tuyến phân tích** nghĩa là tại một call site, analyzer đi theo luồng điều khiển vào thân callee như thể các thao tác của callee được nối vào quá trình phân tích caller. Trạng thái đầu vào được **ràng buộc với tham số callee**, và khi callee kết thúc, kết quả được đưa trở lại vị trí sau lời gọi.

Các bước khái niệm:

1. Gặp lời gọi ở caller và xác định callee có thể được gọi.
2. Ánh xạ **actual argument → formal parameter**, đồng thời chuyển trạng thái liên quan của receiver/heap.
3. Phân tích CFG hoặc các đường ký hiệu trong callee dưới những ràng buộc đầu vào đã biết.
4. Tách và xử lý các đường **return bình thường**, **throw ngoại lệ** và tác động lên đối tượng/trạng thái.
5. Ánh xạ kết quả trả về và heap sau lời gọi về caller.
6. Tiếp tục phân tích tại câu lệnh theo sau call site, hoặc tại cạnh ngoại lệ phù hợp.

```mermaid
flowchart LR
    A["Caller: x đã có ràng buộc"] --> C["Call site: helper(x)"]
    C --> P["Bind tham số callee với giá trị x"]
    P --> B{"Phân tích nhánh bên trong helper"}
    B --> R["Normal return + trạng thái heap"]
    B --> T["Throw / exceptional exit"]
    R --> N["Tiếp tục caller sau lời gọi"]
    T --> X["Cạnh ngoại lệ của caller"]
```

**Không nhầm với compiler inlining:** trình biên dịch hoặc JIT có thể thay lời gọi bằng code callee để tối ưu tốc độ chương trình khi chạy. *Analysis inlining* là quyết định của **công cụ phân tích** nhằm hiểu hành vi chương trình; không nhất thiết sửa mã nguồn, bytecode hay mã máy và không nhất thiết có tối ưu hóa runtime nào xảy ra.

Một analyzer phân tích bytecode vẫn có thể nội tuyến **về mặt suy luận** bằng cách đi vào CFG của method đích. Không bắt buộc phải sao chép nguyên văn dòng Java của callee vào caller.

## 3. Ví dụ trọng tâm: cùng một callee, hai call site khác nhau

Xét mã Java sau:

```java
public final class QuantityAnalysis {
    private QuantityAnalysis() {}

    static int clampNonNegative(int value) {
        if (value <= 0) {
            return 0;
        }
        return value;
    }

    static int guardedUnitCost(int requested) {
        if (requested <= 0) {
            return 0;
        }
        int quantity = clampNonNegative(requested);
        return 100 / quantity;
    }

    static int uncheckedUnitCost(int requested) {
        int quantity = clampNonNegative(requested);
        return 100 / quantity;
    }
}
```

Ở đây, `clampNonNegative` có hành vi đơn giản, không đụng heap, không gây side effect và không ném ngoại lệ theo đường bình thường của phép toán nguyên:

```text
nếu value <= 0:  return 0
nếu value > 0:   return value
```

Điều khác nhau nằm ở **ngữ cảnh của call site**:

| Caller | Ràng buộc ngay trước khi gọi | Kết quả callee | Phép chia |
| --- | --- | --- | --- |
| `guardedUnitCost` | `requested > 0` vì nhánh `requested <= 0` đã trả về | `quantity = requested > 0` | **Không chia cho 0** |
| `uncheckedUnitCost` | Không có guard loại `requested <= 0` | `quantity = 0` nếu `requested <= 0` | **Có thể chia cho 0** |

Ví dụ đầu vào:

```java
QuantityAnalysis.guardedUnitCost(5);    // 20
QuantityAnalysis.guardedUnitCost(0);    // 0, return sớm
QuantityAnalysis.guardedUnitCost(-3);   // 0, return sớm

QuantityAnalysis.uncheckedUnitCost(5);  // 20
QuantityAnalysis.uncheckedUnitCost(0);  // ArithmeticException
QuantityAnalysis.uncheckedUnitCost(-3); // ArithmeticException
```

### 3.1. Nội tuyến ở call site đã có guard

Giả sử đầu vào `requested = Q` là một ký hiệu kiểu `int`. Sau câu lệnh:

```java
if (requested <= 0) {
    return 0;
}
```

những đường còn tới được lời gọi đã có ràng buộc:

```text
PC_call = (Q > 0)
```

Khi nội tuyến `clampNonNegative(Q)`:

```text
Callee parameter: value = Q

Callee true branch:
    PC = (Q > 0) ∧ (Q <= 0)    -> UNSAT / bất khả thi

Callee false branch:
    PC = (Q > 0) ∧ (Q > 0)     -> khả thi
    return Q

Trở về caller:
    quantity = Q
    quantity > 0
```

Tại phép chia `100 / quantity`, analyzer đã biết mẫu số **khác 0**. Với mã cụ thể này, không có overflow hay phép biến đổi nào làm thay đổi `quantity`.

### 3.2. Nội tuyến ở call site không có guard

Đối với `uncheckedUnitCost(Q)`, điều kiện ban đầu không hạn chế dấu của `Q`:

```text
PC_call = true

Callee true branch:
    Q <= 0
    return 0

Callee false branch:
    Q > 0
    return Q
```

Sau khi trả về caller:

```text
Đường 1: Q <= 0, quantity = 0
Đường 2: Q > 0,  quantity = Q > 0
```

Đường 1 có thể đến phép chia với mẫu số 0. Một công cụ đủ khả năng có thể tạo phản ví dụ `Q = 0`, khớp với lần chạy Java thực tế.

### 3.3. Sơ đồ so sánh hai call site

```mermaid
flowchart TD
    G["guardedUnitCost(Q)"] --> GC{"Q <= 0?"}
    GC -- "true" --> GR["return 0"]
    GC -- "false: Q > 0" --> GCall["clampNonNegative(Q)"]
    GCall --> GResult["Nhánh <= 0 của callee bất khả thi: return Q"]
    GResult --> GSafe["100 / Q, Q > 0: không chia cho 0"]

    U["uncheckedUnitCost(Q)"] --> UCall["clampNonNegative(Q)"]
    UCall --> UQ{"Q <= 0?"}
    UQ -- "true" --> UZero["return 0: quantity = 0"]
    UQ -- "false" --> UPositive["return Q > 0"]
    UZero --> UError["100 / 0: ArithmeticException"]
    UPositive --> USafe["100 / Q: không chia cho 0"]
```

**Kết luận:** nội tuyến cho phép cùng một callee được phân tích theo **ràng buộc khác nhau tại từng nơi gọi**. Điều đó thường giúp giữ chính xác thông tin mà một bản tóm tắt quá đơn giản có thể làm mất.

## 4. Bản tóm tắt phương thức là gì?

Một **method summary** là biểu diễn trừu tượng cho phép suy ra tác dụng của một phương thức **mà không phải duyệt toàn bộ thân nó tại mỗi call site**.

Một summary có thể mô tả:

- **Điều kiện đầu vào:** ràng buộc trên tham số, receiver hoặc heap.
- **Giá trị trả về:** hằng số, khoảng số, quan hệ với tham số hoặc thuộc tính nullness/taint.
- **Ngoại lệ:** trường hợp nào có thể ném và loại ngoại lệ được mô hình hóa.
- **Hiệu ứng lên heap:** các trường/đối tượng có thể được đọc, ghi hoặc thay đổi trạng thái.
- **Hiệu ứng khác:** tài nguyên được đóng/mở, khóa, lời gọi sink hoặc tính chất bảo mật.

Không có một định dạng summary duy nhất cho mọi công cụ. Trong phân tích luồng dữ liệu, có thể hình dung một summary là **hàm chuyển trạng thái trừu tượng** được tái sử dụng:

```text
Summary_f : abstract input state -> abstract normal/exceptional outcomes
```

Trong phân tích ký hiệu, summary có thể là quan hệ giữa giá trị đầu vào và đầu ra; trong hệ thống rule-based, nó có thể gồm annotation/hợp đồng như “normal return không null”, “tham số thứ nhất truyền taint sang kết quả”, hoặc “method luôn ném nếu đầu vào không hợp lệ”.

### 4.1. Summary thô và summary có quan hệ

Với `clampNonNegative`, một summary **đúng nhưng thô** là:

```text
normal return: result >= 0
không sửa heap
```

Summary này đủ để loại các giá trị âm ở kết quả, nhưng **không loại được 0**. Nếu dùng nguyên xi ở `guardedUnitCost`, analyzer biết `requested > 0` nhưng chỉ biết `quantity >= 0`, nên vẫn có thể cảnh báo chia cho 0 tại `100 / quantity`.

Một summary **chính xác hơn và giữ quan hệ với đối số**:

```text
if value <= 0, result = 0
if value > 0,  result = value
không sửa heap
```

Khi áp dụng summary có quan hệ tại call site `requested > 0`, chỉ nhánh thứ hai khả thi và `result = requested > 0`. Analyzer chứng minh mẫu số không bằng 0 **mà không cần mở thân callee**.

| Dạng summary | Điều suy ra khi `requested > 0` | Có chứng minh phép chia an toàn? |
| --- | --- | --- |
| Chỉ biết kiểu trả về `int` | Kết quả có thể là bất kỳ `int` nào | Không |
| `return >= 0` | Kết quả trong miền không âm, vẫn có thể là 0 | Chưa |
| Quan hệ có điều kiện với tham số | `return = requested > 0` | **Có**, trong ví dụ |

**Bài học quan trọng:** dùng summary không đồng nghĩa với kém chính xác. Một summary giữ được những quan hệ cần thiết có thể đạt cùng kết luận như nội tuyến. Điểm quyết định là **nội dung summary, miền trừu tượng và cách áp dụng ở call site**.

### 4.2. Summary của một phương thức có ngoại lệ

Xét:

```java
static int requirePositive(int amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }
    return amount;
}

static int costPerUnit(int total, int amount) {
    int divisor = requirePositive(amount);
    return total / divisor;
}
```

Tóm tắt minh họa:

```text
Input: amount = A

Normal outcome:
    A > 0
    return = A

Exceptional outcome:
    A <= 0
    throw IllegalArgumentException

Heap effect:
    không ghi/đổi trạng thái đối tượng
```

Ở `costPerUnit`, chỉ **đường normal return** tiếp tục tới phép chia. Đường `amount <= 0` đã kết thúc bất thường, nên không thể đưa `divisor = 0` vào một đường bình thường rồi báo sai. Nếu tool chỉ giữ “`requirePositive` trả về `int`” hoặc gộp bất cẩn normal và exceptional outcome, nó có thể mất bảo đảm này.

## 5. Truyền thông tin qua summary tại điểm gọi

Việc áp dụng summary không chỉ là “đọc một chuỗi chú thích”. Cần ghép **ngữ cảnh caller** với điều kiện đầu vào của summary:

```text
Caller call site:
    quantity = clampNonNegative(requested)
    Caller PC: requested > 0

Bind:
    summary.value := caller.requested

Chọn nhánh của summary:
    (requested > 0) ∧ (value <= 0)  -> bất khả thi
    (requested > 0) ∧ (value > 0)   -> khả thi

Postcondition:
    quantity = requested > 0
```

Khi method có trạng thái đối tượng, summary còn phải ghép **receiver**, các vị trí heap, quan hệ alias và cập nhật field. Tại lời gọi đa hình, cũng phải xét các **đích gọi khả thi** chứ không chỉ một implementation mong muốn.

### 5.1. Summary không được chỉ lưu giá trị trả về

Ví dụ về tác động lên heap:

```java
public final class ConfigExample {
    static final class Config {
        int divisor;
    }

    static void fixZero(Config config) {
        if (config == null) {
            throw new IllegalArgumentException("config");
        }
        if (config.divisor == 0) {
            config.divisor = 1;
        }
    }

    static int calculate(Config config) {
        fixZero(config);
        return 100 / config.divisor;
    }
}
```

Một summary **chỉ nói `fixZero` trả về `void`** không cho caller biết gì về trạng thái `config`. Summary hữu ích cần mô hình hóa:

```text
Nếu config == null:
    exceptional exit: IllegalArgumentException

Nếu normal exit:
    config != null
    config.divisor != 0
    nếu divisor ban đầu == 0, field được đặt thành 1
    nếu divisor ban đầu != 0, field giữ nguyên
```

Với chương trình đơn luồng, không có sự can thiệp ngoài mô hình giữa lời gọi và phép chia, thông tin `config.divisor != 0` đủ để loại nguy cơ chia cho 0. **Nếu đối tượng bị chia sẻ và một luồng khác có thể sửa `divisor` đồng thời**, giả định này có thể không còn đúng. Summary phải được hiểu trong phạm vi ngữ nghĩa và mô hình concurrency mà công cụ hỗ trợ.

Trong Java, tham chiếu đối tượng được truyền **bằng giá trị**, nhưng caller và callee vẫn có thể cùng trỏ đến một đối tượng. Thay đổi `config.divisor` trong callee có thể quan sát tại caller; đó là lý do không thể bỏ qua heap effect.

### 5.2. Summary luồng dữ liệu bảo mật

Trong phân tích *taint*, một phương thức chỉ chuyển hoặc ghép đầu vào không đáng tin cậy có thể có summary:

```text
String decorate(String input):
    taint(return) phụ thuộc taint(input)
    không được xem là sanitizer
```

Ví dụ:

```java
static String buildSql(String owner) {
    return "SELECT id FROM accounts WHERE owner = '" + owner + "'";
}

static void queryAccount(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = buildSql(userInput);
    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet results = statement.executeQuery(sql)) {
        while (results.next()) {
            System.out.println(results.getLong("id"));
        }
    }
}
```

Nếu `userInput` đến từ nguồn HTTP không tin cậy, analyzer có thể theo summary **taint truyền từ `owner` đến chuỗi trả về**, rồi đi tới sink `executeQuery`. Việc taint chảy qua hai phương thức cho thấy tầm quan trọng của phân tích liên phương thức. Đây là **đường nguy cơ SQL injection**, không phải khẳng định hệ thống đã bị tấn công. Trong ứng dụng thực, nên dùng truy vấn tham số hóa (`PreparedStatement`) thay vì ghép giá trị đầu vào trực tiếp vào cú pháp SQL.

Một summary sai kiểu “hàm này làm sạch đầu vào” có thể gây **false negative**, còn một summary thô “mọi kết quả từ helper đều nhiễm dữ liệu” có thể tăng **false positive**. Cần biết nguồn, đích, sanitizer và API đang được mô hình hóa thế nào.

## 6. So sánh nội tuyến và summary: khi nào nên dùng?

| Khía cạnh | Nội tuyến phân tích | Sử dụng summary |
| --- | --- | --- |
| Cách làm | Đi vào và phân tích CFG/thân callee tại call site | Áp dụng mô tả đã tính sẵn hoặc đã khai báo |
| Ngữ cảnh caller | Thường tận dụng ràng buộc call site trực tiếp | Phụ thuộc summary có giữ quan hệ/độ nhạy ngữ cảnh hay không |
| Tái sử dụng kết quả | Có thể phải phân tích callee nhiều lần nếu không có cache | Một summary có thể dùng tại nhiều call site |
| Chi phí khi callee lớn và gọi nhiều lần | Có thể tăng đáng kể | Thường tiết kiệm hơn nếu summary gọn |
| Độ chính xác | Có thể tốt ở call site, nhưng vẫn phụ thuộc miền và bound | Có thể rất tốt với summary đủ biểu đạt; có thể thô nếu quá nhiều thông tin bị gộp |
| Thư viện không có thân hàm | Khó hoặc không thể nội tuyến trực tiếp | Có thể dùng hợp đồng, stub, model thư viện |
| Đệ quy | Dễ gặp mở rộng vô hạn nếu không giới hạn | Có thể tính summary lặp tới điểm bất động hoặc dùng kỹ thuật khác |
| Cập nhật mã | Phải phân tích lại các chỗ bị ảnh hưởng | Cần tính lại/vô hiệu hóa summary phụ thuộc và cache liên quan |
| Debug cảnh báo | Dễ nhìn thấy đường đi trong thân callee nếu trace được xuất | Cần biết ý nghĩa, giả định và nguồn gốc summary |

**Không có lựa chọn luôn thắng trong mọi bài toán.** Trong các công cụ thực tế, hai kỹ thuật thường được **kết hợp**: inline một helper ngắn tại call site, còn với thư viện lớn, phương thức phổ biến hoặc SCC đệ quy thì dùng summary. Cũng có thể tạo summary từ một lần phân tích nội tuyến rồi tái sử dụng.

### 6.1. Ví dụ lợi ích tái sử dụng

Giả sử `validate` chứa 30 nhánh và được gọi từ 500 nơi. Nếu analyzer mở toàn bộ các nhánh của `validate` tại từng call site, số đường/trạng thái cần xử lý có thể rất lớn. Nếu một summary đủ chính xác cho rule cần kiểm tra, công cụ có thể tính summary một lần (hoặc theo một số ngữ cảnh có giới hạn), rồi áp dụng ở các nơi gọi.

Tuy nhiên, nếu kết quả `validate` phụ thuộc mạnh vào điều kiện của caller, summary duy nhất quá thô có thể làm mất thông tin. Khi đó một chiến lược tốt hơn có thể là **summary tham số hóa** hoặc **summary theo ngữ cảnh**.

### 6.2. Một summary có thể độc lập ngữ cảnh hoặc nhạy ngữ cảnh

- **Summary không nhạy ngữ cảnh:** gộp hành vi của callee cho nhiều caller, thường gọn nhưng dễ chứa trạng thái không xảy ra ở một call site cụ thể.
- **Summary tham số hóa:** nêu quan hệ tổng quát giữa đầu vào và đầu ra, như `value > 0 ⇒ result = value`, để tự chuyên biệt hóa khi áp dụng.
- **Summary nhạy ngữ cảnh:** tính/lưu summary khác nhau theo call string, kiểu receiver, giá trị trừu tượng của đối số hoặc một số đặc trưng khác.

Tương tự, **nội tuyến không tự động bảo đảm path-sensitive**. Một analyzer có thể mở thân callee rồi join các nhánh quá sớm; khi đó nó vẫn mất quan hệ quan trọng. Độ nhạy đường đi, độ nhạy ngữ cảnh và độ chính xác miền số học là các trục riêng.

## 7. Call graph và lời gọi đa hình ảnh hưởng đến cả hai chiến lược

Để inline hoặc dùng summary, analyzer trước hết phải biết **callee khả dĩ**. Với lời gọi `static`/`private` và trường hợp không bị dispatch động, đích thường rõ ràng. Với interface hoặc override, một call site có thể có nhiều implementation:

```java
interface Normalizer {
    int normalize(int value);
}

final class StrictNormalizer implements Normalizer {
    public int normalize(int value) {
        return value <= 0 ? 1 : value;
    }
}

final class PermissiveNormalizer implements Normalizer {
    public int normalize(int value) {
        return value <= 0 ? 0 : value;
    }
}

final class NormalizerUsage {
    static int compute(Normalizer normalizer, int requested) {
        int count = normalizer.normalize(requested);
        return 100 / count;
    }
}
```

Nếu `normalizer` có thể là `PermissiveNormalizer`, đầu vào `requested = 0` có thể dẫn tới chia cho 0. Nếu chỉ có `StrictNormalizer` và receiver chắc chắn không null, phép chia không có nguy cơ mẫu số 0 theo mã đang xét.

Một analyzer liên phương thức cần:

1. Xác định các **đích gọi khả thi** theo call graph.
2. Inline từng đích, hoặc áp dụng summary của từng đích.
3. Hợp nhất kết quả phù hợp với khả năng receiver và ràng buộc ở caller.

Nếu call graph **thiếu** một đích thực, công cụ có nguy cơ **bỏ sót lỗi**. Nếu nó **bao gồm thừa** implementation không bao giờ được tạo/truyền vào, một số cảnh báo có thể là false positive. Reflection, dynamic proxy, dependency injection và class loading động khiến bài toán xác định đích khó hơn; summary không tự giải quyết vấn đề call graph.

## 8. Vòng gọi đệ quy, giới hạn độ sâu và điểm bất động

Hai phương thức có thể gọi nhau, hoặc một phương thức có thể gọi lại chính nó:

```java
static int countdown(int n) {
    if (n <= 0) {
        return 0;
    }
    return 1 + countdown(n - 1);
}
```

**Không thể mở vô hạn** thân `countdown` cho mọi giá trị `n`. Công cụ có thể:

- Giới hạn độ sâu nội tuyến hoặc số lần mở đệ quy, sau đó dùng giá trị trừu tượng bảo thủ.
- Tính summary theo **thành phần liên thông mạnh** (*strongly connected component*, SCC) của call graph, lặp đến **điểm bất động** (*fixed point*).
- Dùng widening hoặc kỹ thuật hội tụ khác với các miền có chuỗi tăng không hữu hạn.
- Suy ra bất biến/quan hệ bằng phân tích trừu tượng hoặc symbolic reasoning có bound.

Chú ý: mã Java minh họa có thể gây `StackOverflowError` khi `n` dương rất lớn do độ sâu đệ quy, và các phép tính `int` có thể có ngữ nghĩa overflow. Một summary chỉ nói “trả số đếm” mà bỏ qua giới hạn stack, ngoại lệ hay các đường bất thường sẽ **không đủ** nếu rule đang kiểm tra đúng những nguy cơ đó.

Vì vậy, cần diễn giải summary trong **phạm vi thuộc tính đang được kiểm tra** và giới hạn phân tích; không có summary đơn giản nào mặc nhiên mô tả mọi khía cạnh của JVM.

## 9. Tính đúng đắn và giới hạn của summary

Một summary **sound** đối với quy tắc nhất định phải bao phủ các kết quả thực của callee trong mô hình được xét. Khi không biết chính xác một hành vi, analyzer có thể buộc phải giữ thêm khả năng.

Ví dụ:

```text
Summary chính xác theo quan hệ:
    x <= 0 -> result = 0
    x > 0  -> result = x

Summary thô nhưng không bỏ sót giá trị:
    result >= 0

Summary sai và có thể bỏ sót lỗi:
    result > 0    // Không đúng khi x <= 0
```

Trong `uncheckedUnitCost`, summary cuối cùng có thể khiến analyzer **không cảnh báo** nguy cơ chia cho 0 dù `requested=0` là phản ví dụ thật. Đây không còn là chuyện “xấp xỉ bảo thủ gây false positive”, mà là **mô hình không đúng gây false negative**.

Trong `guardedUnitCost`, summary thô `result >= 0` vẫn bao phủ đúng các khả năng, nhưng có thể làm công cụ không chứng minh được mẫu số khác 0. Như vậy:

| Loại thông tin | Ở `guardedUnitCost` | Ở `uncheckedUnitCost` |
| --- | --- | --- |
| Inline đủ chính xác | Chứng minh an toàn | Phát hiện nguy cơ thật |
| Summary quan hệ đúng | Chứng minh an toàn | Phát hiện nguy cơ thật |
| Summary thô `return >= 0` | Có thể cảnh báo giả | Vẫn có thể cảnh báo nguy cơ |
| Summary sai `return > 0` | Có thể không cảnh báo, nhưng không hợp lệ cho mọi caller | **Có thể bỏ sót lỗi thật** |

Không được kết luận mọi tool cụ thể luôn đưa ra đúng bảng trên: một công cụ có thể dùng nhiều miền/rule/heuristic khác nhau. Bảng chỉ minh họa nguyên nhân kỹ thuật của việc **giữ hoặc mất thông tin**.

### 9.1. Chất lượng summary phụ thuộc version và môi trường

Một summary tính từ phiên bản callee cũ không còn đáng tin khi code, dependency, annotation hoặc hành vi framework đã thay đổi. Trong hệ thống có cache/phân tích gia tăng (*incremental analysis*), cần có cơ chế **vô hiệu hóa summary** theo dependency và ngữ cảnh.

Tương tự, nếu analyzer chỉ thấy một phần classpath hoặc không nạp được bytecode thư viện, nó có thể phải dùng mô hình thay thế. Khi điều tra warning, hãy ghi chính xác class/JAR/revision và các cấu hình khiến summary được tạo hoặc lựa chọn.

## 10. Từ cảnh báo tới bằng chứng: đọc trace liên phương thức

Giả sử tại `guardedUnitCost` có cảnh báo:

```text
Rule: Possible division by zero
Caller: guardedUnitCost(int)
Call: clampNonNegative(requested)
Sink: 100 / quantity
Possible quantity: [0, Integer.MAX_VALUE]
```

Đây là **mẫu báo cáo giả định**, không phải định dạng cố định của một analyzer. Hãy điều tra:

1. **Caller biết gì trước call site?** Nhánh `requested <= 0` đã `return`, nên đường còn lại có `requested > 0`.
2. **Callee làm gì khi đầu vào dương?** `clampNonNegative` trả đúng đối số, không trả 0.
3. **Summary hiện tại có giữ quan hệ không?** Khoảng `[0, Integer.MAX_VALUE]` chỉ nói không âm, chưa đủ loại 0.
4. **Đường lỗi có tái hiện được không?** Muốn `quantity=0` cần `requested<=0` ở callee; nhưng caller loại điều kiện đó trước khi gọi.
5. **Đánh giá:** với mã không có side effect đang xét, đường chia cho 0 trong `guardedUnitCost` bất khả thi. Cảnh báo dựa chỉ trên summary quá thô có thể là **false positive**.

Nếu cảnh báo tương tự xuất hiện ở `uncheckedUnitCost`:

```text
requested = 0
clampNonNegative(0) = 0
100 / 0 -> ArithmeticException
```

Đây là **true positive** khi rule mô tả đúng khả năng chia cho 0. Không nên suppress cả hai chỉ vì callee giống nhau.

### 10.1. Những nguyên nhân phổ biến cần kiểm tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm chứng |
| --- | --- | --- |
| Báo chia cho 0 ở caller đã có guard | Summary chỉ giữ khoảng không âm, mất quan hệ `return = input` với đầu vào dương | Xem guard ở caller, thân callee, postcondition và giới hạn phân tích |
| Không thấy lỗi tại caller thiếu guard | Summary sai khẳng định kết quả luôn dương hoặc không vào đúng callee | Dựng `requested=0`, kiểm tra call graph/model |
| Báo null sau helper kiểm tra null | Chỉ lưu kiểu trả về hoặc bỏ đường throw | Xem normal/exceptional outcome và nullness contract |
| Cảnh báo sau helper trả `void` | Không mô hình hóa side effect lên field/heap | Kiểm tra receiver, alias và summary heap |
| Cảnh báo chỉ xảy ra với interface | Call graph có nhiều implementation | Liệt kê các target thực sự khả thi tại call site |
| Warning đổi khi thay dependency/JDK | Summary, bytecode hoặc source không cùng phiên bản | Kiểm tra artifact, classpath, cache và cấu hình CI |

## 11. Tích hợp chiến lược vào IDE, build và CI

Một số công cụ phân tích Java làm việc trên **source/AST trong lúc biên dịch**, một số làm việc trên **bytecode**, và một số xây biểu diễn trung gian cùng mô hình luồng dữ liệu liên phương thức. Không thể suy ra một công cụ “luôn inline” hoặc “luôn dùng summary” chỉ từ việc nó quét source hay bytecode.

Quy trình thường hợp lý:

- **Trong IDE:** ưu tiên kết quả đủ nhanh; rule đơn giản có thể chỉ phân tích nội bộ, còn những rule khác sử dụng summary/cached data hoặc mở một số callee nhỏ.
- **Trong build/pull request:** dùng classpath đầy đủ và chạy kiểm tra có cấu hình nhất quán; ưu tiên cảnh báo mới, đồng thời lưu đường dữ liệu/đường gọi khi công cụ hỗ trợ.
- **Trong CI chuyên sâu:** có thể tăng ngân sách phân tích liên phương thức, độ sâu khám phá, độ nhạy ngữ cảnh hoặc mô hình thư viện tùy công cụ/rule.
- **Khi làm security review:** xem nguồn dữ liệu không tin cậy (*source*), các helper trung gian, sanitizer và sink; kiểm tra xem summary nào đã truyền hoặc cắt đứt đường taint.

Khi lưu báo cáo, những dữ kiện hữu ích bao gồm **rule ID, caller/callee, call site, điều kiện đầu vào, đường normal/exceptional, side effect, classpath/artifact version và lý do suppress nếu có**. Nhờ đó, nhóm có thể tái hiện hoặc đánh giá lại khi code hay summary thay đổi.

### Kiểm thử bổ sung cho hai caller

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class QuantityAnalysisTest {
    @Test
    void guardedCallerNeverDividesByZero() {
        assertEquals(0, QuantityAnalysis.guardedUnitCost(0));
        assertEquals(0, QuantityAnalysis.guardedUnitCost(-3));
        assertEquals(20, QuantityAnalysis.guardedUnitCost(5));
    }

    @Test
    void uncheckedCallerCanDivideByZero() {
        assertThrows(ArithmeticException.class,
                () -> QuantityAnalysis.uncheckedUnitCost(0));
        assertThrows(ArithmeticException.class,
                () -> QuantityAnalysis.uncheckedUnitCost(-3));
    }
}
```

Các test trên minh họa những trường hợp cụ thể. Đối với `guardedUnitCost`, việc không chia cho 0 với **mọi `int requested`** được chứng minh bằng guard và thân callee, không phải chỉ dựa vào ba ca test. Không chạy test trong bước soạn bài này; ví dụ cung cấp để người học tự kiểm chứng trong dự án có JUnit 5.

## 12. Checklist chọn nội tuyến hay summary khi điều tra

| Câu hỏi | Nếu câu trả lời là “có” | Hướng xử lý |
| --- | --- | --- |
| Callee nhỏ, có thân và chỉ vài nhánh? | Có thể phân tích trực tiếp ít tốn kém | Thử nội tuyến/call trace chi tiết |
| Callee được gọi ở rất nhiều nơi? | Phân tích lại có thể đắt | Ưu tiên summary tái sử dụng |
| Caller có guard đặc biệt? | Kết quả phụ thuộc ngữ cảnh | Dùng summary quan hệ, context sensitivity hoặc inline |
| Có ngoại lệ hoặc field mutation? | Return value chưa đủ | Đòi hỏi summary normal/exceptional và heap |
| Callee là method ảo/interface? | Có thể có nhiều target | Kiểm tra call graph và summary từng target |
| Có đệ quy, vòng gọi hoặc thư viện lớn? | Nội tuyến sâu có thể nổ chi phí | Xem fixed point, bound và library summary |
| Có cảnh báo giả gần call site? | Có thể do mất quan hệ | Truy ngược guard, thử phản ví dụ và xem summary |
| Không có cảnh báo dù test tái hiện lỗi? | Có thể do summary sai hoặc đường gọi bị bỏ | Kiểm tra soundness/mô hình/giới hạn |

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Nội tuyến phân tích khác gì compiler/JIT inlining?

**Trả lời:** Nội tuyến phân tích là mở thân callee trong quá trình suy luận tại call site, không cần thay đổi chương trình chạy. Compiler/JIT inlining là một kỹ thuật tối ưu thi hành mã.

**Câu 2.** Vì sao `guardedUnitCost` không chia cho 0 với mọi tham số `int`?

**Trả lời:** Với `requested <= 0`, caller trả 0 trước lời gọi; với `requested > 0`, callee trả chính giá trị dương đó, làm mẫu số khác 0.

**Câu 3.** Một summary `return >= 0` của `clampNonNegative` có sai không? Vì sao có thể vẫn báo giả?

**Trả lời:** Summary này đúng nhưng **quá thô**: nó cho phép 0 ở call site mà caller đã loại đầu vào không dương. Nó không giữ quan hệ giữa đầu vào dương và giá trị trả về.

**Câu 4.** Tóm tắt hữu ích của `requirePositive` cần giữ hai kết quả nào?

**Trả lời:** Normal return khi `amount > 0` với `result = amount`; exceptional exit khi `amount <= 0` với `IllegalArgumentException`. Không được coi ngoại lệ như một normal return bằng 0.

**Câu 5.** Vì sao summary của phương thức `void fixZero(Config config)` vẫn quan trọng?

**Trả lời:** Vì callee có thể thay đổi `config.divisor` trên heap. Caller sau lời gọi đọc trạng thái đối tượng, không chỉ giá trị trả về.

**Câu 6.** Nếu một interface có hai implementation và một implementation có thể trả 0, analyzer nên làm gì?

**Trả lời:** Xác định các implementation khả thi theo call graph/ngữ cảnh. Nếu implementation trả 0 có thể được gọi, phải giữ khả năng chia cho 0; nếu không khả thi, một phân tích đủ chính xác có thể loại nó.

**Câu 7.** Nội tuyến sâu cho mọi lời gọi đệ quy có khả thi không?

**Trả lời:** Không trong trường hợp tổng quát: đệ quy có thể không có số lần mở hữu hạn. Cần bound, điểm bất động, summary đệ quy hoặc kỹ thuật xấp xỉ khác.

**Câu 8.** Khi cảnh báo chia cho 0 được gắn ở caller, cần kiểm tra những thông tin nào ngoài dòng `return`?

**Trả lời:** Điều kiện ở caller trước call site, actual/formal argument, đường return/throw của callee, quan hệ trong summary, khả năng alias/heap, đích gọi và giới hạn của rule/analyzer.

## Ghi nhớ

- **Nội tuyến phân tích** truyền ngữ cảnh caller vào callee và quay lại với return, ngoại lệ, side effect; nó khác với tối ưu compiler/JIT.
- **Summary** cho phép tái sử dụng hiểu biết về callee tại nhiều call site, nhưng cần đủ chính xác về quan hệ đầu vào–đầu ra và tác động trạng thái.
- **Summary thô có thể gây false positive**, còn summary sai hoặc call graph thiếu đích có thể gây false negative.
- **Không có chiến lược tốt nhất tuyệt đối**: lựa chọn và kết hợp nội tuyến/summary tùy quy tắc, độ nhạy, độ phức tạp code, thư viện và giới hạn tài nguyên.
- Khi đọc cảnh báo Java trong **IDE, build hoặc CI**, hãy đối chiếu **caller guard → callee/summary → normal/exceptional result → sink** và luôn kiểm tra một đường lỗi khả thi trước khi sửa hoặc suppress.
