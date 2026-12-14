# CPD và ranh giới giữa mã trùng với tương đương về hành vi

## 1. Hai phương thức giống nhau có chắc làm cùng một việc?

Trong một codebase Java lớn, chúng ta thường bắt gặp những đoạn `if/else`, vòng lặp, xử lý DTO, ghi log hoặc truy vấn dữ liệu được **sao chép và chỉnh sửa** ở nhiều lớp. Sự trùng lặp có thể khiến lỗi được sửa ở một nơi nhưng tồn tại ở nơi khác, làm code khó bảo trì và tạo cơ hội để công cụ phát hiện mã trùng lặp (*duplicate-code detection*) giúp người review.

Một công cụ phổ biến cho nhiệm vụ này là **CPD (Copy/Paste Detector)** trong hệ sinh thái **PMD**. CPD tìm **những chuỗi token mã nguồn trùng hoặc giống nhau theo quy tắc chuẩn hóa đã cấu hình**. Tuy nhiên, nó **không phải** bộ chứng minh hai đoạn Java thực hiện cùng một hành vi cho mọi đầu vào. Ngược lại, hai thuật toán có cùng kết quả nghiệp vụ có thể được viết bằng những cấu trúc khác nhau đến mức CPD không khớp chúng.

**Câu hỏi của bài học:** Khi CPD báo hai đoạn giống nhau, ta biết chắc điều gì? Khi CPD không báo gì, liệu hai đoạn có khác hành vi? Và khi nào việc gom code lặp vào một hàm chung là an toàn?

Bài **CPD và ranh giới giữa mã trùng với tương đương về hành vi** thuộc chương **Công cụ Java** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Chúng ta kết nối kỹ thuật đối sánh token của CPD với kiến thức về **AST, CFG, luồng dữ liệu, kiểu Java, bytecode, diễn giải trừu tượng và giới hạn phân tích tĩnh** để đọc đúng cảnh báo, nhận diện false positive/false negative theo mục tiêu và tích hợp kiểm tra vào IDE, build, CI.

Sau bài này, bạn có thể:

- Giải thích CPD nhận diện lặp lại ở **tầng biểu diễn nào** và ý nghĩa của ngưỡng token.
- Phân biệt các dạng *code clone* thường được gọi là Type 1, Type 2, Type 3, Type 4 với **tương đương hành vi**.
- Nhận diện các phản ví dụ Java liên quan tới **binding, overload, trạng thái đối tượng, side effects, ngoại lệ, `null`, tính toán số nguyên và đồng thời**.
- Thiết kế phép thử đối chứng để tránh **báo nhiễu** hoặc **bỏ sót kiểu trùng lặp ngoài khả năng công cụ**, không đánh đồng chúng với lỗi bảo mật.
- Ra quyết định **giữ nguyên, trích xuất hàm chung hoặc tách abstraction** dựa trên ngữ nghĩa và khả năng bảo trì, không chỉ theo phần trăm code giống nhau.

> **Phạm vi công cụ:** tên tùy chọn CLI, đầu ra, chế độ chuẩn hóa và phạm vi hỗ trợ có thể khác giữa các phiên bản PMD/CPD. Những cấu hình và report được ghi rõ là *minh họa* không phải câu lệnh của một phiên bản cụ thể. Khi triển khai, phải đối chiếu tài liệu và `--help` của phiên bản CPD đã cài đặt.

## 2. Ba mệnh đề dễ bị đánh đồng

Xét ba phát biểu khác nhau:

1. **Trùng văn bản:** hai vùng source chứa cùng những ký tự (có thể bỏ qua khác biệt về khoảng trắng/line endings nếu công cụ chọn như vậy).
2. **Trùng token:** sau lexical analysis và có thể chuẩn hóa, hai vùng có cùng chuỗi token theo điều kiện khớp của detector.
3. **Tương đương hành vi:** dưới một **phạm vi quan sát và tập trạng thái đầu vào đã xác định**, hai đoạn tạo cùng các kết quả và tác dụng phụ liên quan; phạm vi có thể bao gồm return value, ngoại lệ, I/O, heap, đồng thời và kết thúc.

Ba mệnh đề **không tương đương**. Chuỗi token trùng trong hai ngữ cảnh kiểu/binding khác nhau chưa chứng minh hành vi giống nhau; hai chương trình tính cùng một hàm toán học cũng không cần có chuỗi token trùng.

### 2.1. Minh họa nhanh: khác chữ nhưng cùng kết quả

```java
static int maximumA(int a, int b) {
    return a >= b ? a : b;
}

static int maximumB(int a, int b) {
    return Math.max(a, b);
}
```

Đối với **hai tham số kiểu `int`** và thuộc tính quan sát **giá trị `int` trả về khi lời gọi kết thúc**, hai phương thức trên cho kết quả như nhau. Nhưng token body của chúng khác đáng kể, nên CPD dựa trên chuỗi token **không có nghĩa vụ** nhận diện chúng là clone. Đây là ví dụ **tương đương về một thuộc tính hành vi** nhưng không phải copy/paste về cú pháp.

### 2.2. Minh họa ngược: cùng biểu thức, khác bối cảnh

```java
interface Reader {
    int read();
}

static int sumTwoReads(Reader reader) {
    return reader.read() + reader.read();
}
```

Từng token của thân hàm trên không thay đổi khi `reader` tham chiếu các implementation khác nhau. Nhưng một implementation có thể trả `2` mãi mãi, còn implementation khác tăng bộ đếm sau mỗi lần `read()`. Giá trị cuối cùng phụ thuộc **dynamic dispatch và side effects**, chứ không chỉ vào câu chữ của phép cộng. Nếu hai lớp đều có body `return reader.read() + reader.read();` nhưng field `reader` được gán implementation khác nhau, **trùng body** không chứng minh **hai phương thức trong toàn bộ chương trình tương đương**.

### 2.3. Tương đương phải phát biểu theo phạm vi

| Thuộc tính quan sát | Câu hỏi | Vì sao quan trọng? |
| --- | --- | --- |
| Giá trị trả về | Hai hàm trả cùng giá trị với mọi input hợp lệ không? | Refactor có thể phá đầu ra nghiệp vụ. |
| Ngoại lệ | Có ném cùng loại ngoại lệ trong cùng điều kiện không? | Guard hoặc API gọi khác có thể đổi contract. |
| Heap/side effects | Có ghi cùng các trường, collection, database không? | Thay một hàm tưởng giống có thể đổi trạng thái. |
| Thứ tự I/O | Có giữ thứ tự log, event, request, transaction không? | Bảo toàn return value chưa đủ. |
| Đồng thời | Các interleaving quan sát được có tương đương không? | Cache và synchronized/volatile có thể làm khác. |
| Kết thúc/hiệu năng | Có luôn kết thúc, có cùng giới hạn tài nguyên không? | Một implementation lặp vô hạn vẫn có thể viết giống ở vài dòng đầu. |

Trong bài, khi dùng từ **"tương đương"**, cần hiểu đó là **tương đương trong các giả định được phát biểu**, không phải chứng minh tổng quát mọi hành vi Java. Vấn đề chứng minh tương đương chương trình tổng quát có những giới hạn lý thuyết và thực tiễn mà CPD không giải quyết.

## 3. Các loại code clone và phạm vi mà CPD có thể nhận diện

Một cách phân loại thường được dùng trong nghiên cứu và thực hành code-clone detection gồm bốn loại:

| Loại clone | Quan hệ giữa các đoạn mã | Ví dụ Java | CPD dựa trên token |
| --- | --- | --- | --- |
| **Type 1** | Giống nhau ngoại trừ định dạng, khoảng trắng, comment. | Hai thân `if` được copy rồi đổi xuống dòng. | Thường là dạng dễ phát hiện sau lexical analysis. |
| **Type 2** | Có thêm khác biệt về tên biến, định danh, literal, kiểu theo định nghĩa clone đang dùng. | `int total = base + fee;` và `int sum = amount + tax;`. | Có thể phát hiện **một phần** nếu cấu hình chuẩn hóa phù hợp; không mặc định mọi trường hợp. |
| **Type 3** | Mã tương tự nhưng đã thêm/xóa/sửa statement, có khoảng trống (*near-miss/gapped clone*). | Copy hàm rồi thêm một guard ở giữa. | Đối sánh **chuỗi liên tiếp** có thể tìm các vùng chung, không tự nối thành một clone có gap. |
| **Type 4** | Ngữ nghĩa/hành vi tương tự hoặc tương đương nhưng cú pháp khác nhiều. | `Math.max` so với điều kiện ba ngôi. | CPD token-based **không nhằm chứng minh/nhận diện đầy đủ** loại này. |

**Lưu ý:** các định nghĩa Type 1–4 có biến thể giữa công trình nghiên cứu và sản phẩm. Không nên diễn giải rằng "CPD hỗ trợ hoàn toàn Type 1 và Type 2, không bao giờ thấy Type 3"; một đoạn Type 3 có thể chứa **nhiều chuỗi token dài trùng** mà CPD vẫn báo, dù nó không nhận diện toàn bộ phép biến đổi semantic.

### 3.1. Type 1: khác format không nhất thiết khác token

```java
static int addA(int x, int y) {
    return x + y;
}

static int addB(int x,int y){return x+y;}
```

Hai hàm khác **tên method** (`addA`, `addB`), nên nếu detector **không chuẩn hóa định danh** và so cả chữ ký thì toàn đoạn không trùng token hoàn toàn. Nhưng **thân hàm** là chuỗi token như nhau sau bước lexical analysis. Khi phạm vi đối sánh đủ dài so với ngưỡng, CPD có thể phát hiện vùng thân trùng; với đoạn ngắn này, **ngưỡng tối thiểu cao sẽ không báo**, dù rõ ràng code có copy/paste.

Vì vậy **"không có CPD finding" không có nghĩa "không có dòng nào giống"**; nó có thể chỉ có nghĩa không có **chuỗi token đủ dài** đáp ứng tiêu chí công cụ.

### 3.2. Type 2: đổi tên có thể che hoặc làm lộ clone

```java
static int computeBill(int price, int fee) {
    int total = price + fee;
    return total;
}

static int computeCharge(int amount, int tax) {
    int result = amount + tax;
    return result;
}
```

Nếu giữ nguyên token định danh, nhiều đoạn khác chữ. Nếu analyzer chuẩn hóa **identifiers**, hai thân có thể khớp hơn. Nhưng chuẩn hóa tên có thể đánh đồng các biểu thức có **ràng buộc giá trị và side effects khác nhau**; đó chỉ là lựa chọn *matching*, không phải phép chứng minh hai phương thức tương đương.

### 3.3. Type 3: một guard làm thay đổi độ dài vùng trùng

