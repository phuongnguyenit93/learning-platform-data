# Giới hạn quyền theo thời gian

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **đặc quyền tối thiểu (least privilege)** phải giới hạn cả **thời gian sử dụng quyền**, ngoài chủ thể, hành động và tài nguyên.
2. Phân biệt quyền thường trực, quyền được cấp đúng lúc (*just-in-time access*), phiên truy cập, thông tin xác thực ngắn hạn và quyền ủy nhiệm theo tác vụ.
3. Thiết kế cấp quyền có **thời điểm bắt đầu, thời hạn, phạm vi, điều kiện thu hồi và bằng chứng kiểm toán**.
4. Xử lý đúng quyền đã hết hạn, bị thu hồi, thay đổi trong khi đang chạy tác vụ dài hoặc khi dịch vụ xác minh quyền gặp lỗi.
5. Đánh giá kiến trúc và viết kiểm thử chứng minh rằng quyền chỉ có hiệu lực trong khoảng thời gian thực sự cần thiết.

## 1. Vì sao quyền đúng hôm nay có thể trở thành quyền thừa ngày mai?

Trong một hệ thống, người dùng hoặc dịch vụ có thể cần quyền rất rộng **trong một khoảng ngắn** để thực hiện một công việc cụ thể. Khi công việc hoàn thành, giữ nguyên quyền đó làm tăng nguy cơ bị lạm dụng hoặc bị khai thác sau này.

Ví dụ, kỹ sư vận hành được cấp quyền sửa cấu hình production trong 30 phút để xử lý sự cố. Nếu tài khoản vẫn giữ quyền quản trị sau nhiều tháng, một lần lộ mật khẩu, chiếm phiên hoặc sử dụng sai tài khoản có thể gây tác động lớn, dù nhu cầu khẩn cấp ban đầu đã kết thúc.

Tương tự, worker xử lý ảnh chỉ cần đọc **một tệp đầu vào** trong thời gian xử lý. Nếu worker giữ khóa truy cập toàn bộ kho dữ liệu không hết hạn, kẻ tấn công chiếm được worker có thể sử dụng khóa cả sau khi tác vụ kết thúc.

Nguyên tắc **giới hạn quyền theo thời gian** đặt câu hỏi:

> Ai được làm gì, trên tài sản nào, **bắt đầu từ lúc nào, trong bao lâu, khi nào phải kiểm tra lại và điều kiện nào làm quyền mất hiệu lực sớm hơn dự kiến?**

Đây là một phần trực tiếp của thiết kế an toàn: giảm bề mặt tấn công, thu hẹp phạm vi ảnh hưởng khi thông tin xác thực bị lộ, giữ mặc định không cấp quyền và tạo các ranh giới mà một thành phần bị xâm phạm không thể tự ý vượt qua.

## 2. Mô hình quyền có chiều thời gian

Một quyền truy cập có thể biểu diễn bằng cấu trúc tư duy:

```text
Quyền = (
    subject,      # Người dùng hoặc danh tính dịch vụ
    action,       # Đọc, sửa, xuất dữ liệu, quản trị...
    resource,     # Tài liệu, tenant, môi trường hoặc chức năng cụ thể
    context,      # Điều kiện đã được hệ thống xác minh
    valid_from,   # Thời điểm bắt đầu hiệu lực
    expires_at,   # Thời điểm hết hiệu lực
    revocation,   # Trạng thái thu hồi trước hạn, nếu có
    issuer        # Đối tượng được phép cấp quyền
)
```

Một quyết định truy cập tại thời điểm `t` chỉ hợp lệ nếu **đồng thời** thỏa mãn tất cả điều kiện bảo mật:

\[
\mathrm{Allow}(s,a,r,t) =
\mathrm{Authenticated}(s) \land
\mathrm{PolicyAllows}(s,a,r) \land
(t \ge t_{\mathrm{start}}) \land
(t < t_{\mathrm{expiry}}) \land
\neg\mathrm{Revoked}(s,a,r,t).
\]

Đây là **mô hình khái niệm**, không phải công thức đủ để triển khai hệ thống cấp quyền. Việc cho phép còn có thể phụ thuộc vào mục đích xử lý, danh tính workload, mức độ nhạy cảm, chính sách tenant, trạng thái đối tượng và yêu cầu xác thực bổ sung.

Hai điểm quan trọng:

- **Quyền theo thời gian là điều kiện bổ sung.** Token còn hạn không chứng minh người dùng được phép đọc mọi tài liệu; quyền vẫn phải được kiểm tra với *hành động và tài nguyên* cụ thể.
- **Hết hạn và thu hồi là hai việc khác nhau.** Quyền có thể hết hạn tự nhiên lúc 11:00, hoặc bị thu hồi ngay lúc 10:20 khi nhiệm vụ bị hủy, người dùng đổi vai trò hoặc phát hiện nghi ngờ bị lộ.

### 2.1. Những cách giới hạn quyền thường gặp

| Cơ chế | Ví dụ | Cần lưu ý |
| --- | --- | --- |
| **Quyền thường trực** (*standing privilege*) | Tài khoản luôn có quyền sửa production | Dễ bị lạm dụng trong thời gian không cần quyền |
| **Cấp quyền đúng lúc** (*just-in-time, JIT*) | Chỉ bật quyền sửa production sau phê duyệt, tự hết hạn sau 30 phút | Phải có nguồn quyết định tin cậy và thu hồi đúng hạn |
| **Phiên ngắn hạn** | Phiên quản trị được tái xác thực thường xuyên | Hết phiên không nhất thiết thu hồi mọi token đã phát hành |
| **Credential ngắn hạn** | Workload nhận token dịch vụ chỉ có hiệu lực vài phút | Token còn hạn vẫn có thể bị đánh cắp và dùng trong phạm vi được cấp |
| **Grant theo tác vụ** | Worker nhận quyền đọc đúng một tài liệu trong 2 phút | Phải cưỡng chế scope và expiry tại phía tài nguyên |
| **Quyền khẩn cấp có thời hạn** | Truy cập *break-glass* khi xảy ra sự cố | Cần ghi nhận, giám sát, hậu kiểm và thu hồi |
| **Ủy nhiệm có giới hạn** | Một dịch vụ được thay mặt người dùng thực hiện thao tác nhất định | Không để dịch vụ tự mở rộng quyền hoặc kéo dài thời hạn vô hạn |

Không phải cứ dùng token ngắn hạn là đã thực hiện JIT. Nếu tài khoản có thể tự phát hành token quản trị mới vô hạn định, **năng lực gốc vẫn là quyền thường trực**.

## 3. Đường thời gian của một đặc quyền

Thiết kế nên quản lý vòng đời quyền từ khi có nhu cầu đến khi đã hết quyền, bao gồm trường hợp thu hồi bất thường.

