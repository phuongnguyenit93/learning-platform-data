# Xử lý giá trị thiếu, giá trị mặc định, enum và dữ liệu không tương thích

Một ranh giới dữ liệu trong Clean Architecture không chỉ chuyển tên trường từ JSON thành object. Nó còn phải diễn giải **dữ liệu vắng mặt có nghĩa là gì, giá trị `null` có hợp lệ không, mặc định được áp dụng lúc nào, các giá trị enum mới/cũ được xử lý ra sao và phải làm gì khi hệ thống nhận dữ liệu không còn tương thích**.

Nếu giải quyết bằng các thao tác tưởng như vô hại như `value || defaultValue`, ép kiểu `as SomeEnum` hoặc bỏ qua trường lạ, hệ thống có thể thay đổi ý định của người dùng, âm thầm làm mất dữ liệu và khiến chính sách nghiệp vụ phụ thuộc vào cách một giao thức biểu diễn dữ liệu.

Bài thuộc chương **DTO và dữ liệu biên**, trong module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu của module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi hơn.

**Mục tiêu của bài:** đọc chính xác ý nghĩa của dữ liệu ở boundary; thiết kế input/output model minh bạch; xử lý mặc định và enum theo ngữ cảnh; đối phó dữ liệu cũ, dữ liệu mới hoặc dữ liệu hỏng mà không tạo trạng thái miền sai.

## 1. Vì sao dữ liệu thiếu không đồng nghĩa dữ liệu rỗng?

Xét API cập nhật cấu hình khóa học:

~~~http
PATCH /courses/course-42/settings
Content-Type: application/json

{
  "enrollmentOpen": false,
  "seatLimit": null
}
~~~

Theo một hợp đồng API minh họa:

- **Không có** trường `visibility`: giữ nguyên chế độ hiển thị hiện tại.
- `enrollmentOpen: false`: đóng đăng ký, không phải “không gửi trường”.
- `seatLimit: null`: bỏ giới hạn chỗ, khác với `seatLimit: 0`.
- `seatLimit: 0`: không hợp lệ vì giới hạn được quy định là số nguyên dương.
- `visibility: "public"`: yêu cầu chuyển thành chế độ công khai.
- `visibility: "secret"`: giá trị không thuộc enum của phiên bản API hiện tại, phải xử lý theo chính sách tương thích.

Những cách hiểu trên là **quy ước hợp đồng cần được thiết kế rõ**, không phải ý nghĩa vốn có của `null` hoặc của HTTP PATCH. Một API khác có thể xem `null` là lỗi, hoặc dùng một thao tác `resetToDefault` riêng. Điều quan trọng là **không để behavior phát sinh ngẫu nhiên từ cú pháp lập trình**.

### Bảng phân biệt các trạng thái đầu vào

| Dữ liệu trong request | Ý nghĩa biểu diễn | Với PATCH ở ví dụ |
| --- | --- | --- |
| Trường **vắng mặt** | Client không cung cấp chỉ thị về trường đó | **Giữ nguyên** |
| `"seatLimit": null` | Client gửi giá trị null có chủ đích | **Xóa giới hạn** |
| `"seatLimit": 0` | Client gửi số 0 thật | **Từ chối** do invariant số dương |
| `"enrollmentOpen": false` | Client gửi false thật | **Đặt false** |
| `"visibility": ""` | Client gửi chuỗi rỗng | **Từ chối** |
| `"visibility": "public"` | Một giá trị được hỗ trợ | **Đặt PUBLIC** trong domain |
| `"visibility": "secret"` | Giá trị chưa được nhận diện | **Từ chối** theo hợp đồng ghi hiện tại |
| `"seatLimit": "20"` | Chuỗi, không phải number | **Từ chối**, trừ khi API công bố rõ việc chuyển kiểu |

Không được xem `0`, `false`, `""`, `null` và “không có property” là một nhóm tương đương. Chúng có ngữ nghĩa khác nhau và có thể dẫn đến quyết định nghiệp vụ khác nhau.

## 2. Phân biệt absent, undefined, null và falsy ở JavaScript/TypeScript

Trong JSON chuẩn, có `null` nhưng **không có giá trị `undefined`**. Tuy nhiên, sau khi parse JSON vào JavaScript, ta phải phân biệt **property không tồn tại** và **property có tồn tại nhưng giá trị là undefined** nếu object được tạo từ code trong bộ nhớ thay vì JSON.

~~~typescript
const absent: Record<string, unknown> = {};
const explicitlyUndefined: Record<string, unknown> = {
  seatLimit: undefined
};
const explicitNull: Record<string, unknown> = { seatLimit: null };

console.log(absent.seatLimit);             // undefined
console.log(explicitlyUndefined.seatLimit); // undefined
console.log(explicitNull.seatLimit);        // null

const hasOwn = (value: object, key: string): boolean =>
  Object.prototype.hasOwnProperty.call(value, key);

console.log(hasOwn(absent, "seatLimit"));             // false
console.log(hasOwn(explicitlyUndefined, "seatLimit")); // true
console.log(hasOwn(explicitNull, "seatLimit"));        // true
~~~

Hai object đầu tiên trả cùng giá trị khi đọc property nhưng **khác nhau về việc trường có được gửi hay không**. Đối với PATCH, sự khác biệt này có thể quyết định “giữ nguyên” hay “đã đưa ra một chỉ thị không hợp lệ”.

Một vài quy tắc quan trọng:

- `Object.prototype.hasOwnProperty.call(obj, key)` kiểm tra **own property**, không nhận nhầm thuộc tính từ prototype.
- Toán tử `"seatLimit" in obj` cũng xem xét thuộc tính trên prototype chain, nên không thay thế hoàn toàn `hasOwnProperty` cho yêu cầu này.
- `JSON.stringify({ x: undefined })` thường bỏ qua property `x`; `JSON.stringify({ x: null })` giữ `x: null`.
- TypeScript `field?: T` là mô tả kiểu tùy chọn khi kiểm tra kiểu, **không xác nhận dữ liệu runtime** và không tự biểu diễn ý nghĩa “đã gửi null để xóa”.
- Kiểu `unknown` ở boundary giúp bắt buộc kiểm tra trước khi sử dụng; `as SomeDto` chỉ là khẳng định kiểu, không phải phép parse.

### Vì sao `||` thường làm hỏng mặc định?

~~~typescript
const requestedOpen = false;
const defaultOpen = true;

console.log(requestedOpen || defaultOpen); // true: SAI ý định đóng
console.log(requestedOpen ?? defaultOpen); // false

const requestedLimit = 0;
console.log(requestedLimit || 50); // 50: che mất giá trị 0
console.log(requestedLimit ?? 50); // 0
~~~

Toán tử `||` dùng giá trị mặc định cho mọi giá trị falsy, gồm `false`, `0`, `""`, `null` và `undefined`. Toán tử `??` chỉ thay khi giá trị là `null` hoặc `undefined`.

Nhưng **`??` cũng không đủ cho mọi hợp đồng**: nếu `null` có nghĩa là **xóa giới hạn** chứ không phải “lấy mặc định”, biểu thức `seatLimit ?? defaultLimit` vẫn sai. Với PATCH, nên dùng biểu diễn có chủ đích cho ba trạng thái **giữ nguyên / đặt giá trị / xóa**.

## 3. Mặc định trong CREATE khác mặc định trong PATCH

**CREATE** khởi tạo một đối tượng chưa tồn tại. Nếu hợp đồng nói rằng một trường là tùy chọn, có thể dùng mặc định để tạo trạng thái hợp lệ.

