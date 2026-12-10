# Xử lý cạnh tranh bằng optimistic locking, version và kiểm tra xung đột

## 1. Vì sao nhiều yêu cầu hợp lệ vẫn tạo ra dữ liệu sai?

Một học viên dùng hai thiết bị để chỉnh **kế hoạch học trong tuần**. Mỗi kế hoạch lưu số ngày dự kiến học, ghi chú và một số phiên bản (*version*).

Ban đầu, database lưu:

```text
plan_id       = plan-17
learner_id    = learner-7
weekly_target = 3
note          = "Ôn lại Dependency Rule"
version       = 4
```

Thiết bị A và B cùng tải bản **version 4**. A đổi mục tiêu thành **5 ngày/tuần**. Gần như đồng thời, B đổi thành **2 ngày/tuần**. Cả hai đều gửi một request đúng định dạng, đều đã xác thực và đều có quyền sửa kế hoạch.

Nếu hệ thống chỉ thực hiện `UPDATE study_plans SET weekly_target = ... WHERE plan_id = ...`, kết quả phụ thuộc request nào ghi sau cùng. A có thể nhận phản hồi thành công rồi thấy thay đổi của mình biến mất khi B ghi đè. Đây là lỗi **lost update**: một thay đổi hoàn tất bị một thao tác trên dữ liệu cũ âm thầm xóa bỏ.

| Thời điểm | Thiết bị A | Thiết bị B | Database |
| --- | --- | --- | --- |
| T0 | Tải kế hoạch v4 | Tải kế hoạch v4 | Mục tiêu 3, v4 |
| T1 | Sửa thành 5 | Sửa thành 2 | Chưa đổi |
| T2 | Gửi cập nhật 5 | — | 5, vẫn có thể ghi đè |
| T3 | — | Gửi cập nhật 2 | 2; thay đổi của A mất |

**Optimistic locking** (kiểm soát cạnh tranh lạc quan) ngăn việc ghi đè âm thầm bằng cách cho mỗi thay đổi mang theo **phiên bản dữ liệu mà người sửa đã quan sát**, rồi kiểm tra phiên bản đó **nguyên tử tại điểm ghi**.

Trong Clean Architecture, đây không chỉ là cú pháp SQL. Nó là một **cam kết nhất quán ở boundary lưu trữ** mà use case cần để bảo vệ hành vi nghiệp vụ. Entity/domain diễn đạt thay đổi hợp lệ; application xử lý phiên bản và kết quả xung đột; persistence adapter hiện thực phép ghi có điều kiện; controller/presenter đưa xung đột tới người dùng theo giao thức.

> **Luận điểm chính:** Đọc version rồi kiểm tra bằng một câu `if` trong ứng dụng **không đủ**. Điều kiện `version = expectedVersion` phải nằm trong **cùng thao tác ghi nguyên tử**, hoặc một cơ chế transaction có bảo đảm tương đương. Khi điều kiện không thỏa, không được báo thành công hay tự ghi đè lên dữ liệu mới.

## 2. Optimistic locking thực sự là gì?

Phương pháp lạc quan dựa trên giả định **xung đột không quá thường xuyên**: phần lớn người dùng có thể đọc và chỉnh mà không giữ lock dài hạn; hệ thống kiểm tra ở lúc commit.

Một vòng đời cập nhật thông thường:

1. Đọc bản ghi cùng `version = 4`.
2. Người dùng hoặc use case tạo yêu cầu thay đổi dựa trên bản v4.
3. Áp dụng domain validation trên dữ liệu mới.
4. Gửi lệnh **compare-and-swap (CAS)**: “chỉ cập nhật nếu version hiện tại vẫn là 4”.
5. Nếu cập nhật thành công, lưu `version = 5` và trả version mới.
6. Nếu không có bản ghi khớp điều kiện, báo **xung đột** hoặc đọc lại để phân loại theo hợp đồng; không mặc định ghi tiếp.

```mermaid
flowchart TD
    A["Đọc snapshot + version"] --> B["Tạo thay đổi hợp lệ"]
    B --> C{"Ghi nguyên tử<br/>WHERE version = expected?"}
    C -->|Khớp, 1 row| D["Commit state mới<br/>version = version + 1"]
    C -->|Không khớp, 0 row| E["VERSION_CONFLICT"]
    E --> F["Tải lại dữ liệu và xử lý xung đột"]
    F --> G{"Có thể áp dụng lại an toàn?"}
    G -->|Có và được phép retry| B
    G -->|Người dùng cần lựa chọn| H["Hiển thị thay đổi mới<br/>đề nghị xem/merge"]
```

**Optimistic locking** không có nghĩa database không dùng bất kỳ lock nào: DB có thể dùng row locks/MVCC để thực hiện `UPDATE` nguyên tử. Nó có nghĩa ứng dụng **không giữ lock nghiệp vụ dài hạn từ lúc người dùng mở form đến lúc nhấn Lưu**.

### 2.1. Ba khái niệm dễ nhầm

| Khái niệm | Bảo đảm chính | Không tự bảo đảm |
| --- | --- | --- |
| **Optimistic version check** | Phát hiện một bản ghi đã đổi kể từ phiên bản mình đọc | Tính đúng của invariant liên quan nhiều bản ghi |
| **Database transaction** | Cam kết atomicity của các thay đổi nằm trong cùng transaction | Mọi transaction song song đều không vi phạm business rule ở mọi isolation level |
| **Isolation level/MVCC** | Cách các transaction quan sát và phối hợp thay đổi đồng thời | HTTP client gửi form cũ không vô tình ghi đè dữ liệu mới |

Database có thể có MVCC và transaction mặc định mà vẫn không bảo vệ được trường hợp **người dùng giữ form trong 10 phút** rồi gửi một `UPDATE` không kiểm tra version. Ngược lại, một `UPDATE ... WHERE version = ?` bảo vệ một bản ghi nhưng không phải phép màu thay thế thiết kế nhất quán xuyên nhiều aggregate hoặc hệ thống ngoài.

### 2.2. Optimistic so với pessimistic locking

**Pessimistic locking** thường giữ lock trong một transaction ngắn, ví dụ `SELECT ... FOR UPDATE` ở những database hỗ trợ, trước khi quyết định và ghi. Nó phù hợp khi cần kiểm soát độ tranh chấp cao hoặc giữ invariant trong một thao tác ngắn với tính năng database tương ứng.

**Optimistic locking** phù hợp khi:

- Đọc nhiều hơn ghi, xung đột tương đối hiếm.
- Người dùng sửa dữ liệu trên UI trong thời gian không thể giữ DB transaction.
- Muốn phát hiện thay đổi cũ mà không serialize mọi thao tác ở tầng ứng dụng.
- Có cách xử lý xung đột rõ: thông báo cho người dùng hoặc retry hợp lệ có giới hạn.

Không nên chọn chỉ dựa trên khẩu hiệu “optimistic nhanh hơn”: khi xung đột dày đặc, retry có thể tăng tải, thời gian phản hồi và độ phức tạp. Cần đo workload thật.

## 3. Version là hợp đồng nhất quán, không phải chi tiết trang trí

### 3.1. Một version đại diện cho điều gì?

Trong ví dụ, version thuộc **kế hoạch học của một học viên**, được lưu ở bản ghi `study_plans`. Nó là số nguyên không âm tăng sau mỗi thay đổi được chấp nhận:

```text
v4 --thiết bị A ghi thành công--> v5 --thiết bị B dùng v4--> conflict
```

Các yêu cầu quan trọng:

- Version được tạo/quản lý ở **nguồn dữ liệu có thẩm quyền**, không tin version mới do client tự gửi.
- Lúc cập nhật, client/application cung cấp **expectedVersion**: phiên bản *đã nhìn thấy*. Không gửi “version mới sẽ là 5” rồi cho DB tin.
- DB tăng version cùng thao tác ghi: `version = version + 1`.
- Mọi đường ghi cùng đối tượng phải tôn trọng quy ước. Một script admin bỏ qua version có thể phá bảo đảm.
- Version phải đủ khoảng giá trị và được validate; không dùng số thực, số âm, chuỗi ngẫu nhiên hay timestamp kém độ phân giải để thay nếu không có bảo đảm tương đương.

Version có thể là số nguyên tăng, token opaque hoặc cơ chế tương đương. Ví dụ chọn số nguyên để dễ quan sát. Một timestamp kiểu “last_updated_at” chỉ an toàn khi bảo đảm độ phân giải, tính nguyên tử, clock/uniqueness và so sánh phù hợp; đừng giả định timestamp luôn chống lost update.

### 3.2. Version khác idempotency key và event sequence

| Định danh | Mục đích | Ví dụ |
| --- | --- | --- |
| **Entity/aggregate ID** | Xác định đối tượng nào đang sửa | `plan-17` |
| **Expected version** | Xác định snapshot nào đang được sửa | `4` |
| **New version** | Cho biết trạng thái sau khi commit | `5` |
| **Idempotency key** | Nhận diện một **ý định/yêu cầu** gửi lại để tránh thực thi lặp | `request-8f...` |
| **Event sequence** | Định vị thứ tự sự kiện trong stream/log | `event #83` |
| **Correlation ID** | Theo dõi lời gọi qua nhiều dịch vụ | `trace-abc` |

Không nên dùng version thay idempotency key: cùng một version có thể có **nhiều lệnh cạnh tranh** khác nhau, và cùng một lệnh có thể bị gửi lại sau khi phản hồi thất lạc. Version phát hiện xung đột trạng thái; idempotency xử lý sự lặp của **request**.

### 3.3. Conflict không đồng nghĩa với “dữ liệu không hợp lệ”

Giả sử người dùng nhập mục tiêu **5 ngày/tuần**, hợp lệ theo domain. Nhưng bản ghi đã từ v4 lên v5 trước khi request này tới. Lệnh bị từ chối **vì dựa trên dữ liệu cũ**, không phải vì số 5 sai.

Phân biệt:

- `VALIDATION_FAILED`: quy tắc dữ liệu không cho phép giá trị.
- `VERSION_CONFLICT`: trạng thái ở lúc ghi khác phiên bản người dùng đã biết.
- `NOT_FOUND`: đối tượng không tồn tại hoặc bị che theo policy quyền.
- `UNAVAILABLE`: không truy cập được nguồn dữ liệu, chưa biết ghi thành công hay chưa.

Presenter/controller cần diễn đạt khác nhau để người dùng biết phải **sửa thông tin**, **tải lại/merge**, **kiểm tra quyền** hay **thử lại khi dịch vụ phục hồi**.

## 4. Chọn ranh giới aggregate và dữ liệu được bảo vệ

