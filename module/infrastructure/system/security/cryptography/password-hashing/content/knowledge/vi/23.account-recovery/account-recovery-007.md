# Phê duyệt khôi phục tài khoản: kiểm chứng quyền sở hữu trước khi cấp lại thông tin xác thực

> **Chương:** Khôi phục tài khoản
>
> **Học phần:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — nắm cách lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh Argon2id, bcrypt, scrypt, PBKDF2; thực hành dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập.
>
> **Mục tiêu bài học:** Phân biệt **quyết định phê duyệt khôi phục** với việc đặt lại mật khẩu; xây dựng chính sách xét duyệt dựa trên bằng chứng và mức rủi ro, hạn chế lạm quyền nội bộ, chống social engineering, cấp quyền khôi phục có thời hạn và thực thi thay đổi credential một cách nguyên tử, kiểm toán được.

## 1. Phê duyệt khôi phục là gì?

**Account recovery** là quy trình khôi phục quyền kiểm soát tài khoản khi chủ tài khoản không thể sử dụng cách đăng nhập thông thường, chẳng hạn mất mật khẩu, thiết bị chứa passkey, trình xác thực MFA hoặc mất quyền kiểm soát một kênh liên lạc. Khác với việc đổi mật khẩu khi đã đăng nhập, người yêu cầu khôi phục có thể **không thể chứng minh danh tính bằng credential hiện có**.

**Phê duyệt khôi phục** là quyết định có kiểm soát rằng các bằng chứng và điều kiện của một yêu cầu khôi phục đã **đủ theo chính sách**, nên hệ thống được phép cấp một **quyền khôi phục giới hạn**. Quyền này có thể là một reset token ngẫu nhiên dùng một lần, một phiên khôi phục có phạm vi hẹp hoặc bước kích hoạt một credential mới sau xác minh bổ sung.

Điểm quan trọng: **phê duyệt không đồng nghĩa tự động đăng nhập, cấp mật khẩu mới cho nhân viên hỗ trợ hay mở khóa mọi lớp bảo vệ**. Một quyết định được phê duyệt phải gắn với:

- **Tài khoản đích** và hành động cụ thể, ví dụ chỉ đặt lại mật khẩu.
- **Bằng chứng** đã được xác minh qua quy trình được phê duyệt.
- **Chính sách, mức rủi ro, vai trò người duyệt** và thời điểm quyết định.
- **Thời hạn hiệu lực**, giới hạn một lần dùng và ràng buộc với trạng thái credential.
- **Audit trail** để truy vết nhưng không lưu mật khẩu hoặc token thô.

Nếu người dùng vẫn kiểm soát kênh khôi phục đã đăng ký và mức rủi ro thấp, phần lớn quy trình có thể tự động hóa. Với mất nhiều yếu tố, nghi ngờ chiếm quyền hoặc tài khoản đặc quyền, quyết định có thể cần **xác minh mạnh hơn và nhiều người phê duyệt độc lập**. Con người không phải lớp bảo mật mặc định tốt hơn: nhân viên hỗ trợ cũng có thể bị lừa, nhầm lẫn hoặc lạm quyền.

### Phân biệt bốn thao tác thường bị gộp chung

| Hoạt động | Bằng chứng chính | Kết quả được phép |
| --- | --- | --- |
| **Đổi mật khẩu** | Session hợp lệ, xác minh mật khẩu hiện tại hoặc step-up theo chính sách. | Tạo password hash mới và áp dụng chính sách phiên. |
| **Reset mật khẩu thông thường** | Quyền kiểm soát kênh khôi phục đã đăng ký, token hợp lệ. | Đặt lại mật khẩu qua token ngẫu nhiên, có hạn và một lần dùng. |
| **Khôi phục tài khoản cần phê duyệt** | Kết hợp bằng chứng độc lập, đánh giá rủi ro và quyết định theo chính sách. | **Cấp quyền khôi phục giới hạn**, không trao toàn quyền ngay. |
| **Điều tra/từ chối khôi phục** | Bằng chứng không đủ, không nhất quán hoặc nguy cơ chiếm quyền. | Không đổi credential; đưa yêu cầu vào trạng thái cần bổ sung/từ chối. |

## 2. Mô hình đe dọa: người yêu cầu có thể không phải chủ tài khoản

Khó khăn lớn nhất của phê duyệt là **người thật và người giả mạo có thể cùng đưa ra những thông tin bề ngoài rất hợp lý**.

Một số kịch bản:

1. Kẻ tấn công biết email, số điện thoại, ngày sinh hoặc thông tin công khai của nạn nhân rồi yêu cầu nhân viên hỗ trợ bỏ qua MFA.
2. Hộp thư đã bị chiếm quyền nên email xác nhận thông thường **không còn là bằng chứng độc lập**.
3. SIM bị chuyển chủ/swap hoặc thiết bị nhận SMS không còn nằm trong tay chủ tài khoản.
4. Nhân viên hỗ trợ có quyền thao tác cao tạo hoặc phê duyệt yêu cầu cho chính tài khoản mình muốn chiếm.
5. Hai người hỗ trợ thông đồng, hoặc một approver bị tấn công phishing và kẻ xấu dùng session quản trị để duyệt.
6. Một quyết định phê duyệt hợp lệ đã hết hạn nhưng bị dùng lại sau khi chủ tài khoản đổi mật khẩu.
7. Một người gửi hàng loạt yêu cầu để ép đội hỗ trợ giảm tiêu chuẩn vì tồn đọng công việc.

**Mục tiêu bảo mật** không phải đơn giản tăng số bước. Mỗi bước phải cung cấp **bằng chứng có giá trị**, độc lập với nguồn có thể đã bị xâm phạm, hoặc bảo đảm một người duy nhất không thể tự ý cấp quyền khôi phục rủi ro cao.

