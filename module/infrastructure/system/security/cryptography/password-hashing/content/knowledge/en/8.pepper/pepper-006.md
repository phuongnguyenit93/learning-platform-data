# Xử lý khi pepper bị lộ

**Pepper** là một bí mật phía máy chủ có thể được kết hợp vào quá trình password hashing nhằm tăng khả năng bảo vệ khi **chỉ dữ liệu mật khẩu trong cơ sở dữ liệu** bị đánh cắp. Khác với salt, pepper phải được quản lý như một **khóa bí mật**, tách khỏi bảng hash, với quyền truy cập và giám sát phù hợp. Khi pepper bị lộ hoặc đối tượng tấn công có thể **sử dụng** pepper trái phép, một trong các lớp phòng vệ của hệ thống đã suy yếu và cần có quy trình xử lý sự cố.

Trong chương **Pepper** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, bài này tập trung vào câu hỏi: **phải làm gì khi pepper bị lộ?** Người học sẽ phân loại phạm vi ảnh hưởng, cô lập đường truy cập bí mật, cân nhắc thay pepper, di chuyển các bản ghi hash sang khóa mới, xác định khi nào phải đặt lại mật khẩu và bảo vệ luồng đăng nhập trong quá trình phục hồi. Các bước này bổ sung cho việc lưu và xác minh mật khẩu bằng salt và password KDF như **Argon2id, scrypt, bcrypt hoặc PBKDF2**.

> **Nguyên tắc cốt lõi:** pepper bị lộ **không mặc nhiên có nghĩa mọi mật khẩu plaintext đã lộ**. Mức độ nghiêm trọng phụ thuộc đối tượng tấn công còn có **hash/salt, quyền gọi dịch vụ khóa, mã ứng dụng hoặc khả năng quan sát mật khẩu lúc đăng nhập** hay không. Tuy nhiên, **đổi giá trị pepper trong cấu hình không tự nâng cấp các bản ghi hash cũ**; việc khôi phục phải xử lý cả khóa và dữ liệu xác thực đang phụ thuộc vào khóa đó.

## 1. Nhắc lại vai trò của pepper và ranh giới bảo vệ

Một hệ thống lưu mật khẩu đúng cách không ghi plaintext mà sử dụng một **password KDF chuyên dụng**, salt được tạo ngẫu nhiên riêng cho từng bản ghi và các tham số chi phí có thể nâng cấp theo thời gian.

| Thành phần | Bí mật hay công khai? | Vai trò chính |
| --- | --- | --- |
| **Mật khẩu gốc** | Bí mật của người dùng | Giá trị cần được xác minh; không lưu plaintext sau khi tạo hash |
| **Salt** | Công khai, riêng cho từng bản ghi | Làm hash của các bản ghi độc lập, giảm giá trị của bảng tiền tính |
| **Argon2id, scrypt, bcrypt, PBKDF2** | Thuật toán công khai | Tăng chi phí CPU và/hoặc RAM cho mỗi phép thử mật khẩu |
| **Tham số KDF** | Công khai, thường lưu cùng hash | Xác định chi phí và giúp xác minh/nâng cấp đúng bản ghi |
| **Pepper** | **Bí mật phía máy chủ** | Cản việc kiểm tra mật khẩu ứng viên khi chỉ có bản dump hash nhưng **không có quyền sử dụng pepper** |

Hai mô hình tích hợp pepper thường được nhắc đến:

1. **Pepper trước KDF (pre-hashing):** dùng một phép toán có khóa được thiết kế và kiểm chứng, chẳng hạn HMAC, để dẫn xuất đầu vào từ mật khẩu và pepper; sau đó đưa kết quả vào password KDF cùng salt riêng. Không tự ý nối chuỗi `password + pepper` hoặc sử dụng phép băm nhanh tùy tiện.
2. **Pepper sau KDF (post-hashing):** tính KDF với mật khẩu và salt riêng, sau đó áp dụng bước bảo vệ có khóa phù hợp lên kết quả trước khi lưu/xác minh. Cách lưu metadata, cách tính MAC và việc bảo vệ kết quả KDF chưa được pepper hóa phải được thiết kế rõ ràng.

Không có công thức chung an toàn cho mọi thư viện. Sơ đồ cụ thể phải do thiết kế bảo mật và API thư viện hỗ trợ; **những khác biệt này quyết định khả năng xoay pepper**. Đặc biệt, không nên lưu nguyên một KDF hash **không được bảo vệ bằng pepper** bên cạnh lớp MAC của nó rồi cho rằng bản dump database vẫn không thể bị thử mật khẩu ngoại tuyến.

Pepper **không thay thế salt riêng** và không tăng entropy vốn có của mật khẩu yếu. Một pepper mạnh giúp cô lập rủi ro trong **mô hình chỉ database bị lộ**; khi chính pepper hoặc quyền sử dụng nó bị xâm phạm, giả định đó không còn đầy đủ.

## 2. “Pepper bị lộ” có thể chỉ nhiều sự cố khác nhau

Trước khi thay khóa, cần xác định **cái gì đã bị lộ và kẻ tấn công đã làm được gì**. Các trường hợp sau có mức độ rủi ro khác nhau.

