# Kiểm tra tác dụng phụ không xuất hiện sau giao dịch thất bại

## Mục tiêu học tập

Sau bài học, bạn có thể xác định tác dụng phụ nào phải vắng mặt khi giao dịch thất bại; phân biệt trạng thái dữ liệu được rollback với các tác động bên ngoài không thể rollback trực tiếp; thiết kế test kiểm tra số dư, sổ cái, đơn hàng, tồn kho, event và notification; tạo lỗi có kiểm soát tại những điểm khác nhau của luồng giao dịch; kiểm tra retry, timeout và xử lý đồng thời; và ghi lại bằng chứng để chứng minh hệ thống không để lại tác động nghiệp vụ ngoài hợp đồng.

## 1. Giao dịch thất bại cần bảo vệ điều gì?

Một giao dịch thường thực hiện nhiều thay đổi có liên quan. Ví dụ, chuyển tiền có thể:
- Trừ tiền từ tài khoản nguồn.
- Cộng tiền vào tài khoản đích.
- Ghi hai bút toán trong sổ cái.
- Tạo bản ghi giao dịch.
- Phát sự kiện cho hệ thống thông báo hoặc đối soát.

Nếu giao dịch thất bại giữa chừng, hệ thống có thể để lại trạng thái một phần: tài khoản nguồn đã bị trừ nhưng tài khoản đích chưa được cộng; đơn hàng đã tạo nhưng tồn kho chưa giữ; hoặc database đã ghi trạng thái thành công dù dịch vụ thanh toán từ chối.

**Kiểm tra tác dụng phụ không xuất hiện sau giao dịch thất bại** là kiểm tra hậu điều kiện nhằm xác nhận những thay đổi nghiệp vụ không được phép đã không xảy ra khi giao dịch bị từ chối hoặc rollback. Tùy hợp đồng, test có thể phải chứng minh:
- Số dư không đổi.
- Không có bút toán ghi nợ hoặc ghi có.
- Không tạo đơn hoặc giao dịch thành công.
- Không giữ hoặc trừ tồn kho.
- Không phát event thành công.
- Không gửi email, SMS hoặc thông báo thành công.
- Không tạo job xử lý tiếp theo.
- Không tăng bộ đếm hoặc hạn mức nghiệp vụ.
- Không để trạng thái một phần có thể được client hiểu nhầm là thành công.

Điều cần xác định trước là **tác dụng phụ nghiệp vụ nào bị cấm**, không mặc định mọi ghi nhận đều phải biến mất. Hệ thống có thể được phép ghi audit log, security log, dấu vết request bị từ chối hoặc metric vận hành. Những ghi nhận đó cần được phân loại riêng theo hợp đồng.

Ví dụ, một lần chuyển tiền bị từ chối vì không đủ số dư có thể được ghi audit với kết quả DECLINED. Đây là ghi nhận hợp lệ nếu chính sách yêu cầu. Nhưng số dư không được giảm, không có bút toán chuyển tiền thành công và không được phát event TransferCompleted.

## 2. Phân biệt lỗi giao dịch, rollback và tác dụng phụ

Các thuật ngữ này liên quan nhưng không giống nhau.

- **Giao dịch thất bại (failed transaction):** thao tác không đạt kết quả thành công theo hợp đồng. Nguyên nhân có thể là validation, thiếu số dư, xung đột, lỗi phụ thuộc hoặc lỗi hệ thống.
- **Rollback:** database hủy các thay đổi thuộc transaction chưa commit, đưa dữ liệu về trạng thái trước transaction theo cơ chế và phạm vi được bảo đảm.
- **Tác dụng phụ (side effect):** thay đổi hoặc hành động có thể quan sát bên ngoài phép tính thuần, như ghi database, phát event, gửi thông báo, gọi payment provider hoặc giữ tài nguyên.
- **Tính nguyên tử (atomicity):** các thay đổi trong một transaction được áp dụng trọn vẹn hoặc không áp dụng, theo ranh giới transaction được thiết kế.
- **Compensation (bù trừ):** một hành động nghiệp vụ mới nhằm sửa hậu quả của hành động đã xảy ra, ví dụ hoàn tiền sau khi payment provider đã capture.

Rollback database không tự động hoàn tác mọi tác dụng phụ. Nếu code gửi email trước khi commit rồi transaction rollback, email vẫn đã được gửi. Nếu gọi cổng thanh toán bên ngoài và provider đã capture tiền, rollback database không thể tự thu hồi khoản capture đó.

Vì vậy, test cần xác định ranh giới giao dịch và từng tác dụng phụ nằm ở đâu.

## 3. Xác định danh sách tác dụng phụ cần kiểm tra

Trước khi viết test, hãy lập bản đồ tác động của thao tác. Mỗi tác động nên có điều kiện xảy ra, hệ thống sở hữu và cách quan sát.

Ví dụ, luồng đặt hàng:

| Tác dụng phụ | Khi thành công | Khi thất bại trước commit |
|---|---|---|
| Tạo đơn hàng | Có một đơn ở trạng thái hợp lệ | Không có đơn thành công |
| Giữ tồn kho | Số lượng được giữ đúng | Không có lượng tồn kho bị giữ |
| Ghi sổ cái | Có bút toán theo hợp đồng | Không có bút toán thanh toán thành công |
| Phát OrderCreated | Phát sau khi commit | Không phát event thành công |
| Gửi email xác nhận | Gửi theo chính sách | Không gửi email xác nhận |
| Audit log | Có thể ghi | Có thể ghi kết quả thất bại nếu chính sách yêu cầu |
| Metric lỗi | Có thể tăng | Có thể tăng nếu đo request thất bại |

Bảng này giúp tránh hai lỗi:
1. Chỉ kiểm tra một bảng database và bỏ qua queue, event hoặc dịch vụ ngoài.
2. Coi mọi bản ghi đều phải vắng mặt, trong khi audit hoặc log thất bại được phép tồn tại.

### 3.1. Phân loại tác động

Có thể chia tác động thành bốn nhóm:

1. **Dữ liệu giao dịch:** số dư, đơn hàng, bút toán, trạng thái, tồn kho.
2. **Tác động liên hệ thống:** event, message queue, webhook, lời gọi dịch vụ khác.
3. **Tác động tới người dùng:** email, SMS, push notification, hóa đơn hoặc thông báo thành công.
4. **Ghi nhận vận hành và kiểm toán:** audit log, security log, metric, trace và lịch sử từ chối.

Mỗi nhóm có cơ chế lưu trữ và tính nhất quán khác nhau. Một test chỉ truy vấn database chính chưa đủ chứng minh queue hoặc nhà cung cấp bên ngoài không nhận tác động.

### 3.2. Viết hậu điều kiện rõ ràng

Hậu điều kiện nên mô tả trạng thái phải đúng sau khi giao dịch thất bại. Ví dụ:

- Số dư nguồn sau bằng số dư nguồn trước.
- Số dư đích sau bằng số dư đích trước.
- Không có transfer ở trạng thái COMPLETED.
- Không có ledger entry thuộc transfer bị từ chối.
- Không có message TransferCompleted trong outbox.
- Không có message thành công được publish.
- Không có notification xác nhận chuyển tiền.
- Có thể có một audit record với outcome DECLINED.

Hãy phân biệt “không có bản ghi” với “không có bản ghi thành công”. Một hệ thống có thể lưu transaction attempt ở trạng thái REJECTED để truy vết. Nếu hợp đồng cho phép, test cần xác nhận bản ghi đó mang đúng trạng thái và không kéo theo tác động thành công.

## 4. Ví dụ xuyên suốt: chuyển tiền không đủ số dư

Giả sử tài khoản A có 100.00 VND, tài khoản B có 50.00 VND. Client yêu cầu chuyển 150.00 VND từ A sang B.

Quy tắc:
- Số tiền chuyển phải lớn hơn 0.
- Tài khoản nguồn và đích phải hoạt động.
- Số dư khả dụng của A phải đủ.
- Nếu không đủ số dư, giao dịch bị từ chối.
- Từ chối không làm thay đổi số dư hoặc tạo bút toán chuyển tiền.
- Hệ thống có thể ghi audit record về lần từ chối.

Trạng thái trước:

| Thành phần | Giá trị |
|---|---:|
| Số dư A | 100.00 |
| Số dư B | 50.00 |
| Ledger entries của transfer | 0 |
| Transfer thành công | 0 |
| Event TransferCompleted | 0 |
| Audit record của request | 0 |

Request:

~~~json
{
  "fromAccountId": "A",
  "toAccountId": "B",
  "amount": "150.00",
  "currency": "VND"
}
~~~

Expected result:
- API trả lỗi theo hợp đồng, ví dụ INSUFFICIENT_FUNDS.
- Số dư A vẫn là 100.00.
- Số dư B vẫn là 50.00.
- Không có bút toán debit/credit của transfer này.
- Không có transfer ở trạng thái COMPLETED.
- Không phát event TransferCompleted.
- Không gửi thông báo chuyển tiền thành công.
- Nếu audit được yêu cầu, có một record với outcome DECLINED và lý do phù hợp.

Điểm quan trọng là test không dừng ở assertion về HTTP 4xx. Status code chỉ xác minh phản hồi; các assertion hậu điều kiện mới chứng minh không có tác dụng phụ nghiệp vụ.

## 5. Thiết kế test theo Arrange – Act – Assert

Một test kiểm tra tác dụng phụ nên có ba phần tách bạch.

### Arrange: tạo trạng thái trước giao dịch

- Tạo tài khoản A với số dư đã biết.
- Tạo tài khoản B với số dư đã biết.
- Xóa hoặc cô lập ledger, outbox và notification recorder của test.
- Cấu hình phụ thuộc nếu cần.
- Lưu snapshot trạng thái trước hành động.

### Act: thực hiện thao tác gây thất bại

- Gọi API hoặc service với số tiền vượt số dư.
- Hoặc cấu hình một phụ thuộc trả về lỗi theo tình huống.
- Ghi lại response hoặc exception.

### Assert: xác minh cả lỗi và hậu điều kiện

- Kiểm tra mã lỗi theo hợp đồng.
- Đọc lại số dư hai tài khoản.
- Kiểm tra ledger không có bút toán mới.
- Kiểm tra không có event thành công.
- Kiểm tra notification không được gửi.
- Kiểm tra audit record nếu quy tắc yêu cầu.

