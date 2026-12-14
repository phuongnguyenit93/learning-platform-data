# Luật thay đổi tên, mặc định hoặc cách đối sánh sau nâng cấp

## 1. Vì sao nâng cấp analyzer có thể làm kết quả thay đổi?

Sau khi nâng cấp công cụ phân tích tĩnh Java hoặc rule pack, nhóm có thể thấy những thay đổi bất ngờ:

- Rule ID hoặc tên hiển thị đổi, khiến dashboard coi finding cũ là finding mới.
- Một rule trước đây không bật nay tự bật theo preset/default mới.
- Severity, threshold hoặc tham số mặc định thay đổi.
- Cùng một đoạn Java trước đây không bị báo, nay có finding; hoặc finding cũ biến mất.
- Một cảnh báo chuyển từ source location sang sink location, call path dài hơn hoặc fingerprint khác.
- Baseline/suppression cũ không còn match vì rule ID, key hoặc cách chuẩn hóa vị trí đã đổi.
- Build CI báo lỗi dù IDE vẫn hiển thị kết quả như trước.

Những thay đổi này không nhất thiết là lỗi của analyzer. Phiên bản mới có thể sửa bug, hỗ trợ thêm cú pháp Java, cải thiện symbol resolution, thêm source/sink model hoặc thay đổi default để tăng coverage. Tuy nhiên, một nâng cấp cũng có thể tạo regression, bỏ sót findings, làm thay đổi policy hoặc khiến cấu hình cũ bị diễn giải khác.

Bài **Luật thay đổi tên, mặc định hoặc cách đối sánh sau nâng cấp** thuộc chương **Khắc phục sự cố** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài hướng dẫn điều tra thay đổi rule sau nâng cấp analyzer/rule pack: xác định đúng phiên bản và cấu hình, phân biệt rename với semantic change, so sánh report cũ/mới trên cùng source, kiểm tra AST/type/CFG/data-flow behavior, xử lý baseline và suppression, rồi triển khai migration có kiểm soát vào IDE, build và CI.

Sau bài học, bạn có thể:

- Nhận diện các loại thay đổi rule ID, rule name, default, severity và matching semantics.
- Tạo một lần so sánh A/B có thể tái lập giữa hai phiên bản.
- Phân biệt code regression, configuration drift, dependency/classpath drift và analyzer behavior change.
- Phân tích finding mới/mất đi bằng source location, resolved symbol, CFG, taint path và library models.
- Chuyển baseline/suppression có kiểm chứng mà không che lỗi mới.
- Viết regression fixtures và rollout rule pack mới an toàn.

> **Nguyên tắc điều tra:** giữ nguyên source revision và điều kiện build, chỉ thay một biến tại một thời điểm. Nếu đồng thời nâng JDK, đổi classpath, sửa config và nâng analyzer, bạn sẽ không biết thay đổi nào tạo ra kết quả khác.

## 2. Nhận diện triệu chứng trước khi sửa cấu hình

Hãy mô tả chính xác sự cố đang gặp. Câu “sau upgrade có nhiều warning hơn” chưa đủ để xác định nguyên nhân.

| Triệu chứng | Nhóm nguyên nhân có thể | Bằng chứng cần lấy |
| --- | --- | --- |
| Rule ID đổi nhưng vị trí và nội dung gần như giống | Rename/migration hoặc rule split/merge | Release notes, rule catalog, old/new fingerprints |
| Nhiều rule xuất hiện lần đầu | Default activation, preset đổi, config không được load | Effective config, enabled-rule list, scan log |
| Severity tăng/giảm | Severity default hoặc mapping policy đổi | Rule metadata trước/sau, project override |
| Finding mới ở cùng code | Matching được mở rộng, model mới, false positive mới hoặc bug | A/B report, code path, resolved types |
| Finding cũ biến mất | Rule bị disable/retired, threshold tăng, matching bị thu hẹp, scan thiếu | Rule execution report, config diff, completeness |
| Vị trí finding đổi | Source mapping, parser/AST update, fingerprint algorithm | Source revision, location mapping, raw report |
| Suppression không còn tác dụng | ID/key/annotation syntax hoặc scope thay đổi | Suppression config, migration map, diagnostics |
| IDE và CI khác nhau | Version, JDK, classpath, config/profile hoặc cache khác | Toolchain manifest và effective configuration |

### 2.1. Phân loại finding mới và finding biến mất

Đừng vội gọi finding mới là bug trong code hoặc finding biến mất là đã sửa. Một kết quả có thể thay đổi do:

- Rule trước đây chưa chạy, nay được bật.
- Cùng rule nhưng matcher mới nhận diện thêm overload hoặc subtype.
- Library model mới đánh dấu một API là source/sink.
- Symbol resolution cũ không phân giải được method, bản mới phân giải được.
- Rule bị đổi phạm vi từ một method sang liên phương thức.
- Parser mới xử lý được syntax mà phiên bản cũ bỏ qua.
- Default threshold hoặc severity thay đổi.

### 2.2. Xác định phạm vi tác động

Trước khi rollback hoặc tắt rule, hãy trả lời:

1. Chỉ một rule thay đổi hay nhiều rule trong cùng pack?
2. Chỉ một module hay mọi project?
3. Chỉ source analysis hay bytecode analysis cũng đổi?
4. Chỉ một JDK/source level hay tất cả?
5. Chỉ IDE hay build/CI cũng bị?
6. Chỉ findings mới hay cả baseline, suppression và gate?

Phạm vi hẹp thường giúp khoanh vùng nhanh hơn: ví dụ một rule SQL đổi do JDBC model, hay toàn bộ findings đổi vì classpath của build không còn được nạp.

## 3. Đóng băng môi trường trước khi so sánh

Một lần so sánh đáng tin cần hai lượt chạy với cùng input và chỉ khác biến đang điều tra. Lưu manifest cho cả phiên bản cũ và mới.

| Nhóm | Cần ghi lại |
| --- | --- |
| Source | Commit SHA, dirty state, submodules và generated sources |
| Analyzer | Engine version, plugin version, rule pack version |
| Rule config | Config file, preset/profile, enabled rules, parameters, overrides |
| Runtime | JDK chạy analyzer, OS/container image, memory và time budget |
| Compile | Java source/release level, compiler flags, annotation processors |
| Build | Maven/Gradle wrapper, tasks, profiles và generated-code phase |
| Dependencies | Resolved classpath/module path, JAR checksums hoặc lock state |
| Models | Framework, source/sink, sanitizer, nullness và method summaries |
| Scope | Modules, source roots, test/generated/vendor exclusions, entry points |
| Output | Raw report, normalized report, baseline, suppressions và severity mapping |

### 3.1. Giữ source revision bất biến

Chọn một commit đã build được. Nếu có generated sources, tạo chúng bằng cùng build task và lưu lại artifact hoặc checksum. Không so sánh report cũ trên commit A với report mới trên commit B rồi kết luận rule behavior đã đổi.

### 3.2. Giữ classpath và bytecode nhất quán

Source analyzer cần symbol resolution; bytecode analyzer cần class files và dependency metadata đúng. Nếu một dependency biến mất hoặc đổi version, analyzer có thể:

- Không resolve được overload.
- Chọn target set khác cho interface dispatch.
- Không nạp model của framework.
- Đánh dấu method return là unknown.
- Không nhận ra source/sink wrapper.

Một thay đổi classpath có thể trông giống một thay đổi matching rule. Vì vậy cần kiểm tra dependency resolution trước khi điều chỉnh rule.

