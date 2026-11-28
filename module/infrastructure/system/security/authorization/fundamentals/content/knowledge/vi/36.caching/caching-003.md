# Cache TTL — Thời gian sống của bộ nhớ đệm trong hệ thống phân quyền

> **Chương:** Caching  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nền tảng phân quyền theo chủ thể, hành động, tài nguyên và ngữ cảnh; phân biệt xác thực với quyết định cấp quyền; áp dụng RBAC, ABAC, quyền cấp đối tượng và tenant tại server, cùng quản lý chính sách, kiểm toán và kiểm thử truy cập.

**TTL (Time To Live)** là khoảng thời gian một mục trong cache được phép tồn tại trước khi bị xem là hết hạn. TTL giúp giới hạn tuổi dữ liệu lưu đệm, nhưng **không tự bảo đảm dữ liệu còn đúng, quyết định phân quyền còn hợp lệ hoặc quyền vừa bị thu hồi được áp dụng ngay**. Khi cache chứa quyền truy cập, chọn TTL trở thành một quyết định bảo mật: phải cân bằng độ trễ, khả năng chịu tải, mức độ nhạy cảm và thời gian thu hồi quyền được chấp nhận.

Giả sử An là nhân viên của tenant A, được phép đọc báo cáo tài chính `report_57`. Ở 09:00, ứng dụng tính quyết định `allow` và cache trong 10 phút. Lúc 09:01, quản trị viên thu hồi quyền của An. Nếu API tiếp tục tin cache `allow` đến 09:10, An có thể xem báo cáo thêm gần chín phút. Với báo cáo công khai hoặc dữ liệu ít nhạy cảm, một thời gian chậm đồng bộ có thể được chấp nhận theo chính sách tổ chức; với dữ liệu nhạy cảm, hành vi đó có thể vi phạm yêu cầu thu hồi quyền.

Bài này giải thích cách hiểu, tính toán, thiết kế, triển khai và kiểm thử TTL cho **cache dữ liệu**, **cache quyết định phân quyền**, **cache thuộc tính dùng trong RBAC/ABAC** và **HTTP/CDN cache**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt TTL, thời gian hết hạn tuyệt đối, thời gian nhàn rỗi, thời hạn cache HTTP và thời hạn hiệu lực của thông tin cấp quyền.
2. Giải thích tại sao TTL không thay thế kiểm tra quyền dựa trên **subject, action, resource, context**.
3. Chọn TTL theo phân loại dữ liệu, khả năng thay đổi quyền, giới hạn độ trễ thu hồi và nguy cơ sử dụng dữ liệu cũ.
4. Thiết kế khóa cache, versioning, invalidation và cơ chế đánh giá lại quyền cho hệ thống đa tenant.
5. Nhận diện rủi ro từ sliding TTL, stale-while-revalidate, nhiều tầng cache, race condition và cache `allow` sau khi bị thu hồi quyền.
6. Triển khai và kiểm thử việc cache hết hạn bằng các tình huống thực tế, có cả cache hit, cache miss và lỗi hạ tầng.

## 2. TTL là gì và không phải là gì?

Mỗi mục trong cache thường gồm khóa, giá trị và thời điểm hết hạn.

```text
key        = authz:tenantA:user42:read:report57:policy8:acl12
value      = {"allow":true}
createdAt  = 09:00:00
ttl        = 30 giây
expiresAt  = 09:00:30
```

Tại hoặc sau thời điểm hết hạn, cache không nên trả giá trị đó như một kết quả hợp lệ. Hệ thống phải lấy dữ liệu mới, tính toán lại hoặc từ chối yêu cầu tùy tính chất dữ liệu. Cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **TTL cố định (absolute expiration)** | Hết hạn sau một khoảng cố định kể từ lúc ghi/cache | Cache `allow` trong tối đa 30 giây |
| **Sliding/idle expiration** | Mỗi lần truy cập có thể kéo dài hạn sống | Phiên cache tiếp tục tồn tại nếu được truy cập liên tục |
| **Hard TTL** | Sau mốc này không được dùng dữ liệu cũ | Quyết định cấp quyền quá hạn phải đánh giá lại |
| **Soft TTL / refresh-ahead** | Làm mới trước hạn hoặc chấp nhận dữ liệu cũ trong khoảng có kiểm soát | Dùng cho danh mục sản phẩm ít nhạy cảm |
| **HTTP freshness lifetime** | Khoảng thời gian HTTP cache coi response còn mới | `Cache-Control: max-age=60` |
| **Token/session expiration** | Thời gian credential/phiên được chấp nhận | Access token hết hạn lúc 09:05 |
| **Policy/ACL validity** | Phạm vi và điều kiện mà quyết định cấp quyền còn đúng | ACL được sửa lúc 09:01 |

Các mốc này **không tương đương**. Một phiên đăng nhập còn hiệu lực không đồng nghĩa mọi quyền truy cập của người dùng còn hiệu lực; một HTTP response còn “fresh” không có nghĩa người dùng còn được phép xem nó.

### 2.1. TTL ảnh hưởng thế nào tới cache hit và cache miss?

