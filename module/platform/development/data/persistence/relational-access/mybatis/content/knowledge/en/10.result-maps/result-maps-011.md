# Dùng `columnPrefix` để tái sử dụng ánh xạ trong truy vấn JOIN

Một truy vấn JOIN có thể chứa nhiều nhóm cột có cùng cấu trúc. Ví dụ, đơn hàng có địa chỉ thanh toán và địa chỉ giao hàng; cả hai đều có `id`, `city`, `postal_code`. Nếu viết lại toàn bộ ánh xạ cho từng vai trò, XML dễ lặp và dễ lệch khi mô hình địa chỉ thay đổi.

`columnPrefix` cho phép dùng lại một resultMap con với những nhóm nhãn cột khác nhau. ResultMap con mô tả `id`, `city`, `postal_code`; nơi sử dụng chỉ định tiền tố như `bill_` hoặc `ship_` để MyBatis đọc đúng nhóm cột trong ResultSet.

Bài này thuộc chương **resultMap** của module **MYBATIS**. Trọng tâm là phối hợp SQL tự viết, alias, `association`, `collection` và resultMap tái sử dụng để ánh xạ nhất quán về đối tượng Java, đồng thời xử lý quan hệ tùy chọn và kiểm chứng kết quả qua Mapper thật.

## 1. Vấn đề: cùng kiểu đối tượng xuất hiện nhiều lần

Một đơn hàng có thể có cấu trúc:

```text
PurchaseOrderView
├── id
├── billingAddress
│   ├── id
│   ├── city
│   └── postalCode
└── shippingAddress
    ├── id
    ├── city
    └── postalCode
```

Hai thuộc tính địa chỉ cùng dùng `AddressView` nhưng có vai trò khác nhau.

SQL không nên trả nhiều cột cùng nhãn mà không phân biệt:

```sql
SELECT o.id, b.id, b.city, s.id, s.city
FROM purchase_order o
JOIN address b ON b.id = o.billing_address_id
LEFT JOIN address s ON s.id = o.shipping_address_id;
```

Kết quả này có nhiều cột tên `id` và `city`. MyBatis không thể hiểu vai trò nghiệp vụ chỉ từ việc các cột đến từ alias bảng `b` hay `s` nếu ResultSet không cung cấp những nhãn phân biệt phù hợp.

Hãy đặt alias rõ ràng:

```text
order_id
bill_id
bill_city
bill_postal_code
ship_id
ship_city
ship_postal_code
```

Sau đó dùng một resultMap địa chỉ chung cho cả hai nhóm.

## 2. Cơ chế của `columnPrefix`

ResultMap con:

```xml
<resultMap id="addressResult"
           type="com.example.order.AddressView"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="city" property="city"/>
    <result column="postal_code" property="postalCode"/>
</resultMap>
```

Nơi sử dụng:

```xml
<association property="billingAddress"
             resultMap="addressResult"
             columnPrefix="bill_"/>
```

Tên cột hiệu lực:

| Tên trong resultMap con | Prefix | Nhãn cột cần có trong ResultSet |
| --- | --- | --- |
| `id` | `bill_` | `bill_id` |
| `city` | `bill_` | `bill_city` |
| `postal_code` | `bill_` | `bill_postal_code` |

Đây là thao tác ghép tiền tố với tên cột của mapping con. Prefix không tự thêm dấu gạch dưới. Nếu viết `columnPrefix="bill"`, tên `id` sẽ được ghép thành `billid`, không phải `bill_id`.

Cơ chế này áp dụng vào tên cột dùng để đọc kết quả. Nó không đổi tên thuộc tính Java `id` thành `billId`, không đổi SQL và không tự tạo alias bị thiếu.

## 3. Schema và dữ liệu ví dụ

```sql
CREATE TABLE address (
    id BIGINT PRIMARY KEY,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20) NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    billing_address_id BIGINT NOT NULL,
    shipping_address_id BIGINT NULL,
    FOREIGN KEY (billing_address_id) REFERENCES address(id),
    FOREIGN KEY (shipping_address_id) REFERENCES address(id)
);

INSERT INTO address (id, city, postal_code)
VALUES (201, 'Hồ Chí Minh', '700000');

INSERT INTO address (id, city, postal_code)
VALUES (202, 'Hà Nội', '100000');

INSERT INTO address (id, city, postal_code)
VALUES (203, 'Đà Nẵng', '550000');

INSERT INTO purchase_order (
    id, billing_address_id, shipping_address_id
)
VALUES (101, 201, 202);

INSERT INTO purchase_order (
    id, billing_address_id, shipping_address_id
)
VALUES (102, 203, NULL);

INSERT INTO purchase_order (
    id, billing_address_id, shipping_address_id
)
VALUES (103, 201, 201);
```

