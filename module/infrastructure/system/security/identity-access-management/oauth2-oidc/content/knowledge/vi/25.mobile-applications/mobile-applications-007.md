# Lưu credential bằng kho bảo mật của hệ điều hành

Ứng dụng di động thường phải giữ credential giữa các lần mở ứng dụng để người dùng không phải đăng nhập lại liên tục. Trong OAuth 2.0 và OpenID Connect (OIDC), credential quan trọng nhất cần bảo vệ là refresh token; access token thường có thời hạn ngắn và có thể được giữ trong bộ nhớ khi ứng dụng đang chạy. Nếu lưu token trong file, cơ sở dữ liệu hoặc vùng preferences thông thường, bản sao lưu, thiết bị bị mất, malware hoặc lỗi ghi log có thể làm lộ credential và cho phép người khác gọi API dưới danh nghĩa người dùng.

Hệ điều hành di động cung cấp kho bảo mật để bảo vệ secret và khóa mật mã. Trên iOS, Keychain lưu các dữ liệu nhạy cảm như refresh token. Trên Android, Android Keystore bảo vệ khóa mật mã; ứng dụng thường mã hóa token rồi lưu ciphertext trong vùng lưu trữ riêng của ứng dụng. Thiết kế đúng cần dùng kho phù hợp, giới hạn quyền truy cập, xử lý backup/migration có chủ đích và xóa hoặc thu hồi credential khi logout hay thiết bị bị mất.

## 1. Xác định credential nào cần lưu

Không phải mọi token đều cần được lưu bền vững. Hãy phân loại theo mục đích và thời gian sống:

| Credential/dữ liệu | Cách xử lý thường phù hợp | Lý do |
|---|---|---|
| Access token | Giữ trong bộ nhớ khi có thể; chỉ persist nếu yêu cầu offline hoặc khôi phục tác vụ thực sự cần. | Thường ngắn hạn; có thể lấy lại bằng refresh token. |
| Refresh token | Lưu trong kho bảo mật của hệ điều hành. | Có thể tồn tại lâu và dùng để lấy access token mới. |
| ID token | Chỉ lưu nếu ứng dụng có nhu cầu cụ thể; tránh dùng nó thay access token. | Dùng cho client xác nhận phiên xác thực và claim danh tính, không phải credential gọi API. |
| Client secret | Không nhúng vào ứng dụng di động phân phối cho người dùng. | Ứng dụng native là public client, không thể giữ bí mật dùng chung. |
| Private key của thiết bị | Tạo và giữ trong Keystore/Secure Enclave khi cần chứng minh possession hoặc mã hóa. | Khóa có thể không xuất được, giảm nguy cơ bị sao chép. |
| Thông tin hiển thị người dùng | Chỉ lưu dữ liệu tối thiểu, không nhạy cảm hoặc có thể tải lại. | Không cần giữ toàn bộ token chỉ để hiển thị tên/tài khoản. |

Một refresh token bị đánh cắp có thể cho phép kẻ tấn công lấy access token mới trong thời gian dài. Vì vậy, cần bảo vệ refresh token chặt hơn access token thông thường. Nếu Authorization Server hỗ trợ refresh token rotation và phát hiện reuse, ứng dụng phải thay thế token cũ bằng token mới theo đúng quy trình và xử lý trường hợp refresh đồng thời.

## 2. Kho bảo mật của hệ điều hành cung cấp gì?

Kho bảo mật của hệ điều hành giúp giới hạn việc đọc secret và bảo vệ khóa mật mã bằng cơ chế kiểm soát truy cập của nền tảng. Tùy thiết bị, khóa có thể được bảo vệ bởi phần cứng như Secure Enclave, Trusted Execution Environment (TEE) hoặc StrongBox.