- **Cache hit, chưa hết TTL:** có thể dùng giá trị lưu đệm **nếu** những điều kiện bảo mật cần thiết vẫn được bảo đảm.
- **Cache miss hoặc hết TTL:** tải lại nguồn dữ liệu hoặc tính lại quyết định; không tự chuyển thành `allow`.
- **Cache có dữ liệu nhưng quyền đã đổi:** cần invalidation, phiên bản quyền mới hoặc kiểm tra lại quyền; không được suy ra “cache hit là hợp lệ”.
- **Cache/PDP lỗi:** lỗi kỹ thuật không cấp thêm quyền. Nếu không xác minh được quyết định, áp dụng fail-closed cho đường phân quyền.

Trong nhiều cache, mục có thể bị loại bỏ trước TTL vì giới hạn bộ nhớ. Do đó TTL là **giới hạn tuổi theo cấu hình** của dữ liệu cache trong điều kiện bình thường, không phải bảo đảm mục sẽ sống đủ thời gian.

## 3. TTL trong mô hình authorization

Quyết định cho phép truy cập được xác định từ bốn thành phần cốt lõi:

| Thành phần | Ví dụ | Điều gì có thể thay đổi trước khi TTL hết hạn? |
|---|---|---|
| **Subject** | `user_42`, role `analyst`, tenant A, trạng thái tài khoản | Role bị thu hồi, user bị khóa, nhóm thay đổi |
| **Action** | `orders:read`, `orders:export`, `report:download` | Chính sách có thể yêu cầu kiểm tra nghiêm ngặt hơn theo hành động |
| **Resource** | `report_57`, owner, tenant, ACL, mức nhạy cảm | Chủ sở hữu đổi, tài nguyên bị chuyển tenant, ACL bị sửa |
| **Context** | MFA, thời gian, IP, mục đích sử dụng, mức rủi ro | MFA hết hiệu lực, ngữ cảnh rủi ro thay đổi |
| **Policy** | RBAC/ABAC, phiên bản `policy-v8` | Quy tắc mới được triển khai, giới hạn dữ liệu được thu hẹp |

Vì vậy, key của cache quyết định tối thiểu phải phân biệt **subject, action, resource, tenant** và các thuộc tính/ngữ cảnh thực sự ảnh hưởng đến chính sách. Nếu dùng phiên bản ACL/role/policy để phân biệt kết quả, phiên bản đó cần được lấy từ nguồn tin cậy, cập nhật đủ nhanh theo yêu cầu bảo mật.

Ví dụ **không an toàn**:

```text
permission:user42 = true
TTL = 10 phút
```

Key này không biết user đang đọc hay xóa, đang truy cập report nào, tenant nào hoặc policy nào. TTL ngắn cũng không cứu được lỗi dùng cùng một quyết định cho nhiều hành động và tài nguyên.

Ví dụ cấu trúc phù hợp hơn:

```text
authz:v1:
  tenant_A:user_42:reports.read:report_57:
  entitlement_v23:acl_v12:policy_v8:context_mfa_fresh
TTL = 20 giây
```

Đây chỉ là **định dạng minh họa**: cache key không phải cơ chế thực thi phân quyền, và `context_mfa_fresh` chỉ hợp lệ trong thời gian trạng thái MFA thực sự còn mới. Những yếu tố ngữ cảnh biến động liên tục có thể khiến quyết định **không thích hợp để cache**.

### 3.1. TTL của dữ liệu khác TTL của quyết định

Có hai câu hỏi riêng:

1. **Dữ liệu có còn mới?** Ví dụ số tiền hóa đơn sau cập nhật, tên người dùng, nội dung báo cáo.
2. **Người yêu cầu có còn quyền xem dữ liệu đó?** Ví dụ nhân viên vừa bị thu hồi vai trò hoặc báo cáo vừa thay đổi ACL.

Có thể cache một đối tượng theo tenant trong 5 phút để giảm tải database, đồng thời **kiểm tra quyền mới trên mỗi request** trước khi sử dụng đối tượng đó. Ngược lại, cache `allow` 5 phút trong khi dữ liệu được cập nhật sau 1 giây không giải quyết được vấn đề thu hồi quyền.

| Loại cache | Câu hỏi TTL cần trả lời | Nguy cơ trọng tâm |
|---|---|---|
| Raw data cache trên server | Dữ liệu thay đổi bao lâu một lần? | Phục vụ dữ liệu cũ hoặc phân vùng sai tenant |
| Response cache theo user/scope | Response còn đúng với phạm vi truy cập bao lâu? | Trả dữ liệu cho user/tenant không có quyền |
| Decision cache `allow` | Tối đa bao lâu có thể tin một quyết định cũ? | Cấp quyền sau khi bị thu hồi |
| Decision cache `deny` | Tối đa bao lâu chấp nhận một quyết định từ chối cũ? | Quyền vừa cấp chưa được áp dụng |
| Role/attribute cache | Bao lâu một role/nhóm/thuộc tính có thể lỗi thời? | Tính quyền từ dữ liệu nguồn đã cũ |
| CDN/browser cache | Response cá nhân có được phép lưu ngoài server không? | Rò rỉ qua thiết bị dùng chung hoặc cache công cộng |

## 4. Lựa chọn TTL theo yêu cầu bảo mật

Không có một TTL toàn hệ thống đúng cho mọi trường hợp. TTL phải xuất phát từ chính sách nhất quán/thu hồi quyền, loại dữ liệu và rủi ro, sau đó mới cân đối tải hệ thống.

Đặt câu hỏi theo thứ tự:

1. **Đường truy cập này có yêu cầu thu hồi tức thời không?** Nếu có, không thể dựa vào một cache `allow` không có kiểm tra hiệu lực. Cần nguồn trạng thái quyền đủ nhất quán và điểm kiểm tra quyền trên đường xử lý.
2. **Độ trễ tối đa được chấp nhận sau khi đổi quyền là bao nhiêu?** Đó là giới hạn cần thiết kế và đo, không phải mặc định bằng TTL.
3. **Giá trị cache phụ thuộc vào những nguồn nào?** Role, ACL, chính sách, trạng thái MFA, token/session, tenant, dữ liệu nguồn và các cache phụ trợ.
4. **Có sự kiện invalidation hoặc versioning đáng tin cậy không?** Nếu không, phải lựa chọn TTL bảo thủ hơn hoặc bỏ caching quyết định.
5. **Hành động có hậu quả cao không?** Ví dụ `delete-tenant`, `approve-payment`, `export-sensitive-data` hoặc cấp quyền quản trị cần đánh giá tươi tại thời điểm hành động.

Một bảng giả định để thảo luận chính sách, **không phải TTL chuẩn bắt buộc**:

| Tình huống | Hướng thiết kế | Ghi chú |
|---|---|---|
| Thông tin công khai, không phụ thuộc user | Có thể cache lâu theo chính sách dữ liệu | Không biến dữ liệu riêng thành công khai qua cache |
| Dữ liệu riêng theo tenant | Cache dữ liệu; PEP kiểm tra quyền cho từng request | Cần phân vùng tenant và bảo vệ row/column scope |
| Quyết định đọc dữ liệu nội bộ ít nhạy cảm | Có thể cache ngắn kèm versioning/invalidation | Chấp nhận độ trễ thu hồi được xác định rõ |
| Quyết định tải dữ liệu nhạy cảm | Ưu tiên re-authorize tại thời điểm tải | TTL `allow` nhỏ không tự thay cho kiểm tra quyền |
| Quyết định đổi role hoặc cấp quyền quản trị | Đánh giá lại trên nguồn đáng tin cậy | Ưu tiên tính đúng và khả năng audit |
| Trạng thái MFA vừa xác thực | TTL không vượt thời gian MFA còn hiệu lực | Ngữ cảnh có thể hết hạn trước TTL mặc định |
| Dữ liệu có lịch thay đổi nhanh | TTL ngắn hoặc event-driven invalidation | Không phụ thuộc TTL để bảo đảm consistency tuyệt đối |

### 4.1. TTL hiệu lực không được vượt điều kiện có hạn sớm hơn

Giả sử policy cho phép cache quyết định tối đa 30 giây, nhưng MFA chỉ còn hợp lệ 12 giây và một ủy quyền có thời hạn chỉ còn 18 giây. TTL hiệu lực của `allow` phải không vượt mốc sớm nhất:

\[
T_{\text{effective}} =
\max\left(0,\min(T_{\text{policy}},T_{\text{MFA remaining}},T_{\text{grant remaining}},T_{\text{other constraints}})\right)
\]

Theo ví dụ, TTL tối đa có thể là **12 giây** nếu mọi điều kiện khác đều phù hợp. Khi không thể chứng minh mốc thời gian, nên không cache `allow` hoặc đánh giá lại điều kiện đó khi dùng cache.

Nếu một role/ACL có thể bị thu hồi bất cứ lúc nào, **không có TTL dương nào tự bảo đảm thu hồi tức thời**. Versioning, invalidation và kiểm tra lại trạng thái quyền mới là phần cần thiết để đạt yêu cầu đó.

### 4.2. Hạn mức chậm thu hồi khi nhiều tầng cache

Giả sử trạng thái role được cache 60 giây, còn kết quả `allow` từ PDP được cache 30 giây. Việc thu hồi role có thể xảy ra ngay sau khi role cache được tạo.

```text
t=0s       Cache role cũ (TTL 60s)
t=1s       Thu hồi role ở nguồn dữ liệu
t=59s      PDP vẫn đọc role cũ rồi cache allow thêm 30s
t=89s      Decision allow vừa hết hạn
```

Trong chuỗi phụ thuộc này, độ trễ có thể tiến gần **60 + 30 = 90 giây**, chưa tính độ trễ đồng bộ/replica và các điều kiện khác. Đây là ví dụ giải thích việc TTL ở các tầng có thể cộng dồn; không phải công thức phổ quát cho mọi kiến trúc.

Một mô hình giới hạn lý thuyết, khi các tầng có hạn cứng, không tự gia hạn vô hạn và nguồn trở nên nhất quán trong thời gian được cam kết:

\[
T_{\text{stale,max}} \;\lesssim\;
T_{\text{upstream stale}} + T_{\text{decision cache}} +
T_{\text{propagation}}
\]

Muốn có cam kết chắc chắn, cần mô tả chính xác cách từng tầng lấy version và được cập nhật, ảnh hưởng của concurrent request, TTL refresh và failover. **Không được công bố “thu hồi tối đa 30 giây” chỉ vì decision cache có TTL 30 giây** nếu role cache và hệ thống đồng bộ vẫn có thể lỗi thời lâu hơn.

## 5. Fixed TTL, sliding TTL và khả năng bị kéo dài quyền cũ

### Fixed TTL

Hạn sống gắn với lúc cache mục được tạo. Đọc cache không đặt lại thời điểm hết hạn. Với decision `allow`, đây thường là lựa chọn dễ đặt giới hạn tuổi quyết định hơn.

