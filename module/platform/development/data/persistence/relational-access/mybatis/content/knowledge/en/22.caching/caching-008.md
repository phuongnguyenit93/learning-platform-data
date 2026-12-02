# Vai trò của useCache và flushCache trên statement

`useCache` và `flushCache` là hai thuộc tính điều khiển những khía cạnh khác nhau của bộ nhớ đệm trong MyBatis. `useCache` quyết định một truy vấn có tham gia cache cấp hai hay không. `flushCache` yêu cầu vô hiệu hóa cache liên quan đến statement; với truy vấn thông thường ở cấp ngoài, nó còn làm local cache của session bị xóa trước khi xử lý truy vấn.

Hai thuộc tính này không tạo một cặp đối nghịch. Đặt `useCache="false"` không đồng nghĩa với xóa cache, và đặt `flushCache="true"` không đồng nghĩa với tắt cache cho kết quả vừa đọc. Cũng không thuộc tính nào tự commit giao dịch.

Bài học trình bày cách dùng chúng trên mapped statement trong XML và annotation, cách chúng phối hợp với hai tầng cache, cùng những giới hạn cần hiểu để tránh đọc dữ liệu cũ.

## 1. Nhắc lại hai tầng cache cần phân biệt

| Tầng cache | Phạm vi thông thường | Điều kiện sử dụng |
|---|---|---|
| Local cache, thường gọi là cấp một | Một `SqlSession` | Có sẵn trong executor; thời gian giữ phụ thuộc `localCacheScope` |
| Cache cấp hai | Các session dùng chung cấu hình cache của mapper namespace trong một factory | Phải bật cơ chế cache phù hợp và khai báo cache cho namespace hoặc tham chiếu cache |

Với một SELECT thông thường trả về kết quả qua MyBatis, đường đọc có thể được hình dung như sau:

```mermaid
flowchart TD
    A[Gọi mapped statement SELECT] --> B{Có yêu cầu flushCache?}
    B -->|Có| C[Đánh dấu xóa cache cấp hai liên quan nếu có]
    B -->|Không| D{Statement được dùng cache cấp hai?}
    C --> D
    D -->|Có và cache có kết quả hợp lệ| E[Trả kết quả từ cache cấp hai]
    D -->|Không hoặc cache miss| F[Đi xuống executor của session]
    F --> G[Xử lý yêu cầu xóa local cache ở ranh giới truy vấn cấp ngoài]
    G --> H{Local cache có kết quả?}
    H -->|Có| I[Trả kết quả local]
    H -->|Không| J[Truy vấn cơ sở dữ liệu]
    J --> K[Lưu kết quả local theo phạm vi cấu hình]
    K --> L[Ghi nhận kết quả cho cache cấp hai nếu được phép]
```

Sơ đồ mô tả các vai trò chính, không biểu diễn mọi nhánh như truy vấn dùng `ResultHandler`, cursor hoặc plugin tùy biến. Điểm cần nhớ là **bỏ qua cache cấp hai vẫn có thể gặp local cache ở phía dưới**.

Trong các ví dụ, giả định dùng câu SELECT thông thường, không có interceptor thay đổi SQL hoặc hành vi cache.

## 2. `useCache`: cho phép truy vấn tham gia cache cấp hai

Ví dụ:

```xml
<select id="findById"
        resultType="com.example.domain.Product"
        useCache="true">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

Khi namespace có cache cấp hai hoạt động, `useCache="true"` cho phép truy vấn phù hợp:

- Tìm kết quả trong cache cấp hai.
- Ghi nhận kết quả đọc để đưa vào cache cấp hai theo vòng đời session/giao dịch.

Thuộc tính này không tự tạo cache cho namespace. Nếu mapper chưa có `<cache/>` hoặc `<cache-ref/>`, chỉ viết `useCache="true"` không làm cache cấp hai xuất hiện.

Cấu hình tối thiểu minh họa:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <cache/>

    <select id="findById"
            resultType="com.example.domain.Product"
            useCache="true">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

Với cache mặc định dùng cơ chế sao chép qua serialization, đối tượng kết quả cần đáp ứng yêu cầu tuần tự hóa thích hợp. Chi tiết đối tượng và triển khai cache cần được kiểm tra khi bật cache cấp hai thật sự.

### 2.1. `useCache="false"` không xóa kết quả đã có

```xml
<select id="findLiveById"
        resultType="com.example.domain.Product"
        useCache="false">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

