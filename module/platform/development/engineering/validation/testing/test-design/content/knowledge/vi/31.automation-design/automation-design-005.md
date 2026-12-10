# Thiết kế fixture tối thiểu, độc lập và có cleanup rõ ràng

Một test tự động có thể kiểm tra đúng chức năng hôm nay nhưng trở nên chập chờn vào ngày mai nếu dữ liệu dùng chung bị thay đổi, test phụ thuộc thứ tự chạy hoặc bước cleanup để lại bản ghi rác. Nhiều lỗi không nằm ở assertion mà bắt đầu từ cách chuẩn bị dữ liệu: fixture quá lớn khiến expected khó hiểu, fixture dùng chung khiến test ảnh hưởng lẫn nhau, hoặc dữ liệu không được dọn sạch sau khi test thất bại.

Thiết kế fixture tốt cần đạt ba mục tiêu cùng lúc:

- **Tối thiểu:** chỉ tạo dữ liệu cần thiết để kích hoạt hành vi đang kiểm tra.
- **Độc lập:** test có thể chạy riêng, chạy lặp và chạy song song mà không phụ thuộc test khác.
- **Cleanup rõ ràng:** tài nguyên được tạo ra có chủ sở hữu, phạm vi sống và cách giải phóng xác định.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, fixture là một phần của test design vì nó quyết định đầu vào, tiền điều kiện và khả năng tái lập kết quả. Bài học này trình bày cách chọn dữ liệu nhỏ nhưng có ý nghĩa, tổ chức setup/teardown, quản lý tài nguyên ngoài database, xử lý test song song và xác minh cleanup. Các ví dụ dùng framework phổ biến; nhóm cần áp dụng theo kiến trúc, công cụ và chính sách của dự án.

## 1. Fixture là gì và vì sao cần thiết kế?

Fixture là dữ liệu, trạng thái hoặc tài nguyên được chuẩn bị để một test có thể thực hiện trong điều kiện xác định. Fixture có thể gồm:
- Bản ghi database.
- User, role, permission và tenant.
- File hoặc object trong storage.
- Message trong queue.
- Mock server hoặc stub response.
- Clock, timezone hoặc cấu hình.
- Cache entry.
- Tài khoản hoặc tài nguyên trên sandbox bên ngoài.

Fixture không chỉ là dữ liệu mẫu. Nó còn xác định bối cảnh mà test dùng để chứng minh một quy tắc.

Ví dụ, test kiểm tra một khách hàng không thể đọc đơn của tenant khác cần ít nhất:
- Hai tenant.
- Một user ở mỗi tenant.
- Một order thuộc tenant đích.
- Credential tương ứng với user gọi API.
- Một expected response theo chính sách.
- Cách xác minh order không bị thay đổi.

Không cần tạo hàng chục user, hàng trăm order và nhiều loại sản phẩm nếu chúng không ảnh hưởng đến quy tắc đang kiểm tra.

### 1.1. Fixture và test data có liên hệ thế nào?

- **Test data** là các giá trị đầu vào hoặc dữ liệu dùng trong kiểm thử.
- **Fixture** là cách chuẩn bị, cung cấp và quản lý dữ liệu/trạng thái đó.
- **Precondition** mô tả trạng thái phải có trước khi test chạy.
- **Cleanup** đưa tài nguyên do test tạo về trạng thái được xác định sau khi test kết thúc.

Một test case có thể dùng nhiều fixture; một fixture builder có thể tạo nhiều bộ test data. Cần ghi rõ fixture nào thuộc test nào để biết ai chịu trách nhiệm dọn.

### 1.2. Fixture là một phần của expected result

Nếu test tạo order có trạng thái PENDING, expected result phải nêu:
- Order ban đầu có những field nào.
- Các quan hệ nào tồn tại.
- Những bản ghi nào không tồn tại.
- Sau thao tác, field nào được phép thay đổi.
- Những side effect nào không được xảy ra.
- Cleanup sẽ xóa hoặc giải phóng những tài nguyên nào.

Fixture mơ hồ dẫn đến expected result mơ hồ. Khi đó test có thể pass dù hệ thống tạo thêm dữ liệu ngoài dự kiến.

## 2. Ba nguyên tắc thiết kế fixture

### 2.1. Tối thiểu theo quy tắc cần kiểm tra

Một fixture nên chứa số lượng nhỏ nhất đủ để phân biệt hành vi đúng và sai.

Ví dụ kiểm tra lọc order theo status:
- Một order PAID phải xuất hiện.
- Một order PENDING phải bị loại.
- Nếu cần kiểm tra tenant scope, thêm một order PAID thuộc tenant khác.
- Không cần tạo customer, product và payment history đầy đủ nếu API chỉ truy vấn order và fixture có thể thỏa foreign key bằng dữ liệu tối thiểu.

Tối thiểu không có nghĩa là chỉ tạo một bản ghi. Để kiểm tra ranh giới, có thể cần cả bản ghi hợp lệ và không hợp lệ.

### 2.2. Độc lập giữa các test

Mỗi test phải có thể chạy:
- Một mình.
- Sau một test bất kỳ.
- Trước một test bất kỳ.
- Nhiều lần liên tiếp.
- Song song với test khác nếu môi trường hỗ trợ.

Không để kết quả phụ thuộc vào dữ liệu do test trước tạo, thứ tự test, ID tăng dần hoặc thời gian chạy.

### 2.3. Cleanup có thể xác minh

Cleanup phải:
- Biết chính xác tài nguyên nào do test tạo.
- Chỉ xóa hoặc giải phóng tài nguyên thuộc test đó.
- Chạy được sau khi assertion fail hoặc exception.
- An toàn khi chạy lại.
- Có thể xác minh đã hoàn tất.
- Không xóa dữ liệu dùng chung hoặc dữ liệu ngoài phạm vi.

Không coi việc test kết thúc là bằng chứng cleanup đã thành công.

## 3. Chọn fixture tối thiểu từ yêu cầu

Bắt đầu bằng việc phân rã test case, sau đó mới tạo fixture. Tránh tạo sẵn một bộ dữ liệu lớn rồi cố dùng cho mọi test.

### 3.1. Xác định hành vi và điều kiện quyết định

Với mỗi test, ghi:
1. Hành vi cần xác minh.
2. Điều kiện đầu vào ảnh hưởng hành vi.
3. Dữ liệu cần tồn tại.
4. Dữ liệu cần vắng mặt.
5. Quan hệ hoặc quyền cần có.
6. Điểm quan sát expected result.
7. Tài nguyên phát sinh trong lúc chạy.

