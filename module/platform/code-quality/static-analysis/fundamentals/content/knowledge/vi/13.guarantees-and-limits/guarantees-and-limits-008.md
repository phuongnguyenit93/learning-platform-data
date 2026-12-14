# Giới hạn do mô hình ngôn ngữ, thư viện và môi trường chạy

## 1. Một cảnh báo có thể đúng theo mô hình nhưng chưa đúng với chương trình thực

Xét Java:

```java
static int parseAndDivide(String raw) {
    int value = Integer.parseInt(raw);
    return 100 / value;
}
```

Để đánh giá phương thức này, công cụ phân tích tĩnh cần trả lời nhiều câu hỏi khác nhau:

1. `raw` có thể là `null` không? Hàm `Integer.parseInt` xử lý như thế nào?
2. Chuỗi có thể không phải số hợp lệ không? Phương thức thư viện có thể ném ngoại lệ gì?
3. Giá trị trả về có thể bằng 0 không? Nếu có, toán tử chia nguyên xử lý ra sao?
4. Những đầu vào nào thực sự có thể đi đến phương thức trong ứng dụng khi triển khai?
5. Có lớp, thư viện hay phần mở rộng runtime nào mà bộ phân tích chưa biết không?

Nếu công cụ biết ngữ nghĩa phép chia số nguyên Java nhưng giả định `parseInt` luôn trả giá trị khác 0, nó có thể **bỏ sót nguy cơ `ArithmeticException`**. Nếu công cụ giả định `raw` có thể là mọi chuỗi trong khi ứng dụng đã áp đặt một hợp đồng đầu vào chặt chẽ mà công cụ không nhìn thấy, nó có thể **cảnh báo thừa**. Nếu chỉ phân tích một phương thức mà bỏ qua nơi gọi, công cụ chưa đủ căn cứ để kết luận về mọi lần chạy của ứng dụng.

Đây là trọng tâm của bài **“Giới hạn do mô hình ngôn ngữ, thư viện và môi trường chạy”**, thuộc chương **Bảo đảm và giới hạn** trong học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần tìm hiểu phân tích tĩnh mã nguồn và bytecode Java, CFG, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật, đọc cảnh báo, false positive và tích hợp công cụ vào IDE, build, CI. Sau khi hiểu cách các thuật toán hoạt động, bước tiếp theo là hiểu **chúng đang chứng minh điều gì, trong phạm vi mô hình nào**.

**Mục tiêu học tập:**

1. Phân biệt **ngữ nghĩa Java thực tế**, **mô hình của analyzer** và **môi trường chạy/deployment**.
2. Giải thích tại sao kết quả “không có cảnh báo” không đồng nghĩa phần mềm an toàn tuyệt đối.
3. Nhận diện giới hạn do kiểu số, ngoại lệ, null, alias, đa hình, reflection, class loading và concurrency.
4. Giải thích tác động của library summaries, native code, callback, framework và cấu hình ứng dụng.
5. Phân biệt giả định về file, mạng, thời gian, locale, cơ sở dữ liệu và quyền truy cập với đặc tính được chứng minh từ mã.
6. Đánh giá cảnh báo bằng bằng chứng, phân biệt false positive, false negative và trường hợp chưa thể kết luận.
7. Ghi nhận phạm vi, phiên bản JDK, classpath, quy tắc và điều kiện quét khi đưa kết quả vào IDE, build và CI.

## 2. Ba tầng cần tách biệt khi đọc báo cáo phân tích tĩnh

Một chương trình không chỉ gồm những dòng Java nhìn thấy trên màn hình. Ta có thể chia thành ba tầng:

| Tầng | Bao gồm | Ví dụ giới hạn |
| --- | --- | --- |
| **Mô hình ngôn ngữ và JVM** | Kiểu dữ liệu, ngữ nghĩa biểu thức, exception, heap, class loading, Java Memory Model | Công cụ mô hình `int` như số nguyên vô hạn, bỏ qua overflow |
| **Mô hình thư viện và framework** | Java standard library, dependencies, API contracts, side effects, callback, native methods | Giả định một hàm helper không thể sửa tham số mutable |
| **Mô hình môi trường chạy** | Đầu vào ngoài, OS, filesystem, network, database, time, locale, permissions, threads, cấu hình triển khai | Coi file cấu hình luôn tồn tại dù deployment có thể thiếu |

Sơ đồ:

```text
Mã nguồn / bytecode Java
           |
           v
  CFG + dữ liệu + heap
           |
           v
 Mô hình ngôn ngữ/JVM
           |
           +----> Tóm tắt thư viện, framework, native code
           |
           +----> Giả định về đầu vào và môi trường
           |
           v
        Analyzer
           |
       cảnh báo / kết luận / unknown
```

Các tầng không hoàn toàn độc lập. Ví dụ, `Files.readString(path)` vừa là API thư viện, vừa phụ thuộc trạng thái filesystem, quyền truy cập và encoding. Một lớp được tải bằng reflection là đặc tính ngôn ngữ/runtime, nhưng việc tên lớp đến từ biến môi trường lại là yếu tố cấu hình. Vì thế phân loại tầng nhằm **truy tìm giả định** chứ không tạo ba loại lỗi tách biệt.

## 3. Bảo đảm có điều kiện: soundness và độ chính xác

Khi một bộ phân tích dùng **diễn giải trừu tượng**, nó có thể tính tập trạng thái trừu tượng bao phủ mọi trạng thái thực tế **trong phạm vi mô hình được công bố**.

Gọi:

- `Beh(P, E)`: các hành vi có thể của chương trình `P` trong môi trường `E`.
- `Model(P, A)`: các hành vi được mô hình phân tích cho phép với tập giả định `A`.
- `Warnings(P, A)`: các cảnh báo công cụ đưa ra theo mô hình đó.

Một điều kiện cần để dùng kết luận an toàn là **mô hình bao phủ đầy đủ hành vi thực liên quan**:

```text
Beh(P, E) ⊆ Model(P, A)
```

Quan hệ này chỉ mang tính minh họa: cách định nghĩa `Beh`/`Model` thực tế phụ thuộc thuộc tính cần chứng minh. Nếu `Model` bỏ sót một call target do reflection hoặc một ngoại lệ được ném từ thư viện, phép chứng minh dựa trên đó có thể không đúng cho hệ thống triển khai thật.

### Những thuật ngữ cần dùng chính xác

| Thuật ngữ | Cách hiểu trong bài | Điều không được suy diễn |
| --- | --- | --- |
| **Soundness** | Một kết luận được bảo đảm đối với thuộc tính, hành vi và các giả định đã định nghĩa | Không có nghĩa công cụ chứng minh mọi thuộc tính của phần mềm |
| **Precision (độ chính xác xấp xỉ)** | Mô hình không đưa quá nhiều hành vi bất khả thi vào kết quả | Không đồng nghĩa với tính sound |
| **False positive** | Báo nguy cơ nhưng không có đường gây lỗi thực thuộc phạm vi đang xét | Không phải cứ chưa tái hiện được là false positive |
| **False negative** | Lỗi thuộc phạm vi quan tâm tồn tại nhưng công cụ không cảnh báo | Không thể loại trừ chỉ bằng cách thấy bảng cảnh báo trống |
| **Unknown/inconclusive** | Không đủ thông tin hoặc tài nguyên để khẳng định thuộc tính | Không được coi là “đã xác minh an toàn” |
| **Assumption** | Điều kiện công cụ dựa vào nhưng chưa nhất thiết chứng minh | Không tự biến thành sự thật của deployment |

