# Kiểm chứng cả trường hợp được loại và trường hợp vẫn phải bị phát hiện

## 1. Vì sao mỗi ngoại lệ phân tích tĩnh phải có một phép thử đối chứng?

Một bộ phân tích tĩnh Java báo rằng đoạn code có thể ném `NullPointerException`, chứa SQL injection, hoặc dùng một API không an toàn. Đội phát triển điều tra và nhận ra **một cảnh báo cụ thể là false positive**. Họ thêm ngoại lệ (*suppression/exclusion*) để không còn bị chặn bởi cảnh báo ấy. Sau thay đổi, CI xanh. Liệu có thể kết luận chính sách mới đúng?

**Chưa thể.** Việc một cảnh báo **được loại khỏi kết quả** chỉ chứng minh cơ chế lọc đã tác động đến trường hợp ấy; nó không chứng minh rằng bộ phân tích **vẫn phát hiện** một lỗi thật tương tự ở chỗ khác. Một ngoại lệ quá rộng có thể khiến cả trường hợp sai lẫn trường hợp cần bắt đều biến mất.

Ví dụ, nếu mục tiêu là chỉ không chặn một finding tại `Repository.java:42`, nhưng thay đổi lại vô tình tắt toàn bộ rule SQL injection cho module, thì bài kiểm thử chỉ hỏi “finding tại dòng 42 đã biến mất chưa?” vẫn **PASS**, trong khi chất lượng phát hiện lỗi bảo mật bị suy giảm.

Bài **Kiểm chứng cả trường hợp được loại và trường hợp vẫn phải bị phát hiện** thuộc chương **Chính sách và ngoại lệ** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Chúng ta sẽ xây cách kiểm chứng **hai chiều** đối với chính sách phân tích tĩnh Java trên source/bytecode: trường hợp có lý do loại được loại **đúng phạm vi**, đồng thời những đường lỗi thật vẫn được nhận diện và kích hoạt quality gate trong IDE, build hoặc CI.

**Mục tiêu học tập:**

- Phân biệt **lỗi không tồn tại**, **lỗi tồn tại nhưng được chấp nhận rủi ro**, **finding được suppress**, và **code bị loại khỏi phạm vi quét**.
- Thiết kế cặp *negative control* và *positive control* cho từng ngoại lệ/rule, cùng các ca sát ranh giới.
- Hiểu chính sách tác động ở tầng nào: phân tích, sinh finding, lọc báo cáo, baseline, hay chặn build.
- Sử dụng ví dụ Java về nullness, SQL injection, luồng dữ liệu và CFG để chứng minh kết quả bằng đường thực thi.
- Phát hiện hồi quy nguy hiểm khi đổi cấu hình rule, suppressions, phiên bản analyzer, thư viện hoặc pipeline CI.

> **Giới hạn bài học:** tên rule, file cấu hình, cú pháp suppression và cách trả exit code khác nhau giữa các công cụ. Những khối *pseudo-policy* dưới đây chỉ minh họa nguyên tắc; không phải cấu hình có thể copy nguyên xi vào một sản phẩm cụ thể.

## 2. Một finding đi qua nhiều tầng trước khi thành lỗi build

Để kiểm chứng chính sách, trước tiên phải biết **ngoại lệ đang áp dụng ở đâu**.

```mermaid
flowchart TD
    A["Java source, bytecode, JAR và entry points"] --> B["Analyzer chạy rule trên phạm vi được chọn"]
    B --> C["Raw findings và thông tin chưa kiểm tra"]
    C --> D["Áp dụng suppression, ngoại lệ, baseline"]
    D --> E["Findings còn hiệu lực trong báo cáo"]
    E --> F["Quality gate của IDE/build/CI"]
    F --> G["PASS, FAIL hoặc INCOMPLETE theo chính sách"]
    S["Scope/rule exclusions trước scan"] -. "Có thể làm B bỏ qua code" .-> B
```

**Có ít nhất năm tầng phân biệt:**

| Tầng | Ví dụ thay đổi | Điều xảy ra | Điều không được tự suy ra |
| --- | --- | --- | --- |
| **Phạm vi quét** | Bỏ một file, package, thư mục/generated source. | Analyzer không kiểm tra code bị loại cho những rule liên quan. | Code ấy an toàn. |
| **Kích hoạt rule** | Tắt một rule cho module. | Loại lỗi thuộc rule có thể không được nhận diện ở module đó. | Không còn lỗi thuộc loại ấy. |
| **Raw finding** | Analyzer báo đường taint, NPE, v.v. | Có một kết quả phân tích trước chính sách lọc. | Finding luôn phản ánh đường chạy thật. |
| **Suppression/baseline** | Ẩn một finding theo phạm vi hoặc đưa vào danh sách nợ kỹ thuật. | Finding có thể không xuất hiện trong tập chặn build. | Lỗi đã được sửa hoặc rule không còn tìm thấy. |
| **Quality gate** | Chỉ fail với mức High hoặc finding mới. | Một số finding không chặn CI. | Không có finding, hoặc toàn bộ code đã được chứng minh an toàn. |

### 2.1. "Không thấy cảnh báo" có nhiều nguyên nhân

```text
Không thấy cảnh báo NPE ở dòng X
  ├─ Có chứng minh đường NPE không khả thi
  ├─ Rule không hỗ trợ trường hợp đó
  ├─ File/method không được phân tích
  ├─ Rule đã tắt
  ├─ Finding bị suppress/baseline/filter
  ├─ Phần phân tích timeout hoặc thiếu dependency
  └─ Analyzer đã phân tích nhưng bỏ sót lỗi (false negative)
```

Chỉ trường hợp đầu tiên, với **một chứng minh có phạm vi và giả định phù hợp**, mới có thể xem là bằng chứng mạnh rằng **lỗi cụ thể không khả thi**. Các trường hợp còn lại phải được điều tra theo đúng tầng, tránh dùng trạng thái CI xanh để suy ra một kết luận rộng hơn những gì đã kiểm tra.

### 2.2. Quy tắc tốt có thể đi kèm ngoại lệ tốt

Một chính sách thực dụng không nhất thiết yêu cầu **không bao giờ suppress**. Có thể có false positive do join mất tương quan, đường không khả thi, library summary quá bảo thủ hoặc code bên thứ ba nằm ngoài phạm vi quản lý. Vấn đề không phải **có ngoại lệ hay không**, mà là ngoại lệ **đúng lý do, đúng phạm vi, có chủ sở hữu, có bằng chứng và được kiểm thử không làm mù phát hiện khác**.

## 3. Đặc tả kiểm thử hai chiều: điều phải vắng mặt và điều phải hiện diện

Đặt `R` là tập raw findings analyzer sinh trong một lượt quét hoàn tất, `S` là tập findings được policy quyết định loại khỏi báo cáo chặn, và `V = R \ S` là tập findings còn hiệu lực. Trong thực tế `S` thường là kết quả áp dụng **predicate lọc** chứ không nhất thiết là tập cố định.

Với tập test có oracle rõ, hãy định nghĩa:

```text
EXCLUDED_CASES:  trường hợp được phép loại (đúng rule, đúng phạm vi)
REQUIRED_CASES:  trường hợp phải được phát hiện và không được policy che

Điều kiện A: mọi EXCLUDED_CASE đã được loại theo đúng lý do được chấp nhận.
Điều kiện B: mọi REQUIRED_CASE vẫn xuất hiện ở tầng kết quả cần kiểm chứng.
```

Ví dụ, nếu cần kiểm tra **khả năng phát hiện lỗi của analyzer**, phải xác nhận required finding có trong **raw findings**; nếu cần kiểm tra **CI vẫn chặn lỗi**, phải xác nhận required finding còn trong **effective findings** và **quality gate thật sự FAIL**. Hai kiểm tra không thay thế nhau.

### 3.1. Kiểm thử kết quả không đồng nghĩa đánh giá lý do

Một finding có thể bị loại *đúng theo điều kiện kỹ thuật* nhưng *sai về chính sách*. Ví dụ policy loại mọi SQL injection trong package `com.example.legacy`: ca thử “finding legacy bị loại” PASS, nhưng không chứng minh loại toàn bộ package là một quyết định rủi ro phù hợp. Vì vậy, cần có **kiểm thử hành vi** lẫn **review phạm vi và bằng chứng ngoại lệ**.

### 3.2. Ma trận kết quả kiểm chứng

| Ca được kiểm thử | Mong đợi | Nếu finding còn tồn tại/được chặn | Nếu finding biến mất |
| --- | --- | --- | --- |
| **Ngoại lệ chính xác** (negative control của policy) | Không còn trong tập chặn, hoặc được đánh dấu excluded. | Ngoại lệ không hiệu lực hoặc match sai. | **PASS phần loại**, nhưng phải xác nhận nguyên nhân đúng. |
| **Lỗi thật gần ngoại lệ** (positive control) | Vẫn được báo và chặn theo chính sách. | **PASS phần giữ độ nhạy**, nếu rule thực chạy. | **FAIL nghiêm trọng**: suppression quá rộng, rule bị tắt hoặc analyzer mất khả năng phát hiện. |
| **Code an toàn cùng loại API** | Không báo lỗi thuộc rule tương ứng. | Có thể false positive hoặc model quá rộng. | PASS nếu đã phân tích đầy đủ và lý do hợp lệ. |
| **Lỗi thật ngoài module được loại** | Vẫn báo ở phạm vi được bảo vệ. | PASS khi được chặn theo policy. | FAIL nếu exception lan ra ngoài phạm vi. |

