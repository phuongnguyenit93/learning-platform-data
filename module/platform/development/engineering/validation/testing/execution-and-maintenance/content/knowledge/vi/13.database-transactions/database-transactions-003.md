# Rollback, commit và các trường hợp rollback không bao phủ

Transaction giúp nhóm nhiều thao tác dữ liệu thành một đơn vị xử lý có thể commit hoặc rollback. Khi commit thành công, các thay đổi thuộc transaction được xác nhận theo chính sách lưu trữ của hệ quản trị cơ sở dữ liệu. Khi rollback, các thay đổi chưa commit thuộc transaction được hủy. Cơ chế này là nền tảng để bảo vệ tính nhất quán khi một quy trình nghiệp vụ gồm nhiều câu lệnh ghi.

Tuy nhiên, rollback không phải nút hoàn tác cho toàn bộ những gì ứng dụng đã làm. Nó chỉ tác động đến các thay đổi nằm trong transaction và được quản lý bởi cùng transaction manager hoặc tài nguyên giao dịch có tham gia. Email đã gửi, message đã phát lên broker, tệp đã ghi vào object storage, lời gọi API bên ngoài hoặc thao tác trên một database khác thường không tự biến mất khi database chính rollback.

Khi vận hành kiểm thử, cần xác định ranh giới transaction, điểm commit, các đường đi rollback và những side effect nằm ngoài phạm vi đó. Test chỉ xác nhận dữ liệu database đã rollback có thể bỏ sót một message đã phát hoặc một khoản thanh toán đã gửi. Hiểu đúng phạm vi giúp thiết kế test có thể tái lập, tránh dữ liệu tồn dư và phát hiện những lỗi phối hợp giữa database với hệ thống bên ngoài.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích ý nghĩa và thời điểm sử dụng commit, rollback và autocommit.
- Xác định những thay đổi nào nằm trong phạm vi của một transaction.
- Dùng savepoint để quay lui một phần thao tác trong transaction.
- Nhận diện các trường hợp rollback không bao phủ như email, queue, file, API và tài nguyên độc lập.
- Hiểu khác biệt giữa rollback ở một database và giao dịch phân tán nhiều tài nguyên.
- Phân tích lỗi trong quá trình commit, bao gồm trường hợp không biết chắc commit đã hoàn tất hay chưa.
- Thiết kế test xác minh cả đường commit, rollback và side effect ngoài database.
- Áp dụng outbox, idempotency và compensation khi cần phối hợp nhiều hệ thống.

## 1. Transaction và ranh giới dữ liệu

Transaction là một chuỗi thao tác được cơ sở dữ liệu xử lý như một đơn vị. Mục tiêu thường được mô tả bằng bốn thuộc tính ACID:

- **Atomicity:** các thay đổi trong transaction được chấp nhận như một đơn vị hoặc bị hủy theo cơ chế transaction.
- **Consistency:** transaction phải đưa dữ liệu từ trạng thái hợp lệ này sang trạng thái hợp lệ khác theo các ràng buộc được áp dụng.
- **Isolation:** các transaction đồng thời được cô lập theo mức isolation đã cấu hình.
- **Durability:** khi commit được xác nhận thành công, dữ liệu được lưu theo bảo đảm durability của hệ quản trị và cấu hình của nó.

ACID mô tả transaction của một tài nguyên dữ liệu có hỗ trợ giao dịch. Nó không tự mở rộng thành một transaction bao trùm mọi dịch vụ mà ứng dụng gọi.

Ví dụ, một thao tác đặt hàng có thể:

1. Trừ số lượng tồn kho trong database.
2. Tạo đơn hàng.
3. Ghi bản ghi thanh toán.
4. Gửi email xác nhận.
5. Phát message để kho vận xử lý.

Nếu ba thao tác đầu cùng database và cùng transaction, chúng có thể được commit hoặc rollback cùng nhau. Email và message chỉ thuộc transaction đó nếu hệ thống gửi chúng qua cơ chế thực sự tham gia giao dịch; thông thường SMTP server và message broker không tự động tham gia transaction database. Vì vậy, rollback database không tự thu hồi email hoặc message đã được hệ thống bên ngoài chấp nhận.

### 1.1. Transaction bắt đầu và kết thúc ở đâu?

Ranh giới transaction được xác định bởi cách ứng dụng, driver, framework và database quản lý connection. Với JDBC, transaction thủ công thường bắt đầu khi tắt autocommit và thực hiện câu lệnh trên connection. Với framework như Spring, transaction có thể bắt đầu ở proxy hoặc transaction manager khi gọi phương thức được đánh dấu @Transactional.

