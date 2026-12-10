# Kiểm thử controller độc lập bằng hợp đồng input và output quan sát được

## 1. Controller cần được kiểm thử ở ranh giới nào?

Một nền tảng học tập có endpoint cho học viên ghi danh khóa học. Controller nhận request, lấy danh tính từ phiên đã xác thực, gọi use case và chuyển kết quả thành HTTP status cùng JSON response.

Khi kiểm thử controller độc lập, ta tập trung vào hai hợp đồng có thể quan sát:

1. **Input gửi vào application:** controller có tạo đúng command từ request và chuyển cho input port đúng một lần khi request hợp lệ không?
2. **Output trả cho caller:** controller có tạo đúng status, headers và body theo kết quả use case không?

Ta không cần khởi động database, gọi API bên ngoài hoặc tạo HTTP server thật chỉ để xác nhận phép ánh xạ này. Một fake input port cho phép điều khiển kết quả use case và ghi nhận command controller đã gửi. Sau đó test quan sát response mà controller trả về.

> **Mục tiêu:** Kiểm tra hành vi ở boundary, không khóa test vào chi tiết triển khai bên trong.

## 2. Phân biệt controller, use case và framework

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **HTTP framework** | Nhận socket/request, parse route/body, chạy middleware và serialize response | Express, Fastify hoặc framework khác |
| **Controller** | Chuyển request đã được framework/middleware chuẩn bị thành input của use case; ánh xạ kết quả ra HTTP response | `EnrollmentController.post(...)` |
| **Input port** | Công bố một khả năng ứng dụng với command và kết quả có ngữ nghĩa | `EnrollLearner.execute(command)` |
| **Use-case interactor** | Điều phối đọc dữ liệu, domain behavior và lưu kết quả | `EnrollLearnerInteractor` |
| **Domain** | Bảo vệ bất biến và quyết định nghiệp vụ | Chính sách tiên quyết, trạng thái ghi danh |
| **Outbound adapter** | Thực hiện việc đọc/ghi/API qua các port của application | SQL enrollment repository |

Controller không nên tự quyết định học viên đã hoàn thành khóa tiên quyết hay chưa, không tự viết SQL và không gọi payment SDK. Những việc đó thuộc use case, domain hoặc adapter tương ứng.

### 2.1. Hướng phụ thuộc

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> FW["HTTP framework"]
    FW --> CTRL["EnrollmentController"]
    CTRL --> PORT["Input port<br/>EnrollLearner"]
    UC["Use-case interactor"] --> PORT
    UC --> DOMAIN["Domain policy"]
    UC --> OUT["Output ports"]
    DB["Persistence adapter"] --> OUT
    ROOT["Composition root"] --> FW
    ROOT --> CTRL
    ROOT --> UC
    ROOT --> DB