**PATCH** sửa một đối tượng đã tồn tại. Trường vắng mặt thường có nghĩa **không thay đổi**, chứ không có nghĩa “ghi lại mặc định”.

Ví dụ quy tắc sản phẩm cho khóa học mới:

| Thuộc tính | Mặc định khi tạo mới | Khi PATCH thiếu trường |
| --- | --- | --- |
| Visibility | `PRIVATE` | Giữ visibility hiện tại |
| Enrollment open | `false` | Giữ cờ hiện tại |
| Seat limit | `null` (không giới hạn) | Giữ giới hạn hiện tại |

Một lỗi thường gặp:

~~~typescript
// Không nên: áp dụng default của CREATE lên UPDATE.
function patchWrong(current: CourseSettings, body: Record<string, unknown>) {
  current.visibility = (body.visibility as string) || "PRIVATE";
  current.enrollmentOpen = (body.enrollmentOpen as boolean) || false;
  current.seatLimit = (body.seatLimit as number | null) ?? null;
}
~~~

Nếu client chỉ đổi `enrollmentOpen`, mã trên vô tình đặt lại visibility thành PRIVATE và seatLimit thành không giới hạn. Mặt khác, logic cũng có thể phá bất biến vì dùng ép kiểu mà không validate.

**Nguyên tắc:** mặc định CREATE chỉ dùng khi khởi tạo giá trị mới hoặc khi có yêu cầu reset rõ ràng. Với PATCH, hãy biểu diễn sự **vắng mặt như một chỉ thị KEEP**, không tự tạo giá trị mới.

### Đặt mặc định ở đâu?

- **Default theo hợp đồng API:** adapter có thể parse và quy đổi cú pháp, nhưng không nên tự phát minh chính sách miền.
- **Default nghiệp vụ khi tạo Entity:** factory/domain hoặc Use Case có thể quyết định trạng thái ban đầu theo yêu cầu sản phẩm.
- **Default kỹ thuật (ví dụ timeout, page size):** adapter/configuration sở hữu nếu đó chỉ là chi tiết kỹ thuật.
- **Default database:** có thể bảo vệ dữ liệu persisted, nhưng không nên là nơi duy nhất quyết định chính sách mà các entry point khác cần tuân thủ.

Không nên để HTTP adapter, Entity và database đồng thời chứa **ba giá trị mặc định khác nhau**. Xác định nguồn chính sách, rồi bảo đảm các lớp khác phản ánh nhất quán chính sách đó.

## 4. Thiết kế hợp đồng PATCH tường minh cho Use Case

Ở biên HTTP, request là một object chưa đáng tin cậy. Trong application, một lệnh cập nhật nên chứa **ý định thao tác** đã được làm rõ.

~~~typescript
// domain/CourseSettings.ts — các khái niệm thuộc miền
export type Visibility = "PUBLIC" | "PRIVATE" | "UNLISTED";

export type FieldChange<T> =
  | Readonly<{ kind: "KEEP" }>
  | Readonly<{ kind: "SET"; value: T }>;

export type NullableFieldChange<T> =
  | FieldChange<T>
  | Readonly<{ kind: "CLEAR" }>;
~~~

~~~typescript
// application/UpdateCourseSettingsInput.ts
import {
  Visibility, FieldChange, NullableFieldChange
} from "../domain/CourseSettings";

// Cho phép input adapter dùng chung các kiểu mà không tạo định nghĩa khác.
export type {
  Visibility, FieldChange, NullableFieldChange
} from "../domain/CourseSettings";

export type UpdateCourseSettingsInput = Readonly<{
  actorId: string;
  courseId: string;
  visibility: FieldChange<Visibility>;
  seatLimit: NullableFieldChange<number>;
  enrollmentOpen: FieldChange<boolean>;
}>;
~~~

Đây là **Use Case Input**, không phải HTTP Request DTO. Nó không cần biết `null` được gửi trong JSON hay một lệnh CLI sử dụng tùy chọn `--unlimited`.

Ví dụ các lệnh có nghĩa rõ:

~~~typescript
const update: UpdateCourseSettingsInput = {
  actorId: "owner-1",
  courseId: "course-42",
  visibility: { kind: "KEEP" },
  seatLimit: { kind: "CLEAR" },
  enrollmentOpen: { kind: "SET", value: false }
};
~~~

Use Case không cần đoán liệu `seatLimit: undefined` nghĩa là giữ hay xóa. Nó nhận trực tiếp một chỉ thị `CLEAR`. Nếu hệ thống không cho phép xóa một thuộc tính, loại thay đổi của thuộc tính đó có thể chỉ có `KEEP` và `SET`.

Một biến thể khác là truyền danh sách thao tác `[{ path, op, value }]`. Chỉ nên chọn nếu nghiệp vụ thật sự cần ngữ nghĩa patch nhiều thao tác; với vài trường, discriminated union thường dễ đọc và dễ kiểm thử hơn.

## 5. Parser ở input adapter: biến dữ liệu ngoài thành ý định rõ ràng

HTTP API v2 minh họa cho phép các tên trường:

- `visibility` nhận `"public"`, `"private"`, `"unlisted"`;
- `seatLimit` nhận số nguyên dương hoặc `null` để xóa giới hạn;
- `enrollmentOpen` nhận boolean;
- field vắng mặt có nghĩa giữ nguyên.

Đầu vào phải được parse từ `unknown`, không ép kiểu trực tiếp.

~~~typescript
// adapters/http/parseCourseSettingsPatch.ts
import {
  Visibility,
  FieldChange,
  NullableFieldChange,
  UpdateCourseSettingsInput
} from "../../application/UpdateCourseSettingsInput";

type PatchChanges = Pick<
  UpdateCourseSettingsInput,
  "visibility" | "seatLimit" | "enrollmentOpen"
>;

export class InvalidPatchBody extends Error {
  constructor(readonly code: string) {
    super(code);
  }
}

function owns(record: Record<string, unknown>, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(record, key);
}

function parseVisibility(value: unknown): Visibility {
  switch (value) {
    case "public": return "PUBLIC";
    case "private": return "PRIVATE";
    case "unlisted": return "UNLISTED";
    default: throw new InvalidPatchBody("UNSUPPORTED_VISIBILITY");
  }
}

export function parseCourseSettingsPatch(raw: unknown): PatchChanges {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new InvalidPatchBody("INVALID_OBJECT");
  }

  const data = raw as Record<string, unknown>;
  const allowed = new Set(["visibility", "seatLimit", "enrollmentOpen"]);

  for (const key of Object.keys(data)) {
    if (!allowed.has(key)) {
      throw new InvalidPatchBody("UNKNOWN_FIELD");
    }
  }

  let visibility: FieldChange<Visibility> = { kind: "KEEP" };
  if (owns(data, "visibility")) {
    visibility = {
      kind: "SET",
      value: parseVisibility(data.visibility)
    };
  }

  let seatLimit: NullableFieldChange<number> = { kind: "KEEP" };
  if (owns(data, "seatLimit")) {
    if (data.seatLimit === null) {
      seatLimit = { kind: "CLEAR" };
    } else if (
      typeof data.seatLimit === "number" &&
      Number.isSafeInteger(data.seatLimit) &&
      data.seatLimit > 0
    ) {
      seatLimit = { kind: "SET", value: data.seatLimit };
    } else {
      throw new InvalidPatchBody("INVALID_SEAT_LIMIT");
    }
  }

  let enrollmentOpen: FieldChange<boolean> = { kind: "KEEP" };
  if (owns(data, "enrollmentOpen")) {
    if (typeof data.enrollmentOpen !== "boolean") {
      throw new InvalidPatchBody("INVALID_ENROLLMENT_OPEN");
    }
    enrollmentOpen = { kind: "SET", value: data.enrollmentOpen };
  }

  if (
    visibility.kind === "KEEP" &&
    seatLimit.kind === "KEEP" &&
    enrollmentOpen.kind === "KEEP"
  ) {
    throw new InvalidPatchBody("EMPTY_PATCH");
  }

  return { visibility, seatLimit, enrollmentOpen };
}
~~~

