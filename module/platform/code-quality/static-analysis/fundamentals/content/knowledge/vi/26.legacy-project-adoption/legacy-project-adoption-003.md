# Phân loại kết quả ban đầu và xác lập tồn đọng được rà soát

## 1. Quét lần đầu không phải là danh sách việc phải sửa ngay

Khi đưa phân tích tĩnh vào một dự án Java đã tồn tại nhiều năm, lượt quét đầu tiên thường tạo ra một danh sách dài: cảnh báo null dereference, SQL injection, resource leak, API lỗi thời, code smell, độ phức tạp cao, cùng nhiều finding có thể trùng nhau hoặc phụ thuộc cấu hình runtime. Một phần là lỗi thật; một phần là cảnh báo bảo thủ; một phần thuộc thư viện, code sinh tự động hoặc module không còn được triển khai. Nếu coi mọi dòng trong report là một lỗi mới phải sửa ngay, nhóm có thể bị quá tải và mất niềm tin vào công cụ.

Mục tiêu của lần quét đầu tiên là **lập bản kiểm kê có thể kiểm chứng**, phân loại từng kết quả theo bằng chứng và xác lập **tồn đọng đã được rà soát** (reviewed baseline/backlog). Sau đó nhóm mới quyết định issue nào phải sửa, issue nào chấp nhận có thời hạn, issue nào là false positive, issue nào cần thêm thông tin và issue nào ngoài phạm vi.

Bài **Phân loại kết quả ban đầu và xác lập tồn đọng được rà soát** thuộc chương **Áp dụng dự án cũ** trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài tập trung vào việc đưa nguyên lý phân tích tĩnh mã nguồn/bytecode Java vào một codebase legacy: đóng băng cấu hình scan, chuẩn hóa findings, phân biệt finding với root cause, xác minh nullness/taint/CFG/call path, quản lý false positive và unknown, gán ownership, đánh giá rủi ro, lập baseline và theo dõi backlog qua IDE, build và CI.

Sau bài học, bạn có thể:

- Chuẩn bị một lượt quét ban đầu có phạm vi, revision và cấu hình tái lập.
- Chuẩn hóa findings từ source/bytecode analyzer và phân biệt raw finding với issue cần xử lý.
- Phân loại `CONFIRMED`, `FALSE_POSITIVE`, `DUPLICATE`, `OUT_OF_SCOPE`, `UNKNOWN` và `INCOMPLETE` theo bằng chứng.
- Đánh giá null dereference, SQL taint, resource lifecycle và cảnh báo liên phương thức trong code cũ.
- Ghi nhận issue được chấp nhận hoặc hoãn sửa mà không biến chúng thành false positive.
- Xác lập baseline có version, owner, lý do, thời hạn và chính sách thay đổi.
- Theo dõi nợ cũ, findings mới và chất lượng triage mà không che mất rủi ro.

> **Nguyên tắc:** baseline là bản ghi về những kết quả đã được xem xét tại một revision và theo một cấu hình cụ thể. Nó không phải giấy chứng nhận rằng phần code được đưa vào baseline là an toàn.

## 2. Những thứ cần thống nhất trước lượt quét đầu

Một report chỉ có thể được giải thích nếu biết chính xác **đã quét cái gì, bằng công cụ nào và dưới giả định nào**. Trước khi chạy, hãy ghi lại tối thiểu:

| Nhóm | Thông tin cần cố định |
| --- | --- |
| Source revision | Commit SHA, branch, dirty working tree và thời điểm snapshot. |
| Build | Maven/Gradle wrapper, profiles, tasks, compiler flags, generated source phase. |
| Java toolchain | JDK, source/release level, bytecode target và annotation processors. |
| Scope | Modules, source roots, test roots, generated code, exclusions và entry points. |
| Dependencies | Resolved classpath/module path, JAR versions và repository settings. |
| Analyzer | Tên/phiên bản engine, plugin, rule pack và rule configuration. |
| Models | Framework, source/sink, sanitizer, nullness và library summaries. |
| Execution | Local/CI image, OS, memory/time budget, parallelism và cache state. |
| Output | Format, dedup policy, severity mapping, suppression và baseline behavior. |

Nếu hai lượt quét khác JDK, classpath, profiles hoặc rule version, chênh lệch findings có thể do **môi trường phân tích** chứ không phải do code. Không nên gọi mọi finding mới là regression trước khi loại trừ những thay đổi cấu hình ấy.

### 2.1. Chọn revision đại diện

Chọn một commit ổn định, đã build được và đại diện cho code sẽ triển khai. Nếu working tree có thay đổi chưa commit, cần ghi rõ hoặc tạo snapshot riêng. Lượt quét trên một trạng thái code chưa xác định rất khó tái lập khi triage sau vài tuần.

### 2.2. Chọn đúng artifact và phase

Java source analyzer có thể cần generated sources và symbol resolution. Bytecode analyzer cần class files được build từ đúng source, compiler options và dependencies. Nếu chạy scanner trước annotation processing/code generation, report có thể thiếu implementation hoặc mapper được tạo tự động.

Một build thành công không tự chứng minh scanner đã phân tích mọi module. Cần kiểm tra scanner nhận đúng artifact, module graph và entry points; ghi lại file bị skip, parser errors và unresolved targets.

### 2.3. Phân biệt production code, test và generated code

Đừng loại test/generated code chỉ theo thói quen. Hãy xác định mục tiêu:

- Nếu muốn đánh giá rủi ro production, test fixtures có thể nằm ngoài scope nhưng vẫn cần ghi rõ.
- Nếu test harness hoặc migration tool được dùng trong CI/release, chúng có thể ảnh hưởng supply chain hoặc build integrity.
- Generated code có thể chứa lỗi do template/configuration; đôi khi sửa template mới là nơi xử lý đúng.
- Vendor/third-party source có thể ngoài ownership nhưng vẫn cần ghi nhận nếu được đóng gói và triển khai.

### 2.4. Không biến scan incomplete thành baseline sạch

Nếu build thất bại, parser không hỗ trợ source level, thiếu JAR, unresolved call hoặc analyzer timeout, kết quả phải có trạng thái **incomplete/failed** tương ứng. Không được lưu một snapshot `0 findings` như baseline hoàn chỉnh khi một phần scope chưa được quét.

## 3. Pipeline từ raw report tới reviewed backlog

Một quy trình dễ kiểm soát có thể chia thành các tầng:

```mermaid
flowchart TD
    A["Chốt revision, JDK, build và scope"] --> B["Chạy analyzer và lưu raw report"]
    B --> C["Kiểm tra completeness và coverage"]
    C --> D["Chuẩn hóa rule, vị trí, path và fingerprint"]
    D --> E["Gộp duplicate theo root cause"]
    E --> F["Triage bằng chứng và phân loại"]
    F --> G["Đánh giá severity, owner, actionability"]
    G --> H["Xác lập reviewed baseline"]
    H --> I["Lập backlog có deadline và policy"]
    I --> J["CI theo dõi issue mới và thay đổi issue cũ"]
    C --> K["Incomplete: bổ sung model hoặc quét lại"]
    K --> B
```

Mỗi tầng có trách nhiệm riêng:

1. **Raw report:** lưu những gì analyzer phát ra, không ghi đè bằng dữ liệu đã lọc.
2. **Completeness:** xác minh scanner thực sự chạy đủ scope/rule theo cam kết.
3. **Normalization:** chuẩn hóa định danh, severity, location, path và metadata giữa các phiên bản.
4. **Deduplication:** nhóm những findings có cùng nguyên nhân theo policy.
5. **Triage:** xác minh đúng/sai/unknown bằng chứng.
6. **Risk and ownership:** xác định mức độ, người chịu trách nhiệm và hành động.
7. **Reviewed baseline:** lưu trạng thái đã được quyết định tại revision cụ thể.
8. **Backlog:** theo dõi việc sửa, chấp nhận rủi ro, exception và thời hạn.

Không nên gộp tất cả thành một thao tác “import findings rồi mark as baseline”. Nếu làm vậy, nhóm không còn biết một issue được giữ lại vì đã xác minh, vì bị bỏ qua hay vì scanner chưa chạy được.

## 4. Finding, issue, root cause và action item là các đơn vị khác nhau

