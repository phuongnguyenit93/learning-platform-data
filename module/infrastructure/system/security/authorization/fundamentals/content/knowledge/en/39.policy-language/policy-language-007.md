# Combining algorithm — kết hợp các quyết định phân quyền

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao nhiều rule và policy có thể trả về những kết quả khác nhau cho **cùng một yêu cầu truy cập**.
- Phân biệt bốn kết quả `PERMIT`, `DENY`, `NOT_APPLICABLE` và `INDETERMINATE` trước khi kết hợp.
- So sánh các thuật toán **deny-overrides**, **permit-overrides**, **first-applicable**, **only-one-applicable** và các biến thể thường gặp.
- Lựa chọn combining algorithm khi phối hợp RBAC, ABAC, quyền cấp đối tượng và tenant; xây dựng nguyên tắc mặc định từ chối ở server.
- Thiết kế kiểm thử xung đột chính sách, lỗi đánh giá, khác biệt thứ tự rule và hành vi khi chính sách thay đổi.

## 1. Vấn đề: nhiều chính sách cùng đánh giá một yêu cầu

Trong hệ thống phân quyền, một **policy** có thể gồm nhiều **rule**, còn một **policy set** có thể chứa nhiều policy hoặc policy set con. Các rule không nhất thiết trả về cùng một quyết định.

Ví dụ, nhân viên có vai trò `editor` yêu cầu chỉnh sửa báo cáo `report-42`:

| Rule | Điều kiện | Kết quả |
| --- | --- | --- |
| R1: quyền theo vai trò (RBAC) | Người dùng có role `editor` | `PERMIT` |
| R2: cô lập tenant | Báo cáo không thuộc tenant mà người dùng được phép truy cập | `DENY` |
| R3: trạng thái tài nguyên (ABAC) | Báo cáo đã khóa | `DENY` |
| R4: quyền theo chủ sở hữu | Người dùng là chủ sở hữu báo cáo | `PERMIT` hoặc `NOT_APPLICABLE` |

Nếu R1 trả `PERMIT` nhưng R2 trả `DENY`, hệ thống phải đưa ra **một kết quả cuối cùng**. Quy tắc xác định cách gộp các kết quả này gọi là **combining algorithm** (thuật toán kết hợp quyết định).

Thuật toán này là một phần của **ngữ nghĩa bảo mật**, không chỉ là chi tiết triển khai. Đổi từ `deny-overrides` sang `permit-overrides` có thể khiến yêu cầu trước đó bị từ chối nay trở thành được phép, dù không có rule nào được sửa.

### Vị trí trong luồng phân quyền

~~~mermaid
flowchart TD
    A["Request: subject, action, resource, context"] --> B["Lấy thuộc tính và chính sách hiện hành"]
    B --> C["Đánh giá target/condition của từng rule, policy"]
    C --> D["PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE"]
    D --> E["Combining algorithm"]
    E --> F["Quyết định tổng hợp và nghĩa vụ kèm theo"]
    F --> G{"PEP có cho phép?"}
    G -->|PERMIT và đủ điều kiện| H["Thực thi hành động"]
    G -->|DENY / lỗi / không áp dụng| I["Từ chối an toàn"]
~~~

**PDP** (*Policy Decision Point*) đánh giá chính sách và trả quyết định; **PEP** (*Policy Enforcement Point*) thực thi quyết định ở phía server. Frontend có thể ẩn nút theo quyền để cải thiện trải nghiệm, nhưng không được là nơi duy nhất áp dụng kết quả.

## 2. Bốn trạng thái quyết định phải phân biệt rõ

Trước khi nghiên cứu thuật toán kết hợp, cần hiểu một rule hay policy có thể tạo ra kết quả gì.

| Kết quả | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `PERMIT` | Chính sách áp dụng và cho phép hành động | Thành viên đúng tenant có `report:read` |
| `DENY` | Chính sách áp dụng và từ chối hành động | Tài nguyên thuộc tenant khác hoặc đã khóa |
| `NOT_APPLICABLE` | Chính sách không áp dụng cho yêu cầu | Rule quản lý hóa đơn gặp yêu cầu đọc hồ sơ |
| `INDETERMINATE` | Không thể đánh giá đáng tin cậy vì lỗi hoặc thiếu dữ liệu cần thiết | Không đọc được trạng thái tài khoản hoặc kết quả hàm đánh giá bị lỗi |