Đặc tính cần chú ý:

1. Parser dùng own-property để phân biệt **thiếu trường** với `null` và `undefined`.
2. `false` không bị thay bằng giá trị mặc định.
3. `0` bị từ chối theo chính sách giới hạn dương; không bị silently convert sang null.
4. Enum được chuyển từ **ký hiệu HTTP** sang **giá trị miền** có tập được hỗ trợ.
5. Trường không biết bị từ chối, tránh silent no-op khi client gõ sai tên.
6. `null` chỉ có ý nghĩa CLEAR cho `seatLimit`, không tự động hợp lệ cho mọi trường.

Parser đang chọn **chính sách strict input**: unknown field bị từ chối. Một API chuyên về tương thích có thể cho phép bỏ qua một số trường bổ sung đã định nghĩa, nhưng phải quyết định công khai chứ không tự mặc định rằng mọi request lạ đều an toàn.

### Lý do không trả trực tiếp HTTP DTO cho Use Case

Nếu Use Case nhận kiểu `{ visibility?: string; seatLimit?: number | null }`, mọi nơi gọi nó phải tự hiểu sự khác biệt giữa absent, null và chuỗi không hợp lệ. Khi có CLI hoặc message consumer, cùng một điều kiện sẽ bị lặp nhiều nơi.

Mapper này tạo ra input đã phân giải: `KEEP` / `SET` / `CLEAR`. Use Case chỉ quan tâm **ý định ứng dụng**.

## 6. Domain Model giữ bất biến, không biết cú pháp JSON

Một Entity có thể giữ trạng thái và quy tắc cập nhật như sau:

~~~typescript
// domain/Course.ts
import {
  Visibility,
  FieldChange,
  NullableFieldChange
} from "./CourseSettings";

export type CourseSettingsSnapshot = Readonly<{
  courseId: string;
  visibility: Visibility;
  seatLimit: number | null;
  enrollmentOpen: boolean;
}>;

export type SettingsChange = Readonly<{
  visibility: FieldChange<Visibility>;
  seatLimit: NullableFieldChange<number>;
  enrollmentOpen: FieldChange<boolean>;
}>;

export class Course {
  #visibility: Visibility;
  #seatLimit: number | null;
  #enrollmentOpen: boolean;

  constructor(
    readonly id: string,
    readonly ownerId: string,
    visibility: Visibility,
    seatLimit: number | null,
    enrollmentOpen: boolean,
    readonly enrolledCount: number
  ) {
    if (!id.trim() || !ownerId.trim()) {
      throw new Error("INVALID_COURSE_IDENTITY");
    }
    if (!Number.isSafeInteger(enrolledCount) || enrolledCount < 0) {
      throw new Error("INVALID_ENROLLED_COUNT");
    }
    if (seatLimit !== null &&
        (!Number.isSafeInteger(seatLimit) ||
         seatLimit <= 0 ||
         seatLimit < enrolledCount)) {
      throw new Error("INVALID_SEAT_LIMIT");
    }
    if (!["PUBLIC", "PRIVATE", "UNLISTED"].includes(visibility)) {
      throw new Error("INVALID_VISIBILITY");
    }
    if (typeof enrollmentOpen !== "boolean") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    this.#visibility = visibility;
    this.#seatLimit = seatLimit;
    this.#enrollmentOpen = enrollmentOpen;
  }

  isOwnedBy(actorId: string): boolean {
    return this.ownerId === actorId;
  }

  updateSettings(change: SettingsChange): void {
    const nextVisibility =
      change.visibility.kind === "SET"
        ? change.visibility.value
        : this.#visibility;

    const nextSeatLimit =
      change.seatLimit.kind === "CLEAR"
        ? null
        : change.seatLimit.kind === "SET"
          ? change.seatLimit.value
          : this.#seatLimit;

    const nextEnrollmentOpen =
      change.enrollmentOpen.kind === "SET"
        ? change.enrollmentOpen.value
        : this.#enrollmentOpen;

    // Kiểm tra toàn bộ trạng thái mới trước khi đổi field nào.
    if (!["PUBLIC", "PRIVATE", "UNLISTED"].includes(nextVisibility)) {
      throw new Error("INVALID_VISIBILITY");
    }
    if (nextSeatLimit !== null &&
        (!Number.isSafeInteger(nextSeatLimit) ||
         nextSeatLimit <= 0 ||
         nextSeatLimit < this.enrolledCount)) {
      throw new Error("INVALID_SEAT_LIMIT");
    }
    if (typeof nextEnrollmentOpen !== "boolean") {
      throw new Error("INVALID_ENROLLMENT_STATE");
    }

    this.#visibility = nextVisibility;
    this.#seatLimit = nextSeatLimit;
    this.#enrollmentOpen = nextEnrollmentOpen;
  }

  snapshot(): CourseSettingsSnapshot {
    return Object.freeze({
      courseId: this.id,
      visibility: this.#visibility,
      seatLimit: this.#seatLimit,
      enrollmentOpen: this.#enrollmentOpen
    });
  }
}
~~~

**Hướng phụ thuộc cần giữ:** `Course` import các kiểu miền từ `domain/CourseSettings.ts`; application import/re-export các kiểu đó rồi định nghĩa Use Case Input; HTTP adapter import hợp đồng application để tạo input. Domain **không** import mã application hoặc adapter. Nhờ vậy, các kiểu được định nghĩa đúng **một lần** ở phía trong.

Domain giữ bất biến: `seatLimit` khi có phải là số dương và không thấp hơn số học viên đã ghi danh. Kể cả adapter HTTP parse xong, Entity vẫn kiểm tra lại vì Use Case có thể được gọi từ kênh khác.

Điểm quan trọng: **kiểm tra ứng dụng trước khi ghi không bảo vệ khỏi race condition**. Nếu `enrolledCount` có thể tăng đồng thời, repository/transaction phải bảo vệ invariant bằng version hoặc cơ chế đồng thời phù hợp khi lưu.

## 7. Use Case xử lý ý định, quyền và xung đột

Application nhận input có nghĩa rõ, tải Course, kiểm tra quyền, áp dụng thay đổi rồi lưu.

~~~typescript
// application/UpdateCourseSettings.ts
import { Course, CourseSettingsSnapshot } from "../domain/Course";
import { UpdateCourseSettingsInput } from "./UpdateCourseSettingsInput";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export interface CourseRepository {
  load(courseId: string): Promise<LoadedCourse | null>;
  save(course: Course, expectedVersion: number):
    Promise<"SAVED" | "VERSION_CONFLICT">;
}

export type UpdateSettingsResult =
  | Readonly<{ kind: "UPDATED"; output: CourseSettingsSnapshot }>
  | Readonly<{
      kind: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "COURSE_NOT_FOUND"
        | "FORBIDDEN"
        | "INVALID_SEAT_LIMIT"
        | "INVALID_VISIBILITY"
        | "VERSION_CONFLICT";
    }>;

export class UpdateCourseSettings {
  constructor(private readonly courses: CourseRepository) {}

