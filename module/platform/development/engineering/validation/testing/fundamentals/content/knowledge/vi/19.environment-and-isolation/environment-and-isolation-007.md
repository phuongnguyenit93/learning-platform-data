# Phụ thuộc mạng, dịch vụ ngoài và những điều nằm ngoài quyền kiểm soát

**Chương:** Môi trường và cô lập  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các phụ thuộc mạng và dịch vụ bên ngoài trong một hệ thống cần kiểm thử.
2. Phân biệt phần thuộc quyền kiểm soát của nhóm với phần phụ thuộc nhà cung cấp, hạ tầng hoặc điều kiện mạng.
3. Lựa chọn giữa test double, fake, mock, stub, simulator, sandbox, contract test và kiểm thử tích hợp thật.
4. Thiết kế kiểm thử cho độ trễ, timeout, mất kết nối, DNS, TLS, rate limit, lỗi xác thực và giới hạn quota.
5. Đánh giá cách hệ thống xử lý retry, idempotency, circuit breaker, fallback, timeout và trạng thái không xác định.
6. Kiểm thử callback, webhook, message và tác vụ bất đồng bộ có thể đến trễ, lặp hoặc sai thứ tự.
7. Cô lập dữ liệu, credential và môi trường để test ổn định, an toàn và có thể tái lập.
8. Thu thập log, metric, trace và bằng chứng để phân biệt lỗi sản phẩm với lỗi dependency hoặc môi trường.
9. Trình bày giới hạn của kết quả khi một phần hành trình phụ thuộc dịch vụ ngoài quyền kiểm soát.

## 1. Vì sao phụ thuộc mạng làm kiểm thử khó hơn?

Một ứng dụng có thể chạy đúng trên máy lập trình viên nhưng thất bại khi gọi dịch vụ định danh, cổng thanh toán, email, bản đồ, vận chuyển hoặc API của đối tác. Nguyên nhân có thể nằm trong code của ứng dụng, nhưng cũng có thể đến từ DNS, chứng chỉ TLS, proxy, firewall, mạng không ổn định, quota, cấu hình xác thực hoặc chính dịch vụ bên ngoài.

Ví dụ, người dùng thanh toán đơn hàng. Ứng dụng gửi yêu cầu tới payment gateway. Gateway xử lý giao dịch nhưng response bị mất trên đường truyền. Ứng dụng nhìn thấy timeout và không biết giao dịch đã được thu tiền hay chưa. Nếu gửi một yêu cầu mới mà không có cơ chế idempotency, khách hàng có thể bị thu tiền hai lần. Nếu đánh dấu đơn thất bại ngay lập tức, trạng thái đơn có thể không khớp với trạng thái giao dịch.

Đây là một dạng vấn đề phổ biến của hệ thống phân tán: một thành phần không thể luôn biết chắc điều gì đã xảy ra ở thành phần khác khi kết nối bị gián đoạn.

Kiểm thử cần xem xét cả hành vi của ứng dụng lẫn những điều kiện nằm ngoài quyền kiểm soát trực tiếp của nhóm. Không thể buộc nhà cung cấp bên ngoài luôn phản hồi nhanh, luôn sẵn sàng hoặc luôn trả kết quả theo đúng thời điểm mong muốn. Nhưng có thể kiểm tra cách ứng dụng phát hiện, giới hạn, ghi nhận và phục hồi khi dependency không đáp ứng.

## 2. Xác định ranh giới phụ thuộc

Trước khi thiết kế test, hãy lập danh sách các hệ thống mà hành trình cần gọi hoặc nhận dữ liệu.

### 2.1. Các loại phụ thuộc thường gặp

| Loại phụ thuộc | Ví dụ | Rủi ro kiểm thử |
|---|---|---|
| API của đối tác | Thanh toán, định danh, chấm điểm tín dụng | Schema thay đổi, timeout, quota, lỗi xác thực |
| Dịch vụ nền tảng | Email, SMS, push notification | Giới hạn gửi, delay, bounce, nhà cung cấp gián đoạn |
| Hạ tầng mạng | DNS, proxy, firewall, load balancer | Không phân giải tên, mất kết nối, route sai |
| Dịch vụ dữ liệu | Search, cache, object storage | Độ trễ, dữ liệu cũ, giới hạn dung lượng |
| Dịch vụ bản đồ/vị trí | Geocoding, routing | Quota, dữ liệu địa lý không đầy đủ, latency |
| Dịch vụ định danh | OAuth/OIDC, SSO, identity provider | Token hết hạn, key rotation, issuer không sẵn sàng |
| Message broker | Queue, event streaming | Consumer chậm, message lặp, thứ tự không bảo đảm |
| Nhà vận chuyển | Tạo vận đơn, theo dõi giao hàng | Trạng thái cập nhật trễ, mã vận đơn chưa tồn tại |
| Hệ thống kế thừa | SOAP, file transfer, database bên ngoài | Giao thức cũ, cửa sổ bảo trì, dữ liệu không đồng bộ |
| Thiết bị hoặc phần cứng | Máy in, đầu đọc, thiết bị IoT | Kết nối vật lý, firmware, driver và trạng thái thiết bị |

### 2.2. Vẽ ranh giới hệ thống

Với mỗi phụ thuộc, ghi:

- Chủ sở hữu và nhóm chịu trách nhiệm.
- Giao thức, endpoint và phiên bản hợp đồng.
- Dữ liệu đi và về.
- Cách xác thực và phân quyền.
- Timeout, retry và giới hạn tốc độ.
- Trạng thái lỗi có thể trả về.
- Cơ chế callback hoặc event.
- Môi trường sandbox/test có sẵn.
- Cách quan sát và tra cứu giao dịch.
- Hành vi dự phòng khi dependency không hoạt động.