```text
09:00  Cache allow với TTL 30 giây
09:10  Không liên quan: mục đã hết hạn và cần đánh giá lại
```

### Sliding TTL

Mỗi lần đọc lại đặt TTL mới. Với phiên đọc thường xuyên, mục có thể **không bao giờ hết hạn** nếu không có một hạn tuyệt đối.

```text
09:00:00  allow TTL 30s
09:00:25  cache hit, gia hạn đến 09:00:55
09:00:50  cache hit, gia hạn đến 09:01:20
...
```

Nếu dùng sliding TTL cho `allow` và không kiểm tra lại role/ACL, user đã mất quyền có thể duy trì quyền cũ bằng cách tiếp tục gọi API. Không nên áp dụng sliding TTL thuần túy cho cache quyết định cấp quyền. Nếu một ứng dụng thực sự cần cơ chế này, phải có **hard upper bound** không gia hạn được và kiểm tra hiệu lực quyền tại các thời điểm cần thiết.

### Stale-while-revalidate

Kỹ thuật stale-while-revalidate cho phép trả dữ liệu cũ rồi làm mới nền. Điều này hữu ích với ảnh đại diện công khai hoặc dữ liệu ít nhạy cảm; với **quyết định phân quyền**, trả `allow` cũ trước khi xác thực lại có thể vi phạm quyền vừa thu hồi.

**Nguyên tắc:** không dùng stale `allow` trên đường quyết định quyền nếu không có một chính sách rõ ràng cho phép khoảng stale đó và các ràng buộc bảo mật đủ để thực thi. Khi quyết định hết hạn, hãy đánh giá lại hoặc từ chối an toàn. Có thể dùng kỹ thuật refresh-ahead để chủ động làm mới trước TTL, nhưng không kéo dài quyền vô điều kiện khi refresh thất bại.

## 6. TTL kết hợp invalidation và versioning

TTL là một lớp giới hạn tuổi; invalidation và versioning là hai cơ chế khác giúp chặn dùng cache sau khi điều kiện truy cập thay đổi.

### 6.1. Invalidate theo sự kiện

Khi quản trị viên thu hồi role hoặc thay đổi ACL:

1. Ghi thay đổi vào nguồn chính thức và ghi sự kiện audit.
2. Phát thông tin thay đổi quyền theo cách đáng tin cậy.
3. Xóa hoặc làm mất hiệu lực các key cache liên quan.
4. Yêu cầu có cơ chế phục hồi khi sự kiện đến trễ, bị lặp hoặc thất lạc.

Sự kiện có thể bị chậm; việc **phát event** không đủ để bảo đảm yêu cầu kế tiếp đã thấy quyền mới. Nếu hệ thống yêu cầu thu hồi ngay sau khi thao tác admin thành công, phải bảo đảm đường đọc quyền và invalidation có độ nhất quán phù hợp trước khi xác nhận thao tác hoàn tất.

### 6.2. Versioned cache key

Đưa phiên bản entitlement/ACL/policy vào key để sau thay đổi, request chuyển sang key mới:

```text
Trước: authz:tenant_A:user_42:read:report_57:role_v4:acl_v10:policy_v7
Sau:   authz:tenant_A:user_42:read:report_57:role_v5:acl_v10:policy_v7
```

Key cũ có thể còn trong Redis cho đến TTL hoặc eviction, nhưng đường đọc **không được tiếp tục tìm nó** khi đã biết version mới. Rủi ro nằm ở chỗ *version hiện tại cũng có thể bị cache*: nếu user vẫn nhận `role_v4` từ một replica chậm thì key version không giải quyết được việc cấp quyền sai.

Cần kiểm tra sự phù hợp của version, nhất là trên hành động nhạy cảm và trong các điều kiện race. Có thể dùng policy epoch toàn tenant hoặc scope version riêng cho từng loại đối tượng nếu kiến trúc hỗ trợ. Tránh xóa hàng loạt mọi key của tenant trong khi chỉ một ACL thay đổi nếu có thể kiểm soát invalidation chính xác hơn.

### 6.3. Trường hợp quyền thay đổi giữa lúc đọc và lúc dùng (TOCTOU)

Một request có thể kiểm tra `allow`, sau đó ACL thay đổi trước khi dữ liệu được trả hoặc thao tác được ghi. Với việc **xem** dữ liệu, cần quyết định mô hình nhất quán chấp nhận được. Với hành động có tác động lớn, có thể cần giao dịch, precondition trên phiên bản hoặc đánh giá lại ngay trước commit.

TTL không giải quyết race condition TOCTOU. Ví dụ, kể cả `TTL=0`, việc kiểm tra quyền và cập nhật tài nguyên ở hai thời điểm khác nhau vẫn có thể bị thay đổi xen vào.

## 7. Thực hành với Redis: EX, PX, TTL và lưu đúng phiên bản

Redis hỗ trợ thời gian hết hạn theo giây hoặc mili giây. Ví dụ:

```redis
SET authz:tenant_A:user_42:read:report_57:policy8:acl12 "{\"allow\":true}" EX 20
TTL authz:tenant_A:user_42:read:report_57:policy8:acl12
GET authz:tenant_A:user_42:read:report_57:policy8:acl12
```

Trong Redis:

- `SET key value EX 20`: đặt giá trị và hạn 20 giây trong một lệnh.
- `SET key value PX 5000`: đặt hạn 5000 mili giây.
- `TTL key`: thời gian còn lại tính bằng giây; thường trả `-2` nếu key không tồn tại, `-1` nếu key tồn tại nhưng không có hạn.
- `PTTL key`: thời gian còn lại tính bằng mili giây, với ý nghĩa kết quả âm tương tự.
- `EXPIRE key 20`: đặt/đổi hạn sống của key đang tồn tại; không tự động đánh giá quyền lại.

**Đặc biệt:** `TTL = -1` đối với một decision `allow` đáng ra phải có hạn là tín hiệu cấu hình có vấn đề; đừng coi nó là quyền còn hiệu lực vĩnh viễn. Luôn đặt TTL khi ghi giá trị và xác minh cache wrapper không làm mất hạn sống ở nhánh cập nhật.

Đối với tính nhất quán sau thay đổi ACL, chỉ gọi `DEL` theo một key là chưa đủ nếu một request khác đang tính trên ACL cũ và ghi lại key đó sau khi bạn xóa. Cần thiết kế versioning, kiểm tra version ở thời điểm ghi hoặc giao thức invalidation chống race phù hợp. Quyền không được dựa trên một thao tác xóa cache đơn lẻ thiếu bảo đảm đồng bộ.

## 8. Ví dụ TypeScript: TTL theo mức độ rủi ro và hạn hiệu lực quyền

Đoạn mã dưới đây là **mã giả có kiểu** minh họa dịch vụ quyết định `read` tài liệu. Các hàm `authenticate`, `loadCurrentVersions`, `authorizeFromSource` và `cache` cần được hiện thực theo hệ thống thực tế. Ví dụ cố tình sử dụng **absolute TTL**, không tự gia hạn theo mỗi lần `GET`.

```ts
type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  sessionExpiresAtMs: number;
  mfaFreshUntilMs?: number;
};

type Resource = {
  id: string;
  tenantId: string;
  aclVersion: number;
  classification: "internal" | "restricted";
};

type Versions = {
  entitlementVersion: number;
  policyVersion: number;
};

type Decision = {
  allow: boolean;
  reason?: string;
  expiresAtMs?: number; // Ví dụ: hạn của grant riêng, nếu có.
};

type CachedDecision = {
  allow: boolean;
  validUntilMs: number;
};

function ttlSecondsFromConstraints(
  subject: Subject,
  resource: Resource,
  decision: Decision,
  now: number
): number {
  const policyMaxMs =
    resource.classification === "restricted" ? 0 : 15_000;

  // Không cache quyết định allow cho lớp dữ liệu restricted theo policy minh họa.
  if (policyMaxMs === 0) return 0;

  const deadlines = [
    now + policyMaxMs,
    subject.sessionExpiresAtMs,
    decision.expiresAtMs ?? Number.POSITIVE_INFINITY
  ];

  if (subject.mfaFreshUntilMs !== undefined) {
    deadlines.push(subject.mfaFreshUntilMs);
  }

  const remainingMs = Math.min(...deadlines) - now;
  return Math.max(0, Math.floor(remainingMs / 1000));
}

async function canReadDocument(
  authenticatedSubjectId: string,
  resourceId: string
): Promise<boolean> {
  const subject = await authenticate(authenticatedSubjectId);
  if (!subject.active || subject.sessionExpiresAtMs <= Date.now()) {
    return false;
  }

  // Bảo đảm mọi request kiểm tra resource thuộc tenant đã xác thực.
  const resource = await loadResourceInTenant(subject.tenantId, resourceId);
  if (!resource) return false;

  // Nguồn version phải đáp ứng cam kết độ nhất quán thu hồi quyền.
  const versions: Versions = await loadCurrentVersions(subject.id, resource.id);
  const cacheKey = [
    "authz", "v1", subject.tenantId, subject.id,
    "documents.read", resource.id,
    versions.entitlementVersion,
    resource.aclVersion,
    versions.policyVersion
  ].join(":");

  if (resource.classification !== "restricted") {
    const cached = await cache.getJson<CachedDecision>(cacheKey);
    if (cached && Date.now() < cached.validUntilMs) {
      return cached.allow;
    }
  }

  const decision = await authorizeFromSource({
    subject,
    action: "documents.read",
    resource,
    context: { nowMs: Date.now() }
  });

  // Chỉ cache quyết định khi đánh giá đầy đủ, hợp lệ và cho phép cache.
  // Với deny có thể dùng chính sách TTL riêng, thường ngắn hơn.
  const ttl = ttlSecondsFromConstraints(
    subject, resource, decision, Date.now()
  );
  if (ttl > 0) {
    const validUntilMs = Date.now() + ttl * 1000;
    await cache.setJson(
      cacheKey,
      { allow: decision.allow, validUntilMs },
      { ttlSeconds: ttl }
    );
  }

  return decision.allow;
}
```

### Điều kiện và giới hạn của ví dụ

