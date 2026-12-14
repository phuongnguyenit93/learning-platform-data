# Phân biệt suppression, baseline và chấp thuận rủi ro

Trong chương **Chính sách và ngoại lệ** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, có một câu hỏi vận hành mà mọi nhóm sử dụng phân tích tĩnh Java đều gặp: **khi công cụ báo vấn đề nhưng chưa thể sửa ngay, nên suppression, đưa vào baseline hay chấp thuận rủi ro?**

Ba cơ chế ấy không tương đương:

- **Suppression** tác động đến **cách công cụ hiển thị, bỏ qua hoặc tính một cảnh báo** trong phạm vi xác định.
- **Baseline** là **tập finding tham chiếu tại một mốc** giúp phân biệt **finding cũ** với **finding mới**.
- **Chấp thuận rủi ro** (*risk acceptance*) là một **quyết định quản trị có thẩm quyền**, cho phép giữ lại một rủi ro cụ thể **dưới điều kiện và thời hạn đã phê duyệt**.

Một lỗi Java không tự biến mất vì được gắn `@SuppressWarnings`, xuất hiện trong baseline hoặc có ticket “risk accepted”. Ngược lại, một cảnh báo được chứng minh là *false positive* không nhất thiết phải qua quy trình chấp thuận rủi ro như thể nó là lỗi bảo mật thật.

Bài học liên kết chủ đề với phân tích tĩnh source/bytecode, CFG, data flow, diễn giải trừu tượng, nullness, taint, false positive/false negative và cách đưa các quy tắc Java vào IDE, build, CI. Trọng tâm là phân biệt **trạng thái của công cụ**, **tồn đọng kỹ thuật** và **quyết định đối với rủi ro thật**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích bản chất khác nhau của **suppression, baseline và risk acceptance**.
2. Nhận diện khi nào một finding là lỗi thật, false positive hoặc chưa đủ bằng chứng; không nhầm “không báo” với “an toàn”.
3. Chọn phạm vi suppression hẹp và biết rủi ro của việc miễn toàn class, package hoặc rule.
4. Hiểu baseline matching, fingerprint và các yếu tố khiến finding cũ bị nhận nhầm thành finding mới hoặc biến mất.
5. Thiết kế hồ sơ risk acceptance có owner, approver, lý do, phạm vi, kiểm soát bù, thời hạn và điều kiện mở lại.
6. Chọn quy trình cho lỗi thật chưa sửa, false positive, findings cũ, findings mới và scanner timeout.
7. Đọc đúng chỉ số findings trong quality gate CI và các loại ngoại lệ của các công cụ Java.
8. Viết ví dụ và bài tập để giải thích vì sao giảm số cảnh báo không tự làm hệ thống an toàn hơn.

## 2. Trước khi chọn ngoại lệ: phân loại finding

**Finding** là một kết quả do tool tạo khi rule nhận diện một mẫu mã hoặc khả năng vi phạm. Tùy loại checker, finding có thể mô tả một lỗi chắc chắn, một nguy cơ tiềm tàng hoặc một thuộc tính chưa chứng minh được.

| Kết quả | Điều có thể khẳng định |
|---|---|
| **Confirmed issue** | Có chứng cứ đủ mạnh rằng tính chất bị vi phạm |
| **Potential issue** | Mô hình không loại được khả năng vi phạm |
| **False positive** | Đã có chứng cứ rằng finding không phản ánh lỗi thật trong phạm vi xét |
| **Needs investigation/UNKNOWN** | Chưa đủ dữ kiện để phân loại |
| **No warning** | Không có finding hiển thị theo cấu hình/phạm vi chạy |
| **Proven safe for P** | Có chứng minh sound cho tính chất P trong mô hình/giả định |
| **Risk accepted** | Một quyết định quản trị đối với rủi ro thật, không phải phân loại độ đúng của scanner |

Giả sử scanner cảnh báo `NullPointerException` tại `name.length()`. Nếu guard non-null bảo vệ mọi đường đến phép gọi, warning có thể sai do mất thông tin CFG. Nếu có input thực sự đưa `null` đến đó, lỗi là thật. Nếu thiếu body hoặc summary của một thư viện trả `name`, kết quả có thể **chưa xác định**.

### 2.1. Phân tích kỹ thuật khác quyết định kinh doanh

Công cụ có thể phát hiện `Statement.executeQuery(String)` nhận dữ liệu từ HTTP request hoặc một tài nguyên có thể bị rò rỉ theo exceptional path. Nhưng câu hỏi **có cho phép tạm vận hành với rủi ro ấy không** còn phụ thuộc mức tác động, môi trường, quyền truy cập, dữ liệu liên quan và quy định của tổ chức.

**Scanner không tự là người phê duyệt rủi ro.** Severity do tool gán là một đầu vào cho đánh giá, không thay thế toàn bộ risk assessment.

## 3. So sánh ba cơ chế

| Tiêu chí | Suppression | Baseline | Risk acceptance |
|---|---|---|---|
| Bản chất | Cơ chế tool/report/gate | Mốc so sánh kết quả | Quyết định quản trị |
| Câu hỏi chính | “Có báo finding này không?” | “Finding mới hay cũ?” | “Có được giữ rủi ro còn lại không?” |
| Đơn vị | Rule, dòng, method, file, path, fingerprint | Finding identity và snapshot | Kịch bản rủi ro, tài sản, phạm vi |
| Tác dụng | Có thể không hiển thị hoặc không gate | Có thể chỉ gate findings mới | Cho phép ngoại lệ theo chính sách |
| Sửa code? | Không | Không | Không |
| Chứng minh an toàn? | Không | Không | Không |
| Bắt buộc chứng minh false positive? | Phụ thuộc lý do/policy | Không | Không; thường đang xử lý rủi ro thật |
| Cần thẩm quyền duyệt rủi ro? | Tùy loại suppression | Không mặc nhiên | Có, theo chính sách |
| Hết hiệu lực | Theo scope/review hoặc tool | Khi so sánh mốc mới, không tự là approval | Theo thời hạn/điều kiện đã duyệt |
| Rủi ro chính | Che finding mới | Bình thường hóa tồn đọng, matching sai | Ngoại lệ quá hạn, vượt thẩm quyền |

**Một finding có thể đồng thời ở baseline, có suppression và có hồ sơ chấp thuận rủi ro.** Nhưng đây là **ba trạng thái khác nhau**, không thể gộp thành nhãn `CLOSED` rồi coi lỗi đã được sửa.

## 4. Suppression: chỉ thị xử lý cảnh báo, không phải bản sửa lỗi

**Suppression** cho một rule/finding biết rằng tool **không cần hiển thị, không cần tính hoặc không nên chặn** ở một phạm vi cụ thể. Cơ chế thực thi khác nhau giữa các analyzer:

- Annotation hoặc comment trong source;
- File cấu hình xác định rule và path;
- Suppression trong IDE inspections;
- Bản ghi “ignore” hoặc “dismiss” của một nền tảng findings;
- Ngoại lệ trong quality gate của CI.

Có tool không tạo finding trong vùng suppress; có tool vẫn tạo finding nhưng lọc khỏi báo cáo. **Không thể mặc định mọi tool hỗ trợ cùng annotation hay suppression syntax.**

### 4.1. `@SuppressWarnings` trong Java

Java cung cấp annotation chuẩn `java.lang.SuppressWarnings`. Ví dụ:

~~~java
import java.util.List;

public final class LegacyAdapter {
    @SuppressWarnings("unchecked")
    static List<String> castLegacy(List<?> values) {
        for (Object value : values) {
            if (!(value instanceof String)) {
                throw new IllegalArgumentException(
                    "Only String values are allowed");
            }
        }
        return (List<String>) values;
    }
}
~~~

