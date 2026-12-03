# Giới hạn dependency giữa module

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **modularity** và **layering** giúp giảm bề mặt tấn công, giới hạn tác động khi một thành phần bị lỗi và làm rõ ranh giới tin cậy.
2. Phân biệt các loại dependency: **mã nguồn/biên dịch**, **runtime**, **dữ liệu**, **danh tính/quyền**, **cấu hình** và **thư viện bên thứ ba**.
3. Thiết kế hướng phụ thuộc một chiều, **public contract**, **ports/adapters** và **composition root** mà không để module nghiệp vụ truy cập tùy tiện internals của module khác.
4. Nhận diện những đường vòng bảo mật như shared database, shared credential, gọi repository trực tiếp, event payload chứa dữ liệu dư, circular dependency và “shared utilities” có quyền quá lớn.
5. Thực thi quy tắc phụ thuộc trong review và CI; kiểm thử cả **đồ thị dependency** lẫn **quyền thực tế ở runtime**.
6. Đánh giá lựa chọn kiến trúc, kế hoạch tách module legacy và ghi **ADR** trước khi triển khai.

## 1. Tình huống: một import nhỏ phá ranh giới lớn

Nền tảng quản lý tài liệu nhiều tổ chức có ba module:

- **Documents:** sở hữu tài liệu, quyền đọc/sửa và logic chia sẻ.
- **Notifications:** gửi email khi tài liệu được phát hành.
- **Identity:** xác minh danh tính và cung cấp ngữ cảnh người gọi đã được xác thực.

Ban đầu, Notifications nhận sự kiện `DocumentPublished` và chỉ gửi email. Một kỹ sư muốn thêm tên người nhận vào nội dung thông báo. Thay vì yêu cầu Documents cung cấp dữ liệu tối thiểu qua giao diện công khai, kỹ sư viết:

```ts
// VÍ DỤ KHÔNG AN TOÀN: Notification xuyên qua ranh giới Documents.
import { documentsDb } from "../documents/internal/database";
import { getAdminConnection } from "../platform/db-admin";

async function onDocumentPublished(documentId: string) {
  const row = await documentsDb.findById(documentId);
  // Lấy trực tiếp dữ liệu, không qua kiểm tra tenant, quyền hoặc mục đích.
  await emailSender.send(row.ownerEmail, row.content);
}
```

Chỉ một dependency mới đã thay đổi **mô hình bảo mật**: Notifications biết nội dung tài liệu, truy cập internals và có thể sử dụng đường kết nối dữ liệu vượt phạm vi. Nếu Notifications có lỗ hổng thực thi mã, nó có thể trở thành đường đọc dữ liệu của tất cả tenant.

**Vấn đề không chỉ là mã “coupled” hay khó bảo trì.** Một import sai hướng có thể cấp thêm năng lực, khiến quyền ở service owner không còn được thực thi.

> **Nguyên tắc:** Mỗi module chỉ phụ thuộc vào **hợp đồng nhỏ nhất** cần cho nhiệm vụ. Module sở hữu dữ liệu/chính sách phải giữ quyền kiểm soát những đường truy cập quan trọng; module tiêu thụ không được tự ý đi vòng ranh giới đó.

## 2. Dependency không chỉ là lệnh import

Một kiến trúc có thể trông đẹp trên sơ đồ lớp nhưng vẫn chia sẻ bí mật, trạng thái hoặc quyền ở runtime. Cần kiểm kê những dạng dependency sau:

| Loại dependency | Biểu hiện | Rủi ro bảo mật khi quá rộng |
| --- | --- | --- |
| **Source/build-time** | `import`, package reference, shared library | Dùng trực tiếp internal API, kéo mã nhạy cảm vào vùng khác |
| **Runtime call** | HTTP/gRPC, queue, RPC, callback | Service gọi một endpoint quyền cao hoặc phụ thuộc vào dữ liệu tin cậy không được xác minh |
| **Data dependency** | Shared DB, bảng/schema, cache, object store | Truy cập dữ liệu ngoài scope và bypass chủ dữ liệu |
| **Identity/authority** | Service account, IAM role, credential, token | Module phụ thuộc quyền chung và có thể hành động thay module khác |
| **Configuration/deployment** | Env var, feature flag, secret mount, CI template | Thay đổi cấu hình của một module làm yếu kiểm soát module khác |
| **Infrastructure/control plane** | Cluster API, KMS, broker admin, runtime socket | Workload có thể tự sửa ranh giới hoặc cấp thêm quyền |
| **Third-party/transitive** | SDK, parser, HTTP client, ORM và dependencies của chúng | Bề mặt supply chain, mã chạy với quyền của module dùng thư viện |
| **Temporal/operational** | Service chỉ chạy khi dịch vụ khác sẵn sàng | Outage lan truyền, fallback thiếu an toàn khi phụ thuộc lỗi |

Khi nói “giới hạn dependency giữa module”, không chỉ giảm số cạnh trên đồ thị import. Phải giảm **năng lực và dữ liệu được chia sẻ** mà mỗi cạnh tạo ra.

### 2.1. Direct và transitive dependency

Module A có thể không import module C trực tiếp, nhưng A → B → C vẫn tạo **dependency gián tiếp**. Nếu B trả một object chứa credential của C, A có thể nhận năng lực mà kiến trúc ban đầu không dự kiến.

Tương tự, ứng dụng chỉ khai báo một thư viện xử lý ảnh nhưng thư viện đó có thể kéo nhiều package con. Một lỗ hổng ở dependency cấp sâu vẫn có thể chạy trong process với quyền ứng dụng. Đồ thị dependency cần được xem cả **trực tiếp** lẫn **chuyển tiếp**.

### 2.2. Dependency hợp lệ không đồng nghĩa được tin vô hạn

Documents cần gọi Identity để xác minh thông tin? Đây có thể là một dependency hợp lệ, nhưng:

- Identity trả đúng **assertion đã được kiểm chứng**, không phải mọi hồ sơ người dùng.
- Documents phải phân quyền trên **tài liệu cụ thể**, không chỉ kiểm tra user đã đăng nhập.
- Nếu Identity gặp lỗi, thao tác nhạy cảm không tự trở thành `ALLOW`.
- Không truyền secret của Identity vào Documents chỉ để kiểm tra một kết quả xác thực.

Một dependency có mục đích vẫn phải có **hợp đồng dữ liệu, phạm vi quyền và hành vi lỗi**.

## 3. Những mục tiêu bảo mật của modularity và layering

Một thiết kế phân lớp tốt góp phần:

1. **Giảm bề mặt tấn công:** module không nhìn thấy toàn bộ API, secret và điểm điều khiển nội bộ của module khác.
2. **Giữ ranh giới chính sách:** truy cập tài liệu đi qua Documents use case thay vì query DB tự do.
3. **Giảm blast radius:** một lỗi trong Notifications không tự cho quyền sửa IAM hoặc đọc mọi tài liệu.
4. **Dễ kiểm toán:** biết module nào chịu trách nhiệm cho quyết định quyền và ai đã thực thi.
5. **Giảm lỗi thay đổi:** thay storage adapter không tự làm thay đổi chính sách nghiệp vụ của các module gọi.
6. **Dễ kiểm thử:** có thể kiểm tra chiều dependency, public contract và những trường hợp bị từ chối.
7. **Giảm phụ thuộc không cần thiết:** một module có thể được build, thay đổi, cô lập hoặc phục hồi mà không lôi theo cả nền tảng.

Tuy nhiên, **các module nằm trong cùng process vẫn chia sẻ memory và thường cùng quyền hệ điều hành**. Một ranh giới import rất có giá trị chống lỗi thiết kế, nhưng không phải lớp bảo vệ độc lập tuyệt đối trước kẻ tấn công đã có quyền thực thi mã tùy ý trong process.

