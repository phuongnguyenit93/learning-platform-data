# Giới hạn kích thước collection và số lượng tham số

Một mapper dùng `#{...}` đúng cách vẫn có thể nhận một danh sách quá lớn, tạo hàng chục nghìn placeholder hoặc giữ quá nhiều dữ liệu batch trong bộ nhớ. Khi đó ứng dụng có thể gặp giới hạn JDBC/database, tiêu thụ tài nguyên bất thường hoặc thực hiện nhiều công việc hơn hợp đồng API cho phép.

Giới hạn collection trong MyBatis cần được thiết kế ở cả đầu vào, quá trình tạo SQL và cách thực thi. Không có một con số tối đa đúng cho mọi database, driver, dialect hoặc loại câu lệnh. Điều cần xác định là ngân sách tài nguyên của từng đường truy cập và cách xử lý khi vượt giới hạn đó.

## 1. Phân biệt các loại kích thước

| Đại lượng | Ví dụ | Vì sao cần quan tâm |
|---|---|---|
| Số phần tử request | 1.000 ID người dùng gửi lên | Chi phí parse, validation và xử lý đầu vào |
| Số phần tử khác nhau | 200 ID sau loại trùng | Có thể quyết định số placeholder thực tế |
| Số tham số của statement | Tenant cộng toàn bộ ID và điều kiện khác | Giới hạn database/driver và chi phí binding |
| Độ dài SQL | Chuỗi SQL có nhiều nhóm giá trị hoặc điều kiện | Chi phí tạo, truyền, parse và lập kế hoạch |
| Kích thước giá trị | Một chuỗi hoặc BLOB rất lớn | Bộ nhớ và dung lượng truyền dù chỉ có một tham số |
| Số statement | Nhiều lô sau khi chia nhỏ | Thời gian, transaction, tải kết nối |
| Số hàng kết quả | Một ID có thể dẫn đến nhiều dòng join | Bộ nhớ đọc và ánh xạ kết quả |

Giới hạn `ids.size() <= 200` chỉ giải quyết một phần. Nếu mỗi phần tử chứa 20 field hoặc một chuỗi rất dài, chi phí vẫn có thể lớn. Ngược lại, một collection lớn có thể được bind thành một giá trị mảng đặc thù của database, nhưng số phần tử và byte dữ liệu vẫn cần giới hạn riêng.

## 2. `<foreach>` có thể nhân số placeholder

Ví dụ đọc theo danh sách:

```xml
SELECT id, display_name
FROM app_user
WHERE tenant_id = #{tenantId}
  AND id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Với 3 ID, SQL có hình dạng:

```sql
WHERE tenant_id = ?
  AND id IN (?, ?, ?)