Với `javac -Xlint:unchecked`, cast từ `List<?>` sang `List<String>` có thể tạo unchecked warning khi không có suppression. `@SuppressWarnings("unchecked")` tác động tới **cảnh báo compiler phù hợp**, không thay đổi luật ép kiểu runtime.

Nó **không tự là cơ chế chung cho mọi rule** của Checkstyle, PMD, SpotBugs, Error Prone hoặc các công cụ bảo mật. Mỗi tool có danh mục rule IDs, parser và khả năng suppression riêng; cần xác minh cấu hình/phiên bản đang chạy.

### 4.2. Càng rộng càng nguy hiểm

| Phạm vi | Thuận lợi | Rủi ro |
|---|---|---|
| Một finding/fingerprint | Rất hẹp | Fingerprint có thể đổi |
| Một biểu thức hoặc dòng | Gắn gần nguyên nhân | Refactor có thể làm comment sai |
| Một method | Giảm cấu hình | Che findings thêm vào method |
| Một class/file | Dễ dùng cho code cũ | Che nhiều lời gọi mới |
| Một package/path | Thuận tiện cho generated/legacy code | Mất nhiều tín hiệu |
| Một rule toàn project | Giảm nhiễu rất nhanh | Vô hiệu hóa cả loại nguy cơ |
| Một module | Phù hợp chuyển đổi từng bước | Blind spot lớn nếu không review |

Nếu chỉ có một false positive đã được chứng minh, nên **suppress phạm vi nhỏ nhất** công cụ hỗ trợ và ghi **rule, bằng chứng, lý do, người chịu trách nhiệm, review trigger**.

### 4.3. Suppression khác exclusion

- **Suppression:** việc xử lý finding hoặc rule thay đổi; code vẫn **có thể** được analyzer xem xét.
- **Exclusion:** code/file/module có thể **không được quét**.

Cả hai có thể làm dashboard ít cảnh báo, nhưng exclusion có thể khiến toàn bộ hành vi của vùng đó biến mất khỏi phạm vi kiểm tra. Báo cáo CI phải nêu **excluded modules**, không chỉ con số finding.

## 5. Ví dụ Java chạy được: suppression không ngăn exception

Tệp `SuppressionDemo.java` dưới đây dùng JDK 11+ và không cần thư viện ngoài:

~~~java
import java.util.Arrays;
import java.util.List;

public final class SuppressionDemo {
    @SuppressWarnings("unchecked")
    static List<String> checkedLegacyList(List<?> raw) {
        for (Object item : raw) {
            if (!(item instanceof String)) {
                throw new IllegalArgumentException(
                    "All elements must be strings");
            }
        }
        return (List<String>) raw;
    }

    @SuppressWarnings("unchecked")
    static String unsafeLegacyRead() {
        List<?> raw = Arrays.asList(42);
        List<String> typed = (List<String>) raw;
        return typed.get(0);
    }

    public static void main(String[] args) {
        List<String> names =
            checkedLegacyList(Arrays.asList("An", "Binh"));
        System.out.println("First verified element: "
            + names.get(0));

        try {
            System.out.println(unsafeLegacyRead());
        } catch (ClassCastException ex) {
            System.out.println(
                "Suppression did not prevent ClassCastException");
        }
    }
}
~~~

Chạy:

~~~bash
javac -Xlint:unchecked SuppressionDemo.java
java SuppressionDemo
~~~

Kết quả dự kiến:

~~~text
First verified element: An
Suppression did not prevent ClassCastException
~~~

Điều cần hiểu:

- `@SuppressWarnings("unchecked")` không chèn runtime type check hoặc khiến cast tự đúng.
- `checkedLegacyList` kiểm tra **các phần tử đang có** trước khi cast; nếu danh sách còn được sửa qua alias không kiểm soát, kiểm tra đó chưa trở thành invariant vĩnh viễn.
- `unsafeLegacyRead` vẫn ném `ClassCastException` vì phần tử thực là `Integer`.
- Không nên dùng sự im lặng của compiler hoặc scanner thay cho **chứng cứ mã thực sự an toàn**.

## 6. Khi nào suppression có căn cứ?

Một trường hợp phù hợp là **false positive đã được xác minh**:

~~~java
static int lengthOrZero(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

Đối với **biến local parameter không bị gán lại** ở đây, mọi đường tới `text.length()` đều đã qua nhánh `text!=null`. Nếu analyzer vẫn báo nullness, có thể là false positive do chưa tinh chỉnh trạng thái theo CFG.

Quy trình:

1. Đúng rule và đúng expression đang báo?
2. Có đường nào tới expression mà guard bị bỏ qua không?
3. Biến đã bị sửa hoặc có alias/field/concurrency khiến dữ kiện thay đổi không?
4. Body/bytecode, JDK và model analyzer có khớp code được chạy không?
5. Nếu chứng minh false positive, có thể sửa model/rule trước; nếu chưa làm được, suppress hẹp và ghi lý do.
6. Giữ regression test và review suppression sau khi code/tool đổi.

**Không thể lấy lập luận này cho mọi lần đọc field.** Ví dụ:

~~~java
class Holder {
    volatile String value;

    int length() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }
}
~~~

Nếu thread khác ghi `value=null` giữa hai lần đọc, warning có thể có cơ sở. Local snapshot giúp hai thao tác dùng **cùng tham chiếu**:

~~~java
int length() {
    String current = value;
    return current == null ? 0 : current.length();
}
~~~

Snapshot không tự giải quyết mọi vấn đề đồng bộ, nhưng loại được bất định do hai lần đọc field trong phép kiểm tra đơn giản này.

## 7. Baseline: quản lý findings đã biết và findings mới

**Baseline** là tập kết quả tham chiếu của một lần quét hoặc mốc được chọn, dùng để so sánh với các lần chạy sau.

~~~text
Initial analysis:
    Baseline findings: 120

Later analysis:
    Matched to baseline: 117
    New findings: 3
    Baseline entries not matched: 3
~~~

Các con số chỉ minh họa thuật toán matching. **Không thể tự khẳng định ba finding không còn match đều được sửa**: chúng có thể biến mất do rule tắt, file bị exclude, scan partial hoặc fingerprint thay đổi.

### 7.1. Baseline không phải phê duyệt rủi ro

Một baseline có thể chứa lỗi thật, false positives, findings chưa điều tra và finding đã có hồ sơ rủi ro riêng. Việc **“finding đã tồn tại từ trước”** không chứng minh rằng:

- Nó không nguy hiểm;
- Có người duyệt giữ rủi ro;
- Nó là false positive;
- Không còn cần sửa;
- Nó an toàn trong môi trường production.

### 7.2. Gate PASS với 0 finding mới

~~~text
Total current findings: 120
Baseline matched: 120
New findings: 0
CI quality gate: PASS
~~~

Trong ví dụ này, **120 findings vẫn tồn tại**. Gate PASS có thể chỉ nói **không phát sinh finding mới theo policy và phép đối chiếu baseline**. Đây là một trạng thái vận hành khác với “không có lỗi” hoặc “đã chứng minh an toàn”.

## 8. Fingerprint và những bẫy khi so baseline

Baseline cần xác định finding hôm nay có tương ứng finding tại mốc cũ không. Những đặc trưng có thể tham gia nhận dạng:

- Rule ID;
- File/path, method/class symbol;
- Dòng code hoặc cấu trúc AST quanh vị trí;
- Đường source-to-sink;
- Thông tin bytecode/instruction;
- Một fingerprint do engine sinh.

**Mỗi tool có thuật toán riêng**. Không nên giả định fingerprint giống nhau giữa công cụ hoặc luôn ổn định qua version.

