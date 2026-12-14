# Phân biệt đầu vào được suy ra với lỗi đã được xác nhận bằng thực thi

Trong **thực thi ký hiệu** (*symbolic execution*), một công cụ phân tích tĩnh có thể thay đầu vào cụ thể bằng các **biến ký hiệu**, lần theo các nhánh của chương trình và tạo ra **ràng buộc đường đi** (*path constraints*). Bộ giải SMT/SAT có thể tìm một bộ giá trị thỏa các ràng buộc ấy. Nhưng có một khác biệt rất quan trọng: **đầu vào được bộ giải suy ra** là một *ứng viên có thể kích hoạt hành vi theo mô hình phân tích*; **lỗi đã được xác nhận bằng thực thi** có bằng chứng chương trình thực tế đã chạy với đầu vào, phiên bản và môi trường xác định rồi biểu hiện hành vi cần kiểm tra.

Bài học này thuộc chương **Thực thi ký hiệu** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu là sử dụng kết quả phân tích mã nguồn/bytecode Java một cách chính xác: hiểu luồng điều khiển và luồng dữ liệu dẫn đến một cảnh báo, đánh giá giả định của công cụ, phát hiện false positive và biến ứng viên lỗi thành ca kiểm thử đáng tin cậy trong IDE, build hoặc CI.

Sau bài học, bạn sẽ có thể:

- Phân biệt **điều kiện đường đi**, **mô hình thỏa mãn ràng buộc**, **đầu vào kiểm thử** và **bằng chứng quan sát lỗi**.
- Giải thích ý nghĩa của kết quả **SAT**, **UNSAT** và **UNKNOWN** trong phạm vi mô hình và giới hạn giải.
- Đi từng bước qua ví dụ Java với đầu vào suy ra từ ràng buộc, rồi xác nhận bằng JUnit.
- Nhận ra khi nào mô hình toán học, môi trường/framework, đường gọi hoặc độ sâu phân tích khiến đầu vào suy ra không kích hoạt lỗi thực tế.
- Phân loại kết quả một cách có căn cứ: ứng viên, tái hiện được, không tái hiện được, hoặc chưa đủ bằng chứng.

## 1. Bốn thứ phải phân biệt

| Khái niệm | Có gì trong tay? | Kết luận được phép rút ra |
| --- | --- | --- |
| **Đường đi ký hiệu** (*symbolic path*) | Chuỗi nhánh và biểu thức biểu diễn các điều kiện phải thỏa để đi theo đường đó | Đường đó **có thể khả thi theo mô hình** nếu ràng buộc có nghiệm |
| **Mô hình từ bộ giải** (*solver model*) | Một phép gán giá trị cho biến ký hiệu thỏa công thức được gửi đến solver, ví dụ `count = 1` | Đây là **đầu vào ứng viên**, chưa chứng minh ứng dụng đã thực sự chạy đường ấy |
| **Lần thực thi kiểm chứng** (*replay / concrete execution*) | Bản build, dữ liệu đầu vào, môi trường, log/trace và kết quả chạy thật | Xác định được ứng dụng **đã biểu hiện gì** trong điều kiện thử nghiệm |
| **Lỗi được xác nhận** (*confirmed defect*) | Hành vi tái hiện được **và** có căn cứ rằng hành vi đó vi phạm hợp đồng, yêu cầu hoặc thuộc tính an toàn | Có bằng chứng về **lỗi trong phạm vi thử nghiệm**; mức độ ảnh hưởng/bảo mật vẫn cần đánh giá riêng |

Một test thật sự ném exception là **bằng chứng về exception đã xảy ra**. Tuy vậy, nó chưa tự chứng minh đây là bug: có API cố ý ném `IllegalArgumentException` khi nhận đầu vào không hợp lệ. Để gọi là **lỗi**, cần đối chiếu hành vi được quan sát với **đặc tả mong đợi**.

Ngược lại, việc solver báo `SAT` và sinh đầu vào không có nghĩa chương trình đích đã được thực thi. Bộ giải chỉ chứng minh rằng **các ràng buộc đã mô hình hóa** có một nghiệm, dưới ngữ nghĩa toán học hoặc bit-vector được chọn.

## 2. Thực thi ký hiệu suy luận từ đâu?

Giả sử một phương thức nhận `int amount` và `int count`. Trong thực thi thường, Java chạy với giá trị cụ thể, chẳng hạn `amount = 12`, `count = 3`. Trong thực thi ký hiệu, analyzer dùng những ký hiệu `A`, `C` chưa biết giá trị để biểu diễn đầu vào.

Một **trạng thái ký hiệu** có thể chứa:

- **Vị trí điều khiển:** câu lệnh/bytecode đang xét, đường gọi hiện tại.
- **Môi trường ký hiệu:** biến Java được ánh xạ tới biểu thức theo `A`, `C` hoặc các giá trị ký hiệu mới.
- **Điều kiện đường đi** `PC`: công thức phải đúng để đi theo chuỗi nhánh đã chọn.
- **Trạng thái heap/alias (nếu có):** tham chiếu, field, phần tử mảng, đối tượng và quan hệ trỏ tới.
- **Thông tin exception hoặc kết quả:** trạng thái bình thường, đường ném lỗi, điều kiện dẫn tới sink.