Ví dụ kiểm tra cập nhật order:
- Hành vi: chuyển order từ DRAFT sang CONFIRMED.
- Điều kiện: user có quyền và order ở trạng thái DRAFT.
- Fixture: một user có quyền, một order DRAFT thuộc user hoặc tenant hợp lệ.
- Dữ liệu vắng mặt: chưa có event OrderConfirmed.
- Expected: trạng thái CONFIRMED và một event tương ứng.
- Cleanup: xóa order và event test hoặc rollback transaction theo cơ chế được chọn.

### 3.2. Tạo fixture phân biệt đúng và sai

Nếu test chỉ có dữ liệu thỏa điều kiện, implementation bỏ qua filter vẫn có thể pass. Hãy thêm một đối chứng không thỏa điều kiện khi nó giúp phát hiện lỗi.

| Quy tắc | Fixture tối thiểu có giá trị |
|---|---|
| Chỉ lấy order PAID | Một PAID và một PENDING |
| Chỉ owner đọc được resource | Một resource của owner và một của người khác |
| Sắp xếp theo ngày giảm dần | Ít nhất hai bản ghi có ngày khác nhau |
| Tie-breaker khi ngày trùng | Hai bản ghi trùng ngày, ID khác nhau |
| Giới hạn số lượng tối đa | Một giá trị dưới, đúng và trên giới hạn |
| Không tạo bản ghi khi validation fail | Trạng thái ban đầu không có bản ghi tương ứng |
| Không phát event khi rollback | Event sink ban đầu rỗng hoặc được lọc theo operation ID |

### 3.3. Dữ liệu âm và dữ liệu vắng mặt

Một số quy tắc cần chứng minh sự vắng mặt:
- Không có order cho customer.
- Không có permission.
- Không có reservation.
- Không có event.
- Không có file.
- Không có cache entry.

Cần xác minh phạm vi quan sát. Ví dụ “không có event” nên kiểm tra event có correlation ID của test trong khoảng thời gian hoặc partition liên quan, không chỉ kiểm tra một queue dùng chung đang rỗng.

## 4. Fixture nhỏ, rõ và dễ đọc

Fixture nên làm nổi bật điều kiện của test. Tên biến, ID và trạng thái cần mô tả ý nghĩa thay vì dùng dữ liệu ngẫu nhiên khó hiểu.

Ví dụ tốt:
- userWithoutExportPermission
- orderOwnedByAnotherTenant
- paidOrderAtBoundary
- reservationCreatedByCurrentTest

Tránh tên chung như data1, recordA, objectX nếu không có giải thích.

### 4.1. Dùng ID ổn định trong expected

Có thể dùng ID cố định trong test cô lập hoặc tạo ID ngẫu nhiên có lưu lại vào fixture context. Expected result phải lấy từ ID fixture vừa tạo, không đoán ID kế tiếp trong sequence.

Không giả định order đầu tiên luôn có ID 1 hoặc ID tiếp theo là max ID cộng một. Test khác, migration hoặc database sequence có thể làm thay đổi giá trị.

### 4.2. Tạo đúng quan hệ cần thiết

Nếu kiểm tra order thuộc customer:
- Tạo customer.
- Tạo order tham chiếu customer.
- Không cần tạo toàn bộ lịch sử giao dịch nếu không ảnh hưởng đến quy tắc.

Nếu database có foreign key, tạo dữ liệu theo thứ tự phụ thuộc. Khi cleanup, xóa theo thứ tự ngược hoặc dùng cơ chế cascade đã được xác minh.

### 4.3. Tránh fixture quá thông minh

Builder có quá nhiều default ngầm có thể làm test khó hiểu. Ví dụ builder tự tạo tenant, user, role, address, payment và inventory dù test chỉ cần một order.

Ưu tiên API fixture thể hiện rõ phần quan trọng:
~~~java
Order order = orderFixture()
    .forTenant(tenantA)
    .withStatus(PENDING)
    .ownedBy(customerA)
    .create();
~~~

Các default không liên quan có thể được ẩn, nhưng điều kiện quyết định phải hiện rõ tại test.

## 5. Chọn cách tạo fixture

Có nhiều cách tạo dữ liệu. Không có một cách phù hợp cho mọi loại test.

| Cách tạo | Phù hợp | Điểm cần lưu ý |
|---|---|---|
| Inline setup | Test nhỏ, ít dữ liệu | Có thể lặp code |
| Fixture builder | Object có nhiều field hoặc quan hệ | Tránh quá nhiều default ẩn |
| Factory | Tạo nhiều biến thể cùng loại | Phải kiểm soát dữ liệu phát sinh |
| Seed data | Bộ dữ liệu dùng chung có version | Dễ gây coupling và khó cleanup |
| SQL fixture | Integration test cần trạng thái chính xác | Phụ thuộc schema/database |
| API setup | E2E hoặc kiểm tra luồng thật | Setup chậm và có side effect |
| Snapshot/restore | Dataset lớn, môi trường cô lập | Chi phí và tính tương thích |
| In-memory fake | Unit/component test | Không thay thế bằng chứng integration |

### 5.1. Inline setup

Dùng khi dữ liệu đơn giản và việc tạo dữ liệu là một phần dễ hiểu của test.

~~~java
@Test
void rejectsOrderWithoutOwnerPermission() {
    Tenant tenant = tenantRepository.save(new Tenant("tenant-a"));
    User owner = userRepository.save(new User("owner", tenant));
    User caller = userRepository.save(new User("caller", tenant));
    Order order = orderRepository.save(new Order(owner, tenant, DRAFT));

    Response response = api.as(caller).get("/orders/" + order.getId());

    assertForbidden(response);
}
~~~

Ví dụ này cho thấy các đối tượng cần thiết ngay trong test. Nếu nhiều test lặp lại cùng cách tạo, có thể chuyển sang builder.

### 5.2. Builder

Builder phù hợp khi object có nhiều field nhưng test chỉ quan tâm một số field.

~~~java
Order order = orderFixture()
    .withStatus(PAID)
    .withTotal(500)
    .forTenant(tenantA)
    .create();
~~~

Builder nên:
- Có default hợp lệ.
- Cho phép ghi đè field quan trọng.
- Không tự ghi ra hệ thống ngoài ý muốn.
- Trả về handle chứa ID và thông tin cleanup.
- Báo lỗi rõ nếu thiếu dependency bắt buộc.

### 5.3. Factory

