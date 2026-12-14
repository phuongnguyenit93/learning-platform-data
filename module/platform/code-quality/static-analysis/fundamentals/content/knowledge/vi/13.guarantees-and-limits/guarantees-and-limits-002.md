# Soundness và completeness đối với bài toán phát hiện vi phạm đã xác định

## Mục tiêu học tập

Sau bài học, bạn có thể:

- **Xác định chính xác bài toán phát hiện vi phạm** trước khi hỏi một công cụ phân tích tĩnh có *sound* hay *complete* hay không.
- Phân biệt **soundness của kết luận an toàn**, **soundness của cảnh báo đã xác nhận**, **soundness của phép xấp xỉ ngữ nghĩa** và **completeness đối với tập vi phạm**. Biết rằng các tài liệu có thể dùng các thuật ngữ này theo những chiều khác nhau.
- Biểu diễn tập lỗi thật, tập cảnh báo, **false positive** và **false negative** bằng quan hệ tập hợp; tính *precision* và *recall* theo một quy ước tường minh.
- Giải thích tại sao phân tích **over-approximation** có thể đưa ra bằng chứng an toàn đáng tin nhưng vẫn cảnh báo dư; tại sao bỏ sót đường đi hoặc giả định sai có thể gây false negative.
- Kiểm tra phản ví dụ bằng ràng buộc đường đi, đầu vào Java cụ thể, ngoại lệ, hành vi thư viện và tiền điều kiện.
- Nhận diện giới hạn do vòng lặp, đệ quy, reflection, dynamic dispatch, bytecode, heap, đồng thời, tài nguyên ngoài và ngân sách thời gian.
- Diễn giải mức bảo đảm của một quy tắc trong **IDE, build và CI** mà không đồng nhất “không có cảnh báo” với “không có lỗi”.

Bài thuộc chương **Bảo đảm và giới hạn** trong mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Phạm vi mô-đun bao gồm nguyên lý phân tích tĩnh mã nguồn và bytecode Java, luồng điều khiển và dữ liệu, diễn giải trừu tượng, nhận diện lỗi/nguy cơ bảo mật, phân biệt false positive, và đưa kiểm tra vào IDE, build, CI.

> **Ý chính:** *Soundness* và *completeness* chỉ có nghĩa khi đã nói rõ **đối tượng được kiểm tra**, **phạm vi chương trình**, **ngữ nghĩa**, **cách hiểu kết quả** và **điều cần chứng minh**. Một công cụ không thể được đánh giá đúng bằng hai nhãn “sound/complete” đặt ngoài ngữ cảnh.

## 1. Trước hết phải xác định: “vi phạm” là gì?

Hãy xét đoạn Java:

```java
final class DivisionService {
    static int divide(int numerator, int denominator) {
        return numerator / denominator;
    }
}
```

Nếu bài toán là **“có đầu vào nào khiến phép chia nguyên gây `ArithmeticException` vì mẫu số bằng 0 không?”**, câu trả lời là có: `divide(10, 0)`.

Nhưng nếu bài toán đổi thành **“có thể xảy ra `NullPointerException` do một receiver null trong phương thức không?”**, thì đoạn code không có receiver tham chiếu cần dereference theo nghĩa đó. Cùng một chương trình nhưng hai **thuộc tính cần kiểm tra** khác nhau dẫn đến hai kết luận khác nhau.

Một bài toán phát hiện được xác định đủ rõ cần nêu ít nhất:

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Chương trình** `P` | Chính xác mã và artifact nào? | Bản build chứa `DivisionService` |
| **Điểm vào và môi trường** `I` | Những lời gọi và đầu vào nào được phép xét? | Mọi cặp giá trị `int`, hoặc chỉ mẫu số khác 0 |
| **Ngữ nghĩa** `Sem` | Java phiên bản nào, loại số nào, ngoại lệ và thư viện nào? | Phép chia `int` theo ngữ nghĩa JVM |
| **Thuộc tính** `Q` | Điều gì phải luôn đúng? | Không thực hiện phép chia nguyên với mẫu số 0 |
| **Vị trí/phạm vi** | Kiểm tra một biểu thức, phương thức, module hay đường gọi? | Phương thức `divide` và các caller được xét |
| **Tiêu chí vi phạm** | Cần đường đi khả thi, đầu vào cụ thể hay chỉ một mẫu cú pháp? | Có lần chạy thực hiện `/ 0` |

Ký hiệu một **trường hợp đánh giá** là `u=(P,I,Sem,Q)`. Với một công cụ chuyên biệt, `Q` có thể cố định, nhưng mỗi chương trình và cấu hình đầu vào vẫn tạo một trường hợp khác nhau.

### Tiền điều kiện thay đổi tập vi phạm

```java
static int safeWhenNonZero(int value) {
    return 100 / value;
}
```

- Nếu `value` **có thể là 0**, phương thức có đường gây chia cho 0.
- Nếu một hợp đồng **được bảo đảm và được kiểm tra ở ranh giới** yêu cầu `value != 0`, đường đó nằm ngoài tập đầu vào hợp lệ của bài toán có tiền điều kiện.
- Nếu chỉ **giả định** caller sẽ không truyền 0 nhưng một caller thực tế vẫn truyền, kết luận an toàn không còn đúng cho toàn ứng dụng.

Vì vậy, phải hỏi **thuộc tính đúng với tất cả đầu vào Java hợp lệ, hay chỉ với đầu vào hợp đồng cho phép?** Tranh luận về true/false positive thường bắt đầu từ sự khác biệt ấy.

## 2. Tập lỗi thật và tập cảnh báo: một quy ước rõ ràng

Giả sử ta đã chốt một tập hữu hạn hoặc xác định được của các **trường hợp kiểm tra** `U`. Đặt:

- `D \subseteq U`: những trường hợp **thực sự có vi phạm** thuộc tính `Q`, theo ngữ nghĩa và đầu vào cho phép.
- `A \subseteq U`: những trường hợp **công cụ phát cảnh báo vi phạm**.

Ta chia các trường hợp thành bốn nhóm:

\[
\begin{aligned}
TP &= A\cap D,\\
FP &= A\setminus D,\\
FN &= D\setminus A,\\
TN &= U\setminus(A\cup D).
\end{aligned}
\]

| Kết quả thực | Công cụ có cảnh báo | Công cụ không cảnh báo |
|---|---|---|
| **Có vi phạm theo `Q`** | **True positive (TP)** | **False negative (FN)** |
| **Không có vi phạm theo `Q`** | **False positive (FP)** | **True negative (TN)** |

