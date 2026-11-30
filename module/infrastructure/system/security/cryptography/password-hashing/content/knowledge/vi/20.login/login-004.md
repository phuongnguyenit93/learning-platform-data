# Khóa tài khoản sau đăng nhập thất bại: thiết kế, giới hạn và vận hành an toàn

## 1. Khóa tài khoản sau thất bại là gì?

**Khóa tài khoản sau thất bại** (*account lockout*) là cơ chế tạm thời hạn chế hoặc từ chối những lần thử xác thực tiếp theo khi một tài khoản đã có quá nhiều lần đăng nhập sai theo chính sách. Ví dụ, một dịch vụ có thể giới hạn số lần nhập sai trong một khoảng quan sát, rồi áp dụng thời gian chờ trước khi chấp nhận lượt thử mới.

Mục tiêu chính là tăng chi phí của **đoán mật khẩu trực tuyến** (*online guessing*), đồng thời giúp phát hiện hành vi bất thường như credential stuffing và password spraying. Tuy nhiên, khóa tài khoản cũng tạo ra rủi ro: **người không sở hữu tài khoản có thể cố ý nhập sai để ngăn người dùng hợp lệ đăng nhập**. Do đó, khóa cứng không phải lúc nào cũng là lựa chọn tốt nhất; cần phối hợp với giới hạn tốc độ, đánh giá rủi ro, trì hoãn hoặc bước xác thực bổ sung.

Bài **“Khóa tài khoản sau thất bại”** thuộc chương **Đăng nhập** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Module nhằm lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt và PBKDF2, thực hành salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Cơ chế khóa sau thất bại thuộc **bảo vệ quy trình đăng nhập trực tuyến**; nó không thay thế password KDF khi cơ sở dữ liệu hash bị lộ.

Sau bài này, bạn có thể:

- Phân biệt **account lockout**, **rate limiting**, **trì hoãn tăng dần** và **step-up authentication**.
- Xác định ngưỡng thất bại, cửa sổ quan sát, thời gian khóa, phạm vi đếm và điều kiện mở khóa.
- Thiết kế luồng đăng nhập tránh lộ sự tồn tại của tài khoản hoặc tạo cơ chế từ chối dịch vụ nhắm vào người dùng.
- Quản lý bộ đếm và trạng thái khóa **nguyên tử** khi nhiều request hay nhiều instance xử lý đồng thời.
- Kết hợp khóa/tạm hoãn với Argon2id, bcrypt, scrypt, PBKDF2, MFA và kiểm soát tài nguyên.
- Viết thử logic chính sách khóa, lập ma trận kiểm thử và xử lý tình huống vận hành.

## 2. Mô hình đe dọa: trực tuyến khác ngoại tuyến

### Đoán mật khẩu trực tuyến

Trong tấn công trực tuyến, kẻ tấn công gửi mật khẩu ứng viên tới API đăng nhập và chờ hệ thống trả lời. Máy chủ có thể quan sát số lần thử, địa chỉ mạng, thiết bị, trạng thái tài khoản và những tín hiệu khác. Nhờ vậy hệ thống có thể:

- Giới hạn số lượt thử theo tài khoản và nguồn yêu cầu.
- Tạm khóa hoặc áp dụng thời gian chờ sau một chuỗi thất bại.
- Yêu cầu xác thực bổ sung hoặc xử lý rủi ro.
- Phát hiện mẫu thử nhiều mật khẩu trên một tài khoản hoặc một mật khẩu trên nhiều tài khoản.

### Đoán mật khẩu ngoại tuyến

Trong tấn công ngoại tuyến, đối thủ đã có **password hash record** và có thể thử ứng viên trên phần cứng của mình mà không gọi API đăng nhập. Khi đó **rate limit hoặc lockout của API không hạn chế trực tiếp** số phép thử ngoại tuyến.

Phòng thủ ngoại tuyến cần **password KDF** như Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt riêng và work factor phù hợp. Phòng thủ trực tuyến cần bổ sung throttling, giám sát, MFA và chính sách phiên. Cả hai nhóm biện pháp đều quan trọng.

| Rủi ro | Password KDF và salt | Khóa tài khoản / rate limit |
| --- | --- | --- |
| Đối thủ thử hàng triệu ứng viên trên hash bị đánh cắp | Tăng chi phí từng phép thử; salt hạn chế tái sử dụng phép tính giữa nhiều bản ghi. | Không kiểm soát được quá trình thử trên phần cứng của đối thủ. |
| Bot thử nhiều mật khẩu qua endpoint đăng nhập | Máy chủ phải tính KDF để xác minh; chi phí có thể bị lợi dụng làm DoS. | Giảm tần suất hoặc số request được phép tiến đến KDF. |
| Credential stuffing bằng mật khẩu đã lộ từ nơi khác | Không ngăn được việc mật khẩu đúng được thử ngay lần đầu. | Có thể giảm tốc độ thử hàng loạt; MFA là lớp phòng vệ quan trọng. |
| Kẻ tấn công cố tình khóa tài khoản nạn nhân | Không trực tiếp giải quyết. | Chính sách khóa cứng có thể **tạo ra** nguy cơ DoS nhắm tài khoản. |

## 3. Khóa cứng không phải biện pháp duy nhất

Một hệ thống có thể dùng các cách phản ứng khác nhau khi có nhiều lần đăng nhập sai:

| Biện pháp | Cách hoạt động | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- | --- |
| **Temporary lockout** | Từ chối thử mật khẩu cho tài khoản trong một thời gian. | Hạn chế số lần đoán trên tài khoản đó. | Dễ bị lạm dụng để khóa tài khoản người khác. |
| **Progressive delay** | Tăng thời gian chờ giữa những lần thử thất bại. | Có thể giảm tốc độ bot mà ít cứng nhắc hơn khóa dài. | Nếu giữ kết nối đồng bộ để chờ, bot có thể chiếm worker; cần thiết kế backpressure. |
| **Rate limit** | Giới hạn request theo tài khoản, IP, nhóm nguồn hoặc tín hiệu rủi ro. | Kiểm soát tải và các kiểu đoán quy mô lớn. | IP dùng chung hoặc nguồn phân tán khiến một khóa giới hạn đơn lẻ không đủ. |
| **Step-up authentication** | Yêu cầu thêm yếu tố hoặc bước xác minh khi rủi ro tăng. | Có thể cho người dùng hợp lệ tiếp tục mà không khóa cứng. | Cần cơ chế xác thực bổ sung được thiết kế chống lạm dụng. |
| **Phát hiện và phản ứng theo rủi ro** | Kết hợp hành vi tài khoản, mạng, thiết bị, lịch sử và tín hiệu bất thường. | Linh hoạt trước password spraying, credential stuffing. | Dễ phát sinh false positive, cần giám sát và bảo vệ quyền riêng tư. |

**Khuyến nghị thiết kế:** dùng rate limit nhiều lớp làm nền tảng; xem temporary lockout là **một phản ứng có điều kiện**, không phải cơ chế duy nhất. Tài khoản quan trọng hoặc bị nhắm mục tiêu lặp lại có thể cần lựa chọn khác như step-up, trì hoãn có giới hạn hoặc quy trình khôi phục.

Không dùng CAPTCHA như **lớp bảo vệ duy nhất**. CAPTCHA có thể hỗ trợ đánh giá rủi ro, nhưng không thay thế giới hạn tốc độ, MFA, phòng chống bot và giới hạn KDF đồng thời; cũng cần cân nhắc khả năng tiếp cận của người dùng.

## 4. Những tham số cấu thành chính sách khóa

| Tham số | Câu hỏi cần trả lời | Ví dụ minh họa, không phải giá trị bắt buộc |
| --- | --- | --- |
| **Threshold** | Sau bao nhiêu lần thất bại thì áp dụng biện pháp? | 5 lần sai. |
| **Observation window** | Đếm thất bại trong khoảng nào? | 15 phút kể từ lần sai đầu tiên. |
| **Lockout duration** | Từ chối thêm bao lâu? | 10 phút. |
| **Counter scope** | Đếm theo tài khoản, IP, cặp tài khoản–IP hay tín hiệu khác? | Bộ đếm tài khoản và một giới hạn mạng độc lập. |
| **Reset rule** | Khi nào xóa số lần sai? | Hết cửa sổ; hoàn tất đăng nhập hợp lệ theo chính sách. |
| **Escalation** | Có tăng thời gian chờ khi lặp lại nhiều đợt không? | Tăng dần đến một trần đã xác định. |
| **Recovery path** | Người dùng hợp lệ làm gì nếu bị khóa? | Chờ hết hạn hoặc dùng quy trình mở khóa/khôi phục đã xác thực. |
| **Failure semantics** | Lỗi nào tính vào bộ đếm? | Sai mật khẩu; không tự coi lỗi hạ tầng hay timeout KDF là sai mật khẩu. |

Ví dụ một chính sách demo: **5 lần sai trong 15 phút → tạm khóa thử mật khẩu 10 phút**. Mức này chỉ phục vụ giải thích thuật toán; ứng dụng thực phải căn cứ mô hình đe dọa, lượng người dùng, khả năng khôi phục, yêu cầu vận hành và dữ liệu thực tế. Không lấy một con số từ ví dụ làm chuẩn áp dụng cho mọi dịch vụ.

### Cửa sổ đếm không phải thời gian khóa

Giả sử lần sai đầu ở phút 0, các lần sai tiếp theo ở phút 2, 4, 6 và 8. Nếu policy nói “5 thất bại trong cửa sổ 15 phút”, tài khoản đạt ngưỡng tại phút 8; thời gian khóa 10 phút được tính **từ khi kích hoạt khóa**, tức đến phút 18 trong ví dụ.

Không được nhầm “cửa sổ đếm 15 phút” thành “khóa 15 phút”. Ngoài ra, có nhiều cách định nghĩa cửa sổ: bắt đầu từ lần sai đầu, sliding window thực sự, hoặc giới hạn theo bucket thời gian. Phải chọn một cách rõ ràng và kiểm thử các mốc biên.

### Khóa tài khoản hay chỉ khóa việc nhập mật khẩu?

Một hệ thống có thể **tạm dừng xác minh password mới** nhưng vẫn cho phép các thao tác an toàn đã có kiểm soát, chẳng hạn liên hệ hỗ trợ hoặc khôi phục tài khoản qua kênh độc lập đã xác thực. Không nên biến việc nhập sai liên tục thành **vô hiệu hóa tài khoản vĩnh viễn** mà người ngoài có thể kích hoạt.

Quy tắc cụ thể cho phiên đã đăng nhập, refresh token, MFA đang chờ và thao tác quản trị phải được định nghĩa riêng. Một lần nhập mật khẩu sai **không mặc nhiên chứng minh tài khoản đã bị chiếm quyền** và không luôn đòi hỏi thu hồi mọi phiên đang hợp lệ.

## 5. Máy trạng thái của lockout

Một mô hình đơn giản có ba trạng thái:

- **READY:** cho phép thử mật khẩu sau khi qua các giới hạn chung.
- **THROTTLED / LOCKED:** tạm thời từ chối thử mới, có mốc hết hạn hoặc điều kiện phục hồi rõ ràng.
- **RECOVERY / STEP-UP:** luồng tùy chọn để người dùng có thể tiếp tục theo cơ chế xác thực độc lập đã được thiết kế chống lạm dụng.

```mermaid
flowchart TD
    A["READY: cho phép thử sau kiểm tra rate limit"] --> B["Verify password bằng KDF"]
    B --> C{"Mật khẩu khớp?"}
    C -- "Không" --> D["Ghi nhận thất bại nguyên tử"]
    D --> E{"Đạt ngưỡng chính sách?"}
    E -- "Chưa" --> A
    E -- "Có" --> F["LOCKED đến thời điểm hết hạn"]
    F --> G{"Đã hết hạn hoặc mở khóa an toàn?"}
    G -- "Chưa" --> H["Từ chối thử mới; trả thông báo chung"]
    H --> F
    G -- "Rồi" --> A
    C -- "Có" --> I["Kiểm tra tài khoản, MFA và điều kiện khác"]
    I --> J{"Hoàn tất xác thực?"}
    J -- "Có" --> K["Cấp phiên; xử lý reset counter theo policy"]
    J -- "Chưa" --> L["Không cấp phiên; xử lý thách thức bổ sung"]
```

Sơ đồ minh họa phần **logic chính sách**, không thay thế luồng chống bot, xử lý tài khoản không tồn tại, chống dò tìm tài khoản, giới hạn concurrency và phân phối trạng thái giữa nhiều instance.

**Điểm quan trọng:** trạng thái `LOCKED` phải có nguồn dữ liệu thống nhất giữa các máy chủ xử lý đăng nhập. Không thể dùng một biến đếm cục bộ trong một tiến trình rồi kỳ vọng khóa có hiệu lực trên mọi instance.

## 6. Đặt kiểm soát ở đâu trong luồng đăng nhập?

Một luồng có kiểm soát tài nguyên có thể được tổ chức như sau:

```text
HTTPS request
  -> Giới hạn body / schema / UTF-8 / kích thước
  -> Rate limit nguồn yêu cầu và chính sách chống bot
  -> Tra cứu tài khoản theo định danh đã chuẩn hóa riêng
  -> Kiểm tra trạng thái lockout + đặt chỗ thực thi KDF nguyên tử
  -> Kiểm tra password hash record và giới hạn cost
  -> Verify password với salt/thuật toán/param của hash đã lưu
  -> Ghi nhận sai đúng loại hoặc chuyển sang bước MFA
  -> Quyết định phiên sau toàn bộ xác thực
```

Từng lớp nhằm giải quyết vấn đề riêng:

1. **Rate limit tại rìa hệ thống** giảm số request trước khi gọi hàm băm tốn tài nguyên.
2. **Account gate** giới hạn số lượt thử và trạng thái khóa cho từng tài khoản.
3. **Concurrency budget** giới hạn số phép Argon2id/scrypt/bcrypt/PBKDF2 thực sự chạy song song.
4. **Password verifier** dùng đúng hash, salt và cost của record; không tạo hash mới có salt mới rồi so chuỗi.
5. **MFA và chính sách phiên** quyết định quyền truy cập sau khi mật khẩu đã khớp.

### Tài khoản không tồn tại

Nếu tên tài khoản không tìm thấy, không nên tạo record lockout vĩnh viễn cho từng định danh tùy ý mà bot gửi; làm vậy có thể gây tăng bộ nhớ hoặc kho dữ liệu. Đồng thời, phản hồi không nên tiết lộ “không tồn tại” so với “mật khẩu sai” thông qua nội dung lỗi hoặc chênh lệch thời gian dễ đoán.

Một số hệ thống dùng **dummy password hash** để tạo chi phí xác minh gần giống cho tài khoản không tồn tại. Tuy nhiên, dummy KDF cũng tiêu tốn CPU/RAM và cần nằm trong rate limit cùng ngân sách đồng thời. Cân bằng khả năng chống dò tài khoản với rủi ro DoS, thay vì cho phép bất kỳ tên ngẫu nhiên nào buộc máy chủ chạy KDF không giới hạn.

## 7. Lưu và cập nhật trạng thái khóa theo cách nhất quán

Một bản ghi trạng thái có thể chứa:

| Trường | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `account_id` | Định danh nội bộ của tài khoản. | Dùng khóa chuẩn, không tạo từ email chưa được xác minh. |
| `failure_count` | Số lần sai trong cửa sổ hiện tại. | Chỉ tăng đối với loại thất bại được policy quy định. |
| `window_started_at` | Mốc bắt đầu cửa sổ đếm. | Sử dụng đồng hồ thời gian nhất quán và dữ liệu thời gian có timezone. |
| `locked_until` | Hạn tạm khóa. | Rỗng khi không khóa; so sánh bằng nguồn thời gian tin cậy của hệ thống. |
| `state_version` | Phiên bản cập nhật. | Hỗ trợ kiểm soát race hoặc optimistic locking. |
| `in_flight` hoặc reservation | Lượt xác minh đã được cho phép nhưng chưa có kết quả. | Cần giới hạn/TTL để không vượt ngưỡng khi nhiều request cùng lúc. |

Đây là mô hình tham khảo, không buộc mọi hệ thống phải tạo các cột giống nhau. Trạng thái có thể được lưu trong database, kho giới hạn tốc độ phân tán hoặc dịch vụ chuyên dụng. Điều quan trọng là **mọi worker nhìn thấy cùng một chính sách và các cập nhật không bị mất do tranh chấp**.

