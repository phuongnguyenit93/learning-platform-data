# Đóng gói client HTTP, truy cập tệp, hàng đợi và kết nối dữ liệu trong adapter

## 1. Mục tiêu: hạ tầng phục vụ use case, không định hình use case

Một giảng viên tải tài liệu PDF lên khóa học. Nền tảng cần xác nhận quyền xuất bản, kiểm tra nội dung qua một dịch vụ HTTP, lưu tệp, ghi metadata vào PostgreSQL và phát sự kiện để các dịch vụ khác tạo thông báo. Luồng đó sử dụng ít nhất bốn công nghệ phía ngoài:

- **HTTP client** để gọi dịch vụ kiểm tra nội dung.
- **File system/object storage** để lưu bytes của tài liệu.
- **Database driver/connection pool** để ghi metadata và outbox.
- **Message broker client** để phát sự kiện sau khi thay đổi đã được commit.

Nếu use case import trực tiếp `fetch`, `node:fs`, `pg`, SDK S3 hoặc Kafka producer, các chính sách nghiệp vụ bị khóa chặt với công nghệ. Kiểm thử sẽ cần network, disk và database thật ngay cả khi chỉ kiểm tra một quy tắc; việc đổi nhà cung cấp cũng lan vào lớp trong.

**Clean Architecture** giải quyết điều đó bằng cách đặt các khả năng I/O sau **output port** được định nghĩa theo nhu cầu của application. **Infrastructure adapter** chịu trách nhiệm biến hợp đồng đó thành lời gọi framework, driver hoặc SDK, chuyển dữ liệu và lỗi về những biểu diễn ổn định.

Bài thuộc chương **Framework và hạ tầng**, module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Mục tiêu module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi hơn.

Sau bài này, bạn sẽ có thể:

1. Nhận diện phần nào của HTTP, file system, queue và database phải nằm ở adapter.
2. Định nghĩa output port trung lập, đủ ý nghĩa nghiệp vụ mà không “bê nguyên” API của SDK vào application.
3. Viết mẫu HTTP client, file gateway, database transaction adapter và queue publisher.
4. Phân biệt lỗi nghiệp vụ với lỗi transport/hạ tầng, đặt timeout/retry/idempotency đúng nơi.
5. Nhận diện giới hạn **transaction cục bộ** khi một use case đụng đến file, DB và broker.
6. Sử dụng outbox, reconciliation và xử lý delivery lặp để tăng độ tin cậy.
7. Lắp ghép implementation tại composition root và kiểm thử ranh giới phụ thuộc.

> **Tư tưởng trung tâm:** Use case nói **“Tôi cần kiểm tra nội dung, lưu bytes, ghi metadata có tính nguyên tử, và phát một sự kiện đáng tin”**; adapter quyết định **“Tôi làm việc đó bằng HTTP, hệ thống tệp, PostgreSQL và broker như thế nào”**.

## 2. Hạ tầng và framework nằm ở đâu?

Trong Clean Architecture, chi tiết kỹ thuật như web framework, ORM, HTTP client, filesystem API, queue SDK và connection pool nằm **phía ngoài chính sách**. Không vì chúng “ít quan trọng”, mà vì chúng thường thay đổi độc lập với nghiệp vụ.

| Thành phần | Chính sách/application cần gì? | Adapter quyết định gì? |
| --- | --- | --- |
| HTTP service bên ngoài | Kiểm tra tài liệu có được phép xuất bản không | Endpoint, token, TLS, headers, timeout, JSON, retry |
| File storage | Lưu hoặc đọc một đối tượng nhị phân theo key an toàn | Local disk, S3, Azure Blob, path, checksum, stream |
| Message queue | Công bố sự kiện nghiệp vụ đáng tin cậy | Kafka/RabbitMQ, topic, partition, serialization, ACK |
| Database | Truy vấn/lưu metadata và outbox có transaction | PostgreSQL, SQL, ORM, pool, isolation, commit/rollback |
| Clock/ID generator | Có thời điểm/ID cho command | System clock, UUID provider, deterministic fake |
| Observability | Có dấu vết cho tương tác/lỗi | Logger, traces, metrics và cấu hình dịch vụ |

### 2.1. Port là nhu cầu từ phía trong, không phải bản sao SDK

Port tốt:

```ts
export interface ContentScanner {
  inspect(input: Readonly<{
    bytes: Uint8Array;
    mediaType: string;
  }>): Promise<"allowed" | "blocked">;
}
```

Port dễ gây coupling:

```ts
// SAI: application phải biết cấu trúc HTTP library và vendor.
import type { AxiosResponse } from "axios";

export interface ScannerPort {
  scan(
    request: AxiosRequestConfig
  ): Promise<AxiosResponse<VendorScanResponse>>;
}
```

Trong ví dụ tốt, use case biết hai outcome có ý nghĩa. Trong ví dụ sai, use case phải biết header, status code, JSON schema và retry semantics của nhà cung cấp.

**Không nên tối giản đến mức đánh mất ngữ nghĩa.** Nếu scanner timeout hoặc trả payload sai, adapter **không được trả** `blocked` hay `allowed` như một giá trị mặc định. Đó là **lỗi không xác định kết quả kiểm tra**, cần biểu diễn/đẩy ra theo hợp đồng lỗi riêng.

### 2.2. Adapter không bắt buộc là một service triển khai riêng

Adapter có thể là một class TypeScript trong cùng process với use case, một function gọi driver, một module mapping, hoặc một worker xử lý queue. **Ranh giới mã nguồn** khác với ranh giới mạng, process hay container.

Ví dụ một monolith có thể có toàn bộ HTTP adapter, file adapter, PostgreSQL adapter và outbox relay, nhưng application/domain vẫn độc lập nếu chiều import đúng.

### 2.3. Sơ đồ phụ thuộc mã nguồn

```mermaid
flowchart TB
    Domain["Domain: chính sách, entity, value objects"]
    App["Application: use cases + output ports"]
    Inbound["HTTP inbound adapter"]
    HttpOut["HTTP scanner adapter"]
    Files["File storage adapter"]
    Pg["PostgreSQL adapter"]
    Queue["Broker publisher adapter"]
    Bootstrap["Composition root"]

    App --> Domain
    Inbound --> App
    HttpOut --> App
    Files --> App
    Pg --> App
    Queue --> App
    Bootstrap --> Inbound
    Bootstrap --> HttpOut
    Bootstrap --> Files
    Bootstrap --> Pg
    Bootstrap --> Queue
    Bootstrap --> App
```

Mũi tên ở đây là **source dependency/import**, không phải luồng gọi runtime. Không có cạnh từ application đến `node:fs`, `pg`, SDK broker hoặc HTTP framework. Composition root được phép biết implementation để cấu hình và inject.

## 3. Kịch bản xuyên suốt: xuất bản tài liệu học tập

Use case **PublishCourseMaterial** dành cho giảng viên đã xác thực:

1. Giảng viên chọn khóa học và cung cấp một tệp PDF.
2. Hệ thống xác minh actor có quyền xuất bản tài liệu trong tenant của khóa.
3. Hệ thống giới hạn kích thước và định dạng đầu vào.
4. Dịch vụ quét nội dung bên ngoài xác nhận tệp có thể được nhận.
5. Hệ thống lưu bytes vào kho file dưới một key do hệ thống tạo, không dùng tên file người dùng làm đường dẫn.
6. Database lưu bản ghi tài liệu và **outbox event** trong một transaction.
7. Outbox relay phát sự kiện `CourseMaterialPublished` qua broker.
8. Các consumer có thể cập nhật mục lục hoặc gửi thông báo, với cơ chế chống xử lý lặp.

Đây là **quy tắc giả định của bài học**, không phải yêu cầu của mọi nền tảng. Giới hạn tệp, loại nội dung cho phép, thời gian lưu trữ, yêu cầu quét và quyền giảng viên phải được xác nhận theo sản phẩm thật.

### 3.1. Tại sao chọn ví dụ này?

Nó buộc chúng ta giải quyết cả bốn loại I/O:

- HTTP scanner có thể timeout hoặc trả JSON không hợp lệ.
- File storage có thể hết dung lượng, lỗi quyền, crash khi ghi.
- Database có thể rollback hoặc commit xong nhưng client mất kết nối.
- Queue có thể publish lặp hoặc broker tạm không sẵn sàng.

Không có transaction thông thường nào tự động bao trùm **tệp trên disk + PostgreSQL + message broker + HTTP vendor**. Vì vậy, việc đóng gói qua adapter đi đôi với việc thiết kế **ngữ nghĩa thành công/thất bại**.

### 3.2. Luồng tương tác runtime

```mermaid
flowchart LR
    Teacher["Giảng viên"]
    Controller["HTTP Controller"]
    UC["PublishCourseMaterial Use Case"]
    Auth["CourseAccess Port"]
    Scan["ContentScanner Port"]
    File["BinaryObjectStore Port"]
    DBPort["MaterialCommit Port"]
    External["Scanner HTTP API"]
    Disk[("File Storage")]
    DB[("PostgreSQL + Outbox")]
    Relay["Outbox Relay"]
    Broker[("Message Broker")]

    Teacher --> Controller --> UC
    UC --> Auth
    UC --> Scan --> External
    UC --> File --> Disk
    UC --> DBPort --> DB
    DB --> Relay --> Broker
```

Mũi tên là **hướng tương tác lúc chạy**. Trong thực tế, port được hiện thực bởi adapter bên ngoài; sơ đồ rút gọn phần đó để nhìn thấy dữ liệu đi đâu.

## 4. Xác định trách nhiệm của từng lớp

