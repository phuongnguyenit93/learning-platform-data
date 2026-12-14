# Phân biệt phân tích mã với phát hiện mã trùng và kiểm tra dependency

> **Bối cảnh:** Bài thuộc chương **Phân loại** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật, đánh giá false positive và tích hợp công cụ Java vào IDE, build, CI. Bài này giải thích cách phân biệt ba loại kết quả dễ bị gom chung trong một báo cáo chất lượng phần mềm: **phân tích mã**, **phát hiện mã trùng**, **kiểm tra dependency**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích đối tượng, câu hỏi chính và đầu ra của ba nhóm kiểm tra.
2. Nhận diện một báo cáo thuộc nhóm nào, kể cả khi chúng cùng xuất hiện trên một dashboard.
3. Hiểu điểm giao nhau: clone detection có thể là một dạng phân tích tĩnh; dependency scanning có thể được kết hợp với code analysis nhưng thường dựa trên dữ liệu thành phần và advisory.
4. Đánh giá đúng một cảnh báo, xác minh bằng chứng và chọn cách xử lý, tránh hiểu sai “trùng lặp”, “có lỗi” và “phiên bản bị ảnh hưởng”.
5. Đề xuất vị trí phù hợp cho mỗi loại kiểm tra trong IDE, build và CI của dự án Java.

## 1. Ba câu hỏi khác nhau trong cùng một dự án Java

Giả sử báo cáo chất lượng của một dịch vụ Java có ba phát hiện:

- **A:** `OrderService.java` có đường đi gọi `customer.getName()` khi `customer == null`.
- **B:** `CustomerFormatter.java` và `VendorFormatter.java` chứa hai khối xử lý có 22 dòng gần giống nhau.
- **C:** Bản build kéo theo một dependency bắc cầu có phiên bản thuộc dải phiên bản được nêu trong một khuyến cáo bảo mật.

Ba phát hiện tương ứng với các câu hỏi sau:

| Hoạt động | Câu hỏi chính | Đối tượng phân tích | Kết quả điển hình |
| --- | --- | --- | --- |
| **Phân tích mã (code analysis)** | Mã có hành vi, đường đi, trạng thái hoặc cách dùng API nào có thể gây lỗi hay vi phạm quy tắc? | Mã nguồn, AST, bytecode, kiểu, đồ thị luồng điều khiển và dữ liệu | Rule ID, dòng lệnh, đường đi hoặc điều kiện gây nguy cơ |
| **Phát hiện mã trùng (clone detection)** | Những vùng mã nào giống nhau hoặc tương tự nhau? | Đoạn nguồn, token, AST, một số biểu diễn cấu trúc/ngữ nghĩa | Cặp/nhóm đoạn mã trùng, vị trí, số dòng, mức tương tự |
| **Kiểm tra dependency (dependency analysis/scanning)** | Ứng dụng dùng những thành phần nào và các thành phần đó có vấn đề đã biết nào? | Đồ thị dependency, tọa độ gói, phiên bản đã resolve, SBOM, advisory hoặc giấy phép | Tên artifact/phiên bản, đường phụ thuộc, advisory, phương án xử lý |

**Cần phân biệt mục tiêu, không áp đặt ranh giới tuyệt đối.** Phát hiện mã trùng vẫn là một dạng phân tích tĩnh vì đọc mã mà không cần chạy ứng dụng. Một nền tảng SAST hoặc quality platform có thể kết hợp cả ba nhóm. Nhưng **cảnh báo lỗi logic**, **tỉ lệ mã trùng** và **thư viện khớp advisory** là ba loại bằng chứng khác nhau, không thể tự động quy đổi lẫn nhau.

Một cách nhớ nhanh:

- **Phân tích mã:** “Đoạn này **có thể làm gì sai**?”
- **Mã trùng:** “Đoạn này **giống đoạn nào khác**?”
- **Dependency:** “Bản build **mang theo những thành phần nào, với những rủi ro gì**?”

