# Giới hạn độ sâu hoặc độ phức tạp của truy vấn do đầu vào quyết định

Một truy vấn có thể bind mọi giá trị bằng `#{...}` mà vẫn tiêu tốn tài nguyên ngoài kiểm soát. Đầu vào có thể tạo hàng nghìn phần tử `IN`, nhiều nhóm `OR`, khoảng thời gian quá rộng, phân trang quá sâu hoặc một cây quan hệ có số nút tăng rất nhanh.

Đây là vấn đề khác với SQL injection. Cấu trúc truy vấn có thể hợp lệ và đúng quyền, nhưng chi phí của nó vượt khả năng phục vụ. Trong ứng dụng MyBatis, cần giới hạn từ hợp đồng request, bước dựng SQL tới thời gian thực thi và cách tiêu thụ kết quả.

Mục tiêu là một yêu cầu đọc được phép có phạm vi công việc dự đoán được, đồng thời bị từ chối sớm khi vượt giới hạn đã công bố.

## 1. “Độ phức tạp do đầu vào quyết định” gồm những gì?

| Đầu vào | Công việc có thể bị khuếch đại |
|---|---|
| Nhiều ID trong `IN` | Số bind parameter, kích thước SQL, parse/plan và xử lý dữ liệu |
| Nhiều nhánh `OR` | Cây điều kiện lớn và kế hoạch khó tối ưu |
| Bộ lọc lồng sâu | Chi phí parse/validate/render và nguy cơ tràn stack nếu xử lý đệ quy không giới hạn |
| Nhiều quan hệ được yêu cầu mở rộng | Join fan-out, N+1 hoặc số query phụ |
| Khoảng thời gian rộng | Số hàng đầu vào của scan/aggregate |
| Sort tùy ý | Sort tập dữ liệu lớn hoặc không có access path phù hợp |
| Offset lớn | Đi qua nhiều hàng bị bỏ trước khi trả một trang |
| Regex/tìm chuỗi linh hoạt | Chi phí tìm kiếm phụ thuộc biểu thức và dữ liệu |
| Truy vấn cây/đồ thị | Số nút tăng theo độ rộng, độ sâu hoặc chu trình |
| Xuất dữ liệu không giới hạn | Network, bộ nhớ, thời gian giữ connection và serialization |

Không dùng một giới hạn duy nhất như “mỗi trang tối đa 100 hàng” để đại diện cho mọi chi phí. Query có thể tổng hợp hàng triệu hàng trước khi trả 100 kết quả.

## 2. Giới hạn đúng cú pháp khác với giới hạn tài nguyên

Ba điều kiện cần được kiểm tra riêng:

```text
Cú pháp an toàn:
  Giá trị được bind, cấu trúc do hệ thống kiểm soát.

Quyền hợp lệ:
  Tenant, bản ghi và trường dữ liệu nằm trong phạm vi được phép.

Chi phí chấp nhận được:
  Hình dạng truy vấn và dữ liệu đầu vào nằm trong ngân sách phục vụ.
```

Một danh sách ID đã bind an toàn vẫn có thể quá lớn. Một tài khoản có quyền đọc cả tenant vẫn không nhất thiết được chạy báo cáo toàn bộ lịch sử trên đường request thông thường.

Giới hạn cũng không được làm mất điều kiện quyền. Khi một bộ lọc không hợp lệ hoặc quá lớn, từ chối yêu cầu; không bỏ bộ lọc rồi thực thi một query rộng hơn.

## 3. Định nghĩa một ngôn ngữ truy vấn có giới hạn

Nếu API cho phép lọc linh hoạt, chỉ cung cấp những khả năng thật sự cần:

- Tập field được phép.
- Tập operator phù hợp với từng field.
- Số điều kiện, số nhóm và độ sâu tối đa.
- Số giá trị tối đa cho từng operator và tổng số giá trị.
- Những sort và quan hệ được mở rộng.
- Quy tắc về ngày giờ, null, wildcard và phân trang.

