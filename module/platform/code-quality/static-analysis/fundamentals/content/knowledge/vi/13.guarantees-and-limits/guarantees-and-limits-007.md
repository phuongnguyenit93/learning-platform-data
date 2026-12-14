# Timeout, bỏ qua tệp và lỗi phân tích không phải là kết quả sạch

Một lần chạy công cụ phân tích tĩnh Java kết thúc mà **không có cảnh báo** chưa đủ để khẳng định mã đã được kiểm tra đầy đủ. Nếu công cụ **hết thời gian** (*timeout*), **không quét một số tệp** (*skipped/excluded files*), **không đọc được bytecode** hoặc **báo lỗi trong quá trình phân tích**, báo cáo có thể chứa **0 finding** đơn giản vì công cụ **chưa nhìn thấy phần mã có vấn đề**.

Bài này thuộc chương **Bảo đảm và giới hạn** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là cách diễn giải độ tin cậy của kết quả phân tích tĩnh mã nguồn và bytecode, phân biệt **không phát hiện lỗi** với **không đủ khả năng kết luận**, và thiết kế quy trình đưa công cụ Java vào IDE, build, CI sao cho một lần quét bị gián đoạn không tự biến thành dấu kiểm xanh sai lệch.

> **Nguyên tắc:** “Không có cảnh báo được báo cáo” là một quan sát về **đầu ra**. “Đã phân tích thành công toàn bộ phạm vi bắt buộc” là một khẳng định về **quy trình**. Hai việc đó phải được xác minh **riêng biệt** trước khi đưa ra kết luận.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trạng thái **clean**, **findings**, **incomplete**, **failed**, **not run** và **unknown** của một lần phân tích.
2. Giải thích tại sao timeout, loại trừ tệp, lỗi parser, lỗi classpath, ngoại lệ nội bộ, thiếu rule và báo cáo cũ có thể làm số lượng finding bằng 0.
3. Thiết kế tiêu chí kiểm tra **độ bao phủ của quá trình phân tích**: tập tệp/module dự kiến, tập đã thử, tập phân tích thành công và tập bị bỏ qua.
4. Xây một **quality gate ba trạng thái**: PASS, FAIL và INCOMPLETE/UNKNOWN; không đánh đồng thất bại thực thi với việc mã sạch.
5. Đọc kết quả công cụ phân tích Java trong IDE, Gradle/Maven và CI theo đúng phạm vi source set, bytecode, dependency và cấu hình rule.
6. Kiểm tra thực nghiệm rằng pipeline không chấp nhận báo cáo rỗng, thiếu hoặc không đầy đủ như một lần quét thành công.

## 1. “Không có finding” khác “kết quả sạch” ở đâu?

**Finding** là một cảnh báo hoặc kết quả phát hiện cụ thể mà rule phân tích báo ra. Ví dụ: một khả năng `NullPointerException`, dữ liệu chưa tin cậy tới sink, tài nguyên có thể chưa đóng, hoặc phép kiểm tra không hợp lệ.

**Kết quả sạch** theo nghĩa kỹ thuật nên được diễn giải có điều kiện:

> Trong **phạm vi được cấu hình**, với **những rule đã bật** và **những giả định/mô hình mà công cụ hỗ trợ**, quá trình phân tích **hoàn tất hợp lệ**, và **không báo finding thuộc tiêu chí đang xét**.

Câu đó **không** tương đương chứng minh chương trình không có lỗi hoặc lỗ hổng. Ngay cả một lần quét hoàn tất vẫn có thể bỏ sót vấn đề vì giới hạn rule, mô hình đường đi, reflection, concurrency hoặc dữ liệu ngoài phạm vi.

### 1.1. Bốn câu hỏi phải tách biệt

| Câu hỏi | Ví dụ kiểm tra | Nếu chưa trả lời được |
|---|---|---|
| **Đã thực sự chạy chưa?** | Task analyzer được gọi, không bị điều kiện CI bỏ qua | `NOT_RUN`, không phải clean |
| **Đã chạy trên đúng phạm vi chưa?** | Đúng module, source set, `.java`/`.class`, dependency và rule | Kết quả chỉ áp dụng cho phạm vi đã quét |
| **Đã hoàn tất hợp lệ chưa?** | Không timeout, crash, parse error, mất report hoặc lỗi không được xử lý | `INCOMPLETE` / `FAILED` / `UNKNOWN` |
| **Có finding nào không?** | Báo cáo hợp lệ, số finding sau chính sách baseline/suppression | Chỉ là đánh giá **sau khi** ba câu trên đạt |

Ví dụ một báo cáo hiển thị:

```text
Findings: 0
Processed files: 86
Expected files: 100
Timed out: 9
Parse failures: 5
```

Ở đây **14 tệp chưa được phân tích thành công**, nên không thể gọi lần quét là “100 tệp sạch”. Kết luận phù hợp là **“không có finding được báo cáo trên 86 tệp đã xử lý; lần phân tích chưa đầy đủ”**, đồng thời cần điều tra 9 timeout và 5 parse failure.

### 1.2. Bảng diễn giải kết quả

| Tình huống | Finding thấy được | Kết luận có thể đưa ra |
|---|---:|---|
| Tất cả đơn vị bắt buộc được xử lý; rule chạy xong; không finding | 0 | **CLEAN trong phạm vi/rule xác định** |
| Xử lý đầy đủ, có finding chưa được chấp nhận | 3 | **FINDINGS**; quality gate có thể FAIL |
| Một tệp timeout, các tệp còn lại không finding | 0 | **INCOMPLETE**; không thể kết luận sạch toàn phạm vi |
| Một module bị skip ngoài chủ đích | 0 | **INCOMPLETE** do thiếu phạm vi |
| Công cụ không chạy vì task bị disable | 0 hoặc không report | **NOT_RUN**, không phải clean |
| Parser báo lỗi ở một tệp bắt buộc | 0 | **INCOMPLETE/FAILED**, phụ thuộc lỗi và chính sách |
| Báo cáo không được tạo hoặc không đọc được | Không biết | **UNKNOWN/FAILED**, không thể khẳng định clean |
| Công cụ trả 0 nhưng sử dụng report từ commit cũ | 0 | **Không đủ bằng chứng** cho commit hiện tại |

