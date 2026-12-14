# Phản ví dụ và đầu vào có thể dùng để tái hiện

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **phản ví dụ** (*counterexample*) trong thực thi ký hiệu: một mô hình đầu vào và đường đi có thể vi phạm thuộc tính cần kiểm tra.
- Phân biệt **điều kiện đường đi** (*path condition*), **ràng buộc vi phạm** (*error condition*), kết quả **SAT/UNSAT/UNKNOWN** của bộ giải và **đầu vào cụ thể** (*concrete input*) dùng để tái hiện.
- Từ một đoạn Java đơn giản, lập ràng buộc đường đi, tìm một mô hình thỏa mãn và kiểm tra nó bằng một bài kiểm thử có thể chạy lại.
- Nêu đủ dữ kiện tái hiện ngoài tham số phương thức: phiên bản mã, trạng thái đối tượng/heap, dữ liệu ngoài, cấu hình, thời gian, môi trường và lịch thực thi khi cần.
- Phân loại cảnh báo có phản ví dụ thật, phản ví dụ giả do mô hình thiếu chính xác (*spurious counterexample*), trường hợp không có lời giải trong phạm vi xét và trường hợp chưa được chứng minh.
- Liên hệ thực thi ký hiệu với CFG, luồng dữ liệu, diễn giải trừu tượng, lỗi Java và nguy cơ bảo mật để đọc cảnh báo trong IDE, build, CI.

Bài thuộc chương **Thực thi ký hiệu** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun tập trung vào phân tích tĩnh mã nguồn và bytecode Java, từ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi, an ninh, false positive và tích hợp công cụ vào quy trình phát triển. Ở đây, trọng tâm không chỉ là nhận được một cảnh báo mà là đi xa hơn: **chỉ ra khi nào, với dữ liệu nào và trên đường đi nào vấn đề có thể xảy ra**.

## 1. Phản ví dụ là gì?

Giả sử yêu cầu của phương thức là **“không bao giờ thực hiện phép chia số nguyên cho 0”**. Một công cụ có thể:

1. Xem giá trị đầu vào như biến ký hiệu, ví dụ `request = r`.
2. Theo dõi các nhánh Java và thu thập điều kiện để đến được phép chia.
3. Viết thêm điều kiện khiến mẫu số bằng 0.
4. Yêu cầu bộ giải ràng buộc (*constraint solver*) tìm một giá trị của `r` thỏa tất cả điều kiện.
5. Dùng giá trị tìm được để chạy chương trình thực và kiểm tra có xảy ra lỗi hay không.

Một **phản ví dụ (counterexample)** đối với thuộc tính `P` là một trường hợp cụ thể chứng minh **`P` không đúng trong phạm vi đã xác định**. Trong kiểm tra chương trình, phản ví dụ hữu ích thường gồm:

| Thành phần | Câu hỏi |
|---|---|
| **Điểm vi phạm** | Lỗi hoặc yêu cầu bị vi phạm tại câu lệnh nào? |
| **Đường đi** (*path*) | Tại những nhánh nào, phải đi theo cạnh đúng/sai nào? |
| **Điều kiện đường đi** (*path condition, PC*) | Các ràng buộc nào phải đúng để đường đi ấy khả thi? |
| **Mô hình nghiệm** (*model*) | Bộ giải gán giá trị gì cho đầu vào ký hiệu? |
| **Cấu hình tái hiện** | Cần trạng thái đối tượng, phiên bản Java, dữ liệu và môi trường nào? |
| **Kết quả quan sát** | Lần chạy thực tế có vi phạm thuộc tính được yêu cầu không? |

**Phản ví dụ do bộ giải đưa ra là một ứng viên cần được diễn giải theo ngữ nghĩa của chương trình.** Nếu mô hình phân tích đơn giản hóa Java, thiếu trạng thái ngoài hoặc có đường đi không khả thi, nghiệm hợp lệ của mô hình chưa chắc tạo được lỗi khi chạy chương trình thật.

### Cảnh báo chung khác phản ví dụ

Thông báo “`divisor` có thể bằng 0” là một **nghi vấn**. Thông báo “gọi `costPerUnit(1)` qua các nhánh `request >= 1` và `request <= 3` sẽ đến phép chia với `divisor == 0`” có **bằng chứng cụ thể** hơn. Khi kèm kiểm thử tái hiện và kết quả quan sát, nhóm phát triển có cơ sở xác nhận, sửa và ngăn tái phát.

## 2. Ví dụ Java: từ cảnh báo chia cho 0 đến đầu vào tái hiện

Xét lớp Java:

```java
class Pricing {
    static int costPerUnit(int request) {
        if (request < 1 || request > 3) {
            return -1;
        }

        int divisor = request - 1;
        return 100 / divisor;
    }
}
```

Trong phạm vi `request` từ 1 đến 3, mẫu số là `request - 1`. Với `request == 1`, phép chia số nguyên `100 / 0` làm Java ném `ArithmeticException`.

Một lần chạy tay:

```text
Gọi: Pricing.costPerUnit(1)
request < 1             -> false
request > 3             -> false
đi qua nhánh kiểm tra    -> tiếp tục
divisor = request - 1   -> 0
100 / divisor           -> ArithmeticException (division by zero)
```

Ở đây **đầu vào tái hiện nhỏ nhất theo số tham số** chỉ gồm một số nguyên `request = 1`. Không cần giả định máy chủ, dữ liệu mạng hoặc database vì ví dụ chỉ phụ thuộc tham số phương thức và ngữ nghĩa phép chia Java.

