# Lựa chọn localCacheScope SESSION hoặc STATEMENT

`localCacheScope` xác định khoảng thời gian MyBatis giữ kết quả trong cache cục bộ của một `SqlSession`. Hai giá trị hợp lệ là `SESSION` và `STATEMENT`; giá trị mặc định là `SESSION`.

Quyết định này ảnh hưởng trực tiếp đến số lần thực thi SQL, thời gian giữ đối tượng trong bộ nhớ và khả năng đọc lại một kết quả đã nhận trước đó. Trong một ứng dụng Java chủ động viết SQL bằng MyBatis, nên chọn phạm vi dựa trên đơn vị công việc thực tế và yêu cầu đọc dữ liệu, thay vì coi một giá trị là tối ưu cho mọi hệ thống.

## 1. Câu hỏi mà cấu hình này trả lời

Xét hai lần gọi cùng một statement với cùng tham số trong cùng phiên:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product first = mapper.findById(7L);
    Product second = mapper.findById(7L);
}
```

Giả sử không bật cache cấp hai, không có interceptor thay đổi hành vi và không có thao tác làm sạch cache xen giữa:

- Với `SESSION`, lần đọc thứ hai có thể lấy lại kết quả từ local cache, nên chỉ có một lần chạy `SELECT`.
- Với `STATEMENT`, cache của lần truy vấn ngoài cùng thứ nhất đã được làm sạch trước khi lời gọi tiếp theo bắt đầu, nên hai lời gọi tạo hai lần chạy `SELECT`.

Đó là khác biệt chính cần cân nhắc. `localCacheScope` không chọn cơ sở dữ liệu, không chỉnh SQL, không đổi mức cô lập giao dịch và không quyết định vòng đời cache cấp hai.

Mapper và câu SQL dùng xuyên suốt ví dụ:

```java
public interface ProductMapper {
    Product findById(@Param("id") long id);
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

Các đoạn mã giả định `Product` là JavaBean có thuộc tính phù hợp, Mapper được đăng ký và `SqlSessionFactory` đã khởi tạo thành công.

## 2. SESSION: giữ kết quả để tái sử dụng trong phiên

Với `SESSION`, kết quả truy vấn có thể tiếp tục được dùng lại trong cùng `SqlSession` sau khi phương thức Mapper đã trả về.

```text
SqlSession S
    |
    +-- findById(7) --> chạy SQL --> lưu kết quả A
    |
    +-- xử lý nghiệp vụ trong Java
    |
    +-- findById(7) --> có thể trả lại A
    |
    +-- làm sạch cache hoặc đóng phiên --> bỏ entry đang giữ
```

Một cache hit đòi hỏi khóa truy vấn tương đương. Khóa được tạo từ các thông tin như mapped statement, SQL thực tế, các giá trị tham số và `RowBounds`. Cùng bản ghi nhưng dùng hai statement khác nhau không có nghĩa là dùng chung entry.

`SESSION` không có nghĩa là kết quả sống bất biến đến khi đóng phiên. Các thao tác ghi qua phiên, commit, rollback, `clearCache()` hoặc yêu cầu flush thích hợp vẫn làm sạch local cache. Sau một lần làm sạch, các lần đọc tiếp theo có thể nạp lại cache.

### 2.1. Lợi ích khi một giao dịch đọc lặp có chủ ý

Ví dụ một luồng tạo báo giá gọi các thành phần nghiệp vụ khác nhau. Cả hai đều cần đọc cùng thông tin sản phẩm:

```java
Product productForPricing = mapper.findById(productId);
PriceQuote quote = calculateQuote(productForPricing, quantity);

Product productForDisplay = mapper.findById(productId);
QuoteView view = buildView(productForDisplay, quote);
```

Nếu các lần đọc nằm trong cùng phiên, cùng khóa và dữ liệu chưa bị làm sạch khỏi cache, `SESSION` có thể giảm một lần đi đến cơ sở dữ liệu.

Lợi ích này phụ thuộc cách tổ chức mã. Nếu hai lần gọi dùng hai phiên khác nhau, local cache không giúp chia sẻ kết quả. Nếu hai thành phần dùng hai statement khác nhau, cũng không nên kỳ vọng cache hit chỉ vì cùng `productId`.

### 2.2. Chi phí giữ kết quả

Một phiên xử lý nhiều khóa khác nhau có thể giữ nhiều kết quả trong local cache. Ví dụ một vòng lặp đọc hàng chục nghìn ID trong cùng phiên có thể giữ các đối tượng đó cho đến mốc làm sạch tiếp theo.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    for (long id : manyProductIds) {
        Product product = mapper.findById(id);
        process(product);
    }
}
```

Nếu các ID không lặp lại, lợi ích tái sử dụng thấp nhưng lượng dữ liệu bị giữ có thể tăng. Cần xem lại kích thước đơn vị công việc, cách đọc theo trang hoặc luồng xử lý, thay vì kéo dài một phiên chỉ để có cache.

## 3. STATEMENT: làm sạch sau truy vấn ngoài cùng

Với `STATEMENT`, local cache vẫn tồn tại để phục vụ xử lý nội bộ của MyBatis, nhưng được làm sạch khi một truy vấn ngoài cùng hoàn tất.

```text
SqlSession S
    |
    +-- findById(7) --> chạy SQL --> hoàn tất truy vấn --> xóa local cache
    |
    +-- xử lý nghiệp vụ trong Java
    |
    +-- findById(7) --> chạy SQL lần nữa --> hoàn tất --> xóa local cache
