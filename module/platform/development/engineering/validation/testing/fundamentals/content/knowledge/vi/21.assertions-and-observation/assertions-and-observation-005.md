# Kiểm chứng trạng thái, tác dụng phụ và tương tác có ý nghĩa

> **Chương: Assertion và quan sát** · Mô-đun **VALIDATION_TESTING_FUNDAMENTALS**  
> Một test đáng tin cậy cần chỉ ra điều gì đã thay đổi, điều gì phải được giữ nguyên và những tương tác nào cần xảy ra để hoàn thành yêu cầu. Chỉ kiểm tra giá trị trả về có thể bỏ sót việc dữ liệu không được lưu, event không được phát hoặc thanh toán bị thực hiện hai lần. Ngược lại, kiểm tra mọi lời gọi nội bộ có thể làm test giòn và phụ thuộc implementation. Bài học này hướng dẫn chọn điểm quan sát, viết assertion cho **state**, **side effects** và **meaningful interactions**, đồng thời xác định bằng chứng cần có ở từng cấp độ kiểm thử.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt kết quả trả về, trạng thái, tác dụng phụ và tương tác với collaborator.
2. Xác định claim cần chứng minh và chọn điểm quan sát phù hợp.
3. Viết assertion kiểm tra trạng thái ban đầu, trạng thái cuối, bất biến và hậu điều kiện.
4. Nhận diện tác dụng phụ có ý nghĩa như ghi dữ liệu, phát event, gửi thông báo, ghi audit hoặc thực hiện giao dịch.
5. Xác minh tương tác theo contract: đối số, số lần gọi, thứ tự và điều kiện không gọi.
6. Phân biệt tương tác có ý nghĩa với lời gọi nội bộ không cần kiểm tra.
7. Kiểm tra tác động phụ đồng bộ, bất đồng bộ, retry và idempotency.
8. Kết hợp nhiều điểm quan sát mà không tạo assertion dư thừa hoặc ràng buộc implementation.
9. Ghi bằng chứng và giới hạn của test double, mock, log, database và hệ thống quan sát.

## 2. Bốn khái niệm cần phân biệt

Khi một hành động được thực hiện, test có thể quan sát nhiều khía cạnh:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Return value / response** | Lời gọi trả về điều gì? | API trả HTTP 201 và order ID |
| **State** | Trạng thái của hệ thống sau hành động là gì? | Đơn được lưu ở trạng thái PENDING_PAYMENT |
| **Side effect** | Hành động tạo ra tác động nào ngoài giá trị trả về? | Ghi DB, phát event, gửi email, tạo audit record |
| **Interaction** | Component giao tiếp với collaborator như thế nào? | Gọi Payment Gateway với amount và idempotency key |

Các khái niệm liên quan nhưng không thay thế nhau:

- Response thành công không chứng minh dữ liệu đã được lưu.
- Dữ liệu được lưu đúng không chứng minh event bắt buộc đã được phát.
- Mock ghi nhận một lời gọi không chứng minh hệ thống bên ngoài đã xử lý lời gọi đó.
- Không thấy tác động phụ ở một điểm quan sát không chứng minh tác động không xảy ra ở nơi khác.

### 2.1. Ví dụ đơn giản

Khi người mua xác nhận đơn hàng, hệ thống cần:

1. Trả về mã đơn hợp lệ.
2. Lưu đơn với tổng tiền và trạng thái đúng.
3. Giữ số lượng hàng theo quy tắc.
4. Phát event OrderCreated.
5. Gửi yêu cầu authorize thanh toán với số tiền đúng.
6. Ghi audit cho hành động xác nhận đơn nếu chính sách yêu cầu.

Một assertion duy nhất như **status_code == 201** chỉ xác minh response. Nó chưa đủ để chứng minh các claim còn lại.

## 3. Bắt đầu từ claim và oracle

Trước khi viết assertion, hãy nêu rõ điều cần chứng minh:

- **Claim:** một phát biểu cụ thể về hành vi hoặc trạng thái.
- **Oracle:** căn cứ xác định claim đúng hay sai.
- **Observation point:** nơi có thể quan sát bằng chứng.
- **Assertion:** điều kiện được kiểm tra trên bằng chứng đó.

Ví dụ:

| Thành phần | Nội dung |
| --- | --- |
| Claim | Đơn hợp lệ được lưu ở trạng thái PENDING_PAYMENT |
| Oracle | Requirement ORD-STATE-01 và state transition đã duyệt |
| Observation point | Order repository hoặc API đọc lại đơn |
| Assertion | Bản ghi tồn tại, total đúng, status là PENDING_PAYMENT |

Một claim khác:

| Thành phần | Nội dung |
| --- | --- |
| Claim | Khi đơn không hợp lệ, Payment Gateway không được gọi |
| Oracle | Quy tắc validation và payment contract |
| Observation point | Mock/spy ở gateway boundary hoặc audit của sandbox |
| Assertion | Gateway không nhận yêu cầu authorize |