Ở đây, `A` chỉ chứa **cảnh báo được công bố**, không phải mọi khả năng mà công cụ từng ghi nhận nội bộ. Một kết quả “không chạy được”, “UNKNOWN” hoặc “timeout” **không tự động là TN**; cần quy ước riêng cho trạng thái chưa xác định.

### Hai tính chất hình thức theo quy ước của bài này

Nếu xét **chỉ bộ báo cáo vi phạm** (*finding detector*):

1. **Mọi cảnh báo đều đúng** (*sound alarms*, không có FP):

   \[
   A\subseteq D.
   \]

2. **Mọi vi phạm thật đều được cảnh báo** (*complete detection*, không có FN):

   \[
   D\subseteq A.
   \]

Nếu **cả hai** đúng thì `A=D`. Đây là bộ phát hiện vừa không báo dư, vừa không bỏ sót trên tập `U` đã định nghĩa.

**Cảnh báo về thuật ngữ:** Một số tài liệu về **static verification** gọi *soundness* là tính chất **không bỏ sót hành vi lỗi khi chứng minh an toàn** — gần với `D\subseteq A` nếu công cụ gắn “possible error” cho mọi trường hợp chưa chứng minh an toàn. Vì vậy, không nên phát biểu “soundness luôn có nghĩa không FP” hoặc “soundness luôn có nghĩa không FN” mà không nói đang xét **mệnh đề nào**. Phần tiếp theo tách các chiều này ra rõ ràng.

## 3. Soundness của chứng minh an toàn khác soundness của cảnh báo

Hãy phân biệt hai loại **kết luận** mà một bộ phân tích có thể đưa ra:

**Kết luận an toàn:**

> “Không tồn tại lần chạy hợp lệ nào vi phạm thuộc tính `Q` trong phạm vi đã xét.”

**Kết luận có lỗi:**

> “Tồn tại ít nhất một lần chạy hợp lệ vi phạm `Q`.”

Hai kết luận có **lượng từ logic khác nhau**:

\[
\mathrm{Safe}(P,Q)
\iff
\forall t\in\mathrm{Runs}(P,I),\ Q(t),
\]

\[
\mathrm{Violation}(P,Q)
\iff
\exists t\in\mathrm{Runs}(P,I),\ \neg Q(t).
\]

Một bộ **chứng minh an toàn sound** chỉ đưa nhãn SAFE khi mệnh đề phổ quát phía trên thật sự đúng. Nó có thể không chứng minh được nhiều chương trình an toàn và báo MAYBE/UNKNOWN, nhưng **không được cấp nhãn SAFE sai**.

Một bộ **báo lỗi có phản ví dụ sound** chỉ khẳng định lỗi khi đã có đường chạy và dữ liệu thực sự làm sai `Q`. Nó có thể bỏ sót nhiều lỗi nếu không tìm đủ phản ví dụ, nhưng những trường hợp đã khẳng định là lỗi phải đúng.

| Phát biểu bảo đảm | Công cụ không được làm gì? | Có thể còn hạn chế gì? |
|---|---|---|
| **Sound safety proof** | Ghi SAFE cho một trường hợp thực sự có lỗi | Có thể trả UNKNOWN cho chương trình an toàn |
| **Sound confirmed bug report** | Ghi BUG-CONFIRMED cho một trường hợp không có lỗi | Có thể không tìm thấy mọi lỗi |
| **Complete violation detection** | Bỏ sót một trường hợp có lỗi thuộc phạm vi `U` | Có thể phát cảnh báo “possible” không thể tái hiện |
| **Complete safety proving** theo một hệ chứng minh | Bỏ qua một mệnh đề an toàn đúng thuộc lớp bài toán và ngôn ngữ đã quy định | Có thể không đạt được cho mọi chương trình Java tổng quát |

**Không có mâu thuẫn** khi một công cụ bảo thủ tự nhận *sound* đối với kết luận SAFE nhưng vẫn có false positive nếu mọi trường hợp chưa chứng minh được an toàn được đưa thành cảnh báo “possible problem”.

### Ba trạng thái thường hữu ích hơn hai nhãn

```text
                 Kết quả phân tích
                        |
          +-------------+--------------+
          |             |              |
         SAFE        UNSAFE           UNKNOWN
   đã chứng minh   phản ví dụ thực   chưa chứng minh
   thuộc tính Q    đã xác thực Q     được cả hai
```

Trong nhiều hệ thống thực tế, nhãn **UNSAFE** có thể mới chỉ là **counterexample trong mô hình trừu tượng**, chưa phải phản ví dụ thực. Vì vậy cần xem hợp đồng kết quả của công cụ: `UNSAFE` là **lỗi đã tái hiện** hay chỉ là **nguy cơ cần kiểm chứng**?

## 4. Over-approximation: vì sao chứng minh an toàn có thể sound mà vẫn cảnh báo dư?

Trong diễn giải trừu tượng, ta thường không lưu chính xác mọi trạng thái có thể đạt được `R`. Thay vào đó, công cụ tính một mô tả trừu tượng `a^\#` và hàm cụ thể hóa `\gamma` sao cho:

