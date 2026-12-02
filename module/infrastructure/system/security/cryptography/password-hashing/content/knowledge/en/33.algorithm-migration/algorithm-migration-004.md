# Rehash chủ động: nâng cấp password hash có kiểm soát mà không làm mất quyền đăng nhập

**Rehash chủ động** (*proactive password rehashing*) là việc **chủ động phát hiện các bản ghi password hash không còn đạt chính sách bảo vệ hiện hành, lập kế hoạch và kích hoạt việc tạo hash thay thế an toàn**. Mục tiêu có thể là chuyển từ một thuật toán lỗi thời sang Argon2id, tăng work factor, thay đổi phiên bản thư viện/định dạng, hoặc điều chỉnh cách quản lý pepper. Rehash chủ động không có nghĩa là cứ chạy một job quét database rồi “băm lại” mọi chuỗi hash đang lưu.

**Giới hạn nền tảng:** để tạo password hash chuẩn của một mật khẩu bằng thuật toán mới, hệ thống **cần biết mật khẩu plaintext hợp lệ ở thời điểm thực hiện phép hash**. Một digest bcrypt, PBKDF2 hoặc SHA-256 đã lưu không thể được “giải mã” thành mật khẩu gốc rồi chuyển đổi sang Argon2id. Vì thế, việc rehash chủ động phải dựa trên **những thời điểm người dùng cung cấp lại mật khẩu một cách hợp lệ** (đăng nhập, đổi mật khẩu), một **lần đặt lại mật khẩu đã xác minh quyền**, hoặc một quy trình chuyển đổi đặc thù được đánh giá riêng.

Bài thuộc chương **Migration thuật toán** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module tập trung vào cách lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh work factor, nâng cấp hash và bảo vệ luồng đăng nhập. Trọng tâm của bài này là **cách thiết kế một chiến dịch rehash chủ động**: đánh giá bản ghi hiện tại, chọn mục tiêu bảo mật, quyết định trigger, thực hiện với salt mới, chống race condition, giám sát tiến độ và xử lý an toàn các tài khoản không hoạt động.

> **Rehash đúng nghĩa:** `newHash = PasswordKDF(plaintextPassword, freshSalt, approvedParameters)`. Nếu chỉ có `oldHash`, không thể thay nó bằng hash chuẩn của cùng plaintext mà không có thêm một bước người dùng cung cấp và chứng minh mật khẩu.

## 1. Vì sao cần rehash thay vì giữ nguyên hash mãi mãi?

Password KDF làm mỗi phép đoán mật khẩu ngoại tuyến trở nên tốn tài nguyên. Tuy nhiên, cấu hình từng được chấp nhận có thể trở nên quá yếu khi phần cứng và năng lực tấn công thay đổi, hoặc khi hệ thống đã phát hiện thuật toán cũ không còn phù hợp.

Ví dụ, một ứng dụng có thể đã trải qua các thế hệ:

~~~text
Thế hệ 1: SHA-256(password)                  # Sai cho mật khẩu con người
Thế hệ 2: PBKDF2-HMAC-SHA256, salt, ít vòng  # Có KDF nhưng cost cũ
Thế hệ 3: bcrypt, salt, cost được phê duyệt  # Có giới hạn 72 byte cần quản lý
Thế hệ 4: Argon2id, salt mới, m/t/p hiện hành
~~~

Việc tồn tại bản ghi ở nhiều thế hệ tạo ra **mức bảo vệ không đồng đều**. Khi database bị sao chép, kẻ tấn công có thể ưu tiên những tài khoản có hash nhanh hoặc work factor thấp. Vì thế ứng dụng cần:

- **Ngừng tạo thêm hash yếu** bằng việc cập nhật API tạo hash cho credential mới.
- **Xác minh được bản ghi cũ** trong giai đoạn chuyển đổi có kiểm soát.
- **Tạo hash thay thế** khi có plaintext hợp lệ, bằng salt CSPRNG mới và chính sách hiện hành.
- **Giảm dần số bản ghi cũ**, có chiến lược riêng với tài khoản lâu không đăng nhập.
- **Loại bỏ đường hỗ trợ thuật toán cũ** khi không còn bản ghi phải verify và chính sách cho phép.

Rehash chủ động không chỉ là tăng một con số iterations. Đó là **migration của dữ liệu credential và hành vi xác thực**, đòi hỏi khả năng tương thích, tính nhất quán và rollback an toàn.

## 2. Phân biệt rehash chủ động, rehash lười và đổi mật khẩu

| Khái niệm | Khi nào xảy ra? | Có cần plaintext? | Mật khẩu người dùng có đổi không? |
|---|---|---|---|
| **Rehash lười** (*lazy / opportunistic rehash*) | Khi người dùng đăng nhập hợp lệ và hash cần nâng cấp | **Có**: mật khẩu vừa verify đúng | Thường **không**, nếu giữ nguyên encoding policy |
| **Rehash chủ động** (*proactive rehash program*) | Hệ thống **lập kế hoạch và kích hoạt** cơ hội nâng cấp qua login/change/reset, đánh dấu bản ghi cần xử lý và theo dõi tiến độ | **Có** cho bước tạo hash thay thế | Có thể không, nếu plaintext cũ được xác minh và vẫn an toàn |
| **Đổi mật khẩu** (*password change*) | Người dùng đã có quyền và đặt bí mật mới | **Có**: mật khẩu mới | **Có**, theo chính sách |
| **Đặt lại mật khẩu** (*password reset*) | Người dùng chứng minh quyền khôi phục và đặt bí mật mới | **Có**: mật khẩu mới | **Có** |
| **Force reset** | Hệ thống yêu cầu người dùng phải đặt bí mật mới trước khi có quyền đầy đủ | **Có** khi hoàn tất reset | **Có** |
| **Đóng gói/double-hash hash cũ** | Chỉ xử lý dữ liệu hash sẵn có bằng lớp khác | Không nhất thiết | **Không**; không phải rehash chuẩn của plaintext |

**Chủ động** mô tả **cách tổ chức và kích hoạt kế hoạch nâng cấp**, không xóa ràng buộc toán học của password hash một chiều. Một hệ thống có thể chủ động báo chính sách mới, đưa người dùng tới luồng xác thực an toàn hoặc buộc reset theo rủi ro; nhưng không thể tự ý tuyên bố tất cả hash đã được chuyển sang Argon2id chỉ sau một đêm nếu nó không có plaintext.

### Ví dụ phân biệt

~~~text
old = bcrypt(P, salt_old, cost_old)

ĐÚNG:
  P được người dùng nhập trong luồng hợp lệ
  bcrypt.verify(P, old) == true
  new = Argon2id(P, salt_new, m, t, p)

KHÔNG PHẢI chuyển đổi chuẩn:
  new = Argon2id(bytes(old), salt_new, m, t, p)
~~~

Biểu thức thứ hai tạo hash của **chuỗi hoặc byte hash cũ**, không phải hash của mật khẩu `P`. Nó đòi hỏi một giao thức verify đặc thù dùng cả hai lớp, và có các giới hạn/bề mặt tấn công riêng. Không được lặng lẽ dùng nó thay thế cho việc migration đúng.

## 3. Mục tiêu bảo mật và mô hình đe dọa

Một chiến dịch rehash nên bắt đầu từ câu hỏi: **rủi ro nào đang được giảm?**

| Rủi ro | Rehash giúp gì? | Không tự giải quyết điều gì? |
|---|---|---|
| Database hash bị lộ trong tương lai | Bản ghi **mới** dùng KDF/cost/salt mạnh hơn | Bản sao hash **cũ** đã bị lấy trước khi migration |
| Hash cũ dùng thuật toán nhanh/không salt | Sau khi thay thế, xác minh dựa trên KDF đúng | Khả năng mật khẩu đã bị đoán từ bản sao cũ |
| Mật khẩu yếu hoặc bị lộ | Tăng chi phí đoán trên hash mới | Không làm bí mật **đã bị biết** trở thành bí mật |
| Tái sử dụng mật khẩu ở dịch vụ khác | Hash lưu trữ hiện tại khó bị dò offline hơn | Đối thủ vẫn có thể dùng plaintext đã lộ ở nơi khác |
| Đăng nhập bằng mật khẩu bị đánh cắp | Không trực tiếp ngăn nếu đối thủ biết plaintext | Cần MFA, rate limit, phát hiện bất thường, quản lý phiên |
| Bộ phận hỗ trợ bypass MFA/recovery | Không trực tiếp bảo vệ quy trình support | Cần policy khôi phục và phê duyệt phù hợp |
| CPU/RAM quá tải do KDF | Không giải quyết bằng việc tăng cost đơn lẻ | Cần rate limit, KDF semaphore và capacity planning |

