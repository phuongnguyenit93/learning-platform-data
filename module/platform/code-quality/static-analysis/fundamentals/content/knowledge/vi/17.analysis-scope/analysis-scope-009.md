# Xác minh tệp, lớp và luật thực sự được phân tích

## Mục tiêu học tập

Một lần chạy công cụ phân tích tĩnh Java kết thúc với thông báo **“0 findings”** có thể mang nhiều ý nghĩa: mã được quét và không phát hiện vi phạm, tệp chứa lỗi nằm ngoài phạm vi, lớp chưa được biên dịch, rule đã bị tắt, cảnh báo bị lọc khỏi báo cáo, hoặc phân tích không hoàn tất. Vì vậy, trước khi tin vào một kết quả sạch, ta phải kiểm tra **chính xác đối tượng và luật mà công cụ đã xử lý**.

Trong chương **Phạm vi phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, bài học tập trung vào cách chứng minh rằng một tệp, một lớp Java và một quy tắc phát hiện lỗi thực sự nằm trong một lượt phân tích. Nội dung nối kết source/bytecode, CFG, luồng điều khiển–dữ liệu, phân tích liên phương thức, false positive/false negative và cách đưa công cụ vào IDE, build, CI.

Sau bài học, bạn có thể:

1. Phân biệt **tệp tồn tại trong repository**, **tệp được chọn để phân tích**, **lớp được biên dịch** và **lớp được analyzer quét**.
2. Xác minh ba điều kiện riêng: **đích mã được đưa vào**, **rule được kích hoạt**, **lượt phân tích chạy hoàn tất và không che giấu kết quả**.
3. Phân biệt classpath dùng để **phân giải phụ thuộc** với tập class được xem là **đích phân tích**.
4. Tìm nguyên nhân của một báo cáo “0 issue” khi mã nguồn có đường lỗi rõ ràng.
5. Thiết kế ca kiểm tra dương (*positive control*) và âm (*negative control*) để hiệu chuẩn cấu hình rule mà không gây rủi ro cho mã production.
6. Ghi bằng chứng phạm vi quét trong pull request và CI để không nhầm “không báo lỗi” với “đã chứng minh an toàn”.

## 1. Ba lớp câu hỏi trước khi tin một báo cáo

Với một cảnh báo kỳ vọng ở phương thức `ScopeProbe.unsafeLength`, ta cần ba lớp bằng chứng:

| Lớp kiểm tra | Câu hỏi cần xác minh | Bằng chứng thích hợp |
| --- | --- | --- |
| **Tệp / nguồn mã** | Tệp Java có nằm trong source set hoặc tập file mà task quét không? | Danh sách input của task, cấu hình include/exclude, đường dẫn đã chuẩn hóa |
| **Lớp / mã được phân tích** | Class tương ứng có được biên dịch và đưa làm **analysis target** không? | Artifact `.class` tương ứng, danh sách class target, log xử lý hoặc thống kê của công cụ |
| **Luật / khả năng phát hiện** | Rule cần thiết có được bật, có áp dụng cho loại code này và có chạy đến kết luận không? | Effective rule configuration, log/rule metadata, ca kiểm tra dương, trạng thái hoàn tất |

Ngoài ba lớp đó còn một lớp rất quan trọng: **cảnh báo có thực sự xuất hiện trong kết quả đầu ra không**. Một finding có thể đã được tạo nhưng bị loại khỏi giao diện do baseline, suppression, mức độ ưu tiên hoặc filter hiển thị.

Không được đồng nhất:

```text
Tệp có trên đĩa
    ≠ Tệp là input của analyzer
    ≠ Class đã được biên dịch
    ≠ Class là analysis target
    ≠ Rule có chạy trên class đó
    ≠ Rule tìm ra mọi đường lỗi khả thi
    ≠ Finding được hiển thị trong báo cáo cuối
```

**Kết luận cốt lõi:** không thấy cảnh báo chỉ là quan sát ở **đầu ra**. Muốn diễn giải đúng, phải đi ngược chuỗi xử lý và có bằng chứng cho mỗi mắt xích.

## 2. Hiểu pipeline phân tích Java

Hai loại công cụ có cách nhận đầu vào khác nhau:

- **Phân tích source/AST:** nhận tệp `.java`, cây cú pháp hoặc trạng thái của trình biên dịch; có thể chạy trong IDE hay lúc build.
- **Phân tích bytecode:** nhận các class đã biên dịch trong `.class` hoặc JAR rồi suy luận trên instruction/CFG; một tệp Java có thể sinh nhiều class file.

Một pipeline khái niệm:

```mermaid
flowchart TD
    S["Repository: source / generated source / tests"] --> B["Build chọn source set, compiler và dependency"]
    B --> I{"Loại analyzer?"}
    I -- "Source / AST" --> T["Đích là file/AST được chọn"]
    I -- "Bytecode" --> C["Biên dịch tạo .class / JAR"]
    C --> K["Chọn class target để quét"]
    T --> R["Rule set và cấu hình thực tế"]
    K --> R
    R --> E["Chạy các rule có thể áp dụng"]
    E --> F["Finding thô + trạng thái run"]
    F --> L["Suppression, baseline, severity, report filters"]
    L --> O["Báo cáo IDE / build / CI"]
```

Sơ đồ là mô hình chung, **không phải khẳng định mọi analyzer đều có các bước đúng theo thứ tự đó**. Một số tool thực hiện lint trực tiếp trong compiler, một số xử lý bytecode sau khi build; một số áp suppression trước khi ghi finding. Điều không đổi là ta phải xác minh **đầu vào, luật và kết quả** của chính công cụ đang dùng.

### 2.1. Tệp `.java` không tương ứng một-một với `.class`

```java
// Source file: ScopeProbe.java
package example.audit;

public final class ScopeProbe {
    private ScopeProbe() {}

    static final class Holder {
        String name;
    }

    public static int unsafeLength(boolean missing) {
        String value = missing ? null : "ok";
        return value.length();
    }
}
```

Sau khi biên dịch, có thể có:

