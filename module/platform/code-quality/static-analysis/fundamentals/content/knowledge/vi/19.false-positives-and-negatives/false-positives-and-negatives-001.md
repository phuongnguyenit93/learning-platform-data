# Cảnh báo đúng, cảnh báo sai và lỗi không được phát hiện

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách phân tích tĩnh mã nguồn và bytecode Java, từ đồ thị luồng điều khiển (CFG), luồng dữ liệu, diễn giải trừu tượng đến quy tắc phát hiện lỗi và nguy cơ bảo mật. Một trình phân tích có thể tạo hàng trăm cảnh báo, nhưng **số cảnh báo không đồng nghĩa số lỗi thật**. Một số finding nêu đúng vấn đề cần sửa; một số chỉ tồn tại trong mô hình bảo thủ; và có những lỗi thật không xuất hiện trong báo cáo.

Bài học thuộc chương **Cảnh báo sai và bỏ sót** tập trung vào ba khái niệm nền tảng:

- **True positive (TP) — cảnh báo đúng:** công cụ phát cảnh báo về một vấn đề thật, trong phạm vi thuộc tính và hợp đồng đã định nghĩa.
- **False positive (FP) — cảnh báo sai:** công cụ phát cảnh báo nhưng vấn đề mà cảnh báo khẳng định hoặc gợi ý **không tồn tại** theo ngữ nghĩa và phạm vi kiểm tra.
- **False negative (FN) — lỗi bị bỏ sót:** một vấn đề thật nằm trong phạm vi đánh giá mà công cụ **không phát hiện hoặc không báo cáo**.

Để đánh giá định lượng, ta còn cần **true negative (TN)**: trường hợp **không có vấn đề** và **không được công cụ cảnh báo**. Nhưng trong phân tích mã nguồn, việc xác định TN cần đơn vị đánh giá và ground truth rõ ràng; không được xem mọi dòng không có warning là một TN.

Mục tiêu của bài không phải đánh giá một công cụ “tốt” chỉ bằng số cảnh báo ít hay nhiều. Mục tiêu là **phân loại có căn cứ**, giải thích vì sao có FP/FN, tìm cách sửa lỗi thật và cải thiện độ chính xác mà không vô tình che mất các đường lỗi khác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Định nghĩa TP, FP, FN, TN dựa trên **sự thật về thuộc tính cần kiểm tra**, không chỉ theo việc report có xuất hiện hay không.
2. Đọc **ma trận nhầm lẫn** (confusion matrix) và tính precision, recall, false positive rate khi có tập đánh giá tin cậy.
3. Phân biệt **finding khả dĩ** với **lỗi đã có nhân chứng**, đồng thời hiểu vì sao “không tái hiện được ngay” chưa đủ để kết luận FP.
4. Xác minh cảnh báo Java về null dereference, chia cho 0, SQL injection, tài nguyên và luồng dữ liệu.
5. Nhận diện nguyên nhân FP do xấp xỉ thừa, gộp luồng, mất tương quan và mô hình thư viện quá rộng.
6. Nhận diện nguyên nhân FN do thiếu phạm vi quét, thiếu call target, mô hình quá hẹp, giới hạn khám phá, suppression và rule không hỗ trợ.
7. Phân biệt lỗi không được phát hiện với lỗi ngoài phạm vi, cảnh báo trùng lặp, độ ưu tiên thấp và rủi ro được chấp nhận.
8. Thiết kế quy trình triage, regression test và cách báo cáo kết quả trong IDE, build và CI.

## 2. Định nghĩa dựa trên “sự thật” nào?

Một scanner chỉ có thể được đánh giá đúng/sai khi ta xác định rõ **thuộc tính**, **đơn vị đánh giá**, **phạm vi đầu vào** và **ngữ nghĩa chương trình**.

Ví dụ, với thuộc tính “phép chia nguyên cho 0 tại biểu thức `100 / divisor`”, một cảnh báo đúng cần có một đường thực thi khả thi tới biểu thức đó với `divisor == 0`. Nếu có một điều kiện bảo vệ khiến `divisor` chắc chắn khác 0 trên mọi đường đến biểu thức, cảnh báo chia cho 0 tại đây là sai.

Nhưng hãy cẩn thận với những điều kiện ngầm:

- Nếu caller có tiền điều kiện `divisor != 0` và mọi caller thực sự tuân thủ, cần ghi rõ phạm vi hợp đồng.
- Nếu có một caller vi phạm hợp đồng, việc loại đường lỗi nhờ tiền điều kiện chưa được kiểm chứng có thể che lỗi thật.
- Nếu rule là “chất lượng phong cách” thay vì “lỗi runtime”, sự thật được đánh giá theo **quy ước style/rule**, không theo khả năng ném exception.
- Nếu ứng dụng có nhiều cấu hình runtime, một bug có thể chỉ tồn tại trong một cấu hình nhất định; không thấy trong môi trường test không đủ để phủ định.

### 2.1. Đơn vị đánh giá: finding, vấn đề hay vị trí?

Giả sử một lỗi từ `UserRepository` gây ra ba warning ở ba call site. Ta có thể đếm:

1. **Ba finding**: mỗi thông báo của scanner là một kết quả.
2. **Một vấn đề gốc**: có một nguyên nhân sửa mã chung.
3. **Ba đường thực thi**: mỗi caller có thể dẫn tới sink theo điều kiện riêng.

Không được trộn các đơn vị này khi tính precision/recall. Muốn đo ở **mức vấn đề**, cần quy tắc **matching/deduplication** để nhiều finding cùng chỉ về một lỗi gốc. Muốn đo ở mức **rule-location**, mỗi cặp quy tắc–vị trí có thể được xét riêng.

### 2.2. Bốn trạng thái của một trường hợp đánh giá

| Sự thật của trường hợp | Scanner báo vấn đề | Scanner không báo |
| --- | --- | --- |
| **Có vấn đề thật** | **TP:** cảnh báo đúng | **FN:** lỗi bị bỏ sót |
| **Không có vấn đề** | **FP:** cảnh báo sai | **TN:** không báo đúng |

“Có vấn đề thật” phải được xác minh theo tiêu chí đã định; **không phải** đơn giản là “người review cảm thấy rủi ro cao”.

## 3. True positive: cảnh báo thực sự chỉ ra lỗi

Một finding được phân loại TP khi nó mô tả đúng một vi phạm trong **phạm vi đánh giá**. Với bug runtime, bằng chứng mạnh thường là:

- Có đường điều khiển khả thi từ entry point tới thao tác lỗi.
- Các giá trị/điều kiện cần thiết cho lỗi có thể đồng thời thỏa.
- Kiểu, heap, alias, lời gọi và ngoại lệ được mô hình phù hợp.
- Có nhân chứng đầu vào hoặc một chứng minh logic/contract xác lập khả năng lỗi.
- Nếu có thể, test chạy thật tái hiện đúng kết quả ở đúng vị trí.

**Không phải mọi TP đều cần test khai thác hoàn chỉnh.** Với một lỗi được chứng minh trực tiếp từ mã, invariant hoặc hợp đồng, lý luận có thể đủ mạnh. Nhưng việc có nhân chứng và test regression thường giúp người sửa mã xác nhận nhanh hơn.

### 3.1. Ví dụ Java: chia cho 0 có đường thật

~~~java
static int pricePerItem(int totalPrice, int itemCount) {
    return totalPrice / itemCount;
}
~~~

Nếu hợp đồng không loại `itemCount == 0`, lời gọi:

~~~java
pricePerItem(100, 0); // ArithmeticException: / by zero
~~~

là nhân chứng rõ ràng. Một rule `possible-division-by-zero` báo tại biểu thức chia có căn cứ. Không được chỉ nhìn **tên tham số** “itemCount” rồi tự giả định số lượng luôn dương.

Cách sửa theo một hợp đồng ví dụ:

~~~java
static int pricePerItemChecked(int totalPrice, int itemCount) {
    if (itemCount <= 0) {
        throw new IllegalArgumentException("itemCount must be positive");
    }
    return totalPrice / itemCount;
}
~~~

Bản sửa đổi này thay một lỗi không kiểm soát tại phép chia bằng xử lý tiền điều kiện rõ ràng. **Ném `IllegalArgumentException` có chủ đích** khi đầu vào sai khác với lỗi chia cho 0 không mong muốn; nhưng việc chọn chính sách nào vẫn do nghiệp vụ quyết định.

### 3.2. Ví dụ Java: null dereference có thể tái hiện

~~~java
static int displayNameLength(String displayName) {
    return displayName.length();
}
~~~

Nếu `displayName` không bị ràng buộc nonnull, truyền `null` dẫn tới `NullPointerException`. Finding nullness là TP đối với thuộc tính “không dereference null tại vị trí này”.

Bản sửa minh họa:

~~~java
static int displayNameLengthSafe(String displayName) {
    if (displayName == null) {
        return 0;
    }
    return displayName.length();
}
~~~

Việc trả 0 chỉ là **quy ước minh họa**. Một ứng dụng có thể chọn `Objects.requireNonNull`, trả `Optional` hoặc một kết quả lỗi khác tùy hợp đồng.

## 4. False positive: công cụ cảnh báo nhưng đường lỗi không thật

FP thường xuất hiện khi bộ phân tích dùng **xấp xỉ thừa** (*over-approximation*): nó cố giữ mọi hành vi thực nhưng chấp nhận thêm một số khả năng không thực thi được.

Với tập hành vi thật `B(P)` và tập mô hình `O(P)`:

~~~text
B(P) ⊆ O(P)
~~~

Nếu một trạng thái lỗi chỉ có trong `O(P)` mà không có trong `B(P)`, cảnh báo dựa vào trạng thái ấy có thể là FP.

### 4.1. Ví dụ Java: gộp hai biến làm mất tương quan

~~~java
static int safeDivision(boolean chooseLeft) {
    int x;
    int y;

    if (chooseLeft) {
        x = 1;
        y = 0;
    } else {
        x = 0;
        y = 1;
    }

    return 100 / (x + y);
}
~~~

Hai đường thật:

| `chooseLeft` | `x` | `y` | `x + y` |
| --- | ---: | ---: | ---: |
| `true` | 1 | 0 | 1 |
| `false` | 0 | 1 | 1 |

Mẫu số luôn bằng 1. Nhưng một phép phân tích sau điểm hợp giữ riêng:

~~~text
x ∈ {0,1}
y ∈ {0,1}
~~~

có thể tạo tổ hợp giả `(x=0, y=0)` và suy ra:

~~~text
x + y ∈ {0,1,2}
~~~

Nếu rule báo “mẫu số có thể bằng 0”, đó là FP với chương trình trên, do **mất quan hệ giữa x và y**, không phải do điều kiện chia có lỗi.

### 4.2. Cách xác minh FP trong ví dụ

1. Đọc cả hai nhánh của `if`.
2. Ghi tập các cặp thực: `{(1,0),(0,1)}`.
3. Tính `x + y = 1` trên từng cặp.
4. Chứng minh đường có `x==0 && y==0` bất khả thi.
5. Ghi lý do: **path-insensitive/non-relational join** tạo đường giả.
6. Nếu cần, thêm test hoặc sửa mô hình/rule; không cần thay logic đúng chỉ để “làm đẹp dashboard”.

**Không nên mặc định mọi analyzer đều báo sai ví dụ này.** Một analyzer path-sensitive hoặc có miền quan hệ có thể nhận ra tổng luôn bằng 1.

## 5. False negative: có lỗi thật nhưng không được báo

FN khó nhận biết hơn FP vì **không có finding để review**. Nó thường được phát hiện qua:

- Unit/integration test tái hiện lỗi nhưng scanner không cảnh báo.
- Production incident, bug report hoặc security review chỉ ra vấn đề.
- Đối chiếu với một phương pháp khác có nhân chứng đáng tin.
- Kiểm toán thủ công hoặc benchmark có ground truth.
- So sánh phạm vi scan với module, source set và artifact thực.

### 5.1. Ví dụ: một module chứa bug bị bỏ qua

Giả sử code trong module `worker` có:

~~~java
final class ReportWorker {
    void findOwner(
            java.sql.Statement statement,
            String untrustedOwner) throws java.sql.SQLException {

        String sql = "SELECT id FROM reports WHERE owner = '" +
                untrustedOwner + "'";

        try (java.sql.ResultSet rows = statement.executeQuery(sql)) {
            while (rows.next()) {
                // Đọc dữ liệu.
            }
        }
    }
}
~~~

Nếu `untrustedOwner` thực sự lấy từ message queue không tin cậy, việc ghép thẳng vào text SQL có thể là một đường SQL injection.

Một pipeline chỉ quét module `api` và xuất:

~~~text
Analyzed modules: api
Security warnings: 0
Scan status: completed
~~~

**không chứng minh `worker` an toàn**. Đối với một benchmark đặt mục tiêu **toàn bộ ứng dụng gồm worker**, lỗi ở worker không được báo là FN của **quy trình phát hiện tổng thể**. Đối với bản thân một scanner **chỉ được giao phạm vi `api`**, phải nói rõ **worker nằm ngoài scope**, thay vì gọi đây là FN của thuật toán đã chạy trong scope.