```

Controller phụ thuộc vào hợp đồng input port do application sở hữu. Use case hiện thực hợp đồng đó và phụ thuộc vào các output port cần thiết. Composition root nối implementation cụ thể.

**Hướng phụ thuộc mã nguồn** đi từ controller ở vòng ngoài vào hợp đồng application. Trong lúc chạy, controller gọi use case; đó là control flow, không phải lý do để use case import controller hoặc HTTP framework.

## 3. “Hợp đồng input và output quan sát được” nghĩa là gì?

Ta không cần kiểm tra private method, biến cục bộ hoặc số lần controller gọi một hàm helper. Ta kiểm tra những điều một caller và application có thể quan sát tại boundary.

### 3.1. Input contract

Input contract gồm:

- Request có principal đã xác thực hay không.
- Route parameter có đúng kiểu và định dạng giao thức yêu cầu không.
- Controller có lấy learner ID từ **security context đáng tin** thay vì field tùy ý do client gửi không.
- Command gửi vào input port có đúng các giá trị và đúng ý nghĩa không.
- Request không hợp lệ có bị chặn trước khi gọi use case không.

### 3.2. Output contract

Output contract gồm:

- HTTP status code.
- Headers có ý nghĩa với giao thức, nếu có.
- Body và tên field được công bố.
- Kết quả nghiệp vụ nào ánh xạ thành response nào.
- Lỗi phụ thuộc tạm thời có được trình bày theo hợp đồng API hay không.
- Lỗi không dự kiến có được chuyển tiếp cho error middleware thay vì bị biến thành kết quả nghiệp vụ giả hay không.

### 3.3. Điều không thuộc controller unit test

| Nội dung | Nơi kiểm thử phù hợp |
| --- | --- |
| Điều kiện tiên quyết của khóa học | Unit test domain policy |
| Use case gọi repository đúng thứ tự | Unit test use case với fake output ports |
| SQL query, transaction và unique constraint | Integration test persistence adapter |
| Token/session có được xác minh thật | Integration test authentication middleware |
| Framework có đăng ký route và serialize JSON đúng | HTTP integration/contract test |
| Controller chuyển request thành command và result thành response | **Controller unit test** |

Một test controller không cần chứng minh mọi tầng đều đúng. Nó cần chứng minh phần chuyển đổi mà controller chịu trách nhiệm.

## 4. Xác định input port trước khi viết test

Ví dụ ghi danh khóa học có các kết quả ứng dụng sau:

- `ENROLLED`: tạo mới một lượt ghi danh.
- `ALREADY_ENROLLED`: lượt ghi danh đã tồn tại.
- `COURSE_NOT_FOUND`: không tìm thấy khóa.
- `COURSE_CLOSED`: khóa đã đóng ghi danh.
- `MISSING_PREREQUISITES`: học viên còn thiếu khóa tiên quyết.
- `SUBSCRIPTION_REQUIRED`: học viên chưa có quyền học theo gói yêu cầu.

Đây là **kết quả use case**, chưa phải HTTP status code. Một adapter CLI có thể in thông báo; một HTTP adapter có thể dùng 404, 409 hoặc 403 theo API contract.

### 4.1. Khai báo input model và kết quả ứng dụng

```ts
// enrollment/application/enroll-learner.ts
export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult =
  | Readonly<{
      kind: "ENROLLED";
      enrollmentId: string;
    }>
  | Readonly<{
      kind: "ALREADY_ENROLLED";
      enrollmentId: string;
    }>
  | Readonly<{ kind: "COURSE_NOT_FOUND" }>
  | Readonly<{ kind: "COURSE_CLOSED" }>
  | Readonly<{
      kind: "MISSING_PREREQUISITES";
      courseIds: readonly string[];
    }>
  | Readonly<{ kind: "SUBSCRIPTION_REQUIRED" }>;

export interface EnrollLearner {
  execute(command: EnrollCommand): Promise<EnrollResult>;
}

// Lỗi application đã được chuẩn hóa để inbound adapter biết
// rằng một dependency thiết yếu đang tạm thời không khả dụng.
export class EnrollmentDependencyUnavailableError extends Error {
  constructor() {
    super("Enrollment dependency is unavailable");
  }
}
```

Hợp đồng không nhận `Express.Request`, không trả ORM entity và không chứa số 201/404. Các kiểu này thuộc application, có thể được dùng từ HTTP, CLI hoặc message consumer.

### 4.2. Phân biệt kết quả nghiệp vụ với lỗi kỹ thuật

`COURSE_CLOSED` là một kết quả nghiệp vụ hợp lệ. Database timeout hoặc dịch vụ gói học không phản hồi là lỗi kỹ thuật đã được chuẩn hóa. Controller có thể ánh xạ một số lỗi application đã biết, nhưng không nên bắt mọi exception rồi trả `COURSE_NOT_FOUND`.

Lỗi bất ngờ như bug hoặc vi phạm invariant nên đi tới error middleware chung để được ghi nhận và xử lý. Nếu biến mọi lỗi thành HTTP 400, API sẽ che giấu sự cố và gây khó chẩn đoán.

## 5. Thiết kế controller với response có thể quan sát

Để test độc lập framework, ta định nghĩa một request/response model nhỏ ở adapter. Trong hệ thống thật, HTTP framework sẽ chuyển object của nó sang kiểu này trước khi gọi controller.

### 5.1. Kiểu dữ liệu của HTTP adapter

```ts
// enrollment/adapters/http/enrollment-controller.ts
import {
  type EnrollLearner,
  type EnrollResult,
  type EnrollCommand,
  EnrollmentDependencyUnavailableError
} from "../../application/enroll-learner";

export type AuthenticatedPrincipal = Readonly<{
  learnerId: string;
}>;

export type EnrollmentHttpRequest = Readonly<{
  principal: AuthenticatedPrincipal | null;
  params: Readonly<{
    courseId: unknown;
  }>;
  body?: unknown;
}>;

export type EnrollmentHttpResponse = Readonly<{
  statusCode: number;
  headers?: Readonly<Record<string, string>>;
  body: unknown;
}>;