Một lần chạy còn có thể có **cả finding lẫn phân tích chưa đầy đủ**. Khi đó phải giữ **cả hai thông tin**: những lỗi đã phát hiện cần xử lý, đồng thời những đơn vị chưa phân tích vẫn là khoảng trống cần khắc phục.

## 2. Pipeline phân tích tĩnh có nhiều giai đoạn có thể thất bại

Để hiểu vì sao một tệp không tạo finding, hãy nhìn quá trình tổng quát của static analyzer:

```text
[Phát hiện đầu vào]
       |
       v
[Đọc source / class / jar]
       |
       v
[Parse và kiểm tra định dạng]
       |
       v
[Phân giải tên, kiểu, dependency]
       |
       v
[Dựng AST, CFG, IR, call graph]
       |
       v
[Chạy rule, data flow, abstract interpretation]
       |
       v
[Tổng hợp finding + suppression/baseline]
       |
       v
[Xuất báo cáo và trạng thái thực thi]
       |
       v
[Quality gate trong CI]
```

Thất bại ở bất kỳ giai đoạn nào đều có thể khiến một phần hoặc toàn bộ mã **không được đánh giá**:

- Không tìm ra tệp đầu vào: không có gì để parse.
- Tệp có cú pháp/định dạng không hỗ trợ: không dựng được biểu diễn trung gian.
- Thiếu dependency: phân giải lời gọi hoặc kiểu không đầy đủ; kết quả phụ thuộc chính sách công cụ.
- Hết thời gian khi phân tích CFG/data flow: chưa có kết luận hoàn chỉnh cho phương thức.
- Rule bị tắt hoặc fail khi thực thi: không tạo finding cho lỗi thuộc rule đó.
- Báo cáo bị lỗi khi ghi hoặc upload: pipeline có thể không nhận được kết quả thực sự.
- Quality gate đọc nhầm báo cáo trống/cũ: hiện “đạt” mà thiếu bằng chứng mới.

**Không nên mặc định mọi công cụ đều có các giai đoạn và cơ chế lỗi giống nhau.** Nhiều analyzer dùng lối phân tích nhanh theo AST, có công cụ phân tích bytecode, có công cụ dùng model liên phương thức phức tạp. Nhưng nguyên tắc chung là: **mỗi giai đoạn có trạng thái thành công riêng**, và lỗi ở giai đoạn trước không thể được biến thành bằng chứng không có lỗi ở giai đoạn sau.

## 3. Timeout không có nghĩa “không tìm thấy lỗi”

**Timeout** xảy ra khi một thao tác bị dừng vì vượt quá ngân sách thời gian. Một lần phân tích Java có thể timeout ở nhiều cấp độ:

| Cấp timeout | Ví dụ | Phạm vi có thể chưa được phân tích |
|---|---|---|
| **Rule** | Data-flow rule bị giới hạn thời gian trên một phương thức | Kết luận của rule tại phương thức đó |
| **Method/class** | Phân tích vòng lặp hoặc số nhánh quá lớn | Một hoặc nhiều đơn vị nhỏ |
| **Module/project** | Bộ phân tích dừng sau ngân sách của source set | Nhiều class/tệp |
| **CI job/process** | Runner hủy tiến trình vì job timeout | Toàn bộ phần chưa hoàn thành, có thể mất cả báo cáo |
| **Report upload** | Phân tích xong nhưng upload vượt thời gian hoặc mạng lỗi | Dữ liệu ở hệ thống tổng hợp không đầy đủ |

Trong static analysis, **độ phức tạp có thể tăng mạnh** với các nhánh, heap aliasing, context-sensitive call graph và tập trạng thái trừu tượng. Công cụ đôi khi chọn **ngừng đi sâu** thay vì tốn tài nguyên vô hạn. Đó có thể là quyết định kỹ thuật hợp lý, nhưng phải được ghi nhận là **giới hạn phân tích**.

### 3.1. Ví dụ Java với nhiều đường đi

```java
public final class RiskyExample {
    static int lengthOrFail(String input, int mode) {
        String chosen;

        if ((mode & 1) == 0) {
            chosen = input;
        } else {
            chosen = "fallback";
        }

        if (mode > 100) {
            chosen = null;
        }

        return chosen.length(); // Có đường đến đây với chosen == null.
    }
}
```

Nếu `mode > 100`, chương trình đặt `chosen = null` và lời gọi `length()` sẽ ném `NullPointerException` (trừ những trường hợp bất thường trước đó không liên quan ở ví dụ đơn giản). Một analyzer hỗ trợ nullness theo đường đi có thể phát hiện khả năng này.

Nhưng nếu rule bị timeout **trước khi hoàn tất phân tích phương thức**, việc báo cáo **không chứa cảnh báo** không chứng minh `chosen.length()` an toàn. Nó chỉ nói rằng không có finding hoàn chỉnh được đưa vào báo cáo ở thời điểm dừng.

### 3.2. Timeout phải được biểu diễn như thế nào?

Thay vì:

```text
RiskyExample.java: 0 findings -> CLEAN
```

nên ghi:

```text
RiskyExample.java:
    analysis_status = TIMED_OUT
    affected_rules  = [path-sensitive-nullness]
    findings        = unknown/incomplete
```

Nếu công cụ đã tìm được một finding trước timeout, vẫn giữ finding đó. Nhưng **không** biến phần chưa phân tích thành “đã kiểm tra và không có lỗi”.

### 3.3. Tăng timeout không phải cách giải quyết duy nhất

Khi timeout:

1. Xác định timeout của **runner**, analyzer, rule hay thao tác ghi/upload report.
2. Kiểm tra log, độ sâu call graph, số nhánh, heap abstraction và rule tốn thời gian.
3. Đảm bảo công cụ có **đủ bộ nhớ, classpath, cấu hình và phiên bản tương thích**.
4. Cân nhắc chia source set/module, giới hạn scope *có chủ đích* hoặc thay đổi chiến lược phân tích.
5. Tăng ngân sách thời gian phù hợp nếu chi phí chấp nhận được.
6. Nếu vẫn không hoàn tất, **đánh dấu chưa được kiểm chứng**, không tự động chấp nhận kết quả 0 finding.

