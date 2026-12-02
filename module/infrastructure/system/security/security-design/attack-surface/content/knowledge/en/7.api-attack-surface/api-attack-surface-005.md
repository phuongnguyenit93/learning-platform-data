# Webhook endpoint: xác định và bảo vệ điểm nhận sự kiện

Webhook là cơ chế một hệ thống gửi HTTP request đến endpoint của hệ thống khác khi một sự kiện xảy ra. Ví dụ, cổng thanh toán gửi thông báo khi giao dịch hoàn tất, nền tảng quản lý mã nguồn gửi sự kiện khi có commit mới, hoặc dịch vụ vận chuyển báo trạng thái đơn hàng. Nhờ webhook, các hệ thống có thể trao đổi sự kiện gần thời gian thực mà không cần bên nhận liên tục truy vấn bên gửi.

**Webhook endpoint** là điểm cuối HTTP tiếp nhận các thông báo đó. Vì endpoint thường được công bố để một nhà cung cấp hoặc hệ thống bên ngoài có thể gọi, nó trở thành một phần của API attack surface. Một request đến endpoint có thể kích hoạt thay đổi trạng thái, tạo giao dịch, cập nhật tài khoản, chạy workflow hoặc đưa dữ liệu vào hệ thống nội bộ. Nếu ứng dụng tin mọi request đến, xác minh chữ ký sai, xử lý trùng lặp không an toàn hoặc dùng dữ liệu sự kiện để gọi địa chỉ tùy ý, webhook có thể trở thành đường vào để giả mạo sự kiện, phát lại request, gây quá tải hoặc truy cập vượt quyền.

Trong module `SECURITY_SECURITY_DESIGN_ATTACK_SURFACE`, cần kiểm kê webhook cùng với API, danh tính, luồng dữ liệu, ranh giới tin cậy và các dịch vụ phụ thuộc. Mục tiêu là biết endpoint nào đang nhận sự kiện, ai có quyền gửi, sự kiện nào được chấp nhận, dữ liệu đi đến đâu và cách xác minh rằng hành động được thực hiện đúng một lần theo nghiệp vụ.

## 1. Webhook endpoint hoạt động như thế nào?

Một luồng webhook điển hình có các thành phần:

1. **Event producer:** hệ thống phát sinh sự kiện, chẳng hạn dịch vụ thanh toán hoặc nền tảng SaaS.
2. **Webhook delivery service:** thành phần bên gửi tạo HTTP request, thêm metadata/chữ ký và thực hiện gửi lại khi cần.
3. **Webhook endpoint:** route HTTP của bên nhận, thường được công bố qua HTTPS.
4. **Verification layer:** xác minh nguồn gửi, chữ ký, thời gian, định dạng và tính hợp lệ của sự kiện.
5. **Processing layer:** ghi nhận sự kiện, đưa vào hàng đợi và thực hiện nghiệp vụ.
6. **Observability:** log, metric, cảnh báo và lịch sử xử lý để theo dõi giao nhận.

Ví dụ một request minh họa:

```http
POST /webhooks/payment-provider HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Provider-Event-Id: evt_01JEXAMPLE
X-Provider-Timestamp: 1790000000
X-Provider-Signature: v1=REDACTED_SIGNATURE

{"type":"payment.succeeded","data":{"payment_id":"pay_example","amount":250000}}
```

Tên header và cấu trúc body trong ví dụ chỉ để minh họa. Mỗi nhà cung cấp có thể quy định tên header, cách tạo chữ ký, chuỗi dữ liệu được ký, định dạng timestamp, phiên bản thuật toán và cách gửi lại khác nhau. Phải triển khai theo tài liệu chính thức của bên gửi; không tự giả định một định dạng chung cho mọi webhook.

Webhook thường dùng HTTP POST, nhưng phương thức, header, content type và cấu trúc payload tùy sản phẩm. Request có thể đến nhiều lần do retry, có thể đến sai thứ tự và có thể chậm hơn sự kiện thực tế. Bên nhận phải thiết kế cho những đặc tính này.

## 2. Vì sao webhook là một điểm tiếp xúc quan trọng?

Webhook endpoint nằm ở ranh giới giữa một miền bên ngoài và ứng dụng nội bộ. Request có thể mang dữ liệu từ nhà cung cấp, khách hàng, đối tác hoặc dịch vụ khác; dữ liệu đó đi qua gateway, ứng dụng và các thành phần xử lý phía sau.

Các rủi ro thường gặp gồm:

- **Giả mạo sự kiện:** tác nhân tự gửi request có body giống sự kiện hợp lệ để kích hoạt hành động trái phép.
- **Replay:** một request hợp lệ bị ghi lại rồi gửi lại để lặp giao dịch hoặc hành động.
- **Xử lý trùng lặp:** nhà cung cấp gửi lại cùng một sự kiện, nhưng bên nhận tạo nhiều đơn hàng, hoàn tiền hoặc tác vụ.
- **Sai thứ tự:** sự kiện cập nhật cũ đến sau sự kiện mới và ghi đè trạng thái hiện tại.
- **Lạm dụng dữ liệu đầu vào:** payload quá lớn, sai schema, chứa dữ liệu bất thường hoặc khai thác lỗi parser.
- **Vượt quyền giữa tenant:** sự kiện của khách hàng hoặc tài khoản này làm thay đổi dữ liệu thuộc tenant khác.
- **Từ chối dịch vụ:** số lượng request lớn, payload nặng hoặc retry dồn dập làm cạn tài nguyên.
- **Rò rỉ bí mật:** secret ký webhook, payload nhạy cảm hoặc header xác thực xuất hiện trong log và ticket.
- **SSRF ở luồng tích hợp:** ứng dụng nhận sự kiện rồi gọi URL do payload hoặc người cấu hình kiểm soát mà không giới hạn đích.

Không phải mọi endpoint webhook đều có cùng mức rủi ro. Endpoint chỉ nhận sự kiện thông tin có thể ít tác động hơn endpoint cho phép thay đổi thanh toán, quyền tài khoản, trạng thái triển khai hoặc cấu hình hạ tầng. Cần đánh giá quyền mà một sự kiện có thể kích hoạt, không chỉ đánh giá route HTTP.

## 3. Kiểm kê webhook endpoint

Một tổ chức thường có webhook từ nhiều nguồn: nhà cung cấp SaaS, hệ thống thanh toán, CRM, nền tảng CI/CD, dịch vụ thông báo, đối tác và các ứng dụng nội bộ. Endpoint có thể được tạo thủ công trong giao diện quản trị, khai báo trong IaC hoặc được đăng ký tự động qua API. Vì vậy, không nên dựa vào một danh sách duy nhất.

### 3.1. Nguồn phát hiện

Kết hợp các nguồn sau trong phạm vi tổ chức quản lý:

| Nguồn | Thông tin cần tìm |
|---|---|
| API gateway, ingress và reverse proxy | Route, hostname, method, backend, giới hạn request và chính sách xác thực |
| Repository và cấu hình ứng dụng | Route webhook, middleware, handler, event type và biến cấu hình liên quan |
| IaC và pipeline | Endpoint được triển khai, secret reference, rule mạng và cấu hình môi trường |
| Trang quản trị nhà cung cấp | URL webhook đã đăng ký, loại sự kiện, trạng thái delivery và secret/key ID |
| Cloud asset inventory | Load balancer, function, serverless endpoint, queue và dịch vụ nhận sự kiện |
| Log và hệ thống giám sát | Request đến endpoint, mã phản hồi, nguồn gửi, event ID và lỗi xác minh |
| CMDB và danh mục tích hợp | Chủ sở hữu, mục đích nghiệp vụ, nhà cung cấp và phụ thuộc |

Khi phát hiện endpoint trong mã nguồn hoặc log, cần xác minh nó còn hoạt động và có được triển khai trong môi trường nào. Một chuỗi URL cũ trong repository không tự chứng minh endpoint còn được công bố; ngược lại, endpoint được tạo trong giao diện nhà cung cấp có thể không xuất hiện trong mã nguồn.

### 3.2. Trường thông tin cần lưu

Mỗi webhook endpoint nên có một bản ghi inventory gồm:

| Trường | Nội dung |
|---|---|
| Webhook ID | Định danh duy nhất trong inventory |
| Endpoint | Hostname, route, HTTP method và môi trường |
| Event producer | Nhà cung cấp, ứng dụng hoặc hệ thống gửi |
| Owner | Nhóm sở hữu endpoint và người phụ trách tích hợp |
| Business purpose | Mục đích và hành động nghiệp vụ được kích hoạt |
| Event types | Danh sách loại sự kiện được chấp nhận |
| Authentication | HMAC, chữ ký bất đối xứng, mTLS hoặc cơ chế xác thực được dùng |
| Secret/key reference | Tham chiếu đến nơi quản lý secret hoặc public key; không lưu giá trị bí mật |
| Replay protection | Timestamp, event ID, nonce hoặc cơ chế chống phát lại |
| Authorization | Cách kiểm tra tenant, tài khoản, đối tượng và quyền nghiệp vụ |
| Network exposure | Public/private, gateway, giới hạn nguồn và rate limit |
| Data classification | Loại dữ liệu và mức độ nhạy cảm trong payload |
| Processing | Queue, worker, idempotency store và hệ thống đích |
| Retry behavior | Chính sách retry, timeout và phản hồi khi lỗi |
| Evidence | Tài liệu nhà cung cấp, cấu hình, log đã redacted và ngày xác minh |
| Lifecycle | Trạng thái hoạt động, ngày review, thời hạn và quy trình thu hồi |

