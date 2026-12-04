# Giới hạn khi client hoặc khóa riêng đã bị chiếm quyền

Sender-constrained token ràng buộc access token hoặc refresh token với một khóa hoặc chứng thư mà client phải chứng minh đang sở hữu khi sử dụng token. Cơ chế này giảm rủi ro bearer token bị sao chép rồi phát lại từ một thiết bị khác. Tuy nhiên, nó không bảo vệ tuyệt đối khi chính client, tiến trình đang chạy hoặc private key bị chiếm quyền.

Cần phân biệt ba tình huống. Nếu attacker chỉ lấy được token nhưng không có khóa tương ứng, sender constraint có thể ngăn họ dùng token từ môi trường khác. Nếu attacker lấy được private key, họ có thể tạo proof hợp lệ hoặc giả mạo client theo cơ chế binding. Nếu attacker điều khiển được ứng dụng đang chạy nhưng không xuất được khóa, họ vẫn có thể yêu cầu ứng dụng hoặc phần cứng ký proof và gửi request thay mình. Khóa không xuất được không đồng nghĩa với việc không thể bị lạm dụng.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này tập trung vào giới hạn của sender-constrained token khi client hoặc khóa riêng bị xâm phạm, cách xác minh binding ở resource server và cách ứng phó để giới hạn thiệt hại. Nội dung áp dụng cho web, mobile và service; không phụ thuộc Java, Spring hoặc Spring Security.

## Sender constraint bảo vệ điều gì?

Với bearer access token, bất kỳ bên nào có token đều có thể thử sử dụng nó. Nếu token bị lộ trong log, bộ nhớ, proxy, backup hoặc thiết bị, attacker có thể gửi token từ một máy khác cho đến khi token hết hạn hoặc bị chặn.

Sender-constrained token bổ sung bằng chứng về người gửi:

- Với DPoP, client ký một proof JWT bằng private key và gửi kèm token.
- Với mTLS, client trình chứng thư trong TLS handshake; token được ràng buộc với chứng thư đó.

Resource server phải xác minh access token và bằng chứng sender constraint. Nếu chỉ kiểm tra chữ ký JWT và bỏ qua binding, hệ thống không còn được bảo vệ bởi cơ chế này.

Sender constraint chủ yếu làm giảm giá trị của token bị đánh cắp riêng lẻ. Nó không tự chứng minh người dùng đang có mặt, không xác nhận ý định của người dùng và không ngăn một client bị điều khiển thực hiện request hợp lệ.

## Phân biệt các mức độ xâm phạm

| Tình huống | Điều attacker có | Sender constraint giúp gì? | Rủi ro còn lại |
|---|---|---|---|
| Chỉ sao chép access token | Token nhưng không có private key/chứng thư liên quan | Có thể ngăn dùng token từ client khác nếu resource server xác minh binding đúng | Token vẫn có thể bị dùng nếu attacker đồng thời điều khiển client hợp lệ |
| Chỉ sao chép refresh token | Refresh token nhưng không có khóa binding | Có thể ngăn refresh từ nơi khác nếu authorization server yêu cầu proof/certificate phù hợp | Attacker có thể tìm cách điều khiển client hoặc lấy khóa |
| Private key bị trích xuất | Token và/hoặc private key | Binding không còn ngăn được attacker có đủ cả token và khóa | Attacker có thể tạo proof hoặc xác thực TLS như client |
| Client runtime bị điều khiển | Khả năng gọi API, đọc dữ liệu runtime hoặc yêu cầu khóa ký | Khóa không xuất được có thể vẫn ngăn trích xuất vật liệu khóa | Attacker có thể lạm dụng client như một signing oracle và gửi request hợp lệ |
| Client backend bị chiếm quyền | Quyền chạy workload, đọc token hoặc gọi key service | HSM/KMS có thể hạn chế việc lấy khóa thô | Attacker có thể dùng quyền của workload để ký hoặc gọi API |
| Authorization server hoặc resource server bị chiếm quyền | Quyền phát hành token hoặc bỏ qua kiểm tra | Sender constraint không giải quyết được trust boundary đã bị phá vỡ | Kẻ tấn công có thể phát hành token, bỏ qua binding hoặc truy cập dữ liệu trực tiếp |