```

Nếu không có tham số khác:

```text
Tổng số vị trí tham số = 1 + số ID
```

Với insert nhiều hàng:

```xml
INSERT INTO user_tag (
    tenant_id,
    user_id,
    tag_code
)
VALUES
<foreach collection="rows" item="row" separator=",">
    (#{row.tenantId}, #{row.userId}, #{row.tagCode})
</foreach>
```

Mỗi hàng tạo 3 vị trí tham số:

```text
Tổng số vị trí tham số = 3 × số hàng
```

Một tên property được tham chiếu nhiều lần có thể tạo nhiều vị trí binding. Không đếm số tên Java khác nhau rồi coi đó là số tham số của statement.

## 3. Tính ngân sách theo statement

Với câu lệnh có số tham số mỗi phần tử cố định, có thể ước lượng:

```text
P = F + N × K
```

Trong đó:

- `P`: tổng số vị trí tham số.
- `F`: số vị trí cố định ngoài collection.
- `N`: số phần tử đưa vào statement.
- `K`: số vị trí tham số cho mỗi phần tử.

Nếu ngân sách an toàn của dự án là `B`, số phần tử tối đa theo tham số là:

```text
Nmax = floor((B - F) / K)
```

Ví dụ minh họa, không phải giới hạn của một sản phẩm database:

```text
B = 1.000 vị trí tham số
F = 8 vị trí cố định
K = 6 vị trí cho mỗi hàng

Nmax = floor((1.000 - 8) / 6) = 165 hàng
```

Nếu API chỉ cho phép 100 hàng mỗi lần thì giới hạn ứng dụng vẫn là 100, không phải 165. Nếu độ dài SQL hoặc kích thước giá trị yêu cầu lô nhỏ hơn thì tiếp tục giảm.

Ngân sách cần có khoảng dư cho các điều kiện hoặc plugin có thể thêm tham số. Nếu `F >= B`, không có chỗ cho collection theo công thức này; phải từ chối cấu hình hoặc thiết kế lại câu lệnh.

Với SQL động có số field thay đổi theo mỗi phần tử, công thức cần dùng trường hợp xấu nhất hoặc tổng số vị trí thực tế của từng phần tử. Không dùng một hệ số trung bình để bảo đảm một giới hạn cứng.

## 4. Không có giới hạn chung cho mọi môi trường

Các giới hạn có thể nằm ở:

- Số tham số của một prepared statement.
- Số phần tử trong một biểu thức `IN`.
- Số hàng của một dạng insert nhiều giá trị.
- Độ dài statement hoặc kích thước gói truyền.
- Giới hạn của driver hoặc chế độ protocol đang dùng.
- Bộ nhớ và thời gian parse/plan trước khi truy vấn thực thi.

Một số giới hạn thay đổi theo phiên bản, driver hoặc cấu hình. Do đó, khi triển khai cần kiểm tra tài liệu và kiểm thử đúng tổ hợp database/driver của dự án. Không lấy một con số được nhớ từ hệ thống khác làm hằng số mặc định cho mọi mapper.

Cũng không đặt giới hạn ứng dụng sát giới hạn kỹ thuật chỉ vì statement vẫn chạy. Ngân sách vận hành thường cần nhỏ hơn để kiểm soát độ trễ, bộ nhớ và tải đồng thời.

## 5. Giới hạn đầu vào trước khi tạo SQL

Ví dụ một API cho phép tối đa 1.000 phần tử thô nhưng chỉ tối đa 200 ID khác nhau cho một truy vấn. Đây là các con số minh họa do ứng dụng lựa chọn.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

public final class IdSelectionLimits {

    public static final int MAX_INPUT_ITEMS = 1_000;
    public static final int MAX_UNIQUE_IDS = 200;

    private IdSelectionLimits() {
    }

    public static List<Long> normalize(List<Long> input) {
        if (input == null || input.isEmpty()) {
            throw new IllegalArgumentException("ids must not be empty");
        }
        if (input.size() > MAX_INPUT_ITEMS) {
            throw new IllegalArgumentException("too many input items");
        }

        Set<Long> uniqueIds = new LinkedHashSet<>();

        for (Long id : input) {
            if (id == null || id <= 0) {
                throw new IllegalArgumentException("invalid id");
            }

            uniqueIds.add(id);

            if (uniqueIds.size() > MAX_UNIQUE_IDS) {
                throw new IllegalArgumentException("too many unique ids");
            }
        }

        return Collections.unmodifiableList(
            new ArrayList<>(uniqueIds)
        );
    }
}
```

Các quyết định trong ví dụ:

- Kiểm tra số phần tử thô trước khi tạo một collection mới.
- Không để một request chứa hàng triệu phần tử trùng lặp vượt qua chỉ vì cuối cùng có ít ID khác nhau.
- Dừng khi vượt số ID khác nhau cho phép.
- Giữ thứ tự gặp đầu tiên, dù truy vấn SQL không mặc nhiên trả theo thứ tự đó.
- Không đưa toàn bộ danh sách vào thông báo lỗi.

Điều kiện ID dương là quy ước minh họa. Nếu miền dữ liệu khác, thay bằng quy tắc phù hợp.

## 6. Chỉ giới hạn trong service vẫn chưa đủ cho request quá lớn

Khi service nhận được một `List`, request thường đã được đọc và deserialize. Nếu payload rất lớn, bộ nhớ có thể đã bị tiêu thụ trước khi `normalize` chạy.

Cần có giới hạn phù hợp ở những lớp trước đó:

```text
Giới hạn kích thước request theo byte
                |
                v
Giới hạn cấu trúc và số phần tử khi đọc đầu vào
                |
                v
Validation miền giá trị và collection ở ứng dụng
                |
                v
Tạo SQL với ngân sách statement
                |
                v
Thực thi có giới hạn thời gian và tài nguyên
```

Với import lớn, có thể cần xử lý theo luồng hoặc một công việc nền thay vì nhận một JSON array khổng lồ trong API đồng bộ. Dù xử lý theo luồng, vẫn phải giới hạn tổng số bản ghi, kích thước từng bản ghi và tổng công việc của job.

Giới hạn ký tự của chuỗi không luôn bằng giới hạn byte UTF-8. Nếu ngân sách gói truyền hoặc file tính theo byte, cần đo và kiểm soát đúng đơn vị.

## 7. Mapper vẫn phải xử lý collection rỗng an toàn

Sau validation, mapper có thể kỳ vọng danh sách không rỗng. Tuy nhiên, với lệnh có ảnh hưởng dữ liệu, nên có hành vi không mở rộng phạm vi nếu có đường gọi bỏ qua service.

Ví dụ đọc theo ID:

```xml
<select id="findByIds" resultMap="userSummaryMap">
    SELECT id, display_name
    FROM app_user
    WHERE tenant_id = #{tenantId}
      AND
      <choose>
          <when test="ids != null and !ids.isEmpty()">
              id IN
              <foreach collection="ids"
                       item="id"
                       open="("
                       separator=","
                       close=")">
                  #{id}
              </foreach>
          </when>
          <otherwise>
              1 = 0
          </otherwise>
      </choose>
</select>
```

`userSummaryMap` là result map của projection được dự án định nghĩa. Interface cần đặt tên tham số rõ bằng `@Param("tenantId")` và `@Param("ids")`.

Nhánh `1 = 0` xử lý danh sách rỗng, không phải giới hạn số phần tử lớn. Giới hạn kích thước phải được kiểm tra trước lúc `<foreach>` tạo SQL, hoặc có một lớp bảo vệ bổ sung phù hợp.

Không dựa vào việc bỏ qua một collection `null` để làm thao tác an toàn. Nếu bỏ `IN` làm truy vấn rộng hơn hoặc lệnh ghi tác động thêm bản ghi, đó là lỗi phạm vi.

## 8. Dùng `BoundSql` để kiểm chứng ngân sách

Với SQL thông thường chỉ có các tham số đầu vào, số `ParameterMapping` giúp kiểm tra số vị trí MyBatis đã tạo:

```java
BoundSql boundSql = mappedStatement.getBoundSql(parameters);
int mappingCount = boundSql.getParameterMappings().size();

if (mappingCount > parameterBudget) {
    throw new IllegalArgumentException("parameter budget exceeded");
}
```

Đây là một đoạn kiểm chứng hoặc lớp phòng vệ, không phải giải pháp duy nhất:

- SQL đã được tạo trước khi đếm; một collection cực lớn có thể đã gây chi phí bộ nhớ.
- Với callable statement và mode `OUT`/`INOUT`, cần hiểu loại mapping và giới hạn tương ứng thay vì coi mọi trường hợp giống một SELECT thông thường.
- Plugin khác có thể sửa SQL hoặc mapping; cần xác định vị trí kiểm tra trong đường thực thi.
- Không tạo lại `BoundSql` nhiều lần trong plugin chỉ để đếm nếu đã có đối tượng của lần thực thi hiện tại.

Không đếm ký tự `?` trong chuỗi để thay cho metadata. Dấu đó có thể nằm trong literal, comment hoặc cú pháp đặc thù của database.

Một lớp kiểm tra quá muộn có thể bảo vệ database khỏi statement vượt ngân sách nhưng chưa bảo vệ ứng dụng khỏi chi phí tạo statement. Vì vậy, giới hạn nguồn collection vẫn là bước chính.

## 9. Chia lô không chỉ là thao tác cắt danh sách

Nếu hợp đồng cho phép nhận nhiều phần tử hơn một statement, có thể chia lô. Kích thước lô phải đáp ứng các giới hạn đồng thời:

```text
Kích thước lô hiệu dụng
    = giá trị nhỏ nhất trong:
      - giới hạn theo tham số
      - giới hạn theo số hàng hoặc biểu thức
      - giới hạn theo byte và bộ nhớ
      - ngân sách độ trễ/transaction của ứng dụng
```

Nhưng còn cần giới hạn tổng số lô. Nếu một request tạo được số lượng truy vấn không giới hạn, việc mỗi truy vấn nhỏ không ngăn được quá tải.

Ví dụ:

```text
Tổng phần tử được nhận: 1.000
Mỗi lô: 100
Số truy vấn tối đa: 10
```

Các con số này là hợp đồng ứng dụng cần được xác định và đo đạc. Không tự tăng vô hạn tổng đầu vào chỉ vì đã có một vòng lặp chia lô.

## 10. Với truy vấn đọc, kết quả chia lô có thể đổi ngữ nghĩa

Truy vấn theo ID đơn giản có thể được chia thành nhiều lần gọi rồi ghép kết quả. Tuy nhiên, cần xem:

- Thứ tự đầu ra được xác định bằng gì?
- Có cần loại trùng kết quả sau join không?
- Nếu mỗi lô có `ORDER BY` và `LIMIT`, ghép lại có còn là top N toàn cục không?
- Tổng count là count theo từng ID hay số thực thể khác nhau?
- Các lô có thể quan sát trạng thái dữ liệu khác nhau khi có thay đổi đồng thời không?

Ví dụ, lấy 10 người dùng mới nhất của mỗi lô rồi nối danh sách không tự tạo thành 10 người dùng mới nhất của toàn bộ tập.

Với tập dữ liệu lớn hoặc yêu cầu sort/group toàn cục, có thể cần bảng tạm, staging table, tham số mảng hoặc cơ chế nhận tập dữ liệu phù hợp với database. Mỗi lựa chọn có yêu cầu riêng về transaction, connection, quyền và dọn dữ liệu.

Không dùng chia lô như một phép biến đổi luôn giữ nguyên mọi truy vấn.

## 11. Nhiều nhóm `IN` trong cùng SQL không giảm tổng số tham số

Một cách biến đổi thường gặp:

```sql
WHERE id IN (?, ?, ?)
   OR id IN (?, ?, ?)
```

Cách này có thể liên quan đến một giới hạn riêng trên số phần tử mỗi biểu thức `IN`, nếu dialect có giới hạn đó. Nhưng tổng số vị trí tham số của statement vẫn là 6.

Do đó, chia một danh sách thành nhiều nhóm `IN` trong **cùng statement** không giải quyết giới hạn tổng tham số hoặc độ dài SQL.

Cũng cần giữ đúng logic khi có điều kiện tenant:

```sql
WHERE tenant_id = ?
  AND (
      id IN (?, ?, ?)
      OR id IN (?, ?, ?)
  )
```

Không làm mất ngoặc rồi để một nhánh `OR` chọn dữ liệu ngoài phạm vi. Với `NOT IN`, phép ghép điều kiện có ngữ nghĩa khác; không đổi `IN` thành `NOT IN` nhưng giữ nguyên cách nối `OR` một cách máy móc.

## 12. Insert nhiều hàng khác với `ExecutorType.BATCH`

Cần phân biệt:

### Một statement có nhiều hàng

```sql
INSERT INTO user_tag (tenant_id, user_id, tag_code)
VALUES (?, ?, ?), (?, ?, ?), (?, ?, ?)
```

Số tham số của chính statement tăng theo số hàng. SQL cũng dài hơn.

### Nhiều lần thêm vào JDBC batch

```text
INSERT INTO user_tag (tenant_id, user_id, tag_code)
VALUES (?, ?, ?)

Bộ giá trị 1
Bộ giá trị 2
Bộ giá trị 3
```

Ở dạng này, mỗi lần binding có hình dạng nhỏ hơn, nhưng driver và MyBatis có thể giữ nhiều giá trị chờ thực thi. Driver cũng có thể có cơ chế viết lại batch theo cấu hình riêng. Phải kiểm tra hành vi thực tế thay vì giả định số placeholder nhìn thấy trong mapper quyết định toàn bộ chi phí.

`flushStatements()` thực thi phần batch đã tích lũy theo cơ chế tương ứng; nó không tự đồng nghĩa commit. Ngược lại, chờ đến cuối một transaction rất lớn mới flush có thể giữ quá nhiều dữ liệu hoặc làm lỗi xuất hiện muộn.

Cần xác định giới hạn số phần tử chờ flush, kích thước byte, thời điểm kiểm tra kết quả và chính sách commit.

## 13. Với lệnh ghi, chia lô phải đi cùng transaction

Giả sử có 10 lô cập nhật và lô thứ 7 thất bại. Hai hợp đồng khác nhau:

| Hợp đồng | Hành vi cần thiết |
|---|---|
| Tất cả hoặc không gì cả | Các lô phải tham gia transaction có thể rollback toàn bộ theo thiết kế |
| Cho phép hoàn tất từng phần | Phải ghi nhận rõ lô đã commit, khả năng chạy lại và cách báo kết quả |

Không để mỗi lô auto-commit rồi ném một exception chung khiến caller tưởng chưa có dữ liệu nào được ghi.

Một transaction rất lớn có thể giữ khóa lâu và tăng chi phí database, dù mỗi lô có ít placeholder. Giới hạn số tham số không thay thế giới hạn tổng thời gian và lượng dữ liệu của transaction.

Nếu xử lý có thể chạy lại, cần kiểm tra tính idempotent hoặc cơ chế tránh ghi trùng. Đây là hợp đồng của luồng nghiệp vụ, không phải điều mà `<foreach>` hoặc batch executor tự bảo đảm.

## 14. Bảo vệ kích thước từng phần tử

Một collection có 20 phần tử vẫn có thể rất lớn nếu mỗi phần tử chứa chuỗi hoặc dữ liệu nhị phân không giới hạn.

Với từng kiểu phần tử, xác định:

- Độ dài chuỗi theo ký tự hoặc byte cần thiết.
- Kích thước JSON hoặc BLOB tối đa.
- Số phần tử của collection lồng nhau.
- Phạm vi số và định dạng giá trị.
- Có cần giữ toàn bộ giá trị trong bộ nhớ cùng lúc không?

Với cấu trúc lồng nhau, cần xét tổng số phần tử chứ không chỉ từng danh sách con. Ví dụ, 100 đơn hàng với 100 dòng hàng mỗi đơn tạo 10.000 dòng, dù cả hai cấp đều có một giới hạn nhìn riêng có vẻ nhỏ.

Một phép ước lượng tổng ngân sách nên tính các tích số hoặc tổng thực tế tương ứng. Dừng sớm khi vượt giới hạn, không tạo toàn bộ danh sách phẳng khổng lồ rồi mới đếm.

## 15. Tín hiệu quan sát nên là số lượng, không phải toàn bộ giá trị

Khi request vượt giới hạn, có thể ghi nhận các trường đã chọn:

```text
operation=user_lookup
inputItemCount=1001
limit=1000
reason=collection_limit_exceeded
```

Không cần log toàn bộ ID, email, JSON hoặc SQL chứa dữ liệu để giải thích một lỗi kích thước. Những dữ liệu đó vừa làm log lớn vừa có thể chứa thông tin nhạy cảm.

Các chỉ số hữu ích có thể gồm:

- Số request bị từ chối do vượt giới hạn.
- Phân bố số phần tử và số lô.
- Số mapping tham số theo nhóm statement đã xác định.
- Thời gian chuẩn bị, thực thi và flush batch.
- Lỗi giới hạn từ database hoặc driver.

Nhãn metrics không nên chứa từng ID hoặc một SQL khác nhau cho mỗi request. Chọn nhãn thao tác cố định để kiểm soát số lượng giá trị nhãn.

## 16. Kiểm thử ở các mốc biên

Với giới hạn ví dụ ở `IdSelectionLimits`, nên kiểm tra:

| Đầu vào | Kỳ vọng |
|---|---|
| `null` | Từ chối trước mapper |
| Danh sách rỗng | Từ chối trước mapper |
| Một ID hợp lệ | Chấp nhận |
| Đúng 200 ID khác nhau | Chấp nhận |
| 201 ID khác nhau | Từ chối |
| Đúng 1.000 phần tử thô nhưng không quá 200 ID khác nhau | Chấp nhận theo chính sách chuẩn hóa |
| 1.001 phần tử thô dù đều giống nhau | Từ chối trước bước loại trùng |
| Có phần tử null hoặc sai miền ID | Từ chối |

Với mapper, kiểm tra số mapping tăng đúng theo công thức. Nếu statement chỉ có một tenant và một placeholder cho mỗi ID:

```java
BoundSql sql = statement.getBoundSql(
    Map.of(
        "tenantId", 10L,
        "ids", validatedIds
    )
);

assertEquals(
    1 + validatedIds.size(),
    sql.getParameterMappings().size()
);
```

Đoạn minh họa dùng `BoundSql` của `org.apache.ibatis.mapping`, `Map` của `java.util` và assertion của framework kiểm thử. `statement` là mapped statement đã được nạp từ cấu hình kiểm thử.

Không assert tên additional parameter nội bộ của từng phần tử nếu mục tiêu chỉ là ngân sách binding. Tập trung vào tổng số, vị trí có ý nghĩa và kết quả thực thi.

## 17. Kiểm thử tích hợp với môi trường mục tiêu

Ngoài validation và `BoundSql`, cần kiểm thử khi có liên quan:

- Statement ở giới hạn đã chọn chạy thành công trên database/driver mục tiêu.
- Vượt giới hạn ứng dụng bị chặn trước khi gửi SQL.
- Kích thước lô thực tế vẫn đúng khi thêm điều kiện hoặc field mới.
- Driver rewrite batch không tạo hành vi vượt ngân sách bất ngờ.
- Lỗi một lô tạo rollback hoặc kết quả từng phần đúng hợp đồng.
- Kết quả đọc sau chia lô giữ đúng thứ tự và ngữ nghĩa mong muốn.
- Dữ liệu lớn theo byte được chặn dù số phần tử nhỏ.
- Nhiều request đồng thời không làm vượt ngân sách tài nguyên đã đo.

Không cần thử vượt giới hạn kỹ thuật lớn nhất của database trong mọi lần build. Bộ kiểm thử nên xác nhận giới hạn ứng dụng đã chọn và các cấu hình thực sự được hỗ trợ.

## 18. Những cách làm cần tránh

| Cách làm | Vấn đề |
|---|---|
| Chỉ giới hạn số ID khác nhau sau khi nhận đầu vào vô hạn | Chi phí parse và loại trùng đã có thể rất lớn |
| Đếm tên property thay vì vị trí binding | Bỏ sót tham số lặp lại |
| Dùng một con số tối đa cho mọi mapper | Không tính số cột, điều kiện và dialect |
| Tách thành nhiều `IN` trong cùng SQL để giảm tổng tham số | Tổng placeholder không giảm |
| Dùng `${ids}` để tránh tạo nhiều placeholder | Tạo rủi ro SQL injection và vẫn có SQL lớn |
| Chia lô vô hạn trong API đồng bộ | Số truy vấn và thời gian vẫn không được giới hạn |
| Flush batch nhưng tưởng đã commit | Nhầm ranh giới thực thi với transaction |
| Mỗi lô auto-commit trong luồng yêu cầu nguyên tử | Có thể lưu dữ liệu từng phần ngoài hợp đồng |
| Chỉ kiểm tra collection, bỏ kích thước từng phần tử | Vẫn có thể vượt ngân sách byte và bộ nhớ |

## 19. Cách chọn giới hạn cho một mapper

Thực hiện theo trình tự:

1. Xác định hợp đồng API và tổng công việc được phép.
2. Xác định số tham số cố định và số tham số trên mỗi phần tử.
3. Đối chiếu giới hạn database/driver và chọn ngân sách có khoảng dư.
4. Kiểm tra độ dài SQL, kích thước giá trị và lượng dữ liệu kết quả.
5. Quyết định từ chối, chia lô hay chuyển sang luồng xử lý khác.
6. Nếu chia lô, xác định ngữ nghĩa kết quả và transaction.
7. Kiểm thử các mốc biên và đo trong điều kiện tương ứng.
8. Giữ hằng số, cấu hình và giả định của giới hạn tại nơi dễ tìm, rồi xem lại khi SQL thay đổi.

Giới hạn collection là một phần của hợp đồng truy cập dữ liệu. Với MyBatis, hãy kiểm soát cả đầu vào lẫn SQL được tạo ra, và coi số tham số, số byte, số truy vấn cùng ranh giới transaction là những ngân sách cần được thiết kế cùng nhau.