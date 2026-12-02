# Delegation chain: Chuỗi ủy quyền nhiều cấp trong Authorization

## 1. Delegation chain giải quyết bài toán gì?

Trong hệ thống cộng tác, một chủ thể đôi khi cần **ủy quyền một phần khả năng thực hiện công việc** cho chủ thể khác. Người nhận có thể tiếp tục giao một phần việc cho một dịch vụ hoặc người khác. Khi quyền được chuyển qua nhiều bước, hệ thống phải xác minh **toàn bộ chuỗi ủy quyền (delegation chain)**, thay vì chỉ tin rằng chủ thể cuối đang cầm một token hoặc có tên trong một danh sách.

Ví dụ ứng dụng SaaS báo cáo của tenant `T1`:

```text
Alice (người có quyền báo cáo tại T1)
  └─ ủy quyền cho Bình quyền report:export trên R42 đến 17:00
       └─ Bình giao job R42 cho report-worker với thời hạn đến 16:30
            └─ Worker gọi API xuất báo cáo R42
```

Để cho phép worker xuất R42, backend cần kiểm tra **Alice có thẩm quyền tạo ủy quyền ban đầu**, Bình có quyền **tái ủy quyền**, grant cho worker **không rộng hơn grant của Bình**, mọi grant còn hiệu lực, resource thuộc tenant được phép, worker đúng là chủ thể nhận cuối, và action thực sự được bảo vệ ở server.

Một grant cho phép `report:read` **không thể tự trở thành** `report:export` ở bước sau. Grant cho R42 **không tự mở** R43. Được ủy quyền ở tenant T1 **không tạo quyền** ở T2. Token còn hạn **không đủ** nếu grant nguồn đã bị thu hồi hoặc policy yêu cầu tái đánh giá ở lúc thực thi.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, kiến thức này mở rộng mô hình **subject – action – resource – context**, phân biệt authentication với authorization, phối hợp RBAC/ABAC, quyền object và tenant, enforcement tại server, quản lý policy, audit và kiểm thử lỗ hổng truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **delegation trực tiếp**, **subdelegation**, **impersonation**, **service delegation** và **permission grant**.
2. Mô hình hóa chuỗi `delegator → delegatee → ... → actor cuối` với từng grant có scope và thời hạn rõ ràng.
3. Giải thích nguyên tắc **attenuation**: quyền có thể thu hẹp, không được tự mở rộng qua từng hop.
4. Kiểm tra quyền **sử dụng**, quyền **ủy quyền** và quyền **tái ủy quyền** như những quyết định riêng.
5. Thiết kế kiểm soát tenant, object, audience, MFA, depth, expiry, revocation, policy version và audit trail.
6. Thực thi tại PEP/PDP bằng dữ liệu tin cậy, phòng confused deputy, token replay và TOCTOU.
7. Viết negative test cho chuỗi giả mạo, grant hết hạn, đường quyền sai action, cạnh chéo tenant và job chạy muộn.

## 2. Thuật ngữ và ranh giới trách nhiệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Root principal** | Chủ thể có thẩm quyền nguồn, bắt đầu việc ủy quyền | Alice |
| **Delegator** | Chủ thể tạo grant cho người khác ở một hop | Alice; tiếp theo là Bình |
| **Delegatee** | Chủ thể nhận grant ở hop tương ứng | Bình; tiếp theo là worker |
| **Acting principal** | Chủ thể thật đang gọi chức năng bảo vệ | `report-worker` |
| **Delegated authority** | Tập quyền được grant cho mục đích và phạm vi xác định | `report:export` trên R42 |
| **Delegation grant** | Bản ghi hoặc bằng chứng cho một lần ủy quyền | G1: Alice → Bình |
| **Subdelegation** | Delegatee chuyển tiếp một phần quyền khi được phép | G2: Bình → worker |
| **Delegation chain** | Dãy các grant liên kết hợp lệ từ nguồn tới actor cuối | `[G1, G2]` |
| **Audience** | Dịch vụ đích mà credential được phát hành để sử dụng | `report-export-api` |
| **Provenance** | Nguồn gốc/thẩm quyền tạo grant, phiên bản và dấu vết | G1 do Alice tạo qua PEP |
| **Effective delegated permissions** | Giao các quyền còn hợp lệ theo toàn bộ chuỗi và policy | Chỉ export R42 đến trước 16:30 |

**Actor cuối không trở thành Alice.** Audit cần giữ được cả người gọi thật, người sở hữu thẩm quyền gốc và từng người chuyển giao quyền. Nếu hệ thống chỉ ghi `subject=Alice` trong khi worker thực thi, việc truy cứu trách nhiệm và kiểm soát quyền tại chặng cuối sẽ sai.

### Quyền thực hiện và quyền ủy quyền là hai việc khác nhau

```text
canUse(Alice, "report:export", R42) = PERMIT

Không kéo theo:
canDelegate(Alice, "report:export", R42, Bình) = PERMIT
```

Hệ thống có thể cho Alice tự xuất báo cáo nhưng cấm chia sẻ quyền xuất. Việc `canDelegate` phải kiểm tra người nhận, action, resource, classification, thời hạn, tenant và policy quản trị. **Không gán quyền ủy quyền ngầm chỉ vì có quyền sử dụng.**

## 3. Phân biệt delegation, impersonation và credential forwarding

| Cơ chế | Identity thực thi | Nguy cơ cần quản lý |
| --- | --- | --- |
| **Delegation** | Actor cuối thực hiện với quyền được ủy quyền, giữ chuỗi nguồn | Không được vượt quyền/thời hạn/scope của chuỗi |
| **Impersonation** | Hệ thống hành động như một user khác theo workflow được phép | Phải giữ actor thật và target identity trong audit |
| **Service-to-service (app identity)** | Service dùng quyền của chính nó | Không tự tương đương quyền người dùng yêu cầu |
| **On-behalf-of** | Service hành động thay người dùng trong phạm vi được phép | Phải phân biệt user authority và service audience |
| **Credential forwarding** | Chuyển nguyên credential hiện có cho bên khác | Dễ mất audience/scope, tạo bearer-token leakage |
| **Ownership transfer** | Thẩm quyền sở hữu đổi sang chủ thể mới | Không phải một grant có thể thu hồi theo mô hình delegation thường |

Một hệ thống có thể triển khai on-behalf-of bằng token exchange hoặc delegated credential; **cách mang bằng chứng khác với việc chứng minh quyền**. Không được coi “JWT ký hợp lệ” là bằng chứng tự động cho mọi bước ủy quyền: token có thể chỉ chứng minh actor, audience hoặc một phần scope.

### Confused deputy

Giả sử `report-worker` có database credential đọc mọi tenant. Bình gửi job yêu cầu xuất R90 thuộc T2, trong khi G1 chỉ cho export R42 của T1. Nếu worker dùng quyền service account toàn cục mà không kiểm tra chain, nó trở thành **confused deputy**: dịch vụ đặc quyền thực hiện thao tác ngoài thẩm quyền của người yêu cầu.

Biện pháp: PEP tại worker/service phải gắn **actor gốc, delegatee thực, action, tenant, object, grant chain và policy** với lần thực thi. Credential hạ tầng không thay quyết định authorization theo nghiệp vụ.

## 4. Một chuỗi hợp lệ: nguồn, hop và điểm cuối

Giả định nghiệp vụ:

- Alice có quyền `report:export` trên R42 ở T1 và được phép ủy quyền export R42.
- G1 từ Alice sang Bình cho phép export R42, hiệu lực `[09:00,17:00)`, cho phép **một** lần tái ủy quyền.
- G2 từ Bình sang worker chỉ cho export R42, hiệu lực `[10:00,16:30)`, **không** cho tái ủy quyền.
- Worker phải gọi `report-export-api` bằng identity đã xác minh; resource R42 vẫn thuộc T1.

```mermaid
flowchart LR
    A["Alice: root authority T1"] -->|"G1: export R42, 09:00-17:00, redelegate=1"| B["Bình: delegatee"]
    B -->|"G2: export R42, 10:00-16:30, redelegate=0"| C["Report worker"]
    C -->|"POST report R42 export"| D["PEP + PDP"]
    D --> E{"PERMIT cuối hợp lệ?"}
    E -->|Có| F["Xuất R42"]
    E -->|Không| G["Không xuất; audit"]
```

`remainingHops=1` ở G1 nghĩa Bình có thể tạo **một cấp grant con**, không có nghĩa Bình được tạo vô hạn người nhận ở cấp đó. Giới hạn **độ sâu** khác giới hạn **số lượng grant con**; nếu doanh nghiệp muốn hạn chế cả fan-out, cần thêm quota hoặc điều kiện số lượng riêng.

### Chuỗi hợp lệ không chỉ có chữ ký đúng

Tại thời điểm worker gọi export, hệ thống phải chứng minh:

```text
rootAuthority(Alice, report:export, R42, T1) hợp lệ
  AND rootMayDelegate(Alice, report:export, R42, Bình) hợp lệ
  AND G1: issuer=Alice, delegatee=Bình, scope=T1/R42/export
  AND G1 được phép tái ủy quyền đúng một cấp
  AND G2: issuer=Bình, delegatee=report-worker
  AND G2 là scope con của G1 và không cho tái ủy quyền
  AND mọi grant còn hiệu lực, chưa bị thu hồi
  AND caller thật là report-worker
  AND request dùng đúng audience, tenant, action, resource, context
  AND không có rào chắn deny bắt buộc
```

**Lựa chọn thời điểm kiểm tra root authority là chính sách hệ thống.** Trong mô hình của bài, quyền của Alice và các grant phải còn hiệu lực **tại thời điểm thực thi** (*authorize-at-use*), trừ khi sản phẩm có thiết kế capability độc lập được phê duyệt với scope/expiry cụ thể. Không được âm thầm đổi giữa hai mô hình.

