# Chỉ số đăng ký, thành công, thất bại và khôi phục MFA

**Vận hành xác thực đa yếu tố (Multi-Factor Authentication – MFA)** không chỉ là bật tính năng và kiểm tra người dùng có đăng nhập được hay không. Một hệ thống MFA tốt phải trả lời được bốn câu hỏi:

1. **Đăng ký:** Bao nhiêu tài khoản thuộc diện áp dụng đã có authenticator phù hợp và có thể sử dụng?
2. **Thành công:** Bao nhiêu giao dịch thật sự hoàn tất MFA và được cấp kết quả xác thực đúng chính sách?
3. **Thất bại:** Người dùng gặp lỗi gì, hệ thống bị tấn công thế nào, có đường nào bỏ qua MFA hay không?
4. **Khôi phục:** Khi mất phương tiện xác thực, người dùng có lấy lại quyền truy cập an toàn mà không tạo lối đi cho kẻ mạo danh không?

Các câu hỏi liên quan nhưng **không thể gộp thành một “tỷ lệ MFA thành công”**. Ví dụ, số lượt mã OTP đúng không cho biết có bao nhiêu **phiên đăng nhập** thành công; số authenticator đã đăng ký không cho biết có bao nhiêu **tài khoản** được bảo vệ; số lượt khôi phục thành công không chứng minh quy trình recovery an toàn.

Bài thuộc chương **Vận hành và ứng phó sự cố** của mô-đun bảo mật **xác thực đa yếu tố**. Kiến thức áp dụng chung cho IdP, ứng dụng, dịch vụ và tổ chức, **không phụ thuộc ngôn ngữ lập trình hoặc nhà cung cấp MFA**.

Mục tiêu là biết xây **từ điển chỉ số**, thu thập các sự kiện có ý nghĩa, chọn mẫu số đúng, tách lỗi kỹ thuật khỏi dấu hiệu tấn công, thiết lập cảnh báo và điều tra sự cố mà **không làm lộ bí mật xác thực**.

## 1. Đo cái gì: mức bao phủ, luồng xác thực và mức an toàn

Bốn nhóm chỉ số phục vụ những quyết định khác nhau:

| Nhóm | Câu hỏi quản trị | Chỉ số tiêu biểu |
| --- | --- | --- |
| **Bao phủ/đăng ký** | Ai đáng lẽ phải dùng MFA và ai đã có phương thức hợp lệ? | Enrollment coverage, phương thức được phép, backup coverage, activation rate. |
| **Sử dụng/xác thực** | Giao dịch yêu cầu MFA có kết thúc đúng chính sách không? | Transaction success rate, challenge acceptance rate, abandon/timeout rate, p95 latency. |
| **Lỗi và tấn công** | Những thất bại nào là lỗi người dùng, lỗi hệ thống hay dấu hiệu xâm nhập? | Invalid proof, replay, push fatigue, policy denial, verifier errors, bypass attempts. |
| **Khôi phục và sự cố** | Recovery có đủ an toàn, khả dụng và được xử lý khi có gian lận không? | Recovery completion, contested recovery, time to resolve, unauthorized authenticator activation. |

**Không tối ưu một chỉ số bằng cách làm xấu chỉ số khác.** Ví dụ:

- Để tăng tỷ lệ đăng nhập, cho phép bỏ MFA khi push không đến sẽ tạo **đường đi vòng**.
- Để giảm thất bại, mở rộng vô hạn cửa sổ TOTP/HOTP sẽ làm tăng nguy cơ đoán mã.
- Để tăng “khôi phục thành công”, cho phép reset MFA chỉ bằng một email dễ bị chiếm sẽ làm giảm bảo mật.
- Để giảm số sự kiện bị từ chối, không ghi nhận các yêu cầu bị chặn sẽ làm báo cáo **mất khả năng phát hiện tấn công**.

Chất lượng vận hành là sự cân bằng giữa **độ bao phủ, hiệu quả xác thực, khả năng phục hồi, chống lạm dụng và trải nghiệm của người dùng hợp lệ**.

## 2. Chọn đúng đơn vị đo: tài khoản, credential, challenge hay phiên?

Một tài khoản có thể có nhiều authenticator; một lần đăng nhập có thể tạo nhiều challenge; một challenge có thể được thử nhiều lần; một lần hoàn tất MFA có thể chưa dẫn đến phiên ứng dụng.

| Đơn vị | Định nghĩa | Không được dùng thay cho |
| --- | --- | --- |
| **Account** | Tài khoản người dùng thuộc phạm vi chính sách, được xác định ở phía tin cậy. | Số thiết bị hoặc số challenge. |
| **Authenticator/Credential** | Một phương tiện/credential đã đăng ký, có trạng thái active/revoked. | Số người dùng được bảo vệ. |
| **Enrollment transaction** | Một quy trình thêm, thay hoặc đăng ký credential cụ thể. | Số credential đã kích hoạt. |
| **Authentication transaction** | Một giao dịch đăng nhập/reauthentication/step-up, gắn tài khoản và ngữ cảnh. | Số lần nhập OTP. |
| **MFA challenge** | Yêu cầu chứng minh một yếu tố cụ thể theo giao dịch. | Toàn bộ luồng đăng nhập hoặc một phiên. |
| **Proof attempt** | Một lần nộp mã/chữ ký/phản hồi push tới verifier. | Một challenge duy nhất. |
| **Session established** | Phiên được tạo/nâng mức sau khi đủ authentication và policy. | Chỉ việc verifier chấp nhận một proof. |
| **Recovery case** | Một hồ sơ yêu cầu khôi phục quyền truy cập, có trạng thái và chính sách. | Số email hoặc mã recovery đã gửi. |

### Ví dụ về việc đếm sai

Một người dùng thử nhập TOTP **ba lần** trong cùng challenge, lần thứ ba đúng, sau đó phiên được cấp.

- **3 proof attempts**: hai lần không khớp, một lần hợp lệ.
- **1 challenge**: được hoàn tất thành công.
- **1 authentication transaction**: thành công nếu mọi yếu tố/chính sách đạt.
- **1 session**: được cấp đúng giao dịch.

Nếu báo cáo “tỷ lệ MFA thành công” là `1/3` dựa trên số lần nhập mã, người quản lý có thể hiểu nhầm hai phần ba người dùng không đăng nhập được. Nếu chỉ đếm challenge mà bỏ qua các lần nhập sai, đội bảo mật lại có thể mất dấu hiệu dò mã.

**Quy tắc:** mỗi chỉ số phải chỉ rõ **đơn vị quan sát, tử số, mẫu số, cửa sổ thời gian và trạng thái kết thúc**.