Thuật ngữ *completeness* được sử dụng theo nhiều nghĩa trong lý thuyết và trong hệ thống cảnh báo; khi trao đổi, nên nói rõ đang muốn chỉ **không bỏ sót lỗi** hay **không tạo cảnh báo giả**, tránh tranh luận chỉ vì khác quy ước thuật ngữ.

**Ví dụ:** một bộ phân tích chỉ xét các đường chạy đơn luồng có thể sound cho chương trình thật sự luôn chạy một luồng, nhưng **không được mở rộng** kết luận đó sang chương trình có data race. Công cụ không “hỏng” vì dùng mô hình đơn giản; vấn đề là **phạm vi bảo đảm cần được trình bày đúng**.

## 4. Giới hạn của mô hình số nguyên Java

### 4.1. `int` và `long` không phải số nguyên toán học vô hạn

`int` Java là số nguyên có dấu độ rộng 32 bit; `long` có dấu độ rộng 64 bit. Phép cộng, trừ và nhân trên các kiểu số nguyên này có thể **tràn, quấn vòng** mà không tự ném ngoại lệ overflow.

```java
static int incrementMax() {
    int x = Integer.MAX_VALUE;
    return x + 1; // Integer.MIN_VALUE
}
```

Nếu analyzer mô hình theo `x + 1 > x` cho mọi `int x`, kết luận này không đúng tại `Integer.MAX_VALUE`. Một cách phân tích sound phải:

- Mã hóa ngữ nghĩa bit-vector đúng độ rộng khi suy luận ký hiệu; hoặc
- Dùng miền trừu tượng có tính đến overflow; hoặc
- Nêu rõ tiền điều kiện **không overflow** và chứng minh tiền điều kiện ấy thực sự thỏa.

**Lưu ý:** `Math.addExact` khác phép cộng `+`. `Math.addExact` được thiết kế để ném `ArithmeticException` khi overflow, vì vậy model của hai phép toán không thể hoán đổi cho nhau.

### 4.2. Chia nguyên và chia dấu

```java
static int divide(int a, int b) {
    return a / b;
}
```

Phép chia số nguyên với `b == 0` ném `ArithmeticException`. Trường hợp `Integer.MIN_VALUE / -1` lại có kết quả `Integer.MIN_VALUE` theo ngữ nghĩa `int` Java, **không phải** một ngoại lệ overflow. Phép dư `a % b` cũng ném ngoại lệ khi mẫu số nguyên bằng 0.

Một công cụ dùng luật chia của số nguyên toán học mà không xét độ rộng và quy tắc chia Java có thể suy luận sai tại các giá trị biên.

### 4.3. Ép kiểu, dịch bit, chuyển dấu

```java
byte b = (byte) 130;  // -126
int shifted = 1 << 32; // giống 1 << 0 trên int, nên kết quả là 1
```

Với phép dịch trên `int`, Java chỉ dùng 5 bit thấp của khoảng dịch; với `long` là 6 bit thấp. Việc ép kiểu từ số nguyên rộng xuống hẹp có thể làm mất bit cao. Một analyzer đơn giản chỉ dùng luật đại số quen thuộc mà bỏ qua những quy tắc này có thể phát cảnh báo sai hoặc bỏ sót lỗi điều kiện biên.

## 5. Số thực dấu phẩy động: NaN, vô cực và -0.0

Java `float`/`double` tuân theo ngữ nghĩa dấu phẩy động, không phải số thực toán học lý tưởng:

```java
static boolean isNaN(double x) {
    return x != x; // true nếu x là NaN
}

static void floatingPointExamples() {
    double a = 0.0 / 0.0; // NaN
    double b = 1.0 / 0.0; // +Infinity
    double c = -0.0;
    System.out.println(Double.isNaN(a)); // true
    System.out.println(Double.isInfinite(b)); // true
    System.out.println(1.0 / c); // -Infinity
}
```

Một solver dùng lý thuyết số thực với quy tắc phản xạ `x == x` cho mọi giá trị sẽ không mô hình chính xác biểu thức với `NaN`. Tương tự, `+0.0 == -0.0` là đúng khi so `double` bằng `==`, nhưng chúng có thể cho kết quả khác trong phép chia.

| Giả định sai | Phản ví dụ | Hậu quả phân tích |
| --- | --- | --- |
| Mọi số đều bằng chính nó | `Double.NaN == Double.NaN` là false | Lọc sai nhánh trong CFG |
| Chia cho 0 luôn ném ngoại lệ | `1.0 / 0.0` cho infinity | Báo thừa ngoại lệ số thực |
| Có thể bỏ qua ±0.0 | `1.0 / -0.0` cho -infinity | Sai về dấu hoặc điều kiện |
| Phép cộng có tính kết hợp tuyệt đối | Làm tròn floating point phụ thuộc thứ tự | Chứng minh sai bất biến |

Không phải công cụ Java nào cũng phân tích float chính xác đến từng bit. Cần xác định loại toán học mà bộ giải và miền trừu tượng thực sự hỗ trợ, cùng cách xử lý các phép toán **không được mô hình hóa đủ**.

## 6. Kiểu tham chiếu, mảng, ép kiểu và ngoại lệ

Ví dụ Java:

```java
static void arrayCase() {
    Object[] values = new String[1];
    values[0] = "ok";
    // values[0] = new Object(); // ArrayStoreException
}
```

Một analyzer chỉ nhìn kiểu tĩnh `Object[]` có thể tưởng ghi `new Object()` luôn hợp lệ. Nhưng đối tượng runtime thực sự là `String[]`. Java cho phép tính hiệp biến của mảng, đồng thời kiểm tra kiểu phần tử lúc chạy, vì vậy có thể ném `ArrayStoreException`.

Các nguồn ngoại lệ khác cần mô hình:

| Thao tác | Điều kiện đáng chú ý | Ngoại lệ có thể liên quan |
| --- | --- | --- |
| `obj.field` | `obj == null` | `NullPointerException` |
| `array[i]` | Mảng null hoặc chỉ số ngoài cận | `NullPointerException` / `ArrayIndexOutOfBoundsException` |
| `(T) value` | Đối tượng runtime không tương thích | `ClassCastException` |
| `Integer.parseInt(s)` | Chuỗi null/không đúng định dạng hoặc nằm ngoài miền `int` | `NumberFormatException` |
| `a / b` với số nguyên | `b == 0` | `ArithmeticException` |
| `list.get(i)` | Chỉ số không hợp lệ | Một dạng `IndexOutOfBoundsException` tùy API |

**Chính xác theo API:** `Integer.parseInt(null)` có thể ném `NumberFormatException`; đừng tự cho rằng mọi API nhận `null` đều nhất thiết ném `NullPointerException`. Kiểu và nội dung ngoại lệ là một phần **hợp đồng cụ thể của phương thức**, cần được kiểm tra.

