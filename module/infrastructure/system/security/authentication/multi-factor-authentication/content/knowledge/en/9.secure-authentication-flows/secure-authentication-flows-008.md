# Tiêu thụ thử thách một lần và chống tranh chấp xác minh đồng thời

Giả sử một người dùng nhận mã xác thực dùng một lần (OTP), nhập đúng mã rồi nhấn **Xác nhận**. Trong lúc mạng chậm, trình duyệt tự gửi lại yêu cầu; đồng thời một yêu cầu khác từ thiết bị thứ hai cũng mang cùng mã. Nếu hai máy chủ đều kiểm tra “mã đúng, chưa sử dụng” trước khi một máy kịp cập nhật trạng thái, **cả hai có thể chấp nhận cùng bằng chứng**.

Đó là lỗi **tranh chấp xác minh đồng thời (verification race)**. Nó không nhất thiết bắt nguồn từ thuật toán mật mã kém: mã OTP có thể đủ ngẫu nhiên, chữ ký WebAuthn có thể hợp lệ và thời hạn thử thách có thể ngắn. Lỗi xuất hiện ở bước chuyển **“bằng chứng hợp lệ” → “thử thách đã được tiêu thụ”** không được thực hiện một cách nhất quán.

Bài học thuộc chương **Thiết kế luồng xác thực an toàn** của học phần về bản chất xác thực đa yếu tố (MFA). Nội dung phân tích nguyên tắc bảo mật chung cho mã một lần, ứng dụng xác thực, push và cơ chế mật mã có thử thách, **không phụ thuộc ngôn ngữ lập trình, hệ quản trị dữ liệu hay nhà cung cấp**.

**Mục tiêu học tập:**

- Hiểu “dùng một lần” là một **quy tắc trạng thái của bên xác minh**, không chỉ là tính chất của chuỗi mã.
- Phân biệt **thử thách (challenge)**, **bằng chứng xác thực (response/proof)**, **phiên đăng nhập (session)** và **credential**.
- Nhận diện các lỗi replay, double-submit, race condition, TOCTOU và stale read trong hệ thống nhiều máy chủ.
- Thiết kế trạng thái, điều kiện xác minh và **chuyển trạng thái nguyên tử** bằng giao dịch hoặc compare-and-swap.
- Áp dụng nguyên tắc cho OTP gửi qua kênh liên lạc, TOTP, HOTP, WebAuthn và phê duyệt push.
- Kiểm thử trường hợp đồng thời, retry, timeout, crash và chuyển vùng hạ tầng mà không cấp quyền hai lần.

## 1. “Thử thách dùng một lần” có nghĩa gì?

Trong một luồng MFA, dịch vụ thường phát sinh một **yêu cầu xác minh cụ thể**. Yêu cầu này có thể mang:

- Một mã ngẫu nhiên để gửi tới phương tiện ngoài băng.
- Một thử thách ngẫu nhiên để authenticator ký.
- Một yêu cầu phê duyệt push gắn với phiên và hành động.
- Một vị trí bộ đếm HOTP hoặc bước thời gian TOTP mà dịch vụ dự kiến.

Một thử thách được coi là **đã tiêu thụ** khi dịch vụ đã chấp nhận bằng chứng tương ứng và không cho cùng yêu cầu đó tiếp tục tạo ra một lần xác thực mới.

Điều này khác với tuyên bố “mã không bao giờ trùng nhau”. Mã 6 chữ số có không gian hữu hạn và có thể lặp lại ngẫu nhiên; với HOTP/TOTP, giá trị mã có thể trùng ở những bộ đếm hoặc thời điểm khác nhau. **Dùng một lần là điều kiện xác minh đối với đúng ngữ cảnh và trạng thái**, không phải cam kết mỗi chuỗi ký tự chỉ xuất hiện một lần trong lịch sử.

### Bốn thực thể không được gộp làm một

| Thực thể | Công dụng | Điều cần kiểm soát |
| --- | --- | --- |
| **Challenge** | Một yêu cầu xác thực được phát hành cho một phiên/hành động | Đúng chủ thể, mục đích, hạn dùng, trạng thái, số lần thử |
| **Proof/response** | OTP, chữ ký hoặc phản hồi xác nhận | Đúng phương thức, đúng challenge, không phát lại |
| **Credential** | Khóa công khai/khóa riêng, secret TOTP/HOTP hoặc liên kết phương tiện | Đang hoạt động, chưa thu hồi, được cấp cho đúng tài khoản |
| **Session/transaction** | Phiên đăng nhập hoặc thao tác cần bảo vệ | Chỉ được nâng trạng thái sau khi bằng chứng được chấp nhận hợp lệ |

Ví dụ **chữ ký WebAuthn hợp lệ về mật mã** vẫn phải bị từ chối nếu challenge đã được dùng. Ví dụ **mã SMS còn trong hạn** vẫn phải bị từ chối nếu lần xác minh trước đã tiêu thụ challenge.

## 2. Mô hình đe dọa: đối thủ muốn gì?

Mục tiêu của đối thủ có thể là:

1. **Phát lại:** lấy một OTP hoặc thông điệp xác nhận từng hợp lệ rồi gửi lại.
2. **Đua với người dùng thật:** chuyển tiếp mã từ trang phishing và xác minh trước người dùng.
3. **Đua giữa hai yêu cầu:** gửi cùng bằng chứng gần như đồng thời nhằm làm cả hai được chấp nhận.
4. **Đổi ngữ cảnh:** sử dụng bằng chứng được cấp cho phiên A để hoàn tất phiên B hoặc một giao dịch khác.
5. **Khai thác trạng thái cũ:** gửi yêu cầu tới node đang đọc bản sao dữ liệu chưa nhận trạng thái đã tiêu thụ.
6. **Khai thác lỗi phục hồi:** lợi dụng rollback, restart hoặc mất kết nối khiến dịch vụ tin rằng challenge chưa từng được dùng.

Những tình huống **không phải tấn công** cũng cần xử lý an toàn: người dùng bấm hai lần, mạng gửi lại request, ứng dụng di động retry sau timeout, webhook push đến lặp hoặc hai tab cùng xác minh.

**Mục tiêu thiết kế:** dù nguyên nhân là tấn công hay mạng không ổn định, **chỉ một chuyển trạng thái xác minh được chấp nhận** cho mỗi ngữ cảnh phải dùng một lần.

## 3. Lỗi kinh điển: kiểm tra trước, ghi sau

Xét một dịch vụ lưu trạng thái:

```text
challenge = CH-42
status    = PENDING
expires   = còn hạn
otp_match = true
```

Một cách triển khai không an toàn:

```text
IF challenge.status == PENDING AND otp_is_correct:
    issue_authenticated_session()
    challenge.status = CONSUMED
    save(challenge)
```

Có hai yêu cầu `R1` và `R2` đến đồng thời:

| Thời điểm | Yêu cầu R1 trên máy A | Yêu cầu R2 trên máy B |
| --- | --- | --- |
| t1 | Đọc `PENDING` | |
| t2 | | Đọc `PENDING` |
| t3 | Kiểm OTP đúng | |
| t4 | | Kiểm OTP đúng |
| t5 | Tạo phiên xác thực thứ nhất | |
| t6 | | Tạo phiên xác thực thứ hai |
| t7 | Ghi `CONSUMED` | |
| t8 | | Ghi `CONSUMED` |

Kết quả cuối cùng trong kho dữ liệu có thể là `CONSUMED`, nhưng **hai phiên đã được cấp**. Nhìn bản ghi sau sự kiện dễ tưởng không có lỗi.

Đây là **time-of-check to time-of-use (TOCTOU)**: điều kiện được kiểm tra tại thời điểm đọc không còn chắc chắn đúng ở thời điểm thực hiện tác động.

**Cách sửa không phải “ghi nhanh hơn” hoặc “TTL ngắn hơn”**, mà là làm cho quyết định tiêu thụ có **một điểm chuyển trạng thái nguyên tử** và chỉ cấp kết quả xác thực dựa trên quyết định thắng cuộc đó.

## 4. Vòng đời một challenge

Một mô hình tối thiểu:

```mermaid
flowchart TD
    A["ISSUED"] --> B["PENDING"]
    B --> C{"Xác minh"}
    C -- "Sai, còn lượt" --> B
    C -- "Đúng và commit thành công" --> D["CONSUMED"]
    C -- "Vượt giới hạn thử" --> E["BLOCKED"]
    B -- "Hết thời hạn" --> F["EXPIRED"]
    B -- "Hủy hoặc thay" --> G["CANCELLED"]
    D --> H["Không dùng lại"]
    E --> H
    F --> H
    G --> H
```

Các trạng thái minh họa:

| Trạng thái | Ý nghĩa | Có chấp nhận bằng chứng mới không? |
| --- | --- | --- |
| `PENDING` | Chờ bằng chứng; còn hạn và chưa bị chặn | Có, nếu mọi điều kiện khác đạt |
| `CONSUMED` | Đã có một quyết định xác minh thành công được ghi nhận | Không |
| `EXPIRED` | Hết hạn theo đồng hồ dịch vụ | Không |
| `CANCELLED` | Người dùng/dịch vụ hủy hoặc thay challenge | Không |
| `BLOCKED` | Chính sách chống đoán mã hoặc chống lạm dụng đã chặn | Không |

Không nhất thiết phải có trạng thái `ISSUED` riêng; hệ thống có thể tạo thẳng `PENDING`. Điều quan trọng là **trạng thái kết thúc không tự chuyển về PENDING** khi request lặp, node khởi động lại hoặc thông báo tới muộn.

### Bất biến (invariants) cần bảo vệ

- Một challenge chỉ được **chấp nhận thành công một lần**.
- Chỉ bằng chứng **đúng tài khoản, phiên/hành động, credential và mục đích** mới có thể làm nó chuyển sang `CONSUMED`.
- `CONSUMED`, `EXPIRED`, `CANCELLED` và `BLOCKED` không được sinh một xác thực mới từ cùng challenge.
- Khi credential bị thu hồi hoặc tài khoản bị vô hiệu hóa, challenge còn chờ không được tự vượt chính sách.
- Một challenge không được tiếp tục hợp lệ chỉ vì thay node, refresh trang hoặc gửi lại SMS.
- Các giới hạn thử và chống lạm dụng phải được tính **nhất quán** kể cả khi nhiều yêu cầu sai cùng đến.

## 5. Dữ liệu tối thiểu của challenge

Một bản ghi logic có thể gồm:

```yaml
# Minh họa, không phải schema chuẩn của sản phẩm.
challenge_ref: "ch-example-42"
account_ref: "acct-017"
session_ref: "login-session-55"
purpose: "LOGIN_MFA"
credential_ref: "cred-otp-3"
status: "PENDING"
created_at: "2026-01-01T10:00:00Z"
expires_at: "2026-01-01T10:03:00Z"
failed_attempts: 0
version: 7
consumed_at: null
```

Những trường đó giúp ràng buộc:

- **Account:** chủ tài khoản được phép hoàn tất.
- **Session:** phiên đăng nhập hoặc ngữ cảnh thao tác đã phát sinh yêu cầu.
- **Purpose:** mã đăng nhập không được dùng để xác nhận thêm phương tiện hoặc giao dịch khác.
- **Credential:** bằng chứng xuất phát từ phương tiện đã được phép dùng.
- **Deadline:** tính theo thời gian dịch vụ, không theo đồng hồ client.
- **Status/version:** phục vụ quyết định dùng một lần và chống cập nhật chồng.
- **Attempt counter:** kiểm soát đoán mã.

`challenge_ref` thường là **tham chiếu** để truy xuất yêu cầu; đừng coi chỉ biết tham chiếu này là đủ xác thực. Nếu một token chứa khả năng thực hiện hành động được dùng, nó phải được xử lý như bí mật và ràng buộc, giới hạn phù hợp.

**Không lưu OTP đang còn hiệu lực, secret TOTP, khóa riêng hoặc cookie phiên nguyên văn trong event audit.** Khi cần lưu dữ liệu kiểm chứng OTP ngẫu nhiên có không gian nhỏ, không mặc định rằng chỉ hash thông thường đã đủ bảo vệ trước dò ngoại tuyến sau khi cơ sở dữ liệu bị lộ. Cần cơ chế phù hợp như giá trị kiểm tra có khóa phía dịch vụ được bảo vệ, cùng TTL và giới hạn thử.

## 6. Điều kiện xác minh: đúng bằng chứng chưa đủ

Một quyết định chấp nhận phải kiểm đồng thời:

1. Challenge tồn tại và thuộc **đúng tài khoản/tenant** theo nguồn tin cậy.
2. Phiên hoặc giao dịch đang yêu cầu đúng ngữ cảnh đã gắn với challenge.
3. Mục đích và loại phương thức được phép theo chính sách.
4. Challenge còn hạn theo **đồng hồ dịch vụ**.
5. Trạng thái vẫn `PENDING` và không vượt ngân sách thử.
6. Credential còn hoạt động, không bị thu hồi hoặc tạm khóa.
7. OTP/chữ ký/phản hồi push được kiểm tra bằng **giao thức đúng loại**.
8. Các điều kiện rủi ro, xác thực bổ sung và quyền thực hiện thao tác vẫn đạt tại thời điểm commit.
9. Dịch vụ **tiêu thụ được trạng thái duy nhất** trước khi hoàn tất hiệu lực xác thực.

Một request có thể có bằng chứng hợp lệ nhưng thất bại ở bước 9 vì **request khác đã tiêu thụ challenge trước**. Trường hợp đó phải **từ chối khả năng xác thực mới**, không “thử chấp nhận lại cho thuận tiện”.

### Thời hạn dùng một lần là hai điều kiện khác nhau

- **Expiry:** sau thời điểm `expires_at`, không được chấp nhận dù mã chưa dùng.
- **Consumption:** ngay khi đã được xác minh thành công, không được chấp nhận lại dù TTL còn dài.

