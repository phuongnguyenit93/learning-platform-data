# Vai trò MyBatis Generator và phạm vi mã có thể sinh

MyBatis Generator, thường viết tắt là MBG, giúp tạo một phần mã truy cập dữ liệu từ metadata của cơ sở dữ liệu. Nó có thể đọc thông tin bảng, cột, khóa và kiểu dữ liệu rồi sinh model cùng mã mapper theo một cách cấu hình đã chọn.

Giá trị chính của MBG là giảm công việc lặp lại ở lớp lưu trữ. Nó không thay người phát triển xác định quy tắc nghiệp vụ, hợp đồng API, quyền truy cập hoặc cách tối ưu một truy vấn đặc thù. Muốn dùng hiệu quả, cần biết rõ phần nào có thể tái sinh và phần nào phải do ứng dụng sở hữu.

## 1. MBG nằm ở đâu trong quy trình phát triển?

```text
Schema database đã được quản lý
            |
            | JDBC metadata + cấu hình generator
            v
     MyBatis Generator
            |
            v
 Model và mapper được sinh
            |
            | Biên dịch, nạp resource, kiểm thử
            v
  Ứng dụng sử dụng MyBatis
```

MBG là công cụ sinh mã trong quy trình phát triển hoặc build. Nó không phải thành phần bắt buộc để một ứng dụng MyBatis đang chạy thực thi từng câu SQL.

Phân biệt ba vai trò:

| Thành phần | Vai trò |
|---|---|
| Công cụ migration | Quản lý thay đổi schema theo phiên bản |
| MyBatis Generator | Sinh mã từ schema và cấu hình |
| MyBatis runtime | Thực thi mapped statement, binding và ánh xạ kết quả khi ứng dụng chạy |

Chạy generator không đồng nghĩa tạo migration. Đổi một field trong lớp Java được sinh cũng không khiến MBG tự thay đổi schema database theo chiều ngược lại.

## 2. Đầu vào của generator

Các nhóm đầu vào quan trọng gồm:

- **Kết nối JDBC**: driver, URL và thông tin xác thực phù hợp.
- **Phạm vi schema**: catalog, schema, bảng hoặc mẫu tên bảng.
- **Runtime đầu ra**: kiểu mã mapper cần tạo.
- **Nơi ghi mã**: package và thư mục model, Java mapper, XML nếu có.
- **Quy tắc ánh xạ**: tên model, đổi tên property, bỏ cột hoặc ghi đè kiểu khi cần.
- **Tùy chọn bổ sung**: comment, plugin generator, phương thức được bật hoặc tắt.

Độ chính xác của metadata ảnh hưởng trực tiếp đến kết quả. Ví dụ, generator không nhìn thấy khóa chính thì không thể được kỳ vọng sinh đầy đủ những thao tác dựa trên khóa chính như khi schema đã khai báo đúng.

Phải kiểm tra cả database, schema và tài khoản đang kết nối. Hai schema có bảng cùng tên nhưng cấu trúc khác nhau có thể tạo ra mã hợp lệ về cú pháp mà sai đối với môi trường ứng dụng cần dùng.

## 3. Phần mã có thể sinh

Phạm vi cụ thể phụ thuộc runtime và cấu hình. Những nhóm thường gặp là:

| Nhóm mã | Nội dung có thể được tạo |
|---|---|
| Model | Property Java, getter/setter hoặc cấu trúc model theo tùy chọn |
| Mapper Java | Chữ ký phương thức đọc, thêm, sửa, xóa |
| SQL mapping | Statement XML hoặc mã SQL theo runtime lựa chọn |
| Tiêu chí truy vấn | Các lớp hỗ trợ điều kiện như `Example` trong cấu hình phù hợp |
| Hỗ trợ SQL DSL | Metadata bảng/cột và mapper dùng MyBatis Dynamic SQL ở runtime tương ứng |
| Xử lý khóa sinh | Cấu hình hoặc mã liên quan khi đã khai báo phù hợp và database hỗ trợ |

Các bảng có khóa, BLOB hoặc kiểu dữ liệu đặc thù có thể dẫn đến đầu ra khác nhau. Không giả định mọi bảng đều tạo đúng một model với cùng bộ phương thức.

