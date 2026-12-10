# Bind port với adapter và giải quyết nhiều implementation bằng cấu hình rõ ràng

Một hệ thống Clean Architecture thường có nhiều lớp cùng cần được **lắp ghép**: Controller gọi Use Case, Use Case phụ thuộc Repository/Gateway **port**, còn SQL, email, object storage hoặc framework cung cấp **adapter** triển khai các port đó. Khi có nhiều implementation — ví dụ cùng một port có bản PostgreSQL và in-memory, hoặc Gateway có bản HTTP provider và SMTP — câu hỏi thực tiễn là: **ai chọn implementation, chọn bằng cấu hình gì, và chọn vào thời điểm nào?**

Câu trả lời trọng tâm là **Composition Root**: một vị trí ở **vòng ngoài cùng**, thường thuộc bootstrap/main, tạo các object, kiểm tra cấu hình và nối những phụ thuộc từ ngoài vào trong. Lõi nghiệp vụ không tự quyết định “nên dùng PostgreSQL hay in-memory”, cũng không lấy container để tìm dependency trong lúc chạy.

Bài thuộc chương **Composition Root** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu của module là áp dụng Clean Architecture, theo **Dependency Rule**, để tách Entity, Use Case, boundary và adapter khỏi giao diện, cơ sở dữ liệu, framework; kiểm thử phụ thuộc và tái cấu trúc dễ thay đổi. Chủ đề trực tiếp là **“Bind port với adapter và giải quyết nhiều implementation bằng cấu hình rõ ràng”**.

**Mục tiêu học tập:** giải thích nơi đăng ký và nơi khởi tạo dependency; thiết kế port theo nhu cầu phía sử dụng; chọn implementation bằng cấu hình có kiểu, kiểm tra sớm và không tạo fallback âm thầm; quản lý scope/lifecycle; xử lý hai implementation cùng một port; kiểm thử wiring, cấu hình production và ranh giới phụ thuộc.

## 1. Composition Root chính xác làm việc gì?

Composition Root là **điểm tập trung việc tạo và nối object graph** của ứng dụng. Nó thường thực hiện các việc:

1. Đọc, chuyển đổi và **kiểm tra cấu hình** môi trường.
2. Tạo các resource ngoại vi như DB pool, HTTP client, SMTP transport.
3. Tạo các adapter như `SqlCourseReader` hoặc `HttpAnnouncementSender`.
4. Bind adapter tương ứng vào các **port** mà Application cần.
5. Tạo Use Case/Interactor và Input Adapter, Presenter, Worker.
6. Đăng ký route, message handler hoặc CLI command.
7. Định nghĩa ownership và cách đóng resource khi ứng dụng dừng.
8. Từ chối khởi động khi cấu hình thiếu, mâu thuẫn hoặc không an toàn.

Điểm quan trọng: Composition Root **được phép biết cả phía trong lẫn phía ngoài**. Nó là nơi ghép nối, không phải nơi thực hiện chính sách nghiệp vụ.

~~~mermaid
flowchart TB
    MAIN["Composition Root / Bootstrap"] --> UC["NotifyCourseOwner Use Case"]
    MAIN --> SQL["SqlCourseReader adapter"]
    MAIN --> MEM["InMemoryCourseReader adapter"]
    MAIN --> HTTP["HttpAnnouncementSender adapter"]
    MAIN --> SMTP["SmtpAnnouncementSender adapter"]
    UC --> CR["CourseReader port<br/>Application"]
    UC --> NS["CourseNoticeSender port<br/>Application"]
    SQL --> CR
    MEM --> CR
    HTTP --> NS
    SMTP --> NS
    UC --> COURSE["Course Entity<br/>Domain"]
    SQL --> COURSE
    MEM --> COURSE
~~~

Mũi tên biểu diễn **phụ thuộc mã nguồn**. Ở runtime, chỉ **một lựa chọn cụ thể cho mỗi binding** được dùng trong một object graph, trừ khi có chủ đích khác. Không có nghĩa phải tạo đồng thời mọi adapter trong production.

## 2. Dependency Rule và Dependency Injection là hai điều khác nhau

**Dependency Rule** là quy tắc kiến trúc: mã nguồn ở vòng trong không phụ thuộc vào vòng ngoài. **Dependency Injection (DI)** là kỹ thuật đưa một dependency qua constructor, tham số hàm hoặc cách tương đương.

Một hệ thống có DI container nhưng vẫn vi phạm Dependency Rule nếu Use Case nhận `PrismaClient` hoặc import `SmtpAnnouncementSender`. Ngược lại, một Composition Root viết bằng vài lệnh `new` có thể tuân Dependency Rule rất tốt.

~~~typescript
// Application chỉ biết interface nó cần.
export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export class NotifyCourseOwner {
  constructor(private readonly courses: CourseReader) {}
  // ...
}
~~~

~~~typescript
// Main: nơi có quyền biết implementation.
const reader: CourseReader = new SqlCourseReader(database);
const useCase = new NotifyCourseOwner(reader);
~~~

Quy tắc thực hành: **các port thuộc consumer ở phía trong, còn quyết định bind concrete class nằm ở phía ngoài**.

## 3. Phản ví dụ: Use Case tự chọn adapter

~~~typescript
// PHẢN VÍ DỤ: Application phụ thuộc môi trường và SQL.
import { SqlCourseReader } from "../adapters/persistence/SqlCourseReader";
import { InMemoryCourseReader } from "../adapters/test/InMemoryCourseReader";

export class NotifyCourseOwnerBad {
  private readonly reader =
    process.env.NODE_ENV === "production"
      ? new SqlCourseReader(globalDb)
      : new InMemoryCourseReader([]);

  // ...
}
~~~

Vấn đề:

- Application import adapter cụ thể và có thể import DB/SDK.
- Unit test phải thao túng biến môi trường và global state.
- Thay DB buộc sửa Use Case.
- Cấu hình rải rác ở nhiều class, khó biết production đang dùng implementation nào.
- Tạo resource tùy ý có thể làm mỗi Use Case mở một pool/SMTP client riêng.
- Cấu hình sai có nguy cơ âm thầm chạy bằng fake adapter.

**Tối giản code không đồng nghĩa giảm coupling.** Chuyển việc lựa chọn sang composition root giúp Use Case chỉ biết port.

### Phản ví dụ khác: Service Locator

~~~typescript
// PHẢN VÍ DỤ: dependency ẩn, phát sinh ở runtime.
export class NotifyCourseOwnerBad {
  async execute(input: Input) {
    const reader = GlobalContainer.resolve("courseReader");
    const sender = GlobalContainer.resolve("noticeSender");
    // ...
  }
}
~~~

Constructor không thể hiện dependency, lỗi thiếu binding chỉ xuất hiện khi chạy, test cần global container và Application lệ thuộc cơ chế tìm dịch vụ. **Composition Root dùng container là được; Use Case tự đi tìm container là vấn đề.**

## 4. Khi có nhiều implementation, cần phân biệt hai bài toán

Một port có hai implementation không nhất thiết có nghĩa **chọn tùy ý ở từng request**.

| Bài toán | Ví dụ | Cách giải quyết thường phù hợp |
| --- | --- | --- |
| **Chọn một implementation tại bootstrap** | PostgreSQL ở production, in-memory ở test | Discriminated config + factory trong Composition Root |
| **Chọn theo môi trường triển khai** | HTTP provider trong production, SMTP trong staging | Cấu hình triển khai được validate |
| **Hai implementation cùng tồn tại cho hai vai trò** | Read replica cho query công khai, primary cho command | Port/qualifier/factory theo vai trò rõ |
| **Chọn theo tenant hoặc chính sách runtime** | Khu vực A dùng provider A, khu vực B dùng B | Routing Gateway riêng, không đặt branching trong Use Case |
| **Rollout/canary có kiểm soát** | 10% lệnh dùng adapter B | Router ở vòng ngoài + sticky decision/observability |
| **Fallback khi provider lỗi** | Thử provider dự phòng | Chỉ khi semantics/idempotency bảo đảm an toàn |

Một câu lệnh `switch(config.kind)` tại startup **khác** việc để Use Case tự chọn theo `process.env` hoặc cấu hình của vendor.

## 5. Ví dụ xuyên suốt: thông báo chủ khóa học sau công bố

Giả sử nền tảng có một outbox event `CoursePublished` sau transaction công bố Course. Worker nhận event và chạy Use Case `NotifyCourseOwner`:

- Course phải ở trạng thái `PUBLISHED`.
- Người nhận là email chủ khóa học lấy từ dữ liệu đã kiểm soát.
- Mỗi event có `deliveryId` ổn định để đối soát.
- Có thể đọc Course qua PostgreSQL hoặc in-memory adapter cho test.
- Có thể gửi thông báo qua HTTP notification service hoặc SMTP.
- Provider nhận yêu cầu gửi **không đồng nghĩa email đã được giao**.

Chọn ví dụ này vì nó có **hai port độc lập**, và **mỗi port có nhiều implementation**. Chính sách Use Case vẫn giống nhau trong mọi tổ hợp.

~~~text
Outbox Worker
   → NotifyCourseOwner
       → CourseReader            → SqlCourseReader | InMemoryCourseReader
       → CourseNoticeSender      → HttpAnnouncementSender | SmtpAnnouncementSender
~~~

**Lưu ý:** đây là một luồng xử lý outbox sau commit, không gửi email trước khi transaction công bố Course hoàn tất. Các lớp ở ví dụ mang tính minh họa; adapter thật phải theo SDK/driver được dự án lựa chọn.

## 6. Domain Entity không chọn database hoặc email provider

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED";

export type CourseSnapshot = Readonly<{
  id: string;
  title: string;
  ownerEmail: string;
  status: CourseStatus;
}>;

export type PublishedCourseNotice = Readonly<{
  courseId: string;
  courseTitle: string;
  recipientEmail: string;
}>;

