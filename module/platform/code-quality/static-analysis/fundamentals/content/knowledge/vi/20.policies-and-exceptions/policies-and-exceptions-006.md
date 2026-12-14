# Ghi lý do, bằng chứng, người chịu trách nhiệm và điều kiện xem xét lại

Một nhóm phát triển có thể quyết định **không sửa ngay** một cảnh báo phân tích tĩnh Java. Quyết định ấy không nhất thiết sai: cảnh báo có thể là *false positive*, một quy tắc style có ngoại lệ hợp lý hoặc một rủi ro đã được phê duyệt tạm thời. Vấn đề phát sinh khi nhóm chỉ bấm **“Ignore”**, **“Won't fix”** hoặc tắt rule mà không ghi lại *tại sao*, *dựa vào đâu*, *ai chịu trách nhiệm* và *khi nào phải đánh giá lại*. Sáu tháng sau, mã, framework và đường gọi thay đổi; lý do ban đầu có thể không còn đúng, nhưng ngoại lệ vẫn đang che cảnh báo.

Bài học **“Ghi lý do, bằng chứng, người chịu trách nhiệm và điều kiện xem xét lại”** thuộc chương **Chính sách và ngoại lệ**, module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Đây là một kỹ năng thực hành khi dùng công cụ phân tích tĩnh mã nguồn và bytecode Java để tìm vấn đề về luồng điều khiển, luồng dữ liệu, nullness, tài nguyên, API và bảo mật, rồi quản trị kết quả trong IDE, build và CI.

**Thông điệp trọng tâm:** một ngoại lệ đáng tin không chỉ là “được phép bỏ qua cảnh báo”. Nó là **hồ sơ quyết định có thể truy vết**, gắn với một **phạm vi rất cụ thể**, chứa **bằng chứng và trách nhiệm**, đồng thời có **điều kiện hết hiệu lực**. Hồ sơ ấy phải cho người khác biết ngoại lệ vẫn phù hợp hay cần mở lại khi hệ thống thay đổi.

Sau bài học, bạn có thể:

- Phân biệt **false positive có chứng cứ**, **vi phạm thật được chấp nhận**, **finding chưa xác minh**, **baseline** và **suppression**.
- Ghi đúng **lý do**, **bằng chứng**, **owner**, **approver**, **phạm vi**, **thời hạn** và **review trigger** cho một ngoại lệ.
- Giải thích vì sao **điều kiện xem xét lại dựa trên sự kiện** quan trọng bên cạnh ngày hết hạn.
- Áp dụng vào các ví dụ Java: NPE sau guard, API resource có chuyển quyền sở hữu, SQL injection và mã sinh vi phạm quy ước.
- Phác thảo quy trình yêu cầu, phê duyệt, kiểm tra lại và thu hồi ngoại lệ trong CI mà không tự làm mất khả năng phát hiện lỗi.
- Phân biệt một báo cáo cảnh báo “xanh” với một hệ thống thật sự được quản trị rủi ro.

## 1. Vì sao ngoại lệ cần hồ sơ riêng?

Công cụ phân tích tĩnh thường phát hiện nhiều kiểu vấn đề khác nhau. Một rule có thể:

- Thấy một phép dereference có khả năng nhận `null`.
- Truy dấu dữ liệu từ HTTP request tới câu lệnh SQL.
- Nhận ra một `InputStream` chưa được đóng trong phương thức.
- Cảnh báo tên field không đúng convention.
- Báo phương thức có độ phức tạp vượt ngưỡng.

Tất cả có thể được hiển thị dưới dạng “finding”, nhưng không có nghĩa mọi finding đều là bug runtime đã xác nhận. Người phụ trách phải **đọc đúng claim của rule**, rồi mới quyết định sửa, cải thiện mô hình phân tích hoặc xin ngoại lệ.

Nếu bỏ qua một finding không có hồ sơ:

1. Người review tiếp theo không biết đó là **false positive** hay **rủi ro thật**.
2. Khi thêm caller hoặc đổi API, tiền đề “đường lỗi không reachable” có thể sai.
3. Việc nâng cấp analyzer có thể sửa false positive cũ, nhưng suppression vẫn ẩn cảnh báo mới.
4. Một thay đổi dependency làm annotation hoặc sanitizer mang semantics khác mà không ai kiểm tra lại.
5. Báo cáo CI có thể hiển thị “0 vấn đề” dù một số vi phạm quan trọng vẫn tồn tại.
6. Người phê duyệt trước đây có thể đã chuyển vai trò; quyết định không còn chủ sở hữu.

**Ngoại lệ cần được quản lý như một quyết định kỹ thuật có vòng đời**, không phải một thao tác tắt thông báo vĩnh viễn.

## 2. Phân biệt “kết luận kỹ thuật” với “quyết định xử lý”

Trước khi tạo ngoại lệ, tách **hai trục**:

| Trục | Câu hỏi | Giá trị điển hình |
| --- | --- | --- |
| **Technical verdict** | Rule đã phát hiện đúng một vi phạm theo hợp đồng/phạm vi chưa? | `TRUE_POSITIVE`, `FALSE_POSITIVE`, `UNKNOWN`, hoặc `NOT_APPLICABLE` khi có cơ sở |
| **Disposition** | Nhóm quyết định làm gì với finding? | `FIX`, `MODEL_CORRECTION`, `ACCEPT_TEMPORARILY`, `SUPPRESS_WITH_EVIDENCE`, `INVESTIGATE` |

Một **true positive được chấp thuận** vẫn là true positive. Đổi nhãn sang false positive chỉ vì CI cần xanh là làm sai bản chất số liệu. Ngược lại, một false positive đã được chứng minh không phải “rủi ro thật được dự án chấp nhận”.

Một **unknown finding** chưa đủ chứng cứ để xác nhận hoặc bác bỏ. Việc không tái hiện được lỗi trong test hoặc chưa xảy ra sự cố production **không đủ** để đổi unknown thành false positive.

### Ma trận lựa chọn thực tế

| Verdict | Cách hiểu | Hướng xử lý phù hợp |
| --- | --- | --- |
| **TP — lỗi thực, có thể sửa** | Code hoặc cấu hình vi phạm hợp đồng/thuộc tính | Sửa nguyên nhân; thêm kiểm thử hồi quy; không cần ngoại lệ lâu dài |
| **TP — chưa thể sửa ngay** | Vi phạm vẫn tồn tại; tổ chức chủ động chịu rủi ro trong giới hạn | Quy trình risk acceptance, biện pháp bù, owner, approver, hạn rà soát, kế hoạch khắc phục |
| **FP đã chứng minh** | Đường được báo không thể gây vi phạm trong phạm vi đã chứng minh | Ưu tiên sửa model/rule; nếu chưa thể, suppression hẹp kèm proof |
| **Finding đúng về style/metric nhưng có ngoại lệ** | Mã vi phạm chuẩn/threshold đang áp dụng | Ngoại lệ quy ước/thiết kế được duyệt trong phạm vi chính xác |
| **Unknown** | Thiếu dữ liệu, thiếu mô hình hoặc timeout | Bổ sung bằng chứng; nếu cần quyết định vận hành tạm thời, không khai báo nhầm verdict |
| **Không còn áp dụng theo policy mới** | Rule/config chưa khớp chính sách hiện hành | Cập nhật rule hoặc policy version; ghi thay đổi chứ không gắn nhãn lỗi giả tùy tiện |