## 2. Phân tích mã: suy luận về chương trình

Phân tích mã bao gồm quy tắc đơn giản dựa trên cú pháp hoặc kiểu, đến phân tích liên thủ tục sử dụng **CFG (control-flow graph)**, **data flow**, **abstract interpretation**, truy vết nguồn–đích dữ liệu bảo mật và phân tích **bytecode JVM**. Mục tiêu là suy luận tính chất của chương trình từ biểu diễn mã, **không cần thực thi chương trình đích với dữ liệu thử nghiệm**.

Xét ví dụ Java:

```java
final class OrderService {
    static String customerLabel(Customer customer, boolean showLabel) {
        if (customer == null && !showLabel) {
            return "Không có khách hàng";
        }
        return customer.getName().trim();
    }
}
```

Nếu `customer == null` và `showLabel == true`, điều kiện `if` sai; chương trình tới `customer.getName()` và phát sinh `NullPointerException`. Công cụ phân tích đủ khả năng có thể suy ra điều này từ nhánh điều khiển và trạng thái tham chiếu.

Điều kiện lỗi là một **đường đi có thể xảy ra**, không liên quan đến việc mã có được sao chép ở file khác hay không. Một cách sửa có thể là:

```java
static String customerLabel(Customer customer, boolean showLabel) {
    if (!showLabel) {
        return "";
    }
    if (customer == null) {
        return "Không có khách hàng";
    }
    return customer.getName().trim();
}
```

Chuỗi trả về và ý nghĩa của `showLabel` phải được xác nhận theo yêu cầu nghiệp vụ. Công cụ chỉ ra chỗ thiếu bảo vệ; nó không thể thay người phát triển quyết định hợp đồng API.

### Công cụ suy luận như thế nào?

```mermaid
flowchart TD
    A["Source Java hoặc bytecode JVM"] --> B["Biểu diễn AST / CFG / call graph"]
    B --> C["Theo dõi điều kiện, giá trị và luồng dữ liệu"]
    C --> D["Kiểm tra quy tắc"]
    D --> E["Cảnh báo tại vị trí mã và bằng chứng liên quan"]
```

Không phải mọi công cụ đều đi qua đầy đủ các bước. Kiểm tra style có thể dùng AST; phân tích mã đã biên dịch có thể đọc bytecode; phân tích bảo mật cần thêm mô hình `source`, `sink`, `sanitizer`. Một số phương pháp theo dõi giá trị trừu tượng như `Null`, `NonNull`, `MaybeNull` để bao phủ nhiều trạng thái.

Đặc điểm cần ghi nhớ:

| Nội dung | Với phân tích mã |
| --- | --- |
| **Đầu vào** | Source, AST, bytecode, symbol/type và cấu hình quy tắc |
| **Kết quả** | Quy tắc vi phạm; đường đi hoặc giá trị có thể gây lỗi |
| **Cách xác minh** | Xem nhánh, dữ liệu, tiền điều kiện, lời gọi và khả năng đến được điểm báo lỗi |
| **Cách xử lý** | Sửa logic, điều kiện bảo vệ, API, hợp đồng kiểu hoặc mô hình phân tích |
| **False positive** | Ví dụ công cụ không biết một ràng buộc khiến đường đi gây lỗi thực tế không thể đến được |
| **Giới hạn** | Reflection, thư viện chưa mô hình hóa, dynamic loading, chi phí phân tích, false negative |

**Không có cảnh báo không phải là chứng minh mã tuyệt đối không lỗi.** Công cụ có thể dùng heuristic, giới hạn độ sâu hoặc thiếu mô hình cho một số cơ chế thực thi.

## 3. Phát hiện mã trùng: tìm sự tương tự giữa các đoạn triển khai

**Clone detection** tìm các đoạn code có biểu diễn giống hoặc gần giống nhau. Nó hữu ích để phát hiện sao chép thủ công, chi phí bảo trì khi sửa cùng logic ở nhiều nơi và trường hợp một lỗi được nhân bản qua nhiều file.