Threat model phải xác định attacker kiểm soát lớp nào. Cụm từ “khóa bị xâm phạm” cũng cần làm rõ: khóa bị sao chép, quyền gọi thao tác ký bị lạm dụng, hay thiết bị lưu khóa đã bị chiếm quyền.

## Khi private key bị lộ

Nếu attacker lấy được private key dùng cho DPoP, họ có thể tạo proof bằng khóa đó. Nếu private key của chứng thư mTLS bị lấy, attacker có thể tìm cách thiết lập TLS connection với chứng thư tương ứng. Khi họ đồng thời có token còn hiệu lực và resource server không biết khóa đã bị thu hồi, sender constraint không còn ngăn được việc sử dụng token.

Các hậu quả có thể gồm:

- Phát lại hoặc tạo proof mới cho access token đang còn hiệu lực.
- Sử dụng refresh token đã được ràng buộc với khóa để xin access token mới, nếu authorization server hỗ trợ và token/grant chưa bị thu hồi.
- Giả mạo client trong phạm vi quyền mà khóa hoặc chứng thư đại diện.
- Duy trì truy cập cho đến khi token, khóa, chứng thư hoặc grant bị vô hiệu hóa tại các thành phần liên quan.

Việc xóa public key khỏi JWKS hoặc thay chứng thư ở một nơi chưa chắc lập tức chặn mọi request. Resource server có thể cache metadata, JWKS hoặc trạng thái introspection. Cần có quy trình phân phối thay đổi trust và kiểm tra hiệu lực ở mọi node.

## Khi client runtime bị chiếm quyền nhưng khóa không xuất được

Một khóa được tạo trong Secure Enclave, TEE, StrongBox, HSM hoặc KMS có thể được cấu hình không xuất được. Điều này làm attacker khó lấy private key dạng thô. Tuy nhiên, nếu attacker kiểm soát tiến trình ứng dụng, họ có thể:

- Hook hàm tạo DPoP proof hoặc lớp HTTP để thay đổi request trước khi ký.
- Gọi API ký của hệ điều hành hoặc HSM thông qua quyền của ứng dụng.
- Đọc access token trong bộ nhớ khi ứng dụng chuẩn bị gửi request.
- Thay đổi method, URL hoặc payload rồi yêu cầu khóa ký proof cho request đó.
- Sử dụng session và quyền đang hoạt động để thực hiện hành động nghiệp vụ.
- Chặn hoặc thay đổi dữ liệu hiển thị, khiến người dùng không nhận ra request đã bị sửa.

Trong tình huống này, phần cứng vẫn có thể giữ kín vật liệu khóa, nhưng không thể biết request đó có đúng ý định của người dùng hay không nếu ứng dụng và tiến trình đã bị kiểm soát. Khóa không xuất được bảo vệ việc trích xuất; nó không bảo vệ toàn bộ ngữ cảnh sử dụng khóa.

Ví dụ, ứng dụng mobile yêu cầu phần cứng ký DPoP proof cho một request chuyển tiền. Malware điều khiển tiến trình có thể thay URL hoặc dữ liệu request trước khi gọi thao tác ký. Proof có thể hợp lệ về mật mã nhưng request vẫn trái với ý định người dùng. Resource server cần kiểm tra quyền nghiệp vụ và hệ thống cần có bước xác nhận giao dịch gắn với nội dung cụ thể.

## DPoP: binding và giới hạn khi client bị chiếm quyền

DPoP (Demonstrating Proof of Possession, RFC 9449) dùng một JWT proof được ký bằng private key của client. Authorization server có thể ràng buộc token với thumbprint của public key; resource server kiểm tra proof và access token có cùng binding.

Một DPoP proof cho request đến resource server thường chứa các claim:

| Claim/header | Vai trò |
|---|---|
| typ | Xác định loại proof là dpop+jwt |
| alg | Thuật toán chữ ký bất đối xứng được phép |
| jwk | Public key dùng để xác minh proof |
| jti | Định danh duy nhất của proof, hỗ trợ phát hiện phát lại |
| htm | HTTP method của request |
| htu | URI đích theo quy tắc chuẩn hóa của DPoP |
| iat | Thời điểm tạo proof |
| ath | Hash của access token gắn với request tại resource server |
| nonce | Giá trị server cấp nếu cơ chế nonce được yêu cầu |

