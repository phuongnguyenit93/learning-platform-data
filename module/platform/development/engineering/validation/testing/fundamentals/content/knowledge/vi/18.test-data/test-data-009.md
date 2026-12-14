# Tách dữ liệu của từng phép kiểm thử và chuẩn bị khả năng dọn dẹp

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao dữ liệu của một phép kiểm thử cần được cô lập khỏi dữ liệu của phép kiểm thử khác.
2. Thiết kế vòng đời dữ liệu gồm chuẩn bị, tạo, sử dụng, lưu bằng chứng và dọn dẹp.
3. Chọn cách tạo dữ liệu phù hợp: fixture, factory, API setup, dữ liệu seed, transaction hoặc môi trường tạm thời.
4. Quản lý dữ liệu dùng chung, dữ liệu riêng từng test và dữ liệu riêng từng lần chạy.
5. Xử lý xung đột khi test chạy song song, chạy lại hoặc bị gián đoạn.
6. Thiết kế cleanup an toàn, có phạm vi, có thể chạy lặp và không xóa bằng chứng cần điều tra.
7. Phát hiện dữ liệu mồ côi, kiểm soát thời gian lưu giữ và bảo vệ dữ liệu nhạy cảm trong môi trường kiểm thử.

## 1. Vì sao cần tách dữ liệu của từng phép kiểm thử?

Một bộ kiểm thử có thể gồm hàng trăm hoặc hàng nghìn test. Nhiều test cùng sử dụng tài khoản, sản phẩm, đơn hàng, tồn kho hoặc bản ghi trong cơ sở dữ liệu. Nếu một test thay đổi dữ liệu mà test khác đang dùng, kết quả có thể phụ thuộc vào thứ tự chạy.

Ví dụ:

- TC-01 đặt hai sản phẩm và làm tồn kho giảm từ 5 xuống 3.
- TC-02 giả định tồn kho ban đầu vẫn là 5.
- Khi chạy riêng TC-02, test PASS; khi chạy sau TC-01, test FAIL.

TC-02 đang phụ thuộc vào trạng thái do một test khác để lại. Kết quả của nó không còn phản ánh riêng chức năng cần kiểm tra.

Một tình huống khác là hai worker cùng chạy test tạo đơn với mã cố định ORDER-001. Một worker tạo đơn trước, worker còn lại nhận lỗi trùng mã. Test có thể thất bại ngẫu nhiên dù chức năng đặt hàng không có lỗi.

**Cô lập dữ liệu kiểm thử (test data isolation)** là cách tổ chức dữ liệu và trạng thái để mỗi phép kiểm thử hoặc mỗi lần chạy có phạm vi dữ liệu rõ ràng, hạn chế tác động không mong muốn qua lại. Mục tiêu là làm cho kết quả:

- Có thể lặp lại với cùng điều kiện.
- Ít phụ thuộc thứ tự chạy.
- An toàn khi chạy song song.
- Dễ điều tra khi thất bại.
- Có thể dọn dẹp mà không ảnh hưởng dữ liệu khác.

Cô lập dữ liệu không nhất thiết có nghĩa mỗi test phải có một cơ sở dữ liệu riêng. Có thể dùng namespace, mã định danh riêng, transaction, schema riêng hoặc môi trường tạm thời tùy cấp độ kiểm thử và chi phí.

## 2. Vòng đời dữ liệu kiểm thử

Dữ liệu kiểm thử nên được quản lý như một tài nguyên có vòng đời, thay vì tạo tùy tiện trước lúc chạy rồi để lại vô thời hạn.

~~~mermaid
flowchart TD
    A["Xác định mục tiêu và dữ liệu cần có"] --> B["Chọn phạm vi cô lập và chủ sở hữu"]
    B --> C["Tạo dữ liệu và xác minh tiền điều kiện"]
    C --> D["Thực hiện test"]
    D --> E["Thu thập kết quả và bằng chứng"]
    E --> F{"Cần giữ dữ liệu để điều tra?"}
    F -->|"Có"| G["Đánh dấu giữ lại có thời hạn"]
    F -->|"Không"| H["Chạy cleanup theo phạm vi"]
    G --> I["Hết hạn lưu giữ"]
    I --> H
    H --> J["Xác minh cleanup và ghi nhận"]
~~~

Một vòng đời cơ bản có các giai đoạn:

1. **Thiết kế:** xác định dữ liệu nào cần thiết, trạng thái ban đầu và cách cô lập.
2. **Setup:** tạo hoặc khôi phục dữ liệu trước khi chạy.
3. **Verify setup:** xác minh dữ liệu thực sự đáp ứng tiền điều kiện.
4. **Execute:** thực hiện thao tác kiểm thử và quan sát kết quả.
5. **Capture evidence:** lưu kết quả, ID, log hoặc trạng thái cần thiết.
6. **Cleanup hoặc retain:** dọn dữ liệu hoặc giữ lại có kiểm soát để điều tra.
7. **Verify cleanup:** xác minh tài nguyên đã được dọn hoặc được đánh dấu giữ lại đúng chính sách.

