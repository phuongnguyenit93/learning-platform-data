# Phân biệt severity, priority, confidence và rank theo từng công cụ

Khi một bộ phân tích tĩnh Java phát hiện khả năng `NullPointerException`, SQL injection hay resource leak, báo cáo có thể hiển thị những nhãn như **High**, **Warning**, **Priority 1**, **Confidence: Medium**, **Rank 4** hoặc một điểm số. Chúng thoạt nhìn đều giống cách trả lời câu hỏi “lỗi này nghiêm trọng đến đâu?”, nhưng thực chất có thể đo **những thuộc tính khác nhau**. Đặc biệt, **cùng một con số không có nghĩa giống nhau giữa các công cụ**, và **một cảnh báo có tác động lớn chưa chắc có bằng chứng chắc chắn**.

Chủ đề **“Phân biệt severity, priority, confidence và rank theo từng công cụ”** thuộc chương **Đọc và xác minh kết quả** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Bài học kết nối kiến thức phân tích tĩnh mã nguồn/bytecode, CFG, dataflow, symbolic execution, taint analysis với công việc thực tế: **đọc finding, kiểm tra đường lỗi, nhận diện false positive, sắp thứ tự sửa lỗi và dùng kết quả trong IDE, build, CI**.

**Nguyên tắc quan trọng:** Không chuẩn hóa các thang điểm bằng cách chỉ nhìn tên cột. Hãy xác định **định nghĩa do phiên bản công cụ công bố**, **đối tượng được chấm điểm** (rule, finding hay kết quả chạy), **chiều thang đo**, **giả định phân tích** và **chính sách ưu tiên của nhóm**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích đúng **severity**, **priority**, **confidence** và **rank**, nêu ví dụ chúng có thể mâu thuẫn bề ngoài nhưng không hề mâu thuẫn về ý nghĩa.
2. Phân biệt **metadata của rule**, **thuộc tính của một finding cụ thể** và **mức ưu tiên của backlog do nhóm quyết định**.
3. Đọc thận trọng các cách gắn nhãn thường gặp trong **SpotBugs, PMD, Checkstyle, SonarQube, CodeQL, Semgrep** và định dạng trao đổi như **SARIF**.
4. Giải thích vì sao `Priority 1` của công cụ này **không** bằng `Rank 1`, `Severity: High` hoặc `Confidence: High` của công cụ khác.
5. Xác minh một cảnh báo Java từ **source → đường điều khiển/dữ liệu → lỗi/sink → tác động** trước khi quyết định sửa, nâng ưu tiên, suppress hoặc chấp nhận rủi ro.
6. Thiết kế quy tắc chuyển đổi metadata và quality gate trong CI mà không làm mất nghĩa của dữ liệu gốc.

## 2. Bốn khái niệm: bốn câu hỏi khác nhau

| Khái niệm | Câu hỏi cốt lõi | Đối tượng được nói đến | Ví dụ diễn giải |
| --- | --- | --- | --- |
| **Severity** (*mức độ nghiêm trọng*) | **Nếu vấn đề thật và xảy ra, hậu quả có thể lớn tới đâu?** | Loại vấn đề, rule hoặc finding sau khi xét ngữ cảnh | Lộ dữ liệu nhạy cảm có thể tác động cao |
| **Priority** (*mức ưu tiên*) | **Nhóm nên xử lý việc này trước hay sau?** | Rule theo chính sách công cụ hoặc ticket/backlog của nhóm | Sửa trước đợt phát hành vì endpoint đang mở cho khách hàng |
| **Confidence** (*mức tin cậy*) | **Bằng chứng về việc finding là lỗi thật mạnh tới đâu?** | Detector, rule hoặc finding; tùy công cụ | Có đường chạy và đầu vào tái hiện lỗi → tin cậy cao |
| **Rank** (*hạng/điểm xếp thứ tự*) | **Hệ thống xếp các finding theo quy tắc/thang đo nào?** | Một hệ thống xếp hạng riêng của công cụ | Rank nhỏ hơn có thể đáng chú ý hơn trong một công cụ, nhưng công cụ khác có thể dùng chiều ngược lại |

Đây là **khung khái niệm để đọc báo cáo**, không phải cam kết mọi sản phẩm định nghĩa đúng như bảng. Chẳng hạn một công cụ gọi “priority” là mức ưu tiên **mặc định của rule**, trong khi tổ chức gọi “priority” là **thứ tự xử lý ticket**. Hai thứ cùng tên nhưng khác chủ sở hữu và ý nghĩa.

### 2.1. Severity không phải xác suất xảy ra

Một lỗ hổng lý thuyết cho phép đọc dữ liệu cá nhân của toàn bộ khách hàng có **tác động tiềm năng cao**, dù analyzer chưa chắc chứng minh được đường khai thác. Khi đó severity có thể cao, confidence có thể thấp hoặc chưa xác định. Không có mâu thuẫn: một giá trị nói về **hậu quả có điều kiện**, một giá trị nói về **bằng chứng**.

### 2.2. Priority không phải tên khác của severity

Một cảnh báo có severity trung bình nhưng xảy ra trên đường xử lý chính, đang gây lỗi production và có bản sửa đơn giản có thể được xử lý **trước** một cảnh báo severity cao nhưng chưa xác minh đường tới được. Ngược lại, một cảnh báo mức cao mà ảnh hưởng tới hệ thống thanh toán hoặc dữ liệu nhạy cảm có thể phải được điều tra khẩn cấp **ngay cả khi confidence thấp**.

### 2.3. Confidence không phải phép bảo đảm toán học mặc định

Nhãn `HIGH` hay `MEDIUM` thường là **phân loại của công cụ**, không tự mang nghĩa xác suất được hiệu chuẩn như “90% finding là lỗi thật”. Muốn diễn giải thành xác suất phải có cơ chế đánh giá/thống kê được công bố và phù hợp với tập dự án đang xét.

### 2.4. Rank là một quy ước xếp hạng

Rank có thể được tính từ bug pattern, priority nội bộ, confidence, heuristic hoặc các thuộc tính khác. **Không có một công thức rank liên công cụ**. Ngay cả khi hai sản phẩm cùng dùng số 1–20, không được tự ánh xạ `rank = 3` của sản phẩm này sang mức severity của sản phẩm kia.

## 3. Mô hình bốn chiều cho một finding

Xét một cảnh báo `F`:

```text
F = {
  rule identity,
  location and evidence,
  severity assessment,
  detector confidence / precision metadata,
  tool-specific rank or rule priority,
  team triage priority,
  analysis scope and version
}
```

Một cách suy nghĩ hữu ích:

```text
                    Finding F
                        |
       +----------------+-----------------+
       |                |                 |
   CONSEQUENCE       EVIDENCE        ACTION ORDER
    Severity         Confidence        Priority
       |                |                 |
       +----------------+-----------------+
                        |
               TOOL SORTING SIGNAL
                  Rank (nếu có)
```

Hình trên **không** nói rank được tính bằng ba giá trị còn lại; chỉ nhấn mạnh rank là một **tín hiệu bổ sung**, không thay thế ý nghĩa từng chiều.

### 3.1. Một bảng tình huống minh họa

Các nhãn sau là **đánh giá giả định cho bài học**, không phải kết quả của công cụ thật:

| Finding | Severity nếu thật | Confidence | Priority xử lý gợi ý | Lý do |
| --- | --- | --- | --- | --- |
| HTTP request ghép thẳng vào SQL chạy bằng `Statement` | Cao | Cao khi đường source–sink rõ ràng | Khẩn nếu endpoint lộ ra ngoài | Nguy cơ tác động cao và bằng chứng mạnh |
| Có thể XSS qua renderer thư viện chưa có model | Cao | Thấp/chưa rõ | **Điều tra sớm** | Tác động cao nhưng cần xác minh ngữ nghĩa renderer |
| NPE tái hiện trong thao tác người dùng thường xuyên | Trung bình (tùy tác động) | Cao | Cao | Lỗi đang ảnh hưởng thực tế, có đầu vào tái hiện |
| Dead store ở một test fixture | Thấp | Cao | Thấp | Dễ xác nhận nhưng tác động nhỏ |
| Rò rỉ secret trong log chỉ bật ở môi trường không xác định | Có thể cao | Chưa rõ | Cần kiểm tra cấu hình triển khai | Thiếu thông tin về đường chạy và nơi nhận log |

Điểm quan trọng: **Confidence cao không kéo severity lên cao**; **severity cao không tự chứng minh finding đúng**. Priority là quyết định thực tế dựa trên cả hai cùng ngữ cảnh vận hành.

## 4. Một nhãn có thể thuộc rule, finding hay cấu hình

Trước khi so sánh công cụ, cần biết **giá trị được gán ở tầng nào**.

### 4.1. Rule-level metadata

Ví dụ một rule phát hiện dereference receiver có thể null được định nghĩa:

```text
Rule ID: EXAMPLE-NULL-DEREF
Category: Correctness
Default severity: Medium
Default confidence/precision: High
Description: Detect a possible null dereference
```

Các nhãn này là **mặc định hoặc mô tả khả năng của loại detector**, không nói rằng mọi finding do rule phát ra đều có hậu quả/cơ sở chứng cứ giống hệt.

### 4.2. Finding-level evidence

Một rule nullability có thể phát hai finding khác nhau:

```java
static int definiteFailure() {
    String s = null;
    return s.length();
}

static int possibleFailure(String s, boolean clear) {
    if (clear) {
        s = null;
    }
    return s.length();
}
```

Finding thứ nhất có một phép gán null rõ ràng trên đường tới phép dùng, nếu phương thức được gọi. Finding thứ hai có đường gây NPE khi `clear == true`, nhưng còn phụ thuộc đầu vào và khả năng caller tới điểm này. Một analyzer có thể đưa ra **độ chắc chắn của trạng thái tại điểm sử dụng** hoặc chỉ hiển thị **mức độ chung của rule**; không nên tự chuyển rule-level confidence thành xác suất cho từng finding.

### 4.3. Organization-level priority

Nhóm vận hành có thể tạo ticket:

```text
Issue: NPE in payment confirmation
Tool severity: Medium
Tool confidence: High
Tool rank: not available
Team priority: P0 (production impact)
Owner: payment team
Deadline: immediate mitigation
```

`P0` trong ticket là **ký hiệu do tổ chức đặt ra**, không phải `priority=0` do analyzer công bố. **Giữ riêng hai trường** để lần sau không làm méo dữ liệu.

### 4.4. Profile và phiên bản có thể đổi nhãn

Severity được cấu hình override, rule được bật/tắt, threshold được chỉnh, hoặc rule package được cập nhật đều có thể làm báo cáo đổi mà **code không đổi**. Vì vậy phải lưu ít nhất **application commit, analyzer version, rule pack, profile, scope và kết quả có timeout/skip hay không**.

## 5. Ví dụ Java xuyên suốt: cùng một lỗi, bốn chiều đánh giá

Giả sử ứng dụng có endpoint nhận tên người dùng rồi xây truy vấn:

```java
// Minh họa trong lớp có import JDBC và HttpServletRequest phù hợp.
static void search(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    if (name == null) {
        return;
    }

    String sql =
            "SELECT id FROM customers WHERE display_name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            System.out.println(result.getLong("id"));
        }
    }
}
```

Trong mô hình taint thông dụng:

```mermaid
flowchart TD
    A["HttpServletRequest.getParameter(name)<br/>UNTRUSTED source"] --> B["name"]
    B --> C["Nối vào SQL text"]
    C --> D["Statement.executeQuery(sql)<br/>SQL sink"]
    D --> E["Finding candidate: SQL injection"]
```

Ở đây có đường **input không tin cậy → nối chuỗi SQL → API thực thi SQL**. Trên phương diện bảo mật, dữ liệu người dùng có thể ảnh hưởng cú pháp câu SQL; nguy cơ SQL injection cần được xử lý. Tuy nhiên, bốn chiều đánh giá vẫn khác nhau:

1. **Severity:** Nếu có thể thao túng truy vấn để đọc/sửa dữ liệu, hậu quả có thể cao. Mức thực tế còn phụ thuộc quyền database, dữ liệu, cơ chế phòng vệ và khả năng khai thác.
2. **Confidence:** Có nguồn dữ liệu do client kiểm soát, phép nối và SQL sink rõ ràng; bằng chứng mạnh hơn trường hợp chỉ suy từ tên API, nhưng cần xét tính khả thi của đường đi và các lớp kiểm soát khác.
3. **Priority:** Nếu endpoint public và truy vấn chạm dữ liệu khách hàng, cần ưu tiên cao; nếu đoạn mã chỉ là mẫu thử không deploy, thứ tự xử lý có thể khác.
4. **Rank:** Con số xuất hiện trong báo cáo phụ thuộc công cụ và không được suy ra chỉ từ ba nhận định trên.

### 5.1. Cách sửa để thay đổi đúng điều kiện bảo mật

```java
static void searchSafely(HttpServletRequest request, Connection connection)
        throws SQLException {
    String name = request.getParameter("name");
    if (name == null) {
        return;
    }

    String sql = "SELECT id FROM customers WHERE display_name = ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, name);
        try (ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                System.out.println(result.getLong("id"));
            }
        }
    }
}
```

`PreparedStatement` với placeholder tách **giá trị tham số** khỏi **cú pháp SQL** trong ví dụ này. Dữ liệu `name` vẫn do client cung cấp, nhưng không còn được ghép trực tiếp thành token SQL ở vị trí giá trị này.

Nếu một bộ phân tích vẫn báo “người dùng nối thẳng vào SQL text” cho đoạn `searchSafely`, cần kiểm tra **rule/sink model** và đường chứng cứ; không nên tự giảm severity để né cảnh báo sai. Cũng không được kết luận đã giải quyết mọi vấn đề bảo mật: phân quyền, giới hạn truy vấn, logging và cấu hình database vẫn là vấn đề riêng.

### 5.2. So với cảnh báo NPE

```java
static int labelLength(String label, boolean clear) {
    if (label == null) {
        return 0;
    }
    if (clear) {
        label = null;
    }
    return label.length();
}
```

Với đầu vào `label = "abc", clear = true`, phép dereference ném `NullPointerException`. Một detector có thể cung cấp đường `label != null → clear → label = null → length()`. Đây là **bằng chứng lỗi mạnh**, nhưng hậu quả thường khác đường SQL injection. Cần xem endpoint, xử lý ngoại lệ và tác động nghiệp vụ để chọn severity/priority.

## 6. “Theo từng công cụ”: không có thang chung

**Bảng sau là hướng dẫn đọc theo khái niệm và các quy ước thường gặp**, không phải bảng chuyển đổi chuẩn. Tên trường, phạm vi nhãn và UI có thể thay đổi giữa các phiên bản và chế độ sản phẩm. Với công cụ thực tế, hãy xác minh tài liệu/metadata **đúng phiên bản đang chạy**.