### Dựng CFG rút gọn

```text
                         [Entry, request = r]
                                 |
                     [r < 1 || r > 3 ?]
                        /           \
                      true          false
                       |              |
                 [return -1]     [d = r - 1]
                                      |
                                  [100 / d]
                                      |
                                   [return]
```

Đường đi lỗi gồm cạnh **false** của phép kiểm tra đầu vào và trạng thái `d == 0` ở phép chia. Đây là sự kết hợp giữa **luồng điều khiển (CFG)** và **luồng dữ liệu**: `divisor` lấy giá trị từ `request - 1`.

## 3. Lập điều kiện đường đi và điều kiện vi phạm

Thực thi ký hiệu xem `request` là ký hiệu `r` thay vì chọn ngay một giá trị như `1`. Sau nhánh kiểm tra, công cụ tích lũy các ràng buộc.

**Bước 1 — điều kiện vượt qua nhánh trả về sớm:**

\[
\neg(r<1 \lor r>3).
\]

Theo logic mệnh đề và thứ tự số nguyên, điều đó tương đương:

\[
r\ge 1\ \land\ r\le 3.
\]

**Bước 2 — giá trị ký hiệu của mẫu số:**

\[
d=r-1.
\]

**Bước 3 — điều kiện gây lỗi:**

\[
d=0.
\]

Gộp lại, bài toán phản ví dụ là:

\[
\underbrace{r\ge1 \land r\le3}_{\text{đường đi}}
\quad\land\quad
\underbrace{(r-1)=0}_{\text{vi phạm}}.
\]

Hệ có nghiệm:

\[
\boxed{r=1}.
\]

Giá trị này là một **mô hình (model)** của ràng buộc. Bộ giải có thể trả nghiệm theo cách biểu diễn của nó; người dùng chuyển nghiệm thành lời gọi Java `Pricing.costPerUnit(1)` để tái hiện.

### Vai trò của điều kiện đường đi

Nếu chỉ hỏi “có `r` nào khiến `r-1=0` không?”, ta cũng được `r=1` trong ví dụ này. Nhưng với chương trình khác, phép chia có thể nằm sau một điều kiện loại trừ chính giá trị đó. Vì thế **phải kết hợp điều kiện đi tới vị trí nguy hiểm với điều kiện gây vi phạm**.

Ví dụ:

```java
static int safeDivision(int r) {
    if (r <= 1) {
        return 0;
    }
    return 100 / (r - 1);
}
```

Đường tới phép chia đòi `r > 1`, còn chia cho 0 đòi `r - 1 == 0`, tức `r == 1`. Hệ `r > 1 \land r == 1` là **vô nghiệm**. Phân tích đúng ngữ nghĩa có thể bác bỏ nghi vấn chia cho 0 tại câu lệnh này.

## 4. SAT, UNSAT và UNKNOWN: bộ giải thực sự trả lời gì?

Trong công cụ thực thi ký hiệu, ràng buộc thường được đưa tới **SMT solver** (*Satisfiability Modulo Theories*) hoặc một bộ giải thích hợp.

| Kết quả | Ý nghĩa đối với bài toán ràng buộc đã đưa ra | Không nên diễn giải thành |
|---|---|---|
| **SAT** | Có ít nhất một mô hình thỏa các ràng buộc của mô hình phân tích | Đã chắc chắn tái hiện trên mọi JVM và mọi môi trường |
| **UNSAT** | Không có mô hình thỏa **hệ ràng buộc đó**, nếu bộ giải kết luận chính xác | Cả chương trình đã được chứng minh không có bug |
| **UNKNOWN** | Bộ giải chưa xác lập SAT hay UNSAT, chẳng hạn do giới hạn xử lý, timeout hoặc lý thuyết hỗ trợ | Chắc chắn an toàn hoặc chắc chắn có lỗi |

Ví dụ minh họa SMT-LIB dùng **bit-vector 32 bit có dấu** để mô hình hóa `int` Java trong trường hợp `costPerUnit`:

```smt
(set-logic QF_BV)
(declare-const request (_ BitVec 32))

; Đường tới phép chia: 1 <= request <= 3 (so sánh có dấu).
(assert (bvsge request (_ bv1 32)))
(assert (bvsle request (_ bv3 32)))

; Mẫu số bằng 0 theo phép trừ bit-vector 32 bit.
(assert (= (bvsub request (_ bv1 32)) (_ bv0 32)))

(check-sat)
(get-model)
```

Hệ này có thể trả `sat` với `request = 1`. Đây là **mô hình mã hóa điều kiện**, không phải đoạn Java và không phải kết quả đã chạy bộ giải trong bài học. Khi phân tích nhiều phép toán, công cụ phải mã hóa đúng các quy tắc của Java thay vì mặc nhiên dùng số nguyên toán học vô hạn.

### Kiểm tra kết quả UNSAT có giới hạn

Nếu công cụ trả UNSAT cho riêng ràng buộc “đi qua nhánh X rồi chia cho 0”, nó chỉ bác bỏ **đường lỗi đang hỏi trong mô hình được mã hóa**. Một lỗi ở nhánh Y khác, ngoại lệ từ lời gọi thư viện hoặc lỗi do dữ liệu bên ngoài vẫn có thể tồn tại. Nếu công cụ chưa duyệt đủ mọi đường đi, không thể suy ra chương trình hoàn toàn an toàn.