### 3.3. Lưu effective configuration, không chỉ file config

Một config file có thể kế thừa preset, project defaults, command-line overrides và environment variables. File trên disk giống nhau không chứng minh **effective config** giống nhau. Nếu tool hỗ trợ xuất cấu hình hiệu lực hoặc danh sách rule thực sự chạy, hãy lưu output ấy cùng report.

### 3.4. Kiểm tra scan completeness

Ghi lại parser errors, unsupported syntax, unresolved symbols/calls, skipped modules, disabled rules, timeout, depth limit và solver `UNKNOWN`. Finding biến mất khi rule không chạy hoặc file bị skip không phải bằng chứng matching đã tốt hơn.

## 4. Rule ID và tên hiển thị có thể thay đổi theo nhiều cách

Rule ID là định danh kỹ thuật mà baseline, suppression, dashboards và CI policy thường dùng. Rule name là nhãn hiển thị cho người dùng. Hai thứ này có thể thay đổi độc lập.

### 4.1. Rename đơn thuần

Một rule có thể đổi ID do chuẩn hóa namespace, đổi vendor prefix hoặc chuyển sang catalog mới. Nếu semantic contract vẫn giống, migration có thể là ánh xạ một-một:

```text
old: JAVA.NULL.DEREFERENCE
new: java.null-dereference
relation: rename
semantic_change: none
```

Đây chỉ là ví dụ minh họa. Không được tự suy ra rename chỉ vì hai tên gần giống; cần release notes, migration guide hoặc xác nhận từ nhà cung cấp/maintainer.

### 4.2. Một rule cũ tách thành nhiều rule mới

Ví dụ một rule tổng quát `INJECTION` được tách thành:

- SQL injection.
- Command injection.
- LDAP injection.
- Template injection.

Một finding cũ có thể chuyển sang một trong nhiều rule mới tùy sink/context. Ánh xạ không còn là một-một; cần xem từng finding và giữ liên kết lịch sử.

### 4.3. Nhiều rule cũ được hợp nhất

Hai rule cũ có thể được thay bằng một rule mới với detector chung. Khi merge:

- Nhiều old IDs có thể trỏ tới một new ID.
- Severity hoặc metadata có thể được chuẩn hóa.
- Fingerprint có thể thay đổi.
- Suppression cũ có thể rộng hoặc hẹp hơn policy mới.

Không nên copy tất cả suppressions sang rule mới mà chưa xem scope; có thể vô tình suppress các trường hợp trước đây không thuộc rule cũ.

### 4.4. Rule retired hoặc thay bằng rule khác

Nếu rule bị retire, hãy xác định:

- Rule bị loại vì không còn cần thiết hay vì được thay bằng rule khác?
- Rule thay thế có cùng property và scope không?
- Findings cũ được giữ trong history hay đóng?
- Baseline cũ cần migration hay chỉ archive?
- CI gate có còn tham chiếu ID đã retire?

Một rule retired không có nghĩa vấn đề mà nó phát hiện đã biến mất khỏi code.

### 4.5. Lập migration map có quan hệ và mức tin cậy

| Old ID | New ID | Quan hệ | Cách xử lý |
| --- | --- | --- | --- |
| `OLD_NULL` | `JAVA_NULL_DEREFERENCE` | Rename | Có thể map nếu contract không đổi |
| `OLD_INJECTION` | `SQL_TAINT`, `CMD_TAINT` | Split | Review từng finding/path |
| `OLD_RESOURCE_A`, `OLD_RESOURCE_B` | `RESOURCE_LIFECYCLE` | Merge | Dedup và xác minh root cause |
| `OLD_API` | — | Retired | Kiểm tra replacement hoặc archive |

Đây là bảng ví dụ. Migration map thật cần có nguồn xác nhận, phiên bản áp dụng, confidence và reviewer. Khi không chắc, đánh dấu `MANUAL_REVIEW`, không đoán.

## 5. Default và cấu hình rule thay đổi

Một nâng cấp có thể giữ nguyên rule ID nhưng đổi hành vi vì default hoặc preset thay đổi. Đây là nguyên nhân thường bị bỏ sót khi nhóm chỉ xem diff file cấu hình.

### 5.1. Rule activation default

Rule trước đây `off` có thể chuyển thành `on` trong preset mới; một nhóm rule có thể chuyển từ optional sang recommended. Kết quả là nhiều findings xuất hiện dù code không đổi.

Kiểm tra:

- Rule ID có trong enabled-rule list trước và sau không?
- Preset/profile mặc định có đổi không?
- Có rule pack mới được tự động thêm vào dependency không?
- Config cũ có còn được nhận diện đúng path/name không?
- Một config parse error có làm tool fallback về defaults không?

### 5.2. Severity default

Rule có thể đổi default từ Medium sang High hoặc từ Warning sang Error. Điều này ảnh hưởng CI gate dù số findings không đổi. Cần phân biệt:

- Severity do rule pack định nghĩa.
- Severity được project override.
- Severity mapping sang dashboard/CI.
- Priority do tổ chức tính theo exposure và impact.

Không dùng việc severity tăng làm bằng chứng detector chính xác hơn. Đây là thay đổi phân loại/ưu tiên cho tới khi được review riêng.

### 5.3. Threshold và confidence default

Threshold thay đổi có thể làm findings tăng hoặc giảm. Nếu tool dùng confidence score, cần xác minh score calibration và ý nghĩa threshold trong version mới. Không tự hiểu `0.8` ở hai phiên bản là cùng mức confidence nếu vendor thay cách tính.

### 5.4. Default của scope và exclusions

Một preset mới có thể bao gồm test sources, generated code, test fixtures hoặc thêm framework entry points. Ngược lại, một module có thể bị loại khỏi default scan. Điều này làm thay đổi cả số findings và mẫu số coverage.

### 5.5. Default của analysis depth

Tool có thể đổi giới hạn:

- Call depth hoặc interprocedural scope.
- Số context/points-to targets.
- Path sensitivity.
- Solver time budget.
- Loop widening hoặc iteration budget.
- Maximum findings per rule/file.

Depth lớn hơn có thể tìm thêm đường source-to-sink nhưng cũng tăng thời gian và có thể tạo thêm findings bảo thủ. Budget nhỏ hơn có thể làm kết quả incomplete. Hãy xem scan diagnostics chứ không chỉ đếm report.

### 5.6. Khai báo cấu hình tường minh sau khi hiểu migration

Thay vì phụ thuộc defaults, nhóm có thể ghi rõ các policy quan trọng trong config được version control. Ví dụ schema minh họa:

```yaml
analysis:
  java_release: 17
  include_tests: false
  include_generated: true
  fail_on_incomplete: true

rules:
  JAVA_NULL_DEREFERENCE:
    enabled: true
    severity: high
  JAVA_SQL_TAINT:
    enabled: true
    severity: critical
    analysis_scope: interprocedural
```

Các key trên là **pseudo-configuration**, không phải cú pháp của một analyzer cụ thể. Hãy dùng schema/CLI chính thức của công cụ đang triển khai. Mục đích là làm policy rõ ràng, review được và ít phụ thuộc default ẩn.

## 6. Cách đối sánh thay đổi: từ text tới semantic analysis

Rule có thể giữ nguyên ID nhưng thay đổi matcher. Khi đó cùng một code snippet có thể được nhận diện khác vì analyzer hiểu cú pháp, kiểu hoặc luồng dữ liệu tốt hơn (hoặc sai đi).

### 6.1. Text/token matcher