Ở đầu một phương thức chưa có điều kiện, thường đặt:

\[
PC_0 = \mathrm{true}
\]

Khi đến `if (count >= 0)`, một đường nhận thêm `C \ge 0`; đường còn lại nhận `C < 0`. Công cụ có thể gửi công thức từng đường tới solver để xem chúng **khả thi theo mô hình** hay không.

```mermaid
flowchart TD
    A[Đầu vào ký hiệu A và C] --> B{Điều kiện if}
    B -->|Nhánh đúng| C[Thêm điều kiện vào PC]
    B -->|Nhánh sai| D[Thêm phủ định vào PC]
    C --> E[Giải ràng buộc]
    D --> E
    E --> F{Kết quả}
    F -->|SAT| G[Đầu vào ứng viên]
    F -->|UNSAT| H[Loại đường đó trong mô hình]
    F -->|UNKNOWN| I[Chưa kết luận được]
    G --> J[Chạy lại bản build thực]
    J --> K[Quan sát và so với đặc tả]
```

**Không phải mọi analyzer đều giải tất cả đường đi.** Công cụ có thể giới hạn số nhánh, độ sâu gọi hàm, số vòng lặp, thời gian solver hoặc chỉ kiểm tra một số thuộc tính. Vì vậy “không tìm thấy đầu vào” có thể phản ánh **giới hạn tìm kiếm**, không phải chứng minh chương trình không có lỗi.

## 3. Ví dụ Java: bộ giải tìm được đầu vào dẫn đến chia cho 0

Xét một phương thức cố ý có sai sót:

```java
final class Pricing {
    static int costPerRemainingItem(int total, int items) {
        if (total < 0 || items < 0) {
            throw new IllegalArgumentException("negative input");
        }

        int remaining = items - 1;
        return total / remaining;
    }
}
```

Giả sử yêu cầu nghiệp vụ là: **hàm phải xử lý rõ ràng mọi đầu vào không âm**, không được bất ngờ ném `ArithmeticException` khi số phần tử còn lại bằng 0. Phương thức đã kiểm tra số âm, nhưng không xử lý `items == 1` trước phép chia.

### 3.1. Thay tham số bằng ký hiệu

Đặt `T` là giá trị ký hiệu cho `total` và `N` cho `items`. Ban đầu:

\[
PC = \mathrm{true}
\]

Để tới lệnh chia theo luồng bình thường, điều kiện `total < 0 || items < 0` phải **sai**:

\[
PC_1 = (T \ge 0) \land (N \ge 0)
\]

Sau phép gán `remaining = items - 1`, giá trị ký hiệu của `remaining` là:

\[
R = N - 1
\]

Phép chia số nguyên `total / remaining` sẽ ném `ArithmeticException` do **mẫu số 0** nếu:

\[
R = 0
\]

Do đó đường tới sự kiện chia cho 0 có ràng buộc:

\[
PC_{\mathrm{error}} =
(T \ge 0) \land (N \ge 0) \land (N-1=0)
\]

### 3.2. Bộ giải trả một nghiệm

Công thức trên thỏa được, ví dụ:

```text
SAT
total = 12
items = 1
remaining = 0
```

Giá trị `12` chỉ là một lựa chọn của solver cho biến `T`; bất cứ giá trị `total` không âm nào cũng phù hợp với ràng buộc này. Giá trị **quyết định lỗi** là `items == 1`.

Tại thời điểm này, ta có **ứng viên phản ví dụ** (*candidate counterexample*): nếu các điều kiện truy cập hàm và ngữ nghĩa thực thi khớp với mô hình, việc chạy Java với `(12, 1)` sẽ đi tới phép chia cho 0. Ta **chưa có** bằng chứng rằng ứng dụng đã thực thi lời gọi đó.

### 3.3. Dấu vết giải thích được

| Bước | Trạng thái/điều kiện của ứng viên | Kết quả trong mô hình |
| --- | --- | --- |
| Vào hàm | `T = 12, N = 1` | Đầu vào khớp kiểu `int` |
| Guard | `T >= 0 && N >= 0` | Không ném `IllegalArgumentException` |
| Tính `remaining` | `N - 1 = 0` | Mẫu số trở thành 0 |
| `total / remaining` | `12 / 0` | Theo ngữ nghĩa phép chia số nguyên Java, ném `ArithmeticException` |

Một báo cáo SAST tốt nên cho người đọc thấy **vị trí phép chia**, **chuỗi ràng buộc** và **đầu vào được đề xuất**. Nếu chỉ ghi “possible division by zero” mà không có đường đi, công việc xác minh sẽ khó hơn.

