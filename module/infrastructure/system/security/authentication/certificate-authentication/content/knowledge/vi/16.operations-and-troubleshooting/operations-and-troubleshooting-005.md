# Ghi nhật ký phục vụ điều tra mà không lộ khóa hoặc dữ liệu nhạy cảm

Trong hệ thống xác thực bằng chứng chỉ số, nhật ký (log) giúp đội vận hành xác định ai hoặc dịch vụ nào đã kết nối, chứng chỉ nào được sử dụng, quá trình xác minh thành công hay thất bại và chính sách nào đã đưa ra quyết định. Khi xảy ra sự cố, log tốt giúp dựng lại trình tự sự kiện và khoanh vùng ảnh hưởng. Tuy nhiên, nếu ghi quá nhiều dữ liệu, log có thể trở thành nơi làm lộ khóa riêng, bí mật phiên, thông tin xác thực hoặc dữ liệu cá nhân.

Mục tiêu là ghi đủ bằng chứng vận hành và bảo mật để điều tra, đồng thời giảm thiểu dữ liệu nhạy cảm được thu thập. Nguyên tắc quan trọng là **ghi lại kết quả và định danh tham chiếu cần thiết, không ghi bí mật dùng để xác thực hoặc giải mã**. Nội dung áp dụng cho PKI và bảo mật nói chung, độc lập với ngôn ngữ lập trình và nền tảng triển khai.

## 1. Log cần trả lời những câu hỏi nào?

Khi điều tra một lần xác thực chứng chỉ, người vận hành thường cần trả lời:

- Sự kiện xảy ra khi nào và tại thành phần nào?
- Thành phần nào khởi tạo kết nối, và peer được xác định theo vai trò nào?
- Chứng chỉ nào đã được đánh giá? Chứng chỉ được nhận diện bằng issuer, serial number hoặc fingerprint nào?
- Chuỗi chứng chỉ có xây dựng được tới trust anchor được cấu hình không?
- Các kiểm tra thời hạn, thu hồi, danh tính, Key Usage và Extended Key Usage cho kết quả gì?
- Bằng chứng kiểm soát khóa riêng có hợp lệ không?
- Kết quả cuối cùng là chấp nhận, từ chối hay trạng thái chưa xác định? Lý do cụ thể là gì?
- Quyết định có liên quan tới phiên, yêu cầu hoặc sự kiện quản trị nào khác không?
- Ai đã thay đổi trust store, chính sách, chứng chỉ hoặc cấu hình liên quan trước khi sự cố xảy ra?

Log nên giúp trả lời các câu hỏi này bằng metadata và mã lý do có cấu trúc. Thông thường không cần ghi nội dung khóa, dữ liệu bắt tay thô hoặc toàn bộ payload ứng dụng để chứng minh một lần xác minh đã thành công hay thất bại.

## 2. Phân biệt log vận hành, log kiểm toán và dữ liệu chẩn đoán

Các loại dữ liệu quan sát có mục tiêu và mức độ nhạy cảm khác nhau:

| Loại dữ liệu | Mục đích | Nội dung phù hợp |
| --- | --- | --- |
| Log vận hành | Theo dõi tình trạng dịch vụ và khắc phục lỗi | Thời điểm, thành phần, mã sự kiện, độ trễ, kết quả và mã lỗi đã chuẩn hóa |
| Log bảo mật | Phát hiện và điều tra hành vi bất thường | Kết quả xác minh, principal đã ánh xạ, issuer/serial hoặc fingerprint, quyết định chính sách và dấu hiệu bất thường |
| Audit log | Chứng minh ai đã thực hiện thay đổi hoặc hành động quan trọng | Người thực hiện, hành động, đối tượng, thời điểm, phê duyệt, giá trị trước/sau ở dạng an toàn và kết quả |
| Dữ liệu chẩn đoán tạm thời | Điều tra lỗi khó tái hiện | Thông tin kỹ thuật tối thiểu, được phê duyệt, giới hạn thời gian và có kiểm soát truy cập chặt hơn |
| Trace hoặc telemetry | Theo dõi luồng xử lý qua nhiều thành phần | Trace ID, span ID, thời lượng, tên thao tác và trạng thái; không mang token hoặc payload bí mật |

Không nên gom mọi dữ liệu vào một tệp log có quyền truy cập rộng. Audit log cho thay đổi trust anchor hoặc quyền phát hành chứng chỉ thường cần mức bảo vệ và lưu giữ cao hơn log debug thông thường.

## 3. Những trường nên ghi trong sự kiện xác thực chứng chỉ