```java
static String cleanA(String raw) {
    String text = raw.trim();
    return text.toLowerCase(java.util.Locale.ROOT);
}

static String cleanB(String raw) {
    if (raw == null) return "";
    String text = raw.trim();
    return text.toLowerCase(java.util.Locale.ROOT);
}
```

Hai hàm chia sẻ hai statement cuối, nhưng `cleanB(null)` trả `""`, còn `cleanA(null)` ném NPE. Nếu CPD chỉ báo **phần chuỗi token chung** và người đọc refactor xóa guard để "đồng nhất code", họ có thể tạo lỗi thật. Nếu ngưỡng token vượt phần chung, CPD có thể **không báo**, dù rõ ràng có nguồn gốc sao chép.

### 3.4. Type 4: hành vi giống nhưng chuỗi token khác

```java
static boolean isEvenA(int x) {
    return x % 2 == 0;
}

static boolean isEvenB(int x) {
    return (x & 1) == 0;
}
```

Với **mọi `int` Java**, cả hai trả `true` cho số chẵn và `false` cho số lẻ, kể cả số âm. Nhưng cú pháp tính modulo và bitwise khác nhau. CPD không phải công cụ khẳng định hai hàm này tương đương; muốn chứng minh một thuộc tính hành vi, cần lập luận ngữ nghĩa hoặc công cụ chuyên biệt.

## 4. CPD hoạt động ở tầng nào của pipeline phân tích tĩnh?

Về mặt khái niệm, một detector theo token có những bước sau:

```mermaid
flowchart TD
    A["Chọn file Java theo scope"] --> B["Lexing: chuỗi token có vị trí nguồn"]
    B --> C["Chuẩn hóa tùy chọn: tên/literal/metadata"]
    C --> D["Tìm các đoạn token trùng đủ ngưỡng"]
    D --> E["Nhóm vùng trùng và gắn file/line"]
    E --> F["CPD report: nơi trùng, số token, đoạn nguồn"]
    F --> G["Review: có cần refactor? có cùng ngữ nghĩa?"]
```

Đây là **sơ đồ giải thích vai trò**, không cam kết thuật toán nội bộ của mọi phiên bản CPD. Công cụ có thể dùng những cấu trúc và tối ưu khác nhau để đối sánh hiệu quả; điều quan trọng với người đọc report là **chuỗi token và các quy tắc chuẩn hóa** quyết định mẫu trùng, không phải một chứng minh đẳng thức hành vi trên toàn chương trình.

### 4.1. Token là gì?

Với source:

```java
int total = price + fee;
```

Lexer có thể tạo chuỗi khái niệm:

```text
KEYWORD(int), IDENT(total), OP(=), IDENT(price), OP(+), IDENT(fee), SEMI(;)
```

Khoảng trắng và nhiều loại comment thường không thuộc chuỗi token được so sánh như token code. Cách xử lý **literal**, identifier, annotation, ký tự escape và lexical errors phụ thuộc **Java lexer và tùy chọn đang dùng**. Không nên đồng nhất token count với **số dòng**, **số statement**, **AST node** hoặc **độ phức tạp thuật toán**.

### 4.2. Các thành phần CPD cần có trong báo cáo

Một finding duplicate thông thường có thể gồm **độ dài trùng tính bằng token**, **danh sách vị trí file/dòng/cột** và **đoạn source chung**. Có trường hợp một chuỗi xuất hiện ở ba file; không nên tự xem đó là ba lỗi runtime độc lập. Một report duplicate mô tả **bằng chứng về biểu diễn mã**, còn trách nhiệm người review là xác định liệu có **nợ bảo trì** đáng sửa không.

### 4.3. Chức năng CPD khác gì AST, CFG và data-flow analyzer?

| Kỹ thuật | Đối tượng phân tích | Loại câu hỏi thường trả lời |
| --- | --- | --- |
| **CPD/token clone detector** | Chuỗi token các vùng source. | Hai vùng code giống nhau vượt ngưỡng? |
| **AST-based rules** | Cây cú pháp, construct, tên/kiểu nếu được phân giải. | Có pattern hoặc cấu trúc đáng chú ý? |
| **CFG/reachability** | Các nhánh có thể chuyển điều khiển. | Đường tới statement có thể đi qua cạnh nào? |
| **Data flow/abstract interpretation** | Trạng thái, giá trị, taint, nullness, join. | Một giá trị có thể `null` hoặc đi tới sink không? |
| **Symbolic execution/solver** | Path constraints và trạng thái tượng trưng. | Có input witness làm lỗi xảy ra theo mô hình không? |
| **Semantic equivalence checking** | Ngữ nghĩa chương trình/thuộc tính quan sát, giả định. | Hai chương trình có tương đương với phạm vi định nghĩa không? |

Một bộ công cụ có thể **tích hợp nhiều kỹ thuật** trong một pipeline, nhưng không nên coi CPD là bộ rule tự chứng minh null safety, phát hiện SQL injection hoặc hiểu tất cả lời gọi đa hình. Nếu thấy hai đoạn SQL giống nhau trong CPD, đó mới là tín hiệu **review**, chưa phải bằng chứng có lỗ hổng bảo mật.

## 5. Cùng token nhưng khác ngữ nghĩa: phản ví dụ Java đầu tiên

Sự khác nhau giữa **chữ viết của method** và **binding mà compiler xác định** là một ranh giới đặc biệt quan trọng khi đọc CPD.

### 5.1. Hai thân `compute()` trùng token, nhưng `reader` khác lớp

```java
class FixedReader {
    int read() { return 2; }
}

class CounterReader {
    private int counter;
    int read() { return ++counter; }
}

class FixedReport {
    private final FixedReader reader = new FixedReader();

    int compute() {
        int first = reader.read();
        int second = reader.read();
        return first + second;
    }
}

class CounterReport {
    private final CounterReader reader = new CounterReader();

    int compute() {
        int first = reader.read();
        int second = reader.read();
        return first + second;
    }
}
```

Hai thân method `compute()` từ dấu `{` tới `}` **trùng token hoàn toàn**. Tuy nhiên:

```text
new FixedReport().compute()   -> 2 + 2 = 4
new CounterReport().compute() -> 1 + 2 = 3
```

Với `CounterReader`, mỗi lần `read()` còn **thay đổi trạng thái `counter`**; với `FixedReader`, không có hiệu ứng đó. Việc CPD có phát hiện vùng này hay không còn phụ thuộc **ngưỡng token và phạm vi match**, nhưng kể cả khi phát hiện chính xác, CPD **không chứng minh** hai method có thể thay thế lẫn nhau.

**Lập luận đúng:** phải phân giải `reader` tới field/kiểu tương ứng, xét implementation của `read()` và side effects. Đây là vai trò của **name/type resolution, call graph và phân tích hiệu ứng**, không phải nhiệm vụ nhận diện token copy-paste của CPD.

### 5.2. Một lời gọi tên giống nhau có thể chọn overload khác

```java
class TextPrinter {
    String convert(String text) { return text; }
}

class NumberPrinter {
    String convert(int number) { return Integer.toString(number); }
}
```

Nếu hai thân caller đều chứa chuỗi `return printer.convert(value);` nhưng kiểu tĩnh của `printer` hoặc `value` khác nhau, **compile-time overload resolution** có thể chọn method khác. Ngay cả khi text y hệt, method được gọi khác có thể trả giá trị, ném ngoại lệ hoặc thực hiện tác dụng phụ khác nhau.

Khác biệt này còn có thể xuất hiện với **generics, bridge methods, overridden methods, autoboxing và varargs**. Nếu chỉ nhìn chuỗi token của một lời gọi, không thể xác định đầy đủ ngữ nghĩa liên thủ tục.

### 5.3. Cùng `==` nhưng kiểu tham chiếu khác với primitive

```java
static boolean sameNumber(int left, int right) {
    return left == right;
}

static boolean sameReference(String left, String right) {
    return left == right;
}
```

Biểu thức `left == right` trùng token. Với `int`, `==` so sánh **giá trị số**; với hai `String` tham chiếu, `==` so sánh **đồng nhất tham chiếu**, không phải so sánh nội dung ký tự. `new String("hi")` và một `String` khác cùng nội dung có thể cho `false` khi dùng `==`.

Nếu một refactor đưa cả hai đoạn vào abstraction chung mà không xét type semantics, nó có thể làm sai logic. CPD không xác nhận ngữ nghĩa của toán tử Java sau khi symbol/type binding.

### 5.4. Annotation hoặc contract khác có thể đổi điều kiện hợp lệ

Một method có hợp đồng `@NonNull` hoặc validator thực sự được kích hoạt có thể được gọi trong một phạm vi mà input đã được kiểm tra; method khác với thân code giống hệt có thể nhận input trực tiếp từ mạng. **Trùng thân method** không nói hai entry points có cùng tiền điều kiện hay không. Nếu annotation chỉ là metadata và không có checker/guard, cũng không được tự coi đó là bảo đảm runtime.

## 6. Khác token nhưng có thể tương đương hành vi

Chiều ngược lại cũng quan trọng: CPD có thể **không báo** hai implementation tính cùng kết quả.

### 6.1. `if/else` và phương thức thư viện

```java
static int maxByBranch(int a, int b) {
    if (a >= b) return a;
    return b;
}

static int maxByLibrary(int a, int b) {
    return Math.max(a, b);
}
```

Với **đầu vào `int`**, hai phiên bản trả cùng giá trị. Tuy nhiên việc một method được gọi (`Math.max`) thay vì code nhánh tại callsite có thể thay đổi **đường stack trace khi gỡ lỗi** hoặc các khía cạnh không nằm trong thuộc tính quan sát được chọn. Chứng minh *tương đương giá trị trả về* **không mặc định** là chứng minh mọi hành vi của toàn chương trình tương đương trong mọi bối cảnh.

### 6.2. Vòng lặp và `Arrays.stream(...).sum()`

```java
static int sumLoop(int[] values) {
    int sum = 0;
    for (int value : values) {
        sum += value;
    }
    return sum;
}

static int sumStream(int[] values) {
    return java.util.Arrays.stream(values).sum();
}
```

Trong phạm vi **mảng `int[]` không `null`, không bị luồng khác sửa trong lúc tính**, và quan sát **giá trị tổng Java `int`**, hai method đều tính tổng các phần tử. Phép cộng `int` có thể tràn theo quy tắc Java; việc đảo thứ tự các phép cộng của **toán tử cộng `int`** vẫn cho cùng kết quả modulo (2^{32}). Nhưng không được tự nâng tuyên bố đó thành *tương đương mọi hành vi* nếu `values` là `null`, có tranh chấp đồng thời, yêu cầu quan sát hiệu năng, hoặc method có side effects trong pipeline khác.

CPD có thể chỉ thấy vài token rời rạc, không có chuỗi chung đủ dài; nó không được thiết kế để kết luận hai thuật toán này giống nhau.

