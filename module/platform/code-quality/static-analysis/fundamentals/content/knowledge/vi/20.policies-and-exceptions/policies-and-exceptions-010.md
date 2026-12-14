# Quản lý cấu hình có phiên bản và rà soát thay đổi chính sách

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **cấu hình của công cụ**, **chính sách kiểm soát chất lượng/bảo mật**, **baseline**, **suppression** và **ngoại lệ chấp nhận rủi ro**.
- Thiết kế cách lưu **policy-as-code** trong Git, phiên bản hóa rule set, profile, phạm vi phân tích và tiêu chí quality gate mà không nhầm việc đổi mức hiển thị với việc mã đã được sửa.
- Giải thích vì sao kết quả quét Java phụ thuộc **commit, tool/engine, rule pack, JDK, bytecode, dependency, entry point, source/sink model và cấu hình có hiệu lực**.
- Đánh giá tác động của một thay đổi chính sách qua **diff cấu hình, chạy thử trước–sau, phân loại finding mới/mất, và kiểm thử đối chứng positive/negative**.
- Thiết kế vòng đời ngoại lệ có **phạm vi hẹp, lý do, người chịu trách nhiệm, phê duyệt phù hợp, thời hạn và lần rà soát tiếp theo**.
- Phân biệt **false positive đã chứng minh**, **giới hạn công cụ**, **accepted risk**, **biện pháp kiểm soát bù** và **finding đã được sửa**.
- Áp dụng chính sách trong IDE, build và CI với khả năng truy vết, hạn chế thay đổi im lặng, không đưa secret vào cấu hình hoặc log.
- Lập checklist review cho thay đổi rule nghiêm trọng, baseline lớn, suppression hàng loạt và ngoại lệ sắp hết hạn.

Bài thuộc chương **Chính sách và ngoại lệ** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giới thiệu phân tích tĩnh mã nguồn/bytecode Java dựa trên CFG, luồng dữ liệu, diễn giải trừu tượng và quy tắc phát hiện lỗi/nguy cơ bảo mật; đồng thời dạy đọc cảnh báo, nhận diện false positive và đưa công cụ vào IDE, build, CI. **Chính sách** là lớp quyết định tổ chức sẽ áp dụng những kết quả phân tích ấy **như thế nào**, chứ không thay thế sự chính xác của bản thân bộ phân tích.

> **Luận điểm cốt lõi:** “Không còn cảnh báo trên dashboard” không đồng nghĩa “đã hết lỗi”. Cảnh báo có thể biến mất vì **rule bị tắt, scope bị thu hẹp, severity bị hạ, baseline/suppression thay đổi, dependency khác hoặc scanner không hoàn tất**. Vì vậy mọi thay đổi chính sách cần có **phiên bản, diff, bằng chứng tác động và người phê duyệt**.

## 1. Năm khái niệm phải tách ra

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Cấu hình phân tích** (*analysis configuration*) | Scanner phân tích gì và bằng mô hình nào? | Rule bật/tắt, classpath, module, nullness default, call depth |
| **Chính sách** (*policy*) | Kết quả nào cần xem, cần sửa hoặc chặn phát hành? | Không chấp nhận finding mới mức Critical thuộc nhóm injection |
| **Quality gate** | Điều kiện tự động làm job đạt/không đạt? | Fail PR khi có finding mới chưa được chấp nhận ở nhóm ưu tiên cao |
| **Baseline/suppression** | Finding nào được coi là đã biết hoặc bị ẩn theo quy ước? | Danh sách finding tồn tại trước ngày bắt đầu áp dụng gate |
| **Ngoại lệ/waiver** | Ai cho phép tạm thời không tuân một yêu cầu, vì sao, đến khi nào? | Finding đã xác minh nhưng được chấp nhận trong một release theo kế hoạch sửa |

Một ví dụ dễ nhầm:

```text
Rule NULL_DEREFERENCE phát hiện 12 finding.

Policy A:    Hiển thị cả 12; chặn build nếu có finding mới.
Policy B:    Hiển thị cả 12; chỉ chặn mức Critical.
Baseline:    Đánh dấu 9 finding là "đã biết".
Suppression: Ẩn 2 finding tại một số vị trí đã nêu.
Waiver:      Chấp nhận tạm 1 finding có người chịu trách nhiệm.
```

**Số vấn đề tiềm năng trong mã không tự thay đổi** khi ta chọn B thay A, cập nhật baseline, suppress hay cấp waiver. Điều thay đổi là **trạng thái báo cáo và quyết định quản trị**.

### Phân biệt phát hiện với quyết định

Một mô hình tổng quát:

\[
Findings = Analyze(P, M, Rules, Scope, Config)
\]

\[
Decision = Gate(Findings, Severity, Baseline, Suppressions, Exceptions, Policy).
\]

Ở đây `P` là mã/artifact, `M` là mô hình môi trường và dependency. Hai hàm có thể được triển khai trong cùng công cụ, nhưng về mặt thiết kế nên tách **detection** với **triage/gating**.

Nếu gate PASS, ta chỉ biết **quyết định theo chính sách được cấu hình** là PASS; chưa chứng minh chương trình không có lỗi.

## 2. Vì sao phải quản lý cấu hình bằng phiên bản?

Giả sử source Java không đổi:

```java
final class Greeting {
    static int length(String value) {
        return value.length();
    }
}
```

Một lần quét báo `POSSIBLE_NULL_DEREFERENCE`. Lần quét sau không còn báo. Những khả năng:

1. Rule đã bị tắt.
2. Rule vẫn bật nhưng nullness default chuyển từ **UNKNOWN** sang **NON_NULL**.
3. Classpath/method summary hoặc tập caller thay đổi.
4. Module chứa `Greeting` bị exclude.
5. Baseline hoặc suppression che finding.
6. Engine nâng phiên bản và sửa thuật toán.
7. Phân tích bị timeout hoặc job chỉ hiển thị changed lines.

Nếu không lưu **cấu hình có hiệu lực của cả hai lần**, không thể kết luận một finding biến mất do **mã an toàn hơn** hay do **chính sách/mô hình khác**.

### Mục tiêu của versioning

- **Truy vết:** biết ai thay rule, khi nào, vì sao.
- **Tái lập:** dựng lại điều kiện của một kết quả đã phát hành.
- **Review:** nhìn rõ một thay đổi làm tăng hay giảm vùng phát hiện.
- **Rollback:** khôi phục profile an toàn khi bản cấu hình mới tạo tác động ngoài dự kiến.
- **Phân quyền:** hạn chế việc một cá nhân tự tắt rule rồi tự phê duyệt.
- **Đo lường:** giải thích biến động số finding qua các phiên bản.

Phiên bản Git là điểm neo tốt; với tool dùng **rule pack hoặc profile do server quản lý**, cần lưu thêm **snapshot/digest của cấu hình thực sự được áp dụng**.

## 3. Policy-as-code: nguyên tắc thiết kế

**Policy-as-code** là cách định nghĩa quy tắc quản trị thành cấu hình có thể review và kiểm tra tự động, tương tự thay đổi mã nguồn.

Đặc điểm nên có:

- Lưu ở nơi có **version control**, lịch sử thay đổi và quy trình review.
- Dùng cấu trúc máy đọc được, **schema** và ràng buộc hợp lệ.
- Tách **profile phân tích** khỏi **quality gate** và **danh sách ngoại lệ**.
- Mỗi ngoại lệ có người sở hữu và thời hạn; không có “ngoại lệ vĩnh viễn vô danh”.
- Không chứa mật khẩu, token, khóa bí mật hoặc dữ liệu khách hàng.
- Có test kiểm tra việc rule bị tắt, include/exclude quá rộng hoặc baseline bị thay không kiểm soát.
- Mọi lần quét lưu được **revision/digest của policy**.

