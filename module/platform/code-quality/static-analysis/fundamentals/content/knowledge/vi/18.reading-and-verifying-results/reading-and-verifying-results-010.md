# Ghi nhận kết luận cùng bằng chứng đủ để người khác kiểm tra

## Mục tiêu học tập

Một cảnh báo phân tích tĩnh chỉ thực sự hữu ích trong nhóm phát triển khi người khác có thể hiểu **đã kết luận điều gì, dựa trên bằng chứng nào và kết luận đó đúng trong phạm vi nào**. Câu “đã kiểm tra, không có lỗi” thiếu thông tin về thuộc tính, phiên bản mã, cấu hình công cụ và độ bao phủ. Câu “false positive vì đã validate” cũng chưa đủ: cần chỉ ra điều kiện validation nào, bảo vệ giá trị nào và có áp dụng trên mọi đường tới điểm bị cảnh báo hay không.

Bài thuộc chương **Đọc và xác minh kết quả** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Kiến thức được áp dụng khi đọc cảnh báo Java từ phân tích mã nguồn/bytecode, phân tích luồng điều khiển và dữ liệu, diễn giải trừu tượng, thực thi ký hiệu, rule bảo mật, cũng như khi đưa công cụ vào IDE, Maven/Gradle và CI.

Sau bài học, bạn có thể:

- Viết một **kết luận có phạm vi** thay vì nhãn chung chung “PASS/FAIL”.
- Chọn và lưu **bằng chứng tối thiểu nhưng đủ** cho lỗi xác nhận được, cảnh báo tiềm năng, false positive và kết quả chưa xác định.
- Ghi dấu **phiên bản source, tool/rule, build, cấu hình, JDK, dependency và giả định môi trường** để người khác tái kiểm tra.
- Phân biệt **dấu vết mà analyzer báo** với **đường chạy có thể tái hiện trên JVM thực tế**.
- Dùng ví dụ Java, kiểm thử hồi quy và kết quả phân tích để giải thích một finding mà không suy diễn quá mức.
- Đọc một báo cáo SARIF đơn giản và biết thông tin nào phải bổ sung khi chuẩn hóa dữ liệu.
- Viết ghi chú triage ngắn, cụ thể, có thể dùng trong pull request, ticket hoặc báo cáo CI.

Bài tập trung vào **tính kiểm chứng được của kết luận**, không phải vào việc chạy một tool cụ thể. Các kết quả công cụ trong ví dụ đều được ghi rõ là **minh họa**, không phải kết quả quét dự án thực.

## 1. Vì sao “công cụ báo” chưa phải một kết luận hoàn chỉnh?

Giả sử một analyzer hiển thị:

```text
Possible null dereference
OrderService.java:42
```

Thông tin này chưa cho biết:

- Dòng 42 thuộc **commit, nhánh và module** nào?
- Giá trị có thể `null` bắt nguồn từ **tham số, field hay giá trị trả về** nào?
- Cảnh báo dựa trên CFG/luồng dữ liệu, hợp đồng annotation hay một quy tắc pattern đơn giản?
- Đã xét những caller nào? Có entrypoint khác mà phân tích chưa đi qua không?
- Có điều kiện guard nào analyzer không hiểu không?
- Tool và rule phiên bản nào, chạy với cấu hình và JDK nào?
- Đã có test tái hiện trên runtime thật chưa?
- Đây là **lỗi đã xác nhận**, **cảnh báo cần điều tra**, hay **mô hình quá rộng**?

Khi thiếu các thông tin đó, hai người có thể hiểu cùng một cảnh báo theo hai cách khác nhau và đưa ra quyết định sửa/suppress trái ngược.

### 1.1. Kết luận là một phát biểu có thể bác bỏ hoặc xác nhận

Thay vì:

> “NPE đã được xử lý.”

Hãy ghi:

> “Ở commit `abc1234`, trong phương thức `OrderService.formatOrder(String)`, với mọi đường tới lệnh gọi `trim()` trong phạm vi phương thức đã xét, tham chiếu `orderCode` khác `null` nhờ guard ở đầu phương thức. Cảnh báo của rule `NULL_DEREFERENCE` được phân loại là false positive **trong phạm vi này**; cần kiểm tra lại nếu guard hoặc luồng gọi thay đổi.”

Đây là **mẫu câu minh họa**; commit và rule ID phải được thay bằng dữ liệu thực khi ghi báo cáo. Phát biểu có thuộc tính, phạm vi, điều kiện và lý do. Người review có thể kiểm tra guard, đường đi và những thay đổi về sau.

### 1.2. Ba cấp độ bằng chứng

| Cấp | Có gì? | Có thể kết luận gì? |
| --- | --- | --- |
| **Tín hiệu** | Rule báo tại một dòng hoặc mẫu AST/bytecode | Có điều đáng nghi cần xem xét |
| **Lập luận có căn cứ** | Đường dữ liệu, tiền điều kiện, trạng thái, source/sink, mô hình và giới hạn | Có thể giải thích vì sao lỗi khả thi hoặc bất khả thi **trong scope** |
| **Xác nhận thực nghiệm/chứng minh** | Test tái hiện; hoặc chứng minh đầy đủ theo mô hình và giả định; hoặc cả hai | Có bằng chứng mạnh cho một thuộc tính cụ thể, không mặc định cho toàn chương trình |

Một **test tái hiện** chứng minh tồn tại ít nhất một đường chạy có hành vi đó trong môi trường test. Nó không chứng minh mọi đường đều có lỗi. Một **chứng minh UNSAT** chỉ loại trừ điều kiện vi phạm của công thức đã giải; phải xét độ bao phủ và độ trung thực của mô hình trước khi nâng kết luận.

## 2. Cấu trúc của một kết luận kiểm chứng được

Một hồ sơ kết quả nên trả lời sáu câu hỏi:

1. **What:** thuộc tính, rule hoặc yêu cầu nào đang được đánh giá?
2. **Where:** vị trí source, phương thức, module, entrypoint, call path nào?
3. **Under what conditions:** điều kiện đầu vào, giả định, môi trường và phạm vi nào?
4. **How:** dùng tool, phương pháp, cấu hình và phiên bản gì?
5. **Evidence:** đường đi, dữ liệu đầu vào, testcase, log, công thức hay bất biến nào hỗ trợ?
6. **Decision:** đã xác nhận, false positive, chưa kết luận hay chấp nhận rủi ro; ai quyết định và cần làm gì tiếp?

### 2.1. Hồ sơ finding tối thiểu

```text
FINDING_ID:
PROPERTY_OR_RULE:
SOURCE_REVISION:
LOCATION_AND_SYMBOL:
TOOL_AND_RULE_VERSION:
ANALYSIS_CONFIGURATION:
CLAIM:
SCOPE:
ASSUMPTIONS:
EVIDENCE:
LIMITATIONS:
DISPOSITION:
REVIEWER_AND_DATE:
FOLLOW_UP:
```

Không cần mọi trường thành một biểu mẫu dài trên mỗi dòng comment; tùy hệ thống, một số thông tin có thể được liên kết tới build manifest hoặc báo cáo CI. Điều quan trọng là **có thể truy xuất** được thông tin khi người khác kiểm tra.

### 2.2. Tách kết luận khỏi bằng chứng

