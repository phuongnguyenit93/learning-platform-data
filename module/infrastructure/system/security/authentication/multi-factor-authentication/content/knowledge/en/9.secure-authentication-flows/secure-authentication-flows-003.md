# Thời hạn, tính dùng một lần và xử lý thử thách đồng thời

Trong xác thực đa yếu tố (Multi-Factor Authentication – **MFA**), **thử thách xác thực (*authentication challenge*)** là yêu cầu có ngữ cảnh mà bộ xác minh (*verifier*) đưa ra để người dùng chứng minh quyền kiểm soát một authenticator. Một challenge có thể yêu cầu nhập mã TOTP, xác nhận push hoặc tạo chữ ký WebAuthn/FIDO2.

Ba thuộc tính quyết định một luồng MFA có an toàn hay không:

1. **Thời hạn (*expiration/freshness*):** bằng chứng chỉ được chấp nhận trong khoảng thời gian và ngữ cảnh được phép.
2. **Tính dùng một lần (*single use/replay resistance*):** bằng chứng đã được chấp nhận không thể tiếp tục được sử dụng để xác thực giao dịch khác hoặc tạo thêm phiên ngoài ý định.
3. **Xử lý đồng thời (*concurrency safety*):** nhiều request, thiết bị, tab hoặc verifier instance cùng xử lý không được làm một challenge bị chấp nhận hai lần, hồi sinh sau khi hủy hoặc gắn nhầm phiên.

Các nguyên tắc này áp dụng cho website, ứng dụng di động, dịch vụ định danh và các hệ thống truy cập nói chung. Bài thuộc chương **Thiết kế luồng xác thực an toàn** và tập trung vào thiết kế bảo mật, **không phụ thuộc ngôn ngữ lập trình hoặc sản phẩm MFA**.

Sau bài học, bạn có thể phân biệt challenge với mã OTP, lập mô hình trạng thái xác thực, xây nguyên tắc cập nhật nguyên tử, xác định các trường hợp cạnh tranh và lập ma trận kiểm thử chống replay, hết hạn và lỗi đồng thời.

## 1. Challenge, mã xác thực và giao dịch: ba khái niệm khác nhau

Một lần xác thực MFA có thể liên quan đến nhiều đối tượng:

| Đối tượng | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Authentication transaction** | Giao dịch đăng nhập/step-up cụ thể, gắn với tài khoản, phiên, mục đích và chính sách. | “Nâng mức phiên S để xem chức năng quản trị”. |
| **Challenge** | Yêu cầu/bằng chứng cần hoàn tất trong giao dịch, được server phát hành và quản lý trạng thái. | Nonce cho WebAuthn, request ID cho push, lần yêu cầu nhập TOTP. |
| **Authenticator** | Phương tiện người dùng kiểm soát để tạo bằng chứng. | Khóa bảo mật, ứng dụng TOTP, điện thoại phê duyệt. |
| **Proof / response** | Bằng chứng thực tế do authenticator tạo hoặc người dùng cung cấp. | WebAuthn assertion, mã TOTP hoặc phản hồi push đã xác thực. |
| **Credential** | Dữ liệu liên kết authenticator với tài khoản mà verifier có thể dùng để xác minh. | Public key FIDO, seed TOTP đã bảo vệ, khóa xác thực thiết bị push. |
| **Authentication result** | Kết quả do phía tin cậy phát hành sau khi kiểm tra challenge, chính sách và trạng thái. | “Transaction T đạt MFA ở thời điểm X”. |
| **Session** | Trạng thái truy cập sau khi chính sách đăng nhập đạt. | Cookie/session ID hoặc token theo giao thức. |

**Challenge được phát hành không đồng nghĩa đã xác thực.** Việc điện thoại nhận thông báo, website hiển thị mã hoặc authenticator tạo chữ ký chưa chứng minh rằng verifier đã kiểm chứng bằng chứng đó.

### Các thời hạn cũng khác nhau

- **Challenge TTL:** khoảng thời gian server cho phép phản hồi một challenge cụ thể.
- **Thời gian hiệu lực của OTP:** chẳng hạn khoảng bước thời gian TOTP và cửa sổ sai lệch đồng hồ; HOTP không tự hết hạn theo thời gian.
- **Thời hạn phiên đăng nhập:** thời gian người dùng được giữ trạng thái đã xác thực.
- **Độ mới xác thực (*authentication freshness*):** khoảng thời gian mà lần MFA trước được coi là đủ gần cho một hành động nhạy cảm.

Không thể lấy một giá trị của bốn khái niệm trên thay thế cho các giá trị còn lại.

## 2. Những thông tin một challenge cần giữ

Ở phía server, có thể mô hình hóa mỗi yêu cầu MFA bằng một bản ghi logic:

| Trường | Mục đích bảo mật |
| --- | --- |
| `challenge_id` / `transaction_id` | Định danh khó đoán, dùng để tìm đúng yêu cầu; không tự là bằng chứng xác thực. |
| `account_id` | Chỉ rõ tài khoản nào phải được xác minh. |
| `initiator_session_id` | Gắn với phiên hoặc ngữ cảnh đăng nhập đã khởi tạo yêu cầu. |
| `purpose` | Đăng nhập, step-up, phê duyệt giao dịch, đăng ký yếu tố hoặc recovery. |
| `method` / `credential_id` | Phương thức và authenticator nào được phép trả lời. |
| `nonce` / `challenge_bytes` | Dữ liệu ngẫu nhiên mật mã dùng để ràng buộc bằng chứng, khi giao thức yêu cầu. |
| `issued_at`, `expires_at` | Thời điểm phát hành và hạn chót do hệ thống tin cậy kiểm soát. |
| `status`, `version` | Trạng thái có thể chuyển đổi nguyên tử, giúp chống replay và race. |
| `attempts` / `policy` | Giới hạn thử, phương thức, yêu cầu UV và mức bảo đảm cần đạt. |
| `action_digest` (nếu có) | Ràng buộc với nội dung giao dịch nhạy cảm đã được chuẩn hóa phía server. |