export class Course {
  constructor(private readonly state: CourseSnapshot) {
    if (!state.id.trim() ||
        !state.title.trim() ||
        !state.ownerEmail.trim() ||
        (state.status !== "DRAFT" &&
         state.status !== "PUBLISHED")) {
      throw new Error("INVALID_COURSE");
    }
  }

  publishedNotice(): PublishedCourseNotice | null {
    if (this.state.status !== "PUBLISHED") return null;

    return Object.freeze({
      courseId: this.state.id,
      courseTitle: this.state.title,
      recipientEmail: this.state.ownerEmail
    });
  }
}
~~~

Entity kiểm soát điều kiện “chỉ thông báo khóa học đã công bố”. Nó không cần biết SQL row, SMTP envelope, HTTP headers, JSON hay cấu hình runtime.

Trong hệ thống thực, Course có thể quản lý thêm bất biến công bố, phiên bản, lịch sử và chủ sở hữu. Bài giới hạn trạng thái để tập trung vào cách **lắp ghép dependency**, không áp đặt ranh giới Aggregate cho mọi hệ thống.

## 7. Ports do Application sở hữu

~~~typescript
// application/ports/NotificationPorts.ts
import { Course } from "../../domain/Course";

export interface CourseReader {
  findById(courseId: string): Promise<Course | null>;
}

export type CourseNoticeCommand = Readonly<{
  deliveryId: string;
  courseId: string;
  courseTitle: string;
  recipientEmail: string;
}>;

export type NoticeQueueOutcome =
  | Readonly<{ kind: "ACCEPTED"; receiptId: string }>
  | Readonly<{
      kind: "THROTTLED";
      retryAfterSeconds?: number;
    }>
  | Readonly<{ kind: "INVALID_RECIPIENT" }>
  | Readonly<{ kind: "UNKNOWN" }>;

export interface CourseNoticeSender {
  queueCoursePublished(
    command: CourseNoticeCommand
  ): Promise<NoticeQueueOutcome>;
}
~~~

Hai port **không biết** cách SQL được thực hiện hoặc SMTP/HTTP trả mã nào. Một adapter khác chỉ cần bảo đảm cùng ý nghĩa contract; không nhất thiết có cùng thư viện.

**Không đưa các tham số công nghệ vào port:**

~~~typescript
// PHẢN VÍ DỤ
interface CourseNoticeSenderBad {
  send(
    smtpHost: string,
    httpUrl: string,
    sdkConfig: unknown,
    sqlTransaction: unknown
  ): Promise<unknown>;
}
~~~

Port nên chỉ hỏi **khả năng Use Case cần**, không bắt Use Case truyền cách thực thi của adapter.

## 8. Use Case không biết implementation đang được bind

~~~typescript
// application/NotifyCourseOwner.ts
import {
  CourseReader,
  CourseNoticeSender
} from "./ports/NotificationPorts";

export type NotifyCourseOwnerInput = Readonly<{
  courseId: string;
  deliveryId: string;
}>;

export type NotifyCourseOwnerResult =
  | Readonly<{ kind: "QUEUED"; receiptId: string }>
  | Readonly<{
      kind: "SKIPPED";
      reason: "INVALID_INPUT" | "NOT_FOUND" | "NOT_PUBLISHED";
    }>
  | Readonly<{ kind: "RETRY"; retryAfterSeconds?: number }>
  | Readonly<{ kind: "FAILED"; reason: "INVALID_RECIPIENT" }>
  | Readonly<{ kind: "RECONCILE" }>;

export class NotifyCourseOwner {
  constructor(
    private readonly courses: CourseReader,
    private readonly notices: CourseNoticeSender
  ) {}

  async execute(
    input: NotifyCourseOwnerInput
  ): Promise<NotifyCourseOwnerResult> {
    if (typeof input.courseId !== "string" ||
        !input.courseId.trim() ||
        typeof input.deliveryId !== "string" ||
        !input.deliveryId.trim()) {
      return { kind: "SKIPPED", reason: "INVALID_INPUT" };
    }

    const course = await this.courses.findById(input.courseId);
    if (course === null) {
      return { kind: "SKIPPED", reason: "NOT_FOUND" };
    }

    const details = course.publishedNotice();
    if (details === null) {
      return { kind: "SKIPPED", reason: "NOT_PUBLISHED" };
    }

    const outcome = await this.notices.queueCoursePublished({
      deliveryId: input.deliveryId,
      ...details
    });

    switch (outcome.kind) {
      case "ACCEPTED":
        return { kind: "QUEUED", receiptId: outcome.receiptId };
      case "THROTTLED":
        return {
          kind: "RETRY",
          retryAfterSeconds: outcome.retryAfterSeconds
        };
      case "INVALID_RECIPIENT":
        return { kind: "FAILED", reason: "INVALID_RECIPIENT" };
      case "UNKNOWN":
        return { kind: "RECONCILE" };
    }
  }
}
~~~

Không có `process.env`, `if (provider === ...)` hoặc `new SqlCourseReader()`. Dù bật backend nào, Use Case vẫn xử lý bốn loại kết quả đã định nghĩa.

**Không đồng nhất QUEUED với DELIVERED.** HTTP service/SMTP server có thể xác nhận đã nhận để xử lý, trong khi thư đến hộp thư còn phụ thuộc giai đoạn khác. Nếu Use Case cần xác minh delivery, thiết kế port khác và workflow theo trạng thái.

## 9. Adapter số 1 của CourseReader: SQL

~~~typescript
// adapters/persistence/SqlCourseReader.ts
import { Course, CourseSnapshot }
  from "../../domain/Course";
import { CourseReader }
  from "../../application/ports/NotificationPorts";

export interface DbClient {
  oneOrNone(
    query: string,
    params: readonly unknown[]
  ): Promise<unknown | null>;
  close(): Promise<void>;
}

function parseCourseRow(raw: unknown): CourseSnapshot {
  if (raw === null || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new Error("INVALID_PERSISTED_COURSE");
  }

  const row = raw as Record<string, unknown>;
  if (typeof row.course_id !== "string" ||
      typeof row.title !== "string" ||
      typeof row.owner_email !== "string" ||
      (row.publication_state !== "DRAFT" &&
       row.publication_state !== "PUBLISHED")) {
    throw new Error("INVALID_PERSISTED_COURSE");
  }

  return {
    id: row.course_id,
    title: row.title,
    ownerEmail: row.owner_email,
    status: row.publication_state
  };
}

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: DbClient) {}

  async findById(courseId: string): Promise<Course | null> {
    const raw = await this.db.oneOrNone(
      "SELECT course_id, title, owner_email, publication_state " +
      "FROM courses WHERE course_id = $1",
      [courseId]
    );

    return raw === null
      ? null
      : new Course(parseCourseRow(raw));
  }
}
~~~

SQL adapter quản lý ánh xạ dữ liệu từ database. Nó không tự quyết định gửi mail bằng HTTP hay SMTP; việc **bind** thuộc composition root.

Mặc dù `DbClient` có method `close()`, **SqlCourseReader không tự đóng connection sau mỗi query**. Pool/client dùng chung được tạo và đóng ở nơi sở hữu vòng đời resource, thường là Composition Root hoặc container scope.

## 10. Adapter số 2 của CourseReader: in-memory

~~~typescript
// adapters/inmemory/InMemoryCourseReader.ts
import { Course, CourseSnapshot }
  from "../../domain/Course";
import { CourseReader }
  from "../../application/ports/NotificationPorts";

export class InMemoryCourseReader implements CourseReader {
  private readonly records: Map<string, CourseSnapshot>;

  constructor(seed: readonly CourseSnapshot[]) {
    this.records = new Map(
      seed.map(item => [item.id, { ...item }])
    );
  }

  async findById(courseId: string): Promise<Course | null> {
    const row = this.records.get(courseId);
    return row ? new Course({ ...row }) : null;
  }
}
~~~

Bản này hữu ích trong unit/integration-lite tests hoặc demo offline. Nó không phải persistence thực: process restart sẽ mất state, không có constraint, isolation hay quyền truy cập DB.

**Production guard quan trọng:** không được vì thiếu database URL mà âm thầm fallback sang in-memory rồi tiếp tục chạy production. Lỗi cấu hình phải **fail fast**, giúp hệ thống không tạo thành công giả.

Nếu cần fake cho unit test, thông thường có thể truyền một object literal triển khai `CourseReader`; không cần Composition Root đầy đủ cho mọi unit test.

## 11. HTTP adapter cho CourseNoticeSender

Để tránh gắn vào một provider cụ thể, ví dụ dùng interface transport kỹ thuật **chỉ ở adapter**:

~~~typescript
// adapters/notices/HttpAnnouncementSender.ts
import {
  CourseNoticeCommand,
  CourseNoticeSender,
  NoticeQueueOutcome
} from "../../application/ports/NotificationPorts";

export interface JsonHttpClient {
  post(
    url: string,
    body: unknown,
    token: string,
    timeoutMs: number
  ): Promise<{ statusCode: number; body: unknown }>;
}

function asRecord(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== "object" ||
      Array.isArray(value)) {
    throw new Error("INVALID_NOTIFICATION_PROVIDER_RESPONSE");
  }
  return value as Record<string, unknown>;
}