Ví dụ một warning ở dòng 42 bị đẩy xuống dòng 62 sau khi thêm comment. Nếu matching chỉ dựa vào line number, nó có thể bị coi là finding mới. Trái lại, matching quá lỏng có thể **gộp nhầm hai finding khác nhau**.

### 8.1. Vì sao finding “biến mất” chưa chắc được sửa?

Sau khi thay cấu hình:

- Rule bị tắt;
- Module bị exclude;
- Dependency/JDK khác;
- Scanner timeout;
- Hệ thống đổi fingerprint;
- Source và bytecode không còn khớp;
- Có suppression mới;
- Code thật đã được sửa.

Cần xác minh nguyên nhân trước khi ghi số lượng “fixed”.

### 8.2. Baseline quản lý nợ cũ, không hợp thức hóa nợ mới

Một chính sách hợp lý có thể:

1. Quét đầy đủ trong phạm vi xác định;
2. Triage findings nghiêm trọng;
3. Chốt baseline cho những tồn đọng được phép quản lý theo lộ trình;
4. Chặn findings **mới** theo mức severity;
5. Tạo backlog/owners cho findings cũ;
6. Định kỳ giảm và review tồn đọng.

**Không tự cập nhật baseline chỉ để CI hết đỏ.** Với findings bảo mật nghiêm trọng, chính sách tổ chức có thể yêu cầu sửa trước phát hành hoặc chỉ cho phép ngoại lệ qua thẩm quyền đặc biệt.
## 9. Chấp thuận rủi ro: quyết định của người có thẩm quyền

**Risk acceptance** là quyết định rằng một rủi ro **có thật hoặc được đánh giá đủ khả năng gây tác động** có thể được giữ lại **trong phạm vi, điều kiện và thời hạn xác định**. Thẩm quyền và tiêu chuẩn phê duyệt phụ thuộc quy định tổ chức và các yêu cầu bắt buộc áp dụng.

Ví dụ: một dịch vụ legacy có thư viện chứa lỗ hổng đã biết. Nhóm chưa thể nâng dependency ngay vì thay đổi tương thích, nhưng dịch vụ chỉ chạy trong một môi trường đã giới hạn truy cập. Có thể **đề xuất** chấp thuận tạm thời với kiểm soát bù và kế hoạch sửa. Tuy nhiên, **được đề xuất không đồng nghĩa được chấp thuận**; một số loại rủi ro không được phép giữ lại dù có đề xuất.

### 9.1. Hồ sơ rủi ro phải trả lời những gì?

| Nội dung | Câu hỏi |
|---|---|
| **Risk ID và finding links** | Rủi ro liên quan findings nào, phiên bản nào? |
| **Mô tả kịch bản** | Điều xấu gì có thể xảy ra, điều kiện nào kích hoạt? |
| **Tài sản và môi trường** | Service, endpoint, dữ liệu, mạng, artifact nào chịu ảnh hưởng? |
| **Technical evidence** | Trace, API, source/sink, exception, method summary hoặc proof nào? |
| **Impact và likelihood** | Đánh giá theo tiêu chí của tổ chức ra sao? |
| **Compensating controls** | Những kiểm soát bù nào đang hoạt động và ai kiểm tra? |
| **Residual risk** | Sau controls, điều gì vẫn chưa được xử lý? |
| **Remediation plan** | Sẽ sửa khi nào, theo ticket nào, ai chịu trách nhiệm? |
| **Owner** | Ai theo dõi và chịu trách nhiệm về rủi ro? |
| **Approver** | Ai có thẩm quyền chấp thuận mức rủi ro này? |
| **Approval/expiry** | Phê duyệt lúc nào, hết hạn lúc nào? |
| **Reopen triggers** | Điều kiện nào buộc đánh giá lại sớm? |
| **Audit trail** | Ai đề xuất/duyệt, tài liệu và các lần thay đổi? |

Một comment `// accepted risk` do developer tự thêm không thể thay thế hồ sơ có đánh giá, quyền phê duyệt và thời hạn.

### 9.2. Chấp thuận khác remediation và mitigation

- **Remediation/fix:** sửa nguyên nhân trong code, dependency hoặc kiến trúc để loại nguy cơ tương ứng.
- **Mitigation:** giảm xác suất hoặc tác động, ví dụ giới hạn mạng, giám sát hoặc kiểm tra đầu vào phù hợp.
- **Risk acceptance:** đồng ý giữ lại **residual risk** sau khi đánh giá, dưới điều kiện được duyệt.
- **Risk transfer/avoidance:** những chiến lược quản lý khác; không đồng nghĩa với acceptance.

Một quyết định risk accepted **không biến lỗ hổng thành false positive**, và không tự tạo một suppression trong scanner.

## 10. Mẫu hồ sơ chấp thuận rủi ro

~~~yaml
risk_acceptance:
  id: "RISK-EXAMPLE-42"
  finding_ids:
    - "SCAN-EXAMPLE-17"
  asset: "legacy-admin-service"
  environment: "restricted-production"
  scenario: "Unpatched vulnerability in a deployed dependency"
  covered_artifact: "service-version-under-review"
  technical_evidence: "Link to reviewed scan trace and assessment"
  inherent_risk: "As assessed by authorized process"
  compensating_controls:
    - "Access restricted to approved administrative network"
    - "Monitoring and incident response ownership"
  residual_risk: "Documented in the risk assessment"
  owner: "named-responsible-team"
  approver: "authorized-risk-approver"
  approval_date: "YYYY-MM-DD"
  expiry_date: "YYYY-MM-DD"
  remediation_ticket: "WORK-EXAMPLE-9"
  reopen_if:
    - "The service becomes internet-accessible"
    - "The dependency or exposed operation changes"
    - "A compensating control stops working"
  status: "PROPOSED"
~~~

Đây là **ví dụ cấu trúc dữ liệu học thuật**, không phải schema chính thức của công cụ nào hoặc bằng chứng một rủi ro đã được duyệt. `PROPOSED` là trạng thái **chưa chấp thuận**. Trong thực tế cần dữ liệu xác minh, người duyệt đúng quyền và lưu lịch sử ra quyết định.

### 10.1. Vì sao acceptance cần ngày hết hạn?

Rủi ro có thể thay đổi nếu:

- Endpoint từ mạng nội bộ chuyển sang Internet;
- Dữ liệu xử lý trở nên nhạy cảm hơn;
- Dependency thêm bề mặt tấn công mới;
- Bằng chứng khai thác hoặc tác động trở nên nghiêm trọng hơn;
- Biện pháp bù bị tắt hoặc vận hành không hiệu quả;
- Tool tìm được source-to-sink path chưa được xét;
- Code, quyền truy cập hoặc mô hình triển khai thay đổi;
- Yêu cầu pháp lý/quy định mới có hiệu lực.

Vì vậy, approval cần **thời hạn và điều kiện tái đánh giá**; không được mặc định có hiệu lực vô thời hạn.

## 11. Ví dụ bảo mật Java: ba lựa chọn không sửa SQL injection

Giả sử `name` đến từ một HTTP request không tin cậy và được truyền tới repository:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

final class UnsafeRepository {
    void findByName(Connection db, String name)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + name + "'";

        try (Statement statement = db.createStatement()) {
            statement.executeQuery(sql);
        }
    }
}
~~~

Một taint analyzer với source model, luồng actual/formal và sink model có thể cảnh báo rằng **dữ liệu được ghép trực tiếp vào cú pháp SQL** tại `Statement.executeQuery(String)`.

Ba cách xử lý sai thường gặp:

1. **Suppress rule SQL injection** để báo cáo không còn đỏ;
2. **Thêm finding mới vào baseline** để nó không còn được tính là mới;
3. **Ghi false positive** vì chưa thử được một payload gây khai thác.