### Vì sao tăng biến đếm đơn giản là chưa đủ?

Giả sử hệ thống hiện có 4 lần nhập sai và ngưỡng khóa là 5. Hai yêu cầu sai chạy đồng thời:

```text
Request A đọc failure_count = 4
Request B đọc failure_count = 4
Request A ghi failure_count = 5
Request B ghi failure_count = 5
```

Nếu dùng read-modify-write không nguyên tử, một lần sai có thể bị mất. Vấn đề khác: cả hai request có thể được cho vào KDF **trước khi** một request kịp đặt trạng thái khóa. Trong môi trường phân tán, chỉ atomic increment khi hoàn thành KDF chưa đủ để bảo đảm một ngưỡng thử chính xác nếu không quản lý những lượt đang xử lý.

Một thiết kế chắc chắn cần:

- **Atomic read/check/update** trạng thái và thao tác giữ chỗ admission tại kho dùng chung, bằng transaction, compare-and-swap hoặc script/primitive nguyên tử của datastore.
- **Giới hạn số lượt đang xử lý** theo tài khoản và tổng hệ thống; reservation có timeout để phục hồi khi worker chết.
- **Kết thúc reservation đúng một lần** khi KDF trả kết quả; dùng idempotency token nếu job có thể retry.
- **Không giữ khóa giao dịch database qua toàn bộ phép KDF tốn CPU/RAM** nếu có thể thiết kế reservation ngắn và cập nhật kết quả riêng.
- **Đồng bộ nguồn thời gian và kiểm soát TTL**; không coi timestamp do client gửi là mốc khóa đáng tin.

## 8. Mô phỏng chính sách bằng Python

Đoạn mã sau minh họa **phần quyết định trạng thái**, không phải code đăng nhập production. Nó sử dụng một cửa sổ bắt đầu từ lần thất bại đầu tiên và được đặt lại khi hết hạn; **không phải sliding window đúng nghĩa**. Các con số đều là ví dụ để học.

```python
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class LockPolicy:
    threshold: int = 5
    observation_window: timedelta = timedelta(minutes=15)
    lock_duration: timedelta = timedelta(minutes=10)


@dataclass(frozen=True)
class LockState:
    failure_count: int = 0
    window_started_at: datetime | None = None
    locked_until: datetime | None = None


def is_locked(state: LockState, now: datetime) -> bool:
    return state.locked_until is not None and now < state.locked_until


def record_password_failure(
    state: LockState, now: datetime, policy: LockPolicy
) -> LockState:
    if is_locked(state, now):
        # Request đang bị chặn không được tính như một lần verify thất bại mới.
        return state

    expired_window = (
        state.window_started_at is None
        or now - state.window_started_at >= policy.observation_window
    )
    if expired_window:
        count = 1
        started_at = now
    else:
        count = state.failure_count + 1
        started_at = state.window_started_at

    if count >= policy.threshold:
        return LockState(
            failure_count=0,
            window_started_at=None,
            locked_until=now + policy.lock_duration,
        )
    return LockState(
        failure_count=count,
        window_started_at=started_at,
        locked_until=None,
    )


def record_completed_authentication() -> LockState:
    # Chỉ gọi sau khi đã đáp ứng toàn bộ điều kiện xác thực theo chính sách.
    return LockState()


# Ví dụ thử chính sách (không gọi KDF, không dùng dữ liệu người dùng thật).
policy = LockPolicy()
now = datetime(2026, 1, 1, tzinfo=timezone.utc)
state = LockState()
for i in range(5):
    state = record_password_failure(state, now + timedelta(minutes=i), policy)

assert is_locked(state, now + timedelta(minutes=4))
assert not is_locked(state, now + timedelta(minutes=15))
```

Tại sao đây **chưa phải** giải pháp phân tán hoàn chỉnh?

- Hàm là biến đổi trạng thái thuần, không có transaction hoặc reservation; nếu hai worker cùng đọc `state` rồi lưu kết quả thì vẫn có race condition.
- Hàm chưa làm sạch các timestamp bất hợp lệ hoặc xử lý thay đổi chính sách theo phiên bản; production phải có ràng buộc dữ liệu và nguồn thời gian thống nhất.
- Hàm `record_completed_authentication` không tự quyết định khi nào đăng nhập “hoàn tất”: với tài khoản có MFA, điều đó có thể chỉ xảy ra **sau khi MFA thành công**.
- Trạng thái khóa phải được kiểm tra và thao tác kết thúc lượt thử nguyên tử, tránh xử lý lần sai đã bị timeout, retry hoặc bị khóa đồng thời theo cách không nhất quán.
- Ví dụ không triển khai rate limit, giám sát, phục hồi khi mất kho trạng thái, giao thức mở khóa hoặc cơ chế kiểm soát quyền truy cập.

Trong thực tế, bọc logic vào service điều tiết đăng nhập dùng kho trạng thái chung và các thao tác nguyên tử. Nên thử mô hình concurrency của chính datastore được lựa chọn, thay vì tin rằng unit test tuần tự là đủ.

## 9. Mô hình tích hợp với password verifier

Một luồng ứng dụng có thể được mô tả bằng **pseudocode**:

```text
handle_login(account, candidate, request_context):
    validate_request_shape_and_size()
    if not source_rate_limiter.allow(request_context):
        return generic_rejection()

    user = find_account(account)
    if user does_not_exist:
        apply_anti_enumeration_policy_with_resource_limits()
        return generic_rejection()

    reservation = account_gate.begin_attempt_atomically(user.id)
    if reservation.denied:
        return generic_rejection()

    try:
        if password_record_invalid_or_cost_disallowed(user.password_hash):
            account_gate.abort_attempt(reservation)
            alert_internal_record_error()
            return generic_rejection()

        result = password_verifier.verify(
            stored_hash=user.password_hash,
            candidate=candidate
        )
        if result == WRONG_PASSWORD:
            account_gate.finish_failure_atomically(reservation)
            return generic_rejection()
        if result == RESOURCE_OR_INFRA_ERROR:
            account_gate.abort_attempt(reservation)
            return temporary_unavailable_response()

        account_gate.finish_password_stage_atomically(reservation)
        if user.requires_mfa:
            return start_mfa_challenge_with_separate_throttling()

        verify_account_status_and_policy()
        account_gate.reset_on_full_success_atomically(user.id)
        return issue_session_securely()
    finally:
        account_gate.release_expired_or_unused_reservation_safely(reservation)
```

Đây là **mẫu phân tách trách nhiệm**, không phải API sẵn có. `begin_attempt_atomically`, `finish_failure_atomically` và những thao tác khác cần được thiết kế, triển khai và kiểm thử nhất quán với datastore. `finally` không được ghi đè lên trạng thái đã commit, và mã thực cần bảo đảm **mỗi reservation chỉ được kết thúc một lần**.

Khi verify hash, không dùng một lần `hash(password)` mới để so chuỗi, vì thư viện có thể sinh salt mới. Phải dùng verifier đọc đúng **thuật toán, salt và tham số** đã lưu. Ví dụ `argon2-cffi` có `PasswordHasher.verify(stored_hash, candidate)`; bcrypt, scrypt và PBKDF2 cần API và định dạng tương ứng.

### Có nên xóa bộ đếm ngay khi mật khẩu đúng?

Phụ thuộc chính sách, nhưng phải viết ra rõ ràng. Với MFA, mật khẩu đúng chỉ hoàn tất **giai đoạn password**, chưa nhất thiết là đăng nhập hoàn thành. Nếu xóa toàn bộ bộ đếm và cấp quyền trước khi hoàn thành MFA, có thể tạo hành vi không mong muốn trong quản lý rủi ro.

Một thiết kế là ghi nhận password-stage success và chỉ reset trạng thái sau khi hoàn tất MFA/chính sách tài khoản. Nếu MFA thất bại, áp dụng **throttling riêng cho yếu tố MFA**, không gộp bừa số lần nhập OTP sai vào bộ đếm mật khẩu. Trường hợp password đúng trong lúc khóa đã được kích hoạt bởi các yêu cầu khác cũng cần được quyết định theo chính sách chống race.

## 10. Ngăn kẻ tấn công dùng lockout để từ chối dịch vụ

Rủi ro lớn nhất của account lockout cứng là **ai cũng có thể gửi vài mật khẩu sai cho tài khoản của nạn nhân**. Khi đó người dùng thật có thể bị ngăn đăng nhập dù chưa làm gì sai.

Ví dụ: nếu một tài khoản chỉ cần 5 lần sai để bị khóa 30 phút và mỗi lần hết hạn có thể bị khóa tiếp, bot có thể lặp lại hành vi đó để khiến tài khoản gần như luôn không truy cập được.

Các cách giảm thiểu:

1. **Không dựa duy nhất vào bộ đếm theo tài khoản.** Kết hợp rate limit theo nguồn, mạng, thiết bị, hành vi và tín hiệu rủi ro với phạm vi phù hợp.
2. **Ưu tiên trì hoãn hoặc step-up có kiểm soát** trong những tình huống rủi ro thấp hơn thay vì luôn khóa cứng tài khoản.
3. **Giới hạn thời gian và mức leo thang**. Không để người ngoài kích hoạt khóa vĩnh viễn; có chính sách trần và điều kiện phục hồi.
4. **Thiết kế đường khôi phục xác minh chủ tài khoản** qua yếu tố/luồng đáng tin, không chỉ một liên kết mở khóa dễ bị lạm dụng.
5. **Thông báo hành vi nghi ngờ một cách có giới hạn**, không gửi email/notification cho mọi lần nhập sai để tránh spam hoặc social engineering.
6. **Tránh blocklist IP quá thô** trong mạng NAT, trường học, doanh nghiệp hoặc môi trường dùng chung; dùng nhiều tín hiệu và quan sát false positive.
7. **Áp dụng hạn mức riêng cho chức năng mở khóa/khôi phục** để không biến đường phục hồi thành kênh đoán, spam hoặc chiếm tài khoản.

**Không có lựa chọn miễn phí:** khóa ít gây khó chịu hơn cho server nhưng tạo DoS phía người dùng; cho thử không giới hạn thì tăng nguy cơ dò mật khẩu và chi phí KDF. Chính sách cần đo được cả độ bảo vệ và tỷ lệ người dùng hợp lệ bị ảnh hưởng.

## 11. Tránh tiết lộ tài khoản tồn tại qua phản hồi và timing

Nếu API trả:

```text
User không tồn tại:  "Không có tài khoản này"
User tồn tại, sai:   "Sai mật khẩu"
User tồn tại, khóa:  "Tài khoản A đã bị khóa trong 10 phút"
```

thì người ngoài có thể dùng endpoint để **xác nhận sự tồn tại của tài khoản** và tình trạng lockout. Điều đó đặc biệt nguy hiểm khi danh sách account có giá trị đối với tấn công tiếp theo.