Nếu nguyên nhân triển khai là **password hash cũ đã bị sao chép**, chỉ rehash cùng plaintext có thể không đủ. Đối thủ vẫn có bản sao cũ để thử offline. Nếu họ tìm được `P` từ bản sao ấy và người dùng vẫn dùng `P`, hash mới mạnh đến đâu cũng không ngăn việc dùng `P` để thử đăng nhập online hoặc trên dịch vụ khác. **Trường hợp mật khẩu có nguy cơ bị biết cần xem xét buộc đổi bí mật thực sự**, kết hợp quản lý phiên và MFA.

## 4. Kiểm kê bản ghi trước khi thiết kế chiến dịch

Muốn chủ động, hệ thống phải biết **mình đang có loại hash nào**. Một số record legacy có thể không chứa đầy đủ metadata; không nên tự suy ra cấu hình chỉ từ độ dài chuỗi digest.

### Những dữ liệu cần kiểm kê

- Thuật toán: Argon2id, bcrypt, scrypt, PBKDF2-HMAC hoặc dạng legacy không được khuyến nghị.
- Phiên bản/định dạng: PHC string, Modular Crypt Format, schema tự định nghĩa.
- Tham số: `m/t/p`, cost, `N/r/p`, PRF/iterations/`dkLen`.
- Salt: có hay không, độ dài, cách biểu diễn, tính độc lập giữa record.
- Encoding/Unicode policy: raw UTF-8, NFC hoặc quy tắc legacy.
- Pepper policy/version: nếu có, khóa được quản lý và cách verify cũ.
- Tuổi credential/credential version, lần xác thực gần nhất, trạng thái vô hiệu hoặc buộc reset.
- Rủi ro theo nhóm: account đặc quyền, tài khoản không hoạt động lâu, tài khoản nghi bị chiếm.

**Kiểm kê không cần đọc mật khẩu plaintext**, không cần xuất danh sách hash ra laptop cá nhân và không cần gửi hash thật cho nhà cung cấp. Các kết quả tổng hợp theo thuật toán/cost/nhóm rủi ro thường đủ cho việc lập kế hoạch.

### Ví dụ phân nhóm

| Nhóm | Tình trạng | Hướng xử lý phù hợp |
|---|---|---|
| A | Argon2id đúng policy hiện hành | Không rehash không cần thiết |
| B | Argon2id cũ, memory/time cost thấp | Rehash khi có plaintext hợp lệ, ưu tiên theo rủi ro |
| C | bcrypt/PBKDF2/scrypt hợp lệ nhưng cần đổi chuẩn | Verify legacy qua allowlist rồi rehash |
| D | Hash nhanh không salt hoặc metadata không xác định | Đánh giá rủi ro cao; có thể yêu cầu reset thay vì chấp nhận lâu dài |
| E | Tài khoản không đăng nhập nhiều tháng | Đánh dấu cần nâng cấp và kích hoạt flow an toàn tại lần tiếp theo |
| F | Hash liên quan sự cố đã xác nhận lộ plaintext hoặc nghi ATO | Ưu tiên **rotation của plaintext**, không chỉ nâng cost |

Khi kiểm kê, lưu ý **thời gian không hoạt động** khác với **thời gian của mật khẩu**. Một account không đăng nhập trong một năm vẫn có thể có phiên hoặc API token khác đang hoạt động; cần xét mọi đường truy cập.

## 5. Chọn chính sách mục tiêu và định dạng lưu

Chính sách mới cần mô tả **bản ghi sẽ được tạo như thế nào** và **các bản ghi cũ còn được xác minh ra sao**.

| Thành phần | Chính sách cần quy định |
|---|---|
| Thuật toán mới | Ví dụ Argon2id hoặc thuật toán được tổ chức phê duyệt |
| Salt | CSPRNG mới cho **mỗi lần tạo hash**, thường do thư viện cấp cao tự sinh |
| Work factor | Tham số đã benchmark trên hạ tầng thật |
| Định dạng | PHC hoặc format/schema tự mô tả có version |
| Encoding | UTF-8/normalization policy có version |
| Pepper | Có/không, key version và kế hoạch rotation nếu dùng |
| Legacy verify | Danh sách thuật toán/cost cũ được phép, ngày kết thúc hỗ trợ |
| Quy tắc rehash | Điều kiện nào đánh dấu bản ghi cần nâng cấp |
| Quy tắc cạnh tranh | CAS/credential version và hành vi khi conflict |
| Bắt buộc reset | Khi nguy cơ plaintext bị biết hoặc không thể verify legacy an toàn |

### Không có một cost tương đương giữa mọi thuật toán

| KDF | Cách mô tả chi phí | Ghi chú khi chuyển đổi |
|---|---|---|
| **Argon2id** | Memory `m`, time `t`, parallelism `p` | Memory-hard, giới hạn số tác vụ đồng thời |
| **bcrypt** | Cost theo cơ chế tăng hàm mũ | Nhiều triển khai chỉ xử lý **72 byte đầu** của password |
| **scrypt** | `N/r/p`, `dkLen` | Memory-hard, áp lực CPU/RAM tùy cấu hình |
| **PBKDF2-HMAC** | PRF, iterations, `dkLen` | Chủ yếu tốn CPU, không tương đương memory hardness |

Không thể nói “bcrypt cost 12 bằng Argon2id t 3” mà không có phép đo và đánh giá cụ thể. Cost mới phải được lựa chọn theo hướng dẫn/tài liệu kỹ thuật được tổ chức áp dụng, benchmark latency/CPU/RAM thực tế và giới hạn tải.

### Định dạng tự mô tả

Một ví dụ Argon2id PHC dạng sơ đồ:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
~~~

Chuỗi này là **placeholder minh họa**, không phải hash hợp lệ. Metadata KDF nằm trong chuỗi để verify theo tham số đã dùng. Những thứ như `encodingPolicyId` hoặc `pepperKeyVersion` có thể cần trường metadata **bên ngoài chuỗi PHC** tùy thư viện và kiến trúc.

## 6. Chiến lược kích hoạt rehash chủ động

Không nên chọn một chiến lược duy nhất cho mọi nhóm tài khoản. Có thể phối hợp nhiều cơ hội:

### 6.1. Khi người dùng đăng nhập thành công

Đây thường là cơ hội thuận lợi: plaintext password đã được gửi qua TLS, verifier đã kiểm tra nó theo hash cũ và ứng dụng có thể tạo hash mới.

~~~text
1. Đọc credential/version hiện tại.
2. Verify mật khẩu theo thuật toán, salt và cost của bản ghi cũ.
3. Hoàn tất điều kiện xác thực/account/MFA theo policy.
4. Nếu cần nâng cấp: hash plaintext vừa xác minh bằng policy mới, salt mới.
5. CAS cập nhật bản ghi nếu version chưa thay đổi.
6. Không coi rehash đã hoàn tất nếu CAS thất bại.
~~~

Đường này được gọi là *rehash khi đăng nhập*; chương trình trở nên **chủ động** khi có chính sách phủ sóng, theo dõi các tài khoản chưa được nâng cấp, ưu tiên nhóm rủi ro và xử lý tài khoản không còn đăng nhập.

### 6.2. Khi người dùng chủ động đổi mật khẩu

Nếu người dùng chọn một plaintext password mới, **luôn tạo hash mới theo chính sách hiện hành**. Không tiếp tục tạo bcrypt/PBKDF2 legacy chỉ vì record trước đây thuộc thuật toán đó.

Đây đồng thời là cơ hội chuyển thuật toán và, quan trọng hơn, **đổi bí mật thực sự**. Luồng change cần xác thực lại theo rủi ro và áp dụng MFA phù hợp.

### 6.3. Khi người dùng hoàn tất đặt lại mật khẩu

Sau khi token reset/recovery được xác minh với TTL, purpose và single-use, mật khẩu mới phải được hash bằng policy hiện hành với salt mới. Kiểm tra lại quyền reset ở transaction cuối và xử lý phiên/token cũ theo chính sách.

