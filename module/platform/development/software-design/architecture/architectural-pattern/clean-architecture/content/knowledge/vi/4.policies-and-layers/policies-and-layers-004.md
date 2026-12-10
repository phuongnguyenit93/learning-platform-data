# Trách nhiệm chuyển đổi dữ liệu và giao thức của tầng interface adapter

## 1. Vì sao Clean Architecture cần tầng interface adapter?

Trong Clean Architecture, các **chính sách nghiệp vụ** nằm ở những vòng trong như entity và use case; còn web framework, cơ sở dữ liệu, SDK và hệ thống bên ngoài là những chi tiết ở vòng ngoài. **Dependency Rule** quy định mã nguồn ở vòng ngoài được phép phụ thuộc vào phía trong, nhưng mã nguồn phía trong không được biết tới những chi tiết thuộc vòng ngoài.

Vấn đề là dữ liệu thực tế đi qua rất nhiều giao thức và định dạng khác nhau: JSON qua HTTP, bản ghi quan hệ trong SQL, thông điệp từ message broker, đối tượng do ORM sinh ra, hoặc payload của một dịch vụ thứ ba. Tầng **interface adapter** chịu trách nhiệm **phiên dịch dữ liệu và giao thức giữa các thế giới này và mô hình do chính sách nghiệp vụ sử dụng**.

Ví dụ, một HTTP controller có thể đọc đường dẫn và thông tin định danh đã được xác thực để tạo input command cho use case. Một persistence adapter có thể chuyển cột `learner_id` của database thành thuộc tính `learnerId` trong entity. Ở chiều ngược lại, presenter có thể chuyển output của use case thành JSON hoặc một ViewModel phù hợp với màn hình.

Sau bài học, người học có thể:

- Xác định công việc thuộc **interface adapter** và phân biệt nó với entity, use case, framework/driver.
- Thiết kế các bước chuyển đổi giữa **HTTP request/response**, **input/output của use case**, **entity/DTO nghiệp vụ** và **bản ghi lưu trữ**.
- Duy trì Dependency Rule thông qua input boundary, output boundary và outbound port do phía trong sở hữu.
- Xử lý validation, lỗi, dữ liệu nhạy cảm và tiến hóa giao thức mà không đưa quy tắc nghiệp vụ vào controller/ORM.
- Kiểm thử mapper/adapter và kiểm thử riêng chính sách nghiệp vụ một cách phù hợp.

## 2. Vị trí và trách nhiệm của interface adapter

Theo cách phân tầng thường gặp của Clean Architecture:

| Tầng | Câu hỏi chính | Ví dụ trách nhiệm |
| --- | --- | --- |
| **Entities / domain policies** | Điều gì luôn phải đúng theo nghiệp vụ? | Điều kiện hoàn thành khóa học, bất biến trạng thái, phép tính điểm |
| **Use cases / application policies** | Một tác vụ nghiệp vụ diễn ra theo các bước nào? | Đọc dữ liệu qua port, áp chính sách, lưu, tạo output |
| **Interface adapters** | Chuyển đổi dữ liệu giữa hệ bên ngoài và mô hình của use case như thế nào? | HTTP controller, presenter, SQL repository adapter, gateway adapter |
| **Frameworks & drivers** | Công nghệ thực thi việc nhận request, lưu trữ, gửi thông điệp là gì? | HTTP server, database driver, ORM, SDK, message broker |

Tầng adapter thường bao gồm hai nhóm:

1. **Inbound adapter** đưa yêu cầu từ bên ngoài vào core: REST/GraphQL controller, CLI handler, message consumer, job handler. Nó đọc giao thức đầu vào, kiểm tra cấu trúc, tạo **input command** và gọi use case.
2. **Outbound adapter** đáp ứng các nhu cầu đi ra ngoài do core định nghĩa: database repository, REST client, email gateway, event publisher. Nó triển khai **port** của core và chuyển đổi giữa kiểu nghiệp vụ với kiểu dữ liệu/SDK bên ngoài.

Ngoài ra, **presenter** là một dạng adapter đưa output nghiệp vụ sang ViewModel hoặc response cho một giao diện cụ thể. Không phải mọi ứng dụng đều cần một lớp presenter độc lập; controller có thể ánh xạ output DTO đơn giản trực tiếp.