| Công cụ/định dạng | Tín hiệu thường gặp | Cách đọc thận trọng | Không được đồng nhất |
| --- | --- | --- | --- |
| **SpotBugs** | Bug pattern, **priority**, **rank** | Priority/phân loại mức cảnh báo và rank dùng cho sắp xếp; quy ước rank nhỏ thường đáng chú ý hơn | Rank không phải CVSS, không phải xác suất lỗi thật |
| **PMD** | **Rule priority** thường có thang 1–5 | Priority mô tả mức mặc định của **rule**; số nhỏ thường ưu tiên cao hơn trong thang này | Không tự thành độ ưu tiên ticket hay finding confidence |
| **Checkstyle** | **Severity** như `error`, `warning`, `info` (và mức bỏ qua nếu cấu hình hỗ trợ) | Phần lớn phục vụ mức cảnh báo/vi phạm quy ước theo module kiểm tra | Một `error` style không tự bằng lỗ hổng runtime nghiêm trọng |
| **SonarQube** | Severity/impact theo mô hình chất lượng và **phiên bản**; quality gate và trạng thái issue | Đọc đúng kiểu issue, software quality, impact và profile đang dùng; mô hình cũ/mới có thể khác | Severity hiển thị không tự là confidence hay team priority |
| **CodeQL** | Query metadata như severity, precision, security-severity với các ý nghĩa riêng | `precision` là metadata về độ chính xác kỳ vọng của **query**; đánh giá security impact qua thuộc tính thích hợp | `precision` không tự là xác suất cho từng alert; `security-severity` không phải rank |
| **Semgrep** | Severity ở rule/finding; có thể có confidence trong metadata tùy ruleset và sản phẩm | Đọc rule metadata, mode và thông tin evidence thực tế | Một nhãn severity không xác nhận đường khai thác |
| **SARIF** | Trường `level`, `rank`, rule metadata và tool-specific properties | Là định dạng trao đổi kết quả; các trường có định nghĩa riêng và có thể thiếu | Không tự ánh xạ `rank` sang SpotBugs rank hoặc PMD priority |

### 6.1. SpotBugs: priority và rank phải đọc riêng

SpotBugs (kế thừa hệ sinh thái FindBugs) có các loại cảnh báo/bug patterns và các giá trị **priority** kiểu high/normal/low/experimental ở các biểu diễn thường gặp. Nó cũng có **bug rank**, thường dùng thang **1–20 với số nhỏ là đáng chú ý hơn**.

Ví dụ minh họa về cách đọc:

```text
Bug pattern: possible null dereference
Priority label: High
Bug rank: 4
Location: Example.java:42
```

Không nên phát biểu “rank 4 nghĩa là độ tin cậy 80%” hay “priority High nghĩa là ticket P0”. Rank ở đây là **điểm xếp hạng theo logic của công cụ**, không phải phép đo tỷ lệ lỗi thật trên tập dữ liệu của doanh nghiệp.

Trong báo cáo cụ thể, cần kiểm tra **rank có gắn trên bug instance hay pattern**, priority hiển thị ở API/CLI nào và cấu hình lọc/rank threshold có được sử dụng không. Một kết quả xuất sang định dạng khác có thể không giữ đầy đủ tên trường.

### 6.2. PMD: rule priority không phải urgency của mỗi issue

Trong các phiên bản/quy ước phổ biến của PMD, priority của rule có thang **1–5**, với **1 thường là cao nhất**. Ví dụ:

```text
Rule: ExamplePoorPractice
Rule priority: 3
Finding: SomeClass.java:58
```

Không có căn cứ để suy ra bug ở `SomeClass` **phải** được sửa trước mọi rule priority 4; đó là tín hiệu mặc định của rule và cách nhóm cấu hình kiểm tra. Trường hợp test file, generated source hoặc đoạn mã không deploy có thể có mức ưu tiên xử lý khác.

**Một PMD rule mang priority 1 không tương đương một SpotBugs bug rank 1.** Chúng thuộc thang và thuật toán khác.

### 6.3. Checkstyle: severity thường nói về mức thông điệp

Checkstyle thường phục vụ kiểm tra **quy ước và cấu trúc mã nguồn Java**. Các mức như `error`, `warning`, `info` có thể điều khiển cách phát thông điệp và hành vi build tích hợp.

Ví dụ style finding `error` do thiếu dấu ngoặc hoặc đặt tên sai quy ước **không đồng nghĩa** với khả năng lộ dữ liệu khách hàng. Mức severity của thông điệp phải được đọc trong phạm vi **rule Checkstyle** đang xét.

### 6.4. SonarQube: chú ý thế hệ mô hình issue

SonarQube có nhiều phiên bản và mô hình biểu diễn **severity/impact**; một số tài liệu, tích hợp hoặc bản cũ sử dụng các mức như **Blocker, Critical, Major, Minor, Info**, trong khi các mô hình mới có thể phân loại **mức tác động theo software quality** và cách biểu diễn khác.

Vì vậy, không nên tự đặt một bảng bất biến:

```text
Sonar severity = SpotBugs priority = PMD priority
```

Hãy xem **tool version, issue type/quality attribute, rule profile, impact severity, điều kiện quality gate**. Không có quality gate failure **không** có nghĩa “không có security issue”; gate chỉ kiểm tra các điều kiện thực sự được cấu hình.

### 6.5. CodeQL: precision khác severity và security-severity

Với CodeQL, truy vấn có thể công bố **metadata về độ chính xác kỳ vọng** (*precision*, ví dụ các mức như `very-high`, `high`, `medium`, `low`), cùng **mức độ ảnh hưởng của problem** và metadata liên quan **security severity** cho truy vấn bảo mật.

Cần phân biệt:

| Tín hiệu | Câu hỏi gần đúng |
| --- | --- |
| `@precision` ở query | “Query này nhìn chung có khả năng báo đúng cao tới đâu theo đánh giá của tác giả/đơn vị duy trì?” |
| `@problem.severity` | “Vấn đề mà query báo được phân loại ảnh hưởng ở mức nào?” |
| `@security-severity` | “Mức nghiêm trọng bảo mật của loại vấn đề theo thang security của công cụ là gì?” |
| Path trace/result | “Finding này đi theo đường nguồn–đích/điều kiện nào?” |

Một query `@precision high` không chứng minh **mọi alert của query đều là lỗi thật**, cũng không làm cho tác động security tự thành cao. Khi đưa kết quả vào backlog, cần xác minh từng đường đi quan trọng.

### 6.6. Semgrep: severity của rule và confidence tùy metadata

Semgrep thường có mức **severity** như `ERROR`, `WARNING`, `INFO` trong thông tin rule; các ruleset hoặc sản phẩm có thể cung cấp thêm metadata như **confidence** hoặc phân loại bảo mật.

Không phải mọi rule đều có confidence và không nên tự điền “High” cho trường bị thiếu. Các chế độ như **pattern matching**, **taint analysis** và những khả năng liên phương thức có thể khác về nguồn bằng chứng, phiên bản và phạm vi triển khai. Việc rule ghi `ERROR` không tự nói nó đã chứng minh một đường khai thác.

### 6.7. SARIF: định dạng trao đổi, không phải một công cụ chấm điểm thống nhất

