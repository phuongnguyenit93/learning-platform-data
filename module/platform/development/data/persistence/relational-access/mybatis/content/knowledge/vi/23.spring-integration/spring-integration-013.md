# Giới hạn đổi loại executor trong một giao dịch Spring

Trong MyBatis-Spring, một `SqlSession` được gắn với giao dịch cùng loại `Executor` đã chọn khi mở phiên. Nếu cùng một giao dịch đang giữ phiên của một `SqlSessionFactory`, lời gọi tiếp theo qua factory đó không được yêu cầu đổi sang `ExecutorType` khác.

Giới hạn này thường xuất hiện khi ứng dụng có một `SqlSessionTemplate` dùng `SIMPLE` và một template khác dùng `BATCH`. Chúng đều có thể tồn tại dưới dạng bean, nhưng không thể thay phiên nhau sử dụng cho cùng factory trong một phiên giao dịch đã được thiết lập.

## 1. Ba loại Executor và thời điểm lựa chọn

| Loại | Cách thực thi chính | Điểm cần nhớ |
|---|---|---|
| `SIMPLE` | Tạo statement cho các lần thực thi theo cơ chế thông thường | Phù hợp với nhiều luồng truy cập dữ liệu thông dụng |
| `REUSE` | Tái sử dụng statement phù hợp trong phiên | Là một loại khác, không thể đổi sang nó giữa phiên đã dùng loại khác |
| `BATCH` | Gom các thao tác ghi và thực thi theo batch | Thời điểm gửi SQL và nhận lỗi có thể đến lúc flush hoặc commit |

Executor là thành phần bên trong phiên. Nó không phải thuộc tính được đổi tùy ý trên từng phương thức Mapper sau khi phiên đã mở.

```text
Chọn SqlSessionTemplate / ExecutorType
    --> mở hoặc lấy SqlSession phù hợp
    --> dùng Executor của phiên đó
    --> hoàn tất giao dịch và giải phóng phiên
```

`BATCH` không có nghĩa mọi câu SQL đều được trì hoãn như nhau. Các truy vấn đọc có thể làm flush những thao tác batch đang chờ trước khi thực hiện việc đọc. Vì vậy, cách sắp xếp đọc và ghi trong một luồng batch vẫn ảnh hưởng hiệu năng.

## 2. Giới hạn được kiểm tra ở đâu?

Khi một Mapper gọi qua `SqlSessionTemplate`, MyBatis-Spring tìm phiên gắn với `SqlSessionFactory` trong ngữ cảnh giao dịch hiện tại.

Nếu chưa có phiên phù hợp, hạ tầng có thể mở phiên với `ExecutorType` mà template yêu cầu rồi đăng ký phiên đó với giao dịch. Nếu đã có phiên được đồng bộ với giao dịch, loại yêu cầu phải khớp loại của phiên đang giữ.

```text
Giao dịch T đang hoạt động
    |
    +-- lời gọi đầu qua factory F yêu cầu SIMPLE
    |       --> mở phiên S với SIMPLE
    |       --> gắn S với T theo F
    |
    +-- lời gọi sau qua F yêu cầu SIMPLE
    |       --> dùng lại S
    |
    +-- lời gọi sau qua F yêu cầu BATCH
            --> không khớp loại Executor
            --> báo lỗi thay vì thay Executor của S
```

Một thông báo điển hình là:

```text
Cannot change the ExecutorType when there is an existing transaction
```

Trong đường thực thi chuẩn của MyBatis-Spring, lỗi kiểm tra này có thể được biểu diễn bằng `TransientDataAccessResourceException` của Spring. Tên lớp có chữ `Transient` không biến lỗi cấu hình luồng gọi này thành tình trạng nên retry nguyên trạng.

Giới hạn áp dụng cả `SIMPLE` sang `REUSE`, `REUSE` sang `BATCH` hoặc chiều ngược lại; không chỉ riêng `SIMPLE` sang `BATCH`.

