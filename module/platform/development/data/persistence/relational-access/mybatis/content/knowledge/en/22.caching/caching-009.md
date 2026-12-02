# Thời điểm cache và giao dịch được phối hợp

Trong MyBatis, chạy xong một câu SQL chưa đồng nghĩa mọi thay đổi của cache đã được công bố cho các phiên khác. Cache cục bộ và cache cấp hai có vòng đời khác nhau; commit ở tầng MyBatis cũng cần được phân biệt với commit vật lý của kết nối cơ sở dữ liệu.

Nắm rõ các thời điểm này giúp giải thích ba hiện tượng thường gặp: đọc lặp không chạy SQL, một phiên khác chưa dùng được kết quả vừa đọc và dữ liệu cache bị làm sạch khi giao dịch ghi hoàn tất. Đây là kiến thức cần thiết khi điều phối Mapper, `SqlSession` và giao dịch Spring trong ứng dụng Java dùng MyBatis.

## 1. Ba trạng thái cần theo dõi riêng

Một luồng truy cập dữ liệu có thể đồng thời liên quan đến:

| Thành phần | Phạm vi | Điều quan trọng về thời điểm |
|---|---|---|
| Trạng thái giao dịch cơ sở dữ liệu | Kết nối/giao dịch | SQL đã chạy có thể chưa commit và còn có thể rollback |
| Local cache, tức cache cấp một | Một `SqlSession` | Có thể dùng kết quả trong phiên; lệnh ghi làm sạch ngay cache này |
| Cache cấp hai | Vùng cache được cấu hình, thường theo namespace | Có vùng thay đổi chờ để phối hợp việc công bố và làm sạch với vòng đời giao dịch |

Không nên gộp chúng thành một trạng thái “đã lưu”. Ví dụ, một câu `UPDATE` đã thực thi nhưng chưa commit có thể đã làm sạch local cache, trong khi cache cấp hai dùng chung chưa bị làm sạch ngay theo cách mà các phiên khác quan sát được.

Bài này giả định sử dụng Executor chuẩn, một cơ sở dữ liệu quan hệ hỗ trợ giao dịch và cache cấp hai tích hợp của MyBatis. Các cache tùy chỉnh hoặc interceptor có thể bổ sung hành vi cần kiểm chứng riêng.

## 2. Một ví dụ xuyên suốt

Giả sử Mapper được cấu hình như sau:

```java
public interface ProductMapper {
    Product findById(@Param("id") long id);

    int updatePrice(@Param("id") long id,
                    @Param("price") BigDecimal price);
}
```

```xml
<mapper namespace="example.ProductMapper">
    <cache/>

    <select id="findById" resultType="example.Product">
        SELECT id, name, price
        FROM product
        WHERE id = #{id}
    </select>

    <update id="updatePrice">
        UPDATE product
        SET price = #{price}
        WHERE id = #{id}
    </update>
</mapper>
```

Các ví dụ giả định namespace trùng tên đầy đủ của interface, `Product` có thuộc tính phù hợp và đồ thị kết quả đáp ứng yêu cầu serialization của `<cache/>` mặc định. `cacheEnabled` đang bật và `localCacheScope=SESSION` nếu không nói khác.

Ta sẽ theo dõi sản phẩm `id=10`, có giá ban đầu là 100.

## 3. Khi SELECT chạy: có kết quả trong phiên chưa chắc đã có entry dùng chung

Khi truy vấn không lấy được kết quả từ cache cấp hai, MyBatis chuyển tiếp việc đọc xuống Executor bên dưới. Executor có thể lấy local cache hoặc thực thi SQL.

Kết quả đọc có thể được đặt vào local cache và đồng thời được ghi nhận là một entry chờ đưa vào cache cấp hai. Hai việc đó có ý nghĩa khác nhau:

```text
Phiên A gọi findById(10)
    |
    +-- cache cấp hai chưa có
    |
    +-- local cache chưa có --> chạy SELECT --> nhận giá 100
    |
    +-- local cache A giữ kết quả
    |
    +-- ghi nhận entry chờ cho cache cấp hai
```

Lúc này A có thể dùng lại kết quả trong phiên, nhưng B không được coi là nhìn thấy entry đang chờ của A. Nếu B đọc trước khi A công bố cache, B có thể phải thực hiện truy vấn riêng.

### 3.1. Một giao dịch chỉ đọc vẫn có công việc liên quan đến cache

