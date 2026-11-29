# Giữ danh tính của đối tượng cha khi nhiều hàng cùng tham chiếu

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ kết quả về Java. Khi một đối tượng cha có nhiều đối tượng con, truy vấn join thường lặp lại dữ liệu cha trên nhiều hàng. Kết quả Java cần giữ được danh tính của cha: các hàng cùng mô tả một phòng ban phải đóng góp vào cùng một đối tượng phòng ban trong đồ thị kết quả, còn hai phòng ban khác nhau phải được phân biệt dù tên hiển thị giống nhau.

Bài học thuộc chương **Quan hệ dữ liệu**, tập trung vào định danh cha, cách ghép các hàng qua `resultMap` và giới hạn của khái niệm “cùng đối tượng”. Nội dung liên quan đến Mapper, SqlSession, collection, khóa ghép, thứ tự kết quả và kiểm thử, đồng thời giúp tránh nhầm lẫn với cache hoặc quy tắc bằng nhau của Java.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt một hàng SQL với một đối tượng cha trong kết quả Java.
- Chọn bộ thuộc tính nhận diện cha ổn định và đủ duy nhất.
- Dùng `<id>` và `collection` để ghép nhiều hàng vào một cha.
- Giữ hai cha khác nhau khi có dữ liệu mô tả giống nhau.
- Nhận biết khóa quá hẹp, khóa thay đổi theo hàng và thiếu cột định danh.
- Phân biệt danh tính trong một đồ thị kết quả với tham chiếu Java và cache của session.

## 2. Vấn đề xuất hiện từ quan hệ một–nhiều

Giả sử một phòng ban có hai nhân viên:

```text
Department 10
    Employee 101
    Employee 102
```

SQL join có thể trả:

```text
department_id    department_name    employee_id
10               Khối kỹ thuật      101
10               Khối kỹ thuật      102
```

Nếu tạo một `DepartmentView` mới cho mọi hàng, kết quả sẽ thành:

```text
Department 10 → [Employee 101]
Department 10 → [Employee 102]
```

Trong khi hợp đồng đọc mong muốn:

```text
Department 10 → [Employee 101, Employee 102]
```

Hai hàng không đại diện cho hai phòng ban. Chúng là hai lần xuất hiện của cùng danh tính phòng ban trong một kết quả join.

Cũng cần xử lý chiều ngược lại: hai phòng ban có cùng tên không phải cùng một phòng ban. Không được dùng tên để gộp chỉ vì dữ liệu nhìn giống nhau.

## 3. Danh tính khác với dữ liệu mô tả

Một đối tượng thường có:

| Nhóm thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| Định danh | `departmentId` | Phân biệt phòng ban này với phòng ban khác |
| Mô tả | `name`, `code` theo mô hình cụ thể | Cung cấp thông tin về phòng ban |
| Quan hệ | `employees` | Chứa những đối tượng liên quan |

Một thuộc tính mô tả có thể có ràng buộc duy nhất trong schema và được chọn làm định danh trong một thiết kế phù hợp. Tuy nhiên, không suy ra tính định danh chỉ từ việc một field hiện đang không trùng trong bộ dữ liệu thử.

Với bảng có khóa chính số ổn định, cột khóa chính thường là lựa chọn rõ ràng để nhận diện đối tượng đọc.

Trong `resultMap`:

```xml
<id property="id" column="department_id" />
```

vừa gán giá trị vào thuộc tính, vừa công bố thành phần nhận diện đối tượng cho quá trình xử lý kết quả lồng nhau.

Các trường mô tả dùng `<result>`:

```xml
<result property="code" column="department_code" />
<result property="name" column="department_name" />
```

## 4. Schema và bộ dữ liệu minh họa

```sql
CREATE TABLE department (
    id BIGINT PRIMARY KEY,
    department_code VARCHAR(40) NOT NULL UNIQUE,
    department_name VARCHAR(120) NOT NULL
);

CREATE TABLE employee (
    id BIGINT PRIMARY KEY,
    department_id BIGINT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    job_title VARCHAR(80) NOT NULL,
    FOREIGN KEY (department_id) REFERENCES department(id)
);
```

Dữ liệu:

```sql
INSERT INTO department (id, department_code, department_name)
VALUES (10, 'DEV', 'Khối kỹ thuật');

INSERT INTO department (id, department_code, department_name)
VALUES (20, 'QA', 'Khối kỹ thuật');

INSERT INTO department (id, department_code, department_name)
VALUES (30, 'RND', 'Nghiên cứu');

INSERT INTO employee (id, department_id, full_name, job_title)
VALUES (101, 10, 'Nguyễn An', 'Engineer');

INSERT INTO employee (id, department_id, full_name, job_title)
VALUES (102, 10, 'Nguyễn An', 'Tech Lead');

INSERT INTO employee (id, department_id, full_name, job_title)
VALUES (201, 20, 'Trần Bình', 'Tester');
```

Bộ dữ liệu này có ba đặc điểm quan trọng:

1. Hai phòng ban khác id nhưng cùng tên.
2. Hai nhân viên khác id nhưng cùng tên trong một phòng ban.
3. Một phòng ban không có nhân viên.

Các tình huống này làm lộ những giả định sai mà một bộ dữ liệu “mỗi cha một con, tên đều khác nhau” khó phát hiện.

## 5. Mô hình Java cho một đồ thị phòng ban

### 5.1. Nhân viên

```java
package com.example.department;

public class EmployeeView {
    private Long id;
    private String fullName;
    private String jobTitle;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getJobTitle() {
        return jobTitle;
    }

    public void setJobTitle(String jobTitle) {
        this.jobTitle = jobTitle;
    }
}
```

### 5.2. Phòng ban

```java
package com.example.department;

import java.util.ArrayList;
import java.util.List;

public class DepartmentView {
    private Long id;
    private String code;
    private String name;
    private List<EmployeeView> employees = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public List<EmployeeView> getEmployees() {
        return employees;
    }

    public void setEmployees(List<EmployeeView> employees) {
        this.employees = employees;
    }
}
```

Collection rỗng thể hiện một phòng ban có tồn tại nhưng chưa có nhân viên trong kết quả. Điều này khác với không tìm thấy phòng ban.

## 6. Mapper giữ một đối tượng cha cho cùng định danh

### 6.1. Interface

```java
package com.example.department;

import java.util.List;

public interface DepartmentMapper {
    List<DepartmentView> findAllWithEmployees();
}
```

### 6.2. XML đầy đủ

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.department.DepartmentMapper">

    <resultMap id="departmentWithEmployeesMap"
               type="com.example.department.DepartmentView"
               autoMapping="false">
        <id property="id" column="department_id" />
        <result property="code" column="department_code" />
        <result property="name" column="department_name" />

        <collection property="employees"
                    ofType="com.example.department.EmployeeView"
                    notNullColumn="employee_id">
            <id property="id" column="employee_id" />
            <result property="fullName" column="employee_full_name" />
            <result property="jobTitle" column="employee_job_title" />
        </collection>
    </resultMap>

    <select id="findAllWithEmployees"
            resultMap="departmentWithEmployeesMap">
        SELECT
            d.id AS department_id,
            d.department_code AS department_code,
            d.department_name AS department_name,
            e.id AS employee_id,
            e.full_name AS employee_full_name,
            e.job_title AS employee_job_title
        FROM department d
        LEFT JOIN employee e
            ON e.department_id = d.id
        ORDER BY
            d.id,
            e.id
    </select>

