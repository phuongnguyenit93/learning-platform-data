# Ranh giới giao dịch khi chạy MyBatis độc lập

Khi chạy MyBatis độc lập, ứng dụng phải quyết định những statement nào thuộc cùng một đơn vị công việc, khi nào commit, khi nào rollback và khi nào đóng phiên. MyBatis không tự suy ra một giao dịch nghiệp vụ từ việc các lời gọi nằm trong cùng một phương thức Java.

Với `JdbcTransactionFactory`, cách thông thường là mở một `SqlSession` không auto-commit, thực hiện các thao tác cần đi cùng nhau, rồi commit sau khi toàn bộ điều kiện thành công được đáp ứng. Nếu có lỗi, ứng dụng rollback và giải phóng phiên.

Bài học sử dụng tình huống giảm số lượng tồn khả dụng và tạo bản ghi giữ chỗ hàng. Hai thay đổi phải cùng được lưu hoặc cùng bị hủy. Các ví dụ là MyBatis thuần, không sử dụng transaction manager của Spring.

## 1. Ranh giới giao dịch là ranh giới nghiệp vụ

Giả sử nghiệp vụ giữ 4 sản phẩm cho một yêu cầu:

1. Giảm tồn khả dụng của sản phẩm đi 4.
2. Thêm một bản ghi giữ chỗ với số lượng 4.

Nếu chỉ bước 1 được lưu, hàng biến mất khỏi tồn khả dụng nhưng không có thông tin giữ chỗ. Nếu chỉ bước 2 được lưu, hệ thống có giữ chỗ mà chưa trừ tồn tương ứng.

Ranh giới phù hợp là:

```text
bắt đầu đơn vị công việc
  giảm tồn nếu đủ
  tạo bản ghi giữ chỗ
  kiểm tra các kết quả bắt buộc
commit
```

Bất kỳ bước bắt buộc nào thất bại trước khi hoàn thành thì đi theo đường rollback.

```mermaid
sequenceDiagram
    participant S as Service
    participant M as SqlSession/Mapper
    participant D as Database
    S->>M: Mở phiên không auto-commit
    M->>D: UPDATE tồn kho có điều kiện
    D-->>M: Số hàng tác động
    M->>D: INSERT giữ chỗ
    alt Các bước thành công
        S->>M: commit()
        M->>D: COMMIT
    else Không đáp ứng điều kiện hoặc có lỗi
        S->>M: rollback()
        M->>D: ROLLBACK
    end
    S->>M: close()
```

Transaction của cơ sở dữ liệu bảo vệ các thay đổi nằm trong phạm vi được quản lý đó. Nó không tự rollback những tác động đã gửi ra một dịch vụ khác hoặc ghi ra file.

## 2. Cấu hình MyBatis thuần quản lý JDBC transaction

Factory phải sử dụng `Environment` với DataSource và transaction factory phù hợp:

```java
Environment environment = new Environment(
        "application",
        new JdbcTransactionFactory(),
        dataSource);

Configuration configuration = new Configuration(environment);
configuration.addMapper(ReservationMapper.class);

SqlSessionFactory sqlSessionFactory =
        new SqlSessionFactoryBuilder().build(configuration);
```

Các import liên quan:

```java
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;
```

`dataSource` được ứng dụng cấu hình trước. Factory thường sống theo phạm vi ứng dụng, còn session được mở ngắn hạn theo đơn vị công việc.

Nếu sử dụng `ManagedTransactionFactory` hoặc cơ chế transaction của một framework, quyền commit và rollback có thể thuộc coordinator bên ngoài. Không áp dụng nguyên mẫu MyBatis JDBC độc lập mà bỏ qua transaction factory thực tế.

## 3. Session, connection và transaction liên quan thế nào?

| Thành phần | Phạm vi cần hiểu |
| --- | --- |
| `SqlSessionFactory` | Cấu hình dùng lại để tạo phiên |
| `SqlSession` | Trạng thái thực thi, mapper, executor và local cache cho công việc hiện tại |
| Connection | Handle JDBC mà transaction sử dụng để giao tiếp với DB |
| Transaction DB | Phạm vi thay đổi được commit hoặc rollback trên tài nguyên được quản lý |

