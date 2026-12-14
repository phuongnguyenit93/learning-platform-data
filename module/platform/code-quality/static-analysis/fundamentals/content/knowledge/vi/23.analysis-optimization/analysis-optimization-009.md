# Đo hiệu năng bộ phân tích mà vẫn xác minh độ đầy đủ của lần chạy

## Mục tiêu học tập

Một hệ thống phân tích tĩnh Java có thể chạy từ 12 phút xuống còn 3 phút sau khi tăng cache hit, giảm phạm vi quét, giới hạn đường đi hoặc tắt một số detector. Tuy nhiên, **“nhanh hơn” không đồng nghĩa “tốt hơn”**: lần quét nhanh có thể không xử lý class chứa lỗi, dừng sớm vì timeout, bỏ qua một rule bảo mật hoặc không hiển thị finding đã được tạo.

Trong chương **Tối ưu phân tích** của module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, bài học này tập trung vào cách **đo thời gian, CPU, bộ nhớ và throughput**, đồng thời giữ bằng chứng về **phạm vi class/method, rule, trạng thái hoàn tất, cache, kết quả và giới hạn ngữ nghĩa**. Nội dung liên hệ luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, symbolic execution, bug pattern Java, false positive/false negative và cách tích hợp bộ phân tích vào IDE, build, CI.

Sau bài học, bạn có thể:

1. Thiết kế một benchmark so sánh các lượt phân tích có cùng đầu vào và chính sách.
2. Đo **wall-clock time, CPU time, peak memory, throughput**, chi phí compile/analysis/report và độ biến thiên giữa nhiều lần chạy.
3. Phân biệt **task hoàn tất**, **scope được bao phủ**, **rule được thực thi** và **mức đầy đủ của mô hình/thuật toán**.
4. Kiểm tra tác động của cache, parallelism, giới hạn độ sâu, số trạng thái, timeout và skip đến kết quả.
5. So sánh incremental với full analysis dựa trên tập finding, không chỉ tổng số cảnh báo.
6. Dùng positive control và negative control để phát hiện cấu hình làm mất khả năng tìm lỗi.
7. Thiết lập quality gate có trạng thái **completed / incomplete / unknown** thay vì coi báo cáo rỗng là an toàn.

## 1. Nguyên tắc: tối ưu phải giữ hợp đồng phân tích

Hãy xem một lượt phân tích là một phép tính phụ thuộc nhiều đầu vào:

```text
Result =
    Analyze(
        code + bytecode artifacts,
        classpath + dependency versions,
        entry points + target scope,
        enabled rules + models + suppressions,
        algorithm + analysis budgets,
        analyzer version + runtime environment
    )
```

Nếu hai lượt chạy khác bất kỳ thành phần nào trong danh sách, việc một lượt chạy nhanh hơn **chưa chứng minh** thuật toán của nó hiệu quả hơn. Có thể nó chỉ làm **ít công việc hơn** hoặc cho phép **ít đường lỗi hơn**.

Ba câu hỏi phải đi cùng nhau:

| Trục đánh giá | Câu hỏi chính | Ví dụ bằng chứng |
| --- | --- | --- |
| **Hiệu năng** | Chạy mất bao lâu và tiêu thụ bao nhiêu tài nguyên? | Thời gian, CPU, peak heap/RSS, GC, throughput |
| **Độ đầy đủ của lượt chạy** | Các target/rule dự kiến có được xử lý theo phạm vi đã định, không bị dừng hoặc lược bỏ ngoài chính sách? | Manifest scope, task status, timeout/skip/unknown, cache provenance |
| **Chất lượng kết luận** | Các finding và kết luận có nhất quán với baseline, mô hình và khả năng detector không? | Raw findings, positive controls, đối chiếu full/incremental, trace |

**Bài học không dùng “độ đầy đủ” theo nghĩa mọi lỗi Java đều có thể được chứng minh.** Phân tích tĩnh thực tế có giới hạn mô hình, budget và các bug pattern được hỗ trợ. Độ đầy đủ ở đây trước hết là **độ đầy đủ vận hành của lần quét đối với phạm vi, rule và ngân sách đã công bố**.

### 1.1. Ba phát biểu không thể thay thế nhau

```text
Build SUCCESS
  ≠ Task analyzer đã thực sự chạy trên mọi target được yêu cầu.

Analyzer task COMPLETED
  ≠ Mọi đường đi trong từng method đã được duyệt chính xác.

Report: 0 findings
  ≠ Toàn bộ chương trình không có lỗi.
```

Nếu tool trả “0 warnings” sau khi bỏ qua một module, câu “quét nhanh hơn 70%” là mô tả thời gian có thể đúng, nhưng **không phải tối ưu tương đương về nhiệm vụ**.

## 2. Mô hình sáu chặng để kiểm tra độ đầy đủ

Một lượt phân tích Java thường có những chặng khái niệm:

```mermaid
flowchart TD
    A["Source revision / artifact digest"] --> B["Build: classes / generated code"]
    B --> C["Chọn target classes / methods"]
    C --> D["Nạp models / dependencies / rules"]
    D --> E["Phân tích: CFG, dataflow, summaries, detectors"]
    E --> F["Raw findings + completion status"]
    F --> G["Suppression, baseline, severity, UI filters"]
    G --> H["Báo cáo / quality gate"]
    X["Timeout / resource budget / unsupported input"] -.-> E
    K["Incremental cache"] -.-> E
```

Đối với tool chạy trên source/AST, chặng build/classes có thể không phải input trực tiếp. Đối với SpotBugs và những analyzer bytecode, **class file là đầu vào chính**; source tree có thể chỉ dùng để truy vết vị trí.

Mỗi chặng có một loại “không đầy đủ” khác nhau:

1. **Input thiếu:** sai revision, module chưa checkout, generated source chưa tạo hoặc bytecode cũ.
2. **Scope thiếu:** không chọn file/class/method mà chính sách yêu cầu quét.
3. **Rule/model thiếu:** detector bị tắt, sai profile hoặc classpath không đủ để resolve API.
4. **Phân tích chưa xong:** timeout, OOM, worklist chưa hội tụ, solver trả unknown, detector lỗi hoặc một số method bị bỏ qua.
5. **Kết quả bị lọc:** finding có thể được tạo nhưng bị suppress, baseline hoặc policy ẩn.
6. **Báo cáo lỗi thời:** artifact HTML/XML không thuộc revision, tool version hoặc lượt chạy hiện tại.

**Kiểm tra ở chặng cuối không thể thay thế bằng chứng ở chặng trước.** Một báo cáo rỗng không cho biết vì sao rỗng.

## 3. Định nghĩa mức độ hoàn tất đúng ngữ nghĩa

Để tránh hiểu lẫn, hãy đặt tên ba mức:

### 3.1. Run completion — tiến trình có kết thúc theo hợp đồng?

Một task có thể có trạng thái:

- **Executed and completed:** công cụ chạy tới điều kiện kết thúc bình thường.
- **Up-to-date / cached:** build system sử dụng kết quả có sẵn mà nó coi là tương đương; không có nghĩa analyzer vừa chạy lại.
- **Skipped:** không thực thi task, có thể do điều kiện build hoặc không có inputs.
- **Failed:** lỗi hạ tầng, dữ liệu, cấu hình, detector hoặc resource.
- **Partial/incomplete:** có thể đã xuất một phần findings nhưng còn trạng thái chưa xử lý.