| Thành phần | Được phép làm | Không nên làm |
| --- | --- | --- |
| HTTP inbound controller | Xác thực/nhận principal đã tin cậy, parse upload, validate shape, gọi input port, trình bày outcome | Tự viết SQL, quyết định quyền nghiệp vụ hoặc gọi scanner trực tiếp |
| Application use case | Kiểm tra quyền qua port, điều phối quy trình, chọn outcome, yêu cầu I/O qua output ports | Import HTTP client, SDK file/broker, connection pool |
| Domain policy | Kiểm tra invariant nghiệp vụ thuần | Biết HTTP status, filesystem path hoặc broker topic |
| HTTP scanner adapter | Gọi vendor, xác thực response, timeout, chuyển lỗi | Quyết định giảng viên có quyền xuất bản |
| File adapter | Lưu bytes, sinh/kiểm soát key, checksum, cleanup | Quyết định khóa nào được phép có tài liệu |
| PostgreSQL adapter | Transaction, SQL, constraint, mapping, outbox atomic | Đẩy ORM entity/SQL exception thô cho domain |
| Queue adapter/relay | Serialize event, publish, ACK, retry và delivery policy | Thay đổi domain state nếu không thông qua use case tương ứng |
| Composition root | Khởi tạo pool, client, config, adapter, DI, lifecycle | Chứa chính sách đăng ký/xuất bản khóa học |

Không phải mỗi trách nhiệm nhất thiết phải có một class. Với codebase nhỏ, mapper có thể là function trong adapter; nhưng **nguyên nhân thay đổi** vẫn cần nằm đúng phía.

## 5. Thiết kế hợp đồng application trước khi chọn công nghệ

Đầu tiên, viết input/output contract mà **không import thư viện hạ tầng**.

### 5.1. Command và result DTO

```ts
// application/PublishCourseMaterial.ts
export type ActorContext = Readonly<{
  actorId: string;
  tenantId: string;
}>;

export type PublishMaterialCommand = Readonly<{
  actor: ActorContext;
  courseId: string;
  displayName: string;
  mediaType: string;
  bytes: Uint8Array;        // Ví dụ cho tệp nhỏ, có giới hạn.
  idempotencyKey: string;
}>;

export type PublishMaterialResult =
  | Readonly<{ kind: "published"; materialId: string }>
  | Readonly<{ kind: "already_published"; materialId: string }>
  | Readonly<{ kind: "idempotency_conflict" }>
  | Readonly<{ kind: "forbidden" }>
  | Readonly<{ kind: "content_rejected" }>;

export interface PublishMaterialInput {
  execute(command: PublishMaterialCommand):
    Promise<PublishMaterialResult>;
}
```

Command chỉ chứa những dữ kiện use case cần. `bytes` là bản sao/giá trị nhị phân đã được giới hạn bởi inbound upload adapter. Nó **không** phải `Express.Multer.File`, `Request`, `FormData` hay stream của một framework cụ thể.

Trong bản triển khai lớn hơn, có thể dùng port stream trung lập để tránh đưa toàn bộ file vào RAM; mục 17 bàn riêng sự đánh đổi đó.

### 5.2. Output ports theo khả năng nghiệp vụ

```ts
// application/ports/MaterialPorts.ts
export interface CourseAccess {
  canPublishMaterial(input: Readonly<{
    actorId: string;
    tenantId: string;
    courseId: string;
  }>): Promise<boolean>;
}

export interface ContentScanner {
  inspect(input: Readonly<{
    bytes: Uint8Array;
    mediaType: string;
  }>): Promise<"allowed" | "blocked">;
}

export type StoredObject = Readonly<{
  key: string;             // Key nội bộ, không phải local path.
  byteCount: number;
  sha256: string;
}>;

export interface BinaryObjectStore {
  put(input: Readonly<{
    tenantId: string;
    objectId: string;
    bytes: Uint8Array;
    mediaType: string;
  }>): Promise<StoredObject>;

  // Chỉ sử dụng bởi quy trình cleanup đã kiểm tra tham chiếu.
  deleteIfExists(key: string): Promise<void>;
}

export type MaterialCommitInput = Readonly<{
  tenantId: string;
  actorId: string;
  courseId: string;
  materialId: string;
  displayName: string;
  mediaType: string;
  object: StoredObject;
  idempotencyKey: string;
  payloadFingerprint: string;
  occurredAtIso: string;
}>;

export type MaterialCommitResult =
  | Readonly<{ kind: "created"; materialId: string }>
  | Readonly<{ kind: "duplicate"; materialId: string }>
  | Readonly<{ kind: "conflict" }>;

export interface MaterialCommit {
  // Ghi material và outbox atomically trong CÙNG transaction.
  commitWithOutbox(
    input: MaterialCommitInput
  ): Promise<MaterialCommitResult>;
}

export interface MaterialIdSource {
  next(): string;
}

export interface Clock {
  nowIso(): string;
}

export interface Fingerprint {
  ofCommand(input: Readonly<{
    courseId: string;
    bytes: Uint8Array;
    displayName: string;
    mediaType: string;
  }>): string;
}
```

**Vì sao không có `HttpClientPort.request(url, options)` hay `DatabasePort.query(sql)`?** Những abstraction quá giống SDK sẽ bắt application biết URL, header, SQL hoặc schema. Port ở trên mô tả **việc ứng dụng cần đạt**, khiến thay đổi technology nằm trong adapter.

`MaterialCommit` sở hữu một contract đặc biệt: **bản ghi tài liệu và outbox phải commit cùng nhau**. Chính cách implement transaction có thể đổi từ thư viện SQL này sang thư viện khác mà use case không cần biết cú pháp `BEGIN/COMMIT`.

### 5.3. Hợp đồng lỗi cũng thuộc boundary

Lỗi kỹ thuật không nên bị tráo thành kết quả nghiệp vụ. Có thể định nghĩa các lỗi trung lập:

```ts
// application/errors.ts
export class ExternalDependencyUnavailable extends Error {
  constructor(readonly dependency: string) {
    super("EXTERNAL_DEPENDENCY_UNAVAILABLE");
  }
}

export class ObjectStorageFailed extends Error {
  constructor() {
    super("OBJECT_STORAGE_FAILED");
  }
}

export class MaterialPersistenceFailed extends Error {
  constructor() {
    super("MATERIAL_PERSISTENCE_FAILED");
  }
}
```

Application/adapter có thể chọn result union thay exception, miễn là phân biệt **scanner chặn tệp** với **scanner không phản hồi**. Loại lỗi truyền qua port không được import `AxiosError`, `PrismaClientKnownRequestError` hoặc `KafkaJSConnectionError`.

## 6. Use case điều phối, không tự thực hiện I/O

Một implementation minh họa cho tệp nhỏ:

```ts
// application/PublishCourseMaterial.ts
import type {
  CourseAccess, ContentScanner, BinaryObjectStore,
  MaterialCommit, Clock, MaterialIdSource, Fingerprint
} from "./ports/MaterialPorts";

export class PublishCourseMaterial implements PublishMaterialInput {
  constructor(
    private readonly access: CourseAccess,
    private readonly scanner: ContentScanner,
    private readonly objects: BinaryObjectStore,
    private readonly materials: MaterialCommit,
    private readonly ids: MaterialIdSource,
    private readonly clock: Clock,
    private readonly fingerprint: Fingerprint
  ) {}

  async execute(
    cmd: PublishMaterialCommand
  ): Promise<PublishMaterialResult> {
    if (!cmd.actor.actorId.trim() ||
        !cmd.actor.tenantId.trim() ||
        !cmd.courseId.trim() ||
        !cmd.displayName.trim() ||
        !cmd.idempotencyKey.trim()) {
      throw new Error("INVALID_PUBLISH_COMMAND");
    }

    if (cmd.mediaType !== "application/pdf" ||
        cmd.bytes.length === 0 ||
        cmd.bytes.length > 5 * 1024 * 1024) {
      throw new Error("INVALID_MATERIAL_DATA");
    }

    const allowed = await this.access.canPublishMaterial({
      actorId: cmd.actor.actorId,
      tenantId: cmd.actor.tenantId,
      courseId: cmd.courseId
    });

    if (!allowed) return { kind: "forbidden" };

    const verdict = await this.scanner.inspect({
      bytes: cmd.bytes,
      mediaType: cmd.mediaType
    });
    if (verdict === "blocked") {
      return { kind: "content_rejected" };
    }

    const materialId = this.ids.next();
    const fingerprint = this.fingerprint.ofCommand({
      courseId: cmd.courseId,
      bytes: cmd.bytes,
      displayName: cmd.displayName,
      mediaType: cmd.mediaType
    });

    // File đã được lưu trước DB transaction.
    const object = await this.objects.put({
      tenantId: cmd.actor.tenantId,
      objectId: materialId,
      bytes: cmd.bytes,
      mediaType: cmd.mediaType
    });

    // Có thể tạo orphan file nếu commit thất bại; xem mục 12.
    const committed = await this.materials.commitWithOutbox({
      tenantId: cmd.actor.tenantId,
      actorId: cmd.actor.actorId,
      courseId: cmd.courseId,
      materialId,
      displayName: cmd.displayName,
      mediaType: cmd.mediaType,
      object,
      idempotencyKey: cmd.idempotencyKey,
      payloadFingerprint: fingerprint,
      occurredAtIso: this.clock.nowIso()
    });

    switch (committed.kind) {
      case "created":
        return { kind: "published", materialId: committed.materialId };
      case "duplicate":
        return {
          kind: "already_published",
          materialId: committed.materialId
        };
      case "conflict":
        return { kind: "idempotency_conflict" };
    }
  }
}
```

