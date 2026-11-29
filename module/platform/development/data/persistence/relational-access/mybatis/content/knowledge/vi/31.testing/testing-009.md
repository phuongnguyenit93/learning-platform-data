# Kiểm thử số truy vấn để phát hiện N+1 và tải lười ngoài ý muốn

Một mapper trả đúng dữ liệu chưa chắc truy cập database theo cách mong muốn. Danh sách 20 đơn hàng có thể cần một truy vấn, hai truy vấn có kiểm soát hoặc một truy vấn danh sách rồi thêm 20 truy vấn lấy khách hàng. Khi chỉ assert nội dung kết quả, các cách thực hiện đó có thể đều làm test thành công.

Kiểm thử số truy vấn bổ sung một hợp đồng về hành vi truy cập dữ liệu: thao tác nào được phép tải quan hệ, ở thời điểm nào và số truy vấn tăng ra sao khi dữ liệu tăng. Mục tiêu là phát hiện N+1 và tải lười ngoài ý muốn, không phải giảm số truy vấn bằng mọi giá mà bỏ qua tính đúng đắn của kết quả.

## 1. N+1 biểu hiện như thế nào trong MyBatis?

Giả sử một truy vấn lấy N đơn hàng. Mỗi đơn hàng lại dùng một nested select để lấy khách hàng:

```text
SELECT danh sách đơn hàng             -> 1 truy vấn
SELECT khách hàng của đơn hàng 1      -> 1 truy vấn
SELECT khách hàng của đơn hàng 2      -> 1 truy vấn
...
SELECT khách hàng của đơn hàng N      -> 1 truy vấn
```

Nếu mọi đơn hàng trỏ đến khách hàng khác nhau và không có cache hit:

```text
Q(N) = 1 + N
```

Nếu nhiều đơn hàng cùng dùng một khách hàng, cache hoặc cơ chế tái sử dụng kết quả có thể làm số truy vấn phụ gần với số khóa khách hàng khác nhau chưa có trong cache. Vì vậy, dataset chỉ có một khách hàng dùng chung có thể che giấu vấn đề.

Lazy loading không loại bỏ truy vấn phụ. Nó có thể chỉ chuyển thời điểm truy vấn từ lúc mapper trả danh sách sang lúc code gọi getter, serializer duyệt object hoặc một thao tác khác kích hoạt tải.

## 2. Cần định nghĩa “một truy vấn” trước khi đếm

Các tầng quan sát cho kết quả khác nhau:

| Điểm đếm | Điều được quan sát | Giới hạn cần nhớ |
|---|---|---|
| Gọi phương thức mapper | Lời gọi API Java | Không thấy đầy đủ nested select nội bộ |
| `Executor.query` | Hoạt động ở tầng executor | Có thể gồm cache hit; overload và lời gọi nội bộ ảnh hưởng số lần thấy |
| `StatementHandler.prepare` | Chuẩn bị statement | Reuse có thể làm số prepare khác số thực thi |
| `StatementHandler.query`/`queryCursor` | Lời gọi truy vấn ở tầng handler | Phù hợp với luồng MyBatis thông thường, vẫn cần hiểu plugin khác |
| JDBC statement execution | Lệnh qua lớp JDBC được instrument | Cần bọc đúng phương thức và phạm vi datasource |
| Quan sát phía database | Hoạt động database nhìn thấy | Có thể có nhiễu từ connection, health check hoặc client khác |

Bài này dùng bộ đếm tại `StatementHandler` cho kiểm thử MyBatis. Với truy vấn SELECT thông thường và chuỗi plugin không tự bỏ qua hay lặp thực thi, nó phản ánh số lần đi tới đường thực thi truy vấn sau cache.

Nếu cần khẳng định chính xác ở tầng JDBC, dùng một recorder của datasource/JDBC đã được kiểm chứng. Lưu ý MyBatis có thể gọi `PreparedStatement.execute()`, không chỉ `executeQuery()`. Một recorder chỉ đếm phương thức có tên `executeQuery` có thể bỏ sót truy vấn thực tế.

## 3. Đặt cửa sổ đo quanh đúng hành động