Một session có thể commit rồi thực hiện statement khác, dẫn tới một giao dịch tiếp theo theo cơ chế JDBC. Vì vậy, session và transaction không phải hai khái niệm luôn có quan hệ một-một tuyệt đối.

Tuy nhiên, dùng một phiên cho một đơn vị công việc rồi đóng là cách tổ chức dễ theo dõi. Không để session sống qua nhiều request hoặc chia sẻ nó giữa nhiều luồng.

Ở đường DataSource, MyBatis có thể chỉ lấy connection khi cần statement hoặc thao tác transaction. Mở object `SqlSession` chưa nhất thiết tương đương việc cơ sở dữ liệu đã bắt đầu một transaction vật lý ngay tại dòng Java đó.

## 4. Auto-commit quyết định khả năng gom nhiều statement

| Cách mở trong MyBatis JDBC thuần | Cách hiểu |
| --- | --- |
| `openSession(false)` | Không auto-commit, ứng dụng hoàn thành đơn vị công việc |
| `openSession(true)` | Statement hoàn thành theo chế độ auto-commit của connection |
| `openSession()` | Thông thường không auto-commit, dùng các mặc định cấu hình |

Nếu hai thao tác phải atomic mà dùng auto-commit, lỗi ở thao tác sau không thể rollback thao tác trước đã commit.

```java
try (SqlSession session = sqlSessionFactory.openSession(true)) {
    // Không dùng cách này cho hai thao tác bắt buộc phải cùng thành công.
}
```

Ghi rõ lựa chọn auto-commit tại điểm mở phiên giúp người đọc thấy ranh giới giao dịch. Không dùng `commit()` như một thao tác trang trí cuối phương thức khi các statement trước đó đã được auto-commit riêng lẻ.

## 5. Schema minh họa

DDL sau sử dụng cú pháp identity như PostgreSQL. Cần đổi phần kiểu dữ liệu hoặc sinh khóa theo dialect mục tiêu.

```sql
CREATE TABLE inventory (
    product_id         BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0)
);

CREATE TABLE stock_reservation (
    id          BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_id  BIGINT NOT NULL REFERENCES inventory(product_id),
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    request_key VARCHAR(64) NOT NULL UNIQUE
);
```

Ràng buộc cơ sở dữ liệu bổ sung cho logic ứng dụng. `request_key` duy nhất giúp nhận diện một yêu cầu đã được ghi; nó chưa tự tạo ra toàn bộ hợp đồng idempotency của API.

Ví dụ nếu client gửi lại cùng một yêu cầu, ứng dụng còn phải quyết định trả bản ghi cũ hay báo xung đột, và xác nhận nội dung yêu cầu có tương thích với bản đã lưu không.

## 6. Mapper cho hai thao tác trong cùng giao dịch

```java
public interface ReservationMapper {
    @Update("""
        UPDATE inventory
        SET available_quantity = available_quantity - #{quantity}
        WHERE product_id = #{productId}
          AND available_quantity >= #{quantity}
        """)
    int decreaseAvailable(
            @Param("productId") Long productId,
            @Param("quantity") int quantity);

    @Insert("""
        INSERT INTO stock_reservation (product_id, quantity, request_key)
        VALUES (#{productId}, #{quantity}, #{requestKey})
        """)
    @Options(useGeneratedKeys = true, keyProperty = "id", keyColumn = "id")
    int insertReservation(NewReservation reservation);
}
```

Các annotation thuộc `org.apache.ibatis.annotations`. Ví dụ sử dụng Java 17 text block.

Điều kiện tồn kho được đặt ngay trong UPDATE. Không chỉ SELECT số tồn ở Java rồi UPDATE theo giá trị cũ, vì dữ liệu có thể thay đổi giữa hai statement.

Nếu UPDATE không có hàng phù hợp, có thể là sản phẩm không tồn tại hoặc tồn không đủ. Một giá trị đếm bằng 0 không tự phân biệt hai nguyên nhân đó.

Command cho INSERT:

```java
public class NewReservation {
    private Long id;
    private final Long productId;
    private final int quantity;
    private final String requestKey;

    public NewReservation(Long productId, int quantity, String requestKey) {
        this.productId = productId;
        this.quantity = quantity;
        this.requestKey = requestKey;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getProductId() {
        return productId;
    }

    public int getQuantity() {
        return quantity;
    }

    public String getRequestKey() {
        return requestKey;
    }
}
```

`id` có setter để nhận generated key. Nó có thể được gán trước commit và vẫn giữ giá trị sau rollback, nên không dùng riêng thuộc tính này để kết luận giao dịch đã lưu thành công.

## 7. Đặt ranh giới tại phương thức nghiệp vụ

```java
import java.util.Objects;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

public Long reserve(Long productId, int quantity, String requestKey) {
    Objects.requireNonNull(productId, "productId");
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    if (requestKey == null || requestKey.isBlank() || requestKey.length() > 64) {
        throw new IllegalArgumentException("Invalid requestKey");
    }

    NewReservation reservation =
            new NewReservation(productId, quantity, requestKey);

    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.SIMPLE, false)) {
        try {
            ReservationMapper mapper = session.getMapper(ReservationMapper.class);

            int decreased = mapper.decreaseAvailable(productId, quantity);
            if (decreased != 1) {
                throw new IllegalStateException(
                        "Product is missing or available quantity is insufficient");
            }

            int inserted = mapper.insertReservation(reservation);
            if (inserted != 1 || reservation.getId() == null) {
                throw new IllegalStateException("Reservation was not inserted");
            }

            session.commit();
            return reservation.getId();
        } catch (RuntimeException | Error failure) {
            try {
                session.rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
```

Các lựa chọn đáng chú ý:

- Kiểm tra dữ liệu không cần DB trước khi giữ connection và khóa lâu hơn cần thiết.
- Dùng cùng một mapper của cùng session cho cả hai thao tác.
- Chọn SIMPLE tường minh vì code cần số hàng thực thi ngay; BATCH có hợp đồng khác.
- Commit sau khi toàn bộ điều kiện thành công được đáp ứng.
- Có đường rollback cho lỗi và giữ lỗi rollback dưới dạng suppressed thay vì làm mất nguyên nhân ban đầu.
- Resource được đóng dù có lỗi.

Nếu nghiệp vụ có checked exception từ các bước khác, phải đưa chúng vào chiến lược rollback phù hợp. Không xem `catch (RuntimeException)` là một quy tắc bao quát mọi loại thất bại trong mọi phương thức.

## 8. Không mở session riêng bên trong từng repository rồi commit sớm

Một thiết kế có vấn đề:

```text
service.reserve
  inventoryRepository.decrease
    mở session A
    UPDATE
    commit A
    đóng A

  reservationRepository.insert
    mở session B
    INSERT bị lỗi
    rollback B
```

Rollback B không hoàn tác commit của A. Hai repository có thể nhìn rất gọn khi đọc riêng, nhưng không còn cùng đơn vị công việc.

Trong MyBatis độc lập, có thể điều phối bằng một session ở tầng nghiệp vụ rồi lấy các mapper cần thiết từ session đó. Nếu các repository wrapper cần tham gia, thiết kế rõ cách chúng nhận hoặc sử dụng cùng phạm vi làm việc, thay vì tự mở và commit bất chấp caller.

Hai session lấy từ cùng một factory hoặc cùng DataSource không tự có nghĩa cùng transaction JDBC. Với local transaction thông thường, ranh giới phải được giữ trên cùng tài nguyên được quản lý theo đúng cơ chế.

Không dùng biến static chứa session để giải quyết việc chia sẻ phạm vi. Một session không an toàn để dùng chung giữa nhiều luồng hoặc nhiều nghiệp vụ độc lập.

## 9. Commit, rollback, close và flush là các thao tác khác nhau

| Thao tác | Ý nghĩa cần giữ rõ |
| --- | --- |
| `commit()` | Hoàn thành các thay đổi theo cơ chế transaction của session khi cần |
| `rollback()` | Yêu cầu hủy thay đổi chưa commit theo transaction đang quản lý |
| `close()` | Kết thúc session và giải phóng tài nguyên theo cấu hình |
| `flushStatements()` | Thực thi các statement batch đang chờ và lấy kết quả batch |
| `clearCache()` | Xóa local cache, không hoàn thành transaction |

