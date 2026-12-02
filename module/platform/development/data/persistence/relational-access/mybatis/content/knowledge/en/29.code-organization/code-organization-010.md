# Tách phần sinh tự động khỏi SQL hoặc mô hình tự viết

Công cụ sinh mã có thể tạo Java model, Mapper interface và SQL cơ bản từ lược đồ database. Với MyBatis, điều này giảm công việc lặp như ánh xạ cột, khai báo CRUD và cập nhật kiểu dữ liệu khi cấu trúc bảng thay đổi. Tuy nhiên, mã sinh không tự biết đầy đủ quy tắc nghiệp vụ, truy vấn báo cáo, yêu cầu phân quyền hoặc ranh giới giao dịch của ứng dụng.

Nếu chỉnh trực tiếp SQL đặc thù và mô hình nghiệp vụ trong các file generator đang sở hữu, lần sinh lại tiếp theo có thể ghi đè, trộn sai hoặc để lại mã không còn đồng bộ. Cách tổ chức đáng tin cậy là xác định rõ phần do công cụ tạo và phần do con người bảo trì, rồi liên kết chúng qua những hợp đồng có chủ ý.

## 1. Phân biệt hai nguồn sự thật

Trong một quy trình hợp lý:

```text
Migration + cấu hình sinh mã + phiên bản công cụ
    → đầu vào để tạo mã truy cập dữ liệu cơ bản.

Yêu cầu nghiệp vụ + thiết kế truy vấn
    → đầu vào của domain model, SQL và adapter tự viết.
```

Generated code là sản phẩm của bộ đầu vào đã xác định. Nếu một lỗi cần được sửa sau mỗi lần sinh, sửa đó chưa nằm ở đúng nguồn sở hữu: có thể cần chỉnh cấu hình, template/plugin generator hoặc chuyển hành vi sang một file tự viết.

Không mặc định mọi dự án đều cần code generation. Một module nhỏ với ít Mapper có thể dễ quản lý hơn bằng SQL tự viết. Ngược lại, khi nhiều bảng có các thao tác cơ bản giống nhau, generator có thể giúp giảm sai sót và giữ mapping đồng đều.

## 2. Công cụ và chế độ sinh quyết định sản phẩm đầu ra

MyBatis Generator có nhiều cấu hình và target runtime. Chúng không tạo đúng một loại bộ file trong mọi trường hợp.

| Kiểu đầu ra | Đặc điểm cần lưu ý |
|---|---|
| Model, Mapper và XML theo kiểu MyBatis cổ điển | Có thể có lớp `Example`, statement CRUD và mapper XML |
| Mã dùng MyBatis Dynamic SQL | Có thể có lớp hỗ trợ mô tả bảng/cột và mapper theo cấu trúc khác, không giống bộ XML cổ điển |
| Generator hoặc template nội bộ | Hành vi ghi đè, merge, đặt tên và cấu trúc phụ thuộc chính công cụ đó |

Các ví dụ trong bài dùng cách tổ chức dễ gặp với target runtime `MyBatis3` và Java client kiểu XML mapper. Không áp nguyên danh sách file này cho một dự án dùng MyBatis Dynamic SQL hoặc một bộ generator khác.

Trước khi xác định ranh giới, cần biết:

- Công cụ tạo những file nào.
- File nào có thể được ghi đè hoặc merge.
- File cũ nào có thể còn sót khi bảng hoặc tên model thay đổi.
- Đầu ra được lưu trong Git hay tạo ở bước build.
- Cấu hình nào ảnh hưởng kiểu Java, tên property và statement.

## 3. Đặt file generated và file tự viết ở hai vùng rõ ràng

Một cấu trúc khi lưu generated code trong repository:

```text
src/main/java/com/example/shop/
├── persistence/
│   └── generated/
│       ├── model/
│       │   ├── OrderRecord.java
│       │   └── OrderRecordExample.java
│       └── mapper/
│           └── OrderRecordMapper.java
└── order/
    ├── domain/
    │   └── Order.java
    └── persistence/
        └── mybatis/
            ├── OrderQueryMapper.java
            ├── OrderWriteMapper.java
            ├── OrderSummaryRow.java
            └── MyBatisOrderRepository.java

src/main/resources/
└── mybatis/
    ├── generated/
    │   └── OrderRecordMapper.xml
    └── order/
        ├── OrderQueryMapper.xml
        └── OrderWriteMapper.xml
```