### 5.2. Sửa lỗi và sửa cả phạm vi

Một bản sửa cho sink SQL:

~~~java
void findOwnerSafely(
        java.sql.Connection connection,
        String untrustedOwner) throws java.sql.SQLException {

    final String sql = "SELECT id FROM reports WHERE owner = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {

        statement.setString(1, untrustedOwner);

        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Đọc dữ liệu.
            }
        }
    }
}
~~~

`PreparedStatement` tách giá trị khỏi cú pháp truy vấn. Tuy nhiên, việc sửa mã **không thay thế** nhiệm vụ đưa module `worker` vào phạm vi scan và mô hình hóa luồng queue → worker → repository.

### 5.3. Một FN do giới hạn vòng lặp

~~~java
static int readAt(int[] values, int target) {
    int index = 0;
    while (index < target) {
        index++;
    }
    return values[index];
}
~~~

Với `values.length = 3` và `target = 9`, có thể đi qua 9 lượt rồi đọc `values[9]`, ném `ArrayIndexOutOfBoundsException`.

Nếu symbolic executor chỉ mở tối đa **8 lượt** và không có invariant/summary, lỗi này có thể không được phát hiện. Đó là **giới hạn bao phủ**, không phải bằng chứng rằng chương trình an toàn.

Nếu công cụ báo rõ `analysis incomplete: loop bound reached`, phải **giữ trạng thái chưa xác minh**; không được diễn giải thành “0 lỗi”.

## 6. True negative: khi không cảnh báo là quyết định đúng

**True negative** là một trường hợp đã xác minh **không có lỗi thuộc loại đang xét**, và scanner cũng **không cảnh báo** trường hợp đó.

Ví dụ, với thuộc tính “mẫu số có bằng 0 tại phép chia này không?”:

~~~java
static int safelyDivide(int numerator) {
    int denominator = 5;
    return numerator / denominator;
}
~~~

Lệnh chia này không thể có mẫu số bằng 0 theo đoạn mã đã cho. Nếu bộ phân tích không báo `division-by-zero` tại lệnh đó, có thể coi đây là **một TN ở đơn vị rule-site này**, với giả định ta đã xác minh sự thật.

Nhưng **không** được tính mỗi dòng không bị cảnh báo của cả repository thành một TN. Nhiều dòng không chứa một thao tác liên quan đến rule; một số có thể nằm ngoài phạm vi scanner.

### 6.1. TN đòi danh sách các trường hợp đủ điều kiện

Để tính số TN trong benchmark, cần định nghĩa tập đơn vị như:

~~~text
Mỗi phép chia nguyên trong tập code được kiểm toán,
được đánh nhãn:
  có thể chia cho 0 / chắc chắn không chia cho 0
~~~

Khi ấy, mỗi phép chia là một trường hợp có ground truth. Một dòng khai báo import không phải một trường hợp chia cho 0. Điều này quan trọng vì việc đếm TN tùy tiện sẽ làm **accuracy** có vẻ rất cao mà không phản ánh chất lượng tìm bug.

## 7. Ma trận nhầm lẫn và công thức đo chất lượng

Khi có một tập đánh giá được gắn nhãn đáng tin và quy tắc matching finding rõ ràng, ta có:

| | Ground truth: có lỗi | Ground truth: không lỗi |
| --- | ---: | ---: |
| Scanner **báo lỗi** | TP | FP |
| Scanner **không báo lỗi** | FN | TN |

Các chỉ số:

~~~text
Precision = TP / (TP + FP)
Recall    = TP / (TP + FN)
FPR       = FP / (FP + TN)
Specificity = TN / (TN + FP)
Accuracy  = (TP + TN) / (TP + FP + FN + TN)
~~~

- **Precision**: trong số cảnh báo được tính là positive, tỷ lệ đúng là bao nhiêu?
- **Recall** (sensitivity): trong số lỗi thật của tập đánh giá, tỷ lệ được phát hiện là bao nhiêu?
- **False positive rate (FPR)**: trong số trường hợp không lỗi, tỷ lệ bị báo nhầm là bao nhiêu?
- **Specificity**: trong số trường hợp không lỗi, tỷ lệ được xác định đúng là âm tính bao nhiêu?
- **Accuracy**: tỷ lệ quyết định đúng trong toàn bộ đơn vị được gắn nhãn.

Nếu mẫu số bằng 0, chỉ số tương ứng **không xác định**; đừng tùy tiện đặt thành 100%.

### 7.1. Ví dụ số liệu minh họa

Giả sử một bộ dữ liệu thử nghiệm có **100 rule-sites** được kiểm toán độc lập, với:

~~~text
TP = 12
FP =  8
FN =  5
TN = 75
Total = 100
~~~

Ta tính:

| Chỉ số | Phép tính | Kết quả |
| --- | --- | ---: |
| Precision | `12 / (12 + 8)` | 60,0% |
| Recall | `12 / (12 + 5)` | khoảng 70,6% |
| FPR | `8 / (8 + 75)` | khoảng 9,6% |
| Specificity | `75 / (75 + 8)` | khoảng 90,4% |
| Accuracy | `(12 + 75) / 100` | 87,0% |

**Những số này chỉ là dữ liệu minh họa, không đại diện cho hiệu năng của bất kỳ công cụ nào.**

### 7.2. Vì sao chỉ báo accuracy có thể gây hiểu lầm?

Trong một codebase rất ít lỗi thật, một hệ thống luôn “không báo” có thể đạt accuracy cao nếu có rất nhiều TN, nhưng **recall bằng 0** khi vẫn còn lỗi thật.

Ngược lại, một bộ phân tích bảo thủ có recall cao nhưng phát nhiều FP có thể tạo gánh nặng triage. Vì vậy, cần chọn **chỉ số theo mục tiêu**: sàng lọc nhiều nguy cơ, giảm nhiễu cho developer hay chứng minh một thuộc tính an toàn.

### 7.3. Độ khó của việc xây ground truth

Tập đánh giá cần kiểm tra:

- Một lỗi ở nhiều dòng được đếm **một lần hay nhiều lần**?
- Scanner có báo tại sink, source hay dòng trung gian?
- Nhiều finding cùng một root cause có được gộp không?
- Những trường hợp không có finding đã được **kiểm toán** để biết có lỗi thật hay không?
- Chương trình được đánh giá ở commit, dependency, cấu hình và giả định nào?
- Một finding có trạng thái “chưa thể kết luận” được xử lý thế nào khi tính chỉ số?