### 6.4. Chiến dịch mời hoặc yêu cầu người dùng nâng cấp

Với tài khoản cũ hiếm khi đăng nhập, ứng dụng có thể gửi **thông báo qua kênh tin cậy** hoặc hiển thị yêu cầu tại lần truy cập tiếp theo:

- Khuyến khích đăng nhập lại để rehash nếu hash cũ đủ an toàn cho giai đoạn chuyển đổi.
- Buộc đổi mật khẩu nếu có căn cứ rằng plaintext có thể đã bị lộ hoặc hash legacy quá yếu.
- Dùng recovery flow thay vì tự đặt password mới cho người dùng.
- Có đường hỗ trợ phù hợp khi đã mất MFA/email, không tạo bypass support.

Một **job chạy nền quét database** có thể **đánh dấu record cần rehash, lên lịch thông báo hoặc quyết định force reset**. Nó **không thể tự tạo Argon2id hash đúng của password cũ chỉ từ digest**.

## 7. Thiết kế một vòng đời migration dễ quan sát

~~~mermaid
flowchart TD
    A["Kiểm kê thuật toán/cost của credential"] --> B["Chốt policy mới và nhóm rủi ro"]
    B --> C["Ngừng tạo hash legacy"]
    C --> D["Bật verifier legacy có giới hạn"]
    D --> E{"Có plaintext hợp lệ từ luồng được phép?"}
    E -->|Có, login/change/reset| F["Verify quyền + các yếu tố theo policy"]
    F --> G{"Bản ghi có cần rehash?"}
    G -->|Không| H["Tiếp tục xác thực bình thường"]
    G -->|Có| I["Tạo hash mới với fresh salt/cost mới"]
    I --> J["CAS credential_version trong DB"]
    J --> K{"Commit thành công?"}
    K -->|Có| L["Đánh dấu migrated, ghi metric không nhạy cảm"]
    K -->|Không| M["Bỏ hash tạm, không ghi đè credential mới"]
    E -->|Chưa có| N["Đánh dấu pending / liên hệ hoặc yêu cầu reset theo rủi ro"]
    N --> O["Chờ người dùng xác thực/hoàn tất recovery"]
    O --> E
    L --> P["Theo dõi phủ sóng và loại bỏ legacy khi đủ điều kiện"]
    M --> P
    H --> P
~~~

Sơ đồ cho thấy hai lớp: **hệ thống chủ động điều phối** và **bước hash thực sự chỉ xảy ra khi có plaintext hợp lệ**. Không có mũi tên nào đi thẳng từ “đọc old hash” tới “tạo hash chuẩn của plaintext” khi chưa xác minh người dùng.

## 8. Mô hình trạng thái theo từng credential

Một trường `needs_rehash` đơn lẻ có thể hữu ích, nhưng không nên trở thành nguồn sự thật duy nhất nếu nó có thể bị stale.

~~~text
account_credential:
  account_id
  encoded_password_hash
  encoding_policy_id
  pepper_key_version            # nếu có
  credential_version
  password_changed_at
  account_security_epoch

rehash_policy_decision:
  account_id
  observed_credential_version
  target_policy_version
  decision_reason_code
  decision_state                # pending / not_needed / completed / reset_required
  evaluated_at
~~~

Đây là **schema khái niệm**, không phải bảng bắt buộc. Khi đọc record, server vẫn phải **đối chiếu metadata thật với policy hiện hành**, vì một flag `completed` từ chiến dịch trước có thể không còn đúng sau khi policy lại đổi.

### Các trạng thái quan trọng

| Trạng thái | Ý nghĩa | Có được coi là đã chuyển đổi? |
|---|---|---|
| `NOT_NEEDED` | Hash đã đáp ứng policy hiện hành | Có, xét theo policy đó |
| `PENDING` | Bản ghi cần nâng cấp, chưa có plaintext hợp lệ | **Chưa** |
| `IN_PROGRESS` | Đang tạo hash mới ngoài transaction | **Chưa** |
| `COMPLETED` | Hash mới đã commit và metadata đúng | Có |
| `CONFLICT` | CAS thất bại vì credential đổi đồng thời | Không tính công việc vừa thử là thành công |
| `RESET_REQUIRED` | Cần mật khẩu mới hoặc recovery trước khi cấp quyền đầy đủ | Không tự động thành completed |
| `BLOCKED_FOR_REVIEW` | Hash/migration có bất thường cần thẩm định | Không |

Không xóa trạng thái `RESET_REQUIRED` khi **chỉ gửi email**, hay đánh dấu `COMPLETED` ngay sau khi gọi `hash()` nhưng DB chưa commit.

## 9. Thuật toán xác minh cũ phải tiếp tục hoạt động có kiểm soát

Đường login cần khả năng verify legacy theo **salt, thuật toán và cost đã lưu**, đồng thời giới hạn những kiểu hash được chấp nhận:

~~~text
if hash starts with approved Argon2id format:
    verify with Argon2id library using stored m/t/p and salt
else if approved bcrypt format:
    verify with bcrypt library using stored cost and salt
else if approved PBKDF2 record:
    verify with stored PRF/iterations/salt/dkLen
else if approved scrypt record:
    verify with stored N/r/p/salt/dkLen
else if explicitly supported legacy algorithm:
    verify only within narrowly documented transition policy
else:
    fail closed / require controlled recovery
~~~

**Không để client chỉ định thuật toán/cost khi verify**. Metadata lấy từ record của server cũng cần được validate theo schema và allowlist; một chuỗi hash hỏng hoặc tham số quá lớn không được làm server cấp phát RAM vô hạn.

Với legacy hash nhanh không salt, hỗ trợ verify có thể cần thiết trong giai đoạn ngắn để người dùng còn đăng nhập và chuyển đổi, nhưng **không được tạo bản ghi legacy mới**. Nếu hash có nguy cơ đã bị lộ, chính sách có thể buộc reset thay vì kéo dài sử dụng cùng plaintext.

### Không tự so digest bằng cách dừng ở byte đầu khác

Nếu phải verify KDF mức thấp, hãy dùng API so sánh timing-safe như `hmac.compare_digest` hoặc primitive tương đương sau khi đã kiểm tra format/độ dài phù hợp. Các thư viện hasher cấp cao thường cung cấp `verify`; ưu tiên sử dụng chúng.

**Timing-safe digest comparison không khiến toàn bộ endpoint constant-time**: nhánh hash legacy/Argon2id, account có/không tồn tại, latency KDF khác nhau và các query DB vẫn cần kiểm soát account enumeration và rate limiting ở mức hệ thống.

## 10. Ví dụ Python: phát hiện policy lệch và rehash có điều kiện

Ví dụ dùng `argon2-cffi`. Nó **minh họa một nhánh Argon2id hiện hành và việc rehash Argon2id cũ sang cấu hình mới**; nếu chuyển từ bcrypt/PBKDF2/scrypt sang Argon2id, phải có thêm verifier cũ được cho phép.

~~~python
from dataclasses import dataclass
from argon2 import PasswordHasher, Type, exceptions

# Tham số chỉ minh họa; cần benchmark theo hệ thống thực.
CURRENT = PasswordHasher(
    type=Type.ID,
    time_cost=3,
    memory_cost=65536,  # KiB
    parallelism=1,
    hash_len=32,
    salt_len=16,
)


@dataclass(frozen=True)
class Credential:
    account_id: str
    encoded_hash: str
    encoding_policy: str
    version: int


def verified_argon2id(stored: Credential, candidate: str) -> bool:
    # Bản ghi phải được validate format, thuật toán và cost trước đó.
    # Đây là ví dụ chỉ cho trường hợp encoding policy cũ trùng hiện hành.
    try:
        return CURRENT.verify(stored.encoded_hash, candidate)
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False


def try_proactive_rehash_after_auth(
    stored: Credential,
    valid_plaintext: str,
    fully_authenticated: bool,
    credential_repository,
) -> bool:
    if not fully_authenticated:
        return False

    if stored.encoding_policy != "utf8_nfc_v1":
        # Không đổi ngầm ngữ nghĩa mật khẩu trong ví dụ này.
        return False

    if not CURRENT.check_needs_rehash(stored.encoded_hash):
        return False

    # Hash tạo salt mới; KHÔNG giữ transaction DB trong lúc tính KDF.
    replacement = CURRENT.hash(valid_plaintext)

    # Điều kiện version ngăn request cũ ghi đè password mới.
    return credential_repository.compare_and_swap_password_hash(
        account_id=stored.account_id,
        expected_version=stored.version,
        replacement_hash=replacement,
        encoding_policy="utf8_nfc_v1",
    )