```text
CLAIM:
  Có đường thực thi khiến method divide(12, 0)
  ném ArithmeticException.

EVIDENCE:
  Code guard chỉ từ chối count < 0.
  Test JUnit với count = 0 xác nhận ArithmeticException.
  Entry point và precondition đã được xem xét.

LIMITATION:
  Test này xác nhận một đầu vào cụ thể.
  Chưa đánh giá đúng kết quả chia cho mọi count khác 0.
```

Kết luận là **điều muốn khẳng định**. Bằng chứng là **vì sao người khác có thể tin hoặc kiểm tra lại**. Giới hạn là **những gì bằng chứng chưa nói tới**.

### 2.3. Đặt độ tin cậy đúng vị trí

Một số công cụ cung cấp *confidence*, *certainty* hoặc *severity*. Những trường này không đồng nghĩa:

- **Severity:** hậu quả có thể nghiêm trọng tới đâu nếu vấn đề xảy ra.
- **Confidence:** mức tin của công cụ/nhóm vào một phát hiện, tùy định nghĩa.
- **Exploitability:** điều kiện để tác nhân khai thác được một vấn đề bảo mật.
- **Proof strength:** loại chứng cứ và phạm vi mà kết luận được chứng minh.

Một cảnh báo severity cao vẫn có thể là false positive; một lỗi severity thấp vẫn có thể tái hiện chắc chắn. Hồ sơ triage cần ghi đúng ý nghĩa từng trường.

## 3. Định danh mã và công cụ: để người khác mở đúng phiên bản

“Dòng 42” không phải định danh ổn định. Khi thêm import, formatter hoặc refactor, số dòng thay đổi. Muốn một người khác tái kiểm tra phải lưu **phiên bản nguồn** và **vị trí ngữ nghĩa**.

| Loại metadata | Thông tin nên lưu | Tại sao cần? |
| --- | --- | --- |
| Source revision | Commit hash hoặc revision bất biến | Tránh xem nhầm source đã thay đổi |
| Repository/module | Tên repo, module, source set | Xác định đường dẫn tương đối đúng |
| Vị trí | Đường dẫn source, dòng, phương thức/lớp, symbol | Tìm chính xác lệnh và vùng liên quan |
| Analyzer | Tên tool và phiên bản | Rule, heuristic và mô hình thay đổi qua phiên bản |
| Rule | Rule ID, cấu hình và tài liệu tương ứng | Phân biệt loại lỗi và điều kiện phát hiện |
| Runtime/toolchain | JDK, compiler, build system | Bytecode và semantics phụ thuộc toolchain |
| Dependencies | Lockfile, BOM, dependency tree hoặc artifact manifest | Phiên bản thư viện ảnh hưởng call graph/model |
| Build invocation | Command/task/CI job và profile | Biết phân tích đã thật sự chạy |
| Phạm vi quét | Module, source set, exclusions, generated code | Tránh coi kết quả một phần là toàn hệ thống |
| Resource limits | Timeout, heap, call depth, loop bound | Phân biệt hoàn tất và phân tích bị cắt |
| Output | Raw report, log, exit status, fingerprint | Cho phép đối chiếu và điều tra |

### 3.1. Phân biệt đường dẫn và dấu vết bền vững

```text
Location:
  module: order-service
  path: src/main/java/example/OrderService.java
  symbol: example.OrderService#totalFor(int,int)
  line_at_revision: 42

Source:
  revision: <full commit SHA of analyzed source>
  working_tree: clean / dirty (if relevant)
```

Dùng **đường dẫn tương đối theo repository** trong báo cáo để có thể mở trên máy khác. Nếu workspace chứa thay đổi chưa commit, phải ghi nhận trạng thái này hoặc tạo artifact nguồn tương ứng; chỉ lưu commit cũ sẽ không tái hiện đúng kết quả.

### 3.2. Có log không có nghĩa có khả năng tái lập

Một log như:

```text
Analyze complete: 0 issues
```

chưa đủ nếu không biết quét những module nào, có rule gì, có lỗi tải classpath không, và tool có chạy trên revision hiện tại không. Bằng chứng tốt thường gồm **log + cấu hình + revision + trạng thái hoàn tất**.

Nếu source bị sinh từ annotation processor hoặc bytecode instrumented, phải ghi artifact/cấu hình tạo mã. Cùng source nhưng khác processor hoặc dependency có thể cho mã thực tế khác.

## 4. Đường đi và giả định: bằng chứng phải đủ để kiểm tra trạng thái

Một finding luồng dữ liệu thường cần ít nhất:

- **Nguồn giá trị:** tham số, field, return từ callee, HTTP source, database hoặc file.
- **Các phép truyền:** gán, biến đổi, null check, sanitize, alias, tham số và return.
- **Điểm sử dụng:** dereference, phép chia, SQL sink, file access hoặc method call.
- **Điều kiện nhánh:** guard nào được yêu cầu để tới điểm lỗi.
- **Giả định:** annotation, tiền điều kiện, cấu hình framework, kiểu dữ liệu và thư viện.
- **Trạng thái tại sink:** ví dụ mẫu số có thể 0, receiver có thể null, chuỗi còn tainted.

### 4.1. Trace không chỉ là một danh sách dòng

```mermaid
flowchart TD
    A["Entrypoint nhận count"] --> B{"count < 0?"}
    B -->|"Có"| X["Ném IllegalArgumentException"]
    B -->|"Không: count >= 0"| C["Tới return total / count"]
    C --> D["Điều kiện lỗi: count == 0"]
    D --> E["Truy vấn count >= 0 AND count == 0"]
    E --> F["SAT: count = 0"]
    F --> G["Test xác nhận ArithmeticException"]
```

Một trace có ích nêu rõ **điều kiện đường đi**, không chỉ “dữ liệu từ tham số đến phép chia”. Nếu không biết nhánh nào được chọn, người review không thể phân biệt lỗi thật với tổ hợp trạng thái do analyzer gộp quá rộng.

### 4.2. Phân biệt ba loại đường đi

| Đường đi | Ý nghĩa | Có đủ kết luận runtime không? |
| --- | --- | --- |
| **Đường analyzer báo** | Đường được mô hình hóa là có thể xảy ra | Chưa chắc, vì mô hình có thể xấp xỉ |
| **Đường symbolic có model SAT** | Có nghiệm cho công thức đường đi | Cần kiểm tra mô hình Java/thư viện và input hợp lệ |
| **Đường runtime đã tái hiện** | Đã quan sát được hành vi trên một cấu hình và input cụ thể | Có bằng chứng thực nghiệm cho trường hợp đó |

Một phương pháp làm việc hiệu quả là lưu **tất cả các tầng** khi có: trace từ analyzer, điều kiện/mô hình, và test tái hiện. Không có một tầng không làm vô hiệu tầng khác, nhưng phải nói rõ giới hạn bằng chứng còn thiếu.

## 5. Ví dụ xuyên suốt: cảnh báo chia cho 0 trong Java

Mã ban đầu:

```java
final class OrderMath {
    static int averageUnits(int totalUnits, int packageCount) {
        if (packageCount < 0) {
            throw new IllegalArgumentException("negative packageCount");
        }
        return totalUnits / packageCount;
    }
}
```

Giả sử một analyzer báo “possible division by zero” tại lệnh `return`. Ta muốn ghi nhận một hồ sơ mà người khác có thể xác minh.

### 5.1. Phân tích điều kiện lỗi

Đặt giá trị đầu vào là `T` và `C`:

```text
Nhánh tới phép chia: C >= 0
Điều kiện lỗi:        C == 0
Truy vấn:             (C >= 0) AND (C == 0)
Một nghiệm:          C = 0
```