### 6.3. Vòng lặp tìm phần tử và API thư viện

```java
static boolean containsLoop(java.util.List<String> values, String wanted) {
    for (String value : values) {
        if (java.util.Objects.equals(value, wanted)) return true;
    }
    return false;
}

static boolean containsLibrary(java.util.List<String> values, String wanted) {
    return values.contains(wanted);
}
```

Hai method **không được tự khẳng định tương đương cho mọi `List` tùy chỉnh**: `List.contains` có thể được override với hành vi riêng, và `iterator()` có thể có hiệu ứng/ngoại lệ khác `contains`. Với một `ArrayList` thông thường không bị thay đổi đồng thời và phù hợp hợp đồng của `List`, kết quả membership thường tương ứng. Phản ví dụ này dạy một nguyên tắc quan trọng: **tương đương phụ thuộc API contract và tập implementation**, không chỉ vào ý định tên method.

### 6.4. Không thể thay CPD bằng vài test input rồi gọi là chứng minh

Chạy `maxByBranch(3,5)` và `maxByLibrary(3,5)` cho cùng đáp án chỉ cho thấy **một trường hợp**. Với không gian `int` hữu hạn nhưng lớn, một phép thử vài giá trị không chứng minh tương đương tổng quát. Đối với hai method rất đơn giản, ta có thể lập luận theo phân trường hợp `a >= b` và `a < b`; đối với chương trình lớn có heap, exception, I/O và concurrency, chứng minh tương đương có thể khó hoặc bất khả thi trong mô hình tổng quát.

**Không nên đánh giá chất lượng CPD bằng tiêu chí "phải tìm mọi cặp code tương đương hành vi"**: đó không phải mục tiêu của công cụ token-based.

## 7. Những khác biệt ngữ nghĩa nhỏ mà refactor dễ bỏ qua

### 7.1. Thứ tự đánh giá biểu thức và side effects

Java quy định **thứ tự đánh giá toán hạng từ trái sang phải**. Ngay cả với một phép toán có tính giao hoán trong toán học, hai biểu thức hoán đổi lời gọi có side effects có thể tạo hành vi khác.

```java
class Counter {
    private int value;

    int next() { return ++value; }

    int leftFirst() {
        return next() * 10 + next();
    }

    int rightFirst() {
        return next() + next() * 10;
    }
}
```

Trên **hai instance mới** với `value = 0`, `leftFirst()` trả `1 * 10 + 2 = 12`, còn `rightFirst()` trả `1 + 2 * 10 = 21`. Thân hàm khá giống về token, nhưng **hệ số gắn với lần gọi thứ nhất/thứ hai** khác nhau. Không thể refactor bằng quy tắc hoán vị đại số mà bỏ qua side effects.

### 7.2. `&&` khác `&` trên boolean

```java
static boolean safeGuard(String s) {
    return s != null && s.length() > 0;
}

static boolean unsafeGuard(String s) {
    return s != null & s.length() > 0;
}
```

Với `s == null`, method đầu trả `false` do **short-circuit**, method sau có thể ném NPE vì `&` trên boolean đánh giá cả hai vế. Một detector coi hai vùng chỉ khác **một token toán tử** là clone không thể tự khẳng định hành vi giống nhau. Nếu người viết refactor thay `&` bằng `&&` hoặc ngược lại, cần phân tích đúng ngữ nghĩa.

### 7.3. Thứ tự validate và dereference

```java
static int before(String input) {
    java.util.Objects.requireNonNull(input, "input");
    return input.length();
}

static int after(String input) {
    int length = input.length();
    java.util.Objects.requireNonNull(input, "input");
    return length;
}
```

Với `input == null`, cả hai có thể ném NPE nhưng **tại những vị trí khác nhau** và với thông điệp/stack trace khác nhau. Một rule kiểm tra **dereference đã được bảo vệ** đánh giá chúng khác nhau. Không nên trích xuất "đoạn validate chung" mà thay đổi vị trí guard nếu contract yêu cầu fail-fast với thông điệp cụ thể.

### 7.4. Overflow, chia số nguyên và chuyển kiểu

```java
static int avgA(int a, int b) {
    return (a + b) / 2;
}

static int avgB(int a, int b) {
    return a + (b - a) / 2;
}
```

Hai expression đều có vẻ tính **trung bình**, nhưng **không tương đương cho mọi `int` Java**. Với `a = Integer.MAX_VALUE`, `b = Integer.MAX_VALUE`, `avgA` bị tràn phép cộng trước chia và trả kết quả khác `avgB`. Thậm chí `avgB` cũng có thể gặp overflow ở phép trừ với cặp giá trị khác. Mô hình số nguyên toán học bỏ qua tràn sẽ dẫn tới kết luận sai về tương đương Java.

**Lưu ý:** ví dụ không nhằm đề xuất một implementation tính average an toàn tổng quát; nó chứng minh yêu cầu xét **overflow và thứ tự phép toán** khi đánh giá clone/refactor.

### 7.5. `null`, autounboxing và overload

```java
static int countPrimitive(int x) { return x + 1; }
static int countBoxed(Integer x) { return x + 1; }
```

Với giá trị `Integer` khác `null`, hai phiên bản thường trả cùng kết quả tính toán. Nhưng `countBoxed(null)` ném NPE do **unboxing**, còn `countPrimitive` không thể nhận giá trị `null` ở kiểu tham số. **Chữ viết thân hàm trùng token** không cho phép bỏ qua khác biệt về miền đầu vào và hành vi lỗi.

### 7.6. Concurrency, synchronized và trạng thái chia sẻ

```java
class Accumulator {
    private int count;

    synchronized int addSynchronized() { return ++count; }
    int addUnsynchronized() { return ++count; }
}
```

Biểu thức `return ++count;` trùng token, nhưng **synchronization** làm thay đổi tập hành vi quan sát được khi nhiều luồng truy cập. Không được trích xuất một helper không đồng bộ rồi gọi từ cả hai method mà không kiểm tra **lock, visibility và atomicity**. CPD không thực hiện chứng minh tương đương theo **Java Memory Model**.

## 8. Chuẩn hóa token: tăng độ bao phủ nhưng cũng tăng nhiễu

CPD có thể cung cấp các cách cấu hình để **bỏ qua hoặc chuẩn hóa một số yếu tố của token stream**; tên và hành vi chính xác cần đối chiếu với phiên bản công cụ. Về mặt nguyên lý, mỗi lần bỏ một khác biệt sẽ **mở rộng tập ứng viên clone**, nhưng cũng có thể làm nhiều đoạn không cùng ý nghĩa trông giống nhau.

### 8.1. Bỏ khác biệt tên định danh

```java
static int finalPrice(int price, int tax) {
    int total = price + tax;
    return total;
}

static int finalAmount(int amount, int fee) {
    int result = amount + fee;
    return result;
}
```

Một cấu hình **ignore identifiers** có thể làm hai đoạn giống nhau hơn sau chuẩn hóa. Điều này giúp phát hiện copy/paste đổi tên biến hàng loạt. Tuy nhiên, hai định danh khác có thể có **hợp đồng, alias hoặc đối tượng được liên kết khác nhau**. Phát hiện clone là một **gợi ý review**, không phải phán quyết rằng các tên có thể đổi chéo tùy ý.

### 8.2. Bỏ khác biệt literal

```java
static boolean isAdult(int age) {
    return age >= 18;
}

static boolean isSenior(int age) {
    return age >= 65;
}
```

Nếu detector chuẩn hóa **numeric literals**, hai thân chỉ khác `18` và `65` có thể được coi là giống. Nhưng `isAdult(30)` trả `true`, `isSenior(30)` trả `false`. Hai mốc này có thể đại diện **quy tắc nghiệp vụ riêng**; việc khớp token sau chuẩn hóa literal **không cho phép tự gộp thành một chính sách duy nhất**.

Một extraction an toàn có thể chỉ chia sẻ một helper **có tham số ngưỡng rõ ràng** trong trường hợp cả hai thực sự cùng loại quy tắc; đôi khi hai hành vi **nên tách riêng** để có thể thay đổi độc lập.

### 8.3. Bỏ annotation hoặc comment

Comment thường không thay đổi Java runtime semantics, nhưng có thể chứa **tài liệu contract, suppression, metadata dành cho tool** hoặc dấu hiệu ownership. Annotation có thể được compiler, annotation processor hoặc framework đọc để ảnh hưởng **generated code, validation, dependency injection hay quyền truy cập**. Vì vậy, nếu một chế độ so khớp **bỏ annotation**, nó tăng khả năng tìm đoạn source trùng, chứ **không chứng minh annotation bị bỏ là vô nghĩa về hành vi**.

Ví dụ minh họa:

```java
// Hai phương thức cùng thân, nhưng cấu hình bên ngoài có thể khác.
@Transactional
void saveOrder(Order order) {
    repository.save(order);
}

void saveOrderWithoutAdvice(Order order) {
    repository.save(order);
}
```

`@Transactional`, `Order`, `repository` ở đây đại diện API/framework **không thuộc JDK thuần**. Nếu có transaction interceptor thực sự chạy cho method đầu, các phương thức **có thể khác hành vi** khi xảy ra lỗi, rollback, lock hoặc kết hợp nhiều thao tác. CPD nhìn body giống nhau không xác nhận AOP behavior giống nhau; đồng thời **sự hiện diện của annotation cũng chưa đủ** để kết luận interceptor chắc chắn chạy trên mọi đường (ví dụ self-invocation trong proxy-based AOP).

### 8.4. Chế độ chuẩn hóa càng mạnh càng cần review ngữ cảnh

| Lựa chọn so khớp | Lợi ích phát hiện | Rủi ro nhầm lẫn cần kiểm tra |
| --- | --- | --- |
| Giữ identifier và literal | Ít kết quả khớp lỏng. | Bỏ sót copy/paste đổi tên hoặc thay hằng. |
| Chuẩn hóa identifier | Tìm được những đoạn đổi tên đồng loạt. | Hai biến trùng vị trí token nhưng có binding khác. |
| Chuẩn hóa literal | Nhìn ra mẫu code dùng các giá trị khác. | Hằng đại diện quy tắc nghiệp vụ khác nhau. |
| Bỏ annotation | Nhận ra body tương tự dù metadata khác. | Framework/compiler behaviors có thể khác nhau. |
| Giảm ngưỡng token | Phát hiện đoạn ngắn hơn. | Nhiều boilerplate, getter, cấu trúc phổ biến lặp lại. |
| Tăng ngưỡng token | Tập trung vào đoạn lặp dài. | Bỏ qua bản sao ngắn nhưng quan trọng. |

Không phải mọi tùy chọn trong bảng đều có cùng tên hoặc có mặt trong mọi phiên bản CPD. Mục đích của bảng là **hiểu đánh đổi kỹ thuật** để đọc và kiểm thử một cấu hình cụ thể.