Đoạn mã sau không thay đổi bản ghi, nhưng lời gọi commit vẫn là một mốc công bố cache:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(10L);
    session.commit();
}
```

Trong luồng commit của MyBatis, các entry cache cấp hai đang chờ có thể được công bố dù phiên không có lệnh ghi khiến nó bị đánh dấu dirty. Việc có thực hiện một lệnh commit vật lý trên JDBC hay không là quyết định khác.

Do đó, “phiên chỉ đọc không cần quan tâm đến commit” là cách hiểu quá đơn giản khi đang phân tích cache cấp hai.

## 4. Khi DML chạy: local cache và cache cấp hai xử lý khác thời điểm

Với `INSERT`, `UPDATE`, `DELETE` thông thường, local cache của phiên được làm sạch khi lệnh ghi đi qua Executor. Điều này xảy ra trước khi chờ giao dịch kết thúc.

Với cache cấp hai và `flushCache=true` mặc định của DML, MyBatis ghi nhận yêu cầu làm sạch vùng cache liên quan. Việc làm sạch vùng cache dùng chung được phối hợp qua tầng transactional cache.

```text
Phiên A chạy updatePrice(10, 120)
    |
    +-- local cache A được xóa ngay
    |
    +-- đánh dấu vùng cache cấp hai cần được làm sạch
    |
    +-- UPDATE được thực thi trong giao dịch
    |
    +-- giao dịch chưa commit
```

Trong khoảng thời gian giao dịch đang mở, một phiên khác vẫn có thể đọc entry cũ từ cache dùng chung. Không nên hiểu rằng chỉ cần phương thức Mapper cập nhật trả về là mọi phiên đều đã nhận thông báo vô hiệu hóa.

Trong chính phiên A, vùng transactional cache biết có yêu cầu làm sạch nên không nên coi entry cũ của vùng dùng chung là kết quả hợp lệ để tái sử dụng trong luồng đó. Đồng thời local cache đã bị xóa, giúp lần đọc sau lệnh ghi không dùng lại entry cấp một trước lệnh ghi.

### 4.1. Ví dụ đọc, ghi, đọc trong cùng giao dịch

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product before = mapper.findById(10L);
    mapper.updatePrice(10L, new BigDecimal("120"));
    Product after = mapper.findById(10L);

    session.commit();
}
```

Với luồng thực thi thông thường, lần đọc sau không lấy entry cấp một cũ và có thể thấy thay đổi của chính giao dịch. Khi hoàn tất commit, cache cấp hai có thể vừa được làm sạch các entry cũ, vừa nhận những kết quả mới đã được đọc và đang chờ công bố.

Vì vậy, sau commit không nhất thiết vùng cache phải rỗng hoàn toàn. Cần xem giao dịch có đọc lại và ghi nhận entry mới sau khi đánh dấu làm sạch hay không.

Nếu sử dụng `ExecutorType.BATCH`, SQL ghi có thêm thời điểm gửi batch xuống JDBC; cần phân biệt thao tác Mapper ghi nhận lệnh với thời điểm batch thực sự được thực thi. Điều đó không làm local cache và cache cấp hai trở thành cùng một tầng.

## 5. Luồng commit khi MyBatis quản lý giao dịch trực tiếp

Với cấu hình JDBC thông thường và `openSession()` không auto-commit, có thể hình dung luồng commit như sau:

```text
session.commit()
    |
    +-- làm sạch local cache
    |
    +-- flush các statement đang chờ nếu có
    |
    +-- commit giao dịch JDBC nếu được yêu cầu
    |
    +-- công bố thay đổi đang chờ vào cache cấp hai
```

Các chi tiết nội bộ có thể thay đổi theo loại Executor và Transaction, nhưng thứ tự khái niệm ở đây giúp thấy hai điểm:

- Cache cấp một không được giữ nguyên chỉ vì đối tượng `SqlSession` còn mở sau commit.
- Công bố cache cấp hai là một công việc riêng, không phải thao tác SQL do cơ sở dữ liệu tự thực hiện.

Với luồng commit trực tiếp, nếu phần commit của Executor thất bại trước khi đến bước commit cache cấp hai, không được coi các entry đang chờ đã được công bố thành công. Ứng dụng cần xử lý lỗi và kết thúc phiên/giao dịch đúng cách, thay vì tiếp tục dùng phiên như thể commit đã thành công.