```mermaid
flowchart LR
    R["Yêu cầu quyền<br/>mục đích và phạm vi"]
    V["Xác minh nhu cầu<br/>và phê duyệt"]
    G["Cấp grant<br/>có hạn dùng"]
    U["Sử dụng quyền<br/>kiểm tra tại tài nguyên"]
    E["Hết hạn<br/>hoặc hoàn thành"]
    A["Ghi nhật ký<br/>đối chiếu, kiểm toán"]
    X["Thu hồi sớm<br/>khi có sự cố"]
    R --> V --> G --> U --> E --> A
    G --> X --> A
    U --> X
```

Một vòng đời thực tế bao gồm:

1. **Nêu nhu cầu:** người dùng hoặc dịch vụ yêu cầu quyền cho một tác vụ cụ thể, có mã công việc, mục đích và phạm vi tài nguyên.
2. **Xác minh:** hệ thống xét danh tính, vai trò cơ bản, điều kiện truy cập và chính sách phê duyệt. Người yêu cầu không được tự quyết định quyền quản trị cho mình.
3. **Cấp quyền:** phát hành grant/credential giới hạn về hành động, tài nguyên, thời điểm có hiệu lực và hạn cuối; lưu bằng chứng cấp quyền.
4. **Thực thi quyền:** hệ thống sở hữu tài nguyên xác minh quyền ở thời điểm thực hiện thao tác. Không chỉ dựa vào trạng thái trên giao diện.
5. **Kết thúc:** quyền hết hạn hoặc bị thu hồi khi hoàn tất công việc, kết thúc phiên, thay đổi vai trò hoặc phát hiện sự cố.
6. **Đối chiếu và kiểm toán:** phát hiện quyền còn tồn tại quá hạn, lần sử dụng ngoài thời gian dự kiến hoặc việc kéo dài quyền không qua chính sách.

### 3.1. Ví dụ mốc thời gian cụ thể

| Thời điểm | Sự kiện | Quyền sửa cấu hình production |
| --- | --- | --- |
| 09:00 | Kỹ sư yêu cầu quyền vì sự cố đã xác nhận | Chưa được cấp |
| 09:05 | Người có thẩm quyền phê duyệt yêu cầu trong phạm vi dịch vụ A | Được cấp quyền sửa dịch vụ A đến 09:35 |
| 09:20 | Kỹ sư sửa cấu hình bằng phiên đã xác thực | Cho phép nếu chính sách và scope vẫn hợp lệ |
| 09:27 | Sự cố được giải quyết, yêu cầu bị đóng và quyền bị thu hồi | Không còn quyền, dù TTL dự kiến chưa kết thúc |
| 09:30 | Một yêu cầu sửa cấu hình mới sử dụng lại credential cũ | Bị từ chối nếu cơ chế thu hồi có hiệu lực |
| 09:35 | Grant đạt thời điểm hết hạn | Không hợp lệ theo thời gian trong mọi trường hợp |

Không nên chỉ chờ đến 09:35 nếu quy trình yêu cầu thu hồi ngay lúc 09:27. Ngược lại, việc hiển thị “đã thu hồi” trong hệ thống phê duyệt chưa chứng minh các API đã ngừng chấp nhận credential cũ; phải đánh giá **độ trễ thực tế của thu hồi**.

## 4. Giới hạn thời gian khác với luân chuyển bí mật

Các cơ chế thường bị nhầm lẫn:

| Cơ chế | Kiểm soát điều gì? | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| **TTL / expiration** | Thời gian một grant hoặc token được coi là hợp lệ | Không chặn việc sử dụng trước hạn; không bảo đảm thu hồi sớm |
| **Revocation** | Vô hiệu một quyền hoặc credential trước khi hết hạn | Không tự giới hạn scope của các quyền chưa bị thu hồi |
| **Credential rotation** | Thay khóa hoặc secret bằng giá trị mới | Credential cũ có thể vẫn dùng được nếu chưa bị vô hiệu hóa |
| **Session termination** | Kết thúc phiên đã được hệ thống quản lý | Token độc lập hoặc phiên dịch vụ khác có thể vẫn còn hiệu lực |
| **Reauthentication** | Xác minh lại danh tính sau khoảng thời gian hoặc sự kiện | Không tự cấp quyền đúng tài nguyên; danh tính hợp lệ vẫn có thể thiếu quyền |
| **JIT privilege** | Giảm thời gian chủ thể nắm quyền nhạy cảm | Nếu điều kiện phát hành quá rộng, vẫn có thể xin lại quyền không kiểm soát |

**Ví dụ:** một token truy cập có TTL 15 phút. Khi người dùng bị khóa tài khoản ở phút thứ 2, token tự chứa có thể tiếp tục được dịch vụ chấp nhận đến phút 15 **nếu dịch vụ chỉ kiểm tra chữ ký và hạn dùng**, không có kiểm tra trạng thái thu hồi hoặc cơ chế giới hạn cửa sổ hiệu lực khác. Thiết kế phải công khai và đánh giá khoảng trễ đó.

Giải pháp có thể gồm token sống ngắn, cơ chế thu hồi/denylist, xác minh phiên ở server, introspection, kiểm tra chính sách tại thời điểm sử dụng hoặc kết hợp nhiều biện pháp. Mỗi lựa chọn có đánh đổi về độ trễ, khả năng sẵn sàng và độ phức tạp.

## 5. Áp dụng giới hạn thời gian theo loại danh tính

### 5.1. Người dùng thông thường

Quyền của người dùng phụ thuộc vai trò, đối tượng và trạng thái tài khoản. Phiên nên hết hạn theo chính sách ứng dụng, nhất là khi không hoạt động trong thời gian dài hoặc khi sử dụng chức năng nhạy cảm.

- Phiên và token có hạn dùng; thông tin xác thực có phạm vi đối tượng nhận, ứng dụng và hành động phù hợp.
- Yêu cầu xác minh lại hoặc xác thực mạnh hơn cho hành động nhạy cảm theo mức rủi ro.
- Khi người dùng bị vô hiệu hoặc thay đổi vai trò, xác định cách quyền cũ mất hiệu lực đối với request mới và tác vụ đang chạy.
- Không nhầm việc ẩn nút trên giao diện với việc thu hồi quyền ở API.

Ví dụ, một nhân viên vừa chuyển khỏi bộ phận tài chính không nên tiếp tục dùng phiên cũ để xuất báo cáo chỉ vì giao diện chưa tải lại. API xuất báo cáo cần đánh giá chính sách quyền phù hợp tại điểm thực thi.

### 5.2. Kỹ sư vận hành và quyền quản trị

Quyền quản trị có thể cho phép sửa chính sách, cấu hình mạng, IAM, dữ liệu và khả năng khôi phục. Những quyền này nên được quản lý bằng **just-in-time privileged access**:

- Danh tính thường ngày không mặc định có quyền sửa môi trường production.
- Yêu cầu nâng quyền nêu hệ thống, hành động, lý do và khoảng thời gian.
- Chính sách phê duyệt dựa trên độ nhạy cảm; thao tác rất quan trọng có thể yêu cầu phê duyệt độc lập.
- Quyền tự hết hạn và bị thu hồi khi nhu cầu kết thúc.
- Ghi lại ai cấp, ai dùng, làm gì, trên tài nguyên nào và thời điểm nào mà không thu thập bí mật không cần thiết.

JIT **không đồng nghĩa** tài khoản quản trị bị xóa sau 30 phút: tùy hệ thống, grant có thể là role binding, policy tạm, session hoặc credential ngắn hạn. Điều cần kiểm chứng là quyền thực tế không còn hiệu lực sau khoảng được phép.

### 5.3. Workload và service account

Một dịch vụ không cần khóa cố định lâu dài nếu hạ tầng có cơ chế phát hành danh tính workload đáng tin. Hệ thống có thể dùng thông tin xác thực ngắn hạn, tự lấy qua identity provider hoặc cơ chế gắn với môi trường chạy.

Tuy nhiên, nếu service account gốc luôn có quyền đọc toàn bộ dữ liệu, việc phát hành credential ngắn hạn chỉ giảm **thời gian một bản credential bị lộ có thể được dùng**, chưa giải quyết phạm vi đặc quyền. Cần **giới hạn cả quyền gốc**, đối tượng nhận, tài nguyên và hành động.

### 5.4. Tác vụ nền và hệ thống hàng đợi

Một tác vụ có thể xếp hàng lâu trước khi worker nhận. Nếu API phát token có TTL 5 phút tại thời điểm enqueue nhưng job được chạy sau 20 phút, token đã hết hạn.

Không nên khắc phục bằng cách cấp token sống vài ngày cho tất cả job. Thay vào đó có thể:

1. API lưu bản ghi job và phạm vi công việc sau khi xác minh quyền khởi tạo.
2. Worker lấy job bằng danh tính dịch vụ đã xác thực.
3. Một thành phần phát hành grant đáng tin **xác minh job còn hợp lệ** và cấp quyền ngắn hạn cho lần xử lý.
4. Kho tài nguyên kiểm tra grant tại thời điểm đọc/ghi, giới hạn đúng job/tenant/đối tượng.
5. Khi job bị hủy hoặc quyền nền bị thu hồi, hệ thống ngăn cấp grant mới và thực thi cơ chế thu hồi tương ứng với yêu cầu rủi ro.

Thời điểm kiểm tra lại quyền của người khởi tạo là **quyết định nghiệp vụ**: một job xuất dữ liệu nhạy cảm có thể cần quyền vẫn hợp lệ ở lúc thực thi; một tác vụ tạo báo cáo đã được phê duyệt và đóng băng dữ liệu có thể cần chính sách riêng. Phải xác định trước điều này, không ngầm mặc định rằng “đã enqueue thì luôn được phép”.

## 6. Thiết kế grant an toàn: phạm vi và hạn dùng phải được thực thi cùng nhau

Giả sử hệ thống quản lý tài liệu nhiều tổ chức cho phép tạo bản xem trước tệp. Worker chỉ nên được đọc tệp gốc của job và ghi kết quả xem trước trong một khoảng ngắn.

Một grant ở mức **mô tả khái niệm**:

```json
{
  "issuer": "trusted-grant-service",
  "subject": "preview-worker-42",
  "audience": "document-store",
  "tenant_id": "tenant-A",
  "resource_id": "document-7",
  "actions": ["document:read-for-preview"],
  "not_before": "2026-12-03T09:05:00Z",
  "expires_at": "2026-12-03T09:07:00Z",
  "grant_id": "grant-123"
}
```

Đây chỉ là **payload minh họa**, không phải token hoàn chỉnh. Một grant thực tế phải được xác thực bằng cơ chế mật mã hoặc kênh tin cậy thích hợp; không chấp nhận JSON do client/worker tự gửi mà thiếu kiểm chứng.

Điểm thực thi chính là **document store hoặc lớp truy cập dữ liệu có khả năng cưỡng chế chính sách độc lập**. Thành phần này cần xác nhận:

- Bên phát hành có được phép cấp grant theo chính sách không?
- Danh tính người dùng/dịch vụ đã được xác minh và có khớp `subject` không?
- `audience` có dành cho đúng dịch vụ nhận không?
- Hành động và tài nguyên yêu cầu có nằm trong `actions` và `resource_id` không?
- Thời điểm hiện tại có nằm trong khoảng `not_before ≤ now < expires_at` không?
- Grant có bị thu hồi/hủy theo cơ chế được chọn không?
- Yêu cầu có vi phạm chính sách riêng của tài liệu, tenant hoặc tác vụ không?

**Quan trọng:** Nếu worker bị chiếm quyền mà có thể tự ký grant, kéo dài `expires_at` hoặc đổi `tenant_id` rồi vẫn được kho dữ liệu chấp nhận, giới hạn thời gian chỉ tồn tại trên giấy. Thành phần phát hành và thành phần thực thi phải được bảo vệ bằng ranh giới tin cậy phù hợp.

### 6.1. Luồng ủy quyền theo thời gian

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Document API
    participant Q as Hàng đợi job
    participant W as Preview Worker
    participant G as Grant Service
    participant D as Document Store

    U->>API: Yêu cầu tạo bản xem trước
    API->>API: Xác minh danh tính và quyền trên tài liệu
    API->>Q: Enqueue job với tenant/document/owner đã xác minh
    W->>Q: Nhận job bằng danh tính workload
    W->>G: Xin grant cho job cụ thể
    G->>G: Kiểm tra job còn hợp lệ và chính sách cấp quyền
    G-->>W: Grant giới hạn tài nguyên, hành động, TTL
    W->>D: Đọc tài liệu kèm grant
    D->>D: Xác minh issuer, subject, scope, hạn dùng, thu hồi
    D-->>W: Dữ liệu được phép hoặc từ chối
    W->>Q: Hoàn tất / báo lỗi có kiểm soát
```

Một grant ngắn hạn giúp giảm thời gian credential bị lộ có thể bị sử dụng. Nó không ngăn worker đã bị xâm phạm đọc tệp mà grant **đang cho phép**. Vì vậy cần kết hợp cô lập tiến trình, quyền tối thiểu, giới hạn mạng và dữ liệu, phát hiện hành vi bất thường, thu hồi nhanh và bảo vệ dữ liệu đầu ra.

## 7. Mã giả kiểm tra thời hạn và phạm vi tại điểm dùng quyền

Ví dụ TypeScript sau minh họa cách dịch vụ tài nguyên thực thi quyền. Hàm `verifyGrant` được giả định đã xác thực chữ ký hoặc bằng chứng phát hành, thuật toán hợp lệ, danh tính phát hành và đối tượng nhận; việc hiện thực các kiểm tra mật mã đó phải dùng thư viện và cấu hình được hỗ trợ.

```ts
type VerifiedGrant = {
  grantId: string;
  subject: string;
  tenantId: string;
  resourceId: string;
  actions: string[];
  notBeforeEpochMs: number;
  expiresAtEpochMs: number;
};