Tên trạng thái chính xác phụ thuộc công cụ. **Exit code 0 không phải chuẩn chứng minh mọi target/rule đã hoàn tất**, nhất là khi pipeline cấu hình bỏ qua failures hoặc chấp nhận partial results.

### 3.2. Target coverage — có xử lý đúng tập mục tiêu?

Đặt:

```text
T_required  = tập target được chính sách yêu cầu
T_selected  = tập target task chọn
T_processed = tập target có bằng chứng đã được phân tích

Phạm vi đầy đủ đòi:
    T_required ⊆ T_selected
và:
    với mỗi t ∈ T_required,
    có bằng chứng t được xử lý hoặc một kết quả cache hợp lệ.
```

Nếu tool cung cấp bộ đếm đáng tin cậy và mọi target có cùng đơn vị đo, có thể tính:

```text
Processed-target ratio =
    processed required targets / total required targets
```

Ví dụ `900/1200 = 75%`, **không** được gọi là 100% chỉ vì 900 target được chọn để chạy hôm nay. Nếu 300 target còn lại được tái dùng từ cache, phải **chứng minh tính hợp lệ của cache** rồi hạch toán riêng.

**Không được tưởng tượng bộ đếm “method đã quét” nếu analyzer không xuất số liệu đó.** Khi thiếu telemetry trực tiếp, ghi rõ bằng chứng gián tiếp và phạm vi còn chưa xác minh.

### 3.3. Rule/semantic coverage — detector có thật sự áp dụng?

Ngay cả khi mọi class được nạp:

- Rule có thể bị tắt bởi profile hoặc filter.
- Rule chỉ áp dụng cho một số instruction/API.
- Rule cần interprocedural summary mà tool không có.
- Detector có thể tự dừng khi hết budget.
- Một method có thể có vô số đường khả thi nếu tính vòng lặp/đệ quy; “đã mở method” không chứng minh “đã duyệt mọi đường”.

Do đó cần phân biệt:

| Cấp độ | Điều được kiểm tra | Điều chưa được chứng minh |
| --- | --- | --- |
| Rule configured | Rule ID xuất hiện trong cấu hình có hiệu lực | Rule đã chạy trên mọi target có liên quan |
| Rule attempted | Có bằng chứng detector được gọi/xét target | Detector đã xử lý hết mọi đường |
| Rule completed | Detector hoàn tất theo cơ chế và budget đã xác nhận | Detector là hoàn chỉnh đối với mọi lỗi cùng loại |
| No finding | Không tạo finding được báo cáo trong run | Không có lỗi runtime nào |

Các analyzer khác nhau cung cấp telemetry ở những cấp khác nhau. **Không áp một thuật ngữ vận hành của công cụ A cho công cụ B mà không kiểm chứng.**

## 4. Bộ chỉ số hiệu năng cần đo

Một benchmark tốt bắt đầu bằng mục đích: giảm **thời gian phản hồi** của PR, giảm **chi phí máy**, giảm **peak memory** hoặc tăng **tập mã được quét trong ngân sách**? Những mục tiêu này không đồng nghĩa.

| Chỉ số | Cách hiểu | Sai lầm thường gặp |
| --- | --- | --- |
| **Wall-clock time** | Thời gian thực tế từ lúc bắt đầu đến khi kết thúc công đoạn | Gộp checkout/download/compile vào thời gian analyzer mà không nêu rõ |
| **CPU time** | Tổng thời gian CPU các luồng/tiến trình dùng | So sánh trực tiếp với wall-clock như cùng một loại đơn vị công việc |
| **CPU utilization** | Mức khai thác CPU theo thời gian | CPU thấp có thể do I/O wait, lock contention, chờ dependency |
| **Peak heap** | Đỉnh bộ nhớ heap JVM được ghi nhận | Nhầm heap với tổng bộ nhớ resident của process |
| **Peak RSS / resident memory** | Bộ nhớ vật lý process giữ, nếu hệ thống đo được | Dùng heap max như giá trị RSS |
| **GC time / collections** | Chi phí thu gom rác | Chỉ nhìn tổng GC mà không kiểm tra workload |
| **Throughput** | Target/method hoặc đơn vị phân tích hoàn tất trên giây | Đơn vị “target” của hai cấu hình khác nhau |
| **Cache hit/miss** | Số kết quả được dùng lại so với tính mới | Hit rate cao nhưng cache key thiếu dependency |
| **Solver calls / states** | Hoạt động suy luận ký hiệu/abstract-state nếu tool hỗ trợ | Xem số state ít hơn là chắc chắn tốt hơn |
| **Timeout, fallback, skip** | Những phần không được xử lý như kỳ vọng | Coi chúng như bằng chứng tối ưu thành công |
| **Raw finding set** | Kết quả trước các bước lọc có thể truy xuất | So sánh mỗi số lượng warning sau baseline |

### 4.1. Wall time và CPU time khác gì?

Giả sử một lượt chạy tốn **120 giây wall time** trên máy nhiều lõi, và tổng CPU time của các worker là **430 giây**. Không có mâu thuẫn: các luồng có thể thực hiện công việc song song.

Ngược lại, wall time 120 giây nhưng CPU time chỉ 45 giây có thể cho thấy tool chờ I/O, chờ một tiến trình khác hoặc bị giới hạn tài nguyên. Nhưng **không được suy duy nhất một nguyên nhân từ hai số**; cần thêm I/O, scheduler, GC và contention metrics.

### 4.2. Đo theo pha để biết tối ưu đã tác động ở đâu

```text
Total CI duration
    = checkout/cache retrieval
    + dependency resolution
    + compilation
    + analyzer initialization
    + core analysis
    + report generation
    + artifact upload / quality gate
```

Đây là một **phép phân rã khái niệm**. Trong CI thực tế các công đoạn có thể chạy chồng lấp, nên **không luôn cộng số đo pha độc lập để ra đúng tổng wall time**.

Ví dụ thay XML report bằng HTML nhẹ hơn có thể giảm bước xuất báo cáo, nhưng **không chứng minh thời gian core analysis đã giảm**. Tương tự, caching compilation có thể rút ngắn pipeline mà không thay hiệu suất detector.

### 4.3. Throughput phải có mẫu số ổn định

Nếu ghi `methods/second`:

```text
throughput = số method đã xử lý / thời gian core analysis
```

Hai lượt chỉ so sánh được nếu định nghĩa “method đã xử lý” tương đồng. Một analyzer chỉ tạo CFG method và một analyzer làm symbolic exploration sâu không thực hiện lượng công việc như nhau cho mỗi method.

Đặc biệt, **“số tệp mỗi giây”** là chỉ số rất thô nếu một tệp chứa 2 method và tệp khác chứa 1.000 method hoặc một method có nhiều nhánh.

## 5. Tạo benchmark có thể lặp lại

Một phép đo đáng tin cậy cần **cùng công việc**, không chỉ cùng lệnh.

### 5.1. Cố định bộ đầu vào

Tối thiểu lưu:

```text
Repository commit / source digest:
Compiled artifacts or JAR digests:
Module, source set, target class list:
Dependency lockfile / classpath hashes:
JDK vendor, major version and JVM options:
Analyzer, detector/plugin versions:
Rules, confidence/effort level, include/exclude, suppressions:
Entry points and interprocedural models:
Limits: timeout / depth / states / memory:
OS, CPU cores, memory quota and container limits:
Cache mode: cold / warm / restored:
Report options:
```

Nếu đổi mức effort hoặc path budget giữa hai lượt, gọi đó là **thử nghiệm đánh đổi độ sâu phân tích** chứ không phải benchmark tốc độ thuần túy.

