# Phân biệt trạng thái dữ liệu trong bộ nhớ với dữ liệu đã lưu

Trong **VALIDATION_TESTING_TEST_DESIGN**, một thao tác cập nhật dữ liệu có thể làm đối tượng trong bộ nhớ thay đổi ngay lập tức, trong khi dữ liệu trong cơ sở dữ liệu vẫn giữ giá trị cũ. Sự khác biệt này dễ gây nhầm lẫn khi viết test: đọc lại cùng object có thể thấy giá trị mới và test pass, nhưng một request mới, một tiến trình khác hoặc lần khởi động tiếp theo lại đọc được dữ liệu cũ.

Trạng thái trong bộ nhớ (in-memory state) là dữ liệu đang tồn tại trong vùng nhớ của tiến trình, chẳng hạn object, entity được ORM quản lý, cache hoặc write buffer. Trạng thái đã lưu (persisted state) là dữ liệu đã được ghi qua ranh giới lưu trữ và có thể được đọc lại theo các bảo đảm của kho dữ liệu. Giữa hai trạng thái có thể có các bước như dirty tracking, flush, gửi câu lệnh SQL, commit transaction, cập nhật cache hoặc đồng bộ bất đồng bộ.

Thiết kế test cần xác định rõ đang kiểm tra trạng thái nào, ở thời điểm nào và qua đường đọc nào. Nếu chỉ đọc object đang nằm trong cùng bộ nhớ, test chưa chứng minh dữ liệu đã được lưu. Nếu chỉ kiểm tra một response thành công, test cũng chưa chứng minh transaction đã commit hoặc dữ liệu có thể được đọc sau khi tiến trình kết thúc.

Sau bài học, người học có thể:

- Phân biệt dữ liệu trong object, cache, write buffer và dữ liệu đã lưu.
- Mô tả vòng đời cập nhật từ thay đổi trong bộ nhớ tới commit.
- Phân biệt flush, commit, rollback và đồng bộ bất đồng bộ.
- Chọn điểm quan sát phù hợp để xác minh dữ liệu đã được lưu.
- Thiết kế test cho insert, update, delete và transaction.
- Kiểm tra rollback, lỗi giữa chừng, read-after-write và khả năng đọc sau khi tạo context mới.
- Nhận diện cache, read replica và eventual consistency có thể làm kết quả đọc khác nhau.
- Xác minh tính nguyên tử, cô lập và các bất biến dữ liệu ở đúng lớp kiểm thử.
- Truy vết test từ yêu cầu lưu trữ tới trạng thái, transaction và bằng chứng.

## 1. Hai trạng thái dữ liệu cần phân biệt

Một ứng dụng thường có nhiều bản biểu diễn của cùng một dữ liệu. Ví dụ, khi người dùng đổi địa chỉ giao hàng, giao diện có thể cập nhật object ngay, nhưng request lưu địa chỉ chưa được gửi hoặc transaction chưa commit.

### Trạng thái trong bộ nhớ

Trạng thái trong bộ nhớ có thể nằm ở:

- Object hoặc cấu trúc dữ liệu trong tiến trình.
- Entity được ORM theo dõi trong persistence context hoặc identity map.
- Cache ứng dụng.
- Cache cấp request hoặc session.
- Write buffer chờ flush.
- Dữ liệu tạm trong một transaction chưa commit.
- Model tham chiếu được dùng trong test.

Thay đổi trong bộ nhớ có thể nhìn thấy ngay trong cùng tiến trình. Điều đó không có nghĩa thay đổi đã được lưu bền vững.

### Trạng thái đã lưu

Trạng thái đã lưu là dữ liệu đã vượt qua cơ chế ghi của kho dữ liệu theo hợp đồng của hệ thống. Tùy công nghệ, điều này có thể bao gồm:

- Câu lệnh ghi đã được thực thi.
- Transaction đã commit.
- Ràng buộc và kiểm tra dữ liệu đã được áp dụng.
- Kho dữ liệu xác nhận ghi thành công theo cấu hình durability.
- Dữ liệu có thể được đọc qua một kết nối hoặc context mới.

Không nên hiểu persisted state đơn giản là “đã gọi save”. Một hàm save có thể chỉ cập nhật object hoặc đánh dấu entity dirty; thao tác ghi thực tế có thể xảy ra muộn hơn.

### Bảng so sánh

| Khía cạnh | In-memory state | Persisted state |
|---|---|---|
| Vị trí | RAM của tiến trình hoặc cache | Database, file store hoặc kho bền vững |
| Thời điểm thay đổi | Có thể ngay khi gán thuộc tính | Sau khi ghi và đạt điều kiện commit theo hợp đồng |
| Phạm vi nhìn thấy | Thường trong context hoặc tiến trình hiện tại | Các context/tiến trình được phép đọc |
| Vòng đời | Có thể mất khi tiến trình kết thúc | Được giữ theo chính sách lưu trữ và durability |
| Kiểm tra phù hợp | Đọc object hoặc state của context | Đọc qua context/kết nối mới hoặc API độc lập |
| Rủi ro | Test pass dù chưa lưu | Đọc stale data do replica/cache hoặc isolation |