Một transaction có thể bao gồm nhiều câu lệnh SQL trên cùng connection. Nếu một thao tác mở connection khác hoặc chạy trên thread khác, nó thường không tự động tham gia transaction hiện tại. Cần kiểm tra cấu hình transaction propagation, connection management và cách framework truyền ngữ cảnh.

Đừng chỉ nhìn vào một annotation hoặc tên hàm để kết luận tất cả thao tác đều nằm trong cùng transaction. Hãy xác định:

- Database connection nào đang được sử dụng?
- Transaction manager nào quản lý connection đó?
- Thao tác có chạy trong cùng thread hoặc context được hỗ trợ không?
- Có propagation như REQUIRES_NEW tạo transaction riêng không?
- Có tài nguyên khác được enlist vào transaction hay không?

## 2. Commit: xác nhận thay đổi

Commit kết thúc transaction theo hướng chấp nhận các thay đổi của nó. Sau khi commit thành công, các thay đổi được lưu theo bảo đảm của hệ quản trị cơ sở dữ liệu và có thể được nhìn thấy bởi transaction khác theo isolation level.

Ví dụ SQL:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A-100';

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'A-200';

COMMIT;
~~~

Hai thao tác cập nhật số dư được đặt trong cùng transaction. Nếu commit thành công, cả hai thay đổi được xác nhận. Ứng dụng vẫn cần kiểm tra số hàng được cập nhật và các điều kiện nghiệp vụ như tài khoản tồn tại, số dư không âm hoặc giới hạn giao dịch.

### 2.1. Commit không thay thế validation

Transaction bảo vệ tính nguyên tử và ràng buộc ở database, nhưng không tự đảm bảo nghiệp vụ đúng. Ví dụ, chuyển tiền có thể commit thành công dù ứng dụng tính sai số tiền nếu không có validation hoặc constraint phù hợp.

Nên kiểm tra:

- Các điều kiện đầu vào trước khi ghi.
- Số hàng được cập nhật hoặc bản ghi được tạo.
- Constraint và khóa ngoại ở database.
- Kết quả nghiệp vụ trước khi commit.
- Những side effect nào chỉ được phát sau khi commit thành công.

### 2.2. Khi nào dữ liệu trở nên bền vững?

Sau khi database xác nhận commit, transaction được xem là hoàn tất theo chính sách durability của hệ quản trị. Tuy nhiên, mức bảo đảm cụ thể phụ thuộc cấu hình ghi log, replication, storage và chế độ đồng bộ. Ứng dụng không nên tự giả định rằng một phản hồi thành công từ tầng trung gian đồng nghĩa mọi replica hoặc hệ thống downstream đã cập nhật tức thì.

Các transaction khác có thể chưa nhìn thấy thay đổi ngay nếu chúng đang giữ snapshot hoặc sử dụng isolation level phù hợp. Điều này không nhất thiết là lỗi commit; đó có thể là hành vi cô lập được thiết kế.

## 3. Rollback: hủy thay đổi chưa commit

Rollback kết thúc transaction bằng cách hủy các thay đổi chưa commit thuộc transaction. Nó thường được dùng khi validation thất bại, câu lệnh SQL gặp lỗi hoặc một bước nghiệp vụ không thể hoàn tất.

Ví dụ:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 'P-20';

INSERT INTO orders(order_id, product_id, quantity)
VALUES ('O-300', 'P-20', 1);

-- Một điều kiện nghiệp vụ không đạt.
ROLLBACK;
~~~

Sau rollback, thay đổi inventory và bản ghi order trong transaction này được hủy, với điều kiện các thao tác thực sự dùng cùng transaction và storage engine hỗ trợ transaction.

### 3.1. Rollback khi gặp lỗi

Một transaction có thể cần rollback khi:

- Không tìm thấy bản ghi cần thiết.
- Constraint hoặc validation ở database bị vi phạm.
- Số dư hoặc tồn kho không đáp ứng điều kiện.
- Một thao tác ghi thất bại.
- Ứng dụng phát hiện điều kiện nghiệp vụ không còn hợp lệ.
- Deadlock hoặc lỗi serialization buộc database hủy transaction.

Không phải mọi exception đều tự động rollback trong mọi framework. Ví dụ, chính sách rollback của Spring phụ thuộc loại exception và cấu hình rollback rules. Cần xác minh hành vi của transaction manager đang dùng, đặc biệt khi exception được bắt rồi xử lý bên trong phương thức.