Không lưu secret ký webhook, token đầy đủ hoặc payload chứa dữ liệu nhạy cảm vào inventory. Dùng secret manager reference, key ID, hash hoặc metadata không thể dùng để xác thực.

## 4. Xác minh request: chữ ký, nguồn gửi và tính toàn vẹn

Một webhook endpoint công khai không thể xác định request hợp lệ chỉ bằng cách nhìn vào URL, địa chỉ IP hoặc nội dung JSON. Cần một cơ chế xác thực mật mã hoặc cơ chế tương đương do nhà cung cấp hỗ trợ, đồng thời xác minh tính toàn vẹn của nội dung.

### 4.1. HMAC signature

Một mẫu phổ biến là HMAC: bên gửi và bên nhận dùng chung một secret để tạo và xác minh chữ ký trên dữ liệu được quy định. Bên nhận tự tính chữ ký từ request và so sánh với chữ ký nhận được. Việc so sánh cần dùng hàm constant-time phù hợp, tránh so sánh chuỗi thông thường có thể làm lộ thông tin qua thời gian xử lý.

Điểm quan trọng là phải dùng chính xác **raw request body** và chuỗi canonical mà nhà cung cấp quy định. Nếu framework parse JSON rồi serialize lại, khoảng trắng, thứ tự field, encoding hoặc biểu diễn số có thể thay đổi và khiến chữ ký không còn tương ứng với nội dung ban đầu. Không xác minh chữ ký trên một phiên bản body đã bị biến đổi.

Mẫu logic minh họa cho một giao thức giả định ký timestamp nối với dấu phân cách và raw body bằng HMAC-SHA256:

```python
import hashlib
import hmac

def verify_signature(raw_body, timestamp_text, received_signature, secret):
    # Cấu trúc signed_message phải theo tài liệu của nhà cung cấp.
    signed_message = timestamp_text.encode("ascii") + b"." + raw_body
    expected = hmac.new(secret, signed_message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, received_signature)
```

Đây chỉ là ví dụ về cách so sánh HMAC an toàn. Không sao chép cấu trúc `timestamp.body`, thuật toán, encoding hoặc định dạng chữ ký sang một nhà cung cấp khác nếu tài liệu của họ quy định khác. Trong môi trường thực tế, ưu tiên SDK chính thức đã được cập nhật và kiểm tra cách SDK xử lý raw body, key rotation và phiên bản chữ ký.

### 4.2. Chữ ký bất đối xứng

Một số nền tảng dùng chữ ký số bất đối xứng. Bên gửi ký bằng private key, bên nhận xác minh bằng public key hoặc chứng thư đã được tin cậy. Cách này tránh chia sẻ một secret ký chung, nhưng bên nhận phải quản lý key ID, public key rotation, thuật toán cho phép, chuỗi chứng thư và thời hạn tin cậy theo quy định của nhà cung cấp.

Không tự tải public key từ URL do request gửi đến rồi tin cậy ngay. Nguồn key phải được cố định hoặc xác minh theo cơ chế tin cậy chính thức của nhà cung cấp. Nếu có hỗ trợ nhiều key trong giai đoạn xoay vòng, chỉ chấp nhận key ID đang hoạt động hoặc còn trong thời gian chuyển tiếp đã được phê duyệt.

### 4.3. Không dùng IP allowlist làm xác thực duy nhất

IP allowlist có thể là một lớp giảm bề mặt tiếp cận nếu nhà cung cấp công bố dải IP ổn định và có cơ chế thông báo thay đổi. Tuy nhiên, IP nguồn không chứng minh nội dung request chưa bị sửa, sự kiện thuộc đúng tài khoản hoặc request chưa bị phát lại. Dải IP có thể thay đổi, dùng chung hạ tầng hoặc đi qua proxy.

Nếu dùng allowlist:

- Lấy dải IP từ tài liệu chính thức và có quy trình cập nhật.
- Áp dụng ở gateway/firewall phù hợp, tránh hard-code danh sách cũ trong nhiều nơi.
- Chỉ tin header proxy như `X-Forwarded-For` khi request đến từ proxy tin cậy và proxy đã loại bỏ giá trị do client tự gửi.
- Vẫn xác minh chữ ký và quyền nghiệp vụ cho từng request.

Không dùng một header do client có thể tự đặt làm bằng chứng nguồn gửi đáng tin cậy.

## 5. Chống replay và xử lý giao nhận lặp

Chữ ký hợp lệ chứng minh request được tạo bởi bên giữ khóa và nội dung phù hợp với chữ ký. Tuy nhiên, một request hợp lệ có thể bị phát lại nếu kẻ tấn công lấy được request hoặc nếu hệ thống retry. Vì vậy, cần phân biệt chống replay với idempotency.

### 5.1. Timestamp và cửa sổ chấp nhận

Nếu nhà cung cấp ký timestamp, bên nhận cần xác minh timestamp nằm trong cửa sổ thời gian cho phép, có xét đến độ lệch đồng hồ hợp lý. Cửa sổ quá rộng làm tăng thời gian request bị đánh cắp có thể phát lại; cửa sổ quá hẹp có thể từ chối request hợp lệ do độ trễ hoặc lệch đồng hồ.

Timestamp chỉ hạn chế tuổi của request. Nó không ngăn cùng một request được gửi lại nhiều lần trong cửa sổ hợp lệ. Cần thêm event ID, nonce hoặc cơ chế deduplication.

### 5.2. Event ID và idempotency

Nhà cung cấp thường cấp một event ID ổn định cho cùng một sự kiện. Bên nhận nên lưu ID này với trạng thái xử lý và đặt ràng buộc duy nhất trong kho dữ liệu để hai worker không đồng thời xử lý cùng event. Việc ghi nhận event ID và tạo công việc cần được thực hiện theo cách nguyên tử hoặc có cơ chế phục hồi tương đương.

Idempotency nghĩa là xử lý lại cùng một sự kiện không tạo thêm tác động nghiệp vụ ngoài dự kiến. Ví dụ, nhận lại `payment.succeeded` không được tạo thêm một khoản ghi có hoặc phát hành đơn hàng lần thứ hai. Có thể lưu trạng thái `received`, `processing`, `processed` hoặc `failed`, kèm thời điểm và mã tương quan.

Không chỉ dựa vào cache tạm thời hoặc bộ nhớ của một instance để chống trùng lặp; khi ứng dụng chạy nhiều instance hoặc khởi động lại, trạng thái đó có thể mất. Cần lưu bền vững theo thời hạn lưu trữ phù hợp với retry window và yêu cầu nghiệp vụ.

### 5.3. Sự kiện đến sai thứ tự

Webhook có thể đến chậm hoặc sai thứ tự. Nếu sự kiện `subscription.updated` cũ đến sau sự kiện mới hơn, ứng dụng không nên ghi đè trạng thái mới bằng dữ liệu cũ. Có thể dùng sequence number, event creation time, version của đối tượng hoặc truy vấn trạng thái hiện tại từ API chính thức của nhà cung cấp.

Thời gian phát sinh sự kiện không phải lúc nào cũng đủ để xác định thứ tự tuyệt đối; cần dựa vào cơ chế versioning hoặc quy tắc của domain nghiệp vụ. Ghi nhận các sự kiện bị bỏ qua do cũ để có thể điều tra.

## 6. Xác thực không thay thế phân quyền nghiệp vụ

Một chữ ký hợp lệ cho biết request đến từ bên giữ khóa, nhưng không có nghĩa mọi event type hoặc mọi hành động đều được phép. Endpoint cần kiểm tra event thuộc đúng tích hợp, tenant, tài khoản merchant, project hoặc đối tượng mà cấu hình endpoint đại diện.

Ví dụ, một nền tảng SaaS gửi webhook hợp lệ cho tenant A. Nếu handler chỉ tin `tenant_id` trong payload mà không đối chiếu với cấu hình tích hợp và đối tượng nội bộ, sự kiện có thể làm thay đổi dữ liệu của tenant B. Đây là lỗi phân quyền ở tầng nghiệp vụ dù chữ ký hợp lệ.

Các kiểm tra cần có:

- Endpoint hoặc integration ID được ánh xạ đến đúng tenant và tài khoản nhà cung cấp.
- Event type nằm trong allowlist đã đăng ký cho tích hợp đó.
- Đối tượng trong payload thuộc tenant hoặc tài khoản tương ứng.
- Trạng thái nghiệp vụ cho phép chuyển đổi được yêu cầu.
- Giá trị tiền tệ, đơn vị, currency, account ID hoặc resource ID được đối chiếu với bản ghi nội bộ khi cần.
- Một event không thể cấp thêm quyền, thay đổi chủ sở hữu hoặc thực hiện hành động ngoài phạm vi tích hợp.

