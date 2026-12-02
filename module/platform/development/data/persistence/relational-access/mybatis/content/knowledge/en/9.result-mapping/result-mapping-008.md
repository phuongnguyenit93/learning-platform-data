# Phát hiện cột không nhận diện và trường bị bỏ sót

Trong MYBATIS, ứng dụng chủ động viết SQL và cấu hình cách ánh xạ tham số, kết quả về Java. Một câu truy vấn chạy thành công chưa có nghĩa là đối tượng nhận đã được điền đầy đủ: kết quả có thể chứa cột không ghép được với thuộc tính, hoặc một thuộc tính cần thiết không có cột tương ứng trong kết quả.

Bài học thuộc chương **Ánh xạ kết quả**, tập trung vào cách phân biệt hai tình huống này, sử dụng cơ chế chẩn đoán của MyBatis và kiểm chứng hợp đồng dữ liệu bằng ví dụ cụ thể. Những nguyên tắc này áp dụng cho Mapper XML, Mapper annotation, SqlSession và ứng dụng tích hợp Spring Boot; chúng cũng giúp tránh lỗi bị che khuất khi truy vấn động thay đổi danh sách cột.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt cột SQL không nhận diện với thuộc tính Java bị bỏ sót.
- Giải thích phạm vi của `autoMappingUnknownColumnBehavior`.
- Biết vì sao cấu hình `FAILING` chưa kiểm tra được mọi lỗi ánh xạ.
- Chẩn đoán sai alias, sai quy tắc tên, thiếu cột và giá trị `NULL` hợp lệ.
- Viết kiểm thử kiểm tra dữ liệu từng trường theo hợp đồng của truy vấn.
- Chọn giữa ánh xạ tự động có chẩn đoán và `resultMap` tường minh.

## 2. Hai chiều không khớp khác nhau

Giả sử lớp Java cần các thuộc tính:

```text
id
email
displayName
status
```

Một hợp đồng đọc dự kiến:

```text
Cột/nhãn trong SQL           Thuộc tính Java
------------------          ---------------
id                     →    id
email                  →    email
display_name           →    displayName
status                 →    status
```

### 2.1. Cột trả về không được nhận diện

Truy vấn trả thêm hoặc đổi thành một nhãn không có đích ánh xạ phù hợp:

```sql
SELECT
    id,
    email,
    display_name AS display_label,
    status
FROM user_account;
```

Nếu ánh xạ tự động không có thuộc tính phù hợp với `display_label`, cột đó không được nhận diện theo hợp đồng tự động đang dùng. `displayName` cũng có thể không nhận được giá trị mà ứng dụng mong đợi.

### 2.2. Thuộc tính Java cần thiết không được cung cấp

Truy vấn chỉ trả:

```sql
SELECT
    id,
    email,
    status
FROM user_account;
```

Mọi cột trả về đều có thể ánh xạ được, nhưng không có dữ liệu cho `displayName`. Đây là thiếu dữ liệu theo nhu cầu của đối tượng hoặc use case, không phải một “cột lạ” trong kết quả.

Hai chiều cần hai cách kiểm tra bổ sung cho nhau:

| Chiều kiểm tra | Câu hỏi |
| --- | --- |
| Từ kết quả SQL sang Java | Mỗi cột được trả về có đích xử lý phù hợp không? |
| Từ hợp đồng Java/use case sang SQL | Mỗi trường cần thiết có được cung cấp đúng dữ liệu không? |

Một cấu hình phát hiện cột lạ không tự trả lời đầy đủ câu hỏi ở chiều thứ hai.

## 3. Ví dụ dữ liệu và DTO

### 3.1. Schema minh họa

```sql
CREATE TABLE user_account (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120),
    status VARCHAR(20) NOT NULL
);
```

Dữ liệu thử:

```sql
INSERT INTO user_account (id, email, display_name, status)
VALUES (10, 'minh.nguyen@example.test', 'Nguyễn Minh', 'ACTIVE');

INSERT INTO user_account (id, email, display_name, status)
VALUES (11, 'pending@example.test', NULL, 'PENDING');
```

Dòng `10` có giá trị rõ ràng cho mọi trường để phát hiện thiếu ánh xạ. Dòng `11` có `NULL` hợp lệ để tránh xây một kiểm tra sai rằng mọi thuộc tính luôn phải khác `null`.

### 3.2. JavaBean