## 5. Quyền được thu hẹp qua mỗi hop: attenuation

**Attenuation** nghĩa mỗi bước chỉ có thể giữ nguyên hoặc **thu hẹp** khả năng được ủy quyền, không tự mở rộng. Những chiều phổ biến:

| Chiều ràng buộc | G1 Alice → Bình | G2 Bình → worker | Hợp lệ? |
| --- | --- | --- | --- |
| Action | `{report:read, report:export}` | `{report:export}` | Có: tập con |
| Resource | `{R42, R43}` | `{R42}` | Có: tập con |
| Tenant | `T1` | `T1` | Có |
| Bắt đầu | `09:00` | `10:00` | Có: không sớm hơn |
| Kết thúc | `17:00` | `16:30` | Có: không muộn hơn |
| Độ sâu còn lại | `1` | `0` | Có: giảm |
| Quyền tái ủy quyền | `true` | `false` | Có |
| Classification | Tối đa `internal` | Chỉ `internal` | Có |
| Audience | Credential G1 cho dịch vụ cấp grant | Credential G2 cho report-export API | Cần được dịch vụ tin cậy phát đúng audience |

Những thay đổi **không được phép** trong ví dụ:

- G1 chỉ `report:read`, G2 thêm `report:export`.
- G1 chỉ R42, G2 mở sang R43 hoặc mọi báo cáo `*`.
- G1 thuộc T1, G2 trỏ sang T2.
- G1 hết hạn 17:00, G2 ghi 20:00.
- G1 cấm subdelegation, G2 vẫn được tạo.
- G2 còn `remainingHops=1` khi G1 chỉ cho tối đa một cấp con.

### Cách tính quyền hiệu lực

Với mỗi chiều là tập hợp, quyền hiệu lực phải nằm trong **giao của tất cả tập được cấp**, đồng thời bị giới hạn bởi điều kiện bổ sung:

\[
P_{\mathrm{effective}} \subseteq P_{\mathrm{root}} \cap P_{G1} \cap P_{G2}
\]

\[
R_{\mathrm{effective}} \subseteq R_{\mathrm{root}} \cap R_{G1} \cap R_{G2}
\]

Không thể chỉ tính giao quyền dạng action mà bỏ scope resource, tenant, thời gian hoặc context. Một action `report:export` ở đúng tập quyền nhưng trên R90 vẫn phải bị từ chối.

## 6. Ai có thể tái ủy quyền?

Một delegatee chỉ được tạo grant con khi:

1. Có một grant cha **đang hợp lệ** cho đúng action/resource/tenant.
2. Grant cha có thuộc tính `canRedelegate=true` và còn ngân sách độ sâu.
3. Policy cho phép **loại người nhận** của grant con (người dùng, service principal, nhóm).
4. Grant con không rộng hơn grant cha về quyền, scope, thời hạn và điều kiện.
5. Người gọi thật của API tạo grant chính là delegatee của grant cha, hoặc một actor quản trị **được ủy quyền rõ** với audit riêng.
6. Không vi phạm SoD, policy dữ liệu nhạy cảm, giới hạn share hoặc ràng buộc người nhận.
7. Thao tác được tạo bởi PEP/PAP có thẩm quyền và được lưu/truy vết trong nguồn dữ liệu đáng tin cậy.

**Một user có role `team_admin` không mặc định được tái ủy quyền những gì Alice giao cho Bình.** Nếu quản trị viên được phép hủy hoặc quản lý grant, đó là **action quản trị riêng**, không phải quyền của grant cha.

### Subdelegation có phải chuyển nhượng?

Không. Bình có thể giữ G1 trong khi worker dùng G2, nhưng worker chỉ có scope G2. Nếu ứng dụng muốn **chuyển hẳn quyền** và vô hiệu grant cũ, phải mô tả đó là cơ chế transfer/rotate riêng, có tính nguyên tử và audit; không suy ra từ việc tạo grant con.

## 7. Tenant và object scope xuyên suốt chuỗi

Mô hình SaaS có tenant T1 và T2 cần kiểm tra ở từng hop:

```text
verifiedTenantId
  == rootEntitlement.tenantId
  == G1.tenantId
  == G2.tenantId
  == resource.tenantId
```

Đây là quy tắc cho sản phẩm **không hỗ trợ chia sẻ liên tenant**. Nếu có chia sẻ liên tenant hợp pháp, cần mô hình chính sách tường minh về tenant nguồn/đích, actor nhận, audience, resource, approval và expiry; không bỏ rào chắn tenant trên tất cả endpoint chỉ để “hỗ trợ delegation”.

| Thuộc tính | Nguồn tin cậy | Không được lấy làm căn cứ cấp quyền |
| --- | --- | --- |
| Caller thật | Authentication/session/mTLS workload identity đã xác minh | `X-User-ID` tự khai |
| Active tenant | Server kiểm tra tenant membership | `tenantId` trong URL/body chưa xác minh |
| Role/permission gốc | IAM/entitlement store và PDP | `roles` do client gửi |
| Grant và parent link | Grant repository hoặc credential đã xác minh | Mảng `chain` tự chế trong request |
| Resource tenant/status | Resource database/service | `resourceTenantId` tự gửi |
| Grant expiry/revocation | Grant store/STS/nguồn revocation đã phê duyệt | Timestamp từ client |
| MFA và session freshness | Session/IdP đáng tin | `mfaVerified=true` do client gửi |

**Không đồng nhất cùng tên nhóm/tenant với cùng ID.** Một grant dành cho `finance@T1` không cấp cho `finance@T2`; một grant trên R42 không tự áp cho file/attachment khác tenant chỉ vì đường dẫn URL có cùng ID.

## 8. Thời gian hiệu lực của chuỗi

Grant thường có khoảng thời gian nửa mở `[validFromUtc, validUntilUtc)`:

```text
validFromUtc <= trustedNowUtc < validUntilUtc
```

Với G1 `[09:00,17:00)` và G2 `[10:00,16:30)`:

| Thời điểm theo cùng một timezone | G1 | G2 | Chuỗi hợp lệ về thời gian? |
| --- | --- | --- | --- |
| 09:30 | Còn hạn | Chưa bắt đầu | Không |
| 10:00 | Còn hạn | Bắt đầu có hiệu lực | Có |
| 16:29:59 | Còn hạn | Còn hạn | Có |
| 16:30:00 | Còn hạn | Hết hạn | Không |
| 17:00:00 | Hết hạn | Hết hạn | Không |

Đối với hệ thống nhiều vùng, lưu **UTC instants** và dùng clock server/STS đáng tin cậy. Nếu nghiệp vụ kết hợp khung giờ địa phương của tenant, cần dùng IANA time zone và lịch nghỉ theo policy riêng; không cộng offset thủ công.

### Tuổi MFA không phải hạn của grant

Grant còn hạn đến 17:00 nhưng action nhạy cảm yêu cầu MFA trong vòng 15 phút vẫn có thể bị từ chối lúc 15:00 nếu lần MFA cuối quá cũ. Ngược lại, session/token còn hạn không làm sống lại grant đã bị thu hồi.

**Clock skew** nên được quản lý như thuộc tính hạ tầng và policy. Không dùng một khoảng “ân hạn” tùy ý để tự kéo dài quyền ngoài mốc `validUntilUtc` của grant bảo mật nhạy cảm.

## 9. Chiều sâu, fan-out và vòng lặp ủy quyền

Chuỗi A → B → C → D có **ba hop**, dù chỉ có một root principal. Việc cho phép tái ủy quyền không có nghĩa không giới hạn chiều dài:

- **Maximum depth:** số hop tối đa tính từ root; mỗi grant con làm giảm ngân sách.
- **Fan-out quota:** số grant con mà một grant cha có thể tạo, ví dụ tối đa hai worker.
- **Recipient allowlist:** chỉ những người hoặc workload đáp ứng điều kiện được nhận.
- **No cycles:** B không thể tạo chuỗi B → A → B để làm mới depth hoặc né revocation.
- **No privilege amplification:** nhiều grant con không được hợp nhất để tạo quyền lớn hơn grant cha.
- **Expiry/TTL:** grant con không sống lâu hơn cha và không vượt hạn policy.

Nếu tính đường quan hệ từ database, cần có **visited set**, depth/node budget và kiểm soát cycle khi tạo grant; khi dữ liệu graph bất thường hoặc vượt giới hạn chưa được phê duyệt, evaluator **không được trả `PERMIT`** từ một chuỗi chưa xác minh đầy đủ.

## 10. Grant schema có provenance và ràng buộc

Một grant cho một hop có thể biểu diễn:

```json
{
  "id": "G2",
  "parentGrantId": "G1",
  "delegatorId": "user-binh",
  "delegateeId": "svc-report-worker",
  "tenantId": "T1",
  "allowedActions": ["report:export"],
  "resourceIds": ["R42"],
  "validFromUtc": "2026-11-30T10:00:00.000Z",
  "validUntilUtc": "2026-11-30T16:30:00.000Z",
  "canRedelegate": false,
  "remainingHops": 0,
  "audience": "report-export-api",
  "active": true,
  "revoked": false,
  "revision": 8,
  "issuedBy": "delegation-service",
  "issuedForRequestId": "req-814"
}
```

**Đây là dữ liệu minh họa**, không phải định dạng token/SDK bắt buộc. `G1` phải có parent `null`, `delegatorId=Alice`, `delegateeId=Bình`, được phát hành có thẩm quyền, `canRedelegate=true`, `remainingHops=1`, scope bao phủ G2 và thời hạn không sớm hơn G2.

### Các trường khác có thể cần