```text
example/audit/ScopeProbe.class
example/audit/ScopeProbe$Holder.class
```

Một source có thể sinh nhiều class (nested/anonymous/local classes, các thành phần do compiler sinh). Ngược lại, class từ dependency JAR có thể được analyzer nhìn thấy **không cần có tệp `.java` trong repository**.

Nếu một báo cáo bytecode chỉ có tên class, không thể suy trực tiếp rằng mọi tệp nguồn trong package đã được xử lý. Một số công cụ dùng thuộc tính `SourceFile`, line number hoặc dữ liệu debug để ánh xạ finding về source; metadata có thể thiếu hoặc không đầy đủ.

## 3. Dựng một tình huống Java để kiểm chứng

Giả sử một repository giả định có cấu trúc:

```text
repository/
├── orders/
│   ├── src/main/java/example/orders/ScopeProbe.java
│   ├── src/main/java/example/orders/OrderService.java
│   ├── src/test/java/example/orders/ScopeProbeTest.java
│   └── build/classes/java/main/example/orders/ScopeProbe.class
└── shared/
    └── src/main/java/example/shared/NumberRules.java
```

Đây là **đường dẫn minh họa**, không phải các tệp được giao trong workspace hiện tại. Tùy công cụ build và dự án, thư mục output thực tế có thể khác.

Trong `ScopeProbe.java` có một đoạn được thiết kế cố ý để tái hiện lỗi:

```java
package example.orders;

public final class ScopeProbe {
    private ScopeProbe() {}

    public static int unsafeLength(boolean missing) {
        String value = missing ? null : "ok";
        return value.length();  // NPE nếu missing == true.
    }

    public static int safeLength(boolean missing) {
        String value = missing ? null : "ok";
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
```

Với Java runtime:

```java
ScopeProbe.unsafeLength(true);   // NullPointerException
ScopeProbe.unsafeLength(false);  // 2
ScopeProbe.safeLength(true);     // 0
ScopeProbe.safeLength(false);    // 2
```

**Có lỗi runtime thật** ở phương thức `unsafeLength` khi `missing=true`. Nhưng điều này **không bảo đảm** một analyzer bất kỳ sẽ báo lỗi: nó cần nhìn thấy class, có rule thích hợp, hỗ trợ phép suy luận cần thiết, không bị filter và hoàn tất phần liên quan.

### 3.1. Hai câu hỏi khác nhau

**Câu A:** “Chương trình có đường ném NPE hay không?”

**Trả lời:** Có, đường `missing=true` gán `value=null` rồi gọi `value.length()`.

**Câu B:** “Tại sao bản quét X không báo NPE?”

**Chưa thể kết luận chỉ từ mã nguồn.** Cần xem scope, build, rule và run/report. Bài học này tập trung vào **câu B**.

## 4. Xác minh **tệp** thực sự là đầu vào

Đối với tool quét source, bước đầu tiên là xác nhận `ScopeProbe.java` nằm trong **tập tệp đầu vào thực tế**.

### 4.1. Đường dẫn trong repository chưa phải đường dẫn mà tool xử lý

Ví dụ task chỉ quét:

```text
includes:
    orders/src/main/java/**/*.java

excludes:
    **/generated/**
    **/legacy/**
```

Tập chọn có thể bao gồm `orders/src/main/java/example/orders/ScopeProbe.java` nhưng không bao gồm `orders/src/test/java/example/orders/ScopeProbeTest.java`. Nếu cấu hình lại exclude `**/orders/**` hoặc chỉ chọn module `shared`, `ScopeProbe.java` không còn là đích.

**Đây là pseudo-configuration để giải thích, không phải cú pháp chuẩn dùng chung cho mọi analyzer**. Muốn biết một include/exclude có hiệu lực, phải xem cấu hình sau khi Gradle/Maven/plugin/IDE đã kết hợp các lớp thiết lập.

### 4.2. Những điểm dễ khiến một tệp bị bỏ qua

- Task chỉ quét `src/main`, còn lỗi nằm trong `src/test` hoặc source set tùy chỉnh.
- Lỗi ở module `orders`, nhưng pipeline chỉ gọi task của `shared`.
- Một plugin có `include`/`exclude`, glob hoặc filter khác với build compiler.
- Tệp được sinh bởi annotation processor ở giai đoạn sau thời điểm quét source.
- Tệp chưa được lưu trong IDE; analyzer đang xem phiên bản trên đĩa hoặc phiên bản trong editor khác nhau.
- Source file nằm ngoài root được chọn hoặc là symbolic link mà tool xử lý theo quy tắc riêng.
- CI checkout revision khác với revision đang xem ở local.
- Cấu hình riêng theo môi trường như profile, task variant hoặc changed-files-only mode.

### 4.3. Chứng cứ đáng tin cho tệp đã được xét

Ưu tiên bằng chứng từ **chính lượt chạy**:

1. Danh sách nguồn input sau khi đã áp filters.
2. Log có tên tệp hoặc task input/report của plugin.
3. Danh sách file có rule thực thi, nếu tool hỗ trợ.
4. Bản báo cáo hoặc phân tích có finding gắn với tệp ấy, với lưu ý finding **chứng minh một vùng mã đã được xét**, không mặc nhiên chứng minh mọi method/đường trong tệp đều được phân tích đầy đủ.

Nếu công cụ không có danh sách từng file được quét, ta chỉ có thể xác minh **theo gián tiếp** qua cấu hình, input của task, artifact và ca kiểm thử. Phải ghi rõ mức độ bằng chứng, không tưởng tượng ra metric mà tool không xuất.

## 5. Xác minh **lớp** được biên dịch và là target của analyzer

Với analyzer bytecode, chỉ thấy `ScopeProbe.java` trong source tree chưa đủ. Cần xác minh:

```text
Đúng source revision
    → compiler thực sự biên dịch source liên quan
    → tạo .class/JAR tương ứng
    → task analyzer chọn artifact đó làm target
    → analyzer xử lý class hoặc method mong đợi
```

