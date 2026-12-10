# Xác định điều kiện cô lập dữ liệu giữa các test

Trong **VALIDATION_TESTING_TEST_DESIGN**, một test case cần tạo được đầu vào xác định, kiểm tra kết quả mong đợi và có thể chạy lại độc lập. Nếu nhiều test dùng chung database, tài khoản, tenant, cache hoặc hàng đợi mà không kiểm soát vòng đời dữ liệu, kết quả của test này có thể làm thay đổi kết quả của test khác. Khi đó, một test có thể pass khi chạy riêng nhưng fail khi chạy cả suite, hoặc phụ thuộc vào thứ tự thực thi.

**Cô lập dữ liệu giữa các test (test data isolation)** là việc bảo đảm mỗi test có trạng thái dữ liệu ban đầu được kiểm soát và không bị ảnh hưởng ngoài dự kiến bởi test khác. Cô lập tốt giúp test độc lập, có thể chạy song song, tái lập và dễ điều tra khi thất bại.

Điều kiện cô lập không chỉ nằm ở database. Một test có thể để lại dữ liệu trong cache, file, message queue, object storage, tài khoản thử nghiệm, mock server hoặc biến static trong tiến trình. Vì vậy, người thiết kế cần xác định toàn bộ tài nguyên dùng chung, cách cấp phạm vi riêng cho từng test và cách dọn dẹp kể cả khi test thất bại.

Sau bài học, người học có thể:

- Phân biệt cô lập dữ liệu ở cấp test với isolation level của database transaction.
- Xác định nguồn dữ liệu và tài nguyên có thể gây nhiễm chéo giữa test.
- Chọn chiến lược cô lập bằng rollback, cleanup, schema/database riêng hoặc namespace riêng.
- Thiết kế fixture, factory và dữ liệu tối thiểu cho từng test.
- Làm cho test độc lập với thứ tự và an toàn khi chạy song song.
- Xử lý cache, queue, file, tác vụ bất đồng bộ và tài nguyên bên ngoài.
- Phát hiện dữ liệu sót, test phụ thuộc lẫn nhau và cleanup không hoàn chỉnh.
- Xác minh việc cô lập bằng cách chạy lặp, đảo thứ tự và chạy đồng thời.
- Duy trì truy vết từ yêu cầu tới dữ liệu fixture, test và bằng chứng.

## 1. Cô lập dữ liệu giữa các test là gì?

Một test có thể tạo khách hàng, đơn hàng và thanh toán. Nếu test không xóa dữ liệu hoặc không dùng phạm vi riêng, test tiếp theo có thể nhìn thấy các bản ghi đó. Kết quả của test sau phụ thuộc vào việc test trước đã chạy hay chưa.

Ví dụ:

~~~text
Test A:
    create customer with email = "user@example.test"
    assert customer created

Test B:
    create customer with email = "user@example.test"
    expect customer created
~~~

Nếu Test A không dọn dữ liệu và email có ràng buộc unique, Test B có thể thất bại khi chạy sau A. Nếu Test B chạy riêng, nó lại pass.

Test isolation yêu cầu mỗi test có một trạng thái khởi đầu rõ ràng và không bị ảnh hưởng bởi dữ liệu do test khác tạo ra.

### Các thuộc tính của một test được cô lập

- **Độc lập:** kết quả không phụ thuộc test nào chạy trước.
- **Tái lập:** cùng đầu vào và cấu hình tạo kết quả có thể giải thích và chạy lại.
- **An toàn song song:** test đồng thời không ghi đè hoặc đọc nhầm dữ liệu của nhau.
- **Dọn dẹp được:** tài nguyên tạo ra có thể được thu hồi sau test.
- **Phạm vi rõ:** biết test sở hữu dữ liệu và tài nguyên nào.

Không phải mọi test đều cần database riêng. Mức cô lập cần phù hợp với rủi ro, chi phí và loại tài nguyên.

### Test data isolation khác transaction isolation

Hai khái niệm liên quan nhưng giải quyết vấn đề khác nhau:

| Khái niệm | Mục tiêu |
|---|---|
| Test data isolation | Ngăn dữ liệu hoặc tài nguyên của test này ảnh hưởng test khác |
| Transaction isolation | Xác định các transaction đồng thời nhìn thấy thay đổi của nhau như thế nào |

Database có isolation level cao vẫn không tự dọn dữ liệu test đã commit. Ngược lại, mỗi test dùng schema riêng vẫn có thể kiểm tra hành vi transaction sai nếu transaction của ứng dụng không được thiết kế đúng.

## 2. Xác định nguồn gây nhiễm chéo

Trước khi chọn chiến lược cô lập, lập danh sách nơi test đọc hoặc ghi. Chỉ nhìn database thường chưa đủ.

