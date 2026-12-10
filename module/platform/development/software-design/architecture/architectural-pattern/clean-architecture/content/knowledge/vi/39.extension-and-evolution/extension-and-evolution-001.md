# Thêm use case mới mà vẫn giữ quyền sở hữu quy tắc và hợp đồng rõ ràng

## 1. Mở rộng hệ thống mà không làm mờ ranh giới

Một nền tảng học tập ban đầu cho học viên đăng ký khóa học khi còn chỗ. Sau này sản phẩm bổ sung tính năng **tham gia danh sách chờ** khi khóa học đã đủ chỗ. Đây là một hành vi mới, có input, kết quả, quy tắc và side effect riêng.

Một cách mở rộng dễ gây rối là thêm nhánh xử lý vào controller đăng ký, truy vấn trực tiếp ORM, tự gửi email và trả nguyên database row. Khi đó controller sở hữu quy tắc nghiệp vụ, API phụ thuộc schema lưu trữ và các use case khác có thể tự triển khai quy tắc danh sách chờ theo cách khác.

Trong Clean Architecture, thêm use case mới cần giữ rõ bốn quyền sở hữu:

- **Domain** sở hữu quy tắc và invariant nghiệp vụ.
- **Application** sở hữu điều phối use case, input/output contract và các port mà use case cần.
- **Adapter** sở hữu chi tiết giao tiếp với HTTP, database, broker và nhà cung cấp ngoài.
- **Composition root** lắp ráp implementation vào các port.

Mục tiêu là thêm capability mới bằng cách mở rộng đúng boundary, đồng thời tái sử dụng quy tắc đã có ở nơi thực sự cùng ý nghĩa. Không đưa toàn bộ tính năng mới vào một service tổng quát chỉ vì nó đã tồn tại.

### Kết quả học tập

Sau bài này, người học có thể:

1. Xác định use case mới và actor/kết quả mà nó phục vụ.
2. Đặt quy tắc nghiệp vụ tại Domain và hợp đồng điều phối tại Application.
3. Thiết kế input/output model và port đủ rõ để adapter triển khai độc lập.
4. Bảo đảm tính duy nhất khi hai yêu cầu đồng thời thực hiện cùng use case.
5. Mở rộng composition root mà không làm controller chứa business policy.
6. Viết unit, contract và integration test cho use case mới.

## 2. Bắt đầu bằng capability và quyền sở hữu

Với tính năng tham gia danh sách chờ, hãy mô tả hành vi trước khi chọn class hoặc framework:

| Câu hỏi | Quyết định |
| --- | --- |
| Ai thực hiện? | Học viên thuộc một tenant |
| Mục tiêu là gì? | Được ghi vào danh sách chờ của một khóa học |
| Khi nào được phép? | Khóa học đang mở, danh sách chờ được bật và không còn chỗ |
| Điều gì bị cấm? | Khóa học đóng, danh sách chờ tắt hoặc vẫn còn chỗ |
| Kết quả nào được công bố? | Đã tham gia, đã có tên trong danh sách hoặc không đủ điều kiện |
| Ai sở hữu quy tắc? | Domain |
| Ai điều phối việc đọc và lưu? | Application Use Case |
| Ai biết SQL/ORM/API? | Adapter |

Quy tắc “chỉ tham gia danh sách chờ khi khóa học đầy” là policy nghiệp vụ. Quy tắc “chỉ tìm khóa học trong tenant của caller” là phạm vi truy cập cần được bảo vệ ở cả application contract và query adapter. Quy tắc “không có hai bản ghi chờ đang hoạt động cho cùng học viên/khóa học” cần được bảo đảm nguyên tử ở database vì hai request có thể chạy đồng thời.

## 3. Đặt quy tắc mới tại Domain

Domain mô tả điều kiện hợp lệ bằng kiểu dữ liệu và hàm thuần, không biết HTTP status, ORM hay message broker:

~~~ts
// src/domain/waitlist-entry.ts
export type CourseWaitlistPolicy = Readonly<{
  courseId: string;
  tenantId: string;
  status: "OPEN" | "CLOSED";
  waitlistEnabled: boolean;
  capacity: number;
  enrolledCount: number;
}>;

export type WaitlistEntry = Readonly<{
  id: string;
  tenantId: string;
  courseId: string;
  learnerId: string;
  status: "WAITING";
  joinedAt: Date;
}>;

export type WaitlistUnavailableReason =
  | "COURSE_CLOSED"
  | "WAITLIST_DISABLED"
  | "SEATS_AVAILABLE"
  | "TENANT_MISMATCH";

export type CreateWaitlistEntryResult =
  | { kind: "CREATED"; entry: WaitlistEntry }
  | { kind: "NOT_AVAILABLE"; reason: WaitlistUnavailableReason };

export function createWaitlistEntry(input: {
  policy: CourseWaitlistPolicy;
  tenantId: string;
  learnerId: string;
  entryId: string;
  joinedAt: Date;
}): CreateWaitlistEntryResult {
  const { policy } = input;

  if (policy.tenantId !== input.tenantId) {
    return { kind: "NOT_AVAILABLE", reason: "TENANT_MISMATCH" };
  }
  if (policy.status !== "OPEN") {
    return { kind: "NOT_AVAILABLE", reason: "COURSE_CLOSED" };
  }
  if (!policy.waitlistEnabled) {
    return { kind: "NOT_AVAILABLE", reason: "WAITLIST_DISABLED" };
  }
  if (policy.enrolledCount < policy.capacity) {
    return { kind: "NOT_AVAILABLE", reason: "SEATS_AVAILABLE" };
  }
  if (!input.learnerId || !input.entryId ||
      Number.isNaN(input.joinedAt.getTime())) {
    throw new Error("Invalid waitlist entry data");
  }

  return {
    kind: "CREATED",
    entry: {
      id: input.entryId,
      tenantId: input.tenantId,
      courseId: policy.courseId,
      learnerId: input.learnerId,
      status: "WAITING",
      joinedAt: new Date(input.joinedAt),
    },
  };
}
~~~

Ví dụ dùng kết quả phân biệt rõ lý do từ chối. Trong domain model thực tế, có thể thay lỗi string bằng error type/value object theo quy ước dự án. Trường hợp tenant không khớp thường nên được che như không tìm thấy ở public boundary; không tiết lộ sự tồn tại của khóa học thuộc tenant khác.

Không đặt quy tắc này trong controller hoặc SQL adapter. Adapter có thể lọc dữ liệu theo tenant, nhưng Domain vẫn bảo vệ điều kiện hợp lệ của danh sách chờ.

## 4. Application sở hữu use case và các port

Use Case điều phối: tìm bản ghi hiện có, đọc policy khóa học, yêu cầu Domain tạo entry, rồi lưu theo contract. Port được định nghĩa bằng ngôn ngữ của capability:

~~~ts
// src/application/join-course-waitlist-ports.ts
import type {
  CourseWaitlistPolicy,
  WaitlistEntry,
} from "../domain/waitlist-entry";

export interface WaitlistTransaction {
  findPolicy(input: {
    courseId: string;
    tenantId: string;
  }): Promise<CourseWaitlistPolicy | null>;