SARIF được dùng để trao đổi kết quả giữa nhiều công cụ. Trong SARIF 2.1.0, `result.level` là mức thông điệp (ví dụ `none`, `note`, `warning`, `error`), còn `result.rank` là điểm ưu tiên của kết quả ở thang **0–100**, nơi **giá trị lớn hơn biểu thị mức ưu tiên cao hơn theo quy ước của SARIF**.

Điều này **khác chiều với SpotBugs bug rank**. Không được chép nguyên `SpotBugs rank = 3` vào `SARIF result.rank = 3` rồi mong hệ thống downstream hiểu là mức cao; việc chuyển đổi phải có quy tắc **chỉ rõ và được kiểm chứng**.

`level=error` trong một SARIF file vẫn chỉ là **mức thông điệp do producer gán**, không phải chứng minh có lỗi runtime xảy ra, và `rank` có thể **không được cung cấp**. Các trường mở rộng có thể chứa dữ liệu riêng của tool; không có trường cũng không đồng nghĩa giá trị bằng 0.

## 7. Bẫy chuyển đổi số: hướng thang đo, ngữ nghĩa, độ chi tiết

Giả sử một hệ thống tổng hợp nhận ba cảnh báo:

```text
Tool A: priority = 1       (số nhỏ đáng chú ý hơn)
Tool B: rank = 3           (số nhỏ đáng chú ý hơn)
Tool C: rank = 92          (số lớn đáng chú ý hơn)
```

Không được sắp xếp trực tiếp theo số rồi kết luận cảnh báo nào nghiêm trọng nhất. Các giá trị thiếu **kiểu dữ liệu có ngữ nghĩa**: một số là mức mặc định của rule, một số là ranking của finding, một số có thể kết hợp nhiều heuristic.

### 7.1. Ba lỗi phổ biến khi chuẩn hóa

1. **Đảo sai chiều:** chọn `max` cho thang mà số nhỏ là quan trọng hơn.
2. **Coi các nhãn là cùng một chiều:** ánh xạ `Confidence=High` thành `Severity=High`.
3. **Nhầm missing với giá trị thấp:** thiếu confidence không có nghĩa confidence thấp; thiếu rank không có nghĩa rank bằng 0.

### 7.2. Lưu dữ liệu gốc rồi mới ánh xạ

Một **định dạng nội bộ minh họa** (không phải schema chuẩn của SARIF hay công cụ bất kỳ):

```json
{
  "findingId": "F-001",
  "sourceTool": "example-analyzer",
  "sourceVersion": "2.0",
  "sourceRuleId": "EXAMPLE-NULL",
  "originalFields": {
    "severity": "warning",
    "priority": null,
    "confidence": "medium",
    "rank": null
  },
  "normalized": {
    "impactBand": "medium",
    "evidenceBand": "medium",
    "teamPriority": "untriaged"
  },
  "normalizationVersion": "org-map-1"
}
```

Mục đích của hai nhóm trường:

- `originalFields`: giữ **nguyên văn** và **nguồn gốc** của công cụ.
- `normalized`: kết quả của **quy tắc ánh xạ do tổ chức định nghĩa**.
- `normalizationVersion`: cho phép tái tạo việc mapping khi policy thay đổi.

Nếu không có đủ cơ sở để mapping confidence của một công cụ, hãy để **unreported/unknown**, đừng đoán. Khi tool đổi mô hình severity hoặc rule ID, cần cập nhật mapping thay vì im lặng áp công thức cũ.

### 7.3. Vì sao không có công thức quy đổi trực tiếp?

Chẳng hạn công thức:

\[
\operatorname{severityScore}=100-\operatorname{rank}
\]

không có cơ sở chung. Rank có thể không tuyến tính, không tính tác động theo cùng mô hình và không cùng thang. Với SpotBugs và SARIF, chiều xếp hạng đã khác; với PMD, priority lại có thể là **metadata của rule**.

Chỉ ánh xạ khi nhóm công bố rõ **cơ sở ngữ nghĩa, mục đích và tính không chắc chắn**, không biến một thông tin sắp xếp thành “xác suất lỗi” hoặc “thiệt hại dự kiến” bằng số học tùy tiện.

## 8. Confidence trong phân tích tĩnh: bằng chứng mạnh tới đâu?

Đọc nhãn confidence cần đặt cạnh **dạng bằng chứng**.

### 8.1. Heuristic và pattern matching

```java
static void execute(String userInput, Statement stmt)
        throws SQLException {
    String sql = "SELECT * FROM t WHERE name = '" + userInput + "'";
    stmt.executeQuery(sql);
}
```

Một detector dựa vào mẫu API/chuỗi có thể nhận ra vị trí đáng ngờ rất nhanh. Nhưng cần biết `userInput` có thực sự là source từ bên ngoài không, có được kiểm tra hợp lệ không, và dòng ấy có chạy được trong cấu hình thực tế không.

**Confidence của rule** phản ánh mức tin cậy tổng quát của kiểu nhận diện; **confidence của finding** nếu có phải dựa vào bằng chứng cụ thể tại điểm báo.

### 8.2. Dataflow và taint trace

Một đường dẫn đầy đủ:

```text
HTTP parameter [source]
 -> Controller.readName()
 -> Service.buildQuery()
 -> string concatenation
 -> Statement.executeQuery(sql) [sink]
```

mạnh hơn thông báo “gọi executeQuery” đơn thuần. Tuy nhiên, nếu `Service.buildQuery` được mô hình hóa bằng summary sai hoặc không xét một guard, đường có thể là **xấp xỉ bảo thủ**. Một trace liên phương thức chưa tự là chứng minh đường khai thác thực.

### 8.3. Symbolic execution: SAT, UNSAT, UNKNOWN

Giả sử điều kiện đường dẫn NPE được mã hóa:

\[
\Phi = (input \ne null)\land(clear = true).
\]

Một solver có thể tìm nghiệm `input="x", clear=true`. Nếu đầu vào này phù hợp điều kiện caller và môi trường, ta có nhân chứng tái hiện NPE của ví dụ tương ứng.

| Solver/kết quả | Cách hiểu | Không được suy ra |
| --- | --- | --- |
| **SAT** | Công thức đường lỗi trong mô hình có nghiệm | Mọi lần chạy đều lỗi hoặc môi trường thật luôn hiện thực được nghiệm |
| **UNSAT** | Đường được mã hóa là bất khả thi trong mô hình | Mọi đường lỗi khác cũng bất khả thi |
| **UNKNOWN** | Chưa chứng minh SAT hay UNSAT | Có lỗi chắc chắn hoặc không có lỗi |
| **Timeout/cutoff** | Bài toán hoặc phần đường chưa được xử lý đầy đủ | Không có cảnh báo = an toàn |

Nhãn confidence do công cụ hiển thị **không nhất thiết liên hệ một-một với ba kết quả solver trên**. Phải đọc hợp đồng analyzer, scope và trace cụ thể.

### 8.4. Những lý do giảm độ tin cậy

- Thiếu bytecode/source của callee hoặc thư viện;
- Reflection, dynamic dispatch, proxy hoặc plugin chưa phân giải;
- Heap/alias bị gộp quá thô, tạo đường dữ liệu giả;
- Path conditions bị hợp sớm; vòng lặp dùng widening;
- External input bị mô hình quá rộng hoặc ngược lại quá hẹp;
- Mã test/generated không được mô hình hóa đầy đủ;
- Race/concurrency nằm ngoài mô hình;
- Rule áp sanitizer/sink model không đúng ngữ cảnh.

