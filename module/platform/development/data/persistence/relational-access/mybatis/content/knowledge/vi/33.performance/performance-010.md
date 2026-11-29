# Định cỡ connection pool theo năng lực xử lý của cơ sở dữ liệu

Connection pool quyết định ứng dụng có thể cho bao nhiêu tác vụ dùng kết nối tới cơ sở dữ liệu cùng lúc. Tăng pool có thể giảm thời gian chờ lấy kết nối, nhưng cũng có thể đẩy quá nhiều công việc vào database, làm truy vấn chậm hơn và cuối cùng tăng độ trễ của mọi yêu cầu.

Bài học thuộc chương **Hiệu năng** của module **MYBATIS**. Mục tiêu là chọn kích thước pool từ thời gian giữ kết nối, mức đồng thời database xử lý hiệu quả và tổng số instance đang chạy. MyBatis sử dụng datasource/JDBC được cấu hình; nó không tự biến một pool lớn thành năng lực xử lý lớn hơn.

## 1. Pool giới hạn đồng thời, không tạo thêm công suất

Một hệ thống truy cập dữ liệu có ít nhất hai nơi chờ:

```text
Tác vụ ứng dụng
  -> chờ connection trong pool
  -> giữ connection
  -> chờ/hoạt động tại database
  -> trả connection
```

Pool nhỏ có thể khiến tác vụ chờ bên ứng dụng. Pool lớn có thể chuyển hàng chờ sang database, nơi công việc còn cạnh tranh CPU, I/O, bộ nhớ, lock và log giao dịch.

Nếu database xử lý hiệu quả khoảng một mức đồng thời nhất định, vượt mức đó có thể làm throughput gần như không tăng trong khi p95, lock wait và thời gian giữ connection tăng rõ rệt.

Vì vậy, mục tiêu không phải làm cho số pending luôn bằng 0 bằng mọi giá. Mục tiêu là đạt throughput và độ trễ cần thiết trong ngân sách tài nguyên, với hành vi quá tải có kiểm soát.

## 2. Phân biệt các con số dễ bị nhầm

| Con số | Ý nghĩa | Không đồng nghĩa với |
| --- | --- | --- |
| Giới hạn kết nối của database | Số kết nối server cho phép theo cấu hình | Số truy vấn nặng chạy tốt cùng lúc |
| `maximumPoolSize` | Trần connection của một pool | Tổng ngân sách của cả hệ thống |
| `minimumIdle` | Mức connection rỗi mà pool cố duy trì theo cơ chế của nó | Số query luôn chạy song song |
| Active/borrowed connection | Connection đang được tác vụ giữ | Mọi connection đều đang dùng CPU database |
| Pending/waiting tasks | Tác vụ chờ lấy connection | Chắc chắn cần tăng pool |
| Số thread HTTP | Năng lực tiếp nhận/chạy tác vụ ở tầng web | Số connection cần bằng đúng số thread |

Một connection active có thể đang chờ lock, chờ mạng hoặc bị ứng dụng giữ trong lúc gọi dịch vụ khác. Đọc metric active mà không xem công việc bên trong sẽ dễ dẫn đến quyết định sai.

Số connection đang mở cũng khác số query đồng thời: connection idle thường không chạy query, nhưng vẫn chiếm tài nguyên và ngân sách kết nối của server.

## 3. Vòng đời connection trong ứng dụng MyBatis

Trong MyBatis thuần, `SqlSession` quản lý một phạm vi làm việc với executor và giao dịch. Việc tạo session không nhất thiết lấy ngay một JDBC connection; connection thường được lấy khi đường thực thi thực sự cần tới database, tùy transaction factory và datasource.

Khi đã lấy connection, thời gian giữ phụ thuộc phạm vi session/giao dịch và cấu hình liên quan. Với MyBatis-Spring, session và connection thường được gắn với giao dịch do Spring quản lý.

Các tình huống làm thời gian giữ tăng:

- Giao dịch bao nhiều truy vấn hoặc cập nhật.
- Nested select/N+1 kéo dài một use case.
- Duyệt cursor chậm trong khi ResultSet còn mở.
- Batch lớn hoặc commit chậm.
- Chờ lock trong database.
- Gọi HTTP, đọc tệp hoặc chờ tác vụ khác sau khi đã lấy connection nhưng trước khi kết thúc giao dịch.