Statement này không dùng cache cấp hai cho chính truy vấn đó. Nó không yêu cầu xóa các mục cache cấp hai của statement khác hoặc các kết quả cũ đã được giữ trước đó.

Đồng thời, nó vẫn có thể dùng local cache nếu cùng statement, cùng tham số được gọi lại trong một session có `localCacheScope=SESSION`.

```java
Product first = mapper.findLiveById(10L);
Product second = mapper.findLiveById(10L);
// useCache=false không bảo đảm lần thứ hai thực thi SELECT xuống DB.
```

Vì vậy, `useCache=false` phù hợp với mục tiêu “không tham gia cache cấp hai”, chứ chưa đủ cho mục tiêu “mọi lần gọi đều đọc cơ sở dữ liệu”.

### 2.2. `useCache` không biến DML thành thao tác được cache kết quả

`insert`, `update` và `delete` đi qua đường thực thi ghi, không sử dụng cơ chế cache kết quả SELECT. Đặt `useCache="true"` cho một statement ghi không biến số dòng cập nhật thành một mục cache để dùng lại và bỏ qua lần ghi sau.

Đối với DML, thuộc tính đáng quan tâm trong bài này là `flushCache`, vì thao tác ghi thường cần vô hiệu hóa kết quả đọc đã lưu.

## 3. `flushCache`: yêu cầu vô hiệu hóa cache

Ví dụ thông thường:

```xml
<update id="updatePrice" flushCache="true">
    UPDATE product
    SET price = #{price}
    WHERE id = #{id}
</update>
```

Với cache cấp hai, MyBatis xử lý yêu cầu xóa cache gắn với mapped statement thông qua lớp quản lý cache có tính giao dịch. Việc làm trống cache dùng chung được điều phối khi session/giao dịch hoàn tất thích hợp, không nên hiểu là toàn bộ session khác lập tức bị thay đổi ngay khi Java gọi mapper.

Với local cache, cần phân biệt hai trường hợp:

- **DML:** executor xóa local cache khi nhận thao tác ghi, độc lập với việc có đặt `flushCache=true` hay không.
- **SELECT thông thường ở cấp ngoài:** `flushCache=true` làm local cache bị xóa trước khi xử lý truy vấn.

### 3.1. Phạm vi xóa không chỉ là một mã bản ghi

Giả sử cache cấp hai đang chứa:

```text
findById(10)
findById(20)
findOnSale()
countActiveProducts()
```

Khi một update yêu cầu flush cache gắn với namespace, MyBatis không tự suy luận rằng chỉ `findById(10)` bị ảnh hưởng. Toàn bộ cache liên quan được vô hiệu hóa theo cấu hình.

Đây là cơ chế vô hiệu hóa tương đối rộng, giúp tránh phải phân tích phụ thuộc giữa SQL ghi và từng kết quả đọc. Nó không phải bộ theo dõi tự động quan hệ giữa mọi bảng, statement và namespace trong ứng dụng.

### 3.2. `flushCache` không phải `flushStatements`

Hai tên này phục vụ hai việc khác nhau:

| Tên | Ý nghĩa |
|---|---|
| `flushCache` trên mapped statement | Yêu cầu vô hiệu hóa cache |
| `SqlSession.flushStatements()` | Thực thi các statement đã gom ở batch executor |

`flushCache=true` không có nghĩa là commit. `flushStatements()` cũng không có nghĩa là commit hoặc lệnh xóa local cache tổng quát. Trong BATCH executor, một truy vấn có thể làm batch đang chờ được thực thi theo hành vi của executor; đó không phải ý nghĩa riêng của cờ `flushCache`.

## 4. Giá trị mặc định theo loại statement

