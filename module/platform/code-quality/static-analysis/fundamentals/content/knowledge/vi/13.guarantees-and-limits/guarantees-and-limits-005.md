# Khái niệm bất khả quyết và ý nghĩa thực tế đối với lập trình viên

Một công cụ phân tích tĩnh Java có thể phát hiện nguy cơ `NullPointerException`, luồng dữ liệu không tin cậy tới một API SQL, lỗi dùng tài nguyên hoặc những đường điều khiển bất thường **mà không chạy chương trình với mọi đầu vào**. Nhưng vì sao công cụ vẫn có thể báo nhầm (*false positive*) hoặc bỏ sót lỗi (*false negative*)? Một phần câu trả lời nằm ở **tính bất khả quyết** (*undecidability*): với một số câu hỏi về hành vi của **chương trình bất kỳ**, không tồn tại thuật toán tổng quát vừa luôn kết thúc vừa luôn đưa ra câu trả lời đúng cho mọi trường hợp.

Đây là bài học của chương **Bảo đảm và giới hạn**, thuộc module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung kết nối giới hạn lý thuyết của việc phân tích mã nguồn/bytecode với các kỹ thuật thực tế như CFG, luồng dữ liệu, diễn giải trừu tượng, thực thi ký hiệu, mô hình hóa thư viện Java và việc xử lý cảnh báo trong IDE, build, CI.

**Mục tiêu học tập:** sau bài này, bạn có thể diễn giải bài toán dừng và ý tưởng chứng minh bất khả quyết; phân biệt **bất khả quyết**, **khó tính toán** và **chưa đủ thông tin**; hiểu vì sao công cụ phải chọn các cách xấp xỉ hoặc giới hạn phạm vi; giải thích quan hệ giữa soundness, false positive và false negative; cuối cùng đưa ra quyết định kỹ thuật có căn cứ khi một công cụ SAST báo lỗi hoặc im lặng.

## 1. “Quyết định được” nghĩa là gì?

Một **bài toán quyết định** (*decision problem*) đặt ra câu hỏi có hai đáp án **Có/Không**. Ví dụ:

- “Đoạn mã này có chứa phép gán vào biến `count` không?”
- “Có đường thực thi nào khiến phương thức này dereference tham chiếu `null` không?”
- “Chương trình có kết thúc với mọi đầu vào hợp lệ không?”

Ba câu hỏi có vẻ tương tự, nhưng độ khó bản chất khác nhau.

**Quyết định được** (*decidable*) nghĩa là tồn tại một thuật toán tổng quát **dừng sau hữu hạn bước với mọi đầu vào thuộc phạm vi bài toán** và trả lời đúng Có/Không. Thuật toán có thể tốn rất nhiều thời gian hoặc bộ nhớ mà bài toán vẫn là quyết định được.

**Bất khả quyết** (*undecidable*) nghĩa là **không tồn tại** thuật toán đáp ứng đồng thời hai yêu cầu ấy trên **toàn bộ lớp đầu vào đang xét**. Điều đó không có nghĩa:

- không thể giải được **bất cứ ví dụ cụ thể** nào;
- không thể xây công cụ hữu ích để phát hiện nhiều lỗi;
- không thể chứng minh điều gì về một chương trình cụ thể;
- mọi câu hỏi về phần mềm đều bất khả quyết;
- máy tính hiện nay “chưa đủ mạnh” và sẽ giải được khi phần cứng nhanh hơn.

Bất khả quyết là giới hạn **về sự tồn tại của thuật toán tổng quát**, không đơn thuần là tốc độ xử lý.

### Ba loại câu hỏi thường gặp

| Câu hỏi | Loại điển hình | Có thể làm gì trong thực tế? |
| --- | --- | --- |
| “AST có lời gọi phương thức mang tên `close` không?” | Kiểm tra cấu trúc hữu hạn, quyết định được | Duyệt cây/các nút để trả lời; vẫn cần symbol resolution để biết đúng phương thức |
| “Biến cục bộ Java đã *definitely assigned* trước khi đọc chưa?” | Bài toán được ngôn ngữ/biên dịch giới hạn, quyết định được | Java compiler phân tích luồng điều khiển theo quy tắc cụ thể |
| “Mọi chương trình Java có dừng với mọi đầu vào không?” | Dạng tổng quát bất khả quyết trong mô hình tính toán đủ biểu đạt | Chứng minh cho trường hợp riêng, hoặc dùng xấp xỉ/giới hạn tài nguyên, không có lời giải tổng quát hoàn hảo |
| “Một engine symbolic có hoàn tất khám phá hàng triệu đường trong 30 giây không?” | Câu hỏi về ngân sách/độ phức tạp thực tế | Giảm phạm vi, lập thứ tự ưu tiên hoặc tóm tắt trạng thái |

**Lưu ý về mô hình:** các định lý bất khả quyết thường được phát biểu trên những mô hình tính toán lý tưởng đủ mạnh, với đầu vào và tài nguyên không bị chặn trước. Một máy vật lý cụ thể có RAM và thời gian hữu hạn là một hệ thống hữu hạn theo nghĩa khác. Đổi mô hình thành một số trạng thái hữu hạn có thể khiến bài toán về lý thuyết quyết định được bằng vét cạn, nhưng không biến nó thành một cách phân tích thực dụng. Khi nói “bài toán dừng cho Java bất kỳ” trong bài này, ta xét ngữ nghĩa chương trình ở mức tổng quát với khả năng mô phỏng tính toán không bị chặn, không phải một tiến trình bị hệ điều hành cưỡng bức kết thúc sau một thời lượng cố định.

## 2. Bài toán dừng (*halting problem*)

Đặt bài toán:

> Cho mã của một chương trình `P` và một đầu vào `x`, hãy quyết định liệu việc thực thi `P(x)` có **kết thúc** hay không.

Có rất nhiều trường hợp dễ phân tích:

```java
static int twice(int value) {
    return value * 2; // Không có vòng lặp; kết thúc khi gọi trong điều kiện bình thường
}
```

Và có nhiều trường hợp đơn giản **chắc chắn không kết thúc bình thường**:

```java
static void spinForever() {
    while (true) {
        // Vòng lặp không có đường thoát bình thường.
    }
}
```

Các ví dụ trên không chứng minh một công cụ tổng quát có thể quyết định đúng cho **mọi** chương trình. Vấn đề xuất hiện khi chương trình đủ linh hoạt để mô phỏng **một chương trình khác** và hành vi dừng phụ thuộc vào kết quả mô phỏng.

Một dạng khái niệm:

```text
simulateUntilHalt(program, input):
    mô phỏng program(input), từng bước một
    nếu mô phỏng kết thúc thì return
    nếu không kết thúc thì tiếp tục mô phỏng mãi
```

Ở đầu vào bất kỳ, muốn biết việc mô phỏng có bao giờ trả về hay không, ta quay về chính bài toán dừng.

### Ý tưởng chứng minh phản chứng của Turing

Giả sử tồn tại bộ quyết định hoàn hảo:

```text
HALTS(program, input) -> true / false
```

Bộ này **luôn dừng** và trả lời **đúng** xem `program(input)` có kết thúc hay không. Tạo chương trình `CONTRARY` nhận mã một chương trình làm đầu vào:

```text
CONTRARY(code):
    if HALTS(code, code) == true:
        while true:
            pass                 // Cố tình không kết thúc
    else:
        return                   // Kết thúc ngay
```

Bây giờ chạy `CONTRARY(CONTRARY)`, hiểu đầu vào là **mã hóa của chính chương trình**:

- Nếu `HALTS(CONTRARY, CONTRARY)` trả `true`, `CONTRARY` chọn vòng lặp vô hạn, tức **không dừng**. Bộ quyết định trả sai.
- Nếu `HALTS(CONTRARY, CONTRARY)` trả `false`, `CONTRARY` thực hiện `return`, tức **dừng**. Bộ quyết định cũng trả sai.

Hai trường hợp đều mâu thuẫn với giả định `HALTS` luôn đúng. Vậy **không có bộ quyết định tổng quát** như vậy cho mô hình tính toán đủ mạnh.

Đây là **giả mã minh họa lập luận**, không phải ví dụ về một thư viện Java thật có thể cài đặt `HALTS`. Ý tưởng cốt lõi là **tự tham chiếu và đảo ngược dự đoán**, không phải thiếu thuật toán thông minh để nhận diện `while (true)`.

## 3. Vì sao điều này liên quan tới lỗi Java?

Các câu hỏi về lỗi thường không chỉ hỏi “có cấu trúc cú pháp nào?” mà hỏi:

> “Có **ít nhất một đường chạy khả thi** tới lệnh gây lỗi không?”  
> “Mọi lần chạy được phép của phương thức này có tránh lỗi đó không?”

Trong trường hợp tổng quát, **khả năng tới được một điểm chương trình** (*reachability*) có thể được thiết kế để phụ thuộc vào việc một mô phỏng bất kỳ có kết thúc hay không.

### Ví dụ giảm bài toán dừng về khả năng xảy ra NPE

Xét **giả mã Java** với giả định `simulateUntilHalt` là bộ mô phỏng chính xác một quá trình tính toán và có hai khả năng: kết thúc bình thường sau khi máy được mô phỏng dừng, hoặc chạy mãi; nó không ném exception/thoát theo đường khác:

```java
static void triggerAfterSimulation(Machine machine, Input data) {
    simulateUntilHalt(machine, data); // Có thể không bao giờ trả về

    Object reference = null;
    reference.toString();             // Dereference null nếu tới đây
}
```

Nếu máy được mô phỏng **dừng**, lời gọi mô phỏng trả về và dòng `reference.toString()` thực thi, ném `NullPointerException`. Nếu máy được mô phỏng **không dừng**, dòng đó không bao giờ được thực thi.

Do đó, một thuật toán có thể quyết định **chính xác và tổng quát** rằng dòng NPE **có bao giờ xảy ra không** cho mọi phương thức dạng này cũng sẽ quyết định được việc máy mô phỏng có dừng không. Điều này mâu thuẫn với bài toán dừng.

**Kết luận đúng phạm vi:** bài toán xác định **khả năng xảy ra một lỗi runtime trên đường thực thi** của chương trình tổng quát có thể bất khả quyết. Tuy nhiên, việc tìm thấy một lệnh `reference.toString()` ngay sau `reference = null` là một **dấu hiệu cú pháp/luồng dữ liệu** có thể nhận diện dễ dàng. Câu hỏi khó là **đường đi đến đó có khả thi không**.

### Không đánh đồng “có dòng mã nguy hiểm” với “có lần chạy gây lỗi”

```java
static void neverDereferenceOnThisPath(int value) {
    if (value > 0 && value < 0) {
        Object object = null;
        object.toString();
    }
}
```

Điều kiện `value > 0 && value < 0` không thể đúng với cùng giá trị `value` trong đoạn này. Một phân tích đường đi đủ chính xác có thể loại nhánh, dù mẫu dereference null xuất hiện rõ ràng trong mã.

Ngược lại:

```java
static void maybeDereference(String name) {
    if (name == null) {
        name.length();
    }
}
```

Với `name == null`, nhánh đúng dẫn tới NPE. Trên miền tham số được phép truyền `null`, đây là đường lỗi **có đầu vào cụ thể**, không đòi hỏi giải một bài toán bất khả quyết tổng quát.

**Bài học:** Lý thuyết cho biết **không thể tự động giải hoàn hảo toàn bộ lớp chương trình**; nó không ngăn chúng ta chứng minh đúng những trường hợp cụ thể bằng phân tích đường đi hoặc kiểm thử.

## 4. Định lý Rice nói gì và không nói gì?

