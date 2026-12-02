# Vòng đời cache cục bộ trong SqlSession

Cache cục bộ, thường gọi là **cache cấp một** hoặc **local cache**, là bộ nhớ đệm gắn với một `SqlSession` của MyBatis. Nó lưu kết quả truy vấn để những lần đọc tương đương trong cùng phiên có thể dùng lại dữ liệu đã nhận, đồng thời hỗ trợ việc ánh xạ các quan hệ cần truy vấn lồng nhau.

Điểm cần nắm là: **cache này đi theo phiên làm việc, không đi theo một phương thức Mapper và cũng không phải cache dùng chung của ứng dụng**. Muốn dự đoán một câu `SELECT` có thực sự chạy hay không, cần biết phiên nào đang được sử dụng, khóa truy vấn có giống nhau không và cache đã bị xóa ở thời điểm nào.

## 1. SqlSession giữ những gì trong cache?

Một `SqlSession` là điểm vào để chạy các mapped statement, lấy Mapper, quản lý giao dịch khi dùng MyBatis trực tiếp và đóng các tài nguyên liên quan. Executor phía sau phiên duy trì local cache.

Với cấu hình mặc định `localCacheScope=SESSION`, kết quả của một truy vấn đọc thông thường có thể tồn tại trong local cache đến khi có thao tác làm sạch cache hoặc phiên kết thúc.

Ví dụ Mapper:

```java
public interface ProductMapper {
    Product findById(long id);
}
```

```xml
<mapper namespace="example.ProductMapper">
    <select id="findById" resultType="example.Product">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

Giả sử `Product` là JavaBean có các thuộc tính tương ứng, `SqlSessionFactory` đã được khởi tạo và namespace trùng tên đầy đủ của Mapper interface:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(42L);
    Product second = mapper.findById(42L);

    System.out.println(first == second);
}
```

Nếu không có thao tác nào làm sạch cache ở giữa, truy vấn đầu chạy SQL và truy vấn sau có thể dùng lại kết quả trong local cache. Với kết quả đối tượng của truy vấn thông thường, hai biến trên tham chiếu cùng đối tượng đã được cache.

Điều này vẫn đúng khi Mapper XML không khai báo `<cache/>`. Thẻ đó phục vụ cache cấp hai; local cache là một cơ chế riêng.

## 2. Một vòng đời điển hình

Hình dung phiên chứa một vùng nhớ với các cặp khóa truy vấn và kết quả:

```text
Mở SqlSession S1
    |
    +-- findById(42) --> cache chưa có --> chạy SELECT --> lưu kết quả A
    |
    +-- findById(42) --> cache đã có --> trả lại A
    |
    +-- updatePrice(42, ...) --> xóa local cache --> chạy UPDATE
    |
    +-- findById(42) --> cache chưa có --> chạy SELECT --> lưu kết quả B
    |
    +-- commit / rollback / clearCache --> xóa local cache
    |
Đóng SqlSession S1 --> kết thúc vòng đời cache của S1
```

Cache không chỉ giữ kết quả của một Mapper. Trong cùng một phiên, các Mapper cùng dùng Executor của phiên đó. Một lệnh cập nhật qua Mapper này có thể làm mất kết quả đọc đã cache qua Mapper khác.

Hai phiên được mở từ cùng `SqlSessionFactory` vẫn có local cache độc lập:

```text
SqlSessionFactory
    +-- SqlSession S1 --> local cache của S1
    +-- SqlSession S2 --> local cache của S2
```

S2 không đọc local cache của S1. Nếu có cache cấp hai được cấu hình, đó là một tầng khác với quy tắc chia sẻ và vô hiệu hóa khác.

## 3. Khi nào hai lần gọi được xem là cùng truy vấn?

Không nên hiểu local cache là bản đồ đơn giản từ `id` bản ghi đến entity. MyBatis xây dựng khóa dựa trên ngữ cảnh thực thi statement.

Các thành phần quan trọng gồm:

| Thành phần | Hệ quả đối với cache |
|---|---|
| ID đầy đủ của mapped statement, gồm namespace | Hai statement khác nhau không dùng chung một entry chỉ vì chúng có SQL giống nhau |
| SQL thực tế sau khi xử lý SQL động | Nhánh `<if>`, `<choose>` hoặc `<foreach>` khác nhau có thể tạo khóa khác nhau |
| Giá trị tham số được dùng trong SQL | Cùng statement nhưng `id=42` và `id=43` là hai khóa khác nhau |
| `RowBounds` gồm offset và limit | Các yêu cầu phân trang khác nhau không dùng chung một khóa |
| ID môi trường nếu cấu hình có environment | Ngữ cảnh môi trường là một phần của khóa do Executor chuẩn tạo |

Ví dụ:

```java
mapper.findById(42L); // Khóa A: chưa có, chạy SQL.
mapper.findById(42L); // Khóa A: có thể dùng lại.
mapper.findById(43L); // Khóa B: chạy SQL.
```

Với tham số là một JavaBean hoặc `Map`, việc truyền cùng đối tượng Java không bảo đảm cache hit: nếu những giá trị được SQL sử dụng đã đổi, khóa cũng đổi. Ngược lại, hai đối tượng tham số khác nhau có các giá trị được ánh xạ giống nhau có thể tạo cùng khóa.

Đừng dựa vào local cache để hợp nhất hai phương thức Mapper cùng đọc một bản ghi. `findById` và `findSummaryById` có thể trả về hai đối tượng khác nhau dù cùng truy vấn một hàng.

## 4. Những thao tác làm sạch local cache

Trong cách dùng thông thường với Executor chuẩn, cần nhớ các mốc sau:

| Thao tác | Ảnh hưởng đến local cache |
|---|---|
| Mở một `SqlSession` mới | Bắt đầu với cache riêng chưa có kết quả truy vấn |
| Chạy lại truy vấn cùng khóa | Có thể lấy lại kết quả đã cache nếu chưa bị xóa |
| `insert`, `update`, `delete` | Xóa local cache của phiên trước khi thực thi thao tác ghi |
| `session.clearCache()` | Xóa local cache; phiên vẫn tiếp tục sử dụng được |
| `session.commit()` | Xóa local cache; phiên trực tiếp vẫn có thể dùng tiếp nếu chưa đóng |
| `session.rollback()` | Xóa local cache; phiên trực tiếp vẫn có thể dùng tiếp nếu chưa đóng |
| `session.close()` | Kết thúc phiên và giải phóng cache cùng tài nguyên liên quan |
| Một `SELECT` có `flushCache="true"` | Yêu cầu làm sạch cache trước khi truy vấn đó được thực thi ở mức ngoài cùng |
| Kết thúc một truy vấn ngoài cùng khi dùng `localCacheScope=STATEMENT` | Xóa local cache để truy vấn ngoài cùng tiếp theo không dùng lại kết quả cấp một |

### 4.1. Ghi dữ liệu làm sạch toàn bộ local cache của phiên

Giả sử đã thêm statement cập nhật:

```xml
<update id="updatePrice">
    UPDATE product
    SET price = #{price}
    WHERE id = #{id}
</update>
```

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product before = mapper.findById(42L);
    mapper.updatePrice(42L, new BigDecimal("125000"));
    Product after = mapper.findById(42L);

    session.commit();
}
```

Phương thức Java cho ví dụ cập nhật có thể khai báo như sau:

```java
int updatePrice(@Param("id") long id,
                @Param("price") BigDecimal price);
```

Lần đọc sau `updatePrice` không dùng lại entry cấp một từ lần đọc trước. Với Executor thông thường không chạy batch, nó thực hiện truy vấn lại trong giao dịch đang mở và có thể thấy thay đổi mà chính giao dịch vừa thực hiện.

Việc xóa cache không phân tích bảng nào bị tác động. Ngay cả khi lệnh ghi nhắm vào bảng khác hoặc không cập nhật được hàng nào, cũng không nên kỳ vọng cache cục bộ của phiên còn nguyên.

### 4.2. `clearCache()` không phải commit

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(42L);
    session.clearCache();
    Product second = mapper.findById(42L);
}
```

