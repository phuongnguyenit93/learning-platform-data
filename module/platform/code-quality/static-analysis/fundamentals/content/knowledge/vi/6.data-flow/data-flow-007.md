# Kiểm tra khởi tạo biến và khác biệt với quy tắc trình biên dịch Java

> **Bối cảnh:** Bài thuộc chương **Luồng dữ liệu** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun tìm hiểu cách phân tích tĩnh mã nguồn và bytecode Java: suy luận luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng; phát hiện lỗi và nguy cơ bảo mật; đánh giá cảnh báo, false positive; tích hợp công cụ vào IDE, build và CI. Bài này làm rõ hai câu hỏi dễ bị nhầm: **“Java có cho phép đọc biến ở vị trí này không?”** và **“Giá trị của biến đã được khởi tạo đúng ý nghĩa nghiệp vụ, an toàn để sử dụng chưa?”**

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích quy tắc **definite assignment (DA)** của trình biên dịch Java và những trường hợp **definite unassignment (DU)** liên quan đến biến `final`.
2. Phân biệt biến cục bộ, tham số, field và phần tử mảng khi xét trạng thái khởi tạo.
3. Theo dõi trạng thái “đã chắc chắn được gán” qua nhánh `if/else`, đường `return/throw`, vòng lặp, biểu thức ngắn mạch và `try/catch/finally`.
4. Mô tả một phép phân tích luồng dữ liệu dạng **must-analysis** trên CFG, gồm tập `IN`, `OUT`, phép hợp nhất bằng giao và xử lý vòng lặp.
5. Nhận ra điều gì được **`javac` bảo đảm tại thời điểm biên dịch**, điều gì đòi hỏi công cụ phân tích tĩnh bổ sung và điều gì chỉ kiểm chứng được bằng kiểm thử hoặc điều kiện môi trường.
6. Đọc cảnh báo khởi tạo, nullability hoặc giá trị mặc định, xác minh đường đi thật và tránh gán nhãn false positive sai.

## 1. “Khởi tạo biến” có thể mang ba ý nghĩa khác nhau

Khi đọc cảnh báo `variable might not have been initialized`, người mới học thường nghĩ biến luôn chứa “rác” nếu chưa gán. Trong Java, điều đó **không đúng cho mọi nhóm biến**. Ngoài ra, “đã có giá trị theo JVM” chưa đủ để kết luận giá trị phù hợp nghiệp vụ.

Hãy tách ba lớp ý nghĩa:

| Lớp kiểm tra | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Hợp lệ theo ngôn ngữ** | Java có chứng minh được biến cục bộ đã được gán trên mọi đường tới chỗ đọc không? | Đọc biến `int total` được khai báo nhưng chỉ gán ở một nhánh |
| **Có giá trị theo JVM** | Đối tượng/field hoặc phần tử mảng có giá trị mặc định nào trước khi gán tường minh? | Field `int count` mặc định `0`; field `String name` mặc định `null` |
| **Đúng hợp đồng nghiệp vụ** | Giá trị hiện tại đã thực sự hợp lệ, khác `null`, trong miền cho phép và không phải giá trị mặc định mang nghĩa sai chưa? | `name.length()` khi `name` vẫn là `null`; dùng `count == 0` như thể đã tải dữ liệu |

Trình biên dịch Java áp dụng các quy tắc kiểu và **definite assignment** để từ chối một số mã không hợp lệ. Công cụ phân tích tĩnh nâng cao có thể tiếp tục hỏi liệu một giá trị đã được **thiết lập đúng trạng thái mong đợi** hay chưa, dù mã đã biên dịch thành công.

Trong các ví dụ dưới đây, những phương thức `static` được trình bày riêng lẻ được hiểu là thành viên của một lớp Java; các dòng có chú thích “lỗi biên dịch” được giữ làm phản ví dụ và không nên bỏ chú thích khi chạy.

Điểm then chốt: **DA không đồng nghĩa với null-safety hoặc business-validity**. Một biến tham chiếu đã chắc chắn được gán vẫn có thể chứa `null`; một field được JVM gán `0` vẫn có thể chưa được cấu hình.

## 2. Definite assignment: quy tắc của trình biên dịch

**Definite assignment (DA)** là phép phân tích do quy tắc ngôn ngữ Java quy định. Trước khi đọc giá trị của một **biến cục bộ** tại một vị trí, trình biên dịch phải xác định rằng biến đó **chắc chắn đã được gán** trên mọi đường điều khiển thích hợp dẫn đến vị trí đọc.

Nếu không đáp ứng, Java từ chối mã tại **thời điểm biên dịch**. Đây không phải cảnh báo tùy chọn của IDE hoặc của plugin.

### 2.1. Gán trên một nhánh là chưa đủ

```java
static int shippingFee(boolean express) {
    int fee;

    if (express) {
        fee = 50;
    }

    return fee; // Lỗi biên dịch: variable fee might not have been initialized
}
```

Khi `express == false`, nhánh `if` bị bỏ qua. Có đường đi tới `return fee` mà biến chưa được gán. Vì vậy, trình biên dịch không chấp nhận.

Hai cách sửa với ý nghĩa khác nhau:

```java
static int shippingFee(boolean express) {
    int fee = 0; // Quy ước: không express thì phí bằng 0
    if (express) {
        fee = 50;
    }
    return fee;
}
```