Ngay cả khi thứ tự là commit cơ sở dữ liệu rồi commit cache, hai thao tác vẫn không tạo thành một giao dịch nguyên tử chung giữa cơ sở dữ liệu và bộ nhớ cache. Lỗi cập nhật cache sau commit cơ sở dữ liệu vẫn là một tình huống cần tính đến khi dùng triển khai cache có thể thất bại.

## 6. Rollback: cần hiểu cả cờ yêu cầu rollback

Với một giao dịch có DML chưa commit, rollback thông thường làm sạch trạng thái cục bộ, hủy các statement đang chờ phù hợp và yêu cầu rollback cơ sở dữ liệu. Các thay đổi cache cấp hai đang chờ cũng được xử lý theo nhánh rollback thay vì công bố như một commit thành công.

Ví dụ dùng MyBatis trực tiếp:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    mapper.updatePrice(10L, new BigDecimal("120"));
    Product changed = mapper.findById(10L);

    session.rollback();
}
```

Biến `changed` vẫn có thể giữ giá 120 trong bộ nhớ Java sau rollback. MyBatis không tự sửa ngược mọi đối tượng đã trả về để phản ánh lại giá 100 trong cơ sở dữ liệu.

### 6.1. Phiên chỉ đọc và rollback không ép buộc

Không nên khẳng định mọi lời gọi `rollback()` đều có tác động giống nhau đến phần thay đổi cache cấp hai đang chờ. Khi dùng MyBatis trực tiếp, `DefaultSqlSession` xét trạng thái dirty, chế độ auto-commit và tham số force để quyết định có yêu cầu rollback đầy đủ xuống Executor hay không.

Một phiên chỉ đọc có thể không được xem là cần rollback nếu chỉ gọi `rollback()` không ép buộc. Trong đường thực thi chuẩn, cache cấp hai phân biệt nhánh rollback được yêu cầu với nhánh không được yêu cầu. Vì vậy, nếu mục đích của thử nghiệm là chắc chắn hủy các entry cấp hai đang chờ của phiên chỉ đọc, hãy tạo ranh giới tường minh:

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.findById(10L);

    // Trong ví dụ MyBatis trực tiếp: yêu cầu đi qua nhánh rollback đầy đủ.
    session.rollback(true);
}
```

Đây là lý do một phép thử “đọc rồi rollback” cần mô tả chính xác API đã gọi. `rollback(true)` không thể đảo ngược một câu SQL đã được cơ sở dữ liệu auto-commit trước đó.

Với Spring, không tự thêm `rollback(true)` vào mã service dùng Mapper proxy. Hãy yêu cầu rollback thông qua giao dịch Spring, để hạ tầng quản lý `SqlSession` theo cơ chế tích hợp.

## 7. Đóng phiên cũng là một thời điểm phối hợp

Kết thúc khối `try-with-resources` gọi `SqlSession.close()`. Tác động đến cache cấp hai phụ thuộc phiên được đóng theo đường cần rollback hay đường có thể hoàn tất các thay đổi cache.

Hai trường hợp dễ phân biệt khi dùng MyBatis trực tiếp:

| Trường hợp | Cách hiểu |
|---|---|
| Phiên chỉ đọc, không có công việc ghi chưa hoàn tất | Việc đóng phiên có thể công bố các entry đọc đang chờ vào cache cấp hai |
| Phiên có DML trong giao dịch thủ công nhưng chưa commit | Đóng phiên có thể đi theo đường rollback; không coi đây là cách commit lệnh ghi |

Vì thế, không nên dựa vào một khẩu quyết “close luôn rollback mọi thứ” hoặc “close luôn công bố cache”. Khi viết ví dụ và kiểm thử, dùng commit hoặc rollback tường minh để mục đích dễ quan sát.

Sau khi đóng phiên, cache cấp một của phiên kết thúc. Cache cấp hai đã được công bố có thể còn tồn tại để phiên khác sử dụng; đóng phiên nạp dữ liệu không có nghĩa là xóa toàn bộ cache cấp hai.