## 9. Ngưỡng token và cách diễn giải báo cáo CPD

### 9.1. Ngưỡng không phải số dòng

Giả sử công cụ được đặt **ngưỡng tối thiểu (M) token**. Một vùng code chỉ có 12 token sau lexer thường **không được báo là duplicate** nếu yêu cầu tối thiểu lớn hơn độ dài vùng ấy; thêm khoảng trắng hoặc chuyển từ một dòng thành năm dòng **không tự tạo thêm token code**.

Nếu hạ ngưỡng từ 100 xuống 30 token trong một tập Java lớn, có thể xuất hiện rất nhiều kết quả liên quan tới `if`, `try/catch`, validation và các idiom ngắn. Nếu tăng từ 30 lên 100 token, nhiều vùng sao chép ngắn biến mất khỏi report. Đây là **thay đổi khả năng phát hiện theo tiêu chí trùng lặp**, không chứng minh code mới tốt hơn hay ít lỗi hơn.

### 9.2. Ví dụ report mang tính minh họa

```text
CPD DUPLICATION (illustrative, not a specific tool output)
Token span: 84
Occurrences: 2
  src/main/java/example/InvoiceService.java:40
  src/main/java/example/ReceiptService.java:76
Preview: validation + lookup + result construction
```

Ý nghĩa chắc chắn nhất: **theo chính sách tokenization và matching đã cấu hình**, có một vùng dài 84 token được công cụ ghép ở hai vị trí. Nó **không nói** rằng 84 token đó chứa bug, nên bị xóa, hoặc hai method có cùng hợp đồng runtime.

### 9.3. Một nhóm clone không nhất thiết là nhiều bug

Nếu chuỗi token xuất hiện ở ba vị trí, detector có thể hiển thị một **nhóm với ba occurrences**, hoặc các tổ hợp cặp tùy report. Đừng chuyển số occurrence trực tiếp thành số **lỗ hổng**, **tác vụ refactor bắt buộc** hoặc **độ nghiêm trọng security**. Có khi ba bản sao được tạo ra để phục vụ các hệ thống độc lập; có khi chỉ một utility chung giải quyết được.

### 9.4. Tại sao số dòng duplicate không nên dùng làm điểm chất lượng duy nhất?

- Đổi token normalization hoặc ngưỡng có thể làm số lượng vùng trùng tăng/giảm **mà không sửa source**.
- Di chuyển code sang generated source hoặc thay đổi include/exclude paths làm **phạm vi mẫu khác**.
- Tách hàm chung có thể giảm duplicate nhưng tăng **coupling** hoặc che sự khác nhau của hai domain.
- Một vùng lặp ngắn chứa **lỗi bảo mật** có thể rất đáng chú ý dù không đạt ngưỡng CPD.
- Một vùng dài toàn code sinh tự động có thể không đáng ưu tiên refactor thủ công.

Khi theo dõi xu hướng trong CI, nên lưu **phiên bản CPD, ngôn ngữ, ngưỡng, chế độ chuẩn hóa, scope file và cách đo**. So sánh số liệu thiếu các điều kiện này dễ dẫn đến kết luận sai.

## 10. Clone báo về có nên refactor không?

CPD cung cấp **tín hiệu về cấu trúc lặp**, không phải **yêu cầu trích xuất hàm ngay lập tức**. Một quyết định refactor có thể theo thứ tự:

1. **Xác minh vùng trùng thật:** đọc cả hai đoạn với code phía trước/sau, không chỉ đoạn preview.
2. **Xác định lý do lặp:** accidental copy/paste, quy tắc nghiệp vụ giống thật, contract do framework yêu cầu, generated code hay cố tình giữ tính độc lập?
3. **So sánh ngữ nghĩa:** đầu vào, nullness, exception, side effects, transaction boundary, logging, concurrency, return value.
4. **Xác định xu hướng thay đổi:** các đoạn có khả năng luôn thay cùng nhau không? Hay hai domain chỉ **tình cờ giống hôm nay**?
5. **Chọn abstraction nếu có:** helper, strategy, generic, template method, utility hoặc không refactor.
6. **Đặt phép thử hồi quy:** kiểm tra cả hành vi giống nhau cần giữ và **khác biệt cố ý phải còn**.

### 10.1. Khi nào trích xuất helper có thể tốt?

Hai method cùng kiểm tra một **quy tắc nghiệp vụ duy nhất** và dự kiến thay đổi cùng nhau; cùng API contract; không phụ thuộc side effects/transaction khác nhau; helper có tên và tham số rõ. Việc trích xuất có thể giúp sửa lỗi ở một nơi, giảm *drift* và tăng khả năng kiểm thử.

### 10.2. Khi nào giữ lặp lại có thể tốt hơn?

Hai module có thể dùng cùng công thức hôm nay nhưng thuộc **hai quyền sở hữu/chu kỳ release khác nhau**, hoặc điều kiện lỗi/validation khác nhau; tạo helper chung có thể buộc chúng thay đổi đồng thời không mong muốn. Một vài dòng boilerplate ngắn để tuân thủ framework đôi khi dễ đọc hơn một abstraction nhiều cờ boolean chỉ nhằm làm chỉ số duplicate giảm.

### 10.3. Abstraction có tham số không được xóa khác biệt hợp đồng

```java
static boolean withinAgeLimit(int age, int minAge) {
    return age >= minAge;
}

static boolean adult(int age) {
    return withinAgeLimit(age, 18);
}

static boolean senior(int age) {
    return withinAgeLimit(age, 65);
}
```

Đây là một cách trích xuất **cơ chế so sánh** nhưng giữ **giới hạn nghiệp vụ riêng**. Nó không phải lúc nào cũng tốt hơn hai biểu thức một dòng; lợi ích chỉ xuất hiện khi abstraction có ý nghĩa, có thể tái sử dụng và không che quy tắc. Tên `adult`/`senior` còn giúp phân biệt domain tốt hơn việc gộp thành một method với tham số boolean mơ hồ.

### 10.4. Tối ưu chỉ số trùng lặp có thể làm thiết kế tệ hơn

Một anti-pattern là tạo một method dùng hàng loạt cờ:

```java
// Cấu trúc minh họa cần review: quá nhiều flags khó hiểu.
static Result process(Request request,
                      boolean enableAudit,
                      boolean strictMode,
                      boolean retry,
                      boolean useCache) {
    // ... hàng loạt nhánh điều kiện
    return null; // placeholder minh họa, không phải implementation thật.
}
```

`Request` và `Result` chỉ là kiểu minh họa, đoạn code trên **không hoàn chỉnh**. Nó cho thấy nguy cơ: gom code lặp của nhiều trường hợp có contract khác nhau thành một hàm đầy flags có thể **tăng nhánh, giảm khả năng đọc và tạo các tổ hợp cấu hình không hợp lệ**. CPD không chấm điểm abstraction có phản ánh domain đúng hay không.

## 11. Refactor an toàn: tách phần cơ chế chung, giữ ranh giới nghiệp vụ

Một cách thực tế là trước tiên **đóng băng hành vi** bằng test, sau đó chỉ trích xuất phần thực sự chung. Xét hai service cùng định dạng tên hiển thị, nhưng có chính sách input khác nhau:

```java
static String formatForReport(String name) {
    java.util.Objects.requireNonNull(name, "name");
    String normalized = name.trim();
    return normalized.toUpperCase(java.util.Locale.ROOT);
}

static String formatForPreview(String name) {
    if (name == null) return "(unknown)";
    String normalized = name.trim();
    return normalized.toUpperCase(java.util.Locale.ROOT);
}
```

Hai hàm chia sẻ **hai dòng normalize cuối**, nhưng khác hợp đồng `null`: `formatForReport(null)` ném NPE, `formatForPreview(null)` trả `"(unknown)"`.

### 11.1. Extraction sai: vô tình xóa hợp đồng khác nhau

```java
// Sai nếu dùng thay cho cả hai API mà không giữ precondition:
static String normalizeEverything(String name) {
    if (name == null) return "(unknown)";
    return name.trim().toUpperCase(java.util.Locale.ROOT);
}
```

Nếu thay `formatForReport` bằng `normalizeEverything`, giá trị `null` **không còn bị từ chối**. Đây là thay đổi hành vi, dù phần non-null có cùng kết quả. Một người review chỉ nhìn CPD finding có thể không thấy rủi ro này.

### 11.2. Extraction đúng: chỉ gom bước đã cùng precondition

```java
private static String normalizeNonNull(String name) {
    return name.trim().toUpperCase(java.util.Locale.ROOT);
}

static String formatForReport(String name) {
    java.util.Objects.requireNonNull(name, "name");
    return normalizeNonNull(name);
}

static String formatForPreview(String name) {
    if (name == null) return "(unknown)";
    return normalizeNonNull(name);
}
```

Trong ví dụ, `normalizeNonNull` chỉ được gọi sau guard hoặc `requireNonNull`. **Tiền điều kiện của helper** là `name != null`; cả caller đều giữ cách xử lý `null` trước đó. Đây là một cách refactor bảo toàn **hành vi quan sát của hai API** trong phạm vi ví dụ, không phải chứng minh mọi refactor tương tự đều tự động đúng.

### 11.3. Test nên kiểm tra cả trường hợp giống và khác nhau

| Input | `formatForReport` | `formatForPreview` | Điều bảo vệ |
| --- | --- | --- | --- |
| `" Ada "` | `"ADA"` | `"ADA"` | Cơ chế normalize chung. |
| `""` | `""` | `""` | Không tự phát minh validation khác. |
| `null` | Ném NPE ở guard | `"(unknown)"` | Hợp đồng nullness khác nhau vẫn giữ. |

Thử nghiệm có thể được chạy bằng unit test, nhưng cần cân nhắc các tác dụng phụ, callbacks, exception messages và transaction boundaries khi áp dụng cho code thật. **Refactor an toàn** không chỉ nghĩa là hai test đầu vào thông thường vẫn trả cùng chuỗi.

## 12. Duplicate code và nguy cơ bảo mật là hai tín hiệu khác nhau

Một trong những giá trị của clone detection là chỉ ra **một lỗi có thể đã được sao chép** nhiều nơi. Nhưng **mã trùng lặp không phải một lỗ hổng theo định nghĩa**; ngược lại, lỗ hổng có thể nằm trong một dòng rất ngắn không có clone đủ ngưỡng.

### 12.1. Hai bản sao của một anti-pattern SQL

```java
static void findUser(java.sql.Statement statement, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    statement.executeQuery(sql);
}

static void findOrder(java.sql.Statement statement, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM orders WHERE owner = '" + userInput + "'";
    statement.executeQuery(sql);
}
```