### Database và dữ liệu quan hệ

Các nguy cơ:

- Bản ghi từ test trước còn tồn tại.
- Khóa unique bị trùng.
- Foreign key khiến cleanup thất bại.
- Test cập nhật bản ghi fixture dùng chung.
- Sequence hoặc auto-increment thay đổi làm assertion phụ thuộc giá trị ID.
- Transaction bị commit ngoài transaction bao test.
- Test chạy đồng thời cập nhật cùng một hàng.

### Cache và dữ liệu trong tiến trình

Các nguy cơ:

- Cache key dùng chung giữa test.
- Static field hoặc singleton giữ dữ liệu cũ.
- ORM identity map trả lại entity cũ.
- Session hoặc security context không được reset.
- Feature flag hoặc cấu hình bị thay đổi bởi test khác.

### Message queue và tác vụ nền

Các nguy cơ:

- Message từ test trước còn trong queue.
- Consumer xử lý message sau khi test đã kết thúc.
- Retry hoặc dead-letter queue còn dữ liệu.
- Job nền đọc tài nguyên đã bị test khác xóa.
- Test nhận nhầm event của test khác.

### File và object storage

Các nguy cơ:

- Hai test dùng cùng tên file.
- File tạm không được xóa.
- Bucket hoặc prefix dùng chung.
- Test ghi đè file mà test khác đang đọc.
- URL ký số hoặc metadata tồn tại lâu hơn test.

### Dịch vụ bên ngoài

Các nguy cơ:

- Tài khoản sandbox hoặc customer ID dùng chung.
- Cổng thanh toán lưu trạng thái giữa các lần chạy.
- Webhook đến muộn.
- Rate limit bị chia sẻ.
- Email hoặc thông báo gửi thật từ nhiều test.
- Tài nguyên cloud hoặc môi trường thử nghiệm không được thu hồi.

### Thời gian, random và cấu hình

Các nguy cơ:

- Test phụ thuộc thời gian hiện tại.
- Dữ liệu sinh ngẫu nhiên trùng nhau.
- Múi giờ hoặc locale khác nhau giữa worker.
- Biến môi trường thay đổi theo test.
- Đồng hồ giả lập không được reset.

### Bảng kiểm kê tài nguyên

| Tài nguyên | Dữ liệu có thể dùng chung | Cách cô lập thường gặp |
|---|---|---|
| Database | Bản ghi, khóa, transaction | Rollback, cleanup, schema hoặc database riêng |
| Cache | Key/value và session | Prefix riêng, namespace hoặc clear theo test |
| Queue | Message, retry, consumer offset | Queue/topic riêng, correlation ID và drain |
| File store | Tệp, folder, object key | Thư mục hoặc prefix riêng |
| External sandbox | Tài khoản, giao dịch, rate limit | Fixture riêng, idempotency key và cleanup |
| Process state | Static field, singleton, clock | Reset fixture hoặc process riêng |
| Config | Feature flag, tenant context | Cấu hình scoped theo test |

## 3. Chọn chiến lược cô lập database

Không có một chiến lược tối ưu cho mọi suite. Cần chọn theo loại test, khả năng rollback, tốc độ và mức độ song song.

### Transaction rollback cho mỗi test

Mỗi test chạy trong một transaction riêng. Sau khi test kết thúc, rollback để hủy thay đổi.

~~~text
beforeEach:
    begin transaction
    seed fixture

test:
    execute application action
    assert results

afterEach:
    rollback transaction
~~~

Ưu điểm:

- Nhanh với database hỗ trợ transaction.
- Không cần xóa từng bản ghi sau test.
- Có thể giữ fixture và thao tác trong cùng transaction.

Giới hạn:

- Chỉ rollback được thay đổi thuộc transaction đó.
- Nếu ứng dụng mở connection hoặc transaction riêng, thay đổi có thể không nằm trong transaction của test.
- Message, email, file hoặc lời gọi dịch vụ ngoài không tự rollback.
- Một số thao tác DDL hoặc cơ chế lưu trữ có semantics transaction khác nhau.
- Tác vụ bất đồng bộ có thể chạy sau khi transaction bao test đã rollback.

Vì vậy, rollback chỉ phù hợp khi test và code được kiểm thử thực sự dùng chung transaction boundary cần thiết.

### Cleanup sau mỗi test

Test tạo dữ liệu rồi xóa theo ID hoặc namespace đã sở hữu:

~~~text
beforeEach:
    testScope = createUniqueScope()
    seed data under testScope

afterEach:
    delete resources under testScope
~~~

Ưu điểm:

- Phù hợp khi ứng dụng commit transaction riêng.
- Có thể dọn dữ liệu nhiều loại sau test.
- Dễ áp dụng cho API hoặc integration test.

Giới hạn:

- Cleanup có thể thất bại.
- Thứ tự xóa phải tôn trọng foreign key.
- Cascade delete có thể xóa nhầm dữ liệu khác nếu scope không đủ chặt.
- Dữ liệu có thể bị test khác đọc trước khi cleanup.

Cleanup phải xóa đúng tài nguyên do test sở hữu, không dùng lệnh xóa rộng trên database dùng chung.

### Schema riêng cho mỗi test hoặc worker

Mỗi test hoặc worker chạy trong schema riêng:

~~~text
test_run_abc.test_customer
test_run_xyz.test_customer
~~~

Ưu điểm:

- Cách ly dữ liệu quan hệ rõ.
- Dễ chạy song song nếu database hỗ trợ nhiều schema.
- Có thể dọn cả schema sau chiến dịch.

Giới hạn:

- Chi phí tạo schema và migration.
- Cấu hình connection phức tạp hơn.
- Một số database có giới hạn hoặc semantics schema khác nhau.
- Các dịch vụ phụ thuộc có thể không biết schema riêng.

### Database riêng cho mỗi test hoặc worker

Database riêng cung cấp phạm vi cách ly mạnh hơn schema trong một số môi trường. Có thể dùng database tạm, container database hoặc database tạo theo run.

Ưu điểm:

- Giảm xung đột dữ liệu.
- Dễ reset về trạng thái sạch.
- Hữu ích cho migration và integration test.

Giới hạn:

- Khởi tạo tốn thời gian và tài nguyên.
- Cần quản lý migration và seed.
- Không tự cô lập queue, cache hoặc external service.

### Namespace hoặc tenant riêng

Nếu hệ thống hỗ trợ tenant, workspace hoặc project, có thể tạo một scope riêng cho test:

~~~text
tenantId = "test-run-42-case-07"
~~~

Mọi truy vấn và dữ liệu fixture cần gắn với tenant đó. Namespace phải được tạo duy nhất và được kiểm tra ở tất cả đường đọc/ghi. Chỉ thêm prefix vào ID mà không bảo đảm query lọc theo prefix hoặc tenant không tạo ra cách ly thực sự.

### So sánh chiến lược

| Chiến lược | Tốc độ | Cách ly | Hạn chế chính |
|---|---|---|---|
| Rollback transaction | Thường nhanh | Tốt trong cùng transaction | Không bao phủ connection/side effect bên ngoài |
| Cleanup theo scope | Trung bình | Tùy độ chặt của scope | Cần cleanup tin cậy |
| Schema riêng | Trung bình | Cao ở cấp schema | Chi phí migration và cấu hình |
| Database riêng | Thường tốn hơn | Cao ở cấp database | Tài nguyên và thời gian khởi tạo |
| Tenant/namespace riêng | Tùy hệ thống | Tốt nếu mọi truy vấn tôn trọng scope | Có thể rò rỉ nếu một đường query bỏ lọc |

## 4. Thiết kế fixture và dữ liệu tối thiểu

Fixture là trạng thái hoặc dữ liệu chuẩn bị trước test. Fixture tốt phải rõ ràng, nhỏ và chỉ chứa những gì test cần.

### Tạo dữ liệu theo mục tiêu

Ví dụ test hủy đơn chỉ cần:

- Một customer hợp lệ.
- Một order thuộc customer đó.
- Trạng thái order cho phép hủy.
- Các quan hệ bắt buộc để API xử lý.

Không cần tạo hàng trăm bản ghi hoặc dữ liệu không liên quan. Fixture quá lớn làm test chậm và khó xác định nguyên nhân khi fail.

### Dùng factory hoặc builder

Factory tạo đối tượng với giá trị mặc định hợp lệ; builder cho phép override trường cần thiết:

~~~text
customer = CustomerFactory.create(
    tenantId = testTenant,
    status = ACTIVE
)

order = OrderBuilder()
    .forCustomer(customer)
    .withStatus(PENDING)
    .withTotal(195000)
    .build()
~~~

Giá trị mặc định phải đáp ứng quy tắc miền và không che giấu điều kiện quan trọng. Khi test cần trạng thái đặc biệt, nêu rõ trường được override.

### Tránh fixture dùng chung có thể bị sửa

Fixture toàn cục hoặc object singleton có thể bị test sửa và để lại trạng thái cho test sau. Ưu tiên tạo instance mới cho mỗi test. Nếu fixture bất biến được chia sẻ để tiết kiệm chi phí, phải bảo đảm không có đường sửa đổi hoặc dữ liệu mutable bên trong.

### Dùng dữ liệu tối thiểu nhưng đủ quan hệ