Một rule dựa trên text/token có thể tìm marker, tên method hoặc pattern đơn giản. Phiên bản mới có thể thay đổi:

- Chuẩn hóa whitespace, comment hoặc Unicode.
- Cách xử lý string literal và escaped characters.
- Tokenization của syntax mới.
- Cách nhận diện import/static import hoặc qualified names.

Nếu rule cấm chuỗi marker trong file, text matching có thể là contract đúng. Nếu rule cấm **lời gọi API thực**, match text có thể báo cả comment/string hoặc bỏ qua alias/format khác. Hãy kiểm tra property mà rule tuyên bố, không mặc định matcher mới luôn đúng hơn.

### 6.2. AST/parser thay đổi

Parser mới có thể hỗ trợ `record`, pattern matching, switch expression, text blocks hoặc syntax level mới. AST shape có thể đổi: node cha/con, loại expression hoặc source range. Điều này ảnh hưởng:

- Rule chỉ match một loại node cũ.
- Parent/context constraints.
- Location của finding.
- Autofix hoặc suppression theo node range.
- Generated source và syntax recovery khi parser gặp lỗi.

Một parser upgrade có thể tạo thêm findings hợp lệ vì trước đây file bị skip. Hãy đối chiếu parser diagnostics và source coverage.

### 6.3. Symbol/type resolution thay đổi

Một rule nhận diện API cụ thể cần biết owner, overload và descriptor. Phiên bản mới có thể giải quyết đúng hơn:

```java
class AppThread {
    static void sleep(long millis) { }
}

class Worker {
    void pause() throws InterruptedException {
        AppThread.sleep(100);
        Thread.sleep(100);
    }
}
```

Rule cấm `java.lang.Thread.sleep(long)` chỉ nên match lời gọi thứ hai theo symbol. Nếu phiên bản mới bắt đầu resolve method owner, findings có thể thay đổi mà không có source edit. Ngược lại, classpath sai có thể khiến một method cùng tên bị resolve nhầm hoặc trở thành unknown.

### 6.4. CFG và path feasibility thay đổi

Rule dựa trên reachability có thể thay đổi khi CFG thêm exceptional edges, xử lý switch/loop mới hoặc cải thiện constant propagation:

```java
static void run() {
    if (false) {
        dangerousOperation();
    }
}
```

Một rule cấm **sự xuất hiện** của API có thể vẫn báo; rule cấm **lời gọi reachable** có thể không báo. Trước khi kết luận regression, xác minh contract của rule có nói đến reachability hay không.

### 6.5. Data-flow và taint propagation thay đổi

Analyzer có thể thêm transfer function cho builder, wrapper, collection, lambda, field hoặc framework callback. Ví dụ:

```java
static void search(Statement statement, String requestName) throws SQLException {
    StringBuilder sql = new StringBuilder("SELECT id FROM users WHERE name='");
    sql.append(requestName).append("'");
    statement.executeQuery(sql.toString());
}
```

Phiên bản cũ không theo dõi StringBuilder có thể bỏ sót; phiên bản mới có thể tìm được taint flow. Nếu rule model nhầm append hoặc không hiểu toString, nó cũng có thể tạo false positive/negative. Hãy xem path evidence và transfer-function support.

### 6.6. Interprocedural, points-to và dynamic dispatch

Rule có thể đổi khi call graph/points-to analysis mở rộng:

- Interface implementation mới được thêm vào target set.
- Dependency injection hoặc proxy được mô hình hóa.
- Method summary của library được cập nhật.
- Reflection/service loader/plugin được resolve khác.
- Context sensitivity được tăng/giảm.

Điều này ảnh hưởng số đường source-to-sink, nullness summaries và resource ownership. Một finding mới có thể là đường thực tế trước đây chưa được mô hình hóa; một finding biến mất có thể do target set bị thu hẹp hoặc budget bị giảm.

### 6.7. Sanitizer/source/sink model thay đổi

Một rule security phụ thuộc model API. Ví dụ cùng một chuỗi có thể:

- Được xem là source khi lấy từ HTTP request.
- Được truyền qua helper/builder.
- Được làm sạch cho HTML nhưng không sạch cho SQL.
- Trở thành sink khi truyền vào JDBC execution.

Model mới có thể thêm hoặc loại một API khỏi source/sink/sanitizer set. Hãy kiểm tra version và contract của model, không chỉ rule ID. Một sanitizer phải được xét theo **ngữ cảnh đích**; HTML escaping không tự làm dữ liệu an toàn cho SQL.

### 6.8. Phân biệt semantic improvement với regression

Một thay đổi matcher là improvement nếu:

- Positive fixture mới được phát hiện theo contract.
- Negative fixture không bị báo sai.
- Boundary cases có kết quả phù hợp oracle.
- Diagnostic/call path giải thích được kết luận.
- Completeness không giảm.

Đó là regression nếu một behavior được cam kết trước đây bị phá vỡ, hoặc negative fixtures bắt đầu báo sai, positive fixtures bị bỏ sót, location/path sai, hay tool báo clean khi scan incomplete.

## 7. So sánh A/B trên cùng code

Không nên so sánh chỉ bằng tổng số findings. Hãy chạy phiên bản cũ và mới trên cùng snapshot, lưu raw report, rồi chuẩn hóa và so sánh từng lớp.

### 7.1. Quy trình A/B có thể tái lập

1. Chốt commit, build artifacts, JDK và dependency lock.
2. Chạy analyzer phiên bản cũ với config cũ; lưu raw report và diagnostics.
3. Chạy analyzer phiên bản mới trên đúng snapshot; giữ config tương đương nếu schema còn tương thích.
4. Xuất effective config và enabled-rule list cho cả hai.
5. Chuẩn hóa rule ID qua migration map đã xác minh.
6. Deduplicate theo cùng policy nhưng giữ raw finding references.
7. So sánh findings theo identity, rule, location, path, severity và state.
8. Triage mẫu findings mới, biến mất và thay đổi.
9. Chạy positive/negative regression fixtures.
10. Ghi kết luận và điều kiện rollout.

### 7.2. Bảng phân loại chênh lệch

| Nhóm diff | Ý nghĩa | Cần làm |
| --- | --- | --- |
| `UNCHANGED` | Cùng finding, cùng semantics | Giữ disposition nếu evidence vẫn còn hợp lệ |
| `RENAMED` | Rule ID/name đổi nhưng contract tương đương | Ánh xạ identity và kiểm tra migration |
| `NEW` | Finding chỉ có ở bản mới | Xác minh rule/default/matcher/path |
| `MISSING` | Finding chỉ có ở bản cũ | Kiểm tra rule retired/disabled, threshold, scope và regression |
| `MOVED` | Finding còn nhưng location/path đổi | So sánh symbol, AST node và fingerprint |
| `SEVERITY_CHANGED` | Severity mapping/default đổi | Review policy; không coi là detector change tự động |
| `SPLIT_OR_MERGED` | Một finding cũ thành nhiều finding mới hoặc ngược lại | Review root cause và child paths |
| `UNKNOWN_DIFF` | Không đủ metadata để match | Manual review; không tự đóng |

### 7.3. So sánh nhiều hơn một con số

Ghi lại:

- Raw findings theo rule/severity.
- Normalized findings sau migration map.
- New, missing, moved, split/merged và unchanged.
- Parser/build errors, unresolved calls, skipped files và timeout.
- Positive/negative fixture outcomes.
- Runtime/memory và scan completeness.
- Suppression/baseline match count.