```java
package com.example.account;

public class AccountView {
    private Long id;
    private String email;
    private String displayName;
    private String status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

DTO không tự điền các giá trị như `"UNKNOWN"` cho những trường cần kiểm tra. Giá trị khởi tạo có thể che việc setter chưa từng nhận dữ liệu, khiến đối tượng trông có vẻ đầy đủ dù ánh xạ bị thiếu.

Mapper:

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    AccountView findById(@Param("id") Long id);
}
```

## 4. Cơ chế chẩn đoán cột không nhận diện của MyBatis

MyBatis cung cấp cấu hình `autoMappingUnknownColumnBehavior` cho tình huống phát sinh trong quá trình ánh xạ tự động.

| Giá trị | Hành vi đối với tình huống không nhận diện trong nhánh auto-mapping |
| --- | --- |
| `NONE` | Không thực hiện cảnh báo hoặc ném lỗi theo cơ chế này |
| `WARNING` | Ghi cảnh báo |
| `FAILING` | Ném lỗi để thao tác truy vấn thất bại |

Một fragment cấu hình dùng cho Mapper phẳng dựa vào quy ước tên:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
    <setting name="autoMappingUnknownColumnBehavior" value="FAILING" />
</settings>
```

Các thuộc tính giải quyết những việc khác nhau:

- `useColumnLabel` thể hiện việc dùng nhãn cột, bao gồm alias, theo cách driver cung cấp.
- `mapUnderscoreToCamelCase` cho phép ghép tên như `display_name` với `displayName` trong ánh xạ tự động.
- `autoMappingBehavior` điều khiển phạm vi ánh xạ tự động.
- `autoMappingUnknownColumnBehavior` điều khiển cách phản ứng khi gặp tình huống không nhận diện trong phạm vi đó.

Cấu hình `FAILING` hữu ích khi muốn ca kiểm thử hoặc truy vấn báo lỗi ngay thay vì âm thầm bỏ một cột không có đích phù hợp. Tuy nhiên, cần xác nhận phạm vi ảnh hưởng trước khi áp dụng cho toàn bộ hệ thống, nhất là các Mapper có kết quả join hoặc ánh xạ quan hệ phức tạp.

### 4.1. Thế nào là không nhận diện trong auto-mapping?

Các tình huống có thể liên quan gồm:

- Không tìm được thuộc tính có thể nhận cột theo quy tắc đang dùng.
- Thuộc tính được tìm thấy nhưng không có TypeHandler phù hợp trong nhánh ánh xạ tự động đó.

Không phải mọi lỗi kiểu dữ liệu đều đi qua cơ chế này. Một lỗi chuyển đổi giá trị, lỗi JDBC hoặc cấu hình `resultMap` không hợp lệ có thể được báo bằng cơ chế khác.

### 4.2. Cảnh báo phải thực sự được quan sát

Nếu chọn `WARNING`, cần cấu hình logging để cảnh báo MyBatis được ghi và được người bảo trì nhìn thấy. Một cảnh báo nằm trong log không được đọc không tạo ra bảo đảm rằng ánh xạ đã đúng.

Trong kiểm thử hợp đồng, `FAILING` có thể giúp biến một số lỗi thành tín hiệu rõ ràng. Việc đổi từ cảnh báo sang lỗi là quyết định về cách kiểm soát hợp đồng, không phải cách sửa alias hay sửa SQL.

## 5. Ví dụ bắt được một cột lạ

Mapper XML theo quy ước tự động:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountMapper">

    <select id="findById"
            resultType="com.example.account.AccountView">
        SELECT
            id,
            email,
            display_name,
            status
        FROM user_account
        WHERE id = #{id}
    </select>

</mapper>
```

Với cấu hình tên tương ứng, bốn cột được ghép vào bốn thuộc tính.

Nếu đổi `display_name` thành alias không có thuộc tính nhận:

```sql
SELECT
    id,
    email,
    display_name AS display_label,
    status
FROM user_account
WHERE id = ?;
```

thì auto-mapping gặp `display_label`. Với `FAILING`, đây là một tình huống có thể bị chặn tại lúc thực thi và xử lý kết quả truy vấn.

Cách sửa là khôi phục hợp đồng tên hoặc khai báo ánh xạ tường minh, chẳng hạn:

```sql
display_name AS displayName
```

hoặc dùng `resultMap` với cặp `column`–`property` đúng.