## 8. Auto-commit tạo thêm một khoảng thời gian cần lưu ý

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    mapper.updatePrice(10L, new BigDecimal("120"));

    // JDBC có thể đã commit câu UPDATE theo chế độ auto-commit.
    // Việc hoàn tất phần cache cấp hai vẫn có vòng đời riêng.
}
```

Ở chế độ auto-commit, cơ sở dữ liệu có thể xác nhận lệnh ghi ngay khi statement hoàn tất. Tầng transactional cache của MyBatis không vì thế tự biến thành một cache cập nhật tức thời sau từng câu SQL ở mọi thời điểm.

Nếu giữ phiên auto-commit mở lâu sau một lệnh ghi, có thể tồn tại khoảng thời gian dữ liệu cơ sở dữ liệu đã đổi nhưng yêu cầu làm sạch cache cấp hai vẫn chưa được hoàn tất theo vòng đời phiên. Đóng phiên đúng hạn và hiểu đường commit cache là cần thiết.

Auto-commit cũng không tắt cache cấp một. Một phiên auto-commit dùng `localCacheScope=SESSION` vẫn có thể dùng lại kết quả đọc giữa hai lời gọi cùng khóa.

## 9. Spring: commit MyBatis và commit vật lý không phải cùng một lời gọi

Khi dùng MyBatis-Spring và `SqlSessionTemplate`, Spring quản lý giao dịch cùng việc đồng bộ phiên. Service thường chỉ khai báo ranh giới nghiệp vụ:

```java
@Service
public class ProductService {
    private final ProductMapper mapper;