### Bằng chứng mạnh không đồng nghĩa nhiều thông tin cá nhân

Câu hỏi kiểu “ngày sinh của bạn?”, “tên thú cưng?”, “bốn số cuối số điện thoại?” là dữ liệu có thể bị lộ, mua được, suy đoán hoặc biết qua mạng xã hội. Không nên dùng **knowledge-based authentication (KBA)** như phương án độc lập để phê duyệt quyền khôi phục có rủi ro cao.

Bằng chứng thường có giá trị hơn có thể bao gồm:

- **Recovery code** ngẫu nhiên đã cấp trước, được giữ riêng và dùng một lần.
- Quyền sở hữu **một authenticator/phương thức khôi phục đã liên kết trước** mà hệ thống còn tin cậy.
- Một bước xác minh danh tính được quy định theo mô hình identity proofing và yêu cầu pháp lý thực tế, có quy trình kiểm tra gian lận.
- **Kênh liên lạc độc lập đã đăng ký trước** và được xác nhận không cùng yếu tố đang nghi bị chiếm.
- Quy trình đặc biệt của tổ chức với kiểm tra trực tiếp và **maker-checker** khi không còn cách tự phục vụ an toàn.

Ảnh chụp giấy tờ hoặc cuộc gọi video **không tự bảo đảm đúng người**. Các bằng chứng này có rủi ro giả mạo, deepfake, dữ liệu rò rỉ và vấn đề riêng tư; chỉ dùng khi có cơ sở pháp lý, mức bảo vệ dữ liệu và quy trình kiểm chứng phù hợp.

## 3. Chính sách phê duyệt theo mức rủi ro

Một chính sách tốt xác định trước **điều kiện nào đủ để phê duyệt**, ai được quyết định và khi nào phải từ chối. Không để nhân viên tùy ý hạ tiêu chuẩn để xử lý nhanh.

| Mức rủi ro minh họa | Ví dụ tình huống | Điều kiện xét duyệt | Quyền sau phê duyệt |
| --- | --- | --- | --- |
| **Thấp** | Quên mật khẩu nhưng còn kênh khôi phục được xác minh đáng tin. | Có thể tự động kiểm tra reset token và chính sách chống lạm dụng. | Token đặt lại mật khẩu một lần, TTL ngắn. |
| **Trung bình** | Không dùng được MFA nhưng còn bằng chứng độc lập đã liên kết trước. | Xác minh thêm, kiểm tra các tín hiệu rủi ro và có thể yêu cầu review. | Quyền khôi phục có hạn và thông báo bảo mật. |
| **Cao** | Mất cả mật khẩu/MFA, nghi ngờ email bị chiếm, thay đổi số điện thoại gần đây. | Identity proofing mạnh hơn, xem xét dấu hiệu chiếm quyền, nhân sự có quyền thích hợp, có thể cần **hai phê duyệt độc lập**. | Grant rất hạn chế, có thời gian chờ theo chính sách và kiểm soát phiên. |
| **Đặc biệt** | Tài khoản admin, tài chính, chủ sở hữu tổ chức, nghi insider threat. | Chính sách chuyên biệt, phê duyệt nhiều vai trò độc lập, xác minh qua kênh được quản lý. | Không mặc định khôi phục toàn bộ đặc quyền; có thể cần quy trình riêng. |

Đây là **ma trận minh họa**, không phải quy định pháp lý hoặc tiêu chuẩn áp dụng cho mọi tổ chức. Một tài khoản có nhiều dữ liệu nhạy cảm có thể cần mức bảo vệ cao ngay cả khi yêu cầu trông bình thường.

Một bộ luật phê duyệt nên mô tả được bằng dữ liệu:

~~~text
risk_tier
policy_version
required_evidence_types
required_approver_roles
required_approval_count
independent_approver_groups
max_review_age
approved_grant_ttl
cooldown_or_hold_if_needed
session_revocation_policy
~~~

Giá trị chính sách phải do **backend tin cậy** quyết định, không nhận từ body request. Nếu mức rủi ro tăng trong thời gian chờ, không được tiếp tục áp dụng một policy yếu hơn mà bỏ qua tình trạng mới; cần đánh giá lại theo quy định.

### Quyết định phê duyệt phải tách khỏi đánh giá cảm tính

Bản ghi phê duyệt nên có **reason code**, loại bằng chứng đã kiểm chứng, phiên bản chính sách, người duyệt và timestamp. Không chỉ ghi một câu “Đã trao đổi, thấy có vẻ đúng”. Đồng thời, không biến audit log thành nơi lưu toàn bộ giấy tờ, mật khẩu hoặc bí mật khôi phục.

Nếu không đủ bằng chứng, phương án an toàn có thể là **từ chối, trì hoãn hoặc hướng dẫn một quy trình xác minh mạnh hơn**. Không được tự bỏ bước chỉ vì người dùng gây áp lực, viện dẫn chức vụ hoặc nói đây là trường hợp khẩn cấp.

## 4. Phân quyền và nguyên tắc maker-checker

**Maker-checker** (người lập/người kiểm) phân tách việc **tạo yêu cầu hoặc thu thập hồ sơ** với việc **quyết định phê duyệt**. Với tài khoản rủi ro cao, có thể yêu cầu **hai người phê duyệt độc lập** hoặc các nhóm chức năng khác nhau.

Các vai trò ví dụ:

| Vai trò | Được làm gì? | Không được làm gì? |
| --- | --- | --- |
| **Requester** | Khởi tạo hồ sơ khôi phục, cung cấp bằng chứng qua kênh phù hợp. | Tự thay đổi kết luận review hoặc nhận quyền admin bằng token yêu cầu. |
| **Support maker** | Ghi nhận yêu cầu và xác minh sơ bộ theo checklist. | Tự duyệt yêu cầu do mình tạo nếu chính sách cấm. |
| **Approver** | Xem bằng chứng đã được phép, xác nhận/từ chối với MFA quản trị. | Duyệt chính tài khoản của mình hoặc dùng vai trò khác để lách xung đột lợi ích. |
| **Security reviewer** | Kiểm tra rủi ro cao, đưa ra ý kiến hoặc phê duyệt độc lập. | Sửa trạng thái hash hoặc bỏ audit trail ngoài luồng chuẩn. |
| **Recovery executor** | Cấp grant có thời hạn sau khi đủ phê duyệt, hoặc hoàn tất reset hợp lệ. | Cấp grant khi yêu cầu chưa được duyệt hoặc đã hết hiệu lực. |
| **Auditor** | Xem log và quyết định theo quyền read-only. | Tự phê duyệt hoặc đọc token/mật khẩu thô nếu không cần thiết. |

**Tách người** không đủ khi mọi vai trò dùng chung tài khoản quản trị hoặc cùng một bí mật. Approver cần định danh cá nhân, xác thực mạnh (ưu tiên phương thức kháng phishing khi có thể), phân quyền tối thiểu và phiên làm việc được quản lý.

### Chống tự duyệt và trùng người duyệt

Tại lớp ứng dụng và database cần bảo đảm:

- Người tạo request không tự phê duyệt nếu chính sách yêu cầu độc lập.
- Một approver không được đếm hai lần cho cùng yêu cầu.
- Hai tài khoản quản trị của **cùng một người** không được coi là hai approver độc lập khi chính sách yêu cầu tách người thật.
- Một approver không được duyệt tài khoản do mình sở hữu/quản trị nếu đó là xung đột lợi ích.
- Nếu chính sách yêu cầu hai **nhóm chức năng** khác nhau, hai người thuộc cùng nhóm chưa đủ.
- Mọi thay đổi role/policy của approver cần có audit trail và không có hiệu lực hồi tố nhằm hợp thức hóa quyết định sai.

Quy tắc quorum (ví dụ hai phê duyệt) chỉ an toàn khi đi kèm **kiểm chứng độc lập và chống tài khoản quản trị bị chiếm quyền**. Nó không thay thế bước chứng minh người yêu cầu là chủ tài khoản.

## 5. Vòng đời của yêu cầu phê duyệt

Không nên dùng một cờ approved=true vì không thể hiện trạng thái bổ sung bằng chứng, hết hạn, bị hủy hoặc grant đã tiêu thụ.

~~~mermaid
stateDiagram-v2
    [*] --> PendingReview: Tạo yêu cầu và kiểm soát đầu vào
    PendingReview --> NeedsEvidence: Bằng chứng chưa đủ
    NeedsEvidence --> PendingReview: Bổ sung hợp lệ
    PendingReview --> Rejected: Không đạt chính sách
    PendingReview --> Approved: Đủ bằng chứng và quorum
    PendingReview --> Expired: Quá hạn review
    NeedsEvidence --> Expired: Quá hạn
    Approved --> Completed: Grant hợp lệ được dùng một lần
    Approved --> Cancelled: Rút yêu cầu / phát hiện rủi ro
    Approved --> Expired: Hết hạn grant
    Rejected --> [*]
    Cancelled --> [*]
    Expired --> [*]
    Completed --> [*]
~~~

**Approved** là một quyết định **có điều kiện, có thời hạn**, không phải trạng thái cho phép thay đổi tài khoản vĩnh viễn. Mỗi lần thực thi phải kiểm tra:

1. Yêu cầu đúng tài khoản và hành động đã được phê duyệt.
2. Trạng thái hiện tại là **approved**, chưa cancelled/expired/completed.
3. Thời hạn phê duyệt/grant chưa hết.
4. Bằng chứng và ngưỡng approver vẫn hợp lệ theo chính sách áp dụng.
5. **Password revision hoặc recovery epoch** chưa thay đổi theo cách làm mất hiệu lực grant.
6. Grant do server cấp đúng mục đích, còn hạn và chưa dùng lần nào.
7. Trạng thái tài khoản không bị khóa theo một quy tắc cấm khôi phục.

Nếu một người dùng đổi mật khẩu bằng kênh hợp lệ trong lúc hồ sơ khôi phục vẫn pending, hệ thống phải vô hiệu hóa hoặc đánh giá lại hồ sơ cũ theo chính sách. Không để quyết định từ ngày trước ghi đè mật khẩu vừa được thay đổi.

## 6. Bằng chứng, quyền riêng tư và kênh phê duyệt

Hồ sơ khôi phục có thể chứa dữ liệu nhạy cảm hơn cả thông tin đăng nhập: tài liệu danh tính, số liên lạc, lịch sử hoạt động và thông tin nội bộ. Chỉ thu thập **dữ liệu cần thiết**, theo cơ sở pháp lý/chính sách phù hợp, giới hạn người xem và thời gian giữ.

Các nguyên tắc:

- **Dữ liệu đã lộ công khai** chỉ là ngữ cảnh, không phải bằng chứng quyền sở hữu mạnh.
- Bằng chứng từ **cùng một kênh nghi bị chiếm** không được coi là nhiều yếu tố độc lập.
- Recovery code phải là giá trị ngẫu nhiên, lưu theo cơ chế an toàn, **dùng một lần** và được thu hồi khi sử dụng.
- Liên lạc với người dùng thông qua kênh đã xác lập **trước khi xảy ra sự cố**, nếu kênh đó còn đáng tin; không tùy tiện gửi token tới email/số điện thoại mới do requester vừa khai.
- Nhân viên chỉ được xem **bản tóm tắt đủ ra quyết định**, không cần mật khẩu gốc, session token hoặc toàn bộ tài liệu cho mọi người.
- Tài liệu gốc nếu phải lưu phải được mã hóa, kiểm soát truy cập, có retention/deletion và chống tải xuống không cần thiết.
- Khi từ chối, thông báo cho requester một cách phù hợp mà **không tiết lộ chính xác quy tắc chấm điểm hoặc metadata bí mật** có thể giúp vượt kiểm tra lần sau.

