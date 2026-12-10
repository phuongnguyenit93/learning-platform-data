# Commit, rollback và thay đổi dở dang khi xảy ra lỗi

Một thao tác nghiệp vụ có thể bao gồm nhiều thay đổi dữ liệu. Ví dụ, khi tạo đơn hàng, hệ thống có thể ghi đơn, ghi các dòng hàng, giữ tồn kho, tạo khoản thanh toán và phát sự kiện. Nếu lỗi xảy ra giữa các bước, hệ thống phải bảo đảm dữ liệu không rơi vào trạng thái mâu thuẫn. Đơn hàng không thể ở trạng thái đã thanh toán khi chưa có giao dịch thanh toán hợp lệ; tồn kho không thể bị giữ mà không có đơn tương ứng; một lần retry không được tạo thêm giao dịch ngoài ý muốn.

**Commit** xác nhận các thay đổi trong một transaction thành công. **Rollback** hủy các thay đổi chưa commit trong phạm vi transaction đó. Hai cơ chế này là nền tảng để bảo đảm tính nguyên tử của thao tác dữ liệu, nhưng không tự động hoàn tác mọi tác động đã xảy ra bên ngoài transaction, chẳng hạn email đã gửi, message đã phát hoặc yêu cầu đã được nhà cung cấp thanh toán xử lý.

Thiết kế kiểm thử cần xác định ranh giới transaction, điểm commit, các lỗi có thể xảy ra trước/trong/sau commit và những tác động phụ nằm ngoài transaction. Bài học này hướng dẫn cách kiểm tra dữ liệu sau commit hoặc rollback, phát hiện thay đổi dở dang, xử lý kết quả commit không rõ ràng và kiểm thử các cơ chế như outbox, compensation và idempotency.

Sau bài học, người học có thể:

- Giải thích transaction, commit, rollback và tính nguyên tử.
- Xác định ranh giới transaction và những thay đổi nằm ngoài ranh giới đó.
- Phân biệt lỗi trước commit, lỗi trong quá trình commit và mất phản hồi sau commit.
- Thiết kế test xác minh dữ liệu được lưu đầy đủ hoặc không được lưu một phần ngoài dự kiến.
- Kiểm tra rollback, savepoint, transaction lồng nhau và lỗi khi rollback.
- Kiểm thử tác động phụ qua message broker, email, payment provider và các dịch vụ khác.
- Đánh giá outbox, saga/compensation, retry và idempotency theo hợp đồng.
- Dùng failure injection và truy vết để xác định bước đầu tiên làm trạng thái sai lệch.

## 1. Transaction và ranh giới dữ liệu

Transaction là một đơn vị công việc gồm một hoặc nhiều thao tác dữ liệu được quản lý như một nhóm. Với transaction cơ sở dữ liệu thông thường, các thay đổi trong transaction được xác nhận bằng commit hoặc bị hủy bằng rollback.

Ví dụ chuyển tiền giữa hai tài khoản:

1. Đọc số dư tài khoản nguồn.
2. Kiểm tra số dư đủ.
3. Trừ tiền ở tài khoản nguồn.
4. Cộng tiền ở tài khoản đích.
5. Ghi giao dịch chuyển tiền.
6. Commit.

Nếu bước cộng tiền hoặc ghi giao dịch thất bại trước commit, transaction cần rollback để không chỉ trừ tiền ở tài khoản nguồn. Nếu cả ba thay đổi thuộc cùng một transaction và database thực thi đúng, trạng thái sau rollback phải giống trạng thái trước transaction đối với dữ liệu nghiệp vụ trong transaction đó.

### 1.1. Ranh giới transaction

Ranh giới transaction xác định những thao tác nào cùng được commit hoặc rollback. Không nên giả định mọi lệnh gọi trong một hàm hoặc một request HTTP đều nằm trong cùng transaction.

Ví dụ:

```text
HTTP request
  -> OrderService
      -> BEGIN DATABASE TRANSACTION
          -> INSERT order
          -> INSERT order_items
          -> UPDATE inventory reservation
      -> COMMIT
      -> publish message
      -> send email
  -> HTTP response
```

Trong sơ đồ này, thao tác publish message và gửi email xảy ra sau commit và nằm ngoài transaction database. Nếu gửi email thất bại, rollback transaction đã commit không thể tự xóa đơn hàng hoặc thu hồi email đã gửi. Cần có chính sách retry, outbox hoặc xử lý bù phù hợp.

### 1.2. Xác định các câu hỏi trước khi thiết kế test

- Transaction bắt đầu ở đâu và kết thúc ở đâu?
- Bảng hoặc tài nguyên nào được cập nhật trong transaction?
- Có thao tác nào tự động commit không?
- Có lời gọi dịch vụ ngoài nào xảy ra trước commit không?
- Message/email/payment được phát trước hay sau commit?
- Khi một bước thất bại, phần nào phải rollback?
- Khi client mất kết nối, server có thể đã commit hay chưa?
- Retry có thể lặp lại tác động nào?

Nếu chưa biết ranh giới transaction, rất khó viết expected result chính xác cho tình huống lỗi.

## 2. Atomicity và các thuộc tính ACID

Atomicity (tính nguyên tử) thường được diễn đạt là transaction thành công toàn bộ hoặc không để lại các thay đổi nghiệp vụ dở dang trong phạm vi transaction. Đây là thuộc tính trọng tâm khi kiểm thử commit và rollback.

ACID gồm bốn thuộc tính thường dùng để mô tả transaction cơ sở dữ liệu:

| Thuộc tính | Ý nghĩa | Góc kiểm thử |
|---|---|---|
| Atomicity | Các thay đổi trong transaction được áp dụng toàn bộ hoặc bị hủy | Lỗi giữa các câu lệnh không để lại một phần dữ liệu đã thay đổi |
| Consistency | Transaction giữ các ràng buộc và bất biến dữ liệu | Constraint, số dư, quan hệ khóa và quy tắc nghiệp vụ vẫn đúng |
| Isolation | Các transaction đồng thời không tạo kết quả trái mức cô lập được cam kết | Kiểm tra dirty read, lost update, write skew hoặc xung đột theo cấu hình |
| Durability | Sau commit thành công, thay đổi được lưu bền vững theo cam kết của hệ thống | Đọc lại sau commit hoặc sau khởi động lại theo phạm vi kiểm thử |

