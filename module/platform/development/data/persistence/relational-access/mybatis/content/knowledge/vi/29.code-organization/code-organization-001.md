# Đặt Mapper và SQL theo miền nghiệp vụ

Khi ứng dụng còn nhỏ, một package `mapper` và một thư mục `sql` có thể đủ để tìm mọi truy vấn. Khi số chức năng tăng lên, cách tổ chức này dễ tạo ra các lớp như `CommonMapper`, `SystemMapper` hoặc một `OrderMapper` chứa cả đơn hàng, tồn kho, báo cáo và thanh toán. Người sửa một chức năng phải tìm qua nhiều nơi và khó xác định ai sở hữu một câu SQL.

Với MyBatis, SQL là một phần quan trọng của mã ứng dụng. Tổ chức Mapper và XML theo miền nghiệp vụ giúp người đọc đi từ chức năng đến interface, câu SQL, tham số, `resultMap` và kiểm thử liên quan. Mục tiêu là có ranh giới dễ hiểu và dễ thay đổi, không phải tạo thật nhiều package hoặc buộc mỗi bảng phải có một Mapper riêng.

## 1. Bắt đầu từ năng lực nghiệp vụ

Miền nghiệp vụ là một nhóm khái niệm và hành vi có quan hệ chặt chẽ, chẳng hạn:

- **Đơn hàng:** tạo đơn, xem chi tiết, chuyển trạng thái, lưu các dòng hàng.
- **Danh mục:** quản lý sản phẩm và thông tin mô tả.
- **Tồn kho:** số lượng khả dụng, giữ hàng và hoàn giữ hàng.
- **Thanh toán:** ghi nhận giao dịch thanh toán và trạng thái xử lý.
- **Báo cáo:** tổng hợp số liệu theo các mục tiêu phân tích cụ thể.

Các tên này xuất phát từ công việc của hệ thống. Chúng có thể khác nhau giữa các dự án; không nên lấy một danh sách package cố định áp vào mọi ứng dụng.

Một miền có thể làm việc với nhiều bảng. Ví dụ `orders` và `order_item` cùng phục vụ việc lưu một đơn hàng; bắt buộc tách thành hai Mapper chỉ vì có hai bảng chưa chắc làm mã rõ hơn.

Ngược lại, một bảng có thể được nhiều truy vấn đọc từ các góc nhìn khác nhau. Việc một truy vấn JOIN tới bảng của miền khác không tự làm nó trở thành một truy vấn “dùng chung”. Cần xác định chức năng nào chịu trách nhiệm về ý nghĩa và đầu ra của truy vấn đó.

## 2. Cấu trúc thư mục có thể bắt đầu nhỏ

Ví dụ dưới đây là một ứng dụng Spring Boot dùng MyBatis. Các package được nhóm theo chức năng, còn mã truy cập dữ liệu nằm trong phần persistence của mỗi chức năng.

```text
src/main/java/com/example/shop/
├── order/
│   ├── application/
│   │   └── OrderService.java
│   ├── domain/
│   │   └── Order.java
│   └── persistence/
│       └── mybatis/
│           ├── OrderMapper.java
│           ├── OrderSearchCriteria.java
│           └── OrderSummaryRow.java
├── inventory/
│   ├── application/
│   │   └── InventoryService.java
│   └── persistence/
│       └── mybatis/
│           └── InventoryMapper.java
├── catalog/
│   └── persistence/
│       └── mybatis/
│           └── ProductMapper.java
├── reporting/
│   └── sales/
│       └── persistence/
│           └── mybatis/
│               └── SalesReportMapper.java
└── configuration/
    └── MyBatisConfiguration.java

src/main/resources/
└── mybatis/
    ├── order/
    │   └── OrderMapper.xml
    ├── inventory/
    │   └── InventoryMapper.xml
    ├── catalog/
    │   └── ProductMapper.xml
    └── reporting/
        └── sales/
            └── SalesReportMapper.xml
```

Cấu trúc này cho thấy cả Java interface và XML thuộc miền nào. Không bắt buộc cây resource phải giống hoàn toàn cây package Java. Điều bắt buộc về kỹ thuật nằm ở cách MyBatis nạp resource và liên kết namespace với interface.

