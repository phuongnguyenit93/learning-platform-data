# Chế độ readOnly và sao chép giá trị trong cache cho phép thay đổi

Khi bật cache cấp hai cho mapper MyBatis, một câu hỏi quan trọng là: các bên đọc có nhận cùng một đối tượng Java hay mỗi bên nhận một bản sao? Thuộc tính `readOnly` của `<cache>` quyết định chính sách này đối với cơ chế cache mặc định.

`readOnly="true"` yêu cầu ứng dụng coi kết quả là dữ liệu chỉ đọc và cho phép cache chia sẻ đối tượng. `readOnly="false"`, cũng là giá trị mặc định, dùng cơ chế sao chép bằng Java serialization để hạn chế việc một bên sửa đối tượng đã lấy từ cache rồi làm thay đổi dữ liệu mà bên khác nhận được.

Tên gọi dễ gây hiểu nhầm: `readOnly=true` không làm đối tượng Java tự trở nên bất biến; `readOnly=false` cũng không làm MyBatis tự ghi những thay đổi trên đối tượng xuống cơ sở dữ liệu. Bài học tập trung vào quyền sở hữu đối tượng, thời điểm sao chép và cách lựa chọn cấu hình phù hợp.

## 1. Phạm vi của `readOnly`

Cấu hình XML:

```xml
<mapper namespace="com.example.persistence.ProductMapper">
    <cache readOnly="false"/>

    <select id="findById" resultType="com.example.domain.Product">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

Thuộc tính này thuộc **cache cấp hai** của mapper namespace. Nó không điều khiển:

- Local cache của một `SqlSession`.
- Chế độ read-only của JDBC connection.
- Quyền ghi của tài khoản cơ sở dữ liệu.
- `@Transactional(readOnly = true)` của Spring.
- Khả năng gọi setter trên đối tượng Java.

Nếu namespace không có cache cấp hai, việc bàn đến chế độ sao chép của cache namespace chưa tạo ra thay đổi cho các truy vấn của nó. Các statement cũng phải được phép dùng cache và đáp ứng điều kiện sử dụng tương ứng.

Các giải thích dưới đây giả định triển khai cache chuẩn do MyBatis lắp ghép. Với `type` cache tùy chỉnh hoặc hệ thống cache ngoài, cần kiểm tra cơ chế lưu trữ và decorator thực tế; không mặc nhiên coi mọi triển khai đều có cùng chính sách serialization.

## 2. Hai chế độ có ý nghĩa gì?

| Cấu hình XML | Hành vi với cache chuẩn | Hệ quả cho ứng dụng |
|---|---|---|
| `readOnly="true"` | Không dùng lớp sao chép bằng serialization cho giá trị cache | Có thể chia sẻ cùng object graph giữa các bên đọc; ứng dụng phải giữ dữ liệu chỉ đọc |
| `readOnly="false"` | Dùng cơ chế read/write cache với serialization | Giá trị đọc từ cache được tái tạo từ dữ liệu đã tuần tự hóa; object graph cần tuần tự hóa được |

Trong tài liệu và mã MyBatis, có thể gặp tên **read/write cache** cho chế độ `readOnly=false`. Tên này nói về khả năng bên gọi thay đổi bản sao của giá trị cache mà không trực tiếp sửa bản được lưu chung. Nó không biến cache thành kho lưu thay đổi nghiệp vụ.

Với chế độ mặc định:

```xml
<cache/>
```

có thể hiểu phần chính sách sao chép tương đương:

```xml
<cache readOnly="false"/>
```

## 3. `readOnly=true`: chia sẻ nhanh nhưng cần dữ liệu bất biến

Ví dụ một cache lưu kết quả đọc sản phẩm:

```xml
<cache readOnly="true"/>
```

Khi nhiều session đọc trúng cùng mục cache cấp hai, kết quả có thể tham chiếu đến cùng các đối tượng Java được giữ trong cache. Cache không cần tuần tự hóa rồi dựng lại một bản riêng cho từng lần đọc.

```mermaid
flowchart LR
    Cache[Một object graph trong cache] --> A[Session A đọc]
    Cache --> B[Session B đọc]
    Cache --> C[Session C đọc]
    B --> M[Sửa một đối tượng dùng chung]
    M --> Cache