| Khả năng | iOS Keychain | Android Keystore |
|---|---|---|
| Lưu secret/token | Có thể lưu trực tiếp item như refresh token. | Chủ yếu quản lý khóa mật mã; token thường được mã hóa rồi lưu ở app-private storage. |
| Bảo vệ khóa | Có thể kết hợp Secure Enclave cho loại khóa và thao tác được hỗ trợ. | Khóa có thể được bảo vệ bởi TEE hoặc StrongBox nếu thiết bị hỗ trợ. |
| Kiểm soát truy cập | Accessibility class và access control, có thể yêu cầu thiết bị mở khóa hoặc xác thực người dùng. | Key authorization có thể ràng buộc thao tác bằng trạng thái thiết bị, xác thực người dùng hoặc biometric. |
| Gắn với thiết bị | Có lựa chọn ThisDeviceOnly để ngăn item được migrate qua backup/restore. | Khóa Keystore thường không xuất được; sau restore trên thiết bị khác, ciphertext cũ có thể không giải mã được. |
| Giới hạn | Không phải mọi item đều nằm trong Secure Enclave; chính sách backup và đồng bộ phải chọn rõ. | Keystore không phải kho lưu token tổng quát; phần mềm trên thiết bị đã bị chiếm quyền vẫn có thể yêu cầu ứng dụng dùng khóa theo quyền được cấp. |

Không nên nói chung rằng “token nằm trong phần cứng”. Trên iOS, Keychain có thể lưu token nhưng không phải mọi Keychain item đều được lưu trong Secure Enclave. Trên Android, Keystore bảo vệ khóa; ứng dụng thường dùng khóa đó để mã hóa token trước khi ghi ciphertext vào file hoặc database riêng.

## 3. Lưu credential trên iOS bằng Keychain

Keychain là dịch vụ của hệ điều hành để lưu các item nhạy cảm như password, token và khóa. Ứng dụng có thể gắn item với service/account, chọn accessibility class và cấu hình access control.

Các quyết định quan trọng:

- **Accessibility:** xác định khi nào item có thể được truy cập, ví dụ chỉ khi thiết bị đang mở khóa.
- **ThisDeviceOnly:** dùng khi credential không được phép migrate sang thiết bị khác qua backup/restore.
- **User presence/biometric:** có thể yêu cầu xác thực người dùng trước khi đọc hoặc sử dụng item, tùy nhu cầu và khả năng khôi phục.
- **Access group:** chỉ chia sẻ item giữa các ứng dụng thuộc cùng nhóm đã được cấu hình và tin cậy; không mở rộng chia sẻ chỉ để tiện triển khai.
- **Synchronizable:** chỉ bật đồng bộ qua hệ sinh thái thiết bị khi chính sách bảo mật và nhu cầu sản phẩm cho phép.

Ví dụ lựa chọn ở mức thiết kế:

| Nhu cầu | Hướng cấu hình |
|---|---|
| Refresh token chỉ dùng trên thiết bị hiện tại | Keychain item với thuộc tính device-only và chỉ truy cập khi thiết bị đã mở khóa. |
| Tác vụ nền cần truy cập sau lần mở khóa đầu tiên | Chọn accessibility class phù hợp với threat model; hiểu rằng thiết bị có thể đang ở trạng thái khóa. |
| Thao tác nhạy cảm yêu cầu người dùng hiện diện | Gắn access control với user presence hoặc biometric theo policy. |
| Nhiều ứng dụng cần dùng chung credential | Chỉ dùng Keychain access group đã được giới hạn rõ và đánh giá tác động khi một app bị xâm nhập. |

Không nên chọn mức truy cập rộng nhất chỉ để tránh lỗi “item unavailable”. Nếu item chỉ cần khi ứng dụng đang mở và thiết bị đã mở khóa, hãy chọn mức truy cập tương ứng. Nếu ứng dụng cần hoạt động nền, hãy cân nhắc credential riêng có phạm vi và thời hạn phù hợp thay vì mở quyền cho mọi trạng thái.

### Biometric trên iOS

Access control có thể gắn với biometric hiện tại hoặc yêu cầu user presence. Ví dụ, lựa chọn tương đương biometry-current-set có thể làm item không còn truy cập được khi tập sinh trắc học được đăng ký trên thiết bị thay đổi. Điều này hữu ích với credential nhạy cảm, nhưng cần có luồng phục hồi yêu cầu đăng nhập lại.

Biometric chỉ là cơ chế mở quyền truy cập cục bộ vào item hoặc khóa. Nó không thay thế OAuth authentication, không chứng minh cho API rằng người dùng vừa đồng ý hành động và không biến ứng dụng native thành confidential client.

## 4. Lưu credential trên Android bằng Keystore

Android Keystore cung cấp nơi tạo và sử dụng khóa mật mã với quyền truy cập được kiểm soát. Khóa có thể được giữ trong phần cứng bảo vệ nếu thiết bị hỗ trợ. Ứng dụng thường không đọc được raw key material; thay vào đó, ứng dụng yêu cầu Keystore thực hiện thao tác mã hóa/giải mã hoặc ký.

