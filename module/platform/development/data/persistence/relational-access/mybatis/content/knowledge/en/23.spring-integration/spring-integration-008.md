# Phối hợp @Transactional với các lời gọi Mapper

Trong ứng dụng MyBatis tích hợp Spring, mapper thực thi SQL, còn `@Transactional` xác định đơn vị công việc cần commit hoặc rollback cùng nhau. Ranh giới này thường nằm ở service: một thao tác nghiệp vụ có thể gọi nhiều mapper, nhưng chỉ được xem là thành công khi toàn bộ các bước cần thiết đã hoàn tất.

Để phối hợp đúng, không chỉ thêm annotation vào một phương thức. Mapper phải sử dụng hạ tầng MyBatis-Spring, transaction manager phải quản lý đúng datasource và lời gọi service phải đi qua cơ chế áp dụng giao dịch của Spring.

## 1. Từ lời gọi service tới giao dịch JDBC

Luồng phổ biến trong ứng dụng Spring dùng giao dịch khai báo:

```text
Caller
  |
  v
Proxy giao dịch của Spring
  | bắt đầu hoặc tham gia giao dịch
  v
Service có @Transactional
  |
  +--> Mapper A --> SqlSessionTemplate
  |
  +--> Mapper B --> SqlSessionTemplate
  |
  v
Proxy giao dịch
  | commit khi thành công
  | rollback khi có điều kiện rollback
  v
Caller nhận kết quả hoặc ngoại lệ
```

Trong một giao dịch, các mapper dùng cùng `SqlSessionFactory` và được MyBatis-Spring quản lý sẽ sử dụng session phù hợp với giao dịch đó. `SqlSessionTemplate` phối hợp việc lấy session, kết nối và giải phóng tài nguyên với Spring.

Transaction manager quản lý giao dịch JDBC. Đối với một datasource thông thường, có thể dùng `DataSourceTransactionManager`. Datasource mà nó quản lý phải tương ứng với datasource dùng để tạo factory của mapper.

`@Transactional` không tự tìm và gom mọi kết nối do code bất kỳ tự mở. Nếu một nhánh tự tạo datasource khác hoặc dùng session ngoài cơ chế tích hợp, nhánh đó có thể nằm ngoài giao dịch mong muốn.

## 2. Cấu hình hạ tầng tối thiểu

Ví dụ sau giả định Spring đã có bean `DataSource`:

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
        basePackages = "example.persistence.mapper",
        sqlSessionFactoryRef = "sqlSessionFactory")
public class PersistenceConfig {