Điều kiện là SAT theo số nguyên Java; giá trị `T` có thể tùy ý. Từ đó suy ra **ứng viên phản ví dụ**: `averageUnits(12, 0)`.

### 5.2. Kiểm thử xác nhận

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

final class OrderMathTest {
    @Test
    void zeroPackagesCausesArithmeticException() {
        assertThrows(ArithmeticException.class,
                () -> OrderMath.averageUnits(12, 0));
    }
}
```

Đây là test **tái hiện lỗi của phiên bản ban đầu**. Khi sửa code, test nên được chuyển sang kiểm tra hành vi mong muốn, không duy trì kỳ vọng ArithmeticException như một tính năng.

Trong báo cáo phải phân biệt:

- **Quan sát:** test nhận `ArithmeticException` với `packageCount = 0`.
- **Giải thích:** guard chỉ loại `packageCount < 0`, nên đường zero tới được phép chia.
- **Phạm vi:** phương thức và cách gọi đã xét; không khẳng định toàn bộ phép chia của ứng dụng có lỗi.

### 5.3. Sửa và tạo bằng chứng hồi quy

```java
final class OrderMath {
    static int averageUnits(int totalUnits, int packageCount) {
        if (packageCount <= 0) {
            throw new IllegalArgumentException(
                    "packageCount must be positive");
        }
        return totalUnits / packageCount;
    }
}
```

Test sau khi sửa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

final class OrderMathTest {
    @Test
    void rejectsZeroPackages() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderMath.averageUnits(12, 0));
    }

    @Test
    void computesValidAverage() {
        assertEquals(4, OrderMath.averageUnits(12, 3));
    }
}
```

Ở đường tới phép chia mới, điều kiện `C > 0`. Khi xét lỗi chia cho 0:

```text
(C > 0) AND (C == 0) = UNSAT
```

Như vậy có **lập luận tĩnh** rằng mẫu số không bằng 0 tại lệnh chia trong phạm vi này, và **test hồi quy** về hành vi zero. Hai loại bằng chứng bổ sung cho nhau.

### 5.4. Ghi chú finding đầy đủ hơn

```text
Finding: ORDER-DIV-001                    [ví dụ]
Property: Không chia cho 0 tại averageUnits
Code revision: <commit trước sửa>
Location: OrderMath#averageUnits(int,int), return expression
Analyzer: <tên + phiên bản + rule ID thực tế>
Initial status: Confirmed issue

Path condition: packageCount >= 0
Bad condition:  packageCount == 0
Witness input:  totalUnits = 12, packageCount = 0
Runtime evidence: OrderMathTest.zeroPackagesCausesArithmeticException

Fix revision: <commit sau sửa>
Changed guard: packageCount <= 0
Regression: rejectsZeroPackages; computesValidAverage
Post-fix reasoning: packageCount > 0 AND packageCount == 0 is UNSAT

Scope:
  Lệnh chia của phương thức này theo ngữ nghĩa int Java.
Excluded:
  Không chứng minh chính sách làm tròn hoặc tính đúng nghiệp vụ
  của phép chia nguyên.
```

Không nên tự điền một rule ID, commit SHA hoặc kết quả CI không có thật; để placeholder rõ ràng trong mẫu, rồi thay bằng dữ liệu từ môi trường đã chạy.

## 6. False positive: ghi bằng chứng bác bỏ một cảnh báo

Không phải mọi cảnh báo đều được xác nhận. Xét:

```java
static int safeRatio(boolean flag) {
    int divisor = flag ? -1 : 1;
    return 100 / divisor;
}
```

Tập mẫu số thực là `{-1, 1}`, không có 0. Nhưng một analyzer miền khoảng có thể gộp hai nhánh thành `[-1, 1]` và báo “possible division by zero”.

### 6.1. Viết lý do bác bỏ có thể kiểm tra

**Ghi chú quá yếu:**

> “False positive; đã xử lý.”

**Ghi chú tốt hơn:**

```text
Classification: False positive under current code and scope
Property: Possible zero divisor at safeRatio() return
Evidence:
  flag=true  => divisor=-1
  flag=false => divisor=1
  No other assignment to divisor before return
  Therefore divisor ∈ {-1, 1}, so divisor != 0 at the division.
Possible analyzer limitation:
  Join in interval domain yields [-1, 1], containing spurious zero.
Scope:
  Exact method body and Java conditional expression shown.
Recheck trigger:
  Any change to divisor assignment, branches or data source.
```

Lập luận này **chỉ ra trạng thái nào analyzer có thể đang xấp xỉ quá rộng**. Người review có thể đọc hai nhánh và đối chiếu.

### 6.2. Không gọi false positive chỉ vì “không tái hiện được”

Không tái hiện được một cảnh báo có thể do:

- Chưa chọn đúng đầu vào hoặc profile.
- Dữ liệu khó xuất hiện trong test nhưng có trong production.
- Đường lỗi phụ thuộc tương tranh, thứ tự callback hoặc môi trường.
- Mock khác implementation thật.
- Analyzer đưa ra đường bất khả thi **hoặc** test thiếu độ bao phủ.

Do đó, **không tái hiện được** là một quan sát, còn **false positive** là một kết luận cần lý do loại trừ trường hợp lỗi trong scope.

### 6.3. Xử lý suppression

Nếu phải suppress, nên ghi:

- Rule cụ thể và phạm vi nhỏ nhất.
- Giải thích ngắn gọn về bất biến hoặc điều kiện loại trừ.
- Link tới ticket/test/review chứa bằng chứng.
- Điều kiện phải mở lại khi code hoặc model thay đổi.

Suppression làm giảm cảnh báo trong báo cáo nhưng **không làm hành vi runtime an toàn hơn**. Không tắt toàn bộ rule vì một finding đã được xác nhận là false positive.

## 7. Cảnh báo bảo mật: cần bằng chứng về source, sink và khả năng khai thác

Xét code:

```java
String user = request.getParameter("user");
String sql = "SELECT id FROM accounts WHERE username='" + user + "'";

try (Statement statement = connection.createStatement();
     ResultSet rows = statement.executeQuery(sql)) {
    // Xử lý kết quả.
}
```

Một analyzer có thể báo đường dữ liệu:

```text
HTTP parameter "user"
    → variable user
    → SQL string concatenation
    → Statement.executeQuery(sql)
```

**Đường truyền là bằng chứng đáng chú ý**, nhưng bản báo cáo cần làm rõ:

- Ai có thể gửi request? Có authentication/authorization không?
- Giá trị đầu vào có bị thay đổi hoặc giới hạn bởi validation không?
- Sink có thực sự dùng `Statement` với chuỗi ghép không?
- Có wrapper hoặc library model bị bỏ sót không?
- Đường này tồn tại trên production profile hay chỉ test?
- Cấu hình database và đặc quyền có ảnh hưởng mức tác động ra sao?

### 7.1. Chứng cứ cho bản sửa

Thay nối chuỗi bằng parameter:

```java
String user = request.getParameter("user");
String sql = "SELECT id FROM accounts WHERE username = ?";

try (PreparedStatement statement =
             connection.prepareStatement(sql)) {
    statement.setString(1, user);

    try (ResultSet rows = statement.executeQuery()) {
        // Xử lý kết quả.
    }
}
```