Điểm thiết kế:

1. Use case chỉ import **application-owned interfaces**.
2. Scanner chặn là outcome nghiệp vụ; scanner lỗi mạng là lỗi kỹ thuật.
3. ID và clock được inject, cho phép test deterministic.
4. Đường lưu file, SQL driver và broker SDK **không xuất hiện**.
5. Ghi database/outbox nằm trong một port có ngữ nghĩa transaction.
6. **Không gọi broker trực tiếp** ở cuối use case vì dễ mất event giữa commit DB và publish.

**Lưu ý phạm vi:** Code chỉ minh họa cơ chế phân tách. Production cần xác minh signature/định dạng thực của PDF, quyền xuất bản cập nhật, giới hạn kích thước ngay tại upload middleware, nguồn thời gian, chống retry sai và chính sách xóa orphan file.

### 6.1. Vì sao không tự xóa file trong mọi catch?

Có tình huống database đã **commit thành công** nhưng client mất kết nối trước khi nhận ACK. Nếu use case catch exception rồi xóa file ngay, metadata đã commit có thể trỏ đến một file vừa bị xóa.

Do đó không viết:

```ts
// NGUY HIỂM: commit outcome có thể không chắc chắn.
try {
  await materials.commitWithOutbox(input);
} catch {
  await objects.deleteIfExists(object.key);
  throw new Error("FAILED");
}
```

Một giải pháp an toàn hơn là **reconciliation/garbage collection có kiểm tra**: đánh dấu file upload candidate, sau một khoảng grace period xác minh DB không còn reference/idempotency operation tương ứng rồi mới xóa. Với những lỗi đã xác nhận rollback chắc chắn, có thể cleanup sớm, nhưng cần contract phân biệt **known rollback** và **commit outcome unknown**.

### 6.2. Content scanner có thể phơi bày dữ liệu người dùng

Gửi bytes lên vendor là hành động chuyển dữ liệu ra ngoài. Hợp đồng sản phẩm, quyền riêng tư và yêu cầu xử lý dữ liệu có thể yêu cầu dùng scanner nội bộ hoặc chỉ scan hash/metadata nếu nhà cung cấp hỗ trợ. **Port không tự động giải quyết trách nhiệm dữ liệu**; lựa chọn adapter phải tuân thủ policy bảo mật và lưu trữ.

## 7. Inbound HTTP controller khác outbound HTTP client

Cùng dùng HTTP nhưng có vai trò khác nhau:

- **Inbound HTTP controller** nhận request từ giảng viên, map principal → command và gọi input port.
- **Outbound HTTP client adapter** được use case gọi gián tiếp qua `ContentScanner` để kiểm tra bytes.

Đừng nhầm “trả HTTP response ra ngoài” với outbound integration. Phân loại theo **ai khởi động use case** và **port nào được thực hiện**.

### 7.1. HTTP controller chỉ chuyển đổi transport

```ts
// adapters/http/publishRoute.ts — dạng minh họa
type AuthenticatedPrincipal = Readonly<{
  subject: string;
  tenantId: string;
}>;

type UploadedFile = Readonly<{
  data: Uint8Array;
  originalName: string;
  mediaType: string;
}>;

type HttpRequest = {
  params: { courseId?: unknown };
  headers: { idempotencyKey?: unknown };
  principal?: AuthenticatedPrincipal;
  file?: UploadedFile;
};

type HttpResponse = {
  status(code: number): {
    json(value: unknown): void;
  };
};

function parseText(value: unknown, max: number): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return normalized && normalized.length <= max
    ? normalized : null;
}

export function makePublishRoute(useCase: PublishMaterialInput) {
  return async (req: HttpRequest, res: HttpResponse): Promise<void> => {
    if (!req.principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    const courseId = parseText(req.params.courseId, 80);
    const key = parseText(req.headers.idempotencyKey, 120);
    const file = req.file;

    if (!courseId || !key || !file ||
        file.data.length === 0 ||
        file.data.length > 5 * 1024 * 1024) {
      res.status(400).json({ error: "INVALID_UPLOAD" });
      return;
    }

    const command: PublishMaterialCommand = {
      actor: {
        actorId: req.principal.subject,
        tenantId: req.principal.tenantId
      },
      courseId,
      displayName: file.originalName,
      mediaType: file.mediaType,
      bytes: file.data,
      idempotencyKey: key
    };

    try {
      const result = await useCase.execute(command);
      switch (result.kind) {
        case "published":
          res.status(201).json({ material_id: result.materialId });
          return;
        case "already_published":
          res.status(200).json({ material_id: result.materialId });
          return;
        case "idempotency_conflict":
          res.status(409).json({ error: result.kind });
          return;
        case "forbidden":
          res.status(403).json({ error: result.kind });
          return;
        case "content_rejected":
          res.status(422).json({ error: result.kind });
          return;
      }
    } catch {
      // Production error handler phân loại timeout/DB/file errors.
      res.status(503).json({ error: "SERVICE_UNAVAILABLE" });
    }
  };
}
```

Ví dụ sử dụng kiểu transport tự định nghĩa để tập trung vào mapping. Middleware phải giới hạn kích thước **khi đang đọc multipart**, không chỉ kiểm tra sau khi đã cấp phát hết RAM. `principal` phải đến từ authentication middleware đã xác minh, không lấy actor/tenant từ request body.

`originalName` là metadata người dùng đưa vào, **không được dùng trực tiếp để xây đường dẫn lưu file**. `mediaType` cũng không đáng tin; adapter/pipeline nên kiểm tra signature và nội dung thực tế của file. Nếu production hỗ trợ tên file Unicode, hãy chuẩn hóa và giới hạn khi hiển thị để tránh control characters và content-disposition injection.

## 8. Outbound HTTP client: cô lập endpoint, token và protocol

Giả sử một nhà cung cấp scanner nhận PDF bytes qua HTTPS:

- Request: `POST /scan` với content type và bearer credential.
- Response hợp lệ: HTTP 200, JSON `{"verdict":"ALLOW"}` hoặc `{"verdict":"BLOCK"}`.
- Timeout, 429, 503, body sai schema: lỗi kỹ thuật, không phải verdict.

Application chỉ biết `ContentScanner.inspect(...)`.

### 8.1. Adapter HTTP minh họa

```ts
// adapters/http-client/RemoteContentScanner.ts
import type { ContentScanner } from "../../application/ports/MaterialPorts";
import { ExternalDependencyUnavailable } from "../../application/errors";

export class RemoteContentScanner implements ContentScanner {
  constructor(
    private readonly endpoint: string, // trusted config, không lấy từ user
    private readonly apiToken: string,
    private readonly timeoutMs: number
  ) {}

  async inspect(input: {
    bytes: Uint8Array;
    mediaType: string;
  }): Promise<"allowed" | "blocked"> {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);

    try {
      const response = await fetch(this.endpoint, {
        method: "POST",
        headers: {
          Authorization: "Bearer " + this.apiToken,
          "Content-Type": input.mediaType
        },
        body: Buffer.from(input.bytes),
        redirect: "error",
        signal: controller.signal
      });

      if (response.status !== 200) {
        throw new ExternalDependencyUnavailable("content-scanner");
      }

      const body: unknown = await response.json();
      if (body === null || typeof body !== "object" ||
          !("verdict" in body)) {
        throw new ExternalDependencyUnavailable("content-scanner");
      }

      const verdict = (body as { verdict?: unknown }).verdict;
      if (verdict === "ALLOW") return "allowed";
      if (verdict === "BLOCK") return "blocked";

      throw new ExternalDependencyUnavailable("content-scanner");
    } catch {
      // Không trả AxiosError/FetchError hay response body của vendor.
      throw new ExternalDependencyUnavailable("content-scanner");
    } finally {
      clearTimeout(timer);
    }
  }
}
```

Ví dụ sử dụng `fetch` và `Buffer` trong môi trường Node.js hỗ trợ. Nếu dùng Axios/undici hoặc một SDK, chỉ adapter phải thay. Hợp đồng application không đổi.

**Những điều production còn cần:** cấu hình allowlist host, HTTPS/TLS hợp lệ, bảo vệ response size, bảo vệ secrets trong log, retry policy cho lỗi transient, metrics latency, circuit breaker nếu cần và cách phát hiện vendor schema thay đổi. Không truyền URL do user cung cấp trực tiếp cho client; đó có thể tạo **SSRF**.

### 8.2. Timeout có nghĩa “không xác định”, không phải “an toàn”

Nếu scanner timeout, tài liệu **chưa có kết quả cho phép**. Use case không nên tự công bố tài liệu. Có thể trả 503 và cho người dùng retry, hoặc nhận tài liệu vào khu vực quarantine rồi quét bất đồng bộ theo workflow đã thiết kế.

Ngược lại, nếu scanner trả `BLOCK` hợp lệ, đó là một kết quả bị từ chối. Đừng trộn hai trường hợp chỉ để giảm số nhánh xử lý.

### 8.3. Retry và idempotency của external HTTP

Đọc dữ liệu bằng GET và gửi bytes bằng POST có semantics khác nhau. Không retry vô hạn mọi request; có thể gây chi phí, xử lý lặp hoặc bão request. Với scanner được thiết kế thuần và idempotent, retry giới hạn có backoff/jitter có thể hợp lý, nhưng cần đọc contract của vendor.

Retry thuộc **adapter hoặc một resilience decorator ở lớp ngoài**, không ép domain policy biết HTTP 429, proxy status hay DNS error.

### 8.4. HTTP adapter cần kiểm tra runtime response

TypeScript type assertion không validate JSON đến từ network:

```ts
// KHÔNG ĐỦ:
const body = await response.json() as VendorScanResponse;
```

Adapter phải kiểm tra field bắt buộc, enum, giới hạn kích thước, version và lỗi mapping. Nếu vendor đổi `ALLOW` thành `CLEAN` mà adapter không biết, báo **protocol/compatibility error**, không tự coi là `BLOCK` hoặc `ALLOW`.

## 9. File adapter: từ binary object đến thư mục hoặc object storage

Application muốn “lưu một object” chứ không muốn “mở một file handle tại `C:\...` và gọi `fs.writeFile`”.

### 9.1. Hợp đồng file storage trung lập

`BinaryObjectStore.put` nhận tenant, ID và bytes, trả:

- `key`: định danh opaque của đối tượng trong kho.
- `byteCount`: số bytes đã lưu.
- `sha256`: fingerprint giúp đối chiếu nội dung.

Không trả local absolute path ra use case hoặc API. Nếu thay local disk bằng cloud object storage, cùng một key nội bộ có thể được adapter ánh xạ sang bucket/object key khác.

### 9.2. Local filesystem adapter minh họa

```ts
// adapters/file/LocalBinaryObjectStore.ts
import { createHash, randomUUID } from "node:crypto";
import { mkdir, rename, unlink, writeFile } from "node:fs/promises";
import { join } from "node:path";
import type {
  BinaryObjectStore, StoredObject
} from "../../application/ports/MaterialPorts";
import { ObjectStorageFailed } from "../../application/errors";

function safePart(value: string): string {
  if (!/^[a-zA-Z0-9-]{1,100}$/.test(value)) {
    throw new ObjectStorageFailed();
  }
  return value;
}

export class LocalBinaryObjectStore implements BinaryObjectStore {
  constructor(private readonly root: string) {}

  async put(input: {
    tenantId: string;
    objectId: string;
    bytes: Uint8Array;
    mediaType: string;
  }): Promise<StoredObject> {
    const tenant = safePart(input.tenantId);
    const id = safePart(input.objectId);
    const directory = join(this.root, tenant);
    const key = tenant + "/" + id + ".bin";
    const target = join(directory, id + ".bin");
    const staging = join(directory, ".tmp-" + randomUUID());

    try {
      await mkdir(directory, { recursive: true });
      await writeFile(staging, input.bytes, {
        flag: "wx", mode: 0o600
      });

      // Cùng filesystem: atomic visibility khi rename thành công.
      await rename(staging, target);

      return {
        key,
        byteCount: input.bytes.byteLength,
        sha256: createHash("sha256")
          .update(input.bytes).digest("hex")
      };
    } catch {
      await unlink(staging).catch(() => undefined);
      throw new ObjectStorageFailed();
    }
  }

  async deleteIfExists(key: string): Promise<void> {
    // Trong code thật, parse key bằng schema chặt và xác minh
    // quyền/nguồn gọi; không nhận arbitrary path.
    const parts = key.split("/");
    if (parts.length !== 2 ||
        !parts[1].endsWith(".bin")) {
      throw new ObjectStorageFailed();
    }

    const tenant = safePart(parts[0]);
    const id = safePart(parts[1].slice(0, -4));
    const file = join(this.root, tenant, id + ".bin");

    try {
      await unlink(file);
    } catch (error) {
      if ((error as { code?: string }).code !== "ENOENT") {
        throw new ObjectStorageFailed();
      }
    }
  }
}
```

Code minh họa cơ chế **key an toàn, staging file, mapping lỗi và checksum**, không phải implementation production đầy đủ. Những điểm phải hoàn thiện trước khi vận hành thật:

- `rename` trong một filesystem có thể cho **atomic visibility**, nhưng không tự bảo đảm dữ liệu tồn tại sau crash mất điện. Nếu yêu cầu durability mạnh, cần `fsync` nội dung/thư mục theo nền tảng hoặc dùng object store có durability contract.
- Trên một số hệ điều hành, `rename` có thể **ghi đè đích** nếu đích đã tồn tại. Phải dùng create-if-absent semantics/conditional put để ngăn collision; ID ngẫu nhiên chỉ làm giảm xác suất, không thay invariant.
- Local root phải là thư mục cấu hình **do hệ thống kiểm soát**, không nằm trong web public root nếu tài liệu cần authorization.
- Chống symlink/hardlink traversal và đảm bảo quyền filesystem phù hợp; một regex kiểm tra key không đủ khi attacker kiểm soát layout trên disk.
- Có quota, file cleanup, backup, retention, version, encryption-at-rest và access control theo yêu cầu.
- Tên gốc chỉ là metadata để hiển thị; không dùng làm path.
- `sha256` giúp kiểm tra byte integrity, **không** thay chữ ký số hay quyết định nội dung độc hại.

### 9.3. Vì sao không dùng tên file người dùng?

Một upload có tên:

```text
../../config/production-secrets.json
```

Nếu nối trực tiếp vào filesystem path, kẻ tấn công có thể cố gắng ghi ra ngoài thư mục lưu file. Unicode, separator trên các hệ điều hành và symlink còn làm tình huống phức tạp hơn.

Cách đúng: sinh `materialId` từ phía trong, dùng key nội bộ đã validate, lưu tên hiển thị trong database tách biệt. Tạo signed download URL hoặc trả bytes qua controller có authorization, không phơi bày local filesystem path.

### 9.4. Thay local disk bằng object storage

Một adapter cloud có thể hiện thực cùng port:

```ts
export class CloudBinaryObjectStore implements BinaryObjectStore {
  constructor(private readonly client: CloudBlobClient) {}

  async put(input: {
    tenantId: string;
    objectId: string;
    bytes: Uint8Array;
    mediaType: string;
  }): Promise<StoredObject> {
    // Ví dụ pseudocode: conditional put, checksum, encryption.
    // Không trả SDK response ra application.
    throw new Error("Adapter implementation specific");
  }

  async deleteIfExists(key: string): Promise<void> {
    throw new Error("Adapter implementation specific");
  }
}
```

Ứng dụng vẫn biết `BinaryObjectStore`; chỉ adapter/composition root đổi. Tuy nhiên, **ngữ nghĩa** của port phải được giữ: thời điểm `put` resolve, khả năng read-after-write, điều kiện không overwrite, lỗi và durability. Không thể thay cloud provider rồi mặc định hợp đồng vẫn tương đương nếu đặc tính consistency khác nhau.

## 10. Database adapter: giấu driver, pool, transaction và schema

Application cần **ghi material cùng outbox trong một transaction**. Nó không cần biết SQL driver dùng `pg.Pool`, ORM unit-of-work hay `BEGIN`. Một database adapter cần:

- Quản lý connection acquisition/release.
- Bắt đầu, commit/rollback transaction.
- Bind parameter hóa câu SQL.
- Enforce constraints và idempotency.
- Map DB rows/error về contract.
- Không trả connection handle/ORM proxy cho use case.

### 10.1. Schema minh họa

```sql
CREATE TABLE course_materials (
  tenant_id TEXT NOT NULL,
  material_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  created_by_actor_id TEXT NOT NULL,
  display_name TEXT NOT NULL,
  media_type TEXT NOT NULL,
  storage_key TEXT NOT NULL,
  content_sha256 CHAR(64) NOT NULL,
  byte_count INTEGER NOT NULL CHECK (byte_count > 0),
  idempotency_key TEXT NOT NULL,
  payload_fingerprint TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (tenant_id, material_id),
  UNIQUE (tenant_id, created_by_actor_id, idempotency_key)
);

CREATE TABLE outbox_events (
  event_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  aggregate_id TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  published_at TIMESTAMPTZ NULL
);
```

Đây là schema minh họa. Hệ thống thật cần foreign keys tenant-aware đến Course/Actor, index cho relay, retention, phân vùng nếu tải lớn và constraint cho quyền dữ liệu. `storage_key` là opaque reference, không phải absolute path.

### 10.2. Commit và outbox atomically

Một transaction SQL có dạng:

```sql
BEGIN;

INSERT INTO course_materials (
  tenant_id, material_id, course_id, created_by_actor_id,
  display_name, media_type, storage_key, content_sha256,
  byte_count, idempotency_key, payload_fingerprint, created_at
)
VALUES (
  $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12
)
ON CONFLICT (tenant_id, created_by_actor_id, idempotency_key)
DO NOTHING
RETURNING material_id;

-- Chỉ khi INSERT ở trên tạo row mới:
INSERT INTO outbox_events (
  event_id, tenant_id, event_type, aggregate_id,
  payload_json, created_at
)
VALUES (
  $13, $1, 'CourseMaterialPublished', $2,
  $14::jsonb, $12
);

COMMIT;
```

**Cần kiểm tra `RETURNING`**: nếu không insert vì idempotency conflict, adapter phải đọc record hiện hữu và so `payload_fingerprint`; cùng payload → trả `duplicate` + ID cũ, khác payload → `conflict`. Không được insert outbox lần nữa cho duplicate.

Nếu hai transaction cạnh tranh cùng key, **unique constraint là hàng rào cuối**; có thể cần đợi conflicting transaction, retry hoặc xử lý unique violation theo isolation level. Không dựa chỉ vào `SELECT` kiểm tra trước INSERT.

### 10.3. Transaction runner che connection lifecycle

