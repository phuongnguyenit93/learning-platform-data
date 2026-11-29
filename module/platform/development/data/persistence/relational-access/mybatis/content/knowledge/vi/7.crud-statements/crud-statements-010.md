# Cấu hình timeout và các thuộc tính thực thi theo statement

## Mục tiêu bài học

Hai câu SQL trong cùng một ứng dụng có thể có yêu cầu thực thi khác nhau. Truy vấn phục vụ màn hình cần phản hồi sớm; tác vụ xuất dữ liệu có thể đọc nhiều dòng; một UPDATE phải hạn chế thời gian chờ và tham gia giao dịch nghiệp vụ. MyBatis cho phép đặt một số thuộc tính trên từng mapped statement thay vì áp một cấu hình giống nhau cho mọi câu lệnh.

Bài thuộc chương **Câu lệnh CRUD** của module **MYBATIS**. Nội dung gắn SQL do lập trình viên chủ động viết với các thuộc tính thực thi JDBC, đồng thời làm rõ quan hệ với Mapper, `SqlSession`, ánh xạ kết quả, giao dịch, cache, batch, kiểm thử và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Cấu hình timeout mặc định và timeout riêng cho một statement.
- Phân biệt statement timeout với pool timeout, timeout mạng và thời hạn giao dịch.
- Chọn `statementType`, `fetchSize`, `resultSetType` đúng ý nghĩa.
- Hiểu phạm vi của `useCache`, `flushCache` và `resultOrdered`.
- Nhận biết thuộc tính nào phù hợp SELECT, thuộc tính nào dành cho thao tác ghi.
- Xác minh cấu hình có hiệu lực bằng metadata và hành vi thực thi.

## 1. Statement là đơn vị cấu hình, không phải toàn bộ request

Một mapped statement có định danh như:

```text
example.OrderMapper.findRecent
```

Nó giữ thông tin về câu SQL, tham số, ánh xạ kết quả và các tùy chọn thực thi liên quan. Mỗi lần gọi, SQL động và tham số có thể tạo một `BoundSql` cụ thể rồi đi qua các thành phần thực thi.

```mermaid
flowchart TD
    A[Thiết lập mặc định trong Configuration] --> M[MappedStatement]
    B[Thuộc tính khai báo riêng trên statement] --> M
    M --> S[Chuẩn bị statement JDBC]
    T[Thời gian giao dịch còn lại nếu có] --> S
    D[Khả năng và cấu hình driver] --> S
    S --> Q[Thực thi và lấy kết quả]
    Q --> R[Ánh xạ đối tượng Java]
```

Timeout trên statement không tự giới hạn toàn bộ những bước như xác thực request, chờ thread, lấy connection, thực hiện nhiều truy vấn, gọi dịch vụ ngoài hoặc chuyển đổi kết quả thành JSON.

Nếu service gọi ba statement, mỗi statement có timeout 5 giây không đồng nghĩa toàn bộ service có thời hạn 5 giây.

## 2. Bắt đầu bằng mặc định toàn cục có chủ đích

Trong `mybatis-config.xml`:

```xml
<settings>
    <setting name="defaultStatementTimeout" value="10"/>
    <setting name="defaultFetchSize" value="100"/>
</settings>
```

`defaultStatementTimeout` được biểu diễn bằng giây. `defaultFetchSize` là số dòng dùng làm chỉ dẫn khi lấy kết quả JDBC, không phải giới hạn số dòng trả về.

Các giá trị 10 và 100 chỉ là ví dụ. Chúng cần được lựa chọn dựa trên chức năng, driver, hệ quản trị và phép đo của ứng dụng.

Cấu hình Java tương ứng:

```java
configuration.setDefaultStatementTimeout(10);
configuration.setDefaultFetchSize(100);
```

Đây là hai cách khai báo cho các hoàn cảnh khác nhau. Không cần đặt cùng một giá trị ở nhiều nơi chỉ để chắc rằng nó được áp dụng; hãy xác định nguồn cấu hình và kiểm tra đối tượng runtime sau khởi tạo.