Nếu yêu cầu hoặc oracle chưa rõ, cần làm rõ trước khi kết luận pass/fail. Không biến giả định của người viết test thành quy tắc sản phẩm.

## 4. Chọn điểm quan sát phù hợp

Điểm quan sát là nơi test lấy dữ liệu để đánh giá claim. Có thể gồm:

| Điểm quan sát | Có thể chứng minh | Giới hạn cần lưu ý |
| --- | --- | --- |
| Giá trị trả về của hàm | Output theo input trong phạm vi hàm | Không chứng minh side effect nếu không quan sát |
| API response | Contract phản hồi, dữ liệu trả về | Có thể chưa phản ánh trạng thái đã commit |
| Repository/database | Trạng thái được lưu và quan hệ dữ liệu | Truy cập trực tiếp DB có thể gắn test với schema; cần đúng transaction/read model |
| Fake/in-memory store | Logic sử dụng interface trong phạm vi component | Không chứng minh DB/driver/transaction thật |
| Mock/spy/call recorder | Lời gọi được gửi tới collaborator trong test | Không chứng minh collaborator thật đã nhận hoặc xử lý |
| Event/outbox/broker | Event được ghi hoặc broker nhận message theo điểm quan sát | Không tự chứng minh consumer xử lý thành công |
| Log/trace/metric | Dấu vết, trạng thái và chẩn đoán theo instrumentation | Log có thể thiếu, trễ hoặc không phải nguồn chuẩn cho state |
| UI/task observation | Người dùng thấy và thực hiện được nhiệm vụ | Không thay thế xác minh dữ liệu/backend khi claim yêu cầu |

### 4.1. Chọn điểm quan sát gần claim nhất

Nếu claim nói về quy tắc tính tiền, output của domain service hoặc giá trị được lưu có thể là điểm quan sát phù hợp. Nếu claim nói về message đã được broker nhận, cần quan sát tại broker/outbox theo contract. Nếu claim nói về người dùng hiểu thông báo, cần quan sát UI hoặc đánh giá nhiệm vụ.

Không chọn một điểm quan sát chỉ vì nó tiện. Hãy hỏi:

- Điểm này có thực sự chứng minh claim không?
- Nó có thể báo thành công dù hành vi cần kiểm tra chưa xảy ra không?
- Có nguồn bằng chứng độc lập hơn hoặc gần ranh giới hơn không?
- Test có vô tình phụ thuộc chi tiết triển khai không được cam kết không?

### 4.2. Tránh suy diễn quá phạm vi

Ví dụ, mock Payment Gateway ghi nhận authorize() được gọi đúng một lần. Kết luận hợp lệ là component đã gửi lời gọi theo kỳ vọng tới mock. Không thể kết luận giao dịch thật đã được authorize.

Tương tự, event xuất hiện trong outbox chứng minh event được ghi theo cơ chế quan sát đó; chưa chắc consumer đã xử lý, gửi email hoặc cập nhật hệ thống hạ nguồn.

## 5. Assertion cho trạng thái

**State assertion** xác minh kết quả hoặc trạng thái sau hành động. Trạng thái có thể nằm trong object, repository, database, API hoặc mô hình domain.

### 5.1. Kiểm tra trạng thái cuối

Ví dụ: sau khi tạo đơn hợp lệ, đơn phải tồn tại, có tổng tiền đúng và trạng thái PENDING_PAYMENT.

```python
def test_create_order_saves_expected_state(
    checkout_service, order_repository
):
    result = checkout_service.create_order(
        order_id="ORD-101",
        unit_price=120_000,
        quantity=2,
    )

    saved = order_repository.get("ORD-101")

    assert result.order_id == "ORD-101"
    assert saved is not None
    assert saved.total_amount == 240_000
    assert saved.status == "PENDING_PAYMENT"
```

Đây là ví dụ minh họa. Repository có thể là fake trong unit/component test hoặc database thật trong integration test. Cần ghi rõ loại dependency để không diễn giải quá mức bằng chứng.

### 5.2. Kiểm tra bất biến

Bất biến là điều kiện phải luôn đúng trong phạm vi được xác định:

- Số lượng đã giữ không vượt lượng có thể bán.
- Tổng tiền hoàn không vượt số tiền đã thu theo chính sách.
- Một idempotency key không tạo nhiều tác động nghiệp vụ logic.
- Người dùng không có quyền không đọc được dữ liệu của tenant khác.
- Đơn không ở trạng thái PAID nếu chưa có xác nhận thanh toán hợp lệ.

Ví dụ:

```python
def test_reservation_never_exceeds_available_stock(
    inventory_service, inventory_repository
):
    inventory_service.reserve("P-10", quantity=3)
    inventory_service.reserve("P-10", quantity=2)

    available = inventory_repository.available("P-10")
    reserved = inventory_repository.reserved("P-10")

    assert available >= 0
    assert reserved <= 5
```

Các con số và quy tắc trong ví dụ là giả định. Trong hệ thống thật, cần định nghĩa rõ available, reserved, sold, returned và trạng thái reservation để invariant không mơ hồ.