Nếu version thuộc **một kế hoạch học**, các thay đổi `weeklyTarget` và `note` cạnh tranh trên cùng một đối tượng. Mọi command muốn sửa một trong hai trường phải dùng cùng quy tắc CAS để tránh mất cập nhật.

Nếu tách `weeklyTarget` và `note` thành hai nguồn dữ liệu/version độc lập, có thể giảm xung đột giữa hai phép sửa không liên quan. Nhưng đó là **quyết định mô hình nghiệp vụ và pattern truy cập**, không phải mẹo nên áp dụng mặc định. Một thay đổi nhiều field cần được xem như một chỉnh sửa nguyên tử nếu người dùng mong đợi điều đó.

### 4.1. Ranh giới của một bản ghi và của nhiều đối tượng

- **Cùng một aggregate**: một version của aggregate có thể bảo vệ nhiều field/thành phần thuộc aggregate nếu persistence đảm bảo update atomic.
- **Hai aggregate**: CAS riêng trên mỗi aggregate chưa chắc bảo vệ invariant của tổng hai đối tượng.
- **Nhiều cơ sở dữ liệu/API**: version tại một database không tự tạo distributed transaction hoặc exactly-once.

Ví dụ, giới hạn **tổng số chỗ còn trống của khóa học** nên được kiểm tra tại đúng nguồn dữ liệu có thẩm quyền và điểm commit. Hai bản ghi đăng ký độc lập có version riêng **không đủ** để bảo đảm tổng số học viên không vượt sức chứa nếu không có điểm phối hợp.

### 4.2. Ai sở hữu thông tin version?

Use case cần biết version vì nó là một phần **tiền điều kiện nhất quán**. Domain không cần biết SQL syntax. Persistence adapter biết cột `version`, cách dùng câu lệnh có điều kiện và transaction. HTTP adapter biết `If-Match` hoặc field `expectedVersion` của API, nhưng không được tự bỏ qua xung đột.

## 5. Thiết kế model và chính sách domain

Chúng ta dùng use case **Sửa mục tiêu học mỗi tuần**. Các quy tắc minh họa:

1. Người học chỉ sửa kế hoạch thuộc chính mình; identity lấy từ principal đã xác thực.
2. Mục tiêu là số ngày nguyên trong khoảng **1–7**.
3. Ghi chú dài tối đa **200 Unicode code point** sau khi trim. Đây là quy tắc minh họa; sản phẩm có thể chọn giới hạn byte hoặc grapheme cluster khác và phải test đúng định nghĩa.
4. Một thay đổi đã được chấp nhận làm version tăng đúng một lần, kể cả khi giá trị mới trùng giá trị cũ (theo contract ví dụ).
5. Nếu version đã đổi, không tự ghi đè dữ liệu mới.

### 5.1. Domain không import SQL hay HTTP

```ts
// study-plan/domain/study-plan.ts
export type StudyPlanSnapshot = Readonly<{
  planId: string;
  learnerId: string;
  weeklyTarget: number;
  note: string;
  version: number;
}>;

export type RevisedSettings = Readonly<{
  weeklyTarget: number;
  note: string;
}>;

export class InvalidStudyPlanSettingsError extends Error {
  constructor() {
    super("Invalid study plan settings");
  }
}

// Domain policy: cho phép cập nhật mục tiêu tuần và ghi chú thế nào.
export function reviseStudyPlanSettings(
  weeklyTarget: number,
  note: string
): RevisedSettings {
  if (!Number.isInteger(weeklyTarget) ||
      weeklyTarget < 1 || weeklyTarget > 7) {
    throw new InvalidStudyPlanSettingsError();
  }
  if (typeof note !== "string") {
    throw new InvalidStudyPlanSettingsError();
  }

  const cleanedNote = note.trim();
  if (Array.from(cleanedNote).length > 200) {
    throw new InvalidStudyPlanSettingsError();
  }

  return { weeklyTarget, note: cleanedNote };
}
```

Chính sách chỉ xác định **giá trị nào hợp lệ**. Không có `PrismaClient`, `HttpRequest`, `EntityManager` hoặc các mã HTTP. Snapshot có version vì use case cần biết trạng thái đã đọc, nhưng domain function không thực thi truy vấn/version compare.

Một entity giàu hành vi có thể đóng gói `reviseStudyPlanSettings` thành method nếu kế hoạch còn nhiều invariant. Ví dụ dùng hàm thuần để tập trung vào transaction và optimistic locking, không bắt buộc mọi domain model phải là class.

## 6. Application port: diễn đạt cập nhật có điều kiện

Port là hợp đồng **do phía application sở hữu**; SQL adapter hiện thực nó. Đừng tạo `save(plan)` không có điều kiện nếu use case đã yêu cầu phát hiện lost update.

```ts
// study-plan/application/ports/study-plan-store.ts
import { type StudyPlanSnapshot } from
  "../../domain/study-plan";

export type UpdateIfVersionInput = Readonly<{
  planId: string;
  learnerId: string;
  expectedVersion: number;
  weeklyTarget: number;
  note: string;
}>;

export type ConditionalUpdateReceipt =
  | Readonly<{ kind: "UPDATED"; newVersion: number }>
  | Readonly<{ kind: "VERSION_CONFLICT" }>;

export interface StudyPlanStore {
  findForLearner(
    planId: string,
    learnerId: string
  ): Promise<StudyPlanSnapshot | null>;

  updateIfVersion(
    input: UpdateIfVersionInput
  ): Promise<ConditionalUpdateReceipt>;
}
```

**Cam kết của port `updateIfVersion`:**

- Chỉ update đúng kế hoạch thuộc learner đã chỉ định.
- Ghi `weeklyTarget` và `note` **như một phép cập nhật nguyên tử** khi version đang bằng `expectedVersion`.
- Khi update thành công, tăng version đúng một đơn vị và trả version đã cam kết.
- Khi không còn bản ghi khớp tiền điều kiện, trả `VERSION_CONFLICT`; không tự overwrite.
- Khi database lỗi, **ném lỗi hạ tầng đã chuẩn hóa** hoặc dùng kiểu lỗi application phù hợp; không trả `VERSION_CONFLICT` cho timeout.

Nếu đối tượng bị xóa sau lần đọc và trước lúc ghi, `UPDATE` sẽ ảnh hưởng 0 dòng. Port này chọn trả `VERSION_CONFLICT` để caller **đọc lại** và phát hiện trạng thái mới, thay vì suy đoán “đã bị xóa” từ 0 row. Một hợp đồng khác có thể phân loại sau một lần đọc mới, nhưng phải lưu ý tình huống race.

### 6.1. Vì sao giữ `learnerId` trong lệnh ghi?

Interactor đã kiểm tra quyền khi đọc, nhưng giữa lần đọc và ghi có thể xảy ra thay đổi. Bổ sung `learner_id = ...` vào điều kiện `UPDATE` làm adapter không cập nhật nhầm đối tượng khác nếu dữ liệu đổi chủ (tùy nghiệp vụ). Quan trọng hơn, một caller không thể chỉ dựa vào `planId` đã đoán được mà bỏ qua ranh giới người dùng.

Trong sản phẩm thật, bảo vệ quyền còn có thể dùng row-level security, tenant ID hoặc điều kiện policy khác; đây là **defense in depth**, không thay việc xác thực principal và authorization use case.

## 7. Use case: so sánh version trước, xác nhận lại tại điểm ghi

Application cung cấp một input port cho thao tác sửa kế hoạch. Mỗi command có `expectedVersion` — version của bản người dùng đã tải — cùng giá trị muốn đổi.

### 7.1. Hợp đồng hành vi của input port

```ts
// study-plan/application/change-study-plan.ts
export type ChangeStudyPlanCommand = Readonly<{
  planId: string;
  actorLearnerId: string; // do adapter xác thực cung cấp
  expectedVersion: number;
  weeklyTarget: number;
  note: string;
}>;

export type ChangeStudyPlanResult =
  | Readonly<{ kind: "UPDATED"; newVersion: number }>
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "VERSION_CONFLICT" }>
  | Readonly<{ kind: "VALIDATION_FAILED" }>
  | Readonly<{ kind: "INVALID_COMMAND" }>;

export interface ChangeStudyPlan {
  execute(
    command: ChangeStudyPlanCommand
  ): Promise<ChangeStudyPlanResult>;
}
```

Kết quả có thể được dùng bởi HTTP, CLI hoặc một UI adapter khác. `VERSION_CONFLICT` không đồng nghĩa với HTTP 409/412; đó là **mã kết quả ở application** để lớp giao tiếp chọn cách trình bày.

### 7.2. Interactor không phụ thuộc vào SQL adapter

```ts
// study-plan/application/change-study-plan-interactor.ts
import {
  type ChangeStudyPlan,
  type ChangeStudyPlanCommand,
  type ChangeStudyPlanResult
} from "./change-study-plan";
import {
  reviseStudyPlanSettings,
  InvalidStudyPlanSettingsError
} from "../domain/study-plan";
import {
  type StudyPlanStore
} from "./ports/study-plan-store";

export class ChangeStudyPlanInteractor implements ChangeStudyPlan {
  constructor(private readonly store: StudyPlanStore) {}

  async execute(
    command: ChangeStudyPlanCommand
  ): Promise<ChangeStudyPlanResult> {
    if (typeof command.planId !== "string" ||
        typeof command.actorLearnerId !== "string" ||
        !command.planId.trim() ||
        !command.actorLearnerId.trim() ||
        !Number.isSafeInteger(command.expectedVersion) ||
        command.expectedVersion < 0 ||
        typeof command.note !== "string" ||
        typeof command.weeklyTarget !== "number") {
      return { kind: "INVALID_COMMAND" };
    }

    const current = await this.store.findForLearner(
      command.planId,
      command.actorLearnerId
    );
    if (current === null) {
      // Không tiết lộ kế hoạch của người khác.
      return { kind: "NOT_FOUND" };
    }

    // Fail sớm với snapshot đã lỗi thời để không làm việc thừa.
    // Đây CHƯA phải kiểm tra quyết định tại điểm ghi.
    if (current.version !== command.expectedVersion) {
      return { kind: "VERSION_CONFLICT" };
    }

    let revised;
    try {
      revised = reviseStudyPlanSettings(
        command.weeklyTarget,
        command.note
      );
    } catch (error) {
      if (error instanceof InvalidStudyPlanSettingsError) {
        return { kind: "VALIDATION_FAILED" };
      }
      throw error;
    }

    // Kiểm tra version lần nữa, nguyên tử cùng lệnh UPDATE ở adapter.
    const receipt = await this.store.updateIfVersion({
      planId: command.planId,
      learnerId: command.actorLearnerId,
      expectedVersion: command.expectedVersion,
      weeklyTarget: revised.weeklyTarget,
      note: revised.note
    });

    if (receipt.kind === "VERSION_CONFLICT") {
      return { kind: "VERSION_CONFLICT" };
    }
    return { kind: "UPDATED", newVersion: receipt.newVersion };
  }
}
```