Factory hữu ích khi cần nhiều biến thể:
- User có role khác nhau.
- Order ở nhiều trạng thái.
- File thuộc nhiều loại.
- Resource thuộc nhiều tenant.

Factory không nên tự tạo quá nhiều dữ liệu không liên quan. Nếu tạo cả graph object, hãy công bố rõ graph đó và cung cấp cách xóa theo ownership.

### 5.4. Seed data

Seed data phù hợp cho dữ liệu nền ổn định như danh mục, cấu hình hoặc reference data. Tránh dùng seed chung cho mọi test nếu test có thể sửa các bản ghi đó.

Nếu seed được chia sẻ:
- Đánh dấu read-only.
- Không cho test mutate trực tiếp.
- Có version và cách khởi tạo rõ.
- Mỗi test tạo bản sao hoặc dữ liệu riêng khi cần sửa.

## 6. Phân biệt fixture dùng chung và fixture riêng

Fixture dùng chung giúp giảm thời gian setup nhưng làm tăng nguy cơ phụ thuộc.

| Loại | Ví dụ | Quy tắc |
|---|---|---|
| Immutable shared fixture | Danh mục quốc gia read-only | Có thể dùng chung nếu không thay đổi |
| Per-test fixture | Order được cập nhật trong test | Tạo mới cho từng test |
| Per-class fixture | Server hoặc container tốn thời gian khởi động | Không chứa trạng thái nghiệp vụ mutable dùng chung |
| Per-suite fixture | Dataset nền bất biến | Có version và cô lập quyền ghi |
| External shared resource | Sandbox account | Dùng namespace riêng hoặc serialize theo policy |

### 6.1. Dữ liệu chia sẻ phải bất biến

Nếu test có thể sửa fixture, fixture đó không thực sự an toàn để chia sẻ. Một test cập nhật role của user dùng chung có thể khiến test khác pass/fail tùy thời điểm.

Tách dữ liệu bất biến khỏi dữ liệu mutable. Với mutable fixture, tạo riêng cho từng test hoặc dùng transaction/snapshot cô lập.

### 6.2. Không dựa vào thứ tự test

Test B không được giả định Test A đã tạo customer. Nếu B cần customer, B phải tự tạo fixture hoặc nhận một dependency setup được quản lý rõ ở scope phù hợp.

Nếu test cần kiểm tra migration hoặc dữ liệu seed, hãy khai báo đó là tiền điều kiện suite và xác minh version trước khi chạy.

## 7. Setup và teardown theo vòng đời

Setup chuẩn bị trạng thái; teardown giải phóng tài nguyên sau test. Framework thường cung cấp hook như beforeEach/afterEach, setUp/tearDown hoặc fixture scope.

Một vòng đời tổng quát:

~~~mermaid
flowchart TD
    A["Bắt đầu test"] --> B["Tạo fixture context"]
    B --> C["Đăng ký cleanup ngay khi tạo tài nguyên"]
    C --> D["Thực hiện hành động"]
    D --> E["Assert response và side effects"]
    E --> F["Chạy cleanup trong finally/teardown"]
    F --> G["Xác minh tài nguyên đã được giải phóng"]
    G --> H["Kết thúc test"]
~~~

Điểm quan trọng: đăng ký cleanup ngay sau khi tạo tài nguyên thành công, không chờ đến cuối setup. Nếu bước tạo thứ hai thất bại, tài nguyên thứ nhất vẫn phải được dọn.

### 7.1. Cleanup trong finally

~~~java
Resource resource = resourceClient.create();
try {
    Response response = api.get(resource.id());
    assertSuccess(response);
} finally {
    resourceClient.deleteIfExists(resource.id());
}
~~~

Dùng finally hoặc cơ chế tương đương để cleanup chạy cả khi assertion hoặc thao tác giữa test ném exception.

### 7.2. Teardown không nên che lỗi gốc

Nếu assertion đã fail và cleanup cũng fail, báo cáo cần giữ được cả hai thông tin:
- Lỗi chính của test.
- Lỗi cleanup và tài nguyên còn sót.

Không để exception cleanup ghi đè hoàn toàn nguyên nhân test fail. Framework hoặc helper nên ghi nhận cleanup failure riêng.

### 7.3. Teardown phải có thứ tự

Nếu resource B phụ thuộc resource A, cleanup thường xóa B trước rồi A. Ví dụ:
- Xóa order item trước order nếu không có cascade.
- Xóa order trước customer.
- Hủy job trước khi xóa dữ liệu mà job có thể đọc.
- Thu hồi link/file trước khi xóa object storage.

Ghi thứ tự phụ thuộc trong fixture helper hoặc cleanup registry.

## 8. Đăng ký cleanup ngay khi tạo tài nguyên

Một lỗi phổ biến là chỉ thêm cleanup ở cuối setup. Nếu setup thất bại giữa chừng, tài nguyên đã tạo trước đó bị bỏ lại.

Mẫu quản lý resource:

~~~python
class CleanupStack:
    def __init__(self):
        self.actions = []

    def register(self, action):
        self.actions.append(action)

    def run(self):
        errors = []
        for action in reversed(self.actions):
            try:
                action()
            except Exception as error:
                errors.append(error)
        if errors:
            raise CleanupError(errors)
~~~

Sử dụng:
~~~python
cleanup = CleanupStack()
try:
    tenant = create_tenant()
    cleanup.register(lambda: delete_tenant_if_exists(tenant.id))

    user = create_user(tenant.id)
    cleanup.register(lambda: delete_user_if_exists(user.id))

    order = create_order(user.id)
    cleanup.register(lambda: delete_order_if_exists(order.id))

    run_test(order)
finally:
    cleanup.run()
~~~

Registry chạy theo thứ tự ngược: order, user, tenant. Trong dự án thật, cần tránh lambda giữ biến bị thay đổi; có thể dùng partial hoặc closure capture giá trị ID rõ ràng.

### 8.1. Cleanup idempotent

Hàm cleanup nên có thể gọi nhiều lần mà không gây hỏng trạng thái:
- Xóa nếu tồn tại.
- Hủy subscription nếu còn hoạt động.
- Đóng client nếu chưa đóng.
- Xóa file nếu có.
- Thu hồi credential nếu chưa thu hồi.

Ví dụ, delete resource đã xóa có thể trả 404. Helper có thể coi 404 là trạng thái đã cleanup nếu contract cho phép. Không nuốt mọi lỗi vì điều đó có thể che lỗi quyền hoặc lỗi kết nối.

### 8.2. Cleanup có timeout