Một mô hình lưu refresh token phổ biến:

1. Tạo khóa mã hóa đối xứng trong Android Keystore.
2. Nếu có yêu cầu, cấu hình khóa chỉ sử dụng sau khi thiết bị được mở khóa hoặc người dùng xác thực.
3. Mã hóa refresh token bằng khóa đó.
4. Lưu ciphertext và metadata tối thiểu vào app-private storage.
5. Khi cần refresh, lấy ciphertext và yêu cầu Keystore giải mã.
6. Không ghi plaintext token hoặc raw key ra file/log.

Sơ đồ:

~~~text
Refresh token
     |
     v
Android Keystore key
     |
     v
Encrypt token
     |
     v
Ciphertext in app-private storage
     |
     v
Decrypt through Keystore when needed
~~~

StrongBox có thể cung cấp mức bảo vệ phần cứng cao hơn trên thiết bị hỗ trợ, nhưng không phải thiết bị nào cũng có. Ứng dụng cần xác định mức bảo vệ thực tế và xử lý trường hợp StrongBox không khả dụng. Không được tự động hạ cấp sang lưu plaintext khi không có phần cứng; có thể dùng Keystore/TEE theo policy hoặc yêu cầu đăng nhập lại.

Keystore bảo vệ khóa và thao tác mật mã, nhưng không ngăn hoàn toàn malware hoặc tiến trình đã chiếm quyền ứng dụng yêu cầu giải mã trong lúc ứng dụng đang chạy và có đủ điều kiện truy cập. App sandbox, kiểm soát thiết bị, bảo vệ bộ nhớ và giảm thời gian token tồn tại trong plaintext vẫn cần thiết.

## 5. Không lưu token như dữ liệu ứng dụng thông thường

Các vị trí sau không phù hợp để lưu refresh token hoặc private key ở dạng plaintext:

- Shared preferences hoặc user defaults thông thường.
- File JSON, SQLite hoặc database không mã hóa.
- Cache, thư mục download hoặc thư mục dùng chung.
- Clipboard, notification, analytics event hoặc crash report.
- Log debug, network trace hoặc ảnh chụp màn hình.
- Source code, file cấu hình, biến build hoặc binary phân phối.

Trên Android, app-private storage giúp cô lập dữ liệu giữa các ứng dụng nhưng không tự mã hóa mọi dữ liệu. Trên iOS, sandbox cũng không thay thế Keychain cho secret. Nếu cần lưu dữ liệu token đã mã hóa, ciphertext phải được bảo vệ bằng khóa nằm trong kho bảo mật của hệ điều hành.

Không tự xây dựng thuật toán mã hóa. Dùng primitive và API mật mã chuẩn của nền tảng, với chế độ authenticated encryption phù hợp như AES-GCM hoặc ChaCha20-Poly1305 khi được hỗ trợ. Nonce/IV phải được tạo đúng cách và không tái sử dụng với cùng khóa theo yêu cầu của thuật toán.

## 6. Thiết kế danh tính và namespace của item

Ứng dụng có thể hỗ trợ nhiều tài khoản, nhiều issuer hoặc nhiều môi trường. Không lưu tất cả token dưới một key chung như refresh_token, vì thao tác đăng xuất hoặc thay tài khoản có thể xóa nhầm hoặc dùng nhầm credential.

Nên định danh item theo tổ hợp đã được kiểm tra:

~~~text
credential_key = (
    issuer,
    client_id,
    subject_or_account_id,
    environment
)
~~~

Không dùng email làm định danh duy nhất nếu email có thể đổi hoặc không duy nhất giữa các issuer. Dùng issuer cùng subject theo OIDC và client registration tương ứng. Không đưa token hoặc secret vào tên item.

Metadata nên tối thiểu, ví dụ token version, thời điểm cập nhật, issuer ID và account reference. Không cần lưu toàn bộ ID token chỉ để tra cứu tài khoản nếu có thể lưu subject đã xác minh và dữ liệu hiển thị cần thiết.

Khi người dùng chuyển tài khoản:

1. Chọn đúng namespace credential của tài khoản hiện tại.
2. Không dùng refresh token của tài khoản khác để lấy token.
3. Cập nhật session/UI theo subject mới sau khi xác minh.
4. Khi xóa tài khoản khỏi thiết bị, xóa đúng các item thuộc issuer/client/subject đó.