**Chỗ quan trọng nhất** là `updateIfVersion`. Hai request có thể cùng vượt qua phép kiểm tra `current.version === expectedVersion`. Nếu không có CAS ở repository, cả hai vẫn ghi đè. Việc kiểm tra version ở ứng dụng chỉ giúp **trả lỗi sớm** trong một số trường hợp; **bảo đảm đúng đắn nằm tại thao tác ghi nguyên tử**.

Use case chọn thứ tự: xác minh bản ghi và version trước, rồi validate nội dung. Vì vậy một command vừa lỗi thời vừa có giá trị `weeklyTarget` sai có thể nhận `VERSION_CONFLICT` trước. Đây là lựa chọn hành vi được test; một sản phẩm khác có thể ưu tiên validation, miễn kết quả được quy định nhất quán.

### 7.3. Tại sao không tự động đổi `expectedVersion` rồi ghi lại?

Người dùng B gửi mục tiêu 2 dựa trên dữ liệu v4. Trong lúc đó A đã đổi mục tiêu thành 5 ở v5. Nếu interactor tự nhận v5 rồi lập tức ghi 2 với expectedVersion=5, hệ thống **không còn phát hiện ý định của người dùng B dựa trên dữ liệu cũ**; nó chỉ hợp thức hóa một lần ghi đè.

Với thao tác **sửa bằng tay**, thường nên trả conflict để người dùng xem thông tin mới và quyết định cách áp dụng. Retry tự động chỉ an toàn khi command có semantics rõ (ví dụ “tăng số lượt xem đúng một đơn vị” trong một giới hạn cho phép), có thể tính lại trên snapshot mới mà không làm sai ý định.

## 8. Persistence adapter: CAS phải nằm trong một lệnh nguyên tử

Một cơ sở dữ liệu quan hệ có thể thực hiện optimistic locking bằng cách đặt version trong mệnh đề `WHERE`.

### 8.1. Schema minh họa

```sql
-- Minh họa với PostgreSQL; không phải migration chạy tự động.
CREATE TABLE study_plans (
    plan_id       TEXT PRIMARY KEY,
    learner_id    TEXT NOT NULL,
    weekly_target INTEGER NOT NULL CHECK (weekly_target BETWEEN 1 AND 7),
    note          TEXT NOT NULL,
    version       INTEGER NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE INDEX study_plans_owner_idx
    ON study_plans (learner_id);
```

Giới hạn `INTEGER` phục vụ ví dụ. Hệ thống tồn tại lâu hoặc có tốc độ cập nhật rất cao cần thiết kế tránh tràn số, có thể dùng `BIGINT`/opaque token và mapper tương ứng. Với TypeScript, nếu dùng PostgreSQL `BIGINT` trả về chuỗi, **không ép bất kỳ số 64-bit nào sang `number`** mà không kiểm tra an toàn số nguyên.

Điều kiện `CHECK` ở database là một lớp bảo vệ dữ liệu; domain vẫn phải xác minh chính sách. SQL adapter không thay domain quyết định mục tiêu học được phép là bao nhiêu.

### 8.2. Phép ghi nguyên tử đúng

```sql
UPDATE study_plans
SET
    weekly_target = $1,
    note = $2,
    version = version + 1
WHERE
    plan_id = $3
    AND learner_id = $4
    AND version = $5
RETURNING version;
```

Tham số lần lượt là `weeklyTarget`, `note`, `planId`, `learnerId` và **expectedVersion**. Chúng phải được bind bằng parameterized query, không nối chuỗi SQL từ HTTP input.

Khi câu lệnh trả một dòng, update đã khớp version và version mới là giá trị DB trả về. Khi không có dòng nào, **không thực hiện cập nhật**; adapter trả `VERSION_CONFLICT` theo contract, để caller đọc lại nếu muốn xác định bản ghi đã bị xóa hay đã đổi.

### 8.3. Adapter TypeScript minh họa PostgreSQL

```ts
// study-plan/adapters/persistence/postgres-study-plan-store.ts
import {
  type StudyPlanStore,
  type UpdateIfVersionInput,
  type ConditionalUpdateReceipt
} from "../../application/ports/study-plan-store";
import {
  type StudyPlanSnapshot
} from "../../domain/study-plan";

type PlanRow = Readonly<{
  plan_id: string;
  learner_id: string;
  weekly_target: number;
  note: string;
  version: number;
}>;

type VersionRow = Readonly<{ version: number }>;

// Đây là hợp đồng driver nội bộ của adapter, KHÔNG thuộc application.
interface SqlClient {
  query<T>(
    sql: string,
    values: readonly unknown[]
  ): Promise<Readonly<{ rows: readonly T[] }>>;
}

export class PostgresStudyPlanStore implements StudyPlanStore {
  constructor(private readonly db: SqlClient) {}

  async findForLearner(
    planId: string,
    learnerId: string
  ): Promise<StudyPlanSnapshot | null> {
    const result = await this.db.query<PlanRow>(
      "SELECT plan_id, learner_id, weekly_target, note, version " +
      "FROM study_plans WHERE plan_id = $1 AND learner_id = $2",
      [planId, learnerId]
    );
    const row = result.rows[0];
    if (!row) return null;
    if (!Number.isSafeInteger(row.version) || row.version < 0) {
      throw new Error("Invalid version returned by storage");
    }
    return {
      planId: row.plan_id,
      learnerId: row.learner_id,
      weeklyTarget: row.weekly_target,
      note: row.note,
      version: row.version
    };
  }

  async updateIfVersion(
    input: UpdateIfVersionInput
  ): Promise<ConditionalUpdateReceipt> {
    const result = await this.db.query<VersionRow>(
      "UPDATE study_plans " +
      "SET weekly_target = $1, note = $2, version = version + 1 " +
      "WHERE plan_id = $3 AND learner_id = $4 AND version = $5 " +
      "RETURNING version",
      [
        input.weeklyTarget, input.note,
        input.planId, input.learnerId, input.expectedVersion
      ]
    );

    const row = result.rows[0];
    if (!row) return { kind: "VERSION_CONFLICT" };
    if (!Number.isSafeInteger(row.version)) {
      throw new Error("Invalid updated version returned by storage");
    }
    return { kind: "UPDATED", newVersion: row.version };
  }
}
```

**Giới hạn của đoạn mã:** `SqlClient` đại diện client SQL được triển khai ở ngoài. Một driver thật có thể trả dữ liệu chưa được validate ở runtime, có quy tắc chuyển kiểu `INTEGER/BIGINT` riêng và ném lỗi kết nối/transaction riêng. Production adapter cần xác minh schema và **chuẩn hóa lỗi hạ tầng** thay vì để message của driver tràn vào HTTP response.

Nếu cơ sở dữ liệu/ORM không hỗ trợ `RETURNING`, có thể sử dụng số dòng bị ảnh hưởng hoặc API CAS tương đương, bảo đảm cả điều kiện và thao tác ghi được thực hiện nguyên tử. Không thay bằng `SELECT version` rồi một `UPDATE` vô điều kiện tách rời.

### 8.4. Cách làm sai: kiểm tra trước rồi ghi

```ts
// PHẢN VÍ DỤ: hai request có thể đều vượt qua if.
const plan = await db.findById(planId);
if (plan.version !== expectedVersion) {
  throw new Error("Conflict");
}
await db.updateWithoutVersionCondition(planId, newSettings);
```

Ngay sau câu `if`, request khác vẫn có thể ghi version mới. Không có check tại điểm ghi, đoạn này vẫn bị **time-of-check-to-time-of-use race**. Cách sửa là một lệnh CAS, hoặc một transaction với isolation/lock đủ để bảo vệ điều kiện, được kiểm thử dưới concurrent workload.

### 8.5. Một câu UPDATE có cần explicit transaction không?

Một lệnh `UPDATE ... WHERE version = ... RETURNING` trên một bảng thường đã được database thực hiện như một đơn vị nguyên tử. Nhưng nếu use case cần:

- Sửa kế hoạch.
- Ghi bản ghi lịch sử thay đổi.
- Ghi sự kiện vào bảng outbox.

thì **cả ba phải nằm trong cùng transaction** nếu contract yêu cầu cùng commit/rollback. CAS vẫn nằm trong transaction đó; không ghi outbox trước khi biết CAS thành công.

## 9. Đường đi khi hai request cùng phiên bản

```mermaid
sequenceDiagram
    participant A as Thiết bị A
    participant B as Thiết bị B
    participant UC as Use case
    participant DB as SQL store
    A->>UC: Sửa thành 5, expected=4
    B->>UC: Sửa thành 2, expected=4
    UC->>DB: UPDATE ... WHERE version=4 (A)
    DB-->>UC: 1 row, newVersion=5
    UC-->>A: UPDATED, version=5
    UC->>DB: UPDATE ... WHERE version=4 (B)
    DB-->>UC: 0 row
    UC-->>B: VERSION_CONFLICT
    B->>UC: GET kế hoạch mới
    UC->>DB: SELECT current
    DB-->>UC: weeklyTarget=5, version=5
    UC-->>B: Hiển thị bản mới và lựa chọn
```

Trình tự cụ thể của request nào thắng **không được bảo đảm**. Nếu B ghi trước, B thành công và A conflict. Điều bảo đảm là **hai phép ghi cùng expectedVersion không thể cùng xác nhận thành công với một bản ghi được CAS đúng**.

**Đặc biệt:** DB có thể tự khóa hàng hoặc kiểm tra MVCC khi thực hiện câu lệnh; ứng dụng không được suy ra rằng mọi thao tác song song đều chạy tuần tự theo thứ tự đến HTTP server. Test concurrency phải kiểm kết quả **theo tập hợp** (một thành công, một xung đột), không áp đặt request A chắc chắn thắng.

## 10. HTTP API: dùng version hoặc If-Match để truyền tiền điều kiện

Một HTTP API có thể nhận `expectedVersion` trong JSON body, nhưng cũng có thể sử dụng **HTTP conditional request** với `ETag` và `If-Match`. Biểu diễn phổ biến:

```http
GET /study-plans/plan-17

HTTP/1.1 200 OK
ETag: "plan-17-v4"
Content-Type: application/json

{"planId":"plan-17","weeklyTarget":3,"note":"Ôn lại Dependency Rule","version":4}
```

