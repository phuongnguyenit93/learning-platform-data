# Phân biệt chế độ chỉ báo cáo và cổng chất lượng chặn build

Khi tích hợp phân tích tĩnh Java vào CI, một nhóm có thể nhận được cùng một báo cáo gồm 15 cảnh báo nhưng hai kết quả vận hành hoàn toàn khác nhau:

- Ở **chế độ chỉ báo cáo** (*report-only*, *informational*, *observe mode*), công cụ ghi findings, hiển thị chúng cho lập trình viên và cho phép quy trình tiếp tục theo chính sách, dù còn cảnh báo.
- Ở **chế độ cổng chất lượng** (*quality gate*, *enforcement mode*), kết quả phân tích được so với **điều kiện chấp nhận**; nếu vi phạm, bước kiểm tra hoặc trạng thái CI sẽ **không đạt**, khiến merge, release hay triển khai bị chặn **nếu** hệ thống quản lý nhánh/phát hành đã cấu hình thực thi trạng thái đó.

Sự khác nhau không đơn thuần là “có in cảnh báo hay không”. Cả hai chế độ có thể chạy **cùng analyzer, cùng rule set, cùng source/bytecode, cùng thư viện**. Khác biệt nằm ở **cách quyết định dựa trên kết quả**. Một lượt quét còn có thể thất bại vì thiếu classpath hoặc timeout; đó là vấn đề **độ hoàn tất phân tích**, không phải một finding có severity cao. Nếu bỏ qua sự phân biệt ấy, việc bật report-only có thể vô tình che giấu scan hỏng, còn gate quá nghiêm có thể khiến mọi thay đổi trong dự án cũ bị chặn bởi hàng nghìn lỗi tồn đọng chưa được phân loại.

Bài học thuộc chương **Báo cáo và CI** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Ta sẽ liên hệ kết quả từ các phép phân tích tĩnh Java — AST, bytecode, CFG, luồng dữ liệu, diễn giải trừu tượng, taint và các quy tắc bug/security — với **hành vi thực tế của build, CI, quality gate, baseline, suppressions và quy trình xác minh cảnh báo**.

> **Thông điệp cốt lõi:** Một cảnh báo là **bằng chứng cần đánh giá**; còn quyết định **có chặn quy trình hay không** là một **chính sách**. Phải thiết kế hai phần này riêng và ghi rõ điều gì được bảo đảm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác biệt giữa **phát finding**, **lưu báo cáo**, **đánh giá gate**, **trạng thái job**, **trạng thái build** và **chính sách bắt buộc của nhánh/release**.
2. Nêu chính xác khi nào nên dùng **report-only**, khi nào nên dùng **blocking gate**, và khi nào kết hợp hai chế độ theo nhóm luật.
3. Thiết kế cổng chất lượng dựa vào **phạm vi mã, độ hoàn tất scan, loại finding, trạng thái xác minh, baseline và ngoại lệ**, không chỉ dựa số cảnh báo.
4. Hiểu vì sao **exit code của scanner** không luôn đồng nghĩa “có lỗi trong code”; phải đọc hợp đồng của đúng công cụ và phiên bản.
5. Phân biệt **“không phát hiện vấn đề”** với **“không quét được”**, **“không đủ bằng chứng”**, **“finding đã được chấp nhận tạm”**.
6. Đọc ví dụ Java về NPE, SQL injection và false positive để quyết định một finding có đáng chặn PR hay không.
7. Tổ chức quá trình chuyển từ quan sát sang bắt buộc bằng **baseline, new-code policy, owner và regression tests**.
8. Nêu cách thiết kế kết quả CI, dữ liệu báo cáo và cơ chế phê duyệt ngoại lệ có thể kiểm toán.

## 2. Thuật ngữ: scanner không phải quality gate

Một pipeline có thể có những thành phần sau:

| Thành phần | Vai trò | Ví dụ đầu ra |
| --- | --- | --- |
| **Compiler/build** | Biên dịch và đóng gói ứng dụng | `.class`, JAR, lỗi biên dịch |
| **Scanner/analyzer** | Đọc source, bytecode, metadata và chạy rules | Findings, trace, lỗi phân tích, thống kê coverage |
| **Report exporter** | Biến kết quả thành định dạng đọc hoặc nhập hệ thống | JSON, XML, HTML, SARIF, dashboard |
| **Policy evaluator** | So finding và tình trạng scan với tiêu chí gate | `PASS`, `BLOCK`, `REVIEW`, `INCOMPLETE` |
| **CI job** | Thực thi các bước và trả trạng thái theo nền tảng | Success, failure, cancelled, skipped |
| **Branch/release protection** | Quy định trạng thái nào bắt buộc trước merge/deploy | Required check hoặc quy trình approval |
| **Triage workflow** | Con người xác minh và xử lý phát hiện | Confirmed, false positive, accepted risk, open |

**Scanner có thể đồng thời cung cấp quality gate**, nhưng về mặt suy luận vẫn phải phân biệt **phát hiện** và **ra quyết định**. Một công cụ có thể xuất 10 findings và trả exit code 0 vì được yêu cầu chỉ báo cáo; công cụ khác có thể trả exit code khác 0 theo ngưỡng mà người dùng cấu hình. Exit code cần được đọc theo **tài liệu và cài đặt cụ thể**, không thể coi mọi giá trị khác 0 đều là “code có lỗ hổng”.

### 2.1. Finding và failure là hai loại sự kiện

```text
Finding:
    "Đường dữ liệu từ HTTP parameter có thể tới SQL text sink."

Analysis failure:
    "Không tìm thấy classes của module payment để phân giải lời gọi."

Policy failure:
    "Finding mới thuộc nhóm security blocker chưa được xử lý."

Build failure:
    "Java source không biên dịch được."
```

Một pipeline có thể xảy ra **nhiều sự kiện cùng lúc**. Không được biến lỗi vận hành “scanner không chạy” thành thông điệp “không thấy lỗi code”, hoặc biến một warning style thành kết luận “biên dịch thất bại”.

### 2.2. Build bị chặn nghĩa là gì?

Trong giao tiếp thường ngày, “quality gate chặn build” có thể chỉ một trong ba việc:

1. **Task build/verify thất bại** vì plugin phân tích tĩnh báo vi phạm ngưỡng.
2. **CI job/check có trạng thái failed**, dù bytecode/JAR đã tạo thành công.
3. **Merge/deploy/release bị chặn** vì branch protection hoặc release policy yêu cầu check đạt.

Ba việc **không tự động kéo theo nhau**. Ví dụ, CI job thất bại nhưng repository không yêu cầu check ấy trước merge thì người dùng vẫn có thể merge. Ngược lại, artifact đã tạo ở bước compile không có nghĩa nó được phép triển khai khi quality gate đang chặn release.

## 3. Hai chế độ: report-only và blocking gate

| Tiêu chí | **Report-only** | **Blocking quality gate** |
| --- | --- | --- |
| Mục tiêu chính | Quan sát, học từ findings, tạo baseline, thử rule | Cưỡng chế tiêu chí chất lượng đã thống nhất |
| Analyzer có chạy không? | Có, khi cấu hình đúng | Có, khi cấu hình đúng |
| Báo cáo có được tạo không? | Nên có và được lưu | Nên có, kể cả khi gate không đạt |
| Cảnh báo có làm CI thất bại? | **Không theo ngưỡng finding** của chế độ quan sát | **Có**, nếu vi phạm điều kiện gate đã cấu hình |
| Scan không thể hoàn tất? | Phải báo riêng; tổ chức chọn cách xử lý lỗi vận hành | Nên không thể `PASS` khi scan bắt buộc chưa đầy đủ |
| Merge/release có bị chặn? | Không vì findings trong phạm vi quan sát, trừ chính sách khác | Chỉ bị chặn nếu status đó được hệ thống thực thi |
| Phù hợp khi | Onboard công cụ, đánh giá noise, codebase legacy, thử rule mới | Rule đã đủ tin cậy, mục tiêu rủi ro rõ, quy trình khắc phục sẵn sàng |
| Nguy cơ vận hành | Cảnh báo bị lãng quên, “xanh giả” nếu che lỗi scanner | Chặn PR vì FP, tồn đọng cũ, thiếu model hoặc policy quá rộng |
| Bằng chứng cần lưu | Targets, findings, scan health, rule/profile version | Toàn bộ phần trước **và** điều kiện gate, lý do block, waiver |