### 5.1. “Có trên classpath” khác “được quét”

Giả sử `orders` phụ thuộc thư viện `shared.jar`. Một số bộ phân tích dùng `shared.jar` **để phân giải kiểu hoặc lời gọi**, nhưng chỉ quét `orders/build/classes/java/main` làm tập target.

Hai loại input:

| Loại | Vai trò | Điều không được suy ra |
| --- | --- | --- |
| **Analysis targets** | Class mà rule chủ động kiểm tra | Không mặc định gồm tất cả JAR trên classpath |
| **Auxiliary classpath/dependencies** | Cung cấp định nghĩa kiểu, method, hierarchy hoặc summary | Có mặt để phân giải không có nghĩa mọi class dependency được quét như target |

Một tool có thể dùng dependency để suy luận liên phương thức, nhưng vẫn giới hạn việc **báo issue trực tiếp** cho class trong project. Cách phân loại đích/auxiliary **phụ thuộc công cụ**.

### 5.2. Cách kiểm tra một class target

1. Xác nhận tên đầy đủ: `example.orders.ScopeProbe`, không chỉ tên file.
2. Kiểm tra artifact tương ứng, ví dụ `example/orders/ScopeProbe.class` trong output mà analyzer được cấu hình dùng.
3. Kiểm tra artifact được tạo từ **source revision hiện tại**, không phải output cũ.
4. Kiểm tra task analyzer chọn đúng source set, variant và thư mục/JAR output.
5. Kiểm tra filter class/package/method ở analyzer, nếu có.
6. Nếu có log chi tiết, tìm bằng chứng công cụ thực sự xử lý `example.orders.ScopeProbe`.
7. Nếu không có log chi tiết, xác minh bằng **positive control** chạy trên chính class hoặc một class có cùng đường xử lý và loại rule phù hợp.

### 5.3. Tránh kiểm tra nhầm artifact cũ

Một nguyên nhân phổ biến khiến developer thấy “rule không phát hiện lỗi” là **analyzer đang chạy trên bytecode cũ**. Ví dụ đã sửa `ScopeProbe.java` nhưng task phân tích đọc lại JAR từ phiên bản trước.

Một lượt build sạch, khi thích hợp, có thể giúp kiểm tra quan hệ source → class. Tuy nhiên, việc yêu cầu mọi build đều `clean` không phải giải pháp duy nhất: build gia tăng đúng cần có quan hệ input/output hợp lệ; quan trọng là biết **artifact nào** analyzer đã dùng.

### 5.4. Lớp không tồn tại vì build thất bại

Nếu compilation thất bại, một task phân tích bytecode có thể:

- Không chạy vì dependency task lỗi.
- Chạy trên một số artifact cũ nếu pipeline cho phép.
- Chạy trên tập class chưa đầy đủ.
- Bị skip hoặc đánh dấu failed.

Không được diễn giải “0 warnings” trong tình huống đó như một lần quét thành công. Cần xem **trạng thái build và task analyzer**, không chỉ mở file báo cáo còn lưu từ lần chạy trước.

## 6. Xác minh **rule** thực sự được bật và áp dụng

Đã chứng minh `ScopeProbe.class` là target vẫn **không đủ** để mong chờ cảnh báo NPE.

Một rule muốn phát hiện đường này cần:

- Được **bật** trong cấu hình có hiệu lực, không bị loại theo rule ID, category, profile hoặc filter.
- Áp dụng cho mã và hành vi đã chọn; ví dụ một rule kiểm tra nullness có thể chỉ nhận diện các mẫu NPE cụ thể hoặc cần hợp đồng nullness.
- Có đủ thông tin về luồng điều khiển và giá trị `value`.
- Không bị vô hiệu hóa ở method/file/class bằng suppression mà analyzer hiểu.
- Chạy trong ngân sách và phạm vi đủ để đi tới sink.
- Đưa finding vào báo cáo cuối sau mọi filter/baseline (nếu có finding).

### 6.1. Quy tắc “trông có vẻ liên quan” chưa chắc nhận diện mẫu này

Giả sử ta bật một rule tên “Avoid null return from methods”. Rule ấy có thể kiểm tra **giá trị trả về null**, không phải **dereference null**. Trong ví dụ `unsafeLength`, lời gọi `length()` có thể gây NPE, nhưng không có `return null`.

Muốn hiệu chuẩn, cần biết chính xác:

```text
Rule ID / tên thật của công cụ
Thuộc tính được kiểm tra
Các mẫu supported/unsupported
Điều kiện áp dụng (scope/kiểu/API)
Severity/confidence
Cách suppression/filter
Phiên bản rule/analyzer
```

**Không tự đặt rule ID rồi dùng nó làm chứng cứ** rằng công cụ có triển khai rule đó. Trong bài, các tên như `POSSIBLE_NULL_DEREFERENCE` chỉ là tên **khái niệm**, không phải ID chính thức của SpotBugs, Error Prone hay công cụ khác.

### 6.2. Bật rule khác với rule phát finding

Một rule có thể **đã chạy nhưng không phát hiện** vì thuật toán không suy ra được đường lỗi, giới hạn ngữ nghĩa hoặc bug pattern không khớp. Ngược lại, rule có thể **đã phát hiện nhưng finding bị ẩn**.

| Giai đoạn | Ví dụ | Kết luận phù hợp |
| --- | --- | --- |
| Rule không bật | Profile loại rule nullness | Không có phân tích của rule đó |
| Rule bật, code ngoài scope | Source/class không là target | Không có kết luận trên code đó |
| Rule bật và class là target | Có thể chạy nhưng mẫu chưa đủ điều kiện | Cần xem phạm vi, khả năng và trace |
| Rule đã tạo finding | Baseline/suppression loại khỏi báo cáo hiện tại | Không được gọi là “không có vi phạm nào được phát hiện” |
| Rule đã chạy, không finding, run hoàn tất | Không phát hiện vi phạm trong mô hình và phạm vi | Không tự chứng minh toàn chương trình an toàn |
| Run timeout hoặc không hoàn tất | Chưa có chứng minh đầy đủ | Kết quả **inconclusive** đối với phần chưa xét |