Không dùng payload làm nguồn duy nhất cho quyết định có tác động lớn nếu có thể xác minh lại trạng thái từ API chính thức của nhà cung cấp. Ví dụ, trước khi thực hiện hành động tài chính quan trọng, ứng dụng có thể đối chiếu mã giao dịch, số tiền, đơn vị tiền tệ và trạng thái thanh toán qua kênh API đã xác thực.

## 7. Xử lý payload an toàn

Sau khi xác minh chữ ký và điều kiện request, vẫn cần coi payload là dữ liệu đầu vào bên ngoài. Chữ ký xác minh nguồn và tính toàn vẹn theo khóa, không chứng minh rằng nội dung hợp lệ về mặt nghiệp vụ hoặc an toàn để đưa vào mọi thành phần.

Các kiểm soát quan trọng:

1. Chỉ chấp nhận HTTP method và content type được quy định.
2. Giới hạn kích thước body, header, độ sâu JSON, số phần tử và thời gian xử lý.
3. Kiểm tra schema, kiểu dữ liệu, độ dài, enum và field bắt buộc.
4. Xử lý field không biết theo chính sách tương thích; không tự động thực thi hoặc ánh xạ field tùy ý vào model nội bộ.
5. Chuẩn hóa và validate ID, URL, tên file và chuỗi trước khi sử dụng.
6. Không dùng giá trị trong payload trực tiếp làm câu SQL, lệnh hệ thống, template hoặc đường dẫn file.
7. Không tải URL do payload cung cấp nếu chưa có kiểm soát SSRF và chính sách egress.
8. Giới hạn số lượng event, tần suất và số tác vụ đồng thời.
9. Không trả lại stack trace, secret hoặc thông tin nội bộ trong response lỗi.

### 7.1. Tránh SSRF qua dữ liệu sự kiện

Một số webhook chứa URL đến tài nguyên, ảnh, tài liệu hoặc callback tiếp theo. Nếu handler tự động tải URL này, tác nhân có thể lợi dụng để yêu cầu máy chủ truy cập địa chỉ nội bộ, metadata service hoặc hệ thống không được công bố.

Nếu nghiệp vụ thật sự cần lấy tài nguyên từ URL:

- Chỉ cho phép scheme và hostname phù hợp với danh sách được duyệt.
- Chặn địa chỉ loopback, private, link-local, multicast và các dải không định tuyến công khai theo chính sách.
- Xử lý DNS resolution và redirect cẩn thận; kiểm tra lại đích sau mỗi redirect và phòng DNS rebinding.
- Giới hạn cổng, thời gian, kích thước tải xuống và loại nội dung.
- Thực hiện qua dịch vụ fetch cô lập với quyền mạng tối thiểu.
- Không gửi credential nội bộ hoặc header xác thực tùy tiện đến URL bên ngoài.

Nếu không cần tải URL để xử lý sự kiện, hãy giữ URL như dữ liệu tham chiếu và không tự động truy cập.

## 8. Kiến trúc tiếp nhận và xử lý webhook

Một kiến trúc bền vững thường tách bước xác minh/giao nhận khỏi xử lý nghiệp vụ nặng:

```mermaid
flowchart LR
    Provider["Event provider"] --> Edge["HTTPS Gateway / WAF"]
    Edge --> Verify["Webhook receiver\nValidate method, size, signature"]
    Verify --> Dedup["Event ID / Idempotency store"]
    Dedup --> Queue["Durable queue"]
    Queue --> Worker["Async worker\nSchema + business authorization"]
    Worker --> App["Application services"]
    Verify --> Logs["Redacted logs and metrics"]
    Worker --> Logs
```

Luồng khuyến nghị:

1. Gateway tiếp nhận HTTPS, áp dụng giới hạn request và ghi metadata an toàn.
2. Receiver kiểm tra method, content type, kích thước và xác minh chữ ký trên raw body.
3. Receiver kiểm tra timestamp, event ID và trạng thái trùng lặp.
4. Request hợp lệ được ghi bền vững hoặc đưa vào durable queue cùng metadata cần thiết.
5. Chỉ sau khi sự kiện được lưu an toàn, endpoint mới trả phản hồi thành công theo hợp đồng của nhà cung cấp.
6. Worker kiểm tra schema và quyền nghiệp vụ, thực hiện thao tác idempotent và cập nhật trạng thái.
7. Lỗi được phân loại, retry có kiểm soát hoặc đưa vào dead-letter queue để điều tra.