Các nguyên tắc quan trọng hơn tên package cụ thể:

1. Generator chỉ được cấu hình xuất vào vùng đã dành cho nó.
2. Domain model và SQL đặc thù nằm ngoài vùng đó.
3. Người review có thể nhận biết nhanh file nào được sinh lại.
4. Không có hai file khác nguồn cùng định nghĩa một statement ID.
5. Các vùng cùng được đăng ký và đóng gói đúng trong build.

Nếu muốn giữ mọi thành phần theo miền nghiệp vụ, có thể dùng:

```text
order/persistence/mybatis/generated/
order/persistence/mybatis/custom/
```

Cách này vẫn giữ được ranh giới sở hữu. Không bắt buộc gom mã sinh của toàn ứng dụng vào một package toàn cục.

### Một quy ước sở hữu ngắn gọn

| Vùng | Nguồn thay đổi chính | Được chỉnh trực tiếp? |
|---|---|---|
| `generated/model` | Lược đồ, cấu hình và generator | Theo quy ước, không sửa thủ công |
| `generated/mapper` và XML generated | Generator | Không thêm SQL nghiệp vụ trực tiếp |
| `order/domain` | Quy tắc nghiệp vụ | Có |
| `order/.../OrderQueryMapper` | Thiết kế truy vấn nghiệp vụ | Có |
| Repository adapter | Hợp đồng lưu trữ và chuyển đổi mô hình | Có |

Quy ước không sửa thủ công là lựa chọn thiết kế nhằm giữ khả năng tái tạo. Nếu nhóm có cơ chế tùy biến được generator hỗ trợ rõ ràng, cần ghi nhận phạm vi đó thay vì giả định mọi file luôn an toàn để chỉnh.

## 4. Namespace riêng bảo vệ statement tự viết

Giả sử generator tạo interface:

```text
com.example.shop.persistence.generated.mapper.OrderRecordMapper
```

Namespace XML tương ứng:

```xml
<mapper namespace="com.example.shop.persistence.generated.mapper.OrderRecordMapper">
  <!-- Các statement do generator quản lý -->
</mapper>
```

SQL tìm kiếm đặc thù nên có interface và namespace khác:

```java
package com.example.shop.order.persistence.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderQueryMapper {
    List<OrderSummaryRow> findByCustomer(
        @Param("tenantId") long tenantId,
        @Param("customerId") long customerId,
        @Param("limit") int limit
    );
}
```

```xml
<mapper namespace="com.example.shop.order.persistence.mybatis.OrderQueryMapper">
  <resultMap id="summary"
             type="com.example.shop.order.persistence.mybatis.OrderSummaryRow">
    <id property="id" column="id"/>
    <result property="orderNumber" column="order_number"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="itemCount" column="item_count"/>
  </resultMap>

  <select id="findByCustomer" resultMap="summary">
    SELECT o.id,
           o.order_number,
           o.total_amount,
           COUNT(i.id) AS item_count
    FROM orders o
    LEFT JOIN order_item i
      ON i.order_id = o.id
     AND i.tenant_id = o.tenant_id
    WHERE o.tenant_id = #{tenantId}
      AND o.customer_id = #{customerId}
    GROUP BY o.id, o.order_number, o.total_amount
    ORDER BY o.id DESC
    LIMIT #{limit}
  </select>
</mapper>
```

Ví dụ dùng database hỗ trợ `LIMIT`, chẳng hạn PostgreSQL. `OrderSummaryRow` là DTO tự viết có thuộc tính và kiểu phù hợp; `itemCount` cần kiểu nhận được số đếm tương ứng. Tầng ứng dụng kiểm tra tenant, quyền truy cập và giới hạn trước khi gọi query.

Query trả projection có `itemCount`, không phải một hàng đơn lẻ của bảng `orders`. Vì vậy, ép kết quả này vào model generated chỉ để tái sử dụng một lớp có sẵn sẽ làm hợp đồng dữ liệu khó hiểu.