Nếu test bị hủy giữa chừng, cleanup vẫn cần có cơ hội chạy. Nếu máy chạy test bị tắt đột ngột, cần cơ chế phát hiện và xử lý dữ liệu còn sót.

## 3. Phân loại dữ liệu theo phạm vi sử dụng

Không phải dữ liệu nào cũng cần tạo mới cho mỗi test. Phân loại trước giúp chọn cách quản lý hợp lý.

| Loại dữ liệu | Ví dụ | Phạm vi thường dùng | Cách quản lý |
| --- | --- | --- | --- |
| Dữ liệu tham chiếu ổn định | Danh mục quốc gia, loại tiền, mã trạng thái | Nhiều test hoặc toàn môi trường | Seed có phiên bản, chỉ đọc nếu có thể. |
| Fixture dùng chung | Tài khoản mẫu, sản phẩm chuẩn | Một nhóm test có cùng mục tiêu | Quy định rõ quyền, trạng thái và chủ sở hữu; tránh test tự ý sửa. |
| Dữ liệu riêng từng test | Giỏ hàng, đơn hàng, phiên đăng nhập | Một test | Tạo trong setup, gắn test ID và dọn sau chạy. |
| Dữ liệu riêng từng lần chạy | Request ID, email test, namespace | Một test run hoặc worker | Sinh định danh duy nhất, lưu để truy vết và cleanup. |
| Dữ liệu phát sinh | Mã đơn, giao dịch, event ID | Được tạo trong lúc test | Thu nhận từ response/log và liên kết với run ID. |
| Dữ liệu phục vụ defect | Bản ghi tái hiện lỗi | Một lần điều tra hoặc thời hạn xác định | Cô lập, giữ bằng chứng và chỉ dọn khi được phép. |

### 3.1. Dữ liệu tham chiếu

Dữ liệu tham chiếu thường ít thay đổi, ví dụ danh sách loại giao hàng hoặc mã tiền tệ. Có thể seed một lần cho môi trường hoặc quản lý theo phiên bản. Nên hạn chế quyền sửa để tránh một test vô tình làm thay đổi dữ liệu mà nhiều test khác phụ thuộc.

Nếu dữ liệu tham chiếu thay đổi theo phiên bản nghiệp vụ, test cần biết phiên bản nào đang áp dụng. Không nên giả định dữ liệu seed từ nhiều tháng trước vẫn đúng.

### 3.2. Fixture dùng chung

Fixture là dữ liệu hoặc trạng thái được chuẩn bị sẵn cho một test hoặc nhóm test. Ví dụ một tài khoản thử nghiệm có quyền xem sản phẩm.

Fixture dùng chung chỉ an toàn khi:

- Các test sử dụng không sửa trạng thái chung, hoặc có cơ chế khôi phục.
- Dữ liệu không bị một test xóa khi test khác còn dùng.
- Quyền truy cập và phạm vi sử dụng được ghi rõ.
- Có chủ sở hữu hoặc quy trình cập nhật.

Nếu test cần thay đổi số dư, quyền, tồn kho hoặc trạng thái đơn, nên tạo bản ghi riêng thay vì sửa fixture dùng chung.

### 3.3. Dữ liệu riêng từng test và từng run

Dữ liệu riêng giúp test tự chuẩn bị tiền điều kiện. Ví dụ, mỗi lần chạy tạo một khách hàng, một SKU thử và một đơn hàng với ID riêng. Dữ liệu được gắn nhãn bằng test ID hoặc run ID để truy vấn và dọn chính xác.

Một test có thể dùng dữ liệu tạo theo run để nhiều bước trong cùng scenario cùng tham chiếu. Điều này không có nghĩa test khác được phép dùng chung dữ liệu đó.

## 4. Chọn chiến lược cô lập

Có nhiều cách cô lập; chọn theo phạm vi dữ liệu, khả năng kiểm soát và chi phí.

### 4.1. Định danh duy nhất và namespace

Tạo ID riêng cho mỗi lần chạy hoặc worker. Ví dụ:

- run-20261214-worker-03-customer-001
- test-ORD-05-9f31-product
- qa+run4821@example.test

Định danh nên:

- Không trùng giữa các run có thể chạy đồng thời.
- Có thể liên kết với test ID/run ID.
- Không chứa thông tin cá nhân hoặc bí mật thật.
- Nằm trong giới hạn định dạng của hệ thống.

Không nên dựa vào timestamp đơn thuần nếu nhiều test có thể tạo bản ghi trong cùng đơn vị thời gian. Có thể kết hợp run ID, worker ID và số thứ tự hoặc một mã ngẫu nhiên đủ độ dài.

### 4.2. Dữ liệu riêng theo worker hoặc schema