Một bản ghi có cấu trúc giúp tìm kiếm và tương quan dễ hơn. Tùy hệ thống, các trường hữu ích có thể gồm:

### Thông tin sự kiện và thời gian

- `event_time`: thời điểm sự kiện xảy ra, chuẩn hóa theo UTC.
- `ingest_time`: thời điểm hệ thống tập trung nhận log, giúp phát hiện độ trễ chuyển log.
- `event_id`: mã sự kiện duy nhất.
- `correlation_id` hoặc `trace_id`: mã liên kết các bản ghi của cùng một yêu cầu hoặc luồng xử lý.
- `event_type`: loại sự kiện, chẳng hạn xác minh chứng chỉ, thu hồi, thay đổi trust store hoặc từ chối phân quyền.
- `severity`: mức độ nghiêm trọng theo quy ước thống nhất.

### Thành phần và ngữ cảnh kết nối

- Tên dịch vụ, thành phần hoặc vai trò đang xử lý.
- Môi trường và vùng triển khai, nếu cần cho điều tra.
- Vai trò peer: client, server, CA, OCSP responder hoặc proxy tin cậy.
- Định danh dịch vụ đích đã được chuẩn hóa; hạn chế ghi địa chỉ hoặc thông tin mạng chi tiết nếu không cần thiết.
- Phiên bản giao thức và nhóm thuật toán được thương lượng, khi chúng liên quan tới lỗi.

### Thông tin chứng chỉ ở dạng tham chiếu

- Issuer đã chuẩn hóa và serial number của chứng chỉ.
- Fingerprint SHA-256 của chứng chỉ hoặc khóa công khai khi cần phân biệt chính xác.
- Thời hạn `Not Before` và `Not After`, hoặc kết quả kiểm tra thời hạn.
- Kết quả xây dựng đường dẫn và định danh trust anchor được chọn.
- Kết quả kiểm tra SAN/danh tính đích, KU, EKU và Basic Constraints khi liên quan.
- Kết quả trạng thái thu hồi: `good`, `revoked`, `unknown`, không truy cập được hoặc dữ liệu quá cũ.
- Loại khóa, thuật toán và kích thước khóa ở dạng metadata, không ghi vật liệu khóa.

### Kết quả và lý do

- `outcome`: `accepted`, `rejected` hoặc `indeterminate`.
- `reason_code`: mã lý do ổn định như `UNTRUSTED_CHAIN`, `NAME_MISMATCH`, `CERTIFICATE_EXPIRED`, `CERTIFICATE_REVOKED`, `INVALID_EKU`, `INVALID_KEY_USAGE` hoặc `PROOF_OF_POSSESSION_FAILED`.
- `policy_id` và phiên bản chính sách được áp dụng.
- `duration_ms`: thời gian xử lý, nếu hữu ích.
- Mã tương quan tới yêu cầu ứng dụng hoặc phiên, ở dạng không tiết lộ bí mật.

Không phải sự kiện nào cũng cần mọi trường. Chỉ ghi các trường phục vụ mục đích đã xác định và tránh sao chép dữ liệu nhận diện cá nhân đầy đủ nếu một định danh nội bộ đã đủ để điều tra.

## 4. Những dữ liệu tuyệt đối không nên ghi vào log thông thường

Log không phải nơi lưu bí mật hoặc bản sao dự phòng của vật liệu xác thực. Không ghi các dữ liệu sau vào log vận hành, debug, trace hay audit thông thường:

- Khóa riêng dưới bất kỳ dạng nào: PEM, DER, PKCS#1, PKCS#8, PKCS#12 đã trích xuất hoặc nội dung khóa trong bộ nhớ.
- Seed, entropy, secret scalar, private exponent hoặc dữ liệu bí mật tương đương của thuật toán khóa.
- Mật khẩu, passphrase, PIN của thiết bị bảo vệ khóa, bí mật mở khóa kho khóa hoặc thông tin xác thực quản trị.
- TLS traffic secrets, master secret, pre-master secret, nội dung key log hoặc dữ liệu cho phép giải mã phiên.
- PSK, khóa bảo vệ session ticket, session ticket còn dùng được hoặc bí mật resumption.
- Access token, refresh token, bearer token, cookie phiên, API key hoặc mật khẩu người dùng.
- Toàn bộ nội dung yêu cầu/ phản hồi nếu có thể chứa dữ liệu cá nhân, bí mật nghiệp vụ hoặc thông tin xác thực.
- Nội dung bộ nhớ, core dump hoặc bản chụp tiến trình có khả năng chứa khóa và bí mật.

