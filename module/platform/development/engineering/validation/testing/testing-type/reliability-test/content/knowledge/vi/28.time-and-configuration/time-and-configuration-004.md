# Token, chứng thư hoặc credential hết hạn trong lúc vận hành

*Chương: Thời gian và cấu hình*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, kiểm thử độ tin cậy cần xác minh dịch vụ tiếp tục hoạt động khi token, chứng thư số hoặc credential hết hạn, bị thu hồi hay được thay thế trong lúc hệ thống đang nhận tải. Những thông tin xác thực này thường được cấp theo thời hạn. Một service có thể chạy ổn định nhiều giờ rồi đột ngột không gọi được database, broker, API bên ngoài hoặc secret manager khi credential hết hạn. Nếu nhiều instance cùng làm mới credential tại một thời điểm, quá trình refresh còn có thể tạo tải đột biến, lỗi xác thực dây chuyền hoặc gián đoạn dịch vụ.

Bài học này tập trung vào việc hiểu vòng đời của access token, refresh token, certificate và service credential; phân biệt hết hạn với thu hồi và rotation; nhận diện ảnh hưởng đến request đang chạy và kết nối dài hạn; thiết kế cơ chế làm mới an toàn; và xây dựng bài kiểm thử có kiểm soát để xác minh dịch vụ phục hồi trước khi người dùng bị ảnh hưởng.

Mục tiêu không chỉ là chứng minh ứng dụng nhận được token mới. Nhóm cần chứng minh rằng credential mới có đúng danh tính và quyền, được phân phối đến đúng thành phần, các kết nối và tác vụ được chuyển đổi an toàn, thao tác đang xử lý không bị mất hoặc lặp, và hệ thống không tiếp tục dùng credential cũ sau thời điểm phải ngừng sử dụng.

## 1. Phân biệt hết hạn, thu hồi, rotation và lỗi xác thực

Các sự kiện này thường biểu hiện bằng lỗi 401, 403 hoặc lỗi TLS, nhưng nguyên nhân và cách xử lý khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ | Cách xử lý chính |
|---|---|---|---|
| Expiration | Credential đã qua thời hạn hiệu lực | Access token hết hạn, certificate quá thời điểm notAfter | Làm mới hoặc cấp lại credential |
| Revocation | Credential bị vô hiệu hóa trước hoặc tại thời điểm dự kiến | Refresh token bị thu hồi, certificate bị đưa vào danh sách thu hồi | Ngừng dùng credential, cấp lại theo policy và điều tra nguyên nhân |
| Rotation | Thay credential cũ bằng credential mới theo quy trình | Đổi DB password, thay signing key, cấp certificate mới | Phân phối, xác minh và chuyển đổi có overlap phù hợp |
| Invalid credential | Giá trị hoặc cấu trúc không được chấp nhận | Token sai chữ ký, password sai, certificate chain không tin cậy | Kiểm tra nguồn cấp, cấu hình và tính toàn vẹn |
| Authorization failure | Danh tính được xác thực nhưng không có quyền cần thiết | Token hợp lệ nhưng thiếu scope hoặc role | Sửa quyền theo nguyên tắc tối thiểu, không retry vô hạn |
| Clock skew | Đồng hồ các thành phần lệch nhau | Client cho rằng token còn hạn nhưng server đã coi là hết hạn | Đồng bộ thời gian và áp dụng leeway có kiểm soát |

Không nên xử lý mọi lỗi xác thực bằng cách refresh token ngay lập tức. Ví dụ, 403 do thiếu quyền thường không được khắc phục bằng refresh; một token bị thu hồi có thể yêu cầu đăng nhập hoặc cấp lại từ đầu; lỗi chữ ký có thể do JWKS/key configuration sai. Phân loại lỗi đúng giúp tránh retry storm và không che giấu cấu hình sai.

### 1.1. Expiration là một sự kiện theo thời gian

Credential thường chứa hoặc đi kèm một mốc hết hạn. Với JWT, claim **exp** biểu thị thời điểm mà token không còn được chấp nhận; thời điểm hiện tại phải nằm trước mốc này, có thể áp dụng một khoảng leeway nhỏ theo policy. Với OAuth token response, trường **expires_in** biểu thị thời lượng hiệu lực tính từ thời điểm phát hành theo quy ước của nhà cung cấp.

Certificate có khoảng hiệu lực **notBefore** đến **notAfter**. Password hoặc API key có thể không tự chứa timestamp; thời hạn được quản lý ở hệ thống cấp credential, policy hoặc secret manager.

Ứng dụng cần biết nguồn thời gian và quy tắc hiệu lực của từng loại credential. Không tự suy ra rằng mọi credential đều có thể refresh theo cùng một cách.

### 1.2. Rotation không giống expiration

Rotation là một quy trình thay credential, có thể diễn ra trước khi credential cũ hết hạn. Mục tiêu là giảm thời gian dùng một secret, đáp ứng chính sách bảo mật hoặc thay khóa định kỳ.

Một quy trình rotation an toàn thường có giai đoạn overlap:

1. Cấp credential mới.
2. Đưa credential mới đến consumer hoặc workload.
3. Xác minh credential mới hoạt động.
4. Chuyển traffic hoặc connection sang credential mới.
5. Theo dõi lỗi và xác nhận không còn consumer dùng credential cũ.
6. Thu hồi credential cũ sau khi hoàn tất chuyển đổi.

Nếu thu hồi credential cũ trước khi các consumer nhận được credential mới, hệ thống có thể mất khả năng kết nối. Ngược lại, giữ credential cũ quá lâu làm tăng thời gian tồn tại của secret đã cần thay thế. Thời lượng overlap cần phù hợp với khả năng phân phối, thời gian cache và thời gian sống của connection.

### 1.3. Revocation cần xử lý khẩn cấp hơn expiration thông thường

Credential có thể bị thu hồi do nghi ngờ lộ, nhân viên rời tổ chức, quyền thay đổi hoặc sự cố bảo mật. Trong trường hợp này, tiếp tục dùng credential cũ chỉ vì muốn duy trì overlap có thể không phù hợp.

Thiết kế cần phân biệt rotation định kỳ với emergency revocation:

- Rotation định kỳ có thể dùng overlap và chuyển đổi tuần tự.
- Revocation khẩn cấp cần ngừng sử dụng credential bị ảnh hưởng theo policy, kể cả khi có gián đoạn.
- Credential mới phải được cấp từ nguồn đáng tin cậy và quyền được kiểm tra lại.
- Cần xác định session hoặc connection đã được xác thực bằng credential cũ có bị đóng hoặc đánh giá lại hay không.

## 2. Các loại credential và nơi chúng được sử dụng

