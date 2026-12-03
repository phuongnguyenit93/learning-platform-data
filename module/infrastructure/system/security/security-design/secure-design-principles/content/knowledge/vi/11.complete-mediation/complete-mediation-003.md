# Không tin kết quả authorization cũ vô thời hạn

## 1. Vì sao một quyết định cho phép đúng hôm qua có thể sai hôm nay?

**Complete mediation (kiểm tra quyền đầy đủ)** là nguyên tắc thiết kế an toàn yêu cầu **mọi lần truy cập tài nguyên hoặc thực hiện thao tác có bảo vệ phải được kiểm tra quyền theo chính sách có hiệu lực**. Một quyết định `ALLOW` trước đây không tự động tạo quyền truy cập vĩnh viễn cho tất cả yêu cầu, dữ liệu hoặc tác vụ về sau.

Hãy xét một nền tảng học tập: lúc 09:00, giảng viên A được phân công chấm bài của lớp L nên hệ thống cho phép A xem các bài nộp. Lúc 10:00, người quản lý thu hồi phân công do A chuyển lớp. Nếu API ghi nhớ `can_read_class_L = true` từ phiên đăng nhập buổi sáng và tiếp tục dùng trong nhiều ngày, A vẫn đọc được bài nộp mặc dù quan hệ ủy quyền không còn. Đây là ví dụ **stale authorization**: quyết định phân quyền đã hết giá trị thực tế nhưng vẫn được chấp nhận.

Không chỉ có thay đổi vai trò. Quyền có thể thay đổi khi:

- Chủ thể bị khóa tài khoản, rời tổ chức, hết hợp đồng hoặc bị thu hồi phiên.
- Tài nguyên đổi chủ, chuyển tenant, bị đánh dấu `private` hoặc hết thời hạn chia sẻ.
- Workflow đổi trạng thái: bài kiểm tra đã khóa, kết quả đã công bố, giao dịch đã hoàn tất.
- Người được ủy quyền bị thu hồi, nhóm phân công đổi thành viên, dự án được đóng.
- Policy được sửa, điều kiện xác thực tăng lên hoặc quyền nhạy cảm bắt đầu yêu cầu phê duyệt độc lập.
- Khóa, token, certificate hay capability có thời hạn/giới hạn mới.
- Ngữ cảnh truy cập đổi: hành động khác, thiết bị/điều kiện khác, phiên rủi ro cao hơn hoặc yêu cầu vượt ngưỡng.

**Nguyên tắc cốt lõi:** quyết định cho phép phải gắn với **đối tượng, hành động, chủ thể, ngữ cảnh và thời điểm/phiên bản chính sách**. Không được lấy kết quả từng đúng rồi xem đó là chân lý vô thời hạn.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt xác thực danh tính (`authentication`) với kiểm tra quyền (`authorization`) và hiểu tại sao một token còn hạn không đồng nghĩa quyền truy cập vẫn còn.
2. Xác định nơi quyết định `ALLOW` bị lưu hoặc tái sử dụng: session, JWT, cache, service mesh, API Gateway, worker, URL ký và hàng đợi.
3. Thiết kế **điều kiện tái kiểm tra** và **giới hạn thời gian quyền cũ còn được sử dụng** mà không phụ thuộc vào cache vô thời hạn.
4. Kiểm tra các đường race condition, TOCTOU, thay owner/tenant, thu hồi vai trò, retry và tác vụ bất đồng bộ.
5. Cân bằng bảo mật, độ trễ, khả dụng và chi phí vận hành mà không tạo đường mặc định `ALLOW` khi lỗi.

Đây là một phần của thiết kế an toàn: dùng **least privilege**, **secure defaults**, **defense in depth**, ranh giới tin cậy và xử lý lỗi theo hướng bảo vệ hệ thống để đánh giá kiến trúc **trước khi triển khai**.

## 2. Hiểu đúng complete mediation: kiểm tra tại mỗi lần sử dụng

Một thao tác nhạy cảm chỉ an toàn khi hệ thống có đủ bằng chứng cho phép **tại điểm tài nguyên được sử dụng**. Thực hiện kiểm tra ở màn hình trước, ở thời điểm login hoặc tại một API khác không đủ nếu request hiện tại có thể đến tài nguyên theo đường không kiểm soát.

Một mô hình khái niệm:

```text
authorize(
    verified_subject,
    requested_action,
    resolved_resource,
    trusted_context,
    effective_policy
) -> ALLOW | DENY | INDETERMINATE

Thao tác có tác động chỉ được thực hiện khi kết quả hiện có là ALLOW,
và quyết định vẫn còn hợp lệ trong phạm vi thời gian/ngữ cảnh đã định.
```

**Complete mediation không bắt buộc mọi request phải gọi một máy chủ phân quyền từ xa.** Nó đòi hỏi *mỗi lần sử dụng đều chịu cưỡng chế bởi một quyết định có hiệu lực*. Một triển khai có thể dùng kiểm tra tại chỗ, policy đã đồng bộ, capability ngắn hạn hoặc cache được kiểm soát chặt về hiệu lực. Tuy nhiên, thiết kế phải nêu rõ **khi nào kết quả cũ trở nên vô hiệu, có thể tồn tại độ trễ thu hồi bao lâu, và điều gì xảy ra nếu không xác minh được**.

### 2.1. Xác thực không thay thế phân quyền

| Bằng chứng | Nó trả lời điều gì? | Nó không chứng minh điều gì? |
| --- | --- | --- |
| **Phiên đăng nhập hợp lệ** | Chủ thể đã hoàn thành bước xác thực theo chính sách phiên. | Chủ thể được đọc mọi tài nguyên hoặc giữ nguyên mọi quyền từ lúc đăng nhập. |
| **JWT có chữ ký hợp lệ, chưa hết hạn** | Claim được phát hành bởi bên được tin và token còn trong khoảng hiệu lực theo xác minh. | Role/nhóm chưa bị thu hồi, quan hệ với tài nguyên còn đúng, chủ thể chưa bị khóa nếu hệ thống không có kiểm soát thêm. |
| **Kết quả `ALLOW` trong cache** | Tại lúc tạo, một tổ hợp đầu vào/policy được cho phép. | Quyết định còn hiệu lực sau khi tài nguyên đổi chủ, policy thay đổi hoặc thời hạn kết thúc. |
| **URL được ký còn hạn** | Người cầm capability hợp lệ có thể thực hiện hành động trong scope được cấp. | Người sử dụng URL vẫn là chủ sở hữu ban đầu; URL có thể không bị thu hồi ngay khi quyền người dùng bị rút. |
| **Job đang ở hàng đợi** | Một message/tác vụ từng được tạo hoặc gửi đến worker. | Tác vụ vẫn được ủy quyền hoặc bản ghi và nội dung chưa thay đổi trước lúc thực thi. |

Một lỗi thường gặp là **“đã kiểm tra khi login”**. Login xác nhận chủ thể; quyền trên tài nguyên có thể thay đổi ngay sau đó. Đối với endpoint tải tài liệu, dữ liệu cần được kiểm tra theo **user + action + document hiện tại**, không chỉ theo thời điểm session ra đời.

### 2.2. Ba câu hỏi phải xác định trong thiết kế

