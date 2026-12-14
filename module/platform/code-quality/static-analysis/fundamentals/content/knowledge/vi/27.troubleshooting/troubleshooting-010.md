# Tạo ví dụ tối thiểu và xác định lỗi thuộc mã, mô hình hay bộ phân tích

Trong chương **Khắc phục sự cố** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một cảnh báo khó hiểu cần được điều tra bằng bằng chứng có thể lặp lại. Ta cần trả lời ba câu hỏi: **code có thật sự chứa lỗi không, analyzer có được cung cấp đúng mô hình/configuration không, hay chính bộ phân tích đang tính toán sai?**

Ba nhóm nguyên nhân này thường tạo ra biểu hiện giống nhau. Một cảnh báo null dereference có thể là lỗi thật, có thể do library model khai báo sai hợp đồng nullness, hoặc có thể do analyzer dựng CFG sai. Ngược lại, việc không có cảnh báo không chứng minh code an toàn: source/sink model có thể thiếu, classpath có thể không đầy đủ, hoặc engine có thể bỏ qua một call path.

Cách xử lý đáng tin là **giữ nguyên bằng chứng ban đầu, tạo minimal reproducible example (MRE), thay đổi từng yếu tố có kiểm soát, rồi đối chiếu với kết quả kỳ vọng**. Bài học này trình bày cách làm đó cho phân tích tĩnh Java ở source, bytecode, control flow, data flow và abstract interpretation.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lỗi trong chương trình, lỗi library/model/configuration, lỗi analyzer và lỗi môi trường đầu vào.
2. Thu thập đủ thông tin để một cảnh báo có thể tái hiện trên máy khác hoặc trong CI.
3. Rút gọn repository lớn thành MRE mà vẫn giữ warning hoặc missing warning.
4. Thiết kế positive control và negative control để kiểm tra giả thuyết.
5. Đọc rule ID, source/sink trace, CFG, call graph, abstract values và bytecode location.
6. Kiểm tra classpath, JDK, compiler flags, generated code, annotations và framework models.
7. Dùng differential testing giữa source analysis, bytecode analysis, analyzer versions và full/incremental runs.
8. Phân loại false positive, false negative, model gap, configuration error và analyzer defect.
9. Viết bug report có input, expected/actual result, logs và artifact provenance.
10. Xây regression fixture để ngăn lỗi analyzer hoặc model tái diễn sau upgrade.

## 2. Bốn nhóm nguyên nhân cần tách biệt

Khi một finding có vẻ sai, đừng vội kết luận tool bị lỗi. Trước hết chia giả thuyết:

| Nhóm | Nguyên nhân | Ví dụ | Bằng chứng cần tìm |
|---|---|---|---|
| **Code defect** | Chương trình thực sự vi phạm property | Dereference có thể nhận null | Feasible path, caller, contract, test |
| **Model/config defect** | Analyzer hiểu sai hoặc thiếu ngữ nghĩa của môi trường/API | Sanitizer chưa được khai báo; annotation bị bỏ qua | Model, classpath, rule config, scope |
| **Analyzer defect** | Parser, CFG, call graph, abstract domain, solver hoặc rule implementation sai | Nhánh infeasible vẫn được coi reachable | MRE, IR/trace, version comparison, regression |
| **Input/build defect** | Analyzer nhận sai hoặc thiếu artifact/metadata | Bytecode cũ, thiếu dependency, generated sources chưa tạo | Commit/digest, JDK, build logs, classpath |

Có thể bổ sung trạng thái **unknown/inconclusive** khi bằng chứng chưa đủ. Không ép mọi finding vào false positive hay true positive ngay từ đầu.

### 2.1. Phân biệt ba câu hỏi

- **Code defect:** Nếu mô hình hóa đúng hành vi runtime và assumptions, có đường thực thi nào vi phạm property không?
- **Model/config defect:** Analyzer có được cung cấp đúng contracts, source/sink, sanitizer, classpath và rule settings không?
- **Analyzer defect:** Với input và model đúng, engine có tính toán đúng theo semantics mà nó tuyên bố hỗ trợ không?

Nếu build dùng bytecode cũ, đó là input/build defect; không thể kết luận analyzer sai chỉ từ report ấy.

## 3. Quy trình điều tra tổng thể

~~~mermaid
flowchart TD
    A["Lưu finding và scan provenance"] --> B["Tái chạy trên đúng commit/artifact"]
    B --> C{"Kết quả tái hiện?"}
    C -->|No| D["Kiểm tra cache, build, scope và môi trường"]
    C -->|Yes| E["Rút gọn thành MRE"]
    D --> B
    E --> F["Thêm positive/negative controls"]
    F --> G["Kiểm tra source, CFG, call graph, trace"]
    G --> H{"Model/config đúng?"}
    H -->|No| I["Sửa model/config rồi chạy lại"]
    H -->|Yes| J["Đối chiếu analyzer version/engine output"]
    I --> K["Phân loại và ghi evidence"]
    J --> K
    K --> L["Tạo regression fixture hoặc analyzer bug report"]
~~~

Quy trình này cố ý tách **tái hiện** khỏi **giải thích**. Một finding không tái hiện được trước hết cần điều tra commit, artifact, cache, scan scope và môi trường; chưa nên gắn nhãn false positive.

## 4. Bảo toàn bằng chứng trước khi thử sửa

Trước khi rút gọn code hoặc đổi cấu hình, lưu một bản chụp của lần scan gốc.

Thông tin tối thiểu:

| Nhóm | Dữ liệu |
|---|---|
| Source | Repository, commit, branch/merge base, dirty working tree |
| Build | Gradle/Maven version, task/goal, compiler options |
| Runtime/toolchain | JDK vendor/version, OS, architecture nếu liên quan |
| Dependencies | Lockfile, resolved classpath, dependency digests |
| Analyzer | Name, version, edition, plugin version |
| Rules | Rule ID, ruleset digest, severity mapping, custom queries |
| Models | Annotations, nullness contracts, source/sink/sanitizer models |
| Scope | Modules, source sets, generated sources, exclusions |
| Execution | Command, exit code, timeout, memory budget, COMPLETE/PARTIAL |
| Output | Raw report, normalized finding, trace, logs, artifact digest |
| Cache | Enabled/disabled, cache key/version, hit/miss, restored result |

### 4.1. Không chỉ lưu screenshot

Screenshot hữu ích để trao đổi, nhưng không đủ để tái hiện. Cần giữ raw report hoặc structured output, log và identity của input. Nếu finding có source-to-sink trace, lưu cả related locations và rule metadata.

### 4.2. Xác nhận report thuộc đúng build

Một file report cũ có thể vẫn nằm trong thư mục build sau khi compilation thất bại. Kiểm tra timestamp, commit ID, artifact digest và task execution status. Không được lấy một XML còn tồn tại rồi coi đó là report của lần chạy hiện tại.

### 4.3. Chạy lại một lần có kiểm soát