- Server **luôn xác thực subject và giới hạn tenant trước khi đọc cache**; client không được tự quyết `tenantId`, role, action hoặc version.
- Key phân biệt tenant, subject, action, resource và phiên bản quyền/policy. Nếu policy phụ thuộc IP, thiết bị, vị trí, MFA, mục đích, thời gian hoặc thuộc tính ABAC biến động, phải đưa yếu tố đó vào cơ chế kiểm tra hiệu lực hoặc **không cache** quyết định.
- Policy ví dụ không cache kết quả `restricted` và giới hạn loại `internal` tối đa 15 giây. Các số này là **giả định để học**, không phải yêu cầu chung.
- `validUntilMs` là kiểm tra phòng vệ bổ sung; thời hạn thật vẫn được Redis quản lý. Khi dùng nhiều máy, cần tính đến clock skew, làm tròn thời gian và độ trễ xử lý.
- Đoạn mã giả định phiên bản ACL/role/policy đủ mới. Nếu phiên bản đã lỗi thời, dù TTL ngắn vẫn có thể cấp quyền sai.
- Đọc version, đọc cache và tính quyền vẫn có race condition. Với hệ thống cần bảo đảm thu hồi nghiêm ngặt, hãy dùng mô hình nhất quán/transaction phù hợp và xác định PEP ở điểm thao tác thực sự.
- Phải xử lý lỗi hạ tầng với chính sách **fail-closed**: không tự trả `allow` vì PDP hoặc nguồn version lỗi. Nếu Redis gặp lỗi, có thể đánh giá lại từ nguồn tin cậy; nếu nguồn quyền cũng không xác định được, từ chối.
- Nếu quyết định `deny` được cache, cần TTL riêng và invalidation khi cấp quyền mới; không nên dùng TTL `allow` mặc định để trì hoãn quyền mới quá lâu.

Ví dụ cũng giả định `authorizeFromSource` không dùng thuộc tính cũ từ một cache khác. Nếu có cache vai trò hoặc ACL phía dưới, phải tính cả thời gian lỗi thời của chúng như đã phân tích ở mục 4.

## 9. TTL ở HTTP, CDN và cache trình duyệt

TTL tại Redis không chi phối thời gian dữ liệu ở browser hoặc CDN. Cần đặt chính sách phù hợp ở **từng tầng**.

### 9.1. Những header thường gặp

```http
Cache-Control: no-store
```

Yêu cầu cache tuân thủ HTTP không lưu request/response, thường thích hợp với dữ liệu nhạy cảm.

```http
Cache-Control: private, max-age=30
```

Cho phép private cache (chẳng hạn trình duyệt) lưu response tối đa theo freshness 30 giây, nhưng không cho shared HTTP cache lưu response chỉ định là `private`. Hãy đánh giá rủi ro thiết bị dùng chung, đăng xuất và chuyển tài khoản trước khi dùng.

```http
Cache-Control: no-cache
```

Tên dễ gây nhầm: `no-cache` **không đồng nghĩa không được lưu**, mà yêu cầu cache phải xác nhận với server trước khi dùng lại response. Với resource riêng tư, server vẫn phải kiểm tra authorization ở bước revalidation, kể cả khi trả `304 Not Modified`.

```http
Cache-Control: public, s-maxage=300
```

Chỉ nên dùng cho dữ liệu thực sự được phép cache trong shared cache theo chính sách sản phẩm. Không áp dụng cho response chứa dữ liệu riêng theo user/tenant nếu chưa có thiết kế quyền và phân vùng cache tương ứng.

### 9.2. Không dùng stale response để vượt kiểm tra quyền

Các cơ chế `stale-while-revalidate` hoặc `stale-if-error` cho phép một số HTTP cache dùng response đã quá freshness trong điều kiện nhất định. **Không áp dụng chúng cho response chứa dữ liệu nhạy cảm hoặc kết quả phân quyền** nếu việc phục vụ response cũ có thể vi phạm quyết định quyền hiện hành.

Một CDN có thể được cấu hình để trả response ngay từ edge trước khi request tới ứng dụng. Khi đó, middleware phân quyền trong API có thể **không được chạy** trên cache hit. Cần xác minh thực tế đường xử lý CDN/gateway và cấu hình bypass/no-store cho dữ liệu riêng tư, hoặc có cơ chế auth ở edge đáp ứng cùng chính sách.

`Vary: Authorization` hoặc `Vary: Cookie` tác động tới chọn biến thể cache; chúng không tự bảo đảm quyền cấp đối tượng, quyền theo tenant hoặc thu hồi quyền. Token bị lộ trong URL hoặc cache key cũng có thể xuất hiện trong log.

### 9.3. Signed URL và TTL của liên kết tải

Một signed URL thường hoạt động như bearer capability: ai có URL còn hợp lệ có thể tải theo quyền mà chữ ký cho phép. TTL của signed URL là giới hạn thời gian sử dụng capability đó, **khác TTL của dữ liệu và khác thời hạn quyền của user**.

Ví dụ API kiểm tra `reports.download` rồi phát URL có hạn 2 phút. Nếu quyền user bị thu hồi sau 10 giây, URL đã phát có thể tiếp tục hoạt động trong thời hạn còn lại, tùy hệ thống lưu trữ và cơ chế thu hồi. Nếu yêu cầu thu hồi ngay, cần phương thức phân phối có thể kiểm tra quyền lúc tải, TTL rất ngắn, hoặc cơ chế thu hồi object/chữ ký thích hợp.

