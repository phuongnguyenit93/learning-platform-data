# Khi nào số lần gọi, thứ tự gọi hoặc tham số là yêu cầu

## Mục tiêu và phạm vi

Khi kiểm thử một thành phần có tương tác với hệ thống bên ngoài hoặc collaborator khác, kết quả cuối cùng đôi khi chưa đủ để chứng minh hành vi đúng. Một thao tác có thể trả về thành công nhưng đã gửi hai lệnh thu tiền, phát sự kiện sai thứ tự, gọi dịch vụ ngoài với sai tenant hoặc gửi dữ liệu nhạy cảm vào log. Trong các trường hợp đó, số lần gọi, thứ tự gọi hoặc tham số truyền qua ranh giới là một phần của hợp đồng cần kiểm tra.

Tuy nhiên, không phải mọi lời gọi nội bộ đều là yêu cầu. Nếu một hàm được gọi hai lần thay vì một lần nhưng người dùng, dữ liệu và hệ thống tích hợp không quan sát được khác biệt, kiểm tra số lần gọi có thể khóa test vào chi tiết triển khai. Khi nhóm thay đổi cấu trúc code, test sẽ hỏng dù hành vi sản phẩm vẫn đúng. Kiểm thử tương tác (interaction testing) cần tập trung vào các tương tác có ý nghĩa ở ranh giới: lời gọi API, lệnh thanh toán, thông điệp gửi đến queue, truy vấn có ràng buộc hiệu năng, sự kiện phát ra hoặc lời gọi collaborator được hợp đồng quy định.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào cách quyết định khi nào số lần gọi, thứ tự gọi và tham số là yêu cầu có thể kiểm thử; cách dùng test double để quan sát tương tác; và cách xác minh mà không phụ thuộc quá mức vào cấu trúc nội bộ. Cần bắt đầu từ requirement, API contract, protocol, SLA, chính sách bảo mật hoặc quyết định nghiệp vụ. Nếu nguồn chỉ quy định kết quả mà không quy định cách thực hiện, không tự thêm kỳ vọng về số lần gọi hoặc thứ tự nội bộ.

Sau bài học, người học có thể:

- Phân biệt kiểm thử trạng thái/kết quả với kiểm thử tương tác.
- Xác định lời gọi nào đi qua ranh giới có ý nghĩa nghiệp vụ hoặc kỹ thuật.
- Phân biệt số lần gọi chính xác, tối thiểu, tối đa, không được gọi và số lần theo từng phần tử.
- Xác định rõ một lần thử, một request, một lần giao nhận và một giao dịch nghiệp vụ.
- Kiểm tra thứ tự gọi theo chuỗi bắt buộc hoặc quan hệ trước–sau một phần.
- Kiểm tra thứ tự sự kiện bất đồng bộ mà không giả định thứ tự không được bảo đảm.
- Xác minh tham số chính xác, tham số tương đương và các trường cần bỏ qua.
- Chọn stub, fake, spy hoặc mock phù hợp với mục tiêu.
- Thiết kế test cho retry, idempotency, batching, timeout và xử lý lỗi.
- Tránh kiểm tra các lời gọi nội bộ không thuộc hợp đồng.
- Xử lý test bất đồng bộ và tránh assertion dựa trên thời gian chờ tùy tiện.
- Ghi rõ nguồn yêu cầu, bằng chứng tương tác và phạm vi xác minh.

## 1. Kiểm thử tương tác tại ranh giới

### 1.1. Ranh giới là gì?

Ranh giới (boundary) là nơi một thành phần trao đổi dữ liệu, lệnh hoặc sự kiện với thành phần khác. Ranh giới có thể là:

- HTTP API hoặc RPC giữa hai dịch vụ.
- Adapter gọi cổng thanh toán.
- Repository truy cập database.
- Publisher gửi message vào broker.
- Client gọi dịch vụ email hoặc SMS.
- Bộ chuyển đổi đọc/ghi file hoặc object storage.
- Hàng đợi công việc giữa các worker.
- Interface giữa domain service và hệ thống nhận dạng.

Ranh giới không nhất thiết là một process hoặc máy chủ riêng. Một interface nội bộ cũng có thể là ranh giới kiểm thử nếu đó là hợp đồng ổn định mà nhiều thành phần phụ thuộc.

### 1.2. State testing và interaction testing

State testing kiểm tra trạng thái hoặc kết quả quan sát được sau thao tác:

- Đơn hàng chuyển từ PENDING sang PAID.
- Số dư giảm đúng số tiền.
- Bản ghi được lưu với trạng thái hợp lệ.
- API trả mã phản hồi theo contract.

Interaction testing kiểm tra một thành phần đã trao đổi với collaborator như thế nào:

- Cổng thanh toán nhận đúng số tiền và tiền tệ.
- Publisher phát một event sau khi transaction commit.
- Dịch vụ vận chuyển chỉ được gọi khi địa chỉ hợp lệ.
- Repository không thực hiện truy vấn lặp cho từng item.
- Retry dùng cùng idempotency key.

Hai cách kiểm thử bổ sung cho nhau. Một test có thể kiểm tra cả trạng thái và tương tác nếu cả hai đều là yêu cầu. Không cần xác minh mọi lời gọi nội bộ khi state/output đã đủ chứng minh hành vi.

### 1.3. Ví dụ một thao tác thanh toán

Một use case thanh toán có thể:

1. Xác thực request.
2. Kiểm tra đơn hàng.
3. Tạo yêu cầu thanh toán qua adapter.
4. Nhận kết quả từ nhà cung cấp.
5. Cập nhật trạng thái đơn.
6. Phát sự kiện PaymentSucceeded.

Các yêu cầu có thể kiểm thử:

- Đơn không hợp lệ: không gọi cổng thanh toán.
- Đơn hợp lệ: gửi đúng số tiền và tiền tệ.
- Một thao tác thanh toán không tạo hai giao dịch thu tiền.
- Sự kiện thành công chỉ được phát sau khi trạng thái được lưu.
- Nếu nhà cung cấp timeout, xử lý theo chính sách retry đã phê duyệt.

Một test chỉ kiểm tra response 200 có thể bỏ sót việc thu tiền hai lần. Ngược lại, một test xác minh hàm nội bộ validateOrder được gọi đúng một lần có thể không mang giá trị nếu hợp đồng không yêu cầu điều đó.

## 2. Khi nào tương tác trở thành yêu cầu?

Số lần gọi, thứ tự và tham số là yêu cầu khi chúng ảnh hưởng đến hành vi được cam kết, tính đúng đắn, an toàn, chi phí hoặc khả năng tương tác giữa các thành phần.

### 2.1. Tương tác có tác động nghiệp vụ

Cần kiểm tra khi một lời gọi tạo side effect:

- Thu tiền hoặc hoàn tiền.
- Gửi thông báo đến khách hàng.
- Tạo đơn giao hàng.
- Cấp hoặc thu hồi quyền.
- Ghi nhận giao dịch.
- Phát event làm hệ thống khác thay đổi trạng thái.

Ví dụ, một request tạo đơn chỉ được tạo một yêu cầu thu tiền cho cùng một lần xử lý nghiệp vụ. Đây là kỳ vọng về side effect và idempotency, không chỉ là chi tiết mock.

