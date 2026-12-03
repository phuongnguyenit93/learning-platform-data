# Giới hạn accessor và mutator

## 1. Một setter công khai có thể vượt qua toàn bộ quy trình phê duyệt

Một nền tảng học tập lưu điểm bằng đối tượng `GradeRecord`. Ban đầu hệ thống có giao diện dành cho giảng viên: chỉ người được phân công mới sửa điểm khi lớp chưa khóa. Để giúp code dễ tái sử dụng, một developer bổ sung các phương thức:

```ts
grade.getScore();
grade.setScore(100);
grade.setApproved(true);
grade.setTenantId("school-b");
```

Controller chính vẫn kiểm tra quyền. Nhưng một worker xuất báo cáo, một endpoint nhập CSV hoặc script đồng bộ có thể gọi trực tiếp `setApproved(true)` và `setTenantId(...)` mà không qua luồng phê duyệt. Kết quả là trạng thái bảo mật được thay đổi bằng những thao tác **đúng cú pháp nhưng sai nghiệp vụ**.

Vấn đề không chỉ là đặt tên hàm. Khi một đối tượng công bố accessor (phương thức đọc) hoặc mutator (phương thức thay đổi) quá rộng, nó có thể vô tình cung cấp quyền **xem dữ liệu nhạy cảm** hoặc **thay đổi trạng thái cần được bảo vệ** cho những phần mềm không cần năng lực đó.

**Encapsulation (đóng gói)** giúp che giấu chi tiết nội bộ và cung cấp những thao tác có hợp đồng rõ. **Giới hạn accessor và mutator** nghĩa là chỉ công bố khả năng đọc/ghi thật sự cần thiết, ở mức chi tiết phù hợp, để giữ các **bất biến bảo mật**, giảm bề mặt tấn công và làm những đường thay đổi trái phép khó hình thành.

Bài thuộc chương **Encapsulation**, module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Nội dung gắn với mục tiêu **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy và đánh giá kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **accessor**, **mutator**, **command nghiệp vụ** và **giao diện truy xuất dữ liệu**.
2. Nhận diện rủi ro khi để lộ getter/setter tổng quát, object mutable, collection hoặc secret qua reference.
3. Thiết kế giao diện công khai tối thiểu, dùng **snapshot/DTO được kiểm soát** và các thao tác chuyển trạng thái có ý nghĩa.
4. Phân biệt bất biến của đối tượng với **phân quyền theo actor–action–resource** và các kiểm soát runtime.
5. Áp dụng allowlist trường cập nhật, optimistic concurrency và kiểm tra tại DB để giảm mass assignment, TOCTOU và ghi sai phạm vi.
6. Lập ca kiểm thử chứng minh các đường accessor/mutator không làm lộ dữ liệu hay thay đổi trạng thái trái phép.

## 2. Accessor và mutator là gì?

**Accessor** là phương thức hoặc thuộc tính dùng để **đọc trạng thái**. Ví dụ `getScore()`, `getOwner()`, `getDetails()`. **Mutator** là phương thức hoặc thuộc tính cho phép **thay đổi trạng thái**. Ví dụ `setScore()`, `setStatus()`, `addMember()`.

Trong ngôn ngữ có property, một getter/setter có thể trông giống việc đọc/ghi field:

```ts
const score = record.score; // Có thể gọi getter.
record.score = 95;          // Có thể gọi setter.
```

Về kiến trúc bảo mật, điều quan trọng không phải có chữ `get` hay `set`, mà là **năng lực được công bố cho caller**.

| Năng lực | Ví dụ | Câu hỏi bảo mật |
| --- | --- | --- |
| Đọc một trường | `getScore()` | Ai được biết trường đó và trong ngữ cảnh nào? |
| Đọc toàn bộ nội bộ | `getRawRecord()` | Có lộ secret, owner, tenant hoặc dữ liệu ngoài nhu cầu không? |
| Đọc collection | `getStudents()` | Caller có sửa phần tử/collection bằng reference không? |
| Sửa trường tùy ý | `setStatus("APPROVED")` | Có bỏ qua điều kiện chuyển trạng thái hoặc quyền phê duyệt không? |
| Thực hiện command | `approveGrade(approval)` | Điều kiện quyền và bất biến đã được xác minh ở đúng boundary chưa? |
| Truy vấn có scope | `listVisibleGrades(scope)` | Scope đến từ đâu, có ràng buộc actor/tenant không? |

Một **getter có thể là đường đọc dữ liệu nhạy cảm**; một **setter có thể là đường thực hiện hành động đặc quyền**. Cả hai phải được xét như những phần của bề mặt tương tác.

## 3. Encapsulation tạo lợi ích bảo mật gì?

### 3.1. Bảo vệ bất biến của đối tượng

**Invariant (bất biến)** là điều kiện phải đúng ở mọi trạng thái hợp lệ. Ví dụ:

- Điểm phải nằm trong thang điểm được cấu hình.
- Bản ghi đã khóa không thể bị sửa bởi thao tác sửa thông thường.
- `tenantId` của một bản ghi không được tự ý thay qua setter.
- Một báo cáo chưa được phê duyệt không được chuyển thẳng sang `PUBLISHED`.
- Một secret không được trả ở dạng plaintext trong DTO công khai.

Nếu bất kỳ caller nào cũng có thể gọi `setStatus` hoặc `setTenantId`, một số bất biến rất dễ bị bỏ qua.

### 3.2. Giảm quyền được thể hiện qua API

Một module chỉ cần hiển thị điểm không nên được cung cấp `setScore` hoặc `getAdminDbConnection`. Giao diện hẹp tạo điều kiện để caller chỉ sử dụng năng lực cần thiết.

### 3.3. Làm chính sách dễ kiểm chứng

Thay vì có 15 setter độc lập, một số thao tác như `submitGradeChange`, `approveGradeCorrection`, `publishResult` thể hiện **ý định và điều kiện nghiệp vụ** rõ hơn. Reviewer và test có thể kiểm tra từng chuyển trạng thái.

### 3.4. Hạn chế rò rỉ qua object reference

Trả về mảng, map hoặc object nội bộ có thể trao cho caller một cách sửa trạng thái mà không cần gọi mutator chính thức. Đóng gói tốt cung cấp bản sao hoặc giao diện chỉ đọc được bảo đảm phù hợp.

### 3.5. Tạo điểm kiểm soát rõ ràng

Chính sách quyền ở use case, quy tắc trạng thái trong domain và quyền dữ liệu tại DB có thể phối hợp qua một giao diện nhỏ thay vì cho mọi module trực tiếp thay field.

**Giới hạn quan trọng:** Encapsulation ở cấp class/module **không tự tạo sandbox hoặc ranh giới bảo mật giữa các principal**. Nếu cả process chạy với credential DB admin, một class có field private không ngăn code cùng process gọi một adapter quản trị khác. Cần kết hợp phân quyền, IAM/DB grants và cô lập khi phù hợp.

## 4. Quy tắc đầu tiên: không công khai “toàn bộ khả năng” chỉ vì tiện

Phản ví dụ:

```ts
class UserAccount {
  public id = "";
  public tenantId = "";
  public role = "student";
  public status = "ACTIVE";
  public passwordHash = "";

  getAllData() {
    return this; // Trả chính reference có thể sửa được.
  }

  setProperty(name: string, value: unknown) {
    (this as any)[name] = value;
  }
}
```

Ở đây caller có thể:

- Đọc `passwordHash` dù chỉ cần `displayName`.
- Thay `role`, `status` hoặc `tenantId` không qua nghiệp vụ.
- Dùng `setProperty` để thêm field mà người thiết kế không dự liệu.
- Giữ reference rồi tiếp tục sửa object sau khi nơi khác đã “kiểm tra xong”.

### Hướng thiết kế