~~~

**Hợp đồng của ví dụ:**

- `valid_plaintext` phải là plaintext đã được **verify đúng** theo credential bản ghi `stored` trong luồng xác thực hợp lệ; **không** lấy từ request chưa được xác minh rồi gọi thẳng hàm rehash.
- `fully_authenticated` chỉ minh họa kết quả xác thực hoàn tất (bao gồm MFA khi policy yêu cầu), không phải cờ do client gửi.
- Repository là một interface minh họa; thao tác compare-and-swap phải **tăng version nguyên tử**, kiểm tra trạng thái account phù hợp và xử lý conflict.
- Hàm này chỉ xét policy Argon2id; việc kiểm tra hash cũ thuộc thuật toán nào và có được chấp nhận không phải do lớp verifier quyết định.
- Ở triển khai thật phải có **giới hạn tác vụ KDF đồng thời**, rate limit và chính sách xử lý lỗi hạ tầng.

Không dùng `check_needs_rehash()` như một bước xác minh mật khẩu. Nó chỉ kiểm tra metadata của hash so với tham số hasher hiện hành; một hash “cần rehash” **không chứng minh** người dùng vừa nhập đúng password.

## 11. Mã giả điều phối nhiều thuật toán

Đây là luồng nghiệp vụ minh họa đầy đủ hơn cho bcrypt/PBKDF2/scrypt/Argon2id:

~~~text
function loginAndMaybeUpgrade(identifier, submittedPassword, context):
    enforceInputLimitsAndRateLimit(identifier, context)
    account, credential = lookupAccountAndCredential(identifier)
    record = credential if account else approvedDummyCredential
    requireAllowedAlgorithmAndBoundedCost(record)

    withBoundedKdfPermit():
        matches = approvedVerifierFor(record.algorithm).verify(
            record,
            encodeByStoredPasswordPolicy(submittedPassword, record)
        )

    if not account or not matches or not accountMayAuthenticate(account):
        return genericLoginFailure()

    partialAuth = startRestrictedAuthenticationState(account)
    if account.requiresMfa:
        requireSuccessfulMfaWithBoundedChallenge(partialAuth)

    # Xác thực và trạng thái account/security epoch phải hợp lệ tại thời điểm cấp quyền.
    requireCurrentAccountPolicyAllowsSession(account)

    if migrationPolicy.requiresNewPlaintextSecret(record):
        # Rủi ro mật khẩu đã lộ: không chỉ rehash cùng password.
        markResetRequiredAndUseRestrictedRecoveryFlow(account)
        return restrictedNextStep()

    if migrationPolicy.needsRehash(record):
        withBoundedMigrationKdfPermit():
            replacement = currentHasher.hash(
                encodeByApprovedTargetPolicy(submittedPassword)
            )   # Salt CSPRNG mới.

        result = credentialStore.compareAndSwap(
            accountId = account.id,
            expectedCredentialVersion = record.version,
            expectedAccountSecurityState = allowedStateForMigration,
            newHash = replacement,
            newPolicyVersion = currentPolicy.version
        )

        if result == CONFLICT:
            # Credential có thể đã được đổi; tuyệt đối không ghi đè.
            discardReplacement()
            recheckSecurityStateBeforeIssuingSession()
        else if result == COMMITTED:
            recordMigrationMetricWithoutSecrets()

    return issueSessionOnlyIfAllCurrentChecksPass()
~~~

Mã giả phân biệt **trạng thái xác thực** và **trạng thái rehash**. Khi rehash thất bại vì CAS conflict, không được xem password cũ là còn hợp lệ cho việc cấp một phiên mới nếu credential hoặc security epoch đã thay đổi. Nếu migration KDF bị lỗi tài nguyên, chính sách cần chọn rõ **từ chối/điều phối retry/tiếp tục phiên đã xác thực** tùy rủi ro, chứ không bỏ qua kiểm tra mật khẩu hay MFA.

### Câu hỏi thiết kế quan trọng: rehash trước hay sau MFA?

Vì phải verify password trước khi biết người dùng có cần MFA tiếp hay không, nhưng **tạo thêm hash mới** có thể được hoãn cho tới khi đã hoàn tất toàn bộ bước xác thực. Cách này giảm số lần rehash do người chỉ biết mật khẩu nhưng không có MFA, và tránh cập nhật credential khi chưa đạt assurance yêu cầu. Mỗi sản phẩm cần chọn vị trí dựa trên chính sách; **không được tạo full session trước MFA chỉ để hoàn thành rehash**.

## 12. Cập nhật nguyên tử bằng CAS và tránh stale write

Rehash thường đòi hỏi KDF nặng, vì vậy không nên giữ transaction hoặc khóa DB suốt thời gian tính Argon2id. Thực hiện:

1. Đọc credential cùng `credential_version`.
2. Verify password hợp lệ từ hash cũ.
3. Hash bằng policy mới **ngoài transaction** trong suất tài nguyên được giới hạn.
4. Trong transaction ngắn, cập nhật có điều kiện nếu credential version và trạng thái bảo mật không thay đổi.
5. Nếu conflict, bỏ hash tạm và không ghi đè.

Ví dụ SQL:

~~~sql
UPDATE account_credentials
SET encoded_password_hash = :new_encoded_hash,
    encoding_policy_id = :new_encoding_policy,
    credential_version = credential_version + 1,
    password_hash_policy_version = :new_policy_version
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND password_hash_policy_version = :observed_policy_version;
~~~

Nếu update ảnh hưởng **0 dòng**, có thể credential đã thay đổi. Không gọi lần nữa với điều kiện trống và không tự đặt lại version để “ghi bằng được”. Trong môi trường nhiều bảng/dịch vụ, còn cần kiểm tra account state và xử lý outbox/metric sau commit.

### Race condition kinh điển

~~~text
T1: Request A login bằng password P_old, verify thành công.
T2: Request B reset password thành P_new và commit version=8.
T3: Request A tính xong Argon2id(P_old, salt_new).
T4: Nếu A update không điều kiện -> hồi sinh password cũ.
T5: Nếu A update WHERE version=7 -> 0 dòng, không ghi đè.
~~~

**CAS không phải biện pháp duy nhất**: phiên và token được cấp sau đó vẫn phải xét account security epoch/credential version mới nhất, nhất là khi reset xảy ra trong lúc đăng nhập.

## 13. Không tự biến hash cũ thành hash mới bằng double hashing

Một đề xuất thường xuất hiện khi muốn “migrate ngay toàn bộ database”:

~~~text
oldHash = PBKDF2(password, oldSalt, oldIterations)
wrapped = Argon2id(oldHash, newSalt, newParameters)
~~~

**Kết quả này không phải** `Argon2id(password, newSalt, ...)`. Để verify, server phải tái tạo `oldHash` trước, rồi áp dụng Argon2id lên kết quả; cả legacy KDF và phiên bản salt/cost của nó vẫn cần được giữ trong giao thức.

Vì sao không nên gọi nó là migration hoàn tất?

- Nếu **bản sao oldHash đã bị đánh cắp trước đó**, đối thủ vẫn tấn công offline trên **oldHash cũ** với work factor cũ. Bọc dữ liệu mới không xóa bản sao bị lộ.
- Nếu không có cơ chế version hóa/verify rõ, backend có thể chấp nhận sai format, làm hỏng tài khoản hoặc vô tình mở đường downgrade.
- Các quy tắc encoding, mật khẩu bị cắt 72 byte bởi bcrypt hoặc prehash legacy vẫn được kế thừa.
- Pepper/khóa phụ trợ và salt của các lớp khác nhau cần được phân biệt.
- Lớp mới có thể tăng chi phí với kẻ chỉ đánh cắp database mới trong **một số mô hình**, nhưng không tương đương chuyển chuẩn plaintext KDF và phải được đánh giá riêng.

**Không tự xây cơ chế double-hash để tránh yêu cầu người dùng đăng nhập/đặt lại mật khẩu**. Nếu tổ chức có lý do đặc biệt phải dùng lớp bọc tạm thời, cần giao thức đã được thẩm định, metadata đầy đủ, điều kiện kết thúc và ngôn ngữ báo cáo chính xác rằng bản ghi vẫn có phụ thuộc legacy.

