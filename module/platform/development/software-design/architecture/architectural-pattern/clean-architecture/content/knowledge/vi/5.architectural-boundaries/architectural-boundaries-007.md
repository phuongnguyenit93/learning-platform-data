# Phân biệt ranh giới kiến trúc trong tiến trình với ranh giới mạng và triển khai

## 1. Vấn đề cần phân biệt

**Clean Architecture** tách chính sách nghiệp vụ khỏi giao diện người dùng, cơ sở dữ liệu và framework theo **Dependency Rule**: các phụ thuộc trong mã nguồn hướng vào những thành phần chứa chính sách ổn định hơn. Một **ranh giới kiến trúc** giúp bảo vệ các thành phần này trước thay đổi của những thành phần bên ngoài. Tuy nhiên, một ranh giới như vậy **không nhất thiết là ranh giới mạng** và cũng **không nhất thiết là ranh giới triển khai**.

Chẳng hạn, một ứng dụng có thể gồm controller, use case, entity và database adapter, tất cả chạy trong **cùng một tiến trình**. Controller gọi use case như một lời gọi phương thức bình thường, nhưng giữa chúng vẫn có ranh giới kiến trúc: controller hiểu HTTP, use case chỉ hiểu dữ liệu và quy tắc nghiệp vụ. Ngược lại, hai dịch vụ ở hai container có thể giao tiếp qua HTTP mà vẫn bị ghép chặt về schema, phiên bản hoặc quy tắc nghiệp vụ.

Sau bài này, người học có thể:

- Phân biệt ranh giới **mã nguồn/kiến trúc**, **tiến trình**, **mạng** và **đơn vị triển khai**.
- Giải thích vì sao Dependency Rule vẫn có giá trị khi mọi thành phần chạy trong một tiến trình.
- Nhận diện những chi phí mới khi chuyển lời gọi hàm nội bộ thành lời gọi HTTP/gRPC hoặc thông điệp bất đồng bộ.
- Thiết kế port, adapter và composition root để việc thay đổi phương thức giao tiếp không kéo chi tiết hạ tầng vào use case.
- Chọn cách tách hệ thống phù hợp với nhu cầu vận hành, hiệu năng, nhất quán và khả năng thay đổi.

## 2. Bốn khái niệm ở bốn góc nhìn khác nhau

| Khái niệm | Câu hỏi nó trả lời | Điều gì phân định ranh giới? | Hệ quả chính |
| --- | --- | --- | --- |
| **Ranh giới kiến trúc** (*architectural boundary*) | Module nào được phép biết và phụ thuộc module nào? | Hợp đồng, quyền sở hữu mã nguồn, quy tắc import và mức độ cô lập chính sách | Khả năng thay đổi, thay thế và kiểm thử mà ít ảnh hưởng module khác |
| **Ranh giới tiến trình** (*process boundary*) | Hai thành phần có ở chung không gian địa chỉ và vòng đời tiến trình không? | Một hay nhiều tiến trình hệ điều hành | Chia sẻ bộ nhớ, lỗi tiến trình, IPC và vòng đời runtime |
| **Ranh giới mạng** (*network boundary*) | Lời gọi có đi qua giao thức truyền thông mạng không? | Socket, HTTP, gRPC hoặc giao thức qua mạng, kể cả loopback trên cùng máy | Độ trễ, timeout, lỗi truyền thông, xác thực, serialization |
| **Ranh giới triển khai** (*deployment boundary*) | Các thành phần có thể được đóng gói, phát hành, cấu hình hoặc rollback độc lập không? | Artifact, pipeline, phiên bản, đơn vị rollout/vận hành | Phối hợp phát hành, tương thích phiên bản và khả năng scale độc lập |

Đây là **những chiều thiết kế khác nhau**, không phải bốn tên gọi cho cùng một thứ.

- Một **modular monolith** có thể có nhiều ranh giới kiến trúc rõ ràng nhưng chỉ một tiến trình và một đơn vị triển khai.
- Hai tiến trình trong một máy có thể trao đổi qua **named pipe/Unix-domain socket** mà không đi qua mạng IP. Nếu chúng được phát hành cùng nhau, chúng vẫn có thể thuộc **một đơn vị triển khai**.
- Hai tiến trình giao tiếp HTTP qua địa chỉ `localhost` vẫn có **giao tiếp mạng**, dù không đi qua mạng giữa hai máy.
- Hai microservice có thể triển khai độc lập nhưng buộc phải phát hành đồng thời vì dùng chung schema hoặc giao thức thay đổi thiếu tương thích; khi đó khả năng độc lập trên thực tế còn hạn chế.

**Điểm cốt lõi:** Clean Architecture chủ yếu ràng buộc **hướng phụ thuộc mã nguồn**. Việc có dùng network hay tách deployment là một quyết định thêm, cần được đánh giá riêng.

## 3. Ranh giới kiến trúc ngay trong một tiến trình