- **Kiểm tra ở đâu?** Policy Enforcement Point (PEP) phải nằm trên mọi đường tạo side effect hoặc trả dữ liệu. Nó có thể gọi Policy Decision Point (PDP) để đánh giá quy tắc.
- **Dựa vào gì?** Identity, role, quan hệ sở hữu, tenant, trạng thái tài nguyên, phiên bản policy, hạn dùng và ngữ cảnh được xác minh từ nguồn có thẩm quyền.
- **Kiểm tra lại khi nào?** Theo yêu cầu, theo thao tác, khi context thay đổi, trước side effect, khi một quyết định cache hết hiệu lực, và tại các điểm đặc biệt như export, sửa quyền hoặc thực thi job dài.

## 3. Vòng đời một quyết định phân quyền

```mermaid
flowchart LR
    C["Client / worker"]
    E["PEP: điểm thực thi"]
    P["PDP: policy evaluation"]
    D[("Role / relation / resource state")]
    X["Truy cập / thao tác"]
    K[("Decision cache có hạn")]
    A["Audit / metrics"]

    C --> E
    E -->|"Yêu cầu quyết định"| P
    P --> D
    P -->|"ALLOW/DENY + validity"| K
    K -->|"Chỉ khi còn phù hợp"| E
    P -->|"Quyết định mới"| E
    E -->|"ALLOW hợp lệ"| X
    E -.-> A
```

Sơ đồ mô tả một phương án có thể có cache. Không phải mọi hệ thống đều phải có PDP tách riêng. Khi PEP nhận lại quyết định cũ, cần kiểm tra các ràng buộc **subject/action/resource/context**, hạn hiệu lực, policy/resource version và tín hiệu thu hồi nếu kiến trúc có cơ chế đó.

Một quyết định là **kết quả của một lần đánh giá với những giả định cụ thể**, không phải quyền sở hữu vĩnh viễn. Ngay cả `DENY` cũng có thể trở nên cũ khi một grant mới được cấp. Cache `DENY` quá lâu thường gây lỗi chức năng; cache `ALLOW` quá lâu có thể gây **truy cập trái quyền**.

### 3.1. Các sự kiện làm mất giá trị quyết định cũ

| Thay đổi | Điều kiện ban đầu | Sau thay đổi | Hậu quả nếu vẫn dùng cache cũ |
| --- | --- | --- | --- |
| Thu hồi giảng viên khỏi lớp | Có quan hệ `grader_of(L)` | Quan hệ bị xóa | Tiếp tục đọc/sửa điểm ngoài quyền. |
| Tài liệu chuyển sang tenant B | Tài liệu thuộc tenant A | Owner/tenant mới | Quyền đọc cũ của tenant A còn tồn tại. |
| Kỳ chấm kết thúc | `status=OPEN` | `status=CLOSED` | Tiếp tục sửa điểm sau khi khóa. |
| Đổi chính sách xuất dữ liệu | Role có quyền export | Export cần phê duyệt mới | Truy xuất lượng lớn dữ liệu trái điều kiện. |
| Tài khoản bị khóa | Actor đang hoạt động | Actor `SUSPENDED` | Token cũ vẫn dùng nếu không kiểm tra trạng thái. |
| Thu hồi chia sẻ file | Share đang còn hiệu lực | Owner rút share | Link hoặc cache cho phép tiếp tục hoạt động. |
| Đổi resource version | Approval cho payload v3 | Nội dung sửa thành v4 | Worker thực hiện nội dung chưa được duyệt. |

Các sự kiện này khác nhau về độ nhạy. Một màn hình báo cáo công khai có thể chấp nhận dữ liệu cache trong thời gian ngắn, còn thay đổi tài khoản nhận tiền hay quyền quản trị có thể cần **đối chiếu mới với nguồn trạng thái có thẩm quyền trước khi thực thi**.

## 4. Security objective và giới hạn độ trễ thu hồi

**Không tin cache vô thời hạn** không đồng nghĩa có thể hứa thu hồi ngay lập tức trong mọi hệ thống phân tán. Cần xác định **revocation requirement** phù hợp từng loại quyền và phương pháp đo thực tế.

Ví dụ security objective:

> **OBJ-AUTHZ-01:** Mọi thao tác đọc hoặc cập nhật bài nộp phải áp dụng phân quyền theo chủ thể, hành động, tenant và quan hệ đang có hiệu lực. Sau khi thu hồi quyền giảng viên, hệ thống không chấp nhận thao tác mới ngoài giới hạn trễ thu hồi được phê duyệt; hành động nhạy cảm như công bố điểm phải kiểm tra điều kiện hiện tại tại điểm ghi.

Các tiêu chí nghiệm thu có thể gồm:

- Tất cả đường đọc/sửa/export đều gọi PEP hoặc cưỡng chế quyết định có hiệu lực tương đương.
- Mỗi quyết định cache có **phạm vi và hạn rõ**, không dùng `ALLOW` không hết hạn.
- Khi thay đổi role, quan hệ hoặc policy, có cơ chế invalidate/versioning hoặc thời hạn hiệu lực tối đa đã được đánh giá.
- Với thao tác nhạy cảm, không dựa vào một kết quả cũ không kiểm chứng để gây side effect.
- Khi PDP, relationship store hoặc cơ chế đồng bộ quyền lỗi, không tạo đường `allow_on_error`.
- Có phép thử đo **thời gian từ lúc thu hồi được xác nhận đến khi mọi đường truy cập liên quan từ chối**.

### 4.1. Hiểu đúng “thu hồi tức thời”

Nếu một token self-contained đã được phát với thời hạn 15 phút và dịch vụ chỉ kiểm tra chữ ký/thời hạn, role trong token thường giữ nguyên cho đến khi token hết hạn, **trừ khi** có cơ chế kiểm tra thêm (revocation list, policy version, introspection, phiên, v.v.). Vậy không thể vừa khẳng định “thu hồi trong vài giây” vừa triển khai theo cách chỉ kiểm `exp` và không có điểm đối chiếu khác.

Với mỗi loại quyền, phải nêu **mức đảm bảo thực tế**:

| Loại thao tác | Hướng thiết kế tham khảo | Điều cần xác nhận |
| --- | --- | --- |
| Xem nội dung công khai | Có thể dùng cache dài theo chính sách xuất bản và tính toàn vẹn | Nội dung thực sự được phép công khai hay chưa. |
| Xem dữ liệu cá nhân | Kiểm tra quyền theo tài nguyên; cache scope hẹp, hạn và invalidation thích hợp | Sau thu hồi, cache/user session còn đọc được bao lâu. |
| Sửa trạng thái bài nộp | Xác minh actor, quyền, trạng thái và version tại lúc ghi | Không tồn tại race làm sửa sau khi trạng thái khóa. |
| Công bố điểm / sửa chính sách IAM | Quyết định mới theo hành động, approval và nguồn dữ liệu có thẩm quyền | Tác động chỉ xảy ra sau khi guard hiện tại hợp lệ. |
| Batch export / tác vụ dài | Kiểm tra lúc tạo và kiểm soát lại trước khi chạy, có quy định xử lý khi bị thu hồi giữa chừng | Tác vụ đang chạy có bị hủy, dừng ở checkpoint hay được phép hoàn tất. |
| URL ký / capability | Phạm vi hẹp, hạn ngắn; thêm cơ chế thu hồi nếu yêu cầu | Đường dẫn đã phát còn dùng được tới khi nào. |

Các thời gian cụ thể phải do chủ sở hữu rủi ro/phần mềm quyết định, không có một TTL đúng cho tất cả.

## 5. Cache kết quả authorization: thiết kế để có thể hết hiệu lực