Không thêm một thuộc tính `displayLabel` vào DTO chỉ để hết lỗi nếu use case thực sự cần `displayName`. Cần sửa theo ý nghĩa dữ liệu, không chỉ làm cơ chế chẩn đoán im lặng.

## 6. Vì sao FAILING chưa bắt được trường bị bỏ sót?

Giữ cấu hình `FAILING`, nhưng sửa câu SQL thành:

```sql
SELECT
    id,
    email,
    status
FROM user_account
WHERE id = ?;
```

Ba cột trả về đều có thuộc tính nhận. Không có `display_name` để auto-mapping xem xét, nên cơ chế phát hiện cột không nhận diện không tự biết `displayName` là một trường bắt buộc của màn hình.

Kết quả có thể là:

```text
id = 10
email = minh.nguyen@example.test
displayName = null
status = ACTIVE
```

Đây là lý do cần kiểm tra theo hợp đồng truy vấn. Không có quy tắc tổng quát rằng mọi thuộc tính Java đều phải được lấy trong mọi `SELECT`; một DTO có thể được dùng cho nhiều hình dạng dữ liệu, hoặc một thuộc tính có thể là tùy chọn.

Nếu nhiều truy vấn thường xuyên chỉ điền những tập thuộc tính khác nhau của cùng một DTO, nên cân nhắc tách các DTO theo nhu cầu đọc. Một kiểu hẹp, rõ mục đích làm khái niệm “trường bị bỏ sót” dễ xác định hơn.

## 7. Với resultMap tường minh, cần hiểu phạm vi auto-mapping

Một phương án khác cho statement `findById`:

```xml
<resultMap id="accountViewMap"
           type="com.example.account.AccountView"
           autoMapping="false">
    <id property="id" column="id" />
    <result property="email" column="email" />
    <result property="displayName" column="display_name" />
    <result property="status" column="status" />
</resultMap>

<select id="findById" resultMap="accountViewMap">
    SELECT
        id,
        email,
        display_name,
        status
    FROM user_account
    WHERE id = #{id}
</select>
```

Đây là cách thay thế statement dùng `resultType`, không khai báo hai statement trùng `id`.

`autoMapping="false"` giúp chỉ rõ từng trường cần ánh xạ. Nhưng vì đã tắt auto-mapping cho resultMap này, không thể trông chờ `autoMappingUnknownColumnBehavior` kiểm tra mọi cột còn thừa theo nhánh tự động.

Ví dụ thêm một cột không được khai báo vào `SELECT`:

```sql
SELECT
    id,
    email,
    display_name,
    status,
    'internal' AS debug_marker
FROM user_account
WHERE id = ?;
```

`debug_marker` không tự làm cấu hình trên báo lỗi chỉ vì toàn cục đã đặt `FAILING`. Hợp đồng tường minh và cơ chế phát hiện cột lạ tự động có phạm vi khác nhau.

Tương tự, nếu `resultMap` khai báo `column="display_name"` nhưng câu SQL không trả nhãn đó, việc DTO vẫn được tạo không chứng minh trường đã được điền. Kiểm thử dữ liệu phải xác nhận giá trị cần có.

### 7.1. Kết hợp ánh xạ tường minh và tự động có chủ đích

Một resultMap có thể bật `autoMapping="true"` để xử lý phần còn lại, trong khi một số thuộc tính vẫn được khai báo tường minh. Khi đó, cơ chế phát hiện không nhận diện có thể áp dụng cho các cột được đưa vào nhánh tự động.

Cách này chỉ nên dùng khi người đọc hiểu rõ phần nào được khai báo và phần nào dựa vào quy ước. Không bật chỉ để tạo cảm giác mọi lỗi đều đã được kiểm tra.

### 7.2. Chú ý ánh xạ quan hệ

Với join và các resultMap lồng nhau, cùng tập cột có thể chứa dữ liệu dành cho nhiều đối tượng. Bật tự động quá rộng, đặc biệt với `FULL`, có thể tạo những nhận diện không mong muốn hoặc cảnh báo ở phạm vi không phù hợp.

Hãy đặt alias/prefix theo vai trò, cấu hình từng resultMap rõ ràng và kiểm tra với dữ liệu có các id, tên khác nhau. Không đổi từ `FAILING` về `NONE` như phản xạ đầu tiên mà chưa xác định cảnh báo đang phản ánh lỗi thật hay phạm vi cấu hình chưa phù hợp.

## 8. Phân biệt thiếu ánh xạ với NULL hợp lệ