### 6.3. “Effective configuration” khác file cấu hình đã nhìn thấy

Trong dự án nhiều module, cấu hình rule có thể đến từ:

- Cấu hình gốc của repository.
- Plugin Gradle/Maven áp dụng vào một module cụ thể.
- Profile theo môi trường, biến CI, task argument.
- Override của source set, class hoặc file.
- File suppression và baseline.
- Thiết lập IDE độc lập với task command-line.

Chỉ mở một file cấu hình rồi thấy tên rule **chưa đủ bằng chứng rule thực sự chạy**. Cần xem cấu hình đã hợp nhất/được log ra ở thời điểm thực thi hoặc thực nghiệm kiểm soát đúng task.

## 7. Vị trí mất cảnh báo: phát hiện, suppression và báo cáo

Một pipeline quét có thể có nhiều tầng lọc:

```text
Lỗi khả thi trong code
    ↓
Rule có phân tích được không?
    ↓
Rule có sinh finding không?
    ↓
Finding có bị suppression?
    ↓
Finding có nằm trong baseline/accepted issues?
    ↓
Severity, confidence, category hoặc changed-files filter
    ↓
Report/UI/CI quality gate
```

Do đó:

- **“0 findings trong báo cáo đang xem”** không đảm bảo raw result rỗng.
- **“CI pass”** có thể chỉ có nghĩa quality gate không có cảnh báo vượt ngưỡng, không có nghĩa analyzer không tìm thấy vấn đề.
- **“No new issues”** có thể vẫn có lỗi cũ trong baseline.
- **“Suppressed issue”** thường có nghĩa rule đã được bảo rằng không báo/cấp mức xử lý khác tại vị trí ấy; lý do suppression cần được review.
- Một file xuất báo cáo còn trên đĩa có thể là **artifact cũ**, không thuộc lượt chạy hiện tại.

### 7.1. Đừng nhầm severity với khả năng rule đã chạy

Giả sử CI chỉ fail với lỗi mức cao. Một cảnh báo mức trung bình có thể đã được phát hiện và được lưu trong báo cáo, nhưng pipeline vẫn trả exit code thành công. Việc cần kiểm tra là **raw findings** và chính sách ngưỡng CI, không chỉ màu xanh của job.

Ngược lại, một công cụ có thể không xuất finding của rule bị tắt dù mức severity được cấu hình cao. Severity là **cách ưu tiên/hiển thị**, không thay thế kiểm tra rule activation.

## 8. Bảng xác minh ba chiều: tệp × lớp × rule

Trở lại `ScopeProbe.unsafeLength(true)`. Ta có thể ghi một bảng theo từng giả thuyết:

| Tình huống | Tệp/source | Class target | Rule NPE phù hợp | Diễn giải nếu “0 findings” |
| --- | --- | --- | --- | --- |
| A | Có | Có | Có, run hoàn tất | Cần xem khả năng phát hiện và các filter |
| B | **Không** (source analyzer) | Không liên quan | Có | Không có kết luận với tệp ấy |
| C | Có trong repository | **Không** (bytecode analyzer) | Có | Không có kết luận về class ấy |
| D | Có | Có | **Tắt hoặc không áp dụng** | Không thể kỳ vọng cảnh báo từ rule đó |
| E | Có | Có | Có, nhưng run **timeout** | Chưa có kết luận đầy đủ |
| F | Có | Có | Có, raw finding bị suppress | UI có thể sạch dù đã phát hiện |
| G | Có | Có | Có, phân tích được đường lỗi | Một finding là điều có thể mong đợi, không bảo đảm tuyệt đối ở mọi tool |

Mỗi ô cần có **bằng chứng cụ thể** thay vì suy từ con số issue. Với công cụ source, cột “Class target” có thể thay bằng “AST/method đã được phân tích”; với công cụ bytecode, cột “Tệp/source” có thể là thông tin truy vết từ artifact ngược về file nguồn, không phải input trực tiếp.

### 8.1. Phạm vi theo method đôi khi quan trọng hơn theo class

Một analyzer có thể:

- Phân tích từng method trong class.
- Bắt đầu từ một tập entry point rồi chỉ theo những method đến được.
- Lấy một phần class theo changed-method mode hoặc quy tắc riêng.
- Có giới hạn độ sâu gọi hàm, đường đi hoặc số trạng thái.

Ngay cả khi `ScopeProbe.class` có trong tập target, **phương thức `unsafeLength` chưa chắc đã được khám phá sâu đủ**. Cần kiểm tra method-level coverage hoặc khả năng giới hạn của rule nếu có.

## 9. Kiểm tra dương và âm để hiệu chuẩn phân tích

Một **positive control** là đoạn code cố ý chứa một đường vi phạm rõ ràng, thuộc loại rule muốn kiểm tra. Một **negative control** là đoạn mã tương tự nhưng đã thỏa hợp đồng. Hai ca giúp xác nhận cấu hình và hành vi cơ bản.

Trong một **fixture riêng, không trộn vào production**, có thể dùng:

```java
package example.auditfixture;

public final class NullRuleControl {
    private NullRuleControl() {}

    // Positive control: NPE có thể tái hiện.
    public static int violation() {
        String text = null;
        return text.length();
    }

    // Negative control: giá trị chắc chắn khác null.
    public static int compliant() {
        String text = "safe";
        return text.length();
    }
}
```

Thực nghiệm có kiểm soát:

1. Đặt fixture trong **cùng source set và phạm vi target** mà rule dự kiến quét, hoặc cố ý tạo hai source set để so sánh.
2. Bảo đảm fixture được biên dịch/được chọn theo loại analyzer đang dùng.
3. Bật rule **thực sự hỗ trợ mẫu dereference null chắc chắn**; kiểm tra tài liệu rule.
4. Chạy đúng task theo cùng effective configuration như môi trường cần xác minh.
5. Xem raw report, filters và trạng thái hoàn tất.
6. Nếu warning xuất hiện với ca dương, đã có bằng chứng pipeline **có khả năng bắt ít nhất mẫu đó** trong fixture.
7. Nếu ca âm không bị báo, có thêm một tín hiệu về tính đặc hiệu của rule trên mẫu đã chọn.
8. Sau thử nghiệm, không đưa lỗi cố ý vào mã production hoặc baseline vĩnh viễn.