  findActive(input: {
    courseId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<WaitlistEntry | null>;

  insertIfAbsent(entry: WaitlistEntry): Promise<
    "INSERTED" | "ALREADY_EXISTS"
  >;
}

export interface WaitlistUnitOfWork {
  execute<T>(
    work: (transaction: WaitlistTransaction) => Promise<T>,
  ): Promise<T>;
}

export interface WaitlistIdGenerator {
  next(): string;
}

export interface Clock {
  now(): Date;
}
~~~

Contract insertIfAbsent có semantics rõ: thao tác phải nguyên tử và trả ALREADY_EXISTS nếu một entry đang chờ đã được tạo bởi request khác. Đây là điều kiện quan trọng; chỉ gọi findActive rồi insert riêng rẽ không ngăn được race condition.

Use Case:

~~~ts
// src/application/join-course-waitlist.ts
import { createWaitlistEntry } from "../domain/waitlist-entry";
import type {
  Clock,
  WaitlistUnitOfWork,
  WaitlistIdGenerator,
} from "./join-course-waitlist-ports";

export type JoinCourseWaitlistResult =
  | { kind: "JOINED"; entryId: string }
  | { kind: "ALREADY_WAITLISTED" }
  | { kind: "COURSE_NOT_FOUND" }
  | {
      kind: "NOT_AVAILABLE";
      reason:
        | "COURSE_CLOSED"
        | "WAITLIST_DISABLED"
        | "SEATS_AVAILABLE"
        | "TENANT_MISMATCH";
    };

export class JoinCourseWaitlist {
  constructor(
    private readonly unitOfWork: WaitlistUnitOfWork,
    private readonly ids: WaitlistIdGenerator,
    private readonly clock: Clock,
  ) {}

  async execute(input: {
    courseId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<JoinCourseWaitlistResult> {
    return this.unitOfWork.execute(async (tx) => {
      const existing = await tx.findActive(input);
      if (existing) return { kind: "ALREADY_WAITLISTED" };

      const policy = await tx.findPolicy({
        courseId: input.courseId,
        tenantId: input.tenantId,
      });
      if (!policy) return { kind: "COURSE_NOT_FOUND" };

      const creation = createWaitlistEntry({
        policy,
        tenantId: input.tenantId,
        learnerId: input.learnerId,
        entryId: this.ids.next(),
        joinedAt: this.clock.now(),
      });
      if (creation.kind === "NOT_AVAILABLE") return creation;

      const inserted = await tx.insertIfAbsent(creation.entry);
      if (inserted === "ALREADY_EXISTS") {
        return { kind: "ALREADY_WAITLISTED" };
      }
      return { kind: "JOINED", entryId: creation.entry.id };
    });
  }
}
~~~

Use Case không biết tên bảng, câu SQL, HTTP status hoặc cách gửi email. Input/output contract thuộc Application; Domain quyết định điều kiện tạo entry; store port diễn đạt yêu cầu lưu có tính duy nhất.

## 5. Adapter bảo đảm tính duy nhất và chuyển đổi schema

Database adapter chuyển port thành query. Một unique index cho entry đang chờ và insert có conflict handling giúp xử lý hai request đồng thời:

~~~sql
CREATE UNIQUE INDEX uq_active_waitlist_entry
ON waitlist_entries (tenant_id, course_id, learner_id)
WHERE status = 'WAITING';
~~~

Đây là policy lưu trữ cho một entry đang hoạt động. Nếu sản phẩm cho phép nhiều lần tham gia sau khi rời danh sách, partial unique index chỉ áp dụng cho status WAITING để entry cũ đã CANCELLED không ngăn lần tham gia mới.

Adapter có thể dùng câu lệnh tương đương PostgreSQL:

~~~sql
INSERT INTO waitlist_entries
  (id, tenant_id, course_id, learner_id, status, joined_at)
VALUES
  ($1, $2, $3, $4, 'WAITING', $5)
ON CONFLICT (tenant_id, course_id, learner_id)
  WHERE status = 'WAITING'
DO NOTHING
RETURNING id;
~~~

Nếu có row được trả về, kết quả là INSERTED; nếu không, entry đang hoạt động đã tồn tại. Cần xác minh cú pháp và conflict target theo database thực tế. Không bắt mọi lỗi unique constraint rồi coi là duplicate; lỗi constraint khác vẫn phải được truyền thành lỗi adapter phù hợp.

Policy về số chỗ và việc insert entry phải được đánh giá theo một consistency boundary rõ. Trong ví dụ này, Unit of Work chạy việc đọc policy, kiểm tra entry hiện có và insert trong cùng local transaction. Adapter nên khóa bản ghi khóa học khi đọc policy, ví dụ SELECT ... FOR UPDATE; mọi luồng làm thay đổi số chỗ cũng phải khóa/cập nhật cùng bản ghi hoặc dùng cơ chế concurrency tương đương. Nếu không, một chỗ có thể vừa được giải phóng trong lúc use case đọc snapshot cũ và vẫn thêm người vào waitlist.

Adapter cũng chịu trách nhiệm map row thành Domain model và giữ tenant trong mọi query. Application không được nhận ORM entity hoặc provider response trực tiếp.

Một transaction adapter có thể thực hiện theo thứ tự:

1. Bắt đầu transaction.
2. Tìm entry WAITING hiện có trong cùng tenant/course/learner scope.
3. Nếu chưa có, đọc policy khóa học theo courseId và tenantId, khóa row theo concurrency policy.
4. Kiểm tra Domain policy và insert với unique constraint.
5. Commit; nếu có lỗi thì rollback.

Luồng đăng ký chỗ học cũng phải phối hợp trên cùng row/lock hoặc dùng conditional update tương đương. Nếu không thể dùng chung lock, cần định nghĩa rõ semantics khi số chỗ thay đổi đồng thời và kiểm tra lại điều kiện trong transaction trước khi commit.

## 6. API adapter và composition root giữ đúng trách nhiệm

Controller chuyển request thành input contract, gọi Use Case và ánh xạ kết quả sang giao thức:

~~~ts
import type { JoinCourseWaitlistResult } from
  "../../application/join-course-waitlist";

function toHttpResponse(result: JoinCourseWaitlistResult) {
  switch (result.kind) {
    case "JOINED":
      return {
        status: 201,
        body: { entryId: result.entryId, status: "WAITING" },
      };
    case "ALREADY_WAITLISTED":
      return { status: 200, body: { status: "WAITING" } };
    case "COURSE_NOT_FOUND":
      return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
    case "NOT_AVAILABLE":
      if (result.reason === "TENANT_MISMATCH") {
        return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
      }
      return {
        status: 409,
        body: { code: result.reason },
      };
  }
}
~~~

Mapping HTTP status là trách nhiệm adapter. Client không cần biết kiểu exception của ORM hoặc Domain. Nếu public contract không muốn tiết lộ lý do tenant mismatch, controller nên ánh xạ về response an toàn đã được thống nhất.

Composition root lắp các implementation:

~~~ts
const joinCourseWaitlist = new JoinCourseWaitlist(
  new SqlWaitlistUnitOfWork(database),
  new UuidGenerator(),
  systemClock,
);
~~~

Đây là nơi duy nhất cần biết Use Case được triển khai bằng Unit of Work SQL, UUID generator và clock cụ thể. Khi thay database, chỉ thay adapter/wiring nếu Application contract vẫn giữ nguyên semantics.

## 7. Kiểm thử quy tắc Domain

Domain test xác minh policy độc lập với database và framework:

~~~ts
import { describe, it, expect } from "vitest";
import { createWaitlistEntry } from
  "../src/domain/waitlist-entry";
import type { CourseWaitlistPolicy } from
  "../src/domain/waitlist-entry";

const fullOpenCourse: CourseWaitlistPolicy = {
  courseId: "course-9",
  tenantId: "school-1",
  status: "OPEN" as const,
  waitlistEnabled: true,
  capacity: 20,
  enrolledCount: 20,
};

describe("createWaitlistEntry", () => {
  it("tạo entry khi khóa học đầy và danh sách chờ được bật", () => {
    const result = createWaitlistEntry({
      policy: fullOpenCourse,
      tenantId: "school-1",
      learnerId: "learner-7",
      entryId: "wait-42",
      joinedAt: new Date("2026-12-10T08:00:00.000Z"),
    });

    expect(result.kind).toBe("CREATED");
    if (result.kind === "CREATED") {
      expect(result.entry.status).toBe("WAITING");
      expect(result.entry.courseId).toBe("course-9");
    }
  });

  it("từ chối nếu khóa học vẫn còn chỗ", () => {
    const result = createWaitlistEntry({
      policy: { ...fullOpenCourse, enrolledCount: 19 },
      tenantId: "school-1",
      learnerId: "learner-7",
      entryId: "wait-42",
      joinedAt: new Date("2026-12-10T08:00:00.000Z"),
    });

    expect(result).toEqual({
      kind: "NOT_AVAILABLE",
      reason: "SEATS_AVAILABLE",
    });
  });
});

it("không cho tenant khác sử dụng policy của khóa học", () => {
  const result = createWaitlistEntry({
    policy: fullOpenCourse,
    tenantId: "another-school",
    learnerId: "learner-7",
    entryId: "wait-42",
    joinedAt: new Date("2026-12-10T08:00:00.000Z"),
  });

  expect(result).toEqual({
    kind: "NOT_AVAILABLE",
    reason: "TENANT_MISMATCH",
  });
});
~~~

Thêm test cho khóa học đóng, waitlist bị tắt, tenant không khớp và ngày không hợp lệ. Những test này bảo vệ policy mà mọi adapter và Use Case phải tôn trọng.

## 8. Kiểm thử Application Use Case

Fake port giúp test điều phối mà không cần database:

~~~ts
import { it, expect, vi } from "vitest";
import { JoinCourseWaitlist } from
  "../src/application/join-course-waitlist";
import type {
  WaitlistTransaction,
  WaitlistUnitOfWork,
} from "../src/application/join-course-waitlist-ports";
import type { CourseWaitlistPolicy } from
  "../src/domain/waitlist-entry";

const fullOpenCourse: CourseWaitlistPolicy = {
  courseId: "course-9",
  tenantId: "school-1",
  status: "OPEN",
  waitlistEnabled: true,
  capacity: 20,
  enrolledCount: 20,
};

function makeWaitlistUnitOfWork(
  overrides: Partial<WaitlistTransaction> = {},
): { transaction: WaitlistTransaction; unitOfWork: WaitlistUnitOfWork } {
  const transaction: WaitlistTransaction = {
    findActive: vi.fn().mockResolvedValue(null),
    findPolicy: vi.fn().mockResolvedValue(fullOpenCourse),
    insertIfAbsent: vi.fn().mockResolvedValue("INSERTED"),
    ...overrides,
  };
  const unitOfWork: WaitlistUnitOfWork = {
    execute<T>(work: (tx: WaitlistTransaction) => Promise<T>) {
      return work(transaction);
    },
  };
  return { transaction, unitOfWork };
}

it("tạo entry và trả JOINED khi lưu thành công", async () => {
  const { transaction, unitOfWork } = makeWaitlistUnitOfWork();
  const useCase = new JoinCourseWaitlist(
    unitOfWork,
    { next: () => "wait-42" },
    { now: () => new Date("2026-12-10T08:00:00.000Z") },
  );

  const result = await useCase.execute({
    courseId: "course-9",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(result).toEqual({ kind: "JOINED", entryId: "wait-42" });
  expect(transaction.insertIfAbsent).toHaveBeenCalledTimes(1);
});

it("không ghi khi học viên đã có entry đang chờ", async () => {
  const { transaction, unitOfWork } = makeWaitlistUnitOfWork({
    findActive: vi.fn().mockResolvedValue({
      id: "wait-existing",
      tenantId: "school-1",
      courseId: "course-9",
      learnerId: "learner-7",
      status: "WAITING",
      joinedAt: new Date("2026-12-10T08:00:00.000Z"),
    }),
  });
  const useCase = new JoinCourseWaitlist(
    unitOfWork,
    { next: () => "unused" },
    { now: () => new Date("2026-12-10T08:00:00.000Z") },
  );

  const result = await useCase.execute({
    courseId: "course-9",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(result).toEqual({ kind: "ALREADY_WAITLISTED" });
  expect(transaction.findPolicy).not.toHaveBeenCalled();
  expect(transaction.insertIfAbsent).not.toHaveBeenCalled();
});

it("trả ALREADY_WAITLISTED nếu request khác thắng cuộc đua insert", async () => {
  const { transaction, unitOfWork } = makeWaitlistUnitOfWork({
    insertIfAbsent: vi.fn().mockResolvedValue("ALREADY_EXISTS"),
  });
  const useCase = new JoinCourseWaitlist(
    unitOfWork,
    { next: () => "wait-racing-request" },
    { now: () => new Date("2026-12-10T08:00:00.000Z") },
  );

  const result = await useCase.execute({
    courseId: "course-9",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(result).toEqual({ kind: "ALREADY_WAITLISTED" });
  expect(transaction.insertIfAbsent).toHaveBeenCalledTimes(1);
});
~~~

Test bổ sung cần kiểm tra COURSE_NOT_FOUND, từng lý do NOT_AVAILABLE và trường hợp insertIfAbsent trả ALREADY_EXISTS do hai request chạy đua. Test cuối chứng minh Use Case xử lý kết quả conflict theo contract, nhưng không thay thế integration test cho unique index thật.

## 9. Contract và integration test cho adapter

Adapter store phải đáp ứng cùng contract bất kể implementation dùng PostgreSQL, SQL Server hay một database khác:

- findActive chỉ tìm entry thuộc đúng tenant/course/learner và đang ở trạng thái hoạt động.
- insertIfAbsent chỉ tạo tối đa một entry đang chờ cho cùng bộ khóa nghiệp vụ.
- Duplicate được trả thành ALREADY_EXISTS; lỗi database không liên quan vẫn được báo lỗi.
- Mapping giữ nguyên ID, trạng thái và thời điểm.

Integration test nên chạy hai lệnh insert đồng thời với cùng tenant, course và learner:

~~~ts
import { it, expect } from "vitest";
import {
  unitOfWork,
  testDb,
  waitlistEntry,
} from "./fixtures/waitlist-database";

it("chỉ cho một insert thành công khi hai request chạy đồng thời", async () => {
  const [first, second] = await Promise.all([
    unitOfWork.execute((tx) => tx.insertIfAbsent(waitlistEntry("wait-1"))),
    unitOfWork.execute((tx) => tx.insertIfAbsent(waitlistEntry("wait-2"))),
  ]);

  expect([first, second].filter((value) => value === "INSERTED"))
    .toHaveLength(1);
  expect([first, second].filter(
    (value) => value === "ALREADY_EXISTS",
  )).toHaveLength(1);
  expect(await testDb.waitlistEntry.count({
    where: {
      tenantId: "school-1",
      courseId: "course-9",
      learnerId: "learner-7",
      status: "WAITING",
    },
  })).toBe(1);
});
~~~

Test cần chạy với database test có unique index thật. Fake store không thể chứng minh tính nguyên tử dưới concurrency.

## 10. Mở rộng tiếp mà không tạo một Use Case khổng lồ

Khi sản phẩm bổ sung “rời danh sách chờ”, đó là một capability khác với “tham gia danh sách chờ”. Có thể tạo LeaveCourseWaitlist với input/output và port phù hợp, đồng thời tái sử dụng Domain transition nếu cùng invariant. Không thêm một boolean mode vào JoinCourseWaitlist để biến một Use Case thành nhiều hành vi không liên quan.

Khi cần gửi thông báo đã tham gia, Application có thể ghi một event qua outbox trong cùng transaction với waitlist entry. Adapter worker gửi email sau commit. Không gọi email provider trực tiếp trong Domain hoặc giữ transaction database mở trong lúc chờ network.

Mỗi lần mở rộng, hãy hỏi:

1. Đây có phải capability/actor goal riêng không?
2. Quy tắc nào thuộc Domain và có thể tái sử dụng?
3. Contract Application cần thay đổi hay chỉ thêm port mới?
4. Adapter nào chịu trách nhiệm mapping và side effect?
5. Có invariant hoặc consistency boundary nào cần transaction?
6. Test nào chứng minh hành vi mới và không làm hỏng hành vi cũ?

## 11. Những sai lầm thường gặp

- **Đưa policy vào controller:** các entry point khác có thể áp dụng quy tắc khác nhau.
- **Để ORM model làm Domain Entity:** schema thay đổi lan vào nghiệp vụ.
- **Thêm method vào service tổng quát cho mọi tính năng:** service trở thành nơi sở hữu mọi policy.
- **Tạo port theo công nghệ:** Application phải biết query hoặc response của vendor.
- **Chỉ kiểm tra duplicate trước khi insert:** hai request đồng thời vẫn có thể tạo hai bản ghi.
- **Nuốt mọi lỗi unique/database thành duplicate:** che giấu lỗi dữ liệu khác.
- **Gửi notification trước khi commit:** có thể báo thành công dù transaction rollback.
- **Đổi public response ngoài ý muốn:** client hiện tại bị phá khi thêm capability.
- **Chỉ test Use Case bằng fake:** không phát hiện adapter query sai hoặc thiếu constraint.

## 12. Checklist review

- [ ] Use Case mới mô tả một capability và kết quả rõ ràng.
- [ ] Domain sở hữu rule/invariant, không import framework.
- [ ] Application sở hữu input/output contract và các port cần thiết.
- [ ] Port được đặt theo capability, không sao chép API ORM/provider.
- [ ] Adapter chuyển đổi schema, protocol và lỗi bên ngoài.
- [ ] Tenant/actor scope được áp dụng trong query và contract.
- [ ] Concurrency invariant được bảo vệ bằng constraint/transaction phù hợp.
- [ ] Composition root là nơi lắp implementation.
- [ ] Unit test bao phủ policy và điều phối.
- [ ] Integration test xác minh constraint, transaction và race condition.
- [ ] API contract không lộ persistence model hoặc field nội bộ.
- [ ] Side effect ngoài database được thực hiện sau commit qua workflow/outbox phù hợp.

## 13. Bài tập thực hành

Một nền tảng hiện chỉ cho đăng ký khóa học khi còn chỗ. Hãy thêm tính năng danh sách chờ khi khóa học đầy.

**Yêu cầu:**

1. Viết đặc tả actor, input, kết quả và các lý do không đủ điều kiện.
2. Đặt policy “khóa học mở, waitlist bật và đã đầy” trong Domain.
3. Thiết kế JoinCourseWaitlist input/output contract và các port.
4. Viết adapter lưu entry với unique constraint theo tenant/course/learner.
5. Ánh xạ kết quả sang HTTP response ở controller.
6. Wire Use Case trong composition root.
7. Viết Domain tests và Use Case tests cho success, duplicate, course closed và còn chỗ.
8. Viết integration test cho hai insert đồng thời.
9. Đề xuất cách thêm notification qua outbox mà không làm Domain phụ thuộc email provider.

**Gợi ý tự đánh giá:** quy tắc được thực thi ở Domain; Application điều phối qua contract rõ; adapter chịu trách nhiệm persistence và HTTP; database bảo vệ uniqueness dưới concurrency. Thêm use case không khiến controller hoặc service legacy phải biết chi tiết ORM.

## 14. Tổng kết

Thêm use case mới an toàn khi mỗi boundary tiếp tục sở hữu đúng trách nhiệm: Domain giữ quy tắc, Application giữ điều phối và contract, adapter giữ chi tiết công nghệ, composition root giữ wiring. Hãy thiết kế theo capability của actor, tái sử dụng invariant thực sự chung và tránh tạo abstraction tổng quát chỉ để gom code.

Một use case mới cần test ở nhiều mức: Domain test cho policy, Application test cho orchestration, adapter contract/integration test cho persistence và concurrency, cùng API test cho public contract. Khi quyền sở hữu rõ và các invariant được bảo vệ ở đúng nơi, hệ thống có thể mở rộng hành vi mà không làm dependency direction và hợp đồng hiện tại trở nên mơ hồ.