Nếu chỉ review **những finding scanner đã tạo**, ta có thể ước lượng precision trên mẫu đã review, nhưng **không tính đáng tin recall/FN** nếu chưa có phương pháp tìm lỗi không được báo.

## 8. Severity, confidence và correctness là các trục khác nhau

Một cảnh báo có thể **đúng nhưng mức ưu tiên thấp**, hoặc **sai nhưng được rule gán severity cao**. Ba khái niệm sau không nên trộn:

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Correctness (TP/FP)** | Vấn đề mà finding mô tả có thật trong phạm vi không? |
| **Severity/impact** | Nếu vấn đề xảy ra, hậu quả có thể nghiêm trọng đến đâu? |
| **Confidence** | Với bằng chứng hiện có, công cụ/người review tin kết luận tới mức nào? |

Ví dụ một lỗi dereference null chỉ xảy ra với đầu vào hiếm vẫn có thể là **TP** nhưng mức ảnh hưởng nghiệp vụ khác lỗi SQL injection có thể khai thác từ xa. Một cảnh báo SQL injection có đường giả vẫn là **FP**, dù nhãn severity là “critical”.

### 8.1. “Không khai thác được” cần được phát biểu chính xác

Không có một payload khai thác thành công không chứng minh một rule security là FP. Có thể đường lỗi đòi role, dữ liệu database hoặc trạng thái hiếm.

Ngược lại, nếu có chứng cứ logic rằng điều kiện gây lỗi không bao giờ thỏa, việc rule gán severity cao không làm đường đó trở thành thật.

### 8.2. “Accepted risk” và “won't fix” không phải FP

Một tổ chức có thể quyết định **chấp nhận một rủi ro thật** vì chi phí sửa, compensating controls hoặc ưu tiên kinh doanh. Finding đó vẫn có thể là TP. Việc gắn trạng thái `accepted`, `won't fix` hoặc `deferred` là **quyết định xử lý**, không phải bằng chứng rule báo sai.

## 9. Tại sao static analysis sinh cảnh báo sai?

Những nguyên nhân phổ biến gồm:

### 9.1. Mất tính tương quan khi hợp nhánh

Đã thấy ở ví dụ `x+y`: mỗi biến có thể bằng 0 hoặc 1, nhưng **không thể đồng thời cùng bằng 0**. Analyzer path-insensitive hoặc non-relational có thể tạo tổ hợp giả.

### 9.2. Miền trừu tượng quá rộng

Giả sử giá trị thực `{-5, 5}` được trừu tượng hóa bằng interval `[-5, 5]`, trong đó có số 0. Rule chia cho 0 có thể báo vì **không chứng minh được mẫu số khác 0**, dù các giá trị thật đều khác 0.

### 9.3. Mô hình thư viện bảo thủ

~~~java
interface ExternalDirectory {
    String requireName(long id);
}

static int length(ExternalDirectory directory, long id) {
    return directory.requireName(id).length();
}
~~~

Nếu thiếu implementation và annotation, analyzer có thể dùng `MAYBE_NULL`. Nếu hợp đồng thực **bảo đảm nonnull** trong mọi trường hợp hợp lệ, cảnh báo NPE có thể là FP. Cần kiểm tra **contract theo version và tiền điều kiện**, không gắn `NONNULL` dựa chỉ vào tên `requireName`.

### 9.4. Call graph có đích khả dĩ nhưng không thực tế

Một lời gọi qua interface có thể có nhiều implementation trong classpath. Phân tích conservative chọn cả một implementation không thể nhận được ở call site cụ thể, tạo đường lỗi giả.

### 9.5. Rule quá đơn giản so với ngữ cảnh

Một rule dạng mẫu cú pháp có thể phát hiện chuỗi gần giống nguy cơ mà không biết các điều kiện runtime, framework auto-escaping hoặc chính sách ngữ cảnh. Cần đọc **định nghĩa rule** trước khi gọi finding là FP.

### 9.6. Thiếu thông tin của môi trường

Analyzer có thể không biết biến cấu hình đã được cố định, hoặc có một hợp đồng bên ngoài bảo đảm điều kiện. Chỉ xem FP sau khi có **bằng chứng hợp đồng thực sự được áp dụng**.

## 10. Tại sao lỗi thật bị bỏ sót?

Các nguyên nhân FN thường không nhìn thấy trong danh sách warning:

| Nguyên nhân | Dấu hiệu | Hướng khắc phục |
| --- | --- | --- |
| **Thiếu module/source set** | Scanner quét main của một module nhưng không quét worker/test | Kiểm kê và đối chiếu phạm vi thực |
| **Classpath thiếu** | Unresolved class, thiếu implementation | Sửa dependency context, kiểm tra log |
| **Dynamic dispatch/reflection** | Call graph không có callee thật | Framework model, cấu hình entry point |
| **Native/RPC/queue** | Data flow đứt tại biên ngoài JVM | Summary, source/sink model, integration test |
| **Thư viện bị mô hình quá hẹp** | Gán return `NONNULL` hoặc `CLEAN` không có bằng chứng | Review contract và external model |
| **Giới hạn solver/path/loop** | Timeout, truncated, bounded depth | Tăng ngân sách hoặc dùng invariant/summary |
| **Cạnh ngoại lệ bị bỏ qua** | Không phát hiện leak trên `throw`/`finally` | Dựng đúng CFG exception |
| **Ngữ nghĩa Java bị mô hình sai** | Bỏ qua overflow hoặc alias/heap | Dùng kiểu bit-vector và mô hình heap đúng |
| **Rule bị tắt** | Không có finding của loại đó | Kiểm tra rule profile và plugin |
| **Suppression/baseline/filter** | Warning không hiển thị dù từng được báo | So sánh raw results với dashboard |
| **Mã sinh hoặc artifact cũ** | Code production chưa được quét đúng phiên bản | Rebuild và kiểm tra target artifact |

**FN của quy trình tổng thể** có thể do **rule**, **mô hình**, **phạm vi**, **cấu hình** hoặc **khâu hiển thị kết quả**, không nhất thiết do thuật toán data-flow yếu.

### 10.1. Tràn số nguyên Java: một bẫy soundness

~~~java
static boolean overflow(int x) {
    return x > 0 && x + 1 < 0;
}
~~~

Với `x = Integer.MAX_VALUE`, phép `x + 1` tràn về `Integer.MIN_VALUE`, nên điều kiện là `true` theo ngữ nghĩa `int` Java. Một analyzer dùng **số nguyên toán học vô hạn** và kết luận không bao giờ có giá trị âm sau phép cộng sẽ bỏ mất đường thật.