Không nhận nguyên `whereSql`, tên bảng hoặc biểu thức tùy ý rồi chuyển vào `${...}`. Nó vừa làm mất kiểm soát cú pháp, vừa khiến ứng dụng khó tính trước giới hạn công việc.

Một request chuyên biệt như `status`, `fromTime`, `toTime`, `productIds` thường dễ bảo vệ và tối ưu hơn một ngôn ngữ filter tổng quát. Chỉ thêm filter lồng nhau nếu use case cần khả năng đó.

## 4. Dùng nhiều ngân sách độc lập

Một chính sách giới hạn có thể bao gồm:

| Ngân sách | Ví dụ loại giới hạn |
|---|---|
| Kích thước đầu vào | Số byte request, độ sâu JSON và độ dài chuỗi |
| Cây filter | Độ sâu, tổng node, số con mỗi group |
| Tham số | Số phần tử mỗi list và tổng giá trị cần bind |
| Phạm vi dữ liệu | Khoảng thời gian, tenant bắt buộc, tập trạng thái hỗ trợ |
| Hình dạng | Số join/expand, mức quan hệ lồng nhau |
| Kết quả | Số parent, số child, số byte phản hồi |
| Thực thi | Timeout, số query và giới hạn đồng thời |
| Tần suất | Hạn mức theo chủ thể/tenant/use case |

Các ngưỡng số phải xuất phát từ tải, dữ liệu và yêu cầu ứng dụng. Những con số minh họa trong bài không phải mặc định an toàn cho mọi hệ thống.

Giới hạn request cần được áp dụng đủ sớm. Nếu parser đã cấp phát một cấu trúc cực lớn trước khi validator chạy, việc từ chối sau đó chưa bảo vệ được chi phí parse và bộ nhớ đầu vào.

## 5. Kiểm tra độ sâu và số node bằng phép duyệt có giới hạn

Giả sử API dùng cây filter chỉ có nhóm AND/OR và các điều kiện trên field đã định nghĩa. Một khung kiểm tra cấu trúc với Java 17 trở lên có thể như sau:

```java
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;

public final class FilterBudgetValidator {
    public sealed interface Node permits Group, Leaf {
    }

    public enum GroupOperator { AND, OR }
    public enum Field { STATE, OWNER_ID, CREATED_AT }
    public enum Operator { EQ, IN, GTE, LT }

    public record Group(
        GroupOperator operator,
        List<Node> children
    ) implements Node {
    }

    public record Leaf(
        Field field,
        Operator operator,
        List<String> values
    ) implements Node {
    }

    private record Pending(Node node, int depth) {
    }

    public record Summary(int nodes, int maxDepth, int values) {
    }

    // Chỉ là số minh họa cho một hợp đồng API.
    private static final int MAX_DEPTH = 4;
    private static final int MAX_NODES = 40;
    private static final int MAX_CHILDREN = 8;
    private static final int MAX_VALUES_PER_LEAF = 50;
    private static final int MAX_TOTAL_VALUES = 100;
    private static final int MAX_VALUE_LENGTH = 64;

    public static Summary validate(Node root) {
        if (root == null) {
            throw new IllegalArgumentException("Thiếu filter");
        }

        Deque<Pending> pending = new ArrayDeque<>();
        pending.push(new Pending(root, 1));
        int nodes = 0;
        int maxDepth = 0;
        int values = 0;

        while (!pending.isEmpty()) {
            Pending item = pending.pop();
            nodes++;
            maxDepth = Math.max(maxDepth, item.depth());
            if (nodes > MAX_NODES || item.depth() > MAX_DEPTH) {
                throw new IllegalArgumentException("Filter vượt ngân sách");
            }

            if (item.node() instanceof Group group) {
                List<Node> children = group.children();
                if (group.operator() == null || children == null
                        || children.isEmpty()
                        || children.size() > MAX_CHILDREN) {
                    throw new IllegalArgumentException("Nhóm filter không hợp lệ");
                }
                for (Node child : children) {
                    if (child == null) {
                        throw new IllegalArgumentException("Node rỗng");
                    }
                    pending.push(new Pending(child, item.depth() + 1));
                }
            } else if (item.node() instanceof Leaf leaf) {
                values += validateLeafShape(leaf);
                if (values > MAX_TOTAL_VALUES) {
                    throw new IllegalArgumentException("Quá nhiều giá trị filter");
                }
            }
        }

        return new Summary(nodes, maxDepth, values);
    }

    private static int validateLeafShape(Leaf leaf) {
        if (leaf.field() == null || leaf.operator() == null
                || leaf.values() == null || leaf.values().isEmpty()
                || leaf.values().size() > MAX_VALUES_PER_LEAF) {
            throw new IllegalArgumentException("Điều kiện không hợp lệ");
        }
        if (leaf.operator() != Operator.IN && leaf.values().size() != 1) {
            throw new IllegalArgumentException("Sai số đối số của operator");
        }
        if (leaf.field() == Field.STATE
                && leaf.operator() != Operator.EQ
                && leaf.operator() != Operator.IN) {
            throw new IllegalArgumentException("Operator không hỗ trợ cho STATE");
        }
        if (leaf.field() == Field.CREATED_AT
                && leaf.operator() != Operator.GTE
                && leaf.operator() != Operator.LT) {
            throw new IllegalArgumentException("Operator không hỗ trợ cho CREATED_AT");
        }
        if (leaf.field() == Field.OWNER_ID
                && leaf.operator() != Operator.EQ
                && leaf.operator() != Operator.IN) {
            throw new IllegalArgumentException("Operator không hỗ trợ cho OWNER_ID");
        }
        for (String value : leaf.values()) {
            if (value == null || value.length() > MAX_VALUE_LENGTH) {
                throw new IllegalArgumentException("Giá trị filter không hợp lệ");
            }
        }
        return leaf.values().size();
    }
}
```

Khung trên kiểm tra cấu trúc và số lượng. Sau đó vẫn cần parse giá trị theo kiểu: ID phải đúng miền số, thời gian đúng định dạng/quy ước và trạng thái thuộc tập hỗ trợ.

Duyệt bằng stack tường minh tránh dùng call stack theo độ sâu đầu vào. Giới hạn group được kiểm tra trước khi đẩy các con vào stack, và tổng node tiếp tục bị giới hạn khi duyệt.

Đầu vào cần là một cây dữ liệu được parse theo hợp đồng, không phải một đồ thị đối tượng mutable tùy ý được sửa đồng thời trong lúc validate/render. Sau chuẩn hóa, dùng cấu trúc nội bộ ổn định cho bước dựng SQL.

## 6. Độ sâu nhỏ chưa đủ: giới hạn cả độ rộng và tổng kích thước

Một cây có độ sâu 2 vẫn có thể chứa hàng chục nghìn điều kiện ở root. Một điều kiện `IN` duy nhất cũng có thể có hàng trăm nghìn giá trị.

Vì vậy, cần giới hạn đồng thời:

```text
Độ sâu tối đa
+ tổng số node
+ số con của một group
+ số giá trị của một leaf
+ tổng số giá trị
+ độ dài từng giá trị
```

Không chuẩn hóa một danh sách khổng lồ rồi mới kiểm tra số phần tử. Cần có giới hạn ở parser/request và số phần tử đầu vào trước, sau đó mới loại trùng để giảm số bind thực tế.

Nếu hai danh sách được kết hợp theo những nhánh hoặc quan hệ phức tạp, tổng số phần tử không mô tả hết chi phí. Cần đánh giá những tổ hợp có thể tạo nhiều nhánh, join hoặc số hàng trung gian lớn.