| Trường | Mục đích |
| --- | --- |
| `rootPrincipalId` | Liên kết nguồn ban đầu, không do client quyết định |
| `purpose`, `ticketId` | Giới hạn mục đích nghiệp vụ và approval |
| `recipientType` | Phân biệt user, workload, partner |
| `proofOfPossessionKeyId` | Ràng buộc credential với holder khi protocol hỗ trợ |
| `issuer`, `audience`, `jti` | Kiểm chứng issuer, bên nhận, chống replay theo chính sách |
| `parentRevision`, `parentHash` | Phát hiện liên kết hoặc phiên bản cha bị thay đổi |
| `policyVersion` | Gắn điều kiện với bản chính sách đang có hiệu lực |
| `revocationRevision` | Phục vụ thu hồi và invalidation cache |
| `approvalId` | Truy vết phê duyệt với quyền nhạy cảm |

**Có `parentHash` không thay thế xác thực chữ ký/nguồn dữ liệu.** Nếu grant là token, hệ thống cần verify chữ ký, issuer, audience, lifetime, key rotation và trust chain phù hợp. Nếu grant là DB record, cần kiểm soát quyền tạo/sửa, tính toàn vẹn và transactional revision.

## 11. Kiểm tra từng hop, không chỉ grant cuối

Một grant G2 có thể nhìn hợp lệ riêng lẻ nhưng không được chấp nhận vì:

```text
G1: Alice -> Bình, report:read R42
G2: Bình  -> Worker, report:export R42

G2 không thuộc tập quyền G1 => DENY.
```

Hoặc:

```text
G1: Alice -> Bình, report:export R42, canRedelegate=false
G2: Bình  -> Worker, report:export R42

G1 cấm tái ủy quyền => DENY, dù action/resource giống nhau.
```

Một evaluator cần kiểm tra **toàn chuỗi từ root đến leaf**:

1. Dữ liệu về chain có đầy đủ và đúng nguồn không?
2. Các ID grant có tồn tại, không bị trùng/cycle và parent link khớp không?
3. Root delegator có **quyền sử dụng và quyền ủy quyền** cần thiết không?
4. Mỗi grant có nguồn cấp tin cậy, đúng tenant và actor tham gia không?
5. Người tạo grant con có đúng là `delegatee` của grant cha không?
6. Cha có cho subdelegation và còn budget depth không?
7. Quyền, resource, thời hạn và caveat của con có nằm trong phạm vi cha không?
8. Grant nào bị revoke, disabled, hết hạn hoặc chưa có hiệu lực không?
9. Caller cuối có đúng là `delegatee` của grant lá không?
10. Audience, function, object, classification, MFA, SoD và context còn hợp lệ không?

Mọi bước đều quan trọng. **Không có `PERMIT` cuối hợp lệ thì PEP không thực hiện action**, dù một hoặc vài bước phía trên có vẻ hợp lệ.

## 12. RBAC, ABAC, ReBAC và delegation chain

Delegation không thay thế mô hình cấp quyền cơ bản:

| Cơ chế | Chịu trách nhiệm gì? | Ví dụ |
| --- | --- | --- |
| **RBAC** | Xác định quyền nguồn từ role/permission | Alice có `report:exporter@T1` |
| **ABAC** | Áp resource state, thời điểm, classification, MFA | R42 đã published, MFA đủ mới |
| **ReBAC** | Xét ownership/team relationship của root hoặc actor | Alice quản lý project chứa R42 |
| **Delegation** | Cung cấp đường quyền có kiểm soát từ root tới delegatee | Alice → Bình → worker |
| **Tenant isolation** | Chặn việc dùng đường quyền ở sai tenant | T1 không thành T2 |
| **SoD** | Ngăn actor tự hoàn thành vai trò xung đột | Người tạo giao dịch không tự duyệt |
| **PEP/PDP** | Đánh giá và thực thi quyết định cuối | Chặn export khi mất một điều kiện |

Ví dụ có thể phát hiện quyền nguồn từ `role=report_exporter`, quyền trên R42 từ quan hệ `project_owner`, rồi áp ABAC `classification=internal`. Dù root thỏa cả ba, bước Bình → worker vẫn cần **quyền tái ủy quyền tường minh**.

### Đừng dùng delegation để tự cấp role

Delegation cho action `report:export` không tự biến worker thành `tenant_admin` hoặc `report_exporter` trong IAM. Nếu sản phẩm cần tạo một role binding thật, đó là **`tenant:grant-role`**, một action quản trị cần quyền và SoD riêng. Tạo role từ một grant không có `tenant:grant-role` là **privilege escalation**.

## 13. Ma trận quyết định trên chuỗi nhiều cấp

| Yêu cầu | Tình trạng chain | Context/resource | Quyết định |
| --- | --- | --- | --- |
| Worker export R42 | G1 và G2 hợp lệ, scope con | R42 internal tại T1, policy thỏa | `PERMIT` |
| Worker đọc R42 nhưng G2 chỉ export | Action read không thuộc G2 | Cùng tenant | `DENY` |
| Worker export R43 | G2 chỉ R42 | R43 tại T1 | `DENY` |
| Worker export R90 | G2 thuộc T1 | R90 thuộc T2 | `DENY` |
| Bình tạo G2 nhưng G1 cấm redelegation | Sai quyền tại hop cha | Mọi điều kiện khác đúng | `DENY` |
| Worker export sau `validUntilUtc` G2 | G2 hết hạn | G1 còn hạn | `DENY` |
| Worker export khi G1 đã revoke | Ancestor bị thu hồi | G2 còn tồn tại | `DENY` |
| Worker dùng credential cho API khác | Audience không khớp | Có action scope | Không chấp nhận credential |
| Job có `authorized=true` do client tự gửi | Không có bằng chứng chuỗi | Action nhạy cảm | Không thực thi |
| Worker export nhưng R42 đã deleted | Chuỗi nguyên vẹn | State không cho phép | `DENY` |
| Root mất entitlement được yêu cầu at-use | G1/G2 còn hạn | Thẩm quyền nguồn hết hiệu lực | Không cấp quyền |
| PIP timeout giữa lúc tải G1 | Không có snapshot đầy đủ | Không biết quyền nguồn | Lỗi đánh giá, không thực thi |

**Lưu ý:** `DENY` là kết quả khi dữ liệu đáng tin chứng minh một điều kiện không thỏa. Nếu không thể đánh giá do nguồn dữ liệu lỗi, có thể dùng `INDETERMINATE` hoặc lỗi nội bộ; **cả hai đều không cho phép action**.

## 14. PEP, PDP, PIP và PAP trong chuỗi ủy quyền

Một kiến trúc thường có:

- **PEP (Policy Enforcement Point):** API, worker hoặc service chặn action nếu quyết định cuối không phải `PERMIT`.
- **PDP (Policy Decision Point):** xét quyền nguồn, từng hop, SoD, tenant, object và context theo policy.
- **PIP (Policy Information Point):** cung cấp grant, parent link, role, resource state, tenant, revocation và bằng chứng MFA từ nguồn có thẩm quyền.
- **PAP (Policy Administration Point):** quản lý policy cho phép delegation/subdelegation, depth, scope, approval, expiry và các bản phát hành.

```mermaid
sequenceDiagram
    participant W as Report worker
    participant PEP as Report API / PEP
    participant PIP as Grant store + IAM + Resource PIP
    participant PDP as PDP
    participant PAP as Policy store
    W->>PEP: Export R42, proof tham chiếu G2
    PEP->>PEP: Xác thực workload identity và audience
    PEP->>PIP: Tải G2, G1, quyền nguồn, R42 và trạng thái thu hồi
    PIP-->>PEP: Snapshot tin cậy, đầy đủ, có revision
    PEP->>PDP: actor, action, resource, tenant, chain, context
    PAP-->>PDP: Policy version đã phát hành
    PDP-->>PEP: PERMIT, DENY hoặc lỗi đánh giá
    alt PERMIT cuối hợp lệ
        PEP->>PEP: Kiểm tra điều kiện tại điểm thực thi
        PEP-->>W: Kết quả export đúng phạm vi
    else Không PERMIT
        PEP-->>W: Không xuất, audit reason
    end
```

Sơ đồ là **mô hình chức năng**: một hệ thống có thể để PDP trực tiếp gọi PIP, hoặc kết hợp các thành phần trong một service. Không bắt buộc PAP được truy vấn ở mỗi request; PDP có thể dùng policy đã phát hành và được đồng bộ nhất quán.

### Bằng chứng cần lấy từ đâu?

| Dữ kiện | Nguồn tin cậy | Lỗi nếu tin nhầm |
| --- | --- | --- |
| Caller thực | Session/workload identity đã xác thực | Worker giả là Alice |
| Root authorization | IAM/entitlement và policy nguồn | Delegator chia sẻ quyền mình không có |
| Root delegation right | Policy cho action `delegate` riêng | Có quyền dùng bị hiểu thành quyền chia sẻ |
| Chain provenance | Repository hoặc STS có xác minh toàn bộ grant | Client tự tạo/ghép G1, G2 |
| Parent grant | Grant store có scope/expiry/revision | G2 được dùng sau khi G1 bị revoke |
| Tenant/resource | Resource service và verified tenant context | Lộ object chéo tenant |
| MFA/clock | IdP/session/clock tin cậy | Giả ngữ cảnh để vượt policy |
| Policy revision | Bản đã phát hành | PDP dùng quy tắc cũ hoặc draft |

## 15. TypeScript: mô hình grant và context để đánh giá

Mã dưới là **ví dụ TypeScript cho một policy cố định**, không phải SDK hay triển khai toàn bộ token validation. Các adapter phía server phải xác minh schema runtime, chữ ký nếu dùng credential ký, tính đầy đủ của chain và nguồn dữ liệu trước khi gọi.

