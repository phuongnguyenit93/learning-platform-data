# Đọc và diễn giải đúng phạm vi bảo đảm mà công cụ công bố

> **Bối cảnh:** Bài thuộc chương **Bảo đảm và giới hạn** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun tìm hiểu nguyên lý phân tích tĩnh mã nguồn và bytecode Java qua CFG, luồng dữ liệu, diễn giải trừu tượng và phát hiện lỗi/nguy cơ bảo mật; đồng thời rèn kỹ năng đọc cảnh báo, xác minh false positive và đưa công cụ vào IDE, build, CI. Bài này tập trung vào **đọc đúng những gì tài liệu của công cụ thực sự cam kết**, thay vì diễn giải quá rộng từ những từ như *sound*, *complete*, *zero false positives*, *supported* hoặc *scan passed*.

**Câu hỏi xuyên suốt:** Nếu một báo cáo phân tích tĩnh ghi “không có cảnh báo”, ta được phép kết luận điều gì — và **không** được phép kết luận điều gì?

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân tách tuyên bố bảo đảm thành **thuộc tính được kiểm tra**, **phạm vi mã**, **ngữ nghĩa chương trình**, **giả định đầu vào**, **mô hình thư viện/môi trường** và **điều kiện vận hành**.
2. Phân biệt những cách dùng thuật ngữ **soundness**, **completeness**, **precision**, **coverage**, **false positive** và **false negative**; không tự suy ra cam kết từ tên thuật toán.
3. Hiểu mối quan hệ giữa **tập hành vi thực**, **xấp xỉ bảo thủ**, **cảnh báo có thể xảy ra**, **bằng chứng lỗi** và **chứng minh an toàn**.
4. Nhận ra khi kết luận không còn áp dụng do **reflection, native code, dynamic dispatch, dependencies, concurrency, Java overflow, ngoại lệ, cấu hình hoặc timeout**.
5. Đọc thông báo của IDE/build/CI mà không đánh đồng **build pass**, **quality gate pass**, **không có issue mới** và **đã chứng minh chương trình an toàn**.
6. Viết lại các lời khẳng định thiếu điều kiện thành nhận định chính xác, có thể kiểm chứng.
7. Đề xuất checklist kiểm tra tài liệu và kết quả công cụ trước khi dùng làm căn cứ release.

## 2. “Bảo đảm” không phải một câu chung chung

Một tài liệu có thể viết:

> “This analysis is sound for the supported subset of the language.”

Câu này **không** có nghĩa mọi thứ mà công cụ chạy qua đều được chứng minh đúng. Trước hết phải làm rõ:

- **Phân tích nào?** Kiểm tra dereference `null`, tràn số, luồng taint, truy cập mảng hay vòng đời tài nguyên?
- **Ngôn ngữ con nào?** Java source, bytecode, một phiên bản JDK, các opcode hoặc cấu trúc được hỗ trợ?
- **Trong mô hình nào?** Single-threaded, thế giới đóng (*closed world*), thư viện có summary, không reflection hoặc không native call?
- **Kết quả nào?** Một cảnh báo, việc không cảnh báo, một model đầu vào lỗi, hay một chứng nhận đã chứng minh thuộc tính?
- **Khi nào bảo đảm còn hiệu lực?** Phân tích hoàn tất hay hết ngân sách thời gian, có unresolved call, module được bỏ qua, suppression hoặc lỗi công cụ?

Một cách đọc chính xác là tạo **hồ sơ phạm vi bảo đảm** trước khi rút ra kết luận.

### 2.1. Sáu thành phần của một tuyên bố có ý nghĩa

| Thành phần | Câu hỏi phải trả lời | Ví dụ về giá trị cần ghi |
| --- | --- | --- |
| **Thuộc tính (property)** | Loại lỗi/bất biến nào? | Không có phép chia nguyên cho 0 tại một tập vị trí |
| **Đối tượng phân tích (scope)** | Tệp, class, method, module và dependency nào? | Bytecode trong module A và dependencies đã resolve |
| **Ngữ nghĩa (semantics)** | Hành vi Java nào được mô hình hóa? | `int` 32 bit, short-circuit, ngoại lệ, heap |
| **Giả định (assumptions)** | Điều kiện đầu vào/môi trường nào được coi là đúng? | Hàm bên ngoài tuân theo summary đã khai báo |
| **Thuật toán/kết quả (guarantee)** | Cảnh báo hoặc không cảnh báo có nghĩa logic gì? | Không có cảnh báo ⇒ không có trạng thái lỗi trong mô hình |
| **Giới hạn vận hành (operational limits)** | Khi thiếu dữ liệu hoặc hết ngân sách thì sao? | Trả `unknown`, bỏ rule, hoặc báo incomplete |

Nếu thiếu một trong sáu nhóm thông tin này, câu “công cụ bảo đảm không có lỗi” thường **quá rộng**.

### 2.2. Bảo đảm của từng rule khác bảo đảm của toàn công cụ

Một sản phẩm phân tích mã có thể cùng lúc chạy:

- Quy tắc kiểm tra cấu trúc/cú pháp;
- Phát hiện mẫu lỗi trên bytecode;
- Phân tích nullability theo luồng;
- Phân tích liên phương thức và đường đi;
- Phân tích taint từ nguồn tới sink;
- Các heuristic đưa ra cảnh báo xác suất hoặc mức độ tin cậy.

Không có lý do để giả định **tất cả rule có cùng mức soundness hoặc completeness**. Một tuyên bố bảo đảm chỉ dành cho một nhóm rule không tự động áp dụng sang nhóm khác.

**Nguyên tắc:** Ghi rõ **tên rule, phiên bản rule, phạm vi hỗ trợ và ý nghĩa của kết quả**; tên thương mại của công cụ không đủ.

## 3. Từ hành vi thực đến trạng thái trừu tượng

Một lần chạy cụ thể của Java có một đầu vào và một chuỗi trạng thái. Phân tích tĩnh cố gắng suy luận về **nhiều hoặc tất cả** đường thực thi thuộc phạm vi đã chọn mà không chạy với mọi đầu vào.

Tại vị trí `p`, đặt:

- `Reach(p)`: tập trạng thái thực **có thể tới được** tại `p` dưới ngữ nghĩa và giả định đã xác định.
- `A(p)`: trạng thái trừu tượng mà công cụ tính được.
- `γ(A(p))`: tập những trạng thái cụ thể mà `A(p)` biểu diễn.
- `Bad(p)`: tập trạng thái vi phạm thuộc tính an toàn ở `p`.

Với một phân tích **bao phủ bảo thủ** (*sound over-approximation*), ta muốn:

\[
Reach(p) \subseteq \gamma(A(p))
\]

Đây là một bảo đảm về **hướng xấp xỉ**: mọi trạng thái thực được biểu diễn, nhưng mô hình có thể chứa thêm những trạng thái không khả thi.

### 3.1. Khi không có trạng thái lỗi trong xấp xỉ

Nếu:

\[
\gamma(A(p)) \cap Bad(p) = \varnothing
\]

thì vì `Reach(p)` là tập con của `γ(A(p))`:

\[
Reach(p) \cap Bad(p) = \varnothing
\]

Ta có cơ sở để kết luận **thuộc tính an toàn được giữ tại `p` trong mô hình và giả định đang xét**.

Đây là trường hợp “không phát hiện khả năng lỗi” có thể trở thành **bằng chứng an toàn có điều kiện**, nếu đúng là công cụ cung cấp một over-approximation sound, chạy hoàn tất và xử lý trường hợp không xác định đúng cách.

### 3.2. Khi xấp xỉ chứa trạng thái lỗi

Nếu:

\[
\gamma(A(p)) \cap Bad(p) \ne \varnothing
\]

ta chỉ biết phân tích **chưa loại trừ** lỗi. Giao này có thể gồm các trạng thái **không thể tới được thực tế**. Vì thế, một cảnh báo *possible error* chưa phải bằng chứng chương trình chắc chắn có đường lỗi.

Cần **truy vết điều kiện đường đi**, phân tích chính xác hơn hoặc một đầu vào tái hiện hợp lệ.

### 3.3. Sơ đồ cách suy luận

```mermaid
flowchart TD
    A["Bộ phân tích tạo trạng thái trừu tượng A(p)"] --> B{"Mô hình bao phủ mọi trạng thái thực theo giả định?"}
    B -->|"Chưa rõ / không"| C["Không được suy luận bảo đảm an toàn tuyệt đối"]
    B -->|"Có"| D{"gamma(A(p)) giao Bad(p)?"}
    D -->|"Không"| E["Có thể chứng minh an toàn cho thuộc tính và phạm vi xét"]
    D -->|"Có"| F["Chỉ biết chưa loại trừ lỗi"]
    F --> G{"Có witness khả thi theo ngữ nghĩa Java?"}
    G -->|"Có"| H["Lỗi có bằng chứng tái hiện"]
    G -->|"Không / chưa rõ"| I["False positive hoặc chưa đủ thông tin"]
```