\[
R\subseteq \gamma(a^\#).
\]

Đây là **xấp xỉ trên** (*over-approximation*): chứa toàn bộ trạng thái thực trong mô hình và có thể thêm trạng thái **không thể đạt được**.

Gọi `Bad` là tập trạng thái vi phạm. Khi:

\[
\gamma(a^\#)\cap Bad=\varnothing,
\]

thì vì `R\subseteq\gamma(a^\#)`, ta suy ra:

\[
R\cap Bad=\varnothing.
\]

Đó là một **chứng minh an toàn** hợp lệ, miễn mô hình và các phép chuyển trừu tượng thật sự sound với ngữ nghĩa đã cam kết.

Nhưng nếu:

\[
\gamma(a^\#)\cap Bad\ne\varnothing,
\]

ta **chưa thể kết luận** `R\cap Bad` khác rỗng. Có thể chỉ những trạng thái **ảo do xấp xỉ** đi vào vùng `Bad`.

### Ví dụ Java: gộp nhánh làm xuất hiện giá trị không thể có

```java
static int safeCheck(boolean flag) {
    int x;
    if (flag) {
        x = -2;
    } else {
        x = 0;
    }

    int y = x + 1;
    if (y == 0) {
        throw new IllegalStateException("Impossible");
    }
    return y;
}
```

**Giá trị thực:** `x\in\{-2,0\}` nên `y\in\{-1,1\}`. Không lần chạy nào có `y==0`. Mọi phép tính ở đây đều nhỏ, không phát sinh overflow.

Nếu dùng **miền dấu** và hợp hai nhánh quá sớm:

```text
  nhánh true:  x = NEG
  nhánh false: x = ZERO
                 |
                 v
          x = NON_POS
                 |
             y = x + 1
                 |
             y = TOP
                 |
           y == 0 ?
          "có thể"
```

Lý do: `NON_POS` còn chứa `x=-1`, dù chương trình thực không sinh ra -1. Khi cộng 1, giá trị ảo này tạo `y=0` trong mô hình. Nếu công cụ báo “possible exceptional path”, đây có thể là **false positive**, không phải chứng cứ rằng phân tích **unsound**.

**Độ chính xác (*precision*)** nói về mức trạng thái thừa trong xấp xỉ; **soundness** nói về việc có bỏ mất trạng thái thực hay không. Hai thuộc tính khác nhau.

## 5. Under-approximation và những nguyên nhân bỏ sót vi phạm

Một cách tìm lỗi là khám phá **một số** đường đi khả thi, chạy thử hoặc giải ràng buộc để có phản ví dụ. Nếu các đường được khám phá là thật và việc đánh giá thuộc tính đúng, mỗi phản ví dụ có thể **đáng tin**. Nhưng **không tìm thấy phản ví dụ trong phần đã khám phá** không chứng minh phần còn lại an toàn.

Giả sử công cụ mới khám phá tập trạng thái `T`, với:

\[
T\subseteq R.
\]

Nếu `T\cap Bad\ne\varnothing`, ta có một ứng viên lỗi thật để tái hiện. Nếu `T\cap Bad=\varnothing`, vẫn có thể tồn tại lỗi trong `R\setminus T`. Đây là bản chất **bỏ sót do under-approximation**.

### Ví dụ: đường lỗi nằm trong callee không được mô hình

```java
final class Formatter {
    static String normalize(String value) {
        return value == null ? null : value.strip();
    }
}

final class Caller {
    static int length(String raw) {
        String normalized = Formatter.normalize(raw);
        return normalized.length();
    }
}
```

Đường thực `Caller.length(null)` gây `NullPointerException` ở `normalized.length()`. Nếu phân tích chỉ phương thức `Caller.length` nhưng **giả định không có bằng chứng rằng `Formatter.normalize` luôn trả non-null**, nó có thể gắn NON_NULL cho `normalized` và bỏ sót lỗi.

Một bộ phân tích bảo thủ hơn có thể dùng trạng thái MAYBE_NULL cho kết quả của callee chưa biết, dù phải chấp nhận cảnh báo dư ở những trường hợp callee thật sự luôn trả non-null.

**Nhấn mạnh:** Không phải mọi công cụ chỉ phân tích nội phương thức đều có false negative trong ví dụ; kết quả cụ thể phụ thuộc hợp đồng/summary mà công cụ sử dụng. Ví dụ chứng minh **cách một giả định sai có thể gây FN**, không gán lỗi cho một sản phẩm cụ thể.

### Bỏ sót điểm vào cũng là bỏ sót đường lỗi

Trong ứng dụng Java dùng framework, entry point không chỉ là `main`. Controller, listener, scheduler, callback, reflection và service provider có thể tạo đường gọi runtime. Nếu “whole-program analysis” chỉ xem lời gọi đạt tới từ `main` mà **bỏ qua các entry point hợp lệ**, nó có thể kết luận sai rằng một phương thức nguy hiểm không thể tới.

## 6. Ví dụ phân biệt một cảnh báo đúng và một cảnh báo sai

### Ví dụ A — Cảnh báo có đường lỗi thật

```java
static int actuallyUnsafe(boolean enabled, String text) {
    if (enabled) {
        return text.length();
    }
    return 0;
}
```

Với `enabled=true`, `text=null`, biểu thức `text.length()` gây `NullPointerException`. Có **đầu vào cụ thể** và **đường điều khiển khả thi**, nên báo “possible null dereference” ở câu lệnh đó là đúng trong phạm vi mọi giá trị tham số.

Nếu thử riêng `actuallyUnsafe(false, null)` và không có lỗi, điều đó **không** chứng minh cảnh báo là false positive: cảnh báo “possible” chỉ yêu cầu **tồn tại một** đường lỗi.

### Ví dụ B — Cảnh báo do mất quan hệ nhánh

```java
static int actuallySafe(boolean flag) {
    String value = flag ? null : "ready";

    if (flag) {
        return 0;
    }
    return value.length();
}
```

Nếu `flag=true`, phương thức trả 0 trước khi dereference. Nếu `flag=false`, `value="ready"`, `length()` trả 5. Vì vậy **không có NPE do receiver null ở lời gọi `length`**.

Một phân tích không giữ tương quan giữa hai lần sử dụng `flag` có thể chỉ thấy `value=MAYBE_NULL` trước lời gọi và báo NPE. Đây là **false positive** đối với thuộc tính và chương trình đã nêu.

### Ví dụ C — Kiểm tra null có thể chưa bảo đảm trong concurrency

```java
final class SharedText {
    volatile String value = "ready";

    int lengthIfPresent() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }

    void clear() {
        value = null;
    }
}
```

Nếu luồng khác gọi `clear()` **giữa hai lần đọc trường** trong `lengthIfPresent()`, lần đọc thứ hai có thể là `null`. `volatile` **không** biến cặp “kiểm tra rồi sử dụng” thành một thao tác nguyên tử.

Một công cụ phân tích **chỉ một luồng** có thể coi mã an toàn dưới giả định tuần tự; kết luận đó **không tự mở rộng** sang môi trường nhiều luồng. Nếu phạm vi công cụ công bố là “single-threaded”, đây là **giới hạn mô hình**, không nhất thiết là vi phạm một bảo đảm mà công cụ chưa từng đưa ra.

## 7. Soundness phụ thuộc đúng ngữ nghĩa Java

Một phép phân tích dùng số nguyên toán học có thể không tương đương ngữ nghĩa `int` Java khi có **tràn số**.

```java
static int crashOnOverflow(int value) {
    if (value != Integer.MAX_VALUE) {
        return 0;
    }

    int wrapped = value + 1;
    if (wrapped < 0) {
        return 10 / 0; // Phép chia sẽ gây ArithmeticException.
    }
    return 1;
}
```

Với `value=Integer.MAX_VALUE`, `wrapped=Integer.MIN_VALUE` trong Java `int`, nên nhánh `wrapped<0` được chọn và xảy ra `ArithmeticException`.

Nếu công cụ **bỏ qua overflow**, nó có thể suy `Integer.MAX_VALUE+1` lớn hơn 0 và đánh dấu đường lỗi là bất khả thi. Đó là nguy cơ **false negative** đối với thuộc tính “không chia nguyên cho 0”.

Một số chi tiết ngữ nghĩa cần mô hình phù hợp:

| Thành phần Java | Nguy cơ khi mô hình sai |
|---|---|
| `int`/`long`, signedness, overflow | Bỏ sót hoặc dựng sai nhánh so sánh và lỗi số học |
| `float`/`double` | NaN, vô cực, âm 0, làm tròn khác số thực toán học |
| Unboxing wrapper | `Integer` có thể `null` gây NPE khi chuyển về `int` |
| Đánh giá ngắn mạch | `&&`, `||` chỉ đánh giá toán hạng phải khi cần |
| Thứ tự đánh giá | Tác dụng phụ và ngoại lệ phụ thuộc thứ tự thực thi |
| Mảng và trường | Alias, chỉ số, `null`, heap và cập nhật từ callee |
| Lời gọi động | Interface, override, reflection, proxy và class loading |
| Đồng thời | Happens-before, visibility, race và interleaving |
| Ngoại lệ và `finally` | Đường thoát khác đường trả về bình thường |

Một công cụ có thể **sound với mô hình số nguyên vô hạn** nhưng **không sound với ngữ nghĩa `int` Java** cho một quy tắc cụ thể. Mức bảo đảm phải gắn với **mô hình được công bố**, không chỉ tên ngôn ngữ.

## 8. Một ca tái hiện là bằng chứng mạnh; một ràng buộc SAT vẫn cần kiểm tra

Thực thi ký hiệu thường đặt:

\[
PC \land \neg Q,
\]

trong đó `PC` là điều kiện đường đi và `Q` là thuộc tính cần được giữ. Nếu bộ giải trả **SAT**, có một mô hình thỏa **hệ ràng buộc đã mã hóa**; nếu mã hóa đủ chính xác và đầu vào có thể dựng được, mô hình có thể trở thành phản ví dụ runtime.

Ví dụ:

```java
static int divideInRange(int n) {
    if (n < 2 || n > 4) {
        return -1;
    }
    return 20 / (n - 2);
}
```

Đường tới phép chia đòi:

\[
2\le n\le 4.
\]

Điều kiện vi phạm chia cho 0:

\[
n-2=0.
\]

Hệ có nghiệm `n=2`. Gọi `divideInRange(2)` gây `ArithmeticException`. Một ca **JUnit 5** có thể tái hiện hành vi hiện tại:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class DivisionTest {
    @Test
    void demonstratesCurrentDivisionByZero() {
        assertThrows(
            ArithmeticException.class,
            () -> divideInRange(2)
        );
    }

    private static int divideInRange(int n) {
        if (n < 2 || n > 4) {
            return -1;
        }
        return 20 / (n - 2);
    }
}
```

**Cảnh báo về kiểm thử:** test trên xác minh **lỗi hiện tại**, không thay thế test về **hành vi mong muốn sau khi sửa**. Nếu nghiệp vụ yêu cầu từ chối `n==2` bằng một thông báo/ngoại lệ có chủ đích, phải định nghĩa hợp đồng rồi viết kiểm thử hồi quy tương ứng.

### SAT / UNSAT / UNKNOWN không phải ba nhãn bug đơn giản

| Kết quả solver | Cách hiểu đúng |
|---|---|
| **SAT** | Có nghiệm cho **ràng buộc mô hình hóa**; cần xác nhận đường thực khả thi nếu mô hình có xấp xỉ |
| **UNSAT** | Không có nghiệm cho **hệ ràng buộc đang xét**; chưa chứng minh mọi đường khác an toàn |
| **UNKNOWN** | Không thiết lập được kết luận SAT hay UNSAT (do lý thuyết, tài nguyên, timeout…) |

Đối với một **phản ví dụ trừu tượng giả** (*spurious counterexample*), solver có thể trả SAT vì hệ ràng buộc đã quên điều kiện thực. Muốn gọi là lỗi thật phải khôi phục điều kiện, trạng thái heap, hành vi thư viện hoặc tái hiện trên JVM.

## 9. Completeness phải nói rõ đối với tập nào

Giả sử công cụ chỉ phân tích:

- tất cả phương thức **được đạt tới từ một tập entry point `E`**;
- vòng lặp được mở rộng tối đa `k` lần;
- những thư viện có summary được hỗ trợ;
- Java bytecode từ một bản build và cấu hình cố định.

Khi đó phải phân biệt:

1. **Complete trong tập đường đi bị chặn:** nếu tất cả đường của mô hình có độ dài/độ lặp trong giới hạn được kiểm tra, mọi vi phạm thuộc tập đó được phát hiện.
2. **Complete cho một rule đã định nghĩa:** xét đủ mọi trường hợp vi phạm thuộc rule, không phải mọi lỗi phần mềm khác.
3. **Complete cho toàn chương trình thực:** cần bao phủ cả những entry point, đường lặp, hành vi thư viện và môi trường ngoài giới hạn — một tuyên bố mạnh hơn rất nhiều.

### Ví dụ: lỗi chỉ xuất hiện sau nhiều lượt lặp

```java
static int lateFailure() {
    int i = 0;
    while (i < 100) {
        i++;
    }
    return 10 / (100 - i);
}
```

Sau vòng lặp, `i==100` và phép chia gây `ArithmeticException`. Một công cụ chỉ **unroll tối đa 5 vòng rồi bỏ phần còn lại** có thể không nhìn thấy đường đến lỗi. Nếu nó kết luận “SAFE với mọi lần chạy” thì kết luận đó không được hỗ trợ bởi phân tích giới hạn. Nếu nó chỉ báo “không có lỗi trong phần đã duyệt”, đó là một phạm vi hẹp hơn và có thể đúng.

Không nên nhầm **bounded verification** với việc chứng minh thuộc tính cho mọi số vòng lặp. Để xử lý tổng quát có thể cần **bất biến vòng lặp**, tóm tắt, diễn giải trừu tượng hoặc thuật toán kiểm chứng khác.

## 10. Vì sao không thể luôn đồng thời sound và complete cho mọi chương trình?

Java có đệ quy, vòng lặp, cấp phát động, thư viện và môi trường có thể khiến tập hành vi không bị chặn. Những bài toán chương trình tổng quát như:

> “Liệu có một đầu vào khiến chương trình đạt đến câu lệnh lỗi này không?”

có thể mã hóa các vấn đề bất khả quyết, liên hệ với **bài toán dừng**. Vì vậy không tồn tại một thuật toán tổng quát luôn kết thúc, luôn trả lời đúng **có/không**, và giải được mọi bài toán khả đạt thuộc dạng đủ biểu đạt trên các chương trình tùy ý.

Đây là rào cản đối với những tuyên bố **tuyệt đối, không giới hạn**. Nó **không** có nghĩa:

- không thể có bộ phân tích vừa sound vừa complete cho một **lớp chương trình hữu hạn**;
- không thể chứng minh chính xác một thuộc tính của một phương thức Java cụ thể;
- không thể dùng kiểm chứng mô hình cho hệ trạng thái hữu hạn đã được xây dựng đầy đủ;
- không thể có công cụ thực tế hữu ích nhờ giới hạn phạm vi, xấp xỉ và tập trung vào các rule quan trọng.

### Những cách đánh đổi phổ biến

| Chiến lược | Thường ưu tiên | Chi phí / điểm yếu |
|---|---|---|
| **Over-approximate soundness** | Không bỏ sót trạng thái thực trong mô hình; chứng minh SAFE đáng tin | Có thể có false positive khi xấp xỉ thêm đường |
| **Tìm đường vi phạm và tái hiện** | Cảnh báo có bằng chứng mạnh, giảm false positive | Có thể bỏ sót lỗi ở đường chưa khám phá |
| **Bounded analysis** | Chi phí có giới hạn, hữu ích cho lỗi ngắn | Không tự suy ra kết luận vô hạn từ phạm vi đã chặn |
| **Phân tích heuristic** | Tốc độ và ưu tiên cảnh báo thực dụng | Có thể thiếu bảo đảm hình thức cả hai chiều |
| **Tóm tắt liên phương thức** | Mở rộng qua nhiều module với chi phí kiểm soát được | Độ tin cậy phụ thuộc summary và call graph |

**Đánh đổi có chủ đích là bình thường.** Điều cần tránh là trình bày kết quả của một chiến lược tìm lỗi có phạm vi hữu hạn như một chứng minh an toàn tổng quát.

## 11. Một bảng kiểm thử nhỏ: đo precision và recall

Để minh họa, giả sử ta đã kiểm tra độc lập 8 trường hợp thuộc cùng một rule và cùng một tập điều kiện:

| Trường hợp | Có vi phạm thật? | Công cụ cảnh báo? | Phân loại |
|---|---|---|---|
| C1 | Có | Có | TP |
| C2 | Có | Có | TP |
| C3 | Có | Không | FN |
| C4 | Không | Có | FP |
| C5 | Không | Có | FP |
| C6 | Không | Không | TN |
| C7 | Không | Không | TN |
| C8 | Không | Không | TN |

Ta có `TP=2`, `FP=2`, `FN=1` và `TN=3`.

**Precision** (tỷ lệ cảnh báo đúng trong các cảnh báo được phát):

\[
\mathrm{Precision}
=\frac{TP}{TP+FP}
=\frac{2}{4}=0.50.
\]

**Recall** (tỷ lệ vi phạm thật được phát hiện):

\[
\mathrm{Recall}
=\frac{TP}{TP+FN}
=\frac{2}{3}\approx0.667.
\]

**False positive rate** (tỷ lệ trường hợp không vi phạm nhưng bị cảnh báo):

\[
\mathrm{FPR}=\frac{FP}{FP+TN}
=\frac{2}{5}=0.40.
\]

**False negative rate** (tỷ lệ trường hợp vi phạm bị bỏ sót):

\[
\mathrm{FNR}=\frac{FN}{TP+FN}
=\frac{1}{3}\approx0.333.
\]

Đây chỉ là **số liệu minh họa**; không phải kết quả đo của một công cụ có thật.

### Precision và recall không phải chứng minh hình thức

Một mẫu thử đạt `Recall = 100%` **không chứng minh** tính complete trên mọi chương trình Java. Mẫu có thể không chứa reflection, data race, integer overflow hoặc các đường interprocedural phức tạp. Ngược lại, một tỷ lệ FP cao trên một dataset có thể phản ánh **đặc thù dữ liệu và chính sách gắn nhãn**, không tự chứng minh mọi rule của công cụ đều kém.

Khi đánh giá thực nghiệm, phải định nghĩa **đơn vị đếm**: chương trình, vị trí cảnh báo, đường đi hay từng trường hợp đầu vào. Một vị trí code có thể phát nhiều cảnh báo hoặc nhiều đầu vào tạo cùng bug; không được cộng lẫn các đơn vị.

**Chú ý:** `TN` rất khó đếm nếu không biết đầy đủ những vị trí/trường hợp mà rule đã kiểm tra và **ground truth** của chúng. “Không có alert trong repository” không cho biết số TN.

## 12. Một cảnh báo đúng quy tắc có thể không đồng nghĩa lỗi nghiệp vụ

Giả sử một rule mang tên **UNUSED_ASSIGNMENT** đánh dấu giá trị gán vào biến không bao giờ được đọc:

```java
static int sample() {
    int status = 0;
    status = 1;
    return status;
}
```

Giá trị `0` từ lần gán đầu không được đọc trước khi bị ghi đè. Nếu rule định nghĩa “phát hiện dead store”, đây là **vi phạm đúng quy tắc**. Nhưng nó không nhất thiết tạo lỗi chức năng hay rủi ro bảo mật.

Ngược lại, nếu mục tiêu là **“phát hiện tất cả bug gây sai kết quả nghiệp vụ”**, rule dead store chỉ là một tín hiệu nhỏ, không thể coi các kết quả không cảnh báo là bằng chứng chương trình đúng.

### Tầng chính sách quan trọng

Một tổ chức có thể phân loại:

- **Vi phạm quy ước:** tên biến, style, tài liệu hóa.
- **Code smell / khả năng bảo trì:** dead store, lặp logic, điều kiện dư.
- **Nguy cơ lỗi thực thi:** null dereference, array bounds, chia cho 0.
- **Vi phạm chính sách bảo mật:** dữ liệu không tin cậy đi vào sink không an toàn theo mô hình cụ thể.
- **Vi phạm hợp đồng nghiệp vụ:** đầu ra hoặc quyền truy cập không đúng đặc tả.

Các nhóm không tương đương. **Soundness đối với việc phát hiện vi phạm rule R** không tự bảo đảm rằng **mọi cảnh báo R đều là lỗi production**.

## 13. Ví dụ bảo mật: source, sink và tiêu chí vi phạm phải chính xác

Xét:

```java
static void lookup(
        String rawId,
        java.sql.Connection connection
) throws java.sql.SQLException {
    String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";

    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            System.out.println(rows.getString(1));
        }
    }
}
```

Nếu `rawId` có nguồn từ dữ liệu không tin cậy và được nối trực tiếp vào cú pháp SQL, một rule taint có thể cảnh báo nguy cơ **SQL injection**.

Để đánh giá FP/FN đúng, cần định nghĩa:

1. **Source** nào được xem là không tin cậy?
2. **Sink** nào cần dữ liệu được xử lý an toàn?
3. **Sanitizer** hoặc phương pháp bind tham số nào được xem là thỏa chính sách?
4. Phân tích có theo dõi dữ liệu qua **trường, mảng, alias, phương thức và module** không?
5. Có đường gọi và đầu vào khả thi đưa dữ liệu từ source đến sink không?

Một cách sửa điển hình:

```java
static void safeLookup(
        String rawId,
        java.sql.Connection connection
) throws java.sql.SQLException {
    String sql = "SELECT name FROM users WHERE id = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, rawId);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getString(1));
            }
        }
    }
}
```

`PreparedStatement` với tham số được bind đúng cách tách **giá trị** khỏi **cú pháp SQL** trong ví dụ này. Tuy nhiên, một rule không có mô hình JDBC có thể vẫn báo dư, hoặc một rule tin sai rằng mọi hàm có tên `sanitize` đều an toàn có thể bỏ sót lỗ hổng.

### Vi phạm được định nghĩa theo đường dữ liệu hay exploit thực tế?

Hai định nghĩa dưới đây khác nhau:

- “Có luồng dữ liệu tainted đến thao tác `Statement.executeQuery` qua phép nối chuỗi.”
- “Có một payload thực tế khai thác được SQL injection trong cấu hình database đã triển khai.”

Định nghĩa thứ nhất là một **thuộc tính tĩnh của mô hình source-to-sink**. Định nghĩa thứ hai yêu cầu nhiều điều kiện về DB, driver, truy vấn, quyền hạn và môi trường. Một cảnh báo có thể đúng theo định nghĩa thứ nhất nhưng chưa chứng minh được định nghĩa thứ hai. Báo cáo bảo mật phải ghi rõ mức bằng chứng.

## 14. Phân tích liên phương thức và thư viện: các giả định chi phối bảo đảm

Một công cụ chỉ thấy mã hiện tại thường cần **summary** cho lời gọi khác:

```java
static String display(String text) {
    String normalized = ExternalLibrary.normalize(text);
    return normalized.toUpperCase(java.util.Locale.ROOT);
}
```

Nếu summary của `normalize` không có hoặc sai, kết luận về nullness có thể sai dù CFG của `display` rất đơn giản.

Những nguồn giả định thường ảnh hưởng:

| Nguồn | Ví dụ | Vấn đề cần kiểm tra |
|---|---|---|
| **Method summary** | Callee luôn NON_NULL? Có ghi trường? | Summary có đúng cho mọi đầu vào trong phạm vi không? |
| **Call graph** | Interface có thể gọi implementation nào? | Dynamic dispatch, override, proxy có được xét? |
| **Reflection/JNI** | Phương thức có thể được gọi hoặc sửa trạng thái ngoài đường source | Có mô hình bảo thủ hay phạm vi loại trừ rõ ràng? |
| **Dependency/JDK** | Classpath, bytecode và API phiên bản nào? | Phân tích có khớp artifact thực sự triển khai? |
| **Heap và alias** | Hai tham chiếu cùng đối tượng? | Strong update có loại sai trạng thái không? |
| **Concurrency** | Luồng khác có thể sửa `volatile` hay object? | Có mô hình interleaving/JMM hay chỉ giả định tuần tự? |
| **Framework entry point** | Controller, callback, scheduled task | Có bị bỏ sót vì không thấy caller tường minh? |

**Đừng tự động quy mọi false negative cho “tính bất khả quyết”.** Có những trường hợp rất cụ thể do **cấu hình, classpath cũ, annotation không đúng, rule bị tắt hoặc mô hình thư viện sai**; các vấn đề ấy có thể được sửa và kiểm chứng.

## 15. Đọc báo cáo công cụ: giới hạn nào cần ghi ra?

Giả sử CI báo:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Scope: application classes, selected dependencies
Analysis mode: interprocedural, context-limited
Result: 4 findings; some call targets unresolved
```