Một timeout có thể lặp lại mang tính hệ thống ở cùng class. Nếu CI chỉ nhìn số finding, chính phần mã khó phân tích nhất sẽ liên tục bị **loại khỏi mức bảo vệ** mà nhóm phát triển không nhận ra.

## 4. Bỏ qua tệp: scope đã thay đổi, không phải mã trở nên an toàn

Tệp có thể bị bỏ qua theo chủ đích hoặc vô ý:

- **Explicit exclusion:** cấu hình bỏ qua test, generated source hoặc một thư mục.
- **Implicit exclusion:** glob chỉ chọn `src/main/java` và bỏ các source set khác.
- **Module discovery:** một module không thuộc tập task được chạy hoặc bị disable.
- **File filtering:** một loại định dạng, kích thước hay phần mở rộng không được hỗ trợ.
- **Incremental analysis:** chỉ phân tích file thay đổi, dùng cache hoặc kết quả trước cho phần còn lại.
- **Task skipped / up-to-date:** hệ thống build không chạy lại task; nếu cache hoặc đầu vào không hợp lệ, kết luận có thể sai.
- **Unsupported language/version:** analyzer bỏ file chứa syntax mới mà nó không đọc được.

**Skip có chủ đích không nhất thiết là lỗi.** Nếu nhóm dự án quy định không phân tích generated files do không sở hữu mã nguồn, thì `excluded` có thể là một quyết định scope hợp lệ. Nhưng kết luận phải được viết: **“Sạch trong phạm vi đã bao gồm”**, không phải “toàn repository sạch”.

### 4.1. Ví dụ một cấu hình scope minh họa

Đây là **YAML giả định để diễn giải**, không phải cú pháp cấu hình thực tế của PMD, SpotBugs hay Checkstyle:

```yaml
analysisPlan:
  include:
    - "app/src/main/java/**/*.java"
    - "domain/src/main/java/**/*.java"
  exclude:
    - "**/generated/**"
  requiredModules:
    - "app"
    - "domain"
```

Giả sử mã xử lý phân quyền thực sự nằm tại `gateway/src/main/java/...`, không có trong danh sách `include`. Pipeline có thể xử lý mọi tệp mà nó **được bảo phải xử lý**, không có finding và exit thành công, nhưng **module `gateway` chưa được kiểm tra**.

Để nhận ra trường hợp này, cần so sánh **scope được công cụ áp dụng** với **scope thực sự bắt buộc theo chính sách dự án**. Chỉ nhìn log của analyzer đôi khi không phát hiện module bị thiếu từ trước giai đoạn discovery.

### 4.2. Phân biệt trạng thái từng tệp

| Trạng thái tệp | Diễn giải | Có thể coi là đã phân tích sạch? |
|---|---|---|
| `ANALYZED`, không finding, đủ các rule yêu cầu | Đã phân tích thành công trong phạm vi áp dụng | **Có, với phạm vi/rule cụ thể** |
| `EXCLUDED_BY_POLICY` | Tệp nằm ngoài scope theo quy định đã duyệt | Không; chỉ có thể coi **không thuộc phạm vi đánh giá** |
| `SKIPPED_UNEXPECTEDLY` | Tệp lẽ ra phải quét nhưng bị bỏ qua | **Không** |
| `NOT_DISCOVERED` | Tệp thuộc phạm vi nhưng không được liệt kê | **Không** |
| `UNSUPPORTED` | Định dạng/ngôn ngữ không được xử lý | **Không** |
| `CACHED_RESULT` | Dùng lại kết quả trước | Chỉ khi có bằng chứng cache hợp lệ cho đúng input/rule/tool |

Đặc biệt, **tệp không xuất hiện trong báo cáo** là trạng thái mơ hồ. Nó có thể không chứa finding, đã bị loại trừ hoặc thậm chí chưa từng được phát hiện. Cần một **manifest đầu vào và trạng thái xử lý**, không chỉ danh sách finding.

### 4.3. Với bytecode Java, “tệp” không phải lúc nào cũng là `.java`

Một số công cụ quét `.class` hoặc `.jar`. Nếu hệ thống build không tạo bytecode cho một source set, analyzer bytecode sẽ **không nhìn thấy** mã của source set ấy.

Ví dụ, chạy một task phân tích `main` mà không chạy task tương ứng cho `test` không đồng nghĩa test code sạch. Nếu các module sử dụng annotation processor, generated bytecode, Kotlin/Scala xen kẽ hoặc thư viện bên ngoài, phạm vi kết quả còn phụ thuộc **các artifact thực sự đưa vào tool**, không chỉ số lượng file `.java` trên đĩa.

## 5. Lỗi phân tích khác với lỗi được tìm thấy trong chương trình

Một **finding** là vấn đề mà analyzer phát hiện **trong mã đang kiểm tra**. Một **analysis error** là vấn đề **khi công cụ thực hiện kiểm tra**. Phải phân loại khác nhau.

Ví dụ:

| Loại lỗi | Dấu hiệu | Ý nghĩa đối với kết luận |
|---|---|---|
| **Syntax/parse error** | Parser không hiểu file | Không có cây cú pháp/IR hoàn chỉnh cho file |
| **Type/classpath resolution error** | Không tìm được class, method hoặc dependency | Một số rule liên quan có thể không có đủ thông tin |
| **Unsupported bytecode/language version** | Class major version, syntax không hỗ trợ | Một phần artifact không được phân tích |
| **Internal analyzer exception** | Stack trace hoặc rule crash | Kết quả rule/chunk bị gián đoạn hoặc không đáng tin |
| **OOM/resource exhaustion** | Hết bộ nhớ, tiến trình bị hệ điều hành hủy | Không thể xác nhận lần phân tích hoàn tất |
| **Report/export error** | Không ghi được file báo cáo | Không có bằng chứng đầy đủ để quality gate đọc |
| **Policy finding** | Null dereference, dead store, taint ở sink | Đây là kết quả kiểm tra mã, không phải lỗi vận hành công cụ |

### 5.1. Hai nguồn lỗi có thể cùng tồn tại

```text
Analysis errors: 2
Findings: 5
Analyzed successfully: 83 / 90 expected files
```