### Một ví dụ đơn giản

~~~text
order = repository.findById("ORD-100")
order.status = "CONFIRMED"

assert order.status == "CONFIRMED"
~~~

Assertion trên chỉ chứng minh object trong bộ nhớ có status mới. Nó không chứng minh repository đã ghi dữ liệu.

Một kiểm tra mạnh hơn:

~~~text
orderService.confirm("ORD-100")

newContext = createPersistenceContext()
savedOrder = newContext.findById("ORD-100")

assert savedOrder.status == "CONFIRMED"
~~~

Đọc qua context mới giúp tránh chỉ đọc lại object đã được thay đổi trong identity map. Với hệ thống dùng replica hoặc cache, cần xác định đường đọc nào là nguồn có thẩm quyền cho assertion.

## 2. Vòng đời một thay đổi dữ liệu

Một thao tác cập nhật thường đi qua nhiều bước. Test cần biết bước nào đã xảy ra và bước nào là điều kiện để dữ liệu được xem là đã lưu.

### Các bước thường gặp

1. **Load:** đọc dữ liệu từ kho lưu trữ hoặc cache.
2. **Modify:** thay đổi object trong bộ nhớ.
3. **Track:** ORM hoặc unit of work ghi nhận entity đã thay đổi.
4. **Flush:** đẩy các thay đổi đang chờ xuống database hoặc gửi câu lệnh ghi.
5. **Commit:** xác nhận transaction thành công.
6. **Publish/update:** cập nhật cache, phát event hoặc đồng bộ sang hệ thống khác theo kiến trúc.
7. **Read back:** đọc lại qua context hoặc đường đọc mới để xác minh.

Không phải hệ thống nào cũng có đúng các bước hoặc thuật ngữ này. Một số repository ghi ngay; một số ORM tự flush trước truy vấn; một số hệ thống dùng event sourcing hoặc ghi bất đồng bộ. Hãy dùng mô hình thực tế của ứng dụng.

### Dirty tracking

Dirty tracking là cơ chế nhận biết entity đã thay đổi so với trạng thái ban đầu. Ví dụ:

~~~text
order = context.load("ORD-100")
order.status = "CONFIRMED"

context.hasChanges(order) == true
~~~

Entity có thể đang dirty nhưng chưa được ghi. Test dirty tracking phù hợp với unit hoặc persistence-context test, nhưng không thay thế test xác minh dữ liệu đã commit.

### Flush

Flush thường gửi các thay đổi đang chờ tới database trong transaction hiện tại. Tuy nhiên, flush không nhất thiết commit transaction. Các thay đổi vẫn có thể bị rollback.

Ví dụ:

~~~text
begin transaction
update order.status = "CONFIRMED"
flush

read within same transaction
assert status == "CONFIRMED"

rollback
~~~

Sau rollback, trạng thái đã flush có thể không còn trong database. Vì vậy, test chỉ đọc sau flush trong cùng transaction chưa chứng minh dữ liệu được commit.

### Commit

Commit kết thúc transaction thành công theo cơ chế của kho dữ liệu. Sau commit, một transaction mới có thể đọc dữ liệu đã ghi theo isolation và consistency model của hệ thống.

Commit thành công thường là mốc quan trọng để xác nhận persistence, nhưng vẫn cần hiểu:

- Hệ thống có ghi qua replica không?
- Cache có thể trả dữ liệu cũ không?
- Commit acknowledgement bảo đảm mức durability nào?
- Event hoặc tác vụ đồng bộ có chạy sau commit không?

Không gộp “database đã commit” với “mọi dịch vụ khác đã cập nhật”.

### Rollback

Rollback hủy các thay đổi thuộc transaction chưa commit. Test cần xác minh cả dữ liệu đã lưu và trạng thái object trong bộ nhớ sau rollback, vì object trong context có thể vẫn giữ giá trị đã sửa tùy ORM.

Không tái sử dụng context sau rollback nếu trạng thái của nó không còn đáng tin cậy theo framework. Tạo context mới để xác minh dữ liệu trong kho.

## 3. Cách chọn điểm quan sát trong test

Điểm quan sát quyết định test chứng minh được điều gì. Một assertion đúng ở sai tầng có thể tạo cảm giác an toàn giả.

### Quan sát object trong cùng context

Phù hợp để kiểm tra:

- Logic cập nhật thuộc tính.
- Tính toán trong bộ nhớ.
- Dirty tracking.
- Kết quả của một domain method.
- State transition trước khi lưu.

Không đủ để chứng minh:

- SQL đã được gửi.
- Transaction đã commit.
- Ràng buộc database đã được áp dụng.
- Tiến trình khác có thể đọc dữ liệu.
- Dữ liệu còn tồn tại sau restart.

### Quan sát qua context mới

Tạo persistence context hoặc unit of work mới để tránh identity map trả lại cùng object:

~~~text
service.updateCustomer("CUS-10", newAddress)

contextA.close()
contextB = newContext()
customer = contextB.findById("CUS-10")

assert customer.address == newAddress
~~~

Đây là bằng chứng tốt hơn cho dữ liệu đã commit trong database chính. Nếu contextB vẫn dùng cache cấp ứng dụng hoặc đọc replica, cần làm rõ nguồn dữ liệu.

### Quan sát qua kết nối hoặc client độc lập

Đối với kiểm thử tích hợp quan trọng, có thể đọc bằng kết nối database riêng hoặc gọi API đọc độc lập. Cách này giúp tránh chia sẻ persistence context hoặc object cache với đường ghi.

Không nhất thiết truy vấn trực tiếp database trong mọi test. Hãy chọn đường đọc phù hợp với hợp đồng cần bảo vệ và tránh phụ thuộc schema nội bộ nếu test ở cấp API.

### Quan sát sau khi khởi động lại

Nếu yêu cầu là dữ liệu phải tồn tại sau khi tiến trình dừng và khởi động lại, test cần:

1. Ghi dữ liệu.
2. Xác nhận commit.
3. Đóng context hoặc tiến trình theo môi trường kiểm thử.
4. Khởi tạo lại ứng dụng hoặc client.
5. Đọc dữ liệu qua đường độc lập.

Đây là kiểm tra persistence qua vòng đời tiến trình. Nó phù hợp với dữ liệu quan trọng, file store hoặc cấu hình cần tồn tại sau restart.

### Chọn điểm quan sát theo mục tiêu

| Mục tiêu | Điểm quan sát |
|---|---|
| Domain method đổi thuộc tính đúng | Object trong bộ nhớ |
| ORM đánh dấu entity dirty | Persistence context |
| SQL hoặc ghi được thực hiện | Database/test instrumentation |
| Transaction commit | Transaction boundary và đọc từ transaction mới |
| Dữ liệu tồn tại sau restart | Khởi động lại và đọc độc lập |
| Cache được làm mới | Đọc qua cache path sau invalidation/update |
| Replica hội tụ | Đọc replica sau điều kiện hội tụ đã quy định |

## 4. Test insert, update và delete

Các thao tác ghi khác nhau có thể có những điểm dễ lỗi khác nhau.

### Insert

Test insert nên xác minh:

- Bản ghi mới chưa tồn tại trước thao tác.
- Dữ liệu hợp lệ được tạo.
- ID hoặc khóa được sinh theo hợp đồng.
- Giá trị mặc định được áp dụng đúng.
- Ràng buộc unique và foreign key được tuân thủ.
- Sau commit, context mới đọc được đúng bản ghi.
- Nếu insert thất bại, không để lại bản ghi một phần ngoài hợp đồng.

Ví dụ:

~~~text
given:
    no customer with email "a@example.test"

when:
    customerService.register(email, name)

then:
    newContext.findByEmail(email) exists
    savedCustomer.name == name
    savedCustomer.status == "PENDING"
~~~

Nếu trạng thái PENDING là giá trị mặc định theo yêu cầu, cần kiểm tra nó từ dữ liệu đã lưu, không chỉ từ object vừa được tạo.

### Update

Test update nên xác minh:

- Trường được phép thay đổi được lưu.
- Trường không được phép thay đổi vẫn giữ nguyên.
- UpdatedAt hoặc version tăng theo hợp đồng.
- Concurrent update được xử lý đúng.
- Không ghi đè dữ liệu khác do mapping hoặc partial update sai.
- Sau commit, đọc mới thấy giá trị cập nhật.

Ví dụ:

~~~text
customerService.changeAddress("CUS-10", "Address B")

saved = freshContext.findById("CUS-10")
assert saved.address == "Address B"
assert saved.email == originalEmail
~~~

### Delete

Delete có thể là xóa vật lý hoặc xóa mềm. Test cần xác định:

- Bản ghi có còn tồn tại trong kho không?
- API đọc thông thường có trả về bản ghi không?
- Cờ deletedAt hoặc trạng thái INACTIVE có được lưu không?
- Quan hệ con được cascade, giữ lại hoặc từ chối ra sao?
- Xóa thất bại có khôi phục trạng thái không?

Không kết luận delete thành công chỉ vì object trong bộ nhớ đã bị loại khỏi collection.

## 5. Transaction: commit, rollback và tính nguyên tử

Transaction gom nhiều thay đổi thành một đơn vị theo các bảo đảm của kho dữ liệu. Tính nguyên tử (atomicity) yêu cầu transaction được áp dụng toàn bộ hoặc không áp dụng phần nào trong phạm vi transaction.

### Ví dụ chuyển tiền

Một giao dịch chuyển 100.000 từ tài khoản A sang B cần:

~~~text
begin transaction
    A.balance = A.balance - 100000
    B.balance = B.balance + 100000
commit
~~~

Bất biến:

~~~text
balanceA + balanceB == originalBalanceA + originalBalanceB
~~~