  async execute(input: UpdateCourseSettingsInput): Promise<UpdateSettingsResult> {
    if (!input.courseId.trim() || !input.actorId.trim()) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.load(input.courseId);
    if (!loaded) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    if (!loaded.course.isOwnedBy(input.actorId)) {
      return { kind: "REJECTED", reason: "FORBIDDEN" };
    }

    try {
      loaded.course.updateSettings({
        visibility: input.visibility,
        seatLimit: input.seatLimit,
        enrollmentOpen: input.enrollmentOpen
      });
    } catch (error) {
      if (error instanceof Error &&
          (error.message === "INVALID_SEAT_LIMIT" ||
           error.message === "INVALID_VISIBILITY")) {
        return { kind: "REJECTED", reason: error.message };
      }
      throw error;
    }

    const saved = await this.courses.save(loaded.course, loaded.version);
    if (saved === "VERSION_CONFLICT") {
      return { kind: "REJECTED", reason: saved };
    }

    return { kind: "UPDATED", output: loaded.course.snapshot() };
  }
}
~~~

Use Case không tự xử lý JSON property absent hoặc unknown enum vì adapter đã chuyển chúng thành chỉ thị. Nó cũng không import SQL, ORM, HTTP status hoặc serializer.

Khi xảy ra `VERSION_CONFLICT`, Use Case không nên tự động ghi đè dữ liệu người khác. Có thể yêu cầu client tải lại và thực hiện patch trên phiên bản mới, hoặc thiết kế retry có kiểm soát nếu quy tắc cho phép.

### Phân biệt lỗi parser và lỗi domain

- `visibility: "secret"` bị từ chối tại **input adapter**, vì API không nhận diện biểu diễn này.
- `seatLimit: -1` bị từ chối tại **input adapter** do không đáp ứng hợp đồng.
- Một cách gọi Use Case qua kênh khác cố tình truyền `seatLimit = -1` vẫn bị **Domain Entity** từ chối.
- `seatLimit = 5` khi có 10 học viên đã ghi danh bị **Domain Entity** từ chối.
- `seatLimit = 20` khi có 18 học viên nhưng hai người khác được ghi danh đồng thời cần **transaction/version** tại persistence để bảo vệ tính đúng đắn.

Các lớp không nhất thiết kiểm tra mọi thứ lặp lại y hệt; chúng bảo vệ **những ranh giới khác nhau**.

## 8. Controller ánh xạ HTTP DTO và output model

Controller nhận body là `unknown`, lấy actor từ nguồn xác thực, gọi mapper và Use Case, rồi chuyển kết quả thành HTTP response.

~~~typescript
// adapters/http/PatchCourseSettingsController.ts
import { parseCourseSettingsPatch, InvalidPatchBody } from
  "./parseCourseSettingsPatch";
import { UpdateCourseSettings } from
  "../../application/UpdateCourseSettings";

type Request = Readonly<{
  params: { courseId: string };
  body: unknown;
  principal?: { actorId: string };
}>;

type Response = Readonly<{
  status: number;
  body: unknown;
}>;

export class PatchCourseSettingsController {
  constructor(private readonly useCase: UpdateCourseSettings) {}

  async handle(req: Request): Promise<Response> {
    if (!req.principal) {
      return { status: 401, body: { code: "UNAUTHENTICATED" } };
    }

    let changes;
    try {
      changes = parseCourseSettingsPatch(req.body);
    } catch (error) {
      if (error instanceof InvalidPatchBody) {
        return { status: 400, body: { code: error.code } };
      }
      throw error;
    }

    const result = await this.useCase.execute({
      actorId: req.principal.actorId,
      courseId: req.params.courseId,
      ...changes
    });

    if (result.kind === "UPDATED") {
      const output = result.output;
      return {
        status: 200,
        body: {
          courseId: output.courseId,
          visibility: output.visibility.toLowerCase(),
          seatLimit: output.seatLimit,
          enrollmentOpen: output.enrollmentOpen
        }
      };
    }

    const status =
      result.reason === "COURSE_NOT_FOUND" ? 404 :
      result.reason === "FORBIDDEN" ? 403 :
      result.reason === "VERSION_CONFLICT" ? 409 : 422;

    return { status, body: { code: result.reason } };
  }
}
~~~

HTTP status là **quy ước của adapter**, không thuộc Domain. Hệ thống thật có thể trả mã khác theo chính sách API, và cần kiểm tra bảo mật khi quyết định có tiết lộ tài nguyên tồn tại hay không.

Không dùng `Object.assign(course, req.body)` hoặc spread toàn bộ request vào Entity: một trường bổ sung như `ownerId` có thể gây lỗi **mass assignment**. Mapper ở trên chỉ lấy những trường được cho phép.

## 9. Enum: hai nhóm tình huống phải xử lý khác nhau

Enum thường được dùng để biểu diễn trạng thái khóa học, loại thanh toán hoặc cấp độ học. Vấn đề xuất hiện khi một producer thêm giá trị mới mà consumer cũ chưa biết, hoặc khi dữ liệu đã lưu chứa giá trị từ phiên bản cũ.

### 9.1. Incoming command: chưa biết enum thì từ chối an toàn

Ví dụ API v2 chỉ hỗ trợ:

~~~typescript
type Visibility = "PUBLIC" | "PRIVATE" | "UNLISTED";
~~~

Client gửi `visibility: "secret"`. Controller **không nên** ép thành PRIVATE để “cho chạy”:

~~~typescript
// KHÔNG NÊN: biến input không nhận diện thành một quyết định có hiệu lực.
const visibility = isKnown(input) ? input : "PRIVATE";
~~~

Nếu yêu cầu đổi visibility mà hệ thống không hiểu ý định, cách an toàn thường là **trả lỗi hỗ trợ/validation rõ ràng**, để client không lầm tưởng yêu cầu đã được áp dụng.

Đối với input lệnh gây side effect, **fail closed** thường phù hợp hơn việc âm thầm bỏ qua hoặc tự suy đoán enum.

### 9.2. Incoming status từ hệ thống ngoài: có thể cần giữ UNKNOWN

Một adapter đọc trạng thái thanh toán từ provider có thể gặp giá trị mới. Không nên ép mọi giá trị mới thành `FAILED` hoặc `SUCCEEDED` nếu điều đó kích hoạt thay đổi nghiệp vụ sai.

Một kiểu kết quả phản ánh việc không nhận diện:

~~~typescript
// adapters/payment/decodeProviderStatus.ts
export type ProviderPaymentStatus =
  | Readonly<{ kind: "KNOWN"; value: "PENDING" | "SUCCEEDED" | "FAILED" }>
  | Readonly<{ kind: "UNRECOGNIZED"; rawValue: string }>;

export function decodeProviderStatus(raw: unknown): ProviderPaymentStatus {
  switch (raw) {
    case "pending": return { kind: "KNOWN", value: "PENDING" };
    case "succeeded": return { kind: "KNOWN", value: "SUCCEEDED" };
    case "failed": return { kind: "KNOWN", value: "FAILED" };
    default:
      return {
        kind: "UNRECOGNIZED",
        rawValue: typeof raw === "string" ? raw : "<non-string>"
      };
  }
}
~~~

Adapter có thể báo metric có giới hạn, ghi nhận sự kiện cần đối soát và **không kích hoạt chuyển trạng thái không thể đảo ngược** khi enum chưa hiểu. Giá trị raw phải được xử lý như dữ liệu không tin cậy khi đưa vào log hoặc phản hồi.

Sự khác nhau là **ngữ cảnh sử dụng**:

- **Lệnh muốn thay đổi hệ thống:** enum không nhận diện thường phải bị từ chối.
- **Sự kiện/trạng thái từ hệ ngoài:** cần giữ thông tin chưa nhận diện để tra cứu, nâng cấp decoder hoặc trì hoãn quyết định; tránh biến thành một trạng thái miền cụ thể nếu thiếu bằng chứng.
- **Dữ liệu chỉ để hiển thị:** UI có thể dùng nhãn `"Không xác định"` nếu sản phẩm cho phép, nhưng không được thay giá trị gốc trong persistence một cách âm thầm.

