# Rotate secret liên quan

Khi xảy ra sự cố credential, việc thay một secret có thể chặn kẻ tấn công tiếp tục sử dụng quyền truy cập đã lấy được. Tuy nhiên, hệ thống xác thực thường có nhiều loại bí mật cùng tham gia vào một luồng: pepper dùng với password hash, khóa ký token, khóa mã hóa dữ liệu, mật khẩu tài khoản dịch vụ, API key và thông tin đăng nhập của nhà cung cấp định danh. Mỗi loại có cách thay thế và phạm vi ảnh hưởng khác nhau.

Một đợt rotation hiệu quả cần xác định secret nào đã bị lộ, những dịch vụ nào đang dùng nó, cách đưa giá trị mới vào hệ thống, thời điểm thu hồi giá trị cũ và cách kiểm chứng sau thay đổi. Nếu chỉ tạo secret mới mà không vô hiệu hóa phiên, token hoặc bản sao cũ, quyền truy cập của kẻ tấn công vẫn có thể tồn tại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt password hash, salt, pepper, khóa mã hóa, khóa ký và credential của dịch vụ.
- Xác định secret nào cần rotate trong một sự cố credential và đánh giá tác động của việc lộ secret.
- Lập kế hoạch thay thế secret có phiên bản, triển khai giá trị mới và thu hồi giá trị cũ.
- Xử lý riêng việc xoay pepper, khóa mã hóa, khóa ký token, database credential và API key.
- Vô hiệu hóa session, refresh token và reset token có nguy cơ bị chiếm dụng.
- Kiểm tra việc rotation đã hoàn tất ở mọi consumer, môi trường, replica và bản sao lưu có liên quan.

## Phân biệt các loại dữ liệu xác thực

Trước khi rotate, cần xác định chính xác thứ gì đang bị lộ. Từ “credential” thường được dùng chung cho nhiều loại dữ liệu, nhưng cách xử lý chúng không giống nhau.

| Thành phần | Vai trò | Khi bị lộ cần làm gì? |
|---|---|---|
| Mật khẩu người dùng | Bí mật người dùng dùng để chứng minh danh tính | Yêu cầu đổi mật khẩu hoặc reset theo phạm vi và mức độ ảnh hưởng |
| Password hash | Giá trị xác minh một chiều được lưu trong cơ sở dữ liệu | Bảo vệ bản sao, đánh giá nguy cơ dò đoán ngoại tuyến; nâng cấp hash khi có mật khẩu rõ hoặc khi người dùng đặt lại |
| Salt | Giá trị ngẫu nhiên riêng cho từng password hash | Không cần giữ bí mật hoặc rotate như secret; tạo salt mới khi tạo hash mới |
| Pepper | Bí mật dùng bổ sung cho password hashing | Rotate khóa pepper; đánh giá việc reset mật khẩu vì hash cũ không thể chuyển sang pepper mới nếu không có mật khẩu gốc |
| Session cookie hoặc access token | Bằng chứng phiên đăng nhập đã được cấp | Thu hồi session/token hoặc đổi khóa ký tùy loại token |
| Refresh token | Bí mật dùng cấp access token mới | Revoke token và token family liên quan; yêu cầu xác thực lại khi cần |
| Reset token, recovery code | Bí mật cho phép khôi phục hoặc thay đổi thông tin xác thực | Vô hiệu hóa token/code có thể bị lộ và phát hành lại qua kênh đã xác minh |
| Khóa ký | Tạo hoặc xác minh chữ ký token, assertion hoặc thông điệp | Thay khóa, cập nhật verifier và xử lý chữ ký được tạo bằng khóa cũ |
| Khóa mã hóa | Bảo vệ dữ liệu có thể giải mã | Thay khóa và re-encrypt dữ liệu hoặc rewrap khóa dữ liệu tùy kiến trúc |
| Database/service credential | Cho phép ứng dụng truy cập hệ thống khác | Cấp credential mới, chuyển consumer, xác minh rồi thu hồi credential cũ |
| API key/OAuth client secret | Cho phép ứng dụng gọi API hoặc nhận token | Tạo key/secret mới, cập nhật client, kiểm tra lưu lượng và revoke giá trị cũ |
| Private key chứng thư | Xác thực máy chủ hoặc workload | Cấp chứng thư mới, triển khai chuỗi tin cậy và thu hồi chứng thư cũ theo khả năng của hệ thống |

Password hash không phải mật khẩu có thể giải mã. Việc có hash không đồng nghĩa kẻ tấn công đã biết mật khẩu, nhưng hash bị đánh cắp có thể được dùng để thử đoán ngoại tuyến. Nếu kẻ tấn công có cả hash lẫn pepper, lợi ích bảo vệ bổ sung của pepper đã mất đối với bản sao dữ liệu đó.