Số `5 findings` không “bù” cho việc 7 tệp còn lại chưa được phân tích thành công. Một hệ thống tốt lưu **cả danh sách finding lẫn tình trạng hoàn tất**. Một tool có thể cố gắng tiếp tục sau lỗi không nghiêm trọng; nhưng tính hợp lệ của các phần còn lại phải theo hợp đồng của chính tool, không được suy đoán.

### 5.2. Parser hoặc bytecode resolver thiếu thông tin có thể dẫn đến “unknown”

Giả sử có chương trình Java:

```java
static void process(java.util.function.Supplier<String> supplier) {
    String result = supplier.get();
    System.out.println(result.length());
}
```

Để quyết định `result` có thể null hay không, analyzer có thể cần biết **hợp đồng hoặc các implementation thực sự** của `Supplier.get()`. Nếu classpath hoặc call graph thiếu, công cụ có thể:

- Giữ `result` là `MAYBE_NULL` và báo cảnh báo bảo thủ.
- Trả **UNKNOWN** vì không đủ mô hình để kết luận.
- Bỏ qua rule hoặc coi kết quả là không xác định theo chính sách.
- Trong một số triển khai, dùng giả định mặc định có thể làm giảm hoặc tăng số cảnh báo.

Kết quả phụ thuộc công cụ, rule và chính sách phân tích. **Thiếu classpath không tương đương với “result chắc chắn không null”.** Tương tự, “đã phân tích hết class có sẵn” không chứng minh toàn bộ callee runtime đã được mô hình.

## 6. Phát hiện bằng 0 không chứng minh chương trình không có lỗi

Ngay cả khi quá trình chạy **đầy đủ về mặt kỹ thuật**, static analysis có giới hạn:

1. **Rule coverage:** không có rule cho một loại lỗi thì không có finding thuộc loại đó.
2. **Abstract interpretation:** trạng thái trừu tượng có thể quá rộng hoặc thiếu quan hệ giữa các biến.
3. **Interprocedural limits:** call graph, reflection, dependency injection, dynamic proxy hoặc native calls không được mô hình đầy đủ.
4. **Concurrency:** kết quả đơn luồng không tự chứng minh hành vi với data race.
5. **Threat model:** analyzer không biết mọi giả định nghiệp vụ, quyền truy cập hay sink bảo mật.
6. **Suppressions/baseline:** finding có thể bị ẩn, không hiển thị trong số finding mới.

### 6.1. Soundness, completeness và precision là các khái niệm khác nhau

Trong phân tích tĩnh:

- **Soundness** đối với một thuộc tính và một mô hình nói về khả năng không bỏ sót hành vi/lỗi thật theo hướng xấp xỉ đã chọn.
- **Precision** nói về lượng khả năng giả trong kết quả, ảnh hưởng tới false positive.
- **Độ hoàn tất thực thi** (*execution completeness*) nói về việc công cụ có chạy xong những phần được yêu cầu hay không.
- **Độ phủ scope/rules** nói về mã và nhóm lỗi nào thực sự được kiểm tra.

Bốn khái niệm này không thay thế nhau. Một analyzer có thể hoàn tất trên 100% tệp nhưng **không sound cho reflection**; một analyzer sound có thể cho nhiều false positive; và một analyzer có model mạnh nhưng **timeout** sẽ không hoàn tất.

### 6.2. False positive và false negative khi scope thiếu

- **False positive:** báo lỗi có đường đi giả do phân tích bảo thủ, thiếu path sensitivity hoặc heap abstraction quá rộng.
- **False negative:** lỗi thật không được báo; có thể vì thiếu rule, thiếu call edge, giả định unsound, hoặc file chứa lỗi **chưa từng được kiểm tra**.
- **Unknown/incomplete:** chưa có đủ bằng chứng để kết luận; đây không tự là false positive hay false negative của một finding cụ thể.

Nếu source set `billing` bị bỏ qua, lỗi thật trong `billing` không có cơ hội được báo. Đây là **khoảng trống bảo đảm của pipeline**, không phải một bằng chứng rằng mọi phương thức trong `billing` đều an toàn.

## 7. Định nghĩa hợp đồng kết quả rõ ràng cho CI

Một pipeline chất lượng nên **tách ít nhất hai chiều**:

- **Execution/coverage status:** quá trình có hoàn tất và đúng phạm vi không?
- **Policy findings status:** có vấn đề vượt ngưỡng mà nhóm cần xử lý không?

Một mô hình ba trạng thái dễ sử dụng:

| Gate | Điều kiện | Hành động gợi ý |
|---|---|---|
| **PASS** | Phân tích đầy đủ, hợp lệ; không có finding vi phạm chính sách | Cho phép bước tiếp theo |
| **FAIL** | Có finding vi phạm chính sách đã xác minh bằng báo cáo hợp lệ | Chặn hoặc yêu cầu xử lý theo policy |
| **INCOMPLETE** | Timeout, skip ngoài dự kiến, lỗi phân tích, chưa chạy, không có report, provenance không hợp lệ | Không công nhận là PASS; điều tra/chạy lại |

Một báo cáo có **cả finding và incomplete** nên lưu đầy đủ cả hai. Chẳng hạn ưu tiên hiển thị `INCOMPLETE + FINDINGS_PRESENT` hoặc một mô hình status hai chiều, thay vì xóa hết findings vì báo cáo không hoàn chỉnh.

### 7.1. Công thức xác minh phạm vi

Đặt:

- `E`: tập đơn vị phân tích **bắt buộc** theo kế hoạch đã duyệt (file, class, module hoặc rule-target).
- `A`: tập đơn vị thực sự được **phân tích thành công** bởi các rule bắt buộc.
- `X`: tập đơn vị **loại trừ có chủ đích**, được ghi trong chính sách. Nếu một đơn vị thuộc `X`, nó không nên xuất hiện trong `E` của kiểm tra hiện hành.
- `U = E \setminus A`: phần **chưa có kết quả hoàn chỉnh hợp lệ**.

Khi đó điều kiện phạm vi hoàn tất là:

\[
U=\varnothing
\qquad\text{hay tương đương}\qquad
E\subseteq A.
\]

Nếu chỉ theo dõi số lượng, một chỉ số hữu ích:

\[
Coverage_{\mathrm{execution}}=\frac{|E\cap A|}{|E|}\times 100\%.
\]