### Không khai báo timeout có nghĩa gì?

Nếu không có timeout riêng và không có giá trị mặc định được MyBatis áp dụng, hành vi còn phụ thuộc driver, JDBC statement và giới hạn phía cơ sở dữ liệu. Không thể suy rằng không khai báo trong XML thì toàn hệ thống không có bất kỳ giới hạn nào.

Trong ngữ nghĩa `Statement.setQueryTimeout`, giá trị 0 thể hiện không đặt giới hạn timeout truy vấn theo cơ chế JDBC đó. Nó không vô hiệu hóa mọi timeout khác của driver, pool, giao dịch hoặc máy chủ.

Không dùng số âm như một quy ước riêng cho “vô hạn” nếu API/driver không hỗ trợ. Giá trị không hợp lệ có thể bị từ chối trong lúc chuẩn bị statement.

## 3. Đặt timeout riêng cho SELECT, INSERT, UPDATE và DELETE

### 3.1. SELECT cho màn hình

```xml
<select id="findRecent"
        resultMap="orderRowMap"
        timeout="5">
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
</select>
```

Statement này yêu cầu timeout riêng 5 giây thay cho mặc định toàn cục ở đường cấu hình thông thường.

`LIMIT` là cú pháp PostgreSQL được chọn cho ví dụ; các hệ quản trị khác có thể cần cách phân trang khác. `limit` vẫn phải được kiểm tra ở Java, chẳng hạn trong khoảng 1..100. Timeout không thay thế giới hạn số dòng.

### 3.2. UPDATE có điều kiện trạng thái

```xml
<update id="markPaid" timeout="3">
    UPDATE orders
    SET status = 'PAID'
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND status = 'NEW'
</update>
```

Timeout kiểm soát một khía cạnh thực thi; các điều kiện tenant và trạng thái bảo vệ phạm vi cùng quy tắc cập nhật. Không bỏ điều kiện nghiệp vụ chỉ vì câu lệnh đã có timeout ngắn.

### 3.3. INSERT và DELETE

```xml
<insert id="insertAudit" timeout="3">
    INSERT INTO order_audit (order_id, action)
    VALUES (#{orderId}, #{action})
</insert>

<delete id="deleteExpiredTokens" timeout="5">
    DELETE FROM login_tokens
    WHERE expires_at &lt; #{cutoff}
</delete>
```

Trong XML, dấu `<` ở SQL phải được escape thành `&lt;` hoặc được đặt trong CDATA phù hợp. Đây là yêu cầu của XML, không phải một tùy chọn timeout.

Một DELETE có thể tác động nhiều dòng trước khi gặp vấn đề thực thi. Vì vậy, phải quản lý giao dịch và xử lý lỗi đúng; không hiểu timeout như giới hạn số bản ghi được phép thay đổi.

## 4. Statement timeout khác các timeout còn lại

| Cơ chế | Phạm vi chính | Có thể cấu hình bằng timeout trên mapper XML không? |
|---|---|---|
| Thời gian chờ lấy connection từ pool | Đợi nguồn dữ liệu cấp connection | Không |
| Timeout thiết lập kết nối của driver | Kết nối tới máy chủ theo driver | Không |
| Timeout socket/đọc mạng | Chờ giao tiếp mạng theo driver | Không |
| Statement/query timeout JDBC | Thực thi câu lệnh theo hỗ trợ JDBC/driver | Có, MyBatis chuyển yêu cầu phù hợp xuống JDBC |
| Timeout giao dịch | Giới hạn đơn vị giao dịch theo transaction manager | Không chỉ bằng một thuộc tính statement |
| Giới hạn câu lệnh hoặc chờ khóa phía server | Cơ chế của hệ quản trị | Cần cấu hình phía server/session theo sản phẩm |
| Thời hạn request | Ngân sách của toàn bộ request | Không |

Ví dụ, pool đã cạn và ứng dụng chờ 15 giây để lấy connection. Một statement có `timeout="3"` chưa thể bảo đảm request thất bại sau 3 giây, vì câu lệnh JDBC có thể chưa được chuẩn bị hoặc thực thi.