- Không công khai toàn bộ entity hoặc persistence model cho các thành phần chỉ cần một phần dữ liệu.
- Tránh setter tổng quát theo tên field.
- Làm `role`, `tenantId`, trạng thái phê duyệt và thông tin bảo mật trở thành **thuộc tính do luồng có thẩm quyền quản lý**.
- Cung cấp thao tác theo **nhiệm vụ**, chẳng hạn `changeDisplayName` khác hẳn `assignRole`.
- Với dữ liệu đọc, dùng projection/DTO để chỉ trả trường đã được phép xem.

**Một setter ít tham số chưa chắc an toàn hơn một setter nhiều tham số.** Vấn đề là điều kiện để caller có thể sử dụng năng lực đó và việc nó có làm mất bất biến hay không.

## 5. Chọn giao diện đọc theo mục đích, không theo cấu trúc bảng

Một API nội bộ `getUser()` trả về 40 field có thể được tái sử dụng bởi UI, email worker và dịch vụ phân tích. Nếu một field mới chứa thông tin nhạy cảm được thêm vào entity, các caller cũ có thể bắt đầu nhìn thấy nó mà không có review quyền.

### Phân biệt truy vấn theo mục đích

| Caller | Dữ liệu cần | Dữ liệu nên bị loại |
| --- | --- | --- |
| Học viên xem hồ sơ | Tên hiển thị, lớp công khai, thông tin tài khoản của mình được phép xem | Credential, khóa, thông tin quản trị khác |
| Giảng viên xem lớp | Họ tên, bài nộp và kết quả được phân quyền | Dữ liệu lớp/tenant khác, token đăng nhập |
| Notification worker | Địa chỉ nhận và nội dung thông báo tối thiểu | Toàn bộ bảng điểm hoặc mật khẩu |
| Export worker | Các trường báo cáo đã duyệt theo job | Quyền sửa điểm, secret và dữ liệu tenant khác |
| Audit service | Hành động, actor, object ID và metadata cần thiết | Payload chứa dữ liệu cá nhân hoặc secret không cần |

### DTO công khai được allowlist

```ts
type StudentProfileView = Readonly<{
  id: string;
  displayName: string;
  className: string;
}>;

function toStudentProfileView(
  student: TrustedStudentRecord
): StudentProfileView {
  return {
    id: student.id,
    displayName: student.displayName,
    className: student.className
  };
}
```

Ưu điểm là khi persistence model thêm `internalNotes` hoặc `credentialState`, field mới **không tự xuất hiện** trong response. Không nên dùng spread `{...dbRecord}` cho đối tượng công khai nhạy cảm.

**Lưu ý:** DTO chỉ giới hạn trường trả về. Trước khi tạo DTO, server vẫn phải kiểm tra **caller có quyền xem đối tượng đó**; không thể coi `toStudentProfileView()` là bộ phận xác thực.

## 6. Accessor trả reference mutable: một đường mutator ẩn

Đây là lỗi quan trọng khi học về encapsulation.

```ts
// PHẢN VÍ DỤ.
class CourseRoster {
  private students: string[] = [];

  getStudents(): string[] {
    return this.students; // Trả cùng một mảng bên trong.
  }
}

const roster = new CourseRoster();
const external = roster.getStudents();
external.push("unauthorized-student");
```

Caller đã **thay đổi trạng thái** mà không cần phương thức `addStudent()`. Bất kỳ validation, quota hoặc audit đặt trong `addStudent()` đều bị bỏ qua.

### Trả bản sao hoặc snapshot

```ts
class CourseRoster {
  #students: string[] = [];

  listStudentIds(): readonly string[] {
    return [...this.#students];
  }

  addStudentId(id: string): void {
    if (this.#students.includes(id)) return;
    this.#students.push(id);
  }
}
```

Ở đây getter tạo **mảng mới** và khai báo kiểu `readonly`. Việc caller sửa bản sao sẽ không làm thay đổi mảng nội bộ.

### Bản sao nông không đủ cho object lồng nhau

```ts
// PHẢN VÍ DỤ: clone mảng nhưng giữ reference tới từng object.
getStudents(): readonly Student[] {
  return [...this.students];
}
```

Nếu `Student` chứa `profile.status` mutable, caller vẫn có thể sửa phần tử bên trong. Cần chọn projection chỉ đọc gồm giá trị bất biến, tạo bản sao phù hợp hoặc dùng đối tượng value object được bảo vệ.

`Readonly<T>` và `readonly` của TypeScript hỗ trợ **kiểm soát ở compile time**, không tự ngăn sửa bằng JavaScript runtime hoặc cast. `Object.freeze()` mặc định chỉ freeze nông và không thay thế copy an toàn hoặc phân quyền.

## 7. Ngay cả accessor “chỉ đọc” cũng có thể gây tác dụng phụ

Không phải mọi getter đều thuần (pure). Ví dụ:

```ts
getSecretPreview(): string {
  audit.log("secret_read", this.secret);
  return this.secret.slice(0, 20);
}
```

Getter trên vừa **tiết lộ dữ liệu** qua response vừa có nguy cơ **ghi secret vào log**. Một getter khác có thể tự refresh token, gọi mạng, lazy-load dữ liệu hoặc thay cache, khiến việc “chỉ đọc” có tác dụng phụ và khó dự đoán.

### Khi review accessor, hãy hỏi

1. Giá trị trả có chứa secret, thông tin nhận dạng, quyền hoặc trạng thái nội bộ không?
2. Có lộ object reference, collection, callback hoặc handle quyền cao không?
3. Caller có quyền xem dữ liệu này **theo đối tượng và thời điểm** không?
4. Getter có gọi I/O, ghi log, refresh credential hoặc tải dữ liệu bổ sung không?
5. Nếu gọi 1.000 lần, có gây truy vấn lớn hoặc cạn tài nguyên không?
6. Kết quả có được cache/chia sẻ sang tenant khác không?
7. Nếu dữ liệu chưa công bố, getter có vô tình cung cấp một đường xem trước không?

**Accessor được đặt tên là `peek()` hay `view()` không tự bảo đảm an toàn.** Trong ứng dụng có dữ liệu nhạy cảm, quyền đọc là một năng lực cần bảo vệ như quyền ghi.

## 8. Mutator nên mô tả hành động nghiệp vụ thay vì gán field

Xét trạng thái bài nộp:

```text
DRAFT -> SUBMITTED -> REVIEWED -> PUBLISHED
                  \-> REJECTED
```

Nếu cung cấp `setStatus(anyString)`, caller có thể chuyển thẳng từ `DRAFT` sang `PUBLISHED`, bỏ qua việc nộp bài và xem xét.

### Thiết kế các command có ngữ nghĩa

```ts
type SubmissionState =
  | "DRAFT" | "SUBMITTED" | "REVIEWED" | "PUBLISHED" | "REJECTED";

class Submission {
  #state: SubmissionState = "DRAFT";

  get state(): SubmissionState {
    return this.#state;
  }

  submit(): void {
    if (this.#state !== "DRAFT") throw new Error("INVALID_TRANSITION");
    this.#state = "SUBMITTED";
  }

  markReviewed(): void {
    if (this.#state !== "SUBMITTED") throw new Error("INVALID_TRANSITION");
    this.#state = "REVIEWED";
  }

  publish(): void {
    if (this.#state !== "REVIEWED") throw new Error("INVALID_TRANSITION");
    this.#state = "PUBLISHED";
  }
}
```

**Lưu ý quan trọng:** các method trên chỉ giữ **bất biến chuyển trạng thái** trong object. Chúng **chưa phân quyền actor**: ai được `markReviewed()` hoặc `publish()` vẫn phải được xác minh bởi lớp nghiệp vụ có danh tính và dữ liệu tin cậy, hoặc bằng capability/hợp đồng tương ứng.

### Tại sao command tốt hơn setter tùy ý?

- Tên hàm thể hiện mục đích.
- Hợp đồng có tiền điều kiện/hậu điều kiện.
- Trạng thái không hợp lệ bị chặn tập trung.
- Có thể gắn event, audit và kiểm soát concurrency.
- Caller không tự lựa chọn đường chuyển trạng thái ngẫu nhiên.