**Report-only không có nghĩa “không quan trọng”**. Nó là chế độ **chưa dùng finding để cưỡng chế gate**, vẫn có thể yêu cầu reviewer xác minh các vấn đề nghiêm trọng. Ngược lại, **blocking không chứng minh mọi finding là lỗi thật**; nó phản ánh tổ chức chọn hành động bảo thủ hoặc đã xác minh theo chính sách.

### 3.1. Report-only vẫn có thể thất bại vì lý do kỹ thuật

Ví dụ scanner không khởi chạy được vì thiếu Java runtime. Có hai cách thiết kế cần phân biệt:

- **Mềm về findings, nghiêm về sức khỏe scan:** Findings không chặn, nhưng scanner crash/mất output vẫn khiến check thất bại hoặc yêu cầu sửa pipeline.
- **Mềm cả lỗi scanner:** Job có thể báo success dù scanner chưa chạy. Cách này phù hợp chỉ trong pilot không quan trọng và phải báo rõ `scan failed`; nếu ẩn tình trạng scan, rất khó đánh giá mức bao phủ.

Với quy trình dùng kết quả để bảo vệ release, nên ưu tiên **không đánh đồng scanner error với “không finding”**.

### 3.2. Một cổng có thể chặn theo finding nhưng không chặn mọi warning

Ví dụ chính sách:

```text
REPORT:
    all Checkstyle/PMD style findings
    all possible-nullness findings awaiting review

BLOCK:
    new verified security issue with critical impact
    new definite resource leak in production

INCOMPLETE:
    required production module not scanned
    required analyzer cannot resolve its input
```

Đây là **chính sách minh họa**, không phải cấu hình sẵn của một công cụ. Một pipeline có thể áp dụng **hai chế độ đồng thời trên các nhóm luật khác nhau**.

## 4. Kiến trúc nên tách ba tầng: phân tích → đánh giá → thực thi

```mermaid
flowchart TD
    A["Java source / bytecode / dependency context"] --> B["Static analyzers + rule models"]
    B --> C["Findings + diagnostics + scope evidence"]
    C --> D["Report exporter / dashboard / artifacts"]
    C --> E["Policy evaluator"]
    F["Rule profile + baseline + waivers + gate policy"] --> E
    E --> G{"Decision"}
    G -->|"PASS"| H["CI check success"]
    G -->|"BLOCK"| I["CI check failure"]
    G -->|"INCOMPLETE"| J["Không đạt yêu cầu coverage"]
    G -->|"REVIEW"| K["Manual approval theo policy"]
    H --> L["Merge/release policy evaluates required checks"]
    I --> L
    J --> L
    K --> L
```

Sơ đồ giúp tránh nhầm: report exporter **không mặc nhiên quyết định gate**. Cùng tập findings có thể được đánh giá bởi **profile PR** và **profile release** khác nhau.

### 4.1. Dữ liệu tối thiểu của một lượt quét

```text
ScanRun:
  application revision
  tool name + version
  rule profile + rule pack version
  source / bytecode target set
  Java/JDK and resolved classpath
  library models and exclusions
  completion state: complete / partial / failed
  diagnostics: unresolved / skipped / timeout
  findings: rule, location, evidence, severity, status
```

Nếu chỉ lưu dòng `"3 issues"` mà không biết profile/version/scope, rất khó trả lời vì sao CI đổi trạng thái khi code không đổi.

### 4.2. Ba trạng thái không được gộp vào một Boolean

Một bộ đánh giá nên phân biệt:

```text
SCAN HEALTH: COMPLETE | PARTIAL | FAILED
POLICY RESULT: PASS | BLOCK | NEEDS_REVIEW | INCOMPLETE
CI RESULT: success | failure | skipped | cancelled | ...
```

`INCOMPLETE` không phải lời khẳng định “có lỗi thật”. Nó nói rằng **chưa có đủ bằng chứng để áp chính sách như đã cam kết**.

## 5. Ví dụ Java: một finding đáng chặn và một cảnh báo cần xem xét

### 5.1. Đường dữ liệu SQL injection

Giả sử phương thức được gọi từ HTTP controller, trong đó `rawName` lấy từ request parameter:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class CustomerRepository {
    static void find(Connection connection, String rawName)
            throws SQLException {
        String sql =
                "SELECT id FROM customer WHERE name = '" + rawName + "'";

        try (Statement stmt = connection.createStatement();
             ResultSet rows = stmt.executeQuery(sql)) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Nếu `rawName` do client kiểm soát, giá trị có thể ảnh hưởng **cú pháp của chuỗi SQL**, không chỉ một tham số dữ liệu. Đây là **ứng viên SQL injection** có tác động tiềm năng lớn, đặc biệt nếu endpoint public và database có dữ liệu nhạy cảm.

```text
HTTP request [source]
    -> rawName
    -> String concatenation
    -> sql
    -> Statement.executeQuery(sql) [sink]
```

Một rule taint có thể phát hiện luồng trên. **Report-only** có thể lưu trace này để đánh giá, nhưng với rủi ro cao và bằng chứng tốt, nhóm có lý do xây **gate chặn finding mới, có căn cứ** thuộc loại này.

Không được chặn chỉ vì từ khóa `executeQuery` xuất hiện; scanner phải nhận diện được **luồng nguồn không tin cậy và cách SQL được xây**, hoặc có bước xác minh phù hợp.

### 5.2. Sửa bằng API phù hợp

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeCustomerRepository {
    static void find(Connection connection, String rawName)
            throws SQLException {
        String sql = "SELECT id FROM customer WHERE name = ?";

        try (PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, rawName);
            try (ResultSet rows = stmt.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong("id"));
                }
            }
        }
    }
}
```

Ở đây `rawName` vẫn đến từ nguồn ngoài, nhưng nó được **bind** vào vị trí giá trị trong SQL cố định. Đường “đầu vào thay đổi cú pháp SQL qua phép nối chuỗi” không còn tồn tại theo ví dụ. Điều này không tự bảo đảm phân quyền hoặc tính đúng nghiệp vụ. Một scanner báo injection chỉ vì `rawName` đi vào `setString` cần kiểm tra lại **sink model** và bằng chứng.

### 5.3. NPE thật nhưng severity và priority còn phụ thuộc ngữ cảnh

```java
static int labelLength(String label, boolean reset) {
    if (label == null) {
        return 0;
    }
    if (reset) {
        label = null;
    }
    return label.length();
}
```

Với `label="abc"`, `reset=true`, câu lệnh `length()` gây `NullPointerException`. Nếu method nằm trên luồng xử lý thanh toán quan trọng, việc chặn lỗi mới có thể hợp lý. Nếu đây chỉ là mã mẫu thử không được dùng ở production, mức ưu tiên vận hành khác.

**Severity** (tác động), **confidence** (bằng chứng), **priority** (thứ tự công việc) và **quy tắc gate** không phải cùng một trường.

### 5.4. Một false positive không nên khóa cả đội

```java
static int safeByCondition(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    if (enabled) {
        return value.length();
    }
    return 0;
}
```

Trên đường đi tới `value.length()`, điều kiện `enabled` chắc chắn true và lệnh `if` trước đã gán chuỗi `"ok"` khác null. Một analyzer gộp trạng thái hai nhánh quá sớm có thể báo `MAYBE_NULL` và tạo **false positive**.

Với trường hợp đã được chứng minh này, giải pháp tốt là sửa rule/model hoặc suppress **hẹp**, có lý do và bằng chứng. Không nên tắt cả nhóm kiểm tra NPE hoặc mặc định mọi cảnh báo NPE đều không đáng tin.

## 6. Từ finding tới quyết định gate: cần những dữ liệu nào?

Giả sử báo cáo có những finding:

| ID minh họa | Đặc điểm | Evidence hiện có | Phương án chính sách |
| --- | --- | --- | --- |
| `SEC-SQL-01` | Request được nối thành SQL text | Taint source–sink rõ; endpoint public | Chặn finding mới đã xác minh; điều tra nhanh nếu chưa đủ |
| `COR-NPE-02` | Null receiver sau phép gán null | Có input cụ thể gây NPE | Có thể chặn lỗi mới ở production |
| `COR-NPE-03` | NPE do hợp nhánh mất tương quan | Đã chứng minh đường null bất khả thi | FP; sửa model/suppress hẹp |
| `STYLE-NAME-04` | Tên biến không theo quy ước | AST pattern rõ | Report-only hoặc style gate nhẹ theo nhóm |
| `LIB-UNKNOWN-05` | Lời gọi external chưa có body | Không biết effect/nullability | Không tự kết luận FP; thêm model hoặc yêu cầu review |
| `SCAN-ERROR-06` | Thiếu bytecode module payment | Đây là diagnostic, không phải code finding | Scan incomplete; gate phải xét độ hoàn tất |

Các mã trên **hoàn toàn giả định** để minh họa cấu trúc chính sách, không phải rule ID chính thức của SpotBugs, SonarQube, CodeQL hay bất kỳ công cụ nào.

### 6.1. Không quyết định chỉ bằng số lượng

Hai lượt quét:

```text
Run A:
  50 style findings, 0 security paths, scan complete.

