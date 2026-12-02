# Không ghi token, mật khẩu hoặc bí mật client

Keycloak xử lý những dữ liệu mà chỉ cần người khác có được là có thể tạo ra rủi ro truy cập: mật khẩu, access token, refresh token, cookie phiên và thông tin xác thực client. Khi các giá trị này đi vào log, chúng thường được sao chép tiếp sang collector, công cụ tìm kiếm, kho lưu trữ, ticket và bản sao lưu. Phạm vi lộ bí mật vì thế có thể lớn hơn nhiều so với hệ thống xác thực ban đầu.

Nguyên tắc vận hành là **ghi lại hành động, kết quả và ngữ cảnh cần thiết; không ghi vật liệu có thể dùng để chứng minh danh tính hoặc chiếm phiên**. Việc che một giá trị trên dashboard không đủ nếu dữ liệu gốc vẫn nằm trong log hoặc đã được chuyển sang nơi khác.

Bài này áp dụng cho Keycloak, proxy, ứng dụng OIDC/SAML, công cụ tự động hóa và hệ thống quan sát liên quan; không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Vì sao log trở thành một kho thông tin xác thực ngoài ý muốn?

Một bí mật có thể được bảo vệ chặt trong kho bí mật nhưng lại bị một dòng debug sao chép vào hệ thống mà nhiều người có quyền đọc. Hệ thống log còn có các đặc điểm làm rủi ro tăng:

- Thu thập tập trung từ nhiều môi trường và tenant.
- Có thời hạn lưu dài hơn vòng đời yêu cầu ban đầu.
- Cho phép tìm kiếm, xuất tệp và chia sẻ liên kết tiện lợi.
- Có bản sao, cache, snapshot và đích chuyển tiếp khác.
- Được dùng bởi nhiều đội để hỗ trợ và chẩn đoán.

Không phải mọi người đọc log đều có quyền truy cập tương đương vào hệ thống danh tính. Vì vậy, đưa một refresh token vào log có thể vô tình mở rộng quyền sử dụng token đó cho toàn bộ chuỗi người và hệ thống đọc log.

Mã hóa log và giới hạn quyền đọc là cần thiết theo mô hình vận hành, nhưng không thay thế việc loại bỏ bí mật trước khi ghi.

## 2. Những dữ liệu cần bảo vệ

### 2.1. Thông tin xác thực và vật liệu phiên

| Dữ liệu | Rủi ro khi bị ghi | Cách quan sát thay thế |
|---|---|---|
| Mật khẩu | Có thể dùng lại để đăng nhập hoặc thử ở hệ thống khác | Ghi kết quả xác thực và loại lỗi an toàn |
| Access token | Có thể sử dụng theo quyền và thời hạn của token | Ghi issuer/client theo chính sách, kết quả xác minh và mã sự kiện riêng |
| Refresh token, offline token | Có thể tiếp tục xin token theo chính sách của hệ thống | Ghi loại thao tác, client và trạng thái thành công/thất bại |
| Client secret | Có thể mạo danh client trong các luồng được cho phép | Ghi định danh client và phiên bản/tham chiếu bí mật |
| Client assertion hoặc thông tin xác thực tương tự | Có thể bị tái sử dụng trong điều kiện nhất định | Ghi phương thức xác thực, định danh khóa công khai phù hợp và kết quả |
| Cookie phiên | Có thể cho phép chiếm phiên tùy cơ chế | Ghi một correlation ID độc lập với cookie |
| OTP, mã khôi phục MFA | Có thể giúp vượt một bước xác thực | Ghi loại yếu tố và kết quả; không ghi giá trị |
| Authorization code, PKCE verifier | Là dữ liệu nhạy cảm của luồng đổi code | Ghi mã giao dịch kiểm thử hoặc request ID độc lập |
| Liên kết đặt lại mật khẩu/xác minh/hành động | Có thể mang quyền thực hiện hành động | Ghi loại hành động, kết quả và tham chiếu không chứa liên kết |
| Khóa riêng, mật khẩu kho khóa | Có thể phá vỡ ranh giới tin cậy rộng | Ghi tham chiếu kho khóa và fingerprint công khai theo chính sách |