Proxy datasource, cơ chế lấy connection trì hoãn hoặc cấu hình transaction manager có thể thay đổi thời điểm cụ thể. Cần đo thời điểm borrow/return thật thay vì suy từ số dòng trong method.

Không chia sẻ một `SqlSession` thuần giữa nhiều luồng để “tiết kiệm connection”. `SqlSessionTemplate` của Spring có cách điều phối khác, nhưng mỗi giao dịch đồng thời vẫn phải tuân theo nhu cầu connection thực tế.

## 4. Dùng thời gian giữ connection để ước lượng nhu cầu trung bình

Trong trạng thái ổn định, định luật Little cho quan hệ:

```text
Số connection bị giữ trung bình
  ≈ tốc độ các lượt sử dụng connection
    × thời gian giữ trung bình của mỗi lượt
```

Nếu mỗi yêu cầu dùng một lượt connection, lưu lượng 60 yêu cầu/giây và giữ connection trung bình 80 ms:

```text
60 × 0,080 = 4,8 connection trung bình
```

Đây là một ước lượng trung bình, không phải kết luận “đặt pool bằng 5”. Burst, phân phối đuôi dài, mức đồng thời, mục tiêu độ trễ và năng lực database vẫn cần được kiểm tra.

Cũng không thay 80 ms bằng thời gian một SQL nếu giao dịch giữ connection 250 ms. Đại lượng cần dùng là thời gian connection bị tác vụ chiếm, kể cả khoảng chờ bên trong.

Nếu một yêu cầu dùng nhiều lượt hoặc nhiều pool, phải tính các lượt tương ứng. Có thể nhìn tổng connection-seconds của các lượt giữ trên mỗi yêu cầu, rồi tách theo pool/database để lập ngân sách.

Không nhân lưu lượng peak với p95 một cách máy móc rồi gọi đó là kết quả của định luật Little. Quan hệ trên sử dụng giá trị trung bình trong điều kiện phù hợp; percentile và burst cần đánh giá riêng bằng phép đo tải.

## 5. Vì sao tăng pool có thể làm tình hình xấu hơn?

Giả sử database đang gần giới hạn xử lý hiệu quả. Tăng số connection cho phép nhiều truy vấn đồng thời hơn:

```text
đồng thời tăng
  -> cạnh tranh CPU/I/O/lock tăng
  -> mỗi thao tác mất lâu hơn
  -> connection bị giữ lâu hơn
  -> pool tiếp tục đầy và hàng chờ tăng
```

Vòng phản hồi này giải thích vì sao tăng pool hai lần không đồng nghĩa throughput tăng hai lần. Có trường hợp throughput giảm vì quá nhiều công việc tranh chấp.

Cần phân biệt ba tình huống:

| Quan sát | Giả thuyết cần kiểm tra |
| --- | --- |
| Pool có pending, database còn dư tài nguyên, SQL ổn định | Pool có thể đang hạn chế mức đồng thời hữu ích |
| Pool có pending, database CPU/I/O/lock đã cao | Tăng pool có thể chỉ dồn thêm công việc vào nơi đã quá tải |
| Pool active cao, database ít hoạt động | Connection có thể bị giữ lâu ngoài SQL, chờ hệ thống khác hoặc rò rỉ |

Đây là hướng điều tra, không phải quy tắc quyết định từ một metric đơn lẻ. Database ít CPU nhưng I/O hoặc lock wait cao vẫn có thể là nút thắt.

## 6. Lập ngân sách cho mọi instance và mọi pool

`maximumPoolSize` thường là giới hạn của một pool trong một instance. Tổng phải bao gồm:

- Tất cả replica của dịch vụ.
- Các datasource đọc/ghi hoặc pool khác cùng trỏ đến một server cần chia ngân sách.
- Tác vụ batch, scheduler, migration và công cụ vận hành.
- Dịch vụ khác dùng cùng database.
- Kết nối dự phòng cho chẩn đoán và quản trị.
- Số instance tăng tạm khi rolling deployment hoặc autoscaling.

### Ví dụ ngân sách minh họa

Giả sử thử tải và quan sát cho thấy database đáp ứng mục tiêu ở mức khoảng 30 tác vụ truy cập đồng thời cho workload đang xét. Nhóm dành 10 suất cho các công việc khác và khoảng dự phòng, còn ngân sách 20 cho dịch vụ API.