</mapper>
```

### 6.3. Theo dõi từng hàng

SQL trả:

```text
department_id  employee_id
10             101
10             102
20             201
30             NULL
```

Quá trình ghép về mặt ý nghĩa:

| Hàng | Cha | Xử lý mong đợi |
| --- | --- | --- |
| 1 | 10 | Tạo phòng ban 10, thêm nhân viên 101 |
| 2 | 10 | Nhận diện lại phòng ban 10, thêm nhân viên 102 vào collection của nó |
| 3 | 20 | Tạo phòng ban 20 dù tên giống phòng ban 10 |
| 4 | 30 | Tạo phòng ban 30, không thêm nhân viên giả từ các cột NULL |

Kết quả có ba cha, không phải bốn cha theo số hàng SQL và cũng không phải hai cha theo số tên khác nhau.

`notNullColumn="employee_id"` công bố điều kiện hiện diện của phần tử con. `<id>` bên trong collection giúp nhận diện nhân viên, độc lập với định danh của phòng ban.

## 7. Những điều cần ổn định trên các hàng cùng cha

### 7.1. Bộ giá trị định danh không được thay đổi

Hai hàng của phòng ban `10` phải mang cùng khóa nhận diện cha. Không dùng số thứ tự hàng, id nhân viên hoặc một biểu thức thay đổi theo nhân viên làm thành phần định danh phòng ban.

Nếu đưa giá trị thay đổi theo hàng con vào khóa cha, một phòng ban có thể bị tách thành nhiều đối tượng.

### 7.2. Dữ liệu đơn trị của cha phải nhất quán

Các hàng cùng `department_id` cần thống nhất về `department_code`, `department_name` theo mô hình đọc này.

Nếu một cột được đặt vào thuộc tính scalar của cha nhưng thay đổi theo từng nhân viên, hợp đồng chưa nói rõ cha nên mang giá trị nào. Không dựa vào việc hàng đầu tiên hoặc hàng cuối được xử lý để quyết định nghiệp vụ.

Hãy đưa dữ liệu thay đổi theo nhân viên vào `EmployeeView`, hoặc tính một giá trị tổng hợp có ý nghĩa cho cả phòng ban.

### 7.3. Cột nhận diện phải được trả về

Một `<id column="department_id">` trong XML không tự thêm `department_id` vào câu `SELECT`. Nếu bỏ cột hoặc đổi alias mà không cập nhật ánh xạ, thông tin ghép cha sẽ không còn đúng hợp đồng.

Cần kiểm tra đồng thời SQL, nhãn kết quả và resultMap. Chỉ nhìn thấy một thẻ `<id>` chưa đủ để kết luận danh tính đã được bảo toàn.

## 8. Khóa quá hẹp và khóa quá rộng

### 8.1. Quá hẹp: dùng tên phòng ban

Nếu chỉ nhận diện cha bằng `department_name`, hai phòng ban `10`, `20` cùng tên có thể bị gộp sai trong ánh xạ lồng nhau.

Một kiểm thử chỉ có các tên khác nhau sẽ không phát hiện vấn đề này.

### 8.2. Quá hẹp: thiếu tenant

Nếu hệ thống dùng định danh `(tenant_id, department_id)`, `department_id` một mình không đủ khi nhiều tenant có thể dùng cùng giá trị.

Khai báo cần thể hiện đầy đủ:

```xml
<resultMap id="tenantDepartmentMap"
           type="com.example.department.TenantDepartmentView"
           autoMapping="false">
    <id property="tenantId" column="tenant_id" />
    <id property="id" column="department_id" />
    <result property="name" column="department_name" />
</resultMap>
```

Ví dụ mở rộng giả định lớp Java và SQL có những thành phần tương ứng. Bộ dữ liệu thử nên có hai tenant cùng dùng một `department_id`.

### 8.3. Quá rộng: thêm thông tin của con vào danh tính cha

Một phòng ban có hai nhân viên. Nếu định danh cha phụ thuộc cả `employee_id`, hai hàng cùng phòng ban sẽ có hai khóa khác nhau và không còn được nhận diện là cùng cha theo hợp đồng đã khai báo.

Chọn bộ giá trị đủ phân biệt phòng ban, không phải bộ giá trị phân biệt mọi hàng SQL.

### 8.4. Đánh dấu mọi thuộc tính là id

Điều này không tạo thêm bảo đảm một cách tự động. Nó có thể làm danh tính phụ thuộc vào các trường mô tả không cần thiết hoặc các biểu thức thay đổi theo hàng.

Với mô hình trong bài, `department_id` là đủ. `code`, `name` tiếp tục được ánh xạ như dữ liệu mô tả.

## 9. Khi con cũng lặp do những join khác

Giả sử truy vấn còn join kỹ năng nhân viên:

```text
department_id  employee_id  skill_id
10             101          7
10             101          8
10             102          9
```

Dữ liệu phòng ban và nhân viên đều có thể lặp. Nếu đồ thị chỉ cần một collection nhân viên, `<id column="employee_id">` giúp nhận biết hai hàng đầu cùng mô tả nhân viên `101` trong phòng ban `10`.

Nếu cần cả kỹ năng, hãy thiết kế thêm collection ở đúng tầng và định danh cho từng kỹ năng. Không dùng `skill_id` làm khóa nhân viên, vì điều đó biến một nhân viên có hai kỹ năng thành hai phần tử nhân viên.

Kết quả lồng nhau có nhiều phạm vi nhận diện:

```text
Phòng ban
    → Nhân viên trong ngữ cảnh phòng ban
        → Kỹ năng trong ngữ cảnh nhân viên