### Thực thi thông thường và thực thi ngoại lệ

```java
static int guardedLength(String x) {
    try {
        return x.length();
    } catch (NullPointerException ex) {
        return -1;
    }
}
```

Nếu `x == null`, đường thực thi không đi tới `return x.length()` bình thường mà chuyển sang `catch`. Một phân tích CFG chỉ có các cạnh bình thường có thể kết luận sai về giá trị trả về. Khi xem một vị trí sau lời gọi thư viện, cần xét cả **exceptional exit** và thứ tự các side effects đã diễn ra trước ngoại lệ.

## 7. Mã nguồn, bytecode và phiên bản ngôn ngữ

Hai công cụ có thể phân tích những hình thức chương trình khác nhau:

- **Source/AST analysis:** nhìn cấu trúc mã nguồn, symbol, kiểu, annotation trong quá trình phân tích.
- **Bytecode analysis:** nhìn các class file và chỉ thị JVM sau biên dịch, đường gọi, operand stack, metadata và đặc tính runtime tương ứng.
- **IR analysis:** chuyển source hoặc bytecode sang biểu diễn trung gian thích hợp cho CFG, SSA và luồng dữ liệu.

Biểu thức source:

```java
String result = "id=" + id;
```

có thể được biên dịch theo những cách khác nhau tùy phiên bản Java và quyết định của compiler, chẳng hạn sử dụng `invokedynamic` cho phép nối chuỗi. Vì vậy không thể áp dụng quy tắc dựa trên một mẫu opcode cố định cho mọi JDK/compiler mà không xác minh điều kiện.

### Những khác biệt cần ghi

| Dữ kiện | Vì sao ảnh hưởng phân tích? |
| --- | --- |
| Source/target/release và JDK | Ngữ nghĩa tính năng, API và định dạng bytecode có thể khác |
| Compiler và annotation processors | Có thể sinh mã hoặc biến đổi những gì analyzer nhìn thấy |
| Classpath/module path | Ảnh hưởng phân giải kiểu, overload, target và summary |
| Bytecode sau build | Có thể không trùng với source mới nhất nếu build/cache cũ |
| Generated code và dependency versions | Thay đổi đường gọi hoặc contract mà mã ứng dụng dựa vào |
| Preview/language features | Analyzer cần hỗ trợ cú pháp/bytecode và mô hình liên quan |

Khi IDE cảnh báo khác CI, không được tự quy nguyên nhân cho thuật toán “kém thông minh” nếu hai bên thực ra không phân tích cùng phiên bản chương trình hoặc cùng classpath.

## 8. Reflection và class loading: tập lớp nhìn thấy không nhất thiết là tập lớp chạy thật

Ví dụ:

```java
static Object create(String className) throws ReflectiveOperationException {
    Class<?> type = Class.forName(className);
    return type.getDeclaredConstructor().newInstance();
}
```

Khi `className` đến từ cấu hình, một static analyzer không biết chính xác những lớp nào được tải lúc chạy. Những đích gọi, constructor và side effects thực tế phụ thuộc tên lớp, class loader, module accessibility và các lớp có sẵn trong deployment.

Một công cụ có thể chọn:

1. **Closed-world assumption:** chỉ xét các lớp hiện biết; hiệu quả hơn nhưng kết luận chỉ đúng nếu tập lớp thực tế không vượt phạm vi giả định.
2. **Open-world/conservative model:** tính thêm các target chưa biết hoặc đánh dấu unknown; ít bỏ sót hơn nhưng có thể báo thừa.
3. **Cấu hình mô hình reflection:** bổ sung metadata, danh sách target hoặc quy tắc đặc biệt cho framework.

Không có chiến lược nào tự động chứng minh “đã biết mọi lớp sẽ được tải”. Một ứng dụng dùng plugin hoặc mở rộng sau deployment có thể phá vỡ giả định closed-world của lần quét trước.

### Proxy, ServiceLoader và MethodHandle

Java cũng cho phép gọi động qua `java.lang.reflect.Proxy`, `ServiceLoader`, `MethodHandle`, lambda và một số cơ chế `invokedynamic`. Những đường gọi này có thể không hiện thành lệnh gọi trực tiếp tới phương thức ứng dụng trong source.

Ví dụ:

```java
ServiceLoader<Formatter> providers = ServiceLoader.load(Formatter.class);
for (Formatter f : providers) {
    System.out.println(f.format("data"));
}
```

Đây là mã minh họa nếu ứng dụng có interface `Formatter` và các provider phù hợp. Tập implementation thực tế phụ thuộc tài nguyên cấu hình provider/module và môi trường class loading. Nếu analyzer không đọc được những nguồn cấu hình đó, việc bỏ qua một provider có thể dẫn tới false negative; giả định mọi provider đều có thể chạy có thể tạo cảnh báo thừa.

## 9. Lời gọi native và bộ nhớ ngoài heap

Một phương thức `native` có thể thực hiện hành vi bên ngoài bytecode Java thông thường:

```java
class DeviceBridge {
    native int readDevice();
}
```

Không có thân Java của `readDevice` để công cụ kiểm tra trực tiếp. Tương tự, JNI và các cơ chế tương tác với mã native hoặc vùng nhớ ngoài heap có thể tác động đến trạng thái theo cách mô hình Java nội thủ tục không quan sát được.

Khi gặp lời gọi không biết nội dung, có những lựa chọn:

| Giả định về hàm ngoài | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Coi hàm không sửa gì và luôn trả an toàn | Rất nhanh | Có thể không sound nếu hàm sửa heap/ném ngoại lệ |
| Coi hàm có thể sửa các vị trí reachable và trả giá trị bất kỳ | Bảo thủ với nhiều trường hợp | Mất precision, nhiều cảnh báo hơn |
| Dùng summary dựa trên tài liệu/API contract | Cân bằng khi contract chính xác | Contract có thể thiếu, sai hoặc không đúng phiên bản |
| Phân tích mã native bằng công cụ riêng | Có thêm bằng chứng | Cần công cụ/ngữ nghĩa và phạm vi ngoài Java |

Với phân tích bảo mật, **không thể suy luận “không có taint đi vào native call” chỉ vì không có mã Java truyền tiếp tới sink**. Native code có thể xử lý dữ liệu, truy cập tài nguyên hoặc gọi ngược vào Java.

## 10. Thư viện không phải hộp đen vô hại

Một phương thức thư viện có thể:

- Trả giá trị hoặc `null` tùy input.
- Ném ngoại lệ và không hoàn thành bình thường.
- Sửa đối tượng được truyền vào hoặc dữ liệu reachable từ đối tượng đó.
- Đọc/ghi trường static hoặc trạng thái toàn cục.
- Gọi callback, mở tài nguyên, tạo thread hoặc thực hiện I/O.
- Trả về đối tượng mới, chia sẻ đối tượng cũ, hoặc trả một view lên dữ liệu đã tồn tại.

### Ví dụ side effect qua alias

```java
static void appendSuffix(StringBuilder target) {
    target.append("-done");
}

static String use() {
    StringBuilder text = new StringBuilder("task");
    StringBuilder alias = text;
    appendSuffix(alias);
    return text.toString(); // "task-done"
}
```