```text
3 replica × pool tối đa 6 = 18
```

Cấu hình này nằm trong ngân sách minh họa khi có 3 replica. Nếu autoscaling lên 5:

```text
5 × 6 = 30
```

Dịch vụ API đã vượt ngân sách 20. Nhóm phải xét pool nhỏ hơn theo số replica tối đa, giới hạn đồng thời cấp dịch vụ hoặc cách phân bổ khác.

Ngay cả khi database cho phép 100 connection, điều đó không xóa giới hạn xử lý hiệu quả đã quan sát. Ngược lại, ngân sách active concurrency và giới hạn số connection mở là hai ràng buộc cần cùng đáp ứng, đặc biệt nếu pool giữ nhiều connection idle.

Khi read replica là máy chủ độc lập, cần lập ngân sách theo từng nơi nhận kết nối và workload của nó. Không cộng mọi datasource rồi giả định chúng cùng dùng một năng lực server nếu kiến trúc thực tế đã tách.

## 7. Đo những gì trước khi đổi kích thước?

### Phía pool

- Connection đang dùng, rỗi, tổng và trần cấu hình.
- Số tác vụ đang chờ.
- Phân phối thời gian borrow connection.
- Thời gian giữ connection.
- Timeout, lỗi tạo connection và tốc độ tạo/hủy connection.

### Phía ứng dụng/MyBatis

- Lưu lượng, số giao dịch và số query trên mỗi yêu cầu.
- Thời gian service, mapper, flush batch và commit.
- Cursor hoặc lazy load kéo dài/thoát khỏi phạm vi dự kiến.
- Số yêu cầu đồng thời và hàng chờ ở tầng nhận việc.
- Thời gian gọi hệ thống ngoài trong giao dịch.

### Phía database

- Query đang chạy, query chờ và loại wait.
- CPU, I/O, bộ nhớ và log giao dịch.
- Lock wait, deadlock và giao dịch giữ lâu.
- Kế hoạch SQL quan trọng và số hàng/dữ liệu phải đọc.
- Connection từ từng ứng dụng/role nếu có cách phân loại phù hợp.

Nên ghép các số đo theo cùng khoảng thời gian và trace đại diện. Một biểu đồ pool ở phút này và biểu đồ database ở phút khác không đủ chứng minh quan hệ nguyên nhân.

## 8. Rút ngắn thời gian giữ trước khi tăng pool

Ví dụ cần xem xét:

```java
@Transactional
public Receipt placeOrder(OrderCommand command) {
    orderMapper.insert(command.toOrder());
    PaymentResult result = paymentClient.charge(command.payment());
    orderMapper.updatePaymentResult(command.orderId(), result.status());
    return createReceipt(command, result);
}
```

Sau khi mapper đầu lấy connection, lời gọi payment có thể giữ giao dịch và connection mở trong thời gian chờ mạng. Tăng pool có thể che vấn đề ở tải thấp nhưng không giải quyết thời gian giữ và tính nhất quán giữa hai hệ thống.

Thiết kế lại cần dựa trên nghiệp vụ, chẳng hạn trạng thái trung gian, idempotency hoặc quy trình xử lý sự kiện phù hợp. Không đơn giản kéo lời gọi ra ngoài giao dịch mà bỏ qua khả năng thanh toán thành công nhưng lưu đơn thất bại.

Các cải thiện khác có thể gồm:

- Sửa SQL đọc nhiều hoặc chờ lock không cần thiết.
- Gom truy vấn để giảm N+1.
- Giới hạn dữ liệu và thời gian duyệt cursor.
- Chia phạm vi giao dịch batch khi nghiệp vụ cho phép.
- Tạo DTO và hoàn tất dữ liệu cần thiết trước khi rời phạm vi truy cập.
- Đóng session/cursor ở mọi nhánh kết thúc hoặc lỗi.

Nếu cùng lưu lượng mà thời gian giữ giảm một nửa, nhu cầu connection trung bình cũng có thể giảm đáng kể. Đây thường là lợi ích bền vững hơn việc chỉ mở thêm kết nối.

## 9. Cấu hình minh họa với Spring Boot và HikariCP