| Loại statement | `useCache` mặc định có ý nghĩa với kết quả đọc | `flushCache` mặc định |
|---|---|---|
| `<select>` | `true` | `false` |
| `<insert>` | Không cache kết quả như SELECT | `true` |
| `<update>` | Không cache kết quả như SELECT | `true` |
| `<delete>` | Không cache kết quả như SELECT | `true` |

Các mặc định phản ánh nhu cầu phổ biến:

- Đọc dữ liệu có thể dùng cache và không nên xóa cache sau mỗi lần đọc.
- Ghi dữ liệu thường làm các kết quả đọc trước đó không còn đáng tin cậy.

Việc SELECT mặc định `useCache=true` không đồng nghĩa ứng dụng đã bật cache cấp hai. Ngoài cờ ở statement, vẫn cần cấu hình cache ở namespace và các điều kiện sử dụng tương ứng.

Với cấu hình annotation, chính sách mặc định của `flushCache` được biểu đạt bằng giá trị `DEFAULT`, để MyBatis chọn theo loại statement. Không nên nhầm `DEFAULT` với việc luôn tắt flush.

## 5. Ma trận kết hợp trên SELECT

Xét SELECT được gọi ở cấp ngoài, namespace có cache cấp hai và `localCacheScope=SESSION`:

| `useCache` | `flushCache` | Hành vi chính |
|---|---|---|
| `true` | `false` | Có thể dùng cache cấp hai; nếu đi xuống executor, vẫn có thể dùng local cache |
| `false` | `false` | Bỏ qua cache cấp hai, nhưng vẫn có thể dùng local cache |
| `true` | `true` | Vô hiệu hóa cache liên quan, xóa local cache trước truy vấn; kết quả mới vẫn có thể được ghi nhận để cache |
| `false` | `true` | Vô hiệu hóa cache liên quan, xóa local cache trước truy vấn, không dùng cache cấp hai cho kết quả statement này |

### 5.1. `true / false`: đọc dữ liệu có thể cache

```xml
<select id="findCategoryById"
        resultType="com.example.domain.Category"
        useCache="true"
        flushCache="false">
    SELECT id, name FROM category WHERE id = #{id}
</select>
```

Đây là cấu hình đọc thông thường. Nó thích hợp khi dữ liệu và đường cập nhật đáp ứng chính sách vô hiệu hóa cache đã thiết kế, chẳng hạn danh mục ít thay đổi và các thao tác sửa danh mục được gắn đúng cache.

### 5.2. `false / false`: không tham gia cache cấp hai

```xml
<select id="findCurrentStock"
        resultType="java.lang.Integer"
        useCache="false"
        flushCache="false">
    SELECT available_quantity FROM stock WHERE product_id = #{productId}
</select>
```

Cấu hình không tự xóa cache của các statement khác. Nếu cùng session đọc tồn kho nhiều lần, local cache vẫn có thể tái sử dụng kết quả. Khi cần đọc lại ở mỗi lần gọi, phải xử lý local cache hoặc lựa chọn vòng đời session phù hợp.

### 5.3. `true / true`: xóa rồi vẫn cho phép cache kết quả mới

```xml
<select id="reloadCategoryById"
        resultType="com.example.domain.Category"
        useCache="true"
        flushCache="true">
    SELECT id, name FROM category WHERE id = #{id}
</select>
```

Mỗi lần gọi cấp ngoài đều yêu cầu vô hiệu hóa trước khi đọc, nhưng kết quả vừa lấy vẫn đủ điều kiện tham gia cache cấp hai. Không có mâu thuẫn: cờ thứ nhất điều khiển việc dùng cache, cờ thứ hai điều khiển việc xóa.

Tuy nhiên, xóa cả cache namespace sau mỗi lần gọi một truy vấn đọc có thể làm giảm mạnh cache hit của những truy vấn khác. Đây là một chính sách cần chủ đích, không phải thiết lập mặc định cho mọi API có chữ “refresh”.

### 5.4. `false / true`: bỏ qua cache và vô hiệu hóa cache liên quan

```xml
<select id="refreshCurrentStock"
        resultType="java.lang.Integer"
        useCache="false"
        flushCache="true">
    SELECT available_quantity FROM stock WHERE product_id = #{productId}
</select>
```

