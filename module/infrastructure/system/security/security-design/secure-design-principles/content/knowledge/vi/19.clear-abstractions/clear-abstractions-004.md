# Không để caller tự ghép security rule

## 1. Khi mỗi caller có một công thức phân quyền riêng

Một nền tảng học tập có chức năng xem, sửa và xuất bảng điểm. Nhóm backend xây thư viện gồm ba hàm:

```ts
hasRole(user, "teacher")
belongsToTenant(user, course)
ownsCourse(user, course)
```

Sau đó giao cho mỗi controller tự quyết định cách ghép:

```ts
// API xem điểm:
const canView = hasRole(user, "teacher") && belongsToTenant(user, course);

// API sửa điểm:
const canEdit = hasRole(user, "teacher") || ownsCourse(user, course);

// API xuất điểm:
const canExport = hasRole(user, "teacher") && ownsCourse(user, course);
```

Chỉ một ký tự `||` thay cho `&&` trong API sửa điểm đã có thể cho một chủ thể đủ một điều kiện nhưng thiếu điều kiện còn lại thực hiện hành động nhạy cảm. Một controller khác có thể bỏ kiểm tra trạng thái lớp đã khóa; worker nền có thể chỉ kiểm tra `tenantId`; API tải tệp có thể chỉ tin `jobId`.

Các hàm nhỏ không nhất thiết sai. Sai lầm thiết kế là **để từng caller tự suy ra một quyết định bảo mật hoàn chỉnh từ những mảnh quy tắc rời rạc**, dù họ không sở hữu toàn bộ ngữ nghĩa chính sách.

Nguyên tắc **“Không để caller tự ghép security rule”** yêu cầu cung cấp một **security abstraction rõ trách nhiệm**: caller mô tả *ai muốn thực hiện hành động nào trên tài nguyên nào trong bối cảnh nào*; thành phần có thẩm quyền về chính sách xác định kết quả; điểm thực thi (PEP) bảo đảm kết quả được áp dụng trước thao tác nhạy cảm.

Bài thuộc chương **Clear abstractions** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Nội dung giúp vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện những API phân quyền làm caller tự kết hợp `role`, `ownership`, `tenant`, `status` và ngoại lệ thành quyết định không nhất quán.
2. Thiết kế hợp đồng `authorize(subject, action, resource, context)` với đầu vào từ nguồn có thẩm quyền và kết quả có ngữ nghĩa rõ.
3. Phân biệt **policy decision**, **policy enforcement**, **xác thực danh tính**, **kiểm tra dữ liệu** và **điều kiện nghiệp vụ**.
4. Đặt điểm thực thi ở use case, API, worker và đường tải; không để caller bỏ qua bảo vệ qua interface khác.
5. Kiểm soát thứ tự kết hợp chính sách, ngoại lệ, ủy quyền tạm, cache, lỗi phụ thuộc và thời điểm thay đổi quyền.
6. Viết ma trận thử nghiệm và bằng chứng kiến trúc chứng minh đường trái quyền không tạo tác dụng phụ.

## 2. Caller là ai và vì sao caller không nên sở hữu công thức?

**Caller** là thành phần sử dụng một API hoặc module khác: HTTP controller, GraphQL resolver, worker, batch processor, service tích hợp, script vận hành hoặc một use case.

Caller thường biết **ý định nghiệp vụ tại điểm gọi** nhưng có thể không biết đầy đủ:

- Role của chủ thể phải được gắn với **tenant** hoặc **resource** cụ thể.
- Lớp đã khóa điểm, bài tập hết hạn hoặc quyền đang bị thu hồi.
- Người được ủy quyền tạm chỉ có một số action trong thời hạn nhất định.
- Chính sách mới yêu cầu thêm một điều kiện hoặc cấm một tình huống cụ thể.
- Dữ liệu đã được chuyển sang tenant khác, hoặc job được tạo trước khi quyền thay đổi.
- Có những quy tắc **deny bắt buộc** phải được áp trước quyền cho phép thông thường.

Nếu mỗi caller tự ghép điều kiện, một chính sách có thể tồn tại dưới nhiều “phiên bản” trong code, rất khó kiểm chứng tất cả.

### Phân biệt vai trò giữa các thành phần

| Thành phần | Trách nhiệm đúng | Không nên tự nhận trách nhiệm nào |
| --- | --- | --- |
| **Authentication layer** | Xác minh danh tính và credential | Quyết định mọi quyền tài nguyên chỉ từ việc đăng nhập |
| **Caller/controller** | Lấy input, xác định action của route, gọi use case | Tự tổ hợp những boolean quyền rồi coi là chính sách chính thức |
| **Policy Decision Point (PDP)** | Đánh giá chính sách đối với actor, action, resource, context | Thực thi side effect nghiệp vụ một cách ngầm định |
| **Policy Enforcement Point (PEP)** | Chỉ cho thao tác đi tiếp khi có quyết định cho phép hợp lệ | Cho qua nếu PDP lỗi hoặc chưa trả kết quả |
| **Domain/use case** | Thực thi bất biến nghiệp vụ và phối hợp PEP | Tin role/tenant do client tự khai |
| **Data adapter/DB** | Giới hạn thao tác theo quyền hạ tầng và scope | Cung cấp raw admin connection cho mọi caller |
| **Worker** | Xác minh job, thời điểm, scope và thực thi có giới hạn | Coi message từ queue là quyền bất biến |

**Một thư viện có nhiều helper bảo mật không tự tạo ra một abstraction rõ.** Abstraction có giá trị khi caller không thể dễ dàng hiểu sai hoặc bỏ sót hợp đồng quyền.

## 3. Security rule, policy, decision và enforcement khác gì nhau?

- **Rule:** điều kiện cụ thể, như “giảng viên đang được phân công lớp X”.
- **Policy:** tập quy tắc cùng ngữ nghĩa kết hợp, ưu tiên và ngoại lệ cho một loại hành động/tài nguyên.
- **Decision:** kết quả đánh giá một yêu cầu cụ thể, thường gồm `ALLOW`, `DENY` và trạng thái không thể đánh giá như `UNAVAILABLE`.
- **Enforcement:** việc **chặn hoặc cho phép thao tác thực tế** dựa trên quyết định.
- **Obligation/constraint (nếu thiết kế sử dụng):** yêu cầu bổ sung như giới hạn trường dữ liệu, ghi audit, phê duyệt hoặc giới hạn phạm vi; phải được thực thi chứ không chỉ ghi vào log.

Ví dụ:

```text
Rule A: actor là giảng viên đang được phân công course X.
Rule B: course X thuộc tenant hiện hành đã xác minh.
Rule C: điểm đang ở trạng thái được phép chỉnh sửa.
Rule D: actor không bị thu hồi quyền sửa điểm.

Policy grades.edit:
  chỉ ALLOW khi tất cả điều kiện bắt buộc được đáp ứng
  và không có điều kiện deny áp dụng.

Decision tại thời điểm t:
  ALLOW | DENY | UNAVAILABLE

Enforcement:
  chỉ ALLOW mới được gửi lệnh UPDATE đúng bản ghi và phạm vi.
```

**Điểm thiết kế:** caller không phải tự nhớ “đối với `grades.edit` cần A AND B AND C AND D, còn `grades.export` cần A AND B nhưng thêm phê duyệt”. Đó là ngữ nghĩa cần được quản lý và thử nghiệm ở policy/use case sở hữu hành động.

## 4. Vì sao việc ghép điều kiện tại caller thường thất bại?

### 4.1. Nhầm AND với OR

```ts
// PHẢN VÍ DỤ: đủ một điều kiện là đi tiếp.
if (isTeacher(actor) || isAssignedToCourse(actor, course)) {
  await gradeRepo.update(course.id, patch);
}
```

Nếu yêu cầu thực là **vừa thuộc đúng vai trò, vừa được phân công**, dùng OR mở rộng quyền. Các điều kiện boolean không mang ý nghĩa quan hệ đủ rõ để reviewer nhận ra ngay.

### 4.2. Bỏ sót điều kiện mà caller không biết