**Account, session, purpose và credential phải được quyết định từ ngữ cảnh có thẩm quyền**, không phải trường do client tự gửi rồi được tin nguyên vẹn.

### Dữ liệu cần được bảo vệ như bí mật

Không phải mọi challenge đều là “secret”: ví dụ challenge WebAuthn là giá trị ngẫu nhiên gửi cho client và được ký, trong khi seed TOTP hoặc private key phải được giữ bí mật. Tuy nhiên, **transaction handle, recovery link, pairing token và các mã có quyền thao tác** có thể mang khả năng truy cập nhạy cảm. Chỉ dùng kênh bảo vệ và **không log plaintext của credential, OTP, session token hoặc token khôi phục**.

Một ID ngẫu nhiên khó đoán có ích chống đoán định danh nhưng **không thay thế** kiểm tra chủ sở hữu tài khoản, quyền của phiên, chữ ký hoặc proof-of-possession.

## 3. Thời hạn: xác định điểm bắt đầu, hạn chót và người kiểm tra

Một challenge chỉ được xem là còn hiệu lực khi **server xác nhận**:

- Transaction và challenge tồn tại, đúng tài khoản/phiên/mục đích.
- Trạng thái vẫn cho phép hoàn tất.
- Thời điểm kiểm tra **chưa tới hạn chót**.
- Credential vẫn active và yêu cầu bảo đảm vẫn được đáp ứng.
- Không vượt giới hạn số lần thử hoặc bị hủy/thu hồi.

### Ví dụ ranh giới thời gian

Giả sử hệ thống đặt **TTL minh họa là 120 giây**:

| Thời điểm | Sự kiện | Kết quả |
| --- | --- | --- |
| 10:00:00 | Server phát challenge, lưu `expires_at=10:02:00`. | `PENDING`. |
| 10:01:20 | Verifier nhận phản hồi hợp lệ. | Có thể chấp nhận **nếu** điều kiện vẫn đúng lúc cập nhật trạng thái. |
| 10:02:00 | Một phản hồi khác đến đúng hạn chót. | **Từ chối**, nếu quy tắc là `now >= expires_at`. |
| 10:03:00 | Ứng dụng mới hiển thị thông báo push bị trễ. | Không được hồi sinh challenge đã hết hạn. |

**120 giây chỉ là số minh họa**, không phải giá trị chuẩn bắt buộc cho mọi MFA. Hệ thống phải chọn TTL theo loại phương thức, rủi ro thao tác, đặc điểm người dùng và yêu cầu tiêu chuẩn. TTL quá dài tăng thời gian có thể lạm dụng; quá ngắn có thể khiến người dùng hợp lệ không kịp tương tác.

### Không tin thời gian của thiết bị người dùng

- **Verifier/transaction service** là nguồn quyết định challenge có hết hạn hay không.
- Đồng hồ hoặc thanh đếm ngược trên client chỉ hỗ trợ **trải nghiệm**.
- Đặt hạn chót **một lần khi phát hành**; việc refresh trang, gửi lại push hoặc retry request không được âm thầm kéo dài vô hạn.
- Với hệ thống nhiều node, cần đồng bộ đồng hồ phù hợp và dùng **nguồn thời gian nhất quán tại điểm quyết định trạng thái**, chẳng hạn thời gian của kho dữ liệu/transaction service.
- Cơ chế tự xóa bản ghi hết hạn (*TTL cleanup*) giúp dọn dữ liệu nhưng **không thay thế phép kiểm `expires_at`** khi xử lý phản hồi. Bản ghi có thể còn tồn tại sau khi đã hết hiệu lực.

### Hạn chót được kiểm ở đâu khi xử lý lâu?

Một phản hồi có thể đến trước TTL nhưng chữ ký được kiểm xong hoặc transaction được ghi sau thời hạn. Để có quy tắc rõ ràng và bảo thủ, hệ thống có thể quy định **thời điểm quyết định/commit của verifier** phải trước `expires_at`; khi commit phải kiểm lại trạng thái và hạn chót.

Nếu tổ chức chọn quy tắc dựa trên **thời điểm server nhận yêu cầu**, phải có cách ghi nhận thời điểm nhận đáng tin cậy, ràng buộc nó với yêu cầu và tránh để request bị chờ vô thời hạn. Không chọn tùy tiện quy tắc khác nhau giữa các instance vì sẽ sinh lỗi sát biên TTL.

## 4. Tính dùng một lần: chống phát lại ở đúng lớp

**Replay** là việc sử dụng lại một bằng chứng hoặc yêu cầu đã từng hợp lệ để được chấp nhận thêm lần nữa. “One-time” có thể áp dụng ở **hai lớp khác nhau**:

1. **Giao dịch/challenge:** một challenge WebAuthn hoặc push chỉ được hoàn tất **một lần**; lần gửi lại không được tạo thêm kết quả xác thực mới.
2. **Bằng chứng của authenticator:** một mã TOTP/HOTP đã được chấp nhận cần bị đánh dấu đã dùng theo quy tắc của phương thức, kể cả khi người gửi thử dùng lại nó cho **giao dịch khác**.

Ví dụ: transaction A và B cùng yêu cầu TOTP cho một tài khoản. Nếu verifier chỉ đánh dấu **A đã hoàn tất** mà không theo dõi mã TOTP đã được chấp nhận, kẻ tấn công có thể dùng cùng mã cho **B** trong một bước thời gian còn hiệu lực. Cần chống replay **theo credential/phương thức**, không chỉ theo transaction ID.

### Bằng chứng hợp lệ không nhất thiết được chấp nhận

Một mã hoặc chữ ký có thể đúng về mặt mật mã nhưng vẫn phải **bị từ chối** khi:

- Challenge đã hết hạn hoặc đã được tiêu thụ.
- Credential bị thu hồi.
- Account/session/purpose không khớp.
- Bằng chứng TOTP/HOTP đã được chấp nhận trước đó.
- Chính sách yêu cầu phương thức khác hoặc độ mới cao hơn.
- Giao dịch đã bị hủy do người dùng nhấn Cancel hoặc hệ thống phát hiện rủi ro.