Một thuộc tính là `null` có thể đến từ nhiều nguyên nhân:

| Hiện tượng | Nguyên nhân có thể |
| --- | --- |
| SQL không trả cột | Thuộc tính chưa được cung cấp |
| SQL trả cột nhưng nhãn không khớp | Thiếu hoặc sai ánh xạ |
| SQL trả cột và giá trị thật là `NULL` | Dữ liệu tùy chọn hợp lệ hoặc vấn đề dữ liệu theo nghiệp vụ |
| `LEFT JOIN` không tìm được dòng liên quan | Các cột phía được nối có thể `NULL` |
| SQL trả biểu thức khác mong đợi | Hợp đồng ngữ nghĩa bị thay đổi |

Để phân biệt, hãy đối chiếu:

1. Danh sách biểu thức và alias trong `SELECT`.
2. `resultMap` hoặc quy tắc auto-mapping.
3. Dữ liệu đầu vào của ca kiểm thử.
4. Giá trị thật mà câu SQL trả về.

Không áp dụng một kiểm tra phản xạ rằng “mọi field phải khác `null`” cho mọi DTO. Với dòng `11` trong ví dụ, `displayName = null` là kết quả dự kiến.

### 8.1. Kiểu primitive có thể che việc thiếu dữ liệu

Nếu DTO dùng:

```java
private int retryCount;
```

thì giá trị ban đầu là `0`. Khi trường không được điền, `0` có thể bị hiểu nhầm là dữ liệu thật.

Với một kết quả mà `NULL` hoặc trạng thái chưa có dữ liệu cần được biểu diễn, cân nhắc `Integer` cùng hợp đồng rõ ràng. Không đổi kiểu một cách máy móc; lựa chọn phải phù hợp với miền dữ liệu.

### 8.2. Giá trị khởi tạo và callSettersOnNulls

Giả sử DTO có:

```java
private String displayName = "Chưa có tên";
```

Nếu setter không được gọi, giá trị này vẫn tồn tại và dễ che một thiếu sót. Ngoài ra, cách MyBatis xử lý việc gọi setter khi giá trị SQL là `NULL` liên quan đến cấu hình `callSettersOnNulls`.

Mặc định của cấu hình này không yêu cầu gọi setter cho mọi giá trị `NULL`; bật nó cũng không làm một thuộc tính primitive nhận được `null`, và không biến cột bị thiếu thành một cột hiện diện.

`callSettersOnNulls` là chính sách gán giá trị `NULL`, không phải cơ chế phát hiện trường bị bỏ sót. Hãy dùng dữ liệu thử và kỳ vọng tường minh để phân biệt các trạng thái.

## 9. Kiểm thử hợp đồng từng trường

Các đoạn mã dưới đây là hướng dẫn thực hành cho ứng dụng, giả định framework kiểm thử, dữ liệu và Mapper đã được cấu hình.

### 9.1. Dòng đầy đủ dữ liệu để bắt thiếu trường

```java
AccountView account = mapper.findById(10L);

assertNotNull(account);
assertEquals(Long.valueOf(10L), account.getId());
assertEquals("minh.nguyen@example.test", account.getEmail());
assertEquals("Nguyễn Minh", account.getDisplayName());
assertEquals("ACTIVE", account.getStatus());
```

Nếu câu SQL quên `display_name`, kiểm tra giá trị tên sẽ thất bại dù câu truy vấn vẫn chạy và `account` vẫn khác `null`.

### 9.2. Dòng có NULL hợp lệ

```java
AccountView account = mapper.findById(11L);

assertNotNull(account);
assertEquals(Long.valueOf(11L), account.getId());
assertEquals("pending@example.test", account.getEmail());
assertNull(account.getDisplayName());
assertEquals("PENDING", account.getStatus());
```

Hai ca này bổ sung cho nhau. Nếu chỉ có ca `NULL`, việc quên ánh xạ `displayName` có thể vô tình vẫn vượt qua phép kiểm tra.

### 9.3. Dữ liệu khác nhau giúp bắt nhầm trường

Khi kiểm tra join, hãy dùng id và tên khác nhau cho các vai trò. Nếu người mua và người bán tình cờ cùng có tên, lỗi lấy nhầm cột có thể không lộ ra.

Cấu hình `FAILING` cũng không phát hiện được tình huống alias hợp lệ nhưng biểu thức nguồn sai:

```sql
seller.full_name AS buyer_display_name
```