**Cẩn thận:** “False positive” là kết luận chỉ nên đưa ra khi có cơ sở **loại bỏ tính khả thi** của tình huống lỗi. Nếu chưa tìm thấy witness, trạng thái phù hợp là **chưa xác minh**, không phải false positive.

## 4. Soundness: phải hỏi “sound theo nghĩa nào?”

Trong nghiên cứu và tài liệu công cụ, từ *soundness* có thể được dùng theo nhiều mục tiêu khác nhau. Không thể đọc một từ này rồi đoán ngay ý nghĩa logic.

### 4.1. Soundness của phân tích bao phủ

Trong cách diễn giải trừu tượng, *sound* thường nghĩa: **không bỏ sót những hành vi cụ thể trong mô hình đã định nghĩa** khi tạo xấp xỉ.

```text
Hành vi thực  ⊆  Hành vi được mô hình trừu tượng cho phép
```

Hệ quả điển hình:

- Một trạng thái nguy hiểm thật phải nằm trong phần xấp xỉ ở vị trí tương ứng.
- Nếu không có trạng thái nguy hiểm trong phần xấp xỉ, có thể kết luận thuộc tính an toàn.
- Mô hình có thể thêm đường giả → có thể có **false positive** khi báo “lỗi có thể xảy ra”.

Đây không phải bảo đảm rằng **mọi cảnh báo đều là lỗi thật**.

### 4.2. Soundness của chứng cứ phát hiện lỗi

Trong một số tài liệu kiểm tra lỗi hoặc chứng minh, tác giả có thể gọi một phép phát hiện là *sound* nếu **mọi báo cáo khẳng định có lỗi đều có chứng cứ hợp lệ**, tức không phát hành khẳng định tồn tại lỗi khi đường đó không khả thi.

Đây là một hướng bảo đảm **khác**: tập những witness đã xác minh thực sự nằm trong tập hành vi khả thi.

Nếu tác giả nói “sound bug finder”, cần đọc **định nghĩa chính thức** của họ thay vì gán ngay quan hệ over-approximation ở mục 3.

### 4.3. Hãy yêu cầu diễn đạt bằng lượng từ

Hai câu sau rất khác:

**Bảo đảm kiểu an toàn:**

> Với mọi trạng thái thực có thể tới được trong mô hình, nếu bộ phân tích khẳng định an toàn thì trạng thái đó không vi phạm thuộc tính.

**Bảo đảm kiểu báo lỗi:**

> Với mọi cảnh báo khẳng định tồn tại lỗi, có ít nhất một đường thực thi khả thi làm vi phạm thuộc tính.

Một sản phẩm có thể đáp ứng một trong hai điều, cả hai trong phạm vi hẹp, hoặc không cam kết điều nào trên toàn bộ rule. **Tên thuật toán không thay thế được lời cam kết cụ thể.**

## 5. Completeness cũng cần định nghĩa trước khi dùng

Từ *complete* đôi khi được hiểu là “tìm hết lỗi thuộc loại đang xét”, đôi khi liên quan tới khả năng chứng minh một lớp mệnh đề, và đôi khi bị dùng như từ thông dụng có nghĩa “đầy đủ tính năng”.

### 5.1. Với bộ phát hiện bug, hãy tách hai tiêu chí

Cho một tập bug thật được xác định bởi **tiêu chí và phạm vi**.

- **Không bỏ sót lỗi**: mọi lỗi thật thuộc lớp xét đều được phát hiện — thường được diễn đạt bằng *no false negatives* hoặc **recall = 100%** theo tập chuẩn.
- **Không báo lỗi giả**: mọi cảnh báo đều thực sự tương ứng lỗi — thường được diễn đạt bằng *no false positives* hoặc **precision = 100%** theo tập chuẩn.

Hai tiêu chí không đồng nghĩa.

Một công cụ có thể cảnh báo mọi phép chia nguyên theo mẫu có biến ở mẫu số và vì vậy bỏ sót ít lỗi chia cho 0, nhưng đồng thời tạo nhiều cảnh báo dư. Một công cụ chỉ báo khi có witness chắc chắn có thể ít báo giả hơn nhưng bỏ qua các đường chưa tìm được.

### 5.2. Không thể suy ra completeness chỉ từ một bộ test

Giả sử công cụ tìm được 45/50 lỗi đã gắn nhãn trong một benchmark. Điều đó chỉ cho biết nó phát hiện được **90% lỗi trong benchmark cụ thể**, với phiên bản/cấu hình/thời hạn chạy đã thử. Không chứng minh nó sẽ tìm được 90% mọi bug trong production.

Muốn đánh giá, cần biết:

- 50 lỗi được chọn như thế nào?
- Những trường hợp thực tế nào không có trong benchmark?
- Có false positive trên phần mã sạch không?
- Mức sử dụng annotation, thư viện, classpath, Java version giống dự án không?
- Quy tắc được bật có đúng với rule cần đánh giá không?

**“Coverage” trong báo cáo cũng không nhất thiết là số lượng hành vi chương trình đã kiểm tra**: có thể là line coverage của test, tỷ lệ file được quét, tỷ lệ rule được chạy hoặc phần trăm dependency đã resolve. Phải hỏi đơn vị đo.

## 6. Ví dụ Java: false positive dù phân tích bảo thủ đúng

```java
static int divideByOneOrMinusOne(boolean positive) {
    int divisor;

    if (positive) {
        divisor = 1;
    } else {
        divisor = -1;
    }

    return 10 / divisor;
}
```

Tại phép chia:

```text
Tập giá trị thực: {-1, 1}
Không có giá trị: 0
```

Một phân tích dùng **miền khoảng (interval)** có thể hợp nhất hai nhánh:

```text
[1,1] ⊔ [-1,-1] = [-1,1]
```

Khoảng này chứa cả `0`. Nếu rule ghi “possible division by zero”, công cụ có thể tạo cảnh báo dù **không tồn tại đầu vào boolean** dẫn tới phép chia cho 0.

Đây là **false positive** theo ngữ nghĩa cụ thể của ví dụ, nhưng không phải bằng chứng rằng phép xấp xỉ khoảng đã vi phạm tính bao phủ bảo thủ. Ngược lại, `[-1,1]` chứa đầy đủ `{-1,1}`.

### 6.1. Đọc cảnh báo đúng mức độ

Tuyên bố hợp lý:

> Phân tích miền khoảng chưa chứng minh được mẫu số khác 0 ở điểm này.

Tuyên bố không có đủ căn cứ:

> Mã chắc chắn chia cho 0 và sẽ ném `ArithmeticException`.

Để khẳng định có bug thật, cần đường thực thi hoặc chứng cứ bổ sung.

### 6.2. Thay đổi miền có thể giảm cảnh báo

Một phân tích giữ tập giá trị rời:

```text
divisor ∈ {-1,1}
```

hoặc thuộc tính:

```text
divisor is DefinitelyNonZero
```

có thể chứng minh an toàn. **Số cảnh báo khác nhau không tự chứng minh công cụ nào sai:** các mô hình biểu diễn những loại thông tin khác nhau.

## 7. Ví dụ Java: kết quả “không có lỗi” có điều kiện

```java
static int safeDivision(int divisor) {
    if (divisor == 0) {
        throw new IllegalArgumentException("divisor must not be zero");
    }

    return 100 / divisor;
}
```

Tại biểu thức `100 / divisor`, mọi đường **thực sự tới được** đều có `divisor != 0`. Một bộ phân tích đủ nhạy theo đường đi có thể chứng minh không có `ArithmeticException` **do chia nguyên cho 0 ở dòng đó**.

Nhưng kết luận không phải:

> Phương thức không bao giờ ném ngoại lệ.

Với `divisor == 0`, phương thức **chủ động ném `IllegalArgumentException`**. Nếu thuộc tính cần kiểm tra là “không có ngoại lệ thoát khỏi phương thức”, phương thức không thỏa. Nếu thuộc tính là “không có phép chia cho 0”, nó thỏa.

### 7.1. Property-specific: bảo đảm luôn gắn với loại lỗi

