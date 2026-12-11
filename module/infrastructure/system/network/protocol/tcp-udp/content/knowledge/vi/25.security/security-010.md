# Xác thực thông điệp và kiểm tra quyền ở tầng ứng dụng

TCP và UDP vận chuyển dữ liệu giữa các endpoint, nhưng bản thân việc nhận được byte hoặc datagram không chứng minh người gửi là ai, có được phép thực hiện thao tác hay nội dung không bị thay đổi. Ứng dụng phải xác thực danh tính hoặc nguồn gốc thông điệp, kiểm tra tính toàn vẹn khi cần, chống phát lại và quyết định quyền truy cập trước khi thực hiện hành động.

**Xác thực (authentication)** trả lời câu hỏi “ai đang gửi yêu cầu?” hoặc “thông điệp có được tạo bởi bên nắm giữ credential hợp lệ không?”. **Phân quyền (authorization)** trả lời câu hỏi “principal này có được phép thực hiện hành động trên tài nguyên cụ thể trong ngữ cảnh hiện tại không?”. Hai bước liên quan nhưng không thay thế nhau.

TCP có thể cung cấp một kênh tin cậy theo thứ tự; TLS có thể bảo vệ tính bí mật, toàn vẹn và xác thực peer của kênh. UDP gửi datagram độc lập, nên ứng dụng thường phải chủ động xử lý xác thực, chống giả mạo, trùng lặp, đảo thứ tự và replay. Dù dùng TCP hay UDP, quyền truy cập vẫn phải được kiểm tra ở tầng ứng dụng theo từng thao tác.

## 1. Xác thực khác phân quyền như thế nào?

Một hệ thống an toàn cần phân biệt ít nhất ba câu hỏi:

- **Authentication:** credential có hợp lệ và gắn với principal nào?
- **Message integrity/origin authentication:** nội dung có bị sửa và có được tạo bởi bên nắm giữ khóa/credential tương ứng không?
- **Authorization:** principal đó có được phép thực hiện action trên resource này không?

Ví dụ, một client đã đăng nhập thành công vào dịch vụ. Việc đăng nhập chỉ xác định principal là user A. Nó không tự động cho phép user A đọc mọi hồ sơ, sửa mọi cấu hình hoặc truy cập dữ liệu của tenant khác.

| Tình huống | Xác thực | Phân quyền |
|---|---|---|
| API nhận access token hợp lệ | Token hợp lệ và xác định subject | Subject có scope/role phù hợp với endpoint không? |
| UDP telemetry có HMAC đúng | Datagram được tạo bởi bên có shared key | Thiết bị đó có được gửi loại telemetry này cho tenant này không? |
| Kết nối TLS mutual authentication | Certificate client được xác minh | Certificate identity được phép gọi operation nào? |
| Người dùng đăng nhập thành công | Danh tính người dùng đã được xác minh | Người dùng có quyền sửa resource đang yêu cầu không? |

Không nên gộp các bước này thành một điều kiện “đã kết nối thì được phép”. Kết nối chỉ là một phần của ngữ cảnh truyền thông.

## 2. Danh tính, principal và credential

**Principal** là thực thể mà hệ thống đưa ra quyết định bảo mật, chẳng hạn user, service account, thiết bị IoT, process hoặc workload. **Credential** là bằng chứng được dùng để xác thực principal:

- Password hoặc passkey.
- Access token hoặc certificate.
- API key.
- Khóa bí mật dùng cho HMAC.
- Khóa riêng dùng để ký số.
- Thông tin phiên được thiết lập qua một giao thức bảo mật.

Một địa chỉ IP hoặc UDP source port không phải credential. NAT, proxy, DHCP, VPN và spoofing có thể làm địa chỉ quan sát được khác với danh tính thực. IP allowlist có thể là một lớp policy bổ sung, nhưng không nên là bằng chứng duy nhất cho danh tính người dùng hoặc thiết bị.

Ứng dụng cần ánh xạ credential đã xác minh sang một principal ổn định. Sau đó, các quyết định phân quyền dùng principal này thay vì tin một trường user_id hoặc tenant_id tùy ý trong payload.

## 3. Xác thực ở tầng vận chuyển và ở tầng ứng dụng

TLS có thể xác thực server bằng certificate. Với mutual TLS (mTLS), client cũng trình certificate để server xác minh. Tuy nhiên, certificate hợp lệ chỉ xác định peer theo trust policy; ứng dụng vẫn cần ánh xạ certificate identity sang principal và kiểm tra quyền.

~~~text
Client ===== TLS session ===== Server
        bảo vệ kênh truyền

