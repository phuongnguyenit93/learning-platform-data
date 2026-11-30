# Kiểm tra lịch sử mật khẩu khi đổi mật khẩu

## 1. Lịch sử mật khẩu là gì và giải quyết vấn đề nào?

**Kiểm tra lịch sử mật khẩu** (*password history check*) là việc đối chiếu mật khẩu mới do người dùng đề xuất với **mật khẩu hiện tại và một số mật khẩu đã dùng trước đây**, nhằm ngăn việc quay lại những bí mật xác thực mà chính sách tổ chức không muốn tái sử dụng.

Ví dụ, nếu chính sách cấm dùng lại **5 mật khẩu trước đó**, mỗi lần đổi mật khẩu, hệ thống cần kiểm tra mật khẩu mới với mật khẩu hiện tại và tối đa 5 bản hash đã được đưa vào lịch sử. Những bản hash này **không phải mật khẩu gốc** và phải được lưu theo cùng nguyên tắc bảo mật như password hash đang sử dụng.

Bài **“Kiểm tra lịch sử mật khẩu”** thuộc chương **Đổi mật khẩu**, trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module nhằm lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, thực hành dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Trong bài này, trọng tâm là **kiểm tra tái sử dụng mà không bao giờ lưu mật khẩu dạng rõ**, đồng thời bảo đảm quá trình thay đổi an toàn khi có nhiều request hoặc nhiều thế hệ password KDF.

Sau khi học, bạn có thể:

- Phân biệt **mật khẩu hiện tại**, **mật khẩu trong lịch sử** và **chính sách cấm tái sử dụng**.
- Giải thích vì sao không thể so sánh trực tiếp hai chuỗi hash có salt ngẫu nhiên.
- Dùng đúng verifier của Argon2id, bcrypt, scrypt hoặc PBKDF2 để kiểm tra một ứng viên với các record cũ.
- Thiết kế bảng lưu lịch sử có giới hạn số lượng, phạm vi truy cập và thời gian giữ phù hợp.
- Giới hạn chi phí CPU/RAM của nhiều phép xác minh lịch sử, tránh biến đổi mật khẩu và xử lý legacy hash an toàn.
- Cập nhật mật khẩu và lịch sử trong một giao dịch có kiểm tra phiên bản để tránh lỗi cạnh tranh.

## 2. Tại sao cần kiểm tra lịch sử? Và khi nào không cần?

Một số hệ thống có yêu cầu không cho phép tái sử dụng mật khẩu gần đây, đặc biệt trong môi trường quản trị tài khoản có chính sách riêng. Nếu một mật khẩu từng bị chia sẻ, nhìn thấy hoặc lộ trong một sự cố, quay lại dùng mật khẩu ấy có thể phục hồi rủi ro cũ.

Tuy nhiên, **không nên hiểu rằng mọi ứng dụng đều phải buộc người dùng đổi mật khẩu định kỳ hoặc giữ lịch sử vô hạn**. Các hướng dẫn xác thực hiện đại, trong đó có NIST SP 800-63B, không khuyến khích bắt đổi mật khẩu chỉ vì đã đến một mốc thời gian nếu không có bằng chứng mật khẩu bị xâm phạm. Ép đổi quá thường xuyên có thể khiến người dùng tạo các biến thể dễ đoán như `Example-2025!` rồi `Example-2026!`.

Một chính sách tốt nên phân biệt:

| Mục tiêu | Biện pháp phù hợp | Điều cần tránh |
| --- | --- | --- |
| Chặn dùng lại vài mật khẩu gần đây | Lưu tối đa `N` password hash record cũ, kiểm tra ứng viên trước khi thay. | Lưu mật khẩu rõ hoặc chỉ so hai chuỗi hash. |
| Chặn mật khẩu phổ biến hoặc đã lộ | Kiểm tra danh sách mật khẩu cấm/đã bị xâm phạm theo cơ chế bảo vệ quyền riêng tư. | Tưởng rằng lịch sử của chính tài khoản đã bao quát mọi vụ rò rỉ bên ngoài. |
| Xử lý bằng chứng tài khoản bị xâm phạm | Yêu cầu đổi/đặt lại mật khẩu và xử lý phiên, token, MFA theo đánh giá rủi ro. | Chỉ tăng số lượng mật khẩu lịch sử rồi coi sự cố đã được giải quyết. |
| Tăng sức chống dò đoán ngoại tuyến | Sử dụng Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và cost thích hợp. | Coi kiểm tra lịch sử là thay thế cho password KDF. |
| Ngăn credential stuffing | Mật khẩu duy nhất, MFA, rate limit và giám sát đăng nhập. | Cho rằng việc cấm lặp lại password trong một tài khoản ngăn được dùng cùng password ở website khác. |

**Số lượng `N` không có một giá trị đúng cho mọi sản phẩm.** Nếu có chính sách cấm `N=5` mật khẩu trước, phải xác định rõ rằng kiểm tra bao gồm **mật khẩu đang dùng + tối đa 5 mật khẩu cũ**, tức tối đa **6 record**. Quy ước này tránh nhầm lẫn giữa “5 bản ghi bao gồm hiện tại” và “5 mật khẩu trước đó”.

## 3. Vì sao không thể so sánh trực tiếp hai hash?

Một password KDF đúng cách sử dụng **salt ngẫu nhiên riêng cho mỗi lần tạo password hash**. Kể cả người dùng nhập đúng cùng một mật khẩu hai lần, kết quả mã hóa vẫn có thể khác:

```text
Mật khẩu: "mat-khau-minh-hoa"

Record A:
  salt_A = CSPRNG tạo lần thứ nhất
  hash_A = Argon2id(password, salt_A, m, t, p)

Record B:
  salt_B = CSPRNG tạo lần thứ hai
  hash_B = Argon2id(password, salt_B, m, t, p)

Thông thường: salt_A != salt_B nên hash_A != hash_B.
```

Vì vậy, cả hai cách dưới đây đều **sai**:

```python
# SAI: so sánh trực tiếp chuỗi PHC hiện tại với chuỗi cũ.
reused = (current_hash_record == historical_hash_record)

# SAI: hash() sinh salt mới rồi so chuỗi với hash của mật khẩu cũ.
reused = (hasher.hash(candidate_new_password) == historical_hash_record)
```

Cách đúng là **đưa mật khẩu mới được đề xuất vào API xác minh với từng hash record đã lưu**:

```python
# Ý tưởng đúng: verify() dùng salt/cost từ chính historical_hash_record.
reused = hasher.verify(historical_hash_record, candidate_new_password)
```

Ví dụ cuối chỉ diễn tả API khi mật khẩu khớp; nhiều thư viện, như `argon2-cffi`, sẽ **ném exception** khi không khớp và cần xử lý ở caller. Không triển khai chỉ bằng một dòng như trên nếu chưa quản lý các trường hợp sai mật khẩu, record lỗi hoặc tài nguyên hết.

**Salt không cần bí mật**, nhưng một record lịch sử chứa salt, KDF cost và hash vẫn đủ cho đối thủ thử đoán mật khẩu ngoại tuyến nếu bị lộ. Vì vậy lịch sử mật khẩu là **dữ liệu nhạy cảm về bảo mật** cần được bảo vệ ít nhất như record hiện tại.

## 4. Password history record cần chứa những gì?

Mỗi mục lịch sử phải giữ **nguyên thông tin cần để xác minh** mật khẩu đã dùng ở thời điểm đó:

| Thành phần | Vai trò | Lưu ý |
| --- | --- | --- |
| `user_id` hoặc `account_id` | Liên kết bản ghi với tài khoản. | Dùng định danh nội bộ, kiểm soát truy cập theo chủ thể. |
| `password_version` / số thứ tự | Xác định thứ tự thay đổi. | Nên lấy từ nguồn tăng phiên bản nhất quán, không chỉ dựa vào đồng hồ. |
| `hash_record` | Lưu thuật toán, cost, salt và derived hash. | Với Argon2id thường là nguyên PHC string; với bcrypt là MCF; legacy có thể là schema riêng. |
| `retired_at` | Thời điểm hash ngừng là mật khẩu hiện tại. | Phục vụ kiểm toán/quy tắc lưu giữ, **không phải salt**. |
| `schema_version` | Khi tự tạo định dạng đa thuật toán. | Giúp parser nhận diện đúng cấu trúc cũ. |
| `pepper_key_id` | Nếu từng dùng pepper. | Chỉ lưu ID phiên bản khóa khi thiết kế cần; **không lưu pepper** cùng lịch sử. |

Ví dụ Argon2id PHC:

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_b64>$<derived_hash_b64>
```

Các đoạn trong dấu `<...>` chỉ là **ký hiệu giữ chỗ**. Trong record thực, phần salt và hash chứa chuỗi mã hóa theo định dạng PHC. Cùng một tài khoản có thể có nhiều hash lịch sử với `m,t,p` khác nhau do hệ thống nâng cấp work factor theo thời gian.

Không xóa salt hoặc “nâng cấp” các tham số trong chuỗi lịch sử bằng cách chỉnh văn bản. Làm như vậy khiến record không còn tương ứng với kết quả dẫn xuất ban đầu. **Muốn nâng cost của một mật khẩu, cần có chính mật khẩu gốc để hash lại**; không thể tái tạo từ digest cũ.

### Lưu những thứ nào là không cần thiết hoặc nguy hiểm?

- **Không lưu** mật khẩu dạng rõ, ciphertext có thể giải mã về password chỉ để làm lịch sử, hoặc một danh sách các password ứng viên.
- **Không dùng** `SHA256(password)` hoặc một digest nhanh, salt cố định làm “fingerprint” so trùng lịch sử. Nếu bảng lịch sử bị lộ, đối thủ có thể đoán nhanh hơn rất nhiều so với Argon2id.
- **Không ghi** hash lịch sử đầy đủ vào access log, crash report, analytics hoặc audit event.
- **Không giữ** lịch sử vô hạn nếu chính sách không yêu cầu; mỗi record bổ sung là dữ liệu nhạy cảm và chi phí xác minh thêm.
- Nếu dùng **pepper**, quản lý bí mật tách khỏi database và có quy trình xử lý khóa cũ; không giả định có thể đổi pepper mà không ảnh hưởng đến xác minh lịch sử.

## 5. Quy trình đúng khi đổi mật khẩu

Một luồng đổi mật khẩu đã đăng nhập thông thường gồm:

1. **Xác minh chủ thể yêu cầu**: phiên hợp lệ, bảo vệ CSRF khi dùng cookie và **reauthentication/step-up MFA** theo mức rủi ro. Nếu yêu cầu nhập mật khẩu hiện tại, verify với hash hiện tại.
2. **Kiểm tra đầu vào mật khẩu mới**: kiểu string, mã hóa, giới hạn tài nguyên, chính sách độ dài và kiểm tra mật khẩu phổ biến/đã lộ. Không tự `trim`, lowercase hoặc chuẩn hóa Unicode lệch với quy tắc tạo hash.
3. **Đọc snapshot nhất quán** của record hiện tại, version và tối đa `N` record lịch sử gần nhất, đã sắp theo số thứ tự đáng tin cậy.
4. **Kiểm tra tái sử dụng**: xác minh `candidate_new_password` với **record hiện tại và từng record lịch sử** theo thuật toán, salt và cost của chính chúng.
5. Nếu trùng **bất kỳ record nào**, từ chối thay đổi bằng phản hồi thích hợp. Không cung cấp thông tin về mật khẩu nào trong lịch sử đã khớp.
6. Nếu không trùng, **tạo hash mới** bằng password KDF và cost hiện hành, với **salt ngẫu nhiên mới**.
7. **Cập nhật nguyên tử**: chuyển hash hiện tại sang lịch sử, ghi hash mới vào record hiện tại và chỉ giữ tối đa `N` record cũ; dùng kiểm soát version để chống tranh chấp.
8. **Sau commit**, xử lý thông báo đổi mật khẩu và thu hồi/điều chỉnh các phiên theo chính sách bảo mật, không đưa password hay hash vào log/thông báo.

```mermaid
flowchart TD
    A["Phiên hợp lệ, CSRF và reauthentication khi cần"] --> B["Kiểm tra mật khẩu mới theo chính sách"]
    B --> C["Đọc current hash, password_version, N historical records"]
    C --> D["Giới hạn format/cost của từng record"]
    D --> E["Verify ứng viên mới với current + history"]
    E --> F{"Trùng mật khẩu đã dùng?"}
    F -- "Có" --> G["Từ chối; không sửa DB"]
    F -- "Không" --> H["Hash ứng viên với KDF mới + salt mới"]
    H --> I["Transaction: CAS version, chuyển current vào history, ghi new"]
    I --> J{"Commit thành công?"}
    J -- "Không, state đổi" --> K["Đọc lại, kiểm tra lại hoặc yêu cầu thử lại"]
    J -- "Có" --> L["Thông báo và áp dụng chính sách phiên"]