MBG có các tùy chọn về cấu trúc model; chẳng hạn cấu hình flat có thể gom dữ liệu vào một lớp thay vì phân chia lớp khóa, lớp cơ bản và lớp chứa BLOB theo các quy tắc khác. Nhóm cần chọn cấu trúc phù hợp và giữ nhất quán, thay vì phụ thuộc vào một mặc định chưa được xác nhận.

## 4. Phân biệt các runtime đầu ra

Các tên runtime thường gặp gồm:

| Runtime | Hướng đầu ra |
|---|---|
| `MyBatis3` | Model và mapper theo cách cổ điển; có thể sử dụng XML và các lớp `Example` tùy cấu hình |
| `MyBatis3Simple` | Tập thao tác đơn giản hơn, không dùng mô hình `Example` như runtime cổ điển đầy đủ |
| `MyBatis3DynamicSql` | Mapper và cấu trúc hỗ trợ xây dựng câu lệnh bằng MyBatis Dynamic SQL |

Đây là mô tả định hướng để đọc cấu hình. Các tùy chọn, tính năng và yêu cầu tương thích phải được kiểm tra với phiên bản MBG mà dự án đã chọn. Không dựa vào giả định runtime mặc định sẽ giống nhau giữa mọi phiên bản hoặc mọi công cụ chạy generator.

Cần phân biệt thêm:

- **SQL động XML của MyBatis**: các thẻ như `<if>`, `<where>`, `<foreach>`.
- **MyBatis Dynamic SQL**: thư viện và mô hình DSL Java để xây dựng SQL, được một runtime generator hỗ trợ.

Hai khái niệm cùng nói đến việc tạo SQL nhưng không phải một API. Chọn runtime Dynamic SQL có thể làm phát sinh yêu cầu dependency runtime tương ứng; thêm công cụ generator vào build không tự bảo đảm ứng dụng đã có mọi thư viện cần thiết cho mã được sinh.

## 5. Ví dụ cấu hình có phạm vi giới hạn

Giả sử dự án muốn sinh mã cổ điển cho một bảng PostgreSQL `public.app_user`, có khóa chính `id`. Ví dụ dùng `MyBatis3`, model dạng flat và không sinh nhóm phương thức `ByExample`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE generatorConfiguration
    PUBLIC "-//mybatis.org//DTD MyBatis Generator Configuration 1.0//EN"
    "https://mybatis.org/dtd/mybatis-generator-config_1_0.dtd">

<generatorConfiguration>

    <properties resource="generator.properties"/>

    <context id="userPersistence"
             targetRuntime="MyBatis3"
             defaultModelType="flat">

        <jdbcConnection
            driverClass="org.postgresql.Driver"
            connectionURL="${db.url}"
            userId="${db.user}"
            password="${db.password}"/>

        <javaModelGenerator
            targetPackage="com.example.generated.user.model"
            targetProject="target/generated-sources/mbg"/>

        <sqlMapGenerator
            targetPackage="mappers.generated"
            targetProject="target/generated-resources/mbg"/>

        <javaClientGenerator
            type="XMLMAPPER"
            targetPackage="com.example.generated.user.mapper"
            targetProject="target/generated-sources/mbg"/>

        <table
            schema="public"
            tableName="app_user"
            domainObjectName="AppUser"
            enableCountByExample="false"
            enableDeleteByExample="false"
            enableSelectByExample="false"
            enableUpdateByExample="false">

            <generatedKey
                column="id"
                sqlStatement="JDBC"
                identity="true"/>
        </table>

    </context>
</generatorConfiguration>
```

Các điểm cần đọc đúng:

- File `generator.properties` phải được cung cấp theo cách resource loader của công cụ chạy MBG tìm thấy. Không đưa thông tin xác thực thật vào cấu hình được chia sẻ hoặc commit.
- Driver JDBC phải có trên classpath của tiến trình chạy generator.
- `targetRuntime` chọn hướng mã sinh; `type="XMLMAPPER"` chọn kiểu client phù hợp với ví dụ này.
- Bảng được chỉ định rõ thay vì quét toàn bộ schema.
- Các phương thức `ByExample` bị tắt có chủ đích, không phải vì framework yêu cầu như vậy.
- `generatedKey` yêu cầu dùng khả năng JDBC cho khóa sinh trong cấu hình này; vẫn phải kiểm chứng bằng database và driver thực tế.

Các đường dẫn `target/...` là đầu ra build minh họa. Công cụ build cần bảo đảm thư mục tồn tại khi cần, thêm Java vào source set và đưa XML vào runtime resources. Sinh file thành công chưa bảo đảm compiler hoặc MyBatis sẽ tự tìm thấy chúng.

## 6. Kết quả nào có thể kỳ vọng từ ví dụ?

Với giả định một bảng có khóa chính đơn, model flat và không thêm plugin tùy biến, đầu ra chủ yếu có dạng:

```text
target/generated-sources/mbg
    com/example/generated/user/model/AppUser.java
    com/example/generated/user/mapper/AppUserMapper.java