Một analyzer có thể báo một finding tại từng sink, từng dereference, từng call path hoặc từng dòng. Nhưng nhóm phát triển thường cần quản lý **nguyên nhân** và **việc sửa**.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Raw finding** | Một kết quả do analyzer phát ra. | Taint path từ `request.name` tới `Statement.executeQuery`. |
| **Normalized finding** | Finding đã chuẩn hóa rule ID, vị trí, path và metadata. | Cùng issue sau khi chuyển report từ hai phiên bản scanner. |
| **Issue** | Đơn vị cần triage/quản lý. | SQL injection ở repository method. |
| **Root cause** | Nguyên nhân gốc có thể tạo nhiều findings. | Helper chung nối input vào SQL string. |
| **Action item** | Công việc sửa/giảm thiểu có owner và deadline. | Thay helper bằng parameterized query, cập nhật callers. |

### 4.1. Một root cause có thể tạo nhiều findings

```java
static void findByName(Statement statement, String name) throws SQLException {
    statement.executeQuery("SELECT id FROM users WHERE name='" + name + "'");
}

static void findByOwner(Statement statement, String owner) throws SQLException {
    statement.executeQuery("SELECT id FROM projects WHERE owner='" + owner + "'");
}
```

Hai method có hai sink và có thể là hai đường khai thác riêng. Nếu cả hai được sinh từ cùng một template/helper lỗi, root cause có thể là một thiết kế truy vấn không an toàn được copy. Tùy mục tiêu, nhóm có thể:

- Giữ hai findings để theo dõi từng sink/path.
- Gộp thành một issue gốc nhưng liên kết cả hai vị trí.
- Tạo một action item sửa helper/template và xác minh cả hai call sites.

**Deduplicate không được làm mất location hoặc path evidence.** Khi sửa root cause, phải xác nhận mọi sink liên quan đã được xử lý; đóng một issue gộp không có nghĩa mọi finding con đã tự động an toàn.

### 4.2. Không gộp chỉ theo message hoặc rule ID

Hai findings cùng rule `SQL_INJECTION` có thể ở hai method, source khác nhau và có fix khác nhau. Gộp chỉ vì cùng message sẽ làm mất thông tin. Fingerprint nên cân nhắc rule ID, sink/call site, root cause/path, source revision và stable code identity; line number một mình dễ thay đổi khi file được format.

### 4.3. Lưu liên kết giữa các lớp

Mỗi issue nên giữ tham chiếu tới raw finding IDs, normalized fingerprints, root cause và action items. Khi analyzer đổi fingerprint sau upgrade, có thể nối issue cũ với finding mới mà không xóa lịch sử.

## 5. Bộ phân loại trạng thái triage

Một trạng thái triage tốt phải nói rõ **đã biết gì và còn chưa biết gì**. Dùng một nhãn “accepted” cho tất cả cảnh báo không muốn sửa sẽ làm lẫn false positive với true positive được chấp nhận vì chi phí hoặc rủi ro.

| Trạng thái | Ý nghĩa | Có tính là lỗi thật? | Có vào backlog? |
| --- | --- | --- | --- |
| `CONFIRMED` | Có bằng chứng vi phạm property theo scope/assumptions. | Có | Có, trừ khi đã sửa và xác minh. |
| `FALSE_POSITIVE` | Rule kết luận sai theo property/oracle đã định. | Không | Không, nhưng lưu lý do/model gap. |
| `DUPLICATE` | Cùng root cause/issue đã được ghi nhận. | Theo issue gốc | Liên kết, không tạo action item trùng. |
| `OUT_OF_SCOPE` | Ngoài scope/ownership được định nghĩa. | Có thể có hoặc chưa xác định | Theo dõi riêng, không âm thầm xóa. |
| `UNKNOWN` | Chưa đủ bằng chứng để xác nhận hoặc bác bỏ. | Chưa kết luận | Có hàng chờ điều tra. |
| `INCOMPLETE` | Analyzer không hoàn tất hoặc thiếu đầu vào cần thiết. | Chưa kết luận | Theo dõi coverage/scan gap. |
| `ACCEPTED_RISK` | Vấn đề thật được chấp nhận có chủ đích, có người phê duyệt và thời hạn. | Có | Có, trong risk register/backlog. |
| `FIXED_PENDING_VERIFY` | Đã sửa theo code review nhưng chưa xác nhận bằng scan/test. | Trạng thái sửa đang chờ | Có cho tới khi verify. |
| `RESOLVED` | Đã sửa và được xác minh theo tiêu chí đóng. | Đã từng có | Lưu lịch sử, không còn active backlog. |

### 5.1. CONFIRMED không đồng nghĩa Critical

`CONFIRMED` nói finding đúng theo rule. Severity có thể Critical, High, Medium, Low hoặc Informational. Không nâng severity chỉ vì finding là true positive; cũng không hạ severity để dễ đưa vào baseline.

### 5.2. FALSE_POSITIVE cần có lý do có thể review

Một finding chỉ nên được đánh dấu false positive khi có bằng chứng như:

- Path condition không khả thi theo mô hình đã xác minh.
- Giá trị không thể đến từ source không tin cậy trong entry points thuộc scope.
- API/symbol bị nhận diện nhầm do thiếu hoặc sai classpath.
- Sanitizer/validator thực sự đáp ứng contract đúng ngữ cảnh.
- Method target hoặc framework callback không thể được gọi trong deployment đã xác định.

“Chưa thấy input xấu”, “đã chạy một vài test không lỗi” hoặc “đoạn này cũ lâu rồi” không phải bằng chứng đủ để đánh dấu FP.

### 5.3. ACCEPTED_RISK giữ nguyên sự thật kỹ thuật

Nếu SQL injection được xác minh nhưng team chưa thể sửa vì phụ thuộc vendor hoặc cần migration lớn, trạng thái đúng là `ACCEPTED_RISK` (hoặc exception tương đương), không phải `FALSE_POSITIVE`. Cần lưu approver, lý do, mitigation, ngày hết hạn và điều kiện mở lại.

### 5.4. UNKNOWN và INCOMPLETE không được tính là clean

Unknown là chưa thể kết luận một finding cụ thể. Incomplete là một phần công việc phân tích không hoàn tất. Cả hai phải hiển thị riêng khỏi negative/false positive. Nếu chuyển chúng thành “no issue”, backlog và metric sẽ đánh giá thấp rủi ro.

## 6. Xác minh finding bằng ngữ nghĩa Java, không chỉ nhìn dòng báo

Một cảnh báo chỉ trở thành issue được xác nhận khi người triage hiểu **rule đang khẳng định điều gì**, đường code liên quan và giả định của analyzer. Cần đọc cả source/bytecode context, caller/callee, exception flow, framework model và cấu hình triển khai khi chúng ảnh hưởng kết luận.

### 6.1. Kiểm tra null dereference bằng CFG và nullness

Ví dụ analyzer báo tại `value.length()`:

```java
static int lengthOrZero(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

Nếu guard và dereference thuộc cùng một method, biến local/parameter không bị thay đổi trên đường sau guard, và không có hiệu ứng làm thay đổi trạng thái liên quan, cảnh báo NPE tại dòng return có thể là **false positive**. Tuy nhiên phải xác minh đúng vị trí, alias/field effects và semantics của rule.

Một trường hợp khác:

```java
static int lengthAfterLog(String value) {
    if (value == null) {
        logMissing();
    }
    return value.length();
}
```

Ở đây nhánh null vẫn đi tới dereference. Finding có thể là **confirmed**. Việc method có một câu lệnh kiểm tra null không chứng minh mọi đường đều được bảo vệ; cần xem CFG và trạng thái dữ liệu tại sink.

### 6.2. Kiểm tra hợp đồng liên phương thức

```java
static String findLabel(String key) {
    if (key == null) return null;
    return key.trim();
}