**Giới hạn quan trọng:** một positive control được phát hiện **không chứng minh** analyzer phát hiện mọi NPE, mọi class hoặc mọi đường liên phương thức. Nó là bài kiểm tra tích hợp tối thiểu cho một **cấu hình và mẫu lỗi xác định**.

### 9.1. Khi positive control không được báo

Không nên lập tức gắn nhãn “false negative của thuật toán”. Điều tra tuần tự:

```text
Fixture có nằm trong source set đã chọn?
    ↓
Fixture đã được biên dịch ra class mới nhất chưa (nếu cần)?
    ↓
Class có là analysis target?
    ↓
Rule có thực sự bật và hỗ trợ mẫu này?
    ↓
Run có hoàn tất, không timeout/skip?
    ↓
Finding có bị suppression/baseline/filter che?
    ↓
Nếu mọi điều kiện PASS mà không thấy finding:
    mới xem xét hạn chế hoặc lỗi của analyzer/rule.
```

Nếu vẫn không có finding, đó là bằng chứng để **điều tra sâu hơn**, không phải bằng chứng code đang an toàn.

### 9.2. Kiểm thử runtime hỗ trợ nhưng không thay thế kiểm tra scope

Với JUnit 5:

```java
package example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ScopeProbeTest {
    @Test
    void unsafeBranchHasARealException() {
        assertThrows(NullPointerException.class,
                () -> ScopeProbe.unsafeLength(true));
        assertEquals(2, ScopeProbe.unsafeLength(false));
    }

    @Test
    void safeBranchHandlesNull() {
        assertEquals(0, ScopeProbe.safeLength(true));
        assertEquals(2, ScopeProbe.safeLength(false));
    }
}
```

Test trên chứng minh được hành vi của **những đầu vào đã thử**, nhưng không cho biết rule tĩnh nào được bật hoặc class nào được quét. Tương tự, có finding của analyzer không đồng nghĩa test đã từng chạy.

## 10. Ví dụ thao tác kiểm tra trong một dự án Gradle Java

Phần này **chỉ minh họa quy trình**; không yêu cầu chạy Gradle trong bước viết Knowledge. Tên task, report và cấu hình phụ thuộc plugin được dự án cài đặt.

### 10.1. Đầu tiên xem những task thực sự tồn tại

```powershell
./gradlew tasks --all
```

Một dự án dùng plugin SpotBugs và Java plugin thường có những task liên quan như `spotbugsMain`, `spotbugsTest`; chỉ gọi được nếu plugin và task đó đã được cấu hình. Đừng sao chép tên task từ ví dụ vào một project chưa cài plugin.

Ví dụ lệnh kiểm tra target production **nếu task tồn tại**:

```powershell
./gradlew clean classes spotbugsMain
```

Điều cần thu thập không chỉ là exit code:

- Task `classes` đã chạy thành công và output được tạo.
- Task `spotbugsMain` thực sự ở trạng thái **executed**, **up-to-date**, **from-cache** hay **skipped**; mỗi trạng thái cần được diễn giải theo build inputs/outputs.
- Input của task bao gồm output classes của source set mong đợi.
- Có report mới của đúng task/commit, không phải report còn lại từ lần cũ.
- Rule/filter của plugin cho phép một bug pattern liên quan chạy trên class được chọn.
- Nếu cần bằng chứng từng class, tìm verbose/debug output hoặc báo cáo chi tiết do plugin/tool hỗ trợ; **không mặc định** mọi task xuất danh sách class.

Với task `up-to-date` hoặc `from-cache`, không nên nói “rule đã chạy lại ngay lúc này”. Có thể **kết quả phân tích đã được tái sử dụng** từ một execution trước trên các input được build system coi là tương đương. Muốn điều tra một nghi vấn stale result, phải kiểm tra tính đúng đắn của cache key, input declarations, version và tùy chọn tái chạy ở phạm vi được phép.

### 10.2. Một phương pháp truy vết từ class ra tệp

Giả sử task quét class:

```text
orders/build/classes/java/main/example/orders/ScopeProbe.class
```

Ta cần đối chiếu với:

```text
orders/src/main/java/example/orders/ScopeProbe.java
FQN: example.orders.ScopeProbe
Source set: main
Compile target: classes/java/main
Analyzer target: chính output của source set main
Rule set: cấu hình có hiệu lực của task quét main
```

Một số tool Java cho phép liệt kê bytecode bằng `javap` hoặc xem metadata class, nhưng **thấy class trong JAR không đủ để chứng minh analyzer đã chọn nó**. Phải tiếp tục kiểm tra task inputs và kết quả thực thi.

### 10.3. Phân biệt các loại công cụ

| Loại công cụ | Đầu vào trọng tâm | Ví dụ cách xác minh phạm vi |
| --- | --- | --- |
| **Lint source** | Tệp `.java`/AST | Source roots, include/exclude, file được analyzer xử lý, rule set |
| **Compiler-integrated checker** | Compiler invocation và các symbol/AST mà compiler đang xử lý | Compile task thực, compiler flags, plugin/rules, source set |
| **Bytecode checker** | `.class`/JAR | Build artifact hiện tại, tập target, auxiliary classpath, rule/filter |
| **SAST/taint liên phương thức** | Entry points, source/sink models, call graph, heap | Module/class scope, framework modeling, source/sink definitions, call reachability |

SpotBugs thường được dùng cho bytecode; Error Prone tích hợp kiểm tra ở lúc biên dịch Java. Nhưng **khả năng và mức độ phát hiện của từng rule** phải kiểm tra theo công cụ/phiên bản đang sử dụng, không suy từ nhãn “source” hay “bytecode”.