Run B:
  0 style findings, 1 confirmed SQL injection, scan complete.
```

Nếu gate dựa vào “tổng findings không vượt 10”, Run A bị chặn còn Run B có thể qua nếu threshold quá rộng. Đó là chính sách khó giải thích về rủi ro.

Thay vào đó có thể dùng các **nhóm thuộc tính** và các điều kiện rõ về loại lỗi, mức tác động, tình trạng xác minh, new-code scope, và health của scan.

### 6.2. Không so sánh trực tiếp severity giữa mọi công cụ

SpotBugs có những quy ước priority/rank riêng; PMD, Checkstyle, CodeQL, SonarQube, Semgrep hoặc SARIF dùng các trường và thang không hoàn toàn giống nhau. `High` hay `rank 3` ở sản phẩm này không tự bằng `Critical` hoặc `priority 1` ở sản phẩm khác.

Nếu tổng hợp nhiều tool, hãy giữ:

```text
original tool
original rule ID
original severity/priority/rank/confidence (nếu có)
tool and rule versions
normalized organization decision + mapping version
```

**Thiếu confidence không đồng nghĩa confidence thấp.** Confidence cao cũng không thay severity hoặc chứng minh tính khả thi runtime của mọi đường lỗi.

## 7. Một quality gate được mô tả chính xác như thế nào?

Chính sách có thể được đặc tả bằng những điều kiện phân biệt:

1. **Điều kiện hoàn tất:** Những analyzer bắt buộc đã chạy xong, không skip module trọng yếu, classpath/model cần thiết có mặt.
2. **Điều kiện findings:** Không có finding mới thuộc nhóm blocker chưa giải quyết/không có waiver hợp lệ.
3. **Điều kiện review:** Các finding có tác động cao nhưng evidence chưa đủ phải được chuyển đến người chịu trách nhiệm.
4. **Điều kiện ngoại lệ:** Những waiver còn hiệu lực, đúng scope, đúng finding/rule và có approver theo chính sách.
5. **Điều kiện thời điểm:** Chạy trên đúng commit/branch/artifact dự định được merge/deploy.

### 7.1. Một mô hình logic minh họa

Ký hiệu:

- `H`: scan bắt buộc **hoàn tất với đủ scope**;
- `B`: tồn tại ít nhất một finding **blocker** chưa được xử lý/miễn trừ hợp lệ;
- `R`: còn finding bắt buộc **review** theo chính sách;
- `W`: mọi waiver áp dụng đều hợp lệ.

Với một chính sách yêu cầu review xong:

\[
\operatorname{PASS}=H\land\neg B\land\neg R\land W.
\]

Đây là **công thức chính sách minh họa**, không phải bảo đảm các hệ thống CI tự hiểu bốn biến này. Nếu `H` không đạt, trạng thái đúng là **INCOMPLETE** hoặc **BLOCK theo policy**, không phải `PASS` chỉ vì `B=0`.

### 7.2. Một bảng quyết định ba trạng thái

| Scan health | Findings theo gate | Kết luận policy |
| --- | --- | --- |
| Complete | Không có finding chặn, review/waiver hợp lệ | **PASS** |
| Complete | Có finding chặn chưa xử lý | **BLOCK** |
| Complete | Còn finding bắt buộc xem xét | **NEEDS_REVIEW** |
| Partial | Dù không có finding | **INCOMPLETE**, cần bổ sung phân tích |
| Failed | Không có báo cáo hợp lệ | **INCOMPLETE/FAILED**, không được xem là clean |

Chế độ report-only có thể **không dùng findings để tạo `BLOCK`**, nhưng vẫn phải ghi lại scan health. Một đội có thể chọn scan error không chặn PR trong giai đoạn pilot; khi đó cần gọi đúng tên là **cho phép chạy tiếp với thiếu bằng chứng**, không báo rằng công cụ đã chứng minh không có lỗi.

### 7.3. Java minh họa việc tách policy khỏi scanner

Ví dụ dưới đây là mã **mô hình quyết định**, không phải adapter của một analyzer cụ thể:

```java
import java.util.List;

final class GatePolicy {
    enum ScanHealth { COMPLETE, PARTIAL, FAILED }
    enum Decision { PASS, BLOCK, NEEDS_REVIEW, INCOMPLETE }
    enum Impact { LOW, MEDIUM, HIGH, CRITICAL }

    record Finding(
            String ruleId,
            Impact impact,
            boolean newFinding,
            boolean confirmed,
            boolean waiverValid,
            boolean reviewRequired) {}

    static Decision decide(
            ScanHealth health, List<Finding> findings) {
        if (health != ScanHealth.COMPLETE) {
            return Decision.INCOMPLETE;
        }

        boolean blocker = findings.stream().anyMatch(f ->
                f.newFinding()
                && f.confirmed()
                && f.impact() == Impact.CRITICAL
                && !f.waiverValid());

        if (blocker) {
            return Decision.BLOCK;
        }

        boolean pendingReview = findings.stream().anyMatch(f ->
                f.reviewRequired() && !f.waiverValid());

        return pendingReview
                ? Decision.NEEDS_REVIEW
                : Decision.PASS;
    }
}
```

Ví dụ giả định Java 17+ (sử dụng `record`). Nó cho thấy **cùng một tập finding** có thể được đánh giá độc lập bởi chính sách. Trong sản phẩm thật còn cần kiểm tra **đúng targets, profile, fingerprint, mức độ ưu tiên, waiver approval, sự hiện diện của đủ analyzer và race với commit đang merge**.

**Không nên dùng đoạn code này nguyên trạng làm chính sách bảo mật**: nó chỉ chặn finding `CRITICAL` *đã confirmed* và mới; một cảnh báo bảo mật chưa xác minh cũng có thể cần review khẩn hoặc block theo threat model. Quy trình thật phải công bố rủi ro nào không được phép qua dù chưa có xác nhận đầy đủ.

## 8. Thiết kế report-only để có giá trị, không phải để bị quên

Một chế độ chỉ báo cáo hữu ích cần hơn một file HTML được tạo ra rồi bị bỏ qua.

### 8.1. Những điều tối thiểu cần lưu

- **Danh tính lượt quét:** commit, module, JDK, tool/rule/model versions.
- **Phạm vi đầu vào:** source roots, class files, generated code, dependencies, exclusions.
- **Tình trạng chạy:** complete/partial/failed; timeouts, unresolved classes, skipped methods.
- **Findings:** rule ID, category, location, path trace, severity/confidence theo công cụ.
- **Xu hướng:** finding mới, đã hết, vẫn tồn tại, đã xác minh và đã suppress.
- **Trách nhiệm:** ai xem báo cáo, thời gian review, cách gửi phản hồi FP/FN.

Nếu thiếu các dữ liệu này, khó đánh giá có nên chuyển từ report-only sang gate hay không.

### 8.2. Thử nghiệm từng nhóm luật

Giả sử nhóm muốn bật một rule taint mới cho thư viện HTTP nội bộ. Trước khi chặn PR:

1. Bật report-only trên tập source/bytecode đại diện.
2. Kiểm tra source/sink model có nhận đúng các API nội bộ không.
3. Thu mẫu finding và xác minh TP/FP với trace.
4. Tạo test cho trường hợp **SQL nối chuỗi** và **PreparedStatement bind**.
5. Ghi chi phí CPU/RAM và tỷ lệ timeout.
6. Rà các đường nguy hiểm bị bỏ sót (FN), nếu có ground truth.
7. Chọn scope và ngưỡng gate có thể giải thích.

Không nên chuyển sang blocking chỉ vì trong một tuần công cụ “chưa có nhiều cảnh báo”; có thể model chưa phát hiện đường cần thiết.

### 8.3. Report-only và văn hóa review

Một finding bảo mật tác động cao dù ở report-only vẫn nên có người chịu trách nhiệm, thời hạn điều tra hoặc đường escalations phù hợp. **“Không chặn máy” không có nghĩa “không hành động”**.

## 9. Baseline và new-code policy khi codebase cũ đã có nợ

Một dự án legacy có thể có hàng nghìn warnings. Nếu bật gate `0 findings` ngay, hầu hết PR bị chặn bởi lỗi **không do PR tạo ra**.

### 9.1. Baseline là gì?

**Baseline** ghi nhận tập finding của một thời điểm để so sánh **mới/cũ**, thường kèm:

```text
baseline revision
tool and rule pack versions
source/bytecode scope
stable rule IDs
finding fingerprints or matching strategy
known exclusions/suppressions
```

Baseline **không phải** chứng nhận mọi lỗi cũ đều được chấp nhận, cũng không phải một phép chặn hay bảo vệ tự thân. Nó chỉ là **mốc đối chiếu**.

### 9.2. Ví dụ

```text
Baseline at commit A:
    120 nullability warnings
    30 style findings
    3 high-impact security findings