CPD với chế độ chuẩn hóa literal phù hợp có thể nhận diện **mẫu code giống nhau** nếu vùng match đạt ngưỡng. Nhưng cảnh báo CPD chỉ nói *structure similarity*. Một **taint analyzer** mới cần xem liệu `userInput` là **untrusted source**, đi vào **SQL text**, và được thực thi qua `Statement.executeQuery` trên **đường khả thi** hay không.

Nếu hai method đều được gọi với input từ HTTP, một lỗi SQL injection có thể hiện diện **ở cả hai**. Nhưng nếu một method chỉ nhận chuỗi nội bộ đã giới hạn bằng allowlist, kết luận rủi ro có thể khác. **Không được gắn mức High Security cho toàn bộ clone group chỉ vì có phép nối chuỗi** mà không xác minh source–sink–path.

### 12.2. Mã không trùng vẫn có thể mang cùng loại nguy cơ

```java
// Mẫu A: ghép trực tiếp với toán tử +
String sqlA = "SELECT * FROM users WHERE name = '" + userName + "'";

// Mẫu B: xây bằng StringBuilder
StringBuilder sqlB = new StringBuilder("SELECT * FROM users WHERE name = '");
sqlB.append(userName).append("'");
```

Hai cách diễn đạt có thể đưa **cùng một nguồn không tin cậy** vào SQL text. CPD không nhất thiết ghép chúng do token khác, nhưng một analyzer hiểu `StringBuilder.append` và SQL sink có thể phát hiện cả hai. Đây là **ranh giới giữa duplicate detector và data-flow security analyzer**.

### 12.3. Refactor bản sao lỗi mà không sửa lỗi là chưa đủ

Nếu hai method nối chuỗi SQL được gom vào một helper:

```java
static String sqlWithUserInput(String table, String userInput) {
    return "SELECT id FROM " + table + " WHERE name = '" + userInput + "'";
}
```

Code lặp có thể giảm, nhưng **nguy cơ injection vẫn còn**, thậm chí có thêm rủi ro khi `table` bị dữ liệu ngoài điều khiển. Đừng dùng việc CPD report giảm làm bằng chứng lỗi security đã được sửa.

### 12.4. Đưa giá trị SQL qua placeholder, cấu trúc SQL qua allowlist

```java
static void findByName(java.sql.Connection connection,
                       String userInput) throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (java.sql.PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, userInput);
        try (java.sql.ResultSet result = ps.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` với placeholder tách **giá trị dữ liệu** khỏi **cấu trúc SQL**. Nếu cấu trúc `sql` vẫn được xây bằng `"ORDER BY " + userInput`, chỉ gọi `prepareStatement` **không tự làm phần cấu trúc an toàn**; khi cần cột hoặc từ khóa động, hãy chọn từ **tập định danh hằng được cho phép**.

### 12.5. Bài học về ưu tiên review

| Tình huống | Đánh giá CPD | Công việc bảo mật thích hợp |
| --- | --- | --- |
| Hai phương thức chứa cùng mẫu SQL injection | Có thể báo duplicate. | Sửa cả các đường source–sink, không chỉ trích xuất helper. |
| SQL injection chỉ tồn tại một lần, đoạn rất ngắn | Có thể không báo. | Taint/SAST rule vẫn phải xét. |
| Hai đoạn tham số hóa SQL bằng `PreparedStatement` | Có thể báo duplicate. | Không tự coi duplicate là vulnerability. |
| Hai đoạn khác token nhưng cùng gây nguy cơ SQL | Có thể không báo. | Phân tích luồng dữ liệu và runtime context. |

CPD hỗ trợ **phát hiện mẫu lặp để review bảo trì**, còn security analyzer cần **bằng chứng lỗ hổng theo thuộc tính**. Hai công cụ **bổ sung** cho nhau thay vì một công cụ thay thế công cụ kia.

## 13. Generated code, framework và thư viện: chỗ nào nên đưa vào CPD?

### 13.1. Mã sinh có thể trùng nhiều vì template

DTO từ schema, mapper, REST client hoặc code serializer có thể chứa nhiều đoạn giống hệt nhau do **generator sinh cùng mẫu**. Nếu chạy CPD trực tiếp trên generated sources, báo cáo có thể ngập trong clone ít có giá trị refactor bằng tay.

Nhưng loại generated code khỏi CPD **không đồng nghĩa** được loại khỏi mọi static analysis khác. Một generated mapper có thể truyền dữ liệu **untrusted** từ HTTP DTO vào query builder; nếu một taint analyzer bỏ cả generated code khỏi luồng dữ liệu, nó có thể **bỏ sót nguy cơ**. Chính sách phạm vi phải phân biệt **clone detection** với **security data-flow**.

### 13.2. Source được sinh ở build khác runtime proxy

| Dạng code | Có thể có khi quét source? | Có thể có khi quét bytecode? | Tác động CPD |
| --- | --- | --- | --- |
| Source người viết | Có, nếu được include. | Có trong bytecode nếu build thành công. | Vùng có thể được đối sánh. |
| Generated source từ build tool | Chỉ có **sau bước generation**. | Thường có khi đã compile. | Có thể gây nhiều clone từ template. |
| AST/bytecode transformation | Source trước transformation có thể khác code cuối. | Artifact sau compile có thể chứa hiệu ứng. | CPD source không nhìn đầy đủ cấu trúc đã biến đổi. |
| Runtime proxy / dynamic class | Thường không nằm sẵn trong source tree. | Có thể chưa tồn tại khi chỉ quét artifact build. | Không tự bắt được các vùng code sinh runtime. |

CPD thông thường hoạt động trên **các file source được chỉ định**, không đọc ý định của runtime proxy rồi chứng minh clone semantic. Nếu generated code bị excluded, hãy ghi rõ đó là **chính sách giảm nhiễu của detector clone**, không phải tuyên bố code runtime của framework không thể có lỗi.

### 13.3. Annotation, aspect và transaction có thể đổi behavior

```java
// Ví dụ khái niệm dùng framework: khác metadata và lifecycle.
@Transactional
void transferA(Account account) {
    repository.save(account);
}

void transferB(Account account) {
    repository.save(account);
}
```

CPD có thể báo body trùng, nhưng framework có thể áp dụng **transaction boundary, rollback hoặc interceptor** ở method đầu nếu đúng cấu hình và đường gọi qua proxy. Khi refactor, không được xóa annotation hoặc dời method qua một vị trí làm interceptor không chạy. Cũng không được suy rằng chỉ thêm annotation sẽ bảo đảm transaction chạy trong mọi lời gọi Java trực tiếp.

### 13.4. Thư viện bên thứ ba và ownership

Một thư viện được vendored vào source có thể có nhiều clone do những lý do lịch sử. Refactor nó bằng tay có thể khiến khó nâng cấp upstream, phát sinh fork hoặc mất tương thích. Nên cân nhắc **source ownership**, lịch nâng cấp dependency và trách nhiệm review. CPD chỉ cung cấp bằng chứng về trùng lặp, không quyết định **nơi nào tổ chức có quyền/khả năng sửa**.

### 13.5. Chọn scope phù hợp mục tiêu đo lường

Để đo **mã lặp do đội tự viết**, có thể tập trung vào `src/main/java` đã được xác định và chính sách generated code rõ ràng. Để đánh giá **khả năng phát hiện lỗ hổng ở toàn sản phẩm**, lại cần xem đầy đủ **artifact, dependency, entry points, generated implementations và framework models** cho rule liên quan. Không nên dùng một danh sách exclude duy nhất áp dụng mù quáng cho mọi checker.

## 14. False positive và false negative khi nói về CPD phải được định nghĩa lại

Trong một rule SAST như **null dereference**, false positive có nghĩa công cụ báo khả năng NPE nhưng không có đường runtime tương ứng trong phạm vi đã xác định. Với CPD, đích đầu tiên là **tìm clone theo một định nghĩa và cấu hình**, không phải chứng minh lỗi runtime.

### 14.1. Hai loại "false positive" thường bị trộn lẫn

**(A) False positive đối với định nghĩa clone đã chọn:** công cụ báo một cặp không đáp ứng **tiêu chí trùng lặp mà tổ chức định nghĩa**; có thể do normalizer, lỗi parser hoặc rule matching không phù hợp kỳ vọng.

**(B) Finding đúng theo CPD nhưng không đáng refactor:** hai đoạn thực sự cùng token đủ dài, nhưng là boilerplate framework hoặc code của hai domain cần phát triển độc lập. Đây **không nhất thiết là false positive của detector**; nó có thể là **nhiễu đối với mục tiêu duy trì code**.

### 14.2. Hai loại "false negative" cũng khác nhau

**(A) Bỏ sót clone thuộc kiểu CPD được cấu hình kỳ vọng phát hiện:** ví dụ hai đoạn lặp dài có token giống nhau nhưng một file vô tình bị exclude; đây là khoảng trống scope hoặc pipeline.

**(B) Không nhận ra Type 4 semantic clone:** hai thuật toán khác token nhưng giống hành vi. Điều này **không mặc định là lỗi của CPD token-based**, vì nằm ngoài mục tiêu công cụ. Muốn phát hiện semantic clone cần kỹ thuật khác, và ngay cả công cụ ấy cũng phải nêu giả định/ngưỡng.

### 14.3. Một ma trận đánh giá chất lượng clone detector

| Ca | Oracle được đặt theo mục tiêu nào? | Kỳ vọng |
| --- | --- | --- |
| Hai thân dài trùng token | Type 1 / match đúng mức tối thiểu. | **Phải phát hiện** nếu đều trong scope và đủ ngưỡng. |
| Hai thân copy rồi đổi identifier | Type 2 trong cấu hình chuẩn hóa tên. | **Phải phát hiện** nếu cấu hình hỗ trợ và đủ ngưỡng. |
| Hai hàm `Math.max` và ternary | Semantic equivalence return value. | **Không yêu cầu CPD** phải báo. |
| Hai generated DTO cùng mẫu | Có thể trùng token, nhưng excluded có chủ đích. | **Không xuất hiện trong báo cáo CPD theo policy**, không có nghĩa không chạy SAST khác. |
| Hai method cùng token nhưng khác field binding | Trùng theo token, khác behavior. | **Có thể báo clone**; review không được kết luận tương đương. |
| Một clone dài ở file mới | Test phạm vi CI. | Phải có report nếu file mới thuộc scope và cấu hình không đổi. |

Việc tách **detection oracle** khỏi **refactor decision** giúp đội không buộc công cụ đóng vai trò vượt khả năng, đồng thời vẫn kiểm thử được bộ phát hiện hoạt động đúng như đã cam kết.

### 14.4. Số lượng finding giảm chưa chắc là cải thiện