Nếu threat model cần bảo vệ trước RCE, phải có thêm **data access policy, danh tính workload, quyền DB, mạng và môi trường chạy** thực sự cưỡng chế bên ngoài module bị chiếm.

## 4. Hướng phụ thuộc và ranh giới của các lớp

Một cấu trúc phân lớp phổ biến:

| Lớp | Trách nhiệm | Điều cần tránh |
| --- | --- | --- |
| **Presentation / transport** | HTTP/gRPC handler, validate input, response mapping | Chạm thẳng DB hoặc bỏ qua use case để “tối ưu” |
| **Application / use case** | Điều phối hành động, xác minh ngữ cảnh, thực thi policy nghiệp vụ | Tin `role`/`tenantId` do client tự khai |
| **Domain** | Bất biến nghiệp vụ, entity, value object, chính sách lõi | Phụ thuộc framework HTTP, cloud SDK, runtime secret |
| **Ports / contracts** | Khai báo các nhu cầu tối thiểu của domain/use case | Đưa object DB/secret/cấu hình hệ thống thành public API |
| **Infrastructure adapters** | Repository, broker, KMS, provider client | Tự bỏ kiểm tra quyền hoặc cấp thêm scope |
| **Composition root** | Nối implementation với contract trong ứng dụng | Trở thành dịch vụ quyền cao có thể bị client gọi trực tiếp |

Một hướng phụ thuộc dễ quản lý là **lõi nghiệp vụ không phụ thuộc vào chi tiết kỹ thuật**. Use case định nghĩa interface nó cần; adapter hạ tầng triển khai interface đó. Hướng gọi runtime có thể ngược lại với hướng import/biên dịch.

```mermaid
flowchart LR
    CTRL["HTTP Controller<br/>không chứa chính sách dữ liệu"]
    APP["Documents Application<br/>use case + AuthZ"]
    DOMAIN["Documents Domain<br/>business invariants"]
    PORT["Storage Port<br/>contract tối thiểu"]
    ADAPTER["DB Adapter<br/>query có scope"]
    DB[("Documents Database<br/>DB role hẹp")]
    CTRL --> APP
    APP --> DOMAIN
    APP --> PORT
    ADAPTER -. "Triển khai port" .-> PORT
    ADAPTER --> DB
    APP -. "Gọi thông qua port" .-> ADAPTER
```

**Phân biệt:** đường nét “gọi thông qua port” biểu diễn **luồng runtime**, không có nghĩa Documents Application phải import trực tiếp lớp DB adapter. Wiring diễn ra ở **composition root**.

### 4.1. Hướng phụ thuộc một chiều

Khi module Domain import adapter hạ tầng, nó phải biết thêm cấu hình DB, cách xác thực, framework và cả SDK. Điều đó làm logic nghiệp vụ phụ thuộc những thành phần dễ thay đổi và tăng khả năng vô tình phơi lộ năng lực hạ tầng.

Đảo phụ thuộc giúp core module làm việc với interface nhỏ, ví dụ `AuthorizedDocumentStore`, và kiểm soát adapter nào được dùng ở môi trường thật. **Đảo phụ thuộc không tự thêm phân quyền**; thiết kế interface phải mô tả đúng ranh giới và implementation phải được kiểm thử.

### 4.2. Đừng nhầm số tầng với số lớp bảo vệ

Một request đi qua controller, service, facade và repository nhưng mọi tầng đều dùng chung DB admin credential, đều tin tenant ID của client, thì nhiều tầng chỉ là **nhiều wrapper**.

Layering mang lại lợi ích bảo mật khi **trách nhiệm được phân định**, các policy thật sự được thực thi và những đường bypass bị chặn. Không nên thêm tầng vô nghĩa chỉ để tăng số hộp trên sơ đồ.

## 5. Module công bố hợp đồng, không công bố internals

Giả sử Documents sở hữu tài liệu. Những component khác chỉ nên biết **đường tương tác công khai theo nhu cầu**.

### 5.1. Giao diện public minh họa

```ts
// packages/documents/src/public.ts
// Hợp đồng cho consumer bên ngoài module Documents.
export type PublishedDocumentNotice = {
  eventId: string;
  documentId: string;
  tenantId: string;
  notificationJobId: string;
};

export interface DocumentNotificationPort {
  // Chỉ chấp nhận job đã được nguồn đáng tin cấp và xác minh.
  getNotificationDetails(
    verifiedJobGrant: VerifiedNotificationGrant
  ): Promise<{
    recipientEmail: string;
    templateId: string;
    documentTitle: string;
  }>;
}
```

Ở đây `VerifiedNotificationGrant` là **khái niệm contract**, không phải bảo đảm chỉ vì một type tên “Verified”. Khi chạy thật, token/grant phải được xác minh từ issuer đáng tin, ràng buộc audience, job, tenant, tài nguyên, scope, hạn dùng và trạng thái thu hồi.

Thông tin email vẫn cần bảo vệ theo chính sách dữ liệu. Module thông báo không nhất thiết cần tài liệu gốc, nội dung đầy đủ hoặc secret ký token.

### 5.2. Phản ví dụ: mở đường tắt tới nội bộ

```ts
// KHÔNG nên: Notification phụ thuộc implementation nội bộ.
import { DocumentEntity } from "@platform/documents/internal/entity";
import { rawDocumentsRepository } from "@platform/documents/internal/db";
import { masterKey } from "@platform/shared/secrets";

async function notify(documentId: string) {
  const document = await rawDocumentsRepository.findById(documentId);
  return emailProvider.send(document.ownerEmail, document.content);
}
```

Đường tắt này rủi ro vì:

- Module tiêu thụ phụ thuộc cấu trúc dữ liệu nội bộ và có thể tự lấy trường nhạy cảm.
- Bộ lọc tenant và quyền chia sẻ ở Documents application layer bị bỏ qua.
- Dữ liệu/credential có thể đi vào log, event và lỗi của Notifications.
- Một thay đổi ở schema nội bộ sẽ tác động nhiều module, làm review bảo mật khó hơn.
- Nếu DB credential được cấp cho Notifications, giới hạn qua import không còn ngăn được RCE truy vấn trực tiếp.

### 5.3. Hướng thay thế: event tối thiểu và public use case

```mermaid
sequenceDiagram
    participant USER as User
    participant DOC as Documents Service
    participant DATA as Scoped Document Store
    participant BROKER as Event Broker
    participant NOTIFY as Notifications

    USER->>DOC: Publish(documentId)
    DOC->>DOC: Xác thực, kiểm tra quyền publish
    DOC->>DATA: Update trong tenant và trạng thái hợp lệ
    DATA-->>DOC: Kết quả được phép
    DOC->>BROKER: DocumentPublished (event tối thiểu)
    BROKER-->>NOTIFY: Chỉ consumer được cấp ACL
    NOTIFY->>DOC: Yêu cầu details bằng identity + job grant
    DOC->>DOC: Xác minh grant, scope và trạng thái
    DOC-->>NOTIFY: NotificationDetails DTO tối thiểu
    NOTIFY->>NOTIFY: Gửi email, audit không chứa bí mật
```

Một sự kiện tối thiểu như `documentId` và `jobId` vẫn cần quyền broker và bảo vệ replay/retention. Nếu consumer có thể tự thay `documentId` và API tự tin nó chỉ vì cùng mạng, ranh giới chưa được thực thi.

### 5.4. Public contract là một cam kết bảo mật

Mỗi public API/DTO cần trả lời:

1. Consumer nào được gọi và **bằng chứng danh tính** là gì?
2. Có thể thực hiện hành động nào trên **tài nguyên** nào?
3. Trường dữ liệu nào thật sự cần, trường nào tuyệt đối không được trả?
4. Có giới hạn tenant, mục đích, số lượng, thời hạn và quota không?
5. Khi lỗi/thiếu quyền, có từ chối thay vì trả bản raw/fallback không?
6. Có cách version, deprecate và kiểm thử tương thích hay không?

Một public method quá rộng như `getAllDocuments()` khó áp dụng need-to-know hơn một use case cụ thể như `getNotificationDetailsForApprovedJob()`.

## 6. Sử dụng ports/adapters mà không làm mất ranh giới quyền

**Dependency inversion** cho phép module phụ thuộc interface thay vì chi tiết DB/cloud. Nhưng thiết kế interface phải tránh vô tình cho caller sức mạnh lớn hơn yêu cầu.

### 6.1. Interface quá rộng

```ts
// Rủi ro: module khác có thể gửi SQL tùy ý.
export interface DatabasePort {
  query(sql: string, params: unknown[]): Promise<unknown[]>;
  executeAdminCommand(command: string): Promise<void>;
}
```

Ngay cả khi implementation được inject qua dependency injection, contract trên vẫn tạo năng lực **query và quản trị tùy ý** cho mọi module sử dụng.

### 6.2. Interface theo hành động đã giới hạn

```ts
type VerifiedTenantScope = {
  tenantId: string;
  actorId: string;
};

export interface DocumentReadStore {
  findVisibleDocument(
    scope: VerifiedTenantScope,
    documentId: string
  ): Promise<DocumentView | null>;
}

export interface DocumentWriteStore {
  updateIfAllowed(
    scope: VerifiedTenantScope,
    documentId: string,
    expectedVersion: number,
    patch: ApprovedDocumentPatch
  ): Promise<"updated" | "not_found_or_forbidden" | "conflict">;
}
```

Ví dụ cho thấy việc phân tách **read**, **write** và query có scope. Các kiểu `VerifiedTenantScope`, `ApprovedDocumentPatch` phải được tạo bởi code đáng tin và xác minh tại runtime; chúng **không phải token bảo mật** chỉ vì tên gọi.

Trong hệ thống thật, việc một user được đọc tài liệu vẫn có thể phụ thuộc ACL, quyền chia sẻ, trạng thái và chính sách theo từng tài nguyên. Repository cần bảo đảm giới hạn dữ liệu; application service quyết định nghiệp vụ và xử lý sự thay đổi đồng thời.

### 6.3. Composition root có quyền dây nối, không được mở cho client

```ts
// apps/api/src/composition.ts -- ví dụ cấu trúc, không chạy độc lập.
const store: DocumentReadStore = new PostgresScopedDocumentStore(
  databasePoolWithLimitedRole
);
const policy: DocumentPolicy = new DocumentPolicyImpl();
const documents = new DocumentApplicationService(store, policy);
const controller = new DocumentController(documents);

// Chỉ controller được đưa ra HTTP routing.
// Không expose databasePoolWithLimitedRole hoặc raw repository cho route.
```

**Composition root** cần import các implementation để ghép hệ thống. Vì vậy một số dependency được phép xuất hiện **chỉ tại điểm lắp ráp**, không có nghĩa Domain hoặc Notifications được import hạ tầng tự do.

Đối với process bị chiếm, việc DI interface không ngăn mã tùy ý truy cập những object/credential khác cùng process. Giới hạn quyền DB, mạng và secret ở runtime vẫn cần thiết theo threat model.

## 7. Xác định đồ thị dependency được phép

Hãy lập chính sách rõ **module nào được biết module nào**. Ví dụ:

| Module nguồn | Được phép phụ thuộc | Không được phụ thuộc trực tiếp |
| --- | --- | --- |
| `api-gateway` | Public application API, identity verifier contract | Private DB adapters, secret của domain |
| `documents-domain` | Các value object và contract thuần đã được duyệt | HTTP, ORM, cloud SDK, Notifications internals |
| `documents-application` | Documents domain, ports, public identity claims | Notifications DB, IAM admin client |
| `documents-infrastructure` | Documents ports, DB/queue adapter cần thiết | Mã UI, admin-only API khi không có nhu cầu |
| `notifications` | Notifications domain, Documents public contract/event | Documents repository/entity/secret |
| `analytics` | Analytics contract, event/dataset đã duyệt | DB thô của Documents theo mặc định |
| `composition-root` | Public contracts và adapters cần để wiring | Không tự biến thành HTTP endpoint quản trị |
| `security-platform` | Identity/crypto primitives và policy nền tảng có kiểm soát | Không chứa shared master secret được export tùy ý |

Không có một chiều phụ thuộc áp dụng cho mọi tổ chức. Quan trọng là **mỗi cạnh được phép phải được diễn giải bằng mục đích**, có owner và có thể được kiểm tra tự động.

### 7.1. Dependency graph an toàn hơn

```mermaid
flowchart TD
    API["API Handlers"]
    DOC["Documents public application"]
    DD["Documents domain"]
    DP["Documents storage port"]
    DA["Documents DB adapter"]
    NOT["Notifications"]
    EVT["DocumentPublished contract"]
    BRO["Event adapter"]
    ID["Verified identity contract"]

    API --> DOC
    API --> ID
    DOC --> DD
    DOC --> DP
    DA -. "Implements" .-> DP
    DOC --> EVT
    BRO --> EVT
    NOT --> EVT
    NOT -. "Public API, quyền hẹp" .-> DOC
```

Graph không hiển thị tất cả quan hệ runtime. Sau khi thiết kế import graph, còn phải lập **runtime call graph** với network, principal, data ownership, IAM và quyền DB để thấy những đường mà source graph không biểu diễn.

### 7.2. Circular dependency là dấu hiệu cần xem xét

Khi `Documents → Notifications → Documents` ở cấp code:

- Hai module biết internals của nhau, khó thay đổi riêng.
- Quyền và policy dễ bị phân tán qua những callback ẩn.
- Dễ xuất hiện vòng gọi runtime, retry lặp và sự cố lan truyền.
- Không rõ module nào sở hữu sự kiện, dữ liệu và quyết định quyền.

Hướng xử lý có thể là rút **contract hoặc domain event** ra một giao diện nhỏ, hoặc tách use case để một module phát sự kiện, module khác tiêu thụ. Không nên tạo một `shared` package chứa cả repository, admin SDK và toàn bộ entity chỉ để graph hết vòng.

## 8. Quy tắc import và package boundary trong codebase

### 8.1. Tách public API khỏi internal implementation

Một cấu trúc tham khảo:

```text
packages/
  documents/
    src/
      public.ts
      domain/
      application/
      internal/
        postgres-repository.ts
        permissions.ts
  notifications/
    src/
      public.ts
      application/
      internal/
  contracts/
    src/
      document-published.ts
apps/
  api/
    src/
      composition.ts
      routes/
```

Module `notifications` nên import từ `@platform/documents/public` hoặc contract đã được duyệt, không import `../documents/src/internal/postgres-repository`.

### 8.2. Export có chủ đích

```json
{
  "name": "@platform/documents",
  "private": true,
  "exports": {
    ".": "./dist/public.js",
    "./public": "./dist/public.js"
  },
  "types": "./dist/public.d.ts"
}
```

Đây là ví dụ **package exports cho một gói đã build**, phải điều chỉnh theo trình biên dịch, hệ module và công cụ thực tế. Nó giúp giới hạn subpath có thể import qua tên package nhưng **không tự ngăn mọi đường import tương đối vào source** trong cùng repository.

Cần kết hợp:

- Quy tắc static analysis/lint cho path module.
- Kiểm tra dependency graph hoặc architecture test trong CI.
- Build/package boundaries phù hợp công cụ.
- Review thay đổi public exports và quyền hạ tầng.
- Runtime enforcement khi nguy cơ từ tiến trình bị chiếm vượt khả năng bảo vệ của source-level rule.