Nhãn này có thể ánh xạ thành công vào `buyerDisplayName`, nhưng dữ liệu sai ý nghĩa. Cần đối chiếu giá trị cụ thể để phát hiện.

### 9.4. SQL động cần dữ liệu bao phủ từng hình dạng

Nếu một nhánh SQL động thêm hoặc bỏ một cột, cần xét hợp đồng cho mỗi hình dạng kết quả thực sự được dùng. Kiểm thử một nhánh không bảo đảm những nhánh khác vẫn trả đủ dữ liệu.

Một DTO có các trường bắt buộc ổn định nên đi cùng một phép chiếu ổn định. Nếu use case yêu cầu các hình dạng khác nhau, việc tách truy vấn/DTO thường dễ kiểm soát hơn thay vì để nhiều trường “có thể chưa được đọc” mà không có quy ước.

## 10. Khi cần kiểm tra chính danh sách nhãn cột

Kiểm thử giá trị DTO xác nhận dữ liệu được sử dụng đúng, nhưng không luôn phát hiện một cột thừa bị bỏ qua trong resultMap tường minh. Nếu truy vấn có yêu cầu chính xác về tập nhãn kết quả, có thể bổ sung kiểm tra metadata trong một phép kiểm thử JDBC phù hợp.

Một phần xử lý metadata có thể là:

```java
java.sql.ResultSetMetaData metadata = resultSet.getMetaData();

java.util.Set<String> labels = new java.util.LinkedHashSet<>();

for (int index = 1; index <= metadata.getColumnCount(); index++) {
    String label = metadata.getColumnLabel(index)
        .toLowerCase(java.util.Locale.ROOT);

    assertTrue(labels.add(label), "Nhãn cột trùng: " + label);
}

assertEquals(
    java.util.Set.of("id", "email", "display_name", "status"),
    labels
);
```

Đoạn mã giả định có một `resultSet` được tạo từ đúng SQL cần kiểm tra và đang mở. Chuẩn hóa chữ thường là một lựa chọn chính sách của phép kiểm thử; nếu bên nhận yêu cầu đúng cách viết nhãn, cần so sánh theo yêu cầu đó.

Phép kiểm tra này bổ sung hai điều:

- Không có nhãn trùng bị che bởi cấu trúc kết quả.
- Tập nhãn có đúng các cột mà hợp đồng đã công bố hay không.

Không duy trì một bản SQL sao chép rồi chỉ kiểm tra bản sao nếu nó có thể lệch khỏi Mapper. Cần bảo đảm phép kiểm thử thực sự quan sát câu SQL mà ứng dụng sử dụng. Với phần lớn DTO nghiệp vụ đơn giản, kiểm tra giá trị qua Mapper là bước ưu tiên; kiểm tra metadata nên được thêm khi hợp đồng tập cột có ý nghĩa riêng.

## 11. Quy trình chẩn đoán khi một trường không có dữ liệu

### Bước 1: xác nhận kỳ vọng

Trường đó có bắt buộc cho truy vấn này không? Có thể `NULL` theo schema hoặc do `LEFT JOIN` không? Nếu chưa xác định điều này, không thể kết luận mọi `null` là lỗi ánh xạ.

### Bước 2: xem danh sách SELECT và alias

Cột có hiện diện không? Nhãn trả về có giống tên trong `resultMap` hoặc quy tắc tự động không? Bí danh bảng như `ua.display_name` không có nghĩa `resultMap.column` phải viết nguyên chuỗi có tiền tố bảng.

### Bước 3: xem cơ chế ánh xạ

Statement dùng `resultType` hay `resultMap`? Auto-mapping có được bật trong phạm vi đó không? Có quy tắc đổi dấu gạch dưới không? Có dùng nhãn cột như dự kiến không?

### Bước 4: kiểm tra thuộc tính và kiểu

Đối tượng có thuộc tính ghi được phù hợp không? Kiểu Java có nhận được giá trị và có TypeHandler cần thiết không? Một thuộc tính tên đúng nhưng kiểu không phù hợp vẫn là một hợp đồng chưa hoàn chỉnh.

### Bước 5: xem dữ liệu thực tế và thời điểm đọc

Nếu đang chẩn đoán sau thay đổi dữ liệu trong ứng dụng, cần loại trừ việc đang quan sát kết quả cũ theo vòng đời session/cache. Dùng một ca tích hợp có dữ liệu được chuẩn bị rõ ràng và thời điểm truy vấn xác định.