Bằng chứng kiểm tra lại nên cho thấy **cấu trúc truy vấn cố định** và **giá trị được bind riêng**. Có thể dùng integration test với database cô lập, test repository có khả năng quan sát cách bind tham số, và phân tích tĩnh chạy lại.

Không nên tuyên bố “không còn mọi loại SQL injection” chỉ từ một phép sửa nếu ứng dụng còn các câu truy vấn khác hoặc vẫn dựng identifier động từ đầu vào.

### 7.2. Bằng chứng không nên chứa thông tin nhạy cảm

Khi lưu trace, model hoặc input:

- Tránh đưa access token, cookie thật, mật khẩu, private key, dữ liệu khách hàng hoặc connection string chứa secret vào ticket/log.
- Thay bằng giá trị giả hoặc redaction có phương pháp.
- Nếu test dùng dữ liệu nhạy cảm trong môi trường được phép, lưu bằng chứng theo kiểm soát truy cập và chính sách lưu trữ phù hợp.
- Giữ đủ cấu trúc để người khác hiểu đường lỗi, nhưng không phát tán dữ liệu riêng tư.

Một trace bị redacted cần ghi rõ **trường nào đã được che** để người kiểm tra không tưởng mọi giá trị đều đã được cung cấp nguyên văn.

## 8. Các trạng thái kết luận cần được phân biệt

Không nên dùng một boolean “valid/invalid” cho mọi kết quả phân tích tĩnh. Có thể dùng các nhóm:

| Trạng thái | Ý nghĩa | Bằng chứng cần có |
| --- | --- | --- |
| **Confirmed issue** | Có vi phạm thuộc tính xác nhận được | Đường khả thi, đầu vào/runtime test hoặc chứng cứ chắc chắn tương đương |
| **Potential issue** | Có đường đáng ngờ nhưng còn giả định chưa xác nhận | Trace, điều kiện chưa rõ và việc cần kiểm tra |
| **False positive** | Cảnh báo không tương ứng vi phạm trong scope đã xác nhận | Lập luận path infeasible hoặc defense đúng context |
| **Inconclusive** | Phân tích/điều tra chưa cho kết luận | Timeout, thiếu mô hình, thiếu dữ liệu, giới hạn độ sâu |
| **Fixed and verified** | Mã đã sửa và bằng chứng sau sửa phù hợp | Commit sửa, regression test, rerun analyzer và scope |
| **Accepted risk** | Nguy cơ còn nhưng được người có thẩm quyền chấp nhận theo quy trình | Chủ sở hữu, lý do, thời hạn, biện pháp bù đắp và ngày xem lại |

**Accepted risk không phải false positive.** Một lỗi thật được tạm chấp nhận vì lý do ưu tiên/rủi ro không trở thành lỗi giả. **Fixed** cũng không đồng nghĩa **verified** nếu chưa có bằng chứng chạy lại hoặc kiểm tra tương đương.

### 8.1. Chưa xác định khác với an toàn

Nếu solver trả `UNKNOWN` do timeout hoặc symbolic executor không duyệt hết vòng lặp, ghi:

```text
Status: INCONCLUSIVE
Reason: solver timeout / incomplete path exploration
Analyzed scope: up to configured bound
Not established: absence or presence of violations on unexplored paths
Next evidence: rerun with larger budget, invariant, focused review or test
```

Không được chuyển `UNKNOWN` thành `UNSAT`, và không coi “không phát sinh finding” sau một lần timeout là bằng chứng không có lỗi.

### 8.2. SAT và UNSAT phải gắn với công thức cụ thể

Với truy vấn `PC ∧ bad`:

- **SAT:** có nghiệm trong mô hình, có thể tạo ứng viên phản ví dụ.
- **UNSAT:** không có nghiệm vi phạm trong công thức và ngữ nghĩa đã mã hóa.
- **UNKNOWN:** solver chưa kết luận.

Nếu công cụ đã giải mọi truy vấn **được gửi** nhưng còn các đường chưa khám phá, không thể dùng một tập kết quả UNSAT để khẳng định thuộc tính đúng cho toàn bộ chương trình.

## 9. Cần lưu bằng chứng gì ở từng loại finding?

| Loại vấn đề | Bằng chứng cốt lõi | Giới hạn phải nêu |
| --- | --- | --- |
| **Null dereference** | Giá trị đầu vào, nguồn nullness, guard, đường tới dereference, test | Interprocedural call, annotation được tin, alias |
| **Division by zero** | Path condition, mẫu số, input mẫu, test hoặc chứng minh UNSAT | Java `int`/`long` semantics, nhánh chưa xét |
| **Resource leak** | Vị trí acquire, owner, các đường return/throw, close/transfer | Exceptional CFG, alias, wrapper và API contract |
| **SQL injection** | Source, propagation, SQL sink, parameterization/validation, quyền DB | Attacker control, runtime config, library models |
| **XSS** | Source, output sink và HTML/attribute/JS context, encoder | Template configuration, decode và chuyển context |
| **Path traversal** | Input path, root policy, canonical/real path, symlink assumptions | TOCTOU, quyền file và filesystem semantics |
| **SSRF** | Input URL, destination allowlist, redirect, DNS/IP, egress | DNS rebinding, network profile, proxy |
| **Equals/hashCode** | Hai đối tượng bằng nhau, hash, loại collection và key state | Mutable fields, inheritance, generated methods |
| **Comparator** | Bộ đôi/bộ ba giá trị phá luật hoặc overflow biên | Miền giá trị, tie-breaker và equality semantics |
| **Concurrency** | Thread schedule/trace, shared state, synchronization | Khó tái hiện; scheduler và Java Memory Model |

Mục tiêu không phải lưu thật nhiều dữ liệu, mà là đủ để **một người độc lập tái tạo được lập luận hoặc trường hợp lỗi** trong phạm vi đã nói.

## 10. Một ví dụ từ luồng dữ liệu liên phương thức

```java
final class FileService {
    static String readName(Map<String, String> metadata) {
        return normalize(metadata.get("name"));
    }

    private static String normalize(String raw) {
        return raw.trim();
    }
}
```

Một analyzer có thể báo NPE ở `raw.trim()`. Cần lần theo:

```text
metadata.get("name")
    → raw argument of normalize(...)
    → raw.trim()
```

Nhưng điều gì làm `Map.get` trả null? Hai trường hợp ít nhất:

1. Map **không chứa key** `"name"`.
2. Map chứa key nhưng ánh xạ tới `null` (nếu implementation cho phép).

Khi kiểm tra:

- `metadata` có thể `null` không? Nếu có, NPE còn có thể xảy ra sớm hơn.
- API caller có hợp đồng bảo đảm key luôn tồn tại và giá trị non-null không?
- Hợp đồng ấy được code kiểm tra, annotation tin tưởng hay chỉ là lời nói?
- Map có thể bị thay đổi bởi thread khác hoặc alias giữa lúc đọc không?
- Những entrypoint nào gọi `readName`?

### 10.1. Test tái hiện tối thiểu

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.Map;
import org.junit.jupiter.api.Test;