Với test tích hợp dùng cơ sở dữ liệu, có thể cấp một schema hoặc tenant riêng cho mỗi worker. Cách này giảm xung đột giữa các worker nhưng cần quản lý tạo, quyền và dọn schema.

Ví dụ:

| Worker | Namespace |
| --- | --- |
| Worker A | test_run_4821_a |
| Worker B | test_run_4821_b |
| Worker C | test_run_4821_c |

Nếu ứng dụng không hỗ trợ tenant/schema riêng, có thể dùng cột owner/run ID để phân biệt bản ghi, miễn là mọi truy vấn và cleanup đều tôn trọng phạm vi này.

### 4.3. Transaction và rollback

Ở cấp độ thành phần hoặc tích hợp dùng một cơ sở dữ liệu có thể kiểm soát, test có thể chạy trong transaction rồi rollback sau khi hoàn tất.

Ưu điểm:

- Dọn dữ liệu nhanh.
- Không cần viết nhiều lệnh xóa thủ công.
- Giúp test không để lại thay đổi đã commit trong transaction đó.

Giới hạn:

- Không phải mọi hệ thống hoặc engine hỗ trợ rollback cho mọi thao tác.
- Transaction có thể không bao trùm dịch vụ khác, message broker, email hoặc cổng thanh toán.
- Test có thể tạo side effect bên ngoài trước khi rollback.
- Một số thao tác commit hoặc tác vụ bất đồng bộ có thể vượt ra ngoài transaction.

Không được giả định rollback cơ sở dữ liệu sẽ hoàn tác mọi tác động của test. Với luồng nhiều hệ thống, cần cleanup hoặc cơ chế bù trừ riêng cho từng phụ thuộc.

### 4.4. Môi trường hoặc tài nguyên tạm thời

Với test cần mức cô lập cao, có thể tạo:

- Database/schema tạm.
- Container hoặc service instance riêng.
- Bucket, queue hoặc topic có tên theo run.
- Tenant hoặc workspace thử nghiệm.
- Sandbox riêng nếu nhà cung cấp hỗ trợ.

Môi trường tạm giúp tránh xung đột và dễ xóa theo run, nhưng cần giới hạn tài nguyên, thời gian tồn tại và chi phí. Nếu quá trình tạo môi trường mất nhiều thời gian, có thể chỉ áp dụng cho test rủi ro cao hoặc pipeline theo lịch.

### 4.5. So sánh nhanh

| Chiến lược | Mức cô lập | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| ID/namespace riêng | Trung bình đến cao nếu mọi truy vấn tuân thủ | Nhẹ, dễ truy vết, phù hợp chạy song song | Cần mọi thành phần hiểu và lọc namespace. |
| Fixture dùng chung chỉ đọc | Tốt cho dữ liệu không đổi | Nhanh, ít setup | Không phù hợp nếu test phải sửa trạng thái. |
| Transaction rollback | Cao trong phạm vi transaction | Dọn nhanh, ít dữ liệu tồn | Không bao phủ side effect ngoài transaction. |
| Schema/tenant riêng | Cao | Phân tách dữ liệu rõ | Tốn tài nguyên và cần quản lý vòng đời. |
| Môi trường tạm thời | Rất cao nếu toàn bộ phụ thuộc riêng | Gần như độc lập hoàn toàn | Chậm, tốn chi phí và phức tạp vận hành. |

## 5. Chuẩn bị dữ liệu bằng fixture, factory và API setup

### 5.1. Fixture

Fixture mô tả dữ liệu hoặc trạng thái cần thiết cho test. Một fixture tốt có tên thể hiện mục đích, phạm vi rõ và không che giấu quá nhiều hành vi.

Ví dụ:

~~~python
@pytest.fixture
def available_product(test_run):
    product = create_product(
        sku=test_run.unique_id("sku"),
        status="ACTIVE",
        price=100000,
        stock=5,
        owner_run=test_run.id,
    )
    yield product
    delete_product(product.id, owner_run=test_run.id)
~~~

Đây là mã giả theo phong cách pytest. Trong dự án thực tế, hàm tạo và xóa phải dùng API hoặc cơ chế được phép; phần cleanup cần kiểm tra quyền sở hữu trước khi xóa.

### 5.2. Factory

Factory tạo bản ghi theo tham số và giá trị mặc định có chủ đích. Ví dụ factory sản phẩm có thể cho phép chỉ định:

- Trạng thái ACTIVE hoặc INACTIVE.
- Giá, tồn kho và loại sản phẩm.
- Mã định danh theo run.
- Thuộc tính bổ sung cần cho một test cụ thể.

Factory giúp tránh lặp mã setup nhưng không nên tạo quá nhiều mặc định ẩn. Test cần thể hiện rõ thuộc tính nào quan trọng với mục tiêu của nó.

### 5.3. API setup

Có thể dùng API quản trị hoặc endpoint dành riêng cho môi trường test để tạo dữ liệu. Ưu điểm là setup đi qua logic và xác thực của hệ thống, giảm phụ thuộc vào cấu trúc bảng nội bộ.