**Một confidence thấp không đồng nghĩa severity thấp.** Nó thường là lý do cần **điều tra bằng chứng** trước khi chọn cách sửa.

## 9. Severity: đánh giá tác động phải dựa vào ngữ cảnh

Một finding nullability ở một utility dùng trong unit test có tác động khác với cùng một lỗi làm ngưng xử lý đơn hàng production. Một đường taint tới API SQL có thể có tác động khác tùy quyền database, thông tin bị truy cập và điểm phơi lộ.

### 9.1. Những yếu tố ảnh hưởng severity

| Nhóm yếu tố | Câu hỏi |
| --- | --- |
| **Hành vi lỗi** | Crash, sai dữ liệu, rò rỉ, mất tính toàn vẹn, RCE, downtime? |
| **Dữ liệu/tài sản** | Có PII, secret, tiền, dữ liệu khách hàng, quyền quản trị? |
| **Độ rộng ảnh hưởng** | Một người dùng, một tenant, nhiều tenant, toàn bộ service? |
| **Quyền hạn** | Chỉ admin mới gọi được hay endpoint public? |
| **Biện pháp giảm thiểu** | Có boundary, validation, sandbox, transaction, rate-limit? |
| **Môi trường** | Test-only, staging, production, feature flag? |
| **Tính chất được kiểm tra** | Lỗi runtime, bảo mật, reliability hay chỉ style/maintainability? |

**Không cộng máy móc tất cả thành một “severity có xác suất”.** Severity thường là đánh giá tác động và điều kiện, còn khả năng khai thác, độ phơi lộ và mức tin cậy nên được ghi riêng nếu chính sách yêu cầu.

### 9.2. CVSS, CWE và mã cảnh báo

Một rule có thể gắn **CWE** để chỉ họ điểm yếu bảo mật, hoặc có điểm severity bảo mật theo phương pháp khác. Nhưng:

- **CWE** phân loại loại điểm yếu; không phải điểm ưu tiên hoặc confidence.
- **CVSS** là hệ thống chấm mức nghiêm trọng lỗ hổng theo các metric xác định; không tự thay thế đánh giá finding trong ngữ cảnh ứng dụng cụ thể.
- Một **rule ID** chỉ xác định luật của công cụ, không tự là mã CVE/lỗ hổng đã công bố.

Khi dashboard gộp “security severity” từ nhiều nguồn, phải ghi rõ nguồn thang điểm và không thay thế tất cả bằng một trường `severity` không có định nghĩa.

## 10. Priority: từ kết quả phân tích tới thứ tự sửa

Một công cụ có thể đưa ra priority mặc định; một đội phát triển cần thêm thông tin để quyết định **công việc nào thực hiện trước**.

### 10.1. Một cách thiết kế quyết định thực tế

```mermaid
flowchart TD
    A["Finding từ analyzer"] --> B["Xác định impact / severity"]
    A --> C["Xem evidence / confidence"]
    A --> D["Kiểm tra reachability và exposure"]
    B --> E["Triage và threat/business context"]
    C --> E
    D --> E
    F["Tài sản, hạn phát hành, độ dễ sửa, owner"] --> E
    E --> G["Team priority + next action"]
    G --> H["Fix / investigate / accept risk / suppress with reason"]
```

**Priority** có thể biểu thị:

- Mức cần **xử lý ngay** vì production đang bị ảnh hưởng;
- Mức cần **điều tra sớm** vì tác động có thể rất lớn nhưng bằng chứng còn yếu;
- Mức nên sửa theo đợt refactor vì tác động thấp;
- Mức được **chấp nhận có thời hạn** dưới sự đồng ý của chủ sở hữu rủi ro.

Do đó, priority có thể cao **để xác minh rủi ro**, không nhất thiết vì đã chắc chắn tồn tại lỗ hổng.

### 10.2. Ma trận minh họa: impact × evidence

| | Confidence cao | Confidence thấp/chưa rõ |
| --- | --- | --- |
| **Severity cao** | Ưu tiên khắc phục hoặc giảm thiểu sớm, với bằng chứng rõ | **Ưu tiên xác minh sớm**; không tự coi là false positive |
| **Severity thấp** | Sửa theo policy/chi phí, thường có thể lên backlog | Kiểm tra chọn lọc; cân nhắc loại khỏi gate nếu là heuristic ít giá trị |

Ma trận này **không phải công thức chấm điểm chuẩn**. Business exposure, tính dễ khai thác, hậu quả dây chuyền và nghĩa vụ pháp lý có thể làm thay đổi thứ tự.

### 10.3. Đừng giấu quyết định triage trong trường severity

Nếu tổ chức muốn xử lý `NPE ở thanh toán` ngay, nên lưu:

```text
source severity: Medium
source confidence: High
team priority: P0
reason: ongoing payment failure
owner: checkout team
```

thay vì sửa `source severity = Critical` rồi quên rằng giá trị nguồn đã bị thay. Điều đó đặc biệt quan trọng khi đo số cảnh báo theo thời gian hoặc nâng cấp analyzer.

## 11. Rank: điểm xếp thứ tự khác thứ tự trong backlog

Một số hệ thống dùng rank để giúp lọc hoặc sắp findings. Nhưng:

1. **Rank có thể được tính sẵn từ metadata rule**, không tính lại theo dữ liệu production.
2. **Rank có thể là khoảng số, không phải vị trí thứ 1/thứ 2 trong một danh sách.**
3. **Chiều và thang có thể khác**: số nhỏ hơn đáng chú ý hơn ở một công cụ, số lớn hơn đáng chú ý hơn ở công cụ khác.
4. Rank có thể không xét **khả năng khai thác thực tế, exposure và chủ sở hữu**, nên không thay thế team priority.

### 11.1. Ví dụ cùng một dashboard

Giả sử dashboard hiển thị:

```text
Finding A: SpotBugs bug rank 3
Finding B: PMD rule priority 1
Finding C: SARIF result.rank 90
Finding D: CodeQL precision very-high
```

Không có căn cứ để đặt thứ tự xử lý `A → B → C → D` hay coi tất cả đều “critical”. Với `D`, dữ liệu thậm chí là **precision metadata**, không phải rank; với `B` là **rule priority**, không phải cấp finding. Cần chuẩn hóa theo **những chiều khác nhau**, có chính sách rõ, và giữ dữ liệu nguồn.

### 11.2. Khi nào có thể dùng rank?

Rank hữu ích để **sắp findings bên trong cùng công cụ, cùng phiên bản và cùng cấu hình** khi công cụ định nghĩa rõ hướng/độ lớn. Dùng rank để ưu tiên liên sản phẩm đòi hỏi mapping đã thẩm định theo loại issue và ngữ cảnh; có thể không nên thực hiện nếu mất nhiều ý nghĩa.

## 12. Một quy trình triage có thể tái hiện

Giả sử CI tạo 30 findings từ nhiều công cụ. Với mỗi finding quan trọng, quy trình:

### Bước 1. Xác định đúng nguồn và phiên bản

Lưu:

```text
application revision
analyzer and version
rule ID and rule pack version
scan profile / enabled rules
source or bytecode targets
classpath and library models
skips / timeouts / unknown results
```

Không có thông tin này, hai nhãn `High` từ hai lần chạy có thể không so sánh được.

### Bước 2. Tách những trường báo cáo gốc

```text
tool severity      = ?
tool priority      = ?
tool confidence    = ?
tool rank          = ?
rule-level metadata= ?
finding evidence   = ?
team priority      = not yet assigned
```