Một test suite tốt gồm cả **ca phải im lặng**, **ca phải lên tiếng** và **ca cận biên để chứng minh không vượt rào**.

### 3.3. Luôn ghi rõ tầng nào được dùng làm oracle

```text
Detection oracle:     raw findings có rule SQL_INJECTION tại sink A.
Suppression oracle:   sink B có lý do ngoại lệ; không nằm trong effective findings.
Gate oracle:          finding ở sink A khiến quality gate báo FAIL.
Completeness oracle: analyzer đã xử lý fixture và không báo phần bị skip/UNKNOWN.
```

Nếu chỉ kiểm tra `exit code == 0` của một script lọc findings, có thể không biết scanner đã chạy hay chưa. Cần kiểm tra **đầu vào, độ bao phủ và output thật**, không chỉ một mã thoát của bước cuối.

## 4. Phân biệt bốn lý do "được loại"

### 4.1. Đường cảnh báo được chứng minh không khả thi

```java
static int correlated(boolean enabled) {
    String value;
    int flag;
    if (enabled) {
        value = "ready";
        flag = 1;
    } else {
        value = null;
        flag = 0;
    }
    if (flag == 1) {
        return value.length();
    }
    return 0;
}
```

Nếu analyzer join hai nhánh thành `value = MaybeNull`, `flag ∈ [0,1]`, nó có thể cảnh báo NPE. Nhưng đường tới `value.length()` với `value == null` đòi `flag == 1 && enabled == false`, mâu thuẫn với các phép gán trong mã. Với code hiển thị và không có tác dụng phụ ngoài, đây là **cảnh báo giả có thể chứng minh**.

Ngoại lệ đúng phạm vi có thể hợp lý nếu không thể cải thiện model. Tuy nhiên, **không được dùng lý do này để suppress mọi NPE trong method/package**.

### 4.2. Lỗi thật nhưng được chấp nhận rủi ro có điều kiện

Một method legacy có thể chứa API nguy hiểm thực, nhưng việc sửa tạm thời bị trì hoãn theo một quyết định quản trị có người chịu trách nhiệm và thời hạn. Khi đó, finding **không phải false positive**. Nó là **lỗi đã biết/accepted risk**.

**Chính sách cho phép tồn tại một finding** khác với **chứng minh finding sai**. Ghi nhận rõ `ACCEPTED_RISK`, chủ sở hữu, nguyên nhân, biện pháp giảm nhẹ, ngày rà soát và điều kiện đóng ngoại lệ; không gắn nhãn FP để làm sạch thống kê.

### 4.3. Code không thuộc phạm vi dự án hoặc loại rule đang xét

Đội có thể không phân tích một thư mục thư viện bên thứ ba hoặc file generated theo chính sách rõ. Nhưng nếu code đó vẫn được deploy và nằm trong đường chạy quan trọng, **không thể tự suy ra nó an toàn**. Việc không sở hữu source là vấn đề **trách nhiệm xử lý**, không phải một phép chứng minh loại bỏ đường lỗi.

### 4.4. Baseline chỉ là đường ranh nợ cũ và nợ mới

Một baseline có thể đánh dấu các findings tồn tại tại thời điểm bắt đầu áp dụng quality gate. Mục tiêu là chặn **finding mới** mà chưa bắt cả đội sửa toàn bộ nợ cũ. Baseline **không xóa lỗ hổng**. Nếu source thay đổi hoặc baseline mapping sai, một lỗi mới có thể bị coi nhầm là cũ; vì vậy cần kiểm thử **lỗi mới gần vị trí baseline vẫn được phát hiện** và có cơ chế rà soát nợ cũ.

## 5. Mô tả ngoại lệ như một hợp đồng có phạm vi

Để kiểm thử được, một ngoại lệ cần có **điều kiện match minh bạch** thay vì một câu nói mơ hồ kiểu “bỏ qua lỗi này”.

### 5.1. Mẫu khai báo ngoại lệ mang tính khái niệm

```yaml
# PSEUDO-POLICY: không phải cấu hình thật của một analyzer cụ thể.
exception:
  id: EX-042
  rule: NULL_DEREFERENCE
  location:
    file: src/main/java/example/ReportBuilder.java
    method: renderVerifiedState
    finding_fingerprint: "example-fingerprint-A"
  category: FALSE_POSITIVE
  reason: "Điều kiện status=1 suy ra message!=null trên đường khả thi."
  evidence: "Các ca ready=true/false và path condition của nhánh đọc."
  owner: code-quality-team
  review_by: "2027-03-01"
  test_pair:
    excluded_case: "npe-correlated-excluded"
    required_case: "npe-unguarded-required"
```

Tên `rule`, cách match location/fingerprint, trường owner và cú pháp `review_by` ở đây chỉ là **mô hình quản trị để học**. Một số sản phẩm chỉ hỗ trợ comment suppression, annotation, đường dẫn file hoặc danh sách issue ID; không nên ngụ ý mọi công cụ hỗ trợ đúng YAML này.

### 5.2. Các thuộc tính tối thiểu và ý nghĩa

| Thuộc tính | Vì sao cần | Cách kiểm chứng |
| --- | --- | --- |
| **Rule ID / category** | Tránh ẩn các rule không liên quan. | Finding cùng file nhưng rule khác vẫn xuất hiện. |
| **Code location hoặc identity** | Khoanh vùng đúng một issue/biểu thức. | Finding sát cạnh hoặc method khác không bị loại. |
| **Lý do và loại ngoại lệ** | Phân biệt FP đã chứng minh và accepted risk. | Review đường đi, dữ liệu, threat model. |
| **Bằng chứng** | Giúp kiểm tra lại khi code thay đổi. | Test, path condition, artifact và model dùng. |
| **Owner** | Có người chịu trách nhiệm cập nhật. | Truy được nhóm/người review trong quy trình dự án. |
| **Thời hạn / trigger review** | Tránh ngoại lệ thành vĩnh viễn theo quán tính. | Rà lại khi đến hạn, nâng JDK/tool, đổi code hoặc library. |
| **Ca loại và ca phải báo** | Phát hiện ngoại lệ không hiệu lực hoặc quá rộng. | Test hai chiều chạy trên mỗi thay đổi policy. |

### 5.3. Không đánh đồng vị trí với định danh ổn định

**Số dòng** thay đổi khi chèn code, còn fingerprint của một finding có thể thay đổi khi rule, parser hoặc model thay đổi. Nếu suppression chỉ gắn `ReportBuilder.java:42`, một dòng mới có thể bị **ẩn nhầm**, hoặc finding cũ chuyển xuống dòng 43 và **không còn được ẩn**. Một định danh ổn định hơn có thể kết hợp **rule, đường dẫn, method, sink, luồng dữ liệu và fingerprint** khi công cụ hỗ trợ.

Ngay cả fingerprint cũng không phải chân lý vĩnh viễn. Khi nâng công cụ hoặc refactor method, phải **review lại match** và chạy các positive controls, không chỉ chấp nhận baseline đã import từ trước.

### 5.4. Phạm vi càng rộng, nghĩa vụ chứng minh càng lớn

Sắp xếp điển hình theo xu hướng từ hẹp đến rộng:

```text
Một finding có identity rõ
    ⊂ Một biểu thức hoặc statement
    ⊂ Một method
    ⊂ Một class/file
    ⊂ Một package/module
    ⊂ Toàn project / tất cả rule
```

Quan hệ trên chỉ **minh họa phạm vi bao phủ có thể có**; mỗi sản phẩm có cách định nghĩa khác nhau. Khi ngoại lệ từ một finding được mở rộng lên file hoặc package, tập tình huống bị ẩn cũng có thể tăng mạnh. Muốn chấp nhận phạm vi ấy, cần **ca positive control nằm bên trong phạm vi nhưng không thuộc ngoại lệ về mặt nghiệp vụ**.

## 6. Thiết kế bộ test theo cặp và ca biên

Một yêu cầu như “bỏ qua NPE ở phép dereference của trường `message` sau guard trạng thái” nên được chuyển thành nhiều trường hợp kiểm thử.

| Fixture ID | Code/điều kiện | Oracle đối với NPE | Vai trò |
| --- | --- | --- | --- |
| `npe-correlated-excluded` | Trạng thái `status == 1` suy ra `message != null`; analyzer có FP. | Finding dự kiến được **loại theo ngoại lệ cụ thể** nếu nó xuất hiện. | Negative control của policy. |
| `npe-unguarded-required` | `message.length()` với đầu vào có thể `null`. | Phải có finding, **không bị suppress**. | Positive control cơ bản. |
| `npe-neighbor-required` | Một NPE thật ở dòng cạnh finding bị loại. | Phải có finding, không bị match theo vùng rộng. | Kiểm tra ranh giới vị trí. |
| `npe-other-rule-required` | Cùng file còn một bug thuộc rule khác. | Rule đó tiếp tục chạy và chặn khi policy yêu cầu. | Kiểm tra ranh giới rule. |
| `npe-different-module-required` | Lỗi thật ở module khác. | Không bị ảnh hưởng bởi exception của module hiện tại. | Kiểm tra phạm vi module. |
| `npe-safe-guarded` | Guard `if (x == null) return` trước dereference. | Không báo NPE ở vị trí sau guard. | Test chất lượng phân tích, không phải suppression. |