Một kết quả lý thuyết thường đi cùng bài toán dừng là **định lý Rice**. Ở dạng khái quát, nó phát biểu rằng mọi **tính chất ngữ nghĩa không tầm thường** của **hàm tính được từng phần** (*partial computable function*) là bất khả quyết khi xét các chương trình mô tả hàm ấy.

- **Tính chất ngữ nghĩa**: phụ thuộc vào hàm/hành vi được tính, không chỉ hình dạng văn bản của chương trình.
- **Không tầm thường**: đúng với ít nhất một hàm tính được và sai với ít nhất một hàm tính được khác.
- **Phạm vi**: thuộc tính của **hàm được tính**, trong mô hình tính toán tổng quát; không phải phát biểu “mọi thuộc tính có liên quan đến phần mềm đều bất khả quyết”.

Ví dụ về thứ **không** thuộc phạm vi khẳng định trên: “mã có token `while` không?”, “chữ ký phương thức có annotation `@Override` không?”, “mã nguồn có vi phạm một quy tắc đặt tên không?” Đây là những thuộc tính cú pháp/metadata có thể quyết định bằng các phép kiểm tra hữu hạn.

Một số thuộc tính của **trace thực thi**, bộ nhớ, bảo mật hoặc concurrency không được chứng minh bất khả quyết chỉ bằng cách nhắc tên định lý Rice; cần xác định chính xác thuộc tính và xây dựng lập luận phù hợp, thường thông qua **phép quy giảm** (*reduction*) từ một bài toán đã biết bất khả quyết.

### Vì sao nên biết định lý nhưng không viện dẫn máy móc?

Một báo cáo “mọi lỗi đều bất khả quyết vì định lý Rice” là quá rộng và thiếu chính xác. Trên một **tập chương trình hạn chế**, nhiều câu hỏi có thể quyết định được. Chẳng hạn, compiler Java có thể kiểm tra kiểu và quy tắc definite assignment; một bộ model checker có thể vét cạn toàn bộ hệ thống **hữu hạn trạng thái** nếu mô hình và tài nguyên cho phép.

Điều quan trọng là **xác định đúng câu hỏi**: “có một chuỗi token?” khác rất xa “có lần chạy thực sự dẫn đến lỗi?”, và một phương thức không vòng lặp/không lời gọi ngoài có thể dễ chứng minh hơn một hệ thống có heap, reflection và tương tác môi trường.

## 5. Ba giới hạn cần tách biệt: bất khả quyết, độ phức tạp, mô hình thiếu

| Loại giới hạn | Ý nghĩa | Ví dụ trong phân tích Java | Hướng xử lý |
| --- | --- | --- | --- |
| **Bất khả quyết** (*undecidability*) | Không tồn tại thuật toán đúng, luôn kết thúc cho **mọi** đầu vào của bài toán tổng quát | Dừng của chương trình bất kỳ; khả năng tới một lệnh được xây dựng phụ thuộc việc dừng | Chọn bài toán hẹp, chấp nhận xấp xỉ hoặc chứng minh theo điều kiện |
| **Khó tính toán** (*complexity/scalability*) | Có thể quyết định được về lý thuyết nhưng quá tốn thời gian/bộ nhớ | Khám phá trạng thái tăng rất nhanh; nhiều nhánh, heap và thread | Tóm tắt, giảm trạng thái, đặt ngân sách, phân tích theo ưu tiên |
| **Thiếu mô hình hoặc dữ liệu** | Công cụ không nhìn thấy đầy đủ hành vi, hoặc thiếu contract/config | Reflection, JNI, HTTP binding, dependency injection, native code, thư viện không có summary | Bổ sung entrypoint, dependency, framework models, test hoặc khai báo giả định |

Ba vấn đề này có thể cùng tồn tại. Ví dụ, kiểm tra một tập hữu hạn trạng thái là **quyết định được về lý thuyết**, nhưng không thể chạy hết trong CI; đồng thời, ứng dụng dùng reflection khiến call graph xây dựng từ bytecode còn thiếu. Việc tăng timeout giải quyết được **một phần vấn đề chi phí**, không làm bài toán tổng quát trở nên quyết định được và cũng không tự động sửa mô hình sai.

### Path explosion không đồng nhất với undecidability

Với `n` câu lệnh rẽ nhánh độc lập, số đường đi có thể tăng xấp xỉ theo `2^n`. Một symbolic executor có thể hết ngân sách dù chương trình không chứa vòng lặp vô hạn. Đây là **bùng nổ số đường** (*path explosion*), một trở ngại về độ phức tạp và tài nguyên.

Ngược lại, ngay cả khi engine có máy chủ nhanh không giới hạn theo nhu cầu, thuật toán quyết định tổng quát bài toán dừng vẫn **không tồn tại** trong mô hình của định lý. Không nên dùng “máy đủ mạnh” như lời giải cho giới hạn lý thuyết.

## 6. Vì sao công cụ phân tích tĩnh vẫn hữu ích?

Vì công cụ **không cố giải bài toán tổng quát một cách hoàn hảo**. Thay vào đó, nó chọn một hoặc nhiều hướng:

1. **Giới hạn ngôn ngữ hoặc tính chất:** chỉ kiểm tra một lớp lỗi hoặc một tập cấu trúc chương trình có thuật toán hữu hạn.
2. **Xấp xỉ bảo thủ:** biểu diễn tập hành vi có thể xảy ra bằng một miền trừu tượng, chấp nhận dư thừa để không bỏ mất những hành vi đã mô hình hóa.
3. **Tập trung vào ứng viên lỗi:** dùng heuristic hoặc mẫu mã để gợi ý điểm nguy hiểm; không đưa ra bảo đảm bao phủ mọi lỗi.
4. **Chỉ chứng minh một phần:** công cụ có thể chứng minh an toàn cho những hàm/phạm vi đáp ứng điều kiện, để phần còn lại ở trạng thái *unknown*.
5. **Giới hạn độ sâu và thời gian:** ưu tiên chạy trong ngân sách của IDE/CI, ghi rõ giới hạn phạm vi và nguyên nhân chưa phân tích.
6. **Kết hợp công cụ:** static analysis, unit/integration test, fuzzing, runtime monitoring và code review bổ sung bằng chứng cho nhau.