Sau khi người dùng sửa:

```http
PATCH /study-plans/plan-17
If-Match: "plan-17-v4"
Content-Type: application/json

{"weeklyTarget":5,"note":"Học đều 5 ngày"}
```

Khi update thành công, server có thể trả `204 No Content` với `ETag: "plan-17-v5"`. Nếu phiên bản đã đổi trước lúc ghi, một API dùng `If-Match` thường trả **412 Precondition Failed**. Nếu API yêu cầu tiền điều kiện nhưng client không gửi, có thể trả **428 Precondition Required**. Nếu không dùng HTTP conditional headers mà truyền version theo command, **409 Conflict** là một lựa chọn phổ biến cho xung đột trạng thái.

**Quan trọng về ETag:** `If-Match` sử dụng **strong comparison**. Không dùng weak ETag như `W/"plan-17-v4"` để bảo vệ ghi. ETag mạnh chỉ được sinh như ví dụ nếu nó thực sự thay đổi khi representation liên quan thay đổi; nếu GET response còn biến đổi theo locale/dữ liệu ngoài version, cần thiết kế validator phù hợp. Không coi việc thêm dấu ngoặc kép vào chuỗi version là đủ để đạt ngữ nghĩa strong validator của HTTP.

### 10.1. Controller không được tin ETag của resource khác

Khi giải mã `If-Match`, phải xác minh token thuộc về **đúng đối tượng được sửa**, đúng định dạng và version an toàn. Không lấy token của `plan-99` rồi dùng version của nó để sửa `plan-17`.

```ts
// study-plan/adapters/http/study-plan-controller.ts
import {
  type ChangeStudyPlan
} from "../../application/change-study-plan";

type HttpPatchRequest = Readonly<{
  principal: Readonly<{ learnerId: string }> | null;
  planIdParam: unknown;
  ifMatch: unknown;
  body: unknown;
}>;

type HttpReply = Readonly<{
  statusCode: number;
  headers?: Readonly<Record<string, string>>;
  body?: unknown;
}>;

function etag(planId: string, version: number): string {
  return '"' + planId + '-v' + version + '"';
}

function parseVersionFromIfMatch(
  value: unknown,
  planId: string
): number | null {
  if (typeof value !== "string") return null;
  const prefix = '"' + planId + '-v';
  if (!value.startsWith(prefix) || !value.endsWith('"')) {
    return null;
  }
  const digits = value.slice(prefix.length, -1);
  if (!/^(0|[1-9][0-9]*)$/.test(digits)) return null;
  const version = Number(digits);
  return Number.isSafeInteger(version) ? version : null;
}

function parsePatchBody(value: unknown):
  Readonly<{ weeklyTarget: number; note: string }> | null {
  if (typeof value !== "object" ||
      value === null || Array.isArray(value)) {
    return null;
  }
  const fields = value as Record<string, unknown>;
  if (typeof fields.weeklyTarget !== "number" ||
      typeof fields.note !== "string") {
    return null;
  }
  return {
    weeklyTarget: fields.weeklyTarget,
    note: fields.note
  };
}

export class StudyPlanController {
  constructor(private readonly useCase: ChangeStudyPlan) {}

  async patch(request: HttpPatchRequest): Promise<HttpReply> {
    if (request.principal === null) {
      return { statusCode: 401, body: { error: "unauthenticated" } };
    }
    const planId = request.planIdParam;
    if (typeof planId !== "string" ||
        !/^[A-Za-z0-9_-]{1,64}$/.test(planId)) {
      return { statusCode: 400, body: { error: "invalid_plan_id" } };
    }
    if (request.ifMatch === undefined) {
      return { statusCode: 428, body: { error: "version_required" } };
    }
    const expectedVersion = parseVersionFromIfMatch(
      request.ifMatch, planId
    );
    if (expectedVersion === null) {
      return { statusCode: 400, body: { error: "invalid_if_match" } };
    }
    const input = parsePatchBody(request.body);
    if (input === null) {
      return { statusCode: 400, body: { error: "invalid_body" } };
    }

    const result = await this.useCase.execute({
      planId,
      actorLearnerId: request.principal.learnerId,
      expectedVersion,
      weeklyTarget: input.weeklyTarget,
      note: input.note
    });

    switch (result.kind) {
      case "UPDATED":
        return {
          statusCode: 204,
          headers: { ETag: etag(planId, result.newVersion) }
        };
      case "VERSION_CONFLICT":
        return { statusCode: 412, body: { error: "version_conflict" } };
      case "NOT_FOUND":
        return { statusCode: 404, body: { error: "plan_not_found" } };
      case "VALIDATION_FAILED":
        return { statusCode: 422, body: { error: "invalid_study_plan" } };
      case "INVALID_COMMAND":
        return { statusCode: 400, body: { error: "invalid_command" } };
    }
  }
}
```

Đoạn controller minh họa đường ánh xạ, không triển khai đầy đủ HTTP framework. Adapter thật phải kiểm tra authentication middleware, Content-Type, body size, các header trùng/đa giá trị và đảm bảo GET dùng **cùng quy tắc validator**; không nhận trực tiếp principal từ client JSON. Nếu server trả 204, **không gửi response body**.

### 10.2. Conflict response nên cho người dùng làm gì?

Thay vì “Có lỗi, hãy thử lại” chung chung, UI có thể thông báo:

> “Kế hoạch đã được cập nhật trên thiết bị khác. Hãy xem phiên bản mới trước khi lưu lại thay đổi.”

Kênh HTTP có thể trả 412 cùng mã `version_conflict`. Client tải GET mới, so sánh hai bản và cho người dùng chọn giữ thay đổi nào. Không bắt người dùng đoán dữ liệu nào đã mất.

Nếu muốn gửi snapshot mới ngay trong response conflict, phải bảo đảm kiểm tra lại quyền và biết snapshot có thể tiếp tục đổi giữa lúc truy vấn và phản hồi. Trả mã conflict đơn giản rồi yêu cầu GET lại thường dễ làm đúng hơn.

## 11. Unit test use case: bảo vệ hợp đồng version mà không cần database

Ta kiểm thử application bằng một fake `StudyPlanStore`. Fake cho phép điều khiển snapshot đã đọc, ghi nhận số lần thử ghi và giả lập một xung đột xảy ra **sau khi use case đã đọc version hợp lệ**.

### 11.1. Fake store có điều kiện version

```ts
// study-plan/application/change-study-plan-interactor.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { ChangeStudyPlanInteractor } from
  "./change-study-plan-interactor";
import {
  type StudyPlanStore,
  type UpdateIfVersionInput,
  type ConditionalUpdateReceipt
} from "./ports/study-plan-store";
import { type StudyPlanSnapshot } from
  "../domain/study-plan";

class FakeStudyPlanStore implements StudyPlanStore {
  current: StudyPlanSnapshot | null = {
    planId: "plan-17",
    learnerId: "learner-7",
    weeklyTarget: 3,
    note: "Bản cũ",
    version: 4
  };

  writes = 0;
  conflictAtWrite = false;

  async findForLearner(
    planId: string,
    learnerId: string
  ): Promise<StudyPlanSnapshot | null> {
    const current = this.current;
    if (!current ||
        current.planId !== planId ||
        current.learnerId !== learnerId) {
      return null;
    }
    return { ...current };
  }

  async updateIfVersion(
    input: UpdateIfVersionInput
  ): Promise<ConditionalUpdateReceipt> {
    this.writes++;
    const current = this.current;
    if (this.conflictAtWrite || !current ||
        current.planId !== input.planId ||
        current.learnerId !== input.learnerId ||
        current.version !== input.expectedVersion) {
      return { kind: "VERSION_CONFLICT" };
    }
    this.current = {
      ...current,
      weeklyTarget: input.weeklyTarget,
      note: input.note,
      version: current.version + 1
    };
    return {
      kind: "UPDATED",
      newVersion: this.current.version
    };
  }
}

const command = {
  planId: "plan-17",
  actorLearnerId: "learner-7",
  expectedVersion: 4,
  weeklyTarget: 5,
  note: "Học 5 ngày"
} as const;
```

Fake có logic CAS trong bộ nhớ để hỗ trợ unit test, **không chứng minh DB thật atomic**. Việc `conflictAtWrite` cho phép tạo một xung đột sau bước đọc để xác minh interactor không bỏ qua kết quả của port.

### 11.2. Cập nhật đúng phiên bản thành công

```ts
test("version khớp thì lưu giá trị và trả version mới", async () => {
  const store = new FakeStudyPlanStore();
  const result = await new ChangeStudyPlanInteractor(store)
    .execute(command);

  assert.deepEqual(result, { kind: "UPDATED", newVersion: 5 });
  assert.equal(store.writes, 1);
  assert.equal(store.current?.weeklyTarget, 5);
  assert.equal(store.current?.note, "Học 5 ngày");
  assert.equal(store.current?.version, 5);
});
```

Test này bảo vệ ngữ nghĩa mà caller mong đợi: nếu không có thay đổi đồng thời, đúng một cập nhật được cam kết và version tăng.

### 11.3. Snapshot đã cũ phải bị từ chối trước khi ghi

```ts
test("expectedVersion cũ không gọi thao tác ghi", async () => {
  const store = new FakeStudyPlanStore();
  store.current = { ...store.current!, version: 5 };

  const result = await new ChangeStudyPlanInteractor(store)
    .execute(command);

  assert.deepEqual(result, { kind: "VERSION_CONFLICT" });
  assert.equal(store.writes, 0);
  assert.equal(store.current.weeklyTarget, 3);
});
```

Điều này kiểm tra **đường phát hiện sớm**. Nhưng nếu chỉ có test này, người học có thể vô tình triển khai `UPDATE` không có `WHERE version` và vẫn thấy test xanh. Phải kiểm thêm trường hợp xung đột sau đọc.

### 11.4. Thay đổi xảy ra sau lúc đọc vẫn không được báo thành công

```ts
test("CAS báo conflict sau khi đọc thì interactor trả conflict", async () => {
  const store = new FakeStudyPlanStore();
  store.conflictAtWrite = true;
  const result = await new ChangeStudyPlanInteractor(store)
    .execute(command);

  assert.deepEqual(result, { kind: "VERSION_CONFLICT" });
  assert.equal(store.writes, 1);
  assert.equal(store.current?.weeklyTarget, 3);
  assert.equal(store.current?.version, 4);
});
```

Test này khẳng định application **tin kết quả từ kiểm tra tại điểm ghi**, không chỉ tin snapshot đã đọc.