| Thuộc tính | Kết luận với `safeDivision` |
| --- | --- |
| Không thực hiện phép chia nguyên cho 0 | Có thể chứng minh đúng |
| Không bao giờ ném bất kỳ ngoại lệ nào | Sai: đầu vào 0 gây `IllegalArgumentException` |
| Luôn trả một số nguyên | Sai: đầu vào 0 không có normal return |
| Không tràn số khi chia | Với `100 / divisor` và `divisor != 0`, không có trường hợp tràn chia `Integer.MIN_VALUE / -1`; nhưng kết luận này dựa vào tử số `100` cụ thể |
| Có hợp đồng API phù hợp nghiệp vụ | Không thể suy chỉ từ static analysis; cần yêu cầu sản phẩm |

Cùng mã nguồn nhưng từng rule đang kiểm tra **những câu hỏi khác nhau**. Đọc sai thuộc tính dẫn đến diễn giải sai kết quả, ngay cả khi solver và mô hình hoàn toàn chính xác.

## 8. Ngữ nghĩa Java là một phần của phạm vi bảo đảm

Một tuyên bố soundness chỉ có ý nghĩa khi biết công cụ mô hình hóa đúng ngôn ngữ nào. Java không phải số học nguyên vô hạn và mọi câu lệnh không chỉ có đường thành công.

### 8.1. Tràn số `int`

```java
static boolean wrapped(int value) {
    return value + 1 < value;
}
```

Theo đại số số nguyên toán học, `N+1<N` không thể đúng. Nhưng Java `int` dùng số nguyên 32 bit có dấu:

```java
wrapped(Integer.MAX_VALUE); // true
```

Vì `Integer.MAX_VALUE + 1` tràn thành `Integer.MIN_VALUE`. Nếu một bộ phân tích dùng số nguyên toán học mà **không mô hình overflow hoặc không hạn chế đầu vào**, kết luận “nhánh true không thể xảy ra” là **sai theo ngữ nghĩa Java**.

**Cần hỏi trong tài liệu:** xử lý bit-vector, arithmetic overflow, cast, shift, division, `long`, floating point và NaN tới mức nào?

### 8.2. Short-circuit và thứ tự đánh giá

```java
static boolean isLong(String text) {
    return text != null && text.length() > 5;
}
```

Trong Java, `text.length()` chỉ được đánh giá khi `text != null`. Không có null dereference ở biểu thức này.

Ngược lại:

```java
static boolean wrongOrder(String text) {
    return text.length() > 5 && text != null;
}
```

Với `text = null`, phương thức ném `NullPointerException` trước khi tới phép kiểm tra sau. Mô hình không xử lý **thứ tự đánh giá và short-circuit** có thể kết luận sai về null-safety.

### 8.3. Ngoại lệ là cạnh điều khiển thật

```java
static int parseOrDefault(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return 0;
    }
}
```

Đường lỗi parse không trả một `int` bình thường từ `parseInt`; nó chuyển điều khiển tới `catch`. Nếu một analyzer chỉ xét đường normal return và tài liệu không cam kết mô hình ngoại lệ, không nên suy ra bảo đảm cho **mọi đường thực thi**.

Tương tự, `finally` và `try-with-resources` có thể thực thi cleanup, sửa heap hoặc ném ngoại lệ khác. Nếu rule kiểm tra rò rỉ tài nguyên, phần mô hình này là thiết yếu.

### 8.4. `null`, heap và mảng

```java
static int firstLength(String[] values) {
    if (values == null || values.length == 0) {
        return 0;
    }
    return values[0].length();
}
```

Điều kiện đã bảo đảm mảng không `null` và chỉ số 0 hợp lệ trên đường tới `length()`. Nhưng **phần tử `values[0]` vẫn có thể `null`**:

```java
firstLength(new String[] { null }); // NullPointerException
```

Một tuyên bố về “array bounds safety” không bao hàm “mọi phần tử tham chiếu đều non-null”. Phải đọc **đúng property**, mô hình phần tử và điều kiện caller.

## 9. Mô hình thư viện và phụ thuộc: nơi thường phát sinh giới hạn

Không phải mọi hành vi trong một ứng dụng Java đều nằm trong mã nguồn dự án. Bộ phân tích phải xử lý:

- JDK/JVM APIs;
- Thư viện bên thứ ba;
- Dependency chỉ có bytecode;
- Framework tạo và gọi đối tượng;
- Native method;
- Remote service và dữ liệu môi trường.

Một phương thức bên ngoài có thể được **phân tích từ bytecode**, được thay bằng **summary**, được coi là giá trị chưa biết hoặc bị bỏ qua. Mỗi lựa chọn mang ý nghĩa khác nhau.

### 9.1. Ví dụ: return của thư viện chưa được mô hình hóa

```java
static int lengthFromProvider(NameProvider provider) {
    String name = provider.readName();
    return name.length();
}

interface NameProvider {
    String readName();
}
```

Nếu `provider` là `null`, gọi `readName()` gây NPE. Nếu `provider` khác null, return có thể là `null` tùy triển khai.

Nếu analyzer chưa biết những triển khai `NameProvider` có thể được gọi, một lựa chọn bảo thủ cho thuộc tính nullability là:

```text
provider may be null
provider.readName() may return null
```

Khi đó nó có thể cảnh báo. Nếu công cụ mặc định “unknown call returns non-null” mà tài liệu không bảo đảm giả định này, **kết luận không cảnh báo có thể thiếu an toàn**.

### 9.2. Summary là một giả định có điều kiện

Ví dụ một summary được người dùng cung cấp:

```text
NameProvider.readName:
  normal return != null
```

Nếu mọi triển khai runtime thực sự tuân thủ, summary có thể giúp chứng minh return an toàn. Nhưng nếu có triển khai trả `null`, bảo đảm phân tích dựa trên summary **không áp dụng cho triển khai đó**.

Đây là khác biệt giữa:

- **Công cụ chứng minh bất biến từ code**;
- **Công cụ tin vào hợp đồng/annotation do người dùng hoặc thư viện cung cấp**.

Hai cách có thể hữu ích, nhưng tài liệu phải nói rõ **giả định nào được coi là tiên đề**.

### 9.3. Annotation không phải phép kiểm tra runtime mặc định

Một annotation như `@NonNull` hoặc `@NotNull` có thể dùng để diễn đạt hợp đồng cho analyzer/framework; tác dụng cụ thể phụ thuộc annotation và công cụ.

Ví dụ minh họa cú pháp:

```java
// Giả sử @NonNull là annotation được công cụ hỗ trợ.
@NonNull
String readName();
```

Nếu annotation chỉ được đọc làm **tiền đề**, nó không tự thêm một phép ném lỗi khi implementation trả `null`. Không nên diễn giải “không có cảnh báo sau khi thêm annotation” là đã tự động kiểm tra runtime.

Trong hệ thống thực tế, cần đọc tài liệu của **đúng annotation, framework, trình biên dịch và analyzer**.

## 10. Open-world vs closed-world assumption

Nhiều thuật toán liên phương thức cần xác định **phương thức nào có thể được gọi** tại mỗi call site. Trong Java, interface, kế thừa, dependency injection, reflection và nạp class động làm bài toán không đơn giản.

### 10.1. Ví dụ dynamic dispatch

```java
interface Formatter {
    String format(String input);
}

final class SafeFormatter implements Formatter {
    @Override
    public String format(String input) {
        return input == null ? "" : input.trim();
    }
}

final class NullFormatter implements Formatter {
    @Override
    public String format(String input) {
        return null;
    }
}

static int formattedLength(Formatter formatter, String input) {
    return formatter.format(input).length();
}
```

Nếu caller có thể truyền `NullFormatter`, có đường NPE thật. Nếu chương trình chỉ có thể truyền `SafeFormatter` khác null tại call site, việc giữ `NullFormatter` trong call graph có thể gây false positive.

Cũng phải xét `formatter == null`: khi đó NPE có thể xảy ra **ngay tại lời gọi `formatter.format(...)`**.

### 10.2. “Closed world” là giả định mạnh

**Closed-world analysis** có thể giả định tập class/phương thức được biết đã đủ cho chương trình đang xét. Nếu production có plugin mới, class được nạp động hoặc object từ framework không nằm trong tập đã phân tích, một số kết luận có thể mất hiệu lực.

**Open-world analysis** cố gắng bảo thủ trước những triển khai chưa biết, nhưng có thể tạo nhiều cảnh báo dư.

Câu cần tìm trong tài liệu:

> Phân tích có coi mọi class/implementation có khả năng được nạp tại runtime là đã biết không? Nếu chưa biết, công cụ biểu diễn đích lời gọi đó thế nào?

Đừng tự cho rằng “quét toàn repository” tương đương “đã bao phủ mọi class có thể chạy”.

## 11. Reflection, native code và môi trường bên ngoài

Các yếu tố sau thường đặt ra giới hạn rõ ràng cần tìm trong tài liệu:

| Kỹ thuật/môi trường | Vì sao khó phân tích | Câu cần hỏi |
| --- | --- | --- |
| **Reflection** | Class/method/field có thể được chọn bằng chuỗi runtime | Công cụ resolve những mẫu reflection nào? |
| **Dynamic class loading** | Code đích có thể không tồn tại ở thời điểm quét | Có giả định closed world không? |
| **JNI/native code** | Hành vi ngoài Java bytecode | Có model hay coi là unknown effect? |
| **Dependency injection** | Đích interface do cấu hình/framework quyết định | Call graph đọc cấu hình và bean lifecycle không? |
| **Dynamic proxy/bytecode generation** | Code được tạo lúc runtime | Có hỗ trợ proxy/agent/transformer không? |
| **Database/network/file system** | Trạng thái bên ngoài có thể thay đổi | Có mô hình input/error/side effect nào? |
| **Concurrency** | Interleaving giữa thread, data race, happens-before | Giả định single-threaded hay hỗ trợ Java Memory Model? |
| **Serialization/deserialization** | Object graph được tái tạo từ dữ liệu ngoài | Có mô hình object state và class hierarchy thực tế không? |

Khi một trong các trường hợp này nằm ngoài phạm vi, kết luận đúng phải có điều kiện: **“Trong mô hình công cụ và phần code đã hỗ trợ…”**, không phải **“Trong mọi lần chạy production…”**.

### 11.1. Ví dụ reflection làm call graph khó xác định

```java
static Object create(String className) throws ReflectiveOperationException {
    Class<?> type = Class.forName(className);
    return type.getDeclaredConstructor().newInstance();
}
```

Nếu `className` lấy từ cấu hình runtime, tập lớp có thể tạo không nhất thiết suy ra chính xác từ một call graph dựa trên lời gọi thông thường. Một analyzer có thể hỗ trợ một số mẫu reflection khi hằng chuỗi được biết, nhưng không thể mặc định tất cả trường hợp đều được giải quyết.

### 11.2. Đa luồng: “đúng trên mỗi đường tuần tự” chưa đủ

```java
final class SharedState {
    static String current = "ready";

    static int readLength() {
        return current.length();
    }

    static void clear() {
        current = null;
    }
}
```

Trong một chương trình nhiều thread không đồng bộ, một thread có thể gọi `clear()` trong khi thread khác gọi `readLength()`. Một phân tích giả định thread tuần tự hoặc static state không đổi có thể không xem hết các tương tác này.

**Mô hình đồng thời cần rõ phạm vi.** Không thể dùng chứng minh dưới giả định single-threaded để kết luận về mọi lịch interleaving production. `volatile` cũng không biến mọi bất biến của object thành tự động an toàn; phải hiểu bảo đảm của Java Memory Model và thao tác nguyên tử.

## 12. Giới hạn ngân sách: timeout, depth limit, incomplete result

Không phải thuật toán chạy “thật lâu” là đủ để chứng minh mọi thuộc tính trên mọi chương trình. Phân tích chương trình tổng quát phải xử lý vòng lặp, đệ quy, heap và nhiều đường nhánh; có những bài toán không thể quyết định đầy đủ bằng một thuật toán luôn dừng cho mọi chương trình.

Vì vậy, công cụ thực tế đặt **ngân sách**:

- Thời gian phân tích tối đa;
- Bộ nhớ;
- Số đường symbolic execution;
- Độ sâu lời gọi hoặc vòng lặp;
- Số target trong call graph;
- Số lần cập nhật fixpoint;
- Thời gian dành cho solver;
- Giới hạn phân tích thư viện/dependencies.

### 12.1. Ba trạng thái nên tách rõ

```text
PROVED_SAFE       : đã chứng minh thuộc tính theo mô hình
ISSUE_FOUND       : có cảnh báo/ứng viên lỗi hoặc witness
UNKNOWN/INCOMPLETE: chưa đủ căn cứ; có đường bị bỏ qua hoặc phân tích chưa hoàn tất
```

Đây là nhãn **khái niệm**, không phải định dạng bắt buộc của bất kỳ sản phẩm nào.

Nếu timeout xảy ra và công cụ trả **“unknown”**, không được đổi thành “safe”. Nếu công cụ chủ động phát cảnh báo bảo thủ khi không đủ thông tin, cảnh báo ấy chưa phải bug đã chứng minh.

Nếu sản phẩm **không có nhãn rõ cho unknown**, người dùng phải xem log, exit code, số tệp được quét, cảnh báo unresolved và điều khoản tài liệu.

### 12.2. “Không tìm thấy trong ngân sách” khác với “đã chứng minh không tồn tại”

Với một symbolic executor chỉ khám phá tối đa 10 vòng lặp, một lỗi xảy ra ở vòng thứ 11 có thể không được tìm thấy. Kết quả hợp lý là:

> Không tìm được witness trong các đường đã khảo sát với giới hạn hiện tại.

Không thể kết luận:

> Không có lỗi ở bất kỳ lần lặp nào.

**Nếu tài liệu tuyên bố bảo đảm bao phủ toàn bộ**, phải đọc xem những giới hạn này được xử lý ra sao: công cụ có từ chối đưa ra kết luận an toàn, thêm xấp xỉ bảo thủ hay đơn giản bỏ qua?

## 13. Các câu công bố dễ bị hiểu sai

Bảng sau sử dụng **các câu mô phỏng** để luyện đọc tài liệu. Không gán chúng cho sản phẩm cụ thể.

| Câu công bố giả định | Không nên suy ra | Cách đọc đúng hơn |
| --- | --- | --- |
| “No false positives for supported checks” | Mọi cảnh báo của mọi rule đều đúng | Chỉ những rule được định nghĩa là *supported checks*, với tiêu chí lỗi/giả định đã công bố |
| “Sound data-flow analysis” | Công cụ không báo giả | Cần xác định soundness hướng bao phủ, phạm vi miền/luồng và ngữ nghĩa |
| “Complete analysis of all methods” | Tìm mọi bug ở mọi method | Có thể chỉ nghĩa mọi method trong một tập được duyệt; chưa nói precision/recall |
| “No issues found” | Phần mềm không có lỗi | Không có issue được báo theo rule, phạm vi, cấu hình, phiên bản và ngân sách hiện tại |
| “All files scanned” | Mọi hành vi runtime được mô hình | File coverage không bằng behavioral coverage |
| “High confidence warning” | Đã chứng minh có đường lỗi | Confidence có thể là heuristic/score; cần trace/witness |
| “False-positive-free benchmark” | Không có false positive trong production | Chỉ là kết quả trên benchmark và điều kiện đo đã nêu |
| “Build passed” | Phần mềm được chứng minh an toàn | Chỉ biết các bước được chạy và gate được cấu hình không làm build thất bại |
| “Supports Java 21” | Mọi đặc tính Java 21 đều phân tích sound | Phải kiểm tra danh sách syntax/bytecode/language features và các ngoại lệ |
| “Interprocedural” | Theo hết mọi lời gọi và thư viện | Cần xem context depth, call graph, summary, reflection, libraries |
| “Path-sensitive” | Khám phá mọi đường đi khả thi | Cần biết path bounds, merging, solver timeout và unsupported paths |
| “Incremental analysis” | Kết quả tương đương quét toàn bộ trong mọi trường hợp | Cần đọc cơ chế cache/dependency invalidation và phạm vi cập nhật |

Một tuyên bố có thể hoàn toàn đúng trong ý đồ kỹ thuật của tác giả nhưng bị người đọc **mở rộng phạm vi quá mức**.

## 14. Bài đọc tài liệu giả định: diễn giải từng điều kiện

Giả sử tài liệu của công cụ giả tưởng **Verifier-X** viết:

> **Ví dụ giả định để học, không phải tuyên bố của sản phẩm có thật.** “For rule `JAVA-DIV0`, when all reachable methods and standard library summaries are available, and the analysis completes without timeout, a `SAFE` result guarantees no integer division by zero on normal and exceptional control-flow paths in the supported single-threaded Java subset. Reflection and native calls are not modeled; results involving them are `UNKNOWN`. A `POSSIBLE_ERROR` may include infeasible paths.”

### 14.1. Trích xuất phạm vi

| Thành phần | Nội dung có trong giả định |
| --- | --- |
| Rule | `JAVA-DIV0` |
| Thuộc tính | Không có phép chia nguyên cho 0 |
| Chương trình | Tập Java con được hỗ trợ, single-threaded |
| Call graph/summary | Có đủ reachable methods và library summaries |
| Điều kiện vận hành | Phân tích hoàn tất, không timeout |
| Ngoại lệ | Normal và exceptional paths đều được xét |
| Reflection/native | Không mô hình; gặp tình huống liên quan trả `UNKNOWN` |
| Kết quả `SAFE` | Bảo đảm không chia nguyên cho 0 **trong phạm vi trên** |
| Kết quả `POSSIBLE_ERROR` | Có thể bao gồm đường không khả thi, cần xác minh |