### 8.3. Ví dụ kiểm tra dependency graph

Đây là **mã giả JavaScript** cho bước CI sau khi công cụ build đã cung cấp danh sách các cạnh đã chuẩn hóa theo module. Không phụ thuộc một trình lint cụ thể.

```js
const allowed = new Map([
  ["api", new Set(["documents-public", "identity-public"])],
  ["documents-application", new Set(["documents-domain", "documents-port"])],
  ["documents-db-adapter", new Set(["documents-port", "db-driver"])],
  ["notifications", new Set(["document-event-contract", "email-port"])],
  ["composition", new Set([
    "documents-public", "documents-db-adapter",
    "notifications", "identity-public"
  ])]
]);

function validateEdges(edges) {
  const violations = [];
  for (const { from, to } of edges) {
    if (!allowed.get(from)?.has(to)) {
      violations.push(from + " -> " + to);
    }
  }
  if (violations.length > 0) {
    throw new Error("Forbidden module dependencies:\n" +
      violations.join("\n"));
  }
}

// Input minh họa; trong CI, edges phải lấy từ một công cụ phân tích
// cả imports và references theo mô hình repo đã thống nhất.
const edges = [
  { from: "api", to: "documents-public" },
  { from: "notifications", to: "document-event-contract" }
];
validateEdges(edges);
```

Trong triển khai thực, cần xác định cách công cụ xử lý **re-exports, alias paths, dynamic imports, generated code, test-only dependencies, package-level edges và monorepo workspace links**. Một đoạn script chỉ quét `import` tĩnh có thể bỏ qua đường runtime hoặc biến thể khác.

### 8.4. Đừng thêm ngoại lệ vô hạn

Một rule `allow all internal imports for migration` có thể giúp code biên dịch nhưng làm mất mục đích phân lớp. Khi thực sự cần ngoại lệ:

1. Ghi rõ **cạnh dependency** nào được phép tạm.
2. Ai là owner và ai duyệt rủi ro?
3. Vì sao không thể chuyển sang public contract ngay?
4. Ngoại lệ có ngày hết hạn và test bảo vệ phạm vi không?
5. Có kế hoạch loại bỏ cùng milestone đo được không?

Không để warning CI trở thành danh sách hàng trăm vi phạm bị bỏ qua vô thời hạn.

## 9. Shared library: không biến common thành đường đặc quyền chung

Tạo package `shared` thường là cách giảm trùng lặp code. Nhưng package chung cũng dễ trở thành nơi “đổ tất cả vào”:

```text
shared/
  date-utils.ts
  string-utils.ts
  jwt-admin-signing-key.ts
  db-admin-client.ts
  all-tenants-repository.ts
  global-permissions.ts
```

Khi mọi module được import `shared/*`, công cụ bảo mật khó phân biệt nhu cầu hợp lệ với truy cập quyền cao.

### 9.1. Tách theo bản chất và quyền

- **Pure utilities:** format ngày, tính toán thuần, validate dữ liệu chung; ít trạng thái và không có credential.
- **Public contracts:** message schema và interface tối thiểu, có version và owner.
- **Security primitives:** wrapper dùng thuật toán/thư viện được đánh giá; API nhỏ, không tự expose master key.
- **Privileged adapters:** DB admin, signing service, KMS operations, IAM change client; chỉ module được phép mới sử dụng, không đưa vào common util.
- **Composition/configuration:** điểm wiring và quyết định môi trường; không được các module nghiệp vụ import để lấy secret.

Nếu một module chỉ cần xác minh chữ ký JWT, nó nên phụ thuộc **verifier contract và public keys theo chính sách**, không import service phát hành token chứa private key.

### 9.2. Một “security module” có thể là điểm xâm phạm tập trung

Một bộ thư viện chuẩn hóa auth, crypto và audit có thể tốt. Nhưng nếu nó chứa một helper `runAsAdmin()`, `skipAuthorization()` hoặc export credential dùng chung, mức độ phụ thuộc vào thư viện này trở thành đường mở quyền.

Phải thiết kế API theo nguyên tắc **chỉ công bố năng lực tối thiểu**, khóa down cấu hình nguy hiểm, dùng danh tính được xác minh ở runtime và cấm consumer tự chọn quyền cao tùy ý.

## 10. Dependency runtime: mạng và service identity cũng là đồ thị

Một codebase chỉ import đúng contract vẫn có thể để một service tự gọi endpoint admin của service khác nếu mạng mở và credential quá rộng.

```mermaid
flowchart LR
    WEB["Web API<br/>principal đã xác thực"]
    DOC["Documents Service<br/>data owner"]
    NOT["Notifications<br/>scope gửi thông báo"]
    KMS["Key Service<br/>policy theo workload"]
    DB[("Documents DB<br/>role hạn chế")]
    ADMIN["Admin Control Plane<br/>đặc quyền cao"]

    WEB -->|"document actions"| DOC
    DOC -->|"Scoped DB queries"| DB
    DOC -->|"Use key theo mục đích"| KMS
    DOC -->|"Event tối thiểu"| NOT
    NOT -. "Không được cấp quyền" .-> ADMIN
```

### 10.1. Mỗi cạnh runtime cần có contract bảo mật

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Caller** | Service nào thực sự gọi, danh tính workload được xác minh ở đâu? |
| **Destination** | Endpoint/tài nguyên nào; có đường admin phụ ngoài sơ đồ không? |
| **Authentication** | TLS/mTLS/token được kiểm chứng như thế nào? |
| **Authorization** | Action, audience, scope, tenant, resource và trạng thái có được kiểm tra tại nơi nhận? |
| **Data** | Những trường nào đi qua, có dữ liệu dư/secret không? |
| **Failure mode** | Đích timeout/không sẵn sàng thì caller có bỏ AuthZ hoặc trả dữ liệu raw không? |
| **Availability** | Retry/circuit breaker có làm cạn tài nguyên hoặc nhân đôi hành động nhạy cảm? |
| **Audit** | Có thể quy thuộc actor, executor và kết quả không? |
| **Owner/version** | Ai quản lý contract, version và thay đổi quyền? |

**Network segmentation** làm giảm khả năng kết nối, nhưng không tự thay thế phân quyền ứng dụng. Một endpoint qua mTLS có thể vẫn trả sai tenant nếu backend tin `tenantId` từ payload.

### 10.2. Không để service tự sửa ranh giới của mình

Đôi khi đội phát triển cho app quyền sửa IAM/RBAC, broker ACL hoặc NetworkPolicy để tự “đăng ký dependency” khi start. Như vậy RCE trong app có thể biến một dependency runtime thành khả năng mở thêm quyền.

Những thao tác thay đổi ranh giới bảo mật nên thuộc **control plane/automation có thẩm quyền riêng**, review và audit; app runtime chỉ có quyền sử dụng dependency được duyệt. Đây là áp dụng kết hợp của layering và separation of duties.

## 11. Data ownership: dependency nguy hiểm nhất có thể là bảng chung

Giả sử Notifications chỉ import public event contract nhưng nhận một database password chung có quyền `SELECT` trên toàn bộ bảng Documents. Đồ thị source code có thể vượt kiểm tra, nhưng ranh giới dữ liệu **vẫn bị phá** khi Notifications bị chiếm.

### 11.1. Ba cách tương tác dữ liệu

| Mô hình | Lợi ích | Rủi ro/đánh đổi |
| --- | --- | --- |
| Module B query bảng module A trực tiếp | Nhanh, ít call runtime | Bypass policy của A, phụ thuộc schema, khó audit theo hành động |
| Module B gọi API do A sở hữu | A kiểm soát policy và DTO | Tăng latency, cần xử lý outage và bảo vệ service-to-service |
| Module A phát event/dataset đã phân loại | B không cần truy vấn A cho mỗi hành động | Event retention/replay, stale data, ACL và phiên bản schema |