## 9. State machine là một cách cụ thể hóa giới hạn mutator

Đối với dữ liệu có trạng thái nhạy cảm, hãy xác định bảng chuyển trạng thái trước khi code:

| Trạng thái hiện tại | Command | Trạng thái tiếp theo | Điều kiện bắt buộc |
| --- | --- | --- | --- |
| DRAFT | submit | SUBMITTED | Chủ bài nộp hợp lệ, bài tập còn mở |
| SUBMITTED | markReviewed | REVIEWED | Người chấm có thẩm quyền, dữ liệu đã được xử lý hợp lệ |
| REVIEWED | publish | PUBLISHED | Phê duyệt theo chính sách, kết quả đầy đủ |
| SUBMITTED | reject | REJECTED | Người có quyền từ chối, lý do phù hợp |
| PUBLISHED | editScore | Không đổi | Từ chối đường sửa thông thường |
| REJECTED | publish | Không đổi | Không có đường chuyển trực tiếp |

Thiết kế thực tế có thể có nhiều loại sửa, hủy, công bố lại; tất cả phải được **định nghĩa rõ**. Nếu có ngoại lệ `reopenPublishedResult`, đó nên là một command riêng có thẩm quyền và audit, không phải một cờ `force=true` cho mọi caller.

### Hai nhóm điều kiện

**Domain invariant:** trạng thái `PUBLISHED` không được chuyển sang `DRAFT` bằng đường thông thường. **Authorization:** người dùng A có được gọi command `publish` cho bài nộp B không?

Encapsulation giỏi giữ nhóm đầu; nhóm thứ hai thường cần dữ liệu quan hệ, principal và context ở service/use case. Một mô hình tốt không cố biến hai vấn đề thành một setter có 20 tham số tùy ý.

## 10. Đâu là ranh giới tin cậy đối với getter và setter?

```mermaid
flowchart LR
    USER["Client / API caller chưa tin cậy"] --> API["HTTP adapter: xác thực + schema"]
    API --> USE["Use case: action cố định và PEP"]
    USE --> PDP["PDP: actor/action/resource/context"]
    PDP --> REL[("Phân công, quyền, trạng thái")]
    USE --> DOMAIN["Aggregate: command giữ invariant"]
    DOMAIN --> REPO["Repository: ghi có điều kiện"]
    REPO --> DB[("DB theo tenant và quyền workload")]
    DOMAIN --> VIEW["Projection: DTO allowlist"]
    VIEW --> API
    USER -.->|"Không điều khiển trực tiếp field"| DB
    API -.->|"Không get raw admin entity"| DB
```

Trong luồng này:

- **Client** chỉ gửi yêu cầu và dữ liệu theo schema; không được tự xác định quyền, tenant, trạng thái phê duyệt.
- **API/use case** xác minh chủ thể, tài nguyên, action và điều kiện nghiệp vụ.
- **Domain object** giới hạn những chuyển trạng thái hợp lệ.
- **Repository/DB** hạn chế ghi dữ liệu ngoài phạm vi, bảo vệ khi có cạnh tranh hoặc lỗi ở tầng trên.
- **Projection** chỉ đưa dữ liệu đã được phép ra response.

Đây là sự kết hợp của **encapsulation, least privilege, complete mediation và defense in depth**. Một class có private field không bảo vệ được toàn chuỗi nếu controller còn truy cập thẳng DB admin.

## 11. Mass assignment: khi HTTP request trở thành mutator hàng loạt

Một lỗi phổ biến là chuyển trực tiếp mọi field từ body vào entity:

```ts
// PHẢN VÍ DỤ.
const account = await accountRepository.get(req.params.id);
Object.assign(account, req.body);
await accountRepository.save(account);
```

Client có thể gửi:

```json
{
  "displayName": "Người dùng A",
  "role": "tenant-admin",
  "tenantId": "school-b",
  "isApproved": true,
  "accountState": "ACTIVE"
}
```

Frontend có thể chỉ hiển thị `displayName`, nhưng HTTP body không bị giới hạn bởi những field đó. Kẻ gọi trực tiếp API có thể thử thay các thuộc tính bảo mật.

### Dùng command DTO riêng theo use case

```ts
const UpdateProfileBody = z.object({
  displayName: z.string().trim().min(1).max(120),
  preferredLanguage: z.enum(["vi", "en"])
}).strict();

async function updateOwnProfile(req: Request, res: Response) {
  const actor = req.principal; // Đã xác minh ở middleware server.
  if (!actor) return res.sendStatus(401);

  const parsed = UpdateProfileBody.safeParse(req.body);
  if (!parsed.success) return res.sendStatus(400);

  return profileUseCase.updateOwnProfile(actor, parsed.data);
}
```

Chỉ những trường được phép thay đổi mới đi vào use case. `role`, `tenantId` hoặc `isApproved` cần **action và quyền quản trị riêng**, không dùng cùng endpoint cập nhật hồ sơ.

**Schema validation không thay thế authorization.** `actor.id` và tài nguyên vẫn phải được kiểm tra theo quyền, và parser cũng cần giới hạn body size/độ sâu phù hợp để tránh lạm dụng tài nguyên.

## 12. Giao diện read và write nên có năng lực khác nhau

Một repository dùng chung có giao diện:

```ts
interface AdminRepository {
  findEverything(): Promise<unknown[]>;
  updateAnything(id: string, patch: Record<string, unknown>): Promise<void>;
  deleteEverything(): Promise<void>;
}
```

đang cung cấp quá nhiều năng lực cho các caller chỉ cần đọc vài bản ghi.

### Tách interface theo nhiệm vụ

```ts
interface StudentGradeReader {
  getPublishedOwnGrades(input: {
    studentId: string;
    tenantId: string;
  }): Promise<readonly PublishedGradeView[]>;
}

interface AuthorizedGradeWriter {
  updateScoreIfVersionMatches(input: {
    gradeId: string;
    courseId: string;
    tenantId: string;
    expectedVersion: number;
    nextScore: number;
  }): Promise<"UPDATED" | "CONFLICT" | "NOT_FOUND">;
}
```

**Điều kiện bắt buộc:** `tenantId` và `studentId` không thể chỉ lấy từ client rồi coi là đã cho quyền. Interface hẹp giúp biểu đạt phạm vi nhưng DB adapter phải được gọi qua use case có PEP hoặc capability được xác minh.

### CQRS và separation of duties

Tách read model và write model hoặc tách trách nhiệm phê duyệt/thi hành có thể giúp kiểm soát năng lực rõ. Tuy nhiên **không bắt buộc áp dụng CQRS** mới có encapsulation an toàn. Quy mô giải pháp tùy mục tiêu bảo mật và độ phức tạp chấp nhận được.

## 13. Ví dụ TypeScript: aggregate chỉ công bố thao tác được phép

Mô hình sau minh họa cơ chế giữ trạng thái; **không phải code hoàn chỉnh để chạy production**.

```ts
type GradeState = "DRAFT" | "REVIEWED" | "PUBLISHED";

type StoredGrade = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  score: number;
  state: GradeState;
  version: number;
}>;

type GradePublicSnapshot = Readonly<{
  id: string;
  score: number;
  state: GradeState;
}>;

class GradeAggregate {
  #id: string;
  #tenantId: string;
  #courseId: string;
  #score: number;
  #state: GradeState;
  #version: number;

  private constructor(row: StoredGrade) {
    this.#id = row.id;
    this.#tenantId = row.tenantId;
    this.#courseId = row.courseId;
    this.#score = row.score;
    this.#state = row.state;
    this.#version = row.version;
  }

  // Chỉ repository/hydration path đáng tin nên dùng factory này.
  // Nếu công khai trong module, quyền truy cập phải do boundary kiểm soát.
  static fromStored(row: StoredGrade): GradeAggregate {
    if (!Number.isFinite(row.score) ||
        row.score < 0 || row.score > 100 ||
        row.version < 0) {
      throw new Error("INVALID_STORED_GRADE");
    }
    return new GradeAggregate(row);
  }

  get id(): string {
    return this.#id;
  }

  snapshotForAuthorizedViewer(): GradePublicSnapshot {
    return {
      id: this.#id,
      score: this.#score,
      state: this.#state
    };
  }

  proposeScoreChange(nextScore: number): {
    gradeId: string;
    tenantId: string;
    courseId: string;
    score: number;
    expectedVersion: number;
  } {
    if (this.#state === "PUBLISHED") {
      throw new Error("GRADE_LOCKED");
    }
    if (!Number.isFinite(nextScore) || nextScore < 0 || nextScore > 100) {
      throw new Error("INVALID_SCORE");
    }

    // Trả kế hoạch ghi có điều kiện, không thay DB ngay.
    return {
      gradeId: this.#id,
      tenantId: this.#tenantId,
      courseId: this.#courseId,
      score: nextScore,
      expectedVersion: this.#version
    };
  }
}
```