### 11.5. Sai quy tắc và không có quyền có kết quả riêng

```ts
test("mục tiêu ngoài khoảng 1-7 không được ghi", async () => {
  const store = new FakeStudyPlanStore();
  const result = await new ChangeStudyPlanInteractor(store)
    .execute({ ...command, weeklyTarget: 9 });

  assert.deepEqual(result, { kind: "VALIDATION_FAILED" });
  assert.equal(store.writes, 0);
});

test("người khác không thể tìm/sửa kế hoạch này", async () => {
  const store = new FakeStudyPlanStore();
  const result = await new ChangeStudyPlanInteractor(store)
    .execute({
      ...command,
      actorLearnerId: "another-learner"
    });

  assert.deepEqual(result, { kind: "NOT_FOUND" });
  assert.equal(store.writes, 0);
});

test("expectedVersion âm bị từ chối trước truy cập ghi", async () => {
  const store = new FakeStudyPlanStore();
  const result = await new ChangeStudyPlanInteractor(store)
    .execute({ ...command, expectedVersion: -1 });

  assert.deepEqual(result, { kind: "INVALID_COMMAND" });
  assert.equal(store.writes, 0);
});
```

Các test không khởi động HTTP server, SQL driver hoặc transaction thật. Chúng kiểm **điều phối và phân loại kết quả của use case**, không phải concurrency của database.

## 12. Integration test: chứng minh CAS thật sự nguyên tử

### 12.1. Tại sao cần test với cơ sở dữ liệu thật?

Một fake trong JavaScript có thể thực hiện thao tác cập nhật tuần tự và không bộc lộ lịch sử khóa/MVCC của DB. Một SQL adapter có thể triển khai sai:

```sql
-- PHẢN VÍ DỤ: version đọc ở bước trước không được kiểm tại điểm ghi.
UPDATE study_plans
SET weekly_target = $1, version = version + 1
WHERE plan_id = $2;
```

Unit test use case có thể không phát hiện thiếu điều kiện `AND version = $3`. Integration test phải dùng chính SQL adapter, database và transaction isolation được triển khai.

### 12.2. Kịch bản test cạnh tranh

**Arrange:**

1. Tạo `plan-17` thuộc `learner-7`, version 4, mục tiêu 3.
2. Chuẩn bị **hai connection riêng** hoặc hai transaction có thể chạy đồng thời.
3. Cả hai request dùng `expectedVersion = 4`, một request muốn 5 ngày, request còn lại muốn 2 ngày.
4. Dùng barrier/test synchronization nếu cần để cả hai sẵn sàng ghi, không phụ thuộc vào thời điểm chạy máy.

**Act:** cho hai lệnh `updateIfVersion` chạy gần như đồng thời.

**Assert:**

- Có **đúng một** kết quả `UPDATED`.
- Có **đúng một** kết quả `VERSION_CONFLICT` (theo contract adapter và cấu hình retry của ví dụ).
- Database có version 5, không phải 6.
- Giá trị cuối là 5 **hoặc** 2, đúng giá trị của request đã thắng.
- Không có trạng thái trung gian/ghi đè sau khi cả hai trả kết quả.

```ts
// Pseudo integration test — dbFixture và realStore là test harness
// của dự án, không phải hàm có sẵn của Node.js.
test("hai CAS cùng version chỉ một commit", async () => {
  await dbFixture.resetPlan({
    planId: "plan-17",
    learnerId: "learner-7",
    weeklyTarget: 3,
    note: "Bản cũ",
    version: 4
  });

  const payload = {
    planId: "plan-17",
    learnerId: "learner-7",
    expectedVersion: 4,
    note: "Đồng thời"
  };
  const [a, b] = await Promise.all([
    realStoreA.updateIfVersion({ ...payload, weeklyTarget: 5 }),
    realStoreB.updateIfVersion({ ...payload, weeklyTarget: 2 })
  ]);

  const kinds = [a.kind, b.kind].sort();
  assert.deepEqual(kinds, ["UPDATED", "VERSION_CONFLICT"]);

  const latest = await dbFixture.readPlan("plan-17");
  assert.equal(latest.version, 5);
  assert.ok([2, 5].includes(latest.weeklyTarget));
});
```

Đoạn test là **minh họa cấu trúc**, không phải test chạy ngay vì cần DB fixture, hai repository/connection và môi trường tạo concurrency thật. Test còn nên lặp nhiều lần với fresh row, test rollback, lỗi mạng và đường đi của ứng dụng sau conflict. Không phụ thuộc vào việc request A luôn thắng.

### 12.3. Race khác cần kiểm tra

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Hai update cùng expected version | Một thành công, một conflict; không mất update |
| Update và delete cùng lúc | Không sửa nhầm bản ghi đã bị xóa; phân loại theo contract |
| Update ở thời điểm version sắp tràn | Không silently wrap sang số cũ |
| SQL timeout trong lúc commit | Không giả định thất bại tuyệt đối; có cơ chế đối soát |
| Sửa ghi chú nhưng giữ mục tiêu cũ | Version vẫn tăng nếu contract quy định mọi chỉnh sửa được chấp nhận |
| Cập nhật nhiều field cùng lúc | Không để chỉ một field commit khi field kia thất bại |
| Script quản trị hoặc job nền | Các đường ghi khác cũng duy trì/tăng version |
| Data read từ replica chậm | Không được coi snapshot cũ là nguồn quyết định ghi cuối cùng |

Những test này nên được kiểm trong môi trường DB cùng loại/phiên bản/isolation thực tế của hệ thống. SQLite in-memory, mock ORM hoặc một thư viện fake không tương đương với concurrency của production PostgreSQL/MySQL/SQL Server.

## 13. Xử lý xung đột: trả về người dùng, merge hay retry?

Không có một chiến lược retry đúng cho mọi use case. Cách xử lý phụ thuộc **ý nghĩa của thao tác**.

### 13.1. Với chỉnh sửa chủ ý của con người, ưu tiên phản hồi xung đột

Thiết bị A tăng mục tiêu từ 3 lên 5. Thiết bị B, dựa trên v4, chọn 2 vì chuẩn bị đi công tác. Nếu B conflict, tự đọc v5 rồi áp lại giá trị 2 sẽ khiến lựa chọn mới nhất của A mất đi mà không ai được thông báo.

Luồng an toàn:

1. Server trả `VERSION_CONFLICT`/HTTP 412.
2. UI giữ lại nội dung người dùng B đã nhập, **không xóa form**.
3. UI tải snapshot mới nhất và hiển thị khác biệt v4 vs v5.
4. Người dùng B quyết định giữ mục tiêu 5, đổi thành 2 trên bản mới hay kết hợp các field độc lập.
5. Nếu chọn lưu lại, gửi **yêu cầu mới với expectedVersion = 5** sau khi đã hiểu thay đổi.

Đây là **quyết định mới của người dùng**, không phải retry ngầm của request cũ.

### 13.2. Có thể tự merge khi nào?

Hai người chỉnh **hai field khác nhau**: A đổi ghi chú, B đổi số ngày. Nếu sản phẩm có hợp đồng patch theo field và biết các field độc lập, có thể thiết kế merge:

- Lấy bản gốc v4, bản hiện tại v5 và thay đổi B.
- Tính diff ở mức field, xác định có cùng chỉnh một field không.
- Nếu không xung đột về ngữ nghĩa, áp dụng thay đổi B lên bản v5 qua **CAS mới**.
- Nếu A và B cùng sửa một field hoặc invariant liên quan nhiều field, yêu cầu người dùng xử lý.

**Không thể suy ra an toàn từ việc “hai giá trị khác nhau”**. Hai field có thể phụ thuộc nhau về nghiệp vụ; ví dụ giờ bắt đầu và giờ kết thúc phải giữ trật tự. Nếu có invariant liên field, domain phải kiểm tra lại kết quả merge.

### 13.3. Khi nào retry tự động hợp lý?

Một command có semantics **độc lập với snapshot cũ** có thể retry sau khi đọc lại, ví dụ:

- “Đánh dấu bài học X đã hoàn thành”, với ràng buộc idempotency và ghi tiến độ hợp lệ.
- “Tăng bộ đếm một đơn vị”, nếu mỗi request có ID duy nhất để không đếm trùng sau timeout.
- “Thêm một tag chưa có”, nếu cấu trúc tập hợp và invariant cho phép.

Mẫu retry phải có giới hạn:

```text
for attempt in 1..MAX_ATTEMPTS:
    snapshot = read_latest()
    decision = domain_decide(snapshot, original_intent)
    if decision is business_rejection:
        return rejection
    receipt = CAS(snapshot.version, decision.new_state)
    if receipt is UPDATED:
        return success
    if receipt is VERSION_CONFLICT:
        continue (bounded, optionally backoff)
return conflict_or_busy
```

Đây là **pseudocode**, không áp dụng máy móc cho giao dịch thanh toán hoặc thao tác không idempotent. Sau mỗi conflict, phải **đọc lại và đánh giá lại domain invariant**, không chỉ đổi version rồi replay một state cũ. Cần giới hạn số lần, tránh retry storm và có metrics conflict.

### 13.4. Phân biệt retry do version với retry do lỗi hạ tầng

| Tình huống | Có biết commit thành công? | Hướng xử lý |
| --- | --- | --- |
| CAS trả 0 dòng theo hợp đồng | Biết update **không** áp dụng | Trả conflict hoặc retry có giới hạn sau khi đọc lại |
| Transaction rollback được xác nhận | Biết thay đổi trong transaction không commit | Có thể retry nếu operation an toàn theo contract |
| Database timeout trước khi gửi lệnh | Chưa thực thi lệnh, tùy xác nhận cụ thể | Chính sách retry kết nối phù hợp |
| Mất phản hồi sau khi gửi COMMIT | Có thể đã commit | Không gửi lại tác dụng phụ mù quáng; đối soát/idempotency |
| Serialization/deadlock bị DB từ chối | Transaction thường rollback theo đặc tính lỗi | Retry **toàn bộ transaction** nếu an toàn và được kiểm soát |

Không nên biến lỗi mạng thành `VERSION_CONFLICT` để “đơn giản hóa” API. Hai lỗi yêu cầu chiến lược khôi phục khác nhau.

### 13.5. Backoff và công bằng

Khi nhiều request cùng sửa một bản ghi nóng, tất cả retry ngay lập tức có thể tạo thêm tranh chấp. Một chiến lược có thể dùng:

- Số lần tối đa thấp, ví dụ 2–3 đối với một workflow phù hợp.
- Backoff và jitter để giảm thundering herd.
- Hạn chế retry những lời gọi có tác dụng phụ không bù trừ được.
- Metrics xung đột và thời gian chờ để nhận diện thiết kế aggregate quá nóng.

