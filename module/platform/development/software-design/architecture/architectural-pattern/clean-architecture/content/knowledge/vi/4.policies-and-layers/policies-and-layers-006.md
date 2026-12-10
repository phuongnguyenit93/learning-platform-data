# Phân biệt tầng logic, module mã nguồn và đơn vị triển khai

## 1. Mục tiêu của bài học

Trong Clean Architecture, người học thường thấy những vòng tròn `Entities → Use Cases → Interface Adapters → Frameworks & Drivers`, sau đó nhìn vào repository với nhiều thư mục hoặc nhìn sơ đồ Kubernetes với hàng loạt service. Ba hình thức tổ chức đó **không trả lời cùng một câu hỏi**:

- **Tầng logic (logical layer):** chính sách và trách nhiệm thuộc về đâu, phụ thuộc mã nguồn được phép hướng theo chiều nào?
- **Module mã nguồn (source module):** mã được chia thành những đơn vị nào để phát triển, biên dịch, kiểm soát API và kiểm tra quan hệ import?
- **Đơn vị triển khai (deployment unit):** phần mềm được đóng gói, phát hành, chạy, mở rộng quy mô và rollback độc lập ở mức nào?

Bài này thuộc chương **Chính sách và tầng** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Phạm vi module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để có thể tái cấu trúc hệ thống dễ thay đổi hơn.

Sau bài học, bạn cần có khả năng **vẽ và giải thích ba sơ đồ khác nhau cho cùng một hệ thống**; chỉ ra việc thay thư mục, tách package hoặc tách container có thực sự cải thiện ranh giới kiến trúc hay không; đồng thời đề xuất cách tổ chức mã và cách triển khai phù hợp với nhu cầu thực tế.

> **Luận điểm chính:** Một tầng logic có thể nằm trong nhiều module; một module có thể được đóng gói vào nhiều đơn vị triển khai; và một đơn vị triển khai thường chứa mã thuộc **nhiều tầng logic**. Không có quy tắc “mỗi tầng tương đương một thư viện hay một microservice”.

## 2. Ba khái niệm trên ba trục khác nhau

| Tiêu chí | Tầng logic | Module mã nguồn | Đơn vị triển khai |
| --- | --- | --- | --- |
| Câu hỏi chính | **Mã này chịu trách nhiệm cho chính sách gì?** | **Mã được tổ chức và phụ thuộc ra sao?** | **Phần nào được phát hành và vận hành độc lập?** |
| Đơn vị điển hình | Domain/entity, application/use case, interface adapter, infrastructure | Package, thư viện, project, assembly, module TypeScript/Java/Kotlin/.NET | Ứng dụng backend, worker process, service, container image, hàm serverless |
| Ranh giới | Quy tắc trách nhiệm và **Dependency Rule** | Import, export, dependency của build, API công khai, kiểm tra vòng phụ thuộc | Quy trình build/release, process, network, tài nguyên, cấu hình, vòng đời |
| Cách xác minh | Đọc luồng chính sách và đồ thị phụ thuộc | Kiểm tra import, package references, build rules, dependency tests | Kiểm tra artifact build, manifest, topology runtime, pipeline triển khai |
| Thay đổi chủ yếu | Thay chính sách/luật nghiệp vụ và trách nhiệm | Refactor cấu trúc hoặc tách hợp đồng mã | Tách/gộp tiến trình, thay cách scale và release |
| Không tự bảo đảm | Có package được tách gọn hay không | Từng module tương ứng một tầng “sạch” | Tuân thủ Clean Architecture hoặc các module độc lập với nhau |

**Tầng logic** là mô hình khái niệm. Một `Ticket` entity có thể tồn tại trong một module chung với nhiều class khác; điều đó không làm thay đổi trách nhiệm domain của nó.

**Module mã nguồn** là ranh giới của mã. Một thư mục `domain/` có thể chỉ là cách sắp xếp tệp; còn một package `@company/ticket-domain` có cấu hình export, version và ràng buộc import có thể tạo hàng rào rõ hơn. Tuy nhiên, module cũng có thể là module ngôn ngữ ở mức một tệp; cần nói rõ độ hạt khi thiết kế.

**Đơn vị triển khai** là ranh giới vận hành. Ví dụ `support-api` có thể được phát hành dưới dạng một image và chạy nhiều replica. **Image/artifact** mô tả thứ được phát hành; **replica/process/container đang chạy** là instance của artifact đó. Hai khái niệm có liên quan nhưng không đồng nhất. Một worker khác được build và release độc lập có thể là đơn vị triển khai riêng, dù tái sử dụng cùng package domain.

Trong bài này, “module mã nguồn” nghĩa là đơn vị tổ chức code của ứng dụng; **không phải** module nội dung học tập mang mã `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`.

## 3. Tầng logic: phân loại theo trách nhiệm và chiều phụ thuộc

Clean Architecture ưu tiên **sự ổn định của chính sách**: logic cốt lõi ít phụ thuộc vào những công nghệ dễ đổi như HTTP framework, ORM, công cụ lưu trữ hay queue client.

### 3.1. Những tầng thường gặp

