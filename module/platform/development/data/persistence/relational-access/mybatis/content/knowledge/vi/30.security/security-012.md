# Rà soát ảnh hưởng bảo mật của provider và plugin tùy biến

Provider và plugin cho phép mở rộng MyBatis ở những vị trí có ảnh hưởng lớn: dựng SQL, thay tham số, chặn thực thi, đọc kết quả và quan sát tài nguyên JDBC. Một lỗi trong thành phần dùng chung có thể ảnh hưởng nhiều mapper cùng lúc, kể cả những mapper nhìn riêng vẫn có SQL an toàn.

Rà soát bảo mật vì vậy cần đi qua toàn bộ đường dữ liệu: đầu vào đến từ đâu, được biến thành SQL như thế nào, điều kiện quyền được giữ ở đâu và cache có tái sử dụng đúng kết quả không. Việc class triển khai đúng một interface MyBatis chưa chứng minh hành vi của nó an toàn.

Bài này tập trung vào provider và plugin do ứng dụng hoặc thư viện mở rộng cung cấp. Mục tiêu là xác định hợp đồng, ranh giới tin cậy và các bằng chứng kiểm chứng cần thiết trước khi chúng tham gia đường truy cập dữ liệu.

## 1. Hiểu quyền lực của từng điểm mở rộng

| Thành phần | Có thể ảnh hưởng gì? |
|---|---|
| SQL provider | Cấu trúc SQL, nhánh điều kiện, tên bảng/cột và placeholder được tạo |
| `Executor` interceptor | Lời gọi query/update, kết quả, ngoại lệ và những hành vi liên quan cache/thực thi |
| `StatementHandler` interceptor | SQL/statement ở giai đoạn chuẩn bị hoặc thực thi tương ứng |
| `ParameterHandler` interceptor | Giá trị đưa vào JDBC statement |
| `ResultSetHandler` interceptor | Kết quả đọc và ánh xạ từ JDBC |
| Language driver hoặc helper được gọi từ provider | Cách phân tích script, tạo SQL và binding |

Provider và plugin là mã Java chạy trong tiến trình ứng dụng, không phải một sandbox tự giới hạn quyền. Chúng có thể gọi IO, mở tài nguyên hoặc truy cập dữ liệu khác nếu mã của chúng làm như vậy.

Do đó, cần kiểm soát cả nguồn thư viện và cách cấu hình/nạp chúng. Không cho request chọn tên class provider/plugin tùy ý hoặc nạp cấu hình thực thi chưa được tin cậy.

## 2. Bắt đầu bằng hợp đồng và phạm vi

Trước khi đọc từng dòng code, ghi rõ:

```text
Thành phần làm gì?
Áp dụng cho factory, statement và loại lệnh nào?
Nó chỉ quan sát hay thay đổi hành vi?
Đầu vào nào có thể bị người dùng hoặc bên ngoài tác động?
Khi thiếu ngữ cảnh hoặc gặp trường hợp không hỗ trợ, nó làm gì?
Dữ liệu và tài nguyên nào nó được phép giữ hoặc ghi ra ngoài?
```

Ví dụ, “plugin tenant” chưa đủ. Cần biết nó áp dụng cho SELECT, UPDATE và DELETE nào; có hỗ trợ CTE hay query phụ không; điều gì xảy ra khi không có tenant; nó thay SQL trước hay sau khi các khóa cache liên quan được tạo.

Với plugin quan sát, contract thường là giữ nguyên kết quả, ngoại lệ và tác động dữ liệu. Với plugin chính sách, contract còn gồm từ chối những lời gọi không đáp ứng quyền. Hai loại này không có cùng cách xử lý lỗi.

## 3. Lập bản đồ nguồn đầu vào

Không chỉ request HTTP mới là dữ liệu chưa tin cậy:

| Nguồn | Điều cần xem xét |
|---|---|
| Path/header/body/query string | Có thể do client chọn hoặc sửa |
| Message/job payload | Ai có quyền phát hoặc thay đổi dữ liệu? |
| Giá trị đã lưu trong database | Có thể bắt nguồn từ người dùng ở lần ghi trước |
| Cấu hình tenant | Ai quản lý, có thể chứa identifier hoặc biểu thức không? |
| Ngữ cảnh thread | Đã xác nhận và có vòng đời đúng chưa? |
| Metadata mapper | Là cấu hình do ứng dụng sở hữu, nhưng có thể bị sử dụng sai phạm vi |
| Thư viện/plugin ngoài | Mã và phụ thuộc của nó có được kiểm soát không? |

Một trường `sortExpression` lấy từ database không tự trở thành một mảnh SQL đáng tin cậy. Nếu trước đó người dùng đã lưu nội dung đó, ghép nó vào query sau vẫn có thể tạo lỗi injection hoặc mở rộng tính năng ngoài quyền.

Theo dõi dữ liệu tới nơi nó trở thành cấu trúc SQL hoặc một quyết định quyền, không dừng ở nhãn “internal” của một class trung gian.

## 4. Provider phải giữ giá trị ở dạng placeholder

Provider không được hưởng một cơ chế bảo vệ đặc biệt chỉ vì SQL được tạo trong Java.

Không an toàn khi nối dữ liệu:

```java
// Không dùng với dữ liệu chưa tin cậy.
return "SELECT id FROM account WHERE display_name = '"
    + displayName + "'";
```

Cách đúng cho giá trị là trả SQL có placeholder MyBatis:

```java
return "SELECT id FROM account WHERE display_name = #{displayName}";
```

Cùng nguyên tắc áp dụng với SQL builder. Gọi một API tên `WHERE(...)` không tự làm an toàn một chuỗi đã nối đầu vào bên trong.

Rà soát các vị trí:

- Nối chuỗi hoặc format SQL với dữ liệu.
- `${...}` và raw SQL fragment.
- Identifier như tên bảng, schema, cột hoặc hướng sort.
- Biểu thức được chuyển tiếp cho DSL hoặc helper mà không rõ contract.
- Script được tạo rồi tiếp tục đưa qua một language driver.

`#{...}` dùng cho giá trị; identifier cần được chọn từ những cấu trúc do hệ thống kiểm soát, không phải cố bind tên cột như một giá trị.

## 5. Ví dụ provider có bề mặt đầu vào hạn chế

Ví dụ Java 17 sau dùng các nhánh SQL tĩnh, giữ tenant/owner bắt buộc và bind những giá trị còn lại. Phần LIMIT minh họa cú pháp phù hợp với PostgreSQL.

```java
package example.account;

import java.util.Map;
import java.util.Set;

public final class AccountSqlProvider {
    public enum Sort {
        ID_ASC, NAME_ASC
    }

    public record Scope(long tenantId, long actorId) {
    }

    public record Search(String state, Sort sort, int limit) {
    }

    private static final Set<String> ALLOWED_STATES =
        Set.of("ACTIVE", "SUSPENDED");

    public String search(Map<String, Object> parameters) {
        Scope scope = (Scope) parameters.get("scope");
        Search search = (Search) parameters.get("search");

        if (scope == null || scope.tenantId() <= 0
                || scope.actorId() <= 0 || search == null
                || search.sort() == null
                || search.limit() < 1 || search.limit() > 100) {
            throw new IllegalArgumentException("Ngữ cảnh tìm kiếm không hợp lệ");
        }
        if (search.state() != null
                && !ALLOWED_STATES.contains(search.state())) {
            throw new IllegalArgumentException("Trạng thái không được hỗ trợ");
        }

        StringBuilder sql = new StringBuilder(
            "SELECT a.id, a.display_name, a.state "
            + "FROM account a "
            + "WHERE a.tenant_id = #{scope.tenantId} "
            + "AND a.owner_id = #{scope.actorId}"
        );

        if (search.state() != null) {
            sql.append(" AND a.state = #{search.state}");
        }

        switch (search.sort()) {
            case ID_ASC -> sql.append(" ORDER BY a.id ASC");
            case NAME_ASC -> sql.append(
                " ORDER BY a.display_name ASC, a.id ASC"
            );
        }

        sql.append(" LIMIT #{search.limit}");
        return sql.toString();
    }
}
```