## Password hash, salt và pepper: điều gì có thể rotate?

### Password hash không thể được rotate như một khóa

Password hashing là phép biến đổi một chiều. Khi chỉ có hash cũ, ứng dụng không thể tính ra hash mới bằng cách thay salt, đổi thuật toán hoặc dùng pepper mới. Ứng dụng cần mật khẩu gốc để tạo hash mới.

Có hai thời điểm hợp lệ để nâng cấp password hash:

- Khi người dùng đăng nhập thành công: ứng dụng xác minh mật khẩu với hash cũ, sau đó tạo hash mới theo thuật toán và profile hiện tại bằng salt ngẫu nhiên mới.
- Khi người dùng đặt lại mật khẩu: ứng dụng tạo hash mới từ mật khẩu mới và salt mới.

Nếu không có mật khẩu gốc, không thể chuyển đổi an toàn hash cũ sang một hash mới chỉ từ dữ liệu đã lưu.

### Salt không phải secret

Salt là giá trị ngẫu nhiên, duy nhất cho từng bản ghi password hash. Salt được lưu cùng hash để ngăn các tài khoản có cùng mật khẩu tạo ra cùng một kết quả và làm giảm hiệu quả của bảng tra cứu có sẵn.

Salt không cần rotate vì bị lộ. Khi tạo password hash mới, thư viện KDF sẽ sinh salt mới hoặc nhận salt ngẫu nhiên do ứng dụng cung cấp theo API của thư viện. Không dùng một salt chung cho toàn hệ thống và không dùng salt thay cho pepper.

### Pepper là secret và có thể cần rotate

Pepper là bí mật dùng kết hợp với KDF. Khác với salt, pepper phải được lưu riêng khỏi cơ sở dữ liệu password hash, chẳng hạn trong secret manager, KMS hoặc HSM. Một triển khai có thể dùng pepper trước KDF hoặc dùng phép HMAC sau KDF; cách triển khai cần được thiết kế và kiểm thử nhất quán.

Khi pepper bị lộ, cần đánh giá liệu kẻ tấn công có thể kết hợp pepper với bản sao hash đã lấy hay không. Nếu có cả hai, họ có thể thử đoán ngoại tuyến theo đúng quy trình xác minh. Rotate pepper ngăn hệ thống tiếp tục dùng secret cũ, nhưng không thể làm mất bản sao hash và pepper mà kẻ tấn công đã lấy.

Vì vậy, rotation pepper thường đi cùng đánh giá phạm vi reset mật khẩu. Đối với tài khoản có hash bị lộ cùng pepper, yêu cầu đặt lại mật khẩu là cách tạo một verifier mới mà kẻ tấn công chưa có. Nếu chỉ pepper bị lộ nhưng không có bằng chứng cơ sở dữ liệu hash bị truy cập, nhóm ứng phó vẫn cần đánh giá quyền truy cập và log để quyết định mức độ reset.

### Thiết kế pepper có phiên bản

Để hỗ trợ chuyển đổi có kiểm soát, bản ghi hash có thể lưu mã phiên bản pepper, ví dụ **pepper_v3**. Mã này chỉ là định danh, không chứa giá trị secret.

Ví dụ về metadata minh họa:

~~~json
{
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=1$...",
  "pepper_id": "pepper_v3"
}
~~~

Ứng dụng đọc **pepper_id** để lấy đúng phiên bản secret từ kho quản lý khóa. Không ghi giá trị pepper vào database, log, metric, mã nguồn hoặc file cấu hình được commit.

Khi người dùng đăng nhập thành công bằng pepper cũ, ứng dụng có thể tạo lại hash với pepper hiện hành và salt mới, sau đó cập nhật bản ghi. Cần dùng cập nhật có điều kiện hoặc kiểm soát phiên bản bản ghi để tránh một lần đăng nhập đồng thời ghi đè kết quả mới hơn.

Pseudo-code minh họa:

~~~text
login(account, password):
    record = load_password_record(account)
    old_pepper = secret_manager.get(record.pepper_id)

    if not verify(password, record.password_hash, old_pepper):
        return generic_authentication_failure

    if record.pepper_id != current_pepper_id
       or needs_rehash(record.password_hash):
        new_hash = hash_password(
            password,
            current_kdf_profile,
            secret_manager.get(current_pepper_id),
            fresh_random_salt
        )
        compare_and_swap_password_record(
            account,
            expected_version = record.version,
            new_hash,
            current_pepper_id
        )

    return continue_authentication
~~~

Đây là mô hình logic; cách truyền pepper vào KDF phụ thuộc thiết kế và thư viện thực tế. Không tự ghép chuỗi password, salt và pepper theo một định dạng tùy tiện. Dùng một cấu trúc đã được thiết kế, thư viện được duy trì và kiểm thử tương thích giữa các phiên bản.

