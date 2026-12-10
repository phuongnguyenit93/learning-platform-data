# Tách model và transaction từng bước khi đã có kiểm thử bảo vệ hành vi

## 1. Vì sao phải refactor theo từng bước?

Một hệ thống đang chạy có thể dùng cùng một ORM model cho database, nghiệp vụ và API. Một service lớn vừa kiểm tra điều kiện đăng ký, ghi Enrollment, tăng số chỗ đã dùng, gọi payment provider và gửi thông báo trong một transaction dài. Cấu trúc này khó thay đổi, nhưng thay một lần dễ làm thay đổi hành vi mà người dùng đang phụ thuộc.

Tái cấu trúc an toàn cần hai việc:

- **Bảo vệ hành vi hiện tại:** viết characterization tests mô tả kết quả mà hệ thống đang cung cấp trước khi đổi cấu trúc.
- **Thu hẹp phạm vi thay đổi:** tách model, mapper và transaction boundary từng bước; sau mỗi bước chạy lại bộ test liên quan.

Kiểm thử bảo vệ hành vi không có nghĩa mọi implementation hiện tại đều đúng về nghiệp vụ. Nó tạo đường cơ sở để phân biệt thay đổi cấu trúc với thay đổi hành vi. Nếu phát hiện hành vi hiện tại là bug, hãy ghi nhận và sửa nó trong một thay đổi có chủ đích, với test mô tả hành vi mới.

### Kết quả học tập

Sau bài này, người học có thể:

1. Lập characterization tests trước khi thay đổi code legacy.
2. Tách Domain Entity, persistence model và API model mà vẫn giữ transaction hiện tại.
3. Đặt mapper tại adapter sở hữu schema nguồn và đích.
4. Trích transaction thành Unit of Work hoặc port do Application định nghĩa.
5. Giữ các invariant cần atomicity trong cùng local transaction.
6. Nhận biết khi nào cần outbox/Saga thay cho transaction dài xuyên dịch vụ.
7. Chia refactor thành commit nhỏ có thể kiểm tra và rollback.

## 2. Khóa hành vi trước khi thay cấu trúc

Trước khi sửa, ghi lại hành trình và những điều caller có thể quan sát:

| Hành vi | Điều cần xác minh |
| --- | --- |
| Đăng ký hợp lệ | Tạo đúng một Enrollment và trả đúng mã/trạng thái |
| Khóa học đã đóng | Từ chối đăng ký, không ghi dữ liệu |
| Hết chỗ | Từ chối theo contract hiện tại |
| Đã đăng ký trước đó | Không tạo bản ghi trùng |
| Lỗi khi ghi dữ liệu | Các thay đổi trong transaction được rollback |
| Caller không thuộc tenant | Không đọc hoặc sửa Enrollment ngoài phạm vi |

Test đầu tiên nên đi qua public entry point hoặc service boundary đang được sử dụng, không phụ thuộc private method. Nó mô tả kết quả hiện tại trước khi tách class và file.

~~~ts
it("đăng ký hợp lệ tạo một Enrollment và trả trạng thái đã xác nhận", async () => {
  const result = await legacyRegistrationService.register({
    learnerId: "learner-7",
    courseId: "course-9",
    tenantId: "school-1",
  });

  expect(result).toMatchObject({ status: "CONFIRMED" });
  expect(await db.enrollment.count({
    where: { learnerId: "learner-7", courseId: "course-9" },
  })).toBe(1);
});
~~~

Ví dụ dùng Vitest/Jest và database test đã seed khóa học hợp lệ. Thêm test cho các nhánh lỗi và transaction rollback trước khi thay cấu trúc. Không chỉ snapshot toàn bộ ORM object; tập trung vào contract và side effect quan trọng.

## 3. Lập bản đồ model và transaction hiện tại

Trước khi tách, xác định ai sở hữu dữ liệu và thao tác nào phải cùng commit:

| Thành phần hiện tại | Trách nhiệm | Đích refactor |
| --- | --- | --- |
| ORM Enrollment model | Schema lưu trữ và đôi khi cả business rule | Persistence row ở adapter |
| Service đăng ký lớn | Điều phối và kiểm tra nghiệp vụ | Application Use Case |
| Điều kiện khóa học/ghi danh | Invariant nghiệp vụ | Domain policy/entity |
| Chuyển row thành response | Presentation mapping | Presenter/API adapter |
| ORM transaction callback | Atomicity của database | Unit of Work adapter |
| Gọi payment/email | Side effect ngoài database | Integration adapter và workflow riêng |