Không tính migration, seed fixture hoặc truy vấn dọn dữ liệu vào ngân sách của use case:

```text
Khởi tạo database
Seed dữ liệu
Tạo session và chuẩn bị kiểm thử
        |
        v
    Bắt đầu đo
        |
        v
Lời gọi và truy cập dữ liệu cần kiểm tra
        |
        v
    Kết thúc đo
        |
        v
Assert số truy vấn và kết quả
Dọn fixture
```

Cửa sổ đo cũng phải bao gồm thao tác mà bạn muốn bảo vệ. Nếu mục tiêu là “serialize response không được query thêm”, chỉ đo lời gọi mapper là chưa đủ.

Không dùng một bộ đếm static toàn cục rồi chạy nhiều test song song. Query của test khác có thể làm số đo nhiễu hoặc khiến một test reset bộ đếm khi test khác đang sử dụng.

## 4. Một interceptor đếm phục vụ kiểm thử

Ví dụ dưới đây dùng Java 17 để biểu diễn kết quả đo bằng record. Bộ đếm thuộc phạm vi một thread, từ chối đo lồng nhau và luôn dọn trạng thái khi có exception.

```java
package com.example.mybatis.testing;

import java.sql.Statement;
import java.util.Properties;

import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;
import org.apache.ibatis.session.ResultHandler;

@Intercepts({
    @Signature(
        type = StatementHandler.class,
        method = "query",
        args = {Statement.class, ResultHandler.class}
    ),
    @Signature(
        type = StatementHandler.class,
        method = "queryCursor",
        args = {Statement.class}
    )
})
public final class QueryCounterInterceptor implements Interceptor {

    private final ThreadLocal<Counter> active = new ThreadLocal<>();

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        Counter counter = active.get();
        if (counter != null) {
            counter.count++;
        }
        return invocation.proceed();
    }

    public <T> Measured<T> measure(CheckedSupplier<T> action)
            throws Exception {
        if (active.get() != null) {
            throw new IllegalStateException("nested measurement");
        }

        Counter counter = new Counter();
        active.set(counter);
        try {
            T value = action.get();
            return new Measured<>(value, counter.count);
        } finally {
            active.remove();
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
    }

    @FunctionalInterface
    public interface CheckedSupplier<T> {
        T get() throws Exception;
    }

    public record Measured<T>(T value, int queryCount) {
    }

    private static final class Counter {
        private int count;
    }
}
```

Đăng ký đúng instance này trong configuration của factory dùng để test, trước khi tạo session/executor liên quan:

```java
QueryCounterInterceptor counter = new QueryCounterInterceptor();
configuration.addInterceptor(counter);
```

Bộ đếm ghi nhận lượt gọi được thử ở tầng handler, kể cả khi truy vấn phát sinh lỗi sau đó. Nó không đếm insert/update/delete và không đo số bản tin trên đường truyền của driver.

Không dùng ví dụ này để đếm tác vụ chạy sang thread khác: `ThreadLocal` không tự đi theo executor bất đồng bộ. Với use case nhiều thread, cần một thiết kế correlation và recorder thread-safe phù hợp, không dùng một số đếm chia sẻ không phân biệt request.

## 5. Dataset phải đủ để làm lộ truy vấn phụ

Tạo ít nhất ba đơn hàng và ba khách hàng khác nhau trong cùng tenant:

```text
Order 101 -> Customer 201
Order 102 -> Customer 202
Order 103 -> Customer 203
```

Mỗi khách hàng có tên riêng để test xác nhận dữ liệu quan hệ đã thực sự được đọc. Dữ liệu fixture do test sở hữu và được seed trước cửa sổ đo.

Không dùng:

```text
Order 101 -> Customer 201
Order 102 -> Customer 201
Order 103 -> Customer 201
```

làm dataset duy nhất cho N+1, vì các khóa lặp có thể được cache. Dataset khóa lặp vẫn hữu ích như một tình huống bổ sung về cache, nhưng không thay thế tập khóa khác nhau.

Luôn assert số đơn hàng và danh tính dự kiến. Một test trả danh sách rỗng có thể đạt ngân sách query rất thấp nhưng không thực hiện đúng use case.