## 14. Tài khoản lâu không hoạt động: nút thắt của rehash chủ động

Phần lớn chương trình rehash theo login có **đường cong phủ sóng chậm lại**: các tài khoản đăng nhập hàng ngày được nâng cấp sớm, còn account không hoạt động có thể giữ hash cũ rất lâu.

Những lựa chọn cần cân nhắc:

| Biện pháp | Khi nào thích hợp? | Đánh đổi |
|---|---|---|
| Đợi lần login tiếp theo rồi rehash | Hash cũ đủ an toàn trong giai đoạn chuyển tiếp | Không có tiến độ với account inactive |
| Thông báo mời login/đổi password | Muốn rút ngắn thời gian tồn tại của hash cũ | Email có thể không đến, tránh tạo phishing |
| Bắt reset ở lần đăng nhập tiếp theo | Hash không đạt mức rủi ro cho phép hoặc mật khẩu có thể bị lộ | Tăng support và cần recovery đáng tin |
| Giới hạn quyền account inactive tới khi hoàn tất policy | Account quyền cao hoặc sự cố rủi ro | Có nguy cơ khóa oan, cần đường khôi phục |
| Vô hiệu hóa/đóng account hết hạn theo chính sách | Account không còn giá trị nghiệp vụ | Cần xử lý dữ liệu, quyền người dùng và luật áp dụng |
| Bulk hash lại từ oldHash | **Không phải migration chuẩn** | Vẫn không có plaintext; không dùng làm KPI rehash hoàn tất |

### Tránh “reset spam”

Không tự gửi hàng nghìn link reset vô hạn chỉ vì job quét thấy `needsRehash=true`. Có quota, cooldown, dedupe và thông báo qua kênh chính thức. Một người dùng không hoạt động không có nghĩa email còn thuộc quyền của họ; tránh chuyển quyền khôi phục sang email/điện thoại mới do người lạ cung cấp.

### Với account đặc quyền

Có thể quy định thời hạn ngắn hơn cho việc nâng cấp hash và buộc reauthentication mạnh, nhưng quyết định phải tính cả **khả năng khôi phục khi mất MFA**. Không tạo lối tắt cho support tắt MFA bằng thông tin cá nhân chỉ để đạt KPI migration.

## 15. Migration từ bcrypt: lưu ý 72 byte và dữ liệu legacy

Nhiều thư viện bcrypt truyền thống chỉ xử lý **72 byte đầu vào**, không phải 72 ký tự hiển thị. Ví dụ cùng 72 byte đầu và khác phần đuôi có thể tạo cùng kết quả verify ở một số triển khai.

Nếu người dùng tạo mật khẩu dài vượt 72 byte trong một hệ thống cũ, quy trình:

~~~text
bcrypt.verify(submittedFullPassword, legacyHash) == true
-> Argon2id.hash(submittedFullPassword)
~~~

có thể chuyển sang một plaintext password **khác với phần bí mật mà bcrypt thực sự xác minh**. Đó là một điểm cần đánh giá: backend không thể suy ngược plaintext mà người dùng ban đầu có ý định dùng từ hash bcrypt đã cắt.

Các biện pháp khả thi tùy quy trình:

- Xác định hành vi thư viện bcrypt đã dùng ở thời điểm tạo hash.
- Phân biệt byte length với số ký tự/UTF-16 code unit.
- Với record legacy có rủi ro truncation hoặc encoding không chắc chắn, yêu cầu **người dùng đặt mật khẩu mới có chủ ý**, xác minh quyền và thông báo rõ.
- Không tự prehash mật khẩu bằng SHA-256 để tránh 72 byte nếu chưa có giao thức được phê duyệt và version hóa.
- Sau khi chuyển sang Argon2id, cho phép passphrase phù hợp với chính sách byte/Unicode và ngân sách KDF.

**Không thay chính sách verify legacy một cách đột ngột** làm khóa người dùng cũ. Mục tiêu là đưa họ sang một bí mật mới rõ ràng, không kéo dài behavior yếu hay giả vờ rằng mật khẩu cũ đã có độ dài như người dùng nghĩ.

## 16. Unicode/encoding: rehash có thể làm thay đổi chính mật khẩu

Giả sử ứng dụng cũ hash `UTF8(rawPassword)`, còn chính sách mới muốn `UTF8(NFC(rawPassword))`. Hai chuỗi nhìn giống có thể có byte khác nhau:

~~~text
"é" dạng dựng sẵn:       U+00E9          -> C3 A9
"e" + dấu kết hợp:       U+0065 U+0301   -> 65 CC 81
~~~

Nếu chỉ nâng work factor, rehash thường nên **giữ cùng encoding policy** để không đổi tập mật khẩu được chấp nhận ngoài ý muốn.

Nếu đồng thời muốn đổi normalization:

1. Đọc `encodingPolicyId` của bản ghi cũ.
2. Verify mật khẩu người dùng theo **policy cũ**.
3. Đánh giá tập các chuỗi tương đương bị thay đổi khi chuyển NFC/NFKC.
4. Xác định có cần người dùng xác nhận hoặc chủ động đặt password mới hay không.
5. Hash bằng salt mới và policy đã phê duyệt, lưu version tương ứng.
6. Có kế hoạch cho account legacy thiếu metadata và không thể verify chắc chắn.

**Không thử lần lượt raw, trim, lowercase, NFC và NFKC chỉ để làm verify thành công.** Nó mở rộng tập password được chấp nhận, gây nhiều phép KDF tốn kém, lộ khác biệt timing và làm không thể xác định bản ghi thuộc policy nào.

## 17. Pepper/KMS: di chuyển khóa và thuật toán không phải một thao tác

Nếu hệ thống dùng **pepper** hoặc thao tác HMAC qua KMS/HSM, chương trình rehash cần biết cách xác minh bản ghi theo **phiên bản khóa cũ** và tạo hash theo **phiên bản khóa mới**, nếu chính sách yêu cầu.

| Tình huống | Quy tắc vận hành |
|---|---|
| Pepper chỉ lưu bên ngoài database | Tách quyền quản lý, không đưa pepper vào hash record |
| Old pepper còn hoạt động trong giai đoạn migrate | Chỉ cho verifier được ủy quyền sử dụng theo phiên bản record |
| Pepper bị lộ | Đánh giá phạm vi hash liên quan; có thể cần rotation và reset theo nguy cơ |
| KMS/HSM không khả dụng | **Không bỏ pepper** rồi tạo bản ghi “tạm” không được bảo vệ |
| Pepper mới nhưng hash cũ không thể verify | Dùng quy trình recovery/reset theo mức assurance thích hợp |
| Thư viện thay giao thức dùng pepper | Cần đánh giá byte encoding, thứ tự HMAC/KDF và kế hoạch tương thích |

**Không mặc định mỗi API Argon2id cấp cao đều hỗ trợ mọi cơ chế pepper**, hoặc rằng key giữ trong secret manager chắc chắn không bao giờ xuất hiện trong memory ứng dụng. Nếu API trả raw secret cho tiến trình, heap/core dump có thể chứa nó.

Thay thuật toán KDF và xoay pepper cùng lúc làm tăng độ phức tạp: khó xác định lỗi xác minh do tham số, key version hay Unicode. Nên tách thành các bước nếu được phép về bảo mật; nếu phải làm cùng lúc do sự cố, cần kế hoạch thử nghiệm và quan sát cụ thể.

## 18. Năng lực KDF và nguy cơ DoS khi rehash chủ động

Trong login migration, có thể có **hai phép KDF**:

~~~text
1. Verify hash cũ (bcrypt/PBKDF2/scrypt/Argon2id).
2. Hash mới (Argon2id, salt mới, cost hiện hành).
~~~

Do đó latency và tài nguyên tăng trong giai đoạn phủ sóng. Nếu một login thất bại, **không** được hash migration vì chưa có plaintext được xác minh, nhưng phép verify cũ vẫn có chi phí.

Giả sử một hash Argon2id mới cấu hình memory cost khoảng **64 MiB** mỗi lần và cho **6** tác vụ đồng thời, ngân sách vùng làm việc cấu hình có thể xấp xỉ \(6\times64=384\ \mathrm{MiB}\), **chưa gồm heap, native overhead, HTTP parser và OS**. Đây chỉ là phép tính minh họa, không phải cấu hình chuẩn.