### 2.2. Tương tác có tác động bảo mật

Cần kiểm tra khi tham số hoặc thứ tự ảnh hưởng đến quyền và dữ liệu:

- Gửi đúng tenant hoặc organization ID.
- Dùng đúng principal và scope.
- Không gọi dịch vụ nhạy cảm trước khi xác thực/ủy quyền.
- Không gửi password, access token hoặc dữ liệu bí mật vào log.
- Không cho phép caller thay thế user ID được tin cậy bằng giá trị từ request.
- Gửi đúng audience hoặc resource khi tạo token.

Ví dụ, user thuộc tenant A không được khiến adapter truy vấn tài nguyên tenant B. Chỉ kiểm tra response 403 có thể chưa đủ nếu hệ thống vẫn gọi repository với tenant sai rồi mới từ chối.

### 2.3. Tương tác có tác động giao thức hoặc hợp đồng tích hợp

Cần kiểm tra khi bên nhận yêu cầu:

- Thứ tự bước trong protocol.
- Header bắt buộc.
- Idempotency key.
- Correlation ID.
- Signature hoặc timestamp.
- Một message chỉ được gửi sau commit.
- Request tiếp theo phụ thuộc token hoặc handle trả về từ request trước.

Đây là hành vi mà đối tác tích hợp có thể quan sát và phụ thuộc.

### 2.4. Tương tác có tác động hiệu năng hoặc chi phí

Một số hợp đồng có giới hạn hoặc mục tiêu về số lần gọi:

- Tối đa một query cho một batch.
- Không gọi dịch vụ ngoài trong vòng lặp.
- Cache hit không truy cập nguồn dữ liệu.
- Một request không tạo N+1 query.
- Số lần gọi nhà cung cấp không vượt quota.
- Không retry quá số lần quy định.

Nếu requirement chỉ nói “phản hồi trong 200 ms” thì số lần query có thể là một cách chẩn đoán, chưa chắc là hợp đồng. Nếu requirement nói “tối đa hai truy vấn cho mỗi batch 100 bản ghi”, số lượng truy vấn là tiêu chí trực tiếp.

### 2.5. Tương tác có tác động tính nhất quán và thứ tự

Cần kiểm tra khi thứ tự quyết định kết quả:

- Lưu trạng thái trước khi phát sự kiện.
- Ghi audit record cùng transaction với thay đổi nghiệp vụ.
- Xác thực trước khi gọi dịch vụ bên ngoài.
- Tạo reservation trước khi xác nhận giao hàng.
- Xác nhận commit trước khi gửi message theo transactional outbox.
- Không gửi thông báo thành công trước khi giao dịch hoàn tất.

Nếu thứ tự chỉ là thứ tự các lời gọi private method và không ảnh hưởng observable behavior, không nên khóa test vào thứ tự đó.

### 2.6. Bảng quyết định

| Câu hỏi | Nếu có | Hướng kiểm thử |
|---|---|---|
| Lời gọi tạo side effect không thể tự hoàn tác? | Có | Xác minh số lần và idempotency |
| Bên nhận phụ thuộc thứ tự? | Có | Xác minh thứ tự hoặc quan hệ trước–sau |
| Tham số ảnh hưởng tenant, quyền, tiền hoặc định danh? | Có | Xác minh tham số và nguồn dữ liệu |
| Có giới hạn quota, retry hoặc chi phí? | Có | Xác minh count/bound |
| Requirement chỉ mô tả kết quả cuối? | Có | Ưu tiên state/output; chỉ kiểm tra tương tác cần thiết |
| Lời gọi chỉ là chi tiết triển khai? | Có | Tránh mock/verify lời gọi đó |

## 3. Xác định chính xác điều đang được đếm

Một lỗi phổ biến là viết “chỉ gọi một lần” mà không định nghĩa một lần là gì. Với hệ thống phân tán, một thao tác người dùng có thể tạo nhiều request, retry hoặc delivery.

### 3.1. Các đơn vị đếm khác nhau

Cần phân biệt:

- **User action:** thao tác người dùng.
- **Application command:** lệnh nghiệp vụ trong ứng dụng.
- **Adapter invocation:** lần gọi từ ứng dụng đến adapter.
- **Network request:** request thực sự gửi qua mạng.
- **Provider attempt:** lần nhà cung cấp nhận hoặc xử lý request.
- **Business transaction:** giao dịch nghiệp vụ có định danh.
- **Message publication:** lần publisher gửi message.
- **Message delivery:** lần broker giao message cho consumer.
- **Consumer processing:** lần consumer xử lý message.

Một lần gọi adapter có thể được thư viện HTTP retry thành nhiều network request. Một message được publish một lần có thể được broker giao nhiều lần. Test phải đo đúng tầng mà requirement nói đến.

### 3.2. Exactly once, at least once, at most once

Ba cụm này không tương đương:

- **Exactly once:** đúng một lần trong phạm vi và định nghĩa đã nêu.
- **At least once:** một hoặc nhiều lần; hệ thống phải xử lý duplicate an toàn.
- **At most once:** không quá một lần; có thể không xảy ra.
- **Zero times:** không được gọi trong điều kiện cụ thể.
- **Bounded count:** số lần nằm trong giới hạn.
- **Per item:** số lần tính trên từng phần tử hoặc từng nhóm.

Trong hệ thống phân tán, “exactly once” cần làm rõ là exactly-once effect, exactly-once processing hay exactly-once delivery. Delivery đúng một lần thường khó bảo đảm khi có retry và lỗi mạng. Nhiều hệ thống thực tế dùng at-least-once delivery kết hợp idempotent processing để tạo hiệu ứng nghiệp vụ chỉ một lần.

### 3.3. Đếm theo phạm vi

Ví dụ “mỗi order chỉ tạo một payment intent” cần xác định:

- Trong một HTTP request?
- Trong một lần thực hiện use case?
- Trong toàn bộ vòng đời order?
- Với cùng idempotency key?
- Khi request được gửi lại sau timeout?
- Khi người dùng chủ động thanh toán lại sau khi giao dịch thất bại?

Nếu không xác định phạm vi, hai test có thể đếm khác nhau và đưa ra kết luận trái ngược.

### 3.4. Ví dụ phân biệt count

Giả sử client gửi một request, ứng dụng gọi adapter một lần, HTTP client retry hai lần và nhà cung cấp ghi nhận một giao dịch do idempotency key.

| Tầng | Số lần |
|---|---:|
| User action | 1 |
| Adapter invocation | 1 |
| Network request | 3 |
| Business payment effect | 1 |

Nếu requirement giới hạn network request tối đa hai lần, hành vi trên fail. Nếu requirement chỉ yêu cầu một payment effect, kết quả có thể pass. Không dùng mock adapter để tuyên bố network call đúng một lần nếu test không quan sát được tầng HTTP.

## 4. Kiểm thử số lần gọi

### 4.1. Không được gọi (zero calls)

Một kỳ vọng zero calls thường quan trọng trong các nhánh bị từ chối hoặc không cần side effect:

- Request thiếu quyền: không gọi service đọc dữ liệu nhạy cảm.
- Đơn đã hủy: không gọi cổng thu tiền.
- Dữ liệu sai định dạng: không gửi sang downstream.
- Cache hit: không gọi nguồn dữ liệu nếu contract cam kết cache hit không truy cập nguồn.
- Validation fail: không tạo message hoặc audit side effect thuộc bước thành công.

Ví dụ:

~~~python
def test_invalid_order_does_not_charge():
    gateway = Mock()
    service = OrderService(gateway)

    result = service.pay(order_with_invalid_total())

    assert result.error == "INVALID_ORDER"
    gateway.charge.assert_not_called()
~~~

Kỳ vọng này có giá trị nếu requirement quy định không được thu tiền khi đơn không hợp lệ. Nếu implementation hợp lệ được phép gọi một dịch vụ kiểm tra fraud trước validation, không nên dùng “không gọi bất kỳ collaborator nào” làm assertion quá rộng.

### 4.2. Gọi đúng một lần (exactly one invocation)

Dùng khi hợp đồng yêu cầu một thao tác cụ thể đúng một lần trong phạm vi rõ ràng:

- Một lệnh capture cho một payment command.
- Một event PaymentSucceeded cho một lần chuyển trạng thái thành công.
- Một lần ghi audit record cho một thay đổi được chấp nhận.
- Một lần gửi request tới dịch vụ xác minh theo protocol.

~~~python
def test_successful_payment_creates_one_capture():
    gateway = Mock()
    gateway.capture.return_value = approved()
    service = PaymentService(gateway)

    service.capture(command_id="CMD-1", amount=50000)

    gateway.capture.assert_called_once()
~~~

Nếu chỉ muốn xác minh một lần gọi adapter trong một lần chạy, assert_called_once là đủ. Nếu requirement nói một payment effect trong nhiều request lặp, cần integration test hoặc test idempotency ở tầng lưu trữ; mock count trong một instance không chứng minh được điều đó.

### 4.3. Gọi tối đa N lần

Dùng khi có giới hạn:

- Tối đa ba lần thử gồm lần đầu và hai retry.
- Tối đa một lần gọi fallback.
- Tối đa một query theo mỗi batch.
- Tối đa năm lần polling trong một cửa sổ thời gian.

Cần ghi rõ N tính cả lần đầu hay chỉ số lần retry. Ví dụ maxAttempts = 3 thường có nghĩa tổng số attempt tối đa là ba, nhưng phải theo hợp đồng thực tế.

### 4.4. Gọi ít nhất một lần

Dùng khi yêu cầu là một hành động phải được phát sinh nhưng có thể có retry hoặc giao nhận lặp:

- Event được publish sau commit.
- Notification được enqueue.
- Audit record được tạo.
- Consumer cuối cùng xử lý message.

Nếu at-least-once là yêu cầu, test nên kiểm tra có ít nhất một lần phát sinh và hệ thống chịu được duplicate. Không yêu cầu đúng một lần nếu kiến trúc cho phép retry.

### 4.5. Gọi theo từng phần tử hoặc batch

Một test có thể xác minh:

- Một request cho mỗi batch.
- Một lần kiểm tra quyền cho mỗi tài nguyên.
- Không gọi repository riêng cho từng item nếu có bulk API.
- Một event cho mỗi order được xác nhận.
- Không gửi message cho item bị loại.

Phải định nghĩa cách đếm khi batch rỗng, batch bị chia do giới hạn kích thước hoặc có phần tử lỗi. Có thể có yêu cầu ceil(N / batchSize) thay vì một số cố định.

### 4.6. Số lần gọi không phải luôn là số lần có hiệu ứng

Một adapter có thể được gọi nhiều lần nhưng idempotency bảo đảm chỉ một hiệu ứng. Ngược lại, một lời gọi có thể tạo nhiều side effect ở phía provider. Chọn tầng quan sát phù hợp với yêu cầu.

## 5. Kiểm thử thứ tự gọi

### 5.1. Thứ tự toàn phần

Thứ tự toàn phần (total order) yêu cầu mọi thao tác nằm trong một chuỗi:

~~~text
authenticate
    -> authorize
        -> reserve_inventory
            -> charge_payment
                -> confirm_order
~~~

Test có thể xác minh thứ tự chính xác nếu contract yêu cầu tất cả bước theo chuỗi này. Nhưng nhiều quy trình chỉ yêu cầu một số quan hệ trước–sau, không yêu cầu thứ tự giữa mọi cặp thao tác.

### 5.2. Thứ tự một phần (partial order)

Ví dụ:

- Xác thực phải hoàn tất trước khi truy cập dữ liệu.
- Reservation phải thành công trước khi capture payment.
- Ghi order và ghi outbox phải cùng transaction.
- Gửi email và cập nhật analytics có thể chạy song song sau commit.

Quan hệ bắt buộc:

~~~text
authenticate < read_sensitive_data
reserve_inventory < capture_payment
commit_order_and_outbox < publish_event
~~~

Không cần áp đặt email phải gửi trước analytics nếu contract không quy định. Test quá chặt có thể fail khi implementation chuyển sang xử lý song song dù hành vi vẫn đúng.

### 5.3. Ghi lại interaction trace

Có thể dùng spy hoặc fake để ghi trace:

~~~python
trace = []

inventory.reserve = Spy(trace, "reserve")
gateway.capture = Spy(trace, "capture")
publisher.publish = Spy(trace, "publish")

service.place_order(command)

assert trace.index("reserve") < trace.index("capture")
assert trace.index("capture") < trace.index("publish")
~~~

Đây là pseudo-code minh họa. Với các lời gọi bất đồng bộ, trace cần có correlation ID hoặc sequence marker để tránh nhầm thứ tự giữa các request đồng thời.

### 5.4. Kiểm tra thứ tự bắt buộc, không kiểm tra thứ tự tình cờ

Nếu yêu cầu chỉ nói reserve phải trước capture, hãy xác minh quan hệ đó. Không nhất thiết assert toàn bộ trace bằng một danh sách chính xác nếu còn các lời gọi phụ hợp lệ.

Ví dụ không nên bắt buộc:

~~~text
[validate, load_config, reserve, write_metric, capture, log, publish]
~~~

nếu thứ tự load_config, write_metric và log không phải yêu cầu. Nên kiểm tra các quan hệ có ý nghĩa:

~~~text
validate before reserve
reserve before capture
commit before publish
~~~

### 5.5. Thứ tự và giao dịch

Với database và event publishing, cần chú ý ranh giới commit:

- Publish trước commit có thể khiến consumer đọc dữ liệu chưa tồn tại.
- Commit thành công nhưng publish thất bại có thể làm mất event.
- Ghi database và publish độc lập có thể tạo trạng thái lệch.

Nếu hệ thống dùng transactional outbox, yêu cầu có thể là ghi business record và outbox record trong cùng transaction; publisher đọc outbox sau đó. Test cần kiểm tra atomicity ở database và khả năng publish lại, thay vì chỉ verify một lời gọi publish ngay trong use case.

### 5.6. Thứ tự trong hệ thống bất đồng bộ

