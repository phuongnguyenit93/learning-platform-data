# Cache quyền và nguy cơ stale decision

## 1. Khi quyết định “được phép” hôm qua không còn đúng hôm nay

Giảng viên An có quyền xem và xuất bảng điểm lớp `A-C101`. Để giảm thời gian gọi dịch vụ phân quyền, API lưu kết quả `ALLOW` trong cache trong 30 phút. Lúc 09:00, An được phép xuất bảng điểm; lúc 09:05, bộ phận đào tạo thu hồi phân công của An; lúc 09:06, An gửi lại yêu cầu bằng một phiên còn hiệu lực. API đọc `ALLOW` trong cache và tiếp tục xuất dữ liệu dù **quyền hiện tại đã không còn**.

Hệ thống không nhất thiết mắc lỗi khi *lưu* một quyết định quyền; lỗi nằm ở việc **coi một quyết định trong quá khứ là bằng chứng cho phép hiện tại mà không có chính sách về độ mới và thu hồi**.

```text
09:00   PDP xác nhận An được xuất lớp A-C101    → cache ALLOW (TTL 30 phút)
09:05   Quyền phân công An–A-C101 bị thu hồi     → nguồn quyền đã thay đổi
09:06   An gọi API xuất bảng điểm              → cache vẫn ALLOW
09:06   API tạo báo cáo chứa dữ liệu nhạy cảm   → vi phạm chính sách hiện hành
09:30   Bản ghi cache mới hết TTL              → cửa sổ rủi ro quá dài
```

Đây là **stale decision** (quyết định phân quyền đã lỗi thời): kết quả được lưu trong cache có thể từng hợp lệ nhưng không còn phản ánh trạng thái chính sách, danh tính, quan hệ hoặc tài nguyên tại thời điểm sử dụng.

Bài học thuộc chương **Complete mediation** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Chủ đề kết nối nguyên tắc **kiểm tra quyền ở mọi lần truy cập cần bảo vệ**, **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ hệ thống** với việc xác định **ranh giới tin cậy**, giảm bề mặt tấn công và xem xét quyết định kiến trúc trước khi triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích quan hệ giữa **complete mediation** và cache quyết định `ALLOW`/`DENY`.
2. Phân biệt cache quyết định quyền, cache dữ liệu, token mang claim và cache thuộc tính phục vụ phân quyền.
3. Nhận diện stale decision do TTL, thu hồi quyền, thay đổi chính sách, chuyển tenant, thay trạng thái tài nguyên và lỗi đồng bộ.
4. Lựa chọn cách sử dụng cache theo rủi ro: không cache, giới hạn độ trễ thu hồi, invalidation, version/epoch hoặc kiểm tra lại tại nguồn.
5. Thiết kế đường thực thi an toàn khi policy service lỗi, job chạy bất đồng bộ hoặc URL tải còn hiệu lực.
6. Viết ma trận kiểm thử cho phép/từ chối, thời gian, cạnh tranh và thay đổi quyền trước khi triển khai.

## 2. Complete mediation nghĩa là gì khi có cache?

**Complete mediation** yêu cầu mỗi lần truy cập tới đối tượng cần bảo vệ phải chịu một quyết định quyền thích hợp. Mục tiêu không phải bắt buộc mọi request đều gọi qua mạng tới cùng một policy service; mục tiêu là **không có đường truy cập nào vượt qua cơ chế phân quyền**.

Một quyết định cần xem ít nhất:

```text
subject + action + resource + context + effective time
                  ↓
        ALLOW | DENY | UNAVAILABLE
```

- **Subject:** danh tính đã xác thực, kèm quan hệ và thuộc tính được tin cậy.
- **Action:** xem điểm, tải báo cáo, sửa điểm, cấp quyền...
- **Resource:** lớp, bản ghi, job, tệp hoặc tenant cụ thể.
- **Context:** trạng thái công bố, phân công, môi trường, điều kiện nghiệp vụ và thông tin phiên.
- **Effective time:** thời điểm các điều kiện trên được áp dụng, bao gồm thời hạn, thu hồi và thay đổi chính sách.

### Cache có vi phạm complete mediation không?

**Không tự động.** Một cache có thể là một phần của cơ chế ra quyết định nếu kết quả đã lưu **còn hợp lệ theo chính sách thời gian và thay đổi quyền của hệ thống**. Nhưng “đã từng kiểm tra” không đủ để khẳng định “lần này cũng được phép”.

Ví dụ, hệ thống có thể chấp nhận độ trễ thu hồi tối đa 10 giây đối với quyền đọc một trang tổng hợp nội bộ ít nhạy cảm; khi đó cache `ALLOW` ngắn hạn có thể là đánh đổi được phê duyệt. Ngược lại, thao tác cấp quyền quản trị hoặc xuất hàng loạt dữ liệu cá nhân có thể yêu cầu kiểm tra quyền mới tại nguồn, không dùng `ALLOW` cache.

**Điểm cốt lõi:** khi tái sử dụng quyết định, PEP (điểm thực thi quyền) phải chứng minh quyết định đó vẫn nằm trong **phạm vi, thời gian và mô hình nhất quán được phê duyệt**. Nếu không thể chứng minh, không dùng kết quả cũ để mở thao tác nhạy cảm.

### Khái niệm liên quan

| Thành phần | Chức năng | Sai lầm cần tránh |
| --- | --- | --- |
| **PDP – Policy Decision Point** | Đánh giá chính sách để trả `ALLOW`, `DENY` hoặc trạng thái không thể quyết định | Xem mọi câu trả lời cũ như quyết định mãi mãi |
| **PEP – Policy Enforcement Point** | Chặn/cho phép tại điểm truy cập thực tế | Chỉ kiểm tra ở giao diện nhưng bỏ qua API tải hoặc worker |
| **Decision cache** | Lưu kết quả `ALLOW`/`DENY` cho một ngữ cảnh | Khóa cache quá rộng, TTL quá dài, không có thu hồi |
| **Attribute cache** | Lưu vai trò, phân công, trạng thái tài nguyên... | Thuộc tính cũ làm PDP tạo quyết định mới nhưng sai |
| **Data cache** | Lưu nội dung bảng điểm hoặc báo cáo | Trả dữ liệu nhạy cảm từ cache trước khi kiểm tra quyền hiện hành |
| **Token/claim** | Mang thông tin đã được xác thực theo cơ chế riêng | Coi token còn hạn là bằng chứng quyền chưa hề thay đổi |

Một hệ thống có thể đánh giá quyền “đầy đủ” ở API nhưng vẫn trả dữ liệu từ CDN công khai hoặc URL ký còn hiệu lực mà không qua kiểm soát mới. Do đó complete mediation cần xét **tất cả đường tới dữ liệu**, không chỉ lời gọi PDP.

## 3. Vì sao quyết định cache bị lỗi thời?

