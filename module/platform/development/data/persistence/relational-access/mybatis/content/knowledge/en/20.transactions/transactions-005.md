# Đọc dữ liệu vừa ghi trong cùng giao dịch

Một giao dịch thông thường có thể đọc các thay đổi do chính nó đã thực thi dù chưa commit. Với MyBatis, điều đó cần các câu lệnh ghi và đọc thực sự tham gia cùng giao dịch/connection, đồng thời đường đọc không bị cache hoặc cơ chế định tuyến trả một giá trị khác với dữ liệu trên kết nối đó.

Không cần commit sớm chỉ để đọc lại dữ liệu vừa cập nhật. Commit sớm làm kết thúc ranh giới nguyên tử và có thể khiến phần công việc sau không còn rollback cùng phần trước.

## 1. Nhìn riêng khả năng tự đọc và khả năng nhìn từ giao dịch khác

Giả sử giá sản phẩm ban đầu là 100000:

```text
Giao dịch A:
    UPDATE giá thành 120000
    SELECT lại sản phẩm
    -> Có thể đọc giá 120000 trước commit

Giao dịch B độc lập:
    SELECT sản phẩm trong khi A chưa commit
    -> Phụ thuộc isolation, khóa, snapshot và thời điểm đọc
```

Với các mức không cho dirty read, B thường đọc phiên bản đã commit phù hợp với snapshot của nó hoặc phải chờ, tùy hệ quản trị và loại câu lệnh. Không suy luận rằng A đọc được giá mới nghĩa là mọi giao dịch khác cũng đã đọc được.

Sau A commit, một giao dịch B đã có snapshot cũ vẫn có thể tiếp tục quan sát phiên bản cũ theo isolation. Cache hoặc replica cũng có thể ảnh hưởng đường đọc. “Đã commit” và “mọi caller sẽ ngay lập tức nhận đối tượng mới” là hai hợp đồng khác nhau.

## 2. Các điều kiện cho luồng đọc lại thông thường

| Điều kiện | Ý nghĩa |
| --- | --- |
| Ghi và đọc cùng transaction | Câu đọc có quyền quan sát thay đổi của chính transaction đó |
| Cùng connection trong quản lý JDBC thông thường | Không vô tình chuyển câu đọc sang một giao dịch khác |
| Câu ghi đã thực thi | Lệnh còn nằm trong batch chưa gửi tới JDBC chưa phải thay đổi đã được cơ sở dữ liệu áp dụng |
| Đọc đúng bản ghi/projection | Khóa, alias và result mapping phải khớp |
| Cache không cung cấp dữ liệu cũ ngoài ý định | Phải phân biệt đường đọc cache với câu SELECT thực sự |

Một `SqlSession` trực tiếp thường là phạm vi dễ kiểm soát cho chuỗi thao tác. Nhưng nếu tự mở thêm session, dùng JDBC riêng hoặc route SELECT sang nguồn dữ liệu khác, cần đánh giá lại những điều kiện này.

## 3. Ví dụ mapper đọc và cập nhật giá

Dùng Java 17 với một record nhỏ:

```java
package example.model;

import java.math.BigDecimal;

public record ProductPrice(Long id, BigDecimal unitPrice) {
}
```

Mapper:

```java
package example.persistence;

import example.model.ProductPrice;
import java.math.BigDecimal;
import org.apache.ibatis.annotations.Arg;
import org.apache.ibatis.annotations.ConstructorArgs;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ProductMapper {

    @Select("SELECT id, unit_price FROM product WHERE id = #{id}")
    @ConstructorArgs({
        @Arg(id = true, column = "id", javaType = Long.class),
        @Arg(column = "unit_price", javaType = BigDecimal.class)
    })
    ProductPrice findPriceById(@Param("id") long id);

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    int updatePrice(
            @Param("id") long id,
            @Param("price") BigDecimal price);
}
```

Ví dụ không khai báo cache cấp hai riêng cho mapper. Truy vấn dùng khóa định danh nên kỳ vọng tối đa một sản phẩm.

