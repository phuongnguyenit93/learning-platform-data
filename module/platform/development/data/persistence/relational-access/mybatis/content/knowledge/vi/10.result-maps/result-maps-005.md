# Tổ chức resultMap theo đối tượng và mục đích đọc

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về Java. Một bảng có thể phục vụ nhiều nhu cầu đọc: danh sách ngắn, màn hình chi tiết, dữ liệu lựa chọn hoặc báo cáo tổng hợp. Nếu mọi truy vấn đều dùng chung một đối tượng lớn và một resultMap duy nhất, hợp đồng dữ liệu dễ trở nên khó hiểu: trường nào đã được đọc, trường nào tùy chọn và trường nào chỉ đang bị bỏ trống?

Bài học thuộc chương **resultMap**, tập trung vào cách tổ chức ánh xạ theo đối tượng đích và mục đích đọc. Cách tổ chức này hỗ trợ Mapper, SqlSession, truy vấn động, kiểm thử và tối ưu SQL, đồng thời giữ hợp đồng dữ liệu rõ ràng khi tích hợp vào ứng dụng Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Chọn DTO và resultMap phù hợp với từng hình dạng kết quả.
- Chia sẻ một resultMap khi nhiều truy vấn có cùng hợp đồng đọc.
- Tách resultMap khi các truy vấn có nhu cầu hoặc cấu trúc khác nhau.
- Tái sử dụng ánh xạ đối tượng con bằng `association`, `columnPrefix`.
- Dùng `extends` có chủ đích và hiểu giới hạn của việc kế thừa cấu hình.
- Đặt tên, namespace và phạm vi chia sẻ để Mapper dễ lần theo.

## 2. Bắt đầu từ câu hỏi của phía đọc

Giả sử hệ thống quản lý sản phẩm có những nhu cầu sau:

| Mục đích đọc | Dữ liệu cần | Hình dạng Java phù hợp |
| --- | --- | --- |
| Danh sách sản phẩm | id, SKU, tên, giá | `ProductCardView` |
| Chi tiết sản phẩm | Các thông tin danh sách, mô tả, danh mục | `ProductDetailsView` |
| Ô chọn sản phẩm | id, tên | `ProductOptionView` |
| Thống kê theo danh mục | danh mục, số sản phẩm, giá trung bình | `CategoryProductStats` |

Tất cả có thể liên quan đến cùng bảng `product`, nhưng không nhất thiết có cùng hợp đồng ánh xạ.

Một cách làm dễ gây nhầm lẫn là tạo:

```text
Product
    id
    sku
    name
    price
    description
    category
    stock
    tags
    averagePrice
    productCount
    ...
```

rồi để mỗi câu `SELECT` điền một phần khác nhau. Phía gọi nhìn một trường `null` sẽ khó biết đó là dữ liệu không có, quan hệ không tồn tại hay truy vấn chưa lấy trường đó.

Thay vào đó, hãy xác định đối tượng đọc có ý nghĩa cho từng hợp đồng dữ liệu. Không cần một DTO cho mọi câu SQL riêng lẻ; cần một kiểu đủ rõ cho mỗi hình dạng và mục đích đọc thực sự khác nhau.

## 3. Ba thứ nên thống nhất với nhau

Một ánh xạ dễ bảo trì có ba phía khớp nhau:

```text
Nhu cầu đọc
     |
     v
DTO đích và resultMap
     |
     v
Danh sách cột, alias và số dòng của SQL
```

Ví dụ với danh sách sản phẩm:

```text
Màn hình cần id, SKU, tên, giá
    → ProductCardView
    → productCardMap
    → SELECT đúng các cột tương ứng
```

ResultMap không tự thu hẹp câu SQL. Nếu truy vấn vẫn dùng `SELECT *`, cơ sở dữ liệu vẫn trả dữ liệu theo phép chiếu đó dù resultMap chỉ gán bốn trường.

Ngược lại, DTO có sáu trường không làm SQL tự trả đủ sáu cột. Người viết phải duy trì hợp đồng ở cả hai phía.

## 4. Ví dụ hoàn chỉnh: danh sách và chi tiết sản phẩm

### 4.1. Schema minh họa

```sql
CREATE TABLE category (
    id BIGINT PRIMARY KEY,
    category_name VARCHAR(120) NOT NULL
);

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    description VARCHAR(2000),
    category_id BIGINT,
    FOREIGN KEY (category_id) REFERENCES category(id)
);
```