### 3.2. Rollback không xóa mọi dấu vết

Rollback hủy các thay đổi transactional, nhưng không có nghĩa database hoặc hệ thống trở lại đúng từng byte như trước mọi thao tác. Một số bộ đếm, sequence hoặc tài nguyên nội bộ có thể không được hoàn nguyên. Log audit bên ngoài transaction, log ứng dụng và dấu vết quan sát cũng vẫn tồn tại.

Ví dụ, trong PostgreSQL, giá trị đã lấy từ sequence bằng nextval không được trả lại khi transaction rollback. Vì vậy, khoảng trống trong ID tăng dần không chứng minh có bản ghi đã commit hoặc bị xóa.

## 4. Autocommit và transaction tường minh

Nhiều database driver hoặc session mặc định bật autocommit. Khi autocommit bật, mỗi câu lệnh SQL thành công thường được commit như một transaction riêng, trừ khi câu lệnh hoặc môi trường thực thi có quy tắc đặc biệt.

Ví dụ, nếu hai câu lệnh chạy riêng với autocommit:

~~~sql
UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A-100';

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'A-200';
~~~

Nếu câu lệnh đầu commit thành công nhưng câu lệnh thứ hai thất bại, rollback sau đó không thể tự đảo ngược câu lệnh đầu vì transaction của nó đã kết thúc. Để hai cập nhật nguyên tử, phải đặt chúng trong một transaction tường minh hoặc dùng một cơ chế tương đương.

### 4.1. JDBC transaction thủ công

