# Cache và điều kiện vô hiệu hóa khi nguồn, dependency hoặc cấu hình đổi

> **Bối cảnh:** Bài thuộc chương **Tối ưu phân tích** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giúp hiểu phân tích tĩnh mã nguồn và bytecode Java, từ CFG, luồng dữ liệu, diễn giải trừu tượng đến phát hiện lỗi và nguy cơ bảo mật; đồng thời rèn kỹ năng đọc cảnh báo, nhận diện false positive và tích hợp analyzer vào IDE, build, CI. Bài này giải thích cách dùng **cache và incremental analysis** để giảm thời gian quét, đồng thời bảo đảm kết quả cũ chỉ được tái sử dụng khi những đầu vào có thể ảnh hưởng tới kết quả vẫn tương đương.

**Nguyên tắc cốt lõi:** Cache là cách tái sử dụng kết quả đã tính, không phải cơ chế tự bảo đảm kết quả đúng. Cache key thiếu dependency, rule, compiler semantics hoặc cấu hình có thể khiến analyzer dùng **bằng chứng của phiên bản cũ cho chương trình mới**, gây false positive, false negative hoặc kết luận không còn áp dụng cho artifact hiện tại.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **build cache**, **analysis cache**, **intermediate cache**, **finding/report cache** và **server-side issue database**.
2. Mô tả kết quả phân tích như một hàm của source, dependency, tool, rule, config, model, Java target và môi trường.
3. Xây cache key có tính đến **nội dung** và **ngữ nghĩa** của các đầu vào ảnh hưởng.
4. Xác định khi nào thay đổi source, dependency, classpath, JDK, rule pack, custom model, generated code hoặc build config cần invalidate kết quả.
5. Giải thích khác biệt giữa **file-level invalidation**, **method-summary invalidation**, **module-level invalidation** và **whole-program invalidation**.
6. Hiểu vì sao thay đổi ở callee hoặc thư viện có thể làm kết quả của caller không còn hợp lệ.
7. Phân biệt cache miss an toàn (phân tích lại) với cache hit sai (dùng lại kết quả cũ).
8. Thiết kế kiểm thử để phát hiện stale cache, race condition, cache poisoning và sai lệch giữa local/CI.
9. Kết hợp cache với Maven, Gradle, IDE và CI mà vẫn giữ provenance và trạng thái scan đầy đủ.
10. Đánh giá khi nào incremental scan đủ dùng, khi nào cần full scan hoặc deep scan.

## 2. Vì sao cần cache cho phân tích tĩnh?

Một dự án Java có thể có hàng nghìn class và dependency. Phân tích liên phương thức, dựng call graph, points-to, taint propagation hoặc symbolic execution có thể tốn thời gian và bộ nhớ.

Nếu một commit chỉ sửa một file nhỏ, việc phân tích lại toàn bộ chương trình có thể lãng phí. Cache cho phép tái sử dụng kết quả trung gian hoặc kết quả cuối của phần không bị ảnh hưởng.

```text
Commit A:
  UserController.java
  UserService.java
  UserRepository.java
  PaymentService.java
  ReportService.java

Analysis A:
  summaries for 5 modules
  findings for 5 modules

Commit B:
  only ReportService.java changed

Potential reuse:
  UserController/UserService/UserRepository/PaymentService
  only if analysis dependencies and global assumptions remain valid

Recompute:
  ReportService and affected callers/dependents
```

Từ “potential” rất quan trọng: chỉ biết file không đổi chưa đủ để khẳng định summary của nó vẫn đúng. Nó có thể phụ thuộc method khác, type hierarchy, annotation, dependency hoặc rule/config đã thay đổi.

### 2.1. Cache mang lại lợi ích gì?

- Giảm thời gian phân tích lặp lại;
- Giảm CPU, memory và chi phí hạ tầng CI;
- Tăng tốc feedback trong IDE và pull request;
- Cho phép giữ summary liên phương thức giữa các lần chạy;
- Tránh tính lại kết quả không đổi trong build graph lớn;
- Hỗ trợ incremental analysis khi dự án có thay đổi nhỏ.

### 2.2. Cache tạo thêm rủi ro gì?

- Tái sử dụng finding đã lỗi thời;
- Bỏ sót finding mới vì cache key không phản ánh dependency/config thay đổi;
- Báo finding cũ sau khi bug đã được sửa;
- Kết quả local và CI khác nhau do cache namespace/key khác;
- Dùng artifact cache từ nhánh hoặc workspace không đáng tin;
- Không biết scan đã dùng dữ liệu mới hay cache cũ;
- Khó tái hiện lỗi nếu cache entry bị ghi đè hoặc hết hạn.

**Tối ưu đúng** phải đo cả tốc độ lẫn tính đúng đắn của kết quả.

## 3. Mô hình kết quả phân tích và điều kiện cache hit

Có thể mô hình hóa:

\[
R = F(S, D, T, J, C, M, E)
\]

Trong đó:

- `R`: kết quả phân tích (summary, finding, trạng thái);
- `S`: source và generated source;
- `D`: dependencies, classpath/module path và build graph;
- `T`: analyzer engine, plugin và rule pack;
- `J`: Java compiler/toolchain, source level và target bytecode;
- `C`: cấu hình build và analyzer;
- `M`: model, annotation contracts, source/sink/sanitizer summaries;
- `E`: môi trường có thể ảnh hưởng ngữ nghĩa hoặc đầu vào.

Đây là mô hình khái niệm. Một analyzer có thể không phụ thuộc mọi thành phần trong mọi rule; cache key hiệu quả cần phản ánh **đúng những yếu tố mà kết quả được cache thực sự phụ thuộc**, không thêm bừa mọi thứ và cũng không bỏ sót yếu tố quan trọng.

Một cache hit chỉ an toàn khi:

> Với đơn vị kết quả đang được tái sử dụng, tất cả đầu vào có ảnh hưởng tới ngữ nghĩa của kết quả vẫn tương đương với lần tính trước, theo mô hình dependency/invalidation của engine.

Không nhất thiết mọi byte của repository phải giống nhau. Nếu một file tài liệu không tham gia build hoặc phân tích, sửa nó không cần invalidation của Java bytecode summary. Nhưng nếu annotation processor đọc file cấu hình để sinh Java source, file cấu hình đó **có thể là đầu vào ngữ nghĩa**.

### 3.1. Hash nội dung tốt hơn timestamp đơn thuần

Một cách cache yếu:

```text
cache key = file path + last modified time
```

Rủi ro:

- Nội dung thay đổi nhưng timestamp được giữ hoặc khôi phục;
- Clock skew giữa máy;
- Copy/checkout thay đổi metadata;
- Timestamp có độ phân giải thấp;
- File thay đổi trong lúc cache đang được tạo.

Một cách vững hơn là dùng **content hash**:

```text
fileDigest = SHA-256(file bytes)
```

Nhưng content hash của riêng một file vẫn chưa đủ cho method summary liên phương thức. Cần thêm dependency summary, classpath, rule/model và điều kiện compile có liên quan.

## 4. Các loại cache cần phân biệt