Tái chạy cùng command/config trên cùng commit. Nếu lần hai không còn finding, kiểm tra:

- Build có thật sự chạy lại không?
- Analyzer có dùng cache không?
- Có module/task nào bị skipped?
- Dependency resolution có thay đổi?
- Generated sources có được tạo?
- Report có bị ghi đè hoặc đọc nhầm path?

Khi cần chẩn đoán cache, thực hiện một run có cache disabled hoặc dùng cache namespace mới theo cách tool hỗ trợ. Không xóa cache dùng chung tùy tiện; hãy ghi lại cách bypass để có thể hoàn nguyên.

## 5. Minimal reproducible example (MRE) là gì?

MRE là **tập input nhỏ nhất vẫn tái hiện đúng hiện tượng cần điều tra**. Hiện tượng có thể là:

- Analyzer báo một finding không hợp lý;
- Analyzer bỏ sót một lỗi đã biết;
- Source analysis và bytecode analysis cho kết quả khác nhau;
- Kết quả đổi khi nâng JDK/analyzer/ruleset;
- Incremental scan khác full scan;
- Một model/annotation khiến warning xuất hiện hoặc biến mất.

Một MRE tốt gồm:

1. Source tối thiểu cần thiết;
2. Dependencies hoặc stubs cần thiết;
3. Build/configuration cần thiết;
4. Analyzer và rule version;
5. Command có thể copy chạy;
6. Expected result;
7. Actual result;
8. Scan status và logs;
9. Positive/negative control nếu có.

### 5.1. MRE phải giữ semantics liên quan

Nếu lỗi chỉ xuất hiện khi method được gọi qua interface, đừng xóa interface trong lúc rút gọn. Nếu taint path đi qua framework callback, cần giữ callback/model liên quan. Nếu bytecode bug chỉ xuất hiện sau compiler transformation, cần giữ compiler version và build options.

Mục tiêu là loại bỏ phần **không ảnh hưởng đến hiện tượng**, không phải viết lại chương trình thành một ví dụ khác có hình thức tương tự.

### 5.2. Hai dạng MRE

- **Source-level MRE:** giữ Java source, annotations, contracts, rule configuration và dependency stubs. Hữu ích cho AST, type resolution và source data flow.
- **Bytecode-level MRE:** giữ class/JAR tối thiểu, JDK/compiler settings và dependency artifacts. Hữu ích khi lỗi liên quan bytecode instructions, stack frames, synthetic methods, bridge methods hoặc debug line tables.

Có trường hợp cần cả hai để xác định lỗi nằm ở compiler output hay bytecode analyzer.

## 6. Rút gọn MRE bằng delta debugging

Một repository lớn thường có nhiều module, plugins và dependencies. Rút gọn từng bước giúp xác định thành phần nào thực sự cần thiết.

Quy trình:

1. Tạo branch/worktree hoặc bản sao cô lập từ commit gốc.
2. Ghi lại một lệnh xác định warning có/không.
3. Loại module không liên quan, chạy lại.
4. Loại class/package không liên quan, chạy lại.
5. Rút gọn method bodies, chạy lại.
6. Loại dependencies từng cái một; nếu cần thì thay bằng stub giữ đúng contract.
7. Rút gọn annotations/configuration nhưng giữ rule behavior.
8. Lặp đến khi không thể bỏ thêm thành phần mà vẫn tái hiện.

### 6.1. Giữ một oracle ổn định

Định nghĩa oracle rõ:

~~~text
REPRODUCES = report contains rule R
              at method M
              with the relevant trace/property
              and scan status COMPLETE
~~~

Với false negative:

~~~text
REPRODUCES = known-bad path exists in fixture
              but rule R produces no finding
              and required scan status is COMPLETE
~~~

Không dùng điều kiện quá lỏng như “command exit code bằng 0”; nhiều scanner trả exit code 0 dù có findings, và một số report có thể được tạo trước khi task thất bại.

### 6.2. Thuật toán rút gọn khái niệm

~~~text
candidate = originalProject
chunks = partition(candidate)

for each chunk in chunks:
    trial = candidate without chunk
    if buildIsValid(trial) and oracle(trial):
        candidate = trial
        restart reduction

if no chunk can be removed:
    reduce smaller syntax/dependency/config units
~~~

Đây là pseudocode minh họa. Với MRE bytecode, đơn vị rút gọn có thể là class, method, field, annotation hoặc dependency entry.

### 6.3. Rút gọn không được làm mất điều kiện lỗi

Các lỗi thường gặp khi minimize:

- Xóa annotation khiến analyzer chuyển sang trạng thái unknown;
- Bỏ một caller làm mất đường data flow;
- Thay implementation bằng stub có contract khác;
- Xóa exception path làm resource warning biến mất;
- Đổi compiler target làm bytecode khác;
- Dùng dependency version khác;
- Chuyển method thành static và làm mất dynamic dispatch.

Sau mỗi lần rút gọn, kiểm tra cả **build validity** và **oracle**, không chỉ việc source vẫn compile.

## 7. Positive control và negative control

Một MRE chỉ có case đang lỗi chưa đủ để biết analyzer hoạt động đúng ở các tình huống gần kề. Hãy thêm:

- **Positive control:** case chắc chắn phải phát hiện theo semantics/rule đã chọn.
- **Negative control:** case tương tự nhưng có guard/contract/sanitization hợp lệ, không nên báo.
- **Boundary control:** case phụ thuộc assumption hoặc unsupported model, kết quả cần được diễn giải riêng.

Ví dụ nullness:

~~~java
final class NullnessFixture {
    // Positive control: null is a feasible input.
    static int unsafeLength(String value) {
        return value.length();
    }

    // Negative control: the null path exits before dereference.
    static int safeLength(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }
}
~~~

Nếu analyzer báo cả hai, có thể rule/path analysis thiếu precision hoặc contract/config không đúng. Nếu không báo cả hai, có thể rule chưa bật, scope sai hoặc analyzer không phân tích source set ấy. Chỉ case pair này chưa đủ chứng minh analyzer defect; cần kiểm tra model và execution.

### 7.1. Control phải cùng điều kiện chạy

Đừng chạy positive case trên source analyzer và negative case trên bytecode analyzer khác version rồi so trực tiếp. Giữ cùng:

- Analyzer/rule version;
- JDK/compiler settings;
- Dependencies;
- Scan scope;
- Model/configuration;
- Cache mode hoặc provenance tương đương.

## 8. Đọc bằng chứng từ analyzer

Sau khi có MRE, đọc finding như một kết luận có điều kiện, không chỉ đọc message.

Thông tin cần mở:

- **Rule identity:** rule ID, version, category và property mà rule kiểm tra;
- **Primary location:** vị trí analyzer chọn để hiển thị;
- **Related locations:** source, sink, caller, declaration hoặc assignment liên quan;
- **Trace/path:** chuỗi bước dẫn đến finding;
- **Abstract state:** nullness, taint, points-to, resource ownership hoặc range state nếu engine cung cấp;
- **Path conditions:** điều kiện nhánh mà analyzer cho là khả thi;
- **Call context:** call targets, method summaries, recursion và dispatch;
- **Confidence/severity:** cách tool đánh giá, không tự động là ground truth;
- **Suppression/baseline state:** finding có bị filter hoặc match policy không?

### 8.1. Trace không phải bằng chứng runtime tuyệt đối

Một taint trace có thể mô tả:

~~~text
HTTP request parameter
    -> Controller.search(name)
    -> Service.lookup(name)
    -> Repository.buildQuery(name)
    -> Statement.executeQuery(sql)
~~~

Trace cho biết analyzer đã nối các bước theo model của nó. Reviewer vẫn phải xác minh:

- Entry point có được đăng ký trong framework không?
- Call edge có reachable trong deployment config không?
- Value có thật sự giữ taint qua transformation không?
- Có sanitizer hợp lệ ở đúng context không?
- Sink có thực thi câu lệnh động không?

Ngược lại, không tái tạo được khai thác trong một unit test không chứng minh trace sai; test có thể chưa đi qua input/path cần thiết.

### 8.2. Đọc CFG và exceptional edges

Với nullness hoặc resource lifecycle, mở CFG nếu có. Kiểm tra:

- Branch condition và true/false successors;
- Early returns và throws;
- Exceptional edges;
- Finally blocks và try-with-resources lowering;
- Phi/join nodes hoặc abstract state merges;
- Loop back-edges;
- Call/return summaries.

Ví dụ:

~~~java
static int length(String value) {
    if (value == null) {
        throw new IllegalArgumentException("value");
    }
    return value.length();
}
~~~

CFG đúng phải cho thấy nhánh null kết thúc bằng exception trước phép dereference. Nếu analyzer vẫn báo một path từ nhánh null đến `value.length()`, hãy giữ CFG/IR dump và MRE; đây có thể là engine defect hoặc frontend mapping defect. Nhưng trước tiên xác minh đúng method overload và bytecode artifact.

### 8.3. Join và abstract interpretation

Trong data-flow analysis, analyzer có thể hợp nhất states ở một join point. Ví dụ một may-analysis nullness có thể giữ khả năng null nếu một nhánh gán null và nhánh kia gán non-null:

\[
IN[n] = \bigsqcup_{p \in pred(n)} OUT[p]
\]

Một warning bảo thủ sau join có thể là **false positive do precision giới hạn**, không nhất thiết là implementation bug. Cần phân biệt:

- Abstract domain cố ý over-approximate;
- Path correlation bị mất do non-relational domain;
- Widening cắt bớt thông tin;
- Solver không đạt fixed point;
- Transfer/join implementation sai.

Chỉ trường hợp cuối (hoặc vi phạm semantics được tool cam kết) mới là bằng chứng mạnh của analyzer defect. Precision limitation có thể là trade-off đã biết, nhưng vẫn cần ghi nhận nếu ảnh hưởng workflow.

## 9. Xác định model/configuration có đúng không

Một analyzer chỉ có thể suy luận tốt nếu nó hiểu contracts và API semantics liên quan.

### 9.1. Nullness annotations và contracts

Ví dụ:

~~~java
interface UserDirectory {
    @Nullable
    User find(String id);
}

User load(UserDirectory directory, String id) {
    User user = directory.find(id);
    return user.getName();
}
~~~

Nếu `find` thực sự có thể trả null, finding ở `getName` là đúng. Nếu API thực tế bảo đảm non-null nhưng annotation bị thiếu hoặc sai, analyzer có thể báo warning thừa. Cần:

- Xác minh contract từ implementation/docs/tests;
- Kiểm tra annotation package mà tool hỗ trợ;
- Kiểm tra @Nullable, @NonNull, defaults và override consistency;
- Xem analyzer có nhận annotation dependency từ classpath không;
- Không thêm @NonNull chỉ để dập warning nếu runtime có thể trả null.

Annotation phải phản ánh contract thật. Dùng annotation sai có thể tạo **false negative** nguy hiểm.

### 9.2. Taint sources, sinks và sanitizers

Một security analyzer thường cần models:

| Thành phần | Ví dụ | Sai lệch nếu thiếu/sai |
|---|---|---|
| Source | HTTP parameter, message payload | Thiếu source có thể bỏ sót lỗi |
| Sink | JDBC dynamic SQL, process execution | Thiếu sink có thể bỏ sót đích nguy hiểm |
| Sanitizer | Encoder/validator đúng context | Thiếu sanitizer gây FP; khai báo sai gây FN |
| Propagator | String builder, DTO, wrapper | Thiếu propagation làm đứt trace |
| Framework entry point | Controller, listener, scheduled job | Thiếu entry point làm call graph thiếu |
| Trust boundary | Authenticated/untrusted input | Phân loại exposure sai |

Một sanitizer cho HTML output không tự làm sạch SQL input. Model sanitizer phải gắn **context** và property phù hợp. Không khai báo một method là sanitizer chung chỉ vì tên method có chữ sanitize.

### 9.3. Resource ownership và lifecycle models

Một method trả `InputStream` có thể chuyển quyền sở hữu cho caller. Nếu analyzer không hiểu ownership contract, nó có thể báo leak tại callee. Ngược lại, model nhầm rằng method luôn đóng stream có thể che leak thật.

Kiểm tra:

- API có chuyển ownership hay giữ ownership?
- Caller có đóng trong normal và exceptional paths?
- Wrapper/decorator có đóng delegate không?
- close() có thể ném exception và làm bỏ qua cleanup khác?
- Async callback có kéo dài lifetime không?
- Model của `AutoCloseable`, streams và framework resources có đúng version?

### 9.4. Classpath, JDK và generated code

Thiếu dependency có thể làm analyzer không resolve được types hoặc call targets. Kiểm tra:

- Compile classpath và runtime classpath khác nhau ở đâu;
- Module path và multi-release JAR;
- Annotation processors và generated source/class files;
- Java language/source/target/release levels;
- JDK vendor/version;
- Reflection, proxies, service loaders và dependency injection;
- Bytecode target và compiler plugin versions.

Nếu analyzer log unresolved symbols, missing classes hoặc partial call graph, không được coi kết quả như full semantic analysis.

### 9.5. Kiểm tra exclusions và rule activation

Một finding “biến mất” có thể do:

- Rule ID bị disable;
- Severity threshold/filter thay đổi;
- Package/file exclusion;
- Test/generated source set bị bỏ khỏi scope;
- Annotation suppression;
- Baseline filtering;
- Report adapter loại record không nhận diện được.

So sánh **effective configuration** của lần chạy hiện tại với lần chạy gốc, không chỉ so file config được commit. Plugin có thể có defaults, environment overrides và CLI flags.

## 10. Khi nào nguyên nhân nằm trong code?