Giả sử nền tảng học tập chạy một ứng dụng web duy nhất:

~~~mermaid
flowchart TB
  subgraph P["Một tiến trình ứng dụng"]
    C["HTTP Controller<br/>Adapter"]
    U["CompleteCourse<br/>Use case"]
    D["CoursePolicy<br/>Entity / domain"]
    Ports["ProgressRepository<br/>BadgeIssuer (ports)"]
    A["SQL Repository Adapter"]
    B["Local Badge Adapter"]
    C --> U
    U --> D
    U --> Ports
    A -. "implements" .-> Ports
    B -. "implements" .-> Ports
  end
  A --> DB[("Database")]
~~~

HTTP controller, use case, entity và adapter được nạp vào cùng runtime. Lời gọi `controller.handle() → useCase.execute()` có thể chỉ là gọi phương thức; nó **không cần serialize JSON, gửi HTTP hoặc mở socket** để vượt qua ranh giới kiến trúc.

Ranh giới vẫn có giá trị bởi vì:

1. Use case nhận **command và interface** thuộc mô hình ứng dụng, không nhận trực tiếp `Express.Request` hay `PrismaClient`.
2. Adapter được quyền import entity/port; core không import adapter. Đó là **Dependency Rule**.
3. Có thể kiểm thử entity/use case với fake, không cần HTTP server hoặc database.
4. Có thể thay web framework hoặc persistence adapter mà ít ảnh hưởng chính sách.

### 3.1. Ranh giới logic khác với tách tiến trình

Đặt hai class trong hai thư mục hoặc hai package chỉ tạo **ranh giới tổ chức mã nguồn** nếu quy tắc phụ thuộc được tuân thủ. Cả hai vẫn có thể chạy trong một tiến trình, chia sẻ bộ nhớ và có khả năng truy cập cùng những đối tượng runtime.

Để ranh giới **thực sự bảo vệ chính sách**, cần có quy ước hoặc kiểm tra tự động:

~~~text
ĐƯỢC PHÉP:
  adapters/http       -> core/use-cases
  adapters/persistence-> core/ports
  core/use-cases      -> core/domain

KHÔNG ĐƯỢC PHÉP:
  core/domain         -> adapters/http
  core/use-cases      -> prisma-sdk
  core/use-cases      -> infrastructure/config
~~~

Khi cùng tiến trình, vẫn có nguy cơ **phá ranh giới bằng import tắt**, truyền đối tượng mutable xuyên module hoặc cho core gọi service locator để lấy một adapter cụ thể. Vì vậy, tách package thôi chưa đủ; cần giữ hướng phụ thuộc và thiết kế hợp đồng rõ ràng.

### 3.2. Không phải mọi ranh giới nội bộ đều là ranh giới giao dịch

Trong cùng một tiến trình, hai module có thể cùng dùng một database transaction nếu ứng dụng thiết kế cơ chế transaction phù hợp. Nhưng điều này **không tự động đúng** chỉ vì chúng chạy cùng tiến trình. Ngược lại, việc có hai interface trong core cũng không bảo đảm các thao tác qua chúng được thực thi nguyên tử.

Đơn vị transaction được quyết định bởi khả năng của lưu trữ và cách điều phối transaction, **không chỉ bởi tên tầng hoặc số lượng package**.

## 4. Khi vượt ranh giới mạng: lời gọi trở thành giao tiếp phân tán

Giả sử chức năng cấp huy hiệu được tách thành **Badge Service** riêng. Use case hoàn thành khóa học vẫn cần cấp huy hiệu, nhưng một adapter giờ phải gọi HTTP/gRPC:

~~~mermaid
flowchart LR
  subgraph App["Tiến trình A — Learning API"]
    Controller["Controller"]
    UseCase["CompleteCourse<br/>Use case"]
    Port["BadgeIssuer<br/>Port của core"]
    HttpAdapter["HTTP Badge Adapter"]
    Controller --> UseCase
    UseCase --> Port
    HttpAdapter -. "implements" .-> Port
  end
  subgraph Badge["Tiến trình B — Badge Service"]
    Endpoint["Badge HTTP Endpoint"]
    BadgePolicy["Chính sách cấp huy hiệu"]
    Endpoint --> BadgePolicy
  end
  HttpAdapter -->|"HTTP/JSON qua mạng"| Endpoint
~~~

Ranh giới kiến trúc **vẫn là hợp đồng `BadgeIssuer` do chính sách của Learning API sở hữu**. Nhưng giờ việc vượt ranh giới runtime có thêm chi phí và rủi ro mà lời gọi trong bộ nhớ không có:

| Khía cạnh | Gọi trong cùng tiến trình | Gọi qua mạng |
| --- | --- | --- |
| Chi phí cơ bản | Gọi hàm, truy cập dữ liệu nội bộ | Serialization, transport, xử lý request/response |
| Lỗi thường gặp | Exception, logic bug, lỗi tài nguyên tiến trình | Thêm timeout, mất kết nối, DNS, proxy, lỗi từng phần |
| Trả về kết quả | Thường biết rõ hàm trả về hay ném lỗi | Timeout có thể xảy ra **sau khi phía nhận đã xử lý** |
| Kiểu dữ liệu | Có thể dùng object/type trong cùng chương trình | Cần wire schema/version tương thích giữa bên gửi và nhận |
| Nhất quán | Có thể phối hợp trong một transaction nội bộ nếu thiết kế phù hợp | Không mặc nhiên có transaction chung giữa hai hệ thống |
| Bảo mật | Chủ yếu ranh giới module/process | Thêm xác thực dịch vụ, ủy quyền, mã hóa, quản lý secret |
| Quan sát lỗi | Stack trace và log trong một tiến trình | Cần correlation ID, tracing và log qua nhiều dịch vụ |

Ví dụ, adapter gửi yêu cầu cấp huy hiệu, Badge Service đã lưu thành công nhưng response bị mất. Learning API nhìn thấy **timeout**; nó không biết chắc yêu cầu đã thành công hay chưa. Retry mù quáng có thể cấp huy hiệu hai lần nếu hệ nhận không xử lý idempotency.

Các biện pháp thường cần xem xét gồm **timeout rõ ràng, retry có giới hạn, idempotency key, circuit breaker, correlation ID, contract versioning**, cùng khả năng ghi nhận và khôi phục giao dịch thất bại. Chỉ dùng interface không loại bỏ những vấn đề vận hành này.

### 4.1. Không phải lời gọi từ xa nào cũng phải đồng bộ

- **HTTP/gRPC đồng bộ:** bên gọi chờ câu trả lời; thuận tiện khi cần kết quả ngay, nhưng dễ chịu ảnh hưởng độ trễ và tính sẵn sàng của bên nhận.
- **Message/event bất đồng bộ:** bên gọi ghi/publish yêu cầu hoặc sự kiện rồi tiếp tục; hỗ trợ tách thời điểm xử lý, nhưng cần giải quyết delivery semantics, trùng lặp, ordering và eventual consistency.
- **IPC trên cùng máy:** dùng pipe, socket cục bộ hoặc shared memory tùy hệ thống; vượt ranh giới tiến trình nhưng không nhất thiết tạo chặng mạng IP.

Việc chọn giao thức không làm thay đổi nguyên tắc đặt **port ở phía chính sách** và **adapter chuyển đổi ở phía ngoài**. Tuy nhiên, ngữ nghĩa của port phải phản ánh thực tế: `enqueue` có thể chỉ nghĩa là đã nhận thông điệp vào hàng đợi, **không phải công việc bên nhận đã hoàn thành**.

## 5. Ranh giới triển khai: ai được phát hành và vận hành độc lập?

**Ranh giới triển khai** nói đến cách đóng gói, phân phối và thay đổi các thành phần trong môi trường chạy. Có thể hình dung:

~~~mermaid
flowchart TB
  subgraph One["Phương án A — một đơn vị triển khai"]
    Artifact["Learning Platform artifact<br/>Một pipeline/release"]
    InProcess["Controller + use cases + adapters<br/>Cùng tiến trình"]
    Artifact --> InProcess
  end
  subgraph Multiple["Phương án B — triển khai độc lập"]
    Learn["Learning API<br/>Release A"]
    BadgeSvc["Badge Service<br/>Release B"]
    Learn -->|"Versioned API / event contract"| BadgeSvc
  end
~~~

Trong phương án A, mọi module có thể được đóng gói thành một executable/container và phát hành cùng lúc. Vẫn có ranh giới chính sách qua interface, nhưng **không thể rollout từng module độc lập** nếu chúng thuộc cùng artifact.

Trong phương án B, Learning API và Badge Service có thể có pipeline, phiên bản, cấu hình, tài nguyên và tốc độ scale khác nhau. Để sự độc lập đó vận hành được, hai bên cần giữ **hợp đồng tương thích trong giai đoạn chuyển tiếp** và tránh phụ thuộc dữ liệu hay chu kỳ phát hành lẫn nhau.

Một số sắc thái quan trọng:

- Một **container không đồng nghĩa một microservice** và cũng không tự bảo đảm một ranh giới kiến trúc tốt.
- Hai process có thể cùng thuộc một gói triển khai hoặc cùng một đơn vị rollout. **Process boundary không tự tạo deployment independence.**
- Hai dịch vụ gọi nhau qua mạng nhưng dùng chung schema DB và bắt buộc deploy đồng thời thì **khả năng triển khai độc lập rất yếu**.
- Hai thành phần có thể phát hành độc lập mà không gọi nhau trực tiếp qua HTTP, chẳng hạn trao đổi thông qua hàng đợi hoặc artifact dữ liệu có hợp đồng rõ ràng.

Ranh giới triển khai đem lại lựa chọn **scale, release, ownership và cô lập tài nguyên** khác nhau; đổi lại là các nhiệm vụ quản lý tương thích, quan sát hệ thống, bảo mật và triển khai phân tán.