ACID là các thuộc tính liên quan nhưng không thay thế nhau. Một transaction có thể nguyên tử nhưng vẫn có lỗi nghiệp vụ; hoặc dữ liệu commit đúng nhưng hai transaction đồng thời tạo ra kết quả không nhất quán nếu logic và isolation không phù hợp.

### 2.1. Atomicity không có nghĩa toàn bộ request đều được rollback

Atomicity chỉ áp dụng trong ranh giới transaction được quản lý. Nếu một request gồm database transaction, gọi payment provider và gửi email, các thao tác này không tự động trở thành một transaction ACID duy nhất.

Ví dụ:

- Database đã commit đơn hàng.
- Payment provider đã thu tiền.
- Gửi email xác nhận bị lỗi.

Hệ thống không thể chỉ gọi rollback database để hoàn tác việc thu tiền bên ngoài. Nó cần quy tắc xử lý tiếp như retry email, ghi sự kiện cần gửi lại hoặc thực hiện thao tác bù nếu giao dịch thanh toán phải bị hủy.

### 2.2. Consistency cần được diễn đạt thành bất biến kiểm thử

Ví dụ bất biến:

- Tổng tiền đơn bằng tổng các dòng hàng và các khoản điều chỉnh theo quy tắc.
- Không có reservation tồn kho vượt lượng khả dụng.
- Mọi payment thành công tham chiếu tới đúng một đơn hợp lệ.
- Số dư không âm nếu sản phẩm không cho phép thấu chi.
- Bản ghi con không tồn tại nếu bản ghi cha chưa được tạo thành công.

Các bất biến này cần được kiểm tra sau commit và sau rollback, không chỉ kiểm tra response của API.

## 3. Commit và rollback hoạt động như thế nào?

### 3.1. Commit

Commit xác nhận các thay đổi của transaction. Sau commit thành công, các thay đổi trở thành trạng thái đã xác nhận theo semantics của database và cấu hình durability.

Ví dụ SQL minh họa:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 200000
WHERE account_id = 'A-01';

UPDATE accounts
SET balance = balance + 200000
WHERE account_id = 'A-02';

INSERT INTO transfers(transfer_id, from_account, to_account, amount)
VALUES ('TR-9001', 'A-01', 'A-02', 200000);

COMMIT;
```

Khi commit thành công, test cần xác minh cả hai số dư và bản ghi transfer. Chỉ kiểm tra số dư nguồn giảm là chưa đủ.

### 3.2. Rollback

Rollback hủy các thay đổi chưa commit trong transaction hiện tại:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 200000
WHERE account_id = 'A-01';

-- Một bước tiếp theo phát sinh lỗi.
ROLLBACK;
```

Sau rollback, số dư tài khoản nguồn phải trở về giá trị trước transaction, nếu thay đổi đó chưa được commit ở một transaction khác và không có tác động ngoài transaction.

### 3.3. Transaction tự động và auto-commit

Một số môi trường hoặc driver có chế độ auto-commit, trong đó mỗi câu lệnh được commit độc lập nếu không mở transaction tường minh. Khi đó, hai câu lệnh liên tiếp không mặc nhiên thuộc cùng một transaction.

Test cần xác nhận:

- Transaction có thực sự được mở không.
- Driver/framework có tự commit sau câu lệnh không.
- Exception có tự động rollback không hay ứng dụng phải gọi rollback.
- Connection có được trả về pool trong trạng thái sạch không.

Không suy ra transaction boundary chỉ từ việc code có một annotation hoặc một hàm service. Cần xác minh cấu hình và hành vi runtime phù hợp.

### 3.4. Savepoint và rollback một phần có chủ đích

Một transaction có thể tạo savepoint để rollback một phần thao tác trong khi giữ các thay đổi trước savepoint. Đây là rollback có phạm vi, không đồng nghĩa với việc để lại dữ liệu dở dang ngoài ý muốn.

```sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES ('ORD-10', 'DRAFT');

SAVEPOINT before_optional_note;

INSERT INTO order_notes(order_id, note)
VALUES ('ORD-10', 'Ghi chú tùy chọn');

-- Nếu ghi chú không hợp lệ:
ROLLBACK TO SAVEPOINT before_optional_note;

UPDATE orders SET status = 'READY' WHERE order_id = 'ORD-10';
COMMIT;
```

Nếu yêu cầu cho phép đơn được tạo mà không có ghi chú, expected result có thể là đơn `READY` được commit và ghi chú không tồn tại. Test phải dựa trên quy tắc này; không áp đặt rollback toàn transaction nếu thiết kế cho phép rollback tới savepoint.

## 4. Các điểm lỗi trong vòng đời transaction

Để thiết kế test, hãy chia lỗi theo thời điểm xảy ra so với commit.

### 4.1. Lỗi trước khi transaction bắt đầu

Ví dụ xác thực request thất bại hoặc không mở được kết nối database.

Expected result thường gồm:

- Không có thay đổi nghiệp vụ.
- Không có transaction đang mở bị bỏ quên.
- Lỗi được trả về hoặc xử lý theo hợp đồng.
- Không có tác động phụ nào được thực hiện sớm hơn dự kiến.

### 4.2. Lỗi sau một hoặc nhiều câu lệnh nhưng trước commit

Đây là vùng quan trọng để kiểm tra rollback. Ví dụ:

1. Insert đơn thành công.
2. Insert dòng hàng thành công.
3. Update tồn kho phát sinh lỗi.
4. Transaction rollback.

Expected result: không có đơn, dòng hàng hoặc thay đổi tồn kho nào còn tồn tại từ transaction thất bại, trừ các dữ liệu được ghi ngoài transaction theo thiết kế.

