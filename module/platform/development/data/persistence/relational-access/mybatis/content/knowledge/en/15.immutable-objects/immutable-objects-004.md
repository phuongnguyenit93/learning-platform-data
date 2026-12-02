# Ảnh hưởng của thông tin tên tham số khi biên dịch

## 1. Tên trong mã nguồn chưa chắc tồn tại trong file `.class`

Khi viết một mô hình đọc bất biến, ta thường đặt tên đối số constructor theo ý nghĩa nghiệp vụ:

```java
public AccountView(Long accountId, String displayName, String email) {
    // Gán các giá trị vào trường tương ứng.
}
```

MyBatis chạy với các lớp đã biên dịch. Nếu cơ chế ánh xạ cần biết tên `accountId`, `displayName` hoặc `email`, những tên đó phải được cung cấp theo một cách MyBatis đọc được. Việc nhìn thấy tên đẹp trong file `.java` không bảo đảm Java reflection sẽ trả về chính các tên ấy tại thời điểm chạy.

Với một lớp Java thông thường biên dịch bằng `javac`, cờ `-parameters` lưu thông tin tên tham số hình thức vào file `.class`. Nếu không có metadata này, Java reflection thường trả về các tên tổng hợp như `arg0`, `arg1`, `arg2` và báo rằng tên thật không hiện diện.

Điều này liên quan trực tiếp đến MyBatis khi:

- Dùng `name` trong các phần tử `<idArg>` hoặc `<arg>` để nhận diện đối số constructor.
- Dùng chế độ tự động ánh xạ constructor theo tên đối số.
- Dựa vào tên tham số thật của phương thức Mapper cho biểu thức SQL.

Các cơ chế trên có liên quan đến tên nhưng thuộc những đường xử lý khác nhau. Bài học tập trung vào constructor của đối tượng kết quả và chỉ đối chiếu Mapper ở mức cần thiết.

## 2. Tách ba lớp thông tin

Xét constructor:

```java
public AccountView(Long accountId, String displayName, String email)
```

Ta cần phân biệt:

| Thông tin | Ví dụ | Vai trò |
| --- | --- | --- |
| Kiểu và thứ tự đối số | `Long`, `String`, `String` | Xác định chữ ký constructor và cách truyền giá trị theo vị trí |
| Tên đối số | `accountId`, `displayName`, `email` | Nhận diện ý nghĩa đối số khi ánh xạ theo tên |
| Nhãn cột kết quả SQL | `account_id`, `display_name`, `email` | Nguồn giá trị lấy từ JDBC |

Cờ `-parameters` tác động đến metadata tên đối số. Nó không đổi thứ tự constructor, không đổi kiểu Java, không tự sửa SQL và không tự thêm `resultMap`.

Một hợp đồng ánh xạ đầy đủ cần nối được từ nhãn cột đến đúng đối số:

```text
Nhãn cột account_id
    → khai báo column="account_id"
    → đối số có tên accountId
    → giá trị Long truyền vào constructor
```

Nếu XML đã ánh xạ theo tên nhưng tên trong bytecode bị mất, việc các cột SQL vẫn đúng không bù được phần metadata thiếu.

## 3. Quan sát metadata bằng Java reflection

Giả sử lớp sau được lưu thành `AccountView.java` trong một thư mục thực hành:

```java
public final class AccountView {
    private final Long accountId;
    private final String displayName;
    private final String email;

    public AccountView(Long accountId, String displayName, String email) {
        this.accountId = accountId;
        this.displayName = displayName;
        this.email = email;
    }

    public Long getAccountId() {
        return accountId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }
}
```

Đoạn Java dưới đây kiểm tra chính constructor đó:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Parameter;