Credential có thể được dùng ở nhiều lớp của một hệ thống phân tán. Một bài kiểm thử cần lập danh sách đủ rộng để không chỉ kiểm tra token của người dùng mà bỏ sót service-to-service hoặc tác vụ nền.

| Loại | Nơi sử dụng | Dấu hiệu hết hạn/không hợp lệ |
|---|---|---|
| OAuth access token | API gateway, service-to-service, API ngoài | 401, invalid_token, token expired |
| OAuth refresh token | Client hoặc service xin access token mới | invalid_grant, refresh denied, token reuse |
| JWT ký nội bộ | API, worker, service mesh hoặc job | exp qua hạn, signature/key ID không hợp lệ |
| mTLS client certificate | Kết nối service-to-service, broker, database | TLS handshake hoặc client authentication thất bại |
| Server TLS certificate | Ingress, API, load balancer | Client từ chối certificate hết hạn hoặc chain không hợp lệ |
| Database credential | Connection pool, migration, batch job | Authentication failed, login denied |
| Broker credential | Producer, consumer, connector | SASL/authentication error, connection rejected |
| Cloud short-lived credential | SDK, workload identity, object storage | Token expired, signature/authentication rejected |
| API key hoặc service secret | API bên ngoài, webhook, integration | 401/403 hoặc credential invalid |
| Signing/encryption key | Ký token, giải mã secret hoặc backup | Signature verification/decryption failure |

Một service có thể giữ nhiều credential cùng lúc. Ví dụ, API nhận JWT từ người dùng, dùng workload identity để gọi secret manager, mTLS để gọi service nội bộ và database password để mở connection. Mỗi credential có nguồn cấp, thời hạn, cache và cơ chế rotation khác nhau.

### 2.1. Lập inventory credential

Với mỗi credential, ghi các thuộc tính không nhạy cảm:

- Credential ID hoặc reference, không ghi giá trị bí mật.
- Loại credential và mục đích sử dụng.
- Issuer hoặc hệ thống cấp.
- Principal/service account và scope/role.
- Consumer hoặc workload đang dùng.
- Thời điểm phát hành và thời hạn.
- Cơ chế refresh, rotation hoặc revoke.
- Nơi lưu và cách phân phối.
- Cache, connection pool hoặc session liên quan.
- Owner và runbook xử lý.
- Metric/cảnh báo báo trước hết hạn.

Inventory cần bao gồm các job chạy theo lịch, worker ít hoạt động, connector, integration và tài khoản break-glass. Một credential chỉ được dùng vài ngày một lần vẫn có thể gây lỗi bất ngờ khi đến kỳ chạy.

## 3. Vòng đời của access token và refresh token

### 3.1. Access token

Access token được client gửi đến resource server để chứng minh quyền truy cập trong một thời hạn. Token có thể là JWT được xác minh bằng chữ ký hoặc token opaque cần introspection tại authorization server.

Với JWT, resource server thường kiểm tra:

- Chữ ký và thuật toán được phép.
- Issuer (iss).
- Audience (aud).
- Thời hạn (exp) và có thể cả nbf.
- Scope, role hoặc claim cần thiết.
- Key ID (kid) và khóa xác minh tương ứng.
- Các policy bổ sung như tenant, client hoặc token type.

Một JWT có chữ ký hợp lệ nhưng sai audience vẫn không nên được chấp nhận cho API đó. Token còn hạn nhưng thiếu scope cũng không được phép thực hiện thao tác.

Với token opaque, resource server có thể gọi introspection endpoint hoặc dùng cache kết quả theo policy. Khi token bị thu hồi, cache introspection có thể khiến thay đổi chưa có hiệu lực ngay lập tức. Cần biết cửa sổ cache và giới hạn của việc revoke.

### 3.2. Refresh token

Refresh token được dùng để xin access token mới mà không yêu cầu người dùng hoặc workload xác thực lại theo cách tương tác. Nó thường có thời hạn dài hơn access token và cần được bảo vệ chặt hơn.

Một số hệ thống áp dụng refresh token rotation: mỗi lần refresh thành công, authorization server cấp refresh token mới và vô hiệu hóa token cũ. Nếu client dùng lại refresh token cũ, server có thể coi đó là dấu hiệu token bị sao chép và thu hồi cả token family.

Điều này tạo một rủi ro concurrency: hai instance cùng refresh một token cũ có thể khiến một lần thành công, lần còn lại bị xem là reuse. Client cần phối hợp refresh để chỉ có một thao tác refresh đang diễn ra cho cùng session/token family.

### 3.3. Thời điểm refresh access token

Không nên chờ đến đúng giây hết hạn mới refresh. Hãy làm mới trước một khoảng an toàn đủ để bao phủ:

- Độ trễ gọi authorization server.
- Retry có giới hạn.
- Clock skew.
- Thời gian phân phối token đến worker.
- Request đang chờ hoặc queue.
- Khả năng authorization server tạm thời chậm.

Có thể tính thời điểm refresh dựa trên expires_at trừ refresh_margin, cộng jitter để các instance không cùng refresh một lúc. Với expires_in, lưu thời điểm nhận token và tính deadline bằng clock phù hợp; không dựa vào việc parse token nếu provider không bảo đảm token có định dạng JWT.

### 3.4. Giữ nguyên token khi refresh thất bại tạm thời

Nếu refresh endpoint tạm lỗi, access token cũ có thể vẫn còn hiệu lực. Ứng dụng có thể tiếp tục dùng token cũ trong thời gian còn lại theo policy, đồng thời retry refresh với backoff và jitter.

Không tiếp tục dùng token đã hết hạn. Không retry refresh vô hạn. Nếu refresh token bị thu hồi hoặc hết hạn, cần chuyển sang trạng thái cần xác thực/cấp credential mới, báo lỗi có thể hành động và tránh lặp request vô ích.

## 4. Credential hết hạn giữa một request hoặc transaction

### 4.1. Request được xác thực tại thời điểm nào?

Thông thường, resource server xác thực access token khi nhận request. Nếu request đã được xác thực và bắt đầu xử lý, việc token hết hạn trong lúc transaction chạy không nhất thiết tự động hủy transaction. Hành vi thực tế phụ thuộc vào kiến trúc, policy kiểm tra lại và thời gian xử lý.

Với streaming request, WebSocket, long polling hoặc tác vụ kéo dài, cần định nghĩa rõ token được kiểm tra một lần lúc thiết lập hay được đánh giá lại trong suốt phiên. Đối với thao tác nhạy cảm, hệ thống có thể yêu cầu reauthorization trước một bước commit hoặc hành động quan trọng.

### 4.2. Các cửa sổ lỗi

