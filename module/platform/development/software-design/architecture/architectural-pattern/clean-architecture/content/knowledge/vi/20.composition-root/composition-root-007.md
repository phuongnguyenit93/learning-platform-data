# Chọn adapter theo môi trường và thay bằng fake trong kiểm thử

## 1. Vấn đề: chính sách nghiệp vụ không nên biết mình đang chạy ở đâu

Một nền tảng học tập có Use Case **xem thông tin đăng ký khóa học**. Use Case cần đọc Enrollment từ nơi lưu trữ và hỏi một hệ thống quản lý học viên xem tài khoản hiện còn hoạt động không. Trong production, dữ liệu đến từ PostgreSQL và HTTP Student Directory. Khi chạy unit test, ta muốn dùng dữ liệu giả lập cố định để kiểm tra chính sách mà không mở kết nối mạng.

Nếu Use Case tự quyết định loại adapter bằng biến môi trường, nó sẽ trở nên khó bảo trì:

~~~ts
// SAI: Application phụ thuộc vào hạ tầng và môi trường chạy.
import { PrismaClient } from "@prisma/client";
import { FakeEnrollmentReader } from "../tests/fakes";

class ViewEnrollment {
  async execute(input: unknown) {
    const reader = process.env.NODE_ENV === "test"
      ? new FakeEnrollmentReader([])
      : new PrismaClient();
    // Use Case đã biết Prisma, fake, process.env và cách khởi tạo.
  }
}
~~~

**Composition Root** là nơi lắp các implementation cụ thể và kiểm soát việc chọn chúng theo môi trường. Domain và Application chỉ biết những **port/interface do phần bên trong sở hữu**. Thay PostgreSQL bằng fake trong test là thay **thành phần ở ranh giới bên ngoài**, không phải viết một nhánh if trong thuật toán Use Case.

Nguyên tắc chính:

> Môi trường quyết định **adapter nào được lắp vào**; Use Case quyết định **chính sách nào được thực thi**. Hai quyết định này không nên trộn lẫn.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích Composition Root, Dependency Injection và Dependency Inversion trong Clean Architecture.
2. Thiết kế port phía Application độc lập với Prisma, HTTP client và các fake kiểm thử.
3. Lắp adapter khác nhau cho **development, test, staging và production** mà không sửa Domain/Use Case.
4. Tạo fake có thể điều khiển dữ liệu, lỗi và thứ tự lời gọi trong unit test.
5. Phân biệt fake, stub, spy, mock, in-memory adapter và real integration adapter.
6. Chặn cấu hình nguy hiểm như dùng fake trả dữ liệu giả trong production.
7. Quản lý scope, lifecycle, connection và cleanup ở đúng nơi lắp ghép.
8. Kiểm thử cả quy trình wiring và contract giữa port với implementation.

## 2. Các lớp và trách nhiệm khi chọn adapter

| Thành phần | Sở hữu điều gì? | Ví dụ | Không nên chứa |
| --- | --- | --- | --- |
| **Domain** | Bất biến và chính sách nghiệp vụ | Quy tắc chỉ học viên ACTIVE được xem thông tin đăng ký theo yêu cầu giả định | HTTP, Prisma, test fake, process.env |
| **Application** | Use Case, input/output model và outbound ports | ViewEnrollment, EnrollmentReader, LearnerDirectory | URL, database credentials, DI container |
| **Infrastructure Adapter** | Cách đáp ứng port bằng kỹ thuật cụ thể | PrismaEnrollmentReader, HttpLearnerDirectory | Quyết định quyền truy cập thay Use Case |
| **Test Adapter** | Implementation có thể điều khiển trong test | FakeEnrollmentReader, FakeLearnerDirectory | Dữ liệu sản xuất, kết nối internet bắt buộc |
| **Composition Root** | Tạo object, lắp graph, chọn adapter, mở/đóng tài nguyên | buildProductionApp, createTestComposition | Bất biến nghiệp vụ mới |
| **Inbound Adapter** | Chuyển request thành input Use Case | Express Controller, CLI command | Truy vấn ORM trực tiếp |

Composition Root thuộc phía ngoài, thường nằm trong **bootstrap/main**, entrypoint service hoặc lớp cấu hình DI container. Nó có thể import cả Application lẫn implementation cụ thể để lắp ghép. Quyền đó **không lan ngược** vào Use Case.

### 2.1. Dependency Rule trong sơ đồ import

Quy ước **A → B** là **mã nguồn A phụ thuộc vào B**, không phải thứ tự gọi runtime.