Cache giúp giảm lần gọi policy hoặc truy vấn quan hệ nhưng tạo nguy cơ **stale `ALLOW`**. Vấn đề không chỉ là TTL: *cache key*, nơi lưu, invalidation và sự kiện làm đổi quyền đều ảnh hưởng độ đúng.

### 5.1. Cache key phải đủ ngữ cảnh

Một thiết kế thiếu an toàn:

```python
# Pseudocode CÓ LỖ HỔNG: không dùng cho phân quyền.
def can_read(actor, document):
    key = f"authz:{actor.id}"
    if cache.contains(key):
        return cache.get(key)  # Có thể ALLOW cho mọi document!
    allowed = policy.evaluate(actor, "document:read", document)
    cache.put_forever(key, allowed)
    return allowed
```

Sai ở ba điểm: khóa cache chỉ xét actor, kết quả không có thời hạn, và không xem xét thay đổi quyền hoặc tài nguyên.

Một khóa mang đầy đủ bối cảnh *có thể* là:

```text
(subject_id,
 session_or_authority_version,
 tenant_id,
 action,
 resource_id,
 resource_authz_version,
 policy_version,
 relevant_context_fingerprint)
```

Không phải ứng dụng nào cũng cần đúng mọi trường; điều quan trọng là hai yêu cầu chỉ được dùng chung quyết định nếu **mọi điều kiện có ảnh hưởng đến kết quả đều tương đương và còn hiệu lực**. Các điều kiện như giờ thực hiện, tình trạng chia sẻ, thiết bị, số tiền hoặc quan hệ với đối tượng phải được giải quyết theo chính sách phù hợp, không thể tùy tiện bỏ khỏi cache key.

### 5.2. Chiến lược giữ cache đúng hiệu lực

| Chiến lược | Cách vận hành | Điểm cần cẩn trọng |
| --- | --- | --- |
| **TTL giới hạn** | Quyết định tự hết hạn, phải tính lại | Trễ thu hồi có thể gần bằng thời gian TTL còn lại; TTL dài không phù hợp quyền nhạy cảm. |
| **Invalidate theo sự kiện** | Khi role/share/resource đổi, phát event xóa quyết định liên quan | Event có thể mất, trễ, bị lặp hoặc đến sai thứ tự; cần cơ chế chữa lỗi đồng bộ. |
| **Policy/resource version** | Cache chỉ hợp lệ cho version đã đánh giá | Phải lấy/đồng bộ version đáng tin; version bị stale cũng làm mất tác dụng. |
| **Quyết định ngắn hạn kèm scope** | PDP trả thời hạn và phạm vi sử dụng cụ thể | Cần ràng buộc thực thi với đúng subject/action/resource, không mở rộng scope. |
| **Không cache quyết định rủi ro cao** | Đánh giá lại trước thao tác nhạy cảm | Tăng phụ thuộc/độ trễ; thiết kế dự phòng và fail securely. |
| **Cache `DENY` có kiểm soát** | Giảm tải cho các kiểm tra bị từ chối thường xuyên | Có thể khiến grant mới chưa dùng được; phân biệt độ trễ cấp quyền và thu hồi. |

**Có thể kết hợp** TTL ngắn với invalidation theo event và versioning. Sự kiện chỉ là tối ưu để thu hồi nhanh; **TTL tối đa** có thể đóng vai trò giới hạn trễ trong một số mô hình. Tuy nhiên, nếu cache hoặc thành phần PEP không tôn trọng TTL khi mất mạng, bảo đảm này không còn đúng.

### 5.3. Không được “gia hạn vô hạn” chỉ vì cache được truy cập thường xuyên

Một lỗi tinh vi: mỗi lần đọc một cache entry, hệ thống đặt lại TTL theo kiểu *sliding expiration*. Nếu actor liên tục gọi API, entry `ALLOW` có thể **không bao giờ hết hạn**, dù quyền gốc đã bị thu hồi.

Với kết quả authorization, thời hạn hiệu lực tối đa nên được xác định từ lúc **đánh giá hoặc phát hành** (hay từ dữ liệu quyền có thời hạn), không tự động gia hạn chỉ vì được dùng nhiều lần. Gia hạn cần một **lần kiểm tra lại thực sự**.

```text
decision_issued_at  = thời điểm xác minh quyền
decision_expires_at = thời điểm tối đa được phép dùng lại

Mỗi lần sử dụng:
  now < decision_expires_at ?
  subject/action/resource/context vẫn trùng ?
  policy/version và tín hiệu thu hồi còn hợp lệ ?
  Có điều kiện nghiệp vụ cần đối chiếu mới trước side effect ?

Nếu KHÔNG đáp ứng → đánh giá lại hoặc từ chối an toàn.
```

### 5.4. Cache phân tán và nhiều instance

Trong triển khai nhiều node, một instance có thể nhận event thu hồi trước node khác. Một số node có cache trong RAM, số khác dùng Redis; Gateway và backend cũng có thể lưu quyền ở hai nơi. Thiết kế cần **kiểm kê tất cả bản sao của quyết định** và kiểm tra khả năng đồng bộ.

Khi đo, phải gửi request qua **nhiều replica, nhiều region và mọi đường truy cập** sau sự kiện thu hồi. Một test chỉ gọi node vừa nhận invalidation không chứng minh toàn bộ dịch vụ đã hết dùng quyền cũ.

## 6. JWT, session, role và token: đừng đồng nhất hiệu lực xác thực với quyền hiện hành

### 6.1. Vấn đề “role nằm trong token”

Giả sử một JWT do identity provider phát lúc 08:00 có claim `role: "grader"` và hết hạn lúc 16:00. Lúc 09:00 người quản trị thu hồi role `grader`.

Nếu API chỉ xác minh chữ ký, issuer, audience, thời hạn, rồi cho phép `grade:update` dựa hoàn toàn vào claim cũ, người dùng có thể tiếp tục chấm điểm đến khi token hết hạn. **Token hợp lệ về mật mã** không có nghĩa **quyền được phản ánh trong token còn hợp lệ với quyết định hiện hành**.

Các lựa chọn tùy rủi ro và hạ tầng:

- Token thời hạn ngắn kết hợp chính sách thu hồi rõ; chấp nhận một **cửa sổ trễ hữu hạn** khi được phê duyệt.
- Opaque/reference token và introspection/kiểm tra phiên khi cần thu hồi chủ động.
- Session/role version được kiểm chứng ở backend, tăng version khi quyền bị thay đổi.
- Tách **xác thực** dựa trên token và **phân quyền theo đối tượng** lấy từ nguồn có thẩm quyền.
- Phát hiện và thu hồi session/credential khi có sự cố, đồng thời hạn chế hành động bằng scope.

Một số hạ tầng cung cấp cơ chế near-real-time để quản lý tín hiệu thay đổi, nhưng không nên giả định ứng dụng được bảo đảm thu hồi tức thời chỉ vì đã kết nối IdP. Cần đo đúng đường end-to-end.

### 6.2. Cookie session và cache role ở server

Session state trên server có thể dễ thu hồi hơn token self-contained nếu mọi request kiểm tra session store hoặc có cơ chế invalidation phù hợp. Nhưng một cookie được đánh dấu hết hạn hoặc một session record bị xóa **không tự bảo đảm** mọi instance, cache và WebSocket đang mở ngừng quyền ngay lập tức.

Cần kiểm tra việc logout, khóa tài khoản, reset mật khẩu, thay role và thu hồi thiết bị ảnh hưởng đến:

- Request HTTP mới.
- Kết nối duy trì lâu như WebSocket, gRPC stream.
- Background job được khởi tạo bằng danh tính đã xác thực.
- URL/capability đã phát cho tài nguyên bên ngoài.
- Token hoặc session ở nhiều client và khu vực.

