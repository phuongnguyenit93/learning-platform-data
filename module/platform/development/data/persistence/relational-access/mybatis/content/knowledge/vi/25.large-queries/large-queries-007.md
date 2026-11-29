# Dùng ResultHandler để xử lý kết quả theo nhu cầu

`ResultHandler` cho phép application code xử lý kết quả trong lúc MyBatis đang đọc và ánh xạ `ResultSet`, thay vì yêu cầu MyBatis tạo một `List` đầy đủ rồi mới bắt đầu xử lý. Nó phù hợp với các tác vụ như xuất dữ liệu, tổng hợp hoặc chuyển từng bản ghi sang một thành phần tiêu thụ có giới hạn bộ nhớ.

Tuy nhiên, có callback không đồng nghĩa toàn bộ truy vấn đã trở thành streaming ở mọi tầng. Driver JDBC có thể buffer dữ liệu; result map có thể giữ object graph; chính handler cũng có thể tích lũy kết quả. Cần thiết kế cả đường đọc, cách xử lý và vòng đời tài nguyên.

## 1. Hợp đồng của ResultHandler và ResultContext

API cốt lõi:

```java
public interface ResultHandler<T> {
    void handleResult(ResultContext<? extends T> context);
}
```

`ResultContext` cung cấp:

| Phương thức | Ý nghĩa |
|---|---|
| `getResultObject()` | Đối tượng kết quả đang được cung cấp cho callback |
| `getResultCount()` | Số kết quả đã đi đến vị trí callback hiện tại; lần đầu là 1 |
| `stop()` | Yêu cầu MyBatis dừng xử lý thêm kết quả |
| `isStopped()` | Cho biết đã có yêu cầu dừng hay chưa |

Trong cách dùng thông thường, callback chạy đồng bộ trên luồng đang thực thi mapper. Phương thức mapper chỉ trả về sau khi MyBatis xử lý xong, bị dừng hoặc gặp lỗi.

`ResultHandler` không tự tạo một worker nền và không tự chuyển giao dịch sang luồng khác.

## 2. Mapper trả void và nhận handler

Ví dụ quét các sản phẩm đang hoạt động:

```java
package com.example.catalog.persistence;

import com.example.catalog.model.ProductRow;
import org.apache.ibatis.session.ResultHandler;

public interface ProductMapper {
    void scanActive(ResultHandler<ProductRow> handler);
}
```

DTO đơn giản:

```java
package com.example.catalog.model;

public class ProductRow {
    private Long id;
    private String name;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
```

XML:

```xml
<mapper namespace="com.example.catalog.persistence.ProductMapper">
    <resultMap id="productRowMap"
               type="com.example.catalog.model.ProductRow">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
    </resultMap>

    <select id="scanActive"
            resultMap="productRowMap"
            resultSetType="FORWARD_ONLY"
            fetchSize="500"
            useCache="false">
        SELECT id, name
        FROM product
        WHERE active = TRUE
        ORDER BY id ASC
    </select>
</mapper>
```

SQL dùng điều kiện boolean theo kiểu PostgreSQL; cần điều chỉnh nếu schema hoặc hệ quản trị dùng cách biểu diễn khác. Số fetch size 500 chỉ là gợi ý minh họa.

`ResultHandler` là tham số đặc biệt mà MyBatis nhận diện. Nó không phải giá trị để bind bằng `#{handler}` trong SQL. Nếu cần bộ lọc, khai báo thêm tham số nghiệp vụ với `@Param` như các mapper thông thường.

## 3. Vì sao phải chỉ rõ kiểu kết quả?

Phương thức `scanActive` trả `void`, nên MyBatis không thể suy ra kiểu kết quả từ một `List<ProductRow>` trả về. XML phải có `resultMap` hoặc `resultType` phù hợp.

Với annotation, cần biểu đạt kiểu hoặc result map rõ ràng, ví dụ:

```java
@org.apache.ibatis.annotations.Select("""
    SELECT id, name
    FROM product
    WHERE active = TRUE
    ORDER BY id ASC
    """)
@org.apache.ibatis.annotations.ResultType(ProductRow.class)
@org.apache.ibatis.annotations.Options(
    resultSetType = org.apache.ibatis.mapping.ResultSetType.FORWARD_ONLY,
    fetchSize = 500,
    useCache = false
)
void scanActive(org.apache.ibatis.session.ResultHandler<ProductRow> handler);
```