Tương tự, câu SQL có thể đã hoàn tất nhưng ứng dụng còn tốn thời gian ánh xạ, xử lý nghiệp vụ hoặc ghi phản hồi. Đừng sử dụng statement timeout như một bộ hẹn giờ tổng quát cho tất cả mã Java.

### Đơn vị không giống nhau ở mọi lớp

Timeout statement trong MyBatis dùng giây. Pool hoặc driver có thể dùng mili giây hay một đơn vị khác tùy thuộc tính. Không sao chép số 5 từ thuộc tính này sang thuộc tính kia rồi giả định cùng ý nghĩa.

Khi ghi nhận cấu hình, luôn kèm đơn vị và nơi áp dụng, ví dụ “statement timeout 5 giây” hoặc “pool acquisition timeout 2.000 mili giây”.

## 5. Timeout giao dịch có thể làm thời gian hiệu lực ngắn hơn

Giả sử:

```text
Timeout riêng của statement: 10 giây
Thời gian giao dịch còn lại: 2 giây
```

Nếu tích hợp giao dịch cung cấp thời gian còn lại và đường thực thi áp dụng nó cho JDBC statement, giới hạn thực tế có thể bị rút ngắn để phù hợp giao dịch.

Điều này không có nghĩa MyBatis tự tạo một timeout giao dịch 2 giây từ XML. Nó nhận thông tin từ cơ chế giao dịch được sử dụng, nếu cơ chế đó hỗ trợ.

Trong MyBatis–Spring, transaction manager và tài nguyên tham gia giao dịch ảnh hưởng hành vi này. Một khai báo như `@Transactional(timeout = ...)` cần được hiểu trong đúng cấu hình Spring, không phải một timer chắc chắn ngắt mọi dòng mã Java trong phương thức.

Muốn biết timeout của một thao tác, cần xem:

1. Timeout riêng của statement.
2. Giá trị mặc định của `Configuration` khi không có giá trị riêng.
3. Ngữ cảnh và thời gian còn lại của giao dịch nếu được áp dụng.
4. Cấu hình driver và giới hạn server.
5. Thời điểm câu lệnh được chuẩn bị/thực thi, đặc biệt trong batch hoặc tái sử dụng statement.

## 6. Khi timeout xảy ra, ứng dụng phải xử lý gì?

Driver có thể báo lỗi thông qua `SQLException`, trong đó có những trường hợp được biểu diễn bằng `SQLTimeoutException`. MyBatis hoặc Spring có thể bọc/chuyển đổi ngoại lệ theo cơ chế của mình.

Không dựa riêng vào một chuỗi thông báo hoặc mặc định mọi timeout đều có cùng lớp ngoại lệ ở mọi ranh giới.

### 6.1. Không coi timeout là kết quả rỗng

```text
SELECT chạy thành công và không có dòng
```

khác với:

```text
Không hoàn thành được SELECT trong điều kiện thực thi
```

Nếu bắt timeout rồi trả danh sách rỗng, bên gọi có thể tưởng không có dữ liệu và thực hiện quyết định nghiệp vụ sai.

### 6.2. Hoàn tất giao dịch theo trạng thái lỗi

Timeout của một câu lệnh không tự định nghĩa chính sách commit/rollback cho cả nghiệp vụ. Một số hệ quản trị còn đưa giao dịch vào trạng thái cần rollback sau lỗi; chi tiết phụ thuộc lỗi và sản phẩm.

Trong MyBatis thuần, nếu đơn vị công việc không còn hợp lệ, rollback rồi đóng session. Trong Spring, để lỗi đi qua cơ chế quản lý giao dịch theo quy tắc rollback đã cấu hình; tránh nuốt lỗi rồi vô tình tiếp tục commit phần còn lại.

### 6.3. Không thử lại thao tác ghi một cách mù quáng

Với timeout hoặc mất kết nối, ứng dụng cần hiểu loại lỗi và thời điểm phát sinh. Trong những tình huống kết quả chưa xác định, lần ghi có thể đã được xử lý mà phản hồi không về như mong đợi.