Resource server cần kiểm tra chữ ký proof, method, URI, thời gian, token hash, nonce khi áp dụng và thumbprint của public key phải khớp binding trong access token. Proof cũ phải bị từ chối theo chính sách replay detection.

Nếu attacker chỉ có access token nhưng không có private key, họ không thể tạo proof hợp lệ. Nhưng nếu attacker điều khiển runtime, họ có thể gọi hàm ký để tạo proof mới. Nếu private key bị trích xuất, attacker có thể tạo proof bên ngoài ứng dụng. Trong cả hai trường hợp, DPoP không thể tự phân biệt request do người dùng hợp lệ tạo ra với request do attacker điều khiển client tạo ra.

DPoP cũng không thay thế xác minh issuer, audience, exp, scope hoặc quyền trên tài nguyên. Một proof hợp lệ chỉ chứng minh request được ký bằng khóa gắn với token theo quy tắc DPoP; nó không tự cấp quyền nghiệp vụ.

## mTLS-bound token: binding với chứng thư client

OAuth mTLS (RFC 8705) có thể ràng buộc access token với client certificate. Authorization server phát hành token chứa thông tin xác nhận chứng thư, thường là claim cnf với thumbprint x5t#S256. Khi client gọi resource server, nó trình private key tương ứng trong TLS handshake.

Resource server phải:

1. Xác minh TLS client certificate theo trust store và chính sách PKI.
2. Kiểm tra thời hạn, chain, mục đích sử dụng và trạng thái chứng thư theo chính sách.
3. Lấy danh tính chứng thư thực sự được dùng trong kết nối TLS.
4. So sánh thumbprint chứng thư với binding trong access token.
5. Từ chối nếu chứng thư không khớp hoặc không còn được tin cậy.

Nếu TLS kết thúc tại reverse proxy hoặc API gateway, thông tin chứng thư phải được chuyển đến resource server qua một kênh nội bộ tin cậy. Proxy cần xóa header do client tự gửi có thể giả mạo danh tính chứng thư và chỉ thêm thông tin đã xác minh của chính nó. Nếu resource server tin header không được bảo vệ, attacker có thể giả mạo binding.

Khi private key của chứng thư bị lộ, attacker có thể thử sử dụng chứng thư để thiết lập kết nối. Khi client runtime bị chiếm quyền, attacker cũng có thể yêu cầu TLS stack sử dụng chứng thư hợp lệ. mTLS giảm rủi ro token bị sao chép riêng lẻ, nhưng không ngăn được việc lạm dụng client có quyền sử dụng chứng thư.

## Sender constraint không đồng nghĩa với client authentication

Một số cơ chế có tên gọi gần nhau nhưng bảo vệ các điểm khác nhau:

| Cơ chế | Bảo vệ | Không tự cung cấp |
|---|---|---|
| private_key_jwt | Client chứng minh danh tính với authorization server bằng assertion ký | Không tự ràng buộc access token với khóa ở resource server |
| mTLS client authentication | Client xác thực tại endpoint bằng chứng thư | Không tự bảo đảm access token phát hành được ràng buộc với chứng thư nếu không dùng certificate-bound token |
| DPoP | Proof-of-possession cho token/request theo khóa client | Không chứng minh người dùng đã chấp thuận nội dung nghiệp vụ |
| PKCE | Authorization code chỉ đổi được khi có code_verifier tương ứng | Không bảo vệ token sau khi đã phát hành |
| Hardware-backed key | Giảm khả năng trích xuất private key | Không ngăn runtime đã chiếm quyền yêu cầu khóa ký |

Không được coi việc client đã xác thực mạnh tại token endpoint là bằng chứng resource server đã kiểm tra sender constraint. Resource server phải xác minh token binding theo đúng cơ chế được dùng.

## Các biện pháp giảm thiểu khi client hoặc khóa có rủi ro

Không có biện pháp nào giải quyết mọi tình huống. Nên kết hợp kiểm soát theo từng lớp:

### Giới hạn quyền và thời gian