Sau commit, cả hai thay đổi phải được nhìn thấy. Nếu bước cập nhật B thất bại và transaction rollback, số dư A phải giữ nguyên như trước.

### Test commit thành công

1. Tạo hai tài khoản với số dư đã biết.
2. Gọi transfer.
3. Chờ kết quả commit thành công.
4. Mở context mới.
5. Đọc cả hai tài khoản.
6. Xác minh số dư mới và tổng số dư được bảo toàn.

Không chỉ kiểm tra object A và B trong context đã thực hiện phép chuyển.

### Test rollback khi lỗi giữa chừng

Giả lập hoặc tạo lỗi tại bước cập nhật tài khoản nhận:

1. Bắt đầu transaction.
2. Trừ tiền tài khoản A.
3. Gây lỗi khi cộng tiền vào B.
4. Xác minh transaction rollback.
5. Mở context mới và đọc cả hai tài khoản.

Expected:

- A có số dư ban đầu.
- B có số dư ban đầu.
- Không có transfer record ở trạng thái thành công nếu hợp đồng yêu cầu transaction nguyên tử.
- Không có event thành công được phát trái thời điểm commit.

### Kiểm tra transaction boundary

Một lỗi phổ biến là transaction kết thúc quá sớm:

~~~text
debit A
commit
credit B
commit
~~~

Nếu credit B thất bại, tiền đã bị trừ khỏi A nhưng chưa được cộng vào B. Test cần kích hoạt lỗi giữa hai bước và kiểm tra bất biến toàn cục.

Không phải mọi quy trình phân tán đều có thể dùng một database transaction duy nhất. Với saga hoặc quy trình bù trừ, expected phải theo hợp đồng: trạng thái trung gian, compensation record và eventual consistency có thể được chấp nhận.

## 6. Read-after-write và khả năng đọc dữ liệu mới

Read-after-write mô tả hành vi đọc sau một lần ghi. Cần phân biệt đọc trong cùng transaction, đọc từ database chính, đọc từ replica và đọc qua cache.

### Đọc trong cùng transaction

Transaction thường có thể đọc lại thay đổi của chính nó trước commit. Đây là read-your-writes trong transaction. Nó không chứng minh transaction đã commit cho các transaction khác.

### Đọc từ transaction mới

Sau commit, mở transaction mới để đọc. Đây là cách kiểm tra tốt cho khả năng nhìn thấy dữ liệu đã commit trong database chính, tùy isolation level và nguồn đọc.

### Đọc từ replica

Nếu hệ thống dùng read replica bất đồng bộ, replica có thể chưa nhận thay đổi ngay sau commit. Test cần phân biệt:

- Hợp đồng yêu cầu đọc mới ngay từ primary.
- Hợp đồng cho phép replica lag trong một khoảng thời gian.
- Hệ thống có cơ chế read-your-writes routing hoặc session consistency.

Không đặt assertion rằng replica phải cập nhật tức thì nếu kiến trúc không cam kết điều đó.

### Đọc qua cache

Cache có thể:

- Được cập nhật cùng lúc với ghi.
- Bị invalidation sau commit.
- Hết hạn theo TTL.
- Được cập nhật bất đồng bộ.
- Giữ giá trị cũ nếu invalidation thất bại.

Test cần xác định cache là một phần của hợp đồng hay chỉ là tối ưu triển khai. Nếu người dùng phải nhìn thấy dữ liệu mới ngay, cần test hành vi quan sát qua API/UI sau update. Nếu cache có thời gian hội tụ được chấp nhận, kiểm tra trong giới hạn đó.

### Ma trận đọc sau ghi

| Đường đọc | Điều cần xác minh | Lưu ý |
|---|---|---|
| Cùng object | Thay đổi trong RAM | Không chứng minh persistence |
| Cùng context | Read-your-writes trong context | Có thể trả identity map |
| Context mới, primary | Dữ liệu đã commit | Phù hợp xác minh database |
| Replica | Tính nhất quán theo replication contract | Có thể có độ trễ |
| Cache | Invalidation hoặc refresh | Có thể stale theo TTL |
| Sau restart | Dữ liệu tồn tại qua vòng đời tiến trình | Cần môi trường kiểm soát |

## 7. ORM, identity map và write-behind

ORM thường che giấu một phần chi tiết lưu trữ. Điều này tiện cho ứng dụng nhưng có thể khiến test đọc nhầm trạng thái.

### Identity map

Identity map giữ một instance cho mỗi entity key trong persistence context. Nếu test gọi findById lần thứ hai trong cùng context, ORM có thể trả lại object đang được quản lý thay vì đọc lại database.

Ví dụ:

~~~text
context = newContext()
order = context.findById("ORD-100")
order.status = "CONFIRMED"

again = context.findById("ORD-100")

assert again.status == "CONFIRMED"
~~~

Assertion có thể pass chỉ vì again và order là cùng instance. Để xác minh database, flush/commit theo hợp đồng, đóng context và đọc bằng context mới.

### Write-behind hoặc deferred write