Điều **không** có trong tuyên bố:

- Không có `NullPointerException`;
- Không có SQL injection;
- Không có data race;
- Không có bug nghiệp vụ;
- Không có lỗi khi class được nạp động ngoài mô hình;
- Mọi cảnh báo `POSSIBLE_ERROR` đều là bug thật;
- Mọi bản build của mọi module đều đã được phân tích.

### 14.2. Viết lại thành kết luận sử dụng trong báo cáo

**Kết luận được phép:**

> Với rule `JAVA-DIV0` và bản mã/thư viện đã được cung cấp, nếu chương trình nằm trong tập Java single-threaded được hỗ trợ, không có reflection/native liên quan và bộ phân tích kết thúc bằng `SAFE`, công cụ cam kết không có phép chia nguyên cho 0 trên những đường điều khiển thuộc mô hình.

**Kết luận quá rộng:**

> Đã chạy Verifier-X và kết quả `SAFE`, nên ứng dụng Java không có lỗ hổng hoặc lỗi runtime.

### 14.3. Nếu một tiền điều kiện không thỏa

Giả sử thiếu summary cho một phương thức thư viện, hoặc có đường gọi native liên quan. Theo tuyên bố giả định, kết quả phải được phân loại `UNKNOWN` cho phần phụ thuộc đó; không được giữ nguyên cam kết `SAFE`.

Nếu một báo cáo tự động vẫn hiển thị “0 issues”, cần phân biệt **không issue** với **unknown chưa được xuất thành issue**. Trường hợp đó phải được xác minh bằng log/kết quả chi tiết.

## 15. Phân tích một cảnh báo: lời báo và bằng chứng khác nhau