Thay vào đó, với endpoint công khai nên cân nhắc một phản hồi chung không tiết lộ nhánh nội bộ, ví dụ “Không thể đăng nhập bằng thông tin đã cung cấp. Hãy thử lại sau hoặc dùng phương thức khôi phục chính thức.” Mã HTTP, thời gian trả lời, sự khác biệt về header và các side effect (như email cảnh báo) cũng cần được đánh giá về khả năng enumeration.

Không cần làm **mọi request chậm giống nhau tuyệt đối**. Một cơ chế chống timing có thể dùng dummy KDF hoặc trì hoãn phù hợp, nhưng việc bổ sung này không được biến mọi tên ngẫu nhiên thành một phép KDF tốn bộ nhớ không giới hạn. Phải bảo vệ bằng rate limit và ngân sách tài nguyên.

Để hỗ trợ người dùng thật, có thể thông báo trạng thái cụ thể **qua kênh riêng đã được xác minh**, hoặc cung cấp hướng dẫn khôi phục không tiết lộ liệu một địa chỉ email có trong hệ thống hay không.

## 12. Vận hành, quan sát và an toàn log

Ghi nhận sự kiện giúp phát hiện nhiều lần đăng nhập sai, tài khoản bị nhắm mục tiêu và sự cố chính sách. Tuy nhiên, **không ghi mật khẩu hoặc password hash record vào log**.

| Sự kiện / metric | Dữ liệu phù hợp để quan sát | Dữ liệu cần tránh |
| --- | --- | --- |
| `login_failed` | Event code, request ID đáng tin, nhóm nguyên nhân và thời điểm. | Mật khẩu, request body, cookie, token, full hash. |
| `login_throttled` | Nhóm throttle, mã policy, thời gian chờ tổng quát. | Giá trị bí mật hoặc lý do phân biệt tồn tại tài khoản trong log công khai. |
| `account_lock_activated` | Internal ID được bảo vệ hoặc định danh giả danh, thời lượng khóa, policy version. | Email/raw identifier không cần thiết, password, hash record. |
| `account_lock_recovered` | Phương thức phục hồi, mã trạng thái, người/luồng thực hiện theo phân quyền. | Mã OTP, reset token, yếu tố khôi phục dạng rõ. |
| Metric tổng hợp | Tỷ lệ thất bại, lượng throttled, độ trễ KDF p95/p99, số lời gọi đồng thời. | Nhãn có cardinality cao và chứa mật khẩu/PII. |

Khi dùng một mã giả danh tài khoản phục vụ thống kê, cần có cơ chế bảo vệ dữ liệu cá nhân; hash không khóa của email chưa chắc ẩn danh do có thể bị đối chiếu từ điển. Log phải có quyền truy cập tối thiểu, giới hạn thời hạn lưu và chính sách xử lý sự cố.

### Những chỉ số hữu ích

- Số lần thất bại và số tài khoản duy nhất bị tác động theo từng khoảng thời gian.
- Tỷ lệ tài khoản bị tạm khóa, thời gian khóa bình quân và tỷ lệ mở khóa hợp lệ.
- Phần trăm người dùng hoàn tất đăng nhập sau khi bị throttle.
- Tỷ lệ sai do nguồn mạng phân tán, sự gia tăng request trên nhiều tài khoản.
- Thời gian verify KDF, peak CPU/RAM, số phép KDF in-flight, timeout và lỗi do quá tải.
- Chênh lệch tỷ lệ từ chối giữa những nhóm người dùng hoặc mạng có đặc thù khác nhau, nhằm phát hiện false positive.

## 13. Ma trận kiểm thử chính sách khóa

| Trường hợp | Hành vi kỳ vọng |
| --- | --- |
| Dưới ngưỡng thất bại | Không khóa; tiếp tục đếm theo chính sách và vẫn áp dụng rate limit khác. |
| Thất bại đúng bằng ngưỡng | Kích hoạt khóa **một lần** với thời gian hết hạn được lưu nguyên tử. |
| Lần thử trong thời gian khóa | Không chạy KDF mới nếu gate đã từ chối; không cộng thêm một “mật khẩu sai” chưa được kiểm tra. |
| Lần thử đúng tại thời điểm hết hạn | Được đánh giá theo trạng thái không khóa, với các giới hạn khác còn hiệu lực. |
| Cửa sổ quan sát đã hết trước khi đạt ngưỡng | Reset số lần sai theo định nghĩa cửa sổ; không cộng dồn mãi mãi. |
| Mật khẩu đúng, MFA chưa xong | Không cấp phiên; xử lý state theo chính sách hai giai đoạn. |
| MFA sai | Áp dụng kiểm soát riêng cho yếu tố MFA; tránh nhầm với password failure. |
| Request xác minh gây lỗi KDF/DB/timeout | Không tự tính như sai mật khẩu; ghi lỗi nội bộ và fail safely. |
| Hai request sai đồng thời sát ngưỡng | Cập nhật nguyên tử, không mất bộ đếm; admission/reservation hạn chế vượt ngưỡng. |
| Nhiều instance cùng xử lý account | Cùng trạng thái khóa, cùng đồng hồ/TTL, không bypass do session affinity. |
| Bot cố khóa account nạn nhân lặp lại | Chính sách có chống lockout DoS, giới hạn nguồn và đường phục hồi an toàn. |
| Định danh account không tồn tại | Không tạo trạng thái vô hạn, không tiết lộ account qua nội dung/timing. |
| Restart worker hoặc cache failover | Trạng thái có tính nhất quán theo yêu cầu; không mất reservation không giới hạn. |
| Khôi phục tài khoản được xác thực | Xóa/điều chỉnh trạng thái đúng policy, có audit an toàn, không lộ token. |