### Ví dụ cấu hình khái niệm

```yaml
# Mẫu mô tả tự định nghĩa; KHÔNG phải file config có thể
# đưa trực tiếp vào bất kỳ sản phẩm analyzer nào.
schema_version: 1
policy_id: "java-static-analysis-main"
revision: "example-policy-revision-3"

analyzer:
  engine: "EXAMPLE_ANALYZER"
  version: "EXAMPLE_PINNED_VERSION"
  profile_digest: "EXAMPLE_PROFILE_SHA256"

scope:
  include_modules: [":api", ":service", ":repository"]
  include_tests: false
  exclude_globs:
    - "**/generated/**"

rules:
  enabled:
    - "NULL_DEREFERENCE"
    - "RESOURCE_LEAK"
    - "SQL_TAINT_FLOW"
  disabled: []

gate:
  mode: "new-findings"
  block_rule_groups: ["security-critical", "correctness-high"]
  on_incomplete_analysis: "fail"

baseline:
  digest: "EXAMPLE_BASELINE_SHA256"

exceptions:
  source: "APPROVED_EXCEPTION_REGISTRY"
```

**Các tên rule, trường và giá trị `EXAMPLE_*` chỉ là minh họa.** Cách cấu hình thật phụ thuộc scanner/build plugin. Không được sao chép mẫu rồi khẳng định nó đã được công cụ hiểu.

### Tránh một tệp cấu hình khổng lồ

Trong dự án lớn, có thể tách:

| Thành phần | Nhiệm vụ | Quyền thay đổi |
|---|---|---|
| Rule profile | Chọn rule, tùy chọn phân tích, severity mặc định | Nhóm quản trị code quality/security |
| Build/scan configuration | Source roots, classpath, JDK, time/memory budget | Nhóm build/platform phối hợp chủ module |
| Gate policy | Điều kiện chặn PR/release và trạng thái incomplete | Người có quyền quyết định chất lượng phát hành |
| Baseline | Danh sách finding lịch sử đã được xác minh | Có review và công cụ so diff |
| Exception registry | Waiver/accepted risk với owner, expiry | Người có thẩm quyền chấp nhận rủi ro |

Tách cấu trúc nhằm giúp review đúng loại thay đổi; **không có nghĩa mỗi hệ thống bắt buộc phải dùng năm file**.

## 4. Chốt cấu hình “có hiệu lực”, không chỉ file đã commit

Một công cụ có thể nhận cấu hình từ nhiều nguồn:

```text
             Policy trong Git
                    |
       Project/profile defaults
                    |
       Module-specific overrides
                    |
       CLI flags / CI variables
                    |
          Server-side profile
                    |
                    v
        Effective scan configuration
```

Thứ tự ưu tiên thực sự **phụ thuộc từng công cụ**. Sơ đồ trên chỉ cho thấy nhiều lớp có thể cùng ảnh hưởng. Không tự giả định “CLI luôn thắng server”, hay “config trong Git luôn được áp dụng”.

Ví dụ:

```text
Git policy:          SQL_TAINT_FLOW = enabled
CI command override: SQL_TAINT_FLOW = disabled
Run report:          0 SQL findings
```

Nếu chỉ lưu file Git, người review có thể tưởng rule đã chạy. Vì vậy một lần quét đáng tin cần ghi:

1. **Policy revision được chọn**.
2. **Cấu hình đã resolve sau mọi override** (loại bỏ secret).
3. **Engine/rule/profile version** thực sự được tải.
4. **Những module/file được quét** và bị skip.
5. **Suppression/baseline đã áp dụng**.
6. **Trạng thái scan**: thành công hoàn chỉnh, incomplete, timeout hay failed.

### Cấu hình động

Với rule profile chỉnh từ UI hoặc dịch vụ phía server, một profile tên `"default"` có thể thay đổi sau một lần scan. Nên lưu **revision, snapshot hoặc digest nội dung**. **Tên profile không phải bằng chứng tính bất biến.**

## 5. Phiên bản của policy và phiên bản của công cụ không đồng nhất

Có ít nhất bốn trục phiên bản:

\[
V=(V_{policy},V_{engine},V_{rules},V_{environment}).
\]

| Trục | Khi thay đổi có thể xảy ra gì? |
|---|---|
| **Policy revision** | Thay điều kiện chặn build, baseline, scope hoặc ngoại lệ |
| **Analyzer engine** | Cải tiến CFG, alias, summary, call graph, parser/bytecode |
| **Rule pack/model** | Thêm nguồn/sink, đổi hợp đồng thư viện, điều chỉnh độ nghiêm trọng |
| **Môi trường** | JDK, dependency, generated source, profile runtime, config deployment |

Một lần nâng `V_{engine}` có thể làm số cảnh báo đổi dù policy file không đổi. Một lần cập nhật `V_{policy}` có thể đổi gate mà không thay khả năng phát hiện.

### Semantic versioning cho policy: có thể dùng, nhưng phải mô tả

Nếu tổ chức dùng các số kiểu `major.minor.patch`:

- **Major**: thay đổi yêu cầu tuân thủ đáng kể, ví dụ bắt đầu chặn một họ security rule.
- **Minor**: thêm rule theo lộ trình với thời gian chuyển đổi.
- **Patch**: sửa metadata, mô tả hoặc một giới hạn scope nhỏ đã được giải thích.

Đây chỉ là **quy ước nội bộ có thể lựa chọn**, không phải chuẩn chung bắt buộc cho cấu hình analyzer. **Commit SHA/digest** vẫn nên dùng để xác định chính xác nội dung.

## 6. Những thay đổi nào bắt buộc phải review?

Không phải mọi thay đổi policy đều có cùng mức rủi ro.

| Thay đổi | Rủi ro điển hình | Bằng chứng review cần thiết |
|---|---|---|
| Bật thêm rule | Nhiều warning mới, khả năng FP | Canary scan, ví dụ TP/FP, kế hoạch xử lý |
| Tắt rule | FN do không còn phát hiện | Lý do, đánh giá tác động và phê duyệt phù hợp |
| Hạ severity | Finding có thể không còn chặn build | Rủi ro thật, policy gate trước/sau |
| Thay default nullness | FP/FN qua nhiều caller | Positive/negative fixture theo ngữ nghĩa Java |
| Thêm source/sink bảo mật | Thay nhiều taint path | Tính đúng mô hình, dữ liệu đầu vào, dependencies |
| Bỏ một sanitizer model | Tăng warning có thể dư | Ví dụ JDBC/template/encoding tương ứng |
| Thay include/exclude | File hoặc module không còn được quét | Danh sách file bị loại và mức độ nhạy cảm |
| Tăng baseline hàng loạt | Finding thực bị đánh dấu “cũ” | Diff từng finding, chủ sở hữu và kế hoạch trả nợ |
| Thêm suppression rộng | Che cả finding tương lai | Phạm vi nhỏ nhất, lý do có chứng cứ |
| Gia hạn ngoại lệ | Rủi ro kéo dài | Bằng chứng hiện tại, owner, hạn xử lý và phê duyệt mới |
| Chuyển full → incremental | Có thể bỏ sót caller chịu tác động | Cơ chế cache/invalidation, kiểm tra đối chiếu full scan |

**Một thay đổi “chỉ cấu hình” có thể quan trọng như thay mã bảo mật** nếu nó khiến scanner không còn thấy đường nguy hiểm.

### Đặt câu hỏi về hướng sai lệch

- Thay đổi **giảm số cảnh báo** vì chứng minh đường an toàn hơn, hay vì bớt quét?
- Thay đổi **tăng số cảnh báo** vì phát hiện nhiều bug thật, hay vì mô hình kém chính xác?
- Lợi ích hiệu năng có đánh đổi **completeness trong phạm vi được công bố** không?
- Có cơ chế quan sát **regression** sau khi merge không?