Với ứng dụng thực sự dùng HikariCP qua cấu hình datasource của Spring Boot:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 6
      minimum-idle: 2
      connection-timeout: 1000
```

Các giá trị chỉ minh họa cho một thử nghiệm có ngân sách; không phải khuyến nghị chung cho mọi ứng dụng MyBatis.

- `maximum-pool-size` giới hạn tổng connection của pool.
- `minimum-idle` mô tả mục tiêu connection rỗi theo cơ chế pool.
- `connection-timeout` trong cấu hình này dùng mili giây và giới hạn chờ lấy connection theo cơ chế HikariCP.

Một project có datasource tự tạo hoặc nhiều datasource có thể không dùng prefix trên cho mọi pool. Cần kiểm tra cấu hình đã được bind vào đúng datasource mà `SqlSessionFactory` sử dụng.

Không áp dụng tên thuộc tính Hikari cho pool khác như thể chúng có cùng API. Cũng không đặt kích thước pool bằng số thread web chỉ vì hai cấu hình cùng thuộc phần server.

### Connection timeout không phải query timeout

| Loại giới hạn | Phần công việc liên quan |
| --- | --- |
| Chờ connection | Tác vụ chưa được cấp connection |
| Statement/query timeout | Thao tác JDBC/SQL theo hỗ trợ của driver |
| Transaction timeout | Phạm vi giao dịch theo framework và cơ chế áp dụng |
| Network/socket timeout | Chờ I/O mạng theo driver |
| Request deadline | Ngân sách toàn yêu cầu ở tầng ứng dụng/hạ tầng |

Chúng cần nhất quán với ngân sách độ trễ, nhưng không bảo đảm cộng thành một công thức thời gian chính xác. Driver có thể có độ trễ hủy truy vấn hoặc các semantics khác. Cần kiểm thử cách timeout lan truyền và giải phóng tài nguyên.

Tăng timeout chỉ làm hàng chờ sống lâu hơn khi nguyên nhân là quá tải kéo dài. Nó không tạo thêm throughput.

## 10. Thử tải để tìm vùng hoạt động phù hợp

Một quy trình thực hành:

1. Chọn workload đại diện, gồm tỷ lệ đọc/ghi và các truy vấn nặng quan trọng.
2. Giữ dữ liệu, SQL, driver, số replica và môi trường ổn định.
3. Thử vài kích thước pool trong phạm vi ngân sách đã xác định.
4. Tăng tải có kiểm soát ở mỗi cấu hình.
5. Theo dõi throughput, p50/p95/p99, timeout, pool wait và server wait.
6. Xác định vùng trước khi tăng đồng thời chỉ làm độ trễ tăng mà throughput không tăng tương ứng.
7. Chọn cấu hình có khoảng dự phòng cho biến động và nhiệm vụ vận hành.

Kết quả có thể có hình dạng:

```text
Pool nhỏ:       throughput bị giới hạn, chờ connection tăng.
Pool vừa đủ:    đạt mục tiêu, server ổn định, đuôi trễ chấp nhận được.
Pool quá lớn:   thêm cạnh tranh, p95 tăng, throughput ít cải thiện.
```

Đây là hình dạng để kiểm chứng, không phải một định luật rằng mọi workload đều có cùng điểm tối ưu.

Phép thử phải ghi nhận thời gian chờ thực tế của tác vụ. Nếu công cụ phát tải tự giảm tốc khi hệ thống chậm và không mô tả rõ mô hình đó, số đo có thể che tình trạng quá tải ở tốc độ đến cố định.

Không chỉ thử SELECT rất nhẹ rồi dùng kết quả cho giao dịch ghi có lock hoặc tác vụ báo cáo lớn. Năng lực database phụ thuộc workload, không chỉ số core hay số connection.

## 11. Bảo vệ trước burst và tác vụ dài

Một pool là một giới hạn nhưng không phải chiến lược quá tải hoàn chỉnh. Khi quá nhiều yêu cầu đến, hàng chờ không giới hạn ở tầng ứng dụng có thể tiêu tốn thread, bộ nhớ và ngân sách deadline.

Cần xét:

- Giới hạn đồng thời cho tác vụ nặng.
- Hàng chờ có kích thước và thời gian chờ phù hợp.
- Chính sách từ chối hoặc trả lỗi có ý nghĩa khi quá tải.
- Retry có giới hạn, backoff và chỉ áp dụng cho lỗi phù hợp.
- Lịch chạy batch/báo cáo để không chiếm toàn bộ ngân sách API.

Tách pool cho API và batch có thể giúp phân bổ connection, nhưng hai pool vẫn cạnh tranh cùng CPU/I/O/lock nếu dùng một database. Tổng giới hạn và lịch tác vụ phải cùng đáp ứng ngân sách server.

Retry ngay khi hết thời gian chờ connection có thể làm burst lớn hơn. Không coi mọi timeout pool là lỗi tạm thời cần thử lại tức thì.

## 12. Nhận diện connection giữ lâu và rò rỉ

Các dấu hiệu cần điều tra:

- Active connection tăng nhưng không giảm sau khi tải kết thúc.
- Một số giao dịch tồn tại rất lâu.
- Tác vụ chờ tăng dù throughput thấp.
- Stack hoặc trace cho thấy giữ session/cursor qua callback, stream hoặc thao tác ngoài database.

Cơ chế cảnh báo connection giữ lâu của pool có thể cung cấp stack tại thời điểm mượn. Một cảnh báo như vậy không tự chứng minh rò rỉ: một truy vấn hoặc giao dịch hợp lệ nhưng quá lâu cũng có thể kích hoạt nó.

Đối chiếu thời gian borrow/return, trace nghiệp vụ và trạng thái server. Sau khi sửa, kiểm tra các nhánh thành công, exception, timeout và kết thúc sớm đều trả tài nguyên đúng.

Với cursor MyBatis, method tạo cursor kết thúc chưa phải việc đọc đã xong. Cần phạm vi đóng cursor/session rõ ràng và thời gian giữ connection phải tính cả quá trình duyệt.

## 13. Các kiểu số liệu và hướng xử lý

| Quan sát phối hợp | Hướng kiểm chứng tiếp |
| --- | --- |
| Borrow wait cao, SQL nhanh, server còn dư, không có giữ lâu | Thử tăng pool có kiểm soát trong ngân sách tổng |
| Borrow wait cao, server đã có hàng chờ lớn | Giảm công việc, tối ưu SQL hoặc giới hạn đồng thời |
| Active cao, nhiều giao dịch idle trong transaction | Rút ngắn phạm vi giao dịch và tìm chờ ngoài SQL |
| Pool có nhiều idle nhưng API chậm | Tìm nút thắt khác: CPU Java, hệ thống ngoài, serialize hoặc SQL cụ thể |
| Sau tăng replica, database chậm dù mỗi replica ít tải | Tính lại tổng pool và tổng đồng thời |
| Batch làm API tăng p95 vào cùng giờ | Phân bổ ngân sách, giới hạn/lập lịch tác vụ batch |
| Tạo connection liên tục, có lỗi xác thực/mạng | Kiểm tra vòng đời kết nối và hạ tầng, không chỉ kích thước |

Đây là các cặp quan sát để đặt giả thuyết. Mọi thay đổi nên có tiêu chí đo trước/sau và khả năng quay lại cấu hình đã biết.

## 14. Checklist định cỡ

1. Liệt kê tất cả pool và số instance tối đa, gồm rollout/autoscale.
2. Phân biệt giới hạn connection server với mức đồng thời xử lý hiệu quả đã đo.
3. Đo lưu lượng lượt dùng connection và phân phối thời gian giữ.
4. Dùng giá trị trung bình để ước lượng nhu cầu cơ sở, không bỏ qua burst và đuôi dài.
5. Sửa rò rỉ, giao dịch dài, N+1 và SQL gây chờ trước khi mở rộng vô điều kiện.
6. Thử vài kích thước trong ngân sách, theo dõi cả ứng dụng và database.
7. Cấu hình thời gian chờ và giới hạn đồng thời phù hợp deadline.
8. Kiểm tra lại khi dữ liệu, workload, số replica hoặc năng lực database thay đổi.

Pool tốt là một giới hạn đồng thời phù hợp năng lực database và cách ứng dụng giữ connection. Với MyBatis, SQL, ánh xạ, cursor, batch và ranh giới giao dịch đều góp phần tạo nhu cầu đó; định cỡ đúng cần dựa trên toàn bộ đường truy cập thay vì một con số cấu hình đứng riêng.