## 10. Những lỗi thường gặp khi cấu hình TTL

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Cache `allow` lâu vì ít thay đổi policy | Truy cập tiếp sau khi role/ACL bị thu hồi | Giới hạn TTL theo yêu cầu thu hồi, kết hợp version/invalidation |
| Sliding TTL cho decision `allow` | Người truy cập liên tục kéo dài quyền cũ | Fixed TTL/hard deadline và revalidation |
| TTL decision 30s nhưng role cache 5 phút | Cam kết thu hồi 30s không đạt | Kiểm soát toàn bộ chuỗi phụ thuộc |
| Dùng một key cho nhiều tenant | Rò rỉ dữ liệu liên tenant | Phân vùng tenant và thực thi tenant check |
| Key không có action/resource | Tái dùng `read=true` cho `export` hoặc tài nguyên khác | Scope key theo subject-action-resource-context |
| Không có TTL trên key mới ghi | Decision có thể tồn tại vô hạn | Ghi TTL cùng thao tác `SET`; theo dõi `TTL=-1` |
| Cache `deny` quá lâu | Quyền mới cấp không dùng được | TTL `deny` riêng, invalidation khi grant |
| Dùng stale `allow` khi PDP lỗi | Fail-open, cấp quyền khi không biết trạng thái | Fail-closed hoặc kiểm tra từ nguồn tin cậy |
| TTL HTTP/CDN công khai cho dữ liệu riêng | Trả response nhầm user/tenant | `no-store` hoặc kiểm soát private caching rõ ràng |
| Chỉ xóa cache sau thu hồi, không xử lý race | Request cũ ghi lại decision bị xóa | Versioning/kiểm tra version khi ghi |
| Dùng TTL để thay kiểm tra quyền ở endpoint tải | Tải được báo cáo sau khi mất quyền | Re-authorize trước khi tải, bao gồm signed URL |
| Dùng cùng TTL cho tất cả hành động | Cache rộng quá mức cho thao tác nhạy cảm | Chính sách TTL theo dữ liệu/action/context |

## 11. Audit, đo lường và theo dõi TTL

Cần quan sát **hành vi bảo mật** bên cạnh cache hit ratio:

- **Tuổi quyết định được dùng:** giá trị cache còn bao nhiêu giây khi trả `allow`.
- **Độ trễ thu hồi thực tế:** thời gian từ lúc thay đổi quyền có hiệu lực đến khi mọi đường truy cập liên quan từ chối đúng.
- **Tỉ lệ lỗi version/invalidation:** sự kiện đến trễ, bị mất, key vẫn phục vụ sau khi version tăng.
- **Key không có TTL:** phát hiện quyết định `allow` bị lưu vô hạn do lỗi ghi.
- **Số lần fail-closed:** PDP/Redis/nguồn ACL lỗi và hệ thống từ chối an toàn.
- **Cache hit/miss theo loại quyết định:** đánh giá hiệu năng nhưng không công khai resource ID hoặc PII trên metrics.
- **Khác biệt theo tầng:** so sánh ứng dụng, reverse proxy, CDN, browser, replica và background worker.

Audit log nên ghi subject, tenant, action, resource (hoặc định danh đã bảo vệ), decision, policy/ACL version, timestamp, correlation ID và cache hit/miss khi phù hợp. Không ghi access token, session cookie, nội dung dữ liệu nhạy cảm hoặc signed URL có hiệu lực. Đo và kiểm thử độ trễ thu hồi trong môi trường nhiều instance, thay vì giả định TTL lý thuyết đã đủ.

## 12. Ma trận kiểm thử Cache TTL và authorization

Kiểm thử phải có cả yêu cầu làm nóng cache và yêu cầu lặp sau khi quyền thay đổi. Cần chủ động kiểm soát thời gian bằng clock giả lập ở unit test, và dùng thời gian thực khi xác minh Redis/CDN, replication hoặc đường đi đa dịch vụ.

| Tình huống | Cách thực hiện | Kết quả mong đợi |
|---|---|---|
| **TTL cố định** | Cache `allow`, đọc liên tục trước và sau hạn | Hit không gia hạn TTL; sau hard expiry đánh giá lại |
| **Thu hồi role trước TTL** | Cache `allow`, admin thu hồi role ngay sau đó | Quyền mới áp dụng trong giới hạn thu hồi đã cam kết |
| **Đổi ACL một resource** | Giữ role nhưng thu hồi quyền xem report | Resource đó bị từ chối; không ảnh hưởng vô cớ tài nguyên khác |
| **Đổi policy** | Tăng policy version khi TTL cũ còn | Không phục vụ decision thuộc policy cũ |
| **MFA hết hạn sớm** | Decision TTL dự kiến 30s, MFA chỉ còn 5s | Không dùng `allow` sau hạn MFA |
| **Role cache và decision cache nhiều tầng** | Role cache 60s, decision cache 30s | Độ trễ đo được đúng cam kết tổng thể, không chỉ 30s |
| **Sliding TTL regression** | Gọi nhiều lần cách nhau dưới TTL | Tuổi `allow` không bị kéo dài vô hạn |
| **Khác action** | Cache `read=allow`, yêu cầu `delete` hoặc `export` | Không tái dùng decision sai action |
| **Khác tenant** | Làm nóng key ở tenant A, dùng cùng resource ID ở tenant B | Không truy cập chéo tenant |
| **Khác user cùng tenant** | User A có quyền, user B không có | B không nhận dữ liệu/decision của A |
| **Cache `deny` sau grant** | `deny` được cache, admin cấp quyền | Quyền mới áp dụng đúng thời hạn đã cam kết |
| **Redis mất kết nối** | Tạo lỗi cache ở trạng thái `allow` cũ | Không chuyển lỗi hạ tầng thành cấp quyền |
| **Nguồn quyền không truy cập được** | PDP/ACL service lỗi lúc cache cần đánh giá lại | Fail-closed, ghi nhận sự kiện phù hợp |
| **Redis key không có TTL** | Cố tình bỏ `EX` | Test/giám sát phát hiện key tồn tại không có hạn |
| **CDN/HTTP `304`** | User có ETag, sau đó bị thu hồi quyền | Server không dùng `304` để né kiểm tra quyền |
| **Race khi invalidation** | Thu hồi quyền trong lúc request cũ tính `allow` | Quyết định cũ không được ghi lại và tiếp tục phục vụ |
| **Signed URL đã phát** | Thu hồi quyền trước khi URL hết hạn | Hành vi phù hợp mô hình thu hồi capability đã công bố |