| Cửa sổ | Tình huống | Rủi ro |
|---|---|---|
| Trước khi request được xác thực | Token đã hết hạn | Request bị từ chối; client cần refresh |
| Sau xác thực, trước khi xử lý | Token hết hạn hoặc bị revoke | Policy có thể yêu cầu dừng hoặc cho phép request đã được chấp nhận |
| Trong transaction | Credential hết hạn trong khi thao tác đang chạy | Không nên mặc định transaction tự rollback |
| Sau commit, trước response | Kết nối hoặc session xác thực mất | Client không biết kết quả, có thể retry |
| Trong lúc refresh | Nhiều worker cùng refresh | Token rotation race hoặc refresh storm |
| Khi mở connection mới | Credential hết hạn | Connection mới thất bại dù connection cũ vẫn hoạt động |
| Khi job chạy lại sau thời gian idle | Credential hết hạn từ lâu | Batch/consumer thất bại ngay khi bắt đầu |

Kiểm thử cần phân biệt lỗi authentication với lỗi nghiệp vụ. Nếu server đã commit nhưng client nhận 401/connection reset ở lớp sau, retry cần idempotency để không tạo tác dụng phụ trùng.

### 4.3. Quy tắc xử lý thao tác đang chạy

Thiết kế nên xác định:

- Request đã được xác thực có được phép hoàn tất sau exp không?
- Revocation có hiệu lực tức thì hay theo lần kiểm tra tiếp theo?
- Tác vụ dài cần token riêng hoặc credential delegation không?
- Nếu credential hết hạn trước commit, thao tác có bị hủy hay tiếp tục?
- Nếu client mất response, có thể tra cứu trạng thái bằng operation ID không?
- Retry có giữ nguyên idempotency key không?

Không nên dùng một quy tắc chung cho mọi operation. Một báo cáo đọc dài có thể được phép hoàn tất sau khi token hết hạn nếu đã xác thực ở đầu request; một thao tác quản trị đặc quyền có thể yêu cầu kiểm tra quyền lại trước khi commit.

## 5. Chứng thư TLS và mTLS hết hạn

### 5.1. Certificate có khoảng hiệu lực

Certificate X.509 thường có các mốc notBefore và notAfter, issuer, subject, subject alternative name (SAN), public key và chữ ký của CA. Client xác minh chain, hostname/SAN, thời hạn và trust policy.

Certificate hết hạn có thể khiến kết nối TLS mới thất bại. Với mTLS, cả client và server có thể cần certificate hợp lệ; hết hạn ở một phía đều có thể làm handshake bị từ chối.

### 5.2. Connection đang mở và handshake mới

Một điểm quan trọng: certificate thường được kiểm tra trong quá trình TLS handshake. Một kết nối TLS đã thiết lập không nhất thiết tự ngắt đúng thời điểm certificate hết hạn; nhiều hệ thống tiếp tục dùng connection hiện tại cho đến khi đóng hoặc có policy khác. Kết nối mới, reconnect hoặc session resumption có thể cần xác minh lại certificate theo cơ chế của TLS stack và policy triển khai.

Vì vậy, một service có thể tiếp tục hoạt động trên connection pool cũ trong khi mọi connection mới đều thất bại. Lỗi chỉ xuất hiện rõ khi pool cần mở connection mới, instance restart hoặc traffic tăng.

Kiểm thử cần chủ động tạo các tình huống:

- Kết nối mới sau khi certificate hết hạn.
- Connection pool cần mở thêm connection.
- Một connection bị đóng và phải reconnect.
- Instance mới khởi động sau khi certificate cũ hết hạn.
- Certificate được rotate trong khi connection đang tồn tại.
- Một phía đã cập nhật certificate còn phía kia chưa cập nhật trust chain.

### 5.3. Kiểm tra certificate chain

Không chỉ kiểm tra ngày hết hạn của leaf certificate. Cần xác minh:

- Leaf certificate còn hiệu lực.
- SAN khớp hostname.
- Intermediate certificate đầy đủ.
- Root CA được trust.
- Key usage và extended key usage phù hợp.
- Certificate mới có private key tương ứng.
- Chain mới được consumer tin cậy.
- Certificate revocation policy được áp dụng đúng nếu hệ thống dùng OCSP/CRL hoặc cơ chế tương đương.

Certificate mới có ngày còn hạn nhưng thiếu intermediate hoặc SAN sai vẫn có thể làm handshake thất bại.

### 5.4. Rotation certificate không gây gián đoạn

Một quy trình thường gồm:

1. Cấp certificate mới và kiểm tra chain.
2. Phân phối certificate và private key theo kênh bảo mật.
3. Cập nhật trust store nếu CA/chain thay đổi.
4. Reload hoặc restart thành phần theo khả năng hỗ trợ.
5. Tạo connection mới và xác minh handshake.
6. Chuyển connection pool hoặc traffic.
7. Theo dõi lỗi TLS và tỷ lệ connection thành công.
8. Thu hồi certificate cũ khi consumer đã chuyển đổi.
9. Xác nhận không còn instance hoặc connector dùng certificate cũ.

Nếu CA thay đổi, có thể cần giai đoạn trust overlap: consumer tin cậy cả CA cũ và mới trong thời gian chuyển đổi, sau đó loại CA cũ theo kế hoạch. Với emergency revocation, ưu tiên policy bảo mật và xác minh phạm vi ảnh hưởng.

## 6. Database, broker và cloud credential hết hạn

### 6.1. Database credential

Database password hoặc token có thể được dùng khi tạo connection. Nhiều connection pool xác thực khi mở connection và giữ connection lâu dài.

Khi password hết hạn hoặc bị rotate:

- Connection hiện có có thể tiếp tục hoạt động tùy database và policy.
- Connection mới từ pool có thể thất bại.
- Pool có thể cạn dần khi connection cũ bị đóng.
- App restart có thể làm toàn bộ connection mới cần credential đã cập nhật.
- Migration hoặc batch job chạy sau thời gian idle có thể thất bại trước khi API chính bị ảnh hưởng.

Kiểm thử cần buộc pool mở connection mới sau rotation, kiểm tra khả năng reload secret, giới hạn retry và thời gian phục hồi. Không chỉ kiểm tra một query qua connection cũ.

### 6.2. Broker credential

Producer và consumer có thể xác thực bằng SASL, OAuth, mTLS hoặc username/password. Credential hết hạn có thể ảnh hưởng:

- Connection mới.
- Reauthentication trên connection hiện có nếu broker/client hỗ trợ.
- Consumer group membership hoặc heartbeat.
- Producer publish và acknowledgement.
- Connector, schema registry hoặc admin client.

Nếu consumer mất quyền và rời group, message backlog có thể tăng. Sau khi credential mới được cấp, consumer phải tham gia lại đúng group, tiếp tục từ offset hợp lệ và không tạo duplicate effect khi message redelivery.

### 6.3. Cloud short-lived credential