Tùy rule, sai lầm mô hình này có thể tạo **FN** hoặc **FP**. Vì thế, không suy rằng “có solver” là bằng chứng mọi kết luận đã đúng ngữ nghĩa Java.

## 11. Tại sao “0 warning” không chứng minh “0 bug”?

Đối với một công cụ bảo đảm **xấp xỉ thừa sound** trên một thuộc tính và phạm vi đã xác định, không có hành vi lỗi trong tập xấp xỉ có thể hỗ trợ **chứng minh vắng lỗi** thuộc loại đó.

Nhưng một pipeline sản phẩm thường kết hợp:

- Rule style bằng mẫu cú pháp.
- Nullness hoặc taint analysis với giới hạn classpath/summary.
- Symbolic execution đặt bound thời gian/độ sâu.
- Scan chỉ một số module hoặc changed lines.
- Dashboard có suppression, baseline hoặc severity filter.

Vì vậy, câu kết luận phù hợp thường là:

> Trong phạm vi, cấu hình và những rule đã chạy hoàn tất, không phát hiện thêm finding được hiển thị.

Không nên tự chuyển nó thành:

> Toàn bộ ứng dụng không còn lỗi hoặc lỗ hổng.

### 11.1. Đừng nhầm “scan completed” với “bao phủ đầy đủ”

Một job có thể hoàn tất **theo nhiệm vụ được cấu hình** nhưng không quét một module quan trọng. Muốn kết luận mạnh, cần xác minh cả **độ đầy đủ phạm vi lẫn bảo đảm của rule**.

### 11.2. Đường chưa khám phá không phải đường đã chứng minh bất khả thi

Trong symbolic execution:

~~~text
UNSAT   : đường không khả thi theo ràng buộc được mô hình hóa
SAT     : công thức thỏa; cần xem mô hình thực thi phù hợp không
UNKNOWN : solver chưa quyết định được
TRUNCATED : đường chưa được khám phá vì giới hạn
~~~

`UNKNOWN` và `TRUNCATED` **không phải** `UNSAT`. Bỏ qua chúng rồi báo “đã kiểm tra không có lỗi” có thể gây FN.

## 12. Cách xác minh một cảnh báo từ data-flow trace

Giả sử cảnh báo:

~~~text
Rule: possible-sql-injection
Source: HttpController.requestParameter
Flow: controller -> service -> repository
Transformation: trim()
Sink: Statement.executeQuery(sql)
Severity: High
Feasibility: potential path
~~~

Quy trình review gồm:

1. **Source:** dữ liệu từ HTTP thực sự có thể bị người dùng điều khiển không?
2. **Call chain:** mỗi caller có chuyển đúng đối số tới đúng parameter không?
3. **Assignment/return:** có phép gán lại bằng hằng hoặc source khác trước sink không?
4. **Transformation:** `trim()` chỉ đổi khoảng trắng; không phải sanitizer SQL.
5. **Guard:** điều kiện rẽ nhánh có chặn đường tới sink không?
6. **Sink:** dữ liệu có bị ghép vào câu SQL hay được truyền làm giá trị tham số?
7. **Witness:** có thể tái hiện bằng test vô hại trong môi trường cô lập không?
8. **Model:** thư viện, annotation và classpath có làm trace bị thiếu hoặc thêm đường giả không?

### 12.1. Ví dụ taint đúng

~~~java
static void find(
        java.sql.Statement statement,
        String requestValue) throws java.sql.SQLException {

    String normalized = requestValue.trim();
    String sql = "SELECT id FROM users WHERE name = '" + normalized + "'";
    statement.executeQuery(sql);
}
~~~

Với tham số có thể không tin cậy và khác null, việc `trim()` không ngăn dữ liệu làm thay đổi cú pháp SQL. Cảnh báo về nối chuỗi SQL có căn cứ trong hợp đồng ấy.

Cách sửa nên dùng `PreparedStatement` truyền giá trị như dữ liệu, không tự thêm vài phép `replace()` rồi gọi là đã “sanitized”.

### 12.2. Ví dụ taint cảnh báo dư nếu không xét thứ tự gán

~~~java
static void fixedQuery(
        java.sql.Statement statement,
        String requestValue) throws java.sql.SQLException {

    String sql = requestValue;
    sql = "SELECT id FROM public_items";
    statement.executeQuery(sql);
}
~~~

Tại sink, `sql` là hằng đã được gán lại. Nếu scanner vẫn báo dữ liệu từ `requestValue` có thể đến sink **theo đúng đoạn mã này**, đó có thể là FP do **flow-insensitive analysis** hoặc một rule không theo dõi phép ghi đè.

Tuy nhiên, muốn phân loại FP phải xác minh không có đường khác hoặc tác dụng phụ làm câu SQL đổi trước call site. **Đừng đánh dấu cả rule SQL injection là FP chỉ dựa trên một trường hợp.**

## 13. Một cảnh báo có thể thuộc nhiều cách xử lý nhưng chỉ một loại sự thật

Khi triage, nên giữ hai trục độc lập:

| Trục 1: Kết luận sự thật | Trục 2: Hành động |
| --- | --- |
| Confirmed TP | Fix now / planned fix / accepted risk |
| Confirmed FP | Improve model / suppress with rationale |
| Not yet verified | Investigate / gather evidence |
| Out of scope of the rule | Route to another checker / document coverage |
| Duplicate of an existing finding | Link to canonical issue; không coi là FP logic |
| Previously fixed or stale finding | Re-run on current artifact; xác minh phiên bản |

### 13.1. Duplicate không nhất thiết là false positive

Một lỗi gốc có thể dẫn tới nhiều finding hợp lệ. Nếu được xác minh là cùng một root cause, người review có thể **gộp xử lý** hoặc đánh dấu trùng để giảm tải, nhưng không nên gọi những warning phụ là FP trong đánh giá kỹ thuật của từng đường đi.

### 13.2. Vấn đề ngoài phạm vi rule

Một scanner chỉ có rule nullness không có trách nhiệm phát hiện toàn bộ lỗi phân quyền hoặc lỗi nghiệp vụ. Nếu benchmark được định nghĩa **chỉ cho thuộc tính nullness**, một lỗi phân quyền không được báo **không phải FN của rule nullness**. Nếu mục tiêu sản phẩm là phát hiện lỗi phân quyền, cần một checker và phạm vi đánh giá khác.

### 13.3. Không thể xác minh chưa phải FP