### 5.3. Kiểm tra trạng thái không thay đổi

Đôi khi claim quan trọng là một hành động không được phép thay đổi state:

- Request không hợp lệ không tạo đơn.
- Người không có quyền không thay đổi hồ sơ.
- Callback sai chữ ký không đổi trạng thái thanh toán.
- Transaction rollback không để lại bản ghi nghiệp vụ dở dang.

Ví dụ:

```python
def test_invalid_request_does_not_create_order(
    checkout_service, order_repository
):
    before = order_repository.count()

    result = checkout_service.try_create_order(
        order_id="ORD-INVALID",
        quantity=0,
    )

    assert result.is_error
    assert order_repository.count() == before
    assert order_repository.get("ORD-INVALID") is None
```

Chỉ kiểm tra số lượng bản ghi trước/sau có thể không đủ nếu test song song hoặc hệ thống có hoạt động nền. Trong trường hợp đó, dùng định danh riêng và quan sát bản ghi cụ thể thay vì so sánh tổng count toàn cục.

### 5.4. Kiểm tra chuyển trạng thái

Khi đối tượng có lifecycle, kiểm tra cả trạng thái ban đầu, hành động, điều kiện chuyển và trạng thái cuối:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_PAYMENT: xác nhận hợp lệ
    PENDING_PAYMENT --> PAID: xác nhận thanh toán
    PENDING_PAYMENT --> CANCELLED: hủy hợp lệ
    PAID --> FULFILLING: bắt đầu xử lý
    FULFILLING --> SHIPPED: bàn giao vận chuyển
```

Ví dụ claim: đơn chỉ chuyển sang PAID sau xác nhận thanh toán hợp lệ. Test cần quan sát:

- Trước hành động: đơn PENDING_PAYMENT.
- Hành động: nhận callback có chữ ký hợp lệ.
- Sau hành động: đơn PAID và có giao dịch thanh toán tương ứng.
- Trường hợp âm: callback sai chữ ký không làm đổi trạng thái.

## 6. Assertion cho tác dụng phụ

**Side effect** là tác động do hành động tạo ra ngoài giá trị trả về trực tiếp. Nó có thể là một phần quan trọng của nghiệp vụ.

### 6.1. Các nhóm tác dụng phụ

| Nhóm | Ví dụ | Cách quan sát có thể dùng |
| --- | --- | --- |
| Persistence | Tạo/sửa/xóa bản ghi | Repository, DB, read API |
| Event/message | Phát OrderCreated hoặc gửi queue message | Outbox, broker, consumer test |
| Notification | Email, SMS, push | Notification record, provider sandbox, test inbox |
| External transaction | Authorize/capture/refund | Gateway mock, sandbox, transaction reference |
| Audit | Ghi ai đã thực hiện thao tác gì | Audit store/log theo contract |
| File/object | Tạo báo cáo, upload tài liệu | Storage fake, object metadata, file content |
| Cache/index | Invalidate cache, cập nhật search index | Cache spy, index query, integration test |
| Scheduling | Tạo job hoặc lịch nhắc | Job store, scheduler adapter |

### 6.2. Kiểm tra tác động phụ phải xảy ra

Ví dụ, khi đơn được xác nhận, hệ thống phải ghi event OrderCreated với order ID đúng:

```python
def test_confirm_order_records_order_created_event(
    order_service, event_store
):
    order_service.confirm("ORD-102")

    events = event_store.events_for("ORD-102")

    assert len(events) == 1
    assert events[0].event_type == "OrderCreated"
    assert events[0].order_id == "ORD-102"
```

Test này xác minh event được ghi vào event store được cung cấp. Nếu event store là fake, nó chưa chứng minh broker thật nhận message. Cần bổ sung integration test khi rủi ro nằm ở broker, serialization hoặc consumer.

### 6.3. Kiểm tra tác động phụ không được xảy ra

Ví dụ, khi validation thất bại:

- Không tạo đơn.
- Không giữ hàng.
- Không gọi gateway.
- Không phát event OrderConfirmed.
- Không gửi thông báo thành công.

Có thể kiểm tra từng claim tại điểm quan sát phù hợp. Tránh chỉ assert “không có event” ở một fake trong khi một đường code khác có thể phát event ra broker thật.

### 6.4. Tác động phụ có thể là một phần của transaction

Một lỗi thường gặp là lưu đơn thành công nhưng event không được phát, hoặc event được phát dù transaction lưu đơn rollback. Nếu yêu cầu cần hai việc nhất quán, hãy xác minh cơ chế transaction/outbox:

- Đơn và outbox record được commit cùng nhau.
- Nếu transaction rollback, cả hai đều không được coi là đã commit.
- Publisher gửi event từ outbox theo cơ chế retry.
- Consumer xử lý message lặp an toàn theo idempotency policy.

Unit test với mock có thể kiểm tra logic gọi publisher; integration test mới có thể xác minh transaction và persistence thực tế.

## 7. Assertion cho tương tác có ý nghĩa

**Meaningful interaction** là tương tác với collaborator có ý nghĩa đối với hành vi được yêu cầu, contract, bảo mật hoặc rủi ro vận hành.

### 7.1. Những thuộc tính tương tác có thể kiểm tra

- **Presence:** có gọi collaborator bắt buộc không?
- **Absence:** trong điều kiện nào phải không gọi?
- **Arguments:** payload, ID, amount, currency, role hoặc key có đúng không?
- **Count:** gọi một lần, không gọi hoặc retry trong giới hạn nào?
- **Order:** có thứ tự nào được contract yêu cầu?
- **Outcome handling:** collaborator trả success, pending, timeout hoặc error thì state ra sao?

### 7.2. Ví dụ: gọi gateway với dữ liệu đúng

```python
from unittest.mock import Mock