Cleanup không nên chờ vô hạn. Đặt deadline phù hợp cho việc giải phóng tài nguyên, nhưng timeout cần tạo cảnh báo và ghi lại resource ID để xử lý sau. Không đánh dấu cleanup thành công chỉ vì test runner đã kết thúc.

## 9. Cleanup cho database

Database là nơi fixture thường được tạo nhiều nhất. Cần chọn chiến lược dựa trên loại test và transaction boundary.

### 9.1. Transaction rollback

Với test chạy trong một transaction được kiểm soát, có thể rollback sau test để hoàn nguyên dữ liệu.

Phù hợp khi:
- Tất cả thao tác nằm trong cùng connection/transaction.
- Code đang test không commit transaction độc lập.
- Không có worker hoặc service khác cần đọc dữ liệu đã commit.
- Test không cần xác minh commit thực sự.

Không phù hợp khi:
- API chạy qua process khác.
- Test kiểm tra transaction commit.
- Async worker đọc dữ liệu từ database khác.
- Side effect đã xảy ra ở hệ thống ngoài transaction.

### 9.2. Xóa theo test namespace

Với integration hoặc E2E test, mỗi test có thể dùng một namespace riêng như testRunId hoặc tenant test riêng. Cleanup xóa dữ liệu theo namespace đó.

Ví dụ:
~~~sql
DELETE FROM order_items
WHERE order_id IN (
  SELECT id FROM orders WHERE test_run_id = :test_run_id
);

DELETE FROM orders
WHERE test_run_id = :test_run_id;
~~~

Cần kiểm tra foreign key, trigger và thứ tự xóa. Không dùng điều kiện quá rộng như xóa toàn bộ bảng orders.

### 9.3. Cascade delete

Cascade có thể giúp dọn graph dữ liệu, nhưng không nên giả định nó luôn đúng:
- Có bảng audit không được cascade.
- Có event/outbox cần giữ.
- Có quan hệ dùng chung.
- Có trigger tạo side effect khác.
- Có soft delete thay vì hard delete.

Test cleanup cần xác minh tài nguyên con và các bản ghi phụ theo chính sách.

### 9.4. Dữ liệu test có nhãn

Có thể thêm test_run_id hoặc marker riêng vào dữ liệu do test tạo. Marker giúp cleanup và điều tra tài nguyên sót. Không thêm field test-only vào production schema nếu không có lý do và thiết kế được phê duyệt; có thể dùng namespace ID, metadata hoặc bảng quản lý riêng trong môi trường test.

## 10. Cleanup cho file và object storage

Tệp có thể tồn tại ngoài database:
- File tạm trên disk.
- Object trong bucket.
- Thumbnail hoặc preview.
- Multipart upload.
- Presigned URL.
- Search index hoặc metadata cache.

Test cần ghi lại storage key ngay khi upload thành công. Cleanup xóa đúng key và kiểm tra object không còn truy cập được theo policy.

### 10.1. File tạm

Dùng thư mục tạm riêng cho từng test hoặc test run. Không ghi đè file dùng chung. Đóng file handle trước khi xóa để tránh lỗi trên Windows hoặc hệ điều hành khóa file đang mở.

### 10.2. Object storage

Mỗi test nên có prefix riêng, ví dụ:
~~~text
test-runs/<run-id>/<test-id>/uploads/<generated-file-id>
~~~

Không dùng prefix chung mà cleanup có thể xóa object của test đang chạy song song. Kiểm tra cả object version nếu bucket bật versioning.

### 10.3. Upload thất bại giữa chừng

Mô phỏng lỗi sau khi tạo multipart upload nhưng trước khi hoàn tất. Cleanup cần abort multipart upload hoặc chạy lifecycle rule trong môi trường test. Xác minh không còn upload session hoặc object tạm ngoài dự kiến.

## 11. Cleanup cho queue, event và background job

Message broker và worker tạo trạng thái bất đồng bộ, nên cleanup phức tạp hơn xóa bản ghi.

Test có thể:
- Dùng topic/queue riêng theo test run.
- Gắn correlation ID hoặc test namespace vào message.
- Dừng consumer trước khi cleanup nếu cần.
- Chờ job hoàn tất hoặc hủy job.
- Xác minh dead-letter queue không chứa message của test.
- Xóa hoặc hết hạn subscription riêng.
- Đảm bảo không xóa message của test khác.

Không purge queue dùng chung sau mỗi test. Việc đó có thể làm mất message của test song song hoặc dữ liệu môi trường khác.

### 11.1. Cleanup khi job đang chạy

Nếu job đã bắt đầu, chỉ xóa record nguồn có thể khiến worker lỗi hoặc tạo dữ liệu rác. Hãy:
1. Yêu cầu cancel theo API/job contract.
2. Chờ trạng thái terminal hoặc xác nhận worker đã dừng.
3. Dọn resource phụ.
4. Xóa dữ liệu nguồn cuối cùng.
5. Kiểm tra không có retry hoặc scheduled task còn chạy.

### 11.2. Event đã publish

Không thể luôn “xóa” event khỏi broker sau khi consumer đã nhận. Với test event-driven, cách an toàn là cô lập topic/subscription hoặc lọc bằng event ID/correlation ID, sau đó dọn state do consumer tạo.

## 12. Cleanup cho dịch vụ bên ngoài và sandbox

External service có thể có tài khoản, giao dịch, webhook hoặc tài nguyên không nằm trong database nội bộ.

Quy tắc:
- Chỉ dùng sandbox hoặc endpoint được phê duyệt.
- Tạo resource với reference riêng cho test.
- Ghi lại reference ngay khi provider trả về.
- Dùng API cleanup/void/cancel phù hợp.
- Xác minh trạng thái cuối qua API tra cứu.
- Không dùng thao tác xóa nếu provider yêu cầu giữ audit history.
- Có phương án xử lý khi cleanup API cũng timeout.

### 12.1. Payment sandbox

Nếu test tạo payment intent hoặc authorization:
- Lưu provider reference.
- Dùng idempotency key gắn với test.
- Void hoặc cancel nếu chưa capture.
- Refund theo quy trình sandbox nếu đã capture và test được phép.
- Xác minh ledger và trạng thái provider.
- Không coi response timeout là bằng chứng giao dịch chưa tồn tại.

### 12.2. Email, SMS và notification

Không gửi tới địa chỉ hoặc số điện thoại thật trong test. Dùng sink, sandbox hoặc fake provider. Cleanup có thể xóa message trong test inbox hoặc reset fixture, nhưng không thể thu hồi notification đã được gửi ra ngoài.