final class FileServiceTest {
    @Test
    void missingNameCausesNpeInOriginalCode() {
        assertThrows(NullPointerException.class,
                () -> FileService.readName(Map.of()));
    }
}
```

Đây là **bằng chứng runtime cho một trường hợp thiếu key** của bản ban đầu. Không nên suy luận rằng `FileService` luôn ném NPE; với map có `"name"` khác null, đường chạy có thể hoàn thành.

### 10.2. Sửa theo hợp đồng nghiệp vụ

Nếu tên thiếu là dữ liệu không hợp lệ:

```java
final class FileService {
    static String readName(Map<String, String> metadata) {
        Objects.requireNonNull(metadata, "metadata");
        String raw = metadata.get("name");
        if (raw == null) {
            throw new IllegalArgumentException("Missing name");
        }
        return raw.trim();
    }
}
```

Sau sửa, test nên kiểm tra `IllegalArgumentException` và giá trị hợp lệ. Nếu yêu cầu nghiệp vụ cho phép tên thiếu, phương án trả giá trị mặc định hoặc `Optional` có thể phù hợp hơn; **triage không tự quyết định hợp đồng API**.

### 10.3. Summary liên phương thức chưa chắc đủ

Nếu analyzer chỉ thấy `normalize(String)` với tham số có thể null, nó có thể cảnh báo. Nếu caller bảo đảm non-null trước lời gọi, tool cần thấy ràng buộc đó qua ranh giới phương thức. Một báo cáo nên cho biết tool phân tích **call site cụ thể** hay chỉ dùng summary chung; nếu summary quá rộng, cảnh báo có thể là false positive trên một call site nhưng đúng trên call site khác.

## 11. Kiểm tra một chứng minh “không thể xảy ra lỗi”

Khi nhóm muốn đóng finding bằng lập luận **không có đường lỗi**, người review nên kiểm tra:

1. Đặc tả `bad` có bao phủ **đúng loại lỗi** đang thảo luận không?
2. Miền đầu vào có thực sự phản ánh dữ liệu được chấp nhận không?
3. Mọi đường tới điểm sử dụng đã được xét chưa, gồm exception, callback và recursion nếu liên quan?
4. Phép tính số học có đúng ngữ nghĩa Java như bit-vector 32/64-bit, overflow và chia nguyên không?
5. Alias, heap, thư viện và virtual dispatch có được mô hình hóa đủ không?
6. Solver có trả `UNSAT` cho truy vấn cần thiết và executor có bao phủ đủ không?
7. Có giới hạn nào làm kết luận chỉ đúng tới `k` lần lặp hoặc một call depth cụ thể không?
8. Kết quả có phụ thuộc annotation/thư viện được tin mà chưa kiểm chứng không?

### 11.1. Ví dụ overflow làm thay đổi kết luận

```java
static boolean positiveAfterIncrement(int x) {
    int y = x + 1;
    return y > 0;
}
```

Nếu phân tích dùng số nguyên toán học vô hạn, có thể kết luận `x >= 0 ⇒ y > 0`. Nhưng với `x = Integer.MAX_VALUE`, phép cộng `int` Java tràn thành `Integer.MIN_VALUE` và trả `false`.

Một hồ sơ bằng chứng phải ghi rõ **semantics**. Không được dùng kết quả từ mô hình số nguyên không giới hạn để tuyên bố tính chất cho mọi `int` Java nếu phép tràn ảnh hưởng thuộc tính.

### 11.2. Proof obligation khác với test assertion

Một unit test:

```java
assertTrue(positiveAfterIncrement(0));
```

chỉ xác nhận một giá trị. Truy vấn kiểm chứng tổng quát phải xét `x` trên **toàn miền đầu vào đã định** hoặc bằng một lập luận hợp lệ. Mẫu `x = Integer.MAX_VALUE` là phản ví dụ đủ để bác bỏ phát biểu “với mọi x >= 0”.

## 12. Lưu test hồi quy cùng liên kết tới finding

Một finding được đánh dấu `FIXED_AND_VERIFIED` nên có:

- Commit chứa thay đổi.
- Test trước/sau hoặc test hồi quy ở vị trí ổn định.
- Câu lệnh build/test đã chạy và trạng thái thực tế.
- Kết quả rerun analyzer trên **cùng scope và phiên bản** hoặc giải thích sự khác biệt.
- Mô tả tác động phụ thuộc: đổi guard, đổi hợp đồng API, đổi exception hay thay kết quả đầu ra?
- Review xác nhận không chỉ “ẩn” cảnh báo bằng suppression.

### 12.1. Kiểm tra trước và sau phải cùng một câu hỏi

Ví dụ trước sửa, `averageUnits(12, 0)` ném `ArithmeticException`. Sau sửa, `averageUnits(12, 0)` ném `IllegalArgumentException`. Bằng chứng cần nói rằng:

- Thuộc tính **“không chia cho 0 tại lệnh chia”** đã được xử lý.
- Hợp đồng **“count phải dương”** hiện được enforce.
- Hành vi cho đầu vào `0` thay đổi theo chủ ý.
- Chưa chứng minh tính đúng của mọi phép tính nghiệp vụ khác.

Không nên ghi “0 vulnerabilities” khi chỉ xác minh một rule và một method.

### 12.2. Hạn chế của snapshot và test environment

Test có thể chạy với mock repository, in-memory database hoặc một cấu hình khác production. Nếu bug phụ thuộc driver, concurrency, proxy hay thư viện native, test không tái hiện được **chưa đủ** để loại trừ.

Ghi môi trường:

```text
Test environment:
  JDK: <observed version>
  OS: <observed OS/version if relevant>
  DB/driver: <test version or mock>
  Config profile: <test profile>
  Command: <exact invoked command>
  Result: <observed pass/fail and relevant excerpt>
```

Tránh suy đoán giá trị version. Phải lấy từ môi trường đã chạy khi ghi hồ sơ thật.

## 13. Gắn kết quả với SARIF mà không xem SARIF là chứng minh

**SARIF** (*Static Analysis Results Interchange Format*) là định dạng JSON chuẩn hóa việc trao đổi kết quả phân tích. Nó giúp báo cáo máy đọc được thông tin như tool, rule, message, location, code flow và fingerprint tùy cấu hình.

Một mẫu **SARIF 2.1.0 minh họa**:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "version": "1.0",
          "rules": [
            {
              "id": "DIV_ZERO",
              "shortDescription": {
                "text": "Possible division by zero"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "DIV_ZERO",
          "message": {
            "text": "packageCount may be zero at division"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderMath.java"
                },
                "region": {
                  "startLine": 7
                }
              }
            }
          ]
        }
      ]
    }
  ]
}
```

Đây là dữ liệu **minh họa**, không phải báo cáo đã sinh từ một tool thật. Các giá trị `ExampleAnalyzer`, `DIV_ZERO` và dòng 7 chỉ có ý nghĩa trong ví dụ.

### 13.1. SARIF có gì và chưa có gì?

| Thành phần | SARIF có thể chứa | Cần bổ sung khi review |
| --- | --- | --- |
| Tool và rule | Tên, version, rule ID, thông điệp | Cấu hình, plugin, scope và giới hạn |
| Location | File/region, logical location | Commit chính xác, working tree, symbol |
| Flow | Code flows/thread flows tùy tool | Điều kiện nhánh và tính khả thi |
| Fingerprint | Partial fingerprints tùy tool | Chính sách đối chiếu finding qua refactor |
| Severity-like metadata | Level/rule properties tùy tool | Phân biệt mức độ và bằng chứng thực tế |
| Result | Thông tin cảnh báo | Phân loại triage, reviewer, test và quyết định |

**SARIF không tự chứng minh finding là thật.** Nó chỉ là định dạng để trao đổi các kết quả do tool cung cấp. Một file SARIF có thể thiếu code flow, không ghi đầy đủ precondition hoặc không nói liệu analyzer đã timeout.

