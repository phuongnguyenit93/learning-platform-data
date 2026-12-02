# Tên tham số thực, tùy chọn biên dịch và useActualParamName

## 1. Vì sao tên trong mã Java có thể không dùng được trong XML?

Giả sử Mapper khai báo:

```java
List<Invoice> findByTenantAndStatus(long tenantId, String status);
```

Người viết thường muốn dùng `#{tenantId}` và `#{status}` trong SQL. Tuy nhiên, tên nhìn thấy trong mã nguồn Java không mặc nhiên được lưu trong file `.class` theo cách Java reflection có thể đọc.

Trong chương **Tham số** của module **MYBATIS**, ba yếu tố cần phân biệt là:

- **Tên thực của tham số:** tên khai báo trong mã nguồn, chẳng hạn `tenantId`.
- **Metadata biên dịch:** thông tin tên được giữ trong bytecode, thường thông qua tùy chọn `-parameters` của Java compiler.
- **Quy tắc đặt tên của MyBatis:** cấu hình `useActualParamName`, annotation `@Param` và các tên bổ sung mà MyBatis cung cấp.

MyBatis giúp ứng dụng Java chủ động viết SQL rồi ánh xạ tham số, kết quả nhất quán. Muốn liên kết tham số ổn định, cần xác định tên nào thực sự có trong đối tượng tham số khi SQL được xử lý, thay vì chỉ đối chiếu với dòng mã nguồn đang mở trong IDE.

## 2. Mô hình liên kết tên tham số

```mermaid
flowchart TD
    A[Đối số của lời gọi Mapper] --> B{Có annotation Param?}
    B -->|Có| C[Dùng tên được khai báo bằng Param]
    B -->|Không| D{Có sử dụng tên reflection?}
    D -->|Có| E[Đọc tên mà bytecode cung cấp]
    D -->|Không| F[Dùng cơ chế tên dự phòng]
    C --> G[Đối tượng tham số đưa tới SQL]
    E --> G
    F --> G
    G --> H[Biểu thức trong XML và parameter mapping]
    H --> I[Gán giá trị vào JDBC statement]
```

Sơ đồ mô tả việc chọn tên. Hình dạng cuối cùng của đối tượng tham số còn phụ thuộc có một hay nhiều đối số, đối số là scalar, DTO hay collection và có `@Param` hay không.

Một điểm quan trọng: **không phải mọi lời gọi đều được MyBatis bọc thành map chứa tên biến Java**. Một DTO duy nhất không có `@Param` thường được truyền trực tiếp, còn nhiều đối số thường được tổ chức thành cấu trúc có tên.

## 3. useActualParamName điều khiển điều gì?

Trong `mybatis-config.xml`:

```xml
<settings>
  <setting name="useActualParamName" value="true"/>
</settings>
```

Thiết lập này cho phép MyBatis sử dụng tên tham số mà reflection cung cấp khi nó cần xác định tên cho đối số không có `@Param`. Trong MyBatis 3 có hỗ trợ thiết lập này, giá trị mặc định là `true`.

Nó không thực hiện các việc sau:

- Không đọc ngược file mã nguồn để lấy tên biến.
- Không tạo lại metadata đã mất ở bước biên dịch hoặc làm rối mã.
- Không sửa tên property của DTO.
- Không đổi các key mà ứng dụng chủ động đặt trong một Map.
- Không làm XML tự cập nhật khi người viết đổi tên biến Java.

Để dùng tên nguồn như `tenantId` cho Mapper Java theo cơ chế reflection, cần bytecode chứa metadata tên tương ứng. `useActualParamName=true` và tùy chọn biên dịch giữ tên phải phối hợp với nhau.

Có thể cấu hình bằng Java trong giai đoạn bootstrap:

```java
configuration.setUseActualParamName(true);
```

Không thay setter này qua lại theo từng request. Đây là thiết lập của cấu hình dùng chung, không phải cách đặt tên riêng cho một lời gọi đang chạy.

## 4. -parameters khác với thông tin debug

### 4.1. Metadata phục vụ reflection

Tùy chọn Java compiler:

```text
-parameters
```