## 6. Ví dụ kỹ thuật: một use case, hai kiểu adapter

Xét yêu cầu: khi học viên đạt ít nhất **80 điểm** ở khóa học và ghi danh đang `in_progress`, hệ thống hoàn tất ghi danh rồi cấp huy hiệu tương ứng. Để nhấn mạnh ranh giới, ví dụ đặt thao tác **cấp huy hiệu qua một outbound port**. Port này có thể được triển khai bằng lời gọi một module ở **cùng tiến trình** hoặc bằng **HTTP tới dịch vụ khác**.

### 6.1. Core: chính sách và port độc lập transport

File minh họa `src/core/complete-course.ts`:

~~~ts
export type Enrollment = Readonly<{
  id: string;
  learnerId: string;
  status: "in_progress" | "completed";
  score: number;
  badgeId: string | null;
}>;

export type IssueBadgeCommand = Readonly<{
  enrollmentId: string;
  learnerId: string;
  idempotencyKey: string;
}>;

export type IssueBadgeResult = Readonly<{ badgeId: string }>;

// Outbound ports sở hữu bởi chính sách ứng dụng.
export interface Enrollments {
  findById(id: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

export interface BadgeIssuer {
  issue(command: IssueBadgeCommand): Promise<IssueBadgeResult>;
}

export class CompletionError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export function ensureEligible(enrollment: Enrollment): void {
  if (enrollment.status !== "in_progress") {
    throw new CompletionError("ALREADY_COMPLETED");
  }
  if (!Number.isInteger(enrollment.score) ||
      enrollment.score < 0 || enrollment.score > 100) {
    throw new CompletionError("INVALID_SCORE");
  }
  if (enrollment.score < 80) {
    throw new CompletionError("SCORE_TOO_LOW");
  }
}

export class CompleteCourse {
  constructor(
    private readonly enrollments: Enrollments,
    private readonly badges: BadgeIssuer,
  ) {}

  async execute(command: { enrollmentId: string }): Promise<{
    enrollmentId: string;
    badgeId: string;
  }> {
    const enrollment = await this.enrollments.findById(
      command.enrollmentId,
    );
    if (!enrollment) {
      throw new CompletionError("ENROLLMENT_NOT_FOUND");
    }
    ensureEligible(enrollment);

    const badge = await this.badges.issue({
      enrollmentId: enrollment.id,
      learnerId: enrollment.learnerId,
      // Giữ ổn định qua retry cho cùng một hành động nghiệp vụ.
      idempotencyKey: "complete-course:" + enrollment.id,
    });
    if (!badge.badgeId) {
      throw new CompletionError("INVALID_BADGE_RESULT");
    }

    await this.enrollments.save({
      ...enrollment,
      status: "completed",
      badgeId: badge.badgeId,
    });
    return { enrollmentId: enrollment.id, badgeId: badge.badgeId };
  }
}
~~~

Use case nêu chính sách và hợp đồng: **đạt điểm → yêu cầu cấp huy hiệu → lưu trạng thái đã hoàn thành**. Nó không biết bộ cấp huy hiệu là hàm trong cùng process, REST API hay message consumer. Không có `fetch`, URL, SQL hay SDK trong core.

**Giới hạn có chủ đích của ví dụ:** `issue` thành công nhưng `save` thất bại sẽ tạo trạng thái hoàn thành một phần. Idempotency key ổn định chỉ có tác dụng nếu adapter/đích nhận **thực sự bảo đảm xử lý idempotent**. Mã minh họa dùng để làm rõ ranh giới phụ thuộc; hệ thống thật cần thiết kế giao dịch, outbox/saga, phục hồi khi thất bại và bảo vệ chống thao tác đồng thời phù hợp.

### 6.2. Adapter 1: lời gọi nội bộ cùng tiến trình

File minh họa `src/adapters/local-badge-issuer.ts`:

~~~ts
import type {
  BadgeIssuer,
  IssueBadgeCommand,
  IssueBadgeResult,
} from "../core/complete-course";

// Một module cấp huy hiệu được khởi tạo trong cùng tiến trình.
export type LocalBadgeHandler = (
  command: IssueBadgeCommand,
) => Promise<IssueBadgeResult>;

export class LocalBadgeIssuer implements BadgeIssuer {
  constructor(private readonly handler: LocalBadgeHandler) {}

  issue(command: IssueBadgeCommand): Promise<IssueBadgeResult> {
    return this.handler(command); // Gọi hàm trong bộ nhớ.
  }
}
~~~

Tại composition root, `handler` được nối vào module cấp huy hiệu cục bộ. Lời gọi vẫn đi qua **port của core** và không dùng giao thức mạng. Module cấp huy hiệu có thể có logic và dữ liệu riêng; adapter chịu trách nhiệm che giấu cách gọi cụ thể. Đây là một **ranh giới kiến trúc bên trong tiến trình**, không yêu cầu tách container.

### 6.3. Adapter 2: lời gọi HTTP tới tiến trình khác

File minh họa `src/adapters/http-badge-issuer.ts`:

~~~ts
import type {
  BadgeIssuer,
  IssueBadgeCommand,
  IssueBadgeResult,
} from "../core/complete-course";

// Client HTTP trừu tượng để ví dụ không gắn vào một thư viện cụ thể.
export interface JsonHttpClient {
  postJson(
    url: string,
    body: unknown,
    headers: Readonly<Record<string, string>>,
  ): Promise<{ status: number; body: unknown }>;
}

export class BadgeTransportError extends Error {
  constructor(message: string) {
    super(message);
  }
}

export class HttpBadgeIssuer implements BadgeIssuer {
  constructor(
    private readonly http: JsonHttpClient,
    private readonly badgeServiceBaseUrl: string,
  ) {}

  async issue(command: IssueBadgeCommand): Promise<IssueBadgeResult> {
    const response = await this.http.postJson(
      this.badgeServiceBaseUrl + "/v1/badges",
      {
        enrollment_id: command.enrollmentId,
        learner_id: command.learnerId,
      },
      { "Idempotency-Key": command.idempotencyKey },
    );

    if (response.status !== 200 && response.status !== 201) {
      throw new BadgeTransportError(
        "Badge service rejected the request",
      );
    }
    const data = response.body;
    if (
      typeof data !== "object" || data === null ||
      !("badge_id" in data) ||
      typeof data.badge_id !== "string" ||
      data.badge_id.length === 0
    ) {
      throw new BadgeTransportError("Invalid badge service response");
    }
    return { badgeId: data.badge_id };
  }
}
~~~

Adapter nhận giá trị mang ý nghĩa nghiệp vụ, chuyển sang **wire format** của Badge Service rồi ánh xạ phản hồi về `IssueBadgeResult`. HTTP client thực tế cần cấu hình timeout, authentication/TLS, observability và retry một cách có chủ đích. Việc truyền `Idempotency-Key` chỉ là một phần hợp đồng: server phải lưu/nhận diện khóa để chống lặp; mã `200`/ `201` và schema response phải được hai phía thỏa thuận.

Nếu Badge Service trả `202 Accepted` vì xử lý bất đồng bộ, port hiện tại **chưa phù hợp**: use case kỳ vọng nhận `badgeId` ngay. Khi đó phải đổi hợp đồng thành `requestBadge(...): Promise<{requestId}> ` hoặc chuyển hành vi ứng dụng sang trạng thái `pending` và hoàn tất qua sự kiện. **Không nên giả vờ một tác vụ bất đồng bộ đã hoàn tất chỉ vì HTTP request được chấp nhận**.

### 6.4. Composition root quyết định topology

Trong một tiến trình:

~~~ts
// Pseudocode minh họa; enrollments, badgeModule được khởi tạo bên ngoài.
const useCase = new CompleteCourse(
  enrollments,
  new LocalBadgeIssuer(command => badgeModule.issue(command)),
);
~~~

Khi tách Badge Service sang deployment độc lập:

~~~ts
// Pseudocode minh họa; httpClient và URL do bootstrap cấu hình.
const useCase = new CompleteCourse(
  enrollments,
  new HttpBadgeIssuer(httpClient, badgeServiceBaseUrl),
);
~~~

Core vẫn là `CompleteCourse` và `BadgeIssuer`. Thay đổi ở adapter và composition root thể hiện lợi ích của Dependency Rule. Tuy nhiên, muốn hành vi thật sự tương đương phải **xác định và kiểm thử lại tính nhất quán, timeout, ngữ nghĩa lỗi, concurrency và retry**. Đổi topology có thể làm lộ những giả định ngầm vốn đúng khi hai module ở cùng tiến trình.

## 7. Kiểm thử ranh giới theo từng cấp

Một bộ kiểm thử tốt xác nhận cả **chính sách** và **giao tiếp giữa các thành phần**, nhưng không buộc mọi quy tắc nghiệp vụ phải khởi động hệ thống phân tán.

### 7.1. Unit/use-case test: thay adapter bằng fake

Ví dụ `test/complete-course.test.ts` với Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  CompleteCourse,
  type BadgeIssuer,
  type Enrollment,
  type Enrollments,
  type IssueBadgeCommand,
} from "../src/core/complete-course";

const eligible: Enrollment = {
  id: "enr-17",
  learnerId: "learner-9",
  status: "in_progress",
  score: 88,
  badgeId: null,
};

class FakeEnrollments implements Enrollments {
  saved: Enrollment | null = null;