## 11. Phân tích một ca “0 issues” trên CI

Giả sử người review thấy:

```text
CI job: static-analysis
Status: SUCCESS
Reported issues: 0
Target suspected: example.orders.ScopeProbe.unsafeLength
Known runtime case: missing=true -> NullPointerException
```

Đây chỉ là **một báo cáo giả định**. Nếu ta có một đường runtime NPE, chưa thể biết tại sao CI không cảnh báo.

### 11.1. Năm kịch bản có thể dẫn tới cùng màn hình

**Kịch bản A — Sai module:** pipeline chỉ chạy phân tích `shared`. `orders` không vào task nên không có kết luận cho `ScopeProbe`.

**Kịch bản B — Sai source set:** rule chỉ quét `main` trong khi mẫu lỗi được đặt vào `src/test`, hoặc ngược lại.

**Kịch bản C — Sai artifact:** task dùng class đã biên dịch từ commit cũ chưa chứa nhánh NPE.

**Kịch bản D — Sai rule/filter:** class được quét nhưng rule nullness không bật; hoặc raw finding bị suppress theo baseline.

**Kịch bản E — Đúng scope và rule nhưng không phát hiện:** rule không hỗ trợ mẫu cụ thể, không giữ tương quan hoặc bị giới hạn chiều sâu/solver; cần xem output và hướng dẫn rule.

Tất cả đều có thể cho **“0 reported issues”**, nhưng hành động khắc phục hoàn toàn khác nhau.

### 11.2. Bảng kiểm tra bằng chứng

| Cần xác minh | Bằng chứng mong đợi | Nếu không có |
| --- | --- | --- |
| Revision | Commit SHA/source snapshot của CI tương ứng | Không đối chiếu chính xác mã đang xét |
| Task thực hiện | Tên task và trạng thái executed/skipped/cached | Không biết có quét hay chỉ tái sử dụng |
| Scope file | Source set và include/exclude thực tế | Không biết `ScopeProbe.java` đã là input |
| Artifact | File `.class`/JAR từ đúng revision | Không chắc analyzer thấy nhánh mới |
| Class target | `example.orders.ScopeProbe` trong tập target hoặc bằng chứng gián tiếp phù hợp | Không thể kết luận class đã được xem |
| Rule | Rule ID và effective config cho nullness | Không thể kỳ vọng cảnh báo NPE |
| Hoàn tất | Run success/incomplete/timeout, phạm vi bị bỏ qua | “0” có thể do chưa xử lý |
| Finding pipeline | Raw findings, suppression, baseline, UI filter | Không biết issue đã bị ẩn hay chưa |
| Ca kiểm soát | Positive control phù hợp được phát hiện trong cùng đường xử lý | Cần hiệu chuẩn rule/task trước khi tin vào kết quả |

Sau khi điền bảng, chỉ kết luận ở mức bằng chứng thực tế:

```text
Chưa đủ: "Build xanh nên toàn bộ mã Java an toàn."

Tốt hơn: "Task kiểm tra bytecode cho source set main của module
orders đã hoàn tất trên artifact từ commit X; rule R được bật,
không có finding chưa suppress trong phạm vi này."
```

Mệnh đề thứ hai cũng **không khẳng định chương trình không còn NPE**; nó mô tả chính xác điều đã kiểm tra.

## 12. Chạy phân tích theo thay đổi: phạm vi thu hẹp có chủ đích

Một số pipeline phân tích **chỉ các tệp hoặc method bị thay đổi** để giảm thời gian. Đây có thể là lựa chọn vận hành hợp lý, nhưng cần nhận ra giới hạn:

- Một thay đổi ở helper có thể ảnh hưởng caller **không đổi**, nên phát hiện liên phương thức cần có cơ chế mở rộng phạm vi hoặc phân tích gia tăng đúng.
- Một warning có sink ở tệp không thay đổi có thể không được hiển thị trong view “new issues”.
- Một tệp test hoặc generated source có thể không nằm trong phần diff mà scanner sử dụng.
- Một baseline có thể làm issue cũ không xuất hiện trong báo cáo gate nhưng vẫn tồn tại.

Nên phân biệt hai chính sách:

| Chính sách | Mục tiêu | Điều không được suy ra |
| --- | --- | --- |
| **Quét toàn bộ phạm vi đã định nghĩa** | Đánh giá các target trong module/ứng dụng | Không có nghĩa mọi rule đều hoàn chỉnh hoặc mọi library được xét |
| **Quét/hiển thị theo thay đổi** | Tập trung chi phí và review vào code mới | Không có issue mới ≠ toàn bộ code cũ không có issue |

Một hệ thống CI trưởng thành có thể kết hợp kiểm tra nhanh theo PR với lượt quét rộng hơn định kỳ, nhưng kết quả phải được **gắn nhãn phạm vi rõ ràng**.

## 13. Rule có được áp dụng không: xem điều kiện ngữ nghĩa

Ngay cả khi tất cả pipeline checks đều đúng, một rule vẫn có thể **không áp dụng cho đoạn code cụ thể**.

### 13.1. Ví dụ rule resource leak

```java
static String readBorrowed(java.io.BufferedReader reader)
        throws java.io.IOException {
    return reader.readLine();
}
```

Nếu hợp đồng nói `reader` được **mượn từ caller**, method không có trách nhiệm đóng. Một rule theo dõi ownership không nên xem mọi method nhận `BufferedReader` mà thiếu `close()` là leak.

Muốn kết luận rule không áp dụng, phải xác minh **ownership contract** và đường gọi. Không nên dùng sự tồn tại của tên biến `reader` hoặc kiểu `Closeable` làm thay thế bằng chứng.

### 13.2. Ví dụ rule taint theo source-to-sink

```java
static String fixedQuery() {
    return "SELECT id FROM accounts WHERE active = 1";
}
```

Một rule **SQL injection theo luồng taint** đòi nguồn không tin cậy và đường truyền tới sink. Một literal không có đầu vào do người dùng điều khiển có thể **không thỏa tiền đề** của rule đó. Nhưng điều này không có nghĩa mọi quy tắc SQL khác không áp dụng.