Các con số chỉ là ví dụ. Hệ thống cần chọn theo SLO, độ trễ, tần suất xung đột và tính chất nghiệp vụ, không hardcode một chính sách retry chung cho mọi use case.

## 14. Giao dịch nhiều bước: version, lịch sử và outbox phải cùng commit

Trở lại use case sửa kế hoạch học. Sản phẩm yêu cầu thêm:

1. Cập nhật mục tiêu và ghi chú.
2. Lưu nhật ký thay đổi có version trước/sau.
3. Ghi một sự kiện `StudyPlanChanged` vào outbox để hệ thống nhắc lịch học gửi thông báo sau đó.

Nếu ba thao tác thực hiện riêng:

```text
UPDATE plan (commit)
INSERT audit log (fail)
INSERT outbox (chưa chạy)
```

thì kế hoạch đã đổi nhưng không có lịch sử hoặc sự kiện cần phát. Nếu contract yêu cầu cả ba đi cùng nhau, cần một **transaction tại cùng nguồn lưu trữ**.

### 14.1. Transaction không được đánh mất CAS

```sql
BEGIN;

-- Nếu không cập nhật được dòng nào thì ROLLBACK;
-- kiểm tra số dòng trong application/transaction runner.
UPDATE study_plans
SET weekly_target = $1,
    note = $2,
    version = version + 1
WHERE plan_id = $3
  AND learner_id = $4
  AND version = $5
RETURNING version;

-- CHỈ thực hiện hai lệnh sau nếu UPDATE trả một dòng.
INSERT INTO study_plan_change_history
  (plan_id, from_version, to_version, weekly_target, note)
VALUES ($3, $5, $6, $1, $2);

INSERT INTO outbox_events
  (event_id, aggregate_id, aggregate_version, event_type, payload_json)
VALUES ($7, $3, $6, 'StudyPlanChanged', $8);

COMMIT;
```

Đây là **minh họa điều phối SQL**, không phải một script chạy nguyên vẹn: biến `$6` là version thực tế từ `RETURNING`, `$7` là event ID được sinh theo quy ước, `$8` là JSON đã serialize; các bảng lịch sử/outbox phải được tạo riêng. Code phải **rẽ nhánh và rollback nếu UPDATE trả 0 dòng**, rồi chỉ return `UPDATED` **sau khi COMMIT thành công**.

Một API transaction bên adapter có thể tổ chức như sau:

```ts
// Pseudocode kỹ thuật trong persistence adapter.
async function savePlanAndOutbox(
  db: TransactionalSqlClient,
  input: UpdateIfVersionInput
): Promise<ConditionalUpdateReceipt> {
  return db.transaction(async (tx) => {
    const updated = await tx.casUpdateStudyPlan(input);
    if (updated === null) {
      // Không có state change; transaction helper sẽ kết thúc
      // mà không ghi history/outbox.
      return { kind: "VERSION_CONFLICT" } as const;
    }

    await tx.insertChangeHistory({
      planId: input.planId,
      fromVersion: input.expectedVersion,
      toVersion: updated.newVersion,
      weeklyTarget: input.weeklyTarget,
      note: input.note
    });

    await tx.insertOutbox({
      eventId: newEventId(),
      aggregateId: input.planId,
      aggregateVersion: updated.newVersion,
      eventType: "StudyPlanChanged"
    });

    return { kind: "UPDATED", newVersion: updated.newVersion } as const;
  });
}
```

Các tên `TransactionalSqlClient`, `casUpdateStudyPlan` và `newEventId` là **pseudocode API nội bộ của adapter**, không phải thư viện tiêu chuẩn. Transaction runner phải cam kết thành công trước khi trả result. Nếu callback hoàn tất nhưng COMMIT thất bại hoặc phản hồi mất, không thể tuyên bố `UPDATED`.

### 14.2. Transactional outbox giải quyết điều gì?

Outbox bảo đảm **trạng thái nghiệp vụ và bản ghi ý định phát event** được lưu cùng transaction của một database. Một worker/publisher độc lập gửi event ra broker sau commit.

Điều nó **không** bảo đảm:

- Không tự tạo transaction nguyên tử giữa DB và broker.
- Không tự bảo đảm broker/consumer xử lý mỗi event đúng một lần.
- Không tự thay thế cơ chế dedup/idempotency ở consumer.

Publisher có thể gửi thành công rồi mất phản hồi, dẫn đến gửi lại cùng event. Consumer cần xác định event ID đã xử lý hoặc áp dụng thao tác idempotent.

### 14.3. Không giữ transaction trong lúc gọi dịch vụ chậm

Không nên giữ một transaction DB rồi gọi email, SMS hoặc API thanh toán không biết thời gian phản hồi. Điều đó kéo dài lock, làm tăng xung đột và tạo tình huống phải rollback dữ liệu sau khi hệ thống ngoài đã có side effect.

Đối với side effect sau commit, hãy dùng outbox/workflow có trạng thái và khả năng đối soát. Với nhiều hệ thống cần phối hợp, cân nhắc saga hoặc process manager theo yêu cầu; optimistic version của một bảng không giải quyết distributed consistency.

## 15. Giới hạn: optimistic locking một bản ghi chưa ngăn mọi anomaly

### 15.1. Write skew trên hai bản ghi độc lập

Một khóa học có hai người điều phối A và B. Chính sách yêu cầu **luôn có ít nhất một người điều phối đang hoạt động**.

Hai admin cùng xem trạng thái A=active, B=active. Admin X tắt A; admin Y tắt B. Nếu mỗi người chỉ CAS trên **bản ghi người điều phối riêng**, cả hai có thể thành công vì version của A không đụng version của B. Kết quả cuối cùng: không còn ai hoạt động.

```mermaid
sequenceDiagram
    participant X as Admin X
    participant Y as Admin Y
    participant DB as Database
    X->>DB: Đọc A=active, B=active
    Y->>DB: Đọc A=active, B=active
    X->>DB: CAS tắt A, WHERE version_A=1
    DB-->>X: Thành công
    Y->>DB: CAS tắt B, WHERE version_B=1
    DB-->>Y: Thành công
    Note over DB: Còn 0 người điều phối active!
```

Đây là **write skew**: hai transaction thay đổi hai dòng khác nhau nhưng dựa trên một điều kiện chung. CAS của từng dòng không đủ để giữ invariant liên dòng.

Các hướng thiết kế:

1. **Đưa invariant vào một aggregate/điểm phối hợp chung** có version (ví dụ roster version cho cả nhóm điều phối), rồi CAS ở đó.
2. Sử dụng **transaction isolation/lock** thích hợp khi đọc và cập nhật các dòng tham gia invariant.
3. Với DB hỗ trợ và thiết kế phù hợp, dùng **serializable isolation** và retry toàn bộ transaction sau lỗi serialization. Serializable bảo vệ kết quả tương đương một thứ tự tuần tự của các transaction; việc chọn cách đọc/ghi và xử lý lỗi serialization vẫn phải đúng.
4. Dùng constraint/trigger đặc thù nếu có thể biểu diễn invariant tại database và đã kiểm thử.

Không có giải pháp nào nên được áp dụng theo thói quen cho mọi bài toán. Ranh giới aggregate và transaction phải được chọn theo **invariant cần giữ**, không chỉ theo sơ đồ entity.

### 15.2. Phân bổ chỗ học là một invariant có contention cao

Giả sử khóa học còn đúng một chỗ, hai học viên cùng đăng ký. Nếu mỗi request chỉ tạo một bản ghi enrollment mới với version riêng, hai thao tác có thể thành công và vượt capacity.

Một thiết kế thường cần **counter/capacity có thẩm quyền**, kiểm tra và tăng nguyên tử:

```sql
UPDATE course_offerings
SET enrolled_count = enrolled_count + 1,
    version = version + 1
WHERE offering_id = $1
  AND version = $2
  AND enrolled_count < capacity
RETURNING enrolled_count, version;
```

Sau đó, trong **cùng transaction**, tạo bản ghi enrollment và outbox. Nếu insert enrollment lỗi hoặc unique constraint phát hiện cùng học viên đã đăng ký, **rollback cả việc tăng count**; không được “mất một chỗ” vì một request trùng.

Không có dòng được cập nhật có thể do:

- Version đã thay đổi.
- Khóa hết chỗ.
- Khóa đã bị xóa.

Không được ánh xạ cả ba thành `COURSE_FULL` mà không có bằng chứng. Có thể đọc lại theo workflow để phân loại; việc đọc lại cũng có thể gặp thay đổi đồng thời, nên kết quả cuối phải được mô tả cẩn thận.

### 15.3. Phantom và predicate-based invariants

Khi quy tắc nói “không tồn tại yêu cầu nào đang hoạt động” hoặc “không quá N bản ghi thỏa một điều kiện”, việc CAS từng bản ghi đang có không ngăn một transaction khác **thêm bản ghi mới** thỏa điều kiện. Đây là nhóm vấn đề liên quan phantom/predicate anomalies.

Hướng giải có thể là unique/partial unique index, serializable isolation hoặc điểm phối hợp có version. Ví dụ “mỗi học viên chỉ có một ghi danh đang hoạt động cho cùng khóa học” thường cần **unique constraint** phù hợp, không chỉ một lượt kiểm tra `SELECT ... WHERE active = true` rồi `INSERT`.

### 15.4. Thay đổi ở hệ thống khác không thuộc transaction này

Nếu quyền truy cập trả phí được kiểm qua subscription API, database của kế hoạch học không thể CAS trực tiếp version của dịch vụ gói học. Hệ thống cần chấp nhận độ trễ nhất quán, quy định điểm kiểm tra có thẩm quyền, hoặc dùng workflow bù trừ nếu policy bắt buộc.

**Dependency Rule** vẫn được giữ: use case biết các output port cần thiết, không import driver hay API SDK. Nhưng phân lớp đúng không tự động giải quyết mọi vấn đề nhất quán xuyên dịch vụ.

## 16. Idempotency và optimistic locking là hai lớp bảo vệ khác nhau

### 16.1. Mất phản hồi sau commit

Hãy xét:

1. Client gửi yêu cầu từ v4 thành v5.
2. Database commit thành công.
3. Response HTTP bị mất trên mạng.
4. Client nghĩ request thất bại và gửi lại **cùng expectedVersion = 4**.
5. CAS lần hai trả `VERSION_CONFLICT` vì DB giờ là v5.