Không được ghi các dữ liệu này chỉ để “dễ debug”. Nếu cần thu thập bằng chứng đặc biệt trong một sự cố, phải dùng quy trình điều tra được phê duyệt, vùng lưu trữ chuyên biệt, mã hóa, kiểm soát truy cập, thời hạn lưu ngắn và người chịu trách nhiệm rõ ràng. Không biến quy trình ngoại lệ thành chế độ log thường trực.

## 5. Dữ liệu không phải bí mật nhưng vẫn cần giảm thiểu

Không phải mọi dữ liệu công khai đều vô hại khi tập trung và liên kết ở quy mô lớn. Chứng chỉ X.509 thường chứa khóa công khai, nhưng có thể chứa tên cá nhân, địa chỉ email, tên thiết bị, cấu trúc nội bộ hoặc thông tin tổ chức.

Các dữ liệu nên cân nhắc trước khi ghi:

- Subject Distinguished Name và SAN đầy đủ.
- Địa chỉ IP nội bộ, tên máy, tên miền nội bộ và cấu trúc mạng.
- Toàn bộ chứng chỉ hoặc chuỗi chứng chỉ.
- CSR, kể cả khi CSR chỉ chứa khóa công khai và thuộc tính chủ thể.
- Nội dung CRL hoặc OCSP response đầy đủ.
- Đường dẫn tệp, tên kho khóa, vị trí thiết bị bảo vệ khóa hoặc định danh phần cứng chi tiết.
- User-Agent, địa chỉ nguồn và metadata có thể kết hợp để nhận diện một cá nhân.

Ưu tiên ghi định danh đã chuẩn hóa hoặc tham chiếu tối thiểu. Ví dụ, thay vì ghi toàn bộ SAN chứa thông tin cá nhân, có thể ghi loại danh tính, mã principal nội bộ và kết quả so khớp. Nếu cần nhận diện chính xác chứng chỉ, dùng issuer + serial hoặc fingerprint đã được phê duyệt cho mục đích kiểm toán.

Fingerprint chứng chỉ không phải khóa bí mật, nhưng vẫn có thể liên kết hoạt động của cùng một thiết bị hoặc cá nhân qua nhiều hệ thống. Cần bảo vệ và giới hạn truy cập theo chính sách dữ liệu.

## 6. Nhận diện chứng chỉ mà không ghi nội dung nhạy cảm

Để điều tra, thường cần biết chính xác chứng chỉ nào đã được sử dụng. Có thể dùng các tham chiếu sau:

- **Issuer + serial number:** nhận diện chứng chỉ trong phạm vi CA phát hành. Không nên chỉ ghi serial nếu hệ thống có nhiều issuer.
- **Fingerprint SHA-256 của chứng chỉ:** dấu vân tay ổn định của toàn bộ chứng chỉ, hữu ích khi chứng chỉ có cùng subject nhưng khác nội dung hoặc thời hạn.
- **Fingerprint SPKI:** dấu vân tay của SubjectPublicKeyInfo, hữu ích để nhận biết cùng khóa công khai qua các chứng chỉ được cấp lại, nhưng cần hiểu nó không phân biệt hai chứng chỉ có cùng khóa.
- **Principal ID nội bộ:** định danh đã ánh xạ sau khi xác minh, phù hợp để tương quan với log phân quyền mà không lặp lại dữ liệu nhận diện thô.

Chọn định danh theo câu hỏi điều tra. Nếu cần phân biệt từng lần cấp chứng chỉ, dùng issuer + serial hoặc fingerprint chứng chỉ. Nếu cần phát hiện cùng khóa được dùng trong nhiều chứng chỉ, fingerprint SPKI có thể hữu ích. Nếu cần theo dõi quyền của một dịch vụ, principal ID nội bộ thường phù hợp hơn.

Không dùng fingerprint thay cho xác minh chữ ký, chuỗi hoặc danh tính. Fingerprint chỉ là tham chiếu để nhận diện dữ liệu đã quan sát.

## 7. Mã lý do ổn định và thông báo an toàn

Log nên dùng mã lý do có cấu trúc thay vì chỉ ghi một chuỗi lỗi tự do. Ví dụ:

| Mã lý do | Ý nghĩa | Thông tin chẩn đoán nên có |
| --- | --- | --- |
| `NO_CLIENT_CERTIFICATE` | Không nhận được chứng chỉ máy khách trong chế độ bắt buộc | Endpoint, chính sách yêu cầu chứng chỉ, phiên bản TLS |
| `UNTRUSTED_CHAIN` | Không xây dựng được đường dẫn tới trust anchor được chấp nhận | Issuer, số lượng chứng chỉ chuỗi, trust anchor/policy được chọn nếu có |
| `NAME_MISMATCH` | Danh tính chứng chỉ không khớp peer mong đợi | Loại kiểm tra danh tính và kết quả; hạn chế ghi tên đầy đủ nếu nhạy cảm |
| `CERTIFICATE_EXPIRED` | Chứng chỉ hết hạn hoặc chưa có hiệu lực | Kết quả so sánh thời gian, mốc thời hạn |
| `CERTIFICATE_REVOKED` | Trạng thái thu hồi xác nhận đã thu hồi | Nguồn trạng thái, thời điểm cập nhật, reason code nếu có |
| `REVOCATION_UNKNOWN` | Không xác định được trạng thái thu hồi | CRL/OCSP freshness, lỗi truy cập hoặc phản hồi unknown |
| `INVALID_EKU` | EKU không phù hợp mục đích | OID mục đích yêu cầu và kết quả chính sách |
| `INVALID_KEY_USAGE` | KU không cho phép thao tác cần thiết | Thao tác yêu cầu và bit KU thiếu |
| `PROOF_OF_POSSESSION_FAILED` | Bằng chứng kiểm soát khóa riêng không hợp lệ | Loại bước xác minh thất bại, không ghi chữ ký hoặc bí mật |
| `UNSUPPORTED_ALGORITHM` | Thuật toán hoặc tham số không được hỗ trợ | Tên thuật toán và chính sách tương thích |
| `AUTHORIZATION_DENIED` | Principal hợp lệ nhưng không có quyền hành động | Principal ID, tài nguyên/action đã chuẩn hóa, policy ID |

Thông báo cho người dùng hoặc peer nên ngắn gọn và không tiết lộ cấu trúc trust store, tên CA nội bộ, phiên bản phần mềm hoặc chi tiết giúp kẻ tấn công dò cấu hình. Log nội bộ được kiểm soát có thể chứa thêm mã nguyên nhân, nhưng vẫn phải tránh bí mật và dữ liệu không cần thiết.

## 8. Ví dụ log có cấu trúc

Một sự kiện xác minh máy khách có thể được ghi ở dạng JSON với các trường tối thiểu như sau:

```json
{
  "event_time": "2026-12-12T04:20:31.482Z",
  "event_id": "evt-7f2a91",
  "correlation_id": "req-81c3d0",
  "event_type": "certificate.client_authentication",
  "service": "inventory-api",
  "peer_role": "client",
  "principal_id": "svc-inventory-reader",
  "certificate": {
    "issuer_id": "ca-prod-02",
    "serial_ref": "serial-redacted-or-normalized",
    "fingerprint_sha256": "sha256:ab12...89ef",
    "chain_valid": true,
    "eku_check": "pass",
    "key_usage_check": "pass",
    "revocation_status": "good"
  },
  "policy_id": "mtls-client-policy-v4",
  "outcome": "accepted",
  "reason_code": "AUTHENTICATION_SUCCESS",
  "duration_ms": 18
}
```

Đây là ví dụ cấu trúc, không phải định dạng bắt buộc. Các giá trị nhận diện đã được rút gọn hoặc thay bằng mã tham chiếu. Không đưa chứng chỉ riêng tư, khóa riêng, token, ticket hoặc payload vào trường log.

Ví dụ một lần từ chối do trạng thái thu hồi chưa xác định:

```json
{
  "event_time": "2026-12-12T04:21:02.105Z",
  "event_id": "evt-7f2a92",
  "correlation_id": "req-81c3d1",
  "event_type": "certificate.validation",
  "service": "inventory-api",
  "certificate_ref": "sha256:cd34...102a",
  "revocation_status": "unknown",
  "revocation_source": "internal-ocsp",
  "freshness": "stale",
  "outcome": "rejected",
  "reason_code": "REVOCATION_UNKNOWN",
  "policy_id": "mtls-client-policy-v4"
}
```

Log này cho biết vì sao yêu cầu bị từ chối và nguồn trạng thái nào có vấn đề, nhưng không lưu phản hồi OCSP nguyên vẹn hoặc thông tin xác thực dùng để truy cập responder.

## 9. Ví dụ log không an toàn

Không ghi log theo kiểu:

```text
DEBUG private_key=-----BEGIN PRIVATE KEY----- ...
DEBUG tls_keylog=CLIENT_TRAFFIC_SECRET_0 ...
INFO authorization=Bearer eyJ... full_cookie=session=...
DEBUG csr=<toàn bộ CSR và thuộc tính cá nhân>
DEBUG request_body=<toàn bộ dữ liệu nghiệp vụ>
```

