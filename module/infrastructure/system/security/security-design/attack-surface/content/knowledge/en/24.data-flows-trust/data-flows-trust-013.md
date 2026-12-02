# Third-party data flow

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Data flow và trust**. Bài học hướng dẫn cách nhận diện và bảo vệ luồng dữ liệu đi qua nhà cung cấp, nền tảng SaaS, dịch vụ xử lý thanh toán, hệ thống phân tích, nhà cung cấp danh tính và các API đối tác. Những luồng này mở rộng bề mặt tấn công ra ngoài ranh giới hạ tầng do tổ chức trực tiếp vận hành, vì vậy cần được kiểm kê, phân loại, giới hạn và theo dõi xuyên suốt vòng đời tích hợp.

## 1. Third-party data flow là gì?

Third-party data flow là luồng dữ liệu mà ứng dụng hoặc hệ thống của tổ chức gửi cho, nhận từ hoặc trao đổi thông qua một bên thứ ba. Bên thứ ba có thể là nhà cung cấp dịch vụ, đối tác kinh doanh, nền tảng cloud, cổng thanh toán, dịch vụ gửi email/SMS, hệ thống định danh, công cụ giám sát, SDK phân tích hoặc nhà thầu phụ của một nhà cung cấp.

Một tích hợp thường có nhiều chiều dữ liệu:

- **Outbound:** hệ thống gửi dữ liệu sang API hoặc nền tảng của nhà cung cấp, ví dụ gửi thông tin đơn hàng cho cổng thanh toán.
- **Inbound:** hệ thống nhận dữ liệu từ bên thứ ba, ví dụ nhận kết quả thanh toán hoặc sự kiện webhook.
- **Bidirectional:** hai bên đồng bộ trạng thái, ví dụ hệ thống quản lý khách hàng (CRM) trao đổi thông tin liên hệ và trạng thái hỗ trợ.
- **Delegated processing:** nhà cung cấp xử lý dữ liệu thay mặt tổ chức, sau đó trả kết quả hoặc lưu trữ dữ liệu trong tài khoản dịch vụ.

Không nên coi một tích hợp là an toàn chỉ vì nhà cung cấp có thương hiệu lớn, chứng nhận bảo mật hoặc kết nối qua HTTPS. Rủi ro còn phụ thuộc vào dữ liệu được chia sẻ, quyền credential, cách xác minh thông điệp, cấu hình tenant, nhà thầu phụ, thời gian lưu giữ và khả năng ứng phó khi nhà cung cấp gặp sự cố.

## 2. Vì sao luồng bên thứ ba làm tăng bề mặt tấn công?

Khi dữ liệu rời khỏi hệ thống, tổ chức mất một phần khả năng kiểm soát trực tiếp đối với nơi lưu trữ, nhân sự có thể truy cập, bản sao dự phòng, log và quy trình xử lý. Khi dữ liệu đi vào từ bên ngoài, hệ thống phải đối mặt với payload, danh tính và trạng thái mà nó không tự tạo ra. Các rủi ro thường gặp gồm:

| Rủi ro | Tình huống | Hậu quả có thể xảy ra |
|---|---|---|
| Lộ dữ liệu | Gửi quá nhiều trường khách hàng cho công cụ phân tích | Lộ thông tin cá nhân hoặc bí mật kinh doanh |
| Credential bị chiếm | API key bị commit vào repository hoặc lộ trong log | Kẻ tấn công truy cập API đối tác bằng quyền của tổ chức |
| Giả mạo callback | Kẻ tấn công gửi webhook giả báo giao dịch thành công | Giao hàng hoặc cấp quyền khi chưa thanh toán |
| Tích hợp bị xâm nhập | Tài khoản quản trị nhà cung cấp bị chiếm | Dữ liệu hoặc thao tác của tổ chức bị truy cập trái phép |
| Quyền quá rộng | Token có quyền đọc và ghi toàn bộ tài khoản đối tác | Một lỗi ở dịch vụ tích hợp gây ảnh hưởng trên diện rộng |
| Lạm dụng outbound | Dữ liệu do người dùng kiểm soát khiến server gọi đến địa chỉ nội bộ | SSRF, dò quét mạng hoặc rò rỉ thông tin nội bộ |
| Sai lệch dữ liệu | Nhà cung cấp gửi sự kiện trùng, chậm hoặc sai thứ tự | Trạng thái nghiệp vụ không nhất quán |
| Rủi ro nhà thầu phụ | Nhà cung cấp chuyển dữ liệu cho một bên xử lý khác | Phạm vi chia sẻ và nơi xử lý vượt khỏi hiểu biết ban đầu |
| Ngừng dịch vụ | API đối tác chậm, lỗi hoặc thay đổi hợp đồng | Giao dịch treo, hàng đợi tăng hoặc quy trình gián đoạn |