    @Bean
    public SqlSessionFactoryBean sqlSessionFactory(DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);
        factoryBean.setMapperLocations(
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/mapper/**/*.xml"));
        return factoryBean;
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Các mapper proxy được quét sẽ sử dụng tích hợp session của MyBatis-Spring. Không cần mỗi mapper tự mở và đóng một `SqlSession` trong code nghiệp vụ.

Nếu ứng dụng đã có cấu hình tương đương do Spring Boot hoặc cấu hình khác tạo, hãy dùng lại hạ tầng đó. Tránh tạo thêm factory hoặc transaction manager không cần thiết chỉ vì muốn thêm `@Transactional`.

## 3. Ví dụ nghiệp vụ: giữ hàng và ghi nhận yêu cầu

Một thao tác giữ hàng cần thực hiện hai việc:

1. Giảm lượng hàng khả dụng.
2. Ghi bản ghi giữ hàng.

Nếu bước thứ hai lỗi, bước giảm hàng phải được rollback. Đây là ranh giới giao dịch nghiệp vụ, dù hai câu SQL thuộc hai mapper khác nhau.

### 3.1. Schema minh họa

```sql
CREATE TABLE inventory (
    sku_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL
);

CREATE TABLE stock_reservation (
    reservation_id VARCHAR(64) PRIMARY KEY,
    sku_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    FOREIGN KEY (sku_id) REFERENCES inventory(sku_id)
);
```

Ứng dụng cần chuẩn bị schema bằng migration hoặc cơ chế kiểm thử thích hợp. Ví dụ không bao quát toàn bộ bài toán giữ hàng trong sản xuất, nhưng thể hiện rõ nguyên tắc nhiều lệnh SQL trong một giao dịch.

### 3.2. Hai mapper

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int decreaseAvailable(@Param("skuId") long skuId,
                          @Param("quantity") int quantity);
}
```

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface ReservationMapper {
    int insert(@Param("reservationId") String reservationId,
               @Param("skuId") long skuId,
               @Param("quantity") int quantity);
}
```

`InventoryMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.InventoryMapper">
    <update id="decreaseAvailable">
        UPDATE inventory
        SET available_quantity = available_quantity - #{quantity}
        WHERE sku_id = #{skuId}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

`ReservationMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.ReservationMapper">
    <insert id="insert">
        INSERT INTO stock_reservation(reservation_id, sku_id, quantity)
        VALUES (#{reservationId}, #{skuId}, #{quantity})
    </insert>
</mapper>
```

Điều kiện lượng hàng nằm ngay trong câu `UPDATE` để tránh luồng kiểm tra bằng `SELECT` rồi cập nhật dựa trên giá trị đã có thể thay đổi. `@Transactional` không tự làm mọi thuật toán đọc rồi ghi trở nên an toàn trước cập nhật đồng thời.

### 3.3. Service đặt ranh giới giao dịch

```java
package example.application;

import example.persistence.mapper.InventoryMapper;
import example.persistence.mapper.ReservationMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ReservationService {
    private final InventoryMapper inventoryMapper;
    private final ReservationMapper reservationMapper;

    public ReservationService(InventoryMapper inventoryMapper,
                              ReservationMapper reservationMapper) {
        this.inventoryMapper = inventoryMapper;
        this.reservationMapper = reservationMapper;
    }

    @Transactional
    public void reserve(String reservationId, long skuId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }
        if (reservationId == null || reservationId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã giữ hàng");
        }

        int changedRows = inventoryMapper.decreaseAvailable(skuId, quantity);
        if (changedRows != 1) {
            throw new InsufficientStockException("Không đủ hàng hoặc SKU không tồn tại");
        }

        int insertedRows = reservationMapper.insert(
                reservationId, skuId, quantity);
        if (insertedRows != 1) {
            throw new IllegalStateException("Không ghi được yêu cầu giữ hàng");
        }
    }
}
```

```java
package example.application;

public class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String message) {
        super(message);
    }
}
```

Ví dụ sử dụng executor thông thường, chẳng hạn `SIMPLE` mặc định, để kiểm tra số hàng ngay sau mỗi lời gọi. Nếu chuyển sang `BATCH`, giá trị trả về ngay và thời điểm SQL thực sự thực thi khác đi; phải thiết kế việc kiểm tra kết quả và flush theo chế độ batch, không áp nguyên đoạn kiểm tra này.

Khi service được gọi qua proxy Spring:

- Cả hai bước thành công: giao dịch được commit sau khi phương thức hoàn tất theo đường bình thường.
- Lệnh chèn lỗi do vi phạm khóa chính: ngoại lệ truy cập dữ liệu được truyền ra, giao dịch rollback, lượng hàng được khôi phục ở cơ sở dữ liệu.
- Không đủ hàng: runtime exception làm giao dịch rollback theo quy tắc mặc định.

Lỗi commit cũng có thể xảy ra sau khi phần thân service đã chạy xong. Vì vậy, chỉ khi lời gọi qua proxy kết thúc thành công thì caller mới nhận được kết quả hoàn tất giao dịch theo đường bình thường.

## 4. Nếu không có @Transactional thì chuyện gì xảy ra?

Với mapper đi qua MyBatis-Spring mà không nằm trong giao dịch Spring hiện hành, các thao tác được hạ tầng xử lý riêng và có thể được commit độc lập. Không nên mặc định hai lời gọi mapper liên tiếp trong cùng phương thức Java đã là một giao dịch chung.

Trong ví dụ giữ hàng, có thể xảy ra:

```text
decreaseAvailable -> được xác nhận riêng
insert reservation -> lỗi

