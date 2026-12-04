# Thiết bị bị chiếm quyền và giới hạn bảo vệ token

Ứng dụng mobile thường lưu credential để duy trì đăng nhập giữa các lần mở ứng dụng. Access token cho phép gọi API trong một khoảng thời gian; refresh token có thể xin access token mới và vì vậy thường có giá trị lâu dài hơn. Khi thiết bị bị root/jailbreak, cài mã độc, bị can thiệp lúc chạy hoặc bị mất, kẻ tấn công có thể tìm cách đọc token, điều khiển ứng dụng hợp lệ hoặc sử dụng khóa ngay cả khi không trích xuất được khóa khỏi phần cứng.

Không có một cơ chế đơn lẻ nào bảo đảm token an toàn tuyệt đối trên thiết bị đã bị kiểm soát. Secure storage và khóa phần cứng làm tăng độ khó trích xuất credential; PKCE bảo vệ authorization code; DPoP hoặc mTLS có thể ràng buộc token với khóa người gửi; attestation cung cấp tín hiệu về môi trường ứng dụng. Mỗi biện pháp bảo vệ một phần khác nhau và đều có giới hạn.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này tập trung vào threat model của thiết bị mobile, cách bảo vệ token và khóa, giới hạn của các biện pháp chống can thiệp, cũng như quy trình xử lý khi thiết bị bị mất hoặc bị xâm phạm. Nội dung áp dụng cho ứng dụng mobile đa nền tảng, không phụ thuộc Java, Spring hoặc Spring Security.

## Threat model: điều gì có thể xảy ra trên thiết bị?

Ứng dụng mobile chạy trong môi trường do người dùng sở hữu. Hệ điều hành cung cấp sandbox, phân quyền và kho khóa bảo mật, nhưng thiết bị có thể bị cấu hình lại, khai thác lỗ hổng hoặc kiểm soát bởi phần mềm độc hại. Khi đánh giá rủi ro, cần phân biệt kẻ tấn công chỉ có bản sao token với kẻ tấn công kiểm soát cả tiến trình ứng dụng.

| Tình huống | Khả năng của kẻ tấn công | Rủi ro đối với token |
|---|---|---|
| Thiết bị bị mất nhưng vẫn khóa đúng cách | Có thể truy cập vật lý, thử khai thác màn hình khóa hoặc sao lưu | Tìm cách lấy token/credential đã lưu hoặc dùng phiên còn hoạt động |
| Root hoặc jailbreak | Có thể vượt một số ranh giới bảo vệ hệ điều hành, đọc dữ liệu ứng dụng hoặc can thiệp tiến trình | Trích xuất token, hook API, quan sát dữ liệu sau giải mã |
| Malware hoặc ứng dụng độc hại | Có thể lạm dụng quyền trợ năng, overlay, clipboard, notification hoặc lỗ hổng hệ điều hành | Lừa người dùng, thu thập dữ liệu hoặc điều khiển thao tác |
| Instrumentation/hooking | Gắn debugger, hook hàm mạng, bộ nhớ hoặc API mật mã | Lấy token khi ứng dụng đang dùng hoặc gọi khóa thay ứng dụng |
| App bị sửa đổi hoặc đóng gói lại | Thay đổi luồng kiểm tra, endpoint, kiểm soát thiết bị hoặc mã xác thực | Bỏ qua kiểm tra cục bộ, chuyển token đến máy chủ của kẻ tấn công |
| Backup/log/crash report không an toàn | Đọc dữ liệu đã ghi ra file, backup hoặc báo cáo lỗi | Lấy token, khóa hoặc thông tin phiên tồn tại ngoài vùng bảo vệ |
| Thiết bị đã mở khóa và người dùng đang đăng nhập | Điều khiển ứng dụng theo quyền người dùng | Gọi API qua phiên hợp lệ mà không cần trích xuất token |