Vẽ transaction hiện tại: những câu lệnh nào cùng database, invariant nào phụ thuộc vào việc chúng cùng commit, và thao tác nào gọi network. Không tách transaction chỉ vì callback quá dài; trước tiên phải hiểu tính nguyên tử nào đang bảo vệ dữ liệu.

~~~mermaid
flowchart TB
  OLD["Legacy service"]
  TX["Một DB transaction lớn"]
  CHECK["Kiểm tra khóa học / học viên"]
  WRITE["Insert Enrollment"]
  COUNT["Cập nhật số chỗ"]
  PAY["Gọi payment provider"]
  MAIL["Gửi email"]
  OLD --> TX
  TX --> CHECK
  CHECK --> WRITE
  WRITE --> COUNT
  COUNT --> PAY
  PAY --> MAIL
~~~

Sơ đồ cho thấy một rủi ro thường gặp: transaction database bị giữ trong lúc chờ network. Database transaction không thể rollback một khoản tiền đã capture hoặc một email đã gửi. Các side effect ngoài database cần được thiết kế riêng.

## 4. Bước 1: tách model nhưng giữ nguyên transaction

Đừng đồng thời đổi schema, business rule, transaction và API response. Bước đầu chỉ tạo model có ownership rõ và mapper ở adapter; transaction vẫn bao quanh đúng các thao tác database như trước.

Domain model giữ khái niệm và trạng thái hợp lệ:

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus = "CONFIRMED" | "CANCELLED";

export type Enrollment = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
  createdAt: Date;
}>;

export function confirmEnrollment(input: {
  id: string;
  learnerId: string;
  courseId: string;
  courseIsOpen: boolean;
  remainingSeats: number;
  createdAt: Date;
}): Enrollment {
  if (!input.courseIsOpen) throw new Error("COURSE_CLOSED");
  if (input.remainingSeats <= 0) throw new Error("COURSE_FULL");
  return {
    id: input.id,
    learnerId: input.learnerId,
    courseId: input.courseId,
    status: "CONFIRMED",
    createdAt: new Date(input.createdAt),
  };
}
~~~

Persistence row phản ánh schema database, có thể giữ tên cột khác:

~~~ts
// src/adapters/persistence/enrollment-row.ts
export type EnrollmentRow = {
  enrollment_id: string;
  learner_id: string;
  course_id: string;
  status: string;
  created_at: Date | string;
};
~~~

Mapper thuộc persistence adapter:

~~~ts
// src/adapters/persistence/enrollment-mapper.ts
import type { Enrollment, EnrollmentStatus } from
  "../../domain/enrollment";
import type { EnrollmentRow } from "./enrollment-row";

export class PersistenceMappingError extends Error {}

function parseStatus(value: string): EnrollmentStatus {
  switch (value) {
    case "confirmed": return "CONFIRMED";
    case "cancelled": return "CANCELLED";
    default:
      throw new PersistenceMappingError("Unknown enrollment status");
  }
}

export function toDomain(row: EnrollmentRow): Enrollment {
  const createdAt = row.created_at instanceof Date
    ? row.created_at
    : new Date(row.created_at);
  if (Number.isNaN(createdAt.getTime())) {
    throw new PersistenceMappingError("Invalid created_at");
  }
  if (!row.enrollment_id || !row.learner_id || !row.course_id) {
    throw new PersistenceMappingError("Missing enrollment identity");
  }
  return {
    id: row.enrollment_id,
    learnerId: row.learner_id,
    courseId: row.course_id,
    status: parseStatus(row.status),
    createdAt,
  };
}

export function toRow(entity: Enrollment): EnrollmentRow {
  return {
    enrollment_id: entity.id,
    learner_id: entity.learnerId,
    course_id: entity.courseId,
    status: entity.status.toLowerCase(),
    created_at: entity.createdAt,
  };
}
~~~

Không copy nguyên ORM object vào Domain. Mapper cần xử lý enum lạ, ngày không hợp lệ và field nullable một cách tường minh; không tự gán giá trị mặc định có thể che lỗi dữ liệu. Trong bước này, repository cũ có thể gọi mapper nhưng vẫn chạy trong transaction cũ. Nhờ vậy, thay đổi model chưa làm thay đổi tính nguyên tử.

### 4.1. Kiểm thử mapper trước khi chuyển consumer

