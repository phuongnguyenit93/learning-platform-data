# Giới hạn phạm vi, độ sâu và số trạng thái của phân tích thực tế

## Mục tiêu học tập

Phân tích tĩnh không chạy chương trình với một đầu vào duy nhất. Nó cần suy luận về nhiều nhánh, vòng lặp, lời gọi Java và trạng thái đối tượng để phát hiện lỗi trước khi chương trình thực thi. Tuy nhiên, **một lượt phân tích thực tế luôn có phạm vi, ngân sách tính toán và các giả định về mô hình**. Kết quả “không có cảnh báo” vì thế không tự động đồng nghĩa “không có lỗi trong toàn bộ ứng dụng”.

Bài này thuộc chương **Độ nhạy phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Các giới hạn được đặt trong ngữ cảnh phân tích mã nguồn và bytecode Java: CFG, luồng dữ liệu, diễn giải trừu tượng, symbolic execution, quy tắc lỗi/bảo mật và triển khai công cụ trong IDE, build, CI.

Sau bài học, bạn có thể:

1. Phân biệt **phạm vi phân tích** (*scope*), **độ sâu phân tích** (*depth*) và **ngân sách số trạng thái/đường đi** (*state/path budget*).
2. Giải thích vì sao bỏ qua một thư viện, chặn ở độ sâu lời gọi hoặc dừng mở vòng lặp có thể làm công cụ không nhìn thấy một đường lỗi.
3. Tính được mức tăng tối đa của số đường đi từ các nhánh boolean độc lập và hiểu cơ chế *path explosion*.
4. Phân biệt **xấp xỉ bảo thủ** (*over-approximation*) với việc **cắt bỏ đường chưa phân tích** (*under-approximation* hoặc phân tích chưa đầy đủ).
5. Đọc đúng kết quả **bug**, **safe trong phạm vi đã chứng minh**, **unknown**, **timeout** và **not analyzed**.
6. Chọn cách điều chỉnh ngân sách, tóm tắt phương thức, bất biến, kiểm thử và ưu tiên quét để xử lý cảnh báo Java trong IDE, build, CI.

## 1. Ba loại giới hạn cần tách riêng

Hãy hình dung analyzer khám phá đồ thị trạng thái của một ứng dụng Java. Mỗi trạng thái có thể chứa vị trí chương trình, giá trị trừu tượng của biến, tập đối tượng có thể trỏ tới, điều kiện nhánh và các sự kiện đã xảy ra.

Ba câu hỏi khác nhau:

| Trục giới hạn | Câu hỏi | Ví dụ trong Java | Rủi ro nếu bị giới hạn |
| --- | --- | --- | --- |
| **Phạm vi** (*scope*) | Công cụ được phép xem **những phần mã hoặc loại hành vi nào**? | Chỉ một module; bỏ qua dependency JAR; không mô hình hóa native method | Đường dữ liệu đi qua phần ngoài phạm vi không được phân tích chính xác |
| **Độ sâu** (*depth*) | Công cụ theo một đường **xa bao nhiêu bước** trước khi dừng, tóm tắt hoặc xấp xỉ? | Chỉ mở 2 lớp lời gọi; mở tối đa 3 lượt vòng lặp; call-string length bằng 1 | Lỗi nằm sau mức giới hạn có thể chưa được nhìn thấy |
| **Số trạng thái/đường đi** (*state/path budget*) | Công cụ giữ và khám phá **bao nhiêu trạng thái khác nhau**? | Tối đa N symbolic states, số đường chờ trong worklist, số truy vấn solver | Có thể gộp nhánh quá thô hoặc bỏ việc khám phá một số đường |

Các trục này liên quan nhưng **không đồng nghĩa**. Phân tích toàn bộ project vẫn có thể chỉ theo lời gọi sâu hai cấp. Một phép phân tích có độ sâu lời gọi lớn vẫn có thể bị ngắt khi số trạng thái bùng nổ. Ngược lại, công cụ chỉ xem một package có thể phân tích rất sâu những phương thức trong package đó.

Ngoài ba trục chính, còn có **thời gian chạy**, **bộ nhớ**, **ngân sách solver**, mức chính xác của call graph/points-to, và độ nhạy theo ngữ cảnh, đường đi, đối tượng, field. Các giới hạn này quyết định độ bao phủ thực tế của một lần quét.

### 1.1. Một ví dụ thường gặp

Giả sử có các lời gọi:

```text
REST endpoint
    -> OrderService.submit(...)
        -> PricingPolicy.validate(...)
            -> CostCalculator.compute(...)
                -> phép chia hoặc phép nhân nguy hiểm
```

Nếu analyzer chỉ kiểm tra `OrderService` như một phương thức độc lập, không biết gì về `PricingPolicy` hoặc `CostCalculator`, nó không thể suy luận đầy đủ về phép toán ở cuối chuỗi. Công cụ **có thể** dùng summary của callee, nhưng độ chính xác tùy summary. Không nên kết luận “công cụ sẽ bỏ sót” hoặc “chắc chắn phát hiện” chỉ từ chiều dài call chain.

## 2. Giới hạn phạm vi: chương trình nào đang được mô hình hóa?

**Scope** không chỉ là thư mục mã nguồn được chọn khi nhấn nút chạy analyzer. Trong ứng dụng Java, phạm vi thực tế có thể gồm:

- **Module/package/source set:** mã production, mã test, mã generated source, plugin, task hoặc thư mục bị exclude.
- **Classpath và dependency:** file `.class`, JAR, thư viện bên ngoài, phiên bản dependency mà analyzer có thể đọc.
- **Entry point:** chương trình chạy từ `main`, endpoint, task, listener, test hoặc tất cả phương thức được chọn làm gốc phân tích.
- **Liên phương thức:** các đích gọi trong call graph, bao gồm lời gọi ảo, interface, overload và implementation có thể được nạp lúc chạy.
- **Môi trường runtime:** reflection, dynamic proxy, native/JNI, callback framework, giao tiếp mạng, database hoặc dữ liệu hệ thống.
- **Thuộc tính được kiểm tra:** nullness, overflow, resource leak, race, taint source-to-sink; một analyzer có thể không triển khai mọi loại quy tắc.