PR at commit B:
    118 old nullability warnings
    31 style findings (1 new)
    3 old security findings
    1 new confirmed SQL injection
```

Một new-code security gate có thể chặn PR vì **finding SQL injection mới**, trong khi style finding mới chỉ tạo warning. Tuy nhiên, ba security findings cũ **không tự an toàn**; nếu rủi ro đủ lớn, chúng vẫn cần remediation hoặc waiver chính thức ngoài cơ chế new-code gate.

### 9.3. Matching findings khó hơn so số dòng

Địa chỉ `File.java:42` có thể đổi thành `File.java:50` khi thêm vài dòng. Nếu baseline so hoàn toàn theo line number, một finding cũ có thể bị báo như mới.

Fingerprint có thể dựa vào **tool/rule ID, phương thức, vị trí cấu trúc, trace và ngữ cảnh** theo khả năng công cụ. Khi đổi phiên bản analyzer hoặc rule pack, phải xem liệu fingerprint/ID thay đổi có làm kết quả “mới/cũ” bị lệch.

### 9.4. Đường dữ liệu cũ bị thay đổi bởi code mới

Một thay đổi trong callee chung có thể tạo đường lỗi đến caller nằm ở phần code không được chỉnh. Vì thế “chỉ quét những dòng diff” không phải lúc nào cũng đủ cho taint hoặc dataflow liên phương thức. New-code policy có thể tập trung **việc phân loại finding mới**, nhưng quá trình **phân tích** vẫn cần ngữ cảnh code cũ.

### 9.5. Kế hoạch áp gate dần

| Giai đoạn | Chính sách | Kết quả mong muốn |
| --- | --- | --- |
| 1. Inventory | Chạy report-only, lưu version/scope | Biết nhóm lỗi, độ nhiễu và coverage |
| 2. Pilot | Chặn thử một số TP trong nhánh thử nghiệm | Chứng minh điều kiện gate hoạt động |
| 3. New-code gate | Chặn lỗi mới thuộc nhóm ưu tiên | Không gia tăng rủi ro mới |
| 4. Legacy reduction | Có owner cho lỗi cũ, giải quyết theo mốc | Nợ giảm chứ không chỉ được ẩn |
| 5. Release enforcement | Kiểm tra quét đầy đủ, waiver và high-impact issues | Quyết định phát hành có bằng chứng |

Không có số ngày cố định phù hợp cho mọi dự án; cadence nên gắn với rủi ro, nguồn lực và quy trình release.

## 10. Lỗi thực thi scanner phải được báo riêng với lỗi policy

### 10.1. Trường hợp scanner không khởi chạy

```text
scanner launch failed:
    java executable not found
    or unsupported bytecode version
    or missing configuration
```

**Không có findings ở đây không phải bằng chứng an toàn.** Với một scanner bắt buộc, gate nên trả `INCOMPLETE/FAILED` thay vì success.

### 10.2. Trường hợp scanner chỉ quét một phần

```text
Expected targets:
    api-service
    billing-service
    payment-service

Actual targets:
    api-service
    billing-service

payment-service skipped: class resolution error
```

Nếu payment service là module bắt buộc, kết quả quét là **thiếu phạm vi** ngay cả khi hai module kia có `0 critical findings`.

### 10.3. Trường hợp analysis budget vượt giới hạn

Một taint analyzer có thể dừng path exploration do timeout hoặc cắt độ sâu, dẫn tới trạng thái `UNKNOWN` hoặc coverage không hoàn chỉnh theo chính sách. Cần biết công cụ đang sử dụng **xấp xỉ bảo thủ** để vẫn báo khả năng nguy hiểm hay đang **bỏ qua** những đường chưa xử lý.

Không tự gộp “solver không tìm được đường lỗi” với “solver chứng minh mọi đường an toàn”. `SAT`, `UNSAT` và `UNKNOWN` có nghĩa khác nhau trong mô hình được kiểm tra.

### 10.4. Một bảng xử lý tình huống

| Sự kiện | Có findings? | Cách xử lý đúng |
| --- | --- | --- |
| Scan complete, không có vấn đề theo policy | Có thể 0 | `PASS` trong phạm vi quy định |
| Scan complete, tìm thấy finding blocker | Có | `BLOCK` theo gate |
| Scan complete, chỉ có advisory findings | Có | Report-only hoặc review theo profile |
| Scanner crash trước khi tạo report | Không chắc | `FAILED/INCOMPLETE`, không coi clean |
| Scanner timeout ở module bắt buộc | Có thể có một phần | `PARTIAL`; áp policy coverage |
| Rule/scope bị disable | Có thể ít findings | Chỉ kết luận trong phạm vi đã bật |
| Report upload thất bại | Scan có thể đã hoàn tất | Tách lỗi xuất báo cáo khỏi kết quả scan; policy có thể yêu cầu lưu artifact |

## 11. Exit code trong shell và CI: đừng dùng “làm xanh” mù quáng

Một shell command có thể trả exit code khác 0 vì:

- Có finding vượt threshold được tool cấu hình;
- Analyzer không khởi chạy hoặc hỏng;
- Input/classpath không hợp lệ;
- Không thể tạo report;
- Lỗi mạng hoặc dịch vụ ngoài ở công cụ tích hợp;
- Một yêu cầu khác được chính công cụ định nghĩa.

**Không có bảng exit code chung cho mọi SAST tool.** Trước khi dùng code để quyết định CI, phải kiểm tra hợp đồng của **đúng công cụ và phiên bản**.

### 11.1. Mẫu nguy hiểm: xóa sạch mọi lỗi bằng `|| true`

```bash
# PSEUDOCODE — command tên scan-tool chỉ mang tính minh họa.
scan-tool --output findings.json || true
```

Lệnh này khiến shell thường xem toàn bộ bước là thành công ngay cả khi `scan-tool` báo **lỗi chạy**, trừ khi còn cơ chế khác kiểm tra. Nếu không có bước ghi nhận exit code/diagnostics, pipeline có thể báo xanh trong khi không tạo findings.

### 11.2. Mẫu tốt hơn: lưu kết quả thực thi và phân loại

```bash
# PSEUDOCODE — phải thay theo CLI và exit-code contract thật.
scan_status=0
scan-tool --output findings.json || scan_status=$?

echo "scan_exit_code=$scan_status"

# Chỉ ví dụ về logic: đừng giả định exit 1 là threshold
# và exit 2 là tool failure nếu tool chưa công bố như vậy.
if [ "$scan_status" -ne 0 ]; then
  echo "Inspect scanner status and report validity."
fi
```

Đoạn này **không tự phân biệt** threshold exceeded và engine failure. Nó chỉ cho thấy cần **giữ exit code** để xử lý sau, thay vì che mất.

### 11.3. Hai loại chế độ trong CI

```text
Report-only:
    run scanner
    verify scan health / report creation
    publish findings
    do not reject commit solely because finding threshold exceeded

Blocking gate:
    run scanner
    verify scan health and required scope
    publish findings even when policy fails
    evaluate threshold/baseline/waivers
    fail required check if policy says BLOCK or required scan incomplete