```

Hệ quả hữu ích là một lời gọi Mapper tiếp theo không dùng lại entry cấp một của lời gọi trước chỉ vì chúng đang ở cùng phiên. Đổi lại, các lần đọc lặp có thể tạo nhiều truy vấn hơn.

### 3.1. “Statement” không phải từng dòng SQL độc lập trong mọi ngữ cảnh

Một truy vấn ngoài cùng có thể kéo theo nhiều nested select trong lúc xây dựng đồ thị đối tượng. MyBatis vẫn cần local cache trong quá trình đó để hỗ trợ tái sử dụng kết quả và xử lý các quan hệ được tải theo truy vấn lồng nhau.

Ví dụ đọc một danh sách đơn hàng, mỗi đơn hàng ánh xạ khách hàng bằng nested select:

```xml
<resultMap id="orderMap" type="example.Order">
    <id property="id" column="id"/>
    <association property="customer"
                 column="customer_id"
                 javaType="example.Customer"
                 select="example.CustomerMapper.findById"
                 fetchType="eager"/>
</resultMap>
```

Trong một lần truy vấn danh sách, nhiều đơn hàng có thể trỏ đến cùng khách hàng. Cache cục bộ vẫn có thể hỗ trợ việc xử lý này ngay cả khi cấu hình là `STATEMENT`. Nó không bị xóa vô điều kiện ngay sau từng nested select như thể mỗi truy vấn con là một đơn vị độc lập hoàn toàn.

Khi chuỗi xử lý ngoài cùng hoàn tất, `STATEMENT` làm sạch cache trước các lời gọi ngoài cùng tiếp theo. Nếu có lazy loading, thời điểm phát sinh truy vấn còn phụ thuộc thời điểm thuộc tính được truy cập; đừng suy luận số SQL chỉ từ số thuộc tính trong `resultMap`.

### 3.2. `STATEMENT` vẫn có thể tốn bộ nhớ cho một truy vấn lớn

Phạm vi ngắn hơn giúp hạn chế giữ entry qua nhiều truy vấn, nhưng không làm một kết quả gồm một triệu hàng trở nên nhỏ. Nếu ứng dụng nhận và giữ một danh sách lớn, danh sách đó vẫn chiếm bộ nhớ sau khi local cache đã được làm sạch.

Tương tự, nếu mã ứng dụng lưu kết quả vào một collection dùng lâu dài, đổi `localCacheScope` không giải phóng collection đó. Cần phân biệt tham chiếu do MyBatis giữ với tham chiếu do ứng dụng giữ.

## 4. So sánh theo những điều thực sự thay đổi

| Tiêu chí | `SESSION` | `STATEMENT` |
|---|---|---|
| Giá trị mặc định | Có | Không |
| Dùng lại kết quả giữa hai truy vấn ngoài cùng cùng khóa trong một phiên | Có thể có | Không qua cache cấp một |
| Thời gian giữ entry sau khi một truy vấn ngoài cùng kết thúc | Có thể giữ đến mốc làm sạch của phiên | Làm sạch khi chuỗi xử lý truy vấn hoàn tất |
| Tác động lên số lần đọc lặp | Có thể giảm SQL | Có thể tăng SQL |
| Vai trò local cache trong nested select | Vẫn tồn tại | Vẫn tồn tại |
| Tự làm cho giao dịch thấy commit mới của phiên khác | Không | Không |
| Tắt cache cấp hai hoặc cache ngoài MyBatis | Không | Không |
| Làm kết quả trả về tự trở thành bất biến | Không | Không |
| Thay thế việc đóng `SqlSession` | Không | Không |

Không nên đánh giá hai giá trị chỉ bằng một tiêu chí “mới hơn” hoặc “nhanh hơn”. Một cấu hình có thể giảm round trip nhưng giữ nhiều đối tượng; cấu hình kia có thể giảm việc tái sử dụng ngoài ý muốn nhưng làm tăng tải truy vấn.

## 5. Chọn theo kịch bản nghiệp vụ

### 5.1. Giao dịch ngắn, đọc lại cùng dữ liệu nhiều lần

Một service hoàn tất trong thời gian ngắn, có nhiều bước đọc cùng statement với cùng tham số và chấp nhận dùng lại đối tượng đã nhận là ứng viên phù hợp cho `SESSION`.

Trước khi dựa vào cache, hãy xác định xem có lệnh ghi xen giữa không. Một thao tác `insert`, `update` hoặc `delete` qua phiên có thể làm sạch local cache, nên luồng “đọc, ghi, đọc” không có cùng đặc tính với luồng chỉ đọc lặp.

### 5.2. Muốn mỗi lần gọi ngoài cùng được đánh giá lại qua tầng truy cập dữ liệu

Một quy trình có phiên dài hơn và cần tránh việc lần gọi sau nhận lại đối tượng cấp một đã được tạo từ lần gọi trước có thể cân nhắc `STATEMENT`.

Điều kiện này chưa đủ để hứa rằng SQL luôn đến cơ sở dữ liệu hoặc luôn thấy giá trị mới nhất. Nếu cache cấp hai đang tham gia, kết quả vẫn có thể đến từ cache đó. Nếu cơ sở dữ liệu duy trì snapshot cho giao dịch, câu SQL mới vẫn có thể trả dữ liệu cũ theo snapshot.

### 5.3. Xử lý nhiều khóa khác nhau, ít tái sử dụng

Khi một tác vụ đọc nhiều ID khác nhau và hiếm khi đọc lại cùng khóa, `SESSION` có thể giữ nhiều entry nhưng đem lại ít cache hit. `STATEMENT` là một lựa chọn cần đo đạc, cùng với chia nhỏ phiên và tối ưu cách truy vấn.

Nếu mã đang tạo vấn đề N+1, hãy xem khả năng đọc bằng `JOIN`, truy vấn tập ID hoặc thiết kế lại `resultMap`. Local cache không thay thế thiết kế SQL phù hợp: với mỗi khóa đều khác nhau, cả hai phạm vi vẫn có thể phát sinh nhiều truy vấn.

### 5.4. Mã thường sửa trực tiếp đối tượng được Mapper trả về

Với `SESSION`, lần đọc lại cùng khóa có thể trả đúng đối tượng đã bị sửa trong Java. Ví dụ:

```java
Product first = mapper.findById(7L);
first.setName("Tên hiển thị tạm");
Product second = mapper.findById(7L);
```

Nếu cache hit, `second` có thể chứa tên tạm dù chưa có `UPDATE`. `STATEMENT` loại bỏ việc tái sử dụng entry cấp một giữa hai lời gọi này, nhưng không phải cơ chế bảo vệ đối tượng nói chung.

Thiết kế tốt hơn thường là tách dữ liệu đọc khỏi DTO bị biến đổi để trình bày hoặc tính toán. Dù chọn phạm vi nào, MyBatis không tự theo dõi mọi thay đổi trên JavaBean rồi tự ghi chúng xuống cơ sở dữ liệu.

### 5.5. Cần sửa một điểm đọc, chưa cần đổi toàn ứng dụng

Nếu chỉ một luồng cụ thể cần bỏ entry cục bộ trước khi đọc lại, có thể xem xét `session.clearCache()` ở điểm điều phối phù hợp khi dùng MyBatis trực tiếp. Nếu một statement có yêu cầu làm sạch rõ ràng, `flushCache="true"` cũng là công cụ cần hiểu riêng.

Đổi `localCacheScope` là thay đổi chính sách của cấu hình MyBatis, có thể tác động đến nhiều Mapper. Không nên dùng một thay đổi toàn cục để giải quyết một hiện tượng chưa biết rõ nguyên nhân.

## 6. Cách cấu hình

### 6.1. MyBatis XML

```xml
<configuration>
    <settings>
        <setting name="localCacheScope" value="STATEMENT"/>
    </settings>

    <!-- Các phần môi trường và đăng ký mapper của ứng dụng đặt tại đây. -->