~~~mermaid
flowchart TB
  subgraph BOOT["Composition roots / entrypoints — lớp ngoài"]
    PROD["Production Bootstrap"]
    TEST["Test Composition"]
  end
  subgraph INFRA["Adapters — lớp ngoài"]
    PRISMA["PrismaEnrollmentReader"]
    HTTP["HttpLearnerDirectory"]
    FAKEREAD["FakeEnrollmentReader"]
    FAKEDIR["FakeLearnerDirectory"]
  end
  subgraph APP["Application"]
    USE["ViewEnrollment Use Case"]
    READER["EnrollmentReader Port"]
    DIRECTORY["LearnerDirectory Port"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["EnrollmentAccessPolicy"]
  end
  PROD --> PRISMA
  PROD --> HTTP
  PROD --> USE
  TEST --> FAKEREAD
  TEST --> FAKEDIR
  TEST --> USE
  USE --> READER
  USE --> DIRECTORY
  USE --> POLICY
  PRISMA --> READER
  HTTP --> DIRECTORY
  FAKEREAD --> READER
  FAKEDIR --> DIRECTORY
~~~

Luồng thực thi có thể là **Use Case → EnrollmentReader.findVisibleTo → PrismaEnrollmentReader**. Nhưng ở cấp import, PrismaEnrollmentReader import port phía Application. Use Case không import PrismaEnrollmentReader và cũng không import fake. Đó là **Dependency Inversion**.

### 2.2. DI khác với DIP

- **Dependency Injection (DI)**: kỹ thuật đưa dependency vào constructor, factory hoặc tham số hàm.
- **Dependency Inversion Principle (DIP)**: chính sách cấp cao không phụ thuộc implementation cấp thấp; cả hai cùng dựa vào abstraction phù hợp.
- **Composition Root**: nơi quyết định **instance cụ thể nào** được truyền và vòng đời của nó.

Có DI container không tự động đạt DIP. Nếu Use Case nhận thẳng kiểu PrismaClient thông qua constructor injection, nó vẫn phụ thuộc công nghệ.

## 3. Phân biệt môi trường chạy và loại kiểm thử

Các nhóm môi trường không nhất thiết tương ứng một-một với loại adapter. Điều quan trọng là **hợp đồng nào phải thật và rủi ro nào được chấp nhận**.

| Môi trường / bài thử | Database | External service | Mục tiêu |
| --- | --- | --- | --- |
| **Local development** | DB dev thật hoặc fixture adapter chỉ khi bật rõ | Sandbox API hoặc fake rõ ràng | Phát triển nhanh mà không đụng dữ liệu production |
| **Unit test Application** | Fake/In-memory | Fake/Spy | Xác nhận chính sách và orchestration, chạy xác định |
| **Adapter integration test** | DB test thật, cùng engine cần xác minh | Stub HTTP server hoặc sandbox | Xác nhận SQL, mapping, timeout và lỗi giao thức |
| **Service integration / component test** | DB test thật | Stub API có contract | Xác nhận wiring và phối hợp nhiều lớp |
| **Staging** | Hạ tầng staging thực | Sandbox hoặc service staging thật | Kiểm tra triển khai gần production |
| **Production** | Hạ tầng production thực | Service production được phép | Phục vụ dữ liệu thật, có bảo mật/quan sát |

**Không có nghĩa mọi unit test phải chạy toàn hệ thống bằng fake.** Một bài kiểm thử Repository Adapter phải dùng database test thật để chứng minh unique constraint, query scoping và transaction; fake không thể chứng minh các điều này.

### 3.1. Ma trận lựa chọn adapter là chính sách triển khai

Một policy chọn adapter an toàn có thể là:

- **production**: bắt buộc adapter thật; không hỗ trợ fake hoặc file fixture.
- **staging**: adapter thật trỏ đến hệ thống staging/sandbox; không dùng fake âm thầm.
- **development**: mặc định adapter thật trỏ môi trường dev; cho phép fixture **nếu bật rõ** và thông báo trong log/health.
- **test**: không khởi động production bootstrap; test composition tự tạo fake; integration test có factory riêng tới test database.

Đây là policy minh họa, không phải quy tắc duy nhất cho mọi tổ chức. Một số môi trường demo có thể dùng giả lập, nhưng cần **tên mode riêng, giới hạn quyền truy cập và chặn dùng nhầm credential production**.

### 3.2. Môi trường không nên quyết định chính sách nghiệp vụ

~~~ts
// SAI: test và production nhận kết quả nghiệp vụ khác nhau.
if (process.env.NODE_ENV === "test") {
  return { approved: true };
}
return policy.checkEligibility(input);
~~~

Test như vậy không thử policy thật. Đúng hơn, tạo **cùng Use Case và cùng Domain policy**, chỉ thay những nguồn dữ liệu/cổng I/O bằng fake có phản hồi điều khiển được.

## 4. Tình huống xuyên suốt: xem Enrollment của chính học viên

Giả định:

1. Một Enrollment có **enrollmentId**, **tenantId**, **learnerId**, **courseId**, trạng thái PENDING hoặc CONFIRMED.
2. Chỉ học viên đã xác thực và còn **ACTIVE** mới được xem thông tin đăng ký của chính mình.
3. Đăng ký thuộc tenant/learner khác phải được coi như **không tìm thấy trong phạm vi được phép**.
4. Student Directory có thể trả ACTIVE, SUSPENDED, null hoặc lỗi kỹ thuật.
5. Use Case không biết PostgreSQL, HTTP SDK hoặc cách test tạo fake.
6. HTTP API chỉ công bố enrollmentId, courseId và status; không công bố tenantId và learnerId trong response.

Hai nguồn dữ liệu là:

- **EnrollmentReader port**: dữ liệu đăng ký nằm trong database của nền tảng.
- **LearnerDirectory port**: trạng thái học viên đến từ dịch vụ quản lý tài khoản bên ngoài.

Một instance Use Case có thể dùng **Prisma + HTTP** trong production, **Fake + Fake** trong unit test, hoặc **Prisma test database + stub HTTP** trong component test mà không đổi code nghiệp vụ.

## 5. Domain: chính sách thuần, không nhận biến môi trường

~~~ts
// src/domain/enrollment-access-policy.ts
export type LearnerStanding = "ACTIVE" | "SUSPENDED";

export type EnrollmentStatus = "PENDING" | "CONFIRMED";

export type EnrollmentDetails = Readonly<{
  enrollmentId: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  status: EnrollmentStatus;
}>;

export class EnrollmentAccessError extends Error {
  constructor(
    public readonly code: "LEARNER_INACTIVE" | "LEARNER_NOT_FOUND",
  ) {
    super(code);
  }
}

export class EnrollmentAccessPolicy {
  assertLearnerCanView(standing: LearnerStanding | null): void {
    if (standing === null) {
      throw new EnrollmentAccessError("LEARNER_NOT_FOUND");
    }
    if (standing !== "ACTIVE") {
      throw new EnrollmentAccessError("LEARNER_INACTIVE");
    }
  }
}
~~~

Domain policy chỉ nhận **giá trị đã chuẩn hóa**, không gọi HTTP API. Một Gateway Adapter sẽ chuyển raw response từ Student Directory thành LearnerStanding hoặc một lỗi tích hợp có nghĩa. Domain không cần biết đang chạy ở local, CI hay production.

Đây là một ví dụ **tối giản**. Các sản phẩm thực tế có thể cần quyền nhân viên hỗ trợ, học viên chưa xác minh, khóa học bị xóa hoặc chính sách xem dữ liệu lịch sử. Những quy tắc đó phải được phân tích trong Domain/Application, không được thêm riêng vào Fake.

## 6. Application: hai port và một Use Case ổn định

### 6.1. Khai báo port ở phía sử dụng

~~~ts
// src/application/view-enrollment-ports.ts
import type {
  EnrollmentDetails, LearnerStanding,
} from "../domain/enrollment-access-policy";

export type VerifiedActor = Readonly<{
  tenantId: string;
  learnerId: string;
}>;

export interface EnrollmentReader {
  findVisibleTo(input: Readonly<{
    enrollmentId: string;
    actor: VerifiedActor;
  }>): Promise<EnrollmentDetails | null>;
}

export interface LearnerDirectory {
  getStanding(input: VerifiedActor): Promise<LearnerStanding | null>;
}

export class DependencyUnavailable extends Error {
  constructor() {
    super("DEPENDENCY_UNAVAILABLE");
  }
}
~~~

**Interface đặt tại Application** vì Use Case cần hai khả năng đó. Một adapter thật và fake đều phải implement contract. Không đặt interface trong package Prisma/HTTP hoặc thư mục tests rồi để Application import ra ngoài.

### 6.2. Use Case không phụ thuộc lớp hiện thực

~~~ts
// src/application/view-enrollment.ts
import {
  EnrollmentAccessPolicy,
} from "../domain/enrollment-access-policy";
import type {
  EnrollmentReader, LearnerDirectory, VerifiedActor,
} from "./view-enrollment-ports";

export type ViewEnrollmentResult =
  | Readonly<{
      found: true;
      enrollmentId: string;
      courseId: string;
      status: "PENDING" | "CONFIRMED";
    }>
  | Readonly<{ found: false }>;

export class ViewEnrollment {
  constructor(
    private readonly enrollments: EnrollmentReader,
    private readonly learners: LearnerDirectory,
    private readonly policy: EnrollmentAccessPolicy,
  ) {}

  async execute(input: Readonly<{
    actor: VerifiedActor;
    enrollmentId: string;
  }>): Promise<ViewEnrollmentResult> {
    if (
      !input || !input.actor ||
      typeof input.enrollmentId !== "string" ||
      !input.enrollmentId.trim() ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim() ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim()
    ) {
      throw new Error("INVALID_VIEW_ENROLLMENT_INPUT");
    }

    const details = await this.enrollments.findVisibleTo(input);
    if (
      !details ||
      details.enrollmentId !== input.enrollmentId ||
      details.tenantId !== input.actor.tenantId ||
      details.learnerId !== input.actor.learnerId
    ) {
      return { found: false };
    }

    const standing = await this.learners.getStanding(input.actor);
    this.policy.assertLearnerCanView(standing);

    return {
      found: true,
      enrollmentId: details.enrollmentId,
      courseId: details.courseId,
      status: details.status,
    };
  }
}
~~~

**Những chi tiết không có trong Use Case:** tên bảng PostgreSQL, PrismaClient, URL Student Directory, HTTP status, test fixture, process.env, container.resolve() và cách đóng connection.

**Dữ liệu của actor phải đáng tin:** verified actor cần được tạo bởi inbound authentication boundary đã kiểm tra token/session. Chỉ vì TypeScript định nghĩa VerifiedActor không có nghĩa đối tượng từ request body đã được xác thực. Check learnerId/tenantId trong Use Case giúp phòng vệ nếu adapter trả sai scope.

### 6.3. Vì sao không cho Use Case nhận một object có mọi dịch vụ?

~~~ts
// Không khuyến khích: Service Locator khiến dependency bị che khuất.
class ViewEnrollment {
  constructor(private readonly services: ServiceContainer) {}

  async execute(input: unknown) {
    const db = this.services.resolve("prisma");
    const directory = this.services.resolve("studentDirectory");
  }
}
~~~

Khi dùng Service Locator trong Application, constructor không cho thấy Use Case thực sự cần gì; nó cũng làm lớp trong biết container hoặc tên resource kỹ thuật. **Constructor Injection** với EnrollmentReader và LearnerDirectory khiến dependency explicit và dễ thử bằng fake.

## 7. Cài đặt adapter thật ở lớp Infrastructure

### 7.1. PrismaEnrollmentReader

Giả định Prisma schema có model enrollment với id, tenantId, learnerId, courseId và status.

~~~ts
// src/adapters/db/prisma-enrollment-reader.ts
import type { PrismaClient } from "@prisma/client";
import type {
  EnrollmentReader,
} from "../../application/view-enrollment-ports";
import type {
  EnrollmentStatus,
} from "../../domain/enrollment-access-policy";

export class PrismaEnrollmentReader implements EnrollmentReader {
  constructor(private readonly db: PrismaClient) {}

  async findVisibleTo(input: {
    enrollmentId: string;
    actor: { tenantId: string; learnerId: string };
  }) {
    const row = await this.db.enrollment.findFirst({
      where: {
        id: input.enrollmentId,
        tenantId: input.actor.tenantId,
        learnerId: input.actor.learnerId,
      },
      select: {
        id: true,
        tenantId: true,
        learnerId: true,
        courseId: true,
        status: true,
      },
    });

    if (!row) return null;
    if (row.status !== "PENDING" && row.status !== "CONFIRMED") {
      throw new Error("UNSUPPORTED_ENROLLMENT_STATUS");
    }

    const status: EnrollmentStatus = row.status;
    return {
      enrollmentId: row.id,
      tenantId: row.tenantId,
      learnerId: row.learnerId,
      courseId: row.courseId,
      status,
    };
  }
}
~~~

Adapter dùng Prisma và database schema, nhưng **Application không biết Prisma**. Truy vấn kiểm tra quyền theo tenantId và learnerId, đồng thời projection chỉ tải cột cần thiết. Không trả trực tiếp ORM row để tránh rò rỉ cột kỹ thuật.

### 7.2. HttpLearnerDirectory

Một Gateway ngoài có thể dùng fetch và Zod để kiểm tra response runtime:

~~~ts
// src/adapters/http-client/http-learner-directory.ts
import { z } from "zod";
import {
  DependencyUnavailable,
} from "../../application/view-enrollment-ports";
import type {
  LearnerDirectory, VerifiedActor,
} from "../../application/view-enrollment-ports";

const StandingSchema = z.object({
  standing: z.enum(["ACTIVE", "SUSPENDED"]),
}).strict();

export class HttpLearnerDirectory implements LearnerDirectory {
  constructor(
    private readonly baseUrl: URL,
    private readonly serviceToken: string,
    private readonly transport: typeof fetch = fetch,
  ) {}

  async getStanding(actor: VerifiedActor) {
    const url = new URL(
      "learners/" + encodeURIComponent(actor.learnerId) + "/standing",
      this.baseUrl,
    );

    try {
      const response = await this.transport(url, {
        headers: {
          Authorization: "Bearer " + this.serviceToken,
          "X-Tenant-Id": actor.tenantId,
        },
        signal: AbortSignal.timeout(2000),
      });

      // Chỉ hợp lệ nếu upstream định nghĩa 404 là không tìm thấy.
      if (response.status === 404) return null;
      if (!response.ok) throw new DependencyUnavailable();

      const data: unknown = await response.json();
      const parsed = StandingSchema.safeParse(data);
      if (!parsed.success) throw new DependencyUnavailable();
      return parsed.data.standing;
    } catch (error) {
      if (error instanceof DependencyUnavailable) throw error;
      throw new DependencyUnavailable();
    }
  }
}
~~~

**Các giả định cần xác minh khi triển khai:** fetch/AbortSignal.timeout được runtime hỗ trợ; upstream thực sự kiểm tra token và tenant scoping; endpoint diễn giải 404 theo contract; URL được lấy từ cấu hình được kiểm tra, không nhận host tùy ý từ client; không log bearer token hoặc response chứa dữ liệu riêng tư.

Đây là **implementation thật**, nhưng không phải là nơi quyết định một học viên SUSPENDED được xem gì. Nó chỉ trả LearnerStanding để Domain policy áp dụng.

## 8. Lắp các dependency mà không chọn adapter trong Use Case

### 8.1. Một factory thuần để nối application graph

~~~ts
// src/bootstrap/compose-view-enrollment.ts
import { EnrollmentAccessPolicy } from
  "../domain/enrollment-access-policy";
import { ViewEnrollment } from "../application/view-enrollment";
import type {
  EnrollmentReader, LearnerDirectory,
} from "../application/view-enrollment-ports";

export type ViewEnrollmentDependencies = Readonly<{
  enrollments: EnrollmentReader;
  learners: LearnerDirectory;
}>;

export function composeViewEnrollment(
  dependencies: ViewEnrollmentDependencies,
): ViewEnrollment {
  return new ViewEnrollment(
    dependencies.enrollments,
    dependencies.learners,
    new EnrollmentAccessPolicy(),
  );
}
~~~

Factory này không cần biết adapter nào được truyền vào. Nó lắp phần Application từ các port. **Composition Root cấp cao** mới quyết định các instance thật hoặc fake.

### 8.2. Luồng chọn implementation theo môi trường

~~~mermaid
flowchart TD
  A["Đọc và xác thực runtime config"] --> B{"Environment?"}
  B -->|"production / staging"| C["Prisma + HTTP Directory thật"]
  B -->|"development"| D{"Bật fixture rõ ràng?"}
  D -->|"Không"| C2["Prisma Dev + Sandbox Directory"]
  D -->|"Có"| E["Fake Development Adapter"]
  B -->|"test"| F["Dedicated Test Composition"]
  C --> G["composeViewEnrollment"]
  C2 --> G
  E --> G
  F --> G
  G --> H["Controller / CLI / Use Case"]
~~~

**Không nên** chọn adapter bằng một if expression rải khắp controller, repository và domain service. Một nơi lựa chọn rõ ràng giúp audit cấu hình, xác định môi trường nào đang dùng fake và ngăn một production deploy vô tình cấp dữ liệu fixture.

## 9. Cấu hình môi trường: fail closed và không để fake lọt vào production

### 9.1. Tách APP_ENV và ADAPTER_MODE

Ví dụ quy ước:

- **APP_ENV**: development, test, staging, production; không suy đoán khi giá trị thiếu hoặc sai.
- **ADAPTER_MODE**: real hoặc fixtures; chỉ có thể chọn fixtures trong development được cấp phép.
- **DATABASE_URL / DIRECTORY_URL / DIRECTORY_TOKEN**: bắt buộc khi dùng real adapter.

Không nên dùng một flag tên TEST_MODE chung chung được phép ở mọi nơi hoặc tự chọn fake khi không kết nối được database. **Một lỗi kết nối production phải được báo là lỗi**, không phải cơ hội âm thầm chuyển sang dữ liệu giả.

~~~ts
// src/bootstrap/runtime-config.ts
export type AppEnvironment =
  | "development" | "test" | "staging" | "production";
export type AdapterMode = "real" | "fixtures";

export type RuntimeConfig = Readonly<{
  environment: AppEnvironment;
  adapterMode: AdapterMode;
  directoryUrl?: URL;
  directoryToken?: string;
}>;

function parseEnvironment(value: string | undefined): AppEnvironment {
  switch (value) {
    case "development":
    case "test":
    case "staging":
    case "production":
      return value;
    default:
      throw new Error("INVALID_APP_ENV");
  }
}

function parseAdapterMode(value: string | undefined): AdapterMode {
  if (value === undefined || value === "real") return "real";
  if (value === "fixtures") return "fixtures";
  throw new Error("INVALID_ADAPTER_MODE");
}

export function readRuntimeConfig(
  env: Record<string, string | undefined>,
): RuntimeConfig {
  const environment = parseEnvironment(env.APP_ENV);
  const adapterMode = parseAdapterMode(env.ADAPTER_MODE);

  if (
    (environment === "production" || environment === "staging") &&
    adapterMode !== "real"
  ) {
    throw new Error("FAKE_ADAPTER_FORBIDDEN");
  }
  if (environment === "test") {
    throw new Error("USE_DEDICATED_TEST_COMPOSITION");
  }

  if (adapterMode === "fixtures") {
    if (environment !== "development") {
      throw new Error("FAKE_ADAPTER_FORBIDDEN");
    }
    return { environment, adapterMode };
  }

  // Prisma đọc DATABASE_URL qua cấu hình datasource của nó.
  if (!env.DATABASE_URL?.trim()) {
    throw new Error("DATABASE_URL_REQUIRED");
  }
  if (!env.DIRECTORY_TOKEN?.trim()) {
    throw new Error("DIRECTORY_TOKEN_REQUIRED");
  }
  const rawUrl = env.DIRECTORY_URL;
  if (!rawUrl) throw new Error("DIRECTORY_URL_REQUIRED");
  const directoryUrl = new URL(rawUrl);
  if (directoryUrl.protocol !== "https:") {
    throw new Error("DIRECTORY_HTTPS_REQUIRED");
  }

  return {
    environment,
    adapterMode,
    directoryUrl,
    directoryToken: env.DIRECTORY_TOKEN,
  };
}
~~~

**Đây là cấu hình minh họa**, chưa phải bộ kiểm tra bảo mật hoàn chỉnh: hệ thống thật cần whitelist hostname hoặc quy định mạng, TLS, credential policy, secret rotation, timeout và giới hạn pool. Việc DATABASE_URL có giá trị không chứng minh nó trỏ đúng cụm database; quy trình triển khai phải kiểm soát routing/secret namespace và môi trường đích.

### 9.2. Không cho lỗi production kích hoạt fake fallback

~~~ts
// SAI: dữ liệu giả có thể bị phục vụ cho khách hàng thật.
try {
  await prisma.$connect();
} catch {
  return new FakeEnrollmentReader(sampleData);
}
~~~

Trong production, khi không thể kết nối dependency bắt buộc, Composition Root nên **khởi động thất bại hoặc chuyển unready** theo policy. Không được tạo ra kết quả trông hợp lệ bằng fixture; đó là vi phạm tính đúng của dịch vụ và có thể dẫn đến rò rỉ thông tin giả.

### 9.3. Môi trường không nên quyết định chính sách nghiệp vụ

Composition Root được phép dùng APP_ENV để lắp adapter và cấu hình timeout/log. **Nó không được tự sửa dữ kiện nghiệp vụ**, ví dụ tăng số chỗ, tự ACTIVE hóa học viên hoặc nới quyền chỉ vì môi trường là staging. Nếu cần một kịch bản demo có hành vi riêng, hãy đặt nó trong một sản phẩm/demo mode có kiểm soát, không lẫn với business policy của Use Case thật.

## 10. Production Composition Root với implementation thật

### 10.1. Khởi tạo, kết nối và lắp Use Case

~~~ts
// src/bootstrap/live-composition.ts
import { PrismaClient } from "@prisma/client";
import { composeViewEnrollment } from "./compose-view-enrollment";
import { PrismaEnrollmentReader } from
  "../adapters/db/prisma-enrollment-reader";
import { HttpLearnerDirectory } from
  "../adapters/http-client/http-learner-directory";
import type { RuntimeConfig } from "./runtime-config";

export async function createLiveComposition(config: RuntimeConfig) {
  if (config.adapterMode !== "real") {
    throw new Error("LIVE_COMPOSITION_REQUIRES_REAL_ADAPTERS");
  }
  if (!config.directoryUrl || !config.directoryToken) {
    throw new Error("LIVE_DIRECTORY_CONFIG_MISSING");
  }

  // Ví dụ: Prisma datasource trong schema lấy URL từ DATABASE_URL.
  const db = new PrismaClient();

  try {
    await db.$connect();
    const enrollments = new PrismaEnrollmentReader(db);
    const learners = new HttpLearnerDirectory(
      config.directoryUrl,
      config.directoryToken,
    );
    const useCase = composeViewEnrollment({ enrollments, learners });

    return {
      useCase,
      // Composition Root sở hữu Prisma Client và đóng nó.
      close: async () => { await db.$disconnect(); },
    };
  } catch (error) {
    try {
      await db.$disconnect();
    } catch (cleanupError) {
      throw new AggregateError(
        [error, cleanupError],
        "LIVE_COMPOSITION_START_FAILED",
      );
    }
    throw error;
  }
}
~~~

**PrismaClient được tạo một lần cho application instance**, không tạo trong mỗi request. Repository adapter chỉ mượn client đã được inject, không tự disconnect sau mỗi lần đọc. Nếu một HTTP client/agent riêng có lifecycle, nó cũng cần được đóng bởi owner ở Composition Root.

### 10.2. Entry point production và staging

~~~ts
// src/bootstrap/live-entrypoint.ts — rút gọn
import { readRuntimeConfig } from "./runtime-config";
import { createLiveComposition } from "./live-composition";

export async function startLiveApp() {
  const config = readRuntimeConfig(process.env);
  if (config.adapterMode !== "real") {
    throw new Error("LIVE_ENTRYPOINT_REQUIRES_REAL_ADAPTERS");
  }

  const composition = await createLiveComposition(config);
  try {
    // Dựng HTTP adapter với composition.useCase.
    // registerRoutesAndStartServer là hàm ở framework layer.
    const server = await registerRoutesAndStartServer(
      composition.useCase,
    );
    return {
      // Dừng nhận request và drain trước khi đóng database.
      stop: async () => {
        try {
          await server.closeGracefully();
        } finally {
          // Vẫn cleanup database khi HTTP shutdown ném lỗi.
          await composition.close();
        }
      },
    };
  } catch (error) {
    await composition.close();
    throw error;
  }
}
~~~

Hàm **registerRoutesAndStartServer** là chỗ trống minh họa cho inbound adapter. Trong triển khai thật, shutdown cần idempotent, xử lý SIGTERM, readiness và timeout; nếu server.closeGracefully lỗi, vẫn phải có đường cleanup cho connection. Phần này thuộc host, không phải Use Case.

**Giới hạn quan trọng:** staging và production cùng đi qua **real composition**, nhưng trỏ đến **các tài nguyên tách biệt**. Không cho test database hoặc sandbox credentials được cấu hình thành endpoint production chỉ vì cả hai đều dùng real adapter.

### 10.3. Một nơi lựa chọn, không rải nhánh if/else

Tách entrypoint là cách dễ audit:

~~~text
src/bootstrap/
  live-entrypoint.ts         -> gọi createLiveComposition
  dev-fixtures-entrypoint.ts -> có kiểm tra development + fixtures
tests/support/
  create-test-composition.ts -> fake riêng từng test
  create-db-test-runtime.ts  -> DB test thật + stub HTTP
~~~

Tất cả cuối cùng đưa cùng loại **ViewEnrollment** vào inbound adapter. Không có nhánh điều kiện môi trường nằm trong Domain hoặc Application.

## 11. Fake adapters cho test: deterministic nhưng vẫn theo contract

**Fake** là implementation có thể chạy của một port, thường dùng dữ liệu trong bộ nhớ. Nó khác một **mock có sẵn kỳ vọng**: fake có trạng thái và hành vi đơn giản để test dùng như một phiên bản thu nhỏ của cổng thật. Một fake tốt giúp điều khiển dữ liệu mà không mô phỏng chi tiết Prisma/HTTP.

### 11.1. FakeEnrollmentReader

~~~ts
// tests/support/fake-enrollment-reader.ts
import type {
  EnrollmentReader, VerifiedActor,
} from "../../src/application/view-enrollment-ports";
import type {
  EnrollmentDetails,
} from "../../src/domain/enrollment-access-policy";

export class FakeEnrollmentReader implements EnrollmentReader {
  readonly calls: Array<{
    enrollmentId: string;
    actor: VerifiedActor;
  }> = [];

  private readonly records = new Map<string, EnrollmentDetails>();
  errorToThrow: Error | null = null;

  constructor(records: readonly EnrollmentDetails[] = []) {
    for (const record of records) {
      this.records.set(record.enrollmentId, { ...record });
    }
  }

  async findVisibleTo(input: {
    enrollmentId: string;
    actor: VerifiedActor;
  }): Promise<EnrollmentDetails | null> {
    this.calls.push({
      enrollmentId: input.enrollmentId,
      actor: { ...input.actor },
    });

    if (this.errorToThrow) throw this.errorToThrow;
    const record = this.records.get(input.enrollmentId);
    if (!record) return null;

    // Giữ đúng tenant scoping và learner ownership của contract.
    if (
      record.tenantId !== input.actor.tenantId ||
      record.learnerId !== input.actor.learnerId
    ) return null;
    return { ...record };
  }
}
~~~

**Tại sao fake kiểm tra tenant/learner?** Nếu fake luôn trả record chỉ theo enrollmentId, Use Case test có thể pass trong khi contract “đọc trong phạm vi được phép” bị hiểu sai. Fake nên mô phỏng **ngữ nghĩa port**, không mô phỏng bảng SQL.

**Tại sao trả bản sao?** Tránh test vô tình thay đổi fixture qua tham chiếu rồi làm kết quả request khác phụ thuộc thứ tự thực thi. Fake thật phức tạp hơn có thể cần deep copy cho object lồng nhau; ví dụ này chỉ có các trường primitive.

### 11.2. FakeLearnerDirectory

~~~ts
// tests/support/fake-learner-directory.ts
import type {
  LearnerDirectory, VerifiedActor,
} from "../../src/application/view-enrollment-ports";
import type {
  LearnerStanding,
} from "../../src/domain/enrollment-access-policy";

export class FakeLearnerDirectory implements LearnerDirectory {
  readonly calls: VerifiedActor[] = [];
  errorToThrow: Error | null = null;

  private readonly standings = new Map<string, LearnerStanding>();

  constructor(entries: ReadonlyArray<{
    tenantId: string;
    learnerId: string;
    standing: LearnerStanding;
  }> = []) {
    for (const entry of entries) {
      this.standings.set(
        JSON.stringify([entry.tenantId, entry.learnerId]),
        entry.standing,
      );
    }
  }

  async getStanding(actor: VerifiedActor): Promise<LearnerStanding | null> {
    this.calls.push({ ...actor });
    if (this.errorToThrow) throw this.errorToThrow;
    return this.standings.get(
      JSON.stringify([actor.tenantId, actor.learnerId]),
    ) ?? null;
  }
}
~~~

Fake trả **null cho học viên không có fixture**, SUSPENDED khi fixture nói SUSPENDED, hoặc **ném lỗi kỹ thuật** khi test đặt errorToThrow. Nó không tự trả ACTIVE cho mọi learner; điều đó sẽ che giấu chính sách đủ điều kiện.

### 11.3. Fake là implementation của port, không phải API ngầm

Use Case không được gọi:

~~~ts
// SAI: Use Case phụ thuộc phương thức riêng của fake.
this.enrollments.setTestData(someFixture);
~~~

Nếu một phương thức chỉ phục vụ điều khiển fixture, nó thuộc API **test harness**, không được thêm vào port Application chỉ để làm dễ test.

### 11.4. Không chia sẻ singleton fake giữa các bài test độc lập

Một FakeEnrollmentReader có calls, records và errorToThrow **có trạng thái**. Nếu dùng singleton toàn bộ test suite, các test có thể ảnh hưởng nhau:

- Test B thấy lời gọi của test A.
- Test B nhận exception được test A gắn mà chưa reset.
- Test chạy song song ghi/chỉnh fixture của nhau.

Ưu tiên tạo **một composition mới cho từng test**, hoặc dùng fixture lifecycle rõ ràng và không chia sẻ mutable state giữa test chạy song song.

## 12. Dedicated Test Composition không đọc process.env

Thay vì gọi production bootstrap rồi sửa NODE_ENV để đánh lừa nó, test gọi factory riêng nhận dữ liệu cụ thể:

~~~ts
// tests/support/create-test-composition.ts
import { composeViewEnrollment } from
  "../../src/bootstrap/compose-view-enrollment";
import type {
  EnrollmentDetails, LearnerStanding,
} from "../../src/domain/enrollment-access-policy";
import { FakeEnrollmentReader } from "./fake-enrollment-reader";
import { FakeLearnerDirectory } from "./fake-learner-directory";

export type TestFixture = Readonly<{
  enrollments?: readonly EnrollmentDetails[];
  learners?: ReadonlyArray<{
    tenantId: string;
    learnerId: string;
    standing: LearnerStanding;
  }>;
}>;

export function createTestComposition(fixture: TestFixture = {}) {
  const enrollments = new FakeEnrollmentReader(
    fixture.enrollments ?? [],
  );
  const learners = new FakeLearnerDirectory(
    fixture.learners ?? [],
  );
  const useCase = composeViewEnrollment({ enrollments, learners });

  return { useCase, enrollments, learners };
}
~~~

Đây là **một Composition Root dành riêng cho test**. Nó tạo đúng Domain Policy và Use Case như production, chỉ thay adapter của port. Không cần gọi PrismaClient, kết nối mạng hoặc thư viện DI container để test một thuật toán nghiệp vụ.

**Không nên** thêm tham số nullable cho mọi dependency của Use Case để dễ test:

~~~ts
// SAI: fallback giả trong constructor.
constructor(reader?: EnrollmentReader) {
  this.reader = reader ?? new FakeEnrollmentReader([]);
}
~~~

Khi thiếu dependency bắt buộc, Composition Root phải báo lỗi cấu hình; không âm thầm tạo fake khiến production “chạy được” bằng dữ liệu rỗng.

## 13. Development fixtures: tùy chọn có kiểm soát

Một đội phát triển có thể muốn chạy UI offline mà không cần cơ sở dữ liệu hoặc Student Directory. Điều này hợp lý nếu **chỉ cho phép trong development**, hiển thị rõ chế độ fixture và bảo đảm không dùng secrets/endpoint production.

### 13.1. Entry point fixtures tách biệt

~~~ts
// src/bootstrap/dev-fixtures-entrypoint.ts — minh họa
import { readRuntimeConfig } from "./runtime-config";
import { composeViewEnrollment } from "./compose-view-enrollment";
import { DevFixtureEnrollmentReader } from
  "../dev-fixtures/dev-enrollment-reader";
import { DevFixtureLearnerDirectory } from
  "../dev-fixtures/dev-learner-directory";

export async function startDevFixtures() {
  const config = readRuntimeConfig(process.env);
  if (
    config.environment !== "development" ||
    config.adapterMode !== "fixtures"
  ) {
    throw new Error("DEV_FIXTURES_MODE_NOT_ALLOWED");
  }

  const useCase = composeViewEnrollment({
    enrollments: new DevFixtureEnrollmentReader(),
    learners: new DevFixtureLearnerDirectory(),
  });
  // Start HTTP app với nhãn vận hành rõ: ADAPTER_MODE=fixtures.
  return startFixtureHttpApp(useCase);
}
~~~

Các class DevFixtureEnrollmentReader và DevFixtureLearnerDirectory là adapter riêng phục vụ phát triển, có thể dùng chung ý tưởng với fake test nhưng không nên tùy tiện import từ test runner; startFixtureHttpApp là hàm giả định ở HTTP adapter.

**Guard ở runtime chưa đủ nếu build/deploy sai entrypoint.** Cần thêm kiểm soát ở pipeline để production artifact không đóng gói/khởi chạy entrypoint fixture; cấu hình production không được cấp quyền truy cập hoặc dữ liệu thật cho fixture mode.

### 13.2. Những điều cần công bố khi chạy fixture

- Log khởi động có mã rõ: **ADAPTER_MODE=fixtures** (không lộ secrets).
- Health/diagnostics nội bộ có thể chỉ ra chế độ demo; không đưa nhãn này vào public API nếu không cần.
- Dữ liệu fixture không được đồng bộ lên dữ liệu thật.
- Không gọi payment/email/notification production từ fixture.
- Tránh dùng dữ liệu cá nhân thật trong fixture.
- Khi chuyển về live mode, phải khởi động lại/lắp lại graph theo quy trình, không âm thầm thay instance bên trong Use Case đang chạy.

Nếu fixture mode chỉ dành cho nội bộ, nên chặn đường truy cập từ môi trường public và giới hạn network/credentials theo nguyên tắc **least privilege**.

## 14. Bảo vệ bản chất của test double

Không phải mọi đối tượng thay thế đều là fake. Cần dùng đúng loại tùy mục tiêu.

| Loại | Cơ chế | Khi nên dùng | Cạm bẫy |
| --- | --- | --- | --- |
| **Stub** | Trả dữ liệu được ấn định | Một nhánh đơn giản, ít trạng thái | Không chứng minh logic storage thực |
| **Fake** | Implementation chạy được, thường in-memory | Test nhiều trường hợp với state/call records | Có thể không mô phỏng transaction/concurrency |
| **Spy** | Ghi lại lời gọi/đối số | Kiểm tra Use Case gửi command đúng | Test dễ quá ràng buộc thứ tự gọi nội bộ |
| **Mock** | Khai báo expectation về tương tác | Xác nhận tương tác bắt buộc với collaborator | Mock quá nhiều chi tiết implementation |
| **Dummy** | Đối tượng chỉ lấp tham số không dùng | Một nhánh không sử dụng dependency | Dùng dummy cho dependency thực sự sẽ che lỗi |
| **Real adapter** | Dùng cơ sở dữ liệu/dịch vụ thực hoặc sandbox | Kiểm tra tích hợp, transaction, schema | Chậm, cần cô lập tài nguyên |

Trong ví dụ, FakeEnrollmentReader đồng thời ghi **calls** nên cũng có khả năng như spy. Tên gọi không phải điều quan trọng nhất; quan trọng là **test cần chứng minh điều gì** và đối tượng thay thế đang mô phỏng ngữ nghĩa nào.

### 14.1. Thay fake bằng một hàm thuần khi không cần state

TypeScript cho phép dùng object literal:

~~~ts
const enrollmentReader: EnrollmentReader = {
  findVisibleTo: async () => ({
    enrollmentId: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    status: "CONFIRMED",
  }),
};
~~~

Đây có thể là một **stub đủ tốt** cho test nhỏ. Không cần luôn tạo một class Fake riêng nếu object literal diễn đạt kịch bản rõ ràng. Nhưng một stub luôn trả dữ liệu mà không kiểm tra tenant/learner **không thay thế được** contract test về repository scoping.

### 14.2. Không dùng fake để chứng minh unique constraint hoặc ACID

Một Map trong bộ nhớ có thể bảo đảm không trùng ID khi chạy một luồng, nhưng không chứng minh PostgreSQL thực thi:

- UNIQUE (tenantId, learnerId, courseId).
- Transaction rollback khi câu SQL thứ ba thất bại.
- Row locking, isolation và optimistic concurrency trên nhiều process.
- Migration/schema mapping và index.

Những yêu cầu đó phải được kiểm tra với **adapter thật và database test**. Fake có thể bắt chước kết quả ở mức contract, nhưng không được trình bày là bằng chứng của hạ tầng thực.

## 15. Unit test Use Case dùng cùng graph nhưng thay adapter

### 15.1. Kết quả đúng khi học viên ACTIVE

~~~ts
// tests/application/view-enrollment.test.ts
import { describe, it, expect } from "vitest";
import { createTestComposition } from
  "../support/create-test-composition";

const actor = {
  learnerId: "learner-1",
  tenantId: "school-1",
} as const;

const enrollment = {
  enrollmentId: "enr-1",
  courseId: "course-1",
  tenantId: "school-1",
  learnerId: "learner-1",
  status: "CONFIRMED",
} as const;

describe("ViewEnrollment", () => {
  it("đọc đúng scope và trả response không lộ tenant/learner", async () => {
    const { useCase, enrollments, learners } = createTestComposition({
      enrollments: [enrollment],
      learners: [{ ...actor, standing: "ACTIVE" }],
    });

    const response = await useCase.execute({
      actor,
      enrollmentId: "enr-1",
    });

    expect(response).toEqual({
      found: true,
      enrollmentId: "enr-1",
      courseId: "course-1",
      status: "CONFIRMED",
    });
    expect(enrollments.calls).toEqual([{
      actor,
      enrollmentId: "enr-1",
    }]);
    expect(learners.calls).toEqual([actor]);
    expect(response).not.toHaveProperty("tenantId");
    expect(response).not.toHaveProperty("learnerId");
  });
});
~~~

Test này không cần database và cũng không cần Student Directory thật. Nó chạy **chính Use Case thực tế** và kiểm tra response được phép công bố.

### 15.2. Học viên SUSPENDED

~~~ts
it("từ chối học viên bị tạm đình chỉ", async () => {
  const { useCase } = createTestComposition({
    enrollments: [enrollment],
    learners: [{ ...actor, standing: "SUSPENDED" }],
  });

  await expect(useCase.execute({
    actor,
    enrollmentId: "enr-1",
  })).rejects.toThrow("LEARNER_INACTIVE");
});
~~~

Không thay Domain Policy bằng fake. **Dữ liệu** SUSPENDED đến từ fake Directory, còn quyết định từ chối đến từ **EnrollmentAccessPolicy thật**.

### 15.3. Không tìm thấy hoặc khác tenant

~~~ts
it("không lộ đăng ký của tenant khác", async () => {
  const { useCase, learners } = createTestComposition({
    enrollments: [
      { ...enrollment, tenantId: "another-school" },
    ],
    learners: [{ ...actor, standing: "ACTIVE" }],
  });

  expect(await useCase.execute({
    actor,
    enrollmentId: "enr-1",
  })).toEqual({ found: false });

  // Không cần gọi Directory khi không có Enrollment trong phạm vi.
  expect(learners.calls).toHaveLength(0);
});
~~~

Một test quan trọng khác là **fake adapter trả nhầm record ngoài scope**. Khi ấy Use Case vẫn phải tự kiểm tra tenantId và learnerId trước khi công bố, như lớp phòng vệ thứ hai. Test có thể inject một stub cố tình trả sai và xác nhận found=false.

### 15.4. Lỗi hạ tầng không bị fake âm thầm biến thành kết quả hợp lệ

~~~ts
import { DependencyUnavailable } from
  "../../src/application/view-enrollment-ports";

it("bảo toàn lỗi DependencyUnavailable từ Directory", async () => {
  const { useCase, learners } = createTestComposition({
    enrollments: [enrollment],
    learners: [{ ...actor, standing: "ACTIVE" }],
  });
  learners.errorToThrow = new DependencyUnavailable();

  await expect(useCase.execute({
    actor,
    enrollmentId: "enr-1",
  })).rejects.toThrow("DEPENDENCY_UNAVAILABLE");
});
~~~

Application/HTTP error mapper có thể quyết định trả lỗi dịch vụ tạm không khả dụng; test không được mặc định ACTIVE hoặc trả found=false khi dependency thực chất đã lỗi.

## 16. Kiểm thử chính Composition Root và quy tắc chọn adapter

Unit test Use Case chứng minh chính sách, **nhưng chưa chứng minh production đang lắp đúng adapter**. Cần test việc chọn mode và wiring.

### 16.1. Production và staging phải từ chối fixture

~~~ts
// tests/bootstrap/runtime-config.test.ts
import { describe, it, expect } from "vitest";
import { readRuntimeConfig } from
  "../../src/bootstrap/runtime-config";

describe("runtime config selection", () => {
  it.each(["production", "staging"])(
    "từ chối fixture mode trong %s",
    (environment) => {
      expect(() => readRuntimeConfig({
        APP_ENV: environment,
        ADAPTER_MODE: "fixtures",
      })).toThrow("FAKE_ADAPTER_FORBIDDEN");
    },
  );

  it("cho phép fixtures khi development có cấu hình rõ", () => {
    expect(readRuntimeConfig({
      APP_ENV: "development",
      ADAPTER_MODE: "fixtures",
    })).toEqual({
      environment: "development",
      adapterMode: "fixtures",
    });
  });

  it("từ chối APP_ENV không rõ", () => {
    expect(() => readRuntimeConfig({
      APP_ENV: "unknown",
    })).toThrow("INVALID_APP_ENV");
  });

  it("test phải dùng test composition chuyên biệt", () => {
    expect(() => readRuntimeConfig({
      APP_ENV: "test",
    })).toThrow("USE_DEDICATED_TEST_COMPOSITION");
  });
});
~~~

### 16.2. Không tự động rơi về fake khi thiếu database URL

~~~ts
it("không fallback sang fake khi production thiếu DATABASE_URL", () => {
  expect(() => readRuntimeConfig({
    APP_ENV: "production",
    ADAPTER_MODE: "real",
    DIRECTORY_URL: "https://directory.example/api/",
    DIRECTORY_TOKEN: "dummy-for-config-test",
  })).toThrow("DATABASE_URL_REQUIRED");
});
~~~

Một test bổ sung nên xác minh **APP_ENV=production + ADAPTER_MODE không tồn tại** dùng real mode, nhưng nếu secret bắt buộc thiếu thì **không khởi động**. Không viết test phụ thuộc credentials thật; dùng giá trị giả chỉ để kiểm tra parser.

### 16.3. Test integration của live wiring cần tài nguyên test

Để chứng minh Composition Root thật hoạt động, nên có một bài integration test dùng:

- PrismaClient trỏ đến **PostgreSQL test database** đã chạy migration.
- HttpLearnerDirectory trỏ tới **HTTP stub server có kiểm soát**, hoặc sandbox đã được cấp phép.
- Một luồng ViewEnrollment thật qua adapter thực.
- Kiểm tra kết quả, timeout, error mapping và việc đóng Prisma connection khi test kết thúc.

Không trỏ test này tới production endpoints hay cố ép production bootstrap hoạt động với fake. Có thể tạo **component-test composition** nhận URL/credentials test từ test runner nhưng vẫn dùng các adapter thật, đúng nguyên tắc Dependency Rule.

## 17. Scope và vòng đời của dependency cũng do Composition Root quyết định

Không phải mọi dependency có cùng vòng đời. Việc chọn đúng adapter nhưng sai scope vẫn có thể gây bug, đặc biệt khi chạy nhiều request đồng thời.

| Dependency | Scope thường phù hợp | Lý do |
| --- | --- | --- |
| PrismaClient hoặc PostgreSQL Pool | Process/application instance | Tái sử dụng kết nối, hạn chế connection explosion |
| HTTP Gateway client có agent riêng | Process hoặc module scope | Tái sử dụng connection/TLS, quản lý timeout |
| ViewEnrollment Use Case không giữ mutable request state | Process scope hoặc tạo theo request | Có thể chia sẻ nếu thực sự stateless |
| EnrollmentAccessPolicy thuần | Process scope | Không có state theo request |
| HTTP Presenter có field view/currentResult | Request scope | Tránh lẫn dữ liệu giữa hai request |
| Transaction client | Một transaction | Không chia sẻ giữa hai request |
| Verified actor, request ID, trace context | Request scope | Không giữ thông tin người dùng trong singleton |
| Fake adapter có calls/records | Một bài test | Tránh test contamination |
| In-memory fake dùng trong demo local | Tùy scope demo đã công bố | Chỉ là dữ liệu giả; không giả định persistence đa process |

### 17.1. Một lỗi nguy hiểm: singleton chứa người dùng hiện tại

~~~ts
// SAI: request A và B có thể ghi đè state của nhau.
class UnsafeViewEnrollment {
  private currentLearnerId = "";

  setActor(actor: VerifiedActor) {
    this.currentLearnerId = actor.learnerId;
  }
}
~~~

Use Case stateless ở ví dụ nhận actor trong **execute(input)**, không đặt actor vào field. Nếu một framework DI tạo singleton, hai người dùng vẫn có thể gọi cùng instance mà không làm rò state — với điều kiện toàn bộ dependency chia sẻ cũng an toàn đồng thời.

### 17.2. Request-scoped fake không phải mặc định đúng

Trong unit test, một fake riêng mỗi test là hợp lý. Nhưng trong component test, nếu fake đại diện cho **database được chia sẻ giữa các request**, việc tạo fake mới mỗi request sẽ làm dữ liệu biến mất giữa các lệnh. Cần chọn scope theo **ngữ nghĩa hệ thống đang được mô phỏng**. Với test concurrency hoặc persistence, adapter thật và database test có thể cần thiết hơn.

### 17.3. Composition Root quản lý start/stop

~~~ts
// Pseudocode host với nhiều resource:
const db = await openDatabasePool();
const broker = await openBroker();

try {
  const ports = buildRealPorts({ db, broker });
  const application = composeViewEnrollment(ports);
  const server = await startHttpServer(application);

  // Khi stop: ngừng nhận yêu cầu trước khi đóng dependency.
  await waitForShutdownSignal();
  await server.closeGracefully();
} finally {
  // Cần thực thi cleanup của cả broker và DB kể cả khi
  // một close() ném lỗi; dùng registry/aggregate cleanup phù hợp.
  await closeAllInReverseOrder([broker, db]);
}
~~~

Đây là pseudocode về **quyền sở hữu và thứ tự**. Một triển khai thực tế phải hỗ trợ partial startup, shutdown idempotent, worker drain và deadline. Nếu startHttpServer thất bại, các connection đã mở trước đó vẫn phải được đóng.

### 17.4. Constructor không nên tự mở toàn bộ kết nối

Một adapter constructor vừa mở socket vừa đăng ký timer có thể làm Composition Root khó bắt lỗi và cleanup khi khởi tạo mới một phần. Có thể thiết kế resource có open()/close() hoặc dùng factory bất đồng bộ với cleanup rõ ràng. Tương tự, không gọi connect() trong mỗi phương thức repository rồi bỏ qua giải phóng.

## 18. Contract tests giúp fake không lệch xa adapter thật

Fake có thể khiến unit test chạy rất nhanh, nhưng vẫn cần xác nhận fake và real adapter hiểu **cùng một contract**.

### 18.1. Một hợp đồng đọc Enrollment có ý nghĩa

EnrollmentReader phải đảm bảo:

1. Trả Enrollment đúng khi ID, tenant và learner khớp.
2. Trả null khi ID không tồn tại.
3. Trả null khi tenant khác.
4. Trả null khi learner khác dù enrollmentId đúng.
5. Không trả raw ORM row hoặc secret.
6. Nếu backend không khả dụng, báo lỗi kỹ thuật; không trả một Enrollment giả.

Với real adapter, contract test phải **seed dữ liệu thực** và đọc bằng Prisma. Với fake, test dùng dữ liệu constructor. **Kỳ vọng chung là giống nhau, cách chuẩn bị/cleanup khác nhau**.

### 18.2. Viết bộ assertion dùng lại

~~~ts
// tests/contracts/enrollment-reader-contract.ts
import { expect } from "vitest";
import type {
  EnrollmentReader,
} from "../../src/application/view-enrollment-ports";

export async function verifyEnrollmentReaderContract(
  reader: EnrollmentReader,
  id: string,
  learnerId: string,
  tenantId: string,
  missingId: string,
) {
  const actor = { learnerId, tenantId };

  const found = await reader.findVisibleTo({
    enrollmentId: id,
    actor,
  });
  expect(found).not.toBeNull();
  expect(found?.tenantId).toBe(tenantId);
  expect(found?.learnerId).toBe(learnerId);

  expect(await reader.findVisibleTo({
    enrollmentId: id,
    actor: { ...actor, tenantId: "another-tenant" },
  })).toBeNull();

  expect(await reader.findVisibleTo({
    enrollmentId: id,
    actor: { ...actor, learnerId: "another-learner" },
  })).toBeNull();

  expect(await reader.findVisibleTo({
    enrollmentId: missingId,
    actor,
  })).toBeNull();
}
~~~

Khi áp dụng với cơ sở dữ liệu dùng UUID, tham số **missingId phải là UUID hợp lệ nhưng không tồn tại**, được fixture tạo trước bài test. Một fake in-memory có thể chấp nhận bất kỳ chuỗi ID nào, trong khi PostgreSQL UUID có yêu cầu định dạng; vì vậy test phải dùng dữ liệu đầu vào hợp lệ theo contract của cả hai adapter. Không được kết luận fake tương thích với real adapter chỉ dựa trên TypeScript structural typing.

### 18.3. Một khác biệt thường bị bỏ qua: lỗi và timeout

Contract của LearnerDirectory:

| Tình huống | Fake nên mô phỏng | HTTP adapter phải kiểm chứng |
| --- | --- | --- |
| ACTIVE hợp lệ | Trả ACTIVE | 200 + JSON hợp lệ → ACTIVE |
| SUSPENDED hợp lệ | Trả SUSPENDED | 200 + JSON hợp lệ → SUSPENDED |
| Không có học viên theo contract | Trả null | Mã 404 đúng ngữ nghĩa → null |
| Upstream timeout | Ném DependencyUnavailable | Timeout → DependencyUnavailable |
| HTTP 503 hoặc JSON lạ | Ném DependencyUnavailable | Error mapping và schema validation đúng |
| Tenant không được cấp quyền | Không trả dữ liệu ngoài phạm vi | Upstream xác minh token và tenant scoping thật |

**Không dùng fake để xác nhận TLS, DNS, mạng, retry hoặc tính đúng của upstream authorization**. Những điều đó nằm ở integration/security tests của hạ tầng.

## 19. Kiểm thử wiring của Inbound Adapter

Use Case có thể dùng chung cho nhiều giao diện mà không biết Express, CLI hay GraphQL.

~~~mermaid
flowchart LR
  WEB["Express Controller"] --> USE["ViewEnrollment"]
  CLI["CLI Adapter"] --> USE
  USE --> EPORT["EnrollmentReader Port"]
  USE --> LPORT["LearnerDirectory Port"]
  EREAL["Prisma Reader"] --> EPORT
  LREAL["HTTP Directory"] --> LPORT
  EFAKE["Fake Reader"] --> EPORT
  LFAKE["Fake Directory"] --> LPORT
~~~

Một **component test** cho HTTP adapter có thể dùng Express thật và Use Case thật, nhưng inject fake Reader/Directory:

~~~ts
// tests/http/view-enrollment-http.test.ts — minh họa
import express from "express";
import request from "supertest";
import { it, expect } from "vitest";
import { createTestComposition } from
  "../support/create-test-composition";

it("HTTP adapter chuyển verified actor vào cùng Use Case", async () => {
  const { useCase } = createTestComposition({
    enrollments: [{
      enrollmentId: "enr-1",
      courseId: "course-1",
      tenantId: "school-1",
      learnerId: "learner-1",
      status: "CONFIRMED",
    }],
    learners: [{
      tenantId: "school-1",
      learnerId: "learner-1",
      standing: "ACTIVE",
    }],
  });

  const app = express();
  app.use((_req, res, next) => {
    // Test-only authentication stub; không dùng ở production.
    res.locals.verifiedActor = {
      tenantId: "school-1",
      learnerId: "learner-1",
    };
    next();
  });

  app.get("/enrollments/:id", async (req, res, next) => {
    try {
      const output = await useCase.execute({
        actor: res.locals.verifiedActor,
        enrollmentId: req.params.id,
      });
      res.status(output.found ? 200 : 404).json(output);
    } catch (error) {
      next(error);
    }
  });

  const response = await request(app).get("/enrollments/enr-1");
  expect(response.status).toBe(200);
  expect(response.body).toEqual({
    found: true,
    enrollmentId: "enr-1",
    courseId: "course-1",
    status: "CONFIRMED",
  });
});
~~~

Test này xác nhận **wiring HTTP → Use Case → fake ports**. Nó không kiểm chứng token/session thật vì đã dùng test-only authentication stub; cần integration test riêng cho middleware xác thực thực tế. Không để test-only middleware được đăng ký trong production Composition Root.

## 20. Những phản ví dụ khi chọn adapter

| Phản ví dụ | Hậu quả | Cách sửa |
| --- | --- | --- |
| Use Case đọc process.env để chọn Prisma/Fake | Vi phạm Dependency Rule, test nhánh khác production | Chọn trong Composition Root |
| Interface Repository nằm trong package Prisma | Application import lớp ngoài | Đưa interface về Application |
| Production tự fallback sang Fake khi database lỗi | Trả dữ liệu sai mà nhìn giống thật | Fail closed/unready |
| Mọi test đều mock PrismaClient methods | Test gắn với ORM hơn là hợp đồng nghiệp vụ | Fake Application port cho unit test |
| Dùng Fake thay PostgreSQL để “chứng minh transaction” | Không kiểm tra ACID, lock, index | DB integration tests |
| Một singleton fake có state dùng toàn test suite | Test nhiễm dữ liệu/không ổn định | Mỗi test composition riêng |
| Container.resolve("db") trong Domain | Service Locator che giấu dependency | Constructor injection port |
| Production entrypoint import test fixtures không kiểm soát | Nguy cơ build/deploy sai | Tách entrypoint, runtime guard và CI checks |
| Use Case constructor tự tạo PrismaClient | Hướng phụ thuộc sai, khó cleanup | Composition Root sở hữu client |
| Test thay cả Domain Policy bằng fake | Không kiểm tra chính sách thật | Giữ Domain Policy, chỉ fake cổng I/O |
| Fake luôn trả ACTIVE | Che mất nhánh từ chối | Fake có fixture ACTIVE/SUSPENDED/null/lỗi |
| Fake không kiểm tra tenant scoping | Che giấu nguy cơ đọc sai dữ liệu | Fake và real tuân thủ cùng contract |
| Adapter trả raw ORM row vào Controller | Lộ dữ liệu hoặc kiểu ORM | Mapping DTO/boundary data |
| Trộn request actor vào singleton | Race và rò dữ liệu xuyên người dùng | Actor request-scoped, Use Case stateless |

## 21. Quy trình áp dụng từ dự án đang dính framework

Giả sử hiện tại một NestJS service hoặc Express handler trực tiếp tạo PrismaClient, gọi Student Directory và kiểm tra trạng thái học viên.

1. **Ghi rõ Use Case:** mục tiêu, input, output và các nhánh nghiệp vụ cần kiểm tra.
2. **Tách Domain Policy:** quy tắc truy cập/đủ điều kiện ở mô hình thuần.
3. **Định nghĩa outbound ports:** EnrollmentReader và LearnerDirectory tại Application, contract có cả lỗi và scoping.
4. **Chỉnh Use Case:** nhận port bằng constructor, không import Prisma, HTTP SDK, env hoặc fake.
5. **Viết adapter thật:** PrismaReader/HttpDirectory hiện thực port và map dữ liệu tường minh.
6. **Viết fake/stub ở test-support:** fixture có thể điều khiển, test scoping, null và lỗi.
7. **Đặt Composition Root:** live startup chọn adapter thật; test builder chọn fake; local fixture có entrypoint được kiểm soát.
8. **Xác thực cấu hình:** staging/production không được chọn fixtures; credentials và endpoint được kiểm tra.
9. **Quản lý scope và lifecycle:** pool process-scoped, presenter request-scoped, fake test-scoped, startup cleanup và graceful shutdown.
10. **Bổ sung test:** domain/application unit, config selection, adapter integration, contract, component/E2E và architecture import rules.
11. **Thử hoán đổi adapter:** chuyển real → fake trong test mà không sửa ViewEnrollment hoặc Domain Policy.
12. **Quan sát vận hành:** ghi nhận adapter mode an toàn, trạng thái kết nối, tỷ lệ lỗi; không log secrets.

Một bước refactor tốt có thể bắt đầu với **một Use Case** trước, không nhất thiết thay toàn bộ repository cùng lúc. Mục tiêu là thay đổi hướng phụ thuộc, giữ hành vi và làm rõ trách nhiệm.

## 22. Checklist review Composition Root

- [ ] Use Case/Domain không import Prisma, HTTP SDK, test-support, process.env hoặc DI container.
- [ ] Port được định nghĩa ở phía sử dụng, với contract nghiệp vụ rõ ràng.
- [ ] Real adapter và fake adapter cùng đáp ứng chữ ký lẫn ngữ nghĩa port.
- [ ] Mọi dependency bắt buộc đều được inject; không có fake fallback ngầm.
- [ ] Chọn adapter ở bootstrap/entrypoint, không rải nhánh theo môi trường trong Application.
- [ ] APP_ENV/ADAPTER_MODE có giá trị hợp lệ; staging/production từ chối fixtures.
- [ ] Production và staging có database/credentials/endpoint tách biệt.
- [ ] Không phát tán test fixtures hoặc test-only auth middleware sang production.
- [ ] Development fixture mode được bật rõ và có rào an toàn về mạng/quyền.
- [ ] Fake mới được tạo cho mỗi test, không rò state giữa test song song.
- [ ] Test nhánh null, lỗi dependency, tenant và learner scoping.
- [ ] Prisma/HTTP adapter có integration tests trên môi trường kiểm thử phù hợp.
- [ ] Không dùng fake để tuyên bố đã kiểm tra constraint, transaction, TLS hoặc network.
- [ ] Pool/Client do Composition Root sở hữu; transaction/presenter có scope chính xác.
- [ ] Startup lỗi có cleanup; shutdown ngừng nhận việc trước khi đóng resource.
- [ ] Có kiểm tra dependency graph bằng lint/architecture test.
- [ ] Log/metrics chỉ dùng tên adapter/mode đã chuẩn hóa, không lộ secret.

## 23. Bài tập thực hành

Một nền tảng đang có một lớp ViewEnrollmentService import PrismaClient, gọi fetch() và đọc NODE_ENV để tự thay dữ liệu bằng mảng hardcode nếu chạy test. Test hiện tại chỉ kiểm tra response JSON của HTTP handler và luôn dùng học viên ACTIVE.

**Yêu cầu:**

1. Vẽ sơ đồ **hướng import trước/sau** khi đưa lựa chọn adapter về Composition Root; giải thích khác biệt giữa Dependency Injection và Dependency Inversion.
2. Tách EnrollmentReader và LearnerDirectory thành interface phía Application; định nghĩa contract cho trường hợp khác tenant, không tìm thấy, upstream lỗi.
3. Chuyển chính sách học viên ACTIVE/SUSPENDED về Domain Policy; Use Case chỉ sử dụng port.
4. Tạo PrismaEnrollmentReader và HttpLearnerDirectory với mapping dữ liệu, tenant scoping, timeout và runtime validation.
5. Xây FakeEnrollmentReader/FakeLearnerDirectory có khả năng đưa dữ liệu, ném lỗi và ghi lại lời gọi.
6. Viết createTestComposition dùng **Use Case/Policy thật**; test các nhánh ACTIVE, SUSPENDED, null, khác tenant và dependency unavailable.
7. Thiết kế RuntimeConfig cho development/test/staging/production; viết test production/staging không thể chạy fixtures.
8. Tạo một entrypoint dev-fixtures riêng và giải thích cách ngăn build/deploy nhầm lên production.
9. Thêm một component test dùng Express thật nhưng inject fake; chỉ ra điều test này **không** chứng minh về authentication.
10. Thiết kế contract tests cho cùng một port với fake và Prisma adapter; xác định phần nào buộc dùng PostgreSQL test thật.
11. Phân tích scope cho PrismaClient, Use Case stateless, HTTP Presenter có trạng thái, VerifiedActor và fake adapter.
12. Thử chuyển Prisma sang SQL driver khác hoặc Student Directory sang gRPC: nêu file và lớp nào cần thay, và lớp nào không.
13. Đề xuất cách dừng server và đóng database đúng thứ tự nếu SIGTERM đến lúc có request đang chạy.

### 23.1. Tự kiểm tra kết quả

Một lời giải đúng phải thể hiện:

- **Application/Domain không đổi** khi chuyển từ adapter thật sang fake.
- **Cùng policy thật** quyết định nhánh ACTIVE/SUSPENDED ở mọi môi trường.
- Production không thể âm thầm phục vụ fixture khi dependency lỗi.
- Fake giúp test nhanh, nhưng **real adapter integration test** vẫn có chỗ đứng.
- Những dependency có trạng thái theo request/test không bị chia sẻ sai scope.
- Khi đổi ORM hoặc giao thức bên ngoài, thay đổi tập trung ở adapter và Composition Root.

## 24. Tổng kết

**Chọn adapter theo môi trường là trách nhiệm của Composition Root.** Domain và Application chỉ biết những hợp đồng mà nghiệp vụ cần; các adapter thật, fake, stub hoặc sandbox implementation nằm ở lớp ngoài. Composition Root đọc cấu hình, chọn implementation và lắp dependency graph, đồng thời quản lý scope và vòng đời tài nguyên.

Trong kiểm thử, **fake thay cho I/O chứ không thay cho chính sách nghiệp vụ**. Một Test Composition riêng giúp unit test chạy nhanh, ổn định và chủ động tạo tình huống; các integration/contract tests xác nhận implementation thật tuân thủ cùng hợp đồng. Chỉ khi có cả hai nhóm kiểm thử và rào an toàn cho configuration, hệ thống mới vừa **dễ thay đổi theo Dependency Rule**, vừa tránh được nguy cơ dùng nhầm dữ liệu giả, rò rỉ tài nguyên hoặc hiểu sai tính đúng của hạ tầng.