function present(result: EnrollResult): EnrollmentHttpResponse {
  switch (result.kind) {
    case "ENROLLED":
      return {
        statusCode: 201,
        headers: { Location: "/enrollments/" + result.enrollmentId },
        body: {
          enrollmentId: result.enrollmentId,
          status: "enrolled"
        }
      };
    case "ALREADY_ENROLLED":
      return {
        statusCode: 200,
        body: {
          enrollmentId: result.enrollmentId,
          status: "already_enrolled"
        }
      };
    case "COURSE_NOT_FOUND":
      return {
        statusCode: 404,
        body: { error: "course_not_found" }
      };
    case "COURSE_CLOSED":
      return {
        statusCode: 409,
        body: { error: "course_closed" }
      };
    case "MISSING_PREREQUISITES":
      return {
        statusCode: 409,
        body: {
          error: "missing_prerequisites",
          courseIds: result.courseIds
        }
      };
    case "SUBSCRIPTION_REQUIRED":
      return {
        statusCode: 403,
        body: { error: "subscription_required" }
      };
    default:
      return assertNever(result);
  }
}

function assertNever(value: never): never {
  throw new Error("Unhandled enrollment result: " + JSON.stringify(value));
}

export class EnrollmentController {
  constructor(private readonly useCase: EnrollLearner) {}

  async post(
    request: EnrollmentHttpRequest
  ): Promise<EnrollmentHttpResponse> {
    if (
      request.principal === null ||
      !request.principal.learnerId.trim()
    ) {
      return {
        statusCode: 401,
        body: { error: "unauthenticated" }
      };
    }

    const courseId = request.params.courseId;
    if (
      typeof courseId !== "string" ||
      courseId.trim().length === 0
    ) {
      return {
        statusCode: 400,
        body: { error: "invalid_course_id" }
      };
    }

    const command: EnrollCommand = {
      learnerId: request.principal.learnerId,
      courseId
    };

    try {
      const result = await this.useCase.execute(command);
      return present(result);
    } catch (error) {
      if (error instanceof EnrollmentDependencyUnavailableError) {
        return {
          statusCode: 503,
          headers: { "Retry-After": "5" },
          body: { error: "dependency_unavailable" }
        };
      }
      throw error;
    }
  }
}
```

### 5.2. Những cam kết có thể test

1. **Unauthenticated:** thiếu principal trả 401 và không gọi use case.
2. **Invalid input:** course ID sai kiểu hoặc rỗng trả 400 và không gọi use case.
3. **Authenticated:** learner ID lấy từ principal được chuyển vào command; không nhận ID do body tự khai.
4. **Created:** kết quả `ENROLLED` trả 201, body có enrollment ID và header `Location`.
5. **Existing:** kết quả `ALREADY_ENROLLED` trả 200 với trạng thái phù hợp.
6. **Business rejection:** từng kết quả từ chối có mapping HTTP rõ ràng.
7. **Known dependency failure:** lỗi tạm thời đã chuẩn hóa trả 503.
8. **Unexpected failure:** lỗi không được nhận diện tiếp tục được ném ra để middleware xử lý.

Các status 201/200/404/409/403/503 là lựa chọn của API minh họa. Dự án thực tế phải tuân theo hợp đồng API đang công bố. Điều cần giữ ổn định là **controller thực hiện mapping có chủ đích**, không để use case phải biết mã status.

## 6. Fake input port: kiểm soát đầu vào và ghi nhận lời gọi

Fake là một đối tượng nhỏ có hành vi do test điều khiển. Nó vừa cho phép chọn kết quả use case, vừa ghi nhận command mà controller gửi.

```ts
// enrollment/adapters/http/fakes/fake-enroll-learner.ts
import {
  type EnrollLearner,
  type EnrollCommand,
  type EnrollResult
} from "../../../application/enroll-learner";

export class FakeEnrollLearner implements EnrollLearner {
  readonly receivedCommands: EnrollCommand[] = [];