Các trường hợp trên có thể làm lộ khóa riêng, bí mật phiên, token, cookie hoặc dữ liệu cá nhân. Thay vào đó, ghi kết quả kiểm tra, mã tham chiếu chứng chỉ, mã principal nội bộ và mã lý do. Nếu cần phân tích payload, hãy dùng dữ liệu thử nghiệm đã khử nhận diện hoặc quy trình điều tra đặc biệt được phê duyệt.

## 10. Tương quan sự kiện qua nhiều thành phần

Một lần xác thực có thể đi qua cổng TLS, proxy, dịch vụ danh tính, bộ kiểm tra thu hồi, bộ máy chính sách và ứng dụng. Mỗi thành phần có thể tạo log riêng. Nếu không có mã tương quan, điều tra viên khó xác định các bản ghi thuộc cùng một yêu cầu.

Các nguyên tắc hữu ích:

- Tạo `correlation_id` hoặc `trace_id` tại ranh giới tin cậy đầu tiên và truyền qua các thành phần nội bộ đã xác thực.
- Tạo `event_id` riêng cho mỗi sự kiện để phân biệt các bản ghi.
- Gắn principal ID và tham chiếu chứng chỉ sau khi đã xác minh; không tin giá trị danh tính do client tự gửi.
- Ghi rõ thành phần phát sinh sự kiện và thành phần đưa ra quyết định cuối.
- Truyền trace context qua proxy theo cách chống giả mạo; loại bỏ header tương quan do nguồn không tin cậy tự cung cấp.
- Giữ quan hệ giữa sự kiện xác thực, sự kiện phân quyền và hành động nghiệp vụ mà không sao chép payload nhạy cảm.

Không dùng session ticket, token hoặc cookie làm correlation ID. Mã tương quan phải được tạo riêng, không mang quyền truy cập và không thể dùng để tiếp tục phiên.

## 11. Đồng bộ thời gian và thứ tự sự kiện

Điều tra sự cố chứng chỉ phụ thuộc nhiều vào thời gian: thời điểm bắt tay, thời hạn chứng chỉ, `thisUpdate`/`nextUpdate` của CRL hoặc OCSP, thời điểm thu hồi và thời điểm thay đổi trust store.

Nên:

- Ghi thời điểm sự kiện theo UTC với độ chính xác phù hợp.
- Đồng bộ đồng hồ từ nguồn thời gian được quản trị và giám sát sai lệch.
- Ghi riêng thời điểm sự kiện và thời điểm hệ thống tập trung nhận log để nhận biết log đến trễ.
- Dùng số thứ tự hoặc mã sự kiện khi cần xác định thứ tự trong cùng một thành phần.
- Không dựa duy nhất vào timestamp từ client hoặc peer chưa được tin cậy.
- Ghi nhận sai lệch thời gian nếu nó ảnh hưởng tới đánh giá `Not Before`, `Not After` hoặc freshness của trạng thái thu hồi.

Trong hệ thống phân tán, thứ tự log nhận được có thể khác thứ tự sự kiện xảy ra. Điều tra viên cần kết hợp timestamp, correlation ID, event ID và thông tin thành phần để dựng lại chuỗi sự kiện.

## 12. Bảo vệ tính toàn vẹn và tính sẵn có của log

Log có giá trị điều tra chỉ khi người không được phép không thể âm thầm sửa hoặc xóa nó. Các biện pháp nên cân nhắc:

- Gửi log tới hệ thống tập trung qua kênh được xác thực và bảo vệ tính toàn vẹn.
- Giới hạn quyền ghi, đọc, tìm kiếm, xuất và xóa log theo vai trò.
- Tách quyền quản trị hệ thống tạo log khỏi quyền quản trị kho lưu trữ log.
- Dùng lưu trữ append-only, WORM hoặc cơ chế chống sửa đổi phù hợp với yêu cầu kiểm toán.
- Băm, ký hoặc liên kết chuỗi bản ghi khi cần phát hiện sửa đổi; quản lý khóa ký log riêng với khóa chứng chỉ dịch vụ.
- Sao lưu log và kiểm tra khả năng khôi phục.
- Cảnh báo khi nguồn log ngừng gửi, số lượng sự kiện giảm bất thường hoặc có thao tác xóa trái phép.
- Ghi audit log cho thay đổi cấu hình logging, quyền truy cập log và chính sách lưu giữ.