Điểm quan trọng là đánh giá cả hai hướng dữ liệu. Kiểm soát outbound giúp giảm lượng dữ liệu bị lộ và ngăn server gửi request tùy ý. Kiểm soát inbound giúp ngăn thông điệp giả, dữ liệu độc hại hoặc sự kiện lỗi tác động đến nghiệp vụ.

## 3. Lập bản đồ luồng dữ liệu và ranh giới tin cậy

Với mỗi tích hợp, hãy xác định hệ thống nguồn, hệ thống đích, chủ sở hữu nghiệp vụ, nhà cung cấp, loại dữ liệu, chiều truyền, giao thức, danh tính dịch vụ, quyền được cấp, nơi lưu trữ và thời gian lưu giữ. Đánh dấu ranh giới ở nơi dữ liệu rời khỏi vùng kiểm soát của tổ chức và nơi dữ liệu từ nhà cung cấp đi vào hệ thống nội bộ.

Sơ đồ dưới đây minh họa tích hợp với cổng thanh toán. Callback từ nhà cung cấp phải được xác minh độc lập trước khi cập nhật trạng thái đơn hàng.

```mermaid
flowchart LR
    subgraph ORG[Hệ thống của tổ chức]
        A[Order service]
        Q[Integration queue]
        V[Webhook verifier]
        P[Payment state handler]
        DB[(Order database)]
        A --> Q
        Q -->|Outbound API request| EXT
        V --> P --> DB
    end
    subgraph THIRD[Miền bên thứ ba]
        EXT[Payment provider API]
        EVT[Provider event service]
        EXT --> EVT
    end
    EVT -->|Inbound webhook| V
    DB --> A
```

Trong sơ đồ thực tế, nên bổ sung gateway, secret manager, hệ thống quản lý khóa, hàng đợi lỗi, kho log và các vùng lưu trữ của nhà cung cấp khi chúng ảnh hưởng đến luồng. Ghi rõ điểm kiểm tra ở từng ranh giới: xác thực credential, xác minh chữ ký, kiểm tra schema, kiểm tra quyền, lọc egress, mã hóa và ghi audit.

Một bản ghi kiểm kê tối thiểu có thể gồm:

| Trường | Nội dung cần ghi |
|---|---|
| Integration ID | Mã định danh ổn định của tích hợp |
| Provider và service | Tên pháp nhân, sản phẩm và môi trường sử dụng |
| Business owner / technical owner | Người chịu trách nhiệm nghiệp vụ và kỹ thuật |
| Data subjects | Khách hàng, nhân viên, người dùng hoặc hệ thống bị ảnh hưởng |
| Data categories | Dữ liệu định danh, liên hệ, tài chính, telemetry, bí mật hoặc dữ liệu công khai |
| Direction and endpoints | Chiều truyền, hostname, endpoint và loại giao thức |
| Identity and permissions | Service account, OAuth client, certificate, scope và quyền tài nguyên |
| Storage and region | Vị trí xử lý, lưu trữ, bản sao và khu vực địa lý đã xác nhận |
| Retention and deletion | Thời hạn, điều kiện xóa và bằng chứng xóa nếu có |
| Subprocessors | Nhà thầu phụ có tham gia xử lý dữ liệu |
| Security controls | Mã hóa, xác minh thông điệp, lọc egress, audit và giới hạn |
| Lifecycle | Ngày phê duyệt, ngày rà soát, trạng thái và ngày dự kiến ngừng |