Một lời gọi enqueue không có nghĩa consumer đã xử lý xong. Phải tách:

- Lệnh gửi message.
- Broker xác nhận nhận message.
- Broker giao message.
- Consumer bắt đầu xử lý.
- Consumer commit kết quả.
- Ack message.

Nếu contract chỉ bảo đảm FIFO trong một partition, không áp dụng kỳ vọng FIFO toàn cục cho nhiều partition. Nếu broker cho phép redelivery, thứ tự giao có thể khác trong một số tình huống lỗi. Test cần phản ánh đúng guarantee của nền tảng.

## 6. Kiểm thử tham số truyền qua ranh giới

### 6.1. Tham số là một phần của hợp đồng

Tham số cần kiểm tra khi sai giá trị có thể làm thay đổi hành vi:

- Amount và currency.
- Resource ID và tenant ID.
- User ID hoặc principal.
- Idempotency key.
- Correlation ID.
- Timeout hoặc deadline.
- Page size và cursor.
- Locale hoặc timezone.
- Scope và audience.
- Retry policy.
- Version hoặc content type.

Không chỉ kiểm tra method được gọi. Một lời gọi đúng số lần nhưng gửi sai amount hoặc tenant vẫn là lỗi nghiêm trọng.

### 6.2. Exact argument matching

Dùng so sánh chính xác khi contract yêu cầu giá trị cụ thể:

- Amount theo đơn vị nhỏ nhất.
- Currency code.
- Order ID.
- HTTP method và path.
- Event type.
- Tenant ID.
- Idempotency key.
- Page size tối đa.

Ví dụ:

~~~python
gateway.capture.assert_called_once_with(
    payment_id="PAY-100",
    amount_minor=125000,
    currency="VND",
    idempotency_key="ORDER-42-CAPTURE"
)
~~~

Không dùng số thực binary cho tiền nếu contract dùng decimal hoặc minor unit. Kiểm tra kiểu, scale và rounding theo quy tắc.

### 6.3. Semantic matching

Một số tham số có thể khác biểu diễn nhưng tương đương về ngữ nghĩa:

- Timestamp có offset khác nhau nhưng cùng instant.
- Header không phân biệt hoa/thường theo HTTP semantics.
- Query parameter có thứ tự khác nhau nếu API coi chúng là tập.
- JSON object key order khác nhau.
- Bộ lọc tương đương sau chuẩn hóa.

Dùng matcher theo semantics của contract thay vì exact equality. Nhưng phải giữ chính xác các trường có ý nghĩa như duplicate, thứ tự hoặc multiplicity.

### 6.4. Partial matching

Khi một request chứa trường volatile như timestamp, trace ID hoặc generated UUID, test có thể chỉ xác minh các trường thuộc hợp đồng:

~~~python
request = gateway.capture.call_args.kwargs

assert request["amount_minor"] == 125000
assert request["currency"] == "VND"
assert request["tenant_id"] == "TENANT-A"
assert request["idempotency_key"] == "ORDER-42-CAPTURE"
assert request["correlation_id"] is not None
~~~

Không so sánh toàn bộ object nếu một số trường được phép thay đổi và không thuộc mục tiêu. Ngược lại, đừng bỏ qua trường tenant, currency hoặc security context chỉ vì chúng làm test phức tạp.

### 6.5. Tham số không được phép xuất hiện

Một số kỳ vọng là negative assertions:

- Không gửi password trong query string.
- Không log access token.
- Không truyền tenant ID do client tự khai báo nếu server phải lấy từ principal.
- Không gửi card security code vào hệ thống lưu trữ.
- Không đưa dữ liệu cá nhân vào event không cần trường đó.

Có thể kiểm tra request, serialized payload và log ở ranh giới tương ứng. Không chỉ verify rằng trường cần thiết có mặt; cần kiểm tra trường cấm không xuất hiện.

### 6.6. Tham số suy ra từ nguồn tin cậy

Nếu tenant_id phải đến từ authenticated principal, test cần tạo tình huống:

- Principal thuộc TENANT-A.
- Request body cố gửi TENANT-B.
- Adapter phải được gọi với TENANT-A hoặc thao tác phải bị từ chối.
- Không được dùng TENANT-B từ payload.

Đây là test truy vết nguồn dữ liệu, không chỉ test equality.

## 7. Test double và cách quan sát tương tác

Test double là đối tượng thay thế collaborator thật trong test. Các loại double khác nhau phục vụ mục tiêu khác nhau.

### 7.1. Dummy

Dummy được truyền vào để thỏa chữ ký nhưng không được sử dụng. Ví dụ một context rỗng cho nhánh không cần gửi notification. Không dùng dummy khi cần xác minh tương tác.

### 7.2. Stub

Stub trả về dữ liệu hoặc lỗi đã định nghĩa:

~~~python
gateway = Stub()
gateway.authorize_result = approved()
~~~

Stub giúp kiểm soát tình huống để kiểm tra logic của component. Nó không nhất thiết ghi nhận số lần gọi hoặc thứ tự.

### 7.3. Fake

Fake là implementation đơn giản nhưng có hành vi thực tế ở mức cần thiết, ví dụ:

- In-memory repository.
- Fake message queue.
- Fake clock.
- Fake payment provider lưu giao dịch trong bộ nhớ.

Fake phù hợp để kiểm tra state và luồng tích hợp trong phạm vi nhỏ. Cần tránh fake khác biệt đáng kể với contract của hệ thống thật.

### 7.4. Spy

Spy ghi nhận lời gọi, tham số và thời điểm:

- Số lần gọi.
- Argument.
- Thứ tự.
- Kết quả trả về.
- Exception.
- Timestamp hoặc sequence.

Spy hữu ích khi cần quan sát tương tác mà vẫn giữ một phần hành vi thật hoặc fake.

### 7.5. Mock

Mock là test double có kỳ vọng tương tác được khai báo trước. Test thất bại nếu tương tác không khớp kỳ vọng.

Ví dụ:

~~~python
gateway.expect_capture(
    times=1,
    amount_minor=125000,
    currency="VND"
)
~~~

Mock phù hợp khi tương tác chính là hành vi cần xác minh. Nếu mock mọi collaborator và mọi lời gọi, test có thể trở thành bản sao của implementation.

### 7.6. Bảng so sánh

| Test double | Hành vi chính | Dùng khi |
|---|---|---|
| Dummy | Chỉ lấp chỗ trống | Collaborator không được dùng |
| Stub | Trả kết quả định trước | Điều khiển nhánh xử lý |
| Fake | Mô phỏng hành vi thực tế đơn giản | Kiểm tra state và luồng |
| Spy | Ghi nhận tương tác | Quan sát count, order, args |
| Mock | Xác minh kỳ vọng tương tác | Call contract là mục tiêu test |

Một framework có thể gọi tên các tính năng khác nhau; điều quan trọng là phân biệt vai trò, không phải tên API.

## 8. Khi nào nên dùng mock expectation?

### 8.1. Tương tác là kết quả cần xác minh

Dùng mock khi yêu cầu nói rõ:

- Phải gọi adapter với tham số xác định.
- Không được gọi khi điều kiện chưa thỏa.
- Không được vượt số lần thử.
- Phải phát event sau một điều kiện.
- Phải gọi collaborator theo protocol.