Ví dụ Python minh họa:

~~~python
from decimal import Decimal

def test_transfer_with_insufficient_funds_has_no_business_side_effects(
    account_repository,
    ledger_repository,
    transfer_repository,
    outbox_repository,
    notification_gateway,
    transfer_service,
):
    source = account_repository.create("A", balance=Decimal("100.00"))
    target = account_repository.create("B", balance=Decimal("50.00"))

    source_before = account_repository.get_balance(source.id)
    target_before = account_repository.get_balance(target.id)
    ledger_before = ledger_repository.count_entries()
    transfers_before = transfer_repository.count_completed()
    outbox_before = outbox_repository.count_event("TransferCompleted")

    result = transfer_service.transfer(
        source_id=source.id,
        target_id=target.id,
        amount=Decimal("150.00"),
    )

    assert result.error_code == "INSUFFICIENT_FUNDS"
    assert account_repository.get_balance(source.id) == source_before
    assert account_repository.get_balance(target.id) == target_before
    assert ledger_repository.count_entries() == ledger_before
    assert transfer_repository.count_completed() == transfers_before
    assert outbox_repository.count_event("TransferCompleted") == outbox_before
    notification_gateway.send_transfer_success.assert_not_called()
~~~

Ví dụ này giả định các repository và gateway được cung cấp cho test có thể quan sát dữ liệu một cách đáng tin cậy. Trong hệ thống thực tế, cần lọc theo transaction ID hoặc test correlation ID để tránh dữ liệu của test khác ảnh hưởng kết quả.

## 6. Kiểm tra trước/sau thay vì chỉ đếm toàn hệ thống

Đếm tổng số bản ghi trước và sau có thể hữu ích trong môi trường test cô lập. Nhưng nếu test chạy song song hoặc database có dữ liệu dùng chung, số đếm toàn cục có thể thay đổi do test khác.

Cách tốt hơn là gắn một correlation ID hoặc idempotency key riêng cho thao tác.

Ví dụ:
- Gửi request với key TEST-TRANSFER-008.
- Truy vấn transfer theo key đó.
- Truy vấn ledger entries có reference tới transfer.
- Truy vấn outbox theo aggregate ID hoặc correlation ID.
- Truy vấn notification recorder theo cùng key.

Expected có thể là:
- Không có transfer thành công với key đó.
- Không có ledger entry liên quan.
- Không có event thành công liên quan.
- Không có notification thành công liên quan.

Nếu hệ thống lưu attempt bị từ chối, truy vấn theo key có thể trả về một attempt DECLINED. Test cần kiểm tra trạng thái đó thay vì assert tổng số bản ghi bằng 0.

### 6.1. Xác định trạng thái trước hành động

Với dữ liệu động, đọc baseline trước khi thực hiện hành động là hợp lệ. Ví dụ:

~~~python
balance_before = repository.get_balance(account_id)

service.perform_operation(...)

balance_after = repository.get_balance(account_id)

assert balance_after == balance_before
~~~

Điều kiện là:
- Snapshot được lấy trước hành động.
- Không có thao tác đồng thời hợp lệ làm thay đổi cùng tài khoản.
- Fixture đã cô lập dữ liệu.
- Expected là quan hệ theo hợp đồng, không phải lấy actual sau hành động rồi tự xác nhận.

Đối với các giá trị có quy tắc cụ thể, nên kiểm tra cả giá trị tuyệt đối để dễ chẩn đoán.

## 7. Kiểm tra rollback ở ranh giới database transaction

Database transaction thường bảo đảm các thay đổi trong cùng transaction được commit trọn vẹn hoặc rollback khi có lỗi trước commit.

Một test rollback cần tạo lỗi sau khi ít nhất một thay đổi đã được thực hiện nhưng trước khi transaction commit. Nếu lỗi xảy ra trước câu lệnh ghi đầu tiên, test chưa chứng minh rollback hoạt động.

Ví dụ luồng:
1. Trừ số dư tài khoản nguồn.
2. Ghi ledger debit.
3. Cộng số dư tài khoản đích.
4. Ghi ledger credit.
5. Commit.

Có thể chèn lỗi có kiểm soát sau bước 2 hoặc bước 3. Sau khi service trả lỗi, test xác minh tất cả thay đổi thuộc transaction đều không còn.

### 7.1. Fault injection

Fault injection là cách chủ động tạo lỗi tại một điểm xác định để kiểm tra cách hệ thống xử lý.

Có thể:
- Mock repository ném exception sau khi ghi debit.
- Dùng trigger hoặc constraint test để làm câu lệnh tiếp theo thất bại.
- Ngắt kết nối transaction test ở một điểm được kiểm soát.
- Dùng hook test-only ngay trước commit.
- Làm một phụ thuộc nội bộ trả lỗi xác định.

Không nên chỉ tạo lỗi trước khi transaction bắt đầu nếu mục tiêu là chứng minh rollback một phần thay đổi.

### 7.2. Ví dụ transaction rollback

~~~python
from decimal import Decimal