### 4.3. Lỗi trong quá trình commit

Lỗi có thể xảy ra khi database đang xử lý commit, connection bị ngắt hoặc client không nhận được kết quả xác nhận. Kết quả có thể không rõ ràng với ứng dụng: transaction có thể đã commit, chưa commit hoặc kết nối bị mất trước khi biết kết quả.

Không nên luôn kỳ vọng rollback khi client nhận exception tại thời điểm commit. Ứng dụng có thể không biết transaction đã được xác nhận hay chưa. Cần tra cứu trạng thái bằng định danh nghiệp vụ hoặc idempotency key trước khi quyết định retry.

### 4.4. Commit thành công nhưng response bị mất

Đây là tình huống khác với commit thất bại:

1. Server ghi dữ liệu và commit thành công.
2. Server tạo response.
3. Kết nối bị ngắt trước khi client nhận response.
4. Client thấy timeout và không biết thao tác đã thành công chưa.

Nếu client gửi lại request mà hệ thống không có idempotency, có thể tạo đơn hoặc giao dịch trùng. Test phải mô phỏng mất response sau commit và xác minh retry không nhân đôi tác động theo hợp đồng.

### 4.5. Lỗi sau commit ở tác động phụ

Ví dụ database commit đơn hàng thành công nhưng publish message hoặc gửi email thất bại. Database không nên bị rollback giả tạo sau khi đã commit. Hệ thống cần lưu trạng thái cần xử lý lại, retry hoặc phát sự kiện bền vững theo kiến trúc.

## 5. Thay đổi dở dang và trạng thái không nhất quán

Thay đổi dở dang (partial change) là tình huống chỉ một phần thao tác nghiệp vụ được áp dụng, khiến hệ thống vi phạm bất biến hoặc hợp đồng.

Ví dụ chuyển tiền:

| Dữ liệu | Trước thao tác | Trạng thái sai nếu lỗi giữa chừng |
|---|---:|---:|
| Số dư A | 1.000.000 | 800.000 |
| Số dư B | 500.000 | 500.000 |
| Bản ghi transfer | Không có | Không có |

Nếu hệ thống đã trừ tiền A nhưng chưa cộng tiền B và không rollback, tiền bị mất khỏi tổng số dư. Test cần phát hiện trạng thái này.

### 5.1. Các dạng partial change thường gặp

- Bản ghi cha đã tạo nhưng thiếu bản ghi con.
- Tồn kho đã trừ nhưng đơn hàng chưa được lưu.
- Đơn hàng đã chuyển `PAID` nhưng payment chưa thành công.
- Số dư nguồn đã giảm nhưng số dư đích chưa tăng.
- Database đã commit nhưng event không được phát.
- Event đã phát nhưng database rollback.
- Một số phần tử trong batch đã xử lý nhưng response báo thất bại toàn bộ.
- Retry tạo bản ghi hoặc giao dịch trùng.

### 5.2. Xác định bất biến trước khi test

Ví dụ với đơn hàng:

- Mỗi đơn đã commit phải có các dòng hàng hợp lệ.
- Tổng tiền đơn phải bằng tổng các dòng hàng cộng điều chỉnh theo quy tắc.
- Đơn `PAID` phải có payment thành công tương ứng.
- Reservation tồn kho phải liên kết với đơn hợp lệ.
- Một idempotency key chỉ tạo tối đa một kết quả nghiệp vụ theo chính sách.

Không chỉ kiểm tra một bảng. Partial change thường nằm giữa nhiều bản ghi hoặc nhiều hệ thống.

## 6. Thiết kế test xác minh commit thành công

Test commit thành công cần chứng minh toàn bộ thay đổi thuộc transaction đã được lưu và có thể quan sát từ một ngữ cảnh đọc phù hợp.

### 6.1. Không chỉ kiểm tra object trong bộ nhớ

Nếu service cập nhật một object trong bộ nhớ rồi trả về object đó, assertion trên object không chứng minh dữ liệu đã được commit vào database.

Nên đọc lại qua connection hoặc transaction mới, sau khi transaction ghi đã hoàn tất:

1. Chuẩn bị dữ liệu ban đầu.
2. Gọi operation tạo/cập nhật.
3. Xác nhận operation hoàn tất theo hợp đồng.
4. Đọc lại dữ liệu qua repository hoặc connection mới.
5. Kiểm tra tất cả bản ghi và quan hệ liên quan.

Với database có isolation hoặc replica lag, cần dùng nguồn đọc phù hợp để tránh nhầm độ trễ đọc với lỗi commit. Ghi rõ nếu test đọc từ primary hay replica.

### 6.2. Ví dụ test commit chuyển tiền

Giả sử:

- Tài khoản A ban đầu: 1.000.000.
- Tài khoản B ban đầu: 500.000.
- Chuyển: 200.000.

Expected result sau commit:

- A = 800.000.
- B = 700.000.
- Có đúng một transfer 200.000 liên kết A và B.
- Trạng thái transfer là `COMPLETED`.
- Tổng số dư hai tài khoản được bảo toàn nếu không có phí.

### 6.3. Ma trận assertion commit

| Thành phần | Assertion |
|---|---|
| Bản ghi chính | Tồn tại đúng một bản ghi |
| Bản ghi con | Đủ số lượng và liên kết đúng khóa ngoại |
| Giá trị tính toán | Tổng, số dư, thuế hoặc phí đúng |
| Trạng thái | Trạng thái cuối đúng theo quy trình |
| Quan hệ dữ liệu | Không có bản ghi mồ côi hoặc liên kết sai |
| Side effect được cam kết | Event/outbox hoặc reservation được ghi đúng |
| Khả năng đọc lại | Dữ liệu nhìn thấy sau commit theo consistency contract |

## 7. Thiết kế test xác minh rollback

Rollback test cần tạo lỗi sau khi ít nhất một thay đổi đã được thực hiện nhưng trước commit. Nếu lỗi xảy ra trước mọi câu lệnh ghi, test không chứng minh được rollback đã hoàn tác thay đổi.

