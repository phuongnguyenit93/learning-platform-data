# Impersonation banner: cảnh báo trực quan khi truy cập thay mặt người dùng

## Mục tiêu học tập

Khi nhân viên hỗ trợ truy cập hệ thống **dưới ngữ cảnh của một tài khoản khác** để tái hiện lỗi, họ rất dễ quên rằng thao tác hiện tại không diễn ra trong phiên làm việc thông thường. Hậu quả có thể là trả lời sai danh tính, sửa nhầm dữ liệu, gửi thông báo thay người dùng hoặc thực hiện hành động nhạy cảm ngoài phạm vi hỗ trợ.

**Impersonation banner** là thành phần giao diện **nêu rõ và liên tục** rằng người vận hành đang ở **chế độ truy cập thay mặt người khác** (*impersonation mode*), cho biết đối tượng đang được đại diện và cung cấp cách **kết thúc chế độ này**. Nó phải nhất quán với **trạng thái phiên được server xác minh**, không biến thành một nhãn do client tự bật/tắt.

Bài thuộc chương **Impersonation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Trọng tâm của module là phân quyền theo **subject–action–resource–context**, phân biệt authentication với authorization, thực hành RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi server-side, kiểm toán và kiểm thử truy cập. Banner là một **kiểm soát nhận biết ngữ cảnh** hỗ trợ những cơ chế đó, **không thay thế** chúng.

Sau khi học, bạn có thể:

1. Giải thích **mục đích, giới hạn bảo mật và nội dung bắt buộc** của impersonation banner.
2. Phân biệt **actual operator**, **represented user**, **effective authorization context** và **workload**, tránh nhầm danh tính trong UI.
3. Thiết kế banner **luôn nhận thấy được, có thể truy cập bằng bàn phím/screen reader, phù hợp mobile**, không chỉ dựa vào màu.
4. Đồng bộ banner với **lifecycle phiên**: bắt đầu, đang hoạt động, hết hạn, kết thúc, lỗi xác minh và chuyển trang/tab.
5. Thiết kế **session-context API** từ server cùng ví dụ React/TypeScript và CSS để hiển thị banner an toàn.
6. Tách thao tác **End impersonation** khỏi logout, bảo vệ CSRF, invalidation, session rotation và chống dùng lại lịch sử.
7. Xây dựng **ma trận kiểm thử** chức năng, accessibility, cross-tab, UI spoofing, stale state, tenant, audit và no-side-effect.

## 1. Impersonation banner giải quyết vấn đề gì?

Hãy xét ứng dụng đào tạo nhiều tenant:

```text
Operator: nhân viên hỗ trợ Hoa, có quyền support:impersonate giới hạn
Target:  học viên An, thuộc tenant-A
Case:    ticket SUPPORT-217 về lỗi hiển thị khóa học
Mode:    support đang xem ứng dụng dưới ngữ cảnh An
```

Nếu toàn bộ giao diện trông hệt phiên đăng nhập thông thường của An, Hoa có thể:

- Quên mình đang thao tác thay người khác, rồi thay đổi dữ liệu học tập.
- Gửi tin nhắn hoặc thực hiện chức năng mà mình không được ủy quyền trong chế độ hỗ trợ.
- Nhầm sang một tab khác vẫn ở phiên impersonation.
- Sao chép ảnh chụp màn hình mà không nhận ra đang chứa dữ liệu của An.
- Không biết cách kết thúc chế độ, để phiên hỗ trợ tồn tại quá lâu.
- Nhìn một avatar/tên An trên thanh điều hướng và tưởng mình đã đăng nhập bình thường thành An.

Banner giúp **nhận biết liên tục**: người vận hành được nhắc rằng đây là **chế độ đặc biệt, có thời hạn và phạm vi**.

### Ví dụ minh họa

```text
┌──────────────────────────────────────────────────────────────────────┐
│ CHẾ ĐỘ TRUY CẬP THAY MẶT NGƯỜI DÙNG                                 │
│ Bạn (nhân viên hỗ trợ Hoa) đang xem dưới ngữ cảnh tài khoản An       │
│ Case SUPPORT-217 · Tenant A · Hết hạn 15:30                         │
│                                          [Kết thúc chế độ hỗ trợ]     │
├──────────────────────────────────────────────────────────────────────┤
│              Nội dung ứng dụng đang được xem                         │
└──────────────────────────────────────────────────────────────────────┘
```

Đây là **ví dụ copy và bố cục**, không phải một UI được render thực tế. Cách hiển thị tên/ID và case ID phải tuân thủ chính sách riêng tư.

### Banner là kiểm soát nhận biết, không phải ranh giới authorization

Một banner xuất hiện **không chứng minh** request đã được cấp quyền đúng. Một banner bị ẩn **không được làm mất/đổi** quyền thực tế trên server. Ranh giới bảo mật là **session và authorization server-side**; banner giúp người vận hành hiểu mình đang ở ngữ cảnh nào và thực hiện việc kết thúc phiên.

## 2. Phân biệt operator, represented user và effective context

Trong impersonation, ít nhất phải phân biệt hai identity:

| Khái niệm | Ví dụ | Phải dùng vào việc gì? |
| --- | --- | --- |
| **Actual operator / actor** | Hoa, nhân viên hỗ trợ | Xác thực, kiểm tra `support:impersonate`, audit trách nhiệm |
| **Represented user / target** | An, học viên | Ngữ cảnh giao diện và dữ liệu được truy cập |
| **Support impersonation session** | `imp-217-01` | Phiên đặc quyền có scope, TTL, case và revocation |
| **Target tenant** | tenant-A | Giới hạn dữ liệu/authorization theo tổ chức |
| **Workload identity** | support-api hoặc worker | Danh tính kỹ thuật, không thay actual operator |
| **Effective permission** | Theo policy hỗ trợ và target/resource | Không mặc định bằng tất cả quyền của An hoặc Hoa |

Banner nên dùng từ ngữ giúp tránh nhầm lẫn:

> **Bạn (Hoa) đang truy cập thay mặt tài khoản An.**

Không nên chỉ hiển thị:

> **Đã đăng nhập: An**

vì câu này có thể làm mất thông tin rằng **Hoa vẫn là actor thật**.

### Impersonation khác delegation

- **Delegation:** An chủ động trao một tập hành động có giới hạn cho Bình; Bình vẫn hành động bằng danh tính Bình.
- **Impersonation:** Hoa được quyền vào một chế độ đặc biệt để **trải nghiệm hoặc thao tác dưới ngữ cảnh An** theo policy hỗ trợ, với audit phân biệt Hoa và An.

Cả hai cần nguồn quyền, phạm vi, thời hạn và actor thật, nhưng **không dùng banner impersonation để thay thế policy delegation**. Nếu ứng dụng có cả hai chế độ, UI phải gắn nhãn chính xác, không gọi mọi hoạt động thay mặt là “đã đăng nhập thành người dùng”.

## 3. Banner phải truyền đạt những gì?

Một banner tốt trả lời ngay những câu hỏi:

1. **Tôi đang ở chế độ gì?** — Truy cập thay mặt người dùng/hỗ trợ.
2. **Ai thực sự đang thao tác?** — Operator đã xác thực.
3. **Đang xem dưới danh tính của ai?** — Target user.
4. **Phạm vi nào đang áp dụng?** — Tenant/case hoặc quyền hỗ trợ khi phù hợp.
5. **Khi nào chế độ kết thúc?** — Thời điểm hết hạn hoặc trạng thái phiên.
6. **Làm sao thoát?** — Nút kết thúc dễ thấy, không nhầm logout.

| Thông tin | Cần thiết? | Nguyên tắc |
| --- | --- | --- |
| Nhãn chế độ impersonation | **Bắt buộc theo mẫu UX này** | Có chữ rõ, không chỉ icon/màu |
| Target user | Rất quan trọng | Dùng nhãn đủ phân biệt, hạn chế PII |
| Actual operator | Rất hữu ích | Tránh che giấu người thực hiện |
| Nút kết thúc | Thiết yếu | Thao tác thực, có trạng thái thành công/thất bại |
| Tenant/workspace | Khi đa tenant | Chỉ hiển thị giá trị đã xác minh |
| Case/ticket | Khi policy hỗ trợ có case | Đừng lộ dữ liệu nhạy cảm trong case |
| Thời gian hết hạn | Hữu ích | Server là nguồn thời hạn |
| Quyền hạn bị chặn | Tùy nhu cầu | Mô tả đúng policy, không hứa quyền không tồn tại |
| Session/trace ID | Không cần cho người dùng thường | Có thể đặt trong phần chi tiết hỗ trợ |