### 12.3. External account và quota

Test có thể tiêu thụ quota sandbox. Ghi rõ giới hạn, account owner và cách reset. Nếu provider không hỗ trợ xóa resource, dùng namespace có TTL hoặc tạo account riêng cho test suite.

## 13. Tính độc lập và cô lập test

Test isolation nghĩa là một test không làm thay đổi kết quả của test khác ngoài các dependency dùng chung đã được kiểm soát.

### 13.1. Các nguồn phụ thuộc thường gặp

- Bản ghi database dùng chung.
- Static/global state.
- Singleton cache.
- System clock.
- Random seed.
- Environment variable bị sửa.
- Port cố định.
- File path cố định.
- Queue/topic dùng chung.
- Tài khoản sandbox dùng chung.
- Rate limit hoặc quota dùng chung.
- Test phụ thuộc thứ tự hoặc trạng thái test trước.

### 13.2. Cô lập bằng namespace

Tạo namespace duy nhất theo test run và test case cho:
- Tenant hoặc owner.
- Object storage prefix.
- Queue/topic.
- Cache key.
- File path.
- External reference.
- Correlation ID.

Namespace giúp tìm và dọn tài nguyên. Nó không thay thế authorization; test vẫn cần xác minh scope thực tế.

### 13.3. Cô lập bằng transaction hoặc container

Có thể dùng:
- Transaction rollback cho test repository.
- Database/schema/container riêng cho suite.
- Container riêng cho dependency.
- In-memory fake cho unit test.
- Sandbox account riêng cho integration test.

Chọn mức cô lập phù hợp với hành vi cần kiểm tra. Nếu test phải chứng minh commit, không thể chỉ dựa vào rollback transaction ở cùng connection.

### 13.4. Test không được phụ thuộc thứ tự

Một test chạy sau test khác phải nhận được cùng điều kiện đầu vào như khi chạy riêng. Nếu test cần trạng thái do một workflow tạo, hãy tạo workflow đó trong chính test hoặc dùng fixture setup có version và được quản lý rõ.

## 14. Test song song và tránh xung đột dữ liệu

Khi chạy song song, hai test có thể:
- Dùng cùng username hoặc email unique.
- Cập nhật cùng một bản ghi.
- Xóa fixture của nhau.
- Dùng cùng file path hoặc queue.
- Vượt rate limit chung.
- Gọi sandbox với cùng idempotency key.

### 14.1. Dùng dữ liệu định danh riêng

Mỗi test tạo giá trị unique trong namespace của nó. Tránh timestamp đơn thuần làm ID vì độ phân giải có thể không đủ khi nhiều worker chạy cùng lúc. Có thể dùng UUID hoặc testRunId kết hợp test case ID.

### 14.2. Không chia sẻ mutable fixture song song

Fixture immutable có thể chia sẻ. Fixture mutable cần tạo riêng, copy hoặc bảo vệ bằng cơ chế đồng bộ có chủ đích. Lock chỉ nên dùng khi tài nguyên thật sự không thể cô lập; lock làm giảm concurrency và có thể gây deadlock.

### 14.3. Cleanup chỉ xóa dữ liệu của chính test

Cleanup phải lọc theo resource ID hoặc namespace được test sở hữu. Không xóa theo điều kiện rộng như “mọi bản ghi có status TEST” nếu nhiều suite có thể chạy cùng lúc.

### 14.4. Kiểm tra race ở cleanup

Một test có thể kết thúc trong khi background worker vẫn sử dụng fixture. Cleanup quá sớm gây lỗi khó tái lập. Chờ job terminal, hủy worker hoặc dùng lease/ownership để biết tài nguyên còn được sử dụng hay không.

## 15. Determinism: thời gian, random và thứ tự

Fixture độc lập vẫn có thể flaky nếu phụ thuộc thời gian thật hoặc dữ liệu ngẫu nhiên không kiểm soát.

### 15.1. Clock control

Dùng clock giả hoặc clock injection để kiểm tra:
- Hết hạn token.
- Khoảng thời gian retention.
- Ngày bắt đầu/kết thúc.
- Retry backoff.
- Scheduled job.
- Ranh giới timezone và daylight saving.

Tránh chờ thật nhiều phút để test expiry. Đặt thời điểm bằng clock test và tiến thời gian có kiểm soát.

### 15.2. Random seed

Nếu test dùng random data:
- Ghi seed khi test fail.
- Có thể chạy lại với seed đó.
- Đảm bảo dữ liệu sinh ra vẫn tuân theo constraint.
- Không dùng random để tạo điều kiện quyết định mà không kiểm tra expected.

Với test property-based, seed và shrinking output là bằng chứng quan trọng để tái lập lỗi.

### 15.3. Thứ tự truy vấn

Không giả định database trả dữ liệu theo insertion order. Nếu thứ tự có ý nghĩa, query cần ORDER BY và fixture cần expected order rõ ràng.

### 15.4. Locale và timezone

Đặt locale/timezone rõ trong test nếu chúng ảnh hưởng parsing, formatting hoặc sort. Không dựa vào cấu hình máy developer hoặc runner.

## 16. Fixture cho các cấp độ test

Mỗi cấp độ có yêu cầu setup và cleanup khác nhau.

| Cấp độ | Fixture phù hợp | Cleanup |
|---|---|---|
| Unit | Object nhỏ, fake, clock giả | Reset object/state |
| Component | DB local hoặc fake repository, dependency stub | Rollback hoặc xóa namespace |
| Integration | Database, broker, storage test | Xóa resource, reset container hoặc schema |
| API | Principal, resource, request fixture | Xóa dữ liệu và thu hồi credential |
| E2E | Luồng user, browser, sandbox | Đóng session, hủy job và dọn tài nguyên |
| Performance | Dataset có quy mô xác định | Restore snapshot hoặc xóa dataset riêng |

Không tạo fixture E2E nặng cho một quy tắc thuần logic. Ngược lại, không dùng fake repository để kết luận rằng transaction và database constraint thật hoạt động đúng.

## 17. Ví dụ với pytest fixture

Pytest hỗ trợ fixture scope và teardown bằng yield. Ví dụ:

~~~python
import pytest

@pytest.fixture
def tenant(api_client):
    created = api_client.create_tenant({"name": "test-tenant"})
    try:
        yield created
    finally:
        api_client.delete_tenant_if_exists(created["id"])