  constructor(private readonly current: Enrollment | null) {}

  async findById(id: string): Promise<Enrollment | null> {
    return this.current?.id === id ? { ...this.current } : null;
  }

  async save(enrollment: Enrollment): Promise<void> {
    this.saved = { ...enrollment };
  }
}

class FakeBadges implements BadgeIssuer {
  readonly issued: IssueBadgeCommand[] = [];

  async issue(command: IssueBadgeCommand) {
    this.issued.push(command);
    return { badgeId: "badge-101" };
  }
}

describe("CompleteCourse", () => {
  it("yêu cầu cấp huy hiệu rồi lưu khi đủ điều kiện", async () => {
    const enrollments = new FakeEnrollments(eligible);
    const badges = new FakeBadges();
    const useCase = new CompleteCourse(enrollments, badges);

    await expect(useCase.execute({ enrollmentId: "enr-17" }))
      .resolves.toEqual({
        enrollmentId: "enr-17",
        badgeId: "badge-101",
      });
    expect(enrollments.saved).toMatchObject({
      status: "completed",
      badgeId: "badge-101",
    });
    expect(badges.issued).toEqual([{
      enrollmentId: "enr-17",
      learnerId: "learner-9",
      idempotencyKey: "complete-course:enr-17",
    }]);
  });

  it("từ chối điểm dưới 80 mà không gọi port bên ngoài", async () => {
    const enrollments = new FakeEnrollments({ ...eligible, score: 79 });
    const badges = new FakeBadges();
    const useCase = new CompleteCourse(enrollments, badges);

    await expect(useCase.execute({ enrollmentId: "enr-17" }))
      .rejects.toThrow("SCORE_TOO_LOW");
    expect(badges.issued).toEqual([]);
    expect(enrollments.saved).toBeNull();
  });
});
~~~

Các test trên chứng minh **quy tắc** và hành vi điều phối qua port, **không cần tiến trình Badge Service hay HTTP server**. Dù production dùng `LocalBadgeIssuer` hay `HttpBadgeIssuer`, các test cho use case nên giữ nguyên nếu hợp đồng core không đổi.

### 7.2. Contract/adapter test: xác minh phương thức giao tiếp

Adapter HTTP cần test riêng việc truyền đúng URL, payload, idempotency header, parse response, mã lỗi và dữ liệu không hợp lệ:

~~~ts
import { expect, it } from "vitest";
import {
  HttpBadgeIssuer,
  type JsonHttpClient,
} from "../src/adapters/http-badge-issuer";

it("chuyển command của core sang HTTP request và trả badgeId", async () => {
  const http: JsonHttpClient = {
    async postJson(url, body, headers) {
      expect(url).toBe("https://badge.test/v1/badges");
      expect(body).toEqual({
        enrollment_id: "enr-17",
        learner_id: "learner-9",
      });
      expect(headers["Idempotency-Key"]).toBe(
        "complete-course:enr-17",
      );
      return { status: 201, body: { badge_id: "badge-101" } };
    },
  };
  const issuer = new HttpBadgeIssuer(http, "https://badge.test");

  await expect(issuer.issue({
    enrollmentId: "enr-17",
    learnerId: "learner-9",
    idempotencyKey: "complete-course:enr-17",
  })).resolves.toEqual({ badgeId: "badge-101" });
});
~~~

Đó là **unit test của adapter** với fake HTTP client. Nó chưa chứng minh sự tương thích với service chạy thật. Khi có ranh giới mạng/triển khai, cần thêm:

| Kiểm thử | Điều cần chứng minh |
| --- | --- |
| **Domain/use-case unit test** | Điều kiện nghiệp vụ, trạng thái và hành vi qua port |
| **Adapter mapping test** | Request/response, header, trường dữ liệu và ánh xạ lỗi đúng hợp đồng |
| **Consumer-provider contract test** | Phía gửi/nhận đồng thuận schema, enum, status và version |
| **Integration test** | Client, auth, networking, database/broker và timeout hoạt động trong môi trường gần thực tế |
| **Failure/recovery test** | Timeout sau khi server xử lý, retry có trùng lặp, restart, duplicate message, khôi phục dữ liệu |
| **End-to-end test** | Tác vụ học viên đi qua những service thực sự cần thiết và cho kết quả nhất quán |

Không cần triển khai mọi kịch bản ở mọi môi trường cho mỗi commit. Nên ưu tiên kiểm thử **nhanh, cô lập** cho chính sách; kiểm thử **hợp đồng và tích hợp** để xác minh ranh giới giao tiếp và các giả định triển khai.

## 8. Lựa chọn ranh giới: khi nào nên tách process hay deployment?

Không có quy tắc “Clean Architecture thì phải microservices”. Mức tách phù hợp phụ thuộc vào áp lực thay đổi và yêu cầu vận hành:

| Nhu cầu thực tế | Thường bắt đầu với | Khi nào cân nhắc tách tiếp? |
| --- | --- | --- |
| Nhóm nhỏ, một sản phẩm, triển khai cùng nhịp | **Modular monolith** với các port/adapter rõ ràng | Khi module có yêu cầu release/scale/ownership khác biệt rõ |
| Nghiệp vụ cần transaction chặt trong cùng database | Cùng tiến trình và ranh giới module rõ | Chỉ tách khi đã thiết kế được cách xử lý nhất quán phân tán |
| Xử lý nặng cần tài nguyên hoặc vòng đời riêng | Tách worker/process; có thể cùng release | Khi cần scale/release worker độc lập |
| Nhiều nhóm sở hữu miền nghiệp vụ tách biệt | Có thể tách service theo bounded context | Khi có hợp đồng, dữ liệu sở hữu riêng và khả năng vận hành độc lập |
| Cần cô lập lỗi hoặc độ tin cậy ở mức tiến trình | Tách process phù hợp | Cân nhắc network/deploy độc lập nếu lợi ích vượt chi phí phối hợp |
| Cần giao tiếp từ xa hoặc tích hợp đối tác | Network adapter sau port | Thiết kế timeout, version, idempotency, auth và observability |

Các câu hỏi cần trả lời **trước khi chia một module thành service**:

1. **Ranh giới nghiệp vụ có rõ không?** Một service nên sở hữu một khả năng và dữ liệu tương đối độc lập, không chỉ là một class bị tách ra vì “lớp mới”.
2. **Có cần triển khai độc lập thật không?** Nếu luôn thay đổi và phát hành cùng nhau, network có thể chỉ thêm chi phí.
3. **Có giao dịch hoặc invariant xuyên ranh giới không?** Nếu có, phương án distributed consistency sẽ phức tạp hơn local transaction.
4. **Chấp nhận được độ trễ, outage và eventual consistency nào?** Mỗi lời gọi xa tạo thêm điểm thất bại.
5. **Hợp đồng đã đủ ổn định chưa?** Có versioning, contract test và cơ chế rollout không gây gián đoạn không?
6. **Đội ngũ có năng lực vận hành không?** Quan sát phân tán, quản lý secret, triển khai, alert và xử lý sự cố đều cần người sở hữu.

Thực tế thường hiệu quả khi **xây ranh giới mã nguồn tốt trong một modular monolith trước**, rồi chỉ chuyển qua ranh giới mạng/triển khai khi có lý do rõ ràng. Điều này không đảm bảo chuyển đổi sau này hoàn toàn miễn phí: một interface cục bộ chưa chắc đã có đúng ngữ nghĩa cho giao tiếp bất đồng bộ, timeout hoặc phân tán.

## 9. Những nhầm lẫn và lỗi thiết kế thường gặp

### 9.1. Nhầm nhiều container với kiến trúc sạch

Tách controller, use case và entity thành ba container rồi buộc chúng gọi nhau qua HTTP sẽ đem chi phí phân tán vào từng bước nghiệp vụ. Các **vòng của Clean Architecture là khái niệm phụ thuộc mã nguồn**, không phải mặc định là những service vật lý khác nhau.

### 9.2. Cho use case import thẳng HTTP client hoặc kiểu ORM

~~~ts
// Trái Dependency Rule: chính sách phụ thuộc chi tiết bên ngoài.
import { PrismaClient } from "@prisma/client";
import { badgeApiClient } from "../infrastructure/badge-api";

// Trong use case:
// await badgeApiClient.post("/badges", ...);
~~~

Khi thay transport hoặc framework, chính sách phải đổi. Đưa nhu cầu nghiệp vụ vào port thuộc core; adapter chuyển đổi sang HTTP, SQL hoặc API SDK.

### 9.3. Mặc định gọi xa có cùng ngữ nghĩa với gọi hàm

Một lời gọi `issue()` trong bộ nhớ trả kết quả nhanh và thường có trạng thái thất bại dễ quan sát; qua mạng, **timeout không chứng minh phía nhận chưa thực hiện**. Không che giấu rủi ro phân tán bằng tên method giống nhau. Hãy mô tả rõ success, retry, idempotency, ordering, dữ liệu trả về và timeout trong hợp đồng.

### 9.4. Dùng chung database khiến deployment độc lập chỉ là hình thức

Nếu Learning API và Badge Service cùng cập nhật trực tiếp bảng của nhau, thay schema có thể buộc deploy đồng thời. Một giải pháp là **phân định quyền sở hữu dữ liệu**: service khác tương tác qua API/event có version, chấp nhận những chi phí vận hành và nhất quán phát sinh.

### 9.5. Đánh đồng process boundary với network boundary

Hai process trên cùng máy có thể dùng IPC hoặc socket cục bộ. Giao tiếp qua HTTP loopback có network boundary nhưng không có network hop giữa hai host. Cần nhìn vào **cơ chế truyền thông thực tế** mới kết luận về serialization, authentication và chi phí.

### 9.6. Đánh đồng deploy cùng nhau với chạy cùng tiến trình

Một bộ cài có thể khởi động web process và background worker process, nhưng cả hai luôn được phát hành và rollback cùng nhau. Khi đó có **nhiều process**, có thể có giao tiếp IPC/network, nhưng chưa chắc có **khả năng release độc lập**.

## 10. Bài tập vận dụng

### Tình huống A: monolith có lớp rõ ràng

Một ứng dụng Spring Boot có `CheckoutController`, `CheckoutUseCase`, `Order`, `JpaOrderRepository`, chạy trong một tiến trình. Controller chỉ chuyển request sang command, use case chỉ tham chiếu `OrderRepository` do core khai báo, adapter JPA triển khai port.

**Câu hỏi:** Đã có ranh giới kiến trúc chưa? Có ranh giới mạng giữa controller và use case không? Có cần tách thành bốn dịch vụ để gọi là Clean Architecture không?

**Phân tích:** Có ranh giới phụ thuộc mã nguồn nếu hướng import đúng; lời gọi nội bộ giữa controller và use case không tạo network boundary; không cần tách các vòng kiến trúc thành dịch vụ.

### Tình huống B: hai service nhưng cùng database

Learning Service và Badge Service chạy hai container, gọi nhau qua HTTP. Badge Service thay tên cột trong bảng dùng chung khiến Learning Service phải cập nhật và deploy cùng ngày.

**Câu hỏi:** Hệ thống đã có những ranh giới nào? Tại sao khả năng triển khai độc lập vẫn kém?

**Phân tích:** Có ranh giới process và network, có hai artifact deployment, nhưng **phụ thuộc schema chia sẻ** buộc phối hợp release. Hai service không tự nhiên trở thành hai module nghiệp vụ độc lập chỉ nhờ topology.

### Tình huống C: tách worker xử lý video

Tải video lên được ghi vào hàng đợi, một worker process xử lý transcoding. Web API và worker dùng chung pipeline release nhưng chạy trong các tiến trình khác nhau.

**Câu hỏi:** Có ranh giới process, network, deployment nào? Worker báo “đã nhận job” có nghĩa video đã xử lý xong không?

**Phân tích:** Có process boundary; có thể có network boundary giữa API, broker và worker; khả năng release độc lập chưa có nếu phát hành chung. “Đã nhận job” chỉ thể hiện trạng thái nhận yêu cầu, không chứng minh tác vụ bất đồng bộ đã hoàn tất.

### Tình huống D: chuyển local adapter sang HTTP

Một `BadgeIssuer` trước đây gọi hàm nội bộ. Nay adapter gửi HTTP và gặp timeout sau khi dịch vụ đích đã tạo huy hiệu.

**Câu hỏi:** Chỉ thay implementation của interface là đủ chưa?

**Phân tích:** Vẫn bảo vệ được hướng phụ thuộc mã nguồn, nhưng phải định nghĩa lại các bảo đảm runtime: idempotency, retry, khôi phục khi xử lý một phần và cách phản ánh kết quả chưa chắc chắn.

## 11. Checklist thiết kế trước khi triển khai

- **Ranh giới kiến trúc:** Core có import adapter, ORM hoặc transport không? Port có do phía chính sách cần sử dụng sở hữu không?
- **Ranh giới process:** Các thành phần có chung tiến trình/không gian địa chỉ và chung vòng đời không? Khi lỗi một process, thành phần nào bị ảnh hưởng?
- **Ranh giới mạng:** Có serialize/deserialize, timeout, partial failure, bảo mật đường truyền và tracing không?
- **Ranh giới deployment:** Có thể version, rollout, scale và rollback từng phần độc lập không? Có yêu cầu phối hợp do schema hoặc giao thức không tương thích?
- **Ngữ nghĩa dữ liệu:** Có transaction xuyên ranh giới không? Cần idempotency, outbox, eventual consistency hoặc cơ chế bù trừ không?
- **Kiểm thử:** Các unit test chính sách có chạy không cần hạ tầng không? Adapter, contract, lỗi mạng và quá trình triển khai có được kiểm tra ở mức phù hợp không?

## 12. Kết luận

**Ranh giới kiến trúc** là cách tổ chức phụ thuộc để chính sách nghiệp vụ được bảo vệ khỏi chi tiết bên ngoài. Nó có thể tồn tại hoàn toàn **trong một tiến trình**, nơi các lời gọi chỉ là phương thức thông thường. **Ranh giới mạng** bổ sung serialization, độ trễ và khả năng thất bại một phần. **Ranh giới triển khai** bổ sung yêu cầu về phiên bản, tương thích và khả năng vận hành/phát hành độc lập. Những ranh giới này có thể kết hợp, nhưng không đồng nghĩa với nhau.

Áp dụng Clean Architecture tốt là **đặt entity, use case, boundary, adapter và composition root đúng trách nhiệm**, giữ Dependency Rule ở cấp mã nguồn, sau đó chọn topology triển khai theo nhu cầu thật. Bắt đầu từ ranh giới module rõ ràng giúp hệ thống dễ kiểm thử và tái cấu trúc; khi cần tách dịch vụ, phải thiết kế thêm các bảo đảm của hệ thống phân tán chứ không chỉ thay lời gọi hàm bằng HTTP.
