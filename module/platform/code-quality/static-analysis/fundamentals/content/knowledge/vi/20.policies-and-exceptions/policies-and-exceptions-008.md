# Nguy cơ ngoại lệ quá rộng che mất vi phạm mới

Một nhóm phát triển Java bắt đầu có nhiều cảnh báo từ công cụ phân tích tĩnh. Để giảm số finding trong CI, nhóm thêm một ngoại lệ: **không hiển thị mọi cảnh báo của thư mục `legacy/**`. Vài tuần sau, một thay đổi trong thư mục này đưa dữ liệu chưa tin cậy vào câu SQL bằng cách nối chuỗi. Công cụ có thể vẫn phân tích đoạn mã và phát hiện lỗi — hoặc thậm chí chưa quét đoạn mã đó, tùy loại cấu hình — nhưng dashboard tiếp tục hiển thị **0 vấn đề mới**.

Đây là rủi ro trung tâm của bài: **ngoại lệ quá rộng** (*overbroad exception*) có thể biến một quyết định chấp nhận một vấn đề cụ thể thành **cơ chế che tất cả vi phạm tương lai** trong cùng vùng mã hoặc cùng rule. Ngoại lệ có thể có lý do chính đáng, nhưng nếu không định danh rõ **đối tượng, phạm vi, thời hạn, người chịu trách nhiệm và kiểm tra hồi quy**, nó dễ làm chất lượng phân tích suy giảm âm thầm.

Bài thuộc chương **Chính sách và ngoại lệ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Nội dung kết hợp nguyên lý phân tích tĩnh mã nguồn/bytecode, cách đọc finding và false positive, cùng quy trình cấu hình rule, baseline, suppression, exemption trong IDE, build và CI. Trọng tâm là cách giữ ngoại lệ **đủ hẹp để chấp nhận rủi ro đã biết nhưng vẫn phát hiện vi phạm mới**.

> **Nguyên tắc:** Chấp nhận một finding đã được xem xét không đồng nghĩa chấp nhận **mọi finding tương lai** cùng rule, cùng file, cùng package hoặc cùng module.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **ngoại lệ chính sách**, **suppression**, **baseline**, **tắt rule**, **loại trừ tệp** và **lỗi khiến phân tích không hoàn tất**.
2. Chỉ ra vì sao suppression theo toàn rule, toàn package hoặc wildcard có thể che lỗi mới, kể cả lỗi bảo mật nghiêm trọng.
3. Thiết kế ngoại lệ hẹp theo **rule ID, logical finding, method/file, phiên bản mã, lý do và thời hạn**.
4. Giữ phân biệt **finding đã chấp nhận**, **finding mới**, **finding đã sửa**, **finding đổi vị trí** và **finding chưa được phân tích**.
5. Đọc ảnh hưởng của annotation Java, filter công cụ, baseline và cấu hình build tới kết quả hiển thị.
6. Kiểm chứng bằng **diff, canary/sentinel, negative test, manifest, report provenance** rằng ngoại lệ không che vi phạm mới.
7. Thiết kế quality gate rõ **PASS, FAIL, INCOMPLETE**, cùng quy trình duyệt, gia hạn, thu hồi và kiểm toán ngoại lệ.

## 1. Chính sách, vi phạm và ngoại lệ là ba khái niệm khác nhau

**Chính sách** (*policy*) nói hệ thống cần tuân thủ điều gì. **Vi phạm** (*violation/finding*) là trường hợp không đáp ứng một điều kiện của rule, hoặc một khả năng vi phạm mà công cụ phát hiện theo mô hình của nó. **Ngoại lệ** (*exception/waiver*) là quyết định có kiểm soát cho phép không áp dụng một biện pháp xử lý thông thường với **một trường hợp xác định**.

Ví dụ:

- Chính sách: “Không nối dữ liệu HTTP chưa tin cậy trực tiếp vào SQL được thực thi.”
- Finding: một đường dữ liệu từ `request.getParameter("id")` đến `Statement.executeQuery(sql)`.
- Ngoại lệ: với một finding đã kiểm tra và có biện pháp kiểm soát bổ sung, nhóm chấp nhận rủi ro **trong khoảng thời gian xác định**.
- Vi phạm mới: một thay đổi khác thêm một đường SQL injection mới ở cùng file — **không tự thuộc ngoại lệ cũ**.

### 1.1. “Đã chấp nhận” không phải “không tồn tại”

Một báo cáo minh bạch có thể nói:

```text
Raw findings detected:          18
Previously accepted findings:    6
New findings:                   12
Findings over current gate:      3
Analysis status:          COMPLETE
```

Con số `6 previously accepted` vẫn là **các finding được nhận diện** (hoặc có thể tái nhận diện theo fingerprint); chúng không biến thành code an toàn chỉ vì nhóm chấp nhận rủi ro. Việc chấp nhận có thể hợp lệ về quản trị, nhưng **không thay đổi tính đúng/sai của hành vi Java**.

### 1.2. Đừng nhầm ngoại lệ phân tích với ngoại lệ Java

Trong bài này, từ *ngoại lệ* chủ yếu chỉ **ngoại lệ chính sách**, không phải `Throwable` hay `Exception` của Java. Tuy nhiên, các **đường ném ngoại lệ runtime** vẫn quan trọng cho rule resource leak, lock release hoặc control flow.

Ví dụ, một warning “không đóng stream khi `read()` ném `IOException`” có thể được suppress theo policy; suppression **không làm `finally` hoặc `close()` tự chạy**.

## 2. Sáu cơ chế dễ bị gọi chung là “bỏ qua cảnh báo”

| Cơ chế | Hành động thực tế có thể xảy ra | Rủi ro khi dùng quá rộng |
|---|---|---|
| **Exclusion đầu vào** | Không đưa file/class/module vào analyzer | Không còn cơ hội phát hiện lỗi ở phạm vi đó |
| **Disable rule** | Không chạy detector thuộc loại lỗi | Không còn kết quả cho thuộc tính đã tắt |
| **Source suppression** | Annotation/comment yêu cầu tool không báo một số finding | Có thể ẩn cả finding xuất hiện sau này ở cùng phạm vi |
| **Report filter** | Vẫn phân tích nhưng loại finding khỏi báo cáo | Dashboard không hiện vi phạm mới dù detector có tìm ra |
| **Baseline** | Nhận diện finding đã tồn tại để chỉ chặn hoặc hiển thị finding mới | Fingerprint quá rộng có thể gộp nhầm lỗi mới vào lỗi cũ |
| **Policy waiver** | Quyết định chấp nhận một finding/rủi ro theo quy trình | Nếu waiver không ràng buộc đúng đối tượng, rủi ro vượt giới hạn đã duyệt |

**Cơ chế tùy công cụ.** Có tool thực thi suppression ở rule engine; tool khác chỉ lọc report. Vì vậy không thể suy từ từ `exclude` hoặc `ignore` rằng một file có được parse/scan hay không. Cần kiểm tra **công cụ, phiên bản và giai đoạn** áp dụng.

### 2.1. Một kết quả rỗng có ít nhất bốn lời giải thích

```text
Report: 0 findings
    ├── Đã quét đầy đủ, không có finding trong ruleset
    ├── Có finding nhưng bị suppression/filter/baseline che
    ├── Rule bị tắt hoặc file/module bị exclude
    └── Analyzer không chạy đủ, timeout, lỗi hoặc report cũ
```

Chỉ trường hợp đầu có thể là **kết quả sạch trong giới hạn scope/rule**, và cũng không chứng minh chương trình không có mọi lỗi. Ba trường hợp còn lại cần **trạng thái và cách xử lý riêng**.

## 3. Thế nào là một ngoại lệ “quá rộng”?

Một ngoại lệ quá rộng khi nó bao phủ **nhiều đơn vị, nhiều rule, nhiều khoảng thời gian hoặc nhiều thay đổi** hơn quyết định phê duyệt thực sự cần.

Các ví dụ:

- Tắt toàn bộ rule `SQL_INJECTION` vì một finding khó xử lý.
- Bỏ qua mọi file theo `**/legacy/**` vì hai warning cũ.
- Suppress tất cả rule ở cấp class chỉ để xử lý một warning tại một method.
- Gắn `@SuppressWarnings("all")` lên một module hoặc file để hết nhiễu.
- Baseline chỉ dựa trên `(rule_id, file_path)` dù có thể có **nhiều lỗi khác nhau** cùng rule trong file.
- Tạo waiver vĩnh viễn, không có owner hoặc không yêu cầu duyệt lại khi code đổi.
- Dùng severity filter để ẩn mọi finding “MEDIUM” dù một số cảnh báo medium là lỗi thật cần review.

### 3.1. Phạm vi có nhiều chiều

Một ngoại lệ có thể được mô tả bằng nhiều chiều độc lập:

\[
X=(R, L, I, V, T, O, E)
\]

trong đó:

- `R`: tập rule hoặc rule ID.
- `L`: vị trí code (repository, module, package, class, method, đoạn mã).
- `I`: logical finding/issue identity hoặc trace.
- `V`: phiên bản code/ruleset hay điều kiện thay đổi phải review lại.
- `T`: thời gian hiệu lực.
- `O`: owner/người duyệt.
- `E`: bằng chứng/lý do và biện pháp giảm thiểu.

Một ngoại lệ chỉ có `R=ALL`, `L=legacy/**`, `T=forever` sẽ bao phủ **vô số trường hợp chưa được kiểm tra**. Một ngoại lệ tốt cố gắng chọn **tập nhỏ nhất** thỏa lý do chấp nhận.

### 3.2. Hai trục rủi ro: breadth và duration

| Ngoại lệ | Phạm vi | Thời gian | Nguy cơ |
|---|---|---|---|
| Một finding trong method, hết hạn sau một kỳ review | Hẹp | Ngắn | Dễ kiểm toán |
| Một rule trên cả package, hết hạn sớm | Rộng | Ngắn | Vẫn có thể che finding mới trong kỳ |
| Một finding cụ thể, không hết hạn | Hẹp | Dài | Dễ trở thành nợ không được xem lại |
| Mọi rule ở module production, không hết hạn | Rất rộng | Dài | Khoảng trống kiểm soát lớn |

Mức rủi ro còn tùy **độ quan trọng của module/rule**, số thay đổi, tần suất deployment và các biện pháp kiểm soát khác. Không chỉ đếm số dòng code nằm dưới suppression.

## 4. Ví dụ Java: một waiver che lỗi phân quyền mới

Giả sử công cụ có rule riêng yêu cầu một lời gọi xác thực phân quyền phải được xử lý. Mã trước sửa:

```java
final class AccessPolicy {
    static boolean isAdmin(String role) {
        return "ADMIN".equals(role);
    }

    static void risky(String role) {
        isAdmin(role);        // Kết quả boolean bị bỏ qua.
        performAdminAction();
    }

    static void performAdminAction() {
        // Hành động nhạy cảm minh họa.
    }
}
```

Nếu `role` không phải `"ADMIN"`, phương thức `risky` vẫn gọi `performAdminAction()`. Đây là **lỗi logic** của ví dụ. Một checker hiểu hợp đồng **must-use-result** hoặc rule authorization chuyên biệt có thể báo warning, nhưng không phải mọi analyzer sẽ tự biết `isAdmin` là lời gọi bảo mật bắt buộc.

Nếu nhóm gắn annotation suppression **quá rộng** lên cả class, một phương thức mới có cùng bug có thể không được báo:

```java
// MINH HỌA CƠ CHẾ: cú pháp và giá trị key hợp lệ phụ thuộc analyzer.
// Không nên sao chép giá trị "all" mà chưa biết semantics của tool.
@SuppressWarnings("all")
final class AccessPolicy {
    static boolean isAdmin(String role) {
        return "ADMIN".equals(role);
    }

    static void first(String role) {
        isAdmin(role);
        performAdminAction();
    }

    static void second(String role) {
        isAdmin(role);        // Vi phạm mới có nguy cơ bị ẩn.
        performAdminAction();
    }

    static void performAdminAction() { }
}
```

**Không mặc định** `@SuppressWarnings("all")` có cùng hiệu lực với mọi analyzer. Annotation chuẩn Java lưu danh sách warning categories nhưng từng compiler/analyzer quyết định **những key nào và scope nào được hỗ trợ**. Có tool không dùng key `"all"` hoặc dùng suppression riêng.

Điểm cần nắm là **bản chất của suppression cấp class**: nếu tool hiểu annotation là “bỏ qua rule đang xét trong toàn class”, warning mới ở `second` có thể bị che dù ngoại lệ ban đầu chỉ nhằm `first`.

### 4.1. Sửa nguyên nhân thay vì suppress

Mã xử lý đúng logic minh họa:

```java
static void checked(String role) {
    if (!isAdmin(role)) {
        throw new SecurityException("Forbidden");
    }
    performAdminAction();
}
```

Cách này thay **hành vi điều khiển**: với role không hợp lệ, chương trình không tới hành động nhạy cảm. Nó khác căn bản với suppress warning.

### 4.2. “Đã dùng return value” chưa chắc đã thực thi chính sách

```java
static void stillWrong(String role) {
    boolean allowed = isAdmin(role);
    System.out.println(allowed);
    performAdminAction(); // Vẫn không có guard.
}
```

Một rule chỉ kiểm tra “return bị bỏ hoàn toàn” có thể im lặng ở đây. Đó là **giới hạn của rule**, không chứng minh phân quyền đúng. Khi duyệt ngoại lệ, phải hiểu **thuộc tính mà analyzer thực sự kiểm tra**, không chỉ tên cảnh báo.

## 5. Ví dụ nghiêm trọng hơn: một package exclusion che SQL injection

Giả sử service có cấu trúc:

```text
billing/
  src/main/java/com/acme/billing/legacy/InvoiceDao.java
  src/main/java/com/acme/billing/legacy/ReportDao.java
  src/main/java/com/acme/billing/payment/PaymentService.java
```

Nhóm thêm cấu hình minh họa:

```yaml
# MINH HỌA: không phải cấu hình thực của PMD, SpotBugs hay Checkstyle.
analysis:
  excludePaths:
    - "**/legacy/**"
```

Lý do ban đầu: `InvoiceDao` có một cảnh báo resource leak được đánh giá là false positive. Nhưng về sau, `ReportDao` được thêm code:

```java
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

final class ReportDao {
    static int count(Connection connection, String externalOwner)
            throws SQLException {
        String query =
            "SELECT id FROM invoices WHERE owner = '" + externalOwner + "'";

        int count = 0;
        try (Statement st = connection.createStatement();
             ResultSet rs = st.executeQuery(query)) {
            while (rs.next()) {
                count++;
            }
        }
        return count;
    }
}
```

Nếu `externalOwner` đến từ HTTP request không đáng tin và không có điều kiện bảo đảm nó an toàn cho SQL syntax, câu SQL được **nối trực tiếp từ input ngoài**, tạo mẫu nguy cơ SQL injection.

Vấn đề không nằm ở việc `legacy` là code cũ; vấn đề là một ngoại lệ áp dụng cho **cả thư mục** đã khiến **code mới** cùng thư mục không còn được kiểm tra theo chính sách dự kiến.

### 5.1. Một giải pháp đúng hướng

Thay nối chuỗi bằng tham số hóa **giá trị**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