class PaymentGateway:
    def authorize(self, amount, currency, idempotency_key):
        raise NotImplementedError


def test_checkout_requests_authorization_with_contract_values(
    checkout_service
):
    gateway = Mock(spec=PaymentGateway)
    gateway.authorize.return_value = {"status": "PENDING"}
    checkout_service.payment_gateway = gateway

    checkout_service.request_payment(
        order_id="ORD-103",
        amount=240_000,
    )

    gateway.authorize.assert_called_once_with(
        amount=240_000,
        currency="VND",
        idempotency_key="ORD-103",
    )
```

Test chứng minh Checkout Service gửi lời gọi với các giá trị đã xác định tới mock gateway. Nó không chứng minh giao dịch thật được authorize.

### 7.3. Ví dụ: không gọi collaborator khi điều kiện không hợp lệ

```python
from unittest.mock import Mock
import pytest


def test_invalid_amount_does_not_call_gateway(checkout_service):
    gateway = Mock()
    checkout_service.payment_gateway = gateway

    with pytest.raises(ValueError):
        checkout_service.request_payment(
            order_id="ORD-104",
            amount=0,
        )

    gateway.authorize.assert_not_called()
```

Nếu yêu cầu còn quy định không tạo payment intent hoặc audit record thành công, cần kiểm tra state/tác động phụ tương ứng. Assertion không gọi gateway không tự chứng minh toàn bộ hệ thống không tạo tác động ngoài ý muốn.

### 7.4. Khi nào số lần gọi có ý nghĩa?

Số lần gọi quan trọng khi:

- Một thao tác logic chỉ được tạo một giao dịch.
- Một callback lặp không được tạo tác động thanh toán trùng.
- Email xác nhận chỉ được gửi theo quy tắc đã duyệt.
- Retry phải giới hạn số lần hoặc theo backoff.
- Một request bị từ chối không được gọi dịch vụ nhạy cảm.

Không mặc định mọi method phải được gọi đúng một lần. Cache, retry, batching hoặc đọc dữ liệu có thể làm số lần gọi khác nhau mà hành vi vẫn đúng. Chỉ assert call count khi có căn cứ.

### 7.5. Khi nào thứ tự tương tác có ý nghĩa?

Thứ tự cần được kiểm tra nếu đổi thứ tự có thể làm vi phạm yêu cầu:

- Xác thực quyền trước khi đọc dữ liệu nhạy cảm.
- Giữ hàng thành công trước khi xác nhận đơn.
- Kiểm tra chữ ký callback trước khi cập nhật trạng thái thanh toán.
- Ghi outbox trong cùng transaction với cập nhật domain state.

Nếu hai thao tác độc lập có thể chạy theo thứ tự khác nhau, không nên assert thứ tự chỉ vì implementation hiện tại đang làm như vậy.

## 8. Phân biệt tương tác có ý nghĩa và chi tiết nội bộ

Không phải mọi lời gọi hàm đều là một phần của contract. Test kiểm tra quá nhiều chi tiết nội bộ thường khó bảo trì.

### 8.1. Ví dụ overspecification

Yêu cầu: sau khi cập nhật hồ sơ, API trả về tên mới và dữ liệu được lưu.

Một test quá chặt có thể kiểm tra:

- Helper normalize được gọi đúng một lần.
- Logger được gọi trước repository.
- Mapper nội bộ được gọi với object private.
- Repository gọi một method cụ thể theo đúng thứ tự.

Nếu những chi tiết đó không ảnh hưởng tới contract, refactor hợp lệ có thể làm test fail.

### 8.2. Nguyên tắc chọn tương tác

- Kiểm tra ranh giới collaborator khi lời gọi là tác động được yêu cầu.
- Kiểm tra payload và số lần theo contract, không theo thói quen.
- Tránh mock private helper hoặc chi tiết thuật toán.
- Ưu tiên kiểm tra state khi state đủ chứng minh claim.
- Dùng interaction assertion cho side effect không thể suy ra từ state cuối.
- Tách test nếu có quá nhiều tương tác không liên quan.

### 8.3. Một test không nên có quá nhiều trách nhiệm

Nếu test vừa kiểm tra phép tính, persistence, payment gateway, email, audit, cache và scheduler, một failure có thể khó xác định nguyên nhân. Có thể chia:

- Unit test cho quy tắc domain.
- Component test cho orchestration và interaction.
- Integration test cho database/outbox/gateway contract.
- System test cho luồng xuyên ứng dụng.

Mỗi test nên có một mục tiêu chính và những assertion cần thiết để chứng minh mục tiêu đó.

## 9. Tác động phụ bất đồng bộ

Trong hệ thống event-driven, tác động phụ có thể xảy ra sau khi API trả response. Test cần phân biệt “đã yêu cầu gửi” với “đã được xử lý”.

### 9.1. Các mốc khác nhau

Ví dụ gửi email qua queue:

1. Application tạo notification command.
2. Outbox ghi event.
3. Publisher gửi message tới broker.
4. Broker xác nhận nhận message.
5. Consumer nhận message.
6. Notification service gọi provider.
7. Provider chấp nhận gửi.
8. Email đến hộp thư người nhận.

Mỗi mốc là một claim khác nhau. Test cần nói rõ đang xác minh mốc nào. Kiểm tra outbox record không chứng minh email đã tới inbox.

### 9.2. Polling có điều kiện và timeout

Không nên dùng sleep cố định quá ngắn hoặc chờ vô hạn. Dùng polling có timeout theo SLA/contract:

```python
import time