| Tầng logic | Trách nhiệm | Ví dụ trong nền tảng hỗ trợ |
| --- | --- | --- |
| **Domain / Entities** | Khái niệm và bất biến nghiệp vụ có thể dùng lại qua nhiều use case | `Ticket`: phiếu phải có chủ đề hợp lệ, trạng thái khi mở là `OPEN` |
| **Application / Use Cases** | Điều phối một mục tiêu người dùng, giao dịch, chính sách ứng dụng và port | `CreateTicket`: tạo ticket rồi yêu cầu lưu |
| **Input/Output Boundaries** | Hợp đồng dữ liệu và thao tác vào/ra use case | `CreateTicketInput`, `TicketRepository`, command/result DTO |
| **Interface Adapters** | Chuyển dữ liệu giữa các hợp đồng phía trong và hệ thống phía ngoài | HTTP controller, presenter, SQL mapper |
| **Frameworks & Drivers / Infrastructure** | Chi tiết HTTP server, DB driver, cloud SDK, thư viện cụ thể | Express/Fastify, PostgreSQL client, SMTP, message broker |
| **Composition Root** | Cấu hình, khởi tạo, nối các implementation cụ thể với port | `main.ts`, dependency injection binding tại startup |

Cách đặt tên, số tầng và vị trí adapter thực tế có thể khác nhau giữa các tài liệu; **chiều phụ thuộc mã nguồn và trách nhiệm chính sách** mới là tiêu chí quyết định.

```mermaid
flowchart BT
    Domain["Domain: Ticket, business invariants"]
    Application["Application: CreateTicket, ports"]
    Inbound["HTTP Controller / Presenter"]
    Outbound["PostgreSQL Repository Adapter"]
    Bootstrap["Composition Root"]

    Application -->|"phụ thuộc"| Domain
    Inbound -->|"phụ thuộc"| Application
    Outbound -->|"phụ thuộc"| Application
    Outbound -->|"tham chiếu entity"| Domain
    Bootstrap -->|"lắp ghép"| Application
    Bootstrap -->|"lắp ghép"| Inbound
    Bootstrap -->|"lắp ghép"| Outbound
```

Chiều mũi tên thể hiện **dependency của mã nguồn**, không phải thứ tự xử lý request. Thông thường:

- Domain không import application, HTTP hay database.
- Application có thể import domain và **sở hữu port** mà nó cần.
- Adapter import hợp đồng phía trong rồi hiện thực chúng.
- Composition root nằm ngoài cùng, được quyền biết các implementation để lắp ghép.

### 3.2. “Tầng” không nhất thiết là tầng mạng hoặc tầng máy chủ

Trong kiến trúc ba tầng truyền thống, “presentation–business–data” đôi khi được hiểu thành ba khối chạy ở các máy khác nhau. Trong Clean Architecture, **tầng** chủ yếu nói về **quy tắc phụ thuộc và chính sách**, không có yêu cầu mỗi tầng phải chạy ở một máy hoặc service riêng.

Ví dụ, cả domain, application, HTTP adapter và SQL adapter có thể được biên dịch thành một ứng dụng backend duy nhất. Ứng dụng đó vẫn thực hiện Clean Architecture nếu code được tổ chức đúng chiều và có ranh giới kiểm soát được.

Ngược lại, một dự án có ba container `api`, `business`, `database` chưa chắc “clean”: nếu service nghiệp vụ phụ thuộc chặt vào schema SQL và truyền model ORM xuyên API, việc tách container không sửa được sự rò rỉ chính sách.

## 4. Module mã nguồn: đơn vị tổ chức và bảo vệ ranh giới

Tầng logic cho biết **nên đặt trách nhiệm ở đâu**; module mã nguồn biến trách nhiệm đó thành cấu trúc code có thể bảo trì và kiểm tra.

### 4.1. Một cách phân chia module theo tính năng

Với ví dụ **tạo phiếu hỗ trợ**, ta có thể chọn các package sau:

```text
workspace/
├── packages/
│   ├── ticket-domain/                # Entity, value object
│   ├── ticket-application/           # Use case + ports
│   ├── ticket-http-adapter/          # Controller / presenter
│   ├── ticket-sql-adapter/           # Repository triển khai bằng SQL
│   └── notification-application/     # Use case xử lý thông báo (nếu có)
└── apps/
    ├── support-api/                  # Composition root cho HTTP API
    └── notification-worker/          # Composition root cho worker
```

Đây là **sơ đồ thiết kế minh họa**, không hàm ý các package hoặc app này đã có trong repository.

Một đồ thị phụ thuộc package hợp lệ có thể là:

```mermaid
flowchart TB
    Core["ticket-domain"]
    UC["ticket-application"]
    HTTP["ticket-http-adapter"]
    SQL["ticket-sql-adapter"]
    API["support-api"]

    UC --> Core
    HTTP --> UC
    SQL --> UC
    SQL --> Core
    API --> HTTP
    API --> SQL
    API --> UC
```

Package `ticket-application` có thể khai báo `ticket-domain` là dependency, nhưng **không được khai báo `ticket-sql-adapter` là dependency**. `ticket-sql-adapter` phụ thuộc ngược về port của `ticket-application`. Điều đó bảo vệ Dependency Rule ở mức module.

### 4.2. Một tầng có thể trải qua nhiều module

Không cần xây một package duy nhất tên `domain` chứa mọi entity của công ty. Trong hệ thống lớn, domain có thể gồm `ticket-domain`, `billing-domain`, `catalog-domain`… Các package này đều thuộc **vai trò logic domain**, nhưng có chủ sở hữu, phiên bản và lý do thay đổi khác nhau.