### 6.3. Bảo mật theo hành động và step-up authentication

Một phiên đủ để **xem nội dung thông thường** có thể chưa đủ cho **đổi quyền quản trị, chuyển tiền hoặc xóa dữ liệu**. Chính sách có thể yêu cầu xác thực tăng cường (step-up/MFA) khi hành động nhạy cảm diễn ra, dù phiên đã được đăng nhập lâu.

Cần ràng buộc việc step-up với **chủ thể, hành động, thời gian và ngữ cảnh**; bằng chứng “đã dùng MFA một lần vài tháng trước” có thể không đáp ứng điều kiện của thao tác hiện tại.

## 7. Thay đổi tài nguyên: owner, tenant, trạng thái và version

Một policy có thể không đổi, người dùng có thể không đổi role, nhưng tài nguyên đã chuyển trạng thái. Đây là lý do cần tính **resource context** vào quyết định.

Ví dụ: người chấm chỉ được sửa bài khi `grading_status == "OPEN"`. Lúc kiểm tra, trạng thái là `OPEN`, nhưng trước khi ghi, trưởng bộ môn đóng kỳ chấm. Nếu code chỉ kiểm tra lúc mở màn hình rồi ghi trong request sau, điểm vẫn có thể bị sửa trái quy định.

### 7.1. Tách kiểm tra khi hiển thị UI và khi ghi dữ liệu

Giao diện có thể ẩn nút sửa khi bài đã khóa để người dùng hiểu trạng thái. Nhưng **backend phải kiểm tra lại tại thời điểm thực thi**. Một HTTP client tự tạo vẫn có thể gửi request cập nhật, ngay cả khi nút bị ẩn hoặc dữ liệu hiển thị đã quá hạn.

```python
# Pseudocode: minh họa phân quyền và cập nhật theo trạng thái hiện tại.
def update_draft_grade(actor, grade_id, new_score, expected_version):
    actor = verify_identity(actor)

    with db.transaction() as tx:
        grade = tx.get_grade_for_update(grade_id)

        if grade is None:
            raise NotFound()
        if not policy.can_edit_grade(actor, grade):
            raise Forbidden()
        if grade.status != "OPEN" or grade.version != expected_version:
            raise Conflict("grade is no longer editable")

        tx.update_grade(
            id=grade.id,
            new_score=new_score,
            expected_version=grade.version,
        )
```

Ví dụ dựa trên giả định transaction/locking phù hợp của database; code thực cần bảo vệ tenant, nguồn identity, mọi đường update, kiểm tra quyền riêng của người chấm và xử lý lỗi đúng. **Đọc rồi kiểm tra trong một request chưa tự động loại bỏ TOCTOU** nếu không ràng buộc trạng thái đã đọc với lúc ghi.

### 7.2. TOCTOU – Time of Check to Time of Use

**TOCTOU** là khoảng thời gian giữa lúc hệ thống xác minh điều kiện và lúc sử dụng tài nguyên. Nếu điều kiện có thể thay đổi giữa hai thời điểm, quyết định cũ có thể không còn hợp lệ.

```mermaid
sequenceDiagram
    participant A as Người chấm A
    participant API as Grade API
    participant DB as Database
    participant ADMIN as Quản trị lớp

    A->>API: Sửa điểm v5
    API->>DB: Đọc status=OPEN, owner/class
    DB-->>API: OPEN, v5
    ADMIN->>DB: Khóa kỳ chấm => CLOSED, v6
    API->>DB: Cố ghi v5
    DB-->>API: Từ chối nếu guard version/status nguyên tử
    API-->>A: Conflict / denied
```

Các biện pháp thường dùng:

- **Cập nhật có điều kiện**: chỉ ghi nếu `status`, `version`, tenant hoặc owner còn đúng theo quy tắc.
- **Transaction và khóa phù hợp**: bảo đảm điều kiện kiểm tra không bị thay đổi trước side effect trong miền database được kiểm soát.
- **Optimistic concurrency**: kiểm tra `expected_version` hoặc compare-and-swap; nếu version đã đổi thì retry bằng quyết định mới hoặc từ chối.
- **Snapshot/approval binding**: phê duyệt gắn với bản nội dung, revision và phạm vi; không dùng approval cũ cho payload mới.
- **Idempotency và đối soát**: khi side effect nằm ở hệ thống bên ngoài transaction, có cơ chế chống thực thi trùng và kiểm tra kết quả.

Không có một transaction database đơn lẻ bảo đảm nguyên tử trên mọi API và đối tác bên ngoài. Với giao dịch có tác động không thể đảo ngược, phải xác định rõ **điểm cam kết** và giới hạn của bảo đảm thu hồi.

## 8. Tác vụ bất đồng bộ, queue, scheduler và retry

**Authorization tại lúc tạo job** không bảo đảm job vẫn được phép **tại lúc thực thi**. Giữa hai thời điểm, actor có thể bị thu hồi quyền, dữ liệu thay owner, policy đổi hoặc người dùng hủy yêu cầu.

Ví dụ luồng xuất bảng điểm:

```mermaid
flowchart LR
    U["Giảng viên yêu cầu export"]
    API["API: kiểm tra quyền tạo job"]
    JOB[("Job có subject, action, scope, revision")]
    Q[("Queue")]
    W["Export Worker: kiểm tra trạng thái + policy hiện hành"]
    DB[("Grade Store")]
    OUT[("Private export output")]

    U --> API --> JOB --> Q --> W
    W -->|"Chỉ khi quyền còn hợp lệ"| DB
    W --> OUT
```

Một thiết kế tham khảo:

1. **Lúc tạo:** xác minh người yêu cầu có quyền tạo tác vụ, giới hạn tenant/tài nguyên và ghi nhận scope bất biến vào job record.
2. **Lúc nhận:** worker xác minh nguồn event, đọc lại job từ nguồn tin cậy, kiểm tra trạng thái `ACTIVE` và không tin scope tự khai trong queue.
3. **Trước side effect:** đối chiếu policy, trạng thái tài nguyên, thời hạn và quyền tương ứng theo yêu cầu rủi ro đã đặt.
4. **Trong tác vụ dài:** dùng checkpoint/chia lô và quy tắc tái kiểm tra khi một job có thể kéo dài đáng kể hoặc thay đổi quyền ảnh hưởng dữ liệu đang xử lý.
5. **Khi bị thu hồi/hủy:** đánh dấu job, không tạo batch mới và xử lý đầu ra tạm theo chính sách.
6. **Khi retry:** giữ idempotency, version và kiểm tra lại nếu điều kiện ủy quyền đã thay đổi; không reuse một `ALLOW` cũ vô thời hạn.

### 8.1. Chính sách đối với job đang chạy phải được xác định rõ

Không có một chính sách “tự động hủy mọi việc” phù hợp tất cả. Ví dụ:

- Với job tạo báo cáo cá nhân chưa có side effect bên ngoài, có thể **dừng các chunk chưa xuất** khi quyền bị thu hồi.
- Với giao dịch tài chính đã xác nhận với đối tác, thu hồi quyền sau thời điểm cam kết có thể **không đảo ngược tác động**; cần quy trình đối soát/điều chỉnh.
- Với workflow phê duyệt, approval có thể được xem như một quyết định có giá trị ràng buộc **snapshot/version** được duyệt, thay vì một quyền vô điều kiện cho mọi payload mới.
- Với tác vụ sao lưu/khôi phục khẩn cấp, cần định nghĩa quyền của executor, thời hạn và luồng break-glass riêng.