Không có phương án duy nhất tốt nhất cho mọi tình huống. Một rule cú pháp rất nhanh có thể cực kỳ hữu ích để tìm API nguy hiểm; một analyzer dùng CFG, luồng dữ liệu và mô hình heap sâu hơn có thể giảm cảnh báo sai nhưng tốn nhiều tài nguyên. Một bộ chứng minh hình thức có thể xác nhận một thuộc tính cụ thể nếu được cung cấp invariant và giả định phù hợp.

**Không bảo đảm hoàn hảo** khác với **không có giá trị**: công cụ giúp phát hiện sớm lỗi có thật, áp chuẩn code và hướng sự chú ý vào đường đi rủi ro trước khi lỗi đi vào sản phẩm.

## 7. Soundness, completeness, false positive và false negative

Để hiểu chính xác giới hạn, cần **cố định loại tuyên bố mà công cụ đưa ra**. Giả sử câu hỏi là “có một đường thực thi làm lỗi `E` xảy ra không?” và công cụ đánh dấu một số chương trình là “có thể xảy ra `E`”.

- **True positive (TP):** công cụ báo và có lỗi thực theo hợp đồng/phạm vi đã định nghĩa.
- **False positive (FP):** công cụ báo nhưng không có đường lỗi thật theo phạm vi ấy.
- **False negative (FN):** có lỗi thật nhưng công cụ không báo.
- **True negative (TN):** không có lỗi và công cụ không báo.

| Thực tế / Công cụ | **Có cảnh báo** | **Không có cảnh báo** |
| --- | --- | --- |
| **Lỗi tồn tại** | TP | FN |
| **Lỗi không tồn tại** | FP | TN |

### Xấp xỉ bao trên (*over-approximation*)

Một phép phân tích *may* **sound** theo nghĩa bao trùm những hành vi thực mà nó mô hình hóa, có thể dùng miền như `MAYBE_NULL` hoặc `[-∞,+∞]`. Nếu một đường **không thể** gây NPE trong toàn bộ tập trạng thái trừu tượng thì công cụ có cơ sở chứng minh không có NPE ở đường đó, **với giả định mô hình đúng**.

Nhưng vì xấp xỉ chứa nhiều hành vi **không thật sự khả thi**, công cụ có thể báo khả năng NPE dù trong ứng dụng không có đầu vào nào đi được đường lỗi: **false positive**.

Về mặt ý tưởng:

\[
Behaviors_{\mathrm{concrete}}
\subseteq
\gamma(Behaviors_{\mathrm{abstract}})
\]

Điều kiện bao hàm này chỉ có ý nghĩa khi công cụ mô hình đúng ngữ nghĩa Java, thư viện, đường gọi và đầu vào **trong phạm vi công bố**. Một call graph bỏ sót callback có thể phá vỡ giả định bao phủ dù thuật toán dữ liệu bên trong có tính chất toán học tốt.

### Xấp xỉ bao dưới và tìm chứng cứ (*under-approximation*)

Một công cụ kiểm tra những đường đi cụ thể có thể tạo một **witness**: đầu vào và đường thực thi tái hiện lỗi. Nếu witness được kiểm tra trên đúng ngữ nghĩa thực thi, nó là bằng chứng mạnh **có lỗi**. Nhưng công cụ chỉ khám phá được một phần đường đi nên có thể **bỏ sót** những lỗi khác.

Đây là động lực để dùng concolic execution, fuzzing hay kiểm thử cụ thể: *tìm được phản ví dụ* rất hữu ích, còn *không tìm được* không đồng nghĩa chương trình an toàn.

### Chú ý cách dùng thuật ngữ sound/complete

Trong tài liệu học thuật, “soundness” và “completeness” có thể được định nghĩa theo **hướng kết luận** của hệ thống: hệ chứng minh thuộc tính an toàn, bộ phát hiện bug, quan hệ mô hình và thực tế, hoặc logic suy diễn. Vì thế không nên dùng từ “sound” đơn độc để khẳng định công cụ **không có false positive** hay **không có false negative**.

Khi trao đổi kỹ thuật, nên viết **rõ hơn**:

- “Phân tích bao trên mọi đường khả thi đã mô hình hóa; có thể còn cảnh báo sai.”
- “Mỗi witness đã được replay và xác nhận một hành vi lỗi; không cam kết tìm được mọi lỗi.”
- “Quy tắc này chỉ phát hiện một mẫu cú pháp; không có bảo đảm đầy đủ về đường thực thi.”
- “Kết quả `safe` chỉ đúng dưới tập giả định về entrypoint, thư viện và concurrency sau đây.”

Cách diễn đạt theo **hành vi, phạm vi và điều kiện** hữu ích hơn một nhãn tuyệt đối.

## 8. Diễn giải trừu tượng: hy sinh độ chính xác để hội tụ

Trong **abstract interpretation**, một trạng thái trừu tượng đại diện nhiều trạng thái runtime. Một miền nullness đơn giản có thể có:

```text
                  MAYBE_NULL (⊤)
                   /       \
                 NULL     NON_NULL
                   \       /
                 UNREACHABLE (⊥)
```

Nếu một nhánh gán `null` và nhánh khác gán chuỗi khác `null`, phép **join** ở điểm hợp có thể cho `MAYBE_NULL`. Đây là lựa chọn **bao phủ cả hai khả năng**, không phải khẳng định có đầu vào làm chương trình thật chạy mỗi đường.

Ở vòng lặp, công cụ truyền thông tin đến khi đạt điểm ổn định. Với miền khoảng có chuỗi tăng vô hạn như `[0,0] ⊑ [0,1] ⊑ [0,2] ⊑ ...`, **widening** có thể nới kết quả lên `[0,+∞]` để bảo đảm hội tụ. Kết quả là một **điểm sau cố định** bao phủ hành vi trong mô hình, nhưng có thể rộng hơn nhiều so với tập giá trị thực.