## 6. Ví dụ nested select tải lười

Giả sử `OrderRow` có các property `id`, `tenantId`, `orderCode` và `customer`; `CustomerRow` có `id`, `displayName`. Các lớp có getter/setter hoặc cấu hình ánh xạ phù hợp.

```xml
<resultMap id="customerMap"
           type="com.example.order.persistence.CustomerRow">
    <id column="id" property="id"/>
    <result column="display_name" property="displayName"/>
</resultMap>

<resultMap id="orderWithLazyCustomerMap"
           type="com.example.order.persistence.OrderRow">
    <id column="order_id" property="id"/>
    <result column="tenant_id" property="tenantId"/>
    <result column="order_code" property="orderCode"/>
    <association property="customer"
                 column="{tenantId=tenant_id,id=customer_id}"
                 select="findCustomerById"
                 fetchType="lazy"/>
</resultMap>

<select id="findOrders" resultMap="orderWithLazyCustomerMap">
    SELECT id AS order_id,
           tenant_id,
           order_code,
           customer_id
    FROM purchase_order
    WHERE tenant_id = #{tenantId}
    ORDER BY id
</select>

<select id="findCustomerById"
        parameterType="map"
        resultMap="customerMap">
    SELECT id, display_name
    FROM customer
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
</select>
```

Composite column truyền cả tenant và ID cho nested select. Các statement nằm trong namespace mapper phù hợp; phương thức `findOrders` nhận tên tham số `@Param("tenantId")`.

Fixture cần dùng cấu hình lazy loading và proxy backend của dự án. Khi đo hành vi tải từng thuộc tính, cấu hình `aggressiveLazyLoading` cùng danh sách `lazyLoadTriggerMethods` phải được xác định rõ. Không giả định mọi getter hoặc `toString()` có cùng tác động ở mọi cấu hình.

## 7. Đo riêng lúc đọc danh sách và lúc truy cập quan hệ

Với cấu hình tải lười như mục tiêu của ví dụ, session mới và ba khách hàng khác nhau:

```java
try (SqlSession session = factory.openSession(false)) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);

    var roots = counter.measure(() -> mapper.findOrders(10L));

    assertEquals(1, roots.queryCount());
    assertEquals(3, roots.value().size());

    var names = counter.measure(() -> roots.value().stream()
        .map(order -> order.getCustomer().getDisplayName())
        .toList());

    assertEquals(3, names.queryCount());
    assertEquals(
        List.of("Customer A", "Customer B", "Customer C"),
        names.value()
    );

    var repeated = counter.measure(() -> roots.value().stream()
        .map(order -> order.getCustomer().getDisplayName())
        .toList());

    assertEquals(0, repeated.queryCount());
    session.rollback();
}
```

Ví dụ dùng JUnit assertion, `SqlSession` của MyBatis và `List` của Java. Tên theo thứ tự dựa trên fixture cùng `ORDER BY id` đã xác định.

Kết quả cho thấy một truy vấn gốc và ba truy vấn tải quan hệ. Lần truy cập lặp lại không phát sinh query trong tình huống đã tải đó. Không dùng kết quả 0 của lần truy cập lặp để kết luận kiến trúc không có N+1.

Nếu `fetchType="eager"`, các truy vấn phụ có thể xảy ra ngay trong cửa sổ đầu tiên. Đổi tải lười sang eager không tự đổi chiến lược thành một truy vấn join.

## 8. Kiểm tra serializer và truy cập ngoài tầng lưu trữ

Một use case có thể chỉ trả object từ mapper rồi serializer mới gọi `getCustomer()`. Để bảo vệ ranh giới đó, đo đúng hành động serialize bằng serializer đã cấu hình cho ứng dụng:

```java
var serialized = counter.measure(
    () -> objectMapper.writeValueAsString(orders)
);

assertEquals(0, serialized.queryCount());
```

Kỳ vọng bằng 0 chỉ hợp lý nếu thiết kế yêu cầu dữ liệu đã được tải hoặc đã chuyển sang DTO đầy đủ trước đó. Nếu đang kiểm tra để làm lộ lỗi của object còn lazy, test có thể thấy số lớn hơn 0 và cần sửa cách chuẩn bị response.