### Không đưa secrets vào banner

Không hiển thị access token, refresh token, session cookie, secret nội bộ hoặc signed URL. Nếu cần trace ID cho support, hãy dùng ID không thể tự dùng làm credential và phù hợp chính sách log/visibility.

### Target label và quyền riêng tư

Tên đầy đủ hoặc email có thể chứa dữ liệu cá nhân. Trong môi trường nhạy cảm, banner có thể hiển thị:

```text
Đang truy cập thay mặt: Tài khoản học viên #4721
Tenant: Trường A
Case: SUPPORT-217
```

Nếu người vận hành cần đối chiếu tên/email, chỉ hiển thị mức dữ liệu đủ cho tác vụ được phép; không dùng banner như kênh vô tình tiết lộ PII trong ảnh chụp hoặc màn hình công cộng.

## 4. Vị trí và mức độ nhận biết của banner

Banner nên **đáng chú ý, ổn định, dễ đọc và khó bị bỏ lỡ** khi di chuyển trong ứng dụng.

### Bố cục khuyến nghị

```text
┌───────────────────────────────────────────────────────────────────┐
│ Header ứng dụng / navigation chính                                │
├───────────────────────────────────────────────────────────────────┤
│ ! CHẾ ĐỘ TRUY CẬP THAY MẶT NGƯỜI DÙNG                              │
│ Hoa đang xem dưới ngữ cảnh An · Tenant A · Kết thúc lúc 15:30      │
│                                    [Kết thúc chế độ]               │
├───────────────────────────────────────────────────────────────────┤
│ Nội dung trang                                                     │
│ ...                                                               │
└───────────────────────────────────────────────────────────────────┘
```

Có thể đặt banner ngay trên nội dung hoặc cố định ở cạnh trên của viewport, tùy ứng dụng. **Không có một vị trí CSS duy nhất đúng cho mọi bố cục**, nhưng cần đảm bảo:

- Banner xuất hiện trên tất cả **view hỗ trợ impersonation**.
- Không bị header sticky, dialog, snackbar hoặc thanh điều hướng che khuất.
- Không chặn đường đến nút kết thúc trên mobile.
- Không làm nội dung quan trọng bị đặt dưới phần tử fixed mà người dùng không cuộn tới được.
- Khi mở dialog hoặc full-screen flow, vẫn có tín hiệu chế độ impersonation tương đương.
- Không chỉ hiển thị trên trang “bắt đầu impersonation”, rồi biến mất sau route change.

### Không dùng một icon nhỏ thay cho banner

Một icon hình mặt nạ ở góc header dễ bị bỏ qua; người vận hành có thể không hiểu ý nghĩa. Cần **dòng chữ rõ và luôn tồn tại** trong toàn bộ phiên.

**Kết luận về thiết kế:** banner không phải thông báo toast tự biến mất sau vài giây. Toast có thể báo “Đã bắt đầu chế độ hỗ trợ”, nhưng banner mới là tín hiệu liên tục.

## 5. Nội dung hiển thị: copy an toàn và không nhập nhằng

Một số lựa chọn:

| Tình huống | Copy rõ ràng |
| --- | --- |
| Phiên đang hoạt động | **Chế độ truy cập thay mặt người dùng.** Bạn đang xem dưới ngữ cảnh tài khoản An. |
| Có thông tin operator | **Hoa (hỗ trợ) đang truy cập thay mặt An.** |
| Có hạn giờ | **Phiên hỗ trợ kết thúc lúc 15:30.** |
| Không thể xác minh phiên | **Không thể xác minh trạng thái chế độ hỗ trợ. Tạm dừng thao tác và thử lại.** |
| Phiên hết hạn | **Phiên truy cập thay mặt đã hết hạn.** Trở lại trang hỗ trợ. |
| Đang kết thúc | **Đang kết thúc chế độ truy cập thay mặt...** |
| Kết thúc thành công | **Đã kết thúc chế độ truy cập thay mặt.** Bạn đã trở về phiên hỗ trợ của mình. |

### Những copy nên tránh

- “Xin chào An!” **một mình** mà không nói operator đang impersonating.
- “Đăng nhập thành công với An” nếu thực tế hệ thống chỉ chuyển effective context.
- “Bạn có toàn quyền như An” nếu scope hỗ trợ có giới hạn.
- “Ẩn cảnh báo” với nút close cho toàn phiên, khiến operator quên trạng thái.
- “Thoát tài khoản” nếu thao tác chỉ dừng impersonation.
- “Phiên đã kết thúc” **ngay khi bấm** trước khi server xác nhận.

### Khi màn hình quá nhỏ

Có thể rút gọn:

```text
[!] ĐANG TRUY CẬP THAY MẶT AN
    Hoa · Tenant A
    [Kết thúc]
```

Nội dung phải giữ **nhãn chế độ + target + nút kết thúc**; thông tin phụ như case hoặc thời điểm có thể chuyển thành dòng thứ hai hoặc vùng “Chi tiết”.

## 6. Thị giác và khả năng truy cập (accessibility)

**Dựa vào màu sắc đơn thuần là không đủ.** Người dùng gặp khó khăn về phân biệt màu, dùng màn hình tương phản thấp hoặc screen reader vẫn phải hiểu đang ở chế độ đặc biệt.

### Các nguyên tắc

1. Có **text label** cho trạng thái impersonation.
2. Dùng icon cảnh báo như tín hiệu bổ sung, không phải thông tin duy nhất.
3. Kiểm tra **độ tương phản văn bản/nền**, gồm hover, focus, disabled.
4. Nút kết thúc có tên accessible rõ nghĩa, kích thước click/touch phù hợp.
5. Có **focus indicator** khi dùng bàn phím.
6. Banner không chiếm focus vô cớ ở mọi lần render.
7. Khi **chuyển vào/ra chế độ**, thông báo thay đổi qua live region phù hợp.
8. Tránh thông báo live region lặp vô hạn mỗi lần dữ liệu timer thay đổi.
9. Hỗ trợ tăng cỡ chữ/zoom và mobile reflow.
10. Không dùng animation nhấp nháy; tôn trọng reduced motion.

### Vai trò ARIA

Một khu vực banner có thể dùng:

```html
<section
  role="status"
  aria-label="Trạng thái truy cập thay mặt người dùng"
>
  <strong>Chế độ truy cập thay mặt người dùng</strong>
  <p>Hoa đang xem dưới ngữ cảnh tài khoản An.</p>
  <button type="button">
    Kết thúc chế độ truy cập thay mặt
  </button>
</section>
```

`role="status"` thường mang ngữ nghĩa thông báo **polite**. Nếu trạng thái có rủi ro khẩn cấp (ví dụ phát hiện session không thể xác minh), có thể sử dụng một thông báo lỗi có mức ưu tiên phù hợp **mà không lạm dụng** `role="alert"` cho mọi update.

Không nên tự động focus banner ở **mỗi route change**, vì phá luồng đọc của người dùng dùng bàn phím. Khi vừa bắt đầu chế độ, có thể đưa focus tới heading trạng thái hoặc xác nhận thay đổi nếu quy trình UX yêu cầu, nhưng cần test với screen reader thật.

## 7. Banner không được là cơ chế cấp hoặc thu hồi quyền

Một ví dụ sai:

```ts
// SAI: frontend dùng banner làm nguồn thẩm quyền.
const canEditUserData = uiState.isImpersonating;

// SAI: người dùng có thể ẩn banner mà server ngầm coi đã kết thúc.
function closeBanner() {
  localStorage.setItem("impersonation", "false");
}
```

Client-side state chỉ nên giúp **hiển thị**. Server phải:

- Xác thực actual operator.
- Kiểm tra `support:impersonate` trên target và tenant theo policy.
- Tạo **impersonation session** có scope, TTL và audit.
- Tự xác định actor và target của từng request.
- Kiểm tra chức năng và đối tượng theo context phù hợp.
- Hủy/thu hồi session khi kết thúc.
- Không cho request giả `isImpersonating=false` hoặc `targetId=...` để đổi authority.

### Vị trí của banner trong kiến trúc

```text
AUTHENTICATION + AUTHORIZATION (server):
  quyết định ai có quyền và API nào được thực thi

SESSION CONTEXT API (server):
  trả về trạng thái impersonation tin cậy để hiển thị

IMPERSONATION BANNER (UI):
  giúp operator nhận biết trạng thái và thoát chế độ

AUDIT (server):
  ghi actual actor, target, action, resource, outcome
```

Một banner không xuất hiện do lỗi frontend là **sự cố UX/kiểm soát nhận biết** cần xử lý. Nhưng hệ thống vẫn phải giữ authorization đúng khi frontend hỏng.