### 5.2. Phân biệt cold run và warm run

| Kiểu chạy | Cách hiểu | Mục đích |
| --- | --- | --- |
| **Cold** | Không tái dùng những cache phân tích cần đo; artifact có thể được chuẩn bị riêng | Chi phí phân tích ban đầu hoặc sau invalidation lớn |
| **Warm** | Cho phép cache hợp lệ từ lượt trước | Tốc độ phản hồi khi thay đổi nhỏ |
| **Restored cache** | Kết quả được tải từ cache của CI hoặc máy khác | Đo hiệu quả lưu trữ/phân phối cache |
| **Partial invalidation** | Một phần graph hoặc class thay đổi | Kiểm tra dependency tracking và tác động tới callers |

Không so cold baseline với warm optimized rồi kết luận chỉ **thuật toán** mới nhanh hơn. Có thể báo hai kết quả, nhưng ghi rõ sự khác nhau về chế độ.

### 5.3. Lặp lại và báo phân phối

Một lần đo có thể bị ảnh hưởng bởi:

- JIT warm-up, class loading và initialization.
- Build daemon/Gradle daemon đã chạy sẵn hay mới khởi tạo.
- GC và trạng thái heap.
- File-system cache, disk/network I/O.
- Tải của máy dùng chung trong CI.
- CPU throttling và hạn mức container.
- Khác biệt scheduler và số luồng.

Nên chạy **nhiều lần trên cùng điều kiện**, báo **median**, có thể kèm **p95** hoặc khoảng biến thiên, và ghi rõ số lần chạy. Không xem median của 3 lượt là bằng chứng thống kê mạnh tương đương một thí nghiệm có nhiều mẫu; chọn số lần theo mục tiêu và chi phí.

Ví dụ một bản ghi minh họa:

```text
Scenario: full scan, cold cache, same commit/config
Runs: 10
Median wall time: 11m 50s
p95 wall time: 12m 35s
Peak RSS median: 2.1 GiB
Output status: 10 completed / 0 partial
```

**Các số trên là dữ liệu giả định để minh họa định dạng**, không phải phép đo được thực hiện trong bài này.

## 6. Tình huống Java: một rule cần đủ đường đi mới thấy lỗi

Xem class giả định nằm trong source set được quét:

```java
package example.analysis;

public final class BudgetProbe {
    private BudgetProbe() {}

    public static int divide(int requested, boolean fast) {
        if (requested < 0) {
            return -1;
        }

        int divisor = fast ? requested : 1;
        return 100 / divisor;
    }

    public static int safeDivide(int requested, boolean fast) {
        if (requested < 0) {
            return -1;
        }

        int divisor = fast ? requested : 1;
        if (divisor == 0) {
            throw new IllegalArgumentException("divisor must be nonzero");
        }
        return 100 / divisor;
    }
}
```

Trong `divide`, có đường chia cho 0:

```text
requested = 0
requested < 0       → false
fast                → true
divisor = requested → 0
100 / divisor       → ArithmeticException
```

Điều kiện đường lỗi:

```text
PC_error = (requested >= 0) ∧ fast ∧ (requested == 0)

Nghiệm:
    requested = 0
    fast = true
```

Trong `safeDivide`, đường còn tới phép chia luôn có `divisor != 0` vì guard ném ngoại lệ nếu bằng 0. Phương thức này vẫn có thể ném `IllegalArgumentException` với input trên, nhưng không có **phép chia cho 0** tại sink được xét.

### 6.1. Bài học về thời gian và completeness

Giả sử analyzer có một rule kiểm tra chia cho 0 và một chế độ phân tích giới hạn số trạng thái. Nếu ngân sách nhỏ khiến tool **không tới được sink hoặc không giữ được điều kiện nhánh**, kết quả có thể:

- **Unknown/incomplete** nếu công cụ biểu diễn giới hạn đó.
- **Cảnh báo bảo thủ** nếu trạng thái trừu tượng rộng vẫn chứa mẫu số 0.
- **Bỏ sót cảnh báo** nếu rule/engine bỏ qua đường hoặc dùng giả định không đủ sound.
- **Không thay đổi** nếu detector sử dụng phân tích khác không bị budget đó chi phối.

Không gán một trong bốn hành vi trên cho SpotBugs hoặc sản phẩm cụ thể nếu chưa xác minh. **Thông số budget chỉ có ý nghĩa khi biết rule nào dùng nó và kết quả khi vượt ngưỡng được biểu diễn ra sao.**

### 6.2. Sơ đồ luồng điều khiển

```mermaid
flowchart TD
    E["Entry requested, fast"] --> G{"requested < 0?"}
    G -- "true" --> R["return -1"]
    G -- "false" --> F{"fast?"}
    F -- "true" --> T["divisor=requested"]
    F -- "false" --> N["divisor=1"]
    T --> D["100 / divisor"]
    N --> D
    D --> V{"divisor == 0? (điều kiện suy luận)"}
    V -- "yes" --> X["ArithmeticException"]
    V -- "no" --> O["Normal return"]
```

Ở đây không có vòng lặp, nhưng cùng nguyên tắc áp dụng cho phân tích có rất nhiều nhánh/đường. Nếu có `n` điều kiện boolean độc lập, số tổ hợp nhánh **có thể lên tới `2^n`** trong mô hình duyệt mọi tổ hợp. Trên thực tế một số đường bất khả thi hoặc được gộp bằng abstract interpretation; vì vậy không được xem `2^n` là số đường mà mọi analyzer chắc chắn khám phá.

## 7. Positive control: kiểm tra khả năng phát hiện, không chỉ thời gian

Một **positive control** là mã thử nghiệm có lỗi mà rule được chọn **được thiết kế để nhận diện**. Một **negative control** có cấu trúc tương tự nhưng không có lỗi thuộc tính ấy.

Fixture tối giản cho rule null dereference có thể viết:

```java
package example.analysis;

public final class NullRuleFixture {
    private NullRuleFixture() {}

    public static int definiteNullDereference() {
        String text = null;
        return text.length();
    }

    public static int guardedLength(String text) {
        if (text == null) {
            return 0;
        }
        return text.length();
    }
}
```

**Quan trọng:** một runtime NPE trong fixture **không bảo đảm** mọi công cụ hoặc rule nullness sẽ báo trên mẫu cụ thể đó. Trước khi dùng làm kiểm tra bắt buộc, phải xác minh detector/rule ID, các mẫu mà phiên bản đó hỗ trợ và vị trí fixture trong scope.

### 7.1. Quy trình kiểm soát

1. Chọn **rule thực sự có khả năng phát hiện mẫu**, theo tài liệu của tool/version.
2. Đặt fixture ở source set được compile và analysis target được chọn.
3. Chạy với cấu hình đã biết là có thể phát hiện mẫu dương, giữ lại report làm mốc.
4. Đảm bảo positive control còn được phát hiện khi bật tối ưu mới.
5. Đảm bảo negative control không bị báo sai theo cùng rule; nếu bị báo, cần điều tra false positive hoặc giới hạn detector.
6. Kiểm tra **rule, target, run status** cùng lúc; đừng kết luận chỉ từ số finding cuối.
7. Không đưa mã cố ý nguy hiểm vào production artifact; dùng fixture/test tooling phù hợp.

Một positive control được phát hiện chứng minh **một mẫu cụ thể** được xử lý trong một lượt quét. Nó **không chứng minh mọi method hay mọi đường được phân tích đầy đủ**.