## 7. Điểm độ phức tạp chỉ là một công cụ bổ sung

Một API có thể đặt trọng số khác nhau cho các khả năng:

```text
Điểm ước tính
  = tổng trọng số điều kiện
  + chi phí nhánh OR
  + chi phí quan hệ được mở rộng
  + chi phí sort/tổng hợp đặc biệt
```

Một phép so sánh ID thường có đặc điểm khác tìm chuỗi chứa bất kỳ ở cột văn bản lớn. Tuy nhiên, điểm này là quy tắc admission do ứng dụng thiết kế, không phải dự đoán chính xác CPU hay số trang database sẽ đọc.

Một tenant rất lớn có thể làm query ít node vẫn nặng. Các giới hạn cứng về cấu trúc, phạm vi dữ liệu và timeout vẫn cần tồn tại cùng mô hình điểm.

Tránh làm công thức quá phức tạp đến mức không giải thích được tại sao một request bị từ chối. Ghi nhận những thành phần điểm theo loại, không cần đưa dữ liệu nhạy cảm vào log.

## 8. Ánh xạ filter đã kiểm tra thành SQL do hệ thống sở hữu

Với một API tìm kiếm chuyên biệt, có thể dùng XML có hình dạng hạn chế:

```xml
<select id="searchOrders"
        resultMap="orderListRowMap"
        timeout="3">
  SELECT
    o.id,
    o.order_code,
    o.state,
    o.total_amount,
    o.created_at
  FROM purchase_order o
  WHERE o.tenant_id = #{tenantId}
    AND o.owner_id = #{actorId}
    AND o.created_at &gt;= #{fromTime}
    AND o.created_at &lt; #{toTime}
  <if test="states != null and states.size() > 0">
    AND o.state IN
    <foreach collection="states" item="state"
             open="(" separator="," close=")">
      #{state}
    </foreach>
  </if>
  ORDER BY o.created_at DESC, o.id DESC
  LIMIT #{limit}
</select>
```

Ví dụ dùng cú pháp LIMIT phù hợp với PostgreSQL. Service phải kiểm tra khoảng thời gian, states và limit trước khi gọi mapper; con số timeout chỉ là minh họa.

Với cây filter tổng quát, renderer/DSL cần ánh xạ enum field/operator sang cấu trúc tĩnh và bind giá trị riêng. Không coi việc validate số node là đủ để chấp nhận một chuỗi `filterSql` từ client.

Các điều kiện quyền bắt buộc phải nằm ngoài phần filter tùy chọn. Một bộ lọc do người dùng xây không được phép đặt một nhánh OR để vô hiệu hóa tenant hoặc ownership.

## 9. Giới hạn số bind parameter cả trước và sau khi dựng SQL

MyBatis `foreach` tạo nhiều placeholder, và SQL động có thể tạo thêm tham số từ nhiều phần khác nhau.

Cần tính:

- Tổng phần tử đầu vào trong những list được hỗ trợ.
- Các tham số cố định như tenant, actor, thời gian và limit.
- Những giá trị bị dùng ở nhiều vị trí SQL.
- Tham số do plugin hoặc các phép biến đổi bổ sung.

Khi cần, có thể kiểm tra kích thước `BoundSql.getParameterMappings()` ở đường chẩn đoán/kiểm chứng phù hợp để xác nhận giới hạn đầu vào dẫn tới số bind dự kiến. Kiểm tra này phải ở đúng giai đoạn nếu plugin tiếp tục thay SQL.

Giới hạn cuối cần nằm trong khả năng driver/database và trong ngân sách ứng dụng, không chỉ vừa khít trần kỹ thuật. Một statement có số bind hợp lệ vẫn có thể quá lớn để phục vụ thường xuyên.

Chia một list thành nhiều query không tự loại bỏ chi phí. Nó có thể chuyển một statement lớn thành nhiều statement và vẫn cần ngân sách tổng số query, thời gian và transaction.