Hoặc:

```java
static int shippingFee(boolean express) {
    int fee;
    if (express) {
        fee = 50;
    } else {
        fee = 0;
    }
    return fee;
}
```

Cả hai hợp lệ theo Java. Tuy nhiên, gán `0` mặc định chỉ là giải pháp nghiệp vụ nếu `0` thực sự là phí giao hàng đúng cho trường hợp không express.

### 2.2. Hai nhánh cùng gán thì hợp lệ

```java
static String formatStatus(boolean enabled) {
    String label;
    if (enabled) {
        label = "ACTIVE";
    } else {
        label = "INACTIVE";
    }
    return label; // Đã được gán trên mọi đường tới đây
}
```

Tại điểm hợp nhất sau `if/else`, cả nhánh đúng và sai đều mang thông tin “`label` đã được gán”. Trình biên dịch có thể khẳng định DA.

Một cách viết tương đương dùng biểu thức điều kiện:

```java
static String formatStatus(boolean enabled) {
    String label = enabled ? "ACTIVE" : "INACTIVE";
    return label;
}
```

Không có yêu cầu viết theo cách ngắn nhất; điều cần bảo đảm là **mọi đường thực sự đi tới chỗ đọc đều đã gán**.

### 2.3. Đường `return` và `throw` không cần đi tới điểm hợp nhất

```java
static int requirePositive(int value) {
    int result;

    if (value <= 0) {
        throw new IllegalArgumentException("Must be positive");
    } else {
        result = value;
    }

    return result; // Hợp lệ: đường chưa gán đã kết thúc đột ngột
}
```

Nhánh `value <= 0` ném ngoại lệ và **không đi đến `return result`**. Chỉ đường còn lại tới được điểm đọc, và `result` được gán trên đường đó. Điều tương tự đúng với một nhánh `return` sớm.

**Không nên gộp vô điều kiện mọi nhánh vào một điểm join**. Phép phân tích phải hiểu nhánh nào thực sự tới được nút đó.

## 3. Biến cục bộ, tham số, field và phần tử mảng

Quy tắc Java **khác nhau theo loại biến**:

| Loại biến | Giá trị ban đầu | Có thể đọc khi chưa gán tường minh? |
| --- | --- | --- |
| **Biến cục bộ trong phương thức/khối** | Không có giá trị mặc định được phép sử dụng | Không; phải thỏa DA |
| **Tham số phương thức/constructor** | Được truyền giá trị khi gọi | Có; tham số được xem đã gán tại điểm bắt đầu thân |
| **Field instance** | JVM gán giá trị mặc định khi tạo đối tượng | Có với field thông thường; vẫn có nguy cơ dùng giá trị mặc định sai |
| **Field `static`** | Giá trị mặc định khi lớp được chuẩn bị/khởi tạo | Có với field thông thường; cần xét thời điểm khởi tạo và hợp đồng |
| **Phần tử mảng** | Được gán giá trị mặc định khi tạo mảng | Có; cần kiểm tra chỉ số, giá trị phần tử và nullability |
| **Blank `final` field/local** | Bị ràng buộc bởi quy tắc gán đặc biệt | Cần thỏa DA trước khi đọc và DU tại nơi gán theo các điều kiện của Java |

Ví dụ phân biệt:

```java
final class Counters {
    int amount;       // Mặc định 0
    String label;     // Mặc định null

    void show() {
        System.out.println(amount); // Hợp lệ, in 0 nếu chưa gán khác
        // System.out.println(label.length()); // Biên dịch được, có thể NPE
    }
}

static void readArray() {
    int[] numbers = new int[2];
    String[] names = new String[2];

    System.out.println(numbers[0]); // 0
    System.out.println(names[0]);   // null
}
```

Trong khi đó:

```java
static void readLocal() {
    int count;
    // System.out.println(count); // Lỗi biên dịch do chưa definite assigned
}
```

Việc một field nguyên thủy mặc định `0` không chứng minh “đã tải cấu hình”. Một analyzer có thể kiểm tra thêm bất biến như “phải gọi `configure()` trước `start()`”, nếu công cụ có đủ mô hình và quy tắc cho API đó.

### 3.1. Gán `null` vẫn là đã gán

```java
static int unsafeLength() {
    String message = null;      // Đã được gán!
    return message.length();    // Có thể ném NullPointerException
}
```

Về DA, `message` hoàn toàn hợp lệ để **đọc**: nó có giá trị `null` được gán rõ ràng. Lỗi nằm ở **điều kiện sử dụng đối tượng**, không ở trạng thái definite assignment.

Do vậy, nếu IDE hiển thị cảnh báo `Possible null pointer dereference`, đừng hiểu thành lỗi “variable might not have been initialized”. Hai bộ quy tắc trả lời hai câu hỏi khác nhau.

### 3.2. `final` không có nghĩa “khác null”

```java
static String describe(final String value) {
    return value.toUpperCase();
}
```

Tham số `value` là `final`, nghĩa là mã trong thân phương thức không thể gán lại tham số, nhưng caller vẫn có thể truyền `null`. `final` ràng buộc **phép gán lại**, không chứng minh **giá trị hợp lệ**.

Đối với blank `final` field, constructor hoặc initializer có trách nhiệm đáp ứng quy tắc gán trước khi quá trình khởi tạo phù hợp hoàn tất:

```java
final class Ticket {
    private final int priority;

    Ticket(boolean urgent) {
        if (urgent) {
            priority = 10;
        } else {
            priority = 1;
        }
    }

    int priority() {
        return priority;
    }
}
```

Nếu bỏ nhánh `else` mà không gán `priority` theo đường khác, trình biên dịch từ chối vì blank `final` field chưa chắc chắn được gán khi constructor kết thúc bình thường. Ngoài DA, trình biên dịch còn áp dụng **definite unassignment (DU)** để hạn chế gán lại blank `final` ở những vị trí không được phép.

## 4. Đọc trạng thái khởi tạo bằng luồng điều khiển

Một **control-flow graph (CFG)** mô tả các khối lệnh và cạnh điều khiển giữa chúng. Với DA, ta cần biết tập biến chắc chắn được gán khi **đi vào** và **đi ra** từng khối.

Đoạn mã:

```java
static int select(boolean fast) {
    int result;
    if (fast) {
        result = 100;
    } else {
        result = 200;
    }
    return result;
}
```

Có thể biểu diễn bằng:

```mermaid
flowchart TD
    A["Entry: result chưa gán"] --> B{"fast?"}
    B -->|"true"| C["result = 100"]
    B -->|"false"| D["result = 200"]
    C --> E["Join: result chắc chắn đã gán"]
    D --> E
    E --> F["return result: hợp lệ"]
```

Nếu bỏ phép gán `result = 200`, cạnh nhánh sai đi tới join với trạng thái chưa gán; tại join không còn bảo đảm `result` đã được gán trên **mọi** đường.

### 4.1. Must-analysis: hợp nhất bằng phép giao

Để hình dung thuật toán, xét tập các biến cục bộ đang **chắc chắn được gán**. Ta ký hiệu:

- `IN[B]`: tập biến chắc chắn được gán khi bắt đầu basic block `B`.
- `OUT[B]`: tập biến chắc chắn được gán khi ra khỏi `B` theo cạnh tương ứng.
- `GEN[B]`: những biến được gán chắc chắn trong `B`, xét trên các đường hoàn thành thích hợp của khối.

Một mô hình đơn giản, không có biểu thức ném ngoại lệ hay nhánh bên trong block, có thể viết:

```text
IN[B]  = giao của OUT[P] trên các predecessor P tới được B
OUT[B] = IN[B] hợp GEN[B]
```

**Vì sao dùng giao?** Một biến được gọi là “chắc chắn đã gán” chỉ khi nó đã được gán ở **mọi đường tới được**, không phải chỉ ở một đường. Đây là phân tích kiểu **must**. Ngược lại, truy vấn “biến **có thể** đã được gán trên ít nhất một đường” là dạng **may-analysis** và cách hợp nhất thường dựa trên phép hợp.

| Đường tới join | Biến `a` | Biến `b` |
| --- | --- | --- |
| Nhánh 1 | Đã gán | Đã gán |
| Nhánh 2 | Đã gán | Chưa gán |
| **Sau join (giao)** | **Chắc chắn đã gán** | **Chưa được bảo đảm** |

Với code thực, các phép gán bên trong biểu thức có thể **không hoàn tất** do ngoại lệ, và điều kiện boolean có thể tạo thông tin khác nhau cho cạnh `true`/`false`. Vì thế, một analyzer chính xác cần các hàm truyền có xét tới **cạnh điều khiển**, không chỉ đánh dấu “block chứa dấu `=`”.

### 4.2. Một bước suy luận cụ thể

```java
static int total(boolean addTax) {
    int base = 100;
    int result;

    if (addTax) {
        result = base + 10;
    } else {
        result = base;
    }

    return result;
}
```

Tại entry sau hai khai báo, `base` thuộc tập DA, `result` chưa thuộc tập đó. Sau nhánh đúng, `result` được thêm vào; sau nhánh sai cũng được thêm vào. Giao của hai trạng thái đầu ra chứa `result`, vì vậy `return result` hợp lệ.

Điều này giải thích một phần **vì sao phân tích luồng dữ liệu quan tâm đường đi**. Nó không chỉ đếm các dòng có phép gán; nó kiểm tra phép gán có **bao phủ tất cả tiền nhiệm còn tới được** hay không.

## 5. Những điểm tinh tế: biểu thức ngắn mạch, nhánh và vòng lặp

### 5.1. `&&` và `||` có thể bỏ qua toán hạng bên phải

`&&` chỉ đánh giá vế phải nếu vế trái `true`; `||` chỉ đánh giá vế phải nếu vế trái `false`.

Ví dụ minh họa **không hợp lệ**:

```java
static int missingOnShortCircuit(boolean enabled) {
    int score;
    boolean accepted = enabled && ((score = 5) > 0);
    return score; // Lỗi biên dịch: enabled=false bỏ qua phép gán
}
```

Nếu `enabled == false`, vế phải của `&&` không chạy, nên `score` không được gán. Một bộ phân tích chỉ nhìn thấy `score = 5` trong cùng phương thức sẽ đưa ra kết luận sai.

Ngược lại, ở nhánh đã kiểm tra điều kiện `true`, Java có thể dùng thông tin ràng buộc từ biểu thức:

```java
static void printAssignedOnTrue(boolean enabled) {
    int score;
    if (enabled && ((score = 5) > 0)) {
        System.out.println(score); // Hợp lệ: nhánh true đòi vế phải đã chạy
    }
}
```