## 7. Ví dụ Java: đổi nullness policy có thể tạo false negative

Giả sử một phương thức không có annotation:

```java
final class NameFormatter {
    static int length(String name) {
        return name.length();
    }
}
```

Nếu `name` được phép null từ caller, `length(null)` gây `NullPointerException`. Một checker khi thiếu hợp đồng có thể dùng trạng thái **UNKNOWN/MAYBE_NULL** và cảnh báo.

Một người quản trị muốn giảm số warning nên đặt giả định:

```text
unannotated_parameters = NON_NULL
```

Nếu rule mới diễn giải mọi tham số không annotation là non-null **mà không có hợp đồng bảo đảm ở mọi caller**, cảnh báo có thể biến mất dù đường `length(null)` vẫn tồn tại. Đây là nguy cơ **false negative do policy/model**.

**Không phải mọi checker có cùng cấu hình hoặc quy tắc mặc định.** `unannotated_parameters` là tên lựa chọn **minh họa**, không phải một cờ CLI chuẩn.

### Cặp regression cần giữ

```java
final class NullnessPolicyFixtures {
    static int unsafe(String name) {
        return name.length(); // Có NPE nếu name == null.
    }

    static int safe(String name) {
        return name == null ? 0 : name.length();
    }
}
```

Nếu môi trường kiểm thử định nghĩa `name` **có thể null**:

| Fixture | Kỳ vọng rule có đường NPE khả thi |
|---|---|
| `unsafe` | **Có finding** tại dereference |
| `safe` | **Không finding** do dereference null |

Nếu sau thay đổi policy cả hai đều **không cảnh báo**, không thể coi đó là cải thiện vì ca lỗi thật đã bị bỏ.

## 8. Rule bảo mật: thay source/sink model cũng là thay chính sách phân tích

Xét:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

final class Repository {
    static void unsafeQuery(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = '" + rawId + "'";
        try (Statement statement = connection.createStatement()) {
            statement.executeQuery(sql).close();
        }
    }

    static void safeQuery(String rawId, Connection connection)
            throws SQLException {
        String sql = "SELECT name FROM users WHERE id = ?";
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, rawId);
            statement.executeQuery().close();
        }
    }
}
```

Ở ví dụ này `rawId` được giả định đến từ **đầu vào không tin cậy**, điều kiện cần nêu cho rule taint. Truy vấn qua `PreparedStatement` được bind tham số phù hợp sẽ tách **giá trị** khỏi **cú pháp SQL** tại placeholder đó. Truy vấn nối chuỗi đưa input vào câu SQL động.

Nếu thay rule profile để:

- loại `Statement.executeQuery` khỏi tập **sink**, có thể bỏ sót một luồng nguy hiểm;
- coi bất kỳ `String.strip()` nào là **SQL sanitizer**, có thể tạo FN;
- coi mọi `PreparedStatement.setString` là SQL injection không xét placeholder, có thể tạo FP;
- quên đánh dấu tham số request là **source**, có thể không phát hiện đường đi nào.

### Hồi quy sau thay đổi rule

Giữ ít nhất hai fixture:

```text
Repository.unsafeQuery -> expected PRESENT (SQL_TAINT_FLOW)
Repository.safeQuery   -> expected ABSENT  (SQL_TAINT_FLOW)
```

Nhưng phải đảm bảo **harness gắn nguồn tainted cho `rawId`**, hoặc có một caller HTTP thực trong fixture. Nếu không, absence có thể do **source chưa được khai báo** chứ không phải rule chính xác.

**Lưu ý:** Loại bỏ SQL injection không tự chứng minh một endpoint có kiểm soát truy cập dữ liệu đúng; authorization là thuộc tính khác.

## 9. Quality gate: khác biệt giữa phát hiện, báo cáo và chặn build

Một policy có thể áp dụng nhiều bước:

```text
Analyze all eligible code
         |
         v
  Raw findings + scan status
         |
         v
  Baseline + suppression state
         |
         v
  Exceptions + severity policy
         |
         v
  Gate: PASS / FAIL / INCOMPLETE
```

**Không nên gộp `INCOMPLETE` với `PASS`.** Một scanner timeout, thiếu classpath hoặc bỏ qua module không thể tạo bằng chứng rằng module ấy không có cảnh báo.

### Ba loại gate

| Gate | Lợi ích | Giới hạn |
|---|---|---|
| **Zero findings** | Yêu cầu chặt và đơn giản về định nghĩa | Khó triển khai trên mã cũ; phụ thuộc chất lượng rule |
| **Zero new findings** | Ngăn thêm nợ mới, không chặn toàn bộ legacy code | Existing findings có thể kéo dài; cần baseline đáng tin |
| **Risk-based gate** | Ưu tiên nhóm mức độ và khả năng ảnh hưởng | Phải quản lý severity/exception minh bạch |

Một tổ chức có thể kết hợp: không thêm finding nghiêm trọng, lập kế hoạch cho backlog, và yêu cầu review các FP đang tranh luận.

### Thay severity không sửa lỗi

Nếu một rule `SQL_TAINT_FLOW` giảm từ `HIGH` xuống `LOW` và gate chỉ chặn HIGH:

```text
Raw SQL finding vẫn còn.
Độ nghiêm trọng trong policy đổi.
Gate có thể chuyển FAIL -> PASS.
Mã Java và rủi ro thực tế không tự thay đổi.
```

Do đó thay mức severity cần review như một **thay đổi quyết định quản trị**, không phải sửa chữa kỹ thuật.

## 10. Baseline: ghi nợ đã biết, không xóa nợ

**Baseline** là tập finding đã biết được dùng để phân biệt kết quả cũ với finding mới. Nó có thể tham chiếu fingerprint, rule ID, vị trí hoặc dữ liệu của một lần quét đã được phê duyệt.

Đặc điểm tốt:

- Có **commit/artifact và profile** tạo baseline.
- Có danh sách finding hoặc fingerprint thực tế, không chỉ tổng số.
- Có chủ sở hữu cho những nhóm vấn đề quan trọng.
- Có **phân biệt thêm, xóa, thay đổi** finding so với baseline trước.
- Cập nhật baseline phải có **review**, không làm tự động sau mỗi lần CI thất bại.

### Ví dụ baseline bị “làm sạch” giả

```text
Trước thay đổi:
  40 findings raw
  30 findings trong baseline
  10 new findings -> FAIL

Sau khi tự động nhận tất cả vào baseline:
  40 findings raw
  40 findings trong baseline
   0 new findings -> PASS
```

Mã vẫn có **40 finding**. Việc nâng baseline không đồng nghĩa đã sửa 10 finding mới. Nếu CI có nhiệm vụ ngăn bug mới, tự động baseline mọi thứ đã làm **mất hiệu lực mục tiêu gate**.

### Fingerprint và dịch chuyển dòng

Một finding có thể đổi số dòng khi thêm comment. Vì vậy không nên coi “dòng thay đổi” luôn là finding mới hoặc biến mất. Khi công cụ hỗ trợ, có thể dùng **rule ID + location logic + dataflow signature + fingerprint** và kiểm tra những trường hợp ambiguous.

Không có thuật toán fingerprint nào hoàn hảo cho mọi refactor; cần review khi một finding bị map nhầm.

## 11. Suppression là một thao tác kỹ thuật có phạm vi

**Suppression** yêu cầu công cụ không hiển thị hoặc không tính một số finding theo quy tắc được hỗ trợ. Ví dụ pseudo-annotation:

```java
final class LegacyExample {
    @SuppressWarnings("EXAMPLE_RULE_ID")
    static void legacyOperation() {
        // Phương thức ví dụ.
    }
}
```

**`EXAMPLE_RULE_ID` là tên minh họa.** Không phải mọi static analyzer đều hiểu `@SuppressWarnings` hoặc cùng một ID. Một số dùng file cấu hình, comment riêng, baseline hoặc giao diện triage.

### Rủi ro của suppression quá rộng

```text
Không nên:
  suppress tất cả security findings trên mọi file trong package
  chỉ vì một false positive ở một biểu thức.