Một finding là code defect khi property bị vi phạm trên một đường thực thi khả thi theo contracts và assumptions đúng.

Ví dụ SQL injection:

~~~java
void lookup(Connection db, String userInput)
        throws SQLException {
    String sql =
        "SELECT id FROM account WHERE name = '" + userInput + "'";
    try (Statement statement = db.createStatement()) {
        statement.executeQuery(sql);
    }
}
~~~

Nếu `userInput` đến từ request không tin cậy và nối vào SQL syntax, finding là đúng. Hướng sửa thường là parameterized query:

~~~java
void lookup(Connection db, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM account WHERE name = ?";
    try (PreparedStatement statement = db.prepareStatement(sql)) {
        statement.setString(1, userInput);
        statement.executeQuery();
    }
}
~~~

Binding tách SQL value khỏi query syntax. Nếu tên bảng/cột là dynamic identifier, placeholder thường không thay thế được identifier; cần allowlist và cấu trúc query an toàn phù hợp.

### 10.1. Kiểm chứng bằng test hỗ trợ, không thay analyzer

Test runtime có thể xác nhận một behavior, nhưng không bao phủ mọi path. Dùng:

- Unit test cho branch/contract;
- Integration test cho framework entry point và database/API;
- Regression test cho case đã tìm ra;
- Property-based/fuzz test khi input space lớn;
- Static analysis lại trên full affected scope.

Nếu một finding là true positive, sửa nguyên nhân và giữ fixture để nó không tái phát.

## 11. Khi nào nguyên nhân nằm trong analyzer?

Một analyzer defect có thể xuất hiện ở nhiều tầng:

| Tầng | Ví dụ lỗi | Bằng chứng gợi ý |
|---|---|---|
| Parser/frontend | Parse sai syntax hoặc annotation | AST/IR sai so với source |
| Type resolution | Chọn nhầm overload hoặc generic type | Resolved symbol không đúng |
| Bytecode frontend | Bỏ qua instruction/synthetic method | Bytecode có instruction nhưng IR thiếu |
| CFG builder | Nhánh/exception edge sai | CFG không khớp semantics |
| Call graph | Thiếu hoặc thêm call target sai | Dynamic dispatch/override mismatch |
| Data-flow transfer | Taint/nullness state cập nhật sai | State trước/sau instruction bất hợp lý |
| Join/domain | Gộp state sai | Abstract value không tuân lattice semantics |
| Fixed-point solver | Dừng quá sớm hoặc không hội tụ đúng | Loop/SCC summary không ổn định |
| Alias/heap model | Nhầm objects hoặc fields | Points-to/heap facts sai |
| Rule implementation | Predicate hoặc sink detection sai | Rule báo ngoài property |
| Reporting/fingerprint | Location/identity sai | Raw finding đúng nhưng output sai |

### 11.1. Precision limitation không tự là bug

Một analyzer có thể chủ động dùng context-insensitive hoặc path-insensitive analysis để giảm chi phí. Nó có thể cảnh báo một path mà runtime không thực hiện được vì mất tương quan giữa nhánh.

Để phân loại:

1. Xem tool có tuyên bố hỗ trợ path/context sensitivity cho scenario không.
2. Kiểm tra documentation/version và configuration.
3. So với positive/negative controls.
4. Kiểm tra abstract states và CFG.
5. Nếu engine hoạt động đúng theo abstraction đã công bố, ghi **precision limitation/known FP**, không gắn bug implementation.
6. Nếu transfer/join/CFG vi phạm semantics mà tool cam kết, tạo analyzer bug report với MRE.

### 11.2. False negative cũng cần bằng chứng mạnh

Nếu analyzer bỏ sót lỗi:

- Xác nhận positive fixture có issue thật;
- Xác nhận rule được bật;
- Xác nhận scan COMPLETE;
- Xác nhận source/sink/framework models;
- Xác nhận artifact và module nằm trong scope;
- Kiểm tra call graph, taint propagation và cache invalidation;
- So với version/profile khác hoặc một analyzer độc lập.

Một warning không xuất hiện vì rule không hỗ trợ property đó là **coverage gap**, không nhất thiết là analyzer bug.

## 12. Input/build defect: kiểm tra source và bytecode có khớp không

Nhiều sự cố thực ra đến từ analyzer đọc sai artifact.

### 12.1. Bytecode cũ sau compilation failure

Ví dụ:

1. Build lần trước tạo `build/classes/.../Service.class`.
2. Source được sửa.
3. Compilation mới thất bại.
4. Bytecode analyzer vẫn đọc class file cũ nếu task wiring không chặn.
5. Report phản ánh code trước sửa.

Cách kiểm tra:

- Commit và source digest;
- Timestamp/digest của class files;
- Task graph và dependency edges;
- Compiler exit status;
- Analyzer input path;
- Report build ID.

Task bytecode analysis phải phụ thuộc vào compilation output hợp lệ của đúng source snapshot.

### 12.2. Source và bytecode có thể khác nhau do compiler

Compiler có thể tạo synthetic/bridge methods, desugar constructs hoặc thay đổi control flow. Vì vậy, source location và bytecode instruction không phải lúc nào cũng ánh xạ 1:1.

Khi báo finding ở bytecode:

- Xác định class/method/descriptor;
- Xem line table có tồn tại và đúng không;
- Kiểm tra synthetic/bridge methods;
- Xác định bytecode target và compiler version;
- Dùng `javap -c -p` hoặc công cụ tương đương để xem instructions khi cần.

Không kết luận analyzer sai chỉ vì line number không trùng source; nhưng location sai có thể là reporting defect cần báo riêng.

### 12.3. Generated code và annotation processing

Nếu một source generator tạo code chứa behavior quan trọng, cần xác định analyzer chạy trước hay sau generation. Một lần scan chỉ đọc source trước generation có thể thiếu code; bytecode scan sau compile có thể nhìn thấy generated classes nhưng thiếu source mapping.

Ghi rõ:

- Generated sources có được tạo không;
- Task generation có thành công không;
- Generated files có nằm trong source set/classpath;
- Có cần scan generated code hay chỉ scan output semantics;
- Exclusions có được áp dụng nhất quán không.

## 13. Differential testing: thay đổi một yếu tố tại một thời điểm

Khi đã có MRE, chạy một ma trận có kiểm soát:

| Lần chạy | Thay đổi duy nhất | Mục đích |
|---|---|---|
| A | Original commit/config/tool | Tái hiện baseline |
| B | Cache bypass | Kiểm tra stale/corrupt cache |
| C | Source model/annotation đúng | Kiểm tra contract/model |
| D | Classpath đầy đủ | Kiểm tra resolution |
| E | Rule/profile bật rõ ràng | Kiểm tra configuration |
| F | Analyzer patch/new version | Kiểm tra regression/version |
| G | Source vs bytecode input | Khoanh vùng frontend |
| H | Full scan vs incremental | Kiểm tra invalidation/scope |