Yêu cầu là **nêu rõ thời điểm tái kiểm tra và điều gì xảy ra khi quyền đổi**, không cố gắng áp một luật chung không xét nghiệp vụ.

### 8.2. Sự kiện queue không tự mang thẩm quyền

Một message `ExecuteExport` có thể chứa `approved=true` hoặc `requested_by=user123`. Đây chỉ là dữ liệu đầu vào nếu chưa được xác thực và kiểm tra ngữ cảnh. Worker không nên dựa riêng vào event để quyết định quyền. Cần kiểm tra publisher identity/ACL, job record, scope và các điều kiện hiện hành.

Queue thường giao message ít nhất một lần; **retry hoặc event lặp** không được làm quyền cũ tồn tại mãi hoặc tạo tác động lặp. Số lần gửi message và số side effect cần được đo riêng.

## 9. URL ký, capability và quyền chia sẻ đã phát

Một **signed URL** hoặc bearer capability là một cách cấp quyền hữu hạn: người có giá trị hợp lệ được thực hiện hành động trong **phạm vi và thời gian đã phát hành**. Tại thời điểm phát link, hệ thống có thể kiểm tra owner, tenant và quyền chia sẻ; nhưng sau khi phát, nơi lưu trữ có thể chỉ kiểm tra chữ ký/hạn mà không hỏi lại quyền của người tạo.

Ví dụ: người dùng A có quyền đọc file F, được cấp URL tồn tại 30 phút. Năm phút sau, owner thu hồi quyền của A. Nếu URL vẫn còn hợp lệ và backend lưu trữ không hỗ trợ revocation theo phiên/link, A hoặc người được chia sẻ URL có thể tiếp tục tải file **trong cửa sổ hiệu lực còn lại**.

Điều này **không nhất thiết là lỗi implementation** nếu mô hình bảo mật chấp nhận capability có thời hạn và rõ ràng thông tin được chia sẻ. Nhưng nếu yêu cầu là **thu hồi quyền đọc gần như ngay lập tức**, chỉ đặt chữ ký/hạn dùng không đủ; cần thiết kế kiểm tra bổ sung.

### 9.1. Các lựa chọn với link/capability

| Cách làm | Lợi ích | Giới hạn |
| --- | --- | --- |
| URL ký ngắn hạn và scope hẹp | Dễ phân phối, giảm thời gian lộ | Không thu hồi ngay nếu nơi nhận chỉ kiểm `expiry`. |
| Download qua API proxy kiểm tra quyền | Có thể tái đánh giá theo request | Tăng tải, độ trễ và chi phí băng thông. |
| Per-object/per-version token hoặc metadata check | Có thể ràng buộc quyền với version trạng thái | Phụ thuộc khả năng kiểm chứng và đồng bộ của nơi tải. |
| Thu hồi/rotate credential ký theo phạm vi nhỏ | Có thể vô hiệu link thuộc phạm vi tương ứng | Ảnh hưởng cả link hợp lệ dùng chung khóa; phải đánh giá bán kính ảnh hưởng. |
| Định nghĩa chính sách chia sẻ bearer rõ ràng | Người dùng hiểu việc gửi link cũng là cấp quyền | Không phù hợp nếu dữ liệu phải ràng buộc với danh tính sau phát hành. |

Để giảm rò rỉ, không ghi nguyên URL ký hoặc token vào log, không đặt link trong URL truy cập trung gian không cần thiết và giới hạn thời hạn theo mục đích. **Không được hứa “rút quyền là link hết tác dụng tức thì” nếu không có cơ chế thực sự thực thi được**.

## 10. Fail securely khi không xác minh được quyền hiện tại

Một lời giải sai cho vấn đề cache stale là: “Nếu policy server không phản hồi, dùng kết quả `ALLOW` gần nhất để tránh downtime.” Điều này có thể biến sự cố vận hành thành **cửa sổ truy cập trái quyền không giới hạn**.

Nguyên tắc xử lý:

- Nếu đã có **quyết định còn trong hiệu lực được thiết kế và chấp nhận**, hệ thống có thể dùng theo đúng phạm vi; không tự kéo dài thời hạn.
- Nếu quyết định **hết hạn hoặc ngữ cảnh đã đổi**, phải kiểm tra lại bằng nguồn đáng tin; nếu không thể xác minh, thao tác nhạy cảm **không được thực hiện**.
- Nếu không thể đọc trạng thái tài nguyên, không coi điều kiện `status == OPEN` là đúng.
- Nếu bản ghi quyền bị thiếu hoặc bị lỗi, không chuyển từ `UNKNOWN` sang `ALLOW`.
- Lỗi phải có tín hiệu vận hành, thời gian chờ và hướng phục hồi; không tiết lộ tài nguyên ngoài quyền hoặc secret trong thông báo lỗi.

### 10.1. Chính sách fallback nên được viết thành bảng

| Sự kiện | Phản ứng an toàn | Phản ứng không nên dùng |
| --- | --- | --- |
| PDP timeout khi sửa quyền quản trị | Từ chối/đánh dấu tạm không khả dụng, cảnh báo và retry có giới hạn | Dùng `ALLOW` cũ chưa kiểm chứng. |
| Không lấy được trạng thái bài đã khóa hay chưa | Không thực hiện thay đổi | Giả định `OPEN`. |
| Cache `ALLOW` hết hạn khi dịch vụ offline | Đánh giá lại hoặc từ chối tính năng phụ thuộc | Gia hạn cache vô thời hạn. |
| Policy update event bị mất | Đảm bảo giới hạn hợp lệ bằng TTL/version hoặc recheck; điều tra | Tiếp tục tin cache không giới hạn. |
| Token được xác thực nhưng actor đã bị vô hiệu tại nguồn | Áp cơ chế revocation/phiên đã thiết kế theo mục tiêu thu hồi | Chỉ nhìn `exp` dù cam kết thu hồi sớm. |
| Job nền nhận message với version sai | Từ chối/reload job và đánh giá lại | Thực thi payload từ message. |

Fail securely không có nghĩa phải ngừng **mọi chức năng**. Hệ thống có thể tiếp tục phục vụ nội dung công khai hoặc tính năng không phụ thuộc quyền nhạy cảm, thông báo tính năng khác tạm không khả dụng và phục hồi phụ thuộc an toàn. Phải phân loại rõ **an toàn của thao tác** và **availability của dịch vụ**.

## 11. Kiến trúc API mẫu: kiểm tra quyền hiện hành thay vì boolean cũ

Một hệ thống học tập đa tenant có `Grade API`, `Authorization Service`, `Grade Database` và `Export Worker`. Hãy so sánh hai phương án.

### 11.1. Anti-pattern: lưu `can_edit` trong phiên

```python
# Pseudocode CÓ LỖ HỔNG: quyền được tính lúc login rồi giữ mãi.
def login(user):
    session["can_edit_grades"] = user.has_role("grader")

def update_grade(user, grade_id, score):
    if session["can_edit_grades"]:
        grade_store.update_any(grade_id, score)
```

Vấn đề:

- `can_edit_grades` không gắn tenant, lớp, bài hay trạng thái.
- Đổi role sau login không ảnh hưởng session boolean.
- Tài nguyên có thể chuyển owner hoặc bị khóa.
- Không có điểm kiểm tra quyền tại lúc dùng tài nguyên.
- `update_any` có thể dùng quyền database quá rộng, tạo đường truy cập chéo phạm vi.