Ứng dụng:
  1. Xác minh TLS peer / certificate
  2. Ánh xạ peer thành principal
  3. Xác thực request hoặc token nếu giao thức yêu cầu
  4. Kiểm tra quyền trên resource và action
  5. Thực hiện nghiệp vụ
~~~

TLS bảo vệ dữ liệu trên một TLS connection. Nếu TLS kết thúc tại reverse proxy rồi proxy mở TLS connection mới đến backend, có hai TLS sessions và hai miền xác thực. Backend phải tin proxy theo cấu hình rõ ràng; nếu cần danh tính người dùng cuối, proxy phải truyền thông tin đã xác minh bằng cơ chế tin cậy và backend chỉ chấp nhận từ proxy được phép.

Với UDP, có thể dùng DTLS để cung cấp bảo vệ datagram theo mô hình bảo mật tương ứng, hoặc dùng một giao thức như QUIC chạy trên UDP với bảo mật TLS 1.3 tích hợp. Nếu xây giao thức UDP riêng, không nên tự thiết kế thuật toán mật mã; hãy dùng thư viện và giao thức đã được kiểm chứng.

## 4. Toàn vẹn thông điệp và xác thực nguồn gốc

Một checksum hoặc hash không khóa có thể phát hiện một số lỗi dữ liệu ngẫu nhiên, nhưng không chứng minh ai tạo thông điệp. Kẻ tấn công có thể thay payload rồi tính lại hash.

Các cơ chế thường gặp:

| Cơ chế | Bí mật nội dung | Phát hiện sửa đổi | Xác thực bên tạo |
|---|---|---|---|
| Hash không khóa, ví dụ SHA-256 | Không | Có thể phát hiện nếu hash được bảo vệ riêng | Không |
| HMAC với shared secret | Không | Có | Có, đối với bên nắm shared secret |
| Chữ ký số | Không tự mã hóa | Có | Có, nếu khóa công khai được xác thực |
| AEAD | Có | Có | Xác thực bằng khóa đối xứng của phiên |
| TLS/DTLS | Có | Có | Xác thực peer theo cấu hình certificate/PSK |

HMAC dùng cùng một khóa bí mật để tạo và kiểm tra message authentication code. Bất kỳ bên nào có khóa đều có thể tạo tag hợp lệ; do đó HMAC không cung cấp non-repudiation giữa các bên cùng giữ khóa.

Chữ ký số dùng khóa riêng để ký và khóa công khai để xác minh. Nó phù hợp khi nhiều bên cần xác minh thông điệp mà không được quyền tạo chữ ký. Việc tin khóa công khai vẫn cần PKI, certificate pinning hoặc cơ chế phân phối khóa đáng tin cậy.

AEAD (Authenticated Encryption with Associated Data) kết hợp mã hóa và xác thực. Nó bảo vệ ciphertext cùng associated data; tag không hợp lệ phải khiến ứng dụng loại bỏ thông điệp. Nonce/IV phải tuân thủ yêu cầu duy nhất của thuật toán với mỗi khóa.

## 5. HMAC cho thông điệp ứng dụng

HMAC thường phù hợp khi sender và receiver cùng quản lý một shared secret. Sender tính tag trên biểu diễn byte đã được chuẩn hóa; receiver tính lại tag bằng khóa tương ứng và so sánh theo cách constant-time.

Một thông điệp cần xác thực có thể bao gồm:

~~~text
protocol_version
key_id
message_type
sender_id
tenant_id
sequence_number
timestamp
payload_length
payload
~~~

Tag HMAC nên bao phủ tất cả trường có ảnh hưởng đến ý nghĩa hoặc cách định tuyến thông điệp. Nếu chỉ ký payload nhưng bỏ qua message_type, tenant_id hoặc sequence_number, kẻ tấn công có thể chuyển một payload hợp lệ sang ngữ cảnh khác.

### Ví dụ kiểm tra HMAC bằng thư viện chuẩn

Ví dụ Python sau minh họa cách tính và xác minh HMAC-SHA-256. Đây là ví dụ về kiểm tra tag; trong hệ thống thực, khóa phải được cấp phát và lưu trữ an toàn, message encoding phải được đặc tả chính xác, và cần thêm replay protection.

~~~python
import hashlib
import hmac

def make_tag(secret: bytes, canonical_message: bytes) -> bytes:
    return hmac.new(secret, canonical_message, hashlib.sha256).digest()

def verify_tag(
    secret: bytes,
    canonical_message: bytes,
    received_tag: bytes,
) -> bool:
    expected = make_tag(secret, canonical_message)
    return hmac.compare_digest(expected, received_tag)
~~~

Không dùng toán tử so sánh chuỗi hoặc byte thông thường nếu thư viện cung cấp hàm constant-time phù hợp. Không tự viết HMAC hoặc hash primitive. Tag nên có độ dài và encoding được quy định rõ; không chấp nhận tag bị cắt ngắn tùy ý.