Quy tắc DA của Java xử lý **định nghĩa theo kết quả đúng/sai của biểu thức boolean**, chứ không chỉ theo từng câu lệnh tuần tự. Đó là lý do các biểu thức ngắn mạch có thể tạo ra phân tích tinh tế hơn so với mô hình CFG đơn giản.

### 5.2. Vòng lặp có thể không chạy lần nào

```java
static int lastValue(int remaining) {
    int last;

    while (remaining > 0) {
        last = remaining;
        remaining--;
    }

    return last; // Lỗi biên dịch: remaining có thể <= 0 từ đầu
}
```

Không thể khẳng định `last` được gán trước `return` vì điều kiện `while` có thể sai ngay lần đầu.

Một cách sửa khi chấp nhận giá trị mặc định:

```java
static int lastValue(int remaining) {
    int last = 0;
    while (remaining > 0) {
        last = remaining;
        remaining--;
    }
    return last;
}
```

Nhưng nếu `0` không phải kết quả hợp lệ cho trường hợp không có phần tử, API nên biểu diễn trường hợp đó rõ hơn, ví dụ `OptionalInt` hoặc exception theo hợp đồng. Khởi tạo “cho đủ DA” không bảo đảm đúng nghiệp vụ.

### 5.3. Vòng lặp và điểm bất động

Với phân tích CFG tổng quát, một vòng lặp có cạnh quay về đầu vòng. Trạng thái `IN/OUT` phải được cập nhật cho đến khi đạt **điểm bất động** (*fixpoint*): lặp thêm không làm thay đổi kết quả.

Ở phân tích “biến chắc chắn đã được gán”, miền các tập biến là hữu hạn khi xét một phương thức và tập biến cụ thể. Khi xây thuật toán phải chú ý lựa chọn điểm bắt đầu và cách hợp nhất để bảo đảm lời giải an toàn; **không được mặc định một phép gán trong thân vòng lặp đã chạy ít nhất một lần**. Trình biên dịch Java có các quy tắc DA được đặc tả riêng trong ngôn ngữ, không nhất thiết triển khai đúng theo pseudocode của một framework dữ liệu tổng quát.

## 6. Ngoại lệ có thể chặn phép gán trước khi hoàn tất

Hãy xem thứ tự đánh giá biểu thức gán:

```java
int result = Integer.parseInt(text);
```

Để gán `result`, Java phải tính xong `Integer.parseInt(text)`. Nếu lời gọi ném `NumberFormatException`, phép gán **không hoàn thành** trên đường ngoại lệ.

### 6.1. Hai đường từ cùng một phép gán

```java
static int parseOrZero(String text) {
    int result;
    try {
        result = Integer.parseInt(text);
    } catch (NumberFormatException error) {
        result = 0;
    }
    return result; // Hợp lệ: mọi đường tới đây đã gán
}
```

Đường bình thường từ `parseInt` gán `result`. Đường `NumberFormatException` đi vào `catch` và cũng gán `result`. Ngoại lệ không thuộc loại được bắt thì truyền ra ngoài; đường đó không tới `return result`.

Một CFG khái niệm:

```mermaid
flowchart TD
    A["Entry: result chưa gán"] --> B["Gọi parseInt(text)"]
    B -->|"Trả giá trị"| C["Gán result = giá trị parse"]
    B -->|"NumberFormatException"| D["catch: gán result = 0"]
    B -->|"Ngoại lệ khác không bắt"| E["Thoát ngoại lệ khỏi phương thức"]
    C --> F["Join: result chắc chắn đã gán"]
    D --> F
    F --> G["return result"]
```

Đối với một analyzer, **đường thành công** và **đường ngoại lệ** có thể mang tập trạng thái khác nhau. Đó là lý do theo dõi exception edges cần thiết khi phân tích khởi tạo, cleanup và tài nguyên.

### 6.2. `finally` không được phép dựa vào phép gán chưa chắc hoàn tất

```java
static void report(String text) {
    int parsed;
    try {
        parsed = Integer.parseInt(text);
    } finally {
        // System.out.println(parsed); // Lỗi biên dịch: parsed có thể chưa gán
        System.out.println("parse attempted");
    }
}
```

Nếu `parseInt` ném ngoại lệ, `finally` vẫn được chạy trong luồng thực thi Java thông thường; `parsed` chưa nhận giá trị. Vì thế, không thể đọc nó một cách hợp lệ ở mọi đường vào `finally`.

Nếu cần ghi nhận thành công hay thất bại, hãy thể hiện trạng thái tường minh:

```java
static void report(String text) {
    Integer parsed = null;
    try {
        parsed = Integer.parseInt(text);
    } finally {
        if (parsed == null) {
            System.out.println("not parsed");
        } else {
            System.out.println("parsed=" + parsed);
        }
    }
}
```

Phiên bản thứ hai **biên dịch được** vì `parsed` đã được gán `null` lúc khai báo. Tuy vậy, trạng thái `null` nay mang ý nghĩa “chưa có kết quả”, và việc dùng wrapper tạo ra trách nhiệm quản lý nullability. Nếu muốn phản ánh rõ thành công/thất bại, có thể dùng cấu trúc kết quả riêng hoặc đặt logic xử lý trong `try/catch`.