## 3. Từ điển chỉ số phải được định nghĩa trước dashboard

Một chỉ số đủ rõ nên có các thuộc tính sau:

| Thuộc tính | Câu hỏi cần trả lời |
| --- | --- |
| **Metric name và mục tiêu** | Đo hiện tượng nào, dùng để quyết định điều gì? |
| **Đơn vị** | Đếm account, credential, transaction, attempt hay case? |
| **Tử số/mẫu số** | Những trạng thái nào được tính, những gì bị loại? |
| **Cửa sổ thời gian** | Theo ngày, tuần, tháng, thời điểm chụp hay cohort phát sinh? |
| **Nguồn có thẩm quyền** | Registry, IdP, verifier, RP hay recovery service? |
| **Chiều phân tích** | Phương thức, ứng dụng, policy, vai trò, thiết bị, client và nhóm rủi ro. |
| **Xử lý trùng/lỗi** | Có gộp retry, event gửi lại và transaction chưa kết thúc không? |
| **Chủ sở hữu chỉ số** | Ai xử lý khi số liệu thay đổi hoặc nguồn dữ liệu thiếu? |
| **Độ tin cậy số liệu** | Độ trễ ingest, dữ liệu mất, clock skew, định nghĩa thay đổi. |

### Tỷ lệ theo snapshot và theo cohort khác nhau

- **Snapshot coverage:** tại cuối ngày, bao nhiêu tài khoản đang active **có ít nhất một phương thức đạt chính sách**.
- **Cohort conversion:** trong những yêu cầu enrollment **bắt đầu trong một khoảng thời gian**, bao nhiêu yêu cầu đã hoàn tất sau thời gian quan sát đầy đủ.

Một cohort mới tạo chiều hôm qua vẫn có nhiều request `PENDING`. Nếu so với cohort tháng trước đã hoàn tất toàn bộ, tỷ lệ hoàn thành có vẻ giảm dù hệ thống không hỏng. Cần hiển thị **pending** hoặc dùng một cohort đã đủ thời gian kết thúc.

### Một bản ghi trùng không phải một sự kiện mới

Hệ thống logging/queue có thể gửi lại event sau lỗi mạng. Khi tổng hợp, dùng **event ID** và **transaction ID** để loại trùng phù hợp. Không cho mỗi lần retry ghi thành một lần enrollment mới hoặc nhiều lần xác thực thành công.

## 4. Chỉ số đăng ký MFA: từ khả năng đáp ứng đến sẵn sàng sử dụng

### 4.1. Mức bao phủ của tài khoản

\[
\text{Enrollment coverage} =
\frac{\text{Số tài khoản đủ điều kiện có ≥1 authenticator active và được policy chấp nhận}}
{\text{Tổng số tài khoản active thuộc phạm vi policy}} \times 100\%
\]

**Ví dụ:** tổ chức có 1.000 tài khoản active thuộc diện bắt buộc MFA; 820 tài khoản có ít nhất một authenticator active **được phép** theo chính sách. Coverage là **82%**.

Những lưu ý quan trọng:

- Đếm **tài khoản duy nhất**, không đếm tổng số passkey/token.
- Credential bị revoke, suspended hoặc chưa verify **không được coi là đã đăng ký hoàn tất**.
- Tài khoản quản trị buộc dùng **phishing-resistant MFA** không được tính đạt chỉ vì đã bật SMS OTP.
- Phải ghi rõ có đưa **tài khoản dịch vụ, tài khoản khẩn cấp, người dùng ngừng hoạt động hoặc khách bên ngoài** vào mẫu số hay không.
- Nếu nhiều ứng dụng có policy khác nhau, có thể cần **coverage theo policy/tài nguyên**, không chỉ toàn tổ chức.

### 4.2. Coverage đáp ứng chính sách khác “đã bật MFA”

| Chỉ số | Ý nghĩa |
| --- | --- |
| **Registered coverage** | Bao nhiêu tài khoản có ít nhất một credential MFA active. |
| **Policy-compliant coverage** | Bao nhiêu tài khoản có phương thức **được phép** cho phạm vi chính sách cần đo. |
| **Phishing-resistant coverage** | Bao nhiêu tài khoản có authenticator WebAuthn/FIDO2 hoặc phương thức tương đương phù hợp. |
| **Enforced coverage** | Bao nhiêu đường truy cập/tài khoản **thực sự bị cưỡng chế** dùng phương thức bắt buộc. |
| **Backup readiness** | Bao nhiêu tài khoản có một phương án dự phòng/khôi phục đạt chính sách. |

**Đã đăng ký nhưng không bị cưỡng chế** vẫn có thể là tình trạng dễ bị tấn công. Người dùng có passkey nhưng API cũ cho đăng nhập bằng mật khẩu sẽ không được bảo vệ tương xứng ở đường API đó.

### 4.3. Phễu đăng ký

```mermaid
flowchart TD
    A["Tài khoản thuộc phạm vi yêu cầu MFA"] --> B["Bắt đầu enrollment transaction"]
    B --> C["Provision/khởi tạo authenticator"]
    C --> D["Nộp bằng chứng sở hữu"]
    D --> E{"Verifier chấp nhận?"}
    E -->|Có| F["Credential được active"]
    E -->|Không| G["Thất bại / retry / hết hạn"]
    F --> H["Có phương thức dự phòng theo policy"]
```

Những chỉ số nên có:

- **Enrollment started:** số transaction hợp lệ được khởi tạo.
- **Enrollment activation rate:** số transaction kích hoạt credential thành công chia tổng transaction khởi tạo trong **cùng cohort**, kèm trạng thái chưa hoàn tất.
- **Method-specific completion:** tỷ lệ thành công theo TOTP, WebAuthn/passkey, security key, push; phân biệt enrollment lỗi ở bước nào.
- **Time to activate:** từ thời điểm bắt đầu đến khi credential active, đo p50/p95/p99 và phân phối theo phương thức.
- **Enrollment error rate:** lỗi provisioning, sai challenge, timeout, credential không tương thích, user cancel, lỗi hệ thống.
- **Duplicate/multi-credential distribution:** số lượng tài khoản có 0, 1, 2 hoặc nhiều authenticator phù hợp, thay vì chỉ báo trung bình.
- **Backup readiness:** có phương thức dự phòng hợp lệ, quy trình recovery và thông tin liên hệ đã được kiểm tra thích hợp.

**Không đánh giá chỉ bằng số credential mới tạo.** Một tài khoản có thể đăng ký ba phương thức trong khi 100 tài khoản khác vẫn không có MFA.

## 5. Chỉ số xác thực thành công: đếm ở đúng ranh giới