```ts
// adapters/postgres/TransactionRunner.ts — pseudocode
type SqlClient = {
  query(sql: string, params?: readonly unknown[]):
    Promise<{ rows: unknown[]; rowCount: number }>;
  release(): void;
};

type SqlPool = {
  connect(): Promise<SqlClient>;
};

export class PostgresTransactionRunner {
  constructor(private readonly pool: SqlPool) {}

  async run<T>(
    work: (client: SqlClient) => Promise<T>
  ): Promise<T> {
    const client = await this.pool.connect();
    try {
      await client.query("BEGIN");
      const result = await work(client);
      await client.query("COMMIT");
      return result; // chỉ resolve sau COMMIT.
    } catch (error) {
      try {
        await client.query("ROLLBACK");
      } catch {
        // Log kỹ thuật an toàn: connection có thể đã mất.
      }
      throw error;
    } finally {
      client.release();
    }
  }
}
```

Code nhấn mạnh điều cốt lõi: **thời điểm Promise thành công phải sau commit**. Khi network lỗi đúng lúc COMMIT, transaction outcome có thể **không xác định**. `ROLLBACK` sau lỗi COMMIT không bảo đảm rollback một transaction đã commit; phải dùng idempotency/reconciliation.

Một production runner còn cần kiểm soát isolation, timeouts, deadlock retry, cancellation, connection health, credential rotation và telemetry. Với PostgreSQL, khuyến nghị dùng một thư viện/driver transaction primitive đã được kiểm chứng hơn là tự phát minh runner phức tạp.

### 10.4. Repository/commit adapter triển khai port

```ts
// adapters/postgres/PostgresMaterialCommit.ts — pseudocode
export class PostgresMaterialCommit implements MaterialCommit {
  constructor(private readonly tx: PostgresTransactionRunner) {}

  async commitWithOutbox(
    input: MaterialCommitInput
  ): Promise<MaterialCommitResult> {
    return this.tx.run(async (client) => {
      // 1. INSERT material with unique idempotency key.
      // 2. If inserted: INSERT outbox event in same transaction.
      // 3. If duplicate key: read existing row and compare fingerprint.
      // 4. Map created / duplicate / conflict.
      // 5. Never publish directly to broker inside this transaction.
      throw new Error("SQL implementation omitted for clarity");
    });
  }
}
```

Khi viết implementation thật, `MaterialCommitInput` vẫn là DTO trung lập; SQL syntax, DB error codes, row mapping và outbox payload version thuộc adapter. Không để SQL exception lọt vào domain.

### 10.5. Pool là hạ tầng sống dài hạn, không phải field của command

Không tạo một connection pool mới cho mỗi HTTP request:

```ts
// SAI:
async function publishRoute(req: Request) {
  const pool = new Pool(/* ... */);
  // ...
}
```

Khởi tạo pool ở bootstrap, inject repository/transaction adapter, dùng connection per operation và trả connection về pool qua `finally`. Định nghĩa giới hạn pool theo tải và capacity DB; quá nhiều connection có thể gây quá tải dù ứng dụng “scale tốt”.

Use case không được gọi `pool.connect()` hay `client.query()`. Nó cần port có contract transaction, không cần biết connection acquisition.

## 11. Queue adapter: outbox relay và broker publisher

Nếu command ghi database thành công rồi gọi broker trực tiếp:

```ts
await db.commitMaterialAndMetadata(material);
await kafka.send(event); // process có thể crash trước dòng này.
```

thì có khả năng metadata đã commit nhưng event chưa được phát. Nếu phát trước commit, consumer có thể thấy event cho một material sau đó rollback.

**Transactional outbox** xử lý tốt hơn: ghi material và event record cùng một database transaction; một worker độc lập đọc outbox và publish sang broker.

### 11.1. Phân biệt output port và message envelope

Application có thể định nghĩa event trung lập:

```ts
export type CourseMaterialPublished = Readonly<{
  eventId: string;
  tenantId: string;
  materialId: string;
  courseId: string;
  actorId: string;
  occurredAtIso: string;
  schemaVersion: 1;
}>;

export interface PublishedEventSender {
  publish(event: CourseMaterialPublished): Promise<void>;
}
```

Một broker adapter hiện thực `PublishedEventSender`, dịch thành topic/routing key/headers/serialization. Nếu app chỉ có outbox relay ở infrastructure, port có thể do relay/application workflow sở hữu; quan trọng là **không để core phụ thuộc SDK broker**.

### 11.2. Outbox relay runtime flow

```mermaid
sequenceDiagram
    autonumber
    participant Use as Publish Use Case
    participant DB as PostgreSQL
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Consumer as Catalog Consumer

    Use->>DB: Transaction: material + outbox
    DB-->>Use: Commit thành công
    Relay->>DB: Đọc event chưa publish
    DB-->>Relay: Outbox event
    Relay->>Broker: Publish(eventId, payload)
    Broker-->>Relay: Broker ACK
    Relay->>DB: Đánh dấu published
    Broker->>Consumer: Deliver event
    Consumer->>Consumer: Deduplicate eventId
```

Nếu relay publish thành công rồi crash trước khi đánh dấu outbox, nó có thể publish **lại** sau restart. Vì vậy, outbox thông thường hướng đến **at-least-once delivery**, **không bảo đảm exactly-once side effects**. Consumer cần idempotent.

### 11.3. Queue publisher adapter minh họa

```ts
// adapters/queue/BrokerEventSender.ts
import type {
  PublishedEventSender, CourseMaterialPublished
} from "../../application/ports/Events";

interface BrokerClient {
  send(input: {
    destination: string;
    key: string;
    payload: Uint8Array;
  }): Promise<void>;  // Chỉ resolve theo ACK contract của broker.
}

export class BrokerEventSender implements PublishedEventSender {
  constructor(
    private readonly client: BrokerClient,
    private readonly destination: string
  ) {}

  async publish(event: CourseMaterialPublished): Promise<void> {
    const payload = Buffer.from(JSON.stringify(event), "utf8");

    await this.client.send({
      destination: this.destination,
      key: event.materialId, // key ví dụ giúp ordering theo aggregate.
      payload
    });
  }
}
```

`BrokerClient` là abstraction nhỏ của adapter; production implementation phải chọn partition/routing semantics, ACK level, batching, backpressure, TLS/auth và message size phù hợp. `publish()` không có nghĩa consumer đã hoàn thành công việc; thường chỉ nghĩa broker đã nhận message theo chính sách xác nhận.

### 11.4. Producer khác consumer

- **Outbound publisher** được workflow/outbox relay gọi để phát event.
- **Inbound consumer** nhận message từ broker để kích hoạt một use case khác.

Cả hai có thể dùng Kafka/RabbitMQ, nhưng phân loại theo **hướng khởi động tương tác**. Không xây use case nhận nguyên `KafkaMessage` hoặc `AmqpMessage`; inbound consumer map envelope → command trung lập và phải kiểm tra nguồn, schema/version, deduplication.

### 11.5. Consumer chống xử lý lặp

Một consumer có thể lưu `processed_event_id` với unique constraint trong cùng transaction với tác dụng phụ:

```sql
BEGIN;

INSERT INTO processed_events (consumer_name, event_id)
VALUES ($1, $2)
ON CONFLICT DO NOTHING;

-- Chỉ nếu INSERT tạo row:
-- cập nhật read model / gửi nghiệp vụ phụ thuộc phù hợp.

COMMIT;
```

Pseudocode trên cần kiểm tra rowCount và bảo đảm **dedup + side effect** được commit nguyên tử nếu cùng DB. Với side effect ngoài DB như gửi email, cần outbox/idempotency tương ứng. ACK message chỉ sau khi các thay đổi quan trọng đã được commit/ghi nhận theo workflow.

## 12. Biên giữa file, database và queue: không có transaction thần kỳ

### 12.1. Bảng failure window

| Vị trí lỗi | Trạng thái có thể xảy ra | Cách xử lý |
| --- | --- | --- |
| HTTP scanner timeout | Chưa có verdict, chưa ghi file/DB | Fail closed hoặc quarantine; retry có kiểm soát |
| Ghi file thất bại | Không có material metadata | Trả lỗi kỹ thuật; dọn temp file |
| File đã lưu, DB rollback rõ ràng | Có thể có orphan file | Cleanup khi xác nhận không reference |
| File đã lưu, DB commit outcome unknown | DB có thể đã commit | **Không xóa vội**; reconcile theo key/idempotency |
| DB commit material + outbox thành công | Metadata và outbox cùng tồn tại | Relay có thể tiếp tục sau restart |
| Broker unavailable | Outbox chưa publish | Retry relay, quan sát backlog |
| Broker ACK rồi relay crash | Event có thể phát hai lần | Consumer idempotent theo eventId |
| Consumer cập nhật DB xong nhưng chưa ACK | Broker redeliver | Deduplicate và ACK an toàn |
| File bị xóa ngoài ý muốn | DB trỏ vào object thiếu | Monitoring/repair/recovery, checksum và retention |

### 12.2. Orphan object và reconciliation

Vì file thường được ghi **trước** DB transaction, commit thất bại có thể để lại object không được tham chiếu. Một quy trình cleanup có thể:

1. Liệt kê object ở trạng thái candidate hoặc quá grace period.
2. Kiểm tra database có material record hoặc idempotency operation đang tham chiếu không.
3. Tránh xóa object đang được transaction chưa kết thúc sử dụng.
4. Chỉ xóa object không còn được tham chiếu theo chính sách retention.
5. Ghi metrics số orphan, cleanup failures và dung lượng rác.

Trong hệ thống nhiều node, cần bảo vệ race giữa cleanup và commit. Có thể dùng staging state có lease, bảng upload intent và transaction-aware reconciliation; không thực hiện một vòng scan-xóa tùy tiện có thể cạnh tranh với upload đang chạy.

### 12.3. Khi cần consistency mạnh hơn