Đây là **mẫu báo cáo minh họa**, không phải dữ liệu từ công cụ cụ thể. Để đánh giá mức bảo đảm, cần hỏi:

- **Rule định nghĩa gì?** Một dereference có thể `null`, một dereference chắc chắn `null`, hay mọi NPE trong runtime?
- **Entry points là gì?** Có controller, scheduler, test, callback hoặc API được gọi từ ngoài module không?
- **Ngữ nghĩa có phù hợp Java không?** Overflow, ngoại lệ, heap, luồng và thư viện.
- **Callee bị thiếu được xử lý ra sao?** Tóm tắt bảo thủ, UNKNOWN hay giả định non-null/không side effect?
- **Phân tích có giới hạn không?** Độ sâu gọi, số context, unroll vòng lặp, timeout, bộ nhớ.
- **Trạng thái kết quả là gì?** SAFE đã chứng minh, possible issue, confirmed witness hay incomplete?
- **Có phản ví dụ tái hiện không?** Nếu không, có thể kiểm thử hoặc phân tích lại vùng liên quan không?

Không nên biến “0 findings” thành “0 bugs” trên dashboard. Một thống kê đúng hơn là **“không phát sinh cảnh báo theo tập rule, cấu hình và phạm vi phân tích này”**.

### Cách dùng trong IDE, build và CI