Các thư mục `domain` hoặc `application` chỉ nên tồn tại khi có trách nhiệm thực sự. Một chức năng đơn giản không cần tạo trước nhiều tầng rỗng. Ngược lại, nếu domain model có hành vi nghiệp vụ đáng kể, không nên biến nó thành nơi chứa mọi chi tiết JDBC chỉ để giảm số lượng lớp.

### Tổ chức theo miền và tổ chức theo tầng có thể kết hợp

Cách tổ chức này vẫn có service, mapper và đối tượng dữ liệu. Điểm khác là các thành phần của một chức năng nằm gần nhau:

```text
order/application
order/domain
order/persistence/mybatis
```

Khi sửa cách tìm đơn hàng, người đọc bắt đầu ở miền `order`, thay vì đi qua ba thư mục toàn cục `service`, `mapper`, `dto` chứa mã của toàn ứng dụng.

## 3. Hợp đồng giữa Mapper interface và XML

Giả sử interface:

```java
package com.example.shop.order.persistence.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderSummaryRow> search(
        @Param("criteria") OrderSearchCriteria criteria
    );

    int changeStatus(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId,
        @Param("expectedStatus") String expectedStatus,
        @Param("newStatus") String newStatus
    );
}
```

XML phải có namespace tương ứng với tên đầy đủ của interface:

```xml
<mapper namespace="com.example.shop.order.persistence.mybatis.OrderMapper">
  <!-- Các statement của OrderMapper -->
</mapper>
```

Với cách dùng Mapper interface thông thường, các điểm cần giữ nhất quán là:

| Thành phần | Ví dụ | Quy tắc |
|---|---|---|
| Interface | `com.example.shop.order.persistence.mybatis.OrderMapper` | Được đăng ký với MyBatis |
| Namespace XML | Cùng tên đầy đủ của interface | Không dựa vào tên file để thay thế namespace |
| Method | `search` | Tương ứng statement ID `search` |
| Statement ID đầy đủ | `com.example.shop.order.persistence.mybatis.OrderMapper.search` | Định danh statement trong cấu hình |
| Tham số có tên | `@Param("criteria")` | SQL truy cập qua `criteria.*` |
| Kiểu kết quả | `OrderSummaryRow` | Phù hợp các cột và ánh xạ kết quả |

Tên file `OrderMapper.xml` là quy ước hữu ích để tìm kiếm. MyBatis không dùng riêng tên file để suy ra namespace hoặc tự sửa namespace khi di chuyển package.

Không nên overload nhiều phương thức Mapper có cùng tên rồi kỳ vọng chúng tự chọn các SQL khác nhau dựa trên kiểu tham số. Trong cách ánh xạ statement thông thường, ID dựa trên tên phương thức, không phải một chữ ký overload Java đầy đủ. Hãy đặt tên khác nhau khi ý nghĩa truy vấn khác nhau.

## 4. SQL phản ánh chức năng, không chỉ tên bảng

Ví dụ XML cho Mapper trên:

```xml
<mapper namespace="com.example.shop.order.persistence.mybatis.OrderMapper">
  <resultMap id="orderSummary"
             type="com.example.shop.order.persistence.mybatis.OrderSummaryRow">
    <id property="id" column="id"/>
    <result property="orderNumber" column="order_number"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
    <result property="createdAt" column="created_at"/>
  </resultMap>

  <sql id="summaryColumns">
    id, order_number, status, total_amount, created_at
  </sql>

  <select id="search" resultMap="orderSummary">
    SELECT <include refid="summaryColumns"/>
    FROM orders
    WHERE tenant_id = #{criteria.tenantId}
    <if test="criteria.status != null">
      AND status = #{criteria.status}
    </if>
    ORDER BY created_at DESC, id DESC
    LIMIT #{criteria.limit} OFFSET #{criteria.offset}
  </select>

  <update id="changeStatus">
    UPDATE orders
    SET status = #{newStatus}
    WHERE tenant_id = #{tenantId}
      AND id = #{orderId}
      AND status = #{expectedStatus}
  </update>
</mapper>
```

Ví dụ phân trang dùng cú pháp `LIMIT ... OFFSET ...` của database hỗ trợ cú pháp này, chẳng hạn PostgreSQL. Dự án dùng database khác cần chọn cú pháp phù hợp. `OrderSearchCriteria` cung cấp các thuộc tính đọc được bởi MyBatis: `tenantId`, `status`, `limit`, `offset`; `OrderSummaryRow` cung cấp các thuộc tính theo `resultMap`.