Cả ba đều **không sửa cách xây SQL**. Nếu nguy cơ là thật, nó vẫn tồn tại, bất kể dashboard hiển thị gì.

### 11.1. Hướng khắc phục ở vị trí giá trị SQL

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class SafeRepository {
    void findByName(Connection db, String name)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);
            ps.executeQuery();
        }
    }
}
~~~

`name` vẫn có thể untrusted về nguồn gốc, nhưng được **bind như dữ liệu** thay vì ghép vào SQL syntax. Đây là biện pháp phù hợp cho giá trị truy vấn. Placeholder thường không thay trực tiếp **tên bảng/cột**, nên cấu trúc SQL động cần thiết kế allowlist riêng.

### 11.2. Nếu không thể sửa trước release

Phải kiểm tra theo chính sách dự án:

1. Có thể tạm ngừng hoặc cô lập chức năng nguy hiểm không?
2. Nguy cơ nằm trong nhóm bắt buộc sửa trước phát hành không?
3. Biện pháp bù nào có thể giảm exposure?
4. Ai có quyền phê duyệt residual risk?
5. Hồ sơ có phạm vi, owner, expiry, điều kiện tái mở và remediation ticket chưa?
6. Nếu policy cho phép, cách quality gate thể hiện ngoại lệ **không che mất finding** là gì?

Không được dùng suppression đơn lẻ như cách **né trách nhiệm phê duyệt**. Risk acceptance không thay thế yêu cầu bắt buộc của tổ chức hoặc pháp luật.

## 12. Case study: false positive khác risk accepted

Xét phương thức:

~~~java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

Theo Java CFG, đường `text==null` kết thúc bằng `return`. Đến `text.length()`, tham số local `text` không bị gán lại và khác `null`. Nếu checker báo `MAYBE_NULL` tại phép gọi, đây có thể là **false positive do mất thông tin qua branch join**.

Xử lý hợp lý:

- Xác minh đường điều khiển và vị trí báo;
- Kiểm tra analyzer đã dùng đúng source/bytecode, JDK, ruleset;
- Cải thiện path sensitivity/model nếu có thể;
- Suppress **đúng rule/vị trí** với chú thích bằng chứng nếu chưa sửa analyzer;
- Thêm test hồi quy khi tool nâng version.

Không nên tạo một hồ sơ **chấp thuận rủi ro NullPointerException thật** nếu đã có chứng cứ đường gây lỗi là bất khả thi.

### 12.1. Một ví dụ tương tự nhưng cảnh báo có thể đúng

~~~java
final class SharedHolder {
    private volatile String value;

    int length() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }
}
~~~

Field `value` có thể bị thread khác sửa giữa hai lần đọc. `volatile` không biến hai lần đọc thành một snapshot. Vì vậy, dùng lập luận từ tham số local để suppress finding ở đây là thiếu cơ sở.

Một thay đổi phù hợp cho phép kiểm tra đơn giản:

~~~java
int length() {
    String current = value;
    return current == null ? 0 : current.length();
}
~~~

Đây là ví dụ lý do suppression phải dựa trên **ngữ nghĩa đường chạy thật**, không chỉ sự hiện diện của một câu `if`.

## 13. Baseline trong quá trình áp dụng phân tích tĩnh cho dự án cũ

Giả sử lần đầu bật các rules Java trên repository:

~~~text
Nullness findings: 45
Resource findings: 18
Style findings: 117
Total findings: 180
~~~

Một chính sách chuyển đổi có thể:

1. Ưu tiên xác minh và xử lý findings có tác động cao;
2. Tạo baseline từ tập tồn đọng được phép đưa vào backlog;
3. Chặn **findings mới** trong các PR theo rule/severity;
4. Đặt owner và mốc giảm nợ cho findings cũ;
5. Review baseline sau khi nâng tool và khi thay đổi coverage;
6. Không tự nhập findings mới vào baseline chỉ để CI xanh.

Sau một sprint:

~~~text
Initial baseline: 180
Current matched-to-baseline: 160
New findings: 2
Current visible total: 162
CI gate: FAIL if new finding violates policy
~~~

**20 finding không còn match chưa chắc là 20 lỗi đã được sửa**. Cần kiểm tra code changes, scan scope, fingerprint và tool configuration.

### 13.1. Một finding trong baseline vẫn cần chủ sở hữu

Nếu đó là nullness issue cũ tại repository module, baseline giúp không chặn mọi PR không liên quan. Nhưng finding vẫn cần ticket, mức ưu tiên và kế hoạch. Với security issue ở mức không chấp nhận được theo policy, việc nó là “cũ” không làm nó tự được quyền tiếp tục tồn tại.

## 14. Decision tree: chọn cơ chế theo tình huống

~~~mermaid
flowchart TD
    A["Analyzer tạo finding"] --> B{"Đủ bằng chứng triage?"}
    B -->|Không| U["Needs investigation / UNKNOWN"]
    B -->|Có| C{"False positive?"}
    C -->|Có| D["Sửa rule/model hoặc suppress hẹp có chứng cứ"]
    C -->|Không| E{"Có thể sửa trước release?"}
    E -->|Có| F["Fix + tests + re-scan"]
    E -->|Không| G{"Policy cho phép giữ rủi ro?"}
    G -->|Không| H["Block / escalate / remediate"]
    G -->|Có| I["Risk assessment và phê duyệt đúng thẩm quyền"]
    I --> J["Controls + owner + expiry + fix plan"]
    D --> K["Review lại khi code/tool đổi"]
    F --> K
    J --> K
~~~

**Baseline là trục phân loại thời gian**, không phải nhánh thay thế cho triage. Một finding **cũ** vẫn có thể là bug thật cần sửa hoặc một cảnh báo sai cần loại bỏ.

### 14.1. Bảng quyết định nhanh

| Tình huống | Hướng xử lý |
|---|---|
| Bug thật, sửa được | Fix code, regression tests và re-scan |
| False positive có chứng cứ | Sửa model hoặc suppression hẹp, ghi lý do |
| Existing findings trong backlog | Baseline để kiểm soát findings mới, giữ owner |
| Bug thật không thể sửa ngay | Đánh giá rủi ro, approval nếu policy cho phép, không giả FP |
| Scanner timeout hoặc thiếu dependency | Ghi UNKNOWN/incomplete, sửa phân tích |
| Finding mới trong PR | Triage và áp quality gate; không tự baseline |
| Warning do thư viện không có summary | Bổ sung model/contract hoặc điều tra, không suppress vội |
| Tool noisy diện rộng | Review rule/precision và benchmark; tránh tắt toàn bộ khả năng phát hiện |

## 15. Các nhãn dễ bị hiểu sai

Một nền tảng findings có thể hiển thị:

| Nhãn | Cần xác minh |
|---|---|
| **False positive** | Có bằng chứng rule báo sai theo property/scenario |
| **Not applicable** | Rule không áp dụng cho vùng code/tình huống |
| **Won't fix** | Quyết định không sửa; **không tự là approval rủi ro** |
| **Mitigated** | Có biện pháp giảm tác động/khả năng, nhưng residual risk vẫn cần đánh giá |
| **Risk accepted** | Quyết định quản trị hợp lệ, có phạm vi và thời hạn |
| **Suppressed/ignored** | Một cơ chế tool/gate; chưa chứng minh bug không tồn tại |
| **Baselined/existing** | Finding có từ mốc tham chiếu; chưa xác định trạng thái xử lý |
| **Resolved/fixed** | Cần kiểm tra sửa code/verify chứ không chỉ finding biến mất |

Một finding có thể ở trạng thái:

~~~text
Technical issue: OPEN
Baseline: EXISTING
Risk decision: ACCEPTED_UNTIL_EXPIRY
Remediation ticket: PLANNED
CI exception: SCOPE_LIMITED_AND_APPROVED
~~~

Không nên gộp tất cả vào `RESOLVED` nếu code chưa sửa. Cần theo dõi **trạng thái kỹ thuật** và **trạng thái governance** tách biệt.

## 16. Suppression, baseline và risk approval có thể cùng tồn tại

Ví dụ:

~~~text
Finding: SEC-EXAMPLE-9
Detected: verified security issue
Baseline: matched existing finding
Technical suppression: only for specified tool and file
Risk acceptance: approved under defined conditions
Expiry: finite review date
Remediation: scheduled and assigned
~~~

Cách diễn giải đúng:

- **Baseline** nói finding đã xuất hiện trong snapshot trước.
- **Suppression** quyết định cách một tool xử lý finding.
- **Risk acceptance** xác định quyền giữ residual risk trong thời hạn/phạm vi có người duyệt.
- **Remediation** là công việc khắc phục vẫn còn phải làm.

Khi approval hết hạn, finding **có thể vẫn nằm trong baseline** vì baseline là dữ liệu lịch sử; nhưng ngoại lệ quản trị **không tự gia hạn**. CI và quy trình release phải xem risk decision còn hợp lệ hay không theo policy.

Một approval của security owner cũng **không tự sinh suppression** trong scanner. Nếu cần policy exception kỹ thuật, nó phải được cấu hình có kiểm soát và liên kết tới hồ sơ rủi ro.
## 17. Vòng đời ngoại lệ cần có bước rà soát lại

~~~mermaid
flowchart TD
    A["Finding mới"] --> B["Triage và xác minh"]
    B --> C{"Đã chứng minh false positive?"}
    C -->|Có| D["Sửa model/rule hoặc suppress hẹp"]
    C -->|Không| E{"Lỗi thật và sửa ngay được?"}
    E -->|Có| F["Sửa code + kiểm tra hồi quy"]
    E -->|Không| G["Risk assessment theo policy"]
    G --> H{"Được phép và được duyệt?"}
    H -->|Không| I["Block / escalate / fix"]
    H -->|Có| J["Giới hạn phạm vi, controls, owner, expiry"]
    J --> K["Monitor và review định kỳ"]
    K --> L{"Hết hạn / bối cảnh đổi?"}
    L -->|Có| M["Reassess, revoke hoặc remediate"]
    L -->|Không| K
    D --> N["Review sau thay đổi code/tool"]
    F --> N
~~~

Một ngoại lệ phải có thể:

- **Tìm lại:** finding ID, rule, file, artifact, version;
- **Giải thích:** tại sao được miễn hoặc chấp nhận;
- **Kiểm tra:** guard, CFG, nguồn/đích, đường dẫn, chứng cứ runtime;
- **Giới hạn:** không lan sang rule, dữ liệu hoặc endpoint khác;
- **Theo dõi:** owner, trạng thái, thời hạn, biện pháp bù;
- **Rút lại:** khi điều kiện không còn đúng;
- **Audit:** ai yêu cầu, ai phê duyệt, ai thay đổi, vì sao.

Một suppression nằm trong source nhiều năm mà không ai biết lý do là **nợ vận hành**, không phải một quyết định ổn định được bảo đảm mãi mãi.

### 17.1. Vai trò và thẩm quyền

| Vai trò | Trách nhiệm |
|---|---|
| Developer/author | Thu thập trace, giải thích finding, đề xuất fix hoặc lý do suppression |
| Code reviewer/tech lead | Kiểm tra bằng chứng kỹ thuật và phạm vi miễn |
| Security/risk owner | Đánh giá tài sản, mức tác động và residual risk |
| Authorized approver | Chấp thuận/từ chối rủi ro trong hạn mức được giao |
| CI/platform owner | Cấu hình gate, baseline controls, expiry checks, audit trail |
| Service owner | Vận hành kiểm soát bù, theo dõi và sửa lỗi theo kế hoạch |

Đây là **mô hình trách nhiệm minh họa**, không phải chính sách cố định. Quyền phê duyệt phải được xác định bởi tổ chức.

## 18. Suppression cần gắn đúng rule và đúng vị trí

Một bản ghi ngoại lệ kỹ thuật **minh họa**:

~~~yaml
technical_suppression:
  rule_id: "POSSIBLE_NULL_DEREFERENCE"
  file: "src/main/java/com/acme/LegacyAdapter.java"
  method: "safeLength"
  fingerprint: "<tool-generated-id>"
  reason: "False positive; null branch returns before dereference"
  supporting_evidence: "Link to CFG review and regression test"
  ticket: "QUALITY-EXAMPLE-42"
  owner: "java-platform-team"
  review_if:
    - "Method body changes"
    - "Analyzer version changes"
  status: "PROPOSED"
~~~

Đây **không phải syntax chung của tools**. Trong sản phẩm thực tế, suppression có thể là annotation, comment, cấu hình riêng hoặc policy record. Không thể giả định trường `review_if` được scanner tự động thực thi.

### 18.1. Đánh giá độ rộng

Khi review một suppression, hỏi:

1. Có thể miễn đúng **một finding** thay vì cả method không?
2. Có cần miễn một **rule** hay chỉ một vị trí?
3. Có thể ghi lý do cạnh code để người sửa sau hiểu không?
4. Nếu method thêm một dòng nguy hiểm mới, warning có bị ẩn luôn không?
5. Tool có hỗ trợ phát hiện **unused suppression** khi cảnh báo gốc đã được sửa không?
6. Khi nâng rule version, lý do cũ còn đúng không?
7. Suppression có tác động tới IDE và CI như nhau không?

Nếu suppression quá rộng, một finding mới có thể biến mất khỏi báo cáo mà không ai rà soát — một dạng **mất tín hiệu phát hiện lỗi**, khác với false negative do thuật toán phân tích.

## 19. Tập finding trong CI: phải biết thứ tự xử lý

Để minh họa việc báo cáo, gọi:

- `F` là tập findings scanner phát hiện trước một bước lọc nào đó;
- `S` là tập findings bị suppression của bước ấy;
- `B` là các findings được match với baseline;
- `N` là findings mới so với baseline.

Trong **một mô hình báo cáo cụ thể**, có thể tính:

\[
Visible = F\setminus S
\]

\[
New = Visible\setminus B
\]

Nhưng **đó không phải công thức bắt buộc của mọi tool**. Một engine có thể bỏ qua rule ngay từ đầu, không tạo raw finding. Một nền tảng khác giữ suppressed findings trong database, áp baseline trước suppression hoặc tính severity threshold sau mọi bước.

### 19.1. Ví dụ đọc số liệu

~~~text
Raw findings detected: 120
Suppressed findings: 5
Visible findings: 115
Baseline-matched visible findings: 110
New visible findings: 5
CI gate: FAIL (new high-severity finding exists)
~~~

Trong trường hợp giả định này:

- Có **120** findings được ghi nhận trước bước suppression;
- **5** findings bị suppress theo policy kỹ thuật;
- **115** findings còn hiển thị;
- **110** findings thuộc baseline, vẫn chưa chắc đã sửa hay được phê duyệt;
- **5** findings là mới theo matching;
- Gate FAIL do chính sách đối với finding nghiêm trọng mới.

Không có suy luận rằng **5 suppressed findings** đều là false positives, hoặc tất cả **110 baseline findings** đều đã được chấp thuận rủi ro.

### 19.2. Không phải lúc nào cũng đo được raw total