HMAC xác thực rằng thông điệp được tạo bởi một bên nắm shared secret, nhưng không mã hóa payload. Nếu nội dung nhạy cảm cần được giữ bí mật, dùng TLS/DTLS hoặc AEAD phù hợp.

## 6. Chuẩn hóa thông điệp trước khi ký hoặc MAC

Hai bên phải tính tag trên đúng cùng một chuỗi byte. Nếu một bên ký JSON đã serialize theo thứ tự field A, B, còn bên kia parse rồi serialize lại theo thứ tự B, A, tag có thể khác dù dữ liệu logic giống nhau.

Giao thức phải định nghĩa **canonical encoding**:

- Thứ tự field cố định.
- Quy tắc byte order và độ rộng số.
- Cách biểu diễn chuỗi và Unicode.
- Phân biệt null, chuỗi rỗng và field không có.
- Quy tắc escaping và whitespace.
- Cách ghép các trường để không nhập nhằng ranh giới.
- Phiên bản giao thức và loại message.

Không nên nối chuỗi tùy tiện như user + action + resource nếu không có separator hoặc length prefix. Ví dụ chuỗi AB + C và A + BC có thể tạo cùng byte sequence. Dùng encoding có cấu trúc hoặc prefix độ dài cho từng trường.

Ví dụ canonical representation minh họa:

~~~text
version=1
message_type=telemetry
sender_id=device-42
sequence=1058
timestamp=1780000000
payload_length=12
payload=<12 bytes>
~~~

Biểu diễn thật phải là một format byte xác định, không phải phụ thuộc cách in ra màn hình. Cả hai phía cần có test vector để xác minh cùng input tạo cùng byte sequence và cùng tag.

## 7. Chống replay: thông điệp hợp lệ vẫn có thể bị gửi lại

Một HMAC hoặc chữ ký hợp lệ không chứng minh thông điệp vừa được tạo. Kẻ tấn công có thể ghi lại một message hợp lệ rồi gửi lại sau đó. Nếu message là “mở cửa”, “chuyển tiền” hoặc “đặt lại trạng thái”, replay có thể gây side effect lặp lại.

**Replay attack** là việc gửi lại một thông điệp hoặc token hợp lệ đã quan sát trước đó. Cần gắn tính mới (freshness) vào giao thức và lưu trạng thái đủ để phát hiện bản sao.

Các cách phổ biến:

- Nonce dùng một lần và được lưu vào replay cache trong thời gian hiệu lực.
- Sequence number tăng dần theo sender/session/key, receiver từ chối số đã thấy hoặc ngoài cửa sổ hợp lệ.
- Timestamp cùng cửa sổ thời gian cho phép, thường kết hợp nonce hoặc sequence number.
- Challenge-response để sender chứng minh đang phản hồi một challenge mới.
- Token có expiration ngắn, audience và nonce khi giao thức hỗ trợ.

Timestamp đơn lẻ không loại bỏ hoàn toàn replay. Một message có timestamp vẫn hợp lệ trong cửa sổ chấp nhận; kẻ tấn công có thể phát lại nhiều lần trong khoảng đó nếu receiver không lưu nonce hoặc sequence state.

## 8. Sequence number và replay window cho UDP

UDP không bảo đảm thứ tự và có thể mất hoặc lặp datagram. Nếu giao thức cần chống replay, mỗi sender hoặc security association có thể dùng sequence number:

1. Sender tăng sequence number cho mỗi message.
2. Sender đưa sequence number vào dữ liệu được MAC/ký/xác thực.
3. Receiver xác minh tag trước khi chấp nhận nội dung.
4. Receiver kiểm tra sequence number chưa được dùng và nằm trong replay window.
5. Receiver cập nhật cửa sổ chống replay một cách nguyên tử.
6. Receiver loại datagram trùng hoặc quá cũ.

~~~text
Ví dụ replay window rộng 8 sequence:

Đã nhận:  100  101  103  104
Chưa thấy: 102  105  106  107

Packet 103 gửi lại -> từ chối (duplicate)
Packet 99         -> từ chối (quá cũ)
Packet 105        -> có thể chấp nhận nếu tag hợp lệ
~~~

Vì UDP có thể đảo thứ tự, receiver không nhất thiết chỉ chấp nhận sequence_number lớn hơn giá trị cao nhất. Sliding window cho phép một số packet đến trễ nhưng vẫn nằm trong cửa sổ. Kích thước cửa sổ phải cân bằng giữa reorder thực tế và nguy cơ replay.

