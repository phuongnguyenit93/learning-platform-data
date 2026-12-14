# Phân biệt cache tính toán với baseline bỏ qua vi phạm

Trong chương **Tối ưu phân tích** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, hai khái niệm có thể cùng xuất hiện trong một pipeline Java nhưng giải quyết **hai bài toán hoàn toàn khác nhau**:

- **Cache tính toán** (*computation cache*) giúp **không phải thực hiện lại phép phân tích đắt đỏ khi đầu vào liên quan không thay đổi**. Giá trị của nó nằm ở hiệu năng và khả năng tái sử dụng dữ liệu trung gian hoặc kết quả đã tính.
- **Baseline vi phạm** (*finding baseline*, *known-issues baseline*) là **tập kết quả đã biết tại một mốc tham chiếu**, giúp phân biệt cảnh báo **cũ** với cảnh báo **mới** để áp chính sách chất lượng dần dần.

Khi cache hoạt động chính xác, một cảnh báo lỗi vẫn **xuất hiện trong kết quả phân tích được khôi phục từ cache**. Khi baseline match một cảnh báo, cảnh báo ấy vẫn có thể **tồn tại trong chương trình**, nhưng quality gate có thể không coi nó là một vi phạm *mới*. Hai cơ chế khác nhau cả về **đầu vào, khóa nhận dạng, điều kiện hợp lệ, thời gian sống, tính đúng đắn và trách nhiệm quản trị**.

Bài học đặt sự phân biệt này trong ngữ cảnh phân tích tĩnh source/bytecode Java: AST, CFG, data flow, points-to, abstract interpretation, fixed points, taint, nullness, method summaries, false positives/false negatives và cách vận hành công cụ trong **IDE, Gradle/Maven build và CI**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa đúng **cache tính toán**, **incremental analysis**, **baseline findings**, **suppression** và **risk acceptance**.
2. Giải thích vì sao **cache hit không có nghĩa không có finding**, còn **baseline match không có nghĩa finding đã được sửa**.
3. Phân biệt **cache key** với **finding fingerprint**; biết dữ liệu nào ảnh hưởng tới từng loại.
4. Nhận diện các tầng cache: token/AST, bytecode/IR, call graph, points-to, method summary, worklist/fixed point và kết quả của checker.
5. Xây quy tắc **invalidation** khi source, dependencies, JDK, rule config hoặc library model thay đổi.
6. Chọn chiến lược incremental sound cho dự án Java nhiều module có caller/callee và data-flow liên phương thức.
7. Thiết kế quality gate sử dụng baseline, đồng thời giữ kết quả được khôi phục từ cache và trạng thái quét.
8. Phân tích tình huống cache stale, baseline mở rộng sai, fingerprint collision, false positive/false negative và thiếu phạm vi.
9. Đọc kết quả CI có các chỉ số **cache hit rate, findings hiện tại, findings đã baseline, findings mới, suppressed, tool completed**.
10. Chạy một ví dụ Java mô phỏng phân tích và so baseline, cùng bộ bài tập thực hành.

## 2. Hai câu hỏi khác nhau

Hãy bắt đầu từ hai câu hỏi:

**Cache hỏi:** “Khi input của phép tính này không đổi, ta có thể **dùng lại output đã tính** thay vì chạy analyzer hay không?”

**Baseline hỏi:** “Finding trong **kết quả hiện tại** có khớp finding đã biết tại mốc tham chiếu hay không, để chính sách coi là **existing** hay **new**?”

| Chiều so sánh | Cache tính toán | Baseline findings |
|---|---|---|
| Mục tiêu | Giảm thời gian/CPU/I/O | Quản lý tồn đọng và kiểm soát finding mới |
| Input chính | Source, bytecode, dependencies, rule config, tool version, assumptions | Danh sách finding identities tại mốc tham chiếu |
| Key/identity | Cache key của một phép tính và ngữ cảnh | Fingerprint/identity của một finding |
| Output | AST, summary, call graph, facts hoặc full results | Phân loại existing/new, đôi khi quality-gate exception |
| Sự kiện hit/match | Dùng lại dữ liệu tính toán hợp lệ | Nhận ra finding đã có từ trước |
| Có thể làm scanner nhanh hơn? | Có, nếu cache và invalidation đúng | Không trực tiếp |
| Có thể giữ vi phạm tồn đọng qua nhiều CI? | Chỉ giữ kết quả, không chấp thuận tồn đọng | Có, theo baseline/gate policy |
| Chứng minh lỗi đã sửa? | Không | Không |
| Có thể tạo false negative nếu sai? | Có, nếu dùng kết quả stale hoặc key thiếu dependency | Có, nếu chính sách che finding mới vì matching sai |
| Có phải risk acceptance? | Không | Không |
| Đầu ra cần công bố | Cache hits/misses, validity, restored results | New/existing/missing findings, baseline reference |

Từ **“bỏ qua vi phạm”** trong ngữ cảnh baseline thường nói tới việc **không dùng một finding cũ làm lý do chặn merge**, không phải xóa nó khỏi chương trình hoặc chứng minh nó vô hại.

## 3. Ví dụ nhanh: cùng một bug, hai cơ chế

Giả sử repository có mã Java:

~~~java
static int unsafeLength(String value) {
    return value.length();
}
~~~

Rule nullness có thể báo `POSSIBLE_NULL_DEREFERENCE` nếu caller có thể truyền `null`.

Lần quét đầu:

~~~text
Analyzer executed: YES
Cache status: MISS
Findings returned: [NULL_DEREF at unsafeLength]
Baseline matched: 1
New findings: 0
Gate: PASS under new-findings-only policy
~~~

Lần quét thứ hai với **chính xác những đầu vào liên quan**:

~~~text
Analyzer executed: NO, valid cached result restored
Cache status: HIT
Findings returned: [NULL_DEREF at unsafeLength]
Baseline matched: 1
New findings: 0
Gate: PASS under same policy
~~~

Ở cả hai lần, **warning chưa biến mất**. Cache chỉ thay đường có được kết quả. Baseline chỉ thay **cách gate phân loại warning**.

Bây giờ sửa code bằng guard:

~~~java
static int safeLength(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

Một cache đúng phải **invalidate phần kết quả bị ảnh hưởng**. Quét lại có thể không còn finding này. Baseline vẫn giữ record lịch sử nhưng bản ghi không còn match trong findings hiện tại **chưa tự chứng minh đã sửa** nếu scan không hoàn tất hoặc phạm vi thay đổi.

## 4. Sơ đồ pipeline: cache nằm trước, baseline nằm sau kết quả

~~~mermaid
flowchart TD
    A["Source / bytecode / deps / config"] --> B["Compute valid cache key"]
    B --> C{"Reusable cache entry?"}
    C -->|Yes| D["Restore analysis facts / findings"]
    C -->|No| E["Run analysis"]
    E --> F["Write versioned cache entry"]
    F --> G["Current findings + metadata"]
    D --> G
    G --> H["Normalize findings"]
    H --> I["Match baseline fingerprints"]
    I --> J["New / existing / unresolved"]
    J --> K["Apply suppressions and gate policy"]
    K --> L["CI PASS / FAIL / INCOMPLETE"]
~~~

Trong sơ đồ, cache là **tối ưu nội bộ hoặc gần engine**, còn baseline là **bước chính sách/so sánh sau khi có findings hiện tại**. Công cụ thật có thể áp suppression trước baseline hoặc chỉ có cache ở cấp task; thứ tự chi tiết phụ thuộc sản phẩm. Điều bất biến về mặt ý tưởng là **không dùng baseline để quyết định một summary AST/bytecode còn hợp lệ hay không**, và **không dùng cache hit để suy ra rủi ro được chấp nhận**.

### 4.1. Những tình huống cần tách bạch

- Thay đổi **chỉ policy baseline**: có thể không cần chạy lại analyzer nếu facts/results còn hợp lệ; **phải tính lại trạng thái new/existing/gate**.
- Thay đổi **mã chương trình**: có thể cần invalidation và phân tích lại; baseline không được tự coi finding mới là cũ.
- Thay đổi **rule implementation**: cache findings của rule cũ có thể không hợp lệ ngay cả khi source không đổi.
- Thay đổi **class dependency**: phân tích method không đổi source vẫn có thể phải chạy lại vì callee, overload, annotations hoặc dispatch đã thay đổi.
- **CI restore cache thành công** nhưng không đọc được report: đây là sự cố output/pipeline, không phải bằng chứng “không findings”.

## 5. Cache có thể nằm ở tầng nào?

| Tầng cache | Giá trị được lưu | Đầu vào cần xét |
|---|---|---|
| Token/parse cache | Token stream, AST | Source content, parser options, Java language level |
| Compiler symbols/type cache | Resolved types và symbols | AST, classpath/module path, APIs, compiler/JDK config |
| Bytecode/IR cache | CFG/IR cho `.class` | Bytecode content, decoder/IR version, class hierarchy nếu tham gia |
| CFG/data-flow cache | Transfer facts, reaching definitions, liveness | Method body, abstract domain, call/heap effects |
| Method summary cache | Pre/postconditions, return nullness/taint, heap effects | Callee code, reachable dependencies, context, rule/domain config |
| Points-to/call-graph cache | Abstract objects và call targets | Allocation sites, class hierarchy, dynamic call models |
| Fixed-point/SCC cache | Stable abstract states, summaries | Dependency graph và toàn bộ assumptions liên quan |
| Full analyzer-result cache | Findings và metadata | Toàn bộ analysis inputs + tool/ruleset versions |
| Build/task cache | Task outputs/report artifacts | Declared task inputs/outputs, toolchain và môi trường ảnh hưởng |
| CI artifact cache | Report hoặc build artifact tái dùng | Identity/content digest và provenance |

Một cache hit ở tầng parse **không nhất thiết** đồng nghĩa có thể reuse taint results hoặc call graph. Những bước đó có dependencies rộng hơn.

### 5.1. Memoization và incremental analysis

**Memoization** lưu kết quả của một phép tính xác định từ đầu vào, ví dụ `parse(sourceHash, grammarVersion)` hoặc `summary(method, context, dependencies)`.

**Incremental analysis** xác định phần nào của chương trình và facts bị ảnh hưởng bởi thay đổi, chỉ tính lại phần đó. Incremental analysis có thể dùng cache, nhưng không đồng nhất với “có một map lưu kết quả”.

Ví dụ sửa method `A` có thể chỉ cần parse lại `A`, nhưng những method **gọi A** có thể cần kiểm tra lại nullness/taint nếu return summary của `A` thay đổi. Tối ưu đúng đòi **theo dõi quan hệ phụ thuộc**, không chỉ kiểm tra source của một tệp có đổi không.

## 6. Cache key: cần bao phủ mọi input ảnh hưởng kết quả

Một cache key logic có thể được mô tả:

\[
K = H(\text{source or bytecode},\ \text{dependencies},\ \text{tool version},\ \text{ruleset},\ \text{configuration},\ \text{analysis model})
\]

Đây là **mô hình khái niệm**, không phải công thức có sẵn của mọi analyzer. Tùy tầng cache, có thể còn cần:

- Compiler flags, source/target level, runtime/JDK APIs;
- Classpath và **version/hash của dependency JAR**, không chỉ tên package;
- Annotation processors và generated source;
- Abstract domain, sensitivity, widening/narrowing parameters;
- Points-to model, taint source/sink/sanitizer definitions;
- Method context hoặc call-string/receiver context;
- Platform semantics, OS-specific behavior nếu rule phụ thuộc;
- Environment variables, config files hoặc external models mà kết quả thực sự dùng;
- Analyzer database/schema version và serialization format;
- Một cách phân biệt analysis unit/source set/module.

**Cache key đủ** phải phân biệt hai lần tính khi đầu vào **có thể làm output thay đổi**. Đưa thiếu yếu tố vào key có thể tạo **false cache hit** và làm dùng kết quả stale.

### 6.1. Phân biệt content hash và mtime

- **mtime** phản ánh thời điểm sửa file, có thể bị giữ nguyên khi copy/restore hoặc thay do đồng bộ.
- **Content hash** phản ánh bytes nhưng tự nó không chứa JDK/ruleset/dependency graph.
- **Semantic hash** có thể bỏ những thay đổi không ảnh hưởng property, nhưng cần định nghĩa/phân tích an toàn.
- **Artifact digest** giúp gắn report với binary chính xác, nhưng không tự bảo đảm analysis config giống nhau.

Không có một key duy nhất tốt nhất cho tất cả tầng cache. Hash một file `.java` đủ cho một parser đơn giản nhưng **không đủ** cho interprocedural taint analysis nếu caller/callee và library models thay đổi.

## 7. Cache invalidation: sai một dependency có thể sai cả kết luận

Giả sử:

~~~java
// Library.java
static String value() {
    return "ready";
}

// Client.java
static int use() {
    return Library.value().length();
}
~~~

Một checker suy ra `Library.value()` trả non-null nên `Client.use()` an toàn. Sau đó thay library thành:

~~~java
static String value() {
    return null;
}
~~~

File `Client.java` **không đổi**, nhưng kết luận trước đã không còn đúng. Nếu chỉ dùng `hash(Client.java)` làm cache key cho finding/result của `Client.use`, engine có thể bỏ sót lỗi thật.

### 7.1. Lan truyền invalidation

~~~mermaid
flowchart TD
    L["Library.value changed"] --> S["Invalidate Library.value summary"]
    S --> U["Re-evaluate Client.use"]
    U --> C{"Client summary changed?"}
    C -->|Yes| P["Invalidate affected callers"]
    C -->|No| K["Other callers may remain reusable"]
~~~

Một incremental analyzer hiệu quả có thể **tính lại callee**, so summary mới với summary cũ, rồi chỉ lan truyền khi thông tin ảnh hưởng caller thay đổi. Tuy nhiên, logic “không thay đổi summary” phải được tính theo **đúng domain và property**; không thể chỉ so chuỗi message cuối.

### 7.2. Thay đổi dependency không chỉ là thay đổi source

Những thay đổi khác cũng cần invalidation phù hợp:

| Thay đổi | Vì sao kết quả trước có thể không hợp lệ? |
|---|---|
| Callee thêm `return null` | Return nullness thay đổi |
| Interface thêm implementation | Call graph/points-to targets thay đổi |
| Thư viện đổi overload hoặc annotation | Symbol resolution/contract thay đổi |
| Sanitizer model đổi | Taint flow có thể xuất hiện/biến mất |
| JDK upgrade | API semantics/bytecode/toolchain có thể khác |
| Config bật rule mới | Cache findings cũ không bao phủ rule mới |
| Excluded module được đưa lại vào scope | Có thêm code/paths cần xét |
| Generated source thay đổi | Class declarations/calls thay đổi |
| Taint entry points thay đổi | Source propagation khác |
| Timeout budget thay đổi | Kết quả partial trước không thể mặc định complete |
| Analysis sensitivity tăng | Facts cũ có thể quá thô hoặc khác context |

**Thay đổi baseline**, ngược lại, không làm `Library.value` trả giá trị khác. Baseline ảnh hưởng phân loại findings sau phân tích, không phải ngữ nghĩa Java.

## 8. Soundness của incremental analysis

Một phân tích tĩnh sound cho property `P` có thể dùng trạng thái trừu tượng `A` bao phủ mọi trạng thái thực có thể tới:

\[
Reach(P,E) \subseteq \gamma(A)
\]

Khi tái sử dụng trạng thái cũ, hệ thống phải bảo đảm nó vẫn bao phủ **mọi trạng thái runtime hợp lệ dưới chương trình và môi trường mới**. Nếu dependency thay đổi mà cache không invalidate, phép bao phủ đó có thể không còn đúng.

### 8.1. False negative do cache stale

Ví dụ callee từng trả non-null, giờ có thể null. Cache cũ cho caller chứa `NON_NULL`, trong khi trạng thái thực mới có `NULL`. Analyzer có thể **không báo null dereference thật**. Đây là false negative bắt nguồn từ **hạ tầng reuse**, không phải thiếu rule.

### 8.2. False positive do reuse không tương ứng

Nếu code đã sửa bug nhưng analyzer dùng findings/report từ commit cũ, CI vẫn hiện warning đã không còn. Đó là một tín hiệu sai do **cache/artifact staleness**. Không nên suppress finding như một false positive do abstract interpretation trước khi xác minh **input/provenance**.

### 8.3. Không phải mọi cache đều được chứng minh sound

Một số công cụ dùng heuristic invalidation để tăng tốc, với đánh đổi có thể chấp nhận tùy chế độ IDE. Những kết quả preview/incremental chưa đủ có thể cần **full scan trong CI** hoặc chế độ đảm bảo completeness trước gate. Không giả định cơ chế cache của một sản phẩm đã sound nếu không có tài liệu/bằng chứng phù hợp.

## 9. Cached intermediate facts khác cached final findings

Giả sử analyzer giữ ba tầng:

~~~text
AST cache:
    parse result of Service.java

Method-summary cache:
    return nullness of Service.lookup()

Findings cache:
    list of rule violations in App.main()
~~~

Khi sửa source comment nhưng không đổi method semantics:

- AST cache có thể phải parse lại theo exact bytes nếu key là source hash;
- Summary cache **có thể** reuse nếu công cụ chứng minh semantic dependencies không đổi;
- Finding locations có thể **dịch line**, nên cached findings với vị trí cũ phải được cập nhật hoặc invalidated.

Khi đổi compiler JDK nhưng giữ source:

- AST parse có thể vẫn tương đương nếu grammar/config không đổi;
- Resolved symbols có thể đổi vì API/library thay đổi;
- Bytecode sinh ra có thể khác;
- Report fingerprints hoặc source mappings có thể đổi.

### 9.1. Không nên trộn dữ liệu cache của hai phiên bản engine

Nếu một method summary được serialize bởi analyzer v1, engine v2 không được mặc định hiểu toàn bộ ngữ nghĩa của fields ấy. Một cache có thể cần **format/schema version**, tool version, abstract-domain version và migration có kiểm chứng; trường hợp không bảo đảm nên **cache miss và recompute**.

### 9.2. Result cache vẫn phải trả đầy đủ findings

Cache của scanner có thể chứa cả list findings. Nếu cache hit hợp lệ, **list đó phải được phục hồi**, không phải biến thành mảng rỗng chỉ vì tool không thực thi lại. Trong báo cáo CI nên phân biệt:

~~~text
Analysis status: COMPLETE_USING_VALID_CACHE
Findings restored: 12
Cache hit: true
Baseline matched: 10
New findings: 2
Gate: FAIL
~~~

“Analyzer task không chạy lại” không đồng nghĩa “chưa kiểm tra” nếu hệ thống có **chứng cứ reuse hợp lệ**. Nhưng cũng không đồng nghĩa kết quả có thể tin được nếu cache key/provenance thiếu hoặc output corrupted.
## 10. Baseline là mốc so sánh finding, không phải cache

**Finding baseline** ghi tập findings đã tồn tại ở một mốc tham chiếu. Mỗi lần phân tích sau, hệ thống so những findings hiện tại với tập ấy.

Ví dụ mốc đầu tiên:

~~~text
Baseline B:
  SQL_INJECTION at Repository.query
  NULL_DEREF at Service.process
  RESOURCE_LEAK at Loader.read
~~~

Lần quét sau:

~~~text
Current F:
  SQL_INJECTION at Repository.query
  NULL_DEREF at Service.process
  UNSAFE_CAST at Adapter.convert
~~~

Nếu matching đúng:

~~~text
Existing = 2
New = 1 (UNSAFE_CAST)
Baseline-only = 1 (RESOURCE_LEAK no longer matched)
~~~

Một quality gate chặn findings mới có thể báo FAIL vì `UNSAFE_CAST`, dù tổng findings hiện tại vẫn là 3.

### 10.1. Không còn match không tự chứng minh đã sửa

Một finding cũ không còn trong report có thể vì:

- Code được sửa thực sự;
- Module bị exclude khỏi phạm vi;
- Rule bị tắt hoặc severity policy đổi;
- Tool nâng version làm fingerprint đổi;
- Scanner bị timeout hoặc chạy một phần;
- Report sử dụng artifact cũ/sai version;
- Suppression mới làm finding không được xuất.

Vì vậy nên dùng nhãn **absent / not matched in current scan** trước khi có bằng chứng remediation. Không suy ra “fixed” chỉ từ phép set difference.

### 10.2. Baseline có thể chứa bug thật

Một SQL injection thực nằm trong baseline vẫn là rủi ro thật. Nó có thể được quản lý như tồn đọng theo chính sách, nhưng baseline **không thay thế** bản sửa mã, review bảo mật hay phê duyệt risk acceptance. Một finding mới không nên được thêm vào baseline chỉ để CI xanh.

## 11. Cache key khác finding fingerprint

Hai loại định danh trông giống nhau vì đều có thể dùng hash, nhưng phục vụ câu hỏi khác nhau.

**Cache key:** “Output của **phép tính X** có còn hợp lệ khi inputs hiện tại được xét không?”

**Finding fingerprint:** “Finding **Y** hôm nay có tương ứng bản ghi nào đã có trong baseline không?”

| Thay đổi | Cache key có thể cần đổi? | Finding fingerprint có thể đổi? |
|---|---|---|
| Thêm đường lỗi vào source | Có, nếu ảnh hưởng phép phân tích | Có thể tạo finding mới |
| Thêm comment làm dời line | Parse cache theo bytes có thể MISS | Fingerprint theo code context có thể vẫn match |
| Bật rule mới | Cache output rules phải thay đổi | Có thêm finding ID |
| Dependency JAR đổi behavior | Summary/callers cache cần invalidate | Finding có thể giữ hoặc đổi |
| Thay baseline file | Raw analysis cache không nhất thiết thay đổi | Matching/gate thay đổi, không cần đổi identity |
| Rename class/method | Tùy cache layer | Symbol-based fingerprint có thể đổi |
| Nâng analyzer version | Cache schema/semantics có thể đổi | Rule ID hoặc identity algorithm có thể đổi |

### 11.1. Không được dùng sai key

Dùng cache key của **cả source tree** làm finding fingerprint có thể khiến một comment bất kỳ thay đổi là tất cả findings thành “mới”.

Dùng fingerprint của một finding cũ làm **cache key của kết quả phân tích** có thể khiến analyzer tái sử dụng kết quả khi source/dependencies đã thay đổi nhưng vị trí/rule vẫn giống. Khi đó có thể bỏ sót lỗi mới.

Cùng một thuật toán SHA-256 không làm hai key đồng nghĩa: **đối tượng được hash và điều kiện hợp lệ** là yếu tố quyết định.

### 11.2. Fingerprint sai theo hai hướng

- **False non-match:** cùng bug nhưng di chuyển line/symbol, baseline nghĩ là finding mới.
- **False match:** một bug khác ở cùng file/rule bị nhận nhầm thành cũ, gate không chặn.
- **Hash collision:** hai input khác nhau có cùng digest; cần phân biệt với semantic collision do chọn identity quá thô.
- **Cross-tool collision:** Checkstyle và SpotBugs có thể dùng ID tương tự nhưng property khác nhau.

Matching nên có rule/tool namespace, phiên bản thuật toán, code context và cơ chế review phù hợp. Đừng dùng duy nhất path+line cho mọi loại finding.

## 12. Baseline, suppression và risk acceptance cũng khác nhau

| Cơ chế | Mục đích | Có thể ẩn finding? | Có sửa bug? |
|---|---|---|---|
| Cache | Dùng lại kết quả tính toán | **Không nên**; findings hợp lệ cần được trả lại | Không |
| Baseline | Nhận diện existing/new | Có thể miễn gate cho existing, nhưng nên công bố | Không |
| Suppression | Không báo/không chặn tại rule hoặc vị trí | Có, theo tool và phạm vi | Không |
| Risk acceptance | Chấp nhận residual risk đúng thẩm quyền | Không mặc nhiên, cần policy integration | Không |
| Remediation | Loại nguyên nhân lỗi | Finding có thể biến mất sau re-analysis | Có thể, nếu sửa đúng |

Một bug ở module `legacy` có thể đồng thời:

- Được phát hiện từ cache results;
- Được match với baseline như existing;
- Bị suppress trong một IDE inspection;
- Có hồ sơ chấp thuận rủi ro có thời hạn;
- Vẫn **chưa được sửa**.

Do đó cần báo cáo trạng thái **kỹ thuật**, **phân loại baseline**, **suppression** và **governance** riêng. Tên `accepted` của một nền tảng không được tự suy ra từ dấu cache HIT.

## 13. Các tình huống thay đổi và kết quả đúng

| Tình huống | Hành vi cache phù hợp | Hành vi baseline/gate phù hợp |
|---|---|---|
| Chạy lại không đổi inputs | HIT nếu entry còn hợp lệ | Vẫn nhận đủ findings; matching như trước |
| Thêm bug vào source | MISS/invalidate affected facts | Bug mới phải được kiểm tra là NEW |
| Sửa bug cũ | Recompute phần liên quan | Finding có thể không còn trong current |
| Chỉ sửa baseline file | Reuse raw analysis nếu độc lập policy | Phải re-match và tính lại gate |
| Nâng analyzer/ruleset | Invalidate cache liên quan | Dựng phép so sánh có version/migration |
| Nâng dependency JAR | Invalidate affected interprocedural results | Có thể phát sinh finding mới ở caller |
| Rename method hoặc move file | Cache tùy context | Fingerprint cần xem move/rename |
| Scanner timeout | Không cache partial như complete | Gate phải thể hiện partial/unknown |
| Cache entry corrupted | Reject, recompute | Không biến thành 0 findings |
| Restore từ branch khác | Chỉ reuse nếu key và trust policy chứng minh tương đương | Áp baseline riêng của branch đích |
| Thay suppression | Raw findings có thể reuse nếu chưa lọc | Áp lại filtering/policy |

### 13.1. Ranh giới cache quyết định dependency của key

Mô tả logic:

~~~text
analysisResult = analyze(program, toolConfig, environment)
newFindings = compare(analysisResult.findings, baseline, policy)
~~~

Cache dùng cho `analyze` **không nhất thiết** phải có baseline trong key vì baseline không thay ngữ nghĩa source/bytecode.

Nhưng nếu cache chứa **kết quả cuối cùng của quality gate**, cache key **phải** xét baseline và policy. Nếu không, đổi baseline nhưng reuse `gate=PASS` cũ là sai. Tương tự, thay suppression thresholds có thể không đòi recompute CFG nhưng phải tính lại policy outcome.

## 14. Incremental analysis dùng đồ thị phụ thuộc

Giả sử:

~~~text
Controller.handle
  -> Service.lookup
      -> Repository.find
          -> Driver.execute
~~~

Khi `Repository.find` đổi:

1. Phân tích lại code bị đổi;
2. Xác định summary `Repository.find` thay đổi về return nullness, taint hay heap effects không;
3. Nếu summary đổi, re-evaluate `Service.lookup` và callers phụ thuộc;
4. Nếu summary của `Service.lookup` đổi, re-evaluate `Controller.handle`;
5. Những units không bị ảnh hưởng có thể reuse.

### 14.1. Fixed points và vòng lặp

Một phân tích CFG thường dùng phương trình dạng:

\[
OUT[n]=F_n(IN[n])
\]

\[
IN[n]=\bigsqcup_{p\in pred(n)}OUT[p]
\]

Khi một transfer function hoặc tập predecessors đổi, cached data-flow facts của những nút liên quan cần cập nhật. Với vòng lặp, có thể phải lặp worklist tới **fixed point** mới; không chỉ cập nhật một instruction.

Trong call graph có đệ quy, các methods có thể thuộc cùng một **strongly connected component (SCC)**. Một summary đổi có thể kéo theo tính lại cả SCC, đến khi trạng thái summary ổn định.

### 14.2. Pseudocode minh họa

~~~text
changed = detectAffectedUnits(oldInputs, newInputs)
worklist = invalidate(changed, dependencyGraph)

while worklist not empty:
    unit = remove(worklist)
    newSummary = analyze(unit, currentDependencies)
    if newSummary != oldSummary(unit):
        store(newSummary)
        enqueueDependents(unit)
    else:
        markValid(unit)

currentFindings = extractFindings(validState)
gate = compareAndEvaluate(currentFindings, baseline, policy)
~~~

Thuật toán thật còn cần xử lý heap alias, dynamic call targets, context sensitivity, widening/narrowing và exceptions. Pseudocode minh họa nguyên tắc: **cache invalidation xuất phát từ phụ thuộc ngữ nghĩa**, còn baseline chỉ dùng khi đã có findings hiện tại hợp lệ.

### 14.3. Cả thêm và bớt thông tin đều quan trọng

Nếu callee trước có thể trả null, sau refactor luôn non-null, chỉ **thêm** facts mới mà không loại facts cũ có thể tiếp tục báo false positive.

Nếu callee trước non-null, giờ có thể null, không cập nhật cached caller summary có thể gây false negative.

Cơ chế incremental đúng phải hỗ trợ thay đổi làm **mở rộng hoặc thu hẹp tập trạng thái trừu tượng**, không chỉ nối kết quả theo chiều thêm mãi mãi.
## 15. Ví dụ Java chạy được: cache giữ findings, baseline chỉ đổi cách phân loại

Tạo file `CacheVsBaselineDemo.java`. Đây là **mô phỏng giáo dục**, không đọc AST/CFG hay bytecode thật. “Analyzer” nhận một chuỗi source và tìm các marker tượng trưng cho lỗi; cache được khóa bởi **source, ruleset và analyzer version**. Sau đó một baseline độc lập phân loại những finding được trả về.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class CacheVsBaselineDemo {
    private static final String ANALYZER_VERSION = "demo-v1";

    // Cache analysis results, not baseline decisions.
    private static final Map<String, List<String>> CACHE =
        new HashMap<>();
    private static int analyzerRuns;

    static String sha256(String value)
            throws NoSuchAlgorithmException {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] digest =
            md.digest(value.getBytes(StandardCharsets.UTF_8));
        StringBuilder text = new StringBuilder();

        for (byte item : digest) {
            int unsigned = item & 0xff;
            String hex = Integer.toHexString(unsigned);
            if (hex.length() == 1) {
                text.append('0');
            }
            text.append(hex);
        }
        return text.toString();
    }

    static final class Scan {
        final boolean cacheHit;
        final List<String> findings;

        Scan(boolean cacheHit, List<String> findings) {
            this.cacheHit = cacheHit;
            this.findings = findings;
        }
    }

    static Scan scan(String source, String rules)
            throws NoSuchAlgorithmException {
        // Length-prefix fields to avoid ambiguous concatenation.
        String keyMaterial =
            ANALYZER_VERSION.length() + ":" + ANALYZER_VERSION
            + rules.length() + ":" + rules
            + source.length() + ":" + source;
        String key = sha256(keyMaterial);

        List<String> previous = CACHE.get(key);
        if (previous != null) {
            return new Scan(true, previous);
        }

        analyzerRuns++;
        List<String> findings = new ArrayList<>();

        // Teaching markers, NOT actual static-analysis rules.
        if (rules.contains("SQL_RULE")
                && source.contains("RAW_SQL")) {
            findings.add("SQL_INJECTION:Repository.query");
        }
        if (rules.contains("LEAK_RULE")
                && source.contains("OPEN_WITHOUT_CLOSE")) {
            findings.add("RESOURCE_LEAK:Loader.load");
        }

        List<String> result = List.copyOf(findings);
        CACHE.put(key, result);
        return new Scan(false, result);
    }

    static void report(String label, String source,
            String rules, Set<String> baseline)
            throws NoSuchAlgorithmException {
        Scan result = scan(source, rules);
        int existing = 0;
        int fresh = 0;

        for (String finding : result.findings) {
            if (baseline.contains(finding)) {
                existing++;
            } else {
                fresh++;
            }
        }

        System.out.printf(
            "%s | cache=%s | total=%d | existing=%d"
                + " | new=%d | analyzerRuns=%d%n",
            label,
            result.cacheHit ? "HIT" : "MISS",
            result.findings.size(),
            existing,
            fresh,
            analyzerRuns);
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {
        String rules = "SQL_RULE,LEAK_RULE";
        String sourceV1 = "RAW_SQL";
        String sourceV2 = "RAW_SQL OPEN_WITHOUT_CLOSE";

        Set<String> baseline = new HashSet<>(
            Set.of("SQL_INJECTION:Repository.query"));

        report("v1-first", sourceV1, rules, baseline);
        report("v1-repeat", sourceV1, rules, baseline);
        report("v2-new-bug", sourceV2, rules, baseline);

        // Deliberately show what baseline expansion does.
        // NOT a recommendation to bypass a new finding!
        baseline.add("RESOURCE_LEAK:Loader.load");
        report("v2-baseline-changed",
            sourceV2, rules, baseline);

        report("v2-rules-changed",
            sourceV2, "SQL_RULE", baseline);
    }
}
~~~

Biên dịch và chạy bằng JDK 11+:

~~~bash
javac CacheVsBaselineDemo.java
java CacheVsBaselineDemo
~~~

Kết quả dự kiến:

~~~text
v1-first | cache=MISS | total=1 | existing=1 | new=0 | analyzerRuns=1
v1-repeat | cache=HIT | total=1 | existing=1 | new=0 | analyzerRuns=1
v2-new-bug | cache=MISS | total=2 | existing=1 | new=1 | analyzerRuns=2
v2-baseline-changed | cache=HIT | total=2 | existing=2 | new=0 | analyzerRuns=2
v2-rules-changed | cache=MISS | total=1 | existing=1 | new=0 | analyzerRuns=3
~~~

### 15.1. Đọc từng hàng

**Hàng 1:** source v1 chưa có trong cache → analyzer chạy, trả 1 finding; finding ấy khớp baseline.

**Hàng 2:** source, ruleset và version không đổi → cache HIT. **Finding vẫn có mặt**; chỉ `analyzerRuns` không tăng.

**Hàng 3:** thêm marker `OPEN_WITHOUT_CLOSE` → key mới, cache MISS; có 2 findings và 1 finding NEW.

**Hàng 4:** giữ nguyên source/rules nhưng thêm identity resource leak vào baseline → cache HIT vẫn trả **đủ 2 findings**; new count chuyển từ 1 xuống 0 do **thay chính sách**, không phải vì code an toàn hơn. Đây là thao tác cố tình minh họa, **không phải khuyến nghị tự baseline lỗi mới để qua CI**.

**Hàng 5:** thay ruleset chỉ còn SQL_RULE → key khác, cache MISS; số finding thay đổi vì **scope rule**, không phải vì resource leak runtime biến mất.

### 15.2. Giới hạn của ví dụ

- Rule giả chỉ tìm chuỗi, không phân tích CFG, call graph, abstract interpretation, nullness hoặc taint thật.
- Key chỉ chứa đầu vào mà rule giả sử dụng; một analyzer Java thật cần classpath, JDK, dependency versions, summaries và các cấu hình có ảnh hưởng.
- Finding identity cố định theo marker có thể đụng độ khi một rule báo nhiều lần; không dùng làm fingerprint production.
- Cache là in-memory map, không có serialization, expiration, concurrency control hay remote integrity.
- Baseline update ở main method **chỉ để minh họa sự độc lập** giữa kết quả phân tích và gate.
- Thêm `@SuppressWarnings` hoặc một baseline không thay đổi runtime logic của đoạn code có lỗi.

## 16. CI task graph: phân chia analysis và policy

~~~mermaid
flowchart TD
    S["Java source / bytecode / dependencies"] --> A["Static analysis task"]
    C["Analysis cache"] <--> A
    A --> R["Raw structured findings"]
    R --> N["Normalize with provenance"]
    N --> P["Match baseline"]
    B["Versioned baseline"] --> P
    P --> G["Quality gate"]
    X["Suppression and policy config"] --> G
    G --> O["PASS / FAIL / INCOMPLETE"]
    R --> H["Human-readable report artifact"]
~~~

Nên tách:

1. **Analysis:** compute/reuse facts và findings có giá trị.
2. **Report normalization:** giữ tool identity, rule IDs, location và version.
3. **Baseline comparison:** existing/new/missing identities.
4. **Policy:** severity thresholds, approved exceptions và completeness requirements.
5. **Publishing:** raw reports và view phục vụ người review.

Nếu `analyze` được cache, CI vẫn phải **phục hồi report**. Nếu `evaluatePolicy` được cache, key của nó **phải** gồm baseline/policy và tất cả input ảnh hưởng quyết định. Một cache hit không được tự đồng nghĩa PASS.

## 17. Gradle/Maven và cache ở cấp task

### 17.1. Gradle build cache khác analyzer memoization

Một Gradle task có thể dùng lại outputs từ build cache nếu plugin/task có cơ chế tracking inputs/outputs và cacheability phù hợp. Nó khác với việc engine phân tích giữ **method summaries** nội bộ.

Sơ đồ ý tưởng:

~~~text
compileJava
    -> bytecodeAnalysis
        -> structured-report.xml
            -> evaluatePolicy
~~~

- Cache `compileJava` có thể phục hồi `.class` tương ứng.
- Cache `bytecodeAnalysis` có thể phục hồi report findings cho các inputs phù hợp.
- `evaluatePolicy` phải xét lại baseline nếu baseline thay đổi, dù report analyzer từ cache.

Không mặc định mọi analyzer task đều cacheable hoặc mọi plugin có cache key đúng cho mọi custom config. Cần kiểm tra **task inputs/outputs, plugin version và build cache semantics**.

### 17.2. Maven và các tầng cache khác nhau

Trong Maven và CI có thể cùng tồn tại:

- **Dependency cache:** tránh tải lại JAR.
- **Compiler/incremental output:** tránh biên dịch lại khi inputs hợp lệ.
- **Analyzer cache:** tránh tính lại CFG/facts/findings.
- **Finding baseline:** nhận diện vấn đề cũ.
- **Risk acceptance records:** quản trị ngoại lệ theo thẩm quyền.

Một build nhanh do dependencies đã tải sẵn **không đồng nghĩa** phân tích tĩnh đã được tối ưu hoặc baseline đang có hiệu lực.

### 17.3. Chỉ có báo cáo cũ không chứng minh task đã được cache hợp lệ

Nếu report `build/reports/spotbugs/main.xml` tồn tại từ lần chạy trước nhưng bytecode task bị skip do compilation fail, CI không được coi file ấy là **kết quả mới**. Reuse hợp lệ đòi provenance và matching input; file tồn tại đơn thuần không phải bằng chứng.

## 18. An toàn, trust và cache giữa các branches

Cache local, remote build cache và object store có thể giúp CI nhanh hơn, nhưng cần cân nhắc:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| **Provenance** | Entry được tạo từ inputs, tool version, commit nào? |
| **Integrity** | Entry có checksum/validation để phát hiện hỏng hoặc thay thế? |
| **Isolation** | PR không tin cậy có thể ghi đè cache của protected branch? |
| **Confidentiality** | Cache chứa source snippets, findings hoặc internal APIs nhạy cảm? |
| **Serialization version** | Engine mới có hiểu cached facts cũ không? |
| **Lifetime/eviction** | Cache miss dẫn tới recompute hay thành empty result? |
| **Partial execution** | Kết quả timeout có bị lưu như COMPLETE không? |
| **Cross-platform** | JDK/OS/toolchain khác có làm kết quả thay đổi? |
| **Output identity** | Report restore có đúng artifact và configuration không? |
| **Access control** | Ai có quyền publish/restore entries ảnh hưởng gate? |

### 18.1. Cache poisoning

Nếu một nguồn không tin cậy có thể chèn cached report giả với `findings=[]`, và CI tin mà không xác minh key/binding/provenance, pipeline có thể PASS sai. Cần phân biệt **hit về mặt lưu trữ** với **hit hợp lệ về mặt ngữ nghĩa và an toàn**.

### 18.2. Baseline cũng cần kiểm soát quyền

Một developer có thể tự thêm bug mới vào baseline để thay đổi `new=1` thành `new=0`. Việc đó không cần hack cache, chỉ cần quyền sửa baseline không được review. Vì thế:

- Cache cần **integrity, trust và invalidation**.
- Baseline cần **version control, review, audit và policy update permissions**.

Đây là hai bề mặt rủi ro khác nhau dù đều có thể làm dashboard CI trông “xanh” không chính đáng.

## 19. Tính toán lợi ích hiệu năng mà không đánh đổi bảo đảm

Một cách đo cơ bản:

\[
HitRate=\frac{CacheHits}{CacheHits+CacheMisses}
\]

Nhưng **hit rate cao không đồng nghĩa pipeline nhanh hoặc đúng**:

- Nếu task hit rất rẻ vốn đã chiếm ít thời gian, lợi ích tổng nhỏ.
- Nếu invalidation quá thô, hit rate thấp nhưng kết quả vẫn đúng.
- Nếu cache key thiếu dependency, hit rate cao giả tạo có thể dẫn đến lỗi.
- Nếu cache restore/deserialize đắt, chưa chắc nhanh hơn recompute.
- Nếu baseline matching tốn ít thời gian, cache nó có thể không đáng đổi complexity.

### 19.1. Số liệu nên đo

| Chỉ số | Giúp hiểu gì |
|---|---|
| Parse cache hit/miss | Có tránh được chi phí parse? |
| Summary cache hit/miss | Có reuse interprocedural facts? |
| Re-analyzed methods | Phạm vi invalidation thực tế |
| Recomputed SCCs | Chi phí do recursion/fixed points |
| Cache restore time | Phí I/O và deserialization |
| Analysis CPU/wall time | Hiệu năng thực |
| Current findings | Số cảnh báo được trả về |
| Baseline matched/new | Trạng thái policy |
| Tool status | Complete, partial, failed, skipped |
| Cross-run consistency | Findings có ổn định ở full scan đối chứng? |

### 19.2. Phân biệt tối ưu performance và “tối ưu số cảnh báo”

Giảm **CPU time** từ 10 phút xuống 2 phút bằng cache hợp lệ là tối ưu hiệu năng. Giảm **findings hiển thị** từ 100 xuống 0 bằng baseline/suppression không giúp analyzer nhanh hơn và không chứng minh code an toàn hơn.

Một dashboard đáng tin phải có cả nhóm **performance metrics** và nhóm **code-quality/risk metrics**, không đặt chúng chung dưới một chỉ số “optimization success” mơ hồ.
## 20. Cách phát hiện cache invalidation thiếu

Một cache có vẻ hoạt động hiệu quả khi báo `HIT` nhiều, nhưng **độ đúng của reuse** phải được kiểm tra bằng những thay đổi có kiểm soát.

### 20.1. Test callee thay đổi, caller giữ nguyên

Giả sử:

~~~java
final class Provider {
    static String get() {
        return "ok";
    }
}

final class Client {
    static int length() {
        return Provider.get().length();
    }
}
~~~

Bước kiểm thử:

1. Chạy full analysis, lưu findings và summary.
2. Thay `Provider.get()` để có thể trả `null`, **không sửa `Client`**.
3. Chạy incremental analysis bằng cache cũ.
4. Chạy một lần full analysis độc lập trên cùng code/config.
5. So findings ở `Client.length()` và trạng thái nullness.
6. Nếu incremental không phát hiện khả năng mới mà full scan có, kiểm tra **dependency tracking/invalidation** trước khi đổ lỗi rule nullness.

### 20.2. Test library model đổi

Một taint summary cũ giả định API `sanitize` làm sạch dữ liệu cho SQL context. Sau đó security policy/model xác định API ấy **không bảo đảm an toàn trong context mới**.

Ngay cả khi Java source không đổi, cached source-to-sink facts có thể không còn hợp lệ. Rule/model version cần tham gia dependency của cache, hoặc pipeline phải chủ động invalidate.

### 20.3. Test false-positive stale

1. Code ban đầu có null dereference thật.
2. Scan và cache warning.
3. Thêm guard null.
4. Incremental scan vẫn trả warning cũ.
5. Full scan mới không báo.

Đây có thể là false positive do **stale result**, khác với false positive do path-insensitive CFG join. Cách sửa nằm ở **cache invalidation**, không phải suppress warning hay tăng path sensitivity.

## 21. Baseline matching phải hoạt động độc lập với cache

Một test quan trọng là **thay baseline mà không thay source**.

Giả sử current findings:

~~~text
A: NULL_DEREF at Service.process
B: RESOURCE_LEAK at Loader.read
~~~

Baseline v1:

~~~text
A
~~~

Kết quả:

~~~text
Current total: 2
Baseline matched: 1
New: 1
~~~

Baseline v2 thêm `B`:

~~~text
A
B
~~~

Kết quả mới:

~~~text
Current total: 2
Baseline matched: 2
New: 0
~~~

Điều phải đúng:

- Nếu raw analysis cache còn hợp lệ, **analyzer không cần recompute**.
- **Gate matching phải chạy lại** vì baseline đổi.
- Report vẫn chứa **cả A và B**.
- CI phải kiểm soát **ai có quyền thay baseline**, đặc biệt khi B là lỗi thật mới.
- Không gọi `new=0` là “đã sửa resource leak”.

### 21.1. Baseline không phải nơi lưu mọi cache output

Có tool lưu baseline ở file XML/JSON/SARIF-like format có cấu trúc tương tự findings. Vì cả hai cùng là file, dễ bị nhầm rằng “baseline chính là cache”.

Phân biệt bằng hành vi:

- Nếu xóa cache, analyzer **phải có khả năng tính lại** cùng findings từ inputs.
- Nếu xóa baseline, analyzer vẫn **có thể chạy và phát hiện lỗi**, chỉ chính sách new/existing thay đổi hoặc thiếu mốc so sánh.
- Nếu sửa source, cache có thể không hợp lệ.
- Nếu sửa baseline, code và facts không thay đổi.

Một file có tên `baseline.xml` không tự xác định semantics; cần xem công cụ dùng file ấy làm **mốc findings**, **suppressions**, hay **cache database**. Tên file là gợi ý, **hợp đồng sử dụng mới là quyết định**.

## 22. Full scan đối chứng và tính tái lập

Tối ưu incremental cần một cơ chế định kỳ hoặc theo sự kiện để kiểm chứng với **full reanalysis không dùng cache tính toán** trên cùng input.

### 22.1. Quy trình kiểm chứng

~~~text
Input:
    same source commit
    same dependency resolution
    same JDK and toolchain
    same ruleset and library models
    same analysis scope
    same configured budgets

Run A:
    incremental analysis with cache

Run B:
    full analysis with computation cache disabled/invalidated

Compare:
    normalized raw findings
    analysis completion statuses
    evidence paths and severity
    affected method summaries if exposed
~~~

Nếu công cụ có nondeterministic scheduling hoặc heuristic/resource budgets, output có thể khác ở những trường không ảnh hưởng semantics. Cần phân biệt **khác định dạng/ordering** với **khác khả năng phát hiện lỗi**; không tự so text report byte-by-byte rồi kết luận incremental sai.

### 22.2. Khi nào nên có full scan?

Một số điểm kiểm tra hữu ích:

- Trước release quan trọng;
- Sau nâng analyzer/toolchain/JDK;
- Sau đổi lớn về dependencies, generated code hoặc module graph;
- Sau sửa abstract-domain settings, taint models hoặc source/sink contracts;
- Khi cache hit rate bất thường;
- Khi có dấu hiệu missing warnings hoặc reports stale;
- Định kỳ theo chính sách và chi phí tính toán.

Không cần mặc định mọi PR phải full scan nếu incremental mode có bảo đảm tốt và quy trình vận hành phù hợp. Nhưng không được **khẳng định soundness** của cache chỉ vì tốc độ tốt.

## 23. Các kiểu false positive/false negative cần phân loại

| Hiện tượng | Nguyên nhân gần | Hướng điều tra |
|---|---|---|
| Warning còn dù bug đã sửa | Cached result/report stale | Key, task outputs, commit/artifact |
| Bug mới không được báo sau callee change | Thiếu invalidation liên phương thức | Dependency graph, summaries, classpath |
| Không báo lỗi vì rule bị tắt | Ruleset thay đổi | Rule configuration, exclusions |
| 0 new vì baseline bị mở rộng | Policy matching | Audit thay đổi baseline, approval |
| Warning mới bị match nhầm finding cũ | Fingerprint quá thô | Rule, symbol, path, context |
| Warning cũ bị coi mới | Fingerprint nhạy line/refactor | Matching/version migration |
| Một trace taint sai vì alias | Heap abstraction quá thô | Points-to và context sensitivity |
| Một trace sai do join | Mất correlation giữa nhánh | Path sensitivity, SMT/relational domain |
| Không nhận sink JDBC | Thiếu source/sink summary | Library model, scope |
| Tool không trả report do timeout | Incomplete analysis | Execution status, gate behavior |
| Cache từ branch không tin cậy | Poisoned/incorrect entry | Integrity, provenance, isolation |
| Baseline chứa lỗi bảo mật thật | Nợ kỹ thuật chưa xử lý | Remediation/risk policy; không giả FP |

**Một thông báo false positive từ scanner không đủ để xác định root cause.** Trước tiên phải xác minh artifact/source version và tính hợp lệ cache, rồi mới đánh giá ngữ nghĩa CFG/abstract interpretation và feasibility của trace.

### 23.1. Zero warnings có ba cách hiểu rất khác

~~~text
A. Analyzer completed, no findings in current scope.
B. Analyzer returned findings, baseline matched all, 0 NEW.
C. Analyzer did not run and pipeline displayed 0.
~~~

- **A** là một kết quả âm tính trong scope/ruleset, không phải chứng minh tổng quát.
- **B** là kết quả phân loại tồn đọng; mọi findings hiện tại vẫn phải được công bố.
- **C** là lỗi báo cáo hoặc trạng thái incomplete; tuyệt đối không nên coi là clean scan.

Cache hợp lệ có thể khiến engine không chạy lại nhưng vẫn tạo kết quả **A hoặc B** dựa trên findings được phục hồi. Vì vậy luôn cần **cache validity và scan completeness metadata**.

## 24. Mẫu báo cáo CI minh bạch

~~~yaml
analysis:
  commit: "<actual-commit>"
  tool:
    name: "ExampleStaticAnalyzer"
    version: "<actual-tool-version>"
    ruleset_digest: "<actual-digest>"
  inputs:
    jdk: "<actual-jdk>"
    source_or_artifact_digest: "<actual-digest>"
    dependency_lock_digest: "<actual-digest>"
    modules_scanned:
      - web
      - service
      - persistence
    excluded_modules: []
  execution:
    status: "COMPLETE"
    computation_cache:
      enabled: true
      cache_key_version: "example-k2"
      valid_hits: 140
      misses: 8
      invalid_entries: 0
      restored_findings: 12
  findings:
    current_total: 15
    baseline_reference: "<baseline-version>"
    existing: 12
    new: 3
    suppressed: "<verified-count>"
  quality_gate:
    status: "FAIL"
    reason: "New finding exceeds policy"
  proof_of_total_safety: false
~~~

**Đây là schema và số liệu minh họa**, không phải report chính thức của một công cụ. Đặc biệt:

- `valid_hits` phải là **hit đã xác minh** theo định nghĩa của engine, không chỉ request tìm thấy object.
- `restored_findings` là số warnings được phục hồi; không liên quan trực tiếp số existing baseline.
- `current_total` là tổng sau những bước lọc theo schema được định nghĩa; cần ghi rõ phương pháp đếm.
- `suppressed` chỉ tính được nếu tool cung cấp dữ liệu.
- `COMPLETE` không được ghi khi scanner timeout hoặc có phạm vi chưa quét.
- `proof_of_total_safety: false` nhắc rằng gate không chứng minh an toàn tuyệt đối.

### 24.1. Giữ performance metrics và policy metrics riêng

Một báo cáo tốt thể hiện hai nhóm:

**Hiệu năng phân tích:** hit/miss, invalidated units, re-analyzed methods, wall time, memory và cache restore cost.

**Chất lượng/rủi ro:** current findings, new/existing, suppressed, accepted risk, expired approvals, scan completeness và quality gate.

Không trộn “cache hit rate 95%” với “95% warnings được xử lý”. Chúng đo hai đại lượng khác nhau.

## 25. Checklist thiết kế và xử lý sự cố

Khi một CI job Java dùng incremental static analysis cùng baseline, hãy kiểm tra:

1. **Đầu vào engine:** source, `.class`/JAR, classpath, source sets, generated code nào?
2. **Cache scope:** AST, CFG/IR, summary, call graph, findings hay toàn task?
3. **Key completeness:** source bytes, dependencies, JDK, tool/ruleset, library models, sensitivity settings đã đủ?
4. **Invalidation:** callee change có lan tới affected callers không?
5. **Fixed points:** vòng lặp/recursive SCCs được tính lại đúng không?
6. **Partial cache:** timeout/corruption có bị hiểu như entry COMPLETE không?
7. **Cross-branch security:** cache entries có provenance/integrity và quyền ghi phù hợp?
8. **Output restoration:** cache HIT có phục hồi findings/report đầy đủ?
9. **Cache metrics:** hit/miss và thời gian thực có được đo, không chỉ log “up-to-date”?
10. **Baseline reference:** dùng baseline của branch/release nào?
11. **Fingerprint:** matching có rule/tool namespace và review khi rename/refactor không?
12. **New findings:** finding mới có bị tự baseline hoặc suppress không?
13. **Gate dependency:** thay baseline/policy có kích hoạt đánh giá lại?
14. **Suppression:** có làm ẩn findings thật mà không có lý do không?
15. **Risk acceptance:** có approval thực, phạm vi, owner, expiry nếu cần?
16. **Completeness:** scan có thật sự hoàn thành trên modules và ruleset yêu cầu?
17. **Compare full scan:** có đối chứng khi nâng engine hoặc có nghi vấn false negative?
18. **Report wording:** có phân biệt “0 new”, “0 total”, “cached”, “not run” và “SAFE for P” không?

## 26. Bài tập thực hành

### Bài 1 — Cache HIT và warning

Một scanner đã phân tích project và tìm 7 warnings. Hôm sau không đổi bất kỳ input nào ảnh hưởng kết quả; scanner khôi phục cache hợp lệ.

**Hỏi:** Kết quả nên có bao nhiêu warnings? Có thể ghi “không phát warning vì cache hit” không?

### Bài 2 — Baseline match

Current findings gồm A, B và C. Baseline chỉ chứa A và B.

**Hỏi:** Có bao nhiêu existing và new? Việc cache MISS hay HIT có thay số new không nếu current results giống hệt nhau?

### Bài 3 — Callee đổi, caller không đổi

~~~java
static String fetch() { return "ok"; }
static int use() { return fetch().length(); }
~~~

Sau khi `fetch` có thêm đường trả null, code `use` giữ nguyên.

**Hỏi:** Vì sao cache keyed chỉ bởi source `use` có thể gây false negative?

### Bài 4 — Cache key thiếu ruleset

Team bật thêm rule `RESOURCE_LEAK` nhưng source không đổi. Cache finding results chỉ keyed theo file content.

**Hỏi:** Hậu quả và cách sửa?

### Bài 5 — Baseline update

Một PR thêm bug mới B. CI thấy B là NEW. Tác giả thêm fingerprint B vào baseline, không sửa code.

**Hỏi:** Finding B có biến mất khỏi phân tích không? Số new có thể đổi như thế nào? Đây có phải fix không?

### Bài 6 — Refactor dời dòng

Một warning cũ ở dòng 15 chuyển xuống dòng 30 vì thêm comment. Cache parse source MISS, nhưng finding vẫn là cùng lỗi.

**Hỏi:** Fingerprint chỉ bằng file+line sẽ làm gì? Điều này có nghĩa cache MISS làm bug mới phát sinh không?

### Bài 7 — Resource đã sửa nhưng warning vẫn còn

Developer thêm `try-with-resources`, nhưng bytecode scanner vẫn báo leak. Report chứa build ID cũ.

**Hỏi:** Nên kiểm tra gì trước khi gọi false positive của rule?

### Bài 8 — JDK upgrade

Source không đổi, nhưng JDK nâng version. Cache key chỉ hash `.java`.

**Hỏi:** Có thể reuse mọi summary/bytecode result không? Những yếu tố nào có thể đổi?

### Bài 9 — Thay baseline mà không thay analyzer input

Raw findings đã cache hợp lệ. Baseline bị cập nhật có review.

**Hỏi:** Cần chạy lại CFG/taint solver không? Thành phần nào bắt buộc phải tính lại?

### Bài 10 — Cache corrupted

CI khôi phục một object cache có checksum sai, rồi trả mảng findings rỗng và PASS.

**Hỏi:** Sai ở đâu? Nên xử lý thế nào?

### Bài 11 — Vòng lặp và fixed point

Phân tích data-flow tính reaching definitions trên CFG có vòng lặp. Một transfer function trong loop đổi.

**Hỏi:** Có thể chỉ thay fact của node ấy, giữ mọi successor cached states mà không tính tiếp không?

### Bài 12 — Library taint model thay đổi

Một API trước được coi là sanitizer cho SQL, sau được xác định không bảo đảm context đó.

**Hỏi:** Có cần invalidate cached taint summaries không dù source không đổi?

### Bài 13 — Dữ liệu từ branch khác

Protected branch lấy cache từ một PR không tin cậy có quyền ghi entries của protected namespace.

**Hỏi:** Rủi ro gì và kiểm soát gì cần đặt?

### Bài 14 — Thống kê lẫn lộn

Một dashboard ghi “optimization 97%” nhưng thực ra 97% findings được baseline, trong khi cache hit rate chỉ 30%.

**Hỏi:** Vì sao thông điệp sai? Nên đặt hai nhãn nào?

### Bài 15 — Full scan đối chứng

Incremental scanner sau thay đổi dependency không báo SQL injection, nhưng full scanner cùng config tìm trace source-to-sink.

**Hỏi:** Những nguyên nhân nào cần điều tra trước? Có nên tắt rule để báo cáo nhất quán không?

### Bài 16 — Tool không chạy

CI skip scanner vì thiếu `.class`, nhưng policy report nói `0 new findings, PASS`.

**Hỏi:** Đây là cache HIT, baseline clean hay scan incomplete? Cách ghi nào đúng?

### Bài 17 — Invalidation quá rộng

Mỗi khi sửa comment ở một module, engine phân tích lại toàn bộ repository dù code semantics không đổi.

**Hỏi:** Có làm sai kết quả không? Vấn đề tối ưu ở đâu, và cách tinh chỉnh cần bảo đảm gì?

### Bài 18 — Đọc Java demo

Trong `CacheVsBaselineDemo`, vì sao `v2-baseline-changed` báo cache HIT nhưng new từ 1 giảm về 0? Vì sao `v2-rules-changed` lại cache MISS?

### Bài 19 — Tình huống risk accepted

Một SQL injection thật đã có trong baseline và được chấp thuận rủi ro tạm thời theo đúng quy trình. Thời hạn approval đã hết, nhưng analyzer cache vẫn HIT.

**Hỏi:** Cache HIT có cho phép quality gate tiếp tục PASS không? Cần thay đổi gì?

### Bài 20 — Thiết kế bộ test

Hãy đề xuất ít nhất **sáu** ca hồi quy để kiểm chứng cache tính toán, baseline matching và quality gate hoạt động đúng trên một Java project nhiều module.

## 27. Gợi ý lời giải

**Bài 1.** Vẫn có 7 warnings trong kết quả được phục hồi. Cache HIT chỉ bỏ tính lại, không được bỏ findings. Cần ghi cache status và completeness riêng.

**Bài 2.** A/B existing = 2, C new = 1. Nếu current findings và baseline giống nhau, cache HIT/MISS không thay phép so.

**Bài 3.** Callee return summary đổi mà caller source không đổi. Key chỉ dựa caller source sẽ reuse non-null conclusion cũ, không báo dereference thật. Cần dependency invalidation.

**Bài 4.** Kết quả cũ không có resource rule, có thể bỏ sót finding thật. Key của result cache phải xét ruleset/tool version hoặc invalidate khi rule set đổi.

**Bài 5.** B vẫn nằm trong current findings. New count có thể giảm từ 1 xuống 0 do matching, nhưng code/rủi ro không đổi. Đây không phải fix và cần review theo policy.

**Bài 6.** Fingerprint file+line có thể coi lỗi cũ là mới; không có liên hệ nhân quả rằng cache MISS tạo bug mới. Cần matching theo code context/symbol/rule và review.

**Bài 7.** Đối chiếu compiled JAR, commit, tool task wiring, cache keys và report provenance. Có thể scanner đã phân tích bytecode cũ, không phải FP do data-flow engine.

**Bài 8.** Không mặc định. Compiler APIs, bytecode target, annotation processing, library semantics và tool compatibility có thể đổi. Key/invalidation phải bao phủ các yếu tố ảnh hưởng.

**Bài 9.** Không cần recompute analysis nếu raw facts/findings hợp lệ và policy tách riêng. Phải tính lại baseline matching, suppressions/gate theo inputs mới.

**Bài 10.** Cache object không hợp lệ phải reject và re-analyze hoặc FAIL/BLOCKED theo policy, không tự coi empty findings. Cần integrity validation và audit.

**Bài 11.** Không. Successors phụ thuộc transfer output, vòng lặp còn đòi fixed point. Cần worklist và lan truyền tới các nodes bị ảnh hưởng.

**Bài 12.** Có. Taint model ảnh hưởng semantics của summary; cache phải xét model version/digest và recompute affected facts.

**Bài 13.** Cache poisoning có thể tạo results giả hoặc làm thiếu findings. Cần isolation, quyền ghi, provenance, content/key integrity và namespace policies.

**Bài 14.** Baseline-match rate là tỷ lệ vấn đề đã biết theo thời gian; cache hit rate là tỷ lệ tái sử dụng tính toán. Nên ghi rõ `cache_hit_rate=30%`, `baseline_matched_rate=97%` với các định nghĩa mẫu số.

**Bài 15.** Kiểm tra dependency invalidation, callee summaries, call graph, classpath/library model, exact input artifacts và scope; chạy đối chứng đồng nhất. Không tắt rule để che sự khác biệt.

**Bài 16.** Scan incomplete/blocked vì thiếu input, không phải hit hợp lệ hay baseline clean. Ghi `BYTECODE_SCAN_NOT_RUN` và xử lý gate theo quy định.

**Bài 17.** Có thể vẫn sound nhưng lãng phí thời gian. Có thể tinh chỉnh dependency graph, semantic hashing hoặc summary equivalence nếu chứng minh không bỏ qua thay đổi liên quan.

**Bài 18.** Baseline thêm finding thứ hai nên classification NEW→EXISTING trong khi raw source/rules giống, cache HIT. Đổi ruleset thay cache key, nên MISS và analysis được tính lại.

**Bài 19.** Không. Cache HIT chỉ chứng nhận reuse hợp lệ, không kéo dài approval đã hết hạn. Gate phải đọc trạng thái risk acceptance hiện tại và áp lại policy.

**Bài 20.** Ví dụ: (1) chạy lại không đổi inputs → cache HIT, findings giữ nguyên; (2) thêm bug mới → invalidate, NEW; (3) sửa bug cũ → recompute, finding mất sau xác minh; (4) callee thay đổi, caller không đổi → warning cập nhật; (5) đổi ruleset/JDK/library model → cache invalidation phù hợp; (6) đổi baseline → re-match nhưng reuse raw findings; (7) cache bị hỏng → reject, không PASS rỗng; (8) scanner timeout → UNKNOWN; (9) dời dòng → identity matching có review; (10) full scan đối chứng với incremental.

## 28. Tổng kết

- **Cache tính toán** tái sử dụng kết quả tính AST, CFG, data flow, summaries hoặc findings khi mọi dependencies liên quan không đổi.
- **Baseline findings** phân biệt **existing** với **new** để kiểm soát tồn đọng; nó không làm scanner nhanh hơn một cách trực tiếp và không sửa bug.
- **Cache key** biểu diễn điều kiện hợp lệ của phép tính; **finding fingerprint** biểu diễn identity của một warning qua các lần quét. Không được dùng thay thế nhau.
- **Cache HIT đúng vẫn trả findings đầy đủ**; **baseline MATCH đúng chỉ đổi phân loại/gate**, không biến finding thành an toàn.
- **Incremental analysis** cần theo dõi source, dependencies, library models, compiler/JDK, rule config, call graph và các summary dependencies. Thay callee có thể buộc phân tích lại caller không đổi source.
- **Fixed points và recursive SCCs** có thể cần recomputation để phản ánh cả thêm và bớt trạng thái trừu tượng.
- **Cache stale** có thể gây false positive hoặc false negative; **baseline matching sai** có thể làm CI nhận nhầm bug mới là cũ.
- **Suppression và risk acceptance** là các cơ chế quản trị khác, không thể suy ra từ cache/baseline.
- **Chứng minh đúng cache** đòi cache key/provenance, invalidation, integrity và kiểm tra đối chứng full scan khi phù hợp.
- Trong **IDE, Gradle/Maven và CI**, phải công bố hai nhóm số liệu riêng: performance của analyzer và trạng thái findings/policy, đồng thời phân biệt scan COMPLETE, HIT, MISS, SKIPPED và UNKNOWN.

**Câu hỏi then chốt:** “Kết quả phân tích này được tái sử dụng vì **đầu vào và phụ thuộc còn tương đương**, hay finding này được bỏ qua trong gate vì **đã có trong danh sách tồn đọng**? Hai lý do ấy không được đánh đồng khi đánh giá an toàn của mã Java.”