Một kịch bản quan trọng là kẻ tấn công không cần lấy được private key. Nếu họ kiểm soát tiến trình ứng dụng hoặc có thể điều khiển ứng dụng hợp lệ, họ có thể yêu cầu hệ điều hành sử dụng khóa để ký proof, sau đó gửi request có xác thực. Vì vậy, “khóa không xuất được” có nghĩa vật liệu khóa khó bị đọc trực tiếp; điều đó không đồng nghĩa không thể lạm dụng thao tác ký.

## Các lớp bảo vệ OAuth/OIDC trên mobile

Ứng dụng mobile thường là **public client** vì người dùng kiểm soát thiết bị và có thể phân tích gói cài đặt hoặc môi trường chạy. Không nhúng client secret dùng chung trong binary, tài nguyên, file cấu hình hoặc biến môi trường của ứng dụng.

Luồng đăng nhập khuyến nghị:

1. Dùng trình duyệt hệ thống hoặc external user-agent để người dùng xác thực tại OpenID Provider.
2. Dùng Authorization Code Flow với PKCE S256.
3. Tạo code_verifier và state ngẫu nhiên mới cho mỗi giao dịch; dùng nonce khi thực hiện OIDC và xác minh ID token.
4. Dùng redirect URI native app được đăng ký và kiểm tra callback chặt chẽ.
5. Chỉ gửi code_verifier đến token endpoint qua TLS khi đổi authorization code.
6. Lưu token theo chính sách bảo vệ của nền tảng; tránh ghi token vào log hoặc URL.

PKCE bảo vệ authorization code khỏi bị đổi bởi bên không có verifier. Sau khi token đã được cấp, PKCE không ngăn mã độc đọc access token hoặc refresh token từ bộ nhớ, storage hay log. Cần các lớp bảo vệ riêng cho token sau cấp phát.

## Lưu token trong vùng bảo vệ của hệ điều hành

Không lưu refresh token dạng văn bản thuần trong file cấu hình, SQLite, shared preferences không mã hóa, clipboard, log hoặc backup thông thường. Dùng cơ chế credential storage do hệ điều hành cung cấp và chọn chính sách truy cập phù hợp.

| Nền tảng | Cơ chế thường dùng | Điểm cần lưu ý |
|---|---|---|
| Android | Android Keystore để tạo/quản lý khóa; có thể dùng khóa để mã hóa credential lưu trữ | Khóa có thể được bảo vệ bằng TEE hoặc StrongBox nếu thiết bị hỗ trợ; không phải thiết bị nào cũng có mức bảo vệ giống nhau |
| iOS/iPadOS | Keychain Services để lưu credential; Secure Enclave để thực hiện một số thao tác khóa riêng | Secure Enclave bảo vệ khóa được hỗ trợ, không phải kho lưu trữ tùy ý cho mọi loại dữ liệu; chọn accessibility và access control phù hợp |
| Thiết bị đa nền tảng | API bảo mật của hệ điều hành thông qua lớp tích hợp đã được kiểm chứng | Xác minh lớp tích hợp thực sự dùng Keychain/Keystore; không giả định mọi thư viện lưu trữ đều có cùng mức bảo vệ |

### Lưu access token và refresh token khác nhau

- **Access token** thường có thời hạn ngắn. Ưu tiên giữ trong bộ nhớ khi ứng dụng hoạt động và loại bỏ khi không còn cần thiết.
- **Refresh token** có vòng đời dài hơn và cần được lưu trong kho credential bảo vệ của hệ điều hành. Nếu provider hỗ trợ rotation, client phải cập nhật token thay thế an toàn.
- **Private key** dùng cho DPoP hoặc cơ chế proof-of-possession nên được tạo và giữ trong Keystore/Secure Enclave khi nền tảng hỗ trợ; ưu tiên cấu hình không xuất được.
- **Session metadata** như issuer, client ID, thời hạn và trạng thái grant có thể lưu riêng, nhưng không được dùng metadata thay cho xác minh token.

Nếu refresh token được mã hóa trước khi lưu, khóa giải mã không được đặt cạnh ciphertext trong file dễ đọc. Dùng khóa được quản lý bởi hệ điều hành, giới hạn quyền truy cập và không xuất khóa ra ngoài nếu không cần.