“Cryptographically valid” **không đồng nghĩa** “authorized for this transaction”.

## 5. Trạng thái challenge và nguyên tắc chuyển trạng thái

Một mô hình tối giản có thể dùng các trạng thái sau:

```mermaid
stateDiagram-v2
    [*] --> PENDING: Phát hành challenge
    PENDING --> VERIFIED: Proof hợp lệ + commit nguyên tử
    PENDING --> REJECTED: Vượt giới hạn / vi phạm chính sách
    PENDING --> EXPIRED: Quá hạn
    PENDING --> CANCELLED: Người dùng hoặc hệ thống hủy
    VERIFIED --> CONSUMED: Kết quả được áp vào phiên đúng quy tắc
    VERIFIED --> REVOKED: Chính sách/phiên bị thu hồi trước khi áp kết quả
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
    REVOKED --> [*]
```

Các tên trạng thái là **mô hình tham khảo**, không phải enum chuẩn bắt buộc. Ở một số hệ thống `VERIFIED` và `CONSUMED` là cùng một bước; hệ thống khác tách việc xác minh yếu tố với việc tạo phiên. Dù thiết kế nào cũng phải có một quy tắc **chuyển trạng thái không thể đảo ngược** đối với challenge đã hết hạn, hủy hoặc đã tiêu thụ.

### Những bất biến cần giữ

- `PENDING` chỉ được chấp nhận khi còn hạn và đã qua mọi bước kiểm tra.
- **Một challenge có tối đa một chuyển trạng thái thành công** sang trạng thái đã xác minh/tiêu thụ.
- Sau `EXPIRED`, `CANCELLED` hoặc `REJECTED`, phản hồi đến muộn **không thể** tạo phiên.
- Nếu session khởi tạo bị thu hồi, không dùng một kết quả MFA cũ để nâng mức session khác.
- Khi một chứng cứ TOTP/HOTP đã được chấp nhận, trạng thái chống replay của credential được cập nhật **nhất quán** với kết quả challenge.
- Việc chuyển trạng thái phải diễn ra **ở phía server**, không phụ thuộc thứ tự animation hoặc callback UI.

## 6. Đồng thời xuất hiện ở đâu?

Trong thực tế, việc xử lý đồng thời không chỉ do nhiều người dùng:

| Tình huống | Điều có thể xảy ra nếu không kiểm soát |
| --- | --- |
| Người dùng nhấn Approve hai lần | Hai request tạo hai phiên hoặc hai kết quả MFA. |
| Push gateway gửi thông báo lặp | Ứng dụng gửi lại cùng một phản hồi; verifier xử lý hai lần. |
| Người dùng mở hai tab login | Một mã bị áp vào sai tab/transaction hoặc hai tab đều được nâng quyền. |
| Cùng tài khoản có nhiều thiết bị được phép | Hai authenticator cùng phê duyệt một challenge; cả hai request có thể “thắng”. |
| Người dùng nhấn Cancel đúng lúc thiết bị gửi Approve | Một node hủy nhưng node khác vẫn chấp nhận request cũ. |
| Một phản hồi đến đúng lúc TTL kết thúc | Hai instance quyết định khác nhau vì dùng thời gian/trạng thái cũ. |
| Hai transaction TOTP song song | Cùng một mã TOTP được chấp nhận hai lần trên hai giao dịch. |
| Hai verifier instance xử lý cùng credential HOTP | Cả hai đọc counter cũ và chấp nhận cùng một mã. |
| Server ghi thành công nhưng phản hồi mạng mất | Client retry làm phát sinh hành động thứ hai. |

**Lỗi cốt lõi là kiểm tra rồi ghi ở hai thời điểm tách rời mà không kiểm soát cạnh tranh** (*time-of-check to time-of-use – TOCTOU*).

### Ví dụ hai request cùng thắng sai cách

```text
Trạng thái ban đầu: challenge T đang PENDING

Request A                 Request B
---------                 ---------
Đọc T = PENDING
                          Đọc T = PENDING
Kiểm proof hợp lệ
                          Kiểm proof hợp lệ
Ghi T = VERIFIED
                          Ghi T = VERIFIED
Trả SUCCESS
                          Trả SUCCESS

SAI: Hai request cùng nhận quyền dựa trên một challenge.
```

Giải pháp không phải “đợi nửa giây” ở client, mà là **một điểm quyết định nguyên tử ở server**.

## 7. Điểm quyết định nguyên tử và tính nhất quán

Mẫu bảo vệ thường dùng là **compare-and-swap (CAS)**, khóa giao dịch hoặc một thao tác có tính nhất quán tương đương trên kho trạng thái chia sẻ.

```text
Bắt đầu: T.status = PENDING, T.version = 7

Request A đã kiểm proof:
  UPDATE chỉ khi status=PENDING, version=7, còn hạn
  --> thành công; T.status=VERIFIED, T.version=8

Request B đã kiểm proof:
  UPDATE với điều kiện giống A
  --> 0 bản ghi được đổi: không còn PENDING/version=7
  --> phải từ chối hoặc trả trạng thái đã có theo cơ chế retry an toàn
```

**Điều kiện cập nhật phải kiểm lại hạn chót, trạng thái, chủ sở hữu và chính sách cần thiết** ngay tại điểm commit; kiểm một lần từ snapshot trước đó rồi ghi không điều kiện vẫn có thể dẫn đến race.

### Pseudocode ở mức logic, không phụ thuộc công nghệ