Sequence state cần gắn với đúng principal, key hoặc session. Không dùng một bộ đếm chung cho tất cả sender. Khi key được xoay vòng, cần quy định cách khởi tạo sequence và thời gian overlap giữa key cũ/mới để tránh chấp nhận lại packet cũ.

## 9. Xác thực trên TCP stream

TCP bảo đảm thứ tự byte trong một connection, nhưng ứng dụng vẫn cần xác định message boundary. Nếu ứng dụng xác thực từng message, MAC hoặc signature phải bao phủ frame hoàn chỉnh theo framing đã định nghĩa.

Không xác thực từng chunk recv() độc lập vì chunk có thể chỉ là một phần header, một phần payload hoặc nhiều frame ghép lại. Parser phải:

1. Đọc đủ frame theo length-prefix/delimiter đã quy định.
2. Xác thực header và payload bằng cơ chế đã chọn.
3. Kiểm tra sequence/request ID và freshness nếu cần.
4. Ánh xạ credential sang principal.
5. Kiểm tra quyền trên action/resource.
6. Chỉ sau đó mới thực hiện side effect.

TLS thường cung cấp bảo vệ toàn vẹn cho record trên connection. Tuy nhiên, nếu message được lưu hàng đợi, chuyển qua broker hoặc ghi xuống disk rồi xử lý lại ở nơi khác, ứng dụng có thể cần chữ ký/MAC ở cấp message để giữ xác thực xuyên suốt các ranh giới đó.

## 10. Xác thực trên UDP datagram

Mỗi UDP datagram là một đơn vị độc lập. Nếu ứng dụng dùng HMAC hoặc AEAD ở tầng ứng dụng, mỗi datagram cần mang đủ metadata để receiver xác định:

- Key ID hoặc security association.
- Sender/principal ID được bảo vệ bởi tag.
- Message type và protocol version.
- Sequence number hoặc nonce.
- Timestamp/expiration nếu có.
- Payload và authentication tag.

Source IP và source port có thể giúp chọn đường phản hồi hoặc áp dụng rate limit, nhưng không phải danh tính đã xác thực. UDP source address có thể bị giả mạo trên một số đường mạng; NAT cũng có thể thay đổi tuple.

Datagram phải bị loại nếu tag sai, key không hợp lệ, sequence bị replay, version không hỗ trợ hoặc length sai. Không xử lý payload trước khi xác minh tag nếu việc parse có thể gây side effect hoặc tiêu tốn tài nguyên đáng kể.

Với payload lớn, cần tránh thiết kế khiến một datagram phải phân mảnh IP. Mất một fragment có thể làm cả datagram không dùng được. Giữ message gọn, giới hạn kích thước và cân nhắc DTLS/QUIC hoặc giao thức bảo mật đã chuẩn hóa nếu nhu cầu phức tạp.

## 11. TLS, DTLS, QUIC và MAC ở tầng ứng dụng

| Cơ chế | Transport | Bảo vệ chính | Ghi chú |
|---|---|---|---|
| TLS | Thường TCP | Bí mật, toàn vẹn, xác thực peer theo cấu hình | Bảo vệ một stream connection |
| DTLS | Datagram transport, thường UDP | Bảo vệ datagram, xác thực peer và chống replay theo cấu hình | Xử lý mất và đảo thứ tự phù hợp datagram |
| QUIC | UDP | TLS 1.3 tích hợp, stream, reliability và bảo vệ packet | Ứng dụng dùng QUIC API thay vì tự xây transport |
| HMAC ở tầng ứng dụng | TCP hoặc UDP | Toàn vẹn và xác thực bên có shared key | Không mã hóa payload |
| Chữ ký số ở tầng ứng dụng | TCP hoặc UDP | Xác thực nguồn gốc theo public key và toàn vẹn | Phù hợp xác minh độc lập, chi phí cao hơn |

Chọn cơ chế theo yêu cầu. Nếu TLS/DTLS/QUIC đã đáp ứng xác thực và bảo vệ kênh, tránh tự thêm mật mã không cần thiết. Nếu cần xác minh message sau khi đi qua nhiều hệ thống, có thể cần chữ ký hoặc MAC ở cấp message.

Không nên tự ghép thuật toán mã hóa, hash và nonce thành một giao thức riêng. Dùng thư viện, profile và giao thức đã được đánh giá; cấu hình sai có thể làm mất các bảo đảm mà thuật toán riêng lẻ vốn có.

## 12. Token: xác minh trước khi dùng claim

API thường dùng bearer token để xác định principal. Bất kỳ ai nắm token có thể sử dụng nó trong phạm vi và thời hạn được cấp, vì vậy token cần được bảo vệ như credential.

Nếu dùng JWT ký số hoặc MAC, server phải xác minh:

- Chữ ký/MAC bằng thuật toán được cấu hình cho issuer tin cậy.
- Issuer (iss) đúng.
- Audience (aud) bao gồm dịch vụ hiện tại.
- Thời hạn exp chưa hết và nbf đã có hiệu lực nếu có.
- Subject (sub) được ánh xạ đúng principal.
- Scope/role/claims được phát hành bởi nguồn đáng tin và phù hợp policy.
- Key ID (kid) chỉ được dùng để tra khóa trong key set tin cậy.

Không chỉ decode payload JWT rồi tin các claim. Decode không đồng nghĩa xác minh chữ ký. Không chấp nhận thuật toán tùy ý do token tự khai báo; server phải dùng allowlist thuật toán và cấu hình issuer.

API key thường nhận diện ứng dụng hoặc client tích hợp, không nhất thiết nhận diện người dùng cuối. Không dùng một API key dùng chung cho mọi tenant nếu cần phân quyền và audit riêng.

## 13. Authorization: kiểm tra principal, action và resource

Sau khi xác thực, ứng dụng cần đánh giá quyền theo ít nhất ba yếu tố:

- **Principal:** ai đang yêu cầu?
- **Action:** muốn làm gì, ví dụ read, update, delete, publish?
- **Resource:** đối tượng nào, thuộc tenant hoặc owner nào?

Ngữ cảnh có thể bổ sung tenant, trạng thái resource, thời gian, network zone, thiết bị, mức rủi ro hoặc trạng thái phiên.

Một quyết định đơn giản:

~~~text
authorize(principal, action, resource, context):
    nếu principal không active:
        DENY
    nếu resource không thuộc tenant được phép:
        DENY
    nếu policy không cho phép action trên resource:
        DENY
    nếu điều kiện context không đạt:
        DENY
    ALLOW
~~~

Đây là mô hình minh họa. Trong triển khai thật, policy phải được quản lý tập trung hoặc theo một quy tắc nhất quán, tránh mỗi endpoint tự diễn giải role khác nhau.

### RBAC và ABAC

| Mô hình | Quyết định dựa trên | Ví dụ |
|---|---|---|
| RBAC | Role được gán cho principal | Role operator được phép xem trạng thái thiết bị |
| ABAC | Thuộc tính principal, resource, action và context | Nhân viên chỉ đọc hồ sơ thuộc đơn vị mình trong giờ làm |

RBAC dễ quản lý với nhóm quyền ổn định. ABAC linh hoạt hơn khi quyền phụ thuộc owner, tenant, loại dữ liệu hoặc ngữ cảnh. Hệ thống có thể kết hợp cả hai.

## 14. Kiểm tra quyền trên từng resource, không chỉ endpoint

Một endpoint có thể cho phép mọi người dùng đã đăng nhập gọi GET /documents/{id}, nhưng điều đó không có nghĩa mọi người đều được đọc mọi document. Server phải kiểm tra document có thuộc user/tenant hoặc được chia sẻ cho principal hiện tại không.

Ví dụ:

~~~text
Request:
  principal = user-17
  action = document.read
  resource = document-900

Policy:
  document-900.tenant_id == user-17.tenant_id
  AND user-17 has document.read

Kết quả:
  ALLOW nếu mọi điều kiện đúng
  DENY nếu bất kỳ điều kiện bắt buộc nào sai
~~~

Không tin tenant_id, owner_id hoặc role do client gửi trong body/query nếu chưa đối chiếu với danh tính đã xác thực và dữ liệu server-side. Một lỗi phổ biến là chỉ kiểm tra người dùng đã đăng nhập mà quên kiểm tra quyền trên object cụ thể, dẫn đến IDOR/BOLA.

Mọi thao tác nhạy cảm cần kiểm tra quyền ở server, kể cả khi giao diện client đã ẩn nút hoặc route. Client-side check chỉ cải thiện trải nghiệm, không phải ranh giới bảo mật.

## 15. Deny by default và least privilege

Policy nên **deny by default**: nếu không có quy tắc cho phép rõ ràng, từ chối. Quyền nên theo nguyên tắc **least privilege**: mỗi principal chỉ có quyền tối thiểu cần cho nhiệm vụ.

Thực hành:

- Tách role đọc, ghi, quản trị và vận hành.
- Giới hạn API token theo scope, tenant, service và thời hạn.
- Không cấp quyền quản trị chỉ vì một service cần đọc telemetry.
- Không cho phép wildcard resource nếu không có lý do và kiểm soát.
- Thu hồi credential khi thiết bị hoặc nhân sự rời hệ thống.
- Ghi audit cho thao tác nhạy cảm.
- Kiểm tra quyền lại khi resource hoặc ownership thay đổi.