## 10. Ràng buộc khoảng thời gian và phân trang

Một bộ lọc ngày giờ nên có hợp đồng rõ:

- Cho phép thiếu một đầu khoảng không?
- `fromTime` phải nhỏ hơn `toTime`.
- Độ dài khoảng tối đa theo use case là bao nhiêu?
- Dùng khoảng nửa mở hay quy tắc biên khác?
- Kiểu dữ liệu và múi giờ có nghĩa gì?

Không để thiếu ngày mặc định trở thành “từ đầu lịch sử” nếu đường query chỉ được thiết kế cho khoảng nhỏ.

Với phân trang, kiểm tra limit dương và có trần. Offset phải không âm, phép tính không tràn số và có giới hạn phù hợp. Khi nhu cầu là xem tiếp dữ liệu theo thứ tự, có thể dùng keyset thay cho offset rất lớn.

Keyset cũng cần filter/sort cố định và khóa phá hòa. Nó không làm một query tổng hợp nặng hoặc một phép tìm kiếm thiếu index tự trở nên rẻ.

Nếu báo cáo toàn lịch sử là một tính năng hợp lệ, tách nó thành use case có nguồn lực và cách trả kết quả tương ứng thay vì mở rộng âm thầm giới hạn của API danh sách.

## 11. Giới hạn quan hệ được mở rộng và số query phụ

Tham số như `include=items,payments,history,...` có thể làm tăng mạnh chi phí. Cần định nghĩa:

| Giới hạn | Mục đích |
|---|---|
| Danh sách quan hệ cho phép | Không mở mọi đường liên kết trong mô hình |
| Số quan hệ mỗi request | Hạn chế join/query phụ |
| Độ sâu mở rộng | Không truy cập quan hệ lồng vô hạn |
| Số children mỗi parent | Tránh một parent có collection cực lớn |
| Tổng số query và dữ liệu trả | Kiểm soát khuếch đại toàn request |

Join hai collection một-nhiều có thể tạo tích số hàng trung gian. Nested select có thể tạo N+1, còn lazy loading có thể dời chi phí tới lúc serialize response.

Một giải pháp là query trang parent trước rồi query children theo lô, với phạm vi và số lượng có giới hạn. Nếu một quan hệ lớn, cung cấp API phân trang riêng cho quan hệ đó thay vì nhúng toàn bộ.

Ngân sách số query cần được theo dõi theo thao tác/request thích hợp. Không dùng một biến đếm mutable toàn cục trong plugin rồi áp nó cho các thread khác nhau.

## 12. Truy vấn đệ quy cần chặn độ sâu ngay trong quá trình mở rộng

Với cây hoặc đồ thị, giới hạn Java sau khi đã đọc hết không ngăn database thực hiện phần đệ quy nặng.

Ví dụ PostgreSQL sau giới hạn depth và tránh đi lại một ID đã có trên đường hiện tại:

```sql
WITH RECURSIVE walk AS (
    SELECT
        n.tenant_id,
        n.id,
        n.parent_id,
        1 AS depth,
        ARRAY[n.id] AS path
    FROM tree_node n
    WHERE n.tenant_id = #{tenantId}
      AND n.owner_id = #{actorId}
      AND n.id = #{rootId}

    UNION ALL

    SELECT
        n.tenant_id,
        n.id,
        n.parent_id,
        w.depth + 1,
        w.path || n.id
    FROM tree_node n
    JOIN walk w
      ON n.tenant_id = w.tenant_id
     AND n.parent_id = w.id
    WHERE n.owner_id = #{actorId}
      AND w.depth < #{maxDepth}
      AND NOT (n.id = ANY(w.path))
)
SELECT id, parent_id, depth
FROM walk
ORDER BY depth, id
LIMIT #{maxRows};
```