Một thay đổi cấu hình có thể đưa ngưỡng từ 50 lên 150 token, khiến các báo cáo trùng lặp biến mất. Điều này **không xóa code trùng**, chỉ thay đổi **mức độ quan sát**. Tương tự, tắt CPD cho cả package có thể làm dashboard đẹp hơn nhưng không giải quyết nợ bảo trì. Khi review quality gate, yêu cầu xem cả **sự thay đổi chính sách, vùng quét và các fixture clone vẫn cần bị phát hiện**.

## 15. Tích hợp CPD vào IDE, build và CI

### 15.1. Xem xét lộ trình sử dụng

- **IDE / pull request:** nhận diện sớm đoạn copy-paste mới, xem vùng trùng trong ngữ cảnh và đánh giá có phù hợp trích xuất helper không.
- **Build:** chạy duplicate detector với ngưỡng và scope được định nghĩa; có thể xuất report để review cùng phân tích khác.
- **CI:** kiểm tra lặp có tăng theo chính sách không, so sánh baseline hoặc chặn những clone mới đáng kể, nhưng phải xác minh tool đã chạy và report đầy đủ.
- **Review kiến trúc:** quyết định giữ abstraction hay chấp nhận duplication có lý do, đối chiếu cả hành vi và ownership.

### 15.2. Cấu hình CPD minh họa, không phải schema thật

```yaml
# PSEUDO-CONFIG: dành cho tư duy thiết kế policy, không chạy trực tiếp.
cpd_policy:
  language: java
  source_roots:
    - src/main/java
  excluded_roots:
    - generated-sources
  minimum_matching_tokens: 90
  normalize_identifiers: false
  normalize_literals: false
  format: report
  fail_on_new_duplicates: true
```

Các tên YAML như `minimum_matching_tokens`, `normalize_literals`, `fail_on_new_duplicates` **không phải lời khẳng định về CLI hay định dạng cấu hình của PMD**. Chúng diễn đạt những quyết định mà một pipeline thực tế phải lập: **ngôn ngữ, ngưỡng, scope, normalization, output và chính sách gate**.

### 15.3. Thao tác CLI theo nguyên tắc

Ví dụ các bước thao tác có thể cần khi sử dụng một bản CPD được cài đặt:

```text
1. Xác định executable/phiên bản của PMD và tiểu lệnh CPD.
2. Xem trợ giúp CLI của chính phiên bản đó.
3. Chọn thư mục Java nguồn, encoding, min-token threshold.
4. Cấu hình identifier/literal normalization và excludes nếu được hỗ trợ.
5. Chạy trên mã nguồn của revision đã biết.
6. Lưu báo cáo file/line/token và kiểm tra exit status đầy đủ.
7. Áp dụng policy review / new-duplicate gate (nếu có tích hợp).
```

Tránh ghi một lệnh copy/paste cố định mà không xác minh phiên bản: cú pháp CLI, cách đặt option và định dạng output **có thể thay đổi** theo PMD/CPD release và plugin build. Khi tài liệu học được dùng trên máy của người đọc, hãy lấy `--help` từ đúng bản cài đặt hoặc tài liệu chính thức của bản đó.

### 15.4. Vì sao cần khóa tham số khi so sánh trend?

| Thuộc tính nên lưu | Tác động đến kết quả |
| --- | --- |
| Version CPD/Java parser | Có thể thay tokenization, hỗ trợ cú pháp mới hoặc report format. |
| `minimum tokens` | Quyết định đoạn ngắn/dài nào xuất hiện. |
| Normalization policy | Làm khác phạm vi Type 1/Type 2 được khớp. |
| Source roots + excludes | Thay đổi số file và vùng code có mặt. |
| Encoding, line endings, generated sources | Có thể ảnh hưởng đọc source, báo vị trí hoặc scope. |
| Build/revision | Để giải thích clone mới từ source thay đổi. |
| Baseline/gate policy | Quyết định finding nào chặn CI, không đồng nghĩa CPD không phát hiện. |

Ví dụ “giảm 40% số dòng trùng” không có ý nghĩa nếu tuần trước có quét generated source còn tuần này loại toàn bộ generated source, hoặc ngưỡng token đã đổi. Khi theo dõi nợ kỹ thuật, phải **so sánh cùng thước đo**.

### 15.5. CPD không thay thế quality gate của rule bảo mật

Ngay cả khi CPD không phát hiện clone mới, dự án vẫn có thể thêm một đường SQL injection, NPE hoặc taint flow qua reflection. Cần kết hợp các công cụ **theo thuộc tính**: CPD cho code duplication, compiler/type checking cho cú pháp/kiểu, nullness/data-flow analyzer cho bug và security analyzer cho source–sink. Mỗi công cụ có **giới hạn phát hiện, cảnh báo giả và chính sách chặn riêng**.

## 16. Kiểm thử cấu hình CPD bằng cả ca phải khớp và ca không bắt buộc khớp

Khi thêm CPD vào CI, một câu hỏi quan trọng là **detector có thực sự chạy và đang áp dụng policy đã chọn không?** Cách kiểm chứng hiệu quả là dùng một tập **fixture nguồn Java riêng** với oracle rõ. Vì CPD dựa trên chuỗi token và ngưỡng, các fixture phải đủ dài, nằm đúng source roots và được xét với **phiên bản tool đã khóa**.

### 16.1. Phân biệt ba nhóm oracle

1. **`REQUIRED_CLONE`:** hai vùng phải khớp theo ngữ nghĩa *đối sánh token của cấu hình đang kiểm thử*. Nếu không có report, kiểm tra scope, parser, ngưỡng và tool execution.
2. **`EXCLUDED_BY_POLICY`:** vùng nguồn vốn có thể tạo duplicate nhưng được **loại có chủ đích** khỏi báo cáo clone, ví dụ generated sources. Việc không báo ở đây là **do chính sách phạm vi**, không phải chứng minh vùng không trùng.
3. **`NOT_REQUIRED_TO_MATCH`:** hai đoạn có thể cùng hành vi nhưng khác token, hoặc đoạn ngắn hơn ngưỡng. **Không có report là phù hợp**; không được dùng ca này để kết luận CPD yếu khi nó không làm nhiệm vụ semantic equivalence.

Một positive control được thiết kế tốt nhất là **một cặp Type 1 dài hơn ngưỡng**, có dấu hiệu copy/paste rõ ràng; nó xác minh detector hoạt động mà không phụ thuộc các tùy chọn chuẩn hóa.

### 16.2. Ma trận kiểm thử với ngưỡng giả định

Giả sử policy đặt ngưỡng (M=80) token; con số dùng để **minh họa**, không phải cấu hình cố định khuyến nghị cho mọi project.

| Fixture | Điều kiện đầu vào | Oracle đối với CPD | Vì sao? |
| --- | --- | --- | --- |
| `clone-exact-long` | Hai vùng có hơn 80 token code trùng, đều nằm trong scope. | **Phải báo** một nhóm/vùng khớp. | Positive control cho Type 1. |
| `clone-renamed-long` | Hai vùng dài, chỉ khác định danh, bật chế độ chuẩn hóa hỗ trợ trường hợp đó. | **Phải báo** nếu cách chuẩn hóa đã xác nhận làm chúng khớp. | Kiểm tra Type 2 theo cấu hình. |
| `clone-short` | Vùng trùng nhỏ hơn 80 token, không thuộc match dài hơn. | Không bắt buộc báo. | Thử ngưỡng độ dài. |
| `clone-generated-excluded` | Code sinh chứa vùng trùng lớn nhưng được exclude theo chính sách. | Không xuất hiện trong effective CPD report. | Thử phạm vi file. |
| `semantic-max` | Ternary vs `Math.max(int,int)`. | Không bắt buộc báo. | Semantic-equivalent không đồng nghĩa token clone. |
| `same-body-diff-binding` | Hai thân giống token nhưng field type khác, đủ 80 token. | Có thể phải báo **theo token policy**. | Không dùng kết quả khớp để kết luận behavior. |
| `new-source-in-scope` | Cặp clone mới ở thư mục Java mới được CI thêm. | Phải báo nếu match đủ ngưỡng. | Phòng trường hợp scope bị giới hạn nhầm. |

**Cần chú ý:** nếu chế độ chuẩn hóa identifier/literal được cấu hình khác đi, các expected findings có thể thay đổi. Test phải chỉ rõ **cấu hình**; không nên đòi mọi detector luôn tìm cùng những cặp trên mọi chế độ.

### 16.3. Một pipeline kiểm thử hai chiều

```text
Stage 1. Prepare fixtures + source roots
   -> xác nhận các file phải kiểm tra thực sự có mặt

Stage 2. Run CPD với version + language + threshold + normalization cố định
   -> xác nhận tool chạy thành công, không skip file do lexer error

Stage 3. Assert positive controls
   -> cặp clone-exact-long được báo
   -> nếu có chế độ ignore identifiers, clone-renamed-long được báo

Stage 4. Assert scope/threshold controls
   -> vùng generated excluded không nằm trong output theo policy
   -> không đòi semantic-max phải được báo

Stage 5. Evaluate quality gate
   -> xác định report có tạo finding mới thuộc mức chặn không
   -> tách lỗi chạy tool khỏi kết quả "không có duplicate"
```

Nếu chỉ xác nhận `0 duplicates`, một pipeline **không chạy CPD**, **skip hết source** hoặc **tăng threshold quá mức** cũng có thể được coi là PASS. Việc giữ positive control giúp phát hiện **hàng rào chất lượng bị tắt**.

### 16.4. Ngưỡng thay đổi thì phải chạy lại oracle

Khi tăng ngưỡng, những đoạn từng đủ dài có thể không còn đạt yêu cầu. Test positive control phải **được thiết kế lại** để luôn dài hơn ngưỡng mới, hoặc chính sách phải khai báo rõ ngưỡng mới sẽ bỏ qua nhóm clone nào. Không nên tự thay ngưỡng chỉ để làm báo cáo CI xanh rồi gọi đó là **đã khử trùng lặp**.

### 16.5. Không bắt buộc clone group nào cũng chặn merge

Trong một dự án, một số code lặp có thể **được phê duyệt giữ riêng** vì API contracts, ownership hoặc generated code. Một policy có thể cho phép ngoại lệ hẹp ở **finding/group cụ thể** nhưng vẫn bắt các clone mới đáng kể. Cần kiểm tra **finding được loại** và **clone khác cùng rule/threshold vẫn được báo**, giống nguyên tắc kiểm thử ngoại lệ của những quality gates khác.

## 17. Thực hành Java độc lập: trùng thân nhưng khác hành vi

Chương trình sau có thể biên dịch bằng **JDK tiêu chuẩn**. Nó mô tả ba ranh giới: **(1) thân `compute` trùng token nhưng binding khác; (2) cú pháp khác nhưng kết quả `max` giống nhau; (3) một token toán tử làm thay đổi hành vi khi `null`.** Đây là **bài thực nghiệm ngữ nghĩa**, không phải một triển khai CPD; không có lời gọi PMD/CPD nào bên trong chương trình.