Nếu chỉ kiểm expiry mà không kiểm consumption, một mã còn hạn có thể dùng nhiều lần. Nếu chỉ kiểm consumption mà không kiểm expiry, mã chưa dùng có thể tồn tại quá lâu.

## 7. Chuyển trạng thái nguyên tử: điểm quyết định duy nhất

Ý tưởng cơ bản là chỉ một yêu cầu được phép biến `PENDING` thành `CONSUMED`.

### Cách A — Giao dịch có khóa bản ghi

Trong giao dịch dữ liệu phù hợp:

1. Khóa bản ghi challenge hoặc kiểm soát đọc/ghi tương đương.
2. Kiểm tra lại trạng thái, thời hạn, tài khoản, phiên và các điều kiện.
3. Kiểm tra bằng chứng, hoặc xác nhận kết quả kiểm chứng còn hợp lệ với dữ liệu đã khóa.
4. Ghi `CONSUMED` và thời gian, cùng kết quả được phép.
5. Commit; chỉ request có commit hợp lệ mới được tiến tới tác động xác thực.

Cách này có thể dễ giải thích nhưng việc giữ khóa khi thực hiện xử lý mật mã hoặc gọi mạng lâu có thể gây nghẽn. Với hệ thống lớn, nên tách phần tính toán có thể thực hiện trước và **tái kiểm tra dữ liệu có thể thay đổi ngay tại commit**.

### Cách B — Compare-and-swap (CAS) hoặc cập nhật có điều kiện

Một phép cập nhật có điều kiện minh họa:

```sql
-- Ví dụ ý tưởng; cú pháp và bảo đảm phụ thuộc kho dữ liệu.
UPDATE auth_challenges
SET status = 'CONSUMED',
    consumed_at = :server_now,
    version = version + 1
WHERE challenge_ref = :challenge_ref
  AND account_ref = :account_ref
  AND session_ref = :session_ref
  AND purpose = :purpose
  AND status = 'PENDING'
  AND version = :expected_version
  AND expires_at > :server_now;
```

Sau lệnh:

- Nếu **đúng một bản ghi được cập nhật thành công**, request thắng quyền tiêu thụ, *với điều kiện* việc xác minh bằng chứng và các kiểm tra khác đã đạt.
- Nếu **không có bản ghi phù hợp**, không được cấp xác thực từ request này; có thể là đã bị dùng, hết hạn, hủy hoặc ngữ cảnh không khớp.
- Nếu kho dữ liệu báo không rõ commit thành công hay chưa, **không đoán**, không tự cấp phiên. Cần đọc lại trạng thái theo cách nhất quán và xử lý retry.

Đây là minh họa mô hình đồng bộ; một lệnh SQL đơn lẻ **không tự chứng minh toàn bộ giao thức an toàn**. Phải bảo đảm biến `:server_now` đáng tin và kiểm tra proof cũng như tài khoản/credential không bị thay đổi không an toàn giữa bước xác minh và commit.

### Vì sao “khóa ở frontend” không đủ?

Vô hiệu hóa nút Xác nhận sau một lần bấm giúp trải nghiệm, nhưng:

- Một client khác vẫn có thể gửi request.
- Kẻ tấn công có thể tự gọi API.
- Ứng dụng có thể tự retry khi timeout.
- Hai worker xử lý queue vẫn có thể chạy song song.

**Tính dùng một lần phải được thực thi ở phía xác minh và kho trạng thái**, không chỉ ở màn hình.

## 8. Pseudocode xác minh an toàn với cạnh tranh đồng thời

Mô hình tổng quát:

```text
VERIFY_CHALLENGE(trusted_session, challenge_ref, proof):
    context = VERIFY_SESSION_AND_ACCOUNT(trusted_session)
    ENFORCE_REQUEST_RATE_LIMITS(context)

    challenge = LOAD_CHALLENGE(challenge_ref)
    REQUIRE challenge.belongs_to(context.account)
    REQUIRE challenge.is_for(context.session, expected_purpose)
    REQUIRE challenge.status == PENDING
    REQUIRE SERVER_NOW < challenge.expires_at
    REQUIRE ATTEMPT_BUDGET_PERMITS(context, challenge)

    proof_valid = VERIFY_PROOF_FOR_CREDENTIAL(challenge, proof)
    IF NOT proof_valid:
        ATOMICALLY_INCREMENT_FAILURE_COUNTERS()
        RETURN REJECT

    # Một request khác có thể thay đổi trạng thái trong lúc tính toán.
    ATOMICALLY:
        current = RELOAD_AND_GUARD(challenge_ref)
        REQUIRE current.status == PENDING
        REQUIRE SERVER_NOW < current.expires_at
        REQUIRE current.account/session/purpose == trusted_context
        REQUIRE credential_and_account_still_allowed
        REQUIRE relevant_attempt_and_risk_policies_still_pass
        REQUIRE matching_proof_is_valid_for_current_challenge
        MARK current AS CONSUMED
        RECORD_ONE_ACCEPTED_AUTHENTICATION_DECISION

    IF ATOMIC_COMMIT_SUCCEEDED:
        COMPLETE_SESSION_OR_OPERATION_PER_DURABLE_DECISION()
        RETURN SUCCESS
    ELSE:
        RETURN REJECT_OR_SAFE_RETRY_STATUS
```

Lưu ý:

- Đây là **pseudocode giải thích nguyên lý**, không phải mã đầy đủ. Cách đếm thất bại nguyên tử, khóa, kiểm chứng chữ ký và tạo phiên phụ thuộc kiến trúc.
- Đừng giữ một **khóa toàn tài khoản** trong mọi lần xác thực nếu không cần thiết; điều đó có thể gây nghẽn. Ưu tiên bảo vệ đúng đơn vị có tính dùng một lần.
- Nếu proof được kiểm trước khi bắt đầu giao dịch, hãy bảo đảm trạng thái, credential, challenge và chính sách liên quan không bị thay đổi làm kết quả cũ trở nên không hợp lệ.
- Không chấp nhận challenge chỉ vì request mang `proof_valid=true`. Giá trị đó phải do thành phần kiểm chứng đáng tin tính ra, không phải client tự khai.

### Những gì phải nhất quán với nhau

Chuyển `PENDING → CONSUMED`, ghi nhận một quyết định xác thực được chấp nhận và việc tạo hiệu lực cho phiên/hành động phải có **một quan hệ đáng tin**. Nếu chúng nằm ở các kho khác nhau, cần thiết kế giao thức phối hợp hoặc bản ghi quyết định bền vững; không được giả định mọi thành phần đều có transaction chung.

## 9. Cấp phiên sau tiêu thụ: tránh hai lỗi đối nghịch

Giữa bước “tiêu thụ challenge” và “thiết lập phiên đã xác thực” có thể xảy ra sự cố.

### Lỗi A — Cấp phiên trước khi commit

Nếu hệ thống tạo và gửi token/phiên mới rồi **mới** ghi `CONSUMED`, một lỗi lưu dữ liệu hoặc hai request song song có thể tạo nhiều kết quả xác thực được cấp từ cùng challenge.