Tổng findings giảm có thể do fix thật, rule bị disable, threshold tăng, scope giảm hoặc scan incomplete. Phải phân rã trước khi kết luận.

### 7.4. Không thay đồng thời quá nhiều biến

Nếu bắt buộc phải nâng JDK hoặc dependency cùng analyzer, chạy một ma trận để tách nguyên nhân:

| Run | Analyzer | JDK/classpath | Config |
| --- | --- | --- | --- |
| A | Old | Old | Old |
| B | New | Old | Old/migrated |
| C | Old | New | Old |
| D | New | New | New |

Run B so với A cô lập phần lớn analyzer change; C so với A giúp phát hiện environment drift; D là cấu hình đích cuối. Nếu không thể chạy ma trận đầy đủ, ghi rõ yếu tố chưa cô lập và mức độ chắc chắn của kết luận.

## 8. Điều tra finding mới sau upgrade

Một finding mới có thể là positive thật vừa được phát hiện, false positive mới, rule default mới được bật hoặc lỗi do classpath/config. Hãy đi theo evidence.

### 8.1. Kiểm tra rule có thực sự mới được bật không

- So enabled-rule lists và preset.
- Xem rule ID có alias/retired mapping không.
- Kiểm tra config file được load trong IDE và CI.
- Xem severity/threshold override.
- Kiểm tra rule có bị chạy nhiều lần do module duplication không.

Nếu chỉ activation đổi, finding có thể phản ánh policy mới chứ không phải matching thay đổi.

### 8.2. Xác minh property của finding

Với NPE, kiểm tra receiver nullness tại dereference, CFG guard và assignment. Với SQL injection, kiểm tra source, propagation, sanitizer theo context và JDBC sink. Với resource leak, kiểm tra ownership, close contract và exceptional paths.

Không kết luận dựa trên tên biến, tên method hoặc một dòng code tách khỏi call path.

### 8.3. Đọc diagnostic mới theo thứ tự

1. Rule ID và rule description.
2. Source/sink location hoặc AST node được đánh dấu.
3. Call path/data-flow path.
4. Path condition và branch constraints nếu có.
5. Resolved method/owner/descriptor.
6. Source/sink/sanitizer models và assumptions.
7. Analyzer warnings về unresolved targets hoặc incomplete analysis.

Nếu phiên bản mới cung cấp path chi tiết hơn, dùng bằng chứng ấy để xác minh thay vì chỉ so vị trí highlight.

### 8.4. Khi nào nên xác nhận là true positive?

Khi code và assumptions chứng minh property vi phạm, chẳng hạn untrusted input thực sự tới SQL execution mà không có parameterization phù hợp. Ghi finding là confirmed và đánh giá risk theo deployment. Việc finding chỉ xuất hiện sau upgrade không làm nó bớt đúng.

### 8.5. Khi nào nên xác nhận false positive?

Chỉ khi có bằng chứng theo đúng contract: path không khả thi, symbol/API nhận diện sai, source không thể đến từ untrusted entry point trong scope, sanitizer đúng ngữ cảnh hoặc target không thể được gọi theo deployment đã xác minh. Ghi rationale và model gap nếu có.

### 8.6. Khi chưa đủ thông tin

Nếu dependency chưa resolve, reflection target unknown, framework callback chưa model hoặc path solver trả `UNKNOWN`, giữ trạng thái unknown/incomplete. Đừng suppress để làm report sạch trước khi có evidence.

## 9. Điều tra finding cũ biến mất sau upgrade

Finding không còn trong report mới là một trong những tình huống rủi ro nhất. Có thể lỗi đã được sửa, nhưng cũng có thể rule bị tắt, scope giảm, matcher bỏ sót hoặc scan không hoàn tất.

### 9.1. Kiểm tra rule và scope trước khi xem code

- Rule ID cũ có bị retire hoặc thay thế không?
- Rule mới có được bật trong preset hiện tại không?
- Severity/threshold có làm finding bị lọc khỏi report không?
- File/module có còn trong source roots không?
- Test/generated/vendor exclusions có đổi không?
- Rule execution log có xác nhận rule đã chạy trên file đó không?
- Có parser error, timeout, missing dependency hoặc unsupported bytecode không?

Nếu rule không chạy hoặc file bị skip, trạng thái đúng là **không có kết quả phân tích cho phạm vi ấy**, không phải finding đã resolved.

### 9.2. Kiểm tra matching và model

Nếu rule vẫn chạy và file đã parse:

1. So sánh AST node và resolved method/type trước/sau.
2. Kiểm tra source/sink/sanitizer model.
3. So sánh CFG edges, branch feasibility và exception flow.
4. Kiểm tra data-flow facts/taint path có bị cắt không.
5. Xem interprocedural target set, summary và analysis budget.

Một matcher mới có thể đúng khi loại bỏ một false positive; cũng có thể sai khi bỏ qua một path thật. Dùng positive fixture đã biết để phân biệt.

### 9.3. Không tự động đóng issue khi finding biến mất

Để chuyển sang `RESOLVED`, cần có bằng chứng:

- Code đã được sửa hoặc property không còn vi phạm theo một thay đổi có chủ đích.
- Rule thay thế có contract tương đương hoặc đã được xác minh.
- Scan đầy đủ trên scope liên quan.
- Positive controls vẫn được phát hiện.
- Không có suppression/exclusion mới che finding.
- Các sink/callers liên quan đã được kiểm tra.

Nếu rule retired nhưng không có replacement tương đương, giữ issue lịch sử và chuyển sang quy trình đánh giá thủ công.

## 10. Baseline, fingerprint và suppression sau khi rule đổi

Rule migration thường ảnh hưởng cách tool nhận dạng finding. Nếu chỉ dựa vào rule ID + line number, baseline có thể tạo hàng loạt issue mới hoặc che issue cũ.

### 10.1. Fingerprint có thể đổi dù root cause không đổi

Fingerprint có thể phụ thuộc:

- Rule ID hoặc rule family.
- File path, symbol, method descriptor và source range.
- Sink/source location.
- Call path hoặc data-flow path.
- AST node kind và normalized code fragment.
- Analyzer-specific hash/version.

Sau upgrade, parser/source mapping hoặc rule ID đổi có thể tạo fingerprint mới cho cùng root cause. Ngược lại, hai findings khác nhau có thể bị gộp nếu fingerprint quá rộng.

### 10.2. Quy trình match baseline an toàn

1. Giữ nguyên raw reports cũ và mới.
2. Áp dụng migration map đã xác minh cho rule identity.
3. Match bằng stable symbol/path/location context khi có thể.
4. Phân loại `UNCHANGED`, `RENAMED`, `MOVED`, `SPLIT_OR_MERGED`, `NEW`, `MISSING` hoặc `UNKNOWN_DIFF`.
5. Review các match có confidence thấp.
6. Giữ liên kết old finding ID → new finding ID.
7. Chỉ cập nhật baseline sau approval.

### 10.3. Không migrate suppression hàng loạt khi rule split

Nếu một rule cũ tách thành SQL injection và command injection, suppression của rule cũ không được copy vô điều kiện sang cả hai rule mới. Một exception vốn chỉ dành cho một SQL path có thể vô tình suppress các trường hợp command execution. Cần map theo từng finding, source/sink và scope.

### 10.4. Suppression cần scope, lý do và expiry

Mỗi suppression/waiver nên có:

- Rule ID mới và vị trí/issue cụ thể.
- Lý do dựa trên evidence.
- Owner/reviewer và ngày tạo.
- Scope giới hạn (module, method, path hoặc deployment profile).
- Expiry/review date.
- Điều kiện gỡ suppression.