lưu tên tham số vào metadata phù hợp của file `.class`. Reflection có thể kiểm tra tên và việc tên thực có hiện diện hay không bằng `java.lang.reflect.Parameter`.

Nếu không có metadata đó, reflection thường cung cấp tên tổng hợp như `arg0`, `arg1`. Việc IDE hiển thị `tenantId` từ mã nguồn không chứng minh runtime cũng đọc được tên đó.

### 4.2. -g không thay thế -parameters

Thông tin debug như `LocalVariableTable` không phải cùng hợp đồng với metadata `MethodParameters` mà reflection sử dụng để cung cấp tên tham số.

Vì vậy, bật debug hoặc biên dịch “có đủ thông tin cho debugger” không tự bảo đảm MyBatis đọc được tên thực của Mapper interface. Đặc biệt, phương thức abstract của interface không có thân phương thức như một method Java thông thường để dựa vào bảng biến cục bộ.

### 4.3. Tùy chọn phải áp dụng ở module biên dịch interface

Nếu Mapper nằm trong module thư viện, cần áp dụng tùy chọn giữ tên tại nơi module đó được biên dịch. Bật tùy chọn ở ứng dụng sử dụng thư viện không thay đổi bytecode đã được đóng gói sẵn trong JAR của thư viện.

Tương tự, một dependency bên ngoài không có metadata tên sẽ không tự có tên thực chỉ vì ứng dụng chính dùng `useActualParamName=true`.

## 5. Cấu hình compiler trong dự án Java

Các đoạn sau minh họa cấu hình build; chọn cách phù hợp với dự án, không ghép các hệ build vào nhau.

### 5.1. Maven Compiler Plugin

Một cấu hình thường dùng:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <configuration>
        <parameters>true</parameters>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Phiên bản plugin được dự án quản lý. Cần dùng phiên bản hỗ trợ tùy chọn tương ứng và xác nhận cấu hình thực sự áp dụng cho module chứa Mapper.

### 5.2. Gradle với Groovy DSL

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['-parameters']
}
```

Đây là cấu hình compiler cho các task JavaCompile được áp dụng trong dự án. Nếu build nhiều module, cần bảo đảm module chứa interface nhận cấu hình đó.

### 5.3. Biên dịch trực tiếp

Với một ví dụ Java đơn giản, tùy chọn được truyền trực tiếp cho `javac`:

```text
javac -parameters ...
```

Dấu `...` đại diện classpath và các file đầu vào của dự án, không phải một lệnh hoàn chỉnh để sao chép chạy nguyên trạng.

Sau khi thay cấu hình, cần biên dịch lại artifact chứa Mapper và triển khai đúng artifact mới. Khởi động lại trên cùng JAR cũ không làm metadata xuất hiện.

## 6. Bảng hành vi cho nhiều tham số thông thường

Xét phương thức không có tham số điều khiển đặc biệt:

```java
List<Invoice> findByTenantAndStatus(long tenantId, String status);
```

Bảng dưới đây mô tả cách đặt tên thường gặp của MyBatis 3 sử dụng reflection hiện đại:

| Khai báo/cấu hình | Metadata tên nguồn | Những tên tiêu biểu có thể dùng |
| --- | --- | --- |
| Không `@Param`, `useActualParamName=true` | Có `-parameters` | `tenantId`, `status`, cùng alias tổng quát `param1`, `param2` |
| Không `@Param`, `useActualParamName=true` | Không có tên nguồn | Thường là `arg0`, `arg1`, cùng `param1`, `param2` |
| Không `@Param`, `useActualParamName=false` | Có hoặc không | Tên dự phòng dạng `0`, `1`, cùng `param1`, `param2` |
| Có `@Param("tenantId")`, `@Param("status")` | Có hoặc không | `tenantId`, `status`, cùng alias tổng quát khi không có xung đột tên |

Bảng chỉ dùng hai đối số thông thường để dễ quan sát. Không suy rộng chỉ số `arg0`, `arg1` theo cùng cách khi có thêm `RowBounds` hoặc `ResultHandler`, vì các tham số đặc biệt có cách tham gia quá trình đặt tên riêng.

Các alias như `param1` có thể tiện cho chẩn đoán, nhưng thường làm SQL kém rõ nghĩa hơn tên nghiệp vụ. Tên dự phòng dạng số hoặc `arg0` còn phụ thuộc cách khai báo và môi trường biên dịch; không chọn chúng làm quy ước chính cho Mapper có nhiều điều kiện.

## 7. @Param thiết lập tên SQL tường minh

Cách khai báo ổn định cho ví dụ:

```java
package com.example.persistence;