Lượng hàng đã giảm nhưng không có bản ghi giữ hàng.
```

Mục đích của `@Transactional` ở service là gom hai bước thành một đơn vị thành công hoặc thất bại theo yêu cầu nghiệp vụ.

Đặt giao dịch riêng cho từng phương thức mapper cũng không thay thế ranh giới service nếu hai lần gọi không được một giao dịch bên ngoài bao phủ. Cần xuất phát từ thao tác nghiệp vụ, không chỉ từ nơi có SQL.

## 5. Quy tắc rollback của ngoại lệ

Theo quy tắc mặc định thường dùng của Spring:

| Kết thúc phương thức | Hành vi giao dịch thông thường |
|---|---|
| Trả về bình thường | Commit nếu giao dịch không bị đánh dấu rollback-only |
| Ném `RuntimeException` | Rollback |
| Ném `Error` | Rollback |
| Ném checked exception | Không tự rollback chỉ vì loại ngoại lệ đó, nếu chưa có quy tắc bổ sung |

Hành vi thực tế còn phụ thuộc quy tắc đã cấu hình và trạng thái giao dịch, chẳng hạn cơ sở dữ liệu đã đánh dấu giao dịch lỗi.

Với checked exception nghiệp vụ:

```java
@Transactional(rollbackFor = ReservationRejectedException.class)
public void reserveWithApproval(...) throws ReservationRejectedException {
    // Các thao tác mapper và kiểm tra nghiệp vụ.
}
```

Dấu `...` ở đây chỉ là phần rút gọn minh họa chữ ký và nội dung, không phải code để biên dịch nguyên trạng. Hãy áp dụng quy tắc rollback cho những loại ngoại lệ có ý nghĩa trong nghiệp vụ của dự án.

Không dùng `noRollbackFor` để cố commit một giao dịch đã ở trạng thái không thể tiếp tục do lỗi cơ sở dữ liệu. Quy tắc annotation không bảo đảm khôi phục khả năng commit của tài nguyên đã lỗi.

## 6. Bắt ngoại lệ có thể thay đổi kết quả giao dịch

Ví dụ dễ gây lỗi:

```java
@Transactional
public boolean reserveQuietly(...) {
    inventoryMapper.decreaseAvailable(...);
    try {
        reservationMapper.insert(...);
        return true;
    } catch (RuntimeException exception) {
        return false;
    }
}
```

Nếu ngoại lệ bị nuốt và giao dịch chưa bị đánh dấu rollback-only bởi thành phần nào khác, proxy có thể thấy phương thức trả về bình thường và đi tới commit. Một số cơ sở dữ liệu hoặc luồng gọi lại làm giao dịch không thể commit, nên cũng không thể dựa vào việc bắt ngoại lệ để dự đoán một kết quả chung.

Cách dễ kiểm soát là truyền ngoại lệ thích hợp ra khỏi ranh giới transactional hoặc chuyển đổi rồi ném một ngoại lệ vẫn kích hoạt rollback. Nếu cần trả một kết quả thay vì ném lỗi, phải chủ động thiết kế cách đánh dấu rollback và ngữ nghĩa kết quả; không chỉ thêm `catch` để che lỗi SQL.

Đặc biệt, tránh ghi log rồi tiếp tục xử lý như đã thành công khi một bước bắt buộc trong giao dịch đã thất bại.

## 7. Propagation giữa các service gọi mapper

### 7.1. REQUIRED: cùng giao dịch

`Propagation.REQUIRED` là lựa chọn mặc định. Nếu bên ngoài đã có giao dịch phù hợp, phương thức được gọi tham gia giao dịch đó; nếu chưa có, Spring tạo giao dịch mới.

```text
ReservationWorkflow.reserveAll()  @Transactional
       |
       +--> InventoryService.change()  @Transactional(REQUIRED)
       |
       +--> ReservationService.save()  @Transactional(REQUIRED)