Giữ pepper cũ trong secret manager chỉ trong khoảng chuyển tiếp cần thiết. Nếu pepper đã bị xâm phạm, việc giữ khả năng xác minh bằng khóa cũ cần được cân nhắc với nguy cơ tiếp tục chấp nhận verifier có thể bị dò đoán. Với mức độ sự cố nghiêm trọng, có thể cần vô hiệu hóa ngay profile cũ và buộc reset mật khẩu cho cohort bị ảnh hưởng thay vì chờ migration dần qua các lần đăng nhập.

## Xác định phạm vi rotation trong sự cố

Không nên bắt đầu bằng việc thay mọi secret cùng lúc khi chưa hiểu luồng phụ thuộc. Trước tiên hãy lập bản đồ secret, consumer và quyền mà secret đó cấp.

Một inventory nên có các trường:

| Trường | Nội dung cần ghi |
|---|---|
| Secret ID | Tên định danh không chứa giá trị secret |
| Loại | Pepper, signing key, DB password, API key, encryption key... |
| Owner | Nhóm chịu trách nhiệm phê duyệt và vận hành |
| Consumer | Dịch vụ, job, worker, ứng dụng hoặc môi trường đang sử dụng |
| Vị trí quản lý | Secret manager, KMS, HSM hoặc hệ thống cấp credential |
| Phiên bản hiện tại | Key ID hoặc version ID |
| Thời điểm phát hiện | Thời điểm nghi ngờ hoặc xác nhận bị lộ |
| Quyền được cấp | Database role, API scope, khả năng ký token hoặc giải mã |
| Cách thu hồi | Revoke, disable, delete, denylist hoặc thay trust policy |
| Bằng chứng kiểm tra | Log, metric, test xác minh consumer và kết quả revoke |

Cần tìm cả consumer ít được chú ý: scheduled job, worker nền, ứng dụng di động, môi trường staging, disaster recovery, pipeline CI/CD, công cụ quản trị, bản triển khai cũ và kết nối từ đối tác. Một secret có thể đã được sao chép vào nhiều nơi ngoài dịch vụ chính.

### Đánh giá mức độ ưu tiên

Ưu tiên dựa trên khả năng kẻ tấn công sử dụng secret để duy trì hoặc mở rộng quyền truy cập.

| Mức ưu tiên | Tình huống | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Private signing key, session signing key hoặc credential quản trị đang bị sử dụng trái phép | Contain, thay khóa/credential và vô hiệu hóa token hoặc phiên có thể bị giả mạo |
| Cao | Pepper cùng database hash, database credential hoặc API key có quyền rộng bị lộ | Giới hạn truy cập, rotate, đánh giá reset mật khẩu và truy cập dữ liệu |
| Cao | Refresh token, reset token hoặc recovery code bị lộ | Revoke token family hoặc toàn bộ token thuộc phạm vi; xác minh lại danh tính |
| Theo phạm vi dữ liệu | Khóa mã hóa hoặc khóa backup bị lộ | Đánh giá dữ liệu đã bị truy cập, rotate và re-encrypt/rewrap theo thiết kế |
| Có kiểm soát | Secret trong môi trường thử nghiệm bị lộ nhưng không có quyền tới production | Rotate tại môi trường liên quan, xác minh không có đường liên thông sang production |

Bảng này hỗ trợ sắp xếp công việc; quyết định cuối cùng cần dựa vào bằng chứng, quyền thực tế và khả năng khai thác. Nếu có dấu hiệu truy cập trái phép đang diễn ra, containment có thể phải thực hiện ngay trong khi inventory tiếp tục được hoàn thiện.

## Quy trình rotation có kiểm soát

### 1. Bảo toàn bằng chứng và containment

Ghi nhận thời điểm phát hiện, nguồn phát hiện, secret ID hoặc version ID liên quan, hệ thống bị ảnh hưởng và các hành động đã thực hiện. Bảo toàn audit log, sự kiện truy cập secret manager, log xác thực và bằng chứng cần thiết theo quy trình ứng phó sự cố.

Không sao chép giá trị secret bị nghi lộ vào ticket, email, chat, báo cáo hoặc terminal history. Khi cần tham chiếu, dùng secret ID, key version, fingerprint được phê duyệt hoặc mã định danh sự cố.

Nếu kẻ tấn công vẫn đang dùng credential, containment có thể gồm chặn principal, thu hẹp quyền, tạm dừng consumer hoặc vô hiệu hóa token. Cân nhắc ảnh hưởng vận hành và bảo toàn bằng chứng trước khi xóa hoặc ghi đè dữ liệu điều tra.