Không thay đồng thời JDK, ruleset và model rồi kết luận nguyên nhân từ kết quả thay đổi; khi nhiều yếu tố đổi cùng lúc, không biết yếu tố nào tạo ra khác biệt.

### 13.1. Bảng quan sát kết quả

~~~text
Run A: original inputs, cache on       -> warning present
Run B: same inputs, cache bypass       -> warning present
Run C: correct contract model          -> warning absent
Run D: original model, newer analyzer  -> warning present
~~~

Nếu kết quả như trên, model/contract là giả thuyết mạnh. Nhưng vẫn cần xác minh model mới phản ánh đúng API contract bằng source/docs/tests. Việc warning biến mất sau một thay đổi không tự chứng minh thay đổi ấy đúng.

### 13.2. Source vs bytecode

Nếu source analyzer không báo nhưng bytecode analyzer báo:

- So sánh rule coverage và input scope;
- Kiểm tra compiler-generated code;
- Xác minh bytecode đến từ đúng source;
- Kiểm tra annotations có bị retention/processing khác;
- Đối chiếu line tables và method descriptors.

Nếu cả hai cùng báo, đó là bằng chứng bổ sung nhưng không độc lập hoàn toàn: hai frontend có thể chia sẻ rule/model hoặc assumptions.

## 14. Ma trận chẩn đoán theo triệu chứng

| Triệu chứng | Giả thuyết đầu tiên | Kiểm tra tiếp theo |
|---|---|---|
| Warning vẫn còn sau khi thêm null guard | Wrong path/override, stale bytecode, summary/model sai | Xác minh caller, CFG, artifact digest |
| Không báo trên positive fixture | Rule off, scope thiếu, source/sink thiếu | Effective config, scan status, trace |
| Báo cả safe và unsafe cases | Precision limit, contract/model thiếu, CFG defect | Negative control, path conditions, abstract states |
| Source scan và bytecode scan khác nhau | Compiler output, frontend/rule coverage | JDK, bytecode, line table, input scope |
| Warning biến mất chỉ khi cache bypass | Cache invalidation hoặc cache entry | Cache key, provenance, serialization |
| Full scan có warning, incremental scan không có | Dependency invalidation/call graph | Changed callee, summaries, affected callers |
| Finding trỏ sai dòng | Debug info/line table hoặc report adapter | Raw location, bytecode offset, generated code |
| Chỉ lỗi trên CI | JDK/classpath/env/config khác local | Toolchain manifest, resolved dependencies |
| Chỉ lỗi ở một tool version | Regression hoặc default/rule change | Golden fixture, release notes, version diff |
| Warning đổi severity nhưng rule không đổi | Mapping/policy/report normalization | Raw severity, mapping version |
| Report rỗng nhưng scanner bị skip | Build/report pipeline defect | Task status, output timestamp, required scope |

Bảng này giúp chọn hướng kiểm tra, không thay thế việc chứng minh nguyên nhân bằng MRE.

## 15. Decision tree: code, model/config hay analyzer?

~~~mermaid
flowchart TD
    A["Finding hoặc missing finding"] --> B["Tái hiện trên đúng input và COMPLETE scan"]
    B --> C{"Tái hiện được?"}
    C -->|No| D["Input/build/cache/scope/environment"]
    C -->|Yes| E["MRE + positive/negative controls"]
    E --> F["Xác minh semantics và đường thực thi"]
    F --> G{"Property bị vi phạm thật?"}
    G -->|Yes| H["CODE DEFECT: sửa code và test"]
    G -->|No hoặc chưa rõ| I["Kiểm tra contracts, models, classpath, rules"]
    I --> J{"Model/config có sai hoặc thiếu?"}
    J -->|Yes| K["MODEL/CONFIG DEFECT: sửa model/config"]
    J -->|No| L["Kiểm tra AST/IR, CFG, call graph, solver"]
    L --> M{"Engine vi phạm semantics đã cam kết?"}
    M -->|Yes| N["ANALYZER DEFECT: báo bug với MRE"]
    M -->|No| O["Known precision/coverage limitation hoặc inconclusive"]
~~~

### 15.1. Thứ tự phân loại

1. **Input/build:** đúng commit, artifact, classpath và scan status chưa?
2. **Code semantics:** đường lỗi có thực sự khả thi không?
3. **Model/config:** tool có hiểu API, framework, annotations và rules không?
4. **Analyzer:** với input/model đúng, engine có vi phạm semantics đã cam kết không?
5. **Limitation/unknown:** bằng chứng có đủ để kết luận không?

Nếu bỏ qua bước đầu, mọi kết luận phía sau có thể dựa trên artifact sai.

## 16. MRE hoàn chỉnh: nullness warning

Tạo một thư mục nhỏ:

~~~text
nullness-mre/
  src/
    NullnessFixture.java
~~~

Nội dung `NullnessFixture.java`:

~~~java
public final class NullnessFixture {
    static int unsafeLength(String value) {
        return value.length();
    }

    static int safeLength(String value) {
        if (value == null) {
            return 0;
        }
        return value.length();
    }

    public static void main(String[] args) {
        System.out.println(safeLength(null));
        System.out.println(unsafeLength("abc"));
    }
}
~~~

Biên dịch bằng JDK có sẵn:

~~~bash
javac -d out src/NullnessFixture.java
java -cp out NullnessFixture
~~~

Kết quả runtime:

~~~text
0
3
~~~

Một nullness analyzer được cấu hình để kiểm tra parameter có thể null **có thể** báo ở `unsafeLength`. Nó không nên báo ở `safeLength` nếu đã chứng minh null branch return trước dereference. Kết quả chính xác còn phụ thuộc contract của parameter và rule semantics.

### 16.1. Cách dùng fixture

- Chạy source analysis và lưu report;
- Chạy bytecode analysis trên class files trong `out`;
- Kiểm tra cả hai methods có nằm trong scope;
- Bật đúng rule null dereference;
- Giữ analyzer version và JDK cố định;
- Thử thêm caller truyền null để xác minh assumptions;
- Nếu tool báo ở safe case, kiểm tra CFG/abstract states;
- Nếu tool không báo ở unsafe case, kiểm tra rule/config/scope trước.

### 16.2. Minimize và mở rộng có kiểm soát

Nếu warning chỉ xuất hiện khi gọi qua interface, thêm interface/caller vào fixture rồi giảm dần. Nếu chỉ xuất hiện với generic/bridge method, giữ type parameters và compiler target. Nếu chỉ xuất hiện khi dependency model được load, giữ đúng dependency JAR và version.

MRE nhỏ nhất không nhất thiết chỉ có một file; nó là tập input nhỏ nhất vẫn giữ nguyên điều kiện gây hiện tượng.

## 17. Kiểm tra model bằng một phép thử đối chứng

Giả sử analyzer báo SQL injection vì nó không nhận ra wrapper API trả request parameter. Trước tiên xác minh wrapper thực sự trả dữ liệu untrusted. Sau đó tạo hai fixtures:

~~~java
final class InputCases {
    static String raw(String requestValue) {
        return requestValue;
    }

    static String fixedLiteral() {
        return "constant";
    }
}
~~~

Nếu model/config hỗ trợ khai báo `InputCases.raw` là source, chỉ fixture gọi `raw` nên mang taint. `fixedLiteral` là negative control. Cấu hình model phải theo cú pháp **của analyzer đang dùng**; không copy một schema giả định sang tool khác.

Một sanitizer test cũng cần cặp đối chứng:

- Input chưa sanitize tới sink: positive finding;
- Input được xử lý bằng sanitizer đúng context: expected safe;
- Input được HTML-encode nhưng đi tới SQL sink: vẫn phải được coi untrusted cho SQL.

Nếu khai báo sanitizer sai và finding biến mất, đó là model defect có thể gây false negative.

## 18. Viết bug report cho analyzer có thể hành động được

Một bug report tốt giúp maintainer tái hiện mà không cần clone toàn bộ ứng dụng.

Mẫu:

~~~text
Title:
  False positive / false negative in <rule-id> on <minimal scenario>

Analyzer:
  name, version, edition, plugin version
Runtime/toolchain:
  JDK vendor/version, OS/architecture
Input:
  MRE archive or repository revision
  source and dependency digests
  build command and compiler options
Configuration:
  rule ID and ruleset digest
  models/annotations
  scan scope and exclusions
Execution:
  exact command
  exit status and COMPLETE/PARTIAL
  cache mode
Expected:
  expected finding/no-finding and rationale
Actual:
  actual finding/no-finding, location and trace
Controls:
  positive control result
  negative control result
Evidence:
  raw report, logs, CFG/IR if available
  minimal reproduction steps
Impact:
  missed bug risk or developer noise
~~~

Không đưa secrets, tokens, customer data hoặc proprietary source không được phép vào public issue tracker. Nếu MRE chứa dữ liệu nhạy cảm, tạo bản synthetic giữ semantics và chia sẻ qua kênh được phê duyệt.

### 18.1. Expected result phải có lý do

Không viết đơn giản “expected no warning”. Hãy giải thích semantics:

- Nhánh null return trước dereference;
- Taint input được bind vào SQL parameter;
- Ownership chuyển cho caller và mọi caller path đóng resource;
- Rule không áp dụng cho generated/test code theo policy;
- Method contract bảo đảm non-null và được kiểm chứng.

Expected result phải được reviewer hiểu độc lập với kết quả analyzer.

### 18.2. Phân biệt bug report với feature request

- **Bug:** engine vi phạm semantics/behavior đã cam kết.
- **False-positive report:** engine báo một path không khả thi theo assumptions đã chứng minh.
- **False-negative report:** engine bỏ sót một property có thật trong scope/rule được hỗ trợ.
- **Feature request:** muốn analyzer hỗ trợ framework/model/path sensitivity mới.
- **Documentation issue:** behavior có thể đúng nhưng contract/limitation không được mô tả rõ.

Nếu tool không hỗ trợ framework source mới, đó thường là model/coverage request trước khi là engine bug.

## 19. Tạo regression test cho MRE

Một MRE đã xác định root cause nên trở thành fixture có thể chạy lại khi:

- Nâng analyzer version;
- Thay JDK/compiler;
- Sửa source/sink/library models;
- Đổi rule configuration;
- Thay bytecode frontend;
- Refactor CI task wiring.

### 19.1. Golden expectations

Mỗi fixture có thể lưu:

~~~text
fixture/
  src/
    PositiveCase.java
    NegativeCase.java
  config/
    ruleset.xml
    models.yml
  expected/
    findings.json
  README.md
~~~

`findings.json` nên chuẩn hóa fields ổn định như rule ID, method/symbol, issue identity và severity mapping version. Không nên golden-test toàn bộ report bytes nếu timestamps, ordering, absolute paths hoặc tool metadata thay đổi theo môi trường.

### 19.2. Assertions nên đủ cụ thể

Một test có thể kiểm tra:

- Positive fixture có finding thuộc rule family mong đợi;
- Negative fixture không có finding tương ứng;
- Finding location nằm trong expected method;
- Scan status là COMPLETE;
- Không có unresolved symbols bắt buộc;
- Model/config digest đúng;
- Output parser không loại bỏ record.

Nếu test chỉ kiểm tra số lượng findings bằng 1, một finding sai location/rule vẫn có thể làm test pass.

### 19.3. Không biến known limitation thành regression bất ngờ

Nếu analyzer cố ý chưa hỗ trợ reflection path hoặc một framework callback, fixture nên đánh dấu unsupported/expected limitation. Khi tool bổ sung support, chuyển fixture sang expected finding sau review. Giữ lịch sử thay đổi để không nhầm coverage improvement với regression.

## 20. Kiểm tra lệnh và môi trường chạy

Lệnh cụ thể phụ thuộc build tool, plugin và analyzer. Có thể thu thập môi trường nền bằng:

~~~bash
java -version
javac -version
mvn -version
gradle --version
~~~

Chỉ chạy những lệnh tương ứng build system của project. Không cần cài thêm tool chỉ để thu thập version.

### 20.1. Tách build khỏi analyzer

Nếu có thể, xác minh riêng:

1. Clean/compile đúng source snapshot;
2. Kiểm tra artifact output tồn tại và timestamp/digest mới;
3. Chạy analyzer với input artifact tường minh;
4. Lưu raw report;
5. Chạy report normalizer riêng;
6. Chạy baseline/policy evaluator riêng.

Điều này giúp biết lỗi nằm ở compilation, analyzer, report adapter hay quality gate.

### 20.2. Gradle/Maven

Với Gradle, có thể kiểm tra task graph và task execution để xác định analyzer có chạy sau compile hay không. Với Maven, kiểm tra lifecycle phase, plugin goal và output directory. Không giả định tên task/goal của một plugin khác.

Ví dụ placeholder:

~~~bash
./gradlew clean compileJava <analyzer-task>
mvn clean compile <analyzer-goal>
~~~

`<analyzer-task>` và `<analyzer-goal>` phải được thay bằng tên thực của plugin đang dùng. Không copy nguyên lệnh placeholder để chạy.

### 20.3. Cache và incremental mode

Để kiểm tra stale results:

- Lưu kết quả run với cache bật;
- Chạy lại cùng inputs để xác minh repeatability;
- Bypass cache bằng cơ chế được tool hỗ trợ;
- Thay một dependency/model/rule input có kiểm soát;
- So sánh full analysis và incremental analysis;
- Kiểm tra findings được phục hồi khi cache hit;
- Xác nhận partial/timeout không được lưu như complete.

Nếu chỉ cache bypass mới cho kết quả đúng, điều tra key/invalidation/provenance trước khi chỉnh rule.
## 21. Những kết luận sai thường gặp