async function readForPreview(
  authenticatedWorkerId: string,
  rawGrant: string,
  requestedTenantId: string,
  requestedDocumentId: string
): Promise<DocumentContent> {
  // verifyGrant phải kiểm tra tính xác thực, issuer và audience.
  const grant: VerifiedGrant = await verifyGrant(
    rawGrant, "document-store"
  );

  const now = Date.now(); // Thời gian từ máy chủ xác minh, không từ client.
  if (
    grant.subject !== authenticatedWorkerId ||
    grant.tenantId !== requestedTenantId ||
    grant.resourceId !== requestedDocumentId ||
    !grant.actions.includes("document:read-for-preview") ||
    !Number.isSafeInteger(grant.notBeforeEpochMs) ||
    !Number.isSafeInteger(grant.expiresAtEpochMs) ||
    grant.notBeforeEpochMs >= grant.expiresAtEpochMs ||
    now < grant.notBeforeEpochMs ||
    now >= grant.expiresAtEpochMs
  ) {
    throw new ForbiddenError();
  }

  // Theo chính sách này, không thể xác nhận thu hồi thì từ chối.
  const revoked = await revocationStore.isRevoked(grant.grantId);
  if (revoked) {
    throw new ForbiddenError();
  }

  // Tầng dữ liệu vẫn giới hạn tài nguyên, thay vì chỉ tin metadata.
  const document = await documentStore.findByTenantAndId(
    grant.tenantId,
    grant.resourceId
  );
  if (!document) {
    throw new NotFoundError();
  }

  return document.content;
}
```

Đây là **mã giả phục vụ học tập**. Cần cân nhắc:

1. `revocationStore.isRevoked` phải có hợp đồng lỗi rõ ràng. Trong ví dụ, nếu kho thu hồi không phản hồi thì lỗi được truyền lên và **không trả dữ liệu**. Không dùng `catch { return false; }`.
2. Không nhận `expiresAtEpochMs` hoặc `tenantId` từ client như một bằng chứng quyền độc lập. Chúng phải nằm trong grant đã được xác minh.
3. Nếu worker được quyền tự đổi danh tính cung cấp vào `authenticatedWorkerId`, so sánh `subject` không có giá trị. Danh tính workload phải được xác minh tại ranh giới nhận.
4. Kiểm tra thời gian là **kiểm tra tại thời điểm cấp quyền sử dụng**. Với thao tác kéo dài, cần chính sách rõ về việc có phải kiểm tra lại trong khi xử lý hay không.
5. Cần giới hạn số lượng lần sử dụng hoặc khối lượng dữ liệu nếu mô hình đe dọa đòi hỏi; TTL không tự hạn chế tốc độ sử dụng grant.
6. Với hệ phân tán, chính sách phải xử lý sai lệch đồng hồ và vấn đề sẵn sàng của nguồn thời gian. Không chấp nhận khoảng sai lệch quá rộng làm kéo dài quyền nhạy cảm mà không được đánh giá.

### 7.1. Lỗi thường gặp: “hết hạn” chỉ ở giao diện

```ts
// Sai về nguyên tắc: chỉ ẩn nút sau khi hết thời gian,
// nhưng API sửa dữ liệu không kiểm tra quyền tại lúc thực hiện.
function canShowAdminButton(grantExpiresAt: number): boolean {
  return Date.now() < grantExpiresAt;
}
```

Hàm trên có thể dùng để hiển thị giao diện, nhưng **không thay thế phân quyền ở API**. Client có thể giữ request cũ, gọi API trực tiếp, tự chỉnh đồng hồ hoặc bypass hoàn toàn giao diện.

### 7.2. Lỗi thường gặp: tự động kéo dài quyền vô hạn

Một grant hết hạn sau 10 phút không giúp giảm đáng kể standing privilege nếu dịch vụ có thể gọi endpoint `renew-admin` vô điều kiện mỗi lần hết hạn. Quyền được gia hạn phải qua **chính sách cấp quyền mới**: tác vụ còn tồn tại, người gọi còn đủ điều kiện, mục đích chưa thay đổi, thời hạn tối đa chưa vượt và không có trạng thái thu hồi.

## 8. Quyền trong thao tác dài: kiểm tra lại ở đâu?

Đây là một trong những quyết định khó ở cấp kiến trúc. Giả sử người dùng được phép xuất một triệu bản ghi, quá trình xuất mất 30 phút; quyền xuất bị thu hồi ở phút thứ 10.

Có ít nhất ba mô hình:

| Mô hình | Hành vi khi bị thu hồi giữa chừng | Phù hợp khi |
| --- | --- | --- |
| **Chỉ kiểm tra lúc bắt đầu** | Job có thể chạy đến hết dù quyền bị thu hồi | Nghiệp vụ chấp nhận một tác vụ đã được ủy quyền hoàn tất; dữ liệu đầu ra có kiểm soát |
| **Kiểm tra lại ở các checkpoint** | Job dừng ở điểm kiểm tra kế tiếp, xóa/đóng dữ liệu tạm theo chính sách | Xuất dữ liệu nhạy cảm, job dài, yêu cầu thu hồi trong thời gian giới hạn |
| **Grant ngắn hạn cho từng phần** | Không thể tiếp tục phần tiếp theo nếu không được cấp grant mới | Có thể chia việc theo tài nguyên/khối dữ liệu và kiểm soát quyền độc lập |

Không có mô hình đúng tuyệt đối. Phải phân tích độ nhạy cảm dữ liệu, hậu quả nếu một phần kết quả đã bị trả về, khả năng hủy giữa chừng, độ trễ thu hồi cho phép và yêu cầu tính toàn vẹn của nghiệp vụ.

### 8.1. Định nghĩa chính xác thời điểm kiểm tra

Với một job dài, hãy nêu:

- **Trước khi enqueue:** người khởi tạo có được tạo job không?
- **Trước khi bắt đầu:** người khởi tạo hoặc job còn quyền ở thời điểm xử lý không?
- **Trước mỗi lô:** hệ thống có cần kiểm tra lại trước khi đọc thêm dữ liệu nhạy cảm không?
- **Trước khi phát hành kết quả:** người nhận có còn quyền đọc bản xuất dữ liệu không?
- **Sau khi hủy:** dữ liệu tạm được xử lý ra sao, quyền grant có bị thu hồi, sự kiện nào được ghi lại?

Nếu chỉ kiểm tra ở bước đầu, một đường dẫn tải kết quả tồn tại nhiều ngày có thể vô hiệu ý nghĩa thu hồi quyền. Link tải cần scope, thời hạn, người nhận phù hợp và kiểm tra quyền tại điểm phân phối.

## 9. Thiết kế thu hồi quyền thực sự có hiệu lực

Phạm vi thu hồi thường phức tạp hơn việc cập nhật một cột `revoked=true`. Cần xác định **quyền đã được sao chép, cache, trao đổi hoặc ủy nhiệm ở đâu**.

### 9.1. Những nơi quyền có thể còn hiệu lực

| Nơi giữ hoặc sử dụng quyền | Rủi ro | Cách xử lý cần đánh giá |
| --- | --- | --- |
| Access token tự chứa | Token vẫn xác minh được chữ ký trước hạn | TTL ngắn; introspection/revocation khi cần; giới hạn scope |
| Refresh token | Phát hành access token mới sau khi vai trò thay đổi | Thu hồi phiên/refresh token; kiểm tra điều kiện phát hành |
| Cache quyết định phân quyền | Quyền bị thu hồi nhưng cache vẫn `ALLOW` | TTL cache, invalidation, version chính sách và giới hạn độ trễ |
| Hàng đợi công việc | Job được enqueue khi người dùng còn quyền | Xác minh job/điều kiện quyền lại ở thời điểm xử lý |
| Signed URL | Link tiếp tục dùng được đến hạn | TTL ngắn, giới hạn đối tượng, cơ chế vô hiệu hóa nếu yêu cầu |
| Kết nối lâu dài | Kết nối WebSocket/stream tiếp tục sau khi phiên đổi trạng thái | Chính sách tái xác thực, kiểm tra lại quyền theo hành động hoặc sự kiện |
| Quyền cloud/IAM | Role binding hoặc session còn sống | Thu hồi chính sách, vô hiệu credential/session theo khả năng nền tảng |
| File đã tải về | Dữ liệu đã nằm ngoài hệ thống | Không thể kỳ vọng thu hồi quyền xóa được mọi bản sao đã xuất |

**Một giới hạn quan trọng:** Thu hồi quyền trong tương lai **không đồng nghĩa thu hồi dữ liệu đã đọc hoặc tải về**. Khi đánh giá rủi ro, cần tính đến dữ liệu đã phát hành, cache client, bản sao từ hệ thống tích hợp và dấu vết truy cập.

### 9.2. Độ trễ thu hồi phải được định nghĩa

Một yêu cầu “thu hồi ngay lập tức” cần được cụ thể hóa:

- Quyền phải không còn hiệu lực sau bao lâu ở **mọi điểm thực thi**?
- Những hành động đã bắt đầu có phải dừng không?
- Hành động nào yêu cầu kiểm tra trạng thái revocation trực tuyến?
- Điều gì xảy ra nếu kho trạng thái thu hồi mất kết nối?
- Có công cụ nào xác minh quyền thực tế đã chấm dứt không?

Ví dụ, chính sách có thể đặt mục tiêu mọi thao tác xuất dữ liệu nhạy cảm mới phải ngừng trong thời gian ngắn được định lượng sau khi revocation hoàn tất, còn quá trình xuất đang chạy phải dừng ở checkpoint kế tiếp. Con số cụ thể phải dựa trên nhu cầu nghiệp vụ và thử nghiệm, không chọn tùy tiện chỉ vì TTL đang là 15 phút.

## 10. Fail securely khi kiểm tra thời gian hoặc quyền gặp lỗi

Giới hạn theo thời gian là một **kiểm soát bảo mật** và phải xử lý lỗi đúng cách.

| Lỗi hoặc tình huống | Hành vi an toàn điển hình | Sai sót cần tránh |
| --- | --- | --- |
| Grant chưa đến thời điểm có hiệu lực | Từ chối yêu cầu | Cho phép vì chữ ký đúng |
| Grant đã hết hạn | Từ chối; yêu cầu cấp grant mới theo chính sách | Âm thầm kéo dài hạn dùng |
| Grant bị thu hồi trước hạn | Từ chối theo phạm vi thu hồi | Chỉ xóa quyền trên UI |
| Không xác minh được chữ ký, issuer hoặc audience | Từ chối thao tác nhạy cảm | Bỏ qua kiểm tra trong nhánh lỗi |
| Không kết nối được dịch vụ thu hồi/chính sách | Không cấp quyền mới khi không xác minh được theo chính sách | Mặc định `ALLOW` để giữ tính sẵn sàng |
| Đồng hồ máy xác minh có vấn đề | Đánh dấu hệ thống không đáp ứng điều kiện kiểm tra đáng tin, xử lý sự cố | Tin thời gian từ request do client gửi |
| Quyền hết hạn giữa thao tác dài | Áp dụng chính sách checkpoint/hủy đã thiết kế | Để mọi job chạy vô hạn sau khi quyền đã mất |
| Gia hạn lặp lại bất thường | Yêu cầu đánh giá lại, giới hạn số lần/thời gian và cảnh báo | Cho kéo dài standing privilege bằng auto-renew |

Không phải lỗi thời gian nào cũng phải làm tắt toàn bộ dịch vụ. Chức năng công khai không yêu cầu quyền nhạy cảm có thể tiếp tục hoạt động. Mục tiêu là **không mở rộng quyền trong điều kiện bất định**, đồng thời có cách báo lỗi và khôi phục rõ ràng.

## 11. Giới hạn thời gian gắn với phòng vệ chiều sâu

TTL là **một lớp bảo vệ**, không thể thay thế các lớp khác:

| Lớp bảo vệ | Bảo vệ trước điều gì? | Giới hạn nếu đứng một mình |
| --- | --- | --- |
| Quyền theo hành động/tài nguyên | Giảm dữ liệu và thao tác bị ảnh hưởng | Có thể bị lạm dụng lâu nếu grant không hết hạn |
| Grant/credential có TTL | Giảm thời gian credential bị lộ có thể dùng | Vẫn có thể bị lạm dụng trong thời hạn |
| Thu hồi chủ động | Chấm dứt quyền khi nhu cầu biến mất hoặc phát hiện sự cố | Có độ trễ/điểm thực thi bị bỏ sót nếu thiết kế kém |
| Danh tính workload độc lập | Ngăn một dịch vụ dùng credential của mọi dịch vụ | Vẫn có thể có role quá rộng |
| Cô lập mạng và tiến trình | Giảm khả năng di chuyển ngang | Không thay thế kiểm tra quyền tại tài nguyên |
| Giám sát và kiểm toán | Phát hiện sử dụng ngoài ý muốn, hỗ trợ điều tra | Không tự ngăn thao tác nếu không có phản ứng |
| Quyền cấp grant tách biệt | Ngăn workload tự gia hạn hoặc tự nâng quyền | Bên cấp grant vẫn cần được bảo vệ và giám sát |

Một thiết kế an toàn nên kết hợp **đặc quyền tối thiểu theo chủ thể, hành động, tài nguyên, thời gian**, mặc định từ chối, ranh giới tin cậy và phản ứng lỗi an toàn. Điều này giúp giảm khả năng một token hoặc một service bị chiếm trở thành **điểm xâm phạm toàn diện**.

### 11.1. Kiến trúc không an toàn dù có TTL

Giả sử mỗi worker được cấp token quản trị 5 phút, nhưng có thể tự xin token mới không giới hạn từ cùng một endpoint không kiểm tra job. Một kẻ tấn công điều khiển worker có thể duy trì đặc quyền vô hạn bằng cách xin token mới.

Giải pháp không chỉ là giảm TTL xuống 1 phút. Phải giới hạn **ai có thể cấp**, điều kiện cấp, phạm vi grant mới, tổng thời gian tối đa và cách thu hồi quyền phát hành. Nếu bên cấp grant có quyền phát hành không giới hạn và bị chiếm, đó là ranh giới cần gia cố riêng.

## 12. Tình huống thực hành: quyền quản trị production

Một doanh nghiệp triển khai dịch vụ thanh toán có ba môi trường: development, staging và production. Nhóm vận hành đề xuất mọi kỹ sư SRE giữ quyền sửa cấu hình toàn production vì đôi khi phải xử lý sự cố ngoài giờ.

### 12.1. Phân tích rủi ro

Thiết kế quyền thường trực khiến:

1. Số tài khoản có quyền sản xuất luôn lớn, kể cả khi không có sự cố.
2. Token hoặc phiên bị đánh cắp có thể dùng ngoài khoảng thời gian làm việc cần thiết.
3. Không có mối liên hệ rõ giữa mỗi lần dùng quyền và yêu cầu nghiệp vụ cụ thể.
4. Quyền dễ được giữ sau khi nhân viên đổi vai trò hoặc ngừng trực.
5. Một tài khoản bị chiếm có thể sửa cấu hình mạng, dịch vụ hoặc quyền khác nếu scope quá rộng.

### 12.2. Đề xuất JIT có kiểm soát

```mermaid
flowchart TD
    A["Danh tính thường ngày<br/>không có quyền sửa production"]
    B["Yêu cầu quyền cho<br/>sự cố hoặc thay đổi cụ thể"]
    C{"Xác thực mạnh,<br/>đủ điều kiện và phê duyệt?"}
    D["Từ chối và ghi nhận"]
    E["Cấp role giới hạn:<br/>dịch vụ, hành động, TTL"]
    F["Thực hiện thao tác<br/>có kiểm tra quyền và audit"]
    G{"Hoàn tất, hết hạn<br/>hoặc cần thu hồi?"}
    H["Thu hồi, xác minh<br/>và hậu kiểm"]
    A --> B --> C
    C -->|"Không"| D
    C -->|"Có"| E --> F --> G
    G -->|"Chưa"| F
    G -->|"Có"| H