final class SafeReportDao {
    static int count(Connection connection, String externalOwner)
            throws SQLException {
        String query = "SELECT id FROM invoices WHERE owner = ?";
        int count = 0;

        try (PreparedStatement st = connection.prepareStatement(query)) {
            st.setString(1, externalOwner);

            try (ResultSet rs = st.executeQuery()) {
                while (rs.next()) {
                    count++;
                }
            }
        }
        return count;
    }
}
```

Đoạn này **tách cú pháp SQL khỏi dữ liệu giá trị** bằng JDBC parameter binding. Placeholder JDBC không dùng tùy ý cho tên bảng/tên cột; nếu những phần đó biến đổi theo input, cần chính sách lựa chọn biểu thức SQL thích hợp.

Đồng thời phải **gỡ hoặc thu hẹp exclusion**, nếu không công cụ vẫn có thể không quét các bản sửa và các lỗi tương lai.

## 6. Sự khác nhau giữa suppression theo method, file, package, module và rule

| Cấp áp dụng | Ví dụ minh họa | Điểm cần cân nhắc |
|---|---|---|
| **Finding instance** | Một logical issue ID cụ thể | Hẹp nhất nếu fingerprint đủ ổn định |
| **Statement/expression** | Một cảnh báo ở lời gọi xác định | Thường dễ audit nhưng có thể phải cập nhật sau refactor |
| **Method** | Bỏ một rule tại một method | Có thể che thêm warning mới cùng method |
| **Class/file** | Bỏ warning trong cả class/file | Tăng phạm vi đối với thay đổi sau này |
| **Package/directory** | `**/legacy/**` | Có thể bỏ toàn bộ code runtime quan trọng |
| **Module/repository** | Tắt một detector của toàn dự án | Không còn kết quả về nhóm lỗi ấy ở mọi nơi |
| **Rule wildcard** | “all rules” trong một vùng | Che nhiều loại lỗi không liên quan lý do ban đầu |

Một ngoại lệ ở cấp method **không mặc nhiên đủ hẹp**. Nếu method thường xuyên được sửa hoặc chứa nhiều code, một finding mới cùng rule vẫn có thể bị ẩn. Cần kết hợp **rule ID + logical issue identity + điều kiện invalidation**.

### 6.1. Di chuyển code làm ngoại lệ thay đổi tác động

Một waiver dựa trên `file_path + line_number` có thể mất hiệu lực sau refactor; warning cũ trở lại. Ngược lại, nếu file mới dùng lại đúng tên hoặc rule matcher quá rộng, một warning khác có thể **bị xem là đã chấp nhận nhầm**.

Do đó, bản ghi ngoại lệ nên lưu:

- Fingerprint có khả năng nhận diện **logical finding**.
- Rule và trace/source–sink hoặc resource state liên quan.
- Vị trí con người có thể đọc và commit của lần duyệt.
- Cách xử lý khi fingerprint đổi (moved, ambiguous, new).
- Trạng thái cần **re-review** khi bằng chứng thay đổi.

## 7. Baseline đúng: chấp nhận nợ cũ nhưng vẫn chặn vi phạm mới

**Baseline** thường cho phép nhóm tập trung vào **finding mới** mà không đòi hỏi sửa toàn bộ nợ kỹ thuật ngay lập tức. Đây có thể là chiến lược hợp lý cho repository lớn nếu baseline có **định danh chính xác** và được bảo trì.

### 7.1. Ví dụ tổng hợp

Trước PR:

```text
Known findings in baseline: 40
New findings:               0
Analysis completeness: COMPLETE
```

Sau PR:

```text
Known findings still present: 39
Old finding fixed:            1
New findings introduced:      2
Analysis completeness: COMPLETE
```

Kết luận đúng:

- `1` finding cũ đã hết xuất hiện, cần xác minh có thực sự sửa.
- `39` finding cũ vẫn được theo dõi dưới baseline.
- `2` finding **mới** phải được đánh giá và có thể chặn PR theo policy.
- Không được báo “0 new” chỉ vì cả `41` finding còn lại cùng nằm trong file từng có baseline.

### 7.2. Fingerprint quá yếu gây nhận nhầm

Giả sử baseline dùng khóa:

```text
(rule_id, file_path)
```

Với file `ReportDao.java` đã có một SQL injection được chấp nhận, PR thêm một SQL injection **khác cùng file**. Cả hai có cùng `rule_id` và `file_path`, nên thuật toán so khớp quá rộng có thể coi cảnh báo mới là cũ.

Một fingerprint tốt hơn có thể xét:

```text
(rule_id,
 logical code location or symbol,
 source/propagation/sink trace,
 stable context of violation)
```

Tuy nhiên, fingerprint phức tạp hơn cũng có thể đổi khi refactor. Không có fingerprint hoàn hảo cho mọi tool. Chính sách nên có **xử lý ambiguous matches** và kiểm tra **số lượng occurrence**, không chấp nhận mọi finding trong một “bucket” chỉ vì có một baseline entry.

### 7.3. Bất biến cần bảo vệ

Nếu chỉ một logical finding `F1` được chấp nhận, sau khi xuất hiện `F2` trong cùng method:

\[
F_2 \notin \operatorname{Exception}(F_1)
\]

trừ khi có **quyết định mới** xác định rõ `F2` thuộc cùng phạm vi rủi ro được chấp nhận. Đây là yêu cầu logic, không tự được mọi công cụ baseline thực thi.

## 8. Phân biệt finding mới, finding cũ và finding chưa có kết quả

Một bảng trạng thái hữu ích:

| Trạng thái | Ý nghĩa | Có được tự bỏ qua? |
|---|---|---|
| `EXISTING_ACCEPTED` | Một logical finding trước đó đã được duyệt | Theo đúng điều kiện hiệu lực và review |
| `NEW` | Vi phạm mới sau baseline/cấu hình tham chiếu | **Không**, phải triage |
| `PERSISTENT_UNACCEPTED` | Warning cũ chưa có ngoại lệ hợp lệ | Không, vẫn áp dụng policy |
| `RESOLVED_CANDIDATE` | Finding trước đó không còn trong report hợp lệ | Cần xác minh không phải bị che |
| `MOVED/RENAMED` | Cùng logical issue có vị trí thay đổi | Cần ghép bằng bằng chứng |
| `SUPPRESSED` | Finding bị ẩn theo rule/filter | Không tự là false positive hay đã sửa |
| `EXPIRED_EXCEPTION` | Thời hạn ngoại lệ đã hết | Phải review/gia hạn theo chính sách, không tự tiếp tục |
| `UNKNOWN/INCOMPLETE` | Rule/file chưa được phân tích thành công | Không thể suy từ vắng mặt finding |

Một ngoại lệ nên giới hạn **trạng thái của một case đã được adjudicate**, không xóa luôn thông tin để biết có bao nhiêu vi phạm mới xuất hiện.

### 8.1. Báo cáo cần tách raw và displayed findings

```text
Raw findings:                  47
Existing accepted:             38
New findings:                   4
Unreviewed older findings:      5
Displayed in developer view:    9
Analysis status:         COMPLETE
```

Nếu dashboard chỉ hiển thị `9`, báo cáo vẫn nên cung cấp số `47` và chính sách phân loại. “Displayed findings” và “all detected findings” là **hai chỉ số khác nhau**.

## 9. Policy exception phải có lý do kỹ thuật

Một ngoại lệ có thể được xem xét khi:

1. **False positive đã chứng minh:** đường tĩnh không khả thi theo ngữ nghĩa Java, hợp đồng hoặc trạng thái heap cụ thể.
2. **Rủi ro thật được chấp nhận tạm thời:** có lý do, giới hạn phạm vi, người duyệt và biện pháp bù.
3. **Mã ngoài phạm vi sở hữu:** generated/vendor code được đánh giá bằng quy trình khác thích hợp.
4. **Analyzer thiếu model:** tool chưa hiểu ownership transfer, reflection hoặc framework callback; có bằng chứng bổ sung và kế hoạch cải thiện.
5. **Quy tắc không phù hợp về chính sách:** một rule style bị áp sai ngữ cảnh; điều chỉnh đúng policy thay vì suppress ngẫu nhiên.

Những lý do **không đủ** nếu đứng riêng:

- “Build đỏ quá lâu.”
- “Cảnh báo nhiều, reviewer mệt.”
- “Code cũ nên không cần kiểm tra.”
- “Chưa có test nào fail.”
- “Tool hay báo sai, chắc lần này cũng sai.”
- “Không muốn sửa vì deadline” mà không có phê duyệt rủi ro.

### 9.1. False positive phải có đường chứng minh

Ví dụ:

```java
static int safeLength(String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
```

Nếu analyzer báo dereference có thể null tại `name.length()`, người review có thể dựa vào CFG: nhánh tới dereference là `name != null`; local `name` không bị gán lại, nên NPE do receiver null bị loại. Đây là **bằng chứng kỹ thuật cho false positive** nếu đúng vị trí và mô hình.

Ngược lại:

```java
final class Holder {
    String name;

    int length(Runnable callback) {
        if (name == null) {
            return 0;
        }
        callback.run();
        return name.length();
    }
}
```

Ở ví dụ này, `callback` có thể sửa `name` qua alias; cũng cần xét khả năng thread khác thay đổi field nếu không đồng bộ phù hợp. Không được suppress chỉ vì có một guard ở vài dòng trước. **Dữ liệu và trạng thái có thể thay đổi giữa check và use.**

## 10. Java: suppression annotation phải được hiểu theo đúng công cụ

Java cung cấp annotation chuẩn `@SuppressWarnings`, nhưng **các warning category hợp lệ và phạm vi áp dụng được xác định bởi compiler/analyzer**.

Ví dụ chuẩn, có ý định rõ:

```java
import java.util.ArrayList;
import java.util.List;

final class LegacyAdapter {
    @SuppressWarnings("unchecked")
    static List<String> copyAsStrings(Object value) {
        return (List<String>) value; // Ép kiểu có thể không an toàn.
    }
}
```

Đoạn này chỉ minh họa cảnh báo unchecked cast. **Không nên coi suppression là chứng minh cast an toàn**: `value` có thể là một `List<Integer>`, và lỗi có thể chỉ xảy ra khi phần tử bị đọc như `String`. Nếu không có chứng cứ input contract, bỏ warning là nguy cơ giấu type-safety bug.

### 10.1. Giá trị suppression thường phụ thuộc rule engine

Ví dụ một bộ phân tích có thể dùng key `"unchecked"`, bộ khác dùng rule ID riêng hoặc annotation `@SuppressFBWarnings` của thư viện khác. Chỉ thêm `@SuppressWarnings("SQL_INJECTION")` không bảo đảm detector SQL injection nhận diện.

Trước khi dùng suppression:

- Xác minh **fully qualified annotation name**.
- Xác minh **rule ID / key** chính xác.
- Xác minh **scope inheritance** (method, class, package) theo tool/version.
- Xác minh suppression được ghi vào output **cùng với metadata có thể audit**.
- Thử **vi phạm thứ hai** trong phạm vi gần đó để xem ngoại lệ có che cảnh báo mới không.

### 10.2. Không dùng key “all” như giải pháp mặc định

```java
// MINH HỌA MẪU CẤU HÌNH RỦI RO; không khuyên sử dụng.
@SuppressWarnings("all")
class EntireModuleAdapter {
    // Những warning mới có thể bị che nếu analyzer hỗ trợ key/scope này.
}
```

Không có bảo đảm mọi công cụ Java hiểu `"all"` giống nhau. Nhưng nếu một tool có semantics “ẩn tất cả cảnh báo dưới class”, đây là lựa chọn **rất rộng** và phải được xem như thay đổi policy cấp module, không phải sửa một bug.

## 11. Java: dùng resource ownership để tránh suppress sai

Một cảnh báo resource leak có thể là **false positive** khi method mở resource rồi **bàn giao ownership** qua return:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

final class StreamFactory {
    // Hợp đồng: caller chịu trách nhiệm đóng stream trả về.
    static InputStream openForCaller(Path path) throws IOException {
        return Files.newInputStream(path);
    }
}
```

Nếu policy rõ ràng và caller được yêu cầu đóng, method không cần đóng resource trước return. Một checker thiếu summary ownership transfer có thể báo giả.

Sửa tốt theo thứ tự ưu tiên:

1. Bổ sung/hợp thức hóa **Javadoc/contract**.
2. Nếu tool hỗ trợ, bổ sung annotation hoặc summary ownership **đúng nghĩa**.
3. Kiểm tra caller thực sự đóng resource bằng `try-with-resources`.
4. Nếu tool vẫn báo, dùng suppression **đúng một logical finding**, có bằng chứng và hạn review.
5. **Không** exclude toàn bộ `io/**` hoặc tắt rule leak của cả repository.

### 11.1. Khi exception khiến warning là thật

```java
static int unsafeRead(java.nio.file.Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    int result = in.read(); // Có thể ném IOException.
    in.close();             // Bị bỏ qua trên đường exception.
    return result;
}
```

Ở đây có đường mở stream thành công nhưng `read()` ném trước `close()`. Nếu current method sở hữu resource, đó là đường vi phạm.

Sửa bằng:

```java
static int safeRead(java.nio.file.Path path) throws IOException {
    try (InputStream in = Files.newInputStream(path)) {
        return in.read();
    }
}
```

**Không** suppress warning này chỉ vì phương thức có dòng `in.close()` ở cuối: CFG có cạnh ngoại lệ bỏ qua dòng ấy. Việc giữ rule leak hoạt động trên những phương thức khác chính là mục đích của ngoại lệ hẹp.

## 12. Dùng file ngoại lệ có cấu trúc thay cho wildcard mơ hồ

Một hệ thống quản trị exception có thể lưu metadata như sau:

```yaml
# MÔ HÌNH MINH HỌA; không phải schema mặc định của công cụ cụ thể.
exceptionId: SA-EXC-042
state: APPROVED
ruleId: RESOURCE_LEAK
project: shop
module: billing
sourceSet: main
symbol: com.acme.billing.InvoiceDao.fetch
logicalFinding: "resource-owner-return-at-specific-callsite"
codeContextHash: "reviewed-context-fingerprint"
reasonType: VERIFIED_FALSE_POSITIVE
reason: "Method transfers ownership to caller; contract and callers reviewed."
evidence: "review artifact or issue URL"
owner: "billing-code-owner"
approvedBy: "security-and-quality-reviewer"
createdAt: "2026-12-14"
reviewBy: "2027-01-31"
affectedToolVersion: "example-analyzer-v1"
onCodeChange: RECHECK
```

Thông tin ở trên cần được lưu theo **quy trình nội bộ của nhóm**, không chép nguyên sang file cấu hình công cụ nếu tool không hỗ trợ schema ấy. Các field quan trọng là:

| Field | Chức năng |
|---|---|
| `exceptionId` | Theo dõi một quyết định độc lập |
| `ruleId` | Không che rule khác |
| `module / symbol / location` | Giới hạn vùng mã |
| `logicalFinding / fingerprint` | Không chấp nhận nhầm lỗi mới cùng file |
| `reason / evidence` | Bằng chứng kỹ thuật và quyết định |
| `owner / approvedBy` | Trách nhiệm và kiểm soát quyền duyệt |
| `createdAt / reviewBy` | Không bỏ quên ngoại lệ vô hạn |
| `toolVersion / ruleset` | Biết khi nào model đã đổi |
| `onCodeChange` | Xác định khi nào cần tái thẩm định |

Một số đội có thể áp dụng ngoại lệ theo **finding fingerprint từ báo cáo chuẩn** và giữ metadata quản trị ở issue tracker. Điều quan trọng là mối liên hệ tới finding và lý do **có thể kiểm toán**.

### 12.1. Không đưa bí mật vào hồ sơ ngoại lệ

Trace security có thể chứa đường dẫn, cấu trúc endpoint hoặc dữ liệu nhạy cảm. Lưu đủ để review nhưng **không đưa access token, secret, thông tin khách hàng thật** vào comment suppression hoặc report công khai. Dùng ID, tài liệu truy cập có kiểm soát và ví dụ đã làm sạch dữ liệu.

## 13. Đặt giới hạn thời gian và điều kiện hết hiệu lực

Một waiver hợp lý thường nên có:

- **Ngày xem lại/hết hạn** dựa trên policy của tổ chức.
- **Owner hiện tại** chịu trách nhiệm đóng hoặc gia hạn.
- **Điều kiện invalidation** khi code, rule, tool, dependency, model hoặc scope thay đổi.
- **Biện pháp giảm thiểu tạm thời** và tình trạng thực hiện.
- **Quy trình xử lý khi hết hạn**: cảnh báo, yêu cầu review hoặc fail gate theo chính sách.

Ví dụ một ngoại lệ chấp nhận rủi ro bảo mật trong một release chỉ nên tiếp tục nếu điều kiện chấp nhận **vẫn đúng**. Khi module bắt đầu nhận input trực tiếp từ Internet, rủi ro có thể tăng đáng kể dù vị trí code chưa đổi.

### 13.1. Thời hạn và provenance không giống nhau

Một ngoại lệ còn hạn đến tháng sau nhưng đã **mất phù hợp với code** sau refactor không nên vẫn được áp dụng. Tương tự, một fingerprint còn match nhưng người duyệt đã rời nhóm và không còn owner chịu trách nhiệm là tín hiệu cần tái thẩm định.

Nên kiểm tra:

```text
exception.state == APPROVED
AND current_date <= review_deadline
AND logical_finding_identity_matches
AND code_and_rule_assumptions_still_valid
AND responsible_owner_exists
```

Đây là **điều kiện chính sách minh họa**, không phải luật bắt buộc của mọi công cụ. Trong một số tổ chức, `reviewBy` là hạn xem lại chứ không tự là ngày hard-expire; cần ghi rõ semantics.

## 14. Một finding cũ sửa xong thì ngoại lệ phải đi đâu?

Khi finding gốc không còn, baseline entry/waiver không nên tiếp tục vô thời hạn theo một vùng file rộng.

### 14.1. Trường hợp bình thường

```text
Before:
  F1 exists.
  Exception E1 approves F1 only.

After code fix:
  F1 is no longer detected.
  F2 appears in same class and same rule.
```

Quy tắc mong muốn:

- `E1` chuyển sang `NO_LONGER_APPLICABLE / CLOSED` sau khi xác minh `F1` thực sự đã sửa.
- `F2` là **NEW**, phải được review.
- Không dùng “E1 áp dụng cho class này” để tự động ẩn `F2`.

### 14.2. Kiểm tra “resolved” có thực sự resolved không

Một finding biến mất vì:

1. Code đã được sửa.
2. Rule bị tắt.
3. File bị exclude.
4. Tool/parser/classpath lỗi.
5. Finding bị suppression/filter mới.
6. Fingerprint bị thay đổi sau refactor.
7. Báo cáo đang đọc artifact cũ hoặc khác commit.

Chỉ trường hợp thứ nhất (sau khi chứng minh điều kiện) cho phép kết luận **resolved by code change**. Các trường hợp còn lại cần nhãn khác hoặc trạng thái **INCOMPLETE**.

## 15. Mẫu policy: không cho suppression wildcard trên vùng trọng yếu

Một tổ chức có thể áp dụng nguyên tắc khác nhau theo loại code:

| Nhóm code/rule | Chính sách gợi ý | Lý do |
|---|---|---|
| Authentication/authorization | Không chấp nhận suppress theo toàn package cho rule bảo mật | Mỗi vi phạm mới có tác động lớn |
| SQL/command/path injection | Bắt buộc triage từng logical finding; waiver phải có security approval | Tránh che đường source-to-sink mới |
| Resource/lock lifecycle | Ưu tiên fix và ownership contract; waiver hẹp | Ngoại lệ có thể bỏ qua exceptional path mới |
| Generated source style | Có thể miễn trừ rule style trong phạm vi generator xác định | Giảm nhiễu không liên quan runtime behavior |
| Legacy production | Baseline từng finding, thêm hạn xử lý và regression check | Vẫn chạy production; không được coi là “ngoài bảo vệ” |
| Test fixture | Cho phép ngoại lệ rule phù hợp theo source set | Không dùng tên file `Test` làm bằng chứng tự động |
| Mã vendor/library | Dùng scope và quy trình SCA phù hợp | Không áp suy luận static analyzer Java cho mọi artifact ngoài phạm vi |

Bảng là **định hướng thiết kế**, không phải chính sách cứng cho mọi đội. Quan trọng là mức độ kiểm soát tương ứng **rủi ro thật của phần mã**.

### 15.1. Đặc biệt thận trọng với tên thư mục

`legacy`, `generated`, `migration` hay `internal` chỉ là **tên**. Chúng không chứng minh code không thể được gọi lúc runtime, không xử lý dữ liệu nhạy cảm hoặc không có rule hữu ích.

Nếu muốn loại trừ:

- Xác định file/class cụ thể nằm trong artifact phát hành không.
- Kiểm tra entry points, callback, dependency injection hoặc reflection.
- Xem rule nào đang áp dụng và biện pháp thay thế.
- Đối chiếu danh sách file bị mất coverage sau cấu hình.
- Xem lại khi build/source set thay đổi.

## 16. Kiểm tra ngoại lệ có che vi phạm mới bằng sentinel regression test

**Sentinel** là một trường hợp thử được tạo có chủ đích để chứng minh rằng **rule vẫn còn phát hiện được vi phạm mới trong phạm vi cần bảo vệ**.

Một thử nghiệm an toàn trong sandbox/test branch:

1. Chọn một rule đã biết có thể phát hiện một mẫu lỗi đơn giản.
2. Tạo **fixture F_old** khớp chính xác ngoại lệ đã duyệt.
3. Tạo **fixture F_new** với **một vi phạm mới cùng rule**, đặt trong cùng file/package hoặc ở ngay sát phạm vi ngoại lệ.
4. Chạy analyzer với cấu hình thật, đúng source set/classpath.
5. Xác nhận `F_old` được đánh dấu **accepted/suppressed theo policy**.
6. Xác nhận `F_new` vẫn xuất hiện là **NEW** và có thể bị gate chặn.
7. Xóa fixture khỏi artifact production; lưu test hoặc kết quả kiểm chứng config.
8. Nếu F_new bị ẩn, **ngoại lệ chưa đủ hẹp** hoặc matcher/fingerprint sai.

### 16.1. Ví dụ phân biệt hai finding trong một file

```java
final class ExampleWithTwoProblems {
    static int oldReviewedCase(String original) {
        // Giả định case này được xét theo một hợp đồng bên ngoài cụ thể.
        return original.length();
    }

    static int newlyIntroducedCase(String possiblyNull) {
        return possiblyNull.length(); // Vi phạm mới cần được phát hiện.
    }
}
```

Đây là **fixture kiểm thử cách phân loại finding**, không phải code an toàn cho production. Trong một môi trường thực, `oldReviewedCase` chỉ nên có exemption khi có bằng chứng hợp lệ về input contract. `newlyIntroducedCase` nhận input có thể null thì phải được phân tích độc lập.

Nếu ngoại lệ đặt ở cấp class theo rule `NULL_DEREFERENCE`, **cả hai** warning có thể bị ẩn. Nếu ngoại lệ gắn đúng **logical finding của oldReviewedCase**, warning của `newlyIntroducedCase` phải còn.

### 16.2. Sentinel phải kiểm tra cả engine và gate

Nếu `F_new` không xuất hiện, có nhiều khả năng:

- Rule đã bị tắt.
- File fixture không thuộc source set hoặc classpath.
- Parser không đọc được syntax.
- Analyzer timeout hoặc không hoàn tất.
- Report filter đã ẩn warning.
- Baseline matcher nhận nhầm case mới.
- Fixture không thực sự vi phạm hợp đồng mà rule kiểm tra.

Vì thế test cần xác nhận **fixture được phát hiện, phân tích thành công, rule đã chạy, raw finding có/không và trạng thái gate**. Chỉ dựa vào dashboard trống là chưa đủ.

## 17. Diff ngoại lệ: một thay đổi cấu hình cần được review như thay đổi code

Một PR sửa `exclusions.yml` hoặc thêm `@SuppressWarnings` có thể làm **giảm độ bao phủ bảo vệ** dù không đổi logic runtime.

Reviewer nên hỏi:

1. Ngoại lệ thêm/sửa/xóa cái gì và **tại sao**?
2. Nó ảnh hưởng rule nào, file/method nào và bao nhiêu finding?
3. Có finding mới nào bị ẩn do thay đổi này không?
4. Có code chạy production, auth, payment, DB, resource hoặc locking trong vùng ảnh hưởng không?
5. Có thể thu hẹp scope từ module xuống file/method/finding không?
6. Có chứng cứ false positive hoặc quyết định chấp nhận rủi ro không?
7. Có owner, người duyệt, thời hạn và điều kiện invalidation không?
8. Có sentinel để chứng minh finding mới vẫn được thấy không?
9. Report so sánh có cùng commit, analyzer, rule set và classpath không?
10. Nếu rule/tool thay đổi, ngoại lệ có phải được xem lại không?

### 17.1. So sánh tập ảnh hưởng trước/sau

Một phép diff nên cho ra:

```text
New exception entries:                2
Expanded exception scopes:            1
Exceptions expired/removed:           3
Existing findings newly suppressed:   4
New logical findings now hidden:      1  <-- BLOCKER
Rules disabled:                       0
Required units unexpectedly excluded: 0
Analysis status:                COMPLETE
```

Dù một PR “giảm 4 cảnh báo cũ”, nếu đồng thời **che một finding mới chưa được duyệt**, đó là vấn đề cần xử lý. Đánh giá không nên chỉ dựa trên tổng finding cuối.

## 18. Chỉ số đo chất lượng chính sách ngoại lệ

Không chỉ đếm số warning hiển thị; cần đo:

| Chỉ số | Mục đích |
|---|---|
| **Raw findings** | Biết quy mô kết quả detector trước khi lọc |
| **Accepted logical findings** | Biết số rủi ro/lỗi được duyệt |
| **New unsuppressed findings** | Xem những vấn đề cần xử lý ở PR hiện tại |
| **New findings accidentally suppressed** | Phát hiện ngoại lệ quá rộng |
| **Suppression scope size** | Theo dõi file/method/rule bị ảnh hưởng |
| **Expired exceptions** | Xác định quyết định không được xem lại |
| **Exceptions without owner/evidence** | Kiểm tra chất lượng quản trị |
| **Time-to-remediate** | Theo dõi thời gian tìm và sửa vấn đề |
| **False positive rate trên mẫu đã review** | Biết độ nhiễu, không suy ra từ tổng suppression |
| **Required analysis coverage** | Bảo đảm không biến skip/timeout thành “đã chấp nhận” |

### 18.1. Một tỷ lệ có thể gây hiểu nhầm

Giả sử:

```text
Raw findings:       100
Displayed findings:   5
```

Không thể suy ra “95% false positive”. Trong 95 finding không hiển thị có thể có:

- Finding đúng nhưng đã baseline.
- Finding được chấp nhận rủi ro tạm thời.
- Finding sai thật và có suppression.
- Finding bị ẩn bởi filter sai.
- Finding bị baseline nhận nhầm.
- Finding thuộc rule khác bị không báo do scope/trạng thái.

**Tỷ lệ false positive** cần dựa vào **nhãn đã thẩm định**, không phải số được suppress.

## 19. Ma trận đánh giá tình huống waiver đúng và sai

| Tình huống | Đánh giá | Lý do |
|---|---|---|
| Suppress đúng một warning nullness đã chứng minh false positive | Có thể hợp lệ | Bằng chứng guard/path được lưu, scope hẹp |
| Suppress mọi rule ở class chứa một warning style | Quá rộng | Che các lỗi không liên quan về sau |
| Baseline từng finding cũ và vẫn bắt finding mới | Hợp lý theo policy | Không tự coi nợ cũ là sạch |
| Baseline theo `(rule, file)`, không đếm occurrence | Rủi ro | Vi phạm mới cùng file có thể bị nhận là cũ |
| Exclude toàn bộ `security/**` | Rất rủi ro | Không kiểm tra mã ở ranh giới bảo mật |
| Miễn style rule cho generated files do generator được kiểm soát | Có thể phù hợp | Phạm vi/rule hẹp và có biện pháp bù |
| Tắt SQL injection rule toàn dự án vì nhiều FP | Không phù hợp làm “fix” | Mất khả năng phát hiện lỗi thật mới |
| Waiver còn hạn nhưng call graph/contract đã đổi | Phải review lại | Bằng chứng cũ có thể không hợp lệ |
| Finding không còn vì analyzer bị skip | Không thể coi resolved | Thiếu kết quả phân tích |
| Finding mới nằm cạnh finding có waiver cũ | Vẫn cần triage | Waiver cũ không bao phủ lỗi mới |

Một cảnh báo có thể **không được tool tự phân biệt** theo các trạng thái này. Hệ thống quản trị cần xây **vết ghép evidence và policy** riêng, không chỉ dựa vào report rút gọn.

## 20. CI quality gate: không để ngoại lệ thay thế bằng chứng phân tích

Một quality gate đáng tin cần kiểm tra theo thứ tự:

```text
       [Commit + policy config]
                 |
                 v
     [Expected scope / rule inventory]
                 |
                 v
      [Analyzer đã chạy và hoàn tất?]
             /            \
           không           có
            |              |
       INCOMPLETE      [Raw findings]
                           |
                           v
               [Match approved exceptions]
                           |
                           v
             [Có case match mơ hồ/quá rộng?]
                  /                 \
                 có                không
                  |                   |
             REVIEW/BLOCK       [Unaccepted new]
                                      |
                             Có vi phạm policy?
                               /          \
                              có          không
                               |             |
                              FAIL          PASS
```

### 20.1. Giả mã minh họa

```text
function evaluate(run, expected, exceptions, policy):
    if not run.started:
        return INCOMPLETE("Analyzer not run")

    if not run.reportCurrentOrValid:
        return INCOMPLETE("Missing, stale or invalid report")

    if not run.successfulUnitsCover(expected.requiredUnitsAndRules):
        return INCOMPLETE("Missing required analysis")

    if run.hasRequiredRuleTimeoutOrError:
        return INCOMPLETE("Timeout or analysis error")

    for exception in exceptions:
        if not approvedAndCurrent(exception):
            return FAIL_OR_REVIEW("Invalid or expired exception")

        if exception.scopeTooBroadForEvidence:
            return FAIL_OR_REVIEW("Exception scope requires narrowing")

    for finding in run.rawFindings:
        matches = approvedExceptionsMatchingLogicalFinding(finding)
        if matches.ambiguous:
            return REVIEW_REQUIRED("Ambiguous baseline/suppression match")

        if matches.empty and finding.exceedsPolicyThreshold:
            return FAIL("New or unaccepted policy finding")

    return PASS("Complete scan; only explicitly approved findings remain")
```

Đây là **giả mã thiết kế**, không phải API được cung cấp sẵn bởi SpotBugs, PMD, Checkstyle, Error Prone hoặc CI platform. Một số công cụ không xuất raw findings khi suppression đã áp dụng ở source; khi đó cần **phương pháp bổ sung** để kiểm toán phần bị ẩn, như kiểm tra cấu hình, chạy chế độ audit phù hợp hoặc sentinel trên môi trường test.

### 20.2. FAIL và INCOMPLETE cần phân biệt

- **FAIL:** có vi phạm đã phát hiện hoặc exception trái chính sách.
- **INCOMPLETE:** không đủ bằng chứng rằng phần mã/rule bắt buộc được kiểm tra.
- **PASS:** kiểm tra hoàn tất và đáp ứng chính sách hiện hành.

Nếu vừa có finding nghiêm trọng vừa có timeout, báo cáo nên giữ **cả hai cờ** thay vì xóa finding hoặc biến thành PASS. Một tổ chức có thể cho tiếp tục theo ngoại lệ vận hành có duyệt, nhưng không được gọi phần phân tích chưa hoàn tất là clean.

## 21. Rủi ro khi task, filter và baseline không đồng bộ giữa IDE, build, CI

Một patch thêm suppression có thể cho kết quả khác nhau:

| Môi trường | Có thể xảy ra | Cần xác minh |
|---|---|---|
| **IDE** | IDE hiểu `@SuppressWarnings`, cảnh báo biến mất | Inspection profile/rule ID có trùng CI không? |
| **Local build** | Compiler/analyzer chạy trên source set nhất định | Task có thực sự được gọi và xử lý đúng file không? |
| **CI** | Filter báo cáo hoặc baseline riêng | Có ẩn finding mới do matcher quá rộng không? |
| **Bytecode analyzer** | Chỉ thấy class/JAR đã compile | Annotation có được giữ/đọc theo tool không? |
| **Multi-module build** | Module mới không được gắn task analyzer | Inventory kỳ vọng có khớp source/class thực tế không? |

### 21.1. Ví dụ Gradle và Maven

Đối với Gradle, một dự án có thể chạy:

```bash
./gradlew --no-daemon check
```

Đối với Maven:

```bash
mvn -B -ntp verify
```

Hai lệnh **chỉ thực thi những task/goal đã được cấu hình vào lifecycle**. Không được kết luận mọi rule đã chạy chỉ vì build `SUCCESS`. Nếu báo cáo còn finding suppressed, phải xem filter, plugin và module tương ứng.

Một bytecode analyzer cần nhận **classfile mới**: nếu code vừa sửa nhưng pipeline tái sử dụng JAR cũ, ngoại lệ có thể vẫn khớp sai hoặc finding thật bị đánh giá lệch.

### 21.2. Cấu hình suppress không thay đổi raw bug state

Một annotation hoặc baseline là **quyết định báo cáo/kiểm soát** theo tool; nó không tự sửa exception path, heap alias, call graph hoặc taint propagation. Nếu một method mở `InputStream` và bỏ close ở đường `IOException`, resource leak vẫn là khả năng runtime dù dashboard không hiển thị warning.

Đây là lý do cần review **nguyên nhân** bên cạnh config.

## 22. Thay đổi quy mô lớn cần kiểm tra hồi quy chính sách

Khi migrate repository hoặc nâng tool, nhóm có thể phải tái tạo baseline. Đây là thời điểm dễ vô tình tạo ngoại lệ quá rộng.

Quy trình đề xuất:

1. **Chốt report cũ** cùng commit, tool version, ruleset, scope, fingerprint.
2. **Chạy analyzer mới trên cùng commit** và đảm bảo hoàn tất.
3. Ghép logical findings theo rule/trace/symbol, đánh dấu **moved/renamed/ambiguous**.
4. Phân loại chênh lệch do detector thay đổi, do cấu hình mới hay do code khác.
5. Xác minh từng waiver có còn dựa trên **bằng chứng hợp lệ**.
6. Không “baseline tất cả finding hiện tại” một cách tự động nếu như vậy có thể **hợp thức hóa vi phạm mới chưa review**.
7. Kiểm tra sentinel để những finding mới sau migrate vẫn xuất hiện.
8. Lưu quyết định duyệt, owner và thời hạn.

### 22.1. Cạm bẫy “regenerate baseline until CI green”

Một script có thể đọc mọi warning hiện tại rồi ghi tất cả thành baseline mới. Khi dùng vô điều kiện, nó biến policy “không có finding mới” thành “mọi finding hiện có đều được chấp nhận”.

Cần phân biệt:

```text
Initial baseline generation:
    Thẩm định từng tập finding và người chịu trách nhiệm.

Baseline refresh:
    Chỉ cập nhật fingerprint/move được chứng minh;
    finding mới cần review độc lập.
```

Không nên cho một job tự sửa baseline rồi tự quyết định PASS trong cùng PR nếu không có cơ chế phê duyệt tách biệt.

## 23. Chiến lược xử lý false positive không che bug mới

Thay vì suppress theo package hoặc tắt rule, có thể:

1. **Chứng minh đường nguy hiểm bất khả thi:** phân tích guard, CFG, exception, state/alias.
2. **Cải thiện hợp đồng API:** dùng annotation nullable/non-null hoặc ownership transfer khi thực sự đúng.
3. **Bổ sung model/summary:** giúp analyzer hiểu sanitizer, validator, wrapper hoặc callee.
4. **Làm nhỏ vùng suppression:** ưu tiên logical finding; nếu tool chỉ hỗ trợ method scope, thêm cơ chế audit/owner/expiry.
5. **Deduplicate warning:** nhóm nhiều trace của cùng bug gốc mà không làm mất tín hiệu bug khác.
6. **Tách hiển thị và gate:** giảm nhiễu trong IDE nhưng vẫn giữ báo cáo đầy đủ cho CI/security review.
7. **Theo dõi nợ kỹ thuật:** baseline có hạn và số lượng thay vì ẩn mãi mãi.
8. **Đánh giá rule-specific:** nếu rule kém chính xác ở một API, giải quyết nhóm case đó mà không giảm toàn dự án.

Một rule không còn hữu ích có thể cần **thay chính sách hoặc cấu hình**, nhưng phải dựa vào **bộ mẫu có nhãn, trade-off false positive/false negative và tác động bảo mật**, không chỉ cảm giác “cảnh báo quá nhiều”.

## 24. Tình huống tổng hợp: hai lần “0 new” nhưng mức rủi ro khác nhau

Giả sử repository Java có `120` class production, chính sách yêu cầu quét tất cả.

### 24.1. Trạng thái A — baseline hẹp, quét đầy đủ

```text
Expected classes:                120
Analyzed successfully:          120
Known accepted logical findings:  8
New raw findings:                 0
Unexpected skips/timeouts:        0
Final gate:                     PASS (under approved debt policy)
```

Ý nghĩa: không có finding mới vượt policy trong phạm vi đã kiểm tra. Vẫn còn `8` finding đã chấp nhận; câu “không có lỗi” là không chính xác.

### 24.2. Trạng thái B — exclusion rộng và matcher sai

```text
Expected classes:                120
Analyzed successfully:           90
Excluded unexpectedly:           30
Known accepted entries:           8
New raw findings in 90 classes:    0
Potential new violations in 30:  UNKNOWN
Dashboard:                  "0 new"
Correct status:          INCOMPLETE
```

Tuy hai dashboard đều hiển thị “0 new”, **trạng thái B không đạt** vì `30` class bắt buộc chưa được phân tích. Nếu class chứa lỗi mới nằm trong 30 class ấy, baseline hẹp cũng không cứu được việc thiếu coverage.

### 24.3. Trạng thái C — quét đầy đủ nhưng baseline quá rộng

```text
Expected classes:                120
Analyzed successfully:          120
Raw findings:                     11
Previously approved findings:      8
Actually new findings:             3
New findings shown after filter:   0
Dashboard:                  "0 new"
Correct status:      FAIL/REVIEW REQUIRED
```

Ở trạng thái C, vấn đề nằm ở **ghép/suppress finding sai**, không phải coverage. Bản sửa phải thu hẹp matcher, phân loại ba finding mới và giữ raw evidence. Đây là hai lớp kiểm soát khác nhau:

- **Coverage gate** bảo đảm code/rule được phân tích.
- **Exception integrity gate** bảo đảm chỉ những logical finding đã duyệt mới bị bỏ qua.

## 25. Bài tập tự kiểm tra

### Bài 1 — Nhận diện ngoại lệ quá rộng

Một rule resource leak báo một finding trong `legacy/FileHelper.java`. Developer thêm exclude `**/legacy/**` và CI xanh. Vì sao đây là ngoại lệ quá rộng? Nêu hai nhóm lỗi mới có thể bị che.

### Bài 2 — Mới hay cũ?

Baseline có một finding `SQL_INJECTION` tại `ReportDao.queryByName`. PR thêm một phương thức `queryByRegion` cũng nối dữ liệu ngoài vào SQL. Baseline matcher chỉ dùng `(rule_id,file_path)`. Đây là finding mới hay finding đã chấp nhận? Vì sao matcher sai?

### Bài 3 — Suppression và lỗi runtime

Một class có `@SuppressWarnings("all")`, analyzer ngừng báo possible NPE. Chương trình có tự tránh `NullPointerException` khi input null không? Điều gì cần kiểm tra về semantics của annotation?

### Bài 4 — False positive có bằng chứng

```java
if (value == null) {
    return;
}
value.length();
```

Giả sử `value` là local variable không bị gán lại. Hãy giải thích vì sao warning NPE tại `length()` là false positive theo đường đi, và đề xuất scope ngoại lệ hợp lý nếu tool vẫn báo.

### Bài 5 — Field và callback

```java
if (holder.name == null) {
    return;
}
callback.run();
holder.name.length();
```

Vì sao không được áp dụng lập luận ở bài 4 mà không kiểm tra thêm? Nếu tool báo NPE, cần điều tra điều gì?

### Bài 6 — Baseline đã cũ

Một finding được sửa trong commit hiện tại, nhưng entry ngoại lệ cho method vẫn tồn tại và suppress một warning mới khác ở cùng vị trí. Nên xử lý thế nào?

### Bài 7 — Hạn review

Một waiver có owner và lý do nhưng đã qua `reviewBy`. Có thể mặc định coi tiếp tục hợp lệ không? Cần phân biệt review deadline và hard expiration như thế nào?

### Bài 8 — Đo số liệu

Một scan có `50` raw finding, trong đó `30` được chấp nhận đúng theo baseline, `5` bị suppress mà không có bằng chứng, `15` còn hiển thị. Có thể kết luận tỷ lệ false positive là `35/50` không? Vì sao?

### Bài 9 — Sentinel

Bạn chấp nhận một finding resource leak cũ trong class `OldReader`. Hãy mô tả thử nghiệm xác minh rằng một leak **mới** trong method khác cùng class vẫn được báo.

### Bài 10 — Quét không hoàn tất

Một module chứa mã auth bị skip do task analyzer không được gắn vào `check`. CI báo `0 new findings`. Quality gate cần quyết định gì và cần những bằng chứng nào trước khi công nhận scan hợp lệ?

### Bài 11 — Ownership transfer

Một factory trả `InputStream` cho caller và Javadoc nói caller phải đóng. Tool báo leak tại return. Cần kiểm tra những bằng chứng gì trước khi tạo suppression? Vì sao không nên disable rule trên toàn module?

### Bài 12 — Quyết định PR

Một PR tăng phạm vi suppression từ đúng method sang cả package vì “rule noisy”. Có 2 finding mới trong package bị ẩn. Bạn là reviewer: cần yêu cầu thay đổi gì trước khi chấp nhận?

### Bài 13 — Hai lớp gate

Giải thích khác nhau giữa **coverage gate** và **exception integrity gate** trong ví dụ phần 24. Tại sao cả hai đều cần?

### Bài 14 — Thiết kế metadata

Thiết kế hồ sơ exception tối thiểu cho một finding `NULL_DEREFERENCE` đã được chứng minh false positive. Liệt kê ít nhất sáu field và vai trò.

### Gợi ý đáp án

- **Bài 1:** Exclude toàn `legacy` loại mọi rule/file tương lai, không chỉ leak cũ; có thể che SQL injection, NPE, lỗi đóng tài nguyên, bug phân quyền.
- **Bài 2:** `queryByRegion` là **finding mới**, dù cùng rule/file. Matcher chỉ `(rule,file)` không phân biệt logical location/trace và có thể gộp nhầm.
- **Bài 3:** Không. Annotation chỉ ảnh hưởng warning theo compiler/analyzer hỗ trợ; không sửa dữ liệu runtime. Phải kiểm tra key `"all"` và scope theo tool/version.
- **Bài 4:** Nhánh tới `length()` chỉ xảy ra khi local `value != null`, không gán lại nên receiver non-null. Ưu tiên sửa model; nếu suppress, áp cho đúng rule/finding với chứng cứ.
- **Bài 5:** `holder.name` là field có thể bị callback sửa qua alias hoặc luồng khác; phải xem call graph, side effects, concurrency và việc đọc field lần hai.
- **Bài 6:** Xác minh finding cũ resolved, đóng ngoại lệ cũ; warning mới phải triage độc lập, không kế thừa chấp thuận.
- **Bài 7:** Không. Cần xác định policy: hạn xem lại có thể yêu cầu re-approval, còn hard expiration có thể tự vô hiệu hóa waiver; thiếu quyết định mới thì không mặc định tiếp tục hợp lệ.
- **Bài 8:** Không. `30` accepted có thể là bug thật; `5` chưa có bằng chứng. False positive rate phải dựa trên nhãn đã adjudicate, không phải số warning bị ẩn.
- **Bài 9:** Tạo fixture chứa leak mới khác method trong sandbox, chạy cùng analyzer/ruleset, xác nhận raw finding mới có và gate báo vi phạm; ngoại lệ cũ chỉ match logical finding được duyệt.
- **Bài 10:** `INCOMPLETE`; xác minh task, module/source set, file/class inventory, rule execution, report provenance và không có skip ngoài dự kiến.
- **Bài 11:** Kiểm tra hợp đồng ownership, return path, caller close qua try-with-resources, summary/alias của tool. Suppress riêng logical finding nếu xác nhận false positive; giữ rule trên module để tìm leak khác.
- **Bài 12:** Yêu cầu thu hẹp về finding/method, bổ sung bằng chứng, owner, ngày review, diff tác động và sentinel; hai finding mới phải được review, không ẩn mặc định.
- **Bài 13:** Coverage gate chứng minh đơn vị/rule bắt buộc đã chạy; exception integrity gate chứng minh chỉ finding đã duyệt được chấp nhận. Đủ coverage nhưng filter sai vẫn che bug mới; filter đúng nhưng thiếu scope vẫn bỏ sót code.
- **Bài 14:** `exceptionId, ruleId, logicalFinding/fingerprint, module/symbol, reason/evidence, owner, approvedBy, reviewBy, toolVersion, onCodeChange`; mỗi field hỗ trợ định danh, kiểm toán hoặc tái thẩm định.

## 26. Checklist review ngoại lệ trước khi merge

- [ ] Ngoại lệ có **lý do kỹ thuật hoặc quyết định chấp nhận rủi ro rõ ràng**.
- [ ] Đã phân biệt **false positive**, **accepted true risk** và **unknown**.
- [ ] Rule ID và **logical finding** được định danh đủ hẹp.
- [ ] Không dùng wildcard `all`, rule-wide hoặc package-wide nếu chỉ cần miễn một case.
- [ ] Có **owner, người phê duyệt, ngày xem lại/hết hạn** và cách xử lý khi code thay đổi.
- [ ] Có bằng chứng CFG, data flow, alias, summary hoặc ownership theo loại rule.
- [ ] Không có **vi phạm mới** cùng rule/file/method bị nhận nhầm vào baseline cũ.
- [ ] Có diff **raw findings / displayed findings / newly accepted / new unaccepted**.
- [ ] Test sentinel xác minh finding mới trong vùng gần ngoại lệ **vẫn hiện**.
- [ ] Đã kiểm tra package/file glob, nguồn đầu vào, source set, bytecode và build task.
- [ ] Không có timeout, parse error, skipped module/rule làm báo cáo thiếu.
- [ ] IDE, build và CI dùng phiên bản/analyzer/ruleset có semantics suppression được hiểu rõ.
- [ ] Không sửa baseline tự động theo cách hợp thức hóa mọi warning mà không review.
- [ ] Exception cũ được đóng hoặc review lại khi finding đã sửa, đổi vị trí hoặc đổi hợp đồng.
- [ ] Các rule bảo mật trọng yếu vẫn được áp dụng tại entry point và sink quan trọng.
- [ ] Có kế hoạch loại bỏ, thu hẹp hoặc kiểm tra định kỳ những waiver rộng đã tồn tại.

## 27. Tổng kết

**Ngoại lệ quá rộng là một khoản nợ kiểm soát**: nó không chỉ bỏ qua finding đã biết mà còn có thể **che các vi phạm chưa tồn tại tại thời điểm duyệt**. Trong phân tích tĩnh Java, nguy cơ xuất hiện qua annotation suppression ở cấp class, filter theo wildcard, baseline fingerprint yếu, rule disabled, excluded paths và cấu hình build không đầy đủ.

Một chính sách tốt cần hai bất biến: **mọi đơn vị/rule bắt buộc phải được phân tích đầy đủ**, và **chỉ đúng logical finding đã được phê duyệt mới được chấp nhận ngoại lệ**. Bất kỳ warning mới nào — kể cả cùng file, cùng method hoặc cùng rule — đều cần được phân loại và review độc lập khi nằm ngoài lý do chấp thuận cũ.

Muốn giảm false positive mà không mất khả năng phát hiện bug mới, hãy **sửa nguyên nhân, cải thiện model/contract, dùng ngoại lệ hẹp có bằng chứng, kiểm tra sentinel và kiểm toán chênh lệch raw–displayed findings**. Sau đó buộc IDE, build và CI xác minh trạng thái hoàn tất, provenance và chất lượng baseline. **Đích đến không phải bảng cảnh báo trống, mà là quá trình kiểm tra vẫn nhìn thấy rủi ro mới ngay cả khi dự án đang mang những ngoại lệ cũ.**