Ví dụ Java với JDBC:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        debit(connection, "A-100", 500_000);
        credit(connection, "A-200", 500_000);

        connection.commit();
    } catch (Exception error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
~~~

Đây là ví dụ khái niệm; mã thực tế cần xử lý SQLException, trạng thái connection và loại exception phù hợp. Điểm chính là cả hai thao tác dùng cùng connection đã tắt autocommit. Nếu lấy connection khác cho thao tác credit, nó sẽ không nằm trong transaction này.

### 4.2. Khôi phục autocommit

Với connection được quản lý thủ công, cần bảo đảm trạng thái autocommit được xử lý đúng trước khi trả connection về pool. Nhiều connection pool cố gắng reset trạng thái connection khi recycle, nhưng ứng dụng vẫn nên tuân thủ hợp đồng của pool và transaction manager. Để connection ở trạng thái transaction dang dở có thể ảnh hưởng request hoặc test tiếp theo.

Với framework quản lý transaction, tránh tự ý gọi setAutoCommit hoặc commit/rollback trực tiếp trên connection do framework quản lý. Hãy để transaction manager điều khiển vòng đời.

## 5. Savepoint và rollback một phần

Savepoint đánh dấu một vị trí bên trong transaction. Rollback to savepoint hủy những thay đổi sau điểm đánh dấu nhưng giữ lại các thay đổi trước đó trong transaction.

~~~sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('O-400', 'pending');

SAVEPOINT before_optional_discount;

UPDATE orders
SET discount_code = 'SPRING'
WHERE order_id = 'O-400';

-- Mã giảm giá không hợp lệ: quay lại savepoint.
ROLLBACK TO SAVEPOINT before_optional_discount;

UPDATE orders
SET status = 'confirmed'
WHERE order_id = 'O-400';

COMMIT;
~~~

Trong ví dụ, thay đổi discount bị hủy nhưng bản ghi order và cập nhật status vẫn có thể được commit. Savepoint không phải transaction độc lập; nếu rollback toàn bộ transaction sau đó, các thay đổi trước savepoint cũng bị hủy.

### 5.1. Khi nào dùng savepoint?

Savepoint hữu ích khi:

- Một bước tùy chọn có thể thất bại nhưng quy trình chính vẫn tiếp tục.
- Cần thử một thao tác rồi quay lui phần thử nghiệm.
- Một batch muốn xử lý từng nhóm dữ liệu trong transaction lớn.
- Cần khôi phục trạng thái trước một thao tác có thể vi phạm constraint.

Không nên dùng savepoint để che lỗi của một bước bắt buộc. Nếu quy trình không thể hợp lệ khi bước đó thất bại, phải rollback toàn bộ transaction.

### 5.2. Savepoint và nested transaction

Một số framework cung cấp khái niệm nested transaction. Tùy framework và transaction manager, nested transaction có thể được triển khai bằng savepoint trên cùng transaction thay vì tạo một transaction database độc lập. Vì vậy, rollback ở nested scope có thể quay về savepoint, còn commit nested scope thường chỉ giải phóng savepoint; transaction ngoài cùng vẫn quyết định commit cuối.

Hãy kiểm tra cách framework hiện thực nested transaction. Không nên giả định mọi database và transaction manager đều hỗ trợ cùng một semantics.

## 6. Những trường hợp rollback không bao phủ

Rollback chỉ hủy các thay đổi thuộc transaction đang được rollback. Các hành động sau thường nằm ngoài phạm vi đó:

| Hành động | Vì sao rollback database không tự hoàn tác? | Cách quản lý thường dùng |
|---|---|---|
| Gửi email hoặc SMS | Nhà cung cấp đã nhận yêu cầu gửi độc lập với transaction database | Gửi sau commit, outbox hoặc dịch vụ thông báo có idempotency |
| Publish message lên broker | Broker có transaction và storage riêng | Transactional outbox, publisher confirm, consumer idempotency |
| Gọi API thanh toán/đối tác | Hệ thống bên ngoài đã xử lý yêu cầu riêng | Idempotency key, truy vấn trạng thái và compensation |
| Ghi file hoặc object storage | File system/object store không tự tham gia transaction database | Ghi tạm rồi promote, cleanup hoặc quy trình bù trừ |
| Ghi vào database khác | Connection/database thứ hai có transaction riêng | Distributed transaction nếu được hỗ trợ, hoặc Saga/outbox |
| Gọi dịch vụ nền bất đồng bộ | Công việc có thể tiếp tục sau khi transaction hiện tại kết thúc | Đưa lệnh vào outbox và xử lý theo trạng thái |
| Ghi log ra hệ thống độc lập | Log thường được gửi ra ngoài transaction nghiệp vụ | Phân biệt log chẩn đoán với audit cần tính nhất quán |

### 6.1. Email và thông báo

Giả sử ứng dụng gửi email xác nhận đơn hàng trước khi commit order. Email có thể được gửi thành công, sau đó transaction database rollback vì constraint. Khách hàng nhận thông báo về đơn hàng không tồn tại.

Gửi email sau commit giảm rủi ro này, nhưng vẫn có một khoảng trống: database có thể commit thành công rồi process dừng trước khi gửi email. Vì vậy, với thông báo quan trọng, nên cân nhắc outbox pattern thay vì chỉ gọi hàm gửi trong callback sau commit.

### 6.2. Message queue

Publish message trước commit có thể khiến consumer nhận message về bản ghi chưa được commit hoặc cuối cùng bị rollback. Publish sau commit tránh trường hợp đó, nhưng process có thể chết sau commit và trước publish.

Transactional outbox giải quyết khoảng trống bằng cách ghi bản ghi nghiệp vụ và một outbox event trong cùng transaction database. Một publisher riêng đọc outbox và gửi message sau khi transaction đã commit. Nếu transaction rollback, cả dữ liệu nghiệp vụ và outbox event đều không tồn tại.

Publisher có thể gửi lặp nếu không biết chắc broker đã nhận message trước khi kết nối bị ngắt. Consumer cần idempotency hoặc deduplication theo event ID.

### 6.3. API thanh toán và hệ thống đối tác

Nếu ứng dụng gọi API thanh toán thành công rồi database rollback, transaction database không thể tự hoàn tiền. Có thể cần gọi API void hoặc refund để bù trừ. Nhưng thao tác bù trừ cũng có thể thất bại hoặc ở trạng thái chờ, nên cần lưu trạng thái quy trình và retry có kiểm soát.

Với API có hỗ trợ idempotency key, hãy dùng cùng một khóa cho các lần retry của cùng một ý định nghiệp vụ. Khi timeout, đừng lập tức gửi yêu cầu mới với khóa khác vì yêu cầu đầu có thể đã được xử lý.

### 6.4. File và object storage

Ghi file hoặc upload object không tự tham gia transaction SQL. Nếu upload thành công nhưng database rollback, có thể còn object mồ côi. Nếu database commit trước nhưng upload thất bại, bản ghi có thể trỏ đến object không tồn tại.

Một cách xử lý là upload vào vùng tạm với ID duy nhất, commit metadata và trạng thái pending, sau đó một worker promote object và cập nhật trạng thái. Tác vụ dọn dẹp có thể xóa object tạm hết hạn. Cách thiết kế cụ thể cần bảo đảm có thể retry và không xóa object đang được sử dụng.

## 7. Transaction trên nhiều database hoặc tài nguyên

Một transaction database thông thường chỉ quản lý một phạm vi tài nguyên được transaction manager kiểm soát. Nếu ứng dụng cập nhật hai database độc lập, rollback database thứ nhất không tự rollback database thứ hai.

### 7.1. Nhiều connection độc lập

Ví dụ:

1. Ghi đơn hàng vào database bán hàng và commit.
2. Ghi bản ghi kho vào database kho.
3. Bước ghi kho thất bại.

Database bán hàng đã commit nên không thể dùng rollback của database kho để xóa thay đổi ở database bán hàng. Ứng dụng cần thiết kế lại ranh giới hoặc thực hiện hành động bù trừ.

### 7.2. Distributed transaction và two-phase commit

Một số hệ thống hỗ trợ distributed transaction với transaction coordinator và các resource manager tham gia giao thức như two-phase commit (2PC). Coordinator yêu cầu các participant chuẩn bị, sau đó quyết định commit hoặc rollback theo giao thức.

2PC cần tất cả tài nguyên hỗ trợ và được cấu hình enlist đúng cách. Nó không tự xuất hiện chỉ vì ứng dụng gọi hai database trong cùng một phương thức. 2PC cũng có chi phí vận hành, khả năng khóa tài nguyên và yêu cầu xử lý coordinator failure.

Không nên tuyên bố rollback toàn cục nếu chỉ dùng hai connection JDBC độc lập. Hãy xác nhận transaction manager, driver, database và cấu hình thực tế trước khi dựa vào distributed transaction.

### 7.3. Saga và compensation

Trong hệ thống phân tán, Saga chia quy trình thành nhiều bước cục bộ đã commit riêng. Nếu một bước sau thất bại, hệ thống chạy các hành động bù trừ để đưa nghiệp vụ về trạng thái chấp nhận được.

Ví dụ đặt hàng:

1. Tạo order ở trạng thái pending.
2. Giữ tồn kho.
3. Thu tiền.
4. Xác nhận order.

Nếu thu tiền thất bại, hệ thống có thể giải phóng tồn kho và đánh dấu order payment_failed. Nếu đã thu tiền nhưng bước xác nhận thất bại, hệ thống có thể hoàn tiền hoặc đưa giao dịch vào trạng thái cần xử lý.

Compensation không phải rollback vật lý. Nó là một hành động nghiệp vụ mới, có thể có độ trễ, thất bại hoặc cần retry. Vì vậy, cần lưu trạng thái từng bước, idempotency key và bằng chứng thực thi.

## 8. Các ngoại lệ trong phạm vi database

Ngay cả bên trong một hệ quản trị cơ sở dữ liệu, không phải mọi thao tác đều có cùng hành vi rollback. Cần hiểu đặc tính của hệ quản trị, storage engine và loại câu lệnh.

### 8.1. DDL và implicit commit

Một số hệ quản trị hỗ trợ rollback cho nhiều thao tác DDL, trong khi một số hệ quản trị hoặc một số câu lệnh DDL có thể gây implicit commit hoặc không được phép chạy trong transaction. Ví dụ:

- PostgreSQL hỗ trợ transaction cho nhiều thao tác DDL thông thường, nhưng có một số lệnh không thể chạy trong transaction block.
- MySQL có nhiều câu lệnh DDL gây implicit commit; hành vi cụ thể phụ thuộc loại câu lệnh và phiên bản.
- Oracle có hành vi implicit commit trước và sau nhiều câu lệnh DDL.

Vì vậy, không nên giả định lệnh CREATE, ALTER hoặc DROP luôn được rollback như UPDATE/INSERT. Hãy kiểm tra tài liệu của đúng hệ quản trị và phiên bản mà pipeline sử dụng.

### 8.2. Storage engine không hỗ trợ transaction

Trong MySQL, chẳng hạn, bảng dùng storage engine không hỗ trợ transaction như MyISAM không có semantics rollback giống InnoDB. Một transaction có thể chứa thao tác trên nhiều bảng nhưng rollback không thể đảo ngược thay đổi của bảng nontransactional.

Test cần xác nhận engine và cấu hình bảng. Đừng chỉ kiểm tra rằng connection đã tắt autocommit rồi kết luận mọi thay đổi đều có thể rollback.

### 8.3. Sequence và bộ đếm

Một số cơ chế sinh ID không transactional theo cách người dùng thường mong đợi. Trong PostgreSQL, nextval lấy giá trị sequence và không hoàn trả giá trị đó khi transaction rollback. Vì vậy, ID có khoảng trống là điều bình thường.

Không nên viết test yêu cầu ID tăng liên tục hoặc không có gap sau rollback, trừ khi hệ thống có cơ chế riêng bảo đảm điều đó. Nên xác minh tính duy nhất và quan hệ dữ liệu thay vì dựa vào không có khoảng trống.

### 8.4. Trigger và thao tác phụ

Trigger ghi vào bảng khác trong cùng database và cùng transaction thường được rollback cùng transaction gọi trigger. Tuy nhiên, nếu trigger gọi chức năng ngoài database, ghi vào hệ thống khác hoặc sử dụng cơ chế transaction độc lập, tác động đó có thể nằm ngoài rollback hiện tại.

Hãy xem xét implementation trigger, stored procedure và extension của database. Không suy ra phạm vi rollback chỉ từ câu lệnh SQL mà ứng dụng gửi.

## 9. Lỗi trong quá trình commit và kết quả không xác định

Một trường hợp khó là client mất kết nối khi đang gửi COMMIT. Ứng dụng nhận timeout hoặc connection error và không biết database đã commit hay chưa. Có thể database đã commit nhưng phản hồi bị mất; cũng có thể commit chưa hoàn tất.

Không nên luôn retry bằng một yêu cầu mới. Nếu lần đầu đã commit, retry có thể tạo giao dịch trùng hoặc trừ tiền hai lần.

Một chiến lược an toàn hơn:

1. Gán idempotency key hoặc business request ID ổn định cho ý định nghiệp vụ.
2. Lưu trạng thái yêu cầu và khóa duy nhất trong database.
3. Khi kết nối mất trong lúc commit, truy vấn lại trạng thái bằng khóa đó.
4. Nếu giao dịch đã hoàn tất, trả lại kết quả đã lưu.
5. Nếu chưa có kết quả, chỉ retry theo quy tắc được thiết kế.
6. Nếu trạng thái vẫn không xác định, đưa vào reconciliation hoặc hàng đợi xử lý.

Một số lỗi như constraint violation hoặc serialization failure cho biết transaction không thể commit và thường cần rollback/retry theo chính sách. Deadlock cũng có thể khiến database hủy một transaction được chọn làm nạn nhân. Cần phân biệt lỗi chắc chắn không commit với kết quả không xác định do mất kết nối ở thời điểm nhạy cảm.

## 10. Transaction propagation và transaction độc lập

Trong framework như Spring, propagation quyết định một phương thức tham gia transaction hiện tại hay tạo transaction khác. Điều này ảnh hưởng trực tiếp đến phạm vi rollback.

Một số kiểu phổ biến:

- **REQUIRED:** tham gia transaction hiện tại nếu có; nếu chưa có thì tạo transaction mới.
- **REQUIRES_NEW:** tạm treo transaction hiện tại và tạo transaction độc lập mới.
- **NESTED:** nếu transaction manager hỗ trợ, có thể tạo savepoint trong transaction hiện tại.
- **SUPPORTS:** tham gia transaction nếu có; nếu không thì chạy không có transaction.

Ví dụ, phương thức ghi audit được đánh dấu REQUIRES_NEW có thể commit độc lập. Nếu transaction ngoài rollback, bản ghi audit vẫn có thể tồn tại. Đây có thể là chủ ý để lưu dấu vết thất bại, nhưng cũng có thể làm test ngạc nhiên nếu nghĩ rollback ngoài cùng sẽ xóa mọi bản ghi.

Trong kiểm thử, cần xác nhận transaction manager và propagation thực tế. Annotation @Transactional trên test không nhất thiết bao phủ mọi thao tác nếu ứng dụng dùng REQUIRES_NEW, thread khác hoặc transaction manager khác.

## 11. Thiết kế kiểm thử commit và rollback

Một test transaction tốt cần xác định rõ trạng thái trước, thao tác thực hiện, transaction nào quản lý nó và bằng chứng sau khi transaction kết thúc.

### 11.1. Kiểm tra đường commit

Test commit nên xác minh:

- Các thao tác cần thiết được thực hiện.
- Transaction commit thành công.
- Dữ liệu tồn tại khi đọc từ một transaction mới hoặc connection khác theo điều kiện isolation phù hợp.
- Các constraint và trạng thái nghiệp vụ đúng.
- Outbox event hoặc trạng thái side effect được ghi cùng transaction nếu thiết kế dùng outbox.

Không nên chỉ kiểm tra dữ liệu ngay trong cùng transaction chưa commit rồi kết luận commit hoạt động. Đọc lại từ một transaction mới giúp xác minh dữ liệu đã được xác nhận.

### 11.2. Kiểm tra đường rollback

Test rollback nên:

1. Ghi nhận trạng thái ban đầu.
2. Bắt đầu transaction.
3. Thực hiện một hoặc nhiều thay đổi.
4. Kích hoạt lỗi hoặc điều kiện rollback có chủ đích.
5. Xác nhận transaction đã rollback.
6. Đọc dữ liệu từ transaction mới để xác nhận thay đổi chưa commit không tồn tại.
7. Kiểm tra các side effect ngoài database có được ngăn chặn hoặc bù trừ theo thiết kế.

Không nên chỉ xác minh exception được ném. Exception có thể xảy ra sau khi một thao tác đã commit ở transaction độc lập. Hãy kiểm tra trạng thái thực tế của từng resource.

### 11.3. Test được bao bởi transaction tự rollback

Một số framework kiểm thử tự mở transaction trước test và rollback sau test để dữ liệu không tồn dư. Cách này hữu ích cho integration test, nhưng có giới hạn:

- Nó chỉ rollback thao tác tham gia transaction test đó.
- Nếu code dùng REQUIRES_NEW, transaction mới có thể commit độc lập.
- Nếu code chạy trên thread khác hoặc async worker, transaction test có thể không được truyền sang.
- Email, message, file hoặc API ngoài vẫn có thể tạo side effect.
- Nếu test cần xác minh commit thật, transaction bao ngoài có thể khiến thay đổi chưa được commit cho đến khi test kết thúc.

Vì vậy, test dùng transaction tự rollback không thay thế các test commit thực tế. Nên có test riêng xác minh commit và test khác xác minh rollback.

### 11.4. Ví dụ kiểm tra rollback bằng JDBC

~~~java
assertThrows(IllegalStateException.class, () -> {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            insertOrder(connection, "O-500");
            insertOrderLine(connection, "O-500", "P-20", 1);

            throw new IllegalStateException("Simulated failure");
        } catch (IllegalStateException error) {
            connection.rollback();
            throw error;
        }
    }
});