Trường không được công cụ phát ra phải để **unreported**, không tự điền mặc định.

### Bước 3. Mở source và xác minh đường lỗi

Với NPE, lần theo biến có thể null: khởi tạo, guard, phép gán lại, lời gọi thay đổi heap, điều kiện nhánh. Với taint, lần theo source → propagation → sanitizer/validator → sink và bối cảnh sink.

**Hỏi hai câu:** “Đường được báo có thực sự khả thi?” và “Nếu khả thi, hậu quả là gì?” Hai câu tương ứng gần với **evidence/confidence** và **impact/severity**, không phải một câu duy nhất.

### Bước 4. Kiểm tra môi trường và phạm vi

Code có được deploy không? Đường gọi ở production hay chỉ test? Endpoint public hay behind authorization? Mã generated/library được mô hình hóa đủ chưa? Có timeout hoặc rule bị suppress?

### Bước 5. Phân loại finding

| Phân loại | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| **Confirmed** | Có bằng chứng đường lỗi thực và ngữ cảnh phù hợp | Fix/mitigate, thêm regression test |
| **Likely** | Đường hợp lý nhưng chưa tái hiện hết | Điều tra thêm hoặc sửa phòng ngừa có căn cứ |
| **False positive** | Chứng minh không có đường lỗi thật trong ngữ cảnh đã xét | Ghi lý do, tinh chỉnh model/rule hoặc suppress hẹp |
| **Accepted risk** | Rủi ro có thể tồn tại, được cấp thẩm quyền chấp nhận | Lưu owner, phạm vi, thời hạn và biện pháp bù |
| **Unknown** | Chưa đủ evidence, thư viện/mô hình thiếu hoặc timeout | Không tự coi là an toàn; thu thập thêm bằng chứng |

### Bước 6. Gán team priority và thời hạn

Sử dụng impact, evidence, exposure, yêu cầu nghiệp vụ, độ dễ sửa và năng lực nhóm. Đừng dùng severity một mình làm SLA; nếu có policy chặn severity cao, vẫn phải có quy tắc xử lý false positive/unknown công khai.

### Bước 7. Sửa nguyên nhân và chạy lại

Ví dụ SQL injection phải chuyển sang prepared bind hoặc cơ chế tương đương đúng ngữ cảnh, không chỉ thay chuỗi thành chữ thường để analyzer ngừng cảnh báo. Với NPE, thiết lập invariant khác null hoặc xử lý null ở đúng đường lỗi, không chỉ suppress.

### Bước 8. Ghi bằng chứng và liên kết phiên bản

Đối chiếu finding bằng rule, code location, method và trace; line number có thể đổi khi refactor hoặc compiler/generator cập nhật. Khi thay rule ID hoặc thuật toán, có thể cần migrate baseline.

## 13. False positive và false negative: chỉ số nào giúp?

### 13.1. False positive không chỉ đến từ confidence thấp

```java
static int lengthIfEnabled(boolean enabled) {
    String s = null;
    if (enabled) {
        s = "ok";
    }
    if (enabled) {
        return s.length();
    }
    return 0;
}
```

Trên mọi đường tới `s.length()`, `enabled == true` và câu lệnh đầu đã gán `s = "ok"`. Một analyzer hợp nhánh quá sớm có thể vẫn coi `s=MAYBE_NULL` và báo dư. Một finding phát ra bởi rule mặc định “confidence high” **vẫn có thể là false positive** vì trừu tượng hóa mất quan hệ giữa các nhánh.

Để xác nhận, cần chứng minh **tính không thể xảy ra của đường gây lỗi**, không phải hạ nhãn confidence theo trực giác.

### 13.2. False negative có thể nằm ngoài bảng severity

```java
static int afterUpdate(Box box, ExternalUpdater updater) {
    java.util.Objects.requireNonNull(box);
    updater.clear(box);   // Có thể đặt box.label = null.
    return box.label.length();
}
```

Giả sử `box.label` được biết ban đầu khác null. Nếu analyzer thiếu code/summary của `updater.clear` mà tự coi lời gọi là **không có effect**, nó có thể bỏ qua NPE thật. Không có finding nghĩa là không có **severity/priority/confidence** nào hiển thị; điều đó không chứng minh đường lỗi không tồn tại.

**Chỉ số cảnh báo không bù được coverage và tính đúng đắn của mô hình.**

### 13.3. Phân biệt độ chính xác đo được và nhãn confidence

Nếu muốn đánh giá khả năng báo đúng của một rule trên một tập findings đã kiểm chứng, có thể dùng:

\[
\operatorname{Precision}
=\frac{TP}{TP+FP},
\qquad
\operatorname{Recall}
=\frac{TP}{TP+FN}.
\]

Trong đó:

- `TP`: cảnh báo đúng theo ground truth và điều kiện kiểm tra;
- `FP`: cảnh báo dư;
- `FN`: lỗi thật không được cảnh báo.

Các tỷ lệ này **chỉ có ý nghĩa đối với tập mẫu, phương pháp gán nhãn và phạm vi thử nghiệm đã nêu**. Nếu chỉ xác minh các findings do analyzer báo, chưa thể tính recall vì không biết `FN`. Một nhãn `confidence=High` trên một rule không tự bằng `Precision = 90%` trong dự án hiện tại.

## 14. Chuyển kết quả nhiều công cụ vào một hệ thống quản lý

### 14.1. Các trường nên giữ riêng

| Nhóm | Trường tối thiểu gợi ý | Mục đích |
| --- | --- | --- |
| **Provenance** | Tool, version, rule ID, profile, revision | Tái hiện, so sánh nâng cấp |
| **Original classification** | Severity, priority, confidence, rank **nguyên bản** | Tránh làm mất ngữ nghĩa công cụ |
| **Evidence** | Source location, path trace, API/model assumptions | Xác minh lỗi thật/giả |
| **Analysis scope** | Targets, dependency models, suppressed, timeout | Biết giới hạn kết luận |
| **Normalized fields** | Impact band, evidence band, mapping version | Gộp báo cáo có kiểm soát |
| **Workflow** | Team priority, owner, status, due date, rationale | Tổ chức sửa lỗi |

### 14.2. Hai ví dụ mapping không được làm

**Sai:**

```text
if sourcePriority == 1:
    normalizedSeverity = CRITICAL

if sourceConfidence == HIGH:
    ticketPriority = P0
```

Vì thiếu định nghĩa cụ thể của công cụ, ngữ cảnh và mục tiêu đánh giá.

**Tốt hơn về mặt thiết kế:**

```text
preserve raw tool metadata
resolve tool + version + field definition
map impact and evidence separately when justified
record unknown/unreported values
verify reachability and business context
assign team priority with documented policy
```

Không phải tất cả findings đều cần một điểm số chung. Đôi khi chỉ cần **nhóm theo rule/category**, rồi triage từng cảnh báo bảo mật quan trọng.

### 14.3. Đọc SARIF và issue tracker đúng mục đích

SARIF truyền dữ liệu kết quả và metadata của công cụ phát ra. Một nền tảng nhập SARIF có thể quyết định cách hiển thị **level**, **rank** hoặc severity riêng. Issue tracker khác có thể gắn `P0–P4` cho ticket. **Hai hệ thống không mặc nhiên dùng một định nghĩa priority.**

Khi một rule được đổi ID hoặc finding fingerprint thay đổi, cảnh báo có thể xuất hiện là **mới** dù nguồn gốc cũ. Đó là vấn đề mapping/provenance, không tự làm severity hoặc confidence tăng.