export class HttpAnnouncementSender
  implements CourseNoticeSender {
  constructor(
    private readonly http: JsonHttpClient,
    private readonly endpoint: string,
    private readonly token: string,
    private readonly timeoutMs: number
  ) {}

  async queueCoursePublished(
    command: CourseNoticeCommand
  ): Promise<NoticeQueueOutcome> {
    // Ví dụ giao thức provider GIẢ ĐỊNH.
    const result = await this.http.post(
      this.endpoint,
      {
        operation: "course_published",
        delivery_key: command.deliveryId,
        course_id: command.courseId,
        title: command.courseTitle,
        recipient: command.recipientEmail
      },
      this.token,
      this.timeoutMs
    );

    if (result.statusCode === 202) {
      const row = asRecord(result.body);
      if (typeof row.receipt_id !== "string" ||
          !row.receipt_id.trim()) {
        throw new Error("INVALID_NOTIFICATION_PROVIDER_RECEIPT");
      }
      return { kind: "ACCEPTED", receiptId: row.receipt_id };
    }

    if (result.statusCode === 429) {
      // Chỉ khi provider cam kết 429 nghĩa là từ chối request.
      return { kind: "THROTTLED" };
    }

    if (result.statusCode === 422) {
      const row = asRecord(result.body);
      if (row.code === "invalid_recipient") {
        return { kind: "INVALID_RECIPIENT" };
      }
    }

    // Những lỗi không được nhận diện không được đoán bừa.
    throw new Error("UNMAPPED_NOTIFICATION_PROVIDER_RESULT");
  }
}
~~~

**Giới hạn được cố ý nêu rõ:** `202`, `429`, `422` và response fields là một **hợp đồng nhà cung cấp giả định**, không phải chuẩn chung của mọi API. Phải kiểm tra tài liệu provider thật, đặc biệt HTTP 429 có chắc nghĩa “chưa nhận request” không.

Nếu `JsonHttpClient.post()` timeout sau khi gửi request, outcome có thể **chưa xác định**. Tầng tích hợp thấp hơn có thể phân loại exception rõ, rồi adapter trả `UNKNOWN`; không nên catch mọi exception thành `INVALID_RECIPIENT`. Retry cần idempotency thực tế, không chỉ có `delivery_key` trong JSON.

**Composition Root không chứa các nhánh xử lý provider status.** Translator/adapter sở hữu việc đó. Root chỉ chọn và cấu hình adapter.

## 12. SMTP adapter cũng thực hiện cùng port

Một SMTP transport khác có request, credentials, lifecycle và lỗi riêng. Nó vẫn triển khai cùng hợp đồng hướng vào Application.

~~~typescript
// adapters/notices/SmtpAnnouncementSender.ts
import {
  CourseNoticeCommand,
  CourseNoticeSender,
  NoticeQueueOutcome
} from "../../application/ports/NotificationPorts";

export interface SmtpTransport {
  send(
    request: Readonly<{
      from: string;
      to: string;
      subject: string;
      text: string;
      messageKey: string;
    }>
  ): Promise<Readonly<{
    accepted: boolean;
    receiptId?: string;
  }>>;

  close(): Promise<void>;
}

export class SmtpAnnouncementSender
  implements CourseNoticeSender {
  constructor(
    private readonly transport: SmtpTransport,
    private readonly fromAddress: string
  ) {}

  async queueCoursePublished(
    command: CourseNoticeCommand
  ): Promise<NoticeQueueOutcome> {
    const response = await this.transport.send({
      from: this.fromAddress,
      to: command.recipientEmail,
      subject: "Khóa học đã công bố",
      text: "Khóa học " + command.courseTitle +
        " hiện đã công bố.",
      messageKey: command.deliveryId
    });

    if (response.accepted &&
        typeof response.receiptId === "string" &&
        response.receiptId.trim()) {
      return {
        kind: "ACCEPTED",
        receiptId: response.receiptId
      };
    }

    // Thực tế phải map SMTP reject/timeout/unknown riêng.
    // Không biết chắc -> không tuyên bố đã gửi thành công.
    return { kind: "UNKNOWN" };
  }
}
~~~

Với SMTP, việc transport **accepted** thường chỉ là đã chấp nhận message để xử lý, không đồng nghĩa người nhận đã đọc. Các cơ chế nhận diện duplicate/timeout cũng khác provider HTTP; cùng một port chỉ phù hợp nếu hai implementation **có thể đáp ứng cùng contract**.

Đừng dùng SMTP adapter chỉ vì class có cùng method `queueCoursePublished()` mà bỏ qua các bảo đảm, lỗi hoặc giới hạn thật.

## 13. Cấu hình có kiểu: discriminated unions thay vì chuỗi tùy ý

Một bước quan trọng trong wiring là biểu diễn **các lựa chọn hợp lệ** trong cấu hình.

~~~typescript
// main/AppConfig.ts
import { CourseSnapshot } from "../domain/Course";

export type PersistenceConfig =
  | Readonly<{
      kind: "postgres";
      connectionString: string;
    }>
  | Readonly<{
      kind: "memory";
      seed: readonly CourseSnapshot[];
    }>;

export type NotificationConfig =
  | Readonly<{
      kind: "http";
      endpoint: string;
      token: string;
      timeoutMs: number;
    }>
  | Readonly<{
      kind: "smtp";
      host: string;
      port: number;
      username: string;
      password: string;
      fromAddress: string;
    }>;

export type AppConfig = Readonly<{
  mode: "production" | "development" | "test";
  persistence: PersistenceConfig;
  notification: NotificationConfig;
}>;
~~~

Ưu điểm:

- Compiler phân biệt mỗi lựa chọn bằng `kind`.
- Không cần đọc `connectionString` trên `memory` hoặc `smtpHost` trên `http`.
- Cấu hình sai có thể bị từ chối ngay ở bước parse/validate.
- Dùng `switch(kind)` với `never` giúp bổ sung implementation mới mà không quên case.
- Tránh các cặp booleans khó hiểu như `usePostgres + useMemory + useSmtp + useHttp` đồng thời bật.

**TypeScript type không xác thực runtime config.** Giá trị lấy từ env, CLI, secret manager hoặc JSON luôn cần parse/validate trước khi ép thành `AppConfig`. Viết `process.env as unknown as AppConfig` chỉ che lỗi cấu hình.

## 14. Validate cấu hình và từ chối khởi động sai

~~~typescript
// main/validateConfig.ts
import { AppConfig } from "./AppConfig";

export function validateAppConfig(config: AppConfig): void {
  if (config.mode === "production" &&
      config.persistence.kind !== "postgres") {
    throw new Error("PRODUCTION_REQUIRES_DURABLE_PERSISTENCE");
  }

  if (config.persistence.kind === "postgres" &&
      !config.persistence.connectionString.trim()) {
    throw new Error("DATABASE_CONNECTION_STRING_REQUIRED");
  }

  if (config.notification.kind === "http") {
    const url = new URL(config.notification.endpoint);
    if (url.protocol !== "https:" ||
        url.username || url.password || url.hash) {
      throw new Error("INVALID_NOTIFICATION_ENDPOINT");
    }

    if (!config.notification.token.trim() ||
        !Number.isSafeInteger(config.notification.timeoutMs) ||
        config.notification.timeoutMs <= 0 ||
        config.notification.timeoutMs > 60_000) {
      throw new Error("INVALID_HTTP_NOTIFICATION_SETTINGS");
    }
  }

  if (config.notification.kind === "smtp") {
    if (!config.notification.host.trim() ||
        !Number.isSafeInteger(config.notification.port) ||
        config.notification.port < 1 ||
        config.notification.port > 65_535 ||
        !config.notification.fromAddress.trim() ||
        !config.notification.username.trim() ||
        !config.notification.password) {
      throw new Error("INVALID_SMTP_SETTINGS");
    }
  }
}
~~~

Validator trên là **bước sau khi parse** config thành discriminated union thật. Lưu ý:

- Kiểm tra secret rỗng ở bootstrap; không in token/password vào exception.
- Trong production, có thể cần allowlist host, TLS validation, port policy, certificate pinning phù hợp và kiểm tra network ở health/ready check.
- `memory` được cho phép trong development/test nhưng bị cấm ở production.
- Không mặc định “nếu không có token HTTP thì tự chuyển sang SMTP”, trừ khi đó là **yêu cầu đã được thiết kế và kiểm thử**.

### Runtime config parse: không làm giả kiểu

Một parser cần đọc biến môi trường, xác nhận discriminator và **từng trường của nhánh** trước khi trả `AppConfig`:

~~~typescript
// Pseudocode minh họa bước parse; không ép env thành AppConfig.
function readRawConfig(env: Record<string, string | undefined>) {
  return {
    mode: env.APP_MODE,
    persistenceKind: env.PERSISTENCE_KIND,
    notificationKind: env.NOTIFICATION_KIND
    // Các trường còn lại được lấy và validate theo kind.
  };
}
~~~

Có thể dùng schema validator phù hợp dự án hoặc parser thuần. **Không log toàn bộ raw config** vì có thể chứa secrets.

## 15. Factory chọn đúng một implementation cho mỗi port

Composition Root có thể ủy quyền phần tạo adapter cho những factory **ở tầng main/infrastructure**, nhưng factory đó không được chuyển vào Use Case.

~~~typescript
// main/AdapterFactories.ts
import { CourseReader, CourseNoticeSender }
  from "../application/ports/NotificationPorts";
import { PersistenceConfig, NotificationConfig }
  from "./AppConfig";
import { DbClient, SqlCourseReader }
  from "../adapters/persistence/SqlCourseReader";
import { InMemoryCourseReader }
  from "../adapters/inmemory/InMemoryCourseReader";
import {
  HttpAnnouncementSender, JsonHttpClient
} from "../adapters/notices/HttpAnnouncementSender";
import {
  SmtpAnnouncementSender, SmtpTransport
} from "../adapters/notices/SmtpAnnouncementSender";

export type Closeable = Readonly<{
  close(): Promise<void>;
}>;

export interface BootstrapDrivers {
  connectPostgres(connectionString: string): Promise<DbClient>;
  createJsonHttpClient(): JsonHttpClient;
  connectSmtp(config: Extract<
    NotificationConfig, { kind: "smtp" }
  >): Promise<SmtpTransport>;
}