## 7. Quy trình refresh token an toàn

Ứng dụng native thường sử dụng Authorization Code Flow với PKCE qua external user-agent để đăng nhập. Sau khi nhận token, ứng dụng lưu refresh token trong kho bảo mật. Khi access token hết hạn hoặc sắp hết hạn, ứng dụng dùng refresh token để lấy access token mới.

Quy trình an toàn:

1. Lấy refresh token từ Keychain hoặc giải mã bằng khóa Android Keystore.
2. Gửi token đến token endpoint đã cấu hình qua TLS.
3. Không gửi token đến API hoặc host không thuộc issuer/resource dự kiến.
4. Nếu AS hỗ trợ rotation, nhận refresh token mới và ghi bền vững token mới trước khi xóa/ghi đè bản cũ theo hợp đồng của provider.
5. Cập nhật access token trong bộ nhớ và chỉ giữ thời gian cần thiết.
6. Nếu nhận invalid_grant hoặc dấu hiệu reuse, xóa credential cục bộ và yêu cầu đăng nhập lại theo chính sách.
7. Tránh nhiều tác vụ refresh cùng lúc cho một token family; đồng bộ thao tác để không dùng lại refresh token cũ.

Khi lưu token mới, cần xử lý crash hoặc mất điện giữa bước nhận token và bước ghi Keychain/Keystore-backed storage. Thiết kế phải tránh trạng thái ứng dụng tiếp tục dùng token cũ đã bị rotation vô hiệu hóa. Có thể dùng thao tác cập nhật nguyên tử hoặc trạng thái giao dịch để biết credential nào còn hợp lệ.

Không giả định mọi Authorization Server đều hỗ trợ cùng một chính sách refresh token. Client phải tuân theo chính sách phát hành, rotation, reuse detection, expiry và revocation của AS.

## 8. Access token trong bộ nhớ và lưu offline

Access token là bearer credential; ai lấy được token có thể sử dụng token trong phạm vi quyền và thời hạn của nó. Khi có thể, chỉ giữ access token trong bộ nhớ khi ứng dụng đang hoạt động và loại bỏ khi hết hạn hoặc logout.

Nếu sản phẩm cần khôi phục trạng thái sau khi ứng dụng đóng hoặc hỗ trợ một tác vụ offline, cân nhắc:

- Có thật sự cần persist access token hay có thể lấy lại bằng refresh token?
- Nếu cần persist, ciphertext có được mã hóa bằng khóa được bảo vệ trong OS store không?
- TTL và scope của access token có đủ hẹp không?
- Có xóa token khi đổi tài khoản, logout hoặc thiết bị bị thu hồi không?
- Có tránh đưa token vào backup, log và telemetry không?

Không lưu access token trong shared preferences hoặc file chỉ vì nó có thời hạn ngắn. Token ngắn hạn vẫn có thể bị sử dụng ngay trong thời gian còn hiệu lực.

## 9. Backup, restore và chuyển thiết bị

Backup có thể sao chép dữ liệu ứng dụng sang thiết bị khác. Nếu ciphertext được backup nhưng khóa giải mã gắn với thiết bị cũ không được migrate, ứng dụng sẽ không thể giải mã token sau restore. Ngược lại, nếu credential được đồng bộ hoặc backup không đúng cách, token có thể xuất hiện trên thiết bị ngoài dự kiến.

Chính sách nên xác định:

| Tình huống | Hành vi đề xuất |
|---|---|
| Khôi phục app trên cùng thiết bị | Chỉ khôi phục credential nếu policy backup và OS store cho phép an toàn. |
| Chuyển sang thiết bị mới | Yêu cầu đăng nhập lại hoặc dùng cơ chế reauthorization/device enrollment. |
| Backup ciphertext nhưng không có key | Loại trừ ciphertext khỏi backup hoặc xử lý như credential không thể khôi phục. |
| Thiết bị cũ bị mất | Thu hồi grant/session/device credential từ hệ thống quản trị nếu có. |
| Cài lại ứng dụng | Xác định rõ item có còn trong OS store hay không; không giả định trạng thái cài đặt quyết định toàn bộ vòng đời Keychain. |

Trên iOS, thuộc tính Keychain ThisDeviceOnly giúp ngăn item migrate qua backup/restore sang thiết bị khác. Trên Android, khóa Keystore thường gắn với thiết bị và không được export; dữ liệu ciphertext được restore mà không có khóa tương ứng phải được xem là không sử dụng được. Ứng dụng cần có luồng xóa dữ liệu hỏng và đăng nhập lại.