Workload identity hoặc STS thường cấp credential ngắn hạn. SDK có thể tự refresh từ metadata endpoint hoặc identity provider. Các rủi ro:

- Credential cache không refresh đúng.
- Instance không truy cập được metadata endpoint.
- Clock skew làm credential bị coi là hết hạn sớm.
- Refresh token/role assumption bị từ chối do policy.
- Một số worker giữ credential cũ trong memory.
- SDK hoặc custom code không hỗ trợ refresh tự động.

Kiểm thử cần xác minh cả đường cấp credential và consumer sử dụng credential. Một lần gọi metadata endpoint thành công không chứng minh tất cả worker đã thay credential cũ.

## 7. Đồng hồ, leeway và thời gian an toàn

### 7.1. Clock skew

Token và certificate dựa vào thời gian. Nếu issuer, client và resource server có đồng hồ lệch nhau, token có thể bị coi là chưa hiệu lực hoặc hết hạn sớm.

Các nguồn lệch:

- NTP/chrony không đồng bộ.
- VM hoặc container host bị drift.
- Đồng hồ bị điều chỉnh đột ngột.
- Timezone bị xử lý sai khi parse timestamp.
- Code dùng local time thay vì UTC.
- Dùng clock wall-time cho phép đo duration.

Dùng timestamp UTC để lưu mốc tuyệt đối. Dùng monotonic clock cho timeout và duration trong một process. Đồng bộ thời gian trên các host và theo dõi độ lệch.

### 7.2. Leeway không phải cách sửa clock sai

Một số JWT validator cho phép clock tolerance hoặc leeway nhỏ để xử lý sai số đồng hồ. Leeway quá lớn có thể kéo dài thời gian chấp nhận token đã hết hạn hoặc làm yếu policy revocation. Hãy đặt giá trị dựa trên sai số đã đo và policy bảo mật.

Không tăng leeway để che giấu NTP drift. Nếu một node lệch nhiều phút, cần sửa nguồn thời gian và xác minh lại.

### 7.3. Refresh margin và jitter

Có thể xác định:

**refresh_at = expires_at - safety_margin - random_jitter**

Trong đó:

- safety_margin bao phủ độ trễ cấp token, network và clock skew.
- random_jitter phân tán refresh giữa các instance.
- expires_at phải được tính từ nguồn thời gian đáng tin cậy và đúng semantics của issuer.

Không chọn margin quá ngắn khiến refresh không kịp; cũng không refresh quá sớm khiến authorization server chịu tải không cần thiết. Theo dõi refresh latency và thời gian credential còn lại để điều chỉnh.

## 8. Thiết kế cơ chế refresh an toàn

### 8.1. Refresh trước khi hết hạn

Một service có thể kiểm tra thời hạn credential trước khi gửi request hoặc theo lịch nền. Cách phổ biến là refresh khi thời gian còn lại nhỏ hơn ngưỡng. Cần xử lý race giữa nhiều request cùng phát hiện token sắp hết hạn.

### 8.2. Single-flight hoặc refresh lock

Nếu 100 request cùng phát hiện token sắp hết hạn, không nên tạo 100 refresh call. Dùng single-flight trong process hoặc distributed coordination phù hợp để một lần refresh được chia sẻ cho các request cùng credential.

Thiết kế cần lưu ý:

- Lock có timeout và lease.
- Kết quả refresh được publish nguyên tử.
- Worker chờ không giữ tài nguyên không giới hạn.
- Nếu refresh thất bại, các worker không retry đồng loạt.
- Với nhiều instance, không dùng local lock nếu token rotation có state dùng chung mà cần coordination xuyên instance.
- Không để lock hết hạn trong khi worker cũ vẫn có thể ghi token mới hơn.

### 8.3. Refresh token rotation và concurrency

Khi authorization server xoay refresh token, client cần lưu token mới bền vững trước khi dùng cho lần refresh tiếp theo. Nếu process crash sau khi server cấp token mới nhưng trước khi client lưu, client có thể chỉ còn token cũ đã bị vô hiệu hóa.

Cần kiểm tra:
- Response refresh có được ghi bền vững trước khi báo hoàn tất không?
- Hai instance có thể refresh cùng token không?
- Token cũ có bị reuse detection không?
- Nếu response bị mất, client có cách khôi phục session không?
- Token family bị revoke thì quy trình re-authentication thế nào?

Với credential quan trọng, lưu state refresh bằng cơ chế có kiểm soát concurrency và audit. Không ghi giá trị refresh token vào log hoặc trace.

### 8.4. Phân phối credential mới

Sau khi cấp credential mới, mọi consumer cần nhận được version mới. Có thể dùng secret manager watch, polling, sidecar, mounted volume, SDK refresh hoặc deployment rollout.

Kiểm tra:

- Consumer phát hiện version mới trong bao lâu?
- File mount được cập nhật nhưng process có reload không?
- Connection pool có tạo connection mới bằng credential mới không?
- Worker cũ có giữ credential trong cache không?
- Có thể rollback về credential cũ trong rotation thông thường không?
- Khi emergency revoke, làm sao ngăn rollback dùng lại credential bị thu hồi?

Một secret file đổi nội dung không bảo đảm ứng dụng đã nạp giá trị mới. Cần metric hoặc probe xác nhận version/reference đang dùng, không ghi secret value.

## 9. Hành vi khi refresh thất bại

### 9.1. Phân loại lỗi refresh

| Lỗi | Diễn giải | Hành động |
|---|---|---|
| Timeout/5xx | Authorization hoặc secret service tạm lỗi | Retry có backoff/jitter trong deadline |
| 429/rate limit | Vượt quota refresh | Tôn trọng Retry-After, giảm concurrency |
| invalid_grant | Refresh token hết hạn, revoke hoặc reuse | Dừng refresh lặp; yêu cầu cấp lại session theo policy |
| invalid_client | Client authentication/config sai | Kiểm tra client credential và config |
| invalid_scope | Yêu cầu scope không được cấp | Sửa cấu hình/quyền; không retry nguyên trạng |
| Signature/key error | JWKS hoặc signing key không khớp | Làm mới key set theo policy và điều tra issuer |
| Certificate validation error | Chain, hostname, thời hạn hoặc trust sai | Sửa certificate/trust; không bỏ kiểm tra TLS |
| Clock-related error | Token chưa hiệu lực hoặc hết hạn do drift | Kiểm tra time sync và leeway |

### 9.2. Dùng credential cũ trong thời gian còn hiệu lực

Nếu refresh thất bại tạm thời và credential hiện tại vẫn còn hạn, service có thể tiếp tục dùng nó theo policy. Cần giới hạn thời gian và số lần retry, đồng thời cảnh báo nếu thời gian còn lại thấp.