static int displayLength(String key) {
    return findLabel(key).length();
}
```

Nếu analyzer báo tại `displayLength`, hãy đọc summary/body của `findLabel`. Return có thể null; finding không thể được đánh dấu FP chỉ vì caller không có literal `null`. Cần xét input từ mọi entry point và target thực của method.

Nếu method public được gọi từ plugin hoặc framework callback, call graph chỉ chứa callers nội bộ có thể chưa đủ. Ghi rõ unknown target và assumptions về deployment trước khi kết luận.

### 6.3. Kiểm tra SQL taint theo source, sink và context

```java
static void search(Statement statement, String name) throws SQLException {
    String sql = "SELECT id FROM users WHERE name='" + name + "'";
    statement.executeQuery(sql);
}
```

Một finding SQL injection cần xác minh:

1. `name` có thực sự bắt nguồn từ input không tin cậy theo source model?
2. Giá trị có truyền vào SQL text hoặc cấu trúc query không?
3. Có parameter binding hoặc validation đúng ngữ cảnh không?
4. Sink có phải API thực thi SQL thật, trực tiếp hoặc qua wrapper?
5. Đường đó có reachable trong scope/deployment không?

Một biến có tên `name` không tự là source. Một method có tên `sanitize` không tự là sanitizer. Một lời gọi `execute` không tự là SQL sink. Cần dùng symbol resolution, taint path và library model.

### 6.4. Parameterization phải được xác minh trên đúng statement

```java
static void safeSearch(Connection connection, String name) throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        statement.executeQuery();
    }
}
```

Nếu analyzer báo SQL injection, hãy xác minh query template có placeholder, giá trị user đi vào parameter setter và setter thuộc **cùng statement object** được thực thi. Nếu chỉ nhìn thấy `setString` ở một statement khác, hoặc SQL structure đã nối chuỗi trước `prepareStatement`, thì không thể kết luận an toàn.

Với table/column/order clause động, placeholder thường không thay được identifier. Những giá trị cấu trúc này cần allowlist mapping; việc gọi `PreparedStatement` không tự bảo vệ mọi phần của query.

### 6.5. Resource leak: theo dõi lifecycle và ownership

```java
static void read(Path path) throws IOException {
    InputStream input = Files.newInputStream(path);
    process(input);
}
```

Finding resource leak cần xác định ai sở hữu stream, method `process` có đóng hay nhận ownership hay không, và điều gì xảy ra khi exception xuất hiện. Một `close()` ở method khác không tự chứng minh resource này được đóng; ngược lại, caller có thể chuyển quyền sở hữu hợp lệ cho callee theo contract.

Kiểm tra cả normal và exceptional paths, `try-with-resources`, wrapper stream, callback và transfer-of-ownership. Nếu library contract không rõ, giữ `UNKNOWN` thay vì tự gắn FP.

### 6.6. Rule API deprecated hoặc forbidden có oracle khác

Một cảnh báo gọi API deprecated thường được xác minh bằng symbol/owner/signature và policy version. Nó có thể đúng ngay cả khi đường gọi chưa reachable; policy có thể cấm sự hiện diện của API. Đừng áp dụng tiêu chí path feasibility của vulnerability rule cho một policy rule nếu contract không yêu cầu điều đó.

## 7. Thu thập bằng chứng và ghi quyết định triage

Một quyết định tốt có thể được người khác đọc lại sau vài tháng mà không cần nhớ buổi họp ban đầu. Mỗi finding/issue cần có **bằng chứng và lý do** gắn với trạng thái.

### 7.1. Checklist bằng chứng cho một finding

- Rule ID, rule version, analyzer version và severity gốc.
- File/class/method, source location và sink location nếu có.
- Commit SHA và code snippet đủ để hiểu ngữ cảnh.
- Call path hoặc CFG path, path conditions và exception behavior.
- Source/sink/sanitizer/library models được dùng.
- Classpath, JDK, framework profile và entry points liên quan.
- Finding fingerprint, raw report reference và liên kết duplicate/root cause.
- Lý do kết luận TP, FP, unknown hoặc out-of-scope.
- Người triage, reviewer thứ hai và thời điểm quyết định.

### 7.2. Mẫu ghi quyết định

```yaml
finding_review:
  finding_id: "SAST-2026-00421"
  rule_id: "JAVA_SQL_TAINT"
  source_revision: "commit-sha"
  status: "CONFIRMED"
  severity: "HIGH"
  evidence:
    source: "SearchController.handle.name"
    sink: "SearchRepository.query.executeQuery"
    path: "controller -> service -> repository"
    sanitizer: "none applicable"
  rationale: "Untrusted value is concatenated into SQL text."
  owner: "search-service"
  action: "Use parameter binding for values and allowlist identifiers."
  reviewer: "security-reviewer"
  reviewed_at: "2026-12-14"
```

Đây là **ví dụ schema minh họa**, không phải định dạng bắt buộc của một scanner. Các ID, owner và revision trong ví dụ chỉ là giá trị mẫu. Hệ thống quản lý thực tế cần dùng định danh, trường và workflow phù hợp.

### 7.3. Phân biệt evidence với rationale

Evidence là dữ liệu có thể kiểm tra: call path, code, resolved symbol, annotation, runtime profile, library contract. Rationale là lời giải thích vì sao evidence đó dẫn đến quyết định. Chỉ ghi “reviewed by team” hoặc “looks safe” không đủ để tái kiểm chứng.

### 7.4. Quyết định FP nên chỉ ra model cần sửa

Nếu nhiều false positives đến từ cùng một sanitizer/framework callback chưa được mô hình hóa, hãy ghi nhận **model gap**. Nhóm có thể cải thiện source/sink/summary model và chạy lại; không nên tạo suppression rời rạc ở từng dòng nếu nguyên nhân chung nằm ở model.

Nếu finding chỉ FP do một cấu hình deployment đặc thù, ghi rõ profile/entry point. Khi deployment đổi, exception phải được xem lại.

## 8. Ưu tiên tồn đọng: risk trước, tuổi cảnh báo sau

Sau triage, backlog có thể vẫn lớn. Không nên sắp xếp chỉ theo số lượng, ngày tạo hoặc severity do analyzer gán. Hãy kết hợp **mức độ tác động, khả năng khai thác, exposure, độ tin cậy bằng chứng, ownership và chi phí sửa**.

### 8.1. Các yếu tố ưu tiên

| Yếu tố | Câu hỏi |
| --- | --- |
| Impact | Nếu xảy ra, ảnh hưởng dữ liệu, tính sẵn sàng hoặc tính toàn vẹn đến đâu? |
| Exploitability | Có input attacker kiểm soát? Có cần quyền/điều kiện đặc biệt? |
| Exposure | Endpoint/service có reachable từ mạng hoặc người dùng không? |
| Confidence | Finding có path/source/sink evidence rõ hay còn unknown? |
| Scope | Nằm trong production artifact và entry points đang dùng không? |
| Blast radius | Một helper chung ảnh hưởng bao nhiêu callers/modules? |
| Fix cost | Sửa nhỏ, migration lớn hay cần phối hợp vendor? |
| Compensating controls | Có guard, WAF, isolation hoặc monitoring đã được xác minh không? |

### 8.2. Ma trận xử lý ví dụ

| Nhóm | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **P0 / urgent** | SQL injection confirmed ở endpoint public, dữ liệu nhạy cảm. | Escalate, mitigation/sửa ngay theo incident policy. |
| **P1 / high** | NPE hoặc resource leak gây crash trong luồng quan trọng. | Gán owner, deadline ngắn và verify. |
| **P2 / planned** | API deprecated hoặc lỗi maintainability đã xác nhận, impact thấp. | Đưa vào sprint/refactoring plan. |
| **P3 / hygiene** | Style/complexity finding có giá trị dài hạn. | Gộp theo module/root cause, xử lý theo năng lực. |
| **Investigation** | Unknown target, thiếu sanitizer model hoặc incomplete scan. | Bổ sung evidence/model, không coi là đã chấp nhận. |

Các mức P0–P3 chỉ là ví dụ; tổ chức phải map vào severity và response policy riêng. Không dùng priority để ghi đè trạng thái đúng/sai kỹ thuật.

### 8.3. Ưu tiên theo blast radius

Một lỗi trong helper dùng chung có thể ảnh hưởng 40 module; sửa helper có thể giảm nhiều findings. Nhưng phải xác minh tất cả call sites và compatibility trước khi đóng các issue con. Một issue ở một endpoint đặc biệt exposed có thể cần ưu tiên hơn một root cause phổ biến nhưng unreachable trong deployment.

### 8.4. Không dùng tuổi finding làm đại diện cho rủi ro

Finding tồn tại 8 năm vẫn có thể nguy hiểm nếu code còn được gọi. Finding mới có thể là false positive do thay rule/model. Tuổi giúp quản lý tồn đọng và deadline, nhưng **không chứng minh mức độ rủi ro hoặc độ đúng**.

## 9. Xác lập reviewed baseline có thể tái lập

Baseline là snapshot các findings và quyết định triage tại một revision/cấu hình xác định. Một baseline có thể chứa nhiều trạng thái: confirmed tồn đọng, accepted risk, false positive đã giải thích, duplicate đã liên kết, unknown đang điều tra. **Không nên chỉ lưu một danh sách fingerprint rồi coi mọi mục là cùng loại.**

### 9.1. Baseline cần có provenance

Mỗi snapshot nên ghi:

- Commit/revision và branch.
- Analyzer/rule/model version.
- JDK, build profile, dependency graph và scan scope.
- Thời điểm chạy, trạng thái hoàn tất và file/module bị bỏ qua.
- Raw report checksum hoặc immutable reference.
- Normalization/dedup policy version.
- Reviewer và trạng thái triage tại thời điểm snapshot.

Khi cần tái dựng một quyết định, nhóm có thể biết finding đến từ code/config nào và vì sao đã được chấp nhận.

### 9.2. Baseline không phải một suppression list

Một suppression thường khiến rule bỏ qua một finding theo cấu hình hoặc annotation. Baseline thường dùng để **so sánh trạng thái hiện tại với trạng thái đã biết** và phân biệt nợ cũ với findings mới. Hai cơ chế có thể cùng tồn tại nhưng mục đích khác:

| Cơ chế | Mục tiêu | Rủi ro nếu dùng sai |
| --- | --- | --- |
| Baseline snapshot | Ghi nhận findings tại revision cụ thể. | Dùng như “mọi finding cũ đều an toàn”. |
| Suppression/waiver | Loại hoặc giảm cảnh báo theo exception có lý do. | Suppression không có owner/hạn dùng che lỗi thật. |
| Ignore/exclusion | Không phân tích một phần scope theo policy. | Bỏ module/file khỏi coverage mà không ai biết. |
| Accepted risk | Chấp nhận một vấn đề thật có chủ đích. | Biến risk acceptance thành false positive. |

### 9.3. Snapshot phải lưu trạng thái từng finding

Một baseline có thể có record:

```text
Finding ID: F-104
Fingerprint: rule + sink + stable method identity
Triage: CONFIRMED
Risk: HIGH
Owner: payments-team
Disposition: ACTIVE_BACKLOG
Due: 2027-01-31