### 3.1. Thu hồi hoặc đổi quyền người dùng

Giảng viên chuyển lớp, nhân sự nghỉ việc, tài khoản bị khóa, nhóm bị xóa hoặc quyền xuất điểm bị thu hồi. Cache `ALLOW` chứa quan hệ cũ.

### 3.2. Đổi chính sách phân quyền

Chính sách mới yêu cầu người xuất điểm phải có phê duyệt bổ sung. Một cached decision tạo theo bản policy cũ không tự áp dụng yêu cầu mới. Phiên bản của chính sách là một thành phần quan trọng khi xét độ mới của cache.

### 3.3. Đổi thuộc tính và trạng thái tài nguyên

Lớp được chuyển sang tenant khác, báo cáo bị đánh dấu nhạy cảm, điểm từ trạng thái công bố quay về bản nháp hoặc job bị hủy. Quyết định dựa trên trạng thái cũ có thể không còn phù hợp.

### 3.4. Hết hạn của phiên, token hoặc điều kiện thời gian

Một kết quả `ALLOW` không được tiếp tục dùng sau mốc hết hạn đã gắn với danh tính hoặc quyền. TTL của cache không được tự làm dài hiệu lực gốc của credential hoặc phân công.

### 3.5. Cache không đồng bộ giữa các nút

API node A nhận sự kiện thu hồi; node B bị mất kết nối và vẫn giữ bản ghi cũ. Pub/sub bị mất sự kiện, hàng đợi chậm, vùng dự phòng chưa nhận thay đổi hoặc cache CDN tiếp tục trả nội dung từ điểm biên.

### 3.6. Cache key thiếu thông tin

Kết quả `ALLOW` của An trên `courseId=A-C101` bị dùng lại cho `A-C102` vì cache chỉ dùng `userId`; hoặc kết quả của tenant A bị áp dụng ở tenant B vì ID tài nguyên trùng nhau. Đây không chỉ là “stale do thời gian” mà còn là **sai phạm vi của quyết định cache**.

### 3.7. Yêu cầu được chấp nhận nhưng thực thi sau

API đã kiểm tra quyền lúc tạo job. Worker thực sự đọc bảng điểm 20 phút sau, khi quyền đã thay đổi. “Job có trong queue” không tự là giấy phép vĩnh viễn để đọc dữ liệu.

## 4. Mô hình hóa rủi ro và ranh giới tin cậy

Giả sử:

```mermaid
flowchart LR
    U["Người dùng / client"] --> API["API: PEP"]
    API --> C[("Cache quyết định quyền")]
    API --> PDP["PDP / nguồn chính sách"]
    PDP --> ENT[("Phân công, vai trò, policy")]
    API --> Q[("Queue job")]
    Q --> W["Export worker: PEP"]
    W --> PDP
    W --> DB[("CSDL đa tenant")]
    W --> OBJ[("Kho báo cáo private")]
    U --> DL["API tải báo cáo: PEP"]
    DL --> PDP
    DL --> OBJ
    ENT -.->|"Sự kiện thay đổi / thu hồi"| C
```

**Ranh giới 1 – Client → API:** client có thể gửi `courseId`, `jobId`, phiên và tham số khác nhưng không được tự khai vai trò hoặc tenant để được tin.

**Ranh giới 2 – API/worker → PDP/cache:** cached decision chỉ đáng tin nếu có nguồn gốc được kiểm chứng, khóa theo đúng ngữ cảnh và vẫn trong giới hạn độ mới.

**Ranh giới 3 – API → queue → worker:** có độ trễ thời gian; trạng thái quyền có thể thay đổi giữa tạo và xử lý job. Worker cần thực thi chính sách tại thời điểm phù hợp.

**Ranh giới 4 – API tải → kho tệp:** nếu tệp có thể được đọc trực tiếp qua URL, quyền truy cập có thể tồn tại ngoài đường kiểm tra của API.

**Ranh giới 5 – Tenant A ↔ tenant B:** cache chia sẻ hoặc tài khoản dịch vụ mạnh không được làm mất cách ly dữ liệu.

### Bảng risk → control → verification

| Risk ID | Kịch bản | Kiểm soát thiết kế | Bằng chứng |
| --- | --- | --- | --- |
| **R1** | Người đã bị thu hồi vẫn dùng `ALLOW` cũ | Không cache quyền nhạy cảm hoặc giới hạn độ trễ thu hồi theo chính sách | Test thu hồi trước và sau request |
| **R2** | `ALLOW` của lớp A dùng cho lớp B | Cache key chứa actor, action, resource, tenant và điều kiện cần thiết | Test đổi `courseId`, cùng tenant và chéo tenant |
| **R3** | Quy tắc mới không áp vào cache cũ | Version/epoch hoặc invalidation có bảo đảm phù hợp | Test đổi policy trong lúc cache còn hiệu lực |
| **R4** | Node không nhận event thu hồi | TTL giới hạn hậu quả; cơ chế phát hiện mất đồng bộ; chính sách fallback | Test mất event/gián đoạn giữa các node |
| **R5** | Worker thực thi job sau khi quyền mất | Kiểm tra tại thời điểm thực thi theo chính sách | Test job bị giữ trong queue rồi thu hồi |
| **R6** | URL ký vẫn tải được sau thu hồi | Thời hạn nhỏ, proxy kiểm tra quyền hoặc thiết kế thu hồi riêng | Test URL cũ từ client không còn quyền |
| **R7** | PDP timeout → hệ thống dùng `ALLOW` quá hạn | Không dùng stale ALLOW làm fallback mặc định | Fault injection timeout, không tạo/tải dữ liệu |
| **R8** | Cache dữ liệu trả bảng điểm không kiểm tra | PEP kiểm tra quyền trước khi trả object cache | Test trả dữ liệu từ cache cho người không có quyền |

## 5. Phải định nghĩa rõ yêu cầu về độ mới của quyền

Không có một TTL đúng cho mọi hệ thống. Trước khi thiết kế cache, hãy phân loại thao tác và viết **hợp đồng thu hồi**.

| Loại thao tác | Tài sản/ảnh hưởng | Chính sách tham khảo |
| --- | --- | --- |
| Đọc tài liệu thực sự công khai | Dữ liệu không cần quyền người dùng | Có thể cache nội dung theo quy tắc công khai; không biến tài liệu riêng tư thành public |
| Đọc dữ liệu nội bộ ít nhạy cảm | Tác động giới hạn, có thể chấp nhận độ trễ | Có thể cân nhắc TTL ngắn khi nghiệp vụ chấp nhận cửa sổ stale |
| Xem điểm cá nhân | Dữ liệu cá nhân | Xác định mức thu hồi yêu cầu; tránh cache `ALLOW` nếu không chứng minh được tính mới cần thiết |
| Xuất bảng điểm hàng loạt | Dữ liệu nhạy cảm trên nhiều người | Thường cần quyết định mới tại thời điểm tạo, thực thi và tải |
| Sửa điểm, cấp quyền, thay tenant | Thay đổi quan trọng, nguy cơ cao | Ưu tiên kiểm tra quyền có thẩm quyền tại điểm thực hiện, không dựa vào `ALLOW` cũ |
| Tác vụ khẩn cấp có quyền cao | Năng lực rộng, thời hạn ngắn | Kiểm tra hiện hành, giới hạn phiên/quyền và ghi nhận sử dụng |