Một authorization code có PKCE vẫn cần được bảo vệ. Không kết luận rằng nó an toàn để ghi chỉ vì còn một ràng buộc khác trong giao thức.

### 2.2. Dữ liệu giao thức cũng có thể chứa thông tin nhạy cảm

- Header `Authorization` có thể mang bearer token hoặc thông tin xác thực dạng Basic.
- `Cookie` và `Set-Cookie` có thể mang trạng thái phiên.
- Form gửi đến token endpoint có thể chứa secret, refresh token, code hoặc verifier.
- Yêu cầu introspection hoặc revocation có thể mang token và thông tin xác thực client.
- SAML response/assertion có thể chứa dữ liệu danh tính, quyền và vật liệu có thể bị lạm dụng trong điều kiện nhất định.
- URL callback hoặc liên kết hành động có thể chứa dữ liệu nhạy cảm trong query hoặc phần khác của URL.

Base64 không phải mã hóa bảo mật. Một header Basic hay một thông điệp giao thức được mã hóa biểu diễn vẫn không nên ghi chỉ vì nó khó đọc bằng mắt.

### 2.3. JWT được ký không có nghĩa payload được giữ kín

Nhiều token JWT được ký để bảo vệ tính xác thực và toàn vẹn; payload của token có thể đọc được mà không cần khóa giải mã. Việc ghi nguyên token vừa có thể lộ quyền sử dụng token, vừa lộ claims về người dùng và tổ chức.

Chỉ xóa chữ ký hoặc chỉ ghi phần payload không giải quyết toàn bộ vấn đề: claims vẫn có thể chứa dữ liệu cá nhân hoặc thông tin phân quyền. Nếu cần chẩn đoán, lấy một tập trường tối thiểu đã được duyệt thay vì ghi token nguyên vẹn hoặc payload tùy ý.

## 3. Phân loại dữ liệu quan sát thành ba nhóm

Một chính sách đơn giản có thể phân biệt:

1. **Bí mật và vật liệu xác thực**: không ghi giá trị; dùng sự kiện và tham chiếu thay thế.
2. **Dữ liệu cá nhân hoặc ngữ cảnh nhạy cảm**: chỉ ghi khi có mục đích, quyền truy cập và thời hạn phù hợp.
3. **Siêu dữ liệu vận hành cần thiết**: có thể ghi theo schema đã duyệt, với giới hạn độ dài và nguồn rõ ràng.

Ví dụ, client ID thường không phải client secret, nhưng vẫn có thể lộ tên hệ thống nội bộ. User ID không phải mật khẩu nhưng vẫn có thể liên kết về một người. Không dùng nhãn “không phải secret” để bỏ qua toàn bộ yêu cầu bảo vệ dữ liệu.

Các trường như `state`, `nonce`, mã phiên hoặc định danh giao dịch cũng cần được đánh giá trong ngữ cảnh. Nếu không cần ghi giá trị để chẩn đoán, dùng correlation ID độc lập thay vì sao chép dữ liệu giao thức.

## 4. Kiểm kê điểm có thể ghi dữ liệu

Một kế hoạch chỉ kiểm tra log của Keycloak sẽ bỏ sót nhiều đường rò rỉ.

| Lớp | Điểm thường cần kiểm tra |
|---|---|
| Proxy/cân bằng tải | URL đầy đủ, query string, header, body, log lỗi và chế độ debug |
| Keycloak | Log kỹ thuật, user/admin events, dữ liệu details/representation và listener |
| Ứng dụng OIDC/SAML | Callback, đổi code, lỗi xác minh token, exception chứa request/response |
| Tracing/APM | Thuộc tính span, URL, body, header, exception, context/baggage |
| Metrics | Nhãn bị gắn token, user hoặc giá trị đầu vào không kiểm soát |
| Công cụ triển khai | Biến môi trường, lệnh chạy, tệp cấu hình và output khi lỗi |
| Kiểm thử trình duyệt | Ảnh, video, network trace, HAR, console và artifact báo cáo |
| Hỗ trợ/điều tra | Ticket, chat, email, tệp đính kèm và bản xuất log |
| Pipeline log | Bộ đệm, log của collector, dead-letter queue, đích phụ và bản sao |