Finding ID: F-105
Fingerprint: rule + source + sink
Triage: ACCEPTED_RISK
Approver: service-owner
Mitigation: restricted network path
Expires: 2027-03-31

Finding ID: F-106
Triage: FALSE_POSITIVE
Evidence: sanitizer contract for deployed library version
Review: security-review
```

Đây là minh họa về **nội dung cần quản lý**, không phải schema chuẩn. Các hệ thống khác nhau có thể dùng issue tracker, database, SARIF baseline hoặc file manifest.

### 9.4. Không đưa finding chưa review vào nhóm đã review

Nếu nhóm chỉ có thời gian triage 200 trong số 2.000 findings, snapshot nên phân biệt:

- 200 findings đã được review và có disposition.
- 1.800 findings chưa review hoặc đang chờ điều tra.
- Những phần scan incomplete/unknown.

Không nên baseline toàn bộ 2.000 findings như “legacy debt accepted”. Cách đó biến **chưa nhìn thấy** thành **đã quyết định** và khiến công việc chưa làm biến mất khỏi backlog.

### 9.5. Baseline có thể theo nhiều scope

Monorepo có thể cần baseline theo module hoặc theo deployment profile. Nếu module A và module B có JDK, entry points hoặc library models khác nhau, cần ghi scope riêng. Khi tổng hợp toàn repository, tránh đếm trùng issue gộp hoặc bỏ sót module bị scan skip.

## 10. Quản lý accepted risk và exception có thời hạn

Legacy project có những finding thật chưa thể sửa ngay: thay đổi có thể phá compatibility, cần migration database, phụ thuộc vendor hoặc đòi hỏi release lớn. Việc hoãn có thể hợp lý nếu được **chấp nhận có kiểm soát**.

### 10.1. Nội dung bắt buộc của một risk acceptance

| Trường | Ý nghĩa |
| --- | --- |
| Finding/issue | ID và evidence cụ thể. |
| Risk statement | Tài sản, threat, đường ảnh hưởng và tác động. |
| Reason | Vì sao chưa thể sửa ngay. |
| Mitigation | Biện pháp giảm rủi ro tạm thời, nếu có. |
| Owner | Người chịu trách nhiệm theo dõi. |
| Approver | Vai trò có thẩm quyền chấp nhận rủi ro. |
| Expiry/review date | Ngày hết hạn hoặc ngày bắt buộc đánh giá lại. |
| Exit condition | Điều kiện để đóng exception và sửa triệt để. |

### 10.2. Mitigation không tự xóa finding

Ví dụ một endpoint SQL injection đã xác minh nhưng team chưa thể sửa ngay và tạm thời chỉ được truy cập qua mạng nội bộ. Network restriction có thể giảm exposure, nhưng không tự làm dữ liệu đầu vào trở thành an toàn. Finding vẫn là true positive; mitigation được ghi như một biện pháp tạm thời và cần được xác minh riêng.

### 10.3. Exception phải hết hạn hoặc được gia hạn có review

Một exception không có expiry sẽ trở thành suppression vĩnh viễn. Khi đến hạn:

- Nếu đã sửa và scan/test xác minh, chuyển `RESOLVED`.
- Nếu vẫn chưa sửa, owner phải cập nhật risk statement/mitigation và xin gia hạn theo policy.
- Nếu deployment/exposure đổi, đánh giá lại ngay, không chờ ngày hết hạn.
- Nếu approver/owner rời nhóm, phải chuyển ownership.

### 10.4. Không tạo exception cho mọi finding chỉ để CI xanh

Exception chỉ nên áp dụng cho vấn đề đã được triage và có lý do cụ thể. Finding `UNKNOWN` hoặc `INCOMPLETE` cần điều tra; nó không tự đủ điều kiện để accepted risk. Nếu cần tạm bỏ gate do scanner outage, đó là **exception cho quy trình scan**, cần incident/operational record riêng, không đổi nhãn của findings.

## 11. Backlog: biến tồn đọng thành kế hoạch có thể hoàn thành

Reviewed backlog là danh sách các issue đã được phân loại và có hành động tiếp theo. Một backlog tốt giúp nhóm nhìn được **rủi ro, owner, deadline và tiến độ**, thay vì chỉ có tổng số cảnh báo.

### 11.1. Các trường backlog nên có

| Trường | Ví dụ |
| --- | --- |
| Issue ID | `SEC-421` |
| Rule/category | SQL injection / taint |
| Triage status | `CONFIRMED` |
| Severity/risk | High / public endpoint |
| Root cause | Helper tạo SQL bằng concatenation |
| Affected locations | Repository methods và callers |
| Owner/team | Search service |
| Action | Parameter binding, allowlist identifiers |
| Priority | `P1` |
| Target date | Sprint/release cụ thể |
| Exception | ID và expiry nếu accepted risk |
| Verification | Scan revision, test hoặc review evidence |

### 11.2. Chia backlog theo công việc thực sự

- **Quick fixes:** issue đã rõ, sửa cục bộ, ít rủi ro regression.
- **Root-cause fixes:** helper, shared library hoặc pattern chung ảnh hưởng nhiều module.
- **Migration work:** cần thay API/schema/architecture.
- **Investigation:** unknown, unresolved model, thiếu runtime/deployment context.
- **Accepted risks:** vấn đề thật có approver, mitigation và expiry.
- **False-positive/model improvements:** cập nhật analyzer model/rule để giảm cảnh báo sai lặp lại.

Không nên trộn task sửa code với task cải thiện scanner model vào một issue chung; owner và cách xác minh của chúng khác nhau.

### 11.3. Ước lượng khối lượng theo root cause

Đếm raw findings có thể phóng đại số việc cần sửa nếu nhiều finding cùng root cause. Ngược lại, chỉ đếm root causes có thể đánh giá thấp số sink cần xác minh sau khi sửa. Hãy giữ hai chỉ số:

- **Finding count:** số vị trí/đường liên quan cần được xác minh.
- **Action count:** số thay đổi độc lập cần thực hiện.

Ước lượng effort theo action item, nhưng không đóng findings liên quan cho tới khi đã xác nhận các call sites/sinks bị ảnh hưởng.

### 11.4. Cam kết giảm backlog thực tế

Đặt mục tiêu theo **rủi ro và hành động**: giải quyết Critical/High trước, giảm số confirmed findings quá hạn, đóng accepted risks khi hết hạn, giảm nhóm unknown bằng cách bổ sung model. Mục tiêu “giảm 30% số warnings” có thể bị đạt bằng cách disable rule hoặc gộp rộng; nó không tự chứng minh rủi ro giảm.

### 11.5. Không để backlog biến thành kho lưu trữ vô chủ

Mỗi issue active phải có owner hoặc queue có người chịu trách nhiệm, next action và ngày xem lại. Nếu team/module bị giải thể, chuyển owner theo service ownership; không để issue tồn tại trong baseline nhưng không ai có thể xử lý.

## 12. Tích hợp baseline vào CI mà không che lỗi mới

Sau khi có baseline đã review, CI có thể phân biệt **findings tồn tại từ trước** với **findings mới hoặc thay đổi**. Tuy nhiên cách so sánh cần tính đến fingerprint, root cause, severity, scope và analyzer version.

### 12.1. So sánh ba nhóm thay đổi

| Nhóm | Diễn giải | Hành động |
| --- | --- | --- |
| Existing unchanged | Finding cũ vẫn còn và chưa đổi trạng thái. | Giữ backlog/owner/deadline. |
| New finding | Finding mới theo baseline comparison. | Triage và gate theo policy. |
| Changed/resurfaced | Finding cũ đổi location/path/rule version hoặc được phát hiện lại sau scan gap. | Match lại identity, review không tự động coi là issue mới hay cũ. |

Một finding có thể xuất hiện lại do source file đổi line, rule pack nâng cấp hoặc scanner chuyển từ source analysis sang bytecode analysis. Cần dùng stable identity và provenance để quyết định.

### 12.2. New code gate không thay thế full-scope review

CI có thể chỉ fail trên finding mới nghiêm trọng để không chặn mọi pull request vì nợ cũ. Nhưng nếu gate chỉ lọc **changed lines**, một thay đổi trong callee có thể tạo lỗi tại caller/sink không đổi và không được hiển thị. Policy phải xác định gate dùng:

- Diff-only detection/reporting.
- Full-scope analysis với diff-based reporting.
- Incremental recomputation có dependency invalidation.
- Full scan theo lịch/release.

Không gọi cả bốn là “scan changed code” như thể bảo đảm giống nhau.

### 12.3. Kiểm tra raw findings trước baseline filter

Để tránh baseline che lỗi mới:

1. Lưu raw report của lượt hiện tại.
2. Chuẩn hóa findings theo rule/model version.
3. Match với baseline theo fingerprint và root cause.
4. Tạo danh sách new, existing, changed, resolved và unknown.
5. Áp dụng gate sau khi giữ lại trace tới raw findings.

Nếu finding mới bị gộp vào issue cũ, hãy kiểm tra root cause và affected sink; không mặc định “cùng helper” nghĩa là không có exposure mới.

### 12.4. Gate phải fail hoặc báo incomplete khi scanner không hoàn tất

Nếu module bắt buộc bị skip, source/sink model không tải được hoặc rule security không chạy, “0 new findings” không có giá trị. Policy có thể chặn merge hoặc yêu cầu exception có thẩm quyền, nhưng phải hiển thị **scan incomplete** như một trạng thái riêng.

### 12.5. Baseline không được tự động cập nhật theo mọi report

Nếu mỗi CI run tự ghi đè baseline bằng kết quả mới, một finding mới có thể bị biến thành “existing” ngay trong lần chạy đầu và không được triage. Baseline update cần review/approval hoặc workflow có kiểm soát; raw reports và lịch sử quyết định phải giữ nguyên.

## 13. Vòng đời của finding sau khi xác lập baseline

Baseline là một mốc, không phải trạng thái bất biến. Finding có thể được sửa, thay đổi vị trí, xuất hiện lại, chuyển root cause hoặc trở nên nghiêm trọng hơn khi deployment thay đổi.

### 13.1. State transition có kiểm soát

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> TRIAGE
    TRIAGE --> CONFIRMED
    TRIAGE --> FALSE_POSITIVE
    TRIAGE --> UNKNOWN
    TRIAGE --> OUT_OF_SCOPE
    CONFIRMED --> ACTIVE_BACKLOG
    ACTIVE_BACKLOG --> ACCEPTED_RISK
    ACTIVE_BACKLOG --> FIXED_PENDING_VERIFY
    ACCEPTED_RISK --> ACTIVE_BACKLOG: expiry or risk change
    FIXED_PENDING_VERIFY --> RESOLVED: scan/test confirms
    FIXED_PENDING_VERIFY --> ACTIVE_BACKLOG: verification fails
    UNKNOWN --> TRIAGE: new evidence
    OUT_OF_SCOPE --> TRIAGE: scope changes
    FALSE_POSITIVE --> TRIAGE: model or deployment changes
```