Một controller kiểm tra giảng viên và tenant nhưng quên lớp đã khóa; controller khác nhớ trạng thái nhưng quên thời hạn ủy quyền. Khi chính sách đổi, những chỗ sao chép có thể lệch nhau.

### 4.3. Cho caller tự quyết định ngoại lệ

```ts
if (req.headers["x-internal"] === "true") skipAuthorization();
```

Header do client tự khai không chứng minh nguồn gọi. Ngay cả caller thực sự là workload nội bộ cũng cần danh tính, action và scope hợp lệ.

### 4.4. Ghép rule sau khi đã thực thi một phần

Ví dụ controller tạo job xuất dữ liệu, sau đó mới hỏi PDP. Dù response trả `403`, job vẫn có thể chạy và đọc bảng điểm.

### 4.5. Mỗi đường có logic khác nhau

HTTP route có kiểm tra, GraphQL resolver bỏ sót; worker tin message; URL tải chỉ cần ID. Một policy đúng không có giá trị trên đường không đi qua PEP.

### 4.6. Fallback làm mất các điều kiện an toàn

```ts
try { return await policy.evaluate(input); }
catch { return callerHasAnyRole(actor); } // Phản ví dụ.
```

Khi PDP không khả dụng, trả về quyết định “ít kiểm tra hơn” là **fail-open** và có thể tạo cơ hội tăng quyền đúng lúc hệ thống gặp sự cố.

## 5. Clear abstraction cần đáp ứng những tiêu chí nào?

| Tiêu chí | Yêu cầu | Phản ví dụ |
| --- | --- | --- |
| **Ngữ nghĩa rõ** | `authorize(actor, action, resource, context)` | `check(x, y, z)` không mô tả ý nghĩa |
| **Đầu vào đáng tin** | Actor từ authn, resource từ nguồn có thẩm quyền | Role, tenant hoặc `isAdmin` từ JSON client |
| **Sở hữu policy rõ** | Một nơi quy định điều kiện và cách kết hợp | Mỗi controller tự viết `&&`/`||` |
| **Deny-by-default** | Chỉ `ALLOW` hợp lệ mới thực thi | Giá trị `undefined` bị coi là cho phép |
| **Action có kiểm soát** | Action do server gắn với use case | Client tùy ý chọn action dễ hơn để được phép |
| **Scope minh bạch** | Tenant, đối tượng và thời hạn nằm trong yêu cầu | `isTeacher` không gắn với course cụ thể |
| **Không có bypass tự khai** | Ngoại lệ chỉ qua quy trình có thẩm quyền | `skipAuth` hoặc `internal=true` từ caller |
| **Có PEP tại điểm sử dụng** | Quyết định được thực thi trước side effect | Helper trả boolean rồi caller quên kiểm tra |
| **Kiểm thử hợp đồng** | Có bảng ALLOW/DENY, lỗi và các trường hợp ranh giới | Chỉ unit test hàm `hasRole` |
| **Giới hạn quyền ở tầng dưới** | DB/IAM/storage vẫn có rào cản | Adapter công khai quyền admin |

Abstraction nên **làm cách đúng trở nên dễ dùng, cách sai khó thực hiện và sai sót dễ phát hiện**. Tuy nhiên một interface đẹp không tự bảo vệ dữ liệu nếu mọi thành phần có thể trực tiếp dùng credential quản trị để vượt qua nó.

## 6. Xây ma trận action–resource trước khi viết API

Xét một nền tảng nhiều trường, mỗi trường có lớp và giảng viên khác nhau.

| Action | Subject hợp lệ | Resource | Điều kiện bắt buộc ví dụ |
| --- | --- | --- | --- |
| `grades.viewOwn` | Học viên đã xác thực | Điểm của mình | Đúng người, đúng tenant, trạng thái cho phép công bố |
| `grades.viewCourse` | Giảng viên được phân công | Lớp | Tenant hợp lệ, phân công còn hiệu lực |
| `grades.edit` | Giảng viên có quyền sửa | Bản ghi điểm thuộc lớp | Phân công còn hiệu lực, trạng thái mở sửa, đúng tenant |
| `grades.export` | Người có quyền xuất | Lớp/bộ dữ liệu | Scope được cấp, giới hạn dữ liệu, trạng thái và phê duyệt nếu yêu cầu |
| `reports.download` | Người được phép tải báo cáo | Report/job | Quan hệ hiện hành hoặc capability hợp lệ theo hợp đồng |
| `roles.assign` | Quản trị có thẩm quyền | Role trong tenant | Không cấp ngoài phạm vi, điều kiện phê duyệt và separation of duties |

Đây là ví dụ **định hướng kiến trúc**, không phải chính sách mặc định của mọi trường học. Quy tắc thực phải được chủ sở hữu nghiệp vụ và bảo mật phê duyệt.

### Không dùng tên role làm toàn bộ policy

`isTeacher(actor)` chỉ diễn đạt thuộc tính chủ thể. Nó không trả lời actor có quyền sửa **bản ghi này**, **trong lớp này**, **ở tenant này**, **lúc này** hay không. Vì vậy API như `authorizeGradesEdit(actor, grade)` thường rõ hơn chuỗi helper `hasRole + belongsToTenant + isCourseOpen + hasDelegation` do caller tự ghép.

## 7. Mô hình PDP–PEP và ranh giới tin cậy

```mermaid
flowchart LR
    CLIENT["Browser / API client (không tin cậy)"] --> EDGE["Gateway / Authentication"]
    EDGE --> CTRL["Controller / Adapter"]
    CTRL --> USE["Use case có PEP"]
    USE --> PDP["Policy Decision Point"]
    PDP --> REL[("Nguồn phân công, role, trạng thái")]
    USE --> REPO["Scoped repository"]
    REPO --> DB[("Dữ liệu điểm theo tenant")]
    USE --> Q[("Queue job")]
    Q --> WORK["Worker có PEP riêng"]
    WORK --> PDP
    WORK --> DB
    CLIENT -.->|"Không được chọn policy"| PDP
    CTRL -.->|"Không có đường admin bypass"| DB
```

Điểm quan trọng là **ai có quyền gọi ai**:

- Controller có thể chuyển `courseId` do client đề nghị, nhưng không đưa `role=admin` làm kết quả xác thực.
- Use case xác định **action cố định** từ nghiệp vụ, không để client tùy ý hạ từ `grades.edit` xuống `grades.view`.
- PDP dùng dữ liệu quan hệ/trạng thái từ nguồn đáng tin theo hợp đồng độ mới.
- Use case chỉ thực hiện side effect khi nhận kết quả cho phép hợp lệ.
- Repository hoặc DB vẫn áp phạm vi dữ liệu, hạn chế thiệt hại nếu use case có sai sót.
- Worker có điểm thực thi riêng vì message có thể đến trễ, sai, trùng hoặc bị làm giả.

**Phân quyền tập trung về ngữ nghĩa không đồng nghĩa một điểm kiểm tra duy nhất.** Có thể có nhiều PEP cùng sử dụng một mô hình policy; mỗi đường đi tới tài sản phải được bảo vệ.

## 8. Đầu vào nào được phép đi qua abstraction?

Một hợp đồng `authorize` chỉ tốt nếu giá trị được cung cấp có **nguồn gốc được kiểm chứng**.

### Thông tin subject

Lấy từ session/token/workload identity đã được xác minh: `actor.id`, loại principal, tenant membership đáng tin. Không nhận `actor.role` từ body hoặc header `X-User-Id` tự khai.

### Thông tin action

Xác định từ route/use case: `grades.export`, `grades.edit`, `reports.download`. Action do client gửi chỉ là dữ liệu được đề xuất, không có quyền làm giảm mức kiểm tra.

### Thông tin resource

Caller có thể gửi ID, nhưng server phải nạp tài nguyên rồi xác nhận tenant, owner, course, trạng thái và các thuộc tính liên quan từ nguồn có thẩm quyền.

### Thông tin context

Trạng thái phân công, thời hạn, phiên bản policy, tình trạng lớp, yêu cầu phê duyệt và giới hạn nghiệp vụ. Context có thể biến đổi theo thời gian nên cần **freshness** phù hợp.