  result: EnrollResult = { kind: "COURSE_NOT_FOUND" };
  failure: Error | null = null;

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    this.receivedCommands.push(command);
    if (this.failure !== null) {
      throw this.failure;
    }
    return this.result;
  }
}
```

Fake này **thực hiện đúng interface của input port**. Nó không cần biết controller gọi hàm helper nào hoặc dùng bao nhiêu biến cục bộ. Các test chỉ quan sát command và response.

Một fake thường phù hợp hơn mock framework phức tạp khi chỉ cần một vài giá trị điều khiển. Nếu dự án đã dùng thư viện spy/mock, có thể dùng nó; mục tiêu vẫn là quan sát hợp đồng thay vì kiểm tra implementation details.

## 7. Unit test controller: kiểm tra input contract

### 7.1. Danh tính từ principal đi vào command

```ts
// enrollment/adapters/http/enrollment-controller.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  EnrollmentDependencyUnavailableError
} from "../../application/enroll-learner";
import { EnrollmentController } from "./enrollment-controller";
import { FakeEnrollLearner } from "./fakes/fake-enroll-learner";

test("chuyển principal và route parameter thành command", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = {
    kind: "ENROLLED",
    enrollmentId: "enr-314"
  };

  const controller = new EnrollmentController(fake);
  await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(fake.receivedCommands, [{
    learnerId: "learner-7",
    courseId: "clean-architecture"
  }]);
});
```

Test xác nhận controller **lấy learner ID từ principal** và chuyển đúng course ID. Nó không cần biết use case đọc repository hay áp dụng domain policy nào.

### 7.2. Request không hợp lệ không đi vào application

```ts
test("không có principal thì trả 401 và không gọi use case", async () => {
  const fake = new FakeEnrollLearner();
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: null,
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 401,
    body: { error: "unauthenticated" }
  });
  assert.equal(fake.receivedCommands.length, 0);
});