def wait_until(predicate, timeout_seconds, interval_seconds=0.1):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval_seconds)
    return predicate()


def test_notification_eventually_reaches_test_store(
    notification_store
):
    notification_id = "NOTIF-501"

    assert wait_until(
        lambda: notification_store.exists(notification_id),
        timeout_seconds=5,
    )
```

Hàm minh họa cần được điều chỉnh theo framework và contract thực tế. Timeout 5 giây chỉ là ví dụ; thời hạn thật phải dựa trên SLA. Nếu quá hạn, lưu trace/correlation ID và trạng thái queue để điều tra.

### 9.3. Không retry để che lỗi

Retry trong test có thể làm kết quả xanh dù lần đầu có failure có ý nghĩa. Nếu test retry:

- Ghi số lần và thời điểm.
- Không xóa log của lần fail đầu.
- Phân biệt retry của test runner với retry của ứng dụng.
- Xác minh tác động nghiệp vụ không bị lặp.
- Điều tra nếu vượt SLA hoặc vượt số lần retry đã định.

## 10. Idempotency và tác động lặp

**Idempotency** là tính chất khi thực hiện lại cùng một yêu cầu logic không tạo thêm tác động ngoài chính sách. Nó rất quan trọng với payment, order, callback và message consumer.

### 10.1. Kiểm tra cả tương tác lẫn state

Giả sử cùng một callback thanh toán được gửi hai lần:

- Interaction: component có thể nhận hai callback hoặc thực hiện retry theo cơ chế.
- State: chỉ có một giao dịch thanh toán logic được ghi nhận.
- State: đơn chỉ chuyển trạng thái hợp lệ một lần.
- Side effect: không gửi hai thông báo thanh toán thành công nếu chính sách chỉ yêu cầu một.

Không nên chỉ assert gateway mock được gọi một lần nếu hệ thống có thể nhận callback lặp từ provider. Cần kiểm tra idempotency ở ranh giới và trạng thái cuối bằng test tích hợp phù hợp.

### 10.2. Ví dụ test trạng thái sau callback lặp

```python
def test_duplicate_payment_callback_has_one_logical_effect(
    payment_service, payment_repository, callback
):
    payment_service.handle_callback(callback)
    payment_service.handle_callback(callback)

    payments = payment_repository.find_by_reference(
        callback.reference
    )

    assert len(payments) == 1
    assert payments[0].status == "SUCCEEDED"