Chỉ số này cần được định nghĩa rõ **mẫu số**: số tệp, số class, số phương thức hay số tổ hợp `(đơn vị, rule)`. Một file có thể được parse nhưng một rule taint bị timeout: tính theo tệp sẽ che mất thiếu hụt của rule. Với phân tích liên phương thức, đôi khi đơn vị là **analysis task/call graph component** chứ không tương ứng một file đơn giản.

**Không nên gán 100% khi `E` rỗng một cách bất thường.** Nếu chính sách kỳ vọng mã nguồn nhưng discovery trả 0 file, cần xác minh đó là module thực sự không có mã hay một lỗi cấu hình. Có thể thiết lập cận tối thiểu đầu vào cho những module bắt buộc.

### 7.2. Ví dụ tính coverage

Giả sử source set dự kiến có **120** đơn vị bắt buộc:

```text
Analyzed successfully: 108
Timed out:             4
Parse errors:          3
Unexpectedly skipped:  5
--------------------------------
Expected:             120
Findings:               0
```

Khi đó:

\[
Coverage_{\mathrm{execution}}=108/120=90\%.
\]

Lần chạy **INCOMPLETE**, bất kể báo cáo findings có bằng 0. Nếu 5 đơn vị được loại trừ hợp lệ *trước khi xác định E*, chúng phải được đưa vào `X` và giải thích bằng phạm vi chính sách; không được âm thầm biến bỏ sót thành hoàn tất.

### 7.3. Chính sách fail-closed và fail-open

- **Fail-closed:** khi không chứng minh được hoàn tất, **không cho phép** quality gate PASS. Cách này thường phù hợp kiểm tra bắt buộc cho release hoặc nhánh quan trọng.
- **Fail-open:** pipeline có thể tiếp tục **dưới ngoại lệ chính sách**, nhưng phải hiển thị trạng thái **INCOMPLETE/UNVERIFIED**, ghi lý do và người chịu trách nhiệm. Không được đổi nhãn thành clean.
- **Degraded mode:** nếu một analyzer phụ trợ bị lỗi, các bước khác có thể tiếp tục; kết quả của analyzer lỗi vẫn được báo riêng và release policy quyết định có chặn hay không.

Đây là lựa chọn vận hành tùy mức rủi ro. **Giữ nguyên tính trung thực của trạng thái** là yêu cầu xuyên suốt, kể cả khi nhóm chọn cho pipeline tiếp tục.

## 8. Thiết kế báo cáo có thể kiểm toán

Một danh sách finding đơn thuần không đủ. Một report hoặc artifact metadata đáng tin nên chứa:

| Trường thông tin | Ví dụ | Mục đích |
|---|---|---|
| `run_id`, thời điểm, commit | ID job + commit SHA | Không nhầm báo cáo cũ với mã mới |
| Analyzer và phiên bản | Tên, version, rule pack | Biết chính xác engine/rule đã chạy |
| JDK, compiler, dependency | JDK, classpath, artifact hash | Tái hiện phạm vi Java/bytecode |
| Scope đã khai báo | Module, source set, include/exclude | Xác định kỳ vọng kiểm tra |
| Scope thực tế | Manifest tệp/class/task đã xử lý | Đối chiếu phạm vi thực thi |
| Rule enabled/disabled | Tên/ID rule và config | Không suy ra rule chưa bật đã chạy |
| Completion | Success, timeout, error, skipped, canceled | Tách trạng thái quét khỏi findings |
| Findings | Danh sách và severity | Đánh giá vấn đề được phát hiện |
| Suppressions/baseline | Số bị ẩn và lý do | Tránh hiểu `0 new findings` thành `0 total findings` |
| Report provenance | Checksum, timestamp, commit/ruleset match | Tránh dùng nhầm artifact cũ hoặc sai phiên bản |

Một mô hình JSON **minh họa** (không phải schema bắt buộc của công cụ cụ thể):

```json
{
  "runId": "ci-423",
  "commit": "abc123",
  "analyzer": "example-analyzer",
  "scope": {
    "requiredUnits": 120,
    "analyzedUnits": 108,
    "timedOutUnits": 4,
    "parseFailedUnits": 3,
    "unexpectedlySkippedUnits": 5
  },
  "ruleExecutionComplete": false,
  "findings": [],
  "executionStatus": "INCOMPLETE",
  "policyGate": "INCOMPLETE"
}
```

Đầu ra `"findings": []` cùng tồn tại với `"executionStatus": "INCOMPLETE"`. **Đây chính là thông tin cần giữ**, thay vì chuyển mảng rỗng thành tín hiệu “all checks passed”.

### 8.1. Báo cáo cũ và cache

Tái sử dụng cache hoặc artifact build có thể hợp lệ nếu tool xác nhận **đúng cache key** cho mã nguồn, dependency, tool version, ruleset và cấu hình có ảnh hưởng tới kết quả. Nhưng chỉ kiểm tra “file report đã tồn tại” thì không đủ:

```text
report.xml tồn tại
=> chưa chứng minh report.xml được sinh từ commit hiện tại
=> chưa chứng minh analyzer đã chạy với ruleset hiện tại
=> chưa chứng minh tất cả module bắt buộc đã được quét
```

Nếu cache hit đáng tin, có thể dùng trạng thái **valid cached analysis** và lưu provenance. Nếu không xác minh được, phải đánh dấu unknown hoặc chạy phân tích lại theo policy.

## 9. Exit code, lỗi task và sự khác nhau giữa IDE, build, CI

### 9.1. Exit code không đủ nếu thiếu hợp đồng công cụ

Một **exit code bằng 0** thường thể hiện tiến trình thực thi đã kết thúc theo điều kiện thành công **do chính công cụ quy định**. Nó không có định nghĩa phổ quát “mọi rule phân tích mọi file hoàn tất không finding”.

Một số tool sử dụng exit code khác nhau cho:

- Có finding vượt ngưỡng.
- Lỗi cấu hình hoặc lỗi nội bộ.
- Không đủ dữ liệu hoặc không hỗ trợ.
- Kết thúc thành công với finding được xuất thành report.

Vì thế không nên áp dụng một quy tắc chung như `exitCode == 0 ? CLEAN : DIRTY`. Cần đọc tài liệu của **tool và phiên bản đang dùng**, đồng thời kiểm tra report completion và scope.