### Ví dụ Java: kết quả quá rộng không phải hành vi runtime

```java
static int bounded(int limit) {
    if (limit < 0 || limit > 100) {
        throw new IllegalArgumentException("out of range");
    }
    int i = 0;
    while (i < limit) {
        i++;
    }
    return i;
}
```

Trên đường trả về bình thường, `limit` thuộc `[0,100]`, `i` bắt đầu từ 0 và chỉ tăng đến `limit`. Không có overflow `int` trong ví dụ này; vì thế `i` không thể lớn hơn 100 tại `return`.

Một phân tích interval áp widening sớm nhưng không thu hẹp lại có thể giữ `i ∈ [0,+∞]` và không chứng minh được cận trên 100. Nếu quy tắc kiểm tra `i <= 100` phát ra cảnh báo, nguyên nhân có thể là **giới hạn độ chính xác của miền/thuật toán**, không phải hành vi thật vượt 100.

Một giải pháp có thể dùng **widening có ngưỡng**, **narrowing**, miền quan hệ (*relational domain*) hoặc một invariant được chứng minh. Những cải tiến này giúp **một số** câu hỏi cụ thể được giải tốt hơn; chúng không làm biến mất tính bất khả quyết của lớp bài toán tổng quát.

## 9. Thực thi ký hiệu: SAT không luôn là lỗi đã xảy ra

Trong **symbolic execution**, công cụ biến tham số thành biểu thức ký hiệu, chọn nhánh và gửi **path constraints** tới solver.

```java
static int quotient(int total, int items) {
    if (items < 0) {
        throw new IllegalArgumentException();
    }
    int denominator = items - 1;
    return total / denominator;
}
```

Để đi tới phép chia, cần `items >= 0`; để mẫu số bằng 0, cần `items - 1 == 0`. Solver có thể tìm:

```text
SAT
items = 1
total = 10
```

Đây là một **đầu vào ứng viên**. Nếu chạy thật lời gọi `quotient(10, 1)` trên mã Java này, phép chia số nguyên với mẫu số 0 ném `ArithmeticException`. Lúc ấy có **bằng chứng runtime** về exception, nhưng vẫn phải đối chiếu hợp đồng API để quyết định đó là bug hay cách từ chối đầu vào đã được quy định.

Quan trọng:

- **SAT**: các ràng buộc của **mô hình solver** có nghiệm; chưa đồng nghĩa đã chạy chương trình.
- **UNSAT**: công thức đã gửi không có nghiệm; chưa đồng nghĩa mọi đường đi của chương trình an toàn.
- **UNKNOWN/timeout**: chưa kết luận trong giới hạn solver.
- **Replay thành công**: sự kiện đã quan sát được trên bản build và môi trường cụ thể.
- **Không tìm được witness**: có thể do giới hạn vòng lặp, ngân sách tìm kiếm hoặc thiếu entrypoint.

Java có ngữ nghĩa số nguyên hữu hạn: phép cộng `int` có thể tràn. Nếu bộ giải dùng số nguyên toán học vô hạn không phù hợp, nó có thể báo UNSAT cho một đường mà Java thực tế đi được. Vì vậy chứng cứ không chỉ là “solver rất mạnh”, mà còn là **model có đúng Java không**.

## 10. Những câu hỏi có phạm vi hẹp vẫn giải được

Bất khả quyết không ngăn nhà phát triển **thiết kế bài toán để nó quyết định được** hoặc chứng minh được trong phạm vi cụ thể.

### 10.1. Kiểm tra cú pháp và kiểu

Java compiler có các quy tắc hữu hạn để kiểm tra cú pháp, kiểu và definite assignment theo đặc tả ngôn ngữ. Một lệnh như:

```java
static int invalid(boolean flag) {
    int value;
    if (flag) {
        value = 10;
    }
    return value; // Lỗi biên dịch: chưa chắc được gán trên mọi đường đi
}
```

bị từ chối vì không đáp ứng quy tắc definite assignment. Không cần giải bài toán dừng tổng quát để kết luận điều này. Ví dụ không phải “bug runtime do compiler cho qua”, mà là **lỗi biên dịch được kiểm tra bằng phân tích tĩnh**.

### 10.2. Đường đi hữu hạn và tiền điều kiện rõ ràng

```java
static int safeDivide(int total, int divisor) {
    if (divisor == 0) {
        throw new IllegalArgumentException("divisor must be nonzero");
    }
    return total / divisor;
}
```

Ở đường tới phép chia, `divisor != 0` đã được kiểm tra; có thể chứng minh không ném `ArithmeticException` **do chia số nguyên cho 0** tại lệnh này. Kết luận không nói phương thức không bao giờ ném exception (guard có thể ném có chủ đích), cũng không chứng minh mọi hành vi khác đều đúng.

### 10.3. Model checking hữu hạn trạng thái

Nếu ta có mô hình với **số trạng thái hữu hạn**, có thể dùng kỹ thuật duyệt trạng thái để kiểm tra reachability hoặc các thuộc tính phù hợp. Về lý thuyết, khám phá hết trạng thái có thể cho kết luận đầy đủ **cho mô hình ấy**.

Nhưng hệ thống thực có thể tạo không gian trạng thái cực lớn do heap, số luồng và interleavings; một mô hình hữu hạn có thể bỏ qua phần môi trường hoặc cắt giới hạn input. Khi đó câu “đã model-check thành công” luôn cần bổ sung **mô hình, giới hạn và giả định**.

### 10.4. Chứng minh bằng invariant hoặc contract

Thay vì yêu cầu công cụ tự suy ra mọi thứ, lập trình viên có thể cung cấp:

- **Precondition:** đầu vào hợp lệ.
- **Postcondition:** kết quả phải thỏa điều kiện nào nếu hàm trả về.
- **Loop invariant:** điều gì luôn đúng ở đầu các lần lặp.
- **Ranking function/variant:** đại lượng thuộc một miền có thứ tự tốt, giảm theo vòng lặp và giúp chứng minh kết thúc khi các điều kiện đầy đủ.

Ví dụ lặp trên `i` từ 0 tới 100 có thể dùng invariant `0 <= i && i <= 100` và chứng minh nó được bảo toàn. Nếu cần **chứng minh kết thúc**, còn phải xét điều kiện vòng và một đại lượng tiến triển được ràng buộc thích hợp.

Một verifier có thể kiểm tra những nghĩa vụ chứng minh cụ thể nếu bài toán được mã hóa trong một lý thuyết mà solver hỗ trợ, hoặc cần thêm chứng minh thủ công. Công cụ từ chối/không giải được invariant không tự chứng minh chương trình sai.

## 11. Giới hạn mô hình trong Java thực tế

Ngoài bất khả quyết, một báo cáo SAST còn phụ thuộc **tập hành vi mà analyzer nhìn thấy**.

| Cơ chế trong ứng dụng | Nguy cơ về mô hình | Hệ quả với cảnh báo |
| --- | --- | --- |
| **Dynamic dispatch / interfaces** | Có thể thiếu đích của lời gọi ảo | Bỏ sót side effect, return value hoặc đường dữ liệu |
| **Reflection / method handles** | Đích gọi/field được xác định khi chạy | Call graph hoặc heap model thiếu cạnh |
| **Dependency injection, proxy, AOP** | Framework tạo object và bao quanh lời gọi | Nhận sai tiền điều kiện, transaction, validation hoặc callback |
| **JNI / native code** | Không thấy toàn bộ ngữ nghĩa của thư viện ngoài Java | Thao tác heap/file/network có thể không được theo dõi |
| **Concurrency** | Nhiều cách xen kẽ truy cập giữa luồng | Race/deadlock khó kiểm tra, mô hình có thể phải xấp xỉ |
| **I/O, DB, filesystem, network** | Hành vi chịu ảnh hưởng bởi môi trường | Không thể khẳng định trạng thái runtime chỉ từ mã của một phương thức |
| **Mã sinh/bytecode transform** | Mã chạy thực khác source trước xử lý | Cần phân tích đúng giai đoạn build và artifact |
| **Mô hình API sai phiên bản** | Contract nullness, exception hoặc security khác giả định | Có thể tạo cả FP lẫn FN |

Ví dụ `@Transactional` trong Spring **không có nghĩa Java tự bảo đảm transaction** cho mọi lời gọi phương thức. Cơ chế proxy, gọi nội bộ `this.method()`, cấu hình transaction manager và các cách interception khác đều ảnh hưởng hành vi. Một phân tích coi annotation là bảo đảm vô điều kiện có thể **bỏ sót rủi ro thực**.

Tương tự, `@NotNull` hoặc `@Valid` không làm mọi lời gọi Java đều tự động được validation; phải biết annotation được công cụ/runtime nào xử lý và trên **đường gọi nào**. Đây là vấn đề **mô hình/hợp đồng**, khác với định lý bất khả quyết.

## 12. Cách đọc kết luận “an toàn”, “có thể lỗi” và “không biết”

Một số engine phân biệt ba loại kết quả thay vì ép tất cả thành Có/Không:

| Kết luận | Cách đọc có trách nhiệm |
| --- | --- |
| **Property proved** | Thuộc tính đã được chứng minh **trong phạm vi và giả định** của mô hình đã công bố |
| **Potential issue** | Có đường/mẫu/trạng thái trừu tượng không loại trừ được lỗi; cần đánh giá khả thi |
| **Concrete witness reproduced** | Hành vi đã được chạy và quan sát trên bản build/đầu vào cụ thể |
| **Inconclusive / unknown** | Chưa đủ thông tin, chưa đủ ngân sách hoặc solver không kết luận |
| **No findings** | Không có cảnh báo từ các quy tắc/phạm vi đã chạy; **không** đồng nghĩa “không có bug” |
| **Suppressed** | Cảnh báo bị lọc theo chính sách; không tự phản ánh code an toàn |

Ngay cả kết luận “proved” cũng không thể tách khỏi các **tiền đề**: phiên bản Java, bytecode đã phân tích, danh sách entrypoint, giả định về concurrency, summary của thư viện và môi trường. Chứng minh đúng trên một mô hình sai vẫn có thể không áp dụng cho hệ thống thật.

### Ví dụ minh họa false positive do không xét nhánh

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

Một công cụ chỉ thấy tham số `String` “có thể null” và cảnh báo ở `length()` mà không xét nhánh `return` có thể tạo **false positive**. Phân tích CFG theo đường đi hợp lý biết đường tới `length()` có `input != null`.

Không cần viện dẫn lý thuyết bất khả quyết để giải thích cảnh báo này: nguyên nhân gần có thể là **độ nhạy theo đường đi không đủ**. Biết khái niệm bất khả quyết giúp người dùng hiểu vì sao công cụ phải giới hạn xấp xỉ, nhưng việc xử lý một cảnh báo cụ thể vẫn phải dựa trên **đường dữ liệu, điều kiện và giả định cụ thể**.

## 13. Quy trình xử lý cảnh báo trong IDE, build và CI

Khi static analyzer báo một vấn đề trong dự án Java, quy trình hữu ích là:

1. **Xác định đúng thuộc tính:** cảnh báo là NPE, resource leak, SQL injection, unreachable code, data race hay chỉ style? Không dùng một chuẩn bằng chứng cho mọi loại.
2. **Tìm đường dẫn đến điểm lỗi:** xem source, sink, biến, field, nhánh CFG và đường gọi liên quan. Đọc stack/path trace nếu công cụ cung cấp.
3. **Xác định mức kết luận:** chỉ khớp mẫu, over-approximation, solver SAT, witness đã replay hay chứng minh đã hoàn tất?
4. **Kiểm tra các giả định:** entrypoint, đầu vào hợp lệ, framework, phiên bản thư viện, cấu hình build, kiểu số Java, alias/concurrency.
5. **Tìm phản ví dụ hoặc chứng minh cục bộ:** viết unit test biên, integration test, fuzzing hoặc suy luận từ invariant/contract.
6. **Sửa nguyên nhân khi có bằng chứng:** thêm kiểm tra phù hợp, thay API nguy hiểm, quản lý resource, tách state mutable hoặc củng cố hợp đồng.
7. **Nếu là false positive có căn cứ:** lưu lời giải thích ngắn, thu hẹp suppression tới dòng/rule liên quan; tránh tắt rộng một nhóm cảnh báo.
8. **Nếu chưa xác minh:** giữ trạng thái **unknown/unverified** cùng giới hạn đã biết, không tự quy thành an toàn hoặc lỗi chắc chắn.

### Chia việc giữa các tầng công cụ

| Tầng | Giá trị thường mang lại | Không nên kỳ vọng |
| --- | --- | --- |
| **IDE** | Phản hồi sớm về kiểu, nullness, pattern và đường đi nhỏ | Phân tích toàn bộ runtime với mọi dependency mà không có chi phí |
| **Compiler/build** | Lỗi ngôn ngữ rõ ràng, các rule source/bytecode được cấu hình | Chứng minh hệ thống không có mọi lỗi runtime |
| **SAST trong CI** | Theo dõi dữ liệu xuyên hàm, kiểm tra nguồn–đích, cảnh báo ưu tiên | Không có false positive hoặc không bỏ sót mọi đường runtime |
| **Unit/integration test** | Bằng chứng quan sát với input cụ thể | Bao phủ mọi giá trị/nhánh/điều kiện ngoài phạm vi test |
| **Fuzzing/concolic** | Tìm input gây hành vi thực, mở rộng coverage | Chứng minh an toàn chỉ vì chưa tìm thấy crash |
| **Chứng minh hình thức có điều kiện** | Bảo đảm mạnh cho thuộc tính đã mô tả và tiền đề được đáp ứng | Tự động chứng minh mọi thứ của ứng dụng bất kỳ |

Các công cụ Java như PMD, Error Prone, SpotBugs hoặc các SAST engine chuyên sâu có **mô hình, phạm vi và quy tắc khác nhau**. Không nên gán cho mọi công cụ lời bảo đảm “sound” hay “complete” một cách đồng nhất. Khi cấu hình CI, hãy kiểm tra **rule cụ thể**, các lớp file/bytecode được quét, thư viện và framework đã được mô hình hóa, cùng ngân sách phân tích.

Một pipeline nên lưu **baseline**, phiên bản analyzer, cảnh báo mới, quyết định triage có bằng chứng, và regression test cho lỗi đã tái hiện. Việc không phát sinh cảnh báo mới là tín hiệu hữu ích, **không phải một định lý chứng minh dự án hoàn toàn an toàn**.

## 14. Khi nào nên tin một bảo đảm?

Một tuyên bố bảo đảm có giá trị khi có thể trả lời rõ năm câu hỏi:

| Câu hỏi | Ví dụ trả lời tốt |
| --- | --- |
| **Bảo đảm thuộc tính nào?** | “Không thể dereference `null` ở lời gọi `name.length()` này trên các đường được mô hình hóa.” |
| **Trên phạm vi mã nào?** | “Module Java X, bytecode từ commit Y, entrypoint là public handler Z.” |
| **Dựa trên tiền đề nào?** | “Input `name` đã qua `Objects.requireNonNull` trên mọi đường tới lệnh gọi; không có phép gán lại.” |
| **Công cụ có thể đã bỏ sót gì?** | “Chưa mô hình hóa native call và reflection ở các nhánh ngoài phạm vi.” |
| **Có bằng chứng kiểm tra chéo không?** | “Có đường CFG/chứng minh, test biên và configuration snapshot.” |

Nếu không trả lời được các câu hỏi này, không nên trình bày “SAST đã chứng minh code an toàn” trước nhóm phát triển hoặc bộ phận bảo mật. Cách viết chính xác hơn là “Không tìm thấy lỗi thuộc nhóm A trong phạm vi phân tích B với giả định C”.

**Đừng biến bất khả quyết thành lời biện hộ cho code thiếu an toàn.** Dù không thể có bộ phân tích tổng quát hoàn hảo, lập trình viên vẫn có thể viết guard rõ ràng, dùng API có hợp đồng tốt, tránh trạng thái chia sẻ không cần thiết, và thiết kế hệ thống sao cho những thuộc tính quan trọng **dễ kiểm tra**.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| “Bất khả quyết nghĩa là không thể phát hiện bug bằng máy.” | Chỉ không có thuật toán **tổng quát, luôn dừng và luôn đúng** cho toàn lớp bài toán bất khả quyết. |
| “Mọi thuộc tính của chương trình đều bất khả quyết.” | Kiểm tra cú pháp, kiểu và nhiều thuộc tính trên mô hình hạn chế là quyết định được. |
| “Lỗi phát hiện bởi static analyzer chắc chắn là bug.” | Một cảnh báo *may* có thể là false positive do xấp xỉ. |
| “Không có cảnh báo nghĩa là không có lỗi.” | Có thể do giới hạn rule, đường gọi, model, ngân sách hoặc false negative. |
| “Solver trả SAT tức runtime đã ném exception.” | SAT chứng minh nghiệm của **công thức**, chưa chứng minh đã replay trên Java thật. |
| “UNSAT trên vài đường là toàn chương trình an toàn.” | Cần chứng minh các đường lỗi liên quan đã được bao phủ và mô hình chính xác. |
| “Bỏ widening sẽ giải quyết vấn đề.” | Có thể làm phân tích không hội tụ hoặc quá chậm, và không vượt qua giới hạn bất khả quyết. |
| “Phần cứng nhanh hơn biến bài toán bất khả quyết thành quyết định được.” | Nhanh hơn chỉ cải thiện chi phí của thuật toán có sẵn; không tạo bộ quyết định tổng quát vốn không tồn tại. |
| “Bài toán cụ thể khó nên chắc chắn bất khả quyết.” | Khó về tính toán khác với không có thuật toán luôn đúng/luôn dừng. |
| “Định lý Rice chứng minh mọi quy tắc SAST đều bất khả quyết.” | Rice có phạm vi ngữ nghĩa cụ thể; nhiều rule cú pháp/kiểu quyết định được. |
| “Suppress là sửa được lỗi.” | Suppression thay báo cáo, không thay hành vi chương trình. |