### Thông báo không đồng nghĩa cấp quyền

Hệ thống có thể gửi cảnh báo “Có yêu cầu khôi phục tài khoản của bạn” tới kênh liên lạc cũ, nhưng một email cảnh báo **không phải reset token**. Nếu email bị chiếm, gửi thông báo vẫn có thể hữu ích cho điều tra nhưng **không được xem đó là xác thực người nhận**.

Khi approval hoàn tất, token hành động phải được phân phối qua một **kênh được chính sách xác nhận còn an toàn**. Nếu không tồn tại kênh như vậy, có thể yêu cầu người dùng hoàn thành bước proofing bổ sung hoặc nhận quyền qua một quy trình bảo đảm tương đương; không cấp thẳng reset link cho bất kỳ người nào liên hệ tổng đài.

## 7. Thiết kế lưu trữ cho yêu cầu, phê duyệt và grant

Một thiết kế minh họa với PostgreSQL tách ba đối tượng:

- **recovery_requests:** hồ sơ và trạng thái quyết định.
- **recovery_approvals:** ai duyệt/từ chối và căn cứ chính sách.
- **recovery_grants:** token hành động có thời hạn, dùng một lần, chỉ được tạo sau khi đủ điều kiện.

~~~sql
CREATE TABLE recovery_requests (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL REFERENCES users(id),
    requested_action TEXT NOT NULL CHECK (
        requested_action IN ('password_reset')
    ),
    status TEXT NOT NULL CHECK (
        status IN (
            'pending_review', 'needs_evidence', 'approved',
            'rejected', 'cancelled', 'expired', 'completed'
        )
    ),
    policy_version TEXT NOT NULL,
    risk_tier TEXT NOT NULL,
    required_approvals INTEGER NOT NULL CHECK (required_approvals >= 1),
    password_revision_at_request BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    review_expires_at TIMESTAMPTZ NOT NULL,
    approved_until TIMESTAMPTZ NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE recovery_approvals (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES recovery_requests(id),
    approver_id UUID NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approve', 'reject')),
    role_at_decision TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (request_id, approver_id)
);

CREATE TABLE recovery_grants (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE REFERENCES recovery_requests(id),
    user_id UUID NOT NULL REFERENCES users(id),
    purpose TEXT NOT NULL CHECK (purpose = 'password_reset'),
    token_digest BYTEA NOT NULL UNIQUE,
    issued_password_revision BIGINT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ NULL,
    revoked_at TIMESTAMPTZ NULL
);
~~~

Đây là **một mô hình giảng dạy**, chưa bao gồm đầy đủ bảng outbox, audit, evidence vault, tenant, permission hay retention. Trong production, cần xác minh tính toàn vẹn giữa request.user_id và grant.user_id (ví dụ bằng khóa ghép/ràng buộc hoặc code transaction tin cậy), đồng thời thêm các kiểm tra role/quorum ở lớp chính sách.

### Vì sao tách bảng grant?

**Approval record không nên là bearer credential.** Một approver bấm “Approve” không được làm cho người đang giữ ID yêu cầu có thể tự động đặt lại mật khẩu. Server chỉ tạo grant khi chính sách đã thỏa, rồi chuyển **token ngẫu nhiên có entropy cao** tới kênh đã được phê duyệt.

Để lưu grant:

- Sinh token bằng CSPRNG, ví dụ **32 byte ngẫu nhiên**.
- Lưu digest (hoặc HMAC theo thiết kế) của token, **không lưu raw token**.
- Gắn token với request ID, user ID, mục đích password_reset, expiry và password_revision.
- Thu hồi sau khi dùng; thu hồi sớm nếu request bị hủy, tài khoản đổi mật khẩu hoặc phát hiện rủi ro.
- Nếu cần gửi token bằng worker, ghi **outbox payload được mã hóa bằng AEAD** trong cùng transaction cấp grant, giữ khóa ngoài database và kiểm soát quyền worker. Không ghi token rõ trong log/queue.

SHA-256 digest có thể phù hợp để lưu **token ngẫu nhiên 256 bit** nhằm đối chiếu, vì token không được chọn theo trí nhớ con người. **Không dùng SHA-256(password) để lưu mật khẩu:** mật khẩu có thể bị đoán ngoại tuyến, cần Argon2id hoặc thuật toán password hashing chuyên dụng có salt và work factor.

## 8. Phê duyệt nguyên tử và chống race condition

Hai approver có thể bấm duyệt gần như cùng lúc. Một yêu cầu cũng có thể vừa bị **cancelled** khi một người duyệt, hoặc mật khẩu tài khoản vừa được đổi. Nếu code chỉ kiểm tra trạng thái trước rồi cập nhật không có điều kiện, hệ thống có thể tạo grant cho hồ sơ không còn hợp lệ.

**Cách tiếp cận:** đóng mọi bước làm thay đổi quyết định vào transaction. Cần có một **điểm tuần tự hóa** theo user hoặc request và thứ tự khóa nhất quán.

~~~text
BEGIN TRANSACTION
    khóa user theo id
    khóa recovery_request theo id
    xác minh lại status, expiry, policy, password_revision
    kiểm tra approver, xung đột lợi ích, role và MFA
    insert approval (unique request + approver)
    đọc lại tập approvals trong giao dịch
    nếu đạt quorum và đủ loại bằng chứng:
        set request.status = approved, approved_until = ...
        tạo recovery_grant một lần, token_digest + expiry
        ghi outbox event được bảo vệ + audit decision
    nếu chưa đạt:
        chỉ lưu approval và audit, request vẫn pending
COMMIT
~~~

Các điều kiện chỉ có thể được áp dụng chính xác khi lớp điều phối **kiểm tra số hàng bị ảnh hưởng** và bảo đảm transaction thật. Nếu một bước lỗi, **ROLLBACK toàn bộ**, không để lại approval/decision/grant không nhất quán.

### SQL minh họa cho quyết định (không phải script độc lập)

~~~sql
BEGIN;

-- Sau khi đã xác định user_id theo request_id ở bước định tuyến:
SELECT id, password_revision, status
FROM users
WHERE id = :user_id
FOR UPDATE;

SELECT id, user_id, status, policy_version, risk_tier,
       required_approvals, password_revision_at_request,
       review_expires_at, version
FROM recovery_requests
WHERE id = :request_id AND user_id = :user_id
FOR UPDATE;

-- Ứng dụng bắt buộc kiểm tra:
-- status = 'pending_review'
-- review_expires_at > thời điểm quyết định
-- revision hiện tại khớp hoặc chính sách tái thẩm định áp dụng
-- approver đang đủ quyền, MFA/step-up hợp lệ, không xung đột lợi ích
-- evidence policy đã thỏa; nếu không thì ROLLBACK.

INSERT INTO recovery_approvals (
    id, request_id, approver_id, decision,
    role_at_decision, policy_version, reason_code
)
VALUES (
    :approval_id, :request_id, :approver_id, 'approve',
    :role, :policy_version, :reason_code
);

-- Đọc và đánh giá quorum từ danh sách approver độc lập,
-- không chỉ COUNT(*) nếu policy yêu cầu nhóm/vai trò khác nhau.
SELECT approver_id, role_at_decision, decision
FROM recovery_approvals
WHERE request_id = :request_id;

-- Nếu policy đã đạt: UPDATE request với expected version,
-- INSERT grant một lần và outbox. Nếu chưa đạt, giữ pending.
-- Chỉ COMMIT khi mọi điều kiện và ghi đều hợp lệ.

COMMIT;
~~~

**Lưu ý về CHECK policy:** Với hai nhóm approver bắt buộc, COUNT(*) = 2 **chưa đủ** nếu cả hai cùng nhóm không hợp lệ; cần policy engine kiểm tra vai trò, tính độc lập và dữ liệu xác minh. UNIQUE (request_id, approver_id) ngăn một ID tự bấm hai lần nhưng không phát hiện hai tài khoản được cấp cho cùng một con người. Hệ thống IAM và chính sách phân quyền cần xử lý điều đó.

### Không cấp hai grant do callback chạy lại

Nhà cung cấp thông báo, gateway hoặc trình duyệt có thể retry. Cần:

- Kiểm tra request.status, version và password_revision ngay trong transaction.
- Có UNIQUE trên request_id trong **recovery_grants** nếu mỗi request chỉ được phép có một grant.
- Không gửi token khi transaction rollback.
- Tách event ID và idempotency khỏi token, tránh thay token/cấp lại vô tình sau một lỗi mạng.
- Nếu approval đã commit nhưng response bị mất, truy hồi trạng thái đã lưu; không diễn giải request retry như một phê duyệt mới.

## 9. Pseudocode điều phối phê duyệt

Pseudocode này tập trung **quyết định có kiểm soát**, không hiện thực đầy đủ framework hay identity proofing:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class DecisionResult:
    status: str


def approve_recovery(request_id, approver, policy, repo):
    # Trước đó: approver đã đăng nhập ở phiên quản trị,
    # thực hiện step-up/MFA và được rate limit.
    require_admin_step_up(approver)

    # Lookup chỉ phục vụ định tuyến khóa, KHÔNG quyết định quyền.
    user_id = repo.lookup_request_user_id(request_id)
    if user_id is None:
        return DecisionResult("not_available")

    with repo.transaction() as tx:
        user = tx.lock_user_for_update(user_id)
        request = tx.lock_request_for_update(request_id, user_id)

        if (
            user is None
            or request is None
            or request.status != "pending_review"
            or request.review_expired()
            or request.password_revision_at_request
               != user.password_revision
        ):
            tx.rollback()
            return DecisionResult("not_available")

        # Không nhận risk_tier hoặc required_approvals từ client.
        # Đánh giá role, conflict of interest, bằng chứng và policy
        # từ server-side state mới nhất.
        if not policy.can_approve(approver, user, request):
            tx.rollback()
            return DecisionResult("not_available")

        # Unique(request_id, approver_id) chống ghi trùng.
        tx.add_approval(
            request_id=request.id,
            approver_id=approver.id,
            reason_code="evidence_verified",
            policy_version=policy.version,
        )

        approvals = tx.list_approvals(request.id)
        if policy.quorum_and_evidence_satisfied(
            request, approvals, user
        ):
            # Hàm này chỉ được gọi một lần trên request; trong cùng TX:
            # - request -> approved với approved_until
            # - tạo grant ngẫu nhiên với digest và TTL
            # - ghi encrypted outbox event cho kênh đã xác minh
            # - ghi audit an toàn
            tx.approve_and_issue_recovery_grant(request, user)
            return DecisionResult("approved")

        tx.record_approval_audit(request.id)
        return DecisionResult("awaiting_other_approvers")
~~~

**Giới hạn của ví dụ:** Đây là pseudocode có các API giả định như require_admin_step_up và repo.transaction, không phải chương trình chạy độc lập. Nó chỉ đúng nếu transaction manager commit khi thoát khối thành công, mọi hàm kiểm tra dữ liệu đều dùng trạng thái trong transaction, và **approve_and_issue_recovery_grant** đảm bảo không tạo token ngoài cơ chế lưu trữ/audit/outbox được bảo vệ. Trong bản triển khai thật, nên lấy mật khẩu/token/raw evidence ra khỏi mọi logger và tuân thủ giao thức notification.

Nhánh từ chối không nên tiết lộ chi tiết policy hoặc lý do từ chối cho requester chưa được xác minh. Nhân viên có quyền audit có thể xem reason code qua kênh đã xác thực.

## 10. Sau phê duyệt: cấp grant và đặt mật khẩu mới an toàn

**Approval chưa kết thúc khôi phục.** Sau khi đủ điều kiện, server tạo **grant ngắn hạn, một lần dùng** cho đúng tài khoản và gửi qua kênh khôi phục đã được xác minh. Người dùng cần chứng minh sở hữu grant ở bước thực thi. Grant **không được dùng trực tiếp như session login đầy đủ**.

Luồng thực thi:

~~~mermaid
flowchart TD
    A["Review đủ chính sách và quorum"] --> B["Cấp grant ngẫu nhiên, lưu digest, expiry"]
    B --> C["Worker gửi grant qua kênh phục hồi đã xác minh"]
    C --> D["Người dùng gửi grant + mật khẩu mới qua TLS"]
    D --> E["Kiểm tra token, rate limit và chính sách mật khẩu"]
    E --> F["Argon2id hash mật khẩu mới với salt mới"]
    F --> G["BEGIN transaction ngắn"]
    G --> H["Khóa user rồi recovery request/grant"]
    H --> I{"Approval/grant/revision còn hợp lệ?"}
    I -- "Không" --> J["ROLLBACK; từ chối an toàn"]
    I -- "Có" --> K["Thay credential, tăng revision/epoch"]
    K --> L["Consume grant + complete request + revoke grant khác"]
    L --> M["Ghi audit/outbox, COMMIT"]
    M --> N["Thu hồi phiên theo policy; thông báo bảo mật"]
~~~

### Password hashing trong bước thực thi

Hash mật khẩu mới bằng **Argon2id**, hoặc thuật toán password hashing được phê duyệt, với salt ngẫu nhiên mới và chi phí được benchmark trên hệ thống mục tiêu. Ví dụ Python với argon2-cffi:

~~~python
from argon2 import PasswordHasher, Type

hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB = 64 MiB
    parallelism=1,
    salt_len=16,
    hash_len=32,
    type=Type.ID,
)