**Nguyên tắc:** không công bố một phiên có hiệu lực chỉ dựa trên kết quả proof trước khi quyền tiêu thụ đã được xác lập chắc chắn.

### Lỗi B — Tiêu thụ xong, crash trước khi phản hồi

Nếu trạng thái đã `CONSUMED` nhưng máy chủ crash trước khi gửi kết quả, người dùng có thể thấy timeout dù xác minh đã hoàn tất. Đây là vấn đề **độ tin cậy và trải nghiệm**, không phải lý do để tái chấp nhận proof.

Các cách xử lý tùy kiến trúc:

- Lưu một **quyết định xác thực bền vững**, gắn với phiên/yêu cầu được phép, sau đó hoàn tất phát hành phiên theo quy trình nhất quán.
- Cho cùng ngữ cảnh được ủy quyền **truy vấn trạng thái hoàn tất**, không cho người lạ đổi `CONSUMED` thành challenge mới.
- Dùng khóa idempotency và kết quả có phạm vi giới hạn khi thiết kế cho phép; phải chống việc replay lấy thêm token hoặc tạo một session khác.
- Đơn giản hơn, yêu cầu bắt đầu **challenge mới** nếu không thể khôi phục phản hồi an toàn.

**Không đồng nghĩa:** “retry thành công” không phải “chấp nhận lại OTP”. Hệ thống có thể trả lời rằng **quyết định cũ đã hoàn tất** cho đúng chủ thể, nhưng không được thực hiện **một lần tiêu thụ hoặc cấp quyền mới** từ bằng chứng đã dùng.

## 10. Idempotency và retry: cùng kết quả logic, không cấp quyền lặp

**Idempotency** là khả năng gọi lại một thao tác mà không tạo thêm tác động ngoài lần thực hiện đầu tiên. Trong xác thực, cần dùng khái niệm này cẩn thận.

Ví dụ:

- Người dùng nhấn Xác nhận hai lần.
- Request thứ nhất được chấp nhận và tạo quyết định xác thực.
- Request thứ hai gửi cùng `challenge_ref` và `request_ref`.

Thiết kế hợp lý có thể:

- Trả trạng thái “yêu cầu đã hoàn tất” cho **đúng phiên/yêu cầu được ràng buộc**, hoặc
- Từ chối với trạng thái “challenge đã dùng” và hướng dẫn client kiểm tra phiên/bắt đầu lại.

**Không được** để retry tạo thêm một phiên/tác động độc lập hoặc trả lại token nhạy cảm cho một caller chỉ tình cờ biết `request_ref`.

### Phân biệt ba lớp

| Lớp | Tính chất mong muốn |
| --- | --- |
| **Truyền tải request** | Có thể lặp khi mạng không ổn định |
| **Quyết định tiêu thụ challenge** | Chỉ một quyết định thành công |
| **Tác động sau xác thực** | Không nhân đôi phiên/giao dịch nếu cùng thao tác idempotent; yêu cầu khác phải được đánh giá riêng |

Không dùng idempotency key làm bằng chứng xác thực thứ hai. Khóa đó chỉ giúp nhận diện **một thao tác đã có**, không tự chứng minh người gọi có quyền.

## 11. Multi-node, cache và nhiều vùng: nhất quán quan trọng hơn tốc độ đọc

Một dịch vụ có thể chạy trên nhiều node, dùng cache, replica hoặc nhiều vùng địa lý.

Nguy cơ:

- Node A đọc `PENDING` từ kho chính, xác minh và ghi `CONSUMED`.
- Node B đọc **replica cập nhật chậm**, vẫn thấy `PENDING`.
- Node B tiếp tục chấp nhận cùng bằng chứng vì tin bản sao cũ.

Một cache vài giây trễ có thể đủ tạo cửa sổ replay.

### Nguyên tắc kiến trúc

1. **Một nguồn quyết định tiêu thụ có tính nhất quán đủ mạnh** cho mỗi challenge.
2. Đọc phục vụ quyết định và cập nhật trạng thái phải tránh chấp nhận dựa trên **stale read**.
3. Nếu có cache, không dựa độc quyền vào cache để ra quyết định `PENDING → CONSUMED`.
4. Các node phải cùng quan sát được trạng thái chặn và giới hạn thử theo phạm vi chính sách.
5. Khi failover, rollback hoặc backup restore, không được tự làm sống lại challenge đã được chấp nhận.
6. Nếu không thể xác lập chắc chắn trạng thái tiêu thụ, ưu tiên **từ chối tạm thời/fail closed**, kết hợp quy trình retry hoặc tạo challenge mới an toàn.

**Không phải mọi kho dữ liệu có cú pháp CAS đều đem lại bảo đảm nguyên tử qua nhiều vùng.** Cần kiểm tra mức nhất quán, quyền ghi, cơ chế tranh chấp và thời điểm phản hồi commit của công nghệ thực tế.

### Redis hoặc kho key-value có dùng được không?

Có thể, nếu thiết kế primitive cập nhật nguyên tử và cấu hình bền vững/phục hồi phù hợp với mức rủi ro. Nhưng một thao tác `GET` rồi `SET` rời rạc không đủ. Dùng `SETNX`, script nguyên tử hoặc transaction phải được đánh giá theo đúng **đơn vị trạng thái, TTL, replication và failover**.

Đừng lấy một ví dụ cú pháp duy nhất rồi suy ra mọi triển khai trên mọi cụm đều an toàn trước crash hoặc split-brain.

## 12. Giới hạn số lần thử cũng có race condition

Một lỗi phổ biến: mỗi challenge cho phép tối đa năm lần sai, nhưng mười request sai đến đồng thời, cùng đọc `failed_attempts=0`. Nếu mỗi request chỉ ghi `failed_attempts=1`, bộ đếm thực tế **mất chín lần thử**.

Tác động:

- Đối thủ đoán được nhiều mã hơn ngân sách chính sách.
- Đếm sai khiến cơ chế khóa/tạm dừng không hoạt động.
- Việc tạo challenge mới có thể né hạn mức nếu chỉ đếm trong bản ghi đơn lẻ.

Cần:

- Tăng bộ đếm thất bại một cách **nguyên tử** hoặc dùng bộ đếm rate limit với bảo đảm đồng thời phù hợp.
- Có giới hạn theo **challenge, tài khoản, phương tiện, đích nhận và nguồn yêu cầu** khi cần.
- Không tự reset ngân sách rộng hơn mỗi lần người dùng bấm **gửi lại** hoặc tạo challenge mới.
- Bảo đảm thứ tự xử lý rõ khi một request đúng và nhiều request sai đến cùng lúc.
- Xử lý nguy cơ **tấn công khóa oan (DoS)** bằng giới hạn tăng dần và cơ chế phục hồi hợp lệ, thay vì khóa tài khoản vĩnh viễn sau vài lần sai do bên ngoài cố tình gây ra.

