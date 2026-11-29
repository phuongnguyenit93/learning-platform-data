# Lựa chọn target runtime và phụ thuộc của mã sinh

MyBatis Generator giúp tạo model và mã truy cập dữ liệu từ metadata của database. Tuy nhiên, “đã sinh được file Java” chưa có nghĩa ứng dụng đã có một lớp truy cập dữ liệu chạy được. Mã đầu ra còn phụ thuộc vào target runtime, thư viện mà nó import, tài nguyên XML, cách build và cơ chế đăng ký mapper.

Trong phần tổ chức mã, lựa chọn này cần được đưa ra trước khi sinh hàng loạt: muốn mapper XML theo phong cách MyBatis truyền thống, một tập CRUD gọn hơn, hay mapper dùng MyBatis Dynamic SQL? Đồng thời, phải phân biệt phụ thuộc để **chạy công cụ sinh** với phụ thuộc để **biên dịch và chạy mã đã sinh**.

Bài này dùng MyBatis Generator, thường viết tắt MBG, làm ngữ cảnh. Những khả năng cụ thể và yêu cầu phiên bản phải được xác nhận theo bộ phiên bản dự án chọn; không nên suy từ mặc định của một cấu hình ví dụ khác.

## 1. Target runtime quyết định hợp đồng của mã đầu ra

Trong cấu hình MBG, thuộc tính `targetRuntime` của `context` chọn họ mã mà generator tạo ra.

```xml
<context id="orderPersistence" targetRuntime="MyBatis3">
  <!-- cấu hình kết nối và các generator thành phần -->
</context>
```

Nó ảnh hưởng tới:

- Những loại model và mapper được tạo.
- Việc dùng XML, annotation hoặc DSL tương ứng.
- Cách biểu diễn điều kiện truy vấn.
- Tên và chữ ký các phương thức được sinh.
- Những thư viện cần có khi biên dịch và chạy mã đầu ra.
- Các tùy chọn cấu hình hoặc plugin generator có ý nghĩa với đầu ra đó.

Target runtime không phải môi trường chạy Java được chọn bằng một tên như `Java17`, cũng không phải phiên bản Spring Boot. `targetRuntime="MyBatis3"` không có nghĩa MBG tự cấu hình datasource, transaction manager hoặc mapper scanning cho ứng dụng.

## 2. Phân biệt bốn khái niệm dễ bị trộn

| Khái niệm | Trả lời câu hỏi |
|---|---|
| Phiên bản MyBatis Generator | Công cụ nào đang đọc schema và sinh file? |
| Target runtime | Sinh theo họ model/mapper/API nào? |
| Phiên bản thư viện ứng dụng | Mã đầu ra biên dịch và chạy cùng MyBatis/Dynamic SQL/integration nào? |
| Java/Kotlin toolchain | Compiler và môi trường chạy nào hỗ trợ cú pháp, API và annotation trong mã sinh? |

Ví dụ, generator có thể chạy ở một môi trường build riêng, còn ứng dụng có toolchain đích riêng. Điều đó chỉ hợp lệ nếu output thật sự phù hợp với toolchain ứng dụng và bộ thư viện được chọn.

Không lấy phiên bản công cụ sinh làm phiên bản MyBatis theo quy tắc “hai số phải giống nhau”. Đây là các artifact khác nhau, có vòng phát hành và ma trận tương thích riêng.

## 3. Các lựa chọn runtime thường gặp

| Target runtime | Đặc điểm đầu ra | Khi đáng cân nhắc |
|---|---|---|
| `MyBatis3` | Mã theo mô hình MyBatis truyền thống; có các khả năng CRUD và điều kiện kiểu Example theo cấu hình | Dự án đã dùng mapper XML hoặc muốn SQL/mapping truyền thống dễ lần theo |
| `MyBatis3Simple` | Họ mã gọn hơn, không cung cấp toàn bộ bộ API theo Example như `MyBatis3` | Nhu cầu thao tác theo bảng đơn giản, muốn hạn chế bề mặt mã sinh |
| `MyBatis3DynamicSql` | Model, mapper và lớp hỗ trợ dùng thư viện MyBatis Dynamic SQL | Muốn xây điều kiện trong Java bằng DSL và chấp nhận phụ thuộc tương ứng |
| `MyBatis3Kotlin` | Họ mã hướng tới Kotlin và cách dùng Dynamic SQL tương ứng | Ứng dụng có toolchain Kotlin và chủ đích dùng API Kotlin |