```text
verify_mfa_response(request_context, transaction_id, submitted_proof):
    snapshot = load_transaction(transaction_id)

    if snapshot.missing or snapshot.status != PENDING:
        return DENIED
    if rate_limit_exceeded(snapshot.account, snapshot.credential, request_context):
        return DENIED
    if not request_context_matches(snapshot.account, snapshot.session, snapshot.purpose):
        return DENIED

    # Kiểm proof bằng verifier của từng phương thức.
    # Chưa ghi nhận thành công chỉ vì proof có vẻ đúng.
    proof_result = method_specific_verify(
        credential = load_credential(snapshot.credential),
        challenge = snapshot.challenge,
        proof = submitted_proof,
        context = snapshot
    )
    if not proof_result.valid:
        record_failed_attempt_atomically_without_storing_proof()
        return DENIED

    begin_consistent_transaction():
        txn = lock_and_read_current_transaction(transaction_id)
        cred = lock_and_read_current_credential(txn.credential)

        if txn.status != PENDING:
            return DENIED
        if trusted_server_now() >= txn.expires_at:
            return DENIED
        if not current_context_and_policy_still_valid(txn, cred, request_context):
            return DENIED

        # Kiểm snapshot/proof còn tương thích trạng thái hiện tại,
        # nhất là TOTP/HOTP và credential vừa bị revoke.
        if not proof_result_still_acceptable(proof_result, cred, txn):
            return DENIED

        # Counter HOTP hoặc dấu đã dùng của TOTP phải được cập nhật
        # trong cùng ranh giới nhất quán với trạng thái challenge.
        consume_authenticator_proof_once(cred, proof_result)
        mark_transaction_verified_once(txn, request_context.session)
        store_bounded_authentication_result(txn)

    commit()
    return VERIFIED_FOR_ORIGINAL_TRANSACTION_ONLY
```

Đây là **pseudocode bảo mật**, không phải implementation hoàn chỉnh. Trong hệ thống nhiều dịch vụ, nếu không thể thực hiện toàn bộ qua một database transaction, phải thiết kế **giao thức trạng thái/điều phối nhất quán** với khả năng bù trừ và cơ chế fail-closed. Không được để kết quả verifier ở node A được coi là có hiệu lực khi giao dịch bên IdP đã hủy.

**Không nhất thiết phải giữ khóa cơ sở dữ liệu suốt thời gian tính chữ ký mật mã.** Có thể kiểm proof trước rồi thực hiện **kiểm lại và tiêu thụ nguyên tử** sau, miễn là mọi trạng thái ảnh hưởng đến quyết định (replay, counter, credential active, TTL, session/policy) được xác minh ở điểm commit.

## 8. Thời hạn và chống replay theo từng phương thức

### 8.1. WebAuthn/FIDO2: challenge ngẫu nhiên và chữ ký ràng buộc RP

WebAuthn sinh challenge ở phía RP/verifier và yêu cầu authenticator ký dữ liệu gắn với challenge và đúng RP. Verifier phải xác minh:

- **Challenge** đúng giao dịch đã phát hành, còn hạn và chưa tiêu thụ.
- **Origin/RP ID hash** và chữ ký hợp lệ theo credential đã đăng ký.
- Credential thuộc đúng tài khoản, còn active, đáp ứng chính sách `UP`/`UV`.
- Không dùng một assertion từ transaction A để hoàn thành transaction B.
- Khi challenge được chấp nhận, **đóng chính transaction đó** bằng cập nhật nguyên tử.

Một authenticator về mặt kỹ thuật có thể tạo hai assertion cho cùng challenge nếu được yêu cầu. **Tính dùng một lần là trách nhiệm của verifier**, không được suy luận chỉ từ thuật toán chữ ký. Bộ đếm `signCount`, nếu có, là tín hiệu bổ sung về credential; **không thay cho** kiểm challenge và trạng thái.

**Thời hạn WebAuthn ở client** (ví dụ option `timeout`) hỗ trợ UX/API; **hạn chót server** mới quyết định kết quả xác thực có được chấp nhận hay không.

### 8.2. TOTP: bước thời gian và mã đã được chấp nhận

TOTP (RFC 6238) tạo mã từ seed và **bước thời gian**. Thời lượng bước thường gặp là 30 giây; cửa sổ cho phép sai lệch đồng hồ là **chính sách verifier**.

Một verifier an toàn phải:

1. Kiểm transaction đang chờ, còn hạn và đúng tài khoản/credential.
2. Tìm mã hợp lệ trong số bước thời gian được phép, với **rate limiting**.
3. Xác định **bước thời gian/credential** đã được chấp nhận; ngăn mã đó được dùng lại trong thời gian còn hiệu lực.
4. Cập nhật dấu đã dùng và kết quả transaction **nguyên tử**.
5. Không kéo dài TTL transaction chỉ vì mã TOTP vừa bước sang khoảng thời gian mới.

**Ví dụ cạnh tranh:** trình duyệt A và B cùng có transaction MFA cho một tài khoản. Người dùng nhập mã TOTP đang hiển thị vào A; nếu cùng mã được gửi tới B, verifier phải phát hiện đã tiêu thụ theo credential/bước thời gian và không cho cả hai transaction cùng thành công.

Một mã 6 chữ số có thể tình cờ trùng giữa những bước thời gian khác nhau; việc xử lý cần dựa vào **trạng thái step/counter và quy tắc replay**, không chỉ lưu một chuỗi số mãi mãi. Khi nhiều bước thời gian trong cửa sổ cho ra cùng một mã, verifier phải chọn và ghi nhận theo chính sách an toàn, bảo đảm mã vừa chấp nhận không trở thành cửa ngách dùng lại trong cùng khoảng hợp lệ.

### 8.3. HOTP: bộ đếm phải tiến, không được lùi

HOTP (RFC 4226) tạo mã từ seed và **bộ đếm sự kiện**. Nó **không có thời hạn tự nhiên theo đồng hồ** như TOTP; challenge đăng nhập bao quanh HOTP vẫn cần TTL theo chính sách ứng dụng.

Nếu verifier đang chờ `C_server=100`, tìm trong cửa sổ cho phép và chấp nhận mã tại `C=103`, trạng thái tiếp theo phải là:

```text
C_server mới = C_matched + 1 = 104
```