Với lời gọi cấp ngoài, local cache cũ bị xóa và cache cấp hai không được dùng cho kết quả này. Nhưng statement đồng thời yêu cầu vô hiệu hóa cache liên quan, có thể rộng hơn nhu cầu chỉ đọc một sản phẩm.

Nếu chỉ muốn lần đọc hiện tại bỏ qua cache cấp hai mà không làm mất các mục cache chung khác, có thể dùng `useCache=false` kết hợp `clearCache()` trên đúng session, hoặc dùng phạm vi local `STATEMENT` theo thiết kế. Các lựa chọn này vẫn phải xét isolation của giao dịch cơ sở dữ liệu.

## 6. Ví dụ đầy đủ: đọc và cập nhật sản phẩm

Đối tượng kết quả đơn giản dùng được với cấu hình cache mặc định:

```java
package com.example.domain;

public class Product implements java.io.Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;
    private java.math.BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public java.math.BigDecimal getPrice() { return price; }
    public void setPrice(java.math.BigDecimal price) { this.price = price; }
}
```

Mapper interface:

```java
package com.example.persistence;

public interface ProductMapper {
    com.example.domain.Product findById(long id);

    com.example.domain.Product findWithoutSecondLevelCache(long id);

    int updatePrice(@org.apache.ibatis.annotations.Param("id") long id,
                    @org.apache.ibatis.annotations.Param("price")
                    java.math.BigDecimal price);
}
```

XML:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <cache/>

    <select id="findById"
            resultType="com.example.domain.Product"
            useCache="true"
            flushCache="false">
        SELECT id, name, price FROM product WHERE id = #{id}
    </select>

    <select id="findWithoutSecondLevelCache"
            resultType="com.example.domain.Product"
            useCache="false"
            flushCache="false">
        SELECT id, name, price FROM product WHERE id = #{id}
    </select>

    <update id="updatePrice" flushCache="true">
        UPDATE product SET price = #{price} WHERE id = #{id}
    </update>
</mapper>
```

Dùng session thủ công để biểu diễn ranh giới rõ ràng:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(10L);
    Product second = mapper.findById(10L);

    mapper.updatePrice(10L, new java.math.BigDecimal("180000"));
    // DML xóa local cache và yêu cầu vô hiệu hóa cache namespace.

    Product afterUpdate = mapper.findById(10L);
    // Đọc trong cùng transaction, không dùng lại local cache trước DML.

    session.commit();
    // Hoàn tất ghi dữ liệu và áp dụng các thay đổi cache được quản lý.
}
```

Mục cache cấp hai cũng gắn với statement, SQL và tham số, không chỉ với bảng hoặc ID. Vì vậy, `findById(10L)` và `findWithoutSecondLevelCache(10L)` là hai statement khác nhau, dù SQL giống nhau.

## 7. Cache cấp hai và giao dịch: yêu cầu xóa chưa phải hiệu lực toàn cục ngay lập tức

MyBatis có lớp quản lý cache giao dịch để tránh công bố thay đổi cache một cách đơn giản, tách rời kết quả commit/rollback.

Một kịch bản minh họa:

```text
Session A:
  SELECT -> đọc DB, ghi nhận kết quả để cache
  COMMIT -> công bố kết quả cache phù hợp

Session B:
  UPDATE flushCache=true
  COMMIT -> áp dụng việc vô hiệu hóa cache liên quan
```

Nếu session B rollback thay vì commit, yêu cầu xóa cache của giao dịch đó không được xử lý giống một cập nhật đã commit. Không nên mô tả `flushCache=true` như “gọi mapper xong là mọi session đều mất dữ liệu cache ngay lập tức”.

Trong chính session có yêu cầu clear, MyBatis có thể ngăn dùng lại nội dung cache cấp hai cũ qua cơ chế cache giao dịch. Cùng lúc, đường DML đã xóa local cache của session. Hai cơ chế phối hợp để session không đơn giản lấy lại kết quả local trước thao tác ghi.

Một số điểm cần giữ riêng biệt:

- Local cache của session khác không bị xóa chỉ vì cache cấp hai bị vô hiệu hóa.
- Giao dịch đang chạy có thể nhìn dữ liệu theo snapshot của cơ sở dữ liệu.
- Cạnh tranh giữa các giao dịch và cơ chế cache không tự tạo bảo đảm tuyến tính hóa cho mọi lần đọc/ghi.
- Tác nhân ghi bên ngoài MyBatis không tự thông báo cho cache MyBatis mặc định.

Trong ứng dụng Spring, hãy để transaction manager cùng MyBatis-Spring điều phối vòng đời session và giao dịch. Không gọi `commit()` trên `SqlSessionTemplate` để buộc cache đồng bộ; template không cho application code tự điều khiển thao tác đó.

## 8. Vì sao không nên tùy tiện đặt `flushCache=false` cho UPDATE?

Giả sử một namespace vừa đọc vừa ghi bảng `product` và có cache cấp hai:

```xml
<update id="updatePrice" flushCache="false">
    UPDATE product SET price = #{price} WHERE id = #{id}
</update>
```

Diễn tiến có thể xảy ra:

1. Session A đọc giá cũ và kết thúc theo cách công bố kết quả vào cache cấp hai.
2. Session B cập nhật giá mới, nhưng không yêu cầu xóa cache cấp hai.
3. Session B commit dữ liệu mới.
4. Session C gọi SELECT được phép dùng cache và nhận giá cũ.

Điều dễ gây nhầm là session B có thể đọc lại đúng giá mới sau update. Local cache của B đã bị xóa bởi đường DML, nên hiện tượng trong session cập nhật không chứng minh cache cấp hai của ứng dụng còn nhất quán.

`flushCache=false` không giữ local cache của DML; nó chủ yếu có thể bỏ mất yêu cầu vô hiệu hóa cache cấp hai. Cần một lý do rõ ràng và một chính sách nhất quán khác nếu muốn thay đổi mặc định.

Một statement ghi không ảnh hưởng bất kỳ kết quả nào đang cache có thể là trường hợp cần xem xét riêng. Nhưng MyBatis không tự xác minh kết luận đó; trách nhiệm thuộc về thiết kế SQL và cache của ứng dụng.

## 9. Invalidation đi theo namespace hoặc cache dùng chung, không tự đi theo bảng

Một cấu trúc thường gặp:

```text
ProductReadMapper  -> SELECT product, có <cache/>
ProductWriteMapper -> UPDATE product
```

Nếu hai mapper có cache độc lập hoặc write mapper không tham chiếu cache của read mapper, mặc định `flushCache=true` trên write không làm MyBatis tự tìm mọi namespace đang đọc bảng `product`.

Giải pháp có thể là đặt các thao tác có quan hệ vào cùng namespace, hoặc cho chúng dùng chung cache có chủ đích bằng `cache-ref`:

```xml
<!-- ProductReadMapper.xml -->
<mapper namespace="com.example.persistence.ProductReadMapper">
    <cache/>

    <select id="findById" resultType="com.example.domain.Product">
        SELECT id, name, price FROM product WHERE id = #{id}
    </select>
</mapper>
```

```xml
<!-- ProductWriteMapper.xml -->
<mapper namespace="com.example.persistence.ProductWriteMapper">
    <cache-ref namespace="com.example.persistence.ProductReadMapper"/>

    <update id="updatePrice" flushCache="true">
        UPDATE product SET price = #{price} WHERE id = #{id}
    </update>
</mapper>
```

Hai namespace giờ tham chiếu cùng cache. DML của write mapper có thể vô hiệu hóa cache dùng chung theo cơ chế giao dịch.

Tuy nhiên, nếu một truy vấn JOIN ở namespace thứ ba cũng phụ thuộc vào `product`, nó không tự trở thành thành viên của chính sách này. Cần lập bản đồ phụ thuộc giữa các đường ghi và các nhóm kết quả được cache trước khi bật cache rộng rãi.

Dùng chung cache làm phạm vi xóa rộng hơn. Hãy cân nhắc tính đúng đắn trước, rồi mới đánh giá ảnh hưởng đến cache hit và hiệu năng.

## 10. Cấu hình bằng annotation