## 10. Tương thích xuôi và tương thích ngược khi thêm enum

**Backward compatibility**: client hoặc consumer phiên bản mới vẫn xử lý được dữ liệu/hợp đồng của phiên bản cũ.

**Forward compatibility**: consumer cũ vẫn ứng xử an toàn khi gặp dữ liệu được producer mới tạo ra. Không phải mọi thay đổi đều có thể forward-compatible.

Ví dụ v1 biết `"public"` và `"private"`, v2 bổ sung `"unlisted"`:

- Server v2 nhận request v1 có visibility cũ thì vẫn hiểu.
- Client v1 **chưa chắc** hiểu response visibility `"unlisted"`.
- Chỉ thay đổi union type ở server không làm ứng dụng mobile cũ đột nhiên hỗ trợ trạng thái mới.
- Nếu client cũ phải hoạt động, API có thể cần version riêng, negotiation, hoặc một response contract đã được thiết kế rõ với trạng thái UNKNOWN.
- Không nên tự động map `UNLISTED → PRIVATE` nếu điều đó khiến hiển thị, phân quyền hoặc quyền truy cập bị sai lệch.

### Enum “đóng” và enum “mở”

| Đặc tính | Enum đóng | Enum mở |
| --- | --- | --- |
| Contract | Chỉ nhận một tập giá trị cố định | Có thể nhận giá trị mới chưa được client biết |
| Phù hợp | Command cần quyết định chính xác | Trạng thái đọc/hiển thị, hệ thống tích hợp thay đổi độc lập |
| Hành vi khi gặp giá trị mới | Trả lỗi rõ | Giữ/biểu diễn UNKNOWN, có fallback được thiết kế |
| Rủi ro | Phải phối hợp nâng cấp consumer | Consumer có thể bỏ qua một trường hợp quan trọng |
| Điều kiện an toàn | Validation ở runtime | Logic phân nhánh phải có nhánh không nhận diện |

Không có quy tắc “enum luôn đóng” hoặc “enum luôn mở”. Chọn theo tính chất tác vụ và hậu quả nếu ứng xử sai.

## 11. Dữ liệu không tương thích: phân loại trước khi xử lý

“Không tương thích” có thể là nhiều vấn đề khác nhau:

| Tình huống | Ví dụ | Cách xử lý phù hợp |
| --- | --- | --- |
| **Thiếu field bắt buộc** | Row không có courseId | Báo dữ liệu hỏng/không tái tạo được Entity |
| **Khác kiểu** | Seat limit là `"30"` thay vì number | Chỉ chuyển đổi nếu schema/version định nghĩa rõ |
| **Null không hợp lệ** | Visibility là `null` | Từ chối; không dùng mặc định nếu đó không phải quy tắc |
| **Enum cũ** | `"VISIBLE"` trong v1, nay dùng `"PUBLIC"` | Mapper/migration v1 có quy tắc chuyển rõ |
| **Enum mới** | Provider trả `"processing_review"` | Giữ UNRECOGNIZED và chưa thực hiện quyết định nhạy cảm |
| **Field được đổi tên** | `maxLearners` thành `seatLimit` | Versioned mapper, migration |
| **Thay đổi ngữ nghĩa** | `0` từng là unlimited, nay `null` mới là unlimited | Dựa theo schema version, không suy đoán trên mọi row |
| **Dữ liệu bị hỏng** | Có số âm, ngày không parse được | Quarantine/cảnh báo/migration, không “sửa” ngầm |
| **Producer gửi field mới** | `futureFlag` xuất hiện | Theo chính sách strict/tolerant cho consumer và tính bảo mật |

Điều cần tránh là một hàm kiểu `parseOrDefault(value)` cho mọi dữ liệu. Một số trường hợp hợp lệ nếu có **quy tắc tương thích chính thức**; một số khác phải dừng để bảo toàn tính đúng đắn.

### Không ép dữ liệu hỏng vào Domain Entity

~~~typescript
// Phản ví dụ: dữ liệu persisted sai được "vá" âm thầm.
const seatLimit = Number(row.seat_limit) || 50;
const visibility = row.visibility || "PRIVATE";
const course = new Course(id, ownerId, visibility, seatLimit, true, 0);
~~~

Nếu row có giới hạn `0` được quy định là unlimited trong schema cũ, đoạn trên đổi nó thành 50. Nếu row chứa enum mới chưa biết, đoạn trên có thể ép thành PRIVATE. Cả hai làm thay đổi ngữ nghĩa dữ liệu mà không có quyết định nghiệp vụ rõ ràng.

## 12. Versioned mapper cho dữ liệu lịch sử

Giả sử schema cũ có cấu trúc:

~~~json
{
  "schemaVersion": 1,
  "courseId": "course-42",
  "ownerId": "owner-1",
  "access": "VISIBLE",
  "maxLearners": 0,
  "enrollmentOpen": false,
  "enrolledCount": 0
}
~~~

Ở schema v1, **quy tắc đã được xác nhận**: `access: "VISIBLE"` tương đương PUBLIC; `"HIDDEN"` tương đương PRIVATE; `maxLearners = 0` nghĩa là không giới hạn. Schema v2 dùng `visibility` và `seatLimit: null`.

Mapper nên xử lý theo **schemaVersion**, không dựa trên việc field có giá trị 0 để suy diễn chung.

~~~typescript
// adapters/persistence/parsePersistedCourse.ts
import { Course, Visibility } from "../../domain/Course";

type LegacyRow = Readonly<{
  schemaVersion: 1;
  courseId: string;
  ownerId: string;
  access: "VISIBLE" | "HIDDEN";
  maxLearners: number;
  enrollmentOpen: boolean;
  enrolledCount: number;
}>;

type CurrentRow = Readonly<{
  schemaVersion: 2;
  courseId: string;
  ownerId: string;
  visibility: Visibility;
  seatLimit: number | null;
  enrollmentOpen: boolean;
  enrolledCount: number;
}>;

function fromLegacy(row: LegacyRow): Course {
  const visibility: Visibility =
    row.access === "VISIBLE" ? "PUBLIC" : "PRIVATE";

  const seatLimit = row.maxLearners === 0
    ? null
    : row.maxLearners;

  return new Course(
    row.courseId,
    row.ownerId,
    visibility,
    seatLimit,
    row.enrollmentOpen,
    row.enrolledCount
  );
}

function fromCurrent(row: CurrentRow): Course {
  return new Course(
    row.courseId,
    row.ownerId,
    row.visibility,
    row.seatLimit,
    row.enrollmentOpen,
    row.enrolledCount
  );
}
~~~

Đây là hai phép chuyển đổi chỉ để minh họa cách diễn giải dữ liệu **đã qua validation theo version**, không phải parser chấp nhận bất kỳ row nào. Trong adapter thật, đầu vào phải là `unknown` và được kiểm tra cấu trúc, type, enum cùng version **trước khi được dùng như `LegacyRow` hoặc `CurrentRow`**.

Nếu schema version là 3 nhưng adapter chỉ biết 1 và 2, không nên ép về v2 và hy vọng nó đúng. Có thể trả lỗi `UNSUPPORTED_SCHEMA_VERSION`, đưa bản ghi vào hàng đợi đối soát hoặc từ chối khởi tạo phụ thuộc vào chiến lược vận hành.

### Không biến mapper thành nơi chứa mọi chính sách nghiệp vụ