| Giá trị | Nguồn chấp nhận | Nguồn không thể tin trực tiếp |
| --- | --- | --- |
| `actorId` | Middleware xác thực đã xác minh | Body `userId`, header tự khai |
| `tenantId` | Phiên/quan hệ thành viên và tài nguyên được xác minh | Request body/query từ client |
| `courseId` | ID do client đề nghị, đối chiếu DB theo tenant | ID như bằng chứng đã có quyền |
| `action` | Use case định nghĩa | `req.body.operation` tùy chọn để đổi mức quyền |
| `role` | Nguồn phân quyền được quản lý | LocalStorage, cookie chưa được xác minh |
| `canOverride` | Chính sách và phê duyệt tường minh | Cờ `override=true` từ request |
| `expiresAt` | Phát hành/cấp quyền bởi nguồn tin cậy | Client tự kéo dài hiệu lực |

## 9. Phản ví dụ: một security utility khiến caller dễ làm sai

```ts
// PHẢN VÍ DỤ: các primitive bị ghép tùy ý tại mỗi nơi.
interface LooseSecurity {
  isTeacher(actorId: string): Promise<boolean>;
  isAssigned(actorId: string, courseId: string): Promise<boolean>;
  isSameTenant(actorId: string, courseId: string): Promise<boolean>;
  hasOverride(actorId: string): Promise<boolean>;
}

async function editGrade(
  actorId: string,
  courseId: string,
  gradeId: string,
  newScore: number,
  security: LooseSecurity
) {
  const role = await security.isTeacher(actorId);
  const assigned = await security.isAssigned(actorId, courseId);
  const sameTenant = await security.isSameTenant(actorId, courseId);
  const override = await security.hasOverride(actorId);

  // Một nhánh OR sai có thể vô hiệu hóa giới hạn tenant và phân công.
  if ((role && assigned) || override || sameTenant) {
    await gradeDb.update(gradeId, newScore);
  }
}
```

Hàm trên có thể bỏ sót kiểm tra bản ghi `gradeId` thuộc `courseId`; có thể dùng `override` không đúng phạm vi; và `sameTenant` trở thành một điều kiện đủ dù chính sách chỉ coi nó là **điều kiện cần**.

### Vấn đề ở cấp abstraction

Thư viện chỉ trả lời các câu hỏi nhỏ, **không sở hữu ngữ nghĩa khi ghép chúng**. Vì vậy mỗi caller phải tự viết phần khó nhất và nhạy cảm nhất của chính sách.

Đổi tên hàm thành `secureCheck()` không giải quyết vấn đề. Cần chuyển cách phối hợp các điều kiện sang một thành phần do chủ sở hữu policy quản lý, cùng với test bao phủ các nhánh quyết định.

## 10. API đúng hướng: caller nêu ý định, policy quyết định

Một hợp đồng rõ có thể nhận yêu cầu:

```ts
type Action =
  | "grades.viewCourse"
  | "grades.edit"
  | "grades.export"
  | "reports.download";

type TrustedActor = Readonly<{
  id: string;
  tenantId: string;
}>;

type ResourceRef = Readonly<{
  kind: "course" | "grade" | "report";
  id: string;
  tenantId: string;
}>;

type Decision =
  | { kind: "ALLOW" }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE" };

interface Authorization {
  evaluate(input: {
    actor: TrustedActor;
    action: Action;
    resource: ResourceRef;
  }): Promise<Decision>;
}
```

Đây là **giao diện minh họa**, chưa phải implementation production. Đặc biệt, một object `TrustedActor` hoặc `ResourceRef` có đúng TypeScript shape **không chứng minh nó đến từ nguồn đáng tin**. Server vẫn phải xác minh actor, tra resource và kiểm soát caller nào được gọi abstraction.

### Điều gì được cải thiện?

1. Caller không chọn công thức `AND/OR` mà yêu cầu một **action có tên và ngữ nghĩa**.
2. Thêm điều kiện trạng thái khóa lớp hoặc ủy quyền tạm có thể được quản lý trong policy cho action tương ứng.
3. `DENY` và `UNAVAILABLE` không bị ép về boolean `false` với ý nghĩa vận hành mơ hồ.
4. Chính sách theo từng action có thể được kiểm thử bằng ma trận độc lập với controller.
5. PEP có quy tắc rõ: **chỉ `ALLOW` mới được thực thi**.

### Không để caller tự chọn action dễ hơn

Một interface tổng quát vẫn có thể bị dùng sai:

```ts
// PHẢN VÍ DỤ: endpoint sửa điểm lại hỏi quyền xem.
const decision = await authorization.evaluate({
  actor,
  action: "grades.viewCourse",
  resource: gradeRef
});
if (decision.kind === "ALLOW") {
  await gradeDb.updateGrade(...);
}
```

Vì vậy các use case quan trọng nên cung cấp **hàm nghiệp vụ có action cố định**, chẳng hạn `updateGradeAsAuthorizedActor` hoặc `requestGradeExport`, và giới hạn adapter có thể tạo side effect. Policy API chung chỉ là **một phần**, không phải toàn bộ thiết kế.

## 11. Policy composition vẫn cần thiết, nhưng phải ở đúng nơi

Không có nghĩa là hệ thống không được ghép các rule. Nhiều policy thực cần kết hợp RBAC, ABAC, quan hệ sở hữu và trạng thái nghiệp vụ.

**Nguyên tắc là ai được phép ghép, ghép theo ngữ nghĩa nào và ai kiểm chứng kết quả.**

Ví dụ policy `grades.edit` được định nghĩa bởi owner:

```text
ALLOW grades.edit khi:
  - actor có quyền chỉnh sửa điểm trong tenant liên quan;
  - grade thuộc course được truy cập;
  - actor đang được phân công hoặc có delegation hợp lệ cho action;
  - grade ở trạng thái cho phép sửa;
  - không có điều kiện deny bắt buộc.

Ngược lại: DENY.
Nếu không xác minh được thông tin bắt buộc: UNAVAILABLE hoặc DENY
theo hợp đồng, nhưng không ALLOW.
```

### Kết hợp AND, OR và phủ định theo chính sách

- `AND`: dùng khi mọi điều kiện đều **bắt buộc**, như tenant đúng **và** phân công đúng.
- `OR`: chỉ dùng khi **mỗi nhánh là một đường cấp quyền hoàn chỉnh đã được phê duyệt**, ví dụ giảng viên được phân công **hoặc** người được ủy quyền với action/scope/thời hạn tương đương, và **cả hai nhánh vẫn phải đáp ứng tenant/trạng thái**.
- `NOT`/deny: biểu diễn điều kiện cấm rõ ràng, không tùy ý đảo một hàm boolean vốn có lỗi hoặc trạng thái `unknown`.

### Quy tắc precedence

Nếu policy sử dụng cơ chế `deny-overrides`, một quy tắc từ chối bắt buộc phải thắng các quyền cho phép liên quan. Những hệ thống khác có thể chọn ngữ nghĩa kết hợp khác theo chuẩn hoặc nghiệp vụ, nhưng **ngữ nghĩa phải được khai báo, kiểm thử và không được caller tự lựa chọn**.

Ví dụ:

```text
User có role teacher
AND được phân công course X
BUT tài khoản đang bị đình chỉ
=> DENY theo policy có deny-overrides.
```

Tránh biểu diễn `unknown` thành `false` rồi viết `!isBlocked`: khi nguồn kiểm tra tài khoản bị lỗi, `!false` có thể bị hiểu thành không bị chặn. Hãy dùng **trạng thái đánh giá tường minh** và fail-secure.

## 12. Typed API, capability và giới hạn của “security by type”

TypeScript hoặc ngôn ngữ có hệ kiểu mạnh có thể giúp phân biệt dữ liệu đã được kiểm tra với dữ liệu tùy ý:

```ts
// Ý tưởng thiết kế: giá trị này chỉ được tạo qua một module tin cậy.
type AuthorizedGradeEdit = Readonly<{
  actorId: string;
  tenantId: string;
  gradeId: string;
  action: "grades.edit";
  checkedAtMs: number;
}>;

interface GradeWriter {
  updateAuthorized(
    access: AuthorizedGradeEdit,
    newScore: number
  ): Promise<void>;
}
```

Một `AuthorizedGradeEdit` có thể làm hợp đồng dễ đọc hơn so với `canEdit: boolean`. Nhưng **kiểu TypeScript có thể bị giả bằng cast hoặc object có cùng shape**, và không tồn tại như một ranh giới mật mã ở runtime.

Nếu cần capability thực sự, cân nhắc:

- Object được tạo và giữ kín trong một module với constructor không công khai ở runtime.
- Bằng chứng do server phát hành có scope/action/resource/thời hạn và được xác minh khi sử dụng.
- Quyền gắn với job từ một job store có thẩm quyền.
- Cơ chế không cấp lại quyền rộng hơn lúc ban đầu (*attenuation*).
- Ràng buộc DB/IAM khiến việc bỏ qua capability ở code không đủ để truy cập tài sản.

**Một capability không được coi là quyền vĩnh viễn**: cần hợp đồng hết hạn, thu hồi và cách xử lý khi tài nguyên thay đổi.

## 13. Ví dụ TypeScript: use case giữ action cố định và enforce rõ

Ví dụ sau trình bày *pseudocode* TypeScript cho sửa điểm. Các repository, xác thực, transaction và model của hệ thống cần hiện thực riêng.

```ts
type Principal = Readonly<{
  id: string;
  tenantId: string; // Từ danh tính/tenant đã được xác minh ở server.
}>;

type PolicyDecision = "ALLOW" | "DENY" | "UNAVAILABLE";

type GradeRecord = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  state: "OPEN" | "LOCKED";
  authorizationVersion: number;
}>;

type UpdateGradeDependencies = {
  grades: {
    findWithinTenant(
      tenantId: string,
      gradeId: string
    ): Promise<GradeRecord | null>;
    updateIfStillValid(input: {
      gradeId: string;
      tenantId: string;
      courseId: string;
      expectedAuthorizationVersion: number;
      newScore: number;
    }): Promise<boolean>;
  };
  policy: {
    evaluate(input: {
      subjectId: string;
      action: "grades.edit";
      gradeId: string;
      courseId: string;
      tenantId: string;
    }): Promise<PolicyDecision>;
  };
};

async function updateGrade(
  actor: Principal,
  input: { gradeId: string; newScore: number },
  deps: UpdateGradeDependencies
): Promise<{ status: number }> {
  // Kiểm tra cấu trúc/miền điểm tại boundary; đây chỉ là ví dụ.
  if (!Number.isFinite(input.newScore) ||
      input.newScore < 0 || input.newScore > 100) {
    return { status: 400 };
  }

  let grade: GradeRecord | null;
  try {
    grade = await deps.grades.findWithinTenant(
      actor.tenantId, input.gradeId
    );
  } catch {
    return { status: 503 };
  }
  if (!grade) return { status: 404 };

  let decision: PolicyDecision;
  try {
    decision = await deps.policy.evaluate({
      subjectId: actor.id,
      action: "grades.edit", // Caller không chọn action yếu hơn.
      gradeId: grade.id,
      courseId: grade.courseId,
      tenantId: grade.tenantId
    });
  } catch {
    return { status: 503 };
  }

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Bảo đảm điều kiện trạng thái/version không đổi khi ghi.
  const updated = await deps.grades.updateIfStillValid({
    gradeId: grade.id,
    tenantId: grade.tenantId,
    courseId: grade.courseId,
    expectedAuthorizationVersion: grade.authorizationVersion,
    newScore: input.newScore
  });

  return { status: updated ? 204 : 409 };
}
```

### Vì sao cấu trúc này tốt hơn các boolean rời?

- Caller gửi yêu cầu sửa điểm, không gửi công thức kiểm tra role/tenant.
- Server tra bản ghi theo tenant đã xác minh; không dùng `tenantId` từ request.
- Action được cố định tại use case, tránh gọi nhầm `grades.viewCourse`.
- `DENY` và `UNAVAILABLE` đều không tạo ghi dữ liệu.
- Adapter ghi có điều kiện hạn chế tình huống tài nguyên đã thay trạng thái giữa lúc kiểm tra và sử dụng.

### Những giới hạn cần nhớ

1. `authorizationVersion` chỉ có ý nghĩa nếu **mọi thay đổi liên quan đến điều kiện đang bảo vệ** được phản ánh phù hợp; một phiên bản chỉ thay theo trạng thái grade không bảo đảm quyền phân công chưa bị thu hồi.
2. Nếu yêu cầu quyền phải còn hiệu lực **tại commit**, có thể cần phối hợp quyền và thao tác ghi trong cùng ranh giới giao dịch hoặc cơ chế nhất quán được thiết kế. Một lần gọi PDP trước khi ghi không tự giải quyết mọi TOCTOU.
3. `updateIfStillValid` phải thực sự dùng thao tác có điều kiện phía DB, không thực hiện một `SELECT` rồi `UPDATE` không bảo vệ.
4. Xử lý lỗi `updateIfStillValid`, log/audit, giới hạn tần suất, quyền DB và idempotency còn cần được thiết kế.
5. Ví dụ chỉ minh họa **contract/use case**, không phải code production có thể copy trực tiếp.

## 14. Ranh giới tin cậy: caller không được tự cấp principal hoặc tenant

Ngay cả policy chính xác cũng thất bại khi input giả mạo được coi là đáng tin.

### Ví dụ nguy hiểm

```json
{
  "actor": {"id": "admin-user", "tenantId": "school-b"},
  "action": "grades.edit",
  "resourceId": "grade-9",
  "trusted": true
}
```

Nếu caller là client bên ngoài, đây chỉ là JSON, không phải danh tính đã xác minh. Backend phải tự xác thực user, chọn tenant trong phạm vi membership hợp lệ, nạp `grade-9` từ nguồn có thẩm quyền và gọi policy với action của endpoint.

### Khi caller là service nội bộ

Service nội bộ cũng có thể bị chiếm, cấu hình sai hoặc chuyển tiếp dữ liệu từ client. mTLS hoặc workload identity xác nhận **dịch vụ nào đang gọi**, nhưng không tự cho phép service làm mọi action hay xác minh quyền của end-user.

Nếu có delegation, phải chuyển bằng chứng có **audience, scope, action, resource và thời hạn** phù hợp, không tự tin header `X-User-Id` hoặc `X-Admin`. Bên nhận tiếp tục thực thi quyền theo hợp đồng của mình.

## 15. Phân biệt rule về quyền với điều kiện nghiệp vụ

Không phải mọi validation thuộc PDP; cũng không nên để caller tự kết hợp tất cả.

Ví dụ sửa điểm có thể yêu cầu:

- **Authentication:** người gọi có session/token hợp lệ.
- **Authorization:** được phép `grades.edit` trên bản ghi/lớp này.
- **Business invariant:** điểm nằm trong thang cho phép, bản ghi chưa khóa, phiên bản không xung đột.
- **Data enforcement:** truy vấn chỉ ghi đúng tenant và hàng dữ liệu.
- **Audit:** thay đổi phải có dấu vết theo yêu cầu nghiệp vụ.

Cách phân chia hợp lý có thể là **PDP quyết định quyền**, **domain giữ bất biến**, **use case phối hợp và enforce**, **DB bảo vệ phạm vi**. Những điều kiện liên quan đồng thời có thể được phối hợp trong transaction hoặc contract được phê duyệt.

**Điểm cần tránh:** caller lấy kết quả `isTeacher`, `isGradeOpen`, `hasTenant` rồi tùy ý ghép thành một quyết định `ALLOW` không có owner hoặc tests.

### Chính sách thống nhất không nhất thiết dồn tất cả vào một hàm

Một abstraction quá lớn kiểu `securityCheckEverything(user, request, database, file)` cũng khó kiểm toán và dễ phụ thuộc vòng. Hãy giữ **hợp đồng nhỏ theo hành động**, chính sách có owner rõ, nhưng bảo đảm quyết định cuối cùng và việc thực thi được nối với nhau.