Không dùng backup không mã hóa để khôi phục refresh token. Không tự động coi thiết bị mới là đáng tin chỉ vì dữ liệu app đã được restore.

## 10. Biometric và xác thực thiết bị

Biometric hoặc PIN thiết bị có thể bảo vệ thao tác đọc secret hoặc sử dụng khóa. Cần xác định hành động nào yêu cầu user presence:

- Mở ứng dụng.
- Lấy refresh token.
- Thực hiện một thao tác nhạy cảm.
- Giải mã dữ liệu cục bộ.

Yêu cầu biometric mỗi lần refresh có thể làm trải nghiệm khó dùng, trong khi không yêu cầu user presence có thể phù hợp với tác vụ nền ít rủi ro. Hãy chọn theo threat model và chính sách của sản phẩm.

Biometric không nên được dùng như một bước thay thế hoàn toàn xác thực với OP. Thiết bị có thể cho phép PIN fallback, biometric enrollment có thể thay đổi và hệ điều hành có thể vô hiệu hóa key sau thay đổi bảo mật. Ứng dụng phải xử lý lỗi key invalidation bằng cách xóa credential không còn dùng được và yêu cầu người dùng xác thực lại.

Không lưu mẫu vân tay, khuôn mặt hoặc PIN người dùng trong ứng dụng. Dùng API xác thực của hệ điều hành và chỉ nhận kết quả/ủy quyền truy cập mà nền tảng cung cấp.

## 11. Thiết bị bị root hoặc jailbreak

Kho bảo mật của hệ điều hành tăng mức bảo vệ nhưng không thể bảo đảm an toàn tuyệt đối khi thiết bị bị root/jailbreak, boot chain bị xâm phạm hoặc ứng dụng chạy trong môi trường có instrumentation độc hại.

Kẻ tấn công có thể:

- Hook API của ứng dụng để lấy token sau khi giải mã.
- Đọc bộ nhớ tiến trình khi token đang ở dạng plaintext.
- Gọi API hệ điều hành thay mặt ứng dụng nếu đã kiểm soát execution context.
- Sửa ứng dụng hoặc luồng xác minh để bỏ qua kiểm tra cục bộ.
- Quan sát request trước khi token được gửi qua TLS nếu kiểm soát endpoint hoặc runtime.

Các lớp giảm thiểu:

- Giữ access token trong bộ nhớ thời gian ngắn và giới hạn scope/audience.
- Dùng refresh token rotation và reuse detection nếu AS hỗ trợ.
- Có thể dùng sender-constrained token hoặc proof-of-possession khi hệ sinh thái hỗ trợ và threat model yêu cầu.
- Dùng device/app attestation như một tín hiệu rủi ro bổ sung, không coi nó là bằng chứng tuyệt đối.
- Phát hiện bất thường và cho phép quản trị viên thu hồi phiên/thiết bị.
- Yêu cầu xác thực lại hoặc step-up cho thao tác nhạy cảm.

Không nên tự động khóa mọi thiết bị chỉ vì một tín hiệu root/jailbreak không chắc chắn. Quyết định cần cân nhắc false positive, chính sách tổ chức và mức độ rủi ro. Attestation không thay thế xác minh access token tại Resource Server.

## 12. Logout và xóa credential cục bộ

Logout trên thiết bị cần xử lý cả trạng thái ứng dụng và credential đã lưu:

1. Chuyển ứng dụng sang trạng thái signed-out và chặn request mới dùng token cũ.
2. Xóa access token khỏi bộ nhớ và cache.
3. Gửi yêu cầu revoke refresh token/grant đến AS nếu có thể và theo policy.
4. Xóa refresh token khỏi Keychain hoặc xóa ciphertext/khóa liên quan trên Android.
5. Xóa dữ liệu nhạy cảm trong cache và database cục bộ theo chính sách.
6. Kết thúc phiên cục bộ và cập nhật UI.
7. Nếu revoke endpoint không khả dụng, vẫn xóa credential cục bộ và ghi nhận trạng thái để xử lý lại nếu policy yêu cầu.

Xóa token khỏi thiết bị không đồng nghĩa token đã bị thu hồi ở AS. Nếu token đã bị sao chép, kẻ tấn công vẫn có thể sử dụng nó cho đến khi token hết hạn hoặc RS/AS chặn được. Vì vậy, logout cần kết hợp revocation khi có thể.