Bảng này mô tả hướng lựa chọn, không thay thế việc kiểm tra output của phiên bản MBG đang dùng. Các tùy chọn được hỗ trợ và chữ ký cụ thể có thể khác theo phiên bản và cấu hình.

Nên khai báo `targetRuntime` tường minh. Khi không khai báo, mặc định phụ thuộc phiên bản công cụ; dựa vào mặc định làm cấu hình khó đánh giá khi nâng cấp.

## 4. MyBatis3: mapper truyền thống và các kiểu Example

Với `MyBatis3`, có thể cấu hình Java client theo phong cách XML mapper hoặc các dạng mà runtime/phiên bản hỗ trợ.

Một cấu hình XML tiêu biểu:

```xml
<generatorConfiguration>
  <properties resource="generator.properties"/>

  <context id="orderXml"
           targetRuntime="MyBatis3"
           defaultModelType="flat">
    <jdbcConnection
        driverClass="org.postgresql.Driver"
        connectionURL="${jdbc.url}"
        userId="${jdbc.user}"
        password="${jdbc.password}"/>

    <javaModelGenerator
        targetPackage="example.order.generated.model"
        targetProject="target/generated-sources/mybatis"/>

    <sqlMapGenerator
        targetPackage="mapper.generated.order"
        targetProject="target/generated-resources/mybatis"/>

    <javaClientGenerator
        type="XMLMAPPER"
        targetPackage="example.order.generated.mapper"
        targetProject="target/generated-sources/mybatis"/>

    <table tableName="purchase_order"
           domainObjectName="PurchaseOrder"/>
  </context>
</generatorConfiguration>
```

Đây là cấu hình minh họa: `generator.properties`, thư mục output, schema và driver phải được cung cấp phù hợp trong môi trường build thực tế. Không đưa mật khẩu thật vào file cấu hình được quản lý như mã nguồn công khai.

Một số điểm cần phân biệt:

- `targetRuntime` chọn họ mã tổng thể.
- `type="XMLMAPPER"` chọn dạng Java client trong runtime hỗ trợ nó.
- `defaultModelType="flat"` liên quan cách tổ chức model, không thay thế lựa chọn runtime.
- `sqlMapGenerator` tạo tài nguyên XML, còn `javaClientGenerator` tạo mã client/mapper Java.

Với cấu hình theo Example, mã có thể bao gồm lớp như `PurchaseOrderExample` để xây điều kiện. Không coi Example là DTO request công khai bắt buộc của API. Nó là một phần hợp đồng mã truy cập dữ liệu được sinh và có thể được giữ trong tầng persistence.

## 5. MyBatis3Simple: chọn ít API hơn có chủ đích

`MyBatis3Simple` phù hợp khi cần một họ thao tác gọn hơn và không muốn sinh toàn bộ khả năng theo Example của runtime truyền thống đầy đủ.

Lợi ích có thể là ít lớp và ít phương thức cần quản lý hơn. Đổi lại, những thao tác không được sinh phải do mã viết tay hoặc một cơ chế khác cung cấp.

Trước khi chọn, kiểm tra output của một bảng đại diện:

- Có đủ các thao tác đọc/ghi cần dùng không?
- Bảng có khóa ghép hoặc cột lớn được biểu diễn thế nào?
- Mapper dùng XML hay annotation theo cấu hình nào?
- Các tùy chọn dự định bật có được runtime đó hỗ trợ không?

Không chọn runtime đơn giản chỉ vì tên ngắn hơn rồi giả định các phương thức theo Example vẫn tồn tại. Cũng không cần chọn runtime đầy đủ nếu ứng dụng chỉ dùng một tập CRUD nhỏ và các truy vấn nghiệp vụ đều viết riêng.

## 6. MyBatis3DynamicSql: mã sinh dựa trên DSL