### Đừng dùng cùng namespace rồi trông chờ hai file tự hợp tác

MyBatis có thể nạp nhiều resource, nhưng việc chia statement của một namespace giữa file generated và file tự viết làm quyền sở hữu dễ nhập nhằng. Nếu có ID trùng, cấu hình có thể lỗi; nếu generator đổi statement hoặc fragment, SQL tự viết có thể bị ảnh hưởng.

Namespace riêng tạo một ranh giới rõ hơn. Nếu dự án cố ý chia một namespace, cần có quy tắc không trùng ID và kiểm chứng cơ chế nạp, chứ không chỉ dựa vào hai tên file khác nhau.

## 5. Model generated không tự trở thành domain model

Một model sinh từ bảng thường phản ánh:

- Tên và kiểu cột.
- Nullability theo cách generator diễn giải.
- Getter/setter và các thuộc tính lưu trữ.
- Những lựa chọn kiểu Java trong cấu hình.

Nó thường không phản ánh đầy đủ:

- Trạng thái nào được phép chuyển tiếp.
- Ai được thay đổi dữ liệu.
- Một aggregate gồm những thành phần nào.
- Những bất biến cần giữ khi gọi nhiều thao tác.
- Dữ liệu nào được phép nhận từ API hoặc trả cho client.

Do đó, tránh mặc định dùng một lớp generated cho cả request body, domain object, kết quả JOIN và response API.

### Chuyển đổi tường minh ở adapter khi cần

Ví dụ một domain object đã được kiểm tra nghiệp vụ có thể được chuyển thành model lưu trữ:

```java
private OrderRecord toRecord(NewOrder order) {
    OrderRecord row = new OrderRecord();
    row.setTenantId(order.tenantId());
    row.setCustomerId(order.customerId());
    row.setOrderNumber(order.orderNumber());
    row.setStatus(order.status().name());
    row.setTotalAmount(order.totalAmount());
    return row;
}
```

Ví dụ giả định generator đã tạo đúng các property và kiểu này. Nếu bảng lưu mã trạng thái khác tên enum, phải dùng quy ước chuyển đổi tương ứng; không tự chọn `.name()` khi đó không phải hợp đồng lưu trữ.

Adapter có thể gọi mapper generated cho thao tác phù hợp, rồi chuyển kết quả hoặc generated key về mô hình ứng dụng theo hợp đồng. Key generation cần được cấu hình rõ; không mặc định gọi INSERT là object luôn được điền ID theo cùng một cách trên mọi database và mọi cấu hình generator.

### Không nhất thiết phải bọc tất cả model generated

Một ứng dụng CRUD đơn giản có thể chấp nhận dùng model generated trong một phạm vi nội bộ rộng hơn. Quyết định cần dựa trên mức độ ổn định của hợp đồng, không chỉ trên mong muốn có thêm lớp.

Điều nên tránh là để một thay đổi kỹ thuật như đổi kiểu JDBC của một cột vô tình trở thành thay đổi API công khai trên toàn hệ thống mà không được nhận biết.

## 6. Kế thừa hay composition?

### Kế thừa model generated

Tạo `Order extends OrderRecord` có vẻ giúp thêm hành vi mà không sửa file sinh. Tuy nhiên:

- Generated setter có thể cho phép bỏ qua bất biến của `Order`.
- Cấu trúc domain phụ thuộc chặt vào cấu trúc bảng.
- Khi generator đổi hierarchy hoặc kiểu property, domain cũng bị tác động.
- Các phương thức hoặc mapping được sinh có thể vẫn nhận/trả `OrderRecord`, không tự trả subclass nghiệp vụ.

Kế thừa không bị cấm, nhưng không nên được xem là cách tự động có domain model tốt.

### Kế thừa Mapper interface generated

Một custom interface có thể mở rộng interface khác trong Java, nhưng việc phân giải mapped statement, namespace, đăng ký và các annotation phải được kiểm chứng đúng với cách MyBatis đang cấu hình. Không giả định mọi phương thức inherited luôn được nhân bản sang namespace mới.

Nếu không cần một hợp đồng kế thừa cụ thể, để adapter phối hợp hai mapper thường dễ đọc hơn:

```text
MyBatisOrderRepository
    → OrderRecordMapper cho CRUD phù hợp
    → OrderWriteMapper cho cập nhật có điều kiện nghiệp vụ
    → OrderQueryMapper cho truy vấn đặc thù
```

Cách này làm rõ thao tác nào do generator cung cấp và thao tác nào do nhóm tự bảo trì.

## 7. SQL generated vẫn cần được đánh giá theo use case

### Primary key không luôn bao gồm tenant

Một phương thức kiểu `selectByPrimaryKey(id)` có thể chỉ lọc theo khóa chính được introspect. Nếu chính sách truy cập yêu cầu thêm `tenant_id`, không mặc định generator đã biết chính sách đó.

Có thể cần một truy vấn tự viết có điều kiện tenant, hoặc một cấu hình sinh mã và hợp đồng dữ liệu phù hợp. Không đưa phương thức generated trực tiếp vào use case chỉ vì tên của nó có vẻ đúng.

### Update selective không đồng nghĩa mọi ý định cập nhật

Trong nhiều kiểu mã sinh, thao tác “selective” bỏ qua những property có giá trị null. Điều đó khác với yêu cầu đặt một cột về SQL NULL.

Một request muốn xóa ghi chú không thể luôn được biểu diễn bằng cách truyền một model có `note = null` vào phương thức selective. Hợp đồng patch cần phân biệt “không thay đổi” và “xóa giá trị”, rồi chọn SQL phù hợp.

### Điều kiện Example có thể rộng hơn mong muốn

Với kiểu mã có lớp `Example`, một điều kiện rỗng hoặc thiếu tenant có thể tạo truy vấn/cập nhật phạm vi lớn. Generator không tự biết đâu là điều kiện tối thiểu của từng use case.

Service hoặc repository cần giới hạn các thao tác được phép. Không truyền nguyên một cấu trúc điều kiện do client tùy ý điều khiển vào tầng lưu trữ.

### Optimistic locking là hợp đồng riêng

Nếu ứng dụng cần `WHERE version = expectedVersion` và tăng version, cần xác định SQL hoặc cấu hình generator có thực hiện đúng không. Một method `updateByPrimaryKey` thông thường không tự chứng minh rằng cạnh tranh đồng thời đã được xử lý.

Các thao tác chuyên biệt như giữ tồn kho có điều kiện hoặc chuyển trạng thái thường xứng đáng có SQL tự viết rõ ràng.

## 8. Đăng ký và đóng gói cả hai vùng

Một cấu hình quét Mapper có thể chỉ rõ hai vùng:

```java
@MapperScan(basePackages = {
    "com.example.shop.persistence.generated.mapper",
    "com.example.shop.order.persistence.mybatis"
})
```

Các package được quét cần chứa đúng các interface Mapper hoặc có tiêu chí lọc phù hợp. Đừng quét mọi interface trong domain/application chỉ để chắc chắn “không bỏ sót”.