Ví dụ:

```java
final class CustomerFormatter {
    static int normalizeLevel(int level) {
        if (level < 0) return 0;
        if (level > 5) return 5;
        return level;
    }
}

final class VendorFormatter {
    static int normalizeLevel(int level) {
        if (level < 0) return 0;
        if (level > 5) return 5;
        return level;
    }
}
```

Công cụ có thể đánh dấu hai thân phương thức là trùng. **Điều đó không chứng minh có exception, lỗi bảo mật hoặc đầu vào gây sai kết quả.** Nó chỉ tạo một cơ sở để xem có nên dùng chung phần logic hay không.

Nếu hai miền nghiệp vụ thực sự tuân theo một quy tắc chung, ta có thể trích xuất:

```java
final class LevelRules {
    private LevelRules() {}

    static int clampToFive(int level) {
        return Math.max(0, Math.min(5, level));
    }
}
```

Nếu mức khách hàng và mức nhà cung cấp có kế hoạch phát triển riêng, việc gom lại sẽ gây coupling: sửa giới hạn cho một nhóm có thể vô tình thay đổi nhóm kia. **Đừng refactor chỉ vì điểm duplication cao; hãy xem quan hệ nghiệp vụ và lý do thay đổi của các đoạn mã.**

### Phân loại clone

| Loại clone | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Type 1** | Gần như trùng chính xác sau khi bỏ khác biệt khoảng trắng/comment | Hai khối lệnh tương ứng giống hệt |
| **Type 2** | Cùng cấu trúc, khác tên định danh hoặc literal | `total = price * qty` và `sum = cost * count` |
| **Type 3** | Gần giống, có chèn, xóa hoặc sửa một số lệnh | Một bản sao được thêm kiểm tra hoặc log |
| **Type 4** | Tương đương chức năng nhưng khác cách cài đặt | Hai cách tính cùng kết quả trên cùng miền đầu vào |

Đây là cách phân loại được dùng rộng rãi trong nghiên cứu và thực hành, **không phải cam kết** rằng mọi công cụ đều nhận diện được bốn loại. Type 4 rất khó nhận diện chắc chắn với chương trình tổng quát vì yêu cầu suy luận ngữ nghĩa.

### Các kỹ thuật so khớp thường gặp

- **So sánh văn bản/dòng:** đơn giản và dễ giải thích, có thể nhạy với định dạng.
- **So sánh token:** chuẩn hóa định dạng, đôi khi chuẩn hóa tên biến/literal để phát hiện nhiều biến thể hơn.
- **So sánh AST:** dùng cấu trúc cú pháp để đối chiếu những đoạn mã.
- **So sánh cấu trúc sâu hơn:** khai thác đồ thị phụ thuộc hoặc đặc trưng ngữ nghĩa, thường tốn tài nguyên và có giới hạn độ chính xác.

Scanner thường cho chỉnh **ngưỡng số dòng/token**, **mức tương tự**, **phạm vi file** và **đường dẫn loại trừ**. Ngưỡng quá thấp tạo nhiều phát hiện không hữu ích; ngưỡng quá cao bỏ sót các bản sao có sửa đổi nhỏ. Code sinh tự động, test fixture và boilerplate có thể làm tỷ lệ duplication tăng dù không nhất thiết tạo vấn đề bảo trì.

Báo cáo clone có thể gồm cặp đường dẫn, khoảng dòng, mức tương tự và số dòng trùng. Cần phân biệt:

- **Clone đúng:** hai đoạn thực sự tương tự theo định nghĩa của công cụ.
- **Khuyến nghị refactor có hợp lý không:** phụ thuộc vào tính độc lập nghiệp vụ, sự ổn định của abstraction và chi phí sửa đổi.

Hai câu hỏi này **không tương đương**. Một phát hiện clone đúng vẫn có thể dẫn đến quyết định **giữ riêng có chủ đích**.

## 4. Kiểm tra dependency: thành phần nào đang ở trong bản build?

