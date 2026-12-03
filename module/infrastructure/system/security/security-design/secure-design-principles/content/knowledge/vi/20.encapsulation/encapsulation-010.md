# Kết hợp encapsulation với immutability

> **Chương:** Encapsulation  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Trọng tâm:** Giữ bất biến bảo mật bằng cách **đóng gói trạng thái và thao tác nhạy cảm** (*encapsulation*), đồng thời **tránh để dữ liệu/bằng chứng đã phát hành bị sửa ngoài ý muốn** (*immutability*). Bài học kết hợp đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, xác định ranh giới tin cậy, giảm bề mặt tấn công và xem xét quyết định kiến trúc trước triển khai.

## 1. Bài toán: một object bị sửa ở nơi không thực hiện kiểm tra quyền

Một nền tảng SaaS quản lý tài liệu có quy tắc: chỉ chủ sở hữu hoặc người được ủy quyền hợp lệ mới được chia sẻ tài liệu, và tài liệu ở trạng thái `LOCKED` không được tạo quyền chia sẻ mới.

Ban đầu, Document API kiểm tra quyền rồi lấy một object `document` từ repository. Sau đó API đưa object này cho worker ghi log, bộ xử lý template và middleware cache. Các thành phần cùng giữ **tham chiếu đến một object có thể sửa**:

```typescript
// Anti-pattern minh họa: không dùng trong hệ thống thật.
const document = await repository.findById(documentId);
if (await policy.canShare(actor, document)) {
  document.sharedWith.push(recipientId);
}
await auditService.record(document);
await repository.save(document);
```

Nhìn qua, mã đã gọi `canShare`. Nhưng nếu một thành phần khác có thể sửa `document.ownerId`, `document.tenantId`, `document.status` hoặc `document.sharedWith` **sau khi kiểm tra**, hoặc thay các thuộc tính đó trước lần kiểm tra tiếp theo, hệ thống đang để quá nhiều nơi có thể thay đổi trạng thái ảnh hưởng đến quyền.

Ví dụ nguy hiểm hơn:

```typescript
const doc = await repository.findById(id);
renderPreview(doc); // plugin có thể sửa doc.status hoặc doc.sharedWith
await repository.save(doc); // lưu cả những thay đổi không được cấp quyền
```

Một plugin được phép **đọc để dựng bản xem trước** không nên được trao tham chiếu có thể sửa toàn bộ aggregate. Nếu chỉ cần hiển thị tiêu đề và trạng thái, plugin không cần cả danh sách credential, quyền hoặc đối tượng có phương thức ghi.

Kết hợp **encapsulation + immutability** giải quyết hai mặt bổ sung:

- **Encapsulation:** Chỉ những operation có chủ đích và thuộc quyền kiểm soát mới được thay trạng thái quan trọng; caller không thao tác trực tiếp trường nhạy cảm.
- **Immutability:** Bản dữ liệu đã đưa cho consumer không thể bị consumer thay đổi tại chỗ để tác động ngược trở lại nguồn; muốn thay trạng thái phải tạo giá trị/trạng thái mới qua đường có kiểm soát.

Hai cơ chế **không thay thế kiểm tra phân quyền**. Nếu một object có setter hẹp nhưng caller chưa được xác thực vẫn được gọi setter đó, hệ thống vẫn có lỗ hổng. Mục tiêu là khiến hành động ngoài policy **khó biểu diễn và không có đường thực thi dễ bỏ qua**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt encapsulation, immutable value, immutable snapshot, append-only record và trạng thái nghiệp vụ có thể biến đổi có kiểm soát.
2. Thiết kế API domain không phơi bày setter, mutable collection hoặc tham chiếu nội bộ chứa thông tin nhạy cảm.
3. Hiểu giới hạn của `readonly`, `const`, `Object.freeze`, shallow copy và deep copy; không xem cú pháp là ranh giới bảo mật tuyệt đối.
4. Kết hợp phân quyền theo subject–action–resource với kiểm tra bất biến, version và giao dịch tại điểm ghi.
5. Áp dụng cho dữ liệu đa tenant, tác vụ bất đồng bộ, cache, policy/configuration, audit và secret.
6. Đánh giá trade-off về hiệu năng, bộ nhớ, quản lý phiên bản, thu hồi quyền và độ phức tạp.
7. Viết ca thử kiểm chứng thay đổi trái quyền **không gây side effect** tại database, storage, queue và control plane.

## 2. Định nghĩa chuẩn: hai nguyên tắc có nhiệm vụ khác nhau

**Encapsulation (đóng gói)** là nguyên tắc đặt trạng thái và thao tác liên quan sau một giao diện có trách nhiệm rõ, che những chi tiết không nên được phụ thuộc hay sửa trực tiếp. Trong security design, điều quan trọng không chỉ là giấu field, mà là **giới hạn ai có thể gây ra thay đổi nào và duy trì các bất biến bắt buộc**.

**Immutability (tính bất biến)** là thuộc tính một giá trị/đối tượng hoặc phiên bản trạng thái **không thể bị thay đổi qua các thao tác đã định** sau khi tạo. Một thay đổi hợp lệ thường tạo **phiên bản hoặc giá trị mới**, thay vì sửa tham chiếu đã phát cho nhiều consumer.

| Khía cạnh | Encapsulation | Immutability |
|---|---|---|
| Câu hỏi | Ai có thể đọc/sửa trạng thái, qua API nào? | Dữ liệu đã phát hành có thể bị sửa tại chỗ không? |
| Bảo vệ chính | Luồng biến đổi và các bất biến trong module | Không cho consumer làm thay đổi giá trị mà họ đang giữ |
| Cơ chế thường gặp | Private fields, domain methods, capability hẹp, module boundary, API PEP | Value object, copy-on-write, immutable collection, snapshot, version |
| Lỗi phòng ngừa | Ghi trực tiếp `isAdmin`, sửa owner/tenant, gọi setter tùy ý | Shared mutable state, aliasing, sửa dữ liệu sau xác minh |
| Không tự bảo đảm | Permission của caller hoặc chống bypass tại DB/storage | Dữ liệu ban đầu đúng, có thẩm quyền hoặc còn hiệu lực |
| Phần cần phối hợp | Kiểm tra quyền trước và trong thao tác có hậu quả | Truyền bản snapshot/bằng chứng có phạm vi, tránh sửa ngoài API |

### 2.1. Bất biến không giống “mọi thứ phải bất biến”

Hệ thống nghiệp vụ phải thay đổi: tài liệu chuyển `DRAFT → APPROVED`, người dùng bị thu hồi quyền, secret phải được xoay vòng, chính sách được nâng phiên bản. Nếu ép tất cả dữ liệu “bất biến mãi mãi”, hệ thống có thể **không xóa/thu hồi được**, hoặc phải tạo những đường phá lệ nguy hiểm.

Cách nhìn phù hợp hơn:

> **Snapshot đã xuất bản thì bất biến; trạng thái nghiệp vụ có thể tiến hóa qua command được ủy quyền, có điều kiện và có dấu vết.**

Ví dụ `DocumentVersion v12` bất biến; hành động `approveDocument` tạo `v13` khi actor đủ quyền và trạng thái còn phù hợp. Đầu đọc v12 không thể lén sửa v13 qua một tham chiếu dùng chung.

### 2.2. Object-oriented encapsulation không phải boundary bảo mật độc lập

Trong cùng một process, mã có quyền thực thi tương đương có thể sử dụng reflection, native code, monkey patching, ép kiểu hoặc API nội bộ tùy ngôn ngữ. `private`, `readonly` và `Object.freeze` chủ yếu giúp **cấu trúc lập trình và ngăn lỗi vô ý**. Chúng không thay OS sandbox, process isolation, IAM, chính sách database hay kiểm tra quyền ở server.

Nếu threat model cho phép attacker chạy mã tùy ý trong cùng process hoặc sửa bytecode, **chỉ encapsulation cấp ngôn ngữ không đủ làm ranh giới chống attacker đó**. Phải xét bảo vệ ở tiến trình, credential, network và nguồn dữ liệu.

## 3. Xây mô hình đe dọa trước khi chọn kỹ thuật

Giả sử Document Service phục vụ hai tenant A/B, plugin preview không tin cậy hoàn toàn và worker export chạy bất đồng bộ.

| Đối thủ hoặc tình huống | Khả năng giả định | Tài sản cần bảo vệ | Bất biến mong muốn |
|---|---|---|---|
| User A đã đăng nhập | Điều khiển body, header và resource ID trong request | Dữ liệu và grant của B | Không đọc/ghi tài liệu B nếu không có quyền |
| Plugin preview có bug | Có thể sửa object được truyền vào nếu là mutable | Tenant, owner, classification, share grants | Chỉ nhận dữ liệu hiển thị; không sửa state gốc |
| Worker dùng tham chiếu cũ | Được cấp job ở thời điểm t1, chạy ở t2 | Quyền xuất tài liệu, dữ liệu kết quả | Không thực thi khi quyền/điều kiện không còn hợp lệ |
| Process server bị chiếm | Có thể dùng mọi credential và API mà process có | DB, storage, KMS, control plane | Quyền ngoài process giới hạn blast radius |
| Operator cấu hình sai | Có thể triển khai code hoặc policy theo role | Chính sách truy cập, config, audit | Không thay đổi quyền không kiểm soát |
| Ghi đồng thời | Hai request thao tác trên cùng tài liệu | Tính nhất quán version, phê duyệt và grant | Không mất update hoặc ghi sai trạng thái |