Nên:
  phạm vi nhỏ nhất mà tool hỗ trợ,
  rule đúng,
  vị trí đúng,
  lý do có bằng chứng,
  issue và thời điểm xem lại.
```

Nếu suppress cả package, một finding **thật trong tương lai** có thể bị che. Bản sửa “để build xanh” như vậy tạo **false negative vận hành**: engine có thể phát hiện nội bộ nhưng gate/report bị loại bỏ.

### Suppression ≠ chứng minh false positive

Một finding bị suppress có thể là:

- FP đã được xác minh.
- Rủi ro thật được chấp nhận tạm thời.
- Finding thuộc phạm vi không áp dụng.
- Trường hợp công cụ chưa hỗ trợ đầy đủ.
- Hoặc suppression thiếu bằng chứng.

Vì vậy reason code cần đủ cụ thể; không nên dùng chung chữ “false positive” cho mọi trường hợp ẩn warning.

## 12. Phân loại ngoại lệ và lý do chấp nhận

Một **ngoại lệ chính sách** không nhất thiết là false positive:

| Loại quyết định | Bằng chứng cần có | Ý nghĩa |
|---|---|---|
| **FALSE_POSITIVE_VERIFIED** | Chứng minh đường lỗi không khả thi theo rule/scope | Cảnh báo không phản ánh vi phạm đã định |
| **NOT_APPLICABLE** | Rule hoặc mô hình threat không áp dụng cho component này | Không nên gán nhãn như một bug có thể khai thác |
| **ACCEPTED_RISK** | Vi phạm/nguy cơ còn tồn tại, chủ thể có thẩm quyền chấp nhận | Chưa sửa, có owner và thời hạn |
| **COMPENSATING_CONTROL** | Có kiểm soát giảm khả năng/tác động, đã xác minh | Cần giám sát hiệu lực của kiểm soát |
| **TOOL_LIMITATION** | Mô hình chưa hỗ trợ hoặc false positive chưa khắc phục | Theo dõi cải thiện công cụ và khả năng phát hiện |
| **FIXED** | Mã/cấu hình đã sửa và xác minh lại | Không còn lý do duy trì waiver cho finding ấy |

**Accepted risk** nghĩa là một chủ thể có quyền đã quyết định **tạm thời chấp nhận** hậu quả có thể xảy ra. Nó không làm lỗi trở nên “không tồn tại”.

**Compensating control** như firewall, giới hạn quyền DB hoặc runtime validation có thể giảm rủi ro, nhưng không tự xóa được nguồn–sink không an toàn trong source. Phải ghi rõ thuộc tính nào được kiểm soát bù và bằng chứng vận hành.

### Không gắn “FP” chỉ vì chưa tái hiện được

Một cảnh báo race hoặc SQL taint có thể khó tái hiện. Việc kiểm thử một số lần không gây lỗi **không phải chứng minh đường lỗi bất khả thi**.

Chỉ dùng nhãn FP khi có lập luận hoặc dữ liệu đủ tin cậy về **rule, ngữ nghĩa Java, đầu vào, call graph và môi trường**. Nếu chưa đủ, trạng thái phù hợp là **NEEDS_INVESTIGATION** hoặc tương đương.

## 13. Hồ sơ ngoại lệ tối thiểu: phạm vi, owner, expiry, bằng chứng

Ví dụ một bản ghi YAML do tổ chức tự định nghĩa:

```yaml
# MẪU MINH HỌA, không phải định dạng chuẩn của scanner.
exception_id: "WAIVER-EXAMPLE-042"
policy_revision: "example-policy-revision-3"
rule_id: "RESOURCE_LEAK"
status: "APPROVED_TEMPORARY"
reason_code: "ACCEPTED_RISK"

scope:
  module: ":legacy-importer"
  symbol: "com.example.legacy.Importer.readOne"
  finding_fingerprint: "EXAMPLE_FINGERPRINT"
  affected_artifact: "EXAMPLE_ARTIFACT_ID"

risk:
  description: "Example legacy resource-handling path"
  impact: "Potential resource exhaustion"
  exposure: "INTERNAL_ONLY_EXAMPLE"
  compensating_control: "EXAMPLE_RESOURCE_LIMIT"

ownership:
  owner_team: "legacy-maintainers"
  reviewer_role: "security-approver"
  approval_reference: "EXAMPLE_APPROVAL_RECORD"

dates:
  approved_on: "2026-12-14"
  expires_on: "2027-01-31"
  next_review_on: "2027-01-15"

remediation:
  tracking_issue: "EXAMPLE-ISSUE-123"
  target_release: "EXAMPLE_RELEASE"
  verification_plan: "Regression test + full scan of module"
```

Tất cả `EXAMPLE_*` là **giá trị giả lập**, không đại diện cho quyết định chấp nhận rủi ro đã được thực hiện. Ngày trong mẫu phục vụ minh họa cấu trúc vòng đời, không phải hạn chung cho mọi tổ chức.

### Vì sao những trường ấy quan trọng?

| Trường | Nếu không lưu có thể xảy ra gì? |
|---|---|
| `rule_id` và fingerprint | Waiver che nhầm finding khác |
| Module/symbol/artifact | Ngoại lệ lan sang code mới ngoài phạm vi |
| Reason code | Không phân biệt FP với rủi ro thật |
| Owner | Không ai chịu trách nhiệm sửa và tái xét |
| Người phê duyệt | Không rõ ai có quyền chấp nhận rủi ro |
| Ngày hết hạn | Ngoại lệ tồn tại vô hạn, không được rà soát |
| Issue/verification plan | Không có lộ trình khắc phục |
| Policy revision | Không biết ngoại lệ được duyệt theo bộ quy tắc nào |

**Không ghi secret, token, dữ liệu khách hàng hoặc payload nhạy cảm** vào exception registry công khai. Bằng chứng chi tiết có thể nằm trong hệ quản lý quyền truy cập riêng và được tham chiếu bằng ID.

## 14. Nguyên tắc xác định thời hạn và gia hạn ngoại lệ

Một waiver có hiệu lực **vô thời hạn** dễ trở thành cách lách chính sách. Nên có **thời hạn hoặc mốc rà soát bắt buộc** phù hợp mức rủi ro và quy định nội bộ.

Vòng đời tham khảo:

```text
 Finding xuất hiện
         |
         v
 Xác minh rule + đường lỗi
         |
    +----+-------------------+
    |                        |
    v                        v
  Sửa ngay             Đề nghị ngoại lệ
    |                        |
    v                   Đánh giá rủi ro
 Test + scan                  |
    |                   Phê duyệt phù hợp?
    v                        |
  FIXED                  +---+----+
                         |        |
                        no       yes
                         |        |
                     REJECTED  ACTIVE
                                  |
                            đến review/expiry
                                  |
                     +------------+-----------+
                     |            |           |
                   FIXED       RENEWED     EXPIRED