Lệnh `clearCache()` loại bỏ kết quả khỏi local cache. Nó không xác nhận giao dịch, không rollback và không làm mất các đối tượng Java mà mã ứng dụng còn giữ tham chiếu.

Nếu bật cache cấp hai, một lần đọc sau `clearCache()` vẫn có thể được phục vụ từ tầng cache đó. Vì vậy, phát biểu chính xác là “không dùng lại entry cấp một cũ”, không phải luôn luôn “chắc chắn gửi SQL đến cơ sở dữ liệu”.

### 4.3. Commit không đồng nghĩa đóng phiên

Với MyBatis dùng trực tiếp, mã sau vẫn nằm trong cùng `SqlSession`:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.findById(42L);
    session.commit();
    mapper.findById(42L);
}
```

Commit làm sạch local cache; lần đọc tiếp theo không dùng lại entry cấp một trước commit. Việc có gọi commit vật lý trên JDBC hay không còn phụ thuộc trạng thái giao dịch và tham số ép commit, nhưng không nên dùng điều đó để giả định entry local cache sẽ được giữ lại.

Tương tự, rollback làm sạch local cache. Các biến Java đã lấy trước rollback vẫn tồn tại trong mã gọi; chúng không tự được khôi phục thành nội dung của cơ sở dữ liệu.

### 4.4. Chế độ auto-commit không tắt local cache

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.findById(42L);
    mapper.findById(42L);
}
```

`openSession(true)` chọn chế độ auto-commit cho kết nối, không chọn phạm vi cache. Với `localCacheScope=SESSION`, lần đọc thứ hai vẫn có thể dùng kết quả cục bộ của lần đọc thứ nhất.

## 5. Hai phạm vi SESSION và STATEMENT

Thiết lập phạm vi trong cấu hình MyBatis:

```xml
<settings>
    <setting name="localCacheScope" value="SESSION"/>
</settings>
```

Hoặc:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

| Đặc điểm | `SESSION` | `STATEMENT` |
|---|---|---|
| Mặc định | Có | Không |
| Tái sử dụng giữa hai truy vấn ngoài cùng trong một phiên | Có thể có | Không qua local cache |
| Giữ kết quả trong phần còn lại của phiên | Có, đến khi bị xóa | Không sau khi truy vấn ngoài cùng hoàn tất |
| Hỗ trợ xử lý truy vấn lồng nhau trong một lần ánh xạ | Có | Vẫn có |
| Tự tắt cache cấp hai | Không | Không |

### 5.1. Hiểu đúng “một statement”

`STATEMENT` không có nghĩa là MyBatis hoàn toàn không tạo local cache. Trong khi xử lý một truy vấn ngoài cùng, MyBatis còn có thể phải chạy nested select, xử lý tải trì hoãn nội bộ và giải quyết tham chiếu giữa các kết quả.

Local cache có vai trò trong quá trình đó. Với `STATEMENT`, nó được làm sạch khi chuỗi xử lý truy vấn ngoài cùng hoàn tất, sau các bước xử lý liên quan. Vì vậy, không nên mô tả cấu hình này là “tắt mọi hành vi cache trong mọi lời gọi SQL”.

Ví dụ một `Order` dùng nested select để tải `Customer`: nhiều hàng đơn hàng trong cùng một lần đọc có thể tham chiếu cùng khách hàng. Cache cục bộ giúp tránh một số lần đọc lặp trong quá trình ánh xạ. Sau khi lần đọc ngoài cùng kết thúc, `STATEMENT` không giữ kết quả đó để phục vụ lời gọi Mapper ngoài cùng tiếp theo.

### 5.2. Chọn phạm vi theo nhu cầu truy cập