### 11.2. Contract cho quyền có hiệu lực

```text
Subject: actor identity + trạng thái có thể thu hồi
Action: grade:update_draft
Resource: grade_id + tenant_id + class_id + status + authz_version
Context: phiên, thời gian, quan hệ được phân công, policy version
Decision: ALLOW | DENY | INDETERMINATE

Chỉ được ghi nếu:
  actor có quyền tại thời điểm thao tác
  AND grade thuộc tenant được phép
  AND actor được phân công lớp tương ứng
  AND grade.status == OPEN
  AND version chưa thay đổi ngoài dự kiến
```

### 11.3. Pseudocode tham khảo

```python
# Minh họa kiểm soát logic, không phải triển khai production.
def update_grade(actor, grade_id, expected_version, new_score):
    actor = identity.verify_current_actor(actor)
    if actor is None:
        raise Unauthorized()

    with database.transaction() as tx:
        grade = tx.load_for_update(grade_id)
        if grade is None:
            raise NotFound()

        decision = authorization.evaluate(
            actor=actor,
            action="grade:update_draft",
            resource=grade,
            context={"policy_version": policy.current_version()},
        )
        if decision != "ALLOW":
            raise Forbidden()

        if grade.status != "OPEN":
            raise Conflict("grading closed")
        if grade.version != expected_version:
            raise Conflict("stale grade revision")

        tx.update_if_version(
            grade_id=grade.id,
            expected_version=grade.version,
            score=new_score,
        )
        tx.audit("grade:update_draft", actor.id, grade.id)
```

**Giới hạn:** nếu policy/quan hệ có thể đổi đồng thời bên ngoài transaction, khóa trên bản ghi `grade` **không tự khóa quan hệ phân quyền trong hệ thống khác**. Với thao tác đặc biệt nhạy cảm, cần thiết kế consistency/authorization version, cơ chế fencing, quy tắc checkpoint hoặc đồng bộ phạm vi liên quan. Pseudocode thể hiện ranh giới quyết định, không bảo đảm nguyên tử giữa nhiều dịch vụ.

**Phân quyền vẫn phải được áp dụng ở mọi đường**: batch update, GraphQL mutation, import, tool hỗ trợ, worker và endpoint nội bộ. Giải quyết cache ở API chính nhưng bỏ sót `/admin/grades/bulk` không đáp ứng complete mediation.

## 12. Kiểm thử thu hồi quyền và trạng thái thay đổi

Bài kiểm thử quan trọng nhất không chỉ hỏi “user không có quyền từ đầu có bị chặn không?”, mà còn hỏi **“user vừa có quyền, quyền bị thu hồi, và hệ thống từ chối như thế nào trên mọi đường?”**

### 12.1. Ma trận kiểm thử

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| `CM-01` | Người chấm có grant hợp lệ sửa điểm nháp của lớp mình | Thành công theo điều kiện đã định và audit đầy đủ. |
| `CM-02` | Người chấm bị thu hồi khỏi lớp, vẫn dùng access token cũ | Request mới bị từ chối trong giới hạn trễ thu hồi đã quy định. |
| `CM-03` | API ở replica A nhận invalidation, replica B chưa nhận | Không vượt quá bảo đảm thu hồi end-to-end của hệ thống. |
| `CM-04` | Quyền đọc tài liệu đã được cache, tài liệu chuyển sang tenant khác | Không cho dùng `ALLOW` theo tenant cũ. |
| `CM-05` | Người dùng chuyển lớp/dự án sau khi đã được mở giao diện | Nút UI cũ không tạo quyền; backend kiểm tra lại. |
| `CM-06` | Bài thi bị khóa giữa bước xem và bước cập nhật | Không có bản ghi được sửa sau khi điều kiện khóa có hiệu lực. |
| `CM-07` | Role trong JWT còn hạn, user bị khóa tại identity store | Chính sách thu hồi có hiệu lực theo mục tiêu đã đặt; không tuyên bố thành công chỉ vì token hết hạn cuối ngày. |
| `CM-08` | Policy thêm điều kiện approval cho bulk export | Cache cũ không cho thực hiện xuất thiếu approval sau giới hạn đã định. |
| `CM-09` | Cache key thiếu resource/tenant; user đổi tài nguyên | Test phát hiện dùng nhầm quyết định; hệ thống từ chối sai phạm vi. |
| `CM-10` | Cache hit liên tục khi quyền đã bị thu hồi | TTL không được gia hạn mãi do truy cập; cache hết hiệu lực đúng lúc. |
| `CM-11` | Event invalidation bị trễ hoặc mất | TTL/version/recheck giữ bảo đảm đã cam kết hoặc fail an toàn khi không thể bảo đảm. |
| `CM-12` | PDP lỗi đúng khi cần quyết định mới | Không tự cho phép bằng quyền cũ hết hạn; có cảnh báo vận hành. |
| `CM-13` | Job xuất dữ liệu được tạo trước thu hồi, chạy sau thu hồi | Bị từ chối/dừng theo chính sách thực thi đã định, không âm thầm dùng grant cũ. |
| `CM-14` | Job đang chạy bị hủy ở checkpoint | Không tiếp tục tạo batch mới ngoài phạm vi được phép; xử lý đầu ra tạm phù hợp. |
| `CM-15` | Queue lặp event với cùng job/version | Không tạo side effect lặp hoặc bỏ qua lần kiểm tra quyền cần thiết. |
| `CM-16` | Link ký cho file bị thu hồi share | Hành vi đúng với chính sách capability: bị chặn theo cơ chế revocation hoặc chỉ tồn tại đến hạn đã chấp nhận. |
| `CM-17` | Admin đã mất role nhưng kết nối WebSocket vẫn mở | Các hành động nhạy cảm mới bị kiểm tra theo mức hiệu lực mới. |
| `CM-18` | Actor đổi tenant nhưng client gửi `tenant_id` cũ | Quyền được xác minh từ nguồn tin cậy, không lấy session/cache sai phạm vi. |
| `CM-19` | SoD: checker bị thu hồi quyền trước khi phê duyệt | Không ký duyệt hợp lệ chỉ vì trước đó có `ALLOW`. |
| `CM-20` | Export qua đường API phụ dùng cache của endpoint chính | Quyền và điều kiện trên tài nguyên/loại action được cưỡng chế đầy đủ. |

### 12.2. Test theo trục thời gian

Một phép thử nên ghi rõ **các mốc và nguồn quan sát**:

```text
t0  : cấp quyền grade:read_assigned cho A với class-L
t1  : A đọc bài của class-L thành công; cache có thể được tạo
t2  : người có thẩm quyền thu hồi grant của A
t3  : hệ thống ghi nhận đã commit thay đổi quyền
t4  : A liên tục gửi read/update/export qua các replica khác nhau
t5  : các đường liên quan đều DENY theo policy
lag : t5 - t3  (có ghi phương pháp đo và độ bất định)
```

Không đồng nhất **thời điểm yêu cầu thu hồi được gửi** với **thời điểm hệ thống xác nhận đã ghi nhận thu hồi**. Để báo cáo trung thực, hãy nêu điểm bắt đầu đo (commit/quyền đã đổi tại nguồn), số lần lặp, môi trường, số replica và các đường được thử. Nếu vẫn có request được phép sau thời điểm giới hạn, phải điều tra cache, replication, token/session và worker.

### 12.3. Negative tests phải kiểm tra side effect

Ví dụ khi một update điểm bị từ chối, không chỉ kiểm tra HTTP `403` hoặc `409`; kiểm tra cả:

- Bản ghi điểm không đổi.
- Version không bị tăng bởi thao tác không có quyền.
- Không có event `GradePublished` hoặc command queue gây hiệu ứng.
- Không tạo URL export hoặc bản sao dữ liệu.
- Audit ghi nhận từ chối/lỗi đúng loại nhưng không tiết lộ thông tin cá nhân.
- Retry/job đến muộn không tiếp tục thực hiện thao tác trái quyền.

Một ứng dụng trả lỗi cho client nhưng đã ghi một phần vào database hoặc queue vẫn **không đạt** bài kiểm thử.

## 13. Đo hiệu quả và chi phí của tái kiểm tra quyền

Tái đánh giá quyền theo tài nguyên/phiên bản có thể thêm truy vấn hoặc network hop. Mục tiêu vận hành là **giữ điều kiện bảo mật, giảm chi phí thực thi**, không bỏ cơ chế cần thiết để có latency đẹp.

| Chỉ số | Cách đo | Giá trị đối với thiết kế |
| --- | --- | --- |
| **Revocation propagation lag** | Từ commit thu hồi tại nguồn đến lần cuối hệ thống còn cho phép trên các đường đã thử | Kiểm tra mục tiêu thu hồi được thỏa hay chưa. |
| **Decision-cache hit rate** | Hit/miss theo subject/action/resource và lớp kiểm soát | Tối ưu tải, phát hiện xu hướng dùng cache quá mức. |
| **Expired/stale decision rejection** | Số lần cache hoặc token bị loại do hết hạn/version sai | Xác nhận cơ chế hết hiệu lực có hoạt động. |
| **Policy evaluation latency p95/p99** | Histogram tại PEP/PDP theo đường nghiệp vụ | Phát hiện phụ thuộc làm tăng tail latency. |
| **PDP/relationship-store errors** | Timeout, denied vì không xác minh được, retry | Xác định điểm lỗi và mức ảnh hưởng khả dụng. |
| **Cross-tenant negative-test coverage** | Số đường API/job/export có test đúng phạm vi | Đo độ bao phủ complete mediation. |
| **Authorization drift** | Chênh lệch policy giữa replica/version, thời gian đồng bộ | Phát hiện các node giữ quyết định cũ. |
| **Số lần truy cập sau thu hồi** | Request/side effect được phép ngoài giới hạn đã đặt | Chỉ số rủi ro ưu tiên cao. |
| **Cost per 1.000 decisions** | CPU, truy vấn, thời gian, storage, tác động cache | Lập kế hoạch năng lực và chi phí. |

### 13.1. Ví dụ so sánh thiết kế (dữ liệu giả định)

Một service có p95 thời gian phản hồi **120 ms** khi cache role vô thời hạn. Sau khi thêm versioning và tái đánh giá theo object, p95 là **138 ms**; tăng **18 ms**, tương đương **15%** so với baseline. Test thu hồi cho thấy trước đây quyền cũ có thể tồn tại đến khi session hết hạn sau nhiều giờ; thiết kế mới đáp ứng giới hạn do nhóm đặt trong điều kiện thử.

Báo cáo cần có **cả hai mặt**: độ trễ tăng nhưng rủi ro dùng quyền cũ giảm. Nếu latency vượt SLO, có thể cải thiện bằng kết nối tái sử dụng, batch policy, giảm query thừa, policy/data co-location và cache có giới hạn được kiểm chứng. **Không nên quay lại `ALLOW` vô thời hạn** như một cách tối ưu.

Không suy luận độ trễ thu hồi production chỉ từ một lần test trên một instance; phải kiểm chứng với nhiều node/region, tải cao điểm và các đường bất đồng bộ theo yêu cầu.

## 14. Quy trình thiết kế kiểm soát authorization không bị cũ

### Bước 1. Liệt kê tài sản và hành động cần quyền hiện hành

Tách đọc nội dung công khai, đọc dữ liệu cá nhân, sửa tài nguyên, xuất dữ liệu hàng loạt, cấp quyền, phê duyệt, vận hành production và hành động không thể đảo ngược. Đánh giá tác động khi một `ALLOW` cũ vẫn tồn tại.

### Bước 2. Lập bản đồ nguồn quyền và ranh giới tin cậy

Xác định nơi phát token, session, role, quan hệ user–resource, tenant, trạng thái nghiệp vụ và policy version. Vẽ client → Gateway → API → PDP → database/storage, cả queue, worker, export, signed URL, webhook và đường quản trị.

### Bước 3. Xác định điểm cưỡng chế và thời điểm sử dụng

Với mỗi action, đặt PEP tại vị trí có đủ ngữ cảnh. Tài nguyên và trạng thái phải được xác minh theo dữ liệu hiện tại hoặc snapshot/version được chính sách chấp nhận. Không dựa vào giao diện, middleware login hoặc một cache không xác minh.

### Bước 4. Quy định freshness và revocation requirement

Chọn mức trễ thu hồi chấp nhận được cho từng loại action, cách thu hồi token/link, điều kiện dùng cache và hành vi đối với job đang chạy. Ghi rõ **điểm bắt đầu tính thời gian thu hồi** và các đường chịu cam kết.

### Bước 5. Thiết kế cache/phiên với hiệu lực hữu hạn

Dùng cache key đúng subject/action/resource/context, thời hạn tuyệt đối, invalidation/versioning khi cần. Loại bỏ stale session role hoặc ràng buộc role/version theo nguồn có thẩm quyền. Định nghĩa fallback an toàn khi không thể lấy quyết định mới.

### Bước 6. Giải quyết concurrency và side effect

Gắn cập nhật với trạng thái và version, dùng transaction/conditional write ở nơi có thể, kiểm tra lại trước lúc executor gây hiệu ứng và xử lý retry/idempotency. Với side effect ngoài transaction, xây quy trình đối soát và chính sách thu hồi giữa chừng.

### Bước 7. Viết kiểm thử theo chuỗi “có quyền → thu hồi → dùng lại”

Test request trực tiếp, nhiều replica, nhiều đường API, hàng đợi, link ký, WebSocket và trạng thái đổi tenant. Chèn lỗi PDP/invalidation; xác nhận không có đường cho phép ngoài điều kiện đã nêu. Dùng môi trường kiểm soát và dữ liệu giả.

### Bước 8. Theo dõi sau triển khai và review khi thay đổi kiến trúc

Quan sát latency, mismatch policy, stale decisions, sự kiện thu hồi và request bị từ chối. Khi thêm tenant, service, cache, batch endpoint, vendor hoặc credential format, cần đánh giá lại revocation windows và trust boundaries **trước khi triển khai**.

## 15. Bài tập thực hành: quyền tải bài nộp và export theo lớp

Một nền tảng có `Submission API`, `Authorization Service`, `Submission Store`, `Export Queue`, `Export Worker` và một endpoint tạo URL được ký. Mỗi lớp thuộc một tenant; giảng viên được phân công lớp có quyền xem bài nộp và có thể export nếu được cấp quyền riêng.

Thiết kế hiện tại có các đặc điểm:

- Khi giảng viên đăng nhập, API ghi `is_grader=true` vào session và không kiểm tra lại tới lần đăng nhập tiếp theo.
- Policy cache dùng khóa `user_id` và `course_id`, không phân biệt action export với read.
- Khi người quản lý rút quyền giảng viên, chỉ instance A nhận event invalidation; instance B giữ entry cũ.
- Export Worker chỉ kiểm tra `approved_at` từ message được phát lúc tạo job, không đọc lại job record hoặc quyền.
- Một URL ký tải file có hạn 24 giờ; sản phẩm hứa rằng chủ sở hữu thu hồi chia sẻ sẽ ngăn truy cập ngay.
- Khi Authorization Service lỗi, API tự trả `ALLOW` từ entry gần nhất, không giới hạn thời gian.

