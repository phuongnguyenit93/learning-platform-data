# Xấp xỉ bảo thủ và quan hệ với tập hành vi có thể xảy ra

> **Bối cảnh:** Bài thuộc chương **Diễn giải trừu tượng** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun tìm hiểu nguyên lý phân tích tĩnh mã nguồn và bytecode Java: đồ thị luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật; đồng thời học cách đọc cảnh báo, nhận diện false positive và tích hợp công cụ vào IDE, build, CI. Bài này tập trung vào câu hỏi nền tảng: **Nếu công cụ không thực thi chương trình với mọi đầu vào, vì sao nó vẫn có thể đưa ra kết luận bảo thủ về những hành vi có thể xảy ra?**

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **ngữ nghĩa cụ thể**, tập trạng thái/đường đi có thể xảy ra và lý do không thể liệt kê hết các trạng thái của chương trình tổng quát.
2. Phân biệt **xấp xỉ trên** (*over-approximation*, bao phủ rộng hơn) với **xấp xỉ dưới** (*under-approximation*, chỉ giữ một phần) của hành vi thực.
3. Viết và diễn giải quan hệ bao hàm giữa tập trạng thái cụ thể và tập trạng thái mà phân tích trừu tượng biểu diễn.
4. Thực hiện một ví dụ đơn giản với **miền khoảng** (*interval domain*), phép hợp nhất (*join*) và kiểm tra chia cho 0 trong Java.
5. Giải thích **soundness**, cảnh báo giả (*false positive*), lỗi bị bỏ sót (*false negative*) và những giả định làm giới hạn một bảo đảm lý thuyết.
6. Nhận diện vai trò của **hàm chuyển**, **fixpoint**, **widening** và độ nhạy theo đường đi khi xây phân tích luồng dữ liệu.
7. Đánh giá một cảnh báo tại IDE/build/CI bằng cách hỏi: “Đường đi thực tế nào dẫn tới lỗi, và công cụ đã xấp xỉ điều gì?”

## 1. Tập hành vi có thể xảy ra là gì?

Một chương trình Java biến đổi **trạng thái** trong quá trình thực thi. Tại một vị trí mã, trạng thái có thể chứa:

- Vị trí lệnh đang thực thi và chuỗi lời gọi phương thức;
- Giá trị các biến cục bộ, tham số và field;
- Các đối tượng và quan hệ tham chiếu trên heap;
- Trạng thái tài nguyên (mở/đóng), ngoại lệ đang truyền đi;
- Dữ liệu và sự kiện từ môi trường, nếu chúng được mô hình hóa.

**Trạng thái cụ thể** (*concrete state*) là một trạng thái đầy đủ ở mức ngữ nghĩa mà ta dùng để mô tả hành vi chương trình. Một lần chạy với đầu vào cụ thể tạo ra một chuỗi trạng thái cụ thể, hay **trace**.

Ví dụ:

```java
static int priceWithFee(boolean premium) {
    int base = premium ? 120 : 100;
    return base + 10;
}
```

Nếu chỉ xét giá trị `base` ngay trước `return`, tập giá trị có thể xảy ra là:

```text
ConcreteValues(base) = {100, 120}
```

Điểm quan trọng: tập này nói về **mọi đầu vào phù hợp với giả định** `premium` là một giá trị boolean, chứ không chỉ một lần chạy với `premium=true`.

Với chương trình tổng quát, ta thường không thể ghi ra chính xác toàn bộ tập trạng thái: dữ liệu đầu vào lớn, đối tượng liên kết, nhánh, vòng lặp, đệ quy, thời gian chạy không bị chặn hoặc môi trường tương tác làm số trạng thái khổng lồ. Một số câu hỏi hành vi còn không thể quyết định đầy đủ bằng thuật toán luôn dừng cho mọi chương trình.

Vì vậy, phân tích tĩnh thường tìm một **biểu diễn đơn giản hơn nhưng vẫn mang thông tin cần thiết**.

### 1.1. Phân biệt “trạng thái có thể xảy ra” và “trạng thái đã quan sát”

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Trạng thái quan sát được trong một test** | Đã xảy ra trong một hoặc vài lần chạy với dữ liệu được chọn |
| **Trạng thái cụ thể có thể tới được** | Có một đường chạy hợp lệ từ trạng thái bắt đầu đến đó |
| **Trạng thái trừu tượng** | Một mô tả đại diện cho nhiều trạng thái cụ thể |
| **Trạng thái mà công cụ xem là có thể** | Có thể gồm trạng thái thực tế *và* trạng thái dư do xấp xỉ |

Một công cụ phân tích không cần gọi `priceWithFee(true)` và `priceWithFee(false)` để mô tả tập kết quả. Nó có thể theo dõi quan hệ qua nhánh trong mã.

## 2. Vì sao cần xấp xỉ bảo thủ?

Giả sử một hệ thống cảnh báo lỗi chia cho 0 tại một dòng Java. Để **không bỏ sót** một đầu vào thật sự gây lỗi theo mô hình đã chọn, công cụ cần bao phủ tất cả giá trị thực mà mẫu số có thể nhận tại dòng đó.

Nó có thể giữ một tập giá trị **lớn hơn tập thực tế**, miễn là mọi giá trị thực vẫn được biểu diễn. Đây là **xấp xỉ trên**:

```text
Tập hành vi thực   ⊆   Tập hành vi được phép bởi mô hình trừu tượng
```

Ký hiệu tại một vị trí chương trình `p`:

- `Reach(p)`: tập những trạng thái **thực sự có thể tới được** tại `p`.
- `A(p)`: trạng thái trừu tượng do công cụ tính ra tại `p`.
- `γ(A(p))` (*concretization*): tập các trạng thái cụ thể mà `A(p)` đại diện.

Một điều kiện bao phủ bảo thủ là:

\[
\operatorname{Reach}(p) \subseteq \gamma(A(p))
\]