| Loại cache | Nội dung thường lưu | Điều cần xác minh |
| --- | --- | --- |
| **Build cache** | Output compile/package của task | Task inputs/outputs có đầy đủ và deterministic không? |
| **Compiler/incremental cache** | Symbol, dependency graph, compile state | Annotation processor, compiler flags và classpath có được theo dõi? |
| **Analysis intermediate cache** | CFG, call graph, points-to, method summaries | Dependency nào làm summary mất hiệu lực? |
| **Finding cache** | Findings theo file/method/rule | Finding có được tính từ đúng source/summary/rule version? |
| **Report/issue database** | Fingerprints, baseline, triage state | Issue cũ được match với finding mới theo tiêu chí nào? |
| **IDE workspace cache** | Index, type resolution, incremental diagnostics | Có dùng cùng project model với build/CI không? |
| **Remote/distributed cache** | Output chia sẻ giữa runner/workspace | Cache key, quyền truy cập, tính toàn vẹn và trust boundary? |

Không nên coi các loại cache này là một. **Build cache hit** không tự chứng minh **analysis cache hit** đúng; một report server còn giữ issue cũ không có nghĩa scanner đã dùng summary cũ.

### 4.1. Build cache và analysis cache có quan hệ nhưng khác trách nhiệm

Nếu analyzer chạy như task build và khai báo đầy đủ input/output, build system có thể cache task output. Nhưng một analyzer server có cache nội bộ riêng, hoặc IDE plugin có index riêng, nên build cache không kiểm soát toàn bộ.

Cần xác định:

- Cache do Gradle/Maven/plugin/IDE hay server quản lý?
- Ai tính cache key?
- Cache chứa binary, summary, finding hay report?
- Cache được invalidated theo input nào?
- Có thể tắt riêng để so sánh không?
- Có log lý do hit/miss không?

## 5. Xây cache key: bao gồm đầu vào có thể làm đổi kết quả

Một key minh họa ở cấp analysis task:

```text
analysisKey = hash(
  sourceDigests,
  generatedSourceDigests,
  dependencyArtifactDigests,
  classpathAndModulePathOrder,
  javaCompilerAndTarget,
  analyzerEngineVersion,
  rulePackVersion,
  enabledRulesAndParameters,
  customModelsAndAnnotations,
  buildAndAnalyzerConfiguration,
  relevantEnvironmentInputs
)
```

Không phải mọi analyzer cần đúng chuỗi trường trên. Đây là danh sách rà soát dependency, không phải công thức key bắt buộc.

### 5.1. Source và generated source

Phải tính đến:

- Source file bytes;
- Source roots và module mapping;
- Generated Java files;
- Annotation processor version/options;
- File/schema/config mà generator đọc;
- Compiler-generated classes nếu scanner phân tích bytecode.

Nếu generator thay đổi output dù source người viết không đổi, summary của generated class có thể cũ.

### 5.2. Dependencies và classpath

Phải cân nhắc:

- Artifact content/version;
- Classpath order khi việc phân giải class phụ thuộc thứ tự;
- Module path và module descriptors;
- Transitive dependencies;
- Dependency substitution/constraints;
- Library source/sink/sanitizer models;
- Framework version và annotation definitions.

Cùng tên `helper-1.0.jar` không chứng minh cùng bytes. Nên ràng buộc theo artifact digest hoặc resolved identity đủ mạnh.

### 5.3. Tool, rule và config

Kết quả có thể đổi khi:

- Engine version thay đổi;
- Rule pack hoặc query pack được nâng cấp;
- Một rule được bật/tắt hoặc thay parameter;
- Severity/profile thay đổi (nếu finding cache chứa severity/gate state);
- Custom model được thêm/sửa;
- Suppression, baseline hoặc path exclusion thay đổi;
- Parser/compiler integration đổi.

Một số thay đổi chỉ cần **tái tạo report/gate**, không cần dựng lại CFG. Ví dụ severity mapping đổi có thể không làm method summary đổi, nhưng phải tính lại policy result. Cache nên chia lớp để tránh invalidation rộng không cần thiết.

### 5.4. Java compiler và target

Các yếu tố có thể ảnh hưởng:

- Compiler/JDK vendor và version;
- `--release`, source/target flags;
- Preview features;
- Annotation processing;
- Compiler plugins;
- Debug metadata nếu finding location phụ thuộc;
- Bytecode transformation sau compile.

Một scanner bytecode có thể cần invalidate khi classfile thay đổi dù source không đổi. Một source checker có thể cần invalidate khi compiler symbol/type resolution thay đổi.

### 5.5. Môi trường

Không phải mọi biến môi trường cần cache key. Chỉ đưa vào những yếu tố có thể thay đổi kết quả:

- OS/architecture nếu parser/native component có hành vi phụ thuộc;
- Locale/timezone nếu rule xử lý literal/config theo môi trường;
- Feature flags hoặc build profiles;
- Environment variables mà generator/build/analyzer đọc;
- Plugin repository/model snapshot nếu ảnh hưởng đầu vào;
- External service data khi analyzer thực sự dựa vào dữ liệu đó.

Nếu một đầu vào môi trường không được kiểm soát, có thể cần **tắt cache cho task đó**, chuẩn hóa môi trường hoặc ghi nó vào provenance.

## 6. Cache ở nhiều mức: file, method, module và toàn chương trình

### 6.1. File-level cache

Có thể tái sử dụng phân tích cú pháp/AST cho file không đổi khi:

- Content hash không đổi;
- Parser/Java language level không đổi;
- Type/symbol environment phù hợp;
- Cấu hình ảnh hưởng rule của file không đổi.

Nhưng file-level AST không đồng nghĩa findings cuối cùng có thể tái sử dụng. Finding có thể phụ thuộc call site hoặc method implementation khác.

### 6.2. Method-summary cache

Một method summary có thể biểu diễn:

- Return có thể null hay non-null;
- Tham số nào ảnh hưởng return;
- Field nào được đọc/ghi;
- Exception nào có thể thoát;
- Taint propagation/sanitization;
- Side effects trên heap/resource;
- Điều kiện/path constraints.

Summary của method `A` có thể cần invalidation khi:

- Thân `A` đổi;
- Method được gọi bên trong `A` đổi summary;
- Interface/override target mới xuất hiện;
- Annotation contract của tham số/return thay đổi;
- Library model hoặc rule semantics liên quan thay đổi.

### 6.3. Module-level cache

Một module có thể được cache như một đơn vị nếu build graph và analysis boundary rõ. Nhưng module service có thể phụ thuộc API contract của repository hoặc generated classes từ module khác.

Nếu public API/summary của dependency đổi, module consumer có thể cần phân tích lại dù source của nó không đổi.

### 6.4. Whole-program cache

Call graph, points-to sets, global taint paths và một số invariant có thể phụ thuộc toàn chương trình. Một class mới implement interface có thể thay đổi tập dispatch targets; thêm entry point có thể làm một method trở nên reachable.

Vì vậy, thay đổi nhỏ ở một module có thể invalidate một phần hoặc toàn bộ global analysis. Mức chính xác phụ thuộc thuật toán và assumptions.

## 7. Dependency graph và lan truyền invalidation

Một cách nghĩ hữu ích là xây đồ thị phụ thuộc:

```mermaid
flowchart TD
    SRC["Source: UserController"] --> SUM1["Summary: UserController"]
    SRC2["Source: UserService"] --> SUM2["Summary: UserService"]
    DEP["Dependency: UserRepository API"] --> SUM2
    SUM2 --> SUM1
    RULE["Rule pack / models"] --> FIND["Findings"]
    SUM1 --> FIND
    CFG["Analysis configuration"] --> FIND
```

Nếu UserService đổi summary, UserController có thể phải phân tích lại vì nó phụ thuộc summary của service. Nếu chỉ report severity đổi, có thể giữ summary và tính lại findings/policy ở lớp report tương ứng.

### 7.1. Invalidation theo chiều ngược của dependency

Nếu A phụ thuộc B, khi B đổi cần xem xét invalidation của A:

```text
B changes
  -> invalidate summary(B)
  -> find direct dependents of B
  -> invalidate/recompute summaries that depend on B
  -> propagate until stable or affected boundary reached
```

Đây là **dependency-aware invalidation**. Không nhất thiết phải invalidate mọi module nếu dependency boundary và summaries đủ chính xác.

### 7.2. Public API thay đổi có thể ảnh hưởng caller không đổi

Ví dụ ban đầu:

```java
final class NameProvider {
    static String read() {
        return "ready";
    }
}

final class NameConsumer {
    static int length() {
        return NameProvider.read().length();
    }
}
```

Bản sau thay implementation:

```java
final class NameProvider {
    static String read() {
        return null;
    }
}
```

NameConsumer không đổi, nhưng summary của NameProvider.read đổi từ “normal return non-null” sang “normal return may be null”. Nếu finding của NameConsumer được cache mà không phụ thuộc summary này, cache hit có thể bỏ lỡ NPE.

**Đây là ví dụ điển hình vì sao “file caller không đổi” không đủ để giữ finding cache.**

### 7.3. API signature không đổi nhưng semantics đổi

Ngay cả khi chữ ký vẫn là `String read()`, implementation, annotation, contract hoặc thư viện bên dưới có thể thay đổi. Cache key chỉ dùng API signature có thể không đủ.

Ngược lại, nếu analyzer dùng contract ổn định và không cần mở implementation, cache có thể phụ thuộc contract digest đã xác minh. Phải theo đúng dependency model của engine, không tự bỏ implementation khỏi key.

## 8. Thay đổi nào cần invalidation?

Bảng dưới là checklist tổng quát; **phạm vi invalidation chính xác phụ thuộc loại cache và analyzer**.

| Thay đổi | Cache có thể bị ảnh hưởng | Phạm vi cần đánh giá |
| --- | --- | --- |
| Sửa body một method | AST/CFG/summary/finding | Method và callers phụ thuộc |
| Sửa caller | CFG/call graph/finding của caller | Caller, module và global entry paths |
| Thêm/xóa class implement interface | Call graph/points-to/dispatch | Callers có thể dispatch tới interface |
| Đổi annotation nullness | Type/contract/summary/finding | Method và callers |
| Nâng dependency JAR | Type resolution, summaries, call graph | Consumers/transitive dependents |
| Đổi classpath order | Class resolution | Các class/method bị resolve khác |
| Đổi Java target/JDK | Parser/compiler/bytecode | Phần code compile hoặc được phân tích |
| Nâng analyzer engine | Parser/CFG/rule semantics/cache schema | Tùy compatibility; thường cần namespace mới |
| Đổi rule pack/query | Findings và một số intermediate | Rules bị thay đổi; không nhất thiết compile lại |
| Đổi source/sink model | Taint summaries/findings | Những đường phụ thuộc model |
| Đổi exclusion/scope | Coverage, graph, findings | Rebuild graph hoặc tính lại scope |
| Đổi severity/gate threshold | Report/policy | Có thể giữ analysis facts, tính lại gate |
| Đổi suppression/baseline | Report/triage/gate | Recompute issue visibility/matching |
| Đổi annotation processor | Generated source/classes | Rerun generation và dependent analysis |
| Đổi build profile/env input | Generated outputs/classpath/config | Task/module phụ thuộc biến đổi |
| Chỉ sửa README không được dùng | Thường không ảnh hưởng Java analysis | Giữ cache nếu dependency graph chứng minh độc lập |

### 8.1. Thay đổi chỉ ảnh hưởng gate không nên buộc tính lại mọi thứ

Ví dụ severity threshold đổi từ High sang Medium. Nếu raw findings và rule evaluation không đổi, có thể chỉ tính lại policy decision. Nếu tool gộp severity vào finding artifact, nó cần regenerate phần report, nhưng không nhất thiết phân tích lại CFG/taint.

Thiết kế cache theo lớp giúp tối ưu:

1. Parse/type facts;
2. CFG/summary;
3. Rule findings;
4. Fingerprint/baseline;
5. Gate/report.

Mỗi lớp có dependency và invalidation khác nhau.

## 9. Ví dụ Java: cache summary sai làm bỏ sót null dereference

Giả sử analyzer lưu summary của NameProvider.read:

```text
Old summary:
  normalReturn: NonNull

New implementation:
  return null

Correct new summary:
  normalReturn: MaybeNull
```

Caller:

```java
static int displayLength() {
    return NameProvider.read().length();
}
```

Nếu cache key của caller chỉ gồm hash file caller, analyzer có thể dùng lại finding cũ “safe” dù callee đã đổi.

### 9.1. Sửa cache dependency

Một key tốt hơn cho summary/finding của caller cần phản ánh summary/version của callee:

```text
callerAnalysisKey = hash(
  callerSourceDigest,
  calleeSummaryDigest,
  relevantTypeHierarchyDigest,
  ruleAndModelDigest
)
```

Khi summary của callee đổi, key caller đổi, buộc tính lại.

### 9.2. Không phải lúc nào cũng cần hash toàn bộ implementation

Nếu một contract đã được kiểm chứng và analyzer chỉ dùng contract đó, cache có thể phụ thuộc contract digest. Nhưng nếu contract không đáng tin hoặc implementation được mở để phân tích, implementation digest/summary phải tham gia.

**Chỉ tối ưu dựa trên dependency semantics mà analyzer thực sự đảm bảo.**

## 10. Ví dụ Java: thay đổi source-to-sink qua nhiều module

Trước:

```java
final class QueryBuilder {
    static String build(String name) {
        return "SELECT id FROM users WHERE name = ?";
    }
}
```

Sau:

```java
final class QueryBuilder {
    static String build(String name) {
        return "SELECT id FROM users WHERE name = '" + name + "'";
    }
}
```

Caller không đổi:

```java
static void search(Connection connection, String nameFromRequest)
        throws SQLException {
    String sql = QueryBuilder.build(nameFromRequest);
    try (Statement statement = connection.createStatement()) {
        statement.executeQuery(sql);
    }
}
```

Nếu analysis summary cũ nói return của QueryBuilder.build không phụ thuộc name, cache của caller có thể không thấy taint mới.

Khi builder đổi:
- Summary của QueryBuilder.build cần invalidate;
- Taint findings trong callers phụ thuộc summary cần tính lại;
- Call graph có thể giữ nếu method signatures/dispatch không đổi;
- Report/gate phải tính lại nếu finding mới được tạo.