~~~mermaid
flowchart LR
    Client["HTTP / CLI / Message"] --> Inbound["Inbound adapter<br/>Controller / Consumer"]
    Inbound -->|"Input command"| UC["Use case<br/>Chính sách ứng dụng"]
    UC -->|"Entity / Domain policy"| Domain["Entity"]
    UC -->|"Gọi qua port"| Port["Outbound port<br/>Interface trong core"]
    DBAdapter["Outbound adapter<br/>Repository / Gateway"] -.->|"triển khai port"| Port
    DBAdapter <--> Driver["DB / SDK / Broker"]
    UC -->|"Output DTO"| Presenter["Presenter / Response mapper"]
    Presenter --> Client
~~~

Trong sơ đồ, các mũi tên tới port thể hiện **hợp đồng ở cấp mã nguồn**. Ở runtime, use case gọi phương thức trên adapter đã được đưa vào qua port. Cách tổ chức này cho phép xử lý dữ liệu đi cả hai chiều mà mã core vẫn không import HTTP framework, ORM hay SDK.

### Adapter là bộ chuyển đổi, không phải nơi quyết định chính sách

Adapter có thể biết **cách** đọc `req.params.id`, parse JSON, truy vấn bảng `completions` và chuyển tên cột. Nhưng điều kiện “điểm cuối khóa phải đạt 80/100 mới được xác nhận hoàn thành” phải nằm ở entity/domain policy hoặc use case.

Một phép thử hữu ích: nếu chuyển từ HTTP sang CLI hoặc từ PostgreSQL sang một cơ sở dữ liệu khác, **chính sách nghiệp vụ có phải đổi không?** Nếu có, rất có thể ranh giới chuyển đổi dữ liệu chưa được tách đúng.

## 3. Bốn loại chuyển đổi thường gặp

| Ranh giới | Đầu vào của adapter | Đầu ra của adapter | Điều không nên lọt qua ranh giới |
| --- | --- | --- | --- |
| **Inbound request → input command** | Route params, query, JSON body, thông tin actor đã xác thực | DTO/command mà use case hiểu | `Request` của Express, HTTP headers không liên quan |
| **Output DTO → response/ViewModel** | Kết quả hoặc lỗi từ use case | HTTP status, JSON, GraphQL field, CLI text | Quyết định lại điều kiện nghiệp vụ |
| **Database row ↔ entity/model ứng dụng** | Kiểu cột, enum database, `snake_case`, null, driver-specific type | Entity hoặc cấu trúc đã thống nhất với core | ORM model, `ResultSet`, `PrismaPromise` |
| **Core port ↔ external service** | Lời gọi theo ngôn ngữ nghiệp vụ | API request/response, topic/event, mã lỗi bên thứ ba | URL, token, retry policy của SDK trong chữ ký port |

Chuyển đổi có thể bao gồm đặt lại tên trường, parse kiểu dữ liệu, đổi đơn vị, normalize ngày giờ, định nghĩa trường bắt buộc, tách dữ liệu hiển thị khỏi dữ liệu miền, hoặc ánh xạ lỗi. Tuy nhiên, **không nên lén thêm một quy tắc chấp nhận/từ chối thuộc nghiệp vụ vào mapper**.

Đặc biệt:

- **Validation cấu trúc** như thiếu tham số đường dẫn, JSON sai hoặc giá trị không parse được thường diễn ra ở inbound adapter. Nếu là ràng buộc bắt buộc của mọi lời gọi, use case/domain cũng nên tự bảo vệ bất biến quan trọng.
- **Validation nghiệp vụ** như điểm tối thiểu, trạng thái cho phép, hạn mức, điều kiện sở hữu quyền thao tác thuộc chính sách. Adapter chỉ ánh xạ kết quả thành phản hồi giao thức.
- **Authentication** là quá trình xác minh danh tính ở giao diện/hạ tầng; **authorization theo tài nguyên hoặc nghiệp vụ** phải được thực thi ở nơi có đủ ngữ cảnh chính sách. Không tin một `learnerId` do client tự khai trong body nếu có principal đã xác thực.

## 4. Ví dụ xuyên suốt: xác nhận hoàn thành khóa học

Giả sử một nền tảng học tập cung cấp endpoint:

~~~http
POST /completions/cmp-17/confirm
Authorization: Bearer <access-token>
~~~

Hệ thống có một bản ghi tiến độ gồm ID, học viên, điểm cuối khóa và trạng thái. Quy tắc là **chỉ học viên sở hữu bản ghi** được xác nhận hoàn thành; bản ghi phải ở trạng thái `in_progress`, điểm là số nguyên từ 0 đến 100 và **đạt ít nhất 80**. Khi hợp lệ, trạng thái được lưu thành `completed`.

Ở phía HTTP, thành công được trả bằng JSON dùng `snake_case`:

~~~json
{
  "completion_id": "cmp-17",
  "status": "completed"
}
~~~

Ở database, bảng có thể dùng cột `id`, `learner_id`, `final_score`, `state`. Nhưng use case chỉ biết mô hình `Completion` có các thuộc tính `id`, `learnerId`, `score`, `state`. Sự khác biệt tên và định dạng là trách nhiệm của adapter.

### 4.1. Core: domain policy và use case không biết giao thức

File minh họa **src/core/confirm-completion.ts**:

~~~ts
export type Completion = Readonly<{
  id: string;
  learnerId: string;
  score: number;
  state: "in_progress" | "completed";
}>;

export type ConfirmCommand = Readonly<{
  completionId: string;
  actorLearnerId: string;
}>;

export type ConfirmOutput = Readonly<{
  completionId: string;
  state: "completed";
}>;

export class UseCaseError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

// Chính sách miền: dữ liệu vào -> trạng thái mới; không làm I/O.
export function confirmByPolicy(
  completion: Completion,
  actorLearnerId: string,
): Completion {
  if (completion.learnerId !== actorLearnerId) {
    throw new UseCaseError("NOT_OWNER");
  }
  if (completion.state !== "in_progress") {
    throw new UseCaseError("INVALID_STATE");
  }
  if (!Number.isInteger(completion.score) ||
      completion.score < 0 || completion.score > 100) {
    throw new UseCaseError("INVALID_SCORE");
  }
  if (completion.score < 80) {
    throw new UseCaseError("SCORE_TOO_LOW");
  }

  return { ...completion, state: "completed" };
}

// Interface do core sở hữu: adapter ngoài sẽ triển khai.
export interface CompletionRepository {
  getById(id: string): Promise<Completion | null>;
  save(completion: Completion): Promise<void>;
}

export class ConfirmCompletion {
  constructor(private readonly completions: CompletionRepository) {}

  async execute(command: ConfirmCommand): Promise<ConfirmOutput> {
    const completion = await this.completions.getById(
      command.completionId,
    );
    if (!completion) {
      throw new UseCaseError("NOT_FOUND");
    }

    const changed = confirmByPolicy(
      completion,
      command.actorLearnerId,
    );
    await this.completions.save(changed);

    return { completionId: changed.id, state: changed.state };
  }
}
~~~

Core không chứa từ khóa `req`, `res`, SQL, JSON hay kiểu driver. **ConfirmCommand** diễn tả ý định “xác nhận bản ghi này với danh tính người thực hiện”. **ConfirmOutput** diễn tả kết quả nghiệp vụ, không chứa mã HTTP. `CompletionRepository` là outbound port định nghĩa bởi core; nó chỉ nói use case cần đọc và lưu một `Completion`.

### 4.2. Inbound adapter: HTTP controller chuyển request thành command

File minh họa **src/adapters/http/confirm-completion-controller.ts**:

~~~ts
import {
  ConfirmCompletion,
  UseCaseError,
} from "../../core/confirm-completion";

// Hình thức dữ liệu giao thức nằm hoàn toàn ở adapter.
type HttpRequest = Readonly<{
  params: Readonly<{ id?: string }>;
  // Do middleware xác thực đáng tin cậy cung cấp.
  principal?: Readonly<{ learnerId: string }>;
}>;

type HttpResponse = Readonly<{
  status: number;
  body: Record<string, string>;
}>;

function mapBusinessError(code: string): HttpResponse {
  switch (code) {
    case "NOT_FOUND":
      return { status: 404, body: { error: "COMPLETION_NOT_FOUND" } };
    case "NOT_OWNER":
      return { status: 403, body: { error: "FORBIDDEN" } };
    case "INVALID_STATE":
    case "SCORE_TOO_LOW":
      return { status: 409, body: { error: code } };
    case "INVALID_SCORE":
      return { status: 422, body: { error: code } };
    default:
      return { status: 500, body: { error: "INTERNAL_ERROR" } };
  }
}

export class ConfirmCompletionHttpController {
  constructor(private readonly useCase: ConfirmCompletion) {}

  async handle(request: HttpRequest): Promise<HttpResponse> {
    if (!request.principal?.learnerId) {
      return { status: 401, body: { error: "UNAUTHENTICATED" } };
    }

    const completionId = request.params.id?.trim();
    if (!completionId) {
      return { status: 400, body: { error: "MISSING_COMPLETION_ID" } };
    }

    try {
      const output = await this.useCase.execute({
        completionId,
        actorLearnerId: request.principal.learnerId,
      });
      return {
        status: 200,
        body: {
          completion_id: output.completionId,
          status: output.state,
        },
      };
    } catch (error) {
      if (error instanceof UseCaseError) {
        return mapBusinessError(error.code);
      }
      // Lỗi kỹ thuật cần được ghi log tại ranh giới phù hợp,
      // không lộ thông tin SQL/stack trace cho người dùng.
      return { status: 500, body: { error: "INTERNAL_ERROR" } };
    }
  }
}
~~~

