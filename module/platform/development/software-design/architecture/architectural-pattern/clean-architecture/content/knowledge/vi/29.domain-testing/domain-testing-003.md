# Kiểm thử domain service và policy với dữ liệu biên có ý nghĩa

## 1. Kiểm thử quy tắc miền, không kiểm thử cách triển khai

Một nền tảng học tập chỉ cho phép ghi danh khi khóa học đã mở, ngày hiện tại nằm trong thời gian ghi danh, người học hoàn thành các học phần tiên quyết, chưa ghi danh trước đó và khóa học còn chỗ.

Quy tắc này liên quan đến nhiều khái niệm miền: khóa học, người học, thời gian ghi danh và sức chứa. Nó phù hợp với một **domain service/policy** vì quyết định không thuộc riêng một entity. Policy nhận dữ kiện miền, trả kết quả có ý nghĩa và không tự truy cập database, HTTP hoặc framework.

Kiểm thử tốt tập trung vào các ranh giới của quy tắc:

- Ngày đúng bằng ngày mở và ngày đóng có được chấp nhận không?
- Thiếu đúng một học phần tiên quyết thì kết quả ra sao?
- Còn đúng một chỗ có được ghi danh không? Hết chỗ thì sao?
- Người học đã ghi danh có bị từ chối kể cả khi các điều kiện khác đạt?
- Khi nhiều điều kiện cùng sai, policy trả đầy đủ blocker theo thứ tự ổn định không?

Mục tiêu là chứng minh **ý nghĩa nghiệp vụ** ở cả trường hợp bình thường, biên và bất hợp lệ. Test không nên phụ thuộc ORM, database, mock framework hoặc thứ tự gọi method nội bộ.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận biết quy tắc phù hợp với entity, value object, domain service hay policy.
2. Thiết kế domain service thuần, xác định input/output rõ ràng.
3. Chọn dữ liệu biên theo bất đẳng thức và invariant của nghiệp vụ.
4. Kiểm thử kết quả, blocker và tính xác định mà không cần hạ tầng.
5. Phân biệt quyết định policy với thao tác ghi có tính cạnh tranh.

## 2. Chọn đúng loại kiểm thử

| Loại test | Điều cần chứng minh | Ví dụ |
| --- | --- | --- |
| Value object test | Giá trị và invariant riêng lẻ đúng | Ngày lịch hợp lệ; cửa sổ mở không sau ngày đóng |
| Entity test | Trạng thái và hành vi thuộc một thực thể đúng | Khóa học chuyển từ draft sang published theo điều kiện |
| Domain service/policy test | Quy tắc phối hợp nhiều đối tượng đúng | Người học có đủ điều kiện ghi danh |
| Application test | Use case điều phối đúng port và xử lý kết quả | Policy từ chối thì không gọi writer |
| Integration test | Adapter/database bảo vệ invariant khi chạy thật | Hai request tranh chỗ cuối chỉ một request thành công |

Bài này tập trung vào policy và các value object mà policy sử dụng. Integration test được nhắc đến ở cuối vì một quyết định dựa trên snapshot không tự bảo đảm an toàn khi có request đồng thời.

## 3. Định nghĩa dữ kiện miền có invariant rõ ràng

Ngày lịch nên được biểu diễn như một value object, tránh so sánh chuỗi tùy tiện hoặc trộn ngày địa phương với timestamp có timezone.

~~~ts
// src/domain/date-only.ts
export class DateOnly {
  private constructor(readonly value: string) {}

  static parse(value: string): DateOnly {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) {
      throw new RangeError("INVALID_DATE_FORMAT");
    }

    const parsed = new Date(value + "T00:00:00.000Z");
    if (
      !Number.isFinite(parsed.getTime()) ||
      parsed.toISOString().slice(0, 10) !== value
    ) {
      throw new RangeError("INVALID_CALENDAR_DATE");
    }
    return new DateOnly(value);
  }

  compareTo(other: DateOnly): number {
    if (this.value < other.value) return -1;
    if (this.value > other.value) return 1;
    return 0;
  }
}
~~~