function unreachable(value: never): never {
  throw new Error("UNHANDLED_CONFIG_BRANCH: " + value);
}

export async function bindCourseReader(
  config: PersistenceConfig,
  drivers: BootstrapDrivers,
  owned: Closeable[]
): Promise<CourseReader> {
  switch (config.kind) {
    case "postgres": {
      const db = await drivers.connectPostgres(
        config.connectionString
      );
      owned.push(db);
      return new SqlCourseReader(db);
    }
    case "memory":
      return new InMemoryCourseReader(config.seed);
    default:
      return unreachable(config);
  }
}

export async function bindNoticeSender(
  config: NotificationConfig,
  drivers: BootstrapDrivers,
  owned: Closeable[]
): Promise<CourseNoticeSender> {
  switch (config.kind) {
    case "http":
      return new HttpAnnouncementSender(
        drivers.createJsonHttpClient(),
        config.endpoint,
        config.token,
        config.timeoutMs
      );
    case "smtp": {
      const transport = await drivers.connectSmtp(config);
      owned.push(transport);
      return new SmtpAnnouncementSender(
        transport,
        config.fromAddress
      );
    }
    default:
      return unreachable(config);
  }
}
~~~

Đây là **binding tường minh**:

- `postgres` khởi tạo `SqlCourseReader`.
- `memory` khởi tạo `InMemoryCourseReader`.
- `http` khởi tạo `HttpAnnouncementSender`.
- `smtp` khởi tạo `SmtpAnnouncementSender`.

Cùng một giao diện port được dùng cho cả hai lựa chọn. Không dùng reflection để tự tìm lớp theo string tùy ý; không quét cả thư mục adapter để tìm “implementation đầu tiên”; không dùng một global container vô danh.

**Ownership của resource:** DbClient và SMTP transport được thêm vào `owned` ngay sau khi tạo thành công để root có thể đóng khi khởi động lỗi hoặc shutdown. HTTP client factory trong ví dụ không cần đóng; nếu HTTP client thực có connection pool cần đóng, driver contract cũng phải thể hiện `close()`.

## 16. Composition Root lắp ghép và quản lý resource

~~~typescript
// main/createApplication.ts
import { NotifyCourseOwner }
  from "../application/NotifyCourseOwner";
import { AppConfig } from "./AppConfig";
import { validateAppConfig } from "./validateConfig";
import {
  BootstrapDrivers, Closeable,
  bindCourseReader, bindNoticeSender
} from "./AdapterFactories";

export type ApplicationRuntime = Readonly<{
  notifyCourseOwner: NotifyCourseOwner;
  close(): Promise<void>;
}>;

async function closeReverse(resources: Closeable[]): Promise<void> {
  const failures: unknown[] = [];

  for (const resource of [...resources].reverse()) {
    try {
      await resource.close();
    } catch (error) {
      failures.push(error);
    }
  }

  if (failures.length > 0) {
    throw new Error("APPLICATION_SHUTDOWN_FAILED");
  }
}

export async function createApplication(
  config: AppConfig,
  drivers: BootstrapDrivers
): Promise<ApplicationRuntime> {
  validateAppConfig(config);

  const owned: Closeable[] = [];
  try {
    const reader = await bindCourseReader(
      config.persistence, drivers, owned
    );

    const sender = await bindNoticeSender(
      config.notification, drivers, owned
    );

    const notifyCourseOwner = new NotifyCourseOwner(
      reader, sender
    );

    return {
      notifyCourseOwner,
      close: () => closeReverse(owned)
    };
  } catch (error) {
    try {
      await closeReverse(owned);
    } catch {
      // Production phải log cả lỗi cleanup mà không làm
      // mất nguyên nhân khởi động ban đầu.
    }
    throw error;
  }
}
~~~

Đây là **mã wiring mẫu**, không phải một server đầy đủ. Entrypoint ngoài cùng sẽ load/parse cấu hình, tạo drivers và gọi:

~~~typescript
// main/startWorker.ts — bootstrap minh họa
const config = parseAndValidateEnvironment(process.env);
const drivers = createRealDrivers();

const app = await createApplication(config, drivers);

try {
  await runOutboxWorker({
    handleCoursePublished: event =>
      app.notifyCourseOwner.execute({
        courseId: event.courseId,
        deliveryId: event.deliveryId
      })
  });
} finally {
  await app.close();
}
~~~

Hàm `parseAndValidateEnvironment`, `createRealDrivers` và `runOutboxWorker` là ví dụ về entrypoint/framework-specific integration; không có tuyên bố chúng là API có sẵn. **Worker phải có quy tắc riêng cho QUEUED/RETRY/FAILED/RECONCILE**, không ack tất cả kết quả như nhau.

**Vòng đời thực tế:** phải ngừng nhận công việc mới, hoàn thành hoặc hủy công việc đang chạy theo policy, rồi mới đóng DB pool/SMTP transport. Không đóng resource ngay khi một job kết thúc nếu nó thuộc scope toàn process.

## 17. Tại sao nên chọn implementation trước khi chạy Use Case?

Nếu binding được xác định tại bootstrap, mọi lần thực thi của Use Case có **một tập phụ thuộc rõ ràng**. Điều này:

- Làm cấu hình production có thể tái hiện.
- Cho phép kiểm tra mọi dependency cần thiết trước khi nhận traffic.
- Giảm logic if/else trong Use Case.
- Dễ test chính xác object graph theo từng cấu hình.
- Dễ quan sát adapter nào đang được dùng.
- Tránh tạo pool/client mới cho mỗi request.
- Giảm nguy cơ fallback sang fake/unsafe provider do một lỗi tạm thời.

Tuy nhiên, không phải mọi lựa chọn đều bất biến trong suốt vòng đời process. Nếu có **routing theo tenant, feature rollout hoặc khu vực**, selection có thể diễn ra ở runtime — nhưng vẫn nên được đóng gói ở **một adapter/router cụ thể thuộc vòng ngoài**, có quy tắc định danh, giám sát và fail-safe rõ ràng. Đừng đưa `switch(provider)` sang Domain.

**Bảo đảm đặt trước tiên:** cấu hình cho một công việc có side effect nên ổn định trong ít nhất phạm vi cần để retry/đối soát; đổi provider giữa các lần retry có thể gây gửi trùng dù mỗi provider riêng lẻ hỗ trợ idempotency.

## 18. Hai implementation cùng một port nhưng phục vụ hai vai trò

Không phải mọi trường hợp nhiều implementation đều là lựa chọn **hoặc A hoặc B**. Một hệ thống có thể cần **cả hai**:

- Query màn hình danh mục khóa học đọc từ replica để giảm tải.
- Use Case quản trị cần đọc từ primary để có dữ liệu mới nhất trước khi quyết định ghi.
- Job xử lý khối lượng lớn dùng một adapter batch.
- Request đồng bộ dùng một adapter có giới hạn latency riêng.

Nếu cả hai implement `CourseReader`, đăng ký một token mơ hồ như `"CourseReader"` hai lần có thể dẫn đến ghi đè im lặng hoặc lỗi resolve tùy container.

**Cách 1 — Bind theo vai trò rõ ràng ở Composition Root:**

~~~typescript
// main/RoleBindings.ts — ví dụ minh họa.
import { CourseReader } from
  "../application/ports/NotificationPorts";

export type CourseReadBindings = Readonly<{
  publicCatalogReader: CourseReader;
  commandValidationReader: CourseReader;
}>;

export function buildCourseReadBindings(
  replicaDb: DbClient,
  primaryDb: DbClient
): CourseReadBindings {
  return {
    publicCatalogReader: new SqlCourseReader(replicaDb),
    commandValidationReader: new SqlCourseReader(primaryDb)
  };
}
~~~

Một Use Case xem danh mục và một Use Case kiểm tra điều kiện thay đổi khóa học có thể được tiêm **hai instance khác nhau** cùng implement một interface.

**Cách 2 — Tách port theo nhu cầu consumer:**

~~~typescript
interface PublishedCourseCatalogReader {
  listPublished(query: CatalogQuery): Promise<CatalogPage>;
}

interface CourseForCommandReader {
  loadForModification(
    courseId: string
  ): Promise<LoadedCourseWithVersion | null>;
}
~~~

Nếu hai consumer đòi **bảo đảm khác nhau**, ví dụ query eventual-consistent và đọc để cập nhật cần version, việc tách port thường tốt hơn dùng chung một interface quá rộng với flag `readMode: "STRONG" | "EVENTUAL"` ở mọi phương thức.

**Không tự biến primary/replica thành tùy chọn của Domain.** Nó là chính sách hạ tầng hoặc yêu cầu consistency đã được biểu diễn trong contract Application, không phải lựa chọn tên database do Entity thực hiện.

### Rủi ro replication lag

Một replica có thể chậm hơn primary. Nếu Use Case vừa ghi Course rồi phải kiểm tra trạng thái đã ghi, đọc replica có thể cho dữ liệu cũ. Chọn đúng binding theo **yêu cầu nhất quán**, không theo tiêu chí “replica rẻ hơn” cho mọi lượt đọc.

## 19. Qualifier trong DI container: đặt tên theo trách nhiệm

Nhiều DI container cho phép đăng ký theo **qualifier/name/token**. Các tên như `"primary"`, `"replica"`, `"email-primary"` có thể cần thiết ở tầng wiring, nhưng nên tránh để Use Case gọi:

~~~typescript
// PHẢN VÍ DỤ: Use Case phải biết tên implementation.
const reader = container.get<CourseReader>("replicaCourseReader");
~~~

Tốt hơn:

~~~typescript
// Wiring minh họa với token ở tầng main.
const TOKENS = {
  publicCourseReader: Symbol("publicCourseReader"),
  commandCourseReader: Symbol("commandCourseReader")
};

// Container bind TOKENS.publicCourseReader -> SqlCourseReader(replica)
// Container bind TOKENS.commandCourseReader -> SqlCourseReader(primary)