Nếu người dùng chỉ xóa một tài khoản trong ứng dụng có nhiều tài khoản, chỉ xóa credential thuộc issuer/client/subject tương ứng. Không xóa toàn bộ Keychain hoặc mọi khóa Keystore dùng cho tài khoản khác.

## 13. Mã hóa dữ liệu cục bộ và quản lý khóa

Nếu ứng dụng phải persist dữ liệu nhạy cảm ngoài kho token, hãy dùng khóa dữ liệu được bảo vệ bởi OS store:

~~~text
Plaintext sensitive data
        |
        v
Authenticated encryption (AEAD)
        |
        +---- Key protected by Keychain/Keystore
        |
        v
Ciphertext in app-private database
~~~

Nguyên tắc:

- Dùng thư viện mật mã chuẩn và chế độ authenticated encryption.
- Mỗi bản ghi hoặc nhóm dữ liệu có nonce/IV đúng quy tắc của thuật toán.
- Gắn associated data với account, issuer hoặc record type nếu phù hợp để chống tráo ciphertext giữa ngữ cảnh.
- Có version cho định dạng ciphertext và quy trình đổi khóa.
- Không ghi khóa hoặc plaintext vào log.
- Khi xóa tài khoản, xóa khóa hoặc material liên quan để ciphertext không thể giải mã theo thiết kế.
- Không dùng một khóa duy nhất cho mọi mục đích nếu việc tách khóa giúp giảm phạm vi ảnh hưởng.

Key deletion/crypto-erasure chỉ có ý nghĩa nếu không còn bản sao khóa hoặc plaintext ở nơi khác. Cần kiểm soát backup, crash dump và bản sao dữ liệu trước khi tuyên bố dữ liệu đã bị xóa không thể khôi phục.

## 14. Ví dụ kiến trúc lưu refresh token

Một ứng dụng di động dùng Authorization Code Flow với PKCE và external user-agent. Sau khi callback hợp lệ, ứng dụng nhận access token và refresh token:

~~~text
Authorization Code + PKCE
          |
          v
       Token set
          |
          +---- Access token --> memory cache (short-lived)
          |
          +---- Refresh token
                    |
           +--------+---------+
           |                  |
        iOS app            Android app
           |                  |
        Keychain         Encrypt with
           |             Keystore key
           |                  |
      Secure item       Ciphertext in
                        app-private storage
~~~

Khi cần gọi API, ứng dụng lấy access token còn hạn từ bộ nhớ. Nếu token hết hạn, ứng dụng sử dụng refresh token qua token endpoint. Nếu refresh token bị thu hồi, rotation bị phát hiện reuse hoặc key không còn truy cập được, ứng dụng xóa credential lỗi và yêu cầu người dùng đăng nhập lại.

Ứng dụng không nhúng client secret. PKCE bảo vệ authorization code trong luồng native login; OS secure storage bảo vệ token sau khi cấp. Hai cơ chế giải quyết hai giai đoạn khác nhau và cần được dùng cùng nhau.

## 15. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Lưu refresh token trong preferences/file plaintext | Token có thể bị trích xuất qua backup, malware hoặc truy cập dữ liệu. | Keychain hoặc mã hóa bằng khóa Keystore. |
| Nghĩ Android Keystore là nơi lưu token trực tiếp | Thiết kế lưu trữ sai; token có thể vẫn nằm plaintext ở file. | Dùng Keystore bảo vệ khóa và mã hóa token trước khi persist. |
| Nghĩ mọi Keychain item nằm trong Secure Enclave | Đánh giá sai mức bảo vệ phần cứng. | Phân biệt Keychain storage với Secure Enclave key operations. |
| Lưu client secret trong binary mobile | Secret có thể bị trích xuất từ ứng dụng phân phối. | Native app là public client; dùng Authorization Code + PKCE. |
| Lưu access token quá lâu | Tăng thời gian sử dụng nếu token bị lộ. | Giữ trong memory và dùng refresh token để lấy token mới. |
| Không xử lý refresh rotation | Có thể dùng lại token cũ và kích hoạt reuse detection. | Đồng bộ refresh, lưu token mới đúng thứ tự và xử lý invalid_grant. |
| Backup ciphertext nhưng không có key | Ứng dụng không thể giải mã sau restore. | Loại trừ dữ liệu hoặc yêu cầu đăng nhập lại có kiểm soát. |
| Dùng một key chung cho mọi tài khoản | Xóa hoặc compromise một tài khoản ảnh hưởng các tài khoản khác. | Namespace credential và key theo issuer/account/client khi phù hợp. |
| Tin biometric là xác thực OAuth | API không có bằng chứng về phiên hoặc quyền từ OP. | Dùng biometric để mở local key; vẫn xác minh OAuth/OIDC token. |
| Chỉ xóa token cục bộ khi logout | Token đã sao chép có thể tiếp tục hoạt động. | Gọi revocation và áp dụng server-side token/session controls. |
| Bỏ qua root/jailbreak và runtime compromise | Token có thể bị lấy khi ứng dụng giải mã hoặc sử dụng. | Giảm thời gian plaintext, giới hạn token và giám sát rủi ro. |
| Ghi token vào analytics/crash log | Credential bị sao chép sang hệ thống quan sát. | Redact header/body và kiểm thử log pipeline. |