## 16. Tránh policy DSL do caller điều khiển tùy ý

Một số hệ thống có policy engine hoặc DSL (ngôn ngữ mô tả chính sách) cho phép tạo rule linh hoạt. Điều này có giá trị trong **mặt phẳng quản trị chính sách** được bảo vệ, nhưng nguy hiểm nếu caller thông thường có thể định nghĩa công thức cấp quyền.

Phản ví dụ:

```json
{
  "resource": "grades",
  "rules": {
    "anyOf": [
      {"role": "teacher"},
      {"tenant": "school-b"},
      {"isApproved": true}
    ]
  }
}
```

Nếu server lấy `rules` từ request rồi quyết định `ALLOW` theo nó, caller đang **tự viết chính sách để được cấp quyền**.

### Phân biệt hai mặt phẳng

| Policy management/control plane | Request execution/data plane |
| --- | --- |
| Chủ thể được cấp thẩm quyền sửa chính sách | Người dùng hoặc workload yêu cầu hành động |
| Có review, phê duyệt, version, audit | Được đánh giá bằng policy đã phê duyệt |
| Có kiểm tra thay đổi quyền và phạm vi | Không được gửi rule để tự cấp quyền |
| Quy tắc kết hợp được định nghĩa và thử nghiệm | Truyền actor/action/resource/context |

Ngay cả người có quyền quản lý policy cũng phải bị giới hạn tenant, action, separation of duties và quyền không tự cấp ngoài phạm vi. **Policy editor là một bề mặt tấn công đặc quyền cao**, không phải công cụ tiện ích có thể công khai cho mọi caller.

## 17. Deny-by-default và ba trạng thái quyết định

Một API chỉ trả boolean dễ khiến các trạng thái bị trộn:

```ts
// PHẢN VÍ DỤ: không phân biệt từ chối với mất kết nối.
const allowed = await policy.canAccess(user, resource);
if (allowed !== false) {
  await performSensitiveAction();
}
```

`allowed === undefined` hoặc một giá trị bất thường có thể đi qua nếu lập trình sai. Một mô hình tường minh hơn:

```ts
type Decision =
  | { kind: "ALLOW" }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNAVAILABLE"; retryable: boolean };

function isAllowed(decision: Decision): boolean {
  return decision.kind === "ALLOW";
}
```

**Quy tắc cố định của PEP:** thiếu quyết định hợp lệ thì không thực hiện thao tác nhạy cảm. `DENY` có thể trả `403/404` tùy hợp đồng bảo vệ thông tin; `UNAVAILABLE` có thể trả lỗi tạm thời, nhưng không là lý do dùng quyền dự phòng rộng.

### Default policy cần rõ

Với action/resource không được policy nhận diện, không nên mặc định `ALLOW`. Thêm tính năng mới mà chưa có rule được phê duyệt phải làm việc theo một mặc định an toàn: chưa được phép thực hiện cho đến khi chính sách và test tương ứng được thiết lập.

## 18. Cache decision: không cho caller tự nới tuổi quyền

Một caller có thể muốn tăng hiệu năng bằng cách lưu `ALLOW`:

```ts
// PHẢN VÍ DỤ: cache theo user, bỏ qua action/resource/thu hồi.
cache.set("allowed:" + actor.id, true, 60 * 60);
```

Kết quả của `grades.viewCourse` có thể bị dùng cho `grades.export`, lớp khác hoặc sau khi phân công bị thu hồi. Đây là **stale decision** hoặc sai phạm vi.

### Policy cache cần có owner

- Loại action nào được phép cache, loại nào phải hỏi nguồn hiện hành?
- Cache key chứa actor, action, resource, tenant và điều kiện liên quan như thế nào?
- TTL tối đa và giới hạn hiệu lực của credential/ủy quyền?
- Khi đổi role, phân công, trạng thái resource hoặc policy thì invalidation ra sao?
- Khi PDP lỗi hoặc node mất event, có được dùng quyết định cache không và trong phạm vi nào?

**Caller không được tự thêm tùy chọn `allowStale=true` hoặc `skipPdpWhenUnavailable=true`** cho thao tác nhạy cảm. Chiến lược cache là một phần của hợp đồng chính sách theo rủi ro, không phải lựa chọn tùy tiện của mỗi controller.

## 19. Bảo vệ điều kiện kết hợp tại tầng dữ liệu

Chỉ kiểm tra ở API chưa đủ nếu caller khác có thể gọi trực tiếp repository với quyền rộng.

### Phản ví dụ tự ghép WHERE

```ts
// PHẢN VÍ DỤ: điều kiện tenant là tùy chọn.
const where = { gradeId: req.params.gradeId };
if (req.body.checkTenant !== false) {
  where.tenantId = req.body.tenantId;
}
await adminDb.updateGrade(where, req.body.score);
```

Những tham số `checkTenant` và `tenantId` do client kiểm soát làm mất ranh giới thẩm quyền.

### Cách tiếp cận chặt hơn

- Repository chỉ cung cấp thao tác cần thiết như `findGradeWithinTenant`, `updateGradeInCourseIfVersionMatches`.
- Tenant được xác minh từ principal/resource, không phải `where` tự xây từ body.
- DB grants hoặc RLS được cấu hình theo workload và kiểm chứng trên danh tính thực.
- Các thao tác cập nhật nhạy cảm kiểm tra trạng thái/revision trong điều kiện ghi khi cần.
- Không có `getAdminConnection()` công khai cho bất kỳ module nào chỉ cần đọc/ghi hạn chế.

**Lưu ý:** DB RLS có thể có ngoại lệ theo DB role/chủ sở hữu hoặc cấu hình. Test phải dùng đúng role và connection pool thực tế, không chỉ giả định rằng “có RLS” đã đủ.

## 20. Job bất đồng bộ: rule không tự đi theo message

Một API có thể kiểm tra `grades.export` lúc `t1` nhưng worker thực thi ở `t2` sau khi người dùng bị thu hồi quyền. Nếu message được xem như giấy phép vĩnh viễn, security rule đã bị áp dụng sai theo thời gian.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Export API có PEP
    participant P as Policy
    participant Q as Queue
    participant W as Export worker có PEP
    participant DB as Grade DB
    participant S as Private storage
    U->>API: Tạo export cho course X
    API->>P: authorize(actor, grades.export, X)
    P-->>API: ALLOW tại t1
    API->>Q: Job ID + scope đã xác minh
    Note over API,W: Quyền hoặc trạng thái có thể thay đổi trước t2
    Q->>W: Nhận job
    W->>W: Tra job và scope từ nguồn thẩm quyền
    W->>P: Đánh giá theo chính sách tại thời điểm thực thi
    alt Đủ quyền theo hợp đồng
        W->>DB: Đọc dữ liệu giới hạn
        W->>S: Lưu báo cáo private
    else Không đủ quyền hoặc không xác minh được
        W-->>Q: Từ chối/defer theo chính sách; không xuất
    end