Một số ORM chỉ gửi SQL khi flush, commit hoặc trước một truy vấn nhất định. Vì vậy:

- Gán thuộc tính không đồng nghĩa SQL đã chạy.
- Save có thể chỉ đánh dấu entity.
- Flush không đồng nghĩa commit.
- Commit có thể tự flush trước khi hoàn tất.

Test cần dùng API và semantics của framework thực tế, không suy ra từ tên method.

### First-level và second-level cache

First-level cache thường gắn với persistence context; second-level cache có thể chia sẻ giữa nhiều context. Một context mới chưa chắc loại bỏ mọi cache.

Khi cần xác minh dữ liệu database:

- Tắt hoặc bypass cache nếu harness hỗ trợ.
- Dùng đường đọc có nguồn rõ ràng.
- Xác minh cache invalidation riêng nếu đó là yêu cầu.
- Không coi một lần đọc qua cache là bằng chứng duy nhất về persistence.

## 8. Cache, replica và eventual consistency

Hệ thống phân tán có thể cập nhật nhiều bản sao dữ liệu theo thời gian. Một thao tác ghi thành công ở nguồn chính không đồng nghĩa mọi consumer hoặc read model đã cập nhật ngay.

### Eventual consistency

Eventual consistency cho phép các bản sao hội tụ nếu không có cập nhật mới và quá trình đồng bộ hoàn tất. Test nên xác định:

- Trạng thái ban đầu.
- Sự kiện kích hoạt đồng bộ.
- Điều kiện được xem là hội tụ.
- Giới hạn thời gian hoặc retry theo hợp đồng.
- Hành vi khi đồng bộ thất bại.

Không dùng sleep cố định nếu có thể chờ một điều kiện quan sát được. Ví dụ, chờ read model có version bằng hoặc lớn hơn version của bản ghi nguồn.

### Test stale read

1. Đọc bản ghi và ghi nhận version cũ.
2. Cập nhật bản ghi ở nguồn chính.
3. Đọc qua replica hoặc cache.
4. Quan sát version và giá trị.
5. Chờ điều kiện hội tụ theo hợp đồng.
6. Xác minh giá trị mới sau hội tụ.

Nếu hợp đồng yêu cầu read-your-writes, stale read ngay sau ghi là lỗi. Nếu hợp đồng cho phép độ trễ, test phải đánh giá trong giới hạn đã công bố.

### Cache invalidation

Test:

- Update làm cache được invalidated hoặc refreshed theo thiết kế.
- Delete không để cache tiếp tục trả dữ liệu đã xóa ngoài thời hạn cho phép.
- Lỗi invalidation được retry hoặc có cơ chế phục hồi.
- Cache key có bao gồm tenant hoặc scope cần thiết.
- Một người dùng không nhận dữ liệu cache của người khác.

### Không gộp persistence và propagation

Hai điều kiện khác nhau:

- Dữ liệu đã commit ở database chính.
- Dữ liệu đã được truyền tới cache, replica, search index hoặc dịch vụ khác.

Có thể cần hai test hoặc hai assertion với thời điểm khác nhau.

## 9. Xác minh sau khi đóng context hoặc khởi động lại

Đối với dữ liệu phải tồn tại lâu dài, test cần chứng minh nó không chỉ nằm trong RAM của tiến trình.

### Đóng và mở context

Đây là cách nhẹ để loại bỏ identity map:

1. Ghi dữ liệu.
2. Commit.
3. Đóng persistence context.
4. Tạo context mới.
5. Đọc dữ liệu.

### Khởi động lại ứng dụng

Dùng khi yêu cầu liên quan tới:

- Dữ liệu cấu hình phải tồn tại sau restart.
- Tác vụ nền phải phục hồi trạng thái.
- Outbox hoặc job queue phải tiếp tục xử lý.
- File metadata hoặc bản ghi upload phải còn liên kết.
- Không được mất dữ liệu đã xác nhận commit.

Test cần cô lập database hoặc namespace để không ảnh hưởng dữ liệu của môi trường khác.

### Phân biệt mất dữ liệu với chưa đồng bộ

Sau restart, dữ liệu có thể chưa xuất hiện ở read model do đồng bộ bất đồng bộ. Cần đọc nguồn chính hoặc chờ hội tụ theo hợp đồng trước khi kết luận mất dữ liệu.

### Kiểm tra durability trong phạm vi thực tế

Durability phụ thuộc cấu hình database, replication, storage và xác nhận commit. Một integration test ứng dụng không thể chứng minh mọi kịch bản mất điện hoặc hỏng ổ đĩa. Hãy mô tả chính xác mức bảo đảm mà test đang xác minh.

## 10. Xử lý lỗi ghi và tính nhất quán của object trong bộ nhớ

Khi lưu thất bại, object trong bộ nhớ có thể vẫn giữ dữ liệu mới dù database đã rollback. Test cần kiểm tra cả hai phía và cách ứng dụng xử lý context.

### Ví dụ update thất bại