Cơ chế rate limiting trên từng node độc lập có thể cho phép tổng số request **cao hơn ngưỡng dự kiến** khi lưu lượng được phân phối đều. Cần đánh giá phạm vi và độ nhất quán của hệ thống giới hạn.

## 13. OTP gửi qua SMS/email: một lần trong đúng phiên

Với mã ngẫu nhiên gửi qua kênh liên lạc, dịch vụ cần:

- Sinh mã bằng nguồn ngẫu nhiên mật mã thích hợp.
- Gắn mã với **challenge và tài khoản/phiên/mục đích**.
- Có hạn dùng và ngân sách thử được thực thi phía server.
- Định nghĩa rõ việc **gửi lại cùng mã** hay **phát mã mới và vô hiệu hóa mã cũ**.
- Khi mã đúng, tiêu thụ challenge **nguyên tử**.
- Không để mã cho đăng nhập tự dùng được cho đổi mật khẩu, thêm phương tiện hoặc xác nhận giao dịch.

### Khi resend và verify xảy ra cùng lúc

Giả sử challenge đang dùng mã A. Người dùng bấm gửi lại để có mã B; cùng lúc một request xác minh mã A đang chạy.

Phải quy định rõ **điểm hiệu lực** của việc thay mã:

- Nếu mã A đã được xác minh và **commit tiêu thụ trước**, lệnh resend không được tạo mã B còn hiệu lực cho challenge đã hoàn tất.
- Nếu việc thay A bằng B đã **commit trước**, mã A phải bị từ chối trong luồng đó.
- Không để cả A và B cùng tạo hai kết quả xác thực từ một challenge vì hai node xử lý riêng.

Các trạng thái phiên bản mã hoặc challenge generation có thể được kiểm tra bằng CAS/transaction.

### Giới hạn của kênh

TTL ngắn và tiêu thụ nguyên tử không giải quyết **SIM swap**, chiếm email hoặc phishing chuyển tiếp mã. Những cơ chế đó giảm lỗi replay và race tại verifier, nhưng nếu đối thủ nhận được mã hợp lệ **trước người dùng**, họ vẫn có thể là request thắng.

Do đó cần cân nhắc phương thức chống phishing (như FIDO2/WebAuthn) cho yêu cầu rủi ro cao và bảo vệ đường thay phương tiện/khôi phục.

## 14. TOTP: không có challenge ngẫu nhiên cho từng mã như SMS

**TOTP (Time-Based One-Time Password)** sử dụng bí mật được chia sẻ và bước thời gian. Với cùng credential và bước thời gian, authenticator thường tạo cùng một mã cho tới khi sang bước tiếp theo.

Điều này tạo khác biệt: dịch vụ có thể cho phép mã từ **cửa sổ thời gian lân cận** để dung sai lệch đồng hồ, nên một lúc có thể tồn tại **nhiều ứng viên bước thời gian**.

Để chống chấp nhận lại:

- Xác định **bước thời gian thực sự đã khớp**, không chỉ “mã đúng”.
- Ghi nhận và kiểm soát bước đã được chấp nhận cho credential và ngữ cảnh thích hợp.
- Ngăn cùng một OTP/bước đã được tiêu thụ dùng lại trong thời gian hợp lệ.
- Không cho hai request đồng thời cùng tiêu thụ cùng bước TOTP.
- Giới hạn cửa sổ thời gian và số lần thử; không nới vô hạn để “dễ đăng nhập”.

### Ví dụ

```text
Credential TOTP: cred-T
Cửa sổ được xét: bước 500, 501, 502
Request R1: mã khớp bước 501
Request R2: cùng mã, cũng khớp bước 501

Kết quả mong muốn:
    Một quyết định có thể chấp nhận và ghi nhận bước 501.
    Request còn lại không được chấp nhận lại từ cùng OTP/bước.
```

Các hệ thống có thể dùng cách đánh dấu **last accepted step** hoặc tập bước đã tiêu thụ theo chính sách. Cần xử lý trường hợp mã **trùng số** ở các bước khác nhau, cửa sổ chồng lấn, nhiều phiên song song và thứ tự đồng bộ; không chỉ đơn giản so sánh chuỗi số.

Nếu nhiều client sử dụng **cùng TOTP secret** đã sao chép, verifier không tự biết thiết bị vật lý nào tạo mã. Chính sách danh mục credential và giới hạn dùng lại vẫn áp dụng theo đúng credential đã đăng ký.

## 15. HOTP: cập nhật counter là một phần của quyết định tiêu thụ

**HOTP (HMAC-Based One-Time Password)** dùng khóa bí mật và **bộ đếm sự kiện**, không dựa trên đồng hồ. Dịch vụ có thể kiểm tra một cửa sổ nhìn trước để xử lý khi người dùng bấm tạo mã nhưng chưa nhập.

Ví dụ dịch vụ dự kiến counter 20 và chấp nhận cửa sổ 20–23. Mã nhập khớp counter 22.

Một lần chấp nhận phải **cập nhật counter dự kiến tiếp theo lên ít nhất 23** theo quy tắc đã định, đồng thời không cho các request khác dùng lại counter 22.

Nếu hai request cùng đọc counter 20 rồi đều khớp 22:

- Không được cả hai cùng “đăng nhập thành công” chỉ vì đều tính ra mã đúng.
- Quyết định chấp nhận và cập nhật counter phải **nguyên tử**.
- Trạng thái chỉ được **tiến về phía trước**, không bị node ghi chậm kéo ngược lại.
- Sau failover, bản sao dữ liệu không được hồi sinh các counter đã tiêu thụ.

Việc rollback bộ đếm về giá trị cũ với **cùng secret** để sửa lỗi đồng bộ có thể làm mã cũ hợp lệ lại. Khi không thể tin trạng thái, cần quy trình resynchronization được bảo vệ hoặc cấp lại secret/credential theo chính sách.

**Đếm đúng một lần** ở HOTP thường là tiêu thụ **vị trí bộ đếm**, không phải đánh dấu một chuỗi OTP là “không bao giờ được xuất hiện nữa”.

## 16. WebAuthn/FIDO2: challenge phải mới và không được dùng lại

Trong luồng WebAuthn, dịch vụ phát một **challenge ngẫu nhiên**. Authenticator tạo assertion ký dữ liệu xác thực liên quan tới challenge và relying party.

Một lần xác minh cần kiểm:

- Challenge trong kết quả khớp với challenge **đã được server phát hành** cho đúng ngữ cảnh và chưa hết hạn/chưa tiêu thụ.
- Origin, RP ID và các ràng buộc khác phù hợp giao thức/triển khai.
- Chữ ký hợp lệ theo credential đã đăng ký và đang được phép.
- Các yêu cầu user presence (UP), user verification (UV) được đáp ứng theo chính sách.
- Chủ thể/tài khoản, phiên và mục đích được đối chiếu tại bên xác minh.
- Challenge được **tiêu thụ một lần** sau quyết định xác thực thành công.

### Tại sao chữ ký hợp lệ vẫn có thể bị từ chối?