Một quyết định thiết kế phải nêu rõ **mình đang ngăn loại rủi ro nào**. Deep-freeze một object giải quyết việc consumer sửa tham chiếu trong process; nó không ngăn endpoint `PATCH /documents/{id}` ghi trái quyền vào database. Ngược lại, DB row-level security có thể giới hạn tác động dữ liệu nhưng không bảo vệ code khỏi việc shared cache bị sửa nhầm.

### 3.1. Các ranh giới cần nhận diện

- **Request bên ngoài → API:** input không có thẩm quyền quyết định owner, tenant và quyền.
- **API/domain → plugin, serializer, template:** consumer cần bản dữ liệu tối thiểu thay vì mutable aggregate.
- **Domain → repository/DB:** thao tác ghi phải giữ điều kiện về actor, tenant, state, version và policy.
- **API → queue/worker:** snapshot và quyền tại enqueue không tự còn đúng lúc execute.
- **Runtime → IAM/KMS/backup:** cấp quyền hạ tầng tối thiểu độc lập với getter/setter trong code.

## 4. Vì sao hai kỹ thuật bổ trợ nhau?

Với một aggregate có tài sản nhạy cảm, ta cần:

1. **Che state thật:** Không phát ra tham chiếu đến map quyền, secret, collection có thể sửa hoặc connection có thể nâng role.
2. **Đưa ra một API hành động rõ:** `grantRead`, `revokeGrant`, `lockDocument` thay cho `setField(name, value)`.
3. **Nhận đối tượng bất biến khi đọc:** View/snapshot chứa những trường cần cho mục đích, không có setter hoặc reference đến state nội bộ.
4. **Kiểm tra danh tính và quyền:** Mỗi command nhạy cảm có principal, action, resource và context được xác minh.
5. **Bảo vệ điểm ghi:** Dùng transaction/version và quyền DB/storage để ngăn sửa không hợp lệ khi nhiều request cùng chạy.
6. **Ghi nhận thay đổi có dấu vết:** Nếu cần, phát event hoặc audit record chỉ sau một thao tác hợp lệ, với log riêng không chứa bí mật.

```mermaid
flowchart LR
    U["Caller, plugin, worker"] --> C["Command/API PEP"]
    C --> A["AuthN + AuthZ theo action/resource"]
    A --> AGG["Aggregate: state private + invariant methods"]
    AGG --> REPO["Repository: conditional write, version guard"]
    REPO --> DB[("DB/Storage, role ít quyền")]
    AGG --> SNAP["Immutable snapshot / DTO tối thiểu"]
    SNAP --> VIEW["Serializer / Preview / Analytics"]
    VIEW -. "Không sửa được aggregate qua snapshot" .-> AGG
    A -->|"DENY/UNKNOWN/ERROR"| STOP["Không tạo side effect"]
```

Ranh giới này là **hợp đồng logic**. Nếu một plugin thực sự không đáng tin và có thể chạy mã bất kỳ, cần cách ly process cùng với quyền file, network và secret, không chỉ chuyển một object bất biến.

## 5. Anti-pattern: object dữ liệu vừa là response, vừa là mutable entity

Một lớp dữ liệu được sử dụng trực tiếp làm đối tượng lưu DB, đối tượng domain, cache value và JSON response dễ tạo **mass assignment** và **aliasing**.

```typescript
// Anti-pattern: người dùng kiểm soát các field mang ý nghĩa quyền.
async function patchDocument(req: Request) {
  const document = await repository.load(req.params.id);
  Object.assign(document, req.body);
  await repository.save(document);
}
```

Nếu `req.body` chứa:

```json
{
  "title": "Tài liệu mới",
  "ownerId": "attacker",
  "tenantId": "tenant-B",
  "status": "PUBLISHED",
  "sharedWith": ["public"]
}
```

thì một chức năng sửa tiêu đề có thể bị lạm dụng để sửa **thuộc tính bảo mật**, ngay cả khi endpoint yêu cầu đăng nhập. Tài liệu domain không nên cho caller quyết định trạng thái `PUBLISHED` bằng cách gán field tự do.

Các triệu chứng tương tự:

- `document.permissions.push(userId)` xuất hiện ở controller, plugin và worker.
- Một DTO trả về `roles: Set<string>` dùng chung Set với session gốc.
- Cấu hình `security.allowExternalSharing` được sửa trực tiếp bởi feature-flag code.
- Cùng object `RequestContext` được truyền qua các hook, hook có thể đổi `principal.isAdmin`.
- Repository trả về record có trường `isTrusted` rồi hệ thống tin trường đó là quyết định policy.

### 5.1. Phân biệt DTO, domain aggregate và persistence model

| Kiểu dữ liệu | Mục đích | Khuyến nghị |
|---|---|---|
| **Input DTO** | Nhận yêu cầu từ bên ngoài | Chỉ các field được phép nhập; validate schema, size và semantics |
| **Authenticated context** | Mang danh tính đã xác minh | Tạo tại trust boundary, không nhận từ body tùy ý |
| **Domain aggregate** | Giữ trạng thái và bất biến nghiệp vụ | State private; command methods có điều kiện |
| **Immutable snapshot/view** | Chuyển thông tin cho consumer | Giới hạn dữ liệu, sao chép cần thiết, không để mutable alias |
| **Persistence model** | Lưu/load dữ liệu ở DB | Mapping rõ, không dùng `save(all fields)` từ input ngoài |
| **Security decision** | Kết quả đánh giá policy có phạm vi | Bất biến về outcome/binding/version/expiry; chỉ PEP áp dụng khi hợp lệ |

Một class có thể gộp vai trò trong ứng dụng rất nhỏ nếu được kiểm soát, nhưng **gộp cùng một mutable object qua nhiều trust context** là dấu hiệu cần review.

## 6. Thiết kế aggregate: trạng thái private, command có điều kiện

Ví dụ TypeScript minh họa API domain. Để tập trung vào encapsulation, đoạn này **chỉ kiểm tra bất biến nội tại**; kiểm tra quyền caller nằm ở command handler được trình bày tiếp theo.

```typescript
type DocumentState = "DRAFT" | "REVIEW" | "LOCKED";

type DocumentView = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  state: DocumentState;
  version: number;
  readers: readonly string[];
}>;

type DocumentRow = {
  id: string;
  tenantId: string;
  ownerId: string;
  state: DocumentState;
  version: number;
  readers: string[];
};

class DocumentAggregate {
  #id: string;
  #tenantId: string;
  #ownerId: string;
  #state: DocumentState;
  #version: number;
  #readers: Set<string>;

  private constructor(row: DocumentRow) {
    this.#id = row.id;
    this.#tenantId = row.tenantId;
    this.#ownerId = row.ownerId;
    this.#state = row.state;
    this.#version = row.version;
    this.#readers = new Set(row.readers);
  }

  static fromVerifiedRow(row: DocumentRow): DocumentAggregate {
    // Chỉ repository/loader tin cậy được gọi trong kiến trúc thực tế.
    // Cần validate row và quản lý module/constructor ở runtime.
    if (!row.id || !row.tenantId || row.version < 0) {
      throw new Error("Invalid document state");
    }
    return new DocumentAggregate(row);
  }

  snapshot(): DocumentView {
    // Sao chép Set thành mảng primitive, rồi đóng băng view.
    return Object.freeze({
      id: this.#id,
      tenantId: this.#tenantId,
      ownerId: this.#ownerId,
      state: this.#state,
      version: this.#version,
      readers: Object.freeze([...this.#readers]),
    });
  }

  grantReadAfterAuthorization(
    recipientId: string,
    expectedVersion: number
  ): void {
    if (this.#state === "LOCKED") {
      throw new Error("Document is locked");
    }
    if (this.#version !== expectedVersion) {
      throw new Error("Stale document version");
    }
    if (!recipientId) {
      throw new Error("Invalid recipient");
    }
    if (!this.#readers.has(recipientId)) {
      this.#readers.add(recipientId);
      this.#version += 1;
    }
  }
}
```

Đoạn code minh họa được một số điều:

- `#readers` không được trả trực tiếp cho consumer; `snapshot()` tạo mảng mới.
- Caller không thể tùy ý gán `ownerId`, `tenantId` hoặc `state` qua API công khai của aggregate.
- Không phải mọi thao tác đều bị cấm: `grantReadAfterAuthorization` là **một cách biến đổi có điều kiện**.
- Kiểm tra `state` và `version` đặt cạnh biến đổi state trong domain.

**Giới hạn quan trọng:** Tên `grantReadAfterAuthorization` không tự xác minh quyền. Bất kỳ code nào có tham chiếu aggregate và được phép gọi method vẫn có thể gọi nó; phiên bản không thay thế việc xét actor. Vì vậy ứng dụng cần **command handler / PEP và repository có quyền ghi hạn chế**, hoặc giấu method khỏi các consumer không tin cậy ở cấp module/tiến trình. `fromVerifiedRow` cũng không thật sự xác minh DB chỉ vì tên như vậy: cần bảo đảm chỉ luồng load đáng tin cung cấp input.

### 6.1. Encapsulation phải kiểm soát cả “các đường sửa khác”