| Tình huống | Rủi ro trước mắt | Hướng phản ứng trọng tâm |
| --- | --- | --- |
| **Chỉ giá trị pepper bị lộ**, chưa có dấu hiệu database/hash bị truy cập | Một lớp bảo vệ bí mật mất tác dụng; hash có thể bị thử ngoại tuyến nếu bị lộ sau này | Cô lập nguồn rò rỉ, đổi pepper và chuyển các bản ghi lệ thuộc pepper cũ; xác minh phạm vi |
| **Pepper và database hash/salt đều lộ** | Đối tượng tấn công có đủ vật liệu để thử ứng viên ngoại tuyến theo thuật toán và tham số đã lưu | Coi đây là sự cố thông tin xác thực nghiêm trọng; đánh giá đặt lại mật khẩu, thu hồi phiên, thông báo và điều tra |
| **Thông tin truy cập KMS/HSM bị lấy** nhưng khóa không xuất được | Có thể tạo yêu cầu HMAC/MAC trái phép hoặc lợi dụng dịch vụ khóa như một “oracle” nếu quyền cho phép | Thu hồi danh tính/credential bị lộ, giới hạn API, xem audit log và kiểm tra khả năng lạm dụng |
| **Máy chủ ứng dụng bị chiếm quyền** | Đối tượng tấn công có thể thấy mật khẩu người dùng khi đăng nhập, gọi KDF/key service hoặc sửa luồng xác thực | Cô lập máy chủ và tài khoản dịch vụ; điều tra khả năng lộ plaintext, phiên, token và khóa |
| **Không rõ đã lộ đến đâu** | Nguy cơ đánh giá thiếu phạm vi và tiếp tục dùng secret bị kiểm soát | Giữ bằng chứng, phân loại thận trọng, thực hiện cô lập và thu hẹp bất định bằng log/forensics |

Một khóa nằm trong HSM có thể **không xuất được vật liệu khóa**, nhưng nếu đối tượng tấn công điều khiển ứng dụng được phép gọi HSM, họ vẫn có thể **yêu cầu thực hiện phép toán**. Vì vậy, “không thể đọc khóa” và “không thể dùng khóa trái phép” là hai thuộc tính khác nhau.

Ngược lại, nếu một biến môi trường chứa pepper bị lộ nhưng **không có bằng chứng hash hoặc quyền ứng dụng bị lộ**, không thể lập tức kết luận tất cả người dùng đã bị mất mật khẩu. Vẫn phải kiểm tra nhật ký, phạm vi nơi bản bí mật từng xuất hiện và khả năng dữ liệu đi kèm đã bị truy cập.

## 3. Bước đầu: cô lập sự cố và bảo toàn bằng chứng

Thứ tự xử lý tùy mức độ nguy cấp, nhưng cần bảo vệ cả **khả năng tiếp tục vận hành** lẫn **khả năng điều tra chính xác**.

### 3.1. Kích hoạt quy trình ứng phó sự cố

Ghi nhận thời điểm phát hiện, hệ thống liên quan, loại pepper, phiên bản khóa, nơi pepper được dùng, các nhóm tài khoản bị ảnh hưởng và người chịu trách nhiệm điều phối. Phân công việc xử lý secret, database, xác thực, hạ tầng và truyền thông theo quy trình tổ chức.

**Không đưa giá trị pepper thật** vào phiếu sự cố, ảnh chụp màn hình, email, chat hoặc nhật ký. Báo cáo nên dùng **key ID/phiên bản, phạm vi dịch vụ và dấu vết truy cập**; vật liệu khóa thật chỉ được xử lý trong kênh quản lý bí mật được phép.

### 3.2. Chặn đường truy cập bị xâm phạm

Những hành động có thể cần thực hiện:

- Thu hồi hoặc vô hiệu hóa **credential/IAM token** của workload, CI/CD, tài khoản quản trị hay nhân sự đã bị lộ; giới hạn quyền gọi KMS/HSM theo dịch vụ, thao tác và môi trường.
- Gỡ pepper khỏi nơi đã phát tán như log, cấu hình công khai, artifact build và bản sao ngoài phạm vi tin cậy. **Chỉ xóa bản công khai không đủ** vì đối tượng tấn công có thể đã sao chép khóa.
- Cô lập máy chủ/instance đang bị chiếm, khóa phiên quản trị, rà soát đường triển khai và kênh truy xuất secret; bảo vệ bản chụp hệ thống và log cần cho điều tra theo quy trình.
- Giới hạn tốc độ và giám sát bất thường trên endpoint đăng nhập, khôi phục mật khẩu và dịch vụ thực hiện phép MAC/HMAC nếu có.

**Không lập tức xóa mọi phiên bản pepper cũ** khi chưa biết các bản ghi đang xác minh bằng khóa nào: đối với nhiều sơ đồ, việc xóa khóa cũ đồng nghĩa không thể xác minh mật khẩu của người dùng chưa chuyển đổi. Tuy nhiên, nếu khóa đã bị lạm dụng nghiêm trọng, bảo vệ tài khoản có thể đòi hỏi **ngừng xác minh với khóa cũ và buộc đặt lại mật khẩu**. Cần ra quyết định theo đánh giá rủi ro; khả năng truy cập liên tục không phải lý do duy trì vô thời hạn một secret bị xâm phạm.