Với `MyBatis3DynamicSql`, output thường gồm model, mapper và lớp hỗ trợ mô tả bảng/cột cho MyBatis Dynamic SQL. Nó không dựa vào cùng mô hình lớp Example và XML mapper sinh tự động như cấu hình truyền thống.

Cấu hình theo hướng này có thể là:

```xml
<context id="orderDynamicSql" targetRuntime="MyBatis3DynamicSql">
  <jdbcConnection
      driverClass="org.postgresql.Driver"
      connectionURL="${jdbc.url}"
      userId="${jdbc.user}"
      password="${jdbc.password}"/>

  <javaModelGenerator
      targetPackage="example.order.generated.model"
      targetProject="target/generated-sources/mybatis"/>

  <javaClientGenerator
      targetPackage="example.order.generated.mapper"
      targetProject="target/generated-sources/mybatis"/>

  <table tableName="purchase_order"
         domainObjectName="PurchaseOrder"/>
</context>
```

Đây là phần `context` đặt trong một cấu hình MBG đầy đủ. Với runtime này, không cần thêm `sqlMapGenerator` chỉ để chờ một bộ XML cùng hình thức với `MyBatis3`. Dạng Java client được quyết định bởi runtime; không sao chép mọi thuộc tính của cấu hình XML mapper sang mà giả định chúng còn cùng tác dụng.

Một lời gọi có thể có hình thức như sau khi model và tên cột được sinh tương ứng:

```java
import static example.order.generated.mapper
    .PurchaseOrderDynamicSqlSupport.status;
import static example.order.generated.mapper
    .PurchaseOrderDynamicSqlSupport.tenantId;
import static org.mybatis.dynamic.sql.SqlBuilder.isEqualTo;

List<PurchaseOrder> orders = mapper.select(c ->
    c.where(tenantId, isEqualTo(currentTenantId))
     .and(status, isEqualTo("PAID"))
);
```

Phải đọc chữ ký thật của mapper được sinh cho bộ phiên bản dự án. Đừng dùng ví dụ này để giả định tên cột, tên package hoặc mọi phương thức luôn giống nhau.

DSL vẫn cần MyBatis, binding và database để thực thi SQL. Nó không phải một engine database độc lập, không tự thêm điều kiện tenant và không thay thế kiểm tra kế hoạch thực thi.

## 7. Kotlin là một lựa chọn toolchain, không chỉ đổi đuôi file

Nếu chọn `MyBatis3Kotlin`, dự án cần chủ đích hỗ trợ output và API Kotlin tương ứng. Những yếu tố liên quan gồm:

- Kotlin compiler và cấu hình build.
- Kotlin standard library phù hợp.
- MyBatis Dynamic SQL và những API Kotlin được output sử dụng.
- Khả năng gọi qua lại giữa mã Java và Kotlin nếu ứng dụng dùng cả hai.
- Thứ tự biên dịch generated sources và mã viết tay.

Không chọn runtime Kotlin trong một dự án chỉ cấu hình Java rồi xử lý các lỗi import như những lỗi nhỏ riêng lẻ. Đó là một thay đổi bề mặt mã sinh và chuỗi build.

Ngược lại, ứng dụng Kotlin không bắt buộc mọi mapper phải được sinh bằng runtime Kotlin. Có thể dùng mã Java nếu phù hợp, nhưng cần đánh giá độ thuận tiện của API và chi phí duy trì thay vì chỉ dựa vào ngôn ngữ ứng dụng.

## 8. Chọn runtime theo cách làm việc của đội ngũ

Có thể dùng các câu hỏi sau:

| Câu hỏi | Tác động tới lựa chọn |
|---|---|
| Phần lớn SQL nghiệp vụ đang ở XML? | Giữ runtime/phong cách quen thuộc có thể giảm chi phí chuyển đổi |
| Đội ngũ muốn ghép điều kiện bằng Java DSL? | Dynamic SQL đáng thử trên một phạm vi nhỏ |
| Chỉ cần CRUD cơ bản, query nghiệp vụ viết riêng? | Runtime gọn có thể đủ |
| Dự án có toolchain Kotlin ổn định? | Có cơ sở đánh giá runtime Kotlin |
| Có nhiều plugin generator tùy biến? | Cần xác nhận từng plugin hỗ trợ output nào |
| Có mã viết tay phụ thuộc mạnh vào Example? | Đổi runtime có thể kéo theo refactor tầng gọi |
| Có yêu cầu audit, tenant hoặc optimistic locking? | Phải thiết kế thêm và kiểm thử, không suy rằng runtime tự cung cấp |

