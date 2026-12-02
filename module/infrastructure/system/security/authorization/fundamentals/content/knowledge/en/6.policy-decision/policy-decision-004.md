# Indeterminate trong quyết định Policy

## 1. Indeterminate nghĩa là gì?

Trong **authorization**, hệ thống phải đánh giá liệu một **chủ thể (subject)** có được thực hiện một **hành động (action)** trên một **tài nguyên (resource)** trong **ngữ cảnh (context)** cụ thể hay không. Kết quả đánh giá thường được gọi là **policy decision**.

**Indeterminate** là kết quả cho biết **bộ máy đánh giá chính sách không thể đưa ra quyết định hợp lệ** vì đã gặp lỗi hoặc thiếu dữ kiện bắt buộc. Nó không khẳng định yêu cầu được cho phép, cũng không khẳng định chính sách đã xét đầy đủ và xác định rằng yêu cầu bị cấm.

Ví dụ, người dùng An muốn tải báo cáo mật thuộc tenant của mình. Policy yêu cầu kiểm tra vai trò của An, phân loại báo cáo và trạng thái xác minh MFA. Nếu dịch vụ tải thuộc tính MFA bị lỗi, hệ thống **không biết** điều kiện MFA có thỏa hay không. Đây là tình huống có thể dẫn đến `INDETERMINATE`; hệ thống không được tự suy đoán rằng MFA hợp lệ để cho tải báo cáo.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, nắm vững `Indeterminate` giúp người học phân biệt xác thực với quyết định cấp quyền, áp dụng đúng mô hình **subject – action – resource – context**, phối hợp các chính sách RBAC/ABAC/quyền mức đối tượng và tenant, đồng thời xây cơ chế thực thi an toàn ở server, kiểm toán và kiểm thử lỗi truy cập.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `INDETERMINATE` với `PERMIT`, `DENY` và `NOT_APPLICABLE`.
2. Xác định những lỗi dữ liệu, dependency hoặc policy có thể gây ra quyết định không xác định.
3. Giải thích vì sao **PDP** có thể trả `INDETERMINATE` còn **PEP** phải **không thực thi yêu cầu** nếu không có `PERMIT` hợp lệ.
4. Thiết kế xử lý lỗi, logging, retry/cache, thông báo API và chính sách fail-closed phù hợp.
5. Viết bộ kiểm thử bảo đảm lỗi đánh giá không trở thành lỗ hổng cấp quyền ngoài ý muốn.

## 2. Bốn loại kết quả thường gặp

Trong các mô hình chính sách như **XACML**, quyết định đánh giá policy có thể gồm các loại sau:

| Decision | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **`PERMIT`** | Chính sách đã đánh giá và cho phép yêu cầu | `editor` có quyền sửa tài liệu nháp hợp lệ trong đúng tenant |
| **`DENY`** | Chính sách đã đánh giá và có căn cứ từ chối | Người dùng `viewer` yêu cầu xóa tài liệu; hoặc khớp quy tắc từ chối |
| **`NOT_APPLICABLE`** | Chính sách/quy tắc đang xét không áp dụng cho yêu cầu này | Policy dành cho `invoice:read`, nhưng yêu cầu là `report:export` |
| **`INDETERMINATE`** | Lỗi trong lúc đánh giá khiến không thể xác định kết quả hợp lệ | Thiếu thuộc tính bắt buộc, lỗi lấy membership, lỗi cú pháp policy, timeout PDP/PIP |

**`NOT_APPLICABLE` không phải `INDETERMINATE`:** nếu một rule chỉ áp dụng cho `document:read` mà request là `document:update`, không khớp rule có thể là kết quả bình thường. Nếu rule cần `resource.classification` để đánh giá nhưng dữ liệu này bắt buộc mà không thể tải được, đó là lỗi đánh giá có thể tạo `INDETERMINATE`.

**`DENY` không phải `INDETERMINATE`:** nếu đã xác minh membership không tồn tại, policy có thể **chủ động từ chối**; nếu hệ thống **không tra cứu được** membership do kho dữ liệu quyền không phản hồi, không được kết luận rằng membership không tồn tại. Cần giữ rõ khác biệt giữa **kết quả tìm kiếm hợp lệ là không có dữ liệu** và **lỗi không thể tra cứu dữ liệu**.

Trong nhiều ứng dụng tự xây, engine chỉ công khai hai kết quả `ALLOW`/`DENY`. Khi đó, vẫn nên phân biệt **lý do từ chối do policy** với **lỗi đánh giá** trong kết quả nội bộ hoặc hệ thống giám sát. Không nhất thiết phải công khai `INDETERMINATE` cho client, nhưng tuyệt đối không biến lỗi này thành `ALLOW`.

### Minh họa bằng một yêu cầu

Giả sử policy là: **chỉ `admin` còn hiệu lực trong tenant của báo cáo, có MFA hợp lệ, được xuất báo cáo `restricted`**.

| Dữ kiện có thể xác minh | Quyết định | Diễn giải |
| --- | --- | --- |
| `admin`, cùng tenant, membership active, MFA đã xác minh | `PERMIT` | Tất cả điều kiện đều đủ |
| `viewer`, cùng tenant, MFA hợp lệ | `DENY` | Vai trò không được phép |
| `admin` của `T1`, báo cáo thuộc `T2` | `DENY` | Vi phạm ranh giới tenant |
| Policy chỉ áp dụng cho `report:export`, request là `report:delete` | `NOT_APPLICABLE` đối với **policy này** | Engine phải xem các policy phù hợp khác và quyết định cuối |
| `admin`, cùng tenant, nhưng dịch vụ MFA không trả trạng thái xác minh | `INDETERMINATE` | Thiếu dữ kiện bắt buộc cho lần đánh giá |
| Membership service trả timeout | `INDETERMINATE` | Không biết membership có hợp lệ hay không |

Lưu ý: bảng mô tả kết quả của **policy đang xét**. Quyết định cuối cùng của một tập policy có thể thay đổi sau khi phối hợp nhiều rule và áp dụng mặc định từ chối; **PEP chỉ được thực thi khi quyết định cuối cùng là `PERMIT` hợp lệ**.

## 3. Vì sao xuất hiện Indeterminate?

Các nguyên nhân phổ biến nằm ở dữ liệu đầu vào, dịch vụ cung cấp thuộc tính và chính bộ máy đánh giá.

| Nhóm nguyên nhân | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Thiếu thuộc tính bắt buộc** | Policy yêu cầu `resource.tenantId` hoặc `context.mfaVerified`, nhưng giá trị không có | Xác định thuộc tính bắt buộc; sửa cách tải hoặc validate dữ liệu |
| **Lỗi PIP / dữ liệu quyền** | Dịch vụ membership/ACL timeout, bị lỗi mạng hoặc trả kết quả không hợp lệ | Không cấp quyền; ghi mã nguyên nhân, giám sát dependency, retry có giới hạn |
| **Sai kiểu hoặc dữ liệu mâu thuẫn** | `mfaVerified` thành chuỗi `"true"`, hoặc cùng một thuộc tính có định dạng không nhất quán | Kiểm tra schema và nguồn dữ liệu; không tự ép kiểu theo hướng nới quyền |
| **Policy lỗi** | Biểu thức không hợp lệ, không tải được phiên bản policy, lỗi evaluator | Chặn cấp quyền, cảnh báo, rollback hoặc sửa policy |
| **Lỗi trong thực thi policy** | Hàm đánh giá ném ngoại lệ, timeout, vượt giới hạn tài nguyên | Từ chối thực thi, phân biệt lỗi hạ tầng với từ chối nghiệp vụ |
| **Nguồn dữ liệu không đáng tin cậy** | Chưa xác minh được tenant hiện hành hoặc thuộc tính resource | Không suy luận từ giá trị client tự gửi; xử lý như yêu cầu thiếu dữ kiện tin cậy |

Không phải **mọi thuộc tính thiếu** đều bắt buộc tạo `INDETERMINATE`. Nếu policy định nghĩa thuộc tính là tùy chọn và có xử lý rõ ràng khi không có dữ liệu, engine có thể đánh giá bình thường. Trong XACML, việc thiếu một thuộc tính có bắt buộc hay không phụ thuộc các khai báo/biểu thức yêu cầu thuộc tính, ví dụ thiết lập `MustBePresent`; không nên áp một quy tắc chung cho mọi engine.

### Phân biệt ba trạng thái của dữ liệu membership

Đặc biệt với hệ thống đa tenant, ba tình huống này khác nhau về mặt bảo mật:

```text
loadMembership(userId, tenantId)

1. Tìm thấy membership active      -> có thể tiếp tục đánh giá policy
2. Tra cứu thành công, không có    -> thông tin xác định để DENY
3. Không thể tra cứu do lỗi/timeout -> INDETERMINATE
```

Nếu code gộp trường hợp 2 và 3 thành cùng một giá trị `null`, hệ thống khó kiểm toán và khó phân biệt lỗi hạ tầng với từ chối đúng chính sách. Nghiêm trọng hơn, nếu code mặc định dùng dữ liệu cache cũ khi service lỗi mà không có quy tắc giới hạn, quyền đã thu hồi có thể tiếp tục được sử dụng.

## 4. Luồng từ request đến policy decision và enforcement

Trong hệ thống có các thành phần chính sách, ta thường phân biệt:

- **PAP (Policy Administration Point):** nơi quản trị, phê duyệt và phát hành policy.
- **PIP (Policy Information Point):** cung cấp membership, vai trò, thuộc tính resource, ngữ cảnh hoặc thông tin quan hệ từ nguồn đáng tin cậy.
- **PDP (Policy Decision Point):** đánh giá yêu cầu và trả decision, có thể kèm lý do hoặc trạng thái lỗi.
- **PEP (Policy Enforcement Point):** kiểm tra quyết định tại API/service và **chỉ thực hiện hành động nếu được phép**.

```mermaid
flowchart TD
    A["Request: subject + action + resource"] --> B["PEP xác thực và xác định tenant đáng tin cậy"]
    B --> C["PIP lấy thuộc tính và chính sách cần thiết"]
    C --> D{"Tải dữ kiện thành công?"}
    D -->|Không| E["INDETERMINATE / lỗi đánh giá"]
    D -->|Có| F["PDP đánh giá policy"]
    F --> G{"Kết quả"}
    G -->|PERMIT| H["PEP thực hiện action"]
    G -->|DENY| I["PEP không thực hiện"]
    G -->|NOT_APPLICABLE| J["Kết hợp policy khác; mặc định từ chối nếu không có PERMIT"]
    G -->|INDETERMINATE| E
    E --> K["PEP không thực hiện; ghi nhận lỗi / báo vận hành"]
    H --> L["Ghi nhận quyết định và kết quả thao tác"]
    I --> L
    J --> L
    K --> L
```

Sơ đồ rút gọn để giải thích bản chất: trong triển khai thực tế, việc lấy thuộc tính có thể diễn ra nhiều lần ngay trong PDP, và `NOT_APPLICABLE` có thể được xử lý trong thuật toán phối hợp rule/policy **trước khi** PEP nhận kết quả cuối.

**Điểm cần phân biệt:** PDP có thể trả `INDETERMINATE`, còn PEP cần áp dụng nguyên tắc **không có quyết định `PERMIT` hợp lệ thì không thực thi**. Điều này đôi khi được gọi là *fail-closed* hoặc *fail-safe*. Việc không thực hiện một hành động là hành vi thực thi bảo vệ, **không có nghĩa phải đổi nhãn kết quả đánh giá từ `INDETERMINATE` thành `DENY` trong tất cả log**.

## 5. Indeterminate trong thuật toán phối hợp policy

Một yêu cầu có thể khớp nhiều quy tắc; bộ máy dùng **combining algorithm** để tạo kết quả cuối. Một lỗi ở một rule không nhất thiết có cùng tác động trong mọi chiến lược phối hợp.

| Chiến lược | Nguyên tắc tóm tắt | Điều cần lưu ý với Indeterminate |
| --- | --- | --- |
| **Deny-overrides** | Quy tắc từ chối có hiệu lực được ưu tiên | Một `DENY` chắc chắn có thể quyết định kết quả dù có rule khác lỗi; một lỗi chưa biết có thể buộc kết quả không xác định nếu thiếu căn cứ quyết định cuối |
| **Permit-overrides** | Quy tắc cho phép có hiệu lực được ưu tiên | Một `PERMIT` chắc chắn có thể đủ theo thuật toán, nhưng phải xét đúng cách engine xử lý lỗi và các nghĩa vụ đi kèm |
| **First-applicable** | Dùng kết quả của rule/policy đầu tiên áp dụng theo thứ tự | Lỗi ở rule đứng trước có thể ngăn việc xét tới rule sau; thứ tự phải được xác định rõ |
| **Only-one-applicable** | Mong đợi chỉ một policy có thể áp dụng | Trùng phạm vi hoặc lỗi kiểm tra khả năng áp dụng có thể dẫn tới kết quả không xác định |

Ví dụ: Với `deny-overrides`, một rule đã xác định chắc chắn **khác tenant → `DENY`**, nên lỗi của rule phụ kiểm tra MFA không được khiến yêu cầu trở thành `PERMIT`. Tuy nhiên, nếu chưa xác minh được tenant, engine có thể không biết rào chắn deny có áp dụng; trong trường hợp đó phải giữ trạng thái không xác định hoặc xử lý theo thuật toán cụ thể.

**Không nên tùy tiện chuyển mọi lỗi thành `DENY` ngay bên trong từng rule**, vì điều đó làm mất thông tin về khả năng áp dụng của rule và có thể thay đổi ngữ nghĩa phối hợp. Quyết định **không thực thi** thuộc trách nhiệm PEP và vẫn giữ được phân biệt nguyên nhân ở lớp đánh giá.

### Ghi chú nâng cao: các dạng Indeterminate trong XACML 3.0

Trong phép phối hợp chính sách XACML 3.0, tài liệu thuật toán còn sử dụng các biến thể nội bộ:

| Biến thể nội bộ | Hàm ý của lỗi đánh giá |
| --- | --- |
| **`Indeterminate{P}`** | Nếu không lỗi, kết quả có thể là `Permit` |
| **`Indeterminate{D}`** | Nếu không lỗi, kết quả có thể là `Deny` |
| **`Indeterminate{DP}`** | Nếu không lỗi, kết quả có thể là `Permit` hoặc `Deny` |

Các biến thể giúp thuật toán phối hợp xác định có thể kết luận chắc chắn khi một phần rule gặp lỗi hay không. Đây là **chi tiết ngữ nghĩa của engine XACML 3.0**, không phải ba mã HTTP và cũng không phải ba loại tài khoản. Trong response của mô hình quyết định XACML thông thường, loại decision vẫn là `Indeterminate`; thông tin lỗi được biểu diễn qua trạng thái/thông tin bổ sung phù hợp.

Khi dùng engine khác XACML, không được mặc định engine đó hỗ trợ các biến thể này. Cần đọc đúng hợp đồng của thư viện đang dùng và thử những trường hợp lỗi kết hợp với rule `PERMIT`/`DENY`.

## 6. Ví dụ thực hành: đọc báo cáo có điều kiện MFA

Xây dựng một policy cho action `report:read` với điều kiện:

1. Subject phải có membership còn hiệu lực trong tenant đã xác minh.
2. Resource phải tồn tại, chưa bị xóa và thuộc cùng tenant.
3. Báo cáo `normal` có thể được người thuộc role `viewer` hoặc `admin` đọc.
4. Báo cáo `restricted` chỉ được `admin` đọc nếu phiên đã MFA.
5. Policy này không xử lý action ngoài `report:read`; phần phối hợp policy khác có trách nhiệm đưa ra quyết định cuối cho action khác.

### Phân biệt dữ kiện “không có” và “không thể tải”

Trong ví dụ TypeScript, `null` có nghĩa **đã tra cứu thành công nhưng không tồn tại**, trong khi `undefined` có nghĩa **chưa có dữ kiện đáng tin cậy để đánh giá**. Đây là quy ước của ví dụ để biểu diễn các trạng thái rõ ràng; hệ thống thực tế có thể dùng kiểu `Result` hoặc lỗi định danh thay vì `undefined`.

```ts
type Role = "viewer" | "admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type Report = {
  id: string;
  tenantId: string;
  status: "active" | "deleted";
  classification: "normal" | "restricted";
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string }
  | { effect: "NOT_APPLICABLE"; reasonCode: string }
  | { effect: "INDETERMINATE"; reasonCode: string };

type PolicyInput = {
  action: string;
  activeTenantId: string;
  membership: Membership | null | undefined;
  report: Report | null | undefined;
  mfaVerified: boolean | undefined;
};

function evaluateReportReadPolicy(input: PolicyInput): Decision {
  const { action, activeTenantId, membership, report, mfaVerified } = input;

  if (action !== "report:read") {
    return { effect: "NOT_APPLICABLE", reasonCode: "action-outside-policy" };
  }

  // undefined = không có kết quả tra cứu đáng tin cậy; null = tra cứu không thấy.
  if (membership === undefined || report === undefined) {
    return { effect: "INDETERMINATE", reasonCode: "missing-required-data" };
  }
  if (membership === null) {
    return { effect: "DENY", reasonCode: "no-active-membership" };
  }
  if (
    typeof membership.active !== "boolean" ||
    (membership.role !== "viewer" && membership.role !== "admin")
  ) {
    return { effect: "INDETERMINATE", reasonCode: "invalid-membership-data" };
  }
  if (!membership.active) {
    return { effect: "DENY", reasonCode: "no-active-membership" };
  }
  if (report === null || report.status === "deleted") {
    return { effect: "DENY", reasonCode: "resource-not-readable" };
  }
  if (
    report.status !== "active" ||
    (report.classification !== "normal" && report.classification !== "restricted")
  ) {
    return { effect: "INDETERMINATE", reasonCode: "invalid-resource-data" };
  }
  if (
    membership.tenantId !== activeTenantId ||
    report.tenantId !== activeTenantId
  ) {
    return { effect: "DENY", reasonCode: "tenant-mismatch" };
  }

  if (report.classification === "normal") {
    return { effect: "PERMIT", reasonCode: "normal-report" };
  }

  // Khác quyền cho phép: viewer đã bị DENY, không cần tải MFA để biết.
  if (membership.role !== "admin") {
    return { effect: "DENY", reasonCode: "restricted-requires-admin" };
  }
  if (typeof mfaVerified !== "boolean") {
    return { effect: "INDETERMINATE", reasonCode: "mfa-status-unavailable" };
  }
  if (!mfaVerified) {
    return { effect: "DENY", reasonCode: "mfa-not-verified" };
  }
  return { effect: "PERMIT", reasonCode: "restricted-admin-with-mfa" };
}
```

Hàm này chỉ mô tả policy trong điều kiện input đã tuân thủ schema. **Kiểm tra dữ liệu ở runtime vẫn bắt buộc**: nếu nguồn dữ liệu trả `classification` lạ hoặc `mfaVerified="true"` dạng chuỗi, không được ép kiểu tùy tiện để đi nhánh cho phép. Dữ liệu không hợp lệ ở lớp PIP/adapter phải được từ chối sử dụng và chuyển thành lỗi đánh giá phù hợp.

Đặc biệt, việc trả `DENY` khi `mfaVerified === false` **khác** với việc trả `INDETERMINATE` khi không thể xác minh trạng thái MFA. Trường hợp đầu là điều kiện đã biết không đáp ứng; trường hợp sau là thiếu bằng chứng để ra quyết định.

### Phối hợp với HTTP handler và PEP

Các hàm tải session, tenant, resource và log dưới đây chỉ là **giao diện minh họa**. `loadPolicyInputs` cần truy vấn những nguồn đáng tin cậy và **ném lỗi** nếu không thể xác định membership hoặc thuộc tính bắt buộc; không biến lỗi dependency thành một đối tượng giả có `active=false`.

```ts
async function readReport(request: Request, reportId: string) {
  const session = await requireAuthenticatedSession(request);
  const activeTenantId = await resolveVerifiedTenant(session);

  let input: PolicyInput;
  try {
    const loaded = await loadPolicyInputs({
      action: "report:read",
      userId: session.userId,
      activeTenantId,
      reportId,
    });
    // Ràng buộc action và tenant từ dữ liệu phiên đã xác minh.
    input = { ...loaded, action: "report:read", activeTenantId };
  } catch (error) {
    await auditAuthzEvaluationFailure({
      subjectId: session.userId,
      action: "report:read",
      resourceId: reportId,
      tenantId: activeTenantId,
      decision: "INDETERMINATE",
      reasonCode: "attribute-provider-unavailable",
    });
    // Không có quyết định PERMIT: không đọc/trả nội dung báo cáo.
    throw new ServiceUnavailableError();
  }

  let decision: Decision;
  try {
    decision = evaluateReportReadPolicy(input);
  } catch (error) {
    decision = { effect: "INDETERMINATE", reasonCode: "evaluator-failed" };
  }

  await auditAuthorization({
    subjectId: session.userId,
    action: "report:read",
    tenantId: activeTenantId,
    resourceId: reportId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: "report-read-v1",
  });

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "PERMIT") {
    throw new ForbiddenError();
  }

  // PEP chỉ được cho đi tiếp sau quyết định PERMIT hợp lệ.
  return readAuthorizedReportView({
    reportId,
    tenantId: activeTenantId,
  });
}
```

Mẫu handler đã đơn giản hóa việc kiểm tra quyền ở thời điểm đọc dữ liệu: **`readAuthorizedReportView` phải giữ điều kiện resource/tenant đã kiểm tra**; nếu resource hoặc membership có thể thay đổi giữa lúc policy được đánh giá và lúc trả dữ liệu, cần cơ chế nhất quán phù hợp (đọc trong snapshot, kiểm tra lại, hoặc kiểm soát phiên bản). Không chỉ dựa vào ID nếu đối tượng có thể được di chuyển sang tenant khác giữa hai bước.

Trong thực tế, chọn HTTP status tùy hợp đồng API: chưa xác thực hợp lệ thường là `401`; yêu cầu đã đánh giá và bị từ chối thường là `403` (hoặc `404` nếu cần che giấu đối tượng); lỗi dependency/engine khiến không thể đánh giá có thể là `500` hoặc `503`. **Không có ánh xạ bắt buộc `INDETERMINATE → 503`** trong mọi hệ thống. Cần phân biệt lỗi tạm thời và lỗi cấu hình, không trả lý do nội bộ nhạy cảm cho client.

## 7. Fail-closed nhưng vẫn giữ đúng bản chất lỗi

**Fail-closed** trong authorization nghĩa là: nếu chưa có căn cứ cấp quyền hợp lệ, **không cho phép thực hiện hành động được bảo vệ**. Điều này áp dụng khi PDP gặp lỗi, PIP timeout, thiếu dữ liệu bắt buộc hoặc policy đang được triển khai không thể nạp.

| Tình huống | Quyết định nội bộ nên phản ánh | PEP làm gì? | Ghi nhận gì? |
| --- | --- | --- | --- |
| Subject đã được xác minh không có quyền | `DENY` | Không thực hiện | Lý do policy từ chối |
| Không có policy nào áp dụng và mặc định từ chối | `NOT_APPLICABLE` ở lớp policy; kết quả enforcement cuối là không cho phép | Không thực hiện | Rule không khớp, policy version, quyết định cuối |
| PIP không phản hồi | `INDETERMINATE` | Không thực hiện | Dependency, timeout, mã lỗi và độ trễ |
| Policy chưa tải được | `INDETERMINATE` | Không thực hiện | Policy ID/version, lỗi cấu hình/tải |
| PDP đã quyết định `PERMIT` hợp lệ | `PERMIT` | Thực hiện sau các kiểm tra cần thiết khác | Quyết định và kết quả thao tác |

Không dùng những cách xử lý như:

```ts
// SAI: lỗi kiểm tra quyền biến thành quyền truy cập.
try {
  return await authorizationService.isAllowed(request);
} catch {
  return true;
}
```

Nếu khả năng sẵn sàng của hệ thống quan trọng, hãy chủ động thiết kế **high availability, timeout, circuit breaker, retry có giới hạn**, các nguồn dữ liệu dự phòng phù hợp và cơ chế giám sát. Những biện pháp này giảm xác suất `INDETERMINATE`, nhưng không cho phép bỏ qua policy khi chúng thất bại.

### Cache và quyền đã thu hồi

Cache kết quả `PERMIT` hoặc entitlement/role có thể giảm độ trễ, nhưng làm phát sinh rủi ro **quyền đã thu hồi vẫn được dùng**. Khi dùng cache cần xác định rõ:

- Khóa cache có đủ `subject`, `action`, `resource`, `tenant`, context và phiên bản policy liên quan hay không.
- Quyết định có phụ thuộc MFA, trạng thái resource, thời điểm hoặc thuộc tính thay đổi liên tục hay không.
- TTL, cơ chế làm mất hiệu lực và mức trễ thu hồi có được chấp nhận cho loại dữ liệu này hay không.
- Khi PIP/PDP lỗi, có được phép dùng kết quả cũ theo **quy tắc dự phòng đã thiết kế và kiểm chứng** hay không; với thao tác nhạy cảm thường cần bảo thủ hơn.

**Không coi stale `PERMIT` là cách chữa mọi lỗi `INDETERMINATE`.** Đặc biệt, một decision đã cache trong tenant A không được sử dụng cho tenant B; decision dùng MFA đã xác minh không tự áp dụng cho phiên chưa MFA.

## 8. Quan sát, kiểm toán và quản trị policy

Việc bảo vệ dữ liệu chỉ là một nửa mục tiêu. Hệ thống còn cần biết **vì sao** không đánh giá được policy để khắc phục nhanh và tránh lặp lại lỗi.

Một sự kiện đánh giá có thể chứa:

```json
{
  "event": "authorization.decision",
  "subjectId": "u42",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R17",
  "tenantId": "T1",
  "decision": "INDETERMINATE",
  "reasonCode": "mfa-status-unavailable",
  "policyId": "report-read",
  "policyVersion": "v1",
  "source": "mfa-attribute-provider"
}
```

**Đây là log nội bộ, không phải phản hồi gửi cho người dùng cuối.** Chỉ ghi dữ liệu cần thiết; không ghi access token, bí mật, thông tin MFA nhạy cảm hay nội dung resource. Cần bảo vệ quyền đọc log theo tenant và vai trò vận hành.

Với metric và cảnh báo, nên phân biệt:

1. **Tỷ lệ `DENY` tăng:** có thể là người dùng thao tác thiếu quyền, policy đổi hoặc có truy cập bất thường.
2. **Tỷ lệ `INDETERMINATE` tăng:** thường là tín hiệu policy/dependency gặp lỗi, thiếu thuộc tính, schema lệch hoặc triển khai sai; cần điều tra vận hành.
3. **`NOT_APPLICABLE` bất thường:** có thể có action/resource mới chưa được gắn policy đúng; kiểm tra mặc định từ chối.
4. **Khác biệt giữa policy version:** thay đổi rule có thể khiến yêu cầu trước đây `PERMIT` thành `INDETERMINATE`, hoặc ngược lại.

Policy nên được lưu theo version và được review trước khi phát hành. Nếu policy mới đưa vào một thuộc tính bắt buộc mà PIP chưa cung cấp, hệ thống có thể đột ngột trả nhiều `INDETERMINATE`. Hãy kiểm thử tương thích schema, triển khai nguồn thuộc tính trước hoặc cùng policy với thứ tự kiểm soát, và giữ khả năng rollback. Không giải quyết lỗi bằng cách tạm bỏ điều kiện bảo mật.

## 9. Kiểm thử các trường hợp Indeterminate

Bộ kiểm thử cần kiểm tra **decision** và **hành vi thực thi thực tế**. Một test trả `INDETERMINATE` nhưng API vẫn ghi dữ liệu hoặc trả nội dung là thất bại nghiêm trọng.

| Kịch bản | Kết quả PDP/policy mong đợi | Kết quả PEP mong đợi |
| --- | --- | --- |
| `admin` cùng tenant, báo cáo `restricted`, MFA hợp lệ | `PERMIT` | Cho phép đọc theo các ràng buộc còn lại |
| `viewer` đọc báo cáo `restricted`, role xác minh được | `DENY` | Không đọc dữ liệu |
| Báo cáo thuộc tenant khác, thuộc tính tenant xác minh được | `DENY` | Không đọc dữ liệu tenant khác |
| Membership lookup trả “không tìm thấy” hợp lệ | `DENY` | Không đọc dữ liệu |
| Membership provider timeout | `INDETERMINATE` | Không đọc dữ liệu; ghi nhận lỗi dependency |
| Thiếu MFA do không truy xuất được, policy cần MFA | `INDETERMINATE` | Không đọc báo cáo mật |
| MFA xác minh được là `false` | `DENY` | Không đọc báo cáo mật |
| MFA không có nhưng đọc báo cáo `normal`, các dữ kiện khác đủ | `PERMIT` theo **policy minh họa** | Cho phép theo policy đã định nghĩa |
| Resource thuộc tính `classification` không hợp lệ | Lỗi validate hoặc `INDETERMINATE` | Không cho phép truy cập |
| Policy không tải được hoặc sai cú pháp | `INDETERMINATE` hoặc lỗi evaluation nội bộ | Không thực hiện thao tác |
| Action ngoài phạm vi policy đọc báo cáo | `NOT_APPLICABLE` cho policy này | Chỉ thực hiện nếu policy khác cấp `PERMIT` cuối cùng |
| Rule `PERMIT` và rule `DENY` cùng khớp | Theo combining algorithm đã khai báo | Không thực hiện nếu kết quả cuối không phải `PERMIT` |
| PIP trả kết quả sau timeout đã hết hiệu lực | Không dùng kết quả không được phép tái sử dụng | Không thực hiện khi chưa có quyết định hợp lệ |
| Cache chứa `PERMIT` cũ sau thu hồi quyền | Theo hợp đồng nhất quán/thu hồi thiết kế | Không cấp quyền ngoài khoảng trễ đã được chấp thuận |

Ngoài unit test cho evaluator, cần **integration test** với PIP/PDP thật hoặc adapter mô phỏng lỗi; cố tình cho timeout, trả `undefined`, trả JSON sai kiểu, ném exception và ngắt dịch vụ. Xác minh API không có side effect và không rò rỉ dữ liệu ở mọi trường hợp không có `PERMIT`.

Một bất biến có thể kiểm tra bằng property-based testing:

```text
Nếu quyết định cuối cùng KHÁC PERMIT,
thì không được thực hiện hành động bảo vệ.

Nếu thiếu bằng chứng tin cậy cho điều kiện bắt buộc,
thì không có nhánh fallback nào được tạo PERMIT.
```

Với SaaS đa tenant, cần thêm bất biến: **dù membership/PIP/MFA service lỗi, request của tenant T1 không thể đọc hoặc sửa resource chỉ thuộc T2**. Cần thử đường API thông thường, GraphQL resolver, tải file, export hàng loạt và job nền, vì các điểm thực thi khác nhau có thể xử lý lỗi không nhất quán.

## 10. Bài tập vận dụng: hệ thống quản lý hóa đơn

Một hệ thống có policy cho `invoice:approve`:

```text
PERMIT khi và chỉ khi:
  subject có membership active trong tenant hiện hành
  AND role == finance_approver
  AND invoice.tenantId == tenant hiện hành
  AND invoice.status == pending
  AND invoice.amount <= subject.approvalLimit
  AND context.mfaVerified == true
```

Hãy cho biết kết quả đánh giá phù hợp và hành vi PEP cho các yêu cầu sau:

1. Hóa đơn thuộc tenant khác, đã tra cứu thành công, nhưng role là `finance_approver`.
2. Hóa đơn cùng tenant, role đúng, `amount` lớn hơn giới hạn đã xác minh.
3. Mọi dữ kiện hợp lệ, nhưng dịch vụ cung cấp `approvalLimit` timeout.
4. `approvalLimit` trả về chuỗi không hợp lệ thay vì số.
5. Hệ thống xác minh được rằng người dùng chưa MFA.
6. Role không có membership tại tenant hiện hành, nhưng hệ thống tra cứu thành công.
7. Policy này nhận action `invoice:delete`.
8. Policy engine trả lỗi trong khi xử lý yêu cầu `invoice:approve`.

**Gợi ý đối chiếu:** (1), (2), (5), (6) là những tình huống có dữ kiện xác định để từ chối; (3), (4), (8) là trường hợp lỗi/thiếu dữ kiện có thể tạo `INDETERMINATE`; (7) là `NOT_APPLICABLE` cho policy đang xét. **Trong mọi tình huống không có `PERMIT` hợp lệ, PEP không phê duyệt hóa đơn.** Nếu nhiều rule cùng áp dụng, kết quả cuối phải theo combining algorithm của hệ thống, không tự suy diễn thứ tự.

## 11. Ghi nhớ

`INDETERMINATE` có nghĩa là **chưa thể xác định quyết định policy một cách hợp lệ vì lỗi đánh giá hoặc thiếu dữ kiện cần thiết**. Nó khác `DENY` (có căn cứ từ chối) và `NOT_APPLICABLE` (rule/policy không thuộc phạm vi yêu cầu). Trong kiến trúc authorization an toàn, PDP phải báo rõ trạng thái không xác định khi thích hợp, PEP **chỉ thực thi khi có `PERMIT` hợp lệ**, và hệ thống phải kiểm toán/giám sát nguyên nhân để sửa đúng nguồn lỗi. Phân biệt rõ bốn kết quả giúp chính sách RBAC, ABAC, quyền cấp đối tượng và ranh giới tenant giữ được tính đúng đắn ngay cả khi dependency hoặc policy gặp sự cố.