Danh sách không cần tải mô tả dài hoặc đối tượng danh mục. Chi tiết cần những dữ liệu này và thể hiện danh mục là một đối tượng có id, tên.

### 4.2. DTO cho danh sách

```java
package com.example.catalog.read;

import java.math.BigDecimal;

public class ProductCardView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

### 4.3. DTO cho đối tượng danh mục

```java
package com.example.catalog.read;

public class CategoryView {
    private Long id;
    private String name;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

### 4.4. DTO cho chi tiết

```java
package com.example.catalog.read;

import java.math.BigDecimal;

public class ProductDetailsView {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;
    private String description;
    private CategoryView category;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }

    public CategoryView getCategory() {
        return category;
    }

    public void setCategory(CategoryView category) {
        this.category = category;
    }
}
```

Hai DTO có một số thuộc tính trùng nhau nhưng đại diện cho hai hợp đồng đọc. Ví dụ dùng các lớp độc lập để người đọc không phải hiểu quan hệ kế thừa Java mới hiểu được hình dạng dữ liệu.

### 4.5. Mapper interface theo nhóm chức năng đọc

```java
package com.example.catalog.read;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    List<ProductCardView> findCardsByStatus(
        @Param("status") String status
    );

    ProductDetailsView findDetailsById(@Param("id") Long id);
}
```

Tên phương thức thể hiện hình dạng và mục đích. `findCardsByStatus` không tạo kỳ vọng rằng mọi thông tin chi tiết đã được tải.

### 4.6. XML với các resultMap tách rõ

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.read.ProductQueryMapper">

    <resultMap id="productCardMap"
               type="com.example.catalog.read.ProductCardView"
               autoMapping="false">
        <id property="id" column="product_id" />
        <result property="sku" column="product_sku" />
        <result property="name" column="product_name" />
        <result property="price" column="product_price" />
    </resultMap>

    <resultMap id="categoryViewMap"
               type="com.example.catalog.read.CategoryView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="name" column="name" />
    </resultMap>

    <resultMap id="productDetailsMap"
               type="com.example.catalog.read.ProductDetailsView"
               autoMapping="false">
        <id property="id" column="product_id" />
        <result property="sku" column="product_sku" />
        <result property="name" column="product_name" />
        <result property="price" column="product_price" />
        <result property="description" column="product_description" />

        <association property="category"
                     resultMap="categoryViewMap"
                     columnPrefix="category_"
                     notNullColumn="id" />
    </resultMap>

    <select id="findCardsByStatus" resultMap="productCardMap">
        SELECT
            p.id AS product_id,
            p.sku AS product_sku,
            p.product_name AS product_name,
            p.price AS product_price
        FROM product p
        WHERE p.status = #{status}
        ORDER BY p.id
    </select>