Một ứng dụng Java có thể sử dụng thư viện trực tiếp, dependency bắc cầu, plugin build và các thành phần ở nhiều scope khác nhau. **Dependency checking** quan tâm đồ thị thành phần, tọa độ, phiên bản đã giải quyết (*resolved versions*), license, chính sách và dữ liệu tư vấn bảo mật.

**Software Composition Analysis (SCA)** thường dùng để gọi hoạt động nhận diện các thành phần phần mềm bên thứ ba và đối chiếu lỗ hổng hoặc chính sách. Trong thực tế, “kiểm tra dependency” có thể rộng hơn quét CVE: nó còn gồm kiểm kê phiên bản, vấn đề giấy phép, tình trạng không còn duy trì, xung đột và dữ liệu **SBOM (Software Bill of Materials)**.

### Dependency trực tiếp và bắc cầu

Giả sử `pom.xml` có khai báo minh họa sau:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>order-client</artifactId>
        <version>2.0.0</version>
    </dependency>
</dependencies>
```

`com.example:order-client` chỉ là tọa độ **giả định** phục vụ ví dụ, không ám chỉ một thư viện hay advisory có thật. Một đồ thị phụ thuộc có thể là:

```text
order-service
└── order-client:2.0.0        (trực tiếp)
    └── json-helper:1.4.0     (bắc cầu)
```

Giả sử có advisory nói `json-helper:1.4.0` thuộc nhóm phiên bản bị ảnh hưởng. Dù nhóm không khai báo `json-helper` trong `pom.xml`, nó vẫn có thể đi vào build qua `order-client`. Vì vậy, chỉ xem các thẻ `<dependency>` được viết trực tiếp **không đủ** để xác định thành phần thực tế.

Lưu ý: **các tên, phiên bản và advisory ở ví dụ đều được đặt giả định**. Không suy ra chúng tồn tại hay có lỗ hổng.

### Một quy trình kiểm tra dependency điển hình

```mermaid
flowchart TD
    A["POM/Gradle, lockfile, artifact, SBOM"] --> B["Resolve thành phần và phiên bản thực tế"]
    B --> C["Đối chiếu advisory, license, policy"]
    C --> D["Xác minh phạm vi và bối cảnh sử dụng"]
    D --> E["Báo cáo thành phần, đường phụ thuộc, hướng xử lý"]