Mapper chỉ được chuyển đổi **các biểu diễn được chứng minh là tương đương**. Nếu định nghĩa “HIDDEN” đã thay đổi theo quy tắc phân quyền và không còn tương đương PRIVATE, cần migration có phê duyệt của sản phẩm/domain, không được tự map như ví dụ.

Đây là tinh thần **anti-corruption layer**: dữ liệu bên ngoài/legacy được chuyển sang ngôn ngữ miền theo quy tắc rõ và kiểm thử được.

## 13. Chiến lược migration và triển khai tương thích

Khi đổi schema hoặc API contract, việc có mapper chưa đủ. Cần lên kế hoạch cho **nhiều phiên bản đồng thời tồn tại**.

Một quy trình phổ biến là **expand → migrate → contract**:

1. **Expand:** thêm cột hoặc khả năng đọc hai định dạng mà chưa phá consumer cũ.
2. **Deploy reader tương thích:** phiên bản mới đọc được v1 và v2; kiểm thử dữ liệu lịch sử.
3. **Migrate/backfill:** chuyển dữ liệu v1 sang v2 theo quy tắc có thể kiểm chứng, ghi nhận số lượng lỗi.
4. **Đổi writer:** ghi format v2, cân nhắc giai đoạn dual write chỉ khi bảo đảm tính nhất quán.
5. **Quan sát:** xác nhận consumer cũ không còn phụ thuộc định dạng v1.
6. **Contract:** xóa trường/cách đọc cũ khi đã đạt điều kiện tương thích.

Không phải hệ thống nào cũng cần tất cả các bước. Với ứng dụng nhỏ không có triển khai rolling hoặc dữ liệu lịch sử, migration có thể đơn giản hơn. Nhưng với mobile client, queue hoặc nhiều service triển khai độc lập, việc một thời gian tồn tại nhiều phiên bản là rất thường gặp.

### Không đổi ý nghĩa mặc định trong quá trình migration

Nếu v1 dùng `maxLearners = 0` cho unlimited và v2 dùng `seatLimit = null`, migration đúng phải chuyển **0 → null** theo phiên bản, không chuyển sang 0 mới (v2 coi là invalid) hay mặc định 50.

### Thay đổi enum là thay đổi contract

Thêm enum không phải lúc nào là thay đổi tương thích. Nếu consumer dùng exhaustive switch và không có fallback, giá trị mới có thể khiến nó lỗi. Với dữ liệu ghi có tác dụng phụ, việc cũ không hiểu enum mới thường nên dẫn đến từ chối có kiểm soát thay vì hành vi đoán.

## 14. Phân biệt unknown field, unknown enum và unknown version

Ba tình huống này không giống nhau:

- **Unknown field**: client gửi key `futureOption`; có thể là typo, field chưa hỗ trợ hoặc field tấn công mass assignment.
- **Unknown enum**: key `visibility` đã biết nhưng value là `"secret"` chưa được hỗ trợ; xử lý theo ngữ nghĩa của trạng thái.
- **Unknown version**: schema hoặc event version mới có thể thay đổi **ý nghĩa của cả object**, không thể parse bằng quy tắc phiên bản cũ mà không kiểm tra.

Một bảng quyết định:

| Dữ liệu nhận | Command/Write API | Read-only integration / event |
| --- | --- | --- |
| Unknown field | Từ chối hoặc bỏ qua theo hợp đồng được công bố; mặc định nên cân nhắc strict cho thao tác nhạy cảm | Có thể bỏ qua field phụ không ảnh hưởng ý nghĩa; giữ raw nếu cần |
| Unknown enum | Từ chối để không áp dụng sai ý định | Biểu diễn UNKNOWN/unrecognized và trì hoãn quyết định nhạy cảm |
| Unknown version | Từ chối/định tuyến adapter version phù hợp | Lưu/quarantine và báo lỗi tương thích; không suy đoán format |
| Missing required field | Từ chối | Dữ liệu lỗi; không dựng Entity sai |
| Missing optional field | Dùng quy tắc CREATE/PATCH đã định nghĩa | Có thể có fallback nếu contract cho phép |

Đối với dữ liệu nhạy cảm như quyền truy cập, số tiền, thanh toán hoặc trạng thái pháp lý, **mặc định an toàn** thường là không thực thi hành động khi không hiểu hết ý nghĩa của dữ liệu.

## 15. Lỗi cần phân loại rõ qua các boundary

Parser HTTP nên trả lỗi của hợp đồng giao thức:

~~~typescript
type InputErrorCode =
  | "INVALID_OBJECT"
  | "UNKNOWN_FIELD"
  | "EMPTY_PATCH"
  | "UNSUPPORTED_VISIBILITY"
  | "INVALID_SEAT_LIMIT"
  | "INVALID_ENROLLMENT_OPEN";
~~~

Domain Entity nên nêu lỗi invariant:

~~~typescript
type DomainErrorCode =
  | "INVALID_VISIBILITY"
  | "INVALID_SEAT_LIMIT";
~~~

Persistence adapter nên phân biệt lỗi dữ liệu lưu trữ và kỹ thuật:

~~~typescript
type PersistenceProblem =
  | { kind: "UNSUPPORTED_SCHEMA_VERSION"; version: number }
  | { kind: "INVALID_PERSISTED_DATA"; recordId: string }
  | { kind: "TRANSIENT_STORAGE_ERROR" };
~~~

Use Case không cần trả mã SQL cụ thể hoặc exception của serializer. Output adapter có thể map lỗi input thành HTTP 400/422, xung đột version thành 409, dữ liệu lưu trữ hỏng thành lỗi vận hành và cảnh báo phù hợp. Không nên trả raw row, dữ liệu bí mật hoặc stack trace cho người dùng.

Các hệ thống cần khả năng theo dõi nên ghi nhận **loại lỗi, version, tên adapter và correlation ID**. Không ghi nguyên request chứa thông tin nhạy cảm chỉ để gỡ lỗi enum không nhận diện. Có thể thống kê unknown enum ở dạng được kiểm soát, giới hạn cardinality của metric và lấy mẫu log.

## 16. Những sai lầm phổ biến

| Dấu hiệu | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| `value || default` cho boolean, number | `false` và `0` bị thay | Dùng kiểm tra chính xác; cân nhắc `??` khi contract phù hợp |
| `value ?? default` cho field mà `null` có nghĩa xóa | Không thực hiện CLEAR | Dùng KEEP/SET/CLEAR theo ý định |
| Gán default CREATE khi PATCH thiếu field | Ghi đè trạng thái người dùng | Giữ nguyên field vắng mặt |
| `body as Dto` | Dữ liệu JSON không được validate | Parse từ `unknown` tại runtime |
| Ép enum lạ thành giá trị gần nhất | Thay đổi nghiệp vụ không chủ đích | Từ chối hoặc biểu diễn UNRECOGNIZED |
| Thêm enum mới nhưng không xét client cũ | Client cũ crash hoặc hành xử sai | Version/negotiation và test consumer |
| Migrate dữ liệu 0 bằng `Number(x) || 50` | Đổi unlimited thành 50 | Mapper theo schema version có quy tắc chính xác |
| Bỏ qua mọi unknown field trên API ghi | Typo âm thầm, rủi ro mass assignment | Chọn strict input hoặc chính sách tolerant có chủ đích |
| Cho domain import HTTP DTO | Phá Dependency Rule | Định nghĩa kiểu miền ở phía trong, map ở adapter |
| Row legacy không được validate nhưng ép thành Entity | Entity có trạng thái không hợp lệ | Validate/rehydrate/migrate hoặc quarantine |
| Mỗi tầng tự định nghĩa default khác nhau | Hành vi thay đổi theo entry point | Một nguồn chính sách, test nhất quán |
| Lỗi không tương thích được nuốt rồi trả thành công | Mất dữ liệu, che sự cố | Trả lỗi rõ và có quan sát/đối soát |