**Chính sách** là quy tắc áp dụng rộng; **ngoại lệ** là quyết định không áp dụng cách xử lý mặc định cho một trường hợp đã xác định. Ngoại lệ không nên âm thầm trở thành chính sách mới cho cả dự án.

## 3. Năm trường không thể thiếu trong hồ sơ

Một bản ghi tối thiểu có thể tóm gọn theo năm câu hỏi:

| Thành phần | Phải trả lời | Ví dụ tốt | Ví dụ không đủ |
| --- | --- | --- | --- |
| **Lý do (reason)** | Vì sao không xử lý theo mặc định? | “Báo NPE tại `length()` sai vì `requireNonNull` chặn null trước điểm dùng” | “Tool báo linh tinh” |
| **Bằng chứng (evidence)** | Điều gì có thể kiểm tra lại? | CFG, contract, test null/nonnull, phiên bản analyzer | “Tôi nghĩ an toàn” |
| **Người chịu trách nhiệm (owner)** | Ai cập nhật hoặc thu hồi ngoại lệ? | Nhóm sở hữu module và người phụ trách rõ vai trò | “Team nào đó” |
| **Phạm vi và thời hạn** | Chỉ ngoại lệ cho rule, location và phiên bản nào? | Một finding ở một method, có mốc rà soát | “Tắt toàn bộ rule mãi mãi” |
| **Điều kiện xem xét lại (review trigger)** | Thay đổi nào khiến lý do cũ có thể sai? | Thêm caller, đổi guard/contract, nâng tool hoặc hết hạn | “Khi rảnh sẽ xem” |

Trong thực tế, nên bổ sung **người phê duyệt**, **loại verdict**, **ảnh hưởng**, **biện pháp giảm thiểu**, **kế hoạch khắc phục**, **liên kết bằng chứng** và **trạng thái vòng đời**. Nhưng năm mục trên là nền tảng giúp ngoại lệ không mất ngữ cảnh.

Một hồ sơ tốt phải đọc được bởi **người không tham gia buổi thảo luận ban đầu**. Nếu họ cần hỏi lại tác giả “ngoại lệ này có nghĩa gì?” thì bản ghi chưa đủ.

## 4. Viết lý do: giải thích nguyên nhân, không ghi cảm xúc

**Lý do** nên nêu nguyên nhân khiến quyết định khác với chính sách mặc định. Một dòng lý do đủ cụ thể thường có cấu trúc:

```text
Vì [thuộc tính của rule] được đánh giá là [verdict]
dựa trên [điều kiện/hợp đồng],
nên nhóm chọn [hành động] trong [phạm vi],
thay vì [hành động mặc định].
```

### Ví dụ lý do kém và tốt hơn

| Lý do kém | Lý do có thể kiểm tra |
| --- | --- |
| “False positive.” | “Rule NPE không xét normal postcondition của `Objects.requireNonNull`; local `name` không được gán lại trước `length()`.” |
| “Mã cũ.” | “API cũ phải giữ tên field để tương thích schema phiên bản X; đổi tên trước khi migration sẽ phá binding của client đang hỗ trợ.” |
| “Đã test.” | “Integration test Y gọi endpoint với input thiếu trường và xác nhận validation chặn trước khi vào sink; áp dụng ở profile Z.” |
| “Không rủi ro.” | “Trong bản deploy A, method chỉ reachable từ handler có guard; đã kiểm tra mọi caller và không có reflection/plugin theo cấu hình hiện hành.” |
| “Sửa tốn công.” | “Rủi ro đã xác nhận, migration cần thay hợp đồng với client; phương án bù đã được phê duyệt đến kỳ phát hành B.” |

Không có nghĩa ví dụ “tốt hơn” tự động là đúng: người tạo ngoại lệ phải **thực sự xác minh** các điều kiện được viết ra. Đừng sao chép ngôn ngữ chứng minh vào hồ sơ khi mới chỉ suy đoán.

**Không dùng “won't fix” làm reason duy nhất.** Đó là disposition, chưa giải thích tại sao.

## 5. Bằng chứng: phải liên quan đúng claim của rule

Bằng chứng tốt hỗ trợ một **mệnh đề cụ thể** mà công cụ đưa ra.

- Rule `possible-null-dereference` cần xem **giá trị receiver tại dòng dereference**.
- Rule `resource-leak` cần xem **quyền sở hữu và đường đóng tài nguyên**.
- Rule `SQL-injection` cần xem **source không tin cậy, propagation, sink và phương pháp parameterization**.
- Rule `unreachable-code` cần xem **entrypoint, call graph, framework callback và reflection**.
- Rule `naming-convention` cần xem **quy chuẩn đang áp dụng và ngoại lệ được policy cho phép**.
- Rule `complexity-threshold` cần xác nhận **công thức/phiên bản tool**, không thể nói metric sai chỉ vì dự án thấy phương thức dễ đọc.

### Phân cấp bằng chứng

| Bằng chứng | Có giá trị gì? | Giới hạn cần ghi |
| --- | --- | --- |
| **Ngữ nghĩa Java + lập luận CFG** | Có thể chứng minh guard ngăn đường lỗi | Phải xét đúng các đường, exception và tác động giữa guard và sink |
| **Hợp đồng API đã xác minh** | Xác định tiền/hậu điều kiện và ownership | Contract có thể sai implementation hoặc không được thực thi |
| **Unit/integration test tái hiện** | Xác nhận hành vi trên input/build cụ thể | Không bao phủ mọi input, concurrency và deployment |
| **Trace/witness từ analyzer** | Giải thích đường được mô hình hóa | SAT/witness chưa replay không tự là hành vi đã quan sát |
| **Artifact/config snapshot** | Gắn kết luận với phiên bản thực | Bản deploy khác có thể dùng profile/entrypoint khác |
| **Review độc lập có lập luận** | Giảm bỏ sót giả định | Ý kiến không thay proof, test hay hợp đồng |
| **Không thấy lỗi trong log** | Quan sát workload đã xảy ra | Không chứng minh không có đường lỗi chưa từng chạy |
| **“Chạy trên production nhiều năm”** | Bối cảnh vận hành | Không chứng minh cảnh báo sai hoặc rủi ro thấp mãi mãi |

Đối với **false positive**, bằng chứng nên làm rõ **vì sao đường lỗi không thể xảy ra**, không chỉ “chưa có sự cố”.

Đối với **true positive được chấp thuận**, bằng chứng phải thừa nhận **vi phạm có thật**, giải thích **mức tiếp xúc và biện pháp bù**. Không nên tạo một “proof an toàn” giả cho việc chấp nhận rủi ro.

## 6. Mẫu nullness Java: ngoại lệ false positive có chứng cứ

Xét:

```java
import java.util.Objects;

final class DisplayNames {
    static int lengthOrFail(String name) {
        Objects.requireNonNull(name, "name");
        return name.length();
    }
}
```

Giả sử analyzer báo `possible-null-dereference` tại `name.length()`. Để kết luận finding cụ thể là false positive, có thể lập luận:

1. Nếu `name == null`, `Objects.requireNonNull` ném `NullPointerException` ngay tại lời gọi kiểm tra.
2. Nếu điều khiển tới `name.length()`, lời gọi guard đã hoàn tất bình thường, nên `name != null`.
3. Không có phép gán lại `name` hoặc thao tác nào làm đổi giá trị biến local trước dereference.
4. Vì vậy **không có NPE do receiver null tại `length()`** trên các đường chạy của đoạn code này.

Ví dụ hồ sơ:

```yaml
finding_id: "EXAMPLE-NPE-014"
rule_id: "possible-null-dereference"
location: "DisplayNames.lengthOrFail: name.length()"
technical_verdict: "FALSE_POSITIVE"
disposition: "MODEL_CORRECTION_PLANNED"
reason: "Analyzer không truyền hậu điều kiện non-null của Objects.requireNonNull"
evidence:
  - "Nếu name null, guard ném trước khi tới length()"
  - "Không có phép gán lại name giữa guard và length()"
owner: "team-maintaining-the-module"
scope: "Đúng finding tại lệnh length()"
review_triggers:
  - "Thay đổi guard hoặc biểu thức dereference"
  - "Nâng analyzer hoặc thư viện model"
```

Đây là **metadata minh họa**, không phải cú pháp cấu hình của một engine cụ thể. Hồ sơ thực còn phải điền version, commit, link và người phụ trách cụ thể.

### Kết luận nào không được rút ra?

Không được ghi “`lengthOrFail` không bao giờ ném NPE”: khi caller truyền `null`, NPE vẫn xảy ra **tại guard**. Điều đã chứng minh chỉ là **không có NPE tại dòng được cảnh báo do receiver null**. Phạm vi kết luận là một phần của bằng chứng.

### Khi nào phải mở lại ngoại lệ?

Nếu code đổi thành:

```java
static int lengthOrFail(String name, String replacement) {
    Objects.requireNonNull(name);
    name = replacement;
    return name.length();
}
```

thì `replacement` có thể `null`. Lập luận cũ **không còn đúng**: biến `name` đã bị gán lại sau guard. Đây là một **review trigger theo sự kiện thay đổi mã**, dù ngày hết hạn ghi trong waiver còn xa.

## 7. Mẫu vi phạm thật: cảnh báo SQL cần hồ sơ chấp thuận rủi ro

Xét ví dụ dùng JDBC:

```java
static void findUser(String name, Connection connection)
        throws SQLException {

    String sql = "SELECT id FROM users WHERE name = '" + name + "'";

    try (Statement statement = connection.createStatement();
         ResultSet results = statement.executeQuery(sql)) {
        // Xử lý kết quả...
    }
}
```

Nếu `name` nhận dữ liệu do người dùng điều khiển, việc nối trực tiếp vào SQL là **mẫu nguy cơ SQL injection**. Tùy đường gọi và khả năng điều khiển input thực tế, analyzer có thể chỉ báo **đường source–sink tiềm năng** hoặc có bằng chứng mạnh về vi phạm.

Cách sửa nguyên nhân cho **tham số giá trị**:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, name);
    try (ResultSet results = statement.executeQuery()) {
        // Xử lý kết quả...
    }
}
```

`Connection`, `Statement`, `PreparedStatement`, `ResultSet` và `SQLException` thuộc JDBC; ví dụ giả định đã có import thích hợp. `PreparedStatement` với placeholder giải quyết ngữ cảnh **giá trị dữ liệu**, không phải cơ chế tham số hóa trực tiếp mọi tên bảng hoặc cột.

Nếu nhóm **chưa thể sửa ngay** trong một bản deploy và có quy trình phê duyệt, hồ sơ phải ghi **true positive / accepted risk**, không ghi false positive:

```yaml
finding_id: "EXAMPLE-SEC-SQL-007"
technical_verdict: "TRUE_POSITIVE"
disposition: "RISK_ACCEPTED_TEMPORARILY"
property: "User-controlled data may enter SQL syntax"
reason: "Migration requires coordinated API/database change"
scope:
  deployment: "specific-release-and-profile"
  entrypoint: "verified-handler"
  sink: "specified executeQuery call"
evidence:
  - "Reviewed source-to-sink trace and controllable input"
  - "Documented actual request and database configuration"
controls:
  - "Verified compensating controls, explicitly described"
  - "Monitoring/response plan assigned to operations"
owner: "service-owner"
approver: "authorized-security-or-risk-owner"
remediation: "Replace concatenation with parameterized query"
review_triggers:
  - "New route, caller, role, tenant or internet exposure"
  - "Any change to controls or database permissions"
  - "Deadline reached"
```

Những trường trên là **mẫu phải thay bằng sự thật đã xác minh**. Không nên mặc định một endpoint đã được authentication thì an toàn trước SQL injection; người dùng có quyền vẫn có thể cung cấp dữ liệu nguy hiểm.

### Quy tắc quyết định

Một rủi ro cao không nên được một người tự chấp nhận chỉ để qua CI. Cần **đúng thẩm quyền** theo chính sách của tổ chức. Nếu chưa có chấp thuận, finding phải ở trạng thái **đang xử lý/rà soát**, không được tự đổi thành accepted.

## 8. Mẫu resource: bằng chứng về quyền sở hữu quan trọng hơn lệnh `close()`

Một API Java có thể **chuyển quyền sở hữu tài nguyên cho caller**:

```java
static InputStream openForCaller(Path file) throws IOException {
    return Files.newInputStream(file);
}
```

Nếu hợp đồng quy định caller nhận và phải đóng stream, thì không đóng ngay trong callee là hợp lý. Một analyzer chỉ đếm “resource opened but not closed before return” có thể báo **false positive do thiếu ownership model**.

Một hồ sơ đúng có thể ghi:
- **Claim:** phương thức tạo stream nhưng không đóng.
- **Contract:** stream trả về chuyển ownership sang caller.
- **Evidence:** chữ ký trả `InputStream`, API docs/hợp đồng sở hữu, test caller dùng try-with-resources.
- **Scope:** chính method `openForCaller` và model chuyển ownership.
- **Review trigger:** thay return type, wrapper, callback, thư viện, phương thức gọi hoặc hợp đồng ownership.

Ngược lại:

```java
static String readOneLine(Path file) throws IOException {
    BufferedReader reader = Files.newBufferedReader(file);
    return reader.readLine();
}
```

Nếu callee giữ ownership, không trả stream cho caller và không đóng, finding **có cơ sở**. Nên sửa bằng `try-with-resources`:

```java
static String readOneLine(Path file) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(file)) {
        return reader.readLine();
    }
}
```

Một dự án có thể chấp nhận rủi ro tạm thời, nhưng không được gọi rule false positive chỉ vì “tiến trình sắp thoát”. Hệ điều hành thu hồi handle khi process kết thúc không tự chứng minh đã tuân thủ hợp đồng quản lý resource trong chương trình.

## 9. Quy ước và mã sinh: ngoại lệ hợp lệ nhưng phải có phạm vi

Giả sử nhóm có chính sách đặt tên instance field theo `lowerCamelCase`. Một lớp Java do generator tạo ra chứa:

```java
final class PartnerPayload {
    String external_customer_id;
}
```

Nếu field thực sự vi phạm chuẩn naming, rule báo **đúng theo chính sách hiện hành**. Tuy nhiên, nhóm có thể cho phép tên giữ nguyên vì schema đối tác sử dụng chính field này mà việc đổi tên chưa thể bảo đảm tương thích.

Ngoại lệ được ghi phải chỉ rõ:

- **Reason:** phụ thuộc schema/serializer thực sự nào cần giữ tên.
- **Evidence:** mapping contract, sample payload, test serialization/deserialization, version generator.
- **Owner:** nhóm duy trì schema hoặc code generator.
- **Scope:** một field, một generated class hoặc thư mục generated được nhận diện chính xác.
- **Review trigger:** đổi schema, generator, serializer, cơ chế mapping hoặc phiên bản client.
- **Disposition:** approved convention exception, **không** false positive nếu quy tắc hiện tại thực sự áp dụng.

### Tránh tắt rule trên toàn repository

Nếu tắt quy tắc self-assignment/naming vì một file được sinh, những lỗi thật trong source tự viết có thể bị che. Ví dụ:

```java
final class Customer {
    private String id;