    <select id="findDetailsById" resultMap="productDetailsMap">
        SELECT
            p.id AS product_id,
            p.sku AS product_sku,
            p.product_name AS product_name,
            p.price AS product_price,
            p.description AS product_description,
            c.id AS category_id,
            c.category_name AS category_name
        FROM product p
        LEFT JOIN category c
            ON c.id = p.category_id
        WHERE p.id = #{id}
    </select>

</mapper>
```

Các hợp đồng nhìn thấy được:

- `productCardMap` chỉ mô tả đối tượng danh sách.
- `productDetailsMap` có các trường chi tiết và quan hệ danh mục.
- `categoryViewMap` mô tả riêng một đối tượng danh mục.
- `columnPrefix="category_"` nối các cột tương đối `id`, `name` thành `category_id`, `category_name` khi dùng trong truy vấn chi tiết.
- `notNullColumn="id"` được dùng trong ngữ cảnh prefix để biểu diễn việc không có dòng danh mục tương ứng.
- `autoMapping="false"` làm từng hợp đồng ánh xạ tường minh trong ví dụ.

Hai truy vấn không phải lấy cùng số cột chỉ vì cùng đọc bảng `product`.

## 5. Khi nào dùng chung một resultMap?

Dùng chung hợp lý khi các truy vấn trả cùng một hình dạng đối tượng với cùng ý nghĩa dữ liệu.

Ví dụ:

```java
List<ProductCardView> findCardsByStatus(String status);
List<ProductCardView> findCardsByCategory(Long categoryId);
List<ProductCardView> findCardsByIds(List<Long> ids);
```

Các truy vấn khác điều kiện lọc nhưng đều trả id, SKU, tên, giá theo cùng quy tắc. Chúng có thể cùng tham chiếu `productCardMap`, nếu SQL trả các nhãn tương ứng.

Không cần nhân bản thành:

```text
productCardByStatusMap
productCardByCategoryMap
productCardByIdsMap
```

chỉ vì tên phương thức khác nhau.

Những điểm cần giống nhau để chia sẻ:

1. Kiểu đối tượng đích và các thuộc tính được cung cấp.
2. Nhãn cột mà resultMap đọc.
3. Ý nghĩa, kiểu dữ liệu và khả năng `NULL` của giá trị.
4. Cách biểu diễn quan hệ và định danh đối tượng nếu có.

Cùng tên thuộc tính chưa đủ. Một truy vấn trả giá niêm yết, truy vấn khác trả giá sau chiết khấu nhưng cả hai dùng nhãn `price` có thể đang che hai hợp đồng nghiệp vụ khác nhau.

## 6. Khi nào nên tách resultMap?

### 6.1. Một hình dạng chỉ là tập con có mục đích riêng

Ô chọn sản phẩm chỉ cần `id`, `name`. Có thể dùng `ProductOptionView` và resultMap riêng thay vì trả `ProductDetailsView` với hàng loạt trường chưa đọc.

Điều này giúp phía gọi biết chính xác dữ liệu sẵn có và giảm nhu cầu tải các cột không dùng.

### 6.2. Một truy vấn có quan hệ, truy vấn khác không có

Danh sách ngắn không cần danh mục đầy đủ, tags hoặc ảnh. Màn hình chi tiết có thể cần các quan hệ đó. Tách map tránh làm người dùng của truy vấn danh sách phải đoán liệu các quan hệ đang chưa tải hay thật sự rỗng.

### 6.3. Dữ liệu tổng hợp khác dữ liệu một dòng bảng

Một báo cáo có thể trả:

```sql
SELECT
    c.id AS category_id,
    c.category_name AS category_name,
    COUNT(p.id) AS product_count,
    AVG(p.price) AS average_price
FROM category c
LEFT JOIN product p
    ON p.category_id = c.id
GROUP BY
    c.id,
    c.category_name;
```

Kết quả là thống kê theo danh mục. Nó phù hợp với `CategoryProductStats`, không phải một `ProductDetailsView` có thêm hai trường đếm và trung bình.

Cần định nghĩa cả ý nghĩa `NULL` của `average_price` khi không có sản phẩm và kiểu Java phù hợp. ResultMap riêng giúp hợp đồng thống kê hiện rõ.

### 6.4. Cùng dữ liệu nguồn nhưng khác quy tắc nghiệp vụ

Một mô hình đọc nội bộ có thể được phép có những thông tin mà màn hình công khai không cần. Truy vấn và DTO nên thể hiện rõ phạm vi dữ liệu của use case. Chỉ bỏ qua vài trường khi serialize không thay thế cho việc chọn đúng dữ liệu ở lớp truy vấn khi có yêu cầu đó.

Không tách một resultMap chỉ để đổi tên nếu mọi ý nghĩa và cấu trúc vẫn giống nhau. Tách để công bố khác biệt thật, không để tăng số file.

## 7. Tái sử dụng bằng extends có chủ đích

MyBatis hỗ trợ cho một resultMap kế thừa cấu hình ánh xạ của resultMap khác. Trong ví dụ, nếu bốn trường chung thực sự là một hợp đồng ổn định, có thể viết phương án thay thế:

```xml
<resultMap id="productDetailsMap"
           type="com.example.catalog.read.ProductDetailsView"
           extends="productCardMap"
           autoMapping="false">
    <result property="description" column="product_description" />