Với MyBatis, không nên giả định đóng session luôn làm mọi getter lazy ném lỗi giống một cơ chế ORM khác. Tùy cấu hình và trạng thái loader, MyBatis có thể tìm cách tạo executor để tải sau đó. Vì vậy, test cần quan sát số truy vấn, dữ liệu và vòng đời kết nối thực tế thay vì chỉ chờ một loại exception.

DTO được tạo tường minh trong service giúp quyết định dữ liệu nào cần tải trước khi ra ngoài. Sau đó serialize DTO trong cửa sổ đo để chứng minh không còn truy vấn phụ.

## 9. Join là một hướng sửa, cần assert cả dữ liệu

Có thể thay nested select bằng join:

```sql
SELECT o.id AS order_id,
       o.tenant_id AS tenant_id,
       o.order_code AS order_code,
       c.id AS customer_id,
       c.display_name AS customer_display_name
FROM purchase_order o
JOIN customer c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
WHERE o.tenant_id = ?
ORDER BY o.id
```

Mapping quan hệ dùng lại `customerMap` theo prefix:

```xml
<resultMap id="orderWithCustomerJoinMap"
           type="com.example.order.persistence.OrderRow">
    <id column="order_id" property="id"/>
    <result column="tenant_id" property="tenantId"/>
    <result column="order_code" property="orderCode"/>
    <association property="customer"
                 resultMap="customerMap"
                 columnPrefix="customer_"/>
</resultMap>
```

`customerMap` dùng các cột gốc `id`, `display_name`; prefix khiến nó tìm `customer_id`, `customer_display_name` trong kết quả join.

Test nên đo toàn bộ đọc và duyệt quan hệ:

```java
var measured = counter.measure(() -> {
    List<OrderRow> orders = mapper.findOrdersWithCustomer(10L);
    return orders.stream()
        .map(order -> order.getCustomer().getDisplayName())
        .toList();
});

assertEquals(1, measured.queryCount());
assertEquals(
    List.of("Customer A", "Customer B", "Customer C"),
    measured.value()
);
```

Không chỉ giảm assertion query xuống 1 mà bỏ assertion dữ liệu. Một mapping thiếu quan hệ cũng có thể làm số query thấp hơn nhưng kết quả sai.

Với collection một-nhiều, join có thể nhân dòng và ảnh hưởng phân trang hoặc độ rộng dữ liệu. Khi đó cần một chiến lược phù hợp hơn với use case, không coi join là lời giải duy nhất.

## 10. Tải theo tập là một hướng sửa khác

Một chiến lược thường dùng:

1. Đọc trang đơn hàng.
2. Thu thập tập ID khách hàng khác nhau trong trang.
3. Đọc toàn bộ khách hàng bằng một truy vấn theo tập, có điều kiện tenant.
4. Ghép trong bộ nhớ và tạo DTO.

Với tập không rỗng nằm trong giới hạn một statement:

```text
Q(N) = 2
```

Nếu tập cần chia lô, ngân sách là một truy vấn gốc cộng số lô thực sự cần thiết. Phải tính giới hạn collection và tham số, không chuyển N+1 thành một SQL vô hạn.

Test cần xác nhận:

- ID được loại trùng theo thiết kế.
- Trường hợp danh sách gốc rỗng không thực hiện truy vấn phụ vô ích.
- Mọi đơn hàng nhận đúng khách hàng.
- Dữ liệu tenant khác không bị ghép vào.
- Thứ tự kết quả gốc được giữ theo hợp đồng.

Một ngân sách hai truy vấn có thể hợp lý hơn một join rất rộng. Số truy vấn là một chỉ báo hành vi, không phải thước đo duy nhất của hiệu năng.

## 11. Kiểm tra sự tăng trưởng theo kích thước dữ liệu

Một fixture chỉ có một đơn hàng khó phân biệt một thiết kế tốt với N+1. Có thể chạy các kích thước nhỏ nhưng đủ khác nhau, chẳng hạn N bằng 1, 3 và 10, với các khóa quan hệ khác nhau.