```

Không trộn lẫn **đổi mật khẩu khi đang đăng nhập** với **đặt lại mật khẩu khi quên**: luồng đặt lại không thể yêu cầu biết mật khẩu hiện tại, mà phải có cơ chế khôi phục đã xác thực. Tuy nhiên, nếu hệ thống có lịch sử còn hỗ trợ, ứng viên mới trong luồng reset vẫn có thể được kiểm tra theo chính sách; khi hash lịch sử lỗi, không âm thầm bỏ qua chỉ vì đây là reset.

## 6. Thực hành Python: kiểm tra Argon2id history bằng verifier

Đoạn mã sau tập trung vào **kiểm tra tái sử dụng**, chưa phải endpoint đổi mật khẩu hoàn chỉnh. Nó dùng `argon2-cffi` và chỉ hỗ trợ một số profile Argon2id minh họa. Trong hệ thống có lịch sử bcrypt/scrypt/PBKDF2, cần bộ định tuyến verifier theo thuật toán, **không dùng `PasswordHasher.verify` cho mọi định dạng**.

```python
import re

from argon2 import PasswordHasher, exceptions
from argon2.low_level import Type

HISTORY_LIMIT = 5  # Tối đa 5 record cũ, cộng 1 record hiện tại.
CURRENT_COST = (65536, 3, 1)  # m KiB, t, p: minh họa
ALLOWED_COSTS = {
    (32768, 2, 1),  # Profile cũ giả định đã được phê duyệt
    CURRENT_COST,
}

hasher = PasswordHasher(
    type=Type.ID,
    memory_cost=CURRENT_COST[0],
    time_cost=CURRENT_COST[1],
    parallelism=CURRENT_COST[2],
    salt_len=16,
    hash_len=32,
)

# Parser hẹp cho ví dụ: chỉ chấp nhận Argon2id v=19, salt 16 B,
# hash 32 B, tham số theo thứ tự m,t,p.
ARGON2ID_RECORD = re.compile(
    r"\A\$argon2id\$v=19\$m=([0-9]{1,7}),t=([0-9]{1,3}),"
    r"p=([0-9]{1,3})\$([A-Za-z0-9+/]{22})\$([A-Za-z0-9+/]{43})\Z"
)


class UnsupportedHistoryRecord(ValueError):
    pass


def validate_history_record(record: str) -> None:
    if type(record) is not str or len(record) > 256:
        raise UnsupportedHistoryRecord("invalid_history_format")
    match = ARGON2ID_RECORD.fullmatch(record)
    if match is None:
        raise UnsupportedHistoryRecord("unsupported_history_format")
    cost = tuple(int(v) for v in match.group(1, 2, 3))
    if cost not in ALLOWED_COSTS:
        raise UnsupportedHistoryRecord("disallowed_history_cost")


def matches_stored_password(candidate: str, record: str) -> bool:
    validate_history_record(record)  # Hạn chế work factor trước KDF.
    try:
        return hasher.verify(record, candidate)  # Salt/cost cũ từ record.
    except exceptions.VerifyMismatchError:
        return False
    except (exceptions.VerificationError, exceptions.InvalidHashError) as exc:
        # Không bỏ qua record hỏng như thể mật khẩu không trùng.
        raise UnsupportedHistoryRecord("history_verify_failed") from exc


def was_used_recently(
    candidate: str, current_hash: str, previous_hashes: list[str]
) -> bool:
    if type(candidate) is not str or type(previous_hashes) is not list:
        raise ValueError("invalid_input")
    if len(previous_hashes) > HISTORY_LIMIT:
        raise ValueError("history_limit_exceeded")

    # Không return sớm khi tìm thấy record trùng; giảm khác biệt
    # số phép KDF theo vị trí trùng, không bảo đảm constant-time toàn bộ.
    reused = False
    for record in [current_hash, *previous_hashes]:
        reused = matches_stored_password(candidate, record) or reused
    return reused