Mục tiêu không phải bắt mọi query đi qua HTTP. Trong một **modular monolith**, data access vẫn có thể gọi method trong process, nhưng quyền truy cập phải đi qua use case/port thích hợp, cùng với giới hạn quyền DB khi threat model cần.

### 11.2. Ví dụ SQL: scope trong repository

```sql
SELECT document_id, title, publication_status
FROM documents
WHERE tenant_id = :verified_tenant_id
  AND document_id = :requested_document_id
LIMIT 1;
```

`:verified_tenant_id` phải đến từ ngữ cảnh đã xác minh, không phải query param của client tự khai. Nếu Documents cần kiểm tra quyền theo từng user/tài liệu, điều kiện tenant là **cần nhưng có thể chưa đủ**. Service phải xác minh ACL và trạng thái phù hợp.

### 11.3. Row-Level Security và giới hạn

Trong database hỗ trợ RLS, policy có thể giảm rủi ro từ query bỏ sót tenant scope. Tuy nhiên, phải xem:

- DB role của ứng dụng có bypass RLS hoặc sở hữu bảng khiến policy không được áp dụng như dự kiến không?
- Tenant context được đặt bằng nguồn đáng tin, trong transaction phù hợp, tránh rò context qua connection pool không?
- Một process bị RCE có thể tự đặt tenant context và chạy SQL tùy ý không?
- Có đường maintenance, export, backup hoặc analytics dùng role đặc quyền không?

RLS giúp tăng phòng vệ nhưng **không biến mọi process dùng chung DB account thành những khoang độc lập tuyệt đối**. Khi cần mức cô lập cao hơn, cân nhắc role/schema riêng, dịch vụ dữ liệu tách biệt hoặc phân vùng dữ liệu phù hợp.

## 12. Các đường vòng ít được nghĩ tới

| Đường vòng | Dependency không được kiểm soát | Kết quả có thể xảy ra |
| --- | --- | --- |
| **Search index** | Notifications/Analytics đọc index chứa mọi tài liệu | Lộ title, snippet hoặc metadata trái quyền |
| **Shared cache** | Cache key thiếu actor/tenant hoặc không kiểm tra quyền khi phân phối | Dữ liệu của user/tenant khác được trả lại |
| **Event broker** | Consumer mới được subscribe mọi topic | Nhận dữ liệu hoặc replay lịch sử không cần thiết |
| **DLQ/observability** | Full payload gửi đến kho debug chung | Nội dung nhạy cảm xuất hiện ngoài module owner |
| **Object storage** | Worker có credential đọc mọi bucket/path | Bỏ qua Documents API bằng link lưu trữ trực tiếp |
| **Batch export** | Job nền sử dụng repository/query toàn cục | Xuất dữ liệu ngoài phạm vi người yêu cầu |
| **Signed URL** | Link phát quá rộng hoặc TTL dài | Dữ liệu tiếp tục được tải dù quyền của user đã thay đổi |
| **Admin/maintenance CLI** | Import trực tiếp privileged adapter | Người vận hành có đường bypass chưa audit |
| **Feature flag** | Cấu hình tạm bỏ qua AuthZ | Một thay đổi config biến public API thành toàn quyền |

Chỉ kiểm tra import graph không chứng minh những đường này đã đóng. Phải kiểm tra **toàn bộ hành trình dữ liệu**, từ nguồn đến nơi lưu, cache, log và consumer.

## 13. Third-party dependency và supply-chain boundary

Giới hạn dependency còn bao gồm thư viện, SDK và công cụ build từ bên ngoài. Một package chạy trong Document Service thường có **quyền process của Document Service**, không được hệ điều hành tự động hạn chế chỉ vì package là “thư viện”.

### 13.1. Câu hỏi khi thêm package

1. Chức năng này có thật sự cần dependency mới, hay một primitive chuẩn đã có đáp ứng?
2. Package và transitive dependencies có được duy trì và cập nhật bảo mật không?
3. Có chạy mã ở **build/install time** hoặc tải mã/tài nguyên động lúc chạy không?
4. Có yêu cầu network, filesystem, credential hay quyền cloud ngoài nhiệm vụ không?
5. Nếu bị chiếm, package có thể tiếp cận dữ liệu và secret nào trong process?
6. Có cách tách parser/mã ít tin cậy sang sandbox hoặc worker quyền hẹp không?
7. Có lockfile, quy trình pin/update version, kiểm tra provenance/artifact và phát hiện lỗ hổng phù hợp không?
8. Khi thay phiên bản, test có phát hiện thay đổi API, permission và hành vi fail-open không?

Không nên kết luận “một package nhỏ thì an toàn” hoặc “dự án nổi tiếng thì không cần đánh giá”. **Số package ít hơn** có thể giảm bề mặt, nhưng bảo mật còn phụ thuộc chất lượng, cập nhật và quyền mà package nhận.

### 13.2. Tách parser khỏi logic giữ credential

Một module nhận tệp PDF hoặc ảnh có bề mặt parser rộng. Thay vì cho thư viện đó chạy trong API giữ session, signing key và DB credential rộng, có thể chuyển xử lý sang worker/sandbox với identity, dữ liệu, quota và egress hẹp.

Lưu ý: sandbox không làm parser trở nên tuyệt đối an toàn; nó nhằm **giảm blast radius** nếu dependency bị khai thác. Đừng đưa credential của API chính vào sandbox rồi coi đã tách rủi ro.

### 13.3. Dependency ở build pipeline

Lệnh cài package, plugin compiler, CI action và build script cũng là dependency có thể thực thi mã trong môi trường build. Nếu build job giữ credential deploy production hoặc khóa ký không cần thiết, một package độc hại có thể lấy những năng lực đó.

Tách build, artifact signing, release và IAM; credential cấp đúng lúc/đúng việc, hạn chế môi trường runner và quyền của dependency. Một thư viện chỉ dùng trong development vẫn có thể là đường supply-chain nếu build chạy mã của nó.

## 14. Thay đổi module mà không phá contract

Giới hạn dependency cần đi cùng chiến lược tiến hóa hợp đồng. Một module có thể có mười consumer đang phụ thuộc public API; thay đổi bất cẩn có thể tạo đường bỏ qua chính sách để “tương thích nhanh”.

### 14.1. Contract versioning và compatibility

| Thay đổi | Nguy cơ | Cách kiểm soát |
| --- | --- | --- |
| Thêm trường nhạy cảm vào entity | Consumer nhận thêm dữ liệu nếu spread object | DTO allowlist và schema review |
| Thêm scope `admin` vào token | Consumer cũ có quyền rộng ngoài dự kiến | Audience/action/resource cụ thể, compatibility tests |
| Đổi tên API hoặc event | Consumer fail và tự fallback sang đường DB | Version contract, migration và tắt đường bypass |
| Thay semantics của lỗi `NOT_FOUND` | Consumer xử lý sai trạng thái quyền | Contract tests, quy tắc fail-secure |
| Thêm đường retry/callback | Trùng hành động hoặc vòng gọi runtime | Idempotency, timeout, retry budget và tracing |
| Chuyển ownership bảng dữ liệu | Hai module cùng ghi một bản ghi | Kế hoạch chuyển đổi owner, quyền DB và consistency |
| Thay library auth/crypto | Khác cách xác minh token hoặc xử lý lỗi | Regression/negative tests theo threat model |

Khi ngừng contract cũ, phải kiểm kê ai còn dùng, xác minh quyền và chặn đường gọi legacy không được phép. **Không duy trì endpoint yếu vĩnh viễn chỉ để tránh sửa một consumer.**