Hash hoặc chữ ký trên log giúp phát hiện thay đổi nhưng không bảo đảm nội dung ban đầu là đúng. Cần bảo vệ cả nguồn tạo log, đồng hồ, cấu hình và đường truyền. Không sử dụng khóa riêng của CA hoặc khóa xác thực dịch vụ để ký log nếu không có thiết kế và phân quyền riêng.

## 13. Quyền truy cập, lưu giữ và quyền riêng tư

Log bảo mật có thể chứa định danh người dùng, tên thiết bị, địa chỉ mạng và thông tin về hoạt động truy cập. Vì vậy, log cần được xem là dữ liệu nhạy cảm ngay cả khi không chứa khóa riêng.

Chính sách nên xác định:

- Ai được xem log chi tiết và ai chỉ được xem số liệu tổng hợp.
- Trường nào cần che bớt hoặc băm trước khi lưu trữ.
- Mục đích sử dụng log và nhóm người được phép truy cập.
- Thời hạn lưu theo yêu cầu pháp lý, hợp đồng, kiểm toán và nhu cầu điều tra.
- Cách xóa hoặc ẩn danh khi hết thời hạn lưu.
- Quy trình xuất log cho bên thứ ba và cách bảo vệ bản sao.
- Cách ghi nhận mọi truy cập, truy vấn hoặc xuất log nhạy cảm.

Không giữ log vô thời hạn chỉ vì có thể cần điều tra trong tương lai. Thời hạn lưu cần cân bằng nhu cầu bảo mật, yêu cầu tuân thủ và quyền riêng tư. Khi xuất log, cần kiểm tra lại dữ liệu nhạy cảm và loại bỏ các trường không liên quan.

## 14. Chống log injection và dữ liệu giả mạo

Một số giá trị trong chứng chỉ, Subject, SAN, tên dịch vụ, header hoặc thông điệp lỗi có thể chứa dữ liệu do bên ngoài kiểm soát. Nếu ghi trực tiếp vào log mà không chuẩn hóa, kẻ tấn công có thể chèn ký tự xuống dòng, dấu phân cách hoặc chuỗi giả mạo để làm sai lệch bản ghi và gây nhầm lẫn khi điều tra.

Biện pháp phòng vệ:

- Dùng logging có cấu trúc thay vì ghép chuỗi tùy tiện.
- Escape hoặc mã hóa ký tự điều khiển theo định dạng log.
- Giới hạn độ dài trường và loại bỏ ký tự không hợp lệ theo schema.
- Không coi tên Subject, SAN hoặc nội dung peer gửi là dữ liệu đã tin cậy chỉ vì nó nằm trong chứng chỉ.
- Giữ riêng trường dữ liệu thô đã được chuẩn hóa và trường hiển thị nếu thực sự cần cả hai.
- Không để dữ liệu đầu vào điều khiển tên file, đường dẫn log hoặc câu truy vấn tìm kiếm.
- Kiểm tra log viewer có hiển thị an toàn các giá trị đặc biệt hay không.

Khi phân tích log, cần phân biệt trường metadata do hệ thống tạo với trường mô tả lấy từ peer. Nếu một giá trị có thể do đối tượng bên ngoài kiểm soát, hãy xem nó là dữ liệu không tin cậy.

## 15. Quy trình điều tra sự cố xác thực chứng chỉ

Một quy trình thực tế có thể tiến hành theo các bước:

1. **Xác định sự kiện:** tìm event ID, correlation ID, dịch vụ, thời điểm và kết quả xác thực hoặc phân quyền.
2. **Nhận diện chứng chỉ:** dùng issuer + serial hoặc fingerprint để xác định đúng chứng chỉ đã được đánh giá.
3. **Dựng lại kết quả xác minh:** kiểm tra chuỗi, trust anchor, thời hạn, SAN, KU/EKU, thuật toán và trạng thái thu hồi theo log.
4. **Đối chiếu thay đổi quản trị:** tìm sự kiện cấp mới, gia hạn, thu hồi, thay CA, cập nhật trust store hoặc thay chính sách.
5. **Tương quan các thành phần:** liên kết log tại proxy, dịch vụ xác thực, responder, bộ máy phân quyền và ứng dụng.
6. **Xác định phạm vi:** tìm các principal, chứng chỉ, thiết bị, dịch vụ và phiên có liên quan.
7. **Đánh giá dữ liệu nhạy cảm:** xác định log có vô tình chứa khóa, token, cookie hoặc payload hay không; nếu có, xử lý như sự cố lộ dữ liệu.
8. **Thực hiện biện pháp khắc phục:** thu hồi chứng chỉ, thay khóa, vô hiệu hóa phiên, cập nhật trust store hoặc sửa chính sách theo nguyên nhân.
9. **Bảo toàn bằng chứng:** xuất log cần thiết qua quy trình kiểm soát, xác minh tính toàn vẹn và ghi nhận người truy cập.
10. **Rút kinh nghiệm:** điều chỉnh schema, cảnh báo, quyền truy cập và quy trình để sự cố tương tự dễ phát hiện hơn.