Về concurrency, hệ thống không sai: request thứ hai dựa trên version cũ. Nhưng **client vẫn không biết request gốc đã thành công hay một người khác đã sửa dữ liệu**. Nếu một thao tác còn thu tiền, gửi sự kiện hoặc tạo tài nguyên, việc gửi lại không kiểm soát có thể gây tác dụng phụ trùng.

### 16.2. Idempotency key cho các command cần chống lặp

Một contract có thể yêu cầu client gửi `requestId`/`Idempotency-Key` duy nhất cho cùng **ý định**:

```text
requestId = request-8f2
planId = plan-17
expectedVersion = 4
weeklyTarget = 5
note = "Học 5 ngày"
```

Hệ thống lưu **receipt** gắn request ID, scope của caller và fingerprint của command (không lộ dữ liệu nhạy cảm), bằng một cơ chế có tính duy nhất và transaction thích hợp:

- Lần đầu: thực hiện CAS và lưu receipt của kết quả đã commit.
- Gửi lại cùng key và **cùng payload**: trả receipt cũ, không áp dụng side effect lần nữa.
- Gửi cùng key nhưng payload khác: báo lỗi lạm dụng key/xung đột yêu cầu, không giả như cùng ý định.
- Nếu request gốc đang xử lý: trả trạng thái in-progress phù hợp hoặc phối hợp để chỉ một worker thực hiện.

Thiết kế idempotency phải tính đến thời hạn lưu key, tenant/user scope, xử lý retry sau crash và các lỗi commit chưa biết. **Không thể chỉ cache key ở memory một process** nếu ứng dụng có nhiều instance hoặc cần khôi phục sau restart.

### 16.3. CAS và idempotency phối hợp thế nào?

| Vấn đề | Optimistic version | Idempotency |
| --- | --- | --- |
| Hai người sửa cùng bản v4 thành hai giá trị khác nhau | Phát hiện một request không còn hợp lệ | Không giải quyết xung đột giữa hai ý định khác nhau |
| Một người gửi lại cùng request sau response bị mất | Có thể trả conflict dù request gốc đã commit | Có thể tìm lại receipt của đúng request |
| Hai request đăng ký cùng một learner/course | Chống cạnh tranh trên aggregate nếu được thiết kế đúng | Chống gửi lại cùng request; unique constraint vẫn cần |
| Consumer xử lý lại cùng event | Version có thể hỗ trợ kiểm thứ tự cập nhật | Dedup theo event ID hoặc thao tác idempotent |

**Không nhầm** một HTTP 412 thành bằng chứng “request gốc chưa làm gì”. Nó chỉ cho biết tiền điều kiện version của request hiện tại không còn khớp (theo semantics của endpoint).

## 17. Phân loại lỗi và quan sát hệ thống

Một hệ thống xử lý cạnh tranh tốt phải trả trạng thái có nghĩa, đồng thời ghi nhận dấu hiệu vận hành để chẩn đoán.

### 17.1. Bảng phân loại

| Sự kiện | Kết quả application nên có | HTTP mapping ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| Update CAS thành công | `UPDATED` + newVersion | 200/204 + ETag | Tiếp tục với snapshot mới |
| Version không khớp | `VERSION_CONFLICT` | 409 hoặc 412 | Tải lại; người dùng quyết định hoặc retry có kiểm soát |
| Thiếu precondition theo API contract | Lỗi giao thức | 428 | Yêu cầu client gửi If-Match/version |
| ID/số liệu sai định dạng | `INVALID_COMMAND`/validation | 400/422 | Sửa input |
| Không tìm thấy hoặc bị che vì quyền | `NOT_FOUND` | 404 | Quay lại danh sách/kiểm quyền |
| DB timeout hoặc lỗi mạng | Lỗi hạ tầng/unavailable | 503/500 theo contract | Theo dõi commit status, retry an toàn khi được phép |
| SQL deadlock/serialization failure | Transaction bị từ chối/rollback (tùy driver) | 503 hoặc retry internal có giới hạn | Retry toàn transaction có kiểm soát |
| Unique constraint của enrollment | Tùy invariant: duplicate hoặc lỗi ghi | 409/200 khi có receipt hợp lệ | Đối soát theo khóa nghiệp vụ |

**Không nên** biến SQL unique violation bất kỳ thành `ALREADY_ENROLLED`. Một database có nhiều unique index; lỗi có thể đến từ ID ngẫu nhiên bị trùng, constraint khác hoặc dữ liệu sai. Adapter chỉ ánh xạ duplicate dự kiến khi nhận diện đúng constraint và truy xuất được receipt/record có thẩm quyền.

### 17.2. Metrics hữu ích

- Tỷ lệ CAS thành công và `VERSION_CONFLICT` theo use case/aggregate type.
- Số lần retry trung bình, phân phối số lần retry và số lần hết ngân sách retry.
- Latency ghi và mức contention của các bản ghi “nóng”.
- Lỗi timeout, deadlock, serialization failure tách khỏi lỗi nghiệp vụ.
- Tỷ lệ idempotency replay và conflict do key trùng payload khác.
- Outbox backlog và số event gửi lại; thời gian từ commit đến consumer xử lý.

Không log nguyên `note` của người học, access token, payment details hoặc thông tin nhận dạng không cần thiết vào metrics. Các chỉ số nên tập trung loại thao tác, nguyên nhân tổng quát và correlation ID có kiểm soát.

### 17.3. Tại sao không retry vô hạn?

Nếu conflict liên tục vì rất nhiều người sửa một đối tượng, retry không giới hạn chỉ làm database bận hơn. Hệ thống cần giới hạn, giãn cách khi phù hợp, trả mã lỗi rõ và có cách để người dùng/scheduler thử lại sau. Nếu contention là trạng thái bình thường, cân nhắc thiết kế một điểm ghi atomic chuyên dụng, phân vùng aggregate hoặc cơ chế khóa khác.

## 18. Bài tập: ghi danh vào lớp học chỉ còn một chỗ

Một lớp trực tuyến có **sức chứa 50 học viên**, hiện đã ghi danh **49** người. Hai học viên A và B cùng gửi yêu cầu đăng ký. Cùng lúc, thiết bị khác của A có thể gửi lại yêu cầu giống hệt do không nhận được response.

Ràng buộc nghiệp vụ:

1. Số học viên đang ghi danh không được vượt quá sức chứa.
2. Mỗi học viên chỉ có một lượt ghi danh đang hoạt động cho lớp đó.
3. Khi đủ điều kiện và có chỗ, hệ thống tạo enrollment, tăng bộ đếm và ghi event outbox **cùng một transaction**.
4. Một request bị từ chối vì xung đột version có thể đọc lại, đánh giá lại capacity và thử tiếp trong giới hạn phù hợp.
5. Nếu đã ghi danh, gửi lại không được chiếm thêm chỗ.
6. Không báo “Đăng ký thành công” chỉ vì event đã enqueue nếu transaction ghi danh chưa commit.
7. Khi database mất phản hồi ở commit, hệ thống không được tự kết luận giao dịch chưa xảy ra.

### 18.1. Nhiệm vụ

1. Xác định **aggregate/điểm phối hợp** nào cần version để bảo vệ sức chứa.
2. Thiết kế outbound port cho việc ghi danh có điều kiện theo version và không trùng learner.
3. Viết SQL CAS với điều kiện `enrolled_count < capacity`, `version = expectedVersion`.
4. Giải thích xử lý khi SQL CAS trả 0 dòng: có những nguyên nhân nào?
5. Giải thích transaction gồm cập nhật counter, insert enrollment và insert outbox.
6. Viết test concurrency hai học viên cạnh tranh chỗ cuối, cùng một learner gửi hai request, và lỗi insert enrollment sau khi tăng counter.
7. Quy định khi nào trả `FULL`, `ALREADY_ENROLLED`, `CONFLICT`, `UNAVAILABLE`.
8. Giải thích vai trò của idempotency key và unique constraint khác nhau thế nào.

### 18.2. Hướng giải: hợp đồng use case và repository

Ví dụ một hợp đồng application có thể là:

```ts
// enrollment/application/ports/seat-allocation.ts
export type SeatAllocationCommand = Readonly<{
  offeringId: string;
  learnerId: string;
  expectedVersion: number;
  requestId: string;
}>;

export type SeatAllocationReceipt =
  | Readonly<{
      kind: "ENROLLED";
      enrollmentId: string;
      newVersion: number;
    }>
  | Readonly<{
      kind: "ALREADY_ENROLLED";
      enrollmentId: string;
    }>
  | Readonly<{ kind: "VERSION_CONFLICT" }>;

export interface SeatAllocator {
  reserveOnce(
    command: SeatAllocationCommand
  ): Promise<SeatAllocationReceipt>;
}
```

Đây là **port đơn giản cho phần ghi**. Use case còn cần output port đọc trạng thái lớp, kiểm tra học viên đã đăng ký và chính sách đủ điều kiện. Do đó không nên coi `SeatAllocator` là toàn bộ use case.

**Quan trọng:** Port chỉ có ba kết quả ở trên không có nghĩa nó tự quyết định hết chỗ. Use case cần **đọc lại trạng thái có thẩm quyền** sau conflict rồi domain quyết định `FULL` khi capacity thực sự đã hết. Nếu muốn một thao tác lưu trữ nguyên tử tự phân loại được `FULL`, hợp đồng và mức khóa/transaction cần được thiết kế rõ hơn, tránh đoán từ số dòng cập nhật bằng 0.

### 18.3. Hướng giải: transaction trong SQL adapter

```sql
BEGIN;

-- 1. Kiểm tra bản ghi đã có cho learner/offering theo thiết kế.
--    Không chỉ dựa vào SELECT ở đây để chống request đồng thời.

-- 2. Thực hiện CAS trên điểm phối hợp sức chứa.
UPDATE course_offerings
SET enrolled_count = enrolled_count + 1,
    version = version + 1
WHERE offering_id = $1
  AND version = $2
  AND enrolled_count < capacity
RETURNING version;

-- 3. Chỉ khi UPDATE trả một dòng, tạo enrollment.
--    Cần UNIQUE constraint phù hợp với invariant nghiệp vụ.
INSERT INTO enrollments
  (enrollment_id, offering_id, learner_id)
VALUES ($3, $1, $4);

-- 4. Chỉ khi INSERT thành công, ghi outbox.
INSERT INTO outbox_events
  (event_id, aggregate_id, event_type, payload_json)
VALUES ($5, $1, 'LearnerEnrolled', $6);

COMMIT;
```

Đây là **SQL theo từng bước minh họa**, không chạy liên tục vô điều kiện: phải rẽ nhánh/rollback khi CAS trả 0 dòng; nếu insert enrollment vi phạm unique constraint, **rollback cả việc tăng `enrolled_count`**; không ghi outbox khi chưa có enrollment được tạo thành công.

