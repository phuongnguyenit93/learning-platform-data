# Kiểm tra boundary, DTO và adapter có che giấu được chi tiết triển khai

## 1. Mục tiêu của review boundary

Trong Clean Architecture, boundary là hợp đồng giữa hai vùng có trách nhiệm khác nhau. Domain và Application mô tả chính sách, use case và dữ liệu cần thiết để thực hiện chúng. Adapter chuyển hợp đồng đó sang HTTP, database, message broker hoặc nhà cung cấp ngoài.

Một boundary tốt giúp vòng trong không phải biết công nghệ nào đang triển khai nó. Nếu đổi Express sang một HTTP framework khác mà Use Case phải sửa kiểu Request/Response, hoặc đổi ORM mà Application phải sửa query type, chi tiết triển khai đã rò qua boundary.

Review không chỉ hỏi “đã có interface/DTO chưa?”. Cần xác minh:

- Hợp đồng có diễn đạt nhu cầu của consumer bằng ngôn ngữ ổn định không?
- DTO có đúng owner và chỉ chứa dữ liệu cần đi qua boundary không?
- Adapter có thực sự chuyển đổi protocol/schema/error hay chỉ chuyển tiếp nguyên object của vendor?
- Dependency có hướng vào trong theo Dependency Rule không?
- Khi thay framework hoặc schema, phạm vi code cần đổi có được giới hạn ở adapter và composition root không?

### Kết quả học tập

Sau bài này, người học có thể:

1. Review hướng phụ thuộc và ownership của từng boundary.
2. Phân biệt Application input/output model với API DTO và persistence row.
3. Phát hiện framework/vendor type bị rò vào Domain hoặc Application.
4. Đánh giá adapter có che giấu schema, protocol và lỗi bên ngoài hay không.
5. Dùng unit, contract, integration và architecture test để xác minh boundary.
6. Đưa ra nhận xét review có bằng chứng và hướng sửa cụ thể.

## 2. Các tiêu chí cần kiểm tra

| Tiêu chí | Dấu hiệu đạt | Dấu hiệu rò rỉ |
| --- | --- | --- |
| Dependency direction | Domain/Application không import adapter/framework | Use Case import ORM, HTTP hoặc SDK |
| Contract ownership | Input/output port thuộc Application; Domain type thuộc Domain | Contract đặt trong package adapter rồi vòng trong import ngược |
| DTO purpose | DTO biểu diễn đúng dữ liệu qua một boundary | Một CommonDto dùng cho database, Domain và public API |
| Adapter mapping | Chuyển tên field, enum, date, error và protocol | Trả nguyên ORM row/provider response cho Use Case |
| Security | Chỉ công bố field được phép | Serialize cả entity hoặc object provider |
| Change isolation | Đổi framework chủ yếu sửa adapter/wiring | Đổi framework kéo theo sửa business policy |
| Testability | Use Case test được bằng fake port | Unit test phải dựng Express/Prisma/Axios |

Không đánh giá chất lượng boundary bằng số interface hoặc DTO. Một interface nhỏ nhưng chứa AxiosResponse vẫn rò framework; một DTO riêng chỉ đổi tên field nhưng có cùng owner và lifecycle có thể là abstraction thừa.

## 3. Theo dõi một giá trị qua các boundary

Ví dụ học viên xem thông tin ghi danh. Dữ liệu đi từ database đến Domain/Application, sau đó qua presenter thành API response:

~~~mermaid
flowchart LR
  DB["Database row"]
  PA["Persistence adapter"]
  D["Domain / Application"]
  P["HTTP presenter"]
  API["API response DTO"]
  CLIENT["Client"]
  DB --> PA
  PA -->|"map row"| D
  D --> P
  P -->|"allowlist + format"| API
  API --> CLIENT
~~~

Mỗi bước có owner riêng:

| Kiểu dữ liệu | Owner | Có thể chứa |
| --- | --- | --- |
| Persistence row | Persistence adapter | Tên cột, ORM scalar, nullable theo schema |
| Domain Entity/value object | Domain | Identity, invariant và hành vi nghiệp vụ |
| Application input/output | Application | Dữ liệu use case cần nhận/trả |
| API request/response DTO | Inbound HTTP adapter hoặc contract module | Field và format public, version của API |
| Provider request/response | Integration adapter | SDK type, mã lỗi và schema vendor |

Không phải mọi luồng đều cần đủ năm loại model. Chỉ tạo model riêng khi semantics, ownership, bảo mật hoặc nhịp thay đổi khác nhau. Nhưng khi một kiểu dữ liệu đi qua boundary, phải biết ai sở hữu nó và ai chịu trách nhiệm chuyển đổi.

## 4. Kiểm tra inbound boundary: HTTP request không đi vào Use Case

Một thiết kế rò rỉ thường truyền nguyên request object vào Application:

~~~ts
// Không nên: Application biết Express.
import type { Request, Response } from "express";

export class GetEnrollment {
  async execute(req: Request, res: Response) {
    const id = req.params.id;
    // ...
  }
}
~~~

Use Case chỉ nên nhận dữ liệu cần cho nghiệp vụ:

~~~ts
// src/application/get-enrollment.ts
export type GetEnrollmentInput = Readonly<{
  enrollmentId: string;
  learnerId: string;
  tenantId: string;
}>;

export type EnrollmentSummary = Readonly<{
  id: string;
  courseTitle: string;
  status: "PENDING" | "CONFIRMED";
  createdAt: Date;
}>;

export type GetEnrollmentResult =
  | { kind: "FOUND"; enrollment: EnrollmentSummary }
  | { kind: "NOT_FOUND" };

export interface EnrollmentReader {
  findVisibleToLearner(input: GetEnrollmentInput):
    Promise<EnrollmentSummary | null>;
}

export class GetEnrollment {
  constructor(private readonly reader: EnrollmentReader) {}

  async execute(input: GetEnrollmentInput): Promise<GetEnrollmentResult> {
    const enrollment = await this.reader.findVisibleToLearner(input);
    return enrollment
      ? { kind: "FOUND", enrollment }
      : { kind: "NOT_FOUND" };
  }
}
~~~

Controller là adapter, chuyển request thành input:

~~~ts
// src/adapters/http/get-enrollment-controller.ts
import type { Request, Response } from "express";
import type { GetEnrollment } from
  "../../application/get-enrollment";
import { presentGetEnrollment } from "./get-enrollment-presenter";

export function makeGetEnrollmentController(useCase: GetEnrollment) {
  type AuthLocals = {
    auth: { learnerId: string; tenantId: string };
  };
  return async (
    req: Request<{ id: string }>,
    res: Response<unknown, AuthLocals>,
  ) => {
    const result = await useCase.execute({
      enrollmentId: req.params.id,
      learnerId: res.locals.auth.learnerId,
      tenantId: res.locals.auth.tenantId,
    });
    const response = presentGetEnrollment(result);
    return res.status(response.statusCode).json(response.body);
  };
}
~~~

Request, Response, route parameter và authentication middleware chỉ xuất hiện ở adapter. Application nhận các giá trị đã được trích xuất, có kiểu và có ý nghĩa. Kiểu TypeScript không thay thế kiểm tra runtime: adapter phải validate route/body và chỉ đọc auth context sau khi middleware xác thực thành công. Authorization vẫn cần được thực thi ở use case/query theo policy; việc controller lấy learnerId từ session không tự chứng minh bản ghi thuộc learner đó.

## 5. Kiểm tra outbound boundary: API DTO không phải Application output

Application output mô tả kết quả use case. Presenter quyết định cách công bố kết quả thành HTTP contract:

~~~ts
// src/adapters/http/get-enrollment-presenter.ts
import type {
  GetEnrollmentResult,
} from "../../application/get-enrollment";

export type EnrollmentResponseDto = Readonly<{
  id: string;
  courseTitle: string;
  status: "pending" | "confirmed";
  createdAt: string;
}>;

export function presentGetEnrollment(result: GetEnrollmentResult) {
  if (result.kind === "NOT_FOUND") {
    return {
      statusCode: 404,
      body: { code: "ENROLLMENT_NOT_FOUND" },
    };
  }

  const body: EnrollmentResponseDto = {
    id: result.enrollment.id,
    courseTitle: result.enrollment.courseTitle,
    status: result.enrollment.status === "CONFIRMED"
      ? "confirmed"
      : "pending",
    createdAt: result.enrollment.createdAt.toISOString(),
  };

  return { statusCode: 200, body };
}
~~~

Presenter dùng allowlist field thay vì serialize nguyên Entity. Nhờ vậy, field nội bộ như learnerId, paymentProviderReference, audit metadata hoặc dữ liệu riêng tư không tự động lọt ra API khi Domain được mở rộng.

API DTO cũng là nơi định dạng ngày, tên field và enum theo contract công khai. Nếu API v2 đổi status thành state, presenter v2 có thể thay đổi mà không buộc Application đổi output model.

Không tạo một DTO chung cho mọi boundary. EnrollmentRow phản ánh schema persistence; EnrollmentSummary phản ánh output use case; EnrollmentResponseDto phản ánh public API. Chúng có thể giống nhau hôm nay nhưng có lý do thay đổi khác nhau.

## 6. Kiểm tra outbound port: adapter che giấu SDK và lỗi vendor

Port nên diễn đạt capability mà Application cần, không sao chép API của provider:

~~~ts
// src/application/payment-gateway.ts
export type CapturePaymentResult =
  | { kind: "CAPTURED"; reference: string }
  | { kind: "DECLINED"; reasonCode: string }
  | { kind: "UNKNOWN_OUTCOME" };

export type CapturePaymentInput = Readonly<{
  paymentId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
}>;

export interface PaymentGateway {
  capture(input: CapturePaymentInput): Promise<CapturePaymentResult>;
}
~~~

Adapter biết SDK và chuyển kết quả vendor về contract:

~~~ts
// src/adapters/payment/provider-payment-adapter.ts
import type { PaymentGateway } from
  "../../application/payment-gateway";
import type {
  CapturePaymentInput,
  CapturePaymentResult,
} from "../../application/payment-gateway";

type ProviderCaptureResponse = {
  state: "approved" | "declined";
  transaction_id: string;
};