Đóng session chưa commit trong MyBatis JDBC có cơ chế xử lý các thay đổi chưa hoàn thành, nhưng không nên dùng close như lời tuyên bố thành công hoặc thất bại của nghiệp vụ. Code rõ ràng nên chủ động commit hoặc rollback theo hợp đồng.

Nếu trộn raw JDBC với MyBatis, thay đổi có thể không được MyBatis đánh dấu dirty như các statement ghi của nó. Các biến thể `commit(true)` và `rollback(true)` tồn tại cho các trường hợp force phù hợp; chỉ sử dụng khi đã hiểu ai đang điều phối transaction.

Không áp dụng commit thủ công này lên session do Spring quản lý. Bài học đang nói về MyBatis JDBC độc lập.

## 10. Batch không thay đổi yêu cầu atomicity

Với BATCH, thao tác mapper có thể chỉ đưa statement vào hàng chờ. Giá trị đếm ngay không thể được kiểm tra như `decreased == 1` trong ví dụ SIMPLE.

Nếu dùng batch cho một công việc khác:

1. Xếp các statement theo thiết kế.
2. Flush tại thời điểm thích hợp để nhận kết quả hoặc phát hiện lỗi.
3. Kiểm tra kết quả JDBC, kể cả các mã không có số đếm cụ thể.
4. Commit sau khi toàn bộ phần bắt buộc thành công.

Flush không phải commit. Một batch đã gửi đi vẫn có thể rollback nếu nó nằm trong transaction chưa commit và tài nguyên hỗ trợ semantics đó.

Nếu chia công việc thành nhiều lô rồi commit từng lô, ranh giới atomicity cũng bị chia nhỏ. Đó có thể là lựa chọn đúng cho import lớn, nhưng không còn là một giao dịch cho toàn bộ file. Cần thiết kế khả năng tiếp tục, phát hiện phần đã xử lý và xử lý lỗi theo ranh giới mới.

## 11. Isolation và xử lý đồng thời vẫn cần thiết kế riêng

Transaction giúp gom thay đổi, nhưng không tự loại mọi race condition.

Trong ví dụ tồn kho, UPDATE gộp phép kiểm tra với phép trừ vào cùng một statement. Khi nhiều transaction tranh cùng hàng, một số yêu cầu có thể không cập nhật được hoặc gặp lỗi đồng thời theo hệ quản trị và isolation, thay vì tất cả đều thành công vượt lượng hàng có sẵn.

Các nghiệp vụ khác có thể cần optimistic locking, khóa dòng hoặc mức cô lập khác. Chọn dựa trên invariant cần bảo vệ, không tăng isolation chỉ vì muốn “an toàn hơn” mà không hiểu chi phí khóa hoặc retry.

MyBatis có overload mở session theo isolation, chẳng hạn:

```java
sqlSessionFactory.openSession(
        ExecutorType.SIMPLE,
        TransactionIsolationLevel.READ_COMMITTED);
```

Mức cô lập phải được driver và cơ sở dữ liệu hỗ trợ. Nó không làm các lời gọi ở session khác tự nhập vào cùng transaction.

Giữ transaction ngắn giúp giảm thời gian giữ khóa và connection. Chuẩn bị dữ liệu hoặc thực hiện xử lý CPU lớn ở ngoài phạm vi giữ khóa khi điều đó không làm mất các kiểm tra bắt buộc về dữ liệu hiện tại.

## 12. Lỗi tại commit có thể có kết quả chưa xác định với caller

Một statement lỗi trước commit thường có đường rollback rõ ràng. Nhưng nếu kết nối gặp vấn đề đúng lúc commit, caller có thể không biết DB đã commit rồi hay chưa.

Việc gọi rollback trong khối catch là một nỗ lực hoàn tất và dọn dẹp, không chứng minh chắc chắn rằng DB chưa commit. Không thể rollback một giao dịch đã được commit thành công ở phía server.