Một hệ thống có thể không ghi header trong log bình thường nhưng lại ghi toàn bộ request khi có exception. Vì thế, phải kiểm tra cả đường thành công và đường thất bại.

## 5. Ghi theo danh sách trường cho phép

### 5.1. Ưu tiên tạo bản ghi mới từ dữ liệu an toàn

Cách ít rủi ro hơn là xây dựng một đối tượng log riêng gồm những trường được phép, thay vì ghi toàn bộ request rồi cố xóa vài tên trường quen thuộc.

Ví dụ bản ghi vận hành:

```json
{
  "event": "token_exchange_failed",
  "timestampUtc": "2026-05-14T03:10:00Z",
  "environment": "production",
  "realmReference": "customer",
  "clientReference": "customer-web",
  "requestCorrelationId": "generated-noncredential-reference",
  "authenticationMethod": "configured-client-method",
  "result": "rejected",
  "errorCategory": "invalid_request",
  "durationMs": 84
}
```

Đây là schema minh họa của hệ thống quan sát, không phải cấu trúc event mặc định của Keycloak. Trường nào thực sự có và được phép lưu phải được xác định cho triển khai cụ thể.

Bản ghi không cần chứa access token, request body hay secret để cho biết lỗi xảy ra ở client nào và ở bước nào.

### 5.2. Giả mã cho ranh giới ghi log

```text
function recordAuthenticationOutcome(context, result):
    entry = new empty object
    entry.event = allowedEventName(result)
    entry.time = currentUtcTime()
    entry.realm = approvedRealmReference(context)
    entry.client = approvedClientReference(context)
    entry.correlationId = trustedIndependentCorrelationId(context)
    entry.result = normalizedOutcome(result)
    entry.errorCategory = safeErrorCategory(result)
    entry.durationMs = measuredDuration(context)

    validateEntryAgainstApprovedSchema(entry)
    emitStructuredLog(entry)
```

Đối tượng request, token response hoặc exception gốc không được đưa nguyên vẹn vào `entry`. Chuỗi lỗi từ bên ngoài cũng không tự động an toàn chỉ vì nó nằm trong trường có tên `message`.

### 5.3. Correlation ID phải độc lập với thông tin xác thực

Không dùng token, cookie phiên, authorization code hoặc mật khẩu làm correlation ID. Hãy tạo định danh quan sát riêng, có độ dài giới hạn và định dạng phù hợp.

Nếu nhận request ID từ bên ngoài, kiểm tra và chuẩn hóa trước khi ghi. Không cho dữ liệu người dùng tạo tên trường, cấu trúc log hoặc dòng log giả; dùng ghi log có cấu trúc và mã hóa phù hợp.

Băm token không tự làm một thiết kế trở nên cần thiết hoặc an toàn. Giá trị băm vẫn có thể trở thành định danh liên kết nhạy cảm. Nếu có nhu cầu tương quan đặc biệt, phải xác định mục đích, phạm vi và cơ chế phù hợp; mặc định ưu tiên định danh độc lập với credential.

## 6. Che dữ liệu: lớp phòng vệ bổ sung

### 6.1. Danh sách cấm có giới hạn

Một bộ lọc chỉ xóa trường `password` có thể bỏ sót:

- Tên khác như secret, credential hoặc dữ liệu lồng sâu.
- Khác biệt hoa/thường và tên trường do một giao thức khác sử dụng.
- Token trong chuỗi URL, exception hoặc văn bản đã ghép.
- Giá trị được mã hóa URL, Base64 hoặc nằm trong JSON dưới dạng chuỗi.
- Trường mới xuất hiện sau nâng cấp hoặc thay đổi thư viện.