```

**Chính sách mẫu:** Kỹ sư có thể yêu cầu quyền sửa cấu hình của đúng dịch vụ bị sự cố trong tối đa 30 phút; mọi thay đổi nhạy cảm được ghi nhận. Nếu vẫn cần quyền sau 30 phút, hệ thống yêu cầu đánh giá và cấp mới theo quy định; không tự kéo dài không hạn chế. Khi yêu cầu sự cố đóng, quyền bị thu hồi trước hạn.

Con số 30 phút **chỉ là giả định để thực hành**, không phải tiêu chuẩn áp dụng cho mọi hệ thống. Thời hạn thực tế phải dựa vào thời lượng thao tác, rủi ro, khả năng thu hồi, ảnh hưởng tới vận hành và độ trễ chính sách.

### 12.3. Quyền khẩn cấp (*break-glass*) vẫn phải được quản trị

Đường truy cập khẩn cấp có thể cần thiết khi hạ tầng định danh hoặc quy trình thông thường không hoạt động. Nhưng “khẩn cấp” không có nghĩa bỏ hoàn toàn kiểm soát.

Phải xác định trước danh tính có thể truy cập, điều kiện kích hoạt, phạm vi quyền, khả năng giám sát độc lập, cách ghi nhận và cách thu hồi sau sự cố. Nếu cơ chế tự hết hạn không hoạt động trong chế độ khẩn cấp, cần giới hạn khác có khả năng kiểm tra và hậu kiểm rõ ràng.

Điểm cần thử là: khi người vận hành kích hoạt cơ chế khẩn cấp, một lần cấp quyền có trở thành quyền thường trực qua các môi trường hoặc có thể dùng để xóa audit/backup không? Nếu có, cần tách vai trò và kiểm soát riêng đối với thao tác nguy hiểm.

## 13. Kịch bản nhiều tenant: tệp tải xuống và signed URL

Nền tảng lưu trữ tài liệu cấp đường dẫn tải tệp có chữ ký với thời hạn 10 phút sau khi người dùng được phân quyền. Đây là cơ chế tiện lợi nhưng cần phân tích:

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Signed URL cho phép thao tác gì? | Đọc tệp, ghi tệp hay cả hai? Quyền ghi nguy hiểm hơn nhiều trong nhiều trường hợp |
| URL dành cho tài nguyên nào? | Một đối tượng cụ thể, phiên bản nào, hay cả bucket? |
| Ai có thể dùng URL? | Nhiều signed URL hoạt động như bearer credential: ai có URL hợp lệ đều có thể dùng |
| Thời hạn được kiểm ở đâu? | Storage/gateway thực sự từ chối sau hạn hay chỉ giao diện ẩn liên kết? |
| Nếu quyền bị thu hồi sau khi URL được phát? | Có cần cơ chế vô hiệu hóa URL trước hạn không? |
| Có bị lưu trong log hoặc chia sẻ qua bên thứ ba? | URL có thể chứa thông tin cấp quyền và bị lộ qua lịch sử, referrer, log |
| Sau khi tải xong, điều gì còn kiểm soát được? | Bản sao đã tải không tự biến mất khi URL hết hạn |

Nếu yêu cầu nghiệp vụ đòi hỏi thu hồi gần như tức thời, signed URL chỉ dựa vào expiry có thể chưa đáp ứng. Có thể cần tải thông qua điểm kiểm tra quyền trực tuyến, dùng URL có thể vô hiệu hóa, giới hạn nguồn sử dụng nếu khả thi hoặc giảm TTL phù hợp. Mỗi lựa chọn tác động tới hiệu năng, độ trễ và chi phí.

## 14. Kiểm thử quyền theo thời gian

Để chứng minh thiết kế hoạt động, không chỉ kiểm tra token có trường `exp` hoặc tài liệu ghi “TTL 15 phút”. Cần kiểm tra **quyết định thực tế** của những điểm sử dụng quyền.

| Kịch bản | Điều kiện đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| Trước thời điểm hiệu lực | Grant hợp lệ về chữ ký nhưng `now < notBefore` | Từ chối |
| Trong thời hạn và đúng scope | Grant còn hạn, đúng subject/action/resource | Có thể cho phép nếu các chính sách khác cũng cho phép |
| Sau thời điểm hết hạn | `now >= expiresAt` | Từ chối |
| Thu hồi trước hạn | Grant còn TTL nhưng đã bị thu hồi | Từ chối theo chính sách thu hồi |
| Sai chủ thể | Worker B dùng grant của worker A | Từ chối |
| Sai tài nguyên/tenant | Grant cho tài liệu A dùng đọc tài liệu B | Từ chối |
| Sai đối tượng nhận | Token dành cho dịch vụ X được gửi tới dịch vụ Y | Từ chối |
| Hỏng dịch vụ revocation | Không thể xác minh quyền cần thu hồi trực tuyến | Không cấp quyền nhạy cảm theo fail-secure |
| Worker nhận job muộn | Job xếp hàng quá TTL của grant cũ | Không chấp nhận grant hết hạn; chỉ cấp grant mới khi job còn hợp lệ |
| Đổi vai trò giữa job | Chủ sở hữu mất quyền trong khi đang xuất dữ liệu | Áp dụng checkpoint và quy tắc hủy đã định |
| Gia hạn quá hạn tổng | Yêu cầu gia hạn liên tiếp vượt giới hạn chính sách | Từ chối hoặc yêu cầu quy trình cấp quyền mới |
| Thu hồi phiên | Người dùng logout/khóa tài khoản nhưng access token còn hạn | Tác động phù hợp với thời hạn và cơ chế revocation đã công bố |

### 14.1. Kiểm thử mốc biên của thời gian

Với điều kiện `notBefore ≤ now < expiresAt`, tối thiểu nên kiểm:

- Thời điểm ngay **trước** `notBefore`: từ chối.
- Đúng bằng `notBefore`: thời gian hợp lệ, nhưng vẫn cần kiểm tra các điều kiện khác.
- Ngay **trước** `expiresAt`: thời gian còn hợp lệ.
- Đúng bằng `expiresAt`: hết hạn và phải từ chối.
- `expiresAt ≤ notBefore`: grant không hợp lệ.

Dùng thời gian có kiểm soát trong môi trường kiểm thử để tránh bài test phụ thuộc vào tốc độ máy hoặc ngủ chờ. Với hệ thống phân tán, kiểm thêm trường hợp đồng hồ các node lệch nhẹ, cache chưa cập nhật và thao tác kéo dài vượt giới hạn.

### 14.2. Kiểm thử ranh giới thay vì chỉ kiểm tra mã nguồn

Một unit test xác nhận `isExpired()` trả `true` là cần thiết nhưng chưa đủ. Hãy kiểm thử tích hợp:

1. Cấp một grant thực sự qua đường phát hành được thiết kế.
2. Dùng grant qua API/kho dữ liệu đang thực thi quyền.
3. Thu hồi grant hoặc làm nó hết hạn trong môi trường test.
4. Gửi lại yêu cầu cũ, thử dùng trên tài nguyên/tenant khác.
5. Xác minh kết quả bị từ chối, không phát hành dữ liệu nhạy cảm và có log sự kiện phù hợp.

Điều này phát hiện các đường bypass như endpoint cũ, cache phân quyền không vô hiệu, tác vụ nền dùng credential riêng hoặc chức năng tải bản xuất không kiểm tra lại quyền.

## 15. Đánh đổi kiến trúc khi chọn TTL và cách thu hồi

| Quyết định | Lợi ích | Đánh đổi / câu hỏi cần xử lý |
| --- | --- | --- |
| Token thời hạn rất ngắn | Cửa sổ lạm dụng credential nhỏ hơn | Tăng tần suất làm mới và phụ thuộc hệ thống phát hành |
| Revocation trực tuyến ở mỗi request | Thu hồi có hiệu lực nhanh hơn | Thêm độ trễ và dependency; cần xử lý lỗi fail-secure |
| Cache trạng thái quyền có TTL | Giảm tải và độ trễ | Quyền bị thu hồi có thể còn được chấp nhận trong khoảng cache |
| Grant theo job/tài liệu | Giới hạn blast radius khi worker bị chiếm | Nhiều grant và logic cấp/thu hồi hơn |
| JIT quản trị | Giảm tài khoản có đặc quyền thường trực | Tăng bước phê duyệt, cần quy trình khẩn cấp |
| Checkpoint trong job dài | Giảm độ trễ thu hồi giữa chừng | Tăng chi phí kiểm tra, phức tạp khi hủy/rollback |
| Tách issuer khỏi consumer | Ngăn consumer tự kéo dài quyền | Cần bảo vệ hệ thống phát hành và xác minh mối quan hệ tin cậy |

**Không có một TTL tốt nhất cho mọi trường hợp.** Token đọc nội dung công khai, quyền sửa cấu hình production và grant xuất dữ liệu nhạy cảm có mức rủi ro khác nhau. Khi chọn thời hạn, hãy xét thiệt hại nếu credential lộ, khả năng phát hiện, khả năng thu hồi, độ dài thao tác, giới hạn sẵn sàng và yêu cầu người dùng.

## 16. Ghi nhận quyết định bằng Architecture Decision Record

Ví dụ cho hệ thống xử lý tài liệu bất đồng bộ:

```text
ADR-021: Quyền đọc tài liệu của preview worker có hạn theo job