Ví dụ text block yêu cầu mức Java hỗ trợ. `@ResultMap` cũng là lựa chọn khi cần ánh xạ phức tạp đã định nghĩa.

Không coi generic `ResultHandler<ProductRow>` là thay thế cho metadata result mapping của mapped statement. Nếu thiếu metadata cần thiết, mapper void dùng handler có thể bị từ chối khi thực thi.

## 4. Một handler chỉ giữ trạng thái cần thiết

Ví dụ handler chuyển từng bản ghi đến một `Consumer` và đếm số bản ghi đã chuyển thành công:

```java
package com.example.catalog.export;

import java.util.function.Consumer;
import com.example.catalog.model.ProductRow;
import org.apache.ibatis.session.ResultContext;
import org.apache.ibatis.session.ResultHandler;

public class ProductExportHandler implements ResultHandler<ProductRow> {
    private final Consumer<ProductRow> sink;
    private long processed;

    public ProductExportHandler(Consumer<ProductRow> sink) {
        this.sink = java.util.Objects.requireNonNull(sink);
    }

    @Override
    public void handleResult(ResultContext<? extends ProductRow> context) {
        sink.accept(context.getResultObject());
        processed++;
    }

    public long getProcessed() {
        return processed;
    }
}
```

Handler không giữ một list toàn bộ kết quả. Nó chỉ giữ bộ đếm và tham chiếu đến nơi tiêu thụ.

Service Spring:

```java
@org.springframework.stereotype.Service
public class ProductExportService {
    private final ProductMapper mapper;

    public ProductExportService(ProductMapper mapper) {
        this.mapper = mapper;
    }

    @org.springframework.transaction.annotation.Transactional(readOnly = true)
    public long export(java.util.function.Consumer<ProductRow> sink) {
        ProductExportHandler handler = new ProductExportHandler(sink);
        mapper.scanActive(handler);
        return handler.getProcessed();
    }
}
```

Các import được bổ sung theo package dự án. Phương thức cần được gọi qua bean Spring để annotation giao dịch có hiệu lực trong mô hình proxy thông thường.

Mỗi lần export tạo handler riêng vì handler có trạng thái `processed`. Không đăng ký một handler như trên thành singleton dùng chung cho nhiều lượt export mà không thay đổi thiết kế trạng thái.

## 5. Không tạo lại List lớn bên trong callback

Mẫu sau bỏ mất phần lớn lợi ích của handler:

```java
List<ProductRow> all = new java.util.ArrayList<>();
mapper.scanActive(context -> all.add(context.getResultObject()));
```

Ứng dụng vẫn giữ toàn bộ đối tượng trong `all`, chỉ thay nơi tạo danh sách từ MyBatis sang code của mình.

Cũng cần xem nơi tiêu thụ có tích lũy dữ liệu hay không. Một `Consumer` đưa mọi bản ghi vào hàng đợi không giới hạn, hoặc một bộ ghi giữ toàn bộ nội dung trong `StringBuilder`, vẫn có thể làm bộ nhớ tăng theo tổng kết quả.

Để giữ tài nguyên có giới hạn, cần kiểm soát:

- Số bản ghi được handler giữ lại.
- Dung lượng hàng đợi hoặc buffer downstream.
- Kích thước từng đối tượng và dữ liệu lớn trong mỗi dòng.
- Bộ nhớ mà driver và result mapping sử dụng.

Không có `List` lớn ở service chỉ là một phần của bức tranh.

## 6. Xử lý theo lô nhỏ khi nơi tiêu thụ cần batch

Nếu sink nhận từng lô, giữ một buffer có mức tối đa rõ ràng:

```java
List<ProductRow> buffer = new java.util.ArrayList<>(200);

mapper.scanActive(context -> {
    buffer.add(context.getResultObject());
    if (buffer.size() == 200) {
        batchSink.accept(List.copyOf(buffer));
        buffer.clear();
    }
});

if (!buffer.isEmpty()) {
    batchSink.accept(List.copyOf(buffer));
    buffer.clear();
}
```