target/generated-resources/mbg
    mappers/generated/AppUserMapper.xml
```

Các phương thức điển hình của mapper cổ điển có thể gồm:

```java
AppUser selectByPrimaryKey(Long id);

int insert(AppUser row);
int insertSelective(AppUser row);

int updateByPrimaryKey(AppUser row);
int updateByPrimaryKeySelective(AppUser row);

int deleteByPrimaryKey(Long id);
```

Đây là hình dạng minh họa, không phải một interface cố định cho mọi schema. Tên kiểu khóa, phương thức, cột được tham gia và model cụ thể phụ thuộc cấu hình cùng metadata của bảng.

Các phương thức `Selective` thường dựa trên những giá trị không `null` để quyết định cột tham gia. Chúng không tự hiểu ý nghĩa “client không gửi field” so với “client muốn xóa giá trị thành null”. Nếu ứng dụng cần biểu diễn hai ý định đó, phải thiết kế lệnh và SQL phù hợp.

Khi bật các phương thức `ByExample` trong runtime hỗ trợ, có thể xuất hiện lớp như `AppUserExample` để xây dựng điều kiện. Đó là một kiểu truy vấn thuộc lớp lưu trữ, không phải DTO request nên đưa thẳng ra API bên ngoài.

## 7. Những thứ MBG không thể tự suy ra từ schema

Một bảng có thể có các cột:

```text
id
email
password_hash
status_code
tenant_id
version
created_at
```

Chỉ đọc tên và kiểu cột không đủ để biết:

- Ai được phép xem email hoặc cập nhật trạng thái.
- Mật khẩu được xử lý ở đâu và trường nào tuyệt đối không được xuất ra ngoài.
- Mọi truy vấn có bắt buộc lọc `tenant_id` không.
- `version` có ý nghĩa optimistic locking và khi nào phải tăng.
- Mã trạng thái nào được phép chuyển sang mã nào.
- Thời gian được hiểu theo múi giờ hoặc quy ước nào.
- API cần tên trường, cấu trúc response hoặc lỗi như thế nào.
- Quy trình nghiệp vụ gồm bao nhiêu câu SQL và cần transaction ra sao.

MBG có thể được mở rộng bằng plugin hoặc cấu hình đặc thù, nhưng khi đó chính nhóm phát triển đang cung cấp thêm quy tắc. Không gọi các quy tắc đó là khả năng tự động được suy ra từ schema.

## 8. Phạm vi không nên giao mặc định cho generator

| Phần việc | Vì sao cần ứng dụng quyết định |
|---|---|
| Service và use case | Phải hiểu trình tự, nghiệp vụ và giao dịch |
| Controller hoặc message consumer | Có hợp đồng giao tiếp, validation và xử lý lỗi |
| DTO request/response | Không được mặc nhiên phản chiếu mọi cột database |
| Phân quyền | Schema không mô tả đầy đủ ai được làm gì |
| Lọc tenant | Cần bảo đảm trong mọi đường truy cập liên quan |
| Optimistic locking | Phải kiểm tra version và phản ứng khi xung đột |
| SQL báo cáo hoặc join đặc thù | Cần ngữ nghĩa và hiệu năng theo ca sử dụng |
| Migration database | Là quá trình thay đổi schema có kiểm soát riêng |
| Chính sách cache | Phụ thuộc dữ liệu, transaction và mức nhất quán |
| Chỉ mục và tối ưu truy vấn | Cần workload, kế hoạch thực thi và đo đạc |

Generator có thể giảm mã CRUD nhưng không tạo ra kiến trúc ứng dụng hoàn chỉnh. Nếu một công cụ mở rộng sinh thêm service hoặc API từ template của nhóm, cần review các hợp đồng đó như mã ứng dụng do nhóm sở hữu.

## 9. Cẩn thận với CRUD theo khóa chính

Một thao tác sinh tự động có thể có ý nghĩa:

```sql
DELETE FROM app_user
WHERE id = ?
```

Trong hệ thống nhiều tenant, yêu cầu thực tế có thể là:

```sql
DELETE FROM app_user
WHERE id = ?
  AND tenant_id = ?