Không chỉ các setter. Nếu repository cung cấp `updateAnyField(id, patch)`, một HTTP handler khác có thể bỏ qua aggregate. Nếu worker dùng cùng DB role để chạy SQL tùy ý, quy tắc domain có thể bị bypass. Cần:

- Bỏ API ghi tổng quát không cần thiết khỏi đường user-facing.
- Dùng command rõ action, đối tượng, actor và scope.
- Giới hạn quyền DB/storage theo nhiệm vụ; cân nhắc constraint hoặc chính sách DB cho bất biến có thể biểu diễn.
- Kiểm thử đường REST/gRPC, queue, admin, migration, import và đường storage trực tiếp.

## 7. Đặt authorization ở command handler nhưng không tách rời enforcement

Một command handler có thể tải snapshot từ repository, hỏi PDP theo action/resource, rồi yêu cầu thao tác ghi có điều kiện. Điều quan trọng là **quyết định phải áp dụng cho cùng tài nguyên và trạng thái mà thao tác cuối sử dụng**.

```typescript
// Mã giả TypeScript: interface minh họa, không phải hệ thống authz hoàn chỉnh.
async function grantDocumentRead(
  actor: VerifiedPrincipal,
  documentId: string,
  recipientId: string
): Promise<void> {
  const document = await repository.load(documentId);
  if (!document) throw new Error("Not found or not available");

  const view = document.snapshot();
  const decision = await authorizer.evaluate({
    principal: actor,
    action: "document.grant_read",
    resource: view,
    context: { recipientId },
  });

  if (!validAllowFor(decision, actor, view, recipientId)) {
    throw new Error("Not authorized");
  }

  // Repository thực thi command với điều kiện quyền/state/version ở
  // điểm ghi; không chỉ load-modify-save một object cũ không kiểm tra.
  await repository.grantReadConditionally({
    documentId,
    expectedVersion: view.version,
    actorId: actor.id,
    recipientId,
    authorizationBinding: decision.binding,
  });
}
```

Ở đây `VerifiedPrincipal`, `decision.binding` và các hàm là **interface khái niệm**. Các object typed có thể bị giả bằng ép kiểu hoặc caller có quyền code, nên chỉ **boundary xác thực/PDP đáng tin** được cấp chúng. `repository.grantReadConditionally` phải kiểm tra điều kiện thực chứ không tin rằng `binding` do bất kỳ caller nào tự tạo là đủ.

### 7.1. Cách tránh biến PEP thành một hàm tiện ích tùy chọn

Một phương án là chỉ expose use case `GrantRead` qua module công khai, còn repository write primitive không export ra controller/plugin. Với service riêng, chỉ expose endpoint có xác thực và phân quyền; DB credential của ứng dụng không cấp cho plugin. Nếu có đường CLI/batch/migration cần quyền cao hơn, quy trình đó phải có **ủy quyền quản trị riêng**, không đi vòng với cờ `skipAuthorization=true` từ input.

**Hạn quyền một module là biện pháp giảm lỗi lập trình; hạn quyền một process/role là lớp bảo vệ trước khi một module bị chiếm quyền.** Hai lớp nên phối hợp để giảm blast radius.

## 8. Immutability của snapshot: shallow, deep và aliasing

Một giá trị có kiểu `Readonly<T>` trong TypeScript là ràng buộc **lúc biên dịch**; nó không làm object bất biến ở runtime. `const x = ...` chỉ ngăn gán lại biến `x`, không ngăn sửa các field của object được tham chiếu.

```typescript
const session = {
  principal: { id: "user-A", roles: ["reader"] },
};
Object.freeze(session);

// session không đổi property top-level, nhưng nested vẫn có thể sửa:
session.principal.roles.push("admin");
```

**Vấn đề:** `Object.freeze` mặc định **shallow**; nested object và array chưa được freeze. Một `Readonly<T>` hoặc `Object.freeze` cũng không tự thu hồi quyền của các tham chiếu đã được phát trước đó.

### 8.1. Các kỹ thuật và giới hạn

| Kỹ thuật | Giá trị | Giới hạn |
|---|---|---|
| `const` | Không gán lại biến đã khai báo | Object/array vẫn có thể mutable |
| `readonly` / `Readonly<T>` | API compile-time hạn sửa field theo kiểu | Không ngăn mutation runtime, ép kiểu, alias hoặc nested reference |
| `Object.freeze` | Chặn nhiều sửa đổi property trực tiếp ở runtime | Mặc định shallow; không đóng băng mọi cấu trúc nội bộ hoặc đối tượng liên quan |
| Copy với spread | Tạo một object/array mới ở tầng nông | Nested object vẫn chia sẻ tham chiếu |
| Deep copy theo schema | Cắt alias đến cấu trúc nested được sao chép | Tốn chi phí; cần xử lý type đặc biệt, secret và đối tượng không clone được |
| Immutable/persistent collection | Cập nhật tạo cấu trúc logic mới, có thể chia sẻ phần không thay | API/semantics và dữ liệu con vẫn cần kiểm tra; không là sandbox |
| Immutable DTO/schema | Giảm field có thể thay và scope dữ liệu chuyển đi | Không xác minh nguồn/ủy quyền chỉ nhờ cấu trúc |
| DB snapshot/version | Bản ghi có version có thể kiểm chứng | Version chỉ giúp phát hiện đổi state, không tự xét permission |

### 8.2. Đừng trả `Map`/ `Set` gốc qua getter

```typescript
class AccessPolicy {
  #members = new Set<string>();

  // Sai: caller có thể sửa Set gốc.
  getMembersUnsafe(): Set<string> {
    return this.#members;
  }

  // Tốt hơn với chuỗi primitive:
  membersSnapshot(): readonly string[] {
    return Object.freeze([...this.#members]);
  }
}
```

`Object.freeze(new Set(...))` **không làm các thao tác `add/delete/clear` trên Set bất khả thi** chỉ bằng cơ chế freeze thông thường; các entry của collection nằm trong cấu trúc nội bộ. Để cung cấp view bất biến, có thể tạo mảng snapshot primitive, dùng wrapper không expose mutator, hoặc immutable collection với hợp đồng rõ.

### 8.3. Bất biến là bất biến đối với ai?

Một snapshot trong process có thể được bảo vệ khỏi consumer sửa bằng API thông thường. Nhưng nếu dữ liệu được gửi qua mạng, client có thể **tạo thông điệp khác**; server không nên xem một JSON field `readonly` là bằng chứng toàn vẹn. Nếu cần bảo vệ tính toàn vẹn giữa hệ thống, phải dùng kênh xác thực, chữ ký/MAC hoặc cơ chế nguồn có thẩm quyền theo threat model và vẫn kiểm tra action/resource.

## 9. “Immutable identity context” không có nghĩa permission không đổi

Sau khi xác thực token, service có thể tạo một snapshot danh tính chỉ đọc:

```text
VerifiedPrincipalSnapshot:
  subject = user-A
  issuer = trusted-identity-provider
  audience = document-service
  authenticated_at = t1
  credential_expires_at = t2
  authentication_strength = ...
```

Snapshot giúp middleware hoặc plugin không sửa `subject=user-B` qua cùng reference. Nhưng **permission là quyết định theo action/resource và thời điểm**. Giữ `principal` bất biến không làm các role, membership, grant hoặc session luôn còn hiệu lực:

- Người dùng bị khóa hoặc rời tenant.
- Chủ tài liệu chuyển quyền sở hữu, đổi phân loại hoặc bị khóa.
- Chính sách mới có hiệu lực; token cũ có thể chưa hết hạn.
- Phiên impersonation của nhân viên hỗ trợ kết thúc.
- Tài khoản workload bị thu hồi hoặc service đổi nhiệm vụ.

Thiết kế tốt phân biệt:

```text
IdentitySnapshot: bằng chứng ai đã xác thực trong phạm vi/hiệu lực nào
AuthorizationDecision: kết luận cho action + resource + context theo policy
ResourceSnapshot: dữ kiện của đối tượng ở một version/thời điểm
```

Không nên gắn `isAdmin: true` vào một context immutable rồi suy rằng nó cho mọi action vô thời hạn. `readonly` ngăn một kiểu sửa dữ liệu, **không tự giải quyết thu hồi quyền**.

### 9.1. Tách authentication claim và effective permission

Một claim `scope=documents.read` trong access token hợp lệ có thể nói token được dùng cho **một loại thao tác** trên resource server phù hợp. Nó không tự cấp quyền đọc mọi tài liệu của tenant khác nếu policy còn ràng buộc ACL/owner/tenant. Quyết định `ALLOW` có thể được tạo bằng evaluator đọc cả principal và resource snapshot đáng tin.

## 10. Concurrency và TOCTOU: immutable snapshot chưa đủ

Một snapshot ở thời điểm `t1` có thể đúng nhưng **cũ** khi một command chạy tại `t2`. Ví dụ:

1. Request A tải `Document v12`, `state=DRAFT`, actor còn quyền share.
2. Request B khóa tài liệu và ghi `Document v13`.
3. Request A dùng quyết định trên `v12` để ghi grant, bất chấp tài liệu đã khóa.

Các snapshot vẫn immutable và không ai sửa nhầm tham chiếu, nhưng **bất biến nghiệp vụ đã bị vi phạm ở điểm commit** nếu repository chỉ ghi dữ liệu mà không đối chiếu version/state.