### 3.3. Thu thập bằng chứng có trọng tâm

Xem xét lịch sử truy cập secret manager/KMS/HSM, hoạt động tải bản sao database, lệnh quản trị, phiên deploy, log đăng nhập bất thường, nguồn phát tán và khoảng thời gian pepper có thể đã bị khai thác. Với dịch vụ khóa, cần phân biệt lệnh **đọc/xuất khóa** và lệnh **sử dụng khóa để tính MAC/HMAC**.

Lưu vết điều tra theo chính sách tổ chức, hạn chế truy cập và kiểm tra độ đầy đủ của log. Sự vắng mặt của log không chứng minh chưa có khai thác; cần đánh giá thiết kế giám sát và khoảng trống dữ liệu trước khi hạ mức rủi ro.

## 4. Xác định phạm vi tài khoản, phiên bản khóa và dữ liệu kèm theo

Để xử lý đúng, trước hết lập **bản đồ phụ thuộc**:

```text
Pepper/key version P-01
   ├── Dịch vụ đăng ký tài khoản
   ├── Dịch vụ xác minh đăng nhập
   ├── Dịch vụ đổi/đặt lại mật khẩu
   └── Các password record còn tham chiếu P-01

Pepper/key version P-02 (mới)
   └── Dành cho bản ghi mới hoặc bản ghi được tạo lại hợp lệ
```

Kiểm tra những câu hỏi:

1. Có **một pepper chung**, nhiều pepper theo dịch vụ/tenant, hay nhiều phiên bản theo thời gian? Có những bản sao dùng chung bí mật tại môi trường thử nghiệm, staging và production không?
2. Pepper được dùng **trước hay sau KDF**, dưới định dạng gì? Key ID nằm ở đâu? Khi xác minh, code xác định phiên bản khóa như thế nào?
3. Những tài khoản nào vẫn dùng phiên bản bị ảnh hưởng? Có bản sao hash trong backup, kho phân tích, log hoặc hệ thống đồng bộ không?
4. Có bằng chứng lộ **salt, hash, email/username** không? Database chứa cả thông tin khôi phục hoặc token phiên cần xử lý không?
5. KMS/HSM có thể bị khai thác qua quyền gọi API mà không cần xuất khóa không? Có quyền nào đã bị cấp vượt mức tối thiểu?
6. Có khả năng đối tượng tấn công đã lấy mật khẩu plaintext lúc người dùng đăng ký/đăng nhập hay không?

**Salt, thuật toán và tham số KDF vốn thường được lưu cùng hash** và không được xem là bí mật thay cho pepper. Khi đánh giá tấn công ngoại tuyến, nếu kẻ tấn công có cả pepper hợp lệ cho một bản ghi và bản ghi hash tương ứng, họ có thể thử mật khẩu ứng viên theo sơ đồ đã dùng. Chi phí thử vẫn phụ thuộc vào KDF và độ khó đoán mật khẩu.

Không nên gộp mọi tài khoản vào cùng một nhóm rủi ro nếu phiên bản khóa, phạm vi database và sự cố hạ tầng khác nhau. Tuy vậy, khi không thể chứng minh giới hạn phạm vi, cần áp dụng biện pháp ứng phó thận trọng và ghi rõ giả định.

## 5. Vì sao đổi pepper không tự sửa được hash cũ?

Lý do kỹ thuật là hệ thống xác minh dựa trên **mật khẩu gốc do người dùng nhập**, còn database chỉ lưu bản ghi đã được dẫn xuất.

Với mô hình pepper trước KDF, cách tính khái niệm có thể biểu diễn như sau:

\[
X_{\mathrm{old}}=\mathrm{HMAC}_{K_{\mathrm{old}}}(P)
\]

\[
H_{\mathrm{old}}=\mathrm{PasswordKDF}(X_{\mathrm{old}},S_{\mathrm{old}},C_{\mathrm{old}})
\]

Trong đó \(P\) là mật khẩu gốc, \(K_{\mathrm{old}}\) là pepper cũ, \(S_{\mathrm{old}}\) là salt riêng và \(C_{\mathrm{old}}\) là tham số KDF. Để chuyển sang pepper mới \(K_{\mathrm{new}}\) theo thiết kế tương tự, hệ thống cần dẫn xuất lại từ \(P\):

\[
H_{\mathrm{new}}=\mathrm{PasswordKDF}
(\mathrm{HMAC}_{K_{\mathrm{new}}}(P),S_{\mathrm{new}},C_{\mathrm{new}})
\]

Vì hệ thống **không biết \(P\)** nếu người dùng chưa đăng nhập hoặc chưa đổi mật khẩu, nó thường **không thể** tính \(H_{\mathrm{new}}\) chỉ từ \(H_{\mathrm{old}}\). Đây chính là một thuộc tính mong muốn của password hashing: không có thao tác “giải mã hash lấy lại mật khẩu gốc”.

