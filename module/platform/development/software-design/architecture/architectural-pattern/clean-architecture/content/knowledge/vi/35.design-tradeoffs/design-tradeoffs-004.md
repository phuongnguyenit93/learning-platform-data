# Cân nhắc model riêng cho mỗi biên và chi phí duy trì mapper

## 1. Vì sao không dùng một model cho toàn hệ thống?

Trong một nền tảng học tập, cùng một Enrollment có thể xuất hiện dưới nhiều hình thức:

- Domain cần biểu diễn quy tắc ghi danh và trạng thái hợp lệ.
- Database cần kiểu cột, khóa ngoại và tên field phù hợp với schema.
- Application cần input/output model mô tả kết quả Use Case.
- API cần contract ổn định, chỉ công bố dữ liệu được phép cho client.

Nếu dùng một class cho cả bốn mục đích, thay đổi schema database có thể lan đến Domain và API; đổi tên field trong response có thể buộc repository thay đổi. Tách model theo boundary giúp mỗi lớp có thể tiến hóa theo lý do riêng.

Tuy nhiên, mỗi model riêng thường kéo theo mapper, test, xử lý null/enum/date và công việc đồng bộ field. Tách model quá mức khiến dự án có nhiều cấu trúc gần như giống nhau mà không tạo thêm tính độc lập.

**Quyết định đúng không phải “mỗi layer luôn có một DTO”, mà là tách khi ý nghĩa, quyền sở hữu hoặc nhịp thay đổi của dữ liệu thực sự khác nhau.**

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt Domain Entity, persistence model, application model và API contract.
2. Chọn boundary cần model riêng dựa trên ownership, semantics, security và change rate.
3. Đặt mapper ở vòng ngoài mà vẫn tuân thủ Dependency Rule.
4. Ước lượng chi phí viết, kiểm thử và duy trì mapper.
5. Tránh mapping thừa, mapping mất dữ liệu và phụ thuộc vòng.
6. Viết test cho mapper và kiểm tra dữ liệu không bị lộ qua API.

## 2. Model khác nhau vì chúng trả lời những câu hỏi khác nhau

| Model | Chủ sở hữu | Mục đích | Ví dụ |
| --- | --- | --- | --- |
| Domain Entity | Domain | Bảo vệ identity và invariant nghiệp vụ | Enrollment có trạng thái hợp lệ và quy tắc hủy |
| Persistence model | Database adapter | Phản ánh schema lưu trữ | enrollment_id, created_at, foreign key |
| Application input/output | Application | Mô tả dữ liệu Use Case nhận/trả | RegisterLearnerInput, EnrollmentOverview |
| API request/response | HTTP/API adapter hoặc contract module | Giữ public contract cho client | courseId, status, createdAt |
| External provider model | Integration adapter | Cô lập schema của nhà cung cấp | Payment provider trả capture_ref |

Các model có thể trùng field nhưng không nhất thiết có cùng semantics. Ví dụ status trong database có thể là chuỗi tùy ý; Domain chỉ cho phép PENDING, CONFIRMED hoặc CANCELLED; API có thể công bố các nhãn chữ thường đã được version hóa.

### 2.1. Dependency Rule quyết định hướng mapping

~~~mermaid
flowchart LR
  DB["Persistence row"] -->|"mapper ở adapter"| D["Domain Entity"]
  D -->|"Application policy"| A["Application output"]
  A -->|"presenter / API mapper"| API["API response"]
~~~

Code ở vòng ngoài được phép phụ thuộc model ở vòng trong để chuyển đổi dữ liệu. Domain không import ORM row, HTTP DTO hoặc mapper của adapter. Application định nghĩa input/output contract của Use Case; controller và presenter chuyển đổi từ/đến các contract đó.

Không đặt một mapper trong thư mục shared rồi để nó import đồng thời Domain, ORM và HTTP framework. Cách đó biến thư mục dùng chung thành nơi tập trung mọi phụ thuộc và làm mờ ownership.

## 3. Khi nào nên tách model?

Tách model khi có một hoặc nhiều dấu hiệu sau:

- **Semantics khác nhau:** một field có ý nghĩa khác giữa nghiệp vụ và schema ngoài.
- **Nhịp thay đổi khác nhau:** database đổi thường xuyên nhưng public API cần ổn định.
- **Bảo mật khác nhau:** API chỉ được công bố allowlist field.
- **Validation khác nhau:** request cần kiểm tra format; Domain cần bảo vệ invariant.
- **Nguồn dữ liệu khác nhau:** provider ngoài dùng mã trạng thái hoặc cấu trúc riêng.
- **Lifecycle khác nhau:** model chỉ tồn tại trong một Use Case, một transaction hoặc một API version.

Ví dụ: ORM row có payment_provider_payload để phục vụ đối soát; field này không nên xuất hiện trong Domain Entity hay API response. Một API v2 có thể đổi status thành state mà không cần đổi bảng dữ liệu.

### 3.1. Khi nào có thể dùng chung?

Có thể dùng chung một kiểu nếu các bên thực sự chia sẻ cùng ý nghĩa, cùng owner, cùng quy tắc validation và có thể thay đổi cùng nhau. Ví dụ, một value object thuần như CourseId có thể được dùng trong nhiều use case nếu nó không mang chi tiết framework hoặc schema lưu trữ.

Đừng tạo EnrollmentDto, EnrollmentData, EnrollmentPayload, EnrollmentModel chỉ vì mỗi folder cần một file. Nếu chúng có cùng contract và cùng lifecycle, một kiểu dùng chung trong đúng boundary có thể đơn giản hơn.

## 4. Ví dụ: Domain model độc lập với persistence row

Domain chỉ giữ thông tin cần cho nghiệp vụ:

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus =
  | "PENDING"
  | "CONFIRMED"
  | "CANCELLED";

export type Enrollment = Readonly<{
  id: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
  createdAt: Date;
}>;

export function rehydrateEnrollment(
  input: Enrollment,
): Enrollment {
  if (!input.id || !input.learnerId || !input.courseId) {
    throw new Error("Enrollment identity fields are required");
  }
  if (Number.isNaN(input.createdAt.getTime())) {
    throw new Error("Enrollment createdAt must be a valid date");
  }
  return Object.freeze({
    ...input,
    createdAt: new Date(input.createdAt),
  });
}
~~~

Persistence adapter có thể dùng schema khác:

~~~ts
// src/adapters/persistence/enrollment-row.ts
export type EnrollmentRow = Readonly<{
  enrollment_id: string;
  learner_id: string;
  course_id: string;
  status: string;
  created_at: Date | string;
  payment_provider_payload?: unknown;
}>;
~~~

Mapper thuộc persistence adapter, nơi biết cả row và Domain Entity:

~~~ts
// src/adapters/persistence/enrollment-mapper.ts
import {
  rehydrateEnrollment,
  type Enrollment,
  type EnrollmentStatus,
} from "../../domain/enrollment";
import type { EnrollmentRow } from "./enrollment-row";

export class PersistenceMappingError extends Error {}

function toDomainStatus(value: string): EnrollmentStatus {
  switch (value) {
    case "pending":
      return "PENDING";
    case "confirmed":
      return "CONFIRMED";
    case "cancelled":
      return "CANCELLED";
    default:
      throw new PersistenceMappingError(
        "Unsupported enrollment status",
      );
  }
}

export function toDomain(row: EnrollmentRow): Enrollment {
  const createdAt = row.created_at instanceof Date
    ? row.created_at
    : new Date(row.created_at);

  if (Number.isNaN(createdAt.getTime())) {
    throw new PersistenceMappingError("Invalid created_at value");
  }

  try {
    return rehydrateEnrollment({
      id: row.enrollment_id,
      learnerId: row.learner_id,
      courseId: row.course_id,
      status: toDomainStatus(row.status),
      createdAt,
    });
  } catch (error) {
    if (error instanceof PersistenceMappingError) throw error;
    throw new PersistenceMappingError(
      "Persistence row cannot be mapped to Enrollment",
    );
  }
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

Mapper chuyển đổi tên field, kiểu ngày và trạng thái. payment_provider_payload không được copy sang Domain vì nó không thuộc mô hình nghiệp vụ. Nếu database có status cũ chưa được hỗ trợ, mapper báo lỗi có kiểm soát để nhóm xử lý migration; không âm thầm gán mọi giá trị lạ thành PENDING.

## 5. API response là một contract khác

Application có thể trả output model chỉ chứa dữ liệu mà Use Case cần công bố:

~~~ts
// src/application/enrollment-overview.ts
export type EnrollmentOverview = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  createdAt: Date;
}>;
~~~