`SESSION` phù hợp khi phiên có vòng đời ngắn, các lần đọc lặp là chủ ý và mã ứng dụng kiểm soát việc sửa đối tượng kết quả.

`STATEMENT` có thể phù hợp khi cần hạn chế việc giữ lại các kết quả đọc giữa những lời gọi liên tiếp trong cùng phiên. Đổi lại, các lần đọc lặp có thể tạo thêm truy vấn. Cấu hình này cũng không thay đổi mức cô lập giao dịch của cơ sở dữ liệu.

Giải pháp đầu tiên cho một phiên giữ quá nhiều dữ liệu thường là thiết kế lại vòng đời phiên hoặc cách đọc theo lô. Không nên mặc định dùng một phiên kéo dài toàn bộ tuổi thọ ứng dụng rồi coi `STATEMENT` là cách sửa mọi vấn đề.

## 6. Kết quả được giữ bằng tham chiếu: sửa đối tượng có thể làm đổi lần đọc sau

MyBatis không tự tạo một bản sao độc lập mỗi khi trả kết quả từ local cache.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(42L);
    first.setName("Tên tạm để hiển thị");

    Product second = mapper.findById(42L);
    System.out.println(second.getName());
}
```

Với cùng khóa và cache chưa bị xóa, lần đọc sau có thể in ra `Tên tạm để hiển thị` dù không có câu `UPDATE` nào. Đây là thay đổi trên đối tượng Java trong bộ nhớ, không phải bằng chứng dữ liệu trong cơ sở dữ liệu đã đổi.

Với truy vấn trả danh sách, việc thêm hoặc xóa phần tử trên danh sách đã nhận cũng có thể ảnh hưởng đến kết quả lấy lại từ cache. Khi thiết kế luồng xử lý, nên:

- Xem kết quả đọc từ Mapper là dữ liệu không sửa tùy tiện nếu còn tiếp tục đọc trong cùng phiên.
- Tạo DTO phục vụ hiển thị hoặc tính toán nếu cần biến đổi dữ liệu.
- Nhớ rằng `new ArrayList<>(results)` chỉ sao chép vỏ danh sách; các phần tử bên trong vẫn có thể là cùng các đối tượng cũ.
- Thực hiện lệnh cập nhật rõ ràng khi cần lưu thay đổi. MyBatis không tự phát hiện mọi setter để sinh SQL như cơ chế dirty checking của một số ORM.

`clearCache()` cũng không biến `first` thành bản sao hay xóa nội dung đối tượng đó. Nó chỉ làm phiên thôi giữ entry trong local cache.

## 7. Vì sao đọc lại vẫn thấy dữ liệu cũ?

Cần tách ba nguồn có thể làm kết quả giữ nguyên:

1. **Local cache:** phiên đang trả lại kết quả của cùng khóa đã đọc trước đó.
2. **Cache cấp hai hoặc tầng cache ứng dụng:** kết quả có thể được phục vụ từ một tầng khác.
3. **Cơ sở dữ liệu và giao dịch:** SQL đã chạy nhưng vẫn đọc cùng snapshot hoặc cùng trạng thái theo mức cô lập hiện tại.

Ví dụ hai phiên độc lập, chỉ xét cache cấp một:

```text
Phiên A: SELECT product 42 --> nhận giá 100 --> lưu trong local cache A
Phiên B: UPDATE product 42 thành 120 --> COMMIT
Phiên A: SELECT product 42 --> có thể nhận lại giá 100 từ local cache A
```

Commit của B không tự gửi thông báo làm sạch local cache của A. Điều này cũng áp dụng khi một tiến trình khác, một ứng dụng khác hoặc một tác vụ JDBC ngoài MyBatis sửa dữ liệu.

Nếu A gọi `clearCache()` rồi đọc lại, entry cấp một đã bị xóa. Tuy nhiên, với một giao dịch đang dùng snapshot ổn định, cơ sở dữ liệu có thể vẫn trả giá 100 dù câu SQL thực sự đã chạy. Muốn giải thích kết quả, cần đồng thời xem vòng đời phiên, cấu hình cache, mức cô lập và ranh giới giao dịch.

Không nên biến `clearCache()` thành lời hứa “đọc được giá trị mới nhất trên toàn hệ thống”. Nó chỉ giải quyết việc tái sử dụng kết quả trong một phiên.

## 8. Phân biệt các tùy chọn dễ nhầm

### 8.1. `useCache="false"` không tắt local cache

```xml
<select id="findById"
        resultType="example.Product"
        useCache="false">
    SELECT id, name, price
    FROM product
    WHERE id = #{id}