Nếu engine bỏ qua vùng bị suppress **trước khi tạo finding**, hệ thống báo cáo không thể tự suy ra chính xác số findings đã bị bỏ qua. Phải ghi rõ giới hạn quan sát, tránh tự gán `raw_total = visible + ignored` khi không có dữ liệu.

Tương tự, nếu một module bị exclude thì không thể coi nó là “0 findings”. Nó thuộc **unscanned scope**.

## 20. Quality gate phải tách nhiều trạng thái

Một pipeline có thể ghi:

~~~text
STATIC ANALYSIS: COMPLETED
SCANNED MODULES: web, service, persistence
EXCLUDED MODULES: none
NEW HIGH-SEVERITY FINDINGS: 0
BASELINED FINDINGS: 37
SUPPRESSED FINDINGS: 4
ACTIVE RISK ACCEPTANCES: 1
EXPIRED RISK ACCEPTANCES: 0
QUALITY GATE: PASS
~~~

Cách đọc:

- **Completed:** tool báo đã hoàn tất phạm vi được cấu hình;
- **New high = 0:** không có finding mới thuộc ngưỡng này sau matching/filtering;
- **Baselined = 37:** còn các finding cũ cần theo dõi;
- **Suppressed = 4:** có ngoại lệ kỹ thuật, cần hiểu lý do;
- **Active risk acceptance = 1:** nếu số này lấy từ hệ thống quản trị đáng tin, đang có một quyết định rủi ro cần theo dõi;
- **Gate PASS:** đạt **chính sách release**, **không chứng minh mọi tính chất an toàn**.

Một pipeline cần phân biệt ít nhất:

| Trạng thái | Ý nghĩa |
|---|---|
| **Tool execution failed** | Scan không chạy đúng; không được dùng 0 findings |
| **Partial/timeout/UNKNOWN** | Có vùng/đường chưa được phân tích đủ |
| **Policy PASS/FAIL** | Đạt/không đạt tiêu chí release đã quy định |
| **No warnings** | Không có finding hiển thị theo cấu hình |
| **Property SAFE** | Chứng minh sound cho tính chất cụ thể dưới assumptions |
| **Approved exception** | Quyết định governance có phạm vi/thời hạn |

Nếu tool timeout mà hệ thống coi “không tạo finding mới” là PASS, đó là lỗi **thiết kế gate/diễn giải kết quả**, không phải bằng chứng source code an toàn.

## 21. Những thay đổi bắt buộc xem lại ngoại lệ

| Sự kiện | Điều cần rà soát |
|---|---|
| Method có suppression bị sửa | Guard hoặc invariant còn đúng? |
| Suppression chuyển từ dòng sang class | Có che warnings mới không? |
| Scanner/ruleset nâng version | Rule semantics và baseline fingerprints có đổi? |
| JDK hoặc dependency đổi version | Bytecode/hành vi thư viện/contract có còn đúng? |
| Module mới được exclude | Coverage giảm bao nhiêu? |
| Endpoint được mở công khai | Exposure có vượt phạm vi approval cũ không? |
| Biện pháp bù mất hiệu lực | Residual risk có tăng? |
| Dữ liệu xử lý chuyển sang nhạy cảm | Tác động bảo mật/pháp lý có đổi? |
| Có kỹ thuật khai thác hoặc trace mới | Risk assessment cũ có còn đúng? |
| Risk acceptance hết hạn | Có cần block, fix hay xin phê duyệt mới? |
| Finding biến mất khỏi báo cáo | Được sửa thật hay do thay đổi matching/scope? |
| Refactor làm thay đổi source/bytecode | Fingerprint và vị trí suppression có còn gắn đúng finding? |

Không nên coi acceptance hoặc suppression là **giấy phép vĩnh viễn** áp dụng cho mọi phiên bản, môi trường và tài sản.

## 22. Chỉ số nên theo dõi

| Chỉ số | Giá trị quản trị | Rủi ro khi diễn giải |
|---|---|---|
| **New findings** | Phát hiện hồi quy theo baseline | Matching/coverage có thể sai |
| **Existing findings** | Nợ tồn tại | Không mặc nhiên chấp thuận |
| **Suppression count** | Độ lớn vùng miễn rule | Tool có thể không đếm raw suppressed |
| **High-severity open** | Vấn đề cần ưu tiên | Severity scanner không thay thế assessment |
| **Expired acceptances** | Ngoại lệ cần xử lý ngay | Phải lấy từ hệ thống approval |
| **Time to triage** | Khả năng phản hồi | Nhanh không đồng nghĩa đúng |
| **Time to fix** | Khả năng khắc phục | Cần xét loại finding và phạm vi |
| **Baseline debt trend** | Tiến độ xử lý tồn đọng | Match biến mất chưa chắc fix |
| **Coverage/completeness** | Độ đáng tin của số liệu | Exclusions/timeout làm méo kết luận |
| **Suppression review age** | Nguy cơ lý do cũ hết phù hợp | Cần review khi code/tool thay đổi |

**Tối ưu duy nhất số warning bằng 0 là sai mục tiêu.** Dashboard có ít findings vì quét ít code hoặc nhiều suppression có thể kém đáng tin hơn một hệ thống công bố rõ vấn đề và quản trị chúng tốt.

## 23. Cách triển khai trong IDE, build và CI

### 23.1. IDE: phản hồi nhanh

IDE inspections có thể hỗ trợ local suppression, nhưng:

- Rule ID/engine có thể khác build analyzer;
- Code chưa compile, indexing/classpath chưa hoàn chỉnh;
- Một suppression trong IDE có thể không tác động đến compiler hoặc CI;
- Một finding có thể bị tạm ẩn mà vẫn có rủi ro thật.

Không coi “IDE không còn warning” là kết quả toàn hệ thống.

### 23.2. Build: đúng source/bytecode và dependency graph

Trong build Java, cần dùng đúng:

- JDK/source level;
- `.java` và `.class` artifact;
- Dependencies/classpath/module path;
- Annotation processors, generated code;
- Library summaries và models;
- Rule configuration và suppression parser.

Ví dụ, nếu annotation có retention chỉ `SOURCE` thì analyzer chỉ đọc bytecode có thể không thấy annotation đó. Một suppression trong file config có thể cần được version-control và nạp nhất quán ở local/CI.

### 23.3. CI: kết hợp tín hiệu kỹ thuật và governance

Một quality gate rõ ràng nên:

1. Fail hoặc báo rõ khi tool không chạy/không hoàn tất theo chính sách;
2. So findings hiện tại với baseline versioned;
3. Xét findings mới theo severity/category;
4. Công bố findings cũ chưa sửa;
5. Công bố suppressions, exclusions và lý do;
6. Xác minh ngoại lệ governance còn hiệu lực trước khi miễn gate;
7. Ghi artifact/tool/config và audit trail;
8. Không cho PR tự gia hạn risk acceptance hoặc tự baseline findings quan trọng mà thiếu review.

Một số tool Java thiên về AST/style, một số đọc bytecode hoặc thực hiện taint analysis. **Không có chuẩn chung** rằng `@SuppressWarnings`, baseline format và approval sẽ được mọi tool hiểu giống nhau. Khi triển khai cụ thể phải đối chiếu tài liệu/phiên bản được sử dụng.

## 24. Quy trình triển khai từng bước cho dự án Java

**Giai đoạn A — Chuẩn bị**

1. Chọn tool/ruleset và nêu rõ loại thuộc tính: nullness, bounds, resources, taint, style.
2. Liệt kê module, dependencies, entry points và code bị exclude.
3. Xác lập quyền của developer, reviewer, security owner và authorized approver.
4. Ghi rõ những loại rủi ro **bắt buộc sửa** hoặc không thể chấp thuận.

**Giai đoạn B — Triage lần quét đầu**