current = hasher.hash("old-demo-password-02")
previous = [
    hasher.hash("old-demo-password-01"),
    hasher.hash("old-demo-password-00"),
]

assert was_used_recently("old-demo-password-01", current, previous)
assert was_used_recently("old-demo-password-02", current, previous)
assert not was_used_recently("entirely-new-demo-password", current, previous)
```

### Những giới hạn của ví dụ

- **Chưa thực hiện thay đổi mật khẩu.** Mã chỉ trả về việc ứng viên có khớp một trong các record hay không. Nó chưa có xác minh mật khẩu hiện tại, MFA, policy kiểm tra mật khẩu đã lộ, DB transaction, rate limit hoặc thu hồi phiên.
- Regex có chủ đích chỉ chấp nhận một tập PHC string hẹp. Một chuỗi Argon2id hợp lệ nhưng có salt/tag dài khác hoặc format từ thư viện khác có thể bị từ chối. Hệ thống thực tế nên dùng parser/định dạng được thư viện hỗ trợ kết hợp allowlist profile đã thực sự triển khai.
- `matches_stored_password` **chỉ trả `False` khi đúng loại lỗi không khớp**. Record lỗi hoặc verify thất bại bất thường phải được báo lên tầng xử lý nội bộ; không được bỏ qua rồi cho phép tái sử dụng.
- Mã chủ động kiểm tra hết các record thay vì return sớm, nhưng số record và chi phí KDF khác nhau vẫn có thể gây khác biệt thời gian. **Không tuyên bố rằng toàn bộ luồng đã constant-time.**
- Khi có nhiều record và nhiều request song song, một lần kiểm tra có thể gọi Argon2id nhiều lần. Cần giới hạn số lượt KDF, thời gian chờ, bộ nhớ và số tác vụ đồng thời.
- Nếu chính sách lưu `N` record trước đó, tầng đọc DB phải bảo đảm lấy **đúng N record gần nhất theo thứ tự tin cậy**. Đoạn mã không tự truy vấn DB và không xác minh tính nhất quán của snapshot.

### Tại sao không dùng một hash phụ “nhanh” để so sánh?

Cách lưu `SHA256(candidate)` để tìm trùng có vẻ tiện, nhưng nếu bảng này bị lấy cắp, kẻ tấn công có thể thử hàng loạt ứng viên rất nhanh, bỏ qua công sức bảo vệ bằng Argon2id/scrypt. Một thiết kế keyed fingerprint/HMAC có thể tồn tại trong kiến trúc chuyên dụng, nhưng phải đánh giá việc lưu khóa tách biệt, xoay khóa, kiểm soát truy cập và rủi ro lộ nhiều kho dữ liệu. Nó **không được xem là lựa chọn mặc định thay thế password KDF**.

## 7. Lịch sử nhiều thuật toán: Argon2id, bcrypt, scrypt và PBKDF2

Một hệ thống có tuổi đời dài có thể đang lưu:

```text
Mật khẩu hiện tại: Argon2id PHC, m/t/p hiện hành
Mật khẩu cũ số 1: Argon2id PHC, m/t/p thấp hơn
Mật khẩu cũ số 2: bcrypt MCF, cost lịch sử
Mật khẩu cũ số 3: PBKDF2-HMAC-SHA256, iterations và salt cũ
Mật khẩu cũ số 4: scrypt, N/r/p và salt cũ
```

Muốn kiểm tra một ứng viên với các bản ghi này, cần một **bộ điều phối verifier theo record**:

| Record lịch sử | Dữ liệu cần đọc | Cách xác minh |
| --- | --- | --- |
| **Argon2id** | Phiên bản, `m,t,p`, salt và tag. | Dùng Argon2id verifier với chính PHC record. |
| **bcrypt** | Biến thể/prefix, cost, salt và hash. | Dùng bcrypt verifier hỗ trợ biến thể cũ; xem xét giới hạn độ dài đầu vào của triển khai. |
| **scrypt** | `N,r,p`, salt, `dklen` và digest. | Dẫn xuất đúng cấu hình cũ rồi so sánh byte bằng API an toàn. |
| **PBKDF2-HMAC** | PRF (`SHA-256`/`SHA-512`…), iterations, salt, `dklen` và digest. | Dẫn xuất theo đúng PRF/cost cũ rồi so sánh byte an toàn. |

**Không** lấy một digest PBKDF2 hay bcrypt cũ làm đầu vào Argon2id rồi coi đó là hash được nâng cấp của mật khẩu gốc. **Không** sửa một chuỗi hash cũ thành thuật toán mới bằng cách đổi prefix hoặc cost. Muốn tạo hash mới của mật khẩu gốc, phải có mật khẩu ấy; với **lịch sử không còn plaintext**, thường chỉ có thể giữ nguyên hash cũ cho đến khi hết thời hạn retention.

### Vấn đề bcrypt và cách biểu diễn mật khẩu

Một số triển khai bcrypt có giới hạn **72 byte** đầu vào. Nếu hệ thống từng cắt ngắn mật khẩu, hai chuỗi dài khác nhau nhưng có cùng tiền tố 72 byte có thể không phân biệt được đối với verifier cũ. Trong kiểm tra history, điều này có thể gây **từ chối nhầm ứng viên mới**. Cần hiểu chính xác cách phiên bản thư viện cũ xử lý encoding, giới hạn byte và các ký tự đặc biệt; không tự thay đổi quy tắc để “sửa” mọi hash lịch sử.

Nếu một thuật toán legacy không còn có thể kiểm tra đáng tin hoặc một **pepper cũ đã mất**, đừng âm thầm bỏ qua record và kết luận ứng viên chưa từng được dùng. Tầng ứng dụng cần chính sách xử lý tình huống không xác định: từ chối thay đổi, sử dụng luồng khôi phục/đánh giá bảo mật hoặc xử lý legacy theo quyết định đã được phê duyệt. Một giá trị `False` chỉ nên có nghĩa là đã **xác minh không khớp** với record hợp lệ.

## 8. Thiết kế lưu trữ và cập nhật nguyên tử

Ví dụ schema quan hệ **mang tính minh họa** theo cú pháp PostgreSQL:

```sql
CREATE TABLE account_credentials (
    user_id               UUID PRIMARY KEY,
    password_hash_record  TEXT NOT NULL,
    password_version      BIGINT NOT NULL DEFAULT 1,
    password_changed_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE account_password_history (
    user_id          UUID NOT NULL REFERENCES account_credentials(user_id),
    password_version BIGINT NOT NULL,
    hash_record      TEXT NOT NULL,
    retired_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, password_version)
);
```

Giả sử chính sách chỉ giữ tối đa **5 hash đã về hưu** cho mỗi tài khoản. Đọc hiện tại và 5 bản cũ theo `password_version DESC`; **không dựa vào thứ tự vật lý của các hàng**.

### Vì sao phải chống race condition?

Hai yêu cầu đổi mật khẩu đến gần đồng thời có thể đều đọc cùng snapshot:

```text
T0: current = A; history = [B, C]; version = 7
Request X muốn đổi thành D; kiểm tra D không trùng A/B/C
Request Y muốn đổi thành E; kiểm tra E không trùng A/B/C
X ghi current = D, đưa A vào history
Y ghi current = E, đưa A vào history
```

Nếu không kiểm soát đồng thời, Y có thể ghi đè D và lịch sử thiếu D; các bản ghi hoặc phiên có thể không còn phản ánh đúng thứ tự đổi mật khẩu. Nguy hiểm hơn, nếu hai request thay sang **cùng một mật khẩu mới**, cả hai có thể vượt qua kiểm tra lịch sử trên snapshot cũ.

### Cập nhật có điều kiện trong transaction

Một mẫu xử lý an toàn:

1. Đọc `current_hash`, `password_version` và **history snapshot** ở cùng trạng thái logic của tài khoản.
2. Thực hiện các phép KDF tốn tài nguyên **ngoài transaction DB kéo dài**.
3. Tạo `new_hash` với salt mới nếu ứng viên không trùng.
4. Bắt đầu transaction; dùng **compare-and-swap (CAS)** dựa trên `password_version` và record cũ.
5. Chỉ nếu CAS thành công, thêm **hash hiện tại cũ** vào lịch sử, xóa các mục cũ vượt `N`, rồi commit như một thay đổi nguyên tử.
6. Nếu CAS thất bại, **không ghi đè**; đọc lại snapshot mới, xác minh lại ứng viên với lịch sử mới và yêu cầu xác thực lại nếu chính sách cần.

```sql
-- PSEUDOCODE giao dịch PostgreSQL; biến :... được bind bởi ứng dụng.
BEGIN;