Bối cảnh:
- Preview worker xử lý tệp do người dùng tải lên, có nguy cơ bị khai thác.
- Tác vụ có thể nằm trong hàng đợi lâu hơn tuổi thọ của token ngắn hạn.
- Hệ thống lưu tài liệu thuộc nhiều tenant.

Quyết định:
- Worker dùng danh tính workload riêng, không có quyền đọc toàn bộ tài liệu.
- Khi nhận job, worker yêu cầu grant từ dịch vụ cấp quyền đáng tin.
- Dịch vụ cấp grant xác minh trạng thái job, tenant, tài liệu và quyền.
- Grant chỉ cho phép đọc tài liệu thuộc job, có audience và TTL hữu hạn.
- Document Store tự kiểm tra scope, chữ ký, hạn dùng và thu hồi.
- Job bị hủy không được phát hành grant mới; grant đang có được
  xử lý theo chính sách thu hồi đã kiểm chứng.

Đánh đổi:
- Có thêm độ trễ khi cấp và xác minh grant.
- Phụ thuộc vào dịch vụ cấp grant và cơ chế thu hồi.

Kiểm thử chấp nhận:
- Grant quá hạn, sai audience, sai tenant hoặc sai job đều bị từ chối.
- Worker nhận job sau thời hạn grant cũ vẫn phải xin quyền mới.
- Worker không thể tự gia hạn và không thể đọc tài liệu ngoài job.
- Khi dịch vụ cấp quyền/thu hồi lỗi, thao tác nhạy cảm không được mở quyền.