```

### Đến ngày hết hạn phải làm gì?

Theo chính sách tổ chức, hệ thống có thể:

- **Ngừng áp dụng waiver cho gate** và đưa finding trở lại trạng thái cần giải quyết.
- **Chặn release** đối với nhóm rủi ro được quy định.
- **Báo escalation** cho owner và reviewer.
- Yêu cầu phê duyệt mới nếu vẫn cần gia hạn.

Không nên tự động gia hạn mà không có **bằng chứng cập nhật về mức rủi ro và tác động triển khai**.

**Chú ý:** Một số hệ thống không có tính năng expiry mặc định. Khi đó cần job kiểm tra registry riêng hoặc quy trình kiểm toán; không nên khẳng định tool tự hết hiệu lực waiver nếu chưa xác minh.

## 15. Review thay đổi chính sách như review mã nguồn

Một pull request thay policy nên trả lời tối thiểu:

1. **Động cơ:** Vấn đề thật nào đang giải quyết?
2. **Diff:** Rule, severity, scope, baseline, model hoặc gate nào đổi?
3. **Tác động dự kiến:** Tăng/giảm finding ở những module nào?
4. **Bằng chứng:** Chạy thử trước–sau trên cùng snapshot có kết quả gì?
5. **An toàn phát hiện:** Positive fixture còn báo đúng? Negative fixture còn im lặng?
6. **Chi phí:** Thời gian scan, memory, timeout có thay đổi?
7. **Chủ sở hữu:** Ai review và có quyền phê duyệt?
8. **Triển khai:** Bật ngay, canary hay lộ trình nhiều giai đoạn?
9. **Rollback:** Làm thế nào khôi phục nếu kết quả ngoài dự kiến?
10. **Theo dõi sau triển khai:** Metric hoặc kiểm tra nào xác nhận policy thực sự được áp dụng?

### Một mẫu mô tả PR

```text
Policy change: Enable SQL_TAINT_FLOW for :service and :repository
Reason: Previously unscanned JDBC data flows
Old profile digest: EXAMPLE_OLD_HASH
New profile digest: EXAMPLE_NEW_HASH
Source snapshot: EXAMPLE_COMMIT

Before scan:
  Raw rule findings: 0 (rule not active in scope)
  Skipped modules:   none

After scan:
  Raw rule findings: 7
  Confirmed findings: 2
  Needs investigation: 5
  Scan complete: yes

Regression controls:
  unsafe SQL fixture -> expected PRESENT
  parameterized SQL fixture -> expected ABSENT

Owner: EXAMPLE_TEAM
Review: security + maintainers
Rollout: advisory -> enforce
Rollback: restore previous policy revision
```

**Đây là ví dụ số liệu giả lập**, không phải kết quả một lần scan đã thực hiện.

## 16. Đánh giá tác động: so cùng một đầu vào khi thay policy

Để biết khác biệt do **policy**, các yếu tố khác nên được giữ giống nhau:

\[
\Delta_{policy} =
Report(P,T,R,C_{new},S) -
Report(P,T,R,C_{old},S),
\]

trong đó `P` là snapshot mã/artifact, `T` tool/engine, `R` rule model khi có thể tách, `S` phạm vi và môi trường. Dấu trừ ở đây chỉ là **so sánh tập finding/trạng thái**, không phải phép trừ số học đơn thuần.

### Ma trận before/after

| Trường hợp | Trước | Sau | Cách đọc |
|---|---|---|---|
| Finding xuất hiện mới | Absent | Present | Rule/scope/model mở rộng hoặc báo dư; cần triage |
| Finding biến mất | Present | Absent | Rule/scope/model thu hẹp, suppression hoặc sửa FP; cần truy nguyên |
| Finding vẫn hiện, severity đổi | HIGH | LOW | Tác động gate thay, không phải code đã sửa |
| Finding vẫn hiện, baseline đổi | New | Existing | Thay cách ghi nợ, không phải thay hành vi |
| Job hoàn tất đổi trạng thái | COMPLETE | INCOMPLETE | Không thể so trực tiếp coverage |
| Số findings bằng nhau | 10 | 10 | **Chưa chứng minh** cùng tập findings |

**So cả ID/vị trí/luồng**, không chỉ số lượng. Có thể 5 TP biến mất và 5 FP mới xuất hiện, tổng vẫn giữ nguyên.

### Ba cách so sánh có mức mạnh khác nhau

- **Raw finding set:** engine đã phát hiện những gì trước filter?
- **Visible finding set:** người dùng nhìn thấy gì sau suppression/baseline?
- **Gate decision:** quy tắc tổ chức quyết định PASS/FAIL ra sao?

Ba tập thông tin có thể thay đổi độc lập; báo cáo review nên hiển thị rõ.

## 17. Triển khai chính sách theo giai đoạn

Với rule mới có nhiều warning, đưa ngay vào gate chặn toàn bộ repository có thể gây gián đoạn và thúc đẩy suppress hàng loạt. Một cách làm có kiểm soát:

| Giai đoạn | Mục tiêu | Điều kiện đi tiếp |
|---|---|---|
| **Khảo sát** | Full scan, đo volume, phân loại mẫu TP/FP và chi phí | Có evidence về precision/coverage |
| **Advisory** | Hiển thị finding, chưa chặn các ca lịch sử | Owner và kế hoạch xử lý rõ |
| **New-code gate** | Ngăn thêm vấn đề mới, kiểm soát baseline | Fingerprint, scope và incomplete handling đáng tin |
| **Mở rộng enforcement** | Giảm backlog và áp gate rộng hơn | Đủ công cụ/test/quy trình exception |
| **Duy trì** | Kiểm tra drift, waiver hết hạn, rule updates | KPI và lịch review có owner |

**Không biến advisory thành chế độ ẩn mặc định**. Nếu finding không ai xem, không có metric, không có owner, giai đoạn khảo sát không tạo ra căn cứ để cải thiện.

### Canary scan có ích khi nào?

Một thay đổi rule lớn có thể được chạy thử trên:

- module nhỏ nhưng đa dạng;
- một nhóm project đại diện;
- cả source và bytecode nếu sản phẩm hỗ trợ;
- fixture chứa FP/FN đã biết;
- dependency và JDK tương ứng.

Kết quả canary giúp phát hiện bùng nổ false positive hoặc timeout trước khi áp toàn bộ. Tuy nhiên **canary không thay full scan**, và một mẫu nhỏ không thể chứng minh coverage cho mọi module.

## 18. Kiểm thử policy như một sản phẩm kỹ thuật

Có thể chia bộ kiểm thử policy thành ba lớp:

| Lớp test | Điều cần khẳng định | Ví dụ |
|---|---|---|
| **Schema/invariant test** | Cấu hình hợp lệ, tên rule không sai, exception có expiry | Reject một waiver thiếu owner |
| **Semantic fixture test** | Rule nhận đúng TP và không báo ở TN | Nullness guard vs real null dereference |
| **End-to-end CI test** | Policy được resolve và áp dụng vào scanner/gate | Bật rule → fixture lỗi khiến quality gate FAIL |

### Một ma trận acceptance nhỏ

```text
Fixture                      Raw finding      Gate
-------------------------------------------------
SafeNullGuard.java           ABSENT           PASS
UnsafeNullUse.java           PRESENT          FAIL
ParameterizedQuery.java      ABSENT           PASS
StringConcatenatedSql.java   PRESENT          FAIL
ExpiredWaiverCase.java       PRESENT          FAIL/ESCALATE
IncompleteScanCase.java      UNKNOWN          FAIL/INCOMPLETE
```

Các kỳ vọng gate phụ thuộc **policy của suite minh họa**. Trong production, severity/owner/waiver có thể dẫn đến kết quả khác, nhưng test phải xác nhận đúng **quyết định đã được đặc tả**.

### Cảnh báo quan trọng về positive control

Nếu chỉ kiểm các fixture an toàn, một thay đổi cấu hình **tắt toàn bộ rule** có thể làm mọi test PASS. Phải có **positive control** chứa lỗi thật, chứng minh engine vẫn phát hiện và gate thực sự xử lý finding.

### Đừng coi “0 warning” là bằng chứng khi scan chưa hoàn chỉnh

Pipeline nên **FAIL hoặc gắn INCOMPLETE** khi:

- parser/build step lỗi;
- classpath hoặc bytecode thiếu;
- file/module cần quét bị skip;
- tool timeout, out-of-memory;
- rule bị disable ngoài danh sách cho phép;
- report bị lọc trước khi assertion.

Mục đích là không để một job hỏng trở thành **false PASS**.

## 19. Cấu trúc pipeline CI minh họa

```text
          Pull request policy/code
                    |
                    v
         Validate policy schema
                    |
                    v
     Check owners / expiry / approvals
                    |
                    v
       Pin source + JDK + dependencies
                    |
                    v
         Build source and bytecode
                    |
                    v
          Resolve effective config
                    |
                    v
    Run analyzer on scoped/full targets
                    |
          +---------+----------+
          |                    |
      COMPLETE             INCOMPLETE
          |                    |
          v                    v
  Check fixture oracles    FAIL / ESCALATE
          |
          v
   Apply approved exceptions
          |
          v
      Evaluate quality gate
          |
          v
     Store report + provenance