| Kết luận vội | Vì sao sai | Cách xử lý |
|---|---|---|
| “Không tái hiện runtime nên là false positive” | Test có thể chưa đi qua path/inputs cần thiết | Kiểm tra CFG, call path và assumptions |
| “Warning biến mất sau khi thêm annotation nên model đúng” | Annotation có thể khai báo sai contract | Xác minh implementation và callers |
| “Hai analyzer không đồng ý, một tool chắc chắn sai” | Rule scope, abstraction và models có thể khác | Mapping semantics và chạy controls |
| “Source scan sạch, bytecode scan báo sai” | Compiler output hoặc rule coverage khác | Xác minh artifact và frontend |
| “Build thành công nên scan complete” | Analyzer task có thể bị skipped/partial | Kiểm tra scanner status và report provenance |
| “Exit code 0 nghĩa không có findings” | Nhiều tool trả 0 khi có warnings | Đọc structured report |
| “Finding không còn nghĩa là fixed” | Có thể do suppression, exclusion hoặc fingerprint đổi | Kiểm tra scope và scan evidence |
| “Thêm sanitizer model luôn là fix” | Model sai có thể che source-to-sink path | Test positive/negative theo context |
| “MRE càng ngắn càng tốt” | Rút gọn quá mức có thể làm mất semantics | Giữ oracle và build validity |
| “Tool báo nhiều nghĩa là analyzer defect” | Có thể code có nhiều lỗi thật hoặc ruleset rộng | Adjudicate từng issue |
| “Chỉ cần đổi version để xác nhận bug” | Version mới có thể đổi defaults/config | Cố định config và golden fixtures |
| “Full scan khác incremental nghĩa là incremental bug” | Input, cache, budgets có thể khác | So manifest và normalized findings |

## 22. Bài tập thực hành

### Bài 1 — Phân loại nguyên nhân

Một nullness warning vẫn xuất hiện sau khi developer thêm guard. Report có commit mới nhưng bytecode timestamp cũ.

**Hỏi:** Giả thuyết nào nên kiểm tra đầu tiên? Có đủ bằng chứng để kết luận analyzer defect không?

### Bài 2 — Tạo MRE

Một repository có 40 modules. Warning chỉ xuất hiện trong `payment-service` khi gọi qua một interface.

**Hỏi:** Nên rút gọn theo thứ tự nào? Thành phần nào phải giữ nếu call dispatch là điều kiện gây lỗi?

### Bài 3 — Positive và negative control

Một rule nullness báo ở cả method có dereference trực tiếp và method đã return khi null.

**Hỏi:** Hai fixtures cần đóng vai trò gì? Những điều kiện chạy nào phải giống nhau?

### Bài 4 — Missing source model

Một SQL injection không được báo. HTTP request đi qua custom wrapper trước khi đến repository. Analyzer không nhận diện wrapper là source.

**Hỏi:** Đây là code defect, model/config defect hay analyzer defect? Cần chứng minh gì trước khi sửa model?

### Bài 5 — Sanitizer khai báo sai

Team khai báo một HTML encoder là sanitizer cho SQL. Sau đó SQL injection warning biến mất.

**Hỏi:** Vì sao đây là model defect nghiêm trọng? Nên tạo control nào?

### Bài 6 — CFG có nhánh exception

Analyzer báo dereference sau một nhánh đã throw. CFG dump không có exceptional/normal edges như kỳ vọng.

**Hỏi:** Cần kiểm tra input nào trước? Khi nào có thể gửi analyzer bug?

### Bài 7 — Source/bytecode mismatch

Source analysis không báo, bytecode analysis báo trên một synthetic bridge method.

**Hỏi:** Những thông tin compiler/bytecode nào cần thu thập?

### Bài 8 — Resource ownership

Một method mở stream và trả về caller. Caller đóng trong normal path nhưng không đóng khi một callback ném exception.

**Hỏi:** Có thể coi finding là false positive không? Cần phân tích path nào?

### Bài 9 — Stale cache

Một warning chỉ biến mất khi bypass cache. Full scan với cache off báo đúng positive fixture.

**Hỏi:** Giả thuyết root cause và dữ liệu cần kiểm tra?

### Bài 10 — Incremental/full khác nhau

Full scan tìm SQL taint qua callee đã sửa; incremental scan không tìm thấy.

**Hỏi:** Cần kiểm tra dependency invalidation và call graph ra sao?

### Bài 11 — Unsupported rule

Một style checker không có interprocedural taint analysis. Nó không báo SQL injection trong fixture.

**Hỏi:** Có thể gọi đây là false negative của analyzer không?

### Bài 12 — False positive hay precision limitation?

Một path chỉ xảy ra khi hai branch conditions mâu thuẫn; analyzer dùng non-relational abstract domain và mất correlation.

**Hỏi:** Đây có thể là limitation gì? Khi nào mới là implementation defect?

### Bài 13 — Report location sai

Finding đúng nhưng line number trỏ vào method khác sau compilation.

**Hỏi:** Cần xem source map, line table, bytecode offset hay rule logic trước?

### Bài 14 — Missing dependency

Log có unresolved class và call graph incomplete, nhưng tool vẫn tạo report.

**Hỏi:** Có được adjudicate finding absence như evidence không? Scan status nên là gì?

### Bài 15 — Rule disabled

Một positive control không báo vì ruleset profile của CI tắt rule, trong khi IDE bật.

**Hỏi:** Đây là analyzer defect hay configuration drift? Cần chuẩn hóa gì?

### Bài 16 — MRE không còn compile

Khi rút gọn, bạn xóa một interface và warning biến mất. Sau đó build cũng không còn compile.

**Hỏi:** Có thể kết luận interface không liên quan không? Cần thay đổi cách minimize thế nào?

### Bài 17 — Bug report thiếu expected rationale

Bug report chỉ ghi “tool báo sai” và đính kèm screenshot.

**Hỏi:** Cần bổ sung trường nào để maintainer tái hiện và xác định semantics?

### Bài 18 — Chọn regression assertions

Một fixture có 2 findings đúng, nhưng test chỉ assert report có đúng 2 records. Một finding sai rule/location thay cho finding đúng vẫn làm test pass.

**Hỏi:** Nên assert fields nào?

## 23. Gợi ý lời giải

**Bài 1.** Kiểm tra artifact/build trước. Bytecode timestamp cũ cho thấy analyzer có thể đọc class cũ; chưa có cơ sở kết luận engine sai. Compile đúng commit rồi scan lại.

**Bài 2.** Chốt commit, xác định module, interface, implementation, callers và dependencies; rút gọn modules/classes/methods nhưng giữ interface dispatch và call graph liên quan. Mỗi lần phải build được và giữ oracle.

**Bài 3.** Method dereference trực tiếp là positive control; method guard-return là negative control. Dùng cùng analyzer/rule version, JDK, classpath, scope, model và cache policy.