Rủi ro còn lại:
- Worker bị chiếm trong khi grant hợp lệ vẫn có thể đọc tài liệu của job.
- Cần cô lập tiến trình, mạng, dữ liệu tạm và giám sát truy cập.
```

ADR giúp nhóm không vô tình thay grant theo job bằng credential toàn quyền trong một lần tối ưu hiệu năng. Nếu kiến trúc thay đổi, phải đánh giá lại phạm vi ảnh hưởng và bằng chứng kiểm thử.

## 17. Bài tập tình huống

### Đề bài

Một hệ thống quản lý báo cáo tài chính cho nhiều tổ chức hoạt động như sau:

1. Khi nhân viên được giao xuất báo cáo, hệ thống cấp link tải có hạn dùng **7 ngày**.
2. Sau khi nhân viên chuyển bộ phận, vai trò mới được cập nhật trong database nhưng các access token cũ vẫn dùng được thêm **24 giờ**.
3. Job xuất báo cáo được enqueue khi nhân viên còn quyền và có thể chạy sau **48 giờ** mà không kiểm tra lại quyền.
4. Một worker xử lý job có service credential không hết hạn, đủ quyền đọc báo cáo của **mọi tổ chức**.
5. Khi dịch vụ kiểm tra quyền không phản hồi, API cho phép thao tác nếu token có chữ ký hợp lệ.

**Yêu cầu:**

1. Phân loại từng rủi ro: quyền tồn tại quá lâu, phạm vi quyền quá rộng, không có thu hồi, quyền theo tác vụ bị bỏ qua hay xử lý lỗi không an toàn.
2. Thiết kế luồng cấp quyền cho người dùng, job, worker và link tải, chỉ rõ các điểm xác minh và thời điểm quyền hết hiệu lực.
3. Đề xuất cách thu hồi khi nhân viên chuyển bộ phận. Nêu giới hạn của việc chỉ giảm TTL.
4. Viết hai kịch bản kiểm thử: một trường hợp thu hồi **trước hạn**, một trường hợp job chạy **sau khi người khởi tạo mất quyền**.
5. Nêu một tình huống mà hoạt động xuất báo cáo có thể tiếp tục hợp lệ sau khi phiên người dùng kết thúc, nhưng vẫn cần bảo đảm an toàn.

### Gợi ý thảo luận

Link tải cần thời hạn phù hợp với dữ liệu nhạy cảm và cân nhắc kiểm tra lại quyền khi tải. Thay đổi vai trò phải kích hoạt cơ chế thu hồi phiên/token theo rủi ro được chấp nhận. Job có thể được cấp quyền riêng khi thực thi hoặc cần tái kiểm tra quyền của người khởi tạo tùy chính sách nghiệp vụ được định nghĩa trước. Worker phải dùng danh tính và grant giới hạn theo tài nguyên, tenant và thời hạn. Khi dependency phân quyền lỗi, hệ thống không được biến trạng thái chưa xác minh thành quyền truy cập.

Không phải mọi job bắt đầu bởi người dùng đều phải bị hủy khi phiên kết thúc: ví dụ một quy trình báo cáo đã được phê duyệt và chuyển thành **nhiệm vụ nghiệp vụ độc lập** có thể được tiếp tục theo danh tính dịch vụ, quyền và thời hạn riêng. Nhưng việc này phải là quyết định có chủ đích, có phạm vi và kiểm toán; không mặc nhiên thừa hưởng vĩnh viễn quyền của người khởi tạo.

## 18. Checklist review kiến trúc trước khi triển khai

- [ ] Mỗi quyền nhạy cảm có chủ thể, hành động, tài nguyên và giới hạn thời gian rõ ràng.
- [ ] Quyền thường trực chỉ tồn tại nơi có nhu cầu được chứng minh; quyền quản trị ưu tiên cấp đúng lúc.
- [ ] Đã phân biệt TTL, phiên, thu hồi, rotation và quyền được ủy nhiệm.
- [ ] Điểm tiêu thụ tài nguyên xác minh quyền và hạn dùng, không chỉ kiểm tra ở UI hoặc Gateway.
- [ ] Bên tiêu thụ grant không thể tự phát hành hoặc gia hạn đặc quyền không giới hạn.
- [ ] Token, grant và phiên có đối tượng nhận, phạm vi và thời hạn được kiểm tra độc lập.
- [ ] Có chính sách khi quyền bị thu hồi giữa thao tác dài, job trong hàng đợi hoặc stream đang mở.
- [ ] Các cache, signed URL, refresh token và background job có chiến lược thu hồi phù hợp.
- [ ] Lỗi xác minh danh tính, hạn dùng hoặc revocation không dẫn tới cấp quyền mới.
- [ ] Đồng hồ, timezone, đơn vị thời gian và mốc biên hết hạn đã được xác định và kiểm thử.
- [ ] Tác vụ khẩn cấp/JIT có phê duyệt, giám sát, giới hạn quyền và thu hồi sau hoàn tất.
- [ ] Có khả năng quan sát grant còn hiệu lực, gia hạn bất thường và quyền tồn tại quá hạn.
- [ ] Kiểm thử thực tế chứng minh sau expiry/revocation các API không trả dữ liệu hay cho sửa trái phép.
- [ ] Đánh đổi về độ trễ, sẵn sàng và phạm vi ảnh hưởng đã được ghi nhận.

## 19. Câu hỏi tự đánh giá

1. Vì sao token có TTL 5 phút chưa chứng minh một dịch vụ tuân thủ đặc quyền tối thiểu?
2. JIT access khác gì một tài khoản quản trị luôn có quyền nhưng đăng nhập bằng phiên ngắn hạn?
3. Khi một grant chưa hết hạn nhưng bị thu hồi, điểm thực thi cần kiểm tra những gì?
4. Vì sao gia hạn token tự động không hạn chế có thể tạo ra standing privilege?
5. Khi job xuất dữ liệu nhạy cảm đã bắt đầu, nên xử lý thế nào nếu người khởi tạo mất quyền?
6. Những yếu tố nào khiến một signed URL ngắn hạn vẫn có nguy cơ làm lộ dữ liệu?
7. Vì sao chỉ chỉnh đồng hồ hoặc ẩn nút trong giao diện không phải biện pháp thực thi giới hạn thời gian?
8. Làm sao kiểm chứng một credential của worker không thể dùng ngoài thời gian hoặc phạm vi job?

**Ghi nhớ:** **Least privilege có cả chiều thời gian.** Quyền cần được cấp cho đúng chủ thể, hành động, tài nguyên **và đúng thời gian cần thiết**; hết hạn tự nhiên, thu hồi sớm, giới hạn gia hạn và kiểm tra tại nơi sử dụng phải hoạt động như những cơ chế thực thi thực sự. Kết hợp JIT, credential/grant ngắn hạn, mặc định từ chối, phòng vệ chiều sâu và kiểm thử các trường hợp lỗi giúp giảm thời gian phơi nhiễm và phạm vi thiệt hại khi một phiên hoặc thành phần bị xâm phạm.