Các bước tham gia cùng giao dịch hiện hành.
```

Với cấu hình datasource và mapper đúng, việc tách logic thành nhiều service không tự chia nhỏ tính nguyên tử.

### 7.2. Rollback-only và UnexpectedRollbackException

Nếu một service bên trong tham gia cùng giao dịch và thất bại theo quy tắc rollback, giao dịch có thể bị đánh dấu rollback-only. Service bên ngoài bắt ngoại lệ không nhất thiết xóa được trạng thái đó.

```text
Outer bắt đầu giao dịch
  -> Inner REQUIRED qua proxy ném runtime exception
  -> Giao dịch chung bị đánh dấu rollback-only
  -> Outer bắt lỗi và trả về bình thường
  -> Lúc kết thúc, không thể commit như thành công
```

Trong trường hợp này, caller có thể nhận `UnexpectedRollbackException`. Đây là dấu hiệu đường xử lý lỗi bên ngoài không khớp với trạng thái giao dịch bên trong.

Cần chọn lại ranh giới và cách xử lý lỗi theo nghiệp vụ, thay vì chỉ bắt thêm ngoại lệ ở cuối để giấu việc rollback.

### 7.3. REQUIRES_NEW: giao dịch độc lập

`Propagation.REQUIRES_NEW` tạo giao dịch mới, tạm treo giao dịch ngoài theo khả năng của transaction manager. Giao dịch trong có thể commit dù giao dịch ngoài về sau rollback.

Điều này phù hợp với một số yêu cầu độc lập, nhưng không dùng chỉ để làm cho thao tác giữ hàng “chắc chắn lưu”. Nếu bước giảm hàng và bước ghi giữ hàng phải nguyên tử, tách chúng sang hai giao dịch độc lập sẽ phá yêu cầu đó.

Một giao dịch mới cũng có thể cần thêm kết nối trong khi giao dịch ngoài đang giữ kết nối. Nếu dùng nhiều tầng `REQUIRES_NEW` dưới tải cao, cần đánh giá pool và nguy cơ chờ tài nguyên.

### 7.4. NESTED: không mặc định tương đương một giao dịch độc lập

Với transaction manager và JDBC driver hỗ trợ, giao dịch lồng có thể sử dụng savepoint. Rollback về savepoint khác với commit độc lập của `REQUIRES_NEW`.

Cần kiểm tra hỗ trợ thực tế và cách MyBatis session, batch cũng như trạng thái đối tượng Java phối hợp với savepoint. Rollback một phần ở JDBC không mặc định hoàn nguyên mọi đối tượng hoặc cache cục bộ trong bộ nhớ. Nếu không có yêu cầu rollback một phần rõ ràng, không thêm `NESTED` chỉ vì có nhiều lời gọi mapper.

## 8. Proxy và lời gọi nội bộ

Trong cơ chế giao dịch dựa trên proxy thường dùng của Spring, lời gọi cần đi qua proxy để annotation được áp dụng.

Ví dụ:

```java
@Service
public class ReservationFacade {
    public void submit(...) {
        reserve(...); // Lời gọi nội bộ trong cùng đối tượng.
    }