## 16. Bài tập tự kiểm tra

**Bài 1 — Câu hỏi quyết định.** Hãy phân loại hai yêu cầu: (a) “Tìm mọi vị trí có chữ `while` trong một source file hữu hạn”; (b) “Cho chương trình bất kỳ và đầu vào bất kỳ, luôn xác định được chương trình có dừng không”. Vì sao kết quả khác nhau?

**Bài 2 — Quy giảm về NPE.** Một phương thức mô phỏng máy tính tùy ý rồi mới dereference `null`. Nếu có công cụ trả đúng Có/Không cho câu hỏi “dòng NPE có tới được không?” trên **mọi** phương thức dạng này, nó sẽ giúp giải bài toán gì?

**Bài 3 — Tính sound.** Một phân tích nullness bao phủ toàn bộ các khả năng trong mô hình và báo `MAYBE_NULL` tại một lệnh gọi. Có thể kết luận chắc chắn xảy ra NPE không? Khi nào ta có thể chứng minh **không có NPE do receiver null**?

**Bài 4 — Bài toán hữu hạn.** Một hệ thống được giới hạn chính xác vào 20 trạng thái và có sơ đồ chuyển trạng thái đầy đủ. Khả năng tới trạng thái lỗi có quyết định được không? Điều gì có thể khiến việc áp dụng vào ứng dụng Java thật vẫn khó?

**Bài 5 — Phân biệt độ phức tạp.** Một chương trình không vòng lặp có 30 điều kiện độc lập. Symbolic executor bị hết thời gian do số đường quá lớn. Đây có phải chứng minh rằng bài toán riêng ấy bất khả quyết không?

**Bài 6 — Tự kiểm tra lỗi Java.**

```java
static int read(String text) {
    if (text == null) {
        return -1;
    }
    return text.length();
}
```

Nếu công cụ vẫn báo NPE tại `text.length()`, nên kiểm tra những thông tin nào trước khi kết luận là true positive hay false positive?

**Bài 7 — SAT và replay.** Công cụ sinh đầu vào `items=1` cho phép chia `total/(items-1)` rồi báo SAT. Vì sao chưa nên ghi “lỗi runtime đã được xác nhận”? Sau bước nào mới được nói rằng một hành vi đã xảy ra?

**Bài 8 — Phạm vi bảo đảm.** Câu báo cáo nào chính xác hơn: “Codebase này đã an toàn tuyệt đối”, hay “Không có cảnh báo mới của các rule đang bật trên các module được quét trong CI”? Vì sao?

### Gợi ý đáp án

1. (a) **Quyết định được**: duyệt file hữu hạn. (b) **Bất khả quyết** trong mô hình tổng quát của bài toán dừng; không có thuật toán vừa luôn kết thúc vừa luôn đúng trên tất cả chương trình–đầu vào.
2. Nó sẽ quyết định được **bài toán dừng**: máy mô phỏng dừng khi và chỉ khi chương trình đi tới dereference `null` (theo giả định mô phỏng chính xác, không có đường thoát khác).
3. Không. `MAYBE_NULL` nghĩa là chưa loại trừ khả năng. Có thể chứng minh không có NPE do receiver null nếu trên mọi đường tới lời gọi, tham chiếu chắc chắn `NON_NULL` và mô hình bao phủ đúng các tác động liên quan.
4. **Có**, có thể duyệt trạng thái hữu hạn. Ứng dụng Java thật có thể có lượng trạng thái/heap/interleaving khổng lồ hoặc mô hình bỏ qua môi trường, nên khó đạt sự bao phủ đầy đủ thực tế.
5. **Không**. Đây trước hết là khó khăn **độ phức tạp và ngân sách** (*path explosion*), không tự chứng minh bài toán đã xét bất khả quyết.
6. Kiểm tra CFG: nhánh `text == null` trả về trước; điều kiện tới `length()` là `text != null`. Kiểm tra công cụ có phân tích đường đi, giá trị tham số, các side effect và phạm vi mã đúng không.
7. SAT là nghiệm của ràng buộc ký hiệu, chưa có quan sát runtime. Cần **chạy lại** đầu vào trên bản build/harness tương ứng, xác nhận đúng đường và exception; sau đó đối chiếu với đặc tả mới xác nhận có bug hay không.
8. Câu thứ hai đúng phạm vi và có thể kiểm tra. Việc không có cảnh báo mới không bao gồm mọi lỗi, mọi phiên bản thư viện, mọi runtime input hoặc các rule chưa bật.

**Ghi nhớ:** Bất khả quyết không có nghĩa **không thể phân tích chương trình**, mà là **không thể có một bộ quyết định tổng quát, luôn dừng và luôn trả lời đúng mọi trường hợp** cho những bài toán ngữ nghĩa như bài toán dừng. Phân tích tĩnh Java có giá trị vì biết **giới hạn phạm vi**, **xấp xỉ hành vi** và **làm rõ bằng chứng**. Khi dùng SAST trong IDE, build hay CI, hãy phân biệt vấn đề lý thuyết với khó khăn về chi phí/mô hình, và luôn đọc cảnh báo cùng điều kiện, độ chính xác và giới hạn đã được công bố.