### 7.1. Nguyên tắc

- Xác định chính xác điểm lỗi được tiêm vào.
- Xác nhận ít nhất một câu lệnh ghi trước điểm lỗi đã thực thi.
- Xác nhận transaction rollback hoặc bị hủy theo cơ chế đã định.
- Đọc lại dữ liệu bằng một transaction/connection mới.
- So sánh với snapshot trước thao tác.
- Kiểm tra không có side effect ngoài transaction trái với hợp đồng.

### 7.2. Ví dụ lỗi giữa transaction

Giả sử tạo đơn thực hiện:

```text
BEGIN
  INSERT order
  INSERT order_items
  UPDATE inventory
  INSERT payment_intent
COMMIT
```

Tiêm lỗi tại `UPDATE inventory` sau khi hai thao tác đầu đã thành công.

Expected result nếu tất cả nằm trong cùng transaction:

- Không có order mới.
- Không có order item mới.
- Tồn kho giữ nguyên.
- Không có payment intent mới.
- Không có event thành công được phát ngoài transaction.
- Connection được trả về pool ở trạng thái sử dụng được.

Nếu payment intent hoặc event được ghi ngoài transaction, expected result cần phản ánh kiến trúc thực và cơ chế bù. Không mặc định mọi dữ liệu đều rollback cùng database transaction.

### 7.3. Bảng test rollback theo điểm lỗi

| Test ID | Điểm lỗi | Thay đổi đã thực hiện trước lỗi | Expected result |
|---|---|---|---|
| TX-ROLL-01 | Sau insert order | Order đã insert trong transaction | Order không tồn tại sau rollback |
| TX-ROLL-02 | Sau insert order item | Order và item đã insert | Cả hai không tồn tại sau rollback |
| TX-ROLL-03 | Sau update inventory | Order, item và reservation đã thay đổi | Tất cả trở về snapshot ban đầu |
| TX-ROLL-04 | Sau insert payment intent | Nhiều bản ghi đã thay đổi | Không có thay đổi trong transaction còn tồn tại |
| TX-ROLL-05 | Exception trong bước tính toán trước commit | Một số thao tác ghi đã thực hiện | Rollback hoàn tất; lỗi được trả theo hợp đồng |

Mỗi test cần xác nhận điểm lỗi thực sự được kích hoạt. Nếu mock hoặc test double ném exception trước khi câu lệnh ghi được gửi, test chưa chứng minh rollback dữ liệu đã thay đổi.

## 8. Failure injection – chủ động tạo lỗi tại ranh giới

Failure injection là cách cố ý tạo lỗi ở một bước hoặc ranh giới cụ thể để quan sát khả năng phục hồi. Có thể dùng test hook, test double, proxy mạng, constraint, trigger hoặc công cụ fault injection phù hợp môi trường.

### 8.1. Những điểm có thể tiêm lỗi

- Trước khi mở transaction.
- Sau câu lệnh ghi đầu tiên.
- Giữa các thao tác ghi liên quan.
- Trước commit.
- Trong lúc commit hoặc khi mất kết nối tới database.
- Ngay sau commit nhưng trước khi trả response.
- Khi ghi outbox hoặc phát message.
- Khi downstream nhận request nhưng response bị mất.
- Khi retry hoặc compensation đang chạy.

### 8.2. Failure point phải có định danh rõ

Không nên chỉ ghi “mô phỏng lỗi database”. Hãy ghi điểm lỗi và trạng thái đã đạt:

```text
Failure point: sau khi INSERT order_items thành công,
trước UPDATE inventory.
Injection: test double của InventoryRepository ném lỗi xác định.
Precondition: order và order_items đã được ghi trong transaction.
Expected: rollback xóa cả order và order_items.
Evidence: snapshot DB trước/sau, transaction log và request ID.
```

### 8.3. Phân biệt lỗi được tiêm với lỗi tự nhiên

Failure injection giúp kiểm tra một tình huống có kiểm soát. Nó không thay thế test lỗi tự nhiên của database, mạng hoặc hệ thống ngoài. Với các ranh giới quan trọng, nên có cả test dùng lỗi được tiêm và test tích hợp trong môi trường gần thực tế.

## 9. Commit không rõ kết quả và mất phản hồi

Một trong những trường hợp khó nhất là client không biết transaction đã commit hay chưa.

### 9.1. Ba tình huống khác nhau

| Tình huống | Trạng thái server/database | Điều client quan sát | Hành động an toàn cần kiểm tra |
|---|---|---|---|
| Request chưa tới server | Chưa có transaction | Timeout/lỗi mạng | Có thể gửi lại theo chính sách |
| Server rollback trước commit | Không có thay đổi transaction | Lỗi response hoặc timeout | Retry có kiểm soát nếu lỗi cho phép |
| Server commit nhưng response mất | Thay đổi đã được xác nhận | Timeout/lỗi mạng | Tra cứu kết quả hoặc retry idempotent, không tạo tác động trùng |

Một exception ở client không chứng minh database rollback. Kết quả commit có thể không xác định từ góc nhìn client.

### 9.2. Test commit thành công nhưng response bị mất

1. Gửi request tạo giao dịch với idempotency key K.
2. Cho server xử lý và commit thành công.
3. Làm mất response trước khi client nhận.
4. Gửi lại cùng request và key K.
5. Đọc lại dữ liệu và kiểm tra số giao dịch.

Expected result nếu hợp đồng hỗ trợ idempotency:

- Chỉ một giao dịch nghiệp vụ được tạo.
- Retry trả kết quả tương đương hoặc tham chiếu kết quả đã tạo.
- Số dư, tồn kho hoặc trạng thái không bị thay đổi lần thứ hai.
- Cùng key nhưng payload khác được xử lý theo chính sách xung đột.

### 9.3. Tra cứu trạng thái trước khi retry