Nếu bắt buộc “ngay khi DB commit, file chắc chắn đã sẵn sàng và có thể tải”, chọn storage có hợp đồng durability/read-after-write phù hợp và chỉ commit sau khi `put` hoàn tất theo hợp đồng ấy. Nếu yêu cầu còn nghiêm ngặt hơn, mô hình **staged upload → validated → publish atomically by metadata pointer** có thể dễ kiểm soát hơn.

Nếu việc scan rất lâu, không nên giữ database transaction mở trong suốt HTTP request đến vendor. Có thể chia workflow thành `UPLOADED/SCANNING/READY/REJECTED` và worker xử lý bất đồng bộ, với outbox/inbox/idempotency phù hợp. Đó là thay đổi **chính sách vòng đời use case**, không chỉ là đổi adapter.

## 13. Phân biệt domain event và transport message

Domain event diễn đạt một sự thật nghiệp vụ đã xảy ra, ví dụ “tài liệu đã được xuất bản”. Transport message có thêm:

- Topic, partition, routing key.
- Broker headers, delivery tag, offset.
- Serialization format.
- Trace context, retry count.
- Producer schema version.

Không đưa toàn bộ broker envelope vào domain event. Adapter chuyển domain/application event sang transport message, và inbound consumer làm chiều ngược lại.

### 13.1. Version hóa event

```json
{
  "eventId": "evt-123",
  "schemaVersion": 1,
  "type": "CourseMaterialPublished",
  "tenantId": "school-a",
  "materialId": "mat-100",
  "courseId": "clean-101",
  "actorId": "teacher-9",
  "occurredAtIso": "2026-12-10T10:00:00.000Z"
}
```

Schema/version là một **hợp đồng integration**. Khi thêm hoặc đổi field, thiết kế để consumer cũ và mới có thể tồn tại trong quá trình rolling deploy. Đừng dùng nguyên ORM entity hoặc toàn bộ HTTP request làm message payload; điều đó vừa rò dữ liệu vừa khiến schema thay đổi lan rộng.

### 13.2. Không dùng queue để né lỗi transaction

Queue có thể giúp decouple và chịu tải, nhưng **không làm mất** nhu cầu idempotency, ordering, retry, poison message handling hay outbox. Nếu broker là source of truth của một workflow, kiến trúc có thể khác; hãy xác định ranh giới dữ liệu và consistency trước khi chọn công nghệ.

## 14. Quản lý lỗi và chuyển ngữ nghĩa qua adapter

### 14.1. Phân loại lỗi

| Nguồn lỗi | Ví dụ thô phía ngoài | Điều phía trong nên thấy |
| --- | --- | --- |
| HTTP scanner | Network timeout, 503, invalid JSON | `ExternalDependencyUnavailable` |
| Scanner hợp lệ trả BLOCK | Verdict `BLOCK` | `content_rejected` nghiệp vụ |
| Local file | `ENOSPC`, `EACCES`, IO timeout | `ObjectStorageFailed` |
| PostgreSQL | Deadlock/connection loss | Lỗi persistence chuẩn hóa, retry theo chính sách |
| PostgreSQL uniqueness | Idempotency key trùng | `already_published` hoặc conflict tùy fingerprint |
| Message broker | Broker unavailable | Relay retry, outbox vẫn chờ |
| Message consumer | Payload schema không hợp lệ | Dead-letter/quarantine theo policy |
| Input HTTP | Thiếu file, invalid type | 400/422 trước use case |
| Authentication | Credential không hợp lệ | 401, không gọi use case |
| Authorization | Teacher không có quyền trên course | `forbidden` → 403/404 theo API policy |

Lỗi nghiệp vụ là quyết định có ý nghĩa từ một trạng thái hợp lệ. Lỗi hạ tầng là việc **không thể biết hoặc hoàn tất** thao tác. Không nên chuyển database connection failure thành “không có course”, hoặc scanner timeout thành “file độc hại”.

### 14.2. Dùng lỗi kỹ thuật có thể quan sát mà không rò bí mật

Adapter có thể ghi vào structured log các thông tin kỹ thuật đã được phép:

- Dependency name.
- Operation ID hoặc correlation ID.
- Retry count.
- Latency và error category.
- Một identifier nội bộ đã kiểm soát.

Không log bearer token, toàn bộ file bytes, connection string, SQL params chứa dữ liệu cá nhân hoặc raw vendor response có thể chứa bí mật.

HTTP presenter chuyển lỗi chuẩn hóa thành status và body an toàn. Exception message từ SDK không được tự động trả cho client.

### 14.3. Phân biệt timeout với cancellation

- **Timeout:** hệ thống đã chờ quá deadline; kết quả ở hệ thống ngoài có thể chưa xác định.
- **Cancellation:** caller không còn chờ; thao tác I/O bên ngoài có thể vẫn tiếp tục hoặc đã commit.
- **Connection reset:** có thể xảy ra sau khi yêu cầu được xử lý.

Không suy diễn mọi timeout thành “chưa ghi gì”. Với side effect, dùng idempotency key, receipt ID hoặc query trạng thái để xác định outcome khi retry.

## 15. Retry, circuit breaker và giới hạn tài nguyên

Các cơ chế resilience thường nằm ở **adapter hoặc decorator phía ngoài**, nhưng phải tuân ngữ nghĩa application.

### 15.1. Retry theo loại thao tác

| Thao tác | Có thể retry? | Điều kiện |
| --- | --- | --- |
| HTTP scanner idempotent | Có giới hạn | Vendor contract, backoff, deadline |
| File `put` với conditional key | Có thể | Key và content fingerprint ổn định |
| DB transaction thất bại do serialization/deadlock | Có thể | Retry toàn bộ transaction, tránh I/O ngoài DB trong callback |
| DB commit timeout | Không retry mù | Kiểm tra idempotency/reconciliation |
| Broker publish của outbox | Có | Consumer idempotent, relay quản lý ACK |
| Gửi email | Chỉ khi có dedup | Provider idempotency/outbox và receipt |

Cấu hình retry không được dựa đơn thuần vào HTTP status hoặc exception class. Cần biết thao tác có idempotent và outcome có chắc chắn chưa.

### 15.2. Circuit breaker không quyết định nghiệp vụ

Nếu scanner service gặp lỗi liên tục, circuit breaker có thể tạm ngừng gọi vendor để tránh làm quá tải. Nó nên trả một lỗi `dependency unavailable`, không trả “allowed” chỉ để tăng availability. Quyết định fail-open/fail-closed là **quy tắc nghiệp vụ/bảo mật**, không phải tùy ý của HTTP client SDK.

### 15.3. Backpressure và bulkhead

Upload lớn, scan HTTP chậm và pool DB hạn chế có thể làm service hết RAM/connections. Nên đặt:

- Upload size cap và concurrency limit tại inbound adapter.
- HTTP connection pool/timeout/response size limit.
- File write concurrency/quota.
- DB pool max/queue timeout.
- Outbox batch size và broker rate limit.
- Circuit breaker, retries với jitter và metrics.

Các con số phải được đo theo tải thực. Không bật retry 10 lần ở mọi tầng: retry chồng nhau có thể nhân bão request.

## 16. Security boundary: mỗi adapter có một nhóm rủi ro

### 16.1. HTTP client: SSRF, TLS, credentials

- Endpoint đến từ trusted configuration, không từ URL của user.
- Hạn chế redirects và host được phép; validate DNS/network policy theo threat model.
- TLS certificate validation, secret management và credential rotation.
- Không ghi token vào logs/traces.
- Giới hạn response size và thời gian chờ.
- Parse JSON runtime, không tin `as VendorType`.

### 16.2. File adapter: path traversal và quyền truy cập

- Opaque storage key, không dùng original filename làm path.
- Directory root được bảo vệ, không phục vụ static công khai nếu tài liệu riêng.
- Validate key, chặn path traversal/symlink policy.
- Conditional put, tránh overwrite và race.
- File size/quota, checksum, encryption, backup và retention.
- Download phải đi qua authorization, không chỉ dựa vào khó đoán key.

### 16.3. Database adapter: injection, tenant scope, secret

- Câu SQL parameterized; không nối chuỗi user input vào SQL.
- Connection credentials từ secret store/config, không hardcode.
- Least privilege DB role.
- Tenant scope trong mọi lookup/update cần thiết; composite FK hoặc RLS khi phù hợp.
- Transaction boundary và unique/check constraints.
- Query timeout và pool capacity.

### 16.4. Queue adapter: provenance và deserialization

- Authentication/authorization với broker.
- Validate event schema/version, message size và source identity.
- Không deserialize object nguy hiểm tùy ý.
- Dedup/event version/replay controls.
- Dead-letter queue có retention và truy cập được kiểm soát.
- Không đưa dữ liệu nhạy cảm vào event nếu consumer không cần.

**Minimization áp dụng cho cả dữ liệu và quyền:** adapter chỉ được biết credential/scopes cần thiết để thực hiện port của nó.

## 17. Tệp lớn và stream: tránh nạp mọi thứ vào RAM

Ví dụ `Uint8Array` chỉ phù hợp với tệp nhỏ đã giới hạn. Với tài liệu lớn, nạp cả file vào RAM, rồi copy nhiều lần cho scanner và storage có thể gây memory pressure.

### 17.1. Port streaming trung lập

```ts
export interface BinaryStream {
  // Contract dạng async iterator, không phải Express request stream.
  chunks(): AsyncIterable<Uint8Array>;
}

export interface StreamingObjectStore {
  put(input: Readonly<{
    tenantId: string;
    objectId: string;
    stream: BinaryStream;
    declaredSize?: number;
  }>): Promise<StoredObject>;
}
```

Port cần mô tả ownership/lifetime:

- Stream được đọc một lần hay có thể replay?
- Ai đóng tài nguyên khi lỗi/cancel?
- Có kiểm tra tổng byte count và checksum không?
- Backpressure được propagate không?
- Retry có thể tạo stream mới từ nguồn không?
- Scanner cần đọc stream trước hay song song với storage?
- Khi scan chưa xong, object nằm ở quarantine hay được publish?

Không đưa trực tiếp `Express.Request` hoặc `pg.Cursor` vào domain chỉ để tránh một lớp wrapper. Nếu chỉ một adapter dùng stream, có thể giữ streaming ở infrastructure và đưa vào application một upload reference đã được validate.

### 17.2. Quarantine pipeline

Một workflow khác cho file lớn:

1. Inbound adapter stream file vào **quarantine object store**.
2. Use case tạo record `SCANNING`.
3. Outbox kích hoạt worker quét.
4. Scanner trả verdict.
5. Worker chuyển trạng thái `READY` và phát event, hoặc `REJECTED` và xóa/quarantine tiếp.
6. User chỉ tải được tài liệu trạng thái `READY`.

Mô hình này giảm thời gian giữ HTTP request nhưng làm tăng trạng thái vòng đời, retry và monitoring. **Adapter hỗ trợ cơ chế; use case/domain sở hữu ý nghĩa trạng thái.**

## 18. Composition root: nối implementation và quản lý vòng đời

Composition root là nơi duy nhất cần biết đầy đủ framework, driver, SDK và config.

```ts
// bootstrap/main.ts — sơ đồ wiring minh họa
const dbPool = createPgPool(databaseConfig);
const transactionRunner = new PostgresTransactionRunner(dbPool);

const scanner: ContentScanner = new RemoteContentScanner(
  scannerConfig.url,
  scannerConfig.token,
  scannerConfig.timeoutMs
);

const objects: BinaryObjectStore =
  new LocalBinaryObjectStore(storageConfig.root);

const commits: MaterialCommit =
  new PostgresMaterialCommit(transactionRunner);

const useCase: PublishMaterialInput = new PublishCourseMaterial(
  new PostgresCourseAccess(transactionRunner),
  scanner,
  objects,
  commits,
  new UuidMaterialIdSource(),
  new SystemClock(),
  new Sha256CommandFingerprint()
);

httpServer.post(
  "/courses/:courseId/materials",
  makePublishRoute(useCase)
);

// Trong quá trình khởi động/kết thúc:
// start health checks, relay worker, graceful shutdown,
// close db pool, stop accepting new uploads.
```

`createPgPool`, `databaseConfig`, `httpServer` và các concrete implementations trong snippet đại diện code bootstrap của dự án, không phải hàm có sẵn hoặc ví dụ chạy độc lập.

Nếu chuyển từ local file sang cloud, bootstrap thay `LocalBinaryObjectStore` bằng `CloudBinaryObjectStore`. Nếu thay broker, relay thay `BrokerEventSender`. Use case và domain vẫn độc lập nếu các **semantics của port** không đổi.

### 18.1. Không khởi tạo adapter trong use case

```ts
// SAI:
class PublishCourseMaterial {
  private readonly scanner = new RemoteContentScanner(
    process.env.SCANNER_URL!,
    process.env.SCANNER_TOKEN!,
    3000
  );

  private readonly pg = new Pool();
}
```

Đây là concrete dependency từ application ra infrastructure; unit test phải giả lập `process.env`, network và DB client. Constructor injection giúp dependency rõ, test fake dễ và config tập trung.

### 18.2. Startup và shutdown thuộc infrastructure

- Kiểm tra config thiếu trước khi phục vụ request.
- Khởi tạo pool một lần và hạn chế số connection.
- Dừng nhận request mới, chờ transaction và upload đang chạy theo chính sách.
- Dừng outbox relay, flush messages theo deadline.
- Đóng HTTP agent, broker producer và DB pool.
- Không shutdown đột ngột làm mất trạng thái chưa ghi nhận; outbox giúp replay những event đã commit.

Không nhét lifecycle API của framework vào domain entity.

## 19. Kiểm thử adapter đúng mức

### 19.1. Unit test use case bằng fake ports

```ts
const calls: string[] = [];

const access: CourseAccess = {
  canPublishMaterial: async () => {
    calls.push("authorize");
    return true;
  }
};

const scanner: ContentScanner = {
  inspect: async () => {
    calls.push("scan");
    return "allowed";
  }
};

const objects: BinaryObjectStore = {
  put: async () => {
    calls.push("store");
    return { key: "school-a/mat-1.bin", byteCount: 8, sha256: "digest" };
  },
  deleteIfExists: async () => {}
};

const materials: MaterialCommit = {
  commitWithOutbox: async () => {
    calls.push("commit");
    return { kind: "created", materialId: "mat-1" };
  }
};

const useCase = new PublishCourseMaterial(
  access, scanner, objects, materials,
  { next: () => "mat-1" },
  { nowIso: () => "2026-12-10T10:00:00.000Z" },
  { ofCommand: () => "fingerprint" }
);

const result = await useCase.execute({
  actor: { actorId: "teacher-9", tenantId: "school-a" },
  courseId: "clean-101",
  displayName: "lesson.pdf",
  mediaType: "application/pdf",
  bytes: new Uint8Array([37, 80, 68, 70, 45, 49, 46, 52]),
  idempotencyKey: "cmd-42"
});

console.assert(result.kind === "published");
console.assert(calls.join(",") === "authorize,scan,store,commit");
```

Fake chứng minh **luồng điều phối và dependency injection**, không chứng minh SQL transaction thật, file durability hay broker ACK.

### 19.2. HTTP adapter contract tests

Kiểm tra bằng fake HTTP server/recorded responses:

- HTTP 200 + `ALLOW` → `allowed`.
- HTTP 200 + `BLOCK` → `blocked`.
- HTTP 200 + enum khác, JSON thiếu field → protocol error.
- HTTP 429/503, DNS error, TLS failure, timeout → dependency unavailable.
- Authorization header được gửi đúng và **không xuất hiện trong log**.
- Endpoint được cấu hình từ trusted config; redirect không vượt host policy.
- Response quá lớn bị giới hạn, cancellation không rò timer/connection.

Không dùng internet thật trong unit test; integration test với vendor sandbox có thể bổ sung khi cần.

### 19.3. File adapter tests

Với thư mục test riêng, kiểm tra:

- `put` trả key đúng format, byte count và SHA-256 đúng.
- Ghi và đọc lại bytes không thay đổi.
- Key/tenant có path traversal bị từ chối.
- Original filename không ảnh hưởng physical path.
- Lỗi không ghi được file được chuẩn hóa.
- Không ghi đè object đã tồn tại theo contract production.
- Staging file bị dọn sau lỗi.
- Cleanup không xóa object đang được DB tham chiếu.
- Nếu contract đòi durability mạnh, kiểm tra hành vi crash/restart ở môi trường phù hợp.

### 19.4. PostgreSQL adapter integration tests

Dùng database test thật để kiểm chứng:

- Material và outbox cùng commit.
- Rollback không để một trong hai row được ghi.
- Unique idempotency key hoạt động dưới concurrency.
- Duplicate cùng payload → trả original material ID, không thêm event.
- Duplicate khác payload → conflict.
- Tenant scope trong mọi query/update.
- Connection được release sau thành công/lỗi.
- Commit outcome unknown không kích hoạt xóa object sai.
- DB constraints và mapping hoạt động với driver thật.

### 19.5. Queue adapter/relay tests

- Event có đúng schema/version và destination.
- Broker ACK được diễn giải đúng.
- Broker outage khiến outbox chờ retry, không mất event.
- Publish lại sau crash không tạo side effect lặp ở consumer.
- Event lỗi schema đi dead-letter/quarantine có quan sát.
- Consumer xử lý version/order theo contract.
- Shutdown và restart relay tiếp tục offset/outbox phù hợp.

### 19.6. Architecture tests

Quy tắc import có thể là:

```text
domain/**       không import application/**, adapters/**, SDK/framework
application/**  được import domain/** và ports/contracts của mình;
                không import node:fs, pg, axios, kafka client, Express
adapters/**     được import application ports, domain types khi cần,
                và concrete SDK/driver
bootstrap/**    lắp ghép concrete implementations
```

Trong TypeScript, `import type` cũng là phụ thuộc **mã nguồn**. Kiểm tra cả aliases, generated types, barrel exports và dependency cycles.

## 20. Sai lầm thường gặp

| Sai lầm | Vì sao có vấn đề | Cách chỉnh |
| --- | --- | --- |
| Use case import HTTP client cụ thể | Phụ thuộc network protocol/vendor | `ContentScanner` port, HTTP adapter implement |
| Port tên `HttpClient.request(url, config)` | Copy nguyên API SDK vào core | Port theo ý nghĩa nghiệp vụ |
| Dùng tên file upload làm path | Path traversal, overwrite, lộ cấu trúc server | System-generated opaque key |
| Đưa `fs.ReadStream`/`Express.Request` vào domain | Framework-specific I/O rò vào inner layer | Binary DTO/stream abstraction trung lập |
| Mỗi request tạo DB pool | Cạn connections, tốn setup | Pool dài hạn ở bootstrap |
| Database adapter trả raw ORM model | Domain bị gắn schema/tracking | Mapper → domain entity/read DTO |
| Scanner timeout trả `allowed` | Bỏ qua bước kiểm soát an toàn | Fail closed hoặc quarantine |
| Scanner timeout trả `blocked` | Giả kết quả nghiệp vụ | Lỗi dependency unavailable rõ |
| File đã lưu nhưng DB lỗi thì xóa ngay | Có thể xóa file đã được DB commit | Reconciliation nếu commit outcome unknown |
| Ghi DB rồi publish trực tiếp | Crash giữa hai bước gây mất event | Transactional outbox |
| Cho rằng broker gửi đúng một lần | Consumer có thể nhận duplicate | Event ID, dedup và idempotent side effect |
| Retry mọi thao tác POST | Side effect trùng, bão request | Retry có contract/idempotency/deadline |
| Gắn mọi field SDK response vào DTO | Rò công nghệ, bảo mật và payload thừa | Whitelist fields cần thiết |
| Trả broker/SQL error nguyên văn cho client | Lộ secrets và implementation | Error translation tại boundary |
| Chuyển mọi thứ thành microservice | Tăng latency/ops không cần thiết | Adapter có thể cùng process/monolith |
| Tạo class mapper pass-through liên tục | Tăng complexity không thêm ngữ nghĩa | Mapper gọn trong adapter nếu đủ |