## 4. Xác nhận bằng chạy Java và JUnit

Để chuyển **ứng viên** thành **sự kiện quan sát được**, cần chạy **đúng bản triển khai** với đầu vào tương ứng. Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void reproducesArithmeticExceptionForOneItem() {
        assertThrows(
                ArithmeticException.class,
                () -> Pricing.costPerRemainingItem(12, 1));
    }
}
```

Nếu test chạy **trên mã `Pricing` ở trên**, nó xác nhận lời gọi `costPerRemainingItem(12, 1)` thực sự ném `ArithmeticException`. Trong Java, phép chia hai số nguyên với mẫu số bằng 0 gây ra exception này. Đây là **bằng chứng động cụ thể**, độc lập với việc bộ giải từng suy ra cặp `(12,1)`.

Cần giữ tách biệt ba câu hỏi:

1. **Có tái hiện được hành vi không?** Với mã ở trên, test chứng minh `ArithmeticException` đã xảy ra.
2. **Có vi phạm yêu cầu không?** Chỉ có thể gọi đây là lỗi nếu hợp đồng của `costPerRemainingItem` yêu cầu xử lý trường hợp `items == 1` theo cách khác.
3. **Tác động thực tế là gì?** Có request hay đường gọi thực nào truyền giá trị này tới hàm? Exception có bị xử lý ở tầng cao hơn không? Có gây gián đoạn, lộ dữ liệu hay chỉ là từ chối đầu vào hợp lệ?

Nếu yêu cầu quy định `items > 1`, phương thức cần **thực thi tiền điều kiện** rõ ràng, ví dụ:

```java
static int costPerRemainingItem(int total, int items) {
    if (total < 0 || items <= 1) {
        throw new IllegalArgumentException(
                "total must be nonnegative and items must be above one");
    }
    return total / (items - 1);
}
```

Khi đó `items == 1` được từ chối **có chủ đích** và test cần xác nhận `IllegalArgumentException` theo hợp đồng mới. Nếu nghiệp vụ phải **cho phép** `items == 1`, giải pháp phải định nghĩa ý nghĩa kết quả cho trường hợp không còn phần tử; không thể tự chọn giá trị trả về mà không hiểu yêu cầu.

### Bộ chứng cứ tối thiểu khi xác nhận

- Commit hoặc hash bản build, phiên bản JDK và cấu hình chạy.
- Giá trị đầu vào đã dùng, bao gồm cách gọi qua API, test hoặc caller.
- Test/harness có thể chạy lại; nếu cần, dữ liệu seed và các bước thiết lập môi trường.
- Exception/stack trace hoặc assertion lỗi, cùng vị trí mã thực sự đi qua.
- Hợp đồng hoặc bất biến bị vi phạm, và phân loại mức ảnh hưởng theo ngữ cảnh.

Một assertion `assertThrows(...)` được dùng trong **test tái hiện** có thể chủ động **mong đợi exception**, nên test “xanh” không có nghĩa chương trình không có bug. Nó chỉ cho biết hành vi đã xảy ra đúng như kiểm thử đang mô tả. Nếu muốn kiểm tra **bản sửa**, cần một test thể hiện hành vi mong đợi sau sửa và các trường hợp biên phù hợp.

## 5. SAT, UNSAT, UNKNOWN không đồng nghĩa với ba mức độ lỗi

Khi solver nhận một công thức ràng buộc, nó có thể trả về:

| Kết quả | Nghĩa trong phạm vi bài toán solver | Không nên suy ra |
| --- | --- | --- |
| **SAT** (*satisfiable*) | Có ít nhất một phép gán thỏa các ràng buộc được mã hóa | Chương trình thực tế đã chạy, lỗi đã được tái hiện, hoặc lỗ hổng đã khai thác được |
| **UNSAT** (*unsatisfiable*) | Không có nghiệm cho **công thức được gửi tới solver** dưới ngữ nghĩa đã chọn | Không có bug ở mọi đường đi, mọi input, mọi phiên bản và mọi môi trường |
| **UNKNOWN** | Solver chưa chứng minh được SAT/UNSAT theo năng lực/giới hạn hiện tại | Đường chắc chắn an toàn hoặc chắc chắn có lỗi |

Ví dụ ràng buộc:

\[
(x > 5) \land (x < 0)
\]

là **UNSAT** đối với số nguyên thông thường. Nó không thể mô tả một giá trị `x` thỏa cả hai điều kiện. Nhưng nếu công cụ chỉ kiểm tra các đường đi tới độ sâu 10 nhánh và báo không có phản ví dụ, đó **không tương đương** với solver đã chứng minh mọi đường đi không có lỗi.

Một kết quả **SAT** cũng phải được kiểm tra **không gian nghiệm**: solver có thể cho giá trị biểu tượng nằm ngoài miền kiểu Java nếu mô hình thiếu giới hạn kiểu, hoặc cho giá trị chỉ hợp lệ dưới stub của thư viện. Nếu bộ giải trả một mô hình gồm đối tượng, chuỗi hoặc heap, việc dựng thành input runtime có thể phức tạp hơn việc in một con số.

### Phân biệt kết luận theo phạm vi

- **“SAT cho đường P”**: đường P có nghiệm trong công thức đã mô hình hóa.
- **“Đường P được chạy trong unit test”**: bằng chứng động đã đi theo P ở bản build/test cụ thể.
- **“Không tìm thấy đường lỗi”**: công cụ có thể đã hết ngân sách tìm kiếm hoặc thiếu mô hình.
- **“UNSAT của tất cả đường lỗi trong phạm vi được mô hình hóa đầy đủ”**: có thể hỗ trợ bảo đảm mạnh hơn, nhưng phải nêu rõ phạm vi, giả định, semantics và giới hạn chứng minh.

Không nên dùng một chữ **“đã chứng minh an toàn”** nếu thực tế chỉ mới có vài kết quả UNSAT cho những nhánh công cụ đã khám phá.

## 6. Ngữ nghĩa Java có thể làm đầu vào suy ra sai nếu mô hình chưa đúng

Một rủi ro lớn trong symbolic execution là giải đúng **công thức sai**. Công cụ có thể đã mã hóa một phép toán hoặc API khác với hành vi Java chạy thật.

### 6.1. Tràn số `int`: số nguyên toán học khác bit-vector 32 bit

Xét:

```java
static boolean wrapsAround(int x) {
    return x + 1 <= x;
}
```

Nếu coi `x` là **số nguyên toán học không giới hạn**, điều kiện `x + 1 <= x` là **UNSAT**. Nhưng Java `int` có dấu 32 bit và phép cộng thông thường tràn theo ngữ nghĩa Java. Với:

```java
wrapsAround(Integer.MAX_VALUE); // true
```

Phép cộng `Integer.MAX_VALUE + 1` thành `Integer.MIN_VALUE`; điều kiện trên là `true`. Vì vậy symbolic execution muốn nhận diện đúng đường này phải mô hình hóa **số nguyên Java có độ rộng cố định**, chẳng hạn dùng **bit-vector 32 bit với so sánh có dấu**, hoặc một mã hóa tương đương có xử lý overflow.

Đây là trường hợp mô hình quá đơn giản có thể dẫn đến **false negative** (bỏ sót đường thực). Ngược lại, một model toán học cho phép giá trị lớn hơn `Integer.MAX_VALUE` làm input `int` cũng có thể tạo một “ứng viên” không truyền trực tiếp được vào chương trình Java.

### 6.2. Chia số nguyên, số thực và exception

- Với số nguyên Java, phép chia cho 0 ném `ArithmeticException`.
- Với phép chia `float`/`double` theo IEEE 754, việc chia cho 0 thường cho `Infinity`, `-Infinity` hoặc `NaN` theo toán hạng, **không** tự ném `ArithmeticException` như phép chia số nguyên.
- `/` trên số nguyên có cắt phần thập phân về 0; với trường hợp `Integer.MIN_VALUE / -1`, kết quả `int` là `Integer.MIN_VALUE` theo ngữ nghĩa overflow xác định.

Nếu solver dùng phép chia thực hoặc số nguyên toán học mà không mã hóa chính xác loại `int`, nó có thể suy ra điều kiện nhánh và kết quả sai. Khi đọc một cảnh báo, hãy hỏi **toán tử và kiểu đã được mô hình hóa thế nào**.

### 6.3. Null, ngoại lệ và thời điểm gán

```java
static int firstCharLength(String input) {
    int length = input.length();
    return length;
}
```

Nếu `input == null`, lời gọi `length()` gây `NullPointerException` và phép gán vào `length` **không hoàn tất**. Một mô hình chỉ cho rằng mọi lệnh gọi đều trả về bình thường có thể tiếp tục đường đi không tồn tại, hoặc bỏ lỡ đường exception.

Với các lời gọi có side effect, analyzer còn phải giữ đúng thứ tự đánh giá, cập nhật heap và cách exception chuyển điều khiển qua `catch`/`finally`. Nếu cần kiểm chứng lỗi thực, harness cũng phải tái tạo đúng trường hợp exception và luồng chạy.

### 6.4. Chuỗi, mảng, alias và môi trường

Ràng buộc trên `String` có thể đòi hỏi mô hình ký tự, Unicode, độ dài và API chuẩn; ràng buộc trên mảng phải xét `length`, chỉ số và quan hệ giữa tham chiếu. Đối tượng tạo bằng reflection, dữ liệu từ network, database hay framework có thể không có mô hình đầy đủ.

Một solver báo SAT cho phép so sánh trên chuỗi có thể chỉ phản ánh **mô hình thay thế** của thư viện. Nếu runtime dùng một thư viện hoặc phiên bản khác, cặp giá trị suy ra có thể không kích hoạt nhánh mục tiêu.

## 7. Mô hình đường đi khả thi chưa chắc là đường đi của ứng dụng

Xét một helper:

```java
static int getAt(int[] values, int index) {
    return values[index];
}
```

Nếu phân tích method một cách độc lập và coi cả `values` lẫn `index` là đầu vào tự do, analyzer có thể suy ra:
- `values` là mảng dài 2;
- `index = 2`;
- Lệnh đọc `values[2]` gây `ArrayIndexOutOfBoundsException` nếu thực thi.

Đây là một ứng viên đúng theo **hợp đồng Java của mảng**. Nhưng trong ứng dụng, có thể caller duy nhất đã xác thực `0 <= index && index < values.length` trước khi gọi helper. Khi đó cặp đầu vào trên **không đi qua caller đã được chứng minh**, dù vẫn kích hoạt lỗi nếu gọi trực tiếp helper.

Phải tách hai phạm vi:

1. **Khả năng lỗi của chính phương thức với tham số tự do.**
2. **Khả năng tiếp cận lỗi từ một entrypoint ứng dụng đã xác định**, với hợp đồng và cấu hình thực tế.

Nếu helper được công khai cho nhiều caller, “caller hiện tại luôn kiểm tra” có thể chưa đủ bảo đảm cho các caller tương lai. Ngược lại, cảnh báo mức ứng dụng cần xét **đúng entrypoint** trước khi đánh giá mức ưu tiên.

### Các nguyên nhân khiến đầu vào ứng viên không tái hiện được

| Nguyên nhân | Ví dụ | Cách xác minh |
| --- | --- | --- |
| **Thiếu ràng buộc từ caller** | API đã kiểm tra độ dài mảng trước lời gọi | Truy theo call graph và hợp đồng tiền điều kiện |
| **Sai mô hình số học/kiểu** | Solver dùng số nguyên vô hạn thay cho Java `int` | Kiểm tra bit-width, signedness, conversion và overflow |
| **Stub thư viện quá rộng** | Mô hình cho hàm trả về null dù API có hậu điều kiện khác | Đối chiếu library summary và phiên bản thực |
| **Thiếu trạng thái heap/alias** | Hai biến tham chiếu cùng đối tượng nhưng được coi độc lập | Đối chiếu object graph và side effect |
| **Framework chưa được mô hình hóa** | Handler chỉ được gọi qua validation hoặc proxy | Tái hiện qua môi trường framework tương ứng |
| **Khác bản build hoặc cấu hình** | Test chạy code khác, feature flag khác | Ghi commit, dependency, JDK, config và đường triển khai |
| **Ràng buộc môi trường không dựng được** | Cần trạng thái DB hoặc quyền truy cập cụ thể | Dùng fixture/môi trường thử nghiệm có kiểm soát |
| **Giới hạn tìm kiếm** | Loop unrolling/call depth không đủ hoặc path bị cắt | Xem giới hạn engine và mở rộng kiểm tra khi cần |

**Không tái hiện được** chưa tự chứng minh cảnh báo là false positive. Có thể test thiếu bước thiết lập, dữ liệu không đúng, môi trường khác hoặc lỗi phụ thuộc timing. Đặt trạng thái **chưa xác minh** nếu còn thiếu bằng chứng quyết định.

## 8. Từ đầu vào ứng viên đến xác nhận: một quy trình có thể kiểm tra lại

Khi một engine trả về mẫu đầu vào, quy trình hữu ích là:

1. **Xác định phát hiện cần kiểm tra:** ví dụ “phép chia có mẫu số 0 tại dòng X” hoặc “chỉ số vượt giới hạn”.
2. **Lưu ràng buộc và đường đi:** nhánh nào đúng/sai, biến ký hiệu nào tương ứng với tham số nào, mô hình có giả định gì.
3. **Dựng đầu vào thực:** chuyển model thành `int`, `String`, đối tượng, request hay fixture đúng kiểu và đúng tiền điều kiện.
4. **Chạy trên bản build xác định:** ưu tiên một unit test nhỏ khi đủ; dùng integration test khi hành vi phụ thuộc framework, DB hoặc hạ tầng.
5. **Xác nhận đường đi:** kết hợp assertion, stack trace, log, trace hoặc mã instrument nếu cần để biết đúng câu lệnh đã chạy.
6. **Đối chiếu yêu cầu:** exception là hành vi mong đợi, hay vi phạm tính đúng đắn và an toàn?
7. **Lưu ca hồi quy và sửa nguyên nhân:** test phải thể hiện hành vi mong đợi; sau sửa, chạy lại test và phân tích tĩnh.

```mermaid
flowchart TD
    A[SAT: mô hình thỏa ràng buộc] --> B[Chuyển thành input/harness]
    B --> C[Chạy Java trên bản build xác định]
    C --> D{Tái hiện đường đi và sự kiện?}
    D -->|Có| E[Đối chiếu đặc tả và tác động]
    D -->|Không| F[Kiểm tra mô hình, caller, môi trường]
    E --> G{Vi phạm hợp đồng?}
    G -->|Có| H[Xác nhận lỗi, lưu regression test]
    G -->|Không| I[Hành vi hợp lệ theo hợp đồng]
    F --> J[Giữ chưa xác minh hoặc điều chỉnh model]