    Customer(String id) {
        id = id; // Tham số tự gán; field this.id vẫn null
    }
}
```

Việc giữ lại rule trong source tự viết có giá trị vì `this.id = id` mới là hành vi thường được mong muốn. Nếu không thể sửa generator ngay, suppression chỉ nên giới hạn **generated code được xác nhận**, chứ không che toàn bộ category.

**Ngoại lệ quy ước không đòi cùng cấp phê duyệt với một SQL injection đã xác nhận**, nhưng vẫn cần lý do, người sở hữu và điều kiện xét lại.

## 10. Ghi “phạm vi” sao cho không che rộng ngoài ý định

Một ngoại lệ có thể được định danh theo nhiều cấp:

| Cấp phạm vi | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Một finding** | Rule + fingerprint + vị trí trong method | Thường ưu tiên nhất |
| **Một câu lệnh hoặc method** | Chỉ kiểm tra tại `length()` trong `DisplayNames.lengthOrFail` | Hợp lý khi fingerprint không ổn định |
| **Một class** | Một class generated có lý do chung | Cần kiểm tra tất cả finding thực sự cùng lý do |
| **Một source set/thư mục** | `generated-sources/schema` | Chỉ khi phạm vi do generator quản lý rõ ràng |
| **Một module** | Bỏ rule trên cả module | Nguy cơ che lỗi mới; cần đánh giá đặc biệt |
| **Toàn repository** | Tắt nullness/taint trên mọi mã | Rất khó biện minh nếu chỉ có một vài FP |

Để tránh suppression lan rộng, nên ghi thêm:
- **Rule ID** và version cấu hình.
- **Stable finding ID/fingerprint**, nếu công cụ hỗ trợ.
- **Symbol signature** đầy đủ thay vì chỉ tên đơn giản.
- **Đường dẫn module và artifact**, không chỉ dòng số dễ thay đổi khi format.
- **Các ngữ cảnh phải loại trừ:** chẳng hạn “không áp dụng với method khác cùng tên”.
- **Giới hạn môi trường** nếu dựa trên deploy/profile/caller đặc biệt.

**Một ngoại lệ rộng không tự sai**, nhưng nó phải được **chứng minh và phê duyệt tương xứng với phạm vi**. Ví dụ một generated folder do tool sở hữu hoàn toàn có thể dùng policy chuyên biệt; điều đó khác với việc tắt rule ở cả mã nghiệp vụ để giảm số lượng cảnh báo.

## 11. Ghi người chịu trách nhiệm: owner khác approver và reviewer

Một hồ sơ ngoại lệ ít nhất cần người hoặc nhóm **duy trì trách nhiệm**. Nhưng nên tách rõ ba vai trò:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Requester / author** | Đề xuất ngoại lệ, trình bày lý do và bằng chứng ban đầu |
| **Technical reviewer** | Xác minh code path, Java semantics, model và phạm vi suppression |
| **Owner** | Theo dõi ngoại lệ đang hiệu lực, cập nhật khi code/config thay đổi và bảo đảm được rà soát đúng hạn |
| **Approver / risk owner** | Quyết định cho phép ngoại lệ, đặc biệt với vi phạm thật có rủi ro |
| **Remediation assignee** | Thực hiện sửa code/model hoặc migration nếu có kế hoạch |

Một người có thể giữ nhiều vai trò trong dự án nhỏ, nhưng với finding ảnh hưởng cao nên có **phê duyệt độc lập** khi chính sách yêu cầu. Không ghi “security approved” nếu chưa có quyết định tương ứng.

### Owner nên gắn với thành phần, không chỉ một cá nhân

Một email hoặc tài khoản cá nhân có thể không còn trong tổ chức. Hồ sơ bền vững nên có:
- **Nhóm chịu trách nhiệm về module**.
- Một người/đầu mối cụ thể tại thời điểm hiện tại, nếu quy trình cần.
- **Quy tắc chuyển giao** khi nhóm tái tổ chức, thay owner hoặc chuyển repository.
- Liên kết tới hệ thống ticket/risk register mà người kế nhiệm có thể tiếp cận.

Không nên cấp quyền “tự động phê duyệt mọi suppression” cho người chỉ có quyền chỉnh source code nếu quy trình rủi ro yêu cầu cấp duyệt khác.

## 12. Điều kiện xem xét lại: không chỉ ghi ngày hết hạn

Một **review trigger** là sự kiện khiến **tiền đề của quyết định** có thể không còn đúng. Nếu ngoại lệ được duyệt vì “method chỉ được gọi sau guard” thì **thêm caller** là trigger. Nếu ngoại lệ dựa trên một API summary thì **nâng version thư viện/analyzer** là trigger.

Các nhóm trigger quan trọng:

| Nhóm | Sự kiện cần xem xét lại | Vì sao liên quan |
| --- | --- | --- |
| **Code** | Thay guard, field, API contract, exception, luồng gọi | Chứng minh path/semantics cũ có thể mất hiệu lực |
| **Call graph** | Thêm entrypoint, public API, callback, reflection, plugin | Đường từng bị cho là unreachable có thể trở nên reachable |
| **Framework** | Đổi Spring profile, validation, transaction, proxy, DI | Input và hợp đồng được cưỡng chế có thể khác |
| **Dependency/JDK** | Nâng Java, library hoặc analyzer | Semantics, summary, rule ID hoặc độ chính xác có thể thay đổi |
| **Bảo mật** | Endpoint công khai, quyền rộng hơn, dữ liệu nhạy cảm hơn | Mức tác động và khả năng khai thác có thể tăng |
| **Biện pháp bù** | Bỏ gateway guard, đổi ACL, dừng monitoring | Rủi ro đã chấp nhận có thể không còn được giảm |
| **Ownership** | Thay nhóm sở hữu hoặc người duyệt | Cần xác nhận trách nhiệm được chuyển |
| **Policy** | Đổi chuẩn naming, quality gate, ngưỡng metric | Ngoại lệ có thể trở nên không cần thiết hoặc không đủ |
| **Lịch** | Đạt ngày rà soát/hết hạn đã phê duyệt | Không để chấp thuận tiếp diễn mà không quyết định mới |

### Dùng cả mốc thời gian và điều kiện dựa trên sự kiện

Một bản ghi mạnh có thể viết:

```text
Review no later than: release milestone R
Review immediately if:
  - A new caller can bypass the validated entrypoint.
  - API nullability or resource ownership changes.
  - Analyzer/library model is upgraded.
  - A compensating control is removed.
  - The responsible team changes.