~~~mermaid
flowchart LR
    U["Người dùng"] --> A["Ứng dụng"]
    A --> DB[("Database nội bộ")]
    A --> P["Payment gateway"]
    A --> I["Identity provider"]
    A --> N["Email provider"]
    P -. "Webhook" .-> A
    I -. "Token / key" .-> A
    N -. "Delivery status" .-> A
~~~

Sơ đồ giúp phân biệt những thành phần nhóm có thể triển khai và quan sát trực tiếp với những hệ thống được vận hành bởi bên khác. Ranh giới này ảnh hưởng tới cách tạo test, cách xử lý failure và phạm vi kết luận.

### 2.3. Ma trận quyền kiểm soát

| Thành phần | Mức kiểm soát thường có | Hướng kiểm thử |
|---|---|---|
| Code của ứng dụng | Cao | Unit, component, integration và E2E |
| Adapter/client gọi bên ngoài | Cao | Unit với test double, contract và integration |
| Cấu hình endpoint/timeout/retry | Cao trong phạm vi quyền triển khai | Kiểm tra cấu hình và hành vi theo môi trường |
| Mạng nội bộ | Một phần | Kiểm tra cấu hình, fault injection và observability |
| Nhà cung cấp bên ngoài | Thấp hoặc không trực tiếp | Sandbox, contract, mô phỏng và kiểm thử thật có giới hạn |
| Mạng Internet công cộng | Không kiểm soát trực tiếp | Kiểm tra khả năng chịu lỗi, timeout, retry và fallback |
| Hành vi người dùng/đối tác | Không kiểm soát hoàn toàn | Xác thực đầu vào, xử lý trạng thái và audit |

Không phải mọi thứ ngoài quyền kiểm soát đều không thể kiểm thử. Có thể kiểm tra hợp đồng, phản ứng và giới hạn của ứng dụng dù không điều khiển được dịch vụ thật.

## 3. Hiểu các kiểu lỗi mạng và dependency

Một test hữu ích cần phân biệt các nguyên nhân khác nhau, vì mỗi loại có cách xử lý riêng.

### 3.1. DNS và định tuyến

- DNS không phân giải được hostname.
- DNS trả địa chỉ cũ hoặc không mong đợi.
- Route hoặc gateway không tới được đích.
- Proxy chặn hoặc chuyển tiếp sai.
- Firewall chặn cổng hoặc địa chỉ.

Expected có thể là ứng dụng trả lỗi phụ thuộc, không treo vô hạn, ghi log có correlation ID và không để lại trạng thái nghiệp vụ sai.

### 3.2. Kết nối và TLS

- Connection refused.
- Connection reset.
- TLS handshake thất bại.
- Chứng chỉ hết hạn, sai hostname hoặc chuỗi tin cậy không hợp lệ.
- Phiên bản giao thức hoặc cipher không tương thích.

Test cần xác minh ứng dụng xử lý lỗi kết nối và cấu hình chứng chỉ đúng. Không nên tắt xác minh chứng chỉ trong test chỉ để kết nối thành công, vì điều đó có thể che giấu lỗi bảo mật.

### 3.3. Độ trễ và timeout

Một dịch vụ có thể phản hồi chậm nhưng cuối cùng vẫn thành công. Timeout ở client có thể xảy ra trước khi biết kết quả ở server.

Cần phân biệt:

- Timeout kết nối: không thiết lập được kết nối.
- Timeout đọc: đã kết nối/gửi request nhưng không nhận được response trong thời hạn.
- Deadline tổng: toàn bộ hành trình vượt thời gian cho phép.
- Timeout xử lý nghiệp vụ: tác vụ nền chưa đạt trạng thái cuối trong SLA.

### 3.4. Lỗi xác thực và phân quyền

- Credential hết hạn hoặc sai.
- Token có audience/issuer không đúng.
- Chữ ký webhook không hợp lệ.
- API key thiếu quyền.
- Secret bị rotate nhưng client vẫn dùng giá trị cũ.

Expected là từ chối đúng cách, không lộ secret và không tiếp tục xử lý nghiệp vụ như thể xác thực thành công.

### 3.5. Rate limit, quota và giới hạn dịch vụ

Nhà cung cấp có thể trả 429, yêu cầu chờ theo Retry-After, giới hạn số request theo phút hoặc giới hạn số giao dịch trong ngày. Test cần xác minh client tôn trọng giới hạn và không tạo retry storm.

### 3.6. Lỗi ứng dụng từ dependency

Một response 4xx hoặc 5xx không phải tất cả đều có cùng ý nghĩa. Ví dụ:

- 400: request không hợp lệ, thường cần sửa dữ liệu.
- 401/403: xác thực hoặc quyền không hợp lệ.
- 404: tài nguyên không tồn tại hoặc endpoint sai.
- 409: xung đột trạng thái hoặc idempotency key.
- 429: giới hạn tốc độ.
- 5xx: lỗi phía server, có thể tạm thời hoặc lâu dài.

Hãy dựa trên contract cụ thể của provider. Không giả định mọi 5xx đều an toàn để retry hoặc mọi 4xx đều có cùng cách hiển thị.

## 4. Chọn cách kiểm thử dependency

Không phải mọi test đều cần gọi nhà cung cấp thật. Chọn cách phù hợp với câu hỏi đang cần trả lời.

### 4.1. Stub

Stub trả về phản hồi định trước cho một lời gọi. Ví dụ, payment adapter nhận phản hồi APPROVED để kiểm tra logic cập nhật trạng thái đơn.

Phù hợp để kiểm tra nhánh xử lý với kết quả đã biết. Stub không chứng minh ứng dụng tương thích với dịch vụ thật.