Với mô hình pepper sau KDF, khả năng chuyển đổi phụ thuộc dữ liệu đang lưu và sơ đồ đã kiểm chứng. Không được suy ra rằng luôn có thể thay pepper bằng cách tính lại MAC khi chỉ còn giá trị cuối đã được bảo vệ; lưu cả bản KDF chưa bảo vệ để tiện xoay khóa có thể **làm mất lợi ích của pepper khi database bị lộ**. Một số kiến trúc khác như gói khóa bằng mật mã có thể có quy trình riêng, nhưng phải được đánh giá đúng theo thiết kế, không suy rộng sang mọi password hash.

Do đó, **kế hoạch xoay pepper phải gắn với kế hoạch xử lý bản ghi mật khẩu hiện có**. Chỉ cập nhật một biến cấu hình và khởi động lại dịch vụ có thể khiến tất cả xác minh thất bại hoặc để nguyên hàng triệu bản ghi vẫn phụ thuộc pepper bị lộ.

## 6. Chọn chiến lược khôi phục: chuyển dần hay đặt lại bắt buộc?

Lựa chọn phụ thuộc bằng chứng sự cố, mô hình KDF/pepper, khả năng truy cập khóa cũ và yêu cầu an toàn. Không có một phương án phù hợp cho mọi vụ việc.

| Chiến lược | Khi có thể cân nhắc | Đánh đổi và điều kiện |
| --- | --- | --- |
| **Xoay pepper và rehash khi đăng nhập hợp lệ** | Rủi ro đã được khoanh vùng; được phép duy trì kiểm tra khóa cũ có giới hạn | Cần giữ khả năng xác minh với khóa cũ trong giai đoạn chuyển tiếp, vì vậy rủi ro cũ vẫn tồn tại tới khi di chuyển xong |
| **Đặt lại mật khẩu bắt buộc** | Có chứng cứ hoặc nghi ngờ hợp lý về việc lộ cả pepper và hash, bị đánh cắp plaintext, hoặc không thể tiếp tục tin cậy khóa cũ | Có tác động tới người dùng và vận hành; cần kênh khôi phục đủ an toàn, bảo vệ chống chiếm quyền bằng quy trình reset |
| **Đình chỉ tạm thời nhóm tài khoản/luồng rủi ro** | Có dấu hiệu khai thác đang diễn ra hoặc không thể bảo vệ việc xác minh trong khi điều tra | Giảm khả năng đăng nhập hợp lệ; cần thông báo rõ và có quy trình khôi phục kiểm soát |
| **Kết hợp phân nhóm** | Phạm vi khóa, bản ghi hoặc mức độ phơi nhiễm khác nhau | Cần theo dõi chính xác bản ghi nào đã chuyển, không bỏ sót tài khoản ít hoạt động |

### 6.1. Rehash khi đăng nhập hợp lệ

Nếu chính sách sự cố cho phép **duy trì tạm thời** việc xác minh bằng pepper cũ, có thể thiết kế luồng:

```text
Người dùng gửi mật khẩu qua kênh đăng nhập an toàn
       |
       v
Lấy password record và key_version của tài khoản
       |
       v
Xác minh bằng đúng KDF, salt, tham số và pepper_version đã lưu
       |
       +--> Sai: phản hồi lỗi đăng nhập chung, áp dụng chống lạm dụng
       |
       +--> Đúng:
               kiểm tra trạng thái sự cố và yêu cầu MFA nếu phù hợp
               tạo hash mới với pepper hiện hành + salt mới
               ghi bản ghi mới có điều kiện/đảm bảo nguyên tử
               tiếp tục luồng cấp phiên theo chính sách
```

Điểm quan trọng là **ghi lại phiên bản pepper** (hoặc ID khóa) trong metadata để hệ thống biết dùng khóa nào cho từng bản ghi. ID không cần bí mật, nhưng không được để client tự quyết định phiên bản khóa nhằm bỏ qua kiểm soát chính sách. Tham số KDF và salt phải lấy từ bản ghi đã được kiểm tra hợp lệ.

Mã giả dưới đây minh họa **điều phối**, cố ý không định nghĩa cách HMAC/KDF vì thuật toán và kho khóa phụ thuộc kiến trúc:

```python
def verify_and_migrate(user_id, candidate_password):
    record = password_records.load_for_auth(user_id)

    # Sự cố có thể buộc khóa cũ bị chặn hoàn toàn.
    if not incident_policy.allows_verification(record.pepper_version):
        return require_secure_password_reset(user_id)

    valid = password_verifier.verify(
        record=record,
        password=candidate_password,
        key_version=record.pepper_version,
    )
    if not valid:
        return generic_login_failure()

    # Các bước MFA/chống lạm dụng tuân theo chính sách ứng dụng.
    if (record.pepper_version != key_registry.active_version
            or password_verifier.needs_rehash(record)):
        new_record = password_hasher.create(
            password=candidate_password,
            pepper_version=key_registry.active_version,
            fresh_salt=True,
            current_cost_policy=True,
        )
        password_records.replace_if_unchanged(record, new_record)

    return continue_authentication(user_id)
```