Đây là lý do **invalidation chính xác** tốt hơn cả “luôn full scan” lẫn “chỉ quét file đổi”.

## 11. Cache cho call graph, class hierarchy và points-to analysis

Một số kết quả không thể gắn với một file đơn:

- **Class hierarchy analysis:** tập subtype/implementation của interface;
- **Call graph:** method nào có thể được gọi từ call site;
- **Points-to:** object nào có thể được tham chiếu tại một vị trí;
- **Alias relation:** hai biến có thể cùng trỏ một object;
- **Global dataflow:** dữ liệu đi qua nhiều method/module.

### 11.1. Thêm implementation mới có thể đổi call graph

```java
interface DiscountPolicy {
    int discount(int price);
}

final class StandardPolicy implements DiscountPolicy {
    public int discount(int price) {
        return 0;
    }
}

static int apply(DiscountPolicy policy, int price) {
    return policy.discount(price);
}
```

Sau đó thêm RemotePolicy được nạp qua dependency/plugin:

```java
final class RemotePolicy implements DiscountPolicy {
    public int discount(int price) {
        return price;
    }
}
```

Nếu runtime classpath/plugin set đổi, tập implementation có thể đổi. Cache call graph dựa trên class hierarchy cũ không còn đại diện toàn chương trình.

### 11.2. Đổi classpath order

Nếu hai JAR chứa cùng fully qualified class, thứ tự resolve có thể ảnh hưởng class được chọn tùy class loader/build context. Cache key không phản ánh classpath identity/order có thể dùng type facts của implementation khác.

### 11.3. External calls và dependency identity

Module consumer có thể dựa vào summary của external dependency. Khi dependency đổi nhưng key chỉ dùng version string không đủ phân biệt binary (ví dụ artifact thay thế không tuân semantic versioning), cache có nguy cơ stale.

Dùng resolved artifact identity/digest khi phù hợp và giữ provenance của dependency graph.

## 12. Invalidation khi model, rule hoặc suppression thay đổi

### 12.1. Source/sink model thay đổi

Nếu model mới bổ sung HttpRequest.getHeader làm source của taint, source code không đổi nhưng tập dữ liệu cần theo dõi thay đổi. Summaries và findings phụ thuộc model này phải được tính lại.

### 12.2. Sanitizer model thay đổi

Nếu helper trước đây bị coi là sanitizer nhưng model mới xác định nó chỉ trim string, các finding SQL/XSS có thể xuất hiện trở lại. Cache summary/finding cũ không được tái sử dụng theo model mới.

### 12.3. Rule semantics thay đổi

Rule pack update có thể sửa false positive, thêm sink/source, thay severity, thay điều kiện matching hoặc bỏ rule deprecated. Tùy engine, CFG/summary có thể vẫn tái sử dụng, nhưng **finding cache phải gắn với rule version/semantics**.

### 12.4. Suppression và baseline thay đổi

Nếu suppression được thêm, finding có thể vẫn tồn tại trong raw analysis nhưng bị ẩn khỏi report/gate. Nếu suppression bị gỡ hoặc hết hạn, report phải tính lại để finding xuất hiện.

Không nhất thiết phải tính lại toàn bộ dataflow chỉ vì suppression đổi. Đây là ví dụ khác của **phân lớp cache**.

## 13. Generated source, annotation processor và build configuration

Một annotation processor có thể tạo code từ annotation và file cấu hình. Nếu generator version/options đổi:

- Generated source có thể đổi;
- Bytecode thay đổi;
- Call graph hoặc taint propagation có thể thay;
- Line mapping và findings thay.

```text
source annotations
  + processor version
  + processor options
  + schema/config files
  -> generated Java
  -> classfiles
  -> static analysis
```

Cache chỉ theo hash của source do người viết có thể bỏ qua thay đổi trong generated code.

### 13.1. Build profile và environment variables

Nếu profile Maven/Gradle chọn implementation hoặc source set khác, analysis input cũng đổi. Cùng source revision nhưng hai profile có thể tạo JAR khác nhau.

Nếu task analyzer đọc environment variable (ví dụ bật/tắt feature hoặc chọn config), phải đưa giá trị **không nhạy cảm** liên quan vào task input/key. Không đưa secret nguyên văn vào cache key hoặc log; thay bằng định danh/version an toàn hoặc vô hiệu hóa cache cho phần nhạy cảm.

### 13.2. Không cache bằng cách bỏ qua generated outputs

Một số build cache có thể cache task sinh source. Nếu task generation cache hit, cần xác nhận inputs của generator đầy đủ. Generator phụ thuộc file schema nhưng không khai báo input có thể trả output cũ dù schema đã đổi. Lỗi này bắt đầu ở build cache nhưng truyền sang analysis cache.

## 14. Maven và Gradle: cache build không tự bảo đảm cache phân tích đúng

### 14.1. Maven

Maven có thể tái sử dụng dependency/plugin artifacts trong local repository; analyzer plugin cũng có thể có cache riêng. Không có một cơ chế chung bảo đảm mọi plugin static analysis incremental theo cùng cách.

Cần xác minh:
- Plugin có analysis cache riêng không?
- Cache key chứa source, classpath, rule config và models không?
- Multi-module reactor có invalidation consumer khi dependency module đổi?
- Build profile có thay đổi analysis input không?
- Plugin scan output của đúng phase hay final JAR?
- Snapshot dependency có thể đổi bytes dưới cùng coordinate không?

Lệnh tham khảo (không thực thi trong bài):

```text
mvn -version
mvn clean verify
mvn -pl user-service -am verify
```

Các lệnh này phục vụ thực hành. `-pl` và `-am` giúp chọn module và dependency build theo cơ chế Maven, nhưng không tự chứng minh analyzer đã scan mọi caller hoặc toàn bộ chương trình.

### 14.2. Gradle

Gradle hỗ trợ incremental task execution và build cache khi task khai báo inputs/outputs phù hợp. Cần phân biệt:

- `UP-TO-DATE`: task được xem là không cần thực thi lại theo input snapshot;
- `FROM-CACHE`: output được khôi phục từ build cache;
- `SKIPPED`: task bị bỏ qua theo điều kiện;
- Task scan thực sự chạy và tạo report mới.

Nếu task analyzer chỉ khai báo source folder mà bỏ classpath, tool version, rule config hoặc generated sources, Gradle có thể tái sử dụng output không còn đúng.

Lệnh tham khảo:

```text
./gradlew check --info
./gradlew clean check
./gradlew build --build-cache
```

Không phải mọi task đều hỗ trợ build cache. Xem tài liệu plugin/task. `clean` thường xóa output trong project, nhưng không nhất thiết xóa remote cache, analyzer server cache hoặc IDE index.

### 14.3. Vì sao clean không vô hiệu hóa mọi cache?

Có thể tồn tại đồng thời:

- Local build output;
- Gradle user-home cache;
- Maven local repository;
- Analyzer user cache;
- IDE workspace index;
- Remote build cache;
- Server-side analysis database;
- CI cache được restore theo key.

Khi điều tra stale result, xác định **cache layer cụ thể**. Xóa nhầm một thư mục không chứng minh mọi cache đã bypass; xóa tất cả có thể làm mất bằng chứng và tăng chi phí.