```

Việc publish báo cáo nên xảy ra kể cả khi gate chặn, bởi developer cần **bằng chứng để sửa**. Nhưng hệ thống cũng phải tránh dùng report cũ hoặc report thiếu như dữ liệu mới hợp lệ.

## 12. Minh họa CI theo YAML: report và gate là hai việc

Đoạn sau là **một sơ đồ cấu hình trung lập nhà cung cấp**, không phải YAML được bảo đảm chạy trực tiếp trên GitHub Actions, GitLab CI, Jenkins hoặc công cụ cụ thể:

```yaml
pipeline:
  scan:
    inputs:
      - "compiled application classes"
      - "resolved classpath"
    output:
      findings: "analysis/findings.json"
      diagnostics: "analysis/scan-status.json"

  publish:
    runEvenWhenGateFails: true
    artifacts:
      - "analysis/findings.json"
      - "analysis/scan-status.json"

  reportOnlyPolicy:
    enabled: true
    findingsDoNotBlock: true
    missingReport: "signal operational failure"

  releaseGate:
    enabled: true
    requireCompleteScan: true
    requireTargets:
      - "payment-service"
      - "api-service"
    failOn:
      - "new confirmed critical security findings"
      - "expired waiver covering a required issue"
```

Điểm học tập không nằm ở tên key, mà ở **tách stage scan, stage publish và stage quyết định**. Một pipeline thực cần adapter chuyển kết quả scanner sang các trường có ý nghĩa, rồi kết nối gate với required checks/branch protection.

### 12.1. Cẩn trọng với `continue-on-error` và các cơ chế tương tự

Nhiều hệ thống CI cho phép một step/job **không làm pipeline thất bại** dù nó trả trạng thái lỗi. Tính năng đó hữu ích cho pilot report-only, nhưng nếu áp ở cả **scanner**, **policy evaluator** và **report upload** mà không lưu trạng thái thực, hệ thống có thể che lỗi vận hành.

Nên giữ hai dữ liệu:

```text
raw scanner outcome: success / failure / partial
gate decision:       pass / block / incomplete / review
```

Trường hợp không có kết quả scan hợp lệ, không được gán `gate=pass` chỉ vì công cụ cho phép job chạy tiếp.

### 12.2. Kết nối gate với branch protection

Để thật sự **ngăn merge**, thường cần cấu hình một required check/status trong hệ thống lưu trữ mã. Nếu job `quality-gate` thất bại nhưng không được đánh dấu bắt buộc, PR vẫn có thể merge theo cấu hình hiện tại.

Một thiết kế thực tế nên xác minh bằng PR thử nghiệm:

1. Đưa vào một finding blocker đã biết.
2. Chạy scan và cho policy evaluator trả `BLOCK`.
3. Kiểm tra trạng thái check và khả năng merge.
4. Bỏ finding hoặc áp waiver hợp lệ.
5. Xác minh lại expected transition sang `PASS`.

Kiểm tra cả nhánh **scanner bị lỗi/không có report** để tránh fail-open.

## 13. Maven và Gradle: `verify` và `check` không tự là quality gate

### 13.1. Maven

```text
mvn test
mvn verify
```

Các lệnh trên gọi các phase Maven và plugin được bind tương ứng. **Không tự kích hoạt mọi analyzer**. Một plugin có thể chạy ở phase `verify` và fail build nếu vượt threshold, trong khi một plugin khác có thể chỉ xuất XML report. Đừng suy từ `BUILD SUCCESS` rằng rule bảo mật đã chạy.

Trước khi tin kết quả, hãy kiểm tra:

- Plugin được cấu hình và có execution gắn đúng lifecycle không?
- Analyzer nhận đúng source/compiled classes/module và dependency classpath không?
- Chế độ report-only/threshold có được cấu hình theo sản phẩm không?
- Report có được tạo và import vào CI không?
- Lỗi plugin bị ignore hay chuyển thành failure theo ý định?

### 13.2. Gradle

```text
./gradlew check
```

Task `check` thuộc cơ chế verification của Gradle khi được plugin cấu hình, nhưng nó chỉ thực thi **task graph thực tế**. Một dự án có thể thêm Checkstyle, PMD, SpotBugs plugin, Error Prone hoặc security scanner ở task riêng; nếu không gắn hoặc không gọi task tương ứng, `check` có thể thành công mà chưa chạy scan mong đợi.

### 13.3. Tách `compile`, `scan`, `gate`

```text
compileJava        -> tạo bytecode production
generateSources    -> tạo source phụ trợ nếu dự án cần
scanJava           -> phân tích target theo plugin/tool được cấu hình
evaluateQuality    -> đọc kết quả hợp lệ, áp policy
verify             -> phụ thuộc task cần thiết tùy build system
```

Tên `scanJava` và `evaluateQuality` ở đây là **tên khái niệm**, không khẳng định hai task này được tạo sẵn bởi Maven/Gradle. Khi triển khai thật, phải dùng API/tên task chính xác của plugin đã chọn.

### 13.4. Bytecode không tồn tại tại thời điểm scan

SpotBugs hoặc các analyzer bytecode khác cần những `.class`/JAR targets phù hợp. Nếu job được gọi trước bước biên dịch và không tìm được classes, kết quả “0 issues” **không có giá trị** để đánh giá runtime bugs trên target đó.

Tương tự, source analyzer chạy trước annotation processor có thể không biết generated implementation. Có thể không phát findings style bên trong generated code nhưng vẫn cần giữ **ngữ nghĩa luồng dữ liệu qua generated mapper**.

## 14. Điều gì xảy ra khi quality gate có false positive?

Một quality gate mạnh mà không có quy trình xác minh có thể chặn những thay đổi an toàn. Nhưng tắt rule ngay khi gặp một cảnh báo dư cũng tạo nguy cơ bỏ sót lỗi thật.

### 14.1. Quy trình xử lý finding đang chặn

```mermaid
flowchart TD
    A["Gate báo BLOCK"] --> B["Xác định rule, tool/version, location, path"]
    B --> C{"Scan hoàn tất và inputs đúng?"}
    C -->|"Không"| D["Sửa scanner/build/classpath; chạy lại"]
    C -->|"Có"| E["Xác minh đường lỗi & môi trường runtime"]
    E --> F{"Kết luận?"}
    F -->|"Lỗi thật"| G["Sửa code + regression test"]
    F -->|"False positive có chứng cứ"| H["Sửa rule/model hoặc suppress hẹp"]
    F -->|"Chưa đủ bằng chứng"| I["Review, tăng model hoặc điều tra"]
    F -->|"Rủi ro được chấp nhận tạm"| J["Waiver có owner, approval, expiry"]
    G --> K["Re-run scan + gate"]
    H --> K
    I --> K
    J --> K
    D --> K
```

### 14.2. Đừng gọi “false positive” chỉ vì không tái hiện được ngay

Một NPE có thể phụ thuộc race, dữ liệu hiếm hoặc exception path. Một luồng SQL injection có thể phụ thuộc taint source chỉ xuất hiện ở endpoint công khai. Không tìm được input sau vài test chưa chứng minh đường lỗi bất khả thi.

Nếu **model thư viện thiếu**, có thể phải sửa classpath hoặc summary. Nếu **sai sanitizer** (ví dụ coi `strip()` an toàn cho SQL), tool có thể bỏ sót lỗ hổng chứ không chỉ báo dư.

### 14.3. Ngoại lệ phải có ngữ nghĩa riêng

| Trạng thái | Điều đã biết | Hành động |
| --- | --- | --- |
| **Confirmed FP** | Đường lỗi được báo không thể xảy ra theo bằng chứng | Chỉnh model hoặc suppress hẹp, ghi lý do |
| **Confirmed issue** | Có lỗi thật/đường nguy hiểm | Fix, giảm thiểu hoặc policy waiver |
| **Accepted risk** | Rủi ro vẫn tồn tại, được chủ sở hữu phê duyệt tạm | Waiver có scope, owner, expiry, compensating controls |
| **Unverified** | Chưa đủ dữ liệu để kết luận | Review/điều tra, không tự tính như FP |
| **Excluded by policy** | Rule hoặc vùng mã không được áp dụng | Ghi phạm vi và lý do, xem lại khi thay hệ thống |

**Suppression cho FP** khác **risk waiver**. Một finding được ẩn không tự làm ứng dụng an toàn hơn. Nếu waiver bao gồm lỗi bảo mật nghiêm trọng, quy trình phê duyệt phải phù hợp mức rủi ro.

## 15. Phạm vi báo cáo: application, tests, generated code và thư viện

Một gate dựa trên findings có thể bị hiểu sai nếu không biết các nhóm mã nào được quét.

| Nhóm mã | Vai trò thường gặp | Hướng gate cần xem xét |
| --- | --- | --- |
| **Production application code** | Chạy nghiệp vụ thực tế | Correctness/security critical findings có thể chặn |
| **Test code** | Chạy kiểm thử, có fixture xấu cố ý | Dùng test-specific rules và ngưỡng phù hợp |
| **Generated production code** | Có thể chạy trong artifact production | Có thể bỏ style noise nhưng giữ dataflow/correctness context |
| **External libraries/JDK** | Thư viện, APIs, call graph và effects | Dùng bytecode/summaries; không mặc định toàn bộ là direct target |
| **Dependency manifests/SBOM** | Chỉ ra thành phần/versions | Phối hợp SCA để quản lý known advisories |

### 15.1. Exclude toàn bộ generated code có thể che rủi ro

Ví dụ luồng:

```text
HttpServletRequest.getParameter
    -> Application Controller
    -> Generated Mapper (copy field)
    -> Repository
    -> SQL sink