`batchSink` trong ví dụ có kiểu `Consumer<List<ProductRow>>`. Bản sao list tránh việc sink giữ chính buffer rồi thấy nó bị `clear()`; đây là bản sao collection, không phải bản sao sâu các `ProductRow`.

Nếu sink xử lý bất đồng bộ và giữ nhiều batch, tổng bộ nhớ vẫn có thể tăng. Cần cơ chế giới hạn số batch đang chờ và truyền lỗi từ sink về tác vụ đọc.

Nếu `batchSink.accept` ném exception, phần buffer sau điểm lỗi không được coi là đã xử lý thành công. Hợp đồng tiến độ và chạy lại phải dựa trên lô đã được sink xác nhận, không chỉ số callback đã nhận.

## 7. Dừng sớm bằng ResultContext.stop()

Ví dụ chỉ xử lý tối đa 1.000 kết quả:

```java
mapper.scanActive(context -> {
    ProductRow row = context.getResultObject();
    sink.accept(row);

    if (context.getResultCount() >= 1000) {
        context.stop();
    }
});
```

Dòng thứ 1.000 đã được cung cấp cho callback và xử lý trước khi dừng. MyBatis sẽ không tiếp tục vòng xử lý kết quả như khi chưa có yêu cầu stop.

`stop()` không:

- Thêm LIMIT vào SQL đã gửi.
- Bảo đảm cơ sở dữ liệu chỉ làm việc với 1.000 dòng.
- Rollback giao dịch.
- Hoàn tác file hoặc thông điệp đã được sink tạo.
- Đại diện cho một lỗi nghiệp vụ.

Nếu tác vụ dừng bình thường, phương thức có thể kết thúc bình thường và giao dịch hoàn tất theo chính sách đang có. Nếu cần hủy giao dịch do thất bại, dùng exception hoặc API transaction phù hợp.

Khi biết ngay từ đầu chỉ cần N dòng, giới hạn trong SQL thường biểu đạt mục tiêu tốt hơn việc chỉ dừng ở callback. `stop()` hữu ích khi điều kiện dừng phụ thuộc quá trình xử lý hoặc yêu cầu hủy tác vụ.

## 8. Handler không bảo đảm driver đọc theo dòng

Để giảm bộ nhớ thực sự, driver phải cung cấp kết quả theo cách phù hợp. Các điều kiện có thể liên quan đến:

| Yếu tố | Điều cần xác minh |
|---|---|
| `fetchSize` | Driver có dùng gợi ý này không, ý nghĩa cụ thể là gì? |
| ResultSet type | Có phù hợp với việc duyệt tiến một chiều không? |
| Auto-commit và transaction | Driver có yêu cầu transaction để dùng cursor/fetch theo đợt không? |
| Tham số kết nối | Có chế độ buffer hoặc cursor đặc biệt cần bật không? |
| Kích thước dòng | Một dòng có thể chứa BLOB hoặc nội dung rất lớn không? |

Không có một giá trị fetch size dùng chung bảo đảm streaming cho mọi driver. Cũng không coi `FORWARD_ONLY` tự động đồng nghĩa với không buffer toàn bộ.

Ví dụ, một cấu hình cursor JDBC có thể cần giao dịch đang mở trong suốt quá trình đọc. Giao dịch Spring trong service minh họa giúp quản lý vòng đời, nhưng vẫn phải kiểm tra driver và cơ sở dữ liệu mục tiêu.

Khi đánh giá bộ nhớ, dùng dữ liệu gần thực tế và quan sát cả heap lẫn hành vi fetch, không chỉ số phần tử mà handler giữ.

## 9. Vòng đời tài nguyên bao trùm quá trình callback

Trong lần gọi mapper đồng bộ, statement/result set còn phục vụ quá trình handler chạy. Connection có thể được giữ đến khi session hoặc giao dịch hoàn tất theo cơ chế quản lý đang dùng.

Với Spring, callback phải được tiêu thụ trong ranh giới service đã thiết kế. Không đóng session, template hoặc connection từ bên trong callback.

Nếu sink là một `Writer`, stream hoặc client do bên gọi sở hữu, cần quy định ai đóng nó. MyBatis không tự đóng mọi tài nguyên mà handler tham chiếu.