Tầng nhận yêu cầu hoặc service cần kiểm tra `limit`, `offset`, trạng thái và tenant trước khi gọi Mapper. Tenant phải đến từ ngữ cảnh đã được xác thực hoặc được kiểm tra quyền, không chỉ được tin vì nó nằm trong một DTO.

### 4.1. Vì sao dùng criteria riêng?

Một đối tượng tìm kiếm thể hiện đầu vào của truy vấn. Nó có thể chứa bộ lọc và phân trang mà domain object `Order` không có lý do phải chứa.

Không nên tái sử dụng một đối tượng đơn hàng vừa để nhận dữ liệu tạo đơn, vừa làm bộ lọc tìm kiếm, vừa nhận kết quả JOIN chỉ vì các trường có vẻ gần nhau. Các mục đích này có quy tắc hợp lệ khác nhau.

Với chỉ một hoặc hai giá trị, `@Param` trực tiếp có thể rõ hơn một lớp criteria. Chỉ tách lớp khi nó gom được một hợp đồng có ý nghĩa.

### 4.2. Vì sao kết quả tìm kiếm có Row hoặc projection riêng?

Danh sách đơn hàng thường cần một phần dữ liệu: mã đơn, tổng tiền, trạng thái, thời gian tạo. Nó không nhất thiết cần một domain object đầy đủ với toàn bộ dòng hàng và hành vi.

`OrderSummaryRow` thể hiện hình dạng dữ liệu truy vấn. Service có thể chuyển nó sang DTO của API nếu ranh giới ứng dụng yêu cầu. Không bắt buộc tạo thêm một bản sao DTO cho mỗi tầng nếu chúng không có sự khác biệt thực sự về hợp đồng.

### 4.3. SQL chứa điều kiện đồng thời, service chứa quyết định nghiệp vụ

Điều kiện `status = #{expectedStatus}` giúp phát hiện trạng thái đã thay đổi trước khi cập nhật. Service vẫn cần quyết định chuyển trạng thái nào được phép và xử lý trường hợp không cập nhật được dòng nào.

Với executor thực thi ngay thông thường, số dòng trả về có thể hỗ trợ kiểm tra cập nhật có điều kiện. Khi dùng BATCH, không được mặc định giá trị trả về ngay từ Mapper là số dòng thực thi cuối cùng; kết quả cần được xử lý theo vòng đời batch phù hợp.

Việc đặt SQL trong miền `order` không tự biến mọi quyết định trạng thái thành trách nhiệm của Mapper. Mapper làm việc với lưu trữ; quy tắc chuyển trạng thái cần có nơi sở hữu rõ ràng trong mã nghiệp vụ.

## 5. Đặt truy vấn JOIN ở miền nào?

Một câu JOIN không nhất thiết phải sống trong một package `common` hoặc `join`. Hãy bắt đầu từ mục đích của truy vấn và người sở hữu hợp đồng trả về.

| Truy vấn | Vị trí hợp lý để bắt đầu |
|---|---|
| Chi tiết đơn hàng gồm các dòng hàng | Mapper hoặc query component của miền đơn hàng |
| Tồn kho khả dụng theo sản phẩm và kho | Miền tồn kho |
| Tổng doanh thu theo ngày | Chức năng báo cáo doanh thu |
| Danh sách sản phẩm để hiển thị catalog | Miền danh mục |
| Lịch sử xử lý thanh toán của một đơn | Miền thanh toán hoặc chức năng truy vấn được xác định rõ |

Ví dụ báo cáo doanh thu có thể đọc `orders`, `order_item` và thông tin sản phẩm. Nếu đầu ra phục vụ báo cáo, đặt trong `SalesReportMapper` giúp hợp đồng, quyền sở hữu và kiểm thử rõ hơn là thêm phương thức vào `OrderMapper` chỉ vì `orders` xuất hiện đầu tiên trong SQL.

### Phân biệt dữ liệu hiện tại và dữ liệu lịch sử

Một chi tiết đơn hàng có thể cần tên sản phẩm tại thời điểm mua. JOIN sang tên sản phẩm hiện tại trong catalog có thể trả dữ liệu khác ý nghĩa, dù phép JOIN đúng về khóa ngoại.

Ranh giới nghiệp vụ giúp đặt câu hỏi đúng: tên cần hiển thị là snapshot đã lưu trong dòng hàng hay tên hiện tại? Người sở hữu chức năng đơn hàng cần quyết định hợp đồng đó trước khi chọn bảng và vị trí đặt SQL.

