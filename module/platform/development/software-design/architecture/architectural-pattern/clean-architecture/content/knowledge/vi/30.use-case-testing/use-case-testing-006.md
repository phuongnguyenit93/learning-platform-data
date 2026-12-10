# Kiểm thử tương tác với output boundary hoặc kết quả trả về trực tiếp

## 1. Kiểm thử điều gì ở đầu ra của Use Case?

Use Case nhận input, phối hợp policy và dependency, sau đó đưa kết quả ra ngoài. Trong Clean Architecture, đầu ra thường có một trong hai dạng:

1. Use Case gọi **output boundary** do Application định nghĩa. Presenter ở vòng ngoài triển khai boundary và chuyển output data thành view model phù hợp với giao diện.
2. Use Case **trả response model trực tiếp**. Inbound adapter nhận model đó rồi ánh xạ thành HTTP response, CLI output hoặc định dạng khác.

Hai cách đều có thể tuân thủ Dependency Rule. Điểm quan trọng là hợp đồng đầu ra thuộc Application và không phụ thuộc framework. Test cần chứng minh caller nhận đúng thông tin hoặc output boundary nhận đúng dữ liệu, kể cả ở nhánh lỗi.

Ví dụ xuyên suốt: Use Case đọc thông tin Enrollment của học viên. Kết quả gồm mã ghi danh, tên khóa học, trạng thái và khả năng hủy.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt output data, output boundary, presenter và response model.
- Viết test Use Case qua fake/spy output boundary.
- Kiểm thử presenter như một adapter chuyển output data thành view model.
- Kiểm thử trực tiếp giá trị trả về của Use Case.
- Xác minh nhánh lỗi không phát output thành công.
- Chọn mức assertion ổn định, tránh kiểm thử chi tiết triển khai.

## 2. Hai kiểu đầu ra và ranh giới phụ thuộc

~~~mermaid
flowchart TB
  subgraph A["Kiểu 1: Output boundary"]
    C1["Controller"] --> U1["Input port / Use Case"]
    U1 --> O1["Output port"]
    O1 --> P["Presenter adapter"]
    P --> V["View model"]
    V --> C1
  end
  subgraph B["Kiểu 2: Trả kết quả trực tiếp"]
    C2["Controller"] --> U2["Use Case"]
    U2 --> R["Application response model"]
    R --> C2
    C2 --> H["HTTP / CLI mapping"]
  end
~~~

| Tiêu chí | Output boundary | Trả kết quả trực tiếp |
| --- | --- | --- |
| Hợp đồng đầu ra | Interface output port và output data | Response model do Application sở hữu |
| Nơi chuyển thành view | Presenter/adapter | Inbound adapter hoặc caller |
| Test Use Case | Kiểm tra output boundary nhận đúng data | Kiểm tra giá trị trả về |
| Phù hợp khi | Cần presenter, nhiều dạng view hoặc output flow rõ ràng | API/query đơn giản, response model đã đủ |
| Rủi ro cần tránh | Mock quá sâu presenter và implementation | Trả framework response hoặc Domain Entity ra ngoài |

Không cần tạo presenter cho mọi Use Case. Cũng không nên bỏ output boundary chỉ vì test trực tiếp dễ hơn. Chọn theo nhu cầu tách biệt presentation và độ phức tạp của đầu ra.

## 3. Kiểu 1: Use Case gọi output boundary

Application định nghĩa output data và interface mà Use Case cần gọi:

~~~ts
// src/application/enrollment-overview-contract.ts
export type EnrollmentOverviewOutput = Readonly<{
  enrollmentId: string;
  courseName: string;
  status: "PENDING" | "CONFIRMED" | "CANCELLED";
  canCancel: boolean;
}>;

export interface EnrollmentOverviewOutputPort {
  present(output: EnrollmentOverviewOutput): Promise<void>;
}

export interface EnrollmentOverviewRepository {
  findOverview(enrollmentId: string): Promise<{
    id: string;
    courseName: string;
    status: "PENDING" | "CONFIRMED" | "CANCELLED";
    cancellationAllowed: boolean;
  } | null>;
}

export class EnrollmentNotFound extends Error {}
~~~

Use Case phụ thuộc interface do Application sở hữu:

~~~ts
// src/application/get-enrollment-overview.ts
import type {
  EnrollmentOverviewOutputPort,
  EnrollmentOverviewRepository,
} from "./enrollment-overview-contract";
import { EnrollmentNotFound } from
  "./enrollment-overview-contract";