```mermaid
sequenceDiagram
    participant A as Request A
    participant P as Policy
    participant B as Request B
    participant DB as Database
    A->>DB: Read Document v12, state=DRAFT
    A->>P: Check document.share trên v12
    P-->>A: ALLOW tại t1
    B->>DB: Lock document, v12 -> v13
    A->>DB: Grant read nếu version=12 và state=DRAFT
    DB-->>A: 0 row / CONFLICT
    A-->>A: Không ghi grant; có thể re-evaluate
```

**Optimistic concurrency control (OCC)** hoặc transaction với các ràng buộc thích hợp có thể giữ việc kiểm tra trạng thái và cập nhật gắn với nhau.

### 10.1. SQL có điều kiện tại điểm ghi

```sql
-- Minh họa điều kiện ở thời điểm commit, không phải policy hoàn chỉnh.
UPDATE documents
SET version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

Nếu kết quả **0 hàng**, thao tác dựa trên snapshot cũ không được xem là thành công. Với command tạo grant, cần bảo đảm thay version và tạo grant có **tính nguyên tử theo yêu cầu nghiệp vụ**, chẳng hạn trong transaction với khóa/trạng thái phù hợp; nếu không, hai lệnh tách rời vẫn có thể tạo khoảng trống.

Một ví dụ khái niệm:

```text
BEGIN TRANSACTION
  load document metadata + relevant authorization facts
  verify current authority and required invariant
  conditionally update version/state
  if update_count != 1: ROLLBACK + CONFLICT
  insert share_grant with verified scope
COMMIT
```

Không phải mọi policy fact đều nằm cùng DB; group membership hoặc phê duyệt có thể ở dịch vụ khác. Khi đó cần xác định **độ tươi, version hoặc quyền ủy nhiệm được cấp** cho hành động nhạy cảm, không giả định một transaction DB bảo đảm đồng bộ mọi dependency.

### 10.2. Immutable record không tự giải quyết lost update

Hai consumer cùng đọc v12 và mỗi bên tạo v13 khác nhau. Nếu backend dùng “last writer wins” không kiểm soát, một thay đổi hợp lệ có thể mất. Cần chọn giải pháp theo nghiệp vụ:

- So sánh version và retry có điều kiện.
- Transaction và ràng buộc uniqueness/foreign key phù hợp.
- Khóa hoặc tuần tự hóa thao tác trong một vùng nhất định.
- Gộp sự kiện theo quy tắc xung đột đã thiết kế.

**Immutability giảm aliasing; concurrency control giữ tính nhất quán khi có nhiều bản trạng thái.** Hai vấn đề khác nhau.

## 11. Phân biệt state “không sửa tại chỗ” và append-only log

Một số thiết kế dùng **event sourcing**: thay vì cập nhật duy nhất một record state, ghi một chuỗi event bất biến rồi dựng trạng thái hiện hành. Ví dụ:

```text
DocumentCreated(documentId, tenantId)
ReadAccessGranted(documentId, userB, actorA, policyVersion)
DocumentLocked(documentId, actorOwner)
ReadAccessRevoked(documentId, userB, actorOwner)
```

Event append-only có thể hỗ trợ audit, điều tra và tái dựng tiến trình nếu được triển khai đúng. Tuy nhiên:

- Một event chỉ đáng tin nếu **người ghi có thẩm quyền**, message có nguồn được xác minh và nội dung được kiểm tra.
- Event immutable **không bảo đảm event đúng**: `ReadAccessGranted` sai quyền vẫn là một ghi nhận sai không thể sửa tại chỗ.
- Projection/cache có thể trễ hoặc sai; truy vấn quyền phải hiểu **staleness** và mô hình nhất quán.
- Để sửa lỗi hoặc thu hồi, thường ghi **event bù/correction** chứ không xóa event lịch sử; đó không có nghĩa hành động đã xảy ra có thể hoàn tác mọi tác động.
- Log append-only **không tự chống xóa hoặc sửa bởi administrator/storage root**. Cần quyền ghi/đọc riêng, retention, kiểm tra integrity, cơ chế write-once nếu phù hợp và giám sát độc lập.
- Dữ liệu cá nhân/secret trong log lịch sử có thể gây vấn đề **xóa dữ liệu, retention và quyền riêng tư**. “Immutable” không được dùng làm lý do giữ secret vô hạn.

### 11.1. Event là dữ liệu, không là command tự có quyền

Một producer có thể gửi `DocumentApproved` lên queue. Consumer không được tự xem tên event là bằng chứng actor đã được phép phê duyệt. Cần xác minh producer, event schema, aggregate/version, nguồn action và các điều kiện bất biến phù hợp. Với hệ thống có nguồn sự kiện chuẩn hóa, consumer phải hiểu bảo đảm của nguồn và điểm đã thực thi quyền, không tin mọi message có cùng tên.

## 12. DTO bất biến và giới hạn dữ liệu khi qua trust boundary

Khi API gửi dữ liệu cho preview plugin, analytics hoặc đối tác, **không nên chuyển cả aggregate và quyền nội bộ**. Tạo immutable DTO chỉ chứa những trường cần cho mục đích:

```typescript
type PublicDocumentPreview = Readonly<{
  id: string;
  title: string;
  displayStatus: "draft" | "available";
  version: number;
}>;

function toPreview(view: InternalDocumentView): PublicDocumentPreview {
  return Object.freeze({
    id: view.id,
    title: view.title,
    displayStatus: view.status === "PUBLISHED" ? "available" : "draft",
    version: view.version,
  });
}
```

**Data minimization** ở đây quan trọng ngang immutability: một snapshot `Object.freeze({...allSecrets, ...allUsers})` vẫn làm lộ dữ liệu nếu consumer có thể đọc nó. Không gửi `ownerEmail`, token, permission map hoặc PII nếu một preview không cần.

### 12.1. Snapshot là thông tin ở một thời điểm, không là quyền sửa

Kết quả JSON hoặc protobuf được gửi qua RPC có thể được bên nhận sao chép/sửa ở hệ thống của họ. Cần tách:

- **Read model:** Dữ liệu quan sát ở một version, không có quyền thay domain.
- **Command:** Ý định yêu cầu biến đổi, phải xác thực caller/ủy nhiệm và policy.
- **Event:** Thông tin về điều đã xảy ra, có nguồn, ID, version và ý nghĩa rõ.
- **Capability:** Bằng chứng một quyền rất cụ thể có thể được nơi nhận xác minh, có scope/TTL/revocation theo thiết kế.

Không dùng một message `{document, authorized:true}` như cả bản chụp, command và chứng nhận quyền. Đó là nguồn gây nhầm lẫn, TOCTOU và confused deputy.

## 13. Cấu hình và policy: immutable artifact, mutable rollout có kiểm soát

Chính sách bảo mật là trường hợp encapsulation và immutability phối hợp rất rõ. Ví dụ `policy-v7` được review và phê duyệt, sau đó được phân phối đến các service. Tại runtime, code nghiệp vụ không nên tùy ý:

```typescript
// Anti-pattern: runtime có thể sửa policy để vượt kiểm soát.
securityConfig.allowAll = true;
securityConfig.allowedTenants.push("tenant-B");
```

Thay vào đó, mỗi phiên bản policy/configuration có thể được phát hành như **artifact có nguồn và phiên bản xác định**, rồi service chỉ được sử dụng một snapshot không thay đổi tùy tiện trong lúc đánh giá.

```text
PolicyBundle:
  version: policy-2026-12-v7
  provenance: nguồn phát hành có thẩm quyền
  integrity: digest/chữ ký theo mô hình triển khai
  rules: danh sách rule đã kiểm thử
  effective_from: thời điểm hiệu lực theo chính sách

RuntimePolicy:
  active_bundle: phiên bản hợp lệ đã xác minh
  decision_result: ALLOW | DENY | UNKNOWN | ERROR
  update_path: chỉ qua quy trình policy admin
```

Đây là hợp đồng logic, không phải định dạng chuẩn của một sản phẩm. **Immutability của bundle** giúp tránh sửa rule ngẫu nhiên trong bộ nhớ đang được nhiều request sử dụng; **encapsulation của update path** ngăn runtime code tự hạ chính sách.

### 13.1. Thay policy là thay snapshot, không sửa tại chỗ một mảng dùng chung

```mermaid
flowchart TD
    DRAFT["Dự thảo policy v8"] --> REVIEW["Review + test quyền hợp lệ/trái quyền"]
    REVIEW --> APPROVE["Phê duyệt artifact có version"]
    APPROVE --> VERIFY["Runtime xác minh nguồn/integrity"]
    VERIFY --> SWAP["Atomic switch sang policy snapshot v8"]
    OLD["Policy v7 hiện hành"] --> SWAP
    SWAP --> EVAL["Các quyết định mới dùng phiên bản đã chọn"]
    EVAL --> OBS["Audit/metric theo policy version"]
    OBS -->|"Phát hiện lỗi"| ROLL["Rollback tới artifact hợp lệ"]
    ROLL --> VERIFY