## 17. Kiểm thử parser: ma trận absent, null, false, zero và enum

Kiểm thử nên tập trung vào **ngữ nghĩa**, không chỉ type của các field.

~~~typescript
// tests/parseCourseSettingsPatch.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  parseCourseSettingsPatch,
  InvalidPatchBody
} from "../adapters/http/parseCourseSettingsPatch";

test("thiếu visibility và enrollmentOpen là KEEP", () => {
  const changes = parseCourseSettingsPatch({
    seatLimit: null
  });

  assert.deepEqual(changes, {
    visibility: { kind: "KEEP" },
    seatLimit: { kind: "CLEAR" },
    enrollmentOpen: { kind: "KEEP" }
  });
});

test("false là SET false, không phải KEEP", () => {
  const changes = parseCourseSettingsPatch({
    enrollmentOpen: false
  });

  assert.deepEqual(changes.enrollmentOpen, {
    kind: "SET",
    value: false
  });
  assert.deepEqual(changes.seatLimit, { kind: "KEEP" });
});

test("seatLimit 0 không thành default hoặc CLEAR", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ seatLimit: 0 }),
    (error: unknown) =>
      error instanceof InvalidPatchBody &&
      error.code === "INVALID_SEAT_LIMIT"
  );
});

test("enum chưa hỗ trợ bị từ chối rõ", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ visibility: "secret" }),
    (error: unknown) =>
      error instanceof InvalidPatchBody &&
      error.code === "UNSUPPORTED_VISIBILITY"
  );
});

test("null không hợp lệ với visibility", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ visibility: null }),
    InvalidPatchBody
  );
});

test("object có field undefined rõ ràng không được coi là thiếu", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ seatLimit: undefined }),
    InvalidPatchBody
  );
});

test("không chấp nhận key lạ hoặc patch rỗng", () => {
  assert.throws(
    () => parseCourseSettingsPatch({ secretFlag: true }),
    InvalidPatchBody
  );
  assert.throws(() => parseCourseSettingsPatch({}), InvalidPatchBody);
});
~~~

Lợi ích của những test này là khẳng định **ý định request được bảo toàn**: `false` không bị mất, `null` không bị đổi thành mặc định và `undefined` không âm thầm được đối xử như vắng mặt khi field thực sự có mặt.

## 18. Kiểm thử Domain và Use Case sau khi parse

### Domain áp dụng KEEP/SET/CLEAR nhưng vẫn giữ invariant

~~~typescript
// tests/Course.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";

test("PATCH không thay trường KEEP", () => {
  const course = new Course(
    "course-42", "owner-1",
    "PUBLIC", 30, true, 10
  );

  course.updateSettings({
    visibility: { kind: "KEEP" },
    seatLimit: { kind: "CLEAR" },
    enrollmentOpen: { kind: "SET", value: false }
  });

  assert.deepEqual(course.snapshot(), {
    courseId: "course-42",
    visibility: "PUBLIC",
    seatLimit: null,
    enrollmentOpen: false
  });
});

test("không được đặt seatLimit thấp hơn số đã ghi danh", () => {
  const course = new Course(
    "course-42", "owner-1",
    "PUBLIC", 30, true, 10
  );

  assert.throws(
    () => course.updateSettings({
      visibility: { kind: "SET", value: "PRIVATE" },
      seatLimit: { kind: "SET", value: 5 },
      enrollmentOpen: { kind: "KEEP" }
    }),
    /INVALID_SEAT_LIMIT/
  );

  // Không thay đổi một phần visibility khi toàn bộ patch không hợp lệ.
  assert.deepEqual(course.snapshot(), {
    courseId: "course-42",
    visibility: "PUBLIC",
    seatLimit: 30,
    enrollmentOpen: true
  });
});
~~~

### Use Case chỉ ghi khi đã xác nhận quyền và trạng thái hợp lệ

~~~typescript
// tests/UpdateCourseSettings.test.ts — ví dụ trọng tâm orchestration
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { UpdateCourseSettings } from "../application/UpdateCourseSettings";

test("actor khác owner không được gọi save", async () => {
  const course = new Course(
    "course-42", "owner-1",
    "PRIVATE", null, false, 0
  );

  let saves = 0;
  const useCase = new UpdateCourseSettings({
    load: async () => ({ course, version: 3 }),
    save: async () => {
      saves++;
      return "SAVED";
    }
  });

  const result = await useCase.execute({
    actorId: "attacker",
    courseId: "course-42",
    visibility: { kind: "SET", value: "PUBLIC" },
    seatLimit: { kind: "KEEP" },
    enrollmentOpen: { kind: "KEEP" }
  });

  assert.deepEqual(result, { kind: "REJECTED", reason: "FORBIDDEN" });
  assert.equal(saves, 0);
});

test("version conflict không báo cập nhật thành công", async () => {
  const course = new Course(
    "course-42", "owner-1",
    "PRIVATE", null, false, 0
  );

  const useCase = new UpdateCourseSettings({
    load: async () => ({ course, version: 3 }),
    save: async () => "VERSION_CONFLICT"
  });

  const result = await useCase.execute({
    actorId: "owner-1",
    courseId: "course-42",
    visibility: { kind: "KEEP" },
    seatLimit: { kind: "SET", value: 20 },
    enrollmentOpen: { kind: "KEEP" }
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "VERSION_CONFLICT"
  });
});
~~~

Trong test xung đột, object Course ở bộ nhớ có thể đã được thay đổi trước khi adapter từ chối lưu. Điều đó không đồng nghĩa trạng thái persisted đã đổi. Nếu cùng object được chia sẻ qua nhiều request, cần thiết kế ownership/Unit of Work hoặc áp dụng thay đổi trên bản riêng; tránh để object thất bại được tái sử dụng như thể đã commit.

## 19. Contract test và kiểm thử tương thích

Unit test parser và Domain chưa bảo vệ được **dữ liệu lịch sử, nhiều phiên bản client và hệ thống ngoài**. Với hệ thống có dữ liệu cũ, nên thêm:

| Test | Tình huống | Kết quả cần kiểm chứng |
| --- | --- | --- |
| **Legacy row v1** | `maxLearners = 0` | Được chuyển sang `seatLimit = null` |
| **Legacy access enum** | `VISIBLE/HIDDEN` | Ánh xạ theo quy tắc v1 đã xác nhận |
| **Unsupported version** | `schemaVersion = 3` | Không bị parse nhầm như v1/v2 |
| **Invalid stored data** | `seatLimit = -2` | Không tạo Domain Entity sai |
| **New enum value** | Client cũ nhận `unlisted` | Có fallback/contract rõ hoặc version phù hợp |
| **Unknown provider status** | Provider trả giá trị mới | Không bị chuyển thành SUCCEEDED/FAILED tùy tiện |
| **Patch semantics** | Missing, null, false, zero qua HTTP thật | Ánh xạ giữ nguyên đúng nghĩa |
| **Concurrency** | Hai actor cập nhật version cũ | Không có lost update |
| **Security** | Body có `ownerId` hoặc key không được phép | Không thay đổi quyền sở hữu Entity |

Nếu sử dụng schema validation library, hãy kiểm tra **hành vi runtime** chứ không chỉ thấy rằng TypeScript compile được. Một số thư viện có chế độ strip unknown keys mặc định, một số hỗ trợ passthrough hoặc strict; cấu hình phải phản ánh hợp đồng API và được khóa bằng test.