Nếu rule behavior thay đổi đáng kể, suppression cũ cần được review lại. Một annotation hoặc pattern suppression có thể match rộng hơn sau AST/parser change.

### 10.5. Baseline không phải suppression

Baseline dùng để so sánh findings hiện tại với snapshot cũ; suppression yêu cầu analyzer bỏ qua hoặc giảm cảnh báo theo policy. Không dùng suppression để xử lý mọi finding cũ chỉ vì baseline migration khó. Hãy giữ raw findings để có thể audit và phát hiện regression.

## 11. Migration cấu hình sau nâng cấp

Khi rule ID, default hoặc schema đổi, hãy thực hiện migration có kiểm soát thay vì sửa config đến khi pipeline xanh.

### 11.1. Đọc migration guide và schema đích

Xác minh:

- Config keys bị deprecated, renamed hoặc removed.
- Default của key khi không khai báo.
- Thứ tự precedence giữa global, project, module và command line.
- Rule IDs/aliases và rule pack dependencies.
- Severity names/levels và exit-code mapping.
- Suppression syntax, annotation targets và baseline format.
- Các options mới liên quan parser, classpath, depth hoặc timeout.

Nếu config cũ không được nhận diện, tool có thể fallback về preset mặc định mà vẫn chạy thành công. Vì vậy cần kiểm tra warnings và effective config, không chỉ exit code.

### 11.2. Migrate theo từng nhóm thay đổi

| Nhóm | Việc cần làm |
| --- | --- |
| Rule ID/name | Dùng migration map có nguồn; review rename/split/merge/retire |
| Enabled defaults | Khai báo rõ rules bắt buộc; xác minh enabled-rule list |
| Severity | Giữ project policy bằng override tường minh sau khi review |
| Parameters | Map tên/kiểu/range; kiểm tra default mới và validation errors |
| Scope/exclusions | So sánh modules, generated/test roots và entry points |
| Analysis depth | Đo runtime/completeness và kiểm tra positive controls |
| Suppressions | Chuyển theo từng issue, giới hạn scope và expiry |
| Baseline | Chuẩn hóa fingerprint, giữ old/new ID mapping |

### 11.3. Tránh config lai giữa hai schema

Một file config chứa cả key cũ và key mới có thể bị:

- Tool bỏ qua key cũ nhưng không báo lỗi.
- Key cũ ghi đè key mới theo precedence.
- Giá trị không hợp lệ bị fallback về default.
- Hai rule aliases cùng kích hoạt, gây duplicate.

Sau migration, dọn key retired theo hướng dẫn, validate config bằng command/schema chính thức và lưu effective config. Không giữ hai nguồn điều khiển cùng một policy nếu không có lý do.

### 11.4. Version pinning và lock

Pin analyzer engine và rule pack độc lập nếu hệ sinh thái hỗ trợ. Ghi version trong build file/lockfile hoặc tool manifest; tránh dùng version range động trong CI production. Với plugin transitive, ghi lại resolved version chứ không chỉ version khai báo trực tiếp.

Version pinning tạo khả năng tái lập, nhưng không thay thế việc cập nhật bảo mật. Lập lịch nâng cấp, chạy A/B và review release notes định kỳ.

## 12. Quy trình troubleshooting theo thứ tự

Khi phát hiện rule behavior đổi sau upgrade, dùng checklist dưới đây để tránh xử lý sai tầng.

### Bước 1 — Xác nhận sự cố có thể tái hiện

- Chọn commit cố định.
- Chạy lại cùng command và cùng build profile.
- Xác minh IDE/CI đang dùng đúng version.
- Lưu raw logs và reports.

Nếu không tái hiện được, kiểm tra cache, daemon, workspace state, generated artifacts và environment variables.

### Bước 2 — Xác minh tool/rule pack/config thực sự được nạp

- Kiểm tra engine, plugin, rule pack versions.
- Xuất effective config.
- Xác nhận rule ID có enabled và execution count.
- Tìm warning về deprecated/unknown config keys.
- Kiểm tra preset và profile được chọn.

### Bước 3 — So sánh scope và dependency

- Modules/source roots/generated files.
- JDK/source level/bytecode target.
- Classpath/module path và dependency versions.
- Framework profiles, entry points và library models.
- Parser errors, unresolved calls và timeout.

### Bước 4 — Xác minh loại thay đổi rule

Phân loại rename, split, merge, retired, default activation, severity/threshold, scope, matcher hoặc analysis depth. Dùng migration guide/release notes và rule metadata làm nguồn bằng chứng.

### Bước 5 — Dựng fixture tối thiểu

Tạo một positive, một negative và ít nhất một boundary case thể hiện property. Dùng cùng fixture cho bản cũ và mới. Nếu thay đổi liên quan interprocedural, thêm caller/callee; nếu liên quan type resolution, thêm class cùng tên hoặc overload.

### Bước 6 — Kiểm tra regression và false positives

Đánh giá từng diff:

- New finding: TP, FP hay unknown?
- Missing finding: fix thật, rule disabled hay FN mới?
- Moved finding: cùng root cause hay location/path khác?
- Severity change: metadata hay detector behavior?
- Suppression mismatch: migration lỗi hay policy đổi?

### Bước 7 — Migrate và review

Chỉ thay đổi config/baseline/suppressions sau khi biết nguyên nhân. Lưu mapping, rationale, owner, approval và rollback plan.

### Bước 8 — Rollout và quan sát

Chạy thử trên một module hoặc pipeline không chặn trước; sau đó mở rộng. Theo dõi findings theo rule, FP/FN fixtures, incomplete scans, runtime, baseline matching và CI failures.

## 7. So sánh A/B trên cùng code

Không nên so sánh chỉ bằng tổng số findings. Hãy chạy phiên bản cũ và mới trên cùng snapshot, lưu raw report, rồi chuẩn hóa và so sánh từng lớp.

### 7.1. Quy trình A/B có thể tái lập

1. Chốt commit, build artifacts, JDK và dependency lock.
2. Chạy analyzer phiên bản cũ với config cũ; lưu raw report và diagnostics.
3. Chạy analyzer phiên bản mới trên đúng snapshot; giữ config tương đương nếu schema còn tương thích.
4. Xuất effective config và enabled-rule list cho cả hai.
5. Chuẩn hóa rule ID qua migration map đã xác minh.
6. Deduplicate theo cùng policy nhưng giữ raw finding references.
7. So sánh findings theo identity, rule, location, path, severity và state.
8. Triage mẫu findings mới, biến mất và thay đổi.
9. Chạy positive/negative regression fixtures.
10. Ghi kết luận và điều kiện rollout.

### 7.2. Bảng phân loại chênh lệch

| Nhóm diff | Ý nghĩa | Cần làm |
| --- | --- | --- |
| `UNCHANGED` | Cùng finding, cùng semantics | Giữ disposition nếu evidence vẫn còn hợp lệ |
| `RENAMED` | Rule ID/name đổi nhưng contract tương đương | Ánh xạ identity và kiểm tra migration |
| `NEW` | Finding chỉ có ở bản mới | Xác minh rule/default/matcher/path |
| `MISSING` | Finding chỉ có ở bản cũ | Kiểm tra rule retired/disabled, threshold, scope và regression |
| `MOVED` | Finding còn nhưng location/path đổi | So sánh symbol, AST node và fingerprint |
| `SEVERITY_CHANGED` | Severity mapping/default đổi | Review policy; không coi là detector change tự động |
| `SPLIT_OR_MERGED` | Một finding cũ thành nhiều finding mới hoặc ngược lại | Review root cause và child paths |
| `UNKNOWN_DIFF` | Không đủ metadata để match | Manual review; không tự đóng |