Tương tự, một use case về ticket có thể nằm trong `ticket-application`, use case về thông báo nằm trong `notification-application`. Các lớp ở cùng một tầng **không bắt buộc phải nằm trong cùng module**.

### 4.3. Một module có thể chứa nhiều lớp logic hay không?

Về mặt kỹ thuật, **có**. Một ứng dụng nhỏ có thể chỉ có một package mã nguồn với các tệp `domain/Ticket.ts`, `application/CreateTicket.ts` và `adapters/SqlTicketRepository.ts`. Chúng vẫn có trách nhiệm logic khác nhau.

Tuy nhiên, chỉ chia thư mục **không tự ngăn import sai chiều**. Khi các ranh giới cần được bảo vệ chặt hơn, hãy dùng project/package riêng, quy tắc import và kiểm tra kiến trúc trong CI. Quyết định độ hạt của module cần cân nhắc số lượng người phát triển, mức thay đổi độc lập và chi phí quản lý package; chia quá nhỏ cũng gây overhead.

Có hai cách tổ chức phổ biến:

- **Theo tầng:** `domain/`, `application/`, `adapters/`. Dễ nhìn thấy vòng tròn Clean Architecture ở ứng dụng nhỏ.
- **Theo tính năng/vertical slice:** `tickets/{domain,application,adapters}`, `notifications/{...}`. Dễ gom mã thay đổi cùng nhau khi hệ thống có nhiều miền nghiệp vụ.

Cả hai có thể tuân thủ Dependency Rule. Vấn đề nằm ở các import được phép, không ở việc “kiến trúc nào có nhiều folder hơn”.

## 5. Đơn vị triển khai: phần nào chạy, scale và release độc lập?

Đơn vị triển khai trả lời câu hỏi vận hành: **chúng ta có thể build và release riêng phần nào; phần đó chạy ở đâu và giao tiếp bằng cách nào?**

Trong thực tế có thể là:

- Một backend được build thành artifact và chạy thành nhiều process/replica.
- Một service chạy trong container hoặc tập hợp container có lifecycle phát hành riêng.
- Một worker tiêu thụ message queue, có pipeline build và phiên bản riêng.
- Một hàm serverless được phát hành với mã và cấu hình độc lập.

Database, message broker và dịch vụ cloud thường là **tài nguyên hạ tầng được triển khai/quản trị riêng**; chúng xuất hiện trên sơ đồ triển khai, nhưng không nên bị hiểu nhầm thành tầng domain/application của code.

### 5.1. Phương án A: Modular monolith

Giả sử toàn bộ API tạo ticket, xử lý quy tắc và truy cập PostgreSQL được đóng gói trong một ứng dụng `support-api`.

```mermaid
flowchart LR
    User["Người dùng"]
    subgraph Deploy["Đơn vị triển khai: support-api"]
      In["HTTP Adapter"]
      App["CreateTicket Use Case"]
      Dom["Ticket Entity"]
      Repo["SQL Repository Adapter"]
      In --> App
      App --> Dom
      App --> Repo
    end
    Db[("PostgreSQL")]
    User -->|"HTTPS"| In
    Repo -->|"SQL protocol"| Db
```

Mũi tên **trong sơ đồ này mô tả đường gọi khi chạy**, khác với đồ thị phụ thuộc mã nguồn đã vẽ trước đó. Dù runtime đi từ use case sang repository adapter, mã nguồn application chỉ import **port**.

Đơn vị `support-api` chứa mã của nhiều tầng. PostgreSQL chạy riêng với ứng dụng, nhưng sự tách biệt vận hành đó không biến repository port thành “database layer service”.

**Lợi ích thực tiễn:** có thể bắt đầu bằng một deployable, giữ ranh giới domain/application/adapters trong source, kiểm thử tương đối đơn giản và tránh chi phí truyền thông liên tiến trình không cần thiết.

### 5.2. Phương án B: Tách worker thông báo thành deployable riêng

Sau này, nhóm muốn gửi email xác nhận khi ticket được ghi thành công. Một phương án là ghi **sự kiện yêu cầu gửi thông báo** vào outbox cùng transaction lưu ticket; worker nhận sự kiện và gửi email.

```mermaid
flowchart LR
    User["Người dùng"] -->|"HTTPS"| API["Deployable: support-api"]
    API -->|"transaction lưu ticket và outbox"| DB[("PostgreSQL + Outbox")]
    DB -->|"đọc/publish sự kiện"| Broker["Event relay / Message broker"]
    Broker -->|"event"| Worker["Deployable: notification-worker"]
    Worker -->|"SMTP / provider API"| Email["Email service"]
```

Ở sơ đồ này:

- `support-api` và `notification-worker` có thể có pipeline release và số replica **khác nhau**.
- Hai deployable có thể tái sử dụng package domain hay hợp đồng sự kiện; việc tái sử dụng source **không có nghĩa** chúng là cùng một process.
- Giao tiếp qua broker/HTTP là **ranh giới runtime và hợp đồng giao thức**, khác hẳn việc gọi một phương thức qua cùng bộ nhớ.
- Một worker vẫn có thể chứa **use case, adapter vào, adapter ra và composition root** của riêng nó.