Ví dụ một web application đọc tham số HTTP rồi đi qua ba lớp helper trước khi ghép SQL. Nếu quét chỉ thư viện nội bộ mà không có mô hình controller làm nguồn taint, công cụ có thể **không đánh dấu được dữ liệu ban đầu là không đáng tin cậy**. Nếu thiếu mô hình sink ở thư viện truy vấn, nó cũng có thể không nhận ra đường nguy cơ ở đầu ra.

### 2.1. Đường đi ra ngoài phạm vi được xử lý thế nào?

Khi không có thân method hoặc không xác định được đích gọi, công cụ có các lựa chọn:

1. **Dùng summary/hợp đồng** đã biết, ví dụ kết quả không null hoặc phương thức có thể ghi một field.
2. **Xấp xỉ bảo thủ**, ví dụ kết quả trả về có thể là bất kỳ `int` hợp lệ, hoặc một số vị trí heap có thể bị sửa.
3. **Bỏ qua hiệu ứng/giả định mạnh hơn**, để giảm chi phí nhưng có nguy cơ không sound nếu giả định sai.
4. **Đánh dấu unknown/incomplete** vì thiếu thông tin cần để kết luận.

Cần đọc tài liệu và cấu hình của **rule cụ thể**: không có chính sách duy nhất cho mọi analyzer. Một số rule chỉ phân tích nội bộ phương thức, nên việc thiếu call graph sâu là giới hạn thiết kế chứ không phải lỗi công cụ.

### 2.2. Scope của source và bytecode khác nhau

Phân tích trên Java source/AST có thể diễn ra lúc biên dịch, khi một phần symbol hoặc module khác chưa được cung cấp. Phân tích bytecode có thể đọc những class đã biên dịch nhưng thiếu mã nguồn tương ứng, annotation, metadata debug hoặc artifact dependency đúng phiên bản.

Khi đối chiếu kết quả trong IDE và CI, kiểm tra **cùng commit, JDK/toolchain, classpath, profile build, phiên bản JAR, danh sách exclude và phiên bản analyzer**. Chênh lệch giữa source và bytecode hoặc dependency có thể khiến đường gọi mà tool phân tích khác với đường chạy thực tế.

## 3. Giới hạn độ sâu: lỗi nằm sau nhiều lời gọi

Xét một chuỗi phương thức Java:

```java
public final class DepthBudgetDemo {
    static int api(int divisor) {
        return layerOne(divisor);
    }

    static int layerOne(int divisor) {
        return layerTwo(divisor);
    }

    static int layerTwo(int divisor) {
        return layerThree(divisor);
    }

    static int layerThree(int divisor) {
        return 64 / divisor;
    }
}
```

Lời gọi:

```java
DepthBudgetDemo.api(0); // ArithmeticException: / by zero
```

Đây là lỗi thật: phép chia nguyên Java ném `ArithmeticException` nếu mẫu số bằng 0. Đường gọi từ `api` tới phép chia qua **ba cạnh gọi**:

```mermaid
flowchart TD
    A["api(0), độ sâu 0"] --> B["layerOne(0), độ sâu 1"]
    B --> C["layerTwo(0), độ sâu 2"]
    C --> D["layerThree(0), độ sâu 3"]
    D --> E["64 / 0 → ArithmeticException"]
```

Giả sử một **bộ khám phá cụ thể** bắt đầu từ `api`, chỉ mở tối đa hai cạnh gọi, không tự phân tích riêng callee còn lại và cũng không có summary về phép chia ở `layerThree`. Nó có thể **chưa tới được lệnh lỗi**.

Không được nói chung rằng “đặt độ sâu bằng 2 chắc chắn sẽ bỏ sót lỗi này” vì:

- Một analyzer có thể quét **mọi phương thức** trong module như các gốc độc lập và thấy phép chia ngay tại `layerThree`.
- Một công cụ có thể tạo **summary liên phương thức** chứa điều kiện ném ngoại lệ, dù không nội tuyến sâu tại `api`.
- Cách đếm *call depth* có thể khác nhau giữa các tool: có công cụ đếm số cạnh gọi, có công cụ đếm số frame đang mở, có công cụ dùng call-string/context depth.

Ví dụ chỉ chứng minh rằng **một đường đi thật có thể nằm ngoài giới hạn khám phá từ một entry point nếu không có cơ chế bù thông tin**.

### 3.1. Call depth, context depth và recursion depth không giống nhau

| Giới hạn | Câu hỏi thực chất | Minh họa |
| --- | --- | --- |
| **Call depth** | Đi xuyên tối đa bao nhiêu lời gọi từ điểm bắt đầu? | `api → layerOne → layerTwo → layerThree` |
| **Context depth / call-string length** | Giữ bao nhiêu vị trí gọi trước đó để phân biệt trạng thái callee? | Cùng `validate` được gọi từ hai caller có điều kiện khác nhau |
| **Recursion/unroll depth** | Mở bao nhiêu lần cùng một method khi có đệ quy? | `walk(n) → walk(n-1) → ...` |
| **Path length / exploration depth** | Đi qua tối đa bao nhiêu câu lệnh/nhánh theo một đường? | Nhiều điều kiện liên tiếp dù không gọi phương thức nào |

Phân tích **nhạy ngữ cảnh** có thể phân biệt hai call site có cùng callee; phân tích **không nhạy ngữ cảnh** có thể gộp trạng thái từ các nơi gọi. Tăng *context depth* không đồng nghĩa sẽ mở thêm nhiều callee theo *call depth*: đây là hai nút điều chỉnh khác nhau.