```

Ví dụ này kiểm tra trạng thái trong repository được cung cấp. Để chứng minh tính idempotent khi có concurrency hoặc nhiều instance, cần integration/system test với database, transaction và topology đại diện.

## 11. Transaction, rollback và tác động phụ

Một hành động có thể cập nhật nhiều thành phần. Nếu một bước thất bại, hệ thống cần bảo đảm trạng thái cuối nhất quán theo chính sách.

### 11.1. Các câu hỏi cần kiểm tra

- Nếu lưu đơn thành công nhưng ghi outbox thất bại, điều gì xảy ra?
- Nếu giữ hàng thất bại, đơn có được xác nhận không?
- Nếu gateway timeout sau khi nhận request, hệ thống xác định trạng thái thế nào?
- Nếu transaction rollback, event hoặc notification đã gửi có bị gửi nhầm không?
- Nếu compensation thất bại, trạng thái trung gian được theo dõi và xử lý ra sao?

### 11.2. Transactional outbox

Với mô hình outbox, application ghi domain state và event record trong cùng transaction. Publisher sau đó gửi event từ outbox.

Các assertion có thể gồm:

- Transaction thành công: domain record và outbox record cùng tồn tại.
- Transaction rollback: cả hai không được commit một phần.
- Publisher thành công: outbox record được đánh dấu theo quy tắc.
- Publisher retry: cùng event không tạo tác động nghiệp vụ trùng ở consumer.

Unit test có thể kiểm tra logic tạo record; integration test với database thật hoặc test container phù hợp để xác minh transaction và constraint.

## 12. Quan sát bằng log, trace và metric

Không phải mọi claim đều có thể kiểm tra trực tiếp qua response hoặc repository. Log, trace và metric giúp quan sát hành vi trong hệ thống phân tán, nhưng phải hiểu giới hạn của chúng.

### 12.1. Log

Log có thể giúp xác minh:

- Một lỗi đã được ghi nhận với context cần thiết.
- Request ID/correlation ID được truyền qua các bước.
- Retry hoặc fallback đã xảy ra.
- Không ghi secret hoặc dữ liệu nhạy cảm ngoài chính sách.

Không nên dùng một dòng log nội bộ làm oracle duy nhất cho trạng thái nghiệp vụ nếu có nguồn chuẩn hơn. Log có thể bị sampling, trễ hoặc thay đổi format.

### 12.2. Distributed trace

Trace giúp nối các span qua nhiều service:

- Request vào API.
- Gọi Inventory Service.
- Ghi database.
- Gửi event.
- Gọi Payment Gateway.

Trace hỗ trợ điều tra thứ tự và latency. Nhưng sự hiện diện của span không tự chứng minh kết quả nghiệp vụ đúng; cần kết hợp state và contract assertions.

### 12.3. Metric

Metric phù hợp cho tín hiệu tổng hợp:

- Tỷ lệ request lỗi.
- Latency percentile.
- Số message trong queue.
- Số lần retry.
- Số payment/order thất bại.

Metric thường không thay thế assertion cho một test case cụ thể. Nó hữu ích trong performance, resilience và production monitoring.

## 13. Chọn cấp độ kiểm thử cho từng loại bằng chứng

| Cấp độ | State assertions | Side effect / interaction assertions | Bằng chứng thường có |
| --- | --- | --- | --- |
| Unit | Output, domain state, invariant | Mock/spy collaborator ở ranh giới logic | Assertion trên object và test double |
| Component | State trong fake/in-memory hoặc component store | Gọi interface, event adapter, notifier | Fake repository, call recorder |
| Component integration | Persistence và state qua dependency thật | Contract với DB, queue hoặc service | DB/test container, broker, contract |
| System integration | Trạng thái xuyên nhiều service | Event, callback, gateway và retry | Sandbox, trace, read model |
| System | Kết quả end-to-end và dữ liệu quan sát được | Side effect qua các hệ thống liên quan | UI/API, DB/read API, event/notification |
| Acceptance | Kết quả nhiệm vụ và trạng thái người dùng cần | Tác động nghiệp vụ mà người dùng quan sát | UAT, workflow, báo cáo và xác nhận |

Không cần kiểm tra mọi thứ ở mọi cấp. Hãy đặt assertion ở cấp thấp nhất có thể chứng minh claim ổn định, rồi bổ sung test tích hợp/system cho rủi ro nằm ở ranh giới.

## 14. Thiết kế assertion rõ ràng và dễ chẩn đoán

### 14.1. Arrange – Act – Assert

- **Arrange:** chuẩn bị trạng thái ban đầu, dữ liệu, dependency và điều kiện.
- **Act:** thực hiện một hành động chính.
- **Assert:** kiểm tra state, side effect hoặc interaction gắn với claim.

Giữ ba phần rõ ràng giúp người đọc hiểu test đang chứng minh điều gì.

### 14.2. Assertion nên mô tả hành vi

Tên test và assertion nên diễn đạt kết quả có ý nghĩa:

- test_order_is_pending_after_valid_checkout
- test_payment_request_uses_order_total
- test_invalid_order_does_not_reserve_stock
- test_duplicate_callback_has_one_logical_effect

Tên là ví dụ; tuân theo quy ước dự án.

### 14.3. Tránh assertion quá yếu

```python
# Quá yếu: chỉ xác nhận có response
assert response is not None