Ba đơn hàng có mục đích kiểm tra khác nhau:

- Đơn `101` có hai địa chỉ khác nhau, giúp phát hiện việc tráo prefix.
- Đơn `102` không có địa chỉ giao hàng, giúp kiểm tra `LEFT JOIN` và giá trị null.
- Đơn `103` dùng cùng một địa chỉ cho hai vai trò, giúp xác nhận nội dung đúng mà không phụ thuộc việc hai thuộc tính có cùng tham chiếu Java hay không.

Các giá trị mã bưu chính ở đây là dữ liệu minh họa cho ánh xạ chuỗi.

## 4. Mô hình Java

### 4.1. Địa chỉ dùng chung

```java
package com.example.order;

public class AddressView {
    private Long id;
    private String city;
    private String postalCode;

    public AddressView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

### 4.2. Đơn hàng chứa hai vai trò

```java
package com.example.order;

public class PurchaseOrderView {
    private Long id;
    private AddressView billingAddress;
    private AddressView shippingAddress;

    public PurchaseOrderView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public AddressView getBillingAddress() {
        return billingAddress;
    }

    public void setBillingAddress(AddressView billingAddress) {
        this.billingAddress = billingAddress;
    }

    public AddressView getShippingAddress() {
        return shippingAddress;
    }

    public void setShippingAddress(AddressView shippingAddress) {
        this.shippingAddress = shippingAddress;
    }
}
```

Ví dụ dùng JavaBean để làm rõ cách gán kết quả. Nếu thay bằng mô hình bất biến hoặc record, cần kiểm tra cơ chế constructor mapping phù hợp; `columnPrefix` không tự quyết định cách tạo mọi loại đối tượng.

## 5. Mapper và XML hoàn chỉnh

### 5.1. Interface

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface PurchaseOrderMapper {
    PurchaseOrderView findById(@Param("id") Long id);
}
```

### 5.2. XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.PurchaseOrderMapper">
    <resultMap id="addressResult"
               type="com.example.order.AddressView"
               autoMapping="false">
        <id column="id" property="id"/>
        <result column="city" property="city"/>
        <result column="postal_code" property="postalCode"/>
    </resultMap>

    <resultMap id="purchaseOrderResult"
               type="com.example.order.PurchaseOrderView"
               autoMapping="false">
        <id column="order_id" property="id"/>

        <association property="billingAddress"
                     resultMap="addressResult"
                     columnPrefix="bill_"
                     notNullColumn="id"/>

        <association property="shippingAddress"
                     resultMap="addressResult"
                     columnPrefix="ship_"
                     notNullColumn="id"/>
    </resultMap>

    <select id="findById"
            resultMap="purchaseOrderResult">
        SELECT o.id AS order_id,
               b.id AS bill_id,
               b.city AS bill_city,
               b.postal_code AS bill_postal_code,
               s.id AS ship_id,
               s.city AS ship_city,
               s.postal_code AS ship_postal_code
        FROM purchase_order o
        JOIN address b ON b.id = o.billing_address_id
        LEFT JOIN address s ON s.id = o.shipping_address_id
        WHERE o.id = #{id}
    </select>
</mapper>
```

Trong ví dụ, `addressResult` chỉ biết cấu trúc địa chỉ. Nó không chứa `bill_` hay `ship_`, nên có thể được dùng cho các vai trò khác khi SQL cung cấp một nhóm nhãn phù hợp.

`purchaseOrderResult` quyết định vai trò của từng nhóm cột bằng `property` và `columnPrefix`.

Cả hai resultMap đều tắt auto mapping để hợp đồng của ví dụ được thể hiện trực tiếp. Không cần bật chuyển snake case để ánh xạ `postal_code` vào `postalCode` vì cặp tên đã được khai báo tường minh.

## 6. `notNullColumn` được xét cùng prefix

Địa chỉ giao hàng là quan hệ tùy chọn. Với đơn `102`, các cột phía `s` đều là SQL `NULL`:

```text
ship_id = NULL
ship_city = NULL
ship_postal_code = NULL
```

Cấu hình:

```xml
<association property="shippingAddress"
             resultMap="addressResult"
             columnPrefix="ship_"
             notNullColumn="id"/>