interface ProviderSdk {
  capture(input: {
    reference: string;
    amount: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<ProviderCaptureResponse>;
}

interface ProviderErrorClassifier {
  isTimeoutOrConnectionLost(error: unknown): boolean;
  toUnavailableError(error: unknown): Error;
}

export class ProviderPaymentAdapter implements PaymentGateway {
  constructor(
    private readonly sdk: ProviderSdk,
    private readonly errors: ProviderErrorClassifier,
  ) {}

  async capture(input: CapturePaymentInput): Promise<CapturePaymentResult> {
    try {
      const response = await this.sdk.capture({
        reference: input.paymentId,
        amount: input.amountMinor,
        currency: input.currency,
        idempotencyKey: input.idempotencyKey,
      });

      if (response.state === "approved") {
        return {
          kind: "CAPTURED",
          reference: response.transaction_id,
        };
      }
      return {
        kind: "DECLINED",
        reasonCode: "PAYMENT_DECLINED",
      };
    } catch (error) {
      if (this.errors.isTimeoutOrConnectionLost(error)) {
        return { kind: "UNKNOWN_OUTCOME" };
      }
      throw this.errors.toUnavailableError(error);
    }
  }
}
~~~

providerSdk, response shape và exception classifier thuộc adapter; các tên trong ví dụ là minh họa cho SDK cụ thể. Không map timeout thành DECLINED: provider có thể đã xử lý giao dịch trước khi kết nối đứt. UNKNOWN_OUTCOME cho phép Application/workflow đối soát bằng idempotency key.

Một adapter tốt không chỉ bọc method. Nó chuyển đổi semantics, kiểu dữ liệu, lỗi, retryability và kết quả không xác định thành contract mà Application có thể xử lý nhất quán.

## 7. Kiểm tra persistence adapter và query leakage

Port persistence không nên buộc Application biết Prisma filter, SQL string hoặc tên relation:

~~~ts
// Không nên: query type của ORM rò vào Application.
import type { Prisma } from "@prisma/client";

export interface EnrollmentRepository {
  findMany(where: Prisma.EnrollmentWhereInput): Promise<unknown[]>;
}
~~~

Contract theo nhu cầu consumer rõ hơn:

~~~ts
import type { PrismaClient } from "@prisma/client";
import type {
  EnrollmentReader,
  EnrollmentSummary,
  GetEnrollmentInput,
} from "../../application/get-enrollment";

function mapStatus(value: string): "PENDING" | "CONFIRMED" {
  if (value === "pending") return "PENDING";
  if (value === "confirmed") return "CONFIRMED";
  throw new Error("Unsupported enrollment status");
}

export class PrismaEnrollmentReader implements EnrollmentReader {
  constructor(private readonly db: PrismaClient) {}

  async findVisibleToLearner(
    input: GetEnrollmentInput,
  ): Promise<EnrollmentSummary | null> {
    const row = await this.db.enrollment.findFirst({
      where: {
        id: input.enrollmentId,
        learnerId: input.learnerId,
        tenantId: input.tenantId,
      },
      include: { course: { select: { title: true } } },
    });
    if (!row) return null;
    return {
      id: row.id,
      courseTitle: row.course.title,
      status: mapStatus(row.status),
      createdAt: row.createdAt,
    };
  }
}
~~~

Prisma adapter chuyển input thành query và map row sang Application read model. Khi đổi ORM, contract và Use Case không cần biết query syntax mới. Review cần kiểm tra adapter giữ đủ tenant/learner scope; che giấu công nghệ không được làm mất kiểm soát truy cập.

## 8. Các dấu hiệu boundary đang bị rò rỉ

| Dấu hiệu trong code review | Rủi ro | Hướng sửa |
| --- | --- | --- |
| Request, Response, HttpException trong Application | Use Case phụ thuộc HTTP framework | Chuyển sang input/result type; map status ở controller |
| Prisma WhereInput, ORM model trong port | Query/schema điều khiển Application | Port theo capability; map row ở persistence adapter |
| AxiosResponse, SDK exception trong Use Case | Vendor protocol rò vào policy | Adapter map thành result/error nội bộ |
| Domain Entity serialize trực tiếp | Lộ field nội bộ và gắn API vào Domain | Presenter tạo response DTO theo allowlist |
| Một DTO dùng cho ORM, Domain và API | Các bên thay đổi kéo nhau | Tách theo ownership khi semantics/lifecycle khác |
| Adapter chỉ forward lời gọi | Protocol, error và vendor semantics vẫn rò ra ngoài | Map request, response, error và unknown outcome |
| any, unknown không được kiểm tra ở boundary | Dữ liệu ngoài có thể phá invariant | Parse/validate trước khi đưa vào vòng trong |
| Vendor enum/string đi xuyên nhiều layer | Đổi provider lan rộng | Map về enum/value do Application/Domain sở hữu |

Không phải mọi unknown đều sai: ở ranh giới nhận dữ liệu không tin cậy, unknown tốt hơn any nếu được parse trước khi sử dụng. Vấn đề là để dữ liệu chưa xác minh đi sâu vào Domain.

## 9. Kiểm thử presenter và DTO allowlist

Test presenter chứng minh response chỉ chứa public contract:

~~~ts
import { it, expect } from "vitest";
import { presentGetEnrollment } from
  "../src/adapters/http/get-enrollment-presenter";

it("chỉ công bố field thuộc Enrollment response", () => {
  const response = presentGetEnrollment({
    kind: "FOUND",
    enrollment: {
      id: "enr-42",
      courseTitle: "Clean Architecture",
      status: "CONFIRMED",
      createdAt: new Date("2026-12-10T08:00:00.000Z"),
    },
  });

  expect(response.statusCode).toBe(200);
  expect(response.body).toEqual({
    id: "enr-42",
    courseTitle: "Clean Architecture",
    status: "confirmed",
    createdAt: "2026-12-10T08:00:00.000Z",
  });
  expect(response.body).not.toHaveProperty("learnerId");
  expect(response.body).not.toHaveProperty("paymentProviderReference");
});
~~~

Test này bắt thay đổi public response ngoài ý muốn. Nếu response được sinh tự động từ Entity bằng serializer, thêm field vào Entity có thể làm API lộ dữ liệu mà không có thay đổi rõ trong presenter.

## 10. Kiểm thử Use Case bằng port fake

Use Case không cần HTTP server hoặc SDK thật để kiểm tra policy/điều phối:

~~~ts
import { it, expect, vi } from "vitest";
import { GetEnrollment } from
  "../src/application/get-enrollment";
import type { EnrollmentReader } from
  "../src/application/get-enrollment";

it("gọi reader bằng input contract và trả Application result", async () => {
  const reader: EnrollmentReader = {
    findVisibleToLearner: vi.fn().mockResolvedValue({
      id: "enr-42",
      courseTitle: "Clean Architecture",
      status: "CONFIRMED",
      createdAt: new Date("2026-12-10T08:00:00.000Z"),
    }),
  };
  const useCase = new GetEnrollment(reader);

  const input = {
    enrollmentId: "enr-42",
    learnerId: "learner-7",
    tenantId: "school-1",
  };
  const result = await useCase.execute(input);

  expect(reader.findVisibleToLearner).toHaveBeenCalledWith(input);
  expect(result).toMatchObject({
    kind: "FOUND",
    enrollment: {
      id: "enr-42",
      status: "CONFIRMED",
    },
  });
});
~~~

Test chỉ dùng EnrollmentReader fake. Nó không cần dựng HTTP request, Prisma client hoặc database; adapter được kiểm tra riêng ở contract/integration test.

## 11. Kiểm thử adapter theo contract

Adapter test cần xác minh hai phía:

- Input nội bộ được chuyển thành request vendor đúng field, amount, currency và idempotency key.
- Response/error vendor được chuyển thành CAPTURED, DECLINED hoặc UNKNOWN_OUTCOME đúng semantics.

~~~ts
import { it, expect, vi } from "vitest";
import { ProviderPaymentAdapter } from
  "../src/adapters/payment/provider-payment-adapter";

it("map provider approval thành kết quả nội bộ", async () => {
  const sdk = {
    capture: vi.fn().mockResolvedValue({
      state: "approved" as const,
      transaction_id: "provider-tx-8",
    }),
  };
  const adapter = new ProviderPaymentAdapter(sdk, {
    isTimeoutOrConnectionLost: () => false,
    toUnavailableError: () => new Error("Payment provider unavailable"),
  });

  await expect(adapter.capture({
    paymentId: "payment-9",
    amountMinor: 250000,
    currency: "VND",
    idempotencyKey: "enrollment-enr-42",
  })).resolves.toEqual({
    kind: "CAPTURED",
    reference: "provider-tx-8",
  });

  expect(sdk.capture).toHaveBeenCalledWith({
    reference: "payment-9",
    amount: 250000,
    currency: "VND",
    idempotencyKey: "enrollment-enr-42",
  });
});

it("không coi timeout là decline", async () => {
  const adapter = new ProviderPaymentAdapter(
    {
      capture: vi.fn().mockRejectedValue(new Error("socket timeout")),
    },
    {
      isTimeoutOrConnectionLost: () => true,
      toUnavailableError: () => new Error("Payment provider unavailable"),
    },
  );

  await expect(adapter.capture({
    paymentId: "payment-9",
    amountMinor: 250000,
    currency: "VND",
    idempotencyKey: "enrollment-enr-42",
  })).resolves.toEqual({ kind: "UNKNOWN_OUTCOME" });
});
~~~

Thêm test cho decline và timeout. Test timeout phải xác minh adapter trả UNKNOWN_OUTCOME, không trả DECLINED. Nếu có nhiều provider implementation, dùng chung contract suite để kiểm tra mỗi adapter tuân thủ cùng semantics.

## 12. Architecture test ngăn framework leakage

Review thủ công nên được hỗ trợ bằng rule tự động. Ví dụ dependency-cruiser có thể chặn Domain/Application import adapter và một số framework package:

~~~js
module.exports = {
  forbidden: [
    {
      name: "domain-no-framework-or-adapter",
      severity: "error",
      from: { path: "^src/domain(?:/|$)" },
      to: {
        path: "^src/(?:application|adapters|infrastructure|presentation)(?:/|$)|^node_modules/(?:express|@prisma/client|axios)(?:/|$)",
      },
    },
    {
      name: "application-no-framework-or-adapter",
      severity: "error",
      from: { path: "^src/application(?:/|$)" },
      to: {
        path: "^src/(?:adapters|infrastructure|presentation)(?:/|$)|^node_modules/(?:express|@prisma/client|axios)(?:/|$)",
      },
    },
  ],
};
~~~

Đường dẫn và resolver phải khớp cấu trúc repository, đặc biệt khi dùng TypeScript path alias. Chạy rule trên source root thực tế và thử một import cố ý vi phạm để chứng minh rule fail. Architecture test phát hiện dependency sai; nó không tự đánh giá DTO có đúng semantics hay adapter có mapping đầy đủ hay không.

Đưa lệnh vào CI:

~~~json
{
  "scripts": {
    "architecture:check": "depcruise --config .dependency-cruiser.cjs src"
  }
}
~~~

Đặt job làm required check nếu nhóm muốn chặn pull request vi phạm Dependency Rule.

## 13. Quy trình review một boundary

Khi review một luồng mới hoặc một pull request refactor, lần theo dữ liệu từ đầu đến cuối:

1. **Xác định consumer:** lớp nào cần capability và vì sao?
2. **Kiểm tra contract:** tên, kiểu và semantics có thuộc ngôn ngữ của consumer không?
3. **Kiểm tra ownership:** DTO/port được định nghĩa ở layer có quyền thay đổi nó không?
4. **Kiểm tra chiều phụ thuộc:** import có hướng vào trong không?
5. **Kiểm tra mapping:** adapter có chuyển đổi dữ liệu và lỗi hay chuyển tiếp object vendor?
6. **Kiểm tra dữ liệu nhạy cảm:** chỉ field cần thiết mới đi qua boundary?
7. **Kiểm tra failure semantics:** timeout, unavailable, invalid input và not-found có được phân biệt?
8. **Kiểm tra test:** có unit test cho consumer và contract/integration test cho adapter?
9. **Thử giả định thay công nghệ:** đổi ORM/framework/provider sẽ phải sửa những file nào?

Một nhận xét review tốt chỉ ra bằng chứng cụ thể, ví dụ: “GetEnrollmentInput đang nhận Express.Request; chuyển ba field cần thiết thành input type của Application và trích chúng ở controller.” Tránh nhận xét chung chung như “cần clean architecture hơn”.

## 14. Những sai lầm thường gặp

- **Có interface là cho rằng đã có abstraction:** interface vẫn có thể chứa toàn bộ API vendor.
- **Một DTO cho mọi layer:** thay đổi database có thể phá API và Domain.
- **Trả Entity trực tiếp qua HTTP:** public contract vô tình phụ thuộc model nội bộ.
- **Adapter chỉ forward lời gọi:** protocol, error và vendor semantics vẫn rò ra ngoài.
- **Đặt mapper ở Domain:** Domain phải biết schema hoặc framework.
- **Dùng any để né mapping:** mất kiểm tra dữ liệu ở boundary.
- **Chỉ unit test Use Case:** không phát hiện adapter chuyển sai field hoặc error.
- **Chỉ architecture test:** dependency direction đúng nhưng semantics của DTO vẫn có thể sai.
- **Không kiểm tra timeout/unknown outcome:** workflow có thể coi giao dịch chưa rõ kết quả là thất bại chắc chắn.

## 15. Checklist review

- [ ] Domain/Application không import HTTP, ORM, SDK hoặc adapter.
- [ ] Port được đặt theo capability của consumer.
- [ ] Application input/output không chứa framework/vendor type.
- [ ] API DTO và persistence row có owner rõ, không dùng chung tùy tiện.
- [ ] Presenter/mapper dùng allowlist và format public contract.
- [ ] Adapter chuyển request, response, error và unknown outcome.
- [ ] Dữ liệu ngoài được parse/validate trước khi vào vòng trong.
- [ ] Tenant/actor scope không bị mất khi mapping.
- [ ] Có Use Case unit test với fake port.
- [ ] Có adapter contract/integration test cho mapping và failure semantics.
- [ ] Có architecture rule chạy trong CI.
- [ ] Đã xem xét phạm vi thay đổi nếu thay framework/schema/provider.

## 16. Bài tập thực hành

Một API xem Enrollment hiện truyền Express.Request vào Use Case, repository port nhận Prisma.EnrollmentWhereInput, controller serialize trực tiếp ORM entity, còn payment adapter trả nguyên SDK response.

**Yêu cầu:**

1. Liệt kê từng framework/vendor type đang vượt qua boundary.
2. Thiết kế GetEnrollmentInput và EnrollmentSummary cho Application.
3. Tạo EnrollmentResponseDto và presenter dùng allowlist.
4. Thay query port bằng capability findVisibleToLearner.
5. Thiết kế PaymentGateway với kết quả CAPTURED, DECLINED, UNKNOWN_OUTCOME.
6. Chuyển Prisma/SDK mapping vào adapter.
7. Viết test presenter, Use Case fake và provider adapter contract.
8. Thêm architecture rule cấm import framework trong Domain/Application.
9. Nêu những file cần đổi nếu thay Express, Prisma hoặc payment provider.

**Gợi ý tự đánh giá:** vòng trong chỉ biết contract có ý nghĩa nghiệp vụ; adapter biết công nghệ; API chỉ công bố field được phép; timeout không bị nhầm thành decline. Test phải chứng minh cả hướng phụ thuộc lẫn semantics của dữ liệu.

## 17. Tổng kết

Boundary, DTO và adapter che giấu chi tiết triển khai khi mỗi hợp đồng có owner rõ, diễn đạt nhu cầu của consumer và không mang type/protocol của framework vào vòng trong. DTO cần phục vụ một boundary cụ thể; adapter phải thực sự chuyển đổi schema, error và semantics; presenter phải kiểm soát dữ liệu được công bố.

Review hiệu quả kết hợp lần theo data flow, kiểm tra dependency direction và xác minh bằng unit, contract, integration cùng architecture test. Câu hỏi cuối cùng rất thực tế: nếu thay HTTP framework, database hoặc provider, chính sách nghiệp vụ và contract Application có còn giữ nguyên không? Nếu có, boundary đang bảo vệ được hệ thống trước thay đổi.