## 15. Incremental analysis và full analysis

| Chế độ | Mục tiêu | Giới hạn cần công khai |
| --- | --- | --- |
| **Incremental** | Tính lại phần thay đổi và dependents | Phụ thuộc dependency graph/invalidation chính xác |
| **Full** | Phân tích lại toàn bộ phạm vi đã cấu hình | Vẫn có thể thiếu module/model hoặc dùng sai artifact |
| **Deep** | Tăng call depth, path budget, context sensitivity hoặc rule tốn kém | Tốn thời gian; không nhất thiết là full scan |

Incremental phù hợp IDE/PR khi dependency graph đáng tin. Full scan hữu ích cho main branch, release và làm mốc đối chiếu. Deep scan có thể được dùng trước release cho các đường rủi ro cao.

| Thời điểm | Chế độ thường phù hợp | Điều kiện |
| --- | --- | --- |
| IDE khi gõ code | Incremental/local | Nêu rõ chưa phải full scan |
| Commit/PR | Incremental/affected modules | Giữ cross-module context |
| Main branch định kỳ | Full project | Scope/dependencies đầy đủ |
| Trước release | Full/deep trên final artifact | Critical modules phải complete |
| Sau nâng JDK/engine/rules/models | Full hoặc invalidation rộng | Cache namespace/version cập nhật |
| Sau sự cố cache | Bypass/clean run đối chứng | Cùng input, ghi evidence |

## 16. Stale cache có thể gây false negative và false positive

### 16.1. Stale cache gây false negative

Callee đổi từ non-null sang may-null nhưng summary caller không invalidated. Caller mới có thể ném NPE, trong khi finding cache cũ vẫn nói safe.

### 16.2. Stale cache gây false positive

Code đã thêm guard, nhưng finding cũ vẫn hiển thị do finding cache chưa refresh hoặc issue database giữ finding lịch sử mà không xác nhận trạng thái mới.

Phân biệt:
- **Finding cache stale:** scanner dùng kết quả phân tích cũ;
- **Issue database stale:** server giữ issue historical dù scan mới không tạo finding;
- **Baseline matching:** issue được giữ như existing theo policy.

### 16.3. Cache key quá rộng

Nếu key hash README, tài liệu hoặc file không liên quan, sửa tài liệu cũng gây cache miss. Chủ yếu là vấn đề hiệu năng; kéo dài có thể khiến nhóm tắt cache hoàn toàn.

### 16.4. Cache key quá hẹp

Nếu key chỉ hash source nhưng bỏ dependency, JDK, rules, config, model hoặc generated outputs, có thể dùng kết quả cũ cho chương trình mới. Đây là rủi ro correctness nghiêm trọng hơn cache miss dư.

## 17. Remote cache: tốc độ đi cùng ranh giới tin cậy

CI có thể restore build/analysis output từ remote cache. Cần xem:

- Ai có quyền ghi cache?
- Branch không đáng tin có thể ghi entry mà protected branch dùng không?
- Cache key có chứa tool/config/dependency identity?
- Có kiểm tra content integrity không?
- Cache output có chứa source snippets, paths hoặc trace nhạy cảm?
- Retention và quyền đọc có được quản lý?

### 17.1. Cache poisoning

Nếu actor có thể ghi entry dưới key mà pipeline tin tưởng, pipeline có thể nhận binary hoặc summary không tương ứng với input. Trong analysis cache, summary sai có thể dẫn đến finding sai hoặc bị bỏ sót.

Biện pháp:
- Namespace theo trust boundary/branch;
- Phân quyền read/write riêng;
- Kiểm tra input/output digest;
- Chỉ chia sẻ cache giữa pipeline tin cậy tương đương;
- Không dùng cache từ untrusted fork cho release;
- Có chế độ bypass và full scan đối chứng.

### 17.2. Cache entry phải được publish nguyên tử

Nếu hai runner cùng ghi một key, runner khác không được đọc entry khi nó còn dang dở. Cache implementation nên dùng temp location, atomic publish/rename hoặc completion marker; chỉ entry hoàn tất và integrity hợp lệ mới là hit.

Metadata hữu ích:

```text
cache key
schema/version
input digests
producer tool version
completion marker
content digest
creation time
```

Nếu validation thất bại, coi là cache miss hoặc lỗi cache rõ ràng và tính lại; không diễn giải dữ liệu thiếu thành “không có finding”.

## 18. Determinism và môi trường

Cùng source có thể tạo output khác nếu:
- Toolchain hoặc dependency khác;
- Classpath/module path order thay đổi;
- Build profile/feature flag khác;
- Generated code khác;
- External model/data thay đổi;
- Engine nondeterministic hoặc traversal order ảnh hưởng budget;
- OS/architecture/native parser khác;
- Timestamps hoặc random IDs được đưa vào artifact.

Không phải mọi environment variable cần cache key. Chỉ đưa vào các giá trị có thể ảnh hưởng đầu vào/kết quả; không log hoặc lưu secret nguyên văn. Nếu không kiểm soát được một input nhạy cảm, cân nhắc tắt cache cho task liên quan.

## 19. Quy trình điều tra khi nghi cache stale

1. Ghi scan run ID, commit, artifact digest, scanner/rule/model versions và cache namespace.
2. Xác định cache layer: build, compiler, analyzer, finding, IDE hay server issue database.
3. Lấy cache key hoặc log lý do hit/miss.
4. So source, dependencies, classpath, JDK, config, models và generated outputs.
5. Chạy đối chứng bypass cache trên **cùng input**.
6. So findings và intermediate summaries, không chỉ tổng số.
7. Nếu incremental/full khác nhau, lưu evidence và tái hiện ở phạm vi nhỏ nhất.
8. Kiểm tra report import/baseline để phân biệt stale analysis với issue database cũ.
9. Sửa cache key/invalidation hoặc task inputs.
10. Thêm regression test buộc invalidate khi dependency liên quan đổi.

Trước khi xóa cache, giữ metadata, logs, artifact digest và finding fingerprints. Xóa ngay có thể làm mất bằng chứng nguyên nhân.

## 20. Kiểm thử invalidation có chủ đích

| Test | Thay đổi | Kỳ vọng |
| --- | --- | --- |
| Không đổi input | Source/dependency/tool/rule/config như cũ | Cache hit, kết quả tương đương |
| Sửa body method | Source method đổi | Invalidate AST/CFG/summary/findings liên quan |
| Sửa callee summary | Return non-null → maybe-null | Invalidate callers phụ thuộc |
| Nâng dependency JAR | Artifact digest đổi | Invalidate type/call/dataflow phụ thuộc |
| Thêm implementation | Class hierarchy đổi | Invalidate dispatch/call graph liên quan |
| Đổi source model | Thêm HTTP source | Recompute taint facts/findings |
| Đổi sanitizer model | Helper không còn sanitizer | Recompute propagation/findings |
| Đổi severity | Gate threshold đổi | Recompute policy/report; có thể giữ CFG |
| Đổi suppression | Finding visibility đổi | Recompute report/gate |
| Đổi Java target | Classfile/semantics đổi | Invalidate phần compile/analysis phụ thuộc |
| Đổi generator option | Generated code đổi | Regenerate và invalidate class summaries |
| Cache entry hỏng | Integrity/schema không đạt | Cache miss/failure rõ, không dùng output dở |

