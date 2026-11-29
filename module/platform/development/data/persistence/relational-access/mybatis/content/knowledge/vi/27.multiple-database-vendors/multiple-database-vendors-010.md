# Xử lý nhiều result set khi driver và hệ quản trị hỗ trợ

Một lần thực thi JDBC có thể trả về nhiều tập hàng. Ví dụ một stored procedure trả danh sách phòng ban trước, rồi danh sách nhân viên sau. MyBatis có cơ chế ánh xạ các result set đó, nhưng khả năng sử dụng còn phụ thuộc câu lệnh, hệ quản trị và JDBC driver thực tế.

Điều quan trọng là giữ hợp đồng rõ ràng: có bao nhiêu tập hàng, chúng xuất hiện theo thứ tự nào, mỗi tập có cột gì và các tập được trả độc lập hay liên kết thành một đồ thị đối tượng.

## 1. Phân biệt những loại kết quả có thể xuất hiện

| Dạng kết quả | Ý nghĩa | Cách xử lý cần xem xét |
|---|---|---|
| Một `ResultSet` nhiều hàng | Một tập hàng của một truy vấn | `resultType` hoặc `resultMap` thông thường |
| Nhiều `ResultSet` liên tiếp | Một lần thực thi trả nhiều tập hàng | Nhiều result map hoặc cơ chế `resultSets` để liên kết |
| Update count | Số hàng tác động của một lệnh ghi | Không phải một tập hàng để ánh xạ thành entity |
| OUT parameter đơn | Giá trị trả về qua tham số | Mapping tham số `mode=OUT` phù hợp |
| OUT parameter là cursor | Tham số trả một cursor theo driver/vendor | Mapping cursor/OUT tương ứng, không mặc nhiên giống result set liên tiếp |

Không đặt tên `resultSets` cho một OUT parameter rồi coi hai cơ chế là một. Cũng không coi một update count chen giữa các kết quả là một danh sách entity rỗng.

## 2. Hợp đồng ví dụ: phòng ban và nhân viên

Ta dùng hai tập hàng:

```text
Result set 1: phòng ban
    department_id | department_name

Result set 2: nhân viên
    employee_id | employee_name | department_id
```

Cùng dữ liệu đó có thể được biểu diễn theo hai cách ở Java:

- Hai danh sách độc lập: danh sách phòng ban và danh sách nhân viên.
- Một danh sách phòng ban, mỗi phòng ban có collection nhân viên được nối bằng `department_id`.

Hai cách có cấu hình và hình dạng kết quả khác nhau. Cần chọn theo nhu cầu người gọi, không chỉ vì một cách có ít dòng XML hơn.

## 3. Một stored procedure minh họa trên SQL Server

Ví dụ T-SQL:

```sql
CREATE PROCEDURE dbo.load_department_report
    @active BIT
AS
BEGIN
    SET NOCOUNT ON;

    SELECT department_id, department_name
    FROM department
    WHERE is_active = @active
    ORDER BY department_id;

    SELECT e.employee_id, e.employee_name, e.department_id
    FROM employee e
    JOIN department d ON d.department_id = e.department_id
    WHERE d.is_active = @active
    ORDER BY e.department_id, e.employee_id;
END;
```

Procedure luôn phát ra hai SELECT theo thứ tự trên, kể cả khi một tập không có hàng. `SET NOCOUNT ON` giảm các thông báo số hàng không cần thiết trong những procedure có nhiều thao tác.

Đây là cú pháp SQL Server, không phải định nghĩa procedure dùng chung cho PostgreSQL, MySQL và Oracle. Những môi trường đó cần cách viết và hợp đồng trả kết quả riêng.

Việc một procedure chứa nhiều SELECT cũng không có nghĩa mọi driver đều phơi bày kết quả theo đúng cùng một API. Cần kiểm chứng đường JDBC mà ứng dụng đang dùng.

## 4. Cách thứ nhất: ánh xạ thành các danh sách độc lập

Giả sử có hai JavaBean:

```text
DepartmentRow
    Long id
    String name

EmployeeRow
    Long id
    String name
    Long departmentId
```

Các lớp có accessor và constructor phù hợp với ánh xạ của MyBatis. Có thể khai báo:

```xml
<mapper namespace="example.report.DepartmentReportMapper">

    <resultMap id="departmentMap" type="example.report.DepartmentRow">
        <id property="id" column="department_id"/>
        <result property="name" column="department_name"/>
    </resultMap>

    <resultMap id="employeeMap" type="example.report.EmployeeRow">
        <id property="id" column="employee_id"/>
        <result property="name" column="employee_name"/>
        <result property="departmentId" column="department_id"/>
    </resultMap>

    <select id="loadIndependent"
            statementType="CALLABLE"
            resultMap="departmentMap,employeeMap">
        {call dbo.load_department_report(#{active,mode=IN,jdbcType=BIT})}
    </select>

</mapper>
```

Mapper:

```java
public interface DepartmentReportMapper {
    List<?> loadIndependent(@Param("active") boolean active);
}
```

Với hợp đồng hai result set cùng hai result map được xử lý thành công, kết quả cấp ngoài chứa các danh sách tương ứng: phần tử đầu là danh sách `DepartmentRow`, phần tử sau là danh sách `EmployeeRow`.

MyBatis có quy tắc làm gọn khi chỉ có một danh sách kết quả được thu thập. Vì vậy, không giả định mọi lần thực thi, kể cả procedure trả sai số tập hàng, đều có cùng một cấu trúc lồng hai tầng.

Ở tầng persistence, nên kiểm tra hình dạng rồi chuyển sang DTO báo cáo có kiểu rõ ràng, thay vì để service ở nhiều nơi tự dùng `get(0)`/`get(1)` và ép kiểu không kiểm soát.

### 4.1. Một hàm kiểm tra danh sách theo kiểu

```java
public static <T> List<T> requireRows(Object value, Class<T> rowType) {
    if (!(value instanceof List<?>)) {
        throw new IllegalStateException("Kết quả không phải một danh sách");
    }

    List<?> rawRows = (List<?>) value;
    List<T> rows = new ArrayList<>(rawRows.size());
    for (Object rawRow : rawRows) {
        rows.add(rowType.cast(rawRow));
    }
    return rows;
}
```

Sau khi xác nhận số result set theo hợp đồng:

```java
List<?> result = mapper.loadIndependent(true);
if (result.size() != 2) {
    throw new IllegalStateException("Báo cáo phải có hai tập kết quả");
}

List<DepartmentRow> departments =
        requireRows(result.get(0), DepartmentRow.class);
List<EmployeeRow> employees =
        requireRows(result.get(1), EmployeeRow.class);
```

Kiểm tra này bảo vệ phía Java khỏi một hình dạng không mong muốn; nó không thay thế kiểm thử hợp đồng procedure. Hai tập rỗng vẫn cần được trả đúng thứ tự và số lượng theo thiết kế.

## 5. Cách thứ hai: liên kết result set con vào collection

Nếu muốn trả một danh sách phòng ban có nhân viên, dùng một model `Department` có `id`, `name` và `List<EmployeeRow> employees`.

```xml
<resultMap id="departmentWithEmployees" type="example.report.Department">
    <id property="id" column="department_id"/>
    <result property="name" column="department_name"/>

    <collection property="employees"
                ofType="example.report.EmployeeRow"
                resultSet="employees"
                column="department_id"
                foreignColumn="department_id">
        <id property="id" column="employee_id"/>
        <result property="name" column="employee_name"/>
        <result property="departmentId" column="department_id"/>
    </collection>
</resultMap>

<select id="loadDepartments"
        statementType="CALLABLE"
        resultSets="departments,employees"
        resultMap="departmentWithEmployees">
    {call dbo.load_department_report(#{active,mode=IN,jdbcType=BIT})}
</select>
```

Mapper có thể trả:

```java
List<Department> loadDepartments(@Param("active") boolean active);
```

Đây là phương án khác cho cùng procedure, không phải yêu cầu thêm `employeeMap` vào danh sách result map cấp ngoài của statement này.

### 5.1. Ý nghĩa các tên và cột

| Cấu hình | Vai trò |
|---|---|
| `resultSets="departments,employees"` | Đặt các tên logic cho những result set theo thứ tự được trả |
| `resultSet="employees"` trên collection | Cho biết dữ liệu collection lấy từ tập logic thứ hai |
| `column="department_id"` | Khóa ở hàng phòng ban dùng để liên kết |
| `foreignColumn="department_id"` | Khóa ở hàng nhân viên tham chiếu về phòng ban |
| Các `<id>` | Giúp xác định danh tính đối tượng theo mapping |

Tên `employees` là tên logic MyBatis sử dụng, không phải cơ sở dữ liệu bắt buộc đặt tên cho result set đó. Thứ tự thực sự vẫn do procedure và driver cung cấp.