HTTP adapter chuyển model này thành public response:

~~~ts
// src/adapters/http/enrollment-response-mapper.ts
import type { EnrollmentOverview } from
  "../../application/enrollment-overview";

export type EnrollmentResponse = Readonly<{
  id: string;
  courseId: string;
  state: "pending" | "confirmed" | "cancelled";
  createdAt: string;
}>;

export function toEnrollmentResponse(
  output: EnrollmentOverview,
): EnrollmentResponse {
  return {
    id: output.enrollmentId,
    courseId: output.courseId,
    state: output.status.toLowerCase() as EnrollmentResponse["state"],
    createdAt: output.createdAt.toISOString(),
  };
}
~~~

HTTP adapter không trả ORM row hoặc Domain Entity trực tiếp. API contract có thể được version hóa độc lập; thay tên cột database không làm client phải đổi request/response. TypeScript assertion trong ví dụ chỉ an toàn vì EnrollmentOverview.status là union đã giới hạn; nếu input là string không kiểm soát, phải parse/validate thay vì ép kiểu.

## 6. Đặt mapper ở đâu và ai sở hữu nó?

| Mapping | Vị trí phù hợp | Lý do |
| --- | --- | --- |
| Persistence row → Domain Entity | Persistence adapter | Adapter biết schema database và Domain contract |
| Domain → Application output | Use Case hoặc presenter tùy semantics | Application quyết định dữ liệu nghiệp vụ được trả |
| Application output → API response | HTTP presenter/response mapper | API adapter sở hữu public contract |
| Provider response → Application result | Integration adapter | Cô lập schema và error code của provider |
| API request → Application input | Controller/request mapper | Chuyển protocol input thành input port |

Mapper nên là hàm thuần khi có thể: cùng input tạo cùng output, không gọi database, không đọc clock, không gửi message. Hàm thuần dễ test và không làm lẫn trách nhiệm chuyển đổi với orchestration.

Nếu mapping cần tra cứu dữ liệu hoặc gọi service, đó không còn là mapper thuần. Hãy đặt hành vi đó trong adapter hoặc Use Case phù hợp và thể hiện dependency qua port.

## 7. Chi phí thực sự của nhiều model và mapper

| Chi phí | Biểu hiện | Cách kiểm soát |
| --- | --- | --- |
| Boilerplate | Nhiều type và file mapping gần giống nhau | Chỉ tách khi có khác biệt semantics/lifecycle |
| Đồng bộ field | Thêm field phải sửa nhiều mapper | Tập trung contract và compile-time checks |
| Mất dữ liệu | Mapper bỏ sót field hoặc enum mới | Test mapping và xử lý unknown value rõ |
| Sai chuyển đổi | Date, decimal, timezone, null hoặc enum bị đổi nghĩa | Chuẩn hóa format và test edge case |
| Chi phí bảo trì | Nhiều mapper cùng chuyển đổi một cặp model | Một mapper có owner rõ cho mỗi boundary |
| Chi phí runtime | Mapping nhiều object lớn hoặc copy sâu | Đo trước khi tối ưu; map đúng field cần dùng |
| Khó hiểu luồng | Phải lần qua nhiều DTO để tìm giá trị | Đặt tên theo nguồn/đích và boundary |

Đánh giá chi phí theo vòng đời, không chỉ số dòng code lúc đầu. Một mapper 20 dòng có thể đáng giá nếu bảo vệ API khỏi thay đổi ORM; năm mapper giống hệt nhau giữa các layer có thể là chi phí không cần thiết.

### 7.1. Ma trận quyết định

| Câu hỏi | Nếu có | Nếu không |
| --- | --- | --- |
| Hai bên có ý nghĩa hoặc invariant khác nhau? | Tách model | Cân nhắc dùng chung |
| Một bên là public/external contract? | Tách và version hóa | Xem xét ownership chung |
| Một bên chứa field nhạy cảm/field nội bộ? | Tách bằng allowlist | Có thể dùng model chung nếu vẫn an toàn |
| Hai bên thay đổi theo nhịp khác nhau? | Tách để cô lập thay đổi | Dùng chung có thể giảm boilerplate |
| Mapper có logic chuyển đổi đáng kể? | Tách mapper và test riêng | Chuyển đổi đơn giản có thể đặt gần boundary |