### 4.2. Mock

Mock mô phỏng dependency và thường cho phép xác minh cách ứng dụng tương tác với nó: phương thức được gọi, tham số, số lần hoặc thứ tự.

Ví dụ, kiểm tra Order Service gửi đúng amount và idempotency key tới Payment Client. Mock chỉ xác minh tương tác trong test; nó không chứng minh gateway thật đã nhận hoặc xử lý giao dịch.

### 4.3. Fake

Fake là một triển khai đơn giản nhưng có hành vi thực dụng, ví dụ repository lưu dữ liệu trong bộ nhớ hoặc message broker giả có hàng đợi nội bộ. Fake hữu ích khi cần test nhiều hành vi mà mock từng lời gọi sẽ quá rườm rà.

Fake vẫn có thể khác hệ thống thật về transaction, concurrency, durability hoặc ordering. Không suy rộng kết quả của fake sang các thuộc tính mà fake không mô phỏng.

### 4.4. Simulator

Simulator mô phỏng hành vi của một hệ thống hoặc thiết bị theo mô hình đã định. Ví dụ, mô phỏng thiết bị IoT gửi telemetry hoặc mô phỏng nhà vận chuyển cập nhật trạng thái vận đơn.

Simulator hữu ích khi thiết bị thật khó tiếp cận hoặc cần tạo tình huống hiếm. Cần ghi rõ mô hình và giới hạn của simulator.

### 4.5. Sandbox

Sandbox là môi trường thử nghiệm do nhà cung cấp hoặc tổ chức cung cấp. Nó thường có endpoint, tài khoản và dữ liệu thử riêng.

Sandbox có thể giúp kiểm tra:

- Cách xác thực và gửi request.
- Schema và mã trạng thái.
- Luồng callback hoặc webhook.
- Một số kịch bản thành công và thất bại.

Sandbox không nhất thiết có cùng tải, dữ liệu, độ trễ, quota hoặc độ sẵn sàng với production. Một giao dịch sandbox PASS chỉ hỗ trợ kết luận trong phạm vi sandbox đã kiểm tra.

### 4.6. Contract test

Contract test xác minh consumer và provider tuân thủ hợp đồng giao tiếp đã thống nhất: endpoint, schema, kiểu dữ liệu, trường bắt buộc, mã lỗi và một số quy tắc tương tác.

Contract test có thể chạy nhanh và giúp phát hiện thay đổi không tương thích trước khi tích hợp toàn bộ hệ thống. Nó không chứng minh mọi luồng nghiệp vụ, hiệu năng hoặc độ sẵn sàng của provider.

### 4.7. Kiểm thử tích hợp thật

Kết nối dịch vụ thật trong môi trường được phép giúp kiểm tra các khía cạnh mà mock hoặc sandbox không thể đại diện. Cần giới hạn phạm vi, dùng tài khoản thử, kiểm soát side effect, quota và cleanup.

Không dùng giao dịch thật, gửi email/SMS tới khách hàng thật hoặc tạo tải lớn lên nhà cung cấp khi chưa có quyền và kế hoạch kiểm soát.

## 5. Chọn chiến lược theo mục tiêu kiểm thử

| Câu hỏi cần trả lời | Cách phù hợp | Giới hạn kết luận |
|---|---|---|
| Logic của ứng dụng xử lý APPROVED/DECLINED đúng không? | Unit/component với stub | Không xác minh giao tiếp thật |
| Client gửi đúng request và xử lý response đúng không? | Mock, stub và contract test | Không chứng minh provider production |
| Schema hai phía có tương thích không? | Contract test | Không chứng minh toàn bộ hành trình |
| Luồng callback trong sandbox hoạt động không? | Sandbox integration | Chỉ trong phạm vi sandbox |
| Ứng dụng xử lý timeout và mất kết nối thế nào? | Fault injection, proxy mô phỏng hoặc test double | Phải xác định lỗi được tiêm và vị trí tiêm |
| Nhà cung cấp thật có hoạt động trong điều kiện hiện tại không? | Smoke/integration test thật có giới hạn | Chỉ phản ánh thời điểm và điều kiện đã thử |
| Hành trình người dùng xuyên hệ thống có hoàn tất không? | E2E trên môi trường tích hợp | Không bao phủ mọi nhánh hoặc mọi provider |

### 5.1. Kết hợp nhiều tầng bằng chứng

Một chiến lược thường kết hợp:

1. Nhiều unit/component test nhanh với dependency giả lập.
2. Contract test cho ranh giới giao tiếp.
3. Integration test có chọn lọc với broker, database hoặc sandbox.
4. Một số E2E quan trọng trên môi trường tích hợp.
5. Smoke/monitoring an toàn để quan sát sau triển khai.

Không cần đưa mọi trường hợp lỗi mạng vào E2E. Có thể kiểm tra chi tiết bằng fault injection ở cấp thấp, rồi giữ một số hành trình E2E chứng minh hệ thống phối hợp đúng.

## 6. Cô lập dependency để test ổn định

### 6.1. Vì sao cần cô lập?

Nếu mỗi unit test đều gọi Internet hoặc provider thật, kết quả phụ thuộc vào:

- Kết nối mạng của máy chạy test.
- Tình trạng nhà cung cấp.
- Quota và rate limit.
- Dữ liệu bên ngoài thay đổi.
- Credential và chính sách truy cập.
- Thời điểm, độ trễ và bảo trì.

Test có thể FAIL dù code không thay đổi, làm giảm độ tin cậy của CI và khiến nhóm bỏ qua cảnh báo.

### 6.2. Đưa dependency qua adapter

Một cách thiết kế là đặt ranh giới rõ giữa logic nghiệp vụ và client gọi bên ngoài:

~~~typescript
interface PaymentGateway {
  authorize(input: PaymentRequest): Promise<PaymentResult>;
  lookup(reference: string): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(private gateway: PaymentGateway) {}

  async checkout(order: Order): Promise<CheckoutResult> {
    const result = await this.gateway.authorize({
      orderId: order.id,
      amount: order.total,
      currency: order.currency,
      idempotencyKey: order.paymentKey
    });

    return mapPaymentResult(order, result);
  }
}
~~~

Trong unit test, truyền stub hoặc fake cho PaymentGateway. Trong integration test, dùng adapter thật trỏ sandbox. Cách này giúp thay đổi chiến lược kiểm thử mà không buộc logic nghiệp vụ phụ thuộc trực tiếp vào SDK hoặc HTTP client cụ thể.

### 6.3. Không để test vô tình gọi production

- Tách cấu hình endpoint theo môi trường.
- Dùng allowlist hostname cho sandbox.
- Chặn outbound mặc định trong unit test nếu có thể.
- Dùng credential riêng cho test.
- Kiểm tra cấu hình trước khi chạy test tích hợp.
- Không dùng secret production trong file cấu hình hoặc log.
- Tạo cảnh báo rõ khi test sắp gọi endpoint ngoài phạm vi.

### 6.4. Cô lập dữ liệu và side effect

Với mỗi test run:

- Dùng customer/order/reference riêng.
- Dùng mailbox hoặc notification sink thử.
- Dùng transaction sandbox.
- Gắn correlation ID và test-run ID.
- Dọn dữ liệu theo quy trình của sandbox.
- Không dùng chung một payment intent hoặc webhook endpoint nếu có thể gây tranh chấp.

## 7. Kiểm thử timeout và deadline

Timeout là một phần của hợp đồng vận hành, không chỉ là con số tùy chọn trong code.

### 7.1. Phân biệt timeout theo lớp

| Loại timeout | Ý nghĩa | Ví dụ |
|---|---|---|
| Connect timeout | Thời gian tối đa để thiết lập kết nối | Không bắt tay được với provider |
| Read timeout | Thời gian chờ response sau khi gửi | Provider xử lý chậm |
| Request timeout | Giới hạn cho một request | Toàn bộ request không hoàn tất đúng hạn |
| Operation deadline | Giới hạn tổng cho nhiều bước | Checkout gồm inventory, payment và order |
| Async completion deadline | Thời gian tối đa để job/event đạt trạng thái cuối | Callback chưa cập nhật đơn trong SLA |

### 7.2. Deadline phải được truyền và chia ngân sách

Nếu toàn bộ hành trình có deadline 5 giây, không thể để mỗi dependency có timeout 5 giây nối tiếp nhau. Cần chia ngân sách thời gian cho từng bước, tính cả retry và xử lý nội bộ.

Ví dụ minh họa:

- Kiểm tra tồn kho: tối đa 500 ms.
- Gọi payment provider: tối đa 2 giây.
- Lưu order và phát outbox: tối đa 500 ms.
- Phần còn lại dành cho xử lý, serialization và dự phòng.

Giá trị thật phải dựa trên yêu cầu, SLO và đo đạc. Test nên xác minh timeout thực tế không vượt quá giới hạn và hệ thống phản hồi đúng khi hết hạn.

### 7.3. Kiểm tra timeout ở nhiều thời điểm

- Kết nối thất bại trước khi request tới provider.
- Provider nhận request nhưng chưa xử lý.
- Provider xử lý thành công nhưng response bị mất.
- Client nhận response sau khi deadline đã hết.
- Callback tới sau khi client đã timeout.

Những tình huống này có ý nghĩa khác nhau. Đặc biệt, timeout sau khi provider đã xử lý không thể được xem như chắc chắn thất bại.

## 8. Retry, backoff và idempotency

### 8.1. Phân loại lỗi trước khi retry

| Tình huống | Hướng xử lý thường gặp | Điều cần xác minh |
|---|---|---|
| Lỗi kết nối tạm thời | Có thể retry | Giới hạn lần và deadline |
| HTTP 429 | Tôn trọng Retry-After/quota | Không retry dồn dập |
| HTTP 5xx | Có thể retry nếu thao tác an toàn | Provider có thể đã xử lý request chưa? |
| HTTP 400 | Thường cần sửa request | Không lặp cùng dữ liệu sai |
| HTTP 401/403 | Kiểm tra credential/quyền | Không retry vô hạn |
| Timeout không rõ kết quả | Tra cứu trạng thái trước | Tránh tạo tác động trùng |
| Lỗi nghiệp vụ vĩnh viễn | Trả lỗi hoặc chuyển xử lý khác | Không retry vô ích |

### 8.2. Exponential backoff và jitter

Exponential backoff tăng khoảng chờ giữa các lần retry. Jitter thêm độ ngẫu nhiên có kiểm soát để nhiều client không đồng loạt gửi lại cùng lúc.

Ví dụ minh họa:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
delay = apply_jitter(delay)
wait(delay)
retry_if_allowed()
~~~

Không dùng công thức này như chính sách mặc định cho mọi dependency. Cần tôn trọng Retry-After, quota, loại thao tác và deadline tổng.

### 8.3. Idempotency

Một thao tác idempotent cho kết quả nghiệp vụ tương đương khi được lặp lại theo cùng khóa và hợp đồng. Với thanh toán, cùng idempotency key phải không tạo thêm charge thành công.

Test nên xác minh:

- Cùng key, cùng payload: không tạo giao dịch trùng.
- Cùng key, payload khác: xử lý xung đột theo contract.
- Callback lặp: không lặp cập nhật trạng thái hoặc gửi thông báo.
- Retry sau khi client restart: hệ thống vẫn tra cứu được kết quả.
- Request đã xử lý nhưng response mất: lần gọi lại trả hoặc tra cứu kết quả cũ.