// Use Case nhận trực tiếp instance/interface qua constructor,
// không yêu cầu tự resolve token.
~~~

Một điểm TypeScript đặc biệt: **interface không tồn tại ở runtime** sau khi biên dịch. Framework DI dựa trên token/decorator cần token cụ thể; không thể giả định chỉ ghi tên interface trong source là đủ để container tự phân biệt.

### Không trộn qualifier bên ngoài vào chính sách

Nếu một Use Case cần reader có bảo đảm mạnh, hãy định nghĩa rõ capability/contract hoặc cung cấp đúng implementation tại Root. Không thêm `"readFromReplica"` vào Result hay Domain Entity chỉ để giải quyết một quyết định wiring.

## 20. Manual Composition và DI container đều hợp lệ

Có hai lối tổ chức phổ biến:

**Manual Composition** là tạo object graph bằng các hàm `new` và factory như ví dụ mục 15–16.

**DI container** đăng ký provider/adapter, quản lý scope và resolve handler. Nó tiện khi graph lớn, có nhiều request-scoped dependencies hoặc framework đã tích hợp.

| Tiêu chí | Manual wiring | DI container |
| --- | --- | --- |
| Nhìn thấy implementation được chọn | Rất rõ qua code | Cần xem binding/config và override |
| Số dependency nhiều | Có thể dài | Có thể gọn nếu có module |
| Scope/lifecycle phức tạp | Phải tự quản lý | Container thường hỗ trợ, nhưng cần cấu hình |
| Lỗi trùng binding | Compiler/logic có thể phát hiện qua cấu trúc | Phụ thuộc container: lỗi, ghi đè hoặc multi-binding |
| Test wiring | Tạo config và fake drivers | Resolve container đã cấu hình, kiểm tra registrations |
| Framework coupling | Root tự viết | Root phụ thuộc container, hợp lệ ở vòng ngoài |
| Service Locator trong Use Case | Không cần | Có nguy cơ nếu container bị tiêm vào lõi |

**Tiêu chí lựa chọn không phải “dự án lớn bắt buộc dùng container”.** Nếu vài factory rõ ràng giúp hiểu toàn bộ graph, không cần thêm công nghệ. Nếu container giảm lượng wiring đáng kể, dùng container **ở Composition Root** vẫn đúng Clean Architecture.

### Không cần “interface cho mọi class”

Port nên tồn tại nơi có một dependency cần đảo ngược hoặc contract cần bảo vệ. Không bắt buộc có `IAppCompositionRoot`, `IServiceRegistrationFactory` hoặc một interface quanh mọi formatter thuần chỉ để đủ mô hình DI.

## 21. Vòng đời dependency: Singleton, Scoped, Transient

Một binding đúng type nhưng sai lifetime vẫn có thể gây lỗi concurrency, rò transaction hoặc rò dữ liệu người dùng.

| Lifetime | Ví dụ phù hợp | Rủi ro khi dùng sai |
| --- | --- | --- |
| **Process/singleton** | Config bất biến, DB pool, HTTP connection pool, stateless service | Không giữ actor, transaction/session, mutable request state |
| **Operation/request scoped** | Auth context, transaction session, Unit of Work, adapter gắn session | Không dùng lại sau khi scope kết thúc |
| **Transient** | Pure mapper nhỏ, object state riêng cho một tác vụ | Tạo quá nhiều resource nếu class nắm connection |

Ví dụ nguy hiểm:

~~~typescript
// PHẢN VÍ DỤ: singleton có state của request hiện hành.
class SharedNoticeContext {
  currentRecipientEmail = "";
  currentTenantId = "";
}
~~~

Hai request đồng thời có thể ghi đè state của nhau, khiến thông báo được gửi sai người. Nếu dùng singleton, nên giữ **dữ liệu bất biến hoặc state được thiết kế concurrency-safe**, không đặt identity của request trong field dùng chung.

### Repository gắn transaction cần scope riêng

~~~mermaid
flowchart TB
    ROOT["Composition Root"] --> POOL["DB Pool<br/>process scoped"]
    ROOT --> WORKER["Worker"]
    WORKER --> TX["Transaction Runner"]
    TX --> SESSION["Sql Session<br/>operation scoped"]
    SESSION --> R1["CourseRepository(session)"]
    SESSION --> R2["EnrollmentRepository(session)"]
    SESSION --> R3["OutboxWriter(session)"]
    R1 --> UC["EnrollLearner Use Case"]
    R2 --> UC
    R3 --> UC
~~~

Trong thực thi thật, runner tạo session rồi factory dựng các adapter/Use Case trong cùng scope. **Không** tạo Repository với transaction session một lần ở startup và đưa vào singleton dùng mãi.

## 22. Giao dịch có thể đòi Composition Root tạo graph theo operation

Một Use Case ghi nhiều bảng trong cùng database cần transaction. Root có thể bind một **transactional decorator/factory** làm input handler; bên trong nó tạo các adapter gắn cùng session mỗi lần thực thi.

~~~typescript
// main/transactionWiring.ts — dạng khái niệm.
interface SqlSession {
  execute(sql: string, args: readonly unknown[]): Promise<void>;
}

interface TransactionRunner {
  run<T>(
    action: (session: SqlSession) => Promise<T>
  ): Promise<T>;
}

function createTransactionalHandler<I, O>(
  runner: TransactionRunner,
  makeInner: (session: SqlSession) => {
    execute(input: I): Promise<O>;
  }
): { execute(input: I): Promise<O> } {
  return {
    execute: input => runner.run(async session => {
      const useCase = makeInner(session);
      return useCase.execute(input);
    })
  };
}
~~~

Wiring:

~~~typescript
const enrollHandler = createTransactionalHandler(
  transactionRunner,
  session => new EnrollLearner(
    new SqlCourseRepository(session),
    new SqlEnrollmentRepository(session),
    new SqlOutboxWriter(session),
    ids,
    clock
  )
);
~~~

Đoạn wiring là **minh họa một Use Case khác**, không phải khai báo đã có trong ví dụ `NotifyCourseOwner`. Điểm cần thấy là cả ba adapter ghi **được tạo từ cùng session** ở vòng ngoài. Application không import `SqlSession`.

**Đừng để decorator mở transaction A trong khi adapter vẫn dùng connection B autocommit.** Có wrapper nhưng không chia sẻ transaction sẽ tạo cảm giác nguyên tử giả.

### Kết quả REJECTED có commit không?

Runner kiểu callback thường commit khi Promise resolve, kể cả giá trị `{ kind: "REJECTED" }`. Nếu Use Case phát hiện lỗi **sau khi đã ghi**, phải có rollback signal/rollback-only contract rõ hoặc sắp xếp kiểm tra trước ghi. Một Composition Root tốt không thay thế kiểm thử ngữ nghĩa transaction.

## 23. Runtime routing theo tenant, khu vực hoặc feature flag

Có những hệ thống **phải giữ nhiều implementation hoạt động song song**. Ví dụ một tổ chức chọn provider notification theo khu vực dữ liệu, hoặc chuyển dần từ SMTP sang HTTP.

Cách phù hợp là bind **một Routing Adapter** vào port của Application:

~~~text
NotifyCourseOwner
      │
      ▼
CourseNoticeSender port
      │
      ▼
TenantRoutingNoticeSender (outer adapter)
      ├── Region A → HttpAnnouncementSender
      └── Region B → SmtpAnnouncementSender
~~~

Routing adapter nhận thông tin **đã được xác thực** đủ để chọn provider. Nếu Application contract cần tenantId vì chính sách phân vùng dữ liệu, hãy thêm một **tenant identity có ý nghĩa** vào input/command; không thêm provider class name hoặc SMTP host vào Use Case.

### Trường hợp một event được retry nhiều lần

Nếu lần đầu provider A trả UNKNOWN rồi cấu hình rollout đổi sang B, retry cùng event với provider B có thể tạo **hai thông báo**. Vì vậy một routing design cho tác vụ có side effect cần:

1. **Sticky selection** theo deliveryId hoặc assignment đã lưu.
2. Log/record provider đã được chọn để đối soát.
3. Policy thay provider sau UNKNOWN, không fallback mù.
4. Idempotency contract riêng của từng provider.
5. Giới hạn rollout theo tenant và quan sát accepted/rejected/unknown outcomes.
6. Cơ chế xử lý khi config thay đổi giữa các lần retry.

Đặt quyết định ở một adapter ngoài **không tự động đủ**; phải bảo vệ tính đúng của workflow. Selection “theo request” khác selection “theo một công việc bền vững”.

## 24. Fallback không phải là default an toàn

Một anti-pattern nguy hiểm:

~~~typescript
// PHẢN VÍ DỤ: provider lỗi thì đổi kênh không đối soát.
try {
  return await primarySender.queueCoursePublished(command);
} catch {
  return backupSender.queueCoursePublished(command);
}
~~~

Nếu primary đã nhận message nhưng response bị mất, backup có thể gửi cùng thông báo lần thứ hai. Với thanh toán, cấp quyền hoặc tạo hồ sơ, rủi ro còn nghiêm trọng hơn.

**Chỉ dùng failover tự động khi có bảo đảm:**

- Lỗi được phân loại là request **chưa được primary chấp nhận**, hoặc
- Có idempotency/end-to-end reconciliation đủ để chấp nhận việc chuyển provider, hoặc
- Nghiệp vụ chấp nhận khả năng trùng và có compensation/deduplication thích hợp.

Cấu hình “primary/backup” không đủ để suy ra semantics an toàn. Nếu không chắc, trả UNKNOWN để đối soát.

## 25. Startup phải fail fast nhưng cũng cần quản lý resource đã tạo

Giả sử:

1. Database pool đã mở thành công.
2. Kết nối SMTP thất bại do credential sai.
3. Root dừng khởi động.