Một SDK không có implementation và tài liệu không rõ return có thể null hay không. Analyzer báo `MAYBE_NULL` trước `name.length()`. Trạng thái phù hợp là **needs investigation**, không phải tự chọn FP hoặc TP.

## 14. Quy trình triage chi tiết cho Java IDE, build và CI

### Bước 1 — Ghi nhận đúng kết quả

Lưu rule ID, message, severity, source range, module, method, commit và đường data-flow liên quan. Xem warning là **một giả thuyết cần đánh giá**, trừ khi công cụ cung cấp chứng minh mạnh hơn.

### Bước 2 — Xác định phạm vi và thuộc tính

Rule nói “có thể null”, “có nguồn taint tới sink”, “resource leak” hay “style violation”? Scan ở `main`, `test` hay cả hai? Có bỏ source set hoặc dependency nào không?

### Bước 3 — Đọc toàn bộ đường đi

Với trace liên phương thức, lần **source → assignment → call argument → callee parameter → return/heap → sink**. Với resource, lần **acquire → use → close/exit**. Không chỉ xem dòng được highlight.

### Bước 4 — Kiểm tra tính khả thi

Ghi điều kiện nhánh, vòng lặp, exceptional exit, alias và path condition. Hỏi những điều kiện có thể đồng thời đúng không. Nếu có witness, kiểm tra nó phù hợp tiền điều kiện và ngữ nghĩa Java.

### Bước 5 — Kiểm tra mô hình bên ngoài

Nếu cảnh báo đi qua library, reflection, proxy hoặc native code, kiểm tra source/bytecode, annotation, method summary và phiên bản artifact. Một nhãn `CLEAN` hoặc `NONNULL` từ model chưa được xác minh có thể gây FN.

### Bước 6 — Phân loại có bằng chứng

- **Confirmed TP:** ghi đường dẫn hoặc điều kiện khiến lỗi thật.
- **Confirmed FP:** ghi lý do đường cảnh báo không khả thi hoặc thuộc tính không vi phạm.
- **Needs investigation:** ghi thiếu chứng cứ gì và ai sẽ xác minh.
- **Out of scope:** ghi ranh giới rule và phương án kiểm tra bổ sung.

### Bước 7 — Sửa nguyên nhân hoặc mô hình

Với TP, sửa code/hợp đồng phù hợp. Với FP, ưu tiên cải thiện summary, rule hoặc điều kiện lọc có căn cứ trước khi suppression. Tránh tắt rule trên toàn dự án chỉ vì một finding dư.

### Bước 8 — Thêm regression test

Viết test cho đường lỗi thật và trường hợp biên. Với FP, có thể xây mẫu test phân tích để xác nhận scanner không phát lại sau khi model được cải thiện. Đối với security, test nên chạy trong môi trường cô lập và không gây tác động không mong muốn.

### Bước 9 — Chạy lại trong đúng điều kiện

Dùng cùng module, source set, JDK, classpath, rule profile và artifact tương ứng commit. Xem finding biến mất vì **mã được sửa hoặc đường được chứng minh an toàn**, không phải vì scanner bị skip.

### Bước 10 — Lưu quyết định

Ghi rõ người review, bằng chứng, cách xử lý, commit, test, giới hạn chưa được giải quyết. Với suppression, dùng phạm vi nhỏ và ghi lý do có thể kiểm tra lại.

## 15. Quy trình phân loại dạng sơ đồ

~~~mermaid
flowchart TD
    A["Finding trong IDE/CI"] --> B["Xác minh đúng commit, module, rule"]
    B --> C["Đọc source, flow, sink và path conditions"]
    C --> D{"Có bằng chứng lỗi thật?"}
    D -->|Có| TP["Confirmed TP: sửa và test"]
    D -->|Chưa| E{"Có chứng minh đường lỗi không khả thi?"}
    E -->|Có| FP["Confirmed FP: sửa model/rule hoặc suppress có lý do"]
    E -->|Chưa| U["Needs investigation: bổ sung code, contract, witness"]
    TP --> V["Quét lại đúng phạm vi"]
    FP --> V
    U --> W["Không tự coi là đã xử lý xong"]
    V --> Z["Ghi nhận và theo dõi kết quả"]
~~~

Sơ đồ là **quy trình review**, không phải thuật toán mà mọi scanner phải thực thi. Một cảnh báo có thể được xác nhận bằng lập luận hình thức, test thực tế hoặc hợp đồng đã kiểm chứng; không phải lúc nào cũng cần thử payload.

## 16. Hướng dẫn suppression an toàn

Suppression có thể hợp lý khi:

- Đường cảnh báo được chứng minh không khả thi trong phạm vi đã xác định.
- Rule có giới hạn đã biết và finding thực sự không áp dụng.
- Có một ngoại lệ chính sách được duyệt với rủi ro được ghi nhận.

Nhưng suppression **không sửa bug** và có thể che finding mới nếu đặt quá rộng.

### 16.1. Mẫu ghi chú suppression

~~~text
Finding ID: <stable-id>
Rule: possible-null-dereference
Location: OrderService.fetch(...)
Decision: false positive
Evidence: guard returns on null path before dereference;
          analyzer loses branch refinement at merge
Scope: exactly one method/location
Reviewed by: <reviewer>
Review date: <date>
Revisit trigger: model/rule upgrade or method changed
~~~

Đây là **mẫu mô tả**, không phải cú pháp suppression của SpotBugs, SonarJava, Semgrep, CodeQL hay Checkstyle. Mỗi công cụ có cơ chế suppress và mức ưu tiên riêng.

### 16.2. Những việc không nên làm

- Tắt nguyên bộ security rules vì vài cảnh báo khó xử lý.
- Gắn `@SuppressWarnings` không được compiler/scanner hiểu rồi tưởng đã giải quyết.
- Sửa logic an toàn thành code khó hiểu chỉ để scanner im lặng.
- Đánh dấu mọi warning không tái hiện ngay là FP.
- Dùng baseline để che một lỗi thật mà không ghi nhận rủi ro.
- Đổi một hàm thành tên `sanitize` hoặc `validate` rồi coi nó là barrier hợp lệ.

## 17. Dùng kết quả phân tích để cải thiện rule và mô hình

Khi nhiều FP hoặc FN có cùng nguyên nhân, cải thiện một **mô hình gốc** có thể tốt hơn sửa từng báo cáo.

### 17.1. Với nhiều FP

Các bước khả thi:

1. Phân nhóm finding theo rule và root cause.
2. Xem cùng một kiểu mất tương quan do join, alias hay context sensitivity.
3. Kiểm tra contract của thư viện có thể giúp thu hẹp trạng thái mà **không bỏ hành vi thật**.
4. Thêm test phân tích dương/âm cho rule hoặc external model.
5. Đo sự thay đổi precision trên tập đánh giá đã cố định.