Đây là ví dụ **định hướng theo rủi ro**, không phải mức SLA tiêu chuẩn. Hệ thống thực phải xác định được: **sau khi thu hồi, tối đa bao lâu một yêu cầu mới có thể còn được chấp nhận theo thiết kế?** Nếu câu trả lời là “phải dừng ngay”, cache `ALLOW` độc lập với nguồn quyền không thể bảo đảm yêu cầu ấy.

### Một phép tính giúp nhìn rõ rủi ro

Giả sử `ALLOW` cache có TTL 120 giây, được nạp tại `t0`. Quyền bị thu hồi tại `t0 + 1 giây`. Nếu không có invalidation đáng tin, cache có thể tiếp tục được dùng gần **119 giây** sau khi thu hồi. Số này là **cửa sổ stale lý thuyết của mục cache**, chưa tính job chạy chậm, URL ký hoặc các cache khác.

TTL chỉ giới hạn tuổi của **một** bản ghi, không tự bảo đảm thời gian thu hồi end-to-end. Nếu có `stale-while-revalidate` hoặc chế độ `stale-if-error`, cửa sổ có thể bị kéo dài vượt TTL nếu cơ chế được cấu hình như vậy.

## 6. Thiết kế cache key: quyết định nào được tái sử dụng?

Một decision cache cần khóa tương ứng với đúng ngữ cảnh đã được đánh giá:

```text
DecisionKey = (
  authenticated_principal_id,
  credential_or_session_scope, nếu ảnh hưởng tới quyết định,
  tenant_id,
  action,
  resource_type,
  resource_id,
  policy_revision,
  relevant_attribute_or_relation_revision,
  other_context_that_changes_authorization
)
```

Danh sách trên là **mô hình**, không phải yêu cầu bắt buộc đưa mọi trường vào một chuỗi. Nếu không có revision đáng tin cho một điều kiện có thể thay đổi, phải xét TTL, invalidation và chính sách bỏ cache phù hợp.

### Phản ví dụ về khóa cache quá rộng

```ts
// PHẢN VÍ DỤ: không dùng cho phân quyền theo tài nguyên.
const key = `permission:${actor.id}`;
const allowed = await cache.get(key);
if (allowed === "true") return exportGrades(courseId);
```

Kết quả `ALLOW` cho một lớp có thể bị dùng cho lớp khác; hành động đọc cũng có thể bị dùng cho hành động xuất.

### Ví dụ khóa có phạm vi rõ hơn

```ts
// Pseudocode minh họa một phần key cho policy trên lớp.
type Scope = {
  actorId: string;
  tenantId: string;
  action: "grades.view" | "grades.export";
  resourceType: "course";
  resourceId: string;
  policyRevision: string;
};

function decisionCacheKey(s: Scope): string {
  return JSON.stringify([
    "authz-decision-v1",
    s.actorId,
    s.tenantId,
    s.action,
    s.resourceType,
    s.resourceId,
    s.policyRevision
  ]);
}
```

**Cảnh báo:** thêm `policyRevision` không tự bảo đảm tính mới. Nếu revision chỉ thay khi sửa policy nhưng **không thay khi thu hồi phân công**, kết quả vẫn stale. Mọi thuộc tính làm thay đổi quyền đều phải được tính trong chiến lược hiệu lực.

Không dùng `tenantId` hoặc `role` nhận từ query/header do client tự khai làm nguồn sự thật. Các giá trị cần đến từ danh tính, tài nguyên và dữ liệu có thẩm quyền.

## 7. Cách kiểm soát stale decision

### 7.1. Không cache `ALLOW` cho hành động nhạy cảm

Đây là phương án dễ lập luận nhất khi yêu cầu thu hồi nghiêm ngặt: kiểm tra quyết định hiện hành trước mỗi thao tác nhạy cảm. Nếu nguồn phân quyền không khả dụng, không thực hiện hành động đó. Cần thiết kế độ sẵn sàng của PDP để giảm gián đoạn.

**Giới hạn:** gọi PDP mỗi lần vẫn chưa tự bảo đảm nguyên tử với thao tác dữ liệu. Nếu quyền có thể bị thu hồi giữa lúc kiểm tra và lúc ghi, cần giải quyết thêm **race condition/TOCTOU**.

### 7.2. TTL ngắn với mức độ stale đã được chấp nhận

Khi dữ liệu đủ ít nhạy cảm và nghiệp vụ có thể chấp nhận quyền bị thu hồi chậm trong một khoảng xác định, có thể cache `ALLOW` với tuổi tối đa ngắn. Phải ghi rõ **cửa sổ rủi ro còn lại** và không kéo dài TTL khi PDP lỗi.

TTL không được vượt thời hạn ngắn hơn của credential, phân công hoặc thông tin làm cơ sở cho quyết định.

### 7.3. Chủ động invalidation khi quyền thay đổi

Khi đổi vai trò, phân công, trạng thái lớp hoặc policy, hệ thống phát tín hiệu xóa cache liên quan. Cách này giảm thời gian stale thông thường, nhưng phải hỏi:

- Sự kiện được phát trong giao dịch đáng tin hay có thể bị mất?
- Mỗi node/cache/region có nhận sự kiện không?
- Khi node offline rồi quay lại, nó có tự nhận biết đã bỏ lỡ cập nhật?
- Có cơ chế replay hoặc so sánh revision?
- Nếu invalidation thất bại, hành động nhạy cảm xử lý thế nào?

**Event invalidation kiểu best-effort không đủ để cam kết thu hồi tức thời.** Một TTL giới hạn có thể thu hẹp thiệt hại nếu sự kiện mất, nhưng vẫn tồn tại cửa sổ stale.

### 7.4. Revision/epoch có nguồn đáng tin

Tổ chức có thể gán `policyRevision` hoặc `authorizationEpoch` và kiểm tra nó trước khi dùng quyết định cache. Ví dụ, thay đổi quyền làm tăng phiên bản của quan hệ giảng viên–lớp; quyết định cũ bị loại khi phiên bản không khớp.

Tuy nhiên, cơ chế này chỉ đáng tin nếu **mọi thay đổi ảnh hưởng quyền đều cập nhật revision**, việc đọc revision đủ mới theo hợp đồng và có chính sách khi không đọc được. Nếu revision bản thân được cache quá lâu, vấn đề stale chỉ được **dời sang một cache khác**.