### 6.1. Hai phép thử tối thiểu vẫn chưa đủ cho phạm vi rộng

Nếu policy khớp chính xác **một fingerprint đã kiểm tra**, cặp excluded/required cơ bản là điểm khởi đầu tốt. Nếu policy lại chứa wildcard path hoặc tắt một rule ở mức package, **ít nhất một required case ở bên trong vùng wildcard** mới thực sự kiểm tra rằng ngoại lệ không vô tình nuốt các bug khác.

Không được chọn positive control nằm hoàn toàn ngoài phạm vi policy rồi kết luận wildcard an toàn: trường hợp đó không thử được ranh giới **bên trong** vùng có nguy cơ bị suppress.

### 6.2. Test an toàn và test bị loại là hai thứ khác nhau

Xét hai trường hợp sau:

```java
static int safe(String text) {
    if (text == null) return 0;
    return text.length();
}

static int unsafe(String text) {
    return text.length();
}
```

Trong `safe`, không có đường NPE tại `text.length()` bởi guard đứng trước. Kỳ vọng **không có raw finding** ở vị trí ấy (với analyzer có khả năng suy luận tương ứng). Đây là **negative test của bộ phân tích**. Còn nếu một finding được policy **suppress**, raw finding có thể vẫn tồn tại; **không có effective finding** không nói analyzer đã suy luận đúng.

Do đó nên phân biệt ba nhãn test:

```text
SAFE_NO_RAW_FINDING    : analyzer không báo lỗi với code được chứng minh an toàn.
EXCLUDED_BY_POLICY     : finding cụ thể được policy loại khỏi effective set.
DETECTED_AND_BLOCKED   : bug thật được phát hiện và không bị lọc, CI phải fail.
```

### 6.3. Ma trận thay đổi code và policy

| Thay đổi | Trường hợp excluded | Trường hợp required | Phản ứng mong đợi |
| --- | --- | --- | --- |
| Policy hẹp, code không đổi | Bị loại đúng danh tính. | Vẫn báo và chặn. | PASS. |
| Policy được mở rộng lên toàn file | Có thể vẫn bị loại. | Có nguy cơ cũng biến mất. | FAIL nếu required bị che. |
| Bỏ exception cũ | Finding cũ có thể quay lại. | Vẫn phải báo. | Chấp nhận khi exception không còn cần, xem policy test. |
| Sửa code để FP không còn phát sinh raw | Không cần suppress nữa. | Vẫn phải báo. | Xóa ngoại lệ lỗi thời, cập nhật oracle. |
| Nâng analyzer | Raw findings/fingerprint có thể đổi. | Rule bắt bug thật vẫn cần hoạt động. | Chạy lại regression, review match. |
| Đổi entry points/dependency | Trạng thái có thể đổi. | Bug phải báo nếu còn thuộc phạm vi. | Đánh giá lại mô hình và môi trường. |

**Nguyên tắc cốt lõi:** sau mỗi thay đổi làm cảnh báo giảm, kiểm tra xem **độ nhạy với lỗi thật có còn**. Đó là thông tin mà tổng số findings giảm hoặc trạng thái CI xanh không thể cung cấp.

## 7. Case study SQL injection: vừa loại cảnh báo giả vừa giữ cảnh báo thật

### 7.1. Đường nguy hiểm phải được phát hiện