Không dùng credential cũ sau expiration chỉ để giữ availability nếu resource server sẽ từ chối hoặc policy không cho phép. Không bypass xác minh chữ ký, certificate hoặc audience để tránh lỗi tạm thời.

### 9.3. Graceful degradation

Khi không thể refresh credential, hệ thống có thể:

- Tiếp tục các chức năng không cần dependency bị ảnh hưởng.
- Tạm ngừng nhận tác vụ mới thuộc luồng cần credential.
- Giữ request vào queue có giới hạn nếu semantics cho phép.
- Trả lỗi có thể retry và Retry-After phù hợp.
- Đánh dấu trạng thái dependency degraded.
- Dừng consumer an toàn và giữ offset/checkpoint.
- Duy trì các thao tác đọc từ cache nếu freshness policy cho phép.

Không để queue tăng vô hạn hoặc tiếp tục nhận request mà hệ thống không thể xử lý. Khi credential mới sẵn sàng, tăng tải trở lại có kiểm soát để tránh dồn backlog.

### 9.4. Không retry mọi lỗi 401/403

Một số client có quy tắc refresh khi nhận 401. Cần giới hạn việc này:

- Chỉ refresh một lần cho cùng request/token generation.
- Phân biệt expired/invalid token với permission denied.
- Không refresh khi request có payload hoặc operation không thể gửi lại an toàn nếu chưa có idempotency.
- Giữ nguyên idempotency key qua lần gửi lại.
- Nếu refresh thành công nhưng request vẫn 401, dừng retry và điều tra issuer/audience/scope.
- Nếu server đã commit nhưng response lỗi, tra cứu transaction trước khi gửi lại.

## 10. Credential rotation không làm gián đoạn connection pool

### 10.1. Connection pool có thể giữ credential cũ

Một pool có thể tạo hàng trăm connection từ một password hoặc token. Khi credential mới được cấp, các connection cũ không nhất thiết tự đổi authentication state. Nếu server thu hồi credential cũ, connection hiện tại có thể bị đóng hoặc bị policy từ chối tùy nền tảng.

Một quy trình chuyển đổi có thể gồm:

1. Nạp credential mới vào secret store.
2. Xác minh một connection thử bằng credential mới.
3. Cập nhật cấu hình/runtime reference.
4. Tạo connection mới hoặc thay pool theo rolling strategy.
5. Chuyển request sang connection mới.
6. Đóng connection cũ theo drain policy.
7. Xác minh không còn connection sử dụng credential cũ.
8. Thu hồi credential cũ.

### 10.2. Pool rotation và in-flight transaction

Không đóng toàn bộ connection cùng lúc nếu có transaction đang chạy. Cần drain hoặc chờ transaction hoàn tất theo deadline. Nếu phải đóng khẩn cấp do credential bị lộ, hệ thống cần xử lý transaction outcome unknown và đối soát theo operation ID.

Kiểm thử cần quan sát:
- Pool active/idle/waiting.
- Connection creation failure.
- Transaction in-flight.
- Thời gian drain.
- Số request bị retry hoặc thất bại.
- Duplicate/missing business effect.
- Thời điểm mọi connection mới dùng credential version mới.

### 10.3. Long-lived connection

Broker, database, WebSocket và gRPC stream có thể giữ kết nối lâu dài. Hết hạn credential dùng lúc handshake không nhất thiết đóng connection đang mở. Nhưng reconnect hoặc reauthentication có thể thất bại sau khi credential hết hạn.

Cần xác định từng protocol:
- Xác thực chỉ khi kết nối ban đầu hay được thực hiện lại định kỳ?
- Credential expiry có ảnh hưởng connection hiện hữu không?
- Server có chủ động đóng session khi revoke không?
- Client có thể refresh/re-authenticate mà không mất offset hoặc state không?
- Khi reconnect, có thể resume an toàn không?

Không suy luận từ hành vi HTTP sang broker hoặc database. Kiểm thử trên protocol và client library thực tế.

## 11. Thiết kế bài kiểm thử expiry và rotation có kiểm soát

### 11.1. Chọn môi trường và loại credential

Bắt đầu trong local, integration hoặc staging có credential thử riêng. Không cố ý làm hết hạn credential production hoặc thu hồi credential dùng chung khi chưa có phê duyệt rõ ràng.

Ghi:
- Issuer/secret manager/certificate authority thử nghiệm.
- Credential ID/reference và version.
- Consumer/service bị ảnh hưởng.
- TTL hiện tại và thời điểm expiry.
- Clock source và leeway.
- Cơ chế refresh/rotation.
- Connection/session liên quan.
- Phạm vi và stop condition.

Không lưu secret thật vào test artifact.

### 11.2. Dùng TTL ngắn hoặc time provider có kiểm soát

Để kiểm thử expiration, có thể dùng token TTL ngắn trong test issuer, certificate thử có thời hạn ngắn hoặc time provider/fake clock trong ứng dụng. Mục tiêu là kiểm tra logic thời gian mà không phải chờ thời gian thực quá lâu.

Cần lưu ý:
- Fake clock của ứng dụng không thay đổi đồng hồ của authorization server hoặc database.
- Nếu test cả client và resource server, chúng cần có cách kiểm soát thời gian tương thích.
- Certificate validation của TLS stack có thể dùng clock hệ điều hành, không dùng clock giả của ứng dụng.
- Không làm sai giờ hệ thống dùng chung để mô phỏng expiry.
- Khi kiểm tra TLS thật, dùng certificate test có thời hạn phù hợp hoặc môi trường CA thử nghiệm.

### 11.3. Các kịch bản nên bao phủ

| ID | Tình huống | Điều cần xác minh |
|---|---|---|
| EXP-01 | Token sắp hết hạn khi traffic bình thường | Refresh trước expiry, không có đợt 401 |
| EXP-02 | Token hết hạn trước request mới | Client refresh và gửi request an toàn |
| EXP-03 | Token hết hạn trong request dài | Hành vi theo policy; transaction không bị mất |
| EXP-04 | Refresh endpoint timeout/5xx | Backoff, jitter, dùng token cũ còn hạn |
| EXP-05 | Refresh token bị revoke/expired | Dừng retry, chuyển trạng thái re-auth |
| EXP-06 | Nhiều worker cùng refresh | Single-flight/coordination tránh race |
| EXP-07 | Refresh response bị mất sau khi token mới được cấp | Khôi phục trạng thái theo contract, không reuse sai |
| EXP-08 | Certificate hết hạn khi mở connection mới | TLS handshake thất bại có kiểm soát và cảnh báo |
| EXP-09 | Certificate được rotate khi pool đang hoạt động | Connection mới dùng cert mới, connection cũ drain an toàn |
| EXP-10 | DB password đổi khi pool còn connection cũ | Pool chuyển dần, không gián đoạn luồng nghiệp vụ |
| EXP-11 | Broker credential hết hạn và consumer reconnect | Consumer tham gia lại, offset và dedup đúng |
| EXP-12 | Cloud short-lived credential hết hạn | SDK/workload identity refresh và tiếp tục truy cập |
| EXP-13 | Clock skew | Leeway có giới hạn, cảnh báo drift, không chấp nhận token sai thời gian quá mức |
| EXP-14 | Emergency revocation | Credential cũ ngừng được dùng theo policy, credential mới được xác minh |