Không dùng một câu trả lời duy nhất cho mọi module. Hãy ghi lại lý do tách model để người bảo trì sau này hiểu lợi ích đang được bảo vệ.

## 8. Kiểm thử mapper

Mapper cần test các field quan trọng, enum, date, null/unknown value và dữ liệu không được phép rò rỉ. Không chỉ test một trường hợp “mọi thứ bình thường”.

### 8.1. Test persistence mapping

~~~ts
import { describe, it, expect } from "vitest";
import { toDomain, toRow } from
  "../src/adapters/persistence/enrollment-mapper";

describe("Enrollment persistence mapper", () => {
  it("map row sang Domain và bỏ field riêng của persistence", () => {
    const entity = toDomain({
      enrollment_id: "enr-42",
      learner_id: "learner-7",
      course_id: "course-9",
      status: "confirmed",
      created_at: "2026-12-10T08:00:00.000Z",
      payment_provider_payload: { rawToken: "must-not-escape" },
    });

    expect(entity).toEqual({
      id: "enr-42",
      learnerId: "learner-7",
      courseId: "course-9",
      status: "CONFIRMED",
      createdAt: new Date("2026-12-10T08:00:00.000Z"),
    });
    expect(entity).not.toHaveProperty("payment_provider_payload");
  });

  it("từ chối status không được biết", () => {
    expect(() => toDomain({
      enrollment_id: "enr-42",
      learner_id: "learner-7",
      course_id: "course-9",
      status: "archived",
      created_at: "2026-12-10T08:00:00.000Z",
    })).toThrow("Unsupported enrollment status");
  });

  it("map Domain về row theo schema persistence", () => {
    const row = toRow({
      id: "enr-42",
      learnerId: "learner-7",
      courseId: "course-9",
      status: "PENDING",
      createdAt: new Date("2026-12-10T08:00:00.000Z"),
    });

    expect(row).toEqual({
      enrollment_id: "enr-42",
      learner_id: "learner-7",
      course_id: "course-9",
      status: "pending",
      created_at: new Date("2026-12-10T08:00:00.000Z"),
    });
  });
});
~~~

Không yêu cầu round-trip giữ nguyên mọi byte nếu mapping có chuẩn hóa có chủ đích. Hãy kiểm tra semantics: status vẫn cùng ý nghĩa, timestamp không đổi thời điểm và field nội bộ không lọt qua boundary.

### 8.2. Test API response theo allowlist

~~~ts
import { it, expect } from "vitest";
import { toEnrollmentResponse } from
  "../src/adapters/http/enrollment-response-mapper";

it("chỉ công bố field thuộc public response contract", () => {
  const response = toEnrollmentResponse({
    enrollmentId: "enr-42",
    courseId: "course-9",
    status: "CONFIRMED",
    createdAt: new Date("2026-12-10T08:00:00.000Z"),
  });

  expect(response).toEqual({
    id: "enr-42",
    courseId: "course-9",
    state: "confirmed",
    createdAt: "2026-12-10T08:00:00.000Z",
  });
  expect(response).not.toHaveProperty("learnerId");
  expect(response).not.toHaveProperty("paymentProviderPayload");
});
~~~

Test này bảo vệ contract public khi Application hoặc Domain được bổ sung field nội bộ. Với API có version, thêm contract test để bảo đảm thay đổi mapper không vô tình phá response của client đang dùng phiên bản cũ.

## 9. Khi schema thay đổi, mapper giúp cô lập thay đổi thế nào?

Giả sử database đổi created_at thành created_on hoặc lưu trạng thái bằng mã số. Chỉ persistence row và mapper cần cập nhật; Domain và API response có thể giữ nguyên. Ngược lại, nếu API v2 đổi state thành enrollmentStatus, chỉ response mapper và contract v2 thay đổi.

~~~mermaid
flowchart TB
  DB1["Schema v1"] --> M1["Persistence mapper"]
  DB2["Schema v2"] --> M1
  M1 --> D["Domain contract ổn định"]
  D --> A["Application output"]
  A --> V1["API v1 mapper"]
  A --> V2["API v2 mapper"]