```

dùng tên tương đối `id` trong nhóm đã có prefix. Cột hiện diện hiệu lực là `ship_id`.

Kết quả mong muốn:

```text
PurchaseOrderView 102
├── billingAddress = địa chỉ 203
└── shippingAddress = null
```

Một lỗi dễ gặp là viết:

```xml
columnPrefix="ship_"
notNullColumn="ship_id"
```

rồi vô tình làm tên được xét có tiền tố lặp lại. Hãy giữ cùng quy ước tên tương đối trong mapping con và điều kiện hiện diện khi có prefix.

Chọn cột định danh không null khi có địa chỉ, như `id`. Không dùng một cột nghiệp vụ có thể null như `postal_code` để quyết định toàn bộ địa chỉ có tồn tại hay không.

Nếu chỉ đổi SQL `NULL` thành một ID giả bằng `COALESCE`, bạn có thể tạo ra một đối tượng con không tồn tại về mặt nghiệp vụ. Điều kiện hiện diện cần được thiết kế đúng thay vì che dữ liệu thiếu.

## 7. Prefix không phải alias bảng, alias Java hay tên tham số

Có bốn loại tên trong ví dụ:

| Loại tên | Ví dụ | Vai trò |
| --- | --- | --- |
| Alias bảng SQL | `b`, `s` | Tham chiếu bảng khi viết SQL |
| Nhãn cột kết quả | `bill_id`, `ship_id` | Tên mà JDBC cung cấp để đọc kết quả |
| Thuộc tính Java | `billingAddress`, `shippingAddress` | Vị trí chứa đối tượng con |
| Tên tham số Mapper | `id` từ `@Param` | Đọc dữ liệu đầu vào cho điều kiện SQL |

`columnPrefix="bill_"` không tự hiểu rằng bảng có alias `b`. Chính SQL phải tạo nhãn `bill_id` bằng `b.id AS bill_id`.

Nó cũng không làm placeholder `#{id}` trở thành `#{bill_id}`. Ánh xạ tham số đầu vào và ánh xạ kết quả là hai cơ chế khác nhau.

Nếu dự án đổi `useColumnLabel` hoặc dùng driver có quy tắc nhãn đặc biệt, hãy kiểm tra tên mà JDBC thực sự cung cấp. Theo cấu hình thông thường sử dụng nhãn cột, alias SQL là hợp đồng cần giữ nhất quán với resultMap.

## 8. Quy tắc tránh prefix hai lần

Giữ resultMap con ở dạng tương đối:

```xml
<result column="postal_code" property="postalCode"/>
```

và nơi sử dụng:

```xml
columnPrefix="bill_"
```

sẽ tìm `bill_postal_code`.

Nếu resultMap con đã viết:

```xml
<result column="bill_postal_code" property="postalCode"/>
```

mà vẫn dùng prefix `bill_`, tên hiệu lực có thể thành `bill_bill_postal_code`, không khớp projection.

Một quy ước giúp dễ bảo trì:

```text
ResultMap tái sử dụng: tên cột tương đối theo cấu trúc của đối tượng
Nơi gắn resultMap: prefix theo vai trò trong truy vấn
SQL: alias kết quả bằng prefix + tên tương đối
```

Tương tự, thống nhất việc prefix có chứa dấu `_`. MyBatis ghép các chuỗi theo cấu hình, không tự sửa một quy ước đặt tên không nhất quán.

## 9. Prefix lồng nhau được cộng dồn

Giả sử địa chỉ được mở rộng có một đối tượng quốc gia:

```text
PurchaseOrderView
└── shippingAddress
    └── country
        ├── id
        └── name
```

Một cấu trúc mapping minh họa:

```xml
<resultMap id="countryResult"
           type="com.example.order.CountryView"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="name" property="name"/>
</resultMap>

<resultMap id="addressWithCountryResult"
           type="com.example.order.AddressWithCountryView"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="city" property="city"/>

    <association property="country"
                 resultMap="countryResult"
                 columnPrefix="country_"
                 notNullColumn="id"/>
</resultMap>
```