Vì vậy, danh sách cấm và biểu thức nhận dạng token nên là phòng vệ bổ sung, không phải ranh giới duy nhất.

### 6.2. Che toàn giá trị nhạy cảm

Thông thường, thay giá trị bằng dấu hiệu cố định như `[REDACTED]` tốt hơn giữ vài ký tự đầu/cuối. Giữ một phần có thể không cần thiết cho chẩn đoán, làm lộ cấu trúc và tạo thói quen chia sẻ credential.

Với token, đừng chỉ che claim có tên quen thuộc rồi giữ phần còn lại. Cách thay thế phù hợp là một tóm tắt được cho phép: kết quả xác minh chữ ký, issuer hoặc audience theo chính sách và loại lỗi chuẩn hóa.

### 6.3. Che trước khi ghi và trước khi chuyển đi

Thứ tự mong muốn:

```text
Dữ liệu yêu cầu nhạy cảm
→ xử lý nghiệp vụ trong phạm vi cần thiết
→ tạo bản ghi quan sát an toàn
→ kiểm tra schema/lọc bổ sung
→ ghi hoặc chuyển tới collector
```

Nếu chỉ che ở collector, bản gốc có thể đã tồn tại trong tệp cục bộ, bộ đệm hoặc log chẩn đoán của agent. Nếu chỉ che trên dashboard, dữ liệu gốc vẫn có thể được truy vấn hoặc xuất qua giao diện khác.

Một lớp lọc sau nguồn vẫn hữu ích để giảm tác động khi nguồn có lỗi, nhưng phải công khai rằng nó không xóa những bản sao đã được ghi trước đó.

## 7. Các điểm riêng cần kiểm tra trong Keycloak

### 7.1. User events và dữ liệu details

User events hữu ích cho biết loại hoạt động, realm, client, kết quả/lỗi và danh tính nếu xác định được. Khi thu thập details, kiểm tra chính xác trường được phát sinh bởi luồng và phiên bản đang dùng.

Không mặc định mọi trường details đều an toàn để chuyển sang mọi công cụ phân tích. Ngay cả khi không có credential, chúng vẫn có thể chứa tên người dùng, địa chỉ hoặc dữ liệu đầu vào liên quan cá nhân.

### 7.2. Admin events và representation

Tùy chọn kèm representation có thể làm dữ liệu quản trị được lưu chi tiết hơn. Nó không nên được bật rộng chỉ để “có đủ mọi thứ” mà không xem nội dung thực tế.

Hãy tạo thao tác quản trị bằng dữ liệu giả, rồi kiểm tra cả kho sự kiện nội bộ, listener và đích xuất. Xác định trường nào được che hoặc bỏ qua trong phiên bản hiện tại, đồng thời không biến kết quả của một thao tác thành bảo đảm cho mọi thao tác khác.

Nhật ký luân chuyển client secret hoặc khóa nên ghi ai thực hiện, đối tượng nào, thời điểm và tham chiếu phiên bản; không ghi giá trị bí mật để làm bằng chứng.

### 7.3. Log mức debug và chẩn đoán tạm thời

Tăng mức log có thể mở rộng nội dung ở nhiều thành phần. Trước khi bật trong production:

- Chọn phạm vi hẹp nhất có thể cho mục đích điều tra.
- Kiểm tra nội dung ở môi trường phù hợp bằng dữ liệu giả.
- Đặt người chịu trách nhiệm và thời gian kết thúc.
- Kiểm soát người đọc và đích chuyển tiếp.
- Xác nhận mức log đã được trả về sau điều tra.

Không giả định một mức log luôn an toàn chỉ vì phiên bản trước không ghi credential. Phần mở rộng hoặc thư viện khác có thể thay đổi dữ liệu được ghi.

### 7.4. Phần mở rộng và listener tùy chỉnh