Ví dụ này chỉ minh họa khả năng bố trí. Để triển khai outbox đúng, cần bảo đảm ghi ticket và outbox trong một transaction; relay có thể phát lại event, nên worker phải xử lý **idempotent** hoặc khử trùng lặp. Không nên suy luận rằng tách service tự động có exactly-once delivery.

Việc quyết định thêm tính năng gửi email là **thay đổi yêu cầu nghiệp vụ**; còn chuyển worker từ cùng process sang process triển khai riêng (với cùng hợp đồng và bảo đảm cần thiết) là **thay đổi topology triển khai**.

### 5.3. Cùng một tầng hoặc module có thể xuất hiện trong nhiều deployable

| Phần mã | Vai trò logic | Source module (ví dụ) | Deployable chứa mã |
| --- | --- | --- | --- |
| `Ticket` | Domain/entity | `ticket-domain` | `support-api`; có thể được tái sử dụng ở worker khi thực sự cần |
| `CreateTicket` | Application/use case | `ticket-application` | `support-api` |
| `CreateTicketController` | Inbound adapter | `ticket-http-adapter` | `support-api` |
| `PostgresTicketRepository` | Outbound adapter | `ticket-sql-adapter` | `support-api` |
| `SendAcknowledgement` | Application/use case | `notification-application` | `notification-worker` |
| `SmtpEmailSender` | Outbound adapter | `notification-smtp-adapter` | `notification-worker` |

**Không nhất thiết phải có ánh xạ 1–1.** Một source module có thể được link/đóng gói vào hai ứng dụng; một deployable có thể gồm nhiều source module; và nhiều module khác nhau có thể cùng thuộc một logical layer.

Tái sử dụng một package chứa entity giữa các service cũng có đánh đổi: version và thay đổi schema có thể khiến các team bị ràng buộc thời điểm release. Khi các service cần tiến hóa độc lập, nên phân biệt **domain model nội bộ** với **contract dữ liệu qua mạng**, tránh chia sẻ sâu entity và schema persistence.

## 6. Cùng một nghiệp vụ, ba loại ranh giới trong mã

Để nhìn rõ hơn, xét `POST /tickets` với payload mẫu:

```http
POST /tickets
Content-Type: application/json

{
  "subject": "Không mở được nội dung bài học",
  "description": "Học viên nhận lỗi khi mở video."
}
```

Giả sử hệ thống lấy `requesterId` từ phiên đăng nhập đã được xác thực, không lấy danh tính người dùng bằng một chuỗi bất kỳ do client tự khai báo.

### 6.1. Domain entity: quy tắc thuần nghiệp vụ

```ts
// packages/ticket-domain/Ticket.ts
export class InvalidTicket extends Error {}

export class Ticket {
  private constructor(
    readonly id: string,
    readonly requesterId: string,
    readonly subject: string,
    readonly description: string,
    readonly status: "OPEN"
  ) {}

  static open(
    id: string,
    requesterId: string,
    subject: string,
    description: string
  ): Ticket {
    const title = subject.trim();
    if (!id.trim() || !requesterId.trim() ||
        title.length === 0 || title.length > 120 ||
        description.trim().length === 0) {
      throw new InvalidTicket("INVALID_TICKET");
    }

    return new Ticket(id, requesterId, title, description.trim(), "OPEN");
  }
}
```

`Ticket` không import Express, Prisma, HTTP request, connection pool hay container DI. Lớp này thuộc **tầng domain**, bất kể nó được đóng gói trong package riêng hoặc build chung với API.

### 6.2. Application: port và use case định nghĩa điều cần thực hiện

```ts
// packages/ticket-application/ports.ts
import type { Ticket } from "../ticket-domain/Ticket";

export interface TicketRepository {
  save(ticket: Ticket): Promise<void>;
}

export interface TicketIdGenerator {
  nextId(): string;
}
```

```ts
// packages/ticket-application/CreateTicket.ts
import { Ticket } from "../ticket-domain/Ticket";
import type { TicketRepository, TicketIdGenerator } from "./ports";

export type CreateTicketCommand = Readonly<{
  requesterId: string;
  subject: string;
  description: string;
}>;

export type CreateTicketResult = Readonly<{
  ticketId: string;
  status: "OPEN";
}>;

export interface CreateTicketInput {
  execute(command: CreateTicketCommand): Promise<CreateTicketResult>;
}

export class CreateTicket implements CreateTicketInput {
  constructor(
    private readonly tickets: TicketRepository,
    private readonly ids: TicketIdGenerator
  ) {}

  async execute(command: CreateTicketCommand): Promise<CreateTicketResult> {
    const ticket = Ticket.open(
      this.ids.nextId(),
      command.requesterId,
      command.subject,
      command.description
    );

    await this.tickets.save(ticket);
    return { ticketId: ticket.id, status: ticket.status };
  }
}
```

Đây là **trách nhiệm tầng logic application**: điều phối tạo entity và lưu dữ liệu. Ở **trục source module**, package `ticket-application` chỉ phụ thuộc `ticket-domain` và các port của chính nó. Ở **trục triển khai**, use case có thể chạy trong một backend duy nhất hoặc trong một service riêng nếu đội ngũ có lý do vận hành phù hợp.

### 6.3. Adapter: triển khai một port và ánh xạ công nghệ