def new_credential_from_recovery(new_password: str) -> str:
    # Chỉ gọi sau validation password, rate limit và kiểm tra
    # sơ bộ rằng grant có tồn tại, chưa bị từ chối.
    # Thư viện tự tạo salt ngẫu nhiên cho từng lần hash.
    return hasher.hash(new_password)
~~~

Cost ở trên chỉ minh họa, **không phải ngưỡng cố định cho mọi ứng dụng**. Argon2id dùng CPU/RAM đáng kể, nên cần giới hạn số yêu cầu hash đồng thời. Hash nên được chuẩn bị **ngoài transaction ngắn** để không giữ khóa DB trong lúc KDF chạy; sau đó kiểm tra lại toàn bộ quyền grant **bên trong transaction**.

Hash cũ có thể là bcrypt, scrypt hoặc PBKDF2; quá trình recovery không cần biết mật khẩu cũ nếu đã **xác minh đầy đủ quyền khôi phục qua quy trình độc lập**. Hash mới phải được tạo **trực tiếp từ mật khẩu mới**, không từ digest legacy. Nếu dùng pepper, áp dụng thiết kế pepper hiện hành và lưu pepper version tương ứng trong cùng giao dịch; không để pepper lộ trong database.

### Bảo đảm token không dùng lại

Cần liên kết các thao tác sau **atomically trong một transaction**:

1. Khóa user, request và grant theo thứ tự nhất quán.
2. Xác minh request đã được approved, còn hạn, grant đúng purpose và **chưa consumed/revoked**, password_revision trùng với lúc cấp.
3. Cập nhật scheme/hash/pepper_version/revision cho credential mới.
4. Consume grant, đánh dấu request completed; thu hồi các grant/reset token khác chưa dùng cho user theo chính sách.
5. Tăng session epoch hoặc ghi lệnh thu hồi phiên phù hợp; ghi audit và event outbox không chứa mật khẩu/token.
6. COMMIT. Nếu một điều kiện hoặc ghi thất bại, ROLLBACK tất cả.

Nếu chỉ **đổi hash rồi commit**, sau đó mới xóa grant, tiến trình có thể chết ở giữa và grant vẫn còn quyền reset. Đó là lỗi nghiêm trọng. Việc consume token và thay credential phải có cùng ranh giới transaction hoặc cơ chế phân tán được thiết kế với bất biến tương đương.

## 11. Quy trình phê duyệt và chính sách phiên đăng nhập

Một approval thành công thường cần có cơ chế phát hiện sự kiện trái phép và xử lý session:

| Thành phần | Quy tắc cần quyết định |
| --- | --- |
| **Session đang hoạt động** | Thu hồi hoặc yêu cầu tái xác thực theo rủi ro; trường hợp account takeover nên ưu tiên chặn những phiên cũ. |
| **Refresh token** | Revoke/rotate token cũ; không chỉ thay password hash. |
| **JWT tự chứa** | Đổi mật khẩu **không tự vô hiệu hóa JWT đã ký**; dùng TTL ngắn, phiên bản session hoặc cơ chế revocation phù hợp. |
| **MFA/passkey** | Nếu quá trình recovery bao gồm thay một yếu tố, bắt buộc quy trình riêng để đăng ký lại; không tự loại bỏ tất cả MFA. |
| **Kênh liên lạc đã đăng ký** | Thông báo sự kiện bảo mật qua các kênh đáng tin, tránh gửi grant vào kênh đang nghi bị chiếm. |
| **API key hoặc khóa tổ chức** | Đánh giá riêng; reset password không mặc nhiên thu hồi mọi credential độc lập. |
| **Audit/incident response** | Ghi sự kiện, policy version và approver ID; theo dõi bất thường, không log bí mật. |