Một sink chậm có thể kéo dài thời gian giữ connection và transaction. Ví dụ, gọi HTTP chậm cho từng dòng làm tốc độ quét phụ thuộc mạng, trong khi tài nguyên JDBC vẫn được giữ.

Khi không thể giữ một transaction dài, có thể chia tác vụ thành các lô SQL theo khóa/cursor với transaction ngắn hơn. Cách đó cần thiết kế checkpoint và chính sách nhất quán; nó khác với một truy vấn duy nhất có handler chạy liên tục.

## 10. Exception và tác dụng phụ đã thực hiện

`handleResult` không khai báo checked exception trong chữ ký. Nếu thao tác ghi output có thể ném `IOException`, application code cần chuyển đổi theo hợp đồng thích hợp, ví dụ `UncheckedIOException`, rồi để thất bại truyền ra ngoài.

Không bắt lỗi ghi rồi bỏ qua để tác vụ vẫn báo thành công. Điều đó làm số dòng đọc và số dòng thực sự xuất thành công không còn khớp.

Trong transaction Spring, exception runtime truyền ra có thể làm rollback giao dịch JDBC theo quy tắc mặc định. Nhưng rollback không xóa các byte đã ghi vào file, không thu hồi HTTP request và không hoàn tác mọi thông điệp mà sink đã gửi.

Đối với tác vụ có thể chạy lại, cần xác định:

1. Bản ghi/lô nào đã được xử lý thành công.
2. Có thể phát lại mà không tạo trùng hay không.
3. Checkpoint được lưu khi nào.
4. Output dở dang được nhận diện hoặc loại bỏ thế nào.

Một handler chỉ cung cấp cơ chế tiêu thụ kết quả; nó không tự tạo một hệ thống xử lý exactly-once.

## 11. Không giữ ResultContext để xử lý sau

`ResultContext` là ngữ cảnh callback do MyBatis quản lý. Không đưa chính đối tượng context vào một task bất đồng bộ rồi đọc nó sau:

```java
// Không giữ context để dùng sau callback.
executor.submit(() -> process(context.getResultObject()));
```

Ngữ cảnh có thể được tái sử dụng hoặc thay đổi khi MyBatis chuyển sang kết quả tiếp theo. Ngoài ra, transaction của luồng đọc không tự truyền sang task.

Nếu thực sự cần tách xử lý, hãy lấy dữ liệu cần thiết ngay trong callback và chuyển một DTO có quyền sở hữu rõ ràng vào một hàng đợi có giới hạn. Đảm bảo có cơ chế chờ hoàn tất, truyền lỗi, hủy và quản lý việc giữ connection khi hàng đợi đầy.

Việc copy tham chiếu sang biến cục bộ chỉ tránh giữ context; nó không tự tạo bản sao sâu của DTO hoặc giải quyết toàn bộ vấn đề thread safety.

## 12. Tránh truy vấn phụ hoặc ghi dữ liệu tùy tiện trong handler

Một callback như sau có thể tạo N+1:

```java
mapper.scanActive(context -> {
    ProductRow row = context.getResultObject();
    Detail detail = detailMapper.findByProductId(row.getId());
    sink.accept(combine(row, detail));
});
```

Ngoài số SQL tăng, một truy vấn mới trong khi result set đang được đọc có thể không phù hợp với chế độ streaming của driver trên cùng connection. Một số driver/cấu hình không cho thực thi statement khác khi kết quả streaming còn mở, hoặc thay đổi hành vi buffer.

Ghi batch trong callback cũng không nên được coi là an toàn mặc định. Nó có thể gây tương tác với flush, khóa và connection đang phục vụ truy vấn đọc.

Nếu cần dữ liệu bổ sung, cân nhắc projection phù hợp, truy vấn theo nhóm hoặc một quy trình theo lô có ranh giới rõ ràng. Cần đo số truy vấn và kiểm thử trên driver thực tế.

## 13. Nested result map có thể chưa hoàn chỉnh tại callback

Một đối tượng cha có collection con có thể cần nhiều dòng SQL để được dựng đầy đủ. Callback không nên mặc định mỗi lần nhận một đối tượng là mọi association/collection đã hoàn tất trong mọi cấu hình.