| Thời điểm | Điều nên ưu tiên | Cách diễn giải hợp lý |
|---|---|---|
| **IDE** | Phản hồi nhanh, lỗi cục bộ, cảnh báo dễ xác minh | Có thể chưa có đủ project/classpath hoặc callee |
| **Build** | Mã đã biên dịch đồng bộ, nhiều module và summary | Bao phủ phụ thuộc tốt hơn nhưng vẫn phụ thuộc cấu hình |
| **PR CI** | Finding mới, đường gọi bị ảnh hưởng, chính sách severity | Phân tích incremental cần cập nhật caller khi callee thay đổi |
| **Nightly/security audit** | Phân tích sâu, entry point lớn, thuộc tính rủi ro cao | Ghi rõ thời gian, model coverage, giới hạn, phản ví dụ |

Một quality gate có thể yêu cầu **không có finding mới đã xác nhận** ở mức nghiêm trọng nhất. Đây là **chính sách phát hành**, không phải định lý rằng codebase không còn lỗ hổng.

## 16. Cách kiểm chứng soundness/completeness thực nghiệm mà không đánh tráo khái niệm

Một kế hoạch kiểm tra chất lượng bộ phân tích có thể gồm:

**Bước 1 — viết đặc tả rule.** Nêu chính xác tiền điều kiện, thuộc tính, loại đường đi, ngoại lệ và ngữ nghĩa runtime.