Với format chuẩn năm-tháng-ngày đã được kiểm tra, so sánh theo thứ tự chuỗi tương ứng với thứ tự lịch. Value object từ chối ngày không tồn tại như 30/02; adapter HTTP vẫn cần kiểm tra kiểu và format trước khi tạo nó.

~~~ts
// src/domain/enrollment-window.ts
import { DateOnly } from "./date-only";

export class EnrollmentWindow {
  private constructor(
    readonly opensOn: DateOnly,
    readonly closesOn: DateOnly,
  ) {}

  static create(
    opensOn: DateOnly,
    closesOn: DateOnly,
  ): EnrollmentWindow {
    if (opensOn.compareTo(closesOn) > 0) {
      throw new RangeError("INVALID_ENROLLMENT_WINDOW");
    }
    return new EnrollmentWindow(opensOn, closesOn);
  }
}
~~~

~~~ts
// src/domain/seat-capacity.ts
export class SeatCapacity {
  private constructor(
    readonly limit: number,
    readonly enrolled: number,
  ) {}

  static create(limit: number, enrolled: number): SeatCapacity {
    if (
      !Number.isSafeInteger(limit) ||
      !Number.isSafeInteger(enrolled) ||
      limit < 0 ||
      enrolled < 0
    ) {
      throw new RangeError("INVALID_SEAT_CAPACITY");
    }
    return new SeatCapacity(limit, enrolled);
  }

  get remaining(): number {
    return Math.max(0, this.limit - this.enrolled);
  }
}
~~~

Cho phép số người đã ghi danh lớn hơn giới hạn để mô hình hóa trường hợp quản trị viên giảm sức chứa sau khi đã có người đăng ký; policy vẫn coi khóa học là hết chỗ. Nếu miền sản phẩm cấm trạng thái này tuyệt đối, có thể đặt invariant chặt hơn ở nơi thay đổi sức chứa.

## 4. Domain policy đánh giá nhiều điều kiện

Policy nhận dữ kiện đã được tạo thành kiểu miền hợp lệ. Nó không truy vấn repository, không đọc đồng hồ hệ thống và không ghi dữ liệu. Ngày hiện tại được truyền vào để test có thể kiểm soát chính xác.

~~~ts
// src/domain/enrollment-eligibility-policy.ts
import type { DateOnly } from "./date-only";
import type { EnrollmentWindow } from "./enrollment-window";
import type { SeatCapacity } from "./seat-capacity";

export type CourseId = string & { readonly __brand: "CourseId" };

export type CourseEnrollmentFacts = Readonly<{
  status: "draft" | "published" | "closed";
  window: EnrollmentWindow;
  prerequisiteCourseIds: readonly CourseId[];
  capacity: SeatCapacity;
}>;

export type LearnerEnrollmentFacts = Readonly<{
  completedCourseIds: readonly CourseId[];
  alreadyEnrolled: boolean;
}>;

export type EnrollmentBlocker =
  | { kind: "COURSE_NOT_OPEN" }
  | { kind: "WINDOW_NOT_OPEN" }
  | { kind: "WINDOW_CLOSED" }
  | {
      kind: "PREREQUISITES_MISSING";
      courseIds: readonly CourseId[];
    }
  | { kind: "ALREADY_ENROLLED" }
  | { kind: "COURSE_FULL" };

export type EnrollmentDecision = Readonly<{
  eligible: boolean;
  blockers: readonly EnrollmentBlocker[];
}>;

export class EnrollmentEligibilityPolicy {
  evaluate(input: {
    course: CourseEnrollmentFacts;
    learner: LearnerEnrollmentFacts;
    today: DateOnly;
  }): EnrollmentDecision {
    const blockers: EnrollmentBlocker[] = [];
    const { course, learner, today } = input;

    if (course.status !== "published") {
      blockers.push({ kind: "COURSE_NOT_OPEN" });
    }

    if (today.compareTo(course.window.opensOn) < 0) {
      blockers.push({ kind: "WINDOW_NOT_OPEN" });
    } else if (today.compareTo(course.window.closesOn) > 0) {
      blockers.push({ kind: "WINDOW_CLOSED" });
    }

    const completed = new Set(learner.completedCourseIds);
    const missing = course.prerequisiteCourseIds.filter(
      prerequisiteId => !completed.has(prerequisiteId),
    );
    if (missing.length > 0) {
      blockers.push({
        kind: "PREREQUISITES_MISSING",
        courseIds: missing,
      });
    }

    if (learner.alreadyEnrolled) {
      blockers.push({ kind: "ALREADY_ENROLLED" });
    }

    if (course.capacity.remaining === 0) {
      blockers.push({ kind: "COURSE_FULL" });
    }

    return {
      eligible: blockers.length === 0,
      blockers,
    };
  }
}
~~~