</select>
```

`useCache` điều khiển việc dùng cache cấp hai cho statement. Nó không có nghĩa là mỗi lần gọi `findById` trong cùng phiên đều bỏ qua local cache.

Tương tự, thiết lập `cacheEnabled=false` không phải công tắc tắt cache cấp một. Muốn thay đổi phạm vi local cache, xem `localCacheScope`; muốn làm sạch cục bộ tại một điểm rõ ràng, dùng `SqlSession.clearCache()`.

### 8.2. `flushCache="true"` trên SELECT là yêu cầu làm sạch

```xml
<select id="findCurrentPrice"
        resultType="java.math.BigDecimal"
        flushCache="true"
        useCache="false">
    SELECT price
    FROM product
    WHERE id = #{id}
</select>
```

Khi được gọi như truy vấn ngoài cùng, statement này yêu cầu làm sạch cache trước khi đọc; `useCache="false"` đồng thời tránh phục vụ statement từ cache cấp hai. Sau khi truy vấn chạy, kết quả vẫn có thể được đặt vào local cache theo quy tắc thực thi thông thường.

Đây là một lựa chọn ở mức statement và có thể làm mất lợi ích cache của các truy vấn khác trong cùng phiên. Không nên gắn nó vào mọi `SELECT` chỉ vì chưa xác định được tầng nào đang trả dữ liệu cũ.

Các truy vấn lồng nhau có ngữ cảnh xử lý riêng; không nên suy luận rằng đặt `flushCache="true"` cho một nested select sẽ tạo cùng ranh giới làm sạch như một lời gọi Mapper ngoài cùng.

## 9. Vòng đời khi tích hợp Spring Boot

Trong ứng dụng Spring dùng MyBatis-Spring, Mapper thường được cung cấp qua proxy và sử dụng `SqlSessionTemplate`. Mã ứng dụng thường không tự mở, commit, rollback hoặc đóng phiên theo từng phương thức DAO.

Khi có một giao dịch Spring đang hoạt động, các lời gọi MyBatis phù hợp với cùng tài nguyên giao dịch thường dùng phiên gắn với giao dịch đó. Vì vậy, nhiều lời gọi cùng statement trong một service có thể chia sẻ local cache:

```java
@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public void inspectProduct(long id) {
        Product first = productMapper.findById(id);
        Product second = productMapper.findById(id);
        // Có thể dùng lại kết quả cấp một trong phiên gắn với giao dịch.
    }
}
```

Ví dụ giả định phương thức được gọi qua Spring proxy, quản lý giao dịch và cấu hình `SqlSessionFactory`/nguồn dữ liệu đã được nối đúng. Nếu không có giao dịch Spring bao ngoài, các lời gọi Mapper độc lập qua `SqlSessionTemplate` thường không cùng giữ một phiên để dùng local cache xuyên qua nhiều lời gọi.

Cấu hình tương ứng khi sử dụng MyBatis Spring Boot starter có thể viết:

```yaml
mybatis:
  configuration:
    local-cache-scope: STATEMENT