- Cấp scope tối thiểu, audience/resource cụ thể và quyền theo từng hành động.
- Dùng access token có thời hạn phù hợp với mức độ nhạy cảm.
- Giới hạn refresh token bằng absolute lifetime, idle lifetime, rotation và replay detection.
- Không dùng một khóa hoặc một token chung cho nhiều thiết bị, môi trường hay workload không liên quan.
- Yêu cầu xác thực lại hoặc step-up trước thao tác có tác động lớn.
- Tách quyền đọc dữ liệu khỏi quyền tạo giao dịch hoặc thay đổi cấu hình.

### Bảo vệ khóa và client

- Tạo khóa riêng cho từng client hoặc thiết bị; tránh private key dùng chung trong toàn bộ bản cài đặt.
- Dùng HSM/KMS hoặc hardware-backed key khi phù hợp; hạn chế quyền gọi thao tác ký.
- Tách khóa DPoP, khóa client assertion và khóa chứng thư TLS theo mục đích.
- Có inventory khóa, thumbprint, certificate serial, owner, môi trường và ngày hết hạn.
- Xoay vòng khóa có giai đoạn overlap được kiểm soát; có quy trình thu hồi khẩn cấp.
- Cập nhật ứng dụng, kiểm soát dependency và giảm bề mặt instrumentation/hooking.
- Không ghi token, proof hoặc private key vào log, crash report và telemetry.

### Kiểm soát ở resource server

- Luôn xác minh access token, issuer, audience, thời hạn, scope và sender binding.
- Với DPoP, kiểm tra proof mới, htm, htu, iat, jti, ath, nonce nếu cần và thumbprint.
- Với mTLS, xác minh certificate chain và thumbprint gắn trong token.
- Có replay cache hoặc cơ chế phát hiện proof/token bị phát lại theo profile.
- Kiểm tra quyền trên tài nguyên và trạng thái nghiệp vụ sau khi token hợp lệ.
- Dùng introspection, denylist, grant/session version hoặc sự kiện thu hồi khi cần vô hiệu hóa nhanh.
- Không tin header danh tính chứng thư từ proxy nếu kênh chuyển tiếp không được bảo vệ.

### Xác nhận giao dịch nhạy cảm

Sender constraint chứng minh possession của khóa, không chứng minh ý định người dùng. Với giao dịch có giá trị cao, cần ràng buộc xác nhận của người dùng với nội dung giao dịch:

- Hiển thị người nhận, số tiền, tài khoản nguồn và thông tin quan trọng từ dữ liệu backend đáng tin cậy.
- Tạo transaction identifier hoặc challenge gắn với đúng nội dung đã chuẩn bị.
- Yêu cầu xác nhận độc lập theo chính sách, có thể dùng step-up authentication hoặc cơ chế ký giao dịch.
- Backend kiểm tra lại nội dung đã được xác nhận trước khi thực hiện.
- Dùng idempotency để tránh giao dịch bị lặp khi client retry.

Một màn hình xác nhận do client bị kiểm soát tự dựng không phải bằng chứng độc lập rằng người dùng đã thấy đúng nội dung. Hệ thống cần thiết kế trust boundary cho bước xác nhận.

## Phát hiện dấu hiệu client hoặc khóa bị xâm phạm

Không nên chỉ dựa vào một tín hiệu đơn lẻ như root detection, certificate error hoặc DPoP failure. Kết hợp các dấu hiệu:

- DPoP proof thất bại lặp lại, thumbprint không khớp hoặc proof bị phát lại.
- Một khóa xuất hiện từ nhiều thiết bị/vùng địa lý bất thường trong khoảng thời gian ngắn.
- Chứng thư được dùng từ workload hoặc mạng không nằm trong hồ sơ client.
- Refresh token rotation phát hiện token cũ bị dùng lại.
- Client tạo lưu lượng khác thường, gọi endpoint ngoài phạm vi hành vi đã đăng ký hoặc tăng đột biến lỗi authorization.
- Attestation hoặc trạng thái ứng dụng không đạt tiêu chí đã cấu hình.
- Số lần ký tăng bất thường, request thay đổi method/URL hoặc có nhiều giao dịch bị từ chối.
- Khóa/chứng thư sắp hết hạn, bị thay đổi ngoài lịch hoặc có sự kiện truy cập key service bất thường.

Các tín hiệu này cần được gắn với client ID, key thumbprint/certificate serial, session/grant và thời điểm. Không ghi private key, token hoặc DPoP proof thô vào log. Có thể lưu fingerprint, mã lỗi và metadata cần thiết để điều tra.