Mapper dùng các tên tham số tương ứng:

```java
@SelectProvider(type = AccountSqlProvider.class, method = "search")
List<AccountSummary> search(
    @Param("scope") AccountSqlProvider.Scope scope,
    @Param("search") AccountSqlProvider.Search search
);
```

Các điểm cần hiểu đúng:

- `Scope` phải được tạo từ ngữ cảnh xác thực/phân quyền của ứng dụng, không nhận nguyên từ body của client.
- Kiểm tra ID dương không tự chứng minh actor được vào tenant.
- Ngưỡng 100 chỉ là ví dụ; cần chọn theo ngân sách thật.
- Sort được ánh xạ sang các chuỗi hằng, không lấy nguyên biểu thức request.
- Giá trị state, tenant, actor và limit vẫn được bind.
- Mapping của `AccountSummary` và hỗ trợ kiểu property của bộ MyBatis/toolchain phải được cấu hình đúng trong ứng dụng.

Provider này chỉ diễn đạt một chính sách đọc cụ thể. Nó không phải một lớp phân quyền tổng quát dùng cho mọi mapper.

## 6. Script và biểu thức phải thuộc cấu hình đáng tin cậy

Provider có thể phối hợp với language driver hoặc tạo SQL động. Khi đó cần xem dữ liệu có trở thành một script/biểu thức được diễn giải hay không.

Không cho phép client cung cấp nguyên template mapper, biểu thức điều kiện hoặc nội dung `<script>` rồi thực thi như cấu hình ứng dụng. Một ngôn ngữ biểu thức có khả năng truy cập object/method không phải định dạng dữ liệu thuần.

Những phần như tên property, nhánh điều kiện, biểu thức và class được gọi cần do ứng dụng sở hữu hoặc được giới hạn bằng một ngôn ngữ có contract rõ. Dữ liệu người dùng tiếp tục đi qua placeholder và validator phù hợp.

Nếu có nhu cầu filter tùy biến, định nghĩa field/operator được phép, độ sâu, số node và số giá trị. Không dùng “đã có parser” như lý do để nhận một ngôn ngữ thực thi không giới hạn.

## 7. Kiểm tra phạm vi chặn thực tế của plugin

Đọc cả `@Intercepts`, `@Signature`, `plugin(...)` và đường đăng ký:

| Câu hỏi | Rủi ro cần phát hiện |
|---|---|
| Plugin được thêm vào factory nào? | Mapper khác datasource có thể không được bảo vệ |
| Chặn phương thức/overload nào? | Một số đường gọi không đi qua điểm chặn |
| Có dùng `Plugin.wrap` hoặc wrapper tương đương đúng không? | Interceptor có thể không được gọi như dự kiến |
| Bộ lọc statement ID chính xác không? | Prefix quá rộng hoặc mapper mới bị bỏ sót |
| Có đăng ký lặp không? | Chính sách, audit hoặc query bị thực hiện nhiều lần |
| Cache hit có đi qua không? | Kiểm soát ở tầng JDBC thấp có thể không chạy |
| Query phụ do plugin tạo có bị chặn lại không? | Đệ quy, lặp chính sách hoặc phát sinh quyền khác |

Một lời gọi nội bộ trên chính đối tượng đích không nhất thiết đi lại qua proxy ngoài. Không suy rằng thêm signature cho một phương thức là đã chặn được mọi đường nội bộ liên quan tới nó.

Nếu plugin mang trách nhiệm bảo mật bắt buộc, phạm vi không được bao phủ cần bị từ chối hoặc được xử lý bằng cơ chế khác đã xác định. Không coi trường hợp không hỗ trợ là lý do âm thầm bỏ chính sách.

## 8. Giữ đúng kết quả, ngoại lệ và số lần thực thi

Rà soát từng nhánh `intercept(...)`:

```text
Có gọi proceed không?
Gọi bao nhiêu lần?
Trả kết quả nào?
Có bắt rồi nuốt lỗi không?
Có tạo thêm query hoặc retry không?
```