~~~ts
it("map row sang Domain và giữ nguyên thời điểm", () => {
  const entity = toDomain({
    enrollment_id: "enr-42",
    learner_id: "learner-7",
    course_id: "course-9",
    status: "confirmed",
    created_at: "2026-12-10T08:00:00.000Z",
  });

  expect(entity.status).toBe("CONFIRMED");
  expect(entity.createdAt.toISOString())
    .toBe("2026-12-10T08:00:00.000Z");
});

it("từ chối status không được hỗ trợ", () => {
  expect(() => toDomain({
    enrollment_id: "enr-42",
    learner_id: "learner-7",
    course_id: "course-9",
    status: "archived",
    created_at: "2026-12-10T08:00:00.000Z",
  })).toThrow(PersistenceMappingError);
});
~~~

Test mapper xác minh chuyển đổi ở boundary. Characterization test vẫn cần chạy để chứng minh hành vi public không đổi.

## 5. Bước 2: tách Application Use Case khỏi service legacy

Sau khi Domain model và mapper ổn định, trích phần điều phối thành Use Case. Use Case nhận input rõ ràng, gọi port và trả output model của Application. Trong bước này, có thể tạm thời giữ implementation repository cũ ở adapter.

~~~ts
// src/application/register-enrollment-ports.ts
import type { Enrollment } from "../domain/enrollment";

export type CourseSnapshot = Readonly<{
  id: string;
  isOpen: boolean;
  remainingSeats: number;
}>;

export interface RegistrationTransaction {
  findCourse(courseId: string): Promise<CourseSnapshot | null>;
  hasActiveEnrollment(learnerId: string, courseId: string): Promise<boolean>;
  saveEnrollment(enrollment: Enrollment): Promise<void>;
  incrementEnrolledCount(courseId: string): Promise<void>;
}

export interface RegistrationUnitOfWork {
  execute<T>(
    work: (transaction: RegistrationTransaction) => Promise<T>,
  ): Promise<T>;
}
~~~

Use Case giữ toàn bộ thao tác cần atomicity trong một lần gọi Unit of Work:

~~~ts
// src/application/register-enrollment.ts
import { confirmEnrollment } from "../domain/enrollment";
import type { RegistrationUnitOfWork } from
  "./register-enrollment-ports";

export class CourseNotFound extends Error {}
export class DuplicateEnrollment extends Error {}

export class RegisterEnrollment {
  constructor(
    private readonly unitOfWork: RegistrationUnitOfWork,
    private readonly newId: () => string,
    private readonly now: () => Date,
  ) {}

  execute(input: {
    learnerId: string;
    courseId: string;
  }): Promise<{ enrollmentId: string; status: "CONFIRMED" }> {
    return this.unitOfWork.execute(async (tx) => {
      const course = await tx.findCourse(input.courseId);
      if (!course) throw new CourseNotFound();
      if (await tx.hasActiveEnrollment(input.learnerId, input.courseId)) {
        throw new DuplicateEnrollment();
      }

      const enrollment = confirmEnrollment({
        id: this.newId(),
        learnerId: input.learnerId,
        courseId: input.courseId,
        courseIsOpen: course.isOpen,
        remainingSeats: course.remainingSeats,
        createdAt: this.now(),
      });

      await tx.saveEnrollment(enrollment);
      await tx.incrementEnrolledCount(course.id);
      return {
        enrollmentId: enrollment.id,
        status: enrollment.status,
      };
    });
  }
}
~~~

ID và thời gian được inject để test xác định. Trong production, composition root cung cấp implementation thật. Kiểm tra duplicate ở Use Case không thay thế unique constraint hoặc concurrency control ở database; hai request đồng thời vẫn có thể cùng vượt qua bước kiểm tra. Adapter/database phải bảo vệ invariant bằng constraint, locking hoặc conditional write thích hợp.

## 6. Bước 3: chuyển transaction sang Unit of Work adapter

Unit of Work là port thuộc Application; implementation dùng transaction API của database nằm trong adapter. Ví dụ rút gọn:

~~~ts
// src/adapters/persistence/prisma-registration-unit-of-work.ts
import type { PrismaClient } from "@prisma/client";
import type {
  RegistrationTransaction,
  RegistrationUnitOfWork,
} from "../../application/register-enrollment-ports";
import { toRow } from "./enrollment-mapper";