assertFalse(orderRepository.existsById("O-500"));
~~~

Ví dụ giả định orderRepository kiểm tra bằng connection/transaction mới sau khi connection trước đã rollback và đóng. Trong code thực tế, cần bảo đảm exception được xử lý đúng và assertion không vô tình dùng lại một transaction hoặc cache đang giữ trạng thái cũ.

## 12. Kiểm thử side effect ngoài transaction

Nếu rollback không bao phủ một side effect, test cần xác minh chính sách của ứng dụng đối với side effect đó.

### 12.1. Không gửi message khi transaction rollback

Với transactional outbox, test có thể:

- Bắt đầu quy trình nghiệp vụ.
- Gây lỗi trước commit.
- Xác nhận bản ghi nghiệp vụ không tồn tại.
- Xác nhận outbox event cũng không tồn tại.
- Xác nhận publisher không có event để phát.

Với publish trực tiếp, test cần xác minh ứng dụng không publish trước khi commit hoặc có cơ chế bù trừ phù hợp.

### 12.2. Kiểm tra publisher và consumer idempotent

Publisher có thể gửi cùng event nhiều lần khi retry. Consumer nên lưu event ID đã xử lý hoặc dùng khóa nghiệp vụ duy nhất để tránh áp dụng side effect trùng lặp.