~~~text
customer = context.load("CUS-10")
customer.address = "Address B"

context.commit()  // throws persistence error
~~~

Sau lỗi:

- Database có thể vẫn giữ Address A.
- Object customer trong RAM có thể vẫn giữ Address B.
- Context có thể ở trạng thái lỗi hoặc không thể tiếp tục dùng.

Không khẳng định object tự động quay lại giá trị cũ nếu framework không cam kết. Ứng dụng cần reload, discard context hoặc xử lý theo semantics cụ thể.

### Test cần kiểm tra

- API trả lỗi theo hợp đồng.
- Database không có cập nhật một phần.
- Transaction được rollback hoặc trạng thái lỗi được ghi rõ.
- Không phát event thành công trước commit.
- Context lỗi không được tái sử dụng theo cách gây ghi nhầm.
- Request retry không tạo duplicate side effect.

### Optimistic locking

Nếu entity có version, hai cập nhật đồng thời có thể dùng optimistic locking:

1. Context A và B cùng đọc version 5.
2. A cập nhật và commit thành version 6.
3. B cập nhật dựa trên version 5.
4. B phải nhận conflict hoặc xử lý theo chính sách.

Test cần xác minh dữ liệu của A không bị B ghi đè âm thầm. Đọc lại qua context mới để xác nhận version và giá trị cuối.

## 11. Outbox và dữ liệu được lưu cùng sự kiện

Một hệ thống có thể cần cập nhật bản ghi nghiệp vụ và tạo outbox event trong cùng transaction.

### Bất biến

Nếu thay đổi nghiệp vụ được commit và cần phát sự kiện:

~~~text
business update committed
    => corresponding outbox record exists
~~~

Nếu transaction rollback:

~~~text
business update rolled back
    => outbox record from that transaction does not exist
~~~

### Test commit

- Thực hiện cập nhật nghiệp vụ.
- Tạo outbox record.
- Commit transaction.
- Đọc bằng context mới.
- Xác minh cả business record và outbox record tồn tại, có cùng correlation ID.

### Test rollback

- Bắt lỗi trước commit.
- Xác minh business update và outbox record cùng không được lưu.
- Xác minh publisher không phát event chưa commit.

### Test publisher bất đồng bộ

Publisher có thể gửi event sau commit. Khi đó, cần kiểm tra:

- Event cuối cùng được gửi theo chính sách retry.
- Gửi lại không tạo tác động nghiệp vụ trùng ở consumer.
- Outbox record được đánh dấu processed đúng thời điểm.
- Lỗi gửi không làm mất bản ghi chưa xử lý.

Không kiểm tra event đã gửi ngay trong unit test của transaction nếu publisher chạy nền; dùng integration hoặc component test phù hợp.

## 12. Thiết kế test theo các lớp kiểm thử

Không phải mọi test đều cần database thật. Chọn lớp phù hợp với câu hỏi.

| Lớp test | Có thể xác minh | Không tự chứng minh |
|---|---|---|
| Unit test | Logic thay đổi object, domain invariant, quyết định commit/rollback qua interface | SQL, transaction và persistence thật |
| Repository test | Mapping, query, insert/update/delete với database kiểm thử | Hành vi toàn bộ ứng dụng hoặc hệ thống phân tán |
| Integration test | Transaction, constraint, read-after-write và nhiều thành phần thật | Mọi điều kiện hạ tầng production |
| API/component test | Dữ liệu quan sát qua hợp đồng API | Chi tiết lưu trữ nội bộ nếu API không phơi bày |
| Restart/recovery test | Dữ liệu và tác vụ phục hồi qua vòng đời tiến trình | Mọi tình huống hỏng phần cứng hoặc mất điện |
| Distributed/system test | Cache, replica, event propagation và hội tụ | Mọi lịch thực thi hoặc lỗi môi trường có thể có |

### Unit test

Dùng object hoặc fake để kiểm tra:

- Domain method cập nhật đúng trường.
- Bất biến trong bộ nhớ được duy trì.
- Khi validation thất bại, object không thay đổi ngoài dự kiến.
- Service yêu cầu commit hoặc rollback qua unit-of-work abstraction.

Ghi rõ đây là kiểm tra logic trong bộ nhớ.

### Repository test

Chạy với database kiểm thử để xác minh:

- Mapping kiểu dữ liệu.
- Query và filter.
- Unique, foreign key và check constraint.
- Insert/update/delete.
- Flush và commit theo framework.
- Đọc lại từ context mới.

### Integration test

Kiểm tra:

- Transaction nhiều repository.
- Rollback khi một bước thất bại.
- Concurrency và locking.
- Outbox và event publishing.
- Cache invalidation hoặc replica khi thuộc phạm vi.

### API test

Gọi API ghi rồi đọc qua API hoặc client độc lập. Kiểm tra hợp đồng mà người dùng quan sát được, bao gồm trạng thái và dữ liệu trả về.

Không dùng database test trực tiếp thay cho API assertion nếu mục tiêu là bảo vệ hợp đồng bên ngoài.