| Chiến lược trong phạm vi ví dụ | Dạng số truy vấn dự kiến |
|---|---|
| Nested select cho từng khách hàng khác nhau | `1 + N` |
| Join một lần | `1` |
| Tải gốc rồi tải một tập khách hàng | `2` khi tập không rỗng và chưa cần chia lô |
| Tải theo tập có chia lô | `1 + số lô` |

Không cần tạo hàng chục nghìn dòng chỉ để phát hiện một xu hướng tuyến tính. Chọn dữ liệu nhỏ, có ý nghĩa và các trường hợp biên theo hợp đồng.

Exact count phù hợp khi chiến lược query là một phần rõ của thiết kế. Một giới hạn trên cũng có thể hữu ích cho use case có một số nhánh hợp lệ, nhưng không nên đặt trần rất cao chỉ để test luôn thành công.

## 12. Cache có thể che hoặc thay đổi kết quả

Trước cửa sổ đo cần xác định trạng thái cache:

- Session có mới không?
- Query đã từng được chạy trong session chưa?
- Mapper có cache cấp hai không?
- Fixture seed và các test trước có thể làm nóng cache không?
- Cấu hình local cache có giống phạm vi cần kiểm chứng không?

Một test N+1 đầu tiên thường nên dùng dữ liệu và trạng thái cache xác định để làm lộ các truy vấn phụ. Sau đó có thể bổ sung test riêng cho hành vi cache nếu đó là một phần hợp đồng.

Không tắt cache tùy tiện rồi gọi kết quả là hành vi đầy đủ của ứng dụng. Ngược lại, không để cache nóng ngẫu nhiên khiến một thiết kế tải từng dòng trông như không cần truy vấn.

Clear cache cục bộ không tự đồng nghĩa xóa mọi cache cấp hai. Chọn đúng cơ chế hoặc cấu hình fixture theo phạm vi, rồi ghi rõ giả định của số đo.

## 13. Những thao tác nhỏ có thể kích hoạt tải

Khi cấu hình lazy loading cho phép, các thao tác sau có thể truy cập hoặc kích hoạt dữ liệu chưa tải:

- Getter quan hệ.
- Serializer JSON duyệt property.
- `toString()` hoặc log cả object.
- `equals()`/`hashCode()` theo cách proxy và trigger method được cấu hình.
- Debugger tự hiển thị property.
- Assertion hoặc thư viện so sánh sâu duyệt toàn bộ object graph.

Vì vậy, code của recorder không nên gọi `toString()` trên kết quả hay serialize object để ghi sự kiện. Assertion số lượng nên tách khỏi những assertion duyệt quan hệ ngoài ý muốn.

Khi cần kiểm tra serializer, đưa nó chủ động vào cửa sổ đo. Khi chỉ kiểm tra mapper trả root object, đừng vô tình dùng một assertion deep comparison khiến test tự tải toàn bộ quan hệ trước khi đo giai đoạn tiếp theo.

## 14. Cursor và stream phải được tiêu thụ trong phạm vi cần đo

Một phương thức trả cursor có thể chưa đọc toàn bộ dữ liệu tại thời điểm trả về. Nếu use case duyệt cursor rồi truy cập quan hệ, cửa sổ đo cần bao gồm quá trình tiêu thụ và giữ session/connection theo vòng đời phù hợp.

```text
Mở session
    |
Bắt đầu đo
    |
Tạo cursor -> duyệt các dòng cần kiểm tra -> truy cập dữ liệu liên quan
    |
Kết thúc đo
    |
Đóng cursor và session
```

Không trả cursor hoặc stream ra khỏi block đã đóng session rồi coi mọi truy vấn sau đó là ngoài phạm vi trách nhiệm của test. Nếu API thực tế làm như vậy, chính vòng đời đó cần được kiểm thử và thiết kế lại khi không phù hợp.

Bộ đếm trong bài có signature `queryCursor`, nhưng vẫn không thay thế kiểm tra tài nguyên được đóng đúng.