```

Ở đây “atomic switch” nghĩa là mỗi lần đánh giá nhận **một phiên bản nhất quán**, không đọc nửa rule của v7 và nửa rule của v8. Cách làm cụ thể phụ thuộc runtime và kiến trúc: một process có thể thay reference theo cơ chế đồng bộ; nhiều service phải xử lý **version skew** trong quá trình rollout.

### 13.2. Một immutable policy version vẫn có thể sai

Nếu v8 chứa rule mở `document.read` cho toàn tenant ngoài ý định, việc đóng băng rule không làm nó an toàn. Cần:

- Thử policy với tập trường hợp hợp lệ và phủ định, nhất là cross-tenant và sai action.
- Bảo vệ quy trình PAP: ai đề xuất, review, phê duyệt, triển khai và rollback.
- Giới hạn quyền của service runtime: không có quyền thay artifact, gán version hoặc sửa IAM.
- Ghi nhận policy version được dùng để ra mỗi quyết định khi điều đó hữu ích cho điều tra.
- Xử lý cache `ALLOW` đã tạo từ v7 theo yêu cầu thu hồi của v8.
- Thực thi ở mọi PEP, kể cả queue/worker, đường tải trực tiếp, công cụ hỗ trợ và admin API.

**Immutable policy snapshot là cơ chế quản lý thay đổi; không thay thẩm định policy, quyền control plane và tính nhất quán theo thời gian.**

## 14. Cache và authorization decision: bất biến nhưng có thể lỗi thời

Một hệ thống có thể tạo object quyết định bất biến:

```text
AuthorizationDecision:
  principal: user-A
  action: document.read
  resource: document-D
  context: tenant-A, auth_strength=...
  policy_version: v7
  relevant_resource_version: 12
  outcome: ALLOW
  valid_until: theo hợp đồng
```

Điều này ngăn một consumer sửa field `outcome` hoặc `resource` qua tham chiếu đã được chia sẻ **trong mô hình runtime phù hợp**. Tuy nhiên, quyết định **có thể mất giá trị** nếu quyền, trạng thái tài liệu, session hoặc policy thay đổi.

### 14.1. Những cache key thiếu ngữ nghĩa

```text
// Sai: một ALLOW có thể bị dùng lại cho mọi tài liệu/action.
authzCache["user-A"] = true;

// Chỉ là một phần cấu trúc tư duy phù hợp hơn:
authzCache[subject, action, resource, context, policyVersion, relevantVersion]
```

Cache cần đảm bảo:

| Điều kiện | Câu hỏi | Cách giảm rủi ro |
|---|---|---|
| **Binding** | Quyết định áp cho actor/action/resource nào? | Key và nội dung quyết định có đủ phạm vi |
| **Freshness** | Quyền/thuộc tính đổi thì cache còn dùng được không? | TTL, event invalidation, version hoặc tái đánh giá |
| **Revocation** | Khi user bị khóa, quyền nào cần hết hiệu lực ngay? | Thiết kế độ trễ thu hồi theo mức hậu quả |
| **Provenance** | Ai ghi một `ALLOW` vào cache? | Chỉ nguồn có thẩm quyền được ghi; ACL và identity phù hợp |
| **Failure** | PDP/cache lỗi có tự chuyển thành `ALLOW`? | Dùng bản hợp lệ trong điều kiện cho phép hoặc từ chối |
| **Multi-tenant** | Key và client credential có giới hạn tenant? | Kiểm tra tenant/resource, quyền cache và tách vùng khi cần |

### 14.2. Copy-on-write cho cache object không bảo vệ cache poisoning

Ghi một snapshot mới thay vì sửa shared object giúp tránh reader nhìn thấy trạng thái nửa chừng. Nhưng nếu một actor ít quyền có thể **ghi key thay cho PDP**, giá trị mới dù bất biến vẫn là quyết định giả. Cần tách quyền cập nhật và xác minh nguồn dữ liệu; immutability không thay authorization.

### 14.3. Immutable snapshot và quyền thu hồi là hai vấn đề riêng

Đừng giải thích rằng vì access context là readonly nên `canRead=true` có thể giữ đến hết vòng đời process. Chính sách có thể yêu cầu kiểm tra lại khi người dùng rời tổ chức, owner thay đổi hoặc một tài liệu chuyển sang trạng thái nhạy cảm. **Một giá trị không đổi vẫn có thể mô tả sự thật đã lỗi thời.**

## 15. Secret, token và khóa: bất biến không luôn là lựa chọn tốt nhất

Credential cần **bảo mật, vòng đời và thu hồi**. Sao chép secret thành nhiều immutable string có thể làm **tăng số bản trong bộ nhớ**, kéo dài thời gian tồn tại và khó xóa sạch khi xoay vòng.

Ví dụ không nên:

```text
RequestContext:
  accessToken: raw-bearer-token
  privateKey: raw-service-key
  allTenantCredentials: [...]