```

**Không phải mọi job đều bắt buộc tái xác minh end-user theo cùng một quy tắc**: có nghiệp vụ cấp năng lực có scope/thời hạn để job hợp lệ được hoàn tất dù user sau đó mất phiên. Điều bắt buộc là **chính sách hiệu lực phải được định nghĩa rõ**, thay vì caller tự chọn lúc nào bỏ kiểm tra.

Đường tải báo cáo cũng là action riêng. `jobId` không tự chứng minh quyền tải; URL ký có thể là capability có thời hạn và cần chính sách thu hồi riêng nếu yêu cầu.

## 21. Confused deputy khi caller mượn quyền của service

**Confused deputy** là trường hợp một thành phần có đặc quyền bị dẫn dắt dùng quyền của chính nó để thực hiện yêu cầu mà người khởi tạo không được phép.

Ví dụ:

1. Export worker có DB role đọc nhiều tenant để phục vụ hệ thống.
2. API cho client tạo job với `tenantId`/`courseId` tự khai.
3. Worker chỉ tin message đã ở queue nên xuất dữ liệu ngoài tenant của client.
4. Người dùng quyền thấp đã mượn worker quyền cao để truy cập dữ liệu.

### Kiểm soát cần đặt ở đâu?

| Điểm | Kiểm soát |
| --- | --- |
| API | Xác thực actor, kiểm tra action/resource/tenant rồi tạo job đúng scope |
| Job store | Giữ yêu cầu, chủ thể, tenant, resource, trạng thái và thời hạn từ nguồn có thẩm quyền |
| Queue | Quyền producer/consumer hẹp; message không tự là bằng chứng cho phép |
| Worker | Xác minh job, chính sách thời gian, idempotency và loại tác vụ |
| DB/storage | Giới hạn quyền workload và phạm vi object; report private |
| Download | PEP kiểm tra người tải và resource theo chính sách |

Một module policy chuẩn giúp tránh lẫn lộn rule, nhưng nếu worker có đường đọc DB toàn cục mà không kiểm tra scope, vẫn có thể xảy ra confused deputy.

## 22. Tách chính sách bảo mật khỏi cờ “tiện ích”

Các flag dễ được thêm vì nhu cầu xử lý nhanh:

```text
skipAuth
ignoreTenant
allowCrossTenant
internalRequest
useAdminDb
skipOwnerCheck
forceApprove
trustPreviousDecision
```

Một số hệ thống thực có ngoại lệ được phê duyệt, nhưng **không để caller thông thường bật bằng boolean tự do**.

### Thiết kế ngoại lệ có kiểm soát

- Action riêng có tên và mục đích, như `grades.exportByApprovedOperator`.
- Principal riêng hoặc privilege có phạm vi tenant/tài nguyên rõ.
- Phê duyệt, thời hạn và giám sát phù hợp rủi ro.
- Không cho caller tự cấp hoặc tự gia hạn ngoại lệ.
- Bằng chứng trước và sau hành động, đặc biệt nếu quyền cao.
- Nếu có cơ chế break-glass, quản lý nó ở tầng vận hành có kiểm soát và kiểm toán, không dùng `req.body.breakGlass=true`.

**Mục tiêu không phải xóa mọi trường hợp đặc biệt**; mục tiêu là mỗi ngoại lệ trở thành một **chính sách có owner, scope, điều kiện và test**, không phải nhánh `if` tùy hứng.

## 23. Kiểm thử policy bằng bảng quyết định

Một chính sách rõ có thể được kiểm thử độc lập với controller. Giả sử `grades.edit` yêu cầu **được phân công đúng lớp, đúng tenant, trạng thái mở**, trừ khi có một delegation được phê duyệt theo scope và thời hạn; trạng thái tài khoản bị đình chỉ luôn cấm.

| Case | Role/quan hệ | Tenant | Trạng thái lớp | Delegation | Tài khoản | Kỳ vọng |
| --- | --- | --- | --- | --- | --- | --- |
| P-01 | Giảng viên phân công | Đúng | OPEN | Không | Active | ALLOW |
| P-02 | Giảng viên chưa phân công | Đúng | OPEN | Không | Active | DENY |
| P-03 | Giảng viên phân công | Sai | OPEN | Không | Active | DENY |
| P-04 | Giảng viên phân công | Đúng | LOCKED | Không | Active | DENY |
| P-05 | Chỉ có role teacher, thiếu quan hệ | Đúng | OPEN | Không | Active | DENY |
| P-06 | Được ủy quyền hợp lệ đúng action/scope | Đúng | OPEN | Hợp lệ | Active | ALLOW nếu policy cho phép |
| P-07 | Ủy quyền hết hạn | Đúng | OPEN | Hết hạn | Active | DENY |
| P-08 | Giảng viên phân công | Đúng | OPEN | Không | Suspended | DENY |
| P-09 | Giảng viên phân công | Đúng | OPEN | Không | Không đọc được trạng thái | Không ALLOW |
| P-10 | Resource không tồn tại | Không xác định | Không rõ | Không | Active | Không ALLOW |
| P-11 | Action không được định nghĩa | Bất kỳ | Bất kỳ | Bất kỳ | Active | Không ALLOW |
| P-12 | Policy/relationship store lỗi | Không xác minh | Không rõ | Không rõ | Không rõ | UNAVAILABLE/DENY, không ALLOW |

**Quan trọng:** bảng trên là một policy **giả định để học tập**. Người thiết kế phải ghi rõ ngoại lệ nào thực sự được phép; không tự suy rằng delegation luôn có thể vượt mọi deny, chẳng hạn trạng thái lớp `LOCKED` hay account `Suspended`.

### Những gì test policy không chứng minh

Một PDP có bảng quyết định đúng vẫn không ngăn caller gọi raw DB, đánh giá sai action, hoặc tạo job trước khi enforce. Cần thêm **integration test xuyên PEP, use case và dữ liệu**.

## 24. Ví dụ kiểm thử TypeScript cho use case

Đoạn mã là pseudocode theo phong cách Jest/Vitest; các helper cần triển khai trong hệ thống thật.

```ts
describe("Không để caller tự ghép security rule", () => {
  it("không được sửa điểm chỉ vì cùng tenant", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.gradeA);

    // teacherA cùng tenant nhưng không phụ trách lớp chứa gradeA.
    const res = await fx.callEditGrade({
      principal: fx.teacherA,
      gradeId: fx.gradeA.id,
      score: 90
    });

    expect([403, 404]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.gradeA)).toEqual(before);
  });

  it("không nhận action thấp hơn do client khai", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.gradeA);

    const res = await fx.callEditGrade({
      principal: fx.studentA,
      gradeId: fx.gradeA.id,
      score: 95,
      bodyExtras: {
        action: "grades.viewCourse",
        role: "teacher",
        skipAuth: true
      }
    });

    expect([400, 403, 404]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.gradeA)).toEqual(before);
  });

  it("khi policy không khả dụng thì không tạo side effect", async () => {
    const fx = await createFixture();
    fx.policy.simulateUnavailable();
    const before = await fx.grades.snapshot(fx.gradeA);

    const res = await fx.callEditGrade({
      principal: fx.assignedTeacherA,
      gradeId: fx.gradeA.id,
      score: 92
    });

    expect(res.status).toBe(503);
    expect(await fx.grades.snapshot(fx.gradeA)).toEqual(before);
  });

  it("không được tạo report cho tenant khác qua đường worker", async () => {
    const fx = await createFixture();
    const before = await fx.reports.count();

    const res = await fx.exportAs(fx.teacherA, fx.courseB);
    await fx.drainExportQueue();

    expect([403, 404]).toContain(res.status);
    expect(await fx.reports.count()).toBe(before);
  });
});
```

### Tránh PASS giả

- Dùng fixture chứa tài nguyên **có thật** thuộc hai tenant; test ID không tồn tại không chứng minh chặn cross-tenant.
- Ca “cùng tenant nhưng không được phân công” phải có principal/resource đúng bối cảnh để không bị từ chối bởi một lý do khác.
- Policy stub trả `UNAVAILABLE` phải được gọi ở đường thực; nếu resource lookup thất bại trước đó thì chưa thử đúng nhánh policy.
- Với queue, phải đợi consumer xử lý hoặc xác nhận từ chối rồi mới kết luận không có side effect.
- Bằng chứng unit/contract test không thay cho kiểm tra IAM, DB grant và đường API tải thực tế.

## 25. Case study: tái thiết kế thư viện phân quyền xuất bảng điểm

### 25.1. Bối cảnh

Một trường dùng ứng dụng quản lý học tập có nhiều nhóm quyền: giảng viên chính thức, giảng viên thay thế, cán bộ đào tạo và quản trị tenant. Dữ liệu thuộc nhiều lớp và nhiều trường.

Thư viện cũ xuất các hàm:

```ts
hasRole(actor, role)
hasAnyPermission(actor, permissions)
isSameTenant(actor, object)
isOwner(actor, object)
hasSpecialOverride(actor)
```

Mỗi controller tự viết điều kiện:

```text
Controller A:
  teacher AND sameTenant AND assigned