def test_failure_after_debit_rolls_back_both_accounts(
    account_repository,
    ledger_repository,
    transfer_service,
    fault_injector,
):
    source = account_repository.create("A", balance=Decimal("200.00"))
    target = account_repository.create("B", balance=Decimal("50.00"))

    fault_injector.fail_after_next_debit(
        RuntimeError("simulated failure")
    )

    result = transfer_service.transfer(
        source.id,
        target.id,
        Decimal("40.00"),
    )

    assert result.error_code == "TRANSFER_FAILED"
    assert account_repository.get_balance(source.id) == Decimal("200.00")
    assert account_repository.get_balance(target.id) == Decimal("50.00")
    assert ledger_repository.find_by_transfer_reference(result.request_id) == []
~~~

Fault injector ở đây là cơ chế minh họa. Trong test integration, cần bảo đảm lỗi xảy ra bên trong cùng transaction và dữ liệu được truy vấn qua một connection hoặc transaction mới sau khi rollback. Nếu truy vấn bằng session cũ còn giữ state cache, kết quả có thể không phản ánh database đã commit.

### 7.3. Kiểm tra transaction boundary thật

Một số test chỉ dùng mock cho repository nên không kiểm tra transaction manager, isolation level hoặc rollback của database thật. Với logic rủi ro cao, cần integration test dùng database tương thích với môi trường production ở mức cần thiết.

Kiểm tra:
- Tất cả câu lệnh cần nguyên tử nằm trong cùng transaction.
- Exception làm transaction rollback.
- Không có nested transaction hoặc auto-commit ngoài dự kiến.
- Dữ liệu sau rollback được đọc từ connection mới.
- Constraint violation không để lại trạng thái một phần.
- Cleanup test không vô tình che lỗi rollback.

## 8. Event, message queue và transactional outbox

Một giao dịch thành công thường cần phát event cho thành phần khác. Ví dụ, sau khi chuyển tiền thành công, hệ thống phát TransferCompleted để cập nhật báo cáo hoặc gửi thông báo.

Nếu event được publish trước khi database commit, có thể xảy ra:
- Consumer nhận event thành công.
- Consumer gửi thông báo hoặc cập nhật hệ thống khác.
- Database transaction sau đó rollback.
- Các hệ thống không còn nhất quán.

Một mẫu phổ biến để giảm rủi ro là **transactional outbox**:
- Ghi thay đổi nghiệp vụ và outbox event trong cùng database transaction.
- Chỉ khi transaction commit, outbox record mới tồn tại bền vững.
- Một publisher riêng đọc outbox và gửi message.
- Consumer xử lý theo cơ chế idempotent vì message có thể được gửi lại.

### 8.1. Test thất bại không tạo outbox event thành công

Nếu giao dịch rollback, outbox record thuộc transaction đó cũng phải rollback. Test nên xác minh:
- Không có outbox event TransferCompleted.
- Không có publisher message được tạo từ outbox đó.
- Không có consumer side effect phát sinh.
- Có thể có audit event riêng cho lần từ chối nếu hợp đồng quy định.

Không chỉ mock publisher và assert không được gọi nếu kiến trúc thực tế dùng outbox. Cần kiểm tra outbox record và luồng publisher phù hợp.

### 8.2. Test publisher và consumer riêng biệt

Có thể chia thành:
- Test transaction service ghi outbox cùng thay đổi nghiệp vụ.
- Test rollback xác nhận outbox không được lưu khi transaction thất bại.
- Test publisher chỉ gửi record đã commit.
- Test consumer xử lý message idempotent khi nhận trùng.

Mỗi test có mục tiêu riêng. Không nên gom mọi tầng vào một test quá lớn nếu khó xác định nơi lỗi xuất hiện, nhưng cần ít nhất một integration test chứng minh đường đi chính hoạt động đúng.

### 8.3. Message đã publish không thể “unpublish” đơn giản

Nếu message đã tới broker hoặc consumer đã xử lý, rollback database không xóa được tác động đó. Khi thiết kế, cần bảo đảm publish chỉ diễn ra sau commit hoặc có cơ chế bù trừ và trạng thái rõ ràng.

Test cần mô phỏng đúng ranh giới này. Không thể chứng minh “không phát event” chỉ bằng cách kiểm tra bảng database nếu message đã được gửi trực tiếp qua broker.

## 9. Notification và lời gọi dịch vụ bên ngoài

Email, SMS, push notification, webhook và payment provider là tác động ngoài transaction database. Chúng không tự rollback khi database rollback.

### 9.1. Kiểm tra notification không được gửi

Ví dụ, thanh toán bị từ chối thì không gửi email xác nhận thanh toán thành công.

Test có thể dùng notification gateway spy hoặc sandbox:
- Cấu hình gateway ghi lại mọi request.
- Thực hiện thanh toán thất bại.
- Xác minh không có request loại PAYMENT_CONFIRMED.
- Nếu có notification thất bại được phép, kiểm tra đúng loại và nội dung.
- Kiểm tra không có message thành công trong queue.

Không chỉ kiểm tra số lần gọi tổng thể. Có thể hệ thống gửi email audit hoặc thông báo từ chối theo chính sách; cần phân biệt loại notification.

### 9.2. Kiểm tra webhook