### Ranh giới đọc và ghi không nhất thiết giống nhau

Một query phục vụ màn hình có thể đọc dữ liệu từ nhiều khu vực. Điều đó không có nghĩa Mapper của màn hình nên được phép ghi mọi bảng mà nó đọc.

Đối với dữ liệu ghi, cần xác định miền nào chịu trách nhiệm về bất biến và các thao tác cập nhật. Một `ReportMapper` có thể JOIN bảng tồn kho, nhưng không vì thế mà trở thành nơi cập nhật số lượng tồn kho.

Nếu hệ thống áp dụng ranh giới module nghiêm ngặt, việc đọc trực tiếp bảng của module khác cũng cần tuân theo hợp đồng kiến trúc. Tổ chức thư mục không thay thế quyết định đó.

## 6. Khi nào tách một Mapper thành nhiều Mapper?

Bắt đầu bằng `OrderMapper` là hợp lý nếu nó còn gọn và phục vụ một nhóm chức năng thống nhất. Khi lớn lên, có thể tách theo trách nhiệm:

```text
order/persistence/mybatis/
├── OrderCommandMapper.java
├── OrderQueryMapper.java
├── OrderItemMapper.java
└── OrderExportMapper.java
```

Không nhất thiết phải tạo đủ bốn lớp. Các dấu hiệu đáng cân nhắc tách gồm:

- Các nhóm phương thức thay đổi vì những lý do khác nhau.
- Một Mapper có quá nhiều dạng kết quả và dependency khó theo dõi.
- Truy vấn xuất dữ liệu hoặc báo cáo có đặc điểm hiệu năng khác truy vấn giao dịch.
- Nhiều nhóm phát triển thường xuyên xung đột trên cùng file XML.
- Quyền sở hữu nghiệp vụ của các nhóm SQL không còn giống nhau.

Tách `CommandMapper` và `QueryMapper` là một cách tổ chức mã, không tự đồng nghĩa hệ thống phải triển khai đầy đủ một kiến trúc CQRS hay hai kho dữ liệu.

Ngược lại, tách mỗi phương thức thành một Mapper riêng làm tăng số file mà không chắc tăng độ rõ. Hãy giữ một đơn vị có đủ sự gắn kết để người đọc hiểu được lý do nó tồn tại.

### Tách XML cũng làm thay đổi namespace

Khi chuyển phương thức từ `OrderMapper` sang `OrderQueryMapper`, statement ID đầy đủ thay đổi theo interface mới. Cần cập nhật XML, những chỗ gọi bằng ID chuỗi, tham chiếu fragment hoặc cache nếu có.

Di chuyển chỉ file XML sang thư mục mới thường không làm đổi statement ID nếu namespace giữ nguyên và resource vẫn được nạp. Hai loại thay đổi này cần được phân biệt khi refactor.

## 7. Đăng ký Mapper và nạp XML là hai việc khác nhau

Ví dụ cấu hình Spring:

```java
package com.example.shop.configuration;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan(basePackages = {
    "com.example.shop.order.persistence.mybatis",
    "com.example.shop.inventory.persistence.mybatis",
    "com.example.shop.catalog.persistence.mybatis",
    "com.example.shop.reporting.sales.persistence.mybatis"
})
public class MyBatisConfiguration {
}
```

Các package quét nên chứa đúng các interface cần đăng ký làm Mapper. Nếu package đó có cả các interface không phải Mapper, cần tổ chức lại hoặc thêm tiêu chí lọc thích hợp thay vì đăng ký mọi interface một cách vô ý.