```ts
type Action = "report:read" | "report:export";
const ACTIONS: readonly Action[] = ["report:read", "report:export"];

type DelegationGrant = {
  id: string;
  parentGrantId: string | null;
  delegatorId: string;
  delegateeId: string;
  tenantId: string;
  allowedActions: readonly Action[];
  resourceIds: readonly string[];
  validFromUtc: string;
  validUntilUtc: string;
  canRedelegate: boolean;
  remainingHops: number;
  audience: string;
  active: boolean;
  revoked: boolean;
  revision: number;
};

type Report = {
  id: string;
  tenantId: string;
  status: "draft" | "published" | "deleted";
  classification: "internal" | "restricted";
  version: number;
};

// Bằng chứng quyền nguồn do PDP/IAM đã xác minh, KHÔNG từ request body.
type RootAuthority = {
  rootPrincipalId: string;
  tenantId: string;
  action: Action;
  resourceId: string;
  canUse: boolean;
  canDelegate: boolean;
  sourceVerified: boolean;
  policyVersion: string;
};

type DelegatedRequest = {
  callerId: string;             // Từ authenticated workload/session.
  verifiedTenantId: string;     // Server đã xác minh.
  serviceAudience: string;      // Dịch vụ thực tế đang nhận.
  action: Action;               // Map từ route/function server.
  report: Report | null;        // Tải từ resource owner.
  trustedNowMs: number;        // Từ clock hạ tầng.
  mfaVerified: boolean;        // Context đã được xác minh.
  chainSnapshotComplete: boolean;
  rootAuthority: RootAuthority;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function canonicalUtcMs(value: string): number {
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    throw new Error("invalid-utc");
  }
  const ms = Date.parse(value);
  if (!Number.isFinite(ms) || new Date(ms).toISOString() !== value) {
    throw new Error("invalid-utc");
  }
  return ms;
}

function validatedGrantWindow(grant: DelegationGrant) {
  const start = canonicalUtcMs(grant.validFromUtc);
  const end = canonicalUtcMs(grant.validUntilUtc);
  if (start >= end) throw new Error("invalid-grant-window");
  return { start, end };
}
```

`remainingHops` đếm **số cấp con còn có thể tạo**, không phải số grant hiện có. `audience` gắn với credential/điểm sử dụng của hop; một credential chỉ dành cho service A không được tự gửi sang service B. Mỗi credential con phải do **nguồn phát hành tin cậy** tạo với audience mới được phê duyệt; việc khác audience giữa hai grant không tự tạo quyền chuyển audience.

### Tại sao không dùng một cờ `isDelegated`?

`isDelegated=true` không nói ai giao quyền, quyền gì, resource nào, lúc nào hoặc người nhận tiếp theo có hợp lệ không. Một grant đầy đủ cần có **đường nguồn gốc**, các giới hạn cụ thể và cách thu hồi. Nếu grant chỉ có boolean, rất khó phân biệt “có bằng chứng ủy quyền” với “client yêu cầu được tin”.

## 16. TypeScript: xác minh từng hop và quyết định cuối

Hàm sau nhận `chain` **đã được sắp đúng thứ tự root → leaf**, giả định chuỗi được nạp từ grant repository/STS tin cậy. Chính hàm vẫn kiểm tra các liên kết, scope và giới hạn trước khi trả `PERMIT`.

```ts
function validateGrantShape(g: DelegationGrant): void {
  if (!g || typeof g.id !== "string" || !g.id ||
      typeof g.delegatorId !== "string" || !g.delegatorId ||
      typeof g.delegateeId !== "string" || !g.delegateeId ||
      typeof g.tenantId !== "string" || !g.tenantId ||
      typeof g.audience !== "string" || !g.audience ||
      !Array.isArray(g.allowedActions) || g.allowedActions.length === 0 ||
      !g.allowedActions.every(a => ACTIONS.includes(a)) ||
      !Array.isArray(g.resourceIds) || g.resourceIds.length === 0 ||
      !g.resourceIds.every(id => typeof id === "string" && id.length > 0) ||
      typeof g.active !== "boolean" ||
      typeof g.revoked !== "boolean" ||
      typeof g.canRedelegate !== "boolean" ||
      !Number.isSafeInteger(g.remainingHops) || g.remainingHops < 0 ||
      !Number.isSafeInteger(g.revision) || g.revision < 0 ||
      (g.remainingHops === 0 && g.canRedelegate)) {
    throw new Error("invalid-delegation-grant");
  }
  validatedGrantWindow(g);
}

function isSubset<T>(child: readonly T[], parent: readonly T[]) {
  const parentSet = new Set(parent);
  return child.every(item => parentSet.has(item));
}

function authorizeDelegationChain(
  chain: readonly DelegationGrant[],
  req: DelegatedRequest,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (!req.chainSnapshotComplete ||
      !Number.isFinite(req.trustedNowMs) ||
      typeof req.mfaVerified !== "boolean") {
    throw new Error("incomplete-or-invalid-authorization-context");
  }
  if (!req.report) return deny("report-not-found");
  if (req.report.tenantId !== req.verifiedTenantId) {
    return deny("resource-tenant-mismatch");
  }
  if (!ACTIONS.includes(req.action) ||
      (req.report.status !== "draft" &&
       req.report.status !== "published" &&
       req.report.status !== "deleted") ||
      (req.report.classification !== "internal" &&
       req.report.classification !== "restricted") ||
      !Number.isSafeInteger(req.report.version) || req.report.version < 0) {
    throw new Error("invalid-action-or-resource-attributes");
  }
  if (req.report.status !== "published") {
    return deny("report-not-published");
  }
  // Policy minh họa: restricted không được export qua delegation này.
  if (req.report.classification !== "internal") {
    return deny("classification-not-delegable");
  }
  if (req.action === "report:export" && req.mfaVerified !== true) {
    return deny("verified-mfa-required");
  }

  if (chain.length === 0 || chain.length > 8) {
    return deny("chain-empty-or-too-deep");
  }
  const root = chain[0];
  const authority = req.rootAuthority;
  if (!authority || authority.sourceVerified !== true ||
      typeof authority.policyVersion !== "string" ||
      !authority.policyVersion) {
    throw new Error("root-authority-unavailable");
  }
  if (authority.rootPrincipalId !== root.delegatorId ||
      authority.tenantId !== req.verifiedTenantId ||
      authority.action !== req.action ||
      authority.resourceId !== req.report.id ||
      authority.canUse !== true || authority.canDelegate !== true) {
    return deny("root-authority-not-sufficient");
  }

  const seenGrantIds = new Set<string>();
  const seenPrincipals = new Set<string>([root.delegatorId]);
  let parent: DelegationGrant | null = null;
  let parentWindow: { start: number; end: number } | null = null;

  for (let i = 0; i < chain.length; i++) {
    const grant = chain[i];
    validateGrantShape(grant);
    if (seenGrantIds.has(grant.id) ||
        seenPrincipals.has(grant.delegateeId)) {
      return deny("delegation-cycle-or-repeated-principal");
    }
    seenGrantIds.add(grant.id);
    seenPrincipals.add(grant.delegateeId);

    if (grant.tenantId !== req.verifiedTenantId ||
        grant.active !== true || grant.revoked === true) {
      return deny("grant-inactive-revoked-or-other-tenant");
    }
    if (!grant.allowedActions.includes(req.action) ||
        !grant.resourceIds.includes(req.report.id)) {
      return deny("grant-does-not-cover-request");
    }
    const window = validatedGrantWindow(grant);
    if (req.trustedNowMs < window.start ||
        req.trustedNowMs >= window.end) {
      return deny("grant-not-currently-valid");
    }

    if (parent === null) {
      if (grant.parentGrantId !== null) {
        return deny("invalid-root-parent");
      }
    } else {
      if (grant.parentGrantId !== parent.id ||
          grant.delegatorId !== parent.delegateeId) {
        return deny("broken-parent-or-actor-link");
      }
      if (!parent.canRedelegate || parent.remainingHops < 1 ||
          grant.remainingHops >= parent.remainingHops) {
        return deny("parent-cannot-redelegate");
      }
      if (!isSubset(grant.allowedActions, parent.allowedActions) ||
          !isSubset(grant.resourceIds, parent.resourceIds)) {
        return deny("grant-scope-expanded");
      }
      if (!parentWindow ||
          window.start < parentWindow.start ||
          window.end > parentWindow.end) {
        return deny("grant-window-expanded");
      }
    }
    parent = grant;
    parentWindow = window;
  }

  const leaf = chain[chain.length - 1];
  if (leaf.delegateeId !== req.callerId) {
    return deny("caller-not-leaf-delegatee");
  }
  if (leaf.audience !== req.serviceAudience) {
    return deny("wrong-token-or-grant-audience");
  }
  return { effect: "PERMIT", reasonCode: "complete-attenuated-chain" };
}
```

### Đọc kỹ giới hạn của code

- `sourceVerified=true` **chỉ được tạo bởi adapter/PDP đáng tin cậy**. Nếu nhận cờ này từ client rồi gắn vào `req`, toàn bộ kiểm tra root mất ý nghĩa.
- Code áp một chính sách cố định: chỉ report `published internal` và export cần MFA. Policy production có thể có ràng buộc **purpose, recipient allowlist, group, ACL, legal hold, SoD** khác.
- Code kiểm tra depth, không kiểm soát **fan-out/quota số grant con**. Điều đó phải được quản lý ở lúc tạo grant.
- Code kiểm tra caller cuối và leaf audience; **không tự xác minh chữ ký token, binding workload identity hoặc issuer ở các hop trước**. Các kiểm tra này thuộc adapter/STS và phải được thực hiện trước khi đánh giá.
- `rootAuthority` phải còn đáng tin ở **thời điểm nghiệp vụ yêu cầu**, bao gồm membership, revoke và policy hiện hành; một cờ true được cache vô hạn không đủ.
- Array action/resource không phải là tất cả loại scope. Nếu sử dụng wildcard, folder ancestry, classification caveats hoặc dynamic resource set, cần kiểm tra phép **bao hàm ngữ nghĩa**, không thay bằng `includes` đơn giản.
- Với quan hệ đa dịch vụ eventual consistency, phải có chính sách snapshot/freshness và revocation rõ. Code không chứng minh tất cả nguồn đã nhất quán chỉ vì nhận `chainSnapshotComplete=true`.

**Lỗi dữ liệu bắt buộc** được ném thành lỗi đánh giá; **điều kiện đã biết không thỏa** trả `DENY`. PEP không thực hiện action trong cả hai tình huống.

## 17. API tạo subdelegation cũng phải được phân quyền

Một API `POST /delegations/{parentId}/children` là chức năng **quản lý entitlement**, có thể mở quyền cho người nhận và vì vậy không được chỉ bảo vệ bằng `requireLogin()`.

```ts
async function createSubdelegation(
  request: Request,
  parentGrantId: string,
) {
  const caller = await authenticateHumanOrWorkload(request);
  const tenantId = await resolveVerifiedDelegationTenant(caller, request);
  const proposal = parseChildGrantProposal(await request.json());

  // Hàm domain cần transaction và policy khi tạo grant.
  // Không để client quyết định issuer, parent scope hoặc revocation.
  const child = await delegationService.createChildAtomically({
    verifiedCallerId: caller.id,
    verifiedTenantId: tenantId,
    parentGrantId,
    requestedDelegateeId: proposal.delegateeId,
    requestedActions: proposal.actions,
    requestedResourceIds: proposal.resourceIds,
    requestedValidUntilUtc: proposal.validUntilUtc,
    requestedAudience: proposal.audience,
    requestId: caller.requestId,
  });

  return {
    delegationId: child.id,
    delegatedTo: child.delegateeId,
    validUntilUtc: child.validUntilUtc,
  };
}
```

Đây là **pseudocode với adapter giả định**, không phải hàm đã chạy được. `createChildAtomically` phải:

1. Khóa/đọc lại parent grant đúng tenant và kiểm tra caller thật là parent delegatee.
2. Xác minh parent còn hiệu lực, `canRedelegate`, ngân sách depth và quota fan-out.
3. Kiểm tra child không mở rộng action/resource/time/purpose và recipient hợp lệ.
4. Kiểm tra quyền/SoD/quy trình phê duyệt khi cấp, trong phạm vi đã định nghĩa.
5. Tạo grant con, parent reference, revision và audit/outbox một cách nhất quán.
6. Không để payload tự gắn `active=true`, `issuedBy=trusted`, `tenantId=T2`, `remainingHops=99` hoặc thêm parent ID tùy ý.

**Field-level write authorization** là cần thiết: người được phép thay expiry của grant con không tự được đổi `delegatorId`, `parentGrantId` hay thêm action.

## 18. SQL: lưu grant có ranh giới tenant và transaction

Ví dụ lược đồ PostgreSQL rút gọn:

```sql
CREATE TABLE delegation_grants (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  parent_grant_id TEXT NULL,
  delegator_id TEXT NOT NULL,
  delegatee_id TEXT NOT NULL,
  allowed_actions TEXT[] NOT NULL,
  resource_ids TEXT[] NOT NULL,
  valid_from_utc TIMESTAMPTZ NOT NULL,
  valid_until_utc TIMESTAMPTZ NOT NULL,
  can_redelegate BOOLEAN NOT NULL,
  remaining_hops INTEGER NOT NULL,
  audience TEXT NOT NULL,
  active BOOLEAN NOT NULL,
  revoked BOOLEAN NOT NULL DEFAULT FALSE,
  revision BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, parent_grant_id)
    REFERENCES delegation_grants (tenant_id, id),
  CHECK (valid_from_utc < valid_until_utc),
  CHECK (remaining_hops >= 0),
  CHECK (NOT can_redelegate OR remaining_hops > 0),
  CHECK (parent_grant_id IS DISTINCT FROM id),
  CHECK (cardinality(allowed_actions) > 0),
  CHECK (cardinality(resource_ids) > 0)
);
```

Đây chưa phải schema production: cần foreign key tới tenant/user/service, policy cho owner, kiểu action/resource có kiểm soát, uniqueness/duplication và index, provenance/approval/revocation history, cơ chế hard delete, cycle detection và các ràng buộc thuộc tính. Composite FK giúp **giảm liên kết parent chéo tenant**, nhưng một FK không chứng minh người tạo có quyền cấp grant.

### Pseudocode transaction tạo child

```sql
BEGIN;

-- Đọc/khóa parent để parent revoke và child creation cùng được serialize
-- nếu mọi writer tuân theo cùng cơ chế.
SELECT *
FROM delegation_grants
WHERE tenant_id = :verified_tenant_id
  AND id = :parent_grant_id
FOR UPDATE;

-- Service phải fail nếu không có parent, caller != delegatee,
-- parent revoked, scope child vượt cha, hết hạn hoặc không còn depth.
-- Kiểm tra quyền quản trị, policy, audience, quota và SoD nếu bắt buộc.

INSERT INTO delegation_grants (
  tenant_id, id, parent_grant_id, delegator_id, delegatee_id,
  allowed_actions, resource_ids,
  valid_from_utc, valid_until_utc,
  can_redelegate, remaining_hops, audience, active, revision
) VALUES (
  :verified_tenant_id, :new_grant_id, :parent_grant_id,
  :verified_actor_id, :approved_delegatee_id,
  :validated_actions, :validated_resources,
  :validated_from_utc, :validated_until_utc,
  :validated_can_redelegate, :validated_remaining_hops,
  :validated_audience, TRUE, 1
);

COMMIT;
```

**Không chạy đoạn SQL như một kiểm soát độc lập**: phần kiểm tra trong comment phải là mã có thật **trong cùng transaction**, và không được `INSERT` nếu điều kiện không thỏa. Mọi writer thay parent grant/revocation/child phải tuân theo consistency model; lock chỉ ở một database không khóa IAM hoặc STS khác.

### Tại sao không chỉ dùng `parentGrantId`?

Một chuỗi parent IDs hợp lệ về hình thức có thể bị gắn sai người tạo, mở rộng quyền hoặc đã hết hạn. Ngoài FK cần xác minh `child.delegatorId = parent.delegateeId`, scope subset, thời hạn, depth và nguồn phát hành. Nếu có hierarchy/wildcard, xét phép bao hàm thật chứ không chỉ chuỗi ID.

## 19. OAuth token exchange, signed credentials và service worker

Một số hệ thống dùng **OAuth 2.0 Token Exchange** (RFC 8693) hoặc giao thức nội bộ để đổi credential đại diện thành token **đúng audience và scope** cho dịch vụ downstream. Các hệ thống khác dùng grant ID trong database hoặc capability có caveat.

**Cần phân biệt giao thức mang bằng chứng với chính sách quyền:**

| Thành phần | Chứng minh điều gì? | Không tự chứng minh |
| --- | --- | --- |
| JWT có chữ ký hợp lệ | Credential được issuer đã tin cậy phát, dữ liệu không bị sửa | Actor có quyền trên mọi object |
| `aud` claim | Token được phát cho bên nhận xác định | Caller đang dùng đúng delegated chain |
| `scope` claim | Phạm vi do issuer công bố | Mọi grant ancestor còn hiệu lực |
| `act`/actor representation | Danh tính actor theo cách issuer mô tả | Nghiệp vụ SoD hoặc tenant policy đã thỏa |
| `jti`/nonce | Định danh token, có thể hỗ trợ chống replay | Token tự động chỉ dùng được một lần |
| Proof-of-possession/mTLS | Holder được ràng buộc với key/workload theo protocol | Quyền delegated trên object cụ thể |
| Grant reference `chainRef` | Nơi server tra cứu chứng cứ | Chain hợp lệ nếu chưa kiểm tra |

**Không phải token exchange nào cũng biểu diễn toàn bộ chuỗi nhiều hop một cách đầy đủ.** Cách issuer phát token, lưu actor chain, kiểm tra parent grant, áp chính sách giới hạn quyền và thực hiện revocation phải được thiết kế rõ. Đừng tự coi tất cả claim trong JWT là bằng chứng đã được đánh giá nếu nguồn phát hành không thực sự bảo đảm điều đó.

### Luồng job export an toàn

```mermaid
sequenceDiagram
    actor B as Bình
    participant API as Job API
    participant Q as Queue
    participant W as Report worker
    participant STS as STS / Grant store
    participant E as Export API / PEP
    B->>API: Tạo job export R42 với grant G1
    API->>STS: Xác minh quyền tái ủy quyền và tạo G2 cho worker
    STS-->>API: Grant G2 có scope, audience, expiry
    API->>Q: Job {tenantId, actorId, reportId, grantRef:G2}
    Q->>W: Chạy job khi worker rảnh
    W->>STS: Xác minh/đổi credential cho export API
    STS-->>W: Credential đúng audience và scope
    W->>E: Export R42 với identity + delegation proof
    E->>STS: Kiểm tra chain/revocation và quyền nguồn
    STS-->>E: Bằng chứng hợp lệ hoặc lỗi
    E-->>W: PERMIT + file hoặc từ chối
```

**Job payload không được là quyền tự chứng thực.** Queue có thể bị replay, producer có thể lỗi và quyền có thể thay đổi giữa enqueue và execute. Worker cần xác minh identity, tenant, resource và grant theo thời điểm thực thi đã được nghiệp vụ định nghĩa.

## 20. Revocation: thu hồi một hop ảnh hưởng cả nhánh

Giả sử:

```text
Alice -G1-> Bình -G2-> Worker -G3-> AnotherWorker
```

Khi G1 bị revoke, G2/G3 **không còn một đường nguồn hợp lệ** trong mô hình authorize-at-use, dù record hoặc token G2/G3 vẫn tồn tại. Khi G2 bị revoke, G3 bị chặn nhưng G1 có thể vẫn hợp lệ với Bình.

### Các cách triển khai thu hồi

| Cách làm | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Kiểm tra toàn bộ ancestor ở mỗi request | Thấy parent revoke tại lúc kiểm tra | Thêm độ trễ và phụ thuộc grant store |
| Invalidate descendant grants/materialized closure | Giảm chi phí đọc lặp lại | Phải lan truyền đủ và xử lý race |
| Credential TTL ngắn + refresh theo chain | Hạn chế cửa sổ lạm dụng token cũ | Không cho thu hồi tức thời nếu còn token sống |
| Revocation revision/epoch theo root và tenant | Dễ invalidation theo nhánh | Cần thiết kế version và consistency |
| Signed capability độc lập, không thể thu hồi sớm | Đơn giản về vận hành | Phải chấp nhận rủi ro đến expiry nếu policy cho phép |

**Chọn cách nào phải ghi rõ cam kết thời gian thu hồi.** Một ứng dụng tài chính có thể đòi chặn ngay khi grant nguồn bị vô hiệu trong hệ thống có thẩm quyền; ứng dụng báo cáo thông thường có thể cho TTL ngắn theo đánh giá rủi ro. Không tuyên bố “đã revoke” nếu credential cũ vẫn dùng được ngoài khoảng chấp thuận.

### Cache cần phụ thuộc cả chain

Cache decision có thể cần các khóa/thuộc tính:

```text
verifiedCallerId + action + resourceId + tenantId
+ leafGrantId + ancestorRevisions + rootAuthorityRevision
+ policyVersion + objectVersion + context/MFA
```

Không cache `PERMIT` chỉ theo leaf grant ID rồi quên ancestor đã bị revoke. TTL phải không vượt **mốc hết hạn sớm nhất** của các grant, bằng chứng nguồn và context bắt buộc.

Nếu một grant có nhiều parent thông qua cơ chế tổng hợp khác, cách thu hồi còn phức tạp hơn và cần policy rõ về `AND`/`OR` giữa các nguồn. Mô hình bài này dùng một **đường cha duy nhất cho mỗi grant**.

## 21. Delegation chain và Separation of Duties

Một chuỗi hợp lệ theo quyền **chưa chắc hợp lệ theo phân tách nhiệm vụ**. Ví dụ người tạo khoản thanh toán ủy quyền cho một worker dùng service account rồi worker gọi `payment:approve` thay mặt người tạo. Nếu PDP chỉ so sánh `payment.createdBy != workerServiceId`, nó có thể nhầm worker là người phê duyệt độc lập.

**SoD phải dựa vào principal có ý nghĩa nghiệp vụ**, không chỉ tài khoản kỹ thuật ở leaf.

| Tình huống | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Creator ủy quyền cho worker phê duyệt chính giao dịch của mình | Tự duyệt gián tiếp | Theo dõi root actor và history, DSoD tại action |
| Reviewer A ủy quyền cho tài khoản thứ hai của chính mình | Giả hai người độc lập | Person identity/independent approval nếu policy yêu cầu |
| Tenant admin ủy quyền `grant-role` cho service và service cấp lại role admin | Privilege escalation | Policy quản trị grant-role riêng, SoD và review |
| Trợ lý được ủy quyền read rồi chuyển thành share | Mở quyền trái mục đích | Attenuation + action `share` riêng |
| Service account giữ quyền nền rất rộng | Bypass giới hạn delegated chain | PEP bắt buộc subject/root/tenant/action/object |

Nếu doanh nghiệp thực sự cần quyền ủy quyền phê duyệt thay người vắng mặt, phải **quy định rõ người nào được nhận, mức tiền, loại giao dịch, cách xác định độc lập, thời hạn và audit**. Một trường `delegated=true` không vô hiệu hóa các quy tắc SoD tự động.

## 22. Những kiểu tấn công vào chuỗi ủy quyền

Chuỗi nhiều hop làm tăng số nơi có thể sai. Khi review, cần kiểm tra cả **cách cấp quyền**, **cách trình bằng chứng** và **cách thực thi**:

| Anti-pattern/tấn công | Vì sao nguy hiểm | Biện pháp |
| --- | --- | --- |
| Client tự gửi `chain=[G1,G2]` và server tin ngay | Giả parent, issuer hoặc quyền gốc | Tra cứu/xác minh provenance và từng grant tại server |
| Kiểm tra leaf G2 mà không kiểm G1 | Ancestor đã revoke nhưng leaf vẫn được dùng | Kiểm tra toàn chain/revocation theo chính sách |
| G1 `read`, G2 `export` | Mở rộng action | Require tập con tại mỗi hop |
| G1 chỉ R42, G2 dùng R90 | Mở rộng resource | Scope subset và object-level authorization |
| G1 T1, G2 T2 | Phá tenant isolation | So khớp tenant ở root, grants, object |
| G1 cấm subdelegate nhưng G2 được tạo | Bỏ qua quyền tái ủy quyền | Tách `canUse`, `canDelegate`, `canRedelegate` |
| G2 có expiry sau G1 | Kéo dài quyền gốc | Child time window nằm trong parent |
| Token được phát cho service A dùng tại service B | Audience confusion | Validate `aud` và holder |
| Worker dùng DB admin identity thay policy | Confused deputy | Actor/root provenance + PEP tại service |
| Dùng chung bearer credential ở nhiều worker | Credential leak và replay | Credential ngắn hạn, audience/PoP nếu có |
| Dùng JWT `sub=Alice` rồi log như Alice trực tiếp làm | Sai trách nhiệm và SoD | Ghi actor thực, root, delegation path |
| Thêm role qua delegation của một action đọc | Privilege escalation | Permission quản trị grant-role riêng |
| Parent graph có cycle hoặc ID trùng | Lách depth/traversal không hoàn tất | Cycle detection, unique IDs, bound traversal |
| Tổng hợp hai grant hẹp thành một quyền rộng | Quyền bị ampliﬁcation ngoài policy | Quy tắc kết hợp grants được định nghĩa tường minh |
| PIP lỗi thì bỏ qua ancestor | Fail-open | Không có bằng chứng đầy đủ thì không PERMIT |
| Cache `PERMIT` của G2 sau revoke G1 | Quyền stale | Revision/invalidation/TTL theo tất cả ancestor |
| Job được enqueue trước expiry, chạy sau expiry | Lách khoảng thời gian | Authorize-at-use hoặc capability có scope đã phê duyệt |
| Delegation dùng vượt bối cảnh MFA/SoD | Quyền nhạy cảm thiếu điều kiện | ABAC/DSoD vẫn áp tại leaf execution |

Một số lỗ hổng cùng là **Broken Access Control** nhưng có vị trí khác nhau: tạo grant trái quyền là **function-level escalation**, dùng grant cho object khác là **BOLA/IDOR**, dùng grant T1 trên T2 là **tenant isolation breach**, và trả field nhạy cảm qua export có thể là **field-level disclosure**.

### Attenuation chưa đủ nếu quyền được kết hợp sai

Giả sử Bình có G1 cho `R42:read` từ Alice, và Gx cho `R43:export` từ người khác. Không được tự kết hợp thành một grant mới `R42:export` chỉ vì Bình có `read` ở một nơi và `export` ở một nơi khác. **Mỗi request cần một đường bằng chứng hợp lệ** hoặc một policy kết hợp đã được định nghĩa, không ghép những thuộc tính rời rạc để tạo quyền mới.

## 23. Lỗi đánh giá, default deny và phản hồi API

Trong authorization, có sự khác nhau giữa **đã biết không thỏa** và **không thể đánh giá**:

| Tình huống | Phân loại | Hành vi ở PEP |
| --- | --- | --- |
| G2 không chứa `report:export` | Không có quyền | `DENY`, không xuất |
| G2 hết hạn đúng `validUntilUtc` | Grant không còn hiệu lực | `DENY`, không xuất |
| Root không được phép ủy quyền | Thiếu thẩm quyền nguồn | `DENY`, không xuất |
| Parent link không khớp | Chuỗi không hợp lệ | `DENY`, không xuất |
| Caller không phải delegatee của leaf | Sai chủ thể sử dụng | `DENY`, không xuất |
| Tenant của object khác tenant đã xác minh | Vượt scope | `DENY` hoặc phản hồi ẩn object |
| Grant store timeout khi tải ancestor | Không có bằng chứng đầy đủ | Lỗi đánh giá/`INDETERMINATE`, không xuất |
| JWT/STS signature hoặc issuer verification lỗi | Credential không đáng tin | Không chấp nhận credential, không xuất |
| Trường `remainingHops` sai kiểu | Metadata grant không hợp lệ | Lỗi đánh giá/dữ liệu, không xuất |
| Policy chưa phát hành hoặc version không có | Không có chính sách đáng tin | Lỗi hệ thống, không xuất |
| Resource không tồn tại trong scope | Không có object hợp lệ | Không tiết lộ object ngoài quyền |

Mã HTTP phụ thuộc hợp đồng: `401` khi authentication lỗi, `403` khi đã xác thực nhưng thiếu quyền, `404` khi cần ẩn sự tồn tại của object, `409` cho thay đổi trạng thái cạnh tranh và `500`/`503` cho lỗi hệ thống. **Fail-closed không đồng nghĩa mọi lỗi trả `403`**; nó nghĩa **không thực hiện hành động bảo vệ khi thiếu `PERMIT` cuối hợp lệ**.

### Không cho phép fallback thành direct permission

Một lỗi tinh vi:

```ts
// SAI: lỗi kiểm tra chain làm mất chính sách ủy quyền.
try {
  return await authorizeByDelegation(grantRef);
} catch {
  return callerIsAuthenticated(); // Đăng nhập không tạo quyền export!
}
```

Nếu cần cho actor sử dụng **quyền trực tiếp độc lập** của chính họ, đó phải là một đường policy **được đánh giá và chứng minh đầy đủ**, không phải nhánh `catch` khi delegation thất bại. Kết hợp direct-vs-delegated policy phải tường minh, có combining semantics được review.

## 24. Kiểm toán delegation chain và quyền riêng tư

Audit phải trả lời được **ai thực sự đã làm gì, dựa trên grant nào, từ nguồn quyền nào và kết quả có thành công không**.

```json
{
  "event": "authorization.delegated_action",
  "requestId": "req-815",
  "actorId": "svc-report-worker",
  "rootPrincipalId": "user-alice",
  "verifiedTenantId": "T1",
  "action": "report:export",
  "resourceId": "R42",
  "delegationGrantIds": ["G1", "G2"],
  "grantRevisions": [7, 8],
  "policyId": "report-delegation",
  "policyVersion": 4,
  "decision": "PERMIT",
  "reasonCode": "complete-attenuated-chain",
  "executionResult": "FILE_RELEASED"
}
```

Đây là schema minh họa. Nếu request `PERMIT` nhưng job thất bại hoặc tệp chưa được phát hành, `executionResult` phải phản ánh kết quả **thực**, không suy đoán từ authorization. Những grant chứa dữ liệu nhạy cảm có thể chỉ lưu **chain reference và correlation ID** trong audit phổ biến, còn chi tiết được bảo vệ ở kho chuyên dụng.

### Audit khi tạo, sửa và hủy grant

| Sự kiện | Trường thông tin cần có |
| --- | --- |
| `delegation.created` | Actor thật, delegator, delegatee, parent, tenant, action/scope, expiry, approval, policy |
| `delegation.child_created` | Parent và child ID, revision, kết quả kiểm attenuation |
| `delegation.denied` | Reason code: no-delegation-right, expanded-scope, SoD, tenant mismatch |
| `delegation.revoked` | Ai hủy, lý do, thời điểm, ancestor/descendant impact |
| `delegation.expired` | Grant và thời điểm hiệu lực kết thúc |
| `delegation.used` | Caller, root, chain ref, action, resource, tenant, policy, decision |
| `delegation.execution_result` | Commit, file release, conflict hoặc lỗi sau decision |
| `delegation.exception_used` | Ticket/approval của ngoại lệ, expiry và review |

Không ghi raw access token, private key, MFA secret, nguyên signed URL, tài liệu xuất ra hoặc payload chứa PII không cần thiết. Log cũng là dữ liệu có quyền truy cập: một tenant admin của T1 không tự được xem chuỗi ủy quyền của T2.

### Metrics đáng theo dõi

- Số grant con đang hoạt động theo root/tenant và tỷ lệ bị thu hồi.
- Tần suất `DENY` do sai action/resource/tenant hoặc hết hạn.
- Độ trễ từ thu hồi ancestor đến lúc PEP chặn descendant.
- Số lỗi PIP/STS/policy làm việc đánh giá không hoàn tất.
- Số grant sắp hết hạn, không có owner hoặc không có business purpose.
- Số chuỗi vượt depth/quota hoặc có liên kết bất thường.

Các con số giúp quan sát vận hành, **không tự chứng minh có tấn công**: một `DENY` có thể đến từ cấu hình sai hoặc job chạy muộn.

## 25. Ma trận kiểm thử Delegation chain

Nên kiểm thử **cả grant creation lẫn delegated execution**, dùng fake clock, user/workload identities, hai tenant và các resource khác nhau. Mỗi test bị từ chối cần kiểm chứng **không có file/DB write/event trái quyền**, không chỉ kiểm tra status HTTP.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| DC01 | Alice được quyền use và delegate, tạo G1 đúng scope | Có thể tạo sau khi policy/approval thỏa |
| DC02 | Alice có `report:export` nhưng không có quyền delegate | Không tạo G1 |
| DC03 | Alice tạo G1 chỉ cho R42, export, T1 | Đúng action/resource/tenant |
| DC04 | Bình có G1 hợp lệ, được redelegate, tạo G2 hẹp hơn | Có thể tạo G2 theo điều kiện |
| DC05 | Bình có G1 `canRedelegate=false`, vẫn thử tạo G2 | Không tạo G2 |
| DC06 | G1 chỉ `report:read`, G2 thêm `report:export` | Không tạo/dùng G2 |
| DC07 | G1 chỉ R42, G2 thêm R43 | Chặn mở rộng resource |
| DC08 | G1 tenant T1, G2 tenant T2 | Chặn chéo tenant |
| DC09 | G2 bắt đầu sớm hơn G1 | Chặn child window không nằm trong parent |
| DC10 | G2 hết hạn sau G1 | Chặn child expiry quá hạn cha |
| DC11 | G1 còn một hop, G2 cũng còn một hop | Chặn không giảm budget |
| DC12 | G1 có depth 0 mà Bình thử subdelegate | Chặn |
| DC13 | G2 có depth 0 nhưng `canRedelegate=true` | Reject metadata không hợp lệ |
| DC14 | G1/G2 đúng, worker export R42 trước expiry | `PERMIT` nếu mọi điều kiện khác thỏa |
| DC15 | Worker dùng G2 để export R43 | `DENY` |
| DC16 | Worker dùng G2 export R90 tenant T2 | `DENY` |
| DC17 | Worker cố thực thi `report:read` nhưng G2 chỉ export | `DENY` |
| DC18 | Caller khác `svc-report-worker` dùng G2 | `DENY`: sai leaf delegatee |
| DC19 | Credential G2 dành cho service A dùng tại service B | Không chấp nhận audience |
| DC20 | Grant G2 đã bị revoke | Không dùng grant |
| DC21 | Ancestor G1 bị revoke nhưng G2 còn active | Không dùng descendant |
| DC22 | Root Alice mất quyền nguồn theo authorize-at-use | Không thực thi |
| DC23 | G2 chưa tới `validFromUtc` | `DENY` |
| DC24 | Thời điểm đúng `validFromUtc` | Được xét tiếp |
| DC25 | Thời điểm đúng `validUntilUtc` | `DENY` |
| DC26 | Token chưa hết hạn nhưng grant đã bị revoke | Không `PERMIT` do token đơn lẻ |
| DC27 | Client tự gửi `canDelegate=true` hoặc grant chain giả | Không thay đổi nguồn tin cậy |
| DC28 | Parent ID của G2 trỏ sang một G1 khác | Chặn broken link |
| DC29 | G2 ghi `delegatorId` khác G1.delegateeId | Chặn actor link |
| DC30 | Chuỗi có grant ID trùng hoặc principal quay lại root | Chặn cycle/repeat theo policy mẫu |
| DC31 | Chuỗi vượt giới hạn depth hoặc traversal budget | Không tạo `PERMIT` |
| DC32 | PIP/STS timeout khi tải một ancestor | Lỗi đánh giá, không thực thi |
| DC33 | Policy version chưa phát hành | Không dùng policy draft |
| DC34 | Report R42 đã deleted | Không export dù chain đúng |
| DC35 | Report classified restricted không có rule share phù hợp | Không export theo policy mẫu |
| DC36 | Worker chưa có MFA/step-up context hợp lệ khi policy cần | Không thực thi |
| DC37 | G1/G2 hợp lệ nhưng worker job chạy sau expiry | Chặn theo authorize-at-use |
| DC38 | Cache decision G2 cũ sau G1 revoked | Không tái dùng `PERMIT` stale |
| DC39 | Grant G2 được tạo cùng lúc với revocation G1 | Transaction/consistency ngăn grant sống trái policy |
| DC40 | Hai request tạo nhiều child vượt quota fan-out | Không commit vượt quota trong mô hình đã định |
| DC41 | Một subject T1 chỉ có role tại T1 cố dùng quyền T2 | Chặn tenant isolation |
| DC42 | Chỉ có quyền đọc trực tiếp, client đưa `parentGrantId` của người khác | Không tạo subdelegation |
| DC43 | GraphQL/RPC gọi cùng action export bằng đường phụ | Cùng chain/object policy |
| DC44 | File attachment thuộc report khác tenant | Không tạo signed URL trái quyền |
| DC45 | Service account nền có DB quyền rộng, user thiếu grant | Không bypass qua confused deputy |
| DC46 | Worker approve thanh toán do root tạo | DSoD theo actor/root vẫn chặn |
| DC47 | User dùng hai account tự làm hai bước phê duyệt | SoD theo person identity nếu policy yêu cầu |
| DC48 | `catch` khi PIP lỗi rồi fallback `isAuthenticated` | Test phát hiện fail-open |
| DC49 | Parent grant hết hạn nhưng descendant token được refresh | Không cấp credential mới trái quyền |
| DC50 | Audit `PERMIT` nhưng export commit/file release lỗi | Log rõ decision khác execution result |

### Bất biến dùng để kiểm thử tự động

```text
G_child.actions ⊆ G_parent.actions
AND G_child.resources ⊆ G_parent.resources
AND G_child.interval ⊆ G_parent.interval
AND G_child.remainingHops < G_parent.remainingHops
AND G_parent.canRedelegate == true
AND G_child.delegator == G_parent.delegatee

Không có đường đã xác minh từ root tới caller cuối
  => Không có PERMIT delegated.

Ancestor bị revoke/hết hạn
  => Descendant không cấp quyền ngoài hợp đồng.

Resource tenant khác verified tenant
  => Không dùng chuỗi để truy cập resource.

Không có PERMIT cuối hợp lệ
  => Không thực thi action và không phát side effect trái quyền.
```

### Ví dụ kiểm thử TypeScript