Test nên gửi cùng event hai lần và xác minh kết quả nghiệp vụ chỉ được áp dụng một lần. Cũng nên kiểm tra trường hợp consumer crash sau khi ghi dữ liệu nhưng trước khi acknowledge message.

### 12.3. Kiểm tra compensation

Với API thanh toán hoặc hệ thống đối tác, test có thể mô phỏng:

- Gọi dịch vụ thành công nhưng ghi database thất bại.
- Timeout khiến kết quả API chưa xác định.
- Compensation thành công.
- Compensation thất bại và cần retry.
- Retry cùng idempotency key không tạo giao dịch trùng.

Không nên chỉ mock compensation thành công. Cần có integration test hoặc contract test cho cách hệ thống ghi nhận trạng thái và xử lý retry.

## 13. Quy trình điều tra khi rollback không như mong đợi

Khi dữ liệu vẫn còn sau rollback hoặc side effect đã xảy ra, kiểm tra theo thứ tự:

1. **Xác định connection:** các câu lệnh có dùng cùng connection không?
2. **Xác định transaction manager:** có cùng manager và resource không?
3. **Kiểm tra autocommit:** có câu lệnh nào đã tự commit trước khi rollback không?
4. **Kiểm tra propagation:** có REQUIRES_NEW hoặc transaction độc lập không?
5. **Kiểm tra thread:** thao tác có chạy trong async executor hoặc thread khác không?
6. **Kiểm tra database:** storage engine, DDL và câu lệnh có hỗ trợ rollback không?
7. **Kiểm tra side effect:** email, queue, file hoặc API có được gọi trước commit không?
8. **Kiểm tra savepoint:** rollback chỉ quay về savepoint hay đã rollback toàn transaction?
9. **Kiểm tra commit outcome:** kết nối có mất ngay lúc COMMIT khiến kết quả chưa xác định không?
10. **Kiểm tra cache/read path:** dữ liệu quan sát được có đến từ cache hoặc replica trễ không?

