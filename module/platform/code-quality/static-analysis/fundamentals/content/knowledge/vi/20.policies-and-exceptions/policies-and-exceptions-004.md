# Phân biệt tắt luật, lọc báo cáo, loại nguồn và suppression tại vị trí

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta học cách phân tích tĩnh mã nguồn và bytecode Java, từ đồ thị luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến những quy tắc phát hiện lỗi và rủi ro bảo mật. Khi đưa công cụ vào **IDE, build và CI**, một câu hỏi quan trọng không kém thuật toán phát hiện lỗi là: **vì sao có cảnh báo xuất hiện, vì sao có cảnh báo biến mất và chính sách nào đã làm thay đổi kết quả?**

Chương **Chính sách và ngoại lệ** tập trung vào bốn cơ chế rất dễ nhầm:

1. **Tắt luật (disable rule):** ngừng áp dụng một quy tắc kiểm tra trong phạm vi cấu hình tương ứng.
2. **Lọc báo cáo (report filtering):** quy tắc có thể vẫn chạy và tạo kết quả, nhưng chỉ một phần finding được hiển thị hoặc chuyển tới một kênh báo cáo.
3. **Loại nguồn khỏi phân tích (source exclusion):** không đưa một số tệp, thư mục, module hoặc artifact vào **tập mục tiêu phân tích**, có thể ảnh hưởng cả việc dựng luồng điều khiển và dữ liệu.
4. **Suppression tại vị trí (localized suppression):** đặt ngoại lệ cho một finding/rule tại một vị trí hoặc phạm vi mã cụ thể, thường bằng annotation, comment, cấu hình hoặc đối tượng quản lý ngoại lệ.

Bốn cơ chế này **không đồng nghĩa**. Dashboard còn ít cảnh báo hơn có thể do mã đã được sửa, nhưng cũng có thể do rule bị tắt, các finding bị ẩn, module bị loại hoặc ngoại lệ được thêm. Nếu không tách bạch, nhóm phát triển có thể vô tình tạo **false negative trong quy trình báo cáo** mà không hề làm ứng dụng an toàn hơn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích bốn cơ chế và xác định mỗi cơ chế tác động vào **phân tích, phát hiện, hiển thị hay xử lý ngoại lệ**.
2. Phân biệt **mã được quét như target** với mã chỉ có trong **classpath** để hỗ trợ phân tích liên phương thức.
3. Đọc chính xác ý nghĩa các trạng thái như `0 findings`, `0 new issues`, `analysis passed`, `suppressed` và `excluded`.
4. Giải thích vì sao tắt rule hoặc loại mã có thể che lỗi thật; vì sao lọc hiển thị không phải bằng chứng đã khắc phục lỗi.
5. Dùng ví dụ Java và những cấu hình **minh họa, không phụ thuộc công cụ** để nhận ra phạm vi ảnh hưởng của một chính sách.
6. Đánh giá một yêu cầu suppression: **đã chứng minh false positive, duplicate, chấp nhận rủi ro hay còn chưa đủ thông tin?**
7. Thiết kế quy trình review, hạn dùng, người chịu trách nhiệm và kiểm tra định kỳ cho ngoại lệ.
8. Xây checklist xác minh **cấu hình thực tế và raw results** khi tích hợp phân tích tĩnh vào Maven/Gradle, IDE hoặc CI.

## 2. Một cảnh báo được tạo ra và được nhìn thấy như thế nào?

Hãy hình dung một quy trình phân tích khái niệm:

~~~mermaid
flowchart TD
    A["Repository / build artifacts"] --> B["Chọn module, source set và source/bytecode targets"]
    B --> C["Dựng AST, CFG, call graph, data-flow/IR"]
    C --> D["Các rule đang bật và những mô hình hỗ trợ"]
    D --> E["Ứng viên finding / kết quả engine"]
    E --> F["Áp chính sách suppression và phân loại"]
    F --> G["Lọc UI, severity, new-code, baseline"]
    G --> H["Dashboard, SARIF/report, IDE và CI gate"]
    X["Loại nguồn"] -.-> B
    Y["Tắt rule"] -.-> D
    Z["Suppression tại vị trí"] -.-> F
    W["Lọc báo cáo"] -.-> G
~~~

**Sơ đồ là mô hình tư duy, không phải pipeline bắt buộc của mọi scanner.** Một công cụ có thể xử lý suppression **ngay khi thực thi rule**, trước khi sinh finding, hoặc lọc dữ liệu ở nhiều tầng. Một số cấu hình lọc chạy **trước** phân tích; nếu vậy, chúng không còn là “lọc báo cáo thuần túy” theo nghĩa của bài.

Điểm cần nhớ: muốn biết một warning biến mất vì lý do gì, phải xác minh **tầng xử lý** và **cấu hình thực thi** tương ứng.

### 2.1. Bốn câu hỏi khác nhau

| Câu hỏi | Cơ chế liên quan |
| --- | --- |
| **Rule còn được chạy trên mã này không?** | Bật/tắt luật và phạm vi rule |
| **Tệp/class có còn là target phân tích không?** | Include/exclude source hoặc artifact |
| **Một finding cụ thể có bị cho phép bỏ qua không?** | Suppression và chính sách ngoại lệ |
| **Finding tồn tại có được hiển thị/gating không?** | Report filter, baseline, severity, new-code filter |

Không thể suy câu trả lời cho câu hỏi thứ nhất từ đáp án của câu thứ tư. Ví dụ, **0 warning được hiển thị** chưa đủ chứng minh **0 warning được engine phát hiện**.

## 3. Bảng so sánh bốn cơ chế

| Tiêu chí | Tắt luật | Lọc báo cáo | Loại nguồn | Suppression tại vị trí |
| --- | --- | --- | --- | --- |
| **Phạm vi điển hình** | Một rule hoặc nhóm rule trên project/profile | Finding theo severity, status, new-code hoặc filter | File, folder, module, source set, artifact | Rule và code location/symbol hoặc vùng giới hạn |
| **Rule có chạy?** | Không, đối với rule bị tắt | **Có** nếu filter thuần hậu xử lý | Không trên target đã loại; hành vi context tùy engine | Tùy engine; có thể vẫn chạy hoặc bỏ finding từ sớm |
| **Dữ liệu có được phân tích?** | Các rule khác có thể vẫn phân tích | Thường giữ nguyên | Có thể bị thiếu một phần CFG/call graph/data-flow | Thường không loại toàn bộ file, nhưng phải xác minh |
| **Finding có thể còn ở raw results?** | Thường không được rule tạo | Có thể còn | Không được tạo trên target không quét; hiệu ứng liên thủ tục tùy tool | **Phụ thuộc** nơi engine áp suppression |
| **Rủi ro chính** | Không phát hiện loại lỗi mà rule kiểm tra | Nhầm “ẩn” thành “đã sửa” | Mất phạm vi và đường dữ liệu | Ngoại lệ quá rộng hoặc lỗi thời |
| **Sử dụng hợp lý** | Rule không áp dụng theo chính sách đã duyệt | Ưu tiên dashboard hoặc nhóm báo cáo | Mã thực sự ngoài mục tiêu; rule riêng cho generated code | FP đã chứng minh hoặc ngoại lệ được phê duyệt sát vị trí |
| **Bằng chứng cần lưu** | Rule ID, lý do, owner, phạm vi | Bộ lọc, raw count, report/gate semantics | Paths, artifact, counts và dependency behavior | Finding/rule ID, symbol/location, lý do, expiry/review |