Một report có thể chứa:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Location: UserService.java:47
State: userName = MaybeNull
Trace: input -> parser -> helper -> userName.length()
Confidence: Medium
```

Đây chỉ là định dạng **minh họa**.

### 15.1. Ba tầng kết luận

1. **Mô hình phát hiện khả năng:** `userName` có thể `null` theo xấp xỉ.
2. **Đường dẫn gợi ý:** trace cho biết giá trị có thể chảy từ source tới sink, nhưng có thể có đường không khả thi nếu công cụ gộp điều kiện.
3. **Chứng cứ có thể tái hiện:** một input hợp lệ và trạng thái môi trường cụ thể khiến `userName.length()` thật sự ném NPE.

Không được đánh đồng ba tầng này.

### 15.2. Ví dụ đường cảnh báo giả

```java
static int safeLength(boolean present) {
    String value = null;

    if (present) {
        value = "ok";
    }

    if (present) {
        return value.length();
    }

    return 0;
}
```

Một analyzer path-insensitive có thể gộp `value ∈ {null, non-null}` sau `if` thứ nhất và báo NPE tại `length()`. Tuy nhiên, để tới `length()`, `present == true`, mà khi đó `value == "ok"`.

Ở đây có thể đưa ra **bất biến đường đi** loại trừ trạng thái lỗi:

```text
present == true ⇒ value != null
```

Do đó cảnh báo là false positive trong đoạn mã này.

### 15.3. Ví dụ cảnh báo thật

```java
static int unsafeLength(boolean present) {
    String value = null;

    if (present) {
        value = "ok";
    }

    return value.length();
}
```

Với `present == false`, `value` vẫn `null` và `length()` ném NPE. Đây là **witness cụ thể**. Không nên suppress chỉ vì một công cụ khác không cảnh báo.

## 16. “Zero false positives”: câu này cần bao nhiêu điều kiện?

Giả sử một tài liệu khẳng định “không có false positive”. Để diễn giải công bằng, phải tìm được:

1. **Định nghĩa một issue đúng:** Lỗi runtime, vi phạm coding standard, khả năng khai thác lỗ hổng hay sai chính sách nhóm?
2. **Rule được áp dụng:** Một số rule tự nó định nghĩa vi phạm syntactic; các rule khác tìm khả năng hành vi.
3. **Phạm vi ứng dụng:** Những cấu trúc Java nào, những module nào, những thư viện nào?
4. **Thế nào là positive:** Báo “possible”, “likely”, “confirmed” hay chỉ báo khi có witness?
5. **Có unknown không:** Nếu không chứng minh được, công cụ im lặng hay báo trạng thái không xác định?
6. **Đã được kiểm chứng theo cách nào:** Chứng minh lý thuyết trong một mô hình, kiểm thử trên benchmark hay đánh giá thủ công?
7. **Có ngoại lệ công bố không:** Inline suppression, custom annotations, unsupported patterns, generated code, concurrency?
8. **Phiên bản nào:** Bảo đảm có phụ thuộc engine/rule release không?

Một quy tắc cú pháp như “tên biến phải theo mẫu” có thể phát hiện **chính xác việc vi phạm một tiêu chuẩn được định nghĩa hình thức**, nhưng điều đó không có nghĩa nó phát hiện bug runtime. Khái niệm “false positive” thay đổi theo **tiêu chí gắn nhãn**.

### 16.1. Cùng một cảnh báo có thể đúng theo rule, sai theo nhu cầu nghiệp vụ

Giả sử rule yêu cầu mọi method public có JavaDoc. Một method public không có JavaDoc là **vi phạm thật của rule** nếu cấu hình yêu cầu như vậy. Nhưng nếu nhóm không quan tâm JavaDoc trên API đó, họ có thể cho rằng cảnh báo không hữu ích.

Đây là **không phù hợp chính sách**, không nhất thiết là false positive của thuật toán. Phân biệt:

- *Technical false positive*: công cụ báo vi phạm nhưng điều kiện vi phạm không xảy ra theo định nghĩa.
- *Policy mismatch*: điều kiện vi phạm đúng nhưng quy tắc không phù hợp ngữ cảnh dự án.
- *Accepted risk*: vấn đề có thể là thật nhưng nhóm chủ động chấp nhận rủi ro với lý do và thời hạn.

Ba nhóm cần cách xử lý khác nhau.

## 17. “No false negatives” cũng không phải lời bảo đảm vô điều kiện

Một công cụ có thể nói “phát hiện mọi trường hợp thuộc pattern X”. Cần xác minh:

- Pattern X được định nghĩa bằng cú pháp hay ngữ nghĩa?
- Có bao phủ mọi đường CFG và bytecode được hỗ trợ không?
- Có tính tới alias/heap, ngoại lệ, reflection, concurrency không?
- Nếu phân tích hết ngân sách, công cụ ghi `incomplete` hay không?
- Các trường hợp bị suppress hoặc chưa bật rule có được tính không?

Ví dụ, “không bỏ sót null dereference” là một tuyên bố cực mạnh nếu hiểu là **mọi chương trình Java, mọi input, mọi heap, mọi thread**. Một kết luận chặt chẽ hơn có thể giới hạn ở một tập con Java, các phương thức đã resolve và các giả định về đối tượng/annotations.

### 17.1. Vì sao phát hiện mọi bug thật là khó?

Các chương trình có vòng lặp, đệ quy, tương tác môi trường và hành vi không bị chặn. Có những thuộc tính tổng quát về chương trình mà không tồn tại thuật toán luôn dừng và quyết định đúng cho mọi trường hợp.

Do đó, trong thực tế, công cụ thường chọn một sự đánh đổi:

- Có thể phân tích bảo thủ và chấp nhận cảnh báo dư;
- Có thể ưu tiên witness chính xác và chấp nhận không tìm hết đường;
- Có thể hạn chế ngôn ngữ/phạm vi đầu vào;
- Có thể cho kết quả `unknown`;
- Có thể áp dụng heuristic để đảm bảo hiệu năng.

Đây là lý do **mọi tuyên bố tuyệt đối phải được đọc kèm điều kiện**.

## 18. SAST, SCA, lint, compiler và test không có cùng mục tiêu

Khi nhóm phát triển nói “đã chạy kiểm tra chất lượng và bảo mật”, có thể đang gộp các công cụ với phạm vi khác nhau.

| Loại công cụ/kiểm tra | Câu hỏi chính | Điều không thể tự suy ra |
| --- | --- | --- |
| **Compiler (`javac`)** | Mã hợp lệ theo quy tắc biên dịch Java? | Không có NPE, SQL injection hoặc bug nghiệp vụ |
| **Linter/style rules** | Có vi phạm cấu trúc, style, convention? | Mọi cảnh báo là bug runtime |
| **Static bug checker** | Có pattern lỗi hoặc trạng thái nguy hiểm thuộc rule hỗ trợ? | Đã chứng minh mọi thuộc tính an toàn |
| **SAST/data-flow/taint** | Dữ liệu không tin cậy có thể tới sink nào? | Mọi luồng được báo đều khai thác được |
| **SCA/dependency scan** | Dependency có khớp advisory/chính sách phiên bản nào? | Code ứng dụng không có bug hoặc dependency chắc chắn bị khai thác |
| **Unit/integration test** | Chương trình hoạt động thế nào với trường hợp được chạy? | Mọi input chưa thử đều an toàn |
| **Runtime instrumentation** | Hành vi gì đã xảy ra hoặc được phát hiện khi chạy? | Mọi đường chưa chạy đều đã được kiểm tra |

Những kiểm tra này **bổ sung** cho nhau. Tuyên bố của công cụ SCA về danh sách advisory không trở thành bảo đảm của SAST về đường taint; việc compiler chấp nhận source không chứng minh absence of runtime exceptions.

### 18.1. Một lỗ hổng cần nhiều bằng chứng hơn một trace taint

```java
static String sql(String userName) {
    return "SELECT id FROM users WHERE name = '" + userName + "'";
}
```

Nếu `userName` do người dùng kiểm soát và chuỗi được thực thi trực tiếp qua một SQL API, có nguy cơ SQL injection. Phân tích taint có thể báo đường **source → string concatenation → sink**.

Nhưng mức độ khai thác thực tế phụ thuộc **ngữ cảnh API, dữ liệu đầu vào, quyền database, cách thực thi query và các kiểm soát khác**. Triage nên xác minh luồng và sửa bằng **truy vấn tham số hóa** thay vì chỉ xem nhãn “Critical” là bằng chứng đã bị khai thác.

Một công cụ có thể đúng khi nói *potential injection* dù không chứng minh được cách khai thác trên hệ thống đang chạy.

## 19. CI pass là kết quả một chính sách, không phải định lý

Trong CI, ta thường thấy:

```text
Static analysis: PASSED
Warnings: 0 new
Quality gate: OK
Build: SUCCESS
```

Các dòng trên có thể hoàn toàn đúng về **pipeline**, nhưng muốn kết luận chất lượng mã cần hỏi:

- Quy tắc nào được bật/tắt?
- Scan toàn dự án hay chỉ changed files/PR diff?
- Có baseline các issue cũ không?
- Severity nào làm fail build?
- Build có bỏ qua bước scan khi cache/timeout/missing token không?
- Có suppressions hoặc exclusions cho generated code, tests, dependencies không?
- Scanner có thực sự quét đủ target và trả trạng thái complete không?
- Kết quả được tạo từ commit, classpath, JDK và cấu hình nào?

### 19.1. Một ví dụ quality gate

Giả sử:

```text
Existing issues (baseline): 120
New issues on changed code: 0
Gate policy: fail if new Critical/High issue appears
Result: PASS
```

**Kết luận đúng:**

> Theo chính sách gate và dữ liệu scan đang xét, không có issue mới thuộc mức Critical/High khiến pipeline thất bại.

**Kết luận không được phép:**

> Dự án không còn cảnh báo, không còn lỗ hổng hoặc đã được chứng minh an toàn.

120 issue trong baseline vẫn tồn tại trừ khi đã được xử lý hoặc đánh giá lại. Gate pass không có nghĩa tất cả đều đã biến mất.

### 19.2. Phải phân biệt status của tool với status của job

Một bước scan có thể thất bại do mạng, không tải được rule hoặc không resolve dependency. Nếu pipeline cấu hình `continue-on-error`, toàn bộ job có thể vẫn hiển thị “success”.

Vì vậy, khi cần dùng làm bằng chứng release, hãy lưu **trạng thái thực của scanner, exit code, số module đã phân tích, warning về incomplete analysis và bản báo cáo**, không chỉ huy hiệu màu xanh của CI.

## 20. Cách đọc tài liệu hỗ trợ Java theo ma trận

Một dòng “Supports Java” thường chưa đủ. Hãy ghi rõ các thành phần cần xác minh trong tài liệu sản phẩm:

| Thành phần | Ví dụ câu hỏi xác minh |
| --- | --- |
| Java source version | Các cú pháp `record`, `switch expression`, pattern matching đã được parser hỗ trợ chưa? |
| JVM bytecode | Analyzer xử lý bytecode do compiler/JDK nào tạo? |
| JDK standard library | Summary có đúng với phiên bản API đang dùng? |
| Annotation/framework | Hỗ trợ nullability, DI và lifecycle framework nào? |
| Build tools | Đã chạy được trên module Maven/Gradle thực tế chưa? |
| Test/generated code | Có được quét hay bị exclude? |
| Library jars | Có resolve đầy đủ classpath/module path không? |
| Reflection/proxy | Những mẫu nào được hiểu, mẫu nào là unknown? |
| Exception/concurrency | Đường ngoại lệ, synchronization và thread được mô hình tới đâu? |
| Kotlin/Scala bytecode | Nếu app JVM pha ngôn ngữ, analyzer có hiểu semantics liên quan không? |
| Resource/security APIs | Source, sink, sanitizer, ownership models đã có cho API dùng trong dự án chưa? |

Không cần mặc định một công cụ phải hỗ trợ mọi mục mới đáng dùng. Quan trọng là **biết chính xác phần nào được bảo đảm, phần nào được hỗ trợ ở mức best-effort và phần nào nằm ngoài mô hình**.

## 21. Precision, recall và benchmark: đọc số liệu đúng

Giả sử nhóm đánh giá công cụ trên một tập mẫu đã được kiểm tra thủ công, có:

- **TP (true positive):** cảnh báo và thật sự vi phạm tiêu chí đã định;
- **FP (false positive):** cảnh báo nhưng không vi phạm tiêu chí;
- **FN (false negative):** vi phạm tiêu chí nhưng không được cảnh báo;
- **TN (true negative):** không vi phạm và không bị cảnh báo.

Hai thước đo phổ biến:

\[
Precision = \frac{TP}{TP+FP}
\]

\[
Recall = \frac{TP}{TP+FN}
\]

### 21.1. Ví dụ số liệu minh họa

Giả sử một benchmark có **40 lỗi thật**, và tool tạo **50 cảnh báo**, trong đó:

```text
TP = 30
FP = 20
FN = 10
```

Khi đó:

\[
Precision = \frac{30}{50} = 60\%
\]

\[
Recall = \frac{30}{40} = 75\%
\]

**Không thể suy ra TN** nếu chưa biết tổng số trường hợp không lỗi và cách gắn nhãn.

Cần đọc những số liệu này theo **đơn vị đánh giá**: mỗi issue, mỗi dòng, mỗi method hay mỗi lỗ hổng? Nếu một bug sinh 5 cảnh báo, cách tính TP/FP/FN có thể khác với tính theo bug unique.

### 21.2. Vì sao điểm số không phải bảo đảm lý thuyết?

Một benchmark:

- Chỉ chứa một mẫu dự án;
- Có thể dùng bản Java/SDK cũ;
- Có thể thiếu reflection, concurrency hoặc framework production;
- Có thể chọn cách định nghĩa “lỗi thật” khác chính sách công ty;
- Có thể không phản ánh cấu hình scan hiện tại.

Vì vậy, một precision cao trên benchmark là **bằng chứng thực nghiệm** về hiệu quả trong điều kiện đo, không phải **chứng minh không có false positive** ở mọi codebase.

### 21.3. Thận trọng với tỷ lệ false positive được báo

Không nên tính “tỷ lệ false positive = FP / tất cả cảnh báo đã triage” rồi so trực tiếp với nghiên cứu dùng `FP / (FP+TN)`, vì hai mẫu số khác nhau.

Trong báo cáo nội bộ, ghi rõ:

- Định nghĩa công thức;
- Đơn vị đếm;
- Dữ liệu nền;
- Ai xác minh nhãn TP/FP;
- Phần cảnh báo chưa triage được xử lý thế nào;
- Khoảng thời gian và phiên bản công cụ.

## 22. Quy tắc thực hành: “Có bảo đảm” và “chưa biết” là hai trạng thái khác nhau

Hãy xem ba kết quả của một phép kiểm tra thuộc tính:

| Tình huống | Diễn giải đúng |
| --- | --- |
| Công cụ chứng minh `SAFE` với giả định đầy đủ và hoàn tất | Thuộc tính được giữ trong mô hình đã công bố |
| Công cụ báo `POSSIBLE_ERROR` nhưng chưa có witness | Không loại trừ lỗi; cần xác minh đường đi |
| Công cụ trả `UNKNOWN`, timeout hoặc bỏ qua method | Không có kết luận cho phần bị ảnh hưởng |

Mức độ nghiêm trọng (*severity*) hoặc độ tin cậy (*confidence*) là hai trục khác:

- **Severity:** Nếu lỗi có thật, hậu quả dự kiến nghiêm trọng đến đâu?
- **Confidence:** Theo đánh giá của công cụ, khả năng/độ chắc chắn của cảnh báo ra sao?
- **Proof status:** Có chứng minh an toàn, witness hợp lệ hay chưa đủ thông tin?

Một cảnh báo `Critical` với confidence thấp không tự trở thành bằng chứng chắc chắn có lỗi. Một báo cáo `SAFE` cho một rule không phủ lên những rule khác.

## 23. Viết nhận định theo cấu trúc có điều kiện

Để dùng trong báo cáo kỹ thuật, nên diễn đạt:

> **[Phiên bản/cấu hình]** đã phân tích **[tập mã/dependency]** đối với **[thuộc tính/rule]**, dưới **[ngữ nghĩa và giả định]**, với **[trạng thái hoàn tất/unknown]**. Kết quả **[SAFE/POSSIBLE_ERROR/witness/không issue]** cho phép kết luận **[mệnh đề đúng phạm vi]**. Các giới hạn còn lại là **[giới hạn đã xác định]**.

Ví dụ:

> “Scanner phiên bản X đã kiểm tra các class trong module thanh toán, với rule phát hiện null dereference được bật. Không có issue mới thuộc rule đó được xuất ra trong phần mã thay đổi. Báo cáo không chứng minh toàn bộ module không có NPE: các rule khác, method ngoài phạm vi, dependencies thiếu và mọi trạng thái incomplete vẫn cần được kiểm tra riêng.”

Đây là một nhận định **thực dụng và trung thực**, kể cả khi chưa có proof-status.

### 23.1. Mẫu ghi nhận một cảnh báo có bằng chứng

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Tool/engine version: [ghi phiên bản thật]
Code revision: [commit thật]
Scope: [module/files/classes]
Assumptions: [classpath/annotations/external models]

Sink: [file:line, biểu thức]
Source: [đầu vào/field/return]
Path/condition: [đường được báo]
Evidence: [witness tái hiện hoặc bất biến loại trừ]
Classification: TP / FP / Inconclusive / Policy mismatch
Action: fix / improve model / targeted suppression / accept risk
Reviewer & date: [người xác minh/ngày]
```