## Quy trình ứng phó khi private key bị lộ

Khi có bằng chứng private key bị trích xuất hoặc quyền sử dụng khóa bị lạm dụng, xử lý như sự cố credential:

1. **Khoanh vùng:** xác định client, key thumbprint hoặc certificate serial, token family, grant, môi trường và resource server liên quan.
2. **Chặn sử dụng khóa:** vô hiệu hóa key registration, thu hồi chứng thư hoặc đưa thumbprint vào deny policy tại authorization server/resource server theo khả năng hệ thống.
3. **Thu hồi token:** thu hồi refresh token, grant và access token liên quan nếu provider hỗ trợ; không giả định JWT tự xác minh đã mất hiệu lực tức thời.
4. **Cập nhật trạng thái:** làm mới JWKS/metadata hoặc certificate trust, cập nhật introspection cache, denylist và trạng thái session/grant ở mọi node.
5. **Vô hiệu hóa client bị ảnh hưởng:** tạm dừng client/workload hoặc giới hạn scope và endpoint cho đến khi xác minh được môi trường sạch.
6. **Điều tra:** xem xét log client, key service, token endpoint, resource server và giao dịch; xác định thời điểm bắt đầu, phạm vi truy cập và dữ liệu bị ảnh hưởng.
7. **Tạo khóa mới:** tạo khóa riêng mới trong môi trường đã khôi phục, đăng ký public key/chứng thư mới và xác minh binding đầu-cuối.
8. **Cấp lại quyền:** yêu cầu authorization flow hoặc đăng ký client mới theo chính sách; không tiếp tục dùng token gắn với khóa bị xâm phạm.
9. **Giám sát tăng cường:** theo dõi việc dùng khóa cũ, token family cũ và các request bất thường sau khi khôi phục.

Nếu chỉ xóa khóa khỏi JWKS nhưng resource server cache khóa cũ, token có thể vẫn được xác minh trong khoảng thời gian cache còn hiệu lực. Với sự cố nghiêm trọng, cần có cơ chế thu hồi khóa khẩn cấp hoặc cập nhật trust cache có kiểm soát. Không chỉ dựa vào TTL thông thường nếu cần chặn ngay.

## Quy trình khi client runtime bị chiếm quyền

Nếu khóa không bị trích xuất nhưng attacker kiểm soát tiến trình client, cần giả định mọi thao tác mà client được phép thực hiện có thể bị lạm dụng:

1. Tạm dừng hoặc vô hiệu hóa client/session có rủi ro cao.
2. Thu hồi grant/refresh token liên quan nếu có thể.
3. Chặn các hành động nhạy cảm ở resource server, yêu cầu xác thực lại hoặc step-up.
4. Kiểm tra request, giao dịch và dữ liệu đã truy cập trong thời gian nghi vấn.
5. Xác định nguyên nhân runtime compromise, cập nhật ứng dụng hoặc môi trường và loại bỏ mã độc.
6. Tạo session/khóa mới sau khi thiết bị hoặc workload đã được làm sạch.
7. Theo dõi dấu hiệu attacker tiếp tục điều khiển client hoặc dùng token cũ.

Không thể giải quyết runtime compromise chỉ bằng cách đổi private key nếu attacker vẫn điều khiển tiến trình và có thể yêu cầu khóa mới ký. Phải khôi phục tính toàn vẹn của client hoặc chuyển sang thiết bị/workload đáng tin cậy trước khi cấp credential mới.

## Ví dụ: mobile client dùng DPoP

Một ứng dụng mobile tạo khóa DPoP không xuất được trong vùng bảo vệ phần cứng. Authorization server cấp access token có binding đến thumbprint của public key. Khi gọi Payments API, ứng dụng tạo proof mới cho từng request.

Nếu attacker chỉ sao chép access token từ log bị lộ, họ không có khóa để tạo proof tương ứng; Payments API từ chối request thiếu proof hoặc có thumbprint sai.

Nếu thiết bị bị chiếm quyền và attacker có thể điều khiển tiến trình, họ có thể gọi ứng dụng ký proof cho request do attacker chuẩn bị. Proof vẫn có thể hợp lệ về mật mã. Vì vậy Payments API còn phải kiểm tra scope, quyền trên tài khoản, hạn mức, trạng thái giao dịch và bước xác nhận giao dịch. Khi phát hiện dấu hiệu compromise, backend thu hồi grant/session và chặn khóa/token liên quan.