Nếu không cleanup, DB pool có thể bị giữ dù ứng dụng chưa nhận một job nào. Đoạn `createApplication()` ở mục 16 thêm resource vào danh sách `owned`, và đóng theo thứ tự ngược khi một bước sau lỗi.

Những tình huống cần kiểm chứng:

- **Resource thiếu:** DB không kết nối, TLS không hợp lệ, SMTP login thất bại.
- **Config không hợp lệ:** fail trước khi tạo resource.
- **Adapter construction lỗi:** đóng những resource đã được tạo.
- **Graceful shutdown:** ngừng nhận request/job, chờ hoặc hủy có policy, đóng resource đúng một lần.
- **Restart:** những Outbox Event chưa ack phải có thể được xử lý lại với deliveryId ổn định.
- **Liveness vs readiness:** process còn sống không nhất thiết đủ điều kiện phục vụ.
- **Readiness:** tùy workload, có thể cần kiểm tra DB, provider hoặc outbox; không nhất thiết gọi provider gửi thử một email.
- **Health check cost:** không tạo một SDK client mới cho mỗi health request.

**Cẩn thận khi throw lỗi cleanup:** Root nên ghi nhận lỗi cleanup nhưng giữ nguyên nguyên nhân startup thất bại. Trong shutdown bình thường, cần báo cáo nếu tài nguyên không đóng được, không chỉ bỏ qua.

## 26. Cấu hình từ môi trường: parse rõ, không dựa vào mặc định nguy hiểm

Một file cấu hình của deployment có thể được biểu diễn về mặt ý tưởng:

~~~yaml
app:
  mode: production
persistence:
  kind: postgres
  connectionStringFromSecret: course-db-url
notification:
  kind: http
  endpoint: https://notice.example.edu/queue
  tokenFromSecret: notice-api-token
  timeoutMs: 5000
~~~

Đây là **cấu hình minh họa**, không phải schema của công cụ triển khai cụ thể. Các trường `connectionStringFromSecret` và `tokenFromSecret` chỉ là tham chiếu để bootstrap lấy secret, không phải đưa thẳng token vào source control.

### Tránh fallback có vẻ tiện lợi

~~~typescript
// PHẢN VÍ DỤ: typo production bị chuyển thành development.
const mode = process.env.APP_MODE || "development";

// PHẢN VÍ DỤ: khi thiếu DB URL thì âm thầm dùng memory.
const persistence = process.env.DB_URL
  ? new SqlCourseReader(db)
  : new InMemoryCourseReader([]);
~~~

Bản đúng cần:

- Nhận diện chính xác các giá trị mode đã cho phép.
- Từ chối discriminator lạ (ví dụ `POSTGRESQLL`).
- Thiếu secret thì fail fast; không tự dùng adapter fake.
- Với production, không cho phép in-memory persistence trong ví dụ.
- Phân biệt các đặc tính an toàn deployment (TLS/secret/tenant scope) với cấu hình không quan trọng.
- Tránh ghi secrets vào log khi thông báo lỗi cấu hình.

**Cấu hình rõ là một phần của kiến trúc**, vì nó xác định implementation thực sự của mỗi port khi triển khai.

## 27. Secrets, quyền và rủi ro khi chọn implementation

Composition Root thường là nơi quản lý API key, database credentials và connection URL. Vì vậy:

- Không truyền API token vào Domain Entity hoặc Use Case input chỉ để adapter hoạt động.
- Không cho HTTP request tự cung cấp `driverClassName`, DB URL hay provider credentials.
- Khi chọn provider theo tenant, danh tính tenant phải được xác thực và map đến cấu hình được phép.
- Sử dụng least privilege cho DB user, SMTP account và HTTP API token.
- Đặt URL allowlist/TLS policy tại bootstrap hoặc adapter; tránh SSRF khi config có thể bị điều khiển.
- Không log toàn bộ `AppConfig` vì có thể chứa password/token.
- Tách cấu hình sandbox/staging/production và ngăn test credentials lọt vào production.
- Nếu hỗ trợ hot reload config, làm rõ vòng đời client cũ/mới và việc retry những job đã phát sinh.
- Hạn chế các bảng đăng ký implementation được dựng từ chuỗi do người dùng bên ngoài cung cấp; không dùng dynamic import tùy ý theo input thiếu kiểm soát.

**Port abstraction không thay thế security boundary.** Một adapter có đúng interface nhưng dùng credentials của tenant khác vẫn là sai nghiêm trọng.

## 28. Kiểm tra wiring: kết quả khác nhau ở biên, chính sách vẫn giống nhau

Một composition test tốt xác minh:

1. Với config A, Root tạo đúng SqlCourseReader và HttpAnnouncementSender.
2. Với config B, Root tạo đúng InMemoryCourseReader và SmtpAnnouncementSender.
3. Use Case nhận các adapter đúng, không tự tạo thêm.
4. Một config production sai bị từ chối trước khi tạo resource.
5. Khi một bước bootstrap lỗi, những resource đã mở được đóng.
6. Không gọi network provider thật trong unit test wiring.
7. Configuration bị thay đổi ở runtime không làm một job chuyển provider vô tình.

Đừng chỉ test các factory riêng mà bỏ qua object graph hoàn chỉnh. Một lỗi wiring như nhầm token/qualifier có thể xảy ra dù mỗi adapter và Use Case đều pass unit tests.

## 29. Unit test Use Case thuần, không cần Composition Root

Use Case ở mục 8 hoàn toàn có thể kiểm thử với fake ports:

~~~typescript
// tests/NotifyCourseOwner.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import {
  NotifyCourseOwner
} from "../application/NotifyCourseOwner";

test("Course DRAFT không gọi sender", async () => {
  let calls = 0;

  const useCase = new NotifyCourseOwner(
    {
      findById: async () => new Course({
        id: "course-1",
        title: "Clean Architecture",
        ownerEmail: "owner@example.edu",
        status: "DRAFT"
      })
    },
    {
      queueCoursePublished: async () => {
        calls++;
        return { kind: "ACCEPTED", receiptId: "receipt-1" };
      }
    }
  );

  const result = await useCase.execute({
    courseId: "course-1",
    deliveryId: "delivery-1"
  });

  assert.deepEqual(result, {
    kind: "SKIPPED", reason: "NOT_PUBLISHED"
  });
  assert.equal(calls, 0);
});

test("PUBLISHED: Use Case dùng port đúng nghĩa", async () => {
  const ids: string[] = [];

  const useCase = new NotifyCourseOwner(
    {
      findById: async () => new Course({
        id: "course-1",
        title: "Clean Architecture",
        ownerEmail: "owner@example.edu",
        status: "PUBLISHED"
      })
    },
    {
      queueCoursePublished: async command => {
        ids.push(command.deliveryId);
        assert.equal(command.recipientEmail, "owner@example.edu");
        return { kind: "ACCEPTED", receiptId: "receipt-1" };
      }
    }
  );

  assert.deepEqual(
    await useCase.execute({
      courseId: "course-1",
      deliveryId: "delivery-1"
    }),
    { kind: "QUEUED", receiptId: "receipt-1" }
  );
  assert.deepEqual(ids, ["delivery-1"]);
});
~~~

Không cần DB, SMTP, HTTP server hoặc DI container. Đây là một dấu hiệu của **phụ thuộc được đảo ngược đúng**. Nhưng test này **không chứng minh Root production bind đúng**; đó là kiểm thử khác.

## 30. Composition test: cấu hình memory + HTTP

Ví dụ kiểm tra wiring qua factory thật với fake drivers:

~~~typescript
// tests/createApplication.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { AppConfig } from "../main/AppConfig";
import {
  BootstrapDrivers
} from "../main/AdapterFactories";
import {
  createApplication
} from "../main/createApplication";

test("chọn memory reader và HTTP sender theo config", async () => {
  const config: AppConfig = {
    mode: "test",
    persistence: {
      kind: "memory",
      seed: [{
        id: "course-1",
        title: "Clean Architecture",
        ownerEmail: "owner@example.edu",
        status: "PUBLISHED"
      }]
    },
    notification: {
      kind: "http",
      endpoint: "https://notice.example.edu/queue",
      token: "test-token",
      timeoutMs: 2000
    }
  };

  const calls: string[] = [];
  const drivers: BootstrapDrivers = {
    connectPostgres: async () => {
      throw new Error("POSTGRES_SHOULD_NOT_BE_CREATED");
    },
    connectSmtp: async () => {
      throw new Error("SMTP_SHOULD_NOT_BE_CREATED");
    },
    createJsonHttpClient: () => ({
      post: async (_url, body) => {
        calls.push("http");
        const payload = body as Record<string, unknown>;
        assert.equal(payload.delivery_key, "delivery-1");
        return {
          statusCode: 202,
          body: { receipt_id: "receipt-1" }
        };
      }
    })
  };

  const app = await createApplication(config, drivers);
  try {
    assert.deepEqual(
      await app.notifyCourseOwner.execute({
        courseId: "course-1",
        deliveryId: "delivery-1"
      }),
      { kind: "QUEUED", receiptId: "receipt-1" }
    );

    assert.deepEqual(calls, ["http"]);
  } finally {
    await app.close();
  }
});
~~~

Test này kiểm tra từ cấu hình đến Use Case, nhưng **không gửi HTTP thật**. Nó phát hiện khi root vô tình chọn SMTP/PostgreSQL thay vì những nhánh được khai báo.

## 31. Test production guard và resource cleanup

### Không bao giờ fallback sang memory trong production