Sơ đồ mô tả một workflow mẫu. Hệ thống quản lý thực tế có thể có tên trạng thái khác, nhưng cần giữ nguyên nguyên tắc: **chuyển trạng thái phải có lý do và bằng chứng**, không chỉ vì finding biến mất khỏi report.

### 13.2. Finding biến mất khỏi report chưa chắc đã resolved

Có nhiều nguyên nhân:

- Code đã được sửa.
- File/module không còn nằm trong scan scope.
- Rule bị disable hoặc threshold thay đổi.
- Dependency/model không tải được.
- Finding bị suppression/baseline filter.
- Fingerprint đổi do refactor hoặc scanner upgrade.

Chỉ chuyển `RESOLVED` khi đã xác minh code/behavior theo tiêu chí đóng, và lượt scan/test có đủ completeness. Nếu finding biến mất do file bị exclude, trạng thái phải phản ánh scope change, không phải fix.

### 13.3. Finding xuất hiện lại cần so sánh nguyên nhân

Một finding cũ có thể resurfaced vì:

- Regression: code mới tái tạo lỗi.
- Scope mở rộng: lần đầu scanner chưa quét module đó.
- Rule/model được cải thiện: phát hiện được đường trước đây chưa biết.
- Fingerprint migration: cùng issue nhưng identity kỹ thuật đổi.
- Deployment đổi: target/caller mới làm đường trước đây unreachable trở nên khả thi.

Triage lại theo nguyên nhân. Không tự động tạo duplicate hoặc new issue chỉ bằng so sánh line number.

### 13.4. Đóng issue cần xác minh cả findings con

Nếu một root cause có 6 sink findings, sửa helper chung có thể là bước đầu. Sau đó cần scan lại toàn bộ callers/sinks liên quan, kiểm tra không còn đường taint và regression tests vẫn pass. Chỉ đóng root cause khi mọi finding con đã được xử lý hoặc có disposition riêng.

## 14. Chiến lược tiếp nhận theo từng giai đoạn

Một codebase legacy lớn không nhất thiết phải xử lý toàn bộ backlog trong một sprint. Có thể triển khai theo các giai đoạn, nhưng **không được biến phần chưa xử lý thành phần đã an toàn**.

### 14.1. Giai đoạn 1 — Inventory và xác minh scanner

- Chọn một commit và build profile ổn định.
- Chạy analyzer trên scope dự kiến.
- Kiểm tra parser/build errors, missing dependencies, skipped files, unresolved targets và rule execution.
- Lưu raw report và scan metadata bất biến.
- Triage một mẫu findings ở từng rule/severity để kiểm tra chất lượng.

Mục tiêu là biết report có thể tin cậy ở mức nào, không phải lập tức đóng tất cả cảnh báo.

### 14.2. Giai đoạn 2 — Triage rủi ro cao trước

- Review các findings security Critical/High và đường source-to-sink.
- Xác minh NPE/resource leak ở entry points quan trọng.
- Gán owner cho issue confirmed.
- Tạo accepted-risk records cho trường hợp thật nhưng hoãn sửa có phê duyệt.
- Giữ unknown/incomplete trong queue điều tra.