```ts
// packages/ticket-sql-adapter/PostgresTicketRepository.ts
import type { Ticket } from "../ticket-domain/Ticket";
import type { TicketRepository } from "../ticket-application/ports";

type DbClient = {
  insert(table: string, row: Record<string, string>): Promise<void>;
};

export class PostgresTicketRepository implements TicketRepository {
  constructor(private readonly db: DbClient) {}

  async save(ticket: Ticket): Promise<void> {
    await this.db.insert("support_tickets", {
      id: ticket.id,
      requester_id: ticket.requesterId,
      subject: ticket.subject,
      description: ticket.description,
      status: ticket.status
    });
  }
}
```

`DbClient` là interface minh họa cho client SQL ở tầng adapter; đây **không phải cú pháp của driver PostgreSQL cụ thể**. Khi triển khai thật, adapter chịu trách nhiệm mapping, transaction và chuyển lỗi hạ tầng cho phù hợp. Entity và use case không biết tên bảng `support_tickets` hay cột `requester_id`.

Tại HTTP adapter (ví dụ tối giản):

```ts
// packages/ticket-http-adapter/createTicketRoute.ts
import type { CreateTicketInput } from "../ticket-application/CreateTicket";

export function createTicketRoute(useCase: CreateTicketInput) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      const command = parseAndValidateCreateTicket(req);
      // command.requesterId lấy từ principal đã xác thực
      const result = await useCase.execute(command);
      res.status(201).json({
        ticket_id: result.ticketId,
        status: result.status
      });
    } catch (error) {
      const response = mapTicketErrorToHttp(error);
      res.status(response.statusCode).json(response.body);
    }
  };
}
```

`HttpRequest`, `HttpResponse`, `parseAndValidateCreateTicket` và `mapTicketErrorToHttp` là thành phần của adapter giao thức, được lược triển khai để tập trung vào trách nhiệm. Chúng không đi vào kiểu của entity hoặc chữ ký port. Với lệnh sai hình dạng, controller trả lỗi `400`; với `InvalidTicket`, controller có thể trả `422`; lỗi cơ sở dữ liệu nên được ánh xạ phù hợp mà không rò rỉ SQL hay stack trace cho client.

### 6.4. Composition root: vị trí quyết định ghép gì vào deployable

```ts
// apps/support-api/main.ts — ví dụ ở lớp bootstrap
import { CreateTicket } from "../../packages/ticket-application/CreateTicket";
import type { CreateTicketInput } from "../../packages/ticket-application/CreateTicket";
import type { TicketRepository } from "../../packages/ticket-application/ports";
import { PostgresTicketRepository } from "../../packages/ticket-sql-adapter/PostgresTicketRepository";
import { createTicketRoute } from "../../packages/ticket-http-adapter/createTicketRoute";

// db, server, generateUuid được khởi tạo tại bootstrap.
const repository: TicketRepository = new PostgresTicketRepository(db);
const useCase: CreateTicketInput = new CreateTicket(repository, {
  nextId: () => generateUuid()
});

server.post("/tickets", createTicketRoute(useCase));
```

Đường dẫn import chỉ là ví dụ minh họa; trong monorepo thực, các package có thể được truy cập qua tên package và `exports`, thay vì đường dẫn tương đối như trên.

**Composition root biết cả implementation cụ thể**, vì nó nằm ở biên ngoài và có nhiệm vụ lắp ráp. Một thay đổi từ SQL driver này sang driver khác thường chỉ tác động đến adapter/bootstrap nếu port giữ nguyên ngữ nghĩa.

### 6.5. Phân biệt ba loại thay đổi

| Thay đổi | Trục thay đổi chính | Phần chịu tác động dự kiến |
| --- | --- | --- |
| “Không được tạo ticket thiếu chủ đề” | **Chính sách logic** | Domain, unit test domain |
| “Tạo ticket phải gán người xử lý theo mức ưu tiên” | **Use case/chính sách** | Application, có thể thêm port và adapter |
| “Tách `ticket-domain` thành npm package riêng” | **Source module** | Đường import, package references, build và CI |
| “Đổi PostgreSQL sang storage khác” | **Adapter công nghệ** | Outbound adapter, bootstrap và contract test |
| “Chạy 4 replica API thay vì 2” | **Triển khai/vận hành** | Deployment config, tài nguyên; chưa cần sửa logic |
| “Chuyển email worker sang service triển khai độc lập” | **Triển khai**, có thể kéo theo thiết kế giao tiếp | Bootstrap, runtime topology, message adapter, delivery semantics |
| “Chuyển gọi nội bộ sang HTTP giữa hai service” | **Ranh giới runtime và giao thức** | Remote client adapter, server adapter, contract, timeout/retry/idempotency |

Đặc biệt, **thay cách triển khai có thể buộc thay đổi code ở ranh giới giao tiếp**. Không thể chỉ “đổi Docker Compose” nếu từ lời gọi nội bộ chuyển sang RPC: cần xử lý serialize, xác thực, timeout, version hợp đồng và lỗi mạng. Clean Architecture giúp tập trung thay đổi tại adapter và boundary, nhưng không xóa chi phí phân tán.

## 7. Cách phân biệt hai đồ thị thường bị vẽ lẫn

### 7.1. Đồ thị phụ thuộc mã nguồn