### 7.2. JUnit kiểm tra hành vi runtime

```java
package example.analysis;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class BudgetProbeTest {
    @Test
    void dangerousBranchIsReachable() {
        assertThrows(ArithmeticException.class,
                () -> BudgetProbe.divide(0, true));
    }

    @Test
    void ordinaryBranchStillWorks() {
        assertEquals(100, BudgetProbe.divide(0, false));
        assertEquals(50, BudgetProbe.divide(2, true));
        assertEquals(-1, BudgetProbe.divide(-1, true));
    }

    @Test
    void guardedVariantRejectsZeroBeforeDivision() {
        assertThrows(IllegalArgumentException.class,
                () -> BudgetProbe.safeDivide(0, true));
        assertEquals(100, BudgetProbe.safeDivide(0, false));
    }

    @Test
    void nullFixtureHasConcreteRuntimeFailure() {
        assertThrows(NullPointerException.class,
                NullRuleFixture::definiteNullDereference);
        assertEquals(0, NullRuleFixture.guardedLength(null));
        assertEquals(3, NullRuleFixture.guardedLength("abc"));
    }
}
```

JUnit cho thấy các đầu vào thử nghiệm tạo kết quả nào ở runtime. Việc **rule tĩnh có chạy và phát finding hay không** vẫn cần kiểm tra bằng report và cấu hình của analyzer. Bài Knowledge này không thực thi code; các ví dụ là tài liệu cho hoạt động thực hành sau.

## 8. Minh họa benchmark: một lượt chạy rất nhanh nhưng thiếu kết quả

Giả sử một dự án Java có **1.240 class targets bắt buộc** và một bộ rule cố định. Ba chế độ cho ra dữ liệu **minh họa**, không phải đo thật:

| Thuộc tính | A — full baseline | B — incremental hợp lệ | C — giới hạn quá mạnh |
| --- | ---: | ---: | ---: |
| Wall time | 720 giây | 320 giây | 130 giây |
| Target cần bao phủ | 1.240 | 1.240 | 1.240 |
| Target tính lại | 1.240 | 180 | 900 |
| Target dùng cache đã xác minh | 0 | 1.060 | 0 |
| Target chưa có bằng chứng hợp lệ | 0 | 0 | **340** |
| Rule policy / phiên bản | Cố định | Cố định | Cố định |
| Trạng thái run | Completed | Completed với cache hợp lệ | **Incomplete** |
| Raw findings | 60 | 60, cùng tập | 32 |
| Findings sau baseline/filter | 50 | 50, cùng tập | 26 |

Tốc độ:

```text
Speedup(B vs A) = 720 / 320 = 2.25 lần
Speedup(C vs A) = 720 / 130 ≈ 5.54 lần

Coverage vận hành:
A = 1240 / 1240 = 100%
B = (180 + 1060 cache hợp lệ) / 1240 = 100%
C = 900 / 1240 ≈ 72.6% 
```

**B là ứng viên tối ưu chấp nhận được về mặt vận hành** nếu cache đúng, mọi rule/scope bắt buộc có bằng chứng và tập finding thực sự khớp. Chế độ C nhanh nhất nhưng không hoàn tất nhiệm vụ: **không được dùng 32 findings để tuyên bố chất lượng mã cải thiện so với 60 findings**.

### 8.1. Cần thêm điều kiện nào để tin B?

Đừng chỉ tin cột “cache đã xác minh” trên một slide báo cáo. Phải có cơ chế cụ thể chứng minh cache key bao gồm:

- Bytecode/source hashes và tập target.
- Phụ thuộc classpath, library models và external annotations.
- Rule configuration, suppressions có ảnh hưởng đến kết quả.
- Phiên bản analyzer/detectors.
- Summary của callee, class hierarchy, dynamic call targets và thông tin alias mà các kết luận đã dùng.
- Giới hạn thời gian, trạng thái complete/incomplete được mã hóa trong cache.

Nếu một dependency thay đổi nhưng 1.060 cached results vẫn dựa vào summary cũ, B **không còn hợp lệ** dù chạy 320 giây và cho 60 finding.

### 8.2. Tổng số finding bằng nhau chưa đủ

Ví dụ:

```text
Full findings:
    { A, B, C }

Incremental findings:
    { A, B, D }

Cả hai có 3 finding, nhưng:
    C bị bỏ sót
    D là finding mới hoặc khác vị trí
```

Cần so sánh **tập issue** sau khi chuẩn hóa rule ID, class/method, vị trí, các identity ổn định mà tool hỗ trợ. Dùng fingerprint một cách cẩn trọng: sau refactor, line number có thể đổi dù bản chất issue không đổi.

## 9. Cache hit rate: nhanh nhưng có thể sai

Cache là một trong những tối ưu mạnh nhất, đặc biệt trong CI nhiều module. Nhưng **cache hit cao chỉ đo mức tái sử dụng, không đo tính đúng đắn của tái sử dụng**.

### 9.1. Một thay đổi nhỏ làm caller chịu ảnh hưởng

```java
// Bản cũ của thư viện:
static int divisor(int tier) {
    return tier >= 2 ? 1 : 2;
}
```

```java
// Bản mới của cùng method:
static int divisor(int tier) {
    return tier >= 2 ? 0 : 2;
}
```

Caller không đổi:

```java
static int total(int amount, int tier) {
    return amount / divisor(tier);
}
```

Nếu analyzer cache kết luận “mẫu số khác 0” ở caller từ bản cũ, thay đổi thân callee **phải vô hiệu hóa** kết luận phụ thuộc đó. Việc Java compiler có thể giữ nguyên bytecode caller không chứng minh result của analyzer về caller vẫn hợp lệ.

### 9.2. Đo cache bằng hai trục

| Trục | Ví dụ metric | Câu hỏi xác minh |
| --- | --- | --- |
| **Reuse efficiency** | Hit/miss, thời gian khôi phục, số summary tính lại | Cache có giảm công việc thực không? |
| **Reuse validity** | Input dependency hashes, invalidation edges, full-scan diff | Kết quả dùng lại có đúng với revision/rules hiện tại không? |

Thậm chí một công cụ có cache logic sound cũng có thể bị CI dùng sai vì restore nhầm cache key hoặc thiếu file khai báo đầu vào của build task.

### 9.3. Phải phân biệt cache hợp lệ với target bị bỏ

```text
1200 target required
  100 reanalyzed
  1100 reused from validated cache
  0 unresolved
→ Có thể là run completed về phạm vi.

1200 target required
  100 reanalyzed
  0 validated cache
  1100 ignored as "unchanged"
→ Chưa có bằng chứng bao phủ 1100 target.
```

Hai pipeline có thể cùng mất một phút, nhưng **chỉ pipeline thứ nhất có chứng cứ cho việc bỏ qua tính lại**.

## 10. Giới hạn phân tích và ý nghĩa của timeout

Các công cụ phân tích sâu có thể cần giới hạn:

- Thời gian tối đa mỗi file/method, mỗi detector hoặc toàn run.
- Số trạng thái đường đi được duyệt.
- Độ sâu lời gọi liên phương thức và recursion.
- Số bước solver/SMT queries.
- Mức context sensitivity/field sensitivity/heap sensitivity.
- Ngưỡng widening, join hoặc số vòng lặp fixed point.
- Mức memory budget và số worker song song.