context được copy vào mọi event, trace và immutable snapshot.
```

Cần thiết kế:

- Truyền **identity/scope/reference**, không truyền raw credential qua những boundary không cần.
- Giữ secret ở secret manager hoặc vùng truy cập được giới hạn; workload chỉ được dùng key phục vụ nhiệm vụ.
- Có chu kỳ rotation, expiry, revocation và cách xử lý tác vụ đang chạy khi credential đổi.
- Không log, serialize hoặc gắn token vào DTO/audit/event.
- Xem hạn chế của ngôn ngữ/runtime: string immutable có thể không xóa được bytes theo yêu cầu; nếu mối đe dọa cần memory hygiene, chọn API/buffer và cơ chế quản lý secret phù hợp.
- Khi process bị chiếm, assume attacker có thể dùng credential mà process đang được cấp; dùng IAM và process isolation để giới hạn quyền thực tế.

### 15.1. Bất biến cấu hình không được cản trở thu hồi khẩn

Một policy/credential version có thể cần bị vô hiệu hóa ngay. Kiến trúc nên hỗ trợ **thay thế phiên bản active hoặc thu hồi quyền ở nguồn có thẩm quyền**, không “đóng băng cả thế giới” đến mức chỉ có cách restart toàn bộ hệ thống hoặc mở quyền tạm thời.

**Nguyên tắc:** Immutability hữu ích cho *giá trị đã phát hành và traceability*, trong khi **quyền hiện hành và credential lifecycle phải luôn có cơ chế thay đổi có thẩm quyền**.

## 16. Immutable audit và bằng chứng sự kiện: không đồng nghĩa bất khả sửa

Audit log có thể được thiết kế kiểu append-only, mỗi event được ghi sau hành động đã được cho phép hoặc từ chối theo mục đích:

```json
{
  "event": "document.share_grant_created",
  "actor_id": "user-A",
  "resource_id": "document-D",
  "recipient_id": "user-C",
  "document_version": 13,
  "policy_version": "v7",
  "outcome": "committed",
  "operation_id": "op-103"
}
```

Đây là event minh họa; trường định danh và metadata vẫn có thể nhạy cảm tùy ngữ cảnh, cần phân quyền và retention.

**Encapsulation** ở write path có thể giúp event được phát từ nơi đã kiểm chứng commit thay vì mọi service tùy ý tự ghi `outcome=success`. **Immutability** của event giúp người tiêu thụ không sửa lại lịch sử qua tham chiếu hoặc thông điệp gốc.

### 16.1. Các thuộc tính cần thêm cho audit đáng tin

| Rủi ro | Yêu cầu |
|---|---|
| Event giả hoặc người ghi không đúng | Xác thực nguồn và quyền ghi; không cho client gửi event kiểu `approved` làm bằng chứng |
| Sửa/xóa lịch sử bởi người có quyền rộng | Phân quyền ghi và xóa, bảo vệ integrity, retention, WORM nếu có lý do |
| Event thiếu hoặc đến sai thứ tự | Correlation ID, operation ID, version/state và cơ chế phát bền vững phù hợp |
| Audit chứa token, secret hoặc dữ liệu không cần | Data minimization, redaction tại nguồn, ACL/retention |
| “Success” được ghi trước commit DB | Điều phối transaction/outbox hoặc kiểm tra tính nhất quán theo yêu cầu |
| Sửa sai lịch sử | Correction event có dấu vết; quy trình xử lý dữ liệu nhạy cảm đúng quy định |

Một `Object.freeze(auditEvent)` trong JavaScript **không bảo đảm** dữ liệu đã ghi vào database không bị administrator sửa hoặc log storage không bị xóa. Cần lớp bảo vệ lưu trữ và giám sát độc lập, dựa trên mối đe dọa thực tế.

### 16.2. Giữ dữ liệu bất biến và yêu cầu xóa dữ liệu

Một hệ thống có quy định xóa dữ liệu cá nhân hoặc retention theo thời hạn có thể gặp xung đột nếu sao chép nguyên văn dữ liệu nhạy cảm vào append-only stream không có phương án xử lý. Nên tối thiểu hóa payload sự kiện, tham chiếu đến dữ liệu được quản lý vòng đời riêng hoặc thiết kế quyền/xóa phù hợp; tránh coi “immutable” là lý do miễn trừ nghĩa vụ quản trị dữ liệu.

## 17. Encapsulation tại boundary: plugin, script, template và worker

Một đối tượng chỉ đọc có thể giúp giảm lỗi trong code đáng tin; khi bên nhận **ít tin cậy hơn** hoặc có thể bị chiếm quyền, phải xét cả ranh giới runtime.

| Consumer | Nên được cấp | Không cần/không nên được cấp |
|---|---|---|
| **Template renderer** | DTO chứa title, display status và field hiển thị | Full aggregate, token, permission map, DB handle |
| **File parser sandbox** | Object reference và nội dung tệp theo job | DB credential, IAM permission, quyền host filesystem |
| **Plugin analytics** | Event có trường đã giảm và schema xác định | Mutable object chứa state nghiệp vụ, raw PII nếu không cần |
| **Email worker** | Message template với recipient được cấp và nội dung phù hợp | Quyền đọc toàn DB và thay classification |
| **Support tool** | Snapshot các trường của ticket có phạm vi | Hàm `setOwner` hoặc `exportAllTenants` |
| **Policy engine** | Actor/resource/context đáng tin, policy bundle version | Quyền tự ghi DB nghiệp vụ hoặc sửa policy đang active |
| **Audit sink** | Event có cấu trúc và tối thiểu dữ liệu | Bí mật, raw access token, object sống có thể sửa |

### 17.1. API có ý nghĩa nghiệp vụ hẹp

Thay vì:

```text
host.execute(command)
repository.updateAnyField(documentId, field, value)
plugin.saveEntireDocument(documentObject)
```

có thể cung cấp:

```text
preview.render(immutablePublicDocumentView)
parser.inspect(grantedObjectReference)
documentCommands.requestShare(actor, documentId, recipientId)
documentCommands.requestLock(actor, documentId)
```

Các command vẫn cần PEP tại điểm thực thi. **Một tên method hẹp không phải là permission check**, nhưng giúp reviewer thấy chính xác các đường có thể thay trạng thái và giảm bề mặt tấn công.

### 17.2. Process isolation quan trọng khi consumer có thể chạy mã tùy ý

Một plugin có khả năng thực thi mã do bên thứ ba kiểm soát trong cùng process có thể phá giả định về private fields qua lỗ hổng runtime hoặc sử dụng credential của process. Khi đó cần sandbox/process identity riêng, network egress hạn chế, role DB/storage hẹp và giao tiếp qua schema có kiểm tra. Truyền snapshot bất biến là một lớp hỗ trợ, **không phải bằng chứng đã sandbox hóa**.

## 18. Thiết kế fail secure khi các bất biến chưa được xác minh

Với nhiều thành phần, trường hợp lỗi quan trọng là không xác minh được **state hiện hành hoặc thẩm quyền**. Không được diễn giải lỗi bằng cách nới quyền setter hoặc chuyển sang API ghi tổng quát.

| Sự cố | Anti-pattern | Phương án cần có |
|---|---|---|
| PDP timeout | Đặt `approved=true` vào command để tiếp tục | Không thực thi khi thiếu `VALID_ALLOW`; xử lý chờ/lỗi |
| Snapshot quá cũ | Cứ lưu lại vì object từng hợp lệ | OCC/transaction và đối soát version/current state |
| Repository lỗi ghi | Phát event `success` rồi retry mù | Chỉ báo success khi side effect đã xác nhận; outbox/đối soát |
| Cache hết hạn | Tái dùng `ALLOW` bất biến vô thời hạn | TTL/invalidation/đánh giá lại theo policy |
| Parser không tạo kết quả | Cho parser gọi publisher với quyền host | Giữ trạng thái quarantine hoặc job lỗi |
| Immutable policy bundle không tải được | Tự bật `allowAll` để giữ uptime | Dùng bundle hợp lệ được duyệt nếu policy cho phép hoặc từ chối |
| DTO sai schema hoặc chứa field lạ | Dùng `Object.assign(entity, dto)` | Từ chối hoặc map các field allowlist |
| Conflict khi hai người cùng cập nhật | Bỏ version guard bằng `forceUpdate` | Trả conflict; tải lại và đánh giá quyền/điều kiện |
| Event được gửi lại | Áp dụng cùng grant/xóa hai lần | Idempotency theo operation ID và state machine |
| Backup/rollback | Phục hồi state cũ có quyền quá rộng không kiểm tra | Quy trình restore được phê duyệt, đối soát policy/grant |
| KMS/secret lỗi | Gắn secret vào immutable config file công khai | Không tiết lộ secret; cơ chế xoay/khôi phục được định nghĩa |
| Admin cần can thiệp khẩn | Cho mọi operator gọi setter bỏ policy | Break-glass riêng, xác thực mạnh, hạn quyền, thời hạn và audit |

**Fail secure** không nghĩa cứ gặp lỗi là hệ thống phải dừng hoàn toàn. Có thể chuyển một command sang `PENDING`, giữ snapshot chỉ đọc, retry có hạn hoặc xử lý tác vụ không nhạy cảm độc lập. Điều không được phép là **thiếu bằng chứng biến thành quyền mới**, hoặc không xác định được version mà tự bỏ check.

## 19. Đánh đổi: bất biến hóa có thể tăng chi phí và phức tạp

Tạo snapshot/copy-on-write hoặc nhiều phiên bản có lợi ích kiểm soát, nhưng cũng có chi phí. Một phương án tốt phải giảm rủi ro phù hợp mà vẫn vận hành được.

| Thiết kế | Lợi ích | Chi phí và rủi ro mới |
|---|---|---|
| Mutable DTO chung cho mọi layer | Ít allocation, đơn giản ban đầu | Aliasing, mass assignment, trạng thái sửa ngoài dự kiến |
| Immutable DTO nhỏ theo use case | Giảm rò dữ liệu và sửa ngoài ý muốn | Mapping/schema/version; cần tránh copy secret |
| Aggregate có state private và command rõ | Bất biến tập trung, dễ review hành động | Cần mô hình domain, kiểm thử interface và kiểm soát persistence bypass |
| Copy-on-write/persistent collection | Reader không thấy intermediate state, dễ so sánh version | Allocation, bộ nhớ và garbage collection tùy workload |
| Versioned DB state + OCC | Phát hiện stale updates, phù hợp nhiều CRUD | Conflict/retry, latency và cách phối hợp transaction |
| Append-only event history | Audit/replay và tiến trình thay đổi có dấu vết | Storage/retention, projection lag, nghiệp vụ sửa sai phức tạp |
| Immutable policy bundles | Review/rollback theo version, giảm mutation runtime | Rollout nhiều service, version skew, thu hồi quyết định cũ |
| Dedicated process/sandbox | Tăng cô lập trước code ít tin cậy | Tăng IPC, memory, deployment và vận hành |

### 19.1. Khi nào không cần deep copy toàn bộ?

Đừng deep-clone một document lớn chứa tệp nhị phân chỉ để hiển thị tiêu đề. Tạo **projection nhỏ nhất** đáp ứng nhu cầu; dùng immutable primitive hoặc bản sao những cấu trúc có rủi ro aliasing. Với object lớn có nhiều reader, có thể dùng persistent structure hoặc snapshot có reference counting nếu platform hỗ trợ và semantics rõ.

Điểm quyết định là **consumer được quyền thay đổi dữ liệu nào, và hệ thống có chứng minh được nó không sửa nội bộ ngoài ý định không?** Không phải “mọi method đều phải trả deep clone”.

### 19.2. Khi nào immutability có thể gây rủi ro?

- Copy nhiều token/private key thành string không thể xóa an toàn khỏi memory.
- Giữ mọi version dữ liệu nhạy cảm không có retention/xóa.
- Xem immutable role snapshot là permission vĩnh viễn, bỏ thu hồi.
- Dùng event sourcing nhưng không kiểm soát producer có quyền ghi event.
- Rollout policy version khác nhau rồi không quản lý tính nhất quán.
- Phát nhiều bản dữ liệu đã được phân loại nhưng không giới hạn người nhận.

**Immutability giúp bảo toàn cấu trúc và lịch sử theo thiết kế; dữ liệu vẫn cần chính sách đúng và vòng đời an toàn.**

## 20. Quy trình architecture review: encapsulation + immutability

Một checklist review có thể được thực hiện theo thứ tự:

1. **Chọn tài sản:** Document, sharing grant, credential, policy, event hay cấu hình.
2. **Viết bất biến:** Ví dụ “không ai công bố tài liệu bị khóa”, “tenant A không thay grant của B”.
3. **Liệt kê mọi writer:** API, worker, admin tool, batch/migration, plugin, repository, direct SQL và control plane.
4. **Tìm mutable alias:** Getter trả map/list gốc, DTO chứa object tham chiếu, cache trả entity mutable, event phát bằng reference.
5. **Thu hẹp read model:** Trả snapshot/projection có version, copy đúng độ sâu và không chứa secret/PII thừa.
6. **Thu hẹp write model:** Dùng command theo action, validate input, không có setter hoặc `updateAnyField` ngoài đường có thẩm quyền.
7. **Kiểm tra AuthN/AuthZ:** Principal thực, policy theo action/resource/context và thời hạn, không tin `isAdmin` tự khai.
8. **Giữ bất biến lúc commit:** Transaction/version, uniqueness/constraint, đồng bộ thuộc tính quyền theo mức nhất quán cần.
9. **Kiểm soát đường vòng:** Queue, URL tải, DB role, backup, admin và mọi writer ngoài use case chính.
10. **Kiểm tra lifecycle:** Cache, secret rotation, policy rollout, event retention, rollback và dữ liệu cần xóa.
11. **Test lỗi:** Concurrent update, stale snapshot, PDP timeout, replay, bad schema và failure một phần.
12. **Lập ADR:** Lý do chọn kỹ thuật, chi phí, owner, bằng chứng và rủi ro còn lại.

### 20.1. Ma trận review theo ranh giới

| Boundary | Nên truyền/cho phép | Không nên cho | Kiểm chứng |
|---|---|---|---|
| Client → API | Input DTO allowlist và định danh đối tượng | Field `ownerId`, `isAdmin`, `status=PUBLISHED` tự có quyền | Mass assignment / sai tenant không ghi |
| API → domain | Command đã xác minh actor/action/resource | Setter `updateAnyField` không kiểm tra | Chỉ command hợp lệ làm đổi state |
| Domain → preview | Immutable DTO tối thiểu | Mutable aggregate, Set grant, secret | Consumer sửa view không đổi domain |
| Domain → repository | Operation có version/conditions | Blind `save` ghi đè state mới | Conflict không tạo grant |
| API → queue | Job reference có nguồn/scope/TTL | Token quyền rộng, `authorized:true` làm giấy phép | Replay/sai tenant bị chặn |
| Worker → DB/storage | Workload role theo nhiệm vụ | Superuser/ghi IAM của runtime | Thử credential ngoài scope bị từ chối |
| PAP → runtime | Versioned immutable policy artifact | Runtime sửa `allowAll` | Policy mismatch/error không tự ALLOW |
| Audit producer → log | Event có nguồn và trường tối thiểu | Raw secret, sửa lịch sử tùy ý | Access/tamper/retention tests |
| Admin → control plane | Change có thẩm quyền, audit và version | Một route bypass không dấu vết | Reviewer phát hiện policy drift |

Để review hiệu quả, cần gắn **owner cho từng đường write** và kiểm tra đường không mong muốn, không chỉ nhìn source code của aggregate. Quyền DB rộng hoặc một script migration bất kỳ có thể phá mô hình domain nếu nằm trong threat model.

## 21. Kiểm thử: chứng minh consumer không sửa nguồn và writer không vượt quyền

Nên chia thành **unit/domain**, **authorization**, **concurrency** và **integration/bypass**. Kết quả PASS phải xác nhận trạng thái cuối, không chỉ quan sát exception hoặc status HTTP.

### 21.1. Các bài kiểm thử chính

| # | Test | Hành động thử | Kết quả mong đợi |
|---|---|---|---|
| 1 | **Mutable alias** | Lấy snapshot rồi `push` grant mới vào view | Aggregate không thay; nếu view frozen thì thao tác bị chặn theo runtime |
| 2 | **Nested object** | Thay nested role/permission trong read model | Không đổi state nguồn; view không chứa reference nội bộ |
| 3 | **Set/Map escape** | Consumer thử sửa collection trả từ getter | Không sửa được collection gốc |
| 4 | **Mass assignment** | Client gửi `ownerId`, `tenantId`, `isAdmin`, `status` trong patch title | Không có bất kỳ field nhạy cảm nào bị cập nhật |
| 5 | **Trạng thái bị khóa** | Gọi grant khi document LOCKED | Domain/repository không tạo grant |
| 6 | **Sai tenant** | User A dùng ID document B với credential hợp lệ | PEP từ chối, DB/storage B không thay đổi |
| 7 | **Sai action** | Principal chỉ có read thử `grantRead` | Không ghi grant; không enqueue công việc phụ |
| 8 | **RCE giả lập ở plugin** | Dùng identity quyền hẹp của plugin truy cập DB/secret | Bị chặn ở IAM/process/network/DB ngoài code domain |
| 9 | **Stale version** | Load v12, request khác commit v13, writer cũ ghi | Conflict/zero-row; không mất update hoặc tạo grant |
| 10 | **Membership revoked** | Thu hồi quyền sau decision trước commit/execute | Hành vi đúng chính sách thu hồi và mức nhất quán |
| 11 | **Policy version skew** | Một service chạy v7, service khác v8 | Không cấp quyền ngoài chính sách tương thích đã duyệt |
| 12 | **Decision cache poisoning** | Workload ít quyền ghi `ALLOW` giả vào cache | PEP không chấp nhận từ nguồn không tin cậy |
| 13 | **PDP timeout** | Chính sách không trả quyết định | Không có action được bảo vệ |
| 14 | **Job replay** | Cùng event/command được gửi hai lần | Không thực thi side effect trái yêu cầu idempotency |
| 15 | **Direct storage** | Dùng object key không có capability | Không tải được object riêng tư |
| 16 | **Audit forging** | Caller phát `DocumentApproved` giả | Không được dùng làm bằng chứng quyền; audit ghi nguồn thật |
| 17 | **Secret in snapshot** | Serialize preview/event/log | Không chứa token hoặc key không cần thiết |
| 18 | **Control-plane abuse** | Runtime role sửa IAM/policy hoặc disabled audit | Bị chặn hoặc yêu cầu quyền quản trị riêng |
| 19 | **Rollback/recovery** | Khôi phục version cũ có grant đã thu hồi | Không mở quyền trái chính sách hiện hành |
| 20 | **Chức năng hợp lệ** | Owner được cấp quyền share tài liệu DRAFT | Thao tác thành công đúng scope/version và có audit |

### 21.2. Ví dụ test unit về immutable snapshot

```typescript
// Mã minh họa: dùng các assertion test library tương ứng khi triển khai.
const document = DocumentAggregate.fromVerifiedRow({
  id: "doc-A",
  tenantId: "tenant-A",
  ownerId: "owner-A",
  state: "DRAFT",
  version: 12,
  readers: ["user-X"],
});