Lưu thành `CloneBoundaryDemo.java`:

```java
public class CloneBoundaryDemo {
    static class ConstantReader {
        int read() { return 2; }
    }

    static class CountingReader {
        private int count;
        int read() { return ++count; }
    }

    static class FixedReport {
        private final ConstantReader reader = new ConstantReader();

        int compute() {
            int first = reader.read();
            int second = reader.read();
            return first + second;
        }
    }

    static class CountingReport {
        private final CountingReader reader = new CountingReader();

        int compute() {
            int first = reader.read();
            int second = reader.read();
            return first + second;
        }
    }

    static int maxByBranch(int a, int b) {
        return a >= b ? a : b;
    }

    static int maxByLibrary(int a, int b) {
        return Math.max(a, b);
    }

    static boolean safeGuard(String s) {
        return s != null && s.length() > 0;
    }

    static boolean unsafeGuard(String s) {
        return s != null & s.length() > 0;
    }

    public static void main(String[] args) {
        System.out.println("Fixed compute: " + new FixedReport().compute());
        System.out.println("Counting compute: " + new CountingReport().compute());
        System.out.println("Branch max: " + maxByBranch(4, 9));
        System.out.println("Library max: " + maxByLibrary(4, 9));
        System.out.println("Safe null guard: " + safeGuard(null));

        try {
            System.out.println("Unsafe null guard: " + unsafeGuard(null));
        } catch (NullPointerException ex) {
            System.out.println("Unsafe null guard: NPE");
        }
    }
}
```

### 17.1. Biên dịch và chạy

```bash
javac CloneBoundaryDemo.java
java CloneBoundaryDemo
```

Kết quả dự kiến:

```text
Fixed compute: 4
Counting compute: 3
Branch max: 9
Library max: 9
Safe null guard: false
Unsafe null guard: NPE
```

### 17.2. Đọc kết quả theo kỹ thuật phân tích

| Vùng code | Dạng tương đồng | Cần gì để hiểu behavior? |
| --- | --- | --- |
| `FixedReport.compute` và `CountingReport.compute` | Thân method **trùng token**. | Phân giải field `reader`, implementation của `read`, heap side effects. |
| `maxByBranch` và `maxByLibrary` | Cùng **giá trị trả về** cho cặp `int` nhưng khác token. | Hợp đồng của `Math.max`, phân trường hợp. |
| `safeGuard` và `unsafeGuard` | Khác một token `&&`/`&`. | CFG, short-circuit và trường hợp `s == null`. |

Không được nói CPD **chắc chắn** sẽ báo cặp `compute` ở chương trình ngắn này, vì còn ngưỡng token và vùng file được quét. Điều bài học chứng minh là **nếu detector báo trùng thân**, thông tin ấy vẫn **không đủ để khẳng định tương đương hành vi**.

### 17.3. Các ca mở rộng tự thực hiện

- Thay `CountingReader.read()` để trả hằng `2`: kết quả `compute` có thể giống `FixedReport`, nhưng **source body của hai `compute` không đổi**; ý nghĩa của phụ thuộc đã thay đổi.
- Thay `safeGuard` bằng `s != null & s.length() > 0`: một token thay đổi, runtime với `null` bắt đầu ném NPE.
- Thử `maxByBranch(Integer.MIN_VALUE, Integer.MAX_VALUE)` và `maxByLibrary` với cùng input: hai hàm vẫn trả cùng giá trị; đó là **một ca kiểm thử**, không tự là chứng minh tổng quát.
- Nếu có CPD thực, hãy đưa chính file Java này vào **fixture riêng** và quan sát vùng nào đạt **ngưỡng thực tế**; không tự suy từ output demo ra CPD report.

## 18. Case study code review: một clone đáng sửa và một clone nên giữ

Giả sử một pull request mới khiến CPD báo hai vùng `validate + normalize + map` ở `BillingService` và `ShippingService`. Một người review muốn trích xuất toàn bộ vì đoạn trùng dài 120 token. Người khác lo ngại **hợp đồng khác nhau**.

### 18.1. Đặt câu hỏi trước khi tách

| Câu hỏi | Billing | Shipping | Rủi ro khi gom |
| --- | --- | --- | --- |
| Với `null`, behavior là gì? | Ném `IllegalArgumentException`. | Có thể dùng địa chỉ dự phòng. | Thay đổi hợp đồng đầu vào. |
| Có ghi event hay database? | Có thể ghi audit bắt buộc. | Có thể chỉ chuẩn hóa dữ liệu. | Mất hoặc thêm side effects. |
| Có transaction boundary? | Có yêu cầu rollback theo nghiệp vụ. | Có thể chạy ngoài transaction. | Thay đổi atomicity và exception semantics. |
| Ai sở hữu logic? | Nhóm thanh toán. | Nhóm giao vận. | Coupling giữa chu kỳ thay đổi. |
| Có bước chung thực sự? | Chuẩn hóa chuỗi sau khi kiểm tra. | Chuẩn hóa chuỗi sau khi chọn fallback. | Có thể trích xuất **bước normalize**, giữ wrapper riêng. |

Trong tình huống này, một extraction **nhỏ, có precondition rõ** có thể giảm duplication mà không làm mất contract. Việc trích xuất **toàn bộ workflow** thành một method dùng nhiều cờ có thể tệ hơn giữ phần copy/paste. Không có một quyết định đúng cho mọi đội, nhưng một quyết định tốt phải có **lý do, phạm vi, kiểm thử hành vi và trách nhiệm bảo trì**.

### 18.2. Kiểm thử trước và sau refactor

1. **Characterization tests:** ghi nhận đầu ra, ngoại lệ và hiệu ứng hiện tại ở cả hai workflow, gồm `null`, chuỗi rỗng, dữ liệu Unicode và lỗi dependency.
2. **Các case khác biệt:** một workflow yêu cầu audit/rollback, workflow kia có fallback; kiểm tra sự khác nhau **vẫn còn**.
3. **Các case chung:** kiểm tra bước normalize được trích xuất trả cùng kết quả với input hợp lệ.
4. **Phân tích tĩnh chuyên biệt:** quét nullness, taint, SQL sink và các rule khác để phát hiện lỗi mới do refactor.
5. **CPD lại với cùng cấu hình:** xem vùng clone còn hay không, không dùng số lượng giảm như bằng chứng duy nhất về refactor đúng.

### 18.3. Review report không đồng nghĩa auto-fix

Một CPD report không cung cấp **bản vá ngữ nghĩa an toàn** để thay cả hai đoạn bằng một hàm chung. Nếu công cụ hoặc IDE gợi ý extraction, người viết vẫn phải review **exception contract, overload/generic type, side effects, allocation, logging, security validation và thread-safety**. Đặc biệt, không được xóa `Objects.requireNonNull` hoặc cơ chế parameterization chỉ vì chúng làm đoạn code dài thêm và khác nhau.

## 19. Bài tập kiểm tra: phân biệt clone với tương đương hành vi

Hãy tự trả lời từng câu trước khi mở lời giải. Khi một câu yêu cầu dự đoán CPD, **luôn nói rõ điều kiện ngưỡng, chuẩn hóa token và phạm vi file**, vì một công cụ token-based không có câu trả lời giống nhau dưới mọi cấu hình. Các đoạn mã được cắt ngắn để học; khi muốn biên dịch, đặt chúng trong class Java và thêm import/dependency cần thiết.

### Bài 1 — Đối tượng CPD đang tìm là gì?

Một báo cáo nói hai vùng code trùng 120 token. Có thể suy ra chắc chắn hai vùng trả cùng kết quả, ném cùng ngoại lệ và sửa cùng trạng thái heap không? Kết luận **nhỏ nhất nhưng đúng** từ báo cáo ấy là gì?

### Bài 2 — Khác whitespace và method name

```java
static int f(int x) { return x * 2; }

static int g(int x) {
    return x*2;
}
```

Phần nào trùng token? Nếu CPD đặt ngưỡng 80 token, có bắt buộc báo không? Vì sao?

### Bài 3 — Các loại clone Type 1–4

Hãy phân loại gần đúng các cặp: (a) chỉ khác xuống dòng, (b) copy rồi đổi tên biến, (c) copy rồi thêm một lệnh guard, (d) một hàm dùng `Math.max`, hàm kia dùng `if/else` trả max.

### Bài 4 — Bỏ qua literal thay đổi điều gì?

```java
static boolean allowA(int age) { return age >= 18; }
static boolean allowB(int age) { return age >= 65; }
```

Nếu cấu hình chuẩn hóa numeric literals làm hai method được coi là clone, có thể refactor thay cả hai bằng `age >= 18` không? Cho một phản ví dụ đầu vào.

### Bài 5 — Cùng body nhưng khác field binding

Hai lớp đều có body:

```java
int compute() {
    int first = reader.read();
    int second = reader.read();
    return first + second;
}
```

Lớp A có reader luôn trả `2`; lớp B có reader mỗi lần gọi tăng `1` từ `0`. Kết quả trên instance mới của hai lớp? Vì sao CPD không thể kết luận chúng tương đương?

### Bài 6 — Tương đương giá trị nhưng khác token

```java
static int a(int x, int y) { return x >= y ? x : y; }
static int b(int x, int y) { return Math.max(x, y); }
```

Với tham số `int` và chỉ quan sát giá trị trả về, chúng có tương đương không? CPD có nghĩa vụ nhận diện cặp này không?

### Bài 7 — Toán tử một token, rủi ro nullness khác

```java
static boolean a(String s) { return s != null && s.length() > 0; }
static boolean b(String s) { return s != null & s.length() > 0; }
```

Với `s == null`, mỗi phương thức làm gì? Nếu đoạn này bị đánh dấu clone, nên review điều gì trước khi gom?

### Bài 8 — Autounboxing

```java
static int plusOnePrimitive(int x) { return x + 1; }
static int plusOneBoxed(Integer x) { return x + 1; }
```

Body giống token nhưng miền đầu vào có tương đương không? Điều gì xảy ra với `plusOneBoxed(null)`?

### Bài 9 — Overflow trong Java

```java
static int a(int x, int y) { return (x + y) / 2; }
static int b(int x, int y) { return x + (y - x) / 2; }
```

Chúng có bằng nhau với mọi `int` không? Xét `x = Integer.MAX_VALUE`, `y = Integer.MAX_VALUE`.

### Bài 10 — Code giống nhau và cơ chế transaction

Một method có `@Transactional`, một method không; hai body đều gọi `repository.save(entity)`. Trong điều kiện nào hành vi quan sát được có thể khác? Có được xóa annotation khi refactor chỉ dựa trên CPD không?

### Bài 11 — SQL injection và clone detection