Điều dễ nhầm nhất là `NOT_APPLICABLE` **không đồng nghĩa** `DENY`. Một rule không liên quan có thể được bỏ qua để rule khác tiếp tục đánh giá. Ngược lại, `INDETERMINATE` là tín hiệu có vấn đề trong quá trình xác định quyền và cần được xử lý thận trọng.

Ví dụ rule “chỉ quản trị viên mới được xóa thành viên” gặp yêu cầu `report:read` thì trả `NOT_APPLICABLE`. Khi gặp yêu cầu `member:delete` nhưng không lấy được thông tin vai trò từ nguồn tin cậy, rule có thể trả `INDETERMINATE`. Không được diễn giải lỗi lấy vai trò là “người dùng chắc chắn không có role”, rồi tiếp tục cấp quyền bằng một đường khác nếu điều đó làm bỏ qua ràng buộc bảo mật.

### Target, condition và effect

Một rule có thể được mô tả bằng:

~~~text
Rule
  target: hành động = report:export
  condition: subject có role exporter
             AND tenant của subject = tenant của report
             AND MFA vừa được xác minh
  effect: PERMIT
~~~

Nếu `target` không khớp, kết quả thường là `NOT_APPLICABLE`. Nếu target khớp, condition hợp lệ và đúng, rule trả effect được khai báo. Nếu thiếu thuộc tính bắt buộc hoặc có lỗi đánh giá, kết quả có thể là `INDETERMINATE`. Ngữ nghĩa chi tiết còn phụ thuộc ngôn ngữ policy/engine đang sử dụng; không nên tự suy rằng mọi công cụ xử lý lỗi giống nhau.

**Nguyên tắc cuối cùng:** một điểm thực thi chỉ được cho phép khi nhận được quyết định `PERMIT` **hợp lệ** và thỏa mãn toàn bộ điều kiện bắt buộc. `DENY`, `NOT_APPLICABLE` và `INDETERMINATE` không được trở thành quyền truy cập mặc định.

## 3. Các combining algorithm phổ biến

### 3.1. Deny-overrides — từ chối được ưu tiên

Nếu bất kỳ rule/policy áp dụng nào trả `DENY`, kết quả kết hợp là `DENY`, kể cả khi rule khác trả `PERMIT`.

~~~text
rule A (role editor)            → PERMIT
rule B (khác tenant)            → DENY
rule C (tài nguyên chưa bị khóa) → NOT_APPLICABLE
                                 --------
deny-overrides                  → DENY
~~~

Đây là lựa chọn thường phù hợp cho bộ rule có các **ràng buộc an toàn bắt buộc**: tài khoản bị khóa, không đúng tenant, tài nguyên bị cấm chỉnh sửa, thiếu MFA cho hành động rủi ro cao hoặc xung đột separation of duties.

Tuy nhiên, `deny-overrides` chỉ bảo vệ đúng khi rule từ chối thực sự được đánh giá. Nếu đầu vào tenant bị thiếu, rule đáng lẽ trả `DENY` nhưng vô tình trả `NOT_APPLICABLE`, một `PERMIT` khác có thể lọt qua. Cần coi lỗi dữ liệu an ninh là `INDETERMINATE` và từ chối tại điểm thực thi, hoặc áp dụng kiểm tra ràng buộc độc lập ở server.

### 3.2. Permit-overrides — cho phép được ưu tiên

Nếu có ít nhất một `PERMIT`, thuật toán này có thể trả `PERMIT` dù rule khác trả `DENY`. Vì vậy nó phù hợp khi **nhiều cơ chế cấp quyền độc lập** có thể cho phép cùng một thao tác, và tất cả các ràng buộc bắt buộc đã được xử lý riêng.

~~~text
rule A (được chia sẻ trực tiếp) → PERMIT
rule B (không có role editor)   → DENY
                                 --------
permit-overrides                → PERMIT
~~~

Ví dụ: một hệ thống chấp nhận **được cấp quyền qua nhóm** *hoặc* **được chủ sở hữu chia sẻ trực tiếp**. Khi đó, các điều kiện cấp quyền có thể kết hợp theo logic “hoặc”. Nếu cách biểu diễn dùng `DENY` để nói “không có role”, cần đặc biệt cân nhắc ngữ nghĩa: thường phù hợp hơn nếu policy role trả `NOT_APPLICABLE` khi không cấp quyền, và một lớp riêng kiểm tra các trường hợp thực sự bị cấm.