Nếu `addressWithCountryResult` được dùng với prefix `ship_`, các nhãn cần có là:

```text
ship_id
ship_city
ship_country_id
ship_country_name
```

Prefix ngoài `ship_` và prefix trong `country_` được kết hợp theo đường ánh xạ. Ví dụ này giả định các kiểu Java và projection đã được mở rộng tương ứng; nó không áp nguyên vào schema địa chỉ nền chưa có quốc gia.

Đừng chỉ nhìn prefix gần thuộc tính cuối cùng. Khi chẩn đoán một mapping lồng nhiều cấp, hãy viết toàn bộ chuỗi prefix hiệu lực và đối chiếu với alias SQL.

## 10. Dùng `columnPrefix` cho `collection`

Cơ chế tái sử dụng cũng phù hợp với phần tử của một collection.

Giả sử mô hình đơn hàng được mở rộng có `List<OrderLineView> lines`, mỗi phần tử gồm `id`, `sku`, `quantity`:

```xml
<resultMap id="orderLineResult"
           type="com.example.order.OrderLineView"
           autoMapping="false">
    <id column="id" property="id"/>
    <result column="sku" property="sku"/>
    <result column="quantity" property="quantity"/>
</resultMap>

<resultMap id="orderWithLinesResult"
           type="com.example.order.OrderWithLinesView"
           autoMapping="false">
    <id column="order_id" property="id"/>

    <collection property="lines"
                resultMap="orderLineResult"
                columnPrefix="line_"
                notNullColumn="id"/>
</resultMap>
```

SQL tương ứng cần cung cấp:

```text
order_id
line_id
line_sku
line_quantity
```

Đây là ví dụ mở rộng, giả định có bảng dòng hàng và các JavaBean tương ứng.

`columnPrefix` chọn nhóm cột cho phần tử. Nó không thay thế `<id>` để nhận diện cha/con, không tự giải quyết nhân bản hàng khi join nhiều collection và không tự phân trang theo đối tượng cha.

Nếu nhiều hàng SQL cùng thuộc một đơn hàng, resultMap gốc và con phải khai báo định danh phù hợp để MyBatis xây đúng đồ thị. Kiểm thử cần xác nhận cả số đơn và số dòng bên trong mỗi đơn.

## 11. Tái sử dụng resultMap khác tái sử dụng SQL

Một resultMap con dùng lại cấu trúc ánh xạ, nhưng câu SQL vẫn phải liệt kê đủ các cột cho mỗi vai trò.

Nếu projection lặp nhiều, có thể tách một fragment SQL với các giá trị include do người viết Mapper xác định:

```xml
<sql id="addressColumns">
    ${tableAlias}.id AS ${prefix}id,
    ${tableAlias}.city AS ${prefix}city,
    ${tableAlias}.postal_code AS ${prefix}postal_code
</sql>
```

Nơi sử dụng trong một câu SELECT:

```xml
SELECT o.id AS order_id,
       <include refid="addressColumns">
           <property name="tableAlias" value="b"/>
           <property name="prefix" value="bill_"/>
       </include>,
       <include refid="addressColumns">
           <property name="tableAlias" value="s"/>
           <property name="prefix" value="ship_"/>
       </include>
FROM purchase_order o
JOIN address b ON b.id = o.billing_address_id
LEFT JOIN address s ON s.id = o.shipping_address_id
```

Trong ví dụ, `${tableAlias}` và `${prefix}` là các giá trị tĩnh được khai báo tại `<include>`, dùng để tạo định danh SQL. Không lấy chúng trực tiếp từ đầu vào tùy ý của người dùng. Các giá trị dữ liệu như ID đơn vẫn dùng placeholder `#{id}` tại statement có điều kiện tương ứng.

Hai cơ chế có vai trò riêng:

| Cơ chế | Tái sử dụng phần nào? |
| --- | --- |
| `<sql>` và `<include>` | Văn bản projection SQL |
| `resultMap` và `columnPrefix` | Cách đọc projection về đối tượng Java |

Có thể dùng một cơ chế mà không cần cơ chế kia. Đừng tách fragment chỉ vì muốn tránh vài dòng dễ đọc nếu việc ghép alias khiến hợp đồng khó theo dõi hơn.

## 12. Những điều `columnPrefix` không tự làm

### Không sinh SQL JOIN