export class GetEnrollmentOverview {
  constructor(
    private readonly repository: EnrollmentOverviewRepository,
    private readonly output: EnrollmentOverviewOutputPort,
  ) {}

  async execute(input: { enrollmentId: string }): Promise<void> {
    const enrollment = await this.repository.findOverview(
      input.enrollmentId,
    );
    if (!enrollment) throw new EnrollmentNotFound();

    await this.output.present({
      enrollmentId: enrollment.id,
      courseName: enrollment.courseName,
      status: enrollment.status,
      canCancel:
        enrollment.cancellationAllowed &&
        (enrollment.status === "PENDING" ||
          enrollment.status === "CONFIRMED"),
    });
  }
}
~~~

Use Case không biết presenter sẽ tạo HTML, JSON hay màn hình CLI. Nó chỉ gửi output data qua port. Việc await output port thể hiện contract bất đồng bộ; nếu port của dự án là đồng bộ, có thể dùng chữ ký present(output): void tương ứng.

## 4. Test Use Case bằng recording fake hoặc spy

Một recording fake lưu lại dữ liệu nhận được qua output boundary. Cách này đơn giản và không gắn test với framework mocking cụ thể:

~~~ts
// test/fakes/recording-enrollment-output.ts
import type {
  EnrollmentOverviewOutput,
  EnrollmentOverviewOutputPort,
} from "../../src/application/enrollment-overview-contract";

export class RecordingEnrollmentOutput
  implements EnrollmentOverviewOutputPort {
  readonly outputs: EnrollmentOverviewOutput[] = [];

  async present(output: EnrollmentOverviewOutput): Promise<void> {
    this.outputs.push(output);
  }
}
~~~

Test thành công:

~~~ts
import { describe, it, expect, vi } from "vitest";
import { GetEnrollmentOverview } from
  "../src/application/get-enrollment-overview";
import type { EnrollmentOverviewRepository } from
  "../src/application/enrollment-overview-contract";
import { RecordingEnrollmentOutput } from
  "./fakes/recording-enrollment-output";

describe("GetEnrollmentOverview", () => {
  it("gửi output data đúng qua output boundary", async () => {
    const repository: EnrollmentOverviewRepository = {
      findOverview: vi.fn().mockResolvedValue({
        id: "enr-42",
        courseName: "Clean Architecture",
        status: "CONFIRMED" as const,
        cancellationAllowed: true,
      }),
    };
    const output = new RecordingEnrollmentOutput();
    const useCase = new GetEnrollmentOverview(repository, output);

    await useCase.execute({ enrollmentId: "enr-42" });

    expect(repository.findOverview).toHaveBeenCalledWith("enr-42");
    expect(output.outputs).toEqual([{
      enrollmentId: "enr-42",
      courseName: "Clean Architecture",
      status: "CONFIRMED",
      canCancel: true,
    }]);
  });
});
~~~

Assertion quan trọng nhất là output data có đúng ý nghĩa nghiệp vụ. Test cũng có thể xác nhận repository nhận đúng input, nhưng không cần kiểm tra mọi lời gọi nội bộ nếu chúng không thuộc contract.

### 4.1. Test nhánh không tìm thấy resource

~~~ts
import { it, expect, vi } from "vitest";
import { GetEnrollmentOverview } from
  "../src/application/get-enrollment-overview";
import { EnrollmentNotFound } from
  "../src/application/enrollment-overview-contract";
import { RecordingEnrollmentOutput } from
  "./fakes/recording-enrollment-output";

it("không gọi output boundary khi Enrollment không tồn tại", async () => {
  const repository = {
    findOverview: vi.fn().mockResolvedValue(null),
  };
  const output = new RecordingEnrollmentOutput();
  const useCase = new GetEnrollmentOverview(repository, output);

  await expect(
    useCase.execute({ enrollmentId: "missing" }),
  ).rejects.toBeInstanceOf(EnrollmentNotFound);

  expect(output.outputs).toEqual([]);
});
~~~

Test này bảo đảm không phát success output khi Use Case thất bại. Nếu contract của dự án biểu diễn lỗi bằng output model thay vì exception, hãy kiểm tra đúng error output tương ứng; không áp đặt một kiểu xử lý lỗi duy nhất cho mọi ứng dụng.

## 5. Kiểm thử Presenter riêng với output data

Presenter là adapter ở vòng ngoài. Nó chuyển output data của Application thành view model hoặc định dạng phù hợp với caller:

~~~ts
// src/adapters/presenters/enrollment-overview-presenter.ts
import type {
  EnrollmentOverviewOutput,
  EnrollmentOverviewOutputPort,
} from "../../application/enrollment-overview-contract";

export type EnrollmentOverviewViewModel = Readonly<{
  heading: string;
  statusLabel: string;
  cancellationMessage: string;
}>;

export class EnrollmentOverviewPresenter
  implements EnrollmentOverviewOutputPort {
  viewModel?: EnrollmentOverviewViewModel;

  async present(output: EnrollmentOverviewOutput): Promise<void> {
    const statusLabel = {
      PENDING: "Đang chờ",
      CONFIRMED: "Đã xác nhận",
      CANCELLED: "Đã hủy",
    }[output.status];

    this.viewModel = {
      heading: output.courseName,
      statusLabel,
      cancellationMessage: output.canCancel
        ? "Bạn có thể hủy ghi danh."
        : "Hiện không thể hủy ghi danh.",
    };
  }
}
~~~

Test presenter độc lập:

~~~ts
import { it, expect } from "vitest";
import { EnrollmentOverviewPresenter } from
  "../src/adapters/presenters/enrollment-overview-presenter";

it("chuyển output data thành view model dễ hiển thị", async () => {
  const presenter = new EnrollmentOverviewPresenter();

  await presenter.present({
    enrollmentId: "enr-42",
    courseName: "Clean Architecture",
    status: "CONFIRMED",
    canCancel: false,
  });

  expect(presenter.viewModel).toEqual({
    heading: "Clean Architecture",
    statusLabel: "Đã xác nhận",
    cancellationMessage: "Hiện không thể hủy ghi danh.",
  });
});
~~~

Tách test Use Case và Presenter giúp xác định lỗi nằm ở đâu: Use Case gửi sai output data hay Presenter chuyển đổi sai. Không cần khởi tạo web server hoặc database thật cho hai unit test này.

## 6. Kiểu 2: Use Case trả response model trực tiếp

Với API/query đơn giản, Use Case có thể trả một kiểu kết quả thuộc Application:

~~~ts
// src/application/get-enrollment-overview-result.ts
export type EnrollmentOverviewResult =
  | {
      kind: "FOUND";
      enrollmentId: string;
      courseName: string;
      status: "PENDING" | "CONFIRMED" | "CANCELLED";
      canCancel: boolean;
    }
  | {
      kind: "NOT_FOUND";
    };

export interface EnrollmentOverviewReader {
  findOverview(enrollmentId: string): Promise<{
    id: string;
    courseName: string;
    status: "PENDING" | "CONFIRMED" | "CANCELLED";
    cancellationAllowed: boolean;
  } | null>;
}

export class GetEnrollmentOverviewDirect {
  constructor(private readonly reader: EnrollmentOverviewReader) {}

  async execute(input: {
    enrollmentId: string;
  }): Promise<EnrollmentOverviewResult> {
    const enrollment = await this.reader.findOverview(
      input.enrollmentId,
    );
    if (!enrollment) return { kind: "NOT_FOUND" };

    return {
      kind: "FOUND",
      enrollmentId: enrollment.id,
      courseName: enrollment.courseName,
      status: enrollment.status,
      canCancel:
        enrollment.cancellationAllowed &&
        (enrollment.status === "PENDING" ||
          enrollment.status === "CONFIRMED"),
    };
  }
}
~~~

Test trực tiếp giá trị trả về:

~~~ts
import { it, expect, vi } from "vitest";
import { GetEnrollmentOverviewDirect } from
  "../src/application/get-enrollment-overview-result";
import type { EnrollmentOverviewReader } from
  "../src/application/get-enrollment-overview-result";

it("trả response model thuộc Application khi tìm thấy Enrollment", async () => {
  const reader: EnrollmentOverviewReader = {
    findOverview: vi.fn().mockResolvedValue({
      id: "enr-42",
      courseName: "Clean Architecture",
      status: "CONFIRMED" as const,
      cancellationAllowed: true,
    }),
  };
  const useCase = new GetEnrollmentOverviewDirect(reader);

  const result = await useCase.execute({ enrollmentId: "enr-42" });

  expect(result).toEqual({
    kind: "FOUND",
    enrollmentId: "enr-42",
    courseName: "Clean Architecture",
    status: "CONFIRMED",
    canCancel: true,
  });
});