Đừng điền `FP` chỉ vì “chạy test không thấy lỗi”; cần chứng cứ về điều kiện **không khả thi** hoặc phạm vi rule thực tế không bị vi phạm.

## 24. Checklist đọc tài liệu trước khi triển khai công cụ

Trước khi dùng báo cáo làm tiêu chí release hoặc thảo luận về bảo đảm, hãy điền checklist sau.

### A. Tuyên bố học thuật và ngữ nghĩa

- [ ] Tài liệu định nghĩa *sound*, *complete* và *confidence* theo nghĩa nào?
- [ ] Bảo đảm dành cho **rule/thuộc tính cụ thể** nào?
- [ ] Kết luận “không có cảnh báo” có được bảo đảm hay chỉ là kết quả heuristic?
- [ ] Các trạng thái `unknown`/`timeout` được phân loại thế nào?
- [ ] Java `int` overflow, short-circuit, ngoại lệ, null, heap và mảng được mô hình tới đâu?
- [ ] Ngữ nghĩa đa luồng và Java Memory Model có được hỗ trợ cho rule liên quan không?

### B. Phạm vi kỹ thuật

- [ ] Version analyzer/rule/plugin và phiên bản Java/JDK được cố định?
- [ ] Đã resolve đầy đủ classpath, dependency và generated bytecode?
- [ ] Có class, method, file, đường dẫn hoặc severity nào bị exclude/suppress?
- [ ] Dynamic dispatch, reflection, native, framework injection có giới hạn gì?
- [ ] Library summaries/annotations nào được tin là đúng?
- [ ] Có giới hạn depth, vòng lặp, solver, memory và timeout?
- [ ] Cách công cụ phản ứng khi không hỗ trợ một cấu trúc đã được đọc rõ?

### C. Báo cáo và CI

- [ ] Scan chạy trên đúng commit/module và cấu hình dự kiến?
- [ ] Bước scan thực sự thành công, không chỉ quality gate xanh?
- [ ] Kết quả đã tách **new issues**, **existing issues**, **suppressed**, **unknown**?
- [ ] Severity và confidence đã được diễn giải đúng?
- [ ] Các cảnh báo nghiêm trọng có witness hoặc phân tích path condition?
- [ ] Một thay đổi rule hoặc version có được đo lại với baseline không?
- [ ] Những giới hạn còn tồn tại được ghi trong quyết định release?

**Mục đích checklist:** biến một cụm từ tiếp thị thành **điều kiện kiểm chứng được** đối với mã và pipeline thực tế.

## 25. Quy trình đánh giá một tuyên bố công cụ trên Java

### Bước 1: Xác định tuyên bố nguyên văn và phiên bản

Ghi đúng câu trong tài liệu, phiên bản engine/rule và ngày tài liệu có hiệu lực. Không rút gọn “sound for subset S” thành “sound for Java”.

### Bước 2: Chọn một thuộc tính có ví dụ nhỏ

Ví dụ null dereference, chia nguyên cho 0, array bounds hoặc taint source-to-sink. Đảm bảo code tối thiểu thể hiện **một câu hỏi rõ ràng**.

### Bước 3: Tạo hai mẫu đối chứng

- **Lỗi thật**: có input cụ thể gây vi phạm.
- **Cảnh báo dễ báo dư**: một đường trông nguy hiểm nhưng không khả thi.

Ví dụ với nullability:

```java
static int realNullBug(boolean enabled) {
    String value = enabled ? "ok" : null;
    return value.length(); // enabled=false gây NPE
}

static int noNullBug(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

### Bước 4: Chạy cùng classpath và chính sách scan

So sánh kết quả trên cùng phiên bản, cùng flags, cùng JDK, cùng phạm vi method và cùng ngân sách. Nếu dùng code nguồn, xác minh source/bytecode đã được compile hoặc analyzer đã nhận đúng target.

### Bước 5: Giải thích bằng mô hình

Không chỉ ghi “tool A báo, tool B không báo”. Hỏi:

- Có gộp nhánh không?
- Có hiểu `enabled=true ⇒ value!=null` không?
- Có lưu thông tin từ caller/callee không?
- Có xử lý ngoại lệ và implicit NPE không?
- Có timeout, skipped rule hoặc unknown không?

### Bước 6: Rút ra kết luận đúng phạm vi

Nếu công cụ phát hiện `realNullBug(false)` và không báo `noNullBug`, đó là dấu hiệu tích cực về hai tình huống. **Không** đủ để khẳng định nó sẽ phát hiện mọi NPE và loại mọi FP trong ứng dụng lớn.

Nếu công cụ bỏ sót `realNullBug`, cần kiểm tra rule, cấu hình, phạm vi hỗ trợ và tình trạng scan trước khi quy kết sai thuật toán. Nếu sau đó có bằng chứng mô hình đáng lẽ phải bao phủ tình huống này, mới xem xét vi phạm tuyên bố bảo đảm đã công bố.

## 26. Bài tập tự kiểm tra

### Bài 1 — Phạm vi bảo đảm

Một tài liệu giả định viết:

> “For `DIV_ZERO`, a `SAFE` status guarantees no integer divide-by-zero for resolved methods in the supported sequential bytecode model. Calls with missing bytecode are `UNKNOWN`.”

Ứng dụng có một native method không có bytecode mà kết quả được dùng làm mẫu số. Có được tuyên bố toàn ứng dụng không có chia cho 0 không? Vì sao?

### Bài 2 — Soundness và false positive

Tại điểm chia, tập thực của mẫu số là `{-1,1}`, còn công cụ dùng khoảng `[-1,1]` và báo `POSSIBLE_DIV_ZERO`. Cảnh báo này có thể là false positive không? Nó có nhất thiết chứng minh công cụ không sound theo hướng over-approximation không?

### Bài 3 — Hai định nghĩa “sound”

Hãy viết một câu mô tả:

1. Bảo đảm bao phủ mọi trạng thái thực;
2. Bảo đảm mọi cảnh báo **khẳng định có bug thật** đều có witness khả thi.

Vì sao một tài liệu dùng từ “sound” mà không định nghĩa rõ có thể gây hiểu lầm?

### Bài 4 — Đọc kết quả CI

Một dự án có 80 issue hiện hữu, baseline giữ nguyên. CI ghi “0 new High issues”, và quality gate pass. Có thể khẳng định không còn issue không? Nêu kết luận chính xác hơn.

### Bài 5 — Ngữ nghĩa `int`

```java
static boolean isWrapped(int x) {
    return x + 1 < x;
}
```

Một analyzer dùng số nguyên toán học kết luận điều kiện luôn sai. Hãy nêu một đầu vào Java bác bỏ kết luận và giải thích vì sao đây là vấn đề phạm vi ngữ nghĩa chứ không chỉ độ nhạy theo đường đi.

### Bài 6 — Normal return và ngoại lệ

```java
static int parseOrFallback(String text) {
    try {
        return Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return 9;
    }
}
```

Với `"bad"`, phương thức trả gì? Một checker không mô hình cạnh ngoại lệ có thể nói chắc phương thức luôn trả kết quả từ `parseInt` không?

### Bài 7 — False positive hay chưa đủ chứng cứ?

Một công cụ báo possible NPE. Nhóm chỉ đã chạy 100 test đều pass. Có đủ để gắn nhãn false positive không? Cần tìm loại chứng cứ nào?

### Bài 8 — Unknown và timeout

Một rule bắt đầu phân tích toàn module, rồi solver timeout ở 20 call path. Báo cáo giao diện chỉ ghi “No issues reported”. Vì sao đây không phải bằng chứng an toàn? Bạn cần kiểm tra dữ liệu/log nào?

### Bài 9 — Rule coverage và software safety

Một linter báo “No violations” đối với quy tắc tên biến. Có thể suy ra không có SQL injection không? Sự khác biệt về thuộc tính là gì?

### Bài 10 — Tuyên bố “supports Java 21”

Một thư viện dùng dynamic proxy và reflection, còn parser hỗ trợ cú pháp Java 21. Có đủ để kết luận analyzer sound đối với mọi call graph runtime không? Cần xác minh gì trong tài liệu?

### Bài 11 — Đánh giá benchmark

Một công cụ tìm đúng 30 trên 40 bug thật trong một benchmark và tạo tổng cộng 50 cảnh báo. Tính precision/recall nếu 20 cảnh báo còn lại được xác nhận là false positive. Có được dùng các tỷ lệ đó như bảo đảm cho production không?

### Bài 12 — Viết lại câu báo cáo

Hãy sửa câu sau cho đúng phạm vi:

> “Chạy static analysis xanh nên mọi service Java của chúng ta đều không có lỗi bảo mật.”

Giả sử chỉ có scanner taint chạy ở hai module, rule SQL injection được bật, và CI chỉ fail khi có issue mới mức High.

### Bài 13 — Annotation là tiền đề hay kiểm tra runtime?

Một interface được đánh dấu với annotation non-null và implementation trả `null`. Nếu công cụ tin annotation mà không phân tích implementation, kết quả “không có NPE” có hợp lệ vô điều kiện không?

### Bài 14 — Đánh giá câu “zero false positives”

Một tài liệu nói “zero false positives for confirmed findings” nhưng không định nghĩa `confirmed`. Hãy nêu ít nhất bốn thông tin phải yêu cầu trước khi dẫn lại câu này trong báo cáo kỹ thuật.

### Gợi ý đáp án

- **Bài 1:** Không. Native method thiếu bytecode nằm ngoài điều kiện đủ để có `SAFE`; theo mô hình giả định, phần phụ thuộc đó phải là `UNKNOWN`.
- **Bài 2:** Có thể là false positive vì 0 nằm trong khoảng nhưng không nằm trong tập thực. Đây vẫn là xấp xỉ trên hợp lệ do `{-1,1} ⊆ [-1,1]`.
- **Bài 3:** (1) Tập trạng thái thực là tập con của phần concretization của trạng thái trừu tượng. (2) Mỗi báo cáo khẳng định có lỗi đều có đường khả thi gây lỗi. Hai hướng bảo đảm khác nhau nên cần định nghĩa.
- **Bài 4:** Không. Chỉ biết **không có issue mới mức High làm gate thất bại** theo cấu hình đó; các issue hiện hữu và những rule/phạm vi khác vẫn cần xử lý.
- **Bài 5:** `x = Integer.MAX_VALUE` làm `x+1` tràn thành `Integer.MIN_VALUE`, nên biểu thức đúng. Ngữ nghĩa số nguyên không giới hạn không phản ánh đúng `int` Java.
- **Bài 6:** Trả `9`. Không thể kết luận chỉ dựa trên normal return của `parseInt` vì có đường ném `NumberFormatException` và chuyển tới `catch`.
- **Bài 7:** Chưa đủ. Cần chứng minh điều kiện tới dereference với giá trị null là không khả thi, hoặc tìm hợp đồng/mô hình/trace loại trừ lỗi; test hữu hạn chỉ là bằng chứng trên những đầu vào đã thử.
- **Bài 8:** Timeout tạo phạm vi chưa có kết luận. Kiểm tra trạng thái `incomplete`, số path bị bỏ, exit code thực, log solver, danh sách module/method đã xử lý và liệu scanner có trả `unknown` hay im lặng.
- **Bài 9:** Không. Rule tên biến kiểm tra convention, không kiểm tra luồng source-to-SQL-sink.
- **Bài 10:** Không. Hỗ trợ parser không có nghĩa đã giải được dynamic proxy/reflection và các runtime target. Cần kiểm tra call graph/model/library/runtime support.
- **Bài 11:** `Precision = 30/50 = 60%`; `Recall = 30/40 = 75%`. Chỉ đúng với benchmark và định nghĩa đã dùng, không phải bảo đảm tổng quát cho production.
- **Bài 12:** “CI đã pass quality gate cho hai module được scan; không có issue SQL injection mới mức High khiến gate thất bại theo scanner/config hiện tại. Kết quả này không chứng minh toàn bộ service Java không có lỗ hổng.”
- **Bài 13:** Không. Kết luận phụ thuộc việc annotation được tuân thủ. Một implementation vi phạm tiền đề làm bảo đảm dựa trên tiền đề không còn áp dụng.
- **Bài 14:** Cần biết rule nào được coi là `confirmed`, thế nào là TP/FP, cách tạo witness, phạm vi mã/ngữ nghĩa, unsupported cases/unknown, phiên bản và cách kiểm chứng thực nghiệm/lý thuyết.

## 27. Tổng kết: kết luận chính xác đáng tin hơn khẩu hiệu

- **Bảo đảm công cụ luôn có phạm vi:** property, tập mã, ngữ nghĩa Java, giả định, thư viện, cấu hình và trạng thái hoàn tất.
- **Soundness không tự có nghĩa “không báo giả”.** Với phân tích over-approximation sound, mô hình có thể bao phủ thêm trạng thái không khả thi; cảnh báo *possible* vẫn có thể là false positive.
- **Completeness, precision và recall không thay thế nhau.** Không báo giả và không bỏ sót lỗi là hai tiêu chí khác nhau; benchmark chỉ cho bằng chứng theo dữ liệu đo.
- **Kết quả `SAFE` chỉ mạnh khi có cam kết logic tương ứng và mọi tiền điều kiện thỏa.** `UNKNOWN`, timeout hoặc phần không được quét phải được giữ là chưa có kết luận.
- **Không có cảnh báo không có nghĩa không có bug.** Scanner có thể chỉ kiểm tra một số rule, bỏ qua mã/thư viện, dùng heuristic hoặc không mô hình hóa reflection/concurrency.
- **Java semantics là thiết yếu:** overflow, null, mảng, exception, dynamic dispatch, heap và môi trường runtime ảnh hưởng tính đúng của kết luận.
- **CI xanh là đạt chính sách gate hiện tại**, không phải chứng minh mọi hành vi production an toàn.
- **Khi đọc tài liệu, hãy tìm câu định lượng và điều kiện loại trừ**. Khi báo cáo, ghi đúng rule, version, scope, assumptions, trạng thái phân tích và giới hạn chưa được giải quyết.

**Thuật ngữ cần nhớ:** static analysis guarantee, scope, soundness, completeness, over-approximation, under-approximation, false positive, false negative, precision, recall, path feasibility, witness, proof status, unknown, timeout, closed-world assumption, library summary, classpath, exceptional control flow, quality gate, baseline, suppression, unsupported behavior.

**Định hướng tham khảo:** Các khái niệm soundness và xấp xỉ nằm trong lý thuyết diễn giải trừu tượng; ngữ nghĩa của Java có thể đối chiếu với *Java Language Specification*. Khi áp dụng cho một sản phẩm thực tế, phải sử dụng **tài liệu chính thức của đúng phiên bản engine, từng rule và cấu hình đang chạy**. Các tuyên bố sản phẩm, rule ID, trace và chất lượng benchmark trong bài là **ví dụ giả định phục vụ giảng dạy**, không phải xác nhận bảo đảm của một công cụ thương mại cụ thể.