### 13.3. Ví dụ annotation và suppression

Một annotation non-null, một file suppression hoặc một baseline có thể tác động cách analyzer xử lý finding. **Annotation có thể bị công cụ tin như giả định** thay vì kiểm chứng toàn bộ implementation. Nếu khai báo `@NonNull` sai cho một method thực sự trả `null`, công cụ có nguy cơ bỏ qua đường lỗi thật.

Vì vậy, khi thấy một method đã quét mà không báo, cần phân biệt **rule không áp dụng theo hợp đồng đúng** với **rule bị điều khiển bởi hợp đồng/annotation sai**.

## 14. Bằng chứng tối thiểu cần lưu cho một lượt quét đáng tin

Một bảng “chứng chỉ phạm vi” thực hành:

| Trường | Nội dung nên ghi |
| --- | --- |
| **Revision** | Commit/tag hoặc digest của mã và artifact |
| **Tool/version** | Tên analyzer, plugin, JDK/toolchain, cấu hình đang sử dụng |
| **Task and mode** | Task nào chạy: IDE, compiler, source lint, bytecode scan |
| **Scope** | Module, source set, bao gồm/loại trừ, target classes |
| **Dependencies** | Classpath, JAR và mô hình thư viện liên quan |
| **Rule policy** | Rule IDs, profile, overrides, severity/confidence |
| **Completion** | Thành công, skipped, cached, timed out, incomplete |
| **Raw findings** | Kết quả trước và sau filter, nếu công cụ hỗ trợ |
| **Suppressions** | Annotation/filter/baseline nào được áp dụng |
| **Evidence sample** | Một file/class/rule trọng tâm hoặc positive control |
| **Known limits** | Reflection, native code, call depth, missing models hoặc scope chưa phủ |

Đối với những công cụ không xuất một số trường, hãy ghi **“không có bằng chứng trực tiếp từ tool”**, rồi giải thích kiểm chứng gián tiếp đã dùng. Không được tự điền một số liệu như “đã quét 100% class” chỉ vì build thành công.

### 14.1. Mẫu ghi chú pull request

```text
Static analysis evidence (minh họa)
Commit: <commit-under-review>
Tool: <analyzer-and-version>
Task: <actual-task>
Target source set: main / module orders
Target class: example.orders.ScopeProbe
Rule: <actual-rule-id-and-version>
Effective configuration: <config artifact / run reference>
Scan status: completed / incomplete / skipped / cached
Raw finding: <finding or none>
Suppression/baseline: <none or identifiers>
Scope proof: <task inputs, class targets, logs, control>
Known gaps: <external dependencies, dynamic dispatch, ...>
Conclusion: <claim limited to verified scope>
```

Đây là mẫu trao đổi **theo bằng chứng**, không phải cú pháp file cấu hình của một công cụ.

## 15. Các nhầm lẫn thường gặp

| Phát biểu sai | Vì sao sai? | Cách nói chính xác hơn |
| --- | --- | --- |
| “Tệp nằm trong Git nên đã được quét.” | Task có thể exclude/source set khác | Kiểm tra input của task và file filters |
| “`.class` tồn tại nên analyzer đã xử lý.” | Artifact có thể nằm ngoài analysis targets | Xác minh class target của lượt quét |
| “JAR có trên classpath nên mọi class trong JAR đã được quét.” | Classpath có thể chỉ để resolve phụ thuộc | Phân biệt target và auxiliary classpath |
| “Rule được khai báo trong config nên chắc đã chạy.” | Có override/profile/task khác | Kiểm tra effective configuration và task thực |
| “Không có warning nên code không có lỗi.” | Rule/scope/coverage có thể thiếu | Kết luận giới hạn vào phân tích thực sự hoàn tất |
| “CI pass nghĩa là báo cáo không có issue.” | Quality gate có threshold/baseline | Xem raw findings và chính sách gate |
| “Có 1 finding trong file nghĩa là cả file đã được phân tích hết.” | Chỉ chứng minh một vùng được xét | Cần method/path coverage nếu muốn khẳng định rộng hơn |
| “Positive control pass chứng minh không có false negative.” | Chỉ thử một mẫu và một cấu hình | Nó là tín hiệu hiệu chuẩn có giới hạn |
| “Một task `UP-TO-DATE` nghĩa là rule vừa chạy lại.” | Build system có thể tái dùng output | Kiểm tra input/cache và báo cáo từ lượt phù hợp |
| “Không thấy warning trên PR tức repo sạch.” | View có thể chỉ hiển thị new/changed issues | Ghi rõ scope PR so với toàn bộ repository |

## 16. Bài tập tình huống

### Tình huống A: lỗi nằm trong `src/test`

CI gọi task chỉ quét bytecode `main`. Developer thấy NPE rõ ràng trong `ScopeProbeTest.java` nhưng không có warning.

**Câu hỏi:** Kết luận nào hợp lệ?

**Giải thích:** Nếu `test` không thuộc target, **không có kết luận của rule về class test**; cần quét source set test bằng task thích hợp nếu dự án muốn kiểm tra. Không được gọi đây là false negative của thuật toán khi class chưa nằm trong phạm vi.

### Tình huống B: class nằm trong JAR phụ thuộc

`orders` phụ thuộc `shared.jar`, còn analyzer chỉ quét classes của `orders` và dùng `shared.jar` để phân giải method.

**Câu hỏi:** Việc tool resolve được `shared.NumberRules` có nghĩa nó đã áp mọi rule trực tiếp lên class ấy không?

**Giải thích:** **Không.** Nó có thể chỉ là auxiliary classpath. Muốn áp quy tắc trực tiếp cho `NumberRules`, cần xác nhận class ấy là target hoặc tool có khả năng và cấu hình phù hợp để phân tích dependency.

### Tình huống C: CI pass nhưng một warning bị suppression

Rule tạo finding với `ScopeProbe.unsafeLength`, nhưng baseline đã chấp nhận issue và quality gate chỉ kiểm tra issue mới.