Nhưng API setup có thể:

- Chậm hơn thao tác trực tiếp với fixture.
- Gọi nhiều dịch vụ và tạo thêm side effect.
- Không tạo được một số trạng thái lỗi hoặc dữ liệu bất thường.
- Bị giới hạn quyền hoặc không tồn tại trong production-like environment.

Chọn API setup khi cần dữ liệu hợp lệ theo quy trình ứng dụng; dùng factory hoặc fixture chuyên biệt khi cần trạng thái chính xác, cô lập và có thể tái lập.

### 5.4. Seed data

Seed data là dữ liệu ban đầu được nạp vào môi trường. Phù hợp với dữ liệu tham chiếu hoặc tập dữ liệu chung ổn định. Seed nên:

- Có phiên bản hoặc script nguồn.
- Chạy lặp an toàn (idempotent) nếu quy trình yêu cầu.
- Có quy tắc cập nhật và dọn.
- Không chứa bí mật hoặc dữ liệu cá nhân thật không cần thiết.
- Không bị test thông thường sửa tùy tiện.

Không dùng seed data dùng chung cho test cần thay đổi trạng thái lâu dài. Tạo bản sao riêng hoặc reset về fixture đã biết trước mỗi run.

## 6. Thiết kế setup và teardown

**Setup** chuẩn bị dữ liệu và trạng thái trước khi thực hiện. **Teardown** giải phóng tài nguyên hoặc khôi phục trạng thái sau khi thực hiện. Hai phần này cần được thiết kế cùng nhau.

### 6.1. Setup phải kiểm tra được

Setup không chỉ gọi lệnh tạo dữ liệu rồi giả định thành công. Nên xác minh:

- Bản ghi được tạo đúng ID.
- Trạng thái, quyền và quan hệ dữ liệu đúng.
- Các phụ thuộc đã sẵn sàng.
- Dữ liệu thuộc namespace/run của test.
- Tiền điều kiện không bị thay đổi trước lúc thực thi.

Nếu setup thất bại, test nên được ghi BLOCKED hoặc setup error theo quy ước, không báo FAIL chức năng đang kiểm tra.

### 6.2. Teardown phải có phạm vi

Cleanup cần xác định chính xác tài nguyên do test tạo. Không xóa theo điều kiện rộng như “xóa mọi đơn hàng trạng thái DRAFT” vì có thể xóa dữ liệu của người khác hoặc test khác.

Ví dụ, cleanup chỉ nhắm tới bản ghi thuộc run hiện tại:

~~~sql
DELETE FROM test_orders
WHERE test_run_id = :test_run_id;
~~~

Đây là ví dụ minh họa. Trong hệ thống thật, cần tuân thủ quan hệ khóa ngoại, quyền truy cập và quy trình xóa được phê duyệt. Trước khi xóa, nên xác minh test_run_id đúng và số bản ghi nằm trong phạm vi dự kiến.

### 6.3. Đảm bảo teardown chạy khi test thất bại

Nếu test dừng ở assertion giữa chừng, cleanup vẫn cần được gọi. Dùng fixture teardown, finally block hoặc cơ chế quản lý tài nguyên của framework.

~~~python
resource = None
try:
    resource = create_test_resource(owner_run=run_id)
    run_scenario(resource)
    assert_expected_result(resource)
finally:
    if resource is not None:
        cleanup_resource(resource.id, owner_run=run_id)
~~~

Mã trên minh họa nguyên tắc cleanup trong finally. Nếu cleanup cũng lỗi, cần ghi nhận riêng lỗi dọn dẹp và giữ lại ID để xử lý. Không để lỗi cleanup che mất lỗi chính của test.

### 6.4. Cleanup có thể chạy nhiều lần

Một cleanup tốt nên có tính idempotent: chạy lần đầu thì dọn tài nguyên; chạy lần tiếp theo không gây lỗi nguy hiểm hoặc xóa nhầm dữ liệu khác.

Ví dụ:

- Nếu bản ghi đã được xóa, cleanup ghi nhận “không còn tồn tại” và kết thúc an toàn.
- Nếu queue tạm đã được giải phóng, lần cleanup sau không xóa queue cùng tên của run mới.
- Nếu tài nguyên đã chuyển sang trạng thái retained, cleanup phải tôn trọng dấu giữ lại.

Idempotent không có nghĩa bỏ qua mọi lỗi. Nếu tài nguyên tồn tại nhưng thuộc owner khác, cleanup phải dừng và báo xung đột thay vì xóa.

## 7. Quản lý dữ liệu khi test chạy song song

Chạy song song giúp giảm thời gian pipeline, nhưng làm tăng nguy cơ xung đột dữ liệu.

### 7.1. Các kiểu xung đột