Một test kiểm tra truy cập chéo tenant cần ít nhất hai tenant và tài nguyên ở cả hai. Một test kiểm tra quyền chủ sở hữu cần hai user và quan hệ sở hữu khác nhau. Dữ liệu phải đủ để phân biệt hành vi cho phép và từ chối.

### Tránh phụ thuộc ID tự tăng

Không giả định bản ghi đầu tiên luôn có ID = 1. ID có thể thay đổi do test khác, sequence không rollback hoặc seed dữ liệu. Dùng ID trả về từ factory hoặc định danh duy nhất do test tạo.

## 5. Dữ liệu duy nhất và namespace cho test

Khi nhiều test chạy trên cùng hạ tầng, mỗi test cần định danh tài nguyên riêng.

### Tạo ID có scope

Có thể kết hợp:

- Run ID.
- Worker hoặc shard ID.
- Test case ID.
- Suffix duy nhất.

Ví dụ:

~~~text
run = "run-2026-12-10-03"
case = "refund-duplicate"

email = "refund-duplicate+run-2026-12-10-03@example.test"
idempotencyKey = "run-2026-12-10-03-refund-duplicate"
~~~

Định danh phải đáp ứng giới hạn định dạng của hệ thống và không chứa dữ liệu nhạy cảm. Với email test, dùng domain dành cho kiểm thử hoặc địa chỉ giả lập không thể gửi nhầm ra ngoài.

### Không dựa vào timestamp đơn lẻ

Timestamp có thể trùng khi test chạy đồng thời hoặc đồng hồ có độ phân giải thấp. Kết hợp run ID, test ID hoặc UUID do harness tạo.

### Prefix và cleanup

Mọi tài nguyên được tạo cần mang scope có thể truy vết:

~~~text
test-runs/<runId>/<testCaseId>/input.csv
~~~

Cleanup chỉ xóa những tài nguyên có scope chính xác. Không dùng wildcard rộng như **test-*** nếu có thể khớp tài nguyên của run khác.

### Đảm bảo uniqueness không thay thế isolation

ID khác nhau giảm xung đột khóa, nhưng hai test vẫn có thể sửa chung một cấu hình, dùng chung cache key hoặc đọc cùng một tài khoản. Cần kiểm tra toàn bộ dữ liệu và side effect dùng chung.

## 6. Độc lập thứ tự và chạy song song

Một test độc lập phải cho cùng kết quả dù chạy trước hay sau test khác, trong phạm vi môi trường và seed đã xác định.

### Test order dependency

Dấu hiệu:

- Test pass khi chạy riêng nhưng fail trong suite.
- Chạy suite lần hai có kết quả khác.
- Chỉ fail khi một test cụ thể chạy trước.
- Test cần dữ liệu do test khác tạo.
- Test chỉ pass khi chạy theo thứ tự cố định.

Nguyên nhân thường gặp:

- Dữ liệu không được cleanup.
- Cache hoặc static state không reset.
- Dùng ID hoặc tài khoản chung.
- Test thay đổi feature flag.
- Consumer xử lý message muộn.
- Test phụ thuộc sequence hoặc thời gian.

### Chạy song song

Khi chạy đồng thời, các test có thể:

- Ghi cùng một bản ghi.
- Xóa dữ liệu mà test khác đang đọc.
- Dùng cùng queue hoặc file key.
- Chia sẻ rate limit.
- Cùng cập nhật cache hoặc cấu hình.

Để an toàn:

- Cấp namespace riêng cho mỗi test hoặc worker.
- Không chia sẻ mutable fixture.
- Tránh cleanup toàn cục.
- Gắn correlation ID cho message và log.
- Cô lập tài nguyên bên ngoài hoặc giới hạn concurrency.
- Đảm bảo tác vụ nền của test A không tác động test B.

### Khi test cần chia sẻ dữ liệu có chủ đích

Một số test kiểm tra tương tác giữa nhiều user hoặc nhiều transaction trên cùng một tài nguyên. Chia sẻ dữ liệu trong một test như vậy là cần thiết, nhưng phải nằm trong phạm vi fixture của test đó.

Ví dụ, hai transaction cùng cập nhật một tài khoản để kiểm tra optimistic locking. Hai transaction chia sẻ cùng một bản ghi trong test case, nhưng các test case khác vẫn phải dùng tài khoản và namespace riêng.

### Không giải quyết test phụ thuộc bằng cách khóa toàn suite

Chạy tuần tự có thể che giấu nhiễm chéo và làm suite chậm. Chỉ giới hạn concurrency khi tài nguyên thực sự không thể cô lập hoặc khi đang kiểm tra một đặc tính đồng thời cụ thể. Vẫn cần xác định và xử lý nguyên nhân test phụ thuộc.

## 7. Cô lập cache, session và trạng thái tiến trình

Database sạch không bảo đảm test sạch nếu cache hoặc trạng thái trong tiến trình còn dữ liệu cũ.