Ví dụ, nếu request không đủ quyền phải bị từ chối trước khi truy cập dữ liệu nhạy cảm, verify repository.read_sensitive_data không được gọi có ý nghĩa bảo mật.

### 8.2. Khi stub hoặc fake là đủ

Nếu mục tiêu chỉ là kiểm tra logic xử lý kết quả:

- Gateway trả approved → order chuyển PAID.
- Gateway trả declined → order giữ trạng thái chưa thanh toán.
- Repository trả danh sách → service tính kết quả đúng.
- Queue giả lập nhận message → consumer xử lý đúng.

Không cần verify count hoặc order nếu đó không phải tiêu chí.

### 8.3. Không mock mọi thứ

Over-mocking tạo test mong manh:

- Refactor đổi tên hoặc tách hàm làm test fail.
- Thay một adapter bằng adapter khác làm test fail dù contract không đổi.
- Test chỉ xác nhận code gọi đúng những hàm mà chính test đã giả định.
- Không kiểm tra serialization hoặc giao thức thật.
- Không phát hiện mismatch giữa fake và hệ thống thật.

Giữ một số integration/contract test với adapter thật hoặc môi trường giả lập tương thích để xác nhận ranh giới.

### 8.4. Tránh mock private implementation

Không nên verify:

- Private method được gọi đúng một lần.
- Helper A chạy trước helper B nếu không có hợp đồng.
- Một biến nội bộ được đọc đúng số lần.
- Logger được gọi đúng vị trí khi log không phải yêu cầu.
- Cấu trúc object tạm thời.

Ngoại lệ có thể tồn tại khi performance hoặc side effect nội bộ đã trở thành requirement rõ ràng. Khi đó nên mô tả requirement ở mức hành vi và chọn điểm quan sát ổn định.

## 9. Ví dụ: thanh toán, retry và idempotency

### 9.1. Requirement minh họa

Giả sử hợp đồng đã được phê duyệt:

- Request hợp lệ tạo một payment command.
- Tối đa ba network attempts gồm lần đầu và hai retry.
- Mỗi attempt dùng cùng idempotency key.
- Retry chỉ áp dụng cho timeout và lỗi tạm thời được phân loại.
- Lỗi từ chối thanh toán không được retry.
- Một payment command không tạo quá một hiệu ứng thu tiền.
- Nếu kết quả không xác định, trạng thái được giữ ở PENDING_RECONCILIATION theo chính sách.

Đây là ví dụ giả định; số lần và phân loại lỗi phải lấy từ hợp đồng thật của hệ thống.

### 9.2. Ma trận kỳ vọng tương tác

| Tình huống | Số attempt | Tham số | Kết quả |
|---|---:|---|---|
| Thành công lần đầu | 1 | Key K, amount A | PAID |
| Timeout rồi thành công | 2 | Cùng key K và amount A | PAID, một hiệu ứng thu tiền |
| Timeout cả ba lần | 3 | Cùng key K | Theo quy tắc reconciliation |
| Bị decline | 1 | Key K | Không retry |
| Request lặp cùng command | Theo idempotency contract | Cùng key K | Không tạo hiệu ứng thu tiền thứ hai |
| Lệnh mới hợp lệ | Một command/key mới | Key khác | Xử lý như giao dịch mới |

### 9.3. Test số lần và thứ tự

~~~python
def test_retry_uses_same_key_and_stops_at_limit():
    gateway = Mock()
    gateway.charge.side_effect = [
        TimeoutError(),
        TimeoutError(),
        approved()
    ]

    service = PaymentService(gateway, max_attempts=3)
    result = service.pay(command(key="K-1", amount=50000))

    assert result.status == "PAID"
    assert gateway.charge.call_count == 3

    keys = [
        call.kwargs["idempotency_key"]
        for call in gateway.charge.call_args_list
    ]
    assert keys == ["K-1", "K-1", "K-1"]
~~~

Test này xác minh số lần adapter invocation và tham số key tại tầng service. Nó chưa chứng minh network attempts thật bằng ba nếu HTTP client có retry riêng. Cần test adapter hoặc transport riêng cho tầng đó.

### 9.4. Test không retry lỗi nghiệp vụ

~~~python
def test_declined_payment_is_not_retried():
    gateway = Mock()
    gateway.charge.return_value = declined()

    service = PaymentService(gateway, max_attempts=3)
    result = service.pay(command(key="K-2", amount=50000))

    assert result.status == "DECLINED"
    gateway.charge.assert_called_once()
~~~

Nếu decline là lỗi nghiệp vụ không retry theo policy, số lần gọi một lần là yêu cầu. Nếu nhà cung cấp có mã decline tạm thời riêng được phép retry, cần phân loại theo error code thay vì coi mọi decline giống nhau.

### 9.5. Idempotency cần kiểm tra ở đâu?

Mock count trong một lần chạy không chứng minh idempotency xuyên request, restart hoặc nhiều worker. Cần integration test với persistence/fake provider hoặc provider sandbox để kiểm tra:

- Cùng key và cùng payload trả cùng kết quả theo contract.
- Cùng key nhưng payload khác được xử lý theo quy tắc từ chối.
- Hai request đồng thời không tạo hai hiệu ứng.
- Retry sau timeout không tạo capture trùng.
- Key hết hạn hoặc phạm vi key được áp dụng đúng.

## 10. Ví dụ: xác thực và quyền trước lời gọi nhạy cảm

Giả sử API đọc hồ sơ tài chính chỉ cho phép user có scope finance:read trong đúng tenant.

### 10.1. Các yêu cầu

- Không có token hợp lệ: không truy cập repository.
- Token hợp lệ nhưng thiếu scope: không truy cập repository.
- Tenant trong principal là A: repository chỉ được truy vấn tenant A.
- Request body gửi tenant B không được ghi đè tenant từ principal.

### 10.2. Test zero-call và argument

~~~python
def test_missing_scope_does_not_read_financial_data():
    repo = Mock()
    service = FinancialProfileService(repo)

    result = service.get_profile(
        principal=user(tenant="A", scopes=[]),
        profile_id="P-1"
    )

    assert result.status == "FORBIDDEN"
    repo.read_for_tenant.assert_not_called()


def test_repository_uses_trusted_tenant():
    repo = Mock()
    repo.read_for_tenant.return_value = profile()
    service = FinancialProfileService(repo)

    service.get_profile(
        principal=user(tenant="A", scopes=["finance:read"]),
        profile_id="P-1",
        requested_tenant="B"
    )

    repo.read_for_tenant.assert_called_once_with("A", "P-1")
~~~

Test thứ nhất kiểm tra thứ tự logic ở ranh giới bằng zero-call. Test thứ hai kiểm tra nguồn của tenant ID. Cần integration test bổ sung để xác minh middleware xác thực và mapping token thực tế.

## 11. Ví dụ: batch và số lượng truy vấn

Giả sử một API lấy chi tiết của 100 sản phẩm. Requirement hiệu năng quy định repository hỗ trợ bulk lookup và một batch tối đa 100 ID được xử lý bằng một query.