Không có runtime tối ưu cho mọi dự án. Chọn dựa trên output cần dùng, khả năng bảo trì và bộ thư viện đã được kiểm chứng.

Sinh CRUD cũng không tự tạo ra mô hình nghiệp vụ. Các thao tác trạng thái, điều kiện tenant, kiểm soát phiên bản và truy vấn join/tổng hợp vẫn cần được thiết kế có chủ đích.

## 9. Tách phụ thuộc của công cụ sinh và ứng dụng

Một cách nhìn hữu ích:

```text
Môi trường chạy generator
  MyBatis Generator
  JDBC driver cho introspection
  Plugin tùy biến của generator nếu có
  Cấu hình và quyền đọc metadata/schema
       |
       v
File Java/Kotlin/XML được sinh
       |
       v
Môi trường build và chạy ứng dụng
  Compiler/toolchain
  MyBatis
  Dynamic SQL nếu output dùng nó
  Integration Spring nếu ứng dụng dùng nó
  JDBC driver và datasource lúc chạy
```

Không cần đưa `mybatis-generator-core` vào runtime ứng dụng chỉ vì output được sinh bởi MBG. Thông thường, generator là công cụ build hoặc một tác vụ riêng.

JDBC driver có thể xuất hiện ở cả hai môi trường vì hai mục đích: generator cần đọc metadata, ứng dụng cần kết nối lúc chạy. Việc đã khai báo driver ở một classpath không tự bảo đảm classpath còn lại nhìn thấy nó.

Plugin build có thể dùng classloader và dependency riêng. Khi gặp `ClassNotFoundException` cho driver trong lúc generate, kiểm tra classpath của chính tác vụ generator, không chỉ dependency tree của ứng dụng.

## 10. Lập bảng phụ thuộc từ import và tài nguyên đầu ra

| Phụ thuộc/thành phần | Khi nào cần |
|---|---|
| `org.mybatis:mybatis` | Mã mapper, annotation, binding và runtime MyBatis |
| `org.mybatis.dynamic-sql:mybatis-dynamic-sql` | Output import và gọi API MyBatis Dynamic SQL |
| MyBatis-Spring hoặc starter MyBatis Spring Boot phù hợp | Ứng dụng cần tích hợp mapper/session/giao dịch trong Spring |
| JDBC driver của vendor | Kết nối và các kiểu JDBC/vendor được sử dụng |
| Kotlin compiler/stdlib | Output Kotlin hoặc những API Kotlin liên quan |
| Thư viện annotation được import | Output chứa annotation không có sẵn trong toolchain đích |
| Annotation processor như Lombok | Plugin generator đã tạo mã dựa vào processor đó |
| Plugin tùy biến của generator | Cần khi chạy generate; chỉ thành phụ thuộc ứng dụng nếu output cũng gọi API của plugin |

Các tọa độ trên xác định loại artifact, không quy định một phiên bản mới nhất. Dự án cần chọn phiên bản cụ thể theo ma trận đã kiểm chứng và cơ chế quản lý dependency đang dùng.

Ví dụ, output Dynamic SQL cần một dependency phù hợp dạng:

```xml
<dependency>
  <groupId>org.mybatis.dynamic-sql</groupId>
  <artifactId>mybatis-dynamic-sql</artifactId>
  <version>${mybatis-dynamic-sql.version}</version>
</dependency>
```

Property phiên bản phải được định nghĩa trong dự án. Không để một placeholder chưa có giá trị rồi coi ví dụ là cấu hình đã hoàn tất.

Nếu starter hoặc cơ chế quản lý dependency đã cung cấp MyBatis, cần kiểm tra phiên bản thực tế được chọn thay vì thêm nhiều khai báo trùng và hy vọng build tự chọn đúng.

## 11. Annotation có thể làm lệch yêu cầu toolchain

Mã sinh có thể chứa annotation do cấu hình hoặc plugin thêm vào, chẳng hạn một dạng `Generated`, annotation nullability hoặc Lombok.

