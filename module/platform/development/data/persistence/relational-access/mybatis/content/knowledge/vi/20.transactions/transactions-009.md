# Ảnh hưởng của giao dịch dài tới kết nối và khóa

Một giao dịch có thể chạy các câu SQL rất nhanh nhưng vẫn giữ connection, khóa hoặc snapshot trong nhiều giây vì ứng dụng đang chờ mạng, xử lý CPU hoặc chờ bước tiếp theo. Vì vậy, chỉ tối ưu thời gian từng Mapper chưa đủ để giải quyết việc pool cạn connection hoặc nhiều request bị chặn.

Với MyBatis, cần đo từ lúc tài nguyên được mượn và transaction thật sự hoạt động đến khi commit/rollback cùng giải phóng tài nguyên. Phạm vi `SqlSession` và transaction của Spring phải đủ cho nghiệp vụ cần nguyên tử, nhưng không nên bao trùm các công việc không cần giữ tài nguyên database.

## 1. “Giao dịch dài” không đồng nghĩa “câu SQL chậm”

Một lịch chạy có vấn đề:

```text
0 ms      Bắt đầu nghiệp vụ.
5 ms      UPDATE tồn kho, giữ khóa cần thiết.
10 ms     Gọi API lấy thông tin bổ sung.
5.000 ms  API trả kết quả.
5.010 ms  INSERT đơn hàng.
5.020 ms  COMMIT.
```

Hai statement chỉ mất khoảng vài mili giây, nhưng tài nguyên và khóa sau UPDATE có thể tồn tại trong phần lớn năm giây.

Trong thời gian đó, một transaction khác cập nhật cùng tồn kho có thể phải chờ. Transaction đang chờ cũng có thể giữ connection và các khóa nó đã lấy trước đó, tạo một chuỗi chờ lan sang nhiều request.

Không phải cứ tạo một biến `SqlSession` là connection chắc chắn đã được mượn ngay. Một số đường thực thi trì hoãn cấp connection tới khi cần. Vì thế, thời gian method, thời gian transaction và thời gian mượn connection có liên quan nhưng cần được đo riêng.

## 2. Connection bị giữ lâu làm giảm khả năng phục vụ của pool

Một connection đang tham gia công việc chưa hoàn tất thường không thể đồng thời phục vụ một transaction độc lập khác. Khi các connection đều bị giữ, request mới phải xếp hàng chờ mượn tài nguyên.

Có thể dùng một quan hệ trung bình để hình dung trong trạng thái vận hành ổn định:

```text
Số connection đang được dùng trung bình
    ≈ Lưu lượng công việc mỗi giây × Thời gian giữ connection trung bình
```

Ví dụ minh họa, không phải công thức cấu hình pool cho mọi hệ thống:

| Lưu lượng | Thời gian giữ connection | Nhu cầu đồng thời trung bình xấp xỉ |
|---|---|---|
| 40 công việc/giây | 50 ms | 2 connection |
| 40 công việc/giây | 5 giây | 200 connection |

Lưu lượng không đổi nhưng thời gian giữ tài nguyên tăng một trăm lần làm nhu cầu đồng thời tăng mạnh. Số trung bình còn không mô tả hết các đợt tăng tải và phần đuôi thời gian xử lý.

Tăng kích thước pool có thể giảm chờ ở một thời điểm nhưng không làm biến mất transaction dài. Nó có thể đưa thêm công việc và tranh chấp vào database. Cần nhìn đồng thời năng lực database, số connection đang dùng, số request chờ, thời gian mượn và thời gian trả tài nguyên.

## 3. Khóa có thể tồn tại sau khi statement đã chạy xong

Nhiều khóa bảo vệ ghi hoặc locking read được giữ tới khi transaction kết thúc. Vì vậy, một câu UPDATE hoàn tất không đồng nghĩa transaction khác đã được phép sửa ngay cùng bản ghi.

Ví dụ khái niệm:

```text
T1: UPDATE inventory của SKU-A.
T1: Chờ API ngoài.
T2: UPDATE inventory của SKU-A -> chờ T1.
T3: Chờ mượn connection vì pool đang bận.
```

Đây là khác biệt giữa thời gian chạy statement và thời gian giữ khóa. Phạm vi khóa cụ thể còn phụ thuộc hệ quản trị, isolation, index, điều kiện SQL và loại thao tác.