### 11.4. Quy trình thực hiện

1. Chọn một credential thử và liệt kê mọi consumer sử dụng nó.
2. Ghi credential reference/version, issuer, expiry, scope và trạng thái ban đầu.
3. Chạy baseline workload và probe nghiệp vụ.
4. Xác nhận metric refresh, authentication và connection pool đang hoạt động.
5. Đặt TTL ngắn hoặc chuẩn bị thời điểm expiry trong môi trường thử.
6. Bắt đầu workload đủ để bao phủ request mới, request dài và background job.
7. Quan sát refresh trước expiry và thời gian phân phối credential mới.
8. Tạo fault refresh có kiểm soát nếu kịch bản yêu cầu.
9. Kiểm tra request, transaction, message và connection trong cửa sổ chuyển đổi.
10. Xác minh credential version mới được mọi consumer cần thiết sử dụng.
11. Thu hồi credential cũ theo kịch bản rotation hoặc revocation.
12. Kiểm tra không còn consumer dùng credential cũ và không có đường bypass.
13. Đối soát dữ liệu, backlog và tác vụ đang xử lý.
14. Gỡ fault, khôi phục cấu hình thử và lưu evidence.

### 11.5. Điều kiện dừng

Dừng bài thử nếu:
- Credential bị inject/revoke không đúng phạm vi.
- Service ngoài phạm vi bị ảnh hưởng.
- Không thể cấp hoặc phân phối credential mới.
- Refresh storm làm vượt quota hoặc gây ảnh hưởng dependency.
- Connection pool cạn và luồng nghiệp vụ vượt ngưỡng an toàn.
- Có thao tác nghiệp vụ bị mất hoặc lặp ngoài tiêu chí.
- Certificate/secret bị lộ trong log hoặc artifact.
- Telemetry không đủ để biết consumer nào còn dùng credential cũ.
- Không thể khôi phục cấu hình hoặc trust store ban đầu.

Trước khi chạy cần biết cách cấp lại credential, reload consumer và khôi phục connection. Không bắt đầu khi không có đường dừng hoặc owner chịu trách nhiệm.

## 12. Quan sát và cảnh báo trước khi credential hết hạn

### 12.1. Metrics nên có

| Metric | Ý nghĩa |
|---|---|
| credential_expiry_seconds | Thời gian còn lại đến expiry theo credential reference |
| credential_refresh_attempts_total | Tổng số lần refresh |
| credential_refresh_failures_total | Số lần refresh thất bại theo loại lỗi |
| credential_refresh_duration_seconds | Độ trễ refresh |
| credential_version_in_use | Version/reference đang được consumer sử dụng |
| auth_failures_total | Lỗi xác thực theo dependency và error class |
| tls_handshake_failures_total | Lỗi TLS handshake |
| connection_pool_wait_seconds | Thời gian chờ connection |
| connections_created_total | Số connection mới tạo |
| stale_credential_consumers | Số consumer chưa chuyển sang version mới |
| token_refresh_inflight | Số refresh đang diễn ra |
| clock_offset_seconds | Độ lệch thời gian so với nguồn chuẩn |

Không gắn token value, password hoặc private key vào label. Chỉ dùng ID/reference an toàn và tránh cardinality quá cao.

### 12.2. Cảnh báo theo thời gian còn lại

Có thể cảnh báo theo nhiều ngưỡng:
- Sắp hết hạn: còn đủ thời gian để rotation thông thường.
- Gần hạn: cần xác nhận refresh/rotation đã bắt đầu.
- Khẩn cấp: chưa có credential mới hoặc còn consumer dùng credential cũ.
- Đã hết hạn: authentication failure hoặc TLS failure đang xảy ra.

Ngưỡng phụ thuộc thời gian cấp mới và phân phối. Certificate cần thời gian cấp/duyệt có thể cần cảnh báo sớm hơn access token có thể refresh tự động trong vài giây.

### 12.3. Tránh rò rỉ thông tin xác thực trong telemetry

Log nên ghi:
- Credential reference/version.
- Issuer hoặc dependency.
- Error class và status code.
- Thời điểm refresh.
- Thời gian còn lại đến expiry.
- Consumer/service ID.
- Correlation/run ID.

Không ghi:
- Access/refresh token đầy đủ.
- Password hoặc API key.
- Private key.
- Authorization header.
- Secret response body.

Nếu cần điều tra, dùng hash/reference có kiểm soát, không dùng chính credential làm correlation ID.

## 13. Ví dụ: access token hết hạn trong service-to-service call

Giả sử service Order gọi service Inventory bằng OAuth client credentials. Access token có TTL ngắn; mỗi instance Order cache token và tự refresh.

### 13.1. Kịch bản

- Có 6 instance Order đang nhận traffic.
- Tất cả dùng cùng một client identity nhưng cache token riêng.
- Token sắp hết hạn sau một khoảng ngắn.
- Authorization server bị chậm trong vài giây.
- Một số request cần mở connection mới đến Inventory.

### 13.2. Nguy cơ

Nếu cả 6 instance cùng refresh ngay lúc token gần hết hạn, authorization server nhận burst. Nếu refresh thất bại, một số instance tiếp tục dùng token cũ đến khi hết hạn; sau đó request mới bị 401. Nếu mỗi request 401 lại kích hoạt refresh riêng, có thể tạo refresh storm. Nếu client retry thao tác tạo reservation bằng key mới, tồn kho có thể bị giữ nhiều lần.

### 13.3. Hành vi mong đợi

- Refresh bắt đầu trước expiry với jitter.
- Mỗi instance chỉ có một refresh in-flight cho cùng token generation.
- Refresh failure tạm thời được retry theo backoff.
- Token cũ chỉ được dùng khi còn hiệu lực và policy cho phép.
- Khi token mới có, instance xác minh audience/scope và thay cache nguyên tử.
- Request retry giữ nguyên operation ID/idempotency key.
- Inventory reservation chỉ có một tác dụng phụ.
- Metric cho biết instance nào chưa cập nhật token version.
- Khi credential cũ hết hạn hoặc bị revoke, không còn request mới dùng nó.

### 13.4. Tiêu chí đo