Đọc: **mọi trạng thái thực có thể tới được tại `p` đều nằm trong tập mà mô tả trừu tượng cho phép**. Chiều bao hàm này là trọng tâm của over-approximation.

Không bắt buộc mọi trạng thái trong `γ(A(p))` đều thực sự xảy ra. Phần dư này chính là nguồn gốc thường gặp của cảnh báo giả.

### 2.1. Sơ đồ tập hợp

```text
Mô tả trừu tượng:      [---------------------------------------]
Trạng thái thực:                  [-------------]
Trạng thái dư:          [---------]             [------------]

Điều cần giữ: mọi trạng thái thực được mô tả trừu tượng bao phủ.
Điều có thể mất: khả năng biết chính xác trạng thái dư nào không thể xảy ra.
```

Không nên hiểu “bảo thủ” là “luôn kết luận có lỗi”. Một phân tích có thể đưa ra nhiều kết luận chính xác. Tính bảo thủ nói về **hướng xấp xỉ và bảo đảm bao phủ**, không quyết định số lượng cảnh báo trên từng chương trình.

### 2.2. Hai loại câu hỏi đối lập

Giả sử `Bad(p)` là tập trạng thái gây lỗi tại vị trí `p`.

**Câu hỏi an toàn:** “Có thể chứng minh **không có** trạng thái lỗi nào tới được `p` không?”

Nếu phân tích có over-approximation bảo thủ và:

\[
\gamma(A(p)) \cap \operatorname{Bad}(p) = \varnothing
\]

thì `Reach(p)` cũng không giao với `Bad(p)`. Ta có thể kết luận **không có lỗi thuộc loại đã mô hình hóa tại `p`**, trong phạm vi các giả định của phân tích.

**Câu hỏi phát hiện khả năng lỗi:** “Mô tả trừu tượng có chứa trạng thái lỗi không?”

Nếu:

\[
\gamma(A(p)) \cap \operatorname{Bad}(p) \neq \varnothing
\]

thì **chưa đủ để khẳng định có lỗi thật**. Trạng thái lỗi giao với mô hình có thể là trạng thái dư, không thể tới được. Công cụ cần phân tích thêm, tìm chứng cứ đường đi hoặc báo “có thể lỗi”.

Bảng kết luận:

| Quan hệ với tập trạng thái lỗi | Kết luận hợp lý nếu mô hình bao phủ đúng |
| --- | --- |
| Không giao | Có thể **chứng minh an toàn** đối với thuộc tính được xét |
| Có giao | **Chưa biết**: có thể lỗi thật, cũng có thể false positive |
| Tìm được đường chạy cụ thể hợp lệ gây lỗi | Có **chứng cứ thực tế** cho lỗi trong mô hình đó |
| Không tìm được đường chạy trong một số test | **Không đủ** để chứng minh không có đường lỗi |

## 3. Ví dụ trung tâm: cảnh báo chia cho 0 dù không thể chia cho 0

Xét Java:

```java
static int safeDivide(boolean positive) {
    int divisor;
    if (positive) {
        divisor = 1;
    } else {
        divisor = -1;
    }
    return 10 / divisor;
}
```

Ta biết chính xác:

- Nếu `positive == true` thì `divisor == 1`, kết quả `10`.
- Nếu `positive == false` thì `divisor == -1`, kết quả `-10`.
- **Không có đầu vào boolean nào** khiến `divisor == 0`.

Tập giá trị thực của `divisor` ngay trước phép chia là:

```text
ConcreteValues(divisor) = {-1, 1}
```

### 3.1. Miền khoảng (interval abstract domain)

Thay vì lưu mọi giá trị riêng lẻ, một phân tích dùng **khoảng** `[lower, upper]` để đại diện mọi số nguyên nằm giữa hai cận.

| Tập giá trị thực | Khoảng trừu tượng bao phủ | Giá trị dư? |
| --- | --- | --- |
| `{1}` | `[1, 1]` | Không |
| `{-1}` | `[-1, -1]` | Không |
| `{-1, 1}` | `[-1, 1]` | **Có: 0** |
| `{3, 4, 5}` | `[3, 5]` | Không |
| `{3, 5}` | `[3, 5]` | Có: 4 |

`[-1, 1]` chứa ba số nguyên `-1, 0, 1`, trong khi chương trình thực tế chỉ tạo `-1` hoặc `1`.

### 3.2. Hợp nhất trạng thái ở điểm gặp nhánh

```mermaid
flowchart TD
    A["Entry: positive có thể true hoặc false"] --> B{"positive?"}
    B -->|"true"| C["divisor = 1; khoảng [1,1]"]
    B -->|"false"| D["divisor = -1; khoảng [-1,-1]"]
    C --> E["Join: khoảng [-1,1]"]
    D --> E
    E --> F["10 / divisor: khoảng có chứa 0?"]
    F --> G["Có thể cảnh báo chia cho 0"]
```

Trạng thái của hai nhánh được **hợp nhất** (*join*) để tiếp tục phân tích tại dòng `return`. Trong miền khoảng, join thường lấy khoảng nhỏ nhất bao phủ cả hai đầu vào:

```text
[1, 1] ⊔ [-1, -1] = [-1, 1]
```

Tại phép chia, vì `0` nằm trong `[-1,1]`, bộ phân tích khoảng đơn giản **không thể bác bỏ** nguy cơ chia cho 0. Nó có thể phát cảnh báo. Cảnh báo này là **false positive** xét theo đường thực thi cụ thể của phương thức.

Điểm cốt lõi: đây không nhất thiết là “lỗi logic” của công cụ. Với miền khoảng, cảnh báo bảo thủ xuất hiện **đúng theo thông tin trừu tượng mà công cụ đang giữ**.

### 3.3. Làm sao giảm cảnh báo dư?

Có thể tăng độ chính xác bằng những cách khác nhau:

1. **Giữ tập giá trị rời rạc:** thay `[-1,1]` bằng tập `{-1,1}`, biết ngay không có `0`.
2. **Giữ hai trạng thái đường đi riêng:** chưa join trước phép chia; phân tích từng nhánh với `[1,1]` và `[-1,-1]`.
3. **Dùng miền trừu tượng biểu diễn “khác 0”:** ví dụ một thuộc tính `DefinitelyNonZero` bên cạnh khoảng.
4. **Bổ sung phân tích điều kiện:** suy luận rằng nhánh đã gán đúng các giá trị cố định và không có phép gán xen giữa.

Những lựa chọn này có **chi phí**: lưu nhiều tập giá trị/đường đi, phức tạp hóa phép chuyển và khó mở rộng khi có vòng lặp, heap, lời gọi liên phương thức.

Không có một miền trừu tượng duy nhất tối ưu cho mọi loại quy tắc.

## 4. Ngữ nghĩa cụ thể, miền trừu tượng và phép chuyển

**Diễn giải trừu tượng (abstract interpretation)** nghiên cứu cách tính những thuộc tính của chương trình trên một miền đơn giản hơn ngữ nghĩa cụ thể, đồng thời giữ mối liên hệ có thể lập luận được giữa hai miền.

### 4.1. Ba thành phần cần hiểu

1. **Miền cụ thể:** tập trạng thái hoặc các tập giá trị thực có thể xảy ra.
2. **Miền trừu tượng:** các mô tả rút gọn, ví dụ khoảng, nullability, dấu của số, trạng thái tài nguyên hoặc mức độ “tainted”.
3. **Quan hệ biểu diễn:** một phần tử trừu tượng đại diện cho những trạng thái cụ thể nào.

Trong miền khoảng, phép **concretization** `γ` có thể được hiểu:

```text
γ([2, 4]) = {2, 3, 4}
γ([-1, 1]) = {-1, 0, 1}
γ(⊥) = ∅
```

Ký hiệu `⊥` (*bottom*) biểu diễn **không có trạng thái nào** trong miền đang xét. Một phần tử `⊤` (*top*) thường biểu diễn **mọi giá trị có thể thuộc miền xét**, chẳng hạn toàn bộ miền giá trị `int` nếu phân tích đang xét biến Java `int`.

Một phép **abstraction** `α` có thể đưa tập cụ thể về mô tả trừu tượng:

```text
α({2, 4}) = [2, 4]
α({-1, 1}) = [-1, 1]
```

Đối với các tập không liên tiếp, `γ(α(S))` thường chứa nhiều phần tử hơn `S`:

\[
S \subseteq \gamma(\alpha(S))
\]

Đây là bản chất của việc **đánh đổi chi tiết để lấy biểu diễn đơn giản**. Với miền khoảng chuẩn, `α` thường chọn khoảng nhỏ nhất chứa toàn bộ tập cụ thể.

### 4.2. Hàm chuyển (transfer function)

Ở mức cụ thể, một câu lệnh biến đổi trạng thái:

```java
int x = 4;
x = x + 2;
```

Miền khoảng cũng cần phép biến đổi tương ứng:

```text
Trước lệnh: x ∈ [4, 4]
Sau lệnh:   x ∈ [6, 6]
```

Nếu ban đầu `x ∈ [1,3]` và thực hiện `x = x + 2`, với phép cộng số nguyên toán học không tràn, ta có:

```text
[1,3] + [2,2] = [3,5]
```

**Hàm chuyển trừu tượng phải bao phủ mọi kết quả cụ thể** của phép toán đang được mô hình hóa. Ký hiệu khái niệm cho phép chuyển một bước:

\[
F(\gamma(a)) \subseteq \gamma(F^\#(a))
\]

trong đó `F` là phép chuyển trên tập trạng thái cụ thể và `F#` là phép chuyển trừu tượng.

Điều kiện này nói rằng kết quả thực của mọi trạng thái được mô tả bởi `a` phải nằm trong phần biểu diễn của kết quả trừu tượng `F#(a)`.

### 4.3. Cẩn trọng với số nguyên Java và tràn số

Ví dụ cộng khoảng `[1,3] + [2,2] = [3,5]` chỉ chính xác khi không có overflow. Java `int` dùng số nguyên 32 bit có dấu và phép cộng có ngữ nghĩa tràn theo kiểu số nguyên.

```java
int largest = Integer.MAX_VALUE;
int wrapped = largest + 1;

System.out.println(wrapped); // -2147483648
```

Nếu analyzer lấy khoảng toán học `[2147483647, 2147483647]` rồi cộng 1 thành `[2147483648, 2147483648]` và **không** mô hình hóa tràn, nó đã bỏ sót kết quả thực `Integer.MIN_VALUE`. Khi ấy phép chuyển **không còn bảo thủ** với ngữ nghĩa Java.

Một phân tích sound phải làm một trong các việc phù hợp:

- Mô hình hóa đúng phép cộng/tràn số của Java trên miền đã chọn;
- Dùng kết quả rộng hơn, chẳng hạn `⊤`, nếu không đủ độ chính xác;
- Hoặc chứng minh được tiền điều kiện loại trừ overflow trước khi áp dụng phép tính khoảng không tràn.

Điều này giải thích vì sao bảo đảm về soundness **luôn gắn với ngữ nghĩa và những giả định được mô hình hóa**.

## 5. Phân tích nhánh: lọc trạng thái nhưng vẫn phải giữ bao phủ

Trước một câu lệnh `if`, công cụ có thể chỉ biết `x ∈ [-10,10]`. Sau điều kiện `x > 0`, trên **nhánh đúng**, ta có thể thu hẹp:

```text
Trước if:          x ∈ [-10, 10]
Nhánh x > 0:       x ∈ [1, 10]
Nhánh x <= 0:      x ∈ [-10, 0]
```

Với Java `int`, đây là các khoảng hợp lệ. Khả năng **lọc trạng thái bằng điều kiện** giúp phân tích biết nhiều hơn, dù chưa chạy chương trình.

Ví dụ:

```java
static int checkedDivision(int divisor) {
    if (divisor == 0) {
        return 0;
    }
    return 10 / divisor;
}
```

Tại dòng chia, một phân tích đủ chính xác có thể suy ra `divisor != 0` vì nhánh `divisor == 0` đã `return`. Nếu chỉ lưu khoảng số nguyên trong một miền duy nhất, điều kiện `!= 0` khó biểu diễn chính xác khi khoảng ban đầu đi qua 0. Analyzer có thể:

- Giữ thêm thuộc tính **khác 0**;
- Chia khoảng thành hai khoảng rời;
- Giữ trạng thái riêng theo nhánh;
- Hoặc chấp nhận biểu diễn rộng hơn và có thể cảnh báo dư.

**Chọn miền dữ liệu ảnh hưởng trực tiếp tới loại kết luận có thể chứng minh.**

### 5.1. Mất tương quan giữa các biến

Một ví dụ Java hợp lệ:

```java
static int lengthOrZero(boolean present) {
    String value = null;

    if (present) {
        value = "ready";
    }

    if (present) {
        return value.length();
    }
    return 0;
}
```

Thực tế chỉ có hai trường hợp:

| `present` | `value` trước `if` thứ hai | Kết quả |
| --- | --- | --- |
| `true` | `"ready"` (khác `null`) | Trả `5` |
| `false` | `null` | Trả `0` |

Một phép phân tích giữ độc lập hai thuộc tính tại điểm join có thể nhớ rằng `present` có thể đúng/sai và `value` có thể `null`/khác `null`. Nó **đánh mất quan hệ**:

```text
present == true  ⇒  value != null
```

Khi đi vào nhánh thứ hai với `present == true`, nếu công cụ không giữ được tương quan, nó vẫn có thể nghĩ `value == null` và báo null dereference. Đây là ví dụ về **false positive do xấp xỉ tích các thuộc tính**, không phải chứng cứ chương trình thực sự có đường lỗi.

Các kỹ thuật *relational analysis*, *path sensitivity* hoặc bảo toàn điều kiện giữa các nhánh có thể loại bỏ cảnh báo này. Đổi lại, chúng tăng độ phức tạp và chi phí tính toán.

## 6. Over-approximation không phải under-approximation

Hai hướng xấp xỉ phục vụ những mục tiêu khác nhau.

### 6.1. Xấp xỉ trên: bao phủ mọi trạng thái thực

Nếu `C` là tập trạng thái thực, `O` là tập xấp xỉ trên:

\[
C \subseteq O
\]

Một phân tích như vậy hữu ích cho **chứng minh không có lỗi**: nếu không trạng thái nào trong `O` vi phạm thuộc tính, thì không trạng thái nào trong `C` vi phạm thuộc tính.

Đổi lại, `O` có thể chứa trạng thái dư, dẫn tới **cảnh báo có thể sai** khi dùng để phát hiện lỗi.

### 6.2. Xấp xỉ dưới: chỉ ghi nhận một số trạng thái/đường đi thực

Nếu `U` là tập xấp xỉ dưới và các phần tử của nó đều được xác minh thực sự tới được:

\[
U \subseteq C
\]

Một trạng thái lỗi trong `U` là **chứng cứ tồn tại lỗi**. Ví dụ, một test thực sự gọi `unsafeDivide(0)` và quan sát `ArithmeticException` đã cung cấp một đường thực thi cụ thể.

Nhưng nếu `U` không chứa lỗi, ta **không thể** kết luận mọi hành vi của `C` đều an toàn: đường lỗi có thể nằm ngoài các lần chạy đã chọn.

| Mục tiêu | Xấp xỉ trên sound | Xấp xỉ dưới với witness hợp lệ |
| --- | --- | --- |
| Chứng minh *không* có lỗi thuộc loại xét | Có thể, nếu tập trừu tượng không giao trạng thái lỗi | Không đủ |
| Chứng minh *có* lỗi | Một giao khác rỗng chỉ gợi ý khả năng lỗi | Có, nếu witness thực sự khả thi và vi phạm thuộc tính |
| Rủi ro điển hình | Cảnh báo dư do trạng thái/đường đi giả | Bỏ sót những đường chưa được quan sát |
| Ví dụ kỹ thuật | Abstract interpretation với miền khoảng | Test case cụ thể, symbolic execution tìm được witness đã kiểm chứng |

**Lưu ý:** Symbolic execution, model checking và các bộ tìm lỗi hiện đại có nhiều biến thể; không phải mọi phiên bản của các kỹ thuật đó chỉ là “xấp xỉ dưới”. Bảng mô tả **vai trò của chứng cứ đường đi cụ thể** so với **bao phủ bảo thủ**, không gán nhãn tuyệt đối cho toàn bộ một họ công cụ.

## 7. Soundness, completeness và khả năng cảnh báo sai

### 7.1. Soundness với thuộc tính được phân tích

Trong ngữ cảnh này, một bộ phân tích *sound* theo hướng **bao phủ** bảo đảm rằng mọi hành vi thực nằm trong mô hình trừu tượng của nó, **đối với phạm vi chương trình, ngữ nghĩa và giả định đã định nghĩa**.

Khi mô hình sound và không tìm thấy trạng thái lỗi trong tập biểu diễn, một kết luận an toàn có cơ sở. Khi tìm thấy trạng thái **có thể** lỗi trong tập trừu tượng, nó có thể vẫn là false positive vì tập đó rộng hơn thực tế.

Tuy nhiên, cần tránh kết luận tuyệt đối:

- Mô hình có đầy đủ ngoại lệ ngầm định từ lời gọi Java không?
- Các phép toán `int` có được xử lý với overflow đúng ngữ nghĩa JVM không?
- Có thiếu reflection, dynamic class loading, native code, external state hoặc tương tác nhiều luồng không?
- Công cụ có giới hạn độ sâu hoặc bỏ qua thư viện bên ngoài không?
- Tính soundness được cam kết cho **toàn bộ một loại lỗi** hay chỉ cho một tập quy tắc, dạng chương trình, giả định nhất định?

Nếu một loại hành vi không được mô hình hóa, bảo đảm lý thuyết **không tự mở rộng** sang hành vi đó.

### 7.2. Completeness là điều khác

Trong các tài liệu, *complete* có thể được định nghĩa theo mục tiêu:

- Với một bộ kiểm tra, “không báo sai” có thể được diễn giải là mọi cảnh báo đều tương ứng vấn đề thực.
- Với hệ chứng minh, completeness có thể nói về khả năng chứng minh những mệnh đề thực trong phạm vi logic.
- Với bài toán phát hiện bug, tác giả có thể tập trung vào khả năng tìm hết lỗi so với khả năng báo đúng.

Vì các cách dùng khác nhau, khi đánh giá một công cụ hãy hỏi **nó hứa không bỏ sót lỗi, không báo sai, hay bảo đảm kết luận an toàn trong phạm vi nào**. Không nên dựa vào chỉ một từ “sound” hoặc “complete” trên tài liệu tiếp thị.

### 7.3. False positive và false negative không đối xứng

| Kết quả | Ý nghĩa |
| --- | --- |
| **True positive** | Cảnh báo có vấn đề thực theo tiêu chí đã đặt |
| **False positive** | Cảnh báo nhưng điều kiện gây vấn đề không khả thi hoặc nhận định không đúng theo tiêu chí |
| **False negative** | Có vấn đề thực nhưng công cụ không phát hiện |
| **True negative** | Không có vấn đề và công cụ không cảnh báo |

Đối với một **over-approximation sound cho phép kiểm tra thuộc tính an toàn đã định nghĩa**, việc bỏ sót trạng thái lỗi thực không phù hợp với bảo đảm bao phủ. Nhưng các scanner thực tế có thể áp dụng heuristic, hạn chế thời gian, lược bỏ mô hình hoặc chỉ kiểm tra một tập quy tắc. Do đó, **không có cảnh báo trong công cụ thực tế không tự chứng minh phần mềm không có bug**.

## 8. Điểm bất động (fixpoint): xử lý đường đi lặp lại

Vòng lặp khiến thông tin có thể quay lại đầu một khối. Phân tích luồng dữ liệu cần tìm trạng thái ổn định dưới những phép chuyển liên quan, thường gọi là **điểm bất động** (*fixpoint*).

Ví dụ:

```java
static int countToHundred() {
    int count = 0;
    while (count < 100) {
        count++;
    }
    return count;
}
```

Trên đường thực thi Java, `count` nhận các giá trị từ 0 đến 100 và trả 100. Để phân tích trạng thái ở đầu vòng lặp, ta phải xét cả:

1. Trạng thái từ điểm vào ban đầu: `count = 0`;
2. Trạng thái từ cạnh quay lại của thân vòng lặp.

Một sơ đồ:

```mermaid
flowchart TD
    A["count = 0"] --> B{"count < 100?"}
    B -->|"true"| C["count = count + 1"]
    C --> B
    B -->|"false"| D["return count"]
```

### 8.1. Lặp cập nhật thông tin

Với miền khoảng, quá trình tính đơn giản có thể hình dung:

```text
Lần đầu biết:    count ∈ [0,0]
Có thêm backedge: count ∈ [0,1]
Xét tiếp:        count ∈ [0,2]
...
Cuối cùng:       count ∈ [0,100]
```

Đây là minh họa trực giác về các lần lan truyền thông tin, **không phải dấu vết bắt buộc của mọi thuật toán**. Một analyzer có thể sử dụng phép chuyển, thứ tự duyệt hoặc phương pháp gia tốc khác.

Với vòng lặp tăng không giới hạn, miền khoảng có thể tạo chuỗi tăng mãi:

```text
[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ ...
```

Một thuật toán chỉ lặp chờ ổn định có thể không kết thúc trong miền khoảng với cận vô hạn nếu không có kỹ thuật kiểm soát.

### 8.2. Widening: tăng tốc để bảo đảm hội tụ

**Widening** là một phép mở rộng có chủ đích, dùng để nhanh chóng nhận một khoảng đủ rộng thay vì lần lượt thêm từng giá trị.

Ví dụ minh họa:

```text
Trạng thái cũ: [0,0]
Trạng thái mới: [0,1]
Widening:      [0,+∞]
```

Thông tin `[0,+∞]` kém chính xác hơn rất nhiều nhưng bao phủ giá trị từ 0 trở lên. Với những quy tắc về chỉ số mảng, độ dài hoặc miền giá trị, việc mở rộng như vậy có thể khiến công cụ báo nguy cơ mà phân tích chính xác sẽ loại bỏ.

Một số phương pháp dùng **narrowing** sau khi đạt ổn định để thu hẹp kết quả dựa vào điều kiện vòng lặp. Thứ tự cập nhật, threshold và cách thiết kế widening quyết định độ chính xác.

Widening phải được thiết kế để **vẫn bao phủ các trạng thái thực**; nếu nó cắt mất trạng thái khả thi, phân tích không còn bảo thủ.

## 9. Bảo thủ trên từng loại thuộc tính: null, khoảng giá trị và taint

Các công cụ Java thường không dùng một miền trừu tượng duy nhất cho mọi câu hỏi.

### 9.1. Nullability

Miền trừu tượng đơn giản:

| Phần tử | Ý nghĩa |
| --- | --- |
| `⊥` / `Unreachable` | Không có đường hợp lệ tới điểm đang xét |
| `Null` | Chắc chắn `null` |
| `NonNull` | Chắc chắn khác `null` |
| `MaybeNull` | Có thể `null` hoặc khác `null` |

Tại join:

```text
Null ⊔ NonNull = MaybeNull
```

Xét:

```java
static int maybeLength(String value, boolean useDefault) {
    String selected;
    if (useDefault) {
        selected = "default";
    } else {
        selected = value;
    }
    return selected.length();
}
```

- Nhánh `useDefault == true`: `selected` chắc chắn `NonNull`.
- Nhánh `useDefault == false`: `selected` phụ thuộc `value`, có thể `Null`.
- Sau join: `selected` có thể `MaybeNull`.

Đây là cảnh báo **có khả năng là lỗi thật**: gọi `maybeLength(null, false)` sẽ ném `NullPointerException`. Điểm khác với `safeDivide` là ta có thể chỉ ra **đầu vào cụ thể** tới trạng thái lỗi.

### 9.2. Khoảng giá trị (range/interval analysis)

Với mảng:

```java
static int firstTwoSum(int[] values) {
    return values[0] + values[1];
}
```

Nếu không có thông tin độ dài và nullability, analyzer phải xem các khả năng:

- `values == null` → `NullPointerException`;
- `values.length == 0` hoặc `1` → có thể `ArrayIndexOutOfBoundsException`;
- `values.length >= 2` → hai chỉ số hợp lệ; phép cộng `int` vẫn có thể tràn.

Một bộ phân tích đủ chính xác có thể dùng phép kiểm tra đầu vào:

```java
static int firstTwoSum(int[] values) {
    if (values == null || values.length < 2) {
        throw new IllegalArgumentException("At least two values required");
    }
    return values[0] + values[1];
}
```

Trên đường tới phép truy cập, hai điều kiện kiểm tra cho biết `values != null` và `length >= 2`; phân tích có thể chứng minh an toàn về **null và chỉ số**. Điều đó không chứng minh phép cộng không tràn.

### 9.3. Taint analysis và nguồn–đích dữ liệu

Với bảo mật, trạng thái trừu tượng có thể mô tả giá trị có đến từ một **source không đáng tin cậy** và có tới **sink nhạy cảm** hay không.

```java
static String buildQuery(String userName) {
    return "SELECT id FROM users WHERE name = '" + userName + "'";
}
```

Nếu `userName` có nguồn từ HTTP request, một bộ phân tích taint có thể lan truyền thuộc tính `Untrusted` qua phép nối chuỗi đến câu SQL được thực thi ở nơi khác. Phân tích sound trong mô hình của nó thường cần bảo thủ về lời gọi, dữ liệu và đường truyền chưa biết.

Nhưng cảnh báo có thể dư nếu:

- Giá trị đã được xử lý bằng một sanitizer **đúng cho ngữ cảnh cụ thể** mà công cụ chưa mô hình hóa;
- Đường đến sink thực tế không thể xảy ra;
- API được gắn nhãn sink không thực thi câu SQL theo cách công cụ giả định.

Ngược lại, việc **suppress** cảnh báo chỉ vì “đã escape” có thể sai: với SQL, lựa chọn an toàn thường là **truy vấn tham số hóa** thay vì ghép chuỗi. Đánh giá taint phải dựa trên ngữ cảnh API và bằng chứng luồng dữ liệu.

## 10. Vì sao cùng mã nguồn nhưng hai công cụ báo khác nhau?

Một kết quả phân tích phụ thuộc vào **những thuộc tính và biểu diễn được chọn**. Hãy xem:

| Quyết định thiết kế | Giữ được điều gì? | Đánh đổi thường gặp |
| --- | --- | --- |
| **Path-insensitive** | Trạng thái gộp tại điểm join | Nhanh hơn, có thể sinh đường đi giả |
| **Path-sensitive** | Điều kiện và trạng thái của nhiều đường riêng | Chính xác hơn ở một số tình huống, có thể bùng nổ số đường |
| **Non-relational domain** | Khoảng/nullability của từng biến riêng | Dễ tính, mất tương quan giữa biến |
| **Relational domain** | Quan hệ như `x < y` hoặc `flag ⇒ value != null` | Tốn tài nguyên hơn, cần thuật toán phức tạp |
| **Intraprocedural** | Luồng trong một phương thức | Bỏ lỡ hợp đồng giữa nhiều phương thức |
| **Interprocedural** | Tóm tắt/luồng qua lời gọi | Cần call graph và mô hình thư viện |
| **Context-insensitive** | Gộp nhiều ngữ cảnh gọi cùng phương thức | Nhanh hơn, có thể trộn trạng thái của những caller khác nhau |
| **Context-sensitive** | Phân biệt một số bối cảnh lời gọi | Tăng chi phí bộ nhớ/thời gian |
| **Giới hạn thời gian/độ sâu** | Kết quả nhanh và ổn định hơn | Có thể giảm độ bao phủ hoặc phải báo không biết, tùy chính sách |

Vì thế, cảnh báo khác nhau không tự chứng minh công cụ nào “sai”. Cần xem **mục tiêu, mô hình giả định, mức bảo đảm và quy tắc cụ thể**.

Với Java bytecode, còn có các thách thức về reflection, dynamic dispatch, exception edges, native calls và concurrency. Một mô hình quá lạc quan có thể bỏ sót đường thực, trong khi một mô hình quá rộng có thể tạo nhiều false positive.

### 10.1. Đồ thị luồng điều khiển có cạnh ngoại lệ

```java
static int parseOrDefault(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return 0;
    }
}
```

Nếu chỉ xét đường trả về bình thường của `parseInt`, công cụ thiếu cạnh ngoại lệ dẫn tới `catch`. Phân tích sound đối với trạng thái trả về của phương thức cần mô hình hóa đường này và các ngoại lệ liên quan trong phạm vi xét.

Một số phép phân tích chỉ nhằm chứng minh thuộc tính trên đường bình thường; điều đó phải được nêu rõ. Không nên lấy bảo đảm cho một mô hình **đã loại ngoại lệ** để kết luận về toàn bộ Java runtime.

## 11. Đọc cảnh báo như một giả thuyết có điều kiện

Giả sử IDE báo:

```text
Rule: POSSIBLE_DIVISION_BY_ZERO
Location: Calculator.java:18
Abstract state: divisor ∈ [-1,1]
Reason: interval includes zero after branch merge
```

Đây là ví dụ minh họa; không phải định dạng mặc định của một sản phẩm cụ thể.

Cách xử lý tốt:

1. **Đọc đúng vị trí cảnh báo:** phép toán/điểm dereference nào được xem là nguy hiểm?
2. **Tìm nguồn trạng thái:** biến được gán ở nhánh nào, qua những phương thức nào?
3. **Tìm đường đi cụ thể:** có đầu vào nào khiến mẫu số bằng 0 trước phép chia không?
4. **Phân biệt giá trị thực với giá trị dư:** `[-1,1]` có thể chứa 0 chỉ vì hợp nhất `{-1,1}`.
5. **Đọc giả định của quy tắc:** công cụ có theo dõi đường đi, loại ngoại lệ, overflow hay quan hệ giữa biến không?
6. **Sửa hoặc xác minh:** nếu có witness hợp lệ, sửa logic và thêm test; nếu đường lỗi không khả thi, kiểm tra khả năng làm rõ bất biến hoặc ghi lý do suppression có phạm vi.
7. **Chạy lại phân tích:** xác minh cảnh báo liên quan thay đổi trong IDE, build và CI.

### 11.1. Cảnh báo thật: tìm được witness

```java
static int unsafeDivide(int divisor) {
    return 10 / divisor;
}
```

Với `divisor == 0`, phép chia nguyên ném `ArithmeticException`. Đây là **đường lỗi thực** nếu hợp đồng đầu vào không cấm 0. Phân tích có thể đưa witness cụ thể hoặc một mô tả giá trị đủ để người phát triển tái hiện.

Có thể sửa theo hợp đồng:

```java
static int checkedDivide(int divisor) {
    if (divisor == 0) {
        throw new IllegalArgumentException("divisor must be nonzero");
    }
    return 10 / divisor;
}
```

Đoạn mã mới vẫn có ngoại lệ với đầu vào 0, nhưng là **ngoại lệ chủ động để thực thi hợp đồng**; quy tắc về phép chia cho 0 trong thân phương thức có thể chứng minh không xảy ra trên đường còn lại. Việc coi `IllegalArgumentException` là kết quả chấp nhận được hay không phụ thuộc API.

### 11.2. Cảnh báo giả: tìm được bất biến loại trừ

Quay lại `safeDivide`, ta có:

```text
positive == true  ⇒ divisor == 1
positive == false ⇒ divisor == -1
do đó divisor != 0 ở mọi đường tới phép chia
```

Đây là **lập luận về đường đi cụ thể** đủ để xác minh cảnh báo chia cho 0 là false positive trong ví dụ. Không nên chỉ nói “chắc không sao” hoặc suppress vì cảnh báo gây phiền.

### 11.3. Khi nào không được kết luận an toàn?

Chưa thể kết luận “không có lỗi” nếu:

- Chỉ đã chạy một vài test không gặp lỗi;
- Khoảng trừu tượng vẫn chứa giá trị nguy hiểm và chưa kiểm tra tính khả thi;
- Một hợp đồng về giá trị đầu vào chỉ tồn tại trong tài liệu không được thực thi hoặc bảo đảm;
- Đường gọi qua framework, thư viện hoặc reflection còn chưa được mô hình hóa;
- Quy tắc chỉ phân tích một phần đường đi, nhưng người đọc áp dụng kết luận cho toàn chương trình.

## 12. Tích hợp diễn giải trừu tượng vào công việc Java

Người lập trình thường không tự viết bộ phân tích khoảng hoặc thuật toán widening. Điều cần thiết là **đọc đúng những kết luận mà công cụ dựa trên diễn giải trừu tượng trả về**.

| Giai đoạn | Kết quả nên quan tâm | Cách xử lý |
| --- | --- | --- |
| **IDE** | Null dereference, điều kiện luôn đúng/sai, truy cập mảng, toán tử số học | Xem đường đi và miền giá trị được suy luận; sửa gần chỗ phát hiện |
| **Build Maven/Gradle** | Quy tắc source/bytecode, mã nghi vấn, lỗi tài nguyên | Kiểm tra phạm vi module và dependencies đã phân tích |
| **PR / CI** | Issue mới, thay đổi số cảnh báo, đường đi nguy hiểm | Triaging theo mức ảnh hưởng và độ tin cậy, giữ baseline phù hợp |
| **Phân tích chuyên sâu** | Interprocedural data flow, taint, quan hệ giá trị, false positive phức tạp | Tái dựng witness hoặc chứng minh invariant; cải thiện cấu hình/mô hình |

Các công cụ Java có thể sử dụng thuật toán khác nhau. Checkstyle chủ yếu tập trung quy ước và cấu trúc, SpotBugs dựa vào bytecode và mẫu lỗi, PMD có nhiều quy tắc kiểm tra nguồn, còn những công cụ SAST/data-flow khác có thể theo dõi đường đi, dữ liệu và trạng thái trừu tượng sâu hơn. **Không nên mặc định mọi sản phẩm đều cam kết soundness hoặc thực thi đúng cùng một thuật toán.**

Thực hành hữu ích với CI là yêu cầu cảnh báo nghiêm trọng đi kèm **vị trí, điều kiện kích hoạt, bằng chứng đường đi nếu có và lý do xử lý**. Với false positive lặp lại, ưu tiên làm rõ hợp đồng/điều kiện trong mã hoặc mô hình thư viện trước khi tắt cả một quy tắc.

## 13. Bài tập tự kiểm tra

### Bài 1 — Xấp xỉ bằng khoảng

Một biến `x` có tập giá trị thực:

```text
C = {2, 4, 8}
```

Hãy viết khoảng nhỏ nhất bao phủ `C`. Khoảng đó chứa những giá trị dư nào nếu `x` là `int`? Nếu bộ phân tích cần biết `x == 5` có thể xảy ra hay không, kết luận nào hợp lý chỉ từ khoảng?

### Bài 2 — Chia cho 0

```java
static int compute(boolean first) {
    int d = first ? 2 : -2;
    return 100 / d;
}
```

Hãy viết tập giá trị thực của `d`, khoảng sau join và giải thích vì sao một analyzer chỉ dùng miền khoảng có thể báo dư.

### Bài 3 — Soundness

Cho `Reach(p) = {1, 3}` và `γ(A(p)) = {1, 2, 3, 4}`. Phép xấp xỉ có bảo thủ theo hướng bao phủ không? Nếu tập lỗi là `Bad(p) = {2}`, ta có thể chứng minh có lỗi thật chỉ vì `γ(A(p))` giao `Bad(p)` không?

### Bài 4 — Widening

Một analyzer đang cập nhật liên tục:

```text
[0,0] -> [0,1] -> [0,2] -> [0,3] -> ...
```

Vì sao muốn dùng widening? Widening thành `[0,+∞]` có ưu điểm và nhược điểm gì?

### Bài 5 — Nhận diện thông tin bị mất

```java
static String choose(boolean enabled) {
    String result = null;
    if (enabled) {
        result = "on";
    }
    if (enabled) {
        return result.toUpperCase();
    }
    return "off";
}
```

Điều kiện nào giữa `enabled` và `result` cần được giữ để loại cảnh báo `result` có thể `null`?

### Bài 6 — Over-approximation và chứng cứ lỗi

So sánh hai kết quả:

- (A) Phân tích khoảng suy ra `divisor ∈ [-1,1]` tại phép chia.
- (B) Một test chạy được xác nhận `divisor == 0` tại phép chia và bắt `ArithmeticException`.

Kết quả nào là **nguy cơ có thể xảy ra** và kết quả nào là **chứng cứ đường lỗi cụ thể**? Có thể dùng kết quả A để khẳng định chương trình có bug thật không?

### Gợi ý đáp án

- **Bài 1:** Khoảng nhỏ nhất là `[2,8]`. Các giá trị dư gồm `3, 5, 6, 7`. Chỉ từ khoảng không thể loại khả năng `x == 5` dù nó không thuộc tập cụ thể.
- **Bài 2:** `C = {-2, 2}`; join trong miền khoảng thành `[-2,2]`, chứa `0` dù không có đường thực nào gán `0`. Cảnh báo chia cho 0 có thể là false positive.
- **Bài 3:** Có, vì `{1,3} ⊆ {1,2,3,4}`. Không thể kết luận lỗi thật: giá trị `2` chỉ nằm trong xấp xỉ, không nằm trong tập thực.
- **Bài 4:** Widening giúp đạt trạng thái ổn định nhanh trong miền có chuỗi tăng dài/vô hạn. `[0,+∞]` bao phủ nhưng mất thông tin cận trên, có thể tạo cảnh báo dư.
- **Bài 5:** Cần giữ quan hệ `enabled == true ⇒ result != null`. Nếu giữ các biến độc lập và join thành `MaybeNull`, analyzer có thể báo sai ở nhánh được bảo vệ.
- **Bài 6:** A chỉ nói mô hình **chưa loại trừ** lỗi; B là witness thực tế. Không thể suy ra bug thật từ A khi chưa kiểm tra tính khả thi.

## 14. Những điều cần ghi nhớ

- **Tập hành vi thực** là mọi trạng thái/đường đi có thể xảy ra theo ngữ nghĩa và đầu vào được xét; các test chỉ quan sát một phần của tập đó.
- **Xấp xỉ bảo thủ theo hướng trên** bảo đảm: `Reach(p) ⊆ γ(A(p))`. Mô hình có thể bao phủ cả các trạng thái không xảy ra thực.
- Nếu một tập trừu tượng sound **không chứa trạng thái lỗi**, có thể kết luận an toàn đối với thuộc tính đã mô hình hóa; nếu nó **chứa trạng thái lỗi**, cần kiểm tra thêm vì có thể là false positive.
- **Miền trừu tượng và join** quyết định thông tin nào bị mất. Miền khoảng `[-1,1]` không giữ được thực tế “chỉ `-1` hoặc `1`”, nên có thể cảnh báo chia cho 0 giả.
- **Hàm chuyển** phải tôn trọng ngữ nghĩa thực của Java, kể cả overflow, exception, nhánh và lời gọi; nếu thiếu đường thực thì không còn bảo đảm bao phủ.
- **Fixpoint và widening** cho phép phân tích vòng lặp kết thúc với chi phí hữu hạn, nhưng thường phải đánh đổi độ chính xác.
- **Soundness luôn có phạm vi và giả định**. Khi triage trong IDE/build/CI, hãy tìm đường đi cụ thể, điều kiện, trạng thái trừu tượng và dữ liệu mà công cụ có hoặc chưa có.

**Thuật ngữ:** concrete semantics, collecting semantics, reachable states, abstract interpretation, abstract domain, concretization, abstraction, over-approximation, under-approximation, join, transfer function, soundness, completeness, false positive, false negative, interval domain, path sensitivity, fixpoint, widening, narrowing.

**Tham khảo nền tảng:** Patrick Cousot và Radhia Cousot, *Abstract Interpretation: A Unified Lattice Model for Static Analysis of Programs by Construction or Approximation of Fixpoints* (1977); các khái niệm ngữ nghĩa Java trong *Java Language Specification*. Những sơ đồ, hàm chuyển và cảnh báo minh họa trong bài nhằm giải thích nguyên lý, không đại diện cho kết quả bảo đảm của một công cụ cụ thể.