```mermaid
flowchart LR
    Usecase["CreateTicket"]
    Port["TicketRepository (port)"]
    PgAdapter["PostgresTicketRepository"]
    Init["main.ts (composition root)"]

    Usecase -->|"import type"| Port
    PgAdapter -->|"implements / import type"| Port
    Init -->|"khởi tạo"| Usecase
    Init -->|"khởi tạo"| PgAdapter
```

**Không có cạnh `CreateTicket → PostgresTicketRepository`** trong đồ thị import. Runtime có thể gọi adapter qua đa hình nhưng Dependency Rule vẫn đúng: adapter phụ thuộc về phía abstraction của application.

### 7.2. Đồ thị gọi lúc chạy

```mermaid
sequenceDiagram
    autonumber
    actor User as Học viên
    participant HTTP as HTTP Controller
    participant UC as CreateTicket
    participant Entity as Ticket
    participant DBAdapter as PostgresTicketRepository
    participant DB as PostgreSQL

    User->>HTTP: POST /tickets
    HTTP->>UC: execute(command)
    UC->>Entity: Ticket.open(...)
    Entity-->>UC: Ticket hợp lệ
    UC->>DBAdapter: TicketRepository.save(ticket)
    DBAdapter->>DB: INSERT
    DB-->>DBAdapter: Thành công
    DBAdapter-->>UC: Promise<void> hoàn tất
    UC-->>HTTP: CreateTicketResult
    HTTP-->>User: 201 + ticket_id
```

Ở đây mũi tên mô tả **lời gọi và phản hồi lúc chạy**, không phải `import`. Cả controller, use case và repository adapter có thể chạy **trong cùng một process** của `support-api`. Đường adapter → PostgreSQL đi qua giao thức DB vì DB là một tài nguyên bên ngoài process; điều đó không quy định phải tách use case khỏi controller thành một service khác.

### 7.3. Đồ thị đóng gói vào deployable

```mermaid
flowchart LR
    subgraph Source["Modules mã nguồn"]
      TD["ticket-domain"]
      TA["ticket-application"]
      TH["ticket-http-adapter"]
      TS["ticket-sql-adapter"]
    end
    subgraph Runtime["Artifact được triển khai"]
      AP["support-api"]
    end
    TD -.->|"đóng gói"| AP
    TA -.->|"đóng gói"| AP
    TH -.->|"đóng gói"| AP
    TS -.->|"đóng gói"| AP
```

Nét đứt ở đây là quan hệ **được đóng gói vào artifact**, không phải quan hệ import hay HTTP call. Khi xem sơ đồ, phải **đọc chú giải của mũi tên** trước khi kết luận kiến trúc có đúng Dependency Rule hay không.

## 8. Modular monolith và microservices: có liên hệ nhưng khác tiêu chí

| Tiêu chí | Modular monolith | Microservices |
| --- | --- | --- |
| Tổ chức source | Nhiều module với ranh giới rõ | Mỗi service thường có module nội bộ riêng; cũng có thể dùng monorepo |
| Số deployable chính | Thường một deployable cho ứng dụng chính | Nhiều deployable có thể release riêng |
| Giao tiếp giữa các phần | Chủ yếu lời gọi trong process, có thể dùng in-process events | HTTP/gRPC/message, serialization và lỗi mạng |
| Dữ liệu/giao dịch | Có thể chia sẻ transaction database nếu thiết kế cho phép | Giao dịch xuyên service cần phối hợp, event và chiến lược nhất quán |
| Vận hành | Build/release/quan sát tương đối đơn giản | Cần xử lý service discovery, observability, retry, bảo mật giao thức và tương thích version |
| Clean Architecture | Có thể áp dụng trọn vẹn | Phải áp dụng **bên trong từng service** nếu muốn giữ các policy độc lập hạ tầng |
| Rủi ro | Module dần nhập nhằng nếu không chặn import sai | Phân tán sớm gây latency, coupling qua API/schema và chi phí vận hành |

Microservices **không phải tầng tiếp theo** của Clean Architecture. Một microservice có thể có entity, use case, adapter, infrastructure, composition root của riêng nó. Modular monolith cũng có thể tổ chức các tầng sạch và đủ để đáp ứng yêu cầu của hệ thống.

Mục tiêu quan trọng hơn số service là **độc lập thay đổi**. Nếu hai nhóm phải cập nhật nhiều dịch vụ cùng lúc vì một model DB dùng chung, việc có nhiều deployable chưa mang lại tự chủ như kỳ vọng. Ngược lại, một monolith có ranh giới source tốt đôi khi đạt tốc độ phát triển ổn định hơn nhiều service phụ thuộc lẫn nhau.

### Khi nào cần cân nhắc tách deployable?

Cân nhắc khi có những yêu cầu cụ thể như:

- Một chức năng cần **scale tài nguyên** theo tải khác hẳn phần còn lại (ví dụ gửi email hàng loạt so với xử lý HTTP nhanh).
- Cần **release/rollback** độc lập giữa những phần ít phụ thuộc nhau.
- Cần cách ly lỗi hoặc yêu cầu runtime khác nhau (ví dụ xử lý CPU nặng trong worker).
- Có team sở hữu nghiệp vụ và hợp đồng giao tiếp rõ ràng, đủ khả năng vận hành.
- Chi phí mạng, nhất quán dữ liệu, tương thích phiên bản và observability được tính toán.