Webhook có thể được phát sau một thay đổi trạng thái. Với giao dịch thất bại:
- Không phát webhook TransferCompleted.
- Không phát webhook PaymentSettled.
- Có thể phát webhook TransferRejected nếu hợp đồng yêu cầu.
- Không gửi cùng webhook thành công nhiều lần khi retry.

Dùng receiver giả hoặc endpoint sandbox để ghi nhận payload, event type, correlation ID và số lần nhận.

### 9.3. Payment provider và trạng thái không chắc chắn

Một tình huống khó là request tới payment provider timeout. Timeout không luôn có nghĩa provider chưa xử lý. Provider có thể đã capture tiền nhưng response bị mất trên đường về.

Vì vậy, không được khẳng định “không có tác dụng phụ” chỉ dựa trên client nhận timeout.

Cần phân biệt:
- **Từ chối chắc chắn:** provider trả DECLINED; không capture.
- **Lỗi trước khi gửi:** request chưa rời hệ thống; không có capture.
- **Timeout với kết quả chưa rõ:** chưa biết provider đã xử lý hay chưa.
- **Capture thành công nhưng cập nhật database thất bại:** tác động bên ngoài đã xảy ra; cần reconcile hoặc compensation.

Với trạng thái chưa rõ, test cần xác minh hệ thống giữ trạng thái PENDING/UNKNOWN hoặc trạng thái phù hợp, tra cứu provider bằng idempotency key trước khi retry, và không tạo capture thứ hai.

## 10. Compensation khi không thể rollback tác động bên ngoài

Trong kiến trúc phân tán, một quy trình có thể gồm nhiều transaction cục bộ. Nếu một bước sau thất bại, hệ thống có thể cần saga hoặc compensation.

Ví dụ:
1. Payment provider capture 100.
2. Database không ghi được đơn vì lỗi hạ tầng.
3. Hệ thống gửi yêu cầu refund 100.
4. Trạng thái cuối được ghi nhận là COMPENSATED hoặc REFUND_PENDING theo hợp đồng.

Trong trường hợp này, test không nên đòi hỏi payment provider chưa từng capture. Capture đã xảy ra. Expected đúng là hệ thống thực hiện bù trừ, không để người dùng mất tiền và không ghi nhận đơn thành công ngoài ý muốn.

### 10.1. Phân biệt rollback và compensation

| Tiêu chí | Rollback | Compensation |
|---|---|---|
| Phạm vi | Thay đổi trong transaction có thể rollback | Hành động nghiệp vụ đã xảy ra ở một bước hoặc hệ thống khác |
| Cơ chế | Hủy thay đổi chưa commit | Thực hiện hành động bù mới |
| Lịch sử | Thay đổi chưa commit không còn trong trạng thái dữ liệu | Hành động gốc và hành động bù có thể đều được lưu |
| Ví dụ | Rollback debit khi lỗi trước commit | Refund sau khi payment capture |
| Test | Trạng thái dữ liệu trở về baseline | Có bút toán bù đúng, trạng thái cuối phù hợp |

### 10.2. Test compensation

Kiểm tra:
- Hành động gốc đã xảy ra đúng một lần.
- Lỗi ở bước tiếp theo được ghi nhận.
- Compensation được yêu cầu đúng số tiền và tham chiếu giao dịch gốc.
- Không tạo đơn hoặc transfer thành công nếu quy trình chưa hoàn tất.
- Trạng thái cuối thể hiện rõ đang bù trừ, đã bù trừ hoặc cần can thiệp.
- Retry compensation không hoàn tiền nhiều lần.
- Audit trail giữ liên kết giữa hành động gốc và hành động bù.

Không nên kiểm tra chỉ rằng hàm refund được gọi. Cần xác minh kết quả hoặc trạng thái của compensation theo ranh giới tích hợp có thể quan sát.

## 11. Ma trận test theo điểm thất bại

Để kiểm tra tác dụng phụ, hãy xác định những điểm có thể thất bại trong luồng và hậu điều kiện tương ứng.

Ví dụ luồng chuyển tiền:

| Điểm thất bại | Tình huống | Kết quả cần xác minh |
|---|---|---|
| Trước transaction | Request sai schema | Không có thay đổi nghiệp vụ |
| Validation domain | Không đủ số dư | Số dư, ledger và transfer không đổi |
| Sau debit, trước credit | Lỗi database | Debit được rollback, không có credit |
| Khi ghi ledger credit | Constraint violation | Toàn bộ thay đổi cùng transaction rollback |
| Trước commit | Transaction manager báo lỗi | Không có trạng thái thành công hoặc outbox event |
| Sau commit, trước response | Client timeout | Kết quả được tra cứu bằng key, không tạo giao dịch thứ hai |
| Khi publish event | Broker tạm lỗi | Outbox giữ message để retry; không mất hoặc nhân đôi tác động nghiệp vụ |
| Khi gửi notification | Gateway lỗi | Trạng thái gửi được retry theo chính sách; không gửi nhầm thông báo thành công |
| Sau external capture | Database update lỗi | Compensation hoặc reconciliation theo saga |

Bảng này là nền tảng cho fault injection và test theo rủi ro. Không cần giả lập mọi lỗi ở mọi endpoint; ưu tiên điểm có thể tạo trạng thái một phần hoặc hậu quả tài chính, dữ liệu và người dùng.