### 8.4. Retry budget

Retry tiêu thụ thời gian, quota và tài nguyên. Cần giới hạn số lần, tổng thời gian và tỷ lệ retry để tránh tạo tải lớn hơn lên một dịch vụ đang gặp sự cố.

## 9. Circuit breaker, bulkhead và fallback

Đây là các cơ chế bảo vệ khi dependency không ổn định.

### 9.1. Circuit breaker

Circuit breaker theo dõi lỗi của dependency và tạm ngừng gọi khi vượt ngưỡng. Ba trạng thái phổ biến:

- **Closed:** cho phép request đi qua và theo dõi kết quả.
- **Open:** chặn request mới trong thời gian nghỉ.
- **Half-open:** cho một số request thử để xác định dependency đã phục hồi chưa.

Test cần xác minh:

- Ngưỡng mở circuit được áp dụng đúng.
- Request bị chặn trả lỗi/fallback phù hợp.
- Circuit không giữ trạng thái Open mãi nếu dependency phục hồi.
- Half-open không cho quá nhiều request thử.
- Lỗi ở dependency này không làm hỏng dependency khác.

### 9.2. Bulkhead

Bulkhead giới hạn tài nguyên dành cho từng dependency hoặc nhóm request. Nếu email provider bị treo, worker gửi email không nên chiếm hết thread hoặc connection pool khiến thanh toán và đăng nhập cũng ngừng hoạt động.

Test có thể mô phỏng dependency chậm và xác minh:

- Số request đồng thời được giới hạn.
- Queue không tăng vô hạn.
- Tài nguyên dành cho chức năng quan trọng khác vẫn còn.
- Hệ thống từ chối hoặc xếp hàng theo chính sách.

### 9.3. Fallback

Fallback là hành vi thay thế khi dependency không sẵn sàng. Ví dụ:

- Hiển thị dữ liệu cache với nhãn thời điểm cập nhật.
- Cho phép lưu yêu cầu và xử lý sau.
- Hiển thị trạng thái “chưa xác nhận” thay vì báo thành công.
- Chuyển sang kênh xử lý khác đã được phê duyệt.

Fallback phải trung thực và không làm sai dữ liệu. Không được hiển thị trạng thái thanh toán thành công chỉ vì provider đang không phản hồi.

## 10. Kiểm thử webhook, callback và message bất đồng bộ

Các dịch vụ ngoài có thể chủ động gửi callback hoặc webhook về hệ thống. Đây là một ranh giới mạng khác với request/response thông thường.

### 10.1. Những tình huống cần kiểm tra

- Callback hợp lệ.
- Callback sai chữ ký hoặc timestamp.
- Callback trùng lặp.
- Callback đến trễ.
- Callback đến sai thứ tự.
- Callback tới khi đối tượng đã bị hủy.
- Callback không tìm thấy entity liên quan.
- Consumer xử lý message nhưng crash trước khi ACK.
- Message bị chuyển vào dead-letter queue.

### 10.2. Xác minh webhook

Kiểm tra:

- Chữ ký được xác minh theo đúng thuật toán và secret.
- Timestamp hoặc nonce được kiểm tra nếu contract yêu cầu.
- Event ID được dùng để chống xử lý trùng.
- Payload được kiểm tra schema và trạng thái.
- Không tin vào giá trị amount hoặc owner chỉ vì callback gửi tới.
- Response HTTP phản ánh việc tiếp nhận theo contract.
- Event được ghi nhận và xử lý có thể quan sát.

Không ghi secret, token hoặc payload chứa dữ liệu cá nhân vào log ở dạng không được phép.

### 10.3. Thứ tự và tính lặp

Message broker có thể bảo đảm thứ tự trong một phạm vi nhất định nhưng không phải lúc nào cũng bảo đảm thứ tự toàn cục. Consumer cần xử lý event cũ, lặp hoặc đến sau trạng thái cuối theo quy tắc nghiệp vụ.

Ví dụ, OrderPaid đến sau OrderCancelled không được tự động đưa đơn trở lại PAID nếu quy tắc cấm. Cần đối chiếu version, timestamp, transaction reference và trạng thái hiện tại.

### 10.4. Kiểm tra xử lý ít nhất một lần

Một số hệ thống giao message theo cơ chế at-least-once. Consumer có thể nhận cùng message nhiều lần. Test cần chứng minh xử lý lặp không tạo side effect trùng, chẳng hạn:

- Không tạo hai refund.
- Không trừ tồn kho hai lần.
- Không gửi hai email xác nhận ngoài chính sách.
- Không phát lại một chuyển trạng thái đã hoàn tất.

## 11. Kiểm thử contract và thay đổi phiên bản dịch vụ ngoài

Một provider có thể thay đổi schema, trường bắt buộc, enum, cách xác thực hoặc mã lỗi.

### 11.1. Những thay đổi dễ gây mất tương thích

- Đổi tên hoặc xóa trường.
- Chuyển trường từ optional thành required.
- Thay kiểu số thành chuỗi.
- Thêm enum mới mà client không xử lý.
- Đổi cách biểu diễn timestamp/timezone.
- Thay đổi pagination hoặc default limit.
- Thay đổi chữ ký webhook.
- Thay đổi cách phân trang hoặc sắp xếp.

### 11.2. Contract test nên kiểm tra gì?

- Request schema và trường bắt buộc.
- Response schema và kiểu dữ liệu.
- Error schema và status mapping.
- Version và khả năng tương thích ngược.
- Webhook payload.
- Quy tắc idempotency hoặc correlation nếu có trong contract.