```

Mốc thời gian bảo đảm ngoại lệ không bị quên nếu mã **không đổi**. Trigger theo sự kiện buộc xem lại sớm khi **môi trường thay đổi**. Nên áp nguyên tắc **đến hạn hoặc sự kiện kích hoạt nào xảy ra trước thì rà soát theo điều kiện ấy**.

Không ghi “đến khi sửa được” làm thời hạn duy nhất: đó không phải điều kiện có thể kiểm tra khách quan.

## 13. Hồ sơ nên có vòng đời và trạng thái rõ ràng

Một vòng đời minh họa:

```mermaid
flowchart TD
    A["Finding xuất hiện"] --> B["Triage: verdict và phạm vi"]
    B --> C{"Cần ngoại lệ?"}
    C -->|Không| D["Fix code / model và xác minh"]
    C -->|Có| E["Đề xuất: reason, evidence, owner, scope"]
    E --> F{"Review/approval đạt yêu cầu?"}
    F -->|Chưa| G["Investigate / revise / reject"]
    G --> E
    F -->|Có| H["Active waiver hoặc risk acceptance"]
    H --> I{"Đến hạn hoặc trigger?"}
    I -->|Chưa| J["Giám sát trong phạm vi cho phép"]
    J --> I
    I -->|Có| K["Revalidate assumptions và risk"]
    K --> L{"Lý do còn đúng?"}
    L -->|Có, được duyệt lại| H
    L -->|Không| M["Revoke/expire waiver; fix hoặc triage lại"]
    D --> N["Resolved và giữ bằng chứng hồi quy"]
    M --> N
```

Một trạng thái `ACTIVE` phải có **quyết định phê duyệt** và phạm vi hiệu lực. `PENDING` không đồng nghĩa đã được cho phép vượt gate. `EXPIRED` không nên tự chuyển thành `ACTIVE` nếu không có lần review mới.

Các trạng thái có thể dùng trong hệ thống nội bộ:

```text
PROPOSED       -> Chưa được chấp thuận
UNDER_REVIEW   -> Cần bổ sung hoặc xác minh chứng cứ
ACTIVE         -> Được duyệt, còn trong phạm vi và hạn
REVIEW_DUE     -> Đến mốc cần đánh giá lại
EXPIRED        -> Không còn hiệu lực chấp thuận
REVOKED        -> Đã rút do lý do không còn đúng
RESOLVED       -> Đã sửa nguyên nhân hoặc model, xác minh thành công
```

Đây là **mẫu khái niệm**, không phải một taxonomy bắt buộc của công cụ.

## 14. Mẫu hồ sơ đầy đủ có thể đưa vào ticket hoặc risk register

Một mẫu đủ sâu để người khác kiểm tra lại:

```yaml
# MẪU MINH HỌA — không phải cú pháp của SAST engine cụ thể
finding:
  rule_id: "EXAMPLE_RULE_ID"
  fingerprint: "EXAMPLE_STABLE_FINGERPRINT"
  code_location: "src/main/java/.../Example.java"
  symbol: "example.package.Example.method(java.lang.String)"
  analyzed_commit: "REPLACE_WITH_COMMIT"
  analyzer_version: "REPLACE_WITH_VERSION"
  policy_version: "REPLACE_WITH_VERSION"

assessment:
  claim: "Mô tả chính xác điều rule cảnh báo"
  technical_verdict: "FALSE_POSITIVE | TRUE_POSITIVE | UNKNOWN"
  scope: "Module, artifact, environment, entrypoints"
  reason: "Vì sao đề nghị ngoại lệ thay vì quy trình mặc định"
  evidence:
    - "Link trace hoặc lập luận CFG được review"
    - "Link test hoặc contract được xác minh"
  assumptions:
    - "Không có caller khác trong scope đã chứng minh"
    - "Framework/Java version được ghi lại"
  limitations:
    - "Những đường hoặc subsystem chưa mô hình hóa"

decision:
  disposition: "MODEL_CORRECTION | TEMP_ACCEPT | LOCAL_SUPPRESSION"
  impact: "Tác động nếu có vi phạm thật"
  compensating_controls: []
  remediation: "Kế hoạch sửa code/model, nếu có"
  owner_team: "TEAM_PLACEHOLDER"
  technical_reviewer: "REVIEWER_PLACEHOLDER"
  approver: "AUTHORIZED_APPROVER_PLACEHOLDER"
  approved_at: "PROJECT_DATE_PLACEHOLDER"
  review_by: "PROJECT_DATE_PLACEHOLDER"
  review_triggers:
    - "Thay API/hợp đồng/guard liên quan"
    - "Thay root, caller, deployment hoặc exposure"
    - "Nâng library/framework/analyzer"
  status: "PROPOSED | ACTIVE | REVIEW_DUE | EXPIRED"

verification:
  regression_test: "Link đến testcase"
  analyzer_positive_control: "Rule vẫn thấy lỗi thật"
  analyzer_negative_control: "Rule không báo ca đã chứng minh an toàn"
  waiver_scope_checked: "Kết quả kiểm tra phạm vi ngoại lệ"