Không sao chép log nhạy cảm vào vé hỗ trợ, email hoặc kênh trò chuyện không được phê duyệt. Nếu cần chia sẻ, tạo bản trích xuất đã giảm thiểu dữ liệu và giữ tham chiếu tới bản gốc được bảo vệ.

## 16. Ví dụ: điều tra chứng chỉ bị từ chối do EKU

Một dịch vụ nội bộ báo lỗi khi một workload kết nối bằng mTLS. Log được thiết kế tốt có thể cho biết:

- Thời điểm và correlation ID của yêu cầu.
- Principal dự kiến hoặc mã định danh workload đã được ánh xạ.
- Issuer, serial và fingerprint của chứng chỉ được trình bày.
- Chuỗi tin cậy và thời hạn đều đạt.
- Kiểm tra EKU thất bại vì chứng chỉ không có mục đích `clientAuth` theo hồ sơ.
- Quyết định là `rejected`, reason code là `INVALID_EKU` và policy ID được áp dụng.

Điều tra viên có thể đối chiếu hồ sơ cấp phát và sự kiện gia hạn để xác định chứng chỉ bị cấp sai mục đích. Không cần ghi khóa riêng, nội dung CSR đầy đủ hoặc dữ liệu phiên để tìm nguyên nhân. Sau khi cấp chứng chỉ đúng EKU, cần xác minh lại bằng một kết nối mới và kiểm tra log cho thấy quyết định thành công.

## 17. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Ghi khóa riêng hoặc nội dung PKCS#8 vào log | Khóa có thể bị sao chép và dùng để mạo danh | Không log vật liệu khóa; nếu đã lộ, xử lý như sự cố khóa bị xâm phạm |
| Ghi TLS key log hoặc traffic secret | Có thể giải mã lưu lượng đã ghi lại | Cấm trong log thông thường; kiểm soát nghiêm ngặt mọi quy trình chẩn đoán đặc biệt |
| Ghi token, cookie hoặc Authorization header | Phiên và quyền truy cập có thể bị chiếm dụng | Loại bỏ hoặc che dữ liệu xác thực trước khi ghi |
| Ghi toàn bộ chứng chỉ/CSR không cần thiết | Lộ thông tin nhận diện và metadata nội bộ | Dùng issuer, serial, fingerprint và principal ID tối thiểu |
| Chỉ ghi “certificate error” | Không xác định được nguyên nhân để khắc phục | Dùng reason code ổn định và các kết quả kiểm tra riêng |
| Chỉ ghi serial number | Có thể nhầm chứng chỉ từ các CA khác nhau | Ghi issuer kết hợp serial hoặc fingerprint |
| Dùng timestamp không đồng bộ | Không dựng được thứ tự hoặc đánh giá sai thời hạn | Chuẩn hóa UTC, đồng bộ thời gian và ghi ingest time |
| Cho phép mọi người đọc log bảo mật | Lộ thông tin vận hành và dữ liệu cá nhân | Phân quyền theo vai trò, audit truy cập và giới hạn xuất dữ liệu |
| Log có thể bị sửa hoặc xóa mà không phát hiện | Bằng chứng điều tra mất độ tin cậy | Lưu trữ chống sửa đổi, phân tách quyền và giám sát thao tác |
| Ghi trực tiếp dữ liệu do peer kiểm soát | Log injection hoặc giả mạo bản ghi | Chuẩn hóa schema, escape ký tự và giới hạn độ dài |
| Giữ log vô thời hạn | Tăng rủi ro rò rỉ và vi phạm quyền riêng tư | Thiết lập thời hạn lưu và quy trình xóa có kiểm soát |

## 18. Trường hợp kiểm thử nên có