5. Chạy scanner và kiểm tra trạng thái hoàn tất;
6. Phân loại findings nghiêm trọng trước;
7. Xác minh false positives với CFG/data flow và version thực;
8. Tạo tickets cho lỗi thật, findings chưa xác minh và quản lý tồn đọng.

**Giai đoạn C — Áp dụng cơ chế**

9. Sửa code với lỗi có thể sửa;
10. Dùng suppression hẹp nếu cảnh báo sai đã có chứng cứ và model chưa thể cải thiện;
11. Lập baseline để ngăn phát sinh nợ mới;
12. Với rủi ro thật chưa sửa, chỉ dùng risk acceptance khi policy cho phép và approval hợp lệ.

**Giai đoạn D — Kiểm soát hồi quy**

13. Trên PR, kiểm tra findings mới và mọi thay đổi suppression/baseline;
14. Lưu trạng thái approval, expiry, controls, review triggers;
15. Sau sửa lỗi, chạy unit/integration tests và scan lại;
16. Sau nâng tool/JDK, so baseline matching và coverage;
17. Báo các chỉ số mới/cũ/suppressed/accepted/expired/incomplete riêng biệt.
## 25. Bài tập thực hành

### Bài 1 — Chọn đúng ba cơ chế

Một repository có 40 findings cũ, trong đó 5 đã được chứng minh false positive và 3 là nguy cơ bảo mật thật chưa thể sửa ngay.

**Hỏi:** Cơ chế nào quản lý tồn đọng trong CI, cơ chế nào phù hợp cho cảnh báo sai, và cơ chế nào phải gắn với quyết định quản trị?

### Bài 2 — Baseline và quality gate

~~~text
Total findings: 75
Matched to baseline: 75
New findings: 0
Gate: PASS
~~~

**Hỏi:** Có thể khẳng định 75 finding đều được chấp thuận rủi ro hoặc ứng dụng không có lỗi không?

### Bài 3 — Suppression quá rộng

Developer chỉ cần miễn một unchecked cast đã có bằng chứng, nhưng đặt `@SuppressWarnings("unchecked")` trên toàn class.

**Hỏi:** Nếu một phép cast sai mới xuất hiện ở method khác trong cùng class, điều gì có thể xảy ra? Nên làm gì?

### Bài 4 — False positive về nullness