Chính sách thử lại phải xét tính lặp an toàn, định danh yêu cầu và trạng thái giao dịch. Tăng timeout hoặc gọi lại ngay không thay thế việc tìm nguyên nhân chậm hay chờ khóa.

## 7. statementType: chọn loại statement JDBC

| Giá trị | Loại JDBC tương ứng | Cách dùng điển hình |
|---|---|---|
| `PREPARED` | `PreparedStatement` | SQL có tham số giá trị, lựa chọn thông thường của MyBatis |
| `STATEMENT` | `Statement` | SQL được thực thi như văn bản theo cơ chế Statement |
| `CALLABLE` | `CallableStatement` | Gọi stored procedure/function theo cấu hình và cú pháp driver hỗ trợ |

Ví dụ khai báo tường minh:

```xml
<select id="findById"
        resultMap="orderRowMap"
        statementType="PREPARED"
        timeout="3">
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</select>
```

`PREPARED` phù hợp với `#{...}` để MyBatis tạo mapping và bind giá trị. Đổi sang `STATEMENT` không phải một cách tối ưu chung và không còn cùng cơ chế gắn tham số như PreparedStatement.

Không chuyển sang `${...}` để khắc phục việc chọn sai statement type. `${...}` chèn văn bản SQL và cần được kiểm soát theo vai trò cấu trúc, không thay thế cơ chế bind dữ liệu.

`CALLABLE` còn liên quan tham số IN/OUT, result set và update count của thủ tục. Chọn CALLABLE không tự ánh xạ mọi kết quả procedure thành một kiểu Java tùy ý.

## 8. fetchSize: chỉ dẫn cách lấy kết quả, không phải phân trang

```xml
<select id="scanOrders"
        resultMap="orderRowMap"
        fetchSize="200"
        resultSetType="FORWARD_ONLY"
        timeout="30">
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
    ORDER BY id
</select>
```

`fetchSize="200"` yêu cầu một kích thước lấy dữ liệu theo khả năng JDBC/driver. Nó không tự thêm:

```sql
LIMIT 200
```

và không bảo đảm bộ nhớ Java chỉ giữ 200 đối tượng.

Nếu phương thức trả `List<OrderRow>`, ứng dụng vẫn có thể gom toàn bộ kết quả vào List, dù driver lấy dữ liệu thành nhiều đợt. Muốn xử lý dữ liệu lớn cần xem cả kiểu trả về, cursor/result handler, vòng đời session và cơ chế lấy dữ liệu của driver.

### Driver quyết định nhiều chi tiết

Một driver có thể yêu cầu cấu hình bổ sung hoặc một chế độ giao dịch phù hợp để lấy dữ liệu dần. Driver khác có thể xử lý fetch size như một gợi ý hoặc có các quy tắc riêng.

Không sao chép các giá trị đặc biệt của một driver sang driver khác. Kiểm tra với phiên bản, cấu hình auto-commit và hệ quản trị thực tế đang dùng.

Thuộc tính `fetchSize` được dùng cho statement trả dữ liệu như SELECT trong cấu hình thông thường. Không thêm tùy ý `fetchSize` vào `<insert>`, `<update>` hoặc `<delete>` nếu phần tử đó không hỗ trợ thuộc tính này trong cấu trúc cấu hình MyBatis.

## 9. resultSetType: khả năng di chuyển trong kết quả JDBC

Các lựa chọn thường gặp gồm:

| Giá trị | Ý nghĩa khái quát |
|---|---|
| `FORWARD_ONLY` | Duyệt tiến qua kết quả |
| `SCROLL_INSENSITIVE` | Kết quả có khả năng cuộn và thường không phản ánh trực tiếp các thay đổi sau đó theo cơ chế hỗ trợ |
| `SCROLL_SENSITIVE` | Kết quả cuộn có cơ chế nhạy với thay đổi theo khả năng driver/hệ quản trị |
| `DEFAULT` | Để đường cấu hình mặc định quyết định thay vì ép một kiểu cụ thể ở đây |