Nếu summary của `appendSuffix` chỉ nói “trả `void`, không có effect”, analyzer có thể suy ra nội dung `text` vẫn là `"task"`. Nhưng thực tế phép gọi sửa **đối tượng được cả hai biến tham chiếu**, không sửa biến `alias` theo nghĩa gán lại tham chiếu.

Phân tích heap và alias cần biết phương thức được gọi có thể ghi **vị trí nào**. Với phương thức thư viện dùng chung, một summary quá thô có thể dẫn tới false positive hoặc false negative tùy cách nó bỏ qua hay mở rộng effects.

### Contract, annotation và tài liệu không đồng nhất

Một API có thể được mô tả bằng Javadoc, annotation nullness, mô hình taint hoặc phương thức summary riêng. Nhưng không được giả định:

- Mọi annotation `@NonNull` đều có cùng ngữ nghĩa giữa mọi thư viện.
- Mọi tham số không annotate đều mặc nhiên nullable hoặc non-null.
- Một hàm tên `sanitize` an toàn cho mọi sink và encoding.
- Phương thức getter luôn thuần (*pure*) và không có side effect.

Contract của công cụ còn phải khớp phiên bản dependency thực tế. Nếu thư viện thay đổi hành vi mà analyzer vẫn dùng summary cũ, mức bảo đảm của kết luận có thể bị ảnh hưởng.

## 11. Callback và framework đổi chiều luồng điều khiển

Trong mã ứng dụng framework, nhiều phương thức không được ứng dụng gọi trực tiếp:

```java
interface EventListener {
    void onEvent(String payload);
}

static void register(EventSource source, EventListener listener) {
    source.addListener(listener);
}
```

Ví dụ này giả định `EventSource` là một kiểu do ứng dụng/thư viện cung cấp, có phương thức `addListener`. Runtime của framework sẽ gọi `listener.onEvent` theo sự kiện tương ứng, dù static analyzer tìm kiếm các lệnh gọi `onEvent` trực tiếp trong mã ứng dụng có thể không thấy.

Trong ứng dụng web hoặc dependency injection, container cũng có thể:

- Tạo đối tượng qua constructor hoặc factory.
- Gọi callback lifecycle và interceptor.
- Ánh xạ request tới method dựa vào annotation/configuration.
- Kích hoạt xử lý bất đồng bộ sau khi caller ban đầu đã trả về.

Nếu entry points và callbacks không được mô hình, một bộ phân tích liên thủ tục có thể cho rằng code “không reachable” dù runtime thực sự gọi. Phân tích taint cần nhận diện request parameters, message payloads và các nguồn tương tự **trong ngữ cảnh framework**, không chỉ bắt đầu từ `main(String[] args)`.

**Tổng kết:** framework model là phần của **giả định môi trường và thư viện**, không phải chi tiết trang trí. Nó ảnh hưởng cả call graph và phân tích dữ liệu.

## 12. Filesystem, mạng và cơ sở dữ liệu nằm ngoài đồ thị mã nguồn

Ví dụ:

```java
static String readConfig(java.nio.file.Path file)
        throws java.io.IOException {
    return java.nio.file.Files.readString(file);
}
```

Phần lớn tính chất của lời gọi `readString` phụ thuộc vào **trạng thái bên ngoài**:

- Tệp có tồn tại, là tệp thường hay là liên kết tượng trưng?
- Người chạy ứng dụng có quyền đọc không?
- Nội dung có bị process khác sửa trong lúc đọc không?
- Encoding và định dạng có phù hợp không?
- Filesystem có đang gặp lỗi I/O không?

Một analyzer chỉ nhìn source không thể tự biết câu trả lời trên mọi server trong tương lai. Nó có thể dùng mô hình bảo thủ “lời gọi có thể ném `IOException`” và để nội dung đọc vào một miền giá trị không biết, hoặc dùng giả định cụ thể từ cấu hình/deployment.

### Cơ sở dữ liệu