Bảng mô tả **xu hướng thông thường**, không phải hợp đồng chung cho tất cả công cụ. Phải kiểm tra tài liệu và log phiên bản scanner thực tế trước khi nói chính xác rule có chạy hay finding còn trong raw output hay không.

## 4. Tắt luật (disable rule): thay đổi năng lực phát hiện

**Tắt luật** có nghĩa rule không còn kiểm tra những trường hợp thuộc phạm vi mà nó được tắt. Ví dụ, nếu một scanner có rule phát hiện dereference null, việc tắt rule ấy làm ứng dụng **không còn được kiểm tra bởi rule đó**, dù mã Java vẫn có thể ném `NullPointerException`.

~~~java
final class ProfileService {
    static int unsafeLength(String displayName) {
        return displayName.length(); // Có thể NPE khi displayName == null
    }
}
~~~

Một phép kiểm tra nullness có thể phát cảnh báo với lời gọi `unsafeLength(null)`. **Tắt nullness rule không làm `displayName` khác null** và không sửa runtime behavior.

### 4.1. Cấu hình minh họa

~~~yaml
# CẤU HÌNH GIẢ ĐỊNH; KHÔNG phải cú pháp của công cụ cụ thể.
rules:
  possible-null-dereference:
    enabled: false
  possible-sql-injection:
    enabled: true
~~~

Trong mô hình này, rule nullness không được chạy, còn rule SQL injection vẫn hoạt động. Việc một scanner cho phép bật/tắt rule bằng profile, rule set, plugin hoặc tham số dòng lệnh phụ thuộc chính công cụ đó.

### 4.2. Tắt rule ảnh hưởng phạm vi nào?

Hãy hỏi:

- Rule bị tắt **toàn tổ chức**, một repository, một module hay chỉ một job?
- IDE và CI có dùng **cùng profile** không?
- Có một rule khác với ID khác nhưng cùng phát hiện lớp lỗi tương tự không?
- Rule có được bật lại ở release/security gate không?
- Có đánh giá tác động của việc tắt lên recall và đường lỗi thật trước đó không?

Nếu tắt một rule vì nhiều FP, đây là quyết định **giảm phạm vi kiểm tra**; muốn làm nó an toàn cần bằng chứng và chính sách thay thế, không phải chỉ ghi “noise reduced”.

### 4.3. Tắt rule khác với giảm severity

Hạ severity từ “high” xuống “info” **không nhất thiết tắt rule**. Nó có thể vẫn tạo finding nhưng không còn làm CI fail theo threshold. Đây thường là **thay đổi reporting/gating**, không phải thay đổi thuật toán phát hiện.

## 5. Lọc báo cáo (report filtering): kết quả có thể vẫn tồn tại

Một **bộ lọc thuần báo cáo** tác động đến việc **xem, xuất hoặc đưa finding vào một số chỉ số**, sau khi phát hiện đã được thực hiện.

Ví dụ một engine tạo:

~~~text
Raw findings:
  F-001: possible-null-dereference, severity=medium
  F-002: possible-sql-injection, severity=high
  F-003: dead-code, severity=low
~~~

Một dashboard chỉ hiện finding ở mức `high` có thể hiển thị:

~~~text
Visible findings after severity filter:
  F-002: possible-sql-injection, severity=high
~~~

**Điều này không có nghĩa F-001 và F-003 đã được sửa hoặc không tồn tại.** Chúng chỉ bị ẩn khỏi cách nhìn đó, nếu filter thực sự là hậu xử lý.

### 5.1. Các loại filter dễ gây hiểu nhầm

| Filter/báo cáo | Điều có thể xảy ra | Điều không được tự kết luận |
| --- | --- | --- |
| **Severity threshold** | Chỉ hiện warning high/critical | Medium/low không còn bug |
| **New code / changed lines** | Chỉ hiện finding mới trong PR | Legacy code không còn lỗi |
| **Baseline** | Ẩn/đánh dấu các finding đã có từ trước | Những lỗi cũ đã được sửa |
| **Issue status** | Ẩn closed/accepted/false-positive | Mọi issue ẩn đều là FP |
| **Branch/module view** | Chỉ hiện finding từ một branch/module | Toàn bộ repository đã được kiểm tra |
| **Ownership/team view** | Chỉ hiện những finding của một team | Không có lỗi ở module khác |

### 5.2. So sánh số liệu raw, suppressed và visible

Một báo cáo vận hành nên phân biệt các tập kết quả khi công cụ hỗ trợ:

~~~text
Analyzed target count      : số file/class/module thực được quét
Detected findings          : số finding engine tạo (nếu có thể đo)
Suppressed findings        : số finding bị ngoại lệ (nếu engine xuất)
Hidden by reporting filter : số finding không hiện trên view cụ thể
Visible findings           : số finding UI hiện
Gate-blocking findings     : số finding tính vào điều kiện fail build
~~~

Đây là **mô hình đo lường**, không phải những trường bắt buộc của mọi scanner. Có engine loại finding từ lúc áp dụng suppression nên không còn dữ liệu raw để đếm; khi ấy cần các chỉ số và log mà engine thực sự cung cấp, không tự suy ra số bị ẩn.

### 5.3. Filter ở đâu trong pipeline?

Một bộ lọc đặt tại **dashboard** có thể chỉ ảnh hưởng hiển thị. Nhưng một tham số có tên `exclude` hoặc `filter` của CLI có thể làm scanner **không phân tích** file/rule từ đầu. Do đó, trước khi gọi đó là “report filtering”, phải xác nhận nó **không thay đổi target và tập rule chạy**.

## 6. Loại nguồn (source exclusion): thay đổi đối tượng được phân tích

**Source exclusion** loại những đối tượng như file, thư mục, source root, module, source set hoặc artifact khỏi phạm vi mục tiêu mà analyzer xử lý.

Giả sử một hệ thống Java có:

~~~text
project/
  api/
    src/main/java/...
    src/test/java/...
  domain/
    src/main/java/...
  worker/
    src/main/java/...
  generated/
    src/main/java/...
~~~

Nếu scanner chỉ được cấu hình phân tích `api/src/main/java`, các module `domain` và `worker` có thể **không được xem là target**.

### 6.1. Ví dụ không thể suy ra an toàn từ việc thiếu target

~~~java
// worker/src/main/java/.../ReportWorker.java
final class ReportWorker {
    static String sqlForOwner(String owner) {
        return "SELECT id FROM reports WHERE owner = '" + owner + "'";
    }
}
~~~

Giả sử `owner` đến từ message queue không tin cậy. Phương thức này có thể đóng góp vào đường SQL injection nếu kết quả được thực thi qua raw SQL API.

Một job chỉ quét `api` báo `0 SQL warnings` **không chứng minh** đường dữ liệu ở `worker` đã được kiểm tra. Nếu phạm vi mong muốn là **toàn hệ thống**, đây là lỗ hổng coverage; nếu job được giao chỉ quét `api`, cần diễn đạt rõ **worker ngoài phạm vi**, không gán nhầm lỗi cho logic nội tại của scanner.

### 6.2. Cấu hình loại nguồn minh họa

~~~yaml
# GIẢ ĐỊNH; không phải một file cấu hình chuẩn của Gradle/Maven/scanner.
targets:
  include:
    - "api/src/main/java/**"
    - "domain/src/main/java/**"
  exclude:
    - "**/generated-examples/**"
    - "**/old-fixtures/**"
~~~

Các pattern `**` chỉ minh họa cách diễn đạt phạm vi; cú pháp glob, mức ưu tiên của `include`/`exclude` và việc áp dụng cho source/bytecode tùy công cụ.

### 6.3. Loại target khác với loại dependency khỏi classpath

Phân biệt:

~~~text
TARGET SET:
  Những file/class cần chạy các rule và báo finding

ANALYSIS CLASSPATH:
  Những class/JAR cần để giải kiểu, lời gọi, kế thừa hoặc xây summary
~~~

Một thư viện ngoài có thể **không phải target để báo style warning**, nhưng vẫn phải có mặt trong classpath hoặc được mô hình bằng summary để phân tích luồng dữ liệu liên phương thức.

Nếu loại cả callee khỏi phần context, analyzer có thể bỏ lỡ method body, return relation hoặc side effect; nếu giữ bytecode làm context nhưng không báo finding ở thư viện, một số đường vẫn được phân tích đúng. **Hai cơ chế này phụ thuộc engine và chính sách cấu hình**, không nên suy từ một dòng exclude.

### 6.4. Không quét test không đồng nghĩa loại test khỏi toàn bộ build

Với Maven/Gradle, việc không áp rule trên `src/test/java` **khác** việc không biên dịch test, không chạy test, hoặc xóa dependency test. Những hành động này có tác động khác nhau và cần được diễn đạt rõ trong job.

## 7. Source exclusion và mã sinh: trường hợp cần chú ý

Generated source có thể đến từ annotation processors, OpenAPI, protobuf, mapper generators hoặc framework. Nhiều nhóm không muốn nhận warning style cho mã sinh vì không thể sửa thủ công. Nhưng **mã sinh cũng có thể nằm trên đường taint hoặc call graph**.

Giả sử:

~~~text
HTTP Controller (hand-written)
  -> GeneratedMapper (generated)
  -> DomainService (hand-written)
  -> Repository (hand-written)
  -> SQL sink
~~~

Nếu công cụ **không dựng luồng dữ liệu qua `GeneratedMapper`**, nó có thể bỏ mất đường source-to-sink thật.

### 7.1. Hai loại chính sách rất khác

| Chính sách đối với generated code | Hậu quả cần kiểm tra |
| --- | --- |
| **Không hiển thị style findings** trên generated code | Có thể vẫn giữ class/flow như context, nếu tool hỗ trợ |
| **Loại hoàn toàn source/bytecode generated khỏi phân tích** | Có thể mất type resolution, call graph và data-flow |
| **Giữ generated code như dependency/summary** | Có thể bảo toàn một phần luồng; cần kiểm chứng mô hình |
| **Chỉ quét generated source cho security rules** | Có thể giảm noise style trong khi giữ kiểm tra bảo mật |

**Không có chính sách chung luôn đúng.** Việc chọn phụ thuộc vào code sinh có được chạy trong production, scanner hỗ trợ tách rule-target với data-flow context ra sao và mức rủi ro hệ thống.

### 7.2. Quét source khác quét bytecode

Loại `src/generated/java` khỏi source scanner không tự đảm bảo các lớp generated bị loại khỏi bytecode scanner nếu chúng đã nằm trong `build/classes` hoặc JAR. Ngược lại, quét source mà bỏ compiled artifact có thể khiến một số bytecode rule không có đầu vào.

Muốn audit chính xác, phải ghi **đúng bộ công cụ, đầu vào và target thực tế**.

## 8. Suppression tại vị trí: một ngoại lệ có phạm vi hẹp

**Localized suppression** là cơ chế cho phép một warning/rule nhất định **không được báo hoặc không được tính** tại một vị trí mã hay phạm vi được xác định.

Phạm vi có thể là:

- Một biểu thức/dòng (nếu công cụ hỗ trợ).
- Một local declaration hoặc statement.
- Một phương thức.
- Một class.
- Một file hoặc region.
- Một cặp **rule ID + symbol/location**, quản lý ngoài source.

**“Tại vị trí” không tự động có nghĩa chính xác một dòng.** Một annotation đặt trên method có thể áp dụng cho **toàn bộ phương thức**, ẩn cả finding mới được thêm vào sau này.

### 8.1. Ví dụ Java standard `@SuppressWarnings`

Java cung cấp annotation `@SuppressWarnings` để trình biên dịch hoặc những công cụ nhận ra nó có thể bỏ qua những cảnh báo được chỉ định:

~~~java
final class LegacyAdapter {
    @Deprecated
    static String oldApi() {
        return "legacy";
    }

    @SuppressWarnings("deprecation")
    static String callOldApi() {
        return oldApi();
    }
}
~~~

Ở ví dụ này, `"deprecation"` là warning category mà trình biên dịch Java thông thường nhận diện. Annotation **không thay đổi** giá trị trả về, không sửa code legacy và không tạo bảo đảm runtime mới.

**Điểm quan trọng:** `@SuppressWarnings("some-security-rule")` **không bảo đảm** rule của một static-analysis engine bất kỳ sẽ bị suppress. Mỗi công cụ có rule IDs, annotation, comments hoặc file cấu hình khác nhau; một số **không** nhận `@SuppressWarnings` cho rule của mình.