**Bài 4.** Trước hết là model/config coverage gap nếu tool cho phép custom source models. Xác minh wrapper trả dữ liệu untrusted, source có reachable, sink đúng và rule hỗ trợ custom models. Nếu model đúng mà engine vẫn không propagate, mới điều tra analyzer.

**Bài 5.** HTML encoding không làm sạch SQL syntax; model sai có thể tạo false negative. Dùng positive case HTML-encoded input tới SQL sink và negative case parameterized query; model phải phân biệt context.

**Bài 6.** Xác minh đúng source/bytecode, compiler, method overload, exception edges và artifact digest. Nếu MRE nhỏ cho thấy CFG builder sai theo semantics được hỗ trợ, gửi bug với CFG/IR dump và expected edges.

**Bài 7.** Thu JDK/compiler version, target/release, class file, method descriptor, synthetic/bridge flags, line table và disassembly. So source mapping với bytecode offset.

**Bài 8.** Chưa thể coi false positive. Phân tích cả normal và exceptional callback paths, ownership transfer, cancellation và cleanup. Nếu một path không đóng resource, finding có thể đúng.

**Bài 9.** Cache key/invalidation hoặc cached report provenance có vấn đề. Kiểm tra key inputs, tool/model/ruleset version, cache serialization, hit metadata, restored findings và so full scan.

**Bài 10.** Kiểm tra callee summary có được invalidated, callers có nằm trong dependency graph, SCC/recursive summaries có được tính lại và incremental run có dùng cùng inputs/budgets.

**Bài 11.** Không. Nếu tool không hỗ trợ property/rule đó, đây là unsupported coverage gap/NOT_EVALUATED, không phải false negative theo cam kết tool.

**Bài 12.** Có thể là path-sensitivity limitation của non-relational domain. Nếu tool công bố limitation này, ghi known FP/precision limit; nếu join/transfer sai so với semantics cam kết, điều tra implementation defect.

**Bài 13.** Xem raw finding, class/method/descriptor, bytecode offset, line table và report adapter. Nếu rule detection đúng nhưng mapping sai, phân loại reporting/location defect.

**Bài 14.** Không. Missing class khiến scan incomplete hoặc partial; finding absence không có giá trị kết luận cho phần call graph chưa resolve. Sửa classpath và chạy lại.

**Bài 15.** Configuration drift. So effective ruleset giữa IDE/CI, pin config digest và test positive control trên cả hai môi trường.

**Bài 16.** Không. Việc xóa interface làm thay đổi semantics và build invalid; không thể dùng run ấy làm oracle. Khôi phục compile, giữ interface tối thiểu và tiếp tục rút gọn callers/implementations.

**Bài 17.** Bổ sung tool/version, JDK, commit, dependency/classpath, ruleset/rule ID, scan scope/status, exact command, expected rationale, actual trace/location, positive/negative controls, logs và MRE.

**Bài 18.** Assert từng rule ID, method/symbol, normalized severity, location hoặc fingerprint ổn định, expected trace/property và COMPLETE status; kiểm tra positive/negative cases riêng thay vì chỉ đếm records.
## 24. Checklist khi điều tra một finding

### Trước khi rút gọn

- [ ] Đã lưu raw report, rule ID, trace và logs?
- [ ] Đã ghi commit, dependency lockfile, JDK, analyzer/ruleset versions?
- [ ] Đã xác nhận scan COMPLETE và scope chính xác?
- [ ] Đã lưu class/JAR digest và build task status nếu phân tích bytecode?
- [ ] Đã ghi cache mode và baseline/suppression filtering?

### Khi tạo MRE

- [ ] Có oracle rõ cho finding hoặc missing finding?
- [ ] MRE vẫn compile/build đúng toolchain?
- [ ] Đã giữ interface/caller/framework/exception path cần thiết?
- [ ] Đã thêm positive và negative controls?
- [ ] Mỗi lần minimize chỉ thay đổi một yếu tố có kiểm soát?
- [ ] Dependencies/stubs giữ đúng contract?

### Khi phân loại nguyên nhân

- [ ] Code path có thực sự khả thi?
- [ ] Annotation/API ownership contract có đúng?
- [ ] Source/sink/sanitizer/propagator models có đầy đủ và đúng context?
- [ ] Classpath, generated code, JDK và bytecode có đúng?
- [ ] Rule/profile/exclusions có giống lần chạy gốc?
- [ ] CFG, call graph, abstract states và fixed point có hợp lý?
- [ ] Full/incremental và cache-on/cache-bypass có khác nhau?
- [ ] Tool có cam kết hỗ trợ scenario đang kiểm tra?

### Khi kết thúc

- [ ] Finding được phân loại code/model/config/analyzer/input/limitation/unknown?
- [ ] Có evidence và reviewer rationale?
- [ ] Có MRE được phép chia sẻ?
- [ ] Có regression fixture/golden expectation?
- [ ] Có issue/feature request/documentation update đúng loại?
- [ ] Có bảo vệ secrets và dữ liệu nhạy cảm?
- [ ] Có xác minh lại trên toolchain và scope thực tế?

## 25. Tổng kết

- Một warning khó hiểu cần được điều tra bằng **MRE và bằng chứng tái lập**, không chỉ dựa vào screenshot hoặc cảm giác.
- Hãy phân biệt **code defect**, **model/config defect**, **analyzer defect** và **input/build defect**; nếu chưa đủ dữ kiện, ghi unknown/inconclusive.
- Trước khi minimize, lưu commit, JDK, dependencies, analyzer/ruleset versions, scope, raw report, trace và cache provenance.
- MRE phải giữ đúng semantics tạo ra hiện tượng; sau mỗi bước rút gọn, kiểm tra build validity và oracle.
- Positive/negative controls giúp phát hiện rule off, model gap, false positives và false negatives.
- Trace, CFG, call graph, abstract states và exceptional edges là bằng chứng để hiểu kết luận của analyzer, nhưng cần đối chiếu contracts và reachability.
- Model nullness, taint sources/sinks/sanitizers và resource ownership phải phản ánh API semantics thật; model sai có thể gây cả FP lẫn FN.
- Source/bytecode mismatch, stale class files, missing classpath và generated code thường là lỗi input/build chứ chưa phải analyzer defect.
- Chỉ báo bug analyzer khi MRE cho thấy engine vi phạm semantics/behavior đã cam kết; precision limitation hoặc unsupported coverage cần được ghi đúng tên.
- Mỗi MRE đã xác định nguyên nhân nên trở thành regression fixture với assertions cụ thể, không chỉ kiểm tra số lượng findings.
- Bug report tốt cần exact command, expected rationale, actual trace, scan status, controls, logs và input provenance.

**Câu hỏi then chốt:** “Với đúng source, bytecode, dependencies và models, analyzer có đang phản ánh một đường thực thi hợp lệ không; nếu không, bằng chứng nhỏ nhất nào chứng minh sai lệch nằm ở code, model/config hay chính engine?”
