```

Với dự án Gradle, một chuỗi lệnh **minh họa**:

```bash
# Chọn đúng Gradle wrapper của dự án.
./gradlew --no-daemon clean classes

# Tên task policyCheck/staticAnalysis dưới đây là ví dụ
# do DỰ ÁN TỰ CẤU HÌNH, không phải task Gradle có sẵn.
./gradlew --no-daemon policyCheck staticAnalysis
```

**Không thực thi các lệnh trong bài học này.** Khi áp dụng thực tế phải thay bằng task/CLI mà dự án và scanner hỗ trợ.

### Trong IDE và PR có thể khác nhau hợp lý

IDE có thể dùng kiểm tra nhanh và classpath một phần; CI có thể quét toàn bộ module sau build. Chính sách nên:

- công khai **mức độ bao phủ** tương ứng;
- giữ cùng bản quy tắc trọng yếu khi có thể;
- không tuyên bố IDE “đã chứng minh an toàn” cho code chưa có đầy đủ dependency;
- lưu phiên bản profile khi triage khác biệt.

## 20. Phiên bản, provenance và khả năng tái lập

Để đối chiếu kết quả của hai lần quét, lưu một **analysis manifest**:

```yaml
# MẪU metadata, không phải kết quả scan thật.
analysis_run:
  id: "EXAMPLE_JOB_ID"
  completion: "COMPLETE"
  timestamp_utc: "2026-12-14T03:00:00Z"

source:
  commit: "EXAMPLE_FULL_GIT_SHA"
  working_tree_clean: true
  module_scope: [":api", ":service", ":repository"]

build:
  jdk: "EXAMPLE_JDK_VENDOR_VERSION"
  dependency_lock_digest: "EXAMPLE_LOCK_SHA256"
  bytecode_digest: "EXAMPLE_ARTIFACT_SHA256"

analysis:
  engine_version: "EXAMPLE_ENGINE_VERSION"
  rules_digest: "EXAMPLE_RULES_SHA256"
  effective_config_digest: "EXAMPLE_CONFIG_SHA256"
  baseline_digest: "EXAMPLE_BASELINE_SHA256"
  policy_revision: "EXAMPLE_POLICY_COMMIT"
  mode: "full"

results:
  raw_findings: 25
  suppressed_findings: 3
  approved_exceptions: 2
  new_blocking_findings: 1
  report_digest: "EXAMPLE_REPORT_SHA256"
```

**Các số và chuỗi `EXAMPLE_*` hoàn toàn giả lập.** Trường `raw_findings` không nên bị hiểu là “25 bug thật”; đó là 25 finding thô trong ví dụ.

### Những lỗi provenance thường gặp

| Ghi nhận thiếu | Hệ quả |
|---|---|
| Chỉ lưu tên branch | Ref có thể đã trỏ sang commit khác |
| Chỉ lưu Git SHA | Working tree có thể dirty, generated code khác |
| Chỉ lưu phiên bản analyzer CLI | Rule pack/server profile có thể khác |
| Chỉ lưu config file | CLI override có thể làm effective config khác |
| Chỉ lưu số finding | Không phân biệt finding nào xuất hiện/mất |
| Chỉ lưu hash JAR | Không tái tạo được JAR nếu artifact đã bị xóa |
| Không lưu trạng thái incomplete | Report rỗng có thể do scanner thất bại |

**Hash chỉ chứng minh tính toàn vẹn khi so được với artifact gốc.** Muốn tái chạy phải có nơi truy hồi artifact, cấu hình và rule profile phù hợp.

## 21. Quyền thay đổi chính sách và nguyên tắc tách nhiệm vụ

Không cần một mô hình quyền phức tạp cho mọi dự án, nhưng một số thay đổi có rủi ro đủ lớn để cần **review độc lập**.

Ví dụ phân vai:

| Vai trò | Trách nhiệm |
|---|---|
| **Người đề xuất** | Mô tả vấn đề và viết thay đổi policy |
| **Rule owner / security reviewer** | Đánh giá ảnh hưởng precision, detection, model source/sink |
| **Build/platform owner** | Xác nhận scope, runtime, classpath, CI và rollback |
| **Risk approver** | Cho phép ngoại lệ đúng phạm vi thẩm quyền |
| **Finding owner** | Sửa vấn đề, kiểm chứng và theo dõi deadline |
| **Auditor/reviewer** | Xem lịch sử quyết định, bằng chứng và waiver đã hết hạn |

### Tách quyền tự đề xuất và tự chấp nhận rủi ro

Với thay đổi nhạy cảm như **tắt security rule**, **tăng baseline lớn** hoặc **waive một lỗi nghiêm trọng**, nên yêu cầu review bởi người/nhóm có thẩm quyền độc lập, nếu chính sách tổ chức cho phép.

Không có một danh sách chức danh áp dụng cho mọi doanh nghiệp; cần mapping theo **quy định và thẩm quyền thực tế**. Điểm cần giữ là mọi quyết định có **người chịu trách nhiệm và đường audit**.

### Bảo vệ repo policy

- Dùng branch protection/review cho phần cấu hình nhạy cảm.
- Hạn chế quyền chỉnh profile server trực tiếp nếu làm bỏ qua Git review.
- Nếu thay đổi ngoài Git là bắt buộc, yêu cầu **sync back hoặc lưu snapshot/ticket**.
- Kiểm tra integrity/digest khi CI tải policy.
- Không cho một workflow không đáng tin cậy tự sửa policy rồi tự phê duyệt.

## 22. Chỉ số vận hành: đếm những gì có ý nghĩa

Thay vì chỉ xem `findings_total`, nên theo dõi cả:

| Chỉ số | Ý nghĩa | Giới hạn |
|---|---|---|
| **Raw findings theo rule** | Engine phát hiện bao nhiêu tín hiệu | Không đồng nghĩa từng finding là bug |
| **New vs existing** | Nợ mới so với baseline | Phụ thuộc fingerprint và baseline |
| **Confirmed FP rate trên mẫu triage** | Độ nhiễu trong tập được xem xét | Mẫu có thể bị thiên lệch |
| **Confirmed bug findings** | Những cảnh báo có bằng chứng lỗi thật | Không cho biết toàn bộ FN chưa phát hiện |
| **Waivers active/expired** | Tình trạng chấp nhận rủi ro | Số lượng không biểu diễn đầy đủ độ nghiêm trọng |
| **Waiver age/renewals** | Nợ kéo dài và sự phụ thuộc ngoại lệ | Cần xem theo nhóm rủi ro |
| **Scan coverage/completeness** | Đã quét đủ module, rule, bytecode chưa | PASS gate không tự bảo đảm coverage |
| **Policy drift** | Có khác biệt giữa file Git và effective profile không | Cần thu thập profile thực |
| **Regression fixture health** | Rule vẫn bắt đúng TP và bỏ đúng FP? | Chỉ chứng minh trên các fixture đã có |

Một dashboard giảm số cảnh báo có thể là dấu hiệu **cải thiện**, nhưng cũng có thể do **scope bị cắt hoặc rule bị tắt**. Luôn đặt số liệu cạnh phiên bản policy và completion status.

### Precision, recall và các giới hạn

Nếu có ground truth trên một tập kiểm thử được gán nhãn:

\[
Precision = \frac{TP}{TP+FP},
\qquad
Recall = \frac{TP}{TP+FN}.
\]

Những tỷ lệ này **chỉ áp dụng cho tập trường hợp và cách đếm đã định nghĩa**. Recall 100% trên bộ fixture không chứng minh tool phát hiện mọi lỗi Java ngoài thực tế. Tương tự, zero FP trên tập mẫu nhỏ không chứng minh rule không thể báo dư.

## 23. Tình huống tổng hợp: thay chính sách trên ứng dụng nhiều module

Giả sử một ứng dụng Java gồm:

```text
:api         -> nhận request HTTP
:service     -> xử lý hợp đồng và phân quyền
:repository  -> truy vấn JDBC
:legacy      -> mã cũ chưa được phân tích đầy đủ
```

Chính sách cũ chỉ quét `:api`, `:service`. Nhóm muốn bật `SQL_TAINT_FLOW` và mở rộng sang `:repository`, đồng thời cho phép legacy code có thời gian khắc phục.

### Bước 1 — Xác định sự thay đổi thật

```text
Old:
  modules = [:api, :service]
  SQL_TAINT_FLOW = disabled
  gate = zero new HIGH findings