## 21. Quy trình triển khai có kiểm soát

1. **Liệt kê use case** và hành vi cần thực hiện, tránh bắt đầu từ tên SDK.
2. **Chốt quy tắc nghiệp vụ**: ai được xuất bản, loại file nào, khi nào thành công.
3. **Định nghĩa port trung lập** cho scanner, file store, commit/outbox và quyền truy cập.
4. **Làm rõ error/consistency contract**: timeout, commit unknown, durability, duplicate, retry.
5. **Viết unit test use case với fake ports** trước khi gắn I/O.
6. **Hiện thực HTTP scanner adapter**, validate response/schema và secrets.
7. **Hiện thực file adapter** với system-generated key, quota, cleanup và content integrity.
8. **Hiện thực DB adapter** với pool, transaction, constraints và outbox.
9. **Hiện thực relay/queue publisher**, retry và consumer dedup.
10. **Wiring tại composition root**, quản lý health, pool và graceful shutdown.
11. **Chạy integration/failure tests**: crash, duplicate, partial failure, tenant, backpressure.
12. **Bật observability** cho độ trễ, lỗi dependency, orphan files, outbox backlog, DLQ.
13. **Đánh giá nhu cầu nâng cấp**: tệp lớn dùng stream/quarantine, DB scale hoặc cloud storage khi có số liệu.
14. **Kiểm tra Dependency Rule** bằng rule import trong CI.

Thứ tự trên thể hiện tinh thần **từ hợp đồng nghiệp vụ ra implementation**, không bắt buộc mỗi dự án phải có tất cả adapter/phức tạp ngay ngày đầu. Một use case chỉ cần database không phải tự tạo file/queue port “để dành”.

## 22. Bài tập thực hành

### Bài 1 — Xác định đúng port

Một use case `GenerateLearningCertificate` cần tải progress từ DB, gọi dịch vụ PDF renderer, lưu PDF và phát event. Hãy đặt tên bốn output ports theo **khả năng nghiệp vụ**. Chỉ ra vì sao `AxiosPort`, `FsPort` hoặc `PgClientPort` chưa phải tên tốt.

### Bài 2 — Sửa dependency sai

Code hiện tại:

```ts
class PublishCourseMaterial {
  async execute(req: Express.Request) {
    const scanner = new Axios(/* config */);
    const storage = new S3Client(/* ... */);
    const pool = new Pool(/* ... */);
    // ...
  }
}
```

Tách input DTO, ba output ports, concrete adapters và composition root. Vẽ đồ thị import trước/sau.

### Bài 3 — Xử lý timeout đúng ngữ nghĩa

Scanner trả HTTP 503 hoặc timeout. Use case có nên coi tài liệu là bị chặn hay được phép? Đề xuất trạng thái/lỗi và cách frontend thông báo cho người dùng. Nếu muốn xử lý bất đồng bộ, bổ sung `SCANNING` và `READY` như thế nào?

### Bài 4 — File path traversal

Người dùng tải file tên `../../admin/.env`. Thiết kế object key không dựa vào filename, cơ chế validate/download authorization và test chống ghi đè. Vì sao `path.basename` một mình có thể chưa đủ?

### Bài 5 — File + DB partial failure

File đã lưu nhưng DB transaction timeout lúc COMMIT. Hãy nêu hai trạng thái có thể xảy ra. Vì sao không được xóa file ngay? Thiết kế reconciliation có grace period, DB reference check và cleanup an toàn.

### Bài 6 — Outbox relay crash

Relay gửi `CourseMaterialPublished` lên broker, nhận ACK rồi crash trước khi đánh dấu outbox đã publish. Dự đoán điều xảy ra sau restart. Viết cách dedup theo event ID và chỉ ACK consumer khi side effect đã commit.

### Bài 7 — PostgreSQL connection pool

Một HTTP handler tạo mới một pool cho mỗi request và không release client khi exception. Nêu ảnh hưởng dưới tải, rồi mô tả transaction runner và bootstrap đúng. Làm sao test connection được trả về pool sau lỗi?

### Bài 8 — Retry và idempotency

Client gửi lại upload command với cùng key sau timeout. Thiết kế unique constraint và fingerprint để phân biệt retry cùng payload với lạm dụng cùng key nhưng thay đổi payload. Giải thích vì sao unique constraint quan trọng hơn một lần SELECT trước INSERT.

### Bài 9 — Tệp lớn

Hệ thống cần hỗ trợ video 1 GB. Đề xuất streaming port/quarantine workflow không nạp 1 GB vào RAM, có checksum, cancellation, scan async và thông báo trạng thái. Đánh đổi với ví dụ `Uint8Array` của bài.

### Bài 10 — Kiểm thử thay adapter

Ban đầu lưu file local. Sau đó chuyển sang cloud object store. Liệt kê contract tests phải chạy lại để chứng minh semantic equivalence về key, durability, read-after-write, conditional put, delete và error translation.

### Câu hỏi tự kiểm tra

1. **Use case có nên import `fetch`, `fs`, `pg` hoặc Kafka SDK không?** Không; dùng output ports phía application.
2. **Port có nhất thiết đặt tên theo công nghệ không?** Không; nên mô tả khả năng use case cần.
3. **HTTP controller và HTTP client đều là outbound?** Không; controller nhận yêu cầu là inbound, client vendor do use case gọi là outbound.
4. **Scanner timeout có nghĩa nội dung bị chặn không?** Không; đó là lỗi không xác định kết quả kiểm tra.
5. **FileStore nên trả absolute path không?** Không cần; trả opaque key an toàn.
6. **`rename` có tự bảo đảm durability và không overwrite ở mọi OS không?** Không; phải xác định contract storage.
7. **Có transaction ACID duy nhất cho local file + PostgreSQL + broker không?** Không mặc định; cần workflow và compensation/reconciliation.
8. **Outbox có bảo đảm exactly-once delivery không?** Không; có thể publish lại sau crash.
9. **Retry sau DB COMMIT timeout có chắc là chưa ghi?** Không; cần idempotency/reconciliation.
10. **Connection pool nên tạo trong use case không?** Không; tạo ở bootstrap và quản lý lifecycle ở adapter.
11. **`Uint8Array` phù hợp mọi file size không?** Không; tệp lớn cần streaming/quarantine.
12. **Fake port test có chứng minh SQL constraint không?** Không; cần integration test với DB thật.

## 23. Checklist review adapter hạ tầng

- **Port đúng ý nghĩa?** Application định nghĩa nhu cầu, không copy toàn bộ SDK.
- **Dependency Rule giữ đúng?** Domain/application không import framework, driver hoặc concrete adapter.
- **HTTP client an toàn?** Trusted endpoint, TLS, timeout, response validation, secret handling.
- **File adapter an toàn?** Key không do filename quyết định, path protection, checksum và access control.
- **Kết nối dữ liệu được quản lý?** Pool dài hạn, transaction chỉ resolve sau commit, release trong finally.
- **Outbox đúng transaction?** Material và event record cùng commit; relay có retry/metrics.
- **Consumer idempotent?** Event ID, version/dedup và side effect semantics rõ.
- **Partial failure có kế hoạch?** Orphan cleanup, commit-unknown reconciliation, quarantine nếu cần.
- **Lỗi giữ đúng ngữ nghĩa?** Business rejection khác network/storage/DB error.
- **Retry có giới hạn?** Có deadline, backoff, tránh side effect trùng.
- **Bảo mật dữ liệu?** Không leak tokens, raw file bytes, SQL params hoặc path nội bộ vào log/API.
- **Năng lực vận hành?** Metrics dependency latency, pool saturation, outbox lag, DLQ, orphan count.
- **Kiểm thử đủ mức?** Unit use case, adapter contract, DB/broker integration, failure injection, import rules.
- **Không overengineering?** Chỉ thêm adapter, mapper và hàng đợi khi có nhu cầu thực.

**Kết luận:** Đóng gói **HTTP client, truy cập tệp, hàng đợi và kết nối dữ liệu** trong adapter không chỉ là chuyển thư viện sang thư mục `infrastructure`. Mỗi adapter phải **hiện thực một hợp đồng do use case cần**, chuyển dữ liệu và lỗi về ngôn ngữ phía trong, bảo vệ credential/resource và làm rõ ngữ nghĩa thành công. Database adapter giữ transaction, file adapter giữ key/durability, HTTP adapter giữ protocol/timeout, queue adapter giữ publish/ACK/retry; application điều phối quy trình và domain giữ quy tắc. Khi tất cả phụ thuộc mã nguồn hướng vào core theo **Dependency Rule**, thay framework hoặc nhà cung cấp không buộc viết lại chính sách nghiệp vụ.