Ví dụ mapper dùng annotation và cache namespace:

```java
@org.apache.ibatis.annotations.CacheNamespace
public interface CategoryMapper {

    @org.apache.ibatis.annotations.Select("""
        SELECT id, name FROM category WHERE id = #{id}
        """)
    @org.apache.ibatis.annotations.Options(
        useCache = true,
        flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.FALSE
    )
    Category findById(long id);

    @org.apache.ibatis.annotations.Select("""
        SELECT id, name FROM category WHERE id = #{id}
        """)
    @org.apache.ibatis.annotations.Options(
        useCache = false,
        flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE
    )
    Category refreshById(long id);

    @org.apache.ibatis.annotations.Update("""
        UPDATE category SET name = #{name} WHERE id = #{id}
        """)
    @org.apache.ibatis.annotations.Options(
        flushCache = org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE
    )
    int rename(@org.apache.ibatis.annotations.Param("id") long id,
               @org.apache.ibatis.annotations.Param("name") String name);
}
```

`Category` cần ánh xạ được các cột trả về và đáp ứng yêu cầu của cache được chọn.

`Options.FlushCachePolicy` có ba ý nghĩa:

| Giá trị | Ý nghĩa |
|---|---|
| `DEFAULT` | Dùng mặc định theo loại statement |
| `TRUE` | Yêu cầu flush cache |
| `FALSE` | Không yêu cầu flush cache qua thuộc tính statement |

Trên DML, `FALSE` vẫn không ngăn local cache bị xóa ở đường executor update. Đây là hành vi cần nhớ dù cấu hình bằng XML hay annotation.

Không cấu hình lặp một statement bằng cả XML và annotation theo cách mâu thuẫn. Mỗi mapped statement cần có nguồn định nghĩa rõ ràng để người bảo trì biết chính sách nào đang thực sự được dùng.

## 11. Các lựa chọn thường bị nhầm

| Cấu hình hoặc API | Thực sự điều khiển điều gì? |
|---|---|
| `useCache=false` | Bỏ tham gia cache cấp hai cho truy vấn phù hợp |
| `flushCache=true` | Yêu cầu vô hiệu hóa cache liên quan; SELECT cấp ngoài còn xóa local cache trước truy vấn |
| `localCacheScope=STATEMENT` | Không giữ local cache qua các lượt thực thi statement độc lập |
| `cacheEnabled=false` | Tắt cơ chế cache cấp hai ở mức cấu hình, không phải tắt local cache |
| `SqlSession.clearCache()` | Xóa local cache của session hiện tại |
| `<cache flushInterval="..."/>` | Điều khiển chu kỳ xóa theo cơ chế cache cấp hai tương ứng |
| Commit hoặc rollback | Xử lý ranh giới giao dịch, đồng thời tác động đến vòng đời cache |

Ví dụ, để một truy vấn không dùng cache cấp hai và không tái sử dụng local cache từ lần gọi trước, có thể dùng `useCache=false` cùng `localCacheScope=STATEMENT`. Cách này khác với `flushCache=true`: nó không yêu cầu xóa cache cấp hai của cả namespace sau mỗi lần gọi.

Chọn cấu hình theo phạm vi cần tác động thay vì chọn theo tên gọi nghe có vẻ “làm mới”.

## 12. Không dùng hai cờ này thay cho tính đúng đắn của giao dịch

Một truy vấn đã bỏ qua cache vẫn có thể đọc dữ liệu cũ theo transaction isolation. Ví dụ, một giao dịch dùng snapshot ổn định có thể tiếp tục thấy phiên bản dữ liệu trước khi giao dịch khác commit, dù SQL đã được gửi lại xuống cơ sở dữ liệu.

Ngược lại, đọc từ cơ sở dữ liệu đúng thời điểm cũng không ngăn race condition:

```text
Giao dịch A đọc tồn kho = 1
Giao dịch B đọc tồn kho = 1
A và B cùng quyết định bán một sản phẩm
```

`useCache=false` hoặc `flushCache=true` không tự giải quyết tình huống này. Tính đúng đắn cần câu lệnh cập nhật có điều kiện, kiểm tra số dòng ảnh hưởng, optimistic locking hoặc cơ chế khóa phù hợp.