## 16. Checklist bảo vệ credential trên mobile

Trước khi phát hành ứng dụng, xác nhận:

- Ứng dụng native dùng Authorization Code Flow với PKCE qua external user-agent; không nhúng client secret.
- Refresh token được lưu trong Keychain hoặc được mã hóa bằng khóa do Android Keystore bảo vệ.
- Access token chỉ được persist khi có lý do rõ ràng; ưu tiên giữ trong bộ nhớ.
- Token được namespace theo issuer, client và subject/account.
- Cookie, token và khóa không xuất hiện trong log, analytics, clipboard hoặc crash report.
- iOS Keychain accessibility và device-only policy phù hợp với nhu cầu online/background.
- Android Keystore key có policy truy cập và mức bảo vệ phần cứng phù hợp; có xử lý khi StrongBox không có.
- Backup/restore và chuyển thiết bị có hành vi rõ; ciphertext không thể giải mã không làm ứng dụng rơi vào trạng thái lỗi vô hạn.
- Biometric chỉ mở quyền truy cập local secret/key, không thay thế xác thực OP.
- Refresh token rotation và reuse detection được xử lý đồng bộ.
- Logout xóa credential cục bộ và yêu cầu revocation ở AS theo policy.
- Khi thiết bị mất hoặc tài khoản bị disable, có đường thu hồi phiên/grant từ phía server.
- Có kiểm thử root/jailbreak, instrumentation, backup, app reinstall và nhiều tài khoản.

## 17. Nguyên tắc cần ghi nhớ

1. Refresh token là credential dài hạn; bảo vệ nó trong kho bảo mật của hệ điều hành.
2. iOS Keychain có thể lưu secret trực tiếp; Android Keystore chủ yếu bảo vệ khóa dùng để mã hóa token.
3. Secure Enclave, TEE và StrongBox có thể tăng bảo vệ khóa nhưng không bảo đảm mọi dữ liệu hoặc mọi thao tác của ứng dụng đều nằm trong phần cứng.
4. Access token thường nên ở bộ nhớ và có thời hạn ngắn; chỉ persist khi có yêu cầu cụ thể.
5. Native mobile app là public client; không nhúng client secret vào binary.
6. Namespace credential theo issuer, client và subject để tránh dùng nhầm hoặc xóa nhầm tài khoản.
7. Backup/migration phải tính đến khóa gắn với thiết bị; khi không thể giải mã an toàn, yêu cầu đăng nhập lại.
8. Biometric bảo vệ truy cập cục bộ vào secret/key, không thay thế xác thực và authorization OAuth/OIDC.
9. Logout cần xóa credential cục bộ và revoke token/grant ở AS khi có thể.
10. Thiết bị root/jailbreak có thể lấy token lúc plaintext; secure storage giảm rủi ro chứ không loại bỏ mọi nguy cơ.

Kho bảo mật của hệ điều hành là nền tảng để bảo vệ credential trên thiết bị di động, nhưng chỉ hiệu quả khi ứng dụng chọn đúng loại dữ liệu cần lưu, giới hạn thời điểm truy cập và quản lý vòng đời token. Hãy giữ refresh token trong Keychain hoặc bảo vệ nó bằng khóa Keystore, giảm thời gian access token tồn tại trong bộ nhớ và phối hợp logout/revocation với Authorization Server để credential bị mất không tiếp tục cấp quyền.