### Biện pháp kiểm soát

- Giới hạn số phép KDF chạy đồng thời, phân biệt suất **verify** và suất **migration hash** nếu cần.
- Hàng đợi hữu hạn; không giữ plaintext password trong queue bền vững.
- Rate limit trước verify theo nguồn/account/chính sách và tổng dịch vụ.
- Benchmark p50/p95/p99, CPU, RAM/RSS, queue latency và khả năng chịu login burst.
- Ưu tiên quyền đăng nhập hợp lệ và hành động an toàn khi migration KDF tạm không có capacity.
- Không đổi sang SHA-256 trực tiếp hoặc hạ cost vì đã bật canary migration.
- Khi DB record bị sửa để khai cost cực lớn, validator phải từ chối trước khi cấp phát bộ nhớ.

### Fail closed hay tiếp tục login nếu riêng bước rehash lỗi?

**Không có một câu trả lời phù hợp mọi tình huống.** Nếu mật khẩu cũ đã verify đúng, MFA đã hoàn tất và policy cho phép account tiếp tục đăng nhập trong giai đoạn migration, hệ thống có thể **ghi nhận pending và cho phép phiên hợp lệ** khi lỗi chỉ nằm ở bước tạo hash nâng cấp. Nếu policy xác định phải chuyển hoặc reset **trước khi cấp quyền đầy đủ**, không được bỏ qua điều kiện ấy. Trong cả hai trường hợp, **không** bỏ bước password verify/MFA hay tạo hash yếu để “chữa” lỗi.

## 19. Triển khai cuốn chiếu và rollback không hạ cấp

Chuyển thuật toán trên hệ thống lớn nên có **phases**, không bắt đầu bằng cập nhật toàn bộ credential:

### Phase 0 — Kiểm kê và bảo đảm khả năng verify

- Thống kê nhóm hash/cost và rủi ro.
- Xác định format legacy và test vector đại diện.
- Đảm bảo mọi phiên bản ứng dụng đang chạy có thể **verify định dạng mới** trước khi bắt đầu ghi hash mới, nhất là khi rolling deployment.
- Chuẩn bị metrics và đường khắc phục tài khoản bị khóa.

### Phase 1 — Ngừng phát hành hash legacy

- Tất cả luồng registration/change/reset dùng hasher policy mới.
- Tính nhất quán giữa web/mobile/API/support được kiểm tra.
- Chỉ bật ghi hash mới sau khi fleet dịch vụ verify được chúng.

### Phase 2 — Rehash cuốn chiếu

- Bật cho một nhóm tài khoản/instance **canary** có kiểm soát.
- Giới hạn suất KDF migration và giám sát latency/lỗi.
- Tăng dần tỷ lệ rollout khi số liệu đạt ngưỡng và không có tín hiệu khóa tài khoản.

### Phase 3 — Xử lý tài khoản chưa chuyển

- Truyền thông/trợ giúp cho tài khoản inactive.
- Force reset khi rủi ro vượt ngưỡng hoặc có nghĩa vụ bảo mật cụ thể.
- Duy trì verifier legacy có thời hạn, phân quyền và giám sát.

### Phase 4 — Kết thúc giai đoạn tương thích

- Xác minh không còn bản ghi legacy **cần được truy cập** hoặc đã có quy trình recovery phù hợp.
- Loại bỏ đường ghi/verify legacy theo kế hoạch phê duyệt.
- Giữ tài liệu audit, không giữ bí mật hoặc bản sao hash không cần thiết.

### Rollback cần hiểu đúng

Một số lỗi triển khai có thể khiến phải **dừng tạo hash mới** hoặc giảm tốc độ rehash. Nhưng **rollback không được ghi lại hash cũ lên tài khoản đã migrate** chỉ để bản build cũ có thể đọc, vì điều đó hạ mức bảo vệ và có thể làm hồi sinh mật khẩu đã thay.

Nếu fleet chưa hỗ trợ đọc hash Argon2id mới, không thể đơn giản “đổi lại cost trong database”. Khả năng verify nhiều định dạng phải được triển khai **trước khi** bật ghi định dạng mới.

## 20. Các chỉ số đánh giá chương trình

| Chỉ số | Ý nghĩa | Điều không được suy ra |
|---|---|---|
| Tổng số account theo thuật toán/cost | Đo phạm vi legacy còn tồn tại | Không có nghĩa mọi account còn hoạt động |
| Tỷ lệ hash mới đáp ứng policy | Đo độ phủ của dữ liệu credential | Không chứng minh plaintext chưa từng bị lộ |
| Tỷ lệ user đăng nhập đủ điều kiện đã migrate | Chất lượng đường rehash theo login | Không đại diện cho tài khoản inactive |
| Tỷ lệ CAS conflict | Quan sát cạnh tranh đổi/reset/rehash | CAS conflict không phải luôn là lỗi cần retry bằng ghi đè |
| Migration latency p50/p95/p99 | Theo dõi tác động lên đăng nhập | Không nên tối ưu bằng giảm work factor |
| KDF CPU/RSS/queue wait | Quan sát công suất CPU/RAM | Managed heap không luôn phản ánh native KDF memory |
| Tỷ lệ lỗi verify legacy | Phát hiện incompatibility/format lỗi | Không log plaintext để điều tra |
| Tỷ lệ forced reset hoàn tất | Đo tiến độ khi cần bí mật mới | Email đã gửi không đồng nghĩa password đã đổi |
| Support tickets sau rollout | Phát hiện lockout/UX lỗi | Cần phân biệt lỗi migration với tấn công abuse |
| Account còn dùng thuật toán cấm | Theo dõi rủi ro dư | Không tự giải quyết bằng cách xóa record khi còn quyền lợi người dùng |

### Mẫu dashboard khái niệm

~~~text
CURRENT_POLICY_COVERAGE      86.2%  (minh họa)
LEGACY_LOGIN_ELIGIBLE         8.1%
INACTIVE_REQUIRES_ACTION      5.7%
MIGRATION_CAS_CONFLICT_RATE   0.3%
P95_EXTRA_LOGIN_LATENCY       140 ms
KDF_CONCURRENCY_UTILIZATION   62%
~~~

Mọi số liệu chỉ minh họa. Cần định nghĩa mẫu số: tài khoản đã bị vô hiệu/đóng có được tính không, một user có bao nhiêu credential, credential có password fallback hay chỉ passkey? Không biến một tỷ lệ đẹp thành lý do tuyên bố an toàn tuyệt đối.

**Đo bằng metadata**, không trích xuất plaintext hoặc toàn bộ password hash để gửi vào analytics. Không log raw password, reset token, pepper hay TOTP secret.

## 21. Rủi ro liên quan đến account enumeration, MFA và recovery

Đường rehash chủ động có thể vô tình tạo side channel:

- Account có hash cũ mất thời gian verify khác account có Argon2id mới.
- Account tồn tại thực hiện KDF, account không tồn tại trả lỗi ngay.
- Sau password đúng, hệ thống phát thêm thao tác rehash và response chậm hơn.
- Trạng thái “bạn cần nâng cấp” có thể tiết lộ sự tồn tại hoặc mức rủi ro của account.

Các kiểm soát cần phối hợp:

1. Phản hồi đăng nhập/reset trung tính về sự tồn tại của account.
2. Rate limit theo account/nguồn/luồng, quota toàn dịch vụ và giám sát bất thường.
3. Tránh nhiều phép KDF vô hạn hoặc `sleep` tùy tiện chỉ để làm timing “giống nhau”.
4. Không tạo full session chỉ vì password đã verify đúng nếu account còn yêu cầu MFA.
5. Recovery code, reset token và thay MFA/email có policy khác với rehash; không tự bỏ qua.
6. Nếu người dùng quên password cũ, **không yêu cầu support đọc plaintext/OTP qua ticket** để giúp migration; dùng reset/recovery an toàn.

**Rehash không được tự hủy MFA, thay email khôi phục hoặc thu hồi toàn bộ phiên** khi không có lý do chính sách. Ngược lại, nếu migration diễn ra trong phản ứng sự cố account takeover, thu hồi phiên/token có thể cần thực hiện **độc lập** với hash upgrade.