### 17.2. Với nhiều FN

Các bước khả thi:

1. Kiểm tra module/source set/bytecode nào chưa được quét.
2. Kiểm tra những class unresolved, native/reflective calls và framework entry points.
3. Kiểm tra source-to-sink propagation bị đứt qua method summary.
4. Xem job timeout, giới hạn loop/path, scanner failures và suppressions.
5. Bổ sung test có lỗi thật để xác nhận rule phát hiện.
6. Đo sự thay đổi recall trên tập benchmark độc lập.

### 17.3. Đánh đổi giữa precision và recall

Một rule trở nên **im lặng hơn** chưa chắc tốt hơn: nó có thể giảm FP bằng cách **bỏ qua nhiều đường lỗi thật**, làm recall giảm.

Ngược lại, một rule bảo thủ hơn có thể bắt nhiều lỗi thật nhưng sinh thêm cảnh báo dư. Trong CI, lựa chọn nên dựa vào **mục tiêu và chi phí xử lý**, không chỉ số finding giảm.

## 18. Đánh giá kết quả theo chương trình, rule và phiên bản

Một nhóm kỹ thuật muốn so sánh hai cấu hình scanner nên cố định:

- **Cùng commit** và tập artifact được build.
- **Cùng bộ case ground truth** và quy tắc xác định TP/FP/FN/TN.
- **Cùng phạm vi module/source set**.
- **Cùng dependency/JDK/toolchain** hoặc ghi rõ sự thay đổi.
- **Cùng rule categories**; nếu thêm/bớt rule, không thể so raw counts trực tiếp.
- **Cùng cách xử lý duplicate**, baseline và severity filter.
- **Cùng mức ngân sách** hoặc ghi rõ nếu một cấu hình chạy lâu hơn.
- **Cùng nguồn đầu vào** cho rule security, ví dụ controller/queue sources.

### 18.1. Đánh giá finding-level khác issue-level

Nếu một lỗ hổng gốc sinh 10 warning giống nhau, precision ở mức finding và precision ở mức issue có thể khác đáng kể.

Một phương pháp đo minh bạch nên báo:

~~~text
Unit of evaluation: issue-level / rule-site-level / finding-level
Ground-truth construction: independently audited cases
Matching policy: how findings map to truth cases
TP / FP / FN / TN: counts under that policy
Unknown / excluded cases: listed separately
Scope and config: committed and reproducible
~~~

Không đưa những case **chưa xác minh** vào TP/FP bằng phỏng đoán; có thể tạm để ngoài phép tính và báo số trường hợp chưa thể kết luận.

### 18.2. Hành vi công cụ không phản ánh mọi loại bug

Static analysis cho nullness có thể có độ chính xác cao ở một bộ ca nullness nhưng không nói gì về business logic hoặc authorization.

Không nên xếp hạng công cụ bằng **một chỉ số precision chung** khi chúng kiểm tra các tập thuộc tính, ngôn ngữ, framework và phạm vi khác nhau.

## 19. Tình huống thực hành: ba cảnh báo cùng xuất hiện

Giả sử một reviewer nhận ba finding:

| Finding | Mô tả | Bằng chứng ban đầu |
| --- | --- | --- |
| A | Chia cho 0 tại `100/(x+y)` | Hai nhánh chỉ tạo cặp `(1,0)` và `(0,1)` |
| B | Null dereference tại `lookup(id).length()` | API có thể trả null khi không tìm thấy |
| C | Không có SQL injection finding trong worker | Pipeline chỉ quét module api |

Phân loại:

- **A:** Có thể xác nhận **FP** nếu các nhánh đúng như mô tả và không có đường nào khác tới phép chia, vì `x+y` luôn bằng 1.
- **B:** **TP** nếu hợp đồng/implementation xác nhận `lookup` có thể trả null tại call site hợp lệ và không có guard.
- **C:** Không phải finding để gán TP/FP. Đây là **lỗ hổng phạm vi**; nếu code worker thật có SQL injection và benchmark đánh giá toàn ứng dụng, đó là một **FN của pipeline**. Cần bổ sung worker rồi phân tích lại.

Điểm quan trọng là biết **khi nào cần chứng minh**, **khi nào cần thừa nhận chưa đủ thông tin**, và **khi nào vấn đề nằm ở cấu hình scan** chứ không ở mã nguồn.

## 20. Bài tập tự kiểm tra

### Bài A — Xếp loại từ ground truth

Một tập rule-sites được kiểm toán có 7 lỗi thật. Scanner báo đúng 5 lỗi, bỏ sót 2 và báo nhầm 3 vị trí an toàn.

**Câu hỏi:** TP, FP, FN lần lượt là bao nhiêu? Có tính được TN không?

**Đáp án:** TP = 5, FP = 3, FN = 2. **Chưa tính được TN** nếu chưa biết có bao nhiêu rule-sites an toàn được kiểm toán và scanner không báo.

### Bài B — Tính precision và recall

Với TP = 12, FP = 8, FN = 5:

**Câu hỏi:** Precision và recall là bao nhiêu?

**Đáp án:** Precision = `12/(12+8)=60%`; recall = `12/(12+5)≈70,6%`. Không cần TN để tính hai chỉ số này.

### Bài C — Nhận diện FP do mất tương quan

~~~java
static int compute(boolean flag) {
    int x = flag ? 2 : 0;
    int y = flag ? 0 : 2;
    return 20 / (x + y);
}
~~~

**Câu hỏi:** Một finding chia cho 0 dựa trên tổ hợp `x=0, y=0` có đúng không?

**Đáp án:** Không theo đoạn mã này. Cả hai đường thật đều có `x+y=2`; tổ hợp `(0,0)` không khả thi. Đó là ví dụ FP từ mô hình gộp giá trị hai biến một cách độc lập.

### Bài D — Lỗi thật nhưng không xuất hiện trong báo cáo

~~~java
static int valueAt(int[] data, int index) {
    return data[index];
}
~~~

Bộ test có ca `data = new int[]{1}`, `index = 3`, gây `ArrayIndexOutOfBoundsException`. Scanner chỉ chạy rule style và không có rule kiểm tra array bounds.

**Câu hỏi:** Đây có phải FP không? Khi đo chất lượng rule nào thì được gọi FN?