**Không dùng `permit-overrides` bao trùm lên một rule `DENY` nhằm ngăn truy cập chéo tenant.** Bất kỳ `PERMIT` nào cũng có thể lấn át ràng buộc ấy, tùy ngữ nghĩa của engine.

### 3.3. First-applicable — rule áp dụng đầu tiên quyết định

Các rule/policy được duyệt theo **thứ tự xác định**. Kết quả của mục đầu tiên áp dụng sẽ là kết quả tổng hợp; các mục đứng sau không còn cơ hội thay đổi quyết định.

~~~text
Thứ tự A:
  1. DENY nếu tài khoản bị khóa
  2. PERMIT nếu role admin
  3. DENY nếu tài nguyên bị khóa

Admin đang dùng tài khoản hoạt động, sửa tài nguyên đã khóa:
  Mục 1 → NOT_APPLICABLE
  Mục 2 → PERMIT              (dừng)
  Mục 3 → không được xét
=> PERMIT, có thể sai chính sách
~~~

`first-applicable` hữu ích khi policy thực sự là **danh sách ưu tiên có chủ đích** (ví dụ ưu tiên một ngoại lệ được phê duyệt trước các quy tắc chung). Nhưng việc thay thứ tự, thêm rule phía trước, hoặc đặt rule `PERMIT` quá rộng sẽ đổi hành vi. Không dùng thuật toán này nếu toàn bộ rule `DENY` bắt buộc đều phải được xét bất kể thứ tự.

Tùy chuẩn và engine, `INDETERMINATE` ở mục đầu tiên không trả `NOT_APPLICABLE` có thể khiến cả tổ hợp trở thành `INDETERMINATE`. Vì vậy không được đơn giản “bỏ qua rule bị lỗi để tìm rule cho phép phía sau”.

### 3.4. Only-one-applicable — chỉ một policy được áp dụng

Thuật toán này phù hợp với các policy có **phạm vi loại trừ nhau**. Nếu đúng một policy áp dụng, trả quyết định của policy đó; nếu không policy nào áp dụng, trả `NOT_APPLICABLE`; nếu nhiều policy cùng áp dụng trái với thiết kế, trả trạng thái lỗi hoặc `INDETERMINATE` theo engine.

Ví dụ:

- Policy A áp dụng cho tài nguyên `invoice`.
- Policy B áp dụng cho tài nguyên `deployment`.
- Policy C áp dụng cho tài nguyên `customer-profile`.

Yêu cầu trên một loại tài nguyên phải khớp đúng một policy. Nếu một tài nguyên được gán đồng thời hai loại khiến cả A và B đều áp dụng, hệ thống cần phát hiện **cấu hình chồng lấn** thay vì tự chọn policy cấp nhiều quyền hơn.

Chú ý: cách xác định “applicable” có thể dựa trên **target của policy** chứ không chỉ kết quả cuối của từng rule. Hãy dùng đúng ngữ nghĩa của policy engine, đặc biệt khi policy có rule con trả `NOT_APPLICABLE`.

### 3.5. Một số biến thể và thuật toán mặc định

| Thuật toán | Ý tưởng | Rủi ro/cách dùng |
| --- | --- | --- |
| **Deny-overrides** | `DENY` ưu tiên hơn `PERMIT` | Hợp với ràng buộc an toàn nếu lỗi/thuộc tính thiếu được xử lý đúng |
| **Permit-overrides** | `PERMIT` ưu tiên hơn `DENY` | Chỉ nên dùng cho các nguồn cấp quyền mà không được vượt ràng buộc bắt buộc |
| **First-applicable** | Dùng kết quả mục áp dụng đầu tiên | Thứ tự rule là một phần của chính sách |
| **Only-one-applicable** | Kỳ vọng đúng một policy khớp | Phát hiện cấu hình policy chồng lấn |
| **Deny-unless-permit** | Chỉ `PERMIT` mới được phép; mọi trường hợp khác thành `DENY` | Dễ tạo mặc định từ chối; cần lưu lỗi đánh giá riêng để điều tra |
| **Permit-unless-deny** | Chỉ `DENY` mới chặn; các trường hợp khác thành `PERMIT` | Rất nguy hiểm với hành động/tài nguyên nhạy cảm khi rule không áp dụng hoặc lỗi |