### 7.3. So sánh nhiều hơn một con số

Ghi lại:

- Raw findings theo rule/severity.
- Normalized findings sau migration map.
- New, missing, moved, split/merged và unchanged.
- Parser/build errors, unresolved calls, skipped files và timeout.
- Positive/negative fixture outcomes.
- Runtime/memory và scan completeness.
- Suppression/baseline match count.

Tổng findings giảm có thể do fix thật, rule bị disable, threshold tăng, scope giảm hoặc scan incomplete. Phải phân rã trước khi kết luận.

### 7.4. Không thay đồng thời quá nhiều biến

Nếu bắt buộc phải nâng JDK hoặc dependency cùng analyzer, chạy một ma trận để tách nguyên nhân:

| Run | Analyzer | JDK/classpath | Config |
| --- | --- | --- | --- |
| A | Old | Old | Old |
| B | New | Old | Old/migrated |
| C | Old | New | Old |
| D | New | New | New |

Run B so với A cô lập phần lớn analyzer change; C so với A giúp phát hiện environment drift; D là cấu hình đích cuối. Nếu không thể chạy ma trận đầy đủ, ghi rõ yếu tố chưa cô lập và mức độ chắc chắn của kết luận.

## 8. Điều tra finding mới sau upgrade

Một finding mới có thể là positive thật vừa được phát hiện, false positive mới, rule default mới được bật hoặc lỗi do classpath/config. Hãy đi theo evidence.

### 8.1. Kiểm tra rule có thực sự mới được bật không

- So enabled-rule lists và preset.
- Xem rule ID có alias/retired mapping không.
- Kiểm tra config file được load trong IDE và CI.
- Xem severity/threshold override.
- Kiểm tra rule có bị chạy nhiều lần do module duplication không.

Nếu chỉ activation đổi, finding có thể phản ánh policy mới chứ không phải matching thay đổi.

### 8.2. Xác minh property của finding

Với NPE, kiểm tra receiver nullness tại dereference, CFG guard và assignment. Với SQL injection, kiểm tra source, propagation, sanitizer theo context và JDBC sink. Với resource leak, kiểm tra ownership, close contract và exceptional paths.

Không kết luận dựa trên tên biến, tên method hoặc một dòng code tách khỏi call path.

### 8.3. Đọc diagnostic mới theo thứ tự

1. Rule ID và rule description.
2. Source/sink location hoặc AST node được đánh dấu.
3. Call path/data-flow path.
4. Path condition và branch constraints nếu có.
5. Resolved method/owner/descriptor.
6. Source/sink/sanitizer models và assumptions.
7. Analyzer warnings về unresolved targets hoặc incomplete analysis.

Nếu phiên bản mới cung cấp path chi tiết hơn, dùng bằng chứng ấy để xác minh thay vì chỉ so vị trí highlight.

### 8.4. Khi nào nên xác nhận là true positive?

Khi code và assumptions chứng minh property vi phạm, chẳng hạn untrusted input thực sự tới SQL execution mà không có parameterization phù hợp. Ghi finding là confirmed và đánh giá risk theo deployment. Việc finding chỉ xuất hiện sau upgrade không làm nó bớt đúng.

### 8.5. Khi nào nên xác nhận false positive?

Chỉ khi có bằng chứng theo đúng contract: path không khả thi, symbol/API nhận diện sai, source không thể đến từ untrusted entry point trong scope, sanitizer đúng ngữ cảnh hoặc target không thể được gọi theo deployment đã xác minh. Ghi rationale và model gap nếu có.

### 8.6. Khi chưa đủ thông tin

Nếu dependency chưa resolve, reflection target unknown, framework callback chưa model hoặc path solver trả `UNKNOWN`, giữ trạng thái unknown/incomplete. Đừng suppress để làm report sạch trước khi có evidence.
## 13. Ba tình huống thực tế và cách khoanh vùng

### 13.1. Rule ID đổi, số finding gần như không đổi

Một project nâng rule pack. Dashboard cho thấy 120 findings mới và 120 findings cũ biến mất. Vị trí, method và message gần giống nhau.

**Điều tra:**

1. Xem release notes và rule catalog.
2. Xác định old ID có alias/new ID hay không.
3. So sánh rule contract, severity, source/sink và matcher.
4. Chạy một tập fixtures cũ để kiểm tra behavior.
5. Xây migration map một-một chỉ khi semantics tương đương.
6. Match old/new findings theo stable symbol/path, giữ liên kết history.

**Kết luận có thể có:** rename thuần túy. Khi ấy cần migration baseline/suppression, không cần tạo 120 action items mới. Nhưng nếu rule mới thay property hoặc scope, phải review thay vì tự động map.

### 13.2. SQL injection findings tăng sau khi model hỗ trợ StringBuilder

Trước nâng cấp, tool không theo dõi `StringBuilder.append`; sau nâng cấp, nhiều source-to-sink paths mới xuất hiện.

```java
static void find(Statement statement, String requestName) throws SQLException {
    StringBuilder sql = new StringBuilder("SELECT id FROM users WHERE name='");
    sql.append(requestName).append("'");
    statement.executeQuery(sql.toString());
}
```

**Điều tra:**

- Xác nhận `requestName` được đánh dấu là untrusted source.
- Xem taint path có đi qua `append` và `toString` không.
- Xác nhận sink là JDBC execution method đã resolve.
- Kiểm tra có placeholder/parameter binding hoặc sanitizer đúng context không.
- Chạy positive fixture có StringBuilder và negative fixture với query parameterized.

**Kết luận có thể có:** semantic coverage được mở rộng và findings mới là true positives. Đây là improvement nếu positive/negative fixtures đều đúng, không phải regression chỉ vì số warning tăng.

### 13.3. Finding biến mất sau nâng cấp nhưng scan báo ít module hơn

Trước upgrade, 18 module được quét; sau upgrade report chỉ có 14 module. Một finding security cũ biến mất.

**Điều tra:**

- So module list, build profiles và source roots.
- Xem config key cũ có bị rename khiến module include không còn được load.
- Kiểm tra build plugin execution trong từng module.
- Xác nhận rule execution count và file coverage.
- Chạy lại trên module bị thiếu với config đúng.

**Kết luận có thể có:** configuration migration làm scope giảm. Finding chưa resolved; scan mới là incomplete đối với scope dự kiến.

### 13.4. IDE và CI dùng hai rule pack khác nhau

IDE hiển thị một rule ID mới nhưng CI vẫn dùng ID cũ. Developer dismiss finding trong IDE, nhưng PR vẫn fail ở CI.

**Điều tra:**

- Xem plugin/engine/rule pack version của IDE.
- Xem resolved dependency và config trong CI.
- Kiểm tra profile, JDK và cache.
- So effective config, suppression store và baseline version.
- Chuẩn hóa version qua một tool manifest dùng chung nếu hệ sinh thái hỗ trợ.

Không yêu cầu developer tạo suppression mới cho tới khi hai môi trường dùng cùng rule semantics và policy.

### 13.5. Bảng quyết định nhanh