**Câu hỏi:** Báo cáo “0 new issues” có nghĩa không phát hiện NPE không?

**Giải thích:** **Không.** Finding có thể vẫn tồn tại trong raw hoặc historical report. Cần xem baseline/suppression và phân biệt “đã phát hiện trước đó” với “không tìm thấy”.

### Tình huống D: positive control không xuất hiện

Fixture có `String text=null; return text.length();`; task chạy thành công nhưng báo cáo không có finding.

**Câu hỏi:** Bước tiếp theo?

**Giải thích:** Xác minh target/source set, artifact hiện tại, rule ID/khả năng thực sự, trạng thái task, filters và raw report. Chỉ sau đó mới nghi ngờ giới hạn hoặc lỗi của analyzer.

### Tình huống E: không có issue do timeout

Một công cụ phân tích interprocedural dừng sau ngưỡng thời gian nhưng pipeline vẫn xuất report một phần với 0 warning.

**Câu hỏi:** Có thể ghi “đã kiểm tra an toàn” không?

**Giải thích:** **Không** với phần chưa hoàn tất. Cần báo `INCOMPLETE` hoặc `UNKNOWN` cho phạm vi liên quan và xem xét tăng budget, dùng summary hay chia phạm vi phù hợp.

## 17. Tự kiểm tra

**Câu 1.** Ba lớp bằng chứng cốt lõi khi xác minh phạm vi một rule là gì?

**Đáp án:** Tệp/source được chọn, class/method hoặc AST thực sự là target, và rule tương ứng được kích hoạt/áp dụng. Ngoài ra phải xem trạng thái hoàn tất và lọc báo cáo.

**Câu 2.** Vì sao `ScopeProbe.java` có trong repository chưa đủ chứng minh tool bytecode quét nó?

**Đáp án:** Cần biên dịch ra class hiện tại, chọn output đó làm target và thực thi analyzer trên class. Tệp có thể bị exclude, chưa biên dịch hoặc task dùng artifact khác.

**Câu 3.** Một JAR dùng để resolve dependency có đồng nghĩa mọi class trong JAR là target quét không?

**Đáp án:** Không. Auxiliary classpath và analysis target có vai trò khác nhau; phải kiểm tra cấu hình/cơ chế của công cụ.

**Câu 4.** Một task analyzer hiện `UP-TO-DATE` có ý nghĩa gì với câu “rule vừa chạy”?

**Đáp án:** Không chứng minh rule đã chạy lại ở lượt hiện tại; build system có thể sử dụng output được coi là còn hợp lệ. Cần kiểm tra inputs, cache và report tương ứng.

**Câu 5.** Nếu bật một rule kiểm tra “không trả null” nhưng ví dụ lỗi là dereference null, có thể mặc định mong finding không?

**Đáp án:** Không. Mục tiêu rule khác nhau. Phải đọc đúng rule ID, điều kiện áp dụng và loại mẫu được hỗ trợ.

**Câu 6.** Positive control được phát hiện có chứng minh mọi lỗi cùng loại đều được tool tìm thấy không?

**Đáp án:** Không. Nó chỉ xác nhận pipeline phát hiện được **mẫu kiểm tra đó** trên scope/cấu hình đang xét.

**Câu 7.** Vì sao finding bị baseline ẩn khác với rule không chạy?

**Đáp án:** Ở trường hợp baseline, vấn đề có thể đã được analyzer nhận diện nhưng bị loại khỏi view/gate; ở trường hợp rule không chạy, chưa có phân tích của rule tương ứng.

**Câu 8.** Với công cụ source, bằng chứng nào mạnh hơn việc tệp có trong `src/main/java`?

**Đáp án:** Danh sách input hoặc log tệp thực tế của task sau include/exclude/effective config; nếu không hỗ trợ, có thể dùng bằng chứng gián tiếp và kiểm tra dương.

**Câu 9.** Vì sao có một finding trên `ScopeProbe.class` không đủ chứng minh `unsafeLength` đã được khám phá trên mọi đường?

**Đáp án:** Analyzer có thể chỉ xem một method/đường hoặc bị giới hạn exploration. Một finding chứng minh có vùng mã được xử lý, không chứng minh coverage đầy đủ.

**Câu 10.** Khi báo cáo CI ghi 0 issues nhưng việc quét bị timeout, nên kết luận gì?

**Đáp án:** Phần chưa phân tích là **chưa kết luận**; “0 issues trong report hiện có” không tương đương chứng minh an toàn.

**Câu 11.** Nếu một source file có nested class, có thể có nhiều `.class` cho một `.java` không?

**Đáp án:** Có. Ví dụ `ScopeProbe.java` có thể sinh `ScopeProbe.class` và `ScopeProbe$Holder.class`; cần xác minh target ở cấp class tương ứng.

**Câu 12.** Một PR chỉ kiểm tra “new issues” mà không tìm thấy finding mới có chứng minh toàn repository không còn lỗi cũ không?

**Đáp án:** Không. Đó là kết luận về **tập issue được chính sách PR lựa chọn**, khác với quét và chứng minh thuộc tính của toàn bộ codebase.

## Ghi nhớ

- **Tệp hiện diện ≠ tệp được quét; class tồn tại ≠ class là target; rule được khai báo ≠ rule thực sự chạy.**
- Muốn tin một báo cáo sạch, hãy chứng minh **scope/source set, build artifact, class/method target, effective rule configuration, trạng thái hoàn tất và bộ lọc finding**.
- **Classpath phụ thuộc** không tự đồng nghĩa **tập class phân tích**; source và bytecode có cách chọn input, ánh xạ file/class khác nhau.
- **Positive control và negative control** giúp hiệu chuẩn nhưng không chứng minh rule bao phủ mọi lỗi; không đưa lỗi thử nghiệm vào production.
- Trong **IDE, build và CI**, chỉ diễn giải “0 findings” trong **phạm vi thực sự đã được phân tích**, với bằng chứng của chính lần quét và các giới hạn được công bố.