Các mã tại `C≤103` không được chấp nhận lại. Với hai request đồng thời, chỉ một request được phép **cập nhật counter và hoàn tất challenge**. Không lùi counter sau restart, retry hoặc lỗi mạng.

### 8.4. Push approval: giao hàng không phải xác thực

Với push approval, hệ thống quản lý request ID/challenge và thiết bị đã đăng ký. **Push gateway báo “sent/delivered” không phải kết quả MFA**.

- Verifier phải xác thực **bằng chứng phản hồi từ credential của thiết bị được phép dùng**.
- Response phải thuộc đúng account, transaction, action và thời hạn.
- Number matching giúp giảm phê duyệt nhầm nhưng không thay **transaction binding** và bằng chứng thiết bị.
- Nếu nhiều thiết bị có thể phản hồi, chỉ **một kết quả cuối cùng được chấp nhận**.
- Push đến trễ hoặc lặp không được tạo transaction mới hay hồi sinh request cũ.
- “Deny / Not me” cần được ghi nhận và xử lý như quyết định cho đúng giao dịch.

### 8.5. Link đăng nhập/khôi phục và OTP qua kênh liên lạc

Một link chứa token truy cập (magic link/recovery link) là một loại **bearer capability**: ai giữ token có thể có quyền kích hoạt thao tác tương ứng. Do đó cần:

- Token ngẫu nhiên đủ mạnh, **ngắn hạn, đúng account và purpose, chỉ được đổi một lần**.
- Không đưa token vào log, analytics, referrer hoặc nơi có thể bị chia sẻ ngoài ý muốn.
- Phân biệt **mở link để xem thông tin** và **tiêu thụ token có tác động**; cơ chế email preview/link scanner có thể tự mở URL.
- Khi đổi token thành quyền, phải kiểm tra **trạng thái nguyên tử** và ngữ cảnh bảo mật cần thiết.

Link được dùng một lần **không tự trở thành MFA**. Việc nó đáp ứng yêu cầu xác thực hay khôi phục nào còn phụ thuộc tính độc lập của kênh và chính sách rủi ro.

## 9. Nhiều challenge cho cùng một tài khoản: cho phép hay hủy cái cũ?

Không có một lựa chọn mặc định đúng cho mọi ứng dụng. Hai chính sách phổ biến:

| Chính sách | Cách hoạt động | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **Một challenge đang chờ cho một phạm vi** (*single-active / latest-wins*) | Tạo yêu cầu mới có thể hủy yêu cầu cũ trong cùng account/phiên/phạm vi. | Giảm số yêu cầu còn mở, dễ giải thích cho người dùng. | Cần định nghĩa phạm vi chính xác; attacker có thể cố liên tục tạo mới để gây gián đoạn. |
| **Nhiều challenge độc lập** | Hai phiên/tab có thể có các challenge riêng, mỗi cái gắn transaction ID. | Hỗ trợ người dùng đăng nhập ở nhiều thiết bị. | Phải chống cross-transaction replay và quản lý giới hạn số yêu cầu đang mở. |

### Khuyến nghị về thiết kế

- Không gom mọi challenge của một **tài khoản** thành một “mã đang chờ” nếu cần hỗ trợ nhiều phiên hợp lệ. Gắn ít nhất theo **account + initiator session + purpose/transaction**.
- Giới hạn số challenge `PENDING`, tần suất phát hành và số lần gửi lại push để chống spam.
- Nếu áp dụng **latest-wins**, việc hủy challenge cũ phải có **quy tắc và cập nhật nhất quán ở server**.
- Đừng chấp nhận bằng chứng của challenge A để giải quyết B chỉ vì A và B có cùng account.
- Hủy hoặc timeout một challenge **không nhất thiết phải hủy tất cả** challenge của tài khoản; quyết định theo chính sách và rủi ro.

Đặc biệt với TOTP/HOTP, dù cho nhiều challenge đăng nhập độc lập, **trạng thái chống replay của credential vẫn phải dùng chung** giữa các verifier instance.

## 10. Các cuộc đua trạng thái quan trọng

### A. Approve và Cancel đến cùng lúc

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant V1 as Verifier A
    participant V2 as Verifier B
    participant DB as Kho trạng thái nhất quán
    U->>C: Nhấn Cancel
    C->>V1: Hủy transaction T
    U->>C: Phản hồi Approve từ thiết bị đến đồng thời
    C->>V2: Gửi proof cho T
    par Cập nhật cạnh tranh
        V1->>DB: CAS T PENDING -> CANCELLED
    and
        V2->>DB: Kiểm proof + CAS T PENDING -> VERIFIED
    end
    DB-->>V1: Thành công hoặc thua
    DB-->>V2: Thành công hoặc thua