Đối với plugin quan sát thông thường, `proceed()` nên được gọi đúng một lần và kết quả được trả theo contract gốc. Gọi hai lần ở đường ghi có thể gây tác động lặp. Trả `null` hoặc một số hàng giả có thể làm service hiểu nhầm trạng thái thực tế.

Retry trong plugin không phải việc “gọi lại cho chắc”. Nó liên quan đến tính lặp an toàn, lỗi xảy ra trước hay sau khi database nhận lệnh và trạng thái giao dịch. Không áp retry chung cho mọi update.

Nếu plugin từ chối vì thiếu quyền, nó không được bắt chính ngoại lệ đó rồi vẫn gọi `proceed` như fallback. Ngược lại, lỗi ở một hook quan sát cần có chính sách riêng để không vô tình đổi nghĩa giao dịch ngoài thiết kế.

## 9. Phân biệt xử lý lỗi của chính sách và quan sát

| Loại xử lý | Khi lỗi xảy ra, cần quyết định gì? |
|---|---|
| Kiểm tra tenant/quyền bắt buộc | Không thực thi một query rộng hơn khi không xác định được phạm vi |
| Biến đổi SQL bắt buộc | Không dùng lại SQL gốc nếu điều đó bỏ mất điều kiện chính sách |
| Metric quan sát | Quy định có tiếp tục khi đích metric lỗi hay không |
| Audit bắt buộc | Xác định quan hệ với giao dịch, độ bền và phản ứng khi ghi audit thất bại |
| Log chẩn đoán tùy chọn | Tránh lỗi log che ngoại lệ nghiệp vụ hoặc database gốc |

Không dùng một khối `catch (Exception)` chung để quyết định rằng mọi lỗi extension đều có thể bỏ qua.

`finally` giúp cleanup nhưng code trong đó vẫn có thể ném lỗi và che lỗi gốc. Kiểm tra hook ghi log, phục hồi ngữ cảnh và đóng tài nguyên theo đúng quyền sở hữu.

Một lời gọi mapper đã trả bình thường chưa chắc giao dịch đã commit. Audit “đã hoàn tất” cần mốc vòng đời phù hợp; ghi nó ngay sau `proceed` có thể mô tả sai một giao dịch bị rollback về sau.

## 10. Plugin đổi SQL phải giữ binding và cache nhất quán

Một phép sửa chuỗi SQL kéo theo nhiều dữ liệu:

- Thứ tự placeholder.
- `ParameterMapping`.
- Đối tượng tham số.
- Additional parameters do `foreach` hoặc `bind` tạo.
- TypeHandler và JDBC type.
- `RowBounds` hoặc thông tin phân trang.
- Khóa cache liên quan.
- Các query phụ như query đếm.

Ví dụ, thêm điều kiện tenant nhưng không thêm/bind giá trị đúng có thể gây lỗi hoặc lọc sai. Tạo `BoundSql` mới rồi bỏ additional parameters có thể chỉ làm lỗi xuất hiện ở SQL động, trong khi query tĩnh vẫn qua test.

Nguy hiểm hơn, SQL đã phân biệt tenant nhưng khóa cache được tạo theo phạm vi cũ có thể làm trả nhầm dữ liệu. Đổi thứ tự plugin logging không sửa được tính không nhất quán đó.

Khi review, yêu cầu giải thích thời điểm mỗi dữ liệu được tạo và tiêu thụ. Một phép `replace` SQL đơn lẻ không phải bằng chứng xử lý đúng join, CTE, UNION, comment, literal và các phương ngữ hỗ trợ.

## 11. Cache có thể bỏ qua một điểm kiểm soát ở tầng thấp

Một plugin tại `StatementHandler.prepare` hoặc `ResultSetHandler` không mặc nhiên chạy khi kết quả được trả từ cache.

Vì vậy:

- Không chỉ kiểm tra quyền ở một giai đoạn mà một cache hit hợp lệ có thể bỏ qua.
- Khóa cache cần phân biệt đầy đủ phạm vi tenant/quyền làm đổi kết quả.
- Đưa tenant vào một map nhưng không tham gia SQL/mapping liên quan không tự bảo đảm cache key đã bao gồm nó.
- Cache ngoài MyBatis như cache service cũng cần được xem xét.
- Thu hồi quyền cần chính sách invalidation/độ mới đáp ứng hợp đồng.

Nếu plugin che cột theo role sau khi đọc result set, cần kiểm tra kết quả cache có được chia sẻ giữa các role không. Không sửa một đối tượng mutable thuộc cache dùng chung để ẩn/hiện dữ liệu theo từng request rồi giả định request khác sẽ không bị ảnh hưởng.

Lọc quyền và chọn projection trước khi lấy dữ liệu thường dễ kiểm chứng hơn tải nhiều dữ liệu nhạy cảm rồi hy vọng một hook cuối đường luôn loại bỏ đúng.

## 12. Thứ tự plugin là một phần của mô hình bảo mật

Với các plugin bọc chuẩn cùng chặn một phương thức, plugin đăng ký sau đứng ngoài và chạy phần trước đầu tiên.

Ví dụ:

```text
Đăng ký: Policy, Timing

Timing bắt đầu
  Policy kiểm tra
    target thực thi nếu được phép
  Policy trả về
Timing kết thúc
```

Nếu đảo đăng ký, một lần bị Policy từ chối có thể không đi vào Timing. Ý nghĩa metric thay đổi; với plugin biến đổi SQL, dữ liệu mà plugin khác nhìn thấy cũng có thể đổi.

Cần ghi các ràng buộc cụ thể:

```text
Chính sách nào phải có trước khi tạo cache key?
Bộ phân trang/count phải nhận SQL ở trạng thái nào?
Bộ ghi SQL cuối quan sát ở đâu?
Lời gọi bị từ chối có được audit ở lớp ngoài không?
```

Khi các plugin chặn các loại đối tượng khác nhau, không áp máy móc thứ tự proxy của một đối tượng cho toàn bộ luồng. Phải kiểm chứng đường chạy thực tế.

## 13. Tránh mutation global và trạng thái theo request trong field

Plugin có thể được dùng đồng thời bởi nhiều session/thread. Những field như sau là dấu hiệu cần xem kỹ:

```java
private String currentTenant;
private Object currentParameter;
private Connection currentConnection;
private long startedAt;
```

Dữ liệu của một invocation thường nên ở biến cục bộ. Cấu hình dùng chung nên được xác định lúc khởi tạo và ổn định trong thời gian phục vụ request.

Cũng cần kiểm tra việc sửa `MappedStatement`, result map hoặc các cấu trúc `Configuration` dùng chung theo tenant/request. Nó có thể khiến request khác nhận cấu hình đã bị thay đổi.

Reflection sửa trường nội bộ tạo thêm phụ thuộc vào cấu trúc phiên bản và có thể làm mutation khó thấy hơn. Nếu phải dùng, phạm vi, tương thích và tính đồng thời cần được giải thích và kiểm chứng rõ; không coi đó là một API tùy biến ổn định mặc nhiên.

## 14. ThreadLocal và connection phải có vòng đời đúng

Ngữ cảnh tenant/actor trong thread-local cần được thiết lập từ nguồn đã xác nhận và phục hồi/xóa trong `finally`. Lời gọi lồng cần phục hồi ngữ cảnh trước đó; thread pool và công việc bất đồng bộ cần chính sách riêng.

Plugin nhìn thấy `Connection` hoặc `Statement` không có nghĩa nó sở hữu tài nguyên. Tự commit, rollback, đóng hoặc giữ connection để dùng lại có thể phá giao dịch và tạo rò dữ liệu giữa request.

Nếu chính sách database dựa vào trạng thái session/connection, kiểm tra:

- Ngữ cảnh có được đặt trên đúng connection không?
- Có tồn tại đủ lâu cho query nhưng không rò sang người dùng connection kế tiếp không?
- Đường lỗi, timeout và cancel được xử lý ra sao?
- Cache có trả dữ liệu trước khi database đánh giá lại chính sách không?