Nếu một trường chưa được xác nhận, ghi rõ trạng thái chưa biết và người cần xác minh. Không tự suy ra nơi lưu trữ hoặc nhà thầu phụ chỉ từ tên sản phẩm.

## 4. Phân loại dữ liệu và giới hạn mục đích chia sẻ

Trước khi kết nối, xác định dữ liệu nào thực sự cần gửi để hoàn thành mục đích nghiệp vụ. Chia dữ liệu thành các nhóm theo chính sách nội bộ, chẳng hạn dữ liệu công khai, dữ liệu nội bộ, dữ liệu cá nhân, dữ liệu tài chính và bí mật xác thực. Đánh giá mức độ nhạy cảm, số lượng bản ghi, khả năng liên kết danh tính và hậu quả nếu dữ liệu bị lộ.

Áp dụng nguyên tắc tối thiểu hóa dữ liệu:

- Chỉ gửi các trường cần thiết cho mục đích đã được phê duyệt.
- Loại bỏ trường không sử dụng, thông tin debug, token và bí mật khỏi payload.
- Dùng định danh giả hoặc dữ liệu tổng hợp khi nhà cung cấp không cần biết danh tính thật.
- Che hoặc giảm độ chi tiết của dữ liệu telemetry, ví dụ không đưa email, số điện thoại hay nội dung nhập liệu vào analytics nếu không có nhu cầu hợp lệ.
- Giới hạn bản ghi, tần suất đồng bộ và thời gian lưu trữ theo mục đích.
- Kiểm tra cả dữ liệu trong request, response, log, trace, bản sao và export.

Ví dụ, dịch vụ gửi email cần địa chỉ nhận và nội dung thông điệp đã được duyệt. Nó không cần access token của người dùng, lịch sử thanh toán đầy đủ hoặc toàn bộ hồ sơ khách hàng. Dịch vụ phân tích có thể chỉ cần mã sự kiện, thời điểm và thuộc tính đã giảm định danh thay vì toàn bộ request nghiệp vụ.

Không coi việc mã hóa là lý do để chia sẻ dữ liệu không cần thiết. Mã hóa giảm nguy cơ đọc trái phép trong một số tình huống, nhưng không loại bỏ rủi ro từ tài khoản hợp lệ, quyền truy cập của nhà cung cấp hoặc xử lý dữ liệu sai mục đích.

## 5. Bảo vệ luồng outbound

### Xác thực dịch vụ và quản lý credential

Mỗi tích hợp cần danh tính riêng theo môi trường và mục đích. Ưu tiên cơ chế danh tính workload hoặc OAuth client credentials với scope giới hạn khi nhà cung cấp hỗ trợ. Nếu phải dùng API key hoặc secret tĩnh, lưu trong secret manager, giới hạn quyền, giới hạn nguồn sử dụng nếu có thể, đặt thời hạn và có quy trình luân chuyển, thu hồi.

Không nhúng secret trong mã frontend, ứng dụng di động, file cấu hình công khai, image container, repository, URL hoặc thông báo lỗi. Mã client được phân phối đến thiết bị người dùng có thể bị trích xuất; vì vậy không thể giữ bí mật khóa dùng chung trong đó. Không dùng chung một credential cho nhiều tích hợp hoặc nhiều môi trường nếu việc tách riêng khả thi.

### Kiểm soát đích đến và egress

Server chỉ nên kết nối đến hostname và endpoint cần thiết đã được phê duyệt. Dùng egress policy, firewall hoặc proxy để giới hạn đích, cổng và giao thức. Kiểm tra DNS và địa chỉ đích sau phân giải; ngăn request đến loopback, link-local, metadata endpoint, private network hoặc địa chỉ không được phép khi URL có thể bị tác động bởi dữ liệu đầu vào.

Đặc biệt, không cho người dùng cung cấp URL tùy ý rồi để backend tải URL đó mà không có kiểm soát. Đây là mẫu rủi ro SSRF. Nếu nghiệp vụ bắt buộc tải tài nguyên từ URL, dùng allowlist hostname, giới hạn scheme và cổng, kiểm tra mọi địa chỉ IP sau phân giải, xử lý redirect an toàn, giới hạn kích thước và timeout, đồng thời chặn truy cập mạng nội bộ ở lớp mạng. Kiểm tra chuỗi URL đơn thuần không đủ để ngăn DNS rebinding hoặc redirect đến địa chỉ cấm.