Quyền nên được kiểm tra gần nơi thực hiện thao tác, trong cùng transaction hoặc với cơ chế đảm bảo trạng thái không bị thay đổi giữa lúc kiểm tra và lúc ghi (TOCTOU).

## 16. Xác thực thiết bị và telemetry qua UDP

Một thiết bị gửi telemetry bằng UDP có thể dùng shared key riêng. Mỗi datagram có sender ID, sequence number, timestamp, payload và HMAC. Server:

1. Kiểm tra datagram length và version.
2. Tra key theo key ID trong kho khóa tin cậy.
3. Tính lại HMAC trên canonical message.
4. So sánh tag bằng constant-time comparison.
5. Kiểm tra sequence/nonce để chống replay.
6. Ánh xạ key sang device principal.
7. Kiểm tra device có quyền gửi loại telemetry và tenant tương ứng.
8. Kiểm tra giới hạn tần suất/kích thước rồi mới lưu dữ liệu.

~~~mermaid
flowchart TD
    A["Nhận UDP datagram"] --> B["Kiểm tra length/version"]
    B --> C["Tra key theo key ID"]
    C --> D["Xác minh HMAC/AEAD tag"]
    D -->|Sai| X["Drop và ghi metric an toàn"]
    D -->|Đúng| E["Kiểm tra nonce/sequence replay"]
    E -->|Replay| X
    E -->|Mới| F["Ánh xạ credential thành device principal"]
    F --> G["Authorize device, tenant, message type"]
    G -->|Deny| X
    G -->|Allow| H["Validate payload và xử lý"]
~~~

Không nên tạo một shared key cho toàn bộ thiết bị nếu cần thu hồi từng thiết bị. Khóa riêng cho từng device hoặc nhóm nhỏ giúp giới hạn phạm vi khi một thiết bị bị lộ khóa.

## 17. Chống giả mạo UDP và phản xạ

UDP không có handshake mặc định. Một server có thể nhận datagram từ địa chỉ nguồn bị giả mạo và gửi response lớn hơn đến nạn nhân, tạo điều kiện cho phản xạ/amplification.

Biện pháp:

- Không gửi response lớn trước khi xác minh nguồn hoặc hoàn thành challenge phù hợp.
- Giới hạn kích thước response cho request chưa xác thực.
- Dùng cookie/challenge có MAC và ràng buộc với địa chỉ/nonce khi phù hợp.
- Áp dụng rate limit theo nhiều chiều: nguồn, principal, key và toàn dịch vụ.
- Không tin source IP như danh tính.
- Dùng ingress filtering ở mạng để giảm spoofing khi có thể.
- Tránh endpoint UDP công khai trả dữ liệu lớn cho một request nhỏ không xác thực.

Challenge cookie nên được tạo bằng cơ chế mật mã chuẩn, có thời hạn và gắn với dữ liệu cần thiết. Không dùng số ngẫu nhiên yếu hoặc cookie không có MAC.

## 18. Quản lý khóa và vòng đời credential

Mọi cơ chế HMAC, AEAD, token ký hoặc mTLS đều phụ thuộc vào việc quản lý khóa:

- Sinh khóa bằng cryptographically secure random generator.
- Lưu secret trong secret manager/KMS hoặc kho bảo mật phù hợp.
- Hạn chế quyền đọc khóa theo service và môi trường.
- Không commit secret vào source code, log, image hoặc file cấu hình công khai.
- Dùng key ID để hỗ trợ xoay khóa và xác định khóa cần kiểm tra.
- Có kế hoạch overlap ngắn giữa khóa cũ và mới nếu cần chuyển đổi không gián đoạn.
- Thu hồi khóa bị lộ và vô hiệu hóa credential đã mất quyền.
- Không tái sử dụng cùng một khóa cho nhiều protocol hoặc mục đích khác nhau.

Key rotation cần có quy tắc sequence/replay state rõ ràng. Nếu receiver chấp nhận cả key cũ và mới trong thời gian overlap, phải giới hạn thời gian và không để key cũ tồn tại vô hạn.

## 19. Xử lý lỗi xác thực và phân quyền

Nếu xác thực thất bại, không xử lý request như principal đã xác thực. Nếu phân quyền thất bại, không thực hiện side effect.

| Lỗi | Hành vi nên có |
|---|---|
| Credential thiếu hoặc sai | Từ chối; không tạo principal giả |
| HMAC/chữ ký sai | Drop hoặc trả lỗi chung theo giao thức; không xử lý payload |
| Token hết hạn/sai audience | Từ chối và yêu cầu credential hợp lệ |
| Nonce/sequence đã dùng | Từ chối replay |
| Principal không có quyền | Deny; không tiết lộ dữ liệu ngoài phạm vi |
| Key ID không tồn tại | Từ chối; không thử key tùy ý |
| Policy service lỗi hoặc timeout | Fail closed cho thao tác nhạy cảm |