</configuration>
```

Muốn giữ chính sách mặc định, đặt `value="SESSION"` hoặc không khai báo setting này.

### 6.2. Java configuration

Nếu ứng dụng tạo cấu hình bằng Java, có thể đặt trực tiếp:

```java
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.LocalCacheScope;

Configuration configuration = new Configuration();
configuration.setLocalCacheScope(LocalCacheScope.STATEMENT);
```

Đối tượng `Configuration` này cần là đối tượng thực sự được dùng để xây dựng `SqlSessionFactory`. Đoạn mã chỉ minh họa setting; cấu hình đầy đủ còn cần môi trường, Mapper và các thành phần của ứng dụng.

Không sửa qua lại setting của một factory đang phục vụ nhiều yêu cầu để mô phỏng lựa chọn theo từng request. Hãy xem đây là cấu hình hạ tầng ổn định được xác định khi khởi tạo.

### 6.3. Spring Boot với MyBatis starter

Khi dùng cơ chế cấu hình tương ứng của MyBatis Spring Boot starter:

```yaml
mybatis:
  configuration:
    local-cache-scope: STATEMENT
```

Nếu ứng dụng dùng XML qua `config-location`, factory tự tạo hoặc nhiều `SqlSessionFactory`, cần xác định đúng nguồn cấu hình được áp dụng. Không nên đồng thời khai báo những nguồn cấu hình xung đột rồi suy luận rằng giá trị YAML luôn có hiệu lực.

Có thể kiểm tra giá trị ở factory mà Mapper thực sự sử dụng:

```java
LocalCacheScope actualScope = sqlSessionFactory
        .getConfiguration()
        .getLocalCacheScope();