Nếu sử dụng thành phần tùy chỉnh, áp dụng cùng hợp đồng: chỉ xuất trường được cho phép, có giới hạn độ dài, không dump đối tượng request hoặc representation tùy ý và có kiểm thử cho nhánh lỗi.

Đây là yêu cầu về dữ liệu và hành vi, không phụ thuộc công nghệ triển khai thành phần đó.

## 8. Proxy, ứng dụng và tracing phải dùng cùng chính sách

### 8.1. Proxy và access log

Kiểm tra định dạng access log đang dùng có ghi toàn bộ URL/query, header hoặc body hay không. Các đường callback, token, introspection, revocation và hành động tài khoản cần được xem xét kỹ.

Chỉ ghi đường dẫn thay cho toàn URL có thể giảm một số rủi ro, nhưng đường dẫn cũng có thể chứa định danh hoặc dữ liệu nhạy cảm. Cần kiểm kê định dạng URL thực tế, không coi mọi path đều an toàn.

Chế độ debug của proxy và hệ thống bắt gói có thể quan sát dữ liệu rộng hơn access log. Quản lý chúng như một nguồn thu thập nhạy cảm riêng.

### 8.2. Ứng dụng OIDC/SAML

Những mẫu lỗi phổ biến gồm:

- Ghi token response khi đổi code thất bại hoặc thành công.
- Ghi nguyên `Authorization` để chẩn đoán lỗi API.
- Ghi URL callback kèm code và state.
- Ghi SAML response nguyên vẹn để xem thuộc tính.
- Ghi exception có request/response hoặc cấu hình client đi kèm.

Thay thế bằng kết quả đã chuẩn hóa và tập trường cần thiết. Nếu cần phân tích sâu một thông điệp, sử dụng dữ liệu thử nghiệm hoặc quy trình điều tra hạn chế riêng; không để cơ chế đó trở thành log thường xuyên.

### 8.3. Tracing và metrics

Không đưa token, secret hoặc cookie vào span attributes, baggage hoặc nhãn metrics. Ngoài rủi ro lộ dữ liệu, giá trị thay đổi theo từng yêu cầu có thể tạo số lượng nhãn rất lớn và làm hệ thống quan sát khó vận hành.

Kiểm tra instrumentation tự động có thu header, body, URL đầy đủ hoặc exception không. Cấu hình lọc cần áp dụng trước khi export khi có thể; bộ lọc sau đó chỉ là lớp bổ sung.

Không truyền thông tin xác thực như một phần của trace context để “tiện liên kết”. Dùng cơ chế correlation độc lập.

## 9. Artifact kiểm thử và hỗ trợ người dùng

Ảnh chụp, video trình duyệt và HAR có thể chứa thông tin không xuất hiện trong log chữ. Công cụ kiểm thử còn có thể tự đính kèm response hoặc trạng thái trình duyệt khi ca thất bại.

Cần kiểm tra chính sách ghi artifact và quyền tải xuống. Với ca dùng credential, che trường, hạn chế thu mạng hoặc chọn bằng chứng tối thiểu phù hợp. Một lần test thất bại không nên tự tải toàn bộ token response lên nơi chia sẻ rộng.

Khi hỗ trợ người dùng, không yêu cầu gửi mật khẩu, OTP, refresh token hoặc client secret qua ticket. Yêu cầu thời điểm, client/ứng dụng, mã lỗi an toàn, correlation ID và bước tái hiện. Nếu cần ảnh, hướng dẫn tránh thông tin nhạy cảm và xử lý bản nhận được theo chính sách.

## 10. Kiểm thử bằng canary giả

### 10.1. Không dùng bí mật thật làm mẫu kiểm tra

Canary ở đây là một giá trị giả, dễ nhận diện và không có khả năng xác thực, chẳng hạn một chuỗi bắt đầu bằng `TEST_ONLY_SECRET_MARKER_` với phần ngẫu nhiên riêng cho ca kiểm thử.