Các tên `password_verifier`, `password_hasher`, `key_registry` và `incident_policy` chỉ là **giao diện trừu tượng**, không phải thư viện Python sẵn dùng. Hệ thống thực cần xử lý cạnh tranh cập nhật, lỗi kho khóa, thời gian phản hồi, chống dò tài khoản, vòng đời phiên và giám sát tỉ lệ chuyển đổi. Không được log `candidate_password` hoặc đầu ra HMAC nhạy cảm.

Nếu khóa cũ bị xác nhận đã lộ cùng database, việc giữ khả năng xác minh bằng khóa cũ có thể duy trì đường tấn công. Không mặc định cho phép chuyển đổi dần trong trường hợp đó; cần đánh giá **reset bắt buộc và khóa đường xác minh cũ**.

### 6.2. Đặt lại mật khẩu bắt buộc

Với các tài khoản phải reset, hệ thống **không yêu cầu người dùng cung cấp mật khẩu cũ qua kênh không tin cậy**. Quy trình cần xác minh danh tính theo chính sách, cấp token một lần, có thời hạn ngắn, giới hạn số lượt và kiểm soát lạm dụng; ưu tiên nhiều yếu tố đã đăng ký đáng tin cậy ở tài khoản có rủi ro cao.

Khi người dùng đặt mật khẩu mới:

1. Kiểm tra chính sách mật khẩu, tránh chuỗi phổ biến hoặc đã bị lộ; hỗ trợ password manager sinh mật khẩu dài, **duy nhất**.
2. Tạo bản ghi password hash **mới** với pepper hiện hành, salt ngẫu nhiên mới và tham số KDF được hiệu chỉnh.
3. Đánh dấu phiên bản pepper mới, cập nhật bản ghi an toàn và tránh ghi plaintext vào log hay telemetry.
4. Thu hồi hoặc đánh giá lại các phiên đang hoạt động, token khôi phục, thiết bị tin cậy và phiên refresh theo chính sách sự cố.
5. Thông báo theo kênh xác minh độc lập, giám sát dấu hiệu reset hàng loạt hoặc tấn công nhắm vào khâu hỗ trợ người dùng.

Nếu người dùng **tái sử dụng mật khẩu cũ đã bị nghi lộ**, thay pepper không giúp khắc phục nguy cơ người khác đã biết plaintext đó. Cần tạo **mật khẩu mới** và kiểm tra các dịch vụ khác có thể dùng chung mật khẩu. Trong tình huống lộ cả pepper và database, đặt lại mật khẩu và xử lý đăng nhập bất thường có thể cần được ưu tiên thay vì chờ người dùng tự đăng nhập.

### 6.3. Tài khoản lâu không đăng nhập

Di chuyển dựa trên đăng nhập có nhược điểm: tài khoản không hoạt động vẫn gắn với khóa cũ. Cần có quy tắc rõ:

- Sau mốc chuyển đổi hoặc theo kết quả đánh giá rủi ro, **ngừng chấp nhận xác minh bằng pepper cũ**.
- Tài khoản chưa chuyển phải thực hiện **đặt lại mật khẩu an toàn** trước khi được cấp phiên mới.
- Không kéo dài việc giữ khóa đã lộ chỉ để phục vụ một số tài khoản cũ không truy cập.
- Theo dõi tỷ lệ chuyển đổi **theo phiên bản khóa, dịch vụ và tenant**, không suy đoán từ ngày cập nhật tài khoản.

## 7. Xoay pepper trong KMS/HSM và ứng dụng

Một chuỗi thao tác điển hình có kiểm soát:

1. **Tạo phiên bản pepper mới** bằng hệ thống quản lý khóa phù hợp, có nguồn ngẫu nhiên bảo mật và phân quyền theo môi trường. Không tự sinh bằng timestamp, mật khẩu quản trị hoặc chuỗi đặt trong source code.
2. **Đăng ký phiên bản mới làm phiên bản tạo hash mặc định** tại tất cả luồng đăng ký, đổi mật khẩu và rehash. Không gửi giá trị khóa qua công cụ chat hay commit vào kho mã nguồn.
3. **Giới hạn quyền sử dụng khóa cũ** theo chính sách ứng phó; nếu còn phải xác minh tạm thời, cô lập thao tác, thời gian và dịch vụ được phép gọi. Nếu cần chặn hoàn toàn, chuyển các tài khoản lệ thuộc sang reset.
4. **Kiểm tra tính tương thích và lỗi**: nhiều ứng dụng/worker có thể dùng cache cấu hình; việc phát hành phiên bản mới phải đồng bộ để không có node ghi bản ghi mới bằng khóa đã bị thu hồi.
5. **Theo dõi tiến độ di chuyển** và lỗi xác minh; tránh ghi key material hoặc plaintext để debug. Ghi nhận số bản ghi theo key ID, tỉ lệ rehash/reset, truy cập bất thường và tác động tới đăng nhập.
6. **Vô hiệu hóa và loại bỏ phiên bản bị ảnh hưởng** sau khi các tài khoản còn lại đã chuyển hoặc bị buộc reset, phù hợp quy trình lưu giữ và phản ứng sự cố. Kiểm tra cả bản backup và các hệ thống còn phụ thuộc phiên bản cũ.