Một luồng MFA có thể được chia thành:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant RP as Ứng dụng / RP
    participant I as IdP / Authentication Service
    participant V as MFA Verifier
    U->>RP: Yêu cầu đăng nhập
    RP->>I: Bắt đầu authentication transaction
    I->>V: Tạo challenge MFA
    V-->>U: Yêu cầu bằng chứng
    U->>V: Nộp OTP / assertion / approval
    V->>V: Kiểm proof + challenge + replay + policy
    V-->>I: Accepted / Rejected / Error
    I->>I: Kiểm đủ các yếu tố và assurance
    I-->>RP: Kết quả liên kết đáng tin cậy
    RP->>RP: Xác minh assertion và authorization
    RP-->>U: Tạo phiên hoặc từ chối
```

### Ba tỷ lệ có mẫu số khác nhau

**1. Tỷ lệ chấp nhận challenge**

\[
\text{Challenge acceptance rate} =
\frac{\text{Challenge kết thúc ở trạng thái accepted/verified}}
{\text{Challenge đã kết thúc trong phạm vi đo}} \times 100\%
\]

Cần công bố mẫu số bao gồm `REJECTED`, `EXPIRED`, `CANCELLED` và lỗi hệ thống hay không. Nếu muốn **tỷ lệ chấp nhận khi verifier thực sự nhận proof**, hãy dùng một tên khác và ghi rõ chỉ tính challenge có bằng chứng được gửi.

**2. Tỷ lệ hoàn tất MFA của giao dịch xác thực**

\[
\text{MFA transaction completion rate} =
\frac{\text{Authentication transactions đạt đủ MFA policy}}
{\text{Authentication transactions cần MFA đã bắt đầu}} \times 100\%
\]

Đây là chỉ số thường hữu ích hơn cho trải nghiệm người dùng. Nhưng phải phân biệt **đủ MFA** với **tài khoản có đủ quyền truy cập**; một giao dịch có thể MFA đạt nhưng RP từ chối do thiếu authorization.

**3. Tỷ lệ phiên ứng dụng được cấp sau MFA**

\[
\text{Session establishment rate} =
\frac{\text{Giao dịch đủ MFA và tạo phiên RP thành công}}
{\text{Giao dịch đăng nhập RP có yêu cầu MFA}} \times 100\%
\]

Nếu IdP hoàn tất MFA nhưng callback OIDC hoặc kiểm audience ở RP thất bại, challenge rate có thể cao nhưng session establishment rate thấp. So sánh theo **transaction/correlation ID** sẽ chỉ ra lỗi tích hợp thay vì kết luận authenticator hỏng.

### Định nghĩa trạng thái kết thúc

| Trạng thái | Ý nghĩa | Nhóm báo cáo |
| --- | --- | --- |
| **VERIFIED/ACCEPTED** | Proof hợp lệ, challenge được tiêu thụ đúng một lần. | Thành công ở mức challenge. |
| **MFA_COMPLETED** | Mọi yêu cầu MFA của authentication transaction đã đạt. | Thành công ở mức transaction. |
| **REJECTED** | Proof hoặc policy không được chấp nhận. | Thất bại xác minh/chính sách. |
| **DENIED_BY_USER** | Người dùng từ chối yêu cầu push hoặc tương đương. | Có thể là bảo vệ thành công; cần theo dõi riêng. |
| **EXPIRED** | Challenge/giao dịch hết hạn. | Phân biệt lỗi trải nghiệm, push delay và abuse. |
| **CANCELLED/ABANDONED** | Người dùng/ngữ cảnh hủy hoặc bỏ dở. | Không mặc định là lỗi verifier. |
| **SYSTEM_ERROR** | Verifier, IdP, dependency hoặc dữ liệu bị lỗi. | Độ tin cậy hệ thống. |
| **POLICY_BLOCKED** | Thiếu assurance, sai phương thức hoặc bị chống lạm dụng chặn. | Có thể là hệ thống thực thi bảo mật đúng. |

**Không coi “từ chối một đăng nhập trái phép” là thất bại về bảo mật.** Chỉ số chất lượng cần tách trải nghiệm người dùng hợp lệ khỏi khả năng **phát hiện/chặn tấn công**.

## 6. Phân loại thất bại để không xử lý sai nguyên nhân

| Nhóm nguyên nhân | Ví dụ | Hành động điều tra |
| --- | --- | --- |
| **Sai bằng chứng** | Sai TOTP/HOTP, WebAuthn assertion không hợp lệ. | Kiểm rate limit, drift/counter, luồng UI và dấu hiệu đoán mã. |
| **Thời hạn/replay** | Challenge hết hạn, mã đã dùng, phản hồi đến muộn. | Kiểm TTL, hàng đợi, đồng hồ verifier, concurrency và trạng thái credential. |
| **Không có quyền hoặc sai policy** | IdP trả phương thức yếu, `acr` không đạt, credential revoked. | Kiểm cấu hình IdP–RP và enforcement; không tự hạ mức. |
| **Từ chối có chủ đích** | Người dùng bấm “Không phải tôi”, push không được nhận diện. | Xác định có đăng nhập bất thường hoặc push bombing. |
| **Lỗi thiết bị/khả năng tiếp cận** | Thiết bị hỏng, không có NFC, lỗi khóa màn hình, UX không rõ. | Hỗ trợ authenticator được phép khác; không tự bỏ MFA. |
| **Lỗi kênh** | SMS/email trễ, push không đến, timeout nhà cung cấp. | Đo delivery/latency theo channel, thiết kế retry giới hạn. |
| **Lỗi hệ thống** | Verifier 5xx, khóa dữ liệu lỗi, IdP callback sai, timeouts. | Theo dõi availability, dependencies, phát hiện fail-open. |
| **Lạm dụng** | Dò OTP, tạo push hàng loạt, yêu cầu recovery bất thường. | Điều tra theo account/credential/context và bảo vệ nạn nhân. |

### Những điều dễ gây hiểu sai

- **Nhiều TOTP sai** không tự chứng minh đang bị brute force: có thể thiết bị lệch giờ, người dùng nhập mã cũ hoặc một kẻ đang dò mã. Cần ngữ cảnh và mẫu hành vi.
- **Push bị Deny** có thể là **người dùng ngăn chiếm đoạt**, không phải trải nghiệm xấu.
- **WebAuthn fail** có thể do origin/RP ID không đúng; không sửa lỗi bằng cách bỏ kiểm tra bảo mật.
- **Tỷ lệ login tăng đột ngột** sau một thay đổi cấu hình cần kiểm tra có đường nào bị **bỏ MFA** hay không.
- **Không có log từ verifier** không có nghĩa không có truy cập trái phép; có thể nguồn telemetry bị mất hoặc đường đăng nhập đi vòng.

Vì vậy dashboard nên hiển thị **tổng số, tỷ lệ, mẫu số, loại lỗi và thay đổi theo thời gian**, không chỉ một đường phần trăm duy nhất.

## 7. Chỉ số chống lạm dụng và chất lượng thực thi chính sách

Chỉ số bảo mật cần phản ánh cả các yêu cầu bị chặn **trước khi cấp phiên**.

| Chỉ số | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| **Invalid proof rate** | Số proof không hợp lệ / tổng proof được nộp. | Tăng đột ngột theo account, method hoặc nguồn. |
| **Replay/duplicate attempts** | Mã/challenge đã tiêu thụ được nộp lại. | Tăng bất thường, nhất là đồng thời nhiều node. |
| **Push requests per account/window** | Số challenge push cho một tài khoản trong khoảng thời gian. | Có mẫu push fatigue hoặc quấy rối. |
| **User-reported suspicious prompts** | Số lần người dùng báo “Không phải tôi”. | Có nhiều báo cáo gắn với cùng account/nguồn. |
| **Rate-limit activations** | Số lần verifier chặn do vượt ngưỡng. | Vừa tăng lạm dụng vừa có thể tăng false positive. |
| **Policy downgrade attempts** | Yêu cầu dùng OTP hoặc fallback yếu khi tài nguyên cần phishing-resistant MFA. | Có đường đi vòng hoặc lỗi cấu hình IdP–RP. |
| **MFA bypass exposure** | Đường cấp phiên/tài nguyên không cưỡng chế policy dự kiến. | Bất kỳ đường đặc quyền nào thiếu bảo vệ cần được xử lý ưu tiên. |
| **Credential changes during suspicious sessions** | Thêm/xóa yếu tố sau đăng nhập hoặc recovery bất thường. | Có dấu hiệu tài khoản bị chiếm/duy trì truy cập. |
| **Authentication context mismatch** | `acr`/`amr`/`auth_time` không đạt yêu cầu RP. | IdP/RP có khả năng cấu hình sai hoặc bị downgrade. |

**Tỷ lệ bị chặn tăng không nhất thiết hệ thống kém hơn.** Nếu trước đây đường truy cập yếu không được kiểm soát và nay được chặn đúng, chỉ số `POLICY_BLOCKED` có thể tăng cùng lúc bảo mật được cải thiện. Cần phân tích nguyên nhân, không tối ưu để giảm số lần chặn bằng mọi giá.

## 8. Chỉ số khôi phục MFA: đo cả tính khả dụng lẫn gian lận

Recovery là một luồng **có mức rủi ro khác đăng nhập**. Một hồ sơ recovery cần được theo dõi từ lúc khởi tạo đến khi hoàn tất, bị từ chối hoặc còn chờ.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROOF_VERIFIED: Đủ bằng chứng khôi phục
    REQUESTED --> REJECTED: Không đủ bằng chứng / abuse
    PROOF_VERIFIED --> WAITING: Theo hold/notification policy
    PROOF_VERIFIED --> READY: Chính sách không yêu cầu hold
    WAITING --> DISPUTED: Chủ tài khoản báo bất thường
    WAITING --> READY: Hết hold và còn đủ điều kiện
    DISPUTED --> CANCELLED: Xác minh gian lận
    DISPUTED --> PROOF_VERIFIED: Giải quyết tranh chấp hợp lệ
    READY --> COMPLETED: Kích hoạt credential đúng quyền
    READY --> REJECTED: Kiểm cuối không đạt
    REQUESTED --> EXPIRED: Hết hạn
    WAITING --> EXPIRED: Hết hạn
    COMPLETED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

Các trạng thái là **mô hình tham khảo**. Thực tế có thể khác, nhưng phải phân biệt hồ sơ đang chờ, đã hoàn tất và bị ngăn chặn.

### Những chỉ số cần có

- **Recovery started:** số hồ sơ khôi phục được khởi tạo hợp lệ, không đếm mỗi lần gửi email.
- **Proof verification pass rate:** số hồ sơ đạt yêu cầu xác minh danh tính/quyền khôi phục trên số hồ sơ đã đi qua bước kiểm.
- **Recovery completion rate:** số hồ sơ hoàn tất đủ điều kiện trên tổng cohort khởi tạo, **tách pending** và thời hạn quan sát.
- **Median/p95 time to recovery:** khoảng thời gian từ khởi tạo đến khi credential mới active; phân biệt **hold theo policy**, thời gian xử lý thủ công và chậm trễ lỗi hệ thống.
- **Recovery abandonment/expiry:** số hồ sơ bỏ dở, hết hạn; có thể phản ánh trải nghiệm khó hoặc tấn công bị chặn.
- **Unauthorized/suspicious recovery reports:** số yêu cầu bị người dùng phản đối hoặc được điều tra; **không đồng nghĩa tất cả là tấn công đã xác nhận**.
- **Confirmed fraudulent recovery attempts:** số hồ sơ được điều tra và có bằng chứng gian lận theo tiêu chuẩn phân loại.
- **Unauthorized credential activations:** số sự kiện xác nhận credential được kích hoạt trái phép; đây là chỉ số sự cố nghiêm trọng, cần điều tra dù số lượng thấp.
- **Recovery-related account takeover:** số vụ chiếm tài khoản được xác nhận có đường vào qua quy trình recovery.
- **Time to detect/contain/restore:** thời gian phát hiện, chặn, khôi phục quyền truy cập hợp pháp sau sự cố.

### Không chỉ hỏi “bao nhiêu phần trăm phục hồi thành công?”

Giả sử 100 hồ sơ recovery, 95 được hoàn tất ngay bằng cách gửi mã qua email đang bị chiếm. **95% completion** có vẻ tốt về trải nghiệm nhưng có thể là một thảm họa bảo mật.

Ngược lại, từ chối một hồ sơ do kẻ mạo danh tạo là **kết quả bảo vệ thành công**. Vì vậy luôn đi kèm completion rate với **độ mạnh của recovery proof, fraud signals, thời gian hỗ trợ và các trường hợp người dùng hợp lệ bị chặn**.

### Các tín hiệu recovery phải quan sát chung

- Yêu cầu thêm credential mới sau khi đổi contact email/số điện thoại.
- Mất toàn bộ yếu tố nhưng đòi cấp quyền quản trị ngay.
- Helpdesk thao tác vượt quy trình, duyệt hồ sơ không có bằng chứng thích hợp.
- Nhiều yêu cầu recovery từ cùng tài khoản hoặc nhiều tài khoản trong thời gian ngắn.
- Chủ tài khoản chọn “Không phải tôi” nhưng hệ thống vẫn kích hoạt authenticator.
- Thu hồi yếu tố cũ nhưng session/token đáng ngờ vẫn hoạt động.

**Đăng ký authenticator mới thông qua recovery phải được xem là một sự kiện bảo mật có vòng đời riêng**, không tự gộp vào “enrollment thành công” mà không lưu nguồn gốc và chính sách.

## 9. Tỷ lệ cần được phân tầng theo phương thức, chính sách và rủi ro

Không trộn mọi phương thức MFA vào một đường dữ liệu nếu trải nghiệm và bảo đảm khác nhau.

| Chiều phân tích | Giá trị điển hình | Ý nghĩa |
| --- | --- | --- |
| **Method family** | TOTP, HOTP, push, WebAuthn/passkey, security key. | Xác định lỗi liên quan phương thức. |
| **Assurance/policy** | MFA cơ sở, phishing-resistant bắt buộc, step-up đặc quyền. | Đo đúng tiêu chuẩn của tài nguyên. |
| **Client/application** | Website A, ứng dụng B, API, SSO client. | Phát hiện đường đi vòng hoặc lỗi tích hợp. |
| **Authentication stage** | Enrollment, challenge, verifier, federation callback, session. | Phân biệt hỏng MFA với hỏng RP. |
| **Risk group** | Tài khoản phổ thông, có quyền nhạy cảm, đặc quyền. | Ưu tiên xử lý theo thiệt hại tiềm tàng. |
| **Authenticator state** | Active, revoked, pending, lost, backup-eligible. | Không đếm credential sai trạng thái. |
| **Client environment** | Trình duyệt, hệ điều hành, thiết bị được quản lý/không quản lý. | Phát hiện vấn đề tương thích. |
| **Event time/cohort** | Giờ/ngày/tuần, thời điểm bắt đầu transaction. | Phân biệt xu hướng với tác động rollout. |

Cần đủ dữ liệu để **so sánh tỷ lệ** nhưng không lạm dụng việc thu thập thông tin cá nhân. Dữ liệu về khuyết tật, sinh trắc, vị trí chính xác hoặc nội dung giao dịch không nên được thu chỉ để phân tích MFA nếu không thật sự cần và không có cơ sở phù hợp.

### Các bẫy khi so sánh

- **Simpson's paradox:** tỷ lệ thành công chung có thể tăng dù từng nhóm rủi ro cao giảm, nếu lượng traffic chuyển sang nhóm dễ hơn.
- **Mẫu số quá nhỏ:** 1 lỗi trên 2 login là 50% nhưng chưa đủ chứng minh hệ thống suy giảm. Hiển thị số lượng và độ bất định tương ứng.
- **Tài khoản có nhiều login hơn:** đếm theo transaction có thể bị một số người dùng hoạt động nhiều chi phối; nên bổ sung chỉ số **tỷ lệ người dùng bị ảnh hưởng**.
- **Thay đổi policy:** bật FIDO2 bắt buộc có thể tạm làm completion thấp hơn vì nhiều tài khoản chưa enroll; cần báo rõ mốc thay đổi.
- **Mất telemetry:** nguồn IdP hoặc RP thiếu log có thể làm tỷ lệ “đẹp” giả tạo.

Đối với các nhóm tài khoản đặc quyền ít hoạt động, ngoài tỷ lệ nên quan sát **số sự kiện nghiêm trọng tuyệt đối** và mức bao phủ đường truy cập.

## 10. Thiết kế sự kiện và thu thập dữ liệu đáng tin cậy

Một pipeline phân tích nên kết nối **enrollment service, MFA verifier, IdP, RP và recovery service** bằng các định danh giao dịch được quản lý đúng quyền.

```mermaid
flowchart LR
    E["Enrollment service"] --> L["Security event pipeline"]
    V["MFA verifier"] --> L
    I["IdP / Authentication service"] --> L
    R["RP / Application"] --> L
    C["Recovery service"] --> L
    L --> D["Kiểm schema, deduplicate,<br/>gắn correlation, loại secrets"]
    D --> M["Metric definitions / aggregation"]
    M --> S["Dashboard & SLO"]
    M --> A["Cảnh báo / điều tra"]