Nếu XML đều nằm dưới `mybatis`, cấu hình resource có thể là:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/**/*.xml
```

Nạp interface và nạp XML là hai việc khác nhau. Cần kiểm tra generated XML có nằm trong classpath của artifact và namespace có đúng interface generated sau khi đổi cấu hình tên package.

### Nếu sinh ở thư mục build

Một lựa chọn khác là:

```text
build hoặc target/
├── generated-sources/mybatis/
└── generated-resources/mybatis/
```

Khi đó build phải:

- Chạy generator trước bước compile cần mã đó.
- Đăng ký Java source root sinh ra.
- Đưa resource XML sinh ra vào runtime classpath.
- Tạo đầu ra nhất quán trên máy phát triển và CI.

Không vừa compile một bản generated đã lưu trong `src` vừa compile bản cùng package/class tạo trong thư mục build. Điều đó có thể gây trùng class hoặc làm IDE và CI sử dụng hai bản khác nhau.

## 9. Chọn lưu generated code hay tạo ở mỗi build

| Lựa chọn | Lợi ích | Yêu cầu cần giải quyết |
|---|---|---|
| Lưu trong Git | Diff dễ review; build không cần introspect database mỗi lần | Có quy trình regenerate và kiểm tra file generated khớp nguồn |
| Tạo trong build | Không lưu nhiều file lặp; đầu ra được tạo theo quy trình | Môi trường sinh tái lập, nguồn lược đồ ổn định, source/resource roots đúng |

Không có lựa chọn mặc định đúng cho mọi nhóm. Quan trọng là có một nguồn đầu ra chính và có thể giải thích quy trình build từ checkout sạch.

Nếu lưu generated code, người review vẫn nên nhìn các thay đổi liên quan. Một diff “toàn bộ là generated” vẫn có thể cho thấy model đổi từ nullable sang primitive, trường bị loại bỏ, hoặc method ghi dữ liệu đổi hành vi.

Nếu tạo trong build, tránh introspect trực tiếp database production để quyết định mã sẽ được compile. Một database tham chiếu được xây từ migration đã kiểm soát thường là đầu vào có thể tái tạo và kiểm chứng tốt hơn.

## 10. Quy trình regenerate an toàn về quyền sở hữu

### Bước 1: xác định bộ đầu vào

Ghi nhận và kiểm soát:

- Phiên bản generator và các plugin/template.
- Cấu hình target runtime.
- Quy tắc đặt tên, type resolver, danh sách bảng/cột.
- Database tham chiếu, schema/catalog và driver JDBC cần thiết.
- Những migration tạo nên cấu trúc được introspect.

Không đặt credential nhạy cảm vào file cấu hình được commit. Cách cấp thông tin kết nối cần phù hợp môi trường build của dự án.

### Bước 2: sinh vào vùng chỉ thuộc generator

Có thể sinh vào một thư mục tạm hoặc một output root chuyên dụng để kiểm tra diff trước khi đưa vào vị trí chính. Không chọn một thư mục cha chứa cả SQL tự viết làm vùng dọn sạch đầu ra.

Quy trình cần xử lý file cũ không còn được tạo. Chỉ ghi đè file có tên trùng chưa chắc loại bỏ một model đã bị đổi tên hoặc một mapper của bảng đã bỏ.

### Bước 3: xem diff theo tác động

Các câu hỏi cần trả lời:

- Kiểu Java nào thay đổi và vì sao?
- Cột nào được thêm, đổi tên hoặc mất?
- Statement nào thay tham số hoặc mapping?
- Có method mới làm rộng phạm vi ghi dữ liệu không?
- Generated key, enum, JSON hoặc timestamp còn được xử lý theo quy ước không?
- File tự viết có bị thay đổi ngoài ý muốn không?

### Bước 4: cập nhật adapter và SQL tự viết có chủ ý

Generated model đổi property có thể làm adapter không compile; đây là tín hiệu hữu ích về điểm phụ thuộc. Một custom query dùng `SELECT *` hoặc tham chiếu fragment generated có thể không có tín hiệu rõ như vậy, nên vẫn cần kiểm chứng riêng.

### Bước 5: compile và kiểm tra tích hợp phù hợp

Compile phát hiện liên kết Java sai, nhưng không chứng minh mapper XML hoặc SQL đúng. Cần kiểm tra factory nạp được statement, mapping hoạt động và các use case bị ảnh hưởng vẫn đúng.

### Bước 6: kiểm tra tính lặp lại

Với cùng đầu vào, chạy lại quá trình sinh không nên tạo thay đổi ngoài ý muốn. Nếu timestamp, thứ tự introspection hoặc định dạng khiến diff luôn dao động, cần xem cấu hình hoặc quy trình để giảm nhiễu và làm review có ý nghĩa.

## 11. Không dựa hoàn toàn vào merge của generator

Một số chế độ hoặc công cụ có thể merge XML và giữ một phần nội dung tùy biến. Điều này không phải lời bảo đảm rằng mọi chỉnh sửa thủ công đều được giữ đúng qua mọi phiên bản.

Hành vi có thể phụ thuộc:

- Loại file và cách công cụ xử lý Java/XML.
- Comment hoặc marker nhận diện phần được sinh.
- Cấu hình ghi đè, plugin hoặc cách gọi generator.
- Thay đổi tên statement, namespace và cấu trúc model.

Không xóa marker chỉ để file gọn hơn nếu công cụ dùng marker để nhận diện nội dung generated. Cũng không dựa vào một lần merge thành công để kết luận mọi lần regenerate sau đều an toàn.

Tách custom SQL sang namespace và file riêng làm ranh giới ít phụ thuộc hơn vào thuật toán merge. Các điểm mở rộng chính thức của generator có thể được dùng khi nhóm cần tạo thêm hành vi lặp trên nhiều bảng; khi đó chính plugin/template là mã cần được bảo trì và kiểm chứng.

## 12. Cẩn trọng khi chia sẻ fragment và resultMap generated

Một custom XML có thể tham chiếu fragment hoặc resultMap trong namespace generated. Việc này giảm lặp nhưng tạo dependency vào sản phẩm của generator.

Rủi ro gồm:

- Generator đổi ID fragment hoặc danh sách cột.
- Thêm cột làm query custom nhận dữ liệu không cần thiết.
- Một alias hoặc cách JOIN khiến tên cột không còn phù hợp.
- Model generated không còn tương ứng projection tự viết.

Nếu query custom cần một hình dạng kết quả ổn định, `resultMap` riêng thường giúp hợp đồng rõ hơn. Nếu chọn tái sử dụng, hãy xem fragment/resultMap đó như một dependency có phiên bản và kiểm tra sau mỗi lần sinh lại.

Tách namespace cũng liên quan đến second-level cache. Đọc bằng custom mapper và ghi bằng generated mapper không tự làm mọi cache liên quan được vô hiệu hóa theo bảng. Nếu dùng cache, cần thiết kế chính sách đọc/ghi và chia sẻ cache có chủ ý; không coi việc hai mapper cùng truy cập `orders` là đủ.

## 13. Kiểm chứng tập trung vào phần có ý nghĩa

Không cần viết test cho từng getter/setter generated chỉ để lặp lại mã công cụ đã tạo. Các kiểm chứng có giá trị hơn gồm:

- Checkout sạch có thể compile hoặc regenerate theo quy trình được chọn.
- Cấu hình nạp được cả mapper generated lẫn custom mà không trùng statement.
- Một số CRUD tiêu biểu bind và ánh xạ đúng trên database phù hợp.
- Adapter chuyển model lưu trữ và domain model đúng.
- Custom SQL vẫn hoạt động sau thay đổi lược đồ/generator.
- Generated key, nullable field và `TypeHandler` quan trọng hoạt động đúng.
- Các thao tác cần tenant, version hoặc cập nhật có điều kiện không bị bỏ điều kiện.
- Chạy lại generator không thay đổi file tự viết.

Đối với migration đổi kiểu hoặc bỏ cột, kiểm tra cả đường nâng cấp dữ liệu trước khi introspect sinh mã mới. Generator phản ánh cấu trúc mà nó nhìn thấy; nó không tự xác nhận database đã được nâng cấp đúng ở mọi môi trường.

## 14. Những dấu hiệu ranh giới chưa rõ

| Dấu hiệu | Cách cải thiện |
|---|---|
| Mỗi lần sinh phải chép lại vài method nghiệp vụ | Chuyển chúng sang mapper/adapter tự viết hoặc điểm mở rộng generator có kiểm soát |
| Có nhiều bản sao generated khác nhau trong source và build | Chọn một nguồn đầu ra được compile và đóng gói |
| Domain kế thừa model chỉ để tránh mapping | Đánh giá lại bất biến và dependency; cân nhắc composition |
| SQL custom biến mất sau regenerate | Tách output root và namespace sở hữu |
| Service lộ model generated tới API ngoài ý muốn | Xác định projection/DTO hoặc adapter cần thiết |
| File generated thay đổi ở mọi lần chạy dù schema không đổi | Kiểm soát phiên bản, cấu hình và yếu tố gây diff không ổn định |
| Generated CRUD được dùng dù thiếu tenant/version | Thêm hợp đồng và SQL phù hợp với use case |

Generator nên giảm công việc lặp, còn SQL và mô hình tự viết thể hiện những quyết định mà lược đồ không thể tự mô tả. Khi hai phần có vùng sở hữu, namespace và quy trình kiểm chứng rõ ràng, nhóm có thể sinh lại mã mà vẫn giữ được chủ động với SQL và quy tắc nghiệp vụ của MyBatis.