Cấu hình resource cho MyBatis Spring Boot có thể là:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/**/*.xml
```

Trong ví dụ này:

- `@MapperScan` đăng ký các Mapper interface.
- `mapper-locations` giúp factory nạp XML nằm trong cây resource đã chọn.
- Namespace và statement ID liên kết lời gọi interface với SQL.

Không thể sửa lỗi thiếu SQL chỉ bằng việc tăng phạm vi quét interface nếu XML chưa được nạp. Cũng không thể gọi một interface chưa được đăng ký chỉ vì XML của nó đã nằm đúng thư mục.

### Một số lỗi thường gặp

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Không tạo được bean Mapper | Package scan, cấu hình factory, tiêu chí lọc |
| `Invalid bound statement` | Namespace, method/ID, XML đã được nạp chưa |
| Trùng statement ID | Resource được nạp nhiều lần hoặc khai báo trùng namespace/ID |
| Chỉ lỗi sau khi đóng gói | XML có nằm trong classpath của artifact hay chỉ tồn tại trong source tree |
| Mapper gọi nhầm datasource | Mapper scan đang gắn với `SqlSessionFactory` nào |

Với nhiều datasource hoặc nhiều `SqlSessionFactory`, mỗi nhóm Mapper cần được gắn với factory phù hợp, chẳng hạn qua cấu hình `sqlSessionFactoryRef` của `@MapperScan`. Ranh giới miền nghiệp vụ và ranh giới database có thể liên quan nhưng không nhất thiết trùng nhau.

## 8. Giao dịch được tổ chức quanh use case

Một nghiệp vụ như đặt hàng có thể cần:

```text
Bắt đầu giao dịch
    → giữ tồn kho
    → tạo đơn hàng
    → lưu dòng hàng
    → hoàn tất giao dịch
```

Việc `OrderMapper.xml` và `InventoryMapper.xml` nằm ở hai thư mục không tạo ra hai giao dịch. Với Spring và MyBatis-Spring, ranh giới giao dịch thường nằm ở phương thức service hoặc lớp điều phối use case.

Một cách tổ chức khi cần giữ ranh giới module là:

```text
checkout/application/CheckoutService
    → inventory/application/InventoryService
        → InventoryMapper
    → order/application/OrderService
        → OrderMapper