public class InspectConstructor {
    public static void main(String[] args) throws Exception {
        Constructor<AccountView> constructor =
            AccountView.class.getConstructor(
                Long.class, String.class, String.class);

        for (Parameter parameter : constructor.getParameters()) {
            System.out.printf(
                "%s | name=%s | present=%s%n",
                parameter.getType().getSimpleName(),
                parameter.getName(),
                parameter.isNamePresent());
        }
    }
}
```

Biên dịch và chạy không có `-parameters`:

```shell
javac -d out AccountView.java InspectConstructor.java
java -cp out InspectConstructor
```

Với một lớp Java thông thường và công cụ `javac` ở điều kiện này, kết quả điển hình là:

```text
Long | name=arg0 | present=false
String | name=arg1 | present=false
String | name=arg2 | present=false
```

Biên dịch lại cùng các lớp với `-parameters`:

```shell
javac -parameters -d out AccountView.java InspectConstructor.java
java -cp out InspectConstructor
```

Kết quả mong đợi:

```text
Long | name=accountId | present=true
String | name=displayName | present=true
String | name=email | present=true
```

Đây là ví dụ để người học tự thực hành. Khi chẩn đoán ứng dụng thật, hãy kiểm tra lớp được nạp từ artifact đang chạy. Một file `.class` mới trong thư mục build không giúp ích nếu ứng dụng vẫn nạp một JAR cũ.

### Thông tin debug có thay thế `-parameters` không?

Không nên dùng sự hiện diện của thông tin debug làm bằng chứng rằng tên tham số đã sẵn sàng cho Java reflection. Thông tin biến cục bộ và metadata tham số hình thức là các thuộc tính bytecode khác nhau. Chỉ bật `-g` không phải là cách thay thế cho `-parameters` trong cơ chế đang xét.

Có thể kiểm tra bytecode bằng:

```shell
javap -v -classpath out AccountView
```

Tìm mục `MethodParameters` của constructor tương ứng. Với lớp có nhiều constructor, cần xem đúng constructor mà ánh xạ sẽ sử dụng.

## 4. Dùng tên đối số trong `resultMap`

Trong ứng dụng thực tế, đặt `AccountView` ở package `example.mybatis.readmodel` và giữ constructor:

```java
public AccountView(Long accountId, String displayName, String email) {
    this.accountId = accountId;
    this.displayName = displayName;
    this.email = email;
}
```

Một `resultMap` theo tên có thể được khai báo:

```xml
<resultMap id="accountViewMap"
           type="example.mybatis.readmodel.AccountView"
           autoMapping="false">
    <constructor>
        <idArg name="accountId"
               column="account_id"
               javaType="java.lang.Long"/>
        <arg name="email"
             column="email"
             javaType="java.lang.String"/>
        <arg name="displayName"
             column="display_name"
             javaType="java.lang.String"/>
    </constructor>
</resultMap>

<select id="findAccountView" resultMap="accountViewMap">
    SELECT id AS account_id,
           display_name,
           email
    FROM account
    WHERE id = #{id}
</select>
```

Ở đây, hai phần tử `<arg>` được viết theo thứ tự `email` rồi `displayName`, trong khi constructor nhận `displayName` rồi `email`. Khai báo `name` cho phép MyBatis đối chiếu chúng với tên đối số tương ứng, khi thông tin tên có thể được xác định hợp lệ.

Để dựa vào tên thật được lưu từ mã nguồn, cần:

1. Biên dịch lớp chứa constructor với `-parameters`.
2. Cho phép MyBatis sử dụng tên tham số thật bằng `useActualParamName`.
3. Giữ tên trong XML khớp chính xác với tên constructor.
4. Giữ kiểu và danh sách đối số phù hợp với constructor cần chọn.

Cấu hình MyBatis có thể ghi tường minh:

```xml
<settings>
    <setting name="useActualParamName" value="true"/>
</settings>
```

`useActualParamName` không tạo thêm metadata trong bytecode. Nếu lớp đã được biên dịch mà không giữ tên, bật setting này ở thời điểm chạy không khôi phục được `displayName` từ mã nguồn.

Tương tự, bật `-parameters` không sửa được tên XML bị gõ sai, chẳng hạn `name="display_name"` trong khi constructor nhận đối số tên `displayName`. Trong ánh xạ tường minh, `name` là tên đối số Java; `column` là nhãn cột SQL. Hai thuộc tính có mục đích riêng.

## 5. Cung cấp tên bằng `@Param` trên đối số constructor

Một cách khác là khai báo tên trực tiếp bằng annotation của MyBatis:

```java
package example.mybatis.readmodel;

import org.apache.ibatis.annotations.Param;

public final class AccountView {
    private final Long accountId;
    private final String displayName;
    private final String email;

    public AccountView(
            @Param("accountId") Long accountId,
            @Param("displayName") String displayName,
            @Param("email") String email) {
        this.accountId = accountId;
        this.displayName = displayName;
        this.email = email;
    }