### 2. Xác định owner và mọi consumer

Tìm nơi secret được cấp, đọc, cache và sử dụng. Kiểm tra cấu hình triển khai, secret manager audit log, workload identity, pipeline và quyền truy cập. Đối chiếu inventory với log truy cập để phát hiện consumer không được ghi nhận.

Nếu chưa biết một secret đang được dùng ở đâu, không thể khẳng định rotation đã hoàn tất. Hãy tìm consumer ẩn và kiểm tra các môi trường dự phòng trước khi thu hồi bản cũ, trừ khi nguy cơ đang hoạt động buộc phải revoke ngay.

### 3. Tạo secret mới trong hệ thống quản lý phù hợp

Sinh giá trị mới bằng KMS, HSM, secret manager hoặc nhà cung cấp credential. Dùng cơ chế sinh ngẫu nhiên và độ dài phù hợp với loại secret. Không tự đặt giá trị dễ đoán hoặc dùng chung một secret cho nhiều mục đích.

Gắn metadata cần thiết như owner, purpose, version, thời điểm tạo và chính sách hết hạn. Phân quyền đọc secret mới theo nguyên tắc quyền tối thiểu. Ghi nhận version ID để các consumer có thể chuyển đổi có kiểm soát.

### 4. Triển khai giá trị mới tới consumer

Cập nhật từng consumer theo kế hoạch rollout. Với hệ thống có nhiều instance, cần đảm bảo mọi instance nhận đúng version mới. Với ứng dụng dùng connection pool hoặc cache secret, xác định cách refresh và thời gian tối đa để giá trị mới có hiệu lực.

Một số loại secret hỗ trợ khoảng chuyển tiếp trong đó cả giá trị cũ và mới cùng được chấp nhận. Chỉ dùng cơ chế này khi có lý do tương thích rõ ràng, giới hạn thời gian và telemetry xác định được consumer nào vẫn dùng giá trị cũ. Nếu secret cũ bị xâm phạm nghiêm trọng, không kéo dài overlap chỉ để thuận tiện triển khai.

### 5. Kiểm tra luồng sử dụng secret mới

Xác minh consumer đã đọc đúng version, kết nối thành công và thực hiện được thao tác cần thiết. Kiểm tra cả đường chính lẫn job nền, replica, failover và tác vụ quản trị. Theo dõi lỗi xác thực, lỗi giải mã, lỗi ký/xác minh, kết nối database và tỷ lệ retry.

Một lần kiểm tra thành công từ một instance không chứng minh toàn bộ fleet đã chuyển đổi. Nên có báo cáo theo consumer hoặc deployment version để xác định phạm vi hoàn tất.

### 6. Thu hồi secret cũ

Sau khi xác nhận consumer đã chuyển đổi, revoke hoặc disable secret cũ tại nơi có thẩm quyền: secret manager, KMS, database, nhà cung cấp API, identity provider hoặc hệ thống chứng thư.

Nếu secret bị lộ và có nguy cơ bị lạm dụng, việc revoke có thể cần diễn ra ngay, trước khi rollout hoàn tất. Khi đó cần chấp nhận hoặc kiểm soát gián đoạn ngắn, triển khai credential mới khẩn cấp và xác minh từng consumer. Không giữ secret cũ hoạt động vô thời hạn chỉ vì còn một consumer chưa được tìm thấy.

### 7. Vô hiệu hóa quyền truy cập phát sinh từ secret cũ

Rotate secret không tự động thu hồi mọi thứ đã được tạo bằng secret đó. Cần xử lý các session, access token, refresh token, API token, signed URL, reset link, recovery code và credential tạm thời liên quan.

Ví dụ, thay mật khẩu database không xóa một bản sao dữ liệu đã bị truy cập trước đó. Thay khóa ký JWT cũng không tự động vô hiệu hóa mọi JWT cũ nếu verifier vẫn chấp nhận khóa cũ. Phải xác định cơ chế xác minh và chính sách revoke thực tế.

### 8. Theo dõi sau rotation và đóng sự cố

Theo dõi các lần thử sử dụng secret cũ, lỗi consumer, request bị từ chối, token cũ còn được chấp nhận, lỗi đăng nhập và các dấu hiệu truy cập bất thường. Giữ cảnh báo trong khoảng thời gian phù hợp với chu kỳ hoạt động của hệ thống.

Chỉ đóng phần rotation khi có bằng chứng secret mới hoạt động, secret cũ đã bị vô hiệu hóa và mọi quyền truy cập phát sinh đã được xử lý theo phạm vi sự cố.

## Cách rotate theo từng loại secret

### Pepper dùng cho password hashing

Một quy trình thường gồm:

1. Xác định thuật toán KDF, cách kết hợp pepper và định dạng hash đang được dùng.
2. Kiểm tra có lưu mã pepper version hoặc thông tin phiên bản tương đương trong bản ghi hay không.
3. Tạo pepper mới trong secret manager hoặc HSM, giới hạn quyền đọc cho dịch vụ xác thực.
4. Cập nhật ứng dụng để dùng pepper mới cho hash mới và hỗ trợ xác minh các bản ghi cũ trong khoảng chuyển tiếp được phê duyệt.
5. Khi người dùng xác minh thành công bằng pepper cũ, rehash với profile hiện tại, salt mới và pepper mới.
6. Theo dõi số bản ghi còn dùng pepper cũ, tốc độ migration và lỗi xác minh.
7. Khi hết thời hạn chuyển đổi, xử lý tài khoản chưa đăng nhập bằng chính sách reset hoặc vô hiệu hóa profile cũ.
8. Revoke pepper cũ khi không còn bản ghi hợp lệ cần nó và khi quyết định ứng phó cho phép.

Nếu pepper đã bị lộ cùng database hash, migration dần khi người dùng đăng nhập có thể không đủ. Kẻ tấn công có thể đã sao chép verifier và thử đoán ngoại tuyến trong lúc hệ thống chờ người dùng quay lại. Hãy đánh giá việc buộc reset mật khẩu cho tài khoản trong phạm vi ảnh hưởng, thông báo theo quy trình đã xác minh và thu hồi session nếu có nguy cơ chiếm đoạt tài khoản.

Không đổi salt của tất cả bản ghi rồi coi đó là rotation pepper. Salt không phải bí mật, và thay salt mà không có mật khẩu gốc không tạo ra hash tương đương an toàn.

### Database credential và tài khoản dịch vụ

Nếu ứng dụng dùng username/password để truy cập database, cách chuyển đổi an toàn thường là tạo principal mới hoặc credential mới trước:

1. Tạo principal mới với quyền tối thiểu tương đương nhu cầu thực tế.
2. Lưu password mới trong secret manager.
3. Triển khai cấu hình mới tới từng consumer.
4. Làm mới connection pool hoặc khởi động lại workload theo kế hoạch.
5. Kiểm tra truy vấn cần thiết, quyền truy cập và log xác thực.
6. Xác nhận không còn kết nối dùng principal cũ.
7. Disable hoặc revoke principal cũ.
8. Kiểm tra job nền, migration tool, backup agent và tác vụ vận hành.

Nếu database hỗ trợ nhiều principal, dùng principal mới giúp chuyển đổi rõ ràng hơn việc thay password tại chỗ trong khi các connection cũ còn tồn tại. Với hệ thống chỉ hỗ trợ thay password trên cùng tài khoản, cần biết thời điểm hiệu lực và cách làm mới toàn bộ connection pool để tránh một phần instance tiếp tục thất bại.

### API key và OAuth client secret

Tạo key hoặc client secret mới ở nhà cung cấp, cập nhật consumer và kiểm tra scope. Nếu nhà cung cấp cho phép hai key cùng hoạt động trong một khoảng ngắn, dùng khoảng đó để triển khai dần rồi revoke key cũ đúng hạn.

Kiểm tra cả ứng dụng mobile, tích hợp đối tác, webhook, scheduled job và môi trường staging. Nếu API key có quyền rộng, xem log sử dụng theo key ID để tìm dấu hiệu truy cập trái phép và giảm scope của key mới theo nguyên tắc quyền tối thiểu.

Với OAuth, phân biệt client secret với access token và refresh token. Thay client secret không nhất thiết thu hồi token đã phát hành. Nếu token có thể đã bị lộ, cần revoke token hoặc token family theo khả năng của identity provider, đồng thời xử lý session đã được tạo.

### Khóa ký token và session

Với JWT hoặc token có chữ ký, hệ thống phát hành và hệ thống xác minh cần phối hợp đổi khóa. Có thể dùng **kid** trong header để chọn khóa xác minh. Khi khóa ký mới đã hoạt động, verifier chỉ nên chấp nhận các khóa cũ trong khoảng tương thích đã được phê duyệt.

Nếu private signing key bị xâm phạm, kẻ tấn công có thể tạo token giả. Cần đánh giá token được ký bằng khóa đó là gì, verifier nào tin khóa tương ứng và token có quyền nào. Đối với sự cố nghiêm trọng, loại bỏ khóa công khai tương ứng khỏi trust set và từ chối token cũ ngay khi có thể.

Với session lưu ở server, revoke session theo user hoặc toàn hệ thống dựa trên phạm vi. Với opaque token, dùng session/token store hoặc denylist. Với refresh token có rotation, revoke token family để ngăn một token cũ tiếp tục tạo access token mới.