## 15. Tích hợp vào IDE, build và CI

### 15.1. Trong IDE

IDE thường ưu tiên **phản hồi nhanh**: hiển thị severity icon/underline, đôi khi gợi ý nhanh hoặc rule ID. Người đọc nên mở phần giải thích và trace thay vì đoán từ màu sắc.

Một `warning` trong IDE không hẳn “ít quan trọng hơn” một `error` từ công cụ khác. Nhiều warning là code-style, nhưng cũng có warning bảo mật cần điều tra. Hãy đọc **tên rule, scope và bằng chứng**.

### 15.2. Trong build

Một lệnh như `mvn verify` hoặc `gradlew check` **chỉ chạy các plugin/tác vụ đã được cấu hình**, không tự chạy tất cả SAST tools. Đảm bảo scanner nhận đúng source/bytecode, classpath và library models; severity hay rank đẹp không có ý nghĩa khi các module quan trọng bị bỏ qua.

**Không nên đổi exit code chỉ dựa vào số thứ tự** của một công cụ mà không kiểm tra nghĩa. Ví dụ `PMD priority 1` và `SpotBugs rank 1` không phải cùng đơn vị hay cùng chính sách.

### 15.3. Trong CI và quality gate

Một gate có thể định nghĩa:

```text
Fail if:
  - scanner task failed, or
  - required scope was not scanned, or
  - any new, confirmed critical security issue exists, or
  - any other organizational policy condition is violated.
```

Đây là **chính sách minh họa**, không phải cú pháp một sản phẩm. Trạng thái quality gate `PASS` chỉ chứng minh **điều kiện gate được thỏa**, không chứng minh hệ thống không có lỗi ngoài phạm vi.

Nên tách:

- **Gate bắt buộc xử lý:** lỗi đã xác minh có tác động cao hoặc policy quy định.
- **Hàng chờ xác minh:** severity cao nhưng confidence/evidence chưa đủ.
- **Nợ kỹ thuật:** maintainability/style findings được xếp theo giá trị sửa.
- **Khoảng trống phân tích:** skip, timeout, unresolved dependency, rule chưa chạy.

### 15.4. Nâng cấp analyzer và rule pack

Nếu phiên bản mới báo nhiều hơn:

1. Khóa **cùng application commit** để so sánh hai phiên bản công cụ.
2. Ghi số findings theo rule, severity, priority, confidence, rank gốc.
3. So sánh **cùng targets và exclusions**, xem rule mới bật hoặc mô hình thay đổi.
4. Ghép finding bằng rule, method, vị trí và evidence; không chỉ line number.
5. Điều tra finding mới là **lỗi cũ mới được nhận diện**, false positive mới hay thay đổi xếp hạng.
6. Cập nhật mapping và baseline sau review, giữ raw metadata.

Không nên kết luận “chất lượng code xuống” chỉ vì rank/severity distribution đổi trong cùng bản mã.

## 16. Bài tập thực hành có đáp án

### Bài 1. Phân loại bốn chỉ số

Một finding có:

```text
Severity: High
Confidence: Low
Team Priority: P1
Rank: 12
```

**Câu hỏi:** Có mâu thuẫn không? Có thể tự suy ra rank 12 là mức trung bình không?

**Đáp án:** Không mâu thuẫn. Tác động nếu thật có thể cao, nhưng bằng chứng yếu; đội có thể ưu tiên điều tra vì tiềm năng nguy hiểm. **Không thể diễn giải rank 12** nếu chưa biết công cụ, version, thang và chiều điểm.

### Bài 2. Severity cao, confidence thấp

Analyzer phát hiện khả năng rò rỉ dữ liệu khách hàng qua một thư viện renderer chưa có body/summary đầy đủ.

**Câu hỏi:** Có nên hạ severity xuống Low vì confidence thấp?

**Đáp án:** Không. Hai chiều độc lập. Nên giữ đánh giá tác động tiềm năng nếu xảy ra, ghi rõ evidence chưa đủ và **ưu tiên xác minh hành vi renderer, entry points, output context**. Sau khi xác minh, có thể cập nhật classification phù hợp theo chính sách.

### Bài 3. Priority của PMD

Một PMD rule có priority 1, finding ở test fixture ít dùng. Một cảnh báo NPE ở production do một công cụ khác có team priority P0.

**Câu hỏi:** Có cần sửa PMD finding trước vì cùng số 1?

**Đáp án:** Không. PMD priority 1 là tín hiệu thuộc quy ước rule của PMD, trong khi team P0 là mức khẩn cấp tổ chức đặt cho lỗi production. Phải xem tác động, bằng chứng và ngữ cảnh thay vì so số.

### Bài 4. Bug rank của SpotBugs và SARIF rank

Một cảnh báo mang SpotBugs bug rank 3; một kết quả SARIF khác có `result.rank = 90`.

**Câu hỏi:** Cái nào quan trọng hơn chỉ dựa trên số?

**Đáp án:** Không so trực tiếp. Với SpotBugs, bug rank nhỏ thường đáng chú ý; với SARIF rank, giá trị cao biểu thị ưu tiên cao hơn theo quy ước định dạng. Còn cần cùng thuộc tính, mục tiêu, bằng chứng và policy. **Không ánh xạ trực tiếp 3 thành 3** trên thang SARIF.

### Bài 5. CodeQL precision

Một query có `precision: very-high` nhưng finding xảy ra trong code đã được xác định là unreachable trong build/runtime hiện tại.

**Câu hỏi:** Có thể coi finding chắc chắn là lỗi production không?

**Đáp án:** Không. Precision metadata mô tả kỳ vọng chung của query, không chứng minh reachability hoặc tính thực thi của mỗi alert trong môi trường hiện tại. Phải kiểm tra entry point, build artifact, guard và path trace.

### Bài 6. Finding NPE có nhân chứng

```java
static int f(String s, boolean reset) {
    if (s == null) return 0;
    if (reset) s = null;
    return s.length();
}
```

**Câu hỏi:** Chỉ ra input gây lỗi. Điều đó giúp confidence hay severity?

**Đáp án:** `f("x", true)` gây NPE. Nhân chứng làm **bằng chứng tồn tại đường lỗi** mạnh hơn (liên quan confidence); severity còn phụ thuộc phương thức có ở production không, hậu quả khi request lỗi và hệ thống xử lý ngoại lệ thế nào.

### Bài 7. NPE do mất tương quan

```java
static int g(boolean enabled) {
    String s = null;
    if (enabled) s = "ok";
    if (enabled) return s.length();
    return 0;
}
```

**Câu hỏi:** Vì sao finding `possible null dereference` có thể là false positive dù rule được gắn confidence High?

**Đáp án:** Trên đường vào `s.length()`, `enabled` chắc chắn true và câu `if` trước đã gán `"ok"`. Một phân tích hợp nhánh mất quan hệ có thể báo dư. Confidence metadata không thay thế việc chứng minh đường điều khiển.

### Bài 8. Không có confidence

Một file kết quả chỉ có `ruleId` và `level=warning`, không có trường confidence.

**Câu hỏi:** Có nên nhập vào dashboard với confidence `LOW` vì thiếu không?

**Đáp án:** Không. Phải lưu **unreported/unknown**. `warning` là level của thông điệp trong định dạng/công cụ; nó không tự cho biết khả năng finding là lỗi thật.

### Bài 9. Quyết định priority

Hai finding:

- `F1`: lỗi thật mức trung bình đang gây lỗi thanh toán production.
- `F2`: nguy cơ bảo mật tác động cao nhưng đường khai thác qua thư viện chưa rõ.

**Câu hỏi:** Có thể làm gì đồng thời thay vì ép một thứ tự tuyến tính?

**Đáp án:** Ưu tiên **khắc phục/giảm thiểu `F1` ngay** vì đang có tác động thật, đồng thời **điều tra `F2` sớm** vì rủi ro tiềm năng cao. Quyết định backlog cần owner, nguồn lực, thời hạn và chính sách rủi ro; không xếp chỉ theo severity hay confidence.

### Bài 10. So sánh hai phiên bản analyzer

Cùng commit ứng dụng, bản công cụ A có 14 finding `High`; bản B có 23 finding `High`.

**Câu hỏi:** Đã chứng minh có thêm 9 lỗi do developer viết chưa?

**Đáp án:** Chưa. Code không đổi, nên chênh lệch có thể do thay rule set, thuật toán, models, scope, severity mapping, suppressions hoặc baseline. Cần so same commit/config/scope, đối chiếu từng finding và xác minh evidence.

### Bài 11. SQL injection và prepared statement

```java
String sql = "SELECT id FROM t WHERE name = ?";
try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, untrusted);
    ps.executeQuery();
}
```

**Câu hỏi:** Nếu detector gắn severity High vì `untrusted` tới `setString`, cần xác minh điều gì?

**Đáp án:** Trong ví dụ, `untrusted` được bind vào placeholder của câu SQL cố định, không nối thành cú pháp SQL. Cần xem rule/sink model: nếu finding tuyên bố **SQL text injection**, nó có thể là false positive. Không vì thế mà kết luận phân quyền hay tính đúng nghiệp vụ đã được bảo đảm.

### Bài 12. Đánh giá confidence bằng số liệu

Một nhóm xác minh 40 finding được báo, trong đó 30 đúng và 10 sai. Nhóm không có dữ liệu về lỗi bị bỏ sót.

**Câu hỏi:** Tính precision trên tập đã kiểm tra; có tính recall hoặc kết luận mọi finding “75% thật” cho dự án không?

**Đáp án:** Precision trên tập được xác minh là `30/(30+10)=75%`. Không tính được recall vì không biết số `FN`. Nếu 40 finding không được lấy mẫu đại diện, không thể suy rộng 75% thành tỷ lệ thật của mọi finding trong dự án; nhãn confidence của từng cảnh báo cũng không tự bằng tỷ lệ đó.

## 17. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Severity High nghĩa là analyzer chắc chắn đúng.” | Severity nói về tác động; confidence/evidence là chiều khác. |
| “Confidence High nghĩa là phải sửa trước.” | Ưu tiên còn phụ thuộc tác động, exposure và vận hành. |
| “Priority 1 luôn tương đương rank 1.” | Không có quy đổi chung; thang và đối tượng được chấm khác nhau. |
| “Số rank lớn luôn nghiêm trọng hơn.” | Tùy công cụ; thậm chí chiều rank có thể ngược nhau. |
| “Chỉ cần đọc màu đỏ/vàng trong UI.” | Màu và nhãn là cách hiển thị; phải đọc rule ID và trace. |
| “Không có confidence → confidence thấp.” | Thiếu trường nghĩa là không được báo, không phải một mức. |
| “Một CodeQL query precision very-high đảm bảo mọi alert đúng.” | Đó là metadata của query; vẫn cần xác minh từng finding. |
| “Rank giảm sau nâng cấp chứng minh code tốt hơn.” | Có thể chỉ đổi thuật toán, mapping, rule set hoặc scope. |
| “Quality gate xanh bảo đảm toàn hệ thống an toàn.” | Gate chỉ đánh giá những điều kiện và phạm vi được cấu hình. |
| “Hạ severity là cách sửa false positive.” | Phải sửa model/rule hoặc suppress hẹp có chứng cứ, không che nguồn gây nhiễu. |

## 18. Checklist đọc một finding trước khi kết luận

1. **Đây là rule gì?** Mã, mô tả, loại lỗi và vị trí nào?
2. **Công cụ nào?** Analyzer, version, rule pack, profile, source/bytecode target?
3. **Severity được định nghĩa thế nào?** Impact cho finding, loại rule hay level thông điệp?
4. **Priority thuộc ai?** Rule priority của tool hay backlog priority do đội phát triển đặt?
5. **Confidence ở tầng nào?** Query/rule metadata, confidence của finding hay ước lượng của reviewer?
6. **Rank dùng chiều và thang nào?** Có thực sự là trường rank của công cụ đó không?
7. **Có bằng chứng đường lỗi không?** Source → các phép chuyển/điều kiện → sink hoặc trạng thái lỗi?
8. **Đường có khả thi trong runtime không?** Entry point, caller, input, environment, build artifact?
9. **Phạm vi phân tích có đủ?** Library models, alias, exceptional paths, timeout, generated code?
10. **Hậu quả nếu thật là gì?** Dữ liệu, hệ thống, người dùng, tần suất và khả năng khai thác?
11. **Hành động đúng là gì?** Fix, investigate, accepted risk, suppress có lý do hay sửa model?
12. **Có lưu provenance không?** Raw metadata và phiên bản mapping để so sánh lần sau?

## 19. Tổng kết

1. **Severity** chủ yếu trả lời **“nếu thật thì tác động thế nào?”**; **confidence** trả lời **“bằng chứng mạnh tới đâu?”**.
2. **Priority** có thể là nhãn của rule trong một công cụ hoặc **quyết định công việc của nhóm**; phải phân biệt rõ.
3. **Rank** là chỉ số sắp xếp theo quy ước của công cụ, có thể khác chiều, thang và cách tính; **không dùng như đơn vị chung**.
4. SpotBugs, PMD, Checkstyle, SonarQube, CodeQL, Semgrep và SARIF dùng các trường/tên gọi không đồng nhất; muốn so sánh phải biết **phiên bản và metadata gốc**.
5. **Rule-level precision/confidence** không phải tỷ lệ xác suất đúng cho từng finding; trace, path feasibility và ngữ nghĩa Java vẫn phải được xem xét.
6. **Severity cao + confidence thấp** có thể là lý do **điều tra sớm**, không phải hạ mức rủi ro hoặc khẳng định ngay có lỗi.
7. Một finding được xác minh có thể được ưu tiên theo **độ phơi lộ, tác động production, tài sản và chính sách** khác với mức mặc định của analyzer.
8. Khi hợp nhất báo cáo, hãy **giữ nguyên trường nguồn**, tách impact/evidence/team priority, công bố mapping và không đoán giá trị bị thiếu.
9. `PASS` trong CI, `0 issues` hoặc mức rank đẹp **không** thay thế việc xem xét phạm vi, timeouts, mô hình và lỗi chưa được phát hiện.

**Kết luận:** Đọc đúng một cảnh báo static analysis Java không phải chỉ nhìn một nhãn “High” hay một con số. Hãy tách **mức hậu quả (severity)**, **độ vững của bằng chứng (confidence)**, **thứ tự công việc (priority)** và **quy tắc xếp hạng riêng của công cụ (rank)**, rồi đặt chúng cạnh **đường lỗi, phiên bản, phạm vi và ngữ cảnh ứng dụng**. Sự phân biệt này giúp nhóm phát triển xử lý lỗi nghiêm trọng đúng thời điểm, xác minh false positive có căn cứ và xây báo cáo IDE/build/CI đáng tin cậy.