Đây là tiêu chí **thiết kế triển khai**, không là nguyên tắc bắt buộc phát sinh từ việc có bao nhiêu entity hay use case.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách đánh giá đúng |
| --- | --- | --- |
| “Bốn vòng tròn Clean Architecture là bốn microservice.” | Vòng tròn là mức chính sách và phụ thuộc; microservice là ranh giới release/runtime. | Một service có thể chứa đủ bốn loại trách nhiệm. |
| “Mỗi thư mục là một tầng nên mã đã clean.” | Thư mục không chặn import ngược, phụ thuộc ẩn hoặc rò DTO. | Xem dependency graph, import rules và trách nhiệm. |
| “Một class có chữ Repository nghĩa là thuộc domain.” | Repository implementation thường là adapter, còn port thuộc application/domain tùy nhu cầu. | Phân biệt interface do ai sở hữu và implementation ở đâu. |
| “Tách DB thành container riêng thì nghiệp vụ đã độc lập database.” | Domain/application có thể vẫn chứa SQL hoặc phụ thuộc ORM. | Thử thay adapter lưu trữ mà không sửa quy tắc nghiệp vụ. |
| “Dùng chung thư viện giữa service luôn làm tăng độc lập.” | Shared package có thể khóa phiên bản hoặc làm rò domain model qua mạng. | Chia sẻ contract ổn định có chủ đích; tránh chia sẻ implementation nội bộ tùy tiện. |
| “Service gọi service qua HTTP thì đã đảo chiều phụ thuộc.” | Use case vẫn có thể import SDK HTTP, biết URL và JSON ngoài. | Đặt port ở application, HTTP client nằm trong outbound adapter. |
| “Một tầng không được chứa nhiều module.” | Layer và module là hai cách phân loại khác nhau. | Nhiều package domain/application theo tính năng vẫn hợp lệ. |
| “Một package không thể được dùng trong hai service.” | Source package có thể được đóng gói vào nhiều artifact. | Xem release/version coupling và contract tương thích. |
| “Composition root cũng là domain vì nó khởi tạo entity.” | Composition root là outer mechanism quyết định wiring. | Domain không phụ thuộc vào DI config/framework. |

## 10. Kiểm chứng ở từng trục

Để không đánh giá kiến trúc chỉ bằng tên thư mục hoặc sơ đồ deployment, hãy kiểm tra riêng từng trục.

### 10.1. Kiểm thử chính sách logic

- Unit test `Ticket.open`: từ chối chủ đề rỗng, từ chối quá 120 ký tự, tạo ticket hợp lệ với trạng thái `OPEN`.
- Unit test `CreateTicket` với fake `TicketRepository` và fake `TicketIdGenerator`: lưu một ticket hợp lệ; nếu repository ném lỗi thì không báo thành công.
- Các bài test trên không cần HTTP server hoặc PostgreSQL.

Một ví dụ gọn:

```ts
const written: Ticket[] = [];
const fakeRepo: TicketRepository = {
  save: async (ticket) => { written.push(ticket); }
};
const fakeIds: TicketIdGenerator = {
  nextId: () => "ticket-001"
};

const result = await new CreateTicket(fakeRepo, fakeIds).execute({
  requesterId: "learner-42",
  subject: "Không mở được nội dung",
  description: "Trang video hiển thị lỗi."
});

// Kỳ vọng: result.ticketId === "ticket-001"
// Kỳ vọng: result.status === "OPEN"
// Kỳ vọng: written.length === 1
```

### 10.2. Kiểm tra ranh giới source module

Dùng linter, dependency graph hoặc công cụ ràng buộc package trong CI để chặn các import trái chiều:

| Từ module | Phụ thuộc được phép theo ví dụ | Phụ thuộc cần chặn |
| --- | --- | --- |
| `ticket-domain` | Mã thuần nghiệp vụ và thư viện chung thật sự trung lập | `ticket-application`, HTTP adapter, SQL adapter, bootstrap |
| `ticket-application` | `ticket-domain`, các port thuộc application | SQL driver, Express/Fastify, `PostgresTicketRepository` |
| `ticket-http-adapter` | Input port và DTO application | Bootstrap, trực tiếp điều khiển ORM |
| `ticket-sql-adapter` | Output port, domain, SQL driver | Bootstrap, HTTP controller |
| `support-api` bootstrap | Application, adapters, framework | Không áp các ràng buộc inner layer như trên vì đây là nơi wiring |

Kiểm tra cả import trực tiếp, alias, barrel re-export và chu trình phụ thuộc. Trong TypeScript, `import type` vẫn tạo phụ thuộc ở mức khai báo/source dù bị loại bỏ tại runtime.

### 10.3. Kiểm tra đơn vị triển khai

- Lập danh sách artifact nào được build và release **độc lập**; phân biệt artifact với số replica.
- Xác nhận process nào dùng CPU/memory, kết nối nào đi qua mạng và tài nguyên dữ liệu thuộc trách nhiệm ai.
- Kiểm tra service contract qua HTTP/message, timeout, retry, log/trace và tương thích version.
- Nếu tách worker, kiểm tra hành vi khi message gửi lặp, worker restart hoặc broker tạm lỗi.
- Kiểm tra đường rollback khi một service đã triển khai schema/event version mới nhưng service còn lại chưa cập nhật.