    @Transactional
    public void reserve(...) {
        // Gọi mapper.
    }
}
```

Lời gọi nội bộ thông thường không đi qua proxy. Vì vậy, nếu `submit` được gọi mà không có giao dịch phù hợp bên ngoài, annotation trên `reserve` không tự tạo ranh giới như người viết có thể kỳ vọng.

Hai cách tổ chức phổ biến:

- Đặt `@Transactional` ở phương thức public thực sự là điểm vào nghiệp vụ và được caller gọi qua bean Spring.
- Tách phần transactional sang một bean khác, rồi tiêm bean đó để lời gọi đi qua proxy.

Không tự `new ReservationService(...)` trong code rồi kỳ vọng annotation có tác dụng như bean do Spring quản lý. Cũng cần xét giới hạn của loại proxy đang dùng đối với class và phương thức, thay vì đặt annotation vào bất kỳ vị trí nào rồi cho rằng nó đều được chặn.

## 9. readOnly, isolation và timeout

### 9.1. readOnly

```java
@Transactional(readOnly = true)
public String loadName(long id) {
    return customerMapper.findDisplayNameById(id);
}
```

`readOnly=true` thể hiện ý định giao dịch chỉ đọc và có thể được hạ tầng dùng làm gợi ý tối ưu hoặc áp dụng ở kết nối theo cấu hình. Nó không tự biến các JavaBean nhận từ mapper thành đối tượng bất biến.

Không dùng cờ này như cơ chế duy nhất cấm mọi câu `UPDATE`. Mức thực thi và phản ứng còn phụ thuộc transaction manager, driver và cơ sở dữ liệu.

### 9.2. Isolation

`@Transactional` không tự nâng mức cô lập lên mức mạnh nhất. Mặc định thường theo thiết lập của hệ thống/cơ sở dữ liệu khi tạo giao dịch.

Nếu thuật toán cần bảo vệ khỏi cập nhật mất dữ liệu, cần chọn SQL và cơ chế phù hợp như cập nhật có điều kiện, khóa hoặc kiểm tra phiên bản. Mức cô lập cao hơn cũng có chi phí và có thể cần xử lý xung đột hoặc retry.

Khi phương thức tham gia một giao dịch đã tồn tại, không mặc định việc khai báo một isolation khác sẽ tạo giao dịch độc lập với isolation mới. Cần hiểu propagation và chính sách kiểm tra cấu hình giao dịch của ứng dụng.

### 9.3. Timeout

```java
@Transactional(timeout = 10)
public void reserve(...) {
    // ...
}
```

Giá trị timeout ở annotation giao dịch dùng đơn vị giây. Việc áp dụng tới thao tác JDBC còn phụ thuộc hạ tầng và hỗ trợ của driver. Nó không phải cam kết mọi đoạn xử lý Java hoặc cuộc gọi mạng trong phương thức sẽ bị dừng chính xác sau 10 giây.

Giữ giao dịch ngắn và tránh chờ dịch vụ bên ngoài lâu trong khi đang giữ khóa/kết nối. Nếu phải phối hợp với một hệ thống khác, cần thiết kế quy trình nghiệp vụ phù hợp thay vì chỉ tăng timeout.

## 10. Cache và đối tượng Java trong giao dịch

Nhiều lời gọi mapper trong cùng giao dịch có thể dùng chung session và cache cục bộ. Vì vậy:

- Truy vấn lặp cùng khóa có thể không chạy SQL lần nữa.
- Sửa bean kết quả có thể làm lần đọc lại thấy giá trị trong bộ nhớ.
- Lệnh ghi qua executor có thể làm sạch cache cục bộ.

Rollback hủy các thay đổi SQL chưa commit theo giao dịch, nhưng không chạy ngược mọi setter trên đối tượng Java. ID được điền vào đối tượng bởi cơ chế generated keys cũng không nên được hiểu là bằng chứng bản ghi chắc chắn đã commit.

Cache cấp hai có vòng đời công bố/vô hiệu hóa gắn với giao dịch, nhưng vẫn cần thiết kế namespace và nguồn ghi đúng. `@Transactional` không tự vô hiệu hóa mọi cache liên quan tới cùng một bảng ở mapper hoặc instance khác.

Khi kiểm tra dữ liệu sau rollback, nên đọc lại trong ngữ cảnh độc lập phù hợp, thay vì chỉ nhìn đối tượng Java vẫn đang được giữ trong biến.

## 11. Batch và thời điểm lỗi

Với executor `BATCH`, một lời gọi mapper có thể chỉ thêm thao tác vào batch. SQL hoặc lỗi ràng buộc có thể xuất hiện khi flush hoặc khi giao dịch kết thúc.

Hệ quả:

- Không coi “mapper đã trả về” là bằng chứng mọi SQL đã được cơ sở dữ liệu chấp nhận.
- Không dùng số hàng trả về tức thời như ở executor thông thường nếu đó không phải kết quả cập nhật thực tế.
- Khi commit hoặc flush lỗi, giao dịch cần được xử lý thất bại đúng cách.
- Không trộn các executor type không tương thích trong cùng giao dịch/session rồi kỳ vọng template tự chuyển đổi tùy ý.

Ranh giới service vẫn có thể sử dụng `@Transactional`, nhưng code kiểm tra kết quả và xử lý batch phải được viết theo đặc tính của batch.

## 12. Nhiều datasource và công việc bất đồng bộ

### 12.1. Chọn đúng transaction manager

Nếu có nhiều transaction manager:

```java
@Transactional(transactionManager = "inventoryTransactionManager")
public void reserve(...) {
    // Mapper gắn với datasource tồn kho.
}
```

Mapper cũng phải được liên kết tới factory/template của datasource tương ứng. Chỉ chọn transaction manager bằng tên không tự chuyển mapper sang datasource đó.

Một giao dịch JDBC cục bộ không tự bảo đảm nguyên tử trên hai datasource độc lập. Nếu một thao tác nghiệp vụ ghi nhiều nguồn, cần cơ chế giao dịch nhiều tài nguyên hoặc quy trình nhất quán khác được thiết kế rõ ràng.

### 12.2. Luồng mới không tự thừa hưởng giao dịch JDBC hiện hành

Trong mô hình giao dịch JDBC theo luồng thông thường, tạo `CompletableFuture`, executor task hoặc gọi một luồng khác không tự đưa các lời gọi mapper của luồng đó vào giao dịch đang chạy ở luồng gốc.

Một tác vụ `@Async` có thể cần ranh giới giao dịch riêng trong ngữ cảnh của nó. Giao dịch riêng đó không phải phần commit/rollback tự động của service đã khởi chạy tác vụ.

Tương tự, rollback cơ sở dữ liệu không tự thu hồi email đã gửi hay một yêu cầu HTTP đã được hệ thống ngoài xử lý. Với sự kiện cần phát sau khi dữ liệu đã lưu, hãy xem xét cơ chế sau commit hoặc outbox theo yêu cầu độ tin cậy.

## 13. Kiểm thử tính nguyên tử thật sự

Kiểm thử rollback có ý nghĩa cần làm cho bước sau lỗi sau khi bước trước đã thực hiện SQL. Chỉ ném lỗi ở đầu phương thức chưa chứng minh nhiều mapper đã tham gia cùng giao dịch.

Với ví dụ giữ hàng, chuẩn bị:

- SKU 10 có lượng khả dụng là 10.
- Đã có bản ghi giữ hàng mang ID `existing-reservation`.
- Service và mapper được tạo bởi Spring.
- Dùng executor thông thường như cấu hình trong bài.

Sau đó gọi:

```java
assertThrows(DataAccessException.class, () ->
        reservationService.reserve("existing-reservation", 10L, 3));