### 7.5. Giới hạn token và yêu cầu tái xác minh

Token tự chứa claim có thể giảm số lần tra cứu quyền, nhưng một token còn hạn có thể tiếp tục đại diện cho quyền đã thu hồi. Có thể sử dụng token ngắn hạn, refresh có kiểm soát, introspection hoặc chính sách thu hồi phù hợp.

**Đừng đánh đồng:** token hợp lệ về chữ ký và thời gian chỉ chứng minh các thuộc tính được token thể hiện theo hợp đồng; nó không nhất thiết chứng minh quan hệ phân công hoặc quyền trên tài nguyên vẫn cập nhật tức thời.

### 7.6. Cách tiếp cận kết hợp

Một số hệ thống dùng cache ngắn hạn cho đọc ít nhạy cảm, nhưng bắt buộc quyết định mới ở các hành động như sửa điểm, tạo báo cáo hàng loạt, cấp quyền hoặc tải dữ liệu nhạy cảm. Mỗi loại hành động phải có test và owner cho chính sách độ mới.

## 8. Cache `DENY` có an toàn hơn cache `ALLOW` không?

Cache `DENY` thường không gây **mở quyền** theo kiểu stale `ALLOW`, nhưng không phải không có vấn đề:

- Sau khi người dùng được cấp quyền, cached `DENY` có thể làm **từ chối nhầm**, ảnh hưởng tính sẵn sàng.
- Một `DENY` tạo do thiếu thuộc tính hoặc lỗi hạ tầng **không** nên được ghi như kết quả chính sách từ chối lâu dài.
- Khóa cache sai có thể áp `DENY` cho chủ thể/tài nguyên khác.
- Cache `DENY` quá lâu có thể làm chậm các tình huống cần quyền cấp mới theo thời hạn khẩn.

Vì vậy nên giữ ba trạng thái rõ:

```text
ALLOW       → có bằng chứng được phép theo chính sách
DENY        → chính sách xác định không được phép
UNAVAILABLE → không có quyết định đáng tin
```

Không cache `UNAVAILABLE` dưới dạng `ALLOW`. Nếu cache lỗi tạm thời để giảm áp lực lên PDP, đó là **circuit breaker/backoff phục vụ vận hành**, không được dùng để cấp quyền ngoài ý muốn.

## 9. Fail-secure khi PDP hoặc hệ thống invalidation gặp lỗi

Phản ví dụ thường gặp:

```ts
// PHẢN VÍ DỤ: bỏ qua chính sách thu hồi khi phụ thuộc lỗi.
async function unsafeAuthorize(ctx: Context) {
  try {
    return await policyService.evaluate(ctx);
  } catch {
    return await cache.getLastAllow(ctx.actorId); // không xét tuổi/phạm vi
  }
}
```

Đường trên gây hai lỗi: lấy kết quả `ALLOW` cũ và khóa theo actor quá rộng. Nó biến sự cố của dịch vụ quyền thành năng lực ngoài kiểm soát.

### Ma trận xử lý lỗi

| Trạng thái | Hành động nguy cơ cao | Hành động đọc ít nhạy cảm có cache được phê duyệt |
| --- | --- | --- |
| PDP khỏe, trả `ALLOW` | Thực thi đúng phạm vi | Có thể dùng/ghi cache theo chính sách |
| PDP trả `DENY` | Từ chối | Từ chối hoặc cache `DENY` ngắn hạn |
| PDP timeout, không có cache | Không thực thi | Không thực thi nếu thiếu bằng chứng cho phép |
| PDP timeout, `ALLOW` cache còn tuổi hợp lệ | **Không dùng** nếu chính sách yêu cầu quyết định mới | Chỉ dùng khi độ trễ thu hồi đã được chấp nhận và các điều kiện cache còn đúng |
| PDP timeout, `ALLOW` hết hạn | Không thực thi | Không dùng stale `ALLOW`; báo gián đoạn |
| Kênh invalidation bị mất | Dựa vào quyết định mới theo chính sách nhạy cảm | Đánh giá liệu cache còn đủ điều kiện; nếu không chứng minh được thì không dùng |
| Không xác minh được tenant/resource | Không thực thi | Không suy tenant mặc định hoặc tái sử dụng quyết định của tài nguyên khác |

Không phải mọi truy vấn quyền đều cần trả HTTP `503` khi PDP lỗi: hợp đồng API có thể có mã lỗi khác hoặc chế độ giảm chức năng. Điều bất biến là **không thực hiện thao tác nhạy cảm do không có bằng chứng cho phép**.

## 10. Ví dụ TypeScript: cache có phạm vi và chính sách rủi ro rõ

Ví dụ sau là **pseudocode TypeScript** cho một dịch vụ đọc dữ liệu nội bộ được phép chấp nhận độ trễ thu hồi ngắn; chức năng xuất điểm nhạy cảm luôn gọi PDP mới. Những hàm như `currentTrustedContext`, `policyClient.evaluate`, `cache.get` và `cache.set` cần được triển khai và kiểm chứng riêng.

```ts
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";
type Action = "course.readSummary" | "grades.export";

type TrustedContext = {
  actorId: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  // Revision phải lấy từ nguồn có thẩm quyền với hợp đồng độ mới rõ.
  policyRevision: string;
  credentialExpiresAtMs: number;
};

type CachedDecision = {
  decision: "ALLOW" | "DENY";
  expiresAtMs: number;
  policyRevision: string;
};

const CACHE_ALLOW_MAX_AGE_MS = 10_000; // Ví dụ, không là mức chuẩn.
const CACHE_DENY_MAX_AGE_MS = 3_000;

function keyOf(ctx: TrustedContext): string {
  return JSON.stringify([
    ctx.actorId,
    ctx.tenantId,
    ctx.action,
    "course",
    ctx.resourceId,
    ctx.policyRevision
  ]);
}

function mayCacheAllow(action: Action): boolean {
  return action === "course.readSummary";
}

async function decide(ctx: TrustedContext, nowMs: number): Promise<Decision> {
  // Hệ thống cần bảo đảm ctx lấy từ danh tính/tài nguyên tin cậy,
  // policyRevision đủ mới và phiên chưa hết hạn.
  if (nowMs >= ctx.credentialExpiresAtMs) return "DENY";

  const key = keyOf(ctx);

  if (mayCacheAllow(ctx.action)) {
    try {
      const cached: CachedDecision | null = await cache.get(key);
      if (
        cached !== null &&
        cached.policyRevision === ctx.policyRevision &&
        nowMs < cached.expiresAtMs &&
        nowMs < ctx.credentialExpiresAtMs &&
        (cached.decision === "ALLOW" || cached.decision === "DENY")
      ) {
        return cached.decision;
      }
    } catch {
      // Cache lỗi: không biến thành ALLOW; thử PDP mới.
    }
  }

  let decision: Decision;
  try {
    decision = await policyClient.evaluate({
      actorId: ctx.actorId,
      tenantId: ctx.tenantId,
      action: ctx.action,
      resourceId: ctx.resourceId
    });
  } catch {
    return "UNAVAILABLE";
  }

  if (decision !== "ALLOW" && decision !== "DENY") {
    return "UNAVAILABLE";
  }

  if (mayCacheAllow(ctx.action)) {
    const maxAge =
      decision === "ALLOW" ? CACHE_ALLOW_MAX_AGE_MS : CACHE_DENY_MAX_AGE_MS;
    const expiresAtMs = Math.min(
      nowMs + maxAge,
      ctx.credentialExpiresAtMs
    );
    if (expiresAtMs > nowMs) {
      try {
        await cache.set(key, {
          decision,
          expiresAtMs,
          policyRevision: ctx.policyRevision
        }, expiresAtMs - nowMs);
      } catch {
        // Mất cache chỉ ảnh hưởng hiệu năng, không mở quyền.
      }
    }
  }
  return decision;
}
```