Ghi lại transaction ID nếu hệ thống cung cấp, connection/worker ID, thời điểm commit/rollback, request ID, event ID và log đã làm sạch. Thông tin này giúp phân biệt rollback không được gọi, rollback trên sai connection, commit độc lập và dữ liệu đọc từ nguồn khác.

## 14. Những sai lầm thường gặp

- **Cho rằng rollback hoàn tác mọi side effect:** email, message, file hoặc API bên ngoài vẫn có thể tồn tại.
- **Dùng autocommit cho quy trình nhiều bước:** câu lệnh đầu có thể đã commit trước khi câu lệnh sau thất bại.
- **Dùng connection khác nhưng nghĩ cùng transaction:** transaction không tự chia sẻ giữa các connection độc lập.
- **Bắt exception rồi tiếp tục commit:** transaction có thể chứa thay đổi một phần hoặc đã bị đánh dấu rollback-only.
- **Nhầm savepoint với transaction độc lập:** rollback to savepoint chỉ hủy phần sau điểm đánh dấu.
- **Dùng @Transactional test để chứng minh commit:** test framework có thể rollback transaction bao ngoài khi kết thúc.
- **Không kiểm tra propagation:** REQUIRES_NEW có thể commit độc lập với transaction ngoài.
- **Giả định DDL luôn rollback được:** hành vi phụ thuộc hệ quản trị và câu lệnh.
- **Đòi ID liên tục sau rollback:** sequence có thể tạo khoảng trống hợp lệ.
- **Retry commit timeout bằng request mới:** có thể tạo giao dịch trùng khi lần đầu đã commit.
- **Chỉ mock API bù trừ:** không kiểm tra được trạng thái retry và lỗi thực tế của quy trình phân tán.
- **Bỏ qua outbox/consumer idempotency:** message có thể mất hoặc được xử lý lặp.