```java
String sqlA = "SELECT * FROM users WHERE name='" + input + "'";

StringBuilder sqlB = new StringBuilder("SELECT * FROM users WHERE name='");
sqlB.append(input).append("'");
```

Nếu input đến từ HTTP và cả hai chuỗi được đưa tới `Statement.executeQuery`, CPD có bắt buộc báo hai vùng là clone không? Bộ phân tích nào phù hợp để đánh giá rủi ro ở sink?

### Bài 12 — `PreparedStatement` không phải sanitizer tổng quát

```java
String sql = "SELECT id FROM users ORDER BY " + userColumn;
PreparedStatement statement = connection.prepareStatement(sql);
```

Nếu `userColumn` do client quyết định, điều gì vẫn có nguy cơ? Khi muốn chọn một trong hai cột `id`/`name`, nên dùng giải pháp gì?

### Bài 13 — Mã sinh có nhiều clone

CPD báo hàng trăm vùng trùng trong DTO được sinh từ schema. Team loại thư mục generated source khỏi **CPD**. Có được dùng cùng exclusion đó để loại generated mapper khỏi **taint analysis** không, nếu mapper truyền field input từ HTTP tới query DTO?

### Bài 14 — Thay đổi ngưỡng

Một pipeline tăng ngưỡng tối thiểu từ 40 lên 120 token và số report giảm 80%, dù source không đổi. Kết luận nào đúng: (a) 80% mã lặp đã được xóa, (b) phạm vi các chuỗi trùng được báo đã thay đổi, (c) lỗi bảo mật giảm 80%?

### Bài 15 — Positive control cho CPD

CI chạy CPD và trả `0 duplicates`. Nêu một fixture cần tạo để chắc **detector thực sự hoạt động**. Nếu chính fixture đó không được báo, cần kiểm tra những điều gì trước khi kết luận code sản phẩm không có clone?

### Bài 16 — Không có finding Type 4

Hai hàm Java tính cùng giá trị tổng của mảng `int[]`: một hàm dùng vòng `for`, hàm kia dùng `Arrays.stream(...).sum()`. CPD không báo. Điều này có phải false negative của **token clone detector** không? Nêu phạm vi tối thiểu cần phát biểu nếu cho rằng hai hàm tương đương.

### Bài 17 — Refactor làm thay đổi hợp đồng `null`

```java
static String report(String name) {
    java.util.Objects.requireNonNull(name);
    return name.trim().toUpperCase(java.util.Locale.ROOT);
}

static String preview(String name) {
    if (name == null) return "(unknown)";
    return name.trim().toUpperCase(java.util.Locale.ROOT);
}
```

Chỉ trích xuất phần nào để vừa giảm lặp vừa giữ behavior? Viết ít nhất hai ca test trước/sau refactor.

### Bài 18 — Phân biệt CPD false positive với nợ bảo trì không cần sửa

Hai vùng 150 token thật sự trùng sau lexing. Chúng là code do hai hệ thống độc lập tự bảo trì và không dự kiến đổi cùng nhau. Một người review nói "CPD sai vì không nên refactor". Nhận xét đó chính xác không? Phân biệt **matching** và **decision**.

### Bài 19 — `synchronized` và clone body

```java
class Counter {
    int count;
    synchronized int safeIncrement() { return ++count; }
    int ordinaryIncrement() { return ++count; }
}
```

Tại sao không thể chỉ dựa vào `return ++count;` trùng token để xóa synchronization hoặc gộp method? Cần xét thêm thuộc tính nào?

### Bài 20 — Báo cáo chất lượng cuối kỳ

Một nhóm cho biết "CPD 0 findings, nullness checker không chạy, taint analyzer timeout 12 đường, CI xanh." Có thể tuyên bố hệ thống Java được chứng minh không có NPE/SQL injection không? Hãy viết một câu kết luận chính xác hơn.

<details>
<summary>Đáp án và giải thích</summary>

1. **Không.** Điều chắc chắn là hai vùng đạt tiêu chí **trùng token theo lexer, chuẩn hóa, scope và ngưỡng của CPD**. Tương đương return/exception/heap cần phân tích ngữ nghĩa riêng.
2. **Thân** `return x * 2;` có thể trùng token sau bỏ whitespace; chữ ký khác method name. Với ngưỡng 80, vùng ngắn này không nhất thiết được báo, dù có copy/paste thật.
3. (a) gần Type 1; (b) Type 2; (c) Type 3/near-miss; (d) Type 4 trong phạm vi quan sát giá trị trả về. Các nhãn là phân loại clone, không phải cam kết CPD tìm đủ mọi loại.
4. **Không.** Với `age = 30`, `allowA` là `true`, `allowB` là `false`. Nếu gom, phải giữ **tham số ngưỡng/contract** hoặc hai policy riêng; việc chuẩn hóa literal chỉ phục vụ matching.
5. A trả `2 + 2 = 4`; B trả `1 + 2 = 3` và thay đổi bộ đếm. **Binding và side effects của `reader.read()`** làm khác hành vi, dù method body trùng token.
6. **Có** đối với giá trị `int` trả về và giả định method được thực hiện bình thường; chúng cùng chọn giá trị lớn hơn. CPD **không có nghĩa vụ** tìm hai biểu thức khác cú pháp theo tương đương semantic.
7. Với `s == null`, `a` trả `false`, `b` ném NPE. `&&` short-circuit nhưng `&` trên boolean đánh giá cả hai vế. Cần giữ đúng toán tử, path condition và exception behavior.
8. **Không hoàn toàn.** `plusOneBoxed(null)` ném NPE vì **autounboxing**; primitive parameter không nhận `null`. Kiểu Java là một phần của ngữ nghĩa.
9. **Không.** Với cả hai bằng `Integer.MAX_VALUE`, `a` cộng tràn thành `-2` rồi chia thành `-1`; `b` trả `Integer.MAX_VALUE`. Cần mô hình **tràn số nguyên Java**, không thay bằng đại số số nguyên toán học.
10. Nếu framework có transaction interceptor thực chạy qua ranh giới phù hợp, method annotated có thể khác về commit/rollback, ngoại lệ hoặc lock. **Không được xóa annotation** chỉ để làm clone hết khác biệt; cũng phải xác nhận interceptor được kích hoạt thay vì tin annotation như phép thuật.
11. CPD **không bắt buộc** match hai cấu trúc khác token. Taint analysis phải theo dõi nguồn HTTP qua phép nối/`StringBuilder` tới **SQL sink**, xét đường khả thi và có biện pháp tham số hóa hay không.
12. `userColumn` ảnh hưởng **cấu trúc SQL** trước `prepareStatement`; placeholder cho **giá trị** không thay trực tiếp tên cột. Dùng **allowlist ánh xạ** input sang đúng các tên cột hằng `id` hoặc `name`.
13. **Không.** CPD exclusion chỉ nhằm đo trùng lặp, còn taint analysis có thể cần generated mapper để theo dõi **source → field mapping → sink**. Bỏ mapper khỏi data flow có thể tạo **false negative bảo mật**.
14. Đáp án **(b)**. Ngưỡng thay đổi làm **số vùng đáp ứng policy báo cáo** thay đổi; mã và lỗ hổng có thể hoàn toàn không đổi.
15. Tạo **hai vùng Type 1 có chuỗi token trùng dài hơn ngưỡng**, nằm trong đúng source roots và ngôn ngữ được quét. Nếu không báo: kiểm tra tool có chạy, Java lexer, ngưỡng, normalization, include/exclude paths, code sinh, file encoding và error/skip logs.
16. **Không nhất thiết là false negative của CPD**, vì Type 4 nằm ngoài khả năng khớp token như đã định nghĩa. Nếu so sánh giá trị tổng, cần nói rõ **`int[]` không `null`, mảng không bị sửa đồng thời và thuộc tính quan sát là kết quả tổng `int`**; không suy từ vài test rằng mọi hành vi tương đương.
17. Trích xuất helper kiểu `normalizeNonNull(name)` cho **`trim().toUpperCase(Locale.ROOT)`**, giữ `requireNonNull` ở `report` và fallback ở `preview`. Test `" Ada "` cho hai hàm đều `"ADA"`; test `null` cho `report` ném NPE còn `preview` trả `"(unknown)"`.
18. Nhận xét **chưa chính xác** nếu nói về **khả năng khớp token**: CPD đã phát hiện một clone đúng theo tiêu chí. Việc **không nên refactor** do ownership và tiến trình thay đổi là **quyết định bảo trì**, không phải lỗi detection.
19. `synchronized` làm thay đổi các bảo đảm về **atomicity/visibility và quan hệ happens-before** của những lời gọi liên quan. Body trùng token không có nghĩa cùng interleaving hoặc an toàn khi đa luồng; refactor phải giữ lock và contract concurrency.
20. **Không.** Có thể viết: "Trong phạm vi cấu hình hiện tại, CPD không báo vùng code trùng đủ ngưỡng; kiểm tra nullness chưa chạy và phân tích taint chưa hoàn tất trên 12 đường, nên chưa đủ bằng chứng kết luận ứng dụng không có NPE hay SQL injection."

</details>

## 20. Tổng kết: CPD tìm dấu vết lặp, không chứng minh hành vi giống nhau

**CPD (Copy/Paste Detector)** nhận diện **vùng source có chuỗi token tương đồng theo cách tokenization, chuẩn hóa, ngưỡng và phạm vi đã chọn**. Điều đó hữu ích để tìm copy/paste, nợ bảo trì và những lỗi có khả năng được nhân bản. Nhưng **trùng token không đồng nghĩa tương đương hành vi**: kiểu và binding, dynamic dispatch, `null`, autounboxing, ngoại lệ, side effects, đồng thời, annotation và framework có thể làm hai thân code giống nhau vận hành khác nhau.

Chiều ngược lại cũng đúng: **tương đương một thuộc tính hành vi không đòi hỏi token trùng**. Vòng lặp, thư viện chuẩn, phép tính theo nhánh hoặc biểu thức bitwise có thể cho cùng kết quả trong phạm vi rõ ràng dù không có chuỗi token chung đủ ngưỡng. CPD không có nghĩa vụ nhận diện đầy đủ clone Type 4 hay chứng minh tương đương Java tổng quát.

Để dùng CPD hiệu quả trong **IDE, build và CI**, hãy khóa phiên bản/ngưỡng/normalization/scope, kiểm thử **cả clone phải phát hiện lẫn vùng cố ý loại**, đọc report trong ngữ cảnh và cân nhắc **khả năng thay đổi cùng nhau, contract, ownership và tests** trước khi refactor. Kết hợp CPD với AST/CFG/data flow/nullness/taint analyzers để xử lý những thuộc tính mà duplicate detection không chứng minh được. **Chỉ số trùng lặp giảm là tín hiệu bảo trì, không tự là bằng chứng chương trình đã tương đương, an toàn hay không có lỗi.**