Đưa các giá trị giả vào các trường tương ứng trong môi trường được kiểm soát, rồi tìm chúng tại mọi đích log và artifact. Không lấy token production hoặc secret đang dùng để thử xem bộ lọc có bắt được không.

### 10.2. Bao phủ nhiều cách biểu diễn

Các ca cần xem xét:

| Nhóm | Ví dụ điều cần xác minh |
|---|---|
| Header | Authorization, Cookie, Set-Cookie và các header tùy chỉnh có dữ liệu nhạy cảm |
| Form/JSON | Trường đơn, lồng sâu, danh sách, tên trường khác nhau và dữ liệu sai định dạng |
| URL | Query, callback và đường dẫn hành động theo thiết kế thử nghiệm |
| Biểu diễn | Giá trị dạng rõ, mã hóa URL hoặc Base64 khi đường xử lý có dùng |
| Lỗi | Exception, timeout, retry và response lỗi |
| Artifact | Console, ảnh, video, HAR, trace và báo cáo test |
| Pipeline | Log nguồn, collector, hàng đợi lỗi, công cụ tìm kiếm và đích phụ |

Không phải mọi chuỗi giả đều được hệ thống chấp nhận như credential hợp lệ. Một số ca cần kiểm tra ngay ở ranh giới ghi log của thành phần hoặc dùng dữ liệu fixture chuyên biệt để đi đến nhánh mong muốn.

### 10.3. Tiêu chí đạt

Một ca đạt khi bản ghi an toàn vẫn cung cấp sự kiện/kết quả cần thiết, đồng thời canary nhạy cảm không xuất hiện ở các đích trong phạm vi kiểm thử. Báo cáo cần nêu rõ phạm vi được tìm và những đích chưa quan sát được.

Tìm không thấy một marker không chứng minh tuyệt đối hệ thống không bao giờ ghi bí mật. Nó là bằng chứng cho các đường đã chạy và cách biểu diễn đã kiểm tra. Cần lặp lại sau thay đổi logger, proxy, thư viện, phần mở rộng hoặc chế độ debug.

## 11. Chính sách ghi log mẫu

Mẫu sau là tài liệu chính sách tự định nghĩa, không phải cấu hình có thể nhập trực tiếp vào Keycloak:

```yaml
identity_logging_policy:
  credential_values:
    record: never
    applies_to:
      - passwords-and-mfa-codes
      - access-refresh-and-offline-tokens
      - client-secrets-and-private-keys
      - session-cookies
      - authorization-codes-and-pkce-verifiers
      - active-account-action-links
  event_schema:
    mode: explicit-allowlist
    correlation: independent-noncredential-reference
    external_error_text: normalize-before-recording
  defenses:
    - sanitize-at-source
    - validate-structured-record
    - apply-additional-export-filters
    - restrict-artifact-collection
  verification:
    data: nonfunctional-synthetic-canaries
    paths: [success, failure, timeout, retry]
    rerun_after: [upgrade, instrumentation-change, debug-change]
  incident_response:
    owner: security-and-identity-operations
    preserve_evidence: restricted-and-minimized
    credential_action: assess-revoke-or-rotate-by-credential-type
```

Chính sách triển khai thực cần chỉ rõ chủ sở hữu từng nguồn log, schema được phép, cách cấu hình lọc và nơi lưu bằng chứng kiểm tra. Một quy định “không log secret” không có giá trị vận hành nếu không ai chịu trách nhiệm kiểm tra các nguồn cụ thể.

## 12. Xử lý khi bí mật đã bị ghi

### 12.1. Chặn đường ghi tiếp

Xác định thành phần tạo dữ liệu, dừng hoặc sửa cơ chế ghi nhạy cảm và kiểm tra bản sửa. Nếu chỉ chặn ở collector trong lúc xử lý khẩn cấp, vẫn phải sửa nguồn và xác định những bản sao cục bộ có thể còn tồn tại.

### 12.2. Xác định phạm vi

Tìm khoảng thời gian, loại credential, môi trường, client/người dùng liên quan và các đích nhận. Xem xét index, bộ đệm, bản xuất, ticket, artifact, snapshot và bản sao lưu.