### 11.1. Kỳ vọng

- Batch 100 ID: một bulk query.
- Batch rỗng: không query.
- Batch 101 ID: chia theo quy tắc, ví dụ hai query nếu chunk size là 100.
- ID trùng: giữ hoặc loại theo contract.
- Một ID không tồn tại: phản hồi phần tử thiếu theo contract mà không làm mất các phần tử khác.

### 11.2. Test count

~~~python
def test_empty_batch_does_not_query_repository():
    repo = Mock()
    service = ProductService(repo)

    result = service.get_many([])

    assert result == []
    repo.fetch_many.assert_not_called()


def test_batch_of_100_uses_one_bulk_query():
    repo = Mock()
    repo.fetch_many.return_value = products(100)
    service = ProductService(repo, chunk_size=100)

    service.get_many(list_of_100_ids())

    repo.fetch_many.assert_called_once()
~~~

Nếu requirement chỉ đặt mục tiêu latency mà không quy định query count, count có thể là diagnostic assertion trong test hiệu năng, không nhất thiết là acceptance criterion. Khi query count được cam kết, ghi rõ tầng repository và cách đếm.

## 12. Kiểm thử lời gọi bất đồng bộ

### 12.1. Gọi hàm async không đồng nghĩa thao tác đã hoàn tất

Với API bất đồng bộ, test cần await hoặc đồng bộ hóa qua tín hiệu rõ ràng. Chỉ verify method được gọi có thể không chứng minh coroutine đã chạy hoặc side effect đã hoàn tất.

~~~python
async def test_event_is_published_after_commit():
    store = FakeTransactionalStore()
    publisher = SpyPublisher()
    service = OrderService(store, publisher)

    await service.confirm(order_id="O-1")

    assert store.order_is_committed("O-1")
    assert publisher.events == [OrderConfirmed("O-1")]
~~~

Ví dụ này kiểm tra trạng thái commit và event sau khi use case hoàn tất. Nếu publisher chạy background, cần đợi acknowledgement hoặc condition có timeout theo contract.

### 12.2. Không dùng sleep cố định làm đồng bộ

Test kiểu sleep(1) rồi kiểm tra message có thể flaky:

- Máy nhanh thì lãng phí thời gian.
- Máy chậm thì vẫn fail.
- Không biết consumer đã xử lý xong chưa.
- Lỗi thật bị che bởi timing.

Ưu tiên:

- Await future/task.
- Event hoặc latch.
- Polling có deadline và điều kiện dừng rõ.
- Broker acknowledgement.
- Test hook hoặc deterministic scheduler.

Timeout là giới hạn an toàn, không phải cơ chế đồng bộ duy nhất.

### 12.3. Thứ tự bất đồng bộ

Khi hai tác vụ được phép chạy song song, không assert thứ tự toàn phần. Kiểm tra:

- Mỗi tác vụ được phát sinh.
- Điều kiện phụ thuộc được thỏa trước tác vụ cần nó.
- Kết quả cuối thỏa invariant.
- Không có duplicate side effect.
- Không có race gây trạng thái sai.

Nếu contract bảo đảm ordering key hoặc FIFO trong partition, test đúng phạm vi key/partition đó.

## 13. Kiểm thử thứ tự và số lần gọi khi có lỗi

### 13.1. Lời gọi thất bại có được tính là một lần?

Thông thường, một attempt được tính khi request được gửi hoặc adapter invocation bắt đầu; nhưng có contract đếm theo lần provider nhận. Cần xác định rõ điểm bắt đầu và kết thúc của attempt.

Ví dụ:

- Validation fail trước khi gửi: không phải network attempt.
- DNS fail trước khi request rời client: có thể không tính là provider attempt.
- Timeout sau khi provider có thể đã xử lý: kết quả không xác định.
- Provider trả 503: một attempt đã xảy ra.
- Retry gửi lại: attempt mới, nhưng có thể cùng business command.

### 13.2. Retry chỉ cho lỗi được phép

Tạo test theo phân loại:

| Lỗi | Retry? | Kỳ vọng |
|---|---|---|
| Validation error | Không | Dừng ngay |
| Authentication error | Theo policy, thường không | Không lặp vô ích |
| Rate limit | Có thể | Tôn trọng Retry-After |
| Timeout | Theo policy | Dùng idempotency key |
| Connection reset | Theo policy | Giới hạn attempt |
| Business decline | Không nếu contract quy định | Trả kết quả decline |
| Server 5xx | Theo policy | Backoff và giới hạn |

Không áp dụng chung một số lần retry cho mọi exception.

### 13.3. Backoff và jitter

Nếu requirement quy định backoff, có thể kiểm tra:

- Delay tăng theo quy tắc.
- Có giới hạn tối đa.
- Có jitter trong khoảng cho phép.
- Không retry trước thời điểm được phép.
- Deadline tổng không bị vượt.

Không so sánh chính xác một thời gian ngẫu nhiên nếu contract chỉ định khoảng. Dùng fake clock hoặc injected scheduler để test mà không chờ thời gian thật.

### 13.4. Timeout và cancellation

Khi timeout hoặc cancellation xảy ra, cần kiểm tra:

- Có gửi cancel đến collaborator nếu contract yêu cầu.
- Không tiếp tục side effect sau khi command đã bị hủy.
- Không retry sau deadline.
- Không báo thành công khi kết quả chưa xác định.
- Trạng thái được lưu ở trạng thái có thể đối soát.

Số lần gọi cancel cũng chỉ là yêu cầu nếu protocol hoặc tài nguyên cần được giải phóng đúng cách.

## 14. Kiểm thử message, event và notification

### 14.1. Event publication

Các kỳ vọng có thể gồm:

- Event chỉ phát sau commit.
- Event có đúng type và schema version.
- Aggregate ID và correlation ID đúng.
- Một transition chỉ tạo một logical event theo contract.
- Không phát event cho thao tác bị từ chối.
- Event có thể được phát lại nhưng consumer xử lý idempotent.

### 14.2. Publish count và delivery count

Không nhầm số lần publisher gọi với số lần broker giao:

- Publisher có thể gọi publish một lần.
- Broker có thể redeliver nhiều lần.
- Consumer có thể nhận cùng message nhiều lần.
- Consumer có thể retry xử lý sau lỗi.

Nếu requirement là một business effect, cần kiểm tra consumer state hoặc idempotency store. Không dùng mock publisher để chứng minh broker delivery exactly once.

### 14.3. Notification

Một thao tác có thể gửi email, SMS hoặc push. Cần xác định:

- Có gửi không?
- Gửi tối đa bao nhiêu lần?
- Khi nào gửi?
- Người nhận lấy từ nguồn nào?
- Nội dung và template version nào?
- Có gửi khi transaction rollback không?
- Retry có tạo thông báo trùng không?

Không kiểm tra thứ tự email và analytics nếu hai tác vụ độc lập và contract không yêu cầu.

## 15. Chọn mức kiểm thử cho interaction contract

### 15.1. Unit test với test double

Phù hợp để xác minh logic điều phối:

- Có gọi đúng port không.
- Có truyền đúng tham số không.
- Có dừng khi nhận lỗi không.
- Có thực hiện retry theo policy không.
- Có tôn trọng thứ tự bắt buộc không.