### 14.2. Consumer-driven contract test

Một consumer có thể xác minh những trường mình cần và những trường **không được phép nhận**:

- Notification nhận `recipientEmail`, `templateId`, không nhận `documentBody` hoặc `accessToken`.
- Analytics chỉ nhận số liệu được duyệt, không nhận toàn bộ hồ sơ người dùng.
- Preview Worker chỉ lấy tài liệu theo job grant còn hiệu lực.
- SDK phía client không tự được cấp phương thức `getAllTenants()`.

Test hợp đồng còn cần kiểm tra **authorization**, không chỉ schema khớp. Một response đúng JSON nhưng trả dữ liệu của tenant khác vẫn là lỗi bảo mật nghiêm trọng.

## 15. Dependency availability: không phá quyền khi một module lỗi

Tách module thường đưa thêm lời gọi mạng, đồng nghĩa có nhiều trạng thái lỗi. Rủi ro lớn là thiết kế fallback để tăng sẵn sàng nhưng làm yếu ranh giới quyền.

| Lỗi dependency | Hành vi an toàn có thể áp dụng | Phản ví dụ |
| --- | --- | --- |
| Identity verifier không khả dụng | Không xác thực request mới bằng dữ liệu tự khai | Tạm chấp nhận mọi `X-User-Id` |
| Documents policy lỗi | Không cấp quyền đọc/xuất mới thiếu chứng cứ | Gọi thẳng repository không scope |
| Public contract trả timeout | Retry có giới hạn hoặc báo lỗi rõ | Tự đổi sang DB admin credential |
| Broker unavailable | Ghi outbox/queue bền vững nếu thiết kế cho phép | Bỏ qua kiểm tra quyền rồi gửi mail trực tiếp chứa raw entity |
| KMS không cho giải mã | Không trả dữ liệu không xác thực hoặc bản rõ dự phòng | Đọc file chưa mã hóa từ thư mục tạm |
| Cache trống hoặc stale | Tính lại qua đường đã kiểm tra quyền | Trả bản cache global cho mọi user |
| Data API không có dữ liệu | Trả lỗi hoặc trạng thái phù hợp, không mở rộng phạm vi | Query `SELECT *` để “tìm cho ra” |
| Deploy policy fail | Không tự nới IAM/NetworkPolicy trái chuẩn | Mở toàn bộ egress và gắn admin role |

**Fail securely** không có nghĩa phải tắt mọi dịch vụ. Những chức năng public hoặc không phụ thuộc một policy lỗi có thể tiếp tục. Nhưng đường xử lý thay thế **không được có quyền rộng hơn** đường chuẩn.

### 15.1. Retry cũng là một dependency

Retry không giới hạn có thể gây **cascading failure** khi một module chậm. Với hành động tạo bản ghi, gửi tiền hoặc gửi thông báo, retry có thể nhân đôi hiệu ứng nếu không có idempotency.

Cần phân loại lỗi có thể retry, đặt timeout/budget, correlation, backoff và idempotency key theo chức năng. Không coi lỗi AuthZ là lỗi kết nối tạm và retry với credential quản trị.

## 16. Đo mức độ coupling và phạm vi xâm phạm

Không nên đánh giá kiến trúc chỉ bằng “số module” hoặc “độ sâu của thư mục”. Các chỉ số gợi ý:

| Chỉ số | Điều cần hiểu |
| --- | --- |
| Cạnh import trái policy | Có module nào dùng internal implementation của module khác không? |
| Số consumer của privileged adapter | Những điểm nào có thể thao tác DB/KMS/IAM quyền cao? |
| Số module dùng shared credential | Có thể thu hồi riêng một module hay phải thay cả hệ thống? |
| Số public API trả entity raw | Dữ liệu có được giới hạn theo use case không? |
| Cross-module DB reads/writes | Module owner còn kiểm soát đầy đủ dữ liệu không? |
| Runtime calls không có workload identity | Có đường tin caller chỉ vì ở mạng nội bộ không? |
| Số dependency transitive chưa được review | Bề mặt supply chain có được kiểm soát? |
| Circular dependencies | Có ownership và policy bị phân tán không? |
| Outage propagation | Một module lỗi có gây retry storm hoặc fail-open ở nơi khác không? |
| Drift giữa đồ thị mong muốn và thực tế | Deploy, IAM, broker, service mesh có thay đổi ngoài phê duyệt không? |

Chỉ số cần được đánh giá theo rủi ro. Một cạnh mới tới thư viện mã hóa được đánh giá và API hẹp có thể hợp lệ; một cạnh duy nhất tới `AdminRepository` có thể nguy hiểm hơn mười cạnh thuần tính toán.

## 17. Kiểm thử kiến trúc và kiểm thử bảo mật runtime

Một bộ kiểm thử tốt cần chứng minh **hai điều độc lập**:

1. Đồ thị module tuân thủ policy tại thời điểm build.
2. Danh tính, dữ liệu và kết nối thực tế không cho đường vòng tại runtime.

### 17.1. Ma trận kiểm thử

| Nhóm | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **Import boundary** | Notifications import Documents internal repository | CI/lint/build policy từ chối |
| **Dependency direction** | Domain import HTTP controller hoặc ORM adapter | Architecture test thất bại |
| **Cyclic dependency** | Thêm vòng Documents → Notifications → Documents | Được phát hiện và review/từ chối theo policy |
| **Public API** | Consumer gọi Documents chỉ qua contract được duyệt | Build/integration test chạy đúng |
| **Excessive fields** | Thêm trường `secret` vào entity nguồn | Notification DTO/event không tự lộ trường mới |
| **Service AuthZ** | User tenant A gọi API lấy tài liệu tenant B | Bị từ chối |
| **Direct DB bypass** | Notification dùng identity thật thử đọc Documents DB | DB/Data API từ chối |
| **Runtime network** | Notifications gọi admin/control plane không cần thiết | Network/endpoint từ chối |
| **Secret boundary** | Preview Worker thử đọc signing key hoặc provider admin key | IAM/KMS từ chối |
| **Event subscription** | Consumer không có ACL đăng ký topic nhạy cảm | Broker từ chối |
| **Cache/search** | User khác quyền truy cập kết quả cũ | Không trả dữ liệu ngoài quyền |
| **Outage** | Documents policy/API không khả dụng | Không fallback sang repository toàn quyền |
| **Supply chain** | Thư viện mới xuất hiện hoặc thay quyền install/build | Quy trình review/CI phát hiện |
| **Drift** | Manifest cấp thêm service account/volume/DB role | CI/admission hoặc giám sát báo lệch policy |
| **Positive path** | Publish tài liệu hợp lệ, gửi notification | Chạy đúng mà không cần quyền DB rộng |

### 17.2. Đánh giá module bằng một cuộc “cố tình bỏ kiểm tra”

Trong môi trường thử nghiệm được cho phép, có thể thực hiện **mutation test**:

1. Tạm bỏ bộ lọc tenant ở một repository adapter.
2. Xác nhận integration/security test phát hiện truy cập trái tenant.
3. Tạm import internal repository từ Notifications.
4. Xác nhận architecture rule báo lỗi.
5. Thêm một trường nhạy cảm vào `DocumentEntity`.
6. Xác nhận test DTO không cho trường đó đi qua hợp đồng công khai.

Không làm thử nghiệm xâm nhập, xóa dữ liệu hoặc thay policy ở môi trường ngoài phạm vi được ủy quyền. Mục tiêu là chứng minh các **bất biến được kiểm thử**, không phải chỉ có tài liệu kiến trúc.

### 17.3. Một bài kiểm thử có thể “xanh giả”