Controller chỉ thực hiện công việc của một **bộ chuyển đổi**:

1. Đọc input từ giao thức HTTP và kiểm tra cấu trúc tối thiểu.
2. Nhận danh tính từ middleware đã xác thực; không lấy `actorLearnerId` tự khai từ request body.
3. Tạo `ConfirmCommand` và gọi use case.
4. Chuyển `ConfirmOutput` thành JSON với trường `completion_id`, đồng thời chuyển lỗi nghiệp vụ thành mã HTTP thích hợp.

**Không đặt** điều kiện `score >= 80` vào controller. Một CLI command hoặc message consumer cũng phải tuân theo điều kiện đó; nếu nó nằm ở HTTP adapter, những đường vào khác có thể bỏ qua quy tắc.

Đây là controller minh họa trung lập framework. Khi dùng Express, Fastify hoặc Spring, một handler rất mỏng có thể nhận request của framework, chuyển sang cấu trúc `HttpRequest` trong ví dụ và ghi `HttpResponse` trở lại giao thức. Ở hệ thống nhiều tenant, cần kết hợp principal và tenant context do lớp xác thực cung cấp; chính sách truy cập dữ liệu phải được kiểm tra ở core và/hoặc truy vấn an toàn, không dựa duy nhất vào một kiểm tra ở HTTP.

### 4.3. Outbound adapter: chuyển bản ghi SQL thành entity

File minh họa **src/adapters/persistence/sql-completion-repository.ts**:

~~~ts
import type {
  Completion,
  CompletionRepository,
} from "../../core/confirm-completion";

type CompletionRow = Readonly<{
  id: string;
  learner_id: string;
  final_score: number;
  state: string;
}>;

// API tối giản để minh họa; driver thực có API riêng.
export interface SqlClient {
  queryOne(
    sql: string,
    params: readonly unknown[],
  ): Promise<CompletionRow | null>;
  execute(sql: string, params: readonly unknown[]): Promise<void>;
}

function toDomain(row: CompletionRow): Completion {
  if (row.state !== "in_progress" && row.state !== "completed") {
    throw new Error("UNSUPPORTED_DB_STATE");
  }
  return {
    id: row.id,
    learnerId: row.learner_id,
    score: row.final_score,
    state: row.state,
  };
}

export class SqlCompletionRepository implements CompletionRepository {
  constructor(private readonly db: SqlClient) {}

  async getById(id: string): Promise<Completion | null> {
    const row = await this.db.queryOne(
      "SELECT id, learner_id, final_score, state " +
        "FROM completions WHERE id = ?",
      [id],
    );
    return row ? toDomain(row) : null;
  }

  async save(completion: Completion): Promise<void> {
    await this.db.execute(
      "UPDATE completions SET state = ? WHERE id = ?",
      [completion.state, completion.id],
    );
  }
}
~~~

Ở đây, `SqlCompletionRepository` biết cú pháp SQL, tên bảng và cột, nhưng chỉ trả về **Completion** cho use case. Mọi tham chiếu đến `CompletionRepository` đều đi **từ adapter vào core**. `toDomain` từ chối giá trị trạng thái lạ thay vì âm thầm coi mọi trạng thái khác là `in_progress`.

**Giới hạn của ví dụ:** Cú pháp placeholder `?` phụ thuộc driver; với PostgreSQL có thể cần `$1`, `$2`. Ví dụ dùng một `SqlClient` giả định, chưa triển khai quản lý kết nối, transaction, quyền truy cập hoặc xử lý lỗi database. Một bản production còn cần chiến lược **cập nhật có điều kiện** (`WHERE state = 'in_progress'` và kiểm tra số hàng thay đổi hoặc version) nếu có thể có hai yêu cầu đồng thời; chỉ dùng `getById` rồi `save` có thể gây tranh chấp trạng thái. Hợp đồng port cần mở rộng phù hợp với những bảo đảm thực sự của nghiệp vụ.

### 4.4. Composition root lắp các adapter vào use case

File minh họa **src/bootstrap/main.ts**:

~~~ts
// Pseudocode: sqlClient và httpRouter do tầng ngoài khởi tạo.
const repository = new SqlCompletionRepository(sqlClient);
const useCase = new ConfirmCompletion(repository);
const controller = new ConfirmCompletionHttpController(useCase);

httpRouter.post("/completions/:id/confirm", async (req, res) => {
  // req.principal là kết quả của middleware xác thực.
  const result = await controller.handle({
    params: { id: req.params.id },
    principal: req.principal,
  });

  res.status(result.status).json(result.body);
});
~~~

**Composition root** được phép biết controller, repository và use case để tạo dependency graph. Core vẫn chỉ import chính các kiểu và interface của mình. Có thể thay `SqlCompletionRepository` bằng một adapter lưu trữ khác mà không cần sửa quy tắc xác nhận hoàn thành.

## 5. Chuyển đổi input/output: quyết định đặt ở đâu?

Xem yêu cầu HTTP chứa `/completions/cmp-17/confirm`. Một số phép kiểm tra khác nhau có thể xuất hiện:

| Điều kiện | Vị trí phù hợp | Lý do |
| --- | --- | --- |
| Tham số `id` của URL bị thiếu hoặc rỗng | Inbound adapter | Lỗi hình dạng request |
| Token không hợp lệ hoặc không xác thực được | Auth middleware / tầng giao diện | Xác minh danh tính theo giao thức |
| Người thực hiện không phải chủ sở hữu bản ghi | Domain/use case, có đủ dữ liệu nghiệp vụ | Cần bảo vệ cả HTTP, CLI và tác vụ nền |
| `finalScore < 80` | Domain policy | Quy tắc hoàn thành khóa học |
| Trạng thái không thuộc enum ở database | Outbound adapter khi map dữ liệu | Lỗi tương thích schema/nguồn dữ liệu |
| Quyết định trả HTTP `409` cho `SCORE_TOO_LOW` | Presenter/HTTP adapter | Chính sách ánh xạ lỗi sang giao thức |
| Đổi `completionId` thành `completion_id` | Presenter/HTTP adapter | Định dạng response phục vụ client |

**Vấn đề thực tế:** nếu input cũng có trường `score` do client gửi, controller có thể parse nó thành số hợp lệ, nhưng use case vẫn phải xác định liệu client **có quyền cung cấp điểm** hay không. Trong ví dụ, điểm được đọc từ repository; người dùng không thể tự sửa điểm trong request xác nhận.

### 5.1. DTO nên ổn định theo nhu cầu của từng phía

Không nhất thiết phải tái sử dụng một kiểu cho cả HTTP, database và domain. Mỗi hợp đồng phục vụ một lý do thay đổi:

~~~text
HTTP request            Input command          Domain entity
URL :id         -->     completionId   -->     Completion.id
auth principal  -->     actorLearnerId -->     Completion.learnerId

Database row            Domain entity           Output DTO       HTTP JSON
learner_id      -->     learnerId
final_score     -->     score
state           -->     state        -->        state       -->   status
id              -->     id           -->        completionId--> completion_id
~~~

Một entity không nên chứa annotation JSON, tên cột SQL hoặc kiểu HTTP status chỉ để tiện cho adapter. Ngược lại, không cần tạo thêm DTO cho mỗi phép gán nếu dự án nhỏ và hai phía có cùng hợp đồng rõ ràng. Mục tiêu là **ngăn chi tiết dễ đổi ở ngoài làm nhiễm phần chính sách ổn định hơn ở trong**.

### 5.2. Chuyển đổi dữ liệu phải bảo toàn ngữ nghĩa

Những chuyển đổi tưởng đơn giản có thể làm lệch nghiệp vụ:

- **Tiền:** nếu API gửi tiền dưới dạng chuỗi thập phân, hãy chuyển sang đơn vị nguyên nhỏ nhất hoặc kiểu decimal phù hợp; không tính tiền nhạy cảm bằng phép cộng `number` thiếu kiểm soát.
- **Thời gian:** nêu rõ timezone, lịch nghiệp vụ và ý nghĩa của thời hạn. Chuyển `timestamp` có timezone sang `Date` hoặc ngày địa phương phải được định nghĩa nhất quán.
- **Trạng thái:** ánh xạ enum có kiểm tra; trạng thái mới trong DB không được tự động biến thành một trạng thái mặc định vô hại.
- **Giá trị rỗng:** phân biệt field không được gửi, `null`, chuỗi rỗng và giá trị mặc định. Không tự diễn giải thành cùng một điều nếu hợp đồng không quy định.
- **Định danh:** định dạng public ID, ID nội bộ và tenant scope có thể khác nhau; adapter phải xử lý an toàn, không ngầm bỏ điều kiện truy cập.
- **Chuẩn hóa:** parse string/number/email ở ranh giới; nhưng chính sách về tính duy nhất, quyền và điều kiện hợp lệ vẫn phải có nơi thực thi đáng tin cậy.