~~~typescript
test("production từ chối memory persistence", async () => {
  const config: AppConfig = {
    mode: "production",
    persistence: { kind: "memory", seed: [] },
    notification: {
      kind: "http",
      endpoint: "https://notice.example.edu/queue",
      token: "test-token",
      timeoutMs: 2000
    }
  };

  let clientsCreated = 0;
  const drivers: BootstrapDrivers = {
    connectPostgres: async () => {
      clientsCreated++;
      throw new Error("SHOULD_NOT_RUN");
    },
    connectSmtp: async () => {
      clientsCreated++;
      throw new Error("SHOULD_NOT_RUN");
    },
    createJsonHttpClient: () => {
      clientsCreated++;
      return {
        post: async () => ({
          statusCode: 202,
          body: { receipt_id: "x" }
        })
      };
    }
  };

  await assert.rejects(
    () => createApplication(config, drivers),
    /PRODUCTION_REQUIRES_DURABLE_PERSISTENCE/
  );

  assert.equal(clientsCreated, 0);
});
~~~

### Bootstrap lỗi phải đóng resource đã tạo

~~~typescript
test("SMTP connection lỗi thì đóng DB đã mở", async () => {
  const events: string[] = [];

  const config: AppConfig = {
    mode: "test",
    persistence: {
      kind: "postgres",
      connectionString: "test-db-url"
    },
    notification: {
      kind: "smtp",
      host: "smtp.example.edu",
      port: 587,
      username: "test-user",
      password: "test-password",
      fromAddress: "no-reply@example.edu"
    }
  };

  const drivers: BootstrapDrivers = {
    connectPostgres: async () => {
      events.push("db-open");
      return {
        oneOrNone: async () => null,
        close: async () => {
          events.push("db-close");
        }
      };
    },
    connectSmtp: async () => {
      events.push("smtp-open-attempt");
      throw new Error("SMTP_CONNECTION_FAILED");
    },
    createJsonHttpClient: () => {
      throw new Error("HTTP_SHOULD_NOT_BE_CREATED");
    }
  };

  await assert.rejects(
    () => createApplication(config, drivers),
    /SMTP_CONNECTION_FAILED/
  );

  assert.deepEqual(events, [
    "db-open",
    "smtp-open-attempt",
    "db-close"
  ]);
});
~~~

Hai test này bảo vệ những lỗi dễ bị bỏ sót khi chỉ viết unit test Use Case: **cấu hình không an toàn** và **rò resource khi bootstrap thất bại**.

### Test matrix có giá trị hơn một happy path

| Persistence | Notice sender | Điều cần bảo vệ |
| --- | --- | --- |
| Memory | HTTP fake | Test wiring nhẹ và Use Case Result |
| Memory | SMTP fake | Chọn đúng transport SMTP |
| PostgreSQL fake client | HTTP fake | Tạo đúng SQL adapter và đóng DB |
| PostgreSQL fake client | SMTP fake | Khởi tạo và dọn hai resource |
| Memory + production | Bất kỳ | Reject trước tạo client |
| Thiếu token HTTP | HTTP | Reject cấu hình rõ |
| SMTP login lỗi sau DB open | SMTP | Cleanup DB và báo lỗi đúng |

Không phải ứng dụng nào cũng cần thử mọi tích Descartes nếu một số tổ hợp bị cấm bởi thiết kế. Nên **ghi rõ ma trận cấu hình hỗ trợ**, test các ranh giới và trường hợp failure có nguy cơ cao.

## 32. Integration tests: loại trừ ảo tưởng từ fake driver

Fake giúp test chọn class và orchestration nhưng không thể xác nhận:

- SQL query thật hoạt động đúng với schema/mapping.
- Pool đóng/mở đúng khi database hoặc mạng lỗi.
- SMTP server chấp nhận message thực với TLS/credentials đúng.
- HTTP service trả response đúng theo contract và chính sách retry.
- Provider có dedupe theo `delivery_key` hay không.
- Replica có lag và ảnh hưởng tính nhất quán không.
- DI container/framework thực sự tạo scope như đã cấu hình không.

Vì vậy cần **integration/contract tests có kiểm soát** ở boundary:

1. Khởi động object graph bằng cấu hình test environment.
2. Gọi endpoint hoặc outbox worker entrypoint thực, không trực tiếp khởi tạo Use Case bỏ qua Root.
3. Dùng database thử nghiệm/schema tương ứng.
4. Dùng SMTP sink hoặc HTTP test server/sandbox, tránh gửi email thực cho học viên.
5. Kiểm tra status mapping, timeout, unknown outcome và retry.
6. Xác minh resource cleanup/shutdown.
7. Kiểm tra logs/correlation không tiết lộ secrets.
8. Xác minh error nếu container đăng ký thiếu/trùng binding.

**Cấm xem fake PostgreSQL là bằng chứng transaction thật**, hoặc fake HTTP 202 là bằng chứng provider production cam kết idempotency.

## 33. Architecture tests cho Composition Root

Một kiến trúc có thể dùng container rất đẹp nhưng vẫn sai chiều import. Quy tắc khái niệm:

~~~text
domain/
  ALLOW: domain/
  FORBID: application/, adapters/, main/, orm/, http/, di_container/

application/
  ALLOW: application/, domain/
  FORBID: adapters/, main/, orm/, http/, di_container/

adapters/
  ALLOW: application ports, domain, SDK/DB driver

main/
  ALLOW: domain/, application/, adapters/, frameworks/
~~~

Có thể thực thi bằng dependency-cruiser, ESLint import restrictions, ArchUnit hoặc công cụ tương đương.

### Thêm hai kiểm tra ngữ nghĩa

**1. No Service Locator in core:** code review chặn lời gọi `container.resolve()` từ Use Case, kể cả khi container không được import trực tiếp mà được truyền qua interface mơ hồ.

**2. No environment branching in core:** Use Case không đọc `process.env.NOTIFIER_KIND`, không tự switch theo PostgreSQL/SMTP, không nhận raw credentials chỉ để dựng adapter.

**Một Composition Root “đúng” là vị trí duy nhất lắp ghép hạ tầng cho luồng đó**, không phải bất kỳ file nào có hậu tố `*Module`.

## 34. Chống configuration drift giữa các môi trường

Một hệ thống có thể được test với PostgreSQL + HTTP nhưng production lại cấu hình SMTP + memory do copy/paste sai. Vì thế nên:

- Có **schema cấu hình được version hóa**.
- Khai báo rõ các tổ hợp được phép theo environment.
- Kiểm tra biến bắt buộc và fail fast trong startup.
- Dùng deployment validation/CI với secret references thử, không tiết lộ giá trị.
- Log **tên implementation an toàn** đã được chọn, không log credential.
- Có readiness check cho resource quan trọng.
- Ghim version SDK/driver, quản lý migration và rollback plan.
- Theo dõi metric theo adapter/provider, latency, error và unknown outcome.
- Đánh dấu rõ canary selection và sticky routing khi có side effect.
- Định nghĩa policy reconfiguration/hot reload, không tráo client khi một transaction/job đang chạy.

Ví dụ log không nhạy cảm:

~~~json
{
  "event": "composition.ready",
  "persistence": "postgres",
  "notification": "http",
  "mode": "production"
}
~~~

Không ghi connection string, DB password, API key, request headers hoặc email người học vào startup log.

## 35. Refactor từ khởi tạo adapter rải rác sang Root rõ ràng

Một dự án cũ có thể tạo `new SqlCourseReader()` ở Controller A, `new SmtpAnnouncementSender()` ở Worker B, và đọc environment trong một Use Case khác.

Lộ trình tăng dần:

1. **Khoanh vùng entry points**: HTTP, worker, CLI, scheduled jobs.
2. **Liệt kê dependency thực** của mỗi Use Case và nơi concrete adapter đang được tạo.
3. **Xác nhận port thuộc Application**; loại ORM/SDK types khỏi lõi.
4. **Tập trung config parsing/validation** tại bootstrap; không rải environment reads.
5. **Trích factory theo capability** như `bindCourseReader` và `bindNoticeSender`, không tạo generic factory cho mọi class.
6. **Chỉ định lifetime rõ** cho pool, transaction, request context, stateless Use Case.
7. **Chuyển từng entry point** sang root dùng chung, giữ unit/contract tests hiện có.
8. **Chặn fallback unsafe**: thiếu DB URL không tự chuyển memory.
9. **Viết composition tests** cho các cấu hình thực sự hỗ trợ.
10. **Thêm cleanup và startup error policy**.
11. **Kiểm tra multi-binding/qualifier** nếu nhiều instance cùng port.
12. **Đặt architecture rules** và theo dõi wiring được chọn lúc startup.

~~~mermaid
flowchart LR
    OLD["Adapter khởi tạo rải rác"] --> PORT["Ports consumer-owned"]
    PORT --> CONFIG["Config schema + validation"]
    CONFIG --> FACTORY["Explicit binding factories"]
    FACTORY --> ROOT["Composition Root"]
    ROOT --> GRAPH["Use Case / Adapter graph"]
    GRAPH --> TESTS["Unit + Composition + Integration tests"]
    TESTS --> RULES["Architecture rules + monitoring"]
~~~

Không cần viết lại mọi business logic hoặc đổi framework để có Composition Root. Giá trị đến từ việc **tập trung quyết định tạo và nối dependency, minh bạch khi có nhiều lựa chọn**.

## 36. Anti-pattern và cách sửa