Nếu không có idempotency key, hệ thống có thể cần tra cứu theo request ID hoặc business key trước khi gửi lại. Test phải xác minh cách phân biệt “chưa xử lý” và “đã xử lý nhưng mất response”. Không tự động retry một thao tác tài chính khi trạng thái chưa rõ nếu điều đó có thể tạo giao dịch trùng.

## 10. Transaction và tác động phụ bên ngoài

Database transaction không thể tự rollback mọi hệ thống ngoài. Khi một workflow trải qua nhiều dịch vụ, cần xác định cách phối hợp và phục hồi.

Ví dụ quy trình đặt hàng:

```text
Order database transaction
  -> lưu order và order_items
  -> commit

Sau commit
  -> publish OrderCreated
  -> Inventory service giữ hàng
  -> Payment service thu tiền
  -> Notification service gửi email
```

Nếu bước payment thất bại sau khi order đã commit, hệ thống cần quy tắc nghiệp vụ để giữ đơn ở trạng thái chờ, hủy đơn, nhả reservation hoặc thử lại. Không thể giả định một rollback SQL sẽ hoàn tác các dịch vụ kia.

### 10.1. Kiểm tra tác động trước và sau commit

| Tác động | Nếu xảy ra trước commit | Nếu xảy ra sau commit |
|---|---|---|
| Ghi database cùng transaction | Có thể rollback cùng transaction | Đã được xác nhận; rollback cũ không còn tác dụng |
| Gửi email | Email không thể tự thu hồi bằng rollback | Cần retry/đính chính nếu gửi sai |
| Publish message | Consumer có thể xử lý trước khi DB commit, gây đọc thiếu dữ liệu | Có thể thất bại sau commit và cần phát lại |
| Gọi payment provider | Có thể đã thu tiền dù DB rollback | Cần đối soát hoặc compensation nếu trạng thái không khớp |
| Ghi log/audit ngoài transaction | Có thể còn lại sau rollback | Thường được giữ để điều tra |

Vị trí và semantics của từng tác động cần được xác nhận từ kiến trúc thực tế.

## 11. Transactional outbox

Transactional outbox là một mẫu thiết kế để đồng bộ thay đổi database với việc phát sự kiện. Thay vì commit dữ liệu rồi trực tiếp publish message trong một bước riêng dễ bị mất, ứng dụng ghi bản ghi nghiệp vụ và bản ghi outbox trong cùng một transaction.

Luồng khái quát:

```text
BEGIN
  INSERT order
  INSERT outbox_event
COMMIT

Outbox publisher
  -> đọc event chưa gửi
  -> publish message
  -> đánh dấu đã gửi hoặc lưu trạng thái xử lý
```

### 11.1. Vì sao outbox hữu ích?

- Nếu transaction rollback, cả order và outbox event đều không tồn tại.
- Nếu transaction commit, event cần phát đã được lưu bền vững trong outbox.
- Publisher có thể retry sau khi broker tạm thời không khả dụng.
- Có thể đối chiếu event với bản ghi nghiệp vụ.

Outbox không tự bảo đảm message chỉ được phát đúng một lần. Publisher có thể gửi thành công nhưng lỗi trước khi đánh dấu đã gửi; khi retry, message có thể được gửi lại. Consumer cần xử lý duplicate theo hợp đồng, thường bằng event ID hoặc idempotent handler.

### 11.2. Test outbox

| Test ID | Tình huống | Expected result |
|---|---|---|
| TX-OUT-01 | Tạo order và commit | Order và outbox event cùng tồn tại |
| TX-OUT-02 | Lỗi trước commit | Không có order và không có outbox event |
| TX-OUT-03 | Publisher/broker unavailable | Outbox event còn chờ; không mất event |
| TX-OUT-04 | Publish thành công nhưng đánh dấu gửi thất bại | Retry có thể phát lại; consumer không xử lý nghiệp vụ trùng |
| TX-OUT-05 | Event được gửi và xác nhận | Trạng thái outbox được cập nhật đúng |
| TX-OUT-06 | Event sai payload hoặc không xử lý được | Có trạng thái lỗi/parking theo chính sách; không âm thầm xóa |

### 11.3. Assertion quan trọng

- Order và outbox event được commit cùng nhau.
- Event chứa đúng ID, version và dữ liệu cần thiết.
- Publisher không đánh dấu gửi trước khi có xác nhận theo giao thức.
- Retry không làm mất event.
- Consumer xử lý event lặp an toàn.
- Trạng thái lỗi có thể quan sát và điều tra.

## 12. Saga và compensation

Saga là cách điều phối một workflow phân tán qua nhiều transaction cục bộ. Mỗi bước commit riêng; nếu bước sau thất bại, hệ thống có thể chạy một hành động bù (compensation) để đưa nghiệp vụ về trạng thái chấp nhận được.

Ví dụ đặt hàng:

1. Tạo đơn ở trạng thái `PENDING`.
2. Giữ tồn kho.
3. Thu tiền.
4. Xác nhận đơn.

Nếu thu tiền thất bại sau khi giữ tồn kho, compensation có thể nhả reservation và chuyển đơn sang `PAYMENT_FAILED` hoặc `CANCELLED`.

### 12.1. Compensation không phải rollback database

Rollback hủy thay đổi chưa commit trong transaction cục bộ. Compensation là một thao tác nghiệp vụ mới, được commit riêng để bù lại tác động đã xảy ra.

Ví dụ:

- Reservation tồn kho đã commit.
- Payment thất bại.
- Hệ thống gọi `releaseReservation`.

Đây không phải xóa lịch sử reservation bằng rollback; nó tạo một sự kiện/ghi nhận nhả hàng theo quy tắc.

### 12.2. Test saga

- Mỗi bước thành công thì trạng thái workflow chuyển đúng.
- Lỗi ở từng bước kích hoạt compensation phù hợp.
- Compensation được gọi đúng một lần hoặc idempotent khi retry.
- Compensation thất bại được ghi nhận và có thể retry/đối soát.
- Không đánh dấu workflow hoàn tất khi một bước bắt buộc chưa xong.
- Trạng thái trung gian được thể hiện rõ, không bị hiểu nhầm là thành công.