Với dữ liệu đầu vào từ hệ ngoài, mapper nên báo lỗi khi dữ liệu không thể chuyển đổi một cách tin cậy. Việc âm thầm bỏ qua field hoặc chuyển kiểu sai có thể che giấu lỗi tương thích, khó phát hiện hơn khi hệ thống phát triển.

## 6. Ánh xạ lỗi và giao thức

Một use case có thể trả về giá trị hoặc ném lỗi có mã nghiệp vụ. Adapter quyết định **cách trình bày** mã đó trong giao thức cụ thể:

| Tình huống | Biểu diễn ở core | HTTP adapter | CLI / message adapter |
| --- | --- | --- | --- |
| Không tìm thấy | `NOT_FOUND` | 404 | Thông báo không tìm thấy / kết quả thất bại |
| Không đủ điều kiện hoàn thành | `SCORE_TOO_LOW` | 409 (theo hợp đồng ví dụ) | Thông điệp nghiệp vụ tương ứng |
| Không có quyền trên bản ghi | `NOT_OWNER` | 403 hoặc 404 tùy chính sách chống lộ thông tin | Từ chối tác vụ |
| Dữ liệu miền không hợp lệ | `INVALID_SCORE` | 422 | Báo dữ liệu không hợp lệ |
| DB timeout hoặc mất kết nối | Lỗi kỹ thuật / hợp đồng lỗi hạ tầng | 500/503 và log có kiểm soát | Retry/dead-letter theo khả năng phục hồi |

**HTTP status là quyết định của hợp đồng HTTP**, không phải tên gọi bắt buộc của quy tắc nghiệp vụ. Các dịch vụ khác nhau có thể chọn cách ánh xạ khác nhau; quan trọng là nhất quán và có tài liệu cho client.

Không trả trực tiếp raw SQL error, stack trace, thông tin mật hoặc exception của SDK cho người dùng. Adapter có thể chuyển các lỗi hạ tầng dự kiến thành lỗi ứng dụng có chủ đích; lỗi chưa nhận diện cần được ghi log/tracing theo chính sách vận hành. Tránh `catch` rồi giả vờ thành công vì điều này che giấu việc dữ liệu chưa được lưu hoặc chưa gửi.

## 7. Kiểm thử interface adapter tại đúng ranh giới

Tách tầng giúp áp dụng những kiểu kiểm thử khác nhau, thay vì dùng HTTP server và database thật cho mọi quy tắc:

1. **Domain/use-case test với fake port:** xác minh điều kiện điểm, quyền sở hữu, chuyển trạng thái và yêu cầu lưu. Không cần server hay SQL.
2. **Inbound adapter test:** giả lập use case để xác minh parse request, truyền command, ánh xạ output/error sang status và JSON.
3. **Outbound adapter mapping test:** dùng fake SQL client hoặc driver stub để kiểm tra chuyển đổi cột, giá trị null và tham số truy vấn.
4. **Integration/contract test:** chạy adapter với database/SDK gần môi trường thực nhằm xác nhận query, schema, transaction và giao thức bên ngoài.
5. **End-to-end test:** xác nhận cả đường đi từ client đến hệ thống lưu trữ khi cần bảo đảm tích hợp.

Ví dụ **unit test** cho use case bằng Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  ConfirmCompletion,
  type Completion,
  type CompletionRepository,
} from "../src/core/confirm-completion";

const starting: Completion = {
  id: "cmp-17",
  learnerId: "learner-9",
  score: 85,
  state: "in_progress",
};

class FakeRepository implements CompletionRepository {
  saved: Completion | null = null;

  constructor(private readonly current: Completion | null) {}

  async getById(id: string): Promise<Completion | null> {
    return this.current?.id === id ? { ...this.current } : null;
  }

  async save(completion: Completion): Promise<void> {
    this.saved = { ...completion };
  }
}