Contract test cần được cập nhật từ tài liệu/phiên bản contract có thẩm quyền. Không nên viết contract dựa trên một response ngẫu nhiên quan sát được rồi xem đó là quy tắc chính thức.

### 11.3. Consumer-driven contract

Consumer-driven contract mô tả những phần giao tiếp mà consumer thực sự cần. Provider có thể chạy xác minh hợp đồng này trước khi phát hành thay đổi. Cách làm giúp phát hiện sớm breaking change nhưng không thay thế kiểm thử tích hợp hoặc đánh giá hiệu năng.

## 12. Cấu hình, credential và bí mật

Một test có thể thất bại do endpoint sai, credential hết hạn hoặc secret không được nạp. Đây là vấn đề cấu hình và vận hành cần được kiểm tra riêng.

### 12.1. Quản lý cấu hình theo môi trường

Ghi nhận:

- Base URL và hostname được phép.
- API version.
- Timeout, retry và concurrency limit.
- TLS/certificate trust.
- Proxy và DNS.
- Feature flag.
- Credential reference và thời hạn.
- Webhook URL.
- Quota hoặc rate limit đã biết.

Không hard-code endpoint production vào test. Không dùng cùng một cấu hình cho local, integration, staging và production nếu mục tiêu của các môi trường khác nhau.

### 12.2. Secret management

- Dùng secret store hoặc cơ chế cấp credential của môi trường.
- Credential test có quyền tối thiểu cần thiết.
- Không commit secret vào repository.
- Không ghi token/API key vào log, screenshot hoặc artifact.
- Có quy trình rotate và thu hồi credential.
- Test xác minh credential hết hạn hoặc sai được xử lý an toàn.

### 12.3. Kiểm tra nhầm môi trường

Trước khi test tích hợp, xác minh endpoint, account, tenant và chế độ sandbox. Một test chạy nhầm production có thể tạo giao dịch thật, gửi thông báo thật hoặc thay đổi dữ liệu khách hàng.

Có thể thêm guard trong test harness: chỉ cho phép hostname nằm trong allowlist, yêu cầu biến môi trường xác nhận sandbox và dừng chạy nếu cấu hình không khớp.

## 13. Mạng, bảo mật và dữ liệu truyền đi

Phụ thuộc mạng cũng là ranh giới bảo mật.

### 13.1. Kiểm tra bảo mật kênh truyền

- TLS được bật và xác minh chứng chỉ.
- Hostname khớp chứng chỉ.
- Không gửi credential qua URL query nếu không được phép.
- Không gửi secret trong header/log không phù hợp.
- Không chấp nhận redirect sang host không tin cậy.
- Timeout và giới hạn kích thước response được áp dụng.

### 13.2. Kiểm tra dữ liệu đầu vào từ bên ngoài

- Không tin payload từ provider một cách mặc định.
- Kiểm tra schema, kiểu, kích thước và miền giá trị.
- Xác minh chữ ký và nguồn gửi nếu contract yêu cầu.
- Xử lý ký tự Unicode, encoding và timestamp.
- Không đưa dữ liệu provider trực tiếp vào SQL, HTML hoặc log mà thiếu xử lý phù hợp.

### 13.3. Giới hạn dữ liệu thử

Không gửi thông tin cá nhân thật hoặc bí mật thật tới sandbox nếu không có căn cứ và quyền phù hợp. Dùng dữ liệu tổng hợp, account test và mailbox sandbox. Nếu provider yêu cầu dữ liệu định dạng đặc biệt, dùng bộ giá trị thử do provider công bố.

## 14. Quan sát và chẩn đoán lỗi dependency

Khi request thất bại, cần xác định lỗi xảy ra ở client, mạng, provider hay bước xử lý sau response.

### 14.1. Correlation ID và trace

Gắn correlation ID hoặc trace ID xuyên suốt:

1. Request từ UI/API.
2. Service nghiệp vụ.
3. Adapter gọi provider.
4. Request/response mạng.
5. Webhook hoặc event quay về.
6. Consumer xử lý.
7. Trạng thái cuối trong hệ thống.

Ghi thời điểm, endpoint đã che thông tin nhạy cảm, status, latency, attempt number và error category.

### 14.2. Phân biệt lỗi ứng dụng và lỗi dependency

| Dấu hiệu | Hướng điều tra |
|---|---|
| Không có request rời ứng dụng | Logic, cấu hình, circuit breaker hoặc lỗi trước adapter |
| DNS lookup thất bại | DNS, hostname, resolver, mạng |
| TLS handshake thất bại | Chứng chỉ, hostname, trust store, protocol |
| Connect timeout | Route, firewall, proxy, provider availability |
| Read timeout sau khi gửi | Provider xử lý chậm hoặc response bị mất |
| Provider trả 4xx | Request, credential, contract hoặc quyền |
| Provider trả 429 | Quota, rate limit và chính sách retry |
| Provider trả 5xx | Lỗi provider hoặc gateway; kiểm tra status và request ID |
| Provider thành công nhưng trạng thái nội bộ sai | Mapping response, transaction, event consumer hoặc race |

Không nên gắn nhãn “lỗi bên thứ ba” chỉ vì request thất bại. Cần bằng chứng đủ để xác định điểm lỗi và xem ứng dụng có xử lý đúng phần trách nhiệm của mình không.

### 14.3. Metric nên theo dõi

- Tỷ lệ request thành công/thất bại theo provider.
- Latency p50, p95 và p99.
- Timeout và connection error.
- Số lần retry và retry exhaustion.
- Circuit breaker state.
- Queue depth và tuổi message.
- Số callback lỗi, trùng hoặc đến trễ.
- Tỷ lệ fallback và kết quả phục hồi.