UPDATE account_credentials
SET password_hash_record = :new_hash,
    password_version = password_version + 1,
    password_changed_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND password_version = :expected_version
  AND password_hash_record = :old_hash;

-- Ứng dụng PHẢI kiểm tra số hàng UPDATE:
-- nếu 0: ROLLBACK; không thực hiện các câu lệnh bên dưới.

INSERT INTO account_password_history
    (user_id, password_version, hash_record)
VALUES
    (:user_id, :expected_version, :old_hash);

DELETE FROM account_password_history
WHERE user_id = :user_id
  AND password_version NOT IN (
    SELECT password_version
    FROM account_password_history
    WHERE user_id = :user_id
    ORDER BY password_version DESC
    LIMIT :max_previous_passwords
  );

COMMIT;
```

Đây là **mẫu minh họa điều kiện cập nhật**, không phải script có thể chạy độc lập. Phải dùng tham số truy vấn, kiểm tra row count và đảm bảo toàn bộ UPDATE/INSERT/DELETE cùng transaction; nếu INSERT hay DELETE thất bại cần **rollback**. Với nhiều luồng khác có thể sửa history, mọi thay đổi phải được điều phối qua **cùng version/locking protocol**. Trường hợp snapshot lịch sử không nhất quán cần đọc lại trước khi chấp nhận ứng viên.

Không giữ khóa database xuyên suốt sáu phép Argon2id verify nếu có thể tránh: thời gian giữ khóa dài dễ tạo nghẽn. Nhưng khi đẩy phép KDF ra ngoài transaction, **CAS và cơ chế kiểm soát lịch sử phải đủ chặt** để không chấp nhận quyết định dựa trên snapshot đã hết hiệu lực.

### Sau commit: phiên, token và thông báo

- Cân nhắc thu hồi những phiên khác, refresh token và phiên nghi ngờ theo chính sách và đánh giá rủi ro; có thể cho phép người dùng xác nhận phiên hiện tại sau xác thực lại.
- Gửi thông báo đổi mật khẩu qua kênh đã xác minh với **thời điểm và hướng dẫn báo cáo bất thường**, không đưa mật khẩu hoặc password hash vào email.
- Dùng audit event chỉ chứa metadata an toàn như event code, request ID, account ID đã bảo vệ và kết quả; không log `new_password`, `old_password`, toàn bộ history hay cookie.
- Nếu thao tác bên ngoài transaction như gửi email thất bại, không ghi mật khẩu lần thứ hai hoặc thực hiện lại thay đổi mù; cân nhắc outbox/idempotency và quan sát trạng thái.

## 9. Giới hạn tài nguyên và nguy cơ từ chối dịch vụ

Kiểm tra lịch sử không phải một phép so chuỗi rẻ tiền: mỗi entry hợp lệ cần một lần password KDF verification. Nếu cấm **5 mật khẩu trước**, phép kiểm tra ứng viên không trùng với history có thể cần **6 lần verify** (1 hiện tại + 5 lịch sử).

Giả sử mỗi entry đều dùng Argon2id có bộ nhớ làm việc chính 64 MiB:

- Nếu kiểm tra **tuần tự**, vùng nhớ KDF chủ đạo cho một request có thể được tái sử dụng giữa các lần verify, nhưng tổng thời gian có thể gần tổng độ trễ của 6 phép tính.
- Nếu chạy **song song** cả 6 phép verify, nhu cầu bộ nhớ cùng lúc có thể tăng rất mạnh; chỉ riêng 6 × 64 MiB đã là **384 MiB**, chưa tính overhead của tiến trình/thư viện.
- Nếu có **10 yêu cầu đổi mật khẩu** cùng chạy verify tuần tự, phần bộ nhớ chủ đạo tương ứng 10 phép KDF đồng thời có thể xấp xỉ **640 MiB**, chưa tính các dịch vụ khác, lịch sử có cấu hình khác hoặc overhead.

Các con số chỉ để lập kế hoạch năng lực, **không phải benchmark**. Thực tế còn phụ thuộc thư viện, `p`, bộ nhớ cấp phát, trạng thái load và thuật toán legacy.

Các kiểm soát cần có:

- Giới hạn số record lịch sử được đọc và số phép KDF có thể chạy trong một lần đổi mật khẩu.
- Kiểm tra **thuật toán/phiên bản/cost** của mọi record trước khi đưa vào verifier; không chấp nhận `m`, `N`, iterations hoặc bcrypt cost tùy ý.
- Giới hạn request body và chiều dài mật khẩu theo chính sách tương thích, không cho payload cực lớn kéo dài vòng xử lý.
- Rate limit luồng đổi/đặt lại mật khẩu và **giới hạn KDF đồng thời** ở cấp tài khoản/toàn hệ thống.
- Đo p50/p95/p99, CPU, peak RAM và số request bị chặn dưới tải thử nghiệm; không coi độ trễ một phép verify trên laptop là throughput server.
- Theo dõi record legacy tốn tài nguyên hoặc không thể xác minh để có lộ trình hỗ trợ và loại bỏ theo chính sách.

**Không nên** tăng số lượng lịch sử vô hạn chỉ để “mạnh hơn”. Lịch sử lớn làm tăng CPU/RAM, kéo dài thao tác đổi mật khẩu và mở rộng tập hash bị lộ khi kho dữ liệu gặp sự cố.

## 10. Quyền riêng tư, retention và vòng đời bản ghi

Password hash cũ vẫn có thể trở thành mục tiêu offline guessing. Người dùng có thể đã dùng những mật khẩu ấy ở các hệ thống khác, vì vậy khi bị lộ chúng vẫn có giá trị với đối thủ.

Chính sách lưu trữ cần xác định:

1. **Mục đích**: chỉ để kiểm tra không tái sử dụng trong số `N` mật khẩu gần đây, không phục hồi mật khẩu.
2. **Giới hạn số lượng và thời gian**: không lưu vĩnh viễn các bản hash cũ nếu không có lý do và cơ sở xử lý dữ liệu phù hợp.
3. **Phân quyền**: luồng kiểm tra lịch sử được phép truy cập hạn chế, không xuất hash cũ cho API, nhân viên hỗ trợ hoặc người dùng.
4. **Bảo vệ backup và replica**: kiểm tra lịch sử vẫn tồn tại trong backup, snapshot và bản sao ngay cả khi đã xóa khỏi bảng chính.
5. **Xóa tài khoản**: lịch sử phải tuân thủ quy trình xóa/giữ dữ liệu của tổ chức, không vô tình tồn tại như một bảng “mồ côi”.
6. **Quan sát**: metric tổng hợp có thể ghi số entry/cost group nhưng không ghi mật khẩu, hash đầy đủ, salt hay pepper.

Khi kho hash/lịch sử bị lộ, tổ chức cần đánh giá phạm vi rò rỉ và kế hoạch ứng phó. **Thêm salt hay tăng work factor cho mật khẩu hiện tại sau sự cố không làm những bản hash lịch sử bị đánh cắp trước đó biến mất**.

## 11. UX: trả lỗi tái sử dụng như thế nào?

Ở luồng đổi mật khẩu đã xác thực phù hợp, có thể hiển thị phản hồi như:

> Mật khẩu mới đã được sử dụng gần đây. Hãy chọn một mật khẩu khác chưa từng dùng trong khoảng lịch sử được yêu cầu.

Không cần tiết lộ **mật khẩu nào** đã trùng, thứ tự record, độ dài mật khẩu cũ, salt, tên thuật toán hay chi tiết hash. Tránh đưa ứng viên đã nhập vào thông báo lỗi, log hoặc analytics.

Nếu người dùng quên các mật khẩu trước đây, đừng yêu cầu họ thử lần lượt nhiều biến thể theo gợi ý của hệ thống. Khuyến khích **mật khẩu dài, duy nhất** được tạo và quản lý bằng password manager, hỗ trợ dán mật khẩu và tự động điền.

**Không ép chu kỳ đổi mật khẩu tùy tiện** chỉ để “làm mới” lịch sử. Khi có dấu hiệu mật khẩu bị lộ, dùng quy trình đổi/khôi phục an toàn, đánh giá phiên và MFA, thay vì xem số lần đổi mật khẩu là thước đo bảo mật duy nhất.

## 12. Bảng lỗi thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| So `new_hash == old_hash` để tìm trùng. | Salt ngẫu nhiên làm chuỗi khác nhau dù password giống nhau. | Verify **ứng viên mới** với từng record cũ bằng KDF tương ứng. |
| Lưu các password cũ dạng rõ hoặc mã hóa hai chiều. | Người có quyền DB/key có thể lấy lại mật khẩu lịch sử. | Chỉ lưu password KDF record với salt và cost phù hợp. |
| Lưu thêm `SHA256(password)` để kiểm tra nhanh. | Tạo điểm yếu cho dò đoán ngoại tuyến nếu bảng phụ bị lộ. | Tránh digest nhanh; kiểm tra bằng KDF hoặc kiến trúc được đánh giá cẩn thận. |
| Không kiểm tra mật khẩu hiện tại. | Người dùng có thể “đổi” thành chính password đang dùng. | Check current record **cùng** các record lịch sử. |
| Quên lưu salt hoặc cost của record cũ. | Không xác minh được lịch sử sau nâng cấp thuật toán. | Giữ toàn bộ metadata KDF/PHC/MCF hoặc schema legacy. |
| Dùng Argon2id verifier để kiểm tra hash bcrypt/PBKDF2. | Lỗi format, từ chối nhầm hoặc bỏ qua lịch sử. | Điều phối verifier theo scheme/version và allowlist. |
| Bỏ qua record không verify được rồi cho phép thay. | Có thể tái sử dụng mật khẩu đã dùng nhưng không được kiểm tra. | Fail closed, ghi nhận lỗi nội bộ và có quy trình khôi phục/legacy. |
| Tăng lịch sử lên hàng trăm mục không đo tải. | Chậm, cạn CPU/RAM, tăng dữ liệu nhạy cảm. | Giữ `N` có lý do, giới hạn KDF đồng thời và benchmark. |
| Đưa KDF vào transaction DB dài. | Giữ lock lâu và gây tranh chấp. | Tính ngoài transaction, rồi CAS và transaction ngắn. |
| Chỉ kiểm tra lịch sử trước DB write, không kiểm soát version. | Hai yêu cầu đồng thời có thể ghi đè, bỏ sót lịch sử. | Version/CAS + transaction, retry với snapshot mới. |
| Xóa phiên trước khi transaction đổi mật khẩu commit. | Giao dịch thất bại nhưng người dùng vẫn bị mất phiên. | Quyết định hành động hậu commit, có cơ chế event/outbox thích hợp. |
| Ghi `password` hoặc `history` vào log để debug. | Làm lộ bí mật hoặc nhiều hash để thử đoán ngoại tuyến. | Chỉ log metadata an toàn, phân quyền log/backup. |

## 13. Tình huống thực hành

**Tình huống A — Cùng một password nhưng hai Argon2id hash khác nhau.** Người dùng muốn đổi lại mật khẩu dùng tháng trước. Ứng dụng tạo hash mới bằng salt mới, so chuỗi với lịch sử rồi kết luận không trùng.

*Phân tích:* Đây là lỗi phổ biến. Phải dùng `verify(historical_hash, candidate)` để thư viện lấy đúng salt/cost cũ. Nếu khớp, từ chối theo chính sách bất kể hai PHC string khác nhau.

**Tình huống B — Lịch sử gồm cả bcrypt và Argon2id.** Hệ thống đã di chuyển sang Argon2id, nhưng 2 trong 5 bản ghi trước là bcrypt với những tiền tố khác nhau.

*Phân tích:* Mỗi record cần scheme/version đáng tin và verifier tương ứng. Không đổi prefix hay thử bằng Argon2id cho record bcrypt. Cần biết giới hạn byte và encoding của thư viện bcrypt cũ; nếu không thể verify an toàn, dùng đường xử lý legacy đã được phê duyệt.

**Tình huống C — Hai tab đổi mật khẩu đồng thời.** Tab A và B cùng đọc current `P1`, history `[P0]`; A đổi thành `P2`, B cũng đổi thành `P2` trước khi nhìn thấy cập nhật của A.

*Phân tích:* Nếu không có CAS, cả hai có thể được chấp nhận và lịch sử bị cập nhật sai. Với CAS theo password version, chỉ một transaction thắng; request còn lại phải đọc lại current/history và kiểm tra lại ứng viên, khi đó `P2` bị phát hiện là đang dùng.

**Tình huống D — Chi phí kiểm tra tăng mạnh.** Mỗi record Argon2id tiêu thụ khoảng 64 MiB, và dịch vụ chạy song song 6 phép verify cho mỗi request đổi mật khẩu.

*Phân tích:* Một request có thể cần khoảng 384 MiB cho các vùng nhớ chủ đạo, chưa tính overhead. Cần giới hạn lịch sử, tránh parallelize mù quáng, giới hạn KDF đồng thời và benchmark dưới tải.

**Tình huống E — Password cũ bị lộ, người dùng chỉ đổi hậu tố năm.** Người dùng thay `Example-2025!` bằng `Example-2026!`; history check thông báo không trùng.

*Phân tích:* Lịch sử chỉ phát hiện **trùng chính xác theo quy tắc verifier**, không phát hiện toàn bộ kiểu mật khẩu dễ đoán liên quan đến mật khẩu cũ. Cần chính sách chống mật khẩu phổ biến/đã lộ, hướng dẫn dùng password manager và MFA; đừng tự lưu plaintext cũ để tính độ tương tự.

**Tình huống F — Lịch sử có record PBKDF2 bị thiếu salt.** Một phần dữ liệu migration đã lỗi, code bỏ qua record không parse được rồi xác nhận ứng viên an toàn.

*Phân tích:* Không có cơ sở để tuyên bố ứng viên không trùng record ấy. Cần fail closed, cảnh báo nội bộ và áp dụng luồng phục hồi/điều tra theo chính sách; không tự sửa salt hay bịa tham số.

### Ma trận kiểm thử quan trọng

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Candidate trùng current password | Từ chối, không ghi DB. |
| Candidate trùng một trong `N` mật khẩu trước | Từ chối, không tiết lộ vị trí record. |
| Candidate hoàn toàn mới | Tạo hash với salt mới, transaction thành công. |
| Hai lần hash cùng một password với salt khác nhau | Vẫn phát hiện tái sử dụng bằng verify. |
| Cũ và mới dùng cost Argon2id khác nhau | Verify được theo cost cũ được cho phép. |
| Record bcrypt/scrypt/PBKDF2 legacy | Dùng đúng verifier/params và giới hạn riêng. |
| Record thiếu salt, digest sai format hoặc cost quá lớn | Fail closed, lỗi nội bộ; không cập nhật mật khẩu. |
| History còn 0, 1, N hoặc vượt N record | Giữ đúng số record được phép; không truy vấn không giới hạn. |
| Hai request đổi password trùng/khác nhau đồng thời | CAS ngăn ghi đè; lịch sử nhất quán sau commit. |
| DB lỗi sau UPDATE nhưng trước INSERT/DELETE | Rollback toàn bộ, không để state bị nửa chừng. |
| Mật khẩu chứa khoảng trắng/Unicode | Không `trim` hoặc normalize khác với lúc tạo hash. |
| KDF timeout/rate limit/worker bị hủy | Không coi đó là “không trùng”; không tạo hash mới khi chưa kiểm tra đủ. |
| Sau đổi mật khẩu, thông báo và quản lý phiên | Không lộ password/hash; hành động sau commit theo chính sách. |

## 14. Checklist triển khai

- [ ] Xác định rõ phạm vi `N` mật khẩu cũ và **luôn kiểm tra cả mật khẩu hiện tại**.
- [ ] Không ép đổi mật khẩu theo lịch tùy tiện chỉ để tạo history; phân biệt với yêu cầu xử lý mật khẩu bị xâm phạm.
- [ ] Lưu chỉ password hash record đầy đủ, **không lưu plaintext, ciphertext hoặc digest nhanh phụ trợ**.
- [ ] Dùng CSPRNG tạo salt mới cho mỗi lần tạo hash; không so sánh trực tiếp hai chuỗi hash có salt khác.
- [ ] Verify ứng viên với current và các record lịch sử bằng đúng thuật toán/phiên bản/cost đã lưu.
- [ ] Có danh sách thuật toán và cost legacy được phép; không âm thầm bỏ qua record sai/hết hỗ trợ.
- [ ] Kiểm tra giới hạn chiều dài, định dạng, salt, digest và KDF cost trước khi thực thi.
- [ ] Giới hạn `N`, số KDF đồng thời, rate limit và timeout; đo CPU/RAM/độ trễ dưới tải thật.
- [ ] Xác minh quyền đổi mật khẩu, CSRF và bước xác thực lại/MFA khi chính sách yêu cầu.
- [ ] Kiểm tra mật khẩu mới theo chính sách hiện hành, bao gồm tránh mật khẩu phổ biến hoặc đã lộ.
- [ ] Transaction chuyển current sang history, cập nhật hash mới và cắt history **nguyên tử**.
- [ ] Dùng version/CAS để tránh race; nếu CAS thua phải đọc lại và kiểm tra lại history.
- [ ] Không log password, password confirmation, full hash record, salt, pepper hay recovery token.
- [ ] Quản lý quyền đọc lịch sử, retention, backup, xóa tài khoản và sự cố rò rỉ hash.
- [ ] Sau commit, xử lý phiên/token và gửi thông báo an toàn, có thể dùng outbox.
- [ ] Kiểm thử trùng current, trùng history, migration legacy, record lỗi, Unicode và đổi đồng thời.

## 15. Ghi nhớ

**Kiểm tra lịch sử mật khẩu không phải so sánh các chuỗi hash.** Vì Argon2id, bcrypt, scrypt và PBKDF2 sử dụng salt và tham số khác nhau, cách đúng là **verify mật khẩu mới được đề xuất với từng password hash record** của mật khẩu hiện tại và lịch sử, theo đúng thuật toán/cấu hình của mỗi record.

Hệ thống cần lưu lịch sử **có giới hạn**, kiểm tra format và work factor trước khi chạy KDF, xử lý lỗi legacy theo hướng **fail closed**, và thực hiện cập nhật **nguyên tử có version/CAS** để không bỏ sót lịch sử khi nhiều yêu cầu đổi mật khẩu đồng thời. Kết hợp với xác thực lại, MFA, chính sách chống mật khẩu đã lộ, quản lý phiên và không ghi log bí mật sẽ bảo vệ toàn bộ vòng đời đổi mật khẩu.

### Tài liệu tham khảo

- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — chính sách mật khẩu, tránh buộc thay theo chu kỳ không có lý do và yêu cầu kiểm tra bí mật xác thực.
- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — quy trình đổi mật khẩu, xác thực lại, chống lạm dụng và quản lý phiên.
- OWASP, [Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) — khôi phục mật khẩu và quản lý token an toàn.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salt, work factor và nâng cấp hash.
- RFC 9106, [Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — phiên bản, đầu vào và tham số của Argon2.
- [argon2-cffi documentation](https://argon2-cffi.readthedocs.io/) — `PasswordHasher.verify` và xử lý định dạng Argon2id.