describe("ConfirmCompletion", () => {
  it("xác nhận và lưu khi đạt điều kiện", async () => {
    const repo = new FakeRepository(starting);
    const useCase = new ConfirmCompletion(repo);

    await expect(useCase.execute({
      completionId: "cmp-17",
      actorLearnerId: "learner-9",
    })).resolves.toEqual({
      completionId: "cmp-17",
      state: "completed",
    });
    expect(repo.saved?.state).toBe("completed");
  });

  it("không lưu nếu điểm dưới ngưỡng", async () => {
    const repo = new FakeRepository({ ...starting, score: 79 });
    const useCase = new ConfirmCompletion(repo);

    await expect(useCase.execute({
      completionId: "cmp-17",
      actorLearnerId: "learner-9",
    })).rejects.toThrow("SCORE_TOO_LOW");
    expect(repo.saved).toBeNull();
  });

  it("không cho người khác xác nhận", async () => {
    const repo = new FakeRepository(starting);
    const useCase = new ConfirmCompletion(repo);

    await expect(useCase.execute({
      completionId: "cmp-17",
      actorLearnerId: "learner-other",
    })).rejects.toThrow("NOT_OWNER");
    expect(repo.saved).toBeNull();
  });
});
~~~

Ví dụ **mapping test** cho outbound adapter mà không cần database thật:

~~~ts
import { expect, it } from "vitest";
import {
  SqlCompletionRepository,
  type SqlClient,
} from "../src/adapters/persistence/sql-completion-repository";

it("chuyển row snake_case sang entity của core", async () => {
  const db: SqlClient = {
    async queryOne(_sql, params) {
      expect(params).toEqual(["cmp-17"]);
      return {
        id: "cmp-17",
        learner_id: "learner-9",
        final_score: 85,
        state: "in_progress",
      };
    },
    async execute() {
      throw new Error("Không gọi execute trong test đọc");
    },
  };
  const repo = new SqlCompletionRepository(db);

  await expect(repo.getById("cmp-17")).resolves.toEqual({
    id: "cmp-17",
    learnerId: "learner-9",
    score: 85,
    state: "in_progress",
  });
});
~~~

Hai ví dụ dùng Vitest và giả định dự án TypeScript đã cấu hình phù hợp; có thể chạy các file test tương ứng bằng `npx vitest run`. Unit test của use case bảo vệ **chính sách**; mapping test bảo vệ **hợp đồng chuyển đổi**. Chúng chưa chứng minh SQL syntax hay transaction đúng với database thực, nên integration test vẫn cần thiết.

Các ca biên đáng bổ sung cho adapter: thiếu trường bắt buộc, enum lạ, kiểu số không hợp lệ, ngày giờ sai timezone, lỗi database, response thiếu dữ liệu, mã lỗi HTTP khác hợp đồng, và trường nhạy cảm vô tình xuất hiện trong JSON.

## 8. Những sai lầm phổ biến khi thiết kế adapter

### 8.1. Để controller trở thành use case

Controller kiểm tra điểm 80, gọi ORM trực tiếp và tự cập nhật state là dấu hiệu phần nghiệp vụ nằm ở vòng ngoài. Nếu sau này thêm CLI hoặc message consumer, các đường vào mới có nguy cơ bỏ qua hoặc sao chép quy tắc. Hãy giữ controller ở vai trò **dịch input/output**, còn việc quyết định đúng/sai theo nghiệp vụ thuộc core.

### 8.2. Cho entity phụ thuộc kiểu dữ liệu framework

Ví dụ `Completion` chứa `Express.Request`, `Prisma.CompletionGetPayload` hoặc annotation serialization đặc thù. Khi đó entity chịu tác động của việc thay framework/ORM. Hãy chuyển chúng thành kiểu nghiệp vụ trong adapter trước khi truyền qua ranh giới.

### 8.3. Dùng một “DTO toàn năng” cho cả HTTP, database và domain

Các phía có mục đích khác nhau: public API cần tính tương thích, database cần hiệu quả lưu trữ, còn domain cần bảo vệ bất biến. Dùng chung một đối tượng có thể khiến việc thêm cột database làm thay đổi JSON công khai hoặc khiến thông tin nội bộ bị lộ. Nên chủ động ánh xạ những hợp đồng thực sự khác nhau.

### 8.4. Chuyển đổi dữ liệu nhưng bỏ sót ngữ nghĩa

Ví dụ biến `null` thành số 0, bỏ timezone khỏi timestamp, lặng lẽ ép enum lạ về `pending`, hoặc parse tiền không chính xác. Mapper cần quy tắc rõ ràng và kiểm thử các ca biên. Những trường hợp không thể chuyển đổi phải được từ chối có kiểm soát.

### 8.5. Interface của core chỉ sao chép API ORM

Một port tên `findUnique(args: PrismaArgs)` khiến core vẫn phụ thuộc kiểu ORM. Port phải diễn tả **nhu cầu của use case**, chẳng hạn `getById(id)` hoặc `save(completion)`, còn adapter tự chuyển sang cú pháp công cụ.