**Mỗi giới hạn có thể thay đổi độ chính xác hoặc trạng thái hoàn tất theo cách khác nhau.** Không được dùng một câu chung “đã chạy thành công” để che việc cắt đường hoặc bỏ method.

### 10.1. Timeout có thể ảnh hưởng kết quả theo nhiều cách

| Hành vi của công cụ khi hết budget | Điều nên báo | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| Dừng toàn run, trả error | Failed / incomplete | CI bỏ qua exit code và vẫn dùng report rỗng |
| Bỏ qua method hiện tại, tiếp tục method khác | Partial với danh sách affected targets | Finding trong method bị bỏ không xuất hiện |
| Dùng abstract state rộng hơn | Completed với approximation, nếu được công cụ bảo đảm | Tăng false positive; không nhất thiết giảm coverage |
| Trả UNKNOWN cho query | Inconclusive với query/target liên quan | Xem UNKNOWN là “không có lỗi” |
| Giữ kết quả từng phần | Partial results | Số finding thấp bị nhầm là cải thiện |

Không phải analyzer nào cũng xuất danh sách các method bị timeout. Nếu thiếu, ghi rõ **không có bằng chứng method-level completion** thay vì tự cho rằng mọi method đã hoàn tất.

### 10.2. Tăng timeout không sửa được mọi vấn đề

Nếu mô hình bỏ qua reflection, coi số nguyên Java như số nguyên toán học vô hạn hoặc dùng summary sai, tăng budget không tự khắc phục được **mô hình thiếu/sai**.

Ngược lại, nếu chỉ thiếu thời gian để hội tụ, tăng budget hoặc cải thiện widening/summary có thể giúp. Trước khi tối ưu, phân biệt:

```text
CPU/time bottleneck?
Memory/GC bottleneck?
Path explosion?
Solver UNKNOWN?
Missing model / classpath?
Rule not applicable / disabled?
Report filtering?
```

Không có **một** tham số tối ưu xử lý tất cả.

## 11. Số trạng thái ít hơn có luôn tốt hơn không?

Không. Một miền trừu tượng quá thô có thể làm việc rất nhanh nhưng không giữ được quan hệ giữa các biến; một miền quá chi tiết có thể tốn thời gian và bộ nhớ.

### 11.1. Ví dụ mất tương quan

```java
static int alwaysSafe(boolean premium) {
    int quota;
    int used;

    if (premium) {
        quota = 10;
        used = 9;
    } else {
        quota = 6;
        used = 5;
    }
    return 100 / (quota - used);
}
```

Ở cả hai nhánh, `quota - used = 1`, nên **không có đường chia cho 0**.

Một phân tích khoảng độc lập sau join có thể giữ:

```text
quota ∈ [6,10]
used  ∈ [5,9]
quota-used ∈ [-3,5]
```

Khoảng chứa 0, tức abstract state có thêm những trạng thái **không tồn tại thực**. Analyzer có thể sinh false positive nếu rule chỉ dựa vào khoảng này.

Một miền quan hệ hoặc giữ từng nhánh có thể chứng minh hiệu bằng 1, nhưng có chi phí khác.

### 11.2. Đánh đổi phải được đo bằng cả hai trục

| Thay đổi | Có thể cải thiện | Có thể làm xấu |
| --- | --- | --- |
| Join sớm | Ít trạng thái, chạy nhanh | Mất tương quan, false positive |
| Path sensitivity cao | Giữ điều kiện đường đi rõ hơn | Nhiều states, memory/time tăng |
| Context sensitivity | Phân biệt callee theo caller | Nhiều summaries, cache phức tạp |
| Giảm call depth | Giảm thời gian liên phương thức | Bỏ đường lỗi cần lời gọi sâu |
| Summary chính xác hơn | Ít inline, giữ quan hệ cần thiết | Chi phí tạo/duy trì summary |
| Widening sớm | Fixed point hội tụ nhanh | Kết quả rộng hơn, cảnh báo kém chính xác |

Một tối ưu tốt có thể **vừa nhanh hơn vừa chính xác hơn** nếu loại tính toán dư thừa mà không bỏ mất thông tin cần thiết. Không phải mọi thay đổi đều là đánh đổi bắt buộc.

## 12. Full scan và incremental scan: đo đúng cái gì?

Một full scan giúp tạo **mốc tham chiếu về phạm vi đã yêu cầu**, nhưng nó cũng có giới hạn detector và mô hình. Một incremental scan tìm cách tái sử dụng kết quả có cơ sở để giảm việc tính lại.

### 12.1. So sánh trong cùng điều kiện

```text
Full(A):     Analyze(all required targets, same tool/config)
Incremental(B):
    Reuse(valid cached results)
    + Analyze(affected targets)

Compare:
    run status
    target coverage and cache provenance
    rule/model versions
    raw finding identities
    report filters and baselines
    wall/CPU/memory
```

Không dùng một bản full scan từ commit cũ làm đối chứng cho incremental scan ở commit mới.

### 12.2. Kiểm tra chênh lệch theo finding identity

Giả sử:

```text
F_full = tập raw findings của full scan
F_inc  = tập raw findings của incremental scan

Potential misses   = F_full - F_inc
Potential additions = F_inc - F_full
```

Hai tập phải được **chuẩn hóa** theo cách tool định danh bug instances; cùng bug pattern nhưng khác line number sau refactor không nhất thiết là finding mới. Trong điều tra chênh lệch, xem:

- Target/class/method có thực sự được xử lý ở hai mode?
- Có cache staleness, missing dependency hoặc khác rule budget?
- Filter/baseline/report stage có đồng nhất?
- Detector có nondeterminism hoặc ordering-related differences?
- Một phần worklist/solver có bị timeout không?

**Full scan là mốc so sánh, không phải oracle chân lý tuyệt đối.** Cả hai mode vẫn có thể bỏ sót một lỗi runtime mà detector không hỗ trợ.

### 12.3. Một phép thử hồi quy mạnh

1. Chạy full scan trên revision cơ sở.
2. Sửa callee để tạo đường lỗi ở caller **không đổi source**.
3. Chạy incremental với cache cũ, ghi target được invalidated.
4. Chạy full scan trên revision mới.
5. Kiểm tra liệu incremental và full có cùng finding ở caller (nếu detector hỗ trợ mẫu đó).
6. Nếu full phát finding nhưng incremental không, điều tra **invalidation hoặc scope** trước khi kết luận false negative của detector.
7. Lưu trường hợp này thành regression fixture cho pipeline phân tích.

Đây là kiểm tra **đường phụ thuộc**, bổ sung cho positive control trong một file riêng.

## 13. Đọc report: raw findings, suppressions và baseline

Một lỗi đo chất lượng rất phổ biến là chỉ so sánh số cảnh báo **hiển thị**.

```text
Detector findings
     ↓
Suppressions / excludes
     ↓
Baseline / accepted issues
     ↓
Severity, new-code filter / quality gate
     ↓
User-visible report
```

Ví dụ:

```text
Raw findings:             60
Suppressed by policy:      5
Old issues in baseline:    5
Visible/new issues:       50
```

Số liệu này chỉ là **minh họa**, với giả định các nhóm lọc không chồng lấp. Trong hệ thống thật, các filter có thể áp theo thứ tự khác nhau hoặc chồng lấp; phải dùng số được tool báo theo semantics thực tế.

Nếu một tối ưu thay đổi report từ 50 xuống 20, có nhiều khả năng:

1. 30 vấn đề đã được sửa (cần đối chiếu revision).
2. 30 finding không còn được phân tích/đã timeout.
3. Rule bị tắt hoặc class bị loại.
4. Baseline/filter thay đổi.
5. Pattern ID/fingerprint đổi sau nâng version.
6. Những đường false positive đã được phân tích chính xác hơn.

Không có cách phân biệt chỉ bằng một con số. Muốn xác minh phải có **tập findings và trạng thái run** tương ứng.

## 14. Đo tài nguyên JVM và phân biệt các nút thắt

Nhiều analyzer Java chạy trên JVM. Khi benchmark, JVM có thể tác động mạnh đến cả thời gian và memory.

### 14.1. Heap không phải toàn bộ memory

Một tiến trình JVM dùng:

- Java heap.
- Metaspace và class metadata.
- Thread stacks.
- JIT/code cache.
- Native/direct buffers và thư viện native.
- Memory dùng bởi child processes, nếu workflow có.

Tăng `-Xmx` có thể giảm một số GC/OOM trong trường hợp thiếu heap, nhưng cũng có thể tăng memory pressure của runner. Không được khẳng định “công cụ dùng 2 GiB memory” chỉ vì cấu hình `-Xmx2g`.

### 14.2. Theo dõi GC

Nếu có quyền cấu hình JVM chạy analyzer, có thể thu GC logs hoặc sử dụng profiler/JFR phù hợp với JDK và môi trường:

```text
JVM heap used / committed
GC collection count and pause time
Object allocation hotspots (khi profiler hỗ trợ)
CPU sampling hotspots
Thread contention and blocked time
Peak process RSS
```

Những thông tin này giúp xác định:

- Tốn thời gian cho build/load class.
- Phân tích CFG/dataflow hay SMT solver tốn CPU.
- Nhiều object trung gian gây GC overhead.
- Chờ lock khiến parallel workers không tăng throughput.
- I/O báo cáo hoặc download dependencies chiếm thời gian.

Không tăng số worker vô hạn: mỗi worker có thể làm tăng heap, duplication của summaries, contention và GC. **Benchmark parallelism theo cả wall time, peak RSS và completion**, không chỉ CPU utilization.

### 14.3. Ví dụ phân biệt ba nút thắt

| Quan sát | Giả thuyết cần kiểm tra | Hành động hợp lý để thử |
| --- | --- | --- |
| CPU gần như bão hòa, GC thấp | Dataflow/solver hoặc detector đang tốn CPU | Profile hot methods, cải thiện summary và invalidation |
| GC chiếm nhiều thời gian, heap thường chạm giới hạn | Allocation pressure hoặc heap quá nhỏ | Tìm allocations, tối ưu cache representation, điều chỉnh heap nếu phù hợp |
| CPU thấp, wall time cao | I/O, network, lock contention hoặc scheduling | Tách pha, đo I/O và blocked threads |
| Memory tăng theo số class mà không giảm | Lưu trạng thái/cache nhiều hoặc lifecycle không phù hợp | Kiểm tra heap profiles và khả năng giải phóng data |
| Tool cực nhanh nhưng issue giảm nhiều | Scope/rules/timeout thay đổi | Kiểm tra completeness trước khi mừng về hiệu năng |

Đây là **giả thuyết**, không phải chẩn đoán chắc chắn dựa vào một metric đơn lẻ.

## 15. Hướng dẫn đo trong build Java

**Lệnh dưới đây dành cho người học thực hành trên dự án có cài đúng plugin. Bài Knowledge không chạy Gradle, Maven hoặc profiler.**

### 15.1. Với Gradle

Trước hết kiểm tra task có tồn tại:

```powershell
./gradlew tasks --all
```

Nếu project đã cấu hình plugin SpotBugs và có task `spotbugsMain`:

```powershell
./gradlew classes spotbugsMain --info
```

Cần hiểu:

- `classes` có thể bao gồm nhiều compile/process-resources tasks tùy source set.
- `spotbugsMain` thường phân tích bytecode từ source set main, không tự khẳng định bao phủ test, generated sources và mọi module.
- `--info` tăng thông tin log Gradle, **không bảo đảm** plugin in danh sách từng class/rule đã xử lý.
- Task `UP-TO-DATE` hoặc `FROM-CACHE` phải được hạch toán như **reuse**, không như analysis mới chạy.

Nếu muốn kiểm tra chênh lệch cold/warm, dùng cơ chế vô hiệu hóa cache/forcing execution **đúng phiên bản Gradle và plugin**, sau khi hiểu tác động; không tùy ý xóa cache toàn máy hoặc áp lệnh từ ví dụ vào build production.

### 15.2. Với Maven

Nếu project đã cấu hình SpotBugs Maven plugin:

```sh
mvn compile spotbugs:spotbugs
```

Khi muốn kiểm tra điều kiện pass/fail của quality gate, một số cấu hình có goal `spotbugs:check`. Phải xác nhận goal/version và cấu hình `failOnError`/ngưỡng tương ứng của plugin đang dùng thay vì giả định mọi build có cùng policy.

### 15.3. Một bảng log đo thủ công

```text
Run ID:
Commit:
Build tool / task:
Analyzer and plugin version:
JDK/JVM options:
Source set and target classes:
Classpath and rule config digest:
Cache mode:
Analysis limits:
Start/end timestamps:
Wall time:
CPU time (if measured):
Peak RSS/heap (if measured):
Targets processed / valid cache reuse / unresolved:
Rule execution evidence:
Time-outs / skips / UNKNOWN:
Raw finding identities:
Suppression/baseline effects:
Completion verdict:
```

Nếu tool không cung cấp một trường, ghi `NOT_REPORTED`, không điền 0. **“Không được báo” khác “không xảy ra”.**

## 16. Xây quality gate không nhầm “nhanh” với “đủ”

Một CI gate đáng tin có thể yêu cầu **hai cửa riêng biệt**:

```mermaid
flowchart TD
    S["Analyzer run / report"] --> C{"Completeness gate"}
    C -- "Không đủ bằng chứng" --> I["INCOMPLETE / UNKNOWN: điều tra hoặc fallback"]
    C -- "PASS" --> Q{"Findings policy gate"}
    Q -- "Có issue không được chấp nhận" --> F["FAIL / review / fix"]
    Q -- "Không có issue vượt policy" --> P["PASS trong phạm vi đã xác minh"]
```

**Completeness gate** có thể bao gồm:

- Target set có khớp scope yêu cầu?
- Rule set được bật có đúng bản đã phê duyệt?
- Report mới thuộc đúng commit/artifact?
- Task completed hoặc valid cached evidence?
- Có timeout, skipped targets, missing dependencies hoặc detector failure?
- Kết quả có bị filter/baseline theo policy đã biết?

**Findings gate** có thể dựa trên severity, confidence, new issues, pattern ID hoặc chính sách accepted risk. Nó chỉ nên được diễn giải **sau** khi run đã đáp ứng completeness contract.

### 16.1. Phân loại trạng thái đề xuất

| Trạng thái nội bộ gợi ý | Ý nghĩa | Quyết định CI theo mức rủi ro |
| --- | --- | --- |
| `COMPLETE_VERIFIED` | Scope/rules/completion có bằng chứng thỏa yêu cầu | Chuyển sang findings gate |
| `COMPLETE_FROM_VALID_CACHE` | Kết quả tái sử dụng có dependency proof | Chuyển sang findings gate, ghi nguồn cache |
| `PARTIAL_TIMEOUT` | Một phần bị dừng vì budget | Fail/hold hoặc chạy fallback theo policy |
| `SCOPE_MISSING` | Thiếu target/module/rule bắt buộc | Không tuyên bố pass phân tích |
| `UNKNOWN_COMPLETION` | Công cụ không có telemetry đủ xác minh | Ghi giới hạn; cân nhắc full/fallback/manual review |
| `RUN_FAILED` | Task lỗi | Fail hoặc retry có kiểm soát |