**Đáp án:** Không phải FP vì **không có finding sai**. Nếu mục tiêu benchmark/pipeline bao gồm phát hiện lỗi truy cập ngoài biên, đây là **FN của quy trình tổng thể**. Không nên gọi nó là FN của rule style vốn không có trách nhiệm phát hiện array bounds.

### Bài E — Warning không tái hiện được ngay

Một cảnh báo NPE xuất hiện ở lời gọi SDK, nhưng developer test 10 đầu vào đều không thấy null.

**Câu hỏi:** Đã chứng minh FP chưa?

**Đáp án:** Chưa. Cần xem hợp đồng, các trường hợp biên, trạng thái backend, overload, classpath và đường đi. Không tái hiện trên 10 đầu vào là bằng chứng thực nghiệm hạn chế, **không chứng minh mọi đầu vào đều khác null**.

### Bài F — TP nhưng được chấp nhận rủi ro

Một lỗi resource leak thật được xác nhận, nhưng đội dự án quyết định trì hoãn vì mức ảnh hưởng thấp.

**Câu hỏi:** Có nên đổi finding thành FP không?

**Đáp án:** Không. Vẫn là **TP** về mặt sự thật. Trạng thái xử lý có thể là `accepted risk` hoặc `deferred`, có lý do, owner và thời hạn review.

### Bài G — Solver timeout

Symbolic executor không tìm thấy lỗi trong 10.000 trạng thái, nhưng 4 đường bị `UNKNOWN` và một vòng lặp bị `TRUNCATED`.

**Câu hỏi:** Có được kết luận mọi đường đều an toàn không?

**Đáp án:** Không. Những phần chưa phân tích không phải đường đã chứng minh bất khả thi. Báo kết quả **partial/incomplete**, nêu ngân sách, xem xét invariant hoặc tăng khả năng bao phủ.

### Bài H — Suppression và FN

Một rule SQL injection có thể tìm đường từ request đến sink, nhưng `@SuppressWarnings`/baseline làm warning không hiện trong dashboard.

**Câu hỏi:** Có thể nói scanner không phát hiện lỗi không?

**Đáp án:** Cần phân biệt **engine đã tạo finding** với **pipeline/UI đã ẩn finding**. Với báo cáo hiển thị cho developer, lỗi có thể trở thành một **FN vận hành** của quy trình; với phép đo engine raw, finding vẫn có thể là TP. Phải định nghĩa đơn vị và tầng đánh giá.

### Bài I — Chọn chỉ số phù hợp

Một hệ thống “luôn không cảnh báo” đạt accuracy 99% trên bộ dữ liệu cực ít lỗi, nhưng bỏ sót tất cả lỗi thật.

**Câu hỏi:** Vì sao vẫn không phù hợp với nhiệm vụ tìm bug?

**Đáp án:** Vì recall bằng 0 dù accuracy cao do nhiều TN. Trong nhiệm vụ tìm lỗi, cần quan tâm recall/precision và chi phí triage; accuracy đơn lẻ có thể đánh lừa khi dữ liệu mất cân bằng.

### Bài J — Viết một quyết định triage

Một finding chỉ ra data-flow từ HTTP `name` qua `trim()` tới SQL nối chuỗi ở `Statement.executeQuery`. Không có guard ngăn dòng dữ liệu, nhưng bạn chưa kiểm tra model framework đánh dấu source.

**Yêu cầu:** Viết ba mục `evidence`, `unknowns` và `next action`.

**Gợi ý đáp án:**

~~~text
Evidence:
  source-to-sink path includes trim() and raw SQL concatenation;
  trim() is not a SQL sanitizer.

Unknowns:
  whether HTTP source model and selected call target match runtime;
  whether endpoint is reachable for untrusted callers.

Next action:
  validate framework model and call chain;
  replace dynamic SQL value with PreparedStatement parameter;
  add regression test and rerun same rule/scope.
~~~

Không khẳng định một lần khai thác đã xảy ra khi mới có **đường nguy cơ theo mô hình**.

## 21. Checklist review nhanh

1. **Rule và đơn vị đánh giá:** đang xác nhận bug runtime, security path hay style violation?
2. **Finding là thật hay chỉ khả dĩ?** Có witness/contract/invariant nào hỗ trợ?
3. **Đường đi đầy đủ?** Source, dữ liệu qua param/return/field, call graph và sink đã được kiểm tra chưa?
4. **Điều kiện có khả thi?** Có guard, early return, exception hoặc tương quan bị mất?
5. **Ngữ nghĩa Java đúng?** Overflow, nullness, alias, heap và đa luồng có được xét phù hợp?
6. **Mô hình thư viện đáng tin?** Có đúng version, classpath, annotation và điều kiện áp dụng?
7. **Scan đủ scope?** Module, source set, compiled classes, generated code và entry point nào bị thiếu?
8. **Cấu hình báo cáo có che finding?** Rule disabled, suppression, baseline, severity filter, timeout?
9. **Kết luận triage chính xác?** TP, FP, needs investigation, out-of-scope, duplicate hay accepted risk?
10. **Sau khi xử lý có test và scan lại?** Không chỉ giảm con số dashboard mà phải giữ khả năng phát hiện lỗi thật.

## 22. Ghi nhớ

- **TP:** finding mô tả đúng một lỗi/vi phạm thật trong phạm vi đã xác định; có bằng chứng điều kiện khả thi hoặc nhân chứng.
- **FP:** công cụ báo nguy cơ nhưng không có vi phạm tương ứng; thường do xấp xỉ thừa, mất tương quan hoặc mô hình quá rộng.
- **FN:** có lỗi thật nhưng không được phát hiện hoặc hiển thị trong phạm vi đánh giá; có thể do rule, model, thiếu code, timeout hoặc suppression.
- **TN:** không cảnh báo đúng cho một trường hợp đã được xác minh không lỗi; không được đếm mọi dòng không báo thành TN.
- **Precision = TP/(TP+FP); recall = TP/(TP+FN)**. Chỉ tính khi có ground truth, đơn vị/matching rõ ràng; số warning ít không đồng nghĩa chất lượng cao.
- **Severity, confidence, duplicate, accepted risk và trạng thái chưa xác minh khác với TP/FP/FN**. Một bug thật được chấp nhận rủi ro vẫn là TP.
- **0 warning không chứng minh 0 bug** khi phạm vi, rule hoặc mô hình còn giới hạn. Chỉ một phép phân tích sound và hoàn tất cho thuộc tính đã định mới hỗ trợ bảo đảm phù hợp.
- Trong **IDE, build và CI**, hãy kiểm tra đúng source/bytecode, classpath, rule profile, phạm vi, kết quả raw và tình trạng job; lưu quyết định triage có bằng chứng và regression test.