### 3.2. Khi không có thân callee, summary có thể bù độ sâu

Một bản tóm tắt phù hợp cho `layerThree` có thể nêu:

```text
Input: divisor = D
Normal return: D != 0; result = JavaIntDivision(64, D)
Exceptional exit: D == 0; ArithmeticException
```

Nếu summary này được áp dụng đúng khi phân tích lớp ngoài, công cụ có thể phát hiện đường gây lỗi mà không cần mở toàn bộ chuỗi gọi tại từng call site. Nhưng nếu summary chỉ nói “trả về int” hoặc “không ném ngoại lệ”, kết luận có thể thiếu chính xác hoặc sai.

## 4. Giới hạn mở vòng lặp: lỗi chỉ xuất hiện ở lượt thứ tư

Xét:

```java
public final class LoopBudgetDemo {
    static int divideAtFourthElement(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("values");
        }
        for (int i = 0; i < values.length; i++) {
            if (i == 3) {
                return 100 / values[i];
            }
        }
        return 0;
    }
}
```

Gọi:

```java
LoopBudgetDemo.divideAtFourthElement(
        new int[] {9, 8, 7, 0}); // ArithmeticException: / by zero
```

Các lượt vào thân vòng:

| Lượt vào thân | Chỉ số `i` | `i == 3` | Hành vi |
| ---: | ---: | --- | --- |
| 1 | 0 | Sai | Tiếp tục vòng |
| 2 | 1 | Sai | Tiếp tục vòng |
| 3 | 2 | Sai | Tiếp tục vòng |
| 4 | 3 | Đúng | Thực hiện `100 / values[3]`, mẫu số 0 |

Một bộ phân tích **chỉ mở ba lượt vào thân vòng** và dừng khám phá tiếp theo, không dùng bất biến hay xấp xỉ bảo thủ cho các lượt còn lại, có thể bỏ lỡ đường lỗi này.

Tuy nhiên, các bộ phân tích **dựa trên điểm bất động** (*fixed-point analysis*) không nhất thiết phải mở từng lượt vòng lặp để nhìn thấy khả năng `i == 3`. Chúng có thể hợp nhất các trạng thái, suy luận khoảng giá trị và chứng minh hay cảnh báo một cách bao phủ. Vì vậy, “loop bound = 3” chỉ có ý nghĩa nếu công cụ đó **thực sự dùng giới hạn mở vòng** theo cách đã mô tả.

### 4.1. Sự khác biệt giữa *unrolling* và *invariant*

- **Loop unrolling**: thay các lượt lặp bằng nhiều lần đi qua phần thân, giúp giữ chi tiết đường đi nhưng số trạng thái có thể tăng nhanh.
- **Loop invariant**: mô tả một tính chất đúng ở đầu mỗi lượt lặp, ví dụ `0 <= i <= values.length` trong ngữ cảnh được chứng minh phù hợp.
- **Join và widening**: tổng hợp trạng thái nhiều lượt vào một miền trừu tượng, tăng khả năng hội tụ nhưng có thể mất độ chính xác.

Một công cụ chọn giới hạn unroll thấp không tự động là phân tích không sound: nó có thể **bao phủ phần chưa mở** bằng một trạng thái tổng quát. Sự khác biệt nằm ở việc công cụ *bảo thủ hóa phần chưa phân tích*, *đánh dấu chưa kết luận*, hay *im lặng bỏ qua phần đó*.

## 5. Số trạng thái bùng nổ như thế nào?

Một trạng thái trong symbolic execution thường có thể được mô tả bởi bộ:

```text
(vị trí chương trình, symbolic store, path condition, heap/call context, ...)
```

Mỗi điều kiện có thể tách một trạng thái thành hai. Với `n` điều kiện boolean **độc lập**, mỗi đường đều khả thi và analyzer **không gộp lại**, số đường thực thi riêng biệt có thể lên đến:

```text
2^n

n = 4  -> 16 đường
n = 10 -> 1.024 đường
n = 20 -> 1.048.576 đường
```

Xét:

```java
static int countEnabled(
        boolean a, boolean b, boolean c, boolean d) {
    int count = 0;
    if (a) count++;
    if (b) count++;
    if (c) count++;
    if (d) count++;
    return count;
}
```

Có 16 tổ hợp đầu vào, nhưng giá trị trả về chỉ thuộc `{0,1,2,3,4}`. Nếu mục tiêu chỉ là chứng minh `0 <= count <= 4`, việc lưu 16 trạng thái riêng biệt là không cần thiết; một miền khoảng đủ để bao phủ.

Nếu mục tiêu lại là kiểm tra một bất biến **gắn cặp giá trị với các cờ cụ thể**, gộp tất cả trạng thái thành `count ∈ [0,4]` có thể làm mất mối tương quan cần thiết.

### 5.1. Đếm “số trạng thái” không có một nghĩa chung

Một công cụ có thể báo:

- **Active states:** số trạng thái đang ở frontier/worklist.
- **Explored states:** số trạng thái đã đi qua, bao gồm cả trạng thái đã kết thúc.
- **Path count:** số đường hoàn chỉnh hoặc đường từng được khám phá.
- **Solver queries:** số truy vấn ràng buộc đã thực hiện.
- **Abstract states:** số điểm chương trình/ngữ cảnh có trạng thái trừu tượng lưu lại, có thể đã gộp rất nhiều đường runtime.

Không được xem các con số này là tương đương. Ví dụ một trạng thái trừu tượng ở đầu vòng lặp có thể bao phủ **vô số lượt lặp**, trong khi symbolic execution giữ từng đường có thể tạo nhiều trạng thái.

### 5.2. Những kỹ thuật kiểm soát số trạng thái