| Trường hợp | Kết quả cần xác nhận |
| --- | --- |
| Xác thực chứng chỉ thành công | Log có event ID, thời gian, principal ID, tham chiếu chứng chỉ và outcome; không có bí mật |
| Chứng chỉ không được tin cậy | Log có reason code và thông tin chuỗi cần thiết, không ghi toàn bộ dữ liệu không cần thiết |
| Chứng chỉ sai EKU hoặc KU | Log chỉ rõ kiểm tra thất bại và policy ID |
| Chứng chỉ bị thu hồi hoặc trạng thái unknown | Log ghi nguồn, freshness và kết quả trạng thái |
| Bằng chứng kiểm soát khóa riêng thất bại | Log ghi loại bước lỗi, không ghi chữ ký nhạy cảm hoặc khóa riêng |
| Yêu cầu ứng dụng bị từ chối phân quyền | Log liên kết principal, tài nguyên, hành động và policy ID mà không ghi payload bí mật |
| Một trường Subject/SAN chứa ký tự xuống dòng | Log vẫn giữ cấu trúc, không tạo bản ghi giả |
| Log chứa trường dài bất thường | Trường bị giới hạn hoặc chuẩn hóa, không làm hỏng hệ thống thu thập |
| Hệ thống tập trung ngừng nhận log | Có cảnh báo mất nguồn hoặc độ trễ ingest bất thường |
| Người không có quyền tìm kiếm hoặc xuất log | Truy cập bị từ chối và được audit |
| Bản ghi log bị sửa hoặc xóa | Cơ chế toàn vẹn phát hiện hoặc cảnh báo theo thiết kế |
| Yêu cầu xóa dữ liệu hết thời hạn lưu | Dữ liệu được xóa/ẩn danh theo chính sách và có bằng chứng thực hiện |
| Điều tra nhiều thành phần | Correlation ID/trace ID liên kết đúng các sự kiện liên quan |

Kiểm thử cần xác nhận cả nội dung được ghi và nội dung không được ghi. Có thể dùng dữ liệu thử nghiệm chứa marker giả để kiểm tra rằng khóa, token và payload nhạy cảm không xuất hiện trong log, trace, bản xuất hoặc thông báo lỗi.

## 19. Danh sách kiểm tra trước khi đưa logging vào vận hành

- [ ] Đã xác định mục đích của từng loại log và chủ sở hữu dữ liệu.
- [ ] Schema có event time, event ID, correlation ID, thành phần, outcome và reason code.
- [ ] Sự kiện xác thực có tham chiếu chứng chỉ đủ để điều tra nhưng không ghi vật liệu khóa.
- [ ] Có thể phân biệt lỗi chuỗi, danh tính, thời hạn, thu hồi, KU/EKU và proof of possession.
- [ ] Không ghi private key, passphrase, PIN, PSK, TLS traffic secret, token, cookie hoặc payload nhạy cảm.
- [ ] Các trường nhận diện cá nhân và metadata nội bộ được giảm thiểu hoặc che phù hợp.
- [ ] Dữ liệu do peer kiểm soát được chuẩn hóa và chống log injection.
- [ ] Timestamp được chuẩn hóa UTC và nguồn thời gian được giám sát.
- [ ] Log được truyền và lưu trữ qua kênh bảo vệ, có kiểm soát quyền truy cập.
- [ ] Có cơ chế phát hiện sửa đổi/xóa và cảnh báo khi mất nguồn log.
- [ ] Có thời hạn lưu, quy trình xóa và audit truy cập/xuất log.
- [ ] Quy trình điều tra không yêu cầu sao chép bí mật vào công cụ hoặc kênh không được phê duyệt.
- [ ] Đã kiểm thử rằng dữ liệu nhạy cảm không xuất hiện trong log, trace, crash dump hoặc thông báo lỗi.

## Ghi nhớ

- Log xác thực chứng chỉ nên ghi kết quả, mã lý do, thời gian, principal và tham chiếu chứng chỉ đủ để điều tra.
- Không ghi khóa riêng, passphrase, PIN, PSK, TLS traffic secret, token, cookie hoặc payload nhạy cảm vào log thông thường.
- Issuer + serial, fingerprint và principal ID giúp nhận diện mà không cần sao chép toàn bộ chứng chỉ hoặc dữ liệu chủ thể.
- Log cần có cấu trúc, correlation ID, thời gian UTC và reason code ổn định để liên kết sự kiện qua nhiều thành phần.
- Bảo vệ log bằng phân quyền, truyền an toàn, lưu trữ chống sửa đổi, thời hạn lưu và audit truy cập.
- Chuẩn hóa dữ liệu do peer kiểm soát để ngăn log injection và giả mạo bản ghi.
- Khi cần điều tra sâu, dùng quy trình ngoại lệ được phê duyệt và giới hạn phạm vi; không biến việc thu thập bí mật thành chế độ debug thường trực.