### Ví dụ pseudocode test với clock giả

```ts
it("không gia hạn decision allow bằng cache hit", async () => {
  clock.set("2026-11-28T09:00:00Z");
  await grant("user_42", "reports.read", "report_57");

  expect(await canRead("user_42", "report_57")).toBe(true);
  clock.advanceSeconds(9);
  expect(await canRead("user_42", "report_57")).toBe(true);

  clock.advanceSeconds(7); // Tổng 16 giây > TTL cố định 15 giây.
  await revoke("user_42", "reports.read", "report_57");

  expect(await canRead("user_42", "report_57")).toBe(false);
});

it("không tái dùng allow giữa tenant hoặc action", async () => {
  await grant("user_A", "reports.read", "report_57");
  expect(await canReadAs("tenant_A", "user_A", "report_57")).toBe(true);

  expect(await canReadAs("tenant_B", "user_B", "report_57")).toBe(false);
  expect(await canExportAs("tenant_A", "user_A", "report_57")).toBe(false);
});
```

Đây là mã giả cần fixture và clock injection phù hợp. Trong test đầu, cần cố định nguồn thời gian tại các điểm mà ứng dụng dùng, bảo đảm mô phỏng không phụ thuộc vào `Date.now()` thật. Bổ sung integration test thực tế để kiểm tra TTL Redis và kênh invalidation, vì clock giả trong unit test không kiểm chứng hành vi của hệ thống bên ngoài.

## 13. Bài thực hành có hướng dẫn

Một hệ thống SaaS có ba lớp:

- **Identity Service** cache role của user trong 60 giây.
- **Authorization Service** cache quyết định `reports.read=allow` trong 30 giây.
- **API Gateway/CDN** đang cấu hình response cache 120 giây cho mọi URL `GET /reports/{id}`.

Mục tiêu bảo mật: một user đã bị thu hồi quyền không được xem report nhạy cảm sau khi thao tác thu hồi thành công; report có thể chứa dữ liệu khác nhau theo tenant và khu vực được phân công.

Hãy thực hiện:

1. Vẽ luồng request từ user đến CDN, API, PDP, Identity Service và nguồn dữ liệu; chỉ rõ nơi cache hit có thể bỏ qua PEP.
2. Liệt kê các yếu tố trong cache key: tenant, subject, action, resource, context, role/ACL/policy version và phạm vi dữ liệu.
3. Xác định vì sao ba TTL 60/30/120 giây **không đáp ứng** mục tiêu thu hồi ngay, và đề xuất cơ chế phù hợp cho từng tầng.
4. Thiết kế re-authorize on access hoặc một phương án nhất quán đủ mạnh; cấu hình HTTP cache để response riêng tư không được phục vụ nhầm.
5. Thêm versioning/invalidation khi role, ACL và policy đổi; định nghĩa hành vi khi sự kiện trễ hoặc Redis/PDP lỗi.
6. Viết kiểm thử gồm cache hit trước thu hồi, thu hồi khi cache còn sống, user/tenant khác, role cache còn cũ, `304`, CDN cache hit và concurrent request.

**Gợi ý đánh giá:** Không nên đề xuất đơn giản “giảm tất cả TTL xuống 1 giây” như giải pháp thu hồi tức thời. TTL dù nhỏ vẫn có khoảng sai lệch và có thể che khuất lỗi xác thực quyền; cần cơ chế kiểm tra quyền tại điểm truy cập, bảo đảm dữ liệu nguồn và các tầng cache nhất quán theo yêu cầu.

## 14. Những điều cần ghi nhớ

1. **TTL quy định tuổi của mục cache, không phải thời hạn bảo đảm quyền truy cập.**
2. **Cache `allow` phải được giới hạn theo subject, action, resource, tenant và những điều kiện ABAC ảnh hưởng đến quyết định.**
3. **Quyền thay đổi trong TTL đòi hỏi đánh giá lại, invalidation, versioning hoặc một thiết kế nhất quán phù hợp**; không có TTL dương nào tự bảo đảm thu hồi ngay.
4. **TTL của nhiều tầng có thể kéo dài tổng độ trễ thu hồi**. Hãy đo toàn bộ đường thực tế, kể cả role cache, PDP, API, CDN và các bản sao.
5. **Sliding TTL và stale-while-revalidate rất nguy hiểm đối với quyết định `allow`** nếu có thể phục vụ quyền cũ sau khi bị thu hồi.
6. **Dữ liệu riêng tư và quyết định phân quyền phải chịu PEP ở server**, kể cả khi cache hit; sự cố cache không được chuyển thành quyền mặc định.
7. **Kiểm thử phải làm nóng cache rồi thay đổi quyền**, kết hợp giả lập thời gian, integration test và các tình huống mất sự kiện/race condition.