Trong XML mapper, dấu `<` của điều kiện depth cần được escape hoặc đặt trong cách biểu diễn XML phù hợp. Ví dụ này giả định chỉ đi qua những nút thuộc owner hiện tại; chính sách quyền cho cây thật phải được xác định riêng.

Root có depth 1. `maxDepth` phải được service xác nhận nằm trong một khoảng nhỏ đã cho phép; không tin một số nguyên tùy ý từ request.

Quan trọng hơn, độ sâu không giới hạn độ rộng. Một cây nông nhưng mỗi node có rất nhiều con vẫn có thể rất lớn. `LIMIT` cuối, đặc biệt sau sort hoặc những bước xử lý khác, không bảo đảm database chỉ duyệt đúng `maxRows` node.

Cần kết hợp giới hạn phạm vi, cấu trúc dữ liệu, số hàng và timeout; với đồ thị còn phải có chính sách chu trình và đường đi rõ ràng.

## 13. LIMIT, fetchSize và RowBounds không cùng vai trò

| Cơ chế | Điều cần hiểu |
|---|---|
| SQL LIMIT/phân trang vendor | Giới hạn kết quả theo vị trí trong query; không luôn giới hạn toàn bộ công việc trước đó |
| JDBC fetch size | Gợi ý/cơ chế chia đợt lấy dữ liệu tùy driver; không phải trần tổng hàng |
| MyBatis RowBounds | Giới hạn logic theo contract MyBatis; không mặc định được đẩy thành phân trang SQL tại database |
| Cursor | Cho phép tiêu thụ dần theo đường hỗ trợ; không tự có trần thời gian hoặc số hàng |
| Giới hạn response | Bảo vệ dữ liệu trả và serialization; cần áp dụng cùng kiểm soát ở database |

Một query `COUNT`, `GROUP BY` hoặc sort top-N có thể xử lý nhiều dữ liệu trước khi tạo kết quả nhỏ. Vì vậy, luôn kiểm tra kế hoạch thực thi cho những nhánh filter được hỗ trợ.

Nếu dùng cursor để xuất dữ liệu, phải giữ session/transaction và tài nguyên theo vòng đời tiêu thụ thực tế, đồng thời đóng cursor khi hoàn tất hoặc khi client ngắt. Không chỉ giới hạn thời gian tới lúc mapper trả một đối tượng cursor.

## 14. Timeout là một lớp bảo vệ, không phải mô hình chi phí

MyBatis cho phép cấu hình timeout của statement, ví dụ thuộc tính `timeout` trên một select hoặc thiết lập mặc định tương ứng. Giá trị timeout statement được diễn đạt theo giây và còn phụ thuộc việc driver/database thực thi hợp đồng đó.

Cần phân biệt:

```text
Đợi connection từ pool
+ dựng/bind query
+ database thực thi
+ lấy hết kết quả
+ mapping/serialization
= thời gian toàn thao tác
```

Một timeout statement không tự bao phủ mọi phần trên. Transaction timeout, network/read timeout và deadline của request cũng có vai trò riêng.

Hủy một task Java hoặc kết thúc response không tự chứng minh câu SQL đã dừng ở server. Phải kiểm tra hành vi cancel của driver và việc xử lý transaction/connection sau lỗi theo cấu hình thực tế.

Không tự động retry một query nặng ngay khi timeout. Retry có thể nhân tải đang gây sự cố; với thao tác ghi, còn có yêu cầu về tính lặp an toàn và trạng thái đã thực hiện.

## 15. Giới hạn đồng thời và tần suất cho use case đắt

Một request hợp lệ không bảo đảm hàng nghìn request giống nhau cùng lúc vẫn hợp lệ về tải.

Có thể cần:

- Giới hạn số báo cáo nặng chạy đồng thời.
- Hạn mức theo actor, tenant hoặc loại thao tác.
- Hàng đợi có kích thước và thời gian chờ giới hạn.
- Đường xử lý nền cho export/báo cáo lớn.
- Chính sách từ chối khi vượt nguồn lực, thay vì xếp hàng vô hạn.