## 12. Kiểm tra timeout và retry

Timeout là một trong những nguyên nhân dễ gây tác dụng phụ trùng. Client không nhận được response nên có thể gửi lại, trong khi server đã commit thành công.

### 12.1. Timeout trước commit

Nếu server chưa commit:
- Không có thay đổi nghiệp vụ thành công.
- Retry với cùng idempotency key có thể thực hiện giao dịch nếu hợp đồng cho phép.
- Không được để request đầu tiên tạo tác động một phần.

### 12.2. Timeout sau commit

Nếu server đã commit nhưng response bị mất:
- Retry cùng key phải trả lại kết quả logic của giao dịch cũ hoặc trạng thái tương ứng.
- Không tạo transfer mới.
- Không ghi ledger lần thứ hai.
- Không phát event hoặc notification thành công lần thứ hai ngoài chính sách delivery.
- Client có thể tra cứu giao dịch theo key.

### 12.3. Test retry cùng key

Một test có thể:
1. Gửi request hợp lệ với key K-1.
2. Mô phỏng mất response sau commit.
3. Gửi lại cùng payload và key K-1.
4. Kiểm tra cả hai response tham chiếu cùng giao dịch.
5. Kiểm tra chỉ một transfer và một bộ ledger entry tồn tại.
6. Kiểm tra outbox/event được xử lý theo semantics delivery đã công bố.

Nếu broker bảo đảm at-least-once, có thể nhận cùng message nhiều lần. Hợp đồng thường cần bảo đảm consumer xử lý idempotent để không nhân đôi tác động nghiệp vụ. Test nên phân biệt số lần message được giao với số lần tác động cuối cùng được áp dụng.

## 13. Kiểm tra giao dịch đồng thời

Hai request cùng lúc có thể cùng đọc một trạng thái trước khi một request cập nhật. Nếu không có khóa, isolation hoặc kiểm soát phiên bản phù hợp, cả hai có thể cùng vượt qua kiểm tra số dư.

Ví dụ:
- A có 100.
- Hai request đồng thời chuyển 80.
- Cả hai cùng đọc số dư 100.
- Cả hai đều cho rằng đủ tiền.
- Hệ thống có nguy cơ ghi nợ tổng 160 hoặc tạo hai transfer.

Test concurrency cần kiểm tra:
- Chỉ số lượng giao dịch hợp lệ theo chính sách được commit.
- Số dư không âm nếu đó là invariant.
- Ledger cân bằng.
- Không có reservation hoặc debit bị nhân đôi.
- Request thua cuộc nhận lỗi hoặc trạng thái phù hợp.
- Không phát event thành công cho request không commit.

Có thể dùng barrier hoặc latch trong test để đồng bộ hai request tại điểm đọc/ghi. Tránh dùng sleep cố định vì timing không ổn định. Với database, cần dùng transaction và isolation gần với production để kiểm tra race condition thực tế.

## 14. Kiểm tra tác dụng phụ trong hàng đợi và xử lý bất đồng bộ

Một API có thể trả lỗi ngay nhưng job đã được enqueue trước khi lỗi xuất hiện. Hoặc một consumer đã nhận message nhưng xử lý thất bại giữa chừng.

Test cần xác định:
- Job được tạo trước hay sau commit.
- Message có chứa correlation ID và aggregate ID không.
- Message có thể được giao nhiều lần không.
- Consumer đánh dấu message đã xử lý ở thời điểm nào.
- Retry và dead-letter queue hoạt động ra sao.
- Side effect được bảo vệ bằng idempotency key nào.

Ví dụ, một đơn bị từ chối không được tạo job FulfillOrder. Nhưng hệ thống có thể tạo job NotifyOrderRejected nếu hợp đồng yêu cầu. Kiểm tra phải dựa trên loại job, không chỉ đếm queue tổng thể.

Với consumer thất bại:
- Nếu side effect chưa xảy ra, retry có thể chạy lại.
- Nếu side effect đã xảy ra nhưng ack thất bại, consumer có thể nhận message lần nữa.
- Cần idempotent handler hoặc deduplication để tránh tác động trùng.
- Test phải xác minh trạng thái cuối, không chỉ số lần consume.

## 15. Test theo tầng: unit, integration và end-to-end

Mỗi tầng có thể chứng minh một phần khác nhau.

| Tầng test | Có thể xác minh | Giới hạn |
|---|---|---|
| Unit | Logic rollback orchestration, nhánh xử lý lỗi, không gọi gateway khi chưa đủ điều kiện | Không chứng minh database transaction thật rollback |
| Integration | Database, transaction manager, outbox và repository phối hợp đúng | Có thể chưa bao phủ toàn bộ broker hoặc nhà cung cấp ngoài |
| Contract/component | Event, API hoặc notification đúng hợp đồng và không phát sai loại | Không luôn chứng minh tác động toàn hệ thống |
| End-to-end | Luồng người dùng và các hệ thống tích hợp không để lại tác động sai | Chậm, khó cô lập và khó xác định nguyên nhân |
| Chaos/fault test | Hành vi khi dependency hoặc hạ tầng lỗi | Cần môi trường và giới hạn an toàn |