Thứ tự blocker là một phần của hợp đồng trong ví dụ: trạng thái khóa học, cửa sổ ghi danh, tiên quyết, ghi danh trùng, sức chứa. Nó giúp kết quả ổn định và dễ đọc. Nếu UI chỉ cần một thông báo, presentation adapter có thể chọn blocker ưu tiên; không nên để policy dịch câu thông báo.

## 5. Dữ liệu biên phải xuất phát từ quy tắc

Với điều kiện cửa sổ ghi danh bao gồm cả hai đầu mút:

[
opensOn \le today \le closesOn
\]

Các giá trị có ý nghĩa là:

| Dữ liệu | Kỳ vọng |
| --- | --- |
| Ngày trước ngày mở một ngày | Từ chối: WINDOW_NOT_OPEN |
| Đúng ngày mở | Chấp nhận nếu điều kiện khác đạt |
| Một ngày ở giữa cửa sổ | Chấp nhận nếu điều kiện khác đạt |
| Đúng ngày đóng | Chấp nhận nếu điều kiện khác đạt |
| Ngày sau ngày đóng một ngày | Từ chối: WINDOW_CLOSED |

Với sức chứa:

| Giới hạn | Đã ghi danh | Còn chỗ | Kỳ vọng |
| ---: | ---: | ---: | --- |
| 10 | 8 | 2 | Có thể ghi danh |
| 10 | 9 | 1 | Có thể ghi danh |
| 10 | 10 | 0 | COURSE_FULL |
| 10 | 11 | 0 theo policy | COURSE_FULL |
| 0 | 0 | 0 | COURSE_FULL |

Với tiên quyết, cần test cả danh sách rỗng (không yêu cầu môn trước), đủ tất cả môn và thiếu đúng một môn. Test chỉ có trường hợp “đủ tất cả” dễ bỏ sót lỗi kiểm tra membership của từng prerequisite.

## 6. Viết test bằng dữ liệu miền dễ đọc

Test nên tạo value object thật và dùng fixture nhỏ. Không mock DateOnly, EnrollmentWindow hoặc SeatCapacity: chính invariant của chúng là một phần điều cần kiểm tra.

~~~ts
// test/domain/enrollment-eligibility-policy.test.ts
import { describe, expect, it } from "vitest";
import { DateOnly } from "../../src/domain/date-only";
import { EnrollmentWindow } from "../../src/domain/enrollment-window";
import { SeatCapacity } from "../../src/domain/seat-capacity";
import {
  EnrollmentEligibilityPolicy,
  type CourseId,
  type CourseEnrollmentFacts,
  type LearnerEnrollmentFacts,
} from "../../src/domain/enrollment-eligibility-policy";

const courseId = (value: string): CourseId => value as CourseId;
const day = (value: string) => DateOnly.parse(value);

function makeInput(overrides: {
  course?: Partial<CourseEnrollmentFacts>;
  learner?: Partial<LearnerEnrollmentFacts>;
  today?: DateOnly;
} = {}) {
  const course: CourseEnrollmentFacts = {
    status: "published",
    window: EnrollmentWindow.create(
      day("2026-06-01"),
      day("2026-06-30"),
    ),
    prerequisiteCourseIds: [courseId("FOUNDATION-101")],
    capacity: SeatCapacity.create(10, 9),
    ...overrides.course,
  };

  const learner: LearnerEnrollmentFacts = {
    completedCourseIds: [courseId("FOUNDATION-101")],
    alreadyEnrolled: false,
    ...overrides.learner,
  };

  return {
    course,
    learner,
    today: overrides.today ?? day("2026-06-15"),
  };
}