it("trả NOT_FOUND theo contract khi không có Enrollment", async () => {
  const reader = {
    findOverview: vi.fn().mockResolvedValue(null),
  };
  const useCase = new GetEnrollmentOverviewDirect(reader);

  await expect(
    useCase.execute({ enrollmentId: "missing" }),
  ).resolves.toEqual({ kind: "NOT_FOUND" });
});
~~~

Ở kiểu này, controller nhận result và quyết định cách biểu diễn:

~~~ts
const result = await useCase.execute({ enrollmentId });

switch (result.kind) {
  case "FOUND":
    return response.status(200).json(result);
  case "NOT_FOUND":
    return response.status(404).json({ code: "ENROLLMENT_NOT_FOUND" });
}
~~~

Đoạn controller chỉ minh họa adapter. HTTP status và response object thuộc adapter; không đưa response.status vào Use Case. CLI hoặc message adapter có thể ánh xạ cùng Application result theo cách khác.

## 7. Chọn assertion theo contract, không theo chi tiết triển khai

| Nên kiểm tra | Tránh kiểm tra |
| --- | --- |
| Output data hoặc response model có đúng field/meaning | Thứ tự gọi các private method |
| Output boundary chỉ nhận success data khi Use Case thành công | Số lần gọi mọi helper nội bộ không ảnh hưởng contract |
| Presenter tạo view model đúng | Cấu trúc object tạm bên trong presenter |
| Nhánh lỗi không phát success output | Câu lệnh SQL cụ thể trong unit test Use Case |
| Promise được await và lỗi được truyền đúng | Chỉ kiểm tra hàm được gọi mà không kiểm tra dữ liệu |
| Adapter ánh xạ Application result đúng status/protocol | Ép Use Case biết HTTP status |

Test tương tác cần kiểm tra **đúng ranh giới**. Nếu output port là dependency có ý nghĩa, ghi nhận lời gọi và payload là hợp lý. Nếu Use Case trả kết quả trực tiếp, so sánh response model là đủ; không cần tạo mock output port không tồn tại.

### 7.1. Tránh so sánh object quá rộng

Nếu response model có timestamp hoặc generated ID, hãy kiểm soát chúng bằng Clock/ID generator fake để kết quả test xác định. Chỉ assert các field thuộc contract. Đừng snapshot toàn bộ object chứa metadata không ổn định nếu thay đổi metadata không ảnh hưởng caller.

### 7.2. Kiểm tra dữ liệu không bị rò rỉ

Output data và response model không nên vô tình chứa password hash, access token, internal database key hoặc field riêng tư. Có thể thêm assertion rõ ràng:

~~~ts
expect(result).not.toHaveProperty("passwordHash");
expect(result).not.toHaveProperty("accessToken");
~~~

Tốt hơn là định nghĩa kiểu output theo allowlist ngay từ đầu, thay vì trả Domain Entity rồi xóa field ở controller.

## 8. Xử lý bất đồng bộ và lỗi của output boundary

Nếu output boundary trả Promise, Use Case phải await nó khi contract yêu cầu việc trình bày hoàn tất trước khi Use Case kết thúc. Test phải await execute:

~~~ts
import { it, expect } from "vitest";
import { GetEnrollmentOverview } from
  "../src/application/get-enrollment-overview";

it("chờ output boundary hoàn tất", async () => {
  let completed = false;
  const output = {
    present: async () => {
      await Promise.resolve();
      completed = true;
    },
  };
  const repository = {
    findOverview: async () => ({
      id: "enr-42",
      courseName: "Clean Architecture",
      status: "CONFIRMED" as const,
      cancellationAllowed: true,
    }),
  };
  const useCase = new GetEnrollmentOverview(repository, output);

  await useCase.execute({ enrollmentId: "enr-42" });
  expect(completed).toBe(true);
});
~~~

Nếu output boundary thất bại, cần quyết định rõ lỗi có làm Use Case thất bại hay không. Với presenter đồng bộ trong cùng process, lỗi thường nên được truyền đến error boundary. Với notification hoặc side effect không thiết yếu, không nên dùng presenter để che giấu một công việc nền; hãy dùng job/outbox có trạng thái và retry riêng.

## 9. Ma trận test tối thiểu