New:
  modules = [:api, :service, :repository]
  SQL_TAINT_FLOW = enabled
  gate = zero new HIGH findings
```

Đây là **mở rộng detection scope** và **thêm rule**, không phải sửa nội dung module.

### Bước 2 — Chạy thử cùng snapshot

Giữ cố định:

- commit/source/bytecode của các module;
- JDK và dependency;
- analyzer/engine;
- các giới hạn thời gian và môi trường;
- thay đúng policy cần đánh giá.

So **raw findings, đường source–sink, trạng thái hoàn tất và thời gian**. Không nên chỉ so số finding hiển thị sau gate.

### Bước 3 — Phân loại kết quả

Giả sử tìm thấy:

| Finding | Nguyên nhân | Đề xuất |
|---|---|---|
| F1: request ID nối thành SQL | Đường nguy hiểm thật | Sửa thành bind tham số, test hồi quy |
| F2: `PreparedStatement` đúng nhưng bị báo | Có thể là FP do model JDBC | Xác minh và ghi fixture để sửa model |
| F3: mã legacy chưa có owner sửa ngay | Nguy cơ thực cần đánh giá | Waiver tạm nếu được phê duyệt, expiry rõ |
| F4: finding trên module bị skip | Không có dữ liệu đủ | INCOMPLETE, không ghi là an toàn |

### Bước 4 — Thay đổi được phê duyệt

PR gồm:

1. Config/rule diff.
2. Báo cáo before/after.
3. Kỳ vọng fixture `unsafeQuery` và `safeQuery`.
4. Danh sách finding có owner.
5. Waiver cụ thể cho F3, không suppress cả `:legacy`.
6. Cách rollback nếu scanner vượt ngân sách hoặc tạo quá nhiều FP.

### Bước 5 — Sau merge

CI xác minh effective profile khớp revision và scan hoàn tất. Nếu có F1 chưa sửa, gate phải áp dụng theo chính sách. F3 chỉ được loại khỏi gate **trong phạm vi và thời hạn phê duyệt**. Khi waiver hết hạn, finding cần được đánh giá lại hoặc trở về trạng thái cần xử lý.

**Bài học:** Quản trị chính sách không chỉ là đổi một biến `enabled=true`; đó là quản trị **phạm vi quan sát, chất lượng finding và quyết định chấp nhận rủi ro**.

## 24. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách phòng ngừa |
|---|---|---|
| “Tắt rule vì nó ồn” | Có thể che bug thật | Điều tra FP, thêm fixture, tinh chỉnh phạm vi/summary |
| “Severity LOW nên không còn rủi ro” | Severity là chính sách ưu tiên | Tách raw finding khỏi gate |
| “Đưa mọi finding cũ vào baseline là hết nợ” | Chỉ đổi trạng thái new/existing | Baseline có review và kế hoạch xử lý |
| “Waiver hết hạn sẽ tự được tool dỡ” | Không phải sản phẩm nào cũng hỗ trợ | Có job kiểm expiry và escalation |
| “Annotation suppress nghĩa là false positive” | Suppression không chứng minh an toàn | Ghi reason code và evidence |
| “Cùng Git commit thì scan giống nhau” | Tool, config, JDK, dependency có thể khác | Lưu manifest/effective config |
| “0 finding nghĩa là SAFE” | Có thể skip, timeout hoặc scope hẹp | Kiểm completion, coverage và positive control |
| “Chỉ review số warning thay đổi” | Cùng số lượng có thể khác tập | So rule, location, dataflow và gate |
| “Bật security rule rồi chặn toàn bộ ngay” | Có thể gây suppress hàng loạt | Canary/advisory rồi rollout có kiểm soát |
| “Ngoại lệ chỉ cần lời hứa trong chat” | Không truy vết được quyền và hạn | Registry có owner, approval, expiry |
| “Profile trên server là default nên luôn như nhau” | Server profile có thể đổi | Snapshot hoặc digest cấu hình đã áp dụng |
| “Approved waiver nghĩa là code đã được sửa” | Rủi ro có thể còn tồn tại | Tách trạng thái ACCEPTED_RISK và FIXED |

## 25. Bài tập tự kiểm tra

Với mỗi câu, hãy nêu **ảnh hưởng tới phát hiện, báo cáo hay gate**, và bằng chứng cần lưu. Nếu có nhiều cách xử lý hợp lệ, hãy chọn cách phù hợp với mô hình risk review đã mô tả.

### Bài A — Rule biến mất

Một PR đổi `SQL_TAINT_FLOW: enabled` thành `disabled`, rồi số security finding trong CI bằng 0. Có thể kết luận mã đã an toàn hơn không?

### Bài B — Cùng rule, khác default nullness

Trước đây checker coi tham số Java không annotation là UNKNOWN, sau đổi thành NON_NULL. `NameFormatter.length(null)` vẫn gây NPE. Nếu warning biến mất, loại nguy cơ nào xuất hiện?

### Bài C — Baseline tự động

CI phát 8 finding mới, job tiếp theo tự ghi 8 finding vào baseline trước khi chạy gate. Vì sao đây là một cơ chế governance yếu?

### Bài D — FP có chứng cứ

Một cảnh báo NPE ở nhánh có guard đã được chứng minh không khả thi. Nên ghi lý do gì? Có nên suppress cả package chứa phương thức không?

### Bài E — Rủi ro thật được chấp nhận

Một finding resource leak có thể xảy ra nhưng được một người có thẩm quyền chấp nhận tạm vì chưa kịp sửa. Có nên gắn nhãn FALSE_POSITIVE không?

### Bài F — Waiver không có owner

Một ngoại lệ chỉ ghi `rule_id` và `expires_on`, không có owner, finding fingerprint hay phê duyệt. Thiếu điều gì để có thể kiểm toán?

### Bài G — Expiry

Waiver hết hạn; hệ thống hiện tại vẫn tự động bỏ qua finding. Nên thay đổi quy trình gì?

### Bài H — Rule severity hạ

Một rule từ HIGH xuống LOW; raw finding vẫn tồn tại nhưng gate không chặn. Chuyện gì thay đổi? Có phải đây là sửa bug?

### Bài I — Tool không hoàn tất

Analyzer timeout, trả 0 finding và exit status được một wrapper coi là thành công. Quality gate nên xử lý ra sao?

### Bài J — “Config trong Git” đủ chưa?

Repo policy bật một rule, nhưng CI truyền override tắt rule. Những metadata nào giúp phát hiện sự khác biệt?

### Bài K — Positive control

Suite policy chỉ có fixture an toàn `safe(String s)`, sau thay đổi cả scanner bị tắt và mọi test PASS. Thiếu loại test nào?

### Bài L — Cấu hình source/sink

Khi bỏ `Statement.executeQuery` khỏi danh sách SQL sink, finding của `Repository.unsafeQuery` mất. Cần kiểm thử gì trước khi chấp nhận thay đổi?

### Bài M — Thay scope

Chính sách cũ quét `:api` và `:service`; mới chỉ quét `:api`. Số cảnh báo giảm mạnh. Vì sao không thể dùng số đó để đo chất lượng code?

### Bài N — Same count

Trước và sau đổi policy đều có 12 finding, nhưng 4 finding cũ biến mất và 4 finding mới xuất hiện. Có thể kết luận kết quả tương đương không?

### Bài O — Rà soát dependency

Cùng commit và cùng rule profile, phiên bản thư viện JDBC hoặc method summary khác nhau. Kết quả thay đổi có nhất thiết do policy không?

### Bài P — Chấp nhận rủi ro dài hạn

Một waiver đã được gia hạn nhiều lần và không còn kế hoạch sửa thực tế. Các dữ kiện nào cần rà soát trước khi quyết định tiếp?

### Bài Q — Phân loại “incomplete”

Một module bị skip vì thiếu bytecode. Tổ chức muốn tính nó là “không có finding”. Vì sao cách đếm này có thể gây hiểu sai?

### Bài R — Source-to-sink và firewall

Một luồng SQL injection trong source vẫn còn, nhưng DB account có quyền hạn chế. Có thể chuyển finding thành FIXED hoặc FP chỉ vì quyền DB thấp không?

### Đáp án có giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Không.** Detection bị tắt, không phải lỗi được sửa. Cần review tác động, giữ positive fixture và bằng chứng phê duyệt. |
| **B** | **False negative** có thể xuất hiện nếu giả định NON_NULL không đúng với caller thực; phải kiểm tra hợp đồng/entry point và regression hai chiều. |
| **C** | Baseline tự động làm finding mới thành “existing”, vô hiệu gate ngăn nợ mới. Cần review từng finding hoặc quy trình xử lý rõ. |
| **D** | `FALSE_POSITIVE_VERIFIED` nếu có chứng minh đúng rule/phạm vi. Chỉ suppress phạm vi cần thiết; không suppress cả package. |
| **E** | **Không.** Dùng `ACCEPTED_RISK`, có owner, người phê duyệt, thời hạn, biện pháp kiểm soát và kế hoạch xử lý. |
| **F** | Thiếu định danh finding/vị trí hẹp, owner, reason, bằng chứng rủi ro và hồ sơ phê duyệt. |
| **G** | Có kiểm tra hết hạn tự động hoặc quy trình review, bỏ hiệu lực waiver theo chính sách, escalate và yêu cầu phê duyệt mới nếu gia hạn. |
| **H** | Thay **policy/gate priority**, không thay mã. Raw finding vẫn cần được quản lý; review lý do hạ severity. |
| **I** | Trạng thái phải **INCOMPLETE/FAIL/ESCALATE** theo chính sách, không được diễn giải report rỗng là SAFE. |
| **J** | Lưu effective config, CLI args đã chuẩn hóa, server profile revision, rule enabled list, log và policy digest. |
| **K** | **Positive control** chứa lỗi thật expected-present, đồng thời check rule enabled và scan complete. |
| **L** | Giữ cặp `unsafeQuery` expected-present và `safeQuery` expected-absent dưới đúng source/sink model; rà soát ảnh hưởng toàn repository. |
| **M** | Detection scope thu hẹp nên bớt finding không chứng minh chất lượng tăng. Phải so cùng phạm vi và trạng thái hoàn tất. |
| **N** | **Không.** Phải so tập rule, location, flow và trạng thái filter; cùng tổng có thể khác hoàn toàn nguyên nhân. |
| **O** | **Không.** Dependency và summary là đầu vào khác; cần pin và lưu classpath/artifact, tool model và bản build. |
| **P** | Xem lại exposure thực tế, quyền, compensating controls, lịch sử gia hạn, owner, thay đổi môi trường, khả năng sửa và thẩm quyền chấp nhận. |
| **Q** | Không có finding vì **không phân tích** là thiếu dữ liệu; không tính thành TN. Lưu skipped/incomplete và khắc phục build/classpath. |
| **R** | **Không tự động.** Quyền hạn có thể giảm mức tác động nhưng không loại bỏ nguồn–sink SQL nguy hiểm trong code. Phân biệt risk mitigation với fix/FP. |

## 26. Checklist review trước khi phát hành policy mới

Một checklist thực tế:

1. **Mục tiêu rõ:** Rule/gate nào phục vụ thuộc tính an toàn hoặc tiêu chuẩn code nào?
2. **Diff được review:** Đã liệt kê enabled/disabled rules, scope, severity, baseline và suppression thay đổi chưa?
3. **Policy revision:** Đã gắn commit/digest và xác định file/schema/owner chưa?
4. **Effective config:** Đã kiểm tra CLI/server/project overrides thực tế chưa?
5. **Tác động finding:** Đã so raw và visible findings theo rule/vị trí/flow trên cùng source snapshot chưa?
6. **Positive/negative fixtures:** Ca lỗi thật vẫn được báo, ca an toàn không báo dư?
7. **Detection scope:** Có module, classpath, generated source hoặc caller bị loại ngoài ý muốn không?
8. **Completion:** Timeout, parser failure, missing bytecode, skipped module có được coi là incomplete không?
9. **Baseline:** Những finding mới có bị đánh dấu thành cũ mà không review không?
10. **Suppressions:** Có hẹp theo rule/finding, có lý do và không che bug tương lai không?
11. **Waivers:** Có reason code, owner, phê duyệt, expiry, issue và điều kiện rà soát không?
12. **Risk evaluation:** Có phân biệt FP với accepted risk và compensating control không?
13. **Approvals:** Thay đổi quan trọng có reviewer đúng thẩm quyền, tránh tự phê duyệt rủi ro không?
14. **Reproducibility:** Đã lưu JDK, analyzer/rules version, dependency, source/bytecode và policy digest?
15. **Rollout:** Có canary/advisory, rollback và metric theo dõi nếu tác động lớn không?
16. **Secrets:** Cấu hình và báo cáo đã loại credential/dữ liệu nhạy cảm khỏi nơi chia sẻ rộng chưa?
17. **Audit:** Finding, policy change, waiver và quyết định gate có liên kết được về commit/job/approval không?
18. **Re-evaluation:** Có lịch kiểm tra waiver hết hạn, baseline aging và drift của profile không?

**Ghi nhớ:** Quản lý chính sách phân tích tĩnh là quản lý **những gì được quan sát, điều gì được coi là vi phạm, ai được quyền chấp nhận rủi ro và trong bao lâu**. Phiên bản hóa cấu hình giúp tái lập kết quả; review diff giúp hiểu vì sao cảnh báo xuất hiện hoặc biến mất; test đối chứng và kiểm tra scope giúp tránh **false PASS**; còn ngoại lệ có owner, bằng chứng và thời hạn giúp giảm nguy cơ “ẩn lỗi để đạt gate”. Một chính sách tốt không chỉ tạo dashboard đẹp: nó giữ **độ tin cậy của phát hiện Java, khả năng truy vết quyết định và trách nhiệm khắc phục** qua IDE, build và CI.