Đây là **nhãn do nhóm thiết kế**, không phải enum chuẩn của SpotBugs hay một analyzer cụ thể. Đối với hệ thống quan trọng, nên chọn chính sách **fail closed** khi không có bằng chứng quét đầy đủ; với công cụ chỉ mang tính tư vấn, có thể cho warning nhưng phải hiển thị trạng thái rõ ràng.

### 16.2. Phân biệt policy và lý thuyết soundness

Completeness gate ở cấp CI không thay thế câu hỏi lý thuyết “abstract interpreter có sound theo semantics Java không?”.

Một lần quét có thể:

- Xử lý tất cả class và rule đã cấu hình.
- Hoàn tất trong thời gian cho phép.
- Không có lỗi hạ tầng.
- Vẫn có false positive/false negative do model/heuristic và bug pattern coverage.

Vì thế, câu báo cáo phù hợp là:

> Phân tích đã hoàn tất theo scope, rule set và giới hạn được kiểm chứng; không phát hiện issue vượt quality gate trong phạm vi ấy.

Không nên viết:

> Mọi đường thực thi Java đã được chứng minh không có lỗi.

## 17. Một case study: tối ưu khiến CI bỏ sót issue ở module khác

Một repository gồm:

```text
pricing/
    RateRules.java
billing/
    Billing.java
checkout/
    CheckoutFacade.java
```

Ban đầu:

```java
// RateRules.java
static int divisor(int tier) {
    return tier >= 2 ? 1 : 2;
}
```

Sau PR:

```java
// Chỉ sửa RateRules.java
static int divisor(int tier) {
    return tier >= 2 ? 0 : 2;
}
```

Trong file không đổi:

```java
// Billing.java
static int total(int amount, int tier) {
    return amount / RateRules.divisor(tier);
}
```

Nếu CI tối ưu bằng cách **chỉ quét bytecode pricing**, finding có thể xuất hiện ở phép chia trong `billing` nhưng task không xử lý class đó.

### 17.1. So sánh ba cấu hình

| Cấu hình | Lợi ích hiệu năng | Bằng chứng cần thêm |
| --- | --- | --- |
| Full scan `pricing + billing + checkout` | Mốc phát hiện theo scope rộng | Tập target/rule và completion |
| Incremental có dependency propagation | Quét lại consumer chịu ảnh hưởng | Invalidation graph và cache proof |
| Chỉ quét changed module | Nhanh nhất nếu diff nhỏ | **Không đủ** để tuyên bố tìm mọi issue mới ở consumer |

### 17.2. Điều tra một kết quả chênh lệch

Nếu full scan báo chia cho 0 ở `billing` mà incremental không báo:

1. Xác nhận cả hai dùng cùng bytecode revision và rule version.
2. Kiểm tra `billing` đã là target hoặc có valid reused result chưa.
3. Truy theo summary của `RateRules.divisor`: cũ trả 1/2, mới có thể trả 0.
4. Kiểm tra dependency invalidation giữa callee và caller.
5. Xem classpath có dùng JAR cũ không.
6. Kiểm tra rule, suppression và raw report.
7. Nếu thiếu invalidation, sửa graph/cache-key policy và tạo regression benchmark.
8. Sau đó đo lại tốc độ và completeness; **không chấp nhận mất finding để đổi lấy thời gian nhanh hơn** mà không công bố đánh đổi.

Lưu ý: detector cụ thể có thể không hỗ trợ suy luận liên phương thức ấy ngay cả trong full scan. Khi đó **không thể dùng việc cả hai mode không có finding để chứng minh incremental đúng hoặc lỗi không tồn tại**.

## 18. Quy trình benchmark hoàn chỉnh theo từng bước

### Bước 1 — Định nghĩa nhiệm vụ phân tích

Ghi rõ module, source set, class targets, detector/rule IDs, library models, entry points và các giới hạn. Xác định mục tiêu “trong phạm vi này, issue nào quan trọng với quality gate?”.

### Bước 2 — Tạo snapshot và mốc tham chiếu

Chốt commit/artifact, JDK, toolchain, dependency versions; chạy full analysis hoặc một mốc đã xác minh, lưu raw report và trạng thái hoàn tất.

### Bước 3 — Cố định môi trường đo

Ghi CPU/quota, bộ nhớ, OS, disk, cấu hình JVM, số worker. Tách compile với core analysis khi có thể; phân biệt cold và warm caches.

### Bước 4 — Chọn một biến tối ưu

Ví dụ chỉ thay:

- Cấu trúc cache.
- Thuật toán worklist.
- Mức song song.
- Cách lưu summary.
- Số lần duyệt dependency graph.

Nếu đổi cả rule scope và timeout, kết quả không còn là phép so sánh một biến; phải báo rõ đây là đánh đổi đa chiều.

### Bước 5 — Đo nhiều lần

Thu wall time, CPU, peak memory, GC nếu có và work counters, cùng trạng thái success/timeout/skipped cho từng lượt. Báo median và độ biến thiên.

### Bước 6 — Kiểm tra scope/rule coverage

Đối chiếu target manifest, effective rule list, classpath và run statuses. Hạch toán riêng processed, reused-valid và unresolved targets.

### Bước 7 — So sánh findings có identity

So raw findings theo pattern/class/method/location và fingerprint phù hợp; phân biệt suppressions/baselines. Chỉ số lượng bằng nhau là chưa đủ.

### Bước 8 — Chạy các ca kiểm soát

Dùng positive control cho rule có khả năng phát hiện mẫu đã chọn; thêm case thay callee làm lỗi xuất hiện ở caller không đổi. Nếu khác biệt, điều tra trước khi công bố speedup.

### Bước 9 — Kiểm tra lỗi hạ tầng và giới hạn

Tìm dấu hiệu OOM, GC thrashing, timeout, solver unknown, target skipped, missing dependency hoặc báo cáo lỗi thời. Ghi `NOT_REPORTED` nếu tool không xuất telemetry.

### Bước 10 — Chốt quyết định

Chấp nhận tối ưu khi lợi ích hiệu năng có thể lặp lại và **đáp ứng đúng completeness contract**. Nếu giảm độ sâu hoặc scope có chủ đích, hãy viết rõ phần nào không còn được kiểm tra và chọn chính sách fallback/kiểm tra bổ sung.

## 19. Những sai lầm phổ biến