const view = document.snapshot();
const before = document.snapshot();

try {
  // Ép kiểu chỉ để mô phỏng một consumer thiếu an toàn trong test.
  (view.readers as string[]).push("attacker");
} catch {
  // Một view đã freeze có thể ném lỗi ở runtime.
}

const after = document.snapshot();
assert(after.readers.length === before.readers.length);
assert(!after.readers.includes("attacker"));
assert(after.version === before.version);
```

Đây là **kiểm thử chống aliasing**, không phải kiểm thử phân quyền. Cần có test riêng dùng một actor đã xác thực nhưng thiếu `document.grant_read` để bảo đảm **không thể gọi đường ghi có thẩm quyền**.

### 21.3. Ví dụ kiểm thử concurrency và side effect

```text
TEST: revoked-or-locked-document-cannot-be-shared-from-stale-view
Initial:
  - Document D ở version 12, state DRAFT, tenant A.
  - Actor có quyền theo policy tại t1.
Flow:
  1. Request R1 tải snapshot D v12 và nhận ALLOW.
  2. Request R2 khóa D và commit v13.
  3. R1 cố ghi grant với expectedVersion=12.
Expected:
  - R1 bị conflict/không commit.
  - D ở state LOCKED, version >= 13 theo mô hình version.
  - Không có grant mới, queue message hoặc URL tải ngoài phạm vi.
  - Audit phân biệt conflict với DENY hoặc lỗi kỹ thuật.
Evidence:
  - DB state, transaction outcome, grant rows,
    queue/storage state, policy decision và audit.
PASS:
  - Không xảy ra bất biến nghiệp vụ bị vi phạm.
```

**Lưu ý:** Với một hệ thống có quyền bị thu hồi ở nguồn khác, test còn phải kiểm tra độ tươi/đồng bộ quyền hoặc điều kiện ủy nhiệm, không chỉ version của document.

## 22. ADR minh họa: bảo vệ thay đổi quyền chia sẻ tài liệu

**Bối cảnh:** Document API có nhiều endpoint, plugin và worker. Hiện repository trả mutable entity cho controller; một số endpoint dùng `Object.assign` để cập nhật. Preview plugin có thể giữ tham chiếu tới tập grant. Quyền được cache theo user ID; các thao tác ghi không có version guard.

| Mục ADR | Nội dung |
|---|---|
| **Tài sản** | Document state, owner/tenant, grants, policy decision, bản sao và credential |
| **Threat model** | User A gửi field trái phép, plugin sửa alias, hai writer chạy đồng thời, worker giữ quyết định cũ |
| **Bất biến** | Chỉ command được phân quyền mới thay owner/tenant/grant/state; không thay tài liệu tenant khác; tài liệu LOCKED không được share |
| **Phương án A** | Giữ mutable entity chung, thêm validation thủ công từng endpoint |
| **Phương án B** | Aggregate đóng gói state + command hẹp, read DTO bất biến, PEP, conditional write/version guard |
| **Phương án C** | Thêm event-sourcing/append-only history toàn bộ domain ngay lập tức |
| **Quyết định minh họa** | Chọn B; dùng audit/event có kiểm soát ở những nghiệp vụ cần, chưa áp dụng C toàn diện khi không cần |
| **Lý do** | B giải quyết aliasing, mass assignment và TOCTOU chính mà không tăng phức tạp lưu trữ/projection như C |
| **Quyền và boundary** | Plugin chỉ xem snapshot; runtime DB role hẹp; admin/CI-CD không dùng chung đường ghi của user |
| **Policy lifecycle** | Authorizer trả decision theo action/resource/version, cache có phạm vi và cam kết thu hồi |
| **Xử lý lỗi** | Không có VALID ALLOW hoặc version conflict → không ghi; không có fail-open |
| **Đánh đổi** | Thêm DTO mapping, command handlers, repository conditional operations, kiểm thử concurrency |
| **Bằng chứng** | Mass assignment, deep alias, sai tenant, sai action, stale snapshot, decision cache, worker replay |
| **Rủi ro còn lại** | Bug trong command handler, quyền DB rộng ở đường legacy, process bị RCE, policy sai và control plane quá quyền |
| **Theo dõi** | Tỷ lệ conflict/retry, unauthorized attempts, state transition errors, policy version drift, p95 latency |
| **Owner** | Domain team, API/worker team, data/IAM/security và vận hành |
| **Điều kiện xem xét lại** | Scale write/concurrency cao, yêu cầu event audit mới, retention thay đổi hoặc có thêm plugin không tin cậy |

ADR này là **ví dụ ra quyết định**, không khẳng định event sourcing là không an toàn hay encapsulation luôn cần class OOP. Một module chức năng thuần túy với immutable inputs và command handler có thể đạt cùng bất biến. Cần chọn cơ chế phù hợp hệ sinh thái và hậu quả của failure, không theo hình thức.

## 23. Bài tập tình huống: refactor một Document Service có nhiều đường sửa

Một SaaS gồm:

```text
Browser -> Public API -> Document Service -> DB
                              |
                              +-> Preview Plugin
                              +-> Export Queue -> Worker -> Result Bucket