export class PrismaRegistrationUnitOfWork
  implements RegistrationUnitOfWork {
  constructor(private readonly db: PrismaClient) {}

  execute<T>(
    work: (transaction: RegistrationTransaction) => Promise<T>,
  ): Promise<T> {
    return this.db.$transaction(async (dbTx) => {
      const transaction: RegistrationTransaction = {
        async findCourse(courseId) {
          const course = await dbTx.course.findUnique({
            where: { id: courseId },
          });
          if (!course) return null;
          return {
            id: course.id,
            isOpen: course.status === "OPEN",
            remainingSeats: course.capacity - course.enrolledCount,
          };
        },
        async hasActiveEnrollment(learnerId, courseId) {
          const existing = await dbTx.enrollment.findFirst({
            where: {
              learnerId,
              courseId,
              status: { in: ["confirmed", "pending"] },
            },
            select: { enrollment_id: true },
          });
          return existing !== null;
        },
        async saveEnrollment(enrollment) {
          await dbTx.enrollment.create({ data: toRow(enrollment) });
        },
        async incrementEnrolledCount(courseId) {
          await dbTx.course.update({
            where: { id: courseId },
            data: { enrolledCount: { increment: 1 } },
          });
        },
      };
      return work(transaction);
    });
  }
}
~~~

Đây là pseudocode theo kiểu Prisma; tên bảng, field và kiểu transaction cần khớp schema thật. Điều quan trọng là tất cả thao tác database trong callback dùng cùng dbTx. Không lấy db client bên ngoài callback để ghi một phần dữ liệu khác transaction.

### 6.1. Test Use Case với fake Unit of Work

~~~ts
import { it, expect, vi } from "vitest";

it("lưu Enrollment và tăng số chỗ đã dùng trong cùng UoW", async () => {
  const saved: Enrollment[] = [];
  const calls: string[] = [];
  const transaction: RegistrationTransaction = {
    findCourse: vi.fn().mockResolvedValue({
      id: "course-9",
      isOpen: true,
      remainingSeats: 3,
    }),
    hasActiveEnrollment: vi.fn().mockResolvedValue(false),
    saveEnrollment: async (value) => {
      calls.push("save");
      saved.push(value);
    },
    incrementEnrolledCount: async () => {
      calls.push("increment");
    },
  };
  const unitOfWork: RegistrationUnitOfWork = {
    execute: async (work) => work(transaction),
  };
  const useCase = new RegisterEnrollment(
    unitOfWork,
    () => "enr-42",
    () => new Date("2026-12-10T08:00:00.000Z"),
  );

  const result = await useCase.execute({
    learnerId: "learner-7",
    courseId: "course-9",
  });

  expect(result).toEqual({
    enrollmentId: "enr-42",
    status: "CONFIRMED",
  });
  expect(saved).toHaveLength(1);
  expect(calls).toEqual(["save", "increment"]);
});
~~~

Fake này kiểm tra điều phối của Use Case. Nó không chứng minh database rollback thật; cần integration test với adapter và database test.

### 6.2. Integration test cho rollback của Unit of Work

~~~ts
it("rollback insert khi một thao tác sau đó thất bại", async () => {
  const before = await testDb.enrollment.count();

  await expect(unitOfWork.execute(async (tx) => {
    await tx.saveEnrollment(validEnrollment);
    throw new Error("force rollback");
  })).rejects.toThrow("force rollback");

  expect(await testDb.enrollment.count()).toBe(before);
});
~~~

Test cần chạy với database thật dùng cho integration test. Nó xác minh insert đã thực hiện trong callback không được commit khi callback thất bại. Bổ sung test tương tự cho mọi invariant cần cùng transaction, chẳng hạn insert Enrollment và tăng enrolled count.

## 7. Bước 4: tách API model sau khi Application contract ổn định

Không để controller trả ORM row. Application trả output model ổn định; HTTP adapter chuyển nó sang public contract:

~~~ts
export type EnrollmentResult = Readonly<{
  enrollmentId: string;
  status: "CONFIRMED";
}>;

export type RegisterEnrollmentResponse = Readonly<{
  id: string;
  state: "confirmed";
}>;

export function toRegisterEnrollmentResponse(
  result: EnrollmentResult,
): RegisterEnrollmentResponse {
  return {
    id: result.enrollmentId,
    state: "confirmed",
  };
}
~~~

Test mapper để xác nhận response không phụ thuộc ORM field:

~~~ts
it("chuyển Application result thành API contract", () => {
  expect(toRegisterEnrollmentResponse({
    enrollmentId: "enr-42",
    status: "CONFIRMED",
  })).toEqual({
    id: "enr-42",
    state: "confirmed",
  });
});
~~~