~~~java
static int lengthSafely(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
~~~

Một scanner vẫn báo null dereference tại `value.length()`. **Hỏi:** Cần chứng minh điều gì trước khi suppress?

### Bài 5 — Field shared và nullness

~~~java
volatile String text;

int getLength() {
    if (text != null) {
        return text.length();
    }
    return 0;
}
~~~

**Hỏi:** Có thể mặc nhiên gọi warning là false positive không? Viết phiên bản dùng local snapshot.

### Bài 6 — Finding mới bị đưa vào baseline

Một PR giới thiệu việc ghép input HTTP vào raw SQL. CI báo finding mới. Tác giả tạo baseline mới chứa finding để gate PASS.

**Hỏi:** Đây là cách xử lý phù hợp không? Cần những bước nào?

### Bài 7 — Approval có thời hạn

Một rủi ro được phê duyệt tạm thời 30 ngày; finding kỹ thuật vẫn chưa được sửa. Khi hết hạn, nó vẫn được baseline matching.

**Hỏi:** Approval còn hiệu lực không? Baseline có tự thay đổi không? Phải làm gì?

### Bài 8 — Thay đổi fingerprint

Một lần nâng scanner khiến 100 findings cũ hiện thành 140 findings “new”.

**Hỏi:** Có thể đổ lỗi ngay cho developer đã thêm 140 lỗi không? Những yếu tố nào cần so sánh?

### Bài 9 — Suppression và runtime

`unsafeLegacyRead()` trong `SuppressionDemo` có `@SuppressWarnings("unchecked")` nhưng vẫn ném `ClassCastException`.

**Hỏi:** Vì sao điều đó không mâu thuẫn với suppression? Kết quả build nói lên điều gì?

### Bài 10 — Không rõ behavior của thư viện

Scanner báo resource leak vì `helper.consume(stream)` thuộc JAR chưa có body/summary, và caller không tự đóng stream.

**Hỏi:** Có nên tự đóng finding là false positive không? Có nên chấp thuận rủi ro ngay không? Cần thu thập chứng cứ nào?

### Bài 11 — Thiếu quyền approval

Một lập trình viên thêm comment `// risk accepted until next quarter` nhưng không có owner, risk assessment hoặc người phê duyệt.

**Hỏi:** Comment này có đủ để miễn CI gate không? Hồ sơ cần những gì?

### Bài 12 — Scanner “sạch” vì mất coverage

Số findings giảm từ 200 còn 80 sau khi pipeline bị đổi, nhưng `persistence` không còn nằm trong phạm vi scan.

**Hỏi:** Có thể báo “120 lỗi đã sửa” không? Làm sao kiểm tra?

### Bài 13 — Suppression và exclusion

Module `legacy` không còn warning vì đã bị loại khỏi danh sách modules được phân tích.

**Hỏi:** Đây có nhất thiết là suppression từng finding không? Báo cáo phải nói gì?

### Bài 14 — Bối cảnh thay đổi

Risk acceptance được duyệt khi một endpoint chỉ ở mạng nội bộ. Sau release, endpoint trở nên công khai qua Internet.

**Hỏi:** Approval cũ có mặc nhiên còn phù hợp không? Cần hành động gì?

### Bài 15 — Một finding, nhiều trạng thái

Một lỗi bảo mật đã xác nhận, nằm trong baseline, chưa sửa và **không** có approval rủi ro.

**Hỏi:** Nên ghi `RESOLVED`, `ACCEPTED` hay `OPEN + EXISTING + NOT_APPROVED`? Vì sao?

### Bài 16 — Dashboard misleading

Dashboard báo:

~~~text
Visible findings: 0
Suppressed findings: 20
Excluded module count: 2
Unresolved risk approvals: unknown
~~~

**Hỏi:** Có thể nói “không còn nợ kỹ thuật và nguy cơ bảo mật” không? Cần thêm thông tin gì?

### Bài 17 — Cảnh báo không còn xuất hiện

Một finding từng có suppression biến mất sau khi nâng tool. Không ai thay code.

**Hỏi:** Có thể xóa suppression và báo code đã được sửa không? Cần kiểm tra những gì?

### Bài 18 — Risk acceptance được duyệt nhưng tool vẫn báo

Bộ phận quản trị đã duyệt giữ một nguy cơ trong 45 ngày. Scanner CI vẫn tạo finding và gate FAIL.

**Hỏi:** Scanner sai không? Nếu policy cho phép miễn gate, cơ chế nào cần được quản trị?

### Bài 19 — Zero new nhưng partial scan

CI chỉ quét được một nửa các modules vì lỗi dependencies, trả 0 findings mới và pipeline gắn `PASS`.

**Hỏi:** Sai sót trong cách diễn giải là gì? Nên ghi trạng thái nào?

### Bài 20 — Thiết kế kiểm thử ngoại lệ

**Hỏi:** Đề xuất ít nhất bốn regression cases để xác minh hệ thống suppression/baseline/gate không vô tình che lỗi mới, và để một false positive đã được chứng minh không gây nhiễu trở lại.

## 26. Gợi ý đáp án

**Bài 1.** Baseline giúp phân biệt findings mới với tồn đọng; suppression hẹp phù hợp cho 5 false positives nếu model chưa sửa được; ba rủi ro thật cần fix hoặc risk assessment/approval đúng thẩm quyền khi policy cho phép giữ lại.

**Bài 2.** Không. Baseline là mốc lịch sử, không phải approved risk. Gate PASS chỉ nói không có finding mới theo cấu hình; 75 findings vẫn còn tồn tại.

**Bài 3.** Warning cho cast mới có thể bị ẩn. Giảm suppression xuống vị trí/method tối thiểu được công cụ hỗ trợ và ghi lý do, test, review trigger.

**Bài 4.** Phải xác minh nhánh null kết thúc trước phép dereference, local không bị gán lại và scan đúng source/bytecode. Sau đó ghi bằng chứng CFG hoặc cải thiện rule trước khi suppress hẹp.

**Bài 5.** Không. Field có thể đổi giữa hai lần đọc khi concurrency. Ví dụ `String current=text; return current==null ? 0 : current.length();`. Điều này xử lý riêng nguy cơ hai lần đọc field.

**Bài 6.** Không nên dùng cập nhật baseline để bypass finding mới. Phải xác minh source-to-sink, sửa bằng API phù hợp (ví dụ `PreparedStatement` cho SQL value) hoặc theo policy rủi ro với quyết định hợp lệ, nếu được phép.

**Bài 7.** Approval hết hạn không tự gia hạn vì finding còn baseline. Cần reassessment, fix, thu hồi ngoại lệ hoặc phê duyệt mới theo quy trình. Baseline vẫn có thể ghi nhận lịch sử.

**Bài 8.** Không. So code changes, ruleset, scanner version, fingerprint/matching, JDK/dependencies, phạm vi scan và suppression/exclusions.

**Bài 9.** Suppression chỉ tác động cảnh báo unchecked cast thích hợp, không biến cast runtime thành an toàn. Build qua được không chứng minh không có `ClassCastException`.

**Bài 10.** Chưa đủ dữ kiện. Tìm library body/bytecode, contract ownership, exceptional paths và bản JAR thực tế. Nếu xác nhận có rủi ro, áp policy sửa/đánh giá; không tự gắn false positive hoặc approval.

**Bài 11.** Không. Cần risk ID, scope, scenario, evidence, impact, controls, owner, approver có thẩm quyền, ngày hiệu lực/hết hạn, remediation và audit trail.

**Bài 12.** Không. Findings có thể mất vì module không được quét. So scope và trạng thái tool, chạy lại cùng coverage, xác minh code fix trước khi ghi giảm nợ.

**Bài 13.** Không. Đây có thể là exclusion khỏi scope, không phải suppression riêng. Báo modules chưa phân tích và giới hạn kết luận.

**Bài 14.** Không mặc định. Exposure đã thay đổi nên phải mở lại assessment, xem xét controls, scope và phê duyệt lại hoặc fix/block.

**Bài 15.** Giữ `OPEN + EXISTING + NOT_APPROVED`; baseline không đóng kỹ thuật, và chưa có approval/khắc phục nên không được gắn `ACCEPTED`/`RESOLVED`.

**Bài 16.** Không. Visible bằng 0 có thể do 20 findings bị suppress và hai modules không quét. Cần trạng thái scanner, scope, raw count nếu có, severity, baseline debt và các approval còn/hết hiệu lực.

**Bài 17.** Chưa thể kết luận. Kiểm tra rule có đổi/tắt, fingerprint, scan coverage và báo cáo raw. Nếu suppression không còn cần thiết, có thể xóa sau review, nhưng không ghi “fixed” khi không sửa code và chưa có bằng chứng.

**Bài 18.** Scanner không sai khi tiếp tục tìm thấy vấn đề. Approval là trạng thái governance, không phải tắt rule. Nếu policy cho phép, CI/platform owner có thể thiết lập ngoại lệ gate **hẹp, có expiry và liên kết approved risk record**, vẫn giữ finding trong audit.

**Bài 19.** Đây là **INCOMPLETE/PARTIAL/UNKNOWN** theo phạm vi cần quét, không phải một bằng chứng không có findings mới ở toàn repository. Gate nên xử lý scan failure/partial theo chính sách, không mặc định PASS.

**Bài 20.** Ví dụ: (1) false-positive guard với suppression hẹp: không gate sai; (2) thêm null dereference thật ở method khác: vẫn phát cảnh báo; (3) thêm raw SQL injection mới sau baseline: không được auto-baseline, gate xử lý; (4) baseline cũ sau dời dòng/refactor: matching hoặc review có thể giải thích; (5) approval hết hạn: ngoại lệ gate không còn hiệu lực; (6) module bị exclude/timeout: báo incompleteness thay vì 0 issues.

## 27. Checklist trước khi chấp nhận một ngoại lệ

1. **Finding chính xác nào?** Rule ID, method, source/bytecode, location và artifact?
2. **Tình trạng kỹ thuật?** True positive, false positive hay chưa xác minh?
3. **Có chứng cứ chưa?** CFG/path condition, data-flow trace, witness hoặc library contract?
4. **Có thể sửa code?** Chi phí sửa so với tác động và tests cần chạy?
5. **Suppression nhỏ nhất chưa?** Có thể che findings mới trong vùng khác?
6. **Baseline mốc nào?** Rule/JDK/tool versions và fingerprint matching đáng tin?
7. **Existing debt có owner?** Có backlog và lộ trình không?
8. **Rủi ro nào cần approval?** Có thuộc loại được phép giữ theo policy không?
9. **Đã đúng thẩm quyền?** Approver, residual risk, controls và scope xác thực chưa?
10. **Thời hạn và triggers?** Hết hạn, thay đổi exposure/dependency, controls không còn đúng?
11. **Có audit trail?** Ai đề xuất/duyệt, lý do, ticket và version?
12. **CI có minh bạch?** New, existing, suppressed, excluded, accepted, expired, incomplete?
13. **Source vs bytecode đúng bản?** Classpath/JDK/annotation retention và generated code?
14. **Regression được giữ?** Case có lỗi thật vẫn bị phát hiện và case false positive được giải thích?
15. **Ngôn ngữ báo cáo trung thực?** Gate PASS không bị viết thành chương trình “proven safe”?

## 28. Tổng kết

- **Suppression** điều chỉnh **cách cảnh báo được phát, hiển thị hoặc tính trong tool/pipeline**. Nó có thể cần thiết với false positives đã chứng minh nhưng không sửa mã hay loại rủi ro.
- **Baseline** lưu **tập findings tại mốc tham chiếu** để ưu tiên ngăn phát sinh vấn đề mới. Nó không khiến findings cũ trở thành an toàn hoặc mặc nhiên được duyệt.
- **Risk acceptance** là **quyết định quản trị giữ lại residual risk** trong phạm vi, thời hạn và điều kiện nhất định, với người có thẩm quyền và trách nhiệm giám sát.
- Một finding có thể **vừa thuộc baseline, vừa suppressed, vừa có acceptance hợp lệ**; ba trạng thái phải được kiểm soát độc lập.
- **False positive** cần chứng cứ về CFG, data flow, library model hoặc tính khả thi. **Bug thật chưa sửa** cần khắc phục hoặc quy trình rủi ro phù hợp, không được giả vờ là false positive.
- **Số warning giảm không chứng minh chất lượng tăng** khi phạm vi quét giảm, suppression tăng, fingerprint đổi hoặc tool timeout.
- Trong **IDE, build và CI**, chất lượng quy trình phụ thuộc vào khả năng **phát hiện, phân loại, công bố, chấp thuận đúng quyền, kiểm soát thời hạn và xác minh hồi quy**.

**Câu hỏi then chốt:** “Chúng ta muốn **giảm nhiễu của cảnh báo sai**, **quản lý tồn đọng để ngăn lỗi mới**, hay **chấp thuận có điều kiện một rủi ro thật**? Mỗi mục tiêu đòi một cơ chế, bằng chứng và cấp trách nhiệm khác nhau.”