Một assertion có chữ ký hợp lệ cho challenge của lần đăng nhập **trước** không có quyền dùng cho lần đăng nhập **mới**. Nếu server dùng challenge cố định hoặc cho phép dùng lại sau thành công, nó làm suy yếu cơ chế chống replay dù chữ ký hoàn toàn đúng.

Cũng cần tránh suy rằng **sign counter** của authenticator luôn là công cụ chống replay đáng tin cho mọi passkey: với một số authenticator hoặc passkey đồng bộ, giá trị counter có thể không tăng hoặc có hành vi khác nhau. **Challenge mới, đúng ngữ cảnh và tiêu thụ một lần ở server vẫn là lớp kiểm soát thiết yếu**.

### Đừng nhầm chống phishing với chống chiếm phiên

FIDO2/WebAuthn có khả năng chống phishing nhờ ràng buộc với RP/origin, nhưng **không tự bảo vệ session cookie/token sau đăng nhập** nếu phần còn lại của hệ thống bị xâm nhập. Một challenge được tiêu thụ đúng không thay thế bảo vệ phiên, quản lý thiết bị, phân quyền và step-up cho hành động nhạy cảm.

## 17. Push approval: phản hồi lặp không được tạo hai quyết định

Xác thực push có thể có hai luồng song song:

1. Trình duyệt/ứng dụng chính đang chờ kết quả challenge.
2. Thiết bị đã đăng ký gửi phản hồi **phê duyệt hoặc từ chối**.

Lỗi có thể xảy ra khi:

- Hệ thống nhận cùng callback phê duyệt hai lần.
- Một phản hồi `approve` tới sau khi challenge đã hết hạn hoặc người dùng đã hủy.
- Người dùng ấn từ chối nhưng callback chấp nhận ở node khác vẫn được xử lý dựa trên trạng thái cũ.
- Hai thiết bị được đăng ký phản hồi cho cùng một challenge theo cách tạo nhiều phiên.

Cần ràng buộc phản hồi với **đúng challenge, tài khoản, thiết bị/credential và hành động**, kiểm tính toàn vẹn/xác thực của phản hồi, rồi cập nhật trạng thái theo quy tắc nguyên tử.

Nếu challenge đã `CANCELLED` hoặc `CONSUMED` thì callback đến muộn **không được đổi trạng thái để tạo tác động mới**. Chính sách cần quy định cách xử lý approve/deny cạnh tranh và có thể coi **từ chối** là một trạng thái kết thúc cho yêu cầu đó.

**Number matching** có thể giúp giảm phê duyệt mù quáng, nhưng không thay thế việc xác minh nguồn phản hồi hoặc tiêu thụ challenge một lần.

## 18. Khi có nhiều challenge cho cùng tài khoản

Một tài khoản có thể đồng thời đăng nhập trên laptop và điện thoại. Nếu hai phiên tạo **hai challenge khác nhau**, không thể mặc định rằng chỉ một challenge trên toàn tài khoản được phép thành công.

Phân biệt:

| Tình huống | Nguyên tắc |
| --- | --- |
| Hai request cùng dùng **một challenge** | Chỉ một quyết định tiêu thụ thành công |
| Hai challenge độc lập của **hai phiên hợp lệ** | Có thể đều thành công nếu chính sách cho phép và từng challenge được xác minh riêng |
| TOTP cùng credential/cùng bước thời gian được dùng trong hai challenge | Cần chính sách chống tái sử dụng OTP/bước đã chấp nhận trên phạm vi phù hợp |
| Một challenge đăng nhập và một challenge đổi MFA | Không dùng chéo bằng chứng hoặc trạng thái |
| Có tín hiệu chiếm tài khoản hoặc reset phương tiện | Chính sách có thể hủy các challenge/phiên đang chờ |

**Không khóa toàn bộ tài khoản cho mọi challenge chỉ để sửa race**, vì điều đó có thể tạo tình trạng tắc nghẽn hoặc từ chối truy cập không cần thiết. Cần chọn đúng đơn vị dùng một lần: challenge, OTP time step, HOTP counter, credential hoặc giao dịch.

## 19. Audit và dấu vết để điều tra race/replay

Chỉ ghi “đăng nhập thành công” sẽ không giúp phân biệt một phiên hợp lệ với hai request cùng dùng mã.

Một sự kiện audit nên có metadata cần thiết:

| Trường | Mục đích |
| --- | --- |
| `event_ref` | Định danh sự kiện |
| `challenge_ref` | Tương quan một thử thách qua các bước |
| `account_ref` / `tenant_ref` | Tài khoản và phạm vi liên quan |
| `session_ref` / `request_ref` | Phân biệt yêu cầu/phiên khi cần |
| `credential_ref` | Phương tiện được sử dụng |
| `event_type` | Created, failed, consumed, expired, cancelled, replay_rejected... |
| `timestamp` | Thời điểm ở phía dịch vụ |
| `result` / `reason_code` | Quyết định và lý do ở mức an toàn |
| `state_version` hoặc tương đương | Điều tra cạnh tranh cập nhật |
| `node_ref` / `correlation_ref` khi cần | Tương quan node và lần retry |

Ví dụ log logic:

```yaml
event_type: "challenge_consumed"
challenge_ref: "ch-example-42"
account_ref: "acct-017"
credential_ref: "cred-otp-3"
session_ref: "login-session-55"
request_ref: "req-118"
result: "success"
state_version: 8
timestamp: "2026-01-01T10:01:15Z"
```

Một request sau đó mang cùng challenge có thể tạo event **`replay_rejected`** hoặc **`already_consumed`**, không tạo thêm `challenge_consumed` thành công.

**Không log OTP, chữ ký đầy đủ không cần thiết, credential secret, mã recovery, cookie hoặc access token**. Kể cả ID và metadata cũng cần giới hạn quyền đọc và thời gian lưu phù hợp quyền riêng tư.

### Phát hiện dấu hiệu lỗi

Cần điều tra khi quan sát:

- Hai sự kiện `challenge_consumed` thành công cho cùng challenge.
- Hai phiên mới được cấp từ cùng quyết định mà không có quy trình idempotency hợp lệ.
- Một challenge được chấp nhận sau `expires_at` hoặc sau khi `CANCELLED`.
- Bộ đếm HOTP/TOTP bị lùi hoặc một bước đã tiêu thụ vẫn được chấp nhận.
- Tỷ lệ `already_consumed` tăng đột biến, có thể do retry mạng hoặc replay có chủ đích.
- Tăng mạnh số lần thử hoặc timeout giữa lúc xác minh và commit.

Không mặc định mọi retry đều là tấn công; cần tương quan nguồn, phiên, thời điểm và hành vi để phân tích.

## 20. Ma trận kiểm thử tính dùng một lần và đồng thời

Thử nghiệm chỉ thực hiện trong **môi trường và tài khoản được ủy quyền**, dùng credential thử nghiệm. Không cố phát lại mã/đánh cắp session của người khác.