Ví dụ này cho thấy DPoP giảm rủi ro token bị sao chép nhưng không thay thế bảo vệ thiết bị, kiểm soát runtime hoặc authorization nghiệp vụ.

## Những lỗi thường gặp

- Cho rằng sender-constrained token khiến token không thể bị đánh cắp hoặc lạm dụng.
- Đồng nhất khóa không xuất được với khóa không thể bị sử dụng trái phép.
- Chỉ xác minh chữ ký access token mà không kiểm tra DPoP proof hoặc mTLS certificate binding.
- Cho rằng private_key_jwt tự ràng buộc access token với khóa client.
- Dùng một private key chung cho mọi thiết bị hoặc mọi môi trường.
- Không có inventory và quy trình thu hồi key thumbprint/certificate serial.
- Chỉ xóa khóa ở authorization server nhưng không cập nhật cache/trust tại resource server.
- Giả định thu hồi refresh token lập tức vô hiệu hóa JWT access token đã phát hành.
- Tin root/jailbreak detection hoặc attestation là bằng chứng tuyệt đối thiết bị an toàn.
- Dùng DPoP proof hợp lệ như bằng chứng người dùng đã xác nhận giao dịch.
- Không điều tra request và giao dịch đã thực hiện trước khi phát hiện compromise.
- Cấp khóa/token mới trong khi client runtime vẫn bị attacker kiểm soát.

## Checklist thiết kế và ứng phó

- [ ] Xác định rõ threat model: token bị sao chép, khóa bị trích xuất hay client runtime bị chiếm quyền.
- [ ] Dùng sender constraint đúng profile và xác minh binding ở mọi resource server.
- [ ] Với DPoP, kiểm tra proof signature, htm, htu, iat, jti, ath, nonce và thumbprint.
- [ ] Với mTLS, xác minh certificate chain, trạng thái chứng thư và thumbprint trong token.
- [ ] Không nhầm client authentication với sender-constrained access token.
- [ ] Tạo khóa riêng theo client/thiết bị/workload; không dùng khóa chung.
- [ ] Giữ private key trong HSM/KMS hoặc hardware-backed storage khi phù hợp.
- [ ] Giới hạn quyền gọi thao tác ký và theo dõi hành vi key service.
- [ ] Giới hạn scope, audience, token lifetime và refresh token lifetime.
- [ ] Có replay detection và cơ chế cập nhật trạng thái thu hồi.
- [ ] Bảo vệ TLS termination/proxy để không thể giả mạo thông tin client certificate.
- [ ] Gắn xác nhận giao dịch nhạy cảm với nội dung giao dịch ở phía server.
- [ ] Có quy trình khẩn cấp để thu hồi khóa, chứng thư, grant, refresh token và session.
- [ ] Cập nhật cache/trust tại mọi resource server sau sự cố.
- [ ] Chỉ cấp khóa/token mới sau khi client hoặc thiết bị đã được khôi phục và xác minh.

## Tự kiểm tra

1. Sender-constrained token ngăn được tình huống nào khi attacker chỉ sao chép access token?
2. Vì sao private key không xuất được vẫn có thể bị lạm dụng?
3. Client runtime bị chiếm quyền khác với private key bị trích xuất như thế nào?
4. DPoP proof cần ràng buộc với request và access token qua những claim nào?
5. mTLS-bound token liên kết với client certificate ra sao?
6. private_key_jwt khác sender-constrained token ở mục tiêu bảo vệ nào?
7. Vì sao proof hợp lệ về mật mã không chứng minh người dùng có ý định thực hiện giao dịch?
8. Khi private key bị lộ, vì sao phải cập nhật trạng thái ở cả authorization server và resource server?
9. Vì sao cần khôi phục tính toàn vẹn của client trước khi cấp khóa mới?

Người học nắm vững bài này khi có thể phân biệt token theft, key compromise và runtime compromise; giải thích giới hạn của DPoP/mTLS/hardware-backed key; đồng thời xây dựng quy trình thu hồi và khôi phục để ngăn attacker tiếp tục sử dụng client hoặc khóa đã bị chiếm quyền.