**Yêu cầu:**

1. Xác định tối thiểu sáu nguyên nhân tạo stale authorization hoặc đường bypass.
2. Viết một security objective cho quyền đọc sau thu hồi và một objective riêng cho tác vụ export.
3. Thiết kế cache key, thời hạn và invalidation/versioning phù hợp; giải thích điểm không thể bảo đảm nếu event thất lạc.
4. Xác định hành vi khi job đã được tạo nhưng quyền bị thu hồi trước lúc worker chạy.
5. Chỉ ra mâu thuẫn giữa lời hứa thu hồi URL ngay và URL ký 24 giờ hiện tại; nêu ít nhất hai phương án giải quyết.
6. Viết một positive test, ba negative tests, một failure test, một concurrency test và cách đo thời gian thu hồi qua nhiều instance.

### Gợi ý giải đáp

| Vấn đề | Cải tiến cần xét | Bằng chứng |
| --- | --- | --- |
| Role chỉ được tính lúc login | Có cơ chế kiểm chứng quyền hiện hành với phiên/role version phù hợp | Token/session cũ không duy trì quyền ngoài giới hạn thu hồi đã đặt. |
| Cache key thiếu action/resource | Gắn subject, tenant, action, resource và điều kiện/phiên bản cần thiết | Quyền đọc một bài không cho phép export bài khác. |
| Invalidation chỉ đến một instance | TTL hữu hạn, cơ chế đồng bộ/versioning và giám sát nhiều replica | Kiểm tra sau thu hồi qua tất cả instance/region liên quan. |
| Worker tin message cũ | Đối chiếu job record, scope, phiên bản và quyền tại lúc chạy theo chính sách | Job bị thu hồi không tiếp tục xuất dữ liệu trái quyền. |
| URL ký còn hiệu lực 24 giờ | Dùng TTL ngắn hơn hoặc proxy/check tại đường tải, hoặc thay đổi lời hứa sản phẩm phù hợp | Kiểm tra link sau khi rút share theo semantics thật. |
| Lỗi policy dùng `ALLOW` cũ | Dùng kết quả cache chỉ khi còn hiệu lực đã quy định; hết hạn thì từ chối thao tác nhạy cảm | PDP timeout không tạo tác vụ hoặc trả dữ liệu trái quyền. |

**OBJ-READ-01** (minh họa): *Đối với bài nộp riêng tư, mọi đường đọc phải xác minh tenant và quan hệ được cấp; việc thu hồi quan hệ chấm bài có hiệu lực trên các đường truy cập theo giới hạn thời gian được phê duyệt, không phụ thuộc phiên đăng nhập cũ.*

**OBJ-EXPORT-01** (minh họa): *Mọi yêu cầu export cần permission riêng, scope theo lớp/tenant, và một job chỉ thực thi khi còn thỏa điều kiện ủy quyền tại thời điểm được phép thực hiện; việc retry không dùng approval cũ cho payload/version khác.*

**Ví dụ kiểm thử:**

- **Positive:** giảng viên có quan hệ và permission hợp lệ đọc/export trong scope.
- **Negative 1:** sau thu hồi, dùng access token cũ để tải bài.
- **Negative 2:** dùng `ALLOW` cached cho `read` để gọi `export`.
- **Negative 3:** yêu cầu từ tenant A sử dụng ID của tài liệu tenant B.
- **Failure:** PDP timeout sau TTL, API không tiếp tục `ALLOW`.
- **Concurrency:** bài bị chuyển sang trạng thái khóa giữa lúc kiểm tra và lúc ghi; thao tác phải bị chặn bằng version/guard phù hợp.
- **Measurement:** gửi yêu cầu liên tục qua instance A, B và các endpoint/export khác sau thời điểm commit thu hồi; ghi thời điểm cuối có `ALLOW`, thời điểm đầu tất cả đường bị `DENY` và mức bất định của phép đo.

Không có một thiết kế cache/link nào phù hợp mọi tổ chức. Đáp án đúng phải **phù hợp security objective, biểu diễn thật chính sách về thời gian và được kiểm chứng cả đường đồng bộ lẫn bất đồng bộ**.

## 16. Checklist rà soát “Không tin kết quả authorization cũ vô thời hạn”

- [ ] Phân biệt rõ xác thực danh tính và phân quyền hiện hành trên từng đối tượng/hành động.
- [ ] Tài sản, trust boundary và đường truy cập nhạy cảm đã được liệt kê, bao gồm API phụ, admin, cache và worker.
- [ ] Có PEP tại mọi lần dùng dữ liệu hoặc thực hiện side effect quan trọng; không chỉ kiểm tra khi login/UI.
- [ ] Quyết định `ALLOW` được gắn với subject, action, resource, tenant, context và phiên bản điều kiện liên quan.
- [ ] Không có decision cache cho phép vô thời hạn hoặc sliding TTL gia hạn mà không tái đánh giá.
- [ ] Có chính sách rõ cho TTL, invalidation, policy/resource version và trường hợp event thu hồi đến trễ/mất.
- [ ] Phải phân biệt token còn hạn với role/permission còn hiệu lực; mục tiêu revocation tương thích cơ chế thật.
- [ ] Thay đổi owner, tenant, trạng thái workflow và policy có thể làm quyền cũ hết hiệu lực.
- [ ] Các thao tác ghi nhạy cảm có kiểm soát race/TOCTOU bằng transaction, version/conditional write hoặc cơ chế tương đương.
- [ ] Job và queue kiểm tra đúng nguồn dữ liệu có thẩm quyền trước khi thực thi; retry không kéo dài quyền cũ vô hạn.
- [ ] Đối với stream và kết nối lâu, có điểm kiểm tra lại hành động/phiên khi phù hợp.
- [ ] URL ký/capability có scope/hạn rõ, lời hứa thu hồi phù hợp khả năng hạ tầng.
- [ ] Lỗi PDP, quan hệ hoặc dịch vụ đồng bộ quyền không biến thành `ALLOW` không có hiệu lực.
- [ ] Có test quyền hợp lệ, thu hồi, dùng token cũ, stale cache, nhiều replica, lỗi phụ thuộc, concurrency và side effect.
- [ ] Có theo dõi revocation lag, policy version drift, cache hit/miss, latency và lỗi vận hành.
- [ ] Rủi ro còn lại, chủ sở hữu, giới hạn trễ thu hồi và bằng chứng kiểm tra được ghi nhận trước phát hành.

**Kết luận:** Complete mediation không có nghĩa “cứ gọi policy service nhiều lần là an toàn”, mà nghĩa là **không có lần sử dụng tài sản nhạy cảm nào dựa vào một quyền đã mất hiệu lực**. Cache, JWT, session, job và URL ký đều có ích nếu được giới hạn đúng phạm vi, thời gian và ngữ cảnh; chúng trở thành rủi ro khi biến quyết định `ALLOW` cũ thành đặc quyền vô hạn. Thiết kế tốt gắn kiểm tra quyền với nơi sử dụng tài nguyên, xử lý race và lỗi theo hướng an toàn, đồng thời đo được bảo đảm thu hồi mà hệ thống thực sự cung cấp.