### 12.3. Ma trận lỗi và compensation

| Điểm lỗi | Tác động đã commit | Hành động bù mong đợi |
|---|---|---|
| Sau tạo order | Order `PENDING` | Hủy hoặc giữ chờ theo chính sách |
| Sau giữ tồn kho | Reservation tồn tại | Nhả reservation |
| Sau thu tiền nhưng trước xác nhận đơn | Payment đã thành công | Hoàn tiền hoặc tiếp tục hoàn tất theo quy tắc |
| Compensation nhả tồn thất bại | Reservation còn tồn tại | Ghi trạng thái cần retry/đối soát |

Expected result phải dựa trên chính sách đã xác nhận. Không phải mọi lỗi đều yêu cầu hoàn tác mọi bước; một số workflow có thể tiếp tục từ trạng thái chờ.

## 13. Kiểm thử idempotency và retry

Retry là một nguồn phổ biến gây thay đổi trùng lặp. Hệ thống cần xác định thao tác nào có thể lặp và cách nhận diện yêu cầu lặp.

### 13.1. Idempotency key

Với một operation hỗ trợ idempotency key:

- Lần đầu với key K: thực hiện thao tác và lưu kết quả.
- Gửi lại cùng key K và cùng payload: trả kết quả tương đương hoặc tham chiếu kết quả trước.
- Cùng key K nhưng payload khác: từ chối xung đột theo hợp đồng.
- Key mới: được xem là yêu cầu mới theo chính sách.

### 13.2. Ma trận retry

| Test | Thời điểm retry | Điều cần xác minh |
|---|---|---|
| TX-IDEM-01 | Sau response thành công | Không tạo tác động thứ hai khi cùng key |
| TX-IDEM-02 | Sau timeout trước khi biết kết quả | Tra cứu hoặc replay an toàn |
| TX-IDEM-03 | Sau commit nhưng response mất | Chỉ một thay đổi nghiệp vụ được lưu |
| TX-IDEM-04 | Cùng key, payload khác | Từ chối theo hợp đồng |
| TX-IDEM-05 | Retry compensation | Không nhả tồn/hoàn tiền lặp sai |
| TX-IDEM-06 | Hai request cùng key đồng thời | Chỉ một kết quả nghiệp vụ được tạo |

### 13.3. Không retry mọi lỗi

Lỗi validation hoặc lỗi nghiệp vụ thường không tự hết khi retry. Lỗi tạm thời có thể retry theo backoff. Lỗi commit không rõ kết quả cần tra cứu trước hoặc dùng idempotency. Chính sách phải dựa trên loại lỗi và hợp đồng operation.

## 14. Transaction lồng nhau, savepoint và rollback-only

Framework có thể hỗ trợ transaction lồng nhau hoặc propagation. Tuy nhiên, khái niệm “transaction lồng nhau” không phải lúc nào cũng là một transaction database độc lập bên trong transaction ngoài.

Các cơ chế thường gặp:

- **Join existing transaction:** hàm con tham gia transaction đang mở.
- **New transaction:** hàm con mở transaction độc lập theo cấu hình.
- **Savepoint/nested scope:** tạo điểm quay lui một phần trong transaction hiện tại.
- **Rollback-only:** đánh dấu transaction ngoài phải rollback khi kết thúc dù exception đã được bắt ở lớp trong.

### 14.1. Test propagation

Kiểm tra:

- Hàm con có tham gia đúng transaction hiện tại không.
- Exception trong hàm con có đánh dấu rollback-only không.
- Bắt exception có làm transaction ngoài vẫn commit ngoài dự kiến không.
- Transaction độc lập của hàm con có tồn tại sau khi transaction ngoài rollback không, nếu semantics yêu cầu.
- Savepoint rollback có giữ các thay đổi trước savepoint không.

### 14.2. Tránh hiểu nhầm do test framework

Một số test framework tự mở transaction cho mỗi test và rollback sau khi test kết thúc. Điều này tiện để cô lập dữ liệu nhưng có thể che việc service tự commit hoặc mở transaction sai. Với test cần xác minh durability, hãy kiểm soát rõ transaction của test và đọc lại bằng connection độc lập sau khi operation hoàn tất.

## 15. Isolation và lỗi khi có nhiều transaction đồng thời

Commit/rollback không thể được kiểm thử đầy đủ nếu bỏ qua các transaction chạy đồng thời. Isolation level quyết định những gì một transaction có thể quan sát từ transaction khác.

Một số hiện tượng cần hiểu:

- **Dirty read:** đọc dữ liệu chưa commit của transaction khác.
- **Non-repeatable read:** đọc cùng một dòng hai lần nhưng giá trị thay đổi do transaction khác commit.
- **Phantom read:** cùng truy vấn điều kiện nhưng tập dòng thay đổi do transaction khác commit.
- **Lost update:** một cập nhật ghi đè cập nhật khác.
- **Write skew:** các transaction riêng lẻ thỏa điều kiện đọc nhưng kết hợp lại vi phạm bất biến.

Khả năng xảy ra phụ thuộc database và isolation level thực tế. Không áp đặt rằng mọi database ở mọi mức isolation đều có cùng hành vi.

### 15.1. Ví dụ lost update

Số dư ban đầu là 1.000.000. Hai transaction cùng đọc số dư, mỗi transaction trừ 100.000 rồi ghi 900.000. Nếu cập nhật không được bảo vệ đúng, số dư cuối có thể là 900.000 thay vì 800.000.

Test cần điều khiển lịch xen kẽ:

1. T1 đọc 1.000.000.
2. T2 đọc 1.000.000.
3. T1 ghi 900.000 và commit.
4. T2 ghi 900.000 và commit.

Expected result tùy cơ chế khóa/version: một transaction có thể bị retry, bị từ chối xung đột hoặc cả hai được tuần tự hóa để số dư cuối là 800.000. Hợp đồng phải xác định hành vi.