```

Nếu một analyzer chỉ giữ đường tới mapper rồi ngừng vì bỏ qua implementation, nó có thể **mất nguồn taint**. Một quality gate `0 security findings` trong trường hợp này không đủ bằng chứng.

### 15.2. Thư viện có trên classpath không tự là target

Một analyzer có thể dùng JAR để phân giải kiểu nhưng chỉ phát findings trong code ứng dụng. Muốn gate bao phủ một nguy cơ thư viện, phải biết tool có phân tích body/summary hoặc cần SCA bổ trợ. Không nên dùng `PASS` từ source-only linter để tuyên bố dependency không có lỗ hổng.

### 15.3. Tests có thể là nguồn cảnh báo giả theo policy chưa phân loại

```java
// Minh họa test xác nhận parser từ chối input xấu.
@Test
void invalidInputShouldThrow() {
    assertThrows(IllegalArgumentException.class,
            () -> parsePositive("-1"));
}
```

Đoạn ví dụ giả định có import JUnit tương ứng và phương thức `parsePositive`. Một rule thô “không bao giờ truyền số âm” không phù hợp nếu test cố tình kiểm tra đường lỗi. Nhưng test vẫn có thể có resource leak hoặc lộ secret thật, nên không tắt toàn bộ phân tích cho tests.

## 16. Thiết kế chất lượng evidence khi dùng nhiều analyzer

Nhiều nhóm dùng Checkstyle, PMD, SpotBugs, SonarQube, CodeQL, Semgrep hoặc công cụ tương đương cùng lúc. Mỗi công cụ có target/rule semantics khác nhau.

### 16.1. Giữ metadata nguồn

```json
{
  "tool": "example-static-analyzer",
  "toolVersion": "x.y",
  "ruleId": "EXAMPLE-SQL-TAINT",
  "originalSeverity": "high",
  "originalConfidence": null,
  "location": "src/main/java/.../CustomerRepository.java",
  "analysisScope": "production-classes",
  "review": "unverified",
  "policyAction": "needs-review",
  "mappingVersion": "org-java-policy-v1"
}
```

Đây là **JSON ví dụ của một hệ thống nội bộ**, không phải schema chính thức của bất kỳ công cụ nào. Dữ liệu gốc phải được lưu để có thể giải thích tại sao cùng finding được phân loại khác sau khi cập nhật policy.

### 16.2. SARIF: chuẩn hóa định dạng không chuẩn hóa mọi ý nghĩa

SARIF có thể truyền kết quả từ nhiều công cụ, nhưng `level`, `rank` và các properties bổ sung không tự biến mọi severity/priority thành một thang chung. Khi nhập vào dashboard, cần bảo toàn **rule ID, version, path và properties của producer** theo khả năng định dạng.

Một report SARIF hợp lệ còn cần được gắn với **đúng commit và target scope** để không hiển thị cảnh báo cũ như kết quả mới.

### 16.3. Cảnh báo trùng giữa công cụ

Nếu hai scanner cùng báo NPE tại `value.length()`, dashboard có thể hiển thị hai finding. Không tự coi đây là **hai lỗi độc lập** hoặc tự loại một bản không review. Cần đối chiếu:

```text
same root cause?
same execution path?
same type of risk?
same code revision and runtime scope?
different evidence or model assumptions?
```

Khi deduplicate, giữ **liên kết tới tất cả báo cáo gốc**, để một nguồn xác minh mạnh không làm mất evidence từ nguồn khác.

## 17. Bốn kiểu rollout và đánh đổi

### 17.1. Mô hình A — Chỉ báo cáo trong thời gian thẩm định

**Phù hợp:** Công cụ mới, rule mới, project ít hiểu về nguồn nhiễu.

**Ưu điểm:** Không làm tắc PR, thu được dữ liệu thực, có thời gian bổ sung thư viện models.

**Rủi ro:** Findings không có owner hoặc báo cáo không được xem, dẫn đến nợ tiếp tục tăng.

**Điều kiện quản trị:** Có thời gian pilot, tiêu chí chuyển mode, lịch review, bộ test TP/FP.

### 17.2. Mô hình B — Style advisory, correctness/security chặn có chọn lọc

**Phù hợp:** Dịch vụ production có rủi ro bảo mật rõ nhưng không muốn style warnings chặn release.

**Ưu điểm:** Tập trung vào rủi ro; giảm fatigue với những quy ước ít ảnh hưởng.

**Rủi ro:** Nếu phân loại rule sai hoặc bỏ qua coverage, lỗi thật vẫn lọt gate.

**Điều kiện quản trị:** Mapping rule → goal được review; health của scan và ngoại lệ có kiểm soát.

### 17.3. Mô hình C — Chặn lỗi mới, quản lý lỗi cũ qua backlog

**Phù hợp:** Codebase legacy nhiều findings.

**Ưu điểm:** Bảo vệ chất lượng thay đổi mới trong khi vẫn duy trì năng suất.

**Rủi ro:** Baseline bị hiểu như chấp nhận vĩnh viễn; lỗi cũ nghiêm trọng bị bỏ quên.

**Điều kiện quản trị:** Triage lỗi cũ quan trọng, owner, kế hoạch giảm nợ và rà baseline khi đổi analyzer.

### 17.4. Mô hình D — PR scan nhẹ, release scan sâu

**Phù hợp:** Phân tích taint/path-sensitive liên phương thức tốn nhiều thời gian.

**Ưu điểm:** Feedback nhanh, vẫn có kiểm tra sâu trước phát hành.

**Rủi ro:** PR xanh nhưng quét sâu chưa chạy; thay đổi có thể chứa lỗi cho đến lúc release gate.

**Điều kiện quản trị:** Release **bắt buộc** qua scan sâu đủ phạm vi và xử lý finding quan trọng trước deploy, có thông báo rõ về trạng thái `not-yet-analyzed`.

Không có một chế độ tối ưu cho mọi dự án. Sự lựa chọn phải dựa trên **threat model, code ownership, chất lượng rule và khả năng vận hành**.

## 18. Chỉ số để biết một quality gate có thực sự hữu ích

### 18.1. Không lấy `0 findings` làm mục tiêu duy nhất

Nếu team giảm số cảnh báo bằng cách disable rule hoặc exclude module, chất lượng báo cáo có thể nhìn tốt hơn nhưng coverage thực thấp hơn.

Nên theo dõi:

| Nhóm chỉ số | Ví dụ |
| --- | --- |
| **Coverage** | Số module/classes bắt buộc được quét; unresolved calls; generated context |
| **Completion** | Scan success/partial/fail, timeout, parser errors |
| **Detection** | TP/FP sau xác minh, regression findings, known FN cases |
| **Workflow** | Tốc độ triage, thời gian sửa finding blocker, owner |
| **Policy health** | Waiver quá hạn, suppression không có lý do, baseline phình to |
| **Performance** | CPU/RAM, thời gian scan PR/release, lỗi do resource budget |
| **Change** | New findings, fixed findings, rule/model updates, reclassified issues |

### 18.2. Precision và recall phải được đo đúng

Nếu có tập lỗi được gán nhãn:

\[
\operatorname{Precision}=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}=\frac{TP}{TP+FN}.
\]

`TP` là finding đúng, `FP` là cảnh báo dư, `FN` là lỗi thật bị bỏ sót. Nếu chỉ review những finding mà analyzer phát ra, chưa đủ số liệu để tính recall; phải có tập lỗi thật độc lập để biết `FN`.

Giảm FP nhờ summary đúng có thể làm gate đáng tin hơn. Nhưng nếu giảm warning vì scanner bỏ qua một module hoặc coi mọi unknown call là an toàn, **FN có thể tăng**.

### 18.3. Độ tin cậy của quy trình

Một gate tốt cần trả lời:

```text
1. Vì sao PR này BLOCK?
2. Finding nào kích hoạt điều kiện?
3. Luật và chính sách phiên bản nào đang áp?
4. Có trace và cách tái hiện không?
5. Có lỗi scanner, timeout hoặc module thiếu không?
6. Ai có thẩm quyền phê duyệt waiver, đến khi nào?
7. Khi sửa xong, làm thế nào chứng minh gate chuyển sang PASS?
```

Một gate chặn liên tục vì lỗi kỹ thuật không rõ ràng có thể làm nhóm tìm cách bỏ qua nó. **Khả năng giải thích và con đường khắc phục** là một phần của chất lượng gate.

## 19. Thực hành theo ba tình huống

### 19.1. Dự án mới với API public

**Bối cảnh:** Dịch vụ Java mới, nhận input HTTP, dùng JDBC và lưu dữ liệu khách hàng. Số cảnh báo cũ nhỏ.

**Gợi ý:** Bật các rule đúng mục tiêu bảo mật/correctness ngay từ sớm; dùng report-only cho rule style hoặc những detector mới chưa được kiểm chứng; bắt buộc scan health và chặn finding SQL injection mới được xác minh theo policy.

**Kiểm chứng:** Tạo hai phiên bản test — chuỗi SQL nối trực tiếp từ request và JDBC parameterized; xác minh rule phân biệt đúng, không chỉ chặn tất cả `executeQuery`.

### 19.2. Dự án cũ với 2.000 cảnh báo

**Bối cảnh:** Mã legacy lớn, nhiều style/NPE warnings, có một số lỗi bảo mật chưa triage.

**Gợi ý:** Tạo baseline, phân loại ngay những finding có tác động cao, bật new-code gate và lập backlog giảm nợ cho lỗi cũ. Không tắt scanner chỉ để PR xanh, cũng không đưa toàn bộ 2.000 findings vào trạng thái “đã chấp nhận rủi ro”.

**Kiểm chứng:** PR thêm một lỗi null/SQL đã biết phải bị phát hiện theo rule; một PR chỉ chỉnh comment không nên bị chặn bởi hàng trăm lỗi style cũ.

### 19.3. Hệ thống nhiều module và nhiều generated classes

**Bối cảnh:** Application, test, generated client/mapper và thư viện ngoài; CI quét mã ứng dụng nhưng phần generated không được cấp làm context.

**Gợi ý:** Phân biệt **reporting target** và **dataflow analysis context**. Có thể giảm style noise ở generated code, nhưng phải giữ các method summaries/bytecode phù hợp để trace từ HTTP source qua mapper tới sink.

**Kiểm chứng:** Dùng một test có nguồn request đi qua mapper generated rồi tới SQL text. Nếu đường bị đứt, quality gate `0 security findings` chưa đạt yêu cầu của mục tiêu security đó.

## 20. Bài tập thực hành có đáp án

### Bài 1. Hai chế độ, cùng kết quả scan

Một scanner phát 12 cảnh báo style và 1 cảnh báo NPE. Trong report-only, CI pass; trong profile khác, job fail.

**Câu hỏi:** Có nhất thiết analyzer hoạt động khác nhau không?

**Đáp án:** Không. Cùng findings có thể được xử lý bởi **hai policy** khác nhau. Report-only xuất cảnh báo mà không chặn vì ngưỡng finding; blocking gate so cảnh báo với điều kiện và quyết định thất bại. Cần đối chiếu tool/version/scope để chắc chắn hai lượt scan tương đương.

### Bài 2. Scanner crash nhưng báo 0 findings

Scanner thiếu classpath, không tạo file report; pipeline dùng `|| true` và hiển thị “0 issues”.

**Câu hỏi:** Có thể gọi kết quả là PASS không?

**Đáp án:** Không có bằng chứng hợp lệ. Đây là **scan failed/incomplete**; `0 findings` do không có kết quả không bằng `0 findings` sau lượt phân tích hoàn tất. Cần giữ exit code, đọc diagnostics, kiểm tra artifact/report và áp policy cho lỗi scanner.

### Bài 3. Build thành công nhưng PR bị chặn

JAR biên dịch và package xong, nhưng CI required check từ security quality gate trả fail.

**Câu hỏi:** Có mâu thuẫn không?

**Đáp án:** Không. Compile/package và policy approval là hai tầng khác nhau. Artifact có thể tồn tại nhưng branch protection/release policy không cho merge hoặc deploy khi check bắt buộc chưa đạt.

### Bài 4. Chưa cấu hình required check

CI job `quality-gate` bị failed, nhưng repository vẫn cho phép merge.

**Câu hỏi:** Gate đã thật sự chặn merge chưa?

**Đáp án:** Chưa chắc. Cần xem branch protection/repository rules và quy trình release. Một CI status lỗi không tự là chính sách bắt buộc nếu không được liên kết tới quyền merge/deploy.

### Bài 5. New-code gate có baseline

Baseline chứa 100 NPE findings đã biết. PR có một NPE mới, 98 findings cũ còn lại.

**Câu hỏi:** Có cần xét 98 finding cũ để quyết định một gate dựa trên new issues?

**Đáp án:** Cần phân biệt **phân loại mới/cũ** và **nghĩa vụ quản trị lỗi cũ**. Gate new-code có thể chặn vì finding mới; 98 finding cũ không tự chặn theo policy ấy nhưng vẫn có thể cần triage hoặc release gate khác. Baseline không phải risk acceptance.

### Bài 6. Finding đổi số dòng

Một NPE cũ chuyển từ dòng 60 sang dòng 70 vì thêm comment. Dashboard báo “new” chỉ do so số dòng.

**Câu hỏi:** Làm sao giảm nhầm lẫn?

**Đáp án:** Dùng fingerprint/matching chiến lược dựa vào rule, symbol, cấu trúc và trace khi tool hỗ trợ; review khi đổi phiên bản analyzer. Line number đơn lẻ không đủ làm danh tính finding ổn định.

### Bài 7. SQL nối chuỗi và SQL bind

```java
String unsafeSql = "SELECT * FROM t WHERE name = '" + name + "'";