### 20.1. Bộ test nhiều lần chạy

```text
Run 1: build A, analyze A, save cache
Run 2: edit only unrelated documentation
       expect reusable cache
Run 3: change callee non-null -> nullable
       expect caller invalidation and new finding
Run 4: change SQL source/sink model
       expect relevant taint findings recomputed
Run 5: corrupt/remove cache entry
       expect safe cache miss/recompute, not clean result
```

Đây là kịch bản kiểm thử, không phải output từ sản phẩm cụ thể.

## 21. IDE cache và khác biệt với CI

IDE có thể giữ AST/index/symbols riêng. Kết quả khác CI khi:
- Branch hoặc working tree khác;
- Dependency sync chưa xong;
- Generated source chưa refresh;
- JDK project đổi;
- Plugin/rule version khác CI;
- Project model import lỗi;
- Cache invalidation không đồng bộ.

IDE feedback phù hợp vòng sửa code nhanh. Release gate nên dựa vào scan CI trên đúng source/artifact, tool/rule/config version và completeness.

Khi IDE và CI bất đồng, so sánh commit, toolchain, classpath, engine/rule, profiles, generated sources, cache state, exclusions, input source/bytecode và full/incremental mode.

## 22. Cache key, bảo mật và dữ liệu nhạy cảm

Không đưa trực tiếp credentials, token, cookie hoặc secret vào cache key/log. Hash secret vẫn có thể tạo side channel hoặc khiến cache artifact phụ thuộc thông tin nhạy cảm.

Nếu analyzer thực sự phụ thuộc secret/config runtime:
- Dùng version/identifier an toàn nếu đủ;
- Tắt remote cache cho task nhạy cảm;
- Phân quyền cache;
- Không log giá trị môi trường;
- Tách namespace theo trust boundary;
- Giới hạn retention/redact output.

Cache output cũng có thể chứa source snippets hoặc security traces, nên phải quản lý quyền đọc.

## 23. Maven/Gradle: phân biệt trạng thái task

Trong Gradle:

- `UP-TO-DATE`: task được xem là không cần thực thi lại theo input snapshot;
- `FROM-CACHE`: output được khôi phục từ build cache;
- `SKIPPED`: task bị bỏ qua theo điều kiện.

`FROM-CACHE` không chứng minh scanner thực thi trong job hiện tại. Output restore vẫn hợp lệ nếu task khai báo đủ inputs/outputs, key đúng, entry tin cậy và integrity/schema hợp lệ.

Với Maven, không phải mọi plugin đều cung cấp incremental analysis. `mvn clean verify` có thể xóa project outputs nhưng không nhất thiết xóa local repository, analyzer cache, server cache, remote cache hoặc CI restore cache.

Khi xem task cache:
- Plugin/task đã được apply và có trong task graph?
- Task scan phụ thuộc đúng compile/generation task?
- Source sets, dependencies, tool version, rule config và models được khai báo là input?
- Report output có thuộc đúng run?
- Cache key có đổi khi thay dependency/config/rule không?

Không thêm input giả để ép task chạy mà chưa hiểu task semantics; hãy sửa khai báo input ở đúng plugin/task.

## 24. Quy trình rollout tối ưu hóa cache

### Giai đoạn 1 — Đo baseline

Ghi full/incremental time, CPU/memory, hit/miss, findings, completeness, skipped modules và versions.

### Giai đoạn 2 — Mô hình hóa dependency

Vẽ quan hệ source→class, method→callee summary, module→dependency, rule→model và finding→gate policy.

### Giai đoạn 3 — Bật cache ở phạm vi nhỏ

Bắt đầu với cache dễ xác minh như parse/index hoặc task output có inputs đầy đủ. So sánh với bypass trên cùng input.

### Giai đoạn 4 — Kiểm thử invalidation

Thay source, callee, dependency, hierarchy, JDK, rule, model, generator, exclusion; kiểm tra invalidation đủ rộng nhưng không quá rộng.

### Giai đoạn 5 — Thử remote cache

Tách namespace trusted/untrusted; kiểm tra ACL, integrity và cache schema.

### Giai đoạn 6 — Theo dõi CI

Theo dõi stale-result incidents, full/incremental deltas, timeout, unknown, hit rate, thời gian tiết kiệm và FP/FN trên benchmark.

### Giai đoạn 7 — Quy định fallback

Khi cache validation lỗi, analyzer version đổi hoặc dependency graph không xác định, fallback sang recompute/invalidation rộng hoặc đánh dấu unknown. Không biến cache error thành report sạch.

## 25. Hai quyết định cụ thể về invalidation

### 25.1. Rule pack thay đổi có cần compile lại?

Giả sử rule pack mới thêm sink:

```text
Old sinks:
  Statement.executeQuery

New sinks:
  Statement.executeQuery
  CustomSqlExecutor.run
```

Nếu source/bytecode không đổi:
- Có thể giữ AST/CFG/call graph nếu engine semantics tương thích;
- Phải invalidate taint facts/findings phụ thuộc sink model;
- Phải tạo lại report/gate.

Nếu engine gộp rule/model vào summary, cache intermediate liên quan cũng cần invalidation. Không có đáp án chung cho mọi analyzer.

### 25.2. Classpath order thay đổi

Hai JAR chứa class trùng fully qualified name. Classpath order đổi có thể làm resolver chọn implementation khác tùy build/runtime model.

Nếu cache key chỉ hash tập dependency coordinates đã sort, key có thể không phản ánh thứ tự resolve. Cần kiểm tra ordered resolved classpath/module path và identity của class được chọn.

## 26. Suppression và baseline cũng có cache riêng

Một finding được suppress vì false positive đã chứng minh. Sau nâng engine, rule được cải thiện nhưng suppression cũ vẫn tồn tại. Nếu report cache không refresh, finding mới có thể tiếp tục bị ẩn.

Cần:
- Gắn suppression với rule/location/fingerprint phù hợp;
- Có owner, lý do và review trigger;
- Rà soát khi engine/rule version thay đổi;
- Recompute report/gate khi suppression/baseline đổi.

Suppression không nhất thiết buộc dựng lại CFG/taint graph; đây là lý do nên tách cache phân tích khỏi cache report/policy.

## 27. Đọc cache metrics đúng cách

| Metric | Nói lên điều gì? | Không nói lên điều gì? |
| --- | --- | --- |
| Cache hit rate | Tỷ lệ entry được tái sử dụng | Kết quả hit có đúng không |
| Cache miss rate | Số lần phải tính lại | Analyzer có bỏ sót bug không |
| Invalidation count | Entry bị loại do thay đổi | Dependency graph có đầy đủ không |
| Recompute duration | Chi phí tính lại | Chất lượng finding |
| Stale entry rejection | Entry không phù hợp bị từ chối | Mọi stale entry đều đã được phát hiện |
| Full vs incremental delta | Khác biệt hai chế độ | Một bên đúng nếu thiếu ground truth |
| Remote cache hit | Output được chia sẻ | Producer có đáng tin nếu không có provenance |
| Cache storage size | Chi phí lưu trữ | Cache key có chính xác không |