Khả năng cuộn và mức hỗ trợ thực tế phải được xác nhận với driver. Không giả định mọi driver hỗ trợ đầy đủ mọi lựa chọn hoặc cùng hành vi.

`resultSetType` không phải mức cô lập giao dịch. Đổi từ FORWARD_ONLY sang một loại scroll không thay thế `READ_COMMITTED`, `REPEATABLE_READ` hoặc một chính sách khóa.

Nó cũng không đổi List thành cursor ở API Java. Kiểu trả về Mapper và cách tiêu thụ dữ liệu là những quyết định bổ sung.

Chỉ yêu cầu khả năng cuộn khi có nhu cầu thực sự. Những khả năng thêm có thể ảnh hưởng cách driver giữ dữ liệu và tài nguyên.

## 10. useCache và flushCache: hiểu đúng phạm vi cache

### 10.1. SELECT

```xml
<select id="findRecent"
        resultMap="orderRowMap"
        timeout="5"
        useCache="false"
        flushCache="false">
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = #{tenantId}
    ORDER BY created_at DESC, id DESC
    LIMIT #{limit}
</select>
```

Trong cấu hình thông thường, SELECT có mặc định dùng cache cấp hai nếu cơ chế cache tương ứng có thể áp dụng, và không yêu cầu flush cache. Tuy nhiên, có cache liên kết và cache hit thực tế còn phụ thuộc cấu hình cùng ngữ cảnh.

`useCache="false"` không có nghĩa tắt local cache của `SqlSession`. Nó cũng không tắt cache trong service, HTTP hoặc cơ sở dữ liệu.

Nếu nghi ngờ một truy vấn không tới JDBC, cần quan sát ngữ cảnh session và các lớp cache thay vì chỉ nhìn một cờ.

### 10.2. INSERT, UPDATE, DELETE

Các statement ghi thông thường có mặc định yêu cầu làm sạch cache liên quan theo cơ chế MyBatis. Có thể khai báo rõ để người đọc nhận biết:

```xml
<update id="markPaid" timeout="3" flushCache="true">
    UPDATE orders
    SET status = 'PAID'
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND status = 'NEW'
</update>
```

Không tắt `flushCache` chỉ để giảm chi phí mà chưa đánh giá dữ liệu cũ. Cache cấp hai liên quan namespace hoặc cache được chia sẻ qua cấu hình phù hợp; nó không tự biết mọi bảng và mọi nguồn ghi trên toàn hệ thống.

Thời điểm và kết quả quản lý cache còn liên quan session và giao dịch. Không hiểu flush cache như một thao tác commit dữ liệu.

### 10.3. SELECT làm thay đổi dữ liệu

Một số hệ quản trị có câu ghi trả result set, ví dụ `INSERT ... RETURNING`. Với phiên bản MyBatis hỗ trợ cơ chế tương ứng, statement có thể được khai báo theo đường SELECT để ánh xạ kết quả, kèm `affectData` và thiết lập cache phù hợp.

Đây là trường hợp cần thiết kế riêng. Không coi mọi `<select>` đều hoàn toàn không làm thay đổi dữ liệu, cũng không thêm `affectData` vào mọi câu đọc thông thường.

## 11. resultOrdered: tối ưu ánh xạ khi thứ tự đã được bảo đảm

Thuộc tính này hữu ích với nested result mapping, ví dụ một đơn hàng có nhiều dòng chi tiết.

```xml
<select id="findOrdersWithLines"
        resultMap="orderWithLinesMap"
        resultOrdered="true">
    SELECT o.id AS order_id,
           l.id AS line_id,
           l.product_name
    FROM orders o
    LEFT JOIN order_lines l ON l.order_id = o.id
    WHERE o.tenant_id = #{tenantId}
    ORDER BY o.id, l.id
</select>
```

`resultOrdered="true"` thông báo rằng các dòng thuộc cùng kết quả cha được nhóm liên tiếp theo hợp đồng của truy vấn, để MyBatis xử lý nested results theo giả định thích hợp.