## 8. Trạng thái phiên và state machine của banner

Banner không chỉ có “bật/tắt”. Nên mô hình hóa trạng thái rõ ràng.

```mermaid
stateDiagram-v2
  [*] --> Checking
  Checking --> Ordinary: confirmed ordinary session
  Checking --> Impersonating: active impersonation session
  Checking --> Unavailable: context fetch/validation failed
  Ordinary --> Impersonating: start succeeded on server
  Impersonating --> Ending: user requests end
  Impersonating --> Expired: session expired/revoked
  Impersonating --> Unavailable: context cannot be verified
  Ending --> Ordinary: server confirmed termination
  Ending --> Unavailable: termination result uncertain
  Expired --> Ordinary: revalidate/recover to operator session
  Unavailable --> Checking: retry verification
```

### Từng trạng thái hiển thị gì?

| Trạng thái UI | Hiển thị | Được thao tác? |
| --- | --- | --- |
| `checking` | “Đang xác minh trạng thái phiên…” | Không phơi bày trang nhạy cảm chưa xác minh |
| `ordinary` | Không có impersonation banner | Chỉ quyền của operator trong phiên thường |
| `impersonating` | Banner đầy đủ, nút kết thúc | Theo policy server; có thể hạn chế action nhạy cảm |
| `ending` | Giữ dấu hiệu impersonation, nút loading/disabled | Không cho nhấn kết thúc nhiều lần gây race |
| `expired` | Thông báo hết hạn, hướng về operator session | Không tiếp tục dùng quyền đã hết hạn |
| `unavailable` | Thông báo không xác minh được, nút thử lại | Không đoán thành ordinary và tiếp tục nhạy cảm |

**Không nên xóa banner ngay khi gọi API stop.** Nếu server trả lỗi, operator có thể vẫn đang impersonating. UI cần giữ thông tin trạng thái hoặc chuyển sang **unavailable** để kiểm tra lại; chỉ nói “đã kết thúc” khi server xác nhận.

### Phiên hết hạn khi tab đang mở

Dù UI còn banner với thời điểm hết hạn cũ, server phải từ chối request khi session đã expired. UI nên refresh context khi tab focus lại, khi đổi route và khi đến điểm hết hạn; không dựa vào timer client như ranh giới bảo mật.

## 9. Server là nguồn sự thật cho banner

Một endpoint phù hợp:

```http
GET /api/session/context
Cookie: application_session=...
Accept: application/json
```

Trả trạng thái **được xác định bởi server**, không nhận `targetUserId` từ client để tự đoán mode.

Ví dụ phiên hỗ trợ thường:

```json
{
  "kind": "ordinary",
  "operator": {
    "id": "operator-Hoa",
    "displayLabel": "Hoa (hỗ trợ)"
  }
}
```

Ví dụ phiên impersonation:

```json
{
  "kind": "impersonating",
  "operator": {
    "id": "operator-Hoa",
    "displayLabel": "Hoa (hỗ trợ)"
  },
  "representedUser": {
    "id": "user-An",
    "displayLabel": "An — tài khoản học viên"
  },
  "tenant": {
    "id": "tenant-A",
    "displayLabel": "Trường A"
  },
  "caseLabel": "SUPPORT-217",
  "expiresAt": "2026-12-02T08:30:00Z",
  "sessionVersion": 7
}
```

Ở đây, các trường display label được dùng để **hiển thị** chứ không làm permission. API không cần trả access token, role matrix nội bộ hoặc dữ liệu riêng tư không cần thiết.

### HTTP caching

Đối với context nhạy cảm, backend nên gửi:

```http
Cache-Control: no-store
Content-Type: application/json
X-Content-Type-Options: nosniff
```

Không để CDN/shared cache trộn session context của hai operator hoặc hai target. Cũng phải xem xét browser bfcache, SSR và hydration để không hiển thị nhầm màn hình thường khi thực tế đang impersonating.

### Kiểm tra dữ liệu trả về

Client cần xử lý JSON sai schema hoặc thiếu field như **không thể xác minh**, không suy `kind !== "impersonating"` thành ordinary.

```ts
// SAI: kind bất kỳ ngoài "impersonating" -> ordinary.
const isNormal = response.kind !== "impersonating";
```

Một trạng thái `ordinary` được công nhận chỉ khi server trả chính xác schema hợp lệ cho trạng thái đó.

## 10. Khởi tạo impersonation phải đi trước banner

Banner chỉ được bật sau khi server **đã cho phép và khởi tạo thành công** một phiên impersonation.

```mermaid
sequenceDiagram
    participant O as Support operator
    participant UI as UI / Banner
    participant API as Server PEP
    participant PDP as Authorization PDP
    participant SS as Session Store
    O->>UI: Chọn "Truy cập thay mặt An"
    UI->>API: POST /support/impersonations
    API->>PDP: support:impersonate(operator, An, tenant, case)
    PDP-->>API: Permit + conditions
    API->>SS: Create scoped, time-limited session
    SS-->>API: Stored and active
    API-->>UI: Success; context can be reloaded
    UI->>API: GET /session/context
    API-->>UI: impersonating + operator + target
    UI-->>O: Hiển thị banner liên tục
```

Những điều thường phải kiểm tra trước start:

- Operator được authentication xác minh.
- Permission `support:impersonate` và scope tenant/target theo RBAC/ABAC.
- Ticket/case, mục đích, thời hạn và approval/MFA nếu chính sách yêu cầu.
- Target user có tồn tại và đủ điều kiện được impersonate không.
- Các action bị hạn chế trong chế độ hỗ trợ.
- Audit việc bắt đầu và giới hạn phiên.

**Không bật banner chỉ vì một nút frontend được bấm.** Nếu API start từ chối, giao diện không được giả vờ đang truy cập thay mặt An.

## 11. Phải giữ cả operator identity và represented identity

Một cách thiết kế context:

```ts
type VerifiedImpersonationContext = {
  impersonationSessionId: string;
  actualOperatorId: string;
  representedUserId: string;
  tenantId: string;
  issuedAtMs: number;
  expiresAtMs: number;
  sessionVersion: number;
  permittedScope: readonly string[];
  caseId: string | null;
};
```

Đây là **model server-side**, không phải payload được tin khi client gửi. Tại mỗi request, PEP cần kiểm chứng session và evaluate đúng context.

### Hai dạng quyền không được nhập làm một

1. **Quyền bắt đầu/chuyển chế độ:** operator có được impersonate target hay không?
2. **Quyền thực hiện action trong chế độ:** action nào cho phép, trên resource nào, dưới điều kiện nào?

Một thiết kế có thể lấy quyền target làm **trần khả năng đọc**, đồng thời cấm hành động nhạy cảm như gán role, xóa tài khoản, thanh toán, xuất dữ liệu hàng loạt hoặc chốt điểm. Không nên mặc định “impersonate = mọi quyền của user” nếu policy không nói vậy.

Banner có thể ghi `“Một số hành động nhạy cảm bị giới hạn”` khi đúng, nhưng **các giới hạn phải được backend thực thi**, không phải chỉ bằng disable nút.

### Audit phải bảo toàn hai identity

```text
actualOperatorId = operator-Hoa
representedUserId = user-An
action = course:read
resource = course-42
impersonationSessionId = imp-217-01
```

Không ghi `actorId=user-An` như thể An đã tự truy cập, vì như vậy đánh mất nguồn gốc của hành động hỗ trợ.

## 12. React/TypeScript: kiểu dữ liệu cho banner

Ví dụ UI dưới đây dùng React + TypeScript. Đây là mã **minh họa có thể chuyển vào dự án**, cần gắn với router, CSRF, session API và thiết kế state của ứng dụng cụ thể. Nó không tự thực thi authorization.

### 12.1. Hợp đồng API dành cho UI

```tsx
type IdentityLabel = {
  id: string;
  displayLabel: string;
};

type SessionContext =
  | {
      kind: "ordinary";
      operator: IdentityLabel;
    }
  | {
      kind: "impersonating";
      operator: IdentityLabel;
      representedUser: IdentityLabel;
      tenant: IdentityLabel;
      caseLabel: string | null;
      expiresAt: string;
      sessionVersion: number;
    };

type BannerState =
  | { kind: "checking" }
  | { kind: "unavailable" }
  | { kind: "ending"; previous: Extract<SessionContext, {
      kind: "impersonating"
    }> }
  | SessionContext;
```

Dùng union tách `ordinary` và `impersonating` giúp không vô tình hiển thị banner với target trống. Nhưng TypeScript type **không validate JSON runtime**; cần schema/decoder kiểm tra dữ liệu từ API.