## 7. Khác biệt giữa quy tắc Java và phân tích tĩnh nâng cao

Hai nhóm công cụ có giao nhau về kỹ thuật luồng dữ liệu nhưng **khác mục tiêu, phạm vi và ngữ nghĩa**.

| Khía cạnh | Quy tắc của trình biên dịch Java (`javac`) | Phân tích tĩnh bổ sung |
| --- | --- | --- |
| **Mục tiêu** | Kiểm tra mã tuân thủ quy tắc ngôn ngữ, trong đó có DA/DU | Phát hiện bug, nullability, trạng thái khởi tạo theo hợp đồng, tài nguyên, taint và lỗi logic |
| **Bắt buộc** | Vi phạm DA/DU liên quan gây **lỗi biên dịch** | Thường sinh cảnh báo hoặc lỗi build theo chính sách riêng |
| **Phạm vi** | Quy tắc DA/DU với biến và cấu trúc được Java đặc tả | Có thể theo dõi field, object state, liên phương thức và thư viện |
| **Đầu vào** | Mã nguồn Java, hệ kiểu và cấu trúc điều khiển | Mã nguồn/AST, bytecode, CFG, mô hình phương thức, annotations, cấu hình |
| **Suy luận** | Theo quy tắc ngôn ngữ được tiêu chuẩn hóa | Có thể dùng must/may analysis, abstract interpretation, path sensitivity, heuristic |
| **Giá trị `null`** | Gán `null` vẫn thỏa DA với biến tham chiếu | Có thể cảnh báo khi dereference giá trị có thể `null` |
| **Giá trị mặc định của field** | Field thường được mặc định khởi tạo theo JVM; blank `final` có quy tắc riêng | Có thể cảnh báo field chưa nhận giá trị có ý nghĩa nghiệp vụ |
| **Kết luận lỗi** | “Đoạn mã này không hợp lệ theo quy tắc ngôn ngữ” | “Có thể có đường đi/trạng thái nguy hiểm theo mô hình của công cụ” |
| **False positive** | Không nên gọi lỗi DA là false positive của bộ tìm bug: đây là điều kiện hợp lệ của ngôn ngữ | Có thể báo đường đi không khả thi hoặc thiếu tiền đề từ framework |
| **False negative** | Không nhằm tìm mọi bug runtime | Có thể bỏ sót bug do độ sâu, mô hình thư viện, reflection hoặc heuristic |

Điểm quan trọng: **trình biên dịch không hứa chứng minh mọi thuộc tính của chương trình**. Phương thức chỉ dùng các biến cục bộ đã DA vẫn có thể dereference `null`, dùng một field sai trạng thái hoặc chuyển dữ liệu không đáng tin cậy tới sink nguy hiểm.

### 7.1. Một đoạn mã hợp lệ nhưng vẫn nguy hiểm

```java
final class ConnectionSettings {
    private String endpoint; // JVM mặc định null

    void connect() {
        System.out.println(endpoint.length()); // Hợp lệ khi biên dịch
    }

    void configure(String endpoint) {
        this.endpoint = endpoint;
    }
}
```

Nếu caller gọi `connect()` trước `configure()`, có thể xảy ra `NullPointerException`. Một analyzer có mô hình vòng đời đối tượng hoặc nullability có thể phát hiện trường hợp này. `javac` không từ chối vì field `endpoint` có trạng thái mặc định `null` hợp lệ theo ngôn ngữ.

Cách cải thiện thiết kế là **khởi tạo bất biến từ constructor** và kiểm tra điều kiện đầu vào:

```java
import java.util.Objects;

final class ConnectionSettings {
    private final String endpoint;

    ConnectionSettings(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint, "endpoint");
    }

    void connect() {
        System.out.println(endpoint.length());
    }
}
```

Cấu trúc mới loại bỏ nhu cầu gọi `configure()` trước `connect()`. Kiểm tra `requireNonNull` thể hiện hợp đồng ngay khi tạo đối tượng.

### 7.2. Không nên “sửa” cảnh báo bằng cách gán giá trị giả

Giả sử một analyzer cảnh báo `timeoutMillis` có thể còn bằng 0 khi gọi API:

```java
final class ClientConfig {
    int timeoutMillis; // Mặc định 0, nhưng ứng dụng yêu cầu > 0

    void execute() {
        sendWithTimeout(timeoutMillis);
    }

    private void sendWithTimeout(int timeoutMillis) {
        // Ví dụ minh họa sử dụng cấu hình
    }
}
```

Thêm `int timeoutMillis = 0;` **không sửa nguyên nhân**: giá trị trước và sau vẫn là 0. Cần làm rõ hợp đồng, giá trị mặc định hợp lệ, thứ tự cấu hình hoặc cơ chế bắt buộc nhập tham số.

Trường hợp này cho thấy “đã khởi tạo theo cú pháp” và “cấu hình hợp lệ” là hai thuộc tính khác nhau.

## 8. Bytecode và trình kiểm tra mã đã biên dịch

Khi Java source được biên dịch hợp lệ, những quy tắc DA bắt buộc đã được kiểm tra tại giai đoạn biên dịch nguồn. Trong bytecode JVM, biến cục bộ được biểu diễn bằng **local-variable slots**, thao tác tải/lưu giá trị và các đường nhảy. JVM verifier áp dụng quy tắc **an toàn kiểu và trạng thái khung thực thi**; đây là một cơ chế khác với thuật toán DA của ngôn ngữ Java.