## 15. Tích hợp Spring Boot và nhiều datasource

Nếu mapper được inject từ Spring, interceptor phải thuộc chính `SqlSessionFactory` mà mapper đó sử dụng. Với nhiều datasource/factory, thêm một recorder vào factory khác sẽ tạo số 0 không có ý nghĩa.

Cũng cần xác định transaction của test có làm session hoặc cache được tái sử dụng lâu hơn use case thật không. Một outer transaction của framework có thể thay đổi phạm vi quan sát.

Với bất đồng bộ hoặc nhiều thread, mẫu `ThreadLocal` đơn giản không ghi nhận công việc chạy ngoài thread đo. Cần một recorder có correlation rõ theo use case hoặc test các luồng trong phạm vi mà bộ đếm chứng minh được. Không đổi sang bộ đếm toàn cục rồi chấp nhận nhiễu từ các test khác.

## 16. Ma trận kiểm thử có thể áp dụng

| Tình huống | Assertion chính |
|---|---|
| Root query chưa duyệt quan hệ | Đúng số truy vấn gốc và số root |
| Duyệt quan hệ lần đầu | Query phụ theo chiến lược đã chọn |
| Duyệt lại dữ liệu đã tải | Không query lại ngoài hợp đồng |
| Serialize DTO hoàn chỉnh | Không phát sinh query |
| Serialize object còn lazy | Phát hiện query ngoài ý muốn theo thiết kế test |
| Nhiều khóa quan hệ khác nhau | Không bị cache khóa lặp che N+1 |
| Một khóa quan hệ dùng chung | Hành vi tái sử dụng/cache đúng phạm vi |
| Danh sách gốc rỗng | Không thực hiện bước tải tập vô ích |
| N tăng | Số query không tăng tuyến tính nếu thiết kế yêu cầu số cố định |
| Cursor/stream | Đo cả tiêu thụ và đóng tài nguyên đúng |
| Nhiều factory | Recorder gắn đúng đường truy cập |

## 17. Những cách đo dễ làm test xanh giả

- Đếm số lần gọi mapper gốc và bỏ qua nested select.
- Chỉ đếm `prepare`, bỏ sót statement được reuse.
- Chỉ đếm JDBC `executeQuery` dù đường thực thi dùng `execute`.
- Để fixture rỗng rồi assert query count thấp.
- Dùng một khách hàng chung cho toàn bộ dữ liệu và không kiểm tra tập khóa khác nhau.
- Bắt đầu đo sau khi assertion đã kích hoạt lazy loading.
- Đóng cửa sổ đo trước khi serializer hoặc cursor làm việc.
- Để cache từ test trước quyết định ngẫu nhiên kết quả.
- Dùng bộ đếm của factory khác với mapper.
- Dùng `ThreadLocal` nhưng bỏ qua công việc chạy ở thread khác.

Khi số đếm bất thường, trước hết kiểm tra tầng đo và cửa sổ đo. Không tăng ngân sách query để bỏ qua một sự khác biệt chưa được giải thích.

## 18. Chọn hợp đồng truy vấn cho use case

Một hợp đồng hữu ích có thể là:

```text
Use case: đọc một trang đơn hàng cùng tên khách hàng

Dữ liệu đúng:
- Đủ đơn hàng của tenant theo thứ tự đã xác định.
- Mỗi đơn hàng có đúng tên khách hàng.

Hành vi truy vấn:
- Tối đa hai truy vấn khi tập khách hàng nằm trong một lô.
- Không query khi serialize DTO.
- Trường hợp danh sách rỗng chỉ cần truy vấn gốc.

Giả định đo:
- Session/cache ở trạng thái xác định.
- Toàn bộ use case chạy trên thread được recorder quan sát.
```

Kiểm thử số truy vấn có giá trị khi đi cùng assertion dữ liệu và ranh giới thực thi rõ. Với MyBatis, hãy quan sát cả lúc mapper chạy lẫn lúc quan hệ được sử dụng; đó là cách phân biệt một chiến lược tải có chủ đích với N+1 hoặc tải lười bị đẩy sang thời điểm ứng dụng không mong muốn.