```

Tùy công cụ, dữ liệu đầu vào có thể là bản khai báo Maven/Gradle, đồ thị đã resolve, file JAR, container image hoặc SBOM. Cần biết scanner phân tích **khai báo** hay **artifact cuối cùng**, vì dependency trong `test` scope không nhất thiết nằm ở runtime, và conflict resolution có thể chọn phiên bản khác so với yêu cầu ban đầu.

Các trường nên có trong kết quả:

| Trường dữ liệu | Ý nghĩa |
| --- | --- |
| Tọa độ thành phần và **phiên bản đã resolve** | Xác định artifact chính xác |
| Đường dẫn phụ thuộc | Biết thành phần đi vào từ đâu, direct hay transitive |
| Advisory ID / nguồn khuyến cáo | Kiểm tra dải phiên bản bị ảnh hưởng và điều kiện kích hoạt |
| Mức độ nghiêm trọng | Hỗ trợ ưu tiên nhưng không tự chứng minh ứng dụng khai thác được |
| Phiên bản được sửa hoặc workaround | Lập kế hoạch nâng cấp, thay thế hoặc giảm thiểu |
| Scope / cấu hình / giấy phép | Đánh giá ảnh hưởng runtime, chính sách hoặc pháp lý |

**Phân biệt ba nhận định:**

1. **“Thư viện cũ”** chỉ có nghĩa phiên bản không mới nhất; chưa chứng minh có lỗ hổng.
2. **“Thư viện khớp một advisory”** là bằng chứng thành phần thuộc phạm vi được ghi nhận; chưa tự chứng minh ứng dụng có đường khai thác thực tế.
3. **“Ứng dụng có thể đi tới đoạn mã dễ tổn thương”** đòi hỏi bằng chứng về cách sử dụng, đường gọi và điều kiện hoạt động, có thể cần kết hợp phân tích mã với SCA.

Ngược lại, việc không tìm thấy lời gọi trực tiếp tới API bị ảnh hưởng cũng **chưa đủ** để loại bỏ cảnh báo: ứng dụng có thể gọi gián tiếp qua framework, reflection hoặc một thư viện trung gian.

### Điểm khác cốt lõi so với phân tích mã

Một bộ SCA có thể báo đúng thành phần và advisory **mà không suy luận toàn bộ luồng điều khiển của ứng dụng**; nó dựa vào metadata, dependency graph và dữ liệu khuyến cáo. Một công cụ phân tích mã có thể báo lỗi logic **khi tất cả dependency đều đã cập nhật**. Các kỹ thuật kiểm tra *reachability* kết hợp hai nguồn để đánh giá khả năng ứng dụng chạm tới đoạn code bị ảnh hưởng; kết luận phụ thuộc chất lượng mô hình call graph và giả định môi trường.

## 5. Đối chiếu đầy đủ: dữ liệu, bằng chứng và hành động

| Khía cạnh | Phân tích mã | Phát hiện mã trùng | Kiểm tra dependency |
| --- | --- | --- | --- |
| **Trọng tâm** | Lỗi/rủi ro/hành vi hoặc quy tắc mã | Độ giống giữa các triển khai | Thành phần, phiên bản và rủi ro đã biết |
| **Nguồn dữ liệu** | Source, AST, bytecode, symbol, CFG | Source, token, AST, đặc trưng mã | POM/Gradle, resolved graph, artifact, SBOM, advisory |
| **Cách suy luận** | Rule matching, data flow, abstract interpretation | So khớp/chuẩn hóa/đo tương tự | Định danh phiên bản, đối chiếu cơ sở dữ liệu và chính sách |
| **Đơn vị báo cáo** | Lệnh, đường đi, rule ID | Cặp/nhóm đoạn code | Artifact + version + dependency path |
| **Ví dụ** | Có thể `NullPointerException` | Hai hàm giống nhau 90% | JAR trong dải phiên bản advisory |
| **Xác minh** | Dựng đầu vào, nhánh và giá trị gây nguy cơ | Kiểm tra hai đoạn cùng trách nhiệm hay không | Đối chiếu bản build, advisory, runtime scope |
| **Khắc phục** | Sửa code/contract/kiểu/API | Trích xuất hợp lý hoặc giữ riêng có lý do | Nâng cấp, loại bỏ, thay thế, giảm thiểu |
| **Không nên suy ra** | Mọi cảnh báo đều chắc chắn xảy ra | Mọi đoạn trùng đều cần gộp | Mọi thư viện cũ đều có lỗ hổng |

**Một chỉ số không thể thay thế chỉ số khác.** Tỷ lệ duplication không phải xác suất lỗi runtime; số advisory không phải số lỗ hổng khai thác được; số code smell không trực tiếp cho biết số thư viện đã bị ảnh hưởng.

### Nơi chúng giao nhau

**Một nền tảng, nhiều engine.** Dashboard chất lượng có thể hiển thị bug, code smell, security finding, duplication và dependency advisory. Hãy xem loại finding và nguồn dữ liệu trước khi diễn giải.

**Sao chép có thể nhân bản lỗi.** Hai đoạn mã trùng có cùng lỗi xử lý `null`; clone detector giúp tìm bản sao, còn code analysis giải thích đường đi gây lỗi.

**SCA có thể dùng thêm phân tích mã.** Khi xác định khả năng khai thác lỗ hổng phụ thuộc, một số công cụ theo dõi lời gọi từ ứng dụng tới hàm dễ tổn thương; đó là kết hợp bằng chứng.

**Không có advisory không đồng nghĩa an toàn.** Cơ sở dữ liệu advisory chỉ chứa những gì đã biết/được lập chỉ mục; thư viện vẫn có thể chứa lỗi chưa công bố.

**Sinh mã làm thay đổi phạm vi quét.** Exclude generated code có thể giúp số liệu duplication phản ánh mã bảo trì thủ công nhưng cũng có thể bỏ qua lỗi nếu áp dụng loại trừ máy móc cho mọi phép kiểm tra.

## 6. Cách đọc báo cáo để tránh quyết định sai

Một lần CI trả về:

```text
[CODE]        OrderService.java:31
              POSSIBLE_NULL_DEREFERENCE
              Customer can be null at getName()