import java.util.List;
import com.example.domain.Invoice;
import org.apache.ibatis.annotations.Param;

public interface InvoiceMapper {
    List<Invoice> findByTenantAndStatus(
        @Param("tenantId") long tenantId,
        @Param("status") String status
    );
}
```

XML dùng:

```xml
WHERE tenant_id = #{tenantId}
  AND status = #{status}
```

Tên trong `@Param` là hợp đồng tường minh với SQL. Có thể đổi tên biến Java để cải thiện mã nguồn mà giữ nguyên tên annotation nếu chưa muốn đổi hợp đồng SQL.

Những lưu ý quan trọng:

- Import đúng `org.apache.ibatis.annotations.Param`.
- Không đặt hai đối số cùng một tên annotation.
- Tránh dùng các tên dễ xung đột với alias tổng quát như `param1` cho mục đích khác.
- Nếu chỉ annotate một phần các đối số, phần còn lại vẫn cần cơ chế suy ra tên; nên nhất quán cho các đối số nghiệp vụ được SQL sử dụng.

`useActualParamName=false` không vô hiệu hóa tên do `@Param` cung cấp. Annotation vẫn là nguồn tên tường minh, không phụ thuộc metadata tên nguồn.

## 8. Ví dụ truy vấn hóa đơn có thể kiểm tra được

### 8.1. Dữ liệu mẫu

```sql
CREATE TABLE invoice (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
);

INSERT INTO invoice (id, tenant_id, status, total_amount)
VALUES (101, 7, 'OPEN', 125.50);

INSERT INTO invoice (id, tenant_id, status, total_amount)
VALUES (102, 7, 'PAID', 80.00);

INSERT INTO invoice (id, tenant_id, status, total_amount)
VALUES (103, 9, 'OPEN', 250.00);
```

Lời gọi `(7L, "OPEN")` phải chỉ trả hóa đơn `101`. Dữ liệu có cả tenant khác và trạng thái khác để phát hiện việc một tham số bị bỏ qua.

### 8.2. Đối tượng kết quả

```java
package com.example.domain;

import java.math.BigDecimal;

public class Invoice {
    private Long id;
    private Long tenantId;
    private String status;
    private BigDecimal totalAmount;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

### 8.3. Mapper XML

Tài nguyên `mapper/InvoiceMapper.xml` dùng interface có `@Param` ở phần trước:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.InvoiceMapper">
  <resultMap id="invoiceResult" type="com.example.domain.Invoice">
    <id property="id" column="id"/>
    <result property="tenantId" column="tenant_id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="findByTenantAndStatus" resultMap="invoiceResult">
    SELECT id, tenant_id, status, total_amount
    FROM invoice
    WHERE tenant_id = #{tenantId, jdbcType=BIGINT}
      AND status = #{status, jdbcType=VARCHAR}
    ORDER BY id
  </select>
</mapper>
```

Với nhiều đối số, không cần khai báo một `parameterType` giả định rằng đối tượng đầu vào là Invoice. MyBatis tổ chức các đối số thành cấu trúc tham số thích hợp; `parameterType` trong XML không tạo tên `tenantId` và cũng không thay cho `@Param`.

### 8.4. Hai phương án cấu hình cần hiểu

**Phương án có tên tường minh:** giữ `@Param` như ví dụ; SQL không phụ thuộc việc compiler giữ tên biến nguồn.

**Phương án dựa vào tên thực:** bỏ `@Param`, giữ tên phương thức `tenantId` và `status`, bật `useActualParamName=true` và biên dịch Mapper với `-parameters`. XML có thể giữ nguyên, nhưng việc đổi tên biến Java lúc này cũng có thể làm đổi hợp đồng với XML.

Hai phương án là các lựa chọn thay thế để so sánh. Không khai báo hai phương thức cùng chữ ký trong một interface để thử cả hai.

### 8.5. Kiểm tra đầu vào và kết quả

Với factory đã nạp Mapper và dữ liệu mẫu:

```java
try (SqlSession session = factory.openSession()) {
    InvoiceMapper mapper = session.getMapper(InvoiceMapper.class);
    List<Invoice> invoices = mapper.findByTenantAndStatus(7L, "OPEN");

    if (invoices.size() != 1
            || !Long.valueOf(101L).equals(invoices.get(0).getId())) {
        throw new IllegalStateException("Sai liên kết tenantId hoặc status");
    }
}
```

Log JDBC mong đợi có cấu trúc tương tự:

```text
Preparing: SELECT id, tenant_id, status, total_amount FROM invoice WHERE tenant_id = ? AND status = ? ORDER BY id
Parameters: 7(Long), OPEN(String)
```

Định dạng log tùy backend. SQL và thứ tự giá trị gán cần khớp hai biểu thức tham số, không chỉ dừng ở việc Mapper không ném ngoại lệ.

Tham số tenant trong ứng dụng thật phải được lấy từ ngữ cảnh đã kiểm tra quyền phù hợp. Đặt tên tham số đúng không tự thay thế kiểm soát quyền truy cập dữ liệu.

## 9. Một DTO duy nhất: tên property khác tên biến phương thức

Giả sử có lớp điều kiện:

```java
package com.example.query;

public class InvoiceFilter {
    private Long tenantId;
    private String status;