| Kỹ thuật | Cách giảm chi phí | Điều có thể mất |
| --- | --- | --- |
| **Pruning bằng solver** | Bỏ đường có path condition UNSAT | Không mất đường thật nếu mô hình và bộ giải đúng |
| **State merging / join** | Gộp các trạng thái cùng vị trí CFG | Quan hệ giữa biến, nhánh và đích gọi |
| **Widening** | Nới rộng miền ở vòng lặp để hội tụ nhanh | Cận chính xác và tương quan |
| **Method summary / memoization** | Tái dùng kết quả callee | Chi tiết ngữ cảnh nếu summary thô |
| **Path prioritization** | Khám phá trước đường gần sink hoặc chưa có coverage | Đường ít ưu tiên có thể chưa được xét khi hết ngân sách |
| **Bounded exploration** | Dừng sau N lời gọi/lượt lặp/trạng thái | Có thể chưa khảo sát đường sau giới hạn |
| **Giảm context/object sensitivity** | Gộp các call site, receiver hoặc heap location | Phân biệt alias, side effect và điều kiện caller |
| **Incremental analysis/caching** | Không phân tích lại phần không thay đổi | Cần vô hiệu hóa cache đúng khi dependency thay đổi |

**Không phải mọi kỹ thuật giảm chi phí đều phải hy sinh soundness.** Pruning một đường **được chứng minh UNSAT** là hợp lệ. Join/widening đúng có thể bao phủ toàn bộ các trường hợp. Ngược lại, đơn giản ngắt công việc và coi các đường còn lại là an toàn sẽ làm mất bảo đảm bao phủ.

## 6. Ba chiều “độ nhạy” làm thay đổi số trạng thái

Trong tài liệu phân tích tĩnh, từ **sensitivity** không đồng nghĩa hoàn toàn với “ngân sách cao”. Nó chỉ mức thông tin mà phân tích **phân biệt**:

| Độ nhạy | Khi có | Khi thiếu |
| --- | --- | --- |
| **Flow sensitivity** | Phân biệt trạng thái trước và sau các lệnh gán | Có thể gộp các lần gán trong toàn phương thức |
| **Path sensitivity** | Giữ điều kiện của từng nhánh hoặc tập ràng buộc tương đương | Có thể ghép nhầm giá trị từ các nhánh khác nhau |
| **Context sensitivity** | Phân biệt callee theo một số thông tin caller | Trạng thái callee từ nhiều nơi gọi bị gộp |
| **Object sensitivity** | Phân biệt ngữ cảnh theo receiver/object | Các instance có thể bị trộn |
| **Field sensitivity** | Theo dõi riêng các field | Mất quan hệ giữa những trường khác nhau |
| **Index sensitivity** | Phân biệt một số phần tử mảng | Phải dùng array summary cho nhiều chỉ số |

Tăng các chiều nhạy này thường làm số trạng thái hoặc chi phí cao hơn, nhưng **không bảo đảm tuyệt đối** rằng mọi cảnh báo giảm đi. Một phân tích chính xác hơn có thể phát hiện đường lỗi mới trước đó không thấy, hoặc giải thích được vì sao cảnh báo cũ là giả.

### 6.1. Ví dụ mất tương quan khi gộp đường

```java
static int safeDivision(boolean chooseFirst) {
    int numerator;
    int denominator;
    if (chooseFirst) {
        numerator = 100;
        denominator = 1;
    } else {
        numerator = 200;
        denominator = 2;
    }
    return numerator / denominator;
}
```

Trên mỗi nhánh, mẫu số đều khác 0; phân tích khoảng độc lập cũng thấy `denominator ∈ [1,2]` nên vẫn chứng minh được an toàn. **Không phải mọi gộp trạng thái đều sinh cảnh báo giả.**

Nhưng nếu sửa:

```java
static int correlatedDivision(boolean first) {
    int x, y;
    if (first) {
        x = 1;
        y = 2;
    } else {
        x = 2;
        y = 3;
    }
    return 100 / (y - x); // Mẫu số luôn 1.
}
```

Sau khi gộp các khoảng độc lập:

```text
x ∈ [1,2]
y ∈ [2,3]
y - x ∈ [0,2]
```

Mô hình cho phép mẫu số 0, dù chương trình thật chỉ tạo các cặp `(1,2)` và `(2,3)`. Đó là ví dụ **false positive do mất quan hệ** nếu rule báo chia cho 0 dựa vào `[0,2]`. Tăng ngân sách phân tích **có thể** giúp giữ hai đường hoặc dùng một miền quan hệ, nhưng không phải chỉ tăng timeout mà tự khôi phục tương quan.

## 7. Điểm then chốt: soundness, completeness và kết quả chưa biết

Giả sử `R` là tập tất cả trạng thái thực có thể tới được của chương trình **trong ngữ nghĩa và phạm vi đã chọn**. Một phân tích theo hướng **over-approximation sound** tính trạng thái trừu tượng `A` sao cho:

```text
R ⊆ γ(A)
```

Với `γ(A)` là tập trạng thái cụ thể được `A` biểu diễn. Nó có thể chứa **trạng thái giả** nhưng không được loại bỏ trạng thái thật trong phạm vi cam kết.

Điều này dẫn đến:

- Nếu analyzer **chứng minh không có trạng thái lỗi** ngay cả trong `γ(A)`, ta có bằng chứng an toàn đối với thuộc tính, phạm vi và giả định mà mô hình bảo đảm.
- Nếu analyzer chỉ tìm thấy **trạng thái có thể lỗi** trong `γ(A)`, cần kiểm tra nó có khả thi không; nếu chỉ là trạng thái giả, đó có thể là *false positive*.
- Nếu một bộ phân tích **bỏ những đường vượt bound mà không bao phủ hay báo chưa hoàn tất**, nó không được phép suy ra chương trình an toàn trong phạm vi chưa xét.