Metric giúp đánh giá xu hướng nhưng không thay thế log/trace cho một giao dịch cụ thể.

## 15. Ví dụ thực hành: kiểm thử thanh toán qua provider ngoài

### 15.1. Mục tiêu

Xác minh ứng dụng tạo và đối soát giao dịch an toàn khi payment gateway có thể trả kết quả thành công, từ chối, timeout hoặc callback lặp.

### 15.2. Ma trận kịch bản

| ID | Điều kiện provider | Hành vi ứng dụng mong đợi |
|---|---|---|
| PAY-01 | APPROVED | Một giao dịch được liên kết, đơn chuyển PAID |
| PAY-02 | DECLINED | Đơn không PAID, hiển thị hướng xử lý |
| PAY-03 | PENDING | Giữ trạng thái chờ, không xác nhận sớm |
| PAY-04 | Connect timeout | Không tạo giao dịch thành công giả |
| PAY-05 | Response mất sau khi provider xử lý | Tra cứu/retry cùng key, không charge trùng |
| PAY-06 | HTTP 429 | Tôn trọng giới hạn, không retry storm |
| PAY-07 | HTTP 5xx | Xử lý theo chính sách retry và deadline |
| PAY-08 | Webhook sai chữ ký | Từ chối, không thay đổi trạng thái |
| PAY-09 | Webhook hợp lệ lặp | Không lặp side effect |
| PAY-10 | Provider gián đoạn dài | Circuit breaker/fallback, trạng thái minh bạch |

### 15.3. Chọn công cụ theo test

- Unit: stub APPROVED/DECLINED/PENDING và lỗi mapping.
- Component: fake gateway kiểm tra trạng thái và idempotency logic.
- Contract: xác minh schema request/response/webhook.
- Integration: sandbox để kiểm tra xác thực và callback.
- Fault injection: mô phỏng timeout, connection reset hoặc response delay.
- E2E: một số hành trình quan trọng từ checkout tới trạng thái đơn cuối.

### 15.4. Expected và bằng chứng

Với PAY-05:

- Chuẩn bị đơn PENDING_PAYMENT và idempotency key duy nhất.
- Cho provider sandbox xử lý thành công nhưng mô phỏng mất response.
- Ứng dụng không tạo payment intent mới với key khác.
- Tra cứu hoặc retry an toàn để xác định giao dịch.
- Chỉ có một charge thành công.
- Đơn chuyển PAID sau khi xác nhận hợp lệ.
- Log/trace liên kết request, transaction và callback.

Không dùng giao dịch thật để cố ý làm mất response. Kịch bản cần sandbox hoặc môi trường fault injection được phép.

## 16. Tích hợp kiểm thử dependency vào CI

### 16.1. Chạy theo tầng

~~~mermaid
flowchart TD
    A["Commit"] --> B["Unit/component với test double"]
    B --> C["Contract test"]
    C --> D["Integration với dependency local/sandbox"]
    D --> E["E2E smoke có chọn lọc"]
    E --> F["Báo cáo kết quả và bằng chứng"]
    F --> G["Quyết định phát hành"]
~~~

Unit test không cần Internet. Contract test có thể chạy theo thay đổi adapter hoặc contract. Integration test với sandbox có thể chạy trong pipeline được cấu hình credential và quota. E2E chỉ nên gồm các hành trình quan trọng, có dữ liệu cô lập và side effect được kiểm soát.

### 16.2. Tránh để CI phụ thuộc Internet không cần thiết

- Chặn hoặc giả lập outbound trong unit test.
- Cache dependency package theo cơ chế an toàn.
- Dùng contract test và test double cho phần lớn trường hợp.
- Đặt integration test thật vào job có điều kiện và credential được quản lý.
- Phân biệt lỗi môi trường CI với defect sản phẩm.
- Không tự động retry test thất bại vô hạn rồi chỉ giữ lần PASS.

### 16.3. Quản lý test bị chặn

Nếu sandbox ngừng hoạt động hoặc credential hết hạn:

- Ghi BLOCKED hoặc INCONCLUSIVE theo tình huống.
- Lưu bằng chứng về điều kiện môi trường.
- Không đánh dấu PASS.
- Không quy lỗi cho sản phẩm khi chưa có bằng chứng.
- Theo dõi khoảng trống và người chịu trách nhiệm khôi phục môi trường.

## 17. Anti-patterns khi kiểm thử dịch vụ ngoài

| Cách làm chưa tốt | Hệ quả | Cách cải thiện |
|---|---|---|
| Mọi unit test gọi Internet | Test chậm và flaky | Cô lập dependency bằng test double |
| Dùng mock rồi kết luận provider thật đúng | Suy rộng quá phạm vi bằng chứng | Bổ sung contract/sandbox test |
| Tắt TLS verification để test chạy | Che giấu lỗi bảo mật | Dùng certificate test hợp lệ và cấu hình trust đúng |
| Retry mọi lỗi | Tạo tải và side effect trùng | Phân loại lỗi, deadline, idempotency và retry budget |
| Timeout quá dài hoặc không có deadline | Request treo và cạn tài nguyên | Đặt timeout theo từng lớp và tổng deadline |
| Coi timeout là giao dịch thất bại | Có thể charge hoặc tạo đơn trùng | Tra cứu trạng thái và xử lý kết quả không xác định |
| Dùng sandbox như production | Đánh giá quá cao độ tin cậy | Ghi rõ khác biệt và giới hạn |
| Dùng credential production trong CI | Rủi ro giao dịch và lộ bí mật | Credential test quyền tối thiểu |
| Không xác minh callback | Dễ nhận event giả hoặc lặp | Chữ ký, timestamp, event ID và idempotency |
| Không thu correlation ID | Khó nối request với callback | Truyền trace/correlation xuyên hệ thống |
| Test gửi email thật | Gây phiền người nhận và rò rỉ dữ liệu | Mailbox sink hoặc sandbox |
| Bỏ qua 429 và quota | Retry storm hoặc khóa account | Tôn trọng Retry-After và rate limit |