Đối chứng full/incremental nên giữ cùng source, dependency, engine/rule/model/config và artifact. So findings, traces, completeness, skipped/unknown và thời gian; không chỉ tổng số issue.

## 28. Anti-pattern cần tránh

| Anti-pattern | Hậu quả | Thay thế |
| --- | --- | --- |
| Key chỉ theo path | Nội dung đổi nhưng hit | Content digest |
| Key chỉ theo source | Dependency/rule/model đổi bị bỏ qua | Hash semantic inputs |
| Summary theo method signature | Body/contract đổi vẫn dùng cũ | Body + dependency summary digest |
| Không track generated source | Output cũ được tái sử dụng | Generator version/options/schema |
| Cache từ untrusted branch | Cache poisoning | Namespace/ACL riêng |
| Xem clean là xóa mọi cache | Remote/server/IDE cache còn | Xác định từng cache layer |
| Xem UP-TO-DATE là scan không cần report | Hiểu sai task semantics | Kiểm tra output/input snapshot |
| Cache partial report thành complete | Che timeout/skipped modules | Cache completeness/status riêng |
| Không version rule/model | Rule mới không tạo findings | Rule/model-aware key |
| Không invalidate caller khi callee đổi | False negative stale | Dependency-aware propagation |
| Không refresh suppression/baseline | Finding bị ẩn lâu dài | Tách report/policy cache |
| Chỉ đo hit rate | Tối ưu tốc độ nhưng sai kết quả | Test invalidation/full delta |

## 29. Bài tập thực hành

### Bài 1 — Key thiếu dependency

Analyzer cache summary theo SHA-256 của UserController.java. UserService.java thay return từ non-null sang maybe-null; controller không đổi. Vì sao key hiện tại không đủ? Cần thêm dependency nào?

### Bài 2 — Thay đổi không ảnh hưởng analysis

README đổi nhưng không được build, generator hoặc analyzer đọc. Có cần invalidate Java method summaries không? Bằng chứng dependency nào cần có?

### Bài 3 — Rule pack thay đổi

Source và bytecode không đổi; rule pack thêm SQL sink. Cache layer nào cần invalidation? Có nhất thiết compile lại Java không?

### Bài 4 — Severity threshold đổi

Rule semantics và findings không đổi, nhưng CI chuyển gate từ High-only sang High+Medium. Có cần dựng lại CFG/taint graph không? Phần nào cần tính lại?

### Bài 5 — Dependency cùng version, khác binary

Repository nội bộ thay artifact bytes nhưng giữ coordinate/version. Cache key chỉ dùng group:artifact:version. Rủi ro gì? Thông tin nào mạnh hơn?

### Bài 6 — Thêm implementation mới

Một class mới implement interface và được nạp bởi plugin runtime. Vì sao call graph cache có thể cần invalidation dù caller không đổi?

### Bài 7 — Annotation processor đổi

Processor version đổi và sinh thêm method validation; source người viết không đổi. Cache nào cần xem lại? Vì sao hash source root chưa đủ?

### Bài 8 — Stale finding

Bug null đã sửa nhưng dashboard vẫn hiển thị finding. Nêu ba nguyên nhân khác nhau liên quan finding cache, issue database và baseline.

### Bài 9 — Stale safe summary

Callee trước đây luôn trả non-null, nay có thể trả null. Cache summary của caller vẫn NonNull. Điều gì có thể xảy ra? Mô tả invalidation cần có.

### Bài 10 — Full và incremental khác nhau

Cùng artifact/config nhưng incremental báo 0 finding, full scan báo 1 SQL injection. Nêu ít nhất năm bước điều tra.

### Bài 11 — Gradle FROM-CACHE

Task analysis hiển thị FROM-CACHE. Điều đó chứng minh scanner đã thực thi trong job hiện tại không? Khi nào output restore vẫn hợp lệ?

### Bài 12 — Clean nhưng finding cũ

Sau mvn clean verify, dashboard vẫn hiển thị finding đã sửa. Vì sao clean chưa chứng minh mọi cache bị xóa? Phân biệt finding cache, issue database và baseline.

### Bài 13 — Remote cache trust

Pull request từ fork không đáng tin ghi cache entry; protected branch restore entry theo key chung. Rủi ro nào xuất hiện? Đề xuất namespace/ACL.

### Bài 14 — Cache entry ghi dở

Hai runner cùng ghi một key. Runner B đọc entry khi runner A chưa hoàn tất. Cơ chế publish an toàn nên có?

### Bài 15 — Classpath order

Hai JAR chứa class trùng tên; classpath order thay đổi. Cache key chỉ hash dependency coordinates đã sort. Vì sao có thể sai? Cần ghi thông tin resolver nào?

### Bài 16 — Environment variable

Annotation processor đọc FEATURE_MODE để sinh code, nhưng task cache không khai báo biến này. Thay đổi biến có thể làm output cũ được tái sử dụng ra sao? Sửa tracking mà không log secret thế nào?

### Bài 17 — Sanitizer model

Helper trước được khai báo sanitizer, sau đó model mới xác định nó chỉ gọi trim(). Vì sao findings taint cũ không thể tái sử dụng nguyên vẹn?

### Bài 18 — Incomplete result

Scan trước timeout sau khi quét 70% module; cache lưu report partial. Lần sau pipeline dùng report đó nhưng đánh dấu complete. Đây là lỗi gì? Metadata nào cần cache cùng findings?

### Bài 19 — Cache hit rate cao

Hit rate đạt 95%, thời gian giảm một nửa. Có đủ chứng minh tối ưu thành công không? Nêu correctness checks cần có.

### Bài 20 — Thiết kế chiến lược cache

Đề xuất chiến lược cho Java monorepo 20 module, shared libraries, annotation processors, taint qua nhiều module, PR budget 5 phút và release cần deep scan. Nêu cache layers, invalidation, CI modes, full-scan comparison và fallback khi unknown.

## 30. Gợi ý đáp án và lập luận