**Quyền được phê duyệt phải có phạm vi tối thiểu.** Ví dụ quyền password_reset không tự cho phép thay email, thêm phương thức MFA mới, chuyển quyền sở hữu tổ chức hoặc vô hiệu hóa kiểm soát chống gian lận.

Không tuyên bố “đã đăng xuất mọi thiết bị” nếu hệ thống chỉ mới xếp hàng yêu cầu thu hồi tới một session store khác mà chưa có xác nhận thực thi.

## 12. Các trường hợp cần từ chối hoặc chuyển lên cấp cao hơn

| Tình huống | Phản ứng an toàn |
| --- | --- |
| Người yêu cầu chỉ biết thông tin hồ sơ công khai. | Không xem đó là chứng cứ đủ; yêu cầu phương thức kiểm chứng mạnh hơn. |
| Email khôi phục nghi đã bị chiếm. | Không gửi grant vào đúng email đó chỉ vì nó có trong database. |
| Approver tự duyệt hồ sơ mình tạo hoặc tài khoản của mình. | Từ chối quyết định, ghi audit và chuyển cho approver độc lập. |
| Hai phê duyệt đến từ cùng một người qua hai tài khoản admin. | Không đếm là độc lập nếu policy yêu cầu hai người thật khác nhau. |
| Request đã expired/cancelled nhưng callback approval đến trễ. | Không chấp nhận; không tạo grant. |
| Tài khoản vừa đổi mật khẩu sau khi mở hồ sơ recovery. | Kiểm tra revision/epoch; thu hồi hoặc yêu cầu đánh giá lại. |
| Approval chỉ đủ số lượng nhưng thiếu vai trò/nhóm bắt buộc. | Giữ pending; không được tự cấp grant. |
| Không có kênh độc lập nào còn tin cậy. | Không hạ cấp bằng việc gửi token vào kênh mới do requester tự khai; dùng quy trình proofing đã phê duyệt. |
| Có dấu hiệu tấn công hỗ trợ khách hàng hoặc cưỡng ép nhân viên. | Tạm dừng, escalation tới security và giữ bằng chứng/audit an toàn. |
| Thư viện hash hoặc secret manager gặp lỗi. | Fail closed; không lưu mật khẩu bản rõ/không bỏ pepper để “cho kịp xử lý”. |
| Khôi phục đã approved nhưng grant bị dùng trước đó. | Không cho dùng lại; yêu cầu luồng mới nếu cần. |
| App mất kết nối ngay lúc COMMIT. | Truy hồi trạng thái transaction bằng ID/grant trước khi retry; không cấp quyền lần nữa một cách mù quáng. |

**Phê duyệt rủi ro cao cần có đường ngoại lệ có quản lý** cho các sự cố thật sự đặc biệt, nhưng đường ngoại lệ cũng phải có quyền hạn rõ, bằng chứng được lưu theo quy định, thời hạn và audit. “Break-glass” không đồng nghĩa với khả năng một admin bỏ qua mọi cơ chế kiểm chứng mà không ai biết.

## 13. Audit, metric và kiểm thử bảo mật

Audit trail cần cho phép trả lời **ai, vào lúc nào, theo chính sách gì, cho tài khoản nào và dựa vào loại bằng chứng nào** đã ra quyết định. Những sự kiện nên lưu ở kênh được bảo vệ chống sửa trái phép:

- Recovery request created, evidence requested, evidence verified, risk tier changed.
- Review approval/rejection với approver ID, role, policy version, reason code.
- Approval quorum reached, grant issued, delivered (nếu biết), expired, revoked hoặc consumed.
- Credential changed, password revision/session epoch updated, session revocation requested/applied.
- Attempt to approve own request, duplicate approval, mismatched role, conflict of interest hoặc yêu cầu ngoài hạn.

**Không lưu** mật khẩu, raw reset token, URL chứa token, khóa pepper, đầy đủ giấy tờ nhận dạng trong audit log chung. Với evidence vault, ghi reference ID và áp dụng retention, mã hóa, quyền xem tối thiểu. Những người có quyền đọc log không được tự động có quyền reset tài khoản.

### Metric cần theo dõi

- Thời gian chờ phê duyệt theo risk tier, tỷ lệ pending/rejected/approved/expired.
- Tỷ lệ escalation và thiếu bằng chứng, số yêu cầu bị hủy vì credential revision đổi.
- Số lần tự phê duyệt bị chặn, yêu cầu từ một approver bất thường, grant phát hành không được dùng.
- Lỗi outbox/notification, thời gian grant còn sống, số lần thử token đã consumed.
- Độ trễ và tài nguyên Argon2id khi thực thi reset; số login thất bại hoặc rủi ro sau recovery.

Metric không được trở thành mục tiêu ép nhân viên tăng **tỷ lệ approval** bằng cách giảm yêu cầu kiểm chứng.