```

**Không điền placeholder như dữ liệu thực.** Nếu chưa có bằng chứng cho một tiền đề, ghi `UNKNOWN` và yêu cầu xác minh. Việc tạo hồ sơ rất chi tiết mà có nội dung tưởng tượng còn nguy hiểm hơn hồ sơ ngắn nhưng trung thực.

### Bản tối thiểu cho một trường hợp nhẹ

Đối với ngoại lệ style tác động thấp, có thể đủ:

```text
Rule: Java naming convention, field external_customer_id
Verdict: Valid violation of current convention
Reason: Must match legacy partner schema
Evidence: Serialization round-trip test and schema contract
Owner: schema-maintaining team
Scope: This generated field only
Approval: Code owner / style policy reviewer
Review: On schema, generator, serializer or client change
```

Chính sách cần **tỷ lệ thuận mức rủi ro**, không đòi hồ sơ security dài tương đương cho một dòng format; nhưng các trường cốt lõi vẫn nên xuất hiện.

## 15. Phân biệt suppression, baseline, risk acceptance và model correction

Các thao tác này có thể cùng làm bảng kết quả ít dòng hơn, nhưng bản chất khác hẳn.

| Cơ chế | Điều thay đổi | Điều không thay đổi |
| --- | --- | --- |
| **Code fix** | Hành vi/điều kiện gây lỗi trong chương trình | Không tự chứng minh mọi lỗi khác đều hết |
| **Model correction** | Cách analyzer suy luận về Java/API/framework | Không tự sửa bug runtime |
| **Suppression** | Hiển thị hoặc xử lý một finding/rule | Code và rủi ro thực |
| **Baseline** | Tách cảnh báo đã tồn tại khỏi cảnh báo mới | Tính đúng/sai và mức rủi ro của backlog cũ |
| **Risk acceptance** | Quyết định tổ chức chịu một rủi ro có điều kiện | Vi phạm thật chưa được sửa |
| **Policy exception** | Cho phép một ngoại lệ quy ước/thiết kế | Quy tắc chung vẫn có hiệu lực ngoài phạm vi đó |

**Không dùng baseline thay risk acceptance**: một finding bảo mật cũ vẫn cần owner và đánh giá tác động. Một baseline chỉ nói “đã xuất hiện trước thời điểm áp dụng quality gate”.

**Không dùng suppression thay bằng chứng FP**: công cụ không hiển thị nữa không có nghĩa rule đã nhầm.

**Không dùng model correction như cách tắt rule:** model phải được kiểm tra bằng ca dương và âm. Một summary quá mạnh có thể che lỗi thật.

## 16. Tích hợp trong IDE: ngoại lệ phải dễ giải thích tại dòng mã

Ở IDE, nhà phát triển cần thấy cảnh báo tại chỗ và thông tin đủ để quyết định hành động. Quy trình tốt:

1. Đọc rule, vị trí, dữ liệu nguồn và điều kiện nhánh.
2. Kiểm tra bằng chứng ngay trong mã: guard, contract, alias, đường gọi.
3. Nếu lỗi thật, sửa code; không thêm suppression để “dọn màn hình”.
4. Nếu FP có bằng chứng, mở issue về model/rule; chỉ suppress hẹp nếu cần.
5. Nếu ngoại lệ style hợp lệ, ghi comment ngắn có tham chiếu ticket/phê duyệt.
6. Không copy một annotation suppression rộng tới cả class chỉ vì IDE báo nhiều dòng.

### Java `@SuppressWarnings` không có một ý nghĩa toàn công cụ

Ví dụ một cảnh báo unchecked của compiler:

```java
@SuppressWarnings("unchecked")
static <T> T cast(Object value) {
    return (T) value;
}
```

Đây là annotation **giảm cảnh báo phù hợp**; nó không xác nhận cast là an toàn tại runtime. Hơn nữa, key `"unchecked"` không mặc nhiên là key suppression cho mọi công cụ Java khác. PMD, Error Prone, SpotBugs và SAST chuyên sâu có **cách suppression, rule ID và cấu hình khác nhau**.

Nếu có thể, lưu bằng chứng ở **ticket/risk register** rồi tham chiếu ngắn trong code, thay vì đặt một đoạn giải thích dài nhưng không có owner/ngày rà soát ở một comment dễ bị bỏ qua.

## 17. Trong build/CI: làm rõ ai được quyền tạo ngoại lệ

Một pipeline đáng tin không chỉ chạy analyzer, mà còn kiểm tra chất lượng **chính các ngoại lệ**.

Những kiểm soát nên cân nhắc:

| Kiểm soát | Mục đích |
| --- | --- |
| **Bắt buộc lý do** | Tránh suppression rỗng hoặc chỉ ghi “ignore” |
| **Liên kết finding ID và code location** | Không che nhầm issue khác |
| **Owner và approver** | Trách nhiệm/rủi ro có người quyết định |
| **Thời hạn hoặc review trigger** | Ngoại lệ không kéo dài vô hạn |
| **Không cho wildcard bừa bãi** | Giữ khả năng phát hiện bug mới |
| **Ghi log thay đổi waiver** | Audit ai sửa, lúc nào, vì sao |
| **Rule still enabled** | Cảnh báo mới ngoài ngoại lệ vẫn xuất hiện |
| **Positive/negative regression cases** | Sửa model không che lỗi thật |
| **Phân biệt accepted risk khỏi FP** | Dashboard không làm sai precision hoặc tồn đọng |
| **Kiểm tra scope và artifact** | Tránh quét nhầm build thiếu module/entrypoint |

Không phải engine nào cũng có API tự động kiểm tra metadata như trên. Có thể thực hiện bằng **quy trình review hoặc công cụ quản lý kết quả** kết hợp với SAST, miễn cơ chế kiểm soát thật sự tồn tại.

### Policy gate minh họa

```text
If a NEW high-risk finding appears:
    require investigation and disposition under security policy

If an existing active waiver matches:
    verify exact rule, fingerprint, scope and approval
    verify review date and event triggers
    retain the finding in risk reporting

If waiver has expired or scope no longer matches:
    mark review required; do not silently carry approval forward

If model was changed:
    run both safe and vulnerable regression examples
    ensure source sets, entrypoints and rule configuration still apply