### 12.2. Kiểm tra dữ liệu trước khi hiển thị

```tsx
function isLabel(value: unknown): value is IdentityLabel {
  if (!value || typeof value !== "object") return false;
  const row = value as Record<string, unknown>;
  return typeof row.id === "string" &&
    row.id.length > 0 &&
    typeof row.displayLabel === "string" &&
    row.displayLabel.trim().length > 0;
}

function decodeSessionContext(value: unknown): SessionContext {
  if (!value || typeof value !== "object") {
    throw new Error("Invalid session context");
  }

  const row = value as Record<string, unknown>;
  if (row.kind === "ordinary" && isLabel(row.operator)) {
    return { kind: "ordinary", operator: row.operator };
  }

  if (
    row.kind === "impersonating" &&
    isLabel(row.operator) &&
    isLabel(row.representedUser) &&
    isLabel(row.tenant) &&
    (row.caseLabel === null ||
      typeof row.caseLabel === "string") &&
    typeof row.expiresAt === "string" &&
    Number.isFinite(Date.parse(row.expiresAt)) &&
    Number.isInteger(row.sessionVersion) &&
    (row.sessionVersion as number) >= 0
  ) {
    return row as Extract<SessionContext, {
      kind: "impersonating"
    }>;
  }

  throw new Error("Unknown or malformed session mode");
}
```

Đoạn code chỉ là decoder cơ bản. Production cần giới hạn độ dài label, xử lý trường tùy chọn và schema version; server vẫn phải bảo vệ **nguồn session**. Validate response không khiến một session ID do client tạo thành đáng tin.

### 12.3. Thành phần banner có nội dung và nút kết thúc

```tsx
import React from "react";

type Impersonating = Extract<SessionContext, {
  kind: "impersonating"
}>;

function ImpersonationBanner({
  context,
  ending,
  onEnd,
}: {
  context: Impersonating;
  ending: boolean;
  onEnd: () => void;
}) {
  const expiryLabel = new Intl.DateTimeFormat("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
  }).format(new Date(context.expiresAt));

  return (
    <section
      className="impersonation-banner"
      role="status"
      aria-label="Trạng thái truy cập thay mặt người dùng"
      data-testid="impersonation-banner"
    >
      <div className="impersonation-banner__content">
        <strong className="impersonation-banner__heading">
          Chế độ truy cập thay mặt người dùng
        </strong>

        <p>
          {context.operator.displayLabel} đang truy cập dưới
          ngữ cảnh tài khoản{" "}
          <strong>{context.representedUser.displayLabel}</strong>.
        </p>

        <p className="impersonation-banner__metadata">
          Tenant: {context.tenant.displayLabel}
          {context.caseLabel
            ? " · Case: " + context.caseLabel
            : ""}
          {" · "}Hết hạn: {expiryLabel}
        </p>
      </div>

      <button
        type="button"
        onClick={onEnd}
        disabled={ending}
        aria-label="Kết thúc chế độ truy cập thay mặt người dùng"
      >
        {ending ? "Đang kết thúc…" : "Kết thúc chế độ"}
      </button>
    </section>
  );
}
```

React tự escape text node; **không dùng `dangerouslySetInnerHTML`** để đưa tên/email/caseLabel vào banner. Label do backend trả vẫn cần lọc dữ liệu và hạn chế thông tin nhạy cảm.

`Intl.DateTimeFormat` sử dụng locale/zone của client nếu không chỉ định zone; thời điểm hết hạn phải được backend lưu ở định dạng có timezone và logic server xác định hiệu lực. Banner chỉ **diễn giải** thời gian cho người xem.

## 13. React: boundary giữ banner đồng bộ với session

Thành phần nên đặt ở **app shell** bao phủ mọi route hỗ trợ impersonation, không nằm trong một trang riêng có thể unmount khi chuyển hướng.

### 13.1. Tải session context và xử lý trạng thái không xác định

```tsx
import React, {
  useCallback, useEffect, useRef, useState,
} from "react";

type BoundaryProps = {
  children: React.ReactNode;
  csrfToken: string; // Lấy từ cơ chế CSRF đáng tin của ứng dụng.
};

function ImpersonationBoundary({
  children, csrfToken,
}: BoundaryProps) {
  const [state, setState] = useState<BannerState>({
    kind: "checking",
  });
  const requestSequence = useRef(0);

  const refresh = useCallback(async () => {
    const seq = ++requestSequence.current;
    try {
      const response = await fetch("/api/session/context", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
      });
      if (!response.ok) throw new Error("Session context failed");

      const decoded = decodeSessionContext(await response.json());
      if (seq === requestSequence.current) {
        setState(decoded);
      }
    } catch {
      if (seq === requestSequence.current) {
        setState({ kind: "unavailable" });
      }
    }
  }, []);

  useEffect(() => {
    void refresh();

    const onFocus = () => void refresh();
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        void refresh();
      }
    };

    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibility);

    // Đồng bộ bổ sung; KHÔNG phải cơ chế thu hồi quyền.
    const intervalId = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void refresh();
      }
    }, 30_000);

    return () => {
      requestSequence.current++;
      window.removeEventListener("focus", onFocus);
      document.removeEventListener(
        "visibilitychange", onVisibility,
      );
      window.clearInterval(intervalId);
    };
  }, [refresh]);

  const endImpersonation = async () => {
    if (state.kind !== "impersonating") return;
    const previous = state;
    setState({ kind: "ending", previous });

    try {
      const response = await fetch(
        "/api/support/impersonations/current/end",
        {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "X-CSRF-Token": csrfToken,
          },
        },
      );
      if (!response.ok) throw new Error("End failed");

      // Không tự mặc định đã ordinary; server xác nhận
      // ngữ cảnh thực tế bằng endpoint authoritative.
      await refresh();
    } catch {
      setState({ kind: "unavailable" });
    }
  };

  if (state.kind === "checking" ||
      state.kind === "unavailable") {
    return (
      <main className="session-state-blocked" role="status">
        <h1>Đang xác minh chế độ truy cập</h1>
        <p>
          {state.kind === "unavailable"
            ? "Không thể xác minh phiên. Tạm dừng thao tác."
            : "Đang tải ngữ cảnh phiên từ máy chủ."}
        </p>
        {state.kind === "unavailable" && (
          <button type="button" onClick={() => void refresh()}>
            Thử lại
          </button>
        )}
      </main>
    );
  }

  const active = state.kind === "impersonating"
    ? state
    : state.kind === "ending"
      ? state.previous
      : null;

  return (
    <>
      {active && (
        <ImpersonationBanner
          context={active}
          ending={state.kind === "ending"}
          onEnd={() => void endImpersonation()}
        />
      )}
      <div className="app-content">{children}</div>
    </>
  );
}
```

### Những giới hạn cần bổ sung trong ứng dụng thật

Đây là **mẫu học tập**, chưa giải quyết mọi race của ứng dụng production:

- Trong khi `ending`, các child components vẫn hiển thị; các thao tác nhạy cảm phải được server chặn và có thể cần khóa tương tác tại UI.
- Sau `end`, nếu API stop thành công nhưng fetch context trả lỗi, UI đi vào `unavailable` chứ không giả ordinary.
- Sau khi stop, nên điều hướng bằng `location.replace(...)` tới trang hỗ trợ để tránh giữ tài liệu target trên màn hình. Chỉ điều hướng sau khi backend xác nhận/đã giải quyết trạng thái phiên.
- Có thể có nhiều `refresh` đồng thời; sequence giúp tránh một số response cũ ghi đè mới, nhưng application cần **session version** và cơ chế invalidation phù hợp khi chuyển mode.
- Khi start/stop ở tab khác, một bản cập nhật cache UI có thể đến chậm. Server phải **luôn** kiểm quyền ở mỗi request.
- Trong ứng dụng SSR/hydration, nên lấy authoritative context từ server trước khi render nội dung nhạy cảm, không để “flash” chế độ ordinary.
- CSRF token phải được sinh/kiểm chứng bởi hệ thống an toàn; không chấp nhận chuỗi do client tự tuyên bố là hợp lệ.
- Nếu backend start/stop có session rotation, cần điều hướng hoặc rehydrate đúng cơ chế authn/session thực tế.

**Bài học cốt lõi:** component không tự chứng minh an toàn; **server session context** điều khiển UI, **server authorization** điều khiển quyền.

## 14. CSS: dễ thấy nhưng không chặn nội dung hoặc thao tác

Ví dụ CSS:

```css
.impersonation-banner {
  position: sticky;
  top: 0;
  z-index: 100;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.75rem 1rem;
  border: 2px solid #754400;
  background: #fff4cf;
  color: #2b1c00;
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.12);
}

.impersonation-banner__heading {
  display: block;
  font-size: 1rem;
  font-weight: 800;
  letter-spacing: 0.01em;
}

.impersonation-banner p {
  margin: 0.2rem 0;
}

.impersonation-banner__metadata {
  font-size: 0.875rem;
}

.impersonation-banner button {
  min-height: 2.75rem;
  padding: 0.55rem 0.85rem;
  border: 2px solid currentColor;
  border-radius: 0.3rem;
  background: #2b1c00;
  color: #fff;
  cursor: pointer;
  font-weight: 700;
}

.impersonation-banner button:focus-visible {
  outline: 3px solid #0047ab;
  outline-offset: 3px;
}

.impersonation-banner button:disabled {
  opacity: 0.7;
  cursor: progress;
}

.session-state-blocked {
  max-width: 46rem;
  margin: 3rem auto;
  padding: 1.5rem;
}

@media (max-width: 40rem) {
  .impersonation-banner {
    flex-direction: column;
    align-items: stretch;
  }

  .impersonation-banner button {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .impersonation-banner,
  .impersonation-banner button {
    animation: none;
    transition: none;
  }
}
```

Các màu là ví dụ; cần kiểm tra contrast thực tế theo design system, dark mode, high contrast và các trạng thái tương tác. `position: sticky` có thể bị ảnh hưởng bởi scroll container, overflow và stacking context; **phải thử trên layout thực**. Không dùng `z-index: 999999` rồi coi là đã giải quyết mọi vấn đề: dialog, mobile browser bars và full-screen editor có thể nằm ở stacking context khác.

### Banner không chiếm không gian nội dung bất hợp lý

Nếu dùng `position: fixed`, cần bù chiều cao và xử lý safe-area inset. Nếu dùng sticky, đảm bảo không lặp nhiều banner khi nested layout. App shell nên có **một nguồn render banner toàn cục**.

## 15. Bắt đầu và kết thúc impersonation là hai security transitions

### Start

```text
ordinary operator session
   -> authorize support:impersonate
   -> create scoped impersonation session
   -> confirm active state
   -> render banner and target context
```

### End

```text
active impersonation session
   -> POST end (CSRF/session-authenticated)
   -> server revoke/invalidate scoped context
   -> rotate/downgrade credentials as required
   -> return to ordinary operator session or login
   -> confirm ordinary state
   -> remove banner and target content
```

**End impersonation không nhất thiết là Logout.** Nếu sản phẩm giữ một parent operator session đáng tin, stop nên trả về phiên operator. Nếu phiên operator đã hết hạn hoặc cần xác thực lại, stop có thể yêu cầu login; không được tự hồi sinh một session không còn hợp lệ.

### Mẫu API end

```http
POST /api/support/impersonations/current/end
X-CSRF-Token: <session-bound-CSRF-value>
Cookie: application_session=...
```

Server cần:

- Xác thực request, quyền thao tác với impersonation session hiện hành.
- Kiểm CSRF/same-origin phù hợp với kiểu credentials đang dùng.
- Ghi audit end/expiry/revocation.
- Thu hồi scoped session/token/cookie theo kiến trúc.
- Không cho replay cookie/token cũ để quay lại impersonation.
- Trả về trạng thái hoặc điều hướng tin cậy, không để session fixation.
- Xử lý repeated end một cách an toàn/idempotent theo contract.

### Khi nút end lỗi

UI không được xóa banner rồi hiển thị trang operator “bình thường” nếu server chưa xác nhận. Nên báo:

> Không thể xác minh việc kết thúc chế độ. Tạm dừng thao tác và thử lại.

Có thể cho retry hoặc về trang xác thực; phương án cụ thể phụ thuộc mô hình session. Nếu backend đã thực sự end nhưng response bị mất, lần revalidation sau phải xác định đúng state.

## 16. Banner trên nhiều tab, chuyển route và reload

Operator thường mở nhiều tab:

```text
Tab 1: /courses/42
Tab 2: /students/19
Tab 3: /support/tickets/217
```

Nếu impersonation được lưu trong **cookie/session chung**, tab 1 có thể chuyển mode làm tab 2 dùng cùng credential nhưng chưa hiển thị banner. Điều này tạo **lỗ hổng nhận biết ngữ cảnh**, dù server vẫn giữ authorization.

### Cách tiếp cận an toàn

- Xác định rõ impersonation scope **per-tab** hay **shared-session**.
- Nếu shared-session: các tab phải revalidate khi focus, visibility change, navigation hoặc nhận notification.
- Có thể dùng `BroadcastChannel` hoặc browser storage event để **gợi ý refresh UI**, nhưng không tin client event làm nguồn session.
- Khi stop ở một tab, các tab khác phải phát hiện session đã kết thúc và không tiếp tục hiển thị target content nhạy cảm.
- Để tránh “flash” thông tin phiên cũ khi quay lại từ bfcache, kiểm tra ở `pageshow`/focus hoặc dùng chính sách cache phù hợp.
- API server xác thực mỗi request; tab bị stale không được tiếp tục ghi dữ liệu.

### Ví dụ BrowserChannel chỉ để đồng bộ hiển thị

```ts
// Mã minh họa. Message chỉ kích hoạt revalidate từ server.
const channel = new BroadcastChannel("support-session-mode");

channel.onmessage = event => {
  if (event.data?.type === "SESSION_MODE_MAY_HAVE_CHANGED") {
    void refreshSessionContextFromServer();
  }
};

function notifyOtherTabsAfterConfirmedTransition() {
  channel.postMessage({
    type: "SESSION_MODE_MAY_HAVE_CHANGED",
  });
}
```

**Không cho phép message client đặt `isImpersonating=false` rồi tự chuyển thành ordinary.** Một trang script cùng origin bị lỗi hoặc người dùng sửa storage không được thay authority. Trạng thái cuối phải đến từ server.

### Per-tab session không tự giải quyết mọi rủi ro

Nếu sử dụng per-tab token, cần cơ chế isolation thực sự (không chỉ lưu một key trong `sessionStorage` rồi copy được), xử lý mở tab mới, deep link, postMessage, refresh và logout. Không tuyên bố per-tab chỉ nhờ `sessionStorage` là một ranh giới bảo mật mạnh.

## 17. Ứng dụng SPA, SSR, embedded pages và full-screen mode

Banner phải tồn tại qua các luồng đặc thù:

| Loại trang | Rủi ro | Cách kiểm tra |
| --- | --- | --- |
| SPA route change | Component bị unmount | Banner đặt ở shared app shell |
| SSR/hydration | Flash trang ordinary trước khi fetch context | Server resolve mode hoặc chặn nội dung đến khi xác minh |
| Full-screen editor | Banner bị ẩn do layout | Dấu hiệu tương đương còn hiển thị |
| Modal dialog | Nút end bị che hoặc focus trap làm không tới được | Kiểm tra workflow và khả năng thoát |
| Embedded iframe | Frame không có banner, target data hiện riêng | Thiết kế thông báo ở shell hoặc mỗi surface phù hợp |
| Micro-frontend | Một app không nhận session mode | Hợp đồng mode chung, kiểm thử mọi surface |
| External link | Operator rời app rồi quay lại | Revalidate session context |
| Mobile browser | Banner cao, safe-area, viewport nhỏ | Reflow, nút đủ kích thước, không che controls |
| Native mobile app | Banner web không hiện | Thiết kế cảnh báo native tương đương |

Nếu có trang được **mở độc lập** ngoài app shell (ví dụ deep link tới báo cáo), phải quyết định rõ trang đó có hỗ trợ impersonation hay bị chặn. Không để một route mới phục vụ dữ liệu target mà quên hiển thị trạng thái.

### Banner không có nghĩa mọi view phải sửa cùng cách

Một PDF preview hoặc trình phát video có thể có thanh công cụ riêng. Có thể dùng **mode indicator tương đương**, miễn người vận hành không nhầm mình đang ở phiên thường và có thể quay về chế độ/kết thúc an toàn.

## 18. Hành động nhạy cảm trong chế độ impersonation

Một banner dễ thấy **không đủ** để ngăn lạm dụng các chức năng nhạy cảm. Server có thể cấm hoặc yêu cầu policy bổ sung cho:

- `membership:assign_role` hoặc đổi mật khẩu, MFA, recovery methods.
- `grade:finalize` và thay đổi điểm đã công bố.
- Thanh toán, hoàn tiền, thay phương thức thanh toán.
- `report:export_all`, tải dữ liệu cá nhân hàng loạt.
- `policy:publish` hoặc thao tác quản trị hệ thống.
- Gửi tin nhắn/đăng nội dung dưới danh tính target nếu chính sách không cho phép.
- Xóa tài khoản/tài nguyên hoặc thay owner/tenant.
- Xem thông tin cực kỳ nhạy cảm dù target vốn có quyền.

Ví dụ chính sách:

```text
Permit action dưới impersonation nếu:
  active impersonation session hợp lệ
  AND operator có quyền support trong tenant/target
  AND action nằm trong allowedSupportActions
  AND target/resource quyền cơ bản thỏa điều kiện liên quan
  AND action không nằm trong deniedSensitiveActions
  AND context/approval/mfa obligations đáp ứng
```

Một số hệ thống sẽ cho support **chỉ xem**, không ghi. Khi ấy banner nên nói chính xác “Chế độ chỉ xem” và UI có thể disable nút ghi để hướng dẫn; nhưng **server vẫn phải chặn write requests** dù client bỏ disabled.

### Không biến banner thành lời hứa quyền

Câu “Bạn đang truy cập như An” không có nghĩa operator được làm mọi việc An có thể làm. Có thể dùng “Đang xem dưới ngữ cảnh của An” khi mode được giới hạn; không khẳng định quyền rộng hơn policy.

## 19. Cách xác định banner đúng với tenant và object

Một operator có thể được phép impersonate user An tại tenant A nhưng không tại tenant B. Banner không được lấy tenant hiển thị chỉ từ URL hoặc selector mà không xác minh session.

### Tenant-aware context

```text
session:
  operator = Hoa
  representedUser = An
  allowedTenant = A

request:
  GET /tenants/B/courses/course-99

resource:
  course-99.tenantId = B
```

Policy phải từ chối nếu impersonation không cho B, dù user An có membership tại B hoặc client thay `X-Tenant-Id`.

| Dữ liệu | Nguồn đáng tin |
| --- | --- |
| Operator identity | Session/authentication của support |
| Target identity | Impersonation session được server cấp |
| Target tenant/scope | Session + resource repository authoritative |
| Resource tenant | Repository/backend |
| Policy và action | Server route/command, PAP/PDP |
| Banner label | API context được server tạo từ nguồn tương ứng |

Nếu người vận hành mở tenant khác trong UI, cần policy cho phép chuyển context hay yêu cầu **bắt đầu impersonation session mới**, không tự mang quyền cũ sang tenant mới. Banner phải đổi cùng trạng thái server đã xác nhận.

## 20. Banner và audit: không nhầm người thao tác với người được đại diện

Một bản ghi audit ví dụ:

```json
{
  "timestamp": "2026-12-02T08:00:00Z",
  "actualOperatorId": "operator-Hoa",
  "representedUserId": "user-An",
  "impersonationSessionId": "imp-217-01",
  "tenantId": "tenant-A",
  "caseId": "SUPPORT-217",
  "action": "course:read",
  "resourceType": "course",
  "resourceId": "course-42",
  "policyVersion": "support-impersonation-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Read",
  "traceId": "req-imp-721"
}
```

Nên phân biệt:

- **Started/Ended/Expired/Revoked:** lifecycle của impersonation session.
- **Requested action:** API nào được operator yêu cầu.
- **Authorization decision:** Permit/Deny/Indeterminate.
- **Execution outcome:** Applied/Read/Conflict/NotExecuted.
- **Actual operator:** chịu trách nhiệm thao tác.
- **Represented target:** user được dùng làm ngữ cảnh.
- **Workload:** worker/service thực hiện kỹ thuật nếu có.

**Banner không thay thế audit.** UI có thể che tên đầy đủ vì riêng tư, nhưng audit server vẫn cần định danh đủ để điều tra theo policy bảo mật và retention. Ngược lại, hiển thị tên target trong banner không cho phép log tràn dữ liệu cá nhân.

### Target user có nên được thông báo?

Đây là **quyết định sản phẩm/pháp lý/quyền riêng tư**, không tự suy rằng banner của operator sẽ hiện cho target. Có hệ thống thông báo cho người dùng về phiên hỗ trợ; có hệ thống chỉ cho operator và auditor xem, tùy chính sách. Banner là thông báo **trong giao diện operator đang impersonating**, không mặc nhiên là email hay thông báo tới tài khoản target.

## 21. Security failures và các tình huống banner không được đánh lừa

| Lỗi | Hậu quả | Thiết kế/kiểm thử |
| --- | --- | --- |
| Banner chỉ hiện lúc start | Operator quên trạng thái sau route change | Render ở app shell toàn cục |
| Banner có nút đóng vĩnh viễn | UI mất dấu hiệu dù session còn active | Không cho ẩn chỉ bằng client local state |
| Banner từ `localStorage` | Có thể bị chỉnh, stale hoặc sai tab | Đọc authoritative context từ server |
| Start bị Deny nhưng UI vẫn bật | Nhầm đang ở mode support | Chỉ hiển thị sau server confirm |
| Stop lỗi nhưng UI xóa banner | Operator tưởng đã trở về ordinary | Revalidate, giữ trạng thái uncertain |
| Target ID sai/thiếu | Operator không biết đang xem ai | Không render như ordinary nếu schema lỗi |
| Header `X-Act-As` giả | Client chọn target trái quyền | Server authenticate và authorize start |
| Ẩn banner bằng CSS ở trang khác | Không còn nhận biết chế độ | Visual/integration coverage toàn app |
| SSR hiển thị nhầm ordinary | Flash dữ liệu và nhầm mode | Gate render/SSR authoritative |
| Shared cache trộn context | Banner của operator khác hiện sai | `Cache-Control: no-store` và partition |
| Cross-tab stop chưa cập nhật | Tab cũ vẫn thấy target content | Revalidation + server enforcement |
| Banner che dialog/nút thoát | Không thể kết thúc chế độ | Z-index/focus/mobile tests |
| Screen reader không thấy trạng thái | Người dùng có thể không nhận biết | Text, role, focus, accessible controls |
| Xóa cookie ở client nhưng token còn sống | Stop không thực sự thu hồi | Server invalidate/rotate session |
| API chỉ check `isImpersonating` client | BFLA/BOLA hoặc privilege escalation | PEP server trên mỗi action |
| Audit ghi target là actor | Mất attribution operator | Tách actual operator và represented user |

### Khi banner không render

Một lỗi frontend không được làm hệ thống tự cấp quyền. Có thể chọn **fail-safe UI**: nếu không xác minh được mode hoặc thiếu thành phần cảnh báo bắt buộc, tạm chặn màn hình hỗ trợ cho đến khi khắc phục/revalidate. Server vẫn bảo vệ mọi API.

Không thể bảo đảm một người dùng kiểm soát browser không tự dùng Developer Tools để ẩn CSS; banner **không phải tamper-proof security boundary**. Đó là lý do không dùng UI làm bằng chứng cấp quyền.

### TOCTOU khi phiên bị thu hồi giữa lúc kiểm tra và ghi

Giả sử request bắt đầu khi phiên impersonation còn active; PDP trả `Permit`. Sau đó quản trị viên **thu hồi phiên** hoặc TTL hết hạn, nhưng giao dịch đang chạy mới chuẩn bị ghi dữ liệu. Đây là tình huống **time-of-check/time-of-use (TOCTOU)** nếu policy yêu cầu phiên còn hợp lệ tại commit. Một banner cập nhật đúng sau khi hết hạn **không bảo vệ** thao tác đã chạy ở backend. Domain service/transaction phải bảo toàn các điều kiện quan trọng về operator, target, impersonation-session revision, action/resource/tenant và thời điểm hiệu lực tại điểm ghi hoặc áp cơ chế nhất quán tương đương.

```text
t0: Operator Hoa impersonate An, session imp-217-01 active
t1: PDP trả Permit cho một action trong support scope
t2: Session imp-217-01 bị revoke, banner bắt đầu revalidate
t3: Request cũ cố ghi vào course-42
Expected: không commit trái policy, không emit success event
```

Kiểm thử bằng barrier hoặc transaction hook thay vì phụ thuộc timing ngẫu nhiên; đo database, outbox, job và audit **trước–sau**. Phân biệt quyết định `Permit` tại thời điểm t1 với kết quả `Conflict/NotExecuted` ở t3. Cần có cam kết rõ về hiệu lực thu hồi nếu sử dụng cache/token phân tán.

## 22. Kiểm thử chức năng banner theo trạng thái phiên

Thiết lập fixture:

```text
Operator Hoa:
  support:impersonate được cấp trong tenant A
  parent operator session đang active

Target An:
  user-An, tenant A, active

Impersonation session imp-217-01:
  operator=Hoa
  target=An
  tenant=A
  case=SUPPORT-217
  expiresAt=08:30 UTC
  status=active
```

### Ma trận hành vi

| Trạng thái/biến cố | Banner kỳ vọng | Hành vi ngoài UI |
| --- | --- | --- |
| Phiên operator thường | Không có impersonation banner | Quyền operator thông thường |
| Start thành công | Banner hiện đúng Hoa/An/tenant A | Session hỗ trợ active |
| Start bị Deny | Không giả banner active | Không có impersonation session mới |
| Đổi SPA route | Banner vẫn hiện | API tiếp tục check session |
| Reload/deep link | Banner xuất hiện trước nội dung nhạy cảm | Trạng thái lấy từ server |
| Mở tab mới cùng shared session | Banner hiện khi context được xác minh | Không dùng context từ localStorage |
| Stop thành công | Banner biến mất sau revalidation | Server revoke scoped session |
| Stop timeout | Không báo hoàn tất giả | Trạng thái unavailable/retry |
| Session hết hạn | Thông báo expired hoặc block | Không còn Permit |
| Target user bị disable | Context bị revoke/deny theo policy | Không tiếp tục impersonation |
| Operator mất `support:impersonate` | Session bị xử lý theo policy revocation | Không tiếp tục action trái quyền |
| Server trả JSON không hợp lệ | Block/Unavailable | Không suy ordinary |
| Tenant selector chuyển B | Phải xin context/policy mới | Không tự chuyển quyền tenant |
| API action bị hạn chế | Banner vẫn hiện, có thể ghi giới hạn | Server Deny và no side effect |
| Back button sau stop | Không khôi phục target view có quyền | Revalidate; page cache an toàn |

### Positive và negative controls

Cần **positive test**: một session impersonation được cấp hợp lệ thật sự hiển thị banner và người vận hành kết thúc được.

Cũng cần **negative test**: operator thiếu permission không thể start, dù frontend cố hiển thị banner qua cách chỉnh DOM. Test backend phải chứng minh không có session được tạo và không truy cập target data.

## 23. Ví dụ Playwright: banner tồn tại qua route và reload

Các đoạn mã dưới đây là **minh họa**; selectors và auth fixtures cần được tích hợp vào ứng dụng thật.

```ts
import { test, expect } from "@playwright/test";

test("banner stays visible during impersonation navigation", async ({
  page,
}) => {
  // Fixture server đã tạo phiên Hoa -> An hợp lệ.
  await signInAsSupportOperator(page, "Hoa");
  await startApprovedImpersonation(page, "user-An");

  await page.goto("/courses");
  const banner = page.getByTestId("impersonation-banner");

  await expect(banner).toBeVisible();
  await expect(banner).toContainText(
    "Chế độ truy cập thay mặt người dùng",
  );
  await expect(banner).toContainText("An");
  await expect(banner).toContainText("Hoa");

  await page.goto("/courses/course-42");
  await expect(banner).toBeVisible();

  await page.reload();
  await expect(banner).toBeVisible();
});

test("end action returns to ordinary server session", async ({
  page,
}) => {
  await signInAsSupportOperator(page, "Hoa");
  await startApprovedImpersonation(page, "user-An");

  await page.getByRole("button", {
    name: "Kết thúc chế độ truy cập thay mặt người dùng",
  }).click();

  // Cần điều hướng/revalidate theo implementation thực tế.
  await expect(page.getByTestId("impersonation-banner"))
    .not.toBeVisible();

  const context = await page.evaluate(async () => {
    const response = await fetch("/api/session/context", {
      credentials: "same-origin",
      cache: "no-store",
    });
    return response.json();
  });

  expect(context.kind).toBe("ordinary");
});
```

Một test chỉ check banner biến mất có thể **PASS sai** nếu frontend đơn giản ẩn DOM. Test trên còn đọc server context. Tuy nhiên, phải bổ sung backend integration test để chắc chắn **cookie/token cũ không truy cập được target sau stop**, vì một context endpoint cũng có thể lỗi wiring.

### Test start bị từ chối

```text
Given: Operator Huy không có support:impersonate cho tenant A.
When:  Huy gọi POST start để truy cập thay mặt An.
Then:  API trả Deny/403 theo contract.
And:   không có impersonation session được tạo.
And:   /api/session/context vẫn ordinary.
And:   frontend không hiện banner như thể start thành công.
And:   dữ liệu riêng của An không được trả.
```

## 24. Unit test cho trạng thái UI và dữ liệu hiển thị

Ngoài E2E, cần test component riêng:

```tsx
import { render, screen, fireEvent } from "@testing-library/react";
import { expect, it, vi } from "vitest";

const impersonatingContext: Impersonating = {
  kind: "impersonating",
  operator: {
    id: "operator-Hoa",
    displayLabel: "Hoa (hỗ trợ)",
  },
  representedUser: {
    id: "user-An",
    displayLabel: "An",
  },
  tenant: {
    id: "tenant-A",
    displayLabel: "Trường A",
  },
  caseLabel: "SUPPORT-217",
  expiresAt: "2026-12-02T08:30:00Z",
  sessionVersion: 7,
};

it("shows operator and represented user separately", () => {
  const onEnd = vi.fn();
  render(
    <ImpersonationBanner
      context={impersonatingContext}
      ending={false}
      onEnd={onEnd}
    />,
  );

  expect(
    screen.getByText("Chế độ truy cập thay mặt người dùng"),
  ).toBeTruthy();
  expect(screen.getByText(/Hoa \(hỗ trợ\)/)).toBeTruthy();
  expect(screen.getByText("An")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", {
    name: "Kết thúc chế độ truy cập thay mặt người dùng",
  }));
  expect(onEnd).toHaveBeenCalledTimes(1);
});

it("disables end while end request is in progress", () => {
  render(
    <ImpersonationBanner
      context={impersonatingContext}
      ending={true}
      onEnd={() => {}}
    />,
  );

  expect(screen.getByRole("button", {
    name: "Kết thúc chế độ truy cập thay mặt người dùng",
  }).hasAttribute("disabled")).toBe(true);
});
```

Test component không chứng minh backend đã ngăn mọi bypass. Một người vẫn có thể tự dựng HTML banner bằng Developer Tools; authorization và audit không thể dựa vào điều đó.

## 25. Accessibility test: không chỉ nhìn screenshot

Những trường hợp cần kiểm chứng thủ công và tự động:

1. **Keyboard-only:** Tab đến nút kết thúc, Enter/Space kích hoạt đúng.
2. **Screen reader:** Có thể nhận biết đang ở impersonation, tên operator và target.
3. **Focus:** Không bị chuyển focus vô cớ ở mỗi route.
4. **Live announcements:** Khi bắt đầu/kết thúc, thông tin được công bố hợp lý; không thông báo lại mỗi 1 giây.
5. **Contrast:** Văn bản, nút, focus indicator, disabled state đạt tiêu chuẩn áp dụng.
6. **Zoom 200–400%:** Nội dung không chồng, nút còn thao tác được.
7. **Mobile:** Nút có kích thước touch phù hợp, không che controls hoặc safe area.
8. **High contrast/dark mode:** Thông báo không biến mất vì màu nền/theme.
9. **Reduced motion:** Không nhấp nháy hoặc chuyển động gây khó chịu.
10. **Localization:** Tên dài, tiếng Việt có dấu, ngôn ngữ RTL nếu sản phẩm hỗ trợ.
11. **Dialog/full-screen:** Banner hoặc mode indicator tương đương còn rõ.
12. **Error state:** Khi session không thể xác minh, thông báo và nút retry được đọc đúng.

### Không chỉ kiểm tra aria-label

Việc có `aria-label` không đảm bảo UI dùng được. Cần kiểm tra **thứ tự đọc, focus và trạng thái thực tế** trên trình duyệt/screen reader mục tiêu. Automation có thể hỗ trợ phát hiện một số lỗi, nhưng không thay kiểm thử thủ công.

## 26. Security test: banner và server phải nhất quán

Ma trận security scenario:

| Tình huống | Kỳ vọng UI | Kỳ vọng server |
| --- | --- | --- |
| Client set `isImpersonating=true` | Có thể hiện giả DOM nếu bị sửa local | **Không** cấp impersonation permission |
| Client ẩn banner bằng CSS | UI bị tác động cục bộ | Authorization không thay đổi |
| Client gửi `X-Act-As=user-An` | Banner không tự đổi target | Server không tin header giả |
| Operator không có `support:impersonate` | Start không báo success | Deny, không tạo session |
| Session đã revoked, tab stale | Revalidation chặn/đổi trạng thái | Mọi action nhạy cảm Deny |
| Stop ở tab 1, tab 2 còn mở | Tab 2 sớm revalidate | Token/session cũ không còn quyền |
| Đổi target từ An sang Bình bằng query param | Không tự đổi banner | Phải qua start/authorization mới |
| Tenant A sang B | Banner phải phản ánh context tin cậy | Không dùng quyền A để đọc B |
| Operator mất role hỗ trợ | UI cập nhật theo revalidation | Session bị từ chối/thu hồi theo policy |
| Network lỗi khi stop | Không nói đã kết thúc | Không assume state; không side effect |
| SSR/cache trả context của người khác | Không hiển thị session chéo | `no-store`, session-bound responses |
| API báo 403 nhưng đã queue job | Banner có thể vẫn đúng | **Lỗi:** không được gây side effect trái quyền |

### Kiểm thử no-side-effect

Một request trái quyền trong impersonation nên xác minh:

- Không có bản ghi DB bị ghi/xóa.
- Không tạo event/outbox nghiệp vụ.
- Không enqueue job/email/webhook làm thay target.
- Không cấp role/token hoặc đổi mật khẩu.
- Không tạo file export mới.
- Không có dữ liệu tenant khác trong response.
- Audit ghi actual operator và Deny/NotExecuted.

**Một mã HTTP 403 không đủ**, bởi API có thể đã ghi trước khi từ chối.

## 27. Luồng end impersonation trong nhiều tab và back navigation

Tình huống:

```text
08:00  Hoa mở tab A impersonating An.
08:05  Hoa mở tab B xem bài nộp của An.
08:10  Hoa bấm End ở tab A.
08:11  Hoa quay lại tab B bằng nút Back.
```

Mục tiêu:

- Tab A chỉ báo end success sau server confirmation.
- Tab B phát hiện context đã thay đổi, không tiếp tục tự xem như impersonating.
- API target ở tab B từ chối nếu session đã end.
- Back/bfcache không làm sống lại session đã thu hồi.
- Nếu target content nhạy cảm có thể còn trong DOM/history, ứng dụng cần chính sách xóa dữ liệu hoặc điều hướng lại khi mode hết hiệu lực.

### Kiểm soát bfcache

Có thể nghe sự kiện `pageshow`:

```ts
window.addEventListener("pageshow", event => {
  // Page restored from history/BFCache: revalidate.
  if (event.persisted) {
    void refreshSessionContextFromServer();
  }
});
```

Đây chỉ là **cơ chế refresh UI**, không thay kiểm tra server. Với trang chứa dữ liệu nhạy cảm, còn cần cân nhắc headers cache, lifecycle và hành vi trình duyệt mục tiêu.

### Kết thúc ở một thiết bị không tự kết thúc thiết bị khác

Nếu operator có nhiều thiết bị/session, policy cần xác định stop chỉ kết thúc **phiên impersonation hiện hành** hay tất cả phiên impersonation có cùng target. Banner nên phản ánh đúng phạm vi, không tuyên bố “mọi thiết bị đã thoát” nếu chỉ kết thúc một session.

## 28. Quan sát, vận hành và theo dõi chất lượng banner

Banner là một thành phần nhạy cảm về an toàn thao tác, nên có các tín hiệu vận hành:

- Tỷ lệ session impersonation được khởi tạo thành công nhưng client không tải được context.
- Tỷ lệ màn hình/route có banner khi mode active.
- Session bị hết hạn nhưng client không chuyển trạng thái.
- Số lần stop thất bại hoặc không xác minh được.
- Lỗi cross-tab stale mode và cache context.
- Khác biệt operator/represented user giữa audit và UI response.
- Lỗi accessibility và tương phản sau khi đổi theme/layout.
- Thời gian từ server revoke đến khi UI phát hiện, **không nhầm** với thời gian quyền thực tế bị thu hồi ở backend.

### Không đo bằng dữ liệu nhạy cảm

Telemetry không cần lưu tên đầy đủ, email hoặc nội dung học viên. Có thể ghi trace IDs, session ID đã được bảo vệ, trạng thái mode, route class, mã lỗi và version thiết kế theo chính sách bảo mật.

### Khi cần incident response

Nếu có dấu hiệu banner không hiển thị đúng trên một route hoặc stop không thực sự revoke session, cần coi đó là **vấn đề an toàn hỗ trợ**. Điều tra đồng thời: log start/end, session store, audit action, side effects và các API đã gọi; không chỉ sửa CSS.

## 29. Bài tập thực hành

Một nền tảng đào tạo có nhân viên hỗ trợ Hoa, người dùng An thuộc tenant A và một case hỗ trợ hợp lệ. Hệ thống có React SPA, API REST, GraphQL, worker export và hai loại phiên: operator session và impersonation session.

**Yêu cầu:**

1. **Thiết kế copy banner** nêu rõ actual operator, represented target, tenant, thời điểm hết hạn và nút kết thúc. Giải thích cách hạn chế PII.
2. **Vẽ state machine** gồm checking, ordinary, impersonating, ending, expired và unavailable. Mỗi trạng thái có UI/interaction nào?
3. **Định nghĩa session-context API** trả dữ liệu nào cho UI, cache policy và kiểm tra schema/unknown mode thế nào?
4. **Đặt banner ở app shell** để không mất khi route change. Mô tả SSR/hydration, full-screen và mobile.
5. **Viết React component** dùng semantic text, accessible button, layout responsive, status announcement hợp lý.
6. **Thiết kế API start/end** với RBAC/ABAC, tenant, target, case, TTL, CSRF, audit và session invalidation.
7. **Đảm bảo không dùng banner làm authorization**: server kiểm tra action/resource trong mọi request.
8. **Thiết kế multi-tab**: focus/visibility/bfcache revalidation và sự khác nhau giữa UI event với nguồn quyền authoritative.
9. **Lập ma trận tối thiểu 12 ca kiểm thử**: start Permit/Deny, route change, reload, stop success/error, expired session, target switch, tenant switch, keyboard, screen reader, client storage tampering và stale tab.
10. **Kiểm thử no-side-effect** khi operator cố thực hiện action bị cấm như `membership:assign_role` hoặc `grade:finalize` trong mode hỗ trợ.
11. **Thiết kế audit** ghi operator, target, impersonation session, action/resource, policy version và outcome.
12. **Phân tích một sự cố**: banner biến mất sau khi mở GraphQL course detail ở micro-frontend, nhưng server vẫn đang impersonating. Vì sao phải khắc phục dù backend giữ permission đúng?

### Câu hỏi tự đánh giá

**Tình huống:** Hoa đang truy cập thay mặt An. Sau khi bấm “Kết thúc”, frontend lập tức đặt `localStorage.isImpersonating=false` và ẩn banner; API stop trả `500` nên impersonation session phía server vẫn active. Hoa tiếp tục sửa một khóa học, tưởng mình đã về phiên thường.

**Đáp án:** Đây là lỗi **không đồng bộ trạng thái UI với server** và dễ gây thao tác sai danh tính. UI không được báo đã thoát khi server chưa xác nhận. Cần chuyển sang trạng thái `ending/unavailable`, revalidate authoritative session context, chặn thao tác nhạy cảm khi chưa xác minh, thực hiện stop/retry theo cơ chế an toàn và audit. Backend vẫn phải đánh giá quyền đối với từng action; **ẩn banner không được thay đổi security context**.

## Ghi nhớ

**Impersonation banner là tín hiệu trực quan, liên tục và dễ tiếp cận** để người vận hành biết mình đang **truy cập thay mặt ai**, dưới **danh tính operator nào**, trong **phạm vi và thời hạn nào**, cùng cách **kết thúc chế độ**. Banner phải xuất hiện nhất quán qua route, tab và reload; không chỉ là toast hoặc icon nhỏ. Thiết kế cần quan tâm accessibility, mobile, privacy, copy rõ nghĩa và trạng thái lỗi.

**Banner không cấp quyền, không chứng minh danh tính và không thay thế audit.** Server phải giữ riêng actual operator và represented user, kiểm tra `support:impersonate` cùng từng action/resource/tenant, tạo/thu hồi impersonation session có scope và TTL, thực thi fail closed và kiểm toán nguồn hành động. **Chỉ xóa banner sau khi trạng thái kết thúc đã được xác minh; nếu không thể xác minh, phải hiển thị tình trạng không chắc chắn thay vì giả định phiên thường.**