### Kiểm soát quyền truy cập khóa

Một số nền tảng cho phép yêu cầu xác thực người dùng hoặc sinh trắc học trước khi sử dụng khóa. Điều này phù hợp với thao tác nhạy cảm như ký giao dịch hoặc mở khóa credential. Tuy nhiên:

- Sinh trắc học tại thiết bị không thay thế xác thực người dùng tại OP.
- Xác nhận sinh trắc học không tự chứng minh với API rằng người dùng đã đồng ý một giao dịch cụ thể; ứng dụng cần gắn xác nhận với nội dung giao dịch.
- Nếu chính sách yêu cầu xác thực lại, cần dùng luồng OIDC phù hợp như max_age/acr_values theo khả năng OP, không chỉ dựa vào màn hình sinh trắc học cục bộ.
- Cấu hình user presence hoặc biometric requirement có thể làm khóa không dùng được sau khi thay đổi sinh trắc học hoặc trạng thái thiết bị; cần có quy trình khôi phục.

## Khóa phần cứng: tăng độ khó trích xuất, không loại bỏ lạm dụng

Hardware-backed key được tạo hoặc lưu trong vùng bảo vệ như TEE, Secure Enclave hoặc StrongBox. Private key có thể được giữ không xuất được; ứng dụng chỉ yêu cầu phần cứng thực hiện thao tác ký hoặc giải mã được phép.

Lợi ích:

- Giảm khả năng trích xuất trực tiếp private key từ file hoặc bộ nhớ ứng dụng.
- Có thể gắn thao tác khóa với trạng thái thiết bị hoặc xác thực người dùng.
- Có thể hỗ trợ chứng thực nguồn gốc khóa trên các nền tảng và thiết bị đáp ứng yêu cầu.

Giới hạn:

- Không phải mọi thiết bị đều có phần cứng bảo vệ khóa giống nhau; cần xử lý thiết bị không hỗ trợ.
- Malware hoặc tiến trình đã chiếm quyền có thể gọi API sử dụng khóa nếu kiểm soát được ứng dụng và thỏa điều kiện truy cập.
- Khóa phần cứng không ngăn việc đọc access token đã nằm trong bộ nhớ ứng dụng.
- Khóa không xuất được vẫn có thể bị lạm dụng như một “oracle ký” nếu kẻ tấn công điều khiển được request.
- Thay đổi thiết bị, khôi phục backup hoặc cài lại ứng dụng có thể khiến khóa cũ không còn truy cập được.

Không quảng cáo hardware-backed storage là bảo vệ tuyệt đối. Mô hình đe dọa cần ghi rõ tài sản được bảo vệ là private key, token lưu trữ hay thao tác sử dụng token.

## Ràng buộc token với khóa người gửi bằng DPoP

DPoP (Demonstrating Proof of Possession) cho phép client tạo proof JWT được ký bằng private key cho request. Nếu authorization server hỗ trợ và cấp token theo sender constraint, access token hoặc refresh token có thể được ràng buộc với khóa của thiết bị.

Luồng khái quát:

1. Ứng dụng tạo cặp khóa DPoP, ưu tiên khóa không xuất được trong vùng bảo vệ phần cứng nếu hỗ trợ.
2. Khi đổi authorization code hoặc refresh token, ứng dụng gửi DPoP proof mới đến token endpoint.
3. Authorization server xác minh proof và gắn token với public key hoặc thumbprint tương ứng.
4. Khi gọi resource server, ứng dụng tạo proof mới cho request theo đúng method, URL và thời điểm.
5. Resource server xác minh access token và proof, đồng thời kiểm tra token được ràng buộc với khóa đó.

DPoP giúp giảm giá trị của token bị sao chép đơn lẻ: kẻ tấn công có token nhưng không có khóa phù hợp sẽ khó dùng token tại thiết bị khác. DPoP không bảo vệ nếu kẻ tấn công có thể điều khiển ứng dụng hợp lệ để yêu cầu khóa ký proof, hoặc nếu cả private key lẫn token đều bị xâm phạm.