Không dùng trạng thái dùng chung trên plugin để thay cho quản lý vòng đời transaction/session.

## 15. Logging và audit có thể trở thành đường rò dữ liệu

Provider/plugin thường nhìn thấy SQL, tham số và kết quả. Không vì có quyền kỹ thuật để đọc mà mọi dữ liệu đều nên được ghi ra log.

Rà soát:

| Nội dung | Câu hỏi |
|---|---|
| Tham số | Có mật khẩu, token, định danh hoặc dữ liệu cá nhân không? |
| SQL đã nội suy | Có đưa giá trị nhạy cảm vào một chuỗi log dài không? |
| Kết quả | Có dump toàn bộ hàng hoặc collection không? |
| Exception | Có lộ câu SQL/schema tới client không? |
| Metric label | Có dùng từng ID/giá trị làm nhãn gây tăng cardinality không? |
| Đích gửi | Dữ liệu được gửi tới hệ thống nào và ai được đọc? |

Một plugin audit gọi mapper audit bên trong `intercept` có thể quay lại chính chuỗi interceptor và gây đệ quy. Nó còn có thể làm thay đổi transaction, khóa hoặc độ trễ của query gốc.

Nếu audit cần độ bền hoặc tính nguyên tử với nghiệp vụ, hãy thiết kế quan hệ đó tường minh. Không thêm một lời gọi mapper bên trong plugin rồi xem nó như một dòng log không có tác động.

## 16. Giới hạn tài nguyên của extension

Một extension cũng cần ngân sách về:

- Kích thước filter và số bind parameter.
- Số query phụ hoặc retry.
- Độ sâu xử lý SQL/cây biểu thức.
- Bộ nhớ cache nội bộ và số khóa được giữ.
- Hàng đợi log/audit/metric.
- Thời gian IO và số tác vụ đồng thời.

Ví dụ, cache parse SQL không giới hạn có thể tăng theo từng dạng SQL động. Serialize mọi kết quả để ghi log có thể làm mất lợi ích cursor và giữ lượng dữ liệu lớn trong heap.

Giới hạn phải áp dụng trước những công việc lớn khi có thể. Một timeout database không tự bảo vệ chi phí parse SQL, logging hoặc mapping trong Java.

## 17. Cấu hình và chuỗi cung ứng cũng cần được kiểm soát

Ghi rõ phiên bản provider/plugin tùy biến, nguồn code và những phụ thuộc mà chúng mang vào. Khi nâng cấp MyBatis, driver hoặc extension, chạy lại những đường có quan hệ với chúng.

Các điểm cần xem:

- Class nào được nạp từ cấu hình và ai có thể sửa cấu hình đó?
- Plugin có thêm datasource, HTTP client hoặc một kênh gửi dữ liệu không?
- Cấu hình có chứa credential hoặc URL ngoài phạm vi cần thiết không?
- Có dependency trùng/xung đột làm runtime khác với khi biên dịch không?
- Phần dựa vào API nội bộ có được kiểm tra lại khi nâng cấp không?
- Cơ chế đăng ký có tạo instance lặp hoặc áp vào factory ngoài ý định không?

Cố định phiên bản và review thay đổi giúp tái hiện hành vi, nhưng không thay cho kiểm tra code và những thông tin bảo mật có liên quan trong quy trình quản lý dependency của dự án.

Không suy rằng một thư viện “chỉ là plugin MyBatis” nên không thể có ảnh hưởng ra ngoài SQL.

## 18. Kiểm thử theo các đường dữ liệu có rủi ro

Một ma trận kiểm chứng tối thiểu theo phạm vi ứng dụng có thể gồm:

| Kịch bản | Bằng chứng cần có |
|---|---|
| Chuỗi chứa dấu nháy/cú pháp thử nghiệm | Giá trị không trở thành cấu trúc SQL |
| Sort/field/operator không được hỗ trợ | Bị từ chối hoặc vào lựa chọn đã thiết kế, không ghép thô |
| Thiếu tenant/ngữ cảnh | Không thực thi query rộng ngoài ý định |
| Hai tenant có khóa dễ trùng | Không lẫn dữ liệu ở query và cache |
| SQL động foreach/bind | Mapping và additional parameters đúng |
| CTE/join/UNION trong phạm vi hỗ trợ | Chính sách được áp đúng hoặc từ chối rõ nếu không hỗ trợ |
| Cache hit | Quyền và dữ liệu vẫn đúng dù không tạo JDBC statement |
| Nhiều plugin | Thứ tự và dữ liệu trung gian đúng |
| Batch/cursor/reuse được dùng | Không đánh đồng giai đoạn và vòng đời |
| Lỗi SQL/plugin/log | Ngoại lệ, rollback và cleanup theo contract |
| Nhiều thread | Không rò tenant/parameter/tài nguyên |
| Query phụ/audit | Không đệ quy, không ghi lặp ngoài chủ ý |

Với nhánh từ chối quyền, có thể xác nhận target/mapper bên trong chưa thực thi. Với thao tác ghi, kiểm tra dữ liệu sau commit/rollback chứ không chỉ số lần gọi một method giả lập.

Kiểm thử đối kháng nên dùng schema và dữ liệu cô lập. Dùng dữ liệu phân biệt rõ giữa các tenant/role để một kết quả trả nhầm dễ bị phát hiện.

## 19. Quan sát SQL cuối nhưng không chỉ nhìn chuỗi SQL

Một lần review hoặc test nên nối được:

```text
Statement ID
  -> ngữ cảnh quyền
  -> SQL sau các phép biến đổi
  -> metadata và giá trị bind phù hợp
  -> kết quả/tác động database
  -> hành vi cache và giao dịch
```

SQL có điều kiện tenant chưa chứng minh khóa cache phân biệt tenant. SQL có dấu hỏi chưa chứng minh một procedure bên dưới không dựng SQL mới. Kết quả đúng ở cache miss chưa chứng minh cache hit đúng.

Cũng không thay mọi dấu hỏi bằng literal để coi chuỗi đó là bằng chứng binding. Những kiểu null, thời gian, JSON và additional parameters cần cơ chế tái hiện phù hợp với JDBC/TypeHandler thật.

Kết luận bảo mật cần dựa trên cả code path và hành vi kiểm chứng, không chỉ ảnh chụp log của một request thành công.

## 20. Ghi phát hiện theo tác động và phạm vi

Một phát hiện có thể ghi ngắn gọn theo mẫu:

```text
Điểm mở rộng và statement/factory bị ảnh hưởng:
Nguồn dữ liệu có thể bị tác động:
Cách ranh giới giá trị/quyền/tài nguyên bị phá:
Điều kiện để vấn đề xuất hiện:
Tác động có thể quan sát:
Cách sửa ở đúng tầng:
Kiểm thử hồi quy chứng minh hành vi mong muốn:
```

Ví dụ, “provider có nối chuỗi” chưa đủ. Nối các chuỗi hằng có thể không nguy hiểm; cần chỉ ra dữ liệu chưa tin cậy nào đi vào cấu trúc SQL.

Tương tự, “plugin không chạy ở prepare khi cache hit” là mô tả cơ chế. Nó thành vấn đề bảo mật khi chính sách bắt buộc chỉ được thực thi ở đó và cache có thể trả dữ liệu ngoài phạm vi. Nêu rõ chuỗi điều kiện giúp sửa đúng nguyên nhân.

## 21. Nguyên tắc áp dụng

Xem provider và plugin như mã hạ tầng có quyền ảnh hưởng nhiều truy vấn. Giữ đầu vào ở dạng giá trị bind, cấu trúc SQL có nguồn tin cậy, phạm vi quyền rõ và xử lý lỗi theo trách nhiệm thực sự của extension.

Rà soát cả SQL, cache, thứ tự, trạng thái dùng chung, vòng đời tài nguyên và dữ liệu quan sát. Kiểm chứng các đường từ chối, cache hit và lỗi đồng thời cùng những đường thành công để chứng minh extension giữ được ranh giới bảo mật trong những tình huống ứng dụng thực tế sử dụng.