- Hai test cập nhật cùng một tài khoản hoặc số dư.
- Hai worker dùng cùng email, SKU hoặc request ID.
- Một test xóa fixture khi test khác đang sử dụng.
- Một test reset bảng trong lúc test khác đang kiểm tra.
- Hai run cùng tạo queue hoặc bucket có tên cố định.
- Tác vụ bất đồng bộ từ run cũ ghi dữ liệu vào namespace của run mới.

### 7.2. Cách tránh xung đột

1. Sinh ID riêng cho run, worker và test.
2. Dùng namespace hoặc tenant riêng khi có thể.
3. Hạn chế dữ liệu dùng chung ở chế độ chỉ đọc.
4. Không reset toàn bộ môi trường trong khi test khác đang chạy.
5. Gắn owner/run ID vào tài nguyên phát sinh.
6. Dọn theo phạm vi và kiểm tra owner trước khi xóa.
7. Với tài nguyên không thể cô lập, dùng khóa hoặc giới hạn concurrency có chủ đích.

Không nên dùng một tài khoản duy nhất cho mọi test nếu test thay đổi quyền, mật khẩu, trạng thái hoặc giỏ hàng của tài khoản đó. Có thể dùng một tài khoản dùng chung cho test chỉ đọc, nhưng các test ghi cần dữ liệu riêng hoặc cơ chế đồng bộ rõ ràng.

### 7.3. Ví dụ namespace theo run

Giả sử pipeline chạy hai worker:

| Thuộc tính | Worker A | Worker B |
| --- | --- | --- |
| run ID | RUN-4821 | RUN-4821 |
| worker ID | A | B |
| email test | qa+RUN4821-A@example.test | qa+RUN4821-B@example.test |
| request ID | RUN4821-A-REQ-001 | RUN4821-B-REQ-001 |
| owner tag | RUN-4821-A | RUN-4821-B |

Khi cleanup Worker A, chỉ xóa tài nguyên có owner tag RUN-4821-A. Dữ liệu Worker B vẫn nguyên vẹn.

## 8. Dữ liệu cho test bất đồng bộ và nhiều hệ thống

Với hệ thống dùng message queue, webhook, email hoặc dịch vụ ngoài, teardown trong một tiến trình không đủ để bảo đảm mọi side effect đã kết thúc.

### 8.1. Message và event

Một test có thể phát event tạo đơn rồi kết thúc trước khi consumer xử lý xong. Nếu cleanup xóa đơn ngay, consumer vẫn có thể nhận event trễ và tạo bản ghi phụ.

Cách xử lý:

- Gắn correlation ID hoặc run ID vào event nếu hợp đồng hỗ trợ.
- Chờ điều kiện hoàn tất có giới hạn thời gian thay vì sleep cố định.
- Xác minh consumer đã xử lý hoặc đã từ chối event.
- Dọn các bản ghi phụ thuộc theo đúng thứ tự.
- Cô lập queue/topic hoặc dùng routing key riêng khi có thể.

### 8.2. Email, SMS và thông báo

Ưu tiên sink hoặc mailbox thử nghiệm để thu nhận thông báo. Không gửi tới địa chỉ hoặc số điện thoại thật không được phép. Dữ liệu thông báo cần được liên kết với run ID để xác minh và dọn.

### 8.3. Thanh toán và dịch vụ bên ngoài

Dùng sandbox hoặc phương thức thử nghiệm được nhà cung cấp cho phép. Nếu giao dịch đã tạo ở sandbox, cleanup có thể cần void/refund hoặc thao tác bù trừ theo API. Không giả định xóa đơn nội bộ sẽ hoàn tác giao dịch ở hệ thống ngoài.

### 8.4. Compensation khi không thể rollback

Trong hệ thống phân tán, một hành động có thể không thể rollback theo nghĩa cơ sở dữ liệu. Có thể cần hành động bù trừ (compensation), ví dụ:

- Hủy giữ hàng.
- Hủy đơn thử.
- Hoàn giao dịch sandbox.
- Thu hồi token thử.
- Xóa đối tượng tạm ở dịch vụ ngoài.

Hành động bù trừ cũng có thể thất bại hoặc xử lý bất đồng bộ. Cần lưu trạng thái và retry có kiểm soát; không báo cleanup thành công khi mới gửi yêu cầu mà chưa xác minh kết quả.

## 9. Dữ liệu mồ côi và cơ chế dọn định kỳ

**Dữ liệu mồ côi (orphan test data)** là dữ liệu hoặc tài nguyên thử không còn gắn với một test run đang hoạt động nhưng vẫn tồn tại trong môi trường. Nguyên nhân:

- Test bị kill hoặc máy runner mất kết nối.
- Teardown không được gọi.
- Cleanup API lỗi.
- Tác vụ bất đồng bộ đến muộn.
- Tài nguyên được tạo nhưng setup thất bại trước khi lưu ID.

### 9.1. Gắn metadata cho tài nguyên

Nếu hệ thống cho phép, tài nguyên test nên có:

- Owner hoặc test run ID.
- Test case ID hoặc pipeline ID.
- Thời điểm tạo.
- Thời hạn lưu giữ hoặc TTL.
- Trạng thái cleanup/retention.