| Chỉ số | Kết quả cần chứng minh |
|---|---|
| Refresh burst | Không vượt giới hạn concurrency/quota |
| Auth error rate | Trong ngưỡng đã định |
| Refresh latency | Hoàn tất trước expiry margin |
| Stale consumers | Trở về 0 trong thời hạn |
| API p95/p99 | Đáp ứng SLO hoặc degraded target |
| Reservation count | Một reservation cho một operation ID |
| Retry amplification | Không vượt retry budget |
| Recovery time | Từ lỗi refresh đến mọi instance dùng credential hợp lệ |

Các con số cụ thể phải được đặt theo SLO và quota thật của môi trường thử.

## 14. Ví dụ: certificate mTLS hết hạn trong connection pool

Một service sử dụng mTLS để gọi broker. Certificate client được mount từ secret manager. Broker giữ connection lâu dài; client chỉ tạo connection mới khi pool mở rộng hoặc connection cũ bị đóng.

### 14.1. Kịch bản

- Certificate hiện tại gần hết hạn.
- Certificate mới được cấp và mount vào một số instance.
- Một instance không reload file và vẫn giữ certificate cũ trong memory.
- Connection hiện tại vẫn hoạt động, nên lỗi chưa xuất hiện ngay.
- Khi broker đóng connection, client reconnect bằng certificate cũ và handshake thất bại.

### 14.2. Điều cần kiểm tra

- Secret manager có phân phối version mới đến mọi instance không?
- Process có reload certificate và private key không?
- Certificate chain/SAN/issuer có đúng không?
- Connection mới có handshake thành công không?
- Connection cũ được drain theo cách không mất message đang xử lý không?
- Consumer group có giữ hoặc khôi phục membership không?
- Offset/checkpoint và inbox state có bảo đảm không mất hoặc trùng tác dụng phụ không?
- Cảnh báo có phát hiện instance vẫn dùng certificate cũ không?

### 14.3. Tiêu chí đạt

- Mọi instance cần dùng mTLS chuyển sang certificate version mới.
- Kết nối mới xác minh chain và hostname thành công.
- Connection cũ được đóng theo drain policy.
- Consumer tiếp tục từ offset hợp lệ.
- Không có duplicate hoặc missing business effect.
- Không có certificate/private key bị ghi vào log.
- Certificate cũ được thu hồi sau khi hoàn tất chuyển đổi, theo policy.

## 15. Khôi phục sau khi credential hết hạn hoặc bị thu hồi

Một quy trình recovery cần xác định nguyên nhân, cấp credential mới, phân phối, chuyển consumer và đối soát.

### 15.1. Trình tự xử lý

1. Xác định credential reference, loại, issuer và consumer bị ảnh hưởng.
2. Phân loại expiration, revocation, invalid signature, permission failure hoặc clock skew.
3. Xác định có incident bảo mật hay chỉ là rotation theo lịch.
4. Cấp credential mới từ nguồn được phê duyệt.
5. Kiểm tra scope, audience, role, certificate chain và validity.
6. Phân phối credential mới đến consumer.
7. Reload token cache, secret cache hoặc connection pool theo policy.
8. Xác minh request/connection mới thành công.
9. Đóng hoặc drain session cũ nếu cần.
10. Theo dõi stale consumer, auth error và retry backlog.
11. Đối soát thao tác đã xử lý trong cửa sổ lỗi.
12. Thu hồi credential cũ và đóng incident khi tiêu chí đạt.

### 15.2. Đánh giá tác động dữ liệu

Credential failure có thể làm request thất bại trước khi ghi dữ liệu, nhưng cũng có thể xuất hiện sau khi một tác dụng phụ đã commit. Vì vậy, đối với thao tác ghi:

- Ghi operation ID và idempotency key.
- Tra cứu transaction state sau timeout hoặc connection reset.
- Xác minh acknowledged writes còn tồn tại.
- Kiểm tra message có được redeliver không.
- Đối soát duplicate effect.
- Không retry bằng key mới khi outcome còn unknown.

### 15.3. Failback và thu hồi credential cũ

Sau khi dịch vụ phục hồi, không tự động khôi phục credential cũ nếu nó đã bị revoke vì lý do bảo mật. Rotation thông thường có thể cho phép rollback trong cửa sổ overlap; emergency revocation cần giữ credential cũ vô hiệu hóa.

Ghi lại:
- Version mới được dùng bởi từng consumer.
- Thời điểm consumer cuối cùng ngừng dùng version cũ.
- Kết quả revoke.
- Session/connection cũ còn tồn tại hay đã đóng.
- Credential nào cần rotation tiếp theo.
- Quyền tạm thời hoặc break-glass cần thu hồi.

## 16. Mẫu đặc tả kiểm thử expiry/rotation

Mẫu YAML dưới đây mô tả một lần chạy. Chỉ dùng reference và metadata an toàn; không đưa giá trị token, password hoặc private key vào file.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  scenario: "<credential-expiry-or-rotation>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"

credential:
  reference: "<secret-or-certificate-reference>"
  type: "access_token | refresh_token | certificate | database | broker | cloud"
  issuer: "<issuer-or-secret-manager>"
  consumer_scope: ["<service-or-worker>"]
  version_before: "<version-reference>"
  issued_at_utc: "<timestamp>"
  expires_at_utc: "<timestamp>"
  refresh_margin: "<duration>"
  clock_leeway: "<duration>"
  revocation_mode: "normal_rotation | emergency_revoke | not_applicable"

rotation:
  version_after: "<new-version-reference>"
  overlap_window: "<duration>"
  distribution_method: "<watch-poll-reload-rollout>"
  reload_method: "<sdk-refresh-signal-restart>"
  connection_policy: "<reuse-drain-recreate>"
  old_credential_retire_condition: "<all-consumers-confirmed>"

fault:
  type: "expiry | refresh_timeout | refresh_5xx | revoke | tls_expiry | clock_skew"
  trigger: "<controlled-test-trigger>"
  duration: "<bounded-duration>"
  fault_id: "<unique-fault-id>"

workload:
  request_rate: "<rate>"
  long_running_operations: "<count>"
  background_jobs: "<count>"
  connection_pool_size: "<count>"
  retry_policy: "<attempts-backoff-jitter-deadline>"

expected:
  auth_error_rate: "<threshold>"
  stale_consumers_after_deadline: 0
  duplicate_business_effects: 0
  missing_acknowledged_effects: 0
  refresh_concurrency_limit: "<limit>"
  service_restored_criteria: "<business-probe-and-sli>"

evidence:
  credential_version_in_use: "<safe-reference>"
  refresh_metrics: "<metric-reference>"
  auth_tls_logs: "<redacted-log-reference>"
  connection_pool_state: "<artifact-reference>"
  transaction_inventory: "<artifact-reference>"
  reconciliation_report: "<artifact-reference>"