Công cụ phân tích bytecode có thể tiếp tục kiểm tra:

- Giá trị tham chiếu có thể `null` khi gọi phương thức hay không.
- Mẫu mã gây rò rỉ tài nguyên qua cạnh ngoại lệ.
- Tính nhất quán của giá trị/kiểu qua các nhánh, vòng lặp và lời gọi.
- Chuỗi giá trị từ nguồn dữ liệu tới phép toán nguy hiểm.
- Những lỗi trong bytecode sinh từ Kotlin, Scala, code generator hoặc compiler khác, nếu công cụ hỗ trợ.

**Không nên suy rằng một checker bytecode phải “tìm lại” đúng lỗi biến cục bộ chưa DA mà `javac` đã ngăn trong mã nguồn hợp lệ.** Checker bytecode thường giải những bài toán rộng hơn hoặc khác với DA ở cấp ngôn ngữ; mã bytecode không hợp lệ còn có thể bị JVM verifier từ chối theo cơ chế riêng.

Điều này cũng lý giải vì sao hai công cụ cùng được gọi là “phân tích tĩnh” nhưng có tập cảnh báo khác nhau: một bên dùng các quy tắc hợp lệ của Java source, một bên dùng biểu diễn chương trình sau biên dịch và các mô hình bug thực tế.

## 9. Các trạng thái trừu tượng cần phân biệt khi đọc báo cáo

Trong một mô hình phân tích tĩnh, ta có thể cần theo dõi nhiều thuộc tính **độc lập** của cùng một biến:

| Thuộc tính | Miền trừu tượng gợi ý | Câu hỏi |
| --- | --- | --- |
| **Trạng thái gán** | `Unassigned` / `DefinitelyAssigned` / `MaybeAssigned` (mô hình minh họa) | Giá trị đã được gán trên tất cả đường liên quan chưa? |
| **Nullability** | `Null` / `NonNull` / `MaybeNull` | Tham chiếu có thể `null` không? |
| **Khoảng giá trị** | `[min, max]` hoặc `Unknown` | Số có nằm trong miền cho phép không? |
| **Taint** | `Trusted` / `Untrusted` / `Unknown` | Giá trị có đến từ nguồn không đáng tin cậy không? |
| **Trạng thái tài nguyên** | `Open` / `Closed` / `MaybeOpen` | Tài nguyên đã được đóng trên mọi đường thoát chưa? |

Ví dụ, sau câu lệnh:

```java
String token = null;
```

Biến `token` có trạng thái **đã được gán** và giá trị **chắc chắn `null`**. Hai thuộc tính không mâu thuẫn: một bộ phân tích chuẩn có thể kết luận DA thành công, đồng thời quy tắc null dereference báo lỗi nếu code gọi `token.length()`.

Sau câu lệnh:

```java
int quantity = userInput;
```

Biến đã được gán, nhưng khoảng giá trị có thể chưa biết và ta cũng chưa biết `userInput` đáng tin cậy hay chưa. Vì vậy, một phép kiểm tra số học hoặc bảo mật vẫn có thể cần đánh giá tiếp.

**Diễn giải trừu tượng (abstract interpretation)** là nền tảng cho việc biểu diễn các thuộc tính này bằng thông tin xấp xỉ, kết hợp và cập nhật chúng qua CFG. Tính soundness/completeness của một phân tích phụ thuộc vào miền trừu tượng, hàm truyền, các giả định và quy tắc được kiểm tra.

## 10. Khác biệt giữa “bị từ chối theo DA” và “cảnh báo có thể là false positive”

Điều này dễ gây hiểu nhầm trong quá trình sửa code.

### 10.1. Java có thể từ chối mã dù người viết biết một bất biến bên ngoài

```java
static int pairedConditions(boolean flag) {
    int value;
    if (flag) {
        value = 10;
    }
    if (!flag) {
        value = 20;
    }
    return value; // Trình biên dịch có thể từ chối theo quy tắc DA
}
```

Con người có thể lập luận rằng một trong hai điều kiện `flag` và `!flag` phải đúng, nhưng hệ quy tắc DA của Java không phải bộ chứng minh mọi quan hệ tùy ý giữa hai câu lệnh `if` độc lập. Cách viết rõ ràng, dễ kiểm chứng hơn là:

```java
static int pairedConditions(boolean flag) {
    int value;
    if (flag) {
        value = 10;
    } else {
        value = 20;
    }
    return value;
}
```

Đây là **giới hạn có chủ ý của quy tắc ngôn ngữ**. Không nên ghi “false positive của phân tích tĩnh” để yêu cầu bỏ qua lỗi biên dịch.

### 10.2. Cảnh báo nullability có thể là false positive thật

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Tại `input.length()`, nhánh `input == null` đã `return`. Nếu công cụ báo “`input` có thể `null` tại đây” mà không có đường khác làm thay đổi tham chiếu, kết quả đó có thể là **false positive** do không theo dõi ràng buộc đường đi.

Kiểm tra câu hỏi chính: **Có đường đi khả thi nào tới phép gọi mà `input == null` không?** Với ví dụ này, không. Khác với lỗi DA của compiler, quy tắc nullability là một phân tích bổ sung và có thể có độ chính xác khác nhau.