Metadata giúp xác định dữ liệu thuộc ai và có thể dọn khi nào.

### 9.2. TTL và cleanup định kỳ

TTL (time to live) đặt thời hạn tồn tại cho tài nguyên thử. Một job định kỳ có thể tìm tài nguyên quá hạn và dọn theo chính sách.

Trước khi dọn, cần:

1. Xác minh run không còn hoạt động.
2. Kiểm tra tài nguyên thuộc namespace test.
3. Kiểm tra không có dấu giữ lại để điều tra.
4. Xác minh phạm vi và quan hệ phụ thuộc.
5. Ghi log số lượng và kết quả cleanup.

Không nên xóa mọi bản ghi cũ chỉ dựa vào tuổi của bản ghi. Một defect đang được điều tra có thể cần giữ lâu hơn TTL mặc định; một dữ liệu production-like được phê duyệt có thể không thuộc phạm vi cleanup.

### 9.3. Phát hiện cleanup thất bại

Theo dõi:

- Số tài nguyên tạo theo run.
- Số tài nguyên đã dọn.
- Số cleanup thất bại và nguyên nhân.
- Số orphan theo tuổi và loại tài nguyên.
- Tài nguyên được giữ lại và người phê duyệt.

Cleanup là một phần của chất lượng môi trường test. Nếu orphan tăng liên tục, dữ liệu có thể làm test chậm, gây xung đột và khiến kết quả không ổn định.

## 10. Giữ dữ liệu phục vụ điều tra defect

Không phải dữ liệu nào cũng nên xóa ngay sau khi test kết thúc. Khi test phát hiện lỗi, dữ liệu có thể là bằng chứng quan trọng để tái hiện.

### 10.1. Quy trình retain

Khi phát hiện defect:

1. Lưu test run ID, test case ID, phiên bản và cấu hình.
2. Lưu request/response, trace ID, log và trạng thái dữ liệu cần thiết.
3. Xác định bản ghi nào cần giữ để tái hiện.
4. Đánh dấu tài nguyên là RETAINED hoặc chuyển sang namespace điều tra.
5. Ghi người yêu cầu giữ, lý do và hạn xem xét lại.
6. Sau khi điều tra hoàn tất, thực hiện cleanup theo quyền và quy trình.

### 10.2. Không giữ dữ liệu nhạy cảm không cần thiết

Giữ bằng chứng không có nghĩa giữ toàn bộ dữ liệu. Có thể:

- Che hoặc loại bỏ thông tin cá nhân.
- Lưu snapshot tối thiểu đủ tái hiện.
- Giữ ID và log đã lọc thay vì bản ghi đầy đủ.
- Giới hạn quyền truy cập vào namespace điều tra.
- Đặt thời hạn lưu giữ và người chịu trách nhiệm.

Nếu cần giữ dữ liệu có tính nhạy cảm, phải tuân thủ chính sách bảo vệ dữ liệu và quyền truy cập của tổ chức.

## 11. Ví dụ hoàn chỉnh: cô lập dữ liệu cho test đặt hàng

Ta sử dụng cửa hàng giả định:

- SKU-100 đang ACTIVE.
- Giá 100.000 đồng.
- Tồn kho ban đầu cần là 5.
- Khách cần đăng nhập và đặt 2 đơn vị.
- Kết quả mong đợi là tạo đúng một đơn và tồn kho còn 3.

### 11.1. Thiết kế tài nguyên theo run

| Tài nguyên | Giá trị theo run | Owner |
| --- | --- | --- |
| Customer | C-RUN-4821-A | RUN-4821-A |
| Product | SKU-RUN-4821-A | RUN-4821-A |
| Request | REQ-RUN-4821-A-001 | RUN-4821-A |
| Order | Sinh từ response | RUN-4821-A |
| Inventory fixture | 5 đơn vị | RUN-4821-A |

Không dùng SKU-100 chung nếu test thay đổi tồn kho và có nhiều run song song. Có thể dùng một bản sao SKU riêng hoặc một namespace dữ liệu riêng.

### 11.2. Các bước thực hiện

1. Tạo run ID và namespace cho test.
2. Tạo customer ACTIVE thuộc namespace.
3. Tạo product ACTIVE với giá 100.000 đồng và tồn kho 5.
4. Xác minh customer, product và tồn kho đúng.
5. Gửi yêu cầu đặt hai sản phẩm với request ID của run.
6. Xác minh response thành công và lưu order ID.
7. Tra cứu đơn, xác minh số lượng 2 và tổng tiền 200.000 đồng.
8. Xác minh tồn kho còn 3.
9. Lưu bằng chứng và kết quả.
10. Nếu không cần giữ dữ liệu, cleanup theo owner tag của run.

### 11.3. Ví dụ cleanup có phạm vi