Đổi signing key không tự động đăng xuất mọi người dùng nếu ứng dụng vẫn chấp nhận khóa cũ hoặc session đã được chuyển thành trạng thái độc lập. Cần kiểm tra chính sách xác minh thực tế.

### Khóa mã hóa và khóa backup

Trước khi rotate, xác định khóa dùng mã hóa trực tiếp dữ liệu hay chỉ dùng để bọc (wrap) khóa dữ liệu.

- Nếu thay **key-encryption key (KEK)** đang bọc các data-encryption key (DEK), có thể rewrap DEK bằng KEK mới mà không phải giải mã và mã hóa lại toàn bộ dữ liệu lớn.
- Nếu thay **DEK** dùng mã hóa dữ liệu, cần giải mã bằng khóa cũ và mã hóa lại bằng khóa mới theo quy trình có thể tiếp tục sau lỗi.
- Nếu khóa backup bị lộ, cần đánh giá các bản backup đã tạo, bản sao lưu ngoại vi và quyền phục hồi. Rotate khóa hiện tại không làm thay đổi các bản backup cũ nếu chúng vẫn được mã hóa bằng khóa cũ.

Giữ key ID hoặc metadata đủ để xác định khóa cần dùng cho từng bản dữ liệu. Kiểm tra restore từ backup sau khi thay khóa để chắc chắn quy trình khôi phục vẫn hoạt động. Không xóa khóa cũ khi dữ liệu hoặc backup hợp lệ vẫn cần nó, trừ khi rủi ro buộc phải chấp nhận mất khả năng giải mã và có quyết định được phê duyệt.

### Reset token, recovery code và MFA secret

Nếu reset token hoặc recovery link có thể bị lộ, vô hiệu hóa các token đang chờ và phát hành lại qua kênh đã xác minh. Token nên có thời hạn ngắn, dùng một lần và được ràng buộc với đúng tài khoản, mục đích và trạng thái yêu cầu.

Nếu recovery code hoặc MFA seed bị lộ, thu hồi credential bị ảnh hưởng và yêu cầu đăng ký lại MFA bằng quy trình xác minh danh tính. Không gửi secret mới qua cùng một kênh đang bị nghi xâm phạm. Cần kiểm tra thiết bị tin cậy, recovery contact và phiên đã đăng nhập trước khi coi việc reset hoàn tất.

## Ví dụ: pepper và database hash cùng bị lộ

Một nhóm vận hành phát hiện snapshot database chứa password hash đã bị tải xuống trái phép. Audit log cho thấy pepper được đọc từ secret manager bởi một workload không thuộc dịch vụ xác thực. Điều tra xác nhận cùng một thời điểm, kẻ tấn công có khả năng lấy cả hash và pepper.

Nhóm ứng phó xác định các thành phần liên quan:

- Cơ sở dữ liệu tài khoản chứa hash và pepper version.
- Dịch vụ xác thực đọc pepper từ secret manager.
- Session store chứa phiên đăng nhập hiện hành.
- Dịch vụ reset mật khẩu phát hành reset token.
- Các ứng dụng và worker có thể đang giữ session hoặc cache token.

Quyết định xử lý được chia thành các bước:

**Containment:** khóa workload có hành vi đọc secret trái phép, bảo toàn audit log, giới hạn quyền truy cập database và secret manager. Đánh giá xem kẻ tấn công có thể tiếp tục truy cập hệ thống hay không.

**Pepper rotation:** tạo pepper version mới, cập nhật dịch vụ xác thực để dùng version mới cho mọi hash mới. Không coi các hash cũ đã được bảo vệ lại chỉ vì secret manager hiện trả về pepper mới.

**Password reset:** xác định cohort tài khoản có hash nằm trong snapshot bị lộ. Theo mức độ rủi ro, yêu cầu reset mật khẩu cho cohort này qua luồng xác minh danh tính đã được phê duyệt. Sau reset, tạo hash mới với salt và pepper hiện hành.

**Session invalidation:** revoke session và refresh token của các tài khoản trong phạm vi ảnh hưởng; cân nhắc revoke rộng hơn nếu không xác định được phạm vi chiếm đoạt. Vô hiệu hóa reset token cũ có thể đã bị đọc.

**Verification:** theo dõi số tài khoản đã reset, số hash còn dùng pepper cũ, lỗi đăng nhập, hoạt động reset bất thường và mọi lần truy cập secret cũ. Revoke pepper cũ khi chính sách migration và quyết định ứng phó cho phép.

Trong ví dụ này, chỉ rotate pepper là chưa đủ: bản sao hash cùng pepper đã bị lấy vẫn có thể được dùng để dò đoán ngoại tuyến. Việc reset mật khẩu tạo verifier mới và session invalidation xử lý nguy cơ kẻ tấn công đã chiếm được phiên.