## 3. Phạm vi là phiên gắn với factory, không phải một biến toàn cục

Cần diễn đạt chính xác: kiểm tra xảy ra khi lấy phiên đã gắn với **cùng `SqlSessionFactory`** trong ngữ cảnh giao dịch. Không phải ứng dụng chỉ được có một `ExecutorType` trên toàn bộ tiến trình.

Hai template có thể dùng cùng factory nhưng mang loại Executor khác nhau:

```java
@Bean("simpleSqlSessionTemplate")
public SqlSessionTemplate simpleTemplate(
        @Qualifier("appSqlSessionFactory") SqlSessionFactory factory) {
    return new SqlSessionTemplate(factory, ExecutorType.SIMPLE);
}

@Bean("batchSqlSessionTemplate")
public SqlSessionTemplate batchTemplate(
        @Qualifier("appSqlSessionFactory") SqlSessionFactory factory) {
    return new SqlSessionTemplate(factory, ExecutorType.BATCH);
}
```

Các bean tồn tại hợp lệ. Vấn đề xuất hiện nếu cùng một giao dịch đã lấy phiên qua một template rồi tiếp tục dùng template có loại khác qua cùng factory.

Nếu có nhiều factory, mỗi factory có thể có tài nguyên phiên riêng. Tuy nhiên, tạo thêm factory chỉ để né kiểm tra không phải cách bảo đảm thứ tự flush, cache và tính nguyên tử của luồng dữ liệu. Các factory có thể vẫn dùng cùng kết nối hoặc các tài nguyên khác nhau tùy cấu hình, nên phải được thiết kế có chủ đích.

## 4. Ví dụ cấu hình gây ra sự chuyển loại

Giả sử hai nhóm Mapper cùng dùng `appSqlSessionFactory` nhưng được gắn với hai template ở trên:

```java
@Configuration
@MapperScans({
        @MapperScan(
                basePackages = "example.catalog.query",
                sqlSessionTemplateRef = "simpleSqlSessionTemplate"
        ),
        @MapperScan(
                basePackages = "example.catalog.batch",
                sqlSessionTemplateRef = "batchSqlSessionTemplate"
        )
})
public class MapperConfig {
}
```

Các annotation quét thuộc `org.mybatis.spring.annotation`; `SqlSessionTemplate` thuộc MyBatis-Spring và `ExecutorType` thuộc MyBatis. Ví dụ giả định factory cùng transaction manager đã được nối với đúng nguồn dữ liệu.

Mapper truy vấn:

```java
package example.catalog.query;

public interface ProductQueryMapper {
    long countByCode(@Param("code") String code);
}
```

Mapper ghi batch:

```java
package example.catalog.batch;

public interface ProductBatchMapper {
    void insert(@Param("code") String code,
                @Param("name") String name);
}
```

Giả sử mỗi phương thức đã có SQL tương ứng trong XML hoặc annotation. Luồng dưới đây dễ gặp lỗi:

```java
@Transactional(transactionManager = "appTransactionManager")
public void importOne(String code, String name) {
    productQueryMapper.countByCode(code); // Lấy phiên SIMPLE trước.
    productBatchMapper.insert(code, name); // Yêu cầu BATCH qua cùng factory.
}
```

Việc câu đầu chỉ là `SELECT` không làm nó đứng ngoài giới hạn. Một truy vấn đọc cũng có thể thiết lập phiên được đồng bộ với giao dịch.

Đổi thứ tự lời gọi chỉ đổi loại nào được chọn đầu tiên. Nếu gọi BATCH trước rồi SIMPLE sau trong cùng điều kiện, vẫn có sự không khớp ở lời gọi thứ hai.

## 5. Tách thành hai phương thức @Transactional chưa đủ

Giả sử service gọi một bean khác có phương thức `@Transactional` nhưng dùng propagation mặc định `REQUIRED`:

```java
@Transactional(transactionManager = "appTransactionManager")
public void runImport(...) {
    productQueryMapper.countByCode(...); // Phiên SIMPLE.
    batchWriter.write(...);              // REQUIRED tham gia giao dịch hiện tại.
}
```

Nếu `batchWriter.write` dùng Mapper BATCH qua cùng factory, nó vẫn tham gia giao dịch đang có. Một phương thức Java khác hoặc một bean khác không tự tạo phiên giao dịch mới chỉ vì có thêm annotation.

Tương tự, propagation `NESTED` thường dựa trên savepoint trong giao dịch vật lý hiện tại khi được hỗ trợ. Nó không nên được xem là cách tạo một phiên độc lập để đổi ExecutorType.

Cũng không thể giải quyết bằng `clearCache()`: lệnh này làm sạch local cache, không thay Executor của phiên hoặc hủy liên kết phiên với giao dịch.

## 6. Cách tổ chức thứ nhất: dùng một loại Executor cho cả đơn vị công việc

Nếu các thao tác phải commit hoặc rollback cùng nhau và cần batch, cách dễ lý giải là để toàn bộ lời gọi MyBatis của factory đó trong đơn vị công việc dùng cùng loại `BATCH`.

Mapper dùng BATCH vẫn có thể chứa statement đọc và ghi. Không cần quay sang một template SIMPLE chỉ vì sắp chạy `SELECT`.

```text
Giao dịch nhập sản phẩm
    |
    +-- đọc dữ liệu cần thiết bằng phiên BATCH
    |
    +-- ghi các sản phẩm bằng phiên BATCH
    |
    +-- flush ở điểm phù hợp hoặc khi hoàn tất
    |
    +-- commit / rollback toàn bộ đơn vị công việc
```

Cần biết rằng đọc xen giữa các nhóm ghi có thể buộc flush batch, làm giảm khả năng gom lệnh. Nếu logic cho phép, tổ chức dữ liệu kiểm tra và dữ liệu ghi theo các giai đoạn rõ ràng; vẫn giữ ràng buộc cơ sở dữ liệu để bảo vệ tính đúng đắn khi có truy cập đồng thời.

Một cách triển khai là tạo nhóm Mapper dành cho luồng nhập, gồm cả các truy vấn mà luồng đó cần, và gắn nhóm này với batch template. Tránh để phương thức tiện ích ở tầng dưới vô tình gọi một Mapper SIMPLE sau khi giao dịch đã dùng BATCH.

Không chọn BATCH cho toàn ứng dụng chỉ vì một tác vụ nhập cần nó. Phạm vi cấu hình nên phản ánh các luồng thực tế, đồng thời bảo đảm mỗi đơn vị giao dịch dùng nhất quán một loại đối với cùng factory.

## 7. Cách tổ chức thứ hai: tách giao dịch batch độc lập

Khi nghiệp vụ chấp nhận hoàn tất phần batch độc lập, có thể dùng `REQUIRES_NEW` để tạo ranh giới giao dịch mới thông qua một bean Spring riêng:

```java
@Service
public class BatchWriter {
    private final ProductBatchMapper productBatchMapper;

    public BatchWriter(ProductBatchMapper productBatchMapper) {
        this.productBatchMapper = productBatchMapper;
    }

    @Transactional(
            transactionManager = "appTransactionManager",
            propagation = Propagation.REQUIRES_NEW
    )
    public void write(List<ProductInput> products) {
        for (ProductInput product : products) {
            productBatchMapper.insert(product.getCode(), product.getName());
        }
    }
}
```

`ProductInput` ở đây là model đầu vào có `getCode()` và `getName()`; `Propagation` thuộc hạ tầng giao dịch Spring. Giả định phương thức được gọi qua proxy và trong giao dịch mới không có lời gọi SIMPLE cùng factory trước Mapper BATCH.

Giao dịch ngoài bị tạm ngưng; giao dịch mới có thể mở phiên phù hợp với BATCH. Nhưng lựa chọn này thay đổi ý nghĩa nghiệp vụ:

- Batch có thể đã commit dù giao dịch ngoài sau đó rollback.
- Các thay đổi chưa commit của giao dịch ngoài không mặc nhiên là dữ liệu nhìn thấy của giao dịch mới.
- Giao dịch ngoài có thể vẫn giữ tài nguyên trong lúc giao dịch trong cần thêm kết nối; cần tính kích thước pool và quan hệ khóa.

Do đó, `REQUIRES_NEW` là một quyết định về ranh giới hoàn tất, không chỉ là một mẹo bỏ thông báo lỗi.

Nếu gọi `this.write(...)` trong cùng đối tượng theo cơ chế proxy thông thường, annotation không tạo ra cùng hiệu ứng như gọi qua bean proxy. Tách bean hoặc dùng cơ chế giao dịch lập trình phù hợp khi cần ranh giới thật.

## 8. Cách tổ chức thứ ba: mỗi lô là một giao dịch riêng

Với tác vụ nhập lớn, một bộ điều phối không giữ giao dịch MyBatis kéo dài có thể chia đầu vào thành các lô. Mỗi lô được chuyển tới một service BATCH có giao dịch riêng và nhất quán ExecutorType.

```text
Bộ điều phối
    +-- lô 1 --> giao dịch BATCH 1 --> commit
    +-- lô 2 --> giao dịch BATCH 2 --> commit
    +-- lô 3 --> giao dịch BATCH 3 --> rollback nếu lỗi
```

Cách này giới hạn dữ liệu giữ trong bộ nhớ và thời gian giữ giao dịch. Đổi lại, toàn bộ tệp nhập không còn là một giao dịch duy nhất. Cần thiết kế việc báo lỗi, chạy lại và tránh ghi trùng cho những lô đã thành công.

Nếu bộ điều phối thực sự không có giao dịch bao ngoài, một phương thức BATCH dùng `REQUIRED` có thể tự mở giao dịch cho mỗi lời gọi. Nếu bộ điều phối đã có giao dịch, phải đánh giá lại propagation thay vì giả định mỗi lời gọi vẫn tạo giao dịch mới.

Không chỉ bỏ `@Transactional` rồi gọi batch Mapper hàng nghìn lần và kỳ vọng template giữ một batch chung. Ngoài giao dịch Spring bao ngoài, template có thể hoàn tất từng lời gọi theo vòng đời riêng, làm mất mục tiêu gom nhiều thao tác trong cùng phiên.

## 9. Batch làm thay đổi thời điểm nhận kết quả và lỗi

Trong Executor BATCH, phương thức ghi có thể chỉ thêm lệnh vào batch. Giá trị `int` trả về ngay từ lời gọi Mapper không nên được hiểu như số hàng đã cập nhật thực sự của từng lệnh.

```java
int rows = batchMapper.updatePrice(id, price);
if (rows != 1) {
    // Không áp dụng suy luận này cho kết quả ngay lập tức của BATCH.
}
```

Một Mapper `void insert(...)` như ví dụ giúp thể hiện rằng mã gọi không dùng số hàng tức thời. Nếu cần kết quả batch, phải xem dữ liệu trả về khi flush, gồm cả quy ước update count của JDBC driver.

Có thể flush tường minh bằng đúng batch template đang tham gia giao dịch:

```java
List<BatchResult> results = batchSqlSessionTemplate.flushStatements();
```

`BatchResult` thuộc `org.apache.ibatis.executor`. Flush gửi các lệnh đang chờ đến JDBC nhưng không đồng nghĩa giao dịch đã commit. Lỗi ràng buộc hoặc lỗi SQL có thể xuất hiện lúc flush hoặc khi hoàn tất giao dịch, thay vì ở từng lời gọi Mapper trước đó.

Không gọi `commit()` thủ công trên `SqlSessionTemplate` để ép batch hoàn tất. Trong tích hợp Spring, transaction manager vẫn quyết định commit hoặc rollback.