**Bước 2 — chuẩn bị ground truth.** Dùng những mẫu Java có thể chạy lại, mô hình kiểm chứng độc lập hoặc chứng minh tay trên phạm vi kiểm soát được. Không dùng chính kết quả scanner làm đáp án của scanner.

**Bước 3 — có cả mẫu dương và âm.** Ví dụ với NPE:

- Dương: có thể tái hiện một đường dereference null.
- Âm: mọi đường tới dereference đều có guard chặn null và không có ghi xen giữa trong giả định đã nêu.

**Bước 4 — thêm những trường hợp khó.** Alias, mảng, field, method summary, interface dispatch, recursion, overflow, unboxing, ngoại lệ, vòng lặp, reflection (nếu hỗ trợ), đồng thời (nếu thuộc phạm vi).

**Bước 5 — ghi rõ coverage.** Trường hợp nào đã phân tích thành công, trường hợp nào UNKNOWN, timeout, bị skip, thiếu dependency hoặc loại trừ khỏi rule.

**Bước 6 — đo precision/recall** trên dữ liệu có nhãn đáng tin, phân tách theo rule và loại mã. Có thể ước lượng, nhưng **không tuyên bố bảo đảm hình thức chỉ từ mẫu thống kê**.

**Bước 7 — đối chiếu phản ví dụ** với mã và JVM thực; nếu là lỗi đã xác nhận, tạo kiểm thử hồi quy cho hành vi sau sửa.