Không nên dùng unit test domain để kết luận hệ thống đã có khả năng failover, cũng không nên nhìn số lượng container để kết luận import tuân thủ Dependency Rule. **Mỗi trục cần bằng chứng phù hợp.**

## 11. Bài tập thực hành: vẽ ba sơ đồ cho cùng một hệ thống

### Bài 1 — Phân loại

Cho bốn thành phần: `Ticket.open`, `ticket-application`, `support-api`, `PostgreSQL`. Hãy nêu chúng thuộc trục nào và vì sao một thành phần có thể được nhắc đến ở nhiều trục. Gợi ý: `Ticket.open` thuộc domain logic; `ticket-application` là source package chứa use case; `support-api` là deployable; PostgreSQL là tài nguyên chạy ngoài process.

### Bài 2 — Nhận diện phụ thuộc sai chiều

Đoạn mã sau vi phạm điều gì?

```ts
// packages/ticket-application/CreateTicket.ts
import { PostgresTicketRepository } from "../ticket-sql-adapter/PostgresTicketRepository";

const repo = new PostgresTicketRepository(db);
```

Hãy thiết kế `TicketRepository` port, chuyển phần khởi tạo vào composition root và vẽ lại đồ thị import. Việc chuyển `ticket-sql-adapter` sang container riêng có tự sửa lỗi import này không? Vì sao?

### Bài 3 — Tách worker thông báo

Ban đầu email được xử lý trong cùng process của API. Hãy mô tả những phần **thật sự** phải thay khi chuyển email sang `notification-worker` độc lập: bootstrap, message adapter, outbox/relay, authentication giữa các thành phần và cơ chế chống duplicate. Phần nào của entity `Ticket` có thể giữ nguyên? Với yêu cầu mới “gửi email chỉ khi tạo ticket thành công”, hãy giải thích ràng buộc nhất quán cần bảo vệ.

### Bài 4 — Chọn mức chia module

Một đội có hai lập trình viên và một backend với ba use case. Họ muốn tạo 20 package và tám microservice để “đúng Clean Architecture”. Hãy đề xuất cách bắt đầu gọn hơn, nêu điều kiện nào khiến việc chia nhỏ thêm thực sự có lợi.

### Bài 5 — Câu hỏi nhận biết nhanh

1. **Một ứng dụng deploy một lần có thể tuân thủ Clean Architecture không?** Có: nhiều tầng logic và module nguồn có thể cùng nằm trong một deployable.
2. **Tách code thành nhiều npm package có tự tạo microservice không?** Không: package là đơn vị mã; microservice có vòng đời runtime/release và contract giao tiếp riêng.
3. **Hai service có thể cùng import một domain package không?** Có về kỹ thuật; cần cân nhắc coupling phiên bản và chủ quyền mô hình nghiệp vụ.
4. **Use case gọi repository lúc chạy có vi phạm Dependency Rule không?** Không, khi mã use case phụ thuộc vào port phía trong, còn adapter hiện thực port và được inject ở bootstrap.
5. **Đổi PostgreSQL sang MongoDB là thay đổi tầng nào?** Chủ yếu thay adapter hạ tầng và bootstrap. Nếu tính nhất quán/hợp đồng repository phải đổi, ứng dụng có thể bị ảnh hưởng và cần đánh giá lại thiết kế.
6. **Deployable chứa nhiều tầng có “thiếu tách lớp” không?** Không. Tách lớp là tách trách nhiệm và phụ thuộc; tách deployable là quyết định phát hành/vận hành.

## 12. Checklist ra quyết định khi thiết kế hệ thống

Khi xem một tính năng mới, hãy lần lượt tự trả lời:

1. **Chính sách thuộc về đâu?** Quy tắc bền vững trong entity/domain; điều phối một yêu cầu trong application; ánh xạ giao thức/driver ở adapter.
2. **Source module nào sở hữu hợp đồng?** Đặt port và DTO trung lập ở phía use case cần chúng; hạn chế import ngoài vào inner layers.
3. **Làm sao cưỡng chế ranh giới?** Dùng package exports/project references, quy tắc import trong CI và kiểm thử độc lập.
4. **Cần bao nhiêu deployable?** Bắt đầu từ yêu cầu release/scale/isolation thật; đánh giá chi phí mạng, trạng thái, quan sát và rollback.
5. **Mỗi thay đổi kiểm thử ở đâu?** Domain/use-case unit tests cho chính sách; integration/contract tests cho adapter; deployment và failure tests cho runtime.
6. **Có đang nhầm mũi tên không?** Trên mỗi sơ đồ, ghi rõ là import dependency, runtime call, data flow hay packaging relation.

**Kết luận:** Tầng logic mô tả **trách nhiệm và Dependency Rule**; module mã nguồn mô tả **ranh giới code, import và build**; đơn vị triển khai mô tả **ranh giới release, process và vận hành**. Ba trục có liên hệ nhưng không có ánh xạ 1–1. Hiểu đúng sự khác biệt giúp giữ chính sách nghiệp vụ độc lập framework/database, chọn cấu trúc module dễ kiểm soát và chỉ phân tán hệ thống khi lợi ích vận hành đủ rõ ràng.