Nếu dịch vụ KMS/HSM **không cho xuất khóa**, ưu tiên giữ thao tác có khóa **trong ranh giới dịch vụ tin cậy**. Không xuất bản sao secret ra ứng dụng chỉ để thuận tiện phát hành. Thiết kế IAM cần phân quyền **theo thao tác**: tài khoản được phép dùng HMAC để xác minh chưa chắc cần quyền đọc, quản trị hoặc xóa khóa.

### Rủi ro “oracle” khi chỉ quyền sử dụng khóa bị chiếm

Nếu kẻ tấn công chiếm được quyền gọi dịch vụ HMAC/MAC nhưng không đọc được pepper, họ vẫn có thể dùng API đó để tính giá trị có khóa cho **mật khẩu ứng viên** nếu hệ thống cho phép yêu cầu tùy ý. Khi kết hợp với hash trong database, điều này có thể hỗ trợ dò đoán dù khóa chưa từng bị xuất ra ngoài.

Do đó, cần xem xét:

- Phân quyền danh tính workload, chống giả mạo nguồn gọi, giới hạn phạm vi dịch vụ và môi trường.
- Quota/rate limit cho thao tác khóa và giám sát khối lượng bất thường.
- Audit log ghi **ai** gọi **khóa nào**, **khi nào** và với **loại thao tác gì**, tránh ghi dữ liệu mật khẩu/đầu vào nhạy cảm.
- Việc thu hồi quyền cũ phải có hiệu lực trên **mọi phiên truy cập**, bản cache credential, worker nền và hệ thống dự phòng.

Không thể chỉ dựa vào việc khóa “được bảo quản trong HSM” để kết luận không có rủi ro khi danh tính gọi HSM bị xâm phạm.

## 8. Trường hợp xấu nhất: pepper và database hash đều bị đánh cắp

Khi đối tượng tấn công đã có **bản dump hash/salt**, thuật toán, tham số và pepper cần thiết, họ có thể thử mật khẩu ứng viên **ngoại tuyến**, giống như khi hệ thống không còn lớp pepper hữu hiệu. Điều này **không đồng nghĩa họ đọc được ngay plaintext**: họ vẫn phải thử ứng viên qua KDF.

Chi phí thử phụ thuộc vào:

- **Mật khẩu người dùng:** mật khẩu phổ biến, ngắn hoặc theo quy luật dễ bị tìm ra hơn chuỗi ngẫu nhiên dài hoặc passphrase sinh đúng cách.
- **KDF và tham số:** Argon2id/scrypt có khả năng đặt chi phí bộ nhớ; bcrypt/PBKDF2 có các đặc tính CPU, giới hạn đầu vào và yêu cầu cấu hình riêng. Giá trị tham số cần được đo, duy trì và nâng cấp theo thời gian.
- **Nguồn lực đối tượng tấn công:** phần cứng chuyên dụng, khả năng song song và danh sách ứng viên ưu tiên.
- **Phạm vi hash bị lộ:** số tài khoản, bản ghi cũ có tham số yếu, backup hoặc nhiều database dùng chung pepper.

**Salt vẫn có ích** khi pepper lộ: các bản ghi có salt riêng không dùng chung một kết quả KDF cho cùng ứng viên như trường hợp không salt hoặc dùng salt chung. Nhưng salt công khai không cản hoàn toàn dò đoán trên từng bản ghi.

Biện pháp ứng phó thường cần mạnh hơn trường hợp chỉ pepper bị lộ: cân nhắc **buộc đặt lại mật khẩu**, thu hồi phiên/token theo mức độ rủi ro, tăng giám sát chiếm tài khoản, hướng dẫn người dùng thay mật khẩu tái sử dụng ở nơi khác và đáp ứng nghĩa vụ thông báo sự cố theo chính sách/pháp luật áp dụng.

Không thể dùng một bản ghi mới với pepper mạnh hơn để **thu hồi bản dump cũ** đã nằm trong tay kẻ tấn công. Nếu mật khẩu plaintext được tìm ra từ bản dump đó và vẫn được người dùng dùng ở nơi khác, rủi ro kéo dài dù hệ thống đã đổi pepper, salt hay KDF.

## 9. Tránh biến quá trình khôi phục thành một lỗ hổng mới

Một sự cố pepper có thể dẫn đến nhiều thay đổi đồng thời: khóa, KDF, luồng đăng nhập, reset mật khẩu và phiên. Quá trình phục hồi cần tránh tạo lỗ hổng mới.