Connection pool không phải nơi duy nhất để điều tiết mọi loại công việc. Nếu toàn bộ connection bị query nặng giữ, thao tác nhỏ cũng có thể bị ảnh hưởng.

Các giới hạn nên phản ánh nhu cầu công bằng và sức chứa đã đo. Không coi một role quản trị là lý do để bỏ mọi giới hạn tài nguyên trên đường phục vụ chung.

## 16. Quy trình xử lý request có thể kiểm tra được

Một luồng tổng thể:

```text
Giới hạn byte và độ sâu khi nhận/parse request
  -> kiểm tra danh tính, tenant và quyền thao tác
  -> kiểm tra field/operator/sort/expand được phép
  -> giới hạn depth/node/list/range/page
  -> chuẩn hóa giá trị có kiểu và cấu trúc ổn định
  -> kiểm tra ngân sách tổng hợp của use case
  -> dựng SQL do hệ thống kiểm soát, bind giá trị
  -> thực thi với timeout và giới hạn đồng thời
  -> tiêu thụ/đóng kết quả trong giới hạn
  -> ghi nhận số đo và lý do từ chối phù hợp
```

Lỗi đầu vào nên được trả theo một contract rõ, chẳng hạn mã “filter quá phức tạp” hoặc “khoảng thời gian vượt giới hạn”. Không âm thầm cắt một phần cây filter rồi trả dữ liệu như thể yêu cầu đã được thực hiện đầy đủ.

Nếu API có hành vi giảm limit hoặc bỏ một lựa chọn không hợp lệ, hành vi đó phải được thiết kế và diễn đạt rõ. Với điều kiện quyền hoặc filter có thể làm rộng dữ liệu, từ chối thường dễ kiểm chứng hơn một fallback ngầm.

## 17. Kiểm thử tại biên và chứng minh mapper chưa được gọi

Các kiểm tra giới hạn nên có cả giá trị tại ngưỡng và vượt ngưỡng:

| Trường hợp | Kỳ vọng |
|---|---|
| Depth bằng giới hạn | Được xử lý nếu các điều kiện khác hợp lệ |
| Depth lớn hơn một mức | Bị từ chối trước dựng/thực thi SQL |
| Cây nông nhưng rất rộng | Bị chặn bởi tổng node/số con |
| Một list rất dài | Bị chặn bởi số phần tử |
| Nhiều list riêng đều nhỏ nhưng tổng lớn | Bị chặn bởi ngân sách tổng |
| Hàng nghìn ID trùng nhau | Không được vượt giới hạn parse/đầu vào chỉ vì có thể loại trùng |
| Operator không hỗ trợ cho field | Bị từ chối, không bỏ điều kiện |
| Khoảng thời gian thiếu hoặc quá rộng | Đúng hành vi contract |
| Limit/offset âm hoặc quá lớn | Không gửi query ngoài phạm vi |
| Filter quyền không hợp lệ | Không biến thành truy vấn rộng |

Với request bị từ chối ở validator, có thể xác nhận mapper không được gọi. Đây là bằng chứng giới hạn được áp dụng trước khi phát sinh chi phí database.

Kiểm thử parser cũng quan trọng: một validator có giới hạn depth không bù được một parser đệ quy đã gặp lỗi trước khi tạo xong cây.

## 18. Kiểm thử tích hợp với dữ liệu có phân bố xấu

Một bộ dữ liệu nhỏ và đồng đều dễ bỏ qua chi phí. Cần các tình huống như:

- Tenant có số hàng lớn hơn đáng kể các tenant khác.
- Trạng thái rất phổ biến và trạng thái hiếm.
- Cây sâu, cây rất rộng và dữ liệu có chu trình nếu mô hình cho phép xuất hiện lỗi đó.
- Parent có rất nhiều children.
- Sort trên tập dữ liệu lớn trong những lựa chọn được hỗ trợ.
- Query tổng hợp phải xử lý nhiều hàng nhưng trả ít nhóm.