```

Khóa đúng ở cha chưa thay cho khóa đúng ở con. Ngược lại, định danh con đúng không sửa được việc hai phòng ban bị gộp thành một cha.

## 10. Thứ tự hàng và resultOrdered

Một `ORDER BY d.id, e.id` làm các hàng cùng cha nằm liên tiếp và giúp thứ tự collection dễ hiểu.

MyBatis có thể xử lý nested results theo cơ chế nhận diện của nó, nhưng nếu bật `resultOrdered="true"`, người viết cung cấp thêm một cam kết: khi chuyển sang cha mới, sẽ không còn hàng của cha trước đó xuất hiện ở phía sau.

Dữ liệu sau vi phạm cam kết đó:

```text
department_id  employee_id
10             101
20             201
10             102
```

Không bật `resultOrdered` chỉ để hy vọng MyBatis tự sắp xếp. Thuộc tính này không thêm `ORDER BY`, không sửa khóa sai và không tạo một thứ tự bảo đảm ở cơ sở dữ liệu.

Nếu định danh cha có nhiều thành phần, thứ tự phải giữ đúng nhóm theo toàn bộ khóa. Với dữ liệu trang hoặc nguồn truy vấn thay đổi, cần bảo vệ cam kết này trong SQL và kiểm thử tương ứng.

## 11. Phân biệt danh tính trong kết quả, tham chiếu Java và cache

Có ba khái niệm dễ bị trộn:

| Khái niệm | Câu hỏi |
| --- | --- |
| Danh tính dữ liệu | Đây có phải cùng một phòng ban theo khóa nghiệp vụ/schema không? |
| Tham chiếu Java | Hai biến có trỏ đến cùng instance không? |
| Kết quả được cache | Một lần gọi có tái sử dụng kết quả đã có theo cơ chế session/cache không? |

ResultMap lồng nhau dùng nhận diện để dựng đúng đồ thị trong quá trình xử lý kết quả. Điều đó không tạo cam kết rằng mọi truy vấn trong toàn ứng dụng trả cùng một instance Java cho cùng `department_id`.

Hai phương thức khác nhau có thể trả hai DTO khác nhau cho cùng phòng ban. Hai SqlSession khác nhau cũng không có một identity map toàn cục chỉ nhờ khai báo `<id>`.

Cache cấp session có thể làm một số lần gọi tái sử dụng kết quả trong điều kiện phù hợp, nhưng không nên dùng điều đó làm nền tảng để giải thích cách ghép các hàng join. Hợp đồng định danh của resultMap và khóa cache truy vấn giải quyết những vấn đề khác nhau.

### 11.1. equals và hashCode vẫn thuộc mô hình Java

Một JavaBean không tự có `equals`/`hashCode` theo id chỉ vì XML khai báo `<id>`. Đổi collection kết quả sang Set cũng không tự áp dụng quy tắc nhận diện của MyBatis cho Java Set.

Nếu ứng dụng cần so sánh hai đối tượng theo định danh, hãy thiết kế phép so sánh phù hợp. Nếu chỉ kiểm tra dữ liệu trả về, so sánh id và các thuộc tính cần thiết thường rõ hơn việc đòi các truy vấn khác nhau luôn trả cùng tham chiếu.

## 12. Khi chọn tự ghép ở lớp Java

Một thiết kế khác có thể trả DTO phẳng rồi tự dựng đồ thị. Khi đó, lớp ghép cần một cấu trúc tìm cha theo khóa ổn định, thay vì tạo cha mới ở mọi hàng.

Ví dụ khái quát dưới đây giả định `DepartmentEmployeeRow` là DTO phẳng đã được ánh xạ với các getter tương ứng:

```java
java.util.Map<Long, DepartmentView> parents =
    new java.util.LinkedHashMap<>();

java.util.Map<Long, java.util.Set<Long>> employeeIdsByDepartment =
    new java.util.HashMap<>();