```

Nếu kết quả thật sự bất biến, chia sẻ tham chiếu là một lựa chọn hợp lý. Nếu kết quả có setter hoặc chứa collection có thể thay đổi, nó có thể tạo lỗi lây nhiễm giữa các request.

### 3.1. Ví dụ dữ liệu bị sửa trong bộ nhớ cache

Giả sử cache đã được làm nóng bằng một lần đọc và hoàn tất session/giao dịch phù hợp:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.findById(10L);
    session.commit();
}
```

Session B đọc từ cache rồi sửa đối tượng để hiển thị:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(10L);
    product.setName("Tên tạm cho màn hình B");

    // Không chạy UPDATE.
    session.commit();
}
```

Session C sau đó có thể nhận tên đã sửa trong bộ nhớ:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    Product product = session.getMapper(ProductMapper.class).findById(10L);
    System.out.println(product.getName());
    session.commit();
}
```

Điều này có thể xảy ra dù tên trong cơ sở dữ liệu không thay đổi. Các session dùng chung một tham chiếu từ cache cấp hai đã bị application code sửa.

Commit ở ví dụ không làm MyBatis tự phát hiện setter rồi sinh SQL. Nó chỉ biểu diễn vòng đời giao dịch/session rõ ràng; nguyên nhân thay đổi cache là đối tượng dùng chung đã bị sửa trực tiếp.

### 3.2. Đóng session không thu hồi đối tượng đã trả về

Nếu application code còn giữ một tham chiếu đến đối tượng được chia sẻ, đóng session không làm tham chiếu đó mất hiệu lực. Một lớp giao diện, tác vụ nền hoặc đoạn mã gọi sau này vẫn có thể sửa đối tượng và làm thay đổi giá trị cache khi đối tượng đó còn được cache giữ.

Vì vậy, chỉ quy ước “không sửa trong DAO” chưa đủ. Toàn bộ đường đi của kết quả cần tuân thủ hợp đồng chỉ đọc, hoặc lớp trả dữ liệu phải tạo bản sao trước khi giao cho bên được phép thay đổi.

## 4. `readOnly=false`: sao chép qua Java serialization

Với cache chuẩn:

```xml
<cache readOnly="false"/>
```

MyBatis dùng decorator sao chép, thường được biết đến qua `SerializedCache`. Cách hoạt động chính:

1. Khi công bố một giá trị vào cache, giá trị được tuần tự hóa thành dữ liệu nhị phân.
2. Cache phía dưới giữ biểu diễn tuần tự hóa đó.
3. Khi đọc trúng cache, MyBatis giải tuần tự hóa để tạo object graph trả về.

```mermaid
flowchart LR
    Q[Kết quả Java cần cache] --> S[Serialization]
    S --> Bytes[Dữ liệu nhị phân trong cache]
    Bytes --> D1[Deserialization cho lần đọc A]
    Bytes --> D2[Deserialization cho lần đọc B]
    D1 --> A[Object graph A]
    D2 --> B[Object graph B]
```

Nếu bên A sửa một thuộc tính trên đối tượng được dựng lại từ cache, biểu diễn nhị phân mà cache đang giữ không tự đổi theo setter đó. Bên B có thể nhận một object graph khác, tái tạo từ giá trị đã lưu.

### 4.1. Ví dụ sửa bản sao không làm đổi giá trị cache chung

Sau khi làm nóng cache với tên `Bàn phím`:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    Product product = session.getMapper(ProductMapper.class).findById(10L);
    product.setName("Tên tạm chỉ dùng ở B");
    session.commit();
}
```

Một session mới đọc trúng cùng mục cache thường vẫn nhận tên `Bàn phím`, vì lần sửa trên đối tượng đã giải tuần tự hóa không sửa mảng byte được lưu trong cache.

Đây là sự cô lập đối tượng ở tầng cache, không phải cơ chế rollback tự động cho mọi biến Java và cũng không phải một lần cập nhật dữ liệu nghiệp vụ.

### 4.2. Không phải gọi `clone()` trên entity

Cơ chế mặc định không yêu cầu lớp domain triển khai `Cloneable`, không dựa vào một phương thức `clone()` do ứng dụng viết và không chỉ sao chép vài trường trực tiếp.

Java serialization đi qua các đối tượng có thể tuần tự hóa trong object graph. Hành vi chính xác còn chịu ảnh hưởng bởi `transient`, các phương thức serialization tùy chỉnh và những quy tắc của Java serialization. Vì vậy, nên hiểu nó là bản sao theo hợp đồng serialization, không phải lời hứa sao chép mọi trạng thái runtime của một đối tượng bất kỳ.

## 5. `Serializable` phải đúng cho cả object graph

Ví dụ đối tượng kết quả:

```java
package com.example.domain;