```

Đây là **logic quản trị ở mức khái niệm**, không phải chính sách chuẩn của một sản phẩm. Với rủi ro cao, những điều kiện gate phải do người có thẩm quyền của tổ chức xác định, không được vô tình miễn kiểm soát chỉ vì format của waiver hợp lệ.

## 18. Không để thay đổi cấu hình làm ngoại lệ hết nghĩa mà không ai biết

Một rule ID hoặc đường dẫn có thể thay đổi sau khi nâng cấp công cụ:

- Rule được đổi tên, gộp hoặc tách.
- Vị trí dòng di chuyển do format hoặc refactor.
- Fingerprint đổi khi analyzer nâng thuật toán.
- Một method đổi chữ ký, class được move, hoặc generated source chuyển thư mục.
- Classpath, Java target, dependency hoặc source set khác.
- Framework tạo thêm entrypoint mà CI chưa mô hình hóa.
- Mô hình dữ liệu/taint thay đổi, khiến false positive cũ không còn hoặc lộ bug khác.

Do đó, suppression không nên phụ thuộc **duy nhất vào số dòng**. Kết hợp rule, symbol, path/fingerprint, context và **kiểm tra lại khi mapping thất bại**.

### Hai loại tình huống nguy hiểm

**Ngoại lệ không còn match**: finding cũ lại xuất hiện. Đây là bất tiện rõ ràng nhưng ít nhất có tín hiệu.

**Ngoại lệ match rộng nhầm finding mới**: một lỗi khác bị che mà không ai nhìn thấy. Đây có thể nguy hiểm hơn vì pipeline vẫn xanh. Kiểm tra phạm vi và “số finding được suppression che” giúp phát hiện trường hợp này.

Không nên tự động nới từ một path sang `**/*` chỉ vì fingerprint cũ không khớp nữa.

## 19. Lưu dấu vết thay đổi và kiểm toán

Một hồ sơ cần biết **quyết định đã thay đổi như thế nào**:

```text
Created:
  Who requested, rule/location, initial verdict, evidence

Reviewed:
  Who verified semantics, what paths/contracts were inspected

Approved:
  Who authorized scope, controls, dates and disposition

Changed:
  Why owner, scope, risk or review trigger was updated

Revalidated:
  Which test/build/config was used and what still holds

Expired/revoked/resolved:
  Why the exception ended and which finding remains
```

Không cần ghi các dữ liệu cá nhân không liên quan; mục đích là **trách nhiệm theo vai trò công việc và khả năng tái hiện quyết định**. Dùng hệ thống quản lý ticket hoặc repo review có version history thường giúp truy vết hơn một file waiver không có review.

### Chỉ số nên đo

- Số finding đang **chờ triage**.
- Số **TP được sửa** bằng thay đổi code có kiểm thử.
- Số **TP được chấp thuận** còn hiệu lực.
- Số **FP đã xác minh** và số được xử lý bằng model correction.
- Số ngoại lệ **hết hạn hoặc quá hạn review**.
- Số suppression **có/thiếu owner và bằng chứng**.
- Số cảnh báo mới vẫn được phát hiện bên ngoài phạm vi ngoại lệ.
- Những khu vực có waiver lặp lại, chỉ ra vấn đề hệ thống trong rule/model.

**Không coi “warning count = 0” là tiêu chí duy nhất**. Một hệ thống có thể đạt số này bằng cách tắt toàn bộ rule, nhưng không có nghĩa chất lượng code tăng.

## 20. Hai hồ sơ cần so sánh: false positive và accepted true positive

### Hồ sơ A — Cảnh báo NPE sai sau guard

```text
Claim:
  Possible NPE at text.length()

Technical verdict:
  FALSE_POSITIVE

Reason:
  Objects.requireNonNull(text) either throws first or returns with non-null text.

Evidence:
  Verified CFG and local value; no reassignment between guard and sink.

Disposition:
  Request model correction; if unavailable, narrowly suppress this finding.

Owner:
  Java code-quality tooling maintainer

Review:
  Analyzer upgrade, guard change, or new behavior between guard and call.
```

Lý do ngoại lệ: **bộ phân tích thiếu thông tin**. Tình trạng rủi ro: **không có đường NPE tại điểm cảnh báo** trong phạm vi chứng minh.

### Hồ sơ B — NPE thật trong API được giữ tạm thời

```java
static int width(String label) {
    return label.length();
}
```

Giả sử hợp đồng công bố cho phép `label == null` và yêu cầu trả 0. `width(null)` ném NPE, nên đây là vi phạm thật.

```text
Claim:
  Possible NPE in width(String)

Technical verdict:
  TRUE_POSITIVE

Reason for temporary acceptance:
  Public API migration cannot be completed in the selected release.

Evidence:
  Reproducer width(null) -> NPE, contract says return 0.

Compensating control:
  Known callers guard null; verification limited to specified deployment.

Disposition:
  ACCEPT_TEMPORARILY with authorized approval and remediation ticket.

Owner:
  Library service owner

Review:
  New caller, public exposure, contract change, or approved expiry date.
```

Lý do ngoại lệ: **quyết định trì hoãn sửa một vi phạm thật**. Tình trạng rủi ro: **vẫn có**; caller guard chỉ là biện pháp bù theo phạm vi đã kiểm tra. Hai hồ sơ trên không được gắn cùng verdict `FALSE_POSITIVE`.

## 21. Khi nào phải thu hồi ngoại lệ ngay?

Không nên chờ mốc review định kỳ nếu có bằng chứng:

1. **Tiền đề sai:** tìm thấy một caller bỏ qua guard từng được khẳng định là bắt buộc.
2. **Phạm vi thay đổi:** một API nội bộ thành public hoặc endpoint mới exposed.
3. **Biện pháp bù ngừng hoạt động:** ACL, gateway validation, logging hoặc monitoring bị tắt.
4. **Mức tác động tăng:** dữ liệu nhạy cảm hơn, số người dùng lớn hơn hoặc khả năng khai thác mới.
5. **Policy thay đổi:** tổ chức không còn cho phép một loại rủi ro hoặc suppression cũ.
6. **Bằng chứng mới:** test/trace cho thấy violation thật tại nơi từng coi là false positive.
7. **Thời hạn đã qua:** không có quyết định gia hạn hợp lệ.
8. **Owner không còn:** không có ai duy trì và review ngoại lệ.
9. **Cách sửa khả thi đã xuất hiện:** migration hoàn tất hoặc library/model mới đã giải quyết vấn đề.
10. **Code fix đã triển khai:** ngoại lệ trở nên thừa; nên gỡ để khôi phục khả năng bắt lỗi tương lai.

Sau khi thu hồi, phải **bật lại kiểm tra** hoặc chạy triage lại theo policy hiện hành. “Xóa ticket” mà vẫn để suppression trong code không phải một lần thu hồi hoàn chỉnh.

## 22. Những sai lầm phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
| --- | --- | --- |
| “CI xanh là đủ.” | Có thể do tắt rule hoặc bỏ module khỏi scan | Kiểm tra coverage, rule và danh sách accepted findings |
| “Không tái hiện được nên FP.” | Test chỉ bao phủ một số input và môi trường | Giữ unknown; cần proof/trace theo claim |
| “Ngoại lệ đã được duyệt mãi mãi.” | Code, caller và môi trường thay đổi | Có thời hạn và review trigger |
| “Ghi owner là ‘team’.” | Không ai nhận trách nhiệm khi thay nhóm | Ghi nhóm cụ thể, đầu mối và cơ chế bàn giao |
| “Có comment giải thích là đủ.” | Comment có thể thiếu approval, scope và hạn | Gắn ticket/waiver có metadata tối thiểu |
| “Gắn TP accepted thành FP.” | Làm sai precision, che rủi ro tồn tại | Tách verdict khỏi disposition |
| “Tắt cả rule vì một FP.” | Có thể che bug thật tương tự ở nơi khác | Sửa model hoặc suppress hẹp |
| “Annotation non-null tự bảo đảm runtime.” | Tùy analyzer/framework, implementation có thể sai | Kiểm tra contract và đường thực thi |
| “Test pass chứng minh toàn hệ thống an toàn.” | Test không vét cạn mọi đường/interleaving | Ghi phạm vi và giới hạn bằng chứng |
| “Baseline là chấp thuận rủi ro.” | Nợ cũ không tự được phê duyệt | Baseline riêng, risk register riêng |
| “Nâng tool làm warning giảm thì tốt.” | Có thể mất root/model hoặc rule bị tắt | Test ca dương/âm và kiểm tra cấu hình |
| “Chỉ cần ngày hết hạn.” | Giả định có thể sai trước ngày ấy | Thêm trigger theo code, caller, exposure |
| “Scope theo toàn repository tiện hơn.” | Che lỗi không liên quan đến lý do ngoại lệ | Ưu tiên một rule, một finding/symbol |
| “Xóa waiver ticket là xong.” | Suppression vẫn còn trong source/config | Gỡ suppression và xác minh rule hoạt động |

## 23. Bài tập tự kiểm tra

### Bài 1 — Viết lý do có thể kiểm chứng

Analyzer báo possible NPE ở `s.length()` sau `Objects.requireNonNull(s)`. Hãy viết một lý do ngắn chứng minh false positive **tại dòng đó**, kèm một review trigger.

### Bài 2 — False positive hay accepted risk?

Một endpoint nối giá trị request trực tiếp vào SQL. Nhóm có test tái hiện đường dữ liệu nhưng chưa thể migration. Có nên ghi `FALSE_POSITIVE` để CI không fail không? Nếu không, ghi verdict/disposition nào?

### Bài 3 — Người chịu trách nhiệm

Một waiver chỉ ghi “approved by developers” và không có owner. Vì sao thiếu? Cần phân biệt những vai trò nào nếu đây là finding bảo mật nghiêm trọng?

### Bài 4 — Sự kiện làm hết hiệu lực chứng minh

Hồ sơ FP ghi: “Mọi caller đều guard `id != null` trước khi gọi helper.” Sau đó nhóm thêm một listener gọi helper trực tiếp. Ngoại lệ có tiếp tục hợp lệ không? Cần làm gì?

### Bài 5 — Kiểm tra về scope

Một naming exception dành cho một field của generated class, nhưng cấu hình suppression dùng wildcard toàn bộ `src/main/java`. Vì sao nguy hiểm? Cách giới hạn lại?

### Bài 6 — Baseline và accepted true positive

CI có 20 warning đã tồn tại khi bật analyzer; 2 trong số đó là resource leak thật. Chỉ đưa cả 20 vào baseline có nghĩa hai resource leak đã được tổ chức phê duyệt không?

### Bài 7 — Ownership

Method tạo `InputStream` rồi trả cho caller theo contract caller đóng. Tool báo resource leak tại callee. Bạn cần thu thập bằng chứng nào để đề xuất model correction hoặc waiver FP?

### Bài 8 — Đến hạn hay thay đổi?

Một waiver có review date sau ba tháng, nhưng tuần tới hệ thống đưa API nội bộ ra Internet. Có cần xem lại sớm hơn không? Vì sao?

### Bài 9 — Thử nghiệm model

Công cụ được cập nhật để hiểu `Objects.requireNonNull`. Hãy nêu một ca **không nên báo** và một ca **vẫn phải báo** để bảo đảm không tạo false negative.

### Bài 10 — Một finding có owner nhưng chưa có approver

Một rủi ro SQL injection đã được xác minh và owner muốn trì hoãn. Điều kiện nào phải được đáp ứng trước khi ghi trạng thái `ACTIVE ACCEPTED`?

### Bài 11 — Metric và convention

Một method có cyclomatic complexity 17 trong khi policy đặt ngưỡng 15. Phép đo đúng, nhưng nhóm cho phép giữ method do đặc thù parser. Đó là FP hay ngoại lệ policy? Cần ghi gì?

### Bài 12 — Ngoại lệ đã được giải quyết

Analyzer mới đã sửa chính xác một false positive trước đây bị suppress ở source. Nên để suppression tiếp tục “cho chắc” không? Cách kết thúc vòng đời đúng?

### Bài 13 — Bằng chứng yếu

Một waiver NPE ghi “test hiện tại đều pass, production không lỗi sáu tháng”. Kết luận “FP đã chứng minh” có cơ sở không? Hãy nêu hai loại chứng cứ còn thiếu.

### Bài 14 — Bài toán thư viện mở

Method `public` chỉ được gọi qua một guard trong ứng dụng A, nhưng artifact được xuất thành thư viện cho client khác. Một waiver dựa trên “caller duy nhất có guard” có áp cho thư viện không? Nêu trigger phù hợp.

### Bài 15 — Tạo bản ghi ngắn

Bạn là code owner của một module có finding về khối `catch` rỗng trong mã sinh. Đội ngũ xác nhận đó là ngoại lệ convention chấp nhận được. Hãy liệt kê ít nhất sáu trường phải ghi trước khi áp suppression.

### Bài 16 — Đo hiệu quả chính sách

Sau một lần cleanup, dashboard giảm từ 120 xuống 20 finding, nhưng 60 finding biến mất do tắt rule và 40 do suppression không có lý do. Có thể báo “giảm 100 lỗi” không? Bạn sẽ đề xuất kiểm tra gì?

### Gợi ý đáp án

1. “Guard `requireNonNull(s)` hoặc ném NPE trước, hoặc trả về bình thường với `s != null`; không có phép gán lại trước `length()`. Vì thế không có NPE do receiver null tại dòng bị báo.” Trigger: thay guard, gán lại receiver hoặc nâng model analyzer.
2. **Không.** Ghi `TRUE_POSITIVE` và `RISK_ACCEPTED_TEMPORARILY` chỉ khi có phê duyệt đúng thẩm quyền; cần owner, biện pháp bù, phạm vi, hạn review và kế hoạch dùng query tham số hóa.
3. “Developers” không xác định ai theo dõi, kiểm tra lại hoặc phê duyệt. Cần requester, technical reviewer, owner và approver/risk owner phù hợp mức độ bảo mật; phân nhiệm rõ.
4. Không thể giữ nguyên mà không xét lại. Listener mới phá giả định tập caller cũ; rà lại entrypoint, input, call graph, thêm guard/sửa helper hoặc thu hồi waiver.
5. Wildcard che mọi naming violation ở source tự viết. Giới hạn theo rule, field/class generated và path/fingerprint tương ứng; kiểm tra rule vẫn chạy ở phần còn lại.
6. Không. Baseline chỉ ghi nhận nợ cũ. Hai leak thật phải có triage, owner, ưu tiên sửa hoặc quyết định chấp thuận rủi ro riêng.
7. Xác minh contract sở hữu, đường return thực tế, caller đóng resource và API/library summary. Không đóng stream trong callee có thể hoàn toàn đúng; model nên biểu diễn transfer.
8. **Có.** Thay exposure làm thay đổi tác động và khả năng bị khai thác. Review trigger theo sự kiện xảy ra **trước hạn lịch**; cần đánh giá và phê duyệt mới.
9. Ca an toàn: `requireNonNull(x); x.length();` không báo tại `length()`. Ca nguy hiểm: `x.length(); requireNonNull(x);` với `x` có thể null vẫn phải báo.
10. Cần phê duyệt bởi người có thẩm quyền theo quy trình, hồ sơ impact/reachability, biện pháp bù được kiểm chứng, phạm vi, owner và hạn review. Owner tự đánh dấu active khi chưa duyệt là không đúng.
11. Đây là **accepted metric/design exception** nếu rule đang áp đúng ngưỡng. Ghi giá trị và công thức, lý do thiết kế, test, owner, phạm vi và trigger khi parser thay đổi.
12. Nên gỡ suppression khi không còn cần, chạy analyzer để xác nhận ca an toàn không báo và ca nguy hiểm vẫn bị phát hiện; đóng ngoại lệ với bằng chứng phiên bản tool.
13. Chưa. Cần lập luận CFG/invariant loại đường null tại sink, cùng thông tin scope, caller, contract, các side effect hoặc test biên có liên quan; test pass không vét cạn.
14. Không tự áp dụng. Client ngoài có thể gọi trực tiếp. Trigger là xuất public API/thêm client/caller hoặc thay phạm vi thế giới đóng sang mở; cần xác minh lại hoặc sửa hợp đồng/API.
15. Rule ID, location, technical verdict, reason, evidence về nguồn generated/catch semantics, owner, approver theo policy, phạm vi, review trigger và version generator.
16. Không. Báo cáo phải tách bug được sửa, FP được xác minh, accepted TP và finding bị che bởi rule/suppression. Kiểm tra rule còn bật, scope, positive/negative test, owner/approval và số cảnh báo thật còn tồn tại.

**Ghi nhớ:** Một ngoại lệ phân tích tĩnh có giá trị khi người đọc trả lời được bốn câu hỏi: **Vì sao bỏ qua? Bằng chứng nào cho phép? Ai chịu trách nhiệm? Khi nào phải xét lại?** Ghi rõ **technical verdict** khác **disposition**, giới hạn ngoại lệ ở đúng rule/finding, đặt **owner và approver**, lưu **bằng chứng có thể tái kiểm tra**, và kết hợp **mốc review với trigger khi code, dependency, entrypoint hoặc mức tiếp xúc thay đổi**. Trong IDE, build và CI Java, mục tiêu không phải chỉ giảm số cảnh báo mà là **không che lỗi thật, không lặp lại cảnh báo sai đã chứng minh, và không giữ ngoại lệ quá hạn hay mất người chịu trách nhiệm**.