## 22. Các sai lầm thường gặp

| Sai lầm | Vì sao sai? | Điều chỉnh |
|---|---|---|
| Chạy bulk `Argon2id(oldHash)` rồi tuyên bố đã migrate | Đã băm digest cũ, không phải plaintext | Rehash từ password hợp lệ hoặc reset |
| Cố giải mã bcrypt/PBKDF2 để lấy mật khẩu | Password hash là phép dẫn xuất một chiều | Không thể; cần user cung cấp password |
| Đọc hash cũ rồi đổi tham số trong record | Digest không còn tương ứng tham số | Tạo hash mới từ plaintext đúng |
| Sinh salt mới trong lúc verify hash cũ | Không thể so đúng với hash lưu | Verify theo salt và cost cũ |
| Giữ nguyên salt khi tạo hash mới | Mất thông lệ độc lập mỗi lần tạo | Salt CSPRNG mới |
| Không có trường algorithm/version | Không biết verifier nào dùng | Định dạng tự mô tả/schema version |
| Cho client chọn thuật toán/cost | Hạ cấp hoặc DoS | Server policy và validation |
| Xóa verifier cũ trước khi các tài khoản chuyển | Khóa tài khoản hợp lệ | Phased rollout và recovery |
| Deploy ghi Argon2id mới trước khi mọi instance verify được | Rolling fleet có thể từ chối login | Deploy reader trước writer |
| Ghi rehash không có CAS | Hồi sinh password cũ khi đổi/reset đồng thời | Credential version và transaction có điều kiện |
| Chạy Argon2id bên trong transaction khóa DB dài | Tăng contention và rủi ro timeout | KDF ngoài transaction, CAS ngắn |
| Rehash ngay sau password đúng bất kể MFA | Có thể tăng tải và cập nhật trước khi đủ assurance | Trigger phù hợp policy, thường sau xác thực đủ |
| Hạ cost khi migration gây cao tải | Các hash mới trở nên yếu | Giới hạn concurrency/capacity |
| Cất plaintext password trong queue để “rehash sau” | Lộ secret và kéo dài lifetime | Hash trong phạm vi request được kiểm soát |
| Đổi Unicode policy ngầm khi chỉ muốn nâng cost | Đổi tập mật khẩu được chấp nhận | Tách version/migration policy |
| Giữ nguyên password nghi đã lộ sau sự cố | Old copy vẫn có thể bị crack | Xét force reset để đổi plaintext |
| Đếm email mời reset là account đã migrate | Không có hash mới commit | Đo bằng DB state/CAS commit |
| Rollback bằng cách khôi phục hash legacy | Hạ cấp và có thể hồi sinh credential | Dừng rollout, không downgrade |
| Pepper/KMS lỗi thì bỏ pepper | Tạo hash bảo vệ yếu hơn | Fail closed, quy trình thay thế đã phê duyệt |
| Log hash và mật khẩu để debug migration | Tạo lộ dữ liệu nhạy cảm | Test vector tổng hợp, metrics không chứa secret |

## 23. Tình huống thực hành

### Tình huống A — Muốn hoàn thành migration chỉ bằng một script

Ứng dụng có 200.000 bản ghi bcrypt và muốn chạy script chuyển mọi hash sang Argon2id trong một đêm mà không liên hệ người dùng.

**Phân tích:** Nếu không có plaintext hợp lệ, script không thể tạo `Argon2id(password)` chuẩn. Job chỉ có thể phân loại, đánh dấu pending hoặc áp dụng cơ chế phụ trợ đã được đánh giá riêng; chiến lược đúng là rehash khi login/change/reset và xử lý account không hoạt động bằng chính sách rõ.

### Tình huống B — Login thành công nhưng đồng thời có reset

Request A verify password cũ rồi chuẩn bị rehash. Request B reset mật khẩu thành công, tăng credential version. A ghi sau B.

**Phân tích:** CAS phải khiến A cập nhật 0 dòng, bỏ hash tạm và kiểm tra lại security state trước khi phát hành phiên. Không dùng UPDATE không điều kiện, vì nó có thể hồi sinh password cũ.

### Tình huống C — Hash cũ bị lấy cắp trước khi nâng cấp

Database PBKDF2 iterations thấp từng bị sao chép. Hệ thống chuyển toàn bộ account hoạt động sang Argon2id nhưng không yêu cầu đổi plaintext.

**Phân tích:** Bản sao PBKDF2 cũ vẫn nằm trong tay đối thủ. Nếu crack được plaintext, họ có thể thử nó trực tuyến, đặc biệt ở nơi không có MFA hoặc dịch vụ khác dùng lại. Cần đánh giá buộc đổi bí mật, phiên và MFA theo rủi ro; rehash không tự xóa sự cố lịch sử.

### Tình huống D — Thư viện mới và rolling deployment

50% instance đã hiểu Argon2id, 50% chỉ biết bcrypt. Nhóm bật tạo hash Argon2id ngay khi deploy nửa fleet.

**Phân tích:** Người dùng được hash mới qua instance này có thể không đăng nhập được ở instance khác. Phải triển khai khả năng **đọc/verify hash mới trên toàn fleet trước**, rồi mới bật ghi hash mới có kiểm soát.

### Tình huống E — Tài khoản không đăng nhập ba năm

Chiến dịch đạt 90% tài khoản thường xuyên hoạt động sau hai tuần; 10% còn lại không gửi password nên không thể rehash.

**Phân tích:** Đây là đặc tính tự nhiên của migration theo login. Có thể giới hạn quyền khi quay lại, yêu cầu reset, liên lạc qua kênh tin cậy hoặc đóng account theo chính sách, nhưng không báo “100% migrated” dựa trên số email đã gửi.

### Tình huống F — Bcrypt dài hơn 72 byte

Một account cũ đặt password gồm nhiều emoji vượt 72 byte. Bcrypt legacy có thể chỉ xác minh phần đầu, trong khi Argon2id sẽ hash toàn bộ candidate.

**Phân tích:** Không được giả định legacy verifier xác minh đầy đủ chuỗi người dùng định dùng. Cần kiểm tra hành vi thư viện/record và có thể yêu cầu đặt mật khẩu mới một cách rõ ràng, tránh rehash âm thầm thay đổi ngữ nghĩa.

### Tình huống G — Tăng Argon2id cost gây quá tải

Nhóm chọn memory cost mới nhưng không giới hạn số phép rehash đồng thời, khiến login p99 tăng mạnh và instance OOM.

**Phân tích:** Dừng/tạm giảm tỷ lệ migration và tăng giới hạn an toàn của workload, không chuyển hash mới sang SHA-256 trực tiếp hoặc giảm work factor để “cứu” throughput. Benchmark, semaphore, queue hữu hạn và capacity planning là bắt buộc.

### Tình huống H — Thay NFC cùng lúc đổi KDF

Ứng dụng cũ hash raw UTF-8, phiên bản mới áp dụng NFKC mặc định cho mọi password và Argon2id. Một số người dùng không đăng nhập được.

**Phân tích:** Migration KDF và encoding là hai thay đổi độc lập. Phải verify theo byte policy cũ, đánh giá khả năng gộp ký tự và chuyển một cách phiên bản hóa; không tự thử nhiều biến thể để đoán password.

### Tình huống I — Pepper rotation bị lỗi

Mật khẩu cũ được bảo vệ bằng pepper version A. Trong lúc chuyển sang Argon2id, KMS mất kết nối, code tạo hash mới bỏ pepper nhưng vẫn gắn nhãn chính sách mới.

**Phân tích:** Đây là hạ mức bảo vệ âm thầm và làm sai metadata. Phải fail closed hoặc dùng fallback được phê duyệt, không đánh dấu migrated khi bản ghi chưa đáp ứng đủ policy.

### Tình huống J — Rehash làm khác latency account

Chỉ account có hash bcrypt cũ mới phải chạy cả bcrypt verify và Argon2id hash, nên thời gian đăng nhập khác rõ với account đã migrate.

**Phân tích:** Tính đúng của rehash không tự bảo đảm không lộ metadata. Cần phân tích timing, account enumeration, giới hạn thử, kênh phản hồi trung tính và ngân sách KDF. Không thực hiện vô hạn dummy KDF hoặc sleep cố định rồi gọi đó là giải pháp hoàn hảo.

### Tình huống K — Báo cáo tiến độ dùng sai mẫu số