| Nhận định sai | Vì sao sai? | Cách khắc phục |
| --- | --- | --- |
| “Job pass nghĩa là mọi method đã được quét.” | Build task có thể cached/skipped hoặc tool partial | Xác minh targets và completion evidence |
| “Chạy nhanh hơn 5 lần là tối ưu tốt.” | Có thể bỏ 30% classes | Đo completeness trước speedup |
| “0 findings nghĩa code sạch.” | Rule/scope/model hoặc report filter có thể thiếu | Xem raw results và các trạng thái |
| “Có ít states nên thuật toán tốt hơn.” | Join quá thô có thể sinh FP hoặc mất đường | Đo độ chính xác và budgets |
| “Cache hit 95% thì đáng tin.” | Cache key có thể thiếu dependency | Kiểm tra invalidation và full-scan diff |
| “Tổng finding bằng nhau chứng minh tương đương.” | Tập finding có thể khác nhau | So identity và trace |
| “Full scan là oracle tuyệt đối.” | Detector vẫn có giới hạn | Dùng full làm mốc nhất quán, không chứng minh mọi lỗi |
| “Heap max là memory thực dùng.” | RSS gồm cả native/metaspace/threads | Đo riêng heap và RSS |
| “CPU time luôn nhỏ hơn wall time.” | Có thể nhiều luồng chạy song song | Hiểu ý nghĩa từng metric |
| “Timeout có 0 warning tức method an toàn.” | Solver/analysis chưa kết luận | Ghi partial/unknown |
| “Chỉ cần quét changed files.” | Caller không đổi có thể chịu ảnh hưởng | Dùng dependency graph và valid cache |
| “Cứ bật parallelism tối đa.” | GC/contension/memory có thể tăng | Benchmark với giới hạn runner |
| “Không có trường timeout trong log tức timeout=0.” | Tool có thể không xuất trường đó | Ghi NOT_REPORTED, không tự suy |
| “Không cần lưu tool version khi so sánh.” | Detector/model thay đổi ảnh hưởng finding | Pin tool/rules và lưu manifest |

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao “CI chạy nhanh hơn” chưa đủ để kết luận analyzer được tối ưu tốt hơn?

**Đáp án:** Có thể do giảm scope/rules, dùng cache, skip/timeout hoặc giảm độ sâu. Cần xác minh nhiệm vụ tương đương và trạng thái hoàn tất.

**Câu 2.** Wall-clock time khác tổng CPU time ở điểm nào?

**Đáp án:** Wall time là thời gian thực từ đầu đến cuối; CPU time cộng thời gian CPU dùng bởi các luồng/tiến trình. Với đa luồng, tổng CPU time có thể lớn hơn wall time.

**Câu 3.** Tại sao không nên so một cold run với warm run rồi tuyên bố thuật toán mới nhanh hơn?

**Đáp án:** Warm run tái sử dụng cache, có thể giảm lượng công việc độc lập với thay đổi thuật toán. Phải ghi rõ chế độ và so các lượt đồng điều kiện.

**Câu 4.** Bộ phân tích chọn 1.200 class, nhưng chỉ 900 class có bằng chứng đã xử lý, không có valid cache cho phần còn lại. Độ bao phủ vận hành là bao nhiêu?

**Đáp án:** `900/1200=75%`. Không được tuyên bố quét đủ 100% chỉ vì task kết thúc.

**Câu 5.** Vì sao target coverage 100% không chứng minh mọi path được duyệt?

**Đáp án:** Một method có thể có vòng lặp, đệ quy, nhiều nhánh hoặc external calls. Bộ phân tích có thể dùng approximation, budgets hoặc không mô hình hóa một số đường.

**Câu 6.** Trong `BudgetProbe.divide`, một witness chia cho 0 là gì?

**Đáp án:** `requested=0, fast=true`, qua guard đầu và đặt divisor=0 trước phép chia.

**Câu 7.** Vì sao test JUnit cho ra NPE không chứng minh SpotBugs hoặc rule tĩnh đã phát hiện NPE?

**Đáp án:** Test thực thi một input; phân tích tĩnh có scope, pattern, models và budgets riêng. Phải xem raw report của analyzer.

**Câu 8.** Positive control được phát hiện có chứng minh mọi rule đều hoàn tất không?

**Đáp án:** Không. Nó chỉ chứng minh một mẫu/rule/target cụ thể có thể được nhận diện trong cấu hình đó.

**Câu 9.** Vì sao số finding giảm khi tăng timeout limit hoặc tắt rule không thể được xem mặc định là chất lượng mã tốt hơn?

**Đáp án:** Output có thể thay đổi vì phạm vi/thuật toán hoặc filter chứ không phải code đã sửa. Cần xem raw findings và cấu hình hai lượt.

**Câu 10.** Nếu full scan có `{A,B,C}` và incremental có `{A,B,D}` thì số finding bằng nhau chứng minh điều gì?

**Đáp án:** Chỉ chứng minh số lượng bằng 3. Cần điều tra C bị thiếu và D xuất hiện, đối chiếu identity, scope và model.

**Câu 11.** Khi nào một target không tính lại vẫn được coi đã bao phủ trong incremental scan?

**Đáp án:** Khi có bằng chứng kết quả tái dùng từ cache **hợp lệ đối với toàn bộ phụ thuộc và cấu hình liên quan**, không phải chỉ vì file không đổi.

**Câu 12.** Một rule bật nhưng một method bị solver trả UNKNOWN có được tính như đã chứng minh an toàn không?

**Đáp án:** Không. UNKNOWN là chưa kết luận theo phạm vi query/model đó.

**Câu 13.** Tại sao tăng `-Xmx` không đồng nghĩa đo được peak memory của analyzer?

**Đáp án:** `-Xmx` là giới hạn heap JVM, còn memory thực gồm heap, metaspace, threads, native buffers và phần khác. Cần metric heap và RSS phù hợp.

**Câu 14.** Nếu CPU thấp nhưng wall time cao, nên kết luận chắc rằng I/O chậm không?

**Đáp án:** Không. Đó chỉ là một giả thuyết; cũng có thể do lock contention, scheduling, chờ dependency hoặc việc khác. Cần profiling và tách pha.

**Câu 15.** Vì sao bổ sung implementation mới của interface có thể làm cached finding ở caller lỗi thời dù caller không đổi?

**Đáp án:** Tập dynamic call targets và method summaries có thể thay đổi; invalidation phải đi theo dependency graph.

**Câu 16.** Quality gate nên đánh giá completeness trước hay findings trước?

**Đáp án:** Nên kiểm tra completeness/scope trước. Nếu thiếu target/rule hoặc run incomplete, báo cáo findings thấp không thể được dùng như một lượt kiểm tra đầy đủ.

**Câu 17.** Khi chạy benchmark mà analyzer không xuất số lượng method timeout, nên điền `0` không?

**Đáp án:** Không. Ghi `NOT_REPORTED` và mô tả mức bằng chứng; không có số liệu khác với xác nhận không xảy ra.

**Câu 18.** Nếu cùng snapshot, incremental và full cho finding khác nhau, việc đầu tiên nên điều tra là gì?

**Đáp án:** Xác minh target/rules/models, cache/invalidation, completion, suppression và identity mapping. Không khẳng định ngay rằng một bên sai về mặt ngữ nghĩa.

## Ghi nhớ

- **Hiệu năng chỉ có ý nghĩa khi đo cùng nhiệm vụ:** cùng revision, artifacts, scope, rule set, models, budgets và chế độ cache được công bố.
- **Độ đầy đủ của lượt chạy có nhiều tầng:** build artifact, target, rule, processing completion và report filtering; 0 findings không chứng minh an toàn.
- **Đo cả tốc độ lẫn tính hợp lệ của kết quả:** wall/CPU, heap/RSS/GC, target coverage, cache provenance, timeouts và raw finding identities.
- **Đối chiếu incremental với full scan, dùng positive controls và regression cases** để phát hiện invalidation thiếu, nhưng nhớ full scan cũng không phải oracle tuyệt đối.
- Với Java trong **IDE, build, CI**, quality gate cần phân biệt **COMPLETE, PARTIAL và UNKNOWN**, để tối ưu thời gian không âm thầm biến thành bỏ sót cảnh báo.