System.out.println(actualScope);
```

Trong dự án có nhiều nguồn dữ liệu, mỗi factory có cấu hình riêng. Một giá trị được kiểm tra ở factory A không chứng minh factory B cũng dùng cùng phạm vi.

## 7. Spring làm thay đổi cách hiểu “cùng phiên” như thế nào?

Trong tích hợp MyBatis-Spring, Mapper thường đi qua `SqlSessionTemplate`. Một giao dịch Spring được cấu hình đúng có thể gắn các lời gọi với cùng phiên của tài nguyên tương ứng.

```java
@Service
public class ProductService {
    private final ProductMapper mapper;

    public ProductService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public void compareReads(long id) {
        Product first = mapper.findById(id);
        Product second = mapper.findById(id);
    }
}
```

Nếu phương thức được gọi qua proxy Spring và hai lần đọc tham gia cùng giao dịch với cùng factory, `SESSION` có thể tái sử dụng kết quả cấp một; `STATEMENT` không giữ entry cấp một qua hai truy vấn ngoài cùng đó.

Nếu không có giao dịch bao ngoài, hai lời gọi Mapper độc lập thường không có một phiên tồn tại xuyên suốt để chia sẻ local cache. Khi đó, chỉ đổi `SESSION` sang `STATEMENT` có thể không tạo khác biệt về số SQL như người viết dự đoán.

Vì vậy, trước khi chỉnh setting, hãy trả lời ba câu hỏi: giao dịch bắt đầu và kết thúc ở đâu, các lời gọi có dùng cùng `SqlSessionFactory` không, và chúng có thực sự nằm trên cùng đường thực thi được Spring quản lý không.

Không lưu một `SqlSession` trực tiếp vào singleton hoặc chia sẻ phiên giữa các luồng để tăng tỷ lệ cache hit. Chọn phạm vi cache không thay đổi yêu cầu quản lý tài nguyên và an toàn luồng của phiên.

## 8. STATEMENT không bảo đảm “đọc mới nhất”

Xét một dòng sản phẩm có giá ban đầu là 100:

```text
Giao dịch A: đọc giá 100
Giao dịch B: cập nhật giá thành 120 và commit
Giao dịch A: đọc lại giá
```

Với `SESSION`, A có thể nhận 100 vì entry cấp một còn tồn tại. Với `STATEMENT`, A không dùng lại entry cấp một từ lần đọc ngoài cùng trước, nhưng vẫn có thể nhận 100 nếu cơ sở dữ liệu cung cấp một snapshot ổn định cho giao dịch A.

Ngay cả khi không có vấn đề snapshot, cache cấp hai hoặc một cache ở tầng service cũng có thể tham gia. Phạm vi local cache không điều khiển các tầng đó.

Nếu yêu cầu nghiệp vụ là kiểm tra điều kiện trước khi cập nhật, không nên chỉ đổi `localCacheScope` rồi coi vấn đề đồng thời đã được giải quyết. Tính đúng đắn còn phụ thuộc SQL cập nhật có điều kiện, cơ chế khóa, phiên bản bản ghi và thiết kế giao dịch phù hợp với cơ sở dữ liệu.

## 9. Kiểm chứng lựa chọn bằng các kịch bản nhỏ

Để đánh giá hai phạm vi, cần cô lập yếu tố đang đo:

1. Dùng một bản ghi tồn tại cố định và một mapped statement cố định.
2. Tạm xét một Mapper không bật cache cấp hai; loại trừ cache ngoài MyBatis khỏi phép đo.
3. Mở một phiên mới cho mỗi kịch bản hoặc thiết lập giao dịch Spring tương đương rõ ràng.
4. Quan sát SQL thực thi hoặc đếm lời gọi JDBC, thay vì chỉ đo thời gian chạy.
5. Kiểm tra giá trị `getLocalCacheScope()` tại factory thực tế.

Bảng dự kiến trong điều kiện không có cache tầng khác:

| Kịch bản | `SESSION` | `STATEMENT` |
|---|---:|---:|
| Hai lời gọi ngoài cùng cùng khóa trong cùng phiên | 1 SELECT | 2 SELECT |
| Hai lời gọi ngoài cùng với hai ID khác nhau | 2 SELECT | 2 SELECT |
| Hai lời gọi cùng khóa nhưng có `clearCache()` ở giữa | 2 SELECT | 2 SELECT |
| Hai lời gọi cùng khóa nhưng mỗi lần mở một phiên | 2 SELECT | 2 SELECT |
| Hai lời gọi cùng khóa, có lệnh ghi làm sạch cache ở giữa | 2 SELECT | 2 SELECT |

Các con số là dự kiến cho truy vấn đọc thông thường trong kịch bản mô tả; không phải quy tắc đếm tổng SQL cho mọi `resultMap` có nested select hay lazy loading.

### 9.1. Đo cả luồng thực tế

Một phép thử gọi cùng ID hai lần chỉ chứng minh cơ chế hoạt động, chưa chứng minh cấu hình tốt hơn cho ứng dụng. Khi đánh giá một luồng thật, nên ghi nhận:

- Số lần thực thi SQL và số khóa truy vấn khác nhau trong một giao dịch.
- Thời gian thực thi tổng thể và thời gian chờ cơ sở dữ liệu.
- Dung lượng bộ nhớ và thời gian giữ đối tượng trong các phiên lớn.
- Các chỗ mã sửa entity hoặc danh sách được trả về rồi tiếp tục đọc trong cùng phiên.
- Những lời gọi lặp xuất phát từ thiết kế Mapper hoặc service có thể đơn giản hóa.

Nếu chuyển sang `STATEMENT` làm số truy vấn tăng mạnh, cần xem số lần đọc lặp có thật sự cần thiết không. Có thể truyền kết quả đã đọc giữa các bước nghiệp vụ hoặc tối ưu SQL, thay vì dùng local cache để che một luồng truy cập khó kiểm soát.

## 10. Các ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| `STATEMENT` tắt toàn bộ cache của MyBatis | Nó giới hạn thời gian giữ local cache; cache cấp hai là cấu hình khác |
| `SESSION` là cache dùng chung cho toàn bộ request của ứng dụng | Nó thuộc một phiên thực tế; ranh giới request không tự xác định ranh giới phiên |
| `useCache="false"` tương đương `STATEMENT` | `useCache` liên quan đến cache cấp hai của statement |
| `cacheEnabled=false` khiến mọi SELECT bỏ qua local cache | Local cache vẫn cần được xét riêng |
| Auto-commit làm `SESSION` trở thành `STATEMENT` | Auto-commit và phạm vi local cache là hai lựa chọn khác nhau |
| `STATEMENT` tự sửa lỗi dữ liệu cũ trong mọi giao dịch | Mức cô lập và các tầng cache khác vẫn có thể giữ kết quả đọc như cũ |
| `SESSION` bảo đảm một entity duy nhất cho mỗi khóa chính | Khóa cache dựa trên ngữ cảnh truy vấn; hai statement khác nhau có thể trả hai đối tượng khác nhau |
| `STATEMENT` cho phép giữ một SqlSession sống mãi | Phiên vẫn phải có vòng đời rõ ràng và được giải phóng đúng cách |

## 11. Một quy trình quyết định thực tế

Bắt đầu bằng việc xác định phiên và giao dịch trong luồng cần tối ưu. Nếu các lời gọi không cùng phiên, đổi phạm vi không tạo ra khả năng dùng chung local cache giữa chúng.

Tiếp theo, đo số lần đọc lặp cùng khóa và mức độ cần tái sử dụng kết quả. Giữ `SESSION` khi lợi ích đó phù hợp với một phiên ngắn, kiểm soát được thay đổi đối tượng và yêu cầu dữ liệu của luồng. Cân nhắc `STATEMENT` khi muốn giới hạn việc giữ kết quả qua các truy vấn ngoài cùng hoặc khi lượng entry tồn tại trong phiên mang lại chi phí lớn hơn lợi ích.

Cuối cùng, kiểm chứng trên cấu hình thực sự được ứng dụng dùng, gồm cả cache cấp hai và ranh giới giao dịch. Lựa chọn tốt là lựa chọn có hành vi đọc đúng với nghiệp vụ và chi phí truy vấn chấp nhận được; tên setting tự nó chưa đủ để đưa ra kết luận.