Record là giá trị đã được đọc tại một thời điểm. Một biến giữ `ProductPrice` cũ không tự thay đổi thành giá mới chỉ vì bảng đã được cập nhật.

## 4. Đọc lại trước commit với MyBatis trực tiếp

Ví dụ giả định `JdbcTransactionFactory`, mapper đã đăng ký và executor thực thi thông thường:

```java
package example.service;

import example.model.ProductPrice;
import example.persistence.ProductMapper;
import java.math.BigDecimal;
import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class PriceService {
    private final SqlSessionFactory factory;

    public PriceService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public ProductPrice changePrice(long id, BigDecimal newPrice) {
        Objects.requireNonNull(newPrice, "newPrice is required");
        if (newPrice.signum() < 0) {
            throw new IllegalArgumentException("newPrice must not be negative");
        }

        try (SqlSession session = factory.openSession(false)) {
            try {
                ProductMapper mapper = session.getMapper(ProductMapper.class);

                ProductPrice before = mapper.findPriceById(id);
                if (before == null) {
                    throw new IllegalStateException("Product does not exist");
                }

                if (mapper.updatePrice(id, newPrice) != 1) {
                    throw new IllegalStateException("Product was not updated");
                }

                ProductPrice after = mapper.findPriceById(id);
                if (after == null) {
                    throw new IllegalStateException("Updated product was not found");
                }

                session.commit();
                return after;
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

Thứ tự quan trọng:

```text
Đọc trước
    -> Update
    -> Đọc sau
    -> Commit
```

Câu đọc sau không cần một commit ở giữa. Nếu công việc tiếp theo trước commit thất bại, giao dịch vẫn có thể rollback cả phần cập nhật.

Nếu cột có quy tắc làm tròn, trigger hoặc phép biến đổi phía cơ sở dữ liệu, giá trị đọc lại có thể phản ánh quy tắc đó. Không đồng nhất “đọc được thay đổi của mình” với “mọi biểu diễn trả về phải giống nguyên văn đối tượng đầu vào”.

Ví dụ coi việc update theo khóa tác động một dòng là hợp đồng và dùng chế độ thực thi thông thường. Hành vi báo số dòng khi gán lại đúng giá trị hiện có có thể phụ thuộc driver; ứng dụng cần kiểm thử theo môi trường triển khai.

## 5. Local cache khi đọc trước rồi ghi rồi đọc lại

Local cache thuộc session có thể giữ kết quả của `findPriceById(id)` lần đầu. Vậy lần gọi sau có nhận lại dữ liệu cũ không?

Trong luồng ghi thông thường qua executor MyBatis, các lệnh insert/update/delete làm local cache được xóa. Sau update trong ví dụ, lần đọc tiếp không chỉ lấy lại kết quả local cache từ trước update.

```text
SELECT trước -> Có thể lưu kết quả cũ trong local cache
UPDATE       -> Xóa local cache trong đường ghi thông thường
SELECT sau   -> Đọc theo trạng thái mới của transaction và cache đang có hiệu lực
```

Đối tượng `before` đã trả về cho mã Java vẫn là snapshot cũ. Việc local cache bị xóa không sửa các object mà ứng dụng đang giữ. Cần sử dụng biến `after` khi muốn giá trị vừa đọc lại.

Nếu ứng dụng tự sửa một JavaBean trong bộ nhớ, điều đó cũng không tự tạo lệnh SQL. Cache và tham chiếu object không phải cơ chế dirty checking kiểu tự động ghi ngược mọi thay đổi về cơ sở dữ liệu.

## 6. Khi ghi bằng JDBC trực tiếp hoặc một cơ chế ngoài MyBatis

Nếu lấy connection rồi chạy SQL bằng JDBC trực tiếp, local cache MyBatis có thể không biết dữ liệu đã đổi. Một lần đọc cùng statement và tham số có thể nhận lại kết quả đã lưu từ trước.

Cần phân biệt:

```text
UPDATE đi qua mapper MyBatis
    -> Đường thực thi MyBatis theo dõi thao tác ghi