```

Nếu dự án quản lý cấu hình MyBatis bằng XML hoặc khởi tạo `SqlSessionFactory` thủ công, cần đặt giá trị ở nguồn cấu hình thực sự được sử dụng. Đừng giả định thêm một thuộc tính vào YAML luôn tác động đến mọi factory trong ứng dụng.

`@Transactional(readOnly = true)` không phải yêu cầu tắt cache hoặc làm mới dữ liệu mỗi lần đọc. Nó cũng không làm các thay đổi trên đối tượng Java tự động được hoàn tác.

`SqlSession` dùng trực tiếp không an toàn để chia sẻ tùy tiện giữa nhiều luồng. Không lưu một phiên vào biến `static` hay singleton để tận dụng local cache. Vòng đời phiên cần bám theo đơn vị công việc; trong tích hợp Spring, để hạ tầng quản lý phiên theo giao dịch.

## 10. Quan sát hành vi bằng một thử nghiệm nhỏ

Để quan sát riêng local cache, dùng một dữ liệu thử cố định và Mapper không cấu hình cache cấp hai. Chạy từng kịch bản với phiên mới, bật log SQL phù hợp hoặc đếm các lần thực thi JDBC nếu cần bằng chứng chính xác.

| Kịch bản với cấu hình `SESSION` | Số SELECT dự kiến nếu chỉ xét local cache và không có interceptor làm đổi hành vi |
|---|---:|
| Cùng phiên, cùng statement, cùng tham số, gọi hai lần | 1 |
| Cùng phiên, đổi `id` giữa hai lần gọi | 2 |
| Cùng phiên, gọi `clearCache()` giữa hai lần đọc cùng khóa | 2 |
| Cùng phiên, chạy một lệnh `UPDATE` giữa hai lần đọc cùng khóa | 2 |
| Hai phiên khác nhau, mỗi phiên đọc một lần | 2 |
| Cùng phiên, commit giữa hai lần đọc cùng khóa | 2 |
| Cùng phiên, đọc cùng khóa hai lần với `STATEMENT` | 2 |

Một đoạn thử đơn giản:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(42L);   // SELECT thứ nhất.
    Product cached = mapper.findById(42L); // Không thêm SELECT trong kịch bản này.

    session.clearCache();

    Product reloaded = mapper.findById(42L); // SELECT thứ hai.
}
```

Không dùng riêng phép so sánh `first == cached` để kết luận số lần truy cập cơ sở dữ liệu trong mọi tình huống. Nó chỉ minh họa việc tái sử dụng đối tượng ở ví dụ đơn giản. Log thực thi, cấu hình thực tế và ranh giới phiên mới giúp xác định chính xác đường đi của truy vấn.

Khi một thử nghiệm không khớp dự kiến, lần lượt kiểm tra: hai lời gọi có thật sự dùng cùng phiên không, mapped statement và tham số có giống nhau không, có lệnh ghi hoặc thao tác làm sạch ở giữa không, và có cache cấp hai hay tầng cache khác tham gia không.

## 11. Các quy tắc cần ghi nhớ khi thiết kế luồng dữ liệu

- Local cache thuộc một `SqlSession`; Mapper không tự có một vùng cache cấp một độc lập.
- Phạm vi mặc định là `SESSION`; cùng khóa có thể dùng lại kết quả đến khi cache bị làm sạch.
- Lệnh ghi qua phiên, commit, rollback, `clearCache()` và đóng phiên là những mốc quan trọng của vòng đời cache.
- `STATEMENT` giới hạn việc giữ kết quả giữa các truy vấn ngoài cùng, nhưng vẫn cho phép cache phục vụ quá trình truy vấn lồng nhau.
- Kết quả cache có thể được trả lại bằng cùng tham chiếu. Sửa entity hoặc danh sách trong bộ nhớ có thể ảnh hưởng lần đọc sau mà không có SQL ghi.
- Làm sạch local cache và đọc dữ liệu mới theo giao dịch là hai vấn đề cần kiểm tra riêng.
- Trong Spring Boot, hãy xác định ranh giới giao dịch và phiên thực tế trước khi kết luận vì sao một lời gọi Mapper có hoặc không chạy SQL.