### Cache

Chiến lược:

- Dùng cache namespace hoặc key prefix riêng.
- Clear đúng key do test tạo.
- Tắt cache trong test chỉ khi cache không thuộc mục tiêu.
- Kiểm tra invalidation riêng nếu đó là yêu cầu.
- Không xóa toàn bộ cache dùng chung khi test khác đang chạy.

### Session và security context

Mỗi test nên tạo session hoặc principal riêng. Sau test:

- Đăng xuất hoặc hủy session nếu cần.
- Reset security context.
- Xóa token và credential tạm.
- Không dùng token có quyền rộng cho nhiều test nếu mục tiêu là kiểm tra phân quyền.

### Static state và singleton

Static collection, singleton service hoặc registry có thể giữ dữ liệu qua nhiều test. Có thể:

- Cấp instance mới.
- Reset qua API test rõ ràng.
- Dùng process riêng cho nhóm test cần isolation mạnh.
- Tránh mutable global state trong thiết kế test.

Không dùng reflection để xóa tùy tiện trạng thái nội bộ nếu có cách reset qua boundary được hỗ trợ.

### Clock, random và locale

Inject clock hoặc nguồn random để test kiểm soát:

- Thời điểm hiện tại.
- Mốc hết hạn.
- Seed dữ liệu.
- Múi giờ và locale.

Sau test, trả cấu hình về mặc định hoặc dùng instance scoped theo test. Một test thay đổi timezone toàn process có thể ảnh hưởng các test song song.

## 8. Cô lập message queue và tác vụ bất đồng bộ

Message có thể được xử lý sau khi test kết thúc. Nếu không kiểm soát, message cũ có thể làm thay đổi dữ liệu hoặc gây nhiễu test mới.

### Queue hoặc topic riêng

Nếu môi trường hỗ trợ, tạo queue/topic theo run hoặc test. Cách này giúp tách message và consumer offset.

### Correlation ID

Nếu dùng queue chung, gắn correlation ID hoặc test scope vào message. Consumer và assertion chỉ xử lý message thuộc test hiện tại.

Không chỉ lọc ở phía test nếu consumer thật có thể xử lý message của test khác và tạo side effect lên dữ liệu dùng chung.

### Chờ điều kiện xử lý

~~~text
wait until:
    message with correlationId = currentTestId is processed

assert:
    resulting state matches expectation
~~~

Có giới hạn thời gian và lưu trạng thái quan sát khi timeout. Tránh sleep cố định rồi giả định consumer đã hoàn tất.

### Dọn queue và job

- Hủy hoặc chờ job do test tạo.
- Dọn retry và dead-letter record thuộc test scope.
- Xác minh consumer không còn tác vụ có thể ghi vào tài nguyên đã cleanup.
- Không purge queue dùng chung nếu test khác có thể đang dùng.

### Test retry và duplicate

Nếu mục tiêu là kiểm tra xử lý lặp, giữ nhiều message trong cùng test case và dùng cùng tài nguyên được kiểm soát. Không để message của test trước lọt vào test sau rồi bị hiểu nhầm là retry.

## 9. Cô lập file, object storage và dịch vụ bên ngoài

Các tài nguyên ngoài database cần cùng vòng đời quản lý.

### File và object storage

Dùng thư mục hoặc prefix riêng:

~~~text
test-runs/<runId>/<testCaseId>/input.csv
~~~

Test cần:

- Tạo file trong scope riêng.
- Xác minh nội dung và metadata cần thiết.
- Xóa đúng prefix sau test.
- Dọn cả file tạm nếu xử lý thất bại.
- Không dùng tên file cố định có thể bị ghi đè.

### Dịch vụ bên ngoài

Với payment sandbox, email gateway hoặc API bên thứ ba:

- Dùng account hoặc merchant sandbox riêng khi có thể.
- Gắn idempotency key và correlation ID riêng.
- Dùng fake server hoặc contract test cho phần không cần gọi nhà cung cấp thật.
- Giới hạn số request và tránh gửi thông báo tới người thật.
- Thu hồi tài nguyên hoặc giao dịch thử nghiệm theo khả năng của sandbox.

Không giả định lời gọi dịch vụ ngoài có thể rollback cùng database transaction.

### Webhook đến muộn

Một webhook có thể đến sau khi test đã dọn dữ liệu. Cần:

- Dùng endpoint hoặc secret riêng cho test nếu hỗ trợ.
- Xác định correlation ID.
- Chờ hoặc hủy subscription theo harness.
- Bỏ qua callback không thuộc run hiện tại.
- Không để callback của test cũ thay đổi tài nguyên mới có ID trùng.

## 10. Cleanup an toàn và đáng tin cậy