### 9.2. Gradle và Maven có nhiều task/source set

Trong dự án Java, task kiểm tra thường được gắn vào Gradle/Maven theo plugin. Ví dụ Gradle, khi đã cấu hình plugin tương ứng, có thể có các task như:

```bash
./gradlew --no-daemon check
./gradlew --no-daemon spotbugsMain
```

Đây là **lệnh ví dụ**, không có nghĩa mọi dự án đều có `spotbugsMain` hay `check` đều bao gồm mọi analyzer. Tên task và liên kết vào lifecycle phụ thuộc plugin, build script, multi-module structure và source set.

Các câu hỏi quan trọng:

1. Analyzer có thực sự được cấu hình và task có nằm trong lifecycle hiện tại không?
2. Task bị `SKIPPED`, `UP-TO-DATE`, `FROM-CACHE`, disabled hoặc chạy thực không?
3. `main`, `test`, integration test, generated sources và các subproject có nằm trong scope không?
4. Nếu `compileJava` hoặc task tiền đề thất bại, analyzer bytecode đã chạy được chưa?
5. Có task nào được cấu hình “ignore failures” nhưng thực tế gặp lỗi phân tích không?
6. Báo cáo thuộc **commit và classpath nào**?

Đối với Maven, tương tự phải xác minh goal/plugin execution thực sự được bind vào phase được gọi; không thể suy luận chỉ vì plugin có trong cấu hình dự án.

### 9.3. IDE khác pipeline chính thức

IDE có thể hiển thị **0 warning** vì:

- Chỉ phân tích file đang mở hoặc code trong editor.
- Indexing/đồng bộ project chưa hoàn tất.
- Một số rule hoặc inspection bị tắt theo profile.
- Analyzer chưa giải quyết dependency hoặc chưa phân tích liên phương thức.
- Editor sử dụng code mới chưa build, trong khi CI phân tích artifact commit khác.

Ngược lại, CI có thể quét bytecode toàn module và áp dụng ruleset khác. Khi hai nơi báo khác nhau, hãy so sánh **đầu vào, cấu hình, độ hoàn tất và version**, thay vì coi một phía đúng mặc định.

## 10. Một quality gate không nuốt lỗi

Sơ đồ xử lý khuyến nghị:

```text
            [Bắt đầu phân tích]
                     |
                     v
           [Có analyzer run?] -- không --> NOT_RUN / INCOMPLETE
                     |
                    có
                     v
     [Report mới và hợp lệ?] -- không --> INCOMPLETE
                     |
                    có
                     v
     [Tất cả đơn vị/rule bắt buộc
        được xử lý xong?] ----- không --> INCOMPLETE (+ findings nếu có)
                     |
                    có
                     v
     [Finding vượt ngưỡng policy?]
                  /         \
                 có         không
                  |           |
                 FAIL        PASS
```

### 10.1. Pseudocode đánh giá trạng thái

Đây là **giả mã** để thiết kế gate, không phải API có sẵn của một công cụ:

```text
function evaluate(run, policy):
    if run.wasNotStarted:
        return INCOMPLETE("Analyzer was not run")

    if not run.reportExists or not run.reportMatchesCurrentCommit:
        return INCOMPLETE("Missing or stale report")

    if run.executionHasTimeoutOrError:
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    required = policy.expectedAnalysisUnits
    successful = run.successfullyAnalyzedUnits
    if not successful.covers(required):
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    if not run.requiredRulesCompleted:
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    if run.findings.exceedPolicyThreshold:
        return FAIL(run.findings)

    return PASS("Analysis complete within declared scope")
```

Nếu cần dừng build khi có lỗi vận hành, **exit code của quality gate** có thể chọn nonzero cho cả FAIL và INCOMPLETE, nhưng báo cáo vẫn nên phân biệt rõ nguyên nhân. Không nên chỉ lưu một boolean `success` vì nó xóa mất câu trả lời “mã có finding” hay “công cụ chưa chạy đủ”.

### 10.2. Nguy cơ phổ biến khi xử lý lỗi trong script

Một script CI **không nên** làm kiểu:

```text
try:
    run_analyzer()
catch any_error:
    write_empty_report()
    continue_as_success()
```

Thao tác ấy biến **lỗi vận hành thành bằng chứng giả rằng không có finding**.

Nếu cần xử lý lỗi để job tiếp tục thu thập log, nên làm:

```text
try:
    run_analyzer()
catch error:
    record_execution_error(error)

validate_report_and_scope()

if any_execution_error or missing_required_analysis:
    gate = INCOMPLETE
else:
    gate = evaluate_findings()
```

Một số CI có cơ chế cho phép bước thất bại nhưng job vẫn tiếp tục; điều này có thể phù hợp để upload log, song **không được thay đổi nhãn trạng thái** của analyzer từ failed/incomplete sang clean. Quyền cho phép deploy cần được quyết định rõ bởi policy cao hơn.

## 11. Baseline, suppressions và “0 lỗi mới”

Không phải mọi cảnh báo xuất hiện trong mã đều được hiển thị trên dashboard cuối cùng. Nhiều quy trình áp dụng:

- **Baseline:** danh sách finding đã biết, chỉ báo **finding mới** sau commit.
- **Suppression:** tắt một finding/rule ở đoạn code hoặc đường dẫn cụ thể.
- **Severity filter:** chỉ hiển thị bug/security từ mức nghiêm trọng nhất định.
- **Policy threshold:** cho phép một số lượng finding nhất định dưới ngưỡng.

Ví dụ:

```text
Raw findings detected:    32
Accepted baseline:        20
Suppressed:                7
New reportable findings:   5
```

Nếu dashboard hiển thị `5 new`, người đọc không nên hiểu rằng chương trình chỉ có 5 vấn đề tổng cộng. Tương tự:

```text
Raw findings detected:    27
Accepted baseline:        20
Suppressed:                7
New reportable findings:   0
```

Câu “**không có finding mới**” khác với “**không có finding**”. Baseline và suppression có thể là chính sách hợp lệ, nhưng cần có **nguồn gốc, chủ sở hữu và điều kiện xem xét lại**. Đặc biệt, cấu hình suppress toàn bộ thư mục rủi ro hoặc tắt rule bảo mật trọng yếu có thể tạo bề mặt kiểm tra trống mà người dùng nhầm là sạch.