```

### Các loại event tham khảo

| Event name | Phát khi nào? | Đơn vị liên kết |
| --- | --- | --- |
| `mfa.enrollment.started` | Bắt đầu enrollment transaction hợp lệ. | Enrollment ID và account reference. |
| `mfa.enrollment.activated` | Credential mới được verify và active. | Enrollment ID, credential ID. |
| `mfa.challenge.issued` | Verifier tạo challenge. | Challenge ID, authentication transaction. |
| `mfa.proof.rejected` | Một proof bị từ chối. | Attempt ID, challenge/credential. |
| `mfa.challenge.verified` | Proof được chấp nhận và challenge tiêu thụ. | Challenge ID, credential. |
| `auth.transaction.completed` | Giao dịch xác thực đã đáp ứng policy. | Authentication transaction. |
| `auth.session.established` | RP tạo hoặc nâng mức phiên. | RP session reference. |
| `mfa.recovery.requested` | Hồ sơ recovery được khởi tạo. | Recovery case ID. |
| `mfa.recovery.disputed` | Có báo cáo nghi vấn/“Không phải tôi”. | Recovery case ID. |
| `mfa.recovery.completed` | Recovery hoàn tất, credential mới active. | Recovery case ID và credential. |
| `mfa.policy.blocked` | Một đường truy cập bị chặn do thiếu assurance. | Authentication transaction/policy. |

Tên event chỉ là **quy ước thiết kế minh họa**, không phải thuật ngữ bắt buộc của một giao thức.

### Schema event tối thiểu

```text
SecurityEvent:
  event_id             # ID duy nhất để deduplicate
  event_type           # tên event theo từ điển chung
  occurred_at          # thời điểm phát sinh ở nguồn tin cậy
  observed_at          # thời điểm hệ thống telemetry nhận
  source_service       # IdP / verifier / RP / recovery
  account_ref          # ID nội bộ hoặc mã giả danh phù hợp
  transaction_ref      # định danh giao dịch, không chứa bí mật
  challenge_ref        # khi liên quan; không phải raw challenge
  credential_ref       # khi liên quan; không chứa key/seed
  method_family        # WebAuthn / TOTP / push / ...
  policy_id            # chính sách áp dụng
  result               # accepted / denied / expired / error / ...
  reason_class         # nhóm nguyên nhân có kiểm soát
  event_version        # phiên bản schema
  duration_ms          # khi nguồn có thể tính đáng tin cậy