Nếu API cũ đã công bố field hoặc status khác, giữ nguyên contract trong đợt refactor. Đổi API là thay đổi sản phẩm riêng, cần versioning hoặc migration cho client, không nên vô tình đi kèm việc tách model.

## 8. Tách transaction: giữ atomicity ở nơi invariant yêu cầu

Sau khi Unit of Work được trích ra, có thể nhìn thấy rõ transaction đang bảo vệ điều gì. Với các thao tác cùng database và phải cùng đúng/sai, giữ chúng trong một local transaction:

- Insert Enrollment và cập nhật số chỗ.
- Ghi aggregate và outbox event tương ứng.
- Cập nhật trạng thái workflow và ghi inbox receipt.

Không tách chúng thành hai transaction chỉ để làm method ngắn hơn. Nếu transaction A commit nhưng transaction B thất bại, hệ thống có thể để lại dữ liệu lệch.

Ngược lại, không giữ transaction database mở trong lúc gọi HTTP đến payment provider hoặc gửi email. Network có thể chậm, timeout hoặc trả kết quả không xác định; database lock bị giữ lâu và rollback không thể đảo ngược side effect bên ngoài.

### 8.1. Chuyển side effect ngoài database sang outbox

Khi thanh toán cần thực hiện bất đồng bộ, một bước đầu có thể:

1. Ghi Enrollment ở trạng thái PENDING.
2. Ghi PaymentCaptureRequested vào outbox.
3. Commit cả hai trong cùng transaction.
4. Worker publish command và gọi payment provider ngoài transaction database.
5. Consumer cập nhật Enrollment thành CONFIRMED hoặc chuyển workflow sang trạng thái cần xử lý.

~~~mermaid
sequenceDiagram
  participant API as HTTP Adapter
  participant APP as Application
  participant DB as Database
  participant W as Outbox Worker
  participant PAY as Payment Provider
  API->>APP: Register
  APP->>DB: Save PENDING Enrollment + outbox
  DB-->>APP: Commit
  W->>DB: Claim outbox
  W->>PAY: Capture with idempotency key
  PAY-->>W: Result
  W->>DB: Update workflow / Enrollment
~~~

Đây là thay đổi semantics: caller có thể nhận PROCESSING thay vì CONFIRMED ngay lập tức. Chỉ thực hiện khi sản phẩm chấp nhận trạng thái trung gian và có API/read model để theo dõi. Cần thêm idempotency key, retry, reconciliation khi timeout, và compensation nếu nghiệp vụ yêu cầu. Outbox giải quyết việc ghi state cùng message; nó không tự bảo đảm payment thành công hoặc workflow cuối cùng hoàn tất.

### 8.2. Test cho trạng thái bất đồng bộ

Khi chuyển sang outbox, characterization tests cũ cần được cập nhật có chủ đích theo contract mới:

- Sau request đầu tiên, Enrollment ở PENDING và outbox có đúng một command.
- Publish lại cùng message không tạo capture trùng.
- Payment thành công chuyển Enrollment sang CONFIRMED.
- Payment bị từ chối chuyển sang kết quả nghiệp vụ đã định nghĩa và giải phóng chỗ nếu cần.
- Timeout không bị coi là decline; workflow được reconcile theo idempotency key.

Không sửa test cũ chỉ để làm CI xanh. Ghi rõ test nào đang bảo vệ contract cũ, test nào chứng minh contract mới sau quyết định thay đổi sản phẩm.

## 9. Trình tự refactor có thể review và rollback

| Bước | Thay đổi | Kiểm tra trước khi tiếp tục |
| --- | --- | --- |
| 0 | Characterization tests cho hành vi hiện tại | Happy path, failure path, authorization, atomicity |
| 1 | Tạo Domain model và mapper | Mapper tests; characterization tests vẫn xanh |
| 2 | Tách Application Use Case | Unit tests với fake port; public contract không đổi |
| 3 | Tách Unit of Work adapter | Integration test transaction/rollback |
| 4 | Tách API response model/mapper | API contract tests; không lộ field nội bộ |
| 5 | Di chuyển network side effect ra ngoài DB transaction nếu cần | Outbox, idempotency, retry/reconciliation tests |
| 6 | Xóa đường code legacy đã được thay thế | Toàn bộ test và architecture checks xanh |

Mỗi bước nên là một commit nhỏ, có thể review và revert độc lập. Tránh vừa đổi schema, đổi public API, thay transaction isolation và viết lại Use Case trong cùng một thay đổi lớn.