| Bằng chứng quan sát | Kết luận tạm thời | Bước kế tiếp |
| --- | --- | --- |
| Old ID biến mất, new ID xuất hiện cùng path | Có thể rename | Xác minh contract/migration map |
| New finding ở code cũ, rule vừa bật | Default/preset đổi | Review policy và enabled list |
| New finding có path dài hơn, thêm propagator | Semantic coverage đổi | Kiểm tra taint/summary model và fixtures |
| Missing finding cùng module bị skip | Scope/build regression | Sửa config/build, quét lại |
| Finding mất nhưng positive fixture cũng mất | Có nguy cơ FN regression | Chặn rollout, tạo issue analyzer |
| Severity đổi nhưng finding/path giữ nguyên | Metadata/policy change | Review CI gate và severity mapping |
| Suppression cũ không match sau rename | Migration gap | Map theo từng finding, không blanket suppress |

## 14. Rollout rule pack mới an toàn

Một bản nâng cấp nên đi qua một giai đoạn đánh giá trước khi trở thành merge blocker trên toàn repository.

### 14.1. Chuẩn bị trước upgrade

- Pin phiên bản analyzer và rule pack hiện tại.
- Lưu raw report, effective config, baseline và suppression inventory.
- Chạy positive/negative/boundary fixtures quan trọng.
- Ghi scan completeness, runtime và current gate outcomes.
- Xác định owner chịu trách nhiệm migration và rollback.

### 14.2. Chạy thử ở chế độ quan sát

Chạy bản mới trên một branch hoặc CI job không chặn merge. Thu thập:

- Findings mới/mất/di chuyển theo rule.
- Rule activation/default/severity changes.
- False-positive/unknown samples.
- Positive controls và regression fixtures.
- Runtime, memory, timeout và scan completeness.
- Baseline/suppression migration mismatches.

Chỉ nâng sang bước tiếp khi các thay đổi quan trọng đã có disposition.

### 14.3. Phê duyệt migration

Migration review nên có:

| Người/nhóm | Trách nhiệm |
| --- | --- |
| Rule/analyzer owner | Xác minh rule semantics, release notes và migration map |
| Security/code quality reviewer | Xác minh TP/FP, severity và risk |
| Build/DevEx owner | Xác minh JDK, classpath, build/CI integration |
| Module owner | Xác minh entry points, framework context và ownership |
| Baseline maintainer | Review fingerprint, suppressions và historical links |

Không cần mọi tổ chức có đúng năm vai trò riêng; điều quan trọng là các trách nhiệm này được thực hiện và ghi nhận.

### 14.4. Rollout theo từng nhóm rule/module

- Bắt đầu với rule có contract ổn định và fixtures tốt.
- Mở rộng sang rule security có model/taint path mới sau review.
- Theo dõi module có parser hoặc dependency đặc thù riêng.
- Chỉ bật gate sau khi scan completeness và positive controls đạt yêu cầu.
- Giữ full scan theo lịch/release trong khi PR gate đang rollout.

### 14.5. Rollback có điều kiện

Nếu bản mới làm mất positive fixtures, tạo findings sai hàng loạt, scan incomplete hoặc làm CI không thể chạy ổn định:

1. Dừng rollout rule pack mới ở phạm vi bị ảnh hưởng.
2. Giữ nguyên raw report và diagnostics của cả hai version.
3. Pin lại version cũ hoặc disable riêng phần thay đổi đã xác định theo policy.
4. Không xóa findings mới; lưu chúng để review sau.
5. Tạo regression reproduction và báo maintainer/vendor.
6. Chỉ thử lại khi có fix/migration guide và fixture chứng minh behavior.

Rollback là biện pháp khôi phục khả năng kiểm soát, không phải bằng chứng phiên bản mới sai trong mọi trường hợp. Nếu bản mới phát hiện lỗi thật, giữ finding trong risk/backlog dù tạm quay về analyzer cũ.

### 14.6. Tiêu chí hoàn tất upgrade

Một upgrade có thể được coi là hoàn tất khi:

- Engine/rule pack/config versions đã pin và ghi nhận.
- Rule rename/split/merge/retire đã có migration disposition.
- Default activation, severity, thresholds và scope được review.
- Positive/negative/boundary fixtures pass theo contract mới.
- Baseline/suppression links đã migrate hoặc được review thủ công.
- CI/IDE/build dùng cấu hình nhất quán trong scope đã cam kết.
- Không có scan gap/unknown quan trọng bị giấu.
- Owner biết cách xử lý findings mới và cách rollback.
## 15. Bài tập tự kiểm tra: điều tra thay đổi rule sau nâng cấp

Với mỗi tình huống, hãy xác định **nhóm nguyên nhân**, **bằng chứng cần lấy**, **fixture/kiểm tra cần chạy** và **quyết định tiếp theo**. Không kết luận chỉ từ số lượng findings.

### Bài 1 — Rule ID đổi, finding không đổi

Sau upgrade, 80 findings cũ biến mất và 80 findings mới xuất hiện ở cùng method/sink. Có thể tự động map toàn bộ không? Cần xác minh điều gì?

### Bài 2 — Default activation

Số findings tăng gấp đôi, nhưng raw code và rule IDs không đổi. Release notes nói preset mới bật thêm security rules. Đây là semantic matching regression hay policy/config change? Cần lưu bằng chứng nào?

### Bài 3 — Severity đổi

Finding giữ nguyên vị trí và path, nhưng severity từ Medium lên High. Precision/recall có tự thay đổi không? Những policy nào có thể bị ảnh hưởng?

### Bài 4 — AST parser mới

Một file dùng record/pattern matching trước đây bị parser skip; sau upgrade có findings. Có nên xem các findings là false positives vì chỉ xuất hiện sau upgrade không? Cần kiểm tra gì?

### Bài 5 — API cùng tên

Rule cấm java.lang.Thread.sleep nhưng bản mới báo cả AppThread.sleep. Những thông tin nào cần kiểm tra để xác định symbol resolution regression?

### Bài 6 — Taint qua StringBuilder

Rule SQL injection trước đây bỏ sót input được nối bằng StringBuilder; bản mới báo. Hãy nêu positive fixture, negative fixture và bằng chứng path cần xem.

### Bài 7 — Finding biến mất

Một SQL injection finding cũ không còn sau upgrade. Rule execution log cho thấy rule vẫn enabled, nhưng module chứa file đó bị skip vì source level không hỗ trợ. Có thể đóng issue không?

### Bài 8 — Classpath drift

IDE và CI dùng cùng analyzer version nhưng report khác nhau. CI không resolve được một JAR mà IDE có. Vì sao điều này ảnh hưởng matching? Cần so sánh gì?

### Bài 9 — Rule split

Một rule INJECTION cũ được thay bằng SQL_TAINT và CMD_TAINT. Một suppression cũ áp dụng cho một method gọi Runtime.exec. Có thể copy suppression sang cả hai rule mới không?

### Bài 10 — Rule merge

Hai rule resource leak được hợp nhất. Baseline tạo duplicate findings. Cần chuẩn hóa những gì trước khi deduplicate?

### Bài 11 — Threshold tăng

Findings giảm 60% sau upgrade; threshold default tăng từ 0.6 lên 0.85. Có thể kết luận precision tăng không? Cần đo gì để biết recall?

### Bài 12 — Severity gate

Số findings không đổi nhưng CI bắt đầu fail vì default severity đổi từ Warning sang Error. Đây là detector change hay gate/policy change? Xử lý thế nào?

### Bài 13 — Suppression mismatch

Annotation suppression cũ không còn áp dụng sau AST upgrade. Có nên thêm wildcard suppression cho cả package để CI xanh không? Rủi ro gì?

### Bài 14 — Positive fixture bị mất