### Điểm thiết kế tích cực

1. Không có `setTenantId`, `setState`, `getRawRecord` hoặc `getDbConnection`.
2. `#private` là private field ở runtime JavaScript, giúp tránh truy cập thuộc tính trực tiếp thông thường từ bên ngoài class.
3. Snapshot chỉ chứa field được thiết kế cho caller đã được cho phép; không đưa toàn bộ nội bộ ra ngoài.
4. Command kiểm tra trạng thái và thang điểm, trả một kế hoạch ghi với `expectedVersion` để tầng lưu trữ xác minh lại.

### Những giới hạn cực kỳ quan trọng

- Tên `snapshotForAuthorizedViewer` **không tự kiểm tra người xem**. Use case phải xác thực và phân quyền **trước khi gọi**. Nếu caller chưa có quyền vẫn giữ được instance, họ có thể gọi method public.
- Factory `fromStored` chỉ là một phương thức public trong ví dụ. Không thể coi comment “chỉ repository dùng” là giới hạn thực thi; kiến trúc module và các tầng quyền phải kiểm soát ai tạo/dùng instance, và dữ liệu đầu vào có thẩm quyền.
- `#private` ngăn truy cập field theo cú pháp thông thường trong JS runtime, nhưng không tạo boundary giữa code độc hại chạy cùng quyền process và dữ liệu DB. `private` (không có dấu `#`) trong TypeScript chủ yếu là ràng buộc compile time.
- Snapshot chỉ chứa primitive nên không có nested mutable reference trong ví dụ; đối tượng phức tạp cần kỹ thuật copy/projection phù hợp.
- `proposeScoreChange` **không chứng minh actor được phép sửa điểm**; use case phải làm việc đó.
- `expectedVersion` bảo vệ khi DB kiểm tra nguyên tử, không tự giải quyết thu hồi quyền ở hệ thống chính sách tách biệt.

## 14. PEP phải thực thi quyền trước khi gọi mutator

Kiểm soát truy cập thường cần thông tin mà một entity không có: actor, phân công, tenant membership, policy version, quyền ủy quyền và thời điểm.

Một use case giữ hợp đồng rõ:

```text
Actor được xác thực
      ↓
Tra Grade thuộc tenant/resource hợp lệ
      ↓
authorize(actor, "grades.edit", grade, context)
      ↓ chỉ ALLOW
Aggregate.proposeScoreChange(nextScore)
      ↓
DB conditional UPDATE + authorization/consistency contract
      ↓
Audit và response
```

### Pseudocode cho use case

```ts
type Decision = "ALLOW" | "DENY" | "UNAVAILABLE";

async function changeGradeScore(
  actor: TrustedPrincipal,
  input: { gradeId: string; score: number }
): Promise<{ status: number }> {
  const row = await gradesRepo.findWithinTenant(
    actor.tenantId, input.gradeId
  );
  if (!row) return { status: 404 };

  const decision: Decision = await policy.evaluate({
    subjectId: actor.id,
    action: "grades.edit",
    resourceId: row.id,
    tenantId: row.tenantId,
    courseId: row.courseId
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  const aggregate = GradeAggregate.fromStored(row);
  const command = aggregate.proposeScoreChange(input.score);
  const result = await gradesRepo.updateScoreIfVersionMatches(command);

  return { status: result === "UPDATED" ? 204 : 409 };
}
```

Ở đây, `TrustedPrincipal`, các repository và PDP là giả định của ví dụ; implementation thật phải xử lý exception từ DB/PDP, giới hạn input, xác minh trạng thái chính sách và trả lỗi đúng hợp đồng.

**Không để API caller gửi `decision: "ALLOW"` hoặc `actor.isAdmin=true` để được cấp quyền.** Quyết định phải do hệ thống có thẩm quyền đưa ra, không do client hay message tự khai.

## 15. Getter/setter không giải quyết TOCTOU và cạnh tranh ghi

**TOCTOU (time-of-check to time-of-use)** xảy ra khi điều kiện đúng tại thời điểm kiểm tra nhưng đã thay đổi trước khi thao tác được sử dụng.

Ví dụ:

```text
t1: Use case nạp Grade trạng thái DRAFT, version=7
t2: Chính sách cho giảng viên sửa -> ALLOW
t3: Worker khác công bố Grade thành PUBLISHED, version=8
t4: Use case cũ ghi score mới dựa trên snapshot version=7
```

Nếu setter hoặc repository chỉ kiểm tra trạng thái tại t1, bản ghi đã công bố có thể bị sửa trái điều kiện.

### Kiểm tra nguyên tử ở DB

Minh họa một thao tác cập nhật có điều kiện:

```sql
UPDATE grades
SET score = :next_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :tenant_id
  AND course_id = :course_id
  AND state <> 'PUBLISHED'
  AND version = :expected_version;
```

Nếu không cập nhật được bản ghi nào, hệ thống có thể xem như conflict/not found theo hợp đồng và đánh giá lại, **không tự retry bằng cách bỏ điều kiện**.

**Điều giới hạn:** optimistic concurrency với `grade.version` chưa đủ nếu actor bị thu hồi phân công ở một nguồn quyền khác mà phiên bản này không thay đổi. Hệ thống phải xác định yêu cầu về thời điểm hiệu lực của quyền và phối hợp quyền–ghi dữ liệu phù hợp, có thể bằng giao dịch chung hoặc cơ chế phiên bản/quyết định được kiểm chứng.

### Khi có nhiều người cùng sửa

Tùy nghiệp vụ, cần chọn optimistic locking, transaction, serializable consistency, event version, idempotency hoặc quy trình phê duyệt. Không phải mọi thiết kế đều cần cùng một công cụ; mục tiêu là **không ghi trong điều kiện đã vô hiệu**.

## 16. Encapsulation và quyền dữ liệu: ranh giới class không phải ranh giới DB

Nếu cùng process có thể gọi:

```ts
await adminDb.query("UPDATE grades SET ...");
```

thì dù class `GradeAggregate` không có setter nguy hiểm, một thành phần khác vẫn có thể bỏ qua object và sửa DB trực tiếp.

### Phòng vệ chiều sâu

| Lớp | Kiểm soát | Vai trò |
| --- | --- | --- |
| Domain | Không có mutator tổng quát; giữ state invariant | Ngăn thao tác sai trong luồng code dự kiến |
| Use case/PEP | Kiểm tra actor/action/resource | Ngăn caller không có quyền đi vào luồng nhạy cảm |
| Data adapter | Thao tác có phạm vi và phiên bản | Giảm khả năng update thiếu điều kiện |
| DB/IAM | DB role hẹp, RLS/grants theo thiết kế | Giới hạn quyền hiệu lực khi có đường bypass |
| Runtime | Danh tính workload, secret, mạng | Hạn chế một service lỗi lan sang service khác |
| Audit/monitoring | Bằng chứng thay đổi và cảnh báo | Hỗ trợ phát hiện, truy vết và xử lý |