### Ví dụ kiểm tra logic ở mốc biên

Với mô hình `LockPolicy` ở phần 8:

```python
from datetime import timedelta

start = datetime(2026, 1, 1, tzinfo=timezone.utc)
policy = LockPolicy(
    threshold=3,
    observation_window=timedelta(minutes=5),
    lock_duration=timedelta(minutes=7),
)

state = LockState()
state = record_password_failure(state, start, policy)
state = record_password_failure(state, start + timedelta(minutes=2), policy)
assert not is_locked(state, start + timedelta(minutes=2))

state = record_password_failure(state, start + timedelta(minutes=4), policy)
assert is_locked(state, start + timedelta(minutes=4))
assert is_locked(state, start + timedelta(minutes=10))
assert not is_locked(state, start + timedelta(minutes=11))

# Sau khi hết hạn, một lần sai mới bắt đầu cửa sổ mới.
state = record_password_failure(state, start + timedelta(minutes=12), policy)
assert state.failure_count == 1
assert state.locked_until is None
```

Bài kiểm tra chỉ xác minh logic tuần tự và mốc biên. Cần bổ sung test thật cho tính nguyên tử, retry, cache outage, lockout DoS và việc verifier không bị gọi khi request đã bị từ chối.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Khóa vĩnh viễn sau 3 lần nhập sai từ bất kỳ nguồn nào. | Người ngoài có thể khóa tài khoản người khác lâu dài. | Ưu tiên khóa tạm, giới hạn theo rủi ro và có đường phục hồi xác minh chủ tài khoản. |
| Chỉ rate limit theo IP. | Bot phân tán có thể vượt giới hạn; nhiều người dùng chung NAT có thể bị ảnh hưởng. | Phối hợp tài khoản, mạng, thiết bị và tín hiệu rủi ro. |
| Chỉ đếm bằng biến trong bộ nhớ một instance. | Mất trạng thái khi restart, bypass khi chạy nhiều instance. | Dùng store chung với thao tác nguyên tử/TTL. |
| Tăng `failure_count` bằng read-then-write không có khóa. | Mất cập nhật khi request đồng thời. | Atomic increment/transaction/CAS và reservation khi cần. |
| Cộng cả lỗi hệ thống, timeout, parser error vào sai mật khẩu. | Người dùng bị khóa do lỗi dịch vụ, không phải xác thực sai. | Định nghĩa loại lỗi và chỉ đếm đúng chính sách. |
| Dùng `hash(password)` mới để so chuỗi cũ. | Salt mới khiến xác minh sai. | Dùng KDF verifier với salt và tham số đã lưu. |
| Trả thông báo “tài khoản này bị khóa” chỉ cho account có thật. | Dễ dò account tồn tại và trạng thái của account. | Thiết kế phản hồi công khai chung và kênh hỗ trợ riêng an toàn. |
| Reset mọi bộ đếm ngay khi password đúng dù MFA chưa đạt. | Sai ngữ nghĩa “đăng nhập thành công”, gây nhầm logic rủi ro. | Xác định rõ password-stage và full-auth-stage, throttle MFA riêng. |
| Giữ DB transaction lock trong hàng trăm mili giây KDF. | Gây tranh chấp, latency và giảm throughput. | Dùng admission/reservation ngắn, KDF ngoài transaction kéo dài. |
| Tăng thời gian khóa liên tục không có trần. | Có thể biến vài request xấu thành gián đoạn kéo dài. | Có trần thời gian, phục hồi an toàn và giám sát false positive. |
| Cho user tự mở khóa chỉ bằng email không có xác thực bổ sung. | Dễ lạm dụng mở khóa hoặc quy trình recovery để chiếm tài khoản. | Dùng cơ chế khôi phục được thiết kế và rate limit riêng. |
| Cho rằng lockout bảo vệ hash DB khi bị lộ. | Đối thủ có thể thử hash ngoại tuyến mà không đi qua API. | Dùng Argon2id/scrypt/bcrypt/PBKDF2 với salt, cost phù hợp, mật khẩu khó đoán và kiểm soát lộ dữ liệu. |

## 15. Tình huống thực hành

**Tình huống A — Kẻ tấn công khóa tài khoản giám đốc.** Dịch vụ khóa 24 giờ ngay khi có 5 lần sai, không phân biệt nguồn yêu cầu. Bot có thể đoán sai 5 lần mỗi ngày.

*Phân tích:* Chính sách tạo điều kiện từ chối dịch vụ nhắm tài khoản. Cần đánh giá lại khóa cứng, dùng rate limit theo nguồn, trì hoãn/step-up, giới hạn thời gian, giám sát và kênh khôi phục an toàn; không đơn giản tăng work factor của password KDF để giải quyết.

**Tình huống B — Password spraying qua nhiều tài khoản.** Một bot thử cùng một mật khẩu phổ biến trên hàng nghìn tên đăng nhập; mỗi tài khoản chỉ có một lần sai nên không chạm ngưỡng khóa.

*Phân tích:* Bộ đếm theo từng tài khoản không đủ. Cần phát hiện hành vi trải rộng nhiều tài khoản, giới hạn nguồn và các tín hiệu rủi ro; MFA, kiểm tra mật khẩu đã lộ và mật khẩu duy nhất cũng quan trọng.