assessment:
  refresh_result: "pass | fail | inconclusive"
  consumer_rollout_result: "pass | fail | inconclusive"
  data_integrity_result: "pass | fail | inconclusive"
  rto_observed: "<duration>"
  limitations: ["<known-evidence-gap>"]
~~~

Các trường không áp dụng cần được ghi not_applicable; trường không đo được cần ghi unavailable kèm lý do. Không điền kết quả pass trước khi có bằng chứng.

## 17. Những sai lầm thường gặp

- **Chờ token hết hạn mới refresh:** request đầu tiên sau expiry có thể bị lỗi. Làm mới trước một khoảng an toàn.
- **Mọi instance refresh cùng lúc:** tạo burst lên authorization server. Dùng jitter và single-flight.
- **Tạo refresh token mới nhưng không lưu bền vững:** process crash có thể làm mất token mới và chỉ còn token cũ đã bị vô hiệu hóa.
- **Refresh mọi lỗi 401/403:** che giấu lỗi scope, audience hoặc permission. Phân loại error trước khi refresh.
- **Dùng token cũ sau khi hết hạn:** resource server từ chối hoặc policy bị vi phạm. Chỉ dùng token cũ trong thời gian còn hiệu lực và theo policy.
- **Chỉ kiểm tra certificate còn hạn:** chain, SAN, EKU hoặc trust store vẫn có thể sai. Kiểm tra toàn bộ certificate validation.
- **Cho rằng certificate hết hạn tự ngắt connection hiện tại:** connection đã thiết lập có thể tiếp tục cho đến reconnect hoặc policy kiểm tra lại. Buộc tạo connection mới trong test.
- **Chỉ cập nhật secret file:** process hoặc connection pool có thể vẫn giữ credential cũ. Xác minh version đang dùng và reload thực tế.
- **Thu hồi credential cũ trước khi consumer chuyển đổi:** gây gián đoạn không cần thiết trong rotation thông thường. Dùng overlap có kiểm soát.
- **Giữ credential bị lộ để bảo đảm availability:** emergency revocation cần theo policy bảo mật, sau đó cấp mới và phục hồi.
- **Không kiểm tra clock skew:** token bị coi là chưa hiệu lực hoặc hết hạn sớm. Theo dõi đồng hồ và đặt leeway nhỏ có căn cứ.
- **Không kiểm tra worker ít hoạt động:** batch job có thể dùng credential hết hạn khi chạy lại. Inventory mọi consumer.
- **Không drain connection pool:** transaction đang chạy có thể bị ngắt hoặc kết quả không rõ. Dùng drain policy và đối soát.
- **Retry không có idempotency:** thao tác đã commit có thể được thực hiện lần hai sau lỗi xác thực/connection. Giữ operation ID và key ổn định.
- **Ghi token hoặc private key vào log:** làm tăng rủi ro lộ thông tin xác thực. Chỉ ghi reference/version và error class.
- **Không kiểm tra stale consumer:** một instance cũ vẫn có thể dùng credential sắp bị revoke. Theo dõi version theo consumer.

## 18. Checklist xác nhận credential expiry được xử lý an toàn

- [ ] Credential inventory liệt kê đủ API, worker, job, broker, database và integration.
- [ ] Mỗi credential có issuer, owner, consumer, scope, expiry và rotation policy.
- [ ] Expiration, revocation, rotation và authorization failure được phân biệt.
- [ ] Refresh bắt đầu trước expiry với margin và jitter có căn cứ.
- [ ] Refresh token rotation được phối hợp, không có concurrent reuse ngoài ý muốn.
- [ ] Credential mới được lưu và phân phối bền vững.
- [ ] Mọi consumer cần thiết xác nhận version mới đang được sử dụng.
- [ ] Token có đúng issuer, audience, scope, signature và thời hạn.
- [ ] Certificate có chain, SAN, EKU, trust và validity đúng.
- [ ] Connection pool tạo được connection mới sau rotation.
- [ ] Long-lived connection được drain/reconnect theo protocol.
- [ ] Clock sync và leeway được kiểm soát.
- [ ] Refresh lỗi có backoff, jitter, retry limit và deadline.
- [ ] Không bypass xác minh TLS hoặc dùng credential hết hạn.
- [ ] Request đang chạy và transaction outcome được xử lý theo policy.
- [ ] Retry giữ nguyên idempotency key và không tạo duplicate effect.
- [ ] Stale consumer về 0 trước khi revoke credential cũ theo rotation thông thường.
- [ ] Emergency revocation không bị đảo ngược ngoài policy.
- [ ] Metric/cảnh báo không chứa secret value.
- [ ] Dữ liệu, backlog, RTO và trạng thái fully recovered được đối soát.

## 19. Tiêu chí kết luận

Một bài kiểm thử đạt khi chứng minh được:

1. Credential hết hạn hoặc được thay thế đúng thời điểm và đúng phạm vi đã thiết kế.
2. Cơ chế refresh/rotation phát hiện sự kiện và hành động trước khi luồng nghiệp vụ vượt ngưỡng.
3. Credential mới có đúng issuer, principal, audience, scope, validity và trust chain.
4. Các instance, worker, job và connection pool cần thiết đã chuyển sang credential mới.
5. Không còn consumer sử dụng credential cũ sau thời hạn chuyển đổi hoặc thời điểm revoke.
6. Request đang xử lý không bị mất hoặc tạo tác dụng phụ trùng.
7. Refresh failure không tạo retry storm hoặc làm cạn quota.
8. Alert và telemetry xác định được credential gần hết hạn, refresh failure và stale consumer mà không lộ secret.
9. Service restored và fully recovered được xác nhận bằng probe, SLI, backlog và đối soát.
10. RTO/RPO được đo nếu sự kiện expiry gây gián đoạn hoặc cần phục hồi dữ liệu.

Phân loại kết quả:

- **PASS:** credential được chuyển đổi đúng policy; luồng nghiệp vụ tiếp tục hoặc phục hồi trong ngưỡng; không có dữ liệu mất/trùng; mọi consumer đã dùng version hợp lệ.
- **FAIL:** credential hết hạn gây gián đoạn vượt ngưỡng, consumer tiếp tục dùng credential bị thu hồi, refresh tạo lỗi dây chuyền hoặc có tác dụng phụ mất/trùng.
- **INCONCLUSIVE:** thiếu telemetry để xác định consumer/version, không xác định được transaction outcome hoặc không thể xác minh certificate/credential state.

Credential hết hạn là một sự kiện vận hành có thể dự đoán. Khi inventory đầy đủ, refresh và rotation có phối hợp, thời gian được đồng bộ, connection được chuyển đổi có kiểm soát và dữ liệu được đối soát, hệ thống có thể xử lý expiry mà không biến một thay đổi credential định kỳ thành sự cố dịch vụ.