**Bước 8 — lưu giả định và giới hạn** cùng với báo cáo, thay vì chỉ lưu số cảnh báo.

### Một ma trận ví dụ tối thiểu cho rule NPE

| Trường hợp | Kết quả thực mong đợi | Thử thách đối với công cụ |
|---|---|---|
| `String s=null; s.length();` | NPE | Phát hiện trực tiếp |
| `if (s!=null) s.length();` | An toàn về null của receiver khi giá trị không đổi | Tinh chỉnh guard |
| `String t=s; s=null; t.length();` với `t` ban đầu non-null | An toàn | Phân biệt gán tham chiếu với ghi đối tượng |
| `Box b=a; b.text=null; a.text.length();` | NPE nếu `a` non-null và alias như mô tả | Theo dõi heap/alias |
| Hai lần `new Box("ok")`, ghi vào một đối tượng rồi đọc đối tượng kia | An toàn về alias đó | Không gộp quá rộng |
| `Integer n=null; int x=n;` | NPE do unboxing | Ngữ nghĩa Java |
| Caller gọi callee trả null theo input | NPE có thể xảy ra | Summary liên phương thức |
| Đọc `volatile` hai lần có ghi đồng thời | Có thể NPE | Phạm vi concurrency và JMM |

Ma trận này là **gợi ý xây dựng thử nghiệm**, không phải một bộ kiểm thử đã được thực thi trong bài.

## 17. Bài tập tự kiểm tra

Với mỗi bài, hãy xác định **thuộc tính đang xét**, **đường đi thật** và **chiều bảo đảm**, tránh dùng từ soundness một cách mơ hồ.

### Bài A — Nhận diện FP và FN

Cho `U=\{u1,u2,u3,u4\}`, tập có lỗi thật `D=\{u1,u3\}` và tập có cảnh báo `A=\{u1,u2\}`. Tìm TP, FP, FN, TN.

### Bài B — Hai quan hệ tập hợp

Với quy ước “sound alarms” và “complete detection” của phần 2, phát biểu nào tương ứng với **không FP** và phát biểu nào tương ứng với **không FN**?

### Bài C — Một phân tích an toàn bảo thủ

Giả sử `R\subseteq\gamma(a^\#)`. Nếu `\gamma(a^\#)\cap Bad=\varnothing`, có thể kết luận điều gì về `R`? Nếu giao khác rỗng, đã chứng minh có lỗi thật chưa?

### Bài D — Chỉ thử một đường đi

Một công cụ tìm lỗi đã chạy thử 100 đầu vào không lỗi, nhưng còn nhiều đầu vào hợp lệ chưa xét. Có thể kết luận chương trình an toàn với mọi đầu vào không?

### Bài E — Phản ví dụ Java

```java
static int f(int n) {
    if (n <= 0) return 0;
    return 10 / (n - 1);
}
```

Tìm một đầu vào gây chia cho 0. Viết điều kiện đi tới phép chia và điều kiện vi phạm.

### Bài F — Nhánh không khả thi

```java
static int g(int n) {
    if (n > 10) {
        if (n < 0) {
            return 10 / 0;
        }
    }
    return 1;
}
```

Có đầu vào nào khiến phép chia thực thi không? Cảnh báo “possible divide by zero at that expression” nên được đánh giá thế nào trong mô hình tuần tự thông thường?

### Bài G — Số nguyên Java

Trong `crashOnOverflow` của phần 7, nếu bộ phân tích dùng `\mathbb Z` mà bỏ overflow `int`, nguy cơ FP hay FN đối với rule chia cho 0 là gì?

### Bài H — Completeness theo giới hạn