Unit test cho `DocumentPolicy.canRead()` trả `false` đúng nhưng Notifications không gọi policy vì đã có đường SQL trực tiếp. Hãy thêm **end-to-end test** dùng workload identity thật của Notifications cố truy cập Documents data API/DB; kỳ vọng bị chặn tại **điểm thực thi quyền**.

Quy tắc import giúp tránh lỗi lập trình; runtime test giúp phát hiện quyền triển khai quá rộng. Hai loại test này bổ trợ, không thay thế nhau.

## 18. Quy trình review một dependency mới

Trước khi chấp nhận pull request có dependency giữa module, đặt câu hỏi:

1. **Mục đích:** use case mới cần dữ liệu/năng lực gì; đã có public contract đáp ứng chưa?
2. **Chủ sở hữu:** module nào sở hữu chính sách và tài sản liên quan?
3. **Chiều phụ thuộc:** cạnh này đi từ lớp phù hợp hay phá hướng Domain → Port?
4. **Dữ liệu:** có truyền nguyên entity, secret, thông tin khách hàng hay metadata không cần thiết không?
5. **Quyền:** có cấp thêm IAM/DB role, signing key, secret hoặc egress mới không?
6. **Đường vòng:** consumer có thể tự gọi repository, object storage, admin API hoặc broker khác không?
7. **Thất bại:** module đích lỗi thì caller có fallback thiếu an toàn không?
8. **Thay đổi:** contract được version và có kế hoạch chuyển consumer không?
9. **Kiểm chứng:** architecture test, contract test, negative authorization test và runtime permission test đã có chưa?
10. **Vận hành:** chủ thể nào có thể sửa rule dependency, IAM và admission; có audit/approval độc lập không?

### 18.1. Biểu mẫu policy rút gọn

```yaml
# Ví dụ thiết kế: KHÔNG phải cấu hình cho một tool cụ thể.
dependencyPolicy:
  sourceModule: notifications
  allowedTarget: documents-public
  purpose: "Lấy nội dung thông báo của job được xác minh"
  forbiddenTargets:
    - documents-internal
    - documents-db-admin
    - identity-signing-keys
  runtime:
    identity: notifications-prod
    audience: documents-api
    actions:
      - notification-details:read
  data:
    allowedFields:
      - recipientEmail
      - templateId
      - documentTitle
  owner: documents-team
  reviewRequired: true
```

Ví dụ mô tả **ý định chính sách**, không tự tạo enforcement. Cần chuyển nó thành rule cho công cụ dependency, IAM, API authorization, network và kiểm thử phù hợp; không nên coi có file YAML như đã bảo vệ xong hệ thống.

## 19. Di trú từ modular monolith nhiều đường chéo

Một hệ thống lâu năm thường có nhiều dependency chéo, shared DB và util chung. Không nên cố xóa mọi cạnh ngay trong một lần thay đổi lớn nếu chưa xác định được tác động.

### 19.1. Các giai đoạn thực tế

**Bước 1 — Vẽ trạng thái hiện tại.** Lập import graph, runtime call graph, bản đồ data ownership, secret consumers và role DB. Đánh dấu đường có quyền cao, dữ liệu nhạy cảm và dependency không có owner.

**Bước 2 — Chọn ranh giới ưu tiên.** Ví dụ Documents sở hữu tài liệu, Notifications chỉ biết thông báo; chặn dependency mới vào internals và dừng cấp credential DB toàn quyền cho consumer mới.

**Bước 3 — Tạo public contract nhỏ.** Thiết kế API/event/port dùng cho từng use case, dữ liệu tối thiểu và chính sách phân quyền rõ. Có test chứng minh contract hoạt động hợp lệ và từ chối sai tenant/scope.

**Bước 4 — Thay đường truy cập chéo.** Chuyển từng consumer từ raw repository/import trực tiếp sang public use case. Với shared DB, tách role hoặc chuyển data access sang owner có policy.

**Bước 5 — Tách credential và quyền.** Cấp workload identity riêng, thu hẹp network, secrets và DB grants, kiểm tra không có đường runtime bỏ qua hợp đồng mới.

**Bước 6 — Cưỡng chế tự động.** Bật architecture rule ở CI, bảo vệ policy ở deployment/admission; ngoại lệ còn lại có owner, thời hạn và kế hoạch đóng.

**Bước 7 — Thu hồi đường cũ.** Gỡ public export và adapter legacy không cần thiết; thu hồi shared credential cũ ở nơi thực thi quyền, kiểm tra các consumer đã chuyển xong.

**Bước 8 — Theo dõi drift.** Đối chiếu trạng thái production, thống kê dependency vi phạm và kiểm thử sau thay đổi cấu hình.

### 19.2. Tránh migration gây “security regression”

Trong giai đoạn chuyển tiếp, có thể phải duy trì cả API cũ và mới. Không cho API cũ tiếp tục quyền rộng không giới hạn vì sợ ảnh hưởng client. Hãy đặt thời hạn, ghi audit, giới hạn nguồn/permission và có bước kiểm chứng **không còn consumer cũ** trước khi tắt.

Nếu một giai đoạn thất bại, rollback cần giữ các invariant bảo mật. Không tự mở quyền DB hoặc bật `skipAuthorization` chỉ để tương thích với phiên bản trước.

## 20. Tình huống thực hành: thêm notification cho tài liệu mật

### 20.1. Hiện trạng

```text
MONOREPO
  modules/documents/
    application/document-service.ts
    internal/repository.ts
    internal/authorization.ts
  modules/notifications/
    notification-service.ts
  modules/identity/
    signing-key.ts
  shared/
    db-admin.ts
    utils.ts

Runtime:
  documents và notifications dùng cùng DB_USER=app_shared.
  DB user có quyền SELECT mọi tenant và UPDATE bảng documents.
  Notifications có thể gọi API /admin/reindex trong mạng nội bộ.
  Event DocumentPublished chứa toàn bộ DocumentEntity.

Yêu cầu mới:
  Khi tài liệu được phát hành, gửi email chứa title và link được phép.

Pull request đề xuất:
  notifications import documents/internal/repository
  notifications import shared/db-admin
  notifications đọc DocumentEntity rồi gửi email
  Nếu Documents API timeout, fallback query SQL trực tiếp
```

### 20.2. Nhiệm vụ

1. Xác định ít nhất **sáu dependency hoặc quyền không cần thiết**, phân loại build-time, runtime, data và authority.
2. Vẽ kiến trúc đích với public Documents contract, Notifications, event broker, identity verifier, data boundary và audit.
3. Thiết kế `NotificationDetails` DTO chỉ gồm trường cần thiết; giải thích tại sao không gửi toàn bộ `DocumentEntity`.
4. Định nghĩa module ownership, hướng phụ thuộc và ít nhất ba cạnh import bị cấm.
5. Đề xuất cách thay `app_shared` hoặc biện pháp bù trừ nếu chưa thể tách role DB ngay.
6. Đặt chính sách khi Documents API lỗi sao cho Notifications **không** được đọc dữ liệu bằng đường quyền cao.
7. Viết ít nhất **năm negative tests** và hai positive tests ở cả CI và runtime.
8. Lập kế hoạch rollout thu hồi direct DB access, có rollback không phá ranh giới và chỉ số theo dõi.

### 20.3. Gợi ý đối chiếu

**Rủi ro:** import internal repository; shared DB admin client; event gửi raw entity; Notifications dùng DB role mọi tenant; network cho gọi admin API; fallback SQL khi outage; nếu module có quyền dùng signing key của Identity thì còn thêm quyền nghiêm trọng.

**Thiết kế:** Documents sở hữu dữ liệu và policy. Nó phát sự kiện trạng thái tối thiểu. Notifications xác thực bằng identity riêng, nhận job scope hẹp và chỉ gọi Documents public API để lấy recipient/title/link theo quyền. Data/API kiểm tra tenant, tài nguyên, thời hạn và tính hợp lệ của job. Broker ACL bảo vệ event; Notifications không có quyền DB Documents hoặc admin endpoint.