## 5. Phản ví dụ phải là đường đi khả thi, không chỉ là chuỗi nhánh

Xem mã Java:

```java
static int classify(int x) {
    if (x > 10) {
        if (x < 0) {
            return 100 / 0; // Một biểu thức có lỗi nếu thực hiện.
        }
    }
    return 1;
}
```

Về cú pháp và kiểu, biểu thức chia ở đây hợp lệ; nếu được thực thi, nó sẽ gây `ArithmeticException`. Nhưng để vào nhánh trong cùng một lần chạy, cần đồng thời:

\[
x>10\quad\land\quad x<0,
\]

một điều kiện **vô nghiệm**. Trình phân tích chỉ tìm mẫu `100 / 0` mà không kiểm tra điều kiện đường đi có thể cảnh báo tại nơi không thể đến được theo các nhánh đã cho.

Tương tự, một công cụ có thể vẽ ra một chuỗi cạnh CFG **hợp lệ về hình dạng** nhưng các ràng buộc dọc chuỗi **mâu thuẫn nhau**. Sự tồn tại của đường trong CFG chỉ là điều kiện cần: **đường có nghiệm ràng buộc và tương thích với ngữ nghĩa thực mới là ứng viên tái hiện**.

### Hai tầng của tính khả thi

1. **Khả thi trong mô hình ký hiệu:** bộ giải trả SAT cho các ràng buộc được mã hóa.
2. **Khả thi trong chương trình thực:** trạng thái và hành vi khi chạy Java tương ứng thực sự đi theo đường đó và vi phạm thuộc tính.

Hai tầng trùng nhau khi mô hình đủ trung thực với chương trình và trạng thái đầu vào có thể tạo được. Nếu phân tích đã xấp xỉ quá rộng hoặc bỏ qua tiền điều kiện môi trường, một mô hình SAT vẫn có thể trở thành **phản ví dụ giả** khi tái hiện.

## 6. Biến mô hình của bộ giải thành ca kiểm thử Java

Với ví dụ `Pricing.costPerUnit`, đầu vào cụ thể `1` có thể được kiểm tra bằng **JUnit Jupiter (JUnit 5)**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void requestOneCurrentlyTriggersDivisionByZero() {
        assertThrows(
            ArithmeticException.class,
            () -> Pricing.costPerUnit(1)
        );
    }

    @Test
    void nearbyInputsShowTheBoundary() {
        assertEquals(-1, Pricing.costPerUnit(0));
        assertEquals(100, Pricing.costPerUnit(2));
        assertEquals(50, Pricing.costPerUnit(3));
        assertEquals(-1, Pricing.costPerUnit(4));
    }
}
```

**Lưu ý mục tiêu kiểm thử:** test `requestOneCurrentlyTriggersDivisionByZero` **tái hiện hành vi lỗi hiện tại**, không phải kiểm thử chấp nhận sửa lỗi. Sau khi xác định yêu cầu nghiệp vụ (ví dụ `request==1` nên được từ chối bằng ngoại lệ có thông điệp, hay nên trả về một giá trị đặc biệt), hãy thêm hoặc sửa test để kiểm tra **hành vi mong muốn**. Không nên giữ test “mong chờ bug” làm tiêu chí chất lượng vĩnh viễn.

### Một phiếu tái hiện ngắn gọn

```text
Điểm vào:     Pricing.costPerUnit(int)
Phiên bản:    commit/build được nhóm điều tra ghi nhận
Môi trường:   Java và cấu hình dự án tương ứng
Đầu vào:      request = 1
Đường đi:     request < 1: false; request > 3: false
Trạng thái:   divisor = 0 trước 100 / divisor
Quan sát:     ArithmeticException
Thuộc tính:   Không chia số nguyên cho 0
Kiểm thử:     PricingTest.requestOneCurrentlyTriggersDivisionByZero
```

Với một lỗi thực tế, nên ghi **tên tệp, dòng và version của mã nguồn** bên cạnh mẫu này, vì những thông tin ấy khác nhau giữa dự án và bản build. Không tự giả định một số dòng hay phiên bản Java từ ví dụ.

## 7. Không chỉ là một số nguyên: phản ví dụ cho null và điều kiện kết hợp

Xét:

```java
class DisplayName {
    static int length(String name, boolean useFallback) {
        if (name == null && useFallback) {
            return "Guest".length();
        }
        return name.length();
    }
}
```

Phép gọi `name.length()` là điểm có thể ném `NullPointerException`. Nhưng phương thức có kiểm tra `name == null` rồi, vậy vì sao vẫn có lỗi?

Đường tới `name.length()` phải **không** đi vào `return` sớm:

\[
\neg(name=null \land useFallback).
\]

Điều kiện gây lỗi là:

\[
name=null.
\]

Kết hợp:

\[
name=null\ \land\ \neg useFallback.
\]

Một đầu vào cụ thể:

```java
DisplayName.length(null, false); // NullPointerException.
```

Trong khi:

```java
DisplayName.length(null, true); // Trả về 5.
```

Với ví dụ này, **phản ví dụ là một bộ giá trị** `(name=null, useFallback=false)`; chỉ ghi “name có thể null” là chưa đủ để chỉ ra đường đi. Đây là ưu điểm của thực thi ký hiệu: liên kết điều kiện logic với nguyên nhân của ngoại lệ.

### Kiểm thử tái hiện và hành vi đối chứng

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class DisplayNameTest {
    @Test
    void nullWithoutFallbackThrows() {
        assertThrows(
            NullPointerException.class,
            () -> DisplayName.length(null, false)
        );
    }

    @Test
    void nullWithFallbackReturnsGuestLength() {
        assertEquals(5, DisplayName.length(null, true));
    }
}
```