Prefix không thêm bảng hoặc điều kiện join. Nếu SQL không trả thông tin địa chỉ giao hàng, resultMap không tự truy vấn bổ sung nhờ prefix.

### Không chuyển nested result thành nested select

`association` hoặc `collection` dùng `select="..."` là cách gọi statement khác, với `column` dùng truyền dữ liệu từ hàng cha. `columnPrefix` trong mô hình tái sử dụng mapping của kết quả JOIN không tự trở thành bộ tham số cho truy vấn con.

### Không thay đổi cơ chế chuyển kiểu

Nhãn `bill_postal_code` có thể được đọc vào `postalCode`, nhưng kiểu JDBC và kiểu Java vẫn phải phù hợp. Với một trường có `TypeHandler`, handler cần dùng tên/vị trí cột được MyBatis truyền vào thay vì hard-code một nhãn chỉ đúng cho một prefix.

### Không quyết định quan hệ có bao nhiêu phần tử

Dùng `association` cho một quan hệ mà SQL thực tế trả nhiều giá trị không trở thành một thiết kế đúng chỉ nhờ prefix. Hãy mô tả đúng quan hệ và chọn `collection` khi cần tập phần tử.

### Không bảo đảm hiệu năng

Một truy vấn JOIN có nhiều vai trò hoặc nhiều collection vẫn có thể tạo nhiều hàng, lặp nhiều dữ liệu và cần chỉ mục phù hợp. Prefix làm rõ ánh xạ, không giảm số hàng mà cơ sở dữ liệu phải xử lý.

## 13. Prefix và kế thừa resultMap là hai ý tưởng khác nhau

`extends` trên resultMap cho phép kế thừa các khai báo ánh xạ để tạo một mapping khác.

`columnPrefix` cho phép cùng một mapping được đặt vào một nhóm nhãn cột theo vai trò.

Ví dụ:

- Một mapping địa chỉ cơ bản và một mapping địa chỉ mở rộng thêm thông tin quốc gia: có thể xem xét quan hệ kế thừa hoặc composition phù hợp.
- Cùng một địa chỉ xuất hiện ở vai trò thanh toán và giao hàng: prefix thường mô tả đúng khác biệt về vị trí trong projection.

Không cần tạo hai resultMap gần như giống nhau chỉ để đổi mọi cột `id` thành `bill_id` và `ship_id`, nếu prefix đã thể hiện đủ sự khác biệt.

Ngược lại, nếu hai vai trò có cấu trúc hoặc chính sách chuyển đổi khác nhau, việc cố dùng một resultMap chung có thể che mất khác biệt quan trọng. Tái sử dụng nên dựa trên hợp đồng giống nhau, không chỉ dựa trên tên lớp Java.

## 14. Kiểm thử để phát hiện tráo vai trò và thiếu cột

Với fixture nền, phần xác nhận JUnit có thể là:

```java
PurchaseOrderView order = mapper.findById(101L);

assertNotNull(order);
assertEquals(Long.valueOf(101L), order.getId());

assertNotNull(order.getBillingAddress());
assertEquals(Long.valueOf(201L), order.getBillingAddress().getId());
assertEquals("Hồ Chí Minh", order.getBillingAddress().getCity());
assertEquals("700000", order.getBillingAddress().getPostalCode());

assertNotNull(order.getShippingAddress());
assertEquals(Long.valueOf(202L), order.getShippingAddress().getId());
assertEquals("Hà Nội", order.getShippingAddress().getCity());
assertEquals("100000", order.getShippingAddress().getPostalCode());

PurchaseOrderView noShipping = mapper.findById(102L);
assertNotNull(noShipping);
assertEquals(Long.valueOf(203L), noShipping.getBillingAddress().getId());
assertNull(noShipping.getShippingAddress());
```

Đoạn này cần Mapper thật, fixture, JUnit và vòng đời `SqlSession` hoặc ngữ cảnh Spring của bộ kiểm thử.

Ca `101` có các giá trị khác nhau giữa hai địa chỉ. Nếu cả hai vai trò cùng dùng một địa chỉ trong mọi fixture, việc tráo `bill_` và `ship_` có thể không bị phát hiện.

Với đơn `103`, hãy xác nhận cả hai vai trò có nội dung địa chỉ `201`. Không cần dùng `assertSame` hoặc `assertNotSame` nếu hợp đồng nghiệp vụ không quy định danh tính tham chiếu Java giữa chúng.