Một số hệ thống có biến thể **ordered-deny-overrides**, **ordered-permit-overrides**, hoặc thuật toán tùy chỉnh. Tên gọi không đủ để khẳng định cách xử lý lỗi, thứ tự tính toán, obligations hay advice. Đọc đặc tả chính thức và kiểm thử phiên bản engine đang chạy.

## 4. Bảng so sánh kết quả

Bảng sau minh họa các kết quả cơ bản **khi không có lỗi đánh giá**. Các ô của `first-applicable` giả định thứ tự từ trái sang phải.

| Đầu vào rule/policy | Deny-overrides | Permit-overrides | First-applicable | Only-one-applicable* |
| --- | --- | --- | --- | --- |
| `PERMIT`, `DENY` | `DENY` | `PERMIT` | `PERMIT` | `INDETERMINATE` |
| `DENY`, `PERMIT` | `DENY` | `PERMIT` | `DENY` | `INDETERMINATE` |
| `PERMIT`, `NOT_APPLICABLE` | `PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` |
| `DENY`, `NOT_APPLICABLE` | `DENY` | `DENY` | `DENY` | `DENY` |
| `NOT_APPLICABLE`, `PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` |
| `NOT_APPLICABLE`, `NOT_APPLICABLE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` | `NOT_APPLICABLE` |
| `PERMIT`, `PERMIT` | `PERMIT` | `PERMIT` | `PERMIT` | `INDETERMINATE` |

*Ở cột `only-one-applicable`, bảng dùng cách hiểu đơn giản: mỗi kết quả khác `NOT_APPLICABLE` đại diện cho một policy áp dụng. Trong engine có target của policy và nhiều cấp policy set, phải kiểm thử theo định nghĩa “applicable” thật sự của engine.*

### Khi có lỗi `INDETERMINATE`

Đây là phần dễ tạo sai khác giữa các engine. Trong **XACML 3.0**, ví dụ, trạng thái `Indeterminate` còn mang thông tin về khả năng ảnh hưởng tới `Deny`, `Permit` hoặc cả hai. Thuật toán tiêu chuẩn xử lý các trạng thái này theo bảng quy tắc cụ thể; không được thay mọi dạng `Indeterminate` bằng một giá trị tùy ý trong PDP.

Một thiết kế nội bộ giản lược có thể chọn **bảo thủ**: `DENY` rõ ràng được ưu tiên; nếu không có `DENY` nhưng phát sinh lỗi đánh giá cần thiết, trả `INDETERMINATE`; chỉ trả `PERMIT` khi không có lỗi ảnh hưởng kết quả. Đây là **một lựa chọn thiết kế**, không phải bảng chân trị đầy đủ của XACML.

Dù engine trả kết quả nào, **PEP không được chuyển `INDETERMINATE` hoặc `NOT_APPLICABLE` thành `PERMIT`**. Có thể phân biệt lỗi chính sách với từ chối thông thường ở log và mã phản hồi được thiết kế phù hợp để người dùng không nhận thông tin nội bộ nhạy cảm.

## 5. Kết hợp RBAC, ABAC, ACL và tenant đúng cách

### 5.1. Tách “được cấp quyền” khỏi “đang bị cấm”

Giả sử quy tắc nghiệp vụ cho phép chỉnh sửa báo cáo khi:

1. Người dùng đang hoạt động và là thành viên của tenant chứa báo cáo.
2. Báo cáo chưa bị khóa và không có quy tắc từ chối bắt buộc.
3. Người dùng có role `editor` **hoặc** là chủ sở hữu được phép sửa.

Biểu thức logic:

~~~text
canEdit =
  accountActive
  AND sameTenant
  AND tenantMembershipActive
  AND NOT reportLocked
  AND (roleEditor OR approvedOwnerPermission)
~~~

Phần `roleEditor OR approvedOwnerPermission` là các **nguồn cấp quyền thay thế**. Các điều kiện còn lại là **ràng buộc bắt buộc**. Nếu đưa toàn bộ rule vào một tập `permit-overrides` và để rule owner trả `PERMIT`, owner có thể vượt qua điều kiện tenant hoặc khóa tài nguyên.