Không nên tự động sửa bằng cách luôn trả về `0` khi `name==null` mà chưa xác định hợp đồng. Có thể yêu cầu `name` không null, sửa điều kiện thành `if (name == null) ...`, hoặc báo lỗi đầu vào rõ ràng; **phản ví dụ xác minh bug, không tự định nghĩa chính sách nghiệp vụ**.

## 8. Lựa chọn miền số học quyết định khả năng tái hiện

Java `int` là số nguyên có dấu **32 bit**, có tràn số theo ngữ nghĩa xác định. Nếu bộ giải dùng số nguyên toán học `\mathbb Z` mà bỏ qua tràn, phản ví dụ hoặc chứng minh an toàn có thể không khớp JVM.

Ví dụ:

```java
static boolean wraps(int x) {
    return x + 1 < x;
}
```

Với `x = Integer.MAX_VALUE`, `x + 1` thành `Integer.MIN_VALUE` nên biểu thức trả về `true`. Nếu dùng số nguyên toán học vô hạn, mệnh đề `x+1<x` là vô nghiệm; nhưng với **bit-vector 32 bit** của Java, có nghiệm.

| Mô hình | Ràng buộc `x + 1 < x` | Kết luận |
|---|---|---|
| Số nguyên toán học không tràn | `x + 1` luôn lớn hơn `x` | UNSAT |
| `int` Java có tràn 32 bit | `x=Integer.MAX_VALUE` làm phép cộng quấn vòng | SAT |

Vì vậy, khi tái hiện phản ví dụ số học, phải biết công cụ có xử lý **signedness, bit width, overflow, chia nguyên, ép kiểu và chuyển đổi ngầm định** đúng với mã nguồn/bytecode hay không.

Các chi tiết Java đáng kiểm tra thêm:

- **`long`** dùng 64 bit, không được mã hóa giống `int` 32 bit.
- **`double`/`float`** có NaN, vô cực, số âm 0 và quy tắc làm tròn; không đồng nhất với số thực toán học.
- **Chia nguyên** làm tròn về 0; ví dụ `-3 / 2 == -1` trong Java.
- **Unboxing** từ wrapper bằng `null` có thể ném `NullPointerException`, dù biểu thức trông như phép toán số học.
- **Mảng** có độ dài hữu hạn, chỉ số âm gây `ArrayIndexOutOfBoundsException` và truy cập tham chiếu mảng `null` có thể gây `NullPointerException`.

## 9. Đầu vào tái hiện đôi khi là trạng thái, không chỉ là tham số

Một phương thức có thể phụ thuộc vào trạng thái trường, heap hoặc thao tác trước đó:

```java
class Basket {
    private final java.util.List<String> items =
            new java.util.ArrayList<>();

    void add(String item) {
        items.add(item);
    }

    String first() {
        return items.get(0);
    }
}
```

Đầu vào gây lỗi cho `first()` không phải một đối số vì hàm **không có tham số**. Trạng thái cần tái hiện là **danh sách `items` đang rỗng**, ví dụ:

```java
Basket basket = new Basket();
basket.first(); // IndexOutOfBoundsException.
```

Và một trường hợp đối chứng:

```java
Basket basket = new Basket();
basket.add("pen");
String first = basket.first(); // "pen"
```

Mô hình ký hiệu có thể cần ràng buộc:

\[
items.size()=0
\]

tại vị trí gọi `get(0)`. Nếu bộ giải chỉ trả “`items.size() == 0`”, người điều tra phải tạo được **trình tự thao tác** dẫn tới trạng thái ấy. Khi trạng thái đến từ database, cache hoặc lời gọi liên thủ tục, việc sinh dữ liệu tái hiện khó hơn nhiều so với một biến `int`.

### Cấu trúc dữ liệu có quan hệ

Nếu hai tham số cùng trỏ đến một đối tượng, mô hình phải giữ quan hệ **alias**. Nếu công cụ tạo hai đối tượng khác nhau dù chương trình thật dùng chung một đối tượng, thay đổi trường trên đường đi này có thể không phản ánh đúng đường đi khác.

Ví dụ, một phản ví dụ có thể cần thông tin “`a == b` là cùng một tham chiếu” thay vì chỉ ghi các trường của `a` và `b`. Với mảng, danh sách, map, cấu trúc lồng nhau, một mô hình tái hiện đầy đủ phải chỉ rõ **đối tượng nào được cấp phát, quan hệ trỏ nào tồn tại, giá trị các phần tử và thứ tự các thao tác**.

## 10. Môi trường tái hiện và các phụ thuộc không xác định

Các giá trị đối số không phải lúc nào cũng đủ. Một phiếu tái hiện chất lượng cần ghi những điều kiện có thể ảnh hưởng đường thực thi:

| Nhóm điều kiện | Ví dụ thực tế | Cách ổn định kiểm thử |
|---|---|---|
| **Phiên bản mã** | Commit chứa logic lỗi, bytecode tương ứng | Ghi mã định danh bản build, kiểm thử đúng artifact |
| **Phiên bản Java, thư viện** | API và hành vi thư viện, cấp ngôn ngữ | Ghi JDK/runtime và phiên bản dependency |
| **Cấu hình** | Feature flag, môi trường, thuộc tính hệ thống | Thiết lập cấu hình thử nghiệm tường minh |
| **Thời gian, múi giờ** | Logic hết hạn hoặc ngày tháng | Tiêm `Clock` hoặc nguồn thời gian kiểm soát được |
| **Locale, mã hóa** | Phân tích số/ngày, so khớp chuỗi | Đặt `Locale`, charset nếu liên quan |
| **Dữ liệu ngoài** | Database, file, HTTP response, cache | Dùng fixture, mock hoặc môi trường cô lập |
| **Ngẫu nhiên** | Sinh ID, lựa chọn ngẫu nhiên | Dùng seed hoặc đối tượng random kiểm soát được |
| **Đồng thời** | Race condition, lịch thread, khóa | Ghi thứ tự sự kiện, rào đồng bộ, stress test thích hợp |

Không cần ghi mọi thứ cho mọi bug. Chỉ ghi các giả định và phụ thuộc có thể ảnh hưởng kết quả, theo mức đủ để người khác chạy lại. Một thông báo “lỗi xảy ra trên máy tôi” thiếu trạng thái cần thiết thường chưa phải một ca tái hiện hữu ích.

### Ví dụ với thời gian

```java
import java.time.Clock;
import java.time.Instant;

class Expiry {
    static boolean expired(Instant deadline, Clock clock) {
        return !Instant.now(clock).isBefore(deadline);
    }
}
```

Ở đây, đầu vào ký hiệu có thể là `deadline` và thời gian hiện tại. Để tái hiện không phụ thuộc đồng hồ máy thật:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2026-01-01T00:00:00Z"),
    java.time.ZoneOffset.UTC
);