[DUPLICATION] CustomerFormatter.java:10-31
              Similar block in VendorFormatter.java:8-29
              22 lines above configured similarity threshold

[DEPENDENCY] com.example:order-client:2.0.0
              Transitive json-helper:1.4.0 matches an advisory range
```

Đây là **báo cáo minh họa**, không phải kết quả từ dự án thật.

| Phát hiện | Câu hỏi cần kiểm chứng | Hành động khi xác nhận |
| --- | --- | --- |
| **CODE** | Có đầu vào và nhánh nào làm `customer == null` trước dereference? | Bổ sung guard/hợp đồng phù hợp và kiểm thử lại |
| **DUPLICATION** | Hai khối thật sự cùng quy tắc và cùng lý do thay đổi? | Trích xuất khi phù hợp; nếu khác miền, giữ riêng có lý do |
| **DEPENDENCY** | Phiên bản nào được resolve, thuộc scope nào, advisory nêu điều kiện gì? | Nâng cấp/thay thế/giảm thiểu và xác minh tương thích, ảnh hưởng |

### “False positive” không cùng một nghĩa trong ba báo cáo

- **Phân tích mã:** công cụ thiếu thông tin về invariant hoặc điều kiện, nên tưởng một đường đi không khả thi là khả thi.
- **Mã trùng:** hai khối thực sự giống nhau nhưng **không nên refactor** do hợp đồng khác nhau. Đây thường là **bản sao được phát hiện đúng nhưng hành động không phù hợp**, không hẳn là false positive kỹ thuật.
- **Dependency:** scanner định danh nhầm artifact hoặc đối chiếu nhầm phiên bản/advisory, dẫn đến phát hiện sai.
- **Advisory khớp đúng nhưng đường khai thác không tồn tại trong cấu hình hiện tại:** đó vẫn có thể là **phát hiện SCA đúng theo rule**, chỉ có **mức ảnh hưởng/ưu tiên thấp hơn** sau khi đánh giá bối cảnh.

Cần tách **độ đúng của phát hiện**, **mức độ ảnh hưởng thực tế** và **quyết định hành động**. Việc đánh dấu false positive thiếu giải thích có thể che đi rủi ro khi môi trường thay đổi.

## 7. Ba loại kiểm tra trong IDE, build và CI Java

| Giai đoạn | Phân tích mã | Clone detection | Dependency checking |
| --- | --- | --- | --- |
| **IDE** | Cảnh báo nhanh tại dòng khi viết code | Gợi ý vùng mã tương tự nếu có tích hợp | Hiển thị thông tin phiên bản/advisory từ plugin |
| **Build cục bộ** | Chạy rule nguồn/bytecode với Maven hoặc Gradle | Quét các nguồn được chọn | Resolve graph và chạy scanner |
| **PR/CI** | Kiểm tra lỗi mới theo rule/độ tin cậy | Theo dõi duplication ở phần thay đổi hoặc baseline | Phát hiện component/advisory mới |
| **Định kỳ** | Quét sâu và cập nhật quy tắc | Rà soát xu hướng bảo trì | Quét lại khi có advisory mới **dù không có commit** |

### Các công cụ minh họa

- **Checkstyle:** các quy tắc về phong cách/cấu trúc Java.
- **PMD:** nhiều quy tắc phát hiện vấn đề chất lượng ở mã nguồn.
- **SpotBugs:** tìm những mẫu lỗi tiềm ẩn trong bytecode Java.
- **Error Prone:** phát hiện một số lỗi tại giai đoạn biên dịch Java.
- **PMD CPD (Copy/Paste Detector):** so sánh các khối nguồn để tìm duplicate code.
- **OWASP Dependency-Check** và các sản phẩm **SCA:** hỗ trợ định danh dependency và đối chiếu các lỗ hổng đã biết.
- **Maven/Gradle dependency reporting:** xác minh dependency graph; tự nó **không phải** cơ sở dữ liệu lỗ hổng.

Ví dụ xem cây phụ thuộc trong Maven:

```bash
mvn dependency:tree
```

Với Gradle, có thể xem dependency đã resolve trong một cấu hình cụ thể:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Trên Windows có thể dùng `gradlew.bat` thay `./gradlew`. Các lệnh này nhằm **khảo sát đồ thị dependency**, không tự quét CVE. Trong dự án thực, phải chọn đúng module, scope/configuration, plugin và artifact được phân phối.

### Thiết lập quality gate hợp lý

Một chính sách có thể tách:

1. **Code issues:** ưu tiên lỗi có bằng chứng rõ, nguy cơ cao hoặc phát sinh trong mã mới; kiểm tra đường đi và khả năng tái hiện.
2. **Duplication:** theo dõi số dòng hoặc phần trăm mã trùng trong phạm vi đã xác định; xem xét trừ các đoạn generated/boilerplate hợp lý.
3. **Dependency risk:** kiểm tra phiên bản đã resolve và nguồn advisory, ưu tiên theo runtime exposure, mức ảnh hưởng và khả năng sửa.
4. **Baseline:** giữ số liệu ban đầu, tránh đòi xóa toàn bộ nợ kỹ thuật trong một PR không liên quan; chặn thêm vấn đề nghiêm trọng mới.
5. **Review định kỳ:** cập nhật rule/advisory và quét dependency lại dù không sửa mã, vì cơ sở tri thức bảo mật thay đổi theo thời gian.

Ba chỉ số sau là khác đơn vị, không nên cộng làm một tổng “lỗi”:

```text
Code defects        : 2 findings cần xác minh
New duplicated lines: 80 dòng
Dependency advisories: 1 thành phần cần kiểm tra
```

Ngưỡng chặn build phải dựa vào mục đích và độ tin cậy của từng phép kiểm tra. Một khối mã trùng lớn đôi khi không khẩn bằng một lỗi có thể gây thất thoát dữ liệu; một dependency bị ảnh hưởng nghiêm trọng có thể cần xử lý dù code nội bộ không đổi.

## 8. Hướng dẫn triage nhanh

Khi nhận một finding, hãy kiểm tra theo chuỗi:

**Bước 1 — Nhận diện loại.** Báo cáo có chỉ ra lệnh nguy hiểm, cặp đoạn giống nhau hay một artifact/version?

**Bước 2 — Xác minh dữ liệu đầu vào.** Source và bytecode nào được phân tích? Duplicate đo theo ngưỡng và phạm vi nào? Dependency là khai báo hay phiên bản đã resolve trong artifact thực tế?

**Bước 3 — Kiểm tra bằng chứng.** Với code, dựng điều kiện và đường đi; với clone, so sánh logic cùng lý do thay đổi; với dependency, mở thông tin advisory, dải phiên bản và dependency path.

**Bước 4 — Đánh giá tác động.** Lỗi có thể xảy ra trong vận hành? Trùng tạo chi phí bảo trì thực sự? Advisory có thể ảnh hưởng ứng dụng với API/cấu hình hiện tại?

**Bước 5 — Sửa đúng nguyên nhân.** Bảo vệ đường đi hoặc đổi hợp đồng; trích xuất/giữ riêng có chủ đích; nâng cấp/giảm thiểu dependency và kiểm tra tương thích.

**Bước 6 — Xác minh lại.** Chạy scanner liên quan, kiểm thử có trọng tâm, giữ ghi chú cho suppression hoặc chấp nhận rủi ro. Tránh dùng suppression để làm đẹp số liệu nếu chưa điều tra nguyên nhân.

## 9. Bài tập tự kiểm tra

**Bài 1 — Phân loại bằng chứng.** Ghép từng báo cáo với nhóm kiểm tra:

A. “`user.getEmail()` có thể được gọi khi `user == null`.”

B. “Hai phương thức ở hai package giống nhau 85% về token.”

C. “Bản build chứa một phiên bản thư viện nằm trong dải ảnh hưởng của một advisory.”

Với mỗi báo cáo, bạn cần xem bằng chứng gì trước khi sửa?

**Bài 2 — Trùng lặp có chủ ý.** Hai hàm chuẩn hóa mức khách hàng và mức nhà cung cấp đang cùng dùng giới hạn `0..5`. Tháng sau, giới hạn nhà cung cấp sẽ đổi thành `0..10`. Có nên trích xuất ngay một hàm chung chỉ vì scanner báo trùng không?

**Bài 3 — Dependency bắc cầu.** Xét đồ thị giả định:

```text
billing-app
├── billing-sdk:3.0.0
│   └── parser-core:1.0.0
└── logging-api:2.0.0
```

Nếu advisory liên quan `parser-core:1.0.0`, tại sao chỉ xem dependency trực tiếp là chưa đủ? Cần xác minh gì để đánh giá mức ảnh hưởng?

**Bài 4 — Hiểu số liệu.** Một dự án có duplication bằng 0%. Có thể suy ra code không có lỗi logic hoặc thư viện không có lỗ hổng không? Nêu hai loại kiểm tra cần bổ sung.

### Gợi ý trả lời

- **Bài 1:** A là phân tích mã: kiểm tra luồng điều khiển và giá trị tại dereference. B là clone detection: so sánh các khối và hợp đồng nghiệp vụ. C là dependency/SCA: xác minh artifact, phiên bản đã resolve, đường phụ thuộc, nguồn advisory và điều kiện ảnh hưởng.
- **Bài 2:** Không nên trích xuất chỉ để giảm tỉ lệ trùng. Hai miền sẽ thay đổi độc lập; cần giữ abstraction đúng ranh giới nghiệp vụ để tránh coupling.
- **Bài 3:** `parser-core` là dependency bắc cầu. Cần xem phiên bản giải quyết thực tế, scope runtime/test, artifact được đóng gói, điều kiện advisory, đường gọi có thể ảnh hưởng và phương án nâng cấp.
- **Bài 4:** Không. Tỉ lệ duplication không đo lỗi hay tình trạng thư viện. Cần phân tích mã nguồn/bytecode để phát hiện lỗi, và kiểm tra dependency/SCA để phát hiện thành phần có advisory; kiểm thử vẫn cần thiết.

## 10. Tổng kết

- **Phân tích mã:** hỏi về **hành vi và tính chất chương trình**; bằng chứng thường là rule, vị trí hoặc đường đi.
- **Phát hiện mã trùng:** hỏi về **sự tương tự giữa các khối mã**; phát hiện đúng không bắt buộc phải trích xuất.
- **Kiểm tra dependency:** hỏi về **thành phần, phiên bản và rủi ro đã biết**; cần xác minh phiên bản đã resolve, phạm vi sử dụng và advisory.
- Chúng có phần giao nhau trong phân tích tĩnh và có thể cùng được triển khai trong một nền tảng, nhưng có **đầu vào, bằng chứng, giới hạn và cách xử lý riêng**.
- Dự án Java nên dùng cả ba cùng kiểm thử, code review và các hoạt động bảo mật khác trong IDE, build và CI để tăng chất lượng toàn diện.

**Thuật ngữ:** static code analysis, clone detection, Type 1–4 clone, AST, CFG, bytecode, direct dependency, transitive dependency, resolved dependency, SCA, SBOM, advisory, CVE, reachability, false positive, baseline, quality gate.