Không trả `2xx` trước khi sự kiện đã được lưu bền vững nếu việc trả thành công khiến nhà cung cấp ngừng retry. Nếu ứng dụng xử lý đồng bộ, cần đặt timeout và giới hạn tài nguyên phù hợp; không để request treo lâu trong khi chờ nhiều dịch vụ phụ thuộc.

### 8.1. Retry và mã phản hồi

Nhà cung cấp có thể retry khi nhận timeout hoặc mã phản hồi nhất định. Quy tắc cụ thể tùy nền tảng. Cần hiểu rõ mã nào được retry, khoảng thời gian retry, giới hạn số lần và cách xem lại delivery bị lỗi.

- Trả mã thành công khi đã tiếp nhận và lưu sự kiện đúng theo hợp đồng.
- Trả lỗi tạm thời khi không thể lưu an toàn và muốn nhà cung cấp thử lại, nếu hợp đồng hỗ trợ.
- Trả lỗi client khi request không hợp lệ hoặc chữ ký sai theo cách nhà cung cấp quy định; tránh tạo vòng retry vô hạn.
- Không tiết lộ chi tiết xác minh chữ ký hoặc cấu hình nội bộ trong response.
- Có quy trình replay thủ công từ dashboard/queue với kiểm soát quyền và idempotency.

Không giả định tất cả nhà cung cấp xử lý `4xx` và `5xx` giống nhau. Cần ghi chính sách retry thực tế vào inventory và runbook.

## 9. Quản lý secret và vòng đời tích hợp

Secret webhook là thông tin xác thực. Nếu secret bị lộ, tác nhân có thể tạo request giả mạo hợp lệ cho đến khi secret bị thu hồi hoặc thay thế. Do đó, cần quản lý vòng đời của secret tương tự API key.

- Sinh secret bằng nguồn ngẫu nhiên mật mã và dùng secret riêng cho từng endpoint hoặc tích hợp khi có thể.
- Lưu trong secret manager; không commit vào repository, image, manifest công khai hoặc tài liệu vận hành.
- Chỉ cấp quyền đọc secret cho thành phần receiver cần sử dụng.
- Không ghi secret hoặc chữ ký đầy đủ vào log, metric, trace hay ticket.
- Có quy trình xoay vòng, thời gian chuyển tiếp và thu hồi secret cũ.
- Theo dõi key ID/version để biết endpoint đang xác minh bằng khóa nào.
- Khi ngừng tích hợp, xóa đăng ký webhook ở nhà cung cấp, thu hồi secret và gỡ route hoặc rule mạng không còn cần.

Trong giai đoạn xoay vòng, có thể cần chấp nhận đồng thời secret cũ và mới trong một khoảng thời gian ngắn nếu nhà cung cấp yêu cầu. Phải giới hạn thời gian này, theo dõi key ID và loại bỏ secret cũ sau khi xác nhận bên gửi đã chuyển sang khóa mới.

## 10. Bảo vệ endpoint khỏi lạm dụng và từ chối dịch vụ

Một endpoint công khai có thể nhận request giả, payload lớn hoặc lưu lượng tăng đột biến. Các biện pháp bảo vệ cần phù hợp với khả năng retry của nhà cung cấp để tránh làm gián đoạn tích hợp hợp lệ.

- Đặt request body limit và giới hạn header phù hợp với payload hợp lệ lớn nhất.
- Áp dụng rate limit theo endpoint, integration hoặc nguồn đã xác minh; không chỉ dựa vào IP nếu nhà cung cấp dùng hạ tầng chia sẻ.
- Giới hạn đồng thời, thời gian xử lý và số tác vụ đưa vào queue.
- Dùng queue có dung lượng, backpressure và dead-letter handling.
- Theo dõi tỷ lệ chữ ký sai, request trùng, payload lỗi, retry và queue backlog.
- Có circuit breaker hoặc cơ chế trì hoãn xử lý khi dịch vụ phía sau gặp sự cố.
- Duy trì khả năng tiếp nhận sự kiện hợp lệ trong khi worker xử lý chậm.
- Đặt cảnh báo cho lưu lượng bất thường, thay đổi nguồn, event type lạ hoặc spike lỗi.

IP allowlist, WAF và bot protection có thể bổ sung lớp giảm thiểu, nhưng không thay thế chữ ký, replay protection và phân quyền. Cấu hình WAF phải tránh chặn nhầm payload hợp lệ hoặc làm biến đổi request body trước khi xác minh chữ ký.