boolean result = Expiry.expired(
    Instant.parse("2025-12-31T23:59:59Z"),
    fixed
); // true
```

Thay vì dựa vào giờ hệ thống, kiểm thử cung cấp một `Clock` cố định. Với lỗi bảo mật liên quan thời hạn token, khóa truy cập hoặc quy tắc khóa phiên, việc ổn định thời gian giúp phân biệt lỗi logic với thay đổi môi trường.

## 11. Sinh phản ví dụ từ yêu cầu, assertion và đường lỗi

Trong thực thi ký hiệu, một cách diễn đạt tổng quát là:

\[
\text{Counterexample constraints}
=PC\land\neg P,
\]

trong đó `PC` là điều kiện đường đi và `P` là thuộc tính mong muốn tại điểm kiểm tra. Nếu `PC\land\neg P` có nghiệm, ta có ứng viên vi phạm `P` trên đường đang xét.

Không phải thuộc tính nào cũng thể hiện bằng lệnh `assert` trong Java. Có thể là:

- Không chia cho 0.
- Không truy cập phương thức qua tham chiếu `null`.
- Chỉ số mảng luôn trong phạm vi.
- Đầu ra không vi phạm một hậu điều kiện nghiệp vụ.
- Dữ liệu không tin cậy không tới một thao tác nhạy cảm mà thiếu bước kiểm tra cần thiết.
- Tài nguyên không còn mở trên đường trả về hoặc ném ngoại lệ, theo hợp đồng đang phân tích.

### Không nhầm `assert` của Java với kiểm thử luôn bật

```java
static int normalize(int x) {
    assert x >= 0 : "negative";
    return x;
}
```

Lệnh `assert` của Java **thường bị tắt theo mặc định** khi chạy nếu không bật assertion (ví dụ với tùy chọn JVM `-ea`). Một công cụ ký hiệu có thể xem biểu thức `x >= 0` là điều kiện cần chứng minh, nhưng bài kiểm thử tái hiện dựa vào `AssertionError` phải xác định **assertion đã bật**. Không nên mô tả `normalize(-1)` là “luôn ném” mà bỏ qua cấu hình này.

Trong JUnit, các phép `assertEquals`, `assertThrows` của bộ kiểm thử chạy như lời gọi kiểm tra của framework, không phụ thuộc cơ chế bật/tắt từ khóa `assert` Java theo cách trên.

### Ví dụ về hợp đồng bảo mật

Xem mã cố ý có điều kiện phân quyền thiếu chặt:

```java
static boolean canDelete(boolean isAdmin, boolean isOwner) {
    return isAdmin || isOwner;
}
```

Nếu yêu cầu nghiệp vụ là **“chỉ quản trị viên được xóa”**, công cụ kiểm tra thuộc tính:

\[
canDelete\Longrightarrow isAdmin.
\]

Để tìm vi phạm, giải:

\[
(isAdmin\lor isOwner)\land\neg isAdmin.
\]

Nghiệm `isAdmin=false`, `isOwner=true` là phản ví dụ đối với **yêu cầu đã nêu**. Nhưng nếu chính sách thật cho phép chủ sở hữu xóa, đó **không phải bug**. Công cụ chỉ có thể đánh giá đúng khi **đặc tả `P` đúng với ý định hệ thống**. Đầu vào tái hiện giúp xác định hành vi; con người cần xác nhận hợp đồng.

## 12. Vì sao có phản ví dụ giả?

Một **spurious counterexample** là trường hợp mô hình cho phép đường vi phạm nhưng **không có hành vi cụ thể tương ứng trong phạm vi chương trình thực**. Nó có thể xuất hiện do:

- **Hợp trạng thái quá sớm:** một miền trừu tượng gộp giá trị từ các nhánh, sinh tổ hợp không thể xảy ra.
- **Bỏ mất quan hệ giữa các biến:** công cụ biết `x` và `y` đều trong khoảng nào đó nhưng không giữ ràng buộc `x == y`.
- **Mô hình thư viện quá rộng:** công cụ giả định một phương thức có thể trả `null` dù hợp đồng được bảo đảm trả non-null.
- **Không mô hình hóa alias hoặc heap chính xác:** mô hình cho hai tham chiếu độc lập khi thực tế chúng cùng đối tượng, hoặc ngược lại.
- **Mã hóa khác ngữ nghĩa Java:** bỏ qua tràn `int`, khác biệt Unicode, unboxing, ngoại lệ hoặc thứ tự đánh giá.
- **Ràng buộc môi trường không đủ:** solver gán một trạng thái không thể được tạo ra qua API công khai hoặc không phù hợp cấu hình.

### Một ví dụ mất tương quan

```java
static boolean impossible(int x) {
    int y = x;
    return x != y;
}
```

Không có phép ghi nào giữa `y=x` và `x!=y`. Kết quả luôn là `false`. Nếu một phân tích chỉ lưu các khoảng độc lập cho `x` và `y`, nó có thể coi cặp `x=0`, `y=1` là khả dĩ và báo “nhánh true có thể xảy ra”. Đây là **trạng thái giả** vì nó vi phạm phép gán `y=x`.

Một mô hình ký hiệu **giữ phương trình `y=x`** sẽ đưa điều kiện:

\[
y=x\land x\ne y,
\]

nên nhận `UNSAT`. Sự khác biệt minh họa giá trị của phân tích giữ quan hệ và việc **kiểm tra lại phản ví dụ trên đường thực**.

### Cách xử lý phản ví dụ giả

1. Đọc **đường đi** và mô hình đầy đủ, không chỉ một con số đầu vào.
2. Thử tái hiện trên đúng mã và môi trường được báo.
3. Tìm ràng buộc bị mất: quan hệ biến, điều kiện nhánh, hợp đồng thư viện, trạng thái heap.
4. Nếu có thể, **tinh chỉnh mô hình** và giải lại (*refinement*).
5. Ghi rõ lý do khi phân loại false positive; không bỏ qua toàn bộ loại cảnh báo vì một ví dụ sai.

Trong các phương pháp như **counterexample-guided abstraction refinement (CEGAR)**, vòng lặp khái quát là: phân tích bằng mô hình trừu tượng → lấy phản ví dụ → kiểm tra tính khả thi → nếu giả thì tinh chỉnh mô hình → phân tích lại. CEGAR là một khuôn khổ kỹ thuật; không phải mọi công cụ Java đều sử dụng nó.

## 13. Không phải mọi đường đi đều giải được: giới hạn thực tế

Thực thi ký hiệu tăng khả năng tạo phản ví dụ có bằng chứng, nhưng phải đối mặt nhiều khó khăn:

| Giới hạn | Nguyên nhân | Tác động khi tái hiện |
|---|---|---|
| **Path explosion** | Nhiều `if`, vòng lặp, lời gọi làm số đường đi tăng nhanh | Công cụ có thể chỉ duyệt một phần đường |
| **Vòng lặp không bị chặn** | Không thể mở rộng mọi số lần lặp | Dùng giới hạn unroll, summary hoặc invariant; phản ví dụ chỉ thuộc phạm vi xét |
| **Thư viện, native, reflection** | Không có mã hoặc semantics đầy đủ | Phải dùng mô hình/tóm tắt; có nguy cơ sai |
| **Heap, alias, đối tượng lớn** | Nhiều cấu trúc và quan hệ tham chiếu | Model khó chuyển thành trạng thái Java tạo được |
| **Concurrency** | Lịch thread, memory model, race | Một bộ giá trị đầu vào chưa đủ tái hiện |
| **Chuỗi, regex, số thực** | Lý thuyết solver phức tạp | Có thể trả UNKNOWN hoặc tốn tài nguyên |
| **Môi trường bên ngoài** | File, database, mạng, thời gian | Cần fixture và cấu hình tái hiện |

**Không tìm thấy phản ví dụ trong giới hạn đã duyệt không đồng nghĩa đã chứng minh tính đúng đắn.** Khi chỉ duyệt các đường có tối đa `k` vòng lặp, nên báo phạm vi “bounded” thay vì kết luận cho mọi lần chạy.

### Symbolic execution và concolic execution

**Thực thi ký hiệu thuần** biểu diễn đầu vào bằng ký hiệu và duyệt các ràng buộc đường đi. **Concolic execution (concrete + symbolic)** vừa chạy một đầu vào cụ thể, vừa theo dõi biểu thức ký hiệu; sau đó thay đổi một điều kiện nhánh và dùng solver sinh đầu vào mới để khám phá đường đi khác.

Ví dụ với `Pricing.costPerUnit`:

1. Bắt đầu `request=2`, chạy tới phép chia an toàn.
2. Ghi các điều kiện nhánh và biểu thức `request-1`.
3. Tìm đầu vào khác hướng đến trạng thái `divisor=0`.
4. Solver đề xuất `request=1`.
5. Chạy lại với `1` để kiểm tra `ArithmeticException`.

Đây là minh họa quy trình; một concolic engine thực tế còn cần chiến lược khám phá, quản lý đường đi, tóm tắt thư viện và giới hạn thời gian.

## 14. Quy trình từ một cảnh báo đến phản ví dụ tái hiện được

Một quy trình thực dụng khi triage cảnh báo từ công cụ phân tích tĩnh Java:

**Bước 1 — xác định thuộc tính.** Cảnh báo liên quan null dereference, out-of-bounds, chia cho 0, cast, resource leak hay một chính sách bảo mật? Viết rõ điều kiện được xem là vi phạm.

**Bước 2 — tìm điểm vào và phạm vi.** Đây là lời gọi phương thức trực tiếp, controller nhận request, luồng xử lý nền, hay nhánh xảy ra sau nhiều lời gọi?

**Bước 3 — dựng đường đi và ràng buộc.** Ghi các điều kiện `if`, `switch`, vòng lặp, điều kiện `null` và các công thức dữ liệu; đừng quên những nhánh `return` sớm chặn đường đến lỗi.

**Bước 4 — tìm mô hình.** Với bài toán có nghiệm, lấy một đầu vào hoặc trạng thái ứng viên. Phân biệt SAT, UNSAT, UNKNOWN; ghi lại giả định về solver và phạm vi khám phá.

**Bước 5 — cụ thể hóa.** Biến mô hình thành giá trị Java, đối tượng, mảng, chuỗi, file, dữ liệu database, cấu hình và trình tự gọi có thể tạo được.

**Bước 6 — chạy để xác nhận.** Thêm một kiểm thử tái hiện, quan sát exception, giá trị trả về hoặc vi phạm hậu điều kiện; giữ đúng phiên bản mã và môi trường.

**Bước 7 — tối giản phản ví dụ.** Khi có nhiều dữ liệu, thử thu gọn giá trị, số thao tác và trạng thái liên quan mà vẫn giữ lỗi. Một phản ví dụ tối giản giúp đọc đường đi và tìm nguyên nhân.

**Bước 8 — xác nhận chính sách và sửa.** Phản ví dụ chứng minh hành vi, nhưng sửa gì còn tùy đặc tả. Thêm test cho kết quả **mong muốn**, sửa code, và chạy lại kiểm thử/phân tích.

**Bước 9 — báo cáo đúng mức chắc chắn.** Phân loại true positive có thể tái hiện, false positive do mô hình, chưa đủ dữ kiện hoặc cảnh báo chưa kiểm chứng. Với vấn đề bảo mật, tránh đưa dữ liệu thật hoặc thông tin nhạy cảm vào báo cáo công khai.

### Mẫu báo cáo ngắn

```text
ID cảnh báo:      <rule hoặc finding>
Thuộc tính:       <điều phải luôn đúng>
Điểm lỗi:         <phương thức, dòng, phiên bản mã>
Điểm vào:         <API/lời gọi và điều kiện tiền đề>
Đường đi:         <các nhánh đúng/sai, vòng lặp>
Path condition:   <biểu thức logic>
Error condition:  <điều kiện vi phạm>
Solver/model:     <SAT/UNSAT/UNKNOWN; giá trị nếu SAT>
Trạng thái:       <heap/database/file/config/lịch thread nếu cần>
Tái hiện:         <mã test hoặc các bước cụ thể>
Kết quả quan sát: <exception/giá trị/hành vi>
Kết luận:         <đã xác nhận/chưa xác nhận/false positive>
Đề xuất:          <sửa theo hợp đồng, test hồi quy>
```

Trong IDE, người phát triển có thể đi từ cảnh báo tới phương thức liên quan. Trong build hoặc CI, việc giữ mô hình, commit, fixture và một ca kiểm thử hồi quy giúp nhóm khác xác nhận sự cố và tránh lỗi quay lại. Không nên lấy riêng **severity** làm bằng chứng rằng đã tồn tại một đầu vào tái hiện cụ thể.

## 15. Bài tập tự kiểm tra

Các bài sau dùng ngữ nghĩa Java và giả định đoạn mã thuộc một lớp hợp lệ. Hãy xác định đường đi, ràng buộc, đầu vào tái hiện hoặc lý do không tồn tại phản ví dụ.

### Bài A — Chia cho 0 sau nhánh bảo vệ

```java
static int a(int n) {
    if (n < 2) {
        return -1;
    }
    return 10 / (n - 2);
}
```

Hỏi: với đường qua phép chia, điều kiện nào cần đúng? Có đầu vào khiến phép chia cho 0 không?

### Bài B — Không có nghiệm

```java
static boolean b(int n) {
    if (n > 100) {
        return n < 0;
    }
    return false;
}
```

Hỏi: có đầu vào nào để phương thức trả `true` không?

### Bài C — Phản ví dụ cần hai tham số

```java
static int c(String text, boolean skip) {
    if (text == null && skip) {
        return 0;
    }
    return text.length();
}
```

Hỏi: nêu bộ đầu vào khiến `NullPointerException` xảy ra.

### Bài D — Tràn số Java

```java
static boolean d(int x) {
    return x + 1 < x;
}
```

Hỏi: có đầu vào nào làm kết quả `true` không? Vì sao mô hình số nguyên toán học có thể trả kết quả khác?

### Bài E — Trạng thái heap là đầu vào

```java
static String e(java.util.List<String> names) {
    return names.get(0);
}
```

Hỏi: ngoài việc `names != null`, cần trạng thái nào để có `IndexOutOfBoundsException`? Gợi ý một ca tái hiện.

### Bài F — Chứng minh một nhánh không thể tới

```java
static boolean f(int x) {
    int y = x + 1;
    if (x > 0 && x < 10) {
        return y == 0;
    }
    return false;
}
```

Hỏi: với điều kiện đường đi `1 <= x <= 9`, có đầu vào nào khiến `y==0` không? Có cần xét overflow ở phạm vi này không?

### Bài G — SAT chưa phải tái hiện hoàn chỉnh

Một công cụ báo “`cache.get(key)` có thể trả `null`” và mô hình SAT ghi `key="A"`. Ở runtime cache chỉ được nạp trong bước khởi tạo, nhưng công cụ bỏ qua bước này. Cần thu thập thêm thông tin gì để xác nhận cảnh báo?

### Bài H — Chọn kết luận phù hợp

Solver trả `UNKNOWN` sau khi phân tích 30 đường đi; chưa có test nào tái hiện lỗi. Có được kết luận “không có bug” hay “bug chắc chắn tồn tại” không? Nên làm gì tiếp?

### Bài I — Phân biệt phản ví dụ và đặc tả

Với `canDelete(isAdmin, isOwner)` ở phần 11, nếu chính sách cho phép **quản trị viên hoặc chủ sở hữu** xóa, bộ giá trị `(false,true)` còn là phản ví dụ của chính sách thật không?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | Đến phép chia cần `n >= 2`; mẫu số 0 khi `n - 2 == 0`, nên **`n=2`** là phản ví dụ và gây `ArithmeticException`. |
| **B** | **Không**. Đường trả true yêu cầu `n>100 \land n<0`, vô nghiệm. `UNSAT` cho đường này không tự chứng minh thuộc tính khác của chương trình. |
| **C** | **`(text=null, skip=false)`**. Vì nhánh trả về sớm chỉ chạy khi cả `text==null` và `skip==true`. |
| **D** | **`x=Integer.MAX_VALUE`**. Trong `int` Java, cộng 1 gây tràn về `Integer.MIN_VALUE`; với `\mathbb Z` không tràn, `x+1<x` không có nghiệm. |
| **E** | Cần một danh sách **không null nhưng rỗng**. Ví dụ `e(new java.util.ArrayList<>())` gây `IndexOutOfBoundsException`. |
| **F** | **Không** trong đường đã chọn: `x` từ 1 đến 9 nên `y` từ 2 đến 10, không bằng 0. Không có overflow trong khoảng số này. |
| **G** | Phải biết trạng thái cache tại điểm gọi, cách khởi tạo, các thay đổi trước đó, môi trường, đường đi tới `get` và liệu `key="A"` có thể thiếu thật không. Mô hình SAT của riêng `key` chưa đủ. |
| **H** | **Không kết luận cả hai hướng**. UNKNOWN là chưa giải quyết; cần tăng hoặc điều chỉnh phạm vi, kiểm tra mô hình, bổ sung ràng buộc/kiểm thử, hoặc đánh giá thủ công các đường quan trọng. |
| **I** | **Không**. Đầu vào đó vẫn làm hàm trả true, nhưng phù hợp với chính sách mới. Phản ví dụ chỉ có nghĩa khi so với **thuộc tính cần chứng minh**. |

## 16. Checklist trước khi đóng một cảnh báo có phản ví dụ

- **Đặc tả đã rõ chưa?** Điều gì bị xem là lỗi và điều gì được phép?
- **Đường đi đã được mô tả chưa?** Có đủ điều kiện nhánh, `return` sớm, vòng lặp và điều kiện ngoại lệ không?
- **Bộ giải thực sự trả gì?** SAT, UNSAT hay UNKNOWN; ràng buộc được giải ở phạm vi nào?
- **Mô hình có đúng ngữ nghĩa Java không?** Bit width, overflow, nullness, mảng, heap, chuỗi, lời gọi thư viện và thứ tự đánh giá.
- **Đầu vào có thể dựng lại không?** Giá trị tham số, cấu trúc đối tượng, trạng thái database/cache/file, phiên bản mã, cấu hình.
- **Có kiểm thử tái hiện trên JVM thật không?** Kết quả quan sát có đúng điểm và loại vi phạm mà rule nêu không?
- **Có khả năng phản ví dụ giả không?** Mô hình có bỏ mất quan hệ, alias hoặc tiền điều kiện môi trường?
- **Đã có test cho hành vi mong muốn sau sửa chưa?** Không chỉ duy trì test chứng minh bug cũ.
- **Báo cáo có thể chuyển giao không?** Người khác cần đủ bằng chứng để lặp lại và đánh giá mà không dựa vào máy của người viết.

**Ghi nhớ:** phản ví dụ tốt trong thực thi ký hiệu là **cầu nối từ cảnh báo tĩnh đến hành vi kiểm chứng được**: một đường đi, tập ràng buộc, mô hình đầu vào và phép tái hiện tương ứng. `SAT` cung cấp ứng viên lỗi **trong mô hình**, `UNSAT` bác bỏ ràng buộc **đã xét**, còn `UNKNOWN` không cho kết luận. Muốn xác nhận lỗi Java hoặc rủi ro bảo mật thực sự, phải giữ đúng ngữ nghĩa và trạng thái môi trường, tái hiện trên mã thật, rồi đối chiếu với yêu cầu hệ thống.