Unit test nhanh nhưng chỉ chứng minh component tương tác với double như thế nào.

### 15.2. Adapter test

Kiểm tra adapter chuyển lời gọi thành request đúng:

- HTTP method, path, header và body.
- Timeout và retry config.
- Serialization và deserialization.
- Mapping error code.
- Authentication và signature.

Có thể dùng local server giả hoặc protocol test server. Không chỉ mock interface phía trên adapter nếu mục tiêu là xác minh request thực.

### 15.3. Contract test

Contract test xác minh consumer và provider hiểu cùng một giao thức:

- Request fields.
- Response schema.
- Error semantics.
- Versioning.
- Idempotency.
- Ordering hoặc delivery guarantee nếu được cam kết.

Contract test có thể chạy với provider verification hoặc môi trường được quản lý. Một mock tự định nghĩa theo giả định của consumer không đủ chứng minh provider thực hiện contract.

### 15.4. Integration test

Dùng khi cần xác minh tương tác qua nhiều lớp:

- Transaction và outbox.
- Persistence và idempotency.
- Queue và consumer.
- Retry của HTTP client.
- Cấu hình thật của adapter.

Integration test tốn thời gian hơn nhưng phát hiện mismatch giữa các lớp mà mock unit test không thấy.

### 15.5. Bảng chọn mức test

| Mục tiêu | Mức phù hợp |
|---|---|
| Service điều phối gọi port đúng tham số | Unit + mock/spy |
| Adapter tạo đúng HTTP request | Adapter test |
| Provider và consumer thống nhất schema | Contract test |
| Idempotency xuyên nhiều request | Integration test |
| Broker redelivery và consumer effect | Integration/contract test |
| Số query theo batch | Repository/integration hoặc performance test |
| Thứ tự commit và publish | Integration test |

## 16. Tránh over-specification và test mong manh

### 16.1. Kiểm tra điều cần thiết

Một test có thể verify gateway.charge đúng một lần và đúng amount. Không nhất thiết verify mọi helper, mapper và logger bên trong cũng được gọi đúng một lần.

Tập trung vào:

- Hành vi có trong requirement.
- Ranh giới được consumer/provider quan sát.
- Side effect có tác động.
- Tham số ảnh hưởng correctness hoặc security.
- Giới hạn hiệu năng đã được cam kết.

### 16.2. Không assert toàn bộ call trace khi chỉ cần quan hệ

Nếu yêu cầu chỉ là reserve trước capture, kiểm tra quan hệ đó. Tránh bắt buộc các bước không liên quan phải xuất hiện ở đúng vị trí.

### 16.3. Tránh kiểm tra chi tiết volatile

Không so sánh cứng:

- Timestamp hiện tại.
- Random UUID.
- Trace ID.
- Header do proxy thêm.
- Thứ tự map/object không có semantics.
- Thời gian xử lý chính xác khi chỉ có SLA theo ngưỡng.

Có thể inject clock/ID generator hoặc dùng matcher để kiểm tra định dạng, nguồn và quan hệ cần thiết.

### 16.4. Test phải fail vì lý do đúng

Nếu test verify count fail, cần thông báo:

- Expected count.
- Actual count.
- Boundary được quan sát.
- Scope đếm.
- Input và condition.
- Requirement ID.

Tránh lỗi assertion chung chung như “mock called wrong” mà không cho biết hợp đồng nào bị vi phạm.

## 17. Truy vết yêu cầu tương tác

Mỗi expectation cần gắn với nguồn và phạm vi.

### 17.1. Interaction requirement record

| Field | Nội dung |
|---|---|
| Interaction ID | INT-001 |
| Requirement ID | REQ-PAY-04 |
| Boundary | PaymentGateway.capture |
| Trigger | Payment command hợp lệ |
| Count | Một invocation cho mỗi command |
| Order | Sau authorization và reservation |
| Arguments | Amount, currency, key |
| Forbidden interaction | Không capture khi validation fail |
| Observation layer | Service adapter |
| Evidence | Mock trace hoặc adapter request log |
| Status | Approved / Clarify |

### 17.2. Nếu requirement không nói về interaction

Ghi nhận câu hỏi cần làm rõ thay vì tự đặt kỳ vọng:

- Có giới hạn số lần gọi không?
- Retry có tính lần đầu không?
- Có cho phép duplicate delivery không?
- Thứ tự nào bắt buộc?
- Tham số nào phải lấy từ nguồn tin cậy?
- Các trường nào được phép biến đổi?
- Tầng nào là nơi đếm có thẩm quyền?

Nếu chưa có quyết định, có thể test state/output hiện có và đánh dấu interaction requirement là TBD.

### 17.3. Traceability hai chiều

- Requirement → interaction test: mỗi quy tắc có test hoặc lý do chưa test.
- Interaction test → requirement: mỗi mock expectation có nguồn.
- Test failure → boundary trace: biết lời gọi và tham số nào sai.
- Requirement change → impact: biết test count/order/argument cần xem lại.

## 18. Quy trình thiết kế test tương tác

1. **Xác định hành vi:** bắt đầu từ use case và kết quả nghiệp vụ.
2. **Lập danh sách boundary:** API, repository, gateway, queue, notification hoặc collaborator ổn định.
3. **Tìm nguồn yêu cầu:** requirement, protocol, SLA, security policy hoặc provider contract.
4. **Xác định scope đếm:** action, command, invocation, network attempt, delivery hay business effect.
5. **Xác định count:** zero, exactly one, at least once, at most N hoặc per item/batch.
6. **Xác định order:** total order, partial order, FIFO trong phạm vi hoặc không có guarantee.
7. **Xác định arguments:** exact, semantic, partial hoặc forbidden fields.
8. **Chọn test double:** stub, fake, spy hoặc mock theo mục tiêu.
9. **Thiết kế positive và negative cases:** thành công, validation fail, permission fail, timeout, retry và duplicate.
10. **Kiểm tra async:** await, acknowledgement hoặc condition với deadline.
11. **Bổ sung adapter/contract/integration test:** xác minh đúng tầng của guarantee.
12. **Đánh giá độ mong manh:** bỏ expectation không thuộc hợp đồng.
13. **Ghi bằng chứng:** call trace, request, event, state và logs.
14. **Truy vết:** gắn test với requirement và phiên bản contract.
15. **Bảo trì:** xem lại khi policy, retry, provider hoặc architecture thay đổi.

## 19. Mẫu biểu dùng trong thực tế

### 19.1. Mẫu interaction contract

| Field | Nội dung |
|---|---|
| Interaction ID | INT-001 |
| Requirement ID | REQ-001 |
| Source version | Phiên bản requirement/contract |
| Caller | Thành phần gọi |
| Receiver | Boundary/collaborator |
| Trigger | Điều kiện kích hoạt |
| Count rule | 0 / exactly 1 / at least 1 / at most N / per item |
| Count scope | Request / command / batch / business transaction |
| Order rule | Total / partial / FIFO / unordered |
| Required arguments | Các tham số bắt buộc |
| Forbidden arguments | Các tham số không được gửi |
| Comparison | Exact / semantic / partial |
| Failure behavior | Retry / stop / compensate / reconcile |
| Evidence | Trace, request, state hoặc log |