## 13. Ví dụ thực hành: cập nhật hồ sơ khách hàng

Giả sử yêu cầu:

- Người dùng có quyền được đổi địa chỉ giao hàng.
- Sau khi API trả thành công, thay đổi đã commit vào kho chính.
- Một request đọc mới phải thấy địa chỉ mới.
- Email và trạng thái xác minh không được thay đổi.

### Test case

| Trường | Nội dung |
|---|---|
| Test ID | TC-DATA-CUSTOMER-01 |
| Tiền điều kiện | CUS-10 có address A, email E, status VERIFIED |
| Thao tác | Gọi API đổi address thành B |
| Expected response | Thành công theo API contract |
| State assertion | Context mới đọc address B |
| Invariant | email vẫn là E; status vẫn VERIFIED |
| Persistence assertion | Đọc qua context/kết nối mới từ primary |
| Bằng chứng | Response, customer record, version và audit log |

### Test lỗi commit

Giả lập lỗi ghi hoặc vi phạm constraint:

- API không trả thành công.
- Database vẫn giữ address A.
- Không phát event AddressChanged thành công.
- Request retry được xử lý theo idempotency nếu hợp đồng quy định.

Không chỉ kiểm tra object trong service vẫn có address B hay không; object có thể giữ thay đổi chưa commit.

## 14. Ví dụ thực hành: rollback chuyển tiền

Giả sử tài khoản A có 500.000 và B có 200.000. Chuyển 100.000 phải bảo toàn tổng số dư.

### Test commit thành công

| Tài khoản | Trước | Sau |
|---|---:|---:|
| A | 500.000 | 400.000 |
| B | 200.000 | 300.000 |
| Tổng | 700.000 | 700.000 |

Sau khi transfer trả thành công, mở context mới và xác minh cả hai số dư cùng transfer record đã lưu.

### Test rollback giữa chừng

Tạo lỗi khi ghi tài khoản B sau khi đã xử lý cập nhật A trong transaction:

| Tài khoản | Trước | Expected sau rollback |
|---|---:|---:|
| A | 500.000 | 500.000 |
| B | 200.000 | 200.000 |
| Tổng | 700.000 | 700.000 |

Expected bổ sung:

- Không có transfer record thành công.
- Không phát sự kiện TransferCompleted.
- Đọc bằng context mới cho thấy số dư ban đầu.
- Lỗi được trả theo hợp đồng.

Nếu hệ thống dùng saga thay vì transaction cục bộ, expected có thể là trạng thái COMPENSATION_PENDING rồi được bù trừ. Khi đó, test cần xác minh toàn bộ quy trình và thời điểm hội tụ thay vì đòi rollback tức thời.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Đọc lại cùng object sau khi gán | Test pass dù chưa lưu | Đọc qua context hoặc kết nối mới |
| Coi save là commit | Bỏ sót flush hoặc transaction chưa hoàn tất | Xác minh semantics của repository/ORM |
| Coi flush là commit | Test không phát hiện rollback | Kiểm tra sau transaction mới |
| Dùng cùng identity map để read back | Nhận object trong cache thay vì database | Đóng context và tạo context mới |
| Chỉ kiểm tra response 200 | Bỏ sót dữ liệu chưa lưu hoặc lưu sai | Đọc lại trạng thái theo hợp đồng |
| Chỉ kiểm tra database, bỏ qua response | Không bảo vệ API contract | Kiểm tra cả response và persistence khi cần |
| Bỏ qua rollback giữa chừng | Có thể lưu dữ liệu một phần | Gây lỗi có kiểm soát và xác minh tất cả bản ghi |
| Không xét replica lag | Báo lỗi giả khi hệ thống chưa hội tụ | Xác định nguồn đọc và consistency contract |
| Cache che giấu dữ liệu cũ | Test không biết database đã cập nhật chưa | Bypass cache hoặc kiểm tra cache riêng |
| Dùng fake để kết luận transaction thật | Bỏ sót constraint và isolation | Bổ sung repository/integration test |
| Tái sử dụng context sau lỗi transaction | Dữ liệu dirty có thể bị ghi lại ngoài ý muốn | Discard/reload theo semantics framework |
| Không kiểm tra side effect sau commit | Event có thể phát trước khi dữ liệu được lưu | Kiểm tra outbox và transaction boundary |

## 16. Mẫu test case và ma trận truy vết

### Mẫu đặc tả persistence

| Trường | Nội dung |
|---|---|
| Persistence Rule ID | Mã quy tắc lưu trữ |
| Entity / Aggregate | Đối tượng hoặc nhóm dữ liệu |
| Operation | Insert, update, delete hoặc transaction |
| Initial state | Trạng thái trước thao tác |
| In-memory expectation | Giá trị trong context sau xử lý |
| Persistence boundary | Flush, commit hoặc API ghi |
| Read path | Context mới, primary, replica, cache hoặc API |
| Consistency requirement | Read-your-writes, eventual hoặc mức khác |
| Failure behavior | Rollback, compensation hoặc retry |
| Invariant | Quy luật phải giữ |
| Evidence | Bản ghi, version, event hoặc response |