Một bộ **bounded model checker** hoặc concolic/symbolic explorer có thể tìm lỗi bằng cách khám phá hữu hạn các đường. Nếu tìm một phản ví dụ thật, đó là bằng chứng hữu ích. Nhưng **không tìm thấy lỗi trong giới hạn K** thường chỉ nói về phần đã khám phá, trừ khi có chứng minh rằng giới hạn K bao phủ toàn bộ hành vi liên quan hoặc công cụ có cơ chế chứng minh tổng quát khác.

### 7.1. Năm trạng thái báo cáo cần phân biệt

| Kết quả khái niệm | Có thể khẳng định | Không được suy ra |
| --- | --- | --- |
| **Bug / counterexample found** | Có đường lỗi được mô hình tìm thấy; cần kiểm tra phản ví dụ và giả định mô hình | Lỗi chắc chắn đã xảy ra trong production |
| **Safe / proved** | Thuộc tính được chứng minh trong phạm vi và mô hình đã xét nếu thuật toán sound | Toàn hệ thống miễn nhiễm mọi loại lỗi |
| **Unknown / inconclusive** | Chưa đủ bằng chứng kết luận đúng hay sai | Không có lỗi |
| **Timeout / resource limit** | Phân tích không hoàn tất do ngân sách | Code an toàn hoặc cảnh báo vô căn cứ |
| **Not analyzed / excluded** | Phần mã nằm ngoài phạm vi quét | Phần mã đó đã được kiểm tra |

Một số công cụ chỉ xuất danh sách cảnh báo mà không hiển thị trực tiếp các trạng thái trên. Vì vậy, phải xem **coverage, cấu hình, thông báo bỏ qua, exit code và giới hạn của rule**, chứ không biến màn hình “0 issues” thành một chứng chỉ an toàn.

### 7.2. “Nới giới hạn” có thể vừa tăng vừa giảm cảnh báo

Hai kịch bản đều hợp lý:

1. **Tìm thêm lỗi:** mở thêm một lớp lời gọi hoặc lượt lặp để đi tới sink bị bỏ qua trước đó.
2. **Loại cảnh báo giả:** giữ thêm ràng buộc đường đi hoặc phân tích đủ sâu để chứng minh một giá trị nguy hiểm không thể tới sink.

Mặt khác, ngân sách lớn có thể khiến job chạm giới hạn bộ nhớ, bị timeout hoặc dừng trước khi hoàn tất. Không có quy tắc “tăng mọi con số thì kết quả luôn tốt hơn” độc lập với thuật toán.

## 8. Giới hạn solver và ngữ nghĩa Java

Trong symbolic execution, trạng thái ký hiệu thường chứa **path condition** và các biểu thức giá trị. Một solver SAT/SMT có thể được hỏi:

```text
PC ∧ (denominator == 0)
```

Kết quả có thể là:

- **SAT:** tồn tại nghiệm theo mô hình; thử chuyển nghiệm thành đầu vào để tái hiện.
- **UNSAT:** không có nghiệm theo mô hình; có thể prune đường.
- **UNKNOWN/timeout:** solver không kết luận trong ngân sách; **không được coi là UNSAT**.

Ví dụ:

```java
static boolean overflowCondition(int x) {
    return x + 1 < x;
}
```

Với Java `int`, có đầu vào `Integer.MAX_VALUE` khiến biểu thức đúng do tràn 32-bit. Nếu công cụ dùng số nguyên toán học vô hạn và suy rằng `x+1<x` bất khả thi, lỗi mô hình **không được giải quyết chỉ bằng cách tăng thời gian solver**. Cần mô hình đúng bit-vector, ép kiểu, phép chia và những quy tắc Java tương ứng.

Tương tự, thời gian solver có thể bị chi phối bởi mảng, chuỗi, regex, heap, quan hệ alias hoặc những hàm chưa được mô hình hóa. Tăng timeout không tự làm các mô hình thư viện trở nên chính xác hơn.

## 9. Những nơi thường làm giới hạn mất tác dụng trong Java

### 9.1. Virtual dispatch và dependency injection

```java
interface Policy {
    int divisor(int input);
}

final class StrictPolicy implements Policy {
    public int divisor(int input) {
        return input == 0 ? 1 : input;
    }
}

final class PermissivePolicy implements Policy {
    public int divisor(int input) {
        return input;
    }
}

final class PolicyClient {
    static int compute(Policy policy, int input) {
        return 100 / policy.divisor(input);
    }
}
```

Nếu receiver có thể là `PermissivePolicy` và `input=0` thì có lỗi chia cho 0. Nếu analyzer chỉ đưa `StrictPolicy` vào call graph, không mô hình hóa implementation kia, **tăng call depth không đủ** để tìm lỗi ở một đích gọi bị thiếu.

Ngược lại, nếu receiver trong ngữ cảnh cụ thể **chắc chắn** chỉ là `StrictPolicy` nhưng call graph thô chứa thêm `PermissivePolicy`, công cụ có thể báo false positive. Đây là vấn đề **độ chính xác đích gọi**, không chỉ số lượng trạng thái.

### 9.2. Heap, alias và cập nhật field

Nếu một tham chiếu có thể trỏ đến nhiều đối tượng, analyzer có thể cần **weak update** khi ghi field, khiến các khả năng giá trị cũ và mới cùng tồn tại. Nếu muốn strong update, công cụ phải biết đích ghi đủ chính xác; một points-to singleton **trừu tượng** vẫn có thể đại diện nhiều concrete objects ở cùng allocation site.

Vì thế, tăng số trạng thái mà vẫn dùng một heap abstraction quá thô có thể không loại được những cảnh báo do alias, và tăng object sensitivity đôi khi quan trọng hơn tăng độ sâu lời gọi.

### 9.3. Reflection, native code và concurrency