Cách thiết kế an toàn:

- Thực thi ràng buộc bắt buộc tại server hoặc ở policy set cấp cao với ngữ nghĩa **deny-overrides** được kiểm thử.
- Các rule cấp quyền thay thế có thể trả `PERMIT` hoặc `NOT_APPLICABLE`; đừng tùy tiện trả `DENY` chỉ vì một cách cấp quyền không khớp.
- Kết quả cuối cùng phải là `PERMIT` rõ ràng; vắng rule cấp quyền đồng nghĩa từ chối ở PEP.

### 5.2. Policy set lồng nhau

Có thể biểu diễn cấu trúc khái niệm như sau:

~~~text
PolicySet: AccessToReport
  combining: deny-overrides

  Policy: MandatoryRestrictions
    - DENY nếu tài khoản bị khóa
    - DENY nếu khác tenant hoặc không còn membership
    - DENY nếu báo cáo đã khóa và action = edit
    - DENY nếu thao tác export cần MFA nhưng chưa đủ

  PolicySet: GrantPaths
    combining: permit-overrides (hoặc OR các Permit)
    - PERMIT nếu role cho phép action
    - PERMIT nếu được chủ sở hữu chia sẻ và đúng action
~~~

`permit-overrides` ở policy set con chỉ xác định **cách nào cấp quyền**. `deny-overrides` ở cấp cha bảo đảm các ràng buộc bắt buộc không bị một đường cấp quyền khác lấn át.

Phải kiểm thử thứ tự và tính kế thừa giữa **policy set cha/con**. Nếu cấp cha cũng dùng `permit-overrides` với một policy rộng, các ràng buộc từ chối có thể không còn tác dụng. Một engine còn có thể xử lý khác giữa `rule combining` và `policy combining`.

## 6. Ví dụ TypeScript: kết hợp quyết định và thực thi

Ví dụ dưới đây minh họa một bộ đánh giá nhỏ cho API báo cáo. Mã không phụ thuộc vào một ngôn ngữ policy cụ thể; các hàm tải dữ liệu từ nguồn tin cậy được lược bỏ để tập trung vào thuật toán.

~~~ts
type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type Action = "report:read" | "report:edit" | "report:export";

type RequestFacts = {
  // Được xây từ dữ liệu đã xác thực và nguồn quyền ở server.
  factsLoaded: boolean;
  subject: {
    id: string;
    active: boolean;
    memberships: ReadonlySet<string>;
    rolesInTenant: ReadonlySet<string>;
  };
  action: Action;
  tenantId: string;
  report: {
    id: string;
    tenantId: string;
    ownerId: string;
    locked: boolean;
  };
  nowMs: number;
  mfaVerifiedAtMs?: number;
};

// Mẫu deny-overrides bảo thủ, đơn giản hóa để giảng dạy.
// Không phải triển khai bảng Indeterminate đầy đủ của XACML.
function combineDenyOverrides(results: Decision[]): Decision {
  if (results.includes("DENY")) return "DENY";
  if (results.includes("INDETERMINATE")) return "INDETERMINATE";
  if (results.includes("PERMIT")) return "PERMIT";
  return "NOT_APPLICABLE";
}

function evaluateReportAccess(facts: RequestFacts): Decision {
  if (!facts.factsLoaded) return "INDETERMINATE";

  const { subject, action, report, tenantId } = facts;
  const rules: Decision[] = [];

  // Các ràng buộc không được bỏ qua dù người dùng có role cao.
  rules.push(subject.active ? "NOT_APPLICABLE" : "DENY");
  rules.push(
    report.tenantId === tenantId && subject.memberships.has(tenantId)
      ? "NOT_APPLICABLE"
      : "DENY"
  );
  rules.push(
    action === "report:edit" && report.locked
      ? "DENY"
      : "NOT_APPLICABLE"
  );

  if (action === "report:export") {
    const mfaTime = facts.mfaVerifiedAtMs;
    const recentMfa =
      mfaTime !== undefined &&
      mfaTime <= facts.nowMs &&
      facts.nowMs - mfaTime <= 5 * 60_000;
    rules.push(recentMfa ? "NOT_APPLICABLE" : "DENY");
  }

  // Những đường cấp quyền thay thế: không có role thì NA.
  const roles = subject.rolesInTenant;
  const roleAllows =
    (action === "report:read" &&
      (roles.has("viewer") || roles.has("editor"))) ||
    (action === "report:edit" && roles.has("editor")) ||
    (action === "report:export" && roles.has("exporter"));
  rules.push(roleAllows ? "PERMIT" : "NOT_APPLICABLE");

  // Ví dụ quy tắc sở hữu chỉ cho phép đọc/sửa.
  const ownerAllows =
    report.ownerId === subject.id &&
    (action === "report:read" || action === "report:edit");
  rules.push(ownerAllows ? "PERMIT" : "NOT_APPLICABLE");

  return combineDenyOverrides(rules);
}