UPDATE chạy bằng cơ chế ngoài luồng mapper
    -> Không mặc nhiên kích hoạt cùng cơ chế xóa cache/trạng thái dirty
```

Có thể cần xóa local cache bằng:

```java
session.clearCache();
```

Nhưng lệnh này chỉ xử lý local cache, không tự invalidation mọi cache cấp hai, không commit và không thay isolation. Nếu thực sự trộn JDBC với MyBatis, còn phải hiểu cơ chế commit/rollback dựa trên trạng thái mà session theo dõi, bao gồm các trường hợp cần overload có `force`.

Một cách dễ quản lý hơn khi không có yêu cầu đặc biệt là để các thao tác liên quan đi qua cùng cơ chế mapper và ranh giới giao dịch thống nhất.

## 7. Cache cấp hai có thể là một đường đọc khác

Cache cấp hai, nếu được cấu hình, gắn với namespace/result caching của MyBatis, không phải một bộ theo dõi mọi bảng trong cơ sở dữ liệu.

Với cấu hình thông thường, lệnh ghi có thiết lập flush cache mặc định và truy vấn cùng cache được xử lý theo cơ chế giao dịch cache của MyBatis. Tuy nhiên, cần kiểm tra nếu:

- Lệnh ghi bị cấu hình không flush cache liên quan.
- Đọc và ghi nằm ở hai namespace có cache riêng dù cùng truy cập bảng `product`.
- Dữ liệu được thay đổi bởi JDBC trực tiếp hoặc ứng dụng khác.
- Một cache tùy chỉnh có chính sách riêng.

Ví dụ `ProductWriteMapper` cập nhật bảng không có nghĩa mọi cache của `ProductReadMapper` tự được invalidation theo tên bảng. Nếu hai mapper cần chia sẻ cùng cơ chế cache, phải thiết kế cấu hình phù hợp, chẳng hạn một cache dùng chung được tham chiếu đúng, hoặc không dùng cache kết quả ở đường yêu cầu đọc ngay dữ liệu mới.

Đừng sửa một vấn đề cache bằng cách commit sớm. Commit thay đổi ranh giới nguyên tử nhưng không tạo ra một cơ chế invalidation toàn cục cho mọi namespace và mọi hệ thống.

## 8. Các tùy chọn cache có phạm vi khác nhau

| Cơ chế | Tác dụng chính | Không tự giải quyết |
| --- | --- | --- |
| `session.clearCache()` | Xóa local cache của session | Cache cấp hai, snapshot DB, replication lag |
| `useCache = false` trên select | Không dùng cache cấp hai cho query đó theo cơ chế MyBatis | Local cache của session vẫn là cơ chế riêng |
| `localCacheScope = STATEMENT` | Thu hẹp thời gian giữ local cache qua các statement | Cache cấp hai và nhất quán transaction |
| Tắt `cacheEnabled` | Tắt cơ chế cache cấp hai tương ứng của cấu hình | Không đồng nghĩa không còn local cache |
| Commit | Kết thúc giao dịch hiện tại theo cơ chế quản lý | Không là cách thay thế cho chính sách cache đúng |

Khi cần kiểm tra một SELECT có thực sự xuống cơ sở dữ liệu, phải xem cả local cache lẫn cache cấp hai. Xóa một lớp rồi vẫn đọc từ lớp khác có thể làm việc chẩn đoán sai hướng.

Không nên tắt mọi cache toàn hệ thống trước khi biết đường đọc nào đang trả dữ liệu cũ. Xác định scope rồi áp dụng thay đổi phù hợp với hợp đồng nhất quán của truy vấn.

## 9. Batch: đã gọi mapper chưa chắc SQL đã chạy

Với `ExecutorType.BATCH`, lệnh cập nhật có thể còn nằm trong batch chờ thực thi:

```java
try (SqlSession session = factory.openSession(
        org.apache.ibatis.session.ExecutorType.BATCH, false)) {
    try {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        mapper.updatePrice(42L, new BigDecimal("120000"));

        session.flushStatements();
        ProductPrice after = mapper.findPriceById(42L);

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

`flushStatements()` đưa các lệnh chờ tới JDBC, không phải commit. Sau flush, câu đọc trên cùng transaction có thể thấy thay đổi chưa commit của mình.

Một truy vấn thực sự đi xuống `BatchExecutor` cũng có cơ chế flush batch trước khi truy vấn. Tuy vậy, nếu mục đích là kiểm soát chính thời điểm gửi batch và quan sát lỗi, nên dùng flush tường minh thay vì dùng một SELECT không liên quan chỉ để ép thực thi.

Không dùng giá trị `int` trả ngay từ `updatePrice` trong batch như số dòng đã thực thi cuối cùng. Phải đọc kết quả batch theo hợp đồng phù hợp. Nếu cần khóa sinh tự động để đọc lại bản ghi insert, thời điểm khóa được gán cũng cần được kiểm tra cùng cơ chế flush và driver.

## 10. Đọc qua một session mới không phải “làm mới cùng giao dịch”

Mẫu sau không bảo đảm đọc thay đổi chưa commit của session ghi:

```text
Session A: UPDATE, chưa commit
Session B: SELECT lại cùng mã
```

A và B có thể có connection/transaction độc lập. B không tự có quyền quan sát dữ liệu chưa commit của A ở các mức không cho dirty read; nó có thể đọc dữ liệu cũ hoặc chờ khóa.

Tương tự, một method đọc dùng `REQUIRES_NEW` trong Spring tạo ranh giới transaction khác với transaction ngoài đang ghi. Nó không phải một nút “refresh” để thấy phần ghi chưa commit của transaction ngoài, và có thể làm việc đọc chờ chính khóa đang được giao dịch ngoài giữ.

Muốn đọc lại thay đổi để tiếp tục cùng nghiệp vụ, hãy giữ trong cùng phạm vi giao dịch thay vì mở một giao dịch mới chỉ để đọc.

## 11. Read replica và định tuyến đọc/ghi

Một số ứng dụng route lệnh ghi tới primary và lệnh đọc tới replica. Replica có thể chưa nhận được thay đổi mới hoặc không tham gia connection của transaction đang ghi.

Nếu một câu SELECT bị route sang replica trong luồng cần đọc chính phần vừa ghi, việc “cùng service method” không bảo đảm read-your-writes. Đường đọc cần tuân theo chính sách nhất quán và transaction binding của hệ thống, thường giữ trên nguồn dữ liệu đang thực hiện giao dịch đó.

Khi kiểm tra, đối chiếu data source và connection thực sự dùng bởi từng mapper call. Cấu hình tên method là “read” hoặc một annotation tùy chỉnh không tự làm dữ liệu mới có mặt trên nguồn đọc khác.

## 12. Spring: đọc lại trong cùng transaction của service

```java
@org.springframework.transaction.annotation.Transactional
public ProductPrice changePrice(long id, BigDecimal newPrice) {
    if (newPrice == null || newPrice.signum() < 0) {
        throw new IllegalArgumentException("newPrice must be non-negative");
    }
    if (productMapper.updatePrice(id, newPrice) != 1) {
        throw new IllegalStateException("Product was not updated");
    }
    return productMapper.findPriceById(id);
}
```

Đoạn method giả định mapper được inject, transaction manager và `SqlSessionFactory` dùng data source phù hợp, và lời gọi đi qua proxy transaction có hiệu lực.

Câu đọc trong thân method diễn ra trước khi transaction được hoàn tất bởi lớp tích hợp. Không tự `openSession(true)` hoặc mở JDBC connection khác để thực hiện phần đọc đó.

Nếu gọi bất đồng bộ, transaction của luồng hiện tại không tự chuyển sang worker. Nếu method bị gọi nội bộ không qua cơ chế proxy cần thiết, annotation có thể không tạo ranh giới như mong đợi. Chẩn đoán phải dựa vào transaction thực tế, không chỉ sự hiện diện của annotation.

## 13. Giá trị đọc lại có thể khác đầu vào vì cơ sở dữ liệu

Đọc lại hữu ích khi cần dữ liệu do cơ sở dữ liệu quyết định, chẳng hạn:

| Tình huống | Điều cần quan sát |
| --- | --- |
| Insert có khóa sinh tự động | Khóa đã được gán đúng trước khi truy vấn theo khóa |
| Cột có default | Default được áp dụng theo việc bỏ cột hay truyền null |
| Giá có scale cố định | Giá trị sau khi lưu có thể được chuẩn hóa hoặc làm tròn |
| Trigger cập nhật dữ liệu liên quan | Kết quả tùy trigger và thời điểm tác động của cơ sở dữ liệu |
| Cột tính toán | Kết quả phải được SELECT trong projection phù hợp |

Không tìm thấy một giá trị như mong đợi luôn là vấn đề isolation. Có thể câu insert đã truyền null thay vì bỏ cột để dùng default, query thiếu cột, alias sai hoặc mô hình không ánh xạ thuộc tính đó.

Một bản ghi đã đọc lại trước commit vẫn chưa có nghĩa giao dịch chắc chắn sẽ commit thành công. Nếu nghiệp vụ tiếp tục thất bại, giá trị đã nhìn thấy trong bộ nhớ có thể mô tả một trạng thái cuối cùng bị rollback.

## 14. Kiểm thử tự đọc và quan sát từ bên ngoài

Một bộ kiểm thử tích hợp nên dùng dữ liệu gốc đã được chuẩn bị rõ ràng và các session có phạm vi riêng:

1. A đọc giá cũ, A update, A đọc lại trước commit: xác nhận giá mới trên cùng transaction.
2. A rollback, một session mới đọc: xác nhận giá đã lưu vẫn là giá cũ.
3. A update rồi commit, một transaction mới đọc với đường cache/nguồn dữ liệu được kiểm soát: xác nhận giá đã commit.
4. Ghi bằng mapper sau khi đã có local cache: xác nhận không nhận lại snapshot cũ từ trước update.
5. Nếu có nhiều namespace/cache, kiểm tra đường ghi invalidation đúng đường đọc yêu cầu.
6. Nếu dùng batch, kiểm tra thời điểm flush và kết quả đọc sau flush trước commit.
7. Nếu có routing hoặc replica, kiểm tra chính sách read-your-writes thực tế.

Khi muốn quan sát hành vi cơ sở dữ liệu, phải bảo đảm query không chỉ được đáp ứng bởi cache MyBatis. Đồng thời, khi so sánh hai session độc lập, kiểm soát isolation và thời điểm bắt đầu transaction để không nhầm snapshot cũ với lỗi không đọc được phần vừa ghi của chính mình.

## 15. Chẩn đoán khi đọc lại vẫn thấy giá trị cũ

| Câu hỏi | Hướng kiểm tra |
| --- | --- |
| Câu ghi đã thực thi chưa? | Batch đang chờ, số dòng tác động hoặc lỗi bị nuốt |
| Ghi đúng bản ghi chưa? | Khóa, điều kiện tenant, điều kiện phiên bản |
| Đọc cùng transaction/connection chưa? | Session mới, `REQUIRES_NEW`, async hoặc data source khác |
| SELECT có xuống cơ sở dữ liệu không? | Local cache, cache cấp hai, namespace chia tách |
| Có route sang replica không? | Connection thực tế và chính sách định tuyến |
| Đang xem object nào? | Snapshot cũ đã giữ trong biến hay kết quả đọc lại mới |
| Dữ liệu bị biến đổi khi lưu không? | Scale, default, trigger, projection và TypeHandler |

Giữ câu ghi và câu đọc trong cùng ranh giới cần thiết, kiểm soát thời điểm thực thi và phân biệt từng lớp cache. Khi đó, đọc dữ liệu vừa ghi trước commit là một thao tác bình thường của giao dịch, không phải lý do để kết thúc giao dịch sớm.