Với SQL ghi có dữ liệu trả về như `UPDATE ... RETURNING`, nếu được khai báo dưới dạng `<select>`, cần cấu hình theo đúng tác dụng ghi thực sự. Ở phiên bản hỗ trợ, `affectData=true` phục vụ quản lý trạng thái giao dịch, còn `flushCache=true` và `useCache=false` có thể cần thiết theo chính sách cache. Không giả định MyBatis luôn suy ra tác dụng ghi chỉ bằng cách đọc chuỗi SQL.

## 13. Kiểm thử từng vai trò một cách rõ ràng

Một kiểm thử tốt cần quan sát SQL thực thi, ranh giới session/giao dịch và giá trị trả về. Không chỉ nhìn số lần gọi mapper trong mock test.

### 13.1. Xác minh `useCache=false` vẫn có local cache

- Dùng một session có phạm vi local `SESSION`.
- Gọi cùng SELECT có `useCache=false` hai lần với cùng tham số.
- Quan sát JDBC: lần thứ hai có thể không gửi SELECT.
- Gọi `session.clearCache()` rồi đọc lại để xác nhận sự khác biệt.

### 13.2. Xác minh cache cấp hai qua hai session

- Bật cache ở đúng namespace.
- Session A gọi SELECT dùng cache và commit rõ ràng.
- Đóng A, mở session B, gọi cùng statement và tham số.
- Quan sát SQL để xác định B có dùng cache cấp hai hay không.

Nếu chỉ gọi hai lần trong cùng session, kết quả có thể đến từ local cache; điều đó chưa chứng minh cache cấp hai hoạt động.

### 13.3. Xác minh invalidation sau ghi

- Tạo cache cấp hai bằng một lần đọc đã hoàn tất phù hợp.
- Mở session mới, thực hiện update mặc định hoặc `flushCache=true`, rồi commit.
- Mở session khác để đọc lại.
- Kiểm tra dữ liệu mới và SQL thực tế.

Có thể thêm trường hợp update `flushCache=false` để tái hiện nguy cơ dữ liệu cũ, nhưng cần cô lập dữ liệu kiểm thử để không để lại cache không nhất quán cho test khác.

### 13.4. Xác minh rollback không bị nhầm là commit

Thực hiện update rồi rollback, sau đó đọc từ session mới. Kiểm tra cả dữ liệu trong cơ sở dữ liệu và hành vi cache theo cấu hình. Không giả định một lần gọi mapper đã công bố mọi thay đổi cache dùng chung ngay lập tức.

Với Spring, test có `@Transactional` có thể trì hoãn commit thật cho đến khi test kết thúc và thường rollback. Nếu đang kiểm tra vòng đời cache cấp hai, cần chủ động kiểm soát ranh giới đó hoặc gọi service từ test không có giao dịch bao ngoài.

## 14. Chính sách thực hành cho một ứng dụng MyBatis

Một điểm khởi đầu dễ kiểm soát là giữ mặc định của statement, chỉ bật cache cấp hai cho nhóm dữ liệu có đường cập nhật và phạm vi invalidation rõ ràng.

Khi cần thay đổi, hãy trả lời các câu hỏi cụ thể:

1. Kết quả này có được phép dùng lại giữa nhiều session không?
2. Lần đọc này có được phép dùng lại kết quả trong cùng session không?
3. Những statement ghi nào có thể làm kết quả đó lỗi thời?
4. Chúng có gắn với đúng cache dùng chung không?
5. Cache được công bố hoặc vô hiệu hóa ở ranh giới giao dịch nào?
6. Nếu có ghi ngoài MyBatis, cơ chế nào giữ tính nhất quán?

`useCache` trả lời chủ yếu câu hỏi truy vấn có tham gia cache cấp hai. `flushCache` biểu đạt yêu cầu vô hiệu hóa cache liên quan, với tác động local cần xét theo loại statement. Hiểu đúng hai vai trò giúp chọn cấu hình vừa đủ và dự đoán được hành vi đọc sau ghi trong ứng dụng Java.