| Dấu hiệu | Vì sao có hại | Hướng sửa |
| --- | --- | --- |
| Use Case tự `new SqlCourseReader()` | Application import concrete adapter | Inject port, tạo implementation ở root |
| Use Case đọc `process.env` để chọn SMTP | Chính sách gắn deployment | Config parse và binding tại bootstrap |
| Controller A tạo pool riêng, Worker B tạo pool riêng không có chủ đích | Tài nguyên phân tán, khó shutdown | Root quản lý lifetime |
| Container được tiêm vào mọi Use Case | Service Locator, dependency ẩn | Constructor injection |
| Hai implementation cùng token bị ghi đè | Binding mơ hồ | Qualifier/role rõ, kiểm tra duplicate |
| Chọn adapter bằng reflection từ chuỗi người dùng | Injection/cấu hình khó kiểm soát | Enum/discriminated config, switch exhaustiveness |
| Thiếu DB URL thì dùng in-memory | Mất dữ liệu/ảo tưởng thành công | Production fail fast |
| SMTP lỗi thì tự đổi HTTP sau timeout | Có thể gửi trùng | Idempotency/reconciliation policy |
| ORM session singleton | Rò transaction, lỗi concurrency | Session operation scoped |
| Request context dùng trong singleton mutable field | Rò dữ liệu tenant | State theo request hoặc immutable input |
| Root chứa logic “Course đủ điều kiện công bố?” | Business policy sai tầng | Domain/Use Case |
| Adapter trả ProviderResponse ra Application | Coupling SDK | Port outcome theo nhu cầu |
| Container module import vào Domain | Sai Dependency Rule | DI container chỉ ở vòng ngoài |
| Không cleanup khi startup lỗi | Leak pool/connection | Ownership + close reverse |
| Chỉ unit-test Use Case | Không phát hiện binding sai | Composition tests + integration |
| Mọi GET dùng replica kể cả read-after-write | Có thể đọc stale | Bind theo consistency requirement |
| Cấu hình runtime không có version/sticky routing | Retry có thể đổi provider | Persist assignment/rollout policy |

## 37. Câu hỏi vận dụng

**A.** Một Use Case import `SqlCourseReader` nhưng constructor của nó nhận interface `CourseReader`. Có tuân Dependency Rule không?

*Đáp án:* Không nếu mã Use Case vẫn import adapter cụ thể để khởi tạo hoặc kiểm tra kiểu. Application chỉ nên biết port; concrete adapter được bind ở Root.

**B.** Cùng một token `CourseReader` được container đăng ký cho SQL và memory; framework chọn implementation cuối cùng. Có phải cách chọn rõ ràng không?

*Đáp án:* Không. Phải khai báo rõ vai trò, qualifier hoặc config switch; đồng thời test đăng ký trùng theo chính sách container.

**C.** Production thiếu DB URL và tự chạy với InMemoryCourseReader. Vì endpoint vẫn trả 200 nên hệ thống coi là khỏe. Điều gì sai?

*Đáp án:* Cấu hình sai đã bị che và dữ liệu không bền vững. Production phải fail fast hoặc có một fallback đã được thiết kế với cam kết rõ, không mặc định memory.

**D.** HTTP notification provider timeout, Root bắt exception rồi chuyển sang SMTP. Vì sao có thể nguy hiểm?

*Đáp án:* HTTP provider có thể đã nhận yêu cầu. Gửi lại qua SMTP có thể gây trùng; cần UNKNOWN/reconciliation/idempotency policy.

**E.** Một API GET cần dữ liệu ngay sau lệnh ghi, nhưng Root bind CourseReader vào replica chậm. Vấn đề thuộc đâu?

*Đáp án:* Binding sai so với **hợp đồng consistency**. Cần primary/read-your-writes hoặc một cơ chế bảo đảm tương đương theo yêu cầu.

**F.** Use Case gọi `GlobalContainer.resolve("noticeSender")` mỗi lần execute. Dù không import SDK, thiết kế có tốt không?

*Đáp án:* Không. Đây là Service Locator; dependency ẩn, test khó và Application gắn cơ chế container.

**G.** DI container giúp tự tạo Repository theo request. Có cần tự viết manual factory nữa không?

*Đáp án:* Không bắt buộc. Container là công cụ hợp lệ ở vòng ngoài nếu scope/qualifier/lifecycle và error semantics được test.

**H.** Có nên đưa `smtpHost` và `apiToken` vào Domain Entity để nhiều implementation đọc cùng dữ liệu không?

*Đáp án:* Không. Chúng là cấu hình hạ tầng, do Root/adapter sở hữu.

**I.** Root tạo DB pool thành công, sau đó SMTP login lỗi. Vì sao phải cleanup?

*Đáp án:* Ứng dụng chưa khởi động nhưng pool đã cấp resource. Root sở hữu phải giải phóng các resource đã mở khi bước sau thất bại.

**J.** Unit test NotifyCourseOwner với fake ports pass, có chứng minh production đã chọn đúng SQL và SMTP chưa?

*Đáp án:* Chưa. Cần composition test với config thực, integration test của adapters và architecture rules.

**K.** Nếu hai implementation thật sự cần hoạt động song song theo tenant, có nên đưa `providerClassName` vào Input Model?

*Đáp án:* Không. Nếu tenant có ý nghĩa nghiệp vụ, truyền verified tenant identity; routing adapter bên ngoài chọn provider an toàn theo policy.

**L.** Một transaction runner BEGIN trên connection A nhưng Repository được tạo ở startup dùng connection B. Wrapper có bảo đảm rollback đồng bộ không?

*Đáp án:* Không. Repository cần được tạo/bind trong operation scope với session A, hoặc dùng context propagation đã được kiểm chứng.

**M.** Một thư viện DI hỗ trợ tự động scan mọi adapter. Có thể tin “implementation đầu tiên tìm thấy” không?

*Đáp án:* Không nên. Sự lựa chọn phải xác định, tái hiện và kiểm thử được; scan chỉ để tìm class không thay thế quyết định cấu hình.

**N.** Sau khi nâng SDK, adapter HTTP trả status mới, còn Use Case không đổi. Cần kiểm thử gì?

*Đáp án:* Adapter translator/contract/sandbox tests, kiểm tra retry/error semantics và composition binding đã chọn đúng adapter. Use Case unit tests bảo vệ policy độc lập.

**O.** Có phải lúc nào cũng phải dùng DI container và factory theo lớp để đạt Clean Architecture không?

*Đáp án:* Không. Manual Composition bằng constructor injection có thể rõ ràng và đầy đủ. Mục tiêu là đúng dependency direction, scope và cấu hình, không phải số công cụ.

## 38. Checklist khi code review Composition Root

- [ ] Các port do phía consumer/Application sở hữu, không chứa ORM/SDK cụ thể.
- [ ] Domain/Application không import Composition Root, adapter hoặc DI container.
- [ ] Mọi concrete implementation được tạo ở outer adapter/bootstrap.
- [ ] Config có discriminator rõ, không dùng chuỗi class name tùy ý.
- [ ] Raw config được parse và validate tại runtime; type casting không thay validation.
- [ ] Chỉ các tổ hợp được phép mới có thể khởi động.
- [ ] Production không tự fallback sang memory/fake adapter.
- [ ] Nếu nhiều implementation cùng port, có qualifier/vai trò và contract rõ.
- [ ] Không có Service Locator hoặc global resolver trong Use Case.
- [ ] Nếu runtime routing, tenant/region có nguồn tin cậy và selection ổn định cho retry.
- [ ] Failover sau UNKNOWN có cơ chế idempotency/reconciliation đúng.
- [ ] Singleton không giữ request state hoặc transaction session mutable.
- [ ] Transaction-scoped repositories dùng cùng session khi cần atomicity.
- [ ] Root sở hữu vòng đời pool, SMTP transport và các closeable clients.
- [ ] Bootstrap thất bại phải cleanup resource đã tạo.
- [ ] Shutdown ngừng công việc mới trước khi đóng các dependencies.
- [ ] Secrets không đi vào Use Case input/Domain hoặc log.
- [ ] Endpoint/provider được kiểm tra TLS/allowlist theo policy.
- [ ] Unit tests cho Use Case dùng fake ports, không cần container.
- [ ] Composition tests xác nhận config chọn đúng adapter và lifecycle.
- [ ] Integration/contract tests xác nhận DB/SDK thật và những giả định giao thức.
- [ ] Architecture tests bảo vệ Dependency Rule và cấm env branching trong core.
- [ ] Có log an toàn về implementation được chọn, không lộ config secrets.
- [ ] Hệ thống có thể thay một adapter mà không sửa Use Case nếu ngữ nghĩa port giữ nguyên.

## 39. Tổng kết

**Composition Root là điểm chủ động bind các port với implementation phù hợp theo cấu hình rõ ràng.** Đây là nơi hợp lệ để biết đồng thời Domain/Application và adapter/framework, nhưng không phải nơi chuyển chính sách nghiệp vụ khỏi Use Case.

- **Application định nghĩa nhu cầu bằng port**; Domain bảo vệ invariant.
- **Adapter thực hiện năng lực của port** bằng SQL, HTTP, SMTP hoặc công nghệ khác.
- **Composition Root chọn implementation** tại bootstrap hoặc tạo routing adapter có chủ đích khi cần chọn runtime.
- **Discriminated config và validation** giúp các nhánh rõ, có thể kiểm thử và fail fast khi sản xuất thiếu cấu hình.
- **Nhiều implementation cùng port** cần vai trò, qualifier hoặc capability tách biệt; không để registration order quyết định.
- **DI container là công cụ tùy chọn**, không phải điều kiện bắt buộc; Service Locator trong Use Case vẫn là anti-pattern.
- **Scope và resource ownership** quan trọng ngang type: singleton pool, session theo transaction, dữ liệu request không chia sẻ mutable.
- **Failover, replica và retry** phải tuân semantics nghiệp vụ (consistency, idempotency, unknown outcome), không chỉ một câu switch.
- **Kiểm thử nhiều tầng**: unit test lõi, composition test wiring, integration/contract test adapter thực và architecture test import direction.

Câu hỏi quyết định cho mỗi object graph là: **“Có thể nhìn vào cấu hình và Composition Root để biết chắc port nào được bind tới adapter nào, ở scope nào, với bảo đảm gì — mà không cần mở Use Case để tìm if/else công nghệ?”** Nếu trả lời được, ranh giới phụ thuộc và quyết định triển khai đã được đặt ở nơi thích hợp.