import java.io.Serializable;
import java.math.BigDecimal;

public class Product implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long id;
    private String name;
    private BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

`Long`, `String` và `BigDecimal` đáp ứng việc tuần tự hóa thông thường, nên ví dụ phù hợp với cache read/write mặc định.

Nhưng chỉ thêm `implements Serializable` ở lớp gốc chưa chắc đủ:

```java
public class ProductDetail implements java.io.Serializable {
    private static final long serialVersionUID = 1L;

    private Category category;
    // Nếu Category không tuần tự hóa được, object graph vẫn có thể lỗi.
}
```

Các đối tượng con mà serialization đi tới cũng phải có cơ chế tuần tự hóa thích hợp. Cần xem xét:

- Entity hoặc DTO lồng nhau.
- Các phần tử bên trong `List`, `Set`, `Map`.
- Lớp collection cụ thể được giữ trong đối tượng.
- Proxy, lazy loader hoặc trường phụ trợ được framework thêm vào.
- Trường tham chiếu đến tài nguyên như connection, stream hoặc service.

Không nên đưa tài nguyên runtime vào DTO được cache. Một DTO dữ liệu độc lập, có phạm vi rõ ràng, thường dễ kiểm soát hơn một object graph lớn gắn với hạ tầng.

### 5.1. `transient` không phải cách sửa mọi lỗi serialization

Có thể đánh dấu một trường là `transient` để không lưu nó theo cơ chế mặc định. Sau deserialization, trường đó thường không còn giá trị như trước nếu không có logic tái tạo riêng.

Nếu trường là dữ liệu nghiệp vụ cần trả về, đánh dấu `transient` chỉ để hết exception sẽ làm thay đổi nội dung kết quả lấy từ cache. Cần quyết định dựa trên ý nghĩa của dữ liệu, không chỉ dựa trên việc quá trình serialization có chạy qua hay không.

### 5.2. Record vẫn cần hợp đồng serialization khi dùng cơ chế này

Một record dùng làm DTO không tự động tuần tự hóa được chỉ vì nó là record. Khi cache read/write cần Java serialization, phải khai báo và bảo đảm các thành phần phù hợp:

```java
public record ProductSnapshot(
        Long id,
        String name,
        java.math.BigDecimal price
) implements java.io.Serializable {
}
```

Ví dụ record giả định phiên bản Java hỗ trợ record. Việc chọn record chủ yếu giúp thể hiện dữ liệu bất biến ở mức thuộc tính; nó không thay thế yêu cầu của cache được sử dụng.

## 6. Thời điểm sao chép: lưu ý kết quả cache miss trước commit

`readOnly=false` không bảo đảm rằng kết quả được chụp thành bản sao ngay tại thời điểm câu SELECT trả về.

MyBatis quản lý cache cấp hai qua cơ chế cache có tính giao dịch. Một kết quả đọc mới có thể được giữ chờ để công bố vào cache khi session/giao dịch hoàn tất. Với cơ chế chuẩn, serialization xảy ra khi giá trị được đưa vào cache bên dưới.