Với UDP, phản hồi lỗi cho mọi datagram sai có thể tạo amplification hoặc tiết lộ thông tin. Nhiều hệ thống nên drop im lặng các packet không xác thực và chỉ ghi metric tổng hợp. Với TCP/HTTP, có thể trả status code phù hợp nhưng tránh tiết lộ chi tiết như “user tồn tại nhưng password sai” hoặc nội dung policy nội bộ.

## 20. Rate limiting trước và sau xác thực

Xác minh mật mã và parse payload đều tiêu tốn CPU/bộ nhớ. Hệ thống cần giới hạn request trước khi xác thực để chống DoS, đồng thời áp dụng quota theo principal sau khi xác thực.

Các lớp giới hạn có thể gồm:

- Giới hạn packet/connection ở biên mạng.
- Giới hạn byte và số request chưa xác thực.
- Giới hạn chi phí parse và số lần thử credential.
- Giới hạn theo API key, device, user, tenant hoặc service.
- Giới hạn theo loại operation và tài nguyên.
- Giới hạn tổng toàn hệ thống để bảo vệ backend.

Không chỉ rate limit theo source IP: nhiều người dùng có thể dùng chung NAT, và một nguồn có thể đổi IP. Dùng kết hợp source address, principal đã xác thực và giới hạn toàn cục.

## 21. Audit và log bảo mật

Audit log giúp trả lời ai đã làm gì, trên tài nguyên nào, khi nào và kết quả ra sao. Nên ghi:

- Principal đã xác thực và loại credential/key ID (không ghi secret).
- Action và resource identifier.
- Tenant hoặc security domain.
- Kết quả allow/deny và policy reason code phù hợp.
- Request/correlation ID.
- Thời điểm, nguồn quan sát được và service xử lý.
- Các sự kiện credential rotation/revocation.

Không ghi access token, password, HMAC secret, private key hoặc payload nhạy cảm. Log cần được bảo vệ khỏi sửa đổi, giới hạn quyền truy cập và có retention phù hợp.

Với UDP, không ghi log chi tiết cho mọi packet không hợp lệ nếu có thể bị flood. Dùng counter, sampling và rate-limited event để giữ khả năng quan sát mà không biến log thành điểm DoS.

## 22. Kiểm thử xác thực và phân quyền

Test cần bao phủ cả đường cho phép và đường từ chối:

1. Credential hợp lệ và quyền hợp lệ.
2. Credential sai, thiếu, hết hạn hoặc bị thu hồi.
3. HMAC sai một bit hoặc chữ ký không hợp lệ.
4. Message type, tenant hoặc resource bị sửa sau khi ký.
5. Replay cùng nonce/sequence.
6. UDP datagram đến sai thứ tự nhưng vẫn nằm trong replay window.
7. UDP datagram trùng hoặc quá cũ.
8. Principal hợp lệ nhưng không có quyền trên object.
9. Token hợp lệ nhưng sai issuer hoặc audience.
10. Policy service không sẵn sàng.
11. Key rotation trong thời gian overlap và sau khi key cũ hết hiệu lực.
12. Rate limit khi có nhiều packet chưa xác thực.

Kiểm thử negative path quan trọng không kém happy path. Một hệ thống chỉ chứng minh request hợp lệ được chấp nhận nhưng chưa chứng minh request không hợp lệ bị từ chối đúng cách.

## 23. Tình huống thực tế

### API TCP qua TLS

Client thiết lập TLS với API gateway. Gateway xác minh token, ánh xạ subject sang user principal và kiểm tra scope. Khi request yêu cầu đọc document, backend tiếp tục kiểm tra document thuộc tenant hoặc được chia sẻ cho user. TLS thành công không thay thế authorization trên từng document.

### UDP telemetry từ nhiều thiết bị

Mỗi thiết bị có key riêng và sequence number tăng dần. Server xác minh HMAC, loại packet replay, rồi kiểm tra device có quyền gửi metric của tenant đã đăng ký. Source IP chỉ dùng cho routing/rate limit, không dùng làm identity duy nhất.

### TCP proxy kết thúc TLS

Client xác thực TLS tới reverse proxy. Proxy chuyển request tới backend trên một TLS session khác. Backend tin danh tính client do proxy truyền chỉ khi kết nối đến từ proxy đã xác thực và header được proxy ghi đè theo policy. Nếu không, client có thể giả mạo header forwarding.

### Một user có token hợp lệ nhưng sửa object ID