@pytest.fixture
def customer(api_client, tenant):
    created = api_client.create_customer({
        "tenantId": tenant["id"],
        "name": "Test Customer"
    })
    try:
        yield created
    finally:
        api_client.delete_customer_if_exists(created["id"])

def test_customer_can_read_own_profile(api_client, customer):
    response = api_client.as_user(customer).get("/profile")

    assert response.status_code == 200
    assert response.json()["id"] == customer["id"]
~~~

Ở đây:
- Tenant được tạo trước customer.
- Customer cleanup chạy trước tenant do dependency teardown theo thứ tự ngược.
- Mỗi test nhận fixture riêng theo scope mặc định function.
- Delete helper cần xử lý trạng thái đã xóa theo contract và báo lỗi thực sự.

### 17.1. Scope fixture

- function: mỗi test một fixture.
- class: dùng chung trong một class.
- module: dùng chung trong một module.
- session: dùng chung toàn bộ test session.

Scope càng rộng, chi phí setup có thể giảm nhưng nguy cơ chia sẻ trạng thái càng cao. Chỉ dùng scope rộng cho resource bất biến hoặc resource có isolation được chứng minh.

### 17.2. Tránh fixture phụ thuộc ngầm

Fixture A phụ thuộc B cần khai báo qua tham số hoặc dependency rõ ràng. Không truy cập global registry hoặc biến môi trường ẩn để lấy resource mà test không biết.

## 18. Ví dụ với JUnit và resource lifecycle

JUnit có thể dùng setup/teardown hoặc extension quản lý resource.

~~~java
class OrderApiTest {
    private Tenant tenant;
    private Customer customer;
    private Order order;

    @BeforeEach
    void setUp() {
        tenant = tenantFixture.createUnique();
        customer = customerFixture.createFor(tenant);
        order = orderFixture.createFor(customer, OrderStatus.DRAFT);
    }

    @AfterEach
    void tearDown() {
        orderFixture.deleteIfExists(order);
        customerFixture.deleteIfExists(customer);
        tenantFixture.deleteIfExists(tenant);
    }

    @Test
    void confirmsDraftOrder() {
        Response response = orderApi.confirm(order.id());

        assertEquals(200, response.statusCode());
        assertEquals(OrderStatus.CONFIRMED, orderApi.get(order.id()).status());
    }
}
~~~

Nếu setup có thể fail giữa chừng, các field chưa được gán cần được kiểm tra null hoặc dùng cleanup registry để chỉ dọn những tài nguyên đã tạo thành công. Extension/AutoCloseable có thể giúp đóng tài nguyên theo thứ tự ngược.

## 19. Fixture theo kiểu arrange, act, assert

AAA giúp test đọc rõ:
- **Arrange:** tạo fixture và tiền điều kiện.
- **Act:** thực hiện hành động đang kiểm tra.
- **Assert:** so sánh kết quả thực tế với expected.

~~~text
Arrange:
  tenant A và tenant B
  user A thuộc tenant A
  order B thuộc tenant B

Act:
  user A gọi API đọc order B

Assert:
  response bị từ chối theo contract
  body không chứa dữ liệu order B
  order B không thay đổi
  không có event thành công

Cleanup:
  xóa order B
  xóa user A
  xóa hai tenant
~~~

Cleanup thường nằm trong teardown/finally, nhưng nên được mô tả trong test design để người review biết tài nguyên nào cần giải phóng.

### 19.1. Không để Arrange lấn át Act và Assert

Nếu test cần 80 dòng setup cho một assertion đơn giản, hãy xem xét:
- Builder có tên rõ.
- Factory có default hợp lệ.
- Fixture helper theo domain.
- Tách test theo từng quy tắc.
- Dùng test data object có thể đọc được.

Không gom mọi logic vào một helper chung khiến test không còn thể hiện điều kiện đang kiểm tra.

## 20. Fixture cho lỗi và cleanup khi test thất bại

Test có thể fail ở bất kỳ giai đoạn nào:
- Tạo resource.
- Gửi request.
- Assertion.
- Chờ async job.
- Gọi cleanup.
- Kết nối môi trường.

### 20.1. Partial setup

Giả sử test tạo tenant thành công nhưng tạo customer thất bại. Cleanup vẫn phải xóa tenant. Vì vậy, đăng ký cleanup ngay sau từng bước tạo thành công.

### 20.2. Assertion fail

Teardown vẫn chạy. Trước khi xóa, có thể lưu snapshot hoặc evidence cần thiết để điều tra. Không xóa dữ liệu quan trọng trước khi capture bằng chứng nếu quy trình debug yêu cầu giữ lại.

### 20.3. Process bị kill

Finally/teardown không bảo đảm chạy khi process bị kill, máy mất điện hoặc runner bị dừng cưỡng bức. Với resource ngoài process:
- Gắn TTL hoặc expiration nếu hỗ trợ.
- Dùng janitor job dọn namespace cũ.
- Ghi ownership và createdAt.
- Có lệnh cleanup thủ công an toàn.
- Không để cleanup job xóa tài nguyên của run còn hoạt động.

### 20.4. Cleanup thất bại

Khi cleanup thất bại:
- Ghi resource ID và lỗi.
- Đánh dấu test/run có leaked resource.
- Retry cleanup có giới hạn nếu thao tác idempotent.
- Chuyển sang xử lý thủ công nếu cần.
- Không báo PASS toàn diện nếu tiêu chí yêu cầu cleanup thành công.

## 21. TTL và janitor cho tài nguyên test

TTL hữu ích cho tài nguyên không thể cleanup ngay hoặc có thể bị bỏ lại sau crash.

Ví dụ:
- Test tenant hết hạn sau một khoảng thời gian.
- File prefix có tag test run.
- Sandbox job có expiration.
- Cache key có TTL ngắn.
- Temporary credential tự hết hạn.

Janitor nên:
1. Chỉ quét namespace được đánh dấu dành cho test.
2. Bỏ qua run còn hoạt động hoặc có lease hợp lệ.
3. Kiểm tra tuổi tài nguyên theo policy.
4. Xóa theo thứ tự dependency.
5. Ghi audit/log về những gì đã dọn.
6. Báo cáo lỗi và cho phép chạy lại an toàn.

Không dùng TTL quá ngắn khiến test đang chạy bị xóa giữa chừng. TTL phải lớn hơn thời gian chạy tối đa cộng khoảng an toàn.

## 22. Xác minh cleanup

Cleanup cần có assertion riêng khi việc rò rỉ tài nguyên là rủi ro.