### Bảo vệ dữ liệu khi truyền và xử lý phản hồi

Dùng TLS với xác minh chứng thư hợp lệ. Với tích hợp có yêu cầu bảo đảm danh tính hai chiều, cân nhắc mutual TLS (mTLS) và quy trình cấp, gia hạn, thu hồi certificate. Không tắt xác minh hostname hoặc bỏ qua lỗi chứng thư để khắc phục sự cố tạm thời.

Phản hồi từ nhà cung cấp cũng là dữ liệu bên ngoài. Kiểm tra schema, kiểu, kích thước, mã trạng thái và giới hạn số lượng phần tử. Không tin nội dung response để thay đổi quyền hoặc trạng thái nhạy cảm nếu chưa xác minh theo quy tắc nghiệp vụ. Tránh ghi toàn bộ response vào log; loại bỏ dữ liệu cá nhân, token và thông tin thanh toán.

## 6. Bảo vệ luồng inbound và webhook

Webhook và callback thường đi từ nhà cung cấp vào endpoint công khai. Chúng có thể kích hoạt thanh toán, giao hàng, hoàn tiền, cấp quyền hoặc đồng bộ trạng thái. Do đó, không được tin payload chỉ vì nó chứa mã giao dịch hợp lệ hoặc đến từ một URL được cho là của nhà cung cấp.

Một quy trình xác minh webhook nên thực hiện các bước sau:

1. Xác định nhà cung cấp và cấu hình xác minh tương ứng với endpoint nhận.
2. Đọc đúng raw request body theo yêu cầu thuật toán chữ ký; tránh parse rồi serialize lại trước khi kiểm tra chữ ký nếu điều đó làm thay đổi byte đầu vào.
3. Xác minh chữ ký bằng secret hoặc public key đã được lấy từ nguồn tin cậy, dùng so sánh an toàn theo thời gian khi áp dụng.
4. Kiểm tra timestamp, nonce hoặc event identifier để hạn chế replay theo cơ chế nhà cung cấp hỗ trợ.
5. Kiểm tra schema, phiên bản sự kiện, kích thước, loại sự kiện và các trường bắt buộc.
6. Đối chiếu event với giao dịch nội bộ bằng định danh ổn định; kiểm tra số tiền, đơn vị tiền tệ, tài khoản merchant và trạng thái kỳ vọng.
7. Lưu event ID có tính duy nhất và xử lý idempotent để webhook gửi lại không tạo tác động nghiệp vụ trùng lặp.
8. Chỉ sau khi xác minh đầy đủ mới đưa sự kiện vào luồng cập nhật nghiệp vụ; ghi audit phù hợp.

Ví dụ header webhook có thể trông như sau; tên header và thuật toán thực tế phải theo tài liệu chính thức của nhà cung cấp:

```http
POST /integrations/payment/webhook
Content-Type: application/json
X-Provider-Timestamp: 1795867200
X-Provider-Signature: v1=<signature>

{
  "event_id": "evt_83920",
  "type": "payment.succeeded",
  "payment_id": "pay_482",
  "order_reference": "ord_482",
  "amount": 125000,
  "currency": "VND"
}
```

Pseudocode minh họa:

```text
raw_body = request.read_raw_body(max_bytes = WEBHOOK_LIMIT)
timestamp = request.header("X-Provider-Timestamp")
signature = request.header("X-Provider-Signature")

if not timestamp_is_within_allowed_window(timestamp):
    reject_request()

if not verify_provider_signature(raw_body, timestamp, signature, provider_key):
    reject_request()

event = parse_and_validate_schema(raw_body)

if event_already_processed(event.event_id):
    return success_without_repeating_side_effects()

payment = load_payment_by_provider_reference(event.payment_id)
if not matches_expected_merchant_amount_currency(event, payment):
    quarantine_event_and_alert()
else:
    process_event_idempotently(event, payment)
```