- **Bài 1:** Summary controller phụ thuộc summary/contract của service. Key cần callee summary digest, API/annotation facts và classpath; nếu không, caller giữ giả định NonNull cũ và bỏ NPE.
- **Bài 2:** Không cần nếu dependency graph chứng minh README không tham gia build, generation, config hoặc analyzer. Nếu tool đọc tài liệu làm suppression/spec thì phải tính.
- **Bài 3:** Invalidate taint facts/findings phụ thuộc sink model và report/gate. CFG có thể giữ nếu engine semantics không đổi. Không nhất thiết compile lại Java.
- **Bài 4:** Có thể giữ raw findings; tính lại severity mapping, policy decision và report.
- **Bài 5:** Coordinate không phân biệt bytes thay thế. Dùng artifact digest/resolved identity và provenance; invalidate consumers phụ thuộc binary mới.
- **Bài 6:** Class hierarchy/dispatch targets đổi, nên call graph/points-to và summaries callers liên quan có thể thay.
- **Bài 7:** Generated source/class có thể đổi; rerun generator và invalidate compile output, class summaries, call graph, findings. Source hash không chứa processor version/options/schema.
- **Bài 8:** Finding cache chưa refresh; server issue database giữ historical issue; baseline/fingerprint giữ issue existing. Đối chiếu raw report mới và policy matching.
- **Bài 9:** Invalidate summary callee, tìm reverse dependents, invalidate caller summaries/findings đến affected boundary, rồi tính lại report/gate.
- **Bài 10:** Kiểm tra cache keys/entries, dependency graph, tool/rule/model/config, skipped/unknown/timeouts, artifact identity, baseline/fingerprint, scope/exclusions và logs. Chạy bypass cùng input.
- **Bài 11:** Không. FROM-CACHE nghĩa output được khôi phục. Hợp lệ nếu task khai báo đủ inputs/outputs, key đúng, entry tin cậy và integrity/schema hợp lệ.
- **Bài 12:** Clean có thể chỉ xóa project outputs. Analyzer/server/IDE/remote caches, Maven local repo và CI restore cache vẫn còn; issue database/baseline có thể giữ finding lịch sử. Xác minh raw scan report mới.
- **Bài 13:** Cache poisoning/cross-trust reuse. Namespace theo trust boundary, protected branch chỉ restore cache producer tin cậy, ACL riêng và verify integrity.
- **Bài 14:** Dùng temp location, atomic publish/rename, completion marker và content digest; chỉ đọc entry đã hoàn tất.
- **Bài 15:** Sorting coordinate làm mất thứ tự classpath thực tế. Ghi ordered resolved classpath/module path và class identity được chọn.
- **Bài 16:** Task có thể tái sử dụng generated output của mode cũ. Khai báo biến/digest an toàn như task input, không ghi secret vào log.
- **Bài 17:** Taint semantics đổi; helper không còn sanitizer. Invalidate model-dependent summaries, findings và gate; có thể giữ AST/CFG nếu phù hợp.
- **Bài 18:** Incomplete report bị gắn sai trạng thái. Cache run status, completeness, module/file counts, skipped reasons, timeout, unknown calls, producer/tool versions và artifact identity.
- **Bài 19:** Chưa đủ. So incremental/full trên cùng input, test invalidation, stale-cache incidents, findings delta, completeness và skipped modules. Hit rate chỉ là metric hiệu năng.
- **Bài 20:** Dùng parse/type/build cache và method summaries theo dependency digest; PR incremental affected modules nhưng giữ cross-module summaries và unknown; release full/deep trên final artifact, so với incremental; invalidate khi source/dependency/hierarchy/tool/rule/model/JDK/generator/config đổi; remote cache tách trust; recompute/unknown khi dependency không rõ.

## 31. Checklist triển khai cache cho static analysis Java

### A. Xác định cache và đầu vào

- [ ] Biết cache thuộc build system, compiler, analyzer, IDE, server hay report store?
- [ ] Biết cache lưu AST, CFG, summary, findings hay gate result?
- [ ] Source và generated source có content digests?
- [ ] Dependency artifacts, classpath order và module path được xác định?
- [ ] JDK/compiler/source/target flags được khai báo như inputs phù hợp?
- [ ] Engine, plugin, rule pack, custom models và config được version hóa?
- [ ] Environment/build profiles có thể ảnh hưởng kết quả được kiểm soát?
- [ ] Không đưa secrets vào key/log/cache output?

### B. Dependency và invalidation

- [ ] Method summary có phụ thuộc callee summaries/contracts?
- [ ] Thay đổi API/annotations có invalidate callers?
- [ ] Thêm implementation/subtype có cập nhật call graph?
- [ ] Dependency JAR và generated code thay đổi có invalidate đúng?
- [ ] Source/sink/sanitizer models có invalidate findings liên quan?
- [ ] Severity, baseline, suppression đổi có tính lại report/gate?
- [ ] Khi không xác định dependency, có fallback bảo thủ?
- [ ] Invalidation propagation có test cross-module?

### C. Cache correctness và trust

- [ ] Cache key phản ánh semantic inputs, không chỉ path/timestamp?
- [ ] Entry có schema/tool version và integrity check?
- [ ] Chỉ entry hoàn tất mới được publish/read?
- [ ] Remote cache tách trust boundary và ACL?
- [ ] Untrusted branch không ghi entry protected branch tin dùng?
- [ ] Cache miss/hỏng dẫn đến recompute/unknown, không thành 0 findings?
- [ ] Cache provenance được lưu cùng scan report?

### D. CI và đo lường

- [ ] Incremental/full scan dùng cùng artifact/config khi so sánh?
- [ ] Có test thay source, callee, dependency, rule, model và JDK?
- [ ] Có full scan định kỳ/trước release theo risk policy?
- [ ] Có theo dõi unknown, skipped, timeout và cache validation failures?
- [ ] Cache hit rate được đo cùng correctness metrics?
- [ ] IDE/local/CI cache differences có runbook?
- [ ] Có thể bypass cache để điều tra?
- [ ] Có rollback/namespace migration khi đổi engine/cache schema?

## 32. Tổng kết

- **Cache tăng tốc bằng tái sử dụng kết quả**, nhưng chỉ đúng khi mọi đầu vào có ảnh hưởng tới kết quả được mô hình hóa và kiểm tra.
- **File không đổi chưa chắc kết quả không đổi**: caller có thể phụ thuộc callee, dependency, type hierarchy, annotation, model và cấu hình.
- **Cache key cần phản ánh ngữ nghĩa**, không chỉ path/timestamp hoặc dependency coordinate. Content digest, resolved classpath và versioned rule/model thường quan trọng.
- **Invalidation phải lan theo dependency graph**: đổi callee summary, class hierarchy hoặc source/sink model có thể làm caller/global findings mất hiệu lực.
- **Phân lớp cache** (AST, type facts, CFG/summary, findings, report/gate) giúp tránh invalidation quá rộng và tái sử dụng sai.
- **Build cache, analysis cache và issue database khác nhau**. clean, UP-TO-DATE hay FROM-CACHE không tự giải thích toàn bộ trạng thái scanner.
- **Stale cache có thể gây cả FP và FN**; cache partial không được gắn nhãn complete, cache miss/hỏng phải recompute hoặc unknown.
- **Remote cache là ranh giới tin cậy**: cần namespace, quyền, integrity, atomic publish và provenance.
- **Incremental scan phù hợp feedback nhanh khi invalidation đáng tin**; full/deep scan hữu ích cho main branch/release và đối chứng.
- **Đo thành công bằng cả hiệu năng lẫn correctness**: hit rate, thời gian, completeness, skipped/unknown, findings delta và test invalidation.

**Thuật ngữ:** build cache, analysis cache, intermediate facts, method summary, content digest, cache key, dependency graph, invalidation, incremental analysis, full scan, deep scan, stale cache, cache poisoning, remote cache, classpath identity, call graph, points-to, taint model, generated source, cache provenance, atomic publish, cache miss, cache hit.

**Định hướng tham khảo:** Tài liệu chính thức của build system về task inputs/outputs, incremental compilation và remote build cache; tài liệu analyzer về incremental analysis, cache invalidation, model/rule versioning và incomplete states; tài liệu Java về compiler, classpath/module path và class loading. Các ví dụ key, trạng thái và pipeline trong bài là **mô hình giảng dạy**, không phải mô tả nội bộ hoặc bảo đảm của một sản phẩm cụ thể.