**Giới hạn có chủ đích của ví dụ:**

- `grades.export` không sử dụng `ALLOW` cache; đường xử lý thực tế chỉ thực hiện nếu `decide` trả đúng `ALLOW`.
- `course.readSummary` **có thể vẫn dùng quyền cũ tối đa gần 10 giây** sau thu hồi nếu tín hiệu thay đổi không tới kịp, ngay cả khi cache không bị lỗi; chỉ phù hợp nếu rủi ro đó được chấp nhận.
- `policyRevision` không bảo vệ khỏi thay đổi phân công hoặc trạng thái tài nguyên nếu các thay đổi đó không được cập nhật trong nguồn revision tương ứng.
- Cần xác minh `ctx` từ nguồn có thẩm quyền; nếu credential hết hạn, không dùng quyết định cũ.
- Đọc cache trả giá trị sai định dạng không được biến thành `ALLOW`. Cache và hệ thống thời gian phải có cơ chế tin cậy phù hợp; hệ thống nhiều node cần thiết kế về đồng hồ và thời hạn thực tế.
- Đọc/quyết định và tác dụng phụ không nguyên tử. Với cập nhật nhạy cảm, cần thêm kiểm soát **TOCTOU** ở tầng dữ liệu/nghiệp vụ.

Ví dụ nhằm làm rõ quyết định **được phép cache cái gì**, không phải công thức có thể sao chép vào production mà bỏ qua threat model, kiểm soát context và chính sách thu hồi.

## 11. Race condition và TOCTOU: kiểm tra đúng nhưng quá muộn

**Time-of-check to time-of-use (TOCTOU)** xuất hiện khi điều kiện quyền được kiểm tra tại thời điểm `t1`, nhưng thao tác nhạy cảm diễn ra tại `t2` sau khi điều kiện đã thay đổi.

```mermaid
sequenceDiagram
    participant U as Giảng viên
    participant A as API
    participant P as PDP
    participant R as Nguồn quyền
    participant D as CSDL điểm
    U->>A: Yêu cầu sửa điểm
    A->>P: Kiểm tra quyền sửa lớp X
    P-->>A: ALLOW tại t1
    R->>R: Thu hồi quyền tại t1 + 1
    A->>D: Ghi thay đổi tại t2
    Note over A,D: Nếu không có cơ chế phối hợp, quyền có thể đã thay đổi
```

Giảm TTL xuống 0 hoặc luôn hỏi PDP có thể **giảm khoảng thời gian stale nhưng không tự giải quyết TOCTOU**. Nếu yêu cầu đòi quyền có hiệu lực tại thời điểm commit, cần thiết kế cơ chế phù hợp, ví dụ:

- Xác minh điều kiện và thực hiện thay đổi trong **cùng ranh giới giao dịch** khi nguồn quyền/dữ liệu cho phép.
- Dùng phiên bản quyền/tài nguyên với thao tác ghi có điều kiện (optimistic concurrency), từ chối nếu revision thay đổi.
- Dùng cơ chế đồng bộ được thiết kế, bảo đảm ý nghĩa thứ tự thu hồi và hoàn tất thao tác đã bắt đầu.
- Ghi rõ định nghĩa: một thao tác được chấp nhận trước thu hồi có được phép hoàn tất sau đó hay không?

Không có một phương án nguyên tử phổ quát khi PDP nằm ở dịch vụ khác CSDL nghiệp vụ. Đó là quyết định nhất quán cần được ghi trong kiến trúc và kiểm thử tương ứng.

## 12. Quyền với job bất đồng bộ và URL tải

### 12.1. Tạo job, xử lý job, tải kết quả là ba hành động khác nhau

Trong chức năng xuất điểm:

1. **Tạo job:** giảng viên được quyền yêu cầu tạo báo cáo lúc gửi request?
2. **Worker thực thi:** quyền đã bị thu hồi trước khi worker đọc dữ liệu chưa? Nên dùng quyền theo chính sách nào?
3. **Tải kết quả:** người gọi có quyền tải báo cáo và dữ liệu gốc hiện tại không?

Không thể giả định rằng kiểm tra ở bước 1 tự cấp phép vĩnh viễn cho bước 2 và 3. Mỗi bước là một ranh giới cần xác định rõ **quyền, thời điểm đánh giá và điều kiện hết hiệu lực**.

### 12.2. Job payload không phải nguồn quyền

```json
{
  "jobId": "job-92",
  "requestedBy": "teacher-a",
  "tenantId": "tenant-a",
  "courseId": "A-C101",
  "createdAt": "2026-12-03T02:00:00Z"
}
```

Payload ở trên chỉ mô tả bối cảnh. Nếu đến từ hàng đợi hoặc nguồn không được xác minh thích hợp, nó có thể bị sai, bị lặp hoặc cũ. Worker phải lấy job từ nguồn được kiểm soát, xác định danh tính xử lý, kiểm tra phạm vi dữ liệu và thực thi cơ chế quyền đã được chọn cho thời điểm đó.

Nếu nghiệp vụ cho phép worker hoàn tất job đã được duyệt trước thu hồi, phải ghi rõ đó là **quyền thực thi được cấp có thời hạn/phạm vi**, không ngầm cho mọi job cũ chạy. Nếu yêu cầu là thu hồi ngay, worker cần xác minh lại theo cơ chế có khả năng đạt yêu cầu đó.

### 12.3. URL ký là một capability có thời hạn

Một **pre-signed URL** có thể cho phép bất kỳ ai giữ URL tải đúng object trong khoảng thời gian hiệu lực, mà không quay lại API để kiểm tra quyền người dùng. Việc rút quyền ở policy service không tự làm URL đó mất hiệu lực.

Thiết kế cần nêu:

- Thời hạn URL tối đa và đối tượng cụ thể được cấp.
- Có cần proxy tải qua API kiểm tra quyền từng lần hay không.
- Có cơ chế thu hồi object/khóa/URL trong trường hợp khẩn không.
- Cách ngăn cache CDN/proxy tiếp tục phân phối bản sao nhạy cảm.
- Rủi ro còn lại khi người dùng hợp lệ đã tải và lưu bản sao.

**Một URL khó đoán hoặc có chữ ký không tự giải quyết complete mediation theo yêu cầu quyền hiện hành.** Nó chỉ phù hợp khi mô hình quyền cho phép cấp năng lực tạm thời trong giới hạn đã định nghĩa.

## 13. Thiết kế invalidation ở quy mô nhiều node

Một API gồm nhiều instance và cache chung/riêng cần quản lý thay đổi quyền nhất quán hơn mô hình một tiến trình.

### Các phương án và đánh đổi

| Phương án | Lợi ích | Giới hạn |
| --- | --- | --- |
| TTL ngắn | Dễ triển khai, giới hạn tuổi của bản ghi | Thu hồi vẫn có thể bị trễ đến hết TTL |
| Event-driven invalidation | Thu hẹp thời gian stale khi event đến đúng | Sự kiện có thể trễ, mất hoặc nhận sai thứ tự |
| Version/epoch kiểm tra trước mỗi lần dùng | Có thể loại bản ghi cũ khi nhận biết revision thay đổi | Đọc epoch cũng cần độ mới, thậm chí thêm latency/phụ thuộc |
| Kiểm tra trực tiếp ở PDP | Phù hợp thao tác cần quyết định mới | Tăng tải/latency và cần phương án sẵn sàng |
| TTL + event + kiểm tra version | Phòng vệ nhiều lớp, giảm cửa sổ lỗi thông thường | Phức tạp vận hành; phải chứng minh các lớp thật sự độc lập |
| Không cache `ALLOW` cho thao tác nhạy cảm | Đơn giản hóa lập luận quyền mới | Không miễn trừ TOCTOU hoặc đường truy cập khác |

### Một quy trình invalidation cần kiểm chứng

```mermaid
sequenceDiagram
    participant Admin as Quản trị viên
    participant Source as Nguồn phân công
    participant E as Luồng sự kiện
    participant CA as Cache node A
    participant CB as Cache node B
    Admin->>Source: Thu hồi phân công của An
    Source-->>Admin: Xác nhận commit
    Source->>E: Sự kiện thay đổi có revision
    E->>CA: Invalidate
    E--xCB: Node B không nhận sự kiện
    Note over CB: Cache B có thể còn ALLOW cũ
    Note over Source,CB: TTL/kiểm tra revision/fail-secure quyết định giới hạn rủi ro
```

Không mặc định rằng việc “phát một event” đồng nghĩa mọi node đã bỏ bản ghi. Nếu yêu cầu thu hồi chặt, cần định nghĩa **khi nào lệnh thu hồi được coi là có hiệu lực**, điều gì xảy ra với node không xác nhận cập nhật và có thể tiếp tục phục vụ request hay không.

### Lưu ý về thứ tự sự kiện

Nếu event `grant revision=5` đến sau `revoke revision=6`, node không được tự ghi đè trạng thái mới bằng trạng thái cũ. Dùng số phiên bản tăng và quy tắc xử lý thứ tự có thể giúp giảm lỗi; vẫn cần bảo đảm phiên bản được sinh và lưu từ nguồn có thẩm quyền.

## 14. Case study: thu hồi quyền xuất điểm trong lúc cache vẫn còn

### Bối cảnh và yêu cầu

Một nền tảng học tập có 3 API node, một dịch vụ quyền, cache Redis, queue và export worker. Giảng viên An được xuất điểm lớp X tại tenant A. Nhóm muốn giảm tải PDP nên cache `ALLOW` 15 phút.

Hệ thống yêu cầu **người vừa bị thu hồi không được bắt đầu lượt xuất mới** và **không được tải báo cáo sau thu hồi**. Đây là yêu cầu khắt khe hơn mức “chậm tối đa 15 phút”.

### Thiết kế ban đầu không đáp ứng

```text
R-01: API node còn ALLOW cũ và tạo job mới.
R-02: Worker chỉ kiểm tra jobId, thực thi dù phân công mất.
R-03: API tải tin rằng ai có jobId đều được đọc.
R-04: URL ký tồn tại 1 giờ sau khi người dùng mất quyền.
R-05: Node B mất sự kiện invalidation vẫn dùng Redis/local cache.
R-06: Cache key chỉ theo userId nên lẫn quyết định giữa lớp.
```

### Quyết định kiến trúc đề xuất

1. **Không cache `ALLOW` cho `grades.export` và `grades.download`** trong đường quyết định quyền. Mỗi yêu cầu mới phải kiểm tra theo actor, action, resource, tenant và tình trạng phân công hiện hành.
2. **Xác định semantics khi thu hồi trùng với xử lý:** có thể yêu cầu xác minh ở lúc worker thực thi và quyền ở lúc tải; với nhu cầu commit nguyên tử cần thiết kế đồng bộ tương ứng.
3. **Job không là bằng chứng quyền:** lưu nguồn yêu cầu và phạm vi, giới hạn danh tính worker; xác minh lại trước xử lý theo chính sách.
4. **Không cung cấp URL ký dài hạn có đường vòng thu hồi:** dùng tải qua API có PEP hoặc cơ chế cấp capability có thể đáp ứng hợp đồng thu hồi đã thỏa thuận.
5. **Có dự phòng PDP và giới hạn tải:** nếu PDP lỗi, trả tình trạng tạm gián đoạn thay vì dùng `ALLOW` cũ.
6. **Chỉ cache phù hợp cho chức năng ít nhạy cảm:** TTL ngắn, theo dõi hit, event invalidation, version và ngưỡng cảnh báo; chấp nhận cửa sổ stale được phê duyệt riêng.

### Tiêu chí chấp nhận

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| C-01 | An còn quyền, yêu cầu xuất X | Có quyết định `ALLOW` hợp lệ, tạo job đúng X/tenant A |
| C-02 | Thu hồi rồi An yêu cầu xuất X | Không tạo job mới |
| C-03 | An yêu cầu xuất lớp Y không phụ trách | Không tạo job, không lộ dữ liệu |
| C-04 | Job của An đang chờ, quyền bị thu hồi | Worker xử lý đúng chính sách tái xác minh; không vượt phạm vi |
| C-05 | Có sẵn báo cáo, An bị thu hồi rồi tải | Không trả dữ liệu qua đường API tải theo yêu cầu hiện hành |
| C-06 | Node B không nhận event thu hồi | Không dùng local `ALLOW` để xuất/tải dữ liệu nhạy cảm |
| C-07 | PDP timeout và Redis có `ALLOW` cũ | Không thực hiện thao tác xuất/tải |
| C-08 | Người tenant B gửi `jobId` của tenant A | Không tải tệp tenant A |