- **Reflection/dynamic proxy/class loading:** call graph có thể không nhận đủ đích.
- **JNI/native method:** thân Java không có, cần summary hoặc mô hình bổ sung.
- **Thread và callback bất đồng bộ:** lỗi phụ thuộc tương tác giữa các lịch chạy, không chỉ một đường tuần tự.
- **Môi trường ngoài:** network, file, database có trạng thái không được mô hình hóa đầy đủ.

Với các trường hợp này, câu hỏi đầu tiên là “**công cụ có mô hình hóa loại hành vi đó không?**” trước khi hỏi “**tăng ngân sách bao nhiêu?**”.

## 10. Bảng điều chỉnh ngân sách phân tích

Bảng sau mô tả **những tham số khái niệm**, không phải tên cờ hoặc định dạng cấu hình thật của một công cụ cụ thể.

| Nút điều chỉnh khái niệm | Khi tăng/bật | Chi phí/rủi ro | Dùng khi nào |
| --- | --- | --- | --- |
| **Scope: modules/dependencies** | Nhiều mã và callee được nhìn thấy | Tốn tài nguyên; thêm warning ngoài mục tiêu | Lỗi có đường đi qua module hoặc thư viện |
| **Call depth** | Có cơ hội tới sink ở chuỗi gọi dài | Tăng công phân tích interprocedural | Warning/bug nằm sau nhiều helper |
| **Context depth** | Giảm trộn các ngữ cảnh caller | Tăng số trạng thái theo call site | Một helper dùng trong ngữ cảnh an toàn và nguy hiểm |
| **Loop unroll bound** | Xét thêm các lượt lặp cụ thể | Tăng đường và công thức ràng buộc | Lỗi xuất hiện ở lượt k muộn |
| **State/path budget** | Có thể khám phá thêm nhánh | Tăng bộ nhớ, thời gian, solver queries | Phân tích báo cạn frontier/budget |
| **Solver timeout** | Có thêm thời gian giải truy vấn khó | Job chậm, chưa chắc giải được | Nhiều trạng thái UNKNOWN do timeout |
| **Path sensitivity** | Giữ điều kiện nhánh tốt hơn | Có nguy cơ bùng nổ số đường | Cảnh báo do gộp nhầm hai nhánh |
| **Object/field sensitivity** | Phân biệt heap/alias tốt hơn | Bộ nhớ/chi phí points-to cao | Lỗi hoặc cảnh báo liên quan shared field |
| **Summary/model quality** | Giữ thêm hiệu ứng callee và quan hệ vào–ra | Cần xây dựng/duy trì mô hình | Thư viện ngoài phạm vi, helper gọi nhiều lần |

**Mục tiêu không phải tối đa hóa mọi tham số**, mà là chọn cấu hình đủ để trả lời câu hỏi phân tích quan trọng trong mức tài nguyên phù hợp.

### 10.1. Một báo cáo ngân sách minh họa

Ví dụ **giả định**, không phải log xuất ra từ bất cứ sản phẩm cụ thể nào:

```text
Target: DepthBudgetDemo.api(int)
Scope: source module under analysis
Entry point: api
Call-depth budget: 2 call edges
Explored states: 42
Unexpanded callee: layerThree(int)
Termination: INCOMPLETE_CALL_DEPTH
Conclusions: no proof for calls beyond depth limit
```

Nhìn vào `INCOMPLETE_CALL_DEPTH`, ta không được kết luận `api` an toàn. Việc cần làm là xem callee đã được quét độc lập, có summary phù hợp hay cần mở sâu hơn. Con số 42 chỉ minh họa loại metric, **không phải kết quả đo của ví dụ**.

## 11. Quy trình xử lý một cảnh báo hoặc báo cáo “không thấy lỗi”

Khi nhận kết quả từ static analyzer, hãy phân tách **độ bao phủ** khỏi **kết luận của rule**:

1. **Xác định quy tắc và thuộc tính.** Null dereference, division by zero, overflow, resource leak, data race hoặc taint source-to-sink? Không dùng một kết luận cho mọi loại lỗi.
2. **Xác định phạm vi quét.** Module, source set, classpath, exclusions, entry points, dependency JAR và các method được coi là external.
3. **Xem giới hạn độ sâu.** Call depth, context depth, recursion bound, loop bound, path length. Có đường nào bị chặn ở ranh giới không?
4. **Xem ngân sách trạng thái và solver.** Có dừng vì `max states`, timeout, out-of-memory, query UNKNOWN hoặc công cụ hạ độ nhạy không?
5. **Kiểm tra ngữ nghĩa Java và mô hình.** Overflow, exception, null/heap, dynamic dispatch, thư viện và concurrency có được mô hình hóa phù hợp không?
6. **Xem counterexample khi có warning.** Có một bộ đầu vào và chuỗi điều kiện khả thi đến sink không? Nếu có, kiểm chứng bằng test với đúng bản build.
7. **Xem lý do không có warning.** Đã chứng minh an toàn, đã bỏ qua mã, hay chưa đi tới sink? Nếu không có bằng chứng bao phủ, ghi “chưa kết luận”, không ghi “không có lỗi”.
8. **Tăng ngân sách có mục tiêu.** Ví dụ chỉ mở thêm call depth cho nhóm method liên quan, hoặc cải thiện summary cho helper được gọi nhiều lần.
9. **So sánh kết quả giữa hai cấu hình.** Ghi trạng thái hoàn tất, số method/đường đã xử lý, warning mới, warning biến mất và độ ổn định của CI.
10. **Giữ chứng cứ để review.** Lưu rule ID, path trace, JDK/analyzer version, classpath, commit, cấu hình ngân sách, lý do giới hạn và quyết định triage.

### 11.1. Khi cảnh báo bị mất sau khi đổi cấu hình

Một cảnh báo biến mất có thể do:

- Analyzer đã có thêm thông tin và chứng minh đường cảnh báo **bất khả thi**.
- Cấu hình mới thay scope/exclusion khiến method **không còn được phân tích**.
- Job timeout/truncated nhưng giao diện chỉ hiển thị các finding đã hoàn tất.
- Library model/call graph đổi, làm rule không theo cùng đường dữ liệu.
- Cơ chế prioritization đã bỏ qua đường cảnh báo ở lần chạy này.