    <association property="category"
                 resultMap="categoryViewMap"
                 columnPrefix="category_"
                 notNullColumn="id" />
</resultMap>
```

Đây là cách thay thế phần khai báo `productDetailsMap` trước đó, không khai báo trùng hai map có cùng id.

### 7.1. extends kế thừa cấu hình, không tạo kế thừa Java

Các lớp `ProductCardView` và `ProductDetailsView` trong ví dụ vẫn có thể độc lập. `extends` của resultMap tái sử dụng các khai báo ánh xạ, không thay đổi định nghĩa lớp Java.

Kiểu đích của map con phải nhận được các thuộc tính kế thừa. Nếu map cha ánh xạ `sku`, `name`, `price`, lớp đích con cần có hợp đồng tương thích với những thuộc tính đó.

### 7.2. extends không kế thừa câu SQL

Map con không tự thêm các cột của map cha vào `SELECT`. Truy vấn chi tiết vẫn phải trả đủ `product_id`, `product_sku`, `product_name`, `product_price` cùng các cột bổ sung.

Nó cũng không tạo join hoặc tự lấy đối tượng danh mục. SQL vẫn phải được viết đúng.

### 7.3. Cân nhắc phụ thuộc khi map cha thay đổi

Nếu thêm một ánh xạ mới vào map cha, các map con có thể nhận thêm một kỳ vọng cấu hình. Một sửa đổi tưởng chỉ phục vụ danh sách có thể ảnh hưởng truy vấn chi tiết.

Dùng `extends` khi:

- Phần chung có ý nghĩa ổn định và được nhiều hợp đồng chủ động chia sẻ.
- Những kiểu đích đều nhận được các thuộc tính đó.
- Người đọc dễ lần theo map cha.
- Các truy vấn con được kiểm tra khi phần chung thay đổi.

Với hai map ngắn, lặp vài khai báo rõ ràng có thể dễ bảo trì hơn tạo một chuỗi kế thừa dài. Mục tiêu là hợp đồng dễ hiểu, không phải loại bỏ mọi dòng XML giống nhau.

## 8. Tái sử dụng đối tượng con khác với kế thừa toàn bộ hình dạng

`categoryViewMap` là một ví dụ tái sử dụng theo đối tượng. Nhiều mô hình đọc có thể chứa một danh mục với cùng hợp đồng id, tên:

```text
ProductDetailsView.category
PromotionDetailsView.category
CategorySelectionView.category
```

Nếu các vai trò thực sự cần cùng hình dạng, có thể tham chiếu cùng map con và dùng prefix phù hợp với từng SQL.

Một resultMap con dùng các tên tương đối:

```xml
<id property="id" column="id" />
<result property="name" column="name" />
```

được dùng với `columnPrefix="category_"` sẽ đọc các nhãn có prefix. Nếu một truy vấn khác dùng `featured_category_`, SQL phải trả đúng các nhãn tương ứng.

Không dùng cùng map chỉ vì cùng bảng nguồn. Một danh mục đầy đủ có nhiều thuộc tính và một tùy chọn chỉ có id, tên là hai hình dạng có thể cần tách.

## 9. Đặt tên và tổ chức namespace

### 9.1. Tên map thể hiện đối tượng đọc

Những tên như:

```text
productCardMap
productDetailsMap
productOptionMap
categoryProductStatsMap
```

giúp người đọc biết map tạo ra kiểu dữ liệu nào.

Những tên như `baseMap`, `commonMap`, `resultMap1`, `allFieldsMap` thường cần mở thêm nhiều nơi mới hiểu mục đích. Một map nền tảng dùng để kế thừa vẫn nên có tên mô tả phần hợp đồng chung của nó.

### 9.2. Để gần nơi sở hữu hợp đồng

Một cấu trúc minh họa:

```text
catalog/read/
    ProductQueryMapper.java
    ProductQueryMapper.xml
    ProductCardView.java
    ProductDetailsView.java
    ProductOptionView.java
    CategoryView.java
```

Tên thư mục là lựa chọn tổ chức của dự án, không phải yêu cầu bắt buộc của MyBatis. Điều quan trọng là người đọc tìm được interface, XML và kiểu kết quả cùng một mạch.

Có thể tách Mapper đọc và Mapper ghi khi số lượng thao tác hoặc trách nhiệm đòi hỏi. Không cần áp dụng một kiến trúc lớn chỉ để có hai câu truy vấn nhỏ.

### 9.3. Chia sẻ qua namespace khi có chủ sở hữu rõ

MyBatis cho phép tham chiếu một resultMap bằng tên đầy đủ gồm namespace và id, chẳng hạn:

```xml
resultMap="com.example.catalog.read.CategoryQueryMapper.categoryViewMap"
```

Khi làm vậy, cấu hình chứa map phải được nạp và hợp đồng của nó trở thành một phụ thuộc giữa các Mapper.

Chỉ đưa map sang nơi dùng chung khi có nhu cầu thực tế và phạm vi sở hữu rõ ràng. Một kho map chung cho mọi bảng của hệ thống dễ tạo phụ thuộc khó theo dõi: sửa cho một use case nhưng tác động nhiều nơi không liên quan.

## 10. Giữ SQL và resultMap tiến hóa cùng nhau

Một thay đổi hình dạng kết quả có thể cần cập nhật đồng thời:

| Thay đổi | Những phần cần xem lại |
| --- | --- |
| Thêm trường vào mô hình đọc | DTO, SELECT, resultMap, kiểm thử giá trị |
| Đổi alias | Mọi ánh xạ đọc nhãn đó, fragment SQL liên quan |
| Thay nguồn dữ liệu nhưng giữ alias | Ý nghĩa, kiểu, NULL và kiểm thử nghiệp vụ |
| Thêm association | DTO, SQL join hoặc chiến lược lấy dữ liệu, prefix, kiểm thử quan hệ |
| Sửa map được kế thừa | Các map con và truy vấn dùng chúng |
| Tách DTO lớn thành các kiểu nhỏ | Chữ ký Mapper, lớp gọi và hợp đồng dữ liệu từng truy vấn |

`autoMapping="false"` giúp cấu hình rõ ràng, nhưng không tự biến mọi thiếu cột thành lỗi. Một resultMap khai báo đầy đủ vẫn có thể đi cùng SQL quên chọn một cột. Cần kiểm tra dữ liệu cụ thể.

Với truy vấn động, tránh để cùng một phương thức và cùng một DTO mang các tập trường “đã được đọc” khác nhau mà phía gọi không biết. Nếu lựa chọn làm thay đổi hình dạng đáng kể, hãy công bố những hợp đồng đọc riêng.

## 11. Liên hệ với hiệu năng mà không trộn trách nhiệm

Tổ chức theo mục đích đọc thường giúp chọn đúng cột, tránh tải mô tả dài hoặc quan hệ không dùng. Nhưng resultMap không tự tối ưu kế hoạch thực thi, index hoặc số lần truy vấn.

Cần phân biệt:

- DTO/resultMap quyết định hình dạng đối tượng nhận.
- SQL quyết định dữ liệu nào được truy vấn và điều kiện nào được áp dụng.
- Chiến lược lấy quan hệ quyết định dùng join, nested select hoặc cách khác.
- Cấu hình session, giao dịch và cache ảnh hưởng cách thực thi và quan sát dữ liệu.

Một map chi tiết có nested select có thể phát sinh nhiều truy vấn nếu tải quan hệ cho nhiều đối tượng. Một join nhiều collection có thể làm số dòng SQL tăng lớn. Tách map theo mục đích giúp chọn chiến lược thích hợp, nhưng vẫn cần đo và kiểm tra truy vấn thực tế.

Không dùng chung một map lớn chỉ để hy vọng cache sẽ làm phần dữ liệu thừa không còn đáng kể. Hợp đồng dữ liệu nên được thiết kế đúng trước, sau đó tối ưu trong phạm vi cần thiết.

## 12. Kiểm chứng từng hợp đồng đọc

Các kiểm thử nên phản ánh mục đích của mỗi map, không chỉ xác nhận truy vấn trả một đối tượng khác `null`.

### 12.1. Danh sách

Với `findCardsByStatus`, kiểm tra:

- Đúng số sản phẩm theo điều kiện.
- Đúng id, SKU, tên, giá của các phần tử.
- Thứ tự nếu phương thức công bố thứ tự qua SQL.
- Không có giả định rằng mô tả hoặc quan hệ chi tiết đã được tải.

### 12.2. Chi tiết

Với `findDetailsById`, kiểm tra:

- Các thuộc tính chung có đúng giá trị.
- Mô tả được ánh xạ đúng, bao gồm trường hợp có thể `NULL`.
- Danh mục có đúng id, tên khi tồn tại.
- Danh mục là `null` khi quan hệ tùy chọn không hiện diện.
- Không có sản phẩm phù hợp thì trả kết quả theo hợp đồng chọn một đối tượng.

Ví dụ một phần kỳ vọng, giả định dữ liệu và framework kiểm thử đã được chuẩn bị:

```java
ProductDetailsView details = mapper.findDetailsById(10L);

assertNotNull(details);
assertEquals(Long.valueOf(10L), details.getId());
assertEquals("KB-001", details.getSku());
assertEquals("Bàn phím", details.getName());
assertEquals("Bàn phím cơ", details.getDescription());

assertNotNull(details.getCategory());
assertEquals(Long.valueOf(3L), details.getCategory().getId());
assertEquals("Thiết bị nhập", details.getCategory().getName());
```

### 12.3. Phần cấu hình được chia sẻ

Nếu nhiều truy vấn dùng `productCardMap`, mỗi truy vấn vẫn cần được kiểm tra điều kiện và danh sách cột của nó. Kiểm tra một truy vấn không chứng minh các truy vấn còn lại trả đúng alias.

Nếu thay map cha hoặc map con dùng chung, hãy kiểm tra những hợp đồng phụ thuộc. Không chỉ chạy một ca ở nơi khai báo map rồi suy ra mọi nơi tham chiếu đều đúng.

## 13. Những cách tổ chức thường gây khó bảo trì

| Cách tổ chức | Vấn đề dễ gặp |
| --- | --- |
| Một resultMap lớn cho mọi truy vấn của một bảng | Không rõ trường nào đã được đọc, tải dữ liệu thừa |
| Một resultMap mới cho mọi statement giống hình dạng | Nhân bản cấu hình và dễ sửa lệch |
| Kế thừa nhiều tầng chỉ để giảm vài dòng | Khó tìm hợp đồng thực tế của map con |
| Dùng chung map chỉ vì cùng bảng | Che khác biệt về ý nghĩa và hình dạng dữ liệu |
| Một thư mục map chung không có chủ sở hữu | Sửa đổi lan rộng, phụ thuộc khó thấy |
| Dùng entity ghi làm mọi DTO đọc | Trộn kỳ vọng dữ liệu ghi với các hình dạng đọc chưa đầy đủ |
| Đặt tên chung chung như `baseMap`, `map1` | Tốn công lần theo để hiểu mục đích |

Không có một số lượng map tối ưu cho mọi hệ thống. Tiêu chí là mỗi hợp đồng đọc có thể giải thích được, dùng chung có lý do và sửa đổi có phạm vi nhìn thấy được.

## 14. Bài tập thực hành

### Bài tập 1: phân chia mô hình đọc

Một lớp `Product` hiện có 20 thuộc tính. Ba màn hình sử dụng nó:

1. Danh sách cần id, tên, giá.
2. Chi tiết cần thông tin đầy đủ và danh mục.
3. Ô chọn chỉ cần id, tên.

Hãy đề xuất DTO/resultMap cho từng nhu cầu. Giải thích trường hợp nào đáng tách và trường hợp nào có thể dùng chung nếu hợp đồng thực tế giống nhau.

### Bài tập 2: dùng chung theo hình dạng

Hai truy vấn lọc sản phẩm theo trạng thái và theo danh mục đều cần cùng bốn thuộc tính của `ProductCardView`. Hãy viết hai statement cùng tham chiếu một resultMap, bảo đảm danh sách alias của cả hai tương thích.

### Bài tập 3: đánh giá extends

`productDetailsMap` kế thừa `productCardMap`. Một yêu cầu mới muốn thêm thuộc tính chỉ phục vụ màn hình danh sách vào map cha. Hãy phân tích những nơi bị ảnh hưởng và quyết định có nên giữ quan hệ kế thừa hay tách phần chung ổn định hơn.

### Bài tập 4: thống kê không phải chi tiết

Viết mô hình đọc cho kết quả theo danh mục gồm `categoryId`, `categoryName`, `productCount`, `averagePrice`. Chỉ ra vì sao đây là một resultMap khác với `productDetailsMap`, dù SQL đều đọc bảng `product`.

## 15. Ghi nhớ

Hãy tổ chức resultMap theo đối tượng nhận và mục đích đọc. Nhiều truy vấn có cùng hình dạng, cùng ý nghĩa có thể dùng chung một map; những hợp đồng khác nhau nên được công bố rõ bằng DTO và ánh xạ phù hợp.

Tái sử dụng bằng map con hoặc `extends` có ích khi phần chung ổn định và dễ lần theo. Giữ SQL, alias, kiểu đích và kiểm thử nhất quán để mỗi phương thức Mapper trả đúng dữ liệu mà tên và chữ ký của nó đã hứa.