### Ma trận kiểm thử tối thiểu

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Request hợp lệ, evidence đủ, approver được phép. | Ghi decision/audit; nếu đủ quorum thì chuyển approved đúng policy. |
| Chưa đủ số approver hoặc thiếu nhóm bắt buộc. | Vẫn pending, không tạo grant. |
| Maker tự approve, hai tài khoản của cùng người hoặc approval trùng. | Bị chặn, không tăng quorum. |
| Request expired/rejected/cancelled. | Không chấp nhận approval đến trễ, không cấp grant. |
| Mật khẩu vừa đổi giữa lúc review. | Revision mismatch, yêu cầu đánh giá lại hoặc vô hiệu hóa hồ sơ. |
| Hai approver bấm đồng thời vào quyết định cuối. | Chỉ một transition approved và tối đa một grant cho request. |
| Mất phản hồi ngay sau COMMIT approval. | Retry truy hồi trạng thái, không tạo grant thứ hai. |
| Approval đủ nhưng kênh gửi grant không còn tin cậy. | Không gửi token sang kênh nghi bị chiếm; chuyển quy trình theo chính sách. |
| Token grant sai purpose/expired/revoked/consumed. | Không reset credential. |
| Hai request dùng cùng grant đồng thời. | Tối đa một thay đổi mật khẩu thành công. |
| Hai grant cũ cùng user đã được phát hành trong những request trước. | Sau một reset thành công, grant còn lại không thể dùng do revoke/revision. |
| Argon2id tạo hash nhưng transaction thực thi rollback. | Credential cũ còn nguyên, grant không bị consumed. |
| Password reset commit nhưng thông báo lỗi. | Credential mới có hiệu lực; outbox có thể retry sau commit. |
| Tài khoản có session cũ/JWT còn hiệu lực. | Thu hồi đúng chính sách bằng session epoch/revocation; không tuyên bố thu hồi nếu chưa xảy ra. |
| Tài khoản đặc quyền hoặc nghi chiếm quyền. | Dùng policy tăng cường, không giảm quyền kiểm duyệt. |

## 14. Tình huống thực tế và checklist

Một nhân viên vận hành hệ thống mất điện thoại chứa MFA và không nhớ mật khẩu. Email công việc cũng đang bị nghi đã bị truy cập trái phép. Người đó yêu cầu bộ phận hỗ trợ “bỏ MFA và gửi password reset link ngay” vì công việc khẩn cấp.

**Không nên làm:** chỉ hỏi tên, ngày sinh và số điện thoại trong hồ sơ; gửi reset token tới email đang nghi bị chiếm; để người nhận cuộc gọi tự duyệt và đặt mật khẩu cho người yêu cầu. Cách này biến bộ phận hỗ trợ thành đường vòng qua kiểm soát đăng nhập.

**Luồng phê duyệt có thể phù hợp:**

1. Tạo recovery request ở trạng thái pending_review, xác định tài khoản đích và risk tier cao theo chính sách.
2. Yêu cầu bằng chứng độc lập được chuẩn bị trước hoặc identity proofing theo quy định, **không dựa riêng vào email đang bị nghi xâm nhập**.
3. Người làm support ghi nhận bằng chứng; một hoặc nhiều approver độc lập được quyền phù hợp đánh giá. Không dùng chung tài khoản quản trị.
4. Nếu thiếu bằng chứng, giữ pending hoặc từ chối; nếu đủ quorum, ghi approval có hạn trong transaction, cấp grant phục hồi giới hạn.
5. Deliver grant qua kênh an toàn đã được xác nhận hoặc quy trình tương đương; không đưa token vào log hoặc màn hình hỗ trợ có người xem không liên quan.
6. Người dùng đặt mật khẩu mới. Server tạo hash Argon2id với **salt mới**, rồi transaction atomically đổi credential, consume grant, revoke grant cũ và tăng password_revision/session_epoch.
7. Thực hiện chính sách thu hồi session và đăng ký lại MFA bằng **quy trình tách biệt** có kiểm soát; phát cảnh báo bảo mật sau commit.
8. Audit lại quyền phê duyệt, grant issuance và những phiên/thiết bị còn hoạt động, có đường xử lý incident nếu phát hiện giả mạo.

### Checklist phê duyệt khôi phục

1. **Tài khoản và hành động** được định danh chính xác; requester không thể tự chọn chính sách hoặc mức rủi ro.
2. **Bằng chứng đủ mạnh và phù hợp** với tình huống mất credential; không dựa duy nhất vào KBA hay kênh nghi bị chiếm.
3. **Approver định danh cá nhân, MFA mạnh, phân quyền tối thiểu**; maker-checker/two-person integrity theo risk tier.
4. **Không tự duyệt, không đếm trùng, không xung đột lợi ích**; audit đầy đủ quyết định và policy version.
5. Yêu cầu có **state machine, expiry, cancellation và password_revision binding**; approval không có hiệu lực vô hạn.
6. Quyết định và grant issuance diễn ra **trong transaction**, chống race với hai approver và retry.
7. Grant là **bearer token entropy cao**, một lần dùng, thời hạn ngắn, chỉ dành cho password_reset; không phải session đăng nhập.
8. Token chỉ được gửi qua **kênh khôi phục đã xác minh tin cậy**, lưu digest/HMAC, không lưu token thô trong log/DB.
9. Mật khẩu mới được **hash trực tiếp bằng Argon2id hoặc thuật toán phù hợp** với salt mới, cost đã benchmark, và không bị lưu dạng rõ.
10. Credential change + token consume + revocation + revision được ghi **atomically**, có chính sách session/refresh token rõ ràng.
11. Có bảo vệ chống enumeration, rate limiting, giới hạn tác vụ hash đồng thời, xử lý lỗi fail closed và thông báo không lộ bí mật.
12. Bằng chứng nhạy cảm được bảo vệ, audit có retention và đội security có khả năng phát hiện approval bất thường.

**Ghi nhớ:** Phê duyệt khôi phục là **quyết định về quyền sở hữu và rủi ro**, không phải một nút bấm bỏ qua mật khẩu/MFA. Một thiết kế an toàn kết hợp bằng chứng đáng tin, vai trò phê duyệt độc lập, trạng thái và thời hạn rõ ràng, grant giới hạn mục đích, transaction chống race và password hash mới có salt/chi phí phù hợp. Quy trình chỉ hoàn tất khi người dùng hợp lệ lấy lại quyền truy cập mà không tạo một đường chiếm quyền dễ khai thác hơn đăng nhập bình thường.

**Tài liệu tham khảo:** [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html), [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106). Khi triển khai cần đối chiếu chính sách định danh, tuân thủ và quyền riêng tư thực tế của tổ chức.