Không sao chép lại bí mật vào một bảng điều tra để mô tả phạm vi. Dùng định danh sự kiện, tham chiếu hạn chế và dữ liệu đã che. Bảo toàn bằng chứng cần thiết theo quy trình với quyền truy cập chặt và lượng dữ liệu tối thiểu phù hợp.

### 12.3. Vô hiệu hóa hoặc thay thế theo loại dữ liệu

Biện pháp phụ thuộc vào thứ bị lộ:

- Mật khẩu: đánh giá đặt lại và các phiên liên quan theo quy trình.
- Client secret/khóa client: luân chuyển, cập nhật bên sử dụng và thu hồi vật liệu cũ khi phù hợp.
- Refresh/offline token: thu hồi hoặc kết thúc trạng thái liên quan theo khả năng của hệ thống.
- Access token: xét thời hạn, cơ chế thu hồi và cách resource server xác minh token; không mặc định xóa phiên lập tức làm mọi API từ chối token còn hạn.
- Cookie phiên hoặc liên kết hành động: vô hiệu hóa trạng thái tương ứng bằng cơ chế được hỗ trợ.
- Khóa riêng của issuer: xử lý như thay đổi điểm tin cậy rộng, phối hợp các bên xác minh và phương án ứng phó.

Không áp dụng thay khóa ký toàn hệ thống cho mọi trường hợp lộ một token. Chọn biện pháp theo bản chất credential, phạm vi và bằng chứng rủi ro.

### 12.4. Hạn chế truy cập và xử lý các bản sao

Hạn chế truy cập ngay vào dữ liệu bị lộ, sau đó thực hiện xóa, che hoặc cách ly theo khả năng và quy trình của từng hệ thống, đồng thời bảo toàn bằng chứng cần thiết. Xác nhận ai có thể đã truy cập hoặc xuất dữ liệu nếu có nguồn kiểm toán phù hợp.

Xóa một dòng khỏi giao diện không chứng minh mọi bản sao đã biến mất. Ghi rõ những bản sao không thể xử lý ngay và biện pháp bù đắp, đặc biệt là việc đã thu hồi hoặc thay thế credential liên quan.

### 12.5. Chứng minh đã khắc phục

Chạy lại canary trên đường gây lỗi và các đường liên quan. Xác nhận không còn phát sinh dữ liệu nhạy cảm, credential cũ đã được xử lý theo quyết định và quyền truy cập hệ thống log phù hợp.

Cập nhật schema, kiểm thử và runbook để lỗi không chỉ được sửa bằng một thao tác thủ công mà không có bảo vệ lâu dài.

## 13. Tiêu chí kiểm tra trước khi đưa thay đổi vào vận hành

- Không có log toàn bộ request/response chứa dữ liệu xác thực theo mặc định hoặc khi lỗi.
- Header, body, URL, event details và representation đã được kiểm tra theo luồng thực tế.
- Token không được dùng làm correlation ID, nhãn metrics hoặc thuộc tính trace.
- Schema log dùng danh sách trường cho phép và xử lý chuỗi từ bên ngoài an toàn.
- Các lớp lọc tại nguồn, exporter và đích tập trung có phạm vi rõ ràng.
- Artifact kiểm thử và quy trình hỗ trợ không thu thập credential ngoài ý muốn.
- Có kiểm thử canary bằng dữ liệu giả cho nhánh thành công và thất bại.
- Có người chịu trách nhiệm xử lý khi phát hiện dữ liệu nhạy cảm đã được ghi.

Quan sát tốt phải giúp hiểu hành vi của hệ thống mà không cấp thêm khả năng truy cập cho người đọc log. Ghi loại hành động, kết quả, định danh quan sát độc lập và ngữ cảnh tối thiểu thường đủ để điều tra; credential cần nằm trong luồng xác thực được thiết kế, thay vì trở thành dữ liệu lưu trữ trong hệ thống quan sát.