Một schema có thể dùng:

```sql
CREATE UNIQUE INDEX enrollment_once_per_offering
  ON enrollments (offering_id, learner_id);
```

Index này phù hợp với **giả định một learner chỉ ghi danh một lần cho một offering**. Nếu sản phẩm cho phép hủy rồi ghi danh lại, phải thiết kế trạng thái/partial unique constraint hoặc mô hình khác theo business invariant thực tế; không áp dụng index một cách máy móc.

**Khi insert unique bị xung đột:** transaction phải rollback để không chiếm chỗ. Application có thể đọc lại để trả `ALREADY_ENROLLED` kèm ID thật, hoặc báo conflict và hướng dẫn đối soát. Không chuyển *mọi* lỗi unique thành duplicate theo learner nếu không xác định đúng constraint.

### 18.4. Hướng giải: phân biệt ba kết quả từ CAS 0 dòng

Sau khi câu `UPDATE` không khớp, một lần đọc có thẩm quyền mới có thể cho thấy:

- Offering vẫn tồn tại nhưng version đã khác: đây là **version conflict**, có thể cân nhắc retry nếu phù hợp.
- Offering tồn tại và đủ số chỗ: đây là **điều kiện nghiệp vụ FULL**, không tiếp tục ép ghi.
- Offering không tồn tại hoặc không còn cho phép ghi danh: cần kết quả `NOT_FOUND`/`CLOSED` theo chính sách.

Nếu song song với đó một enrollment của chính learner đã được commit, nên trả `ALREADY_ENROLLED` theo định nghĩa nghiệp vụ, không báo FULL chỉ vì lớp hiện đã kín.

Vì trạng thái có thể tiếp tục thay đổi giữa lúc đọc lại và lúc phản hồi, **kết quả cuối cùng phải dựa trên một workflow nhất quán và test được**, không chỉ gọi thêm một `SELECT` rồi mặc định thông tin bất biến mãi.

### 18.5. Bảng test gợi ý

| Test | Sắp xếp | Kết quả cần kiểm tra |
| --- | --- | --- |
| Hai learner cạnh tranh chỗ cuối | Capacity 50, count 49, hai request song song | Chỉ một enrollment mới; count cuối 50, không 51 |
| Cùng learner gửi hai request | Cùng offering, hai request song song | Một enrollment duy nhất; không mất hai chỗ |
| Xung đột version nhưng vẫn còn chỗ | Một request tăng version, lớp chưa đầy | Có thể tính lại và retry có giới hạn, không dùng state cũ |
| Xung đột và lớp đã đầy | Request còn lại đã lấy chỗ cuối | Trả FULL theo trạng thái có thẩm quyền |
| Insert enrollment lỗi sau khi CAS tăng count | Gây lỗi SQL trước commit | Counter rollback về giá trị cũ, không có outbox giả |
| Outbox insert lỗi | Gây lỗi trước commit | Không còn enrollment/counter đã tăng riêng lẻ |
| Mất response sau commit | Request ID cố định, tái gửi cùng payload | Đối soát/receipt đúng; không tạo enrollment thứ hai |
| Cùng idempotency key nhưng payload khác | Thay learner/offering dưới key cũ | Từ chối key tái sử dụng, không coi là replay |

**Tiêu chí đánh giá:** Không chỉ chứng minh dòng SQL CAS đúng; phải chứng minh **bất biến tổng thể**: sức chứa, tính duy nhất, transaction/outbox và hành vi khi retry.

## 19. Những nhầm lẫn khi review thiết kế

| Nhận định sai | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| “Đã kiểm tra version trong use case nên an toàn.” | Có khoảng thời gian race giữa đọc và ghi | Ghi có điều kiện nguyên tử tại storage |
| “Hai request cùng đọc v4 thì request đến trước sẽ luôn thắng.” | Thứ tự HTTP đến không xác định thứ tự commit | Test một success/một conflict, không áp đặt winner |
| “Có transaction là hết lost update.” | Read–modify–write với client cũ có thể không có version precondition | Kết hợp CAS/isolation đúng |
| “Dùng version từng row ngăn mọi write skew.” | Invariant có thể liên quan nhiều row | Bảo vệ điểm phối hợp/invariant, serializable hoặc constraint |
| “UPDATE 0 row tức là hết chỗ.” | Cũng có thể stale version hoặc record bị xóa | Phân loại theo contract và đọc lại thích hợp |
| “Nếu timeout thì chưa ghi.” | DB có thể đã commit nhưng phản hồi mất | Idempotency/đối soát |
| “Retry chỉ cần đổi expectedVersion.” | Có thể ghi đè ý định người dùng khác | Đọc lại, áp domain policy trên ý định gốc; không auto retry edit tay |
| “Version và idempotency key là một.” | Một cái định danh snapshot, một cái định danh request | Bảo vệ cả hai theo mục tiêu |
| “Cứ bắt exception SQL và trả VERSION_CONFLICT.” | Lỗi mạng/schema không phải cạnh tranh | Chuẩn hóa đúng lỗi, telemetry |
| “Mỗi ghi cứ gửi email ngay trong transaction.” | Side effect ngoài DB không rollback được, transaction dài | Ghi outbox trong transaction; publish sau commit |
| “Thấy ETag là có thể dùng If-Match an toàn.” | ETag phải gắn đúng resource/representation và strong comparison | Thiết kế validator đúng, kiểm thử HTTP conditional requests |
| “CAS cho enrollment riêng bảo vệ capacity chung.” | Hai hàng enrollment khác nhau không tranh chấp | CAS counter chung/constraint/transaction phù hợp |
| “Tăng version ở code trước khi save là đủ.” | Version phải tăng cùng commit ở nguồn có thẩm quyền | DB expression/atomic compare-and-update |
| “Fake concurrency pass tức DB pass.” | Mock không mô phỏng isolation, lock và commit thật | Integration test hai connection, DB thật |
| “Thay folder theo Clean Architecture là đủ.” | Boundary phụ thuộc mã nguồn/semantics, không phải tên thư mục | Xem ports, adapters, composition root và cam kết CAS |

## 20. Checklist triển khai optimistic locking

1. **Đối tượng cần bảo vệ rõ:** Version gắn với bản ghi, aggregate hay một điểm phối hợp cho invariant?
2. **Mọi đường ghi thống nhất:** API, job, admin script và migration thay đổi dữ liệu có dùng cơ chế version tương thích?
3. **Expected version đáng tin:** Client truyền version đã đọc; server không tin version mới do client tự đặt?
4. **Kiểm tra nguyên tử:** SQL/document store có CAS bằng version tại điểm ghi, không check trước rồi update vô điều kiện?
5. **Version tăng đúng:** Cập nhật thành công tăng version tại nguồn có thẩm quyền; không tràn số/không reset nhầm?
6. **Phân biệt kết quả:** `UPDATED`, `VERSION_CONFLICT`, `VALIDATION_FAILED`, `NOT_FOUND` và unavailable có ngữ nghĩa riêng?
7. **Quyền truy cập:** Cả đọc và ghi có scope learner/tenant/role phù hợp, không lộ resource của người khác?
8. **HTTP conditional:** Nếu dùng ETag/If-Match, validator mạnh có chính xác, kiểm resource ID và phân biệt 412/428?
9. **Không ghi đè ý định:** Edit tay bị conflict có UX reload/diff/merge, không auto retry mù quáng?
10. **Retry được kiểm soát:** Có giới hạn, backoff khi cần, đọc lại/đánh giá lại domain invariant và ngăn side effect lặp?
11. **Idempotency riêng:** Nếu response mất sau commit, client có tra cứu receipt hoặc replay cùng request ID an toàn?
12. **Transaction đúng ranh giới:** Nếu cần audit/outbox, mọi thay đổi cùng commit và rollback khi CAS không khớp?
13. **Không gọi API ngoài trong transaction kéo dài:** Side effect ngoại vi có outbox/workflow khôi phục?
14. **Invariant liên dòng:** Capacity, một người điều phối tối thiểu, unique enrollment có điểm kiểm soát chung/constraint/isolation đúng?
15. **Unit test use case:** Có test success, stale snapshot, conflict sau đọc, invalid input và quyền truy cập?
16. **Integration concurrency:** Hai request/connection cùng version chỉ một commit; rollback và constraint được kiểm bằng DB thật?
17. **Lỗi hạ tầng:** Timeout/deadlock/commit unknown không bị đổi thành conflict hoặc “không tồn tại” giả?
18. **Quan sát:** Có metrics conflict, retry và tình trạng bản ghi nóng, không log thông tin riêng tư không cần thiết?

## 21. Kết luận

**Optimistic locking** dùng một tiền điều kiện về **version của dữ liệu đã quan sát** để ngăn thao tác dựa trên snapshot cũ ghi đè âm thầm lên dữ liệu mới. Nền tảng của bảo đảm này là **compare-and-swap nguyên tử tại điểm ghi**: `UPDATE ... WHERE version = expectedVersion` hoặc cơ chế có hiệu lực tương đương. Một phép kiểm tra version bằng `if` trước câu update không đủ.

Theo Clean Architecture, **domain** xác định giá trị và trạng thái hợp lệ; **use case** nhận expected version, điều phối và trả kết quả conflict có nghĩa; **output port** diễn đạt cam kết cập nhật có điều kiện; **persistence adapter** hiện thực CAS và transaction; **controller/presenter** chuyển conflict sang thông báo hoặc HTTP 409/412, không làm lại policy. Composition root lắp các lớp theo Dependency Rule.

Giải quyết xung đột không dừng ở việc phát hiện nó. Ta phải chọn đúng hành vi tiếp theo: **người dùng chủ động so sánh/merge** cho chỉnh sửa có ý định, **retry có giới hạn và đánh giá lại domain** cho thao tác có semantics an toàn, và **idempotency/đối soát** khi không biết request trước đã commit hay chưa. Khi thay đổi liên quan nhiều dòng hoặc nhiều hệ thống, cần thêm transaction, constraint, isolation, aggregate/version chung hoặc outbox phù hợp; CAS một hàng không bảo vệ mọi invariant.

**Câu hỏi tự đánh giá:** “Nếu hai yêu cầu đều đọc phiên bản cũ, tôi có thể chứng minh tại database rằng không có hai thao tác ghi xung đột nào cùng được xác nhận thành công, và khi có xung đột người dùng biết phải làm gì tiếp không?” Nếu có, thiết kế đang bảo vệ cả **tính đúng đắn dữ liệu** lẫn **ý nghĩa của hành động người dùng**.