MyBatis có kiểm tra an toàn liên quan đến custom handler và nested result mapping. Nếu statement thực sự trả dữ liệu được nhóm đúng theo đối tượng cha, `resultOrdered=true` có thể giúp mô tả điều kiện đó cho cơ chế xử lý. Nhưng thuộc tính này không tự sắp xếp dữ liệu; SQL phải có ORDER BY phù hợp và các nhóm cha không được xuất hiện rời rạc.

Không tắt kiểm tra an toàn chỉ để bỏ lỗi mà chưa xác minh tính đầy đủ của object graph.

Với export hoặc quét lớn, một DTO phẳng cho mỗi dòng thường dễ kiểm soát hơn nested collection lớn. Nếu cần N đối tượng cha đầy đủ, có thể chia tập cha theo lô rồi lấy dữ liệu con có chủ đích.

## 14. Cache và ResultHandler

Không trông chờ một lời gọi có custom handler sẽ làm nóng hoặc tái sử dụng cache kết quả như một mapper trả `List` thông thường. Cơ chế cache truy vấn phải xét sự hiện diện của handler và không cung cấp cùng hợp đồng tái sử dụng kết quả cho luồng callback.

Đặt `useCache=false` trong statement quét giúp biểu đạt rõ ý định không dùng cache cấp hai cho đường đọc này. Nó không phải cấu hình để driver streaming và cũng không thay thế việc kiểm soát local cache của những truy vấn khác trong cùng session.

Nếu handler thực hiện nhiều truy vấn phụ, các truy vấn đó có thể tạo trạng thái cache riêng và làm bộ nhớ tăng. Đây là thêm một lý do cần giữ đường quét đơn giản.

## 15. So sánh với List và Cursor

| Cách nhận kết quả | Mô hình tiêu thụ | Điểm cần quản lý |
|---|---|---|
| `List<T>` | Nhận một danh sách sau khi truy vấn/ánh xạ hoàn tất | Bộ nhớ theo số kết quả được giữ |
| `ResultHandler<T>` | MyBatis gọi callback đồng bộ trong lúc xử lý | Sink, lỗi callback, thời gian giữ tài nguyên |
| `Cursor<T>` | Bên gọi chủ động lặp và kéo dữ liệu | Vòng đời cursor/session và việc đóng tài nguyên |

`ResultHandler` thuận tiện khi toàn bộ xử lý có thể diễn ra trong một lời gọi service, còn `Cursor` phù hợp khi muốn biểu đạt cách duyệt theo API lặp. Cả hai vẫn phụ thuộc driver và cách mapping để đạt mục tiêu bộ nhớ.

Nếu chỉ cần một trang nhỏ, SQL LIMIT với `List` có giới hạn có thể đơn giản hơn. Handler không phải lựa chọn bắt buộc cho mọi truy vấn danh sách.

## 16. Kiểm thử đúng điều mà handler cần bảo đảm

Một bộ kiểm thử nên bao gồm:

- Mỗi bản ghi phẳng được xử lý đúng một lần theo thứ tự SQL đã định nghĩa.
- `getResultCount()` và bộ đếm thành công được hiểu đúng.
- `stop()` dừng sau điều kiện mong muốn, không được hiểu là rollback.
- Exception từ sink được truyền ra và tác vụ không báo thành công giả.
- Buffer hoặc hàng đợi không tăng không giới hạn.
- Driver không buffer toàn bộ ngoài dự kiến với dữ liệu gần thực tế.
- Tài nguyên được giải phóng khi kết thúc, dừng sớm hoặc gặp lỗi.
- Nested mapping, nếu có, trả object graph đầy đủ theo hợp đồng.

Không chỉ mock mapper rồi gọi callback thủ công để kết luận đã streaming. Unit test có thể kiểm tra logic buffer hoặc sink, nhưng khả năng fetch và vòng đời JDBC cần kiểm thử tích hợp.

Một thiết kế ResultHandler tốt giữ việc xử lý gần với lúc dữ liệu được đọc, không giữ lại phần dữ liệu đã dùng xong và có hợp đồng rõ ràng khi dừng hoặc lỗi. Khi kết hợp điều đó với SQL phù hợp, driver được kiểm chứng và transaction có giới hạn hợp lý, handler mới giúp xử lý truy vấn lớn một cách có thể dự đoán.