### 13.2. Khi dùng fingerprint

Fingerprint giúp đối chiếu một finding khi số dòng thay đổi, nhưng:

- Không phải tool nào cũng cung cấp fingerprint ổn định.
- Rename/refactor có thể làm fingerprint thay đổi.
- Hai finding khác nhau có thể trở nên khó phân biệt nếu fingerprint quá thô.
- Không được dùng fingerprint thay cho commit, rule, đường và symbol khi điều tra sâu.

Muốn đo số finding mới/cũ qua các commit, phải xác minh **cách công cụ tạo và đối chiếu fingerprint**.

### 13.3. Không tự điền dữ liệu không có trong SARIF

Nếu report không chứa call path hoặc model input, người review nên ghi “not provided” rồi truy xuất log chi tiết hoặc tái phân tích, không tự đoán từ message. Định dạng chuẩn hóa giúp liên kết bằng chứng, nhưng **không tạo ra bằng chứng còn thiếu**.

## 14. Khi nào cần lưu đường trace theo từng bước?

Đối với luồng dữ liệu xuyên nhiều phương thức, một trace gọn có thể chứa:

```text
Step 1  HTTP parameter "name"                  [source]
Step 2  UserController.search(String)
Step 3  UserService.normalize(String)
Step 4  Repository.query(String)
Step 5  Statement.executeQuery(String)          [sink]
```

Nhưng một trace có giá trị kiểm chứng cao hơn cần bổ sung:

- Đường gọi nào giữa các bước là chắc chắn, đường nào chỉ **may-call**?
- Giá trị có bị biến đổi hay qua sanitizer không?
- Có branch guard nào bắt buộc?
- Source có thật sự do attacker kiểm soát?
- Sink có dùng chuỗi làm **SQL syntax** hay chỉ bind parameter?
- Phiên bản library wrapper có khớp model không?

### 14.1. Có thể chia thông tin thành ba lớp

```text
Lớp A — Provenance:
  Dữ liệu bắt đầu từ đâu và đi qua những biến/callee nào?

Lớp B — Feasibility:
  Những điều kiện nào phải đúng để tới từng bước?
  Chúng có đồng thời thỏa được không?

Lớp C — Semantics:
  Điểm cuối diễn giải dữ liệu như thế nào?
  Phòng vệ nào có hiệu lực trong context?
```

Nếu chỉ có lớp A, kết quả nên được gọi **đường truyền đáng ngờ**, chưa đủ để kết luận exploitability.

### 14.2. Bằng chứng quá dài cũng có vấn đề

Một trace hàng nghìn bước có thể khó review. Người viết báo cáo nên:

- Giữ raw trace của tool làm attachment/artifact có kiểm soát.
- Tóm tắt các bước quyết định: source, guard, transform, sanitizer, sink.
- Link vị trí code quan trọng và điều kiện tương ứng.
- Tránh copy nguyên log chứa dữ liệu nhạy cảm.
- Không cắt bỏ những bước có thể **lật ngược kết luận**, như guard hay sanitizer.

Mục tiêu là **khả năng kiểm tra**, không phải số dòng báo cáo càng nhiều càng tốt.

## 15. So sánh hai kết quả giữa các lần chạy

Một finding có thể biến mất sau khi:

- Sửa mã đúng.
- Đổi rule profile hoặc tắt analyzer.
- Đổi JDK/dependency làm đường gọi khác.
- Baseline/suppression thay đổi.
- Tool không hoàn tất hoặc module bị exclude.
- Source location/fingerprint thay đổi.
- Luồng dữ liệu được refactor khiến tool không theo kịp.

Vì vậy, **finding biến mất không đủ chứng minh lỗi được sửa**.

### 15.1. Ma trận so sánh

| Yếu tố | Trước | Sau | Câu hỏi |
| --- | --- | --- | --- |
| Source revision | Commit A | Commit B | Mã hoặc hợp đồng nào thay đổi? |
| Analyzer/version | Version X | Version X/Y | Rule semantics có đổi không? |
| Rule config | Rule bật | Rule bật? | Có bị tắt, exclude hay suppress? |
| Module coverage | Module M | Module M? | Vẫn phân tích cùng source set chứ? |
| Completion | Complete | Complete? | Có timeout hay lỗi classpath? |
| Finding | Present | Absent | Có thể do sửa hay do báo cáo thay đổi? |
| Regression test | Failing/reproducer | Passing expected behavior | Runtime xác nhận điều gì? |

Đối chiếu có căn cứ cần kiểm soát các biến không liên quan. Khi không giữ được cùng cấu hình, phải ghi rõ khác biệt và hạ mức mạnh của kết luận nếu cần.

### 15.2. Không cần mọi lần chạy giống hệt để học được điều gì đó

Nếu tool được nâng cấp, ta vẫn có thể xác nhận bản sửa bằng code review, test và analyzer mới. Nhưng **không nên quy toàn bộ sự biến mất của finding cho việc sửa mã** nếu rule đã thay đổi. Ghi rõ nguồn bằng chứng độc lập.

## 16. Viết một comment triage ngắn mà đủ bằng chứng

Một ghi chú dùng trong pull request nên tập trung:

1. **Kết luận và phạm vi:** cảnh báo nào, ở đâu, phân loại gì?
2. **Lý do:** đường đi và điều kiện quyết định.
3. **Bằng chứng:** test, code, công thức, tool report.
4. **Giới hạn:** trường hợp nào chưa xét.
5. **Hành động:** sửa, thêm test, suppress hẹp, mở ticket hoặc điều tra tiếp.

### 16.1. Ví dụ confirmed issue

> **Confirmed — division by zero tại `OrderMath.averageUnits`.** Guard hiện chỉ loại `packageCount < 0`, nên `packageCount = 0` tới phép chia. Test `zeroPackagesCausesArithmeticException` tái hiện `ArithmeticException`. Sửa guard thành `<= 0` và thêm test `rejectsZeroPackages`. Kết luận chỉ áp dụng cho phép chia này, chưa kiểm chứng quy tắc làm tròn nghiệp vụ.

### 16.2. Ví dụ false positive

> **False positive trong phương thức `safeRatio` hiện tại.** Mẫu số chỉ được gán `-1` hoặc `1` tùy `flag`; không có đường nào tạo 0. Phân tích khoảng có thể hợp nhánh thành `[-1, 1]`. Không suppress rule ở nơi khác; cần mở lại nếu phép gán hoặc call site thay đổi.

### 16.3. Ví dụ chưa kết luận

> **Inconclusive — taint path tới JDBC.** Analyzer cung cấp source-to-sink trace nhưng không mô hình hóa helper `QueryWrapper.bind`; chưa xác nhận tham số được bind hay ghép vào SQL. Cần xem implementation và thử nghiệm repository trong môi trường cô lập. Không phân loại false positive cho tới khi có bằng chứng về semantics của wrapper.

Những đoạn này có thể được đưa vào ticket với link tới source revision/test/log, thay vì chép toàn bộ log trong comment.

## 17. IDE, build và CI: chứng minh quá trình kiểm tra thật sự diễn ra

### 17.1. IDE là nơi điều tra, không phải nguồn bảo đảm duy nhất

IDE có thể hiển thị dataflow trace và quick fix, nhưng thông tin phụ thuộc inspection profile, workspace index, classpath, phiên bản plugin và mức hỗ trợ thư viện. Cần biết cảnh báo được tạo từ **mã hiện tại** hay một trạng thái index cũ.