**Tình huống C — Hai instance xử lý song song sát ngưỡng.** A và B cùng đọc `failure_count=4`, cả hai đều cho gọi Argon2id và ghi lại `5`.

*Phân tích:* Phải xử lý lost update và số request in-flight bằng trạng thái dùng chung, atomic update/reservation, timeout và giới hạn concurrency. KDF cần được tính trong ngân sách RAM vì hai lời gọi đồng thời có thể làm tăng memory cost.

**Tình huống D — Thời gian khóa chưa hết nhưng người dùng yêu cầu đặt lại mật khẩu.** Tính năng reset mật khẩu xóa mọi trạng thái khóa theo một liên kết không giới hạn lượt thử.

*Phân tích:* Quy trình reset/mở khóa phải xác minh quyền sở hữu, kiểm soát token, rate limit và audit. Sau khi khôi phục thành công, cách xóa bộ đếm/khóa phải theo chính sách rõ ràng; không để email chưa được xác minh hay link yếu trở thành đường bypass.

**Tình huống E — Một yêu cầu login lỗi vì database timeout.** Code catch tất cả exception như sai mật khẩu, rồi tăng bộ đếm và khóa tài khoản người dùng.

*Phân tích:* Lỗi hạ tầng không chứng minh mật khẩu sai. Cần phân loại `WRONG_PASSWORD`, `INVALID_RECORD`, `INFRA_FAILURE`, `RATE_LIMITED`, xác định những loại thực sự tính vào ngưỡng, phản hồi chung nhưng quan sát nội bộ riêng.

**Tình huống F — Phân biệt người dùng tồn tại qua trạng thái khóa.** API trả 429 kèm thời gian khóa cho tài khoản hợp lệ, còn tên đăng nhập không tồn tại luôn trả 401 tức thì.

*Phân tích:* Những khác biệt này có thể giúp liệt kê tài khoản. Cần thiết kế chính sách phản hồi và timing đủ nhất quán trong phạm vi mô hình đe dọa, không quên ngân sách tài nguyên nếu sử dụng dummy KDF.

### Checklist triển khai khóa tài khoản sau thất bại

- [ ] Phân biệt offline guessing và online guessing; lockout không thay thế password KDF.
- [ ] Có rate limit nhiều lớp, không chỉ một bộ đếm tài khoản hoặc một địa chỉ IP.
- [ ] Định nghĩa rõ threshold, cửa sổ quan sát, thời gian khóa, quy tắc reset và điều kiện khôi phục.
- [ ] Xem xét nguy cơ **targeted lockout DoS** trước khi áp dụng khóa cứng hoặc khóa vĩnh viễn.
- [ ] Chỉ đếm thất bại xác thực thuộc policy; không cộng parser, database hay KDF error như sai mật khẩu.
- [ ] Lưu trạng thái ở store chung; thao tác check/increment/lock và KDF reservation an toàn khi có concurrency.
- [ ] Giới hạn số phép KDF đồng thời, timeout và hàng đợi; tránh giữ transaction DB trong suốt KDF.
- [ ] Verify bằng hash/salt/cost đã lưu; rehash với salt mới chỉ sau khi password đúng.
- [ ] Quản lý riêng giai đoạn password, MFA và quyết định cấp phiên.
- [ ] Hạn chế account enumeration qua response text, HTTP status, timing và side effects.
- [ ] Mở khóa/khôi phục bằng cơ chế xác thực, có rate limit và audit; không spam thông báo.
- [ ] Không log mật khẩu, hash record, OTP, reset token hoặc dữ liệu bí mật khác.
- [ ] Giám sát false positive, tỷ lệ khóa, độ trễ đăng nhập và tài khoản bị nhắm mục tiêu.
- [ ] Kiểm thử mốc biên, race condition, phân tán, store outage, password spraying và lockout DoS.

## 16. Ghi nhớ

**Khóa tài khoản sau thất bại** là một cách giảm tốc độ đoán mật khẩu **qua hệ thống đăng nhập**, nhưng có thể bị lạm dụng để ngăn người dùng hợp lệ truy cập. Vì vậy thiết kế tốt cần xác định chính xác **đếm lỗi nào, trong khoảng nào, khóa bao lâu, cập nhật trạng thái ra sao và mở khóa bằng cách nào**, đồng thời phối hợp rate limit, trì hoãn, step-up authentication và phát hiện hành vi phân tán.

Password hashing và account lockout bảo vệ các bề mặt khác nhau: **Argon2id, scrypt, bcrypt, PBKDF2** với salt và work factor thích hợp làm tăng chi phí tấn công trên hash bị lộ; **rate limit/lockout/MFA** bảo vệ đường đăng nhập trực tuyến. Kết hợp chúng với trạng thái nguyên tử, giới hạn KDF đồng thời, phản hồi không lộ tài khoản, giám sát và quản lý phiên an toàn mới tạo thành hệ thống đăng nhập vững chắc.

### Tài liệu tham khảo

- OWASP, [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — login throttling, account lockout, phản hồi lỗi chung và các nguy cơ liên quan.
- OWASP, [Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) — chống credential stuffing và password spraying bằng nhiều lớp.
- OWASP, [Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — salt, Argon2id, bcrypt, scrypt, PBKDF2 và nâng cấp hash.
- NIST, [SP 800-63B: Digital Identity Guidelines](https://pages.nist.gov/800-63-4/sp800-63b.html) — giới hạn thử xác thực, bảo vệ bí mật và quản lý authenticator.
- OWASP, [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — ghi sự kiện bảo mật và tránh rò thông tin nhạy cảm trong log.