Không chỉ triage theo severity do tool tự gán; xác minh exposure và impact của deployment.

### 14.3. Giai đoạn 3 — Tạo baseline đã review

- Chuẩn hóa fingerprint và dedup policy.
- Lưu trạng thái triage từng issue.
- Đánh dấu phần chưa review riêng.
- Chốt baseline revision và metadata.
- Review danh sách accepted risks/exceptions với owner/approver.

Baseline cần thể hiện **review coverage**: bao nhiêu findings đã được xem, bao nhiêu còn unknown, bao nhiêu chưa triage.

### 14.4. Giai đoạn 4 — Bật gate cho findings mới

Bắt đầu với những rule có:

- Oracle và positive/negative fixtures đáng tin.
- Diagnostic đủ rõ để người phát triển xử lý.
- Scope và model ổn định.
- Triage capacity phù hợp.

Có thể gate High/Critical confirmed findings mới, đồng thời theo dõi Medium/Low để cải thiện backlog. Nếu một rule còn nhiều FP hoặc incomplete, ưu tiên cải thiện model trước khi dùng làm merge blocker.

### 14.5. Giai đoạn 5 — Mở rộng coverage và giảm nợ cũ

- Thêm module/framework/source/sink models.
- Chạy full scan theo lịch hoặc trước release.
- Giải quyết root causes dùng chung.
- Định kỳ xem lại accepted risks và unknown.
- Đánh giá metric sau mỗi thay đổi rule/analyzer.

Không nên để incremental PR gate trở thành lượt kiểm tra duy nhất. Lịch full-scope giúp phát hiện các vấn đề ngoài diff hoặc các đường phụ thuộc mới.

### 14.6. Một ví dụ rollout 8 tuần

| Tuần | Hoạt động | Kết quả cần có |
| --- | --- | --- |
| 1 | Chốt scope, build, JDK, analyzer và raw scan. | Scan metadata, raw report, completeness review. |
| 2 | Chuẩn hóa, dedup và triage mẫu. | Rubric, fingerprint policy, reviewer calibration. |
| 3 | Review security High/Critical và assign owner. | Issue xác nhận và risk register ban đầu. |
| 4 | Review nullness/resource leak ở module quan trọng. | Backlog có priority và due dates. |
| 5 | Hoàn tất reviewed baseline và exceptions. | Snapshot có provenance và review coverage. |
| 6 | Bật PR gate hẹp cho rule ổn định. | New finding policy và positive controls. |
| 7 | Thêm model cho framework/helper thường gặp. | Giảm unknown/FP lặp lại. |
| 8 | Full rescan, so sánh và điều chỉnh. | Báo cáo tiến độ và kế hoạch giai đoạn tiếp theo. |

Lịch này chỉ là ví dụ để lập kế hoạch. Một hệ thống nhỏ có thể làm nhanh hơn; monorepo nhiều module hoặc hệ thống cần approval có thể cần lâu hơn. Không đặt deadline rollout bằng cách bỏ qua triage hoặc completeness.

## 15. Đo chất lượng baseline và tiến độ tồn đọng

Tổng số findings là một chỉ số thô. Để biết quy trình có cải thiện hay không, cần đo cả **review coverage, risk backlog, action throughput và scan completeness**.

### 15.1. Review coverage

\[
\text{Review Coverage}=
\frac{\text{Findings đã có disposition}}
{\text{Findings thuộc scope cần triage}}
\]

Ví dụ có 1.000 findings thuộc scope, 650 đã có trạng thái CONFIRMED/FP/DUPLICATE/OUT_OF_SCOPE/ACCEPTED_RISK và 350 chưa review. Review coverage là 65%. Con số này không phải scan coverage; nó đo **mức độ triage của con người**.

### 15.2. Backlog theo rủi ro và tuổi

Theo dõi:

- Số confirmed findings theo severity/risk.
- Số issue quá hạn và tuổi trung vị.
- Số accepted risks sắp hết hạn/quá hạn.
- Số unknown/incomplete còn tồn.
- Số root causes và action items.
- Số findings được resolve sau xác minh.

Không nên gộp FP vào backlog sửa code; nhưng vẫn có thể theo dõi FP/model gaps như backlog cải thiện analyzer.

### 15.3. Triage throughput và thời gian xử lý

Có thể đo:

- Median/percentile thời gian từ new tới triaged.
- Median thời gian từ confirmed tới fixed.
- Số findings được review mỗi tuần.
- Số action items đóng theo root cause.
- Tỷ lệ findings quay lại sau khi đã resolved.

Median giúp giảm ảnh hưởng của một issue cực khó, nhưng nên kèm percentile hoặc phân phối khi workload lệch nhiều.

### 15.4. Chất lượng phân loại

Đánh giá mẫu triage đã hoàn tất bằng reviewer thứ hai:

- Tỷ lệ disposition được xác nhận.
- Tỷ lệ FP bị đổi thành confirmed và ngược lại.
- Tỷ lệ unknown được giải quyết sau khi bổ sung model/context.
- Tỷ lệ duplicate grouping bị tách lại do gộp sai.
- Tỷ lệ accepted risks không có owner/expiry.

Nếu reviewer disagreement cao, vấn đề có thể nằm ở rubric hoặc diagnostic chứ không chỉ ở analyzer.

### 15.5. Scan completeness là metric riêng

Ghi số module/file/rule bị skip, unresolved targets, parser errors, timeouts, truncated paths và cache stale. Một baseline có review coverage cao nhưng scan completeness thấp vẫn không đại diện đầy đủ cho codebase.

### 15.6. Đừng thưởng cho việc làm giảm số cảnh báo bằng cách giảm scope

Một dashboard giảm 40% findings có thể do:

- Sửa lỗi thật.
- Loại duplicate đúng cách.
- Cải thiện sanitizer/source model để giảm FP.
- Disable rule hoặc exclude module.
- Scanner thất bại nên không phát hiện.

Phải phân rã thay đổi theo **resolved, new, FP reclassified, duplicate, scope removed, incomplete**. Chỉ khi hiểu nguyên nhân mới có thể kết luận rủi ro giảm.

## 16. Ví dụ xuyên suốt: từ raw report tới backlog có người chịu trách nhiệm

Một ứng dụng Java legacy có ba module: `web`, `service`, `persistence`. Lượt quét đầu chạy trên commit `a1b2c3`, JDK 17, Maven profile `production`, classpath đã resolve và rule pack security/nullness/resource. Report thô có 240 findings.

### 16.1. Kiểm tra completeness trước

| Kết quả scan | Số lượng |
| --- | ---: |
| Modules trong scope | 3/3 |
| Source files đã parse | 1.180 |
| Files bị skip | 4 (2 generated, 2 syntax unsupported) |
| Unresolved call targets | 7 |
| Rule execution | 38/40 rules |
| Analyzer status | PARTIAL |

Không được tuyên bố baseline hoàn chỉnh vì còn file skip, unresolved targets và hai rule không chạy. Nhóm tạo task bổ sung parser/model và giữ trạng thái PARTIAL cho snapshot.

### 16.2. Chuẩn hóa và phân loại 240 findings

Sau normalization, nhóm gộp các findings theo fingerprint và root cause. Ví dụ kết quả triage hiện tại:

| Disposition | Số findings | Ghi chú |
| --- | ---: | --- |
| `CONFIRMED` | 42 | Có bằng chứng vi phạm property. |
| `FALSE_POSITIVE` | 58 | Có rationale/model evidence. |
| `DUPLICATE` | 36 | Liên kết với root cause đã ghi. |
| `OUT_OF_SCOPE` | 18 | Vendor/test artifact theo scope policy. |
| `UNKNOWN` | 24 | Cần runtime/config/caller context. |
| `INCOMPLETE` | 12 | Path/model/parser/budget chưa đủ. |
| Chưa review | 50 | Chưa có disposition. |
| **Tổng** | **240** | Findings vẫn giữ raw references. |

Các số liệu trên là **ví dụ minh họa**. `DUPLICATE` được giữ như findings con có liên kết; `OUT_OF_SCOPE` không có nghĩa an toàn; `UNKNOWN` và `INCOMPLETE` chưa được coi là negative.