Một bộ phân tích chỉ xét tối đa 10 lần lặp, không tìm thấy lỗi. Có thể nói “complete với toàn bộ chương trình bất kể số vòng lặp” không? Cần thông tin gì trước khi kết luận?

### Bài I — Giải nghĩa “sound”

Một công cụ chỉ trả SAFE khi đã chứng minh đầy đủ nhưng thường trả UNKNOWN cho chương trình thật sự an toàn. Điều đó có thể phù hợp với **sound safety proof** không? Nó có complete safety proving không?

### Bài J — Cảnh báo đúng rule chưa chắc là bug nghiệp vụ

Một bộ phân tích đúng khi báo `int x=1; x=2; return x;` chứa dead store. Kết luận nào là hợp lý hơn: “phát hiện đúng vi phạm rule” hay “đã chứng minh một lỗi production nghiêm trọng”?

### Bài K — Nullness xuyên phương thức

Một callee có thể trả `null` nhưng summary sai nói luôn NON_NULL; caller dereference kết quả. Nếu công cụ không cảnh báo dù có đầu vào gây NPE, đây là vấn đề gì?

### Bài L — Cảnh báo không có ca tái hiện

Một cảnh báo sinh ra từ trạng thái trừu tượng chứa đường giả. Solver trả SAT cho mô hình xấp xỉ nhưng mọi đầu vào được cụ thể hóa đều vi phạm một ràng buộc thực bị bỏ quên. Nên làm gì trước khi phân loại bug đã xác nhận?

### Đáp án có giải thích

| Bài | Đáp án |
|---|---|
| **A** | `TP=\{u1\}`, `FP=\{u2\}`, `FN=\{u3\}`, `TN=\{u4\}`. |
| **B** | Không FP: `A\subseteq D`. Không FN: `D\subseteq A`. Đây là quy ước về **bộ cảnh báo**, không áp một cách máy móc cho mọi nghĩa của soundness. |
| **C** | Nếu giao rỗng thì `R\cap Bad=\varnothing`: an toàn theo mô hình. Nếu giao khác rỗng thì **chưa chứng minh có lỗi**; có thể là trạng thái xấp xỉ dư. |
| **D** | **Không**. 100 ca kiểm thử chỉ cho biết hành vi của những ca đã chạy, trừ khi có một chứng minh bao phủ đầy đủ theo đặc tả. |
| **E** | `n=1`. Đường tới phép chia: `n>0`. Điều kiện lỗi: `n-1=0`. Cả hai cùng đúng khi `n=1`. |
| **F** | **Không**: `n>10 \land n<0` vô nghiệm. Cảnh báo dựa vào cú pháp `/0` mà không xét điều kiện đường đi là **false positive** đối với khả đạt thực của vị trí đó. |
| **G** | Có thể **false negative**: công cụ loại nhầm nhánh sau overflow nên bỏ sót đường chia cho 0 tồn tại ở runtime. |
| **H** | **Không**. Cần biết số vòng lặp thực tế có bị chặn không, công cụ có chứng minh bất biến/tóm tắt phần còn lại không, và phạm vi kết luận đang là bounded hay unbounded. |
| **I** | **Có**, sound safety proof cho phép UNKNOWN. Nó **chưa nhất thiết complete** trong việc chứng minh mọi trường hợp an toàn. |
| **J** | **Phát hiện đúng vi phạm rule dead store**. Không có đủ căn cứ kết luận đây là lỗi nghiệp vụ nghiêm trọng. |
| **K** | **False negative** đối với bài toán phát hiện NPE đã xác định, do summary không sound/giả định sai về kết quả callee. |
| **L** | Xem là **ứng viên phản ví dụ giả**, kiểm tra ràng buộc bị mất, tinh chỉnh mô hình hoặc tái hiện JVM trước khi khẳng định lỗi. |

## 18. Checklist kết luận mức bảo đảm của một công cụ

Trước khi nói một scanner “sound”, “complete”, “ít false positive” hoặc “không bỏ sót lỗi”, hãy kiểm tra:

1. **Thuộc tính `Q` là gì?** Vi phạm cú pháp, code smell, lỗi runtime, nguy cơ bảo mật hay hợp đồng nghiệp vụ?
2. **Tập đầu vào và phạm vi `U` là gì?** Những chương trình/đường đi/entry point/module nào nằm trong lời hứa?
3. **Đang nói soundness của cái gì?** Chứng minh SAFE, cảnh báo lỗi đã xác nhận hay xấp xỉ ngữ nghĩa?
4. **Công cụ có kết quả UNKNOWN/incomplete không?** Timeout và phần chưa xét được xử lý, thống kê như thế nào?
5. **Mô hình có bao phủ đúng Java không?** Overflow, null, alias, heap, thư viện, reflection, bytecode và concurrency?
6. **Một cảnh báo có phản ví dụ khả thi không?** Nếu chưa, cần điều kiện đường đi hay dữ liệu runtime nào?
7. **Không có cảnh báo có được diễn giải quá mức không?** “Không phát hiện” khác “đã chứng minh an toàn”.
8. **Ground truth được xác lập độc lập chưa?** Các nhãn FP/FN dựa vào thực thi, đặc tả hay chỉ vào nhận định chủ quan?
9. **Precision/recall đang đếm đơn vị nào?** Chương trình, vị trí, phương thức, đường đi hay từng finding?
10. **Các giả định đã được ghi cùng báo cáo chưa?** JDK, classpath, mô hình môi trường, giới hạn solver và phiên bản rule.
11. **CI có giải thích rõ quality gate không?** Quyết định chặn build là chính sách, không phải chứng minh không còn lỗi.
12. **Đã chuẩn bị test hồi quy cho lỗi thật chưa?** Có thể tái hiện trước sửa và xác nhận yêu cầu sau sửa.

**Ghi nhớ:** Với **một bài toán phát hiện vi phạm đã xác định**, cần tách ba tuyên bố: **(1)** xấp xỉ sound không bỏ sót trạng thái thực trong mô hình; **(2)** một chứng minh SAFE sound không kết luận an toàn sai; **(3)** một báo cáo lỗi đã xác nhận sound không gắn nhãn bug cho ca không vi phạm. Trong quy ước phân loại finding của bài này, **không FP** là `A\subseteq D` và **không FN** là `D\subseteq A`. Độ tin cậy của mọi tuyên bố phụ thuộc **thuộc tính, ngữ nghĩa Java, phạm vi và giả định**, chứ không chỉ một nhãn chất lượng của công cụ.