| Sai lầm khi ứng phó | Tác động | Cách hạn chế |
| --- | --- | --- |
| Chỉ thay pepper trong cấu hình và không di chuyển bản ghi | Bản ghi cũ xác minh thất bại hoặc vẫn cần khóa cũ | Lập kế hoạch rehash/reset theo phiên bản pepper |
| Để khóa cũ được dùng không giới hạn thời gian | Kéo dài cửa sổ khai thác và phụ thuộc vào secret đã lộ | Đặt thời hạn/điều kiện dừng cụ thể, buộc reset tài khoản chưa chuyển |
| Xóa khóa cũ trước khi biết bản ghi nào phụ thuộc | Khóa tài khoản hàng loạt ngoài dự kiến | Lập bản đồ key ID và phương án reset/khôi phục trước khi thu hồi, trừ tình huống cần cô lập ngay |
| Nghĩ pepper lộ là tất cả mật khẩu đã bị lộ plaintext | Đánh giá sai cơ chế tấn công, phản ứng thiếu trọng tâm | Phân loại chính xác dữ liệu và quyền bị chiếm; vẫn xử lý thận trọng khi chưa rõ |
| Nghĩ pepper chưa xuất khỏi HSM thì an toàn | Bỏ sót quyền dùng khóa trái phép qua API | Kiểm tra quyền, log và khả năng biến API khóa thành oracle |
| Đưa giá trị pepper vào log để debug | Tạo thêm nơi lộ bí mật | Chỉ ghi key ID, kết quả thao tác và mã sự cố |
| Hash lại `old_hash` bằng pepper mới rồi coi như đã đổi mật khẩu | Không tương đương hash mật khẩu gốc bằng chính sách mới; dễ gây sai logic xác minh | Rehash từ plaintext vừa xác minh hợp lệ hoặc reset an toàn |
| Dùng pepper mới nhưng tái sử dụng salt hoặc tham số lỗi thời | Bỏ lỡ cơ hội củng cố hash và tạo liên hệ không cần thiết | Tạo bản ghi mới với salt mới, KDF policy hiện hành |
| Reset qua liên kết không giới hạn lượt/thời gian | Biến quy trình khôi phục thành đường chiếm tài khoản | Token một lần, thời hạn ngắn, xác minh và giám sát |
| Không vô hiệu hóa phiên đã bị chiếm | Kẻ tấn công có thể tiếp tục dùng token dù mật khẩu đổi | Rà soát và thu hồi session/refresh token theo mức độ rủi ro |

### Đừng bỏ qua sự khác biệt giữa “xoay khóa” và “đổi mật khẩu”

**Xoay pepper** là thay secret dùng bởi hệ thống. **Đổi mật khẩu** là thay bí mật do người dùng biết. Hai thao tác không tương đương. Nếu rủi ro chỉ nằm ở pepper, việc tạo hash mới bằng pepper mới với mật khẩu hợp lệ có thể đủ cho một số tài khoản theo đánh giá sự cố. Nhưng nếu mật khẩu gốc có khả năng đã bị đoán hoặc đánh cắp, cần **mật khẩu mới**, đồng thời quản lý phiên và các dịch vụ nơi mật khẩu đó đã được dùng.

Đừng bắt người dùng tái sử dụng mật khẩu cũ nếu chính sách sự cố yêu cầu reset, và đừng gây nhầm lẫn bằng thông báo “mật khẩu của bạn đã được đổi” trong khi hệ thống chỉ **rehash cùng một mật khẩu** bằng pepper khác.

## 10. Tình huống thực hành: lộ pepper tại hệ thống đăng nhập

**Bối cảnh:** một dịch vụ dùng Argon2id, salt ngẫu nhiên riêng cho mỗi bản ghi, pepper trước KDF được lưu trong KMS. Pepper phiên bản `P-11` đang dùng cho 80% tài khoản, các bản ghi còn lại đã chuyển sang `P-12`. Một credential của dịch vụ triển khai bị lộ và có quyền gọi HMAC với `P-11`, nhưng chính sách KMS không cho xuất vật liệu khóa. Đội vận hành đồng thời thấy một hoạt động truy vấn database bất thường.

**Các câu hỏi cần trả lời:**

1. Có thể kết luận pepper chưa bị dùng trái phép chỉ vì không xuất được khóa không?
2. Cần điều tra những dấu vết nào để phân biệt lộ quyền KMS với lộ cả database hash/salt?
3. Nếu thu hồi toàn bộ quyền dùng `P-11` ngay, chuyện gì có thể xảy ra với 80% tài khoản?
4. Có được tuyên bố hệ thống đã an toàn chỉ vì bắt đầu tạo hash mới bằng `P-12` không?
5. Khi nào cần quyết định buộc reset mật khẩu và xử lý phiên đã đăng nhập?

**Phân tích:**

- Quyền gọi HMAC có thể bị lạm dụng như một **oracle**; cần thu hồi credential triển khai, giới hạn truy cập API và kiểm tra audit log của KMS. Việc không xuất được khóa giúp giảm một kiểu rủi ro nhưng không chứng minh không có khai thác.
- Cần đối chiếu log truy cập KMS, database, ứng dụng, CI/CD và đăng nhập theo cùng khoảng thời gian. Hoạt động database bất thường làm tăng mức độ quan tâm tới khả năng lộ cả hash và pepper/quyền gọi pepper.
- Nếu bản ghi `P-11` cần khóa đó để verify, vô hiệu hóa đột ngột có thể khiến tài khoản chưa chuyển không thể đăng nhập. **Khi rủi ro cao, đây có thể vẫn là lựa chọn đúng**, với cơ chế reset an toàn đã chuẩn bị.
- Chuyển **tạo hash mới** sang `P-12` chỉ bảo vệ những bản ghi thực sự dùng `P-12`; 80% bản ghi cũ vẫn cần xử lý bằng rehash hợp lệ hoặc reset.
- Khi có chứng cứ/khả năng hợp lý đối tượng tấn công có cả hash và quyền dùng pepper bị ảnh hưởng, cần cân nhắc reset bắt buộc, tăng kiểm soát đăng nhập, thu hồi phiên và thông báo theo quy trình. Nếu phát hiện ứng dụng bị xâm nhập và có thể thu thập plaintext, phạm vi cần mở rộng theo những tài khoản đã đăng nhập trong thời gian bị ảnh hưởng.