    public ProductService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public void changePrice(long id, BigDecimal price) {
        mapper.updatePrice(id, price);
    }
}
```

Ví dụ giả định phương thức được gọi qua proxy Spring, transaction manager quản lý đúng nguồn dữ liệu và Mapper dùng factory được tích hợp tương ứng.

Trong tích hợp này, một bước commit của `SqlSession` có thể được gọi trong quá trình đồng bộ trước khi Spring thực hiện commit vật lý của kết nối. Transaction do Spring quản lý không để MyBatis tự commit vật lý theo cùng cách với giao dịch JDBC độc lập.

Do đó, câu “cache cấp hai luôn được cập nhật sau khi cơ sở dữ liệu đã commit vật lý” không phải một bảo đảm tổng quát cho mọi cách tích hợp. Cần xem cả callback giao dịch của hạ tầng đang sử dụng.

Điều ứng dụng nên làm là đặt ranh giới `@Transactional` đúng, để framework quản lý phiên và kiểm chứng hành vi bằng kiểm thử tích hợp. Không gọi `commit()`, `rollback()` hoặc `close()` thủ công lên phiên do `SqlSessionTemplate` quản lý để điều khiển cache.

Nếu cần tính nhất quán chặt chẽ giữa nhiều hệ thống hoặc cần dữ liệu luôn phản ánh commit mới nhất, cache cấp hai tích hợp không phải một giao thức commit phân tán. Cần chọn chiến lược truy cập và vô hiệu hóa đáp ứng yêu cầu thực tế.

## 10. Phối hợp giao dịch không loại bỏ mọi tình huống dữ liệu cũ

### 10.1. Phiên đọc khác vẫn có local cache riêng

```text
A đọc sản phẩm giá 100 --> local cache A giữ kết quả
B cập nhật giá 120 --> commit --> làm sạch cache cấp hai liên quan
A đọc lại cùng khóa --> vẫn có thể lấy giá 100 từ local cache A
```

Commit của B không tự làm sạch local cache A. Nếu A đã giữ kết quả trong phiên, việc làm sạch cache cấp hai không biến những đối tượng A đang có thành dữ liệu mới.

### 10.2. Một giao dịch đọc cũ có thể công bố kết quả sau lần ghi mới

Xét một trình tự có thể xảy ra:

```text
1. A đọc giá 100 từ cơ sở dữ liệu, giữ entry chờ của chính A.
2. B cập nhật giá thành 120 và hoàn tất làm sạch cache liên quan.
3. A hoàn tất sau B và công bố entry mà A đã đọc trước đó.
```

Trình tự này cho thấy một tầng cache có vùng chờ theo giao dịch không tự trở thành hệ thống quản lý phiên bản dữ liệu. Chỉ biết có commit và flush cache chưa đủ để suy ra mọi người đọc luôn nhận phiên bản mới nhất.

Ngoài ra, mức cô lập cơ sở dữ liệu có thể khiến một câu SQL thực sự chạy vẫn đọc cùng snapshot cũ. Cần phân biệt điều đó với cache hit.

### 10.3. Vô hiệu hóa vẫn phụ thuộc vùng cache

Một lệnh ghi ở namespace khác không tự làm sạch mọi namespace có SQL truy vấn cùng bảng. Ghi từ ứng dụng khác hoặc JDBC ngoài MyBatis cũng không tự tham gia cơ chế flush namespace.

Vì vậy, “đã dùng `@Transactional`” không có nghĩa các đường đọc và ghi ở mọi nơi đã cùng tham gia một chính sách cache đầy đủ.

## 11. Không sửa tùy tiện kết quả đang chờ công bố

Vùng chờ cấp hai có thể giữ kết quả Java trước khi entry được đưa vào cache thực tế. Nếu mã ứng dụng sửa đối tượng nhận từ truy vấn trước lúc hoàn tất, dữ liệu được công bố có thể không còn đúng với hàng đã đọc ban đầu.

```java
try (SqlSession session = sqlSessionFactory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);

    Product product = mapper.findById(10L);
    product.setName("Nhãn tạm cho giao diện");

    session.commit();
}
```

Đoạn mã không có SQL cập nhật tên. Dù cache cấp hai mặc định có cơ chế sao chép qua serialization, không nên diễn giải rằng cơ chế đó bảo vệ được mọi thay đổi đối tượng trước thời điểm công bố.

Nên tạo DTO riêng cho nhu cầu trình bày hoặc tính toán. Các đối tượng kết quả Mapper, đặc biệt khi được dùng cùng cache, nên có quy tắc sử dụng rõ ràng và hạn chế biến đổi ngoài ý muốn.

## 12. Thiết kế thử nghiệm theo từng thời điểm

Một thử nghiệm có giá trị cần quan sát cả lúc SQL chạy và lúc giao dịch/phiên hoàn tất. Có thể dùng các kịch bản sau với dữ liệu cố định, các phiên độc lập và cùng factory:

| Kịch bản | Mục đích quan sát |
|---|---|
| A đọc khi cache trống, B đọc trước khi A commit | Entry đang chờ của A chưa phải entry dùng chung đã công bố |
| A đọc rồi commit, B mới đọc cùng khóa | B có thể dùng cache cấp hai |
| A cập nhật rồi commit, B mới đọc | Kiểm tra yêu cầu làm sạch được áp dụng và dữ liệu được nạp lại |
| A cập nhật rồi rollback, B mới đọc | Kiểm tra giao dịch ghi không bị coi là commit thành công |
| A chỉ đọc rồi `rollback(true)`, B mới đọc | Quan sát việc hủy vùng chờ đọc trong thử nghiệm MyBatis trực tiếp |
| A đã giữ local cache, B ghi rồi commit, A đọc lại | Phân biệt cache cục bộ của A với vùng cache cấp hai đã bị làm sạch |

Khi muốn khẳng định có hay không có lần truy cập cơ sở dữ liệu, hãy quan sát log thực thi SQL hoặc đếm lời gọi JDBC. Chỉ so sánh giá trị trả về là chưa đủ: cùng giá trị có thể đến từ cache, từ snapshot hoặc từ một câu SQL mới đọc dữ liệu chưa đổi.

Trong Spring, các phương thức kiểm thử cần tạo ranh giới giao dịch thực sự độc lập. Một test method bao toàn bộ kịch bản trong một giao dịch duy nhất có thể làm các lời gọi dùng chung phiên và che khuất cache cấp hai bằng cache cấp một.

## 13. Cách suy luận khi gặp hiện tượng khó hiểu

Trước hết, xác định câu SQL có thực sự được thực thi hay không. Nếu không, xem local cache và cache cấp hai riêng biệt. Nếu có, xem trạng thái giao dịch và mức cô lập cơ sở dữ liệu.

Tiếp theo, đánh dấu rõ các mốc: mở phiên, truy vấn, lệnh ghi, flush batch nếu có, commit hoặc rollback ở MyBatis, commit vật lý nếu được hạ tầng quản lý và đóng phiên. Với cache cấp hai, cần biết entry đang chờ hay đã công bố và yêu cầu làm sạch áp dụng cho vùng cache nào.

Cuối cùng, kiểm tra các đường ghi khác và cách mã sử dụng đối tượng kết quả. Cache và giao dịch phối hợp được ở những điểm đã được thiết kế, nhưng tính đúng đắn của toàn bộ luồng còn phụ thuộc ranh giới phiên, namespace, giao dịch và yêu cầu nhất quán của ứng dụng.