### Đánh đổi và rủi ro còn lại

Không cache `ALLOW` cho chức năng nhạy cảm làm tăng số lượt đánh giá quyền và độ phụ thuộc vào PDP. Cần đặt yêu cầu độ sẵn sàng, giám sát và kế hoạch phục hồi cho PDP. Dữ liệu đã được một người có quyền tải trước thu hồi không thể tự “thu hồi khỏi thiết bị” chỉ bằng đổi policy; phải có chính sách dữ liệu và biện pháp bổ trợ.

## 15. Kiểm thử stale decision: ma trận thời gian và lỗi

Kiểm thử trạng thái quyền cần đi qua **trình tự thay đổi** chứ không chỉ gửi một request đơn lẻ.

| Ca thử | Kịch bản | Điều cần quan sát |
| --- | --- | --- |
| T-01 | `ALLOW` được cache, sau đó thu hồi quyền | Request tiếp theo tuân thủ mức stale đã cam kết |
| T-02 | Cấp quyền mới nhưng cache có `DENY` | Không từ chối nhầm quá lâu ngoài chính sách |
| T-03 | Đổi policyRevision | Kết quả cũ không bị dùng sai phiên bản |
| T-04 | Thu hồi một phân công, policy không đổi | Cache phải xử lý cả thay đổi quan hệ/thuộc tính |
| T-05 | Đổi tenant của tài nguyên | Không dùng quyết định trước đổi tenant |
| T-06 | Phiên/token hết hạn trước TTL cache | Không còn cấp quyền bằng cached ALLOW |
| T-07 | Node A nhận invalidation, node B mất sự kiện | Kết quả đáp ứng chiến lược TTL/version/fail-secure |
| T-08 | Event đến sai thứ tự | Không hồi sinh quyết định quyền cũ |
| T-09 | PDP timeout, cache ALLOW hết hạn | Không dùng stale ALLOW làm fallback |
| T-10 | Cache lỗi hoặc trả dữ liệu không hợp lệ | Không tự cho phép; PDP hoặc từ chối an toàn |
| T-11 | Job chờ rồi quyền bị thu hồi | Tái xác minh/điều kiện xử lý đúng theo hợp đồng |
| T-12 | URL ký còn hạn sau thu hồi | Đo đúng cửa sổ truy cập đã thỏa thuận; không khẳng định thu hồi tức thời nếu không có cơ chế |
| T-13 | Request hợp lệ đổi `resourceId` hoặc `action` | Cache không tái sử dụng quyết định khác phạm vi |
| T-14 | Hai thay đổi cấp/thu hồi cùng lúc | Kết quả theo thứ tự có thẩm quyền, không trộn revision |

### Test kết quả, không chỉ mã HTTP

Khi thao tác bị từ chối, kiểm tra:

- Không có báo cáo/job mới được tạo trái phép.
- Không có bản ghi điểm bị thay đổi.
- Không có dữ liệu khác tenant được đọc hoặc trả về.
- Không có tệp hoặc capability tải mới được phát hành.
- Không có side effect từ worker hoặc sự kiện bất đồng bộ phát sinh sau đó.

Một endpoint trả `403` sau khi đã tạo job vẫn thất bại về bảo mật. Cần dữ liệu thử nghiệm, môi trường cô lập và khả năng quan sát tác dụng phụ.

## 16. Ví dụ kiểm thử với đồng hồ giả lập

Mã sau là **pseudocode theo phong cách Vitest/Jest**, không phải test có thể chạy trực tiếp vì `createFixture`, `policyStub`, `clock`, `invokeExport` và `jobRepo` là các helper cần hiện thực.

```ts
describe("Complete mediation và stale decision", () => {
  it("không dùng ALLOW cũ để xuất điểm sau thu hồi", async () => {
    const fx = await createFixture();
    const actor = fx.teacherA;
    const course = fx.courseA;
    const before = await fx.jobRepo.count();

    await fx.policyStub.allow(actor, "grades.export", course);
    await fx.invokeExport(actor, course); // lần đầu hợp lệ
    const afterAllowed = await fx.jobRepo.count();
    expect(afterAllowed).toBe(before + 1);

    await fx.policyStub.revoke(actor, "grades.export", course);
    // Giả lập node còn cache ALLOW cũ; hành động nhạy cảm phải bỏ qua.
    await fx.cache.seedAllow(actor, "grades.export", course, 60_000);

    const result = await fx.invokeExport(actor, course);
    expect([403, 404]).toContain(result.status); // Chọn đúng mã theo API thật.
    expect(await fx.jobRepo.count()).toBe(afterAllowed);
  });

  it("không kéo dài ALLOW sau TTL khi PDP lỗi", async () => {
    const fx = await createFixture();
    await fx.cache.seedAllow(
      fx.teacherA, "course.readSummary", fx.courseA, 10_000
    );
    fx.clock.advanceBy(10_001);
    await fx.policyStub.timeout();

    const decision = await fx.evaluateSummaryPermission(
      fx.teacherA, fx.courseA
    );
    expect(decision).toBe("UNAVAILABLE");
  });
});
```

Với mã chạy thật, dùng chính sách response code nhất quán và thiết lập policy stub, cache, thời gian theo thứ tự chính xác. Nếu `seedAllow` chỉ đặt TTL tương đối, đồng hồ giả lập và cache phải dùng cùng hợp đồng thời gian. Một test ở hàm policy đơn lẻ chưa thay cho integration test xuyên API–worker–DB–storage.

## 17. Những sai lầm thường gặp

**“Complete mediation nghĩa là cứ có cache thì sai.”** Cache không tự vi phạm nguyên tắc; vấn đề là quyết định cache còn hợp lệ theo chính sách của lần truy cập hiện tại hay không.

**“TTL 5 phút chắc chắn an toàn.”** Không có thời hạn phổ quát. Với quyền phải thu hồi tức thời, 5 phút vẫn quá dài. Với tính năng ít nhạy cảm, mức phù hợp phải được phê duyệt rõ.

**“Có sự kiện invalidation nên không còn stale.”** Một node có thể mất event, thứ tự có thể sai và bản sao có thể trễ. Cần xác định hành vi khi sự kiện không đến.

**“Gắn policyVersion vào cache key là giải quyết xong.”** Thay đổi quan hệ, thuộc tính hoặc tenant có thể không làm đổi policyVersion; chính version cũng có thể được đọc từ cache cũ.

**“Token có chữ ký đúng thì quyền luôn mới.”** Chữ ký bảo vệ tính xác thực/toàn vẹn của claim theo giao thức, không tự cập nhật quyền đã thu hồi sau khi token phát hành.

**“Cache DENY không có tác hại.”** Có thể làm từ chối nhầm khi người dùng được cấp quyền; lưu lỗi `UNAVAILABLE` thành `DENY` vĩnh viễn còn làm gián đoạn chức năng.