### 8.6. Cho rằng có adapter là đủ để giải quyết nhất quán dữ liệu

Adapter giúp tách phụ thuộc, nhưng không tự bảo đảm atomic update, locking, idempotency hay delivery semantics. Khi nhiều request cùng xác nhận một bản ghi, cần đặc tả giao dịch và cập nhật có điều kiện. Khi chuyển dữ liệu giữa nhiều hệ, cần cân nhắc transaction boundary, outbox, retry và xử lý trùng thông điệp theo yêu cầu nghiệp vụ.

## 9. Checklist thiết kế và tái cấu trúc

Khi xem một controller, presenter hoặc repository adapter, hãy tự hỏi:

- **Mỗi import có đúng chiều?** Core không import framework, SQL driver, SDK hoặc class adapter; adapter được phép import interface/entity của core.
- **Có quyết định nghiệp vụ trong adapter không?** Nếu có điều kiện điểm, trạng thái, quyền hoặc phí mà những kênh khác cũng phải áp dụng, nên đưa về chính sách phù hợp.
- **Input command và output DTO có trung lập giao thức không?** Không chứa request/response framework hoặc những kiểu chỉ thư viện ngoài hiểu.
- **Ánh xạ có tường minh và được kiểm thử không?** Đặc biệt tên field, enum, null, số, thời gian, đơn vị và dữ liệu nhạy cảm.
- **Lỗi có giữ đúng ý nghĩa?** Không để lộ exception hạ tầng cho client, không nuốt lỗi, có ánh xạ ổn định theo hợp đồng từng giao thức.
- **Composition root có thực hiện việc nối dependency không?** Use case nhận port qua constructor thay vì tự tạo database client.
- **Các rủi ro tích hợp có được kiểm tra riêng?** Query thực, schema, race condition, timeout và transaction cần test ở tầng adapter/hệ thống.

Một trình tự tái cấu trúc an toàn là: xác định **quy tắc nghiệp vụ** đang nằm trong controller/ORM → trích về entity/use case → khai báo port theo nhu cầu core → viết mapper và adapter ở tầng ngoài → lắp ghép ở composition root → kiểm thử nghiệp vụ, mapping và tích hợp theo đúng ranh giới.

## 10. Câu hỏi vận dụng

1. Một REST API mới cần đổi field response từ `completion_id` thành `id`. Bạn nên sửa entity, use case hay HTTP adapter? Vì sao?
2. Hệ thống thay PostgreSQL bằng một dịch vụ lưu trữ khác. Thành phần nào phải viết lại để `ConfirmCompletion` hoạt động như cũ?
3. Nếu HTTP controller từ chối bản ghi có điểm dưới 80, nhưng một message consumer khác gọi thẳng use case, nguy cơ gì xảy ra?
4. Vì sao việc interface repository nằm trong package infrastructure vẫn có thể vi phạm Dependency Rule?
5. Một adapter chuyển mọi trạng thái lạ từ database thành `in_progress`. Điều gì có thể xảy ra và kiểm thử nào phát hiện được?

**Gợi ý:** (1) HTTP adapter do khác biệt hợp đồng JSON; (2) outbound adapter và composition root, miễn port vẫn đáp ứng đúng ngữ nghĩa; (3) chính sách có thể bị vượt qua; (4) core vẫn phụ thuộc mã nguồn phía ngoài nếu import interface đó; (5) trạng thái không hợp lệ bị che giấu, cần mapping/contract test và chiến lược báo lỗi tường minh.

## 11. Kết luận

Trong Clean Architecture, **interface adapter là lớp phiên dịch giữa giao thức/định dạng bên ngoài và các chính sách bên trong**. Inbound adapter tạo input command từ HTTP, CLI hoặc message; outbound adapter triển khai các port do core sở hữu để làm việc với database và dịch vụ; presenter chuyển output nghiệp vụ thành biểu diễn phù hợp với giao diện.

Khi các trách nhiệm chuyển đổi được đặt đúng chỗ, entity và use case không cần biết web framework, ORM, schema database hoặc chi tiết SDK. **Dependency Rule** được duy trì, quy tắc nghiệp vụ có thể kiểm thử độc lập và thay đổi hạ tầng tập trung ở adapter cùng composition root. Chất lượng thiết kế còn phụ thuộc vào việc bảo toàn ngữ nghĩa dữ liệu, ranh giới bảo mật và các bảo đảm nhất quán trong quá trình chuyển đổi.