| Tài nguyên | Bằng chứng cleanup |
|---|---|
| Database row | Query theo ID không còn bản ghi hoặc trạng thái deleted đúng |
| File tạm | File không còn tồn tại và handle đã đóng |
| Object storage | HEAD/get theo key trả trạng thái không tồn tại theo contract |
| Queue/job | Job terminal/cancelled, không còn retry đang hoạt động |
| Subscription | Subscription đã đóng hoặc bị thu hồi |
| External payment | Provider reference ở trạng thái void/refund/cancel phù hợp |
| Credential | Token/key không còn hiệu lực |
| Cache | Key đã bị invalidated hoặc hết TTL theo policy |
| Container/client | Tài nguyên đã đóng, port được giải phóng |

Không cần kiểm tra mọi loại tài nguyên cho mọi test. Chỉ xác minh những gì test đã tạo hoặc có trách nhiệm quản lý.

### 22.1. Cleanup và business state khác nhau

Xóa fixture không phải lúc nào cũng đúng. Một test kiểm tra audit hoặc retention có thể cần giữ bản ghi để assertion. Một test payment có thể cần void thay vì delete. Cleanup phải tôn trọng semantics của resource.

### 22.2. Giữ bằng chứng nhưng dọn dữ liệu

Có thể lưu:
- Test ID và run ID.
- Resource ID.
- Response đã loại secret.
- Trace ID.
- Kết quả cleanup.
- Snapshot tối thiểu được phép.

Không lưu toàn bộ dữ liệu nhạy cảm chỉ để debug. Evidence phải tuân theo chính sách bảo vệ dữ liệu.

## 23. Những anti-pattern về fixture

| Anti-pattern | Vì sao có vấn đề | Cách sửa |
|---|---|---|
| Một dataset lớn dùng cho mọi test | Coupling và khó hiểu | Fixture riêng theo quy tắc |
| Test phụ thuộc test trước | Chạy riêng sẽ fail | Tự tạo precondition |
| ID cố định trong môi trường chia sẻ | Trùng khóa khi chạy song song | Namespace/ID unique |
| Dựa vào sequence tiếp theo | Thứ tự chạy làm đổi ID | Lấy ID từ kết quả tạo |
| Global mutable fixture | Test ảnh hưởng lẫn nhau | Immutable shared hoặc per-test |
| Cleanup ở cuối setup | Setup fail để lại resource | Register cleanup ngay sau create |
| Cleanup nuốt mọi exception | Che tài nguyên bị rò rỉ | Ghi nhận và báo cleanup failure |
| Xóa toàn bộ bảng test | Xóa dữ liệu test khác | Xóa theo ownership/namespace |
| Purge queue dùng chung | Mất message của suite khác | Queue riêng hoặc correlation scope |
| Sleep cố định để chờ job | Flaky và chậm | Poll điều kiện với deadline |
| Dùng dữ liệu production | Rủi ro lộ thông tin | Synthetic hoặc data được phê duyệt |
| Helper tạo quá nhiều default | Test khó biết tiền điều kiện | Builder rõ field quyết định |
| Không xác minh cleanup | Tài nguyên rác tích lũy | Cleanup assertion và janitor |

## 24. Bộ test case mẫu cho fixture lifecycle

| Test ID | Tình huống | Expected |
|---|---|---|
| FIX-01 | Test tạo fixture tối thiểu | Chỉ tạo resource cần thiết |
| FIX-02 | Setup tạo resource A rồi tạo B thất bại | A vẫn được cleanup |
| FIX-03 | Assertion fail | Teardown vẫn chạy |
| FIX-04 | Cleanup được gọi hai lần | Kết quả an toàn, không side effect trùng |
| FIX-05 | Hai test chạy song song | Không dùng chung mutable data |
| FIX-06 | Hai test cùng tạo unique resource | Không xung đột ID/unique key |
| FIX-07 | Test kết thúc nhưng job còn chạy | Job được cancel/chờ terminal trước cleanup |
| FIX-08 | Process bị dừng cưỡng bức | TTL/janitor tìm được resource mồ côi |
| FIX-09 | Cleanup provider timeout | Có trạng thái pending và retry an toàn |
| FIX-10 | Fixture có quan hệ cha/con | Cleanup đúng thứ tự |
| FIX-11 | Shared seed bị test cố sửa | Mutation bị ngăn hoặc cô lập |
| FIX-12 | Test chạy lại nhiều lần | Cùng expected, không tích lũy dữ liệu |
| FIX-13 | Test đổi clock/random seed | Kết quả tái lập theo cấu hình |
| FIX-14 | Cleanup xóa resource ngoài namespace | Test phải phát hiện hoặc ngăn thao tác |
| FIX-15 | Dọn dữ liệu có audit requirement | Evidence được giữ theo policy |

### 24.1. Test independence

Chạy một test:
- Riêng lẻ.
- Lặp nhiều lần.
- Trước và sau test khác.
- Trong nhóm chạy song song.
- Với thứ tự test được xáo trộn.

Expected result phải không đổi, trừ các giá trị ngẫu nhiên được phép và đã được capture để tái lập.

### 24.2. Test cleanup sau failure

Cố ý làm assertion fail trong một test kiểm soát. Sau đó kiểm tra:
- Resource của test đã được dọn.
- Resource của test khác vẫn tồn tại.
- Cleanup error được báo nếu có.
- Run ID vẫn đủ để điều tra.

## 25. Quy trình thiết kế fixture cho một test case

1. Đọc requirement và xác định đúng quy tắc cần chứng minh.
2. Xác định actor, resource, quan hệ và trạng thái ban đầu.
3. Liệt kê dữ liệu phải có và dữ liệu phải vắng mặt.
4. Chọn fixture nhỏ nhất phân biệt hành vi đúng/sai.
5. Chọn cơ chế tạo: inline, builder, factory, seed hoặc API setup.
6. Xác định scope: per-test, per-class, per-suite hay immutable shared.
7. Ghi lại tài nguyên phát sinh và đăng ký cleanup.
8. Thực hiện test và kiểm tra response, state, side effects.
9. Chạy cleanup theo thứ tự phụ thuộc.
10. Xác minh tài nguyên đã được giải phóng.
11. Chạy test riêng, lặp và song song khi phù hợp.
12. Lưu fixture ID, test ID, evidence và cleanup result.

### 25.1. Mẫu mô tả fixture

~~~text
Test Case ID: TC-ORDER-OWNER-04
Requirement: REQ-ORDER-AUTH-02