**Hướng thực hiện:** cô lập credential và máy chủ liên quan; tạo/chỉ định pepper mới an toàn; lập danh sách bản ghi theo `pepper_version`; xác định tài khoản cần reset ngay và nhóm có thể chuyển dần nếu chính sách cho phép; theo dõi tiến độ; thu hồi khóa cũ và xác minh không còn đường dùng trái phép. Cuối cùng, thực hiện đánh giá hậu sự cố để điều chỉnh quyền KMS, kiểm soát truy cập database và chiến lược phiên bản hóa pepper.

## 11. Kiểm chứng phục hồi và cải thiện lâu dài

Việc ứng phó chỉ được xem là khép lại khi hệ thống vừa **đáp ứng yêu cầu an toàn** vừa **khôi phục được xác minh hợp lệ**:

- **Khóa:** phiên bản mới được dùng để tạo các bản ghi mới; quyền với phiên bản cũ bị giới hạn/vô hiệu hóa theo kế hoạch và không còn credential bị chiếm quyền.
- **Dữ liệu:** mỗi bản ghi có thuật toán, tham số, salt và `pepper_version` nhất quán; các bản ghi gắn với pepper cũ đã được chuyển hoặc chặn cho tới khi reset.
- **Xác minh:** đăng nhập đúng/sai và MFA hoạt động theo chính sách; lỗi kho khóa không làm hệ thống tự bỏ qua lớp pepper hay rơi về cơ chế xác minh yếu.
- **Kiểm soát đăng nhập:** rate limiting, chống credential stuffing, giám sát bất thường, bảo vệ token và phiên đã được rà soát.
- **Quan sát:** có chỉ số số tài khoản còn dùng pepper cũ, thời gian chuyển đổi, số lần reset, lỗi auth và lời gọi KMS bất thường mà không ghi bí mật vào log.
- **Bản sao lưu:** hiểu rõ backup chứa phiên bản hash nào; khi khôi phục backup không được vô tình kích hoạt lại pepper bị thu hồi hoặc cơ chế xác minh cũ.
- **Chính sách tương lai:** có kế hoạch phiên bản hóa khóa, xoay khóa định kỳ/theo sự cố, quản lý quyền tối thiểu, diễn tập reset và mô phỏng sự cố KMS/DB.

Trong một số trường hợp, hệ thống có thể cần **tạm từ chối đăng nhập** của tài khoản bị ảnh hưởng để bảo vệ họ. Trạng thái phục hồi nên được công bố dựa trên bằng chứng và tiêu chí, không chỉ dựa trên việc đã phát hành cấu hình mới.

## 12. Câu hỏi tự kiểm tra

1. Vì sao **salt có thể công khai**, còn pepper phải được bảo vệ như một bí mật phía máy chủ? Hai giá trị có thay thế nhau được không?
2. Nếu chỉ pepper bị lộ nhưng chưa có bằng chứng database hash bị lộ, rủi ro khác gì so với việc **cả pepper và hash/salt** đều bị đánh cắp?
3. Vì sao đặt một pepper mới trong môi trường không tự biến hash cũ thành hash dùng pepper mới?
4. Khi nào có thể cân nhắc **rehash lúc người dùng đăng nhập hợp lệ**, và khi nào **đặt lại mật khẩu bắt buộc** thích hợp hơn?
5. Khóa được lưu trong HSM và không xuất được có bảo đảm người có credential HSM bị đánh cắp **không thể dùng khóa** không?
6. Nếu đã hash lại bằng pepper mới nhưng mật khẩu cũ có thể bị tìm ra từ database từng bị đánh cắp, tại sao vẫn có thể cần đổi mật khẩu và thu hồi phiên?
7. Những số liệu nào giúp xác nhận hệ thống không còn tài khoản âm thầm phụ thuộc pepper bị lộ?

**Ghi nhớ:** xử lý pepper bị lộ cần **phân loại phạm vi rò rỉ, cô lập quyền truy cập khóa, đánh giá nguy cơ đối với hash và plaintext, thay pepper có kiểm soát, di chuyển hoặc reset bản ghi, bảo vệ phiên và xác nhận phục hồi**. Pepper là một lớp bảo vệ bổ sung, không phải thay thế salt riêng, password KDF có chi phí phù hợp, mật khẩu khó đoán/duy nhất hay các biện pháp bảo vệ đăng nhập. Khi cả pepper và database hash đã bị xâm phạm, phải tính tới khả năng dò đoán ngoại tuyến và hậu quả kéo dài từ các bản sao dữ liệu cũ.