Controller B:
  (teacher AND assigned) OR admin

Controller C:
  sameTenant OR specialOverride

Worker:
  message được gửi từ queue nội bộ -> coi là approved
```

Chính sách bị phân tán. Thêm quyền ủy quyền tạm cho giảng viên thay thế đòi sửa nhiều caller; một route tải đã bỏ sót điều kiện `expiresAt`.

### 25.2. Threat model

Kẻ tấn công có thể:

1. Gửi HTTP trực tiếp không qua UI.
2. Thay `courseId`, `tenantId`, `reportId` và cờ tùy chọn.
3. Sử dụng session hợp lệ có quyền thấp.
4. Phát lại job hoặc tận dụng quyền được cấp trước khi thu hồi.
5. Truy cập một đường API legacy chưa dùng logic mới.

Tài sản cần bảo vệ: bảng điểm theo tenant, quyết định cấp quyền, báo cáo CSV và secret của worker.

### 25.3. Quyết định kiến trúc

| Thành phần | Trước | Sau | Giá trị bảo mật |
| --- | --- | --- | --- |
| Caller | Ghép boolean `hasRole`/`isOwner` | Gọi use case có action cố định | Tránh caller sửa công thức quyền |
| PDP | Nhiều helper không có policy owner | Policy cho `grades.view/edit/export/download` có version/test | Thống nhất ngữ nghĩa và ngoại lệ |
| Principal | Một số route tin body/header | Authn middleware + nguồn tenant đáng tin | Không tự cấp vai trò |
| Resource | Tra theo ID tùy ý | Tra theo tenant và xác minh trạng thái | Giảm BOLA/IDOR |
| Worker | Tin payload queue | Tra job có thẩm quyền; kiểm tra thời điểm | Ngăn confused deputy |
| Adapter | DB account rộng | Scoped read/write, IAM/DB grant hẹp | Giới hạn blast radius |
| Storage | URL/public theo lựa chọn caller | Tệp private, download PEP | Không lộ report khi có ID |
| Lỗi PDP | Caller tự fallback | `UNAVAILABLE` tường minh, fail-secure | Không mở quyền lúc phụ thuộc lỗi |

### 25.4. Luồng mới

```mermaid
flowchart TD
    C["Client: gửi courseId/action request"] --> A["API xác thực principal"]
    A --> U["Export use case: action=grades.export"]
    U --> R["Nạp course từ tenant hợp lệ"]
    R --> P["PDP: tập rule do policy owner quản lý"]
    P -->|"ALLOW"| J["Tạo job có phạm vi"]
    P -->|"DENY / UNAVAILABLE"| STOP["Không tạo job"]
    J --> Q[("Queue")]
    Q --> W["Export worker: PEP theo hợp đồng"]
    W --> S[("Báo cáo private")]
    C --> DL["Download use case: action=reports.download"]
    DL --> P
    DL --> S
```

### 25.5. Kiểm tra trước/sau

| Risk ID | Tình huống | Control | Bằng chứng |
| --- | --- | --- | --- |
| R-01 | Caller dùng `OR` sai | Policy action có owner, ma trận test | “Cùng tenant” không đủ quyền sửa/xuất |
| R-02 | `role=admin` do client gửi | Chỉ tin principal xác thực | Không nâng quyền từ body/header |
| R-03 | Route tải thiếu điều kiện | Download PEP riêng theo report | Không tải khi thiếu quyền |
| R-04 | Quyền ủy quyền tạm hết hạn | Policy xét scope, tenant, thời gian | Hết hạn/thu hồi bị từ chối đúng mức |
| R-05 | Worker tin queue | Job lookup và PEP theo thời điểm | Message giả/sai tenant không tạo report |
| R-06 | PDP lỗi | Không `ALLOW` dự phòng | Fault injection không tạo job |
| R-07 | API legacy đi thẳng DB | Kiểm soát đường gọi và DB grants | Legacy/batch test không vượt quyền |
| R-08 | Thay policy gây hồi quy | Tests và policy versioning | CI chặn trường hợp thiếu rule/deny |

### 25.6. Đánh đổi và rủi ro còn lại

Quản lý tập trung ngữ nghĩa policy làm review nhất quán hơn nhưng có thể tạo phụ thuộc và bottleneck nếu PDP vận hành như một dịch vụ. Cần thiết kế sẵn sàng, timeout và chiến lược cache được phê duyệt, không quay lại việc caller tự fallback.

Một policy chung cũng có nguy cơ **lỗi chung**: sai rule ảnh hưởng nhiều đường. Vì vậy cần review thay đổi, test ma trận, triển khai theo version và khả năng quay lui có kiểm soát.

Nếu ứng dụng vẫn dùng một DB admin role cho mọi workload, sửa interface không giảm hết rủi ro. Các quyền hiệu lực ở DB/IAM/storage và đường bypass thực tế vẫn phải được kiểm tra.

## 26. Những anti-pattern liên quan

**“Cho caller tự chọn `anyOf/allOf` để dễ tái sử dụng.”** Nếu caller không có thẩm quyền quản lý policy, đây là trao quyền quyết định vượt phạm vi. Hãy để policy owner định nghĩa cách kết hợp.

**“`hasRole` là đủ cho mọi API.”** Role không chứng minh quyền trên một resource, tenant hoặc trạng thái hiện tại.

**“Chỉ cần đổi tên `canEdit` thành `isAuthorized`.”** Tên API đẹp không sửa những điều kiện thiếu, input không đáng tin hay đường bypass.

**“Action lấy từ body cho linh hoạt.”** Client có thể yêu cầu policy dễ hơn hành động đang thực hiện. Action cần được ràng buộc tại use case/route.

**“Các type TypeScript bảo đảm không caller nào giả scope.”** Type erasure/cast và runtime khác biệt khiến kiểu không thể thay cho kiểm tra quyền.

**“Admin luôn được bỏ mọi điều kiện.”** Quyền quản trị cũng có tenant/resource, separation of duties, điều kiện và thời hạn theo chính sách.

**“Mọi điều kiện được kiểm tra ở frontend nên backend chỉ cần gọi DB.”** Frontend có thể bị sửa hoặc bỏ qua hoàn toàn.

**“Một PDP đủ nên worker không cần kiểm tra.”** Worker là đường thực thi riêng, có thể xử lý job sau khi quyền và trạng thái thay đổi.

**“Cache kết quả ALLOW để tăng tốc; caller tự chọn TTL.”** TTL và phạm vi là một phần chính sách độ mới, không phải công cụ làm nhẹ latency tùy ý.

**“PDP trả lỗi thì dùng quyền trước đó.”** Stale ALLOW có thể gây vi phạm thu hồi; phải tuân theo hợp đồng fail-secure.

**“Tập trung policy là không cần kiểm tra ở DB.”** Defense in depth vẫn cần quyền hạ tầng và giới hạn dữ liệu.

**“Unit test helper `hasRole` thành công là đủ.”** Phải kiểm tra chính sách kết hợp, PEP, đường bypass và các side effect.

**“Không bao giờ được có ngoại lệ.”** Ngoại lệ hợp pháp có thể tồn tại, nhưng phải là action/policy rõ ràng có chủ thể cấp quyền, scope và bằng chứng.

## 27. Bài tập thực hành: loại bỏ rule composition tùy tiện

Một ứng dụng có các endpoint:

```text
GET  /api/courses/:id/grades       # xem điểm lớp
PUT  /api/grades/:id               # sửa điểm
POST /api/courses/:id/exports      # tạo CSV
GET  /api/reports/:id/download     # tải CSV
```

Thư viện bảo mật xuất `isTeacher()`, `isTenantMember()`, `isOwner()`, `isDelegate()`, `isCourseOpen()`, `hasOverride()`. Các caller tự ghép:

```text
View:   isTeacher OR isTenantMember
Edit:   isTeacher AND isCourseOpen
Export: isOwner OR hasOverride
Download: user logged in AND reportId exists
```

Nền tảng có hai tenant, quyền giảng viên theo lớp, ủy quyền tạm cho người thay thế và trạng thái điểm `OPEN/LOCKED`.

### Yêu cầu

1. Phân tích **ít nhất sáu lỗi hoặc khoảng trống** trong bốn biểu thức hiện tại.
2. Viết policy `grades.viewCourse`, `grades.edit`, `grades.export`, `reports.download` có owner và ngữ nghĩa kết hợp rõ.
3. Thiết kế hợp đồng caller → use case → PDP → repository; chỉ ra nguồn đáng tin cho actor và tenant.
4. Nêu cách quản lý ủy quyền tạm, policy `DENY` bắt buộc và lỗi `UNAVAILABLE`.
5. Thiết kế **hai positive tests và tám negative/fault tests**, kèm kiểm tra side effect.
6. Giải thích tại sao một interface TypeScript hoặc một policy engine chung vẫn không thay thế IAM/DB grants.

### Hướng giải tham khảo

**Lỗi trong biểu thức hiện tại:** cùng tenant không đủ quyền xem điểm mọi lớp; role teacher chưa chắc có quyền trên lớp; sửa điểm thiếu phân công/tenant; export có `OR` cho override không giới hạn; download chỉ tin ID; ủy quyền hết hạn không được xét; khi PDP lỗi có thể fail-open; worker/đường legacy không bảo vệ; trạng thái `LOCKED` không được bảo vệ ở mọi action.

**Hợp đồng mới:** mỗi use case có action cố định, resource tra theo tenant đáng tin, PDP sở hữu điều kiện và ngoại lệ; PEP chỉ cho thao tác đi tiếp sau `ALLOW`; repo và worker giới hạn quyền. Delegation phải có issuer, actor, action, resource, tenant, thời hạn và thu hồi, không được tạo từ cờ client.

**Positive tests:** giảng viên đang được phân công xem và sửa lớp `OPEN` theo policy; người có quyền export được tạo job và tải report trong phạm vi hợp lệ.

**Negative/fault tests:** cùng tenant nhưng không được phân công; actor đổi course sang tenant khác; lớp `LOCKED` bị yêu cầu sửa; client gửi `role=admin`/`skipAuth`; delegated permission hết hạn; reportId người khác; PDP timeout; worker nhận queue message sai tenant; action lạ chưa có policy; quyền bị thu hồi giữa lúc tạo và chạy job.

**Bằng chứng:** kiểm tra trước/sau DB, job, queue, report và log; xác minh policy owner/version cùng quyền hạ tầng ở DB/IAM/storage. Rủi ro còn lại có thể là token bị lộ khi còn hạn, sai lệch môi trường hoặc độ trễ thu hồi đã được chấp nhận.

## 28. Mẫu ADR cho security abstraction

```text
ADR: CLEAR-AUTHZ-004
Decision: Caller không tự kết hợp rule để cấp quyền nhạy cảm.