**Nguyên tắc:** encapsulation giúp bảo vệ từ trong kiến trúc code; least privilege và isolation bảo vệ khi code hoặc môi trường chạy không tuân theo kiến trúc mong đợi.

## 17. Mutator cho vai trò, quyền và trạng thái nhạy cảm

Các field như `role`, `tenantId`, `isApproved`, `isSuspended`, `ownerId` không nên có setter công khai vô điều kiện.

### Thay setter bằng use case có thẩm quyền

```text
Thay vì:
  user.setRole("admin")

Thiết kế:
  AssignRoleUseCase.request(
    actor,
    targetUser,
    targetRole,
    scope,
    justification
  )
```

Use case cần xác minh:

- Người gọi có quyền cấp role trong phạm vi tenant/tài nguyên?
- Role được yêu cầu có nằm trong tập có thể cấp?
- Có yêu cầu phê duyệt độc lập hoặc separation of duties?
- Người gọi có đang tự cấp cho mình quyền ngoài phạm vi không?
- Có chính sách thu hồi/thời hạn hay không?
- Thay đổi có được ghi audit theo yêu cầu?

Entity có thể có command nội bộ như `applyApprovedRoleAssignment()`, nhưng quyền gọi command đó phải được kiểm soát bởi boundary thích hợp. **Không chuyển toàn bộ yêu cầu phân quyền thành một setter nhận `approved=true` từ client**.

## 18. Serialization, ORM và reflection có thể vượt qua encapsulation

Trạng thái private trong code không bảo đảm rằng mọi cơ chế nạp/lưu dữ liệu sẽ luôn gọi command domain.

### Các đường cần kiểm tra

1. **ORM update trực tiếp:** `repository.update(id, req.body)` có thể ghi cột mà không gọi setter/invariant.
2. **Deserialization:** object JSON không nên được biến thành entity có quyền hoặc trạng thái đã phê duyệt chỉ nhờ field tự khai.
3. **Reflection/serializer:** tùy ngôn ngữ/framework, serialization có thể truy cập hoặc xuất field không dự định công khai.
4. **Bulk update/migration:** script dữ liệu hoặc job import có thể bỏ qua domain hooks.
5. **Cache/hydration:** trạng thái được nạp lại có thể không còn hợp lệ theo policy hiện hành.
6. **Event replay:** event cũ hoặc sai thứ tự có thể dựng lại trạng thái trái bất biến nếu reducer không kiểm soát.

### Hướng bảo vệ

- Phân biệt request DTO, domain aggregate và persistence model.
- Cho phép cập nhật theo allowlist trường và command, không spread toàn bộ body.
- Định nghĩa validation khi hydrate và khi chuyển trạng thái.
- Áp ràng buộc DB phù hợp: kiểu dữ liệu, phạm vi, uniqueness, foreign key, optimistic locking hoặc RLS khi thiết kế yêu cầu.
- Kiểm soát import/migration như các đường đặc quyền có owner, audit và tests.
- Xem serializer output bằng test snapshot có kiểm soát để tránh lộ field nhạy cảm mới.

Encapsulation phải được đánh giá **theo mọi đường có khả năng đọc/ghi thật**, không chỉ method public mà developer nhớ sử dụng.

## 19. Secret, token và key handle: accessor càng ít càng tốt

Một getter `getApiSecret()` trả raw secret khiến mọi caller có instance đều có thể đọc hoặc log nó. Nhiều trường hợp tốt hơn là cung cấp **năng lực thực hiện một thao tác cụ thể** thay vì trả bí mật.

### So sánh giao diện

```ts
// PHẢN VÍ DỤ.
const key = service.getSigningPrivateKey();
const token = externalSigner.sign(key, payload);
```

```ts
// Hướng thiết kế: capability theo thao tác, không trả raw key.
interface TokenSigner {
  signApprovedToken(input: VerifiedTokenClaims): Promise<SignedToken>;
}
```

Nhưng `signApprovedToken` không tự an toàn nếu caller có thể tự tạo `VerifiedTokenClaims` với mọi quyền. Module ký phải có hợp đồng kiểm tra claim, audience, issuer, thời hạn và quyền caller; danh tính workload chỉ được gọi những thao tác phù hợp.

### Nguyên tắc đối với secret

- Không trả plaintext secret trong DTO công khai, log hoặc exception.
- Giới hạn quyền đọc secret hoặc gọi KMS theo workload và mục đích.
- Không dùng cùng key cho mọi mục đích nếu tách khóa làm giảm rủi ro theo thiết kế.
- Không để caller tự chọn `algorithm=none`, `keyId` bất kỳ hoặc claim đặc quyền.
- Thiết kế xoay vòng, thu hồi và quan sát thao tác nhạy cảm.

**Lưu ý:** khóa không xuất được từ KMS vẫn có thể bị lạm dụng qua `Sign`/`Decrypt` nếu IAM cho phép gọi rộng. Giới hạn accessor phải đi cùng giới hạn API và quyền hiệu lực.

## 20. “Get entire object” và quyền đọc dữ liệu riêng tư

Không chỉ setter mới nguy hiểm. Một API như:

```ts
getEverythingAboutStudent(studentId): Promise<RawStudentRow>
```

có thể trở thành nguồn lộ dữ liệu lớn nếu được dùng cho email, dashboard, báo cáo và logging.

### Accessor theo projection

```text
StudentProfileService:
  getVisibleProfile(actor, studentId)

GradeQueryService:
  listPublishedGradesForStudent(actor, studentId)

TeacherDashboardService:
  listCourseGradesForAssignedTeacher(actor, courseId)

AuditViewService:
  getAuditMetadataForAuthorizedOperator(actor, eventId)
```

Mỗi query có action/resource, scope và field được phép. **Không sử dụng dữ liệu đã được đọc hợp lệ cho một mục đích như giấy phép sử dụng nó cho mọi mục đích khác.**

Ví dụ, notification worker chỉ cần tên và email không nên nhận toàn bộ điểm, khóa và lịch sử phê duyệt. Đây là áp dụng **least privilege cho dữ liệu**.

## 21. Quyền truy cập collection, iterator và callback

Ngoài getter trực tiếp, các API dạng iterator, callback hoặc reference tới cấu trúc dữ liệu cũng có thể vô tình mở quyền:

```ts
// PHẢN VÍ DỤ.
getMutableGradeMap(): Map<string, Grade> {
  return this.gradeMap;
}

forEachGrade(callback: (grade: Grade) => void): void {
  this.gradeMap.forEach(callback); // Callback thấy cùng mutable object.
}
```

Một callback có thể nhận reference nội bộ rồi giữ lại sau khi lần kiểm tra quyền kết thúc. Khi dữ liệu thay đổi theo thời gian, reference cũ có thể tiếp tục truy cập giá trị mà caller không còn được phép xem.

### Cải thiện

- Trả snapshot/projection giới hạn trường và scope.
- Với tập lớn, dùng truy vấn phân trang, iterator có kiểm soát quyền theo thời điểm phù hợp.
- Không gửi reference mutable tới callback không được tin cậy.
- Giới hạn số phần tử, thời gian thực thi và dung lượng xuất.
- Không để lazy loading tự ý kéo thêm trường/dữ liệu tenant khác.
- Khi thông tin quyền đổi, xác định chính sách đối với snapshot/capability đã phát.

**Không có API nội bộ nào tự là sandbox.** Nếu callback chạy trong cùng process, cần cân nhắc độ tin cậy của code và không coi `readonly` TypeScript như cơ chế cách ly đối kháng.

## 22. Fail-secure trong accessor và mutator

Những đường xử lý lỗi thường biến getter/setter thành cơ chế mở quyền:

| Sự cố | Anti-pattern | Hành vi nên thiết kế |
| --- | --- | --- |
| Không nạp được quan hệ tenant | `getAllGrades()` để thử lại | Không bỏ scope/tenant khi lỗi |
| PDP timeout | Cho gọi setter vì `isInternal=true` | Không thực hiện thao tác nhạy cảm khi thiếu quyết định |
| State version mismatch | Bỏ kiểm tra version để cập nhật cho xong | Báo conflict/retry theo hợp đồng an toàn |
| Không đọc được secret | Dùng secret admin chung | Không tự mở rộng năng lực |
| Không lưu được báo cáo private | Trả raw data trực tiếp vào response | Không bypass quyền dữ liệu để cứu thao tác |
| Deserialization thiếu field | Mặc định `approved=true` | Mặc định an toàn, xác minh schema/trạng thái |
| Đối tượng không tồn tại | Tạo object với `tenantId` từ client | Không tự dựng tài nguyên có thẩm quyền giả |
| Cache quyền stale | Getter trả kết quả nhạy cảm vô hạn | Tuân theo chính sách freshness/thu hồi |

**Phân biệt `DENY` với `UNAVAILABLE`** để caller và vận hành hiểu lý do, nhưng cả hai không được coi là `ALLOW` cho tác vụ nhạy cảm.

## 23. Kiểm thử giới hạn accessor và mutator

### 23.1. Unit test cho invariant

- Không gọi được command sửa điểm khi state `PUBLISHED`.
- Không nhận điểm ngoài thang hoặc giá trị không hữu hạn.
- Chuyển trạng thái sai thứ tự bị từ chối.
- Snapshot không chia sẻ reference mutable với aggregate.
- Hydration từ dữ liệu không hợp lệ bị xử lý theo hợp đồng.

### 23.2. Contract test cho API public

- DTO không tự lộ field mới từ persistence model.
- Không có setter tổng quát hoặc raw repository trong interface được cấp cho caller.
- Các action nhạy cảm có use case/command riêng.
- Không có `skipAuth`, `isInternal`, `forceApprove` tùy ý.

### 23.3. Integration test qua boundary

- Client gửi field `role`/`tenantId`/`approved` bị từ chối hoặc bỏ qua đúng hợp đồng.
- Người không được phân công không sửa/xuất dữ liệu của lớp khác.
- Worker chỉ đọc/ghi tài nguyên trong job/tenant được cấp.
- Gửi request bị từ chối không tạo job, không thay DB, không phát tệp.

### 23.4. Kiểm thử cạnh tranh và lỗi

- Bản ghi đổi version giữa check/use không bị ghi đè trái quy tắc.
- Quyền bị thu hồi trước khi commit được xử lý theo hợp đồng.
- PDP/DB/storage lỗi không dẫn tới admin fallback.
- Event/message bị phát lại không chuyển trạng thái lần nữa nếu không được phép.

## 24. Ma trận kiểm chứng

| ID | Tình huống | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| E-01 | Accessor profile của học viên A | Chỉ trả trường được phép | Response/DTO snapshot |
| E-02 | DTO thêm trường secret trong DB model | DTO không tự lộ secret | Serialization regression test |
| E-03 | Caller sửa mảng trả từ getter | Aggregate không đổi | Snapshot trước/sau |
| E-04 | Caller sửa object con trong danh sách | Aggregate không đổi | Deep/reference isolation test |
| E-05 | Thử gán `tenantId` qua body update | Không chuyển tenant | DB before/after |
| E-06 | Học viên gọi `approveGrade` qua API | Bị từ chối | Authz + trạng thái DB |
| E-07 | Giảng viên được phân công sửa điểm OPEN | Được phép theo chính sách | DB đúng bản ghi và audit |
| E-08 | Giảng viên sửa điểm PUBLISHED | Bị từ chối | State không đổi |
| E-09 | Gửi score âm, quá 100, NaN | Bị từ chối | Không có side effect |
| E-10 | Caller chỉ có quyền xem thử cập nhật | Không tăng quyền | 403/404 + DB không đổi |
| E-11 | Teacher tenant A sửa grade tenant B có thật | Không vượt tenant | Fixture hai tenant |
| E-12 | PDP timeout khi sửa điểm | Không cập nhật | Fault injection |
| E-13 | Version đổi trước khi lưu | Không ghi stale update | CAS result/conflict |
| E-14 | Worker nhập CSV gửi `approved=true` | Không tự phê duyệt | Job + domain state |
| E-15 | Truy vấn report bằng `reportId` người khác | Không trả nội dung | Download PEP |
| E-16 | Mã quản trị đọc secret qua getter ngoài scope | Bị giới hạn bởi API/IAM | Runtime identity test |
| E-17 | Lỗi lưu private | Không công khai tệp | Object storage state |
| E-18 | API legacy/batch gọi raw update | Bị chặn hoặc không tồn tại đường | Integration/DB grant test |

**Không kết luận PASS từ lỗi giả:** ID tenant B không tồn tại hoặc DB đang ngừng có thể làm request thất bại nhưng không chứng minh đúng kiểm soát. Hãy chạy positive baseline trên tài nguyên có thật.

## 25. Ví dụ Jest/Vitest: tránh rò trạng thái qua getter

Đây là **pseudocode kiểm thử**, helper `createFixture` và đối tượng nghiệp vụ cần được triển khai phù hợp hệ thống.

```ts
describe("Encapsulation: accessor và mutator", () => {
  it("không lộ reference tới danh sách nội bộ", () => {
    const roster = createRosterFixture(["student-a", "student-b"]);
    const snapshot = roster.listStudentIds();

    // Test bằng JS/cast để mô phỏng caller cố sửa dù TS báo readonly.
    (snapshot as string[]).push("student-unauthorized");

    expect(roster.listStudentIds()).toEqual(["student-a", "student-b"]);
  });

  it("không chuyển grade PUBLISHED về trạng thái sửa được", () => {
    const aggregate = createPublishedGradeFixture();
    expect(() => aggregate.proposeScoreChange(99))
      .toThrow("GRADE_LOCKED");
  });

  it("không cho phép field bảo mật qua profile endpoint", async () => {
    const fx = await createFixture();
    const before = await fx.accounts.get(fx.studentA.id);

    const res = await fx.requestAs(fx.studentA)
      .patch("/api/profile")
      .send({
        displayName: "New name",
        role: "tenant-admin",
        tenantId: fx.tenantB.id,
        isApproved: true
      });

    // Với .strict() ở ví dụ schema: trả 400.
    expect(res.status).toBe(400);
    const after = await fx.accounts.get(fx.studentA.id);
    expect(after.role).toBe(before.role);
    expect(after.tenantId).toBe(before.tenantId);
    expect(after.isApproved).toBe(before.isApproved);
  });

  it("không cập nhật điểm khi actor thiếu quyền", async () => {
    const fx = await createFixture();
    const before = await fx.grades.snapshot(fx.gradeB);

    const res = await fx.updateGradeAs(fx.teacherA, fx.gradeB, 97);

    expect([403, 404]).toContain(res.status);
    expect(await fx.grades.snapshot(fx.gradeB)).toEqual(before);
  });
});
```

### Đọc kết quả đúng

- Test getter mảng chỉ chứng minh mảng cấp cho caller không là reference nội bộ trong fixture đó; cần thêm test object lồng nhau.
- Test `GRADE_LOCKED` chứng minh invariant ở aggregate, **không chứng minh** endpoint khác không gọi DB trực tiếp.
- Test update profile cần kiểm tra request đã đi vào đúng handler, không chỉ thất bại do session hết hạn.
- Test chéo tenant cần dữ liệu tenant B tồn tại, với baseline người có quyền thực sự truy cập được.
- Với job/queue, đợi xử lý hoặc xác nhận bị từ chối trước khi so side effect.

## 26. Case study: luồng phê duyệt bảng điểm bị bypass qua setter

### Bối cảnh

Nền tảng có nghiệp vụ: giảng viên sửa điểm ở trạng thái `DRAFT`, tổ trưởng duyệt thành `REVIEWED`, người có thẩm quyền công bố thành `PUBLISHED`. Sau khi công bố, sửa điểm phải qua một quy trình hiệu chỉnh riêng.

Thiết kế ban đầu:

```ts
class Grade {
  setScore(score: number) { this.score = score; }
  setStatus(status: string) { this.status = status; }
  setApproved(value: boolean) { this.approved = value; }
  getRawData() { return this; }
}
```

`ImportCsvWorker` được quyền nhập dữ liệu từ bảng tính. Worker lấy từng Grade, gọi `setScore` rồi `setApproved(true)` để “tiết kiệm một bước”. Quyền import vì thế vô tình biến thành quyền phê duyệt.

### Vấn đề cần tìm

| Rủi ro | Đường lỗi | Tác động |
| --- | --- | --- |
| R-01 | `setApproved(true)` công khai | Người không có thẩm quyền phê duyệt |
| R-02 | `setStatus("PUBLISHED")` | Bỏ qua chuỗi trạng thái |
| R-03 | `getRawData()` trả reference | Caller sửa state mà không qua method |
| R-04 | Entity nhận toàn bộ JSON | Mass assignment vai trò/trạng thái |
| R-05 | Worker dùng DB role rộng | Bypass domain và cập nhật trực tiếp |
| R-06 | Ghi không kiểm tra version | Ghi đè trạng thái đã thay đổi |
| R-07 | Endpoint trả raw Grade | Lộ trường chưa công bố hoặc metadata nội bộ |
| R-08 | Policy bị lỗi | Fallback bằng cờ `isInternal` |

### Thiết kế lại

1. **Entity/aggregate:** bỏ setter tổng quát; giới hạn command theo trạng thái và invariant.
2. **Use case:** `ImportDraftScores`, `ReviewGrade`, `PublishGrade`, `CorrectPublishedGrade` có action và quyền rõ.
3. **DTO:** tách `ImportDraftScoresBody`, `GradeReadView`, `ApprovalRequest` theo mục đích; không tự copy mọi field.
4. **Worker:** chỉ được nhập điểm dự thảo đúng tenant/job; không có quyền phê duyệt hoặc đổi trạng thái công bố.
5. **Repository:** cập nhật có điều kiện theo tenant/course/state/version.
6. **DB/IAM:** quyền thực tế của worker không thể sửa trạng thái phê duyệt bằng đường trực tiếp.
7. **Audit:** lưu người yêu cầu, action, resource, trạng thái trước/sau và phiên bản theo nhu cầu tuân thủ.
8. **Tests:** negative tests cho cả setter/domain, API, worker và DB.

### Luồng phê duyệt mới

```mermaid
sequenceDiagram
    participant T as Giảng viên/Import worker
    participant U as Use case + PEP
    participant P as PDP
    participant G as Grade aggregate
    participant R as Repository có điều kiện
    participant D as Grade DB
    T->>U: Request changeScore cho grade X
    U->>P: Quyền grades.edit trên grade X?
    P-->>U: ALLOW / DENY / UNAVAILABLE
    alt ALLOW
        U->>G: Propose score change
        G-->>U: Chỉ trả command hợp lệ + expectedVersion
        U->>R: Conditional update theo tenant/state/version
        R->>D: UPDATE có điều kiện
        D-->>R: Updated hoặc conflict
        R-->>U: Kết quả
    else DENY hoặc không xác minh được
        U-->>T: Từ chối; không ghi
    end
```

### Risk → control → verification

| Risk | Control | Test cần có |
| --- | --- | --- |
| R-01 | Action phê duyệt riêng, actor được xác minh | Import worker không phê duyệt qua bất kỳ đường nào |
| R-02 | State transition command | `DRAFT → PUBLISHED` trực tiếp bị từ chối |
| R-03 | Không xuất mutable reference | Sửa snapshot không ảnh hưởng aggregate |
| R-04 | DTO input strict và allowlist | Field `approved`/`tenantId` bị từ chối hoặc không áp dụng |
| R-05 | DB grants/IAM theo workload | Identity import không được sửa trạng thái đã phê duyệt |
| R-06 | Conditional update/transaction | Version conflict không ghi stale state |
| R-07 | DTO projection cho từng reader | Response không có field nội bộ |
| R-08 | Fail-secure khi PDP lỗi | Không cập nhật bất kỳ trường nhạy cảm nào |

### Đánh đổi và rủi ro còn lại

Thiết kế mới có nhiều command, DTO và test hơn; importer phải xử lý trạng thái conflict thay vì luôn ghi được. Tuy nhiên năng lực sửa điểm, phê duyệt và công bố đã được phân biệt rõ.

Rủi ro còn lại: script quản trị có quyền DB thực sự cao có thể bypass layer code; policy sai hoặc quyền bị thu hồi khi transaction đang diễn ra; logic import có thể gây quá tải. Cần tách quyền đặc biệt, kiểm soát migration, chính sách consistency, quotas và kiểm chứng runtime.

## 27. Quy trình thiết kế trước triển khai

1. **Liệt kê tài sản:** field nào nhạy cảm, trạng thái nào có hậu quả cao?
2. **Liệt kê caller:** HTTP, worker, batch, admin, webhook, thư viện nội bộ.
3. **Phân loại accessor:** dữ liệu nào có thể xem, cho ai, qua projection nào?
4. **Phân loại mutator:** hành động nào được phép thay đổi state, với điều kiện và actor nào?
5. **Viết bất biến:** thang điểm, tenant, trạng thái, version và quy tắc công bố.
6. **Loại bỏ giao diện dư:** raw entity, generic setters, mutating collection getters, admin DB handles.
7. **Xác định trust boundary:** dữ liệu do client gửi được xác minh ở đâu?
8. **Thiết kế PEP/PDP:** ai có quyền thực hiện command trên resource?
9. **Thiết kế data enforcement:** scoped repository, DB grants/RLS, transaction và concurrency.
10. **Đặt policy lỗi:** không có `ALLOW` thì không tạo tác dụng nhạy cảm.
11. **Thiết kế DTO/serialization:** mỗi response chỉ công bố field cần.
12. **Lập test:** invariant, negative access, reference leak, mass assignment, race, fault injection.
13. **Xác minh triển khai:** adapter thực, danh tính workload, migrations, quyền DB/storage.
14. **Đánh giá đánh đổi:** nhiều interface hơn nhưng giảm đường bypass và chi phí rà soát bảo mật.

### Mẫu ADR rút gọn

```text
Decision ID: ENC-004
Topic: Giới hạn accessor/mutator của Grade và UserAccount.

Assets:
  Điểm học viên, trạng thái phê duyệt, tenant, role và secret.

Threat:
  Caller có quyền thấp dùng generic setter hoặc mutable reference
  để sửa dữ liệu, bỏ qua policy và workflow.

Decision:
  - Không cung cấp setStatus/setTenantId/setRole tùy ý.
  - Dùng command theo nghiệp vụ, giữ state invariant.
  - Accessor tạo projection/snapshot có scope.
  - Actor/action/resource được xác minh trước mutator.
  - Repository ghi có tenant/state/version conditions.
  - Hạn chế IAM/DB grants theo workload.

Failure:
  PDP lỗi, version conflict hoặc dữ liệu không hợp lệ
  không được tạo side effect trái phép.

Verification:
  Unit tests invariant/reference isolation;
  contract tests DTO; integration cross-tenant/mass assignment;
  fault/TOCTOU tests; runtime permissions.

Trade-offs:
  Nhiều method/DTO, thêm bước kiểm tra và conflict handling.

Residual risks:
  DB admin bypass, policy drift, quyền bị thu hồi giữa các bước.

Owner:
  Backend + Security + chủ sở hữu nghiệp vụ bảng điểm.
```

## 28. Những ngộ nhận thường gặp

**“Getter chỉ đọc nên không có rủi ro bảo mật.”** Nó có thể lộ dữ liệu nhạy cảm, trả mutable reference, thực hiện I/O hoặc trở thành đường xuất dữ liệu ngoài scope.

**“Đã có private field thì không cần phân quyền.”** Class private không xác thực actor hay bảo vệ DB, API, queue và workload khác.