Fixture:
  tenant A: create unique
  user A: role CUSTOMER, tenant A
  tenant B: create unique
  user B: role CUSTOMER, tenant B
  order B: owned by user B, status PAID

Expected precondition:
  order B exists
  caller user A has no permission on tenant B
  no operation is pending

Action:
  user A requests GET order B

Expected:
  deny according to API contract
  response contains no order data
  order B remains unchanged
  no success event or notification

Cleanup:
  delete order B
  delete user A and user B
  delete tenant A and tenant B
  verify all test-owned resources are absent

Isolation:
  unique run ID and resource IDs
  no shared mutable fixture
~~~

### 25.2. Mẫu cleanup registry

~~~text
Resource ownership:
  runId: RUN-2026-001
  testId: TC-ORDER-OWNER-04

Registered cleanup actions:
  1. delete order O-TEST-04 if present
  2. revoke test credential C-TEST-04 if active
  3. delete user U-TEST-A if present
  4. delete tenant T-TEST-A if present

Cleanup policy:
  reverse creation order
  idempotent operations
  bounded timeout
  retain failure evidence
  retry only when safe

Verification:
  resource lookup returns absent/deleted
  no active job references the fixture
  no test-owned object remains in storage
~~~

## 26. Truy vết fixture với requirement và test result

Fixture cần có định danh để người khác hiểu dữ liệu được tạo vì lý do gì.

| Trace item | Ví dụ |
|---|---|
| Requirement ID | REQ-ORDER-AUTH-02 |
| Test Case ID | TC-ORDER-OWNER-04 |
| Fixture ID | FIX-ORDER-OWNER-04 |
| Run ID | RUN-2026-001 |
| Resource IDs | T-TEST-A, U-TEST-A, O-TEST-04 |
| Setup method | orderFixture builder |
| Isolation scope | Per-test |
| Cleanup method | Cleanup registry |
| Cleanup result | PASS |
| Evidence | Response, DB snapshot, audit trace |

Khi test fail, fixture ID và run ID giúp tái tạo điều kiện và tìm tài nguyên còn sót. Không dùng ID bí mật hoặc token thật làm nhãn.

## 27. Review chi phí và độ phức tạp của fixture

Fixture quá nhỏ có thể bỏ qua điều kiện quan trọng; fixture quá lớn làm test chậm và khó hiểu. Review nên cân bằng:
- Số lượng resource cần tạo.
- Số quan hệ và constraint.
- Thời gian setup.
- Chi phí gọi API ngoài.
- Khả năng chạy song song.
- Khả năng tái lập.
- Khả năng cleanup.
- Độ rõ của expected result.

Nếu một fixture được nhiều test dùng, hãy xem liệu phần chung có thực sự bất biến hay chỉ đang che giấu dependency. Tách fixture theo mục đích thường giúp xác định nguyên nhân fail nhanh hơn.

### 27.1. Khi nào nên dùng dataset lớn?

Dataset lớn phù hợp khi mục tiêu là:
- Hiệu năng và tải.
- Query plan hoặc phân trang sâu.
- Batch processing.
- Memory usage.
- Khả năng xử lý dữ liệu phân phối.

Không dùng dataset lớn cho test unit của một quy tắc đơn giản. Tách test chức năng nhỏ khỏi test hiệu năng và quản lý dataset lớn bằng snapshot hoặc lifecycle riêng.

### 27.2. Khi nào nên dùng shared environment?

Chỉ dùng khi dependency không thể tạo riêng hoặc cần kiểm tra hành vi tích hợp chung. Khi đó:
- Đặt namespace riêng.
- Kiểm soát concurrency.
- Không xóa tài nguyên ngoài ownership.
- Ghi rõ giới hạn và cleanup owner.
- Có quy trình phục hồi khi test bị ngắt.

## 28. Checklist review fixture tối thiểu, độc lập và cleanup

**Thiết kế dữ liệu**
- Fixture có phục vụ trực tiếp quy tắc cần kiểm tra?
- Có đối chứng để phát hiện implementation sai?
- Dữ liệu vắng mặt có được xác minh?
- ID và tên có dễ đọc, ổn định hoặc được capture?
- Quan hệ chỉ được tạo khi cần?
- Không dùng dữ liệu thật hoặc secret ngoài policy?

**Độc lập**
- Test có chạy được một mình?
- Test có chạy lặp mà không tích lũy dữ liệu?
- Không phụ thuộc thứ tự test?
- Mutable fixture có được tạo riêng?
- Shared fixture có bất biến?
- Test song song có namespace riêng?
- Clock, random, locale và timezone được kiểm soát?

**Setup và cleanup**
- Cleanup được đăng ký ngay sau khi tạo resource?
- Cleanup chạy khi assertion hoặc setup fail?
- Thứ tự cleanup đúng dependency?
- Cleanup idempotent và có timeout?
- Cleanup failure được báo, không bị nuốt?
- Có kiểm tra tài nguyên ngoài database?
- Job/worker đã dừng trước khi xóa dữ liệu nguồn?
- Có TTL/janitor cho process crash nếu cần?

**Bằng chứng và truy vết**
- Fixture ID, Test Case ID và Run ID được liên kết?
- Expected result nêu trạng thái trước/sau?
- Có xác minh cleanup?
- Evidence giữ đủ để điều tra nhưng không chứa secret?
- Có thể tái lập test fail bằng fixture đã ghi?
- Phạm vi cleanup không thể xóa dữ liệu của test khác?

## 29. Kết luận

Fixture tốt làm cho test dễ hiểu, tái lập và an toàn khi chạy độc lập hoặc song song. Hãy bắt đầu từ quy tắc cần chứng minh, tạo tập dữ liệu nhỏ nhất có thể phân biệt hành vi đúng và sai, rồi xác định rõ scope và ownership của từng tài nguyên. Dữ liệu chia sẻ chỉ nên dùng khi bất biến; dữ liệu có thể thay đổi cần được cô lập theo test hoặc test run.

Cleanup là một phần của thiết kế fixture, không phải công việc phụ sau khi test xong. Đăng ký cleanup ngay khi tạo tài nguyên, dọn theo thứ tự phụ thuộc, xử lý cả lỗi giữa chừng và xác minh kết quả. Với tài nguyên ngoài process, dùng namespace, TTL hoặc janitor có ownership rõ ràng. Khi fixture, test case, run ID, evidence và cleanup result được liên kết, nhóm có thể tin cậy hơn vào kết quả tự động hóa và điều tra lỗi mà không để lại dữ liệu rác cho lần chạy tiếp theo.