Cleanup là một phần của thiết kế test, không phải thao tác phụ. Nó phải chạy khi test pass, fail hoặc bị timeout nếu môi trường còn khả năng thực hiện.

### Cleanup theo tài nguyên sở hữu

Ghi nhận tài nguyên ngay khi tạo:

~~~text
scope = TestResourceScope()

customer = createCustomer(...)
scope.register(customer)

file = uploadFile(...)
scope.register(file)

afterEach:
    scope.cleanup()
~~~

Registry giúp biết test đã tạo những gì và giảm nguy cơ xóa nhầm tài nguyên.

### Cleanup theo thứ tự phụ thuộc

Ví dụ:

1. Dừng job hoặc consumer thuộc test.
2. Xóa message hoặc subscription tạm.
3. Xóa bản ghi con.
4. Xóa bản ghi cha.
5. Xóa file hoặc object.
6. Xóa namespace hoặc tenant nếu đã tạo.

Thứ tự cụ thể phụ thuộc foreign key và kiến trúc. Có thể cần xóa file trước hoặc sau bản ghi tùy cơ chế tham chiếu.

### Cleanup phải idempotent

Gọi cleanup nhiều lần không nên gây hỏng:

- Xóa tài nguyên đã xóa không tạo lỗi không xử lý.
- Hủy job đã hoàn tất vẫn an toàn.
- Xóa prefix không ảnh hưởng scope khác.
- Cleanup có thể tiếp tục sau khi một bước trước thất bại.

### Báo lỗi cleanup

Không bỏ qua mọi exception trong teardown. Nếu cleanup thất bại:

- Ghi rõ tài nguyên còn sót.
- Lưu run ID và test ID.
- Đánh dấu môi trường có thể bị nhiễm.
- Ngăn tái sử dụng fixture hoặc namespace nếu cần.
- Cung cấp lệnh hoặc bước dọn thủ công có kiểm soát cho người quản trị.

Một test chính pass nhưng cleanup fail vẫn có thể làm suite sau không đáng tin cậy.

## 11. Xác minh chiến lược cô lập

Không nên chỉ giả định cleanup hoặc rollback hoạt động. Cần có test hoặc kiểm tra harness để chứng minh dữ liệu không rò rỉ giữa các test.

### Chạy test riêng và chạy trong suite

Chọn một test quan trọng:

1. Chạy riêng trên trạng thái sạch.
2. Chạy sau test có tạo dữ liệu tương tự.
3. Chạy trước và sau test khác.
4. So sánh kết quả và trạng thái dữ liệu.

Nếu kết quả khác nhau, điều tra fixture, cleanup, cache hoặc tác vụ nền.

### Đảo thứ tự

Chạy suite với thứ tự khác nhau hoặc randomize order. Lưu seed thứ tự để tái lập khi phát hiện phụ thuộc.

### Chạy song song

Chạy cùng test nhiều worker hoặc chạy các test có cùng loại dữ liệu đồng thời. Kiểm tra:

- Unique constraint conflict ngoài dự kiến.
- Ghi đè hoặc xóa nhầm.
- Message bị nhận nhầm.
- File bị ghi đè.
- Tài nguyên vượt scope.

### Kiểm tra dữ liệu sót

Sau run, truy vấn hoặc kiểm tra namespace do harness sở hữu:

- Còn bản ghi không được mong đợi không?
- Có job hoặc message đang chờ không?
- Có file hoặc object tạm không?
- Có tenant hoặc tài khoản thử nghiệm chưa thu hồi không?

Không dùng truy vấn cleanup toàn cục trên môi trường có thể chứa dữ liệu ngoài test.

### Test harness tự kiểm tra

Có thể có test riêng xác minh:

- Factory tạo ID duy nhất.
- Cleanup xóa đúng scope.
- Transaction test được rollback.
- Queue được phân vùng đúng.
- Fixture reset trạng thái tiến trình.

Đây là test cho hạ tầng test, giúp phát hiện lỗi trong chính cơ chế cô lập.

## 12. Ví dụ thực hành: hai test tạo khách hàng cùng loại dữ liệu

Giả sử API đăng ký khách hàng yêu cầu email unique.

### Cách dễ gây nhiễm chéo

~~~text
beforeAll:
    sharedEmail = "customer@example.test"

test A:
    register(sharedEmail)
    assert success

test B:
    register(sharedEmail)
    assert success
~~~

Test A và B dùng chung email. Kết quả của B phụ thuộc việc A đã tạo dữ liệu hay chưa.

### Cách cô lập theo test scope

~~~text
beforeEach:
    testId = uniqueTestId()
    email = "customer+" + testId + "@example.test"

test:
    register(email)
    assert response success
    saved = readCustomerFromFreshContext(email)
    assert saved exists