Vì thế phải so sánh cả **trạng thái phân tích** lẫn số cảnh báo, không chỉ so sánh số lượng issue.

### 11.2. Đánh giá false positive

Ví dụ `correlatedDivision`: nếu analyzer báo chia cho 0 do khoảng `y-x ∈ [0,2]`, ta có thể chứng minh từng nhánh luôn có mẫu số 1. Đây là **false positive nếu warning thực sự chỉ dựa trên khả năng 0 không thể xảy ra** trong phiên bản chương trình đó.

Khi không đủ độ sâu để thấy guard trong một callee, một cảnh báo nullness có thể cũng do thiếu thông tin. Tuy nhiên, không được gọi nó là false positive chỉ vì “chắc helper đã kiểm tra rồi”; cần xem thân helper/hợp đồng, các đường throw, side effect và alias.

### 11.3. Đánh giá false negative

Trong `LoopBudgetDemo.divideAtFourthElement`, đầu vào `{9,8,7,0}` tạo lỗi thật. Nếu công cụ không báo vì chỉ khảo sát ba lượt vòng và im lặng bỏ lượt thứ tư, đó là **bỏ sót đường lỗi** do giới hạn. Nếu công cụ báo `INCOMPLETE` hoặc giữ một trạng thái chưa biết cho các lượt còn lại, thì nó **không tuyên bố an toàn**; cần đọc kết quả đúng ý nghĩa thay vì gán ngay nhãn false negative cho mọi cơ chế giới hạn.

## 12. Áp dụng trong IDE, build và CI

Các môi trường thường có mục tiêu thời gian khác nhau:

| Môi trường | Mục đích thường gặp | Định hướng cấu hình | Điều cần theo dõi |
| --- | --- | --- | --- |
| **IDE** | Phản hồi gần thời gian thực khi viết mã | Phạm vi nhỏ, cache, phân tích gia tăng, summary khi phù hợp | Những rule nào chỉ chạy nhanh/nội bộ; những gì chưa được quét |
| **Build/pull request** | Phát hiện lỗi trước khi merge | Phạm vi thay đổi + dependency cần thiết, ngân sách có kiểm soát | Warning mới, trạng thái quét hoàn tất, thời gian build |
| **CI định kỳ/chuyên sâu** | Đánh giá liên phương thức hoặc bảo mật rộng hơn | Tăng scope, context/solver budget có mục tiêu; chạy lâu hơn khi cần | Phần bị skip, timeout, số path/call target, báo cáo coverage |

Đây là **định hướng thiết kế**, không phải bảo đảm mọi công cụ Java đều cho cấu hình giống nhau. Chẳng hạn SpotBugs phân tích bytecode, còn Error Prone hoạt động trong quá trình biên dịch source; khả năng phân tích liên phương thức, giới hạn độ sâu và loại rule hỗ trợ khác nhau. Hãy tra tài liệu của **đúng công cụ và phiên bản** thay vì giả định một flag chung cho toàn bộ hệ sinh thái.

### 12.1. Quy trình triển khai thực tế

**Bước 1 — Cố định bối cảnh tái hiện.** Ghi JDK, toolchain, commit, các artifact và dependency phiên bản tương ứng. Một warning chỉ thấy trên CI có thể đơn giản đến từ classpath khác IDE.

**Bước 2 — Phân tầng quét.** Duy trì lớp kiểm tra nhanh để hỗ trợ developer; chạy đợt chuyên sâu định kỳ/cho thành phần rủi ro cao nếu công cụ cho phép. Không dùng việc chạy nhanh làm lý do xem nhẹ lỗi bảo mật nghiêm trọng.

**Bước 3 — Xác định tiêu chí thành công của job.** Job phải thể hiện rõ khi phân tích không hoàn tất, hết tài nguyên hay loại trừ một phần code. Nếu pipeline chỉ dựa vào “0 warnings”, nó dễ bỏ qua việc quét chưa xong.

**Bước 4 — Đo chi phí và chất lượng.** Theo dõi wall time, peak memory, số class/method quét, status/bound, finding mới, tỷ lệ cảnh báo được xác minh là thật hay giả. Không chỉ đếm số warning.

**Bước 5 — Cải thiện mô hình trước khi tăng ngân sách vô hạn.** Tạo summary đáng tin cho helper, bổ sung hợp đồng API, làm rõ guard và source/sink, thu hẹp alias khi có căn cứ. Một mô hình đúng nhiều khi hiệu quả hơn tăng gấp mười lần thời gian.

**Bước 6 — Kiểm tra lại sau thay đổi.** Tăng budget có thể đổi đường báo; khi cập nhật dependency, annotation hoặc summary, chạy lại các rule liên quan và lưu kết quả theo revision.

## 13. Kiểm chứng bằng Java và JUnit 5