describe("EnrollmentEligibilityPolicy", () => {
  const policy = new EnrollmentEligibilityPolicy();

  it("cho phép ghi danh khi tất cả điều kiện đạt", () => {
    expect(policy.evaluate(makeInput())).toEqual({
      eligible: true,
      blockers: [],
    });
  });

  it("chấp nhận đúng ngày mở và đúng ngày đóng", () => {
    const onOpeningDay = policy.evaluate(
      makeInput({ today: day("2026-06-01") }),
    );
    const onClosingDay = policy.evaluate(
      makeInput({ today: day("2026-06-30") }),
    );

    expect(onOpeningDay.eligible).toBe(true);
    expect(onClosingDay.eligible).toBe(true);
  });

  it("từ chối ngày ngay trước cửa sổ", () => {
    expect(policy.evaluate(
      makeInput({ today: day("2026-05-31") }),
    ).blockers).toEqual([{ kind: "WINDOW_NOT_OPEN" }]);
  });

  it("từ chối ngày ngay sau cửa sổ", () => {
    expect(policy.evaluate(
      makeInput({ today: day("2026-07-01") }),
    ).blockers).toEqual([{ kind: "WINDOW_CLOSED" }]);
  });

  it("chỉ báo đúng học phần tiên quyết còn thiếu", () => {
    expect(policy.evaluate(makeInput({
      course: {
        prerequisiteCourseIds: [
          courseId("FOUNDATION-101"),
          courseId("ALGORITHMS-101"),
        ],
      },
    })).blockers).toEqual([{
      kind: "PREREQUISITES_MISSING",
      courseIds: [courseId("ALGORITHMS-101")],
    }]);
  });

  it("không yêu cầu tiên quyết nếu danh sách rỗng", () => {
    expect(policy.evaluate(makeInput({
      course: { prerequisiteCourseIds: [] },
      learner: { completedCourseIds: [] },
    })).eligible).toBe(true);
  });

  it("cho phép chỗ cuối cùng nhưng từ chối khi đã đủ chỗ", () => {
    const oneSeatLeft = policy.evaluate(makeInput({
      course: { capacity: SeatCapacity.create(10, 9) },
    }));
    const exactlyFull = policy.evaluate(makeInput({
      course: { capacity: SeatCapacity.create(10, 10) },
    }));

    expect(oneSeatLeft.eligible).toBe(true);
    expect(exactlyFull.blockers).toContainEqual({ kind: "COURSE_FULL" });
  });

  it("coi sức chứa đã vượt giới hạn là hết chỗ", () => {
    expect(policy.evaluate(makeInput({
      course: { capacity: SeatCapacity.create(10, 11) },
    })).blockers).toContainEqual({ kind: "COURSE_FULL" });
  });

  it("từ chối người học đã ghi danh", () => {
    expect(policy.evaluate(makeInput({
      learner: { alreadyEnrolled: true },
    })).blockers).toEqual([{ kind: "ALREADY_ENROLLED" }]);
  });

  it("trả tất cả blocker theo thứ tự ổn định", () => {
    expect(policy.evaluate(makeInput({
      course: {
        status: "closed",
        capacity: SeatCapacity.create(10, 10),
        prerequisiteCourseIds: [courseId("ADVANCED-201")],
      },
      learner: {
        completedCourseIds: [],
        alreadyEnrolled: true,
      },
      today: day("2026-05-31"),
    })).blockers).toEqual([
      { kind: "COURSE_NOT_OPEN" },
      { kind: "WINDOW_NOT_OPEN" },
      {
        kind: "PREREQUISITES_MISSING",
        courseIds: [courseId("ADVANCED-201")],
      },
      { kind: "ALREADY_ENROLLED" },
      { kind: "COURSE_FULL" },
    ]);
  });
});
~~~

Test fixture không dùng thời gian hiện tại của máy. Nhờ truyền DateOnly vào policy, test chạy ổn định vào bất kỳ ngày nào và không cần fake timer.

## 7. Kiểm thử invariant của value object