### Mẫu test case

~~~text
Test ID:
Tên:
Requirement / Persistence Rule / Risk ID:
Entity / Aggregate:
Operation:

Initial persisted state:
Initial in-memory state:
Preconditions:
Input:
Action:
1.
2.

Expected in-memory state:
Expected persistence behavior:
- Flush:
- Commit / rollback:

Read-back path:
- Context/kết nối:
- Primary/replica/cache:
- Thời điểm đọc:

Expected persisted state:
Expected side effects:
Forbidden side effects:
Evidence:
~~~

### Ma trận truy vết ví dụ

| Requirement / Rule | Test ID | Điểm quan sát | Bằng chứng |
|---|---|---|---|
| RULE-CUSTOMER-01: Đổi địa chỉ được lưu | TC-DATA-CUSTOMER-01 | Context mới đọc từ primary | Customer record và version |
| INV-TRANSFER-01: Chuyển tiền nguyên tử | TC-DATA-TRANSFER-01 | Sau commit hoặc rollback | Số dư A, B và transfer record |
| RULE-ORDER-02: Không phát event trước commit | TC-DATA-OUTBOX-01 | Outbox và publisher | Outbox record, event ID |
| RULE-CACHE-01: Cache phản ánh cập nhật theo hợp đồng | TC-DATA-CACHE-01 | Đường đọc qua cache | Giá trị và cache version |
| RULE-RECOVERY-01: Dữ liệu tồn tại sau restart | TC-DATA-RESTART-01 | Client sau khởi động lại | Bản ghi đã lưu và trạng thái phục hồi |

Các ID là ví dụ minh họa. Trong dự án thực tế, dùng mã yêu cầu, rủi ro và test đã được quản lý.

## 17. Quy trình thiết kế test cho trạng thái trong bộ nhớ và dữ liệu đã lưu

1. **Xác định yêu cầu:** quy tắc nói về object hiện tại, dữ liệu đã commit hay dữ liệu đã lan truyền tới các read model?
2. **Vẽ vòng đời ghi:** load, modify, track, flush, commit, publish và read back theo kiến trúc thực tế.
3. **Xác định ranh giới transaction:** những thay đổi nào phải cùng commit hoặc rollback?
4. **Chọn điểm quan sát:** object, context mới, primary, replica, cache, API hoặc sau restart.
5. **Chọn lớp test:** unit, repository, integration, API, restart/recovery hoặc distributed.
6. **Viết test thành công:** insert/update/delete và đọc lại bằng đường độc lập phù hợp.
7. **Viết test lỗi:** lỗi trước/sau flush, lỗi giữa chừng, rollback và retry.
8. **Kiểm tra bất biến:** số dư, tổng tiền, quan hệ dữ liệu, outbox và side effect.
9. **Xử lý consistency:** xác định read-your-writes, cache invalidation và thời điểm hội tụ.
10. **Truy vết:** liên kết requirement, persistence rule, transaction, test ID và bằng chứng.

## 18. Checklist trước khi hoàn tất

- [ ] Phân biệt rõ in-memory state và persisted state.
- [ ] Xác định save, flush và commit theo semantics thực tế.
- [ ] Điểm quan sát phù hợp với mục tiêu kiểm thử.
- [ ] Không chỉ đọc lại object hoặc identity map để chứng minh persistence.
- [ ] Có test đọc lại bằng context hoặc kết nối mới khi cần.
- [ ] Insert, update và delete có expected state rõ ràng.
- [ ] Transaction commit thành công được kiểm tra.
- [ ] Rollback khi lỗi giữa chừng được kiểm tra.
- [ ] Bất biến dữ liệu được xác minh sau commit/rollback.
- [ ] Cache và replica được xét theo consistency contract.
- [ ] Event hoặc outbox không phát trước commit.
- [ ] Async propagation có điều kiện hội tụ và giới hạn thời gian.
- [ ] Test sau restart được dùng khi yêu cầu cần durability qua vòng đời tiến trình.
- [ ] Test double không bị xem là bằng chứng thay cho persistence thật.
- [ ] Dữ liệu, trạng thái ban đầu và môi trường có thể tái lập.
- [ ] Requirement ID, Persistence Rule ID, Risk ID và Test ID được liên kết.

## Kết luận

Thay đổi object trong RAM, flush dữ liệu và commit transaction là những mốc khác nhau. Một test chỉ đọc lại object hoặc identity map có thể pass dù dữ liệu chưa được lưu. Để xác minh persistence, hãy chọn điểm quan sát phù hợp như context mới, kết nối độc lập hoặc sau restart; đồng thời kiểm tra commit, rollback, bất biến và side effect. Khi tách rõ database commit khỏi cache/replica propagation và eventual consistency, test case sẽ phản ánh đúng hợp đồng lưu trữ và tránh kết luận sai từ trạng thái trong bộ nhớ.