Các ca dưới đây minh họa **hành vi runtime** của hai ví dụ về giới hạn; chúng không chứng minh analyzer nào đã chạy theo ngân sách giả định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class AnalysisBudgetExamplesTest {
    @Test
    void deepCalleeContainsRealDivisionByZero() {
        assertThrows(ArithmeticException.class,
                () -> DepthBudgetDemo.api(0));
        assertEquals(16, DepthBudgetDemo.api(4));
    }

    @Test
    void fourthIterationContainsRealDivisionByZero() {
        assertThrows(ArithmeticException.class,
                () -> LoopBudgetDemo.divideAtFourthElement(
                        new int[] {9, 8, 7, 0}));
    }

    @Test
    void shortArrayNeverReachesFourthIteration() {
        assertEquals(0, LoopBudgetDemo.divideAtFourthElement(
                new int[] {9, 8, 7}));
    }

    @Test
    void lateLoopBranchCanFinishNormally() {
        assertEquals(20, LoopBudgetDemo.divideAtFourthElement(
                new int[] {9, 8, 7, 5}));
    }
}
```

Trong phạm vi các phương thức minh họa, những test này xác nhận lời gọi `api(0)` và phần tử thứ tư bằng 0 **có đường lỗi thật**. Muốn đánh giá một static analyzer, cần chạy chính công cụ đó với các giới hạn khác nhau và đọc báo cáo **đã hoàn tất hay chưa**; không thể suy từ JUnit test sang khả năng bao phủ của analyzer.

### Bài tập thử nghiệm trên một analyzer có hỗ trợ giới hạn

1. Phân tích `DepthBudgetDemo.api` với call depth nhỏ hơn chuỗi gọi và ghi nhận tool có tìm `layerThree` qua cơ chế khác không.
2. Tăng độ sâu, ghi lại warning, số method/summary đã xử lý và trạng thái hoàn tất.
3. Thử phân tích `LoopBudgetDemo` với loop unroll nhỏ; đối chiếu với công cụ dựa trên fixed point nếu có.
4. Nếu một rule báo false positive ở `correlatedDivision`, so sánh các cấu hình path sensitivity/relational reasoning mà công cụ hỗ trợ.
5. Kết luận dựa trên **bằng chứng của từng lần quét**, không từ giả định rằng mọi tool có cùng ý nghĩa của các tham số.

## 14. Tự kiểm tra

**Câu 1.** Một lần quét chỉ bao gồm module `service` nhưng không quét dependency và không có summary cho các phương thức ngoài module. Đây chủ yếu là giới hạn gì?

**Đáp án:** **Giới hạn phạm vi**. Lỗi đi qua các callee của dependency có thể không được phân tích đầy đủ.

**Câu 2.** Trong `DepthBudgetDemo`, từ `api` đến `layerThree` có bao nhiêu cạnh gọi?

**Đáp án:** **Ba**: `api → layerOne`, `layerOne → layerTwo`, `layerTwo → layerThree`. Một bộ khám phá chỉ mở hai cạnh từ `api` có thể không nhìn thấy phép chia nếu không có summary hoặc phân tích riêng callee.

**Câu 3.** Phép chia của `LoopBudgetDemo.divideAtFourthElement` được thực hiện ở lượt vào thân vòng nào?

**Đáp án:** Lượt **thứ tư**, lúc `i=3`. Ba lượt đầu có `i=0,1,2` và bỏ qua phép chia.

**Câu 4.** Mười nhánh boolean độc lập có tối đa bao nhiêu tổ hợp đường nếu mỗi nhánh đều khả thi và không gộp?

**Đáp án:** `2^10 = 1.024` đường. Số trạng thái đang chờ xử lý tại một thời điểm có thể khác số đường hoàn chỉnh.

**Câu 5.** Nếu analyzer dùng over-approximation sound và báo “có thể chia cho 0”, có chắc lỗi xảy ra thật không?

**Đáp án:** Không. Mô hình có thể chứa trạng thái giả; cần tìm đường đi khả thi và phản ví dụ thực. Soundness của over-approximation không có nghĩa mọi warning đều là true positive.

**Câu 6.** Nếu quét bị timeout nhưng không in warning, có thể kết luận mã an toàn không?

**Đáp án:** Không. Kết quả cần được xem là **chưa hoàn tất/chưa kết luận** trừ khi có một chứng minh an toàn độc lập hợp lệ theo mô hình và phạm vi.

**Câu 7.** Tăng solver timeout có sửa được công cụ dùng số nguyên toán học thay vì `int` 32-bit không?

**Đáp án:** Không. Đó là **lỗi/mất độ chính xác của mô hình ngữ nghĩa**, cần biểu diễn đúng overflow Java; thêm thời gian giải không tự sửa giả định sai.

**Câu 8.** Vì sao một analyzer không mở từng lượt vòng lặp vẫn có thể phát hiện lỗi ở lượt thứ tư?

**Đáp án:** Nếu dùng điểm bất động, join, widening và mô hình luồng dữ liệu đủ phù hợp, công cụ có thể bao phủ nhiều lượt cùng lúc. Unrolling không phải cách duy nhất để phân tích vòng lặp.

**Câu 9.** Một cảnh báo biến mất khi giảm scope quét. Điều đó chứng minh false positive không?

**Đáp án:** Không. Nó có thể biến mất do method hoặc đường tới sink **không còn được phân tích**, không phải vì đường đó được chứng minh bất khả thi.

**Câu 10.** Khi muốn giảm false positive do trộn hai call site của cùng helper, nên kiểm tra tham số nào ngoài call depth?

**Đáp án:** **Context sensitivity** và độ chính xác của method summary, cùng khả năng giữ điều kiện đường đi; call depth chỉ quyết định có đi sâu được qua chuỗi gọi hay không.

## Ghi nhớ

- **Phạm vi**, **độ sâu** và **ngân sách trạng thái** trả lời ba câu hỏi khác nhau: xem phần nào, đi xa đến đâu và giữ bao nhiêu khả năng.
- **Bớt cảnh báo không nhất thiết an toàn hơn**: có thể do mất scope, timeout, thiếu call target hoặc kết quả thực sự được chứng minh.
- **Over-approximation sound** có thể sinh false positive; **bỏ đường vượt bound mà không báo chưa hoàn tất** có thể bỏ sót lỗi thật.
- **Tăng ngân sách là một lựa chọn có điều kiện**, không thay thế mô hình Java, heap, call graph hay thư viện chính xác.
- Khi đưa phân tích Java vào **IDE, build và CI**, hãy lưu **phạm vi quét, giới hạn, trạng thái hoàn tất, artifact và bằng chứng đường đi** cùng với danh sách warning; chỉ khẳng định điều mà kết quả thực sự chứng minh.