~~~ts
import { describe, expect, it } from "vitest";
import { DateOnly } from "../../src/domain/date-only";
import { EnrollmentWindow } from "../../src/domain/enrollment-window";
import { SeatCapacity } from "../../src/domain/seat-capacity";

describe("domain value objects", () => {
  it("chấp nhận ngày nhuận hợp lệ", () => {
    expect(DateOnly.parse("2024-02-29").value).toBe("2024-02-29");
  });

  it("từ chối ngày không tồn tại", () => {
    expect(() => DateOnly.parse("2026-02-29"))
      .toThrow("INVALID_CALENDAR_DATE");
  });

  it("từ chối cửa sổ có ngày mở sau ngày đóng", () => {
    expect(() => EnrollmentWindow.create(
      DateOnly.parse("2026-07-01"),
      DateOnly.parse("2026-06-30"),
    )).toThrow("INVALID_ENROLLMENT_WINDOW");
  });

  it("từ chối sức chứa âm hoặc không nguyên", () => {
    expect(() => SeatCapacity.create(-1, 0))
      .toThrow("INVALID_SEAT_CAPACITY");
    expect(() => SeatCapacity.create(10, 1.5))
      .toThrow("INVALID_SEAT_CAPACITY");
  });
});
~~~

Những test này bảo vệ invariant của value object. Policy test có thể giả định các object đã được tạo hợp lệ; nhờ đó mỗi test tập trung vào một lý do nghiệp vụ.

## 8. Dùng test để kiểm tra tính thuần và tính xác định

Một domain policy tốt thường:

- Trả cùng kết quả với cùng input.
- Không đọc system clock, environment, database hoặc network.
- Không sửa mảng prerequisite/completed course do caller truyền vào.
- Không phụ thuộc thứ tự dữ liệu hoàn thành.
- Không thay đổi state dùng chung giữa hai lần evaluate.

Có thể thêm test:

~~~ts
const purePolicy = new EnrollmentEligibilityPolicy();

it("không thay đổi dữ liệu đầu vào và cho kết quả xác định", () => {
  const input = makeInput();
  const before = [...input.course.prerequisiteCourseIds];
  const first = purePolicy.evaluate(input);
  const second = purePolicy.evaluate(input);

  expect(first).toEqual(second);
  expect(input.course.prerequisiteCourseIds).toEqual(before);
});
~~~

Không cần mock mọi dependency cho một policy thuần. Nếu test phải mock clock, repository, HTTP client và framework chỉ để đánh giá một quyết định miền, có thể logic đã đặt sai tầng hoặc policy đang kiêm nhiệm I/O.

## 9. Đừng nhầm policy test với kiểm soát concurrency

Policy nhận snapshot cho biết còn một chỗ và trả eligible. Hai request có thể đọc cùng snapshot đó gần như đồng thời rồi cả hai cùng được phép. Unit test policy không thể chứng minh hệ thống chỉ tạo một enrollment cuối cùng.

Adapter ghi dữ liệu phải bảo vệ invariant bằng transaction/atomic update hoặc constraint phù hợp. Ví dụ SQL minh họa:

~~~sql
UPDATE courses
SET enrolled_count = enrolled_count + 1
WHERE id = $1
  AND status = 'published'
  AND enrolled_count < capacity
RETURNING id;
~~~

Trong cùng transaction, chỉ tạo enrollment nếu update trả về một dòng; nếu không, trả kết quả conflict/full theo hợp đồng. Nếu policy còn phụ thuộc thời gian, prerequisite hoặc trạng thái khác có thể thay đổi, transaction/use case cần bảo đảm dữ liệu được đọc nhất quán hoặc kiểm tra lại điều kiện cần thiết trước khi commit. Unique constraint bảo vệ đăng ký trùng.

Một integration test có thể tạo một chỗ trống rồi gửi hai thao tác đồng thời và xác nhận chỉ một thao tác thành công. Test này dùng database thật hoặc adapter integration; không thay thế các unit test xác định cho policy.