Sau upgrade, một positive SQL injection fixture không còn finding, trong khi rule vẫn enabled và scan complete. Nên phân loại thế nào và cần làm gì trước rollout?

### Bài 15 — Negative fixture bắt đầu báo

Một negative fixture dùng PreparedStatement parameter binding bắt đầu bị báo SQL injection. Những nguyên nhân model/matcher nào cần kiểm tra?

### Bài 16 — Fingerprint đổi

Một finding có cùng rule semantics và sink nhưng line number, AST node range và fingerprint đổi. Có thể coi là issue mới không? Baseline match nên dựa vào gì?

### Bài 17 — IDE/CI lệch phiên bản

IDE đã nâng rule pack, CI chưa nâng. Developer dismiss finding trong IDE nhưng CI vẫn fail. Làm sao đồng bộ và xử lý suppression hiện có?

### Bài 18 — Config key bị retire

Tool vẫn chạy thành công nhưng log báo một config key không nhận diện; nhiều rules trở về default. Vì sao exit code 0 không đủ? Cần kiểm tra gì?

### Bài 19 — Rollback

Rule pack mới làm mất một số positive controls và tạo nhiều false positives. Có thể rollback ngay và xóa findings mới không? Những dữ liệu nào cần giữ?

### Bài 20 — Kế hoạch upgrade

Hãy viết checklist tối thiểu để nâng analyzer/rule pack trên monorepo Java có nhiều module, generated code, framework callbacks và bytecode analysis. Nêu điều kiện để bật gate.

<details>
<summary>Đáp án và giải thích</summary>

1. Chưa. Có thể là rename, nhưng cần release notes/migration map, contract, severity, source/sink, path và fixtures. Map một-một chỉ khi semantics tương đương; giữ old/new finding links.
2. Đây là **policy/config change** do activation default/preset. Lưu release notes, enabled-rule lists, effective config và số findings theo từng rule; sau đó triage các rule mới bật.
3. Precision/recall không tự đổi vì chỉ severity metadata đổi; nếu threshold/gating thay đổi thì tập predicted positives có thể đổi. CI exit policy, dashboards và priority bị ảnh hưởng.
4. Không. Parser coverage được mở rộng có thể phát hiện code trước đây chưa được phân tích. Kiểm tra AST node, symbol/type, positive/negative fixtures và diagnostic; chỉ gắn FP khi có bằng chứng.
5. Kiểm tra resolved owner, method descriptor, imports, classpath và symbol binding. Rule chỉ nên match java.lang.Thread.sleep; thêm fixture với class cùng tên và kiểm tra resolved symbol.
6. Positive: HTTP input qua StringBuilder tới Statement.executeQuery. Negative: query template cố định và parameter binding trên cùng PreparedStatement. Xem source, append/toString propagation, sink symbol và path conditions.
7. Không. Module bị skip nên kết quả là **INCOMPLETE**; giữ issue và bổ sung parser/source-level support rồi quét lại.
8. Classpath quyết định type resolution, overload, interface targets và library models. So resolved dependencies/checksums, JDK, build profile, source roots và effective config.
9. Không. Rule split cần map theo từng finding/property. Suppression cho Runtime.exec không nên được mở rộng sang SQL; giữ scope, rationale và expiry.
10. Chuẩn hóa old/new rule IDs, root cause, resource identity, ownership contract, source location/path và unit of counting; giữ raw child findings để verify từng resource.
11. Không. Threshold tăng có thể làm findings giảm bằng cách bỏ các candidate confidence thấp; precision có thể tăng hoặc không, recall có thể giảm. Chạy labeled fixtures/benchmark ở cả hai threshold và tính TP/FP/FN.
12. Đây là **gate/policy change** nếu finding/path giữ nguyên. Review severity mapping và exit-code policy; quyết định override tường minh, không tắt detector chỉ để build xanh.
13. Không. Wildcard có thể suppress findings mới hoặc rule khác. Xác định annotation target/syntax mới, migrate theo issue cụ thể, giữ owner/rationale/expiry và chạy positive controls.
14. Có nguy cơ **false negative/regression**. Dừng rollout, giữ reports, tái hiện fixture, so matcher/model/CFG/taint path, kiểm tra release notes và báo maintainer; không cập nhật baseline như thể issue đã sửa.
15. Kiểm tra PreparedStatement object identity, SQL template, setter và execute có cùng statement không; xem source/sink model, parameter binding semantics và alias/points-to. Negative fixture phải được giữ làm regression test.
16. Không tự động. Match theo stable symbol/method descriptor, sink/source, call path/root cause và migration map; location chỉ là một tín hiệu. Review confidence thấp và giữ history.
17. Đồng bộ engine/rule pack/config manifest, JDK và classpath. Dùng cùng rule IDs/effective config; migrate suppression theo từng issue và không coi IDE dismissal là FP nếu chưa triage.
18. Exit code 0 chỉ cho biết process kết thúc thành công, không chứng minh config đã được hiểu. Kiểm tra unknown/deprecated key warnings, effective config, enabled-rule list, defaults và scan completeness.
19. Có thể rollback theo policy để khôi phục ổn định, nhưng không xóa findings mới. Giữ raw reports, logs, manifests, config diff, fixture results và migration map; triage finding mới để giữ true positives trong backlog.
20. Pin versions; chốt revision/JDK/build/classpath; lưu effective config và raw baseline; đọc migration guide; kiểm tra rule rename/split/merge/default/severity/scope; chạy A/B; xác minh parser/models/CFG/data flow; chạy positive/negative/boundary fixtures; migrate suppression/baseline có approval; pilot không chặn; bật gate khi completeness, positive controls, diagnostics và policy đạt yêu cầu.

</details>

## 16. Tổng kết: nâng cấp phải giữ được ý nghĩa của rule

Sau nâng cấp analyzer, rule ID, tên hiển thị, defaults, severity, threshold, scope, AST/type matching, CFG, data-flow model và baseline fingerprint đều có thể thay đổi. Những thay đổi đó có thể là rename thuần túy, mở rộng semantic coverage, sửa bug, policy change hoặc regression. **Không thể phân biệt chúng chỉ bằng tổng số findings.**

Hãy giữ nguyên source revision và build inputs, lưu effective configuration, kiểm tra rule execution và scan completeness, rồi chạy A/B giữa hai phiên bản. Chuẩn hóa old/new rule identities bằng migration map có nguồn; phân loại findings thành unchanged, renamed, new, missing, moved, split/merged và unknown. Dùng positive/negative/boundary fixtures để xác minh matching semantics, nhất là khi thay đổi liên quan symbol resolution, reachability, taint propagation hoặc framework models.

Baseline và suppression cần migration có kiểm soát. Không tự động đóng finding biến mất, không copy suppression hàng loạt khi rule split và không coi unknown/incomplete là clean. Nếu rule mới phát hiện lỗi thật, giữ issue trong backlog ngay cả khi cần rollback tạm thời. Nếu rule cũ bị retire, xác minh replacement có cùng property và scope trước khi archive.

Một upgrade an toàn có version pinning, provenance, regression fixtures, owner, approval, rollout theo giai đoạn và rollback plan. Chỉ bật gate sau khi config/effective rule set rõ ràng, positive controls còn được phát hiện, negative fixtures không báo sai, scope hoàn tất và findings mới có thể được triage. **Mục tiêu không phải giữ nguyên số cảnh báo; mục tiêu là giữ đúng cam kết phát hiện của từng rule qua mỗi lần nâng cấp.**