```

Cách phân loại như trên giữ sự khác biệt giữa **phát hiện khả dĩ**, **hành vi đã quan sát** và **đánh giá lỗi**. Đây là cơ sở để các nhóm phát triển và bảo mật dùng chung kết quả mà không đánh đồng mọi SAT với một lỗ hổng thực tế.

## 9. Thực thi ký hiệu, kiểm thử và concolic testing khác nhau thế nào?

| Phương pháp | Đầu vào/đường đi được chọn bằng gì? | Bằng chứng điển hình |
| --- | --- | --- |
| **Symbolic execution** | Ký hiệu hóa đầu vào, tích lũy ràng buộc, giải công thức để khám phá đường có thể đi | Path constraints, SAT/UNSAT, model và ứng viên phản ví dụ |
| **Concrete unit/integration test** | Dữ liệu test cụ thể, setup và oracle đã định nghĩa | Hành vi của bản build thực trong môi trường chạy |
| **Fuzzing** | Sinh/biến đổi nhiều input, có thể dựa trên coverage phản hồi | Crash, assertion failure hoặc dữ liệu kích hoạt hành vi |
| **Concolic execution** (*concrete + symbolic*) | Vừa chạy với input cụ thể, vừa theo dõi điều kiện ký hiệu; dùng solver sinh input cho đường tiếp theo | Trace thật kết hợp constraints và input sinh thêm |

Một công cụ concolic **có thể** đã chạy chương trình thật với một số input; nhưng **input mới** nó vừa suy ra bằng solver vẫn chưa được gọi là “đã xác nhận” cho tới khi được chạy và quan sát. Phân loại theo **bằng chứng cho từng phát hiện**, không chỉ theo nhãn của công cụ.

Symbolic execution còn có thể dùng mô hình thực thi ở mức bytecode hoặc biểu thức toán học, khác với việc chạy trực tiếp JVM trên mã gốc. Một kết quả được “trải qua engine symbolic” không tự động là bằng chứng runtime, trừ khi engine đã thực hiện concrete replay có thể kiểm tra.

## 10. Path explosion, vòng lặp và giới hạn của kiểm chứng

Mỗi `if` có thể tách trạng thái ký hiệu thành hai đường. Nếu có `n` điều kiện độc lập, số đường tiềm năng có thể tăng theo cấp số nhân, tới khoảng `2^n`. Vòng lặp và đệ quy có thể tạo số đường không giới hạn nếu số lần lặp không bị chặn.

Để hoàn tất, công cụ có thể:

- Giới hạn số lần unroll vòng lặp hoặc độ sâu đệ quy.
- Dừng khám phá những đường có PC **UNSAT**.
- Hợp trạng thái, tóm tắt phương thức hoặc dùng diễn giải trừu tượng để giảm số đường.
- Ưu tiên đường gần điểm rủi ro hoặc đường chưa có coverage.
- Đặt timeout solver, giới hạn bộ nhớ và ngân sách đường đi.
- Dùng heuristic hoặc truy vết từng phần khi model thư viện quá phức tạp.

Các lựa chọn này ảnh hưởng **phạm vi đã kiểm tra**. Chẳng hạn, một lỗi chỉ xuất hiện sau 11 lần lặp sẽ không được tìm thấy nếu engine cắt ở 10 lần và không có một phương pháp suy luận khác bù vào.

**Không tìm thấy phản ví dụ trong giới hạn tìm kiếm** nên được báo đúng như vậy. Tương tự, một phản ví dụ dưới mô hình quá rộng có thể là false positive. Muốn tăng độ tin cậy, phải hiểu cả **giới hạn khám phá** và **độ trung thực của mô hình**.

## 11. Ứng viên bảo mật cần thêm bước đánh giá khả năng khai thác

Trong SAST, symbolic execution có thể hỗ trợ xác định một **đường source–sink**: dữ liệu từ request hoặc file đi tới hàm nhạy cảm qua phép gán, nhánh điều kiện và lời gọi. Solver có thể đưa ra input thỏa điều kiện để đi đến sink.

Tuy nhiên, một cảnh báo bảo mật cần tách:

1. **Reachability:** đường dẫn đó có thể được thực thi từ entrypoint thực của ứng dụng không?
2. **Feasibility:** điều kiện nhánh có nghiệm dưới ngữ nghĩa Java và môi trường không?
3. **Controllability:** nguồn dữ liệu có thực sự do tác nhân bên ngoài điều khiển tới mức cần thiết không?
4. **Sink semantics:** API nhạy cảm xử lý input như thế nào; có parameterization, encoding hoặc rào chắn phù hợp không?
5. **Impact:** nếu đường được thực thi, điều gì xảy ra với quyền, dữ liệu hoặc tính sẵn sàng của hệ thống?

Ví dụ, **có thể đi tới `Statement.executeQuery(sql)`** chưa tự chứng minh SQL injection. Cần chứng minh dữ liệu đầu vào ảnh hưởng tới **cấu trúc truy vấn** theo đường đi khả thi; dùng `PreparedStatement` với tham số giá trị có tác dụng khác với ghép chuỗi SQL. Ngược lại, test chỉ xác nhận một request bình thường trả HTTP 200 không chứng minh đường dữ liệu độc hại không tồn tại.

Khi kiểm chứng cảnh báo bảo mật, nên tái hiện trong môi trường thử nghiệm được phép, với dữ liệu kiểm thử phù hợp. “Chạy được một request” là bằng chứng hành vi; “khai thác thành công và có tác động” đòi hỏi ngữ cảnh chứng minh bổ sung.

## 12. Đọc cảnh báo từ IDE, build và CI theo từng lớp bằng chứng

Một báo cáo có thể viết:

> Potential divide-by-zero at `Pricing.costPerRemainingItem`. Candidate model: `total=12`, `items=1`. Path: `items>=0`, `remaining=items-1`, `remaining==0`.

Từ cảnh báo này, người review nên hỏi:

| Câu hỏi | Bằng chứng cần tìm |
| --- | --- |
| Đầu vào có được **suy ra** hay đã được **chạy**? | Trường `solver model`/`candidate` so với log `replay` và kết quả test |
| Đường đi gồm các nhánh nào? | `PC`, vị trí nhánh, bản đồ nguồn–bytecode |
| Mô hình phép toán có đúng với Java không? | `int`/`long`, overflow, ngoại lệ, nullness, API summaries |
| Đường gọi có thể tới từ ứng dụng không? | Entry point, caller, framework, validation và cấu hình |
| Có tái hiện trên bản build chính xác không? | JUnit/integration test, input, JDK, dependency, stack trace |
| Hành vi có vi phạm yêu cầu không? | Hợp đồng API, invariant và chính sách xử lý lỗi |
| Nếu chưa tái hiện, còn thiếu gì? | Fixture, điều kiện môi trường, alias, timing, ngân sách tìm kiếm |

Trong **IDE**, đầu vào ứng viên và đường đi giúp lập trình viên viết test đúng nhánh. Trong **build hoặc CI**, có thể chạy lại các witness đã xác thực, lưu regression test, và dùng kết quả xác minh để ưu tiên cảnh báo mới.

Các công cụ Java như Error Prone, PMD, SpotBugs và các engine phân tích bảo mật chuyên sâu có **khả năng phân tích khác nhau**; không nên giả định mọi cảnh báo của chúng đều được tạo từ solver hoặc cung cấp input witness. Một công cụ chỉ dùng mẫu cú pháp không nhất thiết có path constraints; một engine symbolic có thể trả model; một pipeline tích hợp có thể chạy test thực tế sau khi tìm model. **Tính chất bằng chứng đến từ quy trình thực sự đã chạy**, không đến từ tên thương mại của công cụ.

### Trạng thái triage đề xuất

| Trạng thái | Tiêu chí gắn nhãn |
| --- | --- |
| **Ứng viên từ mô hình** | Có đường symbolic và/hoặc SAT model, chưa chạy replay |
| **Đã tái hiện hành vi** | Có test/log/trace chứng minh sự kiện xảy ra trên bản build đã nêu |
| **Lỗi được xác nhận** | Hành vi tái hiện và đã đối chiếu cho thấy vi phạm yêu cầu hoặc thuộc tính an toàn |
| **Không tái hiện được, đang điều tra** | Replay chưa thấy sự kiện; chưa loại trừ sai lệch môi trường hoặc mô hình |
| **False positive có căn cứ** | Có bằng chứng đường báo không khả thi hoặc mô hình công cụ không khớp hệ thống trong phạm vi được đánh giá |
| **Ngoài phạm vi/không xác định** | Còn thiếu entrypoint, dữ liệu, thời gian phân tích hoặc mô hình cần thiết |

Tránh gắn “false positive” chỉ vì một lần test không kích hoạt lỗi. Cũng tránh gắn “confirmed defect” chỉ vì solver có nghiệm mà không có bằng chứng và hợp đồng.

## 13. Viết một hồ sơ xác minh có thể kiểm toán

Khi dùng kết quả của symbolic execution để xử lý cảnh báo, nên ghi ngắn gọn một hồ sơ:

```text
Phát hiện: Potential ArithmeticException - integer division by zero
Mã: Pricing.costPerRemainingItem(int total, int items)
Điều kiện đường đi: total >= 0 && items >= 0 && items - 1 == 0
Kết quả solver: SAT
Input ứng viên: total = 12, items = 1
Ngữ nghĩa được mô hình: Java signed 32-bit int
Trạng thái ban đầu: CANDIDATE