## 11. Logging, giám sát và điều tra

Webhook cần khả năng truy vết từ request nhận được đến sự kiện được xử lý và hành động nghiệp vụ cuối cùng. Log nên đủ để điều tra nhưng không trở thành nơi lưu secret hoặc dữ liệu cá nhân không cần thiết.

Nên ghi nhận:

- Webhook ID, integration ID, event ID và correlation ID.
- Thời điểm nhận, thời điểm sự kiện phát sinh nếu có và thời gian xử lý.
- Event type, phiên bản schema và trạng thái xác minh.
- Key ID hoặc secret version reference, không ghi giá trị secret.
- Kết quả chống replay và idempotency.
- Mã phản hồi, số lần retry, trạng thái queue và worker.
- Kết quả xử lý nghiệp vụ ở mức metadata an toàn.
- Mã lỗi có thể phân loại mà không chứa payload bí mật.

Tránh ghi toàn bộ body, header `Authorization`, chữ ký đầy đủ, cookie hoặc thông tin cá nhân nhạy cảm. Nếu cần giữ payload để điều tra, áp dụng mã hóa, phân quyền, thời hạn lưu giữ và quy trình truy cập rõ ràng; cân nhắc lưu bản đã redacted.

Các cảnh báo có ích gồm tỷ lệ chữ ký sai tăng, timestamp ngoài cửa sổ, event ID lặp bất thường, event type không được đăng ký, lỗi xử lý tăng, queue backlog kéo dài, thời gian phản hồi vượt ngưỡng và endpoint vẫn nhận request sau khi tích hợp đã bị thu hồi.

## 12. Ví dụ: webhook thanh toán

Một cửa hàng trực tuyến đăng ký endpoint `POST /webhooks/payment-provider` để nhận sự kiện thanh toán. Khi nhà cung cấp gửi `payment.succeeded`, ứng dụng cần cập nhật đơn hàng và kích hoạt quy trình giao hàng.

Luồng xử lý an toàn có thể là:

1. Gateway nhận HTTPS request và giới hạn kích thước body.
2. Receiver lấy raw body cùng header chữ ký và timestamp.
3. Receiver xác minh chữ ký theo SDK/tài liệu của nhà cung cấp.
4. Receiver kiểm tra timestamp trong cửa sổ cho phép và event ID chưa được xử lý.
5. Receiver ghi sự kiện vào kho bền vững và đánh dấu event ID theo cơ chế chống trùng.
6. Receiver trả phản hồi thành công sau khi đã lưu bền vững.
7. Worker kiểm tra event type, merchant/account, payment ID, order ID, số tiền, currency và trạng thái hiện tại.
8. Worker đối chiếu trạng thái thanh toán qua API nhà cung cấp nếu nghiệp vụ yêu cầu xác nhận bổ sung.
9. Worker cập nhật đơn hàng theo cách idempotent và ghi correlation ID để truy vết.

Nếu nhà cung cấp gửi lại cùng event ID, receiver nhận biết sự kiện đã có và không tạo tác động nghiệp vụ lần nữa. Nếu sự kiện đến sai thứ tự, worker dùng trạng thái hoặc version phù hợp để tránh đưa đơn hàng từ trạng thái mới về trạng thái cũ.

Các câu hỏi review cho endpoint này:

- Chỉ nhà cung cấp đã đăng ký mới có thể tạo sự kiện được chấp nhận không?
- Secret hoặc public key có được quản lý và xoay vòng không?
- Một request hợp lệ bị phát lại có thể tạo thêm đơn hàng hoặc giao dịch không?
- Event có thể cập nhật đơn hàng thuộc merchant hoặc khách hàng khác không?
- Payload có thể khiến worker gọi URL tùy ý hoặc xử lý tệp không an toàn không?
- Khi queue hoặc hệ thống đơn hàng ngừng hoạt động, endpoint có lưu sự kiện và xử lý retry đúng không?
- Khi ngừng tích hợp, route, secret và đăng ký webhook có được thu hồi đầy đủ không?

## 13. Kiểm thử webhook có kiểm soát

Kiểm thử cần thực hiện trên endpoint và tích hợp được cho phép, ưu tiên môi trường staging hoặc endpoint thử nghiệm của nhà cung cấp. Dùng secret thử nghiệm và payload giả, không dùng dữ liệu thanh toán hoặc dữ liệu cá nhân thật khi không cần thiết.