~~~

Mapper không làm thay đổi schema tự động trở nên miễn phí. Khi semantics thay đổi, cần migration, backfill, compatibility window và test tương ứng. Mapper chỉ tạo vị trí rõ ràng để thực hiện chuyển đổi và giảm phạm vi lan truyền.

## 10. Những sai lầm thường gặp

- **Một model cho mọi boundary:** schema persistence và public API ràng buộc lẫn nhau.
- **Một DTO cho mỗi class:** tạo nhiều type không có khác biệt thực chất.
- **Mapper đặt sai chiều:** Domain import ORM hoặc HTTP DTO để tự chuyển đổi.
- **Mapper dùng chung quá rộng:** module phụ thuộc vào helper biết quá nhiều layer.
- **Ép kiểu thay vì validate:** enum hoặc external value lạ bị chấp nhận âm thầm.
- **Copy toàn bộ object:** field nhạy cảm hoặc field nội bộ lọt ra ngoài.
- **Mapper chứa side effect:** khó test và trộn chuyển đổi với orchestration.
- **Test chỉ kiểm tra round-trip:** hai chiều có thể cùng sai nhưng vẫn trả lại input.
- **Không version hóa public contract:** client bị ảnh hưởng bởi thay đổi nội bộ.

## 11. Checklist review

- [ ] Mỗi model có owner và mục đích rõ.
- [ ] Đã tách khi semantics, security, lifecycle hoặc change rate khác nhau.
- [ ] Không tạo model riêng chỉ để tăng số lớp.
- [ ] Mapper nằm ở adapter sở hữu một trong hai contract cần chuyển đổi.
- [ ] Dependency chỉ hướng vào trong; Domain không biết ORM/HTTP.
- [ ] Unknown enum, invalid date và null được xử lý có chủ đích.
- [ ] API response dùng allowlist field.
- [ ] Mapper thuần nếu không cần I/O.
- [ ] Có test mapping đúng, mapping lỗi và field không được rò rỉ.
- [ ] Có contract/version test khi public API cần tương thích ngược.
- [ ] Chi phí mapper được cân nhắc cùng lợi ích cô lập thay đổi.

## 12. Bài tập thực hành

Một hệ thống đang dùng cùng EnrollmentModel cho ORM, Domain và HTTP response. ORM vừa thêm payment_metadata; API client yêu cầu đổi createdAt thành ISO string; Domain cần từ chối status ARCHIVED cho đến khi có quy tắc nghiệp vụ mới.

**Yêu cầu:**

1. Tách Domain Entity, persistence row và API response theo ownership.
2. Viết mapper từ row sang Domain và từ Domain/Application output sang API response.
3. Quy định cách xử lý ARCHIVED, ngày không hợp lệ và field null.
4. Viết test chứng minh payment_metadata không xuất hiện trong Domain/API.
5. Viết test xác minh timestamp giữ nguyên thời điểm sau chuyển đổi.
6. Ước lượng mapper nào cần duy trì khi schema database đổi nhưng API không đổi.
7. Đề xuất trường hợp nào có thể dùng chung type để giảm boilerplate.
8. Giải thích cách giữ API v1 tương thích khi phát hành v2.

**Gợi ý tự đánh giá:** thay đổi tên cột database không làm Domain/API đổi theo; thêm field persistence không làm lộ dữ liệu; status không biết không được âm thầm biến thành trạng thái hợp lệ. Mỗi mapper có owner, contract và test cụ thể.

## 13. Tổng kết

Model riêng cho từng boundary có giá trị khi các bên khác nhau về semantics, security, lifecycle, ownership hoặc nhịp thay đổi. Mapper tạo điểm chuyển đổi rõ ràng để database, Domain, Application và API tiến hóa độc lập hơn, nhưng cũng làm tăng boilerplate, test và công việc đồng bộ.

Hãy tách theo lý do có thể giải thích, đặt mapper ở adapter sở hữu boundary, kiểm tra dữ liệu không hợp lệ và field không được phép đi qua. Khi hai model thật sự có cùng ý nghĩa và lifecycle, dùng chung có thể là lựa chọn đơn giản hơn. Mục tiêu là giữ Dependency Rule và giới hạn phạm vi thay đổi với chi phí duy trì hợp lý.