## Kiểm chứng rotation đã hoàn tất

Một đợt rotation chỉ được coi là hoàn tất khi kiểm tra cả secret mới lẫn secret cũ.

### Kiểm tra giá trị mới

- Consumer đã đọc đúng version mới từ secret manager hoặc KMS.
- Ứng dụng khởi động và thực hiện được thao tác xác thực, ký, giải mã hoặc kết nối cần thiết.
- Mọi instance, worker, cron job, replica và vùng triển khai đều đã cập nhật.
- Connection pool, cache và runtime đã làm mới secret theo cơ chế được thiết kế.
- Hệ thống dự phòng và disaster recovery có quy trình lấy đúng version.

### Kiểm tra giá trị cũ

- Secret cũ đã bị revoke hoặc disable tại nguồn có thẩm quyền.
- Các request sử dụng credential cũ bị từ chối.
- Không còn consumer hợp lệ nào phụ thuộc vào secret cũ.
- Token, session, refresh token hoặc reset token liên quan đã được revoke theo phạm vi.
- Khóa cũ không còn được chấp nhận để ký hoặc xác minh ngoài thời gian chuyển tiếp đã phê duyệt.
- Không còn bản sao secret trong pipeline, file cấu hình, log hoặc kho lưu trữ mà người không có quyền có thể truy cập.

### Theo dõi sau thay đổi

Theo dõi các chỉ số như:

- Số consumer đã chuyển version và số consumer còn dùng version cũ.
- Tỷ lệ xác thực thành công/thất bại theo phiên bản ứng dụng.
- Số lần đọc secret cũ sau thời điểm rollout.
- Số lần token cũ bị từ chối hoặc còn được chấp nhận.
- Lỗi kết nối database, lỗi ký/xác minh, lỗi giải mã và retry.
- Số tài khoản hoàn thành reset và số tài khoản còn trong cohort cần xử lý.

Nếu còn request sử dụng secret cũ, xác định consumer và nguồn phát sinh trước khi đóng sự cố. Không xóa telemetry hoặc audit log chỉ để làm dashboard sạch.

## Các lỗi thường gặp khi rotate secret

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ rằng đổi pepper sẽ thay đổi mọi password hash cũ | Hash cũ vẫn phụ thuộc vào pepper cũ và không thể chuyển đổi nếu không có mật khẩu | Dùng rehash sau xác minh thành công hoặc reset mật khẩu theo phạm vi |
| Rotate salt như thể salt là secret | Tạo thay đổi không có tác dụng bảo vệ tương ứng và có thể làm mất khả năng xác minh | Chỉ sinh salt mới khi tạo hash mới |
| Tạo key mới nhưng không revoke key cũ | Kẻ tấn công vẫn dùng được key đã lộ | Có thời hạn overlap rõ ràng và kiểm tra revoke |
| Chỉ cập nhật service chính | Worker, cron, replica hoặc môi trường dự phòng vẫn dùng secret cũ | Lập inventory và xác nhận theo từng consumer |
| Đổi client secret nhưng giữ refresh token bị lộ | Kẻ tấn công có thể tiếp tục lấy access token | Revoke refresh token family và session liên quan |
| Đổi JWT signing key nhưng vẫn chấp nhận public key cũ vô thời hạn | Token giả được ký bằng private key cũ vẫn có thể được xác minh | Thu hồi trust của khóa cũ và xử lý token đã phát hành |
| Xóa khóa mã hóa cũ quá sớm | Dữ liệu hoặc backup cũ không thể giải mã | Re-encrypt/rewrap, kiểm thử restore rồi mới retire khóa |
| Đưa secret vào log để debug | Tạo thêm bản sao bí mật và mở rộng phạm vi sự cố | Log secret ID, version và kết quả thao tác, không log giá trị |
| Không kiểm tra cache hoặc connection pool | Một số consumer tiếp tục dùng giá trị cũ hoặc gây lỗi xác thực | Xác định TTL, refresh và trạng thái kết nối sau rollout |
| Không chuẩn bị rollback | Sự cố rotation gây outage kéo dài | Có kế hoạch rollback an toàn; nếu secret cũ bị xâm phạm, rollback không được kích hoạt lại secret đó |

## Mẫu kế hoạch rotation

Có thể dùng mẫu sau để ghi nhận từng secret trong incident ticket. Các trường chỉ chứa metadata và trạng thái, không chứa giá trị bí mật.