## 10. Vì sao một số cách sửa không có tác dụng?

| Cách thử | Vấn đề |
|---|---|
| Gọi `clearCache()` trước khi chuyển sang BATCH | Cache được xóa nhưng ExecutorType và phiên giao dịch không đổi |
| Đổi `defaultExecutorType` khi giao dịch đang chạy | Không thay Executor đã được tạo; cấu hình factory không nên bị sửa theo request |
| Tách phương thức nhưng vẫn dùng `REQUIRED` | Các phương thức vẫn có thể dùng cùng phiên của giao dịch hiện tại |
| Dùng `NESTED` để kỳ vọng phiên độc lập | Savepoint không đồng nghĩa một phiên mới có loại Executor khác |
| Đảo thứ tự SIMPLE và BATCH | Lời gọi đầu chỉ đổi loại nào được giữ trước; vẫn có sự không khớp |
| Tự mở phiên trực tiếp rồi commit trong service | Tạo một đường quản lý tài nguyên khác và có thể phá vỡ giao dịch nghiệp vụ mong muốn |
| Retry lại cùng đường gọi sau lỗi đổi loại | Cấu trúc lời gọi vẫn giữ nguyên nên nguyên nhân chưa được sửa |

Để sửa đúng, cần chọn một trong hai hướng: giữ cùng loại trong đơn vị giao dịch hiện tại hoặc tạo ranh giới giao dịch mới có ý nghĩa nghiệp vụ phù hợp.

## 11. Kiểm chứng cấu hình và luồng gọi

Trước hết, lập danh sách các template và Mapper:

| Thông tin | Ví dụ cần xác định |
|---|---|
| Template | `simpleSqlSessionTemplate`, `batchSqlSessionTemplate` |
| Factory phía sau | Cả hai có cùng `appSqlSessionFactory` không |
| Loại Executor | Giá trị `getExecutorType()` của từng template |
| Nhóm Mapper | Package nào được scan vào template nào |
| Ranh giới giao dịch | Service nào mở giao dịch, propagation nào được áp dụng |
| Lời gọi đầu tiên | Mapper nào thực sự lấy phiên trước trong giao dịch |

Có thể kiểm tra loại của bean template:

```java
System.out.println(simpleSqlSessionTemplate.getExecutorType());
System.out.println(batchSqlSessionTemplate.getExecutorType());
```

Sau đó dựng một kiểm thử tích hợp nhỏ dùng bean Spring thật:

1. Bắt đầu một giao dịch, gọi Mapper SIMPLE rồi Mapper BATCH qua cùng factory và xác nhận hiện tượng không khớp.
2. Chuyển luồng thử sang cùng một loại Executor, xác nhận nó hoàn tất và dữ liệu được commit đúng.
3. Tạo lỗi ở cuối luồng và xác nhận các thay đổi thuộc cùng giao dịch được rollback.
4. Nếu chọn `REQUIRES_NEW`, kiểm tra rõ trường hợp giao dịch trong thành công nhưng giao dịch ngoài thất bại.

Không dùng mock Mapper để chứng minh giới hạn này: việc chọn và tái sử dụng phiên chỉ xảy ra khi đi qua MyBatis-Spring thật.

## 12. Nguyên tắc thiết kế

Chọn ExecutorType trước khi đơn vị công việc bắt đầu sử dụng phiên và giữ lựa chọn đó nhất quán đối với cùng factory trong giao dịch. Nếu cần BATCH, thiết kế cả phần đọc, ghi, flush và xử lý lỗi theo vòng đời của batch.

Chỉ tách giao dịch khi kết quả hoàn tất độc lập đáp ứng nghiệp vụ. Khi ranh giới giao dịch và liên kết Mapper–template được thể hiện rõ ràng, giới hạn đổi ExecutorType trở thành một quy tắc có thể kiểm soát thay vì một lỗi xuất hiện bất ngờ giữa các tầng service.