~~~python
def cleanup_order_test(run_id, resource_ids):
    owner = f"test:{run_id}"

    for resource in resource_ids:
        current = get_resource(resource.kind, resource.id)
        if current is None:
            continue
        if current.owner_tag != owner:
            raise OwnershipMismatch(resource.id)
        if current.retention_status == "RETAINED":
            continue
        delete_resource(resource.kind, resource.id, owner_tag=owner)

    verify_no_owned_resources(run_id, owner_tag=owner)
~~~

Đây là mã giả. Một triển khai thực tế phải xử lý thứ tự xóa theo quan hệ phụ thuộc, quyền truy cập, lỗi mạng và side effect bên ngoài. Nếu xóa một tài nguyên thất bại, cần lưu lỗi và có cơ chế retry thay vì bỏ qua rồi tuyên bố đã dọn sạch.

### 11.4. Kết quả cần ghi

| Hạng mục | Giá trị ví dụ |
| --- | --- |
| Run ID | RUN-4821-A |
| Setup | PASS |
| Test execution | PASS |
| Evidence | Order ID, request ID, tồn kho trước/sau |
| Cleanup | PASS |
| Tài nguyên còn lại | 0 tài nguyên thuộc owner, trừ log theo chính sách |

Nếu test FAIL và cần điều tra, đánh dấu order và product fixture RETAINED, lưu lý do và người yêu cầu; cleanup job không được xóa chúng trước hạn.

## 12. Xử lý các tình huống lỗi trong setup và cleanup

| Tình huống | Cách xử lý phù hợp |
| --- | --- |
| Setup tạo được customer nhưng tạo product thất bại | Lưu ID customer ngay khi tạo; cleanup phần đã tạo; báo setup failure/BLOCKED. |
| Test thất bại ở assertion | Lưu bằng chứng trước; cleanup hoặc retain theo quy trình defect. |
| Cleanup bị timeout | Ghi trạng thái chưa xác minh, retry có kiểm soát và giữ danh sách ID. |
| Runner bị tắt đột ngột | Dùng owner/run metadata và TTL để job định kỳ phát hiện orphan. |
| Tài nguyên đã bị xóa trước cleanup | Cleanup idempotent ghi nhận không còn tồn tại và hoàn tất an toàn. |
| Tài nguyên tồn tại nhưng thuộc run khác | Dừng cleanup và báo ownership mismatch; không xóa. |
| Event đến sau cleanup | Dùng correlation ID, chờ xử lý hoặc cleanup bù trừ; theo dõi orphan phát sinh muộn. |
| Cần giữ dữ liệu defect | Đánh dấu retained, giới hạn quyền và đặt thời hạn xem xét. |
| Dữ liệu dùng chung bị test sửa | Khôi phục từ fixture có kiểm soát hoặc thay bằng dữ liệu riêng; đánh giá test nào bị ảnh hưởng. |

## 13. Những lỗi thường gặp khi quản lý dữ liệu test

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Mọi test dùng cùng tài khoản và dữ liệu | Xung đột, phụ thuộc thứ tự và kết quả không ổn định. | Dùng fixture chỉ đọc hoặc dữ liệu riêng theo test/run. |
| Dùng ID cố định cho test chạy song song | Trùng khóa hoặc ghi đè dữ liệu. | Sinh ID duy nhất và lưu để truy vết. |
| Không có teardown | Dữ liệu tăng dần, gây chậm và xung đột. | Thiết kế cleanup ngay khi tạo setup. |
| Cleanup xóa theo điều kiện quá rộng | Có thể xóa dữ liệu của test khác hoặc người khác. | Xác minh owner/run ID và phạm vi trước khi xóa. |
| Giả định rollback hoàn tác mọi side effect | Dữ liệu ở dịch vụ ngoài vẫn tồn tại. | Dùng compensation và xác minh kết quả ở từng hệ thống. |
| Cleanup lỗi nhưng vẫn báo PASS | Môi trường tích tụ orphan và che giấu vấn đề. | Báo cleanup status riêng, lưu ID và retry. |
| Dọn dữ liệu trước khi lưu bằng chứng | Không thể tái hiện defect. | Capture evidence rồi mới cleanup hoặc retain. |
| TTL quá ngắn | Xóa dữ liệu đang được điều tra. | Có trạng thái retained và quyền gia hạn. |
| Seed data bị test sửa trực tiếp | Các test sau dùng trạng thái không còn chuẩn. | Dùng seed chỉ đọc hoặc tạo bản sao riêng. |
| Không kiểm tra setup | Test thất bại vì dữ liệu sai nhưng bị quy cho chức năng. | Xác minh tiền điều kiện trước khi thực thi. |

## 14. Checklist thiết kế data isolation và cleanup

### Trước khi chạy

- [ ] Đã xác định dữ liệu nào là tham chiếu, fixture dùng chung hay dữ liệu riêng.
- [ ] Đã chọn phạm vi cô lập phù hợp với cấp độ kiểm thử.
- [ ] Tài nguyên có run ID/owner tag hoặc định danh đủ duy nhất.
- [ ] Setup tạo dữ liệu theo cách lặp lại được.
- [ ] Tiền điều kiện đã được xác minh.
- [ ] Không sử dụng bí mật hoặc dữ liệu cá nhân thật ngoài phạm vi cho phép.