### 15.2. Kiểm thử isolation

- Dùng hai connection độc lập.
- Điều khiển thứ tự bằng barrier/latch thay vì sleep tùy ý.
- Ghi nhận isolation level.
- Tạo dữ liệu ban đầu xác định.
- Kiểm tra trạng thái cuối từ connection thứ ba hoặc transaction mới.
- Xác minh transaction nào commit, rollback hoặc nhận conflict.
- Chạy test lặp lại để phát hiện flaky concurrency.

## 16. Batch operation và partial success

Một API batch có thể được thiết kế theo hai kiểu:

- **Atomic batch:** tất cả phần tử thành công hoặc toàn bộ batch rollback.
- **Partial success:** từng phần tử được xử lý độc lập; response báo kết quả từng phần tử.

Không mặc định batch luôn phải atomic. Expected result cần theo hợp đồng.

### 16.1. Ví dụ

Request gồm ba bản ghi A, B, C; bản ghi B không hợp lệ.

| Chính sách | Expected result |
|---|---|
| Atomic batch | Không có A, B hoặc C được lưu nếu một phần tử làm batch thất bại |
| Partial success | A và C có thể được lưu; B bị từ chối; response chỉ rõ từng kết quả |

### 16.2. Test cần bao phủ

- Tất cả phần tử hợp lệ.
- Một phần tử không hợp lệ ở đầu, giữa và cuối batch.
- Batch rỗng.
- Một phần tử lặp ID.
- Lỗi hệ thống giữa lúc xử lý batch.
- Timeout khi một phần tử đã được lưu.
- Retry toàn batch.
- Giới hạn kích thước và thứ tự kết quả.

Với partial success, kiểm tra mỗi phần tử đúng trạng thái và không có tác động dây chuyền ngoài hợp đồng. Với atomic batch, tiêm lỗi sau khi đã ghi một số phần tử và xác minh toàn bộ transaction rollback.

## 17. Failure matrix cho commit và rollback

Một ma trận giúp bảo đảm các điểm lỗi quan trọng đều có test.

| ID | Điểm lỗi | Transaction state dự kiến | Dữ liệu nghiệp vụ sau test | Kiểm tra bổ sung |
|---|---|---|---|---|
| TX-01 | Lỗi trước BEGIN | Chưa mở | Không đổi | Không có connection/transaction bị rò |
| TX-02 | Lỗi sau write đầu tiên | Đang mở rồi rollback | Trở về snapshot | Xác minh bằng connection mới |
| TX-03 | Lỗi giữa các write | Đang mở rồi rollback | Không có partial change | Kiểm tra mọi bảng liên quan |
| TX-04 | Lỗi trước COMMIT | Rollback | Không có thay đổi transaction | Side effect ngoài transaction không phát sinh |
| TX-05 | Commit thành công | Đã commit | Toàn bộ thay đổi tồn tại | Đọc lại và kiểm tra quan hệ dữ liệu |
| TX-06 | Mất kết nối trong commit | Kết quả có thể không rõ | Tra cứu trạng thái | Không retry mù |
| TX-07 | Commit xong, response mất | Đã commit | Thay đổi tồn tại một lần | Retry/idempotency |
| TX-08 | Publish event sau commit lỗi | DB đã commit | Bản ghi outbox chờ gửi hoặc workflow chờ xử lý | Retry publisher |
| TX-09 | Compensation thất bại | Các bước trước vẫn đã commit | Trạng thái cần phục hồi/đối soát | Retry compensation và cảnh báo |
| TX-10 | Rollback/cleanup lỗi | Có thể connection không sạch | Không để connection bẩn quay lại pool | Kiểm tra pool và trạng thái transaction |

## 18. Quy trình thiết kế test theo transaction boundary

1. **Vẽ luồng nghiệp vụ:** liệt kê thao tác ghi, đọc và tác động phụ theo thứ tự.
2. **Đánh dấu transaction boundary:** BEGIN, commit, rollback, savepoint và transaction độc lập.
3. **Phân loại side effect:** database cùng transaction, database khác, broker, payment, email hoặc file.
4. **Viết bất biến:** mô tả trạng thái dữ liệu hợp lệ trước và sau operation.
5. **Xác định điểm lỗi:** trước write, giữa các write, trước commit, trong commit và sau commit.
6. **Chọn failure injection:** tạo lỗi xác định ở từng điểm mà không làm nhiễm test khác.
7. **Xác minh commit/rollback:** đọc lại từ connection phù hợp và kiểm tra toàn bộ dữ liệu liên quan.
8. **Kiểm tra retry/compensation:** xác minh tác động trùng, trạng thái trung gian và khả năng phục hồi.
9. **Lưu bằng chứng:** request ID, transaction ID, snapshot, log, outbox/event ID và thời điểm.
10. **Truy vết và regression:** liên kết test với requirement, transaction boundary và defect đã phát hiện.

## 19. Mẫu test case commit/rollback

```markdown
## Test ID: TX-ROLL-03

- Requirement/Rule ID:
- Operation/API:
- Transaction boundary:
- Database/connection:
- Risk:

### Preconditions
- Dữ liệu ban đầu:
- Snapshot các bản ghi liên quan:
- Trạng thái tồn kho/số dư/trạng thái nghiệp vụ:
- Cấu hình isolation:

### Failure injection
- Điểm lỗi:
- Cơ chế tiêm lỗi:
- Xác nhận các write trước điểm lỗi đã thực thi:

### Expected result
- Transaction rollback hoặc kết quả theo contract:
- Bản ghi phải không tồn tại/giữ nguyên:
- Bản ghi được phép tồn tại:
- Side effect phải không xảy ra hoặc cần compensation:

### Assertions and evidence
- Đọc lại bằng connection mới:
- So sánh snapshot trước/sau:
- Kiểm tra bất biến:
- Request/transaction/correlation ID:
- Log và bằng chứng:
- Kết quả retry/recovery:
```

## 20. Những sai lầm thường gặp