Cần kiểm tra import chính xác:

```text
javax.annotation....
javax.annotation.processing....
jakarta.annotation....
lombok....
```

Các package này không hoán đổi tự động chỉ vì tên annotation giống nhau. Java compiler, module và dependency phải cung cấp đúng kiểu được import.

Khi ứng dụng biên dịch bằng một mức `release` cụ thể, nó chỉ được dùng API có trong mục tiêu đó hoặc thư viện phù hợp được cấp rõ. Generator chạy thành công ở JDK khác không chứng minh output biên dịch với mức `release` của ứng dụng.

Nếu plugin sinh Lombok, cần cấu hình annotation processing theo build và IDE của dự án. Không sửa từng class được sinh để thêm getter chỉ vì pipeline build chưa chạy processor đúng.

## 12. Generated sources phải tham gia đúng vào build

Với thư mục minh họa:

```text
 target/generated-sources/mybatis
 target/generated-resources/mybatis
```

Build cần nhận:

- Java/Kotlin generated sources trong source set phù hợp.
- XML mapper trong resources được đóng gói.
- Thứ tự generate trước compile nếu pipeline tái sinh mã trong build.
- Cách chạy từ checkout sạch và từ môi trường CI.

Một số plugin hỗ trợ đăng ký source directory; một số cấu hình cần bước bổ sung. Kiểm tra hành vi thật của công cụ đang dùng thay vì chỉ thấy file xuất hiện trong IDE.

Lỗi thường gặp là IDE nhận thư mục generated sources bằng cấu hình cục bộ nhưng CI không nhận. Ngược lại, Java có thể biên dịch được trong khi XML mapper không vào JAR, khiến runtime báo không tìm thấy statement.

Nếu cấu hình XML mapper tạo resources dưới `mapper/generated/order`, ứng dụng tích hợp Spring có thể cần mẫu đường dẫn tương ứng với cách đóng gói thực tế. Kiểm tra tài nguyên trong artifact cuối, không chỉ trên cây thư mục source.

## 13. Generated mapper vẫn cần được đăng ký

Đối với mã XML mapper:

```text
Mapper interface
  + namespace/statement ID trong XML
  + resource XML được nạp
  + SqlSessionFactory đúng
  -> lời gọi mapper thực thi được
```

Đối với mapper dựa trên annotation/provider, không có XML sinh không có nghĩa không cần đăng ký mapper. Interface vẫn cần được MyBatis hoặc integration tìm và đăng ký vào factory phù hợp.

Trong Spring, `@MapperScan` hoặc cơ chế tương ứng phải bao phủ đúng package. Với nhiều datasource, mapper cần gắn với đúng session factory/template.

Không mặc định mọi mapper do MBG tạo đều có một stereotype Spring cụ thể. Xem output và cơ chế scanning của ứng dụng.

`Invalid bound statement` có thể liên quan tới resource, namespace, phương thức hoặc việc đăng ký, không phải lúc nào cũng do chọn sai target runtime.

## 14. Phạm vi mã sinh và mã viết tay cần tách rõ

Một cấu trúc có thể là:

```text
order/
  generated/
    model/
    mapper/
  persistence/
    OrderRepositoryAdapter
    OrderCustomQueryMapper
  query/
    OrderSearchCriteria
    OrderListRow
```

Hoặc dùng module/source set riêng cho generated code. Mục tiêu là biết file nào có thể bị tái sinh và file nào do đội ngũ sở hữu trực tiếp.

Không mặc định công cụ sẽ merge an toàn mọi sửa đổi thủ công trong Java và XML. Hành vi phụ thuộc runtime, plugin, tùy chọn ghi đè và cơ chế merge được cấu hình.

Cách ít rủi ro hơn là:

- Tách mapper hoặc adapter viết tay khỏi vùng tái sinh.
- Không thêm nghiệp vụ trực tiếp vào method được generator quản lý.
- Xem diff sau khi regenerate.
- Kiểm tra và loại bỏ output cũ đã không còn hợp lệ bằng quy trình có chủ đích.