```

Chữ ký `deleteByPrimaryKey(id)` không tự bổ sung tenant chỉ vì bảng có cột `tenant_id`. Tương tự, một câu update không tự có:

```sql
AND version = ?
```

và cũng không tự báo xung đột đúng hợp đồng nếu bạn chưa thiết kế cơ chế optimistic locking.

Những phương thức CRUD rộng chỉ nên được dùng tại các vị trí phù hợp. Có thể tắt phương thức không muốn sinh, không để các tầng bên ngoài truy cập trực tiếp mapper hoặc viết mapper riêng cho lệnh nhạy cảm.

Đặc biệt, các thao tác theo điều kiện rộng cần quy tắc về điều kiện rỗng. Không truyền một đối tượng điều kiện trống vào delete/update rồi mặc định rằng generator sẽ tự từ chối thao tác toàn bảng.

## 10. Mã sinh và mã viết tay phải có ranh giới

Một cấu trúc có thể là:

```text
com.example.generated.user
    model
        AppUser
    mapper
        AppUserMapper

com.example.user
    persistence
        UserProfileMapper
        UserProfileRow
    application
        UserProfileService
    api
        UserProfileResponse
```

Trong đó:

- `AppUser` và `AppUserMapper` được generator sở hữu.
- `UserProfileMapper` chứa SQL đặc thù do nhóm viết tay.
- Service quyết định dùng mapper nào cho từng luồng.
- DTO bên ngoài được thiết kế riêng, không tự dùng model sinh từ bảng.

Không bắt buộc mỗi dự án có đúng các package này. Điều quan trọng là một file phải có chủ sở hữu rõ: tái sinh từ cấu hình hay sửa như mã ứng dụng.

Tránh thêm phương thức nghiệp vụ trực tiếp vào một interface Java sẽ bị sinh lại. Một adapter hoặc mapper riêng thường làm phạm vi tùy chỉnh dễ thấy hơn việc phụ thuộc vào khả năng merge ngầm của một công cụ.

## 11. Ví dụ một truy vấn nên viết tay

Endpoint chỉ cần hồ sơ theo tenant, không cần mật khẩu băm hoặc ghi chú nội bộ:

```java
public interface UserProfileMapper {
    UserProfileRow findProfile(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

```xml
<select id="findProfile" resultMap="userProfileMap">
    SELECT id,
           display_name,
           email,
           status_code,
           version
    FROM app_user
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</select>
```

Ví dụ này giả định `userProfileMap` được định nghĩa tường minh cho projection `UserProfileRow` trong namespace mapper phù hợp. `@Param` là annotation của MyBatis.

Dù đã có `AppUserMapper.selectByPrimaryKey`, mapper riêng vẫn có giá trị vì:

- Dữ liệu được chọn đúng nhu cầu, không đọc các cột nhạy cảm không cần thiết.
- Tenant nằm trong điều kiện SQL.
- Kiểu kết quả không buộc phải chứa toàn bộ cấu trúc bảng.
- Có thể tối ưu truy vấn theo endpoint mà không sửa mã generator sở hữu.

Không phải mọi truy vấn đều cần viết tay. Mục đích là dùng mã sinh ở chỗ nó phù hợp và giữ khả năng chủ động viết SQL khi yêu cầu khác với CRUD cơ bản.

## 12. Sinh lại mã không có nghĩa giữ nguyên mọi chỉnh sửa

Hành vi ghi đè hoặc merge phụ thuộc công cụ chạy, cấu hình và loại file. Không được giả định rằng mọi thay đổi Java hoặc XML viết tay sẽ tự được giữ lại.

Với XML cổ điển, MBG có cơ chế nhận diện các phần do nó sinh, thường qua marker trong comment. Nếu sửa trực tiếp nội dung được generator sở hữu, lần sinh lại có thể thay phần đó. Nếu loại bỏ comment hoặc đổi cơ chế merge, kết quả cũng có thể khác mong đợi.

Nguyên tắc thực hành:

1. Không chỉnh tay phần đã xác định sẽ tái sinh.
2. Không tự xóa marker của generator rồi kỳ vọng merge vẫn hoạt động như trước.
3. Không bật một tùy chọn bỏ toàn bộ comment mà chưa hiểu ảnh hưởng với workflow đang dùng.
4. Thử sinh lại trên đầu ra có kiểm soát và xem diff.
5. Giữ mã tùy chỉnh trong các file do nhóm sở hữu riêng.

Chế độ overwrite chỉ nói công cụ được phép thay file theo quy tắc của nó; không phải cơ chế bảo vệ phần chỉnh tay. Ngược lại, không overwrite cũng không bảo đảm build đang dùng bản mới nhất thay vì một file cũ hoặc một đầu ra có tên khác.

## 13. Hai chiến lược quản lý đầu ra

### 13.1. Sinh trong build và không commit đầu ra

```text
Tạo schema kiểm thử đúng phiên bản
            |
            v
Chạy generator
            |
            v
Biên dịch model/mapper + đóng gói XML
            |
            v
Chạy kiểm thử
```

Ưu điểm là đầu ra có thể tái tạo từ cấu hình. Đổi lại, môi trường build phải có schema đầu vào xác định, driver, công cụ và bước nối source/resource đầy đủ. Build không nên phụ thuộc vào một database đang thay đổi tùy ý.

Nếu đầu ra ở `target` hoặc `build`, thao tác clean có thể xóa nó. Pipeline phải chạy generator trước khi biên dịch và đóng gói tài nguyên tương ứng.

### 13.2. Commit mã sinh cùng thay đổi schema

Nhóm chạy generator trong một môi trường kiểm soát, review diff rồi commit đầu ra cùng cấu hình hoặc migration liên quan.

Ưu điểm là reviewer thấy thay đổi và build ứng dụng có thể không cần kết nối database chỉ để sinh mã. Đổi lại, cần quy trình tránh đầu ra cũ không khớp schema hoặc việc ai đó chỉnh tay file sinh.

Cả hai cách đều có thể hợp lý. Cần chọn một cách nhất quán, cố định phiên bản công cụ và giữ khả năng tái tạo. Không để mỗi máy tự chạy một phiên bản khác rồi cùng ghi vào một thư mục nguồn chung.

## 14. Bảo mật đầu vào và giới hạn phạm vi sinh

Không cần dùng tài khoản quản trị database chỉ vì generator cần đọc metadata. Cấp quyền phù hợp với database và công cụ đang dùng, đồng thời kiểm tra generator nhìn thấy đúng schema cần thiết.

Các thực hành hữu ích:

- Dùng schema phát triển hoặc schema dựng từ migration thay vì phụ thuộc trực tiếp vào database vận hành.
- Không commit mật khẩu trong XML, property file hoặc lệnh chạy được chia sẻ.
- Không ghi thông tin xác thực vào log build.
- Chỉ định bảng hoặc phạm vi schema rõ ràng.
- Xem danh sách file dự kiến trước khi chấp nhận một đợt sinh lớn.

Tên bảng dạng wildcard có thể hữu ích nhưng cũng làm số file sinh tăng khi schema có bảng mới. Với module có ranh giới rõ, danh sách bảng tường minh giúp thay đổi dễ review hơn.

## 15. Khi schema thay đổi, cần xem những gì?

| Thay đổi schema | Ảnh hưởng có thể có |
|---|---|
| Thêm cột | Model và statement được sinh có thể thay đổi |
| Đổi tên cột | Property, SQL, code sử dụng model và mapping tùy chỉnh có thể bị ảnh hưởng |
| Đổi kiểu cột | Kiểu Java, `JdbcType`, handler và thao tác tính toán có thể thay đổi |
| Thêm hoặc đổi khóa chính | Chữ ký phương thức theo khóa có thể đổi |
| Thêm BLOB | Cấu trúc model hoặc nhóm statement có thể đổi theo cấu hình |
| Đổi nullability hoặc default | Cần xem lại insert/update và validation của ứng dụng |
| Thêm cột version | Không tự tạo đầy đủ chính sách optimistic locking |

Thêm một property vào model sinh không có nghĩa API phải công bố thêm một field. Đây là một lý do quan trọng để giữ DTO giao tiếp bên ngoài tách khỏi model được tạo từ bảng.

Các thay đổi về default cũng cần kiểm tra bằng SQL thực tế. Một insert luôn liệt kê cột với giá trị `null` có thể khác với insert bỏ cột để database áp dụng default. Tên `insertSelective` không thay cho việc hiểu semantics của schema và dữ liệu đầu vào.

## 16. Kiểm thử sau khi sinh

Không cần kiểm thử từng getter/setter do generator tạo. Tập trung vào hợp đồng tích hợp và các giả định quan trọng:

1. Java được sinh biên dịch với dependency runtime đã chọn.
2. XML có mặt trên classpath và đúng namespace.
3. Mapper được đăng ký vào đúng `SqlSessionFactory`.
4. Đọc và ghi đúng kiểu cột, đặc biệt với thời gian, enum, JSON, BLOB hoặc kiểu đặc thù.
5. Generated key được điền vào đúng property.
6. Các phương thức selective tạo hành vi đúng với giá trị `null` và default.
7. SQL do nhóm viết tay vẫn tương thích sau thay đổi schema.
8. Quy tắc tenant, version và quyền không bị bỏ qua qua một đường mapper khác.

Nếu dùng runtime Dynamic SQL, kiểm thử cần bao gồm phần mapper và thư viện DSL thực sự được đóng gói. Nếu dùng XML, cần xác nhận bước đóng gói resource chứ không chỉ việc biên dịch interface Java.

Một vòng tái sinh không thay đổi schema và cấu hình cũng nên cho đầu ra ổn định theo workflow của nhóm. Nếu diff liên tục thay đổi vì môi trường, thời điểm hoặc metadata khác nhau, cần làm rõ nguyên nhân trước khi dựa vào nó trong CI.

## 17. Khi nên dùng và khi lợi ích có thể nhỏ

MBG thường hữu ích khi:

- Có nhiều bảng và nhiều thao tác lưu trữ cơ bản lặp lại.
- Schema đã được quản lý rõ và metadata có chất lượng tốt.
- Nhóm thống nhất một quy trình sinh lại, review và kiểm thử.
- Các model sinh chỉ phục vụ lớp lưu trữ.

Lợi ích có thể nhỏ hơn khi:

- Chỉ có vài truy vấn đặc thù cần tối ưu kỹ.
- Phần lớn dữ liệu đọc là join hoặc báo cáo có projection riêng.
- CRUD tổng quát không đáp ứng các điều kiện tenant, trạng thái hoặc version bắt buộc.
- Nhóm thường xuyên sửa tay mã sinh mà chưa có ranh giới sở hữu.

Không bắt buộc chọn một cách duy nhất cho toàn bộ ứng dụng. Có thể dùng generator cho các phần CRUD phù hợp, đồng thời viết mapper riêng cho truy vấn hoặc lệnh đặc thù.

## 18. Những nhầm lẫn thường gặp

**“Có MyBatis Generator thì không cần viết SQL.”**

Generator giảm SQL lặp lại. SQL đặc thù, truy vấn tối ưu, count phức tạp và lệnh có điều kiện nghiệp vụ vẫn cần thiết kế.

**“Model sinh từ bảng là domain model hoàn chỉnh.”**

Nó chủ yếu phản ánh dữ liệu lưu trữ. Invariant và hành vi nghiệp vụ không xuất hiện đầy đủ chỉ từ metadata bảng.

**“Có cột version nên generated update tự chống ghi đè.”**

Không được giả định như vậy. Phải có điều kiện version, cách tăng version và xử lý số dòng cập nhật theo một cơ chế đã được cấu hình hoặc viết rõ.

**“Sinh thành công nghĩa ứng dụng đã tích hợp xong.”**

Còn phải biên dịch, đóng gói resource, đăng ký mapper và kiểm thử database.

**“Thêm phương thức vào mapper sinh rồi lần sau tool sẽ giữ.”**

Không có bảo đảm chung. Đặt mã tùy chỉnh vào phạm vi do nhóm sở hữu và hiểu rõ chế độ ghi đè/merge đang dùng.

**“Generator thay thế migration.”**

Không. Migration quản lý schema; generator sử dụng schema như một đầu vào để tạo mã.

MBG phát huy tác dụng khi đầu vào có kiểm soát, đầu ra có thể tái sinh và trách nhiệm được chia rõ. Dùng nó để tạo phần hạ tầng lặp lại, còn ngữ nghĩa SQL, giao dịch, quyền truy cập và hợp đồng dữ liệu vẫn cần ứng dụng chủ động quyết định.