**Chỉ kiểm tra response lỗi.** Response lỗi không chứng minh rollback đã hoàn tất. Đọc lại mọi dữ liệu liên quan sau transaction.

**Tiêm lỗi trước khi có thay đổi.** Test không chứng minh được rollback nếu chưa có write nào được thực hiện. Chọn điểm lỗi sau một thay đổi đã xác nhận.

**Đọc lại bằng cùng object trong bộ nhớ.** Object có thể giữ giá trị chưa commit. Dùng repository/connection mới phù hợp.

**Giả định rollback database thu hồi email hoặc payment.** Side effect bên ngoài không tự rollback. Cần retry, outbox hoặc compensation.

**Coi timeout là rollback.** Server có thể đã commit nhưng response bị mất. Tra cứu theo business key hoặc idempotency key.

**Không kiểm tra trạng thái connection sau rollback.** Connection lỗi hoặc transaction còn mở có thể bị trả về pool và làm nhiễm request sau.

**Không xác định semantics batch.** Batch có thể atomic hoặc partial success. Expected result phải theo hợp đồng.

**Bỏ qua retry và idempotency.** Retry có thể tạo giao dịch, event hoặc hoàn tiền trùng.

**Mock database trong test cần kiểm tra transaction thật.** Mock có thể xác minh lời gọi `commit()`/`rollback()` nhưng không chứng minh database thực sự giữ hoặc hủy dữ liệu đúng. Cần integration test với database thật hoặc instance test tương đương.

**Dùng sleep để điều khiển concurrency.** Sleep tạo test không ổn định. Dùng barrier, latch hoặc cơ chế đồng bộ xác định.

## 21. Checklist review test commit và rollback

- Transaction boundary đã được xác định từ implementation và hợp đồng chưa?
- Các write cùng transaction và side effect ngoài transaction đã được phân biệt chưa?
- Bất biến dữ liệu trước/sau operation có được ghi rõ không?
- Có test commit thành công và đọc lại dữ liệu đã commit không?
- Có tiêm lỗi sau ít nhất một write để xác minh rollback không?
- Tất cả bảng/bản ghi liên quan đã được kiểm tra sau rollback chưa?
- Có kiểm tra connection/transaction được dọn sạch không?
- Có test savepoint hoặc propagation nếu ứng dụng sử dụng không?
- Có test commit không rõ kết quả và response bị mất không?
- Retry có idempotent theo hợp đồng không?
- Outbox event có cùng commit với dữ liệu nghiệp vụ không?
- Consumer có xử lý message lặp an toàn không?
- Compensation có được kiểm tra cả thành công lẫn thất bại không?
- Có test batch atomic/partial success đúng semantics không?
- Có kiểm tra isolation và concurrency ở các operation rủi ro cao không?
- Bằng chứng có transaction ID, request ID và snapshot để truy vết không?

## 22. Tự kiểm tra kiến thức

1. Commit và rollback khác nhau như thế nào?
2. Vì sao response timeout không chứng minh transaction đã rollback?
3. Nếu lỗi xảy ra sau khi insert order nhưng trước khi update inventory trong cùng transaction, dữ liệu nào phải còn lại sau rollback?
4. Vì sao rollback database không thể thu hồi email đã gửi hoặc payment đã xử lý ở nhà cung cấp?
5. Transactional outbox giúp giải quyết khoảng trống nào giữa commit database và publish event?
6. Compensation khác rollback ở điểm nào?
7. Làm thế nào kiểm tra rollback thực sự thay đổi trạng thái database?
8. Vì sao batch test phải xác định atomic hay partial success?

**Gợi ý trả lời:**

1. Commit xác nhận các thay đổi trong transaction; rollback hủy các thay đổi chưa commit trong phạm vi transaction.
2. Server có thể đã commit thành công nhưng response bị mất trên đường về client. Client không biết kết quả chỉ từ timeout.
3. Nếu tất cả write thuộc cùng transaction và chưa commit, order và các thay đổi liên quan trong transaction phải không còn sau rollback; tồn kho giữ nguyên.
4. Vì các hệ thống ngoài transaction không tham gia rollback database. Cần retry, đối soát hoặc thao tác bù theo quy tắc.
5. Outbox ghi bản ghi nghiệp vụ và event trong cùng transaction, giúp event không bị mất khi DB commit thành công nhưng publisher/broker tạm thời lỗi.
6. Rollback hủy thay đổi chưa commit trong transaction; compensation là thao tác nghiệp vụ mới, được commit riêng để bù tác động đã xảy ra.
7. Tiêm lỗi sau một write, xác nhận lỗi được kích hoạt, rồi đọc lại bằng connection/transaction mới và so sánh snapshot trước/sau.
8. Vì một số batch yêu cầu toàn bộ thành công hoặc thất bại, trong khi batch khác cho phép từng phần tử thành công độc lập. Expected result và rollback khác nhau.

## 23. Ghi nhớ về commit, rollback và thay đổi dở dang

- Commit xác nhận thay đổi; rollback hủy thay đổi chưa commit trong transaction hiện tại.
- Atomicity chỉ bảo vệ các thao tác nằm trong cùng transaction boundary.
- Lỗi trước commit, lỗi trong commit và mất response sau commit là các tình huống khác nhau.
- Response timeout không chứng minh dữ liệu chưa được commit; cần tra cứu và retry an toàn.
- Rollback test phải tiêm lỗi sau khi có ít nhất một write và đọc lại bằng connection phù hợp.
- Kiểm tra toàn bộ bất biến và bản ghi liên quan, không chỉ status hoặc một bảng.
- Email, payment, message và dịch vụ ngoài không tự rollback cùng database.
- Outbox giúp phối hợp commit và publish; consumer vẫn cần xử lý duplicate.
- Saga compensation là thao tác bù riêng, không phải rollback transaction cũ.
- Kiểm tra idempotency, batch semantics, isolation, concurrency và cleanup tại các ranh giới rủi ro.
- Lưu transaction ID, request ID, snapshot và failure point để kết quả có thể tái lập và truy vết.