String boundSql = "SELECT * FROM t WHERE name = ?";
try (PreparedStatement ps = conn.prepareStatement(boundSql)) {
    ps.setString(1, name);
    ps.executeQuery();
}
```

**Câu hỏi:** Một rule security gate nên phản ứng khác nhau ra sao nếu `name` không tin cậy?

**Đáp án:** Đường nối chuỗi thành SQL syntax cần cảnh báo injection khi tới sink phù hợp; bind value bằng placeholder trong SQL literal không có cùng đường chèn cú pháp ở vị trí đó. Nếu rule báo giống hệt, cần xem model và chứng cứ trước khi chặn toàn bộ PR.

### Bài 8. Severity cao, confidence thấp

Một detector báo nguy cơ lộ dữ liệu nhạy cảm với severity cao nhưng thiếu model của renderer thư viện nên confidence chưa rõ.

**Câu hỏi:** Nên cho pass ngay vì chưa đủ bằng chứng, hay chặn mãi?

**Đáp án:** Không có lựa chọn cố định. Một policy có thể yêu cầu **review khẩn** và thêm library model; nếu tác động quá lớn/threat model yêu cầu, có thể block đến khi giải quyết. Không tự hạ severity hoặc gọi false positive chỉ vì khó xác minh.

### Bài 9. Suppress FP và waiver rủi ro thật

Finding A đã được chứng minh không có đường NPE khả thi. Finding B là secret leak thật nhưng nhóm cần 10 ngày để sửa.

**Câu hỏi:** Hai trường hợp nên được lưu thế nào?

**Đáp án:** A có thể là **FP suppression** hẹp với bằng chứng và đề xuất sửa model/rule. B là **risk waiver** có approval, owner, scope, expiry và biện pháp bù, không được gắn nhãn FP.

### Bài 10. Scan bị timeout một module

CI thấy 0 critical findings ở hai module nhưng timeout ở module payment bắt buộc.

**Câu hỏi:** Có thể tính `PASS` theo quality gate yêu cầu full scan không?

**Đáp án:** Không. Chưa đủ coverage; trạng thái nên `INCOMPLETE` hoặc failure theo policy. Cần chạy lại, điều chỉnh analysis budget/model hoặc dùng quy trình phê duyệt đặc biệt, không coi module bị bỏ là không có lỗi.

### Bài 11. Maven verify

Một dự án chạy `mvn verify` thành công nhưng không có execution của security analyzer trong lifecycle.

**Câu hỏi:** “Maven verify đã pass” có chứng minh security scan đạt không?

**Đáp án:** Không. Phải có plugin/task thực sự chạy, đúng input và report. Build lifecycle và SAST quality gate là các cấu hình độc lập.

### Bài 12. Chỉ có SARIF report

Dashboard nhận một file SARIF từ công cụ nhưng không biết source commit hoặc rule pack version.

**Câu hỏi:** Có đủ để chặn PR dựa vào việc finding “mới” không?

**Đáp án:** Chưa có bằng chứng ổn định về nguồn gốc và thời điểm. Cần gắn report với đúng revision, tool/rule version và matching policy; nếu không có thể chặn sai vì finding cũ được import lại.

### Bài 13. Tính precision của giai đoạn pilot

Nhóm kiểm tra 40 findings do một rule mới báo: 28 đúng và 12 dư. Không có tập lỗi bị bỏ sót.

**Câu hỏi:** Tính được gì?

**Đáp án:** Precision trên **tập 40 finding đã xác minh** là `28/(28+12)=70%`. Chưa tính được recall vì không biết `FN`. Nếu mẫu không đại diện, không được coi 70% là tỷ lệ đúng của tất cả findings trong mọi module.

### Bài 14. Gate vì naming hay vì lỗ hổng?

Một module mới có 25 naming warnings, một module khác có SQL injection đã xác minh.

**Câu hỏi:** Gate “block nếu có trên 10 findings tổng cộng” có hợp lý về rủi ro không?

**Đáp án:** Không nhất thiết. Tổng số không phản ánh loại lỗi hay tác động; nên có profile theo category/severity/evidence và chính sách bảo mật riêng. Một security finding quan trọng có thể cần chặn ngay cả khi chỉ có một.

### Bài 15. Chỉ báo cáo và trách nhiệm

Security scanner đã ở report-only sáu tháng, mỗi PR đều sinh findings nhưng không ai review.

**Câu hỏi:** Chế độ đó có đang hỗ trợ quản trị chất lượng không?

**Đáp án:** Giá trị rất thấp nếu không có owner, review cadence, lịch chuyển gate hoặc kế hoạch remediation. Report-only nên có mục tiêu pilot/quan sát và hành động rõ, không phải cách bỏ qua findings vô thời hạn.

### Bài 16. Report upload thất bại khi gate đã block

Policy evaluator trả `BLOCK`, nhưng CI chỉ lưu report khi tất cả steps success. Developer không xem được trace.

**Câu hỏi:** Điều chỉnh gì?

**Đáp án:** Thiết kế publish artifacts chạy ngay cả khi gate không đạt, theo khả năng nền tảng CI và điều kiện bảo mật, đồng thời giữ trạng thái gate thất bại. Báo cáo cần chứa bằng chứng để developer sửa, không được làm xanh job chỉ để giữ report.

### Bài 17. Generated mapper bị exclude

Một source HTTP đi qua generated mapper tới repository. Scanner loại generated classes khỏi mọi phân tích vì style warnings quá nhiều.

**Câu hỏi:** Rủi ro đối với security gate?

**Đáp án:** Đường taint có thể bị cắt, tạo false negative. Nên tách **không báo style finding bên trong generated code** khỏi **vẫn sử dụng generated body/summaries làm dataflow context** nếu engine hỗ trợ.

### Bài 18. PR scan nhanh, release scan sâu

PR chỉ chạy checker cục bộ; phân tích taint liên phương thức chạy trước release.

**Câu hỏi:** PR xanh có nghĩa release sẵn sàng chưa?

**Đáp án:** Chưa. Nó chỉ pass tập rule PR. Release cần scan sâu theo chính sách, đủ module và xử lý finding/waiver. Nên hiển thị rõ điều gì **chưa được kiểm tra** để không gây hiểu nhầm.

## 21. Checklist kiểm tra trước khi bật chế độ chặn

1. **Mục tiêu:** Luật/gate bảo vệ thuộc tính nghiệp vụ, bảo mật hoặc correctness nào?
2. **Rule evidence:** Rule có TP/FP cases và đường giải thích đủ để sửa không?
3. **Phạm vi:** Production/test/generated/libraries nào là targets và context?
4. **Classpath:** JDK/bytecode, dependency versions, annotation processors có khớp build thực không?
5. **Độ hoàn tất:** Tool có báo unresolved, timeout, skipped module hoặc scan failure không?
6. **Threshold:** Chặn những rule/category/impact/evidence nào, trên toàn bộ hay chỉ new code?
7. **Original metadata:** Severity, confidence, rank, rule IDs được giữ đúng theo công cụ/phiên bản không?
8. **Baseline:** Có version, fingerprint và kế hoạch xử lý lỗi cũ không?
9. **False positives:** Có quy trình minh chứng, sửa model và suppression hẹp không?
10. **Waiver:** Có owner, approver, phạm vi, expiry và biện pháp bù khi rủi ro thật được chấp nhận không?
11. **Failure semantics:** Scanner hỏng có tạo `INCOMPLETE`/failure thay vì `PASS` giả không?
12. **Report availability:** Developer còn đọc được findings/trace khi gate block không?
13. **CI enforcement:** Required check/branch protection/release rule đã thật sự chặn chưa?
14. **Cadence:** PR, nightly và release scans có yêu cầu/chi phí phù hợp không?
15. **Reproducibility:** Có thể tái chạy cùng revision, analyzer, rules, models, JDK và policy không?
16. **Communication:** Mọi người hiểu `PASS` nghĩa là đáp ứng policy, không phải chứng minh tuyệt đối an toàn không?

## 22. Tổng kết

1. **Report-only** là chế độ **thu thập và hiển thị findings** mà không lấy ngưỡng finding làm lý do tự động chặn quy trình; nó vẫn cần review và quan sát sức khỏe scan.
2. **Blocking quality gate** là bước **so kết quả với chính sách chấp nhận** rồi trả trạng thái `PASS`/`BLOCK`/`REVIEW`/`INCOMPLETE`, tùy thiết kế; chưa chắc tự động cấm merge nếu không có branch/release protection.
3. **Compiler/build failure**, **scanner execution failure**, **finding threshold exceeded** và **branch protection** là những cơ chế khác nhau, phải báo riêng.
4. Chỉ số findings không đủ để xây gate: cần xét **rule category, impact, confidence/evidence, trace, phạm vi và scan completeness**.
5. **Scan partial/failed không thể được biến thành `0 findings` sạch** bằng `|| true` hoặc cơ chế che exit code mà không theo dõi tình trạng thực tế.
6. **SQL injection** và **NPE** cho thấy finding có giá trị khác nhau theo loại lỗi và ngữ cảnh; **FP** có thể khiến gate chặn sai nếu không có quy trình xác minh.
7. **Baseline/new-code gate** giúp áp dụng chính sách trên codebase cũ, nhưng **baseline không tự là chấp nhận rủi ro** và đường liên phương thức vẫn cần context đầy đủ.
8. **Suppression FP**, **waiver rủi ro thật** và **unknown khi chưa đủ bằng chứng** không được gộp thành một trạng thái “đã xử lý”.
9. **Maven/Gradle/CI** chỉ chạy các analyzers và checks đã cấu hình, đúng thứ tự input; build thành công không tự chứng minh SAST/SCA hoàn tất.
10. Một hệ thống chất lượng đáng tin luôn xuất được **báo cáo có thể điều tra**, giữ **tool/rule/model versions**, theo dõi **coverage, FP/FN và sự thay đổi policy**, dù gate pass hay block.

**Kết luận:** Phân biệt chế độ chỉ báo cáo và cổng chất lượng chặn build là phân biệt **thu thập bằng chứng** với **cưỡng chế quyết định**. Report-only giúp nhóm hiểu codebase, thử luật và giảm nhiễu; blocking gate bảo vệ nhánh phát triển và phát hành khi các điều kiện rõ ràng được đáp ứng. Điều quyết định hiệu quả không phải chỉ là bật công tắc “fail on warning”, mà là **quét đúng phạm vi, hiểu finding, xử lý trường hợp phân tích chưa hoàn tất, quản lý lỗi cũ và ngoại lệ có trách nhiệm, đồng thời kết nối gate với quy trình CI thực sự có hiệu lực**.