### 19.2. Mẫu test case tương tác

| Field | Nội dung |
|---|---|
| Test ID | TC-INT-001 |
| Requirement ID | REQ-001 |
| Preconditions | Trạng thái và dữ liệu ban đầu |
| Input | Request hoặc command |
| Test double | Mock/Spy/Fake/Stub |
| Expected count | Số lần và scope |
| Expected order | Quan hệ trước–sau |
| Expected arguments | Giá trị hoặc matcher |
| Forbidden calls | Lời gọi không được xảy ra |
| Expected state | Trạng thái sau thao tác |
| Evidence | Interaction trace và output |
| Result | Pass / Fail / Blocked |

### 19.3. Mẫu call trace

| Sequence | Boundary | Operation | Key arguments | Outcome |
|---:|---|---|---|---|
| 1 | AuthService | validate | principal P | Allowed |
| 2 | Inventory | reserve | order O, qty 2 | Reserved |
| 3 | PaymentGateway | capture | amount A, key K | Approved |
| 4 | Outbox | append | PaymentSucceeded | Committed |

Trace là dữ liệu minh họa. Trong hệ thống đồng thời, sequence number cần gắn với trace/correlation ID và không tự khẳng định quan hệ nhân quả nếu chỉ dựa trên timestamp.

### 19.4. Mẫu phân tích sai lệch

| Field | Nội dung |
|---|---|
| Failure ID | INT-FAIL-001 |
| Requirement | REQ-PAY-04 |
| Expected | Tối đa 3 network attempts |
| Actual | 4 network attempts |
| Observation layer | HTTP transport |
| Input/condition | Timeout ở lần đầu và lỗi 503 ở các lần sau |
| Suspected cause | Retry policy ở client và adapter chồng lặp |
| Evidence | Request trace, timestamps, idempotency key |
| Impact | Quota hoặc duplicate risk |
| Decision | Fix / Clarify contract / Invalid test |

### 19.5. Mẫu review mock expectation

| Câu hỏi | Kết quả |
|---|---|
| Expectation có nguồn requirement không? | Yes / No |
| Lời gọi có ở boundary ổn định không? | Yes / No |
| Count scope đã rõ chưa? | Yes / No |
| Order là guarantee hay tình cờ? | Guarantee / Incidental |
| Arguments có trường volatile không? | Yes / No |
| Matcher có bỏ qua trường quan trọng không? | Yes / No |
| Test có kiểm tra state/output cần thiết không? | Yes / No |
| Có adapter/integration test bổ sung không? | Yes / No |

## 20. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Verify mọi lời gọi nội bộ | Test mong manh khi refactor | Chỉ verify contract ở boundary |
| Viết “gọi một lần” mà không định nghĩa tầng | Đếm sai adapter, network hoặc business effect | Ghi count scope |
| Dùng exactly-once delivery cho hệ thống at-least-once | Test fail sai hoặc che duplicate handling | Kiểm tra guarantee thực và idempotency |
| Assert toàn bộ call order | Khóa thứ tự không được yêu cầu | Kiểm tra partial order |
| Bỏ qua tham số tenant hoặc currency | Lỗi bảo mật/nghiệp vụ không bị phát hiện | Xác minh tham số quan trọng |
| Match toàn bộ object có timestamp/UUID | Test flaky | Dùng semantic/partial matcher có chủ đích |
| Bỏ qua trường cấm | Có thể rò rỉ secret hoặc gửi dữ liệu sai | Kiểm tra forbidden fields |
| Dùng mock để chứng minh provider thật | Bỏ sót mismatch giao thức | Bổ sung contract/adapter test |
| Dùng sleep cố định cho async | Test chập chờn và chậm | Await, acknowledgement hoặc condition |
| Coi adapter invocation là network attempt | Không thấy retry ở transport | Đo ở tầng network/client |
| Retry mọi exception | Gọi lặp lỗi nghiệp vụ hoặc auth | Phân loại lỗi theo policy |
| Chỉ verify publish, không kiểm tra commit | Event có thể phát trước dữ liệu | Integration test transaction/outbox |
| Mock mọi collaborator | Test chỉ phản chiếu implementation | Kết hợp fake và integration test |
| Không lưu trace khi fail | Khó biết call nào sai | Lưu interaction trace và scope |

## 21. Checklist trước khi bàn giao

- [ ] Boundary được xác định và ổn định.
- [ ] Có nguồn yêu cầu cho mỗi count/order/argument expectation.
- [ ] Đã phân biệt state/output testing với interaction testing.
- [ ] Đơn vị đếm được định nghĩa rõ.
- [ ] Exactly once, at least once và at most once không bị dùng lẫn.
- [ ] Retry count có làm rõ lần đầu có được tính hay không.
- [ ] Zero-call được kiểm tra ở các nhánh cần ngăn side effect.
- [ ] Thứ tự toàn phần/chỉ một phần được xác định theo contract.
- [ ] Không áp đặt thứ tự giữa các tác vụ độc lập.
- [ ] Tham số quan trọng về tiền, tenant, quyền, ID và idempotency được kiểm tra.
- [ ] Exact, semantic và partial matching được chọn có căn cứ.
- [ ] Trường cấm hoặc dữ liệu nhạy cảm không xuất hiện ở boundary/log.
- [ ] Test double phù hợp với mục tiêu.
- [ ] Không mock private implementation nếu không có yêu cầu.
- [ ] Async test có cơ chế đồng bộ và timeout rõ.
- [ ] Retry, timeout, cancellation và duplicate được kiểm tra.
- [ ] Adapter/contract/integration test quan sát đúng tầng cần xác minh.
- [ ] Test kiểm tra cả trạng thái/kết quả khi cần.
- [ ] Interaction trace đủ để điều tra failure.
- [ ] Mỗi expectation truy vết được đến requirement và phiên bản.
- [ ] Các giả định hoặc điểm chưa rõ được đánh dấu cần xác nhận.

## Kết luận

Số lần gọi, thứ tự gọi và tham số là yêu cầu khi chúng ảnh hưởng đến side effect, bảo mật, giao thức, tính nhất quán, chi phí hoặc giới hạn hiệu năng đã được cam kết. Kiểm thử cần xác định đúng ranh giới và đơn vị quan sát: một lần gọi adapter không đồng nghĩa một network attempt, một lần publish không đồng nghĩa một lần delivery, và một lần delivery không nhất thiết tạo một business effect.

Hãy ghi rõ count scope, quy tắc thứ tự, tham số bắt buộc và trường bị cấm. Dùng mock hoặc spy khi tương tác là mục tiêu, stub hoặc fake khi cần điều khiển kết quả, và bổ sung adapter/contract/integration test để xác minh đúng tầng. Chỉ kiểm tra những tương tác có nguồn yêu cầu; tránh khóa test vào lời gọi nội bộ tình cờ. Nhờ đó, test vừa phát hiện được side effect sai và vi phạm hợp đồng, vừa có thể chịu được refactor không làm thay đổi hành vi sản phẩm.