Không phải provider nào cũng hỗ trợ DPoP hoặc cho phép ràng buộc refresh token. Client phải kiểm tra capability và cấu hình token binding của OP. Chỉ thêm header DPoP không biến một bearer token đã cấp thành token sender-constrained.

## mTLS và chứng thư trên mobile

mTLS có thể ràng buộc token với client certificate. Ứng dụng chứng minh quyền sở hữu private key tương ứng trong TLS handshake; resource server hoặc authorization server kiểm tra chứng thư theo cấu hình.

Trên mobile, việc cấp phát, gia hạn và thu hồi chứng thư có thể phức tạp hơn DPoP vì cần quản lý PKI và cấu hình kết nối. mTLS phù hợp khi tổ chức có hạ tầng chứng thư thiết bị và kiểm soát vòng đời khóa. Không nhúng một private key dùng chung vào mọi bản cài đặt. Mỗi thiết bị hoặc workload cần credential riêng, có khả năng thu hồi riêng.

Client certificate không tự chứng minh người dùng đang hiện diện và cũng không thay thế kiểm tra access token, audience, scope hoặc quyền trên tài nguyên. Nếu chứng thư bị sao chép hoặc thiết bị bị kiểm soát, kẻ tấn công vẫn có thể thử sử dụng nó.

## Attestation và tín hiệu toàn vẹn thiết bị

Attestation có thể cung cấp bằng chứng có cấu trúc về ứng dụng hoặc môi trường thiết bị. Ví dụ, hệ sinh thái Android có Play Integrity API; hệ sinh thái Apple có App Attest. Ứng dụng gửi challenge hoặc nonce đến dịch vụ attestation, nhận kết quả và gửi về backend để backend xác minh theo tài liệu nền tảng.

Backend có thể dùng tín hiệu attestation để đánh giá:

- Ứng dụng có được ký/phân phối theo nguồn đã đăng ký hay không.
- Request có gắn với challenge mới do backend phát hành hay không.
- Môi trường thiết bị có đáp ứng một số tiêu chí toàn vẹn mà nền tảng cung cấp hay không.
- Tín hiệu có dấu hiệu giả mạo, phát lại hoặc không khớp ứng dụng/phiên hay không.

Attestation là tín hiệu rủi ro, không phải bằng chứng tuyệt đối rằng thiết bị sạch. Kết quả có thể không khả dụng trên một số thiết bị, bị ảnh hưởng bởi phiên bản hệ điều hành hoặc chính sách nền tảng, và có giới hạn trước thiết bị đã bị kiểm soát sâu. Backend phải xác minh chữ ký, chain, challenge, thời hạn và audience theo hướng dẫn chính thức; không tin một cờ boolean do app tự gửi.

Không nên chỉ dựa vào root/jailbreak detection hoặc attestation để quyết định mọi request. Có thể kết hợp nhiều tín hiệu: trạng thái ứng dụng, khóa thiết bị, lịch sử đăng nhập, vị trí/rủi ro bất thường, tốc độ request và độ nhạy thao tác. Với tín hiệu yếu hoặc không có, hệ thống có thể yêu cầu xác thực lại, giới hạn thao tác nhạy cảm hoặc chuyển sang quy trình hỗ trợ; chính sách phải tránh khóa nhầm người dùng hợp lệ.

## Root/jailbreak detection và chống can thiệp

Ứng dụng có thể kiểm tra một số dấu hiệu root/jailbreak, debugger, instrumentation, binary bị sửa đổi hoặc môi trường giả lập. Các kiểm tra này có thể giúp phát hiện một số môi trường rủi ro, nhưng thường có thể bị vượt qua bằng kỹ thuật che giấu hoặc sửa ứng dụng.

Do đó:

- Xem kết quả detection là một tín hiệu, không phải ranh giới bảo mật duy nhất.
- Không chỉ dựa vào một đường dẫn file, process name hoặc cờ local để kết luận thiết bị an toàn.
- Không để toàn bộ chính sách authorization nằm trong client; backend/resource server phải quyết định quyền.
- Có thể giảm chức năng nhạy cảm hoặc yêu cầu step-up authentication khi rủi ro cao.
- Theo dõi phiên bản ứng dụng, trạng thái attestation và sự kiện bất thường ở backend.
- Không làm lộ chi tiết detection trong log phía client hoặc thông báo lỗi quá cụ thể cho attacker.

Obfuscation, anti-debugging và anti-tampering làm tăng chi phí phân tích nhưng không thay thế bảo vệ credential, giới hạn quyền hoặc xác minh server-side.

## Giảm thiểu rò rỉ token ngoài secure storage

Ngay cả khi token được lưu trong Keychain/Keystore, ứng dụng vẫn có thể vô tình sao chép token ra nơi khác:

- Log ứng dụng, HTTP debug log, analytics hoặc crash report.
- Clipboard, notification, screenshot hoặc nội dung hiển thị trên màn hình khóa.
- URL, deep link, query string hoặc custom scheme.
- Backup thiết bị hoặc bản backup do ứng dụng tự tạo.
- File tạm, cache, database hoặc dữ liệu đồng bộ.
- Bộ nhớ tiến trình và bản dump khi crash/debug.

Các biện pháp cần áp dụng:

1. Che hoặc loại bỏ Authorization header, access token, refresh token và DPoP proof khỏi log/trace.
2. Không đặt token trong URL hoặc deep link; callback chỉ mang authorization code và state theo giao thức.
3. Không đưa token vào clipboard, notification hoặc nội dung có thể hiển thị khi khóa màn hình.
4. Cấu hình backup để credential nhạy cảm không bị sao chép sang nơi không kiểm soát; khi restore, yêu cầu đăng nhập lại nếu khóa gốc không còn.
5. Xóa dữ liệu tạm và token khỏi bộ nhớ khi logout hoặc khi phiên bị thu hồi.
6. Hạn chế thời gian access token tồn tại trong bộ nhớ; tránh lưu bản sao không cần thiết.
7. Kiểm soát thư viện bên thứ ba có thể thu thập log, telemetry hoặc crash data.

TLS là bắt buộc khi gửi token. Certificate pinning có thể bổ sung bảo vệ trong một số ứng dụng có khả năng vận hành pin rotation và xử lý sự cố chứng thư, nhưng không thay thế TLS validation chuẩn và không ngăn được attacker đã kiểm soát tiến trình ứng dụng. Pinning sai có thể làm ứng dụng mất kết nối khi chứng thư hợp lệ được xoay vòng.

## Giới hạn của các cơ chế bảo vệ token

| Cơ chế | Giúp giảm rủi ro | Không bảo vệ được |
|---|---|---|
| PKCE | Authorization code bị chặn hoặc chèn vào callback | Access/refresh token sau khi đã phát hành |
| Keychain/Keystore | Trích xuất credential từ file hoặc bộ nhớ lưu trữ thông thường | Malware điều khiển ứng dụng hợp lệ hoặc token đã bị đọc trong runtime |
| Hardware-backed key | Trích xuất private key thô | Lạm dụng API ký khi tiến trình/thiết bị đã bị kiểm soát |
| DPoP | Dùng token bị sao chép mà không có khóa tương ứng | Attacker điều khiển client hợp lệ hoặc chiếm cả khóa và token |
| mTLS | Dùng token mà không có chứng thư/private key được ràng buộc | Chứng thư/khóa bị sao chép hoặc thiết bị bị kiểm soát |
| Attestation | Phát hiện một số trạng thái app/device không đạt tiêu chí | Chứng minh tuyệt đối thiết bị không có malware hoặc không bị khai thác |
| Root/jailbreak detection | Nhận diện một số dấu hiệu môi trường rủi ro | Phát hiện mọi kỹ thuật root/hide/hook |
| Obfuscation/anti-tampering | Tăng chi phí phân tích và sửa binary | Bảo vệ token hoặc quyền API khi backend không kiểm tra |
| Access token TTL ngắn | Giảm thời gian sử dụng token bị lộ | Thu hồi tức thời token đã phát hành |