Replay:
  Bản build: <commit-or-artifact-id>
  JDK: <version-used>
  Test: PricingTest.reproducesArithmeticExceptionForOneItem
  Quan sát: ArithmeticException tại phép chia
  Trạng thái sau replay: BEHAVIOR_REPRODUCED

Đánh giá yêu cầu:
  Contract: đầu vào không âm phải được xử lý rõ ràng
  Phân loại: DEFECT_CONFIRMED (theo contract đã nêu)
  Hành động: sửa guard/hợp đồng, thêm regression test cho biên items=1
```

Các giá trị trong dấu góc như `<commit-or-artifact-id>` là **chỗ cần điền**, không phải bằng chứng test thật đã diễn ra cho bài học này. Hồ sơ mẫu chủ ý tách **thông tin solver**, **thông tin replay** và **phán đoán theo yêu cầu nghiệp vụ**.

Khi chưa có môi trường chạy, giữ hồ sơ ở trạng thái `CANDIDATE` cùng công thức/đường đi để người khác tái hiện. Khi có test nhưng thiếu đặc tả, có thể ghi `BEHAVIOR_REPRODUCED` mà chưa gắn nhãn bug.

## 14. Bài tập tự kiểm tra

**Bài 1 – SAT hay lỗi đã được xác nhận?**

Một symbolic executor đưa ra `x=0` cho đường `return 100 / x;` và solver báo SAT. Không có unit test hay runtime log. Có được viết “ứng dụng đã ném `ArithmeticException`” không? Cần làm gì tiếp?

**Bài 2 – Ràng buộc và witness.**

Cho mã:

```java
static int lengthAt(int[] values, int index) {
    if (values == null) {
        return -1;
    }
    return values[index];
}
```

Hãy đưa ra một đầu vào ứng viên gây `ArrayIndexOutOfBoundsException`, và nêu điều kiện cần kiểm tra để biết ứng viên ấy có thể tới qua một API ứng dụng đang dùng hay không.

**Bài 3 – Model số nguyên sai.**

Một bộ giải dùng số nguyên toán học kết luận nhánh `x + 1 <= x` không có nghiệm. Với Java `int`, nhận định đó có luôn đúng không? Nêu một phản ví dụ nếu có.

**Bài 4 – UNSAT theo độ sâu.**

Công cụ chỉ duyệt tối đa 5 lần lặp và không thấy null dereference. Có thể kết luận mọi lần chạy với số lần lặp lớn hơn 5 đều an toàn không? Giải thích.

**Bài 5 – Test xanh nhưng vẫn có lỗi.**

Một test JUnit dùng `assertThrows(ArithmeticException.class, () -> Pricing.costPerRemainingItem(12,1))` và được báo xanh. Kết quả ấy chứng minh điều gì? Vì sao vẫn cần đặc tả để gọi đây là bug?

**Bài 6 – Không tái hiện được.**

Solver sinh đầu vào cho một controller Spring, nhưng test gọi phương thức trực tiếp bằng `new` không thấy lỗi. Liệt kê hai yếu tố khác nhau cần kiểm tra trước khi phân loại false positive.

### Gợi ý đáp án

1. **Không.** Chỉ có ứng viên theo mô hình. Phải chạy đầu vào trên bản build/harness phù hợp, xác nhận đường đi và exception; sau đó đối chiếu hợp đồng.
2. Ví dụ `values = new int[]{10, 20}` và `index = 2`. Khi gọi helper trực tiếp, mảng khác null và truy xuất vượt độ dài. Để kết luận về ứng dụng, cần xem caller/entrypoint có kiểm tra `index < values.length` hay không.
3. **Không.** Với `x = Integer.MAX_VALUE`, Java `int` tràn số khi cộng 1 thành `Integer.MIN_VALUE`; điều kiện là `true`.
4. Không. Giới hạn unrolling không bao phủ những đường cần nhiều lượt hơn, trừ khi có chứng minh hoặc xấp xỉ bổ sung bao phủ chúng.
5. Test xác nhận exception đã xảy ra với input cụ thể; xanh là vì **test mong đợi exception**. Có phải lỗi hay không phụ thuộc vào hợp đồng xử lý `items == 1`.
6. Ví dụ: đường chạy thực cần container/proxy/validation hoặc injection; cấu hình runtime/fixture khác; entrypoint/route không đúng; bản build hoặc phiên bản thư viện khác. Thiếu một lần tái hiện chưa đủ chứng minh mô hình sai.

**Ghi nhớ:** **Solver SAT → đầu vào ứng viên trong mô hình. Concrete replay → hành vi được quan sát trên một bản build và môi trường cụ thể. Đối chiếu với đặc tả → lỗi có thể được xác nhận.** Giữ rạch ròi ba tầng bằng chứng này giúp khai thác symbolic execution trong phân tích tĩnh Java mà không ngộ nhận mô hình là thực tế, không bỏ sót giả định và không vội kết luận false positive hoặc lỗ hổng đã khai thác.