| Ca | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Một challenge, một bằng chứng đúng, còn hạn | Chỉ một quyết định tiêu thụ thành công |
| T02 | Dùng lại cùng OTP sau khi xác minh | Không được cấp xác thực mới |
| T03 | Hai request đúng cùng đến trên một node | Chỉ một chuyển trạng thái thành công |
| T04 | Hai request đúng đến hai node khác nhau | Chỉ một node thắng quyền tiêu thụ |
| T05 | Retry cùng request sau timeout | Không cấp tác động mới; trả trạng thái an toàn |
| T06 | Crash sau `CONSUMED` trước khi phản hồi | Không tái sử dụng proof; có đường khôi phục trải nghiệm an toàn |
| T07 | Crash trước khi commit tiêu thụ | Không công bố phiên xác thực nếu commit chưa được xác lập |
| T08 | Replica đọc trạng thái cũ | Không thể dùng stale read để tạo xác thực mới |
| T09 | Failover sang node có bản sao trễ | Không hồi sinh challenge đã tiêu thụ |
| T10 | Challenge hết hạn ngay lúc request tới | Quy tắc mốc thời gian/commit rõ; không chấp nhận sau hạn |
| T11 | Hủy challenge trong khi request đúng đang xử lý | Có thứ tự quyết định nhất quán; hủy đã commit không bị vượt qua |
| T12 | Resend thay mã A bằng B cùng lúc verify A | Chỉ mã đúng phiên bản còn hiệu lực được xem xét |
| T13 | Hai request sai cùng tăng attempt counter | Không mất lượt sai do cập nhật đè |
| T14 | Thử nhiều challenge để né ngân sách sai | Giới hạn theo tài khoản/phương tiện vẫn có hiệu lực |
| T15 | OTP thuộc tài khoản A dùng cho B | Từ chối |
| T16 | OTP dành cho đăng nhập dùng cho đổi phương tiện | Từ chối |
| T17 | Credential bị thu hồi trước commit | Không được hoàn tất dựa trên credential đã bị thu hồi |
| T18 | WebAuthn dùng lại assertion của challenge cũ | Từ chối dù chữ ký đúng đối với challenge cũ |
| T19 | WebAuthn sai origin/RP hoặc UV không đạt chính sách | Từ chối theo giao thức/chính sách |
| T20 | TOTP cùng bước được gửi đồng thời ở hai phiên | Không tái sử dụng cùng OTP/bước đã tiêu thụ |
| T21 | HOTP khớp counter nhìn trước trong hai request | Counter tiến nguyên tử, không được lùi |
| T22 | Push callback được gửi lặp | Không tạo hai quyết định hoặc hai phiên mới |
| T23 | Push approve đến sau khi người dùng hủy | Không được hồi sinh challenge |
| T24 | Hai challenge khác nhau của hai phiên hợp lệ | Hành vi đúng với chính sách, không khóa lẫn nhau sai |
| T25 | Đồng bộ log bị chậm sau khi commit | Không có hai quyết định thành công; audit cuối cùng có thể đối soát |
| T26 | Mất kết nối kho trạng thái | Không fail open bằng cách chấp nhận khi không kiểm chứng được |
| T27 | TOTP hai bước thời gian tạo cùng chuỗi số | Không chỉ so sánh chuỗi; áp dụng chính sách bước/credential chính xác |
| T28 | Client đổi `challenge_ref` hoặc `session_ref` | Không dùng bằng chứng của ngữ cảnh khác |

**Quan sát tối thiểu:** trạng thái ở verifier, số lần chuyển `PENDING → CONSUMED`, kết quả cấp phiên, các bộ đếm và event audit. Đừng chỉ xem HTTP 200 hoặc thông báo “thành công” trên giao diện.

### Cách mô phỏng tranh chấp có kiểm soát

Một bộ kiểm thử có thể tạo hai yêu cầu trên **cùng challenge thử nghiệm**, cho chạy đồng thời bằng một điểm đồng bộ (“barrier”) để chúng đều tới gần thời điểm cập nhật.

Kỳ vọng:

```text
Challenge ch-42 trước test: PENDING

R1: proof đúng -> commit tiêu thụ thành công
R2: proof đúng -> commit tiêu thụ bị từ chối vì đã CONSUMED

Sau test:
  challenge.status = CONSUMED
  successful_consumptions = 1
  independent_authenticated_effects = 1
```

Nếu thứ tự R2/R1 đảo lại thì **request thắng có thể khác**, nhưng **bất biến chỉ một quyết định thắng** phải giữ nguyên.

Không phụ thuộc vào việc “chạy một lần thấy ổn”: lỗi race có thể hiếm; kiểm thử nên lặp trong môi trường được phép với mức song song, thời điểm và lỗi giả lập khác nhau, đồng thời kiểm tra kiến trúc bảo đảm tính nguyên tử.

## 21. Ba tình huống ra quyết định

### Tình huống A — Người dùng bấm hai lần do mạng yếu

**Hiện tượng:** request đầu đã tiêu thụ OTP nhưng trình duyệt không nhận được phản hồi; người dùng bấm lại.

**Không nên:** cấp phiên thứ hai bằng cách chấp nhận lại mã chỉ vì “chắc người dùng thật”.

**Nên:** kiểm tra kết quả bền vững của lần đầu qua đúng ngữ cảnh hoặc yêu cầu challenge mới; giao diện giải thích lỗi mạng và tránh làm người dùng nhập đi nhập lại mã đã dùng.

### Tình huống B — Hai node cùng chấp nhận TOTP

**Hiện tượng:** cùng một mã TOTP ở một bước thời gian được xác minh thành công trên hai node, tạo hai phiên.

**Nguyên nhân có thể:** hai node cùng đọc `last_accepted_step` cũ; ghi lại sau khi cấp phiên, hoặc không có trạng thái chia sẻ.

**Cần sửa:** quản lý bước đã dùng và quyết định cập nhật nguyên tử theo credential, đồng thời áp dụng giới hạn thử. Chỉ thêm một biến `used` trong bộ nhớ mỗi node sẽ không giải quyết lỗi phân tán.

### Tình huống C — Phê duyệt push tới sau khi người dùng hủy

**Hiện tượng:** người dùng đóng phiên đăng nhập, nhưng callback approve từ thiết bị đến chậm.

**Không nên:** tạo phiên đăng nhập mới hoặc đổi `CANCELLED → CONSUMED`.

**Nên:** verifier kiểm trạng thái challenge ngay tại commit; callback đến muộn bị từ chối hoặc chỉ ghi là sự kiện không còn hiệu lực.

## 22. Checklist thiết kế và review