```

**Kỳ vọng:** chỉ **một trạng thái cuối có hiệu lực**. Nếu Cancel thắng, Approve đến muộn bị từ chối. Nếu xác minh đã commit trước khi Cancel, Cancel không thể “đảo ngược” việc tiêu thụ proof; hệ thống phải **hiển thị trạng thái thật** và nếu có rủi ro, **thu hồi kết quả/phiên theo quy trình**.

Không cam kết rằng “nhấn Cancel luôn ngăn được mọi Approve” nếu hai thao tác đã cạnh tranh; thay vào đó, thiết kế thứ tự quyết định rõ ràng và khả năng thu hồi.

### B. Hai thiết bị cùng duyệt một challenge

Nếu một tài khoản có điện thoại và khóa bảo mật hoặc hai thiết bị push được phép dùng, hệ thống có thể nhận hai bằng chứng gần như cùng lúc. **Transaction chỉ cần một kết quả hợp lệ** nếu chính sách không yêu cầu đa phê duyệt. Request thứ hai phải nhận kết quả “đã hoàn tất” hoặc bị từ chối, không tạo thêm quyền.

Nếu chính sách **yêu cầu hai người hoặc hai phương tiện cùng phê duyệt**, đó là mô hình **nhiều bằng chứng theo quy tắc quorum riêng**, không được đạt bằng cách vô tình chấp nhận hai response cho một challenge một-lần.

### C. Proof hợp lệ nhưng credential bị thu hồi trong lúc kiểm tra

Một request bắt đầu kiểm chữ ký khi credential còn active. Ngay sau đó, người dùng báo mất thiết bị và hệ thống thu hồi credential. Trước khi chấp nhận, verifier phải **kiểm lại trạng thái credential tại điểm quyết định**. Proof đúng mật mã nhưng credential đã bị revoke phải bị từ chối.

### D. Mã đúng nhưng giao dịch đã hết hạn khi ghi

Phép kiểm OTP/HMAC hoàn tất trước TTL nhưng cập nhật trạng thái đến sau `expires_at`. Với chính sách kiểm **hạn tại commit**, verifier phải từ chối. Không để node khác sửa trạng thái theo thông tin thời gian cũ.

### E. Phản hồi mạng mất sau khi server đã commit

Verifier đã tiêu thụ OTP, lưu transaction là `VERIFIED`, nhưng client chưa nhận phản hồi. Client gửi lại **cùng proof**.

**Không được xác minh lại proof thành công lần hai.** Hệ thống có thể cung cấp API **đọc kết quả hiện có** qua đúng phiên/ngữ cảnh được xác thực hoặc tiếp tục quy trình từ kết quả đã ghi, mà không tạo thêm authentication result/token mới. Cách này mang tính **idempotent theo giao dịch**, khác với việc cho phép replay cùng mã OTP.

## 11. Idempotency, retries và hệ thống phân tán

Mạng không đáng tin cậy có thể làm request bị **gửi trùng, đến trễ, đến sai thứ tự**. Hệ thống có thể có load balancer, nhiều verifier, IdP tách biệt và message queue chuyển push.

### Mô hình xử lý an toàn

```mermaid
flowchart TD
    A["Nhận phản hồi MFA"] --> B{"Đúng account,<br/>session, purpose?"}
    B -->|Không| DENY["Từ chối + audit"]
    B -->|Có| C{"Challenge còn PENDING<br/>và chưa hết hạn?"}
    C -->|Không| DENY
    C -->|Có| D["Kiểm proof theo đúng phương thức"]
    D --> E{"Proof hợp lệ?"}
    E -->|Không| F["Rate limit / tăng số lần thử"] --> DENY
    E -->|Có| G["Transaction nguyên tử:<br/>kiểm lại TTL/policy/replay"]
    G --> H{"Commit được một lần?"}
    H -->|Không| DENY
    H -->|Có| I["Lưu kết quả xác thực<br/>gắn với transaction"]
    I --> J["Hoàn tất phiên theo policy<br/>và authorization"]