### 16.3. Chuyển confirmed findings thành issue/action

Trong 42 confirmed findings:

- 12 SQL injection paths thuộc 3 root causes trong persistence.
- 15 null dereference findings thuộc 9 methods.
- 8 resource lifecycle findings thuộc 4 action items.
- 7 API/policy findings thuộc 5 modules hoặc entry points.

Nhóm có thể tạo ít action items hơn 42 vì nhiều findings chia sẻ root cause, nhưng vẫn phải liên kết và verify từng location/path sau khi sửa.

### 16.4. Xếp ưu tiên và gán owner

| Action item | Priority | Owner | Hành động |
| --- | --- | --- | --- |
| SQL helper nối input vào query | P0 | persistence team | Parameterize values, allowlist identifiers, scan lại callers. |
| Nullness ở endpoint tìm kiếm | P1 | web team | Xác minh request contract, thêm guard và tests. |
| Resource transfer trong export job | P1 | service team | Chốt ownership, dùng try-with-resources hoặc close contract. |
| API deprecated trong adapter | P2 | integration team | Lên kế hoạch migration. |

Hai trong số unknown findings cần runtime profile từ team vận hành; các incomplete findings chờ scanner/model fix. Không được đưa chúng vào baseline như accepted risk chỉ để kết thúc triage.

### 16.5. Xác lập baseline và gate

Nhóm lưu snapshot `a1b2c3` với trạng thái PARTIAL, 42 confirmed, 58 FP đã có rationale, 36 duplicate links, 18 out-of-scope, 24 unknown, 12 incomplete và 50 chưa review. Sau khi bổ sung hai rules và xử lý parser/model gaps, nhóm chạy lại cùng revision để tạo snapshot hoàn chỉnh hơn.

Khi CI bắt đầu:

- Gate new confirmed High/Critical findings theo rule đã có positive controls.
- Giữ full raw report và so với baseline.
- Không gate theo changed lines nếu điều đó che caller/sink không đổi.
- Báo scan incomplete riêng và có quy trình exception.
- Review lại accepted risks theo expiry.

Ví dụ này cho thấy baseline tốt là **một tập quyết định có provenance và phần chưa biết hiển thị rõ**, không phải con số 240 được chuyển thành “legacy issues accepted”.

## 17. Những sai lầm thường gặp khi tiếp nhận static analysis vào dự án cũ

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Import toàn bộ findings rồi baseline ngay | Issue chưa review bị coi như nợ cũ đã chấp nhận. | Tách reviewed, unreviewed, unknown và incomplete. |
| Đánh dấu mọi cảnh báo khó sửa là FP | Rủi ro thật biến mất khỏi backlog. | Dùng accepted risk có approver/expiry. |
| Suppress theo line number | Refactor làm suppression trôi hoặc che code mới. | Dùng fingerprint/annotation có lý do, owner và hạn dùng. |
| Gộp theo rule ID/message | Nhiều root causes và sinks bị mất. | Dedup theo evidence, root cause và giữ child locations. |
| Chỉ xem severity do tool gán | Có thể ưu tiên sai exposure/impact. | Xác minh deployment và risk context. |
| Xem finding biến mất là đã sửa | File có thể bị exclude hoặc rule bị disable. | Verify scope, rule execution và raw report. |
| Dùng diff-only làm security coverage duy nhất | Lỗi ở caller/sink không đổi có thể không được xem. | Impact-aware scan và full scan định kỳ/release. |
| Coi 0 findings là pass | Scanner có thể failed/partial hoặc rule chưa chạy. | Gate theo completeness và positive controls. |
| Baseline tự cập nhật mỗi CI run | Finding mới thành existing trước khi review. | Baseline update có approval và audit trail. |
| Không có owner/deadline | Backlog trở thành danh sách vô chủ. | Mỗi issue active có next action và review date. |

### 17.1. Không dùng baseline để né trách nhiệm sửa nợ cũ

Baseline giúp tránh chặn mọi thay đổi vì nợ tồn tại, nhưng không làm nợ biến mất. Cần có kế hoạch giảm confirmed debt, theo dõi accepted risk và review unknown. Nếu chỉ gate findings mới mà không bao giờ xem lại backlog, hệ thống có thể giữ nguyên các lỗ hổng nghiêm trọng trong nhiều năm.

### 17.2. Không để suppression che một model gap phổ biến

Nếu hàng trăm findings cùng FP vì framework callback hoặc sanitizer chưa được mô hình hóa, thêm suppression cho từng finding tạo ra chi phí duy trì và nguy cơ bỏ sót sau khi code đổi. Hãy sửa model/rule ở cấp nguyên nhân, chạy lại fixtures và xem lại baseline.

### 17.3. Không sửa hàng loạt chỉ để giảm số lượng

Một refactor hàng loạt có thể thay đổi behavior hoặc tạo regression. Chọn một nhóm root causes, thêm regression tests, sửa có kiểm soát, scan lại và xác nhận tất cả sink/call sites. Số findings giảm chỉ là một tín hiệu; **bằng chứng issue đã được xử lý** mới là tiêu chí đóng.

## 18. Bài tập tự kiểm tra: phân loại findings và lập baseline

Với mỗi tình huống, hãy xác định **trạng thái triage**, **bằng chứng còn cần**, **có vào backlog hay không** và **hành động tiếp theo**. Không ép một finding thiếu thông tin thành FP hoặc accepted risk.

### Bài 1 — Lượt quét đầu có nhiều findings

Một project Java có 600 findings. Chưa ai review; scanner báo hoàn tất. Có nên lưu cả 600 findings vào reviewed baseline không? Cần phân biệt những trạng thái nào?

### Bài 2 — Guard null đúng

```java
static int length(String value) {
    if (value == null) return 0;
    return value.length();
}
```

Analyzer báo NPE ở dòng return. Nếu scope chỉ là method này và không có heap/alias effect liên quan, có thể phân loại thế nào? Cần ghi bằng chứng gì?

### Bài 3 — Guard null không đủ

```java
static int length(String value) {
    if (value == null) {
        logMissing();
    }
    return value.length();
}
```

Finding có thể là trạng thái nào? Vì sao việc nhìn thấy một nhánh null không đủ để đánh dấu FP?

### Bài 4 — SQL injection đã xác minh nhưng hoãn sửa

Input HTTP được nối vào SQL text và đến JDBC sink. Team chưa thể sửa trước đợt release do migration lớn. Có nên gắn false positive để bỏ khỏi gate không? Cần hồ sơ nào?

### Bài 5 — Helper có nhiều callers

Một helper tạo SQL không an toàn được gọi từ 12 repository methods. Analyzer tạo 12 findings. Có nên gộp thành một issue? Những liên kết nào phải giữ?

### Bài 6 — Hai findings cùng rule nhưng khác root cause

Hai cảnh báo SQL_INJECTION có cùng message nhưng một ở module billing, một ở module reporting; source và fix khác nhau. Có nên deduplicate chỉ theo rule ID/message không? Vì sao?

### Bài 7 — Unresolved reflection

Một finding source-to-sink đi qua Method.invoke, nhưng class target được nạp từ plugin ngoài classpath. Có thể gắn FP vì không thấy sink trong code hiện tại không? Trạng thái phù hợp?

### Bài 8 — Parser bỏ qua generated source

Scan báo 0 findings nhưng 40 generated mapper files bị skip. Có thể tạo baseline sạch không? Cần làm gì trước?

### Bài 9 — Method deprecated trong nhánh không reachable

Policy cấm mọi lời gọi API deprecated trong source, bất kể reachability. Analyzer báo call trong nhánh if (false). Finding có thể đúng theo policy không? Cần xem CFG không?

### Bài 10 — Resource được chuyển ownership

Caller mở stream và truyền cho callee; contract của callee nói sẽ đóng stream trong mọi đường thoát. Analyzer chỉ nhìn caller và báo leak. Cần xác minh gì trước khi gắn FP?

### Bài 11 — Finding biến mất sau khi exclude module

Sau một thay đổi pipeline, module persistence bị loại khỏi scan. Finding SQL injection ở module đó không còn trong report. Có thể chuyển RESOLVED không? Vì sao?

### Bài 12 — Exception không có expiry