- [ ] Mỗi challenge có tham chiếu/ngẫu nhiên phù hợp, **đúng account, session, purpose, credential**.
- [ ] Có thời hạn kiểm ở server, giới hạn thử và trạng thái vòng đời rõ ràng.
- [ ] **Proof hợp lệ** không tự đồng nghĩa **quyết định xác thực đã commit**.
- [ ] Chỉ một phép cập nhật trạng thái nguyên tử có quyền tiêu thụ mỗi challenge.
- [ ] Hai request song song không thể cùng tạo hiệu lực xác thực độc lập từ một challenge.
- [ ] Có cơ chế kiểm/tiêu thụ dùng chung khi nhiều node hoặc nhiều vùng xử lý.
- [ ] Không ra quyết định dựa trên replica/cache có thể đọc stale state.
- [ ] Bản sao lưu/rollback/failover không làm sống lại challenge hay bộ đếm đã dùng.
- [ ] Đã định nghĩa xử lý timeout/crash giữa tiêu thụ và cấp phiên; retry không cấp quyền lặp.
- [ ] Ngân sách thử sai và giới hạn tần suất được cập nhật nhất quán khi có concurrency.
- [ ] Resend/replace code và verify có thứ tự chuyển trạng thái rõ ràng.
- [ ] TOTP chống dùng lại bước đã chấp nhận; HOTP tăng counter nguyên tử.
- [ ] WebAuthn kiểm challenge mới, RP/origin, chữ ký, UV/UP theo chính sách và trạng thái tiêu thụ.
- [ ] Push callback được xác thực, gắn đúng request và từ chối khi đến muộn.
- [ ] Thêm/xóa authenticator, khóa tài khoản và thu hồi credential làm thay đổi chính sách các challenge đang chờ.
- [ ] Audit đủ tương quan một challenge qua tạo, sai, tiêu thụ và từ chối replay nhưng **không lưu secret**.
- [ ] Đã có kiểm thử race, replay, double-submit, crash, failover, expiry và cross-session.
- [ ] Khi kho trạng thái không đáng tin hoặc tạm không sẵn sàng, không chấp nhận theo hướng fail open.

## 23. Bài tập thực hành

**Bài 1 — Tìm TOCTOU.** Một đoạn thiết kế kiểm `PENDING`, so sánh OTP, cấp session rồi mới ghi `CONSUMED`. Hãy vẽ hai request xen kẽ và xác định chính xác thời điểm phát sinh hai tác động.

**Bài 2 — Viết bất biến.** Với challenge đăng nhập, liệt kê ít nhất năm bất biến về trạng thái, TTL, account/session, credential và số quyết định xác thực được phép.

**Bài 3 — CAS.** Từ truy vấn cập nhật ở mục 7, giải thích ý nghĩa của điều kiện `status='PENDING'`, `version=:expected_version` và số hàng bị cập nhật. Điều gì xảy ra khi hai node cùng dùng version cũ?

**Bài 4 — Retry sau crash.** Thiết kế một quy trình xử lý khi commit tiêu thụ thành công nhưng client bị timeout. Làm thế nào để người dùng tiếp tục mà không chấp nhận lại proof?

**Bài 5 — TOTP đồng thời.** Hai phiên cùng gửi OTP cho một bước thời gian của cùng credential. Hãy chọn đơn vị trạng thái cần cập nhật nguyên tử và nêu cách tránh phát hành hai kết quả.

**Bài 6 — HOTP nhìn trước.** Counter dịch vụ đang ở 100, mã khớp 103. Một request khác cũng đang dùng mã ở 103. Hãy mô tả counter phải tiến ra sao và vì sao không cho node chậm ghi về 101.

**Bài 7 — WebAuthn replay.** Một assertion có chữ ký hợp lệ nhưng gắn với challenge cũ đã `CONSUMED`. Hãy giải thích tại sao verifier phải từ chối và vì sao sign counter không thay thế kiểm challenge.

**Bài 8 — Resend race.** Người dùng gửi yêu cầu mã B thay A, trong lúc request xác minh A đến. Hãy định nghĩa quy tắc nào được ưu tiên theo thứ tự commit để không cho cả hai thành công.

**Bài 9 — Multi-region.** Một vùng chỉ đọc bản sao dữ liệu cập nhật chậm. Đề xuất cách đảm bảo các quyết định tiêu thụ trên nhiều vùng có thứ tự tin cậy hoặc từ chối khi không thể xác minh trạng thái.

**Bài 10 — Ma trận kiểm thử.** Chọn tám ca từ mục 20, viết điều kiện ban đầu, hai luồng request, trạng thái cuối và bằng chứng audit an toàn cần thu thập. Phân biệt “retry lành tính” với “phát lại do đối thủ” qua dữ liệu quan sát có giới hạn.

### Câu hỏi tự đánh giá

1. Vì sao mã đúng chưa đủ để kết luận challenge được dùng một lần?
2. TOCTOU xuất hiện như thế nào giữa đọc trạng thái và cấp phiên?
3. Điểm chuyển trạng thái nguyên tử cần bảo vệ là gì?
4. CAS dựa vào những điều kiện nào để chỉ một request thắng?
5. Vì sao một nút xác nhận bị vô hiệu hóa ở frontend không giải quyết race?
6. Challenge đã `CONSUMED` nhưng client timeout nên được xử lý thế nào?
7. Idempotency khác chấp nhận lại OTP ở điểm nào?
8. Vì sao stale read từ replica có thể làm sống lại challenge?
9. Bộ đếm số lần thử sai cũng cần tính nguyên tử vì sao?
10. Mã TOTP đúng ở một bước thời gian có thể bị dùng lại trong hai phiên không?
11. Khi HOTP khớp trong cửa sổ nhìn trước, phải cập nhật counter ra sao?
12. Vì sao WebAuthn cần challenge mới ngay cả khi chữ ký có thể kiểm hợp lệ?
13. Có thể dùng sign counter của mọi passkey để thay thế challenge một lần không?
14. Push approve đến sau khi người dùng hủy phải xử lý thế nào?
15. Hai challenge khác nhau của cùng tài khoản có bắt buộc chỉ một được thành công không?
16. Vì sao việc log đủ metadata nhưng không lưu OTP/secret là quan trọng?

## 24. Ghi nhớ

- **“Một lần” là bất biến trạng thái của verifier:** một challenge chỉ được sinh một quyết định chấp nhận hợp lệ, bất kể có bao nhiêu request đến.
- **Bằng chứng đúng, challenge còn hạn và chưa được dùng là những điều kiện khác nhau.** Tất cả phải được kiểm tra trong đúng ngữ cảnh tài khoản, phiên và mục đích.
- **Race/TOCTOU xuất hiện khi đọc `PENDING` và cấp quyền không gắn với một chuyển trạng thái nguyên tử.**
- **CAS hoặc transaction là phương tiện thực thi**, nhưng bảo đảm an toàn còn phụ thuộc kho dữ liệu, failover và cách phát hành hiệu lực phiên.
- **Retry sau timeout cần idempotency an toàn**, không mở lại challenge hay cấp thêm phiên chỉ từ cùng bằng chứng.
- **TOTP tiêu thụ bước đã chấp nhận; HOTP tiến counter; WebAuthn tiêu thụ challenge; push kết thúc yêu cầu phê duyệt.** Cùng nguyên tắc nhưng trạng thái cần bảo vệ khác nhau.
- **Giới hạn thử, chống replay, bảo vệ phiên, thu hồi credential và audit** phải vận hành nhất quán trên mọi node, không chỉ trong từng request đơn lẻ.