Các cơ chế cần được kết hợp theo threat model. Backend vẫn phải xác minh access token, issuer, audience, thời hạn, scope và quyền trên từng tài nguyên. Không tin rằng request hợp lệ chỉ vì ứng dụng báo thiết bị an toàn.

## Refresh token rotation và quản lý phiên theo thiết bị

Nếu provider cấp refresh token cho mobile public client, nên dùng rotation hoặc sender constraint theo khả năng và chính sách của authorization server. Với rotation:

1. Client gửi refresh token hiện tại đến token endpoint.
2. Provider xác minh token, grant và binding nếu có.
3. Provider vô hiệu hóa token cũ và cấp token thay thế.
4. Client ghi token mới an toàn và chỉ tiếp tục sau khi cập nhật thành công.
5. Nếu token cũ bị dùng lại, provider có thể phát hiện replay và thu hồi token family.

Ứng dụng nên duy trì trạng thái phiên theo thiết bị ở backend khi sản phẩm cần khả năng quản lý thiết bị. Có thể gắn grant/session với định danh thiết bị ngẫu nhiên, public-key thumbprint hoặc thông tin đăng ký đã được xác minh. Device ID chỉ là nhãn để quản lý và audit; không phải bí mật và không tự chứng minh thiết bị là hợp lệ.

Không dùng một refresh token chung cho nhiều thiết bị. Mỗi lần đăng nhập/thiết bị nên có grant hoặc session riêng nếu provider và kiến trúc hỗ trợ. Nhờ đó, người dùng có thể thu hồi riêng thiết bị bị mất mà không nhất thiết đăng xuất tất cả thiết bị.

## Xử lý khi thiết bị bị mất hoặc bị xâm phạm

Quy trình ứng phó nên được khởi động từ backend hoặc kênh quản trị độc lập với thiết bị nghi bị xâm phạm:

1. Xác định tài khoản, thiết bị, client registration, session/grant và thời điểm hoạt động gần nhất.
2. Đánh dấu phiên thiết bị là bị thu hồi tại backend để chặn các request mới theo chính sách.
3. Gọi revocation endpoint để thu hồi refresh token hoặc grant liên quan nếu provider hỗ trợ.
4. Nếu dùng DPoP/mTLS, vô hiệu hóa binding hoặc thu hồi khóa/chứng thư theo khả năng provider và nền tảng.
5. Cập nhật resource server qua introspection, denylist, session version hoặc sự kiện thu hồi; ghi nhận rằng JWT tự xác minh có thể còn hiệu lực đến exp nếu không có kiểm tra trạng thái.
6. Yêu cầu xác thực lại trên thiết bị còn lại khi rủi ro tài khoản cao; thay credential nếu có dấu hiệu bị lộ.
7. Khi thiết bị cũ kết nối lại, ứng dụng xóa token/khóa cũ và không khôi phục session đã bị thu hồi.
8. Ghi audit về actor, thiết bị, phạm vi thu hồi và kết quả; không ghi token hoặc private key.

Xóa token khỏi ứng dụng trên thiết bị bị mất không phải biện pháp ứng phó đáng tin cậy vì người dùng có thể không còn truy cập thiết bị. Cần vô hiệu hóa grant/session ở phía server. Nếu resource server chỉ xác minh JWT cục bộ, access token cũ có thể còn dùng được đến exp; hãy tính đến khoảng thời gian này trong thiết kế TTL và cơ chế thu hồi.

## Ví dụ: ứng dụng ngân hàng trên thiết bị đã root

Một ứng dụng ngân hàng phát hiện tín hiệu thiết bị có dấu hiệu root và instrumentation:

1. Ứng dụng gửi attestation challenge đến dịch vụ backend theo quy trình được nền tảng hỗ trợ.
2. Backend xác minh kết quả attestation và kết hợp với lịch sử thiết bị, phiên bản ứng dụng, khóa DPoP và hành vi request.
3. Chính sách đánh giá thiết bị ở mức rủi ro cao; ứng dụng vẫn có thể cho phép xem thông tin cơ bản nhưng chặn thao tác chuyển tiền hoặc yêu cầu xác thực lại mạnh hơn.
4. Access token có scope tối thiểu và TTL ngắn; thao tác nhạy cảm cần xác nhận giao dịch riêng.
5. Nếu có bằng chứng credential bị lộ, backend thu hồi refresh token/grant, vô hiệu hóa session thiết bị và cập nhật trạng thái tại resource server.
6. Người dùng đăng nhập lại trên thiết bị đáng tin cậy và đăng ký khóa mới nếu chính sách cho phép.

Ví dụ này không coi root detection là bằng chứng duy nhất để kết luận gian lận. Tín hiệu thiết bị được dùng trong đánh giá rủi ro; quyết định cuối cùng dựa trên chính sách server-side và mức độ nhạy cảm của hành động.

## Checklist triển khai

- [ ] Đăng ký ứng dụng mobile là public client; không nhúng client secret.
- [ ] Dùng trình duyệt hệ thống và Authorization Code Flow với PKCE S256.
- [ ] Tạo state, verifier và nonce mới theo từng giao dịch phù hợp.
- [ ] Lưu refresh token trong Keychain/Keystore hoặc kho credential bảo vệ tương đương.
- [ ] Không lưu token dạng plaintext trong file, database, backup hoặc shared preferences thông thường.
- [ ] Ưu tiên hardware-backed, non-exportable key khi cần DPoP hoặc proof-of-possession và nền tảng hỗ trợ.
- [ ] Hiểu rõ khóa không xuất được vẫn có thể bị lạm dụng nếu tiến trình bị điều khiển.
- [ ] Dùng refresh token rotation hoặc sender constraint theo capability provider.
- [ ] Không chia sẻ refresh token giữa nhiều thiết bị; quản lý session/grant riêng khi có thể.
- [ ] Dùng attestation và root/jailbreak detection như tín hiệu rủi ro, không phải bảo đảm tuyệt đối.
- [ ] Bảo vệ token khỏi log, clipboard, notification, URL, crash report và backup.
- [ ] Giới hạn scope, audience và TTL của access token.
- [ ] Xác minh token và quyền tại backend/resource server; không tin quyết định authorization từ client.
- [ ] Có quy trình thu hồi từ xa khi thiết bị bị mất hoặc bị xâm phạm.
- [ ] Phân tích thời gian access token còn hiệu lực sau revocation và dùng introspection/denylist khi cần.

## Tự kiểm tra

1. Vì sao thiết bị root/jailbreak có thể làm lộ token dù ứng dụng dùng secure storage?
2. PKCE bảo vệ phần nào của OAuth flow và không bảo vệ phần nào sau khi token được cấp?
3. Hardware-backed non-exportable key giảm rủi ro gì, và vì sao malware vẫn có thể lạm dụng khóa?
4. DPoP ràng buộc token với thiết bị như thế nào? Điều gì xảy ra nếu attacker điều khiển được tiến trình ứng dụng?
5. Attestation và root/jailbreak detection khác nhau ra sao, và vì sao không nên coi chúng là bằng chứng tuyệt đối?
6. Vì sao device ID không phải credential hoặc bằng chứng thiết bị đáng tin cậy?
7. Khi thiết bị bị mất, vì sao phải thu hồi grant/session ở phía server thay vì chỉ xóa token cục bộ?
8. Vì sao JWT access token có thể tiếp tục được chấp nhận sau khi refresh token bị thu hồi?

Người học nắm vững bài này khi có thể lập threat model cho ứng dụng mobile, chọn lớp bảo vệ phù hợp, giải thích giới hạn của secure storage/DPoP/attestation và thiết kế quy trình thu hồi theo thiết bị khi credential có nguy cơ bị xâm phạm.