Nếu result set con tham chiếu một phòng ban không có trong tập cha, nó không tự tạo một phòng ban đầy đủ theo ý nghĩa nghiệp vụ. SQL phải bảo đảm quan hệ và phạm vi dữ liệu đúng với hợp đồng mong muốn.

## 6. Khóa liên kết và hình dạng cột phải ổn định

Hai tập cần thống nhất ý nghĩa của `department_id`. Không để tập cha dùng một khóa nghiệp vụ còn tập con trả một mã khác chỉ tình cờ cùng tên cột.

Nên dùng alias cột rõ ràng nếu SELECT thực tế JOIN nhiều bảng. Những tên chung như `id` và `name` ở nhiều nơi có thể khiến mapping khó đọc hoặc trỏ nhầm cột.

Với khóa tổng hợp, phải thiết kế đầy đủ cách liên kết theo khả năng mapping MyBatis đang dùng, không bỏ một thành phần cần thiết rồi coi khóa còn lại là duy nhất.

Nếu procedure thay đổi thứ tự SELECT hoặc thêm một SELECT chẩn đoán ở đầu, các tên logic và danh sách result map có thể bị lệch. Thay đổi hợp đồng result set cần được quản lý như thay đổi một API dữ liệu.

## 7. Update count có thể nằm giữa các tập hàng

Một procedure có thể vừa ghi dữ liệu vừa SELECT. Ở tầng JDBC, chuỗi kết quả có thể chứa các update count xen với result set.

```text
Kết quả 1: update count
Kết quả 2: result set phòng ban
Kết quả 3: update count
Kết quả 4: result set nhân viên
```

JDBC có cơ chế đi qua các kết quả bằng những API như `getResultSet`, `getUpdateCount` và `getMoreResults`. MyBatis có phần xử lý chuỗi kết quả theo khả năng driver hỗ trợ, nhưng điều đó không làm mỗi update count trở thành một result map.

Trong các môi trường như SQL Server, giữ procedure hạn chế những thông báo và kết quả phụ không cần thiết giúp hợp đồng dễ kiểm soát. Dù vậy, vẫn phải kiểm tra với driver và procedure thật, nhất là khi trigger hoặc các thao tác lồng có thể ảnh hưởng chuỗi kết quả.

## 8. Khác biệt quan trọng giữa các hệ quản trị

| Môi trường | Điều cần xác định |
|---|---|
| SQL Server | Procedure có thể trả nhiều tập hàng; chú ý update count, thứ tự SELECT và driver |
| MySQL | Procedure có nhiều SELECT có thể trả nhiều kết quả theo cơ chế Connector/J phù hợp |
| PostgreSQL | Function trả một tập hàng, procedure và cách dùng cursor có các hợp đồng khác nhau; không giả định giống SQL Server |
| Oracle | Nhiều API dùng OUT `REF CURSOR` hoặc cơ chế kết quả riêng theo phiên bản/driver |

Với MySQL, thuộc tính cho phép nhiều câu SQL ghép trong một chuỗi và việc gọi một stored procedure trả nhiều tập hàng là hai vấn đề khác nhau. Không bật một thuộc tính multi-query chỉ vì nhìn thấy hai SELECT trong thân procedure mà chưa xác định driver cần gì.

Với Oracle, OUT cursor thường cần mapping tham số `mode=OUT`, `jdbcType=CURSOR` và result map phù hợp. Đó là một đường cấu hình khác với `resultSets="departments,employees"` của ví dụ các result set nối tiếp.

Để hỗ trợ nhiều vendor, có thể dùng statement theo `databaseId` hoặc một lớp persistence riêng cho các hợp đồng khác biệt. Không ép mọi kiểu cursor và result set vào cùng một đoạn `{call ...}` nếu hình dạng trả về khác nhau.

## 9. Giao dịch và thời điểm đọc dữ liệu

Một lần gọi procedure không tự bảo đảm hai SELECT phản ánh cùng một snapshot trong mọi môi trường. Điều đó còn phụ thuộc transaction, mức cô lập và logic procedure.

Nếu cần phòng ban và nhân viên nhất quán theo một ảnh chụp cụ thể, thiết kế giao dịch và cơ chế đọc của cơ sở dữ liệu theo yêu cầu. Đừng suy ra “một round trip” đồng nghĩa “một snapshot được đóng băng”.

Nếu procedure còn ghi dữ liệu, phải mô tả và điều phối tác động ghi đúng với phiên/giao dịch MyBatis. Một statement khai báo để nhận result set vẫn có thể thay đổi dữ liệu; các phiên bản MyBatis có hỗ trợ metadata như `affectData` cần được sử dụng phù hợp với hợp đồng statement.