Đây là pseudocode, không thay thế tài liệu xác thực cụ thể của nhà cung cấp. Một số dịch vụ ký trên chuỗi gồm timestamp và raw body; một số dùng định dạng hoặc khóa khác. Phải triển khai đúng thuật toán, cách xoay khóa và cửa sổ thời gian do nhà cung cấp quy định. Danh sách IP nguồn có thể là lớp lọc bổ sung, nhưng không nên thay thế xác minh chữ ký vì địa chỉ mạng không chứng minh tính toàn vẹn của payload.

## 7. Kiểm soát quyền, tenant và phạm vi truy cập

Credential tích hợp cần quyền nhỏ nhất để thực hiện nhiệm vụ. Tách quyền đọc, ghi, hoàn tiền, quản trị và truy cập dữ liệu cá nhân. Nếu nhà cung cấp hỗ trợ scope, resource-level permission hoặc tài khoản con, cấu hình đúng phạm vi cần thiết. Tránh dùng token quản trị toàn tài khoản cho một tác vụ đồng bộ đơn giản.

Đối với nền tảng phục vụ nhiều tenant, gắn rõ tenant nội bộ với tài khoản hoặc workspace bên thứ ba. Khi xử lý callback, không chọn tenant chỉ dựa vào một trường `tenantId` do payload tự khai báo. Phải đối chiếu merchant account, credential, mapping đã lưu và đối tượng giao dịch trong hệ thống. Kiểm tra quyền ở cả lúc phát request lẫn lúc nhận response hoặc event.

Nếu tích hợp hỗ trợ người dùng ủy quyền truy cập, lưu mối liên hệ giữa chủ thể, tenant, consent, scope và credential. Khi người dùng thu hồi quyền hoặc rời tổ chức, cần thu hồi token, dừng đồng bộ và xử lý dữ liệu đã lưu theo chính sách.

## 8. Nhà cung cấp, nhà thầu phụ và vòng đời dữ liệu

Đánh giá nhà cung cấp theo loại dữ liệu, mức độ quan trọng của dịch vụ và tác động nếu tích hợp bị xâm nhập hoặc ngừng hoạt động. Các câu hỏi cần có câu trả lời và bằng chứng phù hợp gồm:

- Dữ liệu được xử lý ở đâu, có chuyển qua khu vực địa lý khác hay không?
- Nhà cung cấp sử dụng nhà thầu phụ nào và có cơ chế thông báo khi danh sách thay đổi không?
- Ai có thể truy cập dữ liệu tại nhà cung cấp, và việc truy cập được phê duyệt, ghi nhận, rà soát thế nào?
- Dữ liệu được mã hóa khi truyền và khi lưu trữ ra sao; ai kiểm soát khóa?
- Thời hạn lưu giữ, bản sao dự phòng và quy trình xóa dữ liệu sau khi chấm dứt dịch vụ là gì?
- Nhà cung cấp thông báo sự cố bảo mật theo kênh và thời hạn nào?
- Có lịch sử thay đổi API, quy trình vá lỗi, kiểm thử bảo mật và báo cáo độc lập phù hợp không?
- Có thể xuất dữ liệu, thu hồi credential và ngừng dịch vụ mà không làm mất khả năng vận hành cần thiết không?

Các điều khoản hợp đồng, thỏa thuận xử lý dữ liệu (DPA), cam kết bảo mật và quy trình thông báo sự cố cần phù hợp với loại dữ liệu và nghĩa vụ áp dụng. Chứng nhận hoặc báo cáo đánh giá của nhà cung cấp là bằng chứng hỗ trợ; cần xem phạm vi, thời hạn, ngoại lệ và dịch vụ thực sự được bao phủ.

Thiết kế vòng đời dữ liệu từ đầu: thu thập, truyền, xử lý, lưu trữ, truy cập, chia sẻ tiếp, sao lưu, xóa và xác nhận xóa. Khi chấm dứt tích hợp, thu hồi credential, tắt webhook, xóa hoặc yêu cầu xóa dữ liệu theo thỏa thuận, xử lý bản sao và log, đồng thời cập nhật kiểm kê tài sản và sơ đồ luồng.

## 9. Độ tin cậy, lỗi và khả năng phục hồi