Nó không tự thêm ORDER BY và không sắp xếp lại dữ liệu sai thứ tự. Chỉ bật khi SQL thực sự bảo đảm điều kiện cần thiết cho ánh xạ đó.

Nếu dữ liệu của cùng một cha có thể xuất hiện xen kẽ sau các cha khác, bật cờ với giả định sai có thể ảnh hưởng kết quả ánh xạ. Kiểm thử với nhiều cha và nhiều con, không chỉ một đơn hàng.

`resultOrdered` không phải tùy chọn để thay thế phân trang hoặc loại dòng trùng tùy ý.

## 12. Các thuộc tính liên quan khác cần đặt đúng loại statement

| Thuộc tính | Công việc chính | Điều không được suy ra |
|---|---|---|
| `parameterType` | Mô tả kiểu tham số theo cấu hình | Không tự xác thực giới hạn hoặc phân quyền |
| `resultType` / `resultMap` | Chọn cách ánh xạ dữ liệu trả về | Không làm SELECT có đúng một dòng |
| `databaseId` | Chọn biến thể statement theo database id đã cấu hình | Không tự dịch SQL sang mọi hệ quản trị |
| `useGeneratedKeys` | Dùng khả năng lấy khóa của JDBC cho thao tác phù hợp | Không tự tạo chiến lược sinh khóa trong schema |
| `keyProperty`, `keyColumn` | Chỉ nơi nhận khóa và cột liên quan | Không đổi update count thành ID trả về của Mapper |
| `resultSets` | Đặt tên các result set trong tình huống ánh xạ nhiều result set | Không phải số lượng dòng hoặc fetch size |
| `lang` | Chọn language driver cho việc xử lý script | Không tự thay transaction manager hay JDBC driver |

Không phải mọi thuộc tính trong bảng được phép đặt lên mọi phần tử. Cần theo cấu trúc của `<select>`, `<insert>`, `<update>`, `<delete>` và khả năng phiên bản đang sử dụng.

Các tên như `executorType` hoặc `batchSize` không phải thuộc tính tùy ý có thể thêm vào một `<update>` để chuyển riêng câu đó sang batch. Executor được chọn theo cơ chế mở session/template; batch cần được thiết kế ở cấp thực thi phù hợp.

## 13. Ví dụ một Mapper với chính sách statement khác nhau

Giả sử có bảng `orders` chứa `id`, `tenant_id`, `status`, `created_at`. `OrderRow` là JavaBean có thuộc tính `id`, `status`, `createdAt` và getter/setter phù hợp; ví dụ ánh xạ thời gian theo schema đã chọn.

### Interface

```java
package example;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderRow> findRecent(
        @Param("tenantId") long tenantId,
        @Param("limit") int limit
    );

    int markPaid(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

### Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.OrderMapper">
    <resultMap id="orderRowMap" type="example.OrderRow">
        <id property="id" column="id"/>
        <result property="status" column="status"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <select id="findRecent"
            resultMap="orderRowMap"
            statementType="PREPARED"
            timeout="5"
            fetchSize="100"
            resultSetType="FORWARD_ONLY"
            useCache="false"
            flushCache="false">
        SELECT id, status, created_at
        FROM orders
        WHERE tenant_id = #{tenantId}
        ORDER BY created_at DESC, id DESC
        LIMIT #{limit}
    </select>

    <update id="markPaid"
            statementType="PREPARED"
            timeout="3"
            flushCache="true">
        UPDATE orders
        SET status = 'PAID'
        WHERE tenant_id = #{tenantId}
          AND id = #{id}
          AND status = 'NEW'
    </update>
</mapper>
```

Giả sử Mapper đã được đăng ký trong factory và các thư viện tương thích đã có. Service phải kiểm tra quyền tenant, ID và limit trước lời gọi.

Với `markPaid`, count 1 thường là kết quả mong đợi trong executor thông thường. Count 0 có thể do không có bản ghi trong tenant hoặc trạng thái không còn NEW; timeout là một tình huống lỗi khác, không được chuyển thành count 0.