Xét một lần cache miss:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession(false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(10L); // Cache miss, đọc DB.
    product.setName("Tên đã sửa trước khi công bố cache");

    session.commit();
}
```

Nếu kết quả đang chờ công bố giữ cùng tham chiếu với đối tượng vừa bị sửa, giá trị được tuần tự hóa ở bước công bố có thể đã chứa tên mới trong bộ nhớ. Lần đọc sau có thể nhận giá trị đó dù chưa từng có UPDATE thay tên trong cơ sở dữ liệu.

Như vậy, sự bảo vệ do `readOnly=false` thể hiện rõ với **giá trị đã được lưu vào cache và được đọc lại thành bản sao**. Nó không cho phép application code tùy ý sửa mọi kết quả cache miss trước thời điểm công bố mà không ảnh hưởng nội dung sẽ được cache.

Cách thiết kế an toàn là coi dữ liệu mapper trả về như dữ liệu đọc, rồi tạo một DTO hoặc bản sao riêng trước khi sửa để trình bày, tính toán hoặc chuẩn bị command cập nhật.

## 7. Local cache không được sao chép chỉ vì `readOnly=false`

Cấu hình `<cache readOnly="false"/>` không thay đổi chính sách giữ tham chiếu của local cache trong một `SqlSession`.

Giả sử truy vấn đi xuống local executor và kết quả được giữ ở đó:

```java
Product first = mapper.findById(10L);
first.setName("Tên chỉ sửa trong session");
Product second = mapper.findById(10L);
```

Nếu lần thứ hai lấy từ local cache, `second` có thể quan sát thay đổi trên cùng đối tượng. Không thể suy ra rằng mỗi lần gọi mapper trong cùng session luôn nhận bản sao chỉ vì cache cấp hai dùng read/write.

Đường thực thi thực tế còn tùy lần gọi có hit cache cấp hai hay đi xuống local cache. Cách diễn đạt chính xác là: `readOnly` điều khiển cơ chế lưu và lấy của cache cấp hai chuẩn; nó không tạo cam kết “mọi kết quả mapper đều độc lập”.

| Nguồn kết quả | `readOnly=false` của cache cấp hai có bảo đảm sao chép ở đây không? |
|---|---|
| Cache cấp hai chuẩn đã có dữ liệu | Có cơ chế serialization/deserialization theo cấu hình |
| Local cache của session | Không áp đặt chính sách sao chép cho local cache |
| Kết quả mới vừa đọc từ JDBC | Không phải mặc định chụp bản sao ngay trước khi trả về |
| Cache tùy chỉnh | Phải xem cơ chế thực tế |

Nếu ứng dụng cần tránh giữ local cache qua nhiều lần gọi độc lập, có thể cân nhắc `localCacheScope=STATEMENT`. Đây là một quyết định khác với `readOnly` và vẫn không biến đối tượng kết quả thành bất biến.

## 8. Read-only cache và thread safety

Cache chuẩn có thể dùng các wrapper để đồng bộ hoạt động đọc/ghi map nội bộ. Điều đó không làm mọi đối tượng được cache tự trở nên thread-safe.

Với `readOnly=true`, hai luồng có thể cùng giữ một `Product` có setter. Nếu một luồng sửa tên và luồng khác sửa giá, ứng dụng có thể gặp trạng thái không nhất quán, mất cập nhật trong bộ nhớ hoặc quan sát dữ liệu ở thời điểm không mong muốn.

Khóa bảo vệ thao tác lấy giá trị từ cache thường không được giữ trong suốt quá trình application code sử dụng đối tượng. Vì thế, không thể dựa vào việc cache “có synchronized” để cho phép sửa dữ liệu dùng chung tùy ý.

Với dữ liệu chỉ đọc thật sự, chia sẻ object graph bất biến giúp giảm đáng kể loại vấn đề này. Nhưng tính bất biến phải bao trùm toàn bộ phần trạng thái có thể truy cập, không chỉ các trường trực tiếp của lớp gốc.

## 9. Bất biến nông và bất biến sâu

Một record chứa collection chưa chắc bất biến sâu:

```java
public record CategoryView(Long id, java.util.List<String> labels) {
}
```

Bên gọi vẫn có thể làm:

```java
category.labels().add("Nhãn mới");
```

nếu `labels` là list có thể thay đổi. Khi dùng `readOnly=true`, thay đổi đó có thể tác động đến mọi bên đang chia sẻ cùng graph.

Một phương án chặt chẽ hơn là tạo bản sao không thể thay đổi khi xây dựng DTO:

```java
public record CategoryView(Long id, java.util.List<String> labels) {
    public CategoryView {
        labels = java.util.List.copyOf(labels);
    }
}
```

Trong ví dụ, phần tử là `String`, vốn bất biến. Nếu list chứa đối tượng con có setter, chỉ `List.copyOf` vẫn chưa tạo bất biến sâu cho các phần tử.

Tương tự, `Collections.unmodifiableList` là một view không cho sửa qua chính view đó; nếu một nơi khác còn giữ list nền có thể thay đổi, dữ liệu vẫn có thể biến đổi. Cần kiểm soát quyền sở hữu collection và phần tử khi chọn chia sẻ tham chiếu.

MyBatis còn có thể cache cả collection kết quả ở tầng nội bộ. Không chỉ entity, việc sửa danh sách kết quả cũng cần tuân theo hợp đồng sở hữu của đường truy vấn và cache đang dùng.

## 10. Cấu hình annotation dùng tên ngược với XML

Trong XML:

```xml
<cache readOnly="true"/>
```

Trong annotation, thuộc tính tương ứng của `@CacheNamespace` là **`readWrite`**:

```java
@org.apache.ibatis.annotations.CacheNamespace(readWrite = false)
public interface CategoryMapper {
    // Các statement đọc danh mục bất biến.
}
```

Bảng đối chiếu:

| XML | Annotation | Ý nghĩa |
|---|---|---|
| `readOnly="true"` | `readWrite = false` | Cho phép chia sẻ giá trị, không dùng sao chép read/write mặc định |
| `readOnly="false"` | `readWrite = true` | Dùng chính sách sao chép read/write mặc định |

Đây là một khác biệt tên gọi dễ gây đảo ngược cấu hình. Không đặt `readWrite=false` với suy nghĩ rằng nó sẽ tăng mức bảo vệ đối tượng có thể thay đổi; ở cơ chế chuẩn, nó bỏ lớp sao chép đó.

Nếu namespace dùng `cache-ref` hoặc annotation tham chiếu cache của namespace khác, chính sách sao chép thuộc cache thực sự được tham chiếu. Cần xem định nghĩa cache đích thay vì chỉ nhìn file mapper đang thực hiện SELECT.

## 11. Không nhầm với Spring `@Transactional(readOnly=true)`

Hai cấu hình sau không thay thế được nhau:

```xml
<cache readOnly="true"/>
```

```java
@org.springframework.transaction.annotation.Transactional(readOnly = true)
public Product getProduct(long id) {
    return productMapper.findById(id);
}
```

Annotation của Spring mô tả thuộc tính giao dịch và có thể được transaction manager, driver hoặc cơ sở dữ liệu sử dụng theo cách phù hợp. Nó không tạo immutable DTO, không cấm setter trên kết quả và không cấu hình `SerializedCache`.

Ngược lại, `readOnly=true` trên cache không cấm chạy mapper update và không biến connection thành read-only. DML vẫn có quy tắc giao dịch và vô hiệu hóa cache riêng.

Trong ứng dụng Spring, không gọi `commit()` hoặc `close()` trên `SqlSessionTemplate` để điều khiển việc sao chép. Hãy để MyBatis-Spring cùng transaction manager quản lý vòng đời session; thiết kế quyền sở hữu đối tượng tại ranh giới service/API.

## 12. Chi phí của sao chép và cách đánh giá

Serialization không miễn phí. Một kết quả cache lớn có thể cần:

- CPU để chuyển object graph thành dữ liệu nhị phân.
- Bộ nhớ cho biểu diễn đã tuần tự hóa.
- CPU và cấp phát đối tượng khi giải tuần tự hóa.
- Garbage collection cho các bản sao ngắn hạn được tạo khi đọc nhiều.

Chi phí thường tăng theo kích thước và độ phức tạp của graph. Không nên mặc định rằng “cache hit” luôn rẻ hơn một truy vấn rất nhỏ với mọi kiểu kết quả.

Mặt khác, bỏ sao chép để đổi sang `readOnly=true` có thể làm phát sinh lỗi chia sẻ trạng thái khó tái hiện. Chỉ đổi cấu hình sau khi xác định được dữ liệu bất biến hoặc có ranh giới sao chép do ứng dụng kiểm soát.

Những cách cải thiện thường dễ kiểm soát:

1. Cache DTO gọn, chỉ chứa dữ liệu mà ca sử dụng cần.
2. Tránh graph quá sâu và collection không giới hạn.
3. Chọn những truy vấn thực sự có khả năng tái sử dụng cao.
4. Đo thời gian cache hit, serialization và lượng cấp phát với dữ liệu gần thực tế.
5. Xem xét dữ liệu bất biến trước khi chọn chia sẻ tham chiếu.

Số mục cache không đồng nghĩa trực tiếp với số đối tượng hoặc dung lượng cố định. Một mục có thể là một danh sách gồm nhiều bản ghi và nhiều đối tượng liên quan.

## 13. Các lựa chọn thiết kế điển hình

| Trường hợp | Lựa chọn cần xem xét |
|---|---|
| Danh mục nhỏ, kết quả bất biến sâu, đọc rất nhiều | `readOnly=true` có thể phù hợp sau khi kiểm tra toàn bộ đường sử dụng |
| DTO có setter, các bên đọc thường tạo biến thể để hiển thị | Giữ `readOnly=false`, đồng thời tạo bản sao trước khi sửa kết quả mới đọc |
| Kết quả có proxy hoặc trường không tuần tự hóa được | Thiết kế DTO độc lập hoặc không cache cấp hai cho truy vấn này |
| Graph lớn, chi phí sao chép cao | Thu gọn kết quả, đo tải thực tế, đánh giá lại phạm vi cache |
| Dữ liệu thay đổi liên tục hoặc có nhiều đường ghi ngoài MyBatis | Đánh giá tính nhất quán và chính sách invalidation trước khi bật cache |
| Cache tùy chỉnh hoặc cache phân tán | Kiểm tra cơ chế serialization, sao chép và chia sẻ đối tượng của triển khai thực tế |

Không phải mọi truy vấn đều cần cache cấp hai. Khi chi phí quản lý tính nhất quán và sao chép lớn hơn lợi ích, giữ truy vấn không tham gia cache cấp hai có thể là lựa chọn hợp lý.

## 14. Kiểm thử sự cô lập đối tượng bằng nhiều session

Muốn kiểm tra `readOnly`, phải phân biệt hit cache cấp hai với hit local cache. Một cấu trúc test có ý nghĩa gồm:

1. Chuẩn bị bản ghi có tên xác định trong cơ sở dữ liệu.
2. Xóa hoặc cô lập cache đang kiểm tra.
3. Session A đọc và commit rõ ràng để làm nóng cache cấp hai.
4. Đóng A, mở session B và xác nhận truy vấn đọc từ cache cấp hai.
5. B sửa thuộc tính đối tượng nhưng không gọi mapper DML.
6. Mở session C để đọc lại.
7. Truy vấn trực tiếp cơ sở dữ liệu hoặc dùng đường bỏ cache để đối chiếu.

Kỳ vọng cần phân biệt:

| Chế độ | Kết quả có thể quan sát khi B sửa đối tượng đã lấy từ cache |
|---|---|
| `readOnly=true` với đối tượng có thể thay đổi | C có thể thấy thay đổi trong bộ nhớ dùng chung, trong khi DB vẫn giữ giá trị gốc |
| `readOnly=false` với graph tuần tự hóa đúng | C nhận dữ liệu từ bản lưu trong cache, không tự thấy setter trên bản sao của B |

Cần thêm một test riêng cho trường hợp **cache miss rồi sửa trước commit**. Trường hợp đó giúp xác nhận rằng read/write cache không thay thế việc kiểm soát quyền sở hữu kết quả ngay từ khi mapper trả về.

Các test khác hữu ích:

- DTO chứa đối tượng con không `Serializable` để phát hiện lỗi graph.
- Trường `transient` có ý nghĩa nghiệp vụ, để kiểm tra dữ liệu sau khi đọc từ cache.
- Hai lời gọi trong cùng session để phân biệt local cache.
- Collection chứa phần tử có thể thay đổi, để kiểm tra tính bất biến sâu.

Không chỉ dùng `equals()` để kiểm tra việc sao chép: hai bản sao đúng có thể bằng nhau về dữ liệu. Nên quan sát tác động của một thay đổi có kiểm soát, đồng thời xác minh cache hit và trạng thái cơ sở dữ liệu.

Nếu test chạy trong giao dịch Spring tự rollback, cache có thể chưa được công bố ở thời điểm mong đợi. Hãy chủ động tạo ranh giới giao dịch rõ ràng hoặc kiểm tra qua các lời gọi service đã hoàn tất.

## 15. Các nguyên tắc áp dụng

Chọn `readOnly` dựa trên quyền thay đổi object graph, không chỉ dựa trên tên gọi hoặc mong muốn giảm độ trễ. Với cache chuẩn, `readOnly=false` cho cơ chế sao chép qua serialization và đòi hỏi graph tuần tự hóa được; `readOnly=true` giảm sao chép bằng cách cho phép chia sẻ giá trị, nên cần dữ liệu được sử dụng như bất biến.

Ở cả hai chế độ, MyBatis không tự lưu setter xuống cơ sở dữ liệu, local cache vẫn có hành vi riêng và kết quả mới đọc có thể được công bố vào cache sau đó. Một thiết kế dễ kiểm soát sẽ giữ dữ liệu mapper trả về ở vai trò dữ liệu đọc, tạo đối tượng riêng khi cần biến đổi, rồi dùng SQL tường minh cho các thay đổi nghiệp vụ.