test("course ID sai kiểu bị từ chối trước input port", async () => {
  const fake = new FakeEnrollLearner();
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: { id: "clean-architecture" } }
  });

  assert.deepEqual(response, {
    statusCode: 400,
    body: { error: "invalid_course_id" }
  });
  assert.equal(fake.receivedCommands.length, 0);
});
```

Hai test này kiểm tra **guard ở boundary**. Nếu controller gọi use case trước rồi mới kiểm tra principal hoặc route parameter, test sẽ thất bại dù response cuối cùng trông có vẻ đúng.

### 7.3. Không lấy danh tính từ dữ liệu caller tự khai

Giả sử một HTTP request còn có body chứa `learnerId`. Contract của ví dụ không sử dụng trường đó; danh tính phải đến từ principal đã xác thực. Có thể thêm test:

```ts
test("body do client khai không ghi đè learner ID đã xác thực", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = { kind: "ALREADY_ENROLLED", enrollmentId: "enr-1" };
  const controller = new EnrollmentController(fake);

  await controller.post({
    principal: { learnerId: "learner-authenticated" },
    params: { courseId: "clean-architecture" },
    body: { learnerId: "learner-attacker" }
  });

  assert.deepEqual(fake.receivedCommands, [{
    learnerId: "learner-authenticated",
    courseId: "clean-architecture"
  }]);
});
```

Ở kiểu request tối giản hiện tại không có body, vì thế test chứng minh input contract không nhận learner ID do caller tự gửi. Nếu controller thực tế nhận cả body, hãy thêm body vào kiểu request và xác minh body field không thể thay thế principal.

## 8. Unit test controller: kiểm tra output contract

### 8.1. Thành công tạo mới

```ts
test("ENROLLED được ánh xạ thành 201 và Location", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = {
    kind: "ENROLLED",
    enrollmentId: "enr-314"
  };
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 201,
    headers: { Location: "/enrollments/enr-314" },
    body: {
      enrollmentId: "enr-314",
      status: "enrolled"
    }
  });
});
```

### 8.2. Đã ghi danh trước đó

```ts
test("ALREADY_ENROLLED trả 200 và không giả vờ tạo mới", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = {
    kind: "ALREADY_ENROLLED",
    enrollmentId: "enr-existing"
  };
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 200,
    body: {
      enrollmentId: "enr-existing",
      status: "already_enrolled"
    }
  });
});
```

### 8.3. Kết quả nghiệp vụ bị từ chối

```ts
test("thiếu khóa tiên quyết trả 409 cùng danh sách khóa còn thiếu", async () => {
  const fake = new FakeEnrollLearner();
  fake.result = {
    kind: "MISSING_PREREQUISITES",
    courseIds: ["intro-programming", "data-structures"]
  };
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 409,
    body: {
      error: "missing_prerequisites",
      courseIds: ["intro-programming", "data-structures"]
    }
  });
});
```

Có thể bổ sung các test tương tự cho `COURSE_NOT_FOUND` → 404, `COURSE_CLOSED` → 409 và `SUBSCRIPTION_REQUIRED` → 403. Nếu các kết quả có cùng một mapping, có thể dùng test dạng bảng để giảm lặp mà vẫn kiểm tra rõ từng trường hợp.

### 8.4. Test dạng bảng cho nhiều kết quả

```ts
test("ánh xạ các kết quả nghiệp vụ còn lại", async (t) => {
  const cases = [
    {
      result: { kind: "COURSE_NOT_FOUND" } as const,
      expected: {
        statusCode: 404,
        body: { error: "course_not_found" }
      }
    },
    {
      result: { kind: "COURSE_CLOSED" } as const,
      expected: {
        statusCode: 409,
        body: { error: "course_closed" }
      }
    },
    {
      result: { kind: "SUBSCRIPTION_REQUIRED" } as const,
      expected: {
        statusCode: 403,
        body: { error: "subscription_required" }
      }
    }
  ];

  for (const item of cases) {
    await t.test(item.result.kind, async () => {
      const fake = new FakeEnrollLearner();
      fake.result = item.result;
      const response = await new EnrollmentController(fake).post({
        principal: { learnerId: "learner-7" },
        params: { courseId: "clean-architecture" }
      });
      assert.deepEqual(response, item.expected);
    });
  }
});
```

Test dạng bảng phù hợp khi nhiều trường hợp chỉ khác kết quả và response mong đợi. Tránh biến bảng thành một test khổng lồ không chỉ ra được case nào thất bại; tên subtest phải có ý nghĩa.

## 9. Kiểm thử lỗi: không biến lỗi kỹ thuật thành kết quả nghiệp vụ

### 9.1. Lỗi dependency đã biết

```ts
test("dependency unavailable được ánh xạ thành 503", async () => {
  const fake = new FakeEnrollLearner();
  fake.failure = new EnrollmentDependencyUnavailableError();
  const controller = new EnrollmentController(fake);

  const response = await controller.post({
    principal: { learnerId: "learner-7" },
    params: { courseId: "clean-architecture" }
  });

  assert.deepEqual(response, {
    statusCode: 503,
    headers: { "Retry-After": "5" },
    body: { error: "dependency_unavailable" }
  });
});
```

Ở hệ thống thực, header `Retry-After` chỉ nên được gửi nếu chính sách retry và khả năng phục hồi của dịch vụ cho phép. Giá trị 5 giây là ví dụ minh họa, không phải mặc định cho mọi lỗi.

### 9.2. Lỗi không dự kiến được chuyển tiếp

```ts
test("lỗi không được nhận diện không bị đổi thành response nghiệp vụ", async () => {
  const fake = new FakeEnrollLearner();
  fake.failure = new Error("unexpected programming failure");
  const controller = new EnrollmentController(fake);

  await assert.rejects(
    controller.post({
      principal: { learnerId: "learner-7" },
      params: { courseId: "clean-architecture" }
    }),
    /unexpected programming failure/
  );
});
```

Controller có thể để error middleware chung ghi log, gắn correlation ID và trả 500. Nó không nên trả 404 chỉ vì một lỗi bất kỳ xảy ra. Nếu một lỗi hạ tầng cụ thể cần ánh xạ riêng, hãy định nghĩa loại lỗi application rõ ràng và test mapping đó.

### 9.3. Vì sao không mock sâu repository trong controller test?

Controller chỉ biết input port `EnrollLearner`. Nếu test controller phải mock SQL repository, transaction, domain entity và API gói học, điều đó cho thấy test đã vượt qua ranh giới cần kiểm tra.

Các thành phần đó thuộc test use case hoặc integration test của adapter. Một fake input port cho phép controller được kiểm thử nhanh, cô lập và ổn định khi nội bộ use case thay đổi.

## 10. Kiểm thử controller theo hợp đồng, không theo implementation details

Một test tốt quan sát:

- Command thực sự được gửi vào input port.
- Số lần gọi phù hợp với hành vi boundary (ví dụ một lần cho request hợp lệ, không gọi khi request bị chặn).
- Status, headers và body đúng.
- Kết quả lỗi được xử lý đúng theo hợp đồng.

Không nên quan sát:

- Controller dùng bao nhiêu biến cục bộ.
- Private helper nào được gọi.
- Controller dùng `switch` hay map lookup.
- Thứ tự các dòng code không ảnh hưởng hợp đồng.
- Tên biến tạm hoặc cách format JSON nội bộ trước serialization.

### 10.1. Khi nào kiểm tra số lần gọi?

Số lần gọi là **hành vi quan sát được** khi nó bảo vệ một cam kết có ý nghĩa, ví dụ:

- Request không xác thực không được gọi use case.
- Request hợp lệ gọi use case một lần.
- Không gọi lại use case chỉ để tạo response thứ hai.

Nhưng nếu test yêu cầu controller gọi đúng ba private helper theo thứ tự, đó thường là kiểm thử implementation. Hãy kiểm tra command cuối cùng và response, trừ khi một tương tác cụ thể là cam kết boundary.

### 10.2. Snapshot test có đủ không?

Snapshot có thể giúp phát hiện thay đổi response JSON, nhưng không giải thích rõ vì sao thay đổi đó sai. Nên dùng assertion cụ thể cho status, headers và field quan trọng; snapshot chỉ bổ sung khi response lớn và có quy tắc review rõ.

Đặc biệt, snapshot không tự xác minh controller đã lấy danh tính từ principal đáng tin hoặc không gọi use case khi request sai.

## 11. Unit test controller khác integration test HTTP như thế nào?

### 11.1. Controller unit test

Gọi trực tiếp `controller.post(request)` bằng object thuần, inject fake input port và kiểm tra response object. Không cần khởi động framework, router, middleware, socket hoặc database.

**Nó chứng minh:** logic mapping tại controller.

### 11.2. HTTP integration test

Khởi động router/application test với framework thật, gửi HTTP request qua client test và kiểm tra response đã serialize:

```ts
// Ví dụ minh họa kiểu test với HTTP test client.
test("POST /courses/:courseId/enrollments trả JSON đúng contract", async () => {
  const app = buildTestHttpApp({
    useCase: {
      execute: async () => ({
        kind: "ENROLLED",
        enrollmentId: "enr-314"
      })
    },
    authenticatedLearnerId: "learner-7"
  });

  const response = await request(app)
    .post("/courses/clean-architecture/enrollments")
    .set("Authorization", "Bearer test-token");

  assert.equal(response.status, 201);
  assert.equal(response.headers.location, "/enrollments/enr-314");
  assert.deepEqual(response.body, {
    enrollmentId: "enr-314",
    status: "enrolled"
  });
});
```

Đây là **mã giả theo phong cách một HTTP test client**, không phải chương trình chạy độc lập: `buildTestHttpApp`, `request` và authentication middleware phải được định nghĩa bởi framework của dự án. Integration test xác minh router, middleware, controller binding và serialization thật.

### 11.3. Test authentication và authorization

Controller unit test nhận `principal` như một dữ liệu đã được xác thực. Nó không thể chứng minh token JWT có chữ ký đúng, session còn hạn hoặc role được lấy từ nguồn tin cậy.

Các cam kết đó cần test middleware/security adapter riêng:

- Token thiếu hoặc sai chữ ký bị từ chối.
- Token hết hạn không tạo principal hợp lệ.
- Danh tính từ token được truyền vào controller.
- Người dùng không thể thay learner ID bằng body/query/header tự khai.
- Role/tenant được kiểm tra đúng với hành động được phép.

Đừng gộp mọi test bảo mật vào một unit test controller rồi cho rằng toàn bộ trust boundary đã được xác minh.

## 12. Ma trận kiểm thử tối thiểu

| Nhóm | Trường hợp | Input port được gọi? | Output mong đợi |
| --- | --- | --- | --- |
| Authentication | Không có principal | Không | 401 |
| Input validation | Course ID sai kiểu/rỗng | Không | 400 |
| Mapping input | Principal hợp lệ, course ID hợp lệ | Có, command đúng | Response theo kết quả fake |
| Success | `ENROLLED` | Có | 201 + ID + Location |
| Idempotent result | `ALREADY_ENROLLED` | Có | 200 + ID |
| Business rejection | `COURSE_NOT_FOUND` | Có | 404 |
| Business rejection | `COURSE_CLOSED` | Có | 409 |
| Business rejection | `MISSING_PREREQUISITES` | Có | 409 + danh sách thiếu |
| Business rejection | `SUBSCRIPTION_REQUIRED` | Có | 403 |
| Dependency | Lỗi đã chuẩn hóa | Có | 503 |
| Unexpected error | Bug/lỗi không nhận diện | Có | Ném tiếp cho middleware |

Ma trận này không có nghĩa mỗi controller đều phải có đúng các case trên. Hãy lấy kết quả thực tế của input port và hợp đồng giao thức để chọn các nhánh cần kiểm thử.

## 13. Những anti-pattern phổ biến

| Anti-pattern | Vì sao gây hại? | Cách xử lý |
| --- | --- | --- |
| Controller test bằng database thật dù chỉ test mapping | Chậm, phụ thuộc môi trường và kiểm tra nhiều tầng cùng lúc | Inject fake input port |
| Mock private method hoặc kiểm tra cấu trúc nội bộ | Refactor nhỏ cũng làm test hỏng dù behavior không đổi | Assert command và response |
| Chỉ test status code, bỏ qua body và headers | Có thể trả đúng mã nhưng sai contract | Kiểm tra các trường caller thực sự dựa vào |
| Không xác minh command gửi vào use case | Controller có thể truyền sai ID nhưng test vẫn xanh | Ghi nhận command ở fake |
| Lấy learner ID từ request body | Caller có thể giả mạo danh tính nếu không có kiểm tra phù hợp | Lấy từ principal đã xác thực |
| Bắt mọi exception rồi trả 400/404 | Che lỗi hạ tầng và lỗi lập trình | Chỉ ánh xạ lỗi đã biết; chuyển tiếp lỗi còn lại |
| Test controller bằng cách mock toàn bộ repository | Controller biết quá nhiều tầng | Mock input port ở đúng boundary |
| Dùng snapshot duy nhất cho toàn bộ response | Khó thấy field/status quan trọng nào sai | Assertion rõ cho contract quan trọng |
| Unit test rồi bỏ qua route/middleware | Không phát hiện lỗi binding, auth và serialization | Bổ sung HTTP integration test |
| Coi fake authentication là kiểm thử bảo mật hoàn chỉnh | Không xác minh token và trust boundary thật | Test security middleware riêng |
| Lặp business policy trong controller | Adapter khác có thể bỏ qua chính sách | Chuyển quyết định vào use case/domain |
| Để controller gọi thẳng SDK/database | Vi phạm ranh giới và khó test độc lập | Gọi input port, use case điều phối output ports |

### 13.1. Một test bị khóa vào implementation trông như thế nào?

Ví dụ, test thất bại khi đổi tên hàm `mapResultToHttp` thành `present` dù response không thay đổi là test quá phụ thuộc implementation. Tương tự, test kiểm tra controller gọi chính xác một helper nội bộ trước một helper khác thường không bảo vệ hợp đồng mà caller nhìn thấy.

Ngược lại, test xác minh request không xác thực không gọi input port là hợp lý: đó là một cam kết boundary có ý nghĩa bảo mật và có thể quan sát.

## 14. Quy trình xây dựng test controller

**Bước 1 — Đọc hợp đồng input port.** Xác định command, kết quả nghiệp vụ và lỗi application mà controller có thể nhận.

**Bước 2 — Đọc hợp đồng giao thức.** Xác định route, method, authentication, định dạng parameter/body và response status/header/body.

**Bước 3 — Tạo fake input port tối thiểu.** Fake cần ghi nhận command, cho phép cấu hình result và lỗi đã biết.

**Bước 4 — Viết test input boundary.** Kiểm tra danh tính, route/body, dữ liệu sai và việc không gọi use case khi request không hợp lệ.

**Bước 5 — Viết test output mapping.** Mỗi result quan trọng của application phải được ánh xạ thành response đúng.

**Bước 6 — Viết test lỗi.** Phân biệt dependency unavailable, lỗi validation, kết quả từ chối nghiệp vụ và lỗi không dự kiến.

**Bước 7 — Rà soát mức độ quan sát.** Chỉ assert hành vi mà caller hoặc application có thể nhìn thấy; bỏ assertion về private implementation không có ý nghĩa.

**Bước 8 — Bổ sung integration test ở ranh giới framework.** Xác minh route registration, middleware, serialization và authentication thật khi các cam kết này quan trọng.

**Bước 9 — Giữ domain và persistence ở test riêng.** Test use case bằng fake output ports; test database transaction và external adapter trong môi trường tích hợp thích hợp.

## 15. Bài tập: kiểm thử controller yêu cầu cấp chứng chỉ

Một API cho phép học viên yêu cầu cấp chứng chỉ sau khi hoàn thành khóa học. Input port trả:

- `ACCEPTED_FOR_PROCESSING` cùng `requestId` khi đã ghi nhận yêu cầu.
- `ALREADY_ISSUED` cùng `certificateId` nếu chứng chỉ đã được phát hành.
- `NOT_ELIGIBLE` nếu học viên chưa đạt yêu cầu.
- `COURSE_NOT_FOUND` nếu khóa không tồn tại.

Controller cần:

- Lấy `learnerId` từ principal đã xác thực.
- Nhận `courseId` từ route.
- Trả 202 khi yêu cầu được ghi nhận để xử lý bất đồng bộ.
- Trả 200 khi chứng chỉ đã có.
- Trả kết quả phù hợp khi học viên chưa đủ điều kiện hoặc khóa không tồn tại.
- Không trả 201 “đã cấp chứng chỉ” khi worker mới chỉ nhận yêu cầu tạo PDF.

### 15.1. Nhiệm vụ

1. Viết kiểu request/response của controller và input port.
2. Tạo fake input port có thể cấu hình bốn kết quả.
3. Viết test kiểm tra command lấy đúng learner ID từ principal.
4. Viết test `ACCEPTED_FOR_PROCESSING` trả 202 và có request ID.
5. Viết test `ALREADY_ISSUED` trả 200 với certificate ID.
6. Viết test không xác thực trả 401 và không gọi use case.
7. Viết một integration test xác minh route, authentication middleware và JSON serialization.

### 15.2. Gợi ý mapping

| Kết quả use case | HTTP response có thể chọn |
| --- | --- |
| `ACCEPTED_FOR_PROCESSING` | 202 Accepted, trả `requestId` |
| `ALREADY_ISSUED` | 200 OK, trả `certificateId` |
| `NOT_ELIGIBLE` | 409 Conflict hoặc 422 Unprocessable Content theo API contract |
| `COURSE_NOT_FOUND` | 404 Not Found |

Test phải chứng minh controller không nhầm “đã nhận yêu cầu” với “đã phát hành chứng chỉ”. Việc dựng PDF, lưu object storage và phát event thuộc workflow/use case khác; controller chỉ trình bày kết quả đã được input port trả về.

## 16. Checklist review test controller

- **Đúng boundary:** Test gọi controller trực tiếp qua API adapter của nó, không khởi động hạ tầng không cần thiết?
- **Input contract:** Có xác minh route/body/query được ánh xạ thành command đúng?
- **Danh tính:** Có lấy user ID từ principal đáng tin và chặn request không xác thực?
- **Guard:** Request không hợp lệ có bị chặn trước khi gọi use case?
- **Output contract:** Status, headers và body có được assert tường minh?
- **Kết quả nghiệp vụ:** Các variant quan trọng của input port có mapping rõ?
- **Lỗi:** Dependency error và lỗi bất ngờ có được phân biệt?
- **Không phụ thuộc implementation:** Có tránh kiểm tra private helper, tên biến và thứ tự nội bộ không có ý nghĩa?
- **Fake đúng vai:** Test controller dùng fake input port, không mock sâu SQL repository?
- **Framework integration:** Route, middleware và serialization có test ở cấp phù hợp?
- **Security:** Unit test principal không bị nhầm với bằng chứng token/middleware thật đã an toàn?
- **Bảo trì:** Khi refactor nội bộ nhưng contract không đổi, test có còn ổn định?

## 17. Kết luận

Kiểm thử controller độc lập trong Clean Architecture tập trung vào **hợp đồng input và output quan sát được**. Controller nhận dữ liệu của giao thức, lấy danh tính đã xác thực, chuyển thành command cho input port và ánh xạ kết quả application thành response. Một fake input port đủ để kiểm tra command đã gửi, số lần gọi cần thiết, status, headers, body và cách xử lý lỗi mà không cần database hay SDK.

Các test này không thay thế unit test domain/use case hoặc integration test cho framework, authentication middleware và persistence adapter. Mỗi cấp kiểm thử một cam kết riêng: controller kiểm tra mapping tại boundary; use case kiểm tra điều phối; domain kiểm tra chính sách; adapter/database kiểm tra giao tiếp và tính nhất quán thật.

Hãy review một controller bằng câu hỏi: **“Nếu chỉ nhìn request, command đi vào input port và response trả ra, tôi có thể chứng minh controller chuyển đổi đúng mà không cần biết use case đã triển khai bên trong ra sao hay không?”** Nếu câu trả lời là có, test đang bảo vệ đúng ranh giới mà controller chịu trách nhiệm.