for (DepartmentEmployeeRow row : rows) {
    DepartmentView department = parents.computeIfAbsent(
        row.getDepartmentId(),
        id -> {
            DepartmentView value = new DepartmentView();
            value.setId(id);
            value.setCode(row.getDepartmentCode());
            value.setName(row.getDepartmentName());
            return value;
        }
    );

    if (row.getEmployeeId() != null) {
        java.util.Set<Long> seen = employeeIdsByDepartment.computeIfAbsent(
            department.getId(),
            id -> new java.util.HashSet<>()
        );

        if (seen.add(row.getEmployeeId())) {
            EmployeeView employee = new EmployeeView();
            employee.setId(row.getEmployeeId());
            employee.setFullName(row.getEmployeeFullName());
            employee.setJobTitle(row.getEmployeeJobTitle());
            department.getEmployees().add(employee);
        }
    }
}

java.util.List<DepartmentView> result =
    new java.util.ArrayList<>(parents.values());
```

Đây là phương án kiến trúc thay thế, không phải bước bắt buộc phải chạy thêm sau resultMap đã dựng đầy đủ đồ thị.

Các trách nhiệm giống với bài toán nested results:

- Khóa cha đủ duy nhất và ổn định.
- Phần tử con không bị thêm lặp do nhiều hàng.
- `NULL` phía con không tạo đối tượng giả.
- Dữ liệu mô tả cùng cha phải nhất quán.

Nếu dùng khóa ghép, nên có một kiểu khóa ổn định biểu diễn đầy đủ các thành phần. Tránh dùng toàn bộ DTO có các thuộc tính biến đổi làm khóa Map.

Đừng vừa ghép bằng resultMap vừa ghép lại một lần nữa theo tên ở lớp dịch vụ. Điều đó có thể phá ranh giới danh tính mà tầng ánh xạ đã dựng đúng.

## 13. Danh tính đúng không khôi phục dữ liệu bị SQL bỏ qua

### 13.1. Phân trang hàng join

Giới hạn hai hàng SQL có thể chỉ lấy hai nhân viên của phòng ban `10`, chưa tạo được một trang gồm hai phòng ban. Một cha ở ranh giới còn có thể thiếu phần tử con.

Nếu mục tiêu là phân trang phòng ban, cần chọn tập cha của trang ở đúng tầng rồi lấy đủ dữ liệu con cho những cha đó. Khóa nhận diện không tự đọc bổ sung những hàng bị cắt.

### 13.2. Lọc nhân viên nhưng kỳ vọng toàn bộ nhân viên

Nếu điều kiện `WHERE` trên nhân viên chỉ giữ `job_title = 'Engineer'`, collection kết quả có thể chỉ còn những người phù hợp. Phòng ban vẫn được nhận diện đúng nhưng tập con đã bị lọc theo SQL.

Phân biệt:

```text
Chọn phòng ban có nhân viên Engineer, lấy toàn bộ nhân viên
Chọn phòng ban và chỉ trả các nhân viên Engineer
```

Hợp đồng thứ nhất có thể cần tách điều kiện chọn cha, chẳng hạn bằng `EXISTS`, khỏi nhánh lấy toàn bộ con.

### 13.3. Chi phí join vẫn tồn tại

Dù kết quả cuối chỉ có một cha cho mỗi id, cơ sở dữ liệu vẫn phải xử lý các hàng join. Khi nhiều collection làm số hàng tăng lớn, cần đánh giá cách truy vấn, không chỉ nhìn số đối tượng Java cuối cùng.

## 14. Kiểm chứng danh tính cha bằng dữ liệu phân biệt được

Các đoạn mã dưới đây là hướng dẫn thực hành, giả định dữ liệu và framework kiểm thử đã được chuẩn bị. SQL có thứ tự theo id.

```java
List<DepartmentView> departments = mapper.findAllWithEmployees();

assertEquals(3, departments.size());

DepartmentView development = departments.get(0);
assertEquals(Long.valueOf(10L), development.getId());
assertEquals("DEV", development.getCode());
assertEquals("Khối kỹ thuật", development.getName());
assertEquals(2, development.getEmployees().size());
assertEquals(Long.valueOf(101L), development.getEmployees().get(0).getId());
assertEquals(Long.valueOf(102L), development.getEmployees().get(1).getId());
assertEquals("Engineer", development.getEmployees().get(0).getJobTitle());
assertEquals("Tech Lead", development.getEmployees().get(1).getJobTitle());