## 10. Những sai lầm thường gặp

- **Tách model và transaction cùng lúc:** khi test fail khó xác định nguyên nhân.
- **Không có characterization tests:** không biết refactor đã đổi hành vi nào.
- **Tách transaction chỉ để code ngắn:** làm mất atomicity giữa các invariant.
- **Giữ network call trong DB transaction:** lock kéo dài và rollback không đảo được side effect.
- **Mapper trả default cho dữ liệu lạ:** che giấu schema drift hoặc dữ liệu hỏng.
- **Dual write vào model cũ và mới không có kế hoạch:** hai nguồn dữ liệu có thể lệch nhau.
- **Chạy song song hai implementation nhưng không so sánh kết quả:** không phát hiện khác biệt hành vi.
- **Xóa legacy path trước khi consumer chuyển hết:** tạo lỗi runtime khó khôi phục.
- **Đổi API contract ngoài ý muốn:** client bị ảnh hưởng dù mục tiêu chỉ là refactor nội bộ.
- **Fake test được coi là bằng chứng transaction:** chỉ database integration test mới xác minh rollback thật.

## 11. Checklist review

- [ ] Có characterization tests cho hành vi hiện tại trước khi sửa.
- [ ] Đã ghi rõ invariant nào cần atomicity.
- [ ] Domain model không import ORM/framework.
- [ ] Persistence row và API model có ownership rõ.
- [ ] Mapper nằm ở adapter và xử lý enum/date/null không hợp lệ.
- [ ] Use Case phụ thuộc port do Application sở hữu.
- [ ] Unit of Work giữ các ghi database cần commit/rollback cùng nhau.
- [ ] Integration test xác minh rollback với database thật.
- [ ] Unique constraint/concurrency control bảo vệ invariant trước request đồng thời.
- [ ] Network side effect không chạy trong transaction database dài.
- [ ] Nếu dùng outbox/Saga, có idempotency, retry, reconciliation và trạng thái trung gian.
- [ ] API contract cũ được giữ nguyên trừ khi có quyết định versioning riêng.
- [ ] Mỗi bước có thể review, test và revert độc lập.

## 12. Bài tập thực hành

Một service đăng ký khóa học hiện dùng ORM model trực tiếp trong controller, kiểm tra số chỗ, insert Enrollment, tăng enrolledCount và gọi payment provider trong cùng transaction. Không có test rollback.

**Yêu cầu:**

1. Viết characterization tests cho đăng ký thành công, khóa học đóng, hết chỗ, duplicate và lỗi ghi dữ liệu.
2. Tạo Domain Entity và persistence row riêng; viết mapper hai chiều.
3. Giữ nguyên transaction trong khi chuyển mapper vào repository adapter.
4. Trích RegisterEnrollment Use Case và port theo capability.
5. Trích Unit of Work adapter, bảo đảm insert và increment cùng commit.
6. Viết integration test buộc thao tác thứ hai thất bại và xác minh thao tác đầu rollback.
7. Tách API response mapper và bảo đảm public contract không đổi.
8. Đề xuất cách đưa payment ra outbox mà không giữ DB transaction trong lúc gọi provider.
9. Liệt kê test mới cần có cho PENDING, retry, idempotency và timeout.

**Gợi ý tự đánh giá:** mỗi bước refactor có bằng chứng rằng hành vi cần giữ vẫn được bảo vệ. Model mới không biết ORM; Application không biết framework; các invariant cần atomicity vẫn nằm trong cùng transaction. Nếu chuyển sang bất đồng bộ, trạng thái và contract thay đổi phải được mô tả, kiểm thử và chấp thuận riêng.

## 13. Tổng kết

Tách model và transaction an toàn bắt đầu bằng characterization tests, sau đó chuyển từng trách nhiệm qua boundary rõ ràng. Tách Domain khỏi persistence và API bằng mapper trước; trích Use Case và Unit of Work tiếp theo; chỉ thay đổi transaction semantics khi đã hiểu invariant và có phương án cho trạng thái trung gian.

Giữ các thao tác cùng database cần atomicity trong một local transaction. Đưa network side effect ra ngoài transaction và dùng outbox/Saga khi workflow cần nhiều bước commit, đồng thời bổ sung idempotency, retry và reconciliation. Với các bước nhỏ, test được và có thể revert, hệ thống tiến dần đến Clean Architecture mà hành vi quan trọng vẫn được bảo vệ.