Đối chiếu plan, thời gian, số query, số hàng trung gian phù hợp và bộ nhớ toàn luồng. Một query dưới ngưỡng điểm vẫn cần được xem xét nếu dữ liệu thật làm nó vượt ngân sách.

Với timeout/cancel, xác nhận hành vi ở database, tình trạng transaction và khả năng trả connection về pool. Không chỉ kiểm tra rằng Java nhận một ngoại lệ trong khoảng thời gian mong muốn.

Chạy các kịch bản nặng trong môi trường kiểm thử có kiểm soát, tránh dùng đường phục vụ thật như một nơi thử tải không được chuẩn bị.

## 19. Quan sát bằng chỉ số cấu trúc, không dump toàn bộ filter

Các chỉ số có thể hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Số request bị từ chối theo lý do | Giới hạn nào thường bị chạm |
| Depth, node, tổng giá trị theo phân bố | Hình dạng đầu vào thực tế |
| Statement ID/nhánh query | Nối chi phí với mapper |
| Số query và số hàng trả | Phát hiện N+1 hoặc kết quả quá rộng |
| Độ trễ, timeout, cancel, lỗi | Theo dõi chi phí cuối |
| Thời gian chờ connection/hàng đợi | Tách nghẽn tài nguyên khỏi thời gian SQL |
| Byte phản hồi và bộ nhớ | Phát hiện khuếch đại sau bước database |

Không dùng từng giá trị filter làm nhãn metric vì có thể tạo số lượng nhãn rất lớn và chứa dữ liệu nhạy cảm. Nhóm theo use case, loại filter hoặc khoảng kích thước thường phù hợp hơn.

Giới hạn cần được xem lại khi dữ liệu và chức năng thay đổi. Nới ngưỡng phải đi cùng bằng chứng tải/kế hoạch, không chỉ vì một request cụ thể bị từ chối.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Đã dùng `#{...}` nên query không gây hại | Binding không giới hạn công việc của query hợp lệ |
| Có LIMIT nên chỉ đọc bấy nhiêu hàng | Sort/aggregate/join có thể xử lý nhiều hơn trước LIMIT |
| Giới hạn depth là đủ | Còn độ rộng, số giá trị và số quan hệ |
| Fetch size là trần kết quả | Nó không tự giới hạn tổng số hàng |
| Dùng cursor thì không cần ngân sách | Vẫn giữ tài nguyên và có chi phí xử lý/truyền dữ liệu |
| Chia IN thành nhiều query là hết vấn đề | Cần ngân sách tổng số query và thời gian |
| Timeout nghĩa là database đã dừng ngay | Phụ thuộc driver/database và cơ chế cancel |
| Input sai thì bỏ filter cho dễ dùng | Có thể làm query rộng hơn hoặc mất ràng buộc |
| Query chạy nhanh trên dữ liệu mẫu là đủ | Phân bố và quy mô triển khai có thể khác đáng kể |

## 21. Nguyên tắc áp dụng

Giới hạn từ lúc nhận đầu vào, trước khi dựng SQL và trước khi phát sinh công việc lớn. Kết hợp các trần về cấu trúc, số tham số, phạm vi dữ liệu, hình dạng kết quả và thực thi thay vì đặt toàn bộ kỳ vọng vào một timeout.

Giữ filter có ngôn ngữ hữu hạn, bind giá trị, giữ quyền bắt buộc ngoài phần tùy chọn và từ chối những yêu cầu vượt hợp đồng. Dùng dữ liệu đại diện cùng kế hoạch thực thi để điều chỉnh giới hạn, rồi kiểm chứng cả việc từ chối sớm lẫn việc thu hồi tài nguyên khi một truy vấn bị dừng.