afterEach:
    deleteCustomerByTestScope(testId)
~~~

Expected:

- Mỗi test dùng email riêng.
- Đọc lại qua context mới để xác minh persistence.
- Cleanup chỉ xóa customer thuộc test scope.
- Chạy A và B theo bất kỳ thứ tự nào đều cho kết quả như nhau.

Nếu test cần xác minh trùng email, tạo hai request cùng email bên trong một test case. Không chia sẻ email giữa các test độc lập.

## 13. Ví dụ thực hành: transaction rollback và tác vụ nền

Giả sử một test tạo đơn, lưu outbox event và publisher gửi message bất đồng bộ.

### Vấn đề

Test mở transaction, tạo order và outbox record, sau đó rollback. Tuy nhiên, nếu publisher đọc message từ một nguồn khác hoặc test phát event trước commit, consumer vẫn có thể xử lý và tạo side effect.

### Điều kiện cô lập

- Publisher chỉ đọc outbox record đã commit.
- Test rollback không phát event thành công.
- Nếu test chủ động phát event, message có correlation ID riêng.
- Consumer chỉ cập nhật dữ liệu thuộc test scope.
- Cleanup chờ hoặc hủy job trước khi xóa tài nguyên liên quan.

### Test rollback

1. Bắt đầu transaction.
2. Tạo order và outbox record.
3. Gây lỗi trước commit.
4. Rollback.
5. Đọc bằng context mới và xác minh order/outbox không tồn tại.
6. Xác minh publisher không gửi event cho correlation ID đó.
7. Xác minh không có side effect từ consumer.

### Test commit

1. Tạo order và outbox record.
2. Commit.
3. Chờ publisher xử lý message thuộc test.
4. Xác minh consumer tạo đúng kết quả.
5. Dọn message/job và dữ liệu trong scope.

Test commit và rollback nên có scope riêng để không đọc nhầm event của nhau.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng chung bản ghi fixture mutable | Test sau nhận trạng thái đã bị sửa | Tạo fixture mới hoặc dùng dữ liệu bất biến |
| Chỉ rollback transaction của test | Thay đổi từ connection khác vẫn tồn tại | Kiểm tra transaction boundary của ứng dụng |
| Xóa toàn bộ bảng sau test | Xóa dữ liệu của test khác đang chạy | Cleanup theo ID hoặc namespace sở hữu |
| Dùng ID cố định | Trùng khóa và phụ thuộc thứ tự | Sinh ID duy nhất theo run/test |
| Chỉ thêm prefix vào một trường | Query khác vẫn có thể đọc dữ liệu dùng chung | Bảo đảm mọi đường truy vấn tôn trọng scope |
| Bỏ qua queue và tác vụ nền | Message muộn làm nhiễm test sau | Correlation ID, queue riêng và cleanup job |
| Dùng sleep để chờ consumer | Flaky và chậm | Chờ điều kiện có giới hạn |
| Cleanup chỉ chạy khi test pass | Dữ liệu sót sau failure | Dùng teardown/finally và registry tài nguyên |
| Nuốt lỗi cleanup | Suite sau chạy trên môi trường bẩn | Báo lỗi và đánh dấu scope còn sót |
| Giả định dịch vụ ngoài rollback | Giao dịch hoặc email vẫn tồn tại | Fake, sandbox riêng và compensation |
| Chỉ chạy suite tuần tự | Che giấu race và xung đột | Kiểm tra đảo thứ tự và chạy song song |
| Dùng production data không kiểm soát | Rò rỉ thông tin và khó tái lập | Dữ liệu giả lập hoặc đã làm sạch |

## 15. Mẫu thiết kế điều kiện cô lập

### Mẫu đặc tả isolation

| Trường | Nội dung |
|---|---|
| Isolation ID | Mã chiến lược cô lập |
| Test scope | Test, worker, run hoặc suite |
| Resources | Database, cache, queue, file, external service |
| Initial state | Trạng thái trước test |
| Provisioning | Cách tạo dữ liệu và namespace |
| Isolation mechanism | Rollback, cleanup, schema, database hoặc tenant |
| Parallel policy | Cách xử lý chạy đồng thời |
| Async policy | Correlation, wait, drain hoặc cancel |
| Cleanup | Tài nguyên và thứ tự thu hồi |
| Failure handling | Xử lý khi cleanup hoặc reset thất bại |
| Evidence | Kiểm tra không còn dữ liệu ngoài scope |

### Mẫu test case

~~~text
Test ID:
Requirement / Risk ID:
Isolation ID:
Test scope:

Shared resources:
- Database:
- Cache:
- Queue:
- File/object:
- External service:
- Process/config:

Initial state:
Provisioning:
- Test/run ID:
- Fixture factory:
- Unique namespace:

Isolation mechanism:
- Transaction:
- Schema/database/tenant:
- Queue/cache/file scope:

Action:
Expected result:
State assertions:
Interaction/side-effect assertions:

Cleanup:
- Resources owned:
- Cleanup order:
- Failure handling:

Isolation verification:
- Run alone:
- Reordered:
- Parallel:
- Residual resource check:
~~~

### Ma trận truy vết ví dụ

| Requirement / Risk | Test ID | Cơ chế cô lập | Bằng chứng |
|---|---|---|---|
| RULE-CUSTOMER-01: Email unique | TC-ISO-CUSTOMER-01 | Email và customer scope riêng | Đọc lại bằng context mới; cleanup theo test ID |
| INV-TRANSFER-01: Không để lại thay đổi khi rollback | TC-ISO-TRANSFER-01 | Transaction riêng | Số dư đọc từ context mới không đổi |
| RULE-OUTBOX-01: Không phát event chưa commit | TC-ISO-OUTBOX-01 | Correlation ID và transaction | Không có message hoặc side effect |
| RULE-FILE-01: File của test không ghi đè nhau | TC-ISO-FILE-01 | Prefix riêng theo test | Nội dung và object key đúng scope |
| RULE-PARALLEL-01: Test độc lập khi chạy song song | TC-ISO-PARALLEL-01 | Namespace theo worker | Không xung đột hoặc đọc nhầm dữ liệu |

Các ID là ví dụ minh họa. Trong dự án thực tế, dùng mã requirement, risk và test đang được quản lý.

## 16. Quy trình xác định điều kiện cô lập dữ liệu

1. **Liệt kê tài nguyên:** xác định mọi database, cache, queue, file, session và dịch vụ ngoài mà test sử dụng.
2. **Xác định quyền sở hữu:** ghi rõ test nào tạo, đọc, sửa và xóa từng tài nguyên.
3. **Chọn scope:** test, worker, run, tenant, schema hoặc database tùy rủi ro.
4. **Tạo fixture:** dùng factory/builder với dữ liệu tối thiểu và ID riêng.
5. **Chọn cơ chế:** rollback, cleanup, namespace hoặc tài nguyên riêng; ghi rõ giới hạn.
6. **Kiểm soát async:** correlation ID, queue riêng, điều kiện chờ và cleanup job.
7. **Xác minh độc lập:** đọc lại qua context mới hoặc đường đọc phù hợp.
8. **Kiểm tra cleanup:** bảo đảm tài nguyên được thu hồi cả khi test thất bại.
9. **Thử thứ tự và song song:** chạy riêng, đảo thứ tự, lặp và đồng thời.
10. **Truy vết:** liên kết Isolation ID, Requirement ID, Risk ID, Test ID và bằng chứng.

## 17. Checklist trước khi hoàn tất

- [ ] Trạng thái ban đầu của test được xác định.
- [ ] Mọi tài nguyên dùng chung có trong danh sách kiểm kê.
- [ ] Test sở hữu rõ dữ liệu và tài nguyên do nó tạo.
- [ ] Fixture được tạo riêng hoặc bất biến khi chia sẻ.
- [ ] ID và namespace không trùng giữa test hoặc worker.
- [ ] Chiến lược rollback phù hợp với transaction boundary thực tế.
- [ ] Cleanup chỉ xóa tài nguyên thuộc test scope.
- [ ] Cache, session và process state được reset hoặc namespace hóa.
- [ ] Queue và tác vụ nền có correlation ID và quy trình drain/cancel.
- [ ] File và object storage có prefix riêng.
- [ ] Dịch vụ ngoài dùng fake hoặc sandbox được kiểm soát.
- [ ] Test không phụ thuộc thứ tự thực thi.
- [ ] Có kiểm tra chạy song song khi suite hỗ trợ concurrency.
- [ ] Cleanup được thực hiện khi test pass, fail hoặc timeout.
- [ ] Cleanup failure được báo cáo, không bị bỏ qua.
- [ ] Có kiểm tra dữ liệu và tài nguyên còn sót sau run.
- [ ] Requirement, Risk, Isolation và Test ID được liên kết.

## Kết luận

Cô lập dữ liệu giữa các test bắt đầu bằng việc xác định mọi tài nguyên dùng chung và trạng thái ban đầu mà test cần. Rollback, cleanup, schema/database riêng và namespace riêng có phạm vi bảo đảm khác nhau; không chiến lược nào tự động cô lập cache, queue hoặc dịch vụ bên ngoài. Khi mỗi test sở hữu dữ liệu rõ ràng, dùng fixture tối thiểu, kiểm soát tác vụ bất đồng bộ và xác minh cleanup, suite sẽ độc lập với thứ tự, an toàn hơn khi chạy song song và dễ tái lập khi có lỗi.