## 10. Các sai lầm thường gặp khi test domain service

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ test trường hợp hợp lệ | Bỏ sót ngày biên, hết chỗ và prerequisite thiếu | Test ngay trước/đúng/sau ngưỡng |
| Dùng ngày hiện tại thật | Test phụ thuộc thời điểm chạy | Truyền clock/date vào input |
| Mock value object | Không kiểm tra invariant thực | Tạo value object thật |
| Test gọi method nội bộ | Refactor implementation làm test vỡ dù hành vi đúng | Assert kết quả quan sát được |
| Policy tự query repository | Unit test phải dựng hạ tầng | Đưa facts vào policy, I/O ở application |
| Chỉ trả boolean | Khó biết lý do từ chối và khó kiểm thử từng điều kiện | Trả decision cùng blocker có kiểu |
| Kiểm tra sức chứa rồi tin luôn khi ghi | Race condition có thể overbook | Atomic update/transaction/constraint |
| Nhồi nhiều điều kiện vào một test lớn | Khó biết quy tắc nào hỏng | Mỗi test tập trung một biên, thêm test tổng hợp |

## 11. Quy trình thiết kế bộ test

1. Viết quy tắc thành điều kiện rõ ràng, ví dụ ngày mở và ngày đóng đều được tính.
2. Xác định invariant của value object và tạo test riêng.
3. Liệt kê từng blocker của policy.
4. Với mỗi ngưỡng, test giá trị ngay trước, đúng tại và ngay sau ngưỡng.
5. Test các điều kiện độc lập và một trường hợp nhiều blocker cùng xuất hiện.
6. Kiểm tra policy thuần: không mutate input, không đọc thời gian/hạ tầng ngầm.
7. Kiểm tra application use case không ghi khi policy từ chối.
8. Kiểm tra concurrency/invariant lưu trữ bằng integration test.

### Checklist review

- Policy có đại diện cho quy tắc liên quan nhiều khái niệm miền?
- Input là dữ kiện miền đã được xác thực, không phải HTTP DTO?
- Thời gian được truyền vào thay vì đọc đồng hồ toàn cục?
- Có test ngày mở/đóng, chỗ cuối, đủ chỗ và vượt sức chứa?
- Có test danh sách prerequisite rỗng, đủ và thiếu?
- Có test ghi danh trùng và nhiều blocker?
- Test dùng value object thật, không mock domain model?
- Policy không I/O và không mutate dữ liệu đầu vào?
- Invariant khi ghi có được bảo vệ nguyên tử ở persistence boundary?

## 12. Bài tập vận dụng

**Tình huống A — Cửa sổ ghi danh:** Sản phẩm đổi quy tắc để ngày đóng không còn được chấp nhận. Những test nào phải thay đổi? Vì sao cần giữ test ngày ngay trước ngày đóng?

**Tình huống B — Tiên quyết:** Khóa học yêu cầu ba môn; người học hoàn thành hai môn. Thiết kế test để xác nhận policy trả đúng ID môn còn thiếu, không chỉ trả false.

**Tình huống C — Sức chứa:** Còn đúng một chỗ nhưng hai request đồng thời. Test policy nào vẫn cần giữ và integration test nào cần thêm?

**Gợi ý:** (A) ngày đóng chuyển thành blocker, test ngày trước đó vẫn chứng minh cửa sổ còn mở; (B) kiểm tra tập ID thiếu chính xác; (C) giữ test snapshot còn một chỗ được phép, thêm test database đồng thời chỉ một lệnh reserve thành công.

## 13. Kết luận

Kiểm thử domain service và policy có giá trị nhất khi dữ liệu phản ánh **ranh giới thật của quy tắc**: ngày mở/đóng, số chỗ cuối cùng, prerequisite còn thiếu và trạng thái đã ghi danh. Hãy tạo value object thật, truyền thời gian và dữ kiện vào policy, rồi kiểm tra decision cùng blocker có kiểu.

Giữ domain service thuần giúp test nhanh, xác định và độc lập framework. Đồng thời, đừng nhầm một quyết định hợp lệ trên snapshot với thao tác ghi an toàn khi có concurrency; invariant lưu trữ vẫn cần transaction, atomic update hoặc constraint và integration test tương ứng.