**Không được sử dụng baseline để che timeout, skipped files hay internal errors.** Baseline xử lý **findings đã được phát hiện**, không biến **phần chưa phân tích** thành đã phân tích.

## 12. Kiểm thử chính quality gate bằng tình huống lỗi giả lập

Một cách hiệu quả để tin vào pipeline là **chủ động tạo các tình huống không hoàn tất có kiểm soát** trong môi trường thử nghiệm của CI.

| Tình huống thử | Kỳ vọng hệ thống | Bằng chứng cần kiểm tra |
|---|---|---|
| Analyzer chạy đầy đủ và không finding | PASS trong phạm vi đúng | Manifest đủ, report mới, rule hoàn tất |
| Tạo lỗi rõ ràng mà rule đã cam kết phát hiện | FAIL hoặc finding đúng theo policy | Finding gắn đúng file/rule |
| Gây timeout có kiểm soát | INCOMPLETE, không PASS | Log timeout và đơn vị chưa hoàn tất |
| Cấu hình thiếu module bắt buộc | INCOMPLETE | Chênh lệch expected vs actual |
| Báo cáo bị xóa/không đọc được | INCOMPLETE | Kiểm tra report existence/schema thất bại |
| Task analyzer bị disable/skip ngoài kế hoạch | NOT_RUN/INCOMPLETE | Task status, thiếu dấu hiệu thực thi hợp lệ |
| Kết quả được lấy từ commit cũ | INCOMPLETE hoặc chạy lại | Commit/hash/provenance không khớp |
| Một finding bị suppress/baseline | Không hiển thị như finding mới theo policy | Có metadata suppression/baseline và tổng raw |

Các thử nghiệm phải được làm trong **nhánh hoặc môi trường kiểm thử phù hợp**, không cố ý đưa code có lỗi hoặc tắt kiểm tra trên nhánh phát hành. Mục tiêu là kiểm chứng **gate nhận ra sự thiếu hụt**, không phải chỉ xác nhận analyzer tìm thấy vài lỗi cú pháp.

### 12.1. Test “phân tích rỗng”

Nếu pipeline cho phép đầu vào bằng 0, hãy thử tình huống source set bị chọn sai và analyzer không thấy tệp nào:

```text
Expected required source files: 240
Discovered by analyzer:           0
Findings:                         0
```

Kết quả đúng là **INCOMPLETE**. Nếu dashboard hiển thị một dấu xanh “0 vấn đề”, quality gate cần sửa vì không kiểm tra **điều kiện có công việc hợp lệ**.

### 12.2. Test “một rule timeout, các rule khác xong”

Giả sử một phương thức được kiểm tra bằng 5 rule: 4 rule hoàn tất, rule thứ 5 là taint analysis bị timeout. Dù cả bốn rule đầu không finding, không thể đánh dấu phương thức **đã hoàn tất cả 5 rule**.

Một manifest theo đơn vị `(method, rule)` sẽ rõ ràng hơn manifest chỉ ghi `ANALYZED` ở cấp file. Mức chi tiết theo rule là lựa chọn kỹ thuật; nếu tool không xuất được, phải thể hiện **giới hạn đo độ hoàn tất** thay vì tự tạo ra mức chính xác không có trong dữ liệu.

## 13. Tình huống thực hành tổng hợp

Một dự án Java có ba module:

```text
platform/
  account/   -> 70 tệp Java bắt buộc
  billing/   -> 40 tệp Java bắt buộc
  gateway/   -> 30 tệp Java bắt buộc
```

Nhóm yêu cầu kiểm tra nullness và một rule về dữ liệu chưa tin cậy cho cả ba module. Trong lần chạy CI:

- `account`: 70 tệp phân tích thành công, không finding.
- `billing`: 36 tệp thành công, 4 tệp timeout ở rule taint.
- `gateway`: 30 tệp bị bỏ qua vì task kiểm tra của module không được đưa vào workflow.
- Dashboard: **“0 new findings — success”**.

Kết luận hợp lý:

1. **Không thể gọi toàn bộ dự án clean.**
2. `account` có thể được gọi **đã phân tích sạch** trong scope/rule nêu trên.
3. `billing` có ít nhất **4 đơn vị thiếu kết quả taint hoàn chỉnh**.
4. `gateway` chưa được kiểm tra trong lần chạy CI đó.
5. Tổng đơn vị được phân tích hoàn chỉnh theo cả hai rule là **106/140**, nếu 36 tệp `billing` còn lại đã qua cả hai rule và `account` cũng vậy.
6. Coverage tương ứng là **75,7%** khi làm tròn một chữ số thập phân; con số chỉ có nghĩa theo cách định nghĩa **tệp hoàn thành tất cả rule bắt buộc**.

Những hành động cần thiết gồm: sửa workflow để chạy kiểm tra `gateway`, điều tra timeout `billing`, đối chiếu manifest, kiểm tra báo cáo mới/đúng commit, và cập nhật gate không cho kết quả INCOMPLETE biến thành PASS.

## 14. Bài tập tự kiểm tra

### Bài 1 — 0 finding có phải clean không?

Một lần quét xử lý 48 trong 50 tệp bắt buộc; hai tệp bị timeout. Report có `0 finding` và exit code 0. Có thể kết luận toàn bộ 50 tệp sạch không? Viết đúng một câu kết luận thay thế.

### Bài 2 — Phân loại trạng thái

Hãy phân loại `PASS`, `FAIL` hoặc `INCOMPLETE` cho từng trường hợp:

1. Mọi file/rule bắt buộc hoàn tất và có 0 finding vi phạm policy.
2. Mọi file/rule hoàn tất và có 3 finding bảo mật vượt ngưỡng.
3. Analyzer bị tắt nhưng job tạo sẵn một file JSON `[]`.
4. Một module bị bỏ qua vì tên task bị gõ nhầm.
5. Analyzer chạy đủ và chỉ có finding cũ đã được chấp nhận qua baseline, không có finding mới; chính sách gate công khai chỉ chặn finding mới.

### Bài 3 — Tính coverage