SELECT thông thường trong một cơ chế MVCC có thể không chặn UPDATE bằng khóa dòng giống locking read, nhưng không nên kết luận “transaction chỉ đọc không có khóa”. Chẳng hạn PostgreSQL vẫn dùng các khóa bảng thích hợp cho SELECT, có thể xung đột với một số thao tác DDL. Xem [tài liệu khóa PostgreSQL](https://www.postgresql.org/docs/current/explicit-locking.html).

## 4. Transaction dài làm cửa sổ tranh chấp lớn hơn

Khi transaction kéo dài, nhiều giao dịch khác có cơ hội chạm vào các tài nguyên nó đang giữ. Hệ quả có thể là:

- Thời gian chờ khóa tăng.
- Nhiều connection bị chiếm bởi các transaction đang chờ.
- Tăng cơ hội tạo vòng chờ và deadlock.
- Lock timeout hoặc request timeout xảy ra trước khi nghiệp vụ hoàn tất.
- Một thay đổi nhỏ gây chậm cho nhiều ca sử dụng khác cùng truy cập tài nguyên nóng.

Không phải mọi chờ khóa là deadlock. Chờ một transaction đang tiến tới commit là blocking; deadlock là một vòng phụ thuộc mà các bên không thể tự tiếp tục theo lịch hiện tại. Cách xử lý và thông tin chẩn đoán cần phân biệt hai tình huống.

Khi nhiều transaction sửa nhiều dòng, một thứ tự truy cập nhất quán và index phù hợp có thể giảm phạm vi tranh chấp. MySQL cũng khuyến nghị giữ transaction ngắn, gom đúng nhóm thay đổi liên quan và sửa các tài nguyên theo thứ tự nhất quán trong [hướng dẫn giảm và xử lý deadlock InnoDB](https://dev.mysql.com/doc/refman/8.4/en/innodb-deadlocks-handling.html).

Không hạ isolation tùy ý chỉ để giảm chờ. Cần giữ đúng điều bất biến nghiệp vụ và kiểm chứng lại các lịch cạnh tranh.

## 5. Với MVCC, snapshot dài còn ảnh hưởng việc dọn phiên bản cũ

Một transaction đọc lâu có thể giữ quyền nhìn thấy các phiên bản dữ liệu cũ. Database cần giữ các phiên bản còn có thể được snapshot đó sử dụng, nên việc dọn dữ liệu chết hoặc lịch sử phiên bản có thể bị trì hoãn theo cơ chế của hệ quản trị.

Dấu hiệu có thể không phải một UPDATE bị chặn ngay. Nó có thể là tăng lượng phiên bản cũ, tăng công việc bảo trì, thêm áp lực lưu trữ hoặc làm các tác vụ dài ảnh hưởng hiệu năng về sau.

Trong PostgreSQL, một session ở trạng thái `idle in transaction` có thể vừa giữ khóa vừa cản việc loại bỏ các tuple cũ còn liên quan. Chờ trong ứng dụng mà không chạy SQL vẫn có chi phí database. Xem [tài liệu timeout và transaction nhàn rỗi của PostgreSQL](https://www.postgresql.org/docs/current/runtime-config-client.html).

Mức độ ảnh hưởng tùy snapshot, database và workload. Không suy luận mọi transaction đọc lâu có cùng loại khóa hoặc cùng mức chi phí như một transaction ghi lâu; cần quan sát tài nguyên thực tế.

## 6. Những cách vô tình kéo dài transaction trong ứng dụng MyBatis

| Mẫu sử dụng | Vì sao kéo dài phạm vi |
|---|---|
| Gọi HTTP sau khi đã ghi dữ liệu | Chờ mạng trong khi connection/khóa vẫn gắn với transaction |
| Đọc file lớn hoặc tạo báo cáo bên trong transaction | Công việc CPU/I/O giữ phạm vi database lâu hơn cần thiết |
| Chờ người dùng xác nhận | Không có giới hạn thời gian hợp lý cho tài nguyên đang giữ |
| Vòng lặp cập nhật hàng triệu dòng trong một transaction | Nhiều công việc, khóa và trạng thái rollback tích lũy |
| Cursor được tiêu thụ rất chậm | Connection/snapshot có thể phải tồn tại theo quá trình đọc |
| Lazy loading trong lúc serialize phản hồi | Truy vấn và vòng đời dữ liệu bị dời ra tầng khó kiểm soát |
| Giữ raw SqlSession trong field dùng chung | Session tồn tại qua các công việc không liên quan |
| Outer method có transaction bao cả job | Các method con dù ngắn vẫn tham gia transaction ngoài dài |

Một transaction không còn statement hoạt động nhưng chưa được commit/rollback vẫn có thể là nguồn vấn đề. Không chỉ tìm “SQL chạy lâu nhất” rồi bỏ qua những session đang chờ phía ứng dụng.

## 7. Tách chuẩn bị bên ngoài và phần ghi cần nguyên tử

Giả sử tạo đơn hàng cần nhãn sản phẩm từ một API tra cứu và cần trừ tồn kho cùng tạo đơn nguyên tử.

Một cấu trúc dễ giữ khóa lâu:

```java
@Transactional
public void createOrder(CreateOrder request) {
    inventory.reserve(request.tenantId(), request.sku(), request.quantity());
    ProductInfo info = catalogClient.fetch(request.sku()); // Có thể chờ mạng lâu.
    orders.insert(request, info.label());
}
```

Đây là đoạn minh họa luồng, giả định các dependency đã được cung cấp. Có thể tổ chức lại thành hai thành phần:

```text
Facade không mở transaction cho toàn bộ thao tác
    -> Kiểm tra đầu vào và lấy thông tin ngoài database.
    -> Gọi một service ghi có transaction ngắn.
        -> Kiểm tra lại điều kiện dữ liệu cần bảo vệ.
        -> Trừ tồn kho bằng SQL có điều kiện.
        -> Tạo đơn hàng.
        -> Hoàn tất transaction.
```

Ví dụ với Java 17:

```java
public record CreateOrder(long orderId, long tenantId, String sku, int quantity) {}
public record ProductInfo(String label) {}
```

```java
public class OrderFacade {
    private final CatalogClient catalogClient;
    private final OrderWriter orderWriter;

    public OrderFacade(CatalogClient catalogClient, OrderWriter orderWriter) {
        this.catalogClient = catalogClient;
        this.orderWriter = orderWriter;
    }

    public void create(CreateOrder request) {
        ProductInfo info = catalogClient.fetch(request.sku());
        orderWriter.create(request, info);
    }
}
```

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWriter {
    private final InventoryMapper inventory;
    private final OrderMapper orders;

    public OrderWriter(InventoryMapper inventory, OrderMapper orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    @Transactional
    public void create(CreateOrder request, ProductInfo info) {
        if (request.orderId() <= 0 || request.tenantId() <= 0
                || request.sku() == null || request.sku().isBlank()
                || request.quantity() <= 0 || info == null) {
            throw new IllegalArgumentException("Yêu cầu không hợp lệ");
        }
        int reserved = inventory.reserve(
                request.tenantId(), request.sku(), request.quantity());
        if (reserved != 1) {
            throw new IllegalStateException("Không thể giữ đủ tồn kho");
        }
        if (orders.insert(request, info.label()) != 1) {
            throw new IllegalStateException("Không thể tạo đơn hàng");
        }
    }
}
```

Các contract `CatalogClient.fetch`, `InventoryMapper.reserve`, `OrderMapper.insert` đại diện cho dependency của ứng dụng. Câu SQL reserve cần tự kiểm tra tồn kho trong phần ghi, chẳng hạn:

```sql
UPDATE inventory
SET available = available - #{quantity}
WHERE tenant_id = #{tenantId}
  AND sku = #{sku}
  AND available >= #{quantity};
```

Ví dụ giả định Mapper được MyBatis-Spring quản lý, transaction manager đúng datasource và executor cho phép kiểm tra số dòng theo cách thực thi thông thường.

Service ghi tách thành bean được gọi qua proxy, thay vì tự gọi một method `@Transactional` trong cùng đối tượng rồi mặc định ranh giới mới đã có hiệu lực. Facade cũng không được nằm trong một outer transaction dài bao trùm cả lần gọi nếu mục tiêu là loại phần chờ mạng khỏi transaction.

Không di chuyển các kiểm tra quan trọng ra ngoài rồi dùng mãi dữ liệu cũ. Sau bước chuẩn bị, phần transaction phải đọc/ghi có điều kiện để bảo vệ dữ liệu hiện tại. Nếu kết quả API ngoài có yêu cầu về độ mới hoặc phiên bản, cần một hợp đồng riêng cho yêu cầu đó.

## 8. Tác dụng phụ ngoài database cần một quy trình khác

Nếu lời gọi ngoài không chỉ đọc thông tin mà còn tạo một hành động, việc đưa nó ra trước hoặc sau transaction đều thay đổi kịch bản lỗi. Rollback database không tự hủy hành động đã xảy ra ở hệ thống khác.

Một hướng thiết kế có thể là ghi dữ liệu nghiệp vụ cùng một công việc cần phát hành trong cùng transaction, rồi xử lý công việc đó sau commit theo một cơ chế như outbox. Ca sử dụng khác có thể cần trạng thái trung gian, retry hoặc bù trừ.

Không giữ khóa database trong nhiều giây chỉ để tạo cảm giác tất cả tài nguyên đang ở trong một giao dịch duy nhất khi thực tế chúng không cùng được transaction manager điều phối. Cần công bố rõ trạng thái nghiệp vụ và cách khôi phục.

## 9. Batch giúp giảm lượt gọi, không tự làm transaction ngắn hơn

`ExecutorType.BATCH` có thể giảm chi phí gửi nhiều statement. Nhưng nếu cả job vẫn commit ở cuối, transaction có thể giữ tài nguyên tới hết job.

```text
Xếp lệnh -> flush -> xếp tiếp -> flush -> cuối cùng mới commit
```

Flush không tự giải phóng mọi khóa của transaction ghi. Khi batch được thực thi, các khóa liên quan vẫn có thể tồn tại tới quyết định commit/rollback. Một số lỗi cũng chỉ xuất hiện khi flush hoặc commit.

Để giảm thời gian giữ tài nguyên trong import lớn, có thể chia chunk nếu nghiệp vụ chấp nhận mỗi chunk là một giao dịch riêng. Khi đó phải có checkpoint, chính sách retry và chống xử lý trùng phù hợp.

```text
Chunk 1 -> transaction 1 -> commit
Chunk 2 -> transaction 2 -> commit
Chunk 3 -> transaction 3 -> lỗi/rollback
```

Kết quả không còn là toàn bộ job “tất cả hoặc không có gì”. Không đặt một transaction ngoài bao cả job rồi kỳ vọng các method con theo propagation mặc định tự commit từng chunk.

Nếu yêu cầu thực sự cần nguyên tử cho một tập rất lớn, phải đánh giá chi phí và phương án dữ liệu phù hợp thay vì tự chèn commit giữa chừng. Rút ngắn transaction không được làm mất điều kiện nghiệp vụ mà không được nhận biết.

## 10. Cursor, fetchSize và xử lý dữ liệu chậm

Cursor giúp tránh nạp toàn bộ tập kết quả vào bộ nhớ một lần, nhưng tài nguyên đọc có thể phải giữ tới khi dữ liệu được tiêu thụ hoặc Cursor đóng. Nếu mỗi dòng lại gọi HTTP chậm, transaction/connection có thể bị kéo dài theo tổng thời gian xử lý.

`fetchSize` là gợi ý liên quan cách driver lấy dữ liệu, không phải lệnh giải phóng connection sau mỗi nhóm và không bảo đảm mọi driver hoạt động giống nhau.

Có thể cân nhắc đọc một lượng dữ liệu vừa đủ thành DTO rồi đóng phạm vi đọc trước khi xử lý ngoài database, hoặc dùng keyset/chunking theo hợp đồng phù hợp. Tuy nhiên, chia nhiều lần đọc có thể không giữ cùng snapshot; dữ liệu thay đổi giữa các chunk cần được xử lý có chủ đích.

Không trả Cursor ra khỏi một khối session đã đóng. Cũng không giữ session mở vô hạn để chờ consumer tùy ý mà không có hợp đồng tài nguyên.

## 11. Phân biệt các lớp timeout

| Loại giới hạn | Điều nó thường giới hạn |
|---|---|
| Chờ mượn connection từ pool | Thời gian request đợi tài nguyên rảnh |
| Timeout statement/JDBC | Thời gian statement được phép chạy theo driver và cấu hình |
| Lock timeout database | Thời gian chờ lấy một khóa theo quy tắc database |
| Transaction timeout | Thời hạn transaction theo transaction manager/hệ thống bên dưới |
| Idle-in-transaction timeout | Thời gian session không làm việc nhưng vẫn ở trong transaction |
| Timeout HTTP/request | Thời gian ở tầng mạng hoặc ứng dụng, không tự tương đương rollback database |

MyBatis có timeout theo statement, ví dụ `@Options(timeout = 3)` tính theo giây. Spring có thể công bố transaction timeout bằng `@Transactional(timeout = 5)`. Hai giá trị này có vai trò khác nhau và cần được triển khai bởi manager/driver/database thích hợp.

Không hiểu timeout transaction như một thread tự động bị dừng chính xác sau năm giây dù đang chạy vòng lặp CPU hoặc chờ một HTTP client không có timeout. Cũng không giả định một request phía client đã timeout thì transaction phía server chắc chắn đã rollback.

Thời hạn Spring được áp dụng theo quy tắc transaction thực sự được tạo; tham gia transaction ngoài có thể dùng đặc tính của phạm vi ngoài. Xem [API Transactional](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/annotation/Transactional.html).

Các timeout là cơ chế giới hạn và phát hiện, không thay thế thiết kế ranh giới. Cần kiểm chứng lỗi được trả về, việc rollback/close và trạng thái connection sau khi giới hạn kích hoạt.

## 12. Quan sát connection, transaction và blocking cùng nhau

Các số đo hữu ích:

- Thời gian toàn bộ transaction, đặc biệt p95/p99 và các transaction lâu nhất.
- Thời gian connection được mượn, số connection active/idle và số tác vụ chờ pool.
- Thời gian từng statement cùng số lượt truy vấn.
- Tuổi transaction và trạng thái đang chạy, chờ khóa hoặc nhàn rỗi trong transaction.
- Ai đang chặn ai, tài nguyên bị chặn và thứ tự truy cập.
- Lỗi deadlock, lock timeout, transaction timeout và retry.

Ví dụ truy vấn quan sát dành cho PostgreSQL:

```sql
SELECT pid,
       state,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
```

Quyền xem dữ liệu giám sát phụ thuộc tài khoản và cấu hình. Cần phân biệt transaction của tác vụ giám sát với transaction đang điều tra; không chỉ nhìn tuổi rồi kết luận đó chắc chắn là nguồn khóa. Các trường hoạt động được mô tả trong [tài liệu pg_stat_activity](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW).

Các database khác có công cụ tương ứng. Dùng công cụ đúng hệ quản trị và liên kết thông tin với tên nghiệp vụ/statement ở phía MyBatis để tìm phần thời gian nằm ngoài SQL.

Không tự động hủy mọi transaction lâu mà chưa có chính sách vận hành. Cần biết đó là job hợp lệ, transaction bị bỏ quên hay một request đang chờ tài nguyên khác, cùng hậu quả rollback của nó.

## 13. Kiểm chứng hiệu quả khi rút ngắn phạm vi

Một phép thử có ý nghĩa cần đo cả hiệu năng lẫn tính đúng:

| Tình huống | Điều cần xác nhận |
|---|---|
| API ngoài chậm trong phiên bản cũ | Connection/khóa bị giữ qua phần chờ ở đâu |
| Chuyển phần chuẩn bị ra ngoài | Thời gian giữ tài nguyên giảm, quyết định ghi vẫn dựa trên dữ liệu phù hợp |
| Nhiều yêu cầu cùng SKU | Độ dài hàng chờ và kết quả tồn kho vẫn đúng |
| Lỗi tạo đơn sau khi reserve | Rollback vẫn hủy phần ghi liên quan |
| Batch nhiều dòng | Flush và commit có thời gian/phạm vi được hiểu riêng |
| Job chia chunk | Checkpoint và retry không nhân đôi dữ liệu |
| Timeout kích hoạt | Tài nguyên được kết thúc đúng và trạng thái nghiệp vụ rõ ràng |
| Cursor xử lý chậm | Vòng đời session/connection không bị mất kiểm soát |
| Tải cao | Pool wait, transaction p99 và lỗi cạnh tranh được quan sát cùng nhau |

Đừng chỉ so sánh thời gian một Mapper trước và sau. Có thể câu SQL không đổi nhưng thời gian giữ connection giảm rất nhiều nhờ bỏ phần chờ ngoài database khỏi transaction. Ngược lại, một cải thiện tốc độ không đạt yêu cầu nếu nó làm hai thay đổi cần nguyên tử bị commit riêng ngoài ý định.

Giao dịch nên giữ tài nguyên database trong thời gian cần để bảo vệ đúng đơn vị công việc. Với MyBatis, điều đó đòi hỏi kiểm soát phạm vi session/transaction, SQL có điều kiện, thời điểm flush/commit và công việc ngoài database, thay vì chỉ cố làm từng statement chạy nhanh hơn.