## Checklist kiểm thử commit và rollback

- [ ] Ranh giới transaction và transaction manager đã được xác định.
- [ ] Các thao tác cần nguyên tử dùng đúng connection/resource.
- [ ] Autocommit được cấu hình có chủ đích.
- [ ] Đường commit xác minh dữ liệu từ transaction mới.
- [ ] Đường rollback xác minh thay đổi chưa commit không tồn tại.
- [ ] Savepoint được kiểm tra riêng nếu ứng dụng sử dụng.
- [ ] DDL và storage engine phù hợp với giả định rollback.
- [ ] Sequence hoặc ID generator không bị giả định phải hoàn nguyên.
- [ ] Transaction propagation và async/thread boundary đã được kiểm tra.
- [ ] Email, queue, file và API được xác định là side effect ngoài transaction.
- [ ] Outbox, idempotency hoặc compensation được kiểm thử khi cần.
- [ ] Lỗi mất kết nối trong lúc commit có quy trình xác định trạng thái.
- [ ] Test transaction tự rollback không thay thế test commit thật.
- [ ] Bằng chứng gắn với transaction, request và event ID để truy vết.
- [ ] CI thu thập log và report ngay cả khi transaction test thất bại.

## Kết luận

Commit xác nhận các thay đổi thuộc transaction; rollback hủy các thay đổi chưa commit trong cùng phạm vi giao dịch. Savepoint cho phép quay lui một phần nhưng không tạo transaction độc lập. Rollback không tự hoàn tác email, message, file, API, database khác hoặc các thao tác không transactional của hệ quản trị. Khi kiểm thử, cần xác định đúng connection, transaction manager, propagation, autocommit và ranh giới side effect. Kết hợp test commit/rollback với outbox, idempotency và compensation giúp quy trình nhiều hệ thống có thể phục hồi và truy vết khi một bước thất bại.