Một cách làm hiệu quả:

- Mở chính xác file và method bị báo.
- Đi ngược trace tới nguồn giá trị và những guard liên quan.
- Đối chiếu code ở caller, callee và API contract.
- Ghi lại giả định nếu analyzer không hiểu một annotation hoặc framework.
- Dùng build/CI để có báo cáo có thể lưu trữ, không chỉ chụp màn hình IDE.

### 17.2. Maven và Gradle: lệnh build không tự nói có rule

Ví dụ Maven:

```bash
mvn -B clean verify
```

Lệnh này chạy những plugin/goal đã được cấu hình hoặc ràng buộc vào lifecycle. Nó **không tự động bật SpotBugs, PMD, SonarJava hoặc mọi dạng phân tích taint**. Với analyzer đọc bytecode, phải có class đã biên dịch; với source analyzer, có thể cần classpath/JDK phù hợp.

Một báo cáo đủ để kiểm tra lại cần ghi **plugin, version, configuration và lifecycle binding**. Nếu dự án dùng Gradle, ghi task thực tế đã chạy thay vì nói chung “Gradle passed”.

### 17.3. CI nên giữ artifact và trạng thái hoàn tất

Ví dụ cấu trúc thông tin một job:

```text
Job: static-analysis
Revision: <commit SHA>
JDK: <version>
Build: <exact command>
Analyzer: <name/version/rule profile>
Modules: <included list>
Status: COMPLETED / FAILED / INCOMPLETE
Results: <artifact reference>
Duration/resource limit: <if relevant>
```

Không trộn trạng thái **job succeeded** với **property proved**:

- Job succeeded chỉ nói quy trình hoàn tất theo exit policy.
- Analyzer không báo finding nghĩa là không tìm thấy theo rule/config/scope đó.
- Thuộc tính được chứng minh cần bằng chứng và phạm vi mạnh hơn.
- Timeout, classpath errors hoặc scanner không chạy phải hiển thị là **incomplete/error**, không âm thầm thành PASS.

### 17.4. Giữ chính sách redaction và thời hạn lưu

Kết quả quét đôi khi chứa đường nội bộ, hostname, payload thử nghiệm, tên khách hàng hoặc stack trace. Khi lưu artifact:

- Giới hạn truy cập cho nhóm có quyền.
- Loại bỏ secret và dữ liệu cá nhân không cần thiết.
- Giữ version/checksum hoặc đường dẫn artifact ổn định trong thời hạn review.
- Áp dụng chính sách retention của tổ chức.
- Nếu cần che dữ liệu, ghi rõ phần nào đã bị redacted.

Tính kiểm chứng được không yêu cầu phát tán log thô cho mọi người; nó yêu cầu **người được phép có thể truy xuất bằng chứng đủ dùng**.

## 18. Checklist kiểm tra chéo một hồ sơ finding

Người review độc lập có thể dùng checklist sau:

- [ ] Kết luận diễn đạt **một thuộc tính rõ ràng**, không phải “ứng dụng an toàn”.
- [ ] Có commit/revision và đường dẫn module đúng, kèm symbol và location.
- [ ] Có tên analyzer, version, rule ID và cấu hình quan trọng.
- [ ] Scope gồm entrypoint, path, source set và giả định môi trường liên quan.
- [ ] Source, phép truyền và sink được mô tả nếu là dataflow finding.
- [ ] Các guard và path condition quan trọng đã được kiểm tra.
- [ ] Không nhầm abstract path với đường chạy JVM đã tái hiện.
- [ ] SAT/UNSAT/UNKNOWN được diễn giải đúng theo truy vấn và độ bao phủ.
- [ ] Với false positive, có **chứng cứ loại trừ** chứ không chỉ “không tái hiện”.
- [ ] Với confirmed issue, có bằng chứng phù hợp như input/test hoặc lập luận không thể bác bỏ trong scope.
- [ ] Với fixed finding, có commit và regression test/rerun sau sửa.
- [ ] Với accepted risk, có owner, lý do, thời hạn và điều kiện review lại.
- [ ] Với inconclusive, nêu nguyên nhân và việc cần làm tiếp.
- [ ] Log và artifact không làm lộ secret hoặc dữ liệu không cần thiết.
- [ ] Kết luận ghi rõ **những gì chưa được kiểm tra**.

Checklist này không tự làm một proof trở nên sound; nó giúp ngăn thiếu chứng cứ và tạo cách review nhất quán.

## 19. Bài tập thực hành

### Bài 1 — Sửa một kết luận quá rộng

Một ticket ghi: “SpotBugs pass nên không có NPE.”

**Yêu cầu:** viết lại để người khác kiểm tra được, không tự bịa số liệu.

**Gợi ý đáp án:** “Ở commit [điền], job [điền] chạy SpotBugs [version] với rule/profile [điền] trên module [điền] và hoàn tất. Không ghi nhận finding NPE trong phạm vi đó. Kết quả không chứng minh mọi entrypoint/thư viện và mọi đường chạy đều không có NPE.” Cần đính kèm cấu hình và artifact thực.

### Bài 2 — Chọn bằng chứng cho chia cho 0

```java
static int ratio(int a, int b) {
    if (b < 0) {
        return 0;
    }
    return a / b;
}
```

**Yêu cầu:** nêu path condition, bad condition, một input chứng minh lỗi và cách ghi phạm vi.

**Gợi ý đáp án:** `PC = b >= 0`, `bad = b == 0`; chọn `a = 8, b = 0`. Test `assertThrows(ArithmeticException.class, () -> ratio(8, 0))` là bằng chứng một đường lỗi. Phạm vi là phép chia trong phương thức đã xét, không phải mọi phép tính của hệ thống.

### Bài 3 — Bằng chứng false positive

```java
int denominator = flag ? -1 : 1;
return 10 / denominator;
```

**Yêu cầu:** viết lập luận bác bỏ cảnh báo chia cho 0 trong đoạn này.

**Gợi ý đáp án:** hai nhánh chỉ tạo `-1` hoặc `1`, không có gán khác trước phép chia. Tập giá trị `{-1,1}` không chứa 0. Nếu analyzer dùng khoảng `[-1,1]`, nó có thể báo cảnh báo giả do join mất tương quan; cần ghi source revision và điều kiện phải recheck.

### Bài 4 — Test pass có phải chứng minh không?

Một unit test xác nhận `divide(12, 3) == 4`.

**Yêu cầu:** có thể nói phương thức không bao giờ chia cho 0 không?

**Gợi ý đáp án:** không. Test chỉ xác nhận một input. Cần xét mọi đường đến phép chia, guard và miền `b`; test `b = 0` hoặc lập luận tĩnh phù hợp.

### Bài 5 — Finding biến mất sau nâng cấp tool

Một finding không còn xuất hiện sau khi đổi analyzer từ version A sang B, đồng thời mã không đổi.

**Yêu cầu:** có thể đánh dấu FIXED không?

**Gợi ý đáp án:** không nên mặc định. Rule/model/heuristic có thể đổi. Kiểm tra release/config, đường báo cũ và test/lập luận độc lập. Nếu không có bằng chứng bản thân mã được sửa, không ghi FIXED do thay source.

### Bài 6 — UNKNOWN và độ bao phủ

Một symbolic executor trả UNSAT cho các truy vấn đã tạo nhưng dừng vì chạm giới hạn unroll vòng lặp ở 5 lượt.