### Dữ liệu lỗi cần có đường xử lý vận hành

Trong pipeline event hoặc database migration, nên có một cơ chế riêng để ghi nhận đối tượng không tương thích: dead-letter queue, bảng quarantine, báo cáo migration, hoặc cảnh báo có correlation ID. Đừng silently drop một giao dịch tài chính chỉ vì parser không hiểu enum mới.

## 20. Quy trình ra quyết định tại mỗi boundary

Có thể dùng chuỗi câu hỏi sau khi nhận dữ liệu ngoài:

1. **Nguồn nào?** HTTP input, message/event, SDK response, database row hay file import?
2. **Phiên bản contract nào?** Không có version có thể là rủi ro nếu ngữ nghĩa đã thay đổi.
3. **Trường có thật sự vắng mặt không?** Kiểm tra own-property hoặc cấu trúc parser thích hợp.
4. **Nếu có null, ý nghĩa là gì?** CLEAR, reset, unknown hay invalid?
5. **Nếu có 0, false hoặc chuỗi rỗng, đó có phải giá trị hợp lệ?** Không dùng truthiness thay quy tắc.
6. **Mặc định được phép ở bước này không?** CREATE có thể dùng; PATCH thường phải giữ giá trị hiện tại khi absent.
7. **Enum có được nhận diện không?** Command unknown cần từ chối; status unknown có thể cần giữ/đối soát.
8. **Có cần quy tắc migration không?** Dựa trên version, không suy đoán.
9. **Dữ liệu đã đủ hợp lệ để tạo Domain Model chưa?** Factory/Entity bảo vệ invariant.
10. **Nếu ghi, có race condition không?** Kiểm tra transaction, version và constraint.
11. **Khi không tương thích, trả lỗi gì và quan sát thế nào?** Không che lỗi bằng default.
12. **Có cần bảo vệ client cũ không?** Test hợp đồng ngược/xuôi trước khi phát hành.

### Checklist cho code review

- [ ] Dữ liệu ở adapter được đọc như `unknown` trước khi parse runtime.
- [ ] Có quy tắc riêng cho absent, `null`, `false`, `0` và `""`.
- [ ] Không dùng `||` để tạo mặc định nếu `false`/`0` là giá trị hợp lệ.
- [ ] Không dùng `??` nếu `null` mang ý nghĩa CLEAR/reset khác mặc định.
- [ ] CREATE và PATCH có ý nghĩa trường vắng mặt được ghi rõ.
- [ ] Use Case Input thể hiện ý định thay đổi, không chứa cú pháp JSON/HTTP.
- [ ] Domain giữ invariant mà không import adapter, framework hay application.
- [ ] Enum unknown có chiến lược riêng cho command, read status và dữ liệu persisted.
- [ ] Không chuyển đổi schema legacy khi chưa biết version và ngữ nghĩa lịch sử.
- [ ] Unknown field được xử lý theo chính sách công bố, không mass-assign.
- [ ] Có test giá trị biên, backward/forward compatibility và concurrency.
- [ ] Dữ liệu không tương thích có khả năng phát hiện, cảnh báo và xử lý lại.

## 21. Câu hỏi vận dụng

**A.** Khóa học đang mở đăng ký. Client gửi PATCH `{ "enrollmentOpen": false }`, parser dùng `body.enrollmentOpen || true`. Kết quả nào xảy ra?

**Đáp án:** Parser tạo true vì false là falsy, trái ý định đóng đăng ký. Cần kiểm tra field có mặt và giữ false.

**B.** Khóa học hiện có seatLimit 30. Client PATCH chỉ gửi `{ "visibility": "public" }`. Có được ghi seatLimit về mặc định null không?

**Đáp án:** Không, nếu hợp đồng nói PATCH thiếu field nghĩa là giữ nguyên. SeatLimit phải là KEEP.

**C.** Với hợp đồng `seatLimit: null` nghĩa là unlimited, có nên viết `seatLimit ?? 50` không?

**Đáp án:** Không. Biểu thức đó biến null thành 50. Cần diễn đạt CLEAR rõ ràng.

**D.** Client gửi `visibility: "secret"` và hệ thống không biết giá trị này. Có nên tự chuyển sang PRIVATE?

**Đáp án:** Không khi đây là lệnh thay đổi có tác dụng phụ. Từ chối có mã lỗi phù hợp, không giả vờ hiểu ý định.

**E.** Payment provider có trạng thái mới `"under_review"`. Adapter hiện chỉ biết pending, succeeded và failed. Nên làm gì?

*Gợi ý:* Tránh map bừa thành failed hoặc succeeded. Giữ trạng thái chưa nhận diện, quan sát và trì hoãn quyết định nhạy cảm cho đến khi cập nhật hợp đồng.

**F.** Row v1 dùng `maxLearners: 0` cho không giới hạn; schema v2 dùng `seatLimit: null`. Có nên chuyển mọi số 0 trong mọi schema thành null?

**Đáp án:** Không. Chỉ chuyển theo schema/version có ngữ nghĩa v1 được xác nhận. Schema khác có thể định nghĩa 0 khác.

**G.** Dữ liệu persisted có visibility không thuộc enum miền. Vì sao không ép kiểu `as Visibility` để tạo Course?

**Đáp án:** Ép kiểu không kiểm tra runtime. Nó cho phép Entity chứa trạng thái không được miền hỗ trợ; cần migration hợp lệ hoặc báo/quarantine dữ liệu không tương thích.

**H.** Actor khác chủ khóa học gửi PATCH với body có cả `ownerId` mới. Đâu là nguy cơ nếu controller dùng `Object.assign(course, body)`?

**Đáp án:** Mass assignment có thể sửa trường mà client không được phép. Parser dùng allowlist; Use Case kiểm tra quyền; Entity giữ bất biến và adapter không tự thay quyền sở hữu.

**I.** Hai request cùng cập nhật Course version 8. Một request đã lưu version 9, request kia vẫn muốn ghi trên version 8. Parser đã hợp lệ thì đủ để ghi chưa?

**Đáp án:** Chưa. Dữ liệu hợp lệ không ngăn lost update. Repository cần optimistic concurrency hoặc cơ chế tương đương để từ chối/giải quyết xung đột.

## 22. Tổng kết

Đối với dữ liệu biên, **đúng kiểu chưa chắc đúng ý nghĩa**. Một hệ thống Clean Architecture cần tách rõ:

- **Adapter** đọc dữ liệu chưa tin cậy, phân biệt absent/null/false/0, parse enum và chuyển giao thức thành ý định.
- **Use Case Input** diễn đạt KEEP/SET/CLEAR hoặc các thao tác rõ nghĩa, không phụ thuộc cú pháp JSON.
- **Domain** sở hữu quy tắc giá trị hợp lệ và bất biến Entity; không nhận trạng thái sai chỉ vì mapper “đoán mặc định”.
- **Persistence adapter** chuyển đổi schema theo phiên bản, thực thi transaction/version và không ép dữ liệu lịch sử sai vào mô hình miền.
- **Output adapter** chuyển kết quả và lỗi thành contract dành cho consumer; không tự gửi enum mới mà client cũ không thể hiểu nếu chưa có chiến lược tương thích.
- **Kiểm thử và quan sát** xác nhận các trường hợp biên, dữ liệu lịch sử và lỗi không tương thích không bị nuốt âm thầm.

Một câu hỏi thiết kế cần đặt trước mọi phép mặc định hoặc chuyển đổi là: **“Ta có thật sự biết producer muốn nói gì bằng giá trị này, và việc chuyển đổi có giữ nguyên ngữ nghĩa khi thay client, schema hoặc phiên bản không?”**