DepartmentView quality = departments.get(1);
assertEquals(Long.valueOf(20L), quality.getId());
assertEquals("QA", quality.getCode());
assertEquals("Khối kỹ thuật", quality.getName());
assertEquals(1, quality.getEmployees().size());
assertEquals(Long.valueOf(201L), quality.getEmployees().get(0).getId());

DepartmentView research = departments.get(2);
assertEquals(Long.valueOf(30L), research.getId());
assertNotNull(research.getEmployees());
assertTrue(research.getEmployees().isEmpty());
```

Kiểm tra tính duy nhất của cha có thể bổ sung bằng tập id:

```java
java.util.Set<Long> ids = departments.stream()
    .map(DepartmentView::getId)
    .collect(java.util.stream.Collectors.toSet());

assertEquals(java.util.Set.of(10L, 20L, 30L), ids);
assertEquals(ids.size(), departments.size());
```

Hai phép kiểm tra cuối cùng có mục đích riêng: tập id xác nhận đúng danh tính, còn kích thước danh sách so với tập giúp phát hiện cùng một id bị trả thành nhiều phần tử cha.

Không chỉ chuyển kết quả sang Set rồi kiểm tra Set đúng ba phần tử; thao tác đó có thể che một danh sách cha bị lặp nếu quy tắc bằng nhau ở Java đã loại chúng.

## 15. Quy trình chẩn đoán khi cha bị tách hoặc gộp

1. Quan sát SQL thực sự trả những hàng nào, chưa kết luận từ DTO cuối.
2. Kiểm tra nhãn định danh có duy nhất giữa cha và con không.
3. Viết bộ giá trị `<id>` của cha cho từng hàng.
4. Tìm cùng cha nhưng khóa thay đổi, hoặc khác cha nhưng khóa giống nhau.
5. Đối chiếu các thuộc tính scalar của cha qua những hàng cùng khóa.
6. Kiểm tra định danh con, `NULL` và `notNullColumn`.
7. Nếu dùng `resultOrdered`, xác nhận các hàng thực sự nằm đúng nhóm.
8. Kiểm tra lọc và phân trang có làm thiếu hàng hay không.

Cách kiểm tra này giúp xác định đúng tầng cần sửa. Không thêm `DISTINCT`, đổi sang Set hoặc bật cache như phản xạ đầu tiên khi chưa hiểu lỗi đến từ SQL hay nhận diện đối tượng.

## 16. Bài tập thực hành

### Bài tập 1: theo dõi danh tính qua hàng SQL

Vẽ đồ thị sau từng hàng của bộ dữ liệu trong bài. Xác định bước nào tạo cha mới và bước nào chỉ thêm con vào cha đã có.

### Bài tập 2: cùng tên, khác cha

Dùng hai phòng ban có cùng tên. So sánh một map nhận diện theo `department_id` với một map nhận diện theo tên. Chọn các kỳ vọng giúp phát hiện việc gộp sai mà không phụ thuộc vào thông báo lỗi của framework.

### Bài tập 3: khóa theo tenant

Thiết kế một khóa `(tenantId, departmentId)`. Viết các `<id>` tương ứng và một bộ dữ liệu có cùng `departmentId` ở hai tenant. Giải thích vì sao chọn một thành phần sẽ làm hợp đồng thiếu thông tin.

### Bài tập 4: kết quả không theo nhóm

Với thứ tự cha `10, 20, 10`, phân tích vì sao không thể bật `resultOrdered="true"` dựa trên dữ liệu này. Viết một `ORDER BY` phù hợp với khóa cha đã chọn.

### Bài tập 5: phân biệt phạm vi danh tính

Hai Mapper khác nhau đọc cùng phòng ban `10` bằng hai SqlSession. Hãy giải thích vì sao việc cả hai có `id = 10` không bắt buộc chúng phải là cùng instance Java, và nên kiểm tra hợp đồng dữ liệu như thế nào.

## 17. Ghi nhớ

Giữ danh tính cha nghĩa là các hàng cùng mô tả một cha được ghép vào cùng một nút trong đồ thị kết quả, còn những cha khác nhau vẫn được phân biệt. Hãy khai báo định danh đủ, ổn định và có dữ liệu thật trong ResultSet.

Kiểm tra cả số cha, tập id, các thuộc tính và collection của từng cha. Danh tính trong ánh xạ không thay thế SQL đúng, quy tắc bằng nhau của Java hay thiết kế cache của ứng dụng.