async function handleReportRequest(rawRequest: unknown) {
  // Hàm này bắt buộc xác thực và tải đủ fact hiện hành
  // từ server, không tin role/tenant/owner do client tự khai.
  const facts: RequestFacts = await loadTrustedAuthzFacts(rawRequest);
  const decision = evaluateReportAccess(facts);

  if (decision !== "PERMIT") {
    // Ghi log an toàn; xử lý INDETERMINATE như lỗi đánh giá
    // nhưng tuyệt đối không mở quyền truy cập.
    await auditDeniedAccess(facts, decision);
    throw new AccessDeniedError();
  }

  // Việc thực thi ở server vẫn phải bảo vệ khỏi TOCTOU khi
  // dữ liệu hoặc quyền có thể thay đổi đồng thời.
  return executeAuthorizedReportAction(facts);
}
~~~

Giả định của ví dụ: `loadTrustedAuthzFacts` trả về dữ liệu nhất quán đủ mạnh cho yêu cầu, nguồn role/membership đáng tin cậy và mọi thuộc tính bắt buộc được cung cấp. Nếu phần tải dữ liệu, kiểm tra account, policy hoặc tenant bị lỗi, handler phải trả lỗi/từ chối an toàn. Với thao tác nhạy cảm, cần đánh giá lại hoặc khóa dữ liệu phù hợp tại thời điểm thực thi để xử lý *time-of-check to time-of-use* (TOCTOU).

Ví dụ cũng chỉ dùng role `viewer`, `editor`, `exporter` và quyền owner nhằm minh họa; không thể thay thế policy thực tế về quản trị vai trò, phân quyền cấp trường, kế thừa role, chia sẻ tài nguyên hay separation of duties.

### Ví dụ kết quả thực tế

| User / tài nguyên | Action | Rule tiêu biểu | Kết quả |
| --- | --- | --- | --- |
| Viewer trong đúng tenant, report mở | `report:read` | Role `PERMIT`, guard không áp dụng | `PERMIT` |
| Editor trong đúng tenant, report đã khóa | `report:edit` | Role `PERMIT`, khóa `DENY` | `DENY` |
| Owner ở tenant khác | `report:edit` | Owner `PERMIT`, tenant `DENY` | `DENY` |
| Exporter không có MFA gần đây | `report:export` | Role `PERMIT`, MFA `DENY` | `DENY` |
| User không có role và không phải owner | `report:read` | Mọi rule cấp quyền `NOT_APPLICABLE` | `NOT_APPLICABLE` → PEP từ chối |
| Dữ liệu quyền không tải được | `report:read` | Không thể kiểm tra đầy đủ | `INDETERMINATE` → PEP từ chối |

## 7. Obligations, advice và phạm vi của quyết định

Một số ngôn ngữ policy không chỉ trả `PERMIT` hay `DENY` mà còn trả **obligations** (nghĩa vụ bắt buộc) hoặc **advice** (thông tin khuyến nghị).

Ví dụ:

~~~text
Policy A:
  PERMIT report:read
  obligation: chỉ trả các field không nhạy cảm

Policy B:
  PERMIT report:read
  obligation: ghi audit event

PEP:
  nhận PERMIT cùng obligations được engine giữ lại
  → phải ẩn field nhạy cảm và ghi audit trước/khi trả dữ liệu
~~~

**Nếu PEP không thực hiện được một obligation bắt buộc, không được coi `PERMIT` là quyền truy cập vô điều kiện.** Quy định cụ thể về obligations nào được giữ lại khi nhiều rule/policy kết hợp phụ thuộc combining algorithm và engine. Cần xác minh cả kết quả lẫn obligations, không chỉ chuỗi `PERMIT`/`DENY`.

Tương tự, một `PERMIT` cho `report:read` không tự cấp phép `report:export`. Khóa cache, đầu vào evaluator và policy target phải xét đầy đủ subject, action, resource, tenant, context và phiên bản chính sách liên quan.

## 8. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Biện pháp |
| --- | --- | --- |
| Dùng `permit-overrides` cho cả rule cấp quyền lẫn rule chặn cross-tenant | Một `PERMIT` lấn át `DENY` bắt buộc | Đặt ràng buộc an toàn ở lớp không bị vượt, hoặc dùng `deny-overrides` được kiểm thử |
| Trả `DENY` khi một nguồn cấp quyền không khớp | Chặn quyền được cấp qua nguồn khác | Dùng `NOT_APPLICABLE` cho rule không áp dụng |
| Xem `NOT_APPLICABLE` là `PERMIT` | Cho phép khi không có policy áp dụng | Default deny tại PEP |
| Bỏ qua `INDETERMINATE` và tiếp tục lấy `PERMIT` | Lỗi dữ liệu trở thành bypass | Fail closed, quan sát lỗi evaluator |
| Dùng `first-applicable` nhưng không quản lý thứ tự | Thêm/reorder rule làm thay đổi quyền | Test thứ tự và ưu tiên, review như thay đổi bảo mật |
| Áp dụng `only-one-applicable` cho policy chồng lấn | Lỗi áp dụng bất ngờ, gián đoạn | Thiết kế target loại trừ nhau hoặc chọn thuật toán khác |
| Kiểm thử từng rule nhưng không kiểm thử policy set | Xung đột ở cấp tổng hợp không được phát hiện | Test đầy đủ cây policy và combining algorithm |
| Cache kết quả không gắn policy version/tenant | Dùng lại `PERMIT` sau thay đổi chính sách/quyền | Phân vùng key và invalidation; đánh giá mới khi cần |
| Bỏ qua obligation đi kèm `PERMIT` | Trả dữ liệu không được che hoặc thiếu kiểm toán bắt buộc | Thực thi toàn bộ nghĩa vụ phù hợp ở PEP |
| Cho admin bypass mọi rule | Vượt tenant, MFA, SoD hoặc trạng thái tài nguyên | Admin vẫn chịu các ràng buộc bất biến |

## 9. Kiểm thử combining algorithm như một phần của chính sách

Các bài kiểm thử cần bao gồm **xung đột giữa rule**, thứ tự ưu tiên, thuộc tính thiếu, policy set lồng nhau và đường thực thi ở server.

### Ma trận kiểm thử tối thiểu

1. **Permit + Deny:** rule role cho phép, rule tenant từ chối. Với `deny-overrides`, kết quả bắt buộc là `DENY`.
2. **Hai đường cấp quyền:** rule role không áp dụng, rule owner cho phép. Kết quả cuối là `PERMIT` nếu các guard đều đạt.
3. **Không rule nào áp dụng:** nhận `NOT_APPLICABLE` ở PDP và bị từ chối tại PEP.
4. **Lỗi lấy thuộc tính:** nguồn tenant/role lỗi khi request đang chờ đánh giá; không được cấp quyền từ thông tin đoán hoặc cache thiếu tin cậy.
5. **Đổi thứ tự:** tráo vị trí hai rule xung đột dưới `first-applicable`; assert kết quả thay đổi đúng thiết kế, đồng thời xác minh các guard bắt buộc không nằm dưới đường cấp quyền sớm.
6. **Policy chồng lấn:** hai policy có target cùng khớp dưới `only-one-applicable`; xử lý như cấu hình không hợp lệ.
7. **MFA/SoD:** có role cho phép nhưng thiếu MFA hoặc chính người đó tạo yêu cầu cần phê duyệt; kết quả cuối phải từ chối.
8. **Cross-tenant:** cùng resource ID nhưng khác tenant; không dùng lại `PERMIT` giữa các tenant.
9. **Policy set lồng nhau:** thay combining ở cấp con và cấp cha, bảo đảm kết quả tổng hợp không bỏ qua ràng buộc bắt buộc.
10. **Obligations:** `PERMIT` có nghĩa vụ che dữ liệu/ghi kiểm toán; PEP không trả dữ liệu nhạy cảm nếu obligation bắt buộc thất bại.
11. **Thay đổi policy đang chạy:** rollback hoặc phát hành phiên bản mới; không dùng quyết định `PERMIT` cache của policy cũ trái quy tắc hiện tại.
12. **Đồng thời:** quyền bị thu hồi giữa lúc PDP kiểm tra và API cập nhật dữ liệu; dùng giao dịch hoặc cơ chế kiểm soát phù hợp.