Một SQL injection confirmed được chấp nhận rủi ro 18 tháng trước, không có expiry và approver đã rời công ty. Nên xử lý baseline/backlog thế nào?

### Bài 13 — Duplicate và action item

Năm findings ở năm sink cùng được tạo bởi một helper. Team sửa helper. Có thể đóng ngay issue gộp không? Cần kiểm tra gì?

### Bài 14 — Scanner không chạy rule security

CI báo 0 findings mới nhưng scanner không chạy rule SQL taint vì thiếu model. Gate có thể pass không? Nên ghi trạng thái gì?

### Bài 15 — Baseline update tự động

Pipeline tự động ghi đè baseline sau mỗi PR. Một finding mới xuất hiện ở PR đầu tiên; từ PR tiếp theo nó bị coi là existing và không được review. Sai ở đâu? Sửa quy trình thế nào?

### Bài 16 — Finding mới ở caller không đổi

Một thay đổi trong callee làm return chuyển từ NonNull sang MaybeNull. Caller không đổi và chứa dereference. Gate chỉ hiển thị changed lines. Rủi ro gì và cần chiến lược nào?

### Bài 17 — Triage coverage

Có 800 findings thuộc scope; 500 đã được gắn disposition có rationale, 100 đang unknown, 50 incomplete và 150 chưa review. Tính review coverage nếu chỉ disposition đã hoàn tất được tính.

### Bài 18 — Finding đúng nhưng ngoài ownership

Một SQL injection confirmed nằm trong vendor library được đóng gói vào ứng dụng. Team không sửa source vendor. Có nên đánh dấu false positive không? Cần theo dõi ở đâu?

### Bài 19 — Giảm số warnings

Sau một tháng, số findings giảm 35%. Scanner cũng loại một module và disable hai rules. Có thể kết luận rủi ro giảm 35% không? Cần phân rã dữ liệu thế nào?

### Bài 20 — Thiết kế baseline đầu tiên

Hãy đề xuất checklist tối thiểu để tạo reviewed baseline cho một monorepo Java có nhiều JDK, Maven/Gradle modules, generated code, framework callbacks và plugin runtime. Nêu cách giữ lại phần chưa biết.

<details>
<summary>Đáp án và giải thích</summary>

1. Không. Có thể lưu raw snapshot, nhưng chưa phải **reviewed baseline**. Cần phân biệt confirmed, false positive, duplicate, out-of-scope, unknown, incomplete và chưa review; mỗi mục cần disposition hoặc hàng chờ triage.
2. Có thể là **FALSE_POSITIVE** cho NPE tại dereference trong scope giả định. Ghi CFG path: nhánh null return sớm, nhánh tới dereference có value != null; lưu method, revision, analyzer/rule version và assumptions.
3. **CONFIRMED** nếu parameter có thể null theo entry assumptions. CFG cho thấy nhánh null vẫn tiếp tục tới dereference; cần path/input witness hoặc summary evidence.
4. Không. Đây là **CONFIRMED + ACCEPTED_RISK** nếu được approver chấp nhận. Cần risk statement, lý do hoãn, mitigation, owner, approver, expiry/review date và exit condition.
5. Có thể tạo một root-cause issue để quản lý sửa helper, nhưng phải giữ 12 child findings/locations, callers, sink paths và trạng thái verify từng đường sau khi sửa.
6. Không. Rule ID/message không đủ fingerprint. Cần xét source, sink, root cause, module và fix; giữ riêng nếu nguyên nhân/hành động khác.
7. Không. Gắn **UNKNOWN** hoặc incomplete theo trạng thái scan, ghi unresolved plugin target và yêu cầu runtime artifact/config/model. Không coi target chưa biết là no-op.
8. Không. Snapshot phải là **PARTIAL/INCOMPLETE**. Bổ sung generated artifacts hoặc cấu hình parser, xác minh build phase và chạy lại; giữ raw report ban đầu.
9. Có. Property là policy cấm sự hiện diện của API, không phải reachable vulnerability. AST/symbol resolution có thể đủ; CFG không bắt buộc trừ khi policy có điều kiện reachability.
10. Đọc ownership contract/version của callee, xác minh implementation thật đóng stream trên normal và exceptional paths, target set/deployment và có chuyển ownership đúng không. Nếu chưa đủ bằng chứng, để UNKNOWN.
11. Không. Finding biến mất do scope exclusion, không phải code fix. Giữ disposition theo scope change và đánh dấu scan coverage thay đổi; chạy lại khi module quay lại scope.
12. Review lại ngay. Không tự chuyển FP. Xác minh finding/risk/exposure hiện tại, chỉ định owner/approver mới, mitigation và expiry; gia hạn có review hoặc đưa lại active backlog để sửa.
13. Chưa. Scan/test lại toàn bộ callers/sinks, kiểm tra không còn đường taint, regression tests và compatibility; chỉ đóng root cause khi mọi child finding có disposition hợp lệ.
14. Không nên coi là pass security. Trạng thái **INCOMPLETE/rule coverage failure**; bổ sung model hoặc exception cho scan process theo policy, không tạo kết luận clean.
15. Sai vì baseline bị cập nhật trước khi finding được triage/approve. Tách raw report khỏi baseline, yêu cầu review/approval, lưu lịch sử và chỉ promote snapshot sau khi có disposition.
16. Có thể bỏ sót lỗi ở caller không đổi. Cần interprocedural impact analysis/incremental invalidation hoặc full-scope scan; không chỉ lọc changed lines.
17. Review coverage = 500/800 = **62.5%**. Unknown/incomplete/chưa review không nằm trong tử số; nên báo thêm 100 unknown, 50 incomplete và 150 pending để không che phần chưa kết luận.
18. Không. Vẫn là **CONFIRMED**, nhưng OUT_OF_SCOPE/ownership exception có thể mô tả trách nhiệm sửa. Theo dõi trong risk register/vendor issue và đánh giá mitigation/version upgrade; không gắn FP.
19. Không. Phân rã resolved, new, FP reclassified, duplicate, module excluded, rules disabled và incomplete. Chỉ phần giảm do fix hoặc model correction có bằng chứng mới hỗ trợ kết luận rủi ro giảm.
20. Chốt revision/JDK/build profiles/module graph; xác định source/bytecode/generated artifacts và entry points; ghi analyzer/rule/model versions; kiểm tra parser, unresolved reflection/plugin, rule execution và budget; lưu raw reports; normalize/dedup; triage theo rubric; tách confirmed/FP/duplicate/out-of-scope/unknown/incomplete/unreviewed; gán owner/risk/deadline; baseline có provenance và review approval; CI giữ raw findings, full-scope review định kỳ và gate không che lỗi ngoài diff.

</details>

## 19. Tổng kết: baseline là quyết định có bằng chứng, không phải nơi cất cảnh báo

Tiếp nhận static analysis vào dự án Java cũ cần bắt đầu bằng một lượt quét **tái lập và có kiểm tra completeness**. Raw findings phải được chuẩn hóa, giữ provenance, phân biệt finding với issue/root cause/action item và triage theo bằng chứng của Java source/bytecode, CFG, nullness, taint, exception flow, resource ownership và framework models.

CONFIRMED, FALSE_POSITIVE, DUPLICATE, OUT_OF_SCOPE, UNKNOWN, INCOMPLETE, ACCEPTED_RISK và RESOLVED diễn tả các quyết định khác nhau. Đặc biệt, issue thật được chấp nhận rủi ro vẫn là issue thật; unknown/incomplete không phải clean; finding biến mất khỏi report không tự chứng minh đã sửa.

Reviewed baseline cần revision, tool/rule/model version, scope, raw report reference, disposition, evidence, owner và review history. Backlog cần root cause, action item, priority, deadline, mitigation và verification. CI có thể phân biệt nợ cũ với findings mới, nhưng phải giữ raw findings, không tự động promote baseline và không dùng diff-only gate làm bảo đảm toàn hệ thống.

Cuối cùng, đánh giá tiến độ bằng **review coverage, confirmed risk backlog, accepted-risk expiry, action throughput và scan completeness**. Một con số warnings giảm không đủ; chỉ khi nhóm biết phần nào được sửa, phần nào được loại có bằng chứng, phần nào còn chưa biết và ai chịu trách nhiệm thì baseline mới giúp dự án cũ cải thiện chất lượng một cách bền vững.