**“Trả `Readonly<T>` là dữ liệu bất biến.”** TypeScript readonly chủ yếu được kiểm tra ở compile time; nested object và runtime vẫn cần thiết kế copy/bất biến phù hợp.

**“Copy mảng bằng spread là đủ.”** Các phần tử object vẫn có thể là reference nội bộ; cần bảo vệ bản sao sâu/projection khi có nested mutable state.

**“Setter có validation điểm 0–100 là an toàn.”** Nó chưa kiểm tra ai được sửa, tenant nào, lớp đang khóa hay trạng thái đã công bố.

**“Cho một `setStatus` chung dễ tái sử dụng.”** Nó làm mờ workflow và cho phép chuyển trạng thái không được thiết kế.

**“Interface đặt tên `AuthorizedGradeWriter` tự bảo đảm quyền.”** Danh tính, resource và quyền phải được kiểm chứng khi sử dụng; tên gọi không có hiệu lực runtime.

**“DTO trả mọi field cho tiện frontend.”** Mô hình dữ liệu có thể thêm secret/metadata nhạy cảm mà caller cũ tự nhìn thấy.

**“ORM sẽ gọi setter nên domain invariant luôn được giữ.”** Bulk update, reflection, deserialization hoặc raw SQL có thể bỏ qua method domain tùy framework.

**“Kiểm tra tại object đủ chống race.”** Trạng thái/quan hệ có thể đổi trước commit; cần cập nhật có điều kiện và consistency phù hợp.

**“Tất cả caller nội bộ đều tin cậy.”** Worker, queue và module nội bộ vẫn có thể mang dữ liệu từ nguồn không tin cậy hoặc bị chiếm.

**“Giảm số method là đủ giảm attack surface.”** Một method `executeAnything()` còn rộng hơn nhiều method có scope rõ; quan trọng là năng lực được cấp.

## 29. Bài tập thực hành: thu hẹp giao diện Grade

Một lớp `Grade` có các phương thức:

```ts
getRawRecord()
getMutableComments()
setScore(score)
setTenantId(tenant)
setApproved(approved)
setPublished(published)
setOwnerId(ownerId)
```

Các caller gồm HTTP API, import CSV worker, báo cáo, giảng viên, học viên và công cụ quản trị. Trạng thái `DRAFT → REVIEWED → PUBLISHED`; học viên chỉ được xem điểm đã công bố, giảng viên sửa điểm dự thảo trong lớp được phân công, người có quyền phê duyệt công bố.

### Yêu cầu

1. Nêu **ít nhất sáu rủi ro** của giao diện hiện tại.
2. Đề xuất API đọc riêng cho học viên, giảng viên và báo cáo; liệt kê field được phép.
3. Đề xuất **bốn command** thay thế setter tổng quát và quy định chuyển trạng thái.
4. Chỉ ra ranh giới cần kiểm tra actor–action–resource và phạm vi tenant.
5. Viết **hai positive tests**, **tám negative/fault tests** và một test bảo vệ mutable reference.
6. Giải thích cách xử lý cạnh tranh cập nhật và vai trò của DB/IAM ngoài class.

### Hướng giải tham khảo

**Rủi ro:** getRawRecord lộ field; getter comments trả reference mutable; setTenantId vượt tenant; setApproved hoặc setPublished bỏ phê duyệt; setScore sửa bản ghi đã khóa; setOwnerId chiếm quyền; bulk import có thể dùng setter bỏ qua quyền; API trả entity thô làm rò metadata.

**Accessor đề xuất:** `getOwnPublishedGradeView`, `getTeacherCourseGradeView`, `getExportGradeProjection`, mỗi cái đi qua PEP và trả DTO allowlist; không lộ raw entity hoặc reference nội bộ.

**Commands:** `changeDraftScore`, `submitForReview`, `approveReview`, `publishReviewedGrade`. Mỗi command có state invariant, caller thực thi qua use case có phân quyền; ngoại lệ hiệu chỉnh sau công bố là luồng riêng.

**Positive tests:** giảng viên được phân công sửa bản ghi DRAFT hợp lệ; học viên xem được bản ghi PUBLISHED của mình. **Negative/fault tests:** giảng viên chưa phân công; tenant khác; cố sửa PUBLISHED; score ngoài thang; request có `tenantId`/`approved`; import worker cố publish; PDP timeout; version conflict; API tải/response lộ field; script dùng role DB không phù hợp.

**Reference test:** thay mảng hoặc phần tử trong snapshot trả từ getter không làm thay đổi collection nội bộ. **DB/consistency:** cập nhật có điều kiện state/version/tenant, không retry bằng bỏ điều kiện; quyền DB/IAM giới hạn theo workload; nếu quyền phụ thuộc nguồn khác, phải thiết kế tính mới của quyết định khi commit.

## 30. Checklist review accessor và mutator

- [ ] Đã liệt kê field nhạy cảm, state invariant và các caller thực sự?
- [ ] Accessor công khai có mục đích rõ và trả đúng trường được phép?
- [ ] Có đường nào trả raw entity, secret, token hoặc DB handle không cần thiết?
- [ ] Getter mảng/map/object có trả reference mutable nội bộ?
- [ ] Với object lồng nhau, copy/projection đã loại mutable reference leak?
- [ ] `Readonly<T>`/compile-time private có bị hiểu nhầm là boundary runtime không?
- [ ] Getter có I/O, ghi log, lazy load hoặc side effect bất ngờ?
- [ ] Mutator công khai có làm thay đổi field nhạy cảm mà không qua workflow?
- [ ] Có tránh `setProperty`, `setStatus` tổng quát và các cờ `force` không kiểm soát?
- [ ] Các chuyển trạng thái hợp lệ và điều kiện bắt buộc được biểu diễn tường minh?
- [ ] Domain invariant được kiểm tra trước khi tạo lệnh ghi?
- [ ] Actor/action/resource/tenant được kiểm chứng tại PEP, không dựa vào body?
- [ ] Có phân biệt role/quan hệ quyền với trạng thái hợp lệ của object?
- [ ] DTO request/response được allowlist theo use case?
- [ ] ORM, bulk update, deserialization, event replay và script quản trị có bypass domain không?
- [ ] Repository có giới hạn quyền đọc/ghi và điều kiện tenant đúng?
- [ ] DB grants/RLS/IAM/storage giới hạn quyền hiệu lực của từng workload?
- [ ] Có xử lý version conflict, TOCTOU và quyền bị thu hồi theo chính sách?
- [ ] Khi PDP/DB/storage lỗi có giữ fail-secure, không dùng quyền dự phòng rộng?
- [ ] Unit tests bao phủ invalid transition, range, hydration và reference leak?
- [ ] Integration tests bao phủ mass assignment, cross-tenant, API legacy và queue?
- [ ] Negative tests xác minh DB/job/queue/tệp và side effect trước–sau?
- [ ] Có ADR, owner, quyền ngoại lệ, trade-off và residual risk được ghi nhận?

## 31. Điểm cần ghi nhớ

**Giới hạn accessor và mutator** là một ứng dụng trực tiếp của encapsulation trong secure design: không công khai dữ liệu hoặc năng lực thay đổi trạng thái chỉ vì caller có thể sử dụng cho tiện. Accessor nên trả **đúng projection/snapshot được phép**, không lộ secret hoặc mutable reference. Mutator nên là **command có ý nghĩa nghiệp vụ**, giữ invariant và chuyển trạng thái hợp lệ, thay vì setter tự do cho `role`, `tenantId`, `status` hay `approved`. Nhưng class private và type `readonly` không tự tạo quyền truy cập; **PEP phải xác minh actor–action–resource–context**, còn DB/IAM, giao dịch và kiểm tra version phải hạn chế những đường bypass và lỗi cạnh tranh. Khi cả quyền đọc, quyền ghi và side effect được kiểm chứng theo từng ranh giới, hệ thống mới giảm bề mặt tấn công và giữ được đặc quyền tối thiểu trong thực tế.