Các ca nên thêm khi mô hình mở rộng:

- Một cột nghiệp vụ con nullable, nhưng đối tượng con vẫn hiện diện nhờ ID.
- Prefix lồng hai cấp, xác nhận nhãn đầy đủ được ánh xạ đúng.
- Collection có nhiều phần tử và cha không có phần tử.
- Một query khác dùng lại `addressResult` với một prefix khác.
- Khi đổi tên trường trong resultMap chung, tất cả projection dùng nó còn cung cấp đúng alias.

Mock Mapper không kiểm chứng được các phép ghép prefix. Kiểm thử tích hợp phải đi qua SQL, JDBC và resultMap thực tế.

## 15. Chẩn đoán các lỗi thường gặp

| Hiện tượng | Điểm cần kiểm tra |
| --- | --- |
| Mọi thuộc tính địa chỉ đều null | Prefix hiệu lực có khớp nhãn SQL không, association có vượt điều kiện hiện diện không? |
| ID đúng nhưng một trường khác null | SQL có đủ alias, tên tương đối trong mapping con và kiểu dữ liệu |
| Tìm nhãn có tiền tố lặp | Đã ghi prefix cả trong resultMap con lẫn nơi tham chiếu |
| Địa chỉ giao hàng nhận dữ liệu thanh toán | Association gắn sai prefix hoặc SQL đặt nhầm alias nguồn |
| Quan hệ tùy chọn thành đối tượng giả | `notNullColumn`, giá trị thay thế trong SQL và điều kiện JOIN |
| Mapping lồng sâu bị sai | Cần cộng toàn bộ prefix ngoài và trong |
| Thay resultMap chung làm hỏng nhiều query | Các projection đang dùng chung chưa được cập nhật đồng bộ |
| SQL báo lỗi tên bảng/cột | Prefix không sửa SQL; kiểm tra alias và định danh SQL thật |

Một cách chẩn đoán đơn giản là viết bảng ánh xạ trước khi sửa:

```text
property Java       resultMap con      prefix       nhãn JDBC kỳ vọng
billingAddress.id   id                 bill_        bill_id
shippingAddress.id  id                 ship_        ship_id
shippingAddress.city city              ship_        ship_city
```

Sau đó so với projection hoặc metadata ResultSet thực tế. Đừng sửa ngẫu nhiên `mapUnderscoreToCamelCase`, cache hoặc tên biến `@Param` khi lỗi nằm ở một alias cột kết quả.

## 16. Bài thực hành

1. Tạo schema, dữ liệu và hai JavaBean trong bài.
2. Viết một resultMap địa chỉ dùng tên cột tương đối.
3. Dùng nó cho `billingAddress` và `shippingAddress` với hai prefix.
4. Xác nhận đơn có hai địa chỉ khác nhau được ánh xạ đúng từng vai trò.
5. Xác nhận đơn không có địa chỉ giao hàng nhận `shippingAddress = null`.
6. Thử cố ý bỏ dấu `_` trong một prefix, quan sát tên cột kỳ vọng và giải thích lỗi.
7. Mở rộng một query khác dùng lại resultMap địa chỉ, giữ projection theo cùng hợp đồng.
8. Nếu cần quan hệ lồng sâu hoặc collection, viết trước bảng prefix hiệu lực rồi mới viết SQL.

Bạn hoàn thành bài khi có thể xác định chính xác nhãn cột mà MyBatis sẽ đọc từ một mapping con, kể cả khi có nhiều cấp prefix.

## 17. Các điểm cần ghi nhớ

- `columnPrefix` ghép tiền tố vào tên cột của mapping con để dùng lại resultMap trong kết quả JOIN.
- ResultMap tái sử dụng nên giữ tên cột tương đối; SQL cung cấp alias theo từng vai trò.
- Prefix không tự thêm dấu `_`, không đổi tên thuộc tính Java và không viết lại SQL.
- `notNullColumn` được xét cùng prefix; hãy chọn cột hiện diện đáng tin cậy.
- Prefix lồng nhau được cộng dồn theo đường ánh xạ.
- Cùng cơ chế có thể dùng với `association` và `collection`, nhưng định danh và cấu trúc quan hệ vẫn cần đúng.
- Kiểm thử phải dùng dữ liệu khác nhau giữa các vai trò để phát hiện việc tráo nhóm cột.