### Trong khi chạy

- [ ] Test chỉ thay đổi dữ liệu thuộc phạm vi của nó.
- [ ] Có lưu ID và liên kết các tài nguyên phát sinh.
- [ ] Test song song không dùng chung tài nguyên ghi nếu chưa có cơ chế đồng bộ.
- [ ] Bằng chứng được lưu trước khi dọn dữ liệu cần điều tra.

### Sau khi chạy

- [ ] Cleanup có phạm vi và xác minh owner trước khi xóa.
- [ ] Cleanup chạy cả khi test thất bại hoặc bị exception.
- [ ] Cleanup có thể chạy lặp an toàn.
- [ ] Side effect bên ngoài có compensation hoặc quy trình xử lý riêng.
- [ ] Kết quả cleanup được ghi nhận độc lập với kết quả test.
- [ ] Dữ liệu giữ lại có lý do, người chịu trách nhiệm và thời hạn.
- [ ] Có cơ chế phát hiện và xử lý orphan test data.

## 15. Bài tập thực hành

### Bài tập 1 — Phát hiện test phụ thuộc dữ liệu

TC-01 tạo đơn và làm tồn kho giảm từ 5 xuống 3. TC-02 luôn mong đợi tồn kho ban đầu là 5. TC-02 chỉ FAIL khi chạy sau TC-01. Hãy giải thích nguyên nhân và đề xuất cách sửa.

**Gợi ý tự đối chiếu:** TC-02 phụ thuộc dữ liệu dùng chung bị TC-01 thay đổi. Tạo tồn kho riêng cho TC-02 hoặc reset fixture có kiểm soát trước mỗi lần chạy; không dựa vào thứ tự test.

### Bài tập 2 — Chọn chiến lược cô lập

Hai worker cùng chạy test tạo khách hàng và đơn hàng. Hãy chọn cách tránh trùng email và mã đơn.

**Gợi ý tự đối chiếu:** Sinh email, request ID và namespace theo run/worker; gắn owner tag; lưu các ID đã tạo. Có thể dùng tenant/schema riêng nếu hệ thống hỗ trợ. Cleanup chỉ xóa tài nguyên thuộc owner tương ứng.

### Bài tập 3 — Transaction có đủ không?

Test đặt hàng mở transaction ở cơ sở dữ liệu Order Service, đồng thời phát event sang message broker. Sau rollback, consumer vẫn nhận event. Vì sao?

**Gợi ý tự đối chiếu:** Transaction chỉ bao trùm cơ sở dữ liệu trong phạm vi của nó; message broker là side effect ngoài transaction. Cần transactional outbox hoặc cơ chế cô lập/cleanup event phù hợp, correlation ID và xác minh consumer đã xử lý hoặc loại bỏ sự kiện.

### Bài tập 4 — Thiết kế cleanup an toàn

Một run tạo 10 đơn hàng và 2 đơn đang được giữ lại để điều tra defect. Hãy nêu điều kiện cleanup cần kiểm tra.

**Gợi ý tự đối chiếu:** Xác minh run ID và owner; chỉ nhắm tài nguyên của run; bỏ qua hai đơn RETAINED; kiểm tra quan hệ phụ thuộc; lưu bằng chứng và log; dọn 8 đơn còn lại; xác minh kết quả; ghi người yêu cầu giữ và thời hạn cho hai đơn.

### Bài tập 5 — Xử lý orphan

Runner bị tắt trước khi teardown. Sau một ngày, cleanup job tìm thấy dữ liệu mang run ID cũ. Job có nên xóa ngay không?

**Gợi ý tự đối chiếu:** Chưa nên xóa chỉ dựa vào tuổi. Cần xác minh run không còn hoạt động, owner thuộc namespace test, tài nguyên không được retained, thời hạn TTL đã hết và phạm vi cleanup an toàn. Ghi kết quả và giữ lại nếu có yêu cầu điều tra hợp lệ.

## Ghi nhớ để áp dụng

Mỗi test cần biết dữ liệu nào thuộc về mình, trạng thái nào phải có trước khi chạy và tài nguyên nào phải được xử lý sau khi chạy. Hãy thiết kế setup và cleanup cùng nhau, gắn ID/owner cho dữ liệu, cô lập các test ghi, xác minh tiền điều kiện và lưu bằng chứng trước khi dọn.

Cleanup là một phần của vòng đời kiểm thử, không phải thao tác phụ tùy chọn. Khi cleanup có phạm vi, có thể chạy lặp, tôn trọng dữ liệu cần giữ và có cơ chế xử lý orphan, bộ test sẽ ổn định hơn, chạy song song an toàn hơn và môi trường kiểm thử dễ bảo trì hơn.