## 18. Bài tập vận dụng

### Bài tập 1 — Chọn chiến lược kiểm thử

**Tình huống:** Ứng dụng gửi email xác minh tài khoản qua provider bên ngoài. Hãy chọn cách kiểm thử cho ba mục tiêu: kiểm tra nội dung email được tạo đúng, kiểm tra API provider tương thích và kiểm tra email thử có được provider sandbox tiếp nhận.

**Gợi ý đáp án:**

- Nội dung và logic tạo email: unit/component với stub hoặc fake, kiểm tra recipient, template và biến.
- Tương thích API: contract test cho request, response và error schema.
- Tiếp nhận ở sandbox: integration test dùng endpoint và mailbox thử của provider.

Không dùng unit test với mock để tuyên bố provider thật đã gửi email.

### Bài tập 2 — Xử lý timeout không rõ kết quả

**Tình huống:** Payment gateway timeout sau khi nhận request. Người dùng nhấn thanh toán lại.

Hãy xác định rủi ro và expected.

**Gợi ý đáp án:**

- Rủi ro: giao dịch đầu có thể đã được xử lý; request mới có thể charge trùng.
- Expected: dùng idempotency key hoặc tra cứu transaction reference; hiển thị trạng thái đang đối soát; chỉ có một charge; không báo thất bại khi chưa xác định kết quả.
- Bằng chứng: request ID, idempotency key, transaction ID, trạng thái đơn và log/trace.

### Bài tập 3 — Phân loại lỗi

**Tình huống:** Client nhận HTTP 429, response có Retry-After 10 giây. Hệ thống lập tức retry 20 lần.

Hãy nhận diện vấn đề và cách kiểm thử.

**Gợi ý đáp án:**

- Vấn đề: client không tôn trọng rate limit và có thể tạo retry storm.
- Test: stub/provider simulator trả 429 cùng Retry-After; xác minh client chờ theo hướng dẫn, giới hạn số lần, deadline tổng và ghi metric retry.
- Kết quả hết retry cần hiển thị trạng thái phù hợp và không tạo side effect trùng.

### Bài tập 4 — Phân biệt lỗi provider và lỗi ứng dụng

**Tình huống:** Provider trả APPROVED nhưng đơn vẫn PENDING_PAYMENT.

Hãy nêu các điểm cần điều tra.

**Gợi ý đáp án:**

- Request/response mapping và transaction reference.
- Callback có được gửi, nhận và xác minh chữ ký không.
- Consumer có xử lý message không, có dead-letter hoặc retry không.
- Order ID và payment ID có khớp không.
- Có race condition hoặc trạng thái đã bị hủy không.
- Build, schema version, correlation ID và trace.

Không kết luận provider lỗi chỉ từ trạng thái cuối của đơn.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao test unit không nên gọi dịch vụ ngoài qua Internet?  
**Đáp án:** Vì kết quả phụ thuộc mạng, provider, quota và credential; test sẽ chậm, khó tái lập và khó khoanh vùng.

**Câu 2.** Mock chứng minh được điều gì?  
**Đáp án:** Nó có thể xác minh tương tác trong phạm vi test double, nhưng không chứng minh provider thật đã nhận hoặc xử lý request.

**Câu 3.** Sandbox PASS có chứng minh production PASS không?  
**Đáp án:** Không. Sandbox có thể khác về dữ liệu, quota, latency, tải, cấu hình và hành vi provider.

**Câu 4.** Vì sao timeout sau khi gửi payment request có thể tạo rủi ro?  
**Đáp án:** Provider có thể đã xử lý giao dịch nhưng response bị mất; retry không an toàn có thể tạo charge trùng.

**Câu 5.** Circuit breaker có mục đích gì?  
**Đáp án:** Tạm ngừng gọi dependency đang lỗi vượt ngưỡng, bảo vệ tài nguyên và cho hệ thống cơ hội phục hồi.

**Câu 6.** Khi nhận webhook, cần kiểm tra những gì?  
**Đáp án:** Chữ ký, nguồn, timestamp nếu có, schema, event ID, trạng thái hiện tại và tính idempotent.

**Câu 7.** Khi sandbox không sẵn sàng, test nên được báo cáo thế nào?  
**Đáp án:** BLOCKED hoặc INCONCLUSIVE theo bằng chứng; không đánh dấu PASS hoặc kết luận sản phẩm lỗi khi chưa đủ căn cứ.

## Ghi nhớ

Phụ thuộc mạng và dịch vụ ngoài tạo ra các điều kiện mà nhóm không thể kiểm soát hoàn toàn: DNS, TLS, độ trễ, timeout, quota, provider availability, callback và thay đổi contract. Nhiệm vụ kiểm thử là xác minh ứng dụng xử lý các điều kiện đó an toàn, có giới hạn, có thể quan sát và có khả năng phục hồi.

Chọn test double cho logic nhanh và ổn định; contract test cho ranh giới giao tiếp; sandbox hoặc tích hợp thật có kiểm soát cho các phần cần xác minh với provider. Kiểm tra timeout, retry, idempotency, circuit breaker, fallback và callback lặp. Quản lý endpoint, credential, dữ liệu và side effect theo môi trường. Khi báo cáo, nêu rõ test đã dùng mock, sandbox hay provider thật, điều kiện mạng nào đã thử và giới hạn của bằng chứng. Một kết quả PASS chỉ chứng minh hành vi trong phạm vi thực sự được kiểm tra.