```

Bước giảm hàng chạy trước, rồi lệnh chèn vi phạm khóa chính. Sau khi lời gọi kết thúc và giao dịch đã rollback, đọc độc lập bằng `JdbcTemplate` hoặc một giao dịch mới:

```java
Integer quantity = jdbcTemplate.queryForObject(
        "SELECT available_quantity FROM inventory WHERE sku_id = ?",
        Integer.class,
        10L);

assertEquals(10, quantity.intValue());
```

Các assertion là của JUnit Jupiter; `DataAccessException` thuộc Spring và `JdbcTemplate` thuộc Spring JDBC. Kiểm thử cần có dữ liệu được chuẩn bị và kết thúc giao dịch fixture đúng cách.

Không đặt toàn bộ phép thử này vào một giao dịch test rồi mặc định đã kiểm tra ranh giới commit của service. Với propagation `REQUIRED`, service có thể chỉ tham gia giao dịch test đang tồn tại, và Spring Test thường rollback ở cuối. Để kiểm tra chính service mở và kết thúc giao dịch, dùng test không bao ngoài bằng giao dịch hoặc điều khiển các giao dịch thử nghiệm một cách tường minh.

Một ma trận kiểm tra hữu ích:

| Tình huống | Điều cần xác minh |
|---|---|
| Hai mapper đều thành công | Cả giảm tồn và bản ghi giữ hàng được commit |
| Lệnh chèn lỗi sau giảm tồn | Tồn kho không bị giảm sau rollback |
| Checked exception nghiệp vụ | Quy tắc `rollbackFor` đúng với mong muốn |
| Service tự gọi phương thức annotated | Không dựa nhầm vào annotation không đi qua proxy |
| Inner REQUIRED lỗi, outer bắt lỗi | Hành vi rollback-only được xử lý rõ |
| REQUIRES_NEW | Giao dịch trong/ngoài có kết quả độc lập như thiết kế |
| Nhiều datasource | Mapper và transaction manager dùng đúng tài nguyên |
| Batch | Lỗi ở flush/commit vẫn làm toàn bộ đơn vị công việc thất bại |

## 14. Dấu hiệu cấu hình sai

| Biểu hiện | Hướng kiểm tra |
|---|---|
| SQL đầu đã lưu dù bước sau lỗi | Không có giao dịch chung, lời gọi không qua proxy hoặc ngoại lệ bị nuốt |
| Thêm annotation mà không đổi hành vi | Bean có do Spring tạo không; đã bật quản lý giao dịch chưa |
| `@Transactional` ở một phương thức có tác dụng, ở phương thức khác không | Luồng gọi proxy, lời gọi nội bộ và giới hạn kiểu proxy |
| Gặp `UnexpectedRollbackException` ở cuối | Giao dịch chung đã bị đánh dấu rollback-only trước đó |
| Rollback nhưng bean vẫn có giá trị mới | Trạng thái Java không tự hoàn nguyên theo rollback JDBC |
| Chỉ một datasource rollback | Giao dịch đang là giao dịch cục bộ trên tài nguyên đó |
| Lỗi SQL xuất hiện lúc kết thúc service | Kiểm tra batch, flush và lỗi commit |
| Giao dịch giữ kết nối rất lâu | Có xử lý chậm, chờ ngoài hệ thống hoặc ranh giới quá rộng |

Khi chẩn đoán, cần theo dõi ranh giới giao dịch, datasource, session và ngoại lệ thật. Không chỉ đếm số annotation hoặc nhìn thấy SQL trong log rồi kết luận các câu SQL đã cùng một giao dịch.

## 15. Nguyên tắc phối hợp trong service

Đặt `@Transactional` theo một đơn vị nghiệp vụ rõ ràng, để mọi mapper bắt buộc cùng thành công tham gia giao dịch đó. Dùng cùng hạ tầng datasource/session phù hợp, để ngoại lệ biểu đạt đúng thất bại và kiểm tra rollback bằng dữ liệu đọc độc lập.

Khi cần giao dịch độc lập, xử lý batch, nguồn dữ liệu khác hoặc tác vụ bất đồng bộ, hãy thể hiện sự khác biệt đó trong thiết kế. Một annotation giúp khai báo ranh giới, còn SQL, luồng gọi và cách quản lý tài nguyên quyết định ranh giới ấy có đáp ứng đúng nghiệp vụ hay không.