Dashboard tính 100% thành công vì 10.000 lần gọi `hash()` đã trả kết quả, nhưng 1.000 lệnh CAS bị conflict hoặc database lỗi.

**Phân tích:** Chỉ tính credential migrated khi **bản ghi mới thực sự commit** và metadata/cost đúng policy. Hash tạo trong RAM mà chưa lưu không phải migration hoàn tất.

## 24. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Bản ghi Argon2id đạt policy | Không hash lại không cần thiết |
| Bản ghi Argon2id cost thấp, password đúng | Có thể tạo hash mới với salt CSPRNG mới |
| Bản ghi bcrypt/PBKDF2/scrypt legacy có format hợp lệ | Verify theo tham số cũ, nâng cấp có điều kiện |
| Bản ghi có algorithm/cost không được phép | Fail closed hoặc recovery theo policy; không cấp phát vô hạn |
| Sai mật khẩu | Không rehash, không tạo phiên |
| Password đúng nhưng MFA sai | Không cấp full session; trigger rehash tuân thủ policy |
| Password đúng, MFA đúng và account hợp lệ | Có thể rehash; full session chỉ sau kiểm tra hiện hành |
| Hai lần hash cùng password | Salt mới độc lập; encoded hash thường khác |
| Tạo hash mới và verify | Verify thành công theo salt/cost lưu trong record |
| Không còn plaintext nhưng có digest cũ | Không tuyên bố chuyển hash chuẩn sang thuật toán mới được |
| Job quét record inactive | Chỉ đánh dấu pending/notify/reset_required, không tự suy plaintext |
| Password cũ có nguy cơ bị lộ | Áp dụng policy yêu cầu **secret mới** khi phù hợp |
| Hash đã bị lộ trước khi rehash | Đánh giá rủi ro bản sao lịch sử, không tuyên bố đã xóa |
| Hai request login cùng rehash | CAS cho tối đa một update hợp lệ đối với version đã đọc |
| Rehash xung đột với đổi password | Không hồi sinh password cũ |
| Rehash xung đột với reset password | Không ghi đè hash từ reset |
| CAS cập nhật 0 dòng | Bỏ replacement, không báo migration thành công |
| DB lỗi khi commit | Không đánh dấu completed, không log password |
| Chạy KDF rất lâu | Không giữ transaction DB khóa credential suốt thời gian KDF |
| Policy mới được tạo trong rolling deploy | Mọi instance verify được hash mới trước khi cho phép ghi |
| Rollback version ứng dụng | Không khôi phục hash legacy hoặc hạ cost đã commit |
| Mật khẩu bcrypt legacy vượt 72 byte | Có xử lý rủi ro/truncation và hướng đổi rõ |
| Unicode raw UTF-8 và NFC/NFKC | Không đổi ngầm semantics; có encoding policy version |
| Pepper A sang pepper B | Verify và migrate đúng key version, fail closed khi thiếu khóa |
| KMS/HSM lỗi | Không tự bỏ pepper hoặc chuyển sang hash nhanh |
| Request hash mới từ client với cost tự chọn | Server bác bỏ/bỏ qua, dùng approved policy |
| Rate limit nhiều login sai | Không mở đường thử KDF vô hạn |
| KDF migration chạy song song với login thường | Concurrency/queue giới hạn, không làm cạn RAM |
| User không hoạt động | Có đường hợp lệ khi quay lại; không tính đã migrated |
| Reset token hết hạn trong lúc KDF | Recheck tại commit, không đổi credential trái phép |
| Session được cấp sau CAS conflict | Recheck account/security epoch, không cấp sai quyền |
| Dashboard tỷ lệ migrated | Chỉ đếm record đã commit và đúng phiên bản policy |
| Log, trace, artifact debug | Không có plaintext, raw token, pepper hoặc hash không cần thiết |
| Legacy verifier ngừng hỗ trợ | Chỉ tắt khi đã có tiêu chí dữ liệu/recovery đáp ứng |

Các phép thử nên kết hợp **unit test** cho parser/hash policy, **integration test** cho verifier và CAS, **concurrency test** với đổi/reset song song, **load test** KDF/CPU/RAM và diễn tập xử lý account inactive. Dùng tài khoản/secret tổng hợp, không lấy password thực của người dùng để tái hiện lỗi.

## 25. Checklist triển khai rehash chủ động

- [ ] Đã xác định mục tiêu: nâng cost, đổi thuật toán, loại bỏ hash nhanh hay phản ứng sự cố.
- [ ] Đã kiểm kê các record theo thuật toán, work factor, salt, encoding, pepper và nhóm rủi ro.
- [ ] Phân biệt **rehash cùng plaintext** với **buộc đổi plaintext** khi mật khẩu có nguy cơ bị lộ.
- [ ] Không cố giải mã hash cũ hoặc gọi `Argon2id(oldHash)` rồi xem là migration chuẩn.
- [ ] Mọi luồng tạo credential mới dùng policy KDF hiện hành và **salt CSPRNG mới**.
- [ ] Legacy verifier được giữ trong allowlist có giới hạn tham số/cost và thời hạn hỗ trợ.
- [ ] Khả năng verify hash mới đã được rollout tới toàn fleet trước khi bắt đầu ghi hash mới.
- [ ] Policy mới có version, owner, cấu hình benchmark và tiêu chí rollback/dừng rollout.
- [ ] Hash mới lưu đủ thuật toán/version/cost/salt/digest và encodingPolicyId.
- [ ] Pepper (nếu có) được lưu riêng, có key version và kế hoạch rotation/fail closed.
- [ ] Rehash chỉ xảy ra khi có plaintext **vừa được verify hợp lệ** hoặc mật khẩu mới từ change/reset đã được ủy quyền.
- [ ] Việc yêu cầu MFA/account state được áp dụng trước khi cấp phiên đầy đủ.
- [ ] Mỗi phép rehash dùng KDF ngoài transaction DB, sau đó CAS ngắn với credential_version.
- [ ] CAS conflict không bị retry bằng UPDATE vô điều kiện; không ghi đè password mới.
- [ ] Không đặt plaintext password trong background queue, log, metrics hoặc crash artifact.
- [ ] Có giới hạn KDF concurrency và queue hữu hạn cho login/change/reset/migration.
- [ ] Không hạ work factor hoặc đổi sang SHA-256 trực tiếp chỉ vì migration tăng tải.
- [ ] Có kế hoạch cho tài khoản inactive: notify, yêu cầu xác thực/reset, hạn chế quyền khi cần.
- [ ] Có xử lý bcrypt 72-byte, encoding/Unicode legacy và phiên bản thư viện cũ.
- [ ] Không đổi Unicode/normalization policy ngầm khi chỉ cần nâng hash cost.
- [ ] Với sự cố lộ old hash/plaintext, đánh giá **forced rotation** và thu hồi phiên theo nguy cơ.
- [ ] Đã kiểm tra MFA recovery, reset token TTL/single-use, account enumeration và API legacy.
- [ ] Dashboard đo **commit thành công**, không tính số lần phát email hoặc gọi hàm hash.
- [ ] Có canary, quan sát login p95/p99, KDF RAM/CPU, CAS conflict và support ticket.
- [ ] Có kế hoạch loại bỏ verifier legacy **sau khi** đạt ngưỡng dữ liệu và recovery được phê duyệt.
- [ ] Đã kiểm thử race với change/reset, rolling deploy, KMS outage, inactive account và rollback.

**Kết luận:** **Rehash chủ động** là một **chương trình migration có kiểm soát**, chứ không phải lệnh “băm lại database” chỉ từ digest cũ. Hệ thống phải xác minh mật khẩu hợp lệ theo **thuật toán, salt, cost và encoding của bản ghi cũ**; sau đó mới có thể tạo **password hash mới với salt CSPRNG mới, work factor được benchmark và metadata đúng policy**. Để triển khai ở quy mô lớn cần **phân nhóm rủi ro, chiến lược login/change/reset, xử lý account inactive, triển khai reader trước writer, giới hạn tài nguyên KDF, CAS chống ghi đè và đo kết quả đã commit**. Và khi có khả năng mật khẩu gốc đã bị lộ, **rehash không thay thế việc đổi chính mật khẩu ấy**; sự an toàn của tài khoản còn phụ thuộc MFA, khôi phục đúng quyền và thu hồi phiên.