```java
static void load(java.sql.Connection connection) throws java.sql.SQLException {
    try (java.sql.PreparedStatement ps =
             connection.prepareStatement("SELECT id FROM users WHERE id = ?")) {
        ps.setInt(1, 1);
        try (java.sql.ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

Kết quả phụ thuộc driver, schema, transaction, quyền, trạng thái dữ liệu, isolation level và kết nối mạng. Phân tích tĩnh có thể chứng minh rằng một câu lệnh dùng `PreparedStatement` cho giá trị dữ liệu **theo API đã mô hình**, nhưng không từ đó suy ra database có bảng `users`, tài khoản có quyền đọc hay transaction chắc chắn thành công.

**Phân biệt:** tính đúng đắn của cách dùng API trong mã Java và tính khả dụng/cấu hình của tài nguyên ngoài là **hai loại thuộc tính khác nhau**.

## 13. Thời gian, ngẫu nhiên, locale và cấu hình runtime

```java
static String message() {
    String mode = System.getProperty("app.mode", "dev");
    return mode + ":" + java.time.LocalDate.now();
}
```

Giá trị trả về phụ thuộc:

- System property `app.mode` khi chạy.
- Clock và timezone hệ thống được dùng để xác định ngày hiện tại.
- Cấu hình JVM và điều kiện chạy cụ thể.

Nếu một analyzer chọn mặc định `app.mode == "dev"` ở tất cả deployment, nó có thể bỏ sót hành vi xảy ra ở production. Nếu một kiểm thử chỉ chạy ở một timezone, nó chưa chứng minh đúng cho mọi timezone.

Ví dụ khác:

```java
String normalized = "I".toLowerCase(java.util.Locale.getDefault());
```

Kết quả chuyển chữ hoa/thường có thể phụ thuộc locale. Với mã định danh/giao thức cần kết quả ổn định, có thể phải chọn `Locale.ROOT` hoặc locale cụ thể phù hợp yêu cầu; không nên tùy ý coi default locale là một hằng số được chứng minh từ mã.

Đối với random, UUID, `System.nanoTime()` hoặc lịch scheduler, công cụ phải dùng mô hình/giả định về nguồn phi xác định. Việc một lần chạy thử luôn cho một kết quả **không chứng minh** lần chạy khác sẽ giống như vậy.

## 14. Concurrency và Java Memory Model: một vết đơn luồng là chưa đủ

Xét:

```java
final class Counter {
    int value;
    void increment() {
        value++; // Đọc, cộng, rồi ghi; không phải thao tác nguyên tử
    }
}
```

Nếu hai thread cùng gọi `increment()` trên **cùng đối tượng** mà không đồng bộ, có thể xảy ra **lost update**. Việc phân tích từng thread riêng như một chuỗi lệnh tuần tự không bao phủ mọi thứ tự xen kẽ và hiệu ứng visibility theo Java Memory Model.

Một số câu hỏi analyzer phải biết:

1. Hai tham chiếu ở hai thread có thể alias cùng một đối tượng không?
2. Những lệnh đọc/ghi nào xảy ra đồng thời và có xung đột?
3. Có quan hệ happens-before, lock hoặc đồng bộ phù hợp không?
4. Thư viện có thể tạo thread hoặc callback bất đồng bộ mà call graph chưa thấy không?
5. Những thuộc tính nào đã được mô hình hóa và thuộc tính nào ngoài phạm vi?

### `volatile` không khiến `value++` thành nguyên tử

```java
final class VolatileCounter {
    volatile int value;
    void increment() {
        value++;
    }
}
```

`volatile` mang các bảo đảm về visibility và ordering theo JMM, nhưng phép `++` gồm nhiều thao tác và không biến thành **một phép tăng nguyên tử** chỉ nhờ modifier. Khi cần tăng đếm an toàn giữa nhiều thread, có thể dùng `AtomicInteger.incrementAndGet()` hoặc cơ chế khóa phù hợp.

**May-alias không tự chứng minh data race.** Còn phải xem có ít nhất hai thao tác truy cập xung đột, khả năng đồng thời và các quan hệ đồng bộ. Ngược lại, một analyzer không có mô hình concurrency không nên đưa kết luận “không có data race” chỉ vì không phát hiện ghi trùng trong một luồng.

## 15. Tác động của ngoại lệ, finally và đóng tài nguyên

```java
static String firstLine(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.BufferedReader reader =
             java.nio.file.Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Để đánh giá rò rỉ tài nguyên và nullness của kết quả, cần phân biệt:

- `newBufferedReader` có thể không mở được tệp và ném `IOException`.
- `readLine` có thể trả `null` khi ở cuối luồng.
- `readLine` có thể ném ngoại lệ.
- Cấu trúc try-with-resources cố gắng đóng tài nguyên khi kết thúc scope theo ngữ nghĩa Java.
- Bản thân `close` có thể ném ngoại lệ; Java có quy tắc về **suppressed exceptions** khi cả thân try và close đều ném.

Một analyzer chỉ xét cạnh hoàn thành bình thường của `readLine` có thể bỏ qua tình huống ngoại lệ. Một analyzer tưởng `readLine` luôn trả chuỗi non-null có thể bỏ sót NPE ở nơi gọi kết quả.

### Đừng khái quát từ tên method

Không phải mọi API có tên `close` đều dùng cùng một state machine. Với resource abstract domain, công cụ có thể theo dõi `OPEN`, `CLOSED` và `MAYBE_CLOSED`, nhưng những quy tắc về “read sau close” và idempotence phụ thuộc **hợp đồng lớp cụ thể**.

Vì thế, chứng minh “không rò rỉ” thường cần mô hình **đường ngoại lệ, alias tài nguyên, callback giữ resource và hành vi close của thư viện**.

## 16. Môi trường không tin cậy và quy tắc bảo mật

Taint analysis theo dõi việc dữ liệu từ **source không tin cậy** có thể đến **sink nhạy cảm**:

```java
static void findUser(java.sql.Connection c, String userInput)
        throws java.sql.SQLException {
    String sql = "SELECT id FROM users WHERE name = '" + userInput + "'";
    try (java.sql.Statement s = c.createStatement()) {
        s.executeQuery(sql);
    }
}
```

Nếu `userInput` đến từ HTTP request hoặc nguồn tương tự, cách ghép chuỗi trực tiếp vào SQL có nguy cơ injection. Nhưng một analyzer chỉ nhìn hàm chưa chắc biết nguồn thực sự của `userInput`, chính sách kiểm tra đầu vào ở caller, loại SQL driver hay cấu hình truy cập.

Giải pháp theo API phù hợp cho **giá trị dữ liệu SQL**:

```java
static void safeFindUser(java.sql.Connection c, String userInput)
        throws java.sql.SQLException {
    try (java.sql.PreparedStatement ps = c.prepareStatement(
            "SELECT id FROM users WHERE name = ?")) {
        ps.setString(1, userInput);
        try (java.sql.ResultSet rows = ps.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getInt("id"));
            }
        }
    }
}
```

Sự khác biệt không chỉ ở đoạn code; một mô hình bảo mật cần biết API nào là sink, cách prepared statements xử lý bind parameters, dữ liệu nào được xem là không tin cậy, và liệu đầu vào có được dùng trong ngữ cảnh khác (SQL identifier, HTML, shell command…) hay không.

### Bộ lọc không phải “an toàn cho mọi ngữ cảnh”

Một hàm escape HTML không thay thế việc tham số hóa SQL; việc kiểm tra định dạng email không tự loại trừ dữ liệu nguy hiểm trong shell command. Analyzer có thể mắc lỗi nếu đánh dấu dữ liệu `SANITIZED` chung cho mọi sink sau một hàm xử lý chuỗi bất kỳ.

| Thiếu mô hình | Hệ quả có thể có |
| --- | --- |
| Không biết request handler là entry point | Bỏ sót source đầu vào |
| Không biết hàm tạo truy vấn là sink | Bỏ sót đường taint đến DB |
| Coi sanitizer bất kỳ làm sạch mọi ngữ cảnh | Bỏ sót lỗi ở sink khác |
| Gộp đường trusted/untrusted thành một trạng thái | Cảnh báo thừa đối với giá trị thật sự trusted |
| Không thấy tác dụng phụ của mutable builder | Mất luồng taint qua object alias |
| Không thấy config triển khai | Bỏ sót một API/đường gọi đang bật ở production |

Một cảnh báo taint chỉ xác định **nguy cơ theo luồng thông tin được mô hình**, không tự chứng minh exploit thành công. Ngược lại, không có cảnh báo không chứng minh dữ liệu đầu vào đã được xử lý an toàn ở mọi sink.

## 17. Trường hợp analyzer có thể chọn “không biết”

Khi gặp một lời gọi không có body hoặc thiếu dependency, một công cụ có thể:

- Suy ra một **trạng thái top/unknown** bao phủ nhiều giá trị có thể.
- Dùng summary thư viện có sẵn.
- Bỏ qua một số thuộc tính nằm ngoài scope và ghi nhận giới hạn.
- Dừng vì timeout, hết bộ nhớ hoặc ngân sách đường đi.
- Phân tích vùng nhỏ hơn hoặc đánh dấu phân tích chưa hoàn tất.

Không được coi mọi hành vi này như nhau.

| Phản ứng | Có thể có ý nghĩa | Cần kiểm tra |
| --- | --- | --- |
| Kết quả `UNKNOWN` của SMT solver | Không chứng minh được SAT hay UNSAT | Truy vấn, timeout, lý thuyết hỗ trợ |
| Trạng thái `TOP` trong miền trừu tượng | Có thể đại diện mọi giá trị thuộc miền đang xét | Thao tác cụ thể còn những khả năng nào |
| Không quét file/module | Không có kết quả cho vùng đó | Scope, build/exclusion |
| Rule không được bật | Không kiểm tra thuộc tính của rule đó | Rule set, profile, version |
| Tóm tắt hàm không biết side effect | Có thể phải nới rộng trạng thái heap | Quy tắc xử lý hàm ngoài |
| Timeout nhưng có báo cáo một phần | Chỉ có kết luận trên một phần quá trình | Công cụ có đánh dấu incomplete không |

**Không báo cảnh báo** khác với **chứng minh không có lỗi**. Mức độ bảo đảm phải được gắn với định nghĩa thuộc tính, coverage và các giả định thực tế.

## 18. Vì sao phân tích tĩnh không thể thay thế hoàn toàn chạy thử?

Có những giới hạn sâu hơn chỉ là thiếu CPU:

1. **Đường đi và trạng thái vô hạn hoặc rất lớn:** vòng lặp, đệ quy, heap động và dữ liệu không giới hạn làm khám phá toàn bộ rất tốn kém.
2. **Thông tin chỉ xuất hiện ở deployment:** key/certificate, dữ liệu DB, chính sách mạng, quyền truy cập, timezone hoặc plugin không nằm trong bản source.
3. **Môi trường có thể thay đổi:** process khác sửa file, hệ thống mạng lỗi, thread mới xuất hiện, cấu hình bị cập nhật.
4. **Thuộc tính tổng quát có giới hạn quyết định:** không tồn tại thuật toán tổng quát vừa dừng vừa quyết định đúng mọi tính chất hành vi phi tầm thường cho mọi chương trình đủ mạnh về tính toán. Trong thực tế, công cụ dùng abstraction, giới hạn phạm vi hoặc chấp nhận không kết luận.

Điều này không làm phân tích tĩnh vô ích. Nó chỉ cho thấy công cụ cần phối hợp với **unit/integration tests, fuzzing, review, runtime monitoring và các giả định triển khai có thể kiểm chứng**. Mỗi phương pháp tạo một dạng bằng chứng khác nhau.

**Ví dụ:** unit test tái hiện được `ArithmeticException` với `value == 0` là bằng chứng lỗi thật của một đầu vào. Phân tích tĩnh có thể xem xét nhiều đường hơn test nhưng không nhất thiết đưa được input cụ thể. Dynamic test không thể tự chứng minh an toàn trên mọi đầu vào chỉ nhờ một số lần chạy thành công.

## 19. Phân biệt precision với thiếu mô hình

Hai tình huống trông giống nhau trên dashboard nhưng nguyên nhân khác:

### Trường hợp A — Mô hình bảo thủ nhưng thô

```java
static int choose(boolean flag) {
    int x = flag ? 1 : 3;
    if (x == 2) {
        return 10 / (x - 2);
    }
    return x;
}
```

Miền khoảng tại điểm join có thể tính `x ∈ [1,3]`, bao gồm giá trị 2 không thực sự đến được. Một analyzer chỉ dựa trên miền khoảng có thể cảnh báo chia cho 0. Đây là **khả năng false positive do xấp xỉ mất độ chính xác**, dù mô hình toán tử chia và giá trị đầu vào thực được xây đúng.

### Trường hợp B — Bỏ sót hành vi thực

```java
static void callExternal(Callback callback) {
    callback.run();
}
```

Giả sử `Callback.run()` có một implementation sẽ ghi trường shared hoặc ném ngoại lệ, nhưng call graph của analyzer không chứa implementation ấy vì nó chỉ được nạp động. Khi đó công cụ có thể bỏ sót một hành vi thật. Đây là **thiếu coverage/mô hình**, không thể sửa chỉ bằng cách tăng độ chính xác của interval domain.

| Chỉ dấu | Xấp xỉ quá thô | Mô hình bỏ sót hành vi |
| --- | --- | --- |
| Tập khả năng | Thường **quá rộng** | Có thể **quá hẹp** |
| Loại sai sót nổi bật | False positive | False negative |
| Hướng khắc phục | Miền dữ liệu tốt hơn, path/context sensitivity, refinement | Mở rộng call graph, framework/library/native models, scope |
| Khi đánh giá | Chứng minh đường bị báo bất khả thi | Tìm hành vi thực nhưng không được phân tích |

Trong thực tế, một công cụ có thể vừa mất precision ở một vùng, vừa thiếu coverage ở vùng khác. Không nên gán tất cả cảnh báo sai cho một nguyên nhân duy nhất.

## 20. Bài thực hành Java độc lập: kết quả nào có thể chứng minh?

Tạo file `ModelLimitsLab.java`:

```java
import java.util.Locale;

public final class ModelLimitsLab {
    private ModelLimitsLab() {}

    static final class Holder {
        String text;
        Holder(String text) {
            this.text = text;
        }
    }

    static int overflow() {
        return Integer.MAX_VALUE + 1;
    }

    static boolean nanCheck(double value) {
        return value != value;
    }

    static void mutate(Holder receiver) {
        receiver.text = null;
    }

    static String callWithAlias() {
        Holder first = new Holder("safe");
        Holder second = first;
        mutate(second);
        return first.text;
    }

    static String runtimeMode() {
        return System.getProperty("sample.mode", "default");
    }

    static String lowerInRootLocale(String input) {
        return input.toLowerCase(Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println("overflow=" + overflow());
        System.out.println("nan=" + nanCheck(Double.NaN));
        System.out.println("aliasNull=" + (callWithAlias() == null));
        System.out.println("rootLocale=" + lowerInRootLocale("JAVA"));
        System.out.println("mode=" + runtimeMode());
    }
}
```

Biên dịch và chạy:

```bash
javac ModelLimitsLab.java
java ModelLimitsLab
```

Đầu ra trong môi trường **không truyền** thuộc tính hệ thống `sample.mode`:

```text
overflow=-2147483648
nan=true
aliasNull=true
rootLocale=java
mode=default
```

Sau đó chạy:

```bash
java -Dsample.mode=production ModelLimitsLab
```

Dòng cuối thành `mode=production`; những dòng trước vẫn giống ví dụ. Phân tích tĩnh chỉ nhìn `runtimeMode()` mà không có hợp đồng về system properties phải tính đến việc môi trường có thể cung cấp giá trị khác mặc định.

### Phân tích ba tầng

| Dòng mã | Phụ thuộc chính | Nguy cơ kết luận sai nếu... |
| --- | --- | --- |
| `Integer.MAX_VALUE + 1` | Mô hình số nguyên Java | Giả định cộng không overflow |
| `value != value` với NaN | Mô hình floating point | Áp dụng luật của số thực toán học |
| `mutate(second)` | Side effect, heap, alias | Coi tham số chỉ thay đổi bản sao local hoặc hàm thuần |
| `toLowerCase(Locale.ROOT)` | Contract thư viện và locale được chọn | Giả định mọi phép đổi chữ thường độc lập locale mà không xét lời gọi |
| `System.getProperty(...)` | Môi trường chạy và thư viện | Coi default luôn là giá trị runtime |

### Bước mở rộng

Thêm:

```java
static int risky(String raw) {
    int n = Integer.parseInt(raw);
    return 100 / n;
}
```

Hãy liệt kê những input gây kết quả bình thường, `NumberFormatException` và `ArithmeticException`. Kiểm tra bằng test có xử lý ngoại lệ, không nên để việc crash kết thúc các thử nghiệm khác. Nếu có công cụ phân tích trong dự án, quan sát cảnh báo mà không tự giả định công cụ chắc chắn phát hiện mọi trường hợp.

## 21. Quy trình đọc cảnh báo có xét mô hình và môi trường

Khi công cụ báo `possible null dereference`, `division by zero`, `resource leak`, `tainted data` hoặc một rủi ro concurrency, thực hiện:

1. **Định danh cảnh báo:** tên công cụ, phiên bản, rule ID, mức nghiêm trọng, loại thuộc tính và vị trí source/bytecode.
2. **Khoanh phạm vi mã:** method, caller, đường CFG, exception edges, classpath, source set và các dependency thật sự được phân tích.
3. **Xác định mô hình ngôn ngữ:** `int`/`long`, float, null, kiểu runtime, class loading, heap, JMM… có được hỗ trợ đúng phần đang xét?
4. **Xác định mô hình thư viện:** có body, source attach, summary, annotation hoặc hợp đồng nào được dùng? Có callback, alias hoặc side effect ẩn không?
5. **Xác định giả định môi trường:** input đến từ đâu, OS/DB/file/network/timezone, quyền, profile hoặc các plugin runtime là gì?
6. **Tách khả năng với bằng chứng:** trạng thái trừu tượng chỉ “có thể” gây lỗi hay có đường khả thi và test tái hiện?
7. **Thử phản ví dụ:** với một cảnh báo có vẻ sai, tìm bất biến/ngữ cảnh loại trừ đường; với cảnh báo có vẻ đúng, tạo test tối giản không làm thay đổi đặc tính quan trọng.
8. **Ghi kết luận có kiểm chứng:** true positive, false positive hoặc needs investigation; chỉ suppress với bằng chứng và phạm vi rõ ràng.

### Mẫu ghi chú triage

```text
Tool / version   :
Rule ID          :
Commit / JDK     :
Source / bytecode:
Classpath / libs :
Observed warning :
Risky operation  :
Relevant CFG path:
Language modeling assumptions:
Library / callback summary:
Runtime environment assumptions:
Reproduction evidence:
Conclusion       : true positive / false positive / needs investigation
Follow-up action :
```

Một cảnh báo chưa tái hiện được không tự động là false positive. Có thể bạn chưa tạo đúng input, dependency, đường gọi, cấu hình hoặc thứ tự thread để kích hoạt. Ngược lại, một cảnh báo `SAT` trong mô hình ký hiệu không tự động chứng minh lỗi thật nếu công thức dùng giả định không tương ứng JVM.

## 22. Tích hợp vào IDE, build, CI mà không nói quá về bảo đảm

| Bối cảnh | Tác dụng của phân tích | Giới hạn cần kiểm tra |
| --- | --- | --- |
| **IDE** | Phản hồi sớm, điều hướng tới đường dùng nguy hiểm | Có thể chỉ thấy một phần dự án, classpath hoặc trạng thái chưa build |
| **Build cục bộ** | Phân tích trên source/bytecode đồng bộ với build | JDK, compiler, annotation processors, test/generated code và dependency |
| **CI** | Kiểm tra nhất quán trên commit, áp quality gate | Cache, scope, tool version, profile, thời gian và resource limit |
| **Production monitoring** | Quan sát hành vi thật sau deploy | Chỉ thấy những lần chạy và tín hiệu được thu thập; không thay thế proof |

Một số công cụ phổ biến:

- **SpotBugs:** thường phân tích bytecode; cần các class/dependency và mô hình detector phù hợp.
- **PMD:** thường kiểm tra mã nguồn/AST cùng khả năng phân giải kiểu; năng lực phân tích dữ liệu tùy rule/version.
- **Error Prone:** kiểm tra trong quá trình compiler Java làm việc; không mặc định mọi checker giải bài toán liên thủ tục.
- **Nền tảng báo cáo như SonarQube:** tập hợp issues và quality gate; phạm vi bảo đảm tùy analyzer/rule được cấu hình.

Không khẳng định những công cụ này “đã xác minh toàn bộ ứng dụng” chỉ vì dashboard không còn issues. Một rule checker có thể phát hiện một số mẫu lỗi hữu ích mà không được thiết kế như phép chứng minh sound cho mọi đường Java.

### Checklist tính tái lập

| Yếu tố | Cần ghi lại |
| --- | --- |
| Phiên bản mã | Commit/hash và branch cụ thể |
| Trình biên dịch | JDK, release/source/target và cách build |
| Dependencies | Phiên bản thư viện, classpath/module path |
| Analyzer | Tên, phiên bản, rule set, plugin/config |
| Phạm vi | Source sets, exclusions, generated code, tests |
| Kết quả | Cảnh báo, số lượng, severity, baseline và điều kiện lọc |
| Hạn mức | Timeout, memory, path depth, analysis completion |
| Môi trường giả định | Profile, properties, DB/files/network nếu rule phụ thuộc |

Khi thay đổi tool version, JDK hoặc classpath, số lượng cảnh báo có thể đổi chỉ do **độ chính xác, mô hình thư viện hoặc phạm vi quét thay đổi**, chưa chắc vì chất lượng mã nghiệp vụ tăng hay giảm. Duy trì build/scan tái lập giúp phân biệt hai nguyên nhân.

## 23. Bài tập tình huống

### Bài A — Mô hình số nguyên

Cho:

```java
static boolean alwaysLarger(int x) {
    return x + 1 > x;
}
```

1. Hãy tìm một giá trị `x` làm kết quả là `false`.
2. Giải thích vì sao phép phân tích theo số nguyên toán học sẽ suy luận sai.
3. Nêu cách diễn giải trừu tượng hoặc SMT bit-vector tránh sai lầm.

**Đối chiếu:** `x = Integer.MAX_VALUE` cho kết quả `false` vì `x + 1` quấn thành `Integer.MIN_VALUE`.

### Bài B — Library contract và ngoại lệ

Cho:

```java
static int parse(String raw) {
    return Integer.parseInt(raw);
}
```

Hãy liệt kê điều cần biết để phân tích: các chuỗi được chấp nhận, đầu vào null, số quá miền `int`, exception và điều kiện từ caller. Sau đó thảo luận tác hại nếu summary luôn cho một `int` bất kỳ mà **không có exceptional exit**.

### Bài C — Reflection và môi trường class loading

Cho:

```java
static Object create(String name) throws ReflectiveOperationException {
    return Class.forName(name).getDeclaredConstructor().newInstance();
}
```

1. Nếu `name` lấy từ property lúc chạy, call graph cần biết gì?
2. Closed-world assumption có thể dẫn tới false negative thế nào?
3. Một mô hình quá bảo thủ có thể tạo false positive ra sao?
4. Bạn sẽ ghi giả định triển khai nào khi đánh giá báo cáo?

### Bài D — Alias và ngoại lệ

Cho:

```java
static void clear(StringBuilder data) {
    data.setLength(0);
}

static int example() {
    StringBuilder a = new StringBuilder("123");
    StringBuilder b = a;
    clear(b);
    return a.length();
}
```

1. Dự đoán kết quả thực tế.
2. Vì sao một summary “clear không sửa đối tượng” không đúng?
3. Giải thích thêm điều gì phải kiểm tra nếu `clear` nằm trong thư viện chưa có source.

**Đối chiếu:** kết quả là 0; `a` và `b` giữ tham chiếu tới cùng `StringBuilder`.

### Bài E — Timezone và môi trường

Cho:

```java
static java.time.LocalDate today() {
    return java.time.LocalDate.now();
}
```

Phân tích tĩnh có thể chứng minh điều gì về kiểu trả về và luồng điều khiển? Có thể chứng minh **ngày cụ thể** cho mọi server không? Nếu nghiệp vụ phụ thuộc một timezone cố định, cần thay đổi API/thiết kế thế nào để môi trường chạy không trở thành giả định ẩn?

### Bài F — Hai kết quả quét không giống nhau

Một cảnh báo chỉ xuất hiện trong CI, không xuất hiện khi mở dự án trong IDE. Hãy nêu ít nhất sáu dữ kiện cần đối chiếu: commit, JDK, build bytecode, classpath, rule version, exclusions, generated code, plugin/cache và các hạn mức. Phân biệt trường hợp **mô hình khác nhau** với trường hợp **đường lỗi mới thật sự được đưa vào code**.

### Bài G — Phân tích đường vào bảo mật

Cho một ứng dụng web thực tế có helper ghép SQL từ chuỗi. Hãy truy tìm **source**, **data-flow/alias**, **sink**, hợp đồng thư viện, sanitizer và cấu hình DB. Đề xuất cách loại bỏ việc ghép giá trị vào SQL bằng prepared statement. Chỉ kết luận false positive nếu có bằng chứng đường nguy hiểm không khả thi; không dựa vào việc request mẫu của bạn chưa gây lỗi.

### Bài H — Xây một bảng giới hạn cho công cụ đang dùng

Chọn một rule Java thật sự đang chạy trên dự án. Không cần công cụ mới. Lập bảng:

| Phạm vi | Bằng chứng/giới hạn |
| --- | --- |
| Ngôn ngữ | Kiểu/biểu thức/exception nào được rule phân tích? |
| Thư viện | Summary và dependency nào được tính đến? |
| Môi trường | Input/OS/DB/network/config nào được giả định? |
| Đường đi | CFG, callback, reflection, concurrency nào trong scope? |
| Kết luận | Điều được chứng minh; điều vẫn unknown |
| Kiểm chứng | Test, stack trace, hợp đồng hoặc tài liệu rule phù hợp |

Nếu công cụ không phát sinh cảnh báo ở ví dụ, ghi lại **kết quả không có issue trong cấu hình đang xét**; không bịa rule ID hoặc mặc định đã chứng minh an toàn.

## 24. Những ngộ nhận cần tránh

1. **“Phân tích tĩnh có mã nguồn là biết mọi hành vi runtime.”** Sai: class loading, thư viện, external state và concurrency có thể nằm ngoài mô hình.
2. **“Không có cảnh báo nghĩa là đã chứng minh ứng dụng không có lỗi.”** Cần biết phạm vi, thuộc tính và giả định.
3. **“Soundness nghĩa là không bao giờ báo thừa.”** Soundness về thuộc tính an toàn có thể đi cùng các cảnh báo bảo thủ.
4. **“Java `int` chỉ tuân theo số nguyên toán học.”** Phải xét độ rộng bit và overflow.
5. **“Mọi phép chia cho 0 đều ném ngoại lệ.”** Phân biệt số nguyên với floating point.
6. **“Kiểu tĩnh `Object[]` cho phép lưu mọi đối tượng vào mảng runtime.”** Java còn kiểm tra kiểu mảng thật.
7. **“Hàm thư viện không có source nên chắc không có side effect.”** Không thể kết luận khi thiếu contract.
8. **“Annotation về null luôn được mọi công cụ hiểu giống nhau.”** Phụ thuộc đặc tả và analyzer.
9. **“Reflection không có call site rõ thì code không được gọi.”** Runtime vẫn có thể gọi động.
10. **“`volatile` biến phép tăng `++` thành atomic.”** Không.
11. **“Một sanitizer an toàn cho mọi sink.”** An toàn phải đúng ngữ cảnh.
12. **“Không tái hiện được ngay tức là false positive.”** Có thể thiếu input, môi trường hoặc thứ tự thread.
13. **“SAT một đường ký hiệu chắc chắn là lỗi production.”** Cần mô hình và bằng chứng thực thi phù hợp.
14. **“UNKNOWN là bằng chứng không có lỗi.”** UNKNOWN nghĩa là chưa đủ kết luận.
15. **“Dashboard không đổi nghĩa là deployment không đổi.”** Runtime config, library, dữ liệu và quyền có thể đã khác.

## 25. Câu hỏi tự kiểm tra cuối bài

1. Phân biệt **hành vi của Java/JVM**, **summary thư viện** và **giả định môi trường** bằng một ví dụ cho mỗi loại.
2. Khi nào kết luận “không có lỗi” từ một static analyzer có giá trị, và giới hạn của kết luận nằm ở đâu?
3. Vì sao `Integer.MAX_VALUE + 1` là phép thử tốt để phát hiện mô hình số nguyên sai?
4. Tại sao `Double.NaN == Double.NaN` khác với luật phản xạ của số thực toán học?
5. Một analyzer chỉ thấy kiểu `Object[]` có thể bỏ sót ngoại lệ nào và vì sao?
6. Nếu `Class.forName` nhận chuỗi từ cấu hình, cần bằng chứng nào để xác định call targets?
7. Những tác dụng phụ nào một lời gọi thư viện có thể gây ra ngoài việc trả giá trị?
8. Vì sao lambda, callback và dependency injection có thể làm đồ thị gọi chưa đầy đủ?
9. Tại sao dùng `System.getProperty` hoặc `LocalDate.now()` khiến kết quả phụ thuộc môi trường?
10. Phân tích alias như thế nào khi hai thread có thể dùng chung một đối tượng? Điều gì còn thiếu để kết luận data race?
11. Nếu một tool chỉ báo `MAYBE_NULL`, bạn đã có chứng cứ null dereference thực sự chưa?
12. Cách xử lý một kết quả solver `UNKNOWN` khác `UNSAT` thế nào?
13. Những hạn chế nào của thư viện hoặc môi trường có thể gây false negative, và những xấp xỉ nào có thể gây false positive?
14. Tại sao prepared statements không tự chứng minh database có quyền truy cập hoặc truy vấn sẽ thành công?
15. Khi so sánh kết quả IDE và CI, bạn phải giữ cố định hoặc ghi lại những biến số nào?

**Ghi nhớ:** Giá trị của kết quả phân tích tĩnh Java phụ thuộc không chỉ vào **thuật toán** mà còn vào **mô hình ngôn ngữ/JVM, hợp đồng thư viện/framework và giả định môi trường chạy**. Một mô hình đúng nhưng quá thô có thể cảnh báo thừa; một mô hình bỏ sót hành vi thực có thể bỏ sót lỗi. Đọc cảnh báo đáng tin cậy nghĩa là xác định rõ **thuộc tính đang kiểm tra, những đường đi và hành vi được bao phủ, điều kiện được giả định, kết quả chưa biết**, rồi đối chiếu bằng test, tài liệu API, cấu hình build và môi trường triển khai. Chỉ trong những ranh giới đã xác minh ấy mới nên diễn đạt một kết luận như một **bảo đảm**.