**Bộ test:** import internal bị CI chặn; tenant A không lấy notification details của tenant B; consumer không được phép không subscribe topic; Notifications không đọc trực tiếp DB; API lỗi không dẫn đến query admin; payload event thêm trường nhạy cảm không tự lộ; thông báo hợp lệ vẫn gửi; quyền job hết hạn bị từ chối.

**Giới hạn còn lại:** nếu API và Notifications cùng process và có quyền DB toàn cục, source boundary không chống lại RCE; cần đánh giá runtime isolation và quyền DB phù hợp với threat model.

## 21. Architecture Decision Record (ADR) mẫu

```text
ADR-068: Giới hạn dependency giữa Documents và Notifications

Bối cảnh:
- Documents chứa dữ liệu tài liệu nhiều tenant và chính sách truy cập.
- Notifications chỉ cần dữ liệu tối thiểu để gửi email.
- Legacy code import repository và dùng shared DB role, tạo đường bypass.

Quyết định:
- Documents là data/policy owner của tài liệu.
- Notifications chỉ phụ thuộc public contract và event đã duyệt.
- Không cho Notifications import internals/DB adapter của Documents.
- Domain không phụ thuộc framework, ORM hoặc cloud implementation.
- Data API giới hạn job, tenant, resource, action và thời hạn ở nơi nhận.
- Module chỉ nhận DTO/event tối thiểu theo mục đích.
- Tách workload identity và DB role theo chức năng; giảm shared secrets.
- Architecture rules ở CI, negative tests và runtime permission tests.
- Đường lỗi không fallback sang admin DB hoặc bỏ qua AuthZ.

Phương án cân nhắc:
- Giữ direct repository access và chỉ bổ sung code review.
- Dùng shared util chứa mọi repository để giảm số import.
- Tạo public Documents API hoặc contract có scope hẹp.

Lý do:
- Một consumer bị chiếm không được mặc nhiên có quyền đọc mọi dữ liệu.
- Ranh giới use case và ownership giúp kiểm tra, audit và thay đổi an toàn.

Đánh đổi:
- Thêm public contract, policy tests, adapter và dependency runtime.
- Phải xử lý retry, idempotency và outage mà không mở quyền mới.
- Di trú schema và DB roles cần tiến hành từng giai đoạn.

Kiểm chứng:
- Import chéo internals bị CI từ chối.
- Notification payload không chứa nội dung hoặc secret không cần thiết.
- Notifications identity không thể đọc trực tiếp Documents DB/admin API.
- Sai tenant, sai job, hết hạn hoặc thiếu quyền bị Data API từ chối.
- Documents outage không biến thành truy vấn DB toàn cục.
- Publish và gửi thông báo hợp lệ vẫn hoạt động.

Rủi ro còn lại:
- RCE trong cùng process có thể vượt ranh giới code nếu quyền runtime rộng.
- Shared infrastructure như IdP, DB và CI vẫn có nguy cơ tập trung quyền;
  cần least privilege, phân tách trách nhiệm và giám sát.
```

## 22. Checklist trước khi triển khai

- [ ] Đã xác định module owner của dữ liệu, chính sách, contract và các tài sản nhạy cảm.
- [ ] Có dependency graph của code và runtime call graph với phạm vi tin cậy rõ.
- [ ] Quy tắc import giới hạn internals và chiều phụ thuộc, không chỉ dựa vào convention.
- [ ] Domain/use case phụ thuộc contract nhỏ; framework/DB/SDK thuộc adapter phù hợp.
- [ ] Composition root chỉ wiring implementation, không mở đường quyền cao cho client.
- [ ] Module chỉ công bố public API/DTO/event cần thiết, không export raw entity hoặc admin client.
- [ ] Shared packages không trở thành nơi cấp master secret, IAM admin hoặc repository toàn cục.
- [ ] Circular dependencies đã được loại bỏ hoặc có lý do/kiểm soát riêng.
- [ ] Service-to-service xác minh caller, audience, scope, tenant, tài nguyên và hành động.
- [ ] Không có service tiêu thụ nào cần truy cập trực tiếp database của module owner khi không được phê duyệt.
- [ ] DB role, NetworkPolicy, secret và workload identity được giới hạn theo nhiệm vụ.
- [ ] Event, search, cache, logs, object storage và batch export không tạo đường vòng.
- [ ] Third-party và transitive dependencies có quy trình chọn, vá, pin và review phù hợp.
- [ ] Build, release và runtime không dùng chung credential quyền cao không cần thiết.
- [ ] Khi dependency lỗi, không fallback sang truy cập quyền rộng hay bỏ AuthZ.
- [ ] Retry, timeouts, circuit breaker và idempotency đã được thiết kế cho luồng mới.
- [ ] Thay đổi public contract có version/compatibility tests và kế hoạch ngừng legacy.
- [ ] CI thực thi architecture rule; ngoại lệ có owner, phạm vi và thời hạn.
- [ ] Negative tests ở data boundary, API, IAM, network và import graph đều đạt.
- [ ] Đã giả lập một component bị chiếm để đánh giá blast radius, không chỉ đọc sơ đồ.
- [ ] Có kiểm tra drift trong quyền DB/IAM, runtime service identity và dependency thực tế sau deploy.
- [ ] Quyết định, đánh đổi và giới hạn còn lại được ghi trong ADR.

## 23. Câu hỏi tự đánh giá

1. “Giới hạn dependency” khác gì với việc chỉ giảm số câu lệnh `import`?
2. Vì sao module Notifications import repository của Documents có thể là vấn đề bảo mật, không chỉ là vấn đề maintainability?
3. Hướng phụ thuộc giữa domain, use case, port và adapter nên được tổ chức ra sao?
4. Composition root có được phép import infrastructure adapter không? Vì sao?
5. TypeScript interface hoặc DTO có đủ để bảo vệ trước RCE trong cùng process không?
6. Vì sao một public API có tên `getAll()` khó đáp ứng need-to-know hơn contract theo từng use case?
7. Có ranh giới source code đúng nhưng DB account dùng chung toàn quyền thì điều gì còn nguy hiểm?
8. Event broker có thể trở thành đường vòng khi public API đã kiểm tra quyền tốt bằng cách nào?
9. Vì sao circular dependency và shared util chứa quyền cao dễ tạo điểm xâm phạm chung?
10. Khi Documents API timeout, tại sao không được cho Notifications fallback sang DB admin?
11. Làm thế nào để CI phát hiện import trái quy tắc mà vẫn kiểm chứng quyền runtime bằng bài test riêng?
12. Các thư viện transitive có thể ảnh hưởng bảo mật module ngay cả khi không được import trực tiếp ra sao?
13. Một hợp đồng được version tốt có thể giảm rủi ro migration quyền và dữ liệu như thế nào?
14. Nếu muốn tách Documents thành service riêng, những vấn đề identity, network, dữ liệu và outage nào phải đánh giá thêm?

**Ghi nhớ:** **Giới hạn dependency giữa module là giới hạn những đường mà một thành phần có thể biết, gọi, điều khiển hoặc truy cập ngoài nhiệm vụ của mình.** Dùng layering và public contract để định nghĩa ranh giới; ports/adapters để tách chi tiết khỏi nghiệp vụ; ownership và kiểm tra quyền tại điểm nhận để bảo vệ dữ liệu. Đồng thời kiểm soát shared credentials, DB, broker, cache, CI và third-party dependencies ở runtime. Chỉ khi đồ thị mã nguồn **và** quyền thực tế được kiểm chứng, modularity mới góp phần giảm bề mặt tấn công và phạm vi ảnh hưởng khi một component thất bại.