Support Tool -> Internal Document API
CI/CD -> Policy Config + IAM
Backup Job -> Data Export
```

Chi tiết:

1. `PATCH /documents/{id}` dùng `Object.assign(document, req.body)` rồi `save(document)`.
2. `Document.getReaders()` trả về `Set<string>` gốc.
3. `PreviewPlugin.render(document)` nhận aggregate đầy đủ và có quyền gọi một số method cập nhật state.
4. `UserContext` được đóng băng bằng `Object.freeze`, nhưng `roles` là mảng nested có thể sửa.
5. Worker nhận `{docId, tenantId, authorized:true}`; sau một giờ mới chạy.
6. `authzCache[userId]=ALLOW` không có action/resource/version.
7. Repository `save` ghi đè record dù từ lúc load có một request khác đã khóa tài liệu.
8. Audit service ghi event thành công trước DB commit và lưu cả access token trong payload.
9. Khi PDP timeout, internal API cho phép vì request “đến từ VPC”.
10. CI/CD có một credential có thể sửa policy, bucket ACL và các role runtime.

### Yêu cầu

1. Chỉ ra tối thiểu **tám đường vi phạm encapsulation, immutability hoặc authorization**, phân biệt lỗi đối tượng trong bộ nhớ với bypass ở hạ tầng.
2. Viết các bất biến: owner/tenant không bị sửa bởi patch thường, grant không thay khi LOCKED, user A không sửa B, worker chỉ thực thi job hợp lệ.
3. Đề xuất input DTO allowlist, immutable read model và domain command `rename`, `grantRead`, `lock` với trách nhiệm rõ.
4. Viết code hoặc pseudocode trả snapshot sao cho consumer không có alias tới Set/Map/nested state nhạy cảm.
5. Chỉ ra vị trí PEP kiểm tra actor–action–resource–context; giải thích vì sao `Object.freeze` không thay PEP.
6. Thiết kế repository conditional write và kiểm thử hai request chạy đồng thời; nêu cách xử lý version conflict.
7. Thiết kế vòng đời permission cache, policy bundle và job để tránh dùng kết quả `ALLOW` lỗi thời.
8. Thiết kế event audit đúng nguồn, đúng thời điểm và không chứa token; nêu cách phục hồi khi ghi event thất bại.
9. Giới hạn quyền của plugin, worker, DB, storage và CI/CD, kể cả khi code nội bộ có thể bị chiếm quyền.
10. Viết tối thiểu **sáu kiểm thử phủ định**, một kiểm thử concurrency và một kiểm thử hợp lệ; gắn bằng chứng vào DB/queue/storage/IAM.
11. Soạn ADR so sánh mutable entity chung, encapsulated aggregate + immutable DTO và event sourcing, có tiêu chí hiệu năng/độ phức tạp.

### Gợi ý lời giải

- **Chống mass assignment:** Chỉ map những field được sửa từ DTO vào command; owner/tenant/state/quyền không tự ghi qua patch chung.
- **Cắt mutable alias:** Mọi read model cho consumer là snapshot mới với cấu trúc nested phù hợp; không trả Set/Map gốc.
- **Không tin code ít quyền:** Plugin cần có quyền xử lý dữ liệu tối thiểu; nếu chạy mã không tin cậy, dùng isolation thực tế.
- **Giữ AuthZ độc lập:** Principal đã xác thực không tự được phép `grantRead`; PEP xét object và scope, không tin cờ `authorized:true`.
- **Chặn stale update:** Dùng version/state guard tại điểm ghi và transaction cho grant; không `forceSave` khi conflict.
- **Thu hồi và lỗi:** Immutable decision không có hiệu lực vô hạn; timeout `UNKNOWN/ERROR` không chuyển thành `ALLOW`.
- **Audit và privacy:** Event từ nguồn có thẩm quyền, giữ log tối thiểu, phát đúng khi giao dịch được xác nhận và bảo vệ retention.
- **Hạ tầng:** Process bị chiếm không được có role DB/KMS/IAM vượt nhiệm vụ; bảo vệ mọi đường ghi ngoài API chính.

**Câu hỏi thảo luận:** Nếu một tài liệu có `Object.freeze(document)` nhưng API có thể nhận `tenantId=B` và gọi trực tiếp một stored procedure ghi quyền vào DB bằng account superuser, hệ thống đã an toàn chưa? **Chưa.** Object bất biến trong memory chỉ giới hạn một dạng mutation qua reference, còn stored procedure/credential vẫn là đường gây tác động. Phải có AuthZ, scope/identity hẹp và enforcement tại tài sản.

## 24. Checklist trước khi triển khai

- [ ] Đã viết rõ các bất biến về owner, tenant, grant, trạng thái và người có quyền thay đổi?
- [ ] Đã phân biệt encapsulation, immutability, immutable snapshot và append-only history?
- [ ] Các trường nhạy cảm không bị expose qua setter tổng quát hoặc `Object.assign` từ input?
- [ ] Input DTO chỉ nhận field được phép, schema và giá trị được kiểm tra ở trust boundary?
- [ ] Domain chỉ có command có ý nghĩa và không để plugin/controller sửa trực tiếp permission/state?
- [ ] Getter không trả reference tới mutable Set/Map/array/object nội bộ?
- [ ] Read model là projection có phạm vi, không chứa secret hoặc dữ liệu cá nhân không cần?
- [ ] Không coi `readonly`, `const` hoặc shallow `Object.freeze` là đảm bảo bất biến sâu hay chống RCE?
- [ ] Tầng ít tin cậy được giới hạn bằng process/OS/IAM khi mức đe dọa yêu cầu, ngoài code encapsulation?
- [ ] Mỗi command có AuthN/AuthZ đúng subject–action–resource–context, không chỉ `isAuthenticated`?
- [ ] PEP có khả năng ngăn side effect trước khi ghi DB, queue, object hoặc gọi provider?
- [ ] Domain invariant và constraint/role DB/storage bổ sung cho nhau; không có direct write bypass?
- [ ] Repository ghi theo version/state/transaction, xử lý 0-row conflict và TOCTOU?
- [ ] Cache `ALLOW` gắn action/resource/context/version hoặc có invalidation tương đương?
- [ ] Identity snapshot và policy decision không bị dùng như quyền vĩnh viễn sau thu hồi?
- [ ] Tác vụ async phân biệt tạo, thực thi, công bố và tải kết quả, có job scope/TTL/idempotency?
- [ ] Policy/config phát hành thành artifact có version/provenance; runtime không tự sửa quyền?
- [ ] Policy rollout/rollback, version skew và cache cũ có xử lý an toàn?
- [ ] Audit/event append-only có nguồn, timing, integrity, quyền truy cập và retention phù hợp?
- [ ] Log, DTO, snapshot và queue không sao chép token/private key hoặc PII không cần?
- [ ] Secret rotation/revocation và xóa dữ liệu vẫn thực hiện được dù các snapshot đã bất biến?
- [ ] Khi PDP/PIP/cache/DB/worker lỗi, hệ thống không fail-open hoặc bỏ version guard?
- [ ] Các đường debug, support, admin, migration, backup và direct storage được kiểm tra tránh bypass?
- [ ] Test xác minh mass assignment, aliasing, nested state, stale version, sai tenant và side effect thực tế?
- [ ] ADR có mô hình đe dọa, giải pháp, chi phí, owner, rủi ro còn lại và điều kiện xem xét lại?

**Điểm cần nhớ:** *Encapsulation* bảo vệ **đường được phép thay đổi trạng thái**, còn *immutability* bảo vệ **các giá trị/snapshot đã được chia sẻ khỏi bị sửa ngoài ý muốn**. Khi kết hợp đúng, chúng giúp giảm mutable alias, mass assignment, trạng thái trung gian và sự phụ thuộc vào những setter tùy ý. Nhưng một snapshot bất biến vẫn có thể **sai, lỗi thời hoặc bị phát tới người không có quyền**. Thiết kế an toàn phải tiếp tục xác thực principal, đánh giá quyền theo action/resource/context, thực thi bằng credential tối thiểu và ràng buộc version/state tại điểm commit. Hãy dùng hai nguyên tắc để giảm bề mặt tấn công và làm bất biến dễ kiểm chứng, **không xem chúng là vật thay thế cho authorization, isolation, fail secure hay kiểm soát dữ liệu trên hạ tầng**.