Một lần chạy kỳ vọng 80 đơn vị bắt buộc, 64 đơn vị hoàn tất, 6 đơn vị timeout, 5 lỗi parser và 5 skip ngoài chủ đích. Tính coverage thực thi và trạng thái gate phù hợp nếu không có finding nào được báo cáo.

### Bài 4 — Phân biệt lỗi tool và finding

Một công cụ quét bytecode Java cho ra thông báo `unsupported class version` khi phân tích 10 class, đồng thời báo 2 lỗi nullness ở những class đã xử lý. Có thể chỉ dùng 2 finding để quyết định không còn vấn đề ở 10 class bị bỏ qua không? Cần ghi những thông tin nào?

### Bài 5 — Scope và generated code

Nhóm dự án đã phê duyệt việc loại trừ `generated/**` vì code sinh tự động, nhưng người phụ trách CI vô ý loại luôn `security/**`. Hai loại exclusion có giống nhau không? Làm sao phát hiện tình huống thứ hai?

### Bài 6 — Exit code

Vì sao `exitCode == 0` không đủ chứng minh analyzer đã hoàn tất mọi rule? Nêu hai nguồn bằng chứng khác cần kiểm tra.

### Bài 7 — Báo cáo cũ

Một CI job mới không chạy analyzer nhưng đọc được file `report.xml` từ cache của commit tuần trước và hiển thị “0 issue”. Cần kiểm tra tối thiểu những trường provenance nào và nên gắn trạng thái gì khi không xác minh được?

### Bài 8 — Baseline và suppression

Báo cáo có 23 finding thực tế, 18 finding thuộc baseline, 5 finding được suppress. Dashboard hiển thị “0 new”. Câu đó có đúng không? Nó có chứng minh mã không có cảnh báo tiềm ẩn không?

### Bài 9 — Kiểm tra gate khi timeout

Bạn chuẩn bị kiểm thử pipeline bằng cách mô phỏng một rule timeout. Nêu tín hiệu nào trong log/report phải làm gate chuyển sang INCOMPLETE và một điều không nên làm để “giữ job xanh”.

### Gợi ý đáp án

- **Bài 1:** Không. “Không có finding được báo cáo trên 48 tệp đã phân tích thành công; 2 tệp timeout nên kết quả toàn phạm vi chưa hoàn chỉnh.”
- **Bài 2:** (1) PASS; (2) FAIL; (3) INCOMPLETE/NOT_RUN; (4) INCOMPLETE; (5) có thể PASS **theo chính sách không có finding mới đã nêu**, nếu baseline hợp lệ, scope và rule thực sự hoàn tất; không đồng nghĩa toàn dự án không có finding lịch sử.
- **Bài 3:** `64/80 = 80%`; kết quả INCOMPLETE dù không finding vì 16 đơn vị chưa được xử lý thành công.
- **Bài 4:** Không. Cần ghi class bị lỗi, phiên bản bytecode/JDK/analyzer, rule chưa chạy, findings đã có và trạng thái hoàn tất cho từng class/đơn vị.
- **Bài 5:** Không. `generated/**` là exclusion theo chính sách; `security/**` bị loại vô ý khiến scope bắt buộc thiếu. So sánh manifest mong đợi với manifest công cụ và cấu hình exclusion hiệu lực.
- **Bài 6:** Exit code có thể thể hiện quy ước khác nhau tùy tool. Cần xác minh manifest/coverage, log timeout/errors, report completion/provenance và rule status.
- **Bài 7:** Kiểm tra commit SHA, thời điểm, tool/ruleset version, source/classpath hoặc artifact hash, scope. Không đủ bằng chứng thì INCOMPLETE/UNKNOWN, không CLEAN.
- **Bài 8:** “0 new” có thể đúng theo baseline/suppression, nhưng vẫn có 23 finding raw hoặc đã bị ẩn theo chính sách. Không chứng minh mã sạch hoặc analyzer đã quét đủ.
- **Bài 9:** Timeout count, error/status của rule, đơn vị chưa có kết quả và completion flag phải khiến gate INCOMPLETE; không được bắt exception rồi ghi báo cáo rỗng hoặc đổi nonzero exit thành trạng thái clean.

## 15. Checklist khi vận hành phân tích tĩnh Java

Trước khi công nhận lần quét là **PASS**, hãy đối chiếu:

- [ ] Có bằng chứng analyzer thực sự chạy hoặc cache được xác minh cho **commit hiện tại**.
- [ ] Có khai báo **scope bắt buộc**: module, source set, file/class và rule.
- [ ] Manifest **đơn vị thực tế** khớp với những đơn vị bắt buộc sau các loại trừ đã được chấp thuận.
- [ ] Không còn timeout, skipped ngoài kế hoạch, unsupported input hoặc parse/resolution/internal error làm ảnh hưởng rule bắt buộc.
- [ ] Report tồn tại, đọc được, không stale và liên kết đúng analyzer, version, rule set, artifact/commit.
- [ ] Findings, baseline và suppression được tách khỏi **trạng thái hoàn tất**.
- [ ] Quality gate phân biệt **PASS**, **FAIL**, **INCOMPLETE** và giữ được findings dù một phần phân tích thất bại.
- [ ] Quyết định cho phép tiếp tục khi INCOMPLETE, nếu có, là **ngoại lệ chính sách được ghi nhận**, không được hiển thị dưới nhãn clean.
- [ ] Đã kiểm thử tình huống timeout, task skip, report rỗng và cache/report cũ trong môi trường phù hợp.

**Ghi nhớ:** Trong phân tích tĩnh, **0 finding không có nghĩa 0 rủi ro**. Timeout, bỏ qua tệp hoặc lỗi phân tích trước hết làm giảm **độ hoàn tất và độ bao phủ của quá trình kiểm tra**; chúng **không phải bằng chứng** mã nguồn hay bytecode đã an toàn. Muốn tin vào một dấu xanh trong IDE, build hoặc CI, cần biết **cái gì được quét, rule nào thực sự chạy, có phần nào thất bại và báo cáo thuộc phiên bản nào**. Chỉ khi phạm vi và việc thực thi đã được xác minh, ta mới được dùng “không có finding” như kết quả sạch **trong giới hạn đã công bố**.