### 10.3. Cảnh báo trạng thái field cần xét hợp đồng

```java
final class Session {
    private String userId;

    void setUserId(String userId) {
        this.userId = userId;
    }

    void publish() {
        System.out.println(userId.length());
    }
}
```

Cảnh báo `userId` có thể `null` là hợp lý nếu có đường `new Session(); publish();`. Nhưng nếu framework đảm bảo `setUserId` được gọi trước `publish`, phân tích không biết hợp đồng đó có thể báo dư. Khi xử lý, hãy tìm **bằng chứng về thứ tự gọi và cấu hình framework**, thay vì tự động suppress.

Thậm chí nếu framework luôn gọi setter, setter vẫn có thể nhận `null`. Một bằng chứng đầy đủ phải xét **cả thứ tự lẫn giá trị**.

## 11. Đọc cảnh báo khởi tạo và sửa đúng nguyên nhân

Một cảnh báo minh họa:

```text
Rule: FIELD_MAY_BE_UNINITIALIZED
Location: ConnectionSettings.java:17
Message: "endpoint" may still be null when connect() is invoked
Possible trace:
  new ConnectionSettings()
  -> connect()
  -> endpoint.length()
```

Tên rule chỉ có tính minh họa; mỗi công cụ dùng ID và phương thức suy luận riêng.

Một quy trình triage tốt:

1. **Xác định loại biến:** local, tham số, field, static field, phần tử mảng hay blank `final`?
2. **Tách loại quy tắc:** lỗi biên dịch DA/DU, cảnh báo nullability, field chưa cấu hình, range analysis hay cảnh báo trạng thái API?
3. **Vẽ đường đi thực tế:** nhánh nào tới điểm đọc, đường nào `return/throw` sớm, có cạnh ngoại lệ/cleanup nào cần xét?
4. **Xác định trạng thái trước khi đọc:** được gán trên tất cả đường chưa? Giá trị có thể `null` không? Có default sentinel mang nghĩa chưa cấu hình không?
5. **Xem nguồn và hợp đồng:** dữ liệu từ constructor, setter, framework, reflection, dependency injection, loader hay caller nào?
6. **Dựng một phản ví dụ:** đầu vào hoặc trình tự gọi cụ thể nào có thể tạo lỗi? Công cụ có giả định sai nào khiến đường đi không khả thi?
7. **Sửa nguyên nhân:** sắp xếp nhánh rõ ràng, yêu cầu tham số constructor, validate đầu vào, thay kiểu biểu diễn trạng thái, hoặc điều chỉnh mô hình analyzer.
8. **Xác minh:** biên dịch lại, bổ sung test cho đường rủi ro, chạy rule trong IDE/build/CI; chỉ suppress có phạm vi và lý do rõ ràng.

**Đặc biệt tránh** thêm `= null` hoặc `= 0` chỉ để loại lỗi compiler mà không xác định chúng có phải giá trị hợp lệ không. Cách sửa này có thể khiến đoạn mã biên dịch nhưng vẫn sai nghiệp vụ và khó phát hiện hơn.

## 12. Vị trí của DA và phân tích dữ liệu trong quy trình Java

| Giai đoạn | Kiểm tra chính | Kết quả nên xử lý |
| --- | --- | --- |
| **Editor / IDE** | Java compiler diagnostics, warnings của plugin phân tích | Sửa lỗi DA/DU trước; kiểm tra cảnh báo giá trị/đường đi khi viết code |
| **Biên dịch Maven/Gradle** | `javac` và quy tắc ngôn ngữ | Lỗi DA/DU gây build fail theo quy tắc compiler |
| **Static analysis trong build** | Phân tích source hoặc bytecode, nullability, rule API, data flow | Lỗi nghiêm trọng, cảnh báo có bằng chứng, phân loại false positive |
| **Pull request / CI** | Compiler + tests + static-analysis rules trên scope thống nhất | Chặn lỗi build và các phát hiện mới theo chính sách đã thống nhất |
| **Phân tích chuyên sâu/định kỳ** | Interprocedural analysis, mô hình thư viện, báo cáo lịch sử | Lỗi khó phát hiện và sự thay đổi chất lượng theo thời gian |

Một pipeline khái niệm:

```text
Sửa mã Java
    |
    v
Kiểm tra cú pháp, kiểu và DA/DU của compiler
    |
    v
Phân tích tĩnh nâng cao (source/bytecode)
    |
    v
Kiểm thử tự động, review các cảnh báo có đường đi
    |
    v
CI quality gate và quyết định merge
```

**Trình biên dịch là tuyến kiểm tra nền tảng**, còn phân tích tĩnh bổ sung đánh giá những thuộc tính vượt quá yêu cầu hợp lệ của ngôn ngữ. Một số công cụ chạy ngay khi biên dịch; một số cần bytecode sau khi build; các giai đoạn có thể được tổ chức khác tùy công cụ.

Không nên dùng việc “`javac` biên dịch thành công” để khẳng định field chắc chắn không `null`, mọi cấu hình hợp lệ hay luồng dữ liệu bảo mật đã được kiểm chứng.

## 13. Bài tập tự kiểm tra

### Bài 1 — Phân biệt compiler và analyzer

Với mỗi đoạn, hãy cho biết Java có biên dịch được không và một analyzer nâng cao có thể cần kiểm tra điều gì.