Hai statement cùng namespace vẫn có timeout và chính sách cache khác nhau. Khác biệt đó cần có lý do chức năng, không phải chỉ tăng số ở một nơi để làm lỗi biến mất.

## 14. Xác minh metadata cấu hình đang được dùng

Lấy đúng factory phục vụ Mapper cần kiểm tra:

```java
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.session.Configuration;

Configuration configuration = activeFactory.getConfiguration();
MappedStatement statement = configuration.getMappedStatement(
    "example.OrderMapper.findRecent"
);

System.out.println("resource=" + statement.getResource());
System.out.println("globalTimeout="
    + configuration.getDefaultStatementTimeout());
System.out.println("statementTimeout=" + statement.getTimeout());
System.out.println("globalFetchSize=" + configuration.getDefaultFetchSize());
System.out.println("statementFetchSize=" + statement.getFetchSize());
System.out.println("statementType=" + statement.getStatementType());
System.out.println("resultSetType=" + statement.getResultSetType());
System.out.println("useCache=" + statement.isUseCache());
System.out.println("flushCache=" + statement.isFlushCacheRequired());
System.out.println("resultOrdered=" + statement.isResultOrdered());
```

Đoạn mã giả định `activeFactory` là factory thực sự đang được dùng. Tạo một factory mới từ XML vừa sửa chỉ chứng minh cấu hình mới có thể được dựng, không chứng minh request hiện tại đã dùng nó.

Metadata statement kết hợp cấu hình global giúp giải thích đầu vào của bước thực thi. Nếu giá trị riêng không được đặt, cần xét fallback; nếu có transaction hoặc plugin, cần xem thêm thay đổi tại đường chuẩn bị JDBC.

Không sửa `Configuration` đang được nhiều luồng dùng như một phép thử nhanh. Áp dụng thay đổi qua quy trình khởi tạo hoặc cơ chế reload đã được thiết kế.

### Xác minh SQL và ngữ cảnh

Nếu statement dùng SQL động, lấy `BoundSql` với đúng cấu trúc tham số để biết câu SQL thực tế. Khi chẩn đoán một lần timeout, ghi nhận thêm thời gian chờ pool, thời gian thực thi và trạng thái chờ khóa nếu có bằng chứng phù hợp.

Một phép đo tổng thời gian gọi Mapper chưa đủ phân biệt các phần này. Log cần tránh lộ mật khẩu, token hoặc dữ liệu nhạy cảm trong tham số.

## 15. Lập ngân sách thời gian theo chức năng

Một chức năng có thời hạn request 15 giây có thể dành ngân sách khác nhau cho lấy connection, truy vấn, xử lý kết quả và truyền phản hồi. Không cộng nhiều timeout cấu hình rồi giả định chúng bao phủ toàn bộ thời gian theo đúng một công thức.

Ví dụ tư duy:

| Giai đoạn | Câu hỏi cần trả lời |
|---|---|
| Lấy connection | Có thể chờ bao lâu trước khi báo quá tải? |
| Chờ khóa và chạy SQL | Statement hoặc server có giới hạn nào? |
| Giao tiếp mạng | Nếu máy chủ không trả lời, driver phát hiện theo cơ chế nào? |
| Đọc và ánh xạ kết quả | Có giới hạn số dòng và cách xử lý bộ nhớ không? |
| Thử lại | Có được phép thử lại và còn đủ ngân sách không? |
| Hoàn tất giao dịch | Nếu commit lỗi, ứng dụng báo và xác minh kết quả thế nào? |

Truy vấn xuất dữ liệu, tác vụ nền và request tương tác có thể cần chính sách riêng. Tăng timeout cho một tác vụ dài không phải lý do tăng timeout mặc định cho mọi statement.

Nếu SQL thường xuyên chạm giới hạn, kiểm tra kế hoạch thực thi, lượng dữ liệu, chỉ mục và chờ khóa. Timeout là cơ chế giới hạn, không phải cách tối ưu truy vấn.

## 16. Kiểm thử thuộc tính thực thi