```

Service điều phối gọi API ứng dụng của từng miền; các Mapper có thể được xem là chi tiết triển khai của miền sở hữu. Khi ứng dụng đơn giản hơn, service gọi nhiều Mapper trực tiếp vẫn có thể là lựa chọn hợp lý nếu dependency và trách nhiệm được thống nhất rõ.

Muốn các thao tác cùng tham gia một giao dịch cục bộ, cấu hình datasource, transaction manager, factory và propagation phải tương thích. Một annotation `@Transactional` không tự ghép hai database độc lập thành một giao dịch nguyên tử.

Mapper không nên tự mở `SqlSession` rồi commit ở giữa use case đang được Spring quản lý. Điều đó làm ranh giới giao dịch trở nên khó hiểu và có thể khiến thao tác được commit dù nghiệp vụ tổng thể thất bại.

## 9. Chia sẻ mã SQL mà vẫn giữ quyền sở hữu

### Fragment trong cùng miền

Một fragment như `summaryColumns` trong ví dụ thuộc hợp đồng đọc đơn hàng. Đặt gần các query dùng nó giúp thay đổi và kiểm thử thuận tiện.

Có thể dùng `<sql>` và `<include>` để giảm lặp phần SQL có ý nghĩa thống nhất. Tuy nhiên, không cần trích mọi chuỗi xuất hiện hai lần thành fragment dùng chung. Một thay đổi nhỏ cho một màn hình không nên vô tình đổi nhiều chức năng chỉ vì chúng dùng chung một fragment quá tổng quát.

### Fragment qua namespace

MyBatis cho phép tham chiếu fragment bằng ID đầy đủ. Khi dùng qua namespace, phải nhận thức rằng đã tạo dependency giữa các Mapper. Di chuyển hoặc đổi tên fragment có thể làm hỏng một miền khác.

Chỉ chia sẻ khi các bên thực sự muốn cùng chịu một hợp đồng thay đổi. Nếu hai câu SQL giống nhau ở hiện tại nhưng có lý do nghiệp vụ khác nhau, giữ riêng có thể dễ bảo trì hơn.

### Cấu hình kỹ thuật dùng chung

Các thành phần như cấu hình MyBatis, interceptor tracing và một số `TypeHandler` có quy ước thống nhất toàn ứng dụng có thể nằm ở phần cấu hình hoặc hạ tầng chung.

Một `TypeHandler` mã hóa enum đặc thù của đơn hàng lại có thể thuộc miền đơn hàng. Không đưa mọi class có chữ `Handler` hoặc mọi DTO vào một thư mục `common` chỉ vì nó có vẻ kỹ thuật.

### Cache liên quan tới namespace

Second-level cache của MyBatis gắn với cấu hình namespace và có thể được chia sẻ có chủ ý qua `cache-ref`. Chia Mapper thành nhiều namespace không tự làm invalidation giữa chúng trở nên đầy đủ.

Ví dụ `OrderQueryMapper` cache một kết quả đọc từ `orders`, trong khi `OrderCommandMapper` cập nhật cùng bảng nhưng không chia sẻ cơ chế invalidation phù hợp. Cache của query mapper có thể không được làm mới chỉ vì bảng vật lý giống nhau.

Khi tách Mapper, cần xem lại chính sách cache dựa trên luồng đọc/ghi. Đừng suy luận rằng MyBatis theo dõi mọi bảng được JOIN để tự vô hiệu hóa mọi cache có liên quan.

## 10. Lộ trình chuyển từ package mapper toàn cục

Không cần đổi toàn bộ hệ thống trong một lần. Có thể di chuyển theo một chức năng đủ nhỏ:

1. **Chọn miền rõ ràng.** Ví dụ các truy vấn phục vụ tìm kiếm và cập nhật trạng thái đơn hàng.
2. **Xác định người sở hữu.** Làm rõ truy vấn nào thuộc đơn hàng, truy vấn nào thuộc báo cáo hoặc tồn kho.
3. **Di chuyển Java và XML.** Chọn cấu trúc đích, cập nhật package, namespace và cấu hình nạp tương ứng.
4. **Cập nhật dependency.** Sửa import, injection, statement ID chuỗi, fragment và tham chiếu cache nếu có.
5. **Kiểm chứng hành vi.** Bảo đảm factory nạp được mapper và truy vấn vẫn trả dữ liệu đúng.
6. **Lặp lại theo chức năng.** Dùng quy ước đã hình thành, tránh để hai phong cách tổ chức cùng tồn tại vô thời hạn mà không có chủ đích.

Refactor vị trí file nên giữ nguyên ý nghĩa SQL nếu mục tiêu chỉ là tổ chức mã. Nếu cần sửa cả câu SQL và cấu trúc package, hãy làm thay đổi đủ rõ để người review phân biệt được hai loại tác động.

Một trường hợp cần chú ý là XML đặt cạnh mã Java thay vì trong resource tree chuẩn. Khi di chuyển, phải kiểm tra cấu hình build có đưa XML vào artifact hay không; nhìn thấy file trong IDE chưa đủ để chứng minh ứng dụng đóng gói sẽ tìm thấy nó.

## 11. Kiểm chứng quy ước tổ chức

Các kiểm tra có ích là những kiểm tra chứng minh hệ thống vẫn liên kết và thực thi đúng:

- Context hoặc factory tạo được các Mapper đã chuyển.
- XML được nạp trong môi trường chạy và artifact đóng gói.
- Mỗi method được ánh xạ đến đúng statement, không trùng ID.
- Tham số có tên và `resultMap` vẫn phù hợp sau đổi package.
- Truy vấn và cập nhật tiêu biểu của miền hoạt động đúng trên database kiểm thử phù hợp.
- Luồng rollback xuyên các thao tác liên quan vẫn đúng.
- Chính sách cache vẫn phù hợp khi namespace thay đổi.

Không cần viết test chỉ để khẳng định một file nằm trong một thư mục nếu quy ước đó không có cơ chế thực thi đáng kể. Nếu dự án có nhiều nhóm và cần ranh giới module nghiêm ngặt, có thể bổ sung kiểm tra kiến trúc về dependency, chẳng hạn ngăn miền báo cáo ghi trực tiếp qua Mapper nội bộ của tồn kho.

## 12. Tiêu chí để cấu trúc tiếp tục hữu ích

Một cấu trúc tốt cho phép người mới trả lời nhanh:

1. Chức năng này thuộc miền nào?
2. Mapper nào chịu trách nhiệm đọc hoặc ghi dữ liệu đó?
3. SQL nằm ở đâu và được liên kết bằng namespace nào?
4. Ai sở hữu tham số, dạng kết quả và quy tắc nghiệp vụ liên quan?
5. Giao dịch và cache có ranh giới ở đâu?

Đặt Mapper và SQL theo miền nghiệp vụ giúp các câu trả lời nằm gần nhau. Giữ Mapper đủ gắn kết, SQL đủ tường minh và dependency đủ rõ; tách thêm lớp hoặc namespace khi có lý do thay đổi thực tế, đồng thời duy trì liên kết kỹ thuật giữa interface, XML, factory, giao dịch và cache.