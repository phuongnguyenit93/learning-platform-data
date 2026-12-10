# Port quá tổng quát hoặc interface sao chép nguyên API của framework

## 1. Vì sao đây là một vi phạm kiến trúc?

Trong Clean Architecture, port là hợp đồng mà một vòng bên trong cần để thực hiện một capability. Adapter ở vòng ngoài triển khai hợp đồng đó bằng database, HTTP client, message broker hoặc framework cụ thể. Dependency Rule yêu cầu Application và Domain sở hữu ngôn ngữ của chính mình; chúng không nên phải hiểu API của công nghệ đang được dùng.

Hai cách thiết kế thường làm mất ranh giới này:

- **Port quá tổng quát:** một interface lớn cung cấp CRUD, query, sort, paging, transaction và nhiều thao tác mà một Use Case không cần.
- **Interface sao chép framework:** interface chỉ đổi tên hoặc bọc lại API của Axios, Prisma, Express, ORM hay message broker, giữ nguyên kiểu dữ liệu và semantics của thư viện đó.

Khi đó, interface tạo cảm giác đã có abstraction nhưng Application vẫn phụ thuộc cách framework hoạt động. Đổi ORM hoặc HTTP client vẫn buộc sửa Use Case, test và nhiều module. Port đúng nên diễn đạt điều Application cần làm bằng ngôn ngữ của capability nghiệp vụ.

### Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện port quá rộng và framework-shaped interface.
2. Phân biệt abstraction có ích với wrapper chỉ đổi tên API.
3. Thiết kế port nhỏ, rõ ý nghĩa theo nhu cầu của Use Case.
4. Đặt mapper và chuyển đổi vendor-specific error ở adapter.
5. Biết khi nào generic abstraction thực sự phù hợp.
6. Kiểm thử Use Case qua fake port và kiểm tra ranh giới bằng architecture test.

## 2. Dấu hiệu của port quá tổng quát

Ví dụ một interface dùng chung cho mọi entity:

~~~ts
// Không nên đưa query language của persistence vào Application.
export interface UniversalRepository<T, TId, TFilter, TSort> {
  findById(id: TId): Promise<T | null>;
  findMany(input: {
    filter?: TFilter;
    sort?: TSort;
    offset?: number;
    limit?: number;
    include?: string[];
  }): Promise<T[]>;
  create(value: T): Promise<T>;
  update(id: TId, value: Partial<T>): Promise<T>;
  delete(id: TId): Promise<void>;
  count(filter?: TFilter): Promise<number>;
  transaction<R>(work: () => Promise<R>): Promise<R>;
}
~~~

Interface này có thể khiến Use Case phải biết kiểu filter/sort của ORM, relation include, cách phân trang và semantics transaction. Một Use Case chỉ cần tìm Enrollment thuộc học viên và lưu trạng thái hủy lại nhận cả quyền truy vấn tùy ý, xóa và cập nhật mọi field.

Các dấu hiệu cảnh báo:

- Nhiều generic type parameter chỉ để truyền query/options của framework.
- Interface có nhiều method không liên quan đến cùng một capability.
- Consumer phải truyền chuỗi tên relation, operator hoặc query object của ORM.
- Hầu hết Use Case chỉ dùng một hoặc hai method nhưng phụ thuộc cả interface lớn.
- Fake trong unit test phải triển khai hàng loạt method không liên quan.
- Thay database buộc sửa contract của Application dù nghiệp vụ không đổi.

Generic repository không sai trong mọi trường hợp. Vấn đề xuất hiện khi abstraction phản ánh cách lưu trữ thay vì nhu cầu của consumer, hoặc khi một interface khổng lồ trở thành cổng truy cập mọi dữ liệu.

## 3. Dấu hiệu của interface sao chép API framework

Ví dụ interface HTTP client:

~~~ts
import type {
  AxiosRequestConfig,
  AxiosResponse,
} from "axios";

// Interface chỉ lặp lại cấu trúc và kiểu của Axios.
export interface HttpClient {
  get<T>(url: string, config?: AxiosRequestConfig): Promise<AxiosResponse<T>>;
  post<T>(
    url: string,
    body?: unknown,
    config?: AxiosRequestConfig,
  ): Promise<AxiosResponse<T>>;
}
~~~

Nếu Use Case phải biết URL, AxiosRequestConfig, AxiosResponse, status code và header, interface này không tạo được ranh giới có ý nghĩa. Nó chỉ giấu tên thư viện sau một interface khác.

Một ví dụ tương tự là:

- DatabaseClient.query(sql, params) được đặt tên lại thành DatabasePort.query(...) nhưng vẫn lộ SQL và cách bind parameter.
- SqsClient.sendMessage(...) được bọc bằng MessagePort.sendMessage(...) nhưng vẫn lộ queue URL, AWS request và response.
- ExpressResponse được thay bằng IResponse có status, json, send và setHeader giống hệt Express.

Không phải mọi interface có method get hoặc send đều sai. Cần xem consumer có phải hiểu semantics của framework hay không và abstraction có bảo vệ được một capability ổn định hay không.

## 4. Thiết kế port theo capability của Use Case

Thay vì tạo repository tổng quát, hãy bắt đầu từ câu hỏi: Use Case này cần làm gì để hoàn thành nhiệm vụ?

Ví dụ Use Case hủy ghi danh cần:

1. Tải Enrollment mà học viên hiện tại có quyền hủy.
2. Lưu thay đổi trạng thái sau khi Domain xác nhận hành động hợp lệ.

Port có thể được định nghĩa trong Application:

~~~ts
// src/application/cancel-enrollment-port.ts
import type { Enrollment } from "../domain/enrollment";

export interface EnrollmentCancellationPort {
  findForCancellation(input: {
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<Enrollment | null>;

  saveCancellation(enrollment: Enrollment): Promise<void>;
}
~~~

Port này diễn đạt capability cụ thể: tìm đúng ghi danh trong phạm vi actor/tenant và lưu thay đổi hủy. Nó không để Use Case tự chọn bảng, relation, SQL, query operator hoặc ORM options.

Use Case chỉ phụ thuộc contract:

~~~ts
// src/application/cancel-enrollment.ts
import type { EnrollmentCancellationPort } from
  "./cancel-enrollment-port";

export type CancelEnrollmentResult =
  | { kind: "CANCELLED"; enrollmentId: string }
  | { kind: "NOT_FOUND" }
  | { kind: "NOT_CANCELLABLE"; reason: string };

export class CancelEnrollment {
  constructor(
    private readonly enrollments: EnrollmentCancellationPort,
  ) {}

  async execute(input: {
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<CancelEnrollmentResult> {
    const enrollment = await this.enrollments.findForCancellation(input);
    if (!enrollment) return { kind: "NOT_FOUND" };

    const cancellation = enrollment.cancel();
    if (!cancellation.ok) {
      return {
        kind: "NOT_CANCELLABLE",
        reason: cancellation.reason,
      };
    }

    await this.enrollments.saveCancellation(enrollment);
    return { kind: "CANCELLED", enrollmentId: enrollment.id };
  }
}
~~~

Enrollment.cancel() ở đây là hành vi Domain, chịu trách nhiệm bảo vệ invariant như không hủy một ghi danh đã kết thúc. Port không quyết định chính sách hủy; nó chỉ cung cấp dữ liệu và lưu kết quả.

Nếu thao tác cần lưu Enrollment và outbox event nguyên tử, contract nên thể hiện capability commit tương ứng hoặc dùng Unit of Work do Application sở hữu. Không thêm beginTransaction, commit, rollback cùng API của ORM chỉ để interface trông tổng quát.

## 5. Adapter chuyển contract nghiệp vụ sang framework

Adapter được phép biết Prisma, SQL hoặc ORM. Nó chịu trách nhiệm chuyển query cụ thể thành contract của Application và map persistence row về Domain.

~~~ts
// src/adapters/persistence/prisma-enrollment-cancellation.ts
import type { PrismaClient } from "@prisma/client";
import type { EnrollmentCancellationPort } from
  "../../application/cancel-enrollment-port";
import type { Enrollment } from "../../domain/enrollment";
import { toDomain } from "./enrollment-mapper";

export class PrismaEnrollmentCancellation
  implements EnrollmentCancellationPort {
  constructor(private readonly db: PrismaClient) {}

  async findForCancellation(input: {
    enrollmentId: string;
    learnerId: string;
    tenantId: string;
  }): Promise<Enrollment | null> {
    const row = await this.db.enrollment.findFirst({
      where: {
        id: input.enrollmentId,
        learnerId: input.learnerId,
        tenantId: input.tenantId,
      },
    });
    return row ? toDomain(row) : null;
  }

  async saveCancellation(enrollment: Enrollment): Promise<void> {
    await this.db.enrollment.update({
      where: { id: enrollment.id },
      data: { status: enrollment.status.toLowerCase() },
    });
  }
}
~~~

Đây là ví dụ minh họa; schema Prisma và mapper phải khớp dự án thực tế. Trong hệ thống có cạnh tranh cập nhật, adapter cần dùng conditional update/version hoặc transaction để bảo đảm trạng thái không bị ghi đè. Port không cần phơi bày API transaction của Prisma; nó cần bảo đảm semantics lưu mà Application yêu cầu.

Khi đổi Prisma sang SQL hoặc document store, chỉ adapter và mapper thay đổi nếu contract nghiệp vụ vẫn phù hợp. Nếu contract buộc thay đổi theo query language của database, abstraction chưa đủ độc lập.

## 6. Thay interface sao chép framework bằng contract có ý nghĩa

Giả sử Use Case cần thu tiền. Nó không cần HTTP post, URL, header hay response object của payment provider. Nó cần một capability:

~~~ts
// src/application/payment-gateway.ts
export type CapturePaymentResult =
  | { kind: "CAPTURED"; providerReference: string }
  | { kind: "DECLINED"; reasonCode: string }
  | { kind: "PENDING_RECONCILIATION"; providerReference?: string };

export interface PaymentGateway {
  capture(input: {
    paymentId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<CapturePaymentResult>;
}
~~~

Adapter gọi SDK của provider và chuyển kết quả về contract:

~~~ts
// src/adapters/payment/provider-payment-gateway.ts
import type { PaymentGateway } from
  "../../application/payment-gateway";
import type { CapturePaymentResult } from
  "../../application/payment-gateway";
import { providerSdk } from "./provider-sdk";

export class ProviderPaymentGateway implements PaymentGateway {
  async capture(input: {
    paymentId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<CapturePaymentResult> {
    try {
      const response = await providerSdk.capture({
        reference: input.paymentId,
        amount: input.amountMinor,
        currency: input.currency,
        idempotencyKey: input.idempotencyKey,
      });
      return {
        kind: "CAPTURED" as const,
        providerReference: response.transaction_id,
      };
    } catch (error) {
      if (isDeclined(error)) {
        return {
          kind: "DECLINED" as const,
          reasonCode: toSafeDeclineCode(error),
        };
      }
      if (isTimeoutOrUnknownOutcome(error)) {
        return {
          kind: "PENDING_RECONCILIATION",
        };
      }
      throw mapProviderError(error);
    }
  }
}
~~~

Provider SDK, HTTP status và kiểu exception của nhà cung cấp được giữ trong adapter. Application nhận kết quả nghiệp vụ ổn định và có thể thay provider mà không sửa Use Case. Với timeout hoặc kết quả chưa xác định, contract cần biểu diễn trạng thái đó rõ ràng để workflow reconciliation xử lý; không map mọi lỗi thành DECLINED.

## 7. Port nhỏ không có nghĩa là một interface cho mỗi method

Một port tốt có thể chứa nhiều method nếu chúng cùng phục vụ một capability và có cùng lý do thay đổi. Ngược lại, tách một interface cho từng method có thể làm constructor đầy dependency và khiến việc phối hợp transaction khó hiểu.

| Thiết kế | Đánh giá |
| --- | --- |
| Một interface CRUD tổng quát cho mọi aggregate | Dễ lộ persistence semantics và quyền không cần thiết |
| Một interface chỉ có đúng một method dù các thao tác luôn đi cùng nhau | Có thể tạo quá nhiều abstraction nhỏ |
| Một port gom các thao tác cohesive của một Use Case/capability | Thường dễ hiểu và dễ fake |
| Interface giữ nguyên Axios/Prisma/SQS type | Framework vẫn rò vào Application |
| Generic abstraction có semantics ổn định, không chứa vendor type | Có thể phù hợp nếu nhiều consumer thực sự dùng cùng contract |

Đừng dùng số method làm tiêu chí duy nhất. Hãy xem sự gắn kết: các method có cùng actor, capability, consistency boundary và lý do thay đổi không? Consumer có cần tất cả chúng không?

## 8. Khi nào generic abstraction là hợp lý?

Một abstraction dùng chung có thể tốt nếu:

- Nhiều consumer thật sự cần cùng capability.
- Contract nhỏ và ổn định qua các implementation.
- Tên method mô tả semantics có ý nghĩa, không phải chi tiết vendor.
- Không phải truyền query object, transaction handle hoặc response type của framework.
- Có thể viết contract test chạy trên mọi implementation.

Ví dụ Clock.now() hoặc IdGenerator.next() là abstraction nhỏ, ổn định và không gắn framework. Một Page<T> cũng có thể phù hợp nếu pagination là khái niệm được nhiều Use Case sở hữu và semantics đã được thống nhất.

Ngược lại, GenericQueryExecutor.execute(query: PrismaQuery) không phải abstraction độc lập vì kiểu query đã buộc consumer biết Prisma.

## 9. Kiểm thử Use Case qua port hẹp

Fake chỉ cần triển khai capability mà Use Case dùng. Test có thể xác minh input có scope actor/tenant và kết quả nghiệp vụ, thay vì mock từng method của ORM:

~~~ts
import { it, expect, vi } from "vitest";
import { CancelEnrollment } from
  "../src/application/cancel-enrollment";
import type { EnrollmentCancellationPort } from
  "../src/application/cancel-enrollment-port";

it("tìm ghi danh trong đúng tenant và lưu khi hủy hợp lệ", async () => {
  const enrollment = makeCancellableEnrollment("enr-42");
  const port: EnrollmentCancellationPort = {
    findForCancellation: vi.fn().mockResolvedValue(enrollment),
    saveCancellation: vi.fn().mockResolvedValue(undefined),
  };
  const useCase = new CancelEnrollment(port);

  const result = await useCase.execute({
    enrollmentId: "enr-42",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(port.findForCancellation).toHaveBeenCalledWith({
    enrollmentId: "enr-42",
    learnerId: "learner-7",
    tenantId: "school-1",
  });
  expect(port.saveCancellation).toHaveBeenCalledWith(enrollment);
  expect(result).toEqual({
    kind: "CANCELLED",
    enrollmentId: "enr-42",
  });
});
~~~

makeCancellableEnrollment là fixture tạo Domain Entity hợp lệ theo constructor/factory của dự án. Test này không cần biết Prisma query, bảng hay tên cột.

### 9.1. Test nhánh không được phép hủy

~~~ts
it("không lưu khi Domain từ chối hủy", async () => {
  const enrollment = makeCompletedEnrollment("enr-42");
  const port: EnrollmentCancellationPort = {
    findForCancellation: vi.fn().mockResolvedValue(enrollment),
    saveCancellation: vi.fn().mockResolvedValue(undefined),
  };
  const useCase = new CancelEnrollment(port);

  const result = await useCase.execute({
    enrollmentId: "enr-42",
    learnerId: "learner-7",
    tenantId: "school-1",
  });

  expect(result.kind).toBe("NOT_CANCELLABLE");
  expect(port.saveCancellation).not.toHaveBeenCalled();
});
~~~

Test tập trung vào contract của Use Case: khi Domain từ chối, không gọi thao tác lưu. Fake không cần cài đặt method CRUD, transaction hay query option mà Use Case không sử dụng.

## 10. Kiểm thử adapter và contract

Unit test Use Case không chứng minh adapter ánh xạ database/provider chính xác. Hãy bổ sung adapter integration test để kiểm tra:

- Query chỉ tải đúng Enrollment thuộc learner và tenant được yêu cầu.
- Row được map sang Domain đúng status/date.
- Ghi trạng thái dùng đúng điều kiện version/identity.
- Provider decline, timeout và unavailable được map thành kết quả/error semantics riêng.

Nếu có nhiều implementation của cùng port, tạo contract test dùng chung:

~~~ts
import { it, expect } from "vitest";

export function enrollmentCancellationContract(
  createPort: () => EnrollmentCancellationPort,
) {
  it("trả null khi không tìm thấy Enrollment trong scope", async () => {
    const port = createPort();
    const result = await port.findForCancellation({
      enrollmentId: "missing",
      learnerId: "learner-7",
      tenantId: "school-1",
    });
    expect(result).toBeNull();
  });
}
~~~

Chạy contract suite này với adapter thật trên database test hoặc với implementation được hỗ trợ. Không chỉ chạy nó trên fake rồi suy ra Prisma adapter cũng đúng.

## 11. Phát hiện framework leakage bằng architecture test

Ngoài review code, có thể đặt rule ngăn Application import framework SDK. Ví dụ cấu hình dependency-cruiser:

~~~js
{
  name: "application-no-framework-sdk",
  severity: "error",
  from: {
    path: "^src/application(?:/|$)",
  },
  to: {
    path: "^node_modules/(?:axios|@prisma/client|express|@aws-sdk/)(?:/|$)",
  },
}
~~~

Đường dẫn package/resolver cần khớp cấu hình dependency-cruiser của repository, đặc biệt khi dùng TypeScript alias hoặc package manager tạo cấu trúc node_modules khác. Rule nên được kiểm tra bằng một import cố ý vi phạm để xác nhận nó thật sự fail.

Architecture test không thể quyết định một port có quá tổng quát về mặt semantics hay không. Nó có thể bắt dependency framework bị rò vào Application; review và contract test vẫn cần đánh giá kích thước, cohesion và usefulness của interface.

## 12. Quy trình refactor một port đáng ngờ

1. Tìm các consumer và ghi lại method mỗi Use Case thực sự dùng.
2. Xác định capability và ngôn ngữ nghiệp vụ mà consumer cần.
3. Bỏ query type, response type, exception và transaction handle của framework khỏi contract.
4. Tạo port hẹp/cohesive do Application sở hữu.
5. Chuyển code framework-specific và mapping vào adapter.
6. Viết unit test Use Case với fake mới và adapter integration test.
7. Cập nhật composition root để inject implementation.
8. Thêm architecture rule ngăn framework leakage quay lại.

Không đổi tên interface rồi giữ nguyên toàn bộ method/vendor type. Refactor chỉ có ý nghĩa khi contract mới giảm kiến thức mà vòng trong phải biết.

## 13. Những sai lầm thường gặp

- **Port tổng quát để “dùng lại sau này”:** tạo abstraction dựa trên nhu cầu chưa tồn tại.
- **Copy nguyên API framework:** đổi tên interface nhưng không giảm coupling.
- **Đưa query language của ORM vào Use Case:** persistence implementation điều khiển Application.
- **Một port chứa mọi capability:** consumer có quá nhiều quyền và fake cồng kềnh.
- **Một port cho từng method bất kể cohesion:** tăng số dependency và khó giữ transaction boundary.
- **Map mọi provider error thành một lỗi chung:** workflow không thể phân biệt decline, timeout và lỗi tạm thời.
- **Test chỉ với mock:** adapter thực tế có thể sai query hoặc mapping.
- **Cho Domain biết framework:** vi phạm Dependency Rule ngay ở lớp trong cùng.

## 14. Checklist review

- [ ] Port được đặt tên theo capability hoặc nhu cầu của consumer.
- [ ] Interface chỉ chứa thao tác liên quan và thực sự được Use Case cần.
- [ ] Không có query/options/response/exception type của framework trong Application.
- [ ] Port không chỉ đổi tên API của vendor.
- [ ] Generic abstraction có semantics ổn định và nhiều consumer thực sự cần.
- [ ] Adapter chịu trách nhiệm mapping và chuyển đổi lỗi bên ngoài.
- [ ] Transaction/consistency guarantee được thể hiện trong contract phù hợp.
- [ ] Use Case test dùng fake nhỏ và kiểm tra hành vi có ý nghĩa.
- [ ] Adapter integration/contract test xác minh implementation thật.
- [ ] Architecture test ngăn framework leakage.

## 15. Bài tập thực hành

Một Use Case CancelEnrollment phụ thuộc GenericRepository với Prisma.EnrollmentWhereInput và gọi findMany, update, delete, count. Interface PaymentClient lại sao chép các method get/post cùng AxiosResponse.

**Yêu cầu:**

1. Liệt kê phần API mà Use Case thực sự cần.
2. Thiết kế EnrollmentCancellationPort theo capability hủy ghi danh.
3. Thiết kế PaymentGateway theo nghiệp vụ capture payment.
4. Chuyển Prisma/Axios-specific mapping sang adapter.
5. Viết unit test với fake port cho success, not-found và policy rejection.
6. Viết adapter/contract test cho query scope và mapping provider errors.
7. Thêm architecture rule cấm Application import Prisma/Axios.
8. Giải thích vì sao port mới dễ thay implementation hơn và chi phí nào vẫn còn.

**Gợi ý tự đánh giá:** Use Case không biết query syntax, HTTP config hoặc response của vendor. Port đủ để thực hiện capability nhưng không cấp thêm quyền không cần thiết. Adapter có thể đổi công nghệ mà không làm thay đổi policy nghiệp vụ.

## 16. Tổng kết

Port quá tổng quát thường phản ánh nhu cầu của framework hoặc cố gắng dự đoán mọi nhu cầu tương lai. Interface sao chép framework chỉ che tên dependency, không loại bỏ coupling. Cả hai đều khiến vòng trong biết quá nhiều về cách vòng ngoài triển khai.

Hãy thiết kế port từ capability mà Use Case cần, giữ contract nhỏ và cohesive, để adapter chuyển đổi API/schema/error của framework. Generic abstraction vẫn phù hợp khi semantics thật sự ổn định và được nhiều consumer chia sẻ. Kết hợp unit test, adapter contract test và architecture rule để giữ Dependency Rule khi hệ thống thay đổi.