Việc bỏ một bảng khỏi cấu hình không nhất thiết tự dọn mọi file đã được sinh ở lần trước. File cũ có thể vẫn biên dịch và gây nhầm rằng API đó còn thuộc schema hiện tại.

## 15. Đừng để lựa chọn runtime lan quá xa ngoài persistence

Nếu service công khai trực tiếp `PurchaseOrderExample` hoặc một DSL completer được sinh, service đang phụ thuộc vào runtime đã chọn.

Điều đó có thể chấp nhận được trong ứng dụng nhỏ, nhưng cần hiểu chi phí khi đổi runtime. Một lựa chọn khác là service nhận criteria của use case:

```java
public record OrderSearchCriteria(
    Long tenantId,
    String status,
    int limit
) {
}
```

Adapter hoặc query service chuyển criteria sang Example, DSL hoặc mapper XML. Kết quả có thể được chuyển thành projection ổn định của use case.

Không cần bọc mọi method CRUD bằng một lớp chỉ lặp lại nguyên lời gọi nếu không có lợi ích rõ. Ranh giới nên giảm phụ thuộc có ý nghĩa, chẳng hạn giữ quyền tenant và hình dạng API đọc ổn định.

Các phương thức được sinh thường hướng theo bảng. Query join, báo cáo và thao tác nghiệp vụ vẫn có thể viết bằng MyBatis bình thường bên cạnh mã sinh.

## 16. Chuyển runtime là thay đổi API, không chỉ đổi một thuộc tính

Khi chuyển từ `MyBatis3` sang `MyBatis3DynamicSql`, cần kiểm tra:

| Phần thay đổi | Câu hỏi |
|---|---|
| Điều kiện | Mã dùng Example sẽ được biểu diễn lại bằng API nào? |
| Mapper method | Tên, tham số và kiểu trả về thực tế thay đổi thế nào? |
| Null/không có kết quả | Chữ ký và tầng gọi biểu diễn trường hợp này ra sao? |
| Model | Có còn các lớp key/BLOB hoặc cấu trúc cũ không? |
| Resources | XML cũ nào phải tiếp tục nạp, XML nào không còn dùng? |
| Dependency | Output mới import những thư viện nào? |
| Plugin generator | Plugin có hỗ trợ runtime mới và output mong muốn không? |
| Kiểm thử | Query, mapping, transaction và dữ liệu ghi có còn đúng không? |

Không sinh runtime mới vào cùng package/output với runtime cũ rồi để các class trùng tên ghi đè lẫn nhau trong một lần thử không kiểm soát.

Có thể thử ở package hoặc nhánh làm việc riêng, chuyển một bảng/use case đại diện và xem diff API trước. Khi hoàn tất, cần có một trạng thái nguồn rõ ràng, tránh để mapper cũ và mới cùng được scan ngoài chủ ý.

## 17. Quy trình chọn và kiểm chứng với một bảng đại diện

Trước khi sinh hàng trăm bảng:

1. Chọn một vài bảng có đặc điểm thực tế: khóa đơn/ghép, cột nullable, số thập phân, thời gian và cột lớn nếu có.
2. Chọn target runtime và khai báo tường minh.
3. Sinh vào vùng được xác định là generated.
4. Đọc các import, chữ ký mapper, cấu trúc model và resources.
5. Biên dịch bằng toolchain của ứng dụng từ trạng thái build sạch.
6. Đóng gói và chạy mapper với database kiểm thử phù hợp.
7. Kiểm tra dữ liệu ghi/đọc, null, khóa và giao dịch mà ứng dụng sử dụng.
8. Tái sinh lần nữa để đánh giá diff và tính lặp lại của quy trình.

Đối với Dynamic SQL, kiểm tra một lời gọi DSL thực tế, không chỉ khởi tạo mapper. Đối với XML, kiểm tra mapper gọi được statement từ artifact đã đóng gói.

Bộ kiểm tra này nhằm xác nhận một quyết định tổ chức mã và phụ thuộc. Nó không chứng minh mọi query được sinh đều phù hợp hiệu năng hoặc chính sách dữ liệu; vẫn cần giới hạn API và kiểm tra các use case thật.

## 18. Giữ quá trình sinh có thể lặp lại

Muốn hai môi trường sinh output tương đương, cần kiểm soát:

- Phiên bản MBG và các plugin generator.
- Phiên bản driver cùng cách introspect schema.
- Cấu hình runtime, package, tên bảng/cột và model.
- Schema đầu vào được quản lý, không trỏ tùy ý vào database đang thay đổi.
- Quy tắc comment, annotation, định dạng và metadata biến thiên nếu có.
- Toolchain và thứ tự tác vụ build.

Sinh từ một schema khác có thể tạo thay đổi đáng kể dù cấu hình generator không đổi. Đó không tự động là lỗi của target runtime.

Nếu giữ generated code trong repository, xem diff như mã nguồn cần review: thay đổi kiểu nullability, tên method và điều kiện SQL có thể ảnh hưởng tầng gọi. Nếu không giữ generated code, CI phải có đủ đầu vào được quản lý để tái tạo output cần thiết.

Không xem việc regenerate thành công là bằng chứng migration database đã đúng. Schema migration và code generation là hai bước có quan hệ nhưng khác trách nhiệm.

## 19. Không suy hiệu năng từ tên runtime

Dynamic SQL không tự bảo đảm SQL nhanh hơn XML, và XML không tự nhanh hơn DSL. Database xử lý SQL cuối cùng với tham số, index và dữ liệu thực tế.

Khi so sánh, kiểm tra:

- Hai phương án có cùng ngữ nghĩa và cùng số query không?
- SQL cuối và kiểu bind có tương đương không?
- Có tải cùng số cột và số hàng không?
- Cache, transaction và kích thước trang có cùng điều kiện không?
- Chi phí dựng điều kiện trong Java có đáng kể với tải ứng dụng không?

Nếu một runtime làm đội ngũ viết query dễ kiểm tra hơn, đó là lợi ích bảo trì. Nhưng vẫn cần kiểm tra kế hoạch thực thi cho truy vấn quan trọng thay vì biến lợi ích đó thành một cam kết tốc độ không có số đo.

## 20. Chẩn đoán lỗi thường gặp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Generator không thấy JDBC driver | Classpath của tác vụ/plugin generator |
| Output import Dynamic SQL nhưng compile lỗi | Dependency Dynamic SQL và phiên bản API thực tế |
| Output có annotation không tìm thấy | Import chính xác, toolchain và dependency annotation |
| IDE chạy được nhưng CI compile lỗi | Generated source set, annotation processing và thứ tự generate/compile |
| Compile được nhưng mapper XML không chạy | Resource có trong artifact và được factory nạp chưa? |
| Không thấy Example sau khi đổi runtime | Runtime mới có sinh kiểu Example đó không? |
| Thêm `sqlMapGenerator` nhưng không có XML như mong đợi | Runtime có dùng generator thành phần đó không? |
| Class hoặc mapper bị trùng | Hai context/runtime đang ghi cùng package hoặc scan cùng output cũ |
| Plugin generator không có tác dụng | Plugin có hỗ trợ runtime và điểm sinh tương ứng không? |
| Regenerate làm mất sửa đổi tay | Chưa tách ownership generated/manual hoặc hiểu sai cơ chế merge |
| CRUD chạy nhưng sai phạm vi tenant | Mã sinh chưa có chính sách nghiệp vụ cần thiết |

Để khoanh vùng, xác nhận lần lượt: runtime cấu hình, output thực tế, import/dependency, build artifact và factory đăng ký mapper. Sửa đúng tầng thay vì bổ sung ngẫu nhiên dependency hoặc annotation cho đến khi hết lỗi trước mắt.

## 21. Nguyên tắc áp dụng

Chọn target runtime dựa trên phong cách mapper và API mà dự án muốn duy trì, rồi đọc output của một phạm vi nhỏ để xác nhận. Khai báo runtime tường minh và tách công cụ sinh khỏi các phụ thuộc ứng dụng thật sự cần.

Giữ generated code có ranh giới rõ, đưa source/resources vào build đúng cách và kiểm tra mapper từ artifact đã đóng gói. Khi đổi runtime hoặc nâng công cụ, xem đó là thay đổi hợp đồng mã truy cập dữ liệu cần review và kiểm thử, thay vì chỉ là một lần chạy lại generator.