Các trường hợp nên kiểm tra:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Chữ ký hợp lệ và timestamp hợp lệ | Request được xác minh và tiếp nhận |
| Chữ ký sai hoặc thiếu | Request bị từ chối; không tạo tác động nghiệp vụ |
| Body bị thay đổi sau khi ký | Xác minh thất bại |
| Timestamp quá cũ hoặc ở tương lai ngoài dung sai | Request bị từ chối theo chính sách |
| Event ID đã nhận | Không xử lý tác động nghiệp vụ lần nữa |
| Event type không được đăng ký | Không thực hiện hành động ngoài allowlist |
| Tenant/resource ID không khớp | Không truy cập hoặc thay đổi dữ liệu tenant khác |
| Payload sai schema hoặc quá lớn | Bị từ chối có kiểm soát, không làm cạn tài nguyên |
| Queue hoặc dịch vụ phụ trợ tạm ngừng | Sự kiện không bị mất; retry/queue xử lý theo thiết kế |
| Secret đang trong giai đoạn xoay vòng | Chỉ các key version được phép mới được chấp nhận |
| Endpoint đã bị thu hồi | Request mới không thể kích hoạt nghiệp vụ |

Không thử phát lại request thật hoặc thay đổi trạng thái thanh toán production nếu chưa có phạm vi, dữ liệu thử nghiệm và phê duyệt phù hợp. Ghi lại thời điểm, endpoint, event ID thử nghiệm, kết quả và bằng chứng đã redacted.

## 14. Sai lầm thường gặp

- **Tin rằng URL khó đoán là đủ bảo vệ:** URL có thể bị lộ qua log, lịch sử cấu hình hoặc bên thứ ba.
- **Chỉ kiểm tra IP nguồn:** IP không chứng minh nội dung và quyền nghiệp vụ của sự kiện.
- **Parse JSON rồi mới xác minh chữ ký trên dữ liệu đã biến đổi:** có thể xác minh sai chuỗi byte so với bên gửi.
- **Tự thiết kế định dạng chữ ký:** khác biệt về canonicalization, timestamp hoặc encoding dễ tạo lỗi xác minh.
- **Không chống replay:** request hợp lệ có thể được gửi lại trong hoặc ngoài cửa sổ retry.
- **Cho rằng chữ ký hợp lệ đồng nghĩa event được phép:** vẫn cần kiểm tra tenant, event type và trạng thái nghiệp vụ.
- **Không xử lý duplicate delivery:** retry có thể tạo giao dịch hoặc hành động lặp.
- **Trả thành công trước khi lưu sự kiện:** nhà cung cấp có thể ngừng retry trong khi bên nhận đã làm mất request.
- **Xử lý nghiệp vụ nặng trong request thread:** dễ timeout và tạo retry dồn dập.
- **Tin URL trong payload:** có thể tạo SSRF nếu worker tự tải tài nguyên mà không giới hạn đích.
- **Ghi payload và secret đầy đủ vào log:** làm tăng nguy cơ lộ dữ liệu và thông tin xác thực.
- **Quên thu hồi endpoint cũ:** route và secret không còn dùng vẫn có thể bị gọi.

## 15. Tự kiểm tra

1. Vì sao webhook endpoint công khai cần xác minh chữ ký trên raw request body?
2. Chữ ký hợp lệ chứng minh điều gì và không chứng minh điều gì về quyền nghiệp vụ của sự kiện?
3. Timestamp và event ID hỗ trợ chống replay, chống xử lý trùng lặp như thế nào? Chúng giải quyết hai vấn đề giống nhau hay khác nhau?
4. Vì sao receiver nên lưu sự kiện bền vững trước khi trả phản hồi thành công cho nhà cung cấp?
5. Một payload chứa URL cần tải về có thể tạo rủi ro SSRF ra sao và cần giới hạn những gì?
6. Những trường nào nên được ghi vào inventory webhook để biết endpoint, chủ sở hữu, secret reference và hành động nghiệp vụ liên quan?
7. Khi ngừng tích hợp với nhà cung cấp, cần thu hồi những thành phần nào để đóng điểm tiếp xúc đầy đủ?

Khi trả lời được các câu hỏi này, bạn có thể kiểm kê webhook endpoint như một điểm vào API, xác định ranh giới tin cậy giữa bên gửi và bên nhận, xác minh nguồn cùng tính toàn vẹn, ngăn replay và xử lý trùng lặp, kiểm soát quyền nghiệp vụ và theo dõi vòng đời tích hợp. Đây là nền tảng để duy trì bề mặt tấn công API có thể quan sát, kiểm thử và quản lý khi hệ thống hoặc nhà cung cấp thay đổi.