Một bên thứ ba có thể chậm, ngừng hoạt động, trả lỗi không ổn định hoặc thay đổi API. Thiết kế tích hợp cần giới hạn timeout, số lần retry, khoảng chờ tăng dần và thời gian retry tối đa. Chỉ retry thao tác an toàn hoặc có idempotency key; retry một lệnh tạo giao dịch không có kiểm soát có thể gây tác động lặp.

Với xử lý bất đồng bộ, dùng hàng đợi bền vững, dead-letter queue và quy trình đối soát. Theo dõi độ trễ, số lần retry, số sự kiện lỗi, độ sâu hàng đợi và chênh lệch trạng thái giữa hai hệ thống. Không để một nhà cung cấp lỗi khiến worker chiếm hết tài nguyên hoặc làm tắc các luồng không liên quan; cân nhắc circuit breaker và giới hạn concurrency.

Xác định nguồn dữ liệu có thẩm quyền cho từng trạng thái. Nếu nhà cung cấp gửi sự kiện trễ hoặc sai thứ tự, không mặc định sự kiện đến sau luôn mới hơn. Có thể cần kiểm tra phiên bản, thời điểm nghiệp vụ, trạng thái hiện tại và truy vấn đối soát từ API chính thức. Các thao tác hoàn tiền, hủy hoặc đảo trạng thái cần quy tắc chuyển trạng thái rõ ràng.

## 10. Ví dụ: tích hợp cổng thanh toán

Giả sử ứng dụng tạo đơn hàng và sử dụng một nhà cung cấp thanh toán. Luồng được chia thành hai giai đoạn:

**Gửi yêu cầu thanh toán:** order service kiểm tra đơn hàng, tính số tiền và đơn vị tiền tệ từ dữ liệu nội bộ, sau đó đưa yêu cầu vào integration service. Integration service dùng credential riêng có scope giới hạn để gọi API nhà cung cấp qua TLS. Request có reference nội bộ và idempotency key. Log chỉ lưu mã tương quan và kết quả cần thiết, không lưu secret hoặc dữ liệu thẻ.

**Nhận kết quả:** nhà cung cấp gửi webhook. Webhook verifier xác minh chữ ký và timestamp, kiểm tra event ID, đối chiếu payment reference, merchant account, số tiền và currency. Event được lưu bền vững trước khi xử lý. Handler cập nhật trạng thái đơn hàng bằng transaction hoặc cập nhật có điều kiện, đảm bảo một event không thể ghi nhận thanh toán hai lần.

```text
create_payment(order_id, principal):
    order = load_order(order_id)
    authorize(principal, "payment:create", order)
    assert order.status == "PENDING_PAYMENT"

    amount = calculate_amount_from_server_data(order)
    key = stable_idempotency_key(order.id, order.payment_attempt)

    provider_result = payment_provider.create_payment(
        merchant_reference = order.id,
        amount = amount,
        currency = order.currency,
        idempotency_key = key
    )

    save_provider_reference(order.id, provider_result.reference)
```

Không chuyển đơn hàng sang `PAID` chỉ vì response tạo phiên thanh toán thành công hoặc client quay lại trang xác nhận. Chỉ cập nhật trạng thái đã thanh toán sau khi có bằng chứng hợp lệ theo thiết kế, ví dụ webhook đã xác minh hoặc truy vấn trạng thái giao dịch trực tiếp đến API nhà cung cấp. Khi hai nguồn báo trạng thái khác nhau, đưa vào quy trình đối soát và xử lý ngoại lệ.

## 11. Kiểm thử và giám sát luồng bên thứ ba

Kiểm thử phải bao gồm trường hợp bình thường, dữ liệu bất thường, credential sai, nhà cung cấp lỗi và sự kiện bị phát lại. Chỉ kiểm thử trên sandbox hoặc môi trường được cho phép; không tạo giao dịch thật hoặc gửi dữ liệu cá nhân thật khi không có phê duyệt và kiểm soát phù hợp.

Các tình huống kiểm thử nên gồm:

1. Credential hết hạn, bị thu hồi, sai scope hoặc thuộc môi trường khác phải bị từ chối.
2. Endpoint outbound không thể gọi hostname, IP, port hoặc scheme ngoài allowlist.
3. URL do người dùng cung cấp không thể khiến server truy cập loopback, mạng nội bộ, metadata endpoint hoặc đích bị chặn qua redirect.
4. Webhook sai chữ ký, thiếu timestamp, timestamp quá cũ hoặc sai định dạng không làm thay đổi trạng thái nghiệp vụ.
5. Webhook hợp lệ gửi lặp chỉ tạo một tác động; event đến sai thứ tự được xử lý theo quy tắc trạng thái.
6. Event có merchant, tenant, số tiền, currency hoặc reference không khớp được cách ly và cảnh báo.
7. Payload quá lớn, sai schema, chứa trường không hỗ trợ hoặc dữ liệu độc hại không vượt qua lớp xác thực đầu vào.
8. API nhà cung cấp timeout, trả 429, 5xx hoặc ngắt kết nối được xử lý bằng retry có giới hạn và không tạo giao dịch trùng.
9. Log, trace, dead-letter queue và thông báo lỗi không làm lộ secret hoặc dữ liệu nhạy cảm.
10. Khi thu hồi credential hoặc tắt tích hợp, các luồng mới bị chặn và quy trình xóa dữ liệu được kích hoạt theo chính sách.

Giám sát theo từng integration ID và môi trường. Thu thập số request, tỷ lệ lỗi, latency, timeout, retry, webhook signature failure, event duplicate, event bị cách ly, độ sâu hàng đợi và lần xoay credential gần nhất. Gắn correlation ID xuyên suốt request và event để điều tra, nhưng không dùng token hay dữ liệu cá nhân làm ID tương quan.

Khi phát hiện bất thường, cần có khả năng tạm dừng tích hợp, thu hồi hoặc xoay credential, chặn endpoint, cô lập event, đối soát giao dịch và thông báo cho chủ sở hữu. Ghi lại thời điểm, dữ liệu bị ảnh hưởng, hệ thống liên quan và quyết định khôi phục. Quy trình ứng phó cần được diễn tập trước khi xảy ra sự cố.

## 12. Checklist thiết kế third-party data flow

- [ ] Tích hợp có business owner, technical owner và mục đích được phê duyệt.
- [ ] Đã lập sơ đồ outbound, inbound, nơi lưu trữ và các ranh giới tin cậy.
- [ ] Dữ liệu được phân loại, tối thiểu hóa và giới hạn theo mục đích.
- [ ] Đã xác nhận khu vực xử lý, thời hạn lưu giữ, nhà thầu phụ và quy trình xóa.
- [ ] Mỗi tích hợp có danh tính và credential riêng, scope nhỏ nhất, lưu trữ an toàn và lịch xoay vòng.
- [ ] Outbound dùng TLS, xác minh chứng thư, egress allowlist và kiểm soát SSRF khi có URL đầu vào.
- [ ] Inbound webhook xác minh chữ ký, timestamp, schema, event ID và idempotency.
- [ ] Tenant, merchant, tài nguyên, số tiền và trạng thái được đối chiếu với dữ liệu có thẩm quyền.
- [ ] Timeout, retry, rate limit, queue, dead-letter và đối soát được thiết kế.
- [ ] Log, trace và alert không làm lộ secret hoặc dữ liệu vượt nhu cầu.
- [ ] Có kiểm thử cho credential sai, payload giả, replay, dữ liệu sai lệch và nhà cung cấp ngừng hoạt động.
- [ ] Có quy trình tạm dừng tích hợp, thu hồi credential, ứng phó sự cố và chấm dứt dịch vụ.
- [ ] Kiểm kê và sơ đồ được rà soát khi endpoint, scope, dữ liệu hoặc nhà thầu phụ thay đổi.

## Kết luận

Mỗi kết nối bên thứ ba tạo thêm một đường dữ liệu và một ranh giới tin cậy cần quản lý. Hãy biết dữ liệu nào đi đâu, ai có thể truy cập, credential cấp quyền gì, thông điệp được xác minh ra sao và dữ liệu được giữ trong bao lâu. Kiểm soát outbound, inbound, quyền, nhà thầu phụ, khả năng phục hồi và quy trình ngừng tích hợp giúp giới hạn tác động khi một thành phần bên ngoài bị lỗi hoặc bị xâm nhập.