    public Long getAccountId() {
        return accountId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }
}
```

Với ánh xạ constructor có `name`, MyBatis có thể sử dụng các tên được khai báo bằng `@Param`. Những tên này tạo hợp đồng rõ ràng với XML và không phụ thuộc vào việc Java reflection có giữ tên nguồn của đối số hay không.

Tuy nhiên, `@Param` không thay đổi kết quả của `Parameter.getName()`. Nếu không có metadata tên thật, reflection vẫn có thể trả về `arg0`. MyBatis đọc giá trị annotation theo cơ chế riêng của nó.

Điều này cũng tạo một sự phụ thuộc thiết kế: lớp mô hình nhập annotation từ MyBatis. Nếu muốn lớp mô hình chỉ phụ thuộc Java thuần, có thể ưu tiên `-parameters` cùng cấu hình build được kiểm soát, hoặc dùng ánh xạ theo vị trí khi phù hợp.

Khi dùng `@Param`, hãy giữ tên annotation và `name` trong XML nhất quán. Đổi tên biến Java nhưng giữ `@Param("displayName")` có thể giữ hợp đồng ánh xạ; đổi giá trị annotation thì cần xem xét lại XML.

## 6. Phân biệt ánh xạ tường minh với tự động ánh xạ theo tên

Hai tình huống này dễ bị gộp làm một:

| Tình huống | Cách nối cột với đối số |
| --- | --- |
| `<constructor>` có các `<arg name="...">` | XML chỉ rõ `name`, `column` và kiểu cho từng đối số |
| Tự động ánh xạ constructor theo tên | MyBatis tự đối chiếu tên đối số với các cột kết quả theo cấu hình |

MyBatis có setting `argNameBasedConstructorAutoMapping` cho tình huống thứ hai. Khi bật chế độ này, tên đối số trở thành dữ liệu quan trọng trong quá trình tự động ánh xạ constructor:

```xml
<settings>
    <setting name="useActualParamName" value="true"/>
    <setting name="argNameBasedConstructorAutoMapping" value="true"/>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
</settings>
```

Ví dụ, một đối số `displayName` có thể được đối chiếu với cột `display_name` nhờ cấu hình dấu gạch dưới sang camel case trong cơ chế tự động ánh xạ. Điều kiện còn lại vẫn phải phù hợp, gồm constructor được chọn và các cột mà nó cần.

Bật `argNameBasedConstructorAutoMapping` không phải yêu cầu để một `<constructor>` tường minh có `name` hoạt động. Với `resultMap` đã chỉ rõ `column="display_name"`, tên cột không cần được suy ra từ đối số nữa.

Nếu ứng dụng dùng nhiều constructor, cần thêm quy tắc lựa chọn phù hợp thay vì cho rằng `-parameters` tự giải quyết sự mơ hồ. Metadata tên cung cấp thông tin; nó không thay thế toàn bộ hợp đồng chọn constructor.

## 7. Đưa `-parameters` vào quy trình build

### 7.1. Gradle

Trong một dự án Gradle dùng Java plugin, có thể cấu hình tác vụ biên dịch Java:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs.add('-parameters')
}
```

Cấu hình cần áp dụng cho module thực sự chứa `AccountView`. Nếu mô hình nằm trong một thư viện riêng, việc chỉ cấu hình module Spring Boot gọi Mapper không làm thay đổi bytecode của thư viện đó.

Với dự án nhiều module, nên quản lý quy ước biên dịch ở nơi được chia sẻ và xác minh các module đã áp dụng quy ước. Không suy từ một cấu hình cấp cha rằng mọi artifact đã được biên dịch lại.

### 7.2. Maven

Với Maven Compiler Plugin hỗ trợ cấu hình này, phần cấu hình liên quan có thể viết:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <parameters>true</parameters>
    </configuration>
</plugin>
```

Phiên bản plugin nên được quản lý rõ trong cấu hình build của dự án. Ví dụ trên chỉ thể hiện phần bật lưu tên tham số.

### 7.3. Cần biên dịch lại lớp và dùng đúng artifact

Sau khi thêm cờ, các file `.class` cũ không tự có metadata mới. Quy trình sửa lỗi cần bảo đảm:

- Lớp chứa constructor được biên dịch lại.
- JAR đóng gói chứa phiên bản `.class` vừa tạo.
- Ứng dụng triển khai dùng đúng JAR đó.
- Không có phiên bản lớp khác che khuất trên classpath.

Nếu IDE và CI sử dụng hai cách build khác nhau, một bên có thể giữ tên còn bên kia không. Vì vậy, kiểm tra artifact do quy trình triển khai tạo ra có giá trị hơn việc chỉ nhìn vào thiết lập IDE.

## 8. Đổi tên tham số có thể là thay đổi hợp đồng

Xét constructor ban đầu:

```java
public AccountView(Long accountId, String displayName, String email)
```

Sau khi refactor:

```java
public AccountView(Long id, String name, String email)
```

Chữ ký theo kiểu vẫn là `(Long, String, String)`. Nhiều đoạn Java gọi constructor bằng vị trí vẫn biên dịch bình thường. Nhưng XML dùng `name="accountId"` và `name="displayName"` không còn khớp các tên nguồn mới nếu ứng dụng dựa vào metadata tên thật.

Do đó, một thay đổi được IDE xem là đổi tên biến nội bộ vẫn có thể ảnh hưởng dữ liệu ánh xạ. Khi dùng tên đối số làm hợp đồng, cần đưa chúng vào phạm vi xem xét của việc refactor.

Ngược lại, nếu ánh xạ hoàn toàn theo vị trí, việc đổi tên thường không tác động trực tiếp đến cách ghép đối số. Rủi ro của cách đó nằm ở thay đổi thứ tự, nhất là khi hai đối số có cùng kiểu.

| Cách nhận diện đối số | Thay đổi cần chú ý |
| --- | --- |
| Tên thật từ `-parameters` | Đổi tên constructor, thay đổi build hoặc xử lý bytecode |
| Giá trị `@Param` | Đổi giá trị annotation hoặc XML tương ứng |
| Vị trí và kiểu trong ánh xạ tường minh | Đổi thứ tự, kiểu hoặc số lượng đối số |

Chọn một cách rõ ràng và kiểm soát hợp đồng của cách đó. Tránh trộn các giả định mà không biết tên nào được dùng tại thời điểm chạy.

## 9. Phân biệt với `@Param` trên phương thức Mapper

Ví dụ phương thức Mapper:

```java
AccountView findById(@Param("id") Long accountId);
```

Annotation này cung cấp tên `id` cho tham số đầu vào của câu SQL, chẳng hạn `WHERE id = #{id}`. Nó không cung cấp tên cho ba đối số constructor của `AccountView`.