    public Long getTenantId() { return tenantId; }
    public void setTenantId(Long tenantId) { this.tenantId = tenantId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

### 9.1. Không có @Param

```java
List<Invoice> findByFilter(InvoiceFilter filter);
```

Với một DTO không có annotation, MyBatis thông thường truyền chính DTO làm đối tượng tham số. XML truy cập property trực tiếp:

```xml
WHERE tenant_id = #{tenantId}
  AND status = #{status}
```

Không tự dùng `#{filter.tenantId}` chỉ vì biến Java có tên `filter`. Bật `-parameters` và `useActualParamName=true` cũng không tự bọc DTO duy nhất thành một map có key filter theo cách đó.

### 9.2. Có tên bọc bằng @Param

```java
List<Invoice> findByNamedFilter(@Param("filter") InvoiceFilter filter);
```

Lúc này XML truy cập qua tên đã đặt:

```xml
WHERE tenant_id = #{filter.tenantId}
  AND status = #{filter.status}
```

Đây là thay đổi hình dạng tham số, không chỉ thêm tài liệu cho người đọc. Khi thêm `@Param` vào một DTO duy nhất, cần đối chiếu lại các đường dẫn property trong XML và điều kiện SQL động.

### 9.3. Map duy nhất dùng key do ứng dụng cung cấp

Nếu phương thức nhận một Map duy nhất không có tên bọc, các biểu thức thường truy cập key trong map. Đổi `useActualParamName` không tự đổi key `tenantId` thành tên biến `filters` của phương thức.

Khi dùng Map, ứng dụng vẫn phải giữ đúng chính tả và kiểu value. DTO phù hợp hơn khi tập điều kiện có cấu trúc ổn định và cần kiểm tra kiểu rõ ràng.

## 10. Một scalar duy nhất có quy tắc riêng

```java
Invoice findById(long id);
```

Với một giá trị đơn giản mà MyBatis có TypeHandler phù hợp, đối tượng tham số có thể là chính giá trị đó. Cơ chế gán tham số có thể sử dụng trực tiếp giá trị scalar mà không cần tra một property id trên một bean.

Vì vậy, một placeholder chạy được trong trường hợp scalar duy nhất không chứng minh metadata tên thực đã được lưu. Không dùng việc `#{id}` tình cờ chạy ở method này để kết luận method nhiều tham số cũng sẽ dùng được tên nguồn.

Nếu muốn hợp đồng tên tường minh, có thể viết:

```java
Invoice findById(@Param("id") long id);
```

Sau đó dùng `#{id}` nhất quán. Khi viết điều kiện SQL động, `_parameter` cũng là khái niệm khác với một tên Java bất kỳ: nó đại diện đối tượng tham số trong ngữ cảnh động, không phải bằng chứng rằng có một key tên id.

## 11. Collection và array: đừng suy từ quy tắc DTO

Một collection hoặc array duy nhất không có `@Param` có thể được MyBatis bọc bằng các tên quy ước. Trong các bản MyBatis 3 hỗ trợ cơ chế hiện đại:

| Đối số duy nhất, không có @Param | Tên quy ước thường gặp |
| --- | --- |
| `List<Long>` | `collection`, `list` |
| Một `Collection` khác như Set | `collection` |
| Mảng như `Long[]` | `array` |

Tùy phiên bản và cấu hình dùng tên thực, tên tham số do reflection cung cấp còn có thể được bổ sung. Không lấy đặc điểm này của collection để suy ra DTO cũng luôn có tên bọc theo biến Java.

Cách tường minh:

```java
List<Invoice> findByIds(@Param("ids") List<Long> ids);
```

XML dùng `collection="ids"`:

```xml
<select id="findByIds" resultMap="invoiceResult">
  SELECT id, tenant_id, status, total_amount
  FROM invoice
  WHERE
  <choose>
    <when test="ids != null and !ids.isEmpty()">
      id IN
      <foreach collection="ids" item="invoiceId"
               open="(" separator="," close=")">
        #{invoiceId}
      </foreach>
    </when>
    <otherwise>
      1 = 0
    </otherwise>
  </choose>
  ORDER BY id
</select>
```

Ví dụ định nghĩa danh sách null hoặc rỗng là không trả kết quả, tránh để một điều kiện IN biến mất rồi vô tình lấy toàn bộ bảng.

Khi đã annotate `@Param("ids")`, không giả định các alias tự bọc `list` hoặc `collection` vẫn được cung cấp như trường hợp một collection không annotate. Dùng tên đã khai báo trong annotation làm hợp đồng XML.

## 12. RowBounds và ResultHandler không phải tham số nghiệp vụ thông thường

MyBatis nhận diện một số kiểu đặc biệt để điều khiển thực thi, như `RowBounds` và `ResultHandler`. Chúng không được đặt tên và đưa vào SQL giống mọi đối số nghiệp vụ.

Ví dụ:

```java
List<Invoice> findByStatus(
    @Param("status") String status,
    RowBounds rowBounds
);
```

`status` là giá trị lọc. `rowBounds` điều khiển phạm vi xử lý kết quả theo cơ chế MyBatis, không phải một điều kiện `#{rowBounds}` tự xuất hiện trong WHERE.

Nếu dùng alias tổng quát hoặc chỉ số dự phòng cho một phương thức có tham số đặc biệt xen giữa, cần hiểu MyBatis bỏ qua các tham số đặc biệt khi xác định các đối số SQL thông thường. Tên explicit bằng `@Param` giảm sự phụ thuộc vào các chỉ số này.

`RowBounds` cũng không mặc nhiên có nghĩa SQL đã được viết lại thành phân trang vật lý ở cơ sở dữ liệu. Đó là vấn đề thực thi khác với cách đặt tên tham số.

## 13. Kiểm tra metadata ngay trên lớp đang chạy

Đoạn mã sau dùng reflection để quan sát Mapper thực tế:

```java
import java.lang.reflect.Method;
import java.lang.reflect.Parameter;

Method method = InvoiceMapper.class.getMethod(
    "findByTenantAndStatus", long.class, String.class
);

for (Parameter parameter : method.getParameters()) {
    System.out.println(
        parameter.getName()
        + ", isNamePresent=" + parameter.isNamePresent()
    );
}
```

Kết quả mong đợi nếu Mapper được biên dịch giữ tên:

```text
tenantId, isNamePresent=true
status, isNamePresent=true
```

Nếu metadata nguồn không hiện diện, kết quả Java thông thường có dạng:

```text
arg0, isNamePresent=false
arg1, isNamePresent=false
```

Phép quan sát này kiểm tra bytecode đang được runtime nạp, không chỉ cấu hình compiler được viết trong một file build. Nếu kết quả khác kỳ vọng, xác định module đã biên dịch, artifact đang triển khai và các bước xử lý bytecode sau biên dịch.

Có thể dùng công cụ `javap` để quan sát thuộc tính `MethodParameters` trong `.class` khi cần kiểm tra artifact. Điều quan trọng là xem đúng file lớp mà ứng dụng sử dụng, không phải một bản build khác cùng tên.

Nếu dùng obfuscation hoặc công cụ biến đổi bytecode, cần giữ cả metadata tên lẫn annotation mà hợp đồng Mapper dựa vào. `-parameters` ở compiler ban đầu không bảo đảm mọi bước đóng gói sau đó đều giữ nguyên thông tin.

## 14. Đọc lỗi binding theo tên thực sự có sẵn

Một lỗi điển hình có dạng minh họa:

```text
Parameter 'tenantId' not found.
Available parameters are [arg0, arg1, param1, param2]
```

Danh sách và thứ tự in có thể khác. Thông tin quan trọng là XML muốn một tên không có trong cấu trúc tham số mà MyBatis đang sử dụng.

Quy trình chẩn đoán:

1. Đọc tên không tìm thấy, giữ nguyên chữ hoa/thường.
2. Kiểm tra đây là nhiều đối số, một DTO, một Map hay collection.
3. Kiểm tra annotation đúng package và đúng chuỗi tên.
4. Nếu dựa vào tên thực, quan sát `isNamePresent()` và `useActualParamName` trên factory hiệu lực.
5. Kiểm tra artifact/module thực sự được triển khai.
6. Đối chiếu cả placeholder `#{...}` và biểu thức SQL động như `<if test="...">`.

Không chỉ sửa placeholder mà quên điều kiện động. Ví dụ đã đổi sang `@Param("filter")` nhưng `<if test="status != null">` vẫn dùng đường dẫn cũ thì SQL động có thể lỗi hoặc không phản ánh hợp đồng mới.

Cũng không thay `#{tenantId}` thành `${tenantId}` để tránh lỗi binding. Chèn chuỗi trực tiếp không sửa hợp đồng tên, đồng thời làm thay đổi cơ chế xử lý đầu vào của SQL.

## 15. Bảng quyết định cho thiết kế Mapper

| Tình huống | Lựa chọn thường dễ kiểm soát |
| --- | --- |
| Hai hoặc nhiều điều kiện độc lập | Đặt `@Param` cho các đối số SQL |
| Một DTO điều kiện ổn định | Dùng property trực tiếp hoặc đặt một tên bọc và dùng nhất quán |
| Một collection cho foreach | Dùng `@Param` với tên có ý nghĩa |
| Nhóm Mapper muốn dựa vào tên nguồn | Bật `useActualParamName`, giữ metadata tại mọi module liên quan và kiểm tra artifact |
| Interface từ thư viện không kiểm soát tùy chọn compiler | Không giả định tên nguồn tồn tại; chọn hợp đồng được thư viện hỗ trợ |
| Đổi tên biến Java mà không muốn đổi SQL | Giữ tên `@Param` ổn định |
| Cần chẩn đoán lỗi sau triển khai | Đọc metadata lớp đang chạy và Configuration của đúng factory |

Dựa vào tên thực là một lựa chọn hợp lệ khi dự án kiểm soát được chuỗi build. `@Param` có ích khi muốn hợp đồng tên ở ranh giới SQL rõ ràng và ít phụ thuộc cấu hình compiler. Dù chọn cách nào, vẫn phải giữ hợp đồng nhất quán khi refactor.

Trong Spring Boot, cấu hình tích hợp có thể truyền setting vào Configuration, nhưng không tự tạo metadata tên đã thiếu trong JAR. Quét Mapper thành công cũng không chứng minh các tên tham số sẽ liên kết đúng khi method được gọi.

## 16. Các kiểm tra có giá trị

Với fixture hóa đơn ở trên, cần kiểm tra ít nhất:

- `(7, OPEN)` chỉ trả hóa đơn `101`.
- `(7, PAID)` chỉ trả hóa đơn `102`.
- `(9, OPEN)` chỉ trả hóa đơn `103`.
- Một status không tồn tại trả danh sách rỗng.
- Nếu dựa vào tên nguồn, artifact kiểm thử có `isNamePresent=true` cho các đối số cần dùng.
- Nếu dùng DTO có tên bọc, placeholder và biểu thức động đều truy cập cùng đường dẫn.
- Nếu dùng danh sách ID, kiểm tra danh sách có phần tử, rỗng và null theo hợp đồng đã chọn.

Các phép kiểm tra kết quả giúp phát hiện cả trường hợp binding không ném ngoại lệ nhưng điều kiện bị bỏ hoặc gán nhầm. Log SQL hỗ trợ quan sát; dữ liệu kết quả mới cho thấy truy vấn đã sử dụng điều kiện như kỳ vọng hay chưa.

Không thay cấu hình dùng chung trong khi nhiều kiểm tra chạy đồng thời để so sánh hai chế độ. Nếu cần so sánh `useActualParamName=true/false`, dựng các cấu hình kiểm tra riêng và làm rõ bytecode Mapper được dùng trong từng trường hợp.

## 17. Bài tập củng cố

### Bài tập 1: Đọc bảng tên

Method có hai đối số không annotate, `useActualParamName=true`, nhưng reflection báo `arg0` và `arg1` với `isNamePresent=false`. Vì sao `#{tenantId}` không được bảo đảm dùng được?

**Gợi ý:** bytecode không cung cấp tên nguồn. Bật setting chỉ cho phép sử dụng tên reflection, không tự tái tạo tenantId từ mã nguồn.

### Bài tập 2: Thêm @Param vào DTO

Method ban đầu nhận `InvoiceFilter filter`, XML dùng `#{status}`. Sau khi thêm `@Param("filter")`, đường dẫn nào nên dùng?

**Gợi ý:** dùng `#{filter.status}` và đổi các biểu thức động liên quan sang cùng cấu trúc bọc.

### Bài tập 3: Phân biệt compiler và MyBatis

Dự án có `-parameters`, nhưng đặt `useActualParamName=false` và không có annotation. Có nên kỳ vọng `tenantId` trở thành tên SQL nhờ metadata không?

**Gợi ý:** không. Metadata tồn tại nhưng cấu hình không yêu cầu dùng tên thực cho cơ chế đặt tên đó. Có thể dùng tên tường minh bằng @Param hoặc chọn lại cấu hình phù hợp.

### Bài tập 4: Module thư viện

Mapper nằm trong một JAR được biên dịch trước, ứng dụng chính vừa bật tùy chọn giữ tên. Điều này có tự sửa metadata trong JAR không?

**Gợi ý:** không. Cần biên dịch hoặc cung cấp lại đúng artifact chứa Mapper, hoặc sử dụng hợp đồng tên khác mà interface hỗ trợ.

### Bài tập 5: Scalar duy nhất

`findById(long id)` chạy được với `#{id}` dù không có metadata tên. Có thể suy ra method hai đối số cũng sẽ dùng tên nguồn được không?

**Gợi ý:** không. Một scalar duy nhất có thể được xử lý trực tiếp bằng TypeHandler, khác với cấu trúc tên cho nhiều đối số.

### Bài tập 6: Collection đã annotate

Method nhận `@Param("ids") List<Long> ids`. Foreach nên dùng `collection="ids"` hay mặc định cho rằng `collection="list"` luôn còn tồn tại?

**Gợi ý:** dùng ids theo hợp đồng annotation, không suy từ alias của một List duy nhất không annotate.

## 18. Các điểm cần ghi nhớ

Tên biến trong mã nguồn, metadata tên trong bytecode và tên mà MyBatis đưa vào SQL là ba lớp khác nhau. `-parameters` giữ metadata; `useActualParamName` cho phép dùng tên reflection; `@Param` đặt tên tường minh ở ranh giới Mapper.

Xét cả hình dạng đối số: nhiều tham số, một DTO, một scalar và một collection không có cùng cơ chế bọc. Giữ placeholder và biểu thức SQL động đồng bộ với hợp đồng đã chọn, rồi kiểm tra trên artifact thực sự chạy và dữ liệu fixture có khả năng phát hiện gán nhầm.