Không cache kết quả của một procedure có tác dụng ghi như thể đó là một SELECT thuần. Cache, flush và việc đánh dấu tác động dữ liệu cần được kiểm chứng theo đường gọi thực tế.

## 10. Bộ nhớ và vòng đời tài nguyên

Ánh xạ nhiều result set thành các danh sách thường vẫn giữ toàn bộ những đối tượng đó trong bộ nhớ. Giảm số lần gọi JDBC không tự đồng nghĩa giảm heap.

Với cách liên kết collection, MyBatis còn cần trạng thái để tìm đối tượng cha và gắn các hàng con. Nếu dữ liệu quá lớn, cần cân nhắc giới hạn phạm vi, đọc theo lô hoặc thiết kế một giao diện truy vấn khác.

Không mặc định `Cursor` là một cách trả nhiều danh sách liên tiếp hoặc một giải pháp streaming cho mọi kiểu mapping nhiều result set. Khả năng API và driver cần được xem xét riêng.

Việc tiêu thụ và đóng tài nguyên vẫn cần nằm trong phạm vi phiên/kết nối hợp lệ. Trong Spring, để MyBatis-Spring quản lý phiên theo giao dịch; không giữ lại một đối tượng phụ thuộc ResultSet đã đóng để dùng về sau.

## 11. Khi nào nên dùng nhiều result set?

Cách này có thể hữu ích khi các tập dữ liệu liên quan cần được lấy trong một lời gọi, procedure là hợp đồng dữ liệu sẵn có hoặc muốn tránh lặp dữ liệu cha qua một JOIN lớn.

Tuy nhiên, nó tạo sự phụ thuộc vào thứ tự tập kết quả, driver và logic procedure. Với hai truy vấn độc lập nhỏ hoặc dữ liệu cần phân trang riêng, hai Mapper rõ ràng có thể dễ bảo trì hơn một API nhiều tầng khó hiểu.

Nếu chọn dùng, nên đóng gói kết quả thành DTO báo cáo hoặc model có quan hệ rõ ràng ở ranh giới persistence. Không để cấu trúc `List<?>` lồng lan rộng sang nhiều tầng nghiệp vụ.

## 12. Kiểm chứng hợp đồng trên môi trường đại diện

| Kịch bản | Điều cần xác nhận |
|---|---|
| Hai tập đều có dữ liệu | Đúng thứ tự, kiểu đối tượng và cột ánh xạ |
| Tập đầu rỗng, tập sau có hàng | Hình dạng kết quả và ý nghĩa quan hệ vẫn đúng |
| Tập con rỗng | Phòng ban vẫn được trả theo hợp đồng, collection có trạng thái mong muốn |
| Có update count xen giữa | Driver/MyBatis đi tới đúng các tập hàng |
| Procedure thêm hoặc mất một SELECT | Phát hiện thay đổi hợp đồng thay vì trả sai dữ liệu âm thầm |
| Khóa con không khớp cha | SQL/mapping xử lý theo thiết kế, không gắn nhầm |
| Hai vendor khác nhau | Đúng cơ chế result set/cursor của từng đường thực thi |
| Tập dữ liệu lớn | Heap, thời gian giữ kết nối và tổng thời gian đáp ứng phù hợp |

Kiểm thử cần đi qua procedure, JDBC driver và Mapper thật. Mock Mapper trả sẵn hai danh sách chỉ kiểm tra tầng sử dụng dữ liệu, không xác nhận cách driver phơi bày nhiều result set.

Nếu môi trường kiểm thử dùng cơ sở dữ liệu khác môi trường triển khai, một bài thử thành công chưa chứng minh hỗ trợ procedure, OUT cursor hoặc chuỗi update count giống nhau.

## 13. Nguyên tắc triển khai

Xác định trước số lượng, thứ tự và schema của các tập hàng, rồi chọn ánh xạ độc lập hoặc liên kết collection phù hợp. Giữ tên logic `resultSets` khớp hợp đồng procedure và phân biệt chúng với OUT cursor cùng update count.

Cuối cùng, kiểm chứng trên driver và hệ quản trị mục tiêu, đồng thời đo bộ nhớ cùng vòng đời giao dịch. MyBatis có thể ánh xạ nhiều kết quả trong một lần thực thi, nhưng hợp đồng trả dữ liệu cần được thiết kế và duy trì rõ ràng.