| Điều cần kiểm tra | Bằng chứng phù hợp |
|---|---|
| Statement override mặc định | Metadata của đúng MappedStatement |
| Timeout hoạt động trên driver đang dùng | Phép thử có kiểm soát với câu lệnh/chờ đợi được chuẩn bị riêng |
| Pool timeout khác query timeout | Quan sát từng giai đoạn với ngữ cảnh riêng |
| Rollback sau lỗi | Kết thúc giao dịch rồi đọc lại bằng phiên phù hợp |
| Fetch size có tác động mong muốn | Hành vi driver, bộ nhớ và cách tiêu thụ dữ liệu |
| Result set type được hỗ trợ | Kiểm thử tích hợp với driver/hệ quản trị mục tiêu |
| Cache được dùng hay bỏ qua | Quan sát thực thi JDBC trong ngữ cảnh session/cache xác định |
| resultOrdered đúng | Nhiều đối tượng cha với nhiều con và thứ tự SQL bảo đảm |
| Tích hợp Spring | Kiểm tra trong đúng giao dịch, template và factory được sử dụng |
| Batch | Kiểm tra thời điểm flush, thực thi, nhận lỗi và commit |

Không làm một query tải nặng hoặc giữ khóa trên môi trường dùng chung chỉ để chứng minh timeout. Chọn môi trường thử nghiệm và cách tái hiện có giới hạn, với dọn tài nguyên sau khi lỗi xảy ra.

Đừng viết kiểm thử yêu cầu lỗi xuất hiện chính xác ở mili giây thứ 5.000 khi cấu hình là 5 giây. Thời điểm quan sát còn có độ trễ điều phối, driver và xử lý ngoại lệ. Kiểm tra trong một khoảng phù hợp và xác minh đúng loại hành vi cần bảo vệ.

Mock Mapper không chứng minh JDBC áp dụng query timeout, driver lấy dữ liệu dần hay transaction manager rút ngắn timeout. Những kết luận đó cần kiểm thử tích hợp.

## 17. Tự kiểm tra

1. Statement có timeout 3 giây nhưng chờ pool 15 giây có mâu thuẫn không?
2. `fetchSize="100"` có giới hạn truy vấn trả tối đa 100 dòng không?
3. `useCache="false"` có tắt mọi cache của MyBatis và ứng dụng không?
4. `resultOrdered="true"` có tự thêm ORDER BY cho truy vấn JOIN không?
5. Một transaction còn 2 giây trong khi statement đặt timeout 10 giây có thể chịu giới hạn ngắn hơn không?
6. Có nên thêm `executorType="BATCH"` vào `<update>` để bật batch riêng cho statement không?
7. Timeout sau thao tác ghi có luôn đủ bằng chứng để thử lại vô điều kiện không?

### Gợi ý trả lời

1. Không. Chờ pool và thực thi statement là hai giai đoạn với cơ chế timeout khác nhau.
2. Không. Nó là chỉ dẫn lấy dữ liệu JDBC; giới hạn dòng cần SQL hoặc cơ chế phù hợp khác.
3. Không. Đặc biệt, local cache của session và các lớp cache ngoài MyBatis có phạm vi riêng.
4. Không. SQL phải bảo đảm thứ tự theo điều kiện mà ánh xạ yêu cầu.
5. Có thể, nếu cơ chế giao dịch và đường thực thi cung cấp/áp dụng thời gian còn lại phù hợp.
6. Không. Executor được chọn qua cơ chế session/template, không bằng một thuộc tính tùy ý trên UPDATE.
7. Không. Phải xét loại lỗi, thời điểm, giao dịch và tính lặp an toàn của thao tác.

Một chính sách thực thi rõ ràng kết hợp mặc định toàn cục với ngoại lệ theo statement, rồi được xác nhận trên đúng driver và ngữ cảnh giao dịch. Hiểu phạm vi từng thuộc tính giúp ứng dụng kiểm soát tài nguyên mà vẫn giữ đúng hợp đồng SQL, ánh xạ kết quả và tính nhất quán dữ liệu.