**“API đã kiểm tra ở lúc tạo job nên worker khỏi cần quan tâm.”** Job có thể chạy sau thay đổi quyền, có thể bị lặp hoặc bị làm sai phạm vi. Cần chính sách rõ cho thời điểm thực thi.

**“Pre-signed URL vẫn đi qua quyền người dùng.”** Sau khi cấp URL, hệ thống lưu trữ có thể chấp nhận URL mà không hỏi lại API. Phải xem đó là capability riêng có thời hạn và rủi ro thu hồi.

**“Tắt cache là giải quyết mọi race.”** Quyền có thể thay đổi giữa kiểm tra và thao tác; cần xác định hợp đồng TOCTOU/commit cho nghiệp vụ nhạy cảm.

**“Có HTTP 403 là đã an toàn.”** Không đủ nếu job, tệp hoặc thay đổi dữ liệu đã xảy ra trước khi trả lỗi.

## 18. Bài tập thực hành: chọn chính sách cache theo risk

Một hệ thống quản lý kết quả học tập có bốn chức năng:

1. Đọc danh sách khóa học công khai.
2. Xem thông tin tiến độ nội bộ ít nhạy cảm của giảng viên.
3. Xuất CSV điểm của toàn lớp.
4. Cấp quyền quản trị trường.

Hiện tại tất cả đều dùng `ALLOW` cache TTL 30 phút, cache key chỉ là `userId` và Redis không nhận được sự kiện thu hồi từ nguồn phân công.

**Yêu cầu:** đề xuất chính sách cho từng chức năng; định nghĩa cache key phù hợp; chọn phương án thu hồi; xác định hai loại lỗi cần fail-secure; viết tối thiểu sáu ca kiểm thử và mô tả rủi ro còn lại.

### Hướng giải tham khảo

| Chức năng | Hướng thiết kế | Lý do |
| --- | --- | --- |
| Danh sách khóa học công khai | Cache **dữ liệu công khai** theo chính sách xuất bản | Không phụ thuộc quyền cá nhân; cần bảo đảm không đưa dữ liệu riêng tư vào cache |
| Tiến độ nội bộ ít nhạy cảm | Có thể cân nhắc cache ALLOW TTL ngắn, key đủ scope, invalidation | Chỉ khi có chấp thuận về độ trễ thu hồi và thuộc tính liên quan |
| Xuất CSV điểm lớp | Không tái sử dụng ALLOW cũ; kiểm tra ở tạo, thực thi, tải theo hợp đồng | Dữ liệu nhiều người, phạm vi rộng, hậu quả lộ cao |
| Cấp quyền quản trị | Quyết định quyền mới có thẩm quyền tại thao tác; kiểm soát TOCTOU | Đặc quyền cao, yêu cầu thời điểm chặt chẽ |

Các key phải phân biệt `subject, tenant, action, resource` cùng những yếu tố thay đổi quyền. Nếu hệ thống không có kênh cập nhật quan hệ/phân công đáng tin, không thể chỉ dùng `policyVersion` để giải quyết stale. Khi PDP timeout hoặc không xác minh được tenant, không được tiếp tục thao tác nhạy cảm dựa trên cache `ALLOW` cũ.

**Sáu test tối thiểu:** đổi lớp cùng tenant; chéo tenant; thu hồi rồi xuất CSV; PDP timeout còn cache ALLOW; thêm quyền sau DENY cache; node mất event invalidation. Nên bổ sung kiểm thử job chờ sau thu hồi, URL ký và race lúc commit.

**Rủi ro còn lại:** nếu chọn TTL ngắn cho đọc ít nhạy cảm, vẫn có thể có khoảng thời gian ngắn dùng quyền đã thu hồi. Phải ghi rõ giới hạn, giám sát và cách thay đổi thiết kế nếu yêu cầu nghiệp vụ trở nên nghiêm ngặt hơn.

## 19. Checklist review cache quyết định quyền

- [ ] Đã phân biệt decision cache, data cache, attribute cache và token chứa claim?
- [ ] Có ma trận `subject–action–resource–context–time` cho các hành động cần bảo vệ?
- [ ] Chỉ tái sử dụng quyết định cache trong phạm vi đã được đánh giá?
- [ ] Quyền trên lớp, tenant, job và action không bị trộn do cache key thiếu chiều?
- [ ] Có hợp đồng về thời gian thu hồi tối đa cho từng loại thao tác?
- [ ] Đã xác định quyền nào **không được cache ALLOW**?
- [ ] TTL không kéo dài quá thời hạn credential hoặc điều kiện quyền tương ứng?
- [ ] Có chính sách invalidation khi đổi vai trò, quan hệ, tài nguyên và policy?
- [ ] Có thiết kế khi event mất, đến trễ, sai thứ tự hoặc node offline?
- [ ] Cơ chế revision/epoch có bao trùm những thay đổi quan trọng và đủ mới không?
- [ ] Cached DENY có TTL phù hợp, không gộp nhầm lỗi `UNAVAILABLE`?
- [ ] Khi PDP/cache lỗi, không dùng stale ALLOW làm fallback cho thao tác nhạy cảm?
- [ ] Mọi điểm truy cập (API, worker, tải tệp, bản sao/CDN) đều có chính sách kiểm tra phù hợp?
- [ ] Đã xác định semantics khi quyền đổi giữa lúc kiểm tra và lúc thực thi/commit?
- [ ] Job chờ, URL ký và dữ liệu cache có cơ chế thu hồi hoặc giới hạn rủi ro rõ ràng?
- [ ] Có test thu hồi, cấp quyền mới, TTL, policy revision, chéo tenant, multi-node và fault injection?
- [ ] Test từ chối có xác minh **không có tác dụng phụ trái phép**?
- [ ] Có người sở hữu chính sách cache, cảnh báo tỷ lệ cache-hit, lỗi invalidation và rủi ro còn lại?

## 20. Điểm cần ghi nhớ

**Cache quyền và nguy cơ stale decision** là bài toán đánh đổi giữa tốc độ, tính sẵn sàng và tính đúng đắn của phân quyền theo thời gian. Theo **complete mediation**, mỗi đường truy cập cần được bảo vệ bởi quyết định **còn hợp lệ cho đúng người, hành động, tài nguyên, tenant, bối cảnh và thời điểm**. Một `ALLOW` cũ không tự trở thành quyền hiện hành chỉ vì token còn hạn hoặc cache chưa hết TTL. Hãy chọn chính sách độ mới theo rủi ro, giới hạn cache key/TTL, quản lý thu hồi và invalidation, xác định TOCTOU cho thao tác nhạy cảm và kiểm thử cả đường lỗi lẫn tác dụng phụ. Khi không có bằng chứng quyền đủ mới, lựa chọn an toàn là **không mở rộng quyền**, đồng thời thiết kế độ sẵn sàng của cơ chế kiểm soát thay vì bỏ qua nó.