```java
import java.sql.SQLException;
import java.sql.Statement;

static void unsafeSearch(Statement statement, String userInput)
        throws SQLException {
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

Giả sử `userInput` có thể bị client kiểm soát và method được gọi trên một đường khả thi. Dữ liệu từ source đi qua phép nối chuỗi tới **SQL text**, rồi vào `Statement.executeQuery(String)`. Đó là **positive control** cho một rule SQL injection có source/sink model phù hợp.

### 7.2. SQL tham số hóa là đường an toàn cho loại nguy cơ này

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static void safeSearch(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement query = connection.prepareStatement(sql)) {
        query.setString(1, userInput);
        try (ResultSet rows = query.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

Với SQL template cố định và dữ liệu truyền bằng placeholder, giá trị `userInput` **không được nối vào cú pháp SQL**. Đây là **negative control cho SQL injection qua giá trị ấy**, không phải lý do tắt rule SQL injection trong toàn file.

### 7.3. Cẩn thận với câu SQL dựng cấu trúc động

```java
static void dynamicOrder(Connection connection, String requestedColumn)
        throws SQLException {
    String sql = "SELECT id, name FROM users ORDER BY " + requestedColumn;
    try (PreparedStatement query = connection.prepareStatement(sql);
         ResultSet rows = query.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

**`prepareStatement` không làm sạch một SQL text đã được ghép trước đó**. `requestedColumn` kiểm soát tên cột/cấu trúc truy vấn, nên trường hợp này vẫn là **positive control phải được báo** nếu source không tin cậy và đường khả thi. Một policy kiểu “bỏ qua mọi call tới `prepareStatement`” có thể che khuất lỗi thật.

### 7.4. Một ngoại lệ theo đường không khả thi phải giữ cả sink lân cận

```java
static void twoSqlPaths(Statement statement, String input, int access)
        throws SQLException {
    if (access <= 0) return;

    if (access < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + input + "'");
    }

    if (access > 0) {
        statement.executeQuery(
            "SELECT id FROM orders WHERE owner = '" + input + "'");
    }
}
```

Đến sink **thứ nhất**, path condition là `access > 0 ∧ access < 0`, **UNSAT**. Nếu analyzer vẫn báo SQL injection ở đó, có thể loại finding **theo vị trí và chứng minh cụ thể**. Đến sink **thứ hai**, `access > 0` là đường **khả thi**, và văn bản SQL vẫn nối dữ liệu không tin cậy: **phải còn bị phát hiện**.

Một suppression ở mức method `twoSqlPaths` che **cả hai sink** là ví dụ rất rõ về ngoại lệ **quá rộng**. Test đúng phải xác minh sink thứ nhất được loại và sink thứ hai **vẫn hiển thị/chặn**. Nếu công cụ tự chứng minh sink thứ nhất không khả thi và không tạo raw finding, cần **xóa ngoại lệ không còn cần**, chứ không sửa test để đòi một false positive phải tồn tại mãi.

### 7.5. Vì sao không dùng payload khai thác làm tiêu chí duy nhất?

Một chuỗi mẫu có thể gây SQL syntax error hoặc thử nghiệm trên database, nhưng một lần test động không bao phủ mọi đầu vào và driver. Mục tiêu của test phân tích tĩnh là xác nhận **source–propagation–sink và điều kiện đường đi** được mô hình hóa đúng. Thử nghiệm động có thể hỗ trợ xác nhận witness, nhưng **không thay thế** việc kiểm tra suppression policy có làm mất findings ở những đường khác không.

## 8. Case study nullness: guard an toàn, false positive và NPE thật

### 8.1. Kiểm tra âm cho phân tích luồng điều khiển

```java
static int guarded(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

Đường tới `text.length()` có điều kiện `text != null`. Một analyzer hiểu nhánh `if` và ngữ nghĩa Java phải không báo NPE ở **chính dereference ấy**. Nếu một công cụ vẫn cảnh báo do thiếu refinement, finding có thể được điều tra là FP; nhưng biện pháp tốt hơn có thể là dùng rule/model chính xác hơn, vì suppression riêng không cải thiện khả năng suy luận ở nơi khác.

### 8.2. Kiểm tra dương của cùng rule

```java
static int unguarded(String text) {
    return text.length();
}
```

Nếu điểm vào cho phép `text == null`, có đường khả thi gây NPE. Positive control này nên xuất hiện trong báo cáo của một rule kiểm tra *possible null dereference*. Nếu analyzer chỉ xem phương thức được gọi với `NonNull` ở mọi callsite và đã chứng minh điều ấy, kết luận có thể khác — vì vậy **phải định nghĩa tiền điều kiện của fixture**.

### 8.3. Guard đúng nhưng trạng thái thay đổi sau đó

```java
static int changed(String text, boolean reset) {
    if (text == null) return 0;
    if (reset) text = null;
    return text.length();
}
```

Với `text = "ready"`, `reset = true`, phép gán `text = null` tạo NPE thật. Nếu policy “mọi method có guard null ở đầu đều an toàn” thì nó sẽ ẩn một bug thật. Cặp **`guarded` phải im lặng, `changed` phải cảnh báo** thử được liệu ngoại lệ đang dựa trên **điều kiện đường cụ thể** hay chỉ dựa vào một dấu hiệu cú pháp quá rộng.

### 8.4. Short-circuit: hai đoạn gần giống nhau nhưng khác hành vi

```java
static boolean withShortCircuit(String text) {
    return text != null && text.length() > 0;
}

static boolean withoutShortCircuit(String text) {
    return text != null & text.length() > 0;
}
```

Trong Java, `&&` chỉ đánh giá vế phải khi vế trái là `true`; còn `&` trên boolean đánh giá **cả hai vế**. Với `text == null`, phương thức đầu trả `false`, phương thức sau ném NPE. Đây là cặp **negative/positive** hữu ích để chứng minh checker hiểu semantics; suppression dạng “đừng báo trong biểu thức chứa `text != null`” có thể che mất trường hợp `&`.

### 8.5. Runtime check không đồng nghĩa method không ném ngoại lệ

```java
static int failFast(String text) {
    java.util.Objects.requireNonNull(text, "text");
    return text.length();
}
```

Trên đường tiếp tục **bình thường** sau `requireNonNull`, dereference không nhận `null`. Nhưng khi gọi `failFast(null)`, guard **cố ý ném NPE**. Nếu một rule kiểm tra "mọi input đều được xử lý không ném ngoại lệ", không được dùng cùng oracle với rule chỉ kiểm tra "dereference không được bảo vệ". **Cùng code có thể pass một rule và fail rule khác**; do đó mỗi ngoại lệ phải gắn đúng rule ID và ý nghĩa của nó.

## 9. Những cơ chế suppression phổ biến và điểm cần kiểm thử

Không có một cơ chế suppression thống nhất cho mọi sản phẩm phân tích Java. Các loại thường gặp có thể gồm:

| Cơ chế | Ví dụ khái niệm | Rủi ro cần chặn bằng test |
| --- | --- | --- |
| **Annotation theo tool** | Annotation đánh dấu method/statement theo quy ước của checker. | Ẩn nhiều rule hơn dự kiến hoặc không tác động đúng tool. |
| **Comment suppression** | Comment được analyzer hiểu là bỏ qua finding ngay dòng/khối liên quan. | Dịch chuyển code khiến comment che statement mới hoặc phạm vi rộng lên. |
| **Finding-level waiver** | Chấp thuận một issue/fingerprint cụ thể trên server hoặc file policy. | Fingerprint đổi, match nhầm issue hoặc issue mới kế bên. |
| **File/path exclusion** | Bỏ `**/generated/**` khỏi scan. | File nguy hiểm thực cũng nằm trong vùng excluded. |
| **Rule disable** | Không chạy rule SQL injection ở một số module. | Không còn positive detection cho cả module. |
| **Baseline/differential scan** | Không chặn vấn đề đã tồn tại từ trước; chỉ fail nếu mới. | Lỗi mới bị map nhầm về issue cũ. |
| **Severity/quality-gate filter** | Cảnh báo Low vẫn hiển thị nhưng không fail build. | Lỗi thuộc policy bắt buộc bị phân loại lại, không chặn CI. |

**Nguyên tắc kiểm thử:** đừng chỉ nhìn tên tính năng suppression. Phải quan sát **raw findings, effective findings và gate outcome** nếu tool cho phép. Có sản phẩm không xuất raw findings riêng; khi ấy cần thiết kế **một lượt kiểm thử không suppression** trong fixture độc lập hoặc cách xác minh tương đương để chắc rule còn hoạt động.

### 9.1. `@SuppressWarnings` của Java có phạm vi giới hạn

```java
import java.util.ArrayList;
import java.util.List;

static List<String> legacyCast(List raw) {
    @SuppressWarnings("unchecked")
    List<String> typed = (List<String>) raw;
    return typed;
}
```

`@SuppressWarnings("unchecked")` được dùng để giảm một nhóm **compiler warnings** về generic cast, khi compiler nhận diện tương ứng. Nó **không có nghĩa** SQL injection, NPE hoặc mọi rule SAST khác được suppress. Có sản phẩm hỗ trợ key suppression riêng, có sản phẩm không. Phải kiểm tra **tài liệu checker và version cụ thể**, không suy rằng mọi tool hiểu mọi giá trị trong `@SuppressWarnings`.

Thêm một warning khác gần vị trí được suppress là **positive control cho phạm vi**: rule khác vẫn được báo nếu đúng và được tool hỗ trợ.

### 9.2. `@SuppressWarnings("all")` hay wildcard có thể gây che mù

Một số công cụ hỗ trợ suppress trên class hoặc dùng wildcard nhóm rule; mức mở rộng có thể khác nhau. Một ngoại lệ rộng có thể làm giảm nhanh số warnings nhưng làm mất bằng chứng rằng checker còn phát hiện lỗi thật. Nếu cơ chế đó bắt buộc do đặc thù generated code, cần **positive controls bên trong và bên ngoài phạm vi** và một mô tả rõ phần code không còn được bảo vệ.

### 9.3. Suppression không thay đổi runtime semantics

```java
static int stillUnsafe(String s) {
    return s.length();
}
```

Cho dù một analyzer được cấu hình bỏ qua NPE tại dòng ấy, `stillUnsafe(null)` vẫn ném NPE ở runtime. **Suppression chỉ thay đổi quyết định kiểm tra/báo cáo**, trừ khi một công cụ có cơ chế biến đổi code riêng thực sự được dùng. Không thể xem suppress là một cách sửa lỗi.

## 10. Loại cả thư mục hoặc generated code cần chính sách riêng

Một quy tắc kiểu "bỏ qua mọi file dưới `generated/`" có vẻ hợp lý vì file sẽ được sinh lại. Nhưng code generated có thể mang một lỗi thực hoặc truyền dữ liệu nguồn qua một mapper đến sink.

```java
class RequestDto {
    String filter;
}

class QueryDto {
    String sqlFilter;
}

// Tưởng tượng implementation của mapper sau đây được sinh ở build:
static QueryDto map(RequestDto input) {
    QueryDto output = new QueryDto();
    output.sqlFilter = input.filter;
    return output;
}
```

Nếu `input.filter` đến từ HTTP và sau đó `output.sqlFilter` bị nối vào SQL text, **luồng taint vẫn tồn tại**. Việc thư viện sinh file không khiến dữ liệu tự động sạch. Nếu analyzer bỏ toàn bộ generated code khỏi **call graph**, nó có thể mất cạnh propagation và bỏ sót lỗi ở sink trong code người viết.

### 10.1. Ba mức loại trừ khác nhau

| Chính sách | Có thể giúp gì? | Rủi ro cần xét |
| --- | --- | --- |
| Không báo finding **trong** file generated nhưng vẫn phân tích thân/summary | Tránh yêu cầu sửa tay code được tạo ra. | Lỗi thực ở generated code không chặn build; cần kênh xử lý generator. |
| Không tính generated source vào phạm vi quét nhưng giữ bytecode/model của mapper | Có thể giữ một phần luồng dữ liệu. | Summary sai hoặc bytecode artifact không khớp version. |
| Loại toàn bộ generated code khỏi mô hình | Quét nhẹ hơn. | Có thể thiếu target, data-flow, sink và tạo **false negative**. |

Các mức trên không nhất thiết tồn tại như ba tùy chọn trong một sản phẩm; đây là **phân loại tác động**. Khi chọn chính sách, hãy yêu cầu analyzer vẫn phát hiện **một lỗi dương có đường đi qua mapper được sinh** nếu đó là phạm vi sản phẩm cần bảo vệ.

### 10.2. Thay vì sửa generated file, sửa nguồn sinh

Nếu một finding thật nằm ở code được sinh, việc sửa trực tiếp file generated có thể bị build tiếp theo ghi đè. Hãy xác định **schema, template, annotation processor, code generator hoặc cấu hình** sinh ra đoạn code; sửa nguồn sinh hoặc nâng thư viện tương ứng rồi **regenerate và chạy lại cả positive lẫn negative tests**.

### 10.3. Reflection và framework có thể phá assumptions của exclusion

Một class bị loại vì "chưa dùng" ở cấu hình test có thể được **Spring container, `ServiceLoader` hoặc `Class.forName`** nạp trong production. Tương tự một controller không có lời gọi trực tiếp từ `main` vẫn có thể nhận dữ liệu HTTP. Cần khớp scope với **profile, class loader, plugin set và entry points**; không coi sự vắng mặt của một cạnh gọi trong source là chứng minh class không thể chạy.

## 11. Baseline và chính sách "chỉ chặn finding mới"

Baseline là cơ chế phổ biến để đưa phân tích tĩnh vào dự án đang có nợ kỹ thuật. Nó có thể giúp tập trung sửa lỗi phát sinh từ pull request mới, nhưng **không nên trở thành một danh sách bỏ qua vô thời hạn**.

### 11.1. Phân biệt ba tập findings

```text
BASELINE: những issue đã tồn tại và được ghi lại tại commit gốc.
CURRENT:  những issue analyzer phát hiện ở revision hiện tại.
NEW:      issue của CURRENT không được policy coi là issue baseline.
```

Một implementation có thể dùng fingerprint, vị trí, luồng dữ liệu hay các thuật toán matching phức tạp. So sánh hai danh sách bằng **chỉ số dòng** không đủ đáng tin vì refactor có thể dịch chuyển code.

### 11.2. Kiểm thử baseline bằng hai lỗi gần nhau

Giả sử tại commit gốc có một finding NPE ở `LegacyService.read`. Chính sách tạm thời không chặn finding cũ ấy. Trong một pull request, người viết thêm **một dereference mới không có guard** gần vị trí đó:

```java
static int existingLegacy(String oldValue) {
    return oldValue.length(); // finding cũ đã baseline, chưa được sửa.
}

static int newlyAdded(String newValue) {
    return newValue.length(); // finding mới: phải được nhận diện/chặn.
}
```

Test cần xác minh **finding của `existingLegacy` được xử lý theo baseline** và **finding của `newlyAdded` được phân loại là mới**. Nếu cả hai bị gộp thành một fingerprint hoặc baseline khớp wildcard toàn file, test phải FAIL dù CI trước đó có thể từng xanh.

### 11.3. Nếu một finding cũ được sửa thì sao?

Khi `existingLegacy` được bảo vệ bằng guard và raw finding biến mất, nên **dọn entry baseline** tương ứng nếu hệ thống hỗ trợ, tránh nợ “ảo”. Nếu một bug tương tự xuất hiện trở lại sau đó, nó phải được đánh giá như **finding mới**, trừ khi có bằng chứng về cùng một sự kiện và quy tắc quản trị cho phép xử lý khác.

### 11.4. Baseline khác accepted risk

Baseline thường phản ánh **trạng thái nợ tại một mốc**, không nhất thiết có hồ sơ chấp nhận rủi ro cho từng finding. Đối với lỗi bảo mật mức nghiêm trọng cao, tổ chức có thể yêu cầu **ngoại lệ được phê duyệt riêng**, ngay cả khi finding đã nằm trong baseline. Một policy tốt chỉ rõ **rule nào đủ điều kiện baseline và rule nào luôn phải chặn**, thay vì dùng baseline để vô hiệu hóa mọi phát hiện.

## 12. Kiểm thử chính sách theo biến đổi (*mutation*)

Một cách mạnh để biết suppression có đang nuốt bug thật hay không là **chủ động tạo biến thể lỗi** của một fixture trong môi trường kiểm thử, rồi xem quality gate có còn nhận ra hay không.

### 12.1. Ba phép biến đổi hữu ích

| Biến đổi từ case an toàn/được loại | Kết quả mong đợi | Điều kiểm chứng |
| --- | --- | --- |
| Bỏ `if (text == null) return` trước dereference. | NPE finding xuất hiện. | Rule phát hiện lỗi nullness thật. |
| Thay `&&` bằng `&` trong guard boolean. | NPE finding xuất hiện với input null. | Analyzer hiểu short-circuit và policy không dựa vào mẫu chữ đơn giản. |
| Thay `PreparedStatement.setString` bằng nối input vào SQL text + `Statement.executeQuery`. | SQL injection finding xuất hiện. | Source–sink model còn nhạy với code nguy hiểm. |

Đây là **mutation của fixture test**, không phải đề xuất đưa lỗi có chủ đích vào sản phẩm. Với bất kỳ phép biến đổi nào, phải định nghĩa rõ **đầu vào và đường thực thi** khiến lỗi khả thi, tránh coi một cảnh báo mới do syntax hoặc một rule khác là bằng chứng đủ.

### 12.2. Mutation khác sửa policy

Một kiểm thử chính sách có thể thay **policy** (nới phạm vi ngoại lệ) rồi xem positive controls có bị mất không. Một kiểm thử mutation có thể giữ **policy cố định**, thay **code** để thêm lỗi thật. Cả hai cùng tìm kiếm **lỗ hổng trong hàng rào chất lượng**, nhưng kiểm tra những cơ chế khác nhau.

### 12.3. Test nên thất bại theo đúng nguyên nhân

Nếu một fixture NPE thật **không được báo** vì analyzer không chạy hoặc thiếu classpath, đây là **test FAIL**, nhưng không phải bằng chứng rằng suppression quá rộng. Triage cần kiểm tra hai câu hỏi:

```text
1. Analyzer đã phát hiện bug trong raw findings chưa?
2. Nếu có, policy có giữ bug đó trong effective findings và gate fail không?
```

- **Câu 1 = Không:** xem rule disabled, entry point, model, bytecode, timeout hoặc false negative của analyzer.
- **Câu 1 = Có, câu 2 = Không:** xem suppression/baseline/severity filter hoặc quality gate.
- **Cả hai = Có:** positive control đạt, dù ngoại lệ của negative control vẫn cần kiểm tra riêng.

## 13. Thiết kế một bộ fixture có oracle độc lập với kết quả tool hiện tại

**Oracle** là kết luận dự kiến của test, được viết từ việc hiểu **ngữ nghĩa và yêu cầu chính sách**, không chỉ chụp lại output của phiên bản analyzer hiện tại.

### 13.1. Ví dụ cấu trúc test mang tính minh họa

```text
fixtures/
  nullness/
    guarded-safe.java            SAFE_NO_RAW_FINDING
    unguarded-bug.java           DETECTED_AND_BLOCKED
    correlated-fp.java          EXCLUDED_BY_POLICY (nếu analyzer báo FP)
    neighboring-bug.java        DETECTED_AND_BLOCKED
  sql/
    prepared-value.java         SAFE_NO_RAW_FINDING
    statement-concat.java       DETECTED_AND_BLOCKED
    unreachable-sink.java       EXCLUDED_BY_POLICY (nếu còn raw FP)
    reachable-neighbor.java     DETECTED_AND_BLOCKED
  policy/
    exceptions.example.yml      PSEUDO-POLICY
```

**Đây là sơ đồ lý thuyết, không phải yêu cầu tạo các file bên cạnh bài học.** Tên file chỉ mô tả cách tách fixture trong một dự án thử nghiệm. Nếu analyzer đã đủ mạnh để không báo FP ở `correlated-fp`, oracle có thể kiểm tra **raw absence + không còn exception cũ**, thay vì yêu cầu analyzer luôn phát một finding sai.

### 13.2. Mẫu expected-findings với nhận dạng rõ

```yaml
# PSEUDO-TEST-SPEC: không phải schema chuẩn của công cụ SAST.
fixtures:
  - id: npe-unguarded-bug
    rule: NULL_DEREFERENCE
    expected_raw: PRESENT
    expected_effective: PRESENT
    expected_gate: FAIL
  - id: npe-correlated-fp
    rule: NULL_DEREFERENCE
    expected_raw: OPTIONAL
    expected_effective: ABSENT
    expected_gate: NOT_FAIL_FROM_THIS_FINDING
  - id: sql-reachable-neighbor
    rule: SQL_INJECTION
    expected_raw: PRESENT
    expected_effective: PRESENT
    expected_gate: FAIL
```

`OPTIONAL` trong ca FP cho phép analyzer tiến bộ và tự loại đường giả. Nhưng `expected_effective: ABSENT` **không đủ** để pass nếu file bị skip hoặc analyzer không chạy: test runner phải xác thực **fixture đã được phân tích**, hoặc ít nhất ghi rõ giới hạn của bằng chứng khả dụng.

### 13.3. Oracle đừng dựa vào một số dòng tuyệt đối

Nếu `guarded-safe.java` có thêm comment ở đầu, vị trí NPE giả thay đổi số dòng. Matcher test nên ưu tiên **fixture ID, rule ID, method, sink hoặc fingerprint có chính sách quản lý**, thay vì match duy nhất một số dòng không ổn định. Khi phải dùng dòng vì giới hạn công cụ, cần test ca lân cận để phát hiện suppression bị trượt vị trí.

### 13.4. Thứ tự kiểm tra có ý nghĩa

Một pipeline hữu ích:

```text
Compile fixtures / build generated code
    -> confirm analyzer inputs và rule enabled
    -> run analyzer; inspect raw findings và incomplete status
    -> apply chính sách ngoại lệ
    -> verify excluded cases and required cases
    -> evaluate quality gate với expected outcome
    -> lưu artifact kết quả để so sánh hồi quy
```

Với một positive control cố ý gây lỗi, **gate fail là kết quả đúng của fixture ấy**; test wrapper phải xác nhận fail đó là **do rule dự kiến**, không phải build syntax error hoặc command không tìm thấy analyzer. Trong CI thực, wrapper nên chuyển “đã bắt được expected failure” thành **test PASS**, nhưng vẫn fail pipeline nếu scanner không tìm thấy lỗi cần bắt.

## 14. Tích hợp trong CI: kiểm tra hai phía trước khi báo xanh

### 14.1. Mẫu pipeline khái niệm

```text
Stage A: Build/test fixtures
  Nếu compile fail bất ngờ             -> FAIL

Stage B: Run scanner (policy test scope)
  Nếu scanner không chạy/timeout        -> INCOMPLETE hoặc FAIL
  Nếu thiếu file, rule, dependency      -> INCOMPLETE hoặc FAIL

Stage C: Evaluate negative controls
  Nếu finding được phép loại vẫn chặn   -> FAIL (policy không đúng)
  Nếu ca an toàn sinh finding sai       -> FAIL (độ chính xác, cần triage)

Stage D: Evaluate positive controls
  Nếu bug thật không có raw finding     -> FAIL (khả năng phát hiện)
  Nếu raw finding bị policy che         -> FAIL (ngoại lệ quá rộng)
  Nếu finding không khiến gate fail     -> FAIL (quality gate cấu hình sai)

Stage E: Publish coverage + evidence
  Chỉ báo PASS khi các điều kiện trên đều đạt.
```

Không phải scanner nào cũng xuất được **raw vs effective**. Khi không có, có thể cần lượt **control scan không suppression** trong project thử nghiệm riêng và lượt **policy scan có suppression**, nếu sản phẩm hỗ trợ. Phải bảo đảm cả hai dùng **cùng code, classpath, rule/model version và entry points** để phép so sánh có ý nghĩa.

### 14.2. Cảnh giác với `|| true` hoặc bỏ qua exit code

Một script build có thể vô tình viết logic kiểu:

```bash
# Ví dụ phản diện: luôn cho tiếp dù analyzer trả lỗi.
static-analyzer scan || true
```

Khi ấy bước CI có thể xanh dù analyzer phát hiện bug hoặc không chạy thành công. **Đây là cú pháp shell minh họa**, không phải lệnh của một analyzer thực có tên `static-analyzer`. Policy test phải kiểm tra **mã thoát thực**, tính toàn vẹn của báo cáo và expected rule, thay vì chỉ thấy shell script kết thúc bằng `0`.

### 14.3. Baseline và PR diff cần tách việc phát hiện với việc chặn

Một số dự án chỉ fail với finding **mới xuất hiện trong thay đổi**, vì code cũ có quá nhiều vấn đề. Khi đó **raw findings vẫn có thể chứa bug cũ**; policy stage quyết định nó có chặn PR hay không. Test nên gồm một bug cũ thuộc baseline và một bug mới cùng rule gần đó. Nếu cả hai đều không chặn, **có thể baseline match quá rộng** hoặc việc xác định vùng thay đổi có vấn đề.

### 14.4. Các trạng thái kết quả nên phân biệt

| Kết quả | Ý nghĩa | Hành động gợi ý |
| --- | --- | --- |
| `POLICY_TEST_PASS` | Exclusions khớp đúng và positive controls vẫn được phát hiện/chặn. | Cho phép tiếp tục quy trình tương ứng. |
| `EXCLUSION_NOT_APPLIED` | Case dự kiến loại vẫn còn chặn. | Kiểm tra ID, scope, fingerprint và policy config. |
| `REQUIRED_FINDING_MISSING` | Positive control không có raw finding. | Kiểm tra rule enabled, tool coverage, model và analyzer. |
| `REQUIRED_FINDING_SUPPRESSED` | Analyzer phát hiện bug nhưng policy che mất. | Thu hẹp ngoại lệ ngay; không chỉ tăng thời gian quét. |
| `GATE_NOT_ENFORCED` | Effective finding có mà CI vẫn báo pass. | Sửa cấu hình quality gate/exit policy. |
| `ANALYSIS_INCOMPLETE` | Có timeout, file skip, dependency chưa resolve, crash. | Không kết luận an toàn; xử lý độ bao phủ. |

Các nhãn trên là **mô hình trạng thái kiểm thử** để học, không phải tên xuất hiện sẵn trong mọi công cụ.

## 15. Chương trình Java thực hành: một ngoại lệ chính xác và một ngoại lệ quá rộng

Ta có thể mô phỏng bước **lọc findings theo policy** mà không cần một sản phẩm SAST cụ thể. Chương trình sau chỉ dùng JDK (Java 8+); dữ liệu `raw` là **findings giả định đầu vào**, không phải kết quả của một bộ phân tích thực. Mục tiêu là thấy **cách một test phát hiện suppression quá rộng**.

Lưu thành `PolicyScopeDemo.java`:

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Predicate;

public class PolicyScopeDemo {
    static final class Finding {
        final String id;
        final String rule;
        final String file;

        Finding(String id, String rule, String file) {
            this.id = id;
            this.rule = rule;
            this.file = file;
        }
    }

    static boolean contains(List<Finding> values, String id) {
        for (Finding f : values) {
            if (f.id.equals(id)) return true;
        }
        return false;
    }

    static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    static List<Finding> filter(List<Finding> raw,
                                Predicate<Finding> exclude) {
        List<Finding> effective = new ArrayList<>();
        for (Finding f : raw) {
            if (!exclude.test(f)) effective.add(f);
        }
        return effective;
    }

    public static void main(String[] args) {
        List<Finding> raw = Arrays.asList(
            new Finding("FP_CORRELATED", "NULL_DEREFERENCE", "Report.java"),
            new Finding("TP_NEIGHBOR", "NULL_DEREFERENCE", "Report.java"),
            new Finding("TP_OTHER_RULE", "SQL_INJECTION", "Report.java"),
            new Finding("TP_OTHER_FILE", "NULL_DEREFERENCE", "Order.java")
        );

        boolean broad = args.length > 0 && "broad".equals(args[0]);

        Predicate<Finding> precise = f ->
            f.id.equals("FP_CORRELATED")
            && f.rule.equals("NULL_DEREFERENCE")
            && f.file.equals("Report.java");

        // Policy sai: tắt mọi finding của rule NULL_DEREFERENCE.
        Predicate<Finding> tooBroad = f ->
            f.rule.equals("NULL_DEREFERENCE");

        List<Finding> effective = filter(raw, broad ? tooBroad : precise);

        require(contains(raw, "TP_NEIGHBOR"),
                "Detection fixture missing in raw findings");
        require(!contains(effective, "FP_CORRELATED"),
                "Expected excluded case was not removed");
        require(contains(effective, "TP_NEIGHBOR"),
                "A real NPE next to the exception was suppressed");
        require(contains(effective, "TP_OTHER_RULE"),
                "A different rule in the same file was suppressed");
        require(contains(effective, "TP_OTHER_FILE"),
                "A real NPE in another file was suppressed");

        System.out.println("PASS: excluded finding is hidden");
        System.out.println("PASS: three required findings remain visible");
    }
}
```

### 15.1. Chạy đúng và sai có chủ đích

```bash
javac PolicyScopeDemo.java

# Policy chính xác: dự kiến PASS.
java PolicyScopeDemo

# Policy quá rộng: dự kiến ném AssertionError, exit code khác 0.
java PolicyScopeDemo broad
```

Kết quả dự kiến với policy **chính xác**:

```text
PASS: excluded finding is hidden
PASS: three required findings remain visible
```

Với đối số `broad`, test sẽ **không** tới hai dòng PASS; nó ném `AssertionError` với thông điệp:

```text
A real NPE next to the exception was suppressed
```

Runtime có thể in thêm stack trace (và tên file/dòng) tùy JDK. Điều quan trọng là **lỗi test được phát hiện tại positive control**, không phải tại trường hợp ngoại lệ. Nếu chỉ kiểm tra `FP_CORRELATED` biến mất, cả policy đúng và sai đều pass.

### 15.2. Mô phỏng trên **không chứng minh analyzer thật phát hiện lỗi**

`raw` trong chương trình là danh sách được viết sẵn. Nó giúp kiểm tra **thuật toán lọc chính sách**, nhưng **không kiểm tra** khả năng phân tích CFG, taint, NPE hoặc classpath của một công cụ SAST thực. Để dùng kết quả trong CI, phải lấy findings từ **lượt quét thực** và có kiểm tra rằng scanner xử lý **các fixture nguy hiểm** theo kỳ vọng.

Một test hoàn chỉnh cần hai đầu vào được kiểm soát:

1. **Fixture Java có bug thật**, được biên dịch/quét trong cấu hình xác định, từ đó tạo raw finding cần có.
2. **Policy**, áp dụng trên raw findings đó; test xác minh finding cần giữ vẫn còn trong effective findings và thực sự làm gate chặn.

### 15.3. Nếu công cụ không có raw findings riêng thì sao?

Có thể chạy **hai lượt đối chứng** trong project test riêng, nếu sản phẩm cho phép: một lượt không bật ngoại lệ để kiểm tra rule bắt lỗi thật, một lượt bật ngoại lệ để xem finding cụ thể có bị loại và positive controls còn giữ không. Cần chắc chắn **hai lượt có cùng phiên bản analyzer, classpath và entry points**. Nếu không thể tách, hãy mô tả trung thực **giới hạn khả năng kiểm chứng**, không suy diễn rằng chỉ nhìn báo cáo sau policy đã xác minh detection layer.

## 16. Kiểm thử cả policy và analyzer khi nâng phiên bản

Một nâng cấp tool/JDK/library có thể làm thay đổi **raw findings**, **fingerprint** hoặc **ý nghĩa rule**. Ví dụ analyzer mới hiểu quan hệ `flag == 1 ⇒ message != null` và không còn báo FP trước đây; lúc đó exception tương ứng trở nên **không cần thiết**. Hoặc thư viện scanner đổi cách nối SQL taint qua `StringBuilder`, khiến một positive fixture từng được báo giờ biến mất.

### 16.1. Cách so sánh hợp lý

| Trước nâng cấp | Sau nâng cấp | Cần kiểm chứng |
| --- | --- | --- |
| FP được suppress | Raw FP biến mất vì analyzer tinh hơn | Xóa/review ngoại lệ cũ, kiểm tra positive controls vẫn có. |
| Required TP được báo | Required TP vẫn được báo | Kiểm tra rule, sink và gate vẫn match đúng; không chỉ đếm tổng. |
| Required TP được báo | Required TP biến mất | Triage hồi quy rule/model/scope trước khi phê duyệt. |
| Finding đổi ID/fingerprint | Baseline không match hoặc match nhầm | Rà lại identity/scope, không tự wildcard để giữ CI xanh. |
| Chưa có rule mới | Tool mới phát thêm finding hợp lệ | Review, không suppress hàng loạt chỉ vì số findings tăng. |

### 16.2. Đầu ra nên có khả năng tái lập

Lưu cùng báo cáo (theo quy trình phù hợp) ít nhất **source revision**, JDK, công cụ + phiên bản, rule set, library models, classpath/module path, generated artifacts, entry points, analysis budget, tập exceptions và baseline version. Điều này cho phép phân biệt **chất lượng mã thay đổi** với **phạm vi hoặc behavior của analyzer thay đổi**.

### 16.3. Mutation test giúp phát hiện rule đã bị vô hiệu

Nếu một checker được nâng cấp và số findings giảm, hãy thử một **fixture có NPE thật** và một **fixture có SQL injection thật** trong môi trường test. Nếu cả hai cũng biến mất khỏi raw findings, điều đó là tín hiệu cần điều tra dù việc giảm cảnh báo thật ở code sản phẩm có vẻ tích cực.

Đừng kết luận ngay "analyzer regression" nếu fixture có thay đổi tiền điều kiện hoặc rule không còn được cấu hình: kết quả có thể do **khác biệt môi trường hoặc chính sách**, điều mà test runner nên ghi rõ.

## 17. Quản trị ngoại lệ: không chỉ là cấu hình kỹ thuật

### 17.1. Phân biệt lỗi đã được chấp nhận và cảnh báo sai

Đội phát triển nên dùng **nhãn lý do khác nhau**:

- **`FALSE_POSITIVE`**: đã có lập luận rằng đường lỗi không khả thi hoặc rule hiểu sai code/môi trường trong phạm vi đã nêu.
- **`ACCEPTED_RISK`**: đường lỗi hoặc rủi ro có thể có thật, nhưng quyết định trì hoãn/cho phép theo quy trình quản trị và biện pháp giảm nhẹ.
- **`OUT_OF_SCOPE`**: code/thuộc tính nằm ngoài phạm vi quét có tuyên bố rõ, không tự mang nghĩa an toàn.
- **`BASELINED`**: finding cũ được quản lý như nợ kỹ thuật, chưa được sửa.

Các nhãn là **phân loại khái niệm**. Không nên biến mọi finding gây khó khăn thành “false positive” để làm KPI sạch hơn.

### 17.2. Vòng đời ngoại lệ

```mermaid
flowchart TD
    A["Cảnh báo cần ngoại lệ"] --> B["Triage và viết bằng chứng"]
    B --> C{"FP, risk hay out-of-scope?"}
    C --> D["Giới hạn rule, location, entry và thời hạn"]
    D --> E["Tạo negative và positive controls"]
    E --> F{"CI kiểm thử hai chiều PASS?"}
    F -- "Không" --> G["Thu hẹp/sửa policy hoặc model"]
    G --> E
    F -- "Có" --> H["Review/phê duyệt theo chính sách"]
    H --> I["Theo dõi khi code, tool, config thay đổi"]
    I --> J["Đến hạn: bỏ, gia hạn có căn cứ, hoặc sửa lỗi"]
```

### 17.3. Owner và ngày hết hạn không thay thế bằng chứng

Việc điền `owner` và `review_by` giúp tránh ngoại lệ không ai quản lý, nhưng **không đủ** để chứng minh nó đúng. Mỗi lần gia hạn cần xem **code còn cùng hành vi không, scope còn đúng không, tool có cải thiện không, positive controls còn pass không**, và nếu đây là accepted risk thì điều kiện giảm nhẹ có còn hiệu lực không.

### 17.4. Ngoại lệ bảo mật cần xem hiệu quả rủi ro

Một finding SQL injection thật không trở thành vô hại vì có waiver. Nếu code dùng giá trị client nối trực tiếp vào SQL, ưu tiên **sửa code bằng parameterization**. Một ngoại lệ tạm thời chỉ nên tồn tại theo quy trình chấp nhận rủi ro đã định, và **không được vô hiệu hóa khả năng phát hiện những SQL injection mới** trong cùng module.

## 18. Bảng kiểm lỗi thường gặp khi một exception làm CI "xanh"

| Dấu hiệu | Vì sao nguy hiểm | Kiểm thử khắc phục |
| --- | --- | --- |
| Chỉ có negative test, không có required finding | Có thể tắt toàn bộ rule mà test vẫn pass. | Thêm positive control cùng rule và gần vùng suppress. |
| Test chỉ nhìn exit code cuối | Scanner có thể không chạy hoặc script nuốt exit code. | Xác thực scan success, raw report, gate reason. |
| Exclusion theo `**/*` hoặc toàn package | Có thể ẩn những sink khác cùng phạm vi. | Thử bug thật **bên trong** vùng wildcard. |
| FP được loại nhưng finding khác cũng biến mất | Scope hoặc fingerprint match quá rộng. | Kiểm tra rule/location/identity riêng từng finding. |
| `@SuppressWarnings` được kỳ vọng chặn SAST | Tool có thể không hỗ trợ annotation/key đó. | Đối chiếu tool-specific docs và test hiệu lực thực. |
| Baseline tự động cập nhật mọi PR | Lỗi mới có thể bị công nhận là nợ cũ. | Test finding mới không được baseline che. |
| Generated source bị skip hoàn toàn | Có thể mất propagation hoặc sink. | Test đường source→sink đi qua mapper/generated code. |
| Công cụ báo `0 findings` nhưng có timeout | Phần code chưa quét không thể coi an toàn. | Fail/ghi incomplete; bổ sung diagnostics. |
| Thay severity làm gate xanh | Rule vẫn báo nhưng không chặn bug bắt buộc. | Kiểm tra cả finding hiện diện và gate FAIL. |
| Chỉ đo tổng số findings | Không biết finding nào mất, vì sao. | So sánh danh tính issue, loại rule và bằng chứng đường. |

Một ngoại lệ **hẹp** giúp tập trung công sức vào vấn đề thật; một ngoại lệ **quá rộng** có thể giảm cảnh báo giả nhưng đồng thời làm mất tín hiệu cần thiết. Cần **bằng chứng về cả hai mặt** trước khi cho phép merge thay đổi policy.

## 19. Bài tập tự kiểm tra: chứng minh cả trường hợp được loại và trường hợp phải báo

Với mỗi bài, hãy viết ít nhất **một test âm và một test dương**, xác định tầng kiểm tra (*raw finding, effective finding, quality gate*) rồi xem đáp án. Các đoạn mã là fixture độc lập; khi biên dịch thực tế cần đặt trong class và thêm import/dependency tương ứng.

### Bài 1 — Vì sao chỉ thử ngoại lệ là chưa đủ?

Một cấu hình tắt toàn bộ rule `NULL_DEREFERENCE` làm finding giả ở `ReportBuilder.render()` biến mất. Test hiện tại chỉ kiểm tra "không còn finding ở render()". Vì sao test này vẫn có thể PASS khi policy sai? Thêm một positive control.

### Bài 2 — Đường SQL không khả thi và đường bên cạnh

```java
static void check(Statement stmt, String input, int level)
        throws SQLException {
    if (level <= 0) return;
    if (level < 0) {
        stmt.executeQuery("SELECT * FROM users WHERE name='" + input + "'");
    }
    if (level > 0) {
        stmt.executeQuery("SELECT * FROM orders WHERE owner='" + input + "'");
    }
}
```

Giả sử `input` là source không tin cậy. Sink nào không khả thi, sink nào cần báo? Một suppression ở mức toàn method có phù hợp không?

### Bài 3 — Kiểm tra guard và phép gán lại

```java
static int read(String value, boolean clear) {
    if (value == null) return 0;
    if (clear) value = null;
    return value.length();
}
```

Có thể suppress cảnh báo tại `value.length()` chỉ vì method chứa guard null không? Nêu input gây lỗi và một negative control có guard đúng.

### Bài 4 — Short-circuit là ranh giới ngữ nghĩa

```java
boolean a(String s) { return s != null && s.length() > 0; }
boolean b(String s) { return s != null & s.length() > 0; }
```

Với `s = null`, function nào gây NPE? Tại sao một suppression dựa trên chuỗi cú pháp `s != null` có thể quá rộng?

### Bài 5 — Baseline và finding mới cùng file

Một file đã có một NPE được baseline từ tháng trước. Pull request mới thêm NPE khác ở method kế bên. Policy chỉ chặn findings mới. Hãy nêu oracle cho finding cũ và finding mới. Vì sao match baseline theo toàn file là nguy hiểm?

### Bài 6 — Accepted risk không phải false positive

Một API legacy thực sự còn nối dữ liệu HTTP vào SQL. Team tạm chấp nhận rủi ro trong một thời gian có phê duyệt. Nên gắn nhãn lý do gì? Positive control quan trọng nhất là gì?

### Bài 7 — `@SuppressWarnings` thuộc compiler hay mọi SAST?

```java
@SuppressWarnings("unchecked")
static java.util.List<String> cast(java.util.List raw) {
    return (java.util.List<String>) raw;
}
```

Chỉ với annotation này, có thể kết luận một rule SQL injection trong cùng class sẽ được suppress không? Bạn sẽ xác nhận hiệu lực như thế nào?

### Bài 8 — Code được sinh bị loại khỏi scope

Một generated mapper chép `request.name` từ DTO HTTP vào `query.name`. Sau đó code ứng dụng ghép `query.name` vào `Statement.executeQuery`. Nếu chính sách bỏ cả implementation mapper khỏi data-flow model, điều gì có thể xảy ra? Test dương cần đi qua những bước nào?

### Bài 9 — `PreparedStatement` và cấu trúc SQL

```java
String sql = "SELECT id FROM users ORDER BY " + userColumn;
PreparedStatement ps = connection.prepareStatement(sql);
```

Có thể loại cảnh báo SQL injection chỉ vì thấy `PreparedStatement` không? Ca âm tương ứng cho giá trị SQL tham số hóa nên có dạng gì?

### Bài 10 — Test raw finding và effective finding

Analyzer đã sinh một finding NPE thật trong raw report. Sau policy, finding không còn trong effective report và CI pass. Vấn đề nằm ở tầng nào? Nếu raw report đã không có finding ấy thì hướng điều tra khác ra sao?

### Bài 11 — CI chỉ kiểm tra exit code

Một script chạy `scanner scan || true` rồi kiểm tra `exit code == 0`. Có thể dùng nó để khẳng định rule vẫn chặn bug thật không? Hãy đề xuất hai điều kiện bổ sung.

### Bài 12 — Đổi phiên bản analyzer làm FP biến mất

Analyzer mới có thể chứng minh `status == 1 ⇒ text != null`, nên raw FP cũ không còn. Test cũ đòi "finding FP bị suppress" và FAIL vì không tìm thấy issue cần suppress. Nên sửa test/policy như thế nào mà không làm mất required cases?

### Bài 13 — Reflection và entry point khác nhau

Một class bị loại khỏi scope vì không có lời gọi tường minh từ `main`, nhưng production dùng `Class.forName` để nạp và gọi class ấy với input từ client. Có thể kết luận class thật sự ngoài phạm vi runtime không? Phép kiểm thử nào cần có?

### Bài 14 — Ngoại lệ theo số dòng

Ngoại lệ được gắn vào dòng 42. Sau refactor, finding cũ chuyển xuống dòng 43, còn dòng 42 chứa một NPE mới. Điều gì có thể xảy ra với suppression? Chọn một cách tăng độ bền và một positive control.

### Bài 15 — Positive control nằm ngoài wildcard

Policy loại tất cả findings trong `src/main/java/legacy/**`. Team tạo một positive control trong `src/test/java/`. Test thấy finding ở `src/test` vẫn báo nên công bố policy an toàn. Vì sao kết luận chưa đủ?

### Bài 16 — Kết quả `UNKNOWN` và không có findings

CI báo `0 effective findings`, nhưng scan có 2 unresolved library targets và 14 paths bị cắt do timeout. Có thể tuyên bố "đã chứng minh module không có lỗi" không? Nên ghi trạng thái gì và test nào bị ảnh hưởng?

### Bài 17 — Gate không fail dù finding còn

Raw và effective report đều chứa `SQL_INJECTION` trong một fixture bắt buộc chặn, nhưng CI vẫn xanh vì severity bị đổi từ High xuống Info. Positive control đã pass chưa? Cần kiểm tra tầng nào?

### Bài 18 — Nhiều rule trong cùng một file

Một finding NPE được chứng minh FP; cùng file có một finding `SQL_INJECTION` thật. Team đề xuất suppression mọi rule ở file để loại NPE. Viết điều kiện match ngoại lệ đúng và expected outcome cho SQL injection.

<details>
<summary>Đáp án và giải thích</summary>

1. Vì tắt cả rule cũng làm finding giả biến mất. Thêm `unguarded(String s) { return s.length(); }` với entry cho phép `null`; yêu cầu raw finding NPE tồn tại và gate chặn nó dù ngoại lệ ở `render()` còn hoạt động.
2. Với guard đầu, đường vào sink thứ nhất có PC `level > 0 ∧ level < 0`, **UNSAT**. Sink thứ hai có đường `level > 0` **khả thi** và nối input vào SQL. Chỉ loại finding ở sink thứ nhất nếu analyzer chưa chứng minh được; suppression toàn method sẽ che bug thật ở sink thứ hai.
3. Không. Với `value = "ok", clear = true`, phép gán `value = null` sau guard gây NPE tại `length()`. Negative control: `if (value == null) return 0; return value.length();` không có phép gán lại.
4. `a(null)` trả `false` nhờ `&&`. `b(null)` ném NPE vì `&` đánh giá vế phải. Chỉ có text `s != null` không chứng minh an toàn; cần phân tích **toán tử và thứ tự đánh giá**.
5. Finding baseline cũ có thể không chặn theo policy nhưng phải được ghi nhận là nợ cũ; finding **mới** phải xuất hiện và chặn. Baseline theo toàn file có thể che finding mới.
6. Gắn `ACCEPTED_RISK`, không ghi là FP. Nêu owner, thời hạn và kiểm soát giảm nhẹ. Positive control: một SQL injection mới **cùng rule, gần hoặc trong module** vẫn phải được phát hiện/chặn.
7. Không. `@SuppressWarnings("unchecked")` thường liên quan compiler warning về generic cast; rule SAST khác phụ thuộc tool. Xác nhận bằng rule docs và test một fixture SQL injection cùng class: finding phải còn ở raw/effective nếu rule được bật và không có ngoại lệ phù hợp.
8. Có thể **bỏ sót taint propagation** và không báo SQL injection ở sink. Positive control: source HTTP → mapper generated → field của query DTO → nối SQL text → `Statement.executeQuery`, yêu cầu raw finding và gate chặn.
9. Không. `userColumn` được nối vào **cấu trúc SQL** trước `prepareStatement`. Negative control: SQL template hằng có placeholder `?`, dùng `PreparedStatement.setString(1, input)` cho **giá trị**, không nối vào SQL text.
10. Nếu raw có nhưng effective không có, xem **suppression/baseline/filter**; nếu effective có nhưng gate pass, xem **quality gate**. Nếu raw không có, kiểm tra rule enabled, scope, entry point, library model, analyzer limits và khả năng FN.
11. Không. `|| true` có thể nuốt lỗi. Cần xác nhận scanner thực sự chạy và fixture đã được phân tích; required raw finding có đúng rule/sink; finding còn effective và gate thật sự fail theo policy.
12. Nếu FP không còn raw, **xóa ngoại lệ đã lỗi thời** hoặc cập nhật oracle cho phép raw FP vắng mặt, đồng thời yêu cầu required positive finding vẫn có và chặn. Không tạo FP giả chỉ để test suppression pass.
13. Không. Reflection có thể nạp class ngoài call graph tĩnh. Cần thêm target artifact, class loader/config và fixture gọi qua `Class.forName` tới hành vi được yêu cầu phát hiện, rồi kiểm tra raw/effective report.
14. Suppression theo số dòng có thể **không còn ẩn finding cũ** và **ẩn nhầm finding mới**. Ưu tiên match hẹp theo rule + method + issue identity/fingerprint (nếu tool hỗ trợ) và test NPE mới ngay dòng/khu vực lân cận vẫn được báo.
15. Positive control nằm ngoài wildcard chỉ chứng minh rule có thể chạy **ngoài vùng excluded**. Cần đặt thêm bug thật **bên trong `legacy/**` nhưng không thuộc lý do ngoại lệ**; nếu chính sách không thể phân biệt, phải thừa nhận toàn vùng đó không được bảo vệ và đánh giá lại thiết kế policy.
16. Không. Kết quả là `INCOMPLETE`/`UNKNOWN` với vùng chưa kiểm tra. Ca positive control có thể FAIL do scope/coverage thiếu, không thể ghi là code an toàn. Cần model unresolved calls, điều chỉnh giới hạn hoặc báo cáo thiếu bao phủ.
17. **Chưa pass đầy đủ.** Detection có thể pass và suppression có thể không che, nhưng **quality gate không chặn**. Cần sửa severity threshold/exit policy và test gate FAIL với fixture bắt buộc.
18. Match đúng **rule NPE + vị trí/fingerprint cụ thể + lý do**; không suppress mọi rule của file. SQL injection khác phải còn ở raw findings, effective findings và chặn CI theo policy.

</details>

## 20. Tổng kết: một ngoại lệ chỉ đáng tin khi hàng rào phát hiện vẫn hoạt động

**Trường hợp được loại** và **trường hợp vẫn phải bị phát hiện** là **hai nghĩa vụ kiểm thử bổ sung cho nhau**. Với mỗi suppression, file exclusion, baseline hoặc thay đổi severity/rule, cần chứng minh ngoại lệ **đúng phạm vi**, đồng thời giữ một **positive control có lỗi thật cùng loại, càng gần ranh giới ngoại lệ càng tốt**. Không có cảnh báo hoặc CI xanh không tự chứng minh kết quả an toàn nếu scanner chưa chạy, rule bị tắt hoặc phân tích chưa hoàn tất.

Trong Java, hãy xây oracle từ **đường điều khiển khả thi, trạng thái nullness, luồng source–sink và ngữ nghĩa API**. Phân biệt `PreparedStatement` tham số hóa giá trị với SQL text nối chuỗi; phân biệt dereference sau guard đúng với NPE có thể xảy ra sau phép gán lại. Nếu analyzer cải thiện và một FP không còn xuất hiện, hãy **xóa ngoại lệ lỗi thời**, không giữ test phụ thuộc vào việc công cụ phải tiếp tục báo sai.

Khi đưa phân tích tĩnh vào **IDE, build và CI**, hãy kiểm tra riêng **raw findings, effective findings, quality gate và incomplete status**, dùng fixture âm/dương và mutation test làm hàng rào hồi quy, lưu bằng chứng và phiên bản policy để tái lập. Ngoại lệ tốt giúp giảm nhiễu mà không làm mất khả năng phát hiện lỗi thật; **đó mới là tiêu chí thành công**, thay vì chỉ đếm số findings đã biến mất.