**Đoạn A**

```java
static int a(boolean flag) {
    int result;
    if (flag) result = 1;
    return result;
}
```

**Đoạn B**

```java
static int b(String value) {
    String text = null;
    return text.length();
}
```

**Đoạn C**

```java
final class LimitHolder {
    int limit;
    int getLimit() {
        return limit;
    }
}
```

### Bài 2 — Nhánh thoát sớm

Phương thức sau có hợp lệ theo DA không? Vì sao?

```java
static int nonnegative(int n) {
    int answer;
    if (n < 0) {
        throw new IllegalArgumentException("negative");
    }
    answer = n;
    return answer;
}
```

### Bài 3 — Vòng lặp

Tại sao đoạn này không thỏa DA? Viết hai cách sửa với hai hợp đồng khác nhau:

```java
static int last(int count) {
    int value;
    while (count > 0) {
        value = count;
        count--;
    }
    return value;
}
```

### Bài 4 — Phép gán và ngoại lệ

Giải thích tại sao `return parsed` hợp lệ trong đoạn dưới:

```java
static int parseOrDefault(String input) {
    int parsed;
    try {
        parsed = Integer.parseInt(input);
    } catch (NumberFormatException error) {
        parsed = -1;
    }
    return parsed;
}
```

Trong ví dụ `report` ở mục 6.2, nếu đọc `parsed` trong `finally` của một cấu trúc `try/finally` mà không có `catch` gán giá trị mặc định, Java có chấp nhận không? Hãy mô tả đường đi khi `parseInt` ném ngoại lệ trước khi phép gán hoàn tất.

### Bài 5 — Tìm false positive

Một analyzer báo `input` có thể `null` tại `input.length()` trong ví dụ:

```java
static int size(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Hãy mô tả điều kiện phải đúng để cảnh báo thực sự là false positive. Có thể viện dẫn DA để chứng minh tính an toàn không?

### Gợi ý đáp án

- **Bài 1:** A không biên dịch vì `flag=false` để `result` chưa gán. B biên dịch vì `text` đã được gán `null`, nhưng `length()` có thể ném NPE. C biên dịch; field `limit` mặc định 0 và có thể chưa phù hợp hợp đồng cấu hình.
- **Bài 2:** Hợp lệ; đường `n < 0` ném ngoại lệ, còn đường tới `return` đã gán `answer = n`.
- **Bài 3:** Vòng lặp có thể không thực hiện lần nào. Có thể (1) định nghĩa giá trị mặc định hợp lệ và khởi tạo biến, hoặc (2) từ chối `count <= 0` và đảm bảo ít nhất một vòng trước khi dùng kết quả.
- **Bài 4:** Trong `parseOrDefault`, đường thành công gán `parsed`; đường `NumberFormatException` được `catch` gán giá trị `-1`, nên `return` hợp lệ. Trong ví dụ `report` dùng `try/finally` không có `catch` gán bù, `parseInt` có thể ném trước khi gán; `finally` vẫn chạy nên `parsed` chưa chắc đã được gán và không được đọc ở đó theo DA.
- **Bài 5:** Nhánh `input == null` đã `return`, nên không có đường tới `input.length()` với giá trị `null` nếu không có tác động thay đổi tham chiếu. DA chỉ chứng minh biến đã có giá trị, **không chứng minh khác `null`**; phải dùng suy luận nullability theo luồng.

## 14. Những điều cần ghi nhớ

- **Definite assignment** là quy tắc bắt buộc của Java: biến cục bộ phải chắc chắn đã được gán trước khi đọc; blank `final` có thêm ràng buộc DA/DU.
- **Tham số đã có giá trị lúc gọi**, còn **field và phần tử mảng có giá trị mặc định**; local thông thường không được đọc khi chưa DA.
- **Đã gán không đồng nghĩa an toàn:** `null`, `0` hay giá trị hợp lệ về kiểu vẫn có thể vi phạm hợp đồng.
- Một phân tích DA có dạng **must-analysis**: tại điểm join, giữ những biến chắc chắn được gán trên **mọi** đường tới được. Nhánh thoát, biểu thức ngắn mạch, vòng lặp và cạnh ngoại lệ đều ảnh hưởng kết quả.
- Compiler từ chối lỗi DA theo đặc tả ngôn ngữ; analyzer bổ sung đánh giá nullability, trạng thái đối tượng, khoảng giá trị, bảo mật và có thể phát sinh false positive/false negative.
- Đọc cảnh báo bằng **loại biến, loại quy tắc, đường đi, trạng thái tại điểm đọc, tiền điều kiện và hợp đồng nghiệp vụ**; đừng gán giá trị giả chỉ để làm hết cảnh báo.

**Thuật ngữ:** definite assignment (DA), definite unassignment (DU), local variable, field default, must-analysis, may-analysis, CFG, control-flow join, exceptional edge, short-circuit evaluation, fixpoint, abstract interpretation, nullability, range analysis, bytecode verifier, false positive.

**Tham khảo khái niệm theo đặc tả Java:** Java Language Specification, Chương 16 (*Definite Assignment*); mục 4.12.5 (*Initial Values of Variables*); quy tắc điều khiển nhánh và đánh giá biểu thức trong JLS. Các quy tắc compiler được đặc tả cho Java và không tương đương một bộ kiểm tra bug tổng quát.