Token xác thực user A thành công. User A thay document_id trong request để đọc tài liệu của user B. Nếu server chỉ kiểm tra token mà không kiểm tra ownership/tenant, hệ thống có lỗi object-level authorization. Phải kiểm tra quyền trên resource sau khi xác thực principal.

### UDP request bị gửi lại

Một lệnh điều khiển có HMAC hợp lệ bị ghi lại và gửi lại. Nếu server chỉ xác minh HMAC, lệnh có thể chạy lần nữa. Thêm sequence number hoặc nonce có trạng thái replay ở receiver, và chỉ thực hiện operation sau khi kiểm tra freshness thành công.

## 24. Những hiểu lầm thường gặp

- **TCP connection đã thiết lập nghĩa là client đã được xác thực:** không đúng. Handshake TCP không xác thực danh tính ứng dụng.
- **TLS certificate hợp lệ đồng nghĩa principal có quyền admin:** không đúng. Certificate identity cần được ánh xạ và authorize riêng.
- **Hash SHA-256 tự nó xác thực người gửi:** không đúng. Ai cũng có thể tính lại hash nếu không có secret hoặc private key.
- **HMAC mã hóa payload:** không đúng. HMAC cung cấp xác thực và toàn vẹn, không cung cấp bí mật nội dung.
- **HMAC hợp lệ chống replay:** không đúng. Cần nonce, sequence, timestamp có state hoặc cơ chế freshness.
- **UDP source IP là danh tính thiết bị:** không đúng. Địa chỉ có thể bị spoof hoặc thay đổi bởi NAT.
- **JWT chỉ cần decode là dùng được:** không đúng. Phải xác minh chữ ký/MAC, issuer, audience, thời hạn và policy.
- **Đã có role là được truy cập mọi object:** không đúng. Cần kiểm tra quyền trên resource cụ thể và tenant/owner.
- **Client ẩn nút thì server không cần kiểm tra quyền:** không đúng. Authorization phải thực hiện ở server.
- **Một API key chung là đủ cho mọi thiết bị:** không đúng khi cần thu hồi và audit theo từng thiết bị.
- **Mọi lỗi xác thực nên trả lời chi tiết:** không đúng. Phản hồi quá chi tiết có thể tiết lộ thông tin hoặc tạo amplification.
- **TCP retransmission là retry nghiệp vụ:** không đúng. TCP retransmission phục hồi byte trong một connection; retry ứng dụng có thể thực hiện side effect lần nữa.

## 25. Ghi nhớ

- Authentication xác định principal; message authentication kiểm tra nguồn gốc/toàn vẹn; authorization quyết định principal được làm gì trên resource.
- TCP handshake không xác thực ứng dụng. TLS/mTLS bảo vệ kênh và xác thực peer theo cấu hình, nhưng không thay thế policy quyền.
- Hash không khóa không xác thực nguồn; HMAC dùng shared secret; chữ ký số dùng private/public key; AEAD kết hợp mã hóa và xác thực.
- HMAC không mã hóa payload và không tự chống replay. Dùng constant-time comparison và canonical message encoding.
- Canonical encoding phải xác định thứ tự, byte order, length, version, type và cách biểu diễn từng trường.
- TCP parser phải xác thực frame hoàn chỉnh; không coi mỗi chunk recv() là một message.
- UDP cần xác thực từng datagram và xử lý spoofing, duplicate, reorder, loss và replay theo yêu cầu.
- Nonce, sequence number, replay cache hoặc sliding window giúp chống phát lại; timestamp đơn lẻ không đủ trong mọi trường hợp.
- TLS, DTLS và QUIC là các lựa chọn đã chuẩn hóa; không tự thiết kế mật mã hoặc giao thức bảo mật.
- Token cần kiểm tra signature/MAC, issuer, audience, expiry, subject và scope trước khi tin claim.
- Authorization phải kiểm tra principal, action, resource và tenant/owner ở server; áp dụng deny by default và least privilege.
- Quản lý key cần sinh ngẫu nhiên an toàn, lưu trữ bảo mật, key ID, rotation và revocation.
- Rate limit cả trước và sau xác thực; audit không được ghi secret hoặc token.
- Kiểm thử cả request hợp lệ, credential sai, replay, cross-tenant access và policy failure.

Khi xây dựng giao thức TCP hoặc UDP, hãy xác định rõ credential nào tạo ra principal, thông điệp nào được bảo vệ, cách chống replay và policy nào cho phép action trên resource. Chỉ xử lý nghiệp vụ sau khi xác thực thành công và kiểm tra quyền ở server. Cách tách bạch này giúp tránh nhầm lẫn giữa một packet đến được máy, một peer có credential hợp lệ và một principal thực sự được phép thực hiện thao tác.