Vì vậy, với nghiệp vụ có retry, cần có khóa yêu cầu hoặc một cơ chế đối chiếu kết quả. Trong ví dụ, `request_key` là dữ liệu hữu ích để kiểm tra một yêu cầu đã được lưu hay chưa, nhưng ứng dụng phải thực hiện quy tắc đó một cách đầy đủ.

Không retry mù mọi exception trên cùng object hoặc cùng transaction đã thất bại. Có thể cần mở đơn vị công việc mới, kiểm tra trạng thái và chỉ lặp lại các bước phù hợp. Các lỗi như không đủ tồn kho, trùng yêu cầu và lỗi đồng thời không nhất thiết có cùng chính sách retry.

## 13. Transaction DB không bao phủ tác động bên ngoài

Nếu trong transaction vừa cập nhật DB vừa gọi một dịch vụ gửi thông báo, rollback DB không tự thu hồi thông báo đã gửi.

Tương tự, commit trên một DataSource không tự commit nguyên tử với một DataSource khác. MyBatis local JDBC transaction không phải một cơ chế distributed transaction chỉ vì cùng service Java điều phối hai lời gọi.

Khi có yêu cầu liên quan tới thông báo hoặc hệ thống ngoài, cần thiết kế riêng thời điểm phát sinh tác động và khả năng xử lý lặp. Một phương án có thể là lưu sự kiện cần phát trong cùng giao dịch rồi xử lý sau, tùy kiến trúc của ứng dụng.

Không kéo dài transaction chỉ để chờ mạng bên ngoài nếu điều đó không thuộc một thiết kế điều phối có chủ đích.

## 14. Kiểm thử ranh giới giao dịch bằng dữ liệu thật

Một tập dữ liệu kiểm thử có thể bắt đầu với sản phẩm có tồn khả dụng 10.

| Trường hợp | Kỳ vọng |
| --- | --- |
| Giữ 4 thành công | Tồn còn 6 và có một reservation số lượng 4 |
| Không đủ tồn | Tồn không đổi, không có reservation mới |
| INSERT lỗi sau khi đã giảm tồn | Phép giảm tồn được rollback |
| Trùng request key | Không giữ lại một lần giảm tồn ngoài hợp đồng |
| Lỗi nghiệp vụ trước commit | Tất cả thay đổi trong đơn vị công việc bị hủy |
| Hai request tranh tồn | Không có tổng số giữ chỗ vượt invariant; xử lý đúng lỗi hoặc kết quả thất bại |
| Batch nếu được sử dụng | Lỗi tại flush vẫn giữ ranh giới commit đã thiết kế |
| Commit có lỗi kết nối | Luồng xử lý không giả định chắc chắn kết quả, có cách đối chiếu yêu cầu |

Để kiểm tra commit, đọc dữ liệu từ một connection hoặc transaction quan sát phù hợp sau khi đơn vị công việc đã kết thúc. Đọc ngay bằng chính session đang ghi chưa commit chỉ chứng minh trạng thái bên trong transaction đó.

Để kiểm tra rollback bước thứ hai, có thể tạo một lỗi ràng buộc có chủ đích ở INSERT, rồi xác nhận tồn kho từ bên ngoài không bị giảm. Không chỉ mock mapper thứ hai ném lỗi nếu mục tiêu là chứng minh JDBC transaction thật hoạt động.

Không khẳng định ID reservation phải liên tiếp sau rollback. Cơ chế sequence hoặc identity có thể tiêu thụ giá trị dù bản ghi cuối cùng không được commit.

## 15. Những điểm cần nhớ

Khi MyBatis chạy độc lập với JDBC transaction, đặt ranh giới ở đơn vị công việc nghiệp vụ, giữ các statement bắt buộc trong cùng session phù hợp và tắt auto-commit khi cần gom chúng.

Commit chỉ sau khi các điều kiện thành công được đáp ứng; rollback trên đường thất bại và luôn giải phóng phiên. Phân biệt flush với commit, không commit sớm trong repository con và không xem lỗi commit là bằng chứng chắc chắn dữ liệu chưa được lưu. Các quyết định đó tạo nên hợp đồng giao dịch, còn MyBatis là công cụ thực thi hợp đồng ấy trên tài nguyên được cấu hình.