Không bật tắt cache như một cách sửa alias. Đầu tiên phải xác nhận liệu câu truy vấn đã thực thi và kết quả nào đang được quan sát.

### Bước 6: thêm kỳ vọng có thể phát hiện lỗi

Viết một kiểm tra giá trị cụ thể cho trường bị thiếu và một ca `NULL` hợp lệ nếu có. Khi sửa Mapper, hai ca này giúp bảo vệ cả tính đầy đủ lẫn cách biểu diễn dữ liệu tùy chọn.

## 12. Những cách xử lý dễ che lỗi

| Cách xử lý | Vì sao chưa giải quyết được hợp đồng? |
| --- | --- |
| Đổi mọi DTO field thành `Object` | Làm mất kiểm soát kiểu, không sửa tên hay ý nghĩa cột |
| Điền giá trị mặc định cho mọi trường null | Có thể che việc SQL quên lấy trường |
| Tắt `FAILING` để truy vấn chạy | Làm mất tín hiệu mà chưa xác định nguyên nhân |
| Thêm `SELECT *` để “chắc đủ cột” | Tăng phụ thuộc schema, nguy cơ cột trùng và dữ liệu thừa |
| Kiểm tra duy nhất đối tượng khác null | Không xác nhận từng thuộc tính |
| Đòi mọi field khác null | Báo sai với dữ liệu tùy chọn hợp lệ |
| Cho rằng resultMap khai báo đủ là dữ liệu chắc đủ | SQL vẫn có thể thiếu nhãn hoặc trả giá trị sai |

Cách xử lý phù hợp là xác định hợp đồng của truy vấn, sửa SQL/alias/ánh xạ theo hợp đồng đó và kiểm chứng dữ liệu ở mức cần thiết.

## 13. Bài tập thực hành

### Bài tập 1: phân loại lỗi

Với DTO `AccountView`, phân loại các tình huống sau:

1. SQL trả thêm `last_login_time`, DTO không có thuộc tính tương ứng và không có ánh xạ xử lý.
2. SQL không chọn `display_name` dù màn hình cần tên.
3. SQL chọn `display_name AS display_label` nhưng chưa cập nhật ánh xạ.
4. SQL trả `display_name = NULL` cho tài khoản chưa đặt tên.
5. SQL đọc tên người bán nhưng alias thành tên người mua.

Tình huống nào có thể được cơ chế cột không nhận diện phát hiện? Tình huống nào cần kiểm tra giá trị hoặc hợp đồng nghiệp vụ?

### Bài tập 2: kiểm chứng giới hạn FAILING

Chuẩn bị hai phiên bản của một truy vấn tự động:

- Phiên bản A thêm một cột có nhãn không có thuộc tính nhận.
- Phiên bản B bỏ `display_name` khỏi danh sách trả về.

Dùng cấu hình `FAILING`, rồi viết thêm kiểm tra giá trị `displayName`. Giải thích vì sao hai lớp kiểm tra này bổ sung cho nhau.

### Bài tập 3: resultMap tắt auto-mapping

Khai báo đủ bốn trường trong `resultMap` với `autoMapping="false"`, sau đó:

1. Thêm `debug_marker` vào `SELECT`.
2. Bỏ `display_name` khỏi `SELECT`.
3. Xác định những phép kiểm tra cần có để phát hiện từng thay đổi theo hợp đồng mong muốn.

### Bài tập 4: NULL có chủ đích

Viết hai ca dữ liệu: một dòng có tên hiển thị và một dòng có tên `NULL`. Kiểm tra đầy đủ các trường cho cả hai, bảo đảm ca tên có dữ liệu sẽ thất bại nếu bỏ ánh xạ `displayName`.

## 14. Ghi nhớ

Cột không nhận diện và trường bị bỏ sót là hai chiều khác nhau của một hợp đồng kết quả. `autoMappingUnknownColumnBehavior` hỗ trợ phát hiện vấn đề trong phạm vi ánh xạ tự động; nó không tự xác nhận mọi trường cần thiết đã được lấy và điền đúng.

Hãy kết hợp danh sách cột rõ ràng, alias nhất quán, cấu hình ánh xạ có chủ đích và kiểm tra giá trị theo từng use case. Một đối tượng được tạo thành công chỉ là điểm bắt đầu; dữ liệu bên trong mới cho biết hợp đồng đã được đáp ứng hay chưa.