### So sánh nhiều phiên bản policy

Một kỹ thuật hữu ích là chạy **decision diff** trên tập tình huống đại diện:

~~~text
Request: subject=u42, action=report:edit, resource=report42
Context: tenant=org-a, report.locked=true

Policy v12 (deny-overrides)    → DENY
Policy v13 (permit-overrides)  → PERMIT

DIFF: DENY → PERMIT
RISK: mở quyền chỉnh sửa báo cáo đã khóa
ACTION: chặn phát hành và xem lại combining algorithm
~~~

Khi review thay đổi policy, hãy ghi rõ **thuật toán ở mỗi cấp**, các rule có hiệu lực, kết quả mong đợi, obligations bắt buộc và lý do của những thay đổi từ `DENY` sang `PERMIT`. Chỉ số quan trọng không phải “bao nhiêu test pass”, mà là các bất biến như **không đọc dữ liệu tenant khác** và **không cấp quyền thiếu điều kiện** có được bảo vệ hay không.

## 10. Bài tập tình huống

Một ứng dụng quản lý hợp đồng đa tenant có các rule:

| Rule | Điều kiện | Kết quả khi khớp |
| --- | --- | --- |
| A | Người dùng có vai trò `contract-editor` | `PERMIT` cho `contract:update` |
| B | Hợp đồng không thuộc tenant của người dùng | `DENY` |
| C | Hợp đồng đã được ký | `DENY` |
| D | Người dùng là chủ sở hữu hợp đồng | `PERMIT` cho `contract:update` |
| E | Chỉ xem hợp đồng, không phải thao tác cập nhật | `NOT_APPLICABLE` |

Yêu cầu: user `alice` là `contract-editor` ở `org-a`, muốn sửa hợp đồng thuộc `org-b` đã ký. Rule A và D có thể trả `PERMIT` khi được mô hình hóa quá rộng; B và C trả `DENY`.

Hãy trả lời:

1. Kết quả cuối khi dùng `deny-overrides` là gì? Khi dùng `permit-overrides` là gì?
2. Với `first-applicable`, điều gì xảy ra nếu A đứng trước B và C?
3. Làm thế nào để rule về role/ownership vẫn cấp quyền hợp lệ mà không vượt qua tenant và trạng thái hợp đồng?
4. Nếu không truy vấn được tenant của hợp đồng, trạng thái nào thích hợp để báo lỗi đánh giá và PEP phải làm gì?
5. Bạn sẽ bổ sung những ca kiểm thử nào cho việc chuyển policy từ `deny-overrides` sang `permit-overrides`?

**Gợi ý đối chiếu:** với dữ liệu đã nêu, `deny-overrides` trả `DENY`; `permit-overrides` có thể trả `PERMIT` nguy hiểm; `first-applicable` có thể cấp quyền sai nếu gặp rule A trước. Cần giữ ràng buộc tenant và hợp đồng đã ký ở lớp từ chối không bị vượt, dùng `NOT_APPLICABLE` cho đường cấp quyền không khớp, coi lỗi dữ liệu bắt buộc là `INDETERMINATE` và không cấp quyền ở server.

## 11. Ghi nhớ

**Combining algorithm quyết định cách các policy tương tác với nhau.** Hai hệ thống có các rule giống hệt nhau vẫn có thể trả quyền khác nhau chỉ vì thuật toán hoặc thứ tự kết hợp khác nhau.

Với phân quyền, hãy xác định các ràng buộc **không được vượt qua** trước, sau đó mới chọn cách hợp nhất các đường cấp quyền. Phân biệt `DENY`, `NOT_APPLICABLE` và `INDETERMINATE`; thực thi default deny tại server, kiểm thử cả cây policy và quan sát tác động khi cập nhật thuật toán trong môi trường thực tế.