Một chiến lược thực tế:
- Dùng unit test để kiểm tra nhánh và orchestration.
- Dùng integration test để chứng minh transaction và rollback.
- Dùng test outbox/queue để xác minh event.
- Dùng sandbox hoặc contract test cho provider bên ngoài.
- Dùng một số end-to-end test cho các luồng rủi ro cao.

Không nên dùng mock để kết luận transaction database thật hoạt động đúng.

## 16. Tránh test false positive và false negative

### 16.1. False positive: test pass dù tác dụng phụ đã xảy ra

Nguyên nhân:
- Chỉ kiểm tra HTTP error.
- Chỉ kiểm tra một tài khoản mà quên tài khoản còn lại.
- Không kiểm tra ledger.
- Chỉ mock publisher nhưng event được gửi qua đường khác.
- Truy vấn sai database hoặc sai tenant.
- Kiểm tra queue trước khi publisher chạy.
- Dữ liệu test dùng chung khiến bản ghi bị lẫn.
- Test cleanup xóa dấu vết lỗi trước khi assertion.

Cách khắc phục:
- Kiểm tra từng tác động quan trọng.
- Dùng correlation ID.
- Đọc trạng thái từ nguồn dữ liệu có thẩm quyền.
- Chờ điều kiện bất đồng bộ có timeout rõ ràng.
- Không cleanup trước khi hoàn tất assertion.
- Xác minh cả trạng thái bền vững và message/notification ở biên.

### 16.2. False negative: test fail dù hệ thống đúng

Nguyên nhân:
- Audit log hoặc metric được phép ghi nhưng test yêu cầu không có bất kỳ record nào.
- Một test khác chạy đồng thời làm thay đổi số đếm toàn cục.
- Message hợp lệ vẫn đang chờ xử lý.
- Đồng hồ hoặc dữ liệu động làm assertion sai.
- Test dùng mock không khớp hợp đồng phụ thuộc.
- Cleanup chạy chậm hoặc không nhất quán.

Cách khắc phục:
- Phân biệt business side effect và operational record.
- Lọc theo correlation ID.
- Chờ trạng thái bất đồng bộ cuối cùng.
- Dùng clock và fixture xác định.
- Kiểm tra hợp đồng của test double.
- Reset dữ liệu trong phạm vi test.

## 17. Thiết kế test case và truy vết

Một test case kiểm tra side effect sau giao dịch thất bại nên ghi rõ:

| Trường | Nội dung |
|---|---|
| Test ID | Mã test duy nhất |
| Requirement ID | Quy tắc giao dịch hoặc atomicity |
| Operation | Thao tác đang kiểm tra |
| Failure point | Điểm hoặc nguyên nhân gây lỗi |
| Preconditions | Trạng thái ban đầu |
| Input | Request hoặc command |
| Expected response | Mã lỗi/trạng thái |
| Forbidden side effects | Các tác động nghiệp vụ không được xảy ra |
| Allowed records | Audit, security log hoặc metric được phép |
| Verification source | Repository, ledger, outbox, broker, gateway recorder |
| Correlation ID | Khóa truy vết của lần chạy |
| Evidence | Snapshot trước/sau, response, event log |
| Cleanup | Cách khôi phục fixture sau test |

Ví dụ test case:

| Trường | Giá trị |
|---|---|
| Test ID | TRF-FAIL-008 |
| Requirement ID | TRF-ATOMIC-02 |
| Operation | Chuyển 150 từ A sang B |
| Failure point | Validation số dư |
| Preconditions | A = 100, B = 50, cả hai ACTIVE |
| Input | amount = 150 VND |
| Expected response | INSUFFICIENT_FUNDS |
| Forbidden side effects | Không debit, credit, ledger success, outbox TransferCompleted hoặc notification thành công |
| Allowed records | Audit record DECLINED nếu được cấu hình |
| Verification source | Account repository, ledger, transfer repository, outbox và notification recorder |
| Correlation ID | TEST-TRF-FAIL-008 |
| Evidence | Số dư trước/sau và truy vấn theo correlation ID |
| Cleanup | Xóa fixture trong transaction test hoặc reset sandbox |

## 18. Quy trình điều tra khi test phát hiện side effect sai

1. **Giữ bằng chứng:** lưu request, correlation ID, trạng thái trước/sau, event và log liên quan.
2. **Xác định tác động đầu tiên:** tìm thay đổi nào đã xảy ra trước khi giao dịch thất bại.
3. **Xác định ranh giới transaction:** kiểm tra thay đổi thuộc cùng database transaction hay nằm ở hệ thống ngoài.
4. **Xem thời điểm commit:** lỗi xảy ra trước commit, trong commit hay sau commit.
5. **Kiểm tra đường phát event:** event được gửi trực tiếp, qua outbox hay qua queue khác.
6. **Kiểm tra retry:** request hoặc message có bị xử lý lại không.
7. **Kiểm tra idempotency:** cùng key có tạo nhiều tác động không.
8. **Kiểm tra compensation:** nếu external side effect đã xảy ra, hành động bù có được thực hiện và ghi nhận đúng không.
9. **Xác định nguyên nhân gốc:** transaction boundary sai, commit sớm, publish trước commit, thiếu deduplication hoặc xử lý exception không đúng.
10. **Tạo regression test:** giữ failure point và hậu điều kiện thành test có thể chạy lặp lại.
11. **Xác minh sau sửa:** chạy test ở tầng phù hợp và kiểm tra cả các tác động liên quan.