# Mạnh hơn: kiểm tra contract và một hậu điều kiện cần thiết
assert response.status_code == 201
assert response.json()["order_id"] == expected_order_id
assert order_repository.exists(expected_order_id)
```

Assertion mạnh hơn chỉ đúng nếu contract quy định HTTP 201 và test có điểm quan sát repository đáng tin. Không nên thêm assertion không thuộc claim chỉ để test trông có vẻ đầy đủ.

### 14.4. Tránh assertion quá chặt

- Không so sánh toàn bộ object nếu chỉ một số trường thuộc contract.
- Không kiểm tra thứ tự key JSON.
- Không assert timestamp chính xác hơn độ chính xác được cam kết.
- Không kiểm tra private helper hoặc lời gọi nội bộ không có ý nghĩa.
- Không khóa thứ tự tương tác nếu các thao tác độc lập.

### 14.5. Mỗi assertion cần lý do

Khi review, hỏi:

- Assertion này bảo vệ claim nào?
- Oracle đến từ đâu?
- Điểm quan sát có đáng tin không?
- Nếu bỏ assertion này, rủi ro nào không còn được kiểm tra?
- Nếu implementation đổi hợp lệ, assertion có thể fail sai không?

## 15. Tổ chức test report và bằng chứng

Một kết quả kiểm thử cần cho người đọc biết điều gì đã được quan sát và điều gì chưa được chứng minh.

### 15.1. Nội dung nên ghi

- Test ID và claim.
- Build, commit, môi trường và cấu hình liên quan.
- Test data và trạng thái ban đầu.
- Oracle/requirement/contract version.
- Expected result và actual result.
- Observation point: response, repository, event, mock, log, trace hoặc UI.
- Side effect/tương tác đã xác minh.
- Dependency thật, sandbox, fake hoặc mock.
- Pass/fail/blocked/not run và giới hạn.

### 15.2. Ví dụ báo cáo

> **Test:** TC-ORDER-021 — xác nhận đơn hợp lệ  
> **Claim:** Đơn được lưu ở trạng thái PENDING_PAYMENT và payment request dùng đúng tổng tiền.  
> **State evidence:** Order repository có ORD-103, total 240.000 VND, status PENDING_PAYMENT.  
> **Interaction evidence:** Payment Gateway mock nhận một lời gọi authorize với amount 240.000, currency VND và idempotency key ORD-103.  
> **Giới hạn:** Gateway được mock; test chưa chứng minh provider thật nhận hoặc xử lý giao dịch. Contract/integration test với sandbox cần cung cấp bằng chứng bổ sung.  
> **Kết quả:** Pass trong phạm vi component test đã thực thi.

Ví dụ này cho thấy một báo cáo pass cần nêu rõ phạm vi và giới hạn, không diễn giải mock thành giao dịch thật.

## 16. Sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ assert response status | Bỏ sót state hoặc side effect sai | Kiểm tra hậu điều kiện cần thiết |
| Chỉ assert mock được gọi | Không biết trạng thái nghiệp vụ cuối đúng không | Kết hợp state assertion khi claim yêu cầu |
| Kiểm tra mọi lời gọi nội bộ | Test giòn, cản trở refactor | Chỉ kiểm tra interaction có ý nghĩa |
| Không kiểm tra negative side effect | Request invalid vẫn có thể gửi payment/event | Assert collaborator không được gọi và state không đổi |
| Dùng fake để tuyên bố DB thật hoạt động | Diễn giải quá phạm vi | Bổ sung integration test với dependency thật |
| Kiểm tra outbox rồi kết luận email đã tới inbox | Nhầm mốc xử lý bất đồng bộ | Quan sát đúng mốc: broker, consumer, provider hoặc inbox |
| Chỉ kiểm tra call count để kết luận idempotency | Bỏ sót tác động trùng ở hệ thống hạ nguồn | Kiểm tra state và transaction ở cấp phù hợp |
| Dùng log làm oracle duy nhất | Log có thể thiếu hoặc đổi format | Ưu tiên state/contract; dùng log để hỗ trợ |
| Assert thứ tự không được yêu cầu | Tạo false positive khi scheduling thay đổi | Chỉ assert thứ tự có ý nghĩa |
| Một test kiểm tra quá nhiều claim | Khó chẩn đoán failure | Tách test theo mục tiêu và cấp độ |

## 17. Bài tập vận dụng và đáp án tham khảo

### Bài tập 1 — Phân loại bằng chứng

API tạo đơn trả HTTP 201, repository có bản ghi đơn đúng, nhưng không có event OrderCreated.

**Câu hỏi:** Phần nào pass, phần nào fail nếu event là yêu cầu bắt buộc?

**Đáp án gợi ý:** Response claim và state claim có thể pass; side effect claim về event fail. Cần xác định event được yêu cầu ghi vào outbox hay gửi tới broker để chọn observation point và phân loại chính xác.

### Bài tập 2 — Negative side effect

Người dùng không có quyền yêu cầu hoàn tiền. API trả 403 nhưng Payment Gateway vẫn nhận request refund.

**Câu hỏi:** Assertion nào bị thiếu?

**Đáp án gợi ý:** Ngoài response 403, cần xác minh trạng thái giao dịch không đổi và gateway không được gọi. Nếu có audit/security event theo chính sách, xác minh tác động đó riêng.

### Bài tập 3 — Chọn observation point

Yêu cầu: message được ghi vào outbox cùng transaction với thay đổi đơn.

**Câu hỏi:** Mock publisher có đủ chứng minh không?

**Đáp án gợi ý:** Không. Cần integration test xác minh domain record và outbox record cùng commit/rollback trong database transaction. Mock publisher chỉ có thể kiểm tra logic gọi adapter ở một phạm vi khác.

### Bài tập 4 — Tương tác có ý nghĩa

Test kiểm tra service gọi logger đúng ba lần và mapper nội bộ đúng một lần, trong khi yêu cầu chỉ quy định dữ liệu trả về chính xác.

**Câu hỏi:** Có nên giữ các assertion đó?

**Đáp án gợi ý:** Không, trừ khi logging/mapping call count là yêu cầu hoặc kiểm soát rủi ro cụ thể. Ưu tiên state/output assertions để tránh ràng buộc implementation.

### Bài tập 5 — Callback lặp

Payment provider gửi cùng callback hai lần. Test chỉ xác minh mock handler được gọi hai lần.

**Câu hỏi:** Còn cần quan sát gì?

**Đáp án gợi ý:** Kiểm tra chỉ có một giao dịch logic, đơn chuyển trạng thái đúng một lần và không gửi thông báo thành công trùng nếu chính sách không cho phép. Cần test tích hợp để xác minh transaction/idempotency thực tế.

### Bài tập 6 — Email bất đồng bộ

API trả thành công ngay sau khi ghi notification event. Email tới test inbox sau vài giây.

**Câu hỏi:** Nên xác minh mốc nào ở từng test level?

**Đáp án gợi ý:** Unit/component có thể xác minh event/notification command được tạo; integration test xác minh broker/consumer/provider sandbox; system test có thể polling test inbox trong SLA nếu email delivery là claim. Không kết luận email đã gửi chỉ từ response API.

### Bài tập 7 — State không đổi

Request cập nhật hồ sơ bị từ chối do validation. API trả lỗi đúng nhưng một trường trong database vẫn bị thay đổi.

**Câu hỏi:** Cần bổ sung assertion nào?

**Đáp án gợi ý:** Lưu trạng thái ban đầu của bản ghi theo ID riêng, thực hiện request invalid, rồi đọc lại và xác minh state không đổi. Nếu có audit event về lần từ chối, kiểm tra riêng theo chính sách.

### Bài tập 8 — Đánh giá phạm vi test double

Mock Payment Gateway ghi nhận authorize được gọi đúng amount. Nhóm báo cáo “thanh toán đã được kiểm chứng”.

**Câu hỏi:** Báo cáo này có chính xác không?

**Đáp án gợi ý:** Không. Bằng chứng chỉ cho thấy component gửi lời gọi đúng tới mock. Cần contract/integration test với sandbox hoặc provider được phê duyệt để xác minh giao tiếp thực tế, và state test để xác minh giao dịch được ghi nhận.

## 18. Checklist trước khi chấp nhận assertion

### Claim và oracle

- [ ] Assertion gắn với claim cụ thể.
- [ ] Oracle có nguồn và phiên bản rõ.
- [ ] Tiền điều kiện, dữ liệu và trạng thái ban đầu đã xác định.

### State

- [ ] Kết quả trả về được kiểm tra theo contract.
- [ ] Trạng thái cuối và hậu điều kiện quan trọng được quan sát.
- [ ] Bất biến và trường hợp state không được thay đổi đã được xem xét.

### Side effects

- [ ] Tác động phụ bắt buộc được kiểm tra tại đúng observation point.
- [ ] Tác động phụ không được phép được xác minh là không xảy ra.
- [ ] Transaction, rollback, outbox và cleanup được xem xét khi liên quan.
- [ ] Mốc bất đồng bộ được phân biệt rõ.

### Meaningful interactions

- [ ] Lời gọi collaborator thuộc contract hoặc rủi ro cần bảo vệ.
- [ ] Đối số, số lần và thứ tự chỉ được assert khi có căn cứ.
- [ ] Không kiểm tra chi tiết implementation private không cần thiết.
- [ ] Mock/spy không bị diễn giải thành bằng chứng collaborator thật đã xử lý.

### Độ tin cậy và báo cáo

- [ ] Test data và dependency được cô lập phù hợp.
- [ ] Assertion có thể chẩn đoán khi fail.
- [ ] Log/trace/evidence gắn với test run và build.
- [ ] Test report nêu rõ phần đã xác minh và giới hạn còn lại.

---

## Ghi nhớ

Một test cần chọn đúng bằng chứng cho điều nó muốn chứng minh. **State assertions** kiểm tra kết quả và trạng thái sau hành động; **side-effect assertions** kiểm tra tác động như lưu dữ liệu, phát event, gửi thông báo hoặc ghi audit; **interaction assertions** kiểm tra giao tiếp có ý nghĩa với collaborator như đối số, số lần, thứ tự và điều kiện không gọi. Hãy bắt đầu từ claim và oracle, chọn observation point phù hợp, xác minh cả điều phải xảy ra lẫn điều không được xảy ra. Với xử lý bất đồng bộ, retry và idempotency, phân biệt rõ lời gọi, message được nhận và tác động cuối cùng. Tránh kiểm tra chi tiết nội bộ không thuộc contract, đồng thời không diễn giải test double vượt phạm vi. **Assertion tốt tạo bằng chứng đúng mức cho yêu cầu và rủi ro cần bảo vệ.**