Ngược lại, `@Param("displayName")` trên constructor nói MyBatis cách nhận diện đối số tạo đối tượng kết quả. Nó không đặt tên tham số `#{id}` trong câu truy vấn.

Trong cùng một luồng gọi Mapper có thể có cả hai:

```text
Tham số phương thức Mapper
    → tên dùng trong #{...}
    → SQL và JDBC
    → các cột kết quả
    → tên đối số constructor
    → đối tượng Java bất biến
```

Khi gặp lỗi, cần xác định lỗi ở đường đầu vào hay đường dựng kết quả trước khi thay đổi annotation.

## 10. Quy trình chẩn đoán khi chạy được ở máy này nhưng lỗi ở máy khác

Nếu cùng mã nguồn nhưng ánh xạ constructor theo tên chỉ hoạt động ở một môi trường, hãy kiểm tra theo thứ tự:

1. Xác định lớp và constructor mà ứng dụng đang thực sự dùng.
2. Kiểm tra tên bằng reflection, đặc biệt là `isNamePresent()`.
3. Đối chiếu với metadata của `.class` trong artifact triển khai.
4. Kiểm tra nơi biên dịch lớp có bật `-parameters` hay có `@Param` phù hợp không.
5. Đối chiếu `useActualParamName`, cơ chế tự động ánh xạ và XML thực tế.
6. Kiểm tra bước đóng gói, làm rối hoặc biến đổi bytecode có bảo toàn metadata, annotation cần thiết không.
7. Đối chiếu tên và kiểu trong XML với constructor hiện tại.

| Hiện tượng | Khả năng cần kiểm tra |
| --- | --- |
| Reflection trả `arg0`, `arg1` | Lớp thường chưa được biên dịch với metadata tên hoặc metadata đã bị loại bỏ |
| Có tên đúng nhưng XML vẫn lỗi | `name`, kiểu đối số hoặc lựa chọn constructor chưa khớp |
| IDE chạy được, JAR triển khai lỗi | Cấu hình compiler hoặc artifact của hai môi trường khác nhau |
| Đổi tên biến constructor làm truy vấn lỗi | Tên nguồn đang là một phần của hợp đồng ánh xạ |
| Thêm `@Param` ở Mapper không sửa được lỗi tạo đối tượng | Annotation được đặt ở đường tham số truy vấn, còn lỗi nằm ở constructor kết quả |
| Bật tự động ánh xạ nhưng cột không ghép đúng | Tên cột, tên đối số và quy tắc camel case chưa nhất quán |

Không nên sửa hàng loạt bằng cách đổi mọi tên XML thành `arg0`, `arg1`. Những tên tổng hợp đó không diễn đạt ý nghĩa nghiệp vụ và dễ gắn cấu hình vào chi tiết biên dịch thiếu ổn định. Hãy chọn rõ nguồn tên hoặc dùng ánh xạ theo vị trí có chủ đích.

## 11. Tự kiểm tra trước khi dùng trong ứng dụng

- Lớp kết quả nhận dữ liệu qua constructor nào?
- Ánh xạ đang nhận diện đối số bằng vị trí, metadata tên thật hay `@Param`?
- Quy trình build nào biên dịch lớp đó, và có giữ thông tin cần thiết không?
- Tên trong `name` của XML có phải tên Java, còn `column` có khớp nhãn cột SQL không?
- Nếu refactor tên hoặc đổi công cụ build, phần ánh xạ nào cần được xem lại?
- Artifact triển khai đã được kiểm tra, hay mới chỉ kiểm tra mã nguồn?

Thông tin tên tham số là một phần của dữ liệu mà framework có thể sử dụng tại thời điểm chạy. Khi MyBatis dựa vào thông tin đó để tạo đối tượng bất biến, cấu hình biên dịch cần được quản lý cùng với constructor và ánh xạ SQL.