Không xóa dữ liệu hoặc log trước khi lưu bằng chứng. Với lỗi liên quan tới thanh toán hoặc dữ liệu tài chính, cần giữ liên kết giữa request, transaction ID, ledger entry và compensation record.

## 19. Những sai lầm thường gặp

- **Chỉ assert API trả lỗi:** response không chứng minh dữ liệu và tác động phụ không đổi. Hãy kiểm tra hậu điều kiện.
- **Chỉ kiểm tra số dư:** ledger, outbox hoặc notification vẫn có thể bị tạo. Hãy lập danh sách tác động theo luồng.
- **Cho rằng rollback database hoàn tác email hoặc payment capture:** tác động ngoài database không tự rollback. Hãy dùng outbox hoặc compensation phù hợp.
- **Tạo lỗi trước khi có thay đổi:** test chưa chứng minh rollback phần đã ghi. Hãy inject lỗi sau một thay đổi bên trong transaction.
- **Dùng mock thay cho integration transaction test:** mock không chứng minh database thật rollback. Hãy bổ sung integration test.
- **Đếm toàn bộ queue hoặc bảng dùng chung:** test có thể bị ảnh hưởng bởi tác vụ khác. Hãy lọc theo correlation ID hoặc test scope.
- **Coi audit record là tác dụng phụ bị cấm:** có thể làm test sai hợp đồng. Phân biệt audit được phép với tác động nghiệp vụ.
- **Không kiểm tra outbox:** database rollback có thể đúng nhưng event vẫn được gửi qua đường khác. Kiểm tra nơi message được tạo và publish.
- **Coi timeout là giao dịch chưa xảy ra:** server hoặc provider có thể đã commit/capture. Hãy tra cứu theo idempotency key và xử lý trạng thái chưa rõ.
- **Retry không có idempotency:** có thể tạo debit, credit, event hoặc notification trùng. Kiểm tra cùng key và payload.
- **Bỏ qua concurrency:** hai request có thể cùng vượt qua kiểm tra trước khi ghi. Dùng đồng bộ có kiểm soát để kiểm tra race.
- **Chỉ kiểm tra hàm compensation được gọi:** lời gọi không chứng minh refund hoặc hành động bù thành công. Kiểm tra trạng thái và kết quả bù.
- **Cleanup trước assertion:** test tự xóa dấu vết cần phát hiện. Chỉ cleanup sau khi đã lưu và xác minh bằng chứng.
- **Không phân biệt message delivery với business effect:** broker có thể giao lại message hợp lệ, nhưng consumer không được áp dụng tác động hai lần nếu hợp đồng yêu cầu idempotency.

## 20. Checklist trước khi bàn giao

- Luồng giao dịch và ranh giới commit đã được xác định.
- Danh sách business side effects được lập đầy đủ.
- Các ghi nhận được phép như audit hoặc metric được phân loại riêng.
- Test có trạng thái ban đầu xác định và correlation ID riêng.
- Test kiểm tra response hoặc exception theo hợp đồng.
- Số dư, trạng thái, ledger và bản ghi liên quan được kiểm tra trước/sau.
- Outbox, queue, event, webhook và notification được kiểm tra khi áp dụng.
- Có test lỗi sau ít nhất một thay đổi bên trong transaction để xác minh rollback.
- Integration test dùng transaction/database thật ở mức cần thiết.
- Timeout và retry được kiểm tra với idempotency key.
- Trạng thái chưa chắc chắn được phân biệt với thất bại chắc chắn.
- Compensation được kiểm tra khi external side effect đã xảy ra.
- Concurrency và xử lý message trùng được cân nhắc theo rủi ro.
- Test không phụ thuộc số đếm toàn cục hoặc thứ tự chạy.
- Bằng chứng được lưu trước cleanup.
- Test ID liên kết với requirement, defect và hành động sửa.
- Regression test xác nhận lỗi không tái xuất hiện.

## 21. Nguyên tắc thực hành

Khi một giao dịch thất bại, test cần chứng minh điều gì đã không xảy ra và điều gì được phép được ghi nhận. Bắt đầu bằng cách lập bản đồ tác động của luồng, xác định ranh giới transaction và đặt hậu điều kiện cho dữ liệu, ledger, event, queue và thông báo.

Dùng fault injection để tạo lỗi tại điểm có ý nghĩa, đặc biệt sau khi đã có thay đổi bên trong transaction. Kiểm tra trạng thái từ nguồn dữ liệu đáng tin cậy và dùng correlation ID để cô lập lần chạy. Với tác động ngoài database, kiểm tra cơ chế outbox, idempotency hoặc compensation thay vì giả định rollback có thể thu hồi chúng.

Một test tốt không chỉ thấy mã lỗi. Nó chứng minh trạng thái nghiệp vụ còn nhất quán sau thất bại, không có tác động thành công ngoài ý muốn và có đủ bằng chứng để tái hiện, điều tra và truy vết tới quy tắc đã được yêu cầu.
