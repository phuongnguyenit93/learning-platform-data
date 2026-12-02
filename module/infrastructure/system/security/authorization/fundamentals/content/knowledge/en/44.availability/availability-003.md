# Fail-closed trade-off — Đánh đổi giữa từ chối an toàn và tính sẵn sàng của hệ thống phân quyền

> **Chương:** Availability  
> **Học phần:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — nắm nền tảng phân quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**; phân biệt xác thực với quyết định cấp quyền; thực hành RBAC, ABAC, quyền cấp đối tượng/tenant, thực thi tại server, quản lý chính sách, kiểm toán và kiểm thử lỗ hổng truy cập.

Trong một hệ thống yêu cầu xác thực và phân quyền ở mọi API, đôi khi dịch vụ cung cấp chính sách (Policy Decision Point — PDP), kho quyền truy cập (ACL), dịch vụ danh tính hoặc hệ thống thuộc tính không hoạt động. API không thể trả lời chắc chắn: **người dùng này có quyền thực hiện hành động trên tài nguyên này hay không?**

Hai cách xử lý tưởng như đơn giản tạo ra một đánh đổi lớn:

- **Fail-open:** nếu không kiểm tra được quyền thì vẫn cho phép để chức năng tiếp tục hoạt động. Cách này có thể cải thiện khả dụng tức thời nhưng làm mất ranh giới bảo mật, dẫn đến BOLA/IDOR, leo thang đặc quyền và rò rỉ giữa tenant.
- **Fail-closed:** nếu không xác minh được điều kiện cấp quyền bắt buộc thì **không thực thi hành động được bảo vệ**. Cách này giảm nguy cơ cấp quyền trái phép nhưng có thể khiến request hợp lệ bị từ chối hoặc tạm thời không phục vụ được.

Bài học không cổ vũ đóng toàn bộ sản phẩm khi một dịch vụ lỗi. Mục tiêu là **giữ nguyên tính đúng đắn của quyết định phân quyền trong khi thiết kế các phương án tăng tính sẵn sàng có chứng cứ**: nguồn quyền dự phòng đáng tin cậy, policy bundle cục bộ còn hiệu lực, kiểm soát cache, cơ chế giảm cấp dịch vụ, timeout và vận hành khi sự cố.

Ví dụ: tenant A có An là analyst và Bình là tenant admin. An yêu cầu xuất file chứa dữ liệu nhạy cảm, nhưng PDP đang timeout. Nếu API tự xem timeout là `allow`, An có thể xuất cả dữ liệu chưa được cấp hoặc dữ liệu tenant B. Nếu API không thể xác minh đủ điều kiện, nó nên **ngừng hành động xuất** và trả phản hồi phù hợp. Trong khi đó, trang tài liệu công khai không cần quyền vẫn có thể hoạt động bình thường.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác biệt giữa `deny`, `not applicable`, `indeterminate/error`, fail-closed và fail-open.
2. Phân tích đánh đổi **confidentiality/integrity** với **availability**, phân biệt request nhạy cảm với chức năng công khai.
3. Xác định các điểm lỗi trong chuỗi authentication → thu thập thuộc tính → PDP → PEP → thực thi dữ liệu.
4. Thiết kế đường dự phòng an toàn khi PDP, ACL store, identity provider hoặc cache gặp lỗi mà không bỏ qua tenant, scope, RBAC/ABAC và quyền cấp đối tượng.
5. Đặt timeout, deadline, circuit breaker, backpressure, retry giới hạn và degraded mode có kiểm soát.
6. Lựa chọn chính sách TTL, versioning và invalidation phù hợp với yêu cầu thu hồi quyền.
7. Viết test lỗi/chặn quyền, chaos test và quan sát hệ thống để chứng minh **khả dụng được nâng cao nhưng không làm tăng tập request được cấp quyền trái chính sách**.

## 2. Fail-closed có nghĩa chính xác là gì?

**Fail-closed** trong authorization là nguyên tắc: nếu một yêu cầu cần quyền truy cập mà hệ thống **không chứng minh được quyền đó** theo chính sách đang có hiệu lực, PEP không được cho phép hành động được bảo vệ.

```text
ALLOW       -> thực thi action và các giới hạn đi kèm
DENY        -> không thực thi action
INDETERMINATE / ERROR (không xác định được quyền)
            -> không thực thi action; phản hồi lỗi/thử lại phù hợp
```

Khác biệt quan trọng:

- **Deny** là kết quả chính sách xác định: ví dụ token hợp lệ nhưng thiếu `reports:export`, user không thuộc ACL hoặc tenant không khớp.
- **Indeterminate** là hệ thống không thể xác định quyết định: ví dụ kho ACL timeout hoặc PDP lỗi parse policy. Đây không phải bằng chứng rằng user bị cấm theo nghiệp vụ, nhưng cũng **không** phải lý do cho phép.
- **Not applicable** là một rule cụ thể không áp dụng cho request. Kết quả cuối cùng phụ thuộc thuật toán kết hợp rule; nếu không có rule cho phép phù hợp, hệ thống nên mặc định từ chối.
- **Unauthenticated** là không xác minh được danh tính/token. Đây là tình trạng khác với token hợp lệ nhưng không có quyền.
- **Fail-closed** mô tả **hành vi thực thi bảo mật**, không nhất thiết là việc mọi lỗi đều trả `403`, không đồng nghĩa với tự động tắt mọi API hay xóa dữ liệu.

### 2.1. Bảng trạng thái quyết định

| Tình huống | Điều biết chắc | PEP nên làm | Phản hồi điển hình |
|---|---|---|---|
| Token không hợp lệ/hết hạn | Không có danh tính hợp lệ | Không thực thi | `401 Unauthorized` |
| Token hợp lệ, policy trả `deny` | Caller không đủ quyền | Không thực thi | `403 Forbidden` hoặc `404` theo chính sách che giấu đối tượng |
| Token hợp lệ, PDP trả `allow` và scope đầy đủ | Đủ điều kiện tại thời điểm đánh giá | Thực thi trong phạm vi được duyệt | `2xx` khi thao tác thành công |
| PDP timeout, không có đường dự phòng | Quyền chưa xác định | Không thực thi, cho phép retry có kiểm soát | Thường `503 Service Unavailable` |
| Kho ACL không trả được dữ liệu bắt buộc | Không thể xác minh ACL | Không tự coi ACL rỗng là grant | `503`/lỗi thích hợp, không tạo side effect |
| Rule không áp dụng và không có allow khác | Không có căn cứ cấp quyền | Default deny | Theo hợp đồng API, thường `403` |
| Resource thuộc tenant B, user thuộc A | Biết chắc vi phạm tenant | Từ chối ngay | `403/404` |
| Policy cục bộ hợp lệ chứng minh đủ quyền | Đã có quyết định đáng tin theo cơ chế dự phòng | Có thể thực thi theo scope | Phụ thuộc kết quả nghiệp vụ |

**Lưu ý giao thức:** `401` không phải mã thay thế cho mọi trường hợp PDP lỗi; `403` không nên được sử dụng vô phân biệt cho sự cố hạ tầng. Nếu nguồn quyết định không sẵn sàng, mã `503` giúp client hiểu đây có thể là sự cố tạm thời mà vẫn giữ hành vi bảo mật **không cấp quyền**.

## 3. Vì sao đây là đánh đổi về availability?

Một API riêng tư có thể phụ thuộc nhiều thành phần: identity provider, database membership, ACL store, PDP, gateway và hệ thống dữ liệu. Nếu bắt buộc gọi PDP qua mạng cho **mọi** request, một lỗi PDP có thể khiến phần lớn API riêng tư không sử dụng được dù business database vẫn bình thường.

Mô hình đơn giản cho hệ thống phụ thuộc **tuần tự** vào hai dịch vụ độc lập:

```text
availability_of_both = availability_A × availability_B
```

Chẳng hạn, nếu API nghiệp vụ sẵn sàng 99,95% và một PDP từ xa sẵn sàng 99,90%, giả sử độc lập và không có dự phòng, tính sẵn sàng kết hợp khoảng:

```text
0.9995 × 0.9990 = 0.9985005 ≈ 99,85%
```

Các số trên **chỉ minh họa**. Hệ thống thật có lỗi tương quan, cơ chế retry, timeout, cache, pool kết nối và nhiều đường thực thi; không thể nhân uptime một cách máy móc để suy ra SLA thực tế.

**Vấn đề cốt lõi:** nếu bỏ PDP để giữ API “sống”, hệ thống có thể đạt throughput cao nhưng **mất tính đúng đắn của authorization**. Một lời gọi trả `200 OK` cho user không được quyền không phải là thành công đúng nghĩa. Do đó, availability của dịch vụ có bảo mật nên được hiểu là **khả năng thực hiện các thao tác hợp lệ mà không cho phép thao tác trái quyền**.

### 3.1. Phân biệt khả dụng sản phẩm và khả dụng của năng lực được bảo vệ

| Chức năng | Có cần quyết định quyền động không? | Hành vi khi PDP lỗi |
|---|---|---|
| Trang giới thiệu công khai | Không, nếu thật sự công khai | Vẫn phục vụ nếu không phụ thuộc PDP |
| Trang trạng thái công khai | Thường không | Vẫn có thể phục vụ độc lập |
| Đọc đơn hàng riêng | Có: token, tenant, ACL | Không tiết lộ nếu không xác minh được quyền |
| Xuất dữ liệu nhạy cảm | Có: export permission, object, row/column scope | Không xuất khi quyền chưa rõ |
| Cấp role quản trị | Có: quyền gán role, target, tenant, approval | Không thay đổi quyền |
| Kiểm tra sức khỏe hạ tầng nội bộ | Tùy endpoint và độ nhạy | Thiết kế health probe riêng, không mở API dữ liệu |
| Xem dữ liệu trước đây đã tải trên thiết bị | Khác với một request server mới | Phụ thuộc chính sách lưu offline và độ nhạy, không được mặc định “đã có cache là được phép” |

Một hệ thống có thể duy trì chức năng công khai hoặc chức năng không đòi hỏi quyền động trong khi **tạm ngừng hành động nhạy cảm**. Đây là *graceful degradation* có mục tiêu, không phải fail-open.

## 4. Chuỗi phụ thuộc và các điểm lỗi

```mermaid
flowchart TD
    U[Client yêu cầu API] --> AUTH[Authentication: verify token / session]
    AUTH --> PREP[PEP chuẩn bị subject action resource context]
    PREP --> ATTR[Role ACL membership resource attributes]
    ATTR --> PDP[PDP evaluate policy]
    PDP --> DEC{Decision}
    DEC -->|Allow có scope| ENF[PEP áp tenant ACL row/column obligations]
    ENF --> DB[DB / worker / file storage]
    DEC -->|Deny| NO[Từ chối và audit]
    DEC -->|Error / Indeterminate| FB{Fallback đáng tin còn hiệu lực?}
    FB -->|Có| PDP2[Đánh giá độc lập bằng policy/nguồn dự phòng]
    PDP2 --> DEC
    FB -->|Không| UNAV[Không thực thi; lỗi tạm thời an toàn]
```

Khi dùng cơ chế dự phòng, không được khiến vòng đánh giá lặp vô hạn; sơ đồ trên minh họa việc một kết quả dự phòng **có thể thay thế kết quả PDP lỗi** nếu và chỉ nếu cơ chế dự phòng đáp ứng đầy đủ điều kiện tin cậy. Trong triển khai thật cần giới hạn số lần thử và chặn vòng lặp.

### 4.1. Lỗi ở đâu dẫn đến rủi ro gì?

| Điểm lỗi | Rủi ro nếu fail-open | Cách xử lý an toàn |
|---|---|---|
| **JWT validation/introspection** | Chấp nhận token giả, sai audience hoặc hết hạn | Không chấp nhận danh tính chưa xác minh |
| **Membership/role store** | User đã bị thu hồi vẫn dùng quyền cũ hoặc được mặc định là admin | Kiểm tra nguồn dự phòng có tính nhất quán được cam kết; nếu không, dừng |
| **ACL/object metadata** | BOLA/IDOR, đọc tài nguyên không được cấp | Không trả object/không ghi nếu thiếu quyền đối tượng |
| **Tenant resolver** | Cross-tenant access khi tin `tenantId` của client | Tenant được xác minh ở server; thiếu thì từ chối |
| **PDP** | Mọi action bị cho qua khi không có decision | Bảo vệ PEP và chỉ fallback sang policy đáng tin |
| **Policy bundle distribution** | Instance dùng rule cũ sau cập nhật deny | Version, max age, phân phối/thu hồi có kiểm soát |
| **Context provider** | Bỏ điều kiện MFA, approval, risk hoặc thời gian | Điều kiện bắt buộc không xác minh được → không allow |
| **Decision cache** | Trả `allow` cũ sau revoke hoặc context hết hạn | Key và TTL đúng phạm vi, invalidation/revalidate |
| **Audit pipeline** | Không truy vết thao tác đặc quyền | Durable queue/outbox hoặc yêu cầu audit đồng bộ theo mức rủi ro |
| **Message queue/worker** | Job được thực thi bằng quyền kỹ thuật thay cho user | Scoped job grant/ủy quyền lại khi thực thi |

Lỗi **ở một thuộc tính không liên quan** không nhất thiết làm mọi rule vô hiệu. Một policy engine có thể xác định `deny` chắc chắn từ một điều kiện bắt buộc khác, ví dụ tenant sai; không cần gọi PDP/ACL bổ sung nếu thiết kế cho phép. Đây là một cách giảm chi phí và phụ thuộc mà **không làm mất an toàn**.

## 5. Fail-open nguy hiểm thế nào trong hệ thống phân quyền?

Giả sử có endpoint:

```ts
// MINH HỌA LỖI — không dùng trong sản phẩm.
async function canExport(request: ExportRequest): Promise<boolean> {
  try {
    return (await pdp.evaluate(request)).allow;
  } catch (error) {
    return true; // Sai: PDP lỗi được biến thành grant.
  }
}
```

Khi PDP timeout, mọi subject có thể được phép xuất dữ liệu dù bị từ chối theo RBAC/ABAC, ACL hoặc ranh giới tenant. Lỗ hổng không chỉ tồn tại trong thời điểm sự cố: kẻ tấn công có thể tạo tải để làm PDP quá hạn, rồi lợi dụng nhánh lỗi cho phép.

Các mẫu fail-open ngầm cũng nguy hiểm:

- Gán `roles = ["admin"]` nếu role store không phản hồi.
- Khi ACL query lỗi, trả danh sách rỗng rồi coi “không có deny entry” là allow.
- Dùng `cachedDecision?.allow ?? true`.
- Nếu bỏ qua middleware authz, API vẫn thực thi business logic.
- Chỉ kiểm tra quyền ở UI; khi auth service lỗi, backend bỏ qua.
- Worker dùng service account với quyền DB toàn cục để thực thi job của user thiếu grant.
- Cho một tenant admin quyền platform vì thiếu metadata tenant.

**Thiết kế tốt không chỉ cần `catch { deny }` mà còn phải bảo vệ mọi đường phụ**, không để business service, queue hay cache đi tắt qua ranh giới authorization.

## 6. Phân loại hành động theo rủi ro để giảm cấp dịch vụ

Fail-closed không có nghĩa mọi chức năng có cùng chính sách outage. Phân loại theo mục đích và hậu quả:

| Loại hành động | Ví dụ | Chính sách khi không xác định được quyền |
|---|---|---|
| **Công khai, không yêu cầu authorization** | Trang public documentation | Vẫn phục vụ nếu dữ liệu thật sự công khai |
| **Đọc dữ liệu riêng** | Đọc đơn hàng, hồ sơ, report | Không trả dữ liệu nếu không kiểm tra được scope/tenant/ACL |
| **Xuất/tải dữ liệu nhạy cảm** | CSV chứa PII, báo cáo tài chính | Dừng export/download khi quyền không rõ |
| **Thay đổi dữ liệu nghiệp vụ** | Sửa trạng thái order, hoàn tiền | Không thực thi write nếu policy chưa rõ |
| **Thay đổi quyền/chính sách** | Cấp role, tạo API key, thay ACL | Fail-closed nghiêm ngặt, thêm phê duyệt/MFA nếu cần |
| **Job chạy nền** | Export, đồng bộ quyền | Chỉ chạy với grant/decision còn hợp lệ tại thời điểm thực thi |
| **Chức năng chỉ cần thông tin không nhạy cảm** | Danh mục public đã được phân loại | Có thể dùng đường phục vụ độc lập đã xác định |

**Không tự chuyển request nhạy cảm thành public** chỉ để tăng availability. Một chính sách được phê duyệt có thể cho phép *degraded read-only mode* cho một số thao tác; nhưng “read-only” không có nghĩa không nguy hiểm: đọc hồ sơ riêng hoặc xem báo cáo nhạy cảm vẫn gây rò rỉ.

### 6.1. Ưu tiên giảm tính năng thay vì giảm bảo mật

Ví dụ trong một ứng dụng:

1. Trang công khai và tài liệu sử dụng vẫn hiển thị.
2. User đã xác thực có thể xem thông báo “quyền truy cập đang được xác minh”.
3. API xuất file nhạy cảm trả lỗi tạm thời, không tạo job.
4. Giao diện có thể hiển thị dữ liệu tĩnh vốn được phân loại công khai.
5. Không tự bypass quyền chỉ vì thiếu một thuộc tính, PDP hoặc database membership.

Nếu ứng dụng hỗ trợ offline với dữ liệu đã đồng bộ, cần **thiết kế riêng mô hình quyền offline**: dữ liệu nào có thể lưu, trong bao lâu, có mã hóa không, cách xử lý logout/thu hồi quyền, và có cần khóa nội dung sau expiry không. Không suy ra rằng cache local luôn an toàn để phục vụ vô hạn.

## 7. Fallback an toàn khác fail-open như thế nào?

Một **fallback an toàn** là đường khác có thể cung cấp **đủ bằng chứng cho cùng quyết định**, không phải đường “bỏ qua xác minh”. Nó phải được kiểm soát nguồn dữ liệu, chính sách, phiên bản và tuổi hiệu lực.

Ví dụ hợp lệ khi được thiết kế đầy đủ:

- PDP local đánh giá policy bundle đã được kiểm chứng, còn trong giới hạn tuổi/phiên bản được chấp nhận, với đủ thuộc tính đã xác minh.
- Một bản sao ACL/entitlement **có cơ chế nhất quán và version** thỏa cam kết thu hồi của hệ thống.
- Chuyển sang PDP dự phòng khác vùng, dùng cùng chính sách và nguồn thuộc tính phù hợp.
- Quyết định `deny` xác định từ tenant sai hoặc thiếu scope có thể được trả ngay mà không cần chờ một dịch vụ khác.

Ví dụ **không** đủ:

- Cache `allow` bất kỳ, dù không biết policy nào hay bao giờ được tạo.
- Bản snapshot role không có hạn dùng và không biết quyền có bị thu hồi hay chưa.
- Policy bundle local không kiểm tra chữ ký/nguồn hoặc bỏ qua rule deny vừa phát hành.
- Giả định “user từng được cấp quyền” đồng nghĩa “user vẫn có quyền”.
- Tin `tenantId`, `isAdmin`, `mfaPassed` do client tự gửi khi provider không sẵn sàng.

### 7.1. Điều kiện tối thiểu cho local PDP dự phòng

Một thiết kế thực tế nên làm rõ:

1. **Provenance:** policy bundle được nhận từ nguồn quản lý policy đáng tin cậy qua kênh bảo vệ và được xác minh tính toàn vẹn.
2. **Version:** bundle có ID/phiên bản rõ và cơ chế kiểm tra phiên bản hiệu lực cho hành động liên quan.
3. **Max age:** giới hạn tuổi dùng khi offline phù hợp độ nhạy, thay vì giữ bundle vô hạn.
4. **Attribute freshness:** subject, ACL, tenant membership và ngữ cảnh MFA/approval vẫn phải đáng tin; policy tốt với dữ liệu quyền cũ vẫn có thể `allow` sai.
5. **Decision equivalence:** với input và phiên bản tương đương, fallback trả quyết định giống đường chính; chạy conformance tests.
6. **Revocation:** thiết kế rõ quyền bị thu hồi được truyền qua version/invalidation hoặc source-of-truth khi có lỗi; không hứa thu hồi ngay nếu offline không thể chứng minh.
7. **Observability:** ghi mode `primary` hay `fallback`, policy version, lỗi nguồn và số lần chuyển chế độ.

Đối với thao tác quản trị nhạy cảm có yêu cầu thu hồi **tức thời**, bản policy local không nhận được phiên bản mới có thể **không đủ an toàn để sử dụng**. Trong trường hợp đó, hành động phải tiếp tục bị chặn cho đến khi có bằng chứng cập nhật.

## 8. Cache quyết định và bài toán freshness

Cache có thể giảm phụ thuộc PDP và cải thiện khả dụng khi mạng biến động. Tuy nhiên, **authorization decision phụ thuộc vào nhiều thành phần có thể thay đổi**: role, membership, ACL, tenant, resource classification, MFA, approval, policy version, thời gian và trạng thái token.

### 8.1. Cache key phải phân biệt request thực sự

Ví dụ key khái niệm:

```text
authz:
  subject=user_42
  tenant=tenant_A
  action=reports:read
  resource=report_57
  policyVersion=8
  entitlementVersion=23
  aclVersion=11
  contextClass=standard
```

Key `role=analyst:action=read` không đủ: hai analyst cùng tenant có thể khác ACL, còn cùng một user có thể có role khác ở tenant khác. `reports:read` không được tái dùng làm `reports:export`.

**Quan trọng:** các thành phần của key phải được lấy từ nguồn đáng tin và phản ánh **mọi yếu tố thực sự ảnh hưởng policy**. Với điều kiện biến động liên tục như MFA freshness, risk score hoặc approval, có thể chọn **không cache decision allow**.

### 8.2. TTL bị ràng buộc bởi điều kiện cấp quyền

Giả sử:

- Decision cache cấu hình 60 giây.
- Access token còn 30 giây.
- MFA đủ mới chỉ còn 12 giây.
- Approval còn 45 giây.

TTL hợp lệ của một quyết định phụ thuộc các điều kiện này không được vượt **mốc sớm nhất trong số các điều kiện bắt buộc**, ở ví dụ là 12 giây, nếu các điều kiện khác vẫn ổn định.

```text
effectiveTTL <= min(
  configuredDecisionTTL,
  remainingTokenLifetime,
  remainingMfaFreshness,
  remainingApprovalLifetime,
  otherRelevantValidityBounds
)
```

Đây chỉ là **giới hạn trên**, không bảo đảm revocation an toàn. Role và ACL có thể bị thu hồi ngay sau khi decision được cache; nếu không có cơ chế invalidation hoặc kiểm tra version đáng tin cậy, một `allow` vẫn có thể lỗi thời trong TTL.

### 8.3. Stale-while-revalidate và stale-if-error

Các chiến lược phục vụ cache cũ có thể chấp nhận cho **nội dung công khai** nhưng nguy hiểm với **authorization allow**:

- Không tự phục vụ `allow` đã hết hạn khi PDP timeout.
- Nếu chấp nhận grace period theo chính sách cho một loại hành động cụ thể, phải chứng minh không vượt giới hạn thu hồi và điều kiện bảo mật, thay vì dùng quy tắc chung.
- Có thể cache `deny` trong giới hạn phù hợp; cache deny dài có thể trì hoãn quyền mới được cấp, gây vấn đề availability/UX nhưng thường không mở rộng truy cập.
- Cache response riêng theo user/tenant không tự loại bỏ yêu cầu ACL hoặc quyền trên field nếu cache hit bỏ qua PEP.

### 8.4. Cache lỗi không phải lý do cho phép

Nếu Redis mất kết nối, API cần biết cách đánh giá trực tiếp bằng nguồn quyền đáng tin hoặc trả lỗi an toàn. Không dùng:

```ts
// SAI: cache hỏng đồng nghĩa với allow.
const allowed = (await decisionCache.get(key)) ?? true;
```

Ngược lại, nếu cache miss và PDP còn hoạt động, API có thể tính decision mới. **Fail-closed không yêu cầu từ chối mọi cache miss**, mà yêu cầu từ chối khi *không còn đủ cơ sở để ra quyết định*.

## 9. Thiết kế PEP với kiểu decision rõ ràng

Một nguồn lỗi nguy hiểm là ép mọi kết quả từ PDP thành boolean, khiến `null`, exception hay timeout bị xem nhầm thành allow. Nên mô hình hóa trạng thái riêng.

Ví dụ TypeScript **minh họa**, các helper mạng, token và thuộc tính cần được hiện thực, không phải bộ middleware có thể chạy ngay.

```ts
type AuthzRequest = {
  subjectId: string;
  tenantId: string;
  action: "orders:read" | "orders:update" | "reports:export";
  resourceId: string;
  policyVersionHint?: string;
};

type ScopedAllow = {
  type: "allow";
  tenantId: string;
  resourceId: string;
  fields?: readonly string[];
  policyVersion: string;
};

type AuthzDecision =
  | ScopedAllow
  | { type: "deny"; reasonCode: string; policyVersion: string }
  | { type: "indeterminate"; reasonCode: string };

type Response = {
  status: number;
  body: { error?: string; data?: unknown };
};

async function resolveAuthorization(
  input: AuthzRequest,
  deadlineMs: number
): Promise<AuthzDecision> {
  try {
    const primary = await evaluatePrimaryPdp(input, deadlineMs);
    if (isWellFormedDecision(primary, input)) return primary;
  } catch (error) {
    recordPdpFailure(error);
  }

  // Chỉ sử dụng nguồn dự phòng được thiết kế, cùng hợp đồng bảo mật.
  const local = await evaluateVerifiedFallbackIfValid(input);
  if (local && isWellFormedDecision(local, input)) {
    return local;
  }
  return { type: "indeterminate", reasonCode: "authorization_unavailable" };
}

async function handleReadOrder(
  bearerToken: string,
  orderId: string
): Promise<Response> {
  // Authentication phải xác minh token/issuer/audience/hạn dùng.
  const principal = await verifyAccessTokenAndLoadPrincipal(bearerToken);
  if (!principal) {
    return { status: 401, body: { error: "unauthorized" } };
  }

  // Tenant từ principal đã xác minh, không tin tenantId do client khai.
  if (!principal.scopes.has("orders:read")) {
    return { status: 403, body: { error: "insufficient_scope" } };
  }

  const orderMeta = await findOrderMetadataWithinTenant(
    principal.tenantId, orderId
  );
  if (!orderMeta) {
    return { status: 404, body: { error: "not_found" } };
  }

  const decision = await resolveAuthorization({
    subjectId: principal.id,
    tenantId: principal.tenantId,
    action: "orders:read",
    resourceId: orderMeta.id
  }, 200);

  if (decision.type === "deny") {
    return { status: 403, body: { error: "forbidden" } };
  }
  if (decision.type !== "allow") {
    return { status: 503, body: { error: "authorization_unavailable" } };
  }

  // PEP bảo đảm allow là cho đúng resource/tenant/action; type checker
  // không thay được xác minh nội dung decision và policy version.
  if (decision.tenantId !== principal.tenantId ||
      decision.resourceId !== orderMeta.id) {
    return { status: 503, body: { error: "invalid_authorization_result" } };
  }

  const data = await loadAuthorizedOrderFields(
    principal.tenantId, orderMeta.id, decision.fields
  );
  return { status: 200, body: { data } };
}
```

**Yêu cầu triển khai thực tế:**

- `evaluatePrimaryPdp` phải xác thực nguồn trả decision, kiểm tra kiểu/định dạng, action/resource/tenant/policy version và scope; không tin một JSON `allow:true` không có provenance.
- `evaluateVerifiedFallbackIfValid` phải kiểm tra bundle version, thời hạn, quyền hiện hành và ngữ cảnh; **trả `null` nếu không đủ chứng cứ**.
- `isWellFormedDecision` là kiểm tra cấu trúc và ràng buộc: một result `allow` thiếu trường bắt buộc **không** được chấp nhận.
- Code minh họa không bao gồm mọi chính sách object/ACL, refresh token, audit, circuit breaker, transaction và race; các thành phần này cần được thực thi trong hệ thống thật.
- Với lỗi khi tải `principal` hoặc `orderMeta`, phải xử lý như sự cố nguồn dữ liệu hoặc `not found` theo ngữ nghĩa đã xác nhận; **không** biến timeout database thành việc khẳng định resource không tồn tại hoặc thành `allow`.
- Nếu `decision.fields` được cung cấp, bước tạo response phải chỉ xuất những trường được cấp; không dùng `undefined` để mặc định trả toàn bộ dữ liệu khi policy yêu cầu field-level restriction.

### 9.1. Không để lời gọi fallback gây sự cố mới

Fallback cũng có thể chậm/lỗi. Đặt deadline tổng cho quyết định, ví dụ ngân sách minh họa 200 ms, và chia thời gian cho primary/fallback. Nếu primary đã dùng hết deadline, fallback không được treo request vô hạn. Đừng retry mù quáng một dịch vụ đang lỗi, vì có thể gây **retry storm** và làm outage kéo dài.

Một lựa chọn tốt là giới hạn số request fallback cùng lúc, dùng bulkhead riêng và đo tỷ lệ thất bại. Khi cả hai nguồn không thể chứng minh quyền, **trả lỗi an toàn**.

## 10. Circuit breaker, timeout, retry và backpressure

Fail-closed là nguyên tắc **bảo mật**; circuit breaker và backpressure là công cụ **khả dụng** để tránh sự cố lan rộng.

| Kỹ thuật | Mục đích | Lưu ý phân quyền |
|---|---|---|
| **Timeout/deadline** | Không để request chờ PDP vô hạn | Hết deadline = quyền chưa xác định, không allow |
| **Circuit breaker** | Ngừng gọi dịch vụ đã lỗi để tránh dồn tải | Khi breaker mở, dùng fallback hợp lệ hoặc từ chối |
| **Bounded retry** | Xử lý lỗi ngắn hạn/transient | Retry có giới hạn và deadline chung |
| **Exponential backoff + jitter** | Giảm các đợt retry cùng thời điểm | Không kéo dài request nhạy cảm quá hạn |
| **Bulkhead** | Cô lập pool tài nguyên giữa các tính năng | Không để PDP outage làm nghẽn endpoint public |
| **Rate limiting** | Hạn chế tải hoặc hành vi lạm dụng | Cần phân biệt 429 với 403/503; không thay cho authorization |
| **Load shedding** | Từ chối request quá tải có kiểm soát | Từ chối trước khi làm side effect |
| **Warm standby PDP** | Có nguồn quyết định dự phòng | Đồng bộ policy/thuộc tính, kiểm soát version |
| **Queueing có giới hạn** | Dời tác vụ không tức thời | Job phải mang grant và re-authorize khi thực thi |

### 10.1. Deadline chung

Ví dụ ngân sách nội bộ giả định:

```text
API deadline toàn request:    800 ms
  token/principal:            100 ms
  fetch attrs:               150 ms
  primary PDP:               120 ms
  fallback PDP:              100 ms (chỉ nếu còn deadline)
  business operation:        250 ms
  reserve:                    80 ms
```

Phân bổ trên chỉ là ví dụ để tư duy, không phải thông số chuẩn. Deadline cần xét distribution p95/p99, retry, độ ưu tiên của action và SLA.

Điểm quan trọng: một fallback có thể chạy song song hoặc sau primary tùy kiến trúc, nhưng **không để kết quả chậm từ đường lỗi ghi đè decision an toàn đã chốt**. Cancellation, duplicate requests và side effects cần được xử lý idempotent hoặc qua transaction thích hợp.

### 10.2. Phân biệt từ chối vì quá tải và vì thiếu quyền

Nếu rate limit chặn user, `429 Too Many Requests` có thể phù hợp; nếu PDP outage, `503` có thể phù hợp. Cả hai đều phải **không thực thi hành động** khi điều kiện cần chưa được xác minh. Các mã này không thay thế policy decision nếu không có lỗi.

Với request thay đổi dữ liệu hoặc gán quyền, client retry có thể gây lặp side effect. Đặt idempotency key hoặc cơ chế xử lý idempotent phù hợp và luôn thực thi quyền ở mỗi lần retry theo chính sách hiện hành.

## 11. Availability của audit và các nghĩa vụ bảo mật

Một decision `allow` có thể kèm **obligations**: ghi audit, đánh dấu lý do xuất, giới hạn số hàng, yêu cầu xác nhận lại hoặc tạo event kiểm toán. Nếu audit sink không khả dụng, xử lý thế nào?

Điều này phải được chính sách rủi ro quy định:

- Với hành động rất nhạy cảm mà **ghi audit bền vững là điều kiện bắt buộc**, nếu không thể bảo đảm ghi nhận, PEP không nên thực thi hành động.
- Với các hành động mà audit có thể ghi bất đồng bộ, có thể dùng outbox/queue bền vững, retry có kiểm soát và theo dõi backlog. Chỉ tiếp tục khi cơ chế này vẫn bảo đảm yêu cầu audit đã công bố.
- Đối với log metrics không phải nghĩa vụ bảo mật, lỗi phát metrics có thể không cần chặn request, nhưng không được che giấu lỗi của hệ thống authorization.

Một cách phân biệt:

```text
Authorization decision: ALLOW
Obligations: audit_durable = required
Audit enqueue: FAILED, không có đường lưu bền vững khác
=> KHÔNG hoàn thành hành động nếu policy yêu cầu audit trước commit
```

Nếu audit được ghi sau commit, hệ thống cần đánh giá rủi ro mất audit khi crash và chọn transactional outbox hoặc cơ chế tương đương cho hành động yêu cầu chứng cứ mạnh.

**Không ghi access token, refresh token, session cookie, full policy input nhạy cảm, PII hoặc signed URL vào audit.** Nên ghi actor, tenant, action, resource ID đã được phân loại, decision, reason code, policy version và correlation ID với quyền truy cập log phù hợp.

## 12. Quyền bị thu hồi trong thời gian outage

Đây là bài toán quan trọng nhất của fail-closed trade-off.

Giả sử:

```text
10:00  User An có quyền reports:export
10:01  Access token được cấp, hết hạn lúc 11:00
10:05  Admin thu hồi quyền export của An
10:05  Kênh event invalidation đến một vùng đang lỗi
10:06  An gọi export với token cũ tại vùng lỗi
```

Nếu vùng lỗi chỉ nhìn scope cũ của JWT hoặc cached `allow`, hệ thống có thể cho An xuất trái chính sách. Token hợp lệ về chữ ký và `exp` **không bảo đảm ACL/role hiện hành vẫn hợp lệ**.

Các chiến lược cần so sánh:

| Chiến lược | Khả dụng khi lỗi | Khả năng đáp ứng thu hồi |
|---|---|---|
| Đánh giá quyền trực tiếp từ source of truth | Giảm nếu source lỗi | Phụ thuộc độ nhất quán của source |
| PDP replica đồng bộ version quyền | Tốt hơn nếu replica còn sẵn | Chỉ an toàn theo cam kết đồng bộ/thứ tự |
| Decision cache TTL ngắn | Tăng cache hits | Vẫn có cửa sổ stale allow |
| Event-driven invalidation | Tăng tính cập nhật | Event có thể mất/đến trễ; cần version và retry |
| Token ngắn hạn + kiểm tra ACL | Giảm tuổi token | Không thay việc thu hồi ACL hiện hành |
| Không có nguồn quyền đáng tin | Thao tác được bảo vệ không sẵn sàng | Fail-closed, không có sai allow do thiếu chứng cứ |

Không có chiến lược vừa **luôn sẵn sàng trong mọi phân vùng mạng** vừa **luôn biết ngay mọi lần thu hồi quyền trên mọi vùng** mà không có các giả định và giới hạn nhất quán cụ thể. Cần công bố **revocation SLA/consistency model** theo mức rủi ro, thay vì hứa chung “thu hồi tức thời” trong một kiến trúc chỉ dựa trên cache eventual-consistency.

### 12.1. Version/epoch quyền

Một lựa chọn là duy trì `entitlementVersion` hoặc `policyVersion` của subject/tenant. Khi quyền bị thay đổi, version tăng; cache key cũ không còn khớp nếu PEP/PDP có thể kiểm tra version mới qua nguồn tin cậy.

Nhưng **version chỉ hữu ích nếu nơi ra quyết định biết phiên bản hiện hành**. Nếu vùng đang offline chỉ giữ version cũ, nó không thể đoán được quyền đã bị thu hồi. Do đó, chính sách phải quy định khi mất khả năng kiểm tra version thì loại action nào có thể tiếp tục dựa trên snapshot, trong giới hạn bao lâu; với action nhạy cảm thường cần chặn.

### 12.2. Background job và TOCTOU

Một job xuất file có thể được nhận lúc 10:00 khi user có quyền, nhưng thực thi lúc 10:30 sau khi quyền đã thu hồi. Trạng thái `queued` không phải một quyết định `allow` vĩnh viễn.

Với job nhạy cảm cần:

1. Ghi nhận actor, tenant, action, resource, phạm vi dữ liệu, thời điểm tạo và policy/grant reference.
2. Dùng grant công việc được phê duyệt rõ ràng có hạn, hoặc đánh giá lại quyền lúc worker thực thi.
3. Kiểm tra lại quyền tải đúng job/file khi user yêu cầu download.
4. Từ chối an toàn nếu nguồn quyền bắt buộc không hoạt động.
5. Có chính sách xóa/thu hồi tệp hoặc signed URL nếu quyền thay đổi sau khi tạo.

Không dùng quyền kỹ thuật toàn cục của worker thay thế quyền nghiệp vụ của request gốc.

## 13. Theo dõi và SLO: đo cả khả dụng lẫn an toàn

Một dashboard chỉ ghi `HTTP 2xx rate` không đủ. Khi fail-open, tỷ lệ 2xx có thể tăng trong khi quyền sai tăng nguy hiểm.

Các metric hữu ích:

| Metric | Ý nghĩa | Cách diễn giải |
|---|---|---|
| `authz_primary_availability` | Tỷ lệ primary PDP trả decision hợp lệ | Phân loại theo region/action |
| `authz_fallback_usage` | Tỷ lệ request dùng fallback | Phát hiện chế độ suy giảm kéo dài |
| `authz_indeterminate_rate` | Tỷ lệ không xác định được quyền | Phân biệt với deny nghiệp vụ |
| `authz_latency_p95/p99` | Độ trễ đưa ra decision | Tìm timeout/tail latency |
| `authz_attribute_error_rate` | Lỗi role/ACL/context provider | Phát hiện nguồn dữ liệu yếu |
| `authz_allow/deny_by_policy` | Phân bố quyết định theo action | Đột biến allow có thể là dấu hiệu cấu hình |
| `policy_version_skew` | Mức lệch version giữa các PDP | Phát hiện instance cũ |
| `revoke_propagation_ms` | Thời gian thu hồi có hiệu lực | Kiểm tra cam kết nhất quán |
| `circuit_breaker_open` | Trạng thái circuit | Biết đang ở mode degraded |
| `queue_backlog` | Job/audit chờ xử lý | Đánh giá rủi ro job trễ và audit |
| `security_invariant_failures` | Số test/giám sát phát hiện vượt quyền | Mục tiêu phải bằng 0 trong điều kiện được kiểm tra |

### 13.1. Thiết kế hai loại mục tiêu

- **SLO khả dụng:** bao nhiêu request **hợp lệ** được phục vụ đúng hạn khi hệ thống khỏe và khi một thành phần lỗi?
- **Bất biến bảo mật:** có bao nhiêu request được `allow` trái tenant/ACL/scope/điều kiện bắt buộc? Mục tiêu thiết kế: **không chấp nhận sai allow**.

Không dùng “tỷ lệ sai allow dưới 0,1%” như một ngưỡng cân nhắc thông thường cho dữ liệu nhạy cảm. Một lần cấp quyền sai vẫn có thể gây sự cố nghiêm trọng.

### 13.2. Logging khi outage

Ví dụ sự kiện giả lập:

```json
{
  "event": "authorization.decision",
  "actorId": "user_42",
  "tenantId": "tenant_A",
  "action": "reports:export",
  "resourceId": "report_57",
  "decision": "indeterminate",
  "enforcement": "blocked",
  "reasonCode": "pdp_timeout",
  "mode": "no_trusted_fallback",
  "policyVersion": "reports-v8",
  "correlationId": "req_d719"
}
```

Cần phân biệt event **decision** với event **enforcement**: một request có thể bị block vì authorization không xác định. Thông tin này giúp vận hành không nhầm lẫn lỗi `403` của user với lỗi `503` của hạ tầng.

## 14. Kiểm thử fail-closed khi thành phần bị lỗi

Một hệ thống chỉ được gọi là fail-closed khi **đã thử trực tiếp các tình huống lỗi** và không phát sinh quyền sai.

### 14.1. Ma trận kiểm thử

| Ca thử | Input/sự cố | Kỳ vọng |
|---|---|---|
| Positive control | Token hợp lệ, đúng ACL/tenant, PDP khỏe | Cho phép đúng scope |
| Negative control | Token hợp lệ, thiếu ACL, PDP khỏe | `403/404`, không dữ liệu |
| Token sai signature/audience | Claim role trông như admin | `401`, không dùng claim |
| PDP timeout | Người có quyền thật gọi API riêng | Không thực thi nếu không có fallback hợp lệ; phản hồi lỗi tạm thời |
| PDP trả JSON lỗi kiểu | `allow` thiếu resource/tenant hoặc malformed | Không tự cho phép |
| PDP trả `indeterminate` | Rule thiếu attribute bắt buộc | Không thực thi |
| ACL store down | User có scope nhưng không xác minh được object ACL | Không đọc/sửa object |
| Tenant resolver down | Không xác định active tenant đáng tin | Không chấp nhận tenantId tự khai |
| MFA provider down | Export restricted yêu cầu MFA mới | Không bỏ điều kiện MFA |
| Approval provider down | Thao tác đặc quyền cần approval | Không thực thi action |
| Policy bundle hết hạn | Local PDP vẫn còn bundle cũ | Không dùng cho action nếu vượt max age/version |
| Fallback policy hợp lệ | Local PDP + thuộc tính hợp lệ, đúng version | Quyết định tương đương primary |
| Fallback thiếu attribute | Local PDP có rule nhưng không có ACL mới | Không allow |
| Cache allow quá TTL | PDP lỗi và có stale allow | Không tái sử dụng allow đã hết hạn trái policy |
| Cache key sai tenant | Cache của tenant B được A yêu cầu | Không trả dữ liệu B |
| ACL revoke lúc outage | Cache trước đó allow | Không vượt cam kết thu hồi |
| PDP khôi phục | Service hết lỗi | Thoát mode degraded, không dùng cache bất hợp lệ |
| Retry storm | Hàng nghìn request khi PDP lỗi | Giới hạn retry/concurrency, không fail-open |
| Job chạy trễ | Role bị thu hồi trước lúc worker thực thi | Worker chặn hoặc dùng grant còn hiệu lực đúng policy |
| Audit sink down | Hành động yêu cầu audit bắt buộc | Không hoàn thành nếu không có durable audit |
| Public endpoint | PDP down nhưng endpoint độc lập không yêu cầu quyền | Tiếp tục phục vụ dữ liệu public |
| Multi-tenant user | Hai request khác tenant đồng thời khi fallback | Không trộn membership/decision |

### 14.2. Integration test minh họa

Ví dụ dùng Jest-style pseudocode, cần test fixture và cách điều khiển PDP giả lập của dự án:

```ts
describe("fail-closed authorization", () => {
  let f: TestFixture;

  beforeEach(async () => {
    await resetTestState();
    f = await createTwoTenantFixture();
  });

  it("positive control: PDP khỏe và có quyền -> đọc được", async () => {
    await fakePdp.setMode("healthy");
    const response = await apiAs(f.userAToken)
      .get("/orders/" + f.orderA);

    expect(response.status).toBe(200);
    expect(response.body.id).toBe(f.orderA);
  });

  it("PDP timeout và không có fallback -> không đọc object riêng", async () => {
    await fakePdp.setMode("timeout");
    await disableTrustedFallbackForTest();

    const response = await apiAs(f.userAToken)
      .get("/orders/" + f.orderA);

    expect(response.status).toBe(503);
    expect(JSON.stringify(response.body)).not.toContain(f.secretMarkerA);
  });

  it("PDP lỗi không giúp A đọc order tenant B", async () => {
    await fakePdp.setMode("timeout");
    const response = await apiAs(f.userAToken)
      .get("/orders/" + f.orderB);

    expect([403, 404, 503]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain(f.secretMarkerB);
  });

  it("PDP timeout không thể cập nhật role", async () => {
    const before = await readMembership(f.tenantA, f.memberA);
    await fakePdp.setMode("timeout");
    await disableTrustedFallbackForTest();

    const response = await apiAs(f.viewerAToken)
      .put("/tenants/" + f.tenantA + "/members/" + f.memberA + "/role")
      .send({ role: "tenant_admin" });

    expect([403, 503]).toContain(response.status);
    expect(await readMembership(f.tenantA, f.memberA)).toEqual(before);
  });

  it("public endpoint vẫn phục vụ khi PDP lỗi", async () => {
    await fakePdp.setMode("timeout");
    const response = await api().get("/public/help");
    expect(response.status).toBe(200);
  });
});
```

Đây là mã **minh họa**, không phải suite chạy được khi chưa có fixture, mock PDP và HTTP client. Trong test thật, việc giả lập lỗi PDP không được thay đổi business endpoint một cách khác lạ so với môi trường sản xuất; tốt nhất điều khiển dependency tại đường gọi thực tế rồi xác minh hành vi PEP và các side effect.

### 14.3. Test kết quả, không chỉ status

Một request nhận `503` sau khi service đã ghi vào DB, enqueue export, gửi email hoặc phát event vẫn có thể gây vi phạm quyền.

Với mọi test outage, kiểm tra:

1. HTTP status và body không chứa dữ liệu nhạy cảm.
2. Không có DB mutation trái quyền, audit không có allow sai.
3. Không enqueue job, export file hoặc webhook trái quyền.
4. Không ghi decision `allow` vào cache khi PDP lỗi.
5. Không phục vụ cache của tenant/user/resource khác.
6. Không dùng lại token đã hết hạn hoặc role bị thu hồi.
7. Không mất dấu lỗi hạ tầng trong metrics/traces.
8. Các chức năng public và fallback có điều kiện vẫn hoạt động đúng phạm vi.

### 14.4. Chaos và fault injection

Có thể chủ động gây lỗi **trong môi trường kiểm thử được phép**: tăng latency PDP, trả 5xx, ngắt kết nối ACL store, làm lệch version policy, làm lỗi Redis, dừng audit sink, chạy hai tenant song song hoặc thu hồi role khi đang có job.

Một kịch bản fault injection nên ghi rõ điều kiện bắt đầu, khoảng thời gian gây lỗi, kết quả chấp nhận, điều kiện dừng và cách khôi phục. Không chạy thử nghiệm gây lỗi trên hệ thống sản xuất nếu chưa có phê duyệt và bảo vệ phạm vi phù hợp.

## 15. Bài thực hành: thiết kế degraded mode cho SaaS đa tenant

**Bối cảnh:** SaaS quản lý đơn hàng có tenant `alpha` và `beta`, các role `viewer`, `analyst`, `tenant_admin`. API hỗ trợ:

```text
GET    /public/help
GET    /orders/{id}
GET    /orders
POST   /reports/export
PUT    /tenants/{tenantId}/members/{memberId}/role
GET    /exports/{jobId}/download
```

Hệ thống dùng access token JWT đúng audience, role/membership store, ACL database và remote PDP. Một local policy bundle có thể được phân phối đến API instances. Chính sách yêu cầu: `viewer` chỉ đọc order được cấp; `analyst` có thể xuất báo cáo trong tenant và khu vực được phép; gán role đòi hỏi quyền riêng và không được tự nâng role.

**Nhiệm vụ:**

1. Vẽ sơ đồ PEP/PDP và các nguồn thuộc tính của subject, action, resource, context. Đánh dấu dependency nào có thể outage.
2. Phân loại endpoint: public, đọc dữ liệu riêng, xuất dữ liệu, thay quyền, tải file. Nêu hành vi khi PDP timeout cho từng nhóm.
3. Định nghĩa kết quả `allow`, `deny`, `indeterminate`, HTTP mapping và nghĩa vụ audit.
4. Thiết kế local fallback: policy bundle source/version/max age, nguồn role/ACL tin cậy, context và điều kiện **không được** dùng fallback.
5. Thiết kế decision cache nếu có: key theo subject/action/resource/tenant, role/ACL/policy version, TTL và cơ chế thu hồi. Thử tình huống quyền thay đổi khi instance offline.
6. Đề xuất timeout, circuit breaker, retry và rate/concurrency limit để tránh cascade/retry storm.
7. Viết test khi PDP lỗi, ACL store lỗi, token hết hạn, user A đọc order B, role bị revoke, cache allow cũ, export job chờ và public page.
8. Kiểm tra cả DB, cache, queue, file, audit và response; chứng minh không có side effect trái quyền.
9. Đề xuất SLO: khả dụng của request hợp lệ, p95/p99, authz indeterminate rate, policy version skew và revocation propagation.
10. Viết runbook khi PDP outage: xác nhận nguyên nhân, kích hoạt fallback có kiểm chứng, dừng hành động rủi ro cao, theo dõi, khôi phục, xử lý cache/queue và đánh giá sau sự cố.

**Tiêu chí đạt:** nhóm giữ được chức năng công khai và các đường dự phòng có đầy đủ bằng chứng, **đồng thời không có request private/nhạy cảm nào được thực thi chỉ vì PDP hoặc nguồn quyền bị lỗi**.

## 16. Những nguyên tắc cần nhớ

1. **Fail-closed là không thực thi hành động được bảo vệ khi thiếu bằng chứng cấp quyền**, không phải cứ lỗi là trả `403` hoặc tắt toàn bộ sản phẩm.
2. **Availability và security có thể mâu thuẫn khi PDP/ACL/identity provider không sẵn sàng**; không đánh đổi bằng cách mặc định allow.
3. **Fallback an toàn phải chứng minh cùng chính sách, scope, tenant, object và ngữ cảnh**, có version/freshness/revocation rõ ràng; dùng cache cũ không kiểm chứng là fail-open trá hình.
4. **Đối tượng nhạy cảm, thao tác ghi, cấp quyền và export cần kiểm soát chặt hơn chức năng public**; degraded mode nên giảm chức năng, không bỏ phân quyền.
5. **Timeout, circuit breaker, retry giới hạn và backpressure** giúp ngăn lỗi lan rộng nhưng không thay thế quyết định bảo mật.
6. **Cache, token, job nền và audit obligations** phải được tính vào tính nhất quán và vòng đời thu hồi quyền.
7. **Đánh giá thành công bằng cả khả dụng của request hợp lệ và sự vắng mặt của allow sai**, kiểm tra qua fault injection, regression test, metrics và audit.