| Trường hợp | Output boundary | Trả trực tiếp |
| --- | --- | --- |
| Tìm thấy resource | Nhận đúng output data | Trả FOUND đúng dữ liệu |
| Không tìm thấy | Không gọi success presenter hoặc gửi error output theo contract | Trả NOT_FOUND hoặc lỗi đã định nghĩa |
| Policy từ chối | Không gửi success output | Trả lỗi/result từ chối |
| Dependency lỗi | Không gửi success output; lỗi được truyền đúng | Promise reject hoặc error result theo contract |
| Field nhạy cảm | Output không chứa field bị cấm | Response model không chứa field bị cấm |
| Presenter mapping | View model đúng | Không áp dụng nếu không có presenter |

Ngoài unit test, có thể viết adapter test để chứng minh controller ánh xạ output model sang HTTP/CLI đúng. Chỉ cần integration test với database khi cần xác minh query, transaction hoặc mapping persistence; không biến mọi Use Case test thành end-to-end test.

## 10. Những lỗi thường gặp

- **Mock presenter nhưng không assert payload:** test xanh dù Use Case gửi sai dữ liệu.
- **Assert chi tiết private implementation:** refactor nhỏ làm test hỏng dù hành vi không đổi.
- **Trả HTTP response từ Use Case:** Application phụ thuộc framework.
- **Trả Domain Entity trực tiếp:** caller bị ràng buộc vào mô hình nội bộ và có nguy cơ lộ field.
- **Không await output boundary:** test kết thúc trước khi output hoàn tất.
- **Không test failure path:** Use Case có thể phát success output trước khi phát hiện lỗi.
- **Dùng cùng một model cho persistence, Domain và presentation:** thay đổi một lớp lan sang các lớp khác.
- **Tạo presenter chỉ để bọc lại object không cần chuyển đổi:** tăng abstraction mà không có lợi ích rõ.

## 11. Checklist review

- [ ] Hợp đồng đầu ra thuộc Application và không import framework.
- [ ] Đã chọn rõ output boundary hay direct response model theo nhu cầu.
- [ ] Output data chỉ chứa thông tin caller được phép nhận.
- [ ] Test Use Case dùng fake/spy cho các port cần quan sát.
- [ ] Test xác nhận payload có ý nghĩa, không chỉ xác nhận hàm đã được gọi.
- [ ] Nhánh lỗi không phát success output.
- [ ] Presenter được test riêng nếu có mapping đáng kể.
- [ ] Direct result được test theo discriminated union/response contract.
- [ ] Async boundary được await và lỗi được xử lý theo contract.
- [ ] Không trả HTTP response hoặc Domain Entity trực tiếp từ Use Case.
- [ ] Có test adapter mapping khi status/protocol mapping quan trọng.

## 12. Bài tập thực hành

Use Case xem lịch học hiện gọi repository rồi trả nguyên ORM record cho controller. Một nhánh khác dùng presenter nhưng test chỉ kiểm tra presenter được gọi.

**Yêu cầu:**

1. Thiết kế output data cho lịch học chỉ gồm các field caller cần.
2. Viết phiên bản Use Case dùng output boundary và recording fake.
3. Viết test xác nhận payload, resource không tồn tại và policy từ chối.
4. Viết Presenter chuyển output data thành view model có nhãn trạng thái.
5. Viết phiên bản Use Case trả response model trực tiếp và test FOUND/NOT_FOUND.
6. Chỉ ra controller chịu trách nhiệm ánh xạ sang HTTP response ở đâu.
7. Thêm test bảo đảm response không chứa internal ID hoặc dữ liệu nhạy cảm.
8. Giải thích lựa chọn nào phù hợp hơn với API và CLI của hệ thống.

**Gợi ý tự đánh giá:** test phải kiểm tra hợp đồng mà caller quan sát được. Output boundary là port của Application; presenter là adapter. Với direct return, response model vẫn thuộc Application và adapter quyết định giao thức. Hai kiểu không được làm Use Case phụ thuộc framework.

## 13. Tổng kết

Kiểm thử đầu ra của Use Case có hai cách chính: quan sát dữ liệu được gửi qua output boundary hoặc kiểm tra response model trả về trực tiếp. Với output boundary, dùng recording fake/spy để xác nhận payload và kiểm thử presenter riêng khi có chuyển đổi. Với direct return, kiểm tra discriminated result và để adapter ánh xạ sang giao thức.

Hãy kiểm tra hành vi ở ranh giới ổn định, bao gồm nhánh thành công, lỗi và dữ liệu được phép công bố. Khi hợp đồng đầu ra thuộc Application và không chứa framework response hay Domain Entity, test vừa bảo vệ hành vi vừa cho phép thay presenter, controller hoặc transport mà không phải sửa chính sách nghiệp vụ.