KHÔNG ghi: mật khẩu, OTP, seed, private key, cookie,
refresh/access token, recovery code, raw biometric.
```

**Các ID tham chiếu không tự động vô hại.** Chúng có thể liên kết các hoạt động của một người dùng. Cần kiểm soát truy cập, giữ dữ liệu tối thiểu, pseudonymization khi phù hợp và chính sách lưu/xóa.

### Quy tắc chất lượng telemetry

1. Event `verified` chỉ được phát **sau khi verifier commit trạng thái thành công**, không ngay khi thấy mã khớp trước cập nhật chống replay.
2. Event `session.established` phải xuất phát từ RP/nguồn cấp phiên, không suy ra từ `challenge.verified`.
3. Event `enrollment.activated` chỉ được phát sau khi credential **active**, không phải lúc QR được hiển thị.
4. Dùng `event_id` để **deduplicate** khi pipeline gửi lại event.
5. Dùng `transaction_ref` để nối các bước nhưng **không gộp các request khác nhau** cùng tài khoản thành một.
6. Phân biệt **event time** và **ingestion time** để xử lý sự kiện đến muộn/ngoài thứ tự.
7. Gắn **schema version** khi định nghĩa event thay đổi; tránh làm đứt chuỗi dữ liệu mà không thông báo.
8. Giám sát **số lượng/độ trễ event theo nguồn**; dashboard phải báo rõ khi một nguồn không còn gửi telemetry.

## 11. Ví dụ lập báo cáo tháng với dữ liệu giả định

Giả sử một tổ chức có số liệu **minh họa**, không đại diện cho mức chuẩn ngành:

### Snapshot tài khoản cuối kỳ

| Chỉ số | Số liệu | Diễn giải |
| --- | ---: | --- |
| Tài khoản active thuộc diện bắt buộc MFA | 1.000 | Mẫu số coverage. |
| Tài khoản có ≥1 authenticator active phù hợp policy | 820 | **82% coverage**. |
| Trong 820 tài khoản trên, có phương thức dự phòng đủ điều kiện | 620 | **75,6% backup readiness trong nhóm đã enroll**. |
| Tài khoản chưa có authenticator đạt chính sách | 180 | Cần phân tích enrollment, ngoại lệ và đường bị chặn. |

### Giao dịch enrollment bắt đầu trong kỳ

| Trạng thái đến thời điểm chốt báo cáo | Số lượng |
| --- | ---: |
| Đã active credential | 240 |
| Kết thúc không thành công / hủy / hết hạn | 40 |
| Còn pending | 20 |
| **Tổng khởi tạo** | **300** |

- Tỷ lệ hoàn tất **tính trên toàn cohort ở thời điểm chốt**: `240/300 = 80%`.
- Tỷ lệ hoàn tất **trong các transaction đã kết thúc**: `240/280 ≈ 85,7%`.
- Hai tỷ lệ **không thay thế nhau**. Nếu 20 transaction pending vừa mới được tạo, phải theo dõi đến khi kết thúc để đánh giá conversion cuối cùng.

### 2.000 authentication transactions có yêu cầu MFA

| Kết quả cuối | Số lượng | Tỷ lệ trên tổng khởi tạo |
| --- | ---: | ---: |
| Đạt MFA policy | 1.720 | 86% |
| Bị từ chối do proof/policy | 120 | 6% |
| Người dùng hủy/bỏ dở | 80 | 4% |
| Hết hạn | 50 | 2,5% |
| Lỗi hệ thống | 30 | 1,5% |
| **Tổng** | **2.000** | **100%** |

**86% chỉ là completion rate ở mức authentication transaction.** Nó **không phải** tỷ lệ đăng nhập của người dùng hợp lệ và không cho biết 120 giao dịch bị từ chối có bao nhiêu là tấn công bị chặn. Muốn biết bao nhiêu phiên được cấp, cần **số liệu RP session establishment** riêng.

### 80 hồ sơ recovery tạo trong kỳ

| Kết quả | Số lượng |
| --- | ---: |
| Hoàn tất sau khi đạt chính sách | 50 |
| Từ chối do thiếu bằng chứng hoặc bất thường | 10 |
| Người dùng/chính sách hủy hoặc hết hạn | 10 |
| Còn xử lý | 10 |
| **Tổng** | **80** |

Tỷ lệ hoàn tất theo cohort tại thời điểm chốt là `50/80 = 62,5%`. Nhưng điều cần bổ sung là **10 hồ sơ bị từ chối/hủy có bao nhiêu gian lận xác nhận**, chủ tài khoản hợp lệ có bị từ chối oan không, thời gian xử lý và có sự kiện kích hoạt credential trái phép nào không.

**Một báo cáo vận hành có giá trị phải kết hợp tỷ lệ với diễn giải, phạm vi quan sát, nguồn dữ liệu và mức độ tin cậy.**

## 12. Đặt ngưỡng cảnh báo và SLO đúng mục tiêu

**Service Level Objective (SLO)** là mục tiêu vận hành được tổ chức lựa chọn, không phải một con số chuẩn áp dụng cho mọi MFA.

Nên tách ít nhất ba loại:

- **Availability/reliability SLO:** tỷ lệ verifier/IdP xử lý đúng yêu cầu hợp lệ, lỗi hệ thống và độ trễ.
- **Security control SLO:** chính sách bắt buộc luôn được thực thi tại đường cấp quyền quan trọng.
- **Recovery/support SLO:** yêu cầu hợp pháp được giải quyết với thời gian và mức kiểm tra chấp nhận được, không đổi an toàn lấy tốc độ.

### Bảng cảnh báo gợi ý

| Tín hiệu | Cách kích hoạt đáng cân nhắc | Phản ứng đầu tiên |
| --- | --- | --- |
| **Verifier errors tăng** | Tỷ lệ lỗi `SYSTEM_ERROR` tăng so với baseline trong nhiều cửa sổ đo, đủ sample. | Kiểm dịch vụ, upstream, clock/state store; bảo đảm không fail-open. |
| **TOTP invalid tăng** | Tập trung vào một nhóm hoặc sau rollout. | Tách lệch giờ/UX khỏi brute force, kiểm rate limiting. |
| **Push deny/prompt tăng** | Nhiều challenge không do người dùng chủ động khởi tạo. | Điều tra push fatigue/credential đầu tiên bị lộ; hạn chế spam. |
| **Phishing-resistant coverage giảm** | Tài khoản đặc quyền mất phương thức được phép hoặc policy thay đổi. | Kiểm enrollment, revoke, thay thiết bị và đường fallback. |
| **Policy-blocked giảm bất thường** | Có thay đổi config hoặc traffic chuyển đường. | Kiểm có phải guardrail bị tắt, không coi đây mặc định là tin tốt. |
| **Recovery tranh chấp tăng** | Số `DISPUTED`/“Không phải tôi” tăng so với baseline. | Giữ yêu cầu liên quan, xác minh và điều tra. |
| **Unauthorized activation** | Có bằng chứng credential mới được gắn trái phép. | Kích hoạt ứng phó sự cố ưu tiên cao. |
| **Telemetry mất nguồn** | Không nhận event IdP/verifier trong khi RP vẫn có login. | Điều tra mất log hoặc đường xác thực đi vòng. |

**Không đặt ngưỡng bằng trực giác mà không xem lưu lượng.** Với hệ thống nhỏ, một sự kiện có thể đáng điều tra; với hệ thống lớn, cần kết hợp baseline, tốc độ tăng, loại tài khoản, giá trị tài nguyên và các dấu hiệu độc lập. Những ngưỡng cụ thể phải được kiểm chứng qua dữ liệu tổ chức và mô hình đe dọa.

## 13. Từ chỉ số sang quy trình ứng phó sự cố

Chỉ số là **tín hiệu**, không tự là kết luận pháp chứng. Khi có bất thường, hãy đặt câu hỏi: *đây là lỗi trải nghiệm, lỗi hệ thống, thay đổi chính sách hay một cuộc tấn công đang diễn ra?*

### Runbook A — Tỷ lệ xác thực thành công giảm sau thay đổi

1. Xác nhận **nguồn dữ liệu còn đầy đủ**, không phải dashboard mất event.
2. So sánh trước/sau theo `method`, `client`, `policy`, thiết bị và thời điểm rollout.
3. Tách `REJECTED`, `EXPIRED`, `SYSTEM_ERROR` và `POLICY_BLOCKED`.
4. Kiểm thay đổi WebAuthn RP ID/origin, IdP configuration, TOTP clock drift, push provider hoặc callback RP.
5. Kiểm **các đường bảo vệ bắt buộc không bị bỏ qua** trong quá trình khắc phục.
6. Khôi phục dịch vụ hoặc rollback có kiểm soát mà **không tự hạ assurance** của tài khoản rủi ro cao.
7. Ghi ảnh hưởng tới người dùng, nguyên nhân và hành động phòng ngừa.

### Runbook B — Có dấu hiệu push bombing/credential stuffing

1. Xác định chuỗi request theo account, credential, thời điểm và nguồn ở mức cần thiết.
2. Phân biệt người dùng đang đăng nhập thật với yêu cầu bất ngờ; đối chiếu báo cáo “Không phải tôi”.
3. Áp rate limit và cơ chế chống spam, tránh gây khóa oan hàng loạt.
4. Kiểm có dấu hiệu mật khẩu/yếu tố đầu tiên bị lộ hay không; xem xét thu hồi phiên đáng ngờ.
5. Hướng dẫn người dùng **không phê duyệt prompt không do mình tạo**, không tiết lộ mã cho người gọi tự xưng hỗ trợ.
6. Đánh giá chuyển nhóm nhạy cảm sang **phishing-resistant MFA**.
7. Theo dõi liệu số challenge bất thường giảm mà login hợp lệ vẫn hoạt động.

### Runbook C — Nghi recovery hoặc thêm authenticator trái phép

1. Xác định **recovery case ID**, account, credential được thêm, trạng thái và thời điểm.
2. Tạm giữ/cancel các yêu cầu còn pending khi có căn cứ; ngăn activation trái phép.
3. Xác minh báo cáo từ **kênh đáng tin cậy**, không tin contact mới do kẻ yêu cầu nhập.
4. Kiểm lịch sử thêm/xóa credential, thay contact, helpdesk approvals, phiên và token còn sống.
5. **Thu hồi credential/session nghi bị chiếm** theo chính sách, bảo vệ tài khoản trước khi cấp lại.
6. Khôi phục quyền cho chủ tài khoản qua quy trình identity verification/recovery phù hợp.
7. Lưu bằng chứng, thông báo cần thiết, phân loại mức độ sự cố và đánh giá nguyên nhân gốc.

### Runbook D — Lỗi hạ tầng làm MFA không khả dụng

1. Khoanh vùng IdP/verifier/state store/push gateway, kiểm tính toàn vẹn của trạng thái challenge.
2. Nếu không thể kiểm proof hoặc replay, **không fail-open** cho tài nguyên rủi ro cao.
3. Dùng phương thức dự phòng **đã phê duyệt** có bảo đảm tương xứng, không mặc định chuyển sang SMS/email.
4. Bảo đảm trạng thái HOTP/TOTP/WebAuthn không bị rollback sau failover.
5. Khôi phục dịch vụ, kiểm lại token/session đã phát hành trong thời gian sự cố.
6. Ghi post-incident review, SLO impact và bài kiểm thử phòng ngừa.

## 14. Đánh giá an ninh không được bỏ qua yếu tố con người

Chỉ số kỹ thuật có thể không phản ánh đầy đủ trải nghiệm:

- Người dùng không có smartphone phù hợp vẫn cần **authenticator thay thế** như khóa bảo mật được tổ chức hỗ trợ.
- Sinh trắc học cục bộ là một lựa chọn UX, không nên là con đường duy nhất nếu người dùng không thể sử dụng.
- Một số thiết bị cũ hoặc trình duyệt có tương thích WebAuthn khác nhau; theo dõi lỗi **theo environment** thay vì suy diễn người dùng “không biết thao tác”.
- Recovery bị kéo dài do quy trình hỗ trợ có thể làm nhân viên mất khả năng làm việc; cần giám sát **thời gian giải quyết và tỷ lệ khóa oan**.
- Các chiến dịch bắt buộc MFA có thể khiến người dùng có xu hướng nhấn Approve theo thói quen; nên đo **prompt frequency** và cảnh báo fatigue.

Có thể thu thập phản hồi người dùng qua các kênh hỗ trợ mà không cần lưu dữ liệu nhạy cảm không liên quan. **Không tối ưu trải nghiệm bằng cách loại bỏ các bước bảo vệ bắt buộc**.

## 15. Ma trận kiểm thử chỉ số và telemetry

| Tình huống thử | Kỳ vọng |
| --- | --- |
| Một tài khoản đăng ký ba authenticator | Coverage tài khoản chỉ tăng tối đa **một**. |
| Credential pending chưa được chứng minh sở hữu | Không được tính active enrollment. |
| Credential revoked nhưng còn trong registry | Không được tính coverage đạt chính sách. |
| Quản trị viên chỉ có TOTP trong chính sách yêu cầu FIDO2 | Không được tính policy-compliant coverage. |
| Người dùng mở QR rồi bỏ dở | Có enrollment started, không có activated. |
| Một enrollment request được retry qua mạng | Không đếm thành hai lần khởi tạo hợp lệ nếu cùng transaction. |
| Một challenge có ba proof attempts, lần cuối hợp lệ | Ba attempts, một challenge accepted, một transaction theo kết quả thực. |
| Challenge accepted nhưng callback RP lỗi | Không được suy ra session established. |
| RP tạo session nhưng không có event MFA khi policy yêu cầu | Phát hiện telemetry gap/bypass, không tự gọi là xác thực đạt. |
| OTP đúng nhưng challenge đã hết hạn | Không đếm accepted; ghi trạng thái/nhóm lý do phù hợp. |
| Push gateway trả delivered nhưng người dùng chưa approve | Không ghi verified/accepted. |
| WebAuthn assertion sai origin/RP ID | Bị từ chối; không bỏ kiểm origin để tăng success. |
| Mã TOTP bị nộp lại sau khi đã tiêu thụ | Ghi replay/duplicate phù hợp, không tính thêm một thành công. |
| Hai verifier cùng xử lý một challenge | Tối đa một event verified sau commit. |
| Một transaction bị hủy bởi người dùng | Phân loại cancel, không tự gộp system failure. |
| User bấm “Không phải tôi” trên push | Ghi deny/suspicious prompt, không coi mặc định UX failure. |
| IdP yêu cầu phishing-resistant nhưng RP nhận kết quả yếu | Ghi policy blocked, không tạo session đặc quyền. |
| Bật legacy API bypass policy | Được phát hiện bởi kiểm thử enforcement và đối chiếu RP–IdP. |
| Recovery case còn pending cuối tháng | Hiện pending; không mặc định thành công hoặc thất bại cuối cùng. |
| Recovery bị từ chối do nghi mạo danh | Có trạng thái rejected và phân loại điều tra, không tự gọi là lỗi hệ thống. |
| Recovery hoàn tất nhưng credential chưa active | Không ghi recovery completed. |
| Có credential được thêm trái phép | Cảnh báo sự cố, lưu được correlation để điều tra. |
| Event pipeline gửi lặp event verified | Tổng hợp loại trùng bằng event ID/transaction. |
| Sự kiện đến trễ sau thời điểm chốt | Dashboard điều chỉnh/đánh dấu late data theo quy tắc đã công bố. |
| Một nguồn verifier ngừng gửi log | Cảnh báo thiếu telemetry, không kết luận không có attack. |
| Metric được thay định nghĩa | Có version/changelog, không so sánh trực tiếp hai định nghĩa khác nhau. |

Các bài thử cần thực hiện bằng **tài khoản và môi trường được cấp quyền**, không gửi OTP thật của người khác hoặc tạo push spam lên tài khoản sản xuất ngoài phạm vi cho phép.

## 16. Checklist xây dashboard MFA phục vụ ứng phó sự cố

- [ ] Mỗi chỉ số có **tên, đơn vị, tử số, mẫu số, cửa sổ thời gian và owner**.
- [ ] Phân biệt account, credential, enrollment transaction, authentication transaction, challenge, attempt, session và recovery case.
- [ ] Coverage tính theo **tài khoản active có authenticator được policy cho phép**, không đếm thiết bị thay tài khoản.
- [ ] Có tỷ lệ **phishing-resistant và enforced coverage** cho nhóm rủi ro cao.
- [ ] Enrollment funnel tách `started`, `activated`, `failed`, `cancelled` và `pending`.
- [ ] MFA challenge acceptance khác MFA transaction completion và RP session establishment.
- [ ] Kết quả thất bại được phân loại rõ: proof sai, timeout, user deny/cancel, policy block và system error.
- [ ] Có giám sát brute force, replay, push fatigue, fallback yếu và thay đổi credential bất thường.
- [ ] Recovery đo completion **kèm xác minh danh tính, fraud, thời gian xử lý và khóa oan**.
- [ ] Có chỉ số phê duyệt/thu hồi authenticator và response khi có báo cáo “Không phải tôi”.
- [ ] Dữ liệu được phân tầng theo method, policy, ứng dụng, vai trò/rủi ro và thời gian.
- [ ] Mỗi tỷ lệ hiển thị **mẫu số/số lượng**, không chỉ phần trăm.
- [ ] Cohort pending được xử lý rõ; không so sánh cohort chưa trưởng thành với cohort đã kết thúc.
- [ ] Có event/transaction IDs để loại trùng và tương quan IdP–verifier–RP–recovery.
- [ ] Event `verified` chỉ được phát **sau commit**, không ngay khi proof trông hợp lệ.
- [ ] Theo dõi mất telemetry, event delay, clock skew, schema version và thay đổi policy.
- [ ] Log không chứa OTP, seed, private key, cookie/token, recovery code hoặc dữ liệu sinh trắc thô.
- [ ] Có phân quyền truy cập dashboard/log, thời hạn lưu và biện pháp bảo vệ dữ liệu cá nhân.
- [ ] SLO/alert được chọn từ baseline, rủi ro và lưu lượng thực, không mặc định một ngưỡng cho mọi hệ thống.
- [ ] Có runbook cho giảm success, verifier outage, push bombing và recovery gian lận.
- [ ] Không “sửa” chỉ số bằng cách tắt MFA, tăng cửa sổ OTP vô hạn hoặc bật fallback yếu.
- [ ] Có thể chứng minh **đường login/API thực sự cưỡng chế MFA** cho tài nguyên được bảo vệ.
- [ ] Đã thử dữ liệu trùng, thiếu, đến muộn, retry, nhiều instance và callback RP lỗi.
- [ ] Có báo cáo cho lãnh đạo về **rủi ro tồn đọng và hành động xử lý**, không chỉ số lượt đăng nhập.

**Kết luận:** Một dashboard MFA có giá trị phải nói được **ai đã được bảo vệ, quá trình xác thực có hoàn tất đúng chính sách, lỗi nào cản trở người dùng hợp lệ và đường nào đang bị lợi dụng**. Hãy đo đăng ký theo **tài khoản và credential active**, đo thành công theo **challenge – transaction – phiên** riêng biệt, phân loại thất bại theo **nguyên nhân bảo mật/kỹ thuật/trải nghiệm**, và đo khôi phục theo cả **khả năng lấy lại quyền truy cập lẫn nguy cơ mạo danh**. Khi số liệu có định nghĩa rõ, được tương quan giữa IdP, verifier và RP, được bảo vệ khỏi lộ bí mật và gắn với runbook, chúng trở thành công cụ vận hành và ứng phó sự cố thực chất — không chỉ là những biểu đồ đẹp.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html)
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/)
- [RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [RFC 4226 – HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226)
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html)