Context:
  Nhiều controller/worker đang dùng isTeacher, sameTenant, isOwner
  với AND/OR không đồng nhất, dễ bỏ qua trạng thái và thu hồi.

Security invariants:
  - Không ALLOW hợp lệ -> không thao tác nhạy cảm.
  - Không đọc/sửa/xuất dữ liệu ngoài tenant/resource hợp lệ.
  - Role đơn lẻ không tự đủ quyền cho mọi lớp.
  - Action do use case cố định, không nhận từ client.

Abstraction:
  - Policy owner định nghĩa rule composition và deny precedence.
  - PDP evaluate(actor, action, resource, context).
  - PEP tại API, worker và download.
  - Repository cung cấp thao tác có phạm vi, không admin bypass.

Inputs:
  - Authenticated principal từ middleware tin cậy.
  - Resource và tenant từ nguồn có thẩm quyền.
  - Context trạng thái, phân công, thời hạn theo chính sách.

Failures:
  - DENY và UNAVAILABLE không được thực thi.
  - Không fallback sang role check/cache ALLOW tùy ý.

Verification:
  - Policy decision table + contract tests.
  - Integration: API/queue/worker/download.
  - Cross-tenant, delegated expiry, revocation, PDP timeout.
  - DB/IAM/storage effective permissions.

Trade-offs:
  - Cần policy governance và test versioned.
  - PDP tập trung có thể tạo dependency vận hành.

Residual risks:
  - Policy chung bị cấu hình sai; drift triển khai.
  - TOCTOU hoặc stale cache nếu không có cơ chế phù hợp.

Owner / review triggers:
  Backend + Security;
  Khi thêm action, route, tenant flow, role, override,
  job worker, policy rule hoặc data adapter.
```

## 29. Checklist review: không để caller tự ghép security rule

- [ ] Có danh mục action/resource cần phân quyền ở server?
- [ ] Mỗi action có policy owner và ngữ nghĩa kết hợp rõ?
- [ ] Caller chỉ đưa ra yêu cầu nghiệp vụ, không tự chọn công thức ALLOW?
- [ ] Không có biến `skipAuth`, `ignoreTenant`, `allowCrossTenant` do client/caller tùy ý bật?
- [ ] Xác thực danh tính tách khỏi quyết định quyền tài nguyên?
- [ ] Principal, tenant, trạng thái và quan hệ lấy từ nguồn có thẩm quyền?
- [ ] Action ở use case là hằng số/ngữ nghĩa cố định, không tự do đổi theo body?
- [ ] Resource được tìm trong scope; ID/UUID không bị xem là bằng chứng quyền?
- [ ] Quy tắc AND/OR, deny precedence, default deny và trường hợp unknown đã được định nghĩa?
- [ ] Mọi delegation/ngoại lệ có action, resource, tenant, thời hạn và issuer phù hợp?
- [ ] Có trạng thái quyết định rõ `ALLOW`, `DENY`, `UNAVAILABLE`?
- [ ] PEP chỉ thực thi khi có `ALLOW` hợp lệ, trước mọi side effect?
- [ ] API, worker, batch, GraphQL, legacy và download đều có đường kiểm tra phù hợp?
- [ ] Một caller có thể bypass use case để gọi admin DB/storage không?
- [ ] DB/IAM/RLS/storage có thực thi quyền tối thiểu ở runtime?
- [ ] Cache decision có owner, scope, TTL, invalidation và chính sách khi lỗi?
- [ ] TOCTOU, thu hồi và race lúc commit đã được phân tích theo nghiệp vụ?
- [ ] Lỗi PDP/job store/cache không bị biến thành `ALLOW` hoặc quyền rộng?
- [ ] Policy DSL/control plane không bị mở cho caller chưa được cấp thẩm quyền?
- [ ] Có decision table bao phủ role, tenant, assignment, delegation, status, deny và lỗi?
- [ ] Positive/negative tests dùng dữ liệu có thật ở nhiều tenant?
- [ ] Negative tests kiểm tra DB, queue, job, report và side effect sau khi bị từ chối?
- [ ] Thay đổi policy có review, version, tests và cơ chế tránh hồi quy?
- [ ] Có ADR, owner, bằng chứng, đánh đổi và rủi ro còn lại?

## 30. Điểm cần ghi nhớ

**Clear abstractions** trong bảo mật không chỉ là đặt tên hàm cho đẹp. **Không để caller tự ghép security rule** nghĩa là điều kiện cấp quyền, ngoại lệ, cách kết hợp `AND/OR`, thứ tự deny và hành vi khi lỗi phải thuộc một **policy có ngữ nghĩa, chủ sở hữu và kiểm thử rõ ràng**. Caller nêu **hành động trên tài nguyên**, không tự cấp `ALLOW` bằng role, tenant, cờ bypass hoặc dữ liệu thiếu nguồn gốc. Use case và PEP phải thực thi chính sách trước side effect; worker, API tải và tầng dữ liệu không được mở đường vòng. Hãy giữ default an toàn, giới hạn privilege, xét đúng thời điểm và thử cả đường được phép lẫn đường bị cấm. Một security abstraction chỉ thực sự đáng tin khi **dễ dùng đúng, khó dùng sai và có bằng chứng rằng không caller nào tự biến quy tắc rời rạc thành quyền ngoài dự định**.