~~~yaml
rotation:
  incident_id: INC-2026-0001
  secret_id: auth/password-pepper
  secret_type: password_pepper
  owner: identity-platform
  old_version: pepper_v3
  new_version: pepper_v4
  consumers:
    - authentication-api
    - background-auth-worker
  reason: confirmed_exposure
  created_at: "2026-11-29T10:00:00Z"
  rollout:
    status: in_progress
    consumers_updated: 1
    consumers_total: 2
  revocation:
    old_version_disabled: false
    revoked_at: null
  verification:
    new_version_readable: true
    old_version_rejected: false
    outstanding_accounts: 0
~~~

Đây là ví dụ cấu trúc theo dõi. old_version và new_version là mã định danh, không phải secret. Trong thực tế cần thêm thời hạn overlap, kết quả kiểm thử, người phê duyệt và trạng thái của session/token tùy loại credential.

Một kế hoạch rotation tốt nên nêu rõ:

- Sự cố nào khiến phải rotate và bằng chứng về phạm vi ảnh hưởng.
- Secret ID, owner, consumer và quyền được cấp.
- Version mới, thời điểm triển khai và thứ tự cập nhật.
- Cách xử lý consumer không thể cập nhật cùng lúc.
- Thời hạn tối đa chấp nhận secret cũ còn hoạt động.
- Điều kiện revoke và cách xác minh secret cũ đã bị từ chối.
- Cách xử lý session, token, dữ liệu mã hóa và password hash liên quan.
- Người chịu trách nhiệm theo dõi và tiêu chí đóng công việc.

## Checklist khi ứng phó

- [ ] Xác định loại secret bị lộ và mức độ tin cậy của bằng chứng.
- [ ] Bảo toàn audit log và ghi nhận secret ID/version, không sao chép giá trị secret.
- [ ] Lập danh sách owner, consumer, môi trường và quyền được cấp.
- [ ] Xác định các session, access token, refresh token, reset token hoặc recovery code liên quan.
- [ ] Tạo version mới trong secret manager, KMS hoặc hệ thống cấp credential.
- [ ] Cập nhật consumer và xác minh từng instance, worker, job và vùng triển khai.
- [ ] Rehash/reset password theo phạm vi nếu pepper hoặc password verifier bị ảnh hưởng.
- [ ] Revoke session/token và các quyền truy cập phát sinh từ secret cũ.
- [ ] Disable/revoke secret cũ theo thời hạn và mức độ khẩn cấp.
- [ ] Kiểm tra secret cũ bị từ chối và secret mới hoạt động.
- [ ] Kiểm tra backup, cache, pipeline, môi trường dự phòng và tích hợp bên ngoài.
- [ ] Theo dõi lỗi, lần sử dụng secret cũ và tiến độ xử lý cohort bị ảnh hưởng.
- [ ] Ghi nhận người phê duyệt, bằng chứng hoàn tất và bài học sau sự cố.

## Tự kiểm tra

**1. Vì sao không thể rotate password hash cũ chỉ bằng cách thay pepper?**

Vì password hash là kết quả của phép biến đổi một chiều. Muốn tạo hash mới với pepper mới cần mật khẩu gốc, thường có được khi người dùng đăng nhập thành công hoặc đặt lại mật khẩu.

**2. Salt và pepper khác nhau như thế nào?**

Salt là giá trị ngẫu nhiên riêng cho từng hash, được lưu cùng bản ghi và không cần bí mật. Pepper là secret dùng bổ sung cho quá trình hashing và phải được lưu tách khỏi database.

**3. Khi pepper và database hash cùng bị lộ, chỉ rotate pepper có đủ không?**

Không. Kẻ tấn công có thể đã giữ bản sao hash và pepper cũ để thử đoán ngoại tuyến. Cần đánh giá phạm vi tài khoản bị ảnh hưởng, yêu cầu reset mật khẩu khi phù hợp và xử lý session/token có nguy cơ bị chiếm.

**4. Vì sao đổi OAuth client secret không tự động thu hồi refresh token?**

Client secret được dùng để xác thực client với identity provider. Refresh token là credential đã được cấp và có thể tiếp tục tồn tại theo chính sách token. Phải revoke token hoặc token family riêng.

**5. Khi nào có thể thu hồi khóa mã hóa cũ?**

Sau khi mọi dữ liệu cần giữ và backup liên quan đã được re-encrypt hoặc rewrap, kiểm thử giải mã/restore thành công và không còn consumer hợp lệ phụ thuộc khóa cũ. Nếu khóa bị xâm phạm nghiêm trọng, quyết định thu hồi cần cân bằng nguy cơ với khả năng mất dữ liệu và được ghi nhận.

**6. Dấu hiệu nào chứng minh rotation hoàn tất?**

Consumer đã dùng version mới, thao tác nghiệp vụ hoạt động, secret cũ bị từ chối, session/token liên quan đã được xử lý và telemetry không còn consumer hợp lệ dùng version cũ. Cần có bằng chứng theo từng consumer thay vì chỉ kiểm tra một instance.