```

### Các quy tắc quan trọng

- **Một nguồn trạng thái có thẩm quyền:** các instance dùng chung kho trạng thái có đảm bảo nhất quán cần thiết; không dựa vào cache cục bộ để quyết định cuối.
- **Atomic update:** trạng thái challenge và trạng thái replay của authenticator phải được cập nhật nhất quán. Với HOTP cập nhật counter; với TOTP ghi nhận bước/mã đã chấp nhận theo policy.
- **Idempotency:** request trùng sau commit có thể nhận trạng thái kết quả của transaction cũ nếu **được ràng buộc đúng phiên và được phép đọc**, nhưng không được tiêu thụ lại proof hoặc tạo phiên mới ngoài ý định.
- **Không hồi sinh challenge:** retry gửi push không tăng TTL hoặc đổi `CANCELLED` thành `PENDING`.
- **Giới hạn phản hồi khi hạ tầng lỗi:** nếu kho trạng thái không khả dụng, verifier không được tự quyết “cho qua” dựa trên chữ ký hợp lệ mà thiếu kiểm tra replay/trạng thái.
- **Giao tiếp IdP ↔ RP:** RP chỉ nâng mức phiên khi nhận **kết quả đã xác minh và phù hợp chính sách**, chẳng hạn assertion/token hợp lệ theo giao thức liên kết định danh; không tin cờ do client tự gửi.

### Chú ý khi có nhiều tầng xác thực

Nếu verifier xác minh thành công nhưng dịch vụ tạo phiên bị lỗi, kết quả challenge có thể đã `CONSUMED`. Không được “rollback” về `PENDING` để dùng lại proof. Có thể thiết kế **kết quả xác thực có thời hạn, gắn chặt transaction và phiên gốc** để tiếp tục một cách kiểm soát. Quy trình chuyển kết quả thành session/token cũng phải có **chống dùng lại và quyền tối thiểu**.

## 12. Giới hạn số lần thử và khởi tạo challenge mới

TTL và single-use không đủ chống tấn công nếu có thể thử vô hạn. Cần bảo vệ các khâu:

| Khâu | Biện pháp |
| --- | --- |
| **Khởi tạo challenge** | Giới hạn tần suất, số yêu cầu đang chờ, theo account/thiết bị/ngữ cảnh, chống enumeration. |
| **Nhập TOTP/HOTP** | Rate limit tại verifier, cửa sổ chấp nhận phù hợp, chống replay ngay cả khi có nhiều transaction. |
| **Push** | Giới hạn số lần gửi, yêu cầu người dùng nhận biết giao dịch, xử lý Deny/Not me, chống push fatigue. |
| **WebAuthn** | Challenge ngẫu nhiên, TTL, account/session binding, origin/RP ID verification, giới hạn các request bất thường. |
| **Đăng ký/khôi phục yếu tố** | Step-up/identity verification, one-time token, TTL, audit và kiểm soát quyền. |
| **Thử lại khi lỗi mạng** | Trả trạng thái có thẩm quyền hoặc cấp giao dịch mới theo policy, không lặp lại vô hạn. |

Một lần nhập sai **không được tự tạo challenge mới không giới hạn** để reset bộ đếm lỗi. Giới hạn thử nên kết hợp **tài khoản, credential, transaction và nguồn/ngữ cảnh** theo chính sách; chỉ dựa vào IP có thể gây chặn nhầm người dùng sau NAT hoặc mạng di động.

Nếu nhiều lần thử sai, challenge có thể chuyển `REJECTED`/`LOCKED` hoặc yêu cầu xác thực lại. **Khóa quá dễ bởi kẻ ngoài** cũng có thể gây từ chối dịch vụ cho người dùng hợp lệ, nên cần cân bằng ngưỡng, backoff và hướng phục hồi.

## 13. Vận hành, sự cố và dữ liệu cần ghi

### Những tín hiệu cần giám sát

- Số challenge được phát hành, hoàn tất, hết hạn, hủy và từ chối.
- Tỷ lệ **đã xác minh nhưng kết quả bị áp sai hoặc không hoàn tất phiên**.
- Số phản hồi **trùng/replay** và sự kiện CAS/lock conflict.
- Số challenge/transaction còn chờ quá lâu, request bị phát hành liên tục cho cùng tài khoản.
- Độ trễ giữa phát hành, gửi thông báo, nhận proof, kiểm proof và commit.
- Số lần **TOTP step** hoặc **HOTP counter** bị thử lại sau khi đã tiêu thụ.
- Sự kiện credential bị thu hồi, session bị hủy hoặc chính sách thay đổi trong lúc challenge đang chờ.
- Số lần phải xử lý retry do lỗi mạng, restart hoặc failover.

### Audit cần ghi những gì?

Nên ghi metadata tối thiểu: timestamp, transaction/challenge ID (được bảo vệ phù hợp), account/credential ID hoặc mã tham chiếu nội bộ, phương thức, trạng thái trước/sau, kết quả, lý do tổng quát, node xử lý và policy áp dụng.

**Không log:** mật khẩu, mã OTP, seed, private key, session cookie, access/refresh token, recovery token, dữ liệu sinh trắc thô hoặc payload nhạy cảm. Với số liệu truy cập, áp dụng phân quyền, retention và yêu cầu riêng tư.

**Không coi số lần CAS conflict bằng 0 là bằng chứng hệ thống không có race.** Cần chủ động **thử tải đồng thời**, giả lập lỗi mạng, failover và các thời điểm sát hạn để chứng minh bất biến còn đúng.

### Khi kho trạng thái hoặc thời gian bị lỗi

- **State store không khả dụng:** từ chối hoặc tạm dừng xác minh theo chính sách; không cấp phiên chỉ vì proof có vẻ hợp lệ.
- **Đồng hồ sai lệch bất thường:** giám sát đồng bộ thời gian của verifier, không “cứu” bằng cách gia hạn vô hạn.
- **Khôi phục backup cũ:** tránh khôi phục trạng thái challenge đã tiêu thụ về `PENDING` hoặc lùi counter HOTP; nếu không chứng minh được trạng thái chống replay, phải **vô hiệu hóa/khởi tạo lại theo quy trình an toàn**.
- **Retry từ message queue:** tác vụ giao hàng phải phân biệt **gửi thông báo** với **quyết định chấp nhận**; sự kiện giao hàng trùng không tạo kết quả xác thực trùng.

## 14. Ma trận kiểm thử thời hạn, dùng một lần và đồng thời

Mỗi bài kiểm thử cần kiểm **trạng thái server và quyền phiên**, không chỉ thông báo giao diện.

| Kịch bản | Kỳ vọng bảo mật |
| --- | --- |
| Proof hợp lệ trước hạn, transaction vẫn pending | Có thể thành công đúng một lần nếu mọi điều kiện đạt. |
| Proof đến đúng `expires_at` với quy tắc `now >= expires_at` | Từ chối. |
| Proof đến sau TTL | Từ chối, không kéo dài hạn vì gửi lại yêu cầu. |
| Challenge hết hạn nhưng bản ghi chưa bị xóa | Vẫn từ chối; không lệ thuộc dọn TTL. |
| Client đổi giờ về quá khứ | Không thay đổi quyết định expiry phía server. |
| Thử nhập mã sai nhiều lần | Áp giới hạn thử; không reset bằng refresh trang. |
| WebAuthn assertion đúng chữ ký nhưng sai challenge | Từ chối. |
| WebAuthn assertion đúng challenge nhưng sai origin/RP ID | Từ chối. |
| WebAuthn assertion được gửi lại sau khi challenge đã dùng | Từ chối replay, không tạo session khác. |
| Cùng TOTP trong hai transaction đồng thời | Tối đa một lần chấp nhận theo trạng thái replay của credential. |
| TOTP đúng nhưng transaction đăng nhập đã hết hạn | Từ chối. |
| TOTP đúng nhưng credential đã revoked | Từ chối. |
| HOTP mã tại counter đã tiêu thụ | Từ chối, counter không lùi. |
| Hai verifier cùng xác minh một HOTP code | Tối đa một request cập nhật counter thành công. |
| Push gateway báo delivered, chưa có approval | Transaction vẫn pending. |
| Push approval đến sau khi người dùng Cancel | Từ chối nếu Cancel đã thắng tại server. |
| Approve thắng Cancel ở cuộc đua | Không áp dụng Cancel như “undo” ngầm; xử lý kết quả và revoke nếu cần. |
| Hai thiết bị push trả lời cùng challenge | Chỉ một phản hồi được tiêu thụ nếu policy cần một approval. |
| Hai tab cùng account có challenge riêng | Không dùng kết quả của tab A để hoàn thành tab B. |
| Thay tài khoản khi transaction vẫn chờ | Từ chối nếu account/session binding không hợp lệ. |
| Gửi lại request sau khi response thành công bị mất | Không chấp nhận proof lần hai; chỉ trả trạng thái cũ đúng quyền. |
| Verifier restart sau khi đã tiêu thụ | Challenge không được trở lại pending. |
| Failover sang instance khác | Trạng thái replay và TTL nhất quán; không chấp nhận lần hai. |
| Credential bị thu hồi trong lúc proof đang kiểm | Kiểm lại trước commit, từ chối. |
| Transaction đã hủy nhưng request đã được đưa vào queue | Không khôi phục transaction hoặc cấp phiên. |
| Enrollment token được dùng cho mục đích login | Từ chối purpose mismatch. |
| Giao dịch có nội dung nhạy cảm bị đổi sau challenge | Không tái sử dụng approval cho nội dung mới. |
| Kho trạng thái mất kết nối | Không fail-open, không chấp nhận khi chưa kiểm replay/state. |

**Thử nghiệm có kiểm soát:** sử dụng tài khoản, thiết bị và môi trường staging được cấp quyền. Không gửi thông báo spam cho người dùng thật hoặc thử lấy mã OTP của người khác.

## 15. Ba tình huống điển hình

### Tình huống A — Mã TOTP đúng nhưng trang báo “đã hết hạn”

Người dùng nhập một mã đang hiển thị và trình duyệt báo không thành công. Có hai hạn có thể khác nhau: **bước thời gian TOTP** và **TTL của challenge đăng nhập**. Mã có thể đúng theo seed/time-step nhưng challenge đã hết hạn, hoặc ngược lại.

**Cách xử lý đúng:** ghi nhận rõ mã lỗi tổng quát và thời hạn ở phía server, cho người dùng bắt đầu **challenge mới** khi hợp lệ; không âm thầm tăng TTL giao dịch cũ hoặc dùng lại mã đã chấp nhận.

### Tình huống B — Hai approval cùng đến từ điện thoại và khóa bảo mật

Một người dùng có nhiều authenticator, đồng thời nhận hai request xác minh cho cùng phiên. Hai response đều hợp lệ về mật mã.

**Kết quả mong muốn:** nếu chính sách cần **một** bằng chứng, transaction chỉ được hoàn tất **một lần** và chỉ một kết quả được áp vào phiên. Nếu chính sách yêu cầu nhiều yếu tố/đồng phê duyệt, hệ thống cần **mô hình đa chứng cứ rõ ràng** chứ không chấp nhận đúp do race.

### Tình huống C — Cancel đã gửi nhưng giao diện vẫn hiện đăng nhập thành công

Người dùng nhấn hủy khi response “Approve” đã gần hoàn tất. Có thể request Approve đã commit trước Cancel.

**Hướng giải quyết:** client phải **đọc trạng thái có thẩm quyền từ server**; không tự giả định Cancel luôn thắng. Nếu đã xác thực thành công ngoài ý định, có thể cần **thu hồi phiên/kết quả và báo sự kiện**. Bất biến quan trọng là **không có hai trạng thái cuối hợp lệ cùng lúc**.

## 16. Checklist thiết kế và vận hành

- [ ] Phân biệt được **challenge TTL**, **OTP validity**, **session lifetime** và **authentication freshness**.
- [ ] Mỗi challenge gắn **account, session, purpose, credential và transaction** cụ thể.
- [ ] Nonce/challenge ngẫu nhiên đủ mạnh theo phương thức; không dùng ID dễ đoán làm bằng chứng duy nhất.
- [ ] Server quyết định hạn chót và kiểm lại tại điểm commit; không tin đồng hồ client.
- [ ] Không gia hạn TTL vô hạn khi retry, refresh hoặc gửi lại push.
- [ ] Challenge có trạng thái rõ ràng; expired/cancelled/consumed không hồi sinh.
- [ ] Một challenge chỉ có **một kết quả xác thực cuối cùng được chấp nhận** theo chính sách.
- [ ] WebAuthn kiểm challenge, RP ID/origin, chữ ký, credential và yêu cầu UV khi cần.
- [ ] TOTP/HOTP có **chống replay ở mức credential**, không chỉ ở mức transaction.
- [ ] Counter HOTP được cập nhật bền vững và không giảm qua failover/backup.
- [ ] Push approval kiểm bằng chứng thiết bị; delivered/number matching không tự là xác thực.
- [ ] Có **cập nhật nguyên tử/CAS/transaction** khi nhiều verifier cùng xử lý.
- [ ] Hệ thống xử lý được race Approve–Cancel, Approve–Expiry, revoke–verify và request trùng.
- [ ] Các transaction đồng thời cùng account không dùng nhầm bằng chứng cho nhau.
- [ ] Retry sau response thất lạc không tái sử dụng proof và không cấp thêm phiên.
- [ ] Kho trạng thái lỗi thì fail-closed; TTL cleanup không thay cho kiểm expiry.
- [ ] Có rate limit theo tài khoản, credential, transaction và ngữ cảnh phù hợp.
- [ ] Recovery/enrollment/step-up dùng đúng purpose và không tạo đường bypass.
- [ ] Audit có metadata đủ điều tra nhưng không chứa OTP, secret hoặc token.
- [ ] Đã kiểm thử sát biên TTL, đồng thời nhiều node, restart/failover và trạng thái replay.
- [ ] Trạng thái phiên và quyền ứng dụng chỉ được nâng khi **kết quả MFA đáng tin cậy** đáp ứng policy.
- [ ] Có quy trình thu hồi phiên/credential khi phát hiện một approval ngoài ý định.

**Kết luận:** Thời hạn và tính dùng một lần chỉ có giá trị khi **được thực thi phía server tại điểm quyết định có tính nhất quán**. Một challenge đúng chữ ký nhưng hết hạn, sai phiên hoặc đã bị tiêu thụ phải bị từ chối. Khi nhiều request cùng đến, hệ thống cần cơ chế cập nhật nguyên tử để **chỉ một kết quả hợp lệ thắng**, đồng thời quản lý chống replay riêng của TOTP/HOTP và phiên đăng nhập. Thiết kế rõ account–session–purpose binding, TTL, trạng thái, retry và phương án fail-closed giúp các luồng MFA giữ an toàn ngay cả khi mạng trễ, người dùng mở nhiều tab hay hạ tầng có nhiều verifier.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [W3C WebAuthn Level 3 — Authentication Ceremony và Challenge Validation](https://www.w3.org/TR/webauthn-3/)
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