### 8.2. Không dùng suppression làm phép sửa lỗi

~~~java
static int unsafe(String input) {
    return input.length();
}
~~~

Nếu `input` có thể null và không có guard, nguy cơ NPE vẫn tồn tại **dù có suppression**. Điều cần làm là sửa hợp đồng hoặc luồng điều khiển:

~~~java
static int lengthOrZero(String input) {
    return input == null ? 0 : input.length();
}
~~~

Cách trả `0` là chính sách nghiệp vụ minh họa, không phải quy tắc chung. Có thể chọn ném exception có chủ đích khi null không hợp lệ, nhưng phải làm rõ tiền điều kiện.

### 8.3. Suppression qua comment hoặc external file

Một công cụ có thể cho phép một marker trong comment, hoặc file quản lý ngoại lệ theo `rule ID`, `path` và `location`. Cú pháp cụ thể **không được chuẩn hóa** giữa SpotBugs, Checkstyle, SonarJava, Semgrep, CodeQL và các engine khác.

Mẫu khái niệm:

~~~text
SUPPRESSION RECORD (mô tả, KHÔNG chạy trực tiếp):
  rule: possible-null-dereference
  source: src/main/java/example/LegacyParser.java
  symbol: LegacyParser.parse(...)
  location: verified expression
  rationale: false positive confirmed via guard and path proof
  owner: quality-team
  review-trigger: code or analyzer model changes
~~~

Một suppression trong hệ thống này có thể tồn tại ở **kết quả báo cáo** hoặc được áp dụng **trước khi xuất kết quả**, tùy engine. Không nên mặc định raw SARIF/JSON sẽ luôn chứa finding đã bị suppress.

## 9. Cùng một lỗi Java, bốn chính sách khác nhau

Xét:

~~~java
final class Greeting {
    static int length(String userName) {
        return userName.length();
    }
}
~~~

Giả sử phương thức được gọi với `null` từ một entry point hợp lệ, nên có đường NPE thật.

| Thao tác | Rule nullness có thể phát finding không? | Mã có hết NPE không? |
| --- | --- | --- |
| **Tắt nullness rule** | Không, với rule đã tắt | **Không** |
| **Lọc báo cáo dưới mức High** | Có thể đã phát, nhưng không hiện trong view | **Không** |
| **Loại file Greeting khỏi target** | Không kiểm tra như target; hiệu ứng liên phương thức tùy tool | **Không** |
| **Suppress warning tại Greeting.length** | Finding này có thể bị bỏ qua/ẩn | **Không** |
| **Sửa guard hoặc contract đúng** | Rule có thể không còn phát warning vì đường đã an toàn | **Có thể**, đối với lỗi cụ thể được xử lý |

Điểm khác biệt nằm ở **hành vi chương trình**, không ở màu sắc dashboard. Chỉ sự thay đổi đúng của code/contract/mô hình và bằng chứng xác minh mới giúp kết luận nguy cơ thật đã được xử lý.

### 9.1. Sự thay đổi số finding không phải chỉ số độ an toàn độc lập

Giả sử trước/sau thay đổi cấu hình:

~~~text
Before policy change:
  visible = 120

After policy change:
  visible = 15
~~~

Không thể suy ra 105 bug đã được sửa. Có thể 105 warning bị lọc, suppress, tắt rule hoặc mất target. Muốn đánh giá, cần so sánh **cùng commit, cùng tool, cùng scope và raw/configuration**, rồi phân loại nguyên nhân từng nhóm finding biến mất.

## 10. Quản trị suppression: FP, accepted risk và duplicate

Một suppression được duyệt cần dựa trên một **phân loại chính xác** của finding.

| Tình huống | Đánh giá sự thật | Hướng xử lý |
| --- | --- | --- |
| **False positive được chứng minh** | Đường lỗi không khả thi hoặc thuộc tính không vi phạm | Sửa rule/model hoặc suppression hẹp có lý do |
| **True positive, có cách sửa** | Lỗi thật | Ưu tiên sửa code và thêm test |
| **True positive, rủi ro được chấp nhận** | Lỗi vẫn thật | Quyết định rủi ro có owner, lý do và kỳ review; có thể cần ngoại lệ |
| **Duplicate** | Nhiều finding cùng root cause | Gộp issue/report; không tự coi mọi bản sao là FP |
| **Chưa xác minh** | Chưa đủ bằng chứng TP/FP | Giữ trạng thái điều tra, không suppress vĩnh viễn |
| **Ngoài phạm vi rule** | Rule không định nghĩa thuộc tính cần xét | Chuyển sang rule/kiểm tra thích hợp; ghi scope |

### 10.1. Rủi ro được chấp nhận vẫn là rủi ro

Nếu một resource leak thật được xác nhận nhưng nhóm đồng ý trì hoãn vì phạm vi ảnh hưởng thấp, không được đánh dấu là **false positive** chỉ để dashboard sạch. Đó là **accepted risk** hoặc **deferred remediation**, phải có owner và thời điểm xem lại.

### 10.2. Một suppression “vì scanner sai” cần bằng chứng

Ví dụ:

~~~java
static int lengthSafe(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
~~~

Nếu scanner vẫn cảnh báo dereference null tại `input.length()`, một review có thể chứng minh đường `input==null` đã thoát bằng `return` trước lệnh dùng. Đây **có thể** là FP do rule hoặc dữ liệu model. Nhưng trước khi suppress vẫn cần kiểm tra:

- Scanner đang phân tích **đúng source và bytecode của commit** chưa?
- Có một overload/phương thức khác cùng tên không?
- Có dynamic mutation nào liên quan không? (Trong đoạn mã local `String input` này không có ghi đè.)
- Finding thực sự chỉ đến dereference ở câu lệnh nào?

Khi đã xác minh, suppression hẹp có thể hợp lý trong khi rule/model được sửa. **Bằng chứng phải đi kèm quyết định.**

## 11. Phạm vi suppression: càng rộng càng nguy hiểm

Một annotation đặt ở cấp class hoặc package có thể che nhiều warning hơn mong muốn. Một file ignore pattern có thể vô tình match toàn bộ thư mục sau khi refactor.

### 11.1. So sánh bề rộng

| Phạm vi | Lợi ích | Rủi ro |
| --- | --- | --- |
| **Một rule tại một expression** | Rất ít finding khác bị ảnh hưởng | Tool có thể không hỗ trợ |
| **Một rule tại một method** | Dễ bảo trì, gắn được với contract của method | Bug mới cùng rule trong method có thể bị che |
| **Một rule trên file/class** | Thuận tiện với generated/legacy code | Che vấn đề mới trong file/class |
| **Nhóm rule trên module** | Giảm nhiễu lớn | Gần mức tắt rule trên module |
| **Wildcard trên toàn repository** | Dễ cấu hình | Khó chứng minh không làm mất coverage |

Nguyên tắc mặc định nên là **phạm vi nhỏ nhất có thể và minh bạch nhất**. Nếu công cụ không hỗ trợ granularity mong muốn, ghi rõ giới hạn và bổ sung kiểm soát thay thế.

### 11.2. Suppression có thể ảnh hưởng code mới theo thời gian

Một finding được suppress hôm nay vì điều kiện guard đúng có thể trở thành lỗi thật khi developer sửa phương thức và bỏ guard. Nếu ngoại lệ vẫn áp dụng cho cả method, bug mới có thể bị **ẩn**.

Do đó, phải review lại suppression khi:

- Hàm hoặc vùng mã thay đổi.
- Dependency/contract thay đổi.
- Analyzer hoặc rule nâng version.
- Quy tắc triage của tổ chức thay đổi.
- Đã đến hạn ngoại lệ hoặc hết thời hạn chấp nhận rủi ro.

## 12. Trình tự ra quyết định: sửa mã, sửa model hay thêm ngoại lệ?

Một quy trình review thực tế:

~~~mermaid
flowchart TD
    A["Nhận finding / yêu cầu ẩn warning"] --> B["Xác nhận commit, module, rule và đường đi"]
    B --> C{"Có lỗi thật với bằng chứng?"}
    C -->|Có| D{"Có thể sửa đúng gốc không?"}
    D -->|Có| E["Sửa code, hợp đồng hoặc cấu hình và test lại"]
    D -->|Chưa| F["Quản trị accepted risk, owner và hạn review"]
    C -->|Không, đã chứng minh FP| G["Sửa analyzer/model hoặc suppression hẹp có bằng chứng"]
    C -->|Chưa rõ| H["Điều tra thêm: guard, call chain, classpath, witness"]
    E --> I["Quét lại cùng scope/rule"]
    F --> I
    G --> I
    H --> B
    I --> J["Ghi quyết định; xác minh không mất coverage ngoài ý muốn"]
~~~

Sơ đồ minh họa cách chọn **biện pháp xử lý**, không thay cho quy định bảo mật hoặc chính sách phê duyệt nội bộ của tổ chức.

### 12.1. Thứ tự ưu tiên hợp lý

1. **Sửa lỗi thật trong code hoặc API contract** nếu có thể.
2. **Sửa mô hình phân tích** nếu lỗi do missing summary, false taint propagation hoặc điều kiện không được công cụ hiểu.
3. **Suppression hẹp** cho trường hợp đã chứng minh FP hoặc ngoại lệ có quyết định chính thức.
4. **Filter báo cáo** để ưu tiên xử lý nhưng giữ nguồn dữ liệu và số đếm minh bạch.
5. **Tắt rule hoặc loại source** chỉ khi có lý do phạm vi/chính sách rõ ràng và đã đánh giá phần phát hiện mất đi.

Không có thứ tự tuyệt đối cho mọi tổ chức; ví dụ một rule về style không áp dụng có thể được tắt ngay. Nhưng với rule bảo mật quan trọng, quyết định tắt/loại phải có đánh giá rủi ro phù hợp.

## 13. Chính sách rule profile trong IDE, build và CI

Một đội Java có thể có những lớp kiểm tra khác nhau:

~~~text
IDE:
  quick feedback, một số rule nhanh, scanner tùy người dùng

Pull request:
  tập rule đã duyệt, report issue mới, baseline hợp lệ

Main branch CI:
  phạm vi production modules đầy đủ theo chính sách

Release/security gate:
  những rule quan trọng + kiểm tra dependency + exception audit
~~~

Đây là **khung quy trình gợi ý**, không phải cấu hình mặc định của công cụ nào. Cần tránh việc IDE phát cảnh báo nullness nhưng CI **đã tắt nullness rule** mà không ai biết.

### 13.1. Phân biệt “PR gate” với “full scan”

Một chính sách có thể:

- Phân tích toàn bộ repository rồi chỉ **gating** findings mới trên dòng thay đổi.
- Chỉ phân tích những file được chỉnh sửa.
- Dùng incremental analysis với cache và dependency graph.
- Hiển thị báo cáo mới nhưng vẫn lưu finding cũ ở baseline.

Những phương pháp này có **độ bao phủ khác nhau**. Câu “PR pass, 0 new issues” chỉ nói về **điều kiện của PR gate**, không tự chứng minh hệ thống không có lỗi trong mã cũ.

### 13.2. Điều kiện build fail

Một quy tắc CI có thể fail khi có finding severity high chưa được xử lý, hoặc khi **scanner failed/timeout**. Hai loại trạng thái này nên được tách:

~~~text
CODE QUALITY GATE:
  Có finding nào vi phạm ngưỡng đã đặt?

ANALYSIS COMPLETENESS GATE:
  Scanner có chạy hoàn tất và quét đủ target không?
~~~

Một job không phát finding vì scanner không đọc được bytecode **không nên được coi là pass về mặt chất lượng mã**. Theo chính sách nhóm, scanner failure có thể phải fail pipeline hoặc tạo trạng thái không đạt yêu cầu cần điều tra.

## 14. Chỉ số theo dõi mà không đánh lừa nhóm phát triển

Không nên chỉ dùng `visible warning count` để đo sự cải thiện bảo mật hoặc chất lượng. Nên tách các chỉ số nếu engine hỗ trợ:

| Chỉ số | Điều cần biết |
| --- | --- |
| **Analyzed modules/files/classes** | Phạm vi thực so với kỳ vọng |
| **Enabled/disabled rules** | Những lớp lỗi đã được bật/tắt |
| **Raw findings** | Finding được engine ghi nhận, khi có dữ liệu |
| **Suppressed findings** | Số/lý do ngoại lệ, nếu thống kê được |
| **Visible findings** | Những vấn đề người dùng thấy trong view |
| **Gate-blocking findings** | Những finding khiến CI không đạt |
| **Baseline findings** | Những cảnh báo cũ đang được quản lý |
| **New findings** | Cảnh báo phát sinh từ thay đổi |
| **Unresolved symbols / skipped files** | Những phần có thể gây false negative |
| **Suppression expiry/review debt** | Ngoại lệ cần được xem lại |

Một thay đổi policy có thể làm visible count giảm mà raw count và rủi ro thật không đổi. Dashboard nên thể hiện **nguyên nhân thay đổi**, không biến mọi số giảm thành thành tích sửa bug.

### 14.1. Precision/recall không thể tính từ warning count đơn lẻ

- **Precision** cần biết bao nhiêu finding là TP/FP theo ground truth đáng tin.
- **Recall** cần biết bao nhiêu lỗi thật bị bỏ sót (FN).
- Khi chỉ ẩn finding, precision/recall **của tập hiển thị** có thể thay đổi trong khi engine không thay đổi.
- Khi tắt rule hoặc exclude code, số FN trong phạm vi đánh giá tổng thể có thể tăng.

Nếu chỉ có `0 visible findings`, không có thông tin đủ để suy ra recall hoặc vắng lỗi.

## 15. Ví dụ tích hợp nhiều cơ chế trong một pipeline

Giả sử một dự án gồm:

~~~text
app-api/
  src/main/java/.../HttpAdapter.java
  src/test/java/.../HttpAdapterTest.java
core/
  src/main/java/.../AccountService.java
batch-worker/
  src/main/java/.../ReportWorker.java
generated-mapper/
  build/generated/sources/.../MapperImpl.java
~~~

Đội phát triển muốn ưu tiên security findings trên pull request. Có bốn đề xuất khác nhau:

| Đề xuất | Cơ chế | Câu hỏi cần hỏi |
| --- | --- | --- |
| “Tắt rule XSS trên toàn bộ repo” | **Tắt luật** | Rule không phù hợp thật, hay đang có nhiều FP cần model tốt hơn? |
| “Dashboard chỉ hiện High/Critical” | **Report filter** | Raw/medium findings có còn được theo dõi và dùng ở gate khác không? |
| “Loại `batch-worker` khỏi scan” | **Source exclusion** | Worker có xử lý input không tin cậy hoặc chứa sink quan trọng không? |
| “Bỏ qua một cảnh báo ở `AccountService.parse`” | **Localized suppression** | Có chứng cứ FP, rule ID và phạm vi nhỏ, owner/review không? |

### 15.1. Nguy cơ khi dùng sai loại chính sách

Nếu worker nhận CSV từ đối tác rồi đưa dữ liệu qua generated mapper tới SQL, việc loại nguyên module worker hoặc generated mapper khỏi **data-flow analysis** có thể làm mất đường injection thật.

Nếu chỉ muốn giảm cảnh báo style trên mã sinh, phương án ưu tiên là **lọc style diagnostics của generated code nhưng giữ data-flow context**, trong trường hợp tool hỗ trợ. Nếu không hỗ trợ, phải ghi rõ mức coverage giảm và cân nhắc cách khác.

### 15.2. Không nên coi mọi warning style là security finding

Bật/tắt một rule tên biến hoặc số dòng có tác động khác tắt rule SQL injection. Chính sách tốt phải đánh giá **thuộc tính và hậu quả bỏ sót**, chứ không dùng một mẫu duy nhất cho mọi rule.

## 16. Sự khác biệt giữa baseline, suppression và filter

Ba thuật ngữ này đôi khi xuất hiện cùng lúc trong dashboard:

### 16.1. Baseline

**Baseline** thường là tập finding đã biết tại một mốc. Chính sách PR có thể chỉ yêu cầu **không tạo thêm finding mới** so với baseline, trong khi vẫn quản lý nợ kỹ thuật cũ.

Baseline không chứng minh những finding cũ sai. Nó chỉ là cơ chế **phân biệt nợ cũ và nợ mới**. Nếu baseline được cập nhật tùy tiện, bug mới có thể bị nuốt vào danh sách “đã chấp nhận”.

### 16.2. Suppression

**Suppression** thường là ngoại lệ có chủ đích cho một finding/rule/location, ví dụ một false positive đã chứng minh. Nó nên có lý do, owner và phạm vi rõ. Tùy tool, suppression có thể được lưu trong source hoặc cấu hình, và có thể ảnh hưởng engine/report ở những giai đoạn khác nhau.

### 16.3. Report filter

**Filter** là cách chọn phần nào của các kết quả được **xem hoặc gating**. Một finding không hiện trong view vì filter **không tự có** quyết định suppression hay trạng thái false positive.

### 16.4. Issue workflow state

Trạng thái `open`, `in progress`, `false positive`, `accepted risk`, `resolved` hoặc `won't fix` là **đánh giá/hành động**, không phải bằng chứng thực thi của scanner. Đừng trộn mọi trạng thái “closed” thành một nhóm không có lỗi.

## 17. Xác minh thay đổi policy trên kết quả thực

Trước và sau khi sửa cấu hình, hãy so sánh **cùng commit, cùng artifact và cùng môi trường**, trừ khi chính việc đổi công cụ/phiên bản là nội dung đang thử nghiệm.

### 17.1. Ma trận so sánh trước–sau

~~~text
Version/revision      : identical
Scanner + rule profile: record explicitly
Modules/source sets   : compare expected vs analyzed
Input artifacts       : source roots, class dirs, JARs
Rule IDs enabled      : before / after
Exclude patterns      : before / after
Suppressions          : added / removed / expanded
Reporting filters     : before / after
Raw / visible findings: compare if available
Scan status           : completed / partial / skipped
~~~

Một cảnh báo biến mất có thể có năm lý do:

1. **Bug được sửa** và đường lỗi không còn khả thi.
2. **Rule/model thay đổi** nên không còn phát hiện cùng đường.
3. **Source/artifact bị loại** khỏi target.
4. **Finding bị suppress/ẩn** bởi policy.
5. **Kết quả chưa đầy đủ** do build, timeout, skip hoặc classpath thiếu.

Hãy xác định lý do đúng trước khi ghi “resolved”.

### 17.2. Test dương và test âm cho rule/policy

Khi điều chỉnh rule hoặc suppression, dùng các ca kiểm chứng:

~~~java
final class NullnessPolicyExamples {
    static int bad(String value) {
        return value.length(); // Có nguy cơ nếu caller cho phép null
    }

    static int guarded(String value) {
        return value == null ? 0 : value.length();
    }
}
~~~

Trong môi trường kiểm thử phân tích được cấu hình nhận biết nullness:

- **Positive control:** rule cần phát hiện `bad` nếu không có contract loại null.
- **Negative control:** rule không nên báo NPE ở `guarded` theo đúng đoạn mã.
- **Suppression check:** ngoại lệ được thêm cho đúng location phải không vô tình che một finding mới ở nơi khác.
- **Scope check:** module chứa các ca này thật sự được quét.

Không thể suy từ một ca test rằng rule chính xác cho mọi Java program; nó chỉ chứng minh **hành vi cụ thể của cấu hình** trên những ca đã kiểm chứng.

## 18. Quản lý ngoại lệ như một tài sản kỹ thuật

Một suppression hoặc source exclusion có khả năng gây mất coverage, vì vậy nên được quản lý tương tự những thay đổi có ảnh hưởng tới kiểm thử.

### 18.1. Trường thông tin nên có

~~~text
Exception ID:
Rule ID and category:
Tool and version:
Location / module / source set:
Decision: FP / accepted risk / non-applicable rule
Evidence:
Reason for exception:
Owner:
Approver:
Created date:
Review-by date or review trigger:
Fallback control:
Reference to issue or change:
Expected coverage impact:
~~~

Đây là **mẫu quản trị**, không phải định dạng file của bất kỳ scanner cụ thể.

### 18.2. Yêu cầu phê duyệt theo rủi ro

- Tắt **style rule không phù hợp** có thể chỉ cần quyết định của nhóm code quality.
- Tắt **security source-to-sink rule** hoặc loại module nhận dữ liệu ngoài nên có review của nhóm phụ trách chất lượng/bảo mật tương ứng.
- Suppress một FP đã chứng minh có thể làm ở phạm vi hẹp với bằng chứng tại code review.
- Chấp nhận rủi ro thật phải được đánh dấu **accepted risk**, không đổi thành false positive.

Đây là **khuyến nghị kỹ thuật chung**; quyền phê duyệt cụ thể do chính sách tổ chức quyết định.

### 18.3. Hạn dùng và kiểm tra lại

Ngoại lệ nên có:

- **Trigger:** code đổi, rule/model nâng cấp, dependency đổi.
- **Hạn review:** đặc biệt với ngoại lệ tạm thời hoặc accepted risk.
- **Đầu mối xử lý:** người hoặc đội chịu trách nhiệm.
- **Khả năng truy vết:** commit/PR và bằng chứng dẫn đến quyết định.

Nếu một suppression không còn cần thiết sau khi sửa mã hoặc nâng scanner, nên gỡ để **khôi phục khả năng phát hiện** khi code sau này thay đổi.

## 19. Các lỗi cấu hình và suy luận thường gặp

| Sai lầm | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| “0 visible findings nghĩa là 0 bugs” | Có thể do filter, baseline, rule disabled hoặc source exclusion | Đối chiếu scope, rule, raw data và trạng thái scan |
| Tắt cả rule security vì có vài FP | Có thể bỏ nhiều lỗi thật | Triage FP, cải thiện model, giới hạn ngoại lệ |
| Loại generated code khỏi mọi phân tích chỉ để giảm style noise | Có thể làm đứt luồng data-flow liên phương thức | Tách style reporting khỏi data-flow context nếu hỗ trợ |
| Coi mọi accepted risk là FP | Rủi ro vẫn có thật | Giữ phân loại TP và quyết định chấp nhận riêng |
| Gắn `@SuppressWarnings` bất kỳ rồi cho rằng scanner sẽ hiểu | Engine khác nhau hỗ trợ key/cú pháp khác nhau | Kiểm tra tài liệu công cụ và log kết quả |
| Suppress cả class để bỏ một warning | Bug mới cùng rule có thể bị ẩn | Dùng phạm vi nhỏ và có trigger review |
| Chỉ nhìn dashboard mà không xem branch/filter | Có thể đang hiển thị một phần dữ liệu | Lưu rõ filter, scope và số liệu liên quan |
| Không xác minh source/bytecode tương ứng commit | Scan có thể dùng artifact cũ | Rebuild/đối chiếu version, JDK, classpath |
| Scanner timeout nhưng job vẫn báo pass | Không có kết quả đầy đủ | Theo dõi completeness riêng và cấu hình gate |
| Đếm raw và visible như cùng một tập | Các tầng chính sách khác nhau | Ghi tên và định nghĩa từng chỉ số |

## 20. Bài tập thực hành có đáp án

### Bài A — Xác định đúng cơ chế

Một dashboard ẩn tất cả finding severity `Low` nhưng scanner vẫn chạy các rule tương ứng và vẫn giữ chúng trong raw report.

**Câu hỏi:** Đây là loại nào trong bốn cơ chế?

**Đáp án:** **Lọc báo cáo**. Đó không phải tắt rule; các finding vẫn tồn tại ở tầng kết quả ban đầu theo mô tả.

### Bài B — Tắt nullness rule

~~~java
static int unsafeLength(String input) {
    return input.length();
}
~~~

Nhóm tắt rule `possible-null-dereference` và báo cáo không còn cảnh báo.

**Câu hỏi:** Mã có an toàn hơn không?

**Đáp án:** Không. Nếu được gọi với `null`, method vẫn ném `NullPointerException`. Rule bị tắt chỉ làm **mất một cơ chế phát hiện**. Cần kiểm tra và sửa code/contract, không đồng nhất thay đổi policy với sửa bug.

### Bài C — Exclude worker module

CI quét `api` và `core`, nhưng loại `worker` khỏi target. Worker đọc dữ liệu queue và thực thi raw SQL.

**Câu hỏi:** Có thể công bố toàn ứng dụng không có injection không?

**Đáp án:** Không. Worker nằm ngoài phạm vi. Cần xác minh đường queue → worker → repository, đưa module vào scan thích hợp hoặc ghi rõ giới hạn của job; nếu rủi ro quan trọng, bổ sung một job khác cũng phải được kiểm chứng.

### Bài D — Suppression tại vị trí hay tắt luật?

Một cảnh báo NPE đã được chứng minh là FP vì đường `null` luôn return trước dereference. Nhóm chỉ muốn không hiện warning tại một method; những nơi khác vẫn phải được kiểm tra.

**Câu hỏi:** Chọn cơ chế nào?

**Đáp án:** **Suppression hẹp cho rule/vị trí**, nếu công cụ hỗ trợ, kèm bằng chứng và review trigger; tốt hơn tắt toàn bộ nullness rule. Cũng nên xem có thể sửa model/rule để không cần suppression không.

### Bài E — Annotation không phổ quát

Developer thêm:

~~~java
@SuppressWarnings("some-security-rule")
static void run() {
    // ...
}
~~~

**Câu hỏi:** Có chắc rule security của scanner bị bỏ qua không?

**Đáp án:** Không. `@SuppressWarnings` chỉ có hiệu lực đối với các category/key mà compiler hoặc công cụ cụ thể công nhận. Phải kiểm tra rule ID, phạm vi được hỗ trợ và log/output của scanner; annotation không sửa runtime behavior.

### Bài F — Baseline là gì?

Một repository có 300 warning cũ trong baseline. Pull request không tạo finding mới, dashboard ghi `0 new issues`.

**Câu hỏi:** Đã hết 300 warning cũ chưa?

**Đáp án:** Chưa. Chỉ biết PR không phát sinh finding mới theo quy tắc so với baseline. Phải xem **total/raw/baseline** và trạng thái xử lý riêng để xác định cảnh báo cũ đã được sửa hay chưa.

### Bài G — Generated mapper và taint

Đường dữ liệu:

~~~text
HTTP input -> Controller -> GeneratedMapper -> Repository -> SQL sink
~~~

Nhóm muốn bỏ qua style findings trên `GeneratedMapper`.

**Câu hỏi:** Có nhất thiết phải exclude toàn bộ GeneratedMapper khỏi analyzer không?

**Đáp án:** Không. Nếu công cụ hỗ trợ, nên loại **style diagnostics** trên generated code nhưng giữ class/summary để theo dõi luồng dữ liệu. Loại hẳn source/bytecode có thể làm mất đường taint thực.

### Bài H — Accepted risk có phải FP?

Một resource leak thật đã được tái hiện. Nhóm đồng ý trì hoãn sửa và suppress warning trong một bản phát hành.

**Câu hỏi:** Có được gắn finding là false positive không?

**Đáp án:** Không. Nó là **true positive với rủi ro được chấp nhận/tạm hoãn**, cần owner, lý do, phạm vi và thời điểm review. Suppression không thay đổi sự thật lỗi vẫn tồn tại.

### Bài I — Phân tích số finding giảm

Trước thay đổi CI báo 80 visible findings; sau thay đổi chỉ còn 10. Không có commit sửa code, nhưng profile tắt hai rule và dashboard thêm severity filter.

**Câu hỏi:** Có thể báo “70 lỗi đã được sửa” không?

**Đáp án:** Không. Phần giảm có thể do **rule bị tắt và filtering**. Phải xem cấu hình trước/sau, raw findings nếu có và nguồn artifact thực; chỉ những finding không còn vì đã sửa bug mới có thể được ghi là remediated.

### Bài J — Suppression quá rộng

Một annotation suppression ở cấp class ban đầu dùng để bỏ một FP. Vài tháng sau, một method mới có bug cùng rule nhưng không được báo.

**Câu hỏi:** Cơ chế nào gây rủi ro, và phải thay chính sách ra sao?

**Đáp án:** **Suppression tại phạm vi class quá rộng**. Nên thu hẹp theo method/expression hoặc rule-location chính xác, gắn review trigger khi code đổi và kiểm thử positive control để nhận biết bug mới.

### Bài K — Scan success nhưng thiếu artifact

Pipeline báo `SUCCESS`, 0 warning. Scanner không resolve được JAR chứa implementation và một module có 0 class được đọc.

**Câu hỏi:** Có thể kết luận không có lỗi không?

**Đáp án:** Không. Cần kiểm tra **analysis completeness** riêng, xác minh artifact/source set/classpath và cấu hình gate. Việc không có warning khi target không được đọc hoặc call graph thiếu **không phải chứng minh an toàn**.

### Bài L — Lập bảng quyết định

Có bốn yêu cầu:

1. Rule naming convention không áp dụng cho generated files.
2. Một FP nullness đã có chứng minh path guard.
3. Dashboard cần chỉ hiện finding mới của PR.
4. Một module queue listener chưa được scan và chứa source dữ liệu bên ngoài.

**Gợi ý đáp án:**

| Yêu cầu | Hướng đúng hơn |
| --- | --- |
| 1 | Điều chỉnh **phạm vi rule style** hoặc lọc style reporting ở generated files; không loại data-flow context nếu còn cần |
| 2 | Sửa model hoặc **suppression tại vị trí** có bằng chứng và review |
| 3 | **New-code report filter/baseline**, ghi rõ không phải full safety claim |
| 4 | **Mở rộng source/module targets**, sửa classpath/model; không dùng suppression để che thiếu coverage |

## 21. Mẫu checklist review chính sách và ngoại lệ

Trước khi merge một thay đổi làm giảm warning, kiểm tra:

1. **Nó thuộc cơ chế nào?** Disable rule, report filter, source exclusion hay suppression?
2. **Rule ID, path, module, source set và artifact** được thay đổi chính xác là gì?
3. **Mã được phân tích ít hơn** hay chỉ có finding được hiển thị ít hơn?
4. **Có ảnh hưởng call graph, heap hoặc taint propagation** qua những file/class bị loại không?
5. **Có finding thật nào bị che** và đã có quyết định rủi ro hợp lệ chưa?
6. **Bằng chứng false positive** có đủ không, hay đây mới là phỏng đoán?
7. **Suppression có phạm vi nhỏ nhất** và có owner/review trigger không?
8. **Báo cáo mới có cùng commit, JDK, dependency, rule profile** để so sánh không?
9. **Raw và visible findings** được tách khi engine hỗ trợ chưa?
10. **Scanner success/completeness** được kiểm tra độc lập với `0 warnings` chưa?
11. **Positive/negative controls** có xác nhận rule vẫn phát hiện lỗi thật tại vùng không được suppress không?
12. **Quyết định có thể truy vết** qua PR/issue và có thời điểm đánh giá lại không?

## 22. Ghi nhớ

- **Tắt luật** làm một loại kiểm tra không còn chạy trong phạm vi được tắt. Đây là thay đổi **năng lực phát hiện**, không phải sửa lỗi Java.
- **Lọc báo cáo** thay đổi **những finding được hiển thị hoặc tính vào gate**, nếu là filter hậu xử lý. Finding có thể vẫn tồn tại trong raw results.
- **Loại nguồn** thay đổi **tập mã/artifact mục tiêu**; tùy công cụ, việc loại cũng có thể làm đứt CFG/call graph/data-flow, đặc biệt với mã sinh hoặc thư viện.
- **Suppression tại vị trí** là ngoại lệ cho **một rule/finding ở phạm vi cụ thể**; mức độ hẹp và thời điểm áp dụng phụ thuộc scanner. Một suppression trên cả method/class có thể che bug mới sau này.
- **False positive được chứng minh, duplicate và accepted risk là ba tình huống khác nhau.** Không được gọi bug thật là FP chỉ vì đã được chấp nhận bỏ qua.
- **Baseline, severity filter, new-code view, suppression và disabled rule** có những tác động khác nhau đến chỉ số. Số warning giảm **không chứng minh** số bug thật giảm.
- Trong **IDE, Maven/Gradle và CI**, hãy theo dõi đồng thời **rule đang bật, module/class được phân tích, trạng thái scanner, ngoại lệ, raw/visible finding và gate**.
- Một chính sách tốt chọn **phạm vi nhỏ nhất có bằng chứng**, được review theo rủi ro và được kiểm tra lại khi code hoặc rule/model thay đổi. **0 visible warnings không đồng nghĩa 0 bugs**.