**Yêu cầu:** kết luận thích hợp là gì?

**Gợi ý đáp án:** “không tìm được vi phạm trong các đường đã mã hóa tới giới hạn 5; các đường ngoài giới hạn chưa được chứng minh”. Ghi INCONCLUSIVE hoặc PROVED_WITHIN_BOUND tùy taxonomy của tổ chức, không tuyên bố an toàn cho mọi vòng lặp.

### Bài 7 — Triage cảnh báo SQL

Analyzer báo request parameter đến `Statement.executeQuery` qua một helper. Helper có thể dùng `PreparedStatement` hoặc nối chuỗi, nhưng mã helper là thư viện đóng.

**Yêu cầu:** cần bằng chứng gì trước khi gọi false positive?

**Gợi ý đáp án:** xem tài liệu và implementation đáng tin cậy, source/artifact version, tham số có được bind riêng trong đúng sink không, đường call và cấu hình có phù hợp không. Nếu không xác minh được, giữ trạng thái inconclusive/potential thay vì false positive.

### Bài 8 — Thiếu revision

Báo cáo có rule ID, dòng lỗi và stack trace nhưng không ghi commit. Một tuần sau file đã được refactor.

**Yêu cầu:** vấn đề chính là gì và sửa quy trình thế nào?

**Gợi ý đáp án:** người kiểm tra không biết report ứng với snapshot mã nào. Cần lưu commit hash hoặc artifact source tương ứng, trạng thái working tree, module path và CI job/report. Dòng lỗi có thể thay sau refactor nên cần symbol/fingerprint phù hợp.

### Bài 9 — Phân biệt accepted risk và false positive

Nhóm xác nhận một endpoint nội bộ có nguy cơ SSRF nhưng tạm chấp nhận do egress firewall, đồng thời lập ticket nâng cấp.

**Yêu cầu:** nên gán trạng thái gì?

**Gợi ý đáp án:** Accepted risk (theo quy trình phê duyệt), không phải false positive. Ghi threat model, quyền, egress policy, owner và ngày xem lại; biện pháp bù đắp không làm đường nguy cơ biến mất.

### Bài 10 — Viết hồ sơ cho resource leak

```java
static String read(Path path) throws IOException {
    InputStream in = Files.newInputStream(path);
    byte[] bytes = in.readAllBytes();
    in.close();
    return new String(bytes, StandardCharsets.UTF_8);
}
```

**Yêu cầu:** nêu finding, một đường lỗi, cách sửa và bằng chứng cần lưu.

**Gợi ý đáp án:** nếu `readAllBytes` ném `IOException`, `in.close()` bị bỏ qua. Sửa bằng `try-with-resources`, viết test có stream giả ném exception và theo dõi `close`, ghi source revision trước/sau, đường ngoại lệ, test và rerun analyzer. Nếu cần khẳng định giải phóng thành công, còn phải xem semantics của `close`.

### Bài 11 — Báo cáo SARIF có đủ chưa?

Một file SARIF chỉ có rule ID, message và location, không có code flow, tool config, commit hay test.

**Yêu cầu:** có thể dùng làm bằng chứng xác nhận lỗ hổng không?

**Gợi ý đáp án:** đó là thông tin báo cáo finding hữu ích, nhưng chưa đủ để xác nhận path feasibility, mức attacker control hoặc outcome runtime. Cần bổ sung source revision, rule/profile, trace, giả định môi trường và bằng chứng kiểm tra thích hợp.

### Bài 12 — Ghi nhận giới hạn của bằng chứng

Một test trên H2 in-memory xác nhận repository dùng parameterized SQL, nhưng production dùng một driver khác và còn gọi stored procedure.

**Yêu cầu:** nêu kết luận phù hợp.

**Gợi ý đáp án:** “Repository path được test trên H2 đã bind giá trị như tham số trong phạm vi test; chưa xác minh đường stored procedure và production driver.” Cần test/integration review bổ sung; không gọi toàn bộ database layer đã được chứng minh không có SQL injection.

## 20. Mẫu báo cáo cô đọng có thể dùng lại

```text
TITLE:
  [Thuộc tính + symbol + tình trạng]

FINDING:
  ID / rule / tool version:
  Source revision:
  Module / path / method / line:

CLAIM:
  Kết luận một câu, có phạm vi rõ.

SCOPE_AND_ASSUMPTIONS:
  Entry points:
  Input domain:
  Java/JDK semantics:
  Dependencies / configuration:
  Excluded behavior:

EVIDENCE:
  Source-to-sink or error path:
  Branch/path constraints:
  Input or model (if any):
  Reproduction test (if any):
  Raw report / CI job reference:

DISPOSITION:
  CONFIRMED / POTENTIAL / FALSE_POSITIVE / INCONCLUSIVE /
  FIXED_VERIFIED / ACCEPTED_RISK

ACTION_AND_VALIDATION:
  Code fix / narrow suppression / mitigation:
  Regression test:
  Rerun result:
  Remaining uncertainty:
  Reviewer / date / reopen trigger:
```

Mẫu này có thể rút gọn khi finding đơn giản, nhưng không nên lược bỏ **phạm vi và bằng chứng quyết định**. Nếu trường nào chưa xác minh, ghi “chưa xác định” thay vì điền dữ liệu suy đoán.

## 21. Tổng kết

1. **Kết luận phân tích tĩnh có giá trị khi người khác kiểm tra lại được**, không chỉ khi công cụ hiển thị một dòng cảnh báo.
2. Ghi rõ **thuộc tính, phạm vi, giả định, phương pháp, bằng chứng, quyết định và giới hạn**; tránh tuyên bố “hệ thống hoàn toàn đúng”.
3. **Revision, tool/rule version, cấu hình và môi trường** là một phần của bằng chứng. Một số dòng code không đủ để tái hiện nếu source đã đổi.
4. **Trace của analyzer, model SAT và runtime reproduction** là những tầng bằng chứng khác nhau. Không được đồng nhất chúng.
5. **False positive cần bằng chứng loại trừ đường lỗi**, không chỉ “tôi không tái hiện được”.
6. **UNKNOWN/incomplete phải được giữ là chưa kết luận**. Một job CI xanh không mặc nhiên có nghĩa thuộc tính đã được chứng minh.
7. **Fixed phải được kiểm tra lại** bằng test, lập luận, rerun analyzer hoặc bằng chứng phù hợp; finding biến mất có thể chỉ do đổi cấu hình.
8. **SARIF hỗ trợ trao đổi kết quả**, nhưng bản thân định dạng không cung cấp những bằng chứng mà analyzer chưa thu thập.
9. **Bảo vệ dữ liệu trong báo cáo**: tránh đưa secret, payload nhạy cảm hoặc dữ liệu người dùng vào artifact công khai.
10. Câu hỏi cuối cùng của người review là: **“Với phiên bản mã và điều kiện đã nêu, tôi có thể độc lập kiểm tra kết luận này bằng chứng cứ nào?”**

Một hồ sơ chất lượng không cần dài, nhưng phải **chính xác, truy xuất được và không hứa hẹn nhiều hơn bằng chứng thực sự cho phép**. Khi nhóm giữ được thói quen này, cảnh báo Java từ IDE, build và CI trở thành dữ liệu kỹ thuật có thể hành động và kiểm toán, thay vì một tập nhãn đỏ/xanh không rõ ý nghĩa.