```ts
// Pseudocode: fixtures và helpers đến từ môi trường test có kiểm soát.
test("revoke ancestor blocks leaf export", async () => {
  const ctx = fixtures.validExportContext();
  const chain = fixtures.aliceToBinhToWorker();

  expect(authorizeDelegationChain(chain, ctx).effect).toBe("PERMIT");

  const afterRevocation = chain.map(g =>
    g.id === "G1" ? { ...g, revoked: true } : g
  );
  expect(authorizeDelegationChain(afterRevocation, ctx).effect)
    .toBe("DENY");
});

test("child cannot add resource not granted by parent", () => {
  const ctx = fixtures.validExportContext();
  const chain = fixtures.aliceToBinhToWorker();
  const expandedChild = {
    ...chain[1],
    resourceIds: ["R42", "R43"],
  };
  expect(
    authorizeDelegationChain([chain[0], expandedChild], ctx).effect
  ).toBe("DENY");
});
```

Unit test của evaluator cần được nối với **integration test qua API và storage thực** để xác nhận adapter không tin client-supplied `rootAuthority`, không bỏ qua issuer/audience và không công bố file khi bị chặn. Các fixtures ở trên chỉ là ví dụ, không phải thư viện có sẵn.

## 26. Bài tập thực hành: Uỷ quyền xuất báo cáo trong SaaS đa tenant

Một sản phẩm tài chính có tenant `A` và `B`. User có thể nhận các role `report_viewer`, `report_exporter`, `tenant_admin`; mỗi report có `reportId`, `tenantId`, `classification`, `status`, `version`. Một số report `restricted` cần MFA và không được ủy quyền cho service ngoài allowlist.

Kịch bản:

1. Mai có quyền export report `R-A1` của tenant A và được phép ủy quyền có điều kiện.
2. Mai tạo grant G1 cho Nam: `report:export` trên `{R-A1,R-A2}` đến 18:00, có một hop tái ủy quyền.
3. Nam tạo G2 cho `svc-report-worker`: chỉ `R-A1`, đến 17:30, không được chuyển tiếp.
4. Worker chạy job lúc 17:20, nhưng G1 có thể bị revoke khi job còn trong queue.
5. Nam cũng thuộc tenant B với role `report_viewer`, nhưng không có quyền export ở B.
6. Một file đính kèm của R-A1 có URL tải riêng; export không mặc định cấp quyền download mọi attachment.

**Nhiệm vụ:**

1. Vẽ graph gồm Mai, Nam, worker, G1, G2 và hai tenant; giải thích chiều của mỗi hop.
2. Tạo policy `canDelegate`, `canRedelegate` và `canUse` riêng cho action export.
3. Viết grant schema, kiểm tra source, parent, subject và audience.
4. Thiết kế tập action/resource/time sao cho G2 là **tập con của G1**.
5. Viết evaluator hoặc pseudocode kiểm tra đủ các hop và chứng minh `report:export` không tự mở `tenant:grant-role`.
6. Xác định cách xử lý G1 revoked lúc 17:15, G2 vẫn còn hạn đến 17:30 và worker chạy lúc 17:20.
7. Giải thích vì sao credential worker dùng để truy vấn DB không phải thẩm quyền nghiệp vụ tự đủ.
8. Thiết kế API tạo grant con có transaction và kiểm tra caller chính là parent delegatee.
9. Đặt giới hạn depth, fan-out, expiry và người nhận; thiết kế xử lý cycle hoặc parent sai.
10. Kiểm soát cross-tenant: vì sao grant A không cho export R-B1 ở B dù Nam là member tại B?
11. Chọn mô hình audit ghi actor thật, root, chain IDs, decision và execution outcome mà không lộ token.
12. Viết tối thiểu 15 ca test gồm grant sai action, scope mở rộng, token audience sai, expired/revoked ancestor, cache stale, job chạy muộn, PIP lỗi và SoD.

**Gợi ý đối chiếu:** Worker được quyền export R-A1 chỉ khi **toàn bộ chuỗi từ Mai tới worker** được xác minh ở thời điểm chính sách yêu cầu; Nam không thể thêm R-B1, kéo expiry sau G1 hoặc tự cấp quyền quản trị. Nếu G1 revoke, leaf token không đủ làm mới quyền. Có `PERMIT` trên report vẫn không tự cấp quyền cho attachment ngoài scope hoặc trả mọi field nhạy cảm.

## 27. Chiến lược triển khai từng bước và migration

Khi chuyển từ mô hình “đã login thì gọi worker” hoặc “một token chia sẻ cho mọi service” sang delegation chain, có thể tiến hành:

1. **Kiểm kê quyền nguồn:** catalog action, scope resource, tenant và chức năng nào được ủy quyền.
2. **Xác định mô hình trust:** Grant store hay STS là authority, nguồn chứng minh root entitlement và workload identity.
3. **Thiết kế policy:** `canUse`, `canDelegate`, `canRedelegate`, recipient/audience allowlist, TTL, depth, fan-out và SoD.
4. **Thêm provenance:** Grant ID, parent ID, delegator/delegatee, revision, lý do, expiry và audit.
5. **Đặt PEP tại business boundary:** API, worker, file gateway, export service; không chỉ frontend.
6. **Tạo luồng cấp mới:** Child grant được tạo qua service đáng tin; cấm client tự dựng chain.
7. **Triển khai revocation:** Quy tắc ancestor invalidation, cache TTL và giám sát độ trễ.
8. **Chuyển đổi credential cũ:** Loại bỏ forwarding token rộng, cấp audience/scope đúng service.
9. **Chạy negative tests:** Revoke nguồn, tenant khác, object khác, action khác, job trễ và lỗi PIP.
10. **Phát hành từng phạm vi có kiểm soát:** Theo dõi decision/audit, xử lý fallback an toàn và rollback đúng chính sách.

### Những quyết định cần ghi thành tài liệu kiến trúc

| Quyết định | Câu hỏi |
| --- | --- |
| Authority root khi dùng | Revalidate lúc use hay capability độc lập tới expiry? |
| Trust giữa services | STS, signed claim, introspection, database reference hay phối hợp? |
| Tenant sharing | Không cho cross-tenant hay có grant chia sẻ tường minh? |
| Child quota/depth | Ai duyệt giới hạn và cách bảo vệ khi tạo đồng thời? |
| Revocation SLA | Hủy ancestor bao lâu sau tất cả leaf phải ngừng hoạt động? |
| Decision consistency | Đâu là snapshot/transaction boundary? |
| SoD/impersonation | Dùng identity của ai để xét maker-checker và audit? |
| Error contract | DENY, credential invalid và lỗi PIP trả mã/metric nào? |
| Audit retention | Lưu chain reference và bằng chứng bao lâu, ai xem được? |
| Service authorization | Worker có identity/scope riêng, có thể làm gì khi không có delegation? |

**Không có một đáp án chung cho mọi hệ thống.** Điều phải giữ trong mọi lựa chọn là quyết định **tường minh, có thể kiểm chứng và không ngầm nới quyền** khi đổi giao thức hoặc thêm một hop.

## 28. Checklist kiểm soát Delegation chain

- [ ] Định nghĩa rõ root principal, delegator, delegatee và actor cuối.
- [ ] Tách quyền sử dụng action khỏi quyền delegate và redelegate.
- [ ] Mỗi grant có ID, parent, tenant, action, resource, hiệu lực và provenance.
- [ ] Chain có issuer/delegator–delegatee link đúng ở **mọi hop**.
- [ ] Scope action/resource/purpose/context không tự mở rộng khi đi sâu.
- [ ] Child time window nằm trong parent window theo UTC instants.
- [ ] Có quy tắc depth, fan-out, recipient allowlist và phát hiện cycle.
- [ ] Không dùng grant T1 để thực thi trên resource T2 khi policy không cho chia sẻ.
- [ ] G1/G2 bị revoke/disabled/expired thì không tiếp tục cấp quyền cho descendant ngoài hợp đồng.
- [ ] Caller cuối được xác thực, đúng leaf delegatee và audience.
- [ ] Credential/claim được verify issuer, signature, lifetime, audience và holder theo protocol.
- [ ] Không tin boolean `isDelegated`, `authorized` hoặc chain array từ client/job payload.
- [ ] Root entitlement và quyền delegate được kiểm tra theo thời điểm chính sách đòi.
- [ ] RBAC/ABAC/object state, classification, MFA và SoD tiếp tục được áp ở leaf.
- [ ] API tạo grant, share, revoke và đổi expiry đều có permission/approval riêng.
- [ ] Ghi grant con và thay đổi parent có transaction/serialization hoặc consistency model được duyệt.
- [ ] Worker/service account có PEP tại business boundary, không chỉ quyền hạ tầng.
- [ ] Các đường REST, RPC, GraphQL, bulk, export, file gateway và queue tuân thủ chính sách tương đương.
- [ ] Cache decision/chain xét subject, tenant, action, resource, ancestor revisions, policy/context và expiry.
- [ ] PIP/STS/PDP lỗi hoặc snapshot thiếu không biến thành quyền mặc định.
- [ ] Audit ghi actor thực, root, chain refs, decision, policy version và outcome; không ghi secret.
- [ ] Test có happy path, scope sai, chéo tenant, revoke ancestor, concurrency, SoD và side effects.

## 29. Ghi nhớ

**Delegation chain là chuỗi các grant liên tiếp truyền thẩm quyền có giới hạn từ root principal tới actor cuối.** Muốn một action được phép, hệ thống phải xác minh **toàn bộ nguồn quyền, từng liên kết delegator–delegatee, quyền tái ủy quyền, scope action/resource/tenant, thời hạn, audience, trạng thái thu hồi và context**, chứ không chỉ kiểm tra leaf token. Nguyên tắc **attenuation** ngăn grant con mở rộng quyền, còn PEP/PDP/PIP bảo đảm dữ liệu tin cậy và quyết định cuối được thực thi ở server. Cần đặc biệt kiểm soát **confused deputy, SoD, token forwarding, cache/revocation và job bất đồng bộ**. Khi không thể chứng minh `PERMIT` cuối hợp lệ cho đúng